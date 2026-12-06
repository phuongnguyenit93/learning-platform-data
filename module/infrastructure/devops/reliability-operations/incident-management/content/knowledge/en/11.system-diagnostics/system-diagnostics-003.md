# Prioritize Checks by Impact, Time, and Safety

## Learning Objectives

After this lesson, learners will be able to:

- Prioritize diagnostic checks during an incident based on **user impact**, **time to actionable decision**, and **safety for a degraded system**.
- Distinguish **evidence gathering**, **hypothesis testing**, and **mitigation/recovery** actions; know when these streams should run in parallel.
- Screen checks for risk: system load, data integrity, blast radius, reversibility, operational authority, and the risk of worsening the incident.
- Sequence tests with predictions, stop conditions, comparison evidence, and owners; re-prioritize when incident scope or confidence changes.
- Apply the method within **Incident Command**, update urgent communications, verify recovery, and capture lessons for blameless postmortems, runbooks, and response drills.

## 1. Why Can't We Run Every Check in Random Order?

When a service is failing, the list of suspects can be long: DNS, CDN, new release, database, cache, message broker, network, an external API, or the client itself. Every check consumes time and resources; some operations can also add load or mutate data. Meanwhile, users continue to be impacted.

Suppose orders are not being confirmed. The team has options: check journey completion rate (2 minutes), inspect consumer lag on a dashboard (3 minutes), read worker error logs (5 minutes), query the entire orders table in production (30 minutes and risk load), or replay thousands of dead-letter queue messages (risk duplicate processing). Choosing by preference or habit risks missing strong signals and performing risky steps before understanding impact.

Within **DEVOPS_INCIDENT_MANAGEMENT**, diagnostics serves a broader goal: detecting and classifying incidents, organizing Incident Command, investigating, mitigating, verifying recovery, and communicating. Therefore, **the best check is not necessarily the most detailed check**. It is the check that helps the team make a **useful decision** early, with **controlled risk**, proportionate to the ongoing impact.

> **Principle:** Pick the question to answer first, define what evidence will change a decision, and only then choose the tool and collection method. Do not prolong user impact just to achieve absolute certainty about root cause.

### 1.1. Three Activities That Coordinate but Must Be Named Properly

| Activity | Goal | Example | How to Evaluate |
| --- | --- | --- | --- |
| **Observation / evidence gathering** | Measure symptoms, scope, variation, or bottlenecks | View consumer lag metric by topic | Does the data answer the question and is it trustworthy? |
| **Hypothesis testing** | Differentiate competing causal mechanisms | Compare queue lag, worker errors, and config history | Which prediction is supported or weakened? |
| **Mitigation / recovery** | Reduce user impact and restore the journey | Roll back faulty worker release per runbook | Have completion rate and business correctness recovered? |

Rollback can simultaneously provide evidence about a related change, but **recovery after rollback does not automatically prove a single root cause**. In severe incidents, the Incident Commander may prioritize known-safe mitigations before all diagnostic steps are finished.

## 2. Three Prioritization Criteria: Impact, Time, and Safety

### 2.1. Impact: Does the Check Address What Is Harming Users?

Before opening technical dashboards, establish:

1. **Broken journey:** are users unable to log in, pay, receive order confirmation, or browse products?
2. **Severity and scope:** how many users, requests, or transactions are affected; which channels, regions, tenants, or features?
3. **Urgency:** is the incident spreading, risking data loss, transaction corruption, security exposure, or service objective breaches?
4. **Decision leverage:** will the check result change severity classification, mitigation choice, or recovery verification?

Impact must be measured by user outcomes, not a CPU graph alone. For instance, an API returning HTTP `202 Accepted` while thousands of orders stay `pending` is still a serious business issue. Conversely, elevated CPU while user journeys and SLIs remain steady may merit investigation without equal incident priority.

Severity levels and Incident Command activation thresholds **depend on organizational policy**. Do not assign SEV1 or SEV2 solely from a generic percentage threshold.

The **impact of the check itself** also matters: overly broad log queries can overload the observability backend; running a real test payment transaction can charge money or create duplicate state. A seemingly small check can cause major damage if it crosses sensitive business boundaries.

### 2.2. Time: Count Until a Decision Can Be Made

Total time required is not just command execution time:

```text
Time to decision
  = preparation + waiting for access/coordination
  + running the check + waiting for telemetry updates
  + reading/cross-checking results + deciding next step
```

Hypothetical example: a metrics query might execute in 10 seconds yet need 3 more minutes for the measurement window to stabilize; a configuration check might take 2 minutes if a dashboard exists, or longer if the owner is unknown. Estimate **time to actionable information**, rather than advertising command runtime as total diagnostic time.

Three key concepts:

- **Time to evidence:** how soon do we get a verifiable signal?
- **Time to mitigation:** how soon can we reduce impact once we have the signal?
- **Opportunity cost:** while checking, how many users/transactions remain impacted, and are we delaying a clearer mitigation?

If a 2-minute passive measurement distinguishes database issues from queue issues, it is usually worth doing before a 20-minute configuration audit. But if many transactions are failing and a standardized safe rollback exists, mitigation can be prioritized **in parallel** with reading metrics rather than waiting for all data.

### 2.3. Safety: Ask "What Happens If This Check Goes Wrong?"

Evaluate safety across dimensions:

| Risk Dimension | Question Before Acting |
| --- | --- |
| **Load and stability** | How much CPU, I/O, connections, log volume, queue depth, or request rate will the test add? |
| **Data integrity** | Could it create orders, charge money, send notifications, mutate state, or cause hard-to-reverse side effects? |
| **Blast radius** | One instance/small cohort or all of production, multiple regions, and all customers? |
| **Reversibility** | Can it be rolled back or aborted? Does undoing restore business data and state? |
| **Authority and coordination** | Who has permission to operate, who is accountable, and is the Incident Commander aware? |
| **Security and privacy** | Could collected data expose tokens, personal information, payment details, or secrets? |
| **Observability** | Are metrics/guardrails fast enough to detect side effects and stop in time? |

**Read-only does not mean zero-risk.** An unbounded `SELECT` on a large table still consumes CPU, I/O, and connections; enabling debug logging for all requests can fill disks or add latency. Therefore, even passive observation should bound time range, sample size, and scope.

### 2.4. Safety Conditions Are a Hard Gate, Not a Minor Penalty

An informative test that could double-charge real money, lose data, or add load to a saturated system **must never rank first just because it is "very fast."** Before comparing benefit and time, eliminate or defer actions exceeding acceptable risk.

Examples not to improvise during an incident:

- Replaying all backlogged messages without verifying idempotency and rate limits.
- Increasing test traffic against a saturated service or intentionally severing networks to "see if it reproduces."
- Running migrations, flushing regional caches, or editing data directly to test guesses.
- Querying sensitive data beyond necessary scope, or sharing traces containing credentials in public channels.

When production changes are truly required, use only vetted procedures, proper authority, clear operators, monitoring, and stop conditions. High-impact active tests belong in **staging or safely designed drills** after the incident.

## 3. A Practical Test-Selection Framework for the Incident Bridge

### Step 1. Frame a Decision-Linked Question

Do not start with "I know a command to inspect the database." Ask: "What result determines whether we roll back the worker or shift focus to investigating the queue?"

A good question describes two or more distinct decision paths:

> If consumers stopped processing, check worker health and rollback readiness. If consumers are still processing normally while queue arrivals outpace output, check load, processing speed, downstream health, and capacity limits.

That question shows **consumer throughput, lag, and errors** have high information value. Frontend DNS configuration does not directly distinguish these two paths if order creation requests already reached the API.

### Step 2. List Hypotheses and Differentiating Predictions

You do not need an infinite list. For each competing hypothesis, note *what you should see if true* and *what weakens it*.

| Hypothesis | Observable Prediction | Candidate Check |
| --- | --- | --- |
| Worker stopped running after rollout | Active consumer count drops, deployment restarts/crashes rise, enqueues continue | Consumer dashboard, rollout status, worker logs |
| Worker's downstream is slow | Active consumers remain, downstream wait spans lengthen, throughput drops | Downstream traces and latency/error metrics |
| Producer emitting too many messages | Enqueue rate spikes abruptly, consumer throughput may remain unchanged | Producer rate, queue depth over time |
| Dashboard-only error | Business SLI and order states still complete; only metrics or labels changed | Cross-check an independent observation source |

A check that **differentiates multiple hypotheses** usually outranks a check answering only a niche question, given equal safety.

### Step 3. Filter Out Unsafe Actions

Identify potential impact, required approvals, reversibility, affected data, and guardrails. If risk exceeds acceptable thresholds, pick a safer observation or defer to an isolated environment. Never let "information score" override the safety gate.

### Step 4. Rank the Remaining Checks

Use a concise table in the incident channel:

| Check | Decision Supported | Hypothetical Time | Safety | Priority Rationale |
| --- | --- | --- | --- | --- |
| Order completion rate and queue lag dashboard | Confirm true user impact and async bottleneck location | 2–3 min | High when dashboard exists | **First:** direct impact, fast, touches no production data |
| Consumer throughput/restarts by version | Separate stopped worker, capacity shortage, and processing errors | 3–5 min | High using existing telemetry | **Next:** selects investigation branch |
| Bounded worker error log filter by time/worker | Find config, connection, or input data errors | 4–6 min | High if query is bounded | **Next:** verifies mechanism |
| Release and config diff | Spot related changes, prepare mitigation | 5–8 min | High if read-only | **Parallel:** useful when errors started near rollout |
| Roll back worker per runbook | Mitigate impact when evidence supports it | System-dependent | Requires risk/authority check | **Recovery action:** IC decides based on impact; monitor outcome |
| Full scan of orders table on primary DB | Count pending orders via broad query | Unpredictable | Can induce heavy load | **Defer:** prefer dashboards, replicas, or bounded queries |
| Replay entire dead-letter queue | Attempt to increase completed orders | Unpredictable | Risk of duplicates and overload | **Do not use for diagnostics:** only execute per safe recovery procedure |

**Timeframes are hypothetical examples for ranking practice, not standard SLOs or operation times.** Order may change if telemetry is untrustworthy, impact is spreading, or a better emergency mitigation exists.

### Step 5. Record Results, Stop on Time, and Re-Rank

Every check needs a **stop condition** before starting. Example: "Within at most 5 minutes, pull consumer lag and restart counts. If metrics are delayed or missing, switch to bounded logs and deployment status; do not query indefinitely."

After each result, record:

1. **Actual observation** with source, timestamp, dataset, and quality.
2. **Hypotheses supported/weakened** and remaining unknowns.
3. **Decision or next step**; who owns it.
4. **Updated impact** on users and system, and whether severity needs adjustment.

Old checks do not keep their priority by default. If data loss is discovered, shift from latency optimization to consistency preservation; if rollback restores the main flow, deep analyses can move to the postmortem.

## 4. Fast Decision Rules Under Time Pressure

A helpful mnemonic is **Safety → Impact → Information → Time → Decision**.

```mermaid
flowchart TD
    A[Observe incident and measure user impact] --> B{Risk of spreading or data loss?}
    B -- Yes --> C[IC prioritizes mitigation and data preservation per runbook]
    B -- Unclear/No --> D[Write decision question and competing hypotheses]
    C --> D
    D --> E[List candidate checks and differentiating signals]
    E --> F{Safe enough and within authority?}
    F -- No --> G[Defer, replace with safe observation or post-incident drill]
    F -- Yes --> H[Rank by impact, information value, and time]
    G --> H
    H --> I[Run bounded check with owner]
    I --> J{Data reliable enough?}
    J -- No --> K[Note blind spot, switch measurement source]
    K --> H
    J -- Yes --> L[Make decision, mitigate if appropriate]
    L --> M[Measure end-to-end recovery and re-rank priorities]
```

### 4.1. Avoid "Pseudo-Scientific Scoring"

A numeric table can help compare options, but scores like 8.2/10 often project false precision without hard data. During an incident, favor transparent qualitative ranking: **unacceptable risk** (exclude), **answers current decision or not**, **fast/slow**, **high/low differentiating value**.

If your organization uses its own scoring framework, a **decision matrix** with pre-agreed rules and weights works if assumptions are stated. For example, a 1-minute check that only reports "CPU high" may be less valuable than a 3-minute check showing "workers stopped running after rollout"; value lies in the **decision supported**, not raw speed.

### 4.2. When to Run in Parallel vs. Sequentially?

**Run in parallel** independent, load-bounded, non-mutating observations, such as:

- Investigator A checks journey completion rate and queue lag.
- Investigator B reviews release/config timeline.
- Investigator C inspects worker logs filtered by time and version.

**Run sequentially with coordination** potentially conflicting changes, such as service rollback, scaling replicas, shifting traffic, toggling feature flags, or tuning timeouts. Changing multiple things simultaneously makes it hard to tell what helped and increases secondary incident risk. The Incident Commander needs visibility into active changes and stop conditions.

In small teams, one person may hold multiple roles; what matters is **a single source of truth for decisions** and avoiding unowned actions.

## 5. Classifying Checks by Real-World Risk

| Check Category | Examples | Conditions for Appropriateness |
| --- | --- | --- |
| **Existing observations** | SLIs, error budget, latency, consumer lag, sampled traces, standard logs | First choice in most incidents; verify freshness and correct labels |
| **Bounded reads** | Filter logs by trace ID, config diff, inspect anonymized sample orders | Bound time window, query size, access rights, and sensitive data |
| **Standardized synthetic/E2E checks** | Sandbox transactions, non-side-effect probes | Use test data only, rate-limited, no business state corruption |
| **Reversible changes** | Version rollback, disable feature flag, traffic shift per runbook | Has owner, IC coordination, guardrails, and reversion plan |
| **Data mutation or active load** | Message replay, manual order state edits, production load tests | High risk; requires dedicated recovery/drill procedures, idempotency and impact review |

This table is not blanket authorization. Safety depends on real infrastructure: a small query without an index can still full-scan a table; a rollback can hit schema incompatibility. Always verify environment limits before acting.

### 5.1. Specific Technical Questions

**Are metrics enough to act?** If metrics show consumer count dropping to 0 right after a rollout and order backlog climbing, that is a strong signal to check worker health; it is not yet enough to blame the rollout alone.

**Are traces representative?** Tracing is typically sampled. A single trace showing downstream errors does not prove that mechanism accounts for the entire incident. Cross-check aggregate counts and request cohorts.

**Can logs be delayed?** Yes. Compare event time against ingest time; "no logs seen" becomes counter-evidence only when the logging path has verified coverage.

**Is a DB query necessary?** Only when the business question cannot be answered from lower-impact sources. Prefer indexed queries, row/window limits, approved replicas, or pre-built reports. Never assume a replica is instantaneously consistent.

**Is rollback always safe?** Not always. Check schema compatibility, message contracts, in-flight states, data changes, caches, client versions, and partial rollback behavior.

## 6. Practice Case: API Returns Success While Orders Go Unconfirmed

> **All metrics, system names, and timestamps in this case are hypothetical**, illustrating check prioritization during an incident.

### 6.1. Context and Impact

An e-commerce platform has the following processing chain:

```mermaid
flowchart LR
    U[Customer] --> A[POST /orders]
    A --> D[(order-db)]
    A --> Q[[order-events queue]]
    Q --> W[order-worker]
    W --> P[payment-status service]
    W --> D
    W --> N[Notification service]
    N --> U
```

The API returns `202 Accepted` after recording the request and publishing an event to the queue. **Business success** is achieved only when the worker completes processing, the order state is valid, and the customer receives proper confirmation.

At **14:06**, support reports many orders stuck in `pending`. The order completion rate in the 5-minute monitoring window fell from around **99.2% to 76%**, while `POST /orders` HTTP `202` responses show no error spike. Queue lag is growing rapidly. An `order-worker` release began at **14:00**.

The coordinator does not yet know if workers stopped, downstream slowed down, or producer traffic surged. Some engineers propose replaying the queue; others want to query the entire database.

### 6.2. Initial Prioritization

The team builds a table before acting:

| Rank | Check | Impact – Time – Safety Rationale |
| --- | --- | --- |
| **1** | Compare order completion SLI, enqueue rate, consume rate, and queue lag on existing dashboards | Immediately checks real user impact and async bottleneck location; fast, touches no data |
| **2** | Check active consumers, restarts/readiness, and `order-worker` deploy timeline | Separates stopped workers from load backlog; low risk |
| **3** | Filter worker error logs within 10 minutes around the incident; sample a few traces/correlation IDs | Verifies mechanism; bounds query load and data exposure |
| **4** | Compare new config vs. previous version and rollback readiness | Prepares mitigation once evidence aligns; read-only |
| **Defer** | Full scan of `order-db` to count all statuses | Heavy on production, likely unnecessary to separate initial causes |
| **Do not test directly** | Replay entire DLQ or bulk-update `pending` statuses | Risks duplicate processing, double charging, and worsening load |

No check is assumed "guaranteed to take only 2 minutes." The coordinator re-evaluates based on available telemetry sources and real traffic.

### 6.3. Results and Second Ranking Pass

**14:09:** Dashboards show enqueue rate steady near **200 messages/min**, consume rate near **0**, and active consumers dropped from **4 to 0**. This weakens the "producer traffic surge" hypothesis and points toward consumers.

**14:11:** Deployment status shows new worker pods repeatedly failing readiness. Structured worker logs record a startup error due to missing configuration variable `PAYMENT_STATUS_ENDPOINT` in the new release. The previous configuration contained the value; the change scope aligns with when consumers stopped. The "worker failed to start after rollout" hypothesis is strongly supported, though we still verify the missing config is the actual mechanism preventing readiness.

**14:12:** With pending orders rising, the Incident Commander selects **rolling back the worker to a known-compatible version/config** per verified procedure. Operations checks schema/message compatibility and rollout settings first. Another team member continues monitoring user impact; deep trace reading drops from the top of the list because a clear mitigation decision is made.

**14:19:** Active consumers return, consume rate rises, and queue lag begins dropping; order completion rate also improves. However, `pending` orders remain and retries may be occurring. The team **does not declare full recovery yet**.

**14:30:** After an observation window suited to traffic, the backlog drains cleanly. The team reconciles order states and processing history, checks idempotency, indeterminate transactions, and unnotified customers. Only once business outcomes stabilize and backlogged cases are handled per runbook does the team confirm recovery level.

### 6.4. Why Did This Order Work?

The first checks answered **whether immediate action is needed**, **where the pipeline stopped**, and **which mechanism is supported**, without worsening the backlog. Broad DB queries or full queue replays would not support a rollback decision as quickly as consumer metrics and startup errors, while carrying far higher risk.

Pre- and post-rollback evidence supports the conclusion that the missing config was a **direct factor keeping workers unready** in this example. Deeper post-incident investigation must still answer: why the pipeline did not catch the missing config, why consumer count/queue lag alerts did not fire sooner, and whether runbooks instruct compatibility checks before rollback.

## 7. Practical Check Evaluation Template

Write a short entry per candidate, clear enough for another responder to see why to run it:

```yaml
# Example entry in incident notebook; not a production configuration
test_id: T-03
question: "Did consumers stop due to rollout or slow down due to downstream?"
hypotheses: ["worker not ready", "slow downstream"]
predicted_signal: >
  If worker is not ready, active consumers drop,
  restarts/readiness fail, and logs show startup errors.
source: "Worker health dashboard + service/time-filtered logs"
impact_relevance: "High: directly tied to order completion"
time_to_decision: "A few minutes if telemetry is available"
production_risk: "Low, bounded read-only observation"
safety_conditions:
  - "Do not enable global debug logging"
  - "Filter time, sample count, and mask sensitive data"
stop_condition: "Sufficient differentiating evidence or untrustworthy data source"
owner: "Investigator A"
next_decision: "Check rollback readiness if worker is not ready"
```

The template can be shortened during urgent incidents. What matters is that every check has a **decision question**, **prediction**, **identified risk**, **stop point**, and **owner**.

### 7.1. Targeted Metrics Query Examples

Assume Prometheus metrics with the names and labels below. These are **illustrative queries** and must be adapted to actual metric types, instrumentation, units, and labels:

```promql
# Rate of messages published to queue by producers over 5 minutes
sum(rate(queue_messages_published_total{
  queue="order-events"
}[5m]))
```

```promql
# Rate of messages successfully processed by consumers
sum(rate(queue_messages_processed_total{
  queue="order-events", result="success"
}[5m]))
```

```promql
# Messages waiting to be processed (assuming gauge exists)
sum(queue_messages_ready{
  queue="order-events"
})
```

Do not subtract `published` rate and `successful processed` rate as an exact measure of pending messages if the system has retries, requeues, dead-lettering, duplicates, batching, or telemetry lag. Understand broker semantics and metric definitions; in some systems, `in-flight` messages are excluded from `ready` yet still awaiting completion.

If metric dashboards fail, use broker and worker logs/telemetry with small query scopes. If both are missing, record "unknown" and update confidence rather than claiming consumers stopped solely because a metric is absent.

## 8. Prioritization in Incident Command and Communications

In severe incidents, roles can be divided as follows:

| Role | Responsibility for Check Sequencing |
| --- | --- |
| **Incident Commander (IC)** | Keep focus on user impact, assign responders, decide mitigation direction, prevent conflicting changes. |
| **Investigator** | Propose hypotheses, select high-differentiation checks, report confidence and missing data. |
| **Operations/Remediation lead** | Review risk, authority, compatibility, execute changes per runbook, monitor guardrails and rollback path. |
| **Communications lead** | Report impact, actions, knowns/unknowns, provide periodic updates without overstating cause. |
| **Scribe** | Log timeline, measurements, decisions to run/defer checks, change timestamps, and before/after outcomes. |

When staffing is small, one person may hold multiple roles. Still specify **who is allowed to alter production** and **who decides when a check or mitigation must stop**.

Example update during triage:

> **14:10 – Investigating and mitigating:** Users may experience delayed order confirmations since around 14:06, even though the order creation API still responds. Data shows queue processing speed dropped sharply; the team is checking consumer status and recent deployment changes. No root cause is concluded yet. The team is prioritizing safe restoration of the order pipeline and will continue updating on pending transactions.

Example after mitigation:

> **14:21 – Verifying recovery:** Consumers are active again following rollback, backlog is beginning to drain, and order completion rate is improving. Some transactions remain pending reconciliation; the team continues tracking final states and ensuring no duplicate processing before declaring full recovery.

Communication aims to align stakeholders on **impact**, **ongoing actions**, **certainty**, and **next verification steps**. Never announce "fixed" solely because health checks are green if users still cannot complete the journey.

## 9. What Triggers Re-Prioritization?

Check ordering must be refreshed whenever one of these signals appears:

- **Impact changes:** error rate climbs rapidly, more customer segments are affected, or signs of data loss or transaction corruption emerge.
- **Duration stretches:** a test waits too long, sample size is insufficient, metric pipelines lag, or a path yields low decision value.
- **Risk changes:** the system approaches saturation; a previously safe query now creates unacceptable load.
- **Better mitigation appears:** a standardized rollback or traffic shift can reduce impact faster than continuing exhaustive diagnostics.
- **Evidence contradicts prediction:** a hypothesis weakens and a new direction offers higher differentiation.
- **Substantial recovery achieved:** shift focus to backlog, transaction states, consistency, and post-incident deep dive.

For every reprioritization, log the reason and decision maker. This reduces confusion on the bridge call and helps the postmortem see what information the team had at each point.

### 9.1. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Picking checks by favorite tool | Misses direct impact data; wastes time in unrelated areas | Start with user journey and decision question |
| Always picking the fastest check | Early results that do not change actions | Weigh differentiating value and time to decision |
| Treating active experiments as better evidence | Induces extra errors and changes multiple conditions | Check metrics, traces, logs, and config diffs first |
| Believing "read-only" is always harmless | Overloads DB/observability, leaks data | Bound queries, permissions, and check side effects |
| Running multiple production changes concurrently | Cannot attribute effects; raises collision risk | Coordinate via IC; one change with clear owner and timeline |
| Treating one trace as representative of the whole incident | Biased by sampling, route, and region | Cross-check aggregate metrics and diverse cohorts |
| Focusing on root cause while impact grows | Slow recovery despite known-safe actions | Mitigate in parallel with investigation per severity |
| Treating green dashboards as recovered | Misses backlogs, stuck transactions, and business errors | Measure end-to-end SLIs, reconcile data, and monitor stability |

## 10. On-Call Checklist

Before running a check or mitigation action:

- [ ] Described the **affected user journey**, scope, timestamp, and severity per organizational policy.
- [ ] Stated explicitly **which decision depends on the check result**.
- [ ] Wrote a hypothesis, predictions, and evidence that would support or weaken it.
- [ ] Checked which hypotheses the test differentiates, versus merely producing non-actionable data.
- [ ] Estimated time to **decision**, including setup, telemetry lag, and evaluation.
- [ ] Reviewed risks to load, data, blast radius, privacy, permissions, and rollback capability; **did not bypass the safety gate**.
- [ ] Selected the narrowest check sufficient to answer the question; assigned owner and stop condition.
- [ ] Parallelized independent observations where appropriate; coordinated production mutations.
- [ ] Updated evidence log and priorities whenever impact, time, or certainty changed.
- [ ] After mitigation, verified **end-to-end business outcomes**, backlog, pending transactions, and stability over an adequate window.
- [ ] Recorded timeline, deferred checks, deferral reasons, telemetry limits, and improvements for runbooks/postmortems.

## 11. Practice Exercises and Hints

**Exercise 1 – Pick the first check.** An API reports 2% errors, yet mobile customers cannot complete checkout. You have 5 minutes to determine scope. Choose between: checking cluster-wide CPU, reviewing the payment funnel by mobile/web and HTTP/transaction state, or stress-testing the payment gateway.

**Hint:** Prioritize the funnel and transaction states to locate end-to-end impact; compare mobile vs. web to bound scope. Stress testing carries high risk before knowing the situation, and aggregate cluster CPU poorly differentiates business logic failures.

**Exercise 2 – Fast but unhelpful check.** A query returns 10,000 log lines in 30 seconds, while a dashboard takes 3 minutes to distinguish stopped queue consumers from slow downstream dependencies. Which do you pick?

**Hint:** If the dashboard has reliable data and changes the decision, it likely has higher value. Broad log queries easily create noise and load; restrict log queries by time, service, error type, and correlation ID when needed.

**Exercise 3 – Safety as a hard gate.** To test whether retries caused a backlog, someone proposes replaying all DLQ messages in production. Should you do this right away?

**Hint:** No. Replay can cause duplicate side effects and push load onto a degraded system. First inspect attempt counts, enqueue/consume rates, retry logs, and idempotency. Run recovery replays only per runbook with rate limits, monitoring, authority, and stop conditions, if truly necessary.

**Exercise 4 – Post-rollback priorities.** After rolling back the worker, consume rate rises, yet thousands of orders stay `pending`. Should you dig deeper into the config diff or verify order states first?

**Hint:** For recovery goals, first monitor backlog drain and business state completion, and reconcile uncertain transactions. Detailed analysis of why the config was missing can proceed once users are protected; track both workstreams explicitly.

**Exercise 5 – Impact escalates.** Initially only 0.2% of requests failed; while reading logs, evidence of data loss appears for one customer group. What must change?

**Hint:** Notify the IC, re-evaluate severity, and put data preservation first. Pause checks that risk additional writes, isolate per runbook if appropriate, preserve essential evidence, and initiate recovery per current policy.

---

**Remember:** In system diagnostics, choose checks by the **impact they help resolve**, **time to decision**, and **safety for degraded services**. Exclude operations exceeding acceptable risk, prioritize hypothesis-differentiating information, coordinate changes through Incident Command, and continuously update priorities as user state evolves. Declare recovery only after business outcomes stabilize; retain evidence and decisions to improve runbooks, blameless postmortems, and drills.
