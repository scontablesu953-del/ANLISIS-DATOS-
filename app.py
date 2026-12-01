if not miss_cols: st.success("No se detectan valores faltantes.")
        else:
            impute_cols = st.multiselect("Columnas a imputar", miss_cols, default=miss_cols)
            method = st.selectbox("Método de imputación", ["Media", "Mediana", "Moda", "Valor constante", "Interpolación (series numéricas)", "Eliminar filas faltantes en columnas seleccionadas"])
            constant = st.text_input("Valor constante (si aplica)", value="0")
            if st.button("Aplicar imputación"):
                for col in impute_cols:
                    if method == "Media" and pd.api.types.is_numeric_dtype(df[col]): df[col] = df[col].fillna(df[col].mean())
                    elif method == "Mediana" and pd.api.types.is_numeric_dtype(df[col]): df[col] = df[col].fillna(df[col].median())
                    elif method == "Moda":
                        mode = df[col].mode(dropna=True)
                        if len(mode): df[col] = df[col].fillna(mode.iloc[0])
                    elif method == "Valor constante":
                        val = pd.to_numeric(constant, errors="coerce") if pd.api.types.is_numeric_dtype(df[col]) else constant
                        df[col] = df[col].fillna(val)
                    elif method == "Interpolación (series numéricas)" and pd.api.types.is_numeric_dtype(df[col]): df[col] = df[col].interpolate()
                    elif method == "Eliminar filas faltantes en columnas seleccionadas": df = df.dropna(subset=impute_cols)
                st.session_state.df_work = df
                log(f"Imputación aplicada: {method} en {', '.join(impute_cols)}")
                st.rerun()
            st.warning("Media, mediana e interpolación se aplican a columnas numéricas. Documente el criterio utilizado.")

    with tabs[3]:
        st.subheader("Detección y tratamiento de valores atípicos")
        numeric_cols = df.select_dtypes(include=np.number).columns.tolist()
        if not numeric_cols: st.info("No hay columnas numéricas.")
        else:
            out_col = st.selectbox("Variable numérica", numeric_cols, key="out_col")
            method_out = st.selectbox("Método de detección", ["IQR", "Z-score"])
            series = pd.to_numeric(df[out_col], errors="coerce").replace([np.inf, -np.inf], np.nan)
            if method_out == "IQR":
                multiplier = st.slider("Multiplicador del IQR", 0.5, 4.0, 1.5, 0.1)
                q1, q3 = series.quantile(.25), series.quantile(.75); iqr = q3-q1
                lower, upper = q1-multiplier*iqr, q3+multiplier*iqr
                mask = (series < lower) | (series > upper)
                rule = f"Q1 − {multiplier}×IQR / Q3 + {multiplier}×IQR"
            else:
                threshold = st.slider("Umbral absoluto Z", 1.0, 5.0, 3.0, 0.1)
                mean, std = series.mean(), series.std()
                z = (series-mean)/std if std and np.isfinite(std) else pd.Series(0, index=df.index)
                mask = z.abs() > threshold
                lower, upper = mean-threshold*std, mean+threshold*std
                rule = f"|Z| > {threshold}"
            mask = mask.fillna(False)
            st.write(f"**Regla:** {rule}")
            st.write(f"**Límites estimados:** {lower:.4g} a {upper:.4g}")
            st.metric("Observaciones identificadas", int(mask.sum()))
            st.dataframe(df.loc[mask, [out_col]], use_container_width=True)
            action = st.selectbox("Tratamiento", ["Marcar (crear indicador)", "Winsorizar / limitar", "Eliminar filas atípicas", "No hacer cambios"])
            if st.button("Aplicar tratamiento de atípicos"):
                if action == "Marcar (crear indicador)":
                    flag = f"{out_col}_atipico"; df[flag] = mask
                    log(f"Indicador de atípicos creado: {flag} con {method_out}")
                elif action == "Winsorizar / limitar":
                    df[out_col] = df[out_col].clip(lower, upper)
                    log(f"Winsorización de '{out_col}' entre {lower:.4g} y {upper:.4g} usando {method_out}")
                elif action == "Eliminar filas atípicas":
                    df = df.loc[~mask].copy(); log(f"Eliminadas {int(mask.sum())} filas atípicas en '{out_col}' usando {method_out}")
                else: log("Tratamiento de atípicos: sin cambios")
                st.session_state.df_work = df
                st.rerun()
            st.subheader("Resumen tipo boxplot")
            st.dataframe(series.describe().to_frame(name=out_col), use_container_width=True)
            st.caption("Se evita una biblioteca gráfica externa en esta sección para reducir errores de instalación.")

    with tabs[4]:
        st.subheader("Visualizaciones (sin Plotly)")
        chart_type = st.selectbox("Tipo de gráfico", ["Histograma", "Dispersión", "Barras", "Línea", "Correlación"])
        numeric_cols = df.select_dtypes(include=np.number).columns.tolist()
        all_cols = list(df.columns)
        if chart_type == "Histograma" and numeric_cols:
            x = st.selectbox("Variable", numeric_cols, key="hist_x")
            bins = st.slider("Número de intervalos", 5, 100, 30)
            hist = pd.cut(df[x].dropna(), bins=bins).value_counts().sort_index()
            hist_df = pd.DataFrame({"Intervalo": hist.index.astype(str), "Frecuencia": hist.values}).set_index("Intervalo")
            st.bar_chart(hist_df)
        elif chart_type in ["Dispersión", "Línea"] and len(numeric_cols) >= 2:
            x = st.selectbox("Eje X", numeric_cols, key="chart_x")
            y = st.selectbox("Eje Y", numeric_cols, key="chart_y")
            plot_df = df[[x, y]].dropna().set_index(x)
            if chart_type == "Línea": st.line_chart(plot_df[y])
            else: st.scatter_chart(df[[x, y]].dropna(), x=x, y=y)
        elif chart_type == "Barras":
            cat = st.selectbox("Categoría", all_cols, key="bar_cat")
            if numeric_cols:
                y = st.selectbox("Valor numérico", numeric_cols, key="bar_val")
                agg = st.selectbox("Agregación", ["Promedio", "Suma", "Conteo", "Mediana"])
                grouped = df.groupby(cat, dropna=False)[y]
                if agg == "Promedio": result = grouped.mean()
                elif agg == "Suma": result = grouped.sum()
                elif agg == "Conteo": result = grouped.count()
                else: result = grouped.median()
                st.bar_chart(result)
        elif chart_type == "Correlación":
            if len(numeric_cols) >= 2: st.dataframe(df[numeric_cols].corr().round(3), use_container_width=True)
            else: st.info("Se requieren al menos dos columnas numéricas.")
        else:
            st.info("Seleccione variables numéricas disponibles para construir el gráfico.")

    with tabs[5]:
        st.subheader("Exportación")
        st.dataframe(df.head(100), use_container_width=True)
        csv_bytes = df.to_csv(index=False).encode("utf-8-sig")
        st.download_button("⬇️ Descargar CSV procesado", csv_bytes, file_name="datos_procesados.csv", mime="text/csv")
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Datos procesados")
            pd.DataFrame({"Registro de proceso": st.session_state.audit or ["Sin transformaciones"]}).to_excel(writer, index=False, sheet_name="Bitacora")
            prof = pd.DataFrame({"Tipo": df.dtypes.astype(str), "Faltantes": df.isna().sum(), "% faltantes": df.isna().mean()*100})
            prof.to_excel(writer, sheet_name="Perfil", index=True)
        st.download_button("⬇️ Descargar Excel procesado + bitácora", excel_buffer.getvalue(), file_name="datos_procesados.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        st.subheader("Bitácora de transformaciones")
        st.write(st.session_state.audit or ["Sin transformaciones registradas"])
        if st.button("Restaurar archivo inicial"):
            st.session_state.df_work = st.session_state.df_original.copy()
            st.session_state.audit = ["Datos restaurados al archivo inicial"]
            st.rerun()
else:
    st.info("Para comenzar, cargue un archivo CSV o Excel. Puede arrastrarlo o seleccionarlo desde el explorador.")
