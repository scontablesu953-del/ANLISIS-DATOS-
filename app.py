import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import io

st.set_page_config(page_title="Preprocesamiento de datos", page_icon="🧹", layout="wide")
st.title("🧹 Plataforma de preprocesamiento, preparación e imputación de datos")
st.caption("Carga CSV o Excel, revisa calidad, ajusta columnas, imputación, valores atípicos y visualizaciones.")

# State
if "df_original" not in st.session_state:
    st.session_state.df_original = None
if "df_work" not in st.session_state:
    st.session_state.df_work = None
if "audit" not in st.session_state:
    st.session_state.audit = []

def log(msg):
    st.session_state.audit.append(msg)

def load_file(uploaded):
    name = uploaded.name.lower()
    if name.endswith(".csv"):
        try:
            return pd.read_csv(uploaded)
        except UnicodeDecodeError:
            uploaded.seek(0)
            return pd.read_csv(uploaded, encoding="latin-1")
    elif name.endswith((".xlsx", ".xls")):
        return pd.read_excel(uploaded)
    raise ValueError("Formato no soportado. Use CSV o Excel.")

uploaded = st.file_uploader("Cargue su archivo CSV o Excel aquí, o arrástrelo a esta zona", type=["csv","xlsx","xls"])
if uploaded:
    try:
        file_token = f"{uploaded.name}_{uploaded.size}"
        if st.session_state.get("loaded_file_token") != file_token:
            loaded = load_file(uploaded)
            st.session_state.df_original = loaded.copy()
            st.session_state.df_work = loaded.copy()
            st.session_state.audit = [f"Archivo cargado: {uploaded.name} | {loaded.shape[0]} filas × {loaded.shape[1]} columnas"]
            st.session_state.loaded_file_token = file_token
    except Exception as e:
        st.error(f"No fue posible leer el archivo: {e}")

if st.session_state.df_work is not None:
    df = st.session_state.df_work
    st.divider()
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Filas", f"{len(df):,}")
    c2.metric("Columnas", f"{df.shape[1]:,}")
    c3.metric("Valores faltantes", f"{int(df.isna().sum().sum()):,}")
    c4.metric("Duplicados", f"{int(df.duplicated().sum()):,}")

    tabs = st.tabs(["📋 Exploración","🛠️ Columnas y filtros","🧩 Valores faltantes","📈 Atípicos","📊 Visualización","⬇️ Exportar"])

    with tabs[0]:
        st.subheader("Vista previa")
        st.dataframe(df.head(100), use_container_width=True)
        st.subheader("Perfil de columnas")
        prof = pd.DataFrame({
            "Tipo": df.dtypes.astype(str),
            "No. valores": df.notna().sum(),
            "Faltantes": df.isna().sum(),
            "% faltantes": (df.isna().mean()*100).round(2),
            "Valores únicos": df.nunique(dropna=True),
        })
        st.dataframe(prof, use_container_width=True)
        numeric = df.select_dtypes(include=np.number)
        if not numeric.empty:
            st.subheader("Resumen estadístico numérico")
            st.dataframe(numeric.describe().T, use_container_width=True)

    with tabs[1]:
        st.subheader("Renombrar, cambiar tipo y filtrar columnas")
        cols = list(df.columns)
        rename_col = st.selectbox("Columna a renombrar", cols, key="rename_col")
        new_name = st.text_input("Nuevo nombre", value=str(rename_col), key="new_col_name")
        if st.button("Aplicar renombrado"):
            if new_name.strip() and new_name not in df.columns:
                df.rename(columns={rename_col:new_name.strip()}, inplace=True)
                st.session_state.df_work = df
                log(f"Renombrada columna '{rename_col}' a '{new_name.strip()}'")
                st.rerun()
            elif new_name.strip() == rename_col:
                st.info("El nombre no ha cambiado.")
            else:
                st.warning("Nombre vacío o ya existe.")

        st.markdown("**Conversión de tipo de dato**")
        dtype_col = st.selectbox("Columna", list(df.columns), key="dtype_col")
        dtype_choice = st.selectbox("Convertir a", ["Texto","Numérico","Fecha","Categoría","Entero"])
        if st.button("Convertir tipo"):
            try:
                if dtype_choice=="Texto": df[dtype_col]=df[dtype_col].astype("string")
