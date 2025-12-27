import streamlit as st
import pandas as pd
import pydeck as pdk
from geopy.geocoders import Nominatim
from geopy.distance import geodesic
from streamlit_js_eval import get_geolocation
import time
from datetime import datetime

# --- CONFIGURAÇÃO ---
st.set_page_config(page_title="RotaExpress Pro: Logística & Custos", page_icon="💰", layout="wide")

# CSS adicionada no início para botões responsivos e aumento de fonte das métricas
st.markdown("""
    <style>
    /* Faz os botões ocuparem a largura total no celular */
    .stButton button {
        width: 100%;
        height: 3em;
        margin: 5px 0px;
    }
    /* Aumenta a fonte para leitura sob o sol */
    .stMetric label { font-size: 1.2rem !important; }
    </style>
    """, unsafe_allow_html=True)

# Inicializa geolocalizador
geolocator = Nominatim(user_agent="rota_express_financeiro_2025")

# --- FUNÇÕES CORE ---

@st.cache_data(show_spinner=False)
def obter_coords(endereco):
    try:
        time.sleep(1.1)
        loc = geolocator.geocode(endereco)
        return (loc.latitude, loc.longitude) if loc else None
    except:
        return None

def otimizar_rota_v2(ponto_inicial, lista_enderecos):
    pontos_validos = []
    progresso = st.progress(0)
    status_text = st.empty()
    
    for i, end in enumerate(lista_enderecos):
        status_text.text(f"📍 Geocodificando: {end}")
        c = obter_coords(end)
        if c:
            pontos_validos.append({'endereco': end, 'coords': c})
        progresso.progress((i + 1) / len(lista_enderecos))
    
    status_text.empty()
    progresso.empty()

    rota_ordenada = []
    atual_coords = ponto_inicial
    
    while pontos_validos:
        proximo = min(pontos_validos, key=lambda x: geodesic(atual_coords, x['coords']).km)
        proximo['dist'] = geodesic(atual_coords, proximo['coords']).km
        rota_ordenada.append(proximo)
        atual_coords = proximo['coords']
        pontos_validos.remove(proximo)
        
    return rota_ordenada

# --- INTERFACE ---

st.title("🚚 RotaExpress Pro + Gestão de Custos")
st.markdown("---")

# Inicializa estados de sessão
if 'concluidos' not in st.session_state: st.session_state['concluidos'] = {}
if 'minha_rota' not in st.session_state: st.session_state['minha_rota'] = None

col_input, col_mapa = st.columns([1, 2])

with col_input:
    # 1. CONFIGURAÇÕES DE CUSTO
    with st.expander("💳 Configuração de Custos", expanded=True):
        consumo_medio = st.number_input("Consumo Médio (km/L):", value=10.0, min_value=1.0)
        preco_combustivel = st.number_input("Preço do Combustível (R$):", value=5.80, min_value=0.0)

    # 2. ORIGEM E DESTINO
    with st.expander("📍 Roteiro", expanded=True):
        tipo_origem = st.radio("Origem:", ["📡 GPS", "⌨️ Endereço"])
        coords_origem = None
        
        if tipo_origem == "📡 GPS":
            loc = get_geolocation()
            if loc: coords_origem = (loc['coords']['latitude'], loc['coords']['longitude'])
        else:
            end_manual = st.text_input("Partida:", "Avenida Paulista, 1000, SP")
            if end_manual: coords_origem = obter_coords(end_manual)

        txt_entregas = st.text_area("Destinos (um por linha):", "Rua Augusta, 1500, SP\nParque Ibirapuera, SP\nShopping Eldorado, SP")
    
    if st.button("🚀 Calcular Rota e Custos", use_container_width=True):
        if coords_origem:
            lista = [e.strip() for e in txt_entregas.split('\n') if e.strip()]
            st.session_state['minha_rota'] = otimizar_rota_v2(coords_origem, lista)
            st.session_state['concluidos'] = {}
            st.session_state['origem_coords'] = coords_origem
        else:
            st.error("Defina a origem para começar!")

# 3. EXIBIÇÃO, MAPA E MÉTRICAS
if st.session_state['minha_rota']:
    rota = st.session_state['minha_rota']
    origem = st.session_state['origem_coords']
    
    # Cálculo de Métricas
    distancia_total = sum([p['dist'] for p in rota])
    custo_total = (distancia_total / consumo_medio) * preco_combustivel
    
    # Painel de Métricas
    m1, m2, m3 = st.columns(3)
    m1.metric("Distância Total", f"{distancia_total:.2f} km")
    m2.metric("Custo Estimado", f"R$ {custo_total:.2f}")
    m3.metric("Entregas", f"{len(st.session_state['concluidos'])} / {len(rota)}")

    with col_mapa:
        # Camadas do Mapa
        pontos_mapa = [{'lat': origem[0], 'lon': origem[1], 'nome': 'Início', 'cor': [255, 0, 0]}]
        caminho = [[origem[1], origem[0]]]
        
        for p in rota:
            status = p['endereco'] in st.session_state['concluidos']
            cor = [100, 100, 100] if status else [0, 200, 100]
            pontos_mapa.append({'lat': p['coords'][0], 'lon': p['coords'][1], 'nome': p['endereco'], 'cor': cor})
            caminho.append([p['coords'][1], p['coords'][0]])

        st.pydeck_chart(pdk.Deck(
            initial_view_state=pdk.ViewState(latitude=origem[0], longitude=origem[1], zoom=12, pitch=45),
            layers=[
                pdk.Layer('PathLayer', data=[{'path': caminho}], get_path='path', get_color=[0, 150, 255], width_min_pixels=3),
                pdk.Layer('ScatterplotLayer', data=pd.DataFrame(pontos_mapa), get_position='[lon, lat]', get_color='cor', get_radius=200)
            ]
        ))

    st.divider()
    
    # 4. LISTA DE ENTREGAS
    cols = st.columns(3)
    for i, p in enumerate(rota):
        with cols[i % 3]:
            finalizado = p['endereco'] in st.session_state['concluidos']
            with st.container(border=True):
                st.markdown(f"**{'✅' if finalizado else '📍'} Parada {i+1}**")
                st.write(p['endereco'])
                
                if not finalizado:
                    lat, lon = p['coords']
                    c1, c2, c3 = st.columns(3)
                    c1.link_button("🟦 Waze", f"https://waze.com/ul?ll={lat},{lon}&navigate=yes")
                    c2.link_button("🟩 Maps", f"https://www.google.com/maps/dir/?api=1&destination={lat},{lon}")
                    if c3.button("Confirmar", key=f"btn_{i}"):
                        st.session_state['concluidos'][p['endereco']] = datetime.now().strftime("%H:%M:%S")
                        st.rerun()
                else:
                    st.success(f"Entregue: {st.session_state['concluidos'][p['endereco']]}")

    # --- 5. RELATÓRIO E EXPORTAÇÃO ---
    if st.session_state['concluidos']:
        st.divider()
        st.subheader("📊 Relatório Final e Exportação")
        
        relatorio_data = []
        for p in rota:
            relatorio_data.append({
                "Parada": p['endereco'],
                "Status": "✅ Concluído" if p['endereco'] in st.session_state['concluidos'] else "⏳ Pendente",
                "Hora": st.session_state['concluidos'].get(p['endereco'], "-"),
                "KM Trecho": round(p['dist'], 2),
                "Custo Trecho (R$)": round((p['dist'] / consumo_medio) * preco_combustivel, 2)
            })
        
        df_rel = pd.DataFrame(relatorio_data)
        st.table(df_rel)
        
        csv = df_rel.to_csv(index=False).encode('utf-8-sig')
        st.download_button("📥 Baixar Relatório (CSV)", data=csv, file_name=f"logistica_{datetime.now().strftime('%d_%m_%Y')}.csv", mime='text/csv')

    if len(st.session_state['concluidos']) == len(rota):
        st.balloons()
        if st.button("Limpar e Reiniciar Sistema"):
            for k in list(st.session_state.keys()): del st.session_state[k]
            st.rerun()
            