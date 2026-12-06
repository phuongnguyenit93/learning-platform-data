# Distinguishing Observable Events from Speculation About Cause

During a service incident, responders may simultaneously hear statements like "HTTP 5xx is rising," "errors appeared after the new deployment," "the deployment definitely caused the errors," and "we must roll back immediately." These four statements have **different natures**: a metric observation, a temporal-order remark, a causal hypothesis, and an action proposal. If recorded together as a single "fact," on-call engineers may overlook another cause, pick the wrong mitigation, and leave incident notices or postmortems ungrounded.

This lesson belongs to the **Communications and Evidence** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds capabilities in detection and impact classification, organizing Incident Command, investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvement, and response drills. Across all those activities, distinguishing **observed**, **reported**, **inferred**, **hypothesized**, and **concluded at a defined level of evidence** is essential for accountable decision-making.

> **Core principle:** Record **what the data source actually shows** before interpreting it. One event occurring before another may suggest a hypothesis, but **temporal order and correlation do not prove causation by themselves**. Even when the cause is unknown, controlled impact-reduction measures can still be taken.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Classify war-room statements into observations, reports, inferences, hypotheses, proposed/approved actions, and verified conclusions.
2. Write technical statements with **timestamp, scope, source, measurement, and uncertainty**, without claiming more than the data supports.
3. Turn observations into **falsifiable** hypotheses using predictions and discriminating checks.
4. Recognize traps such as "after deploy therefore caused by deploy," cherry-picking supporting evidence, over-inferring from aggregated dashboards, and mistaking rollback effectiveness for proof of root cause.
5. Maintain timelines, evidence logs, hypothesis logs, and decision logs so all Incident Command members share the same understanding.
6. Communicate impact and mitigations clearly even while the cause remains unconfirmed.
7. Bring supporting evidence, refuting data, and unanswered questions into blameless postmortems.

## 2. Mental Framework: "What Did We See?" vs. "Why Did It Happen?"

Upon hearing "service A is failing because database B is overloaded," an investigator should separate at least three layers:

- **Observation:** A's error rate increased; in the same window, B's query latency or connection count changed.
- **Interpretation:** that pattern is *consistent with* A waiting on B, yet does not rule out cache misses, network issues, traffic spikes, or measurement changes.
- **Causal hypothesis:** resource or query conditions on B are the mechanism causing timeouts in A; predictions and verification checks are needed.

This reasoning loop can be visualized as:

~~~mermaid
flowchart TD
    A["Raw signals: logs, metrics, traces, tickets"] --> B["Sourced, timestamped, scoped observation"]
    B --> C["Ask questions and form testable hypotheses"]
    C --> D["Prediction: if hypothesis is true, what should we see?"]
    D --> E["Seek supporting and refuting evidence"]
    E --> F{"Enough evidence to conclude?"}
    F -- "No" --> G["Keep hypothesis open, continue investigating"]
    G --> C
    F -- "Yes" --> H["Record scoped conclusion with limitations"]
    B --> I["Assess impact and execute safe mitigation"]
    I --> J["Measure outcome, adjust response"]
    J --> E
~~~

The **mitigation** track and the **root-cause conclusion** track can run in parallel. Teams do not need to identify root cause before protecting users. However, when choosing rollback, traffic shifting, or enabling a circuit breaker, they must still log what facts the decision relied on, what risks exist, and how effectiveness will be measured.

### 2.1. Same Topic, Six Statement Types

| Statement type | Example in a checkout incident | Properties and how to record |
| --- | --- | --- |
| **Measured observation** | "During 10:08–10:13 UTC, HTTP 5xx rate on `POST /checkout` in `sg` reached 24%, per dashboard D1." | Re-verifiable with source, filters, and time window; does not state why |
| **Human report** | "Support received 18 tickets reporting failed payments since 10:10 UTC." | Named reporter and ticketing record; inspect sample tickets and avoid equating ticket count with total affected customers |
| **Data-backed inference** | "Impact appears concentrated in the `sg` payment flow since no 5xx increase is visible in regions with sufficient data." | Conditional assessment; must point out observation limits |
| **Causal hypothesis** | "The new gateway version may cause timeouts when calling the payment provider." | Requires testable predictions and refuting evidence |
| **Decision or action** | "IC approved shifting partial traffic to the fallback payment route." | Log approver, timestamp, expected impact, risks, and measurements; not itself proof of cause |
| **Investigation conclusion** | "Evidence A, B, and C support mechanism X causing timeouts; hypothesis Y does not match test results." | Must state reasoning chain, scope, missing data, and certainty level |

**An observation does not mean absolute truth.** A dashboard can mismeasure due to clock skew, sampling, retries, missing data, or filter setup. "The dashboard shows 24%" may be confirmed accurate as a description of the dashboard, while "24% of users failed" is false: a single user can send multiple requests, retries distort counts, and the query sample may exclude parts of the journey.

### 2.2. Events, Measurements, and Interpretations

Distinguish among:

- **Event:** a request receives 503, a deploy job completes, the IC approves rollback. Events carry an identifier or source timestamp.
- **Aggregate measurement:** 5-minute average 5xx rate, p95 latency on a route, pending queue messages. Results depend on formulas, filters, and source reliability.
- **Interpretation:** "checkout is severely degraded," "the payment provider call path may be the bottleneck." Interpretations combine data and context.
- **Causal claim:** a specific mechanism produced the impact. This type of claim demands far stronger evidence than a correlation chart.

When entering items into an incident document, prioritize saving **verifiable observational data** and keep interpretation separate. Hypotheses can evolve over time; original facts must not be silently altered to fit a new hypothesis.

## 3. Certainty Levels Must Be Stated Explicitly

A simple classification scheme for incident records:

| Suggested label | Permitted phrasing | Required next step |
| --- | --- | --- |
| `OBSERVED` | "Source D1 displays a 24% error rate in window X." | Check measurement quality and scope |
| `REPORTED` | "Support reports customers unable to complete checkout." | Gather tickets, verify sample, and correlate with telemetry |
| `INFERRED` | "Signals indicate impact is primarily in region sg." | State supporting data, exclusions, and limits |
| `HYPOTHESIS` | "Dependency connection pool exhaustion may be responsible." | Design a potentially falsifying check |
| `CONFIRMED_FINDING` | "Correlated traces show requests timing out on dependency X call." | Clarify **what was proven**; do not auto-expand to root cause |
| `UNKNOWN` or `DISPUTED` | "Impact start time undetermined" or "two sources conflict." | Assign an owner to check; update when evidence arrives |

These labels are **suggested conventions** for team consistency, not a universal tool standard. Whenever using `CONFIRMED`, specify the object: confirming *timeouts in traces* differs from confirming *the underlying root cause of those timeouts*. Never apply `ROOT_CAUSE_CONFIRMED` merely because one individual feels very certain.

Qualitative confidence levels like "low / medium / high" can help prioritize investigation, but they are not statistical probabilities. Note **why** confidence changed and which check could overturn the assessment.

## 4. Writing Observations Precise Enough for Others to Re-Verify

A good observation answers at least six questions:

1. **What was measured?** Metric name, log event, trace field, or user behavior.
2. **Where?** Service, route, region, cluster, tenant, or cohort.
3. **When?** Event window, timezone with offset; distinguish occurrence time from document entry time.
4. **How much?** Value, unit, denominator, aggregation method, and source resolution if relevant.
5. **Which source?** Query URL with filters, alert ID, trace ID, deployment job, ticket, or reporter.
6. **What limitations?** Late-arriving data, sampling, alert noise, clock skew, unmeasured scope, or provisional nature.

Compare two phrasings:

**Ungrounded:**

> "Payments crashed because of the new release; all customers are failing."

**Verifiable:**

> "10:08–10:13 UTC on 2026-10-14, dashboard D1 shows `POST /checkout` HTTP 5xx in `region=sg` averaging 24% across ~12,000 requests. Unique affected user count and other regions are **unconfirmed**. Deploy log L1 records `gateway v4.8.2` completed at 10:05 UTC. Any causal link between deployment and errors is under investigation."

The second phrasing still supports severity classification if impact meets policy thresholds, even before knowing the cause. Impact scope should be adjusted based on new metrics without automatically changing causal assessments.

### 4.1. "Having Numbers" Is Still Not Enough

| Situation | Common misinterpretation | How to check |
| --- | --- | --- |
| Dashboard shows 30% failed requests | "30% of users cannot pay" | Distinguish requests, sessions, users, retries, and sampling |
| p95 latency rises | "Every request is slow" | Inspect distribution, region/route breakdown, p50/p99, and traffic volume |
| 5xx drops after rerouting | "The old route was definitely root cause" | Check concurrent changes, traffic selection, end-to-end success rate |
| No error logs from service B | "B has no issues" | Check logging coverage, sampling, pipeline health, ingest lag |
| Alert fired at 10:09 | "Impact started at exactly 10:09" | Verify event time, aggregation window, and pre-alert signals |
| One failed trace calls dependency X | "All errors come from X" | Take a representative sample; check error breakdown by type and route |

The absence of observed evidence in current data **does not equal** evidence that a problem did not occur. System observability determines how reliable a negative conclusion can be.

## 5. Correlation, Temporal Order, and Causation

Suppose a dashboard shows error rates climbing right after a deployment. We have:

- **Temporal evidence:** the deployment occurred before the errors were observed.
- **Correlation evidence:** two phenomena appeared close together.
- **Causal hypothesis:** the deployment changed system behavior and caused errors.

The first two statements are **insufficient** to deduce the third. Around the same time, a traffic spike, slow external dependency, cache expiration, config change, autoscaling event, or network issue could have occurred.

### 5.1. Evidence Types That Strengthen a Hypothesis

| Evidence type | Diagnostic question | Limitation |
| --- | --- | --- |
| **Temporal sequence** | Did the proposed cause precede the impact? | Necessary for many hypotheses, but insufficient |
| **Technical mechanism** | Do traces, stack traces, configs, or workflows show step-by-step how the change leads to error? | A single trace may not represent all failures |
| **Scope comparison** | Do new-version/exposed cohorts differ from unexposed groups? | Groups may differ in load, region, customer mix, or dependencies |
| **Change correlation** | Were concurrent changes checked? | Hard to observe every hidden factor |
| **Intervention check** | When toggling a condition, do symptoms respond as predicted? | During incidents, interventions are non-random and have confounders |
| **Refuting evidence** | Are there results contradicting the hypothesis's predictions? | Could reflect flawed measurement or an imprecisely scoped hypothesis |
| **Reproduction/control** | Does the mechanism reproduce in staging, canary, tests, or post-incident analysis? | Non-prod differs from prod; never recreate hazardous outages in production |

Causation in distributed systems often involves **multiple concurrent factors**—for example, a dependency timeout only becomes catastrophic when circuit breakers are missing and synchronized retries exhaust resources. Do not force every incident into a "single culprit" if evidence points to a chain of mechanisms and contributing conditions.

### 5.2. Distinguishing Direct Mechanism from Underlying Causes

- **Symptom:** users cannot complete payment; `POST /checkout` returns 503.
- **Proximate failure mechanism:** gateway times out calling the payment dependency.
- **Possible triggers:** dependency responds slowly or connection pool lacks capacity.
- **Possible contributing factors:** overly long timeouts, unbounded retries, lack of traffic isolation, insufficient observability.
- **Final analyzed root cause:** a systematic, evidence-backed conclusion that may encompass multiple conditions.

During active response, knowing "timeouts on call to X" may suffice to switch to a fallback route, yet is **insufficient** to declare X the ultimate root cause of all errors. Root cause analysis requires examining system context, configuration, traffic, and contributing conditions.

### 5.3. Rollback Reducing Errors Does Not Prove Deploy Caused Them

Suppose errors drop after a rollback. Ask:

- Did metrics return to threshold **before or after** the old version actually served traffic?
- Did other operations occur concurrently, such as failover, restarts, scaling up, cache clears, or rate limiting?
- Did non-rolled-back instances behave differently?
- Did request volume, customer mix, or dependencies change?
- Had a recovery trend already begun before the rollback?

Rollback can be the **right mitigation** even without proving root cause. The decision log should state: "this measure reduced impact per metric X in window Y; causal relationship remains under evaluation," rather than "confirmed the new version had a bug."

## 6. Managing Testable Hypotheses

You do not need to wait for a perfect hypothesis. During investigation, maintain a short **hypothesis log** with competing options and discriminating checks.

A useful hypothesis can be framed as:

> **If** mechanism H is causing the errors, **then** under condition C we predict seeing signal P; **if P is absent** when data quality is adequate, confidence in H decreases.

| Field | Meaning |
| --- | --- |
| `hypothesis_id` | Stable ID like `H1` for linking timelines and decisions |
| Statement | Specific mechanism with scope and conditions; avoid "system issue" |
| Supporting evidence | Facts genuinely matching the prediction |
| Refuting evidence | Non-matching facts or negative test results |
| Discriminating prediction | Observation that separates H from competing hypotheses |
| Next check | Concrete, low-risk task with owner and deadline |
| Confidence & status | `OPEN`, `WEAKENED`, `SUPPORTED`, `REJECTED`, or `UNRESOLVED` |
| Updated | Who updated it, when, and based on which result |

Avoid using "unable to disprove" as automatic confirmation of a hypothesis. A check must **be capable of falsifying the claim** if the mechanism does not actually exist.

### 6.1. Example with Three Competing Hypotheses

| Hypothesis | Prediction if true | Discriminating check | Notable refuting signal |
| --- | --- | --- | --- |
| **H1 — New gateway version causes errors** | Errors concentrate on instances running `v4.8.2` or new config variant | Compare error rates by version, canary traces, and rollout timing | Instances not running the new version show similar errors on the same flow |
| **H2 — Payment dependency is slow/unstable** | Timeouts appear across multiple callers sharing the dependency, even non-deployed services | Compare traces, upstream latency, dependency status, and independent callers | Dependency responds normally across a representative sample |
| **H3 — Gateway overloaded by traffic surge** | Queue depth, CPU, thread/connection pool saturation, and latency scale with load | Correlate RPS, utilization, queues; compare lower-load regions | Resources have headroom; errors concentrate on one dependency call regardless of load |

The strength of this table is that every hypothesis carries a **testable prediction**. Responders do not get stuck on "maybe it's the network" without knowing which metric to inspect. There is no need to assign an exact numerical confidence score; shifts in confidence should tie directly to observed results.

### 6.2. Prioritizing Checks by Information Value and Risk

While users are impacted, the team cannot run every experiment. A practical prioritization:

1. **Low-risk, high-discrimination checks:** reading logs, grouping traces by error, comparing versions, inspecting the dependency from another caller.
2. **Limited-operation checks:** approved canary or partial traffic shift, runbook rollback, before/after comparison using the same measurement method.
3. **High-impact checks:** toggling a dependency region-wide or generating heavy load is inappropriate for ad-hoc experimentation during an incident. These require impact assessment, reversal plans, and approval.

Always prioritize safe impact reduction, while **keeping a clear trail of what just changed**. Executing rollback and failover simultaneously makes it hard to tell which step affected errors; when separation isn't possible, explicitly log that as a conclusion limitation.

## 7. Organizing Information in the Incident Document

In the "Communications and Evidence" chapter, a central document should maintain at least **four distinct sections**:

| Component | What to record | What to keep out |
| --- | --- | --- |
| **Current status** | Confirmed impact, status, risks, active tasks, next update time | Unverified root cause assertions |
| **Timeline & evidence log** | Raw events, sources, timestamps, scope, and corrections | Unlabeled speculative claims |
| **Hypothesis log** | Candidate mechanisms, predictions, checks, supporting/refuting facts | Assuming only one hypothesis is true by default |
| **Decision & action log** | IC decisions, executors, rationale, risks, success criteria | Treating action completion as automatic proof of recovery |

### 7.1. Sample Record for an Observation

~~~yaml
evidence_id: E-014
kind: OBSERVATION
observed_at_utc: "2026-10-14T10:13:00Z"
event_window_utc: "2026-10-14T10:08:00Z/2026-10-14T10:13:00Z"
recorded_at_utc: "2026-10-14T10:14:00Z"
service: checkout-api
scope: "region=sg; route=POST /checkout"
measurement: "HTTP 5xx responses / all HTTP responses"
value: "24%"
sample_size: "12000 requests"
source_ref: "D1: dashboard URL with query and time range"
confidence: CONFIRMED_AS_REPORTED_BY_SOURCE
limitations:
  - "Retries and multiple requests from the same customer may skew user rate"
  - "Regions outside sg have not been checked in this window"
recorded_by: incident-scribe
~~~

This is an **illustrative example for the lesson**, not a mandatory schema of a specific platform. `CONFIRMED_AS_REPORTED_BY_SOURCE` emphasizes that "the dashboard really displays that number" differs from "actual user impact scope has been measured accurately." If `sample_size` is unknown, never invent a number; write `UNKNOWN`.

### 7.2. Sample Hypothesis Table

~~~markdown
| ID | Statement | Supporting | Refuting/limits | Next check | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| H1 | Gateway v4.8.2 causes errors | Deploy preceded error rise | Not yet compared with v4.8.1 instances | Errors by version | TL | OPEN |
| H2 | Slow dependency X causes checkout timeouts | Failed traces wait on X | Unknown if other callers fail | Check independent caller traces | SME-X | OPEN |
~~~

Retain old versions and status transitions, e.g., `H1: OPEN → WEAKENED` when measurements lower H1's plausibility. Even if a hypothesis is rejected, keep the row along with its basis: it is vital post-incident knowledge and keeps newcomers from repeating old checks.

### 7.3. Recording Statements and Human Sources

A war-room remark such as "looks like database to me" is recorded **as the speaker's assessment**, not automatically promoted to a measured event:

> "10:16 UTC — Database SME raises hypothesis of connection limit exhaustion; no pool metrics yet. Action A07: check pool saturation and connection errors, owner SME, update expected 10:21 UTC."

The Scribe helps turn speculation into verification tasks. The role of someone raising a hypothesis is to offer context, **not to take blame if the hypothesis turns out wrong**. Proposing and refuting hypotheses is a normal part of incident investigation.

## 8. End-to-End Scenario: Post-Deployment Checkout Errors

The following scenario is **hypothetical for learning purposes**, not a real incident. The Checkout API in Singapore begins reporting elevated HTTP 5xx errors. The team just deployed `gateway v4.8.2`, so the "due to deploy" hypothesis surfaces first. The team organizes Incident Command, logs competing hypotheses, and mitigates via a fallback payment route after conditional verification.

### 8.1. Initial Observations and Invalid Interpretations

| UTC time, 2026-10-14 | Facts in simulation | What **cannot** yet be concluded |
| --- | --- | --- |
| 10:05 | Deploy job L1 confirms gateway v4.8.2 completed | New version caused the errors |
| 10:08–10:13 | Dashboard D1 records sg checkout 5xx averaging 24% over ~12,000 requests | 24% of unique customers cannot pay |
| 10:10 | Alert A1 fires on error-rate threshold breach | 10:10 is the exact moment impact began |
| 10:12 | On-call acknowledges the alert | Team knows full scope and cause |
| 10:14 | IC declares provisional SEV-2 and assigns Scribe | Severity represents root-cause certainty |
| 10:16 | Trace E2 from a sample failed request shows timeout calling payment provider P | P is the sole underlying cause |

Suppose someone says "deploy just finished so the new version definitely broke checkout." The Scribe should log it as **H1 — hypothesis**, not write it under "confirmed cause."

### 8.2. Evolving Hypothesis Log

**At 10:17 UTC**, the team holds three hypotheses:

| ID | Status | Why it could be true | Assigned check |
| --- | --- | --- | --- |
| H1 | `OPEN` | Errors increased after gateway deploy | Compare error rates by version; controlled rollback if IC approves |
| H2 | `OPEN` | Traces show timeout at provider P | Check independent callers and P's latency/responses |
| H3 | `OPEN` | Possible saturation under increased load | Check traffic, CPU, connection pools, queue depth |

**At 10:19 UTC**, the team discovers service `refund-api`, which does not use the new gateway release, also has timeouts calling provider P since around 10:09. This is **evidence supporting H2** and **weakening the simple version of H1** ("only v4.8.2 causes errors"). However, one must not conclude provider P itself is definitely broken: a shared network change or client-side condition could affect both callers.

**At 10:22 UTC**, gateway rollback to v4.8.1 finishes. In the immediately following measurement windows, checkout 5xx remains as high as before rollback despite natural fluctuations. This result **does not support** the prediction "removing v4.8.2 alone stops errors"; H1 moves to `WEAKENED`, though not every possible version-related bug can be declared ruled out yet. The IC updates the summary:

> "Rollback completed; no sustained 5xx improvement observed yet. Team continues checking timeouts on provider P call path and related dependencies. Root cause unconfirmed."

**At 10:26 UTC**, after checking fallback route readiness and transaction safety risks, the IC approves shifting partial traffic to provider Q per runbook. Per-route metrics show requests routed via Q achieve higher success rates in the comparison window. After controlled expansion of route Q, overall service error rate drops. This reinforces the hypothesis that **the call path via P was tied to the impact**, yet still does not prove provider P's own systems held the original fault.

**At 10:42 UTC**, target metrics and end-to-end payment checks meet the stability criteria defined in the simulation, and backlogs return to normal. The IC confirms moving from monitoring to closing active response. Investigating why the path via P timed out is handed to the postmortem, covering client-side data, network, DNS, TLS, timeout configs, and P's change history if accessible.

### 8.3. Classified Timeline Without Conflating Cause

| Event time (UTC) | Type | Verifiable content | Evidence / limitations |
| --- | --- | --- | --- |
| 10:05 | `ACTION` | Gateway v4.8.2 deploy completed | L1; does not prove error causation |
| 10:10 | `ALERT` | Checkout 5xx alert triggered | A1; does not replace impact start |
| 10:14 | `DECISION` | IC declared provisional SEV-2 | D01; per hypothetical impact criteria |
| 10:16 | `OBSERVATION` | Failed trace waited on provider P then timed out | E2; limited trace sample |
| 10:17 | `HYPOTHESIS` | Team logged H1/H2/H3 and assigned checks | Hypothesis log |
| 10:19 | `OBSERVATION` | Independent caller `refund-api` also timed out calling P | E3; supports H2, does not establish root cause |
| 10:22 | `ACTION` | Rollback to v4.8.1 completed | L2; 5xx showed no sustained improvement |
| 10:26 | `DECISION` | IC approved shifting partial traffic via Q | D02; compatibility/risk checks completed |
| 10:32 | `OBSERVATION` | Improved success rate observed on route Q; overall errors fell | E4; continue monitoring and checking traffic differences |
| 10:42 | `DECISION` | IC confirmed closing active response per simulation criteria | D03; underlying mechanism investigation continues |

There is no need to list H1 in the table as a "technical event that occurred." The 10:17 event is **the team creating hypotheses**, whereas H1's contents belong in the hypothesis log and can evolve. Reading the timeline tells incoming responders **when a fact became available** and when the team decided based on it.

### 8.4. Why Is This Still Not a Complete Root Cause Analysis?

At least three different explanations fit many of the observations:

1. Provider P genuinely suffered degradation in one of its components.
2. The network path, DNS, or TLS connectivity from the current environment to P failed, while Q used another path.
3. A shared client configuration for calling P had an issue, and switching to Q bypassed that configuration.

The rerouting result **supports isolating the P call path for mitigation**, yet does not fully distinguish all three mechanisms. A good postmortem lists evidence to collect and contributing factors without blaming a vendor or individual before proof.

### 8.5. Must Severity and Status Updates Wait for Root Cause?

No. **Severity** primarily reflects impact, urgency, and coordination needs per organizational policy; root-cause certainty is a separate axis. A team can declare `SEV-2` when payment failure rates are high even before knowing why. The IC can approve a mitigation if risks are evaluated and outcome measurements exist, even while hypotheses remain open.

Similarly, `RESOLVED` in the example means **operational impact has been verified resolved per criteria**; it does not mean root cause analysis is finished. If transactions still require reconciliation or unaddressed fallout remains, state scope and owners clearly before declaring all impact ended.

## 9. War-Room Dialogue Protocol: Asking to Verify

Short questions prevent a group from jumping too quickly from observation to conclusion.

| When hearing | Question to ask | Desired output |
| --- | --- | --- |
| "Errors started right after deploy." | "Which metric gave that start time, is timezone aligned, were there pre-deploy observations?" | Verified time window and source |
| "Definitely the database." | "Do we have DB error traces, saturation numbers, and any refuting evidence?" | Turns assertion into testable hypothesis |
| "Other regions are fine." | "Do we have per-region dashboards, comparable traffic, and ingest lag?" | Avoids inferring from missing data |
| "Rollback fixed it." | "When did rollback finish; what are pre/post 5xx, latency, synthetics, and backlog?" | Distinguishes action completion from recovery |
| "Provider P broke it." | "Did we confirm timeouts on the path to P, or actual failure evidence from P?" | Scopes the conclusion properly |
| "Customers are back to normal." | "Checked on which flow, which region, for how long, with what data?" | Captures recovery verification conditions in the doc |

The Scribe can use concise phrasing like:

> "I am logging this as hypothesis H2. Current evidence is trace E2; root cause unverified. Technical Lead will cross-check callers and report back at 10:21 UTC."

This approach does not dismiss engineers' insights; it helps the group prioritize verification checks and preserve information quality.

## 10. Communicating When the Cause Is Unknown

Good notifications do not require stating a cause. They must be honest about **impact**, **actions underway**, and **next update time**.

### 10.1. Internal Update Example

> **10:20 UTC — INCIDENT SEV-2, sg checkout:** HTTP 5xx rate on the checkout flow is elevated; D1 measures 24% in 10:08–10:13 UTC, exact user scope under verification. Sample traces show timeouts on the payment call path. A deployment occurred near the error onset, **causal link unconfirmed**. Team is comparing callers and preparing mitigation; next IC update at 10:30 UTC. Canonical doc: [internal link].

Internal messages can include technical details because internal audiences need them to coordinate. Still avoid asserting "vendor is down" without proof.

### 10.2. Customer Update Example

> "We are investigating an issue causing some payment transactions not to complete in the affected region. Our operations team is deploying impact-reduction measures and monitoring transaction completion. We will provide our next update at 10:30 UTC or sooner if significant changes occur."

Do not publish exact percentages if the metric does not reflect user impact, do not cite unconfirmed causes, and do not give a recovery ETA as a promise without basis. Publication follows approval workflows and Communications Lead ownership; every sent version must carry a timestamp and link in the communications log.

### 10.3. Communicating When Evidence Shifts

Suppose at 10:17 the team suspected the deployment, and by 10:22 rollback brought no improvement. The next update can say:

> "The team has completed a controlled rollback. In the post-action observation window, error metrics have not shown sustained improvement. We are continuing to investigate the payment call path and fallback routing options. Root cause remains under investigation."

There is no need to hide that an earlier hypothesis lost confidence. Recording the adjustment signals a disciplined investigation, not team incompetence.

## 11. Common Cognitive Biases During Incident Investigation

| Bias / trap | Manifestation | How to mitigate |
| --- | --- | --- |
| **Post hoc** (after this, therefore because of this) | "Deploy preceded errors, so deploy caused errors" | Require mechanism, discriminating evidence, and check concurrent changes |
| **Confirmation bias** | Seeking only traces supporting one's favored hypothesis | Define a falsifying test upfront; record contradictory data |
| **Anchoring** | The whole room fixates on the first diagnosis | Maintain two or three competing hypotheses; revisit as new data arrives |
| **Availability bias** | Someone who just fixed a DB assumes the issue is DB | Rely on measurements and scope, not just recency of memory |
| **Outcome / hindsight bias** | Because failover worked, assuming the team should have known root cause from the start | Judge decisions based on facts available **at decision time** |
| **Survivorship / sampling bias** | Seeing a few successful canary requests and concluding all customers are fine | Check failing cohorts, sample rates, regions, customers, and full journeys |
| **Base-rate neglect** | Treating a rare error as abnormal without baseline context | Compare against baseline for the same route, time, load, and conditions |
| **Goodhart / metric fixation** | Optimizing only 5xx while ignoring slow, dropped, or unreconciled transactions | Use multiple signals and check end-user experience |

These traps are not "individual failings." Emergency pressure, time limits, and partial visibility make every team vulnerable to them. Runbooks, hypothesis log templates, and the Scribe role systematically reduce these risks.

## 12. End-to-End Application Workflow from Detection to Postmortem

### Phase A — Detection and Impact Classification

1. Create an Incident ID and canonical document when declaration thresholds are met.
2. Record initial observations with source, UTC time, scope, and uncertainty level.
3. IC classifies impact severity based on affected services and users; **do not wait for root cause**.
4. Set the next update schedule so stakeholders are not left waiting indefinitely.

### Phase B — Structured Investigation

1. Classify every claim as `OBSERVED` / `REPORTED` / `INFERRED` / `HYPOTHESIS` / `DECISION`.
2. Name two or three concrete hypotheses with differing predictions.
3. Assign owners to test them and log timestamps and sources; look for both supporting and refuting evidence.
4. Assess source quality: time range, sampling, clock skew, permissions, and ingest delay.
5. Record negative results and reasons for confidence updates to avoid repeating old investigation loops.

### Phase C — Safe Mitigation and Outcome Verification

1. Prefer controlled impact-reduction options per runbook, risk assessment, and approval.
2. Log **proposal, decision, action start, action completion** as distinct milestones.
3. Measure before/after using identical filters, watching for concurrent actions or variables.
4. Verify user journeys, errors, latency, queue/backlog, and an SLO-appropriate stability window.
5. Transition to recovered status only when criteria are met and the IC/authorized role confirms.

### Phase D — Communications, Handoff, and Postmortem

1. Use confirmed observations to report impact and progress, stating clearly what remains unknown about cause.
2. Hand off hypothesis statuses, next checks, owners, evidence, and ruled-out options.
3. Preserve the timeline and assessment revision history, even when post-incident conclusions differ from initial ones.
4. In the postmortem, examine mechanisms, contributing conditions, and system limitations; avoid blaming individuals for isolated actions.
5. Convert findings into improvements for runbooks, alerts, observability, deployment guardrails, and drill scenarios.

### 12.1. When Is It Valid to Write "Cause Identified"?

There is no single universal evidence threshold across all organizations. At a minimum, you must demonstrate **a specifically defined mechanism**, backed by trustworthy sources, fitting the chronological sequence, explaining the main symptoms, and having examined major alternatives. A successful mitigation can raise confidence, yet does not replace analyzing concurrent factors. If gaps remain, write:

> "Current evidence **strongly supports** mechanism X leading to symptom Y within scope Z; contributing conditions A/B and the underlying cause of X remain under investigation."

When evidence suffices to confirm only **one link** in the failure chain, state that link explicitly. You do not have to force a binary "found / not found" label for the entire system.

## 13. Practice: Classifying Statements and Designing Verification Checks

### 13.1. Exercise 1 — Classify Statements

During a cache incident, the team receives these lines:

1. "Dashboard shows cache hit ratio dropped from ~93% to 41% during 09:00–09:05 UTC, region `ap-southeast-1`."
2. "I think the 08:55 deploy changed the key format."
3. "Support reports some users had to reload the page multiple times."
4. "We should roll back the deploy, though we need to check schema impact."
5. "Redis is definitely broken because app latency spiked at the same time."
6. "Logs show many requests taking the fallback path; overall traffic percentage unknown."

**Task:** label each statement, spot where claims exceed the data, and rewrite item 5 in a verifiable way.

**Suggested Answer Key:**

| Line | Appropriate label | Notes |
| --- | --- | --- |
| 1 | `OBSERVED` | Needs query link and metric definition; "93%" may be baseline |
| 2 | `HYPOTHESIS` | Predicts finding a key-format change and misses by version |
| 3 | `REPORTED` | Customer feedback; total affected users unknown |
| 4 | `PROPOSED_ACTION` | Not yet an approved decision or completed action |
| 5 | Causal hypothesis **written as conclusion** | No direct proof yet that Redis is broken |
| 6 | `OBSERVED` with limitations | Needs fallback proportion over a representative sample |

Rewrite of line 5:

> "Application latency rose in the same window that cache hit ratio dropped. One hypothesis is slow Redis access or increased cache misses driving more fallback traffic. Need to check Redis latency, error rate, misses by key/version, and trace distribution before concluding."

### 13.2. Exercise 2 — Choosing Discriminating Checks

During a post-deploy checkout 503 incident, there are two hypotheses:

- H1: a new feature flag routes requests through a buggy application branch.
- H2: payment provider P is responding slowly independently of the feature flag.

Propose **one low-risk check** for each hypothesis, along with a condition that would weaken it.

**Guidance:**

| Hypothesis | Check | Condition that reduces confidence |
| --- | --- | --- |
| H1 | Compare traces and error rates by `flag_on/flag_off` with adequate sample size, same route/region; check where 503 originates | Similar error rates appear in `flag_off` and outside the flag branch after controlling for confounders |
| H2 | Check timeouts calling P across independent services/callers, upstream response times, and error timestamps | Calls to P are stable in representative traces; errors originate prior to the P call |

Differences between the two groups must be checked for traffic, region, retry, and sample selection differences. Non-random comparisons help prioritize investigation but do not prove causation alone.

### 13.3. Exercise 3 — Drafting an Emergency Update

Hypothetical facts:

~~~text
11:00 UTC: checkout 5xx alert triggered.
11:03 UTC: IC declared incident; impact-based severity under evaluation.
11:05 UTC: deployment close to error onset confirmed from release log.
11:07 UTC: Technical Lead spotted timeouts on a dependency call.
11:08 UTC: insufficient quantitative data on affected user count.
11:10 UTC: mitigation plan under review by IC and owner, not yet approved.
~~~

Write a 4–6 sentence internal update containing sourced observations, uncertainty level, action status, and next update time. Do not write "deploy is the cause" or "resolved."

**Reference answer:**

> "11:10 UTC — Team is investigating checkout HTTP 5xx following an alert at 11:00 UTC. Release logs confirm a deployment occurred close to the error onset; sample traces show timeouts on a dependency call, **causal relationship unconfirmed**. Affected user scope and final severity remain under evaluation. Technical Lead is gathering per-route/region metrics while the IC reviews mitigation options and risks prior to approval. Next update expected 11:20 UTC."

### 13.4. Self-Assessment

An answer meets the standard when it:

- Does not turn reports, correlations, or personal opinions into confirmed causes.
- Includes sources, timestamps, scope, and observation limits where information allows.
- Gives each hypothesis a prediction, test, and way to be falsified.
- Assigns owners and update milestones for unknowns.
- Bases mitigation proposals on impact and risk without waiting for root cause, yet measures outcomes.
- Communicates accurately as "investigating / mitigating / recovery verified."

## 14. In-Incident Checklist

Before locking an entry into the canonical document or issuing a notice, ask:

- **Source:** Is there a specific log, metric, trace, ticket, or reporter? Can the query be reopened?
- **Time:** Does the data have an explicit window and timezone? Is observation time separated from document entry time?
- **Scope:** Are we talking about requests, users, a region, a service, or the whole system? Are denominators and measurement limits included?
- **Statement type:** Is this an event/observation, inference, hypothesis, proposal, decision, or conclusion?
- **Causation:** Is there a mechanism and evidence distinguishing it from competing hypotheses, or only temporal correlation?
- **Uncertainty:** What is unknown, where could the source be wrong, and who will check next?
- **Mitigation:** Is the decision approved, what are the risks/rollback plan, and how is effectiveness measured?
- **Recovery:** Were user journeys and lingering backlog verified rather than looking only at job completion?
- **Communications:** Does messaging for each audience state confirmed facts accurately and provide an update schedule?
- **Postmortem:** Are rejected hypotheses, corrections, and decision context preserved for blameless learning?

**Remember:** in Incident Command, **observed facts are inputs to decisions; hypotheses are tools to gather more evidence; causal conclusions are the result of verification**. Keeping these three layers distinct helps teams respond quickly without sacrificing accuracy, while building the foundation for trustworthy communications, evidence-backed recovery, blameless postmortems, and better runbooks after every drill.
