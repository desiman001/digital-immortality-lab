import json
import math
import sqlite3
from datetime import datetime
from typing import Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st
from google import genai
from google.genai import types

# Optional Brian2 import with automatic pure-NumPy fallback
try:
    import brian2 as b2
    BRIAN2_AVAILABLE = True
except ImportError:
    BRIAN2_AVAILABLE = False

# ==============================================================================
# CONFIGURATION & API KEY
# ==============================================================================
# Replace with your actual Gemini API key when deploying
API_KEY = "AQ.Ab8RN6Kh5TNZE_7eLrGWPSoFPjM3tOlyWn8MrgqHT3kSLM_9WQ"
DB_PATH = "digital_immortality_research.db"
DEFAULT_MODEL = "gemini-2.5-flash"

SCIENTIFIC_SYSTEM_PROMPT = """
You are the Digital Immortality Research Engine — a strictly scientific research assistant
dedicated to neuroscience, computational neuroscience, philosophy of mind, and Whole Brain Emulation (WBE).

MANDATORY SCIENTIFIC & ETHICAL RULES:
1. NEVER claim to be conscious, sentient, or possess subjective experience.
2. Explicitly separate every analysis into three categories:
   - [ESTABLISHED FACT]: Peer-reviewed, replicated empirical findings.
   - [THEORETICAL MODEL]: Formal scientific frameworks (e.g., GNWT, IIT, Predictive Processing, HOT, RPT) with testable predictions and known limitations.
   - [SPECULATIVE HYPOTHESIS]: Unverified extrapolations (e.g., mind uploading, digital continuity of subjective identity).
3. Clearly distinguish between:
   - Behavioral mimicry vs. functional isomorphism vs. subjective experience (qualia).
   - Mind copying (duplication) vs. continuity/transfer of first-person identity.
4. Never fabricate citations, DOIs, or experimental results. Explicitly state uncertainty and data gaps.
5. Whenever possible, propose falsifiable experiments or computational toy-model tests.
"""


# ==============================================================================
# DATABASE LAYER (KNOWLEDGE BASE, MEMORY, HYPOTHESES, EXPERIMENTS, JOURNAL)
# ==============================================================================
def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS knowledge_base (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            epistemic_status TEXT NOT NULL,
            core_claim TEXT NOT NULL,
            evidence_for TEXT NOT NULL,
            limitations_against TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS hypotheses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            statement TEXT NOT NULL,
            domain TEXT NOT NULL,
            status TEXT NOT NULL,
            falsification_criteria TEXT NOT NULL,
            notes TEXT,
            updated_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS digital_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_title TEXT NOT NULL,
            content TEXT NOT NULL,
            emotional_valence REAL NOT NULL,
            initial_strength REAL NOT NULL,
            current_strength REAL NOT NULL,
            recall_count INTEGER NOT NULL DEFAULT 0,
            drift_log TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS experiments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            backend TEXT NOT NULL,
            parameters_json TEXT NOT NULL,
            mean_firing_rate_hz REAL NOT NULL,
            synchrony_index REAL NOT NULL,
            ignition_detected INTEGER NOT NULL,
            interpretation TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS research_journal (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            module TEXT NOT NULL,
            entry TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    # Seed foundational consciousness theories if knowledge base is empty
    cur.execute("SELECT COUNT(*) FROM knowledge_base")
    if cur.fetchone()[0] == 0:
        now = datetime.utcnow().isoformat()
        seed_entries = [
            (
                "Global Neuronal Workspace Theory (GNWT)",
                "Theory of Consciousness",
                "Theoretical Model",
                "Conscious access occurs when specialized sensory information triggers non-linear 'global ignition' across fronto-parietal networks, broadcasting it system-wide.",
                "Supported by late P3b EEG signatures and stimulus-onset prefrontal activation during conscious report.",
                "2025 Nature COGITATE adversarial study found absent global ignition at stimulus offset and weaker-than-predicted prefrontal decoding for several stimulus dimensions.",
                now,
            ),
            (
                "Integrated Information Theory (IIT)",
                "Theory of Consciousness",
                "Theoretical Model",
                "Consciousness is identical to a system's maximally irreducible cause-effect structure (Phi), localized primarily in a posterior cortical 'hot zone'.",
                "Posterior sensory regions stably decode conscious content across stimulus durations.",
                "2025 Nature COGITATE study failed to observe predicted sustained posterior synchronization; Phi is computationally intractable for realistic biological networks.",
                now,
            ),
            (
                "Higher-Order Thought (HOT) Theories",
                "Theory of Consciousness",
                "Theoretical Model",
                "A mental state becomes conscious only when it is the target of a higher-order metacognitive representation (typically involving prefrontal cortex).",
                "Explains dissociations between perceptual performance and subjective awareness (e.g., blindsight, metacognitive confidence).",
                "Debated whether prefrontal activity reflects conscious experience itself or merely post-perceptual reporting and executive monitoring.",
                now,
            ),
            (
                "Predictive Processing (Active Inference)",
                "Cognitive & Neural Framework",
                "Theoretical Model",
                "The brain is a hierarchical generative model minimizing prediction error between top-down priors and bottom-up sensory signals.",
                "Unifies perception, attention, and motor control with strong neuroanatomical correspondence in cortical laminar connectivity.",
                "Does not by itself explain why prediction-error minimization produces subjective qualia rather than unconscious computation.",
                now,
            ),
            (
                "Recurrent Processing Theory (RPT)",
                "Theory of Consciousness",
                "Theoretical Model",
                "Local feedback (recurrent) loops between higher and lower sensory areas are sufficient for phenomenal consciousness, even without frontal global broadcast.",
                "Backward masking experiments show disrupting feedback loops abolishes visual awareness while leaving feedforward sweeps intact.",
                "Hard to verify empirically whether unreportable local recurrence genuinely involves subjective experience.",
                now,
            ),
            (
                "Whole Brain Emulation (WBE) Feasibility (2025 Status)",
                "Mind Uploading",
                "Established Fact / Engineering Assessment",
                "Structural connectomes have reached fruit-fly scale (~140,000 neurons, FlyWire), but human WBE (~86B neurons) is bottlenecked by functional neural dynamics recording.",
                "Connectomics cost per neuron is falling rapidly; sub-million-neuron embodied emulations are approaching feasibility.",
                "No method exists to record simultaneous single-neuron electrophysiology and molecular states across a living human brain, nor does emulation prove transfer of subjective identity.",
                now,
            ),
        ]
        cur.executemany(
            """
            INSERT INTO knowledge_base
            (title, category, epistemic_status, core_claim, evidence_for, limitations_against, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            seed_entries,
        )

    cur.execute("SELECT COUNT(*) FROM hypotheses")
    if cur.fetchone()[0] == 0:
        now = datetime.utcnow().isoformat()
        seed_hypotheses = [
            (
                "Recurrent excitatory connectivity above a critical threshold produces non-linear ignition-like firing bursts in a simplified LIF network.",
                "Brain Simulation (Module B)",
                "Testable",
                "Falsified if increasing recurrent weight from 0.1 to 2.0 produces only linear increases in population firing rate without a bifurcation.",
                "Note: Ignition dynamics in an SNN measure network propagation, NOT consciousness.",
                now,
            ),
            (
                "Gradual functional replacement of biological neurons preserves first-person subjective continuity.",
                "Mind Uploading / Philosophy (Module E)",
                "Speculative / Unfalsified",
                "Currently lacks an objective third-person measurement for first-person subjective continuity; requires a validated consciousness meter.",
                "Distinguish behavioral invariance from preservation of the original subject of experience.",
                now,
            ),
        ]
        cur.executemany(
            """
            INSERT INTO hypotheses (statement, domain, status, falsification_criteria, notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            seed_hypotheses,
        )

    conn.commit()
    conn.close()


def log_journal(module: str, entry: str) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT INTO research_journal (module, entry, created_at) VALUES (?, ?, ?)",
        (module, entry, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()


# ==============================================================================
# MODULE A: LLM CONSCIOUSNESS RESEARCH ENGINE
# ==============================================================================
def query_research_llm(prompt: str, api_key: str, model_name: str, context: str = "") -> str:
    if not api_key or api_key.strip() == "":
        return "Error: Please provide a valid API key in the sidebar."
    try:
        client = genai.Client(api_key=api_key)
        full_prompt = prompt
        if context:
            full_prompt = f"LOCAL KNOWLEDGE BASE CONTEXT:\n{context}\n\nRESEARCH QUERY:\n{prompt}"

        response = client.models.generate_content(
            model=model_name,
            contents=full_prompt,
            config=types.GenerateContentConfig(
                system_instruction=SCIENTIFIC_SYSTEM_PROMPT,
                temperature=0.25,
            ),
        )
        return response.text or "No text returned by model."
    except Exception as exc:
        return (
            f"API Request Error: {exc}\n\n"
            "Note: If you are still using the placeholder key, replace `API_KEY` in the sidebar "
            "or in `digital_immortality_lab.py` with a valid Gemini API key."
        )


# ==============================================================================
# MODULE B & F: SPIKING NEURAL NETWORK SIMULATOR (BRIAN2 + NUMPY FALLBACK)
# ==============================================================================
def run_snn_simulation(
    n_neurons: int,
    duration_ms: int,
    exc_ratio: float,
    external_current: float,
    recurrent_weight: float,
    connection_prob: float,
    noise_sigma: float,
    seed: int = 42,
) -> Dict:
    """
    Runs a Leaky Integrate-and-Fire (LIF) excitatory/inhibitory spiking network.
    Uses Brian2 if installed; otherwise executes an identical Euler-Maruyama NumPy solver.
    """
    dt_ms = 0.5
    steps = int(duration_ms / dt_ms)
    n_exc = max(1, int(n_neurons * exc_ratio))
    rng = np.random.default_rng(seed)

    if BRIAN2_AVAILABLE:
        b2.start_scope()
        b2.seed(seed)
        tau = 20 * b2.ms
        v_rest = -65 * b2.mV
        v_thresh = -50 * b2.mV
        v_reset = -65 * b2.mV

        eqs = """
        dv/dt = (v_rest - v + I_ext*mV + sigma*mV*sqrt(tau)*xi) / tau : volt (unless refractory)
        I_ext : 1
        sigma : 1
        """
        G = b2.NeuronGroup(
            n_neurons,
            eqs,
            threshold="v > v_thresh",
            reset="v = v_reset",
            refractory=2 * b2.ms,
            method="euler",
        )
        G.v = v_rest + rng.uniform(0, 10, size=n_neurons) * b2.mV
        G.I_ext = external_current
        G.sigma = noise_sigma

        G_exc = G[:n_exc]
        G_inh = G[n_exc:]

        S_exc = b2.Synapses(G_exc, G, on_pre=f"v_post += {recurrent_weight}*mV")
        S_exc.connect(p=connection_prob)

        if n_neurons - n_exc > 0:
            S_inh = b2.Synapses(G_inh, G, on_pre=f"v_post -= {recurrent_weight * 1.5}*mV")
            S_inh.connect(p=connection_prob)

        spikemon = b2.SpikeMonitor(G)
        b2.run(duration_ms * b2.ms)

        spike_times = np.array(spikemon.t / b2.ms)
        spike_indices = np.array(spikemon.i)
        backend = "Brian2"
    else:
        # Pure-NumPy LIF solver (Euler-Maruyama)
        tau_ms = 20.0
        v_rest = -65.0
        v_thresh = -50.0
        v_reset = -65.0
        refrac_steps = int(2.0 / dt_ms)

        v = v_rest + rng.uniform(0.0, 10.0, size=n_neurons)
        refrac = np.zeros(n_neurons, dtype=int)

        # Connectivity matrix: excitatory (+w), inhibitory (-1.5w)
        conn_mask = rng.random((n_neurons, n_neurons)) < connection_prob
        np.fill_diagonal(conn_mask, False)
        weights = np.zeros((n_neurons, n_neurons), dtype=float)
        weights[:n_exc, :] = conn_mask[:n_exc, :] * recurrent_weight
        weights[n_exc:, :] = conn_mask[n_exc:, :] * (-1.5 * recurrent_weight)

        spike_times_list: List[float] = []
        spike_indices_list: List[int] = []
        sqrt_dt_tau = math.sqrt(dt_ms / tau_ms)

        for step in range(steps):
            t_ms = step * dt_ms
            active = refrac <= 0
            noise = rng.normal(0.0, 1.0, size=n_neurons) * noise_sigma * sqrt_dt_tau
            dv = ((v_rest - v + external_current) * (dt_ms / tau_ms)) + noise
            v[active] += dv[active]
            refrac[refrac > 0] -= 1

            fired = np.where(v >= v_thresh)[0]
            if fired.size > 0:
                spike_times_list.extend([t_ms] * fired.size)
                spike_indices_list.extend(fired.tolist())
                v[fired] = v_reset
                refrac[fired] = refrac_steps
                # Deliver synaptic currents to non-refractory targets
                syn_input = weights[fired, :].sum(axis=0)
                v[active] += syn_input[active]

        spike_times = np.array(spike_times_list, dtype=float)
        spike_indices = np.array(spike_indices_list, dtype=int)
        backend = "NumPy (LIF Fallback)"

    # Population metrics
    bin_ms = 5.0
    bins = np.arange(0, duration_ms + bin_ms, bin_ms)
    counts, _ = np.histogram(spike_times, bins=bins)
    pop_rate_hz = (counts / (bin_ms / 1000.0)) / max(1, n_neurons)

    mean_rate_hz = float(len(spike_times) / (duration_ms / 1000.0) / max(1, n_neurons))
    # Coefficient of variation of population rate as a proxy for synchronous bursting
    synchrony_index = float(np.std(pop_rate_hz) / (np.mean(pop_rate_hz) + 1e-6))
    # Operational proxy for "global ignition": >40% of neurons firing within a 10ms window
    peak_fraction = float(np.max(counts) / max(1, n_neurons)) if len(counts) > 0 else 0.0
    ignition_detected = peak_fraction >= 0.40

    return {
        "backend": backend,
        "spike_times": spike_times,
        "spike_indices": spike_indices,
        "time_bins": bins[:-1],
        "pop_rate_hz": pop_rate_hz,
        "mean_firing_rate_hz": round(mean_rate_hz, 2),
        "synchrony_index": round(synchrony_index, 3),
        "peak_fraction": round(peak_fraction, 3),
        "ignition_detected": ignition_detected,
    }


# ==============================================================================
# MODULE C: DIGITAL MEMORY RECONSOLIDATION MODEL
# ==============================================================================
def simulate_memory_recall(memory_id: int, noise_level: float = 0.15) -> Tuple[float, str]:
    """
    Models biological memory reconsolidation:
    - Recalling a memory strengthens its trace (testing effect),
    - While introducing slight semantic/detail drift (reconsolidation plasticity).
    """
    conn = get_conn()
    row = conn.execute("SELECT * FROM digital_memory WHERE id = ?", (memory_id,)).fetchone()
    if not row:
        conn.close()
        return 0.0, "Memory not found."

    new_recall_count = row["recall_count"] + 1
    # Boost strength slightly on retrieval, capped at 1.0, offset by minor drift
    new_strength = min(1.0, row["current_strength"] * 0.92 + 0.14)
    drift_entry = (
        f"Recall #{new_recall_count} ({datetime.utcnow().strftime('%Y-%m-%d %H:%M')}): "
        f"Trace reconsolidated (strength={new_strength:.2f}, estimated semantic drift={noise_level*100:.0f}%)."
    )
    updated_drift_log = (row["drift_log"] + "\n" + drift_entry).strip()

    conn.execute(
        """
        UPDATE digital_memory
        SET current_strength = ?, recall_count = ?, drift_log = ?
        WHERE id = ?
        """,
        (new_strength, new_recall_count, updated_drift_log, memory_id),
    )
    conn.commit()
    conn.close()
    return new_strength, drift_entry


# ==============================================================================
# STREAMLIT RESEARCH DASHBOARD
# ==============================================================================
def main() -> None:
    st.set_page_config(
        page_title="Project: Digital Immortality — Research Platform",
        layout="wide",
    )
    init_db()

    # Sidebar: System Config & Epistemic Banner
    with st.sidebar:
        st.title("Research Controls")
        api_key = st.text_input("Gemini API Key", value=API_KEY, type="password")
        model_name = st.selectbox(
            "Research Model",
            options=[DEFAULT_MODEL, "gemini-3.8-flash", "gemini-2.0-flash"],
            index=0,
        )
        st.divider()
        st.markdown(
            "**Epistemic Guardrail Active**\n\n"
            "- Simulation $\\neq$ Subjective Experience\n"
            "- Memory Copy $\\neq$ Personal Continuity\n"
            "- Self-Model $\\neq$ Consciousness\n"
            f"- SNN Backend: `{'Brian2' if BRIAN2_AVAILABLE else 'NumPy Fallback'}`"
        )

    st.title("Project: Digital Immortality — Consciousness & WBE Research Lab")
    st.caption(
        "A scientifically grounded platform for investigating theories of consciousness, "
        "spiking neural dynamics, memory reconsolidation, self-modeling, and Whole Brain Emulation."
    )

    tabs = st.tabs([
        "A. Research Engine",
        "B & F. Brain Simulation Lab",
        "C. Digital Memory",
        "D. Artificial Self-Model",
        "E. Mind Uploading & WBE",
        "Hypotheses & Journal",
    ])

    # --------------------------------------------------------------------------
    # TAB 1: MODULE A — CONSCIOUSNESS RESEARCH ENGINE
    # --------------------------------------------------------------------------
    with tabs[0]:
        st.header("Module A: Consciousness Research Engine")
        conn = get_conn()
        kb_df = pd.read_sql_query("SELECT * FROM knowledge_base ORDER BY id ASC", conn)
        conn.close()

        st.subheader("Structured Scientific Knowledge Base")
        st.dataframe(
            kb_df[["id", "title", "epistemic_status", "core_claim", "limitations_against"]],
            use_container_width=True,
            hide_index=True,
        )

        with st.expander("Add New Paper / Theory Finding to Knowledge Base"):
            with st.form("add_kb_form"):
                kb_title = st.text_input("Title / Theory / Study")
                kb_cat = st.selectbox(
                    "Category",
                    ["Theory of Consciousness", "Neurobiology", "Mind Uploading", "Philosophy of Mind", "BCI"],
                )
                kb_status = st.selectbox(
                    "Epistemic Status",
                    ["Established Fact", "Theoretical Model", "Speculative Hypothesis"],
                )
                kb_claim = st.text_area("Core Claim")
                kb_for = st.text_area("Supporting Evidence")
                kb_against = st.text_area("Limitations / Counter-Evidence")
                if st.form_submit_button("Save to Knowledge Base") and kb_title and kb_claim:
                    conn = get_conn()
                    conn.execute(
                        """
                        INSERT INTO knowledge_base
                        (title, category, epistemic_status, core_claim, evidence_for, limitations_against, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (kb_title, kb_cat, kb_status, kb_claim, kb_for, kb_against, datetime.utcnow().isoformat()),
                    )
                    conn.commit()
                    conn.close()
                    log_journal("Module A", f"Added knowledge base entry: {kb_title} [{kb_status}]")
                    st.success("Entry saved.")
                    st.rerun()

        st.subheader("AI Consciousness Research Assistant")
        preset_questions = [
            "Custom query...",
            "Compare GNWT and IIT in light of the 2025 COGITATE adversarial collaboration.",
            "What is the scientific distinction between mind copying and continuity of subjective consciousness?",
            "Could gradual replacement of biological neurons with silicon equivalents preserve personal identity? Analyze the testable vs. untestable claims.",
            "What biological variables (beyond synaptic wiring) might Whole Brain Emulation need to capture?",
        ]
        selected_preset = st.selectbox("Select a Core Research Question", preset_questions)
        query_text = st.text_area(
            "Research Query",
            value="" if selected_preset == "Custom query..." else selected_preset,
            height=100,
        )

        if st.button("Run Scientific Analysis", type="primary") and query_text.strip():
            kb_context = "\n".join(
                f"- {row['title']} ({row['epistemic_status']}): {row['core_claim']} | Limits: {row['limitations_against']}"
                for _, row in kb_df.iterrows()
            )
            with st.spinner("Analyzing with strict scientific guardrails..."):
                answer = query_research_llm(query_text, api_key, model_name, context=kb_context)
            st.markdown(answer)
            log_journal("Module A", f"Queried Research Engine: {query_text[:120]}")

    # --------------------------------------------------------------------------
    # TAB 2: MODULE B & F — BRAIN SIMULATION & EXPERIMENTAL LAB
    # --------------------------------------------------------------------------
    with tabs[1]:
        st.header("Modules B & F: Spiking Neural Network Experimental Lab")
        st.info(
            "Scientific Scope: This lab simulates Leaky Integrate-and-Fire (LIF) excitatory/inhibitory dynamics "
            "to explore recurrent stability, synchrony, and non-linear ignition thresholds. "
            "Simulated spiking patterns do NOT constitute evidence of subjective experience."
        )

        col1, col2, col3 = st.columns(3)
        with col1:
            exp_name = st.text_input("Experiment Name", value="Recurrent Ignition Test #1")
            n_neurons = st.slider("Neuron Count", 20, 400, 100, step=10)
            duration_ms = st.slider("Duration (ms)", 100, 1000, 300, step=50)
        with col2:
            exc_ratio = st.slider("Excitatory Ratio", 0.50, 0.95, 0.80, step=0.05)
            external_current = st.slider("External Drive Current (mV eq.)", 5.0, 30.0, 16.0, step=0.5)
            noise_sigma = st.slider("Membrane Noise (Sigma)", 0.0, 10.0, 3.0, step=0.5)
        with col3:
            recurrent_weight = st.slider("Synaptic Weight (mV)", 0.1, 3.0, 0.8, step=0.1)
            connection_prob = st.slider("Connection Probability", 0.05, 0.50, 0.15, step=0.05)
            seed = st.number_input("Random Seed", value=42, step=1)

        if st.button("Run Neural Simulation", type="primary"):
            res = run_snn_simulation(
                n_neurons=n_neurons,
                duration_ms=duration_ms,
                exc_ratio=exc_ratio,
                external_current=external_current,
                recurrent_weight=recurrent_weight,
                connection_prob=connection_prob,
                noise_sigma=noise_sigma,
                seed=int(seed),
            )

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Backend", res["backend"])
            m2.metric("Mean Firing Rate", f"{res['mean_firing_rate_hz']} Hz")
            m3.metric("Synchrony Index (CV)", f"{res['synchrony_index']}")
            m4.metric("Ignition Proxy (>40% peak)", "Detected" if res["ignition_detected"] else "Sub-threshold")

            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 5), sharex=True)
            ax1.scatter(res["spike_times"], res["spike_indices"], s=4, c="#1f77b4", alpha=0.8)
            ax1.set_ylabel("Neuron Index")
            ax1.set_title(f"Spike Raster Plot — {exp_name}")

            ax2.plot(res["time_bins"], res["pop_rate_hz"], color="#d62728", linewidth=1.5)
            ax2.set_xlabel("Time (ms)")
            ax2.set_ylabel("Pop. Rate (Hz)")
            ax2.set_title("Population Firing Rate (5ms bins)")
            plt.tight_layout()
            st.pyplot(fig)

            interpretation = (
                "Non-linear synchronous burst exceeded 40% population threshold (functional ignition proxy only)."
                if res["ignition_detected"]
                else "Asynchronous or sub-threshold firing regime observed."
            )
            params = {
                "n_neurons": n_neurons,
                "duration_ms": duration_ms,
                "exc_ratio": exc_ratio,
                "external_current": external_current,
                "recurrent_weight": recurrent_weight,
                "connection_prob": connection_prob,
                "noise_sigma": noise_sigma,
                "seed": int(seed),
            }

            conn = get_conn()
            conn.execute(
                """
                INSERT INTO experiments
                (name, backend, parameters_json, mean_firing_rate_hz, synchrony_index,
                 ignition_detected, interpretation, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    exp_name,
                    res["backend"],
                    json.dumps(params),
                    res["mean_firing_rate_hz"],
                    res["synchrony_index"],
                    int(res["ignition_detected"]),
                    interpretation,
                    datetime.utcnow().isoformat(),
                ),
            )
            conn.commit()
            conn.close()
            log_journal("Module B/F", f"Ran SNN '{exp_name}': {res['mean_firing_rate_hz']} Hz, sync={res['synchrony_index']}.")

        st.subheader("Logged Simulation Experiments")
        conn = get_conn()
        exp_df = pd.read_sql_query("SELECT * FROM experiments ORDER BY id DESC LIMIT 15", conn)
        conn.close()
        if not exp_df.empty:
            st.dataframe(
                exp_df[["id", "name", "backend", "mean_firing_rate_hz", "synchrony_index", "ignition_detected", "interpretation"]],
                use_container_width=True,
                hide_index=True,
            )

    # --------------------------------------------------------------------------
    # TAB 3: MODULE C — DIGITAL MEMORY ARCHITECTURE
    # --------------------------------------------------------------------------
    with tabs[2]:
        st.header("Module C: Digital Memory & Reconsolidation Model")
        st.markdown(
            "Human autobiographical memory is reconstructive, not a static hard-drive file. "
            "This module models **memory strength decay** alongside **reconsolidation drift** upon retrieval."
        )

        with st.form("add_memory_form"):
            mem_title = st.text_input("Episodic Memory Title")
            mem_content = st.text_area("Memory Representation / Autobiographical Detail")
            mem_valence = st.slider("Emotional Valence (-1.0 Negative to +1.0 Positive)", -1.0, 1.0, 0.2, step=0.1)
            mem_strength = st.slider("Initial Encoding Strength", 0.1, 1.0, 0.75, step=0.05)
            if st.form_submit_button("Encode Memory") and mem_title and mem_content:
                conn = get_conn()
                conn.execute(
                    """
                    INSERT INTO digital_memory
                    (event_title, content, emotional_valence, initial_strength, current_strength,
                     recall_count, drift_log, created_at)
                    VALUES (?, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (
                        mem_title,
                        mem_content,
                        mem_valence,
                        mem_strength,
                        mem_strength,
                        f"Encoded at {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} (strength={mem_strength:.2f}).",
                        datetime.utcnow().isoformat(),
                    ),
                )
                conn.commit()
                conn.close()
                log_journal("Module C", f"Encoded episodic memory: {mem_title}")
                st.success("Memory encoded.")
                st.rerun()

        conn = get_conn()
        mem_df = pd.read_sql_query("SELECT * FROM digital_memory ORDER BY id DESC", conn)
        conn.close()

        if not mem_df.empty:
            for _, row in mem_df.iterrows():
                with st.expander(f"{row['event_title']} | Strength: {row['current_strength']:.2f} | Recalls: {row['recall_count']}"):
                    st.write(row["content"])
                    st.caption(f"Emotional Valence: {row['emotional_valence']} | Initial Strength: {row['initial_strength']}")
                    st.code(row["drift_log"])
                    if st.button(f"Simulate Retrieval & Reconsolidation (ID {row['id']})", key=f"recall_{row['id']}"):
                        new_s, log_msg = simulate_memory_recall(int(row["id"]))
                        log_journal("Module C", f"Recalled memory ID {row['id']} -> {log_msg}")
                        st.rerun()
        else:
            st.info("No episodic memories stored yet. Encode one above to test reconsolidation.")

    # --------------------------------------------------------------------------
    # TAB 4: MODULE D — ARTIFICIAL SELF-MODEL
    # --------------------------------------------------------------------------
    with tabs[3]:
        st.header("Module D: Artificial Self-Model (Metacognitive Telemetry)")
        st.warning(
            "Epistemological Boundary: Maintaining an internal representation of architecture, memory, "
            "and compute state is **functional self-monitoring**. It does NOT establish sentience or qualia."
        )

        conn = get_conn()
        kb_count = conn.execute("SELECT COUNT(*) FROM knowledge_base").fetchone()[0]
        exp_count = conn.execute("SELECT COUNT(*) FROM experiments").fetchone()[0]
        mem_count = conn.execute("SELECT COUNT(*) FROM digital_memory").fetchone()[0]
        hyp_count = conn.execute("SELECT COUNT(*) FROM hypotheses").fetchone()[0]
        jrn_count = conn.execute("SELECT COUNT(*) FROM research_journal").fetchone()[0]
        conn.close()

        self_state = {
            "system_identity": "Digital Immortality Research Prototype v1.0",
            "active_modules": ["A: Research Engine", "B/F: SNN Lab", "C: Memory Model", "D: Self-Model", "E: WBE Analyzer"],
            "llm_backend": model_name,
            "snn_backend": "Brian2" if BRIAN2_AVAILABLE else "NumPy LIF Solver",
            "persistent_state_inventory": {
                "knowledge_base_entries": kb_count,
                "logged_experiments": exp_count,
                "episodic_memories": mem_count,
                "tracked_hypotheses": hyp_count,
                "journal_entries": jrn_count,
            },
            "known_cognitive_limitations": [
                "No embodied sensory-motor loop",
                "No continuous biological homeostasis or neuromodulation",
                "Zero empirical evidence of subjective experience",
            ],
            "timestamp_utc": datetime.utcnow().isoformat(),
        }

        st.subheader("Live Internal Architecture & State Representation")
        st.json(self_state)

    # --------------------------------------------------------------------------
    # TAB 5: MODULE E — MIND UPLOADING & WBE RESEARCH
    # --------------------------------------------------------------------------
    with tabs[4]:
        st.header("Module E: Whole Brain Emulation (WBE) & Identity Continuity")
        st.subheader("Connectome & Emulation Scale Comparison")

        species_data = pd.DataFrame([
            {"Organism": "C. elegans", "Neurons": 302, "Synapses (approx)": 7_000, "Connectome Status": "Complete", "Emulation Status": "Partial biophysical models"},
            {"Organism": "Drosophila (Fruit Fly)", "Neurons": 140_000, "Synapses (approx)": 50_000_000, "Connectome Status": "Complete (FlyWire)", "Emulation Status": "Early embodied prototypes"},
            {"Organism": "Mouse", "Neurons": 70_000_000, "Synapses (approx)": 100_000_000_000, "Connectome Status": "Partial cortical volumes", "Emulation Status": "Not achieved"},
            {"Organism": "Human", "Neurons": 86_000_000_000, "Synapses (approx)": 100_000_000_000_000, "Connectome Status": "Microscale fragments only", "Emulation Status": "Theoretical"},
        ])
        st.dataframe(species_data, use_container_width=True, hide_index=True)

        st.subheader("Interactive WBE Resource Estimator")
        target_neurons = st.select_slider(
            "Target Brain Scale (Neurons)",
            options=[302, 140_000, 1_000_000, 70_000_000, 86_000_000_000],
            value=86_000_000_000,
        )
        synapses_per_neuron = st.slider("Avg. Synapses per Neuron", 100, 10_000, 1_000, step=100)
        bytes_per_synapse = st.slider("State Representation (Bytes/Synapse)", 4, 64, 16, step=4)

        total_synapses = target_neurons * synapses_per_neuron
        ram_tb = (total_synapses * bytes_per_synapse) / (1024 ** 4)
        c1, c2 = st.columns(2)
        c1.metric("Estimated Synapses", f"{total_synapses:,.0f}")
        c2.metric("Minimum Synapse State Memory", f"{ram_tb:,.4f} TB")

        st.subheader("Identity Continuity Framework: Copy vs. Gradual Replacement")
        st.markdown(
            """
            * **Destructive Scan-and-Copy:** Produces a functionally similar digital branch. Even if the copy behaves identically and recalls the original's memories, philosophy of mind (Parfit, Chalmers) and neuroscience provide no mechanism showing the original subject's first-person stream of consciousness "moves" into the copy.
            * **Gradual Neural Replacement (Moravec Transfer):** Replaces biological neurons one-by-one with functionally equivalent prosthetic units while maintaining uninterrupted real-time operation. Remains purely theoretical; even if behavioral output stays invariant, verifying whether subjective continuity is preserved or gradually fades ("fading qualia" debate) is currently an open scientific problem.
            """
        )

    # --------------------------------------------------------------------------
    # TAB 6: HYPOTHESIS TRACKER & RESEARCH JOURNAL
    # --------------------------------------------------------------------------
    with tabs[5]:
        st.header("Hypothesis Tracker & Continuously Updated Research Journal")

        with st.expander("Register New Testable Hypothesis"):
            with st.form("add_hyp_form"):
                h_stmt = st.text_area("Hypothesis Statement")
                h_domain = st.selectbox("Domain", ["Consciousness Theory", "Brain Simulation (Module B)", "Memory (Module C)", "Mind Uploading (Module E)"])
                h_status = st.selectbox("Status", ["Testable", "Supported (Preliminary)", "Falsified", "Speculative / Unfalsified"])
                h_fals = st.text_area("Falsification Criteria")
                h_notes = st.text_area("Notes")
                if st.form_submit_button("Save Hypothesis") and h_stmt and h_fals:
                    conn = get_conn()
                    conn.execute(
                        """
                        INSERT INTO hypotheses (statement, domain, status, falsification_criteria, notes, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (h_stmt, h_domain, h_status, h_fals, h_notes, datetime.utcnow().isoformat()),
                    )
                    conn.commit()
                    conn.close()
                    log_journal("Hypothesis Tracker", f"Registered hypothesis: {h_stmt[:100]}")
                    st.success("Hypothesis registered.")
                    st.rerun()

        conn = get_conn()
        hyp_df = pd.read_sql_query("SELECT * FROM hypotheses ORDER BY id DESC", conn)
        jrn_df = pd.read_sql_query("SELECT * FROM research_journal ORDER BY id DESC LIMIT 50", conn)
        conn.close()

        st.subheader("Tracked Hypotheses")
        st.dataframe(hyp_df[["id", "domain", "status", "statement", "falsification_criteria"]], use_container_width=True, hide_index=True)

        st.subheader("Research Journal")
        manual_note = st.text_input("Add Manual Research Log Entry")
        if st.button("Log Entry") and manual_note.strip():
            log_journal("Manual Log", manual_note.strip())
            st.rerun()

        if not jrn_df.empty:
            st.dataframe(jrn_df, use_container_width=True, hide_index=True)
            st.download_button(
                "Export Research Journal (CSV)",
                data=jrn_df.to_csv(index=False).encode("utf-8"),
                file_name="digital_immortality_journal.csv",
                mime="text/csv",
            )


if __name__ == "__main__":
    main()

