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
        loaded = load_file(uploaded)
        st.session_state.df_original = loaded.copy()
        st.session_state.df_work = loaded.copy()
        st.session_state.audit = [f"Archivo cargado: {uploaded.name} | {loaded.shape[0]} filas × {loaded.shape[1]} columnas"]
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
                elif dtype_choice=="Numérico": df[dtype_col]=pd.to_numeric(df[dtype_col], errors="coerce")
                elif dtype_choice=="Fecha": df[dtype_col]=pd.to_datetime(df[dtype_col], errors="coerce")
                elif dtype_choice=="Categoría": df[dtype_col]=df[dtype_col].astype("category")
                elif dtype_choice=="Entero": df[dtype_col]=pd.to_numeric(df[dtype_col],errors="coerce").round().astype("Int64")
                st.session_state.df_work=df
                log(f"Tipo de columna '{dtype_col}' convertido a {dtype_choice}")
                st.rerun()
            except Exception as e:
                st.error(str(e))

        st.markdown("**Filtro interactivo**")
        filter_col = st.selectbox("Columna para filtro", list(df.columns), key="filter_col")
        if pd.api.types.is_numeric_dtype(df[filter_col]):
            mn, mx = float(df[filter_col].min()), float(df[filter_col].max())
            if np.isfinite(mn) and np.isfinite(mx):
                lo, hi = st.slider("Rango", min_value=mn, max_value=mx, value=(mn,mx), key="num_filter")
                st.dataframe(df[df[filter_col].between(lo,hi)], use_container_width=True)
        else:
            vals = df[filter_col].dropna().astype(str).unique().tolist()
            selected = st.multiselect("Valores a conservar", vals, default=vals, key="cat_filter")
            st.dataframe(df[df[filter_col].astype(str).isin(selected)], use_container_width=True)
        if st.button("Aplicar filtro a los datos", key="apply_filter"):
            if pd.api.types.is_numeric_dtype(df[filter_col]):
                df=df[df[filter_col].between(lo,hi)].copy()
                log(f"Filtrado '{filter_col}' por rango {lo}–{hi}")
            else:
                df=df[df[filter_col].astype(str).isin(selected)].copy()
                log(f"Filtrado '{filter_col}' por selección de valores")
            st.session_state.df_work=df
            st.rerun()
        if st.button("Eliminar columna seleccionada"):
            df.drop(columns=[dtype_col], inplace=True)
            st.session_state.df_work=df
            log(f"Eliminada columna '{dtype_col}'")
            st.rerun()

    with tabs[2]:
        st.subheader("Imputación de valores faltantes")
        miss_cols = [c for c in df.columns if df[c].isna().any()]
        if not miss_cols:
            st.success("No se detectan valores faltantes.")
        else:
            impute_cols = st.multiselect("Columnas a imputar", miss_cols, default=miss_cols)
            method = st.selectbox("Método de imputación", ["Media","Mediana","Moda","Valor constante","Interpolación (series numéricas)","Eliminar filas faltantes en columnas seleccionadas"])
            constant = st.text_input("Valor constante (si aplica)", value="0")
            if st.button("Aplicar imputación"):
                for col in impute_cols:
                    if method=="Media" and pd.api.types.is_numeric_dtype(df[col]):
                        df[col]=df[col].fillna(df[col].mean())
                    elif method=="Mediana" and pd.api.types.is_numeric_dtype(df[col]):
                        df[col]=df[col].fillna(df[col].median())
                    elif method=="Moda":
                        mode=df[col].mode(dropna=True)
                        if len(mode): df[col]=df[col].fillna(mode.iloc[0])
                    elif method=="Valor constante":
                        val=constant
                        if pd.api.types.is_numeric_dtype(df[col]):
                            val=pd.to_numeric(val, errors="coerce")
                        df[col]=df[col].fillna(val)
                    elif method=="Interpolación (series numéricas)" and pd.api.types.is_numeric_dtype(df[col]):
                        df[col]=df[col].interpolate()
                    elif method=="Eliminar filas faltantes en columnas seleccionadas":
                        df=df.dropna(subset=impute_cols)
                st.session_state.df_work=df
                log(f"Imputación aplicada: {method} en {', '.join(impute_cols)}")
                st.rerun()
            st.warning("La media/mediana/interpolación solo se aplican a columnas numéricas. La imputación puede alterar la interpretación; documente su criterio.")

    with tabs[3]:
        st.subheader("Detección y tratamiento de valores atípicos")
        numeric_cols = df.select_dtypes(include=np.number).columns.tolist()
        if not numeric_cols:
            st.info("No hay columnas numéricas.")
        else:
            out_col=st.selectbox("Variable numérica", numeric_cols, key="out_col")
            method_out=st.selectbox("Método de detección", ["IQR","Z-score"])
            if method_out=="IQR":
                multiplier=st.slider("Multiplicador del rango intercuartílico (IQR)",0.5,4.0,1.5,0.1)
                q1=df[out_col].quantile(.25); q3=df[out_col].quantile(.75); iqr=q3-q1
                lower=q1-multiplier*iqr; upper=q3+multiplier*iqr
                mask=(df[out_col]<lower)|(df[out_col]>upper)
                formula=f"Q1 − {multiplier}×IQR / Q3 + {multiplier}×IQR"
            else:
                threshold=st.slider("Umbral absoluto Z",1.0,5.0,3.0,0.1)
                mean=df[out_col].mean(); std=df[out_col].std()
                z=(df[out_col]-mean)/std if std and np.isfinite(std) else pd.Series(0,index=df.index)
                mask=z.abs()>threshold
                lower=mean-threshold*std; upper=mean+threshold*std
                formula=f"|Z| > {threshold}"
            st.write(f"**Regla:** {formula}")
            st.write(f"**Límites estimados:** {lower:.4g} a {upper:.4g}")
            st.metric("Observaciones identificadas", int(mask.sum()))
            out_preview=df.loc[mask,[out_col]]
            st.dataframe(out_preview, use_container_width=True)
            action=st.selectbox("Tratamiento", ["Marcar (crear indicador)","Winsorizar / limitar","Eliminar filas atípicas","No hacer cambios"])
            if action=="Winsorizar / limitar":
                st.caption("Limita los valores por debajo/encima de los límites calculados.")
            if st.button("Aplicar tratamiento de atípicos"):
                if action=="Marcar (crear indicador)":
                    flag=f"{out_col}_atipico"
                    df[flag]=mask
                    log(f"Indicador de atípicos creado: {flag} con {method_out}")
                elif action=="Winsorizar / limitar":
                    df[out_col]=df[out_col].clip(lower,upper)
                    log(f"Winsorización de '{out_col}' entre {lower:.4g} y {upper:.4g} usando {method_out}")
                elif action=="Eliminar filas atípicas":
                    df=df.loc[~mask].copy()
                    log(f"Eliminadas {int(mask.sum())} filas atípicas en '{out_col}' usando {method_out}")
                else:
                    log("Tratamiento de atípicos: sin cambios")
                st.session_state.df_work=df
                st.rerun()
            fig=px.box(df,y=out_col,points="outliers",title=f"Boxplot: {out_col}")
            st.plotly_chart(fig,use_container_width=True)

    with tabs[4]:
        st.subheader("Visualizaciones dinámicas")
        chart_type=st.selectbox("Tipo de gráfico", ["Histograma","Boxplot","Dispersión","Barras","Línea","Mapa de calor de correlación"])
        numeric_cols=df.select_dtypes(include=np.number).columns.tolist()
        all_cols=list(df.columns)
        if chart_type in ["Histograma","Boxplot"]:
            if numeric_cols:
                x=st.selectbox("Variable",numeric_cols,key="chart_single")
                if chart_type=="Histograma":
                    bins=st.slider("Número de intervalos",5,100,30)
                    fig=px.histogram(df,x=x,nbins=bins,title=f"Distribución: {x}")
                else:
                    fig=px.box(df,y=x,title=f"Boxplot: {x}")
                st.plotly_chart(fig,use_container_width=True)
        elif chart_type in ["Dispersión","Línea"]:
            if len(numeric_cols)>=2:
                x=st.selectbox("Eje X",numeric_cols,key="xy")
                y=st.selectbox("Eje Y",numeric_cols,key="yy")
                color=st.selectbox("Color / agrupación (opcional)",["(Ninguno)"]+all_cols,key="color_xy")
                fig=px.scatter(df,x=x,y=y,color=None if color=="(Ninguno)" else color,title=f"{chart_type}: {x} vs {y}") if chart_type=="Dispersión" else px.line(df,x=x,y=y,color=None if color=="(Ninguno)" else color,title=f"{chart_type}: {x} vs {y}")
                st.plotly_chart(fig,use_container_width=True)
        elif chart_type=="Barras":
            cat=st.selectbox("Categoría",all_cols,key="cat_bar")
            if numeric_cols:
                y=st.selectbox("Valor numérico",numeric_cols,key="bar_y")
                agg=st.selectbox("Agregación",["Promedio","Suma","Conteo","Mediana"])
                if agg=="Promedio": d=df.groupby(cat,dropna=False)[y].mean().reset_index()
                elif agg=="Suma": d=df.groupby(cat,dropna=False)[y].sum().reset_index()
                elif agg=="Conteo": d=df.groupby(cat,dropna=False)[y].count().reset_index(name="Conteo")
                else: d=df.groupby(cat,dropna=False)[y].median().reset_index()
                valcol="Conteo" if agg=="Conteo" else y
                fig=px.bar(d,x=cat,y=valcol,title=f"{agg} de {y} por {cat}")
                st.plotly_chart(fig,use_container_width=True)
        else:
            if len(numeric_cols)>=2:
                corr=df[numeric_cols].corr(numeric_only=True)
                fig=px.imshow(corr,text_auto=".2f",aspect="auto",title="Correlación entre variables numéricas")
                st.plotly_chart(fig,use_container_width=True)
            else:
                st.info("Se requieren al menos dos variables numéricas.")
    with tabs[5]:
        st.subheader("Exportación")
        st.dataframe(df.head(100),use_container_width=True)
        csv_bytes=df.to_csv(index=False).encode("utf-8-sig")
        st.download_button("⬇️ Descargar CSV procesado",csv_bytes,file_name="datos_procesados.csv",mime="text/csv")
        excel_buffer=io.BytesIO()
        with pd.ExcelWriter(excel_buffer,engine="openpyxl") as writer:
            df.to_excel(writer,index=False,sheet_name="Datos procesados")
            pd.DataFrame({"Registro de proceso":st.session_state.audit}).to_excel(writer,index=False,sheet_name="Bitacora")
            prof=pd.DataFrame({"Tipo":df.dtypes.astype(str),"Faltantes":df.isna().sum(),"% faltantes":df.isna().mean()*100})
            prof.to_excel(writer,sheet_name="Perfil",index=True)
        st.download_button("⬇️ Descargar Excel procesado + bitácora",excel_buffer.getvalue(),file_name="datos_procesados.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        st.subheader("Bitácora de transformaciones")
        st.write(st.session_state.audit or ["Sin transformaciones registradas"])
        if st.button("Restaurar archivo inicial"):
            st.session_state.df_work=st.session_state.df_original.copy()
            st.session_state.audit=["Datos restaurados al archivo inicial"]
            st.rerun()
else:
    st.info("Para comenzar, cargue un archivo CSV o Excel. La plataforma permite arrastrar el archivo o seleccionarlo desde el explorador.")
