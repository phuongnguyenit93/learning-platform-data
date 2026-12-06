# Formulate Testable Hypotheses Instead of Guessing Fixes

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish **observations**, **inferences**, **causal hypotheses**, **mitigation actions**, and **verified conclusions** during service incident investigations.
- Write a hypothesis with a technical mechanism, scope, measurable predictions, refutation signals, and a safe way to test it.
- Design checks using metrics, logs, distributed traces, configuration, and change events; handle incomplete or conflicting signals properly.
- Reduce trial-and-error changes in production by prioritizing evidence that differentiates competing hypotheses, controlling risk, and coordinating with **Incident Command**.
- Translate findings into decision logs, recovery verification, blameless postmortems, and runbook/drill improvements.

## 1. Why Is Fixing by Guesswork Dangerous?

When an incident happens, a team might see API p95 spike and immediately scale up replicas; see connection errors and raise timeouts; or see a recent release and roll back. Those actions *might* be right, but without testable reasoning, the team easily changes multiple variables at once, masks the bottleneck, or adds load through retries.

In service **incident management**, the top priority is **reducing user impact and recovering safely**. Methodical diagnostics speeds up action because each step answers a specific question. You do not need to wait for root cause to mitigate: for severe incidents, mitigation and investigation can run in parallel under Incident Commander coordination.

Five commonly conflated statement types must be named clearly:

| Statement Type | Checkout Incident Example | What to Avoid |
| --- | --- | --- |
| **Observation** | "In the last 5 minutes, checkout HTTP 5xx rate is 8% on dashboard X." | Omitting source, time window, sample size, and scope. |
| **Inference** | "Many requests appear to be waiting on downstream." | Presenting an inference as proven fact. |
| **Hypothesis** | "The new retry config in checkout increases calls to inventory and causes queue congestion." | Stating a mechanism without specifying predicted outcomes or refutation criteria. |
| **Action** | "Roll back retry configuration per runbook." | Assuming a successful action automatically proves the entire root cause. |
| **Confidence-qualified conclusion** | "After rollback, retries/request and latency dropped together; data supports retry amplification as a primary contributing factor." | Claiming certainty about a single cause when missing evidence remains. |

**"The server has high CPU" is an observation. "High CPU causes timeouts" is a hypothesis. "Adding CPU will fix timeouts" is a prediction to test.** Separating these three prevents jumping straight from a chart to an action.

## 2. A Good Hypothesis Must Be Falsifiable

A useful hypothesis does more than explain what was already seen; it must predict **a subsequent observation** whose absence lowers confidence in the hypothesis.

You can use this structure:

> **If** [mechanism X] is causing [symptom Y] within [scope/time Z], **then** when comparing [conditions/groups/windows], we will observe [signal P] and [signal Q]. **If we do not see** [P/Q] with reliable data, or we see [counter-evidence R], we will lower confidence and pivot investigation.

A complete hypothesis has six components:

1. **Symptom to explain:** which user error, on which endpoint/journey, starting when, and at what impact level?
2. **Causal mechanism:** e.g., retries increase fan-out → queues grow → timeouts. Explicitly state intermediate links, not just service names.
3. **Predicted scope:** which version, region, tenant, route, request type, or dependency type is affected?
4. **Expected signals:** which metrics, spans, logs, or config values should rise/fall; against what baseline?
5. **Refutation signals:** what observation, if reliably measured, makes the hypothesis unlikely?
6. **Test method and safety conditions:** how evidence will be gathered, who owns it, stop conditions, rollback plan, and evaluation criteria.

Examples of replacing vague claims with testable hypotheses:

| Initial Claim | Testable Hypothesis |
| --- | --- |
| "Database is broken." | "After the order-creation query change at 13:55, write queries on `order-db` spend longer waiting on locks; if true, failing requests will show long DB wait spans, lock waits will rise, and the same query on the old version will not show this behavior." |
| "Inventory is overloaded." | "The new `checkout-api` release retries up to three times for an inventory operation; if true, outbound attempts per checkout will increase specifically on the new version and drop after disabling that retry policy." |
| "Network is flaky." | "Traffic to a specific network zone shows rising TCP retransmissions and connection timeouts, while the same operation in other zones is normal; if true, errors will distribute by network path rather than business route." |
| "Cache is causing slowness." | "Cache hit rate for the checkout key group dropped after the TTL change, increasing DB queries per checkout and DB waits; key groups without TTL changes should be much less affected." |

Do not aim to "prove it at all costs." A test is most valuable when it **differentiates competing explanations**. A hypothesis can be partially true: initial timeouts and retry amplification can be two distinct links in the same incident.

### 2.1. Absence of Evidence Is Not Evidence of Absence

"No errors seen in logs" is not enough to refute a hypothesis if logs are sampled, delayed in the pipeline, at the wrong log level, affected by clock skew, or missing trace context across message queues. Before using *not seeing P* as counter-evidence, ask:

- **Must** the system emit P if the mechanism occurs?
- Is P collected completely for the right service, version, instance, region, and timeframe?
- Are requests failing before emitting metrics/logs being missed?
- Are sample volume and time resolution sufficient to observe a difference?

If these are not met, the proper status is **insufficient evidence**, not **refuted**.

### 2.2. Record Confidence Levels and How They Update

Instead of framing everything as binary "true/false," record **low / medium / high**, along with rationale and unknowns. For example:

- *Low:* only a config change occurred near the time of failure.
- *Medium:* traces show wait time at the suspected component repeatedly across multiple requests.
- *High:* a clear mechanism exists, matching behavior appears across multiple telemetry sources, exposed vs. unexposed groups differ, and post-mitigation behavior matches predictions.

These levels are communication guidelines, **not statistical probabilities**. If data is sparse or multiple changes happened together, confidence must reflect those limits.

## 3. Hypothesis Ledger: Keep Investigation Memory and Accountability

In incidents with multiple responders, a short table or log prevents repeating tests, promoting unverified hypotheses to facts, or losing decision rationale. Each hypothesis should have an ID, owner, and status.

Hypothetical record example (YAML format for illustration, **not a deployment config**):

```yaml
id: H-02
symptom: "Checkout p95 rising and many request timeouts"
scope: "Web checkout; region ap-southeast; checkout-api v2.10"
mechanism: >
  Retries to inventory-service increased from max 1 to 3 attempts,
  amplifying load and increasing inventory queueing.
predictions:
  - "Outbound inventory attempts / checkout increase in v2.10"
  - "Error traces show multiple inventory client spans per logical operation"
  - "After rolling back retry policy, attempts and queueing decrease"
would_weaken:
  - "Attempts / checkout unchanged despite complete instrumentation"
  - "Errors rose before retry policy took effect"
safe_check: >
  Compare metrics and traces of v2.10 vs. v2.9 for the same route,
  region, and time window; check configuration events.
owner: "Investigation lead"
confidence: "Medium - awaiting request and version comparison"
status: "Testing"
evidence: "Dashboards, trace IDs, and change events in incident timeline"
```

Values such as `v2.10` or `ap-southeast` are hypothetical examples. In practice, links and artifacts must point to the actual incident's data; never copy tokens or personal data into the ledger.

Useful statuses: **untested → testing → supported / weakened / refuted / inconclusive**. Record *what was measured* and *what changed confidence*. When a hypothesis is refuted, keep the result so others do not repeat the same path.

### 3.1. Competing Hypotheses Table

Suppose `checkout-api` is slow. Start with at most a few distinguishable hypotheses, rather than listing dozens of possibilities:

| ID | Plausible Mechanism | Differentiating Prediction | Weakening Evidence |
| --- | --- | --- | --- |
| H1 | `order-db` lock contention | DB write spans dominate duration, lock wait and transaction duration increase | DB spans and lock wait remain unchanged in error samples. |
| H2 | Checkout → inventory retries amplify load | Outbound attempts / checkout rise, especially on the version with new retry config | Attempts are stable, traces show no retries, and telemetry coverage is complete. |
| H3 | Genuine checkout traffic surge | Inbound checkout requests rise proportionally with outbound inventory attempts | Inbound checkout requests are flat while outbound attempts rise disproportionately. |

Do not spend all your time testing the most popular hypothesis. Choose the measurement that **differentiates H1/H2/H3 fastest with the lowest risk**.

## 4. Investigation Loop: From Symptom to Verifiable Decision

```mermaid
flowchart TD
    A[Measure user impact and severity] --> B[Maintain timeline and baseline]
    B --> C[Propose a few mechanism-based hypotheses]
    C --> D[Write predictions and refutation signals]
    D --> E{Safe, sufficiently differentiating check available?}
    E -- Yes --> F[Gather evidence or apply controlled change]
    E -- No --> G[Choose passive observation / mark unknown]
    G --> F
    F --> H{Does data support hypothesis?}
    H -- Yes --> I[Increase confidence, select appropriate mitigation]
    H -- No --> J[Lower confidence, revise or drop hypothesis]
    H -- Unclear --> K[Check telemetry quality and confounders]
    J --> C
    K --> D
    I --> L[Measure end-to-end recovery and log decision]
```

The diagram illustrates an evidence-driven learning loop. When impact is high, an **emergency mitigation** branch can execute early while investigators continue building hypotheses. Testing order depends on severity and runbooks.

### Step 1. Measure Symptoms at the User Boundary

Record the broken journey, completion rate, error rate, latency, start time, region/version, and affected cohort. Compare against a baseline for the same time of day or equivalent traffic conditions. Clearly define **business success**; HTTP `200` or `202` does not guarantee an asynchronous workflow has completed.

If organizational SLIs/SLOs and severity policies indicate a serious incident, activate Incident Command per policy: assign coordinator, operators, investigators, communications lead, and scribe. Do not let investigation compete with recovery priority.

### Step 2. Find the Divergence Point and Keep a Reference Clock

Compare healthy and failing requests for the same route, version, region, and nearby time; check which span starts slowing down, which queue grows, and which service is waiting downstream. Combine:

- **Metrics:** error rate, request rate, p95/p99, queue depth, connection pool, retry count, saturation, and business SLIs.
- **Distributed traces:** parent/child spans, fan-out, attempt counts, per-call latency, and critical path; note trace sampling rate.
- **Structured logs:** operation, error type, request/correlation ID, version, instance, and *redacted* state fields.
- **System changes:** deployments, feature flags, retry/timeout policies, autoscaling, schemas, resources, and provider status.

Place all facts on a single timeline with clear timezones and ingestion lag. Two events occurring together do not prove causation; intermediate mechanisms and controls are required.

### Step 3. Choose Checks by Information Value and Risk

Ask: **If the result is A, will we act differently than if the result is B?** If both outcomes lead to the same action, the test has low immediate decision value.

| Test Method | How to Apply | Limits to Record |
| --- | --- | --- |
| Passive observation | Read metrics, logs, traces, and change history. | Sampling, missing labels, cardinality, or telemetry lag can obscure signals. |
| Cohort/version comparison | Compare equivalent requests on old/new versions or affected/unaffected regions. | Cohorts differing in load, config, or user mix act as confounders. |
| Before/after comparison | Observe metrics before and after an approved change. | Traffic, autoscaling, or external events may change at the same time. |
| Canary or feature flag | Change one variable on a small scope with monitoring and rollback path. | Use only when runbook/IC approves after risk review; avoid adding impact. |
| Mitigation rollback | Return to a known-safe state when impact must be contained quickly. | Recovery after rollback supports association, not always a single root cause. |
| Safe synthetic transaction | End-to-end check using test data, sandbox, or idempotent requests. | Never generate duplicate real-money/real-order transactions or burst load in production. |

Do not run active fault-injection tests on a production system currently experiencing an incident just to confirm a hypothesis. Techniques like severing network links, blocking DBs, or injecting traffic belong in controlled drills, not live user-impacting response.

### Step 4. Set Criteria *Before* Looking at Results

To avoid cherry-picking evidence, predefine:

- **Primary metric:** e.g., inventory attempts per checkout, checkout completion rate, p95, and error rate.
- **Measurement window:** 5 minutes or a window suited to traffic rate and pipeline lag; enough requests for comparison.
- **Control:** unaffected version or group, pre-change baseline, other steps in the user journey.
- **Support/refutation criteria:** meaningful direction and magnitude of change; expected signals at intermediate links.
- **Guardrails:** error rate, saturation, backlog, transaction states, and user impact; who has authority to stop/rollback.

Avoid setting arbitrary thresholds after seeing the data. If sample size is too small, interpret as **inconclusive**.

### Step 5. Update Evidence Status and Decisions

Record results using the formula: **what was done → what was observed → narrowest justified conclusion → what remains unknown → next action**.

Example:

> "Comparing 20 traces on the same route across both versions shows the v2.10 cohort has more inventory attempts; per-version metrics trend in the same direction. This supports the retry amplification hypothesis. Why initial timeouts occurred is still unknown. Recommend rolling back the retry configuration to the pre-release value per runbook while monitoring checkout completion rate and backlog."

Do not assign exact percentage probabilities to hypotheses without an appropriate model and data. Keep unexpected results; they help narrow the investigation.

## 5. Hypothetical Case Study: Retries Amplify Checkout Failures

> **All systems, timestamps, and metrics below are hypothetical**, used to practice evidence-based reasoning. Do not use as real operational baselines.

### 5.1. Symptoms and Competing Hypotheses

At **14:05**, `POST /checkout` p95 increases from **0.8 seconds to 5.4 seconds**, and the error rate rises from **0.4% to 8.8%**. Users report checkout hanging or timing out. Inbound checkout traffic at the API boundary stays relatively steady around **300 requests/minute**. At **14:00**, `checkout-api` v2.10 was deployed, changing the retry policy for `inventory-service` from max **1** to max **3 attempts** (including the initial attempt).

Initial hypotheses:

- **H1 — Order-write DB bottleneck:** checkout waits on locks or connection pool at `order-db`.
- **H2 — Retry amplification:** the new checkout version makes multiple inventory calls per operation, growing inventory queues and driving up latency.
- **H3 — Genuine user traffic surge:** more new checkouts generate legitimate load slowing inventory, independent of the retry change.

All three are plausible at alert time. **Recent deploy history is a clue, not a conclusion.**

### 5.2. Pre-Check Predictions

| Hypothesis | Expected If True | Re-evaluate If Absent |
| --- | --- | --- |
| H1 | Checkout traces slow at `order-db`, DB lock wait/connection acquire rise concurrently | DB spans stay short, no saturation on failing transactions. |
| H2 | Inventory outbound attempts per checkout increase on v2.10; traces show retries; inventory queue/latency rise accordingly | Attempts ratio unchanged across versions and no retry traces despite full telemetry. |
| H3 | Valid user checkouts/sec or initiated orders rise, with proportional inventory calls | Checkout traffic flat while outbound inventory attempts rise disproportionately. |

To quantify retry amplification with Prometheus, an **illustrative** query is:

```promql
# Inventory calls per checkout request, approximated by rate
sum(rate(http_client_requests_total{
  service="checkout-api", peer_service="inventory-service"
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_total{
    service="checkout-api", route="/checkout"
  }[5m])),
  0.001
)
```

This query assumes each checkout requires exactly one logical inventory operation; if there are multiple branches or legitimate fan-out, adjust the denominator or use `logical_operation_id` to measure **attempts per logical operation**. Metric names and labels depend on actual instrumentation, and telemetry lag can desynchronize the two series. Do not use this formula to evaluate user journeys with asynchronous processing without designing corresponding measurements.

### 5.3. Evidence Collected

The team inspects metrics from the same region and request cohort, and collects successful/failing traces from both v2.9 and v2.10. Hypothetical data:

| Metric | 13:45 (pre-deploy) | 14:05 (during incident) | 14:20 (post-rollback) |
| --- | ---: | ---: | ---: |
| Checkout requests/min | 300 | 300 | 295 |
| Inventory attempts / logical checkout | 1.0 | 2.7 | 1.0 |
| Checkout p95 | 0.8 s | 5.4 s | 1.0 s |
| Checkout HTTP 5xx | 0.4% | 8.8% | 0.7% |
| Inventory p95 | 0.20 s | 1.90 s | 0.25 s |

In traces containing an `attempt_number` field, failed requests frequently show multiple inventory calls for the same `logical_operation_id`; on `order-db`, spans and lock-wait times do not increase. These findings:

- **Weaken H1:** no DB wait increase corresponding to checkout slowness, assuming sufficient trace and DB metric coverage.
- **Support H2:** attempts nearly tripled per operation while inbound user requests stayed flat; inventory queueing and latency rose together.
- **Weaken H3:** inbound traffic did not rise proportionally with outbound attempts. Still verify whether another load source calls inventory directly.

Important note: **H2 may be the amplification mechanism rather than the initial timeout trigger**. Even when retries worsen an incident, examine what caused the first error: overly tight timeout policies, network flakiness, cache misses, or pre-existing saturation.

### 5.4. Decision, Mitigation, and Verification

Because impact is high, the Incident Commander agrees to **roll back the retry policy** to a known-safe configuration per runbook. Operations executes one change, logs the timestamp and rollback path; the scribe records the decision. Do not try increasing retries or inducing errors to "prove" it.

After a hypothetical rollback at **14:12**, monitoring through **14:20** shows attempts/checkout back near 1.0, inventory and checkout latency down, and HTTP 5xx approaching baseline. These metrics **support retry amplification as a significant contributing factor** and show the mitigation reduced impact during the measurement window. However, additional checks are still required:

1. **Business checkout completion rate**, not only HTTP 5xx and p95.
2. **Pending orders**, retry/idempotency handling, stuck transactions, or uncertain states.
3. **Other user cohorts and regions**, avoiding aggregate dashboards masking localized issues.
4. **Sufficient stability duration** matching traffic, backlog, and incident closure policy.
5. **Cause of the initial error** and retry mechanism behavior to include in the postmortem.

Do not declare "incident entirely caused by the person who deployed retry" in the postmortem. Timeout design, concurrency limits, saturation alerting, lack of load testing, and rollout guardrails are all system factors to evaluate **blamelessly**.

## 6. Distinguish Hypothesis Testing from Production Experiments

Evidence-based diagnostics **does not require** changing production for every hypothesis. Much differentiating evidence can be gathered safely via passive observation. Making a change in order to test is justified only when the decision value outweighs the risk and lies within operational authority.

### 6.1. Priority Order by Impact Level

1. **High or spreading impact:** prioritize isolation, rollback, traffic shifting, or safe degradation per runbook/Incident Command; measure recovery and log observations for later analysis.
2. **Controlled impact:** use existing telemetry and cohort comparisons; consider canary, feature flag, or bounded adjustments when clear guardrails exist.
3. **Post-recovery:** reproduce in staging/lab, run load tests and controlled chaos exercises safely; refine mechanisms, alerting rules, and safeguards.

Even seemingly "read-only" operations (unbounded log/DB queries, 100% trace capture, verbose debug logging) can add load to a struggling system. Prefer bounded queries, appropriately sampled data, and existing dashboards.

### 6.2. Conditions for a Controlled Experiment

A sound experimental decision specifies:

| Component | Example |
| --- | --- |
| **Changed variable** | Disable retries via feature flag for a small cohort, keeping timeouts and other versions unchanged. |
| **Cohort/control** | Same region, route, payment method; equivalent traffic distribution. |
| **Primary prediction** | Outbound attempts/checkout drop and inventory p95 drops in test cohort. |
| **Guardrails** | Failed payment rate, timeouts, backlog, saturations, and transaction states. |
| **Stop condition** | Guardrail degrades or data becomes unreliable; roll back immediately per runbook. |
| **Approval and operator** | Authority per operational policy; IC coordinates during severe incidents. |
| **Reading results** | Observe across sufficient sample window, recording change timestamp and concurrent variables. |

If a payment flow is unsafe for partial experimentation, **do not run a canary just to obtain control data**. Choosing a verified rollback and analyzing post-incident in an isolated environment may be more appropriate.

### 6.3. Why Can Tests Mislead?

- **Selection bias:** canary requests are simpler than control requests, so lower p95 does not prove the change worked.
- **Confounding:** autoscaler adds replicas during rollback; either could reduce latency.
- **Regression to the mean:** an error spike subsides on its own; comparing right at the peak makes any action look effective.
- **Survivorship bias:** observing only completed requests; requests timing out before logging are omitted.
- **Multiple changes:** raising timeouts, cache TTL, and replicas simultaneously prevents attributing results to one mechanism.
- **Metric mismatch:** counting HTTP responses instead of business outcomes, or comparing histograms of different types/units.

The remedy is maintaining a clear timeline, preferring one variable change at a time when safe, using independent measurement sources, comparing equivalent conditions, and **explicitly stating limits** when controls are weak.

## 7. Using Hypotheses in Incident Command and Urgent Communications

A hypothesis ledger only helps when it supports coordination. During an active incident, roles can be assigned as:

| Role | Verification-Related Responsibility |
| --- | --- |
| **Incident Commander** | Keep user impact first, decide/coordinate mitigation actions, and prevent conflicting changes. |
| **Investigator / Subject Matter Expert** | State hypotheses, find differentiating evidence, surface unknowns, and propose safe next steps. |
| **Operations / Remediation lead** | Check operational readiness, execute agreed changes, monitor guardrails, and roll back if needed. |
| **Communications lead** | Update impact, status, actions, confidence, and cadence; never publish speculation as verified cause. |
| **Scribe** | Record timeline, before/after metrics, hypothesis IDs, decision makers, evidence sources, and outcomes. |

Small teams may combine roles, but who coordinates and who executes changes must be clear. Investigators can work in parallel on **different** hypotheses without simultaneously modifying the system.

Short, hypothetical status update:

> **14:10 – Mitigating:** Web users may experience timeouts at checkout since around 14:05. Dashboards show elevated error rates and latency; the team is investigating signs of repeated calls to inventory following a retry configuration change. This remains a hypothesis under verification. The team is preparing to roll back the configuration per runbook and will verify both HTTP metrics and order states. Next update per incident coordination cadence.

After taking action, updates should state **what was measured** instead of overclaiming:

> **14:22 – Impact significantly reduced:** Following rollback, checkout latency and errors returned near baseline; inventory calls per checkout also decreased. The team continues monitoring pending orders and checking impact scope before declaring full recovery. Current data supports retry amplification as a contributing factor, while the initial failure trigger remains under investigation.

Recovery verification requires checking journey outcomes, stability over an adequate observation window, backlog, and data consistency; never close an incident just because one dashboard turned "green."

## 8. Post-Incident: Turning Verification Results into System Improvements

A blameless postmortem should not just say "cause: misconfiguration." Record the **evidenced causal chain**: what change occurred, how requests were affected, how retry/queueing mechanisms behaved, what aided detection and recovery, and what delayed detection.

Template for the diagnostics section of a postmortem:

```text
User symptom: ...
Time / scope: ...
Related change events: ...
H1, H2, H3 and initial predictions: ...
Supporting / refuting evidence for each hypothesis: ...
Missing or low-reliability measurements: ...
Mitigation actions and recovery verification criteria: ...
Initial trigger factor: verified / unclear
Amplifying factor: verified / unclear
Improvements and owners: ...
```

From the retry amplification case, candidate improvements include **retry budgets**, exponential backoff with jitter, concurrency limits, circuit breakers, idempotency, an `attempts_per_operation` metric, and alerts on saturation and transaction completion rate—applied only after evaluating fit within the real architecture. Runbooks should include checking version/configuration, distinguishing root error from retries, rollback steps, and post-recovery verification questions. Turn this scenario into a drill to practice writing hypotheses before looking at telemetry.

## 9. Reflexes to Avoid

| Reflex | Consequence | Alternative Practice |
| --- | --- | --- |
| "Must be the latest deploy." | Confuses temporal correlation with causation. | Write a mechanism and differentiating predictions between exposed and unexposed groups. |
| "CPU is high, add replicas." | May push more load downstream or mask the bottleneck. | Measure queues, saturation, dependency latency, and user SLIs; pick conditional mitigation. |
| "Just raise timeouts/retries." | Holds connections longer, multiplies requests, and worsens crises. | Check retry budgets, backoff, idempotency, and current load. |
| "No error logs means the service is healthy." | Sampling, dropped logs, or pre-instrumentation failures create blind spots. | Verify telemetry quality; cross-check metrics, traces, and user journey. |
| "Rollback cleared errors, so we found root cause." | Concurrent changes or hidden triggers may exist. | State conclusions bounded by evidence; investigate further post-recovery. |
| "Try three changes at once to be faster." | Impossible to tell which worked; raises risk. | Assign decisions/owners, prioritize safe actions, and keep a transparent timeline. |
| "One typical error trace is enough." | One trace does not represent total impact. | Cross-check aggregate metrics, sampling, regions/versions, and success data. |
| "Data didn't confirm, so blame operator error." | Breeds blame and hides technical/systemic limits. | Separate observations, evidence, contributing factors, and design gaps in postmortems. |

## 10. On-Call Checklist

Use this checklist whenever opening an investigation track:

- [ ] Described the uncompleted user step, impact, baseline, and severity per runbook.
- [ ] Recorded **observations** with source, timestamp, scope, and data quality, separate from inferences.
- [ ] Each hypothesis includes mechanism, intermediate links, affected cohort, and at least one **differentiating prediction**.
- [ ] Recorded weakening/refuting conditions and confirmed telemetry can actually observe those conditions.
- [ ] Compared competing hypotheses; prioritized high-information, low-risk checks.
- [ ] Accounted for confounders: load, version, region, autoscaling, rollout, sampling, and concurrent changes.
- [ ] Before changes, established owner, prediction, guardrails, stop conditions, rollback plan, and IC coordination where needed.
- [ ] Recorded actual outcomes, updated confidence, and unknowns; avoided presenting hypotheses as facts in updates.
- [ ] After mitigation, verified **user journey**, backlog, business state, and stability before closing the incident.
- [ ] Fed evidence, timeline, observability blind spots, and runbook/drill improvements into the blameless postmortem.

## 11. Self-Assessment Exercises

**Exercise 1 – Rewrite guesswork.** A colleague says: "API is slow because of the database. Let's increase the connection pool." Write a testable hypothesis and two pieces of evidence to collect *before* acting.

**Hint:** "If requests are waiting to acquire DB connections due to pool exhaustion, then `connection_acquire` time and waiting requests will rise specifically on slow routes/instances; database query execution time may not rise proportionally." Compare at the same timestamp and cohort; inspect saturation/pool limits before resizing the pool, because enlarging the pool can overload the database.

**Exercise 2 – Conflicting evidence.** After rollback, latency drops, but retry attempts remain high. What does this say about the "retry amplification caused the latency" hypothesis?

**Hint:** The behavior does not match a simple prediction; check whether the flag actually took effect, version labels/metric lag, other retry sources, and concurrent variables like added replicas or traffic drop. Lower confidence or separate mechanisms rather than claiming confirmation from latency alone.

**Exercise 3 – Decisions under high severity.** An incident is blocking most transactions. Is an A/B canary always the best test to isolate the cause?

**Hint:** No. Depending on impact, the IC may choose an immediate safe rollback to reduce harm. Record before/after metrics, preserve evidence, and investigate deeply in staging once users are protected. Never sustain a broken state just to preserve a control group.

**Exercise 4 – Verify business success.** After `POST /checkout` errors drop, a set of orders remains in `pending` state. What must be added to recovery criteria?

**Hint:** Monitor asynchronous processing, queues/workers, idempotent payments, reconcile final order states, and confirm users receive the right outcome; HTTP metrics alone are insufficient to verify end-to-end recovery.

---

**Remember:** In system diagnostics, a valuable hypothesis states clearly **why the phenomenon occurs**, **what will be measured if true**, and **what could prove it wrong**. Investigating via measurements and competing hypotheses reduces guesswork changes, supports safe Incident Command decisions, confirms recovery, and builds operational knowledge.
