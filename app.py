import streamlit as st
import pandas as pd
import plotly.express as px
import datetime

# Configurazione della pagina ad alto impatto visivo (Layout Wide)
st.set_page_config(
    page_title="Aircraft Turnaround Optimizer",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Stile CSS personalizzato per la Dark Mode aziendale
st.markdown("""
    <style>
    .main-title { font-size: 38px; font-weight: 700; color: #38bdf8; margin-bottom: 5px; }
    .subtitle { font-size: 16px; color: #94a3b8; margin-bottom: 30px; }
    .metric-box { background-color: #0f172a; padding: 15px; border-radius: 8px; border: 1px solid #1e293b; }
    </style>
    """, unsafe_allow_html=True)

st.markdown('<div class="main-title">✈️ Aircraft Turnaround Optimizer & CPM Simulator</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Decision Support System aziendale basato sulla ricerca operativa e l\'analisi del cammino critico</div>', unsafe_allow_html=True)

# --- SIDEBAR: INPUT DEI DATI OPERATIVI ---
st.sidebar.header("🔧 Parametri di Handling & Ritardi")
st.sidebar.markdown("Modifica le durate o applica ritardi operativi per testare la resilienza della flotta.")

# Definizione del dizionario delle attività con i dati base e i predecessori logici (Standard IATA)
base_tasks = {
    'A': {'name': 'Sbarco Passeggeri (Disembarkation)', 'duration': 15, 'preds': []},
    'B': {'name': 'Scarico Bagagli Arrivo (Unloading)', 'duration': 10, 'preds': []},
    'C': {'name': 'Rifornimento Carburante (Refueling)', 'duration': 15, 'preds': ['A']},
    'D': {'name': 'Pulizia Cabina & Catering', 'duration': 10, 'preds': ['A']},
    'E': {'name': 'Carico Bagagli Partenza (Loading)', 'duration': 12, 'preds': ['B']},
    'F': {'name': 'Imbarco Passeggeri (Boarding)', 'duration': 15, 'preds': ['C', 'D']},
    'G': {'name': 'Chiusura Portelloni & Pushback', 'duration': 3, 'preds': ['E', 'F']}
}

task_durations = {}
st.sidebar.subheader("Durate e Ritardi Effettivi")

# Generazione dinamica dei controlli nella barra laterale
for key, task in base_tasks.items():
    with st.sidebar.expander(f"Task {key} - {task['name']}"):
        base = st.slider(f"Durata Base (min)", min_value=1, max_value=30, value=task['duration'], key=f"base_{key}")
        delay = st.slider(f"Ritardo Applicato (min)", min_value=0, max_value=40, value=0, key=f"delay_{key}")
        task_durations[key] = base + delay

# --- MOTORE LOGICO MATEMATICO: ALGORITMO CPM ---
# Ordine topologico rigido per garantire la risoluzione sequenziale dei vincoli
topological_order = ['A', 'B', 'C', 'D', 'E', 'F', 'G']

es = {k: 0 for k in topological_order}
ef = {k: 0 for k in topological_order}
ls = {k: 0 for k in topological_order}
lf = {k: 0 for k in topological_order}

# 1. FORWARD PASS (Calcolo dei tempi minimi di inizio e fine)
for key in topological_order:
    preds = base_tasks[key]['preds']
    if not preds:
        es[key] = 0
    else:
        es[key] = max(ef[p] for p in preds)
    ef[key] = es[key] + task_durations[key]

# Il turnaround effettivo totale è determinato dal completamento dell'ultimo nodo della rete
actual_turnaround = ef['G']

# 2. BACKWARD PASS (Calcolo dei tempi massimi di inizio e fine)
lf['G'] = actual_turnaround
ls['G'] = lf['G'] - task_durations['G']

for key in reversed(topological_order[:-1]):
    # Trova i successori dell'attività corrente
    successors = [s for s, t in base_tasks.items() if key in t['preds']]
    if not successors:
        lf[key] = actual_turnaround
    else:
        lf[key] = min(ls[s] for s in successors)
    ls[key] = lf[key] - task_durations[key]

# 3. CALCOLO DELLO SLACK E IDENTIFICAZIONE DEL CAMMINO CRITICO
slack = {k: ls[k] - es[k] for k in topological_order}
is_critical = {k: "CRITICAL" if slack[k] == 0 else "OK" for k in topological_order}

# --- KPI DASHBOARD (PANNELLO METRICHE) ---
target_turnaround = 45
total_delay = max(0, actual_turnaround - target_turnaround)
financial_impact = total_delay * 80  # Standard Eurocontrol: €80 per minuto di ritardo

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("Target Turnaround", f"{target_turnaround} min")
with col2:
    color_alert = "normal" if total_delay == 0 else "inverse"
    st.metric("Actual Turnaround", f"{actual_turnaround} min", delta=f"+{total_delay} min" if total_delay > 0 else None, delta_color=color_alert)
with col3:
    st.metric("Ritardo Totale Accumulato", f"{total_delay} min")
with col4:
    st.metric("Impatto Finanziario Stimato", f"€ {financial_impact:,}", delta=f"Costo di Rete Eurocontrol" if financial_impact > 0 else None)

st.markdown("---")

# --- VISUALIZZAZIONE GRAFICA: INTERACTIVE GANTT CHART ---
st.subheader("📊 Diagramma di Gantt & Sequenziamento Operazioni")

# Costruzione del dataset fittizio temporale richiesto da Plotly per la timeline
base_time = datetime.datetime(2026, 5, 30, 12, 0, 0)
gantt_data = []

for key in topological_order:
    start_time = base_time + datetime.timedelta(minutes=es[key])
    end_time = base_time + datetime.timedelta(minutes=ef[key])
    gantt_data.append(dict(
        Task=f"({key}) {base_tasks[key]['name']}",
        Start=start_time,
        Finish=end_time,
        Status=is_critical[key],
        Slack=f"{slack[key]} min"
    ))

df_gantt = pd.DataFrame(gantt_data)

# Configurazione del grafico con colori differenziati per il percorso critico
fig = px.timeline(
    df_gantt, 
    x_start="Start", 
    x_end="Finish", 
    y="Task", 
    color="Status",
    color_discrete_map={"CRITICAL": "#ef4444", "OK": "#10b981"},
    hover_data=["Slack"]
)
fig.update_yaxes(autorange="reversed")
fig.update_layout(
    xaxis_title="Timeline Turnaround (Minuti Relativi)",
    yaxis_title="",
    paper_bgcolor='rgba(0,0,0,0)',
    plot_bgcolor='rgba(0,0,0,0)',
    font=dict(color="#f8fafc"),
    legend_title_text="Stato Operativo"
)
st.plotly_chart(fig, use_container_width=True)

# --- TABELLA ANALITICA DEI DATI ---
st.subheader("📋 Matrice di Analisi dei Vincoli Temporali")

data_matrix = []
for key in topological_order:
    data_matrix.append({
        "ID": key,
        "Attività": base_tasks[key]['name'],
        "Durata Totale (min)": task_durations[key],
        "Early Start (ES)": es[key],
        "Early Finish (EF)": ef[key],
        "Late Start (LS)": ls[key],
        "Late Finish (LF)": lf[key],
        "Slack (Margine)": slack[key],
        "Stato": is_critical[key]
    })

df_matrix = pd.DataFrame(data_matrix)

# Funzione per colorare condizionalmente le righe critiche direttamente nella UI di Streamlit
def style_critical_rows(row):
    if row['Stato'] == 'CRITICAL':
        return ['background-color: #451a1a; color: #fca5a5'] * len(row)
    return ['background-color: #0f172a; color: #e2e8f0'] * len(row)

st.dataframe(
    df_matrix.style.apply(style_critical_rows, axis=1),
    use_container_width=True,
    hide_index=True
)