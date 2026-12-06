# Start from the User Journey and Trace the Dependency Chain

## Learning Objectives

After this lesson, learners will be able to:

- Describe an incident in terms of **the user journey and expected outcome**, rather than only hostnames or technical alerts.
- From a failing step in the journey, construct and verify the **actual dependency chain** across the browser, APIs, internal services, databases, queues, and external providers.
- Combine **metrics, logs, and distributed traces** to narrow the scope, distinguish propagated symptoms from the origin of an anomaly, and test hypotheses with evidence.
- Turn diagnostic findings into incident management actions: impact severity classification, Incident Command coordination, safe mitigation, recovery verification, and recording findings for a blameless postmortem.

## 1. Why Must We Start from the User Journey?

In service incident management, an alert such as "CPU of `checkout-api` exceeds 90%" is a technical signal, but it does not answer the most important question: **are users able to complete what they need to do?** High CPU may simply be a side effect of legitimate traffic; conversely, a critical payment failure can occur while CPU across all servers remains normal.

A **user journey** is a sequence of actions aimed at achieving a meaningful outcome, for example: open app → search products → add to cart → pay → receive order confirmation. A single journey may traverse multiple services, networks, and third-party systems. Therefore, the **diagnostic scope** should start at the step that fails to achieve the expected outcome, then work backward into the components supporting that step.

For an actual incident, three layers of information should be distinguished:

| Observation Layer | Question to Answer | Example |
| --- | --- | --- |
| **User impact** | Who cannot do what, since when, and on which channel? | A group of customers is not receiving payment confirmations. |
| **Symptom at service boundary** | Which operation is slow, failing, or returning incorrect results? | `POST /checkout` shows increased response time and timeout errors. |
| **Anomaly in dependencies** | Which call, resource, or change explains the symptom? | `payment-adapter` is waiting to acquire a connection from the connection pool. |

Moving from the first layer to the third helps responders prioritize **impact** properly while avoiding the conclusion that the service firing the first alert is the root cause.

> **Operational principle:** Start with "Which step are users failing to complete?", followed by "Which components does that step depend on?", and only then "What evidence points to the anomaly?". When impact is severe, diagnostics run in parallel with mitigation; do not wait for root cause confirmation before protecting users.

## 2. Identify the Broken Journey and Impact Scope

### 2.1. Write a Verifiable Incident Statement

Instead of writing "payment system broken", describe it using this template:

> **[Subject]** performs **[journey/step]**, expecting **[outcome]**, but observes **[deviation]** since **[timestamp]**; estimated impact **[scope]** based on **[evidence source]**.

Hypothetical example:

> Since around 09:05, web users clicking "Pay" often wait several seconds before receiving a timeout message; the error rate of `POST /checkout` has increased compared to baseline. Initial data indicates product search and cart viewing still work. Impact on the mobile app is not yet confirmed.

A good statement always marks what is **verified**, **estimated**, and **unknown**. Do not extrapolate a handful of support tickets into "all users are affected", or use an HTTP `200` status to assert an order is completed if actual processing still sits in a queue.

### 2.2. Choose Measurements Close to User Outcomes

For each critical journey, define the **start point**, **successful end point**, and **meaningful failure point**. For example, with checkout:

- **Start:** user confirms payment.
- **Success:** the system confirms payment and the order reaches a valid business state; if the design includes asynchronous processing, check the final state rather than only the HTTP response.
- **Failure:** timeout, returned error, false transaction rejection, or order failing to transition to the expected state.
- **Segmentation:** web/mobile, app version, region, payment method type, customer segment, and time of occurrence — use only segments with sufficient sample size and without exposing personal data.

Useful indicators include journey completion rate, error rate, p95/p99 latency, pending transaction count, and synthetic monitoring responses. An **SLI** measures actual outcomes; an **SLO** is the defined target used to evaluate deviation from expectations. Incident **severity** must follow organizational policy and business impact, not be inferred from a generic CPU threshold.

## 3. Build the Dependency Chain from the Failing User Step

### 3.1. A Journey Crosses Many Boundaries

Hypothetical architecture example for a checkout operation:

```mermaid
flowchart LR
    U[Web user] --> E[DNS / CDN / API gateway]
    E --> C[checkout-api]
    C --> A[auth-service]
    C --> K[cart-service]
    C --> I[inventory-service]
    C --> P[payment-adapter]
    P --> X[Payment provider]
    C --> D[(order-db)]
    C --> Q[[message broker]]
    Q --> W[order-worker]
    W --> N[Notification / state sync]
```

The diagram is an **initial architectural hypothesis**, not proof that every real request passes through all nodes. Flows may branch by payment method; calls may run in parallel; the notification step may happen after the API has already replied. Do not force root cause deductions from a static diagram when live traffic is following a different configuration.

**Synchronous dependencies** directly affect the latency or response error of the current step (e.g., checkout waiting on `payment-adapter`). **Asynchronous dependencies** can break the subsequent outcome (e.g., the API accepts the order, but `order-worker` fails to process it). When tracing a journey, both must be inspected at the exact handoff points.

### 3.2. Create an Evidence-Based Dependency Map

1. **Locate the entry point:** failing screen and action, route/API, sample request, timestamp, deployment region, and application version.
2. **Follow a single request:** use `trace_id` propagated across services via context propagation to see parent–child spans, wait times, and status of each call.
3. **Cross-check volumes:** inspect metrics on each edge: request rate, error rate, latency, timeouts, retries, connection counts, and contended resources.
4. **Verify against live configuration:** actual routes, service discovery, service mesh, feature flags, deployments, versions, and outbound paths to external providers.
5. **Connect asynchronous processing:** use properly protected `order_id`/`correlation_id` values to link enqueue, consume, retry, dead-letter queue, and final state; distributed traces may not stitch automatically across every system.

If end-to-end traces are unavailable, you can still build the dependency chain using access logs, dependency maps, logs with correlation IDs, per-route metrics, and interface boundary records. Explicitly record **observability gaps**; the absence of a span for a service is not enough to prove that the service was never called.

### 3.3. Distinguish Three Directions When Reading the Map

For a node experiencing increased latency:

- **Upstream:** who is calling this node, and have the request rate or retry/fan-out patterns changed?
- **Inside the node:** are requests waiting in a queue, waiting on locks, waiting for connections, running CPU, running GC, or executing application logic?
- **Downstream:** are calls to databases, caches, networks, or other APIs slow or failing?

A service with high p95 may be a **victim** of slow downstream dependencies, or it may itself be introducing delay before calling downstream. Especially with parallel calls, do not sum child span durations to infer request latency; examine the **critical path**, wait intervals, and overlapping spans.

## 4. Locate the Divergence Point Using Metrics, Traces, and Logs

Each telemetry type answers a different question:

| Source | Strongest Question Answered | Watch Out For |
| --- | --- | --- |
| **Metrics** | When did the incident start, what are its scale and scope, and how is the trend changing? | Aggregated data can mask a small affected user group; check segmentation dimensions. |
| **Distributed traces** | For a specific request, which span or dependency edge accounts for the time? | Sampling, missing propagation, and async calls can create blind spots. |
| **Structured logs** | What specific error, timeout, rejection reason, or state transition occurred? | Must include timestamp, service, version, and correlation ID; avoid logging tokens, card details, or sensitive data. |
| **Change events** | Was there a deployment, config change, traffic surge, or provider change near the failure time? | Temporal coincidence only forms a **hypothesis**, not proof of causation. |

The analysis flow should be **measure impact → compare success/failure → find the earliest divergence point with evidence → test hypotheses on both sides of that point**. The "divergence point" is where traces, latency, or errors begin to differ between good and bad requests; it narrows the scope, though it is not guaranteed to be the root cause.

### 4.1. Compare Good and Bad Requests Under Equivalent Conditions

Pick two requests with similar route, version, payment method, and timestamp: one successful and one failed. Examine:

1. Total latency at the user boundary: DNS/TLS, page load, API, business confirmation process.
2. Which spans are added, missing, repeated due to retries, or abnormally long.
3. Whether time is spent in **execution**, **resource waiting**, **downstream waiting**, or **network waiting**.
4. Which span originated the error and how upstream services translated it into a code or status.
5. Whether the same pattern appears across multiple requests and multiple instances.

Do not read only one "clean" trace or one rare error trace. For broad-impact incidents, use metrics to confirm that the observed pattern actually explains the majority of the impact.

### 4.2. Sample Observability Queries

Assume the system exports Prometheus metrics with the names and labels below. These queries are **examples**: in practice, verify your system's metric names, histogram types, units, and labels.

```promql
# HTTP 5xx rate at the checkout boundary over a 5-minute window
sum(rate(http_server_requests_total{
  service="checkout-api", route="/checkout", status_code=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_total{
    service="checkout-api", route="/checkout"
  }[5m])),
  1e-6
)
```

```promql
# HTTP route p95 latency (in seconds, classic histogram)
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_duration_seconds_bucket{
      service="checkout-api", route="/checkout"
    }[5m])
  )
)
```

These two queries only observe HTTP requests and `5xx` errors. Business logic failures, client-side timeouts, abandoned requests, or asynchronously processed orders do not necessarily show up as `5xx`; supplement them with **journey completion rate** and final transaction state metrics. Also check absolute traffic volume: a 50% error rate across two requests requires a different interpretation than a 20% error rate across tens of thousands of requests.

A structured log supporting request tracing might look like this (illustrative data):

```json
{
  "time": "2026-11-30T02:09:14Z",
  "service": "payment-adapter",
  "version": "v2.8.0",
  "trace_id": "f2c4b9e1...",
  "operation": "authorize-payment",
  "error_type": "connection_acquire_timeout",
  "pool_wait_ms": 7100
}
```

Retain correlation IDs in telemetry under appropriate access controls, sensitive data masking, and retention policies. Do not paste access tokens, card details, or personal data into shared incident channels.

## 5. Practice Scenario: Checkout Times Out While Payment Provider Remains Fast

> **All figures and timestamps in this scenario are hypothetical**, intended to illustrate diagnostic and response methodology.

### 5.1. Initial Signals

At **09:05**, the `POST /checkout` error rate rises from around **0.3% to 12%**, and p95 latency jumps from **0.9 seconds to 8.2 seconds**. Around the same time, support receives reports of "clicking pay and waiting forever." Product browsing and shopping cart flows remain normal. A new `payment-adapter` release began rolling out at **09:00**.

At this point, there are at least three plausible hypotheses:

| Hypothesis | Evidence to Look For | What Could Refute It |
| --- | --- | --- |
| Payment provider is slow | Outbound HTTP call spans to provider are slow; timeouts from external side | Provider responds quickly and steadily once calls are actually sent. |
| `checkout-api` is overloaded | Queues/thread pools in `checkout-api` saturated, internal processing time up | `checkout-api` mainly waits on `payment-adapter` span; other branches stay fast. |
| `payment-adapter` has local resource contention | High connection acquisition wait time, pool exhausted, correlated with release | Connection wait time is normal, or anomaly predates the release. |

### 5.2. Working Backward from an Error Trace

A simplified sample trace of a slow request looks like this:

```text
POST /checkout                         8040 ms   DEADLINE_EXCEEDED
  ├─ auth-service                        42 ms   OK
  ├─ cart-service                        67 ms   OK
  ├─ inventory-service                  120 ms   OK
  └─ payment-adapter                   7410 ms   ERROR
       ├─ wait_for_connection          7100 ms   HIGH_WAIT / SATURATION
       └─ POST provider /authorize      180 ms   OK (on requests that acquire a connection)
```

Spans are not necessarily sequential or additive to the root duration; the snippet only highlights dominant latency. Some requests may time out while waiting to acquire a connection, so **not every trace contains a successful outbound call to the provider**.

At this step, the supported conclusion is: *checkout latency is concentrated in `payment-adapter`, specifically during the connection-wait phase*. There is not yet enough evidence to conclude why the pool is full.

Next, inspect metrics for active connections, pending acquire requests, wait times, and per-instance request counts. Comparing pre- and post-release configuration shows the outbound connection pool limit changed from **100 down to 10** per instance while traffic remained comparable to before. This explains why many requests queued before calling the provider; the concurrency change in the release only becomes compelling evidence when corroborated by pool wait latency, effective configuration, and post-mitigation trends.

### 5.3. From Detection to Mitigation

In this scenario, the response team can choose to **roll back the configuration/release** following the safe deployment procedure if that is the fastest, reversible option verified to fit the current state. The Incident Commander keeps focus on user impact; operations executes the change; communications provides status updates, even when the final root cause is not yet fully confirmed.

After a hypothetical rollback at **09:12**, monitoring through **09:18** shows checkout p95 returning to around **1.0 second**, errors down to **0.4%**, connection pool wait time dropping, and payment completion rate recovering. The team still needs to **reconcile pending or indeterminate-state transactions** to prevent duplicate charges or reporting success without confirmation. Recovery of an HTTP metric does not replace verifying business outcomes.

### 5.4. Lessons from This Case

If the team looked only at the `checkout-api` dashboard, they might scale replicas or tweak timeouts without addressing the actual bottleneck. If they only saw the slow `payment-adapter` span, they might blame the payment provider. Moving from journey → failing route → dominant span → **internal resource wait** phase → configuration change narrowed the cause with evidence and led to a verifiable mitigation action.

## 6. Diagnostic and Coordination Workflow in an Active Incident

System diagnostics is a **workstream within Incident Command**. The milestones below are examples for organizing response, not mandatory deadlines; adapt them to your organization's severity levels and runbooks.

| Phase | Core Question | Actions and Outputs |
| --- | --- | --- |
| **Confirm impact** | What can users no longer do? When did it start? | Record broken journey, affected customer segment, metrics vs. baseline; classify severity per policy. |
| **Establish coordination** | Who decides, who operates, who communicates? | For severe incidents, designate Incident Commander, investigator/operator, communications lead, and scribe; one primary incident channel. |
| **Map dependency chain** | Which boundaries do requests cross? | Trace or correlation ID, upstream/downstream list, error and latency charts per edge. |
| **Test hypotheses** | Where do latency/errors start and what evidence supports it? | Compare healthy/failing requests, inspect saturation, logs, change events; record hypotheses with refutation or confirmation results. |
| **Mitigate** | Which action reduces impact quickly with acceptable risk? | Rollback, traffic shift, feature isolation, load shedding, or controlled degradation; monitor post-action behavior. |
| **Verify recovery** | Are users completing the journey again? | Measure journey SLI, error rate, latency, backlog, transaction states; verify across relevant channels and post status updates. |
| **Learn from incident** | What helped or hindered detection and recovery? | Timeline, hypotheses evaluated, impact, contributing factors, observability gaps; blameless postmortem and runbook improvements. |

A small team may combine roles, but it must be clear **who decides** and **who is changing the system**. Avoid multiple people simultaneously testing independent remedies in production, as that increases risk and obscures which action actually worked.

### 6.1. Short Diagnostic Decision Tree

```mermaid
flowchart TD
    A[Users fail to complete journey] --> B{Can failing step be located?}
    B -- No --> C[Collect feedback, synthetic tests, frontend and API telemetry]
    C --> B
    B -- Yes --> D[Measure impact by step, route, time, and user cohort]
    D --> E{Trace/correlation ID available?}
    E -- Yes --> F[Compare good/bad requests and find divergence point]
    E -- No --> G[Cross-check access logs, per-edge metrics, and route config]
    F --> H{Where is the anomaly?}
    G --> H
    H -- Inside service --> I[Check queue, pool, CPU, GC, locks, deploys]
    H -- Downstream --> J[Check downstream timeouts, errors, latency, and health]
    H -- Unclear --> K[Expand sample and note observability limits]
    I --> L[Test hypotheses and apply safe mitigation]
    J --> L
    K --> D
    L --> M[Measure journey recovery and check pending transactions]
```

### 6.2. How to Communicate While Investigating Cause

A useful stakeholder update should separate **facts**, **actions**, and **confidence level**:

> **09:10 — Investigating:** Some web checkout requests have been experiencing high latency or timeouts since around 09:05. Product browsing and cart flows do not currently show similar impact. The team is inspecting the call path from checkout to payment processing and preparing mitigation options. Root cause is not yet confirmed. Next update per incident communication cadence.

Do not present unverified hypotheses as official root cause, and do not promise recovery ETAs without basis. Update whenever impact scope, actions, risk, or recovery status changes.

## 7. Common Traps When Tracing Dependencies

| Trap | Why It Is Dangerous | Remedy |
| --- | --- | --- |
| Starting from the alerting host | The alert may reflect a downstream/upstream consequence, not the error origin. | Tie alerts to affected user journeys and routes. |
| Equating `5xx` with all user failures | Client-side errors, pre-response timeouts, wrong business logic, and async failures can be missed. | Track journey completion outcomes and final states. |
| Treating the slowest span as root cause | A parent span may simply be waiting on downstream or waiting on pools, locks, or queues. | Analyze parent–child structure, wait phases, and evidence on both sides. |
| Blaming the most recent change | Temporal coincidence can be random; other changes, load, or providers remain candidates. | Verify technical mechanism, error distribution, and post-mitigation effect. |
| Summing durations of all spans | Parallel spans overlap; total sum does not equal user-perceived latency. | Identify the critical path and true wait times. |
| Measuring only synchronous services | Queues can build backlog or workers can fail after the API returns success. | Track enqueue → consume → final business state. |
| Blindly increasing retries or timeouts | Retries can multiply load and exhaust pools; longer timeouts make users wait longer. | Consider retry budgets, backoff, idempotency, circuit breakers, and concurrency limits. |
| Closing incident as soon as dashboards turn green | Stuck transactions, backlogs, and data needing reconciliation may still remain. | Verify end-to-end recovery over an observation window appropriate for real traffic. |

## 8. On-Call Checklist for Live Incidents

Before and during investigation, check off each item based on citeable evidence:

- [ ] Stated the **journey, broken step, and expected outcome** from the user's perspective.
- [ ] Recorded start time, impact scope, metric sources, unknowns, and severity per runbook.
- [ ] Identified the route or entry point; obtained `trace_id`/correlation ID or an alternative when traces are missing.
- [ ] Built **verified dependency edges**, including both synchronous and asynchronous processing where relevant.
- [ ] Compared failing requests with equivalent healthy requests, paying attention to critical path, retries, and resource waits.
- [ ] Checked metrics, logs, and deploy/configuration changes at the divergence point; recorded hypotheses and supporting/refuting evidence.
- [ ] Agreed on Incident Commander, operators, and update cadence when the incident requires Incident Command.
- [ ] Selected mitigation with measurable effects; considered idempotency, consistency, and transaction data risks.
- [ ] Verified **users can actually complete the journey again**, along with backlog and indeterminate transactions.
- [ ] Saved timeline, decisions, telemetry gaps, and improvement ideas for alerts, dashboards, runbooks, and drills in a blameless postmortem.

## 9. Self-Check Questions

**1.** A dashboard shows high latency on `checkout-api` and `payment-adapter` is also slow. Why can we not conclude `payment-adapter` is the root cause yet?

**Suggested answer:** `payment-adapter` may be waiting on the provider, connection pool, locks, or another resource; or it may be experiencing a sudden upstream traffic spike. Check child spans, wait times, resource metrics, recent changes, and impact distribution.

**2.** The order creation API returns HTTP `202 Accepted`, yet users receive no confirmation after 30 minutes. What must be added to the dependency chain?

**Suggested answer:** Track the message broker, consumer, retries, dead-letter queue, order state updates, and notification channel; success measurement must be based on final business state, not stop at HTTP `202`.

**3.** After a rollback, HTTP errors drop, but hundreds of payments remain "pending." Should full recovery be declared?

**Suggested answer:** Not yet. Classify and reconcile pending transactions, verify there are no duplicate payments or orders, monitor journey completion rate, and only then confirm recovery scope and timestamp per incident procedure.

---

**Remember:** What incident management protects is **user outcomes**. Start at the failing step in the journey, traverse each dependency boundary with evidence, locate the divergence point, and test hypotheses. Use those findings to prioritize mitigation, coordinate Incident Command, verify end-to-end recovery, and improve the system through a blameless postmortem.
