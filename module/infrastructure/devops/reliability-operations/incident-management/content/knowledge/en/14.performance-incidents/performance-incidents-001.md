# Distinguishing Increased Latency, Decreased Throughput, and Increased Error Rate

A checkout service may still return HTTP 200 for many requests yet take **2.5 seconds** instead of **250 milliseconds**. Another service responds extremely quickly with HTTP 503 to half of its customers. A third service sees a sharp drop in successful requests per second, even though the latency dashboard for **requests that still complete** remains green. All three can be performance incidents, yet their symptoms, blast radius, investigation paths, and mitigation actions are **not the same**.

In the **DEVOPS_INCIDENT_MANAGEMENT** module, the **Performance Incidents** topic must be viewed through the lens of incident management: detecting real impact, assigning severity, mobilizing Incident Command when needed, finding root causes without jumping to conclusions from a single chart, mitigating safely, verifying recovery with business data, and recording decisions to learn through blameless postmortems, runbooks, and game days.

**Learning objectives:** After this lesson, you will be able to distinguish and accurately calculate **latency**, **throughput**, and **error rate**; recognize why one green metric can mask an incident; build an observability set covering traffic, latency, errors, backlog, and user experience; choose actions based on symptom patterns; and confirm recovery only when sufficient evidence exists across the entire affected business flow.

## 1. Three Metrics Answer Three Different Questions

| Metric | Core Question | Common Units | What Can Happen When It Degrades |
|---|---|---|---|
| **Latency** | *How long does one request or transaction take to complete?* | ms, s; p50, p95, p99. | Users have to wait, risking timeouts, retries, or task abandonment. |
| **Throughput** | *How many requests or units of work does the system complete per unit of time?* | requests/s, transactions/s, messages/s, jobs/min. | Fewer transactions are processed; orders, queues, or batches accumulate. |
| **Error rate** | *How many requests or transactions are considered failed out of a clearly defined total?* | %, errors/s; error counts by type. | Customers cannot complete operations, triggering retries, data errors, or business impact. |

**Do not treat them as three names for the same problem.** Latency typically describes **the duration of one unit of work**; throughput describes **the rate of completing many units of work**; error rate describes **the proportion of failures within a defined sample**. They may rise/degrade together, or change independently.

Examples:

- p95 increases from 200 ms to 2 seconds while throughput and error rate stay nearly unchanged: the service is **slow but still returning results**.
- Successful throughput drops from 100 to 40 transactions/s while the visible error rate looks very low: requests may be **queued, blocked at an upstream layer, or not completing within the measurement window**.
- Error rate rises from 0.2% to 20% while p95 on **successful** requests is low: the service may be **failing fast**, returning errors immediately instead of waiting.
- Processed request throughput increases while successful payment orders do not increase: there may be a **retry storm**, where a single business operation is called multiple times.

### “Increased Latency” Does Not Equal “Lower Successful Processing Rate”

A service can still complete 100 requests/s when p95 rises, provided it has enough concurrency and resources to process many requests simultaneously. Conversely, a service that returns errors immediately can report very high throughput while delivering zero value to customers. Therefore, you must also ask **what kind of work is being counted and whether the outcome is useful**.

## 2. Latency: Measured from Where to Where?

### 2.1. Defining the Start Point and End Point

Latency has multiple layers:

| Measurement | Start and End | Appropriate When |
|---|---|---|
| **Client-perceived latency** | User/API caller initiates the operation → receives the final result or times out. | Evaluating real user experience and user-facing SLOs. |
| **Gateway/edge latency** | Gateway receives request → returns response to client. | Checking edge behavior: routing, upstream, rate limiting, and timeouts. |
| **Application service time** | Application begins processing → generates response. | Finding time spent inside the application, though it may omit queues before the app. |
| **Dependency latency** | Starts calling DB/cache/vendor → receives response or error. | Isolating a downstream dependency. |
| **End-to-end business duration** | Customer starts checkout → transaction is properly confirmed, including asynchronous processing if within the service goal. | Detecting when the API returns 200 but the order remains stuck. |
| **Queue wait / processing time** | Message is enqueued → worker begins processing; worker begins → completes. | Distinguishing slowness due to waiting from slowness due to execution. |

**Never compare two different measurement boundaries directly** without labeling them. If application p95 is 150 ms while user-perceived p95 is 2 seconds, the gap may sit in the network, gateway, client-side loading, retries, or a queue in front of the app.

In particular, measuring **HTTP response** latency does not necessarily measure the true business outcome. An API that returns 202 Accepted very quickly while batch order processing takes 20 minutes can still impact users.

### 2.2. Why Are p50, p95, and p99 Needed Instead of Only the Average?

Suppose 100 requests consist of 95 fast requests around 100 ms and 5 requests taking 5 seconds. The average will be pulled up, but it **does not clearly show how bad the slowest group is**. Percentiles help interpret the distribution:

- **p50**: roughly half of the samples have latency not exceeding this value.
- **p95**: roughly 95% of the samples do not exceed this value; roughly 5% in the tail are slower.
- **p99**: roughly 99% of the samples do not exceed this value; sensitive to tail latency, but prone to fluctuation when traffic is low.

Percentiles are computed over **a specific set of requests and a time window**. `p95 = 800 ms` does not mean every request takes 800 ms, nor does it mean “95% of the service is healthy” if the remaining 5% are critical transactions.

**Note:** A p95 percentile over **successful requests** can hide timeouts, because failed requests are excluded from the sample. To assess an incident, you must inspect simultaneously:

1. Latency of all **finished** requests if the system measures them.
2. Latency of **successful** requests, broken down by endpoint/business type.
3. **Timeouts, cancellations, and in-flight requests**, because they may not appear in the completed-request histogram.
4. Error rate and end-to-end transaction experience.

### 2.3. Percentiles and Measurement Windows Can Set Traps

- p99 on an endpoint with only a few requests in 5 minutes can swing dramatically between windows; inspect **sample count** and synthetic checks.
- Averaging per-pod p95 values **does not produce the system-wide p95**. For compatible histograms, aggregate bucket counts first and then compute the percentile.
- A dashboard with 5-minute buckets can smooth over a 40-second timeout spike. During triage, use appropriate windows while keeping enough samples to avoid noise.
- If the system only measures completed requests, stuck requests may stay out of the metrics until they finish or time out: add **in-flight requests, queue age, and client timeouts**.
- Do not immediately blame rising latency on an application bug; **the network, database, downstream services, browsers, and retries** can all contribute.

## 3. Throughput: Separate Incoming Load, Completion Capacity, and Useful Outcomes

The phrase “RPS dropped” is easily misunderstood if you do not know where the counter sits.

| Preferred Name | Definition | Operational Meaning |
|---|---|---|
| **Offered load / ingress rate** | Requests arriving at the service boundary per unit of time. | **Demand** the system is receiving; may include retries. |
| **Accepted rate** | Requests admitted for processing or enqueued. | Shows actual load entering the system after filtering/rate limiting. |
| **Completion throughput** | Units of work reaching a terminal outcome per unit of time, including successes or failures if so defined. | Capacity to produce outcomes; must be paired with outcome breakdown. |
| **Successful throughput / goodput** | **Successful and business-valuable** transactions per unit of time. | Closest to the outcome users expect. |
| **Failure throughput** | Failed requests reaching a terminal outcome per unit of time. | Portion of load processed without producing a successful outcome. |
| **Backlog/queue depth** | Work accepted but not yet completed. | Signal that acceptance rate exceeds service capacity or background processing is congested. |

If incoming requests rise from 100 to 160/s while successful transactions drop from 100 to 80/s, **higher ingress RPS does not mean better performance**. Most of the incoming load may be retries while the system is saturated.

If completion RPS drops when **ingress also drops**, it may simply reflect fewer users or less work, not necessarily an incident. Compare against baselines by hour, day, business cycle, partner traffic, campaigns, and upstream health.

### 3.1. Formulas and Conditions of Applicability

Suppose over a measurement window of length \(\Delta t\), the system observes:

\[
\text{Completion throughput} = \frac{N_{\text{completed}}}{\Delta t}
\]

\[
\text{Goodput} = \frac{N_{\text{successful business operations}}}{\Delta t}
\]

Units must be explicit: requests/s, orders/s, or jobs/min. Do not compare orders/s with HTTP requests/s if one order generates multiple HTTP calls or retries.

When a queuing system **accepts all work**, has no cancellations, and loses no work outside measurement, the difference between arrivals and completions over an interval changes the **backlog**:

\[
\Delta Q \approx N_{\text{accepted}} - N_{\text{completed}}
\]

In practice, however, there may be **rejections, cancellations, requeues, dead-letters, retries, and branched work**. Inspect the data flow before interpreting this difference as “all remaining requests are sitting in the queue.”

### 3.2. Do Not Confuse Throughput with Maximum Capacity

An observed throughput of 80 requests/s does not tell you the system **has a maximum capacity of only 80 requests/s** if demand at that moment was also only 80 requests/s. To understand capacity, examine demand, utilization, concurrency, and controlled load testing.

**Goodput is the key metric** during an incident: a system returning 10,000 fast error responses per second can show high HTTP throughput while users complete zero additional transactions.

## 4. Error Rate: The Numerator and Denominator Determine the Conclusion

### 4.1. Basic Formula

For a set of requests with outcomes in the same scope and window:

\[
\text{Error rate} = \frac{N_{\text{failed}}}{N_{\text{total eligible}}} \times 100\%
\]

If 90 requests **finished**, of which 9 were classified as errors, then **error rate over finished requests = 9/90 = 10%**. Do not automatically call that “10% of users failed” if a single user can send multiple requests.

**The denominator must be stated explicitly:** all requests at edge, completed requests at app, logical checkout attempts, transactions requiring reconciliation, or unique customers. These numbers can diverge dramatically during a retry wave.

### 4.2. Which Errors Should Be Counted?

| Outcome Type | Should It Count as an Error? | What Must Be Clarified |
|---|---|---|
| **HTTP 5xx from the service** | Usually included in availability/error SLI. | Some gateways generate 5xx on behalf of the service; know the measurement point. |
| **Client timeout or connection reset** | Usually a failure from the customer's perspective if the operation did not complete. | May not be logged as 5xx by the service; requires client/edge telemetry. |
| **HTTP 429/rate limited** | Depends on SLO and product expectations. | May be intentional load shedding, yet still user impact if the customer cannot complete the action. |
| **HTTP 4xx due to invalid input** | Usually excluded from backend availability errors. | Could indicate a logic bug or API change if 4xx spikes abnormally for valid requests. |
| **HTTP 200 but wrong or incomplete transaction** | Can be a **severe business error**. | Requires business SLIs/reconciliation, not just HTTP status codes. |
| **Retry failed then succeeded** | Depends on unit of measurement: attempt-level has errors; logical operation-level may succeed slowly. | Track both per-attempt failure rate and eventual completion rate. |
| **Cancelled request** | Depends on cause and SLO. | Users abandoning due to slowness differs from a client intentionally cancelling because they no longer need the action. |

**An HTTP status code is not enough to conclude business impact.** For payments, a 500 response can occur **after funds have already been captured**; uncontrolled client retries can cause duplicate charges. Conversely, HTTP 200 may only confirm the request was received rather than guaranteeing the order finished processing.

### 4.3. Watch Out When Completed Requests Drop

If a large share of requests are still waiting and have not yet timed out, **the denominator of completed requests shrinks**. An error rate computed over finished outcomes can look temporarily low while user experience is terrible. Check additionally:

- Ingress and accepted rates.
- In-flight/concurrency, queue depth, and oldest job age.
- Client-side timeouts or requests without responses.
- Ratio of transactions completing **before the business deadline**, not merely transactions that eventually return a result.

When traffic is 0, the error rate is **not 0% in the sense of a healthy service**; division with zero samples must be displayed as **insufficient data**, paired with synthetic checks and telemetry source health.

## 5. Relationships Among the Three Metrics: No Single One-Way Rule

The three symptoms often appear together when a bottleneck saturates, but their relationship depends on **architecture, load, queueing, timeouts, retries, and load-shedding policies**.

~~~mermaid
flowchart TD
    A["High demand / rising retries / slow dependency"] --> B["Resource or dependency reaches limit"]
    B --> C["Queue and in-flight increase"]
    C --> D["Tail latency rises"]
    D --> E["Timeouts / cancellations / retries"]
    E --> F["Error rate rises or goodput drops"]
    E --> A
    B --> G["Load shedding / fail fast"]
    G --> H["Errors rise rapidly; latency of completed requests may stay low"]
    B --> I["Backpressure or admission limit"]
    I --> J["Successful throughput may drop, even if some requests remain fast"]
~~~

### 5.1. Queueing and Little's Law

In a **stable system in steady state** with consistently measured work flow, Little's Law gives the relation:

\[
L = \lambda W
\]

Where:

- \(L\): average number of work items **currently inside the system**.
- \(\lambda\): average **actual completion throughput** in steady state.
- \(W\): average time one item spends in the system, including wait and processing if defined that way.

For example, if a stable system completes 100 jobs/s and average time in the system is 0.2 s, average concurrency is approximately **20**. If throughput remains 100/s while average time rises to 1 s, average work inside the system is approximately **100**, under the same measurement boundary.

**Do not mechanically apply this formula to reason about an erupting incident**, when backlog is growing continuously, traffic fluctuates wildly, requests are dropped, or measurement points are inconsistent. During that phase, tracking queue/in-flight and inflow/outflow directly is far more useful than plugging numbers into a non-existent equilibrium.

### 5.2. Four Key Combined Patterns

| Observed Pattern | Plausible Interpretation | Do Not Jump to Conclusions |
|---|---|---|
| **Latency rises, throughput holds, error rate holds** | System is slower but concurrency is still sufficient; slow downstream, GC, network, locks. | “No incident because errors haven't increased.” |
| **Latency rises, goodput drops, error rate rises** | Saturation, queueing, timeouts, retries, or dependency failure. | “High CPU must be the root cause.” |
| **Error rate rises, latency of completed requests drops** | Fail fast, circuit breaker, immediate 503/429 responses; slow requests leave the success sample. | “Latency dropped so customers have recovered.” |
| **Throughput drops, error rate low, latency of finished requests normal** | Natural demand drop; or load blocked upstream, or work is stuck/unfinished. | “Everything is healthy because errors are 0 and p95 is low.” |

A common fifth pattern is **ingress RPS rises while goodput drops** due to a retry storm. Here, the very attempts meant to recover from client-side timeouts overload the dependency further; you must measure **logical transaction success**, not just attempt count.

### 5.3. The “First Symptom” Is Not Necessarily the “First Cause”

Latency p95 may rise before 5xx and before throughput drops; that **does not prove latency itself caused the errors**. Equally, dependency timeouts may start first, yet dashboards only alert on p95 once queues grow large enough. Alert order is shaped by **rule thresholds, windows, collection lag, and measurement placement**.

In the live incident log, record **when metrics began degrading, when alerts fired, who acknowledged, and when verification occurred**. Postmortems later cross-check mechanisms without rewriting the timeline around hindsight.

## 6. Measuring at the Right Layer: User, Edge, App, Dependency, and Background

A dashboard that only inspects the application service can miss failures **before requests reach the app** or **after HTTP returns success**.

| Measurement Layer | What to Measure | Blind Spots If Viewing Only This Layer |
|---|---|---|
| **Client / RUM / synthetic** | Operation completion, user-perceived duration, timeouts, retries, region/device. | May have smaller samples or depend on SDK and synthetic coverage. |
| **API gateway / load balancer** | Ingress RPS, status, rejected rate, upstream latency, active requests. | Cannot see business outcomes after 202 Accepted. |
| **Application service** | Completed RPS, success/failure outcomes, request latency histogram, concurrency, thread pool. | Misses requests blocked at edge or cancelled by client before reaching app. |
| **Dependency** | DB query latency, connection pool wait, cache hit/miss, vendor timeouts and retries. | Dependency errors do not always mean customer impact. |
| **Queue / worker** | Enqueue, dequeue, completion, lag, age, retries, dead-letter, idempotency. | User-journey slowness is obscured if jobs lack business ID correlation. |
| **Business outcome** | Confirmed orders, reconciled payments, properly issued invoices. | Requires defined windows and deduplicating retried transactions. |

When analyzing end-to-end, trace **the path of a transaction**: client → gateway → checkout → payment-gateway → order-worker → business outcome. Use controlled request/trace IDs to see where latency sits and whether one failure spawns retries or secondary effects.

### Segment Breakdown

Aggregate statistics can hide affected groups:

- **Route/endpoint:** login is healthy, checkout is failing.
- **Region/zone:** region A is slow, region B is normal.
- **Tenant/customer segment:** a few VIP customers fail 100% while overall error rate stays low.
- **Payment method:** card times out, bank transfer works normally.
- **Version/feature flag:** canary routing v2 fails, routing v1 is healthy.
- **Request type:** reads are fast while writes are slow; small transactions succeed while large ones time out.

Require a **minimum traffic sample** per segment; for low-traffic regions, add synthetic checks or real-flow verification. Never “average everything together” to ignore an identified impacted group.

## 7. Unified Formulas and Measurement Example

Suppose the table below illustrates statistics at **the same defined measurement point**, in windows long enough to capture the corresponding activity. Throughput is in requests/s, p95 is over **successful** checkout requests, and error rate is over **finished requests**.

| Metric | Normal | During Incident | Post-Mitigation, Monitoring |
|---|---:|---:|---:|
| **Offered ingress load** | 100/s | 160/s | 110/s |
| **Completion throughput** | 100/s | 90/s | 110/s |
| **Goodput** | 99.8/s | 81/s | 109.45/s |
| **Completed failures** | 0.2/s | 9/s | 0.55/s |
| **Error rate over completions** | 0.2% | 10% | 0.5% |
| **p95 latency of successful requests** | 250 ms | 2,400 ms | 380 ms |
| **Queue / in-flight** | Stable | Clearly rising, needs investigation | Dropping toward controlled threshold |

The numbers are chosen to satisfy the relations:

~~~text
Normal:          99.8 success/s + 0.2 failure/s = 100 completions/s
Incident:        81 success/s + 9 failure/s = 90 completions/s
Post-mitigation: 109.45 success/s + 0.55 failure/s = 110 completions/s

Incident error rate = 9 / 90 = 10%
Completion throughput drop: (100 - 90) / 100 = 10%
Goodput drop: (99.8 - 81) / 99.8 ≈ 18.84%
Successful p95 increase: 2,400 / 250 = 9.6x
~~~

**Interpretation warning:** Offered load of 160/s alongside 90/s completions does not mean exactly 70 requests/s are piling up in the queue without knowing **how many requests were accepted, rejected, cancelled, retried, or remain in flight**. Check both boundaries and counters at each layer, avoiding unverified subtraction.

If 160/s is mostly retries, the number of **logical checkout transactions** users actually intend to make may not have increased proportionally. You need goodput by **logical order/payment ID** to detect retries yielding no business outcome.

### Common Pitfall: Faster 200s Yet Fewer Users Succeed

After enabling a circuit breaker, the system returns 503 in 20 ms for requests that previously timed out after 5 seconds. The histogram **of all completed responses** may show a lower p95 even as success rate falls. That is **reducing wait time for error responses**, not restoring the service. Reports must separate successful-request experience from transaction completion rate.

## 8. Designing Dashboards and Alerts for Performance Incidents

A useful command dashboard should show **experience**, **work flow**, and **candidate causes**:

| Row / Chart | Contents | Question to Ask When Anomalous |
|---|---|---|
| **User journey SLI** | Checkout completion rate, operations succeeding on time, RUM/synthetic latency. | Are users able to finish their task? |
| **Latency distribution** | p50/p95/p99 and histogram, split by success/failure/timeout. | Is there a slow tail? Are samples missing because requests haven't finished? |
| **Traffic & goodput** | Offered, accepted, completed, business success, rejected. | Is demand rising or is serving capacity falling? |
| **Failure rate & counts** | 5xx, timeouts, 429, business errors, absolute counts. | What is the denominator, and which region/route owns the errors? |
| **Saturation & concurrency** | CPU, memory, GC, thread pool, DB pool wait, in-flight, connection count. | Is any resource or wait path hitting its limit? |
| **Async effects** | Queue depth/oldest age, retries, dead-letter, reconciliation. | Are effects persisting even after the API looks healthy? |
| **Change & dependency markers** | Deploys, feature flags, config, vendor incidents, traffic shifts. | What changed near degradation onset? Mere correlation or causal evidence? |

### 8.1. Illustrative Alert Formulas

~~~text
# Policy expression example, not tool configuration:
latency_degraded =
  p95_success_checkout_5m > service_latency_threshold
  AND completed_success_samples_5m >= minimum_sample_size

business_failure_degraded =
  failed_logical_checkouts_5m / eligible_logical_checkouts_5m
    > business_error_threshold
  AND eligible_logical_checkouts_5m >= minimum_sample_size

capacity_warning =
  offered_load_5m > completed_throughput_5m
  AND queue_age_is_rising()

critical_data_risk =
  reconciliation_mismatch_detected()
~~~

**Metric names, thresholds, and windows are illustrative examples.** You cannot derive universal p95 or error rate thresholds across all systems. A duplicate financial charge may require immediate escalation even at low traffic before `minimum_sample_size` is met; data-risk paths need independent triggers.

### 8.2. Use Short and Long Windows Together

- **Short windows** catch sudden drops and rapid recovery/recurrence, but are noisy with few samples.
- **Long windows** show trends and sustained impact, but can delay detection of brief, severe error bursts.
- When comparing “before/after”, keep **the same measurement point, labels, and error classification**. Changing denominators across two charts can fabricate a false improvement.
- With a defined SLO, **error-budget burn-rate** across multiple windows can trigger appropriate response levels, while still requiring checks on business impact and telemetry validity.

### 8.3. Prometheus-Style Query Reference

The snippets below **illustrate calculation logic** assuming the system *already instruments* the corresponding metrics. Metric names and labels are hypothetical; adapt them to your actual system:

~~~promql
# Completed request throughput (requests/s) on checkout:
sum(rate(app_requests_total{service="checkout"}[5m]))

# Goodput based on a conventional outcome="success" label:
sum(rate(app_requests_total{service="checkout",outcome="success"}[5m]))

# Error rate of completed responses, unit ratio 0..1:
sum(rate(app_requests_total{service="checkout",outcome="server_error"}[5m]))
/
clamp_min(sum(rate(app_requests_total{service="checkout"}[5m])), 0.000001)

# p95 of successful requests (histogram buckets in seconds):
histogram_quantile(
  0.95,
  sum by (le) (
    rate(app_request_duration_seconds_bucket{service="checkout",outcome="success"}[5m])
  )
)
~~~

**Important limitation:** A ratio using `outcome="server_error"` only counts errors carrying that label; client timeouts, gateway 429s, and business errors may not appear. The small denominator floor used to avoid division by zero **does not turn zero-traffic data into proof of health**. Display sample counts/observability health and maintain separate alerts for telemetry loss.

Histogram buckets across instances should only be summed when **bucket boundaries and units match**. Never average per-pod p95 values as an overall p95; compute quantiles after summing buckets.

## 9. Triage Process: Start with Impact, Not CPU

When any of the three metrics degrades, on-call should run a short loop:

1. **Verify the signal is real:** is telemetry still arriving; are sample count, aggregation, time window, and labels valid? What do synthetics/clients report?
2. **Assess impact:** which key functions are slow, failing, or incomplete? Is there data loss, duplication, or growing backlog?
3. **Isolate scope:** region, tenant, route, version, dependency, new/existing traffic.
4. **Separate offered, completed, and goodput:** is traffic rising due to demand or retries? Did completions drop due to the system or upstream blocking?
5. **Compare all three metrics in the same window:** p95/p99, error rate with stated denominator, goodput; plus queue/in-flight.
6. **Check dependencies and changes:** deploys, feature flags, DB pool, cache, traffic shifts, vendors. Label **hypotheses** rather than jumping to conclusions.
7. **Assess severity and declare when thresholds are met:** if users face impact or severe risk exists, mobilize Incident Command without waiting for RCA.
8. **Plan measurable mitigation:** what change could improve what metric, what are the risks, and how to reverse it?

### Quick Question Matrix by Initial Symptom

| Initial Signal | Ask Immediately | Next Source to Inspect |
|---|---|---|
| **p95 rises** | Is slowness at client, gateway, or dependency? Are requests failing to finish? | Trace waterfalls, per-route histograms, pool wait, queue age, client timeouts. |
| **Completion throughput drops** | Did offered load change? Are requests rate-limited, dropped, stalled, or queued? | Ingress/accepted/completed, 429/503, in-flight, queue, upstream traffic. |
| **Goodput drops** | Is one logical operation retried repeatedly or is demand genuinely lower? | Business success, unique order IDs, retries, timeouts, client journey. |
| **Error rate rises** | What is the denominator? Are errors 5xx, timeouts, 429, 4xx, or business failures? | Client+edge+app outcomes, logs, segmentation by region/route. |
| **One metric turns green again** | Have the remaining metrics and business outcomes recovered? | Synthetic E2E, backlog, reconciliation, per-segment checks. |

### What to Record in the Live Incident Log

~~~text
09:07 DETECTION
Checkout success rate below threshold; p95 elevated in region A.
Verified: metric has sufficient samples, synthetic checkout also failing.
Unknown: whether error is at gateway or payment dependency.

09:10 DECLARED SEV2
IC assumes role; Technical Lead checking timeouts, queues, and retries.
First comms update at 09:15; next update at 09:30.

09:16 HYPOTHESIS
Suspect new retry policy is increasing load on payment-gateway.
Evidence: dependency timeouts and retry attempts rose concurrently;
root cause not yet concluded.
~~~

Record **date/timezone, source, actor, confidence level, and next action** in real systems. Examples omit dates for readability.

## 10. Diagnosing Three Typical Incident Archetypes

### 10.1. Latency Spike Due to a Slow Dependency Path

**Signs:** p95 rises from 250 ms to 1.8 seconds; error rate has not risen much yet; completion throughput remains near normal.

**Hypotheses worth testing:** DB pool waiting for connections, lock contention, cache misses, network latency, slow vendor API, GC pauses, abnormal query/transaction counts.

**How to verify:** Traces of slow requests, per-span timings, pool wait, cache hit ratio, dependency errors/timeouts, testing one representative request path.

**Context-dependent mitigation:** shift to fallback path, trim non-essential queries, adjust timeouts or safely enable caching, roll back recent changes when evidence supports it. Every change must evaluate **data correctness and reversibility**.

**What not to do automatically:** raise timeouts indefinitely to “lower error rate” without checking queues. This can make users wait longer, balloon in-flight requests, and worsen saturation.

### 10.2. Throughput Drop Due to Capacity or Admission Bottleneck

**Signs:** ingress 140/s, completions 70/s, queue age rising, CPU or worker pool near limits; error rate on completions may initially appear low.

**Hypotheses:** concurrency limits, congested thread pool, growing queues, upstream routing issues, rate limits, exhausted DB connection pool, or heavy new workload.

**How to verify:** distinguish requests **rejected**, **waiting**, **in progress**, completed, and **cancelled**. Determine how many logical operations finish on time.

**Context-dependent mitigation:** apply controlled admission limits, prioritize critical flows, shift traffic away from unhealthy regions, enable backpressure, scale capacity where the bottleneck allows, or pause non-essential batches. **Scaling only the app** when the bottleneck is a shared database can make backend load worse.

**Consideration:** load shedding may help admitted requests finish faster, yet the 429/503 rate and impact on rejected customers **must never be hidden**.

### 10.3. Error Rate Spike Due to Fail-Fast or Timeouts

**Signs:** 503s jump within seconds, latency on completed responses may drop, successful business operation rate plunges.

**Hypotheses:** unavailable dependency, open circuit breaker, broken credentials/config, rate limit, bad deployment, network resets, or service crashes.

**How to verify:** break down status/outcomes, 503 source (gateway vs app), client and dependency timeouts, circuit breaker state, recent changes, success rate per transaction type.

**Context-dependent mitigation:** roll back/disable flag, route to healthy dependency, roll back circuit breaker config if safe, use pre-designed graceful degradation, cap retries with jitter and idempotency; avoid blind retries adding load.

**Outcome to measure:** **completed transaction** rate rises, 5xx/client timeouts fall, latency and backlog trend toward thresholds, and data shows no duplicates or gaps.

## 11. Incident Command: Using the Three Metrics to Triage Severity and Assign Roles

There is no universal rule that “p95 over 1 second is SEV1” or “5xx above 5% is always SEV2”. Severity must reflect **actual impact, core functionality, customer scope, duration, data risk, and mitigation options**, per organizational policy.

| Situation | What to Evaluate When Classifying | Response Organization |
|---|---|---|
| Only a minor route is slow, within SLO, users still finish. | Is this a regression needing a ticket rather than an incident? | On-call triage, service owner monitors. |
| Checkout p95 rises 10x, many users abandon tasks despite low 5xx. | Latency breaches business deadline; conversion impact. | May require declare/escalate; IC and Technical Lead coordinate. |
| High ingress, dropping goodput, rising queues, spreading timeouts. | Multi-service impact, retry storm risk, and data consequences. | Mobilize Incident Command, split dependency/queue/business workstreams. |
| Only a handful of transactions produce duplicate payments. | Data/financial risk can be severe even at low error rates. | Trigger dedicated risk-threshold response. |
| 5xx alert spikes from test traffic with no production impact. | False positive, label/test traffic source. | Log triage; do not declare false incident if thresholds aren't met. |

**Roles in a performance incident:**

- **Incident Commander (IC):** sets priorities to reduce impact, assigns roles, updates severity, decides transitions to Monitoring/Resolved based on evidence, and maintains communication cadence.
- **Technical Lead:** forms hypotheses, locates bottlenecks via traces/metrics, designs mitigations, and proves technical effectiveness.
- **On-call/SME:** executes authorized checks or changes; database/network/queue/vendor specialists support dedicated tracks.
- **Communications Lead:** articulates what users are experiencing, confidence level, and next update time without promising unfounded ETAs.
- **Scribe:** logs when signals degraded, alerts, decisions, actions, outcomes, sources, and change timestamps.

One incident can trigger multiple latency, throughput, and error-rate alerts. They should generally be **linked into one incident record** when sharing the same impact wave; yet keep the ability to triage independently if evidence reveals two distinct issues.

## 12. Mitigation: Choose Actions from Symptoms and Re-Verify All Three Dimensions

| Intervention | Can Help When | Risks to Check | Proof of Success |
|---|---|---|---|
| **Rollback deploy/config/feature flag** | Removes change driving latency/error spike. | Schema/data compatibility, in-flight requests, other regions. | Goodput rises, errors and latency fall, data remains valid. |
| **Cap retries / backoff + jitter** | Cuts self-amplifying load on dependencies. | May cause some requests to fail earlier before deadline. | Attempt rate drops while logical success rises; no duplicate transactions. |
| **Circuit breaker and graceful degradation** | Isolates failing dependency, preserves core flows. | Fail-fast raises error rate; secondary features degrade. | Priority flows complete; remaining impact is transparently communicated. |
| **Load shedding / rate limit** | Protects capacity and lowers queueing for admitted requests. | Customers are rejected; requires transparent 429/503 and fairness. | Priority traffic goodput/timeliness improves; rejections are controlled. |
| **Scale capacity** | Relieves congestion if bottleneck is truly at a scalable tier. | Increases DB/vendor connections or cost; may worsen downstream bottleneck. | Queues, p95, and goodput improve; downstream stays stable. |
| **Traffic shift / reroute** | Bypasses unhealthy region or dependency. | Fallback region capacity, consistency, and session state. | Business outcomes succeed across all involved regions without secondary errors. |
| **Pause batch / throttle queues** | Prioritizes real-time transactions, relieves background pressure. | Backlog grows; deadline-bound batch jobs may slip. | Interactive latency/goodput improve and backlog has a drain plan. |

Every mitigation decision must state **hypothesis, scope, owner, approver if required, reversal path, expected metrics, and verification checkpoint**. Effects must be observed **after the action**; a rollback command succeeding does not prove impact has ended.

### Avoid Optimizing One Metric by Breaking Another

For instance, enabling a circuit breaker drops p95 on completed requests from 2 seconds to 100 ms, while 30% of users are rejected. You must not declare “performance restored.” State clearly that **latency improved for served requests, while availability/goodput remain degraded**, and maintain a plan to restore the rejected cohort.

## 13. End-to-End Scenario: Slow Checkout, Fewer Completed Orders, Rising Errors

Suppose the checkout service calls payment-gateway and pushes order confirmation tasks to order-worker. Normally ingress is ~100 req/s, goodput is ~99.8 corresponding transactions/s, and successful request p95 is ~250 ms. A retry policy adjustment during peak hours drives attempt load sharply higher. This is a **hypothetical scenario**, not data from a real system.

### 13.1. Operational Timeline

| Timestamp (UTC+07:00) | Observation or Decision | Appropriate Conclusion at That Moment |
|---|---|---|
| **09:00** | Enabled new retry policy on payment-gateway. | Change event, **not yet confirmed as cause**. |
| **09:02** | Checkout p95 rises sharply; logical checkout success begins falling. | Impact may have started; verify source and scope. |
| **09:04** | Ingress attempts rise to 160/s, completions ~90/s, goodput 81/s; timeouts and queue age rise. | Signs of overload/retries; do not assume the entire gap is queued. |
| **09:05** | Over the window, error rate on finished requests reaches 10%; p95 success 2,400 ms. | Latency rises, completion throughput drops, errors rise **concurrently**. |
| **09:07** | Customer success rate and latency alerts fire; on-call acknowledges. | DETECTED per organization convention. |
| **09:10** | IC declares SEV2 after verifying region A checkout impact; assigns roles. | Opens Incident Command, update cadence, and primary channel. |
| **09:14** | Traces show rising retry attempts and many spans waiting on payment-gateway. | Hypothesis: new retries amplify timeouts; requires further corroboration. |
| **09:18** | IC approves capping retries and reverting the new policy, with rollback path and in-flight checks. | MITIGATING; recovery not yet confirmed. |
| **09:22** | p95 drops to ~380 ms, error rate to 0.5%, completions 110/s, goodput 109.45/s; queue age still elevated but falling. | Mitigation effective; must continue monitoring queue and data. |
| **09:30** | E2E checkout passes across known segments, queue is under control; IC enters Monitoring. | Opens 20-minute window and data checks per service policy. |
| **09:40** | No recurrence; low-traffic cohort checks and reconciliation continue passing. | MONITORING; not yet declared Resolved. |
| **09:50** | 20 continuous minutes met; goodput/errors/latency within thresholds, backlog cleared, transactions reconciled cleanly. | IC confirms RECOVERED/RESOLVED. |
| **09:55** | Communications Lead sends recovery notice to customers. | Notification timestamp differs from recovery timestamp. |
| **10:05** | Coordination closes; assigns retry testing and runbook/postmortem updates. | CLOSED; follow-ups remain tracked. |

### 13.2. Why Do the Three Charts Move Differently?

At 09:04, offered attempts rose partly from **retries**, not necessarily a 60% jump in buyers. As the dependency slowed, wait time and in-flight requests increased, pushing p95 up. Some requests timed out, raising error rate; fewer finished requests lowered completion throughput; and many attempts failed to yield orders, sharply reducing goodput.

Once the team capped retries and rolled back, total attempt rate dropped from its incident peak while **goodput rose**—a far healthier sign than merely seeing ingress RPS fall. Even so, the queue held backlog and transactions needed reconciliation, so by 09:22 the team **could not claim full recovery**.

### 13.3. Separating Timestamps and Denominators

In this scenario:

- **Assumed impact start:** 09:02; **detection:** 09:07 → detection delay **5 minutes**.
- **Incident declared:** 09:10 → detection to declare **3 minutes**.
- **Mitigation started:** 09:18; **improvement observed:** 09:22. Two distinct timestamps.
- **Monitoring started:** 09:30; **recovery confirmed:** 09:50 → **20 minutes of verification**.
- **Impact start to confirmed recovery:** 09:02–09:50 = **48 minutes**, per example convention. Do not use 10:05 as impact end just because the ticket closed then.

These numbers are **durations of a single incident**. MTTD or MTTR are **averages over a set of incidents** using consistent definitions, not proper names for single-incident figures.

## 14. Moving from Mitigating to Monitoring: Three Metrics Are Not Enough Without Business Proof

A team can transition to Monitoring once impact is controlled **enough to begin verification**, though Monitoring does not equal Resolved.

### Suggested Criteria to Enter Monitoring

- p95/p99 on critical flows has dropped into an acceptable range **with representative sample size**.
- Goodput and on-time transaction completion rate have substantially recovered; no prolonged under-completion relative to valid demand.
- Error rate, timeouts, and rejected requests have dropped, verified across **client, gateway, and app** where relevant.
- Backlog/oldest message age is no longer growing out of control; an owner and plan exist for remaining backlog.
- A **monitoring plan** exists: specific metrics, segments, duration, watcher, update checkpoint, and trigger to return to responding.

If overall success rate is high while one payment method still fails completely, keep that impacted scope in the decision. Never aggregate it into “all users are healthy.”

### Guards to Confirm Resolved

| Category | Evidence to Confirm | What to Avoid |
|---|---|---|
| **Latency** | p95/tail latency meets SLO on the exact affected flow, region, and request type. | Looking only at successful-request latency while ignoring timeouts. |
| **Throughput/goodput** | Successful logical operations meet valid demand, with no abnormal queue/in-flight stall. | Using higher ingress RPS as proof of health. |
| **Error rate** | Errors properly classified with accurate denominator, falling across the observation window. | Treating HTTP 200 as absolute business success. |
| **Business outcome** | Checkout E2E, orders, and payments reconcile accurately; no duplicate or missing records. | Green API while orders remain unconfirmed. |
| **Scope** | All previously affected tenants, regions, versions, and methods checked. | Using averages to mask a small yet critical segment. |
| **Stability** | Sufficient continuous window per runbook or representative business cycle. | Declaring recovery from a single green data point. |
| **Decision** | Required Technical Lead/business confirmations obtained; IC records timestamp and evidence. | Letting a bot auto-resolve merely because an alert stopped firing. |

If errors recur during the monitoring window, return to responding and **restart verification per policy**. Do not add healthy minutes before and after a recurrence into one required continuous window.

## 15. Performance Incident Communication: Describe User Impact, Not Just Charts

Customers do not necessarily need to know p95 or CPU; they need to understand **which actions are slow, failing, or incomplete**, the known scope, and when the next update will arrive.

### 15.1. Initial Notice

> **09:12 — Investigating.** Some users in region A are experiencing slow or failed checkouts. Engineering is verifying scope and checking dependent components. We have not yet confirmed the cause; next update at 09:25.

### 15.2. Mitigating Notice

> **09:22 — Mitigating.** We have applied a configuration adjustment and observed lower failure rates and improved response times. Some earlier transactions still require verification and processing; we continue monitoring and will update at 09:35.

### 15.3. Monitoring Notice

> **09:31 — Monitoring.** Checkout flows are operating more steadily in region A. The team is verifying transaction completion, queues, and reconciliation before confirming full recovery. Next update at 09:50.

### 15.4. Resolved Notice

> **09:55 — Resolved.** Region A checkout was verified recovered at 09:50 after our configuration adjustment and completion of end-to-end transaction, backlog, and related data checks. We are continuing root-cause analysis to prevent recurrence.

**Messaging must match confidence.** “Investigating” should not assert a cause, “mitigating” does not mean complete success, and “monitoring” must not sound like full resolution.

## 16. Postmortem: Learning from Latency, Throughput, and Error Rate Relationships

A post-incident report should not merely state “CPU 90%, p95 2,400 ms.” It must explain **why users were impacted, how the incident was detected, which safeguards worked or failed, and what to change to reduce future impact**.

### Blameless Questions

1. **User impact:** how many logical checkouts failed to complete or missed deadlines? Was any data left unreconciled?
2. **First signal:** did latency, goodput, or error rate shift first according to data? Was there a gap between event time, alert time, and human awareness?
3. **Mechanism:** how did retries, timeouts, queueing, capacity, pools, or dependencies interact? Was there a feedback loop?
4. **Monitoring tools:** did histograms drop timeouts, did dashboards confuse ingress RPS with goodput, were tenants and routes visible?
5. **Mitigations:** which metrics did rollback, retry caps, route shifts, or load shedding actually improve, and what side effects occurred?
6. **Decisions:** what did on-call know at the time; did runbooks clarify thresholds and authority to act?
7. **Recovery:** were backlog, end-to-end transactions, and sufficient stability verified; was any segment missed?
8. **Improvements:** where should SLI coverage, retry-storm tests, concurrency caps, rollback checks, or game-day drills be added?

If a retry policy change contributed to overload, analyze **rollout guardrails, retry limits, canaries, and telemetry design**. Never stop at “engineer misconfigured a setting”; change the system so valid operations have guardrails and anomalies surface easily.

### Illustrative Action Items

| Finding | Concrete Change | Illustrative Owner | Verification |
|---|---|---|---|
| Dashboard treated retry-driven ingress RPS as demand growth. | Separate **logical operations**, attempt ingress, completions, and goodput on dashboards. | Observability owner | Retry storm drill shows goodput falling even as attempt RPS rises. |
| Client timeouts excluded from error SLI. | Add client/edge timeout signals and shared failure outcome definitions. | Checkout/SRE | Test requests timing out without HTTP responses still count as SLO failures. |
| Canaries missed retry amplification against dependency. | Enforce retry budgets, backoff/jitter, and dependency timeout tests pre-rollout. | Payment owner | Load and dependency-fault tests produce no retry storm. |
| Marked Resolved while 5xx green yet queue remained unprocessed. | Add oldest message age, E2E, and reconciliation to recovery checklist. | Service/data owner | Game day with green API yet unhealthy queue blocks Resolved. |
| Dashboard averaged per-pod p95 values. | Use compatible histogram buckets to compute percentiles at target scope. | Monitoring owner | Aggregate p95 validated against sample distribution data. |
| Low-traffic region invisible on global dashboard. | Add synthetics for critical regions/tenants and require sample coverage. | Reliability owner | Low-sample region fault drill still detects and escalates. |

Actions require **real owners, deadlines, priorities, and acceptance criteria** in the work tracker. Completing a postmortem document does not mean action items are verified.

## 17. Short Runbook for Performance Incident Triage

~~~text
1. VERIFY: Are metrics still collecting? Are samples, windows, and labels trustworthy?
2. IMPACT: Which user flows are slow / failing to complete / corrupting data?
3. MEASURE IN SAME WINDOW:
   - client + app p95/p99, timeouts, and in-flight
   - offered / accepted / completed / successful throughput
   - error ratio with clear numerator, denominator, status/outcomes
   - queue lag, retries, dead-letter, and reconciliation
4. ISOLATE: Route, tenant, region, version, dependency, recent changes.
5. CLASSIFY: Apply severity criteria and declare if warranted.
6. COORDINATE: IC, Technical Lead, Comms, Scribe, next update.
7. MITIGATE: Hypothesis, action owner, approver, rollback, expectations.
8. VERIFY: Watch latency, goodput, error rate, and business metrics together.
9. MONITORING: Stability window, owner, segments, backlog, and data.
10. RESOLVED/CLOSED: Evidence-based decision, comms, handoff.
11. FOLLOW-UP: Blameless postmortem, action items, tests, and runbook.
~~~

### Checklist Before Confirming Recovery

- [ ] Latency measured at the **right point** with enough samples, not just successful-request p95.
- [ ] Offered/accepted/completed/goodput distinguished; **no uncontrolled work congestion remains**.
- [ ] Error rate uses consistent numerator/denominator, accounting for client timeouts, 429s, and business errors per policy.
- [ ] Checked queues, retries, dead-letters, duplicates, data corruption, and end-to-end processing time.
- [ ] Fully verified previously impacted regions, tenants, routes, versions, and user cohorts.
- [ ] Appropriate stability window, assigned watcher, and plan to return to RESPONDING on recurrence.
- [ ] IC and domain experts verified evidence; recovery timestamp kept distinct from notification/Closed timestamps.
- [ ] Remaining work has owners, priority, and risk assessment; follow-up tickets never mask ongoing impact.

## 18. Self-Check Exercises and Answers

### Exercise 1 — Latency Rises While Errors Stay Flat

Checkout p95 jumps from 200 ms to 2,000 ms, completion throughput holds near 100 req/s, and error rate stays 0.2%. Can we say there is no incident?

**Answer:** **No.** This can still be a performance incident impacting user experience and business deadlines even if requests eventually succeed. Check client latency, timeouts, p95/p99 distribution, sample counts, and dependencies/queues; classify severity by user impact, not solely by error rate.

### Exercise 2 — Calculating Error Rate with the Right Denominator

In a window, the app finished 500 requests including 25 5xx responses; 120 requests remain in-flight without results. What is the 5xx rate over **finished requests**? Can we conclude this is the final failure rate for all requests?

**Answer:** **25/500 = 5%** over finished requests. You **cannot** conclude this is the failure rate for all requests because 120 in-flight requests may succeed, time out, or cancel; you also need client/edge and business outcome data.

### Exercise 3 — Offered Load Rises, Goodput Drops

Normally offered load is 100 req/s and goodput is 99 req/s; during an incident offered load reaches 180 req/s while goodput falls to 60 req/s and retry attempts rise. Is the system stronger because RPS increased?

**Answer:** **No.** Offered load reflects incoming demand/attempts at the edge, which can rise from retries; goodput measures useful outcomes. Inspect completed throughput, errors, timeouts, queues, logical transaction IDs, and retries to identify the overload mechanism.

### Exercise 4 — Fail-Fast Looks Faster

After a circuit breaker opens, HTTP p95 across all completed responses drops from 1.5 s to 100 ms, yet 40% of responses are 503. Has the service recovered?

**Answer:** **No.** Error responses return very quickly. Check **success/goodput, client experience, and business outcomes**; the lower p95 here likely reflects fail-fast behavior.

### Exercise 5 — Calculating Goodput and Error Rate

In an average second, checkout completes 90 requests: 81 succeed with valid business outcomes, 9 fail; offered load is 160 req/s. Find goodput, completion throughput, and error rate on finished requests.

**Answer:** Goodput **81 req/s**, completion throughput **90 req/s**, completed error rate **9/90 = 10%**. Do not conclude the remaining 70 req/s are all sitting in the queue without knowing accepted/rejected/cancelled/retry counts.

### Exercise 6 — Insufficient Samples in Window

A service processes one job per hour; in the last 5 minutes there were no requests, the error rate dashboard shows 0%, and p95 has no value. Can we declare the service healthy?

**Answer:** **No.** A denominator of 0 means missing data, not proof of success. Use synthetic tests, batch schedule status, latest job outcome, queue age, or observe across a meaningful business cycle.

### Exercise 7 — Debating Root Cause

CPU rises alongside p95 after a deploy; an engineer claims high CPU is definitely the root cause. Is there sufficient evidence?

**Answer:** **Not yet.** This may be correlation. CPU growth could result from retries or GC; latency growth could stem from a dependency. Check traces, queue/in-flight, pool state, config changes, and before/after conditions, logging hypotheses with confidence levels.

### Exercise 8 — 5xx Recovered While Backlog Remains High

After a rollback, 5xx returns to baseline and successful p95 falls below threshold. However, the unconfirmed orders queue is still growing and many customers have not received payment results. Can we mark RESOLVED?

**Answer:** **No.** Ongoing business impact remains. Drain/resolve queues and data or bring impact under control thresholds, verify end-to-end, and move to Monitoring/Resolved only per defined guards.

### Exercise 9 — Calculating Durations and Distinct Milestones

An incident starts impacting users at 09:02, is detected at 09:07, declared at 09:10, confirmed recovered at 09:50, publicly updated at 09:55, and Closed at 10:05. Calculate detection delay and duration from impact start to recovery.

**Answer:** Detection delay **5 minutes**; impact start to recovery **48 minutes**. Public notice and Closed are separate process milestones and do not add to downtime once users have recovered.

### Exercise 10 — Request-Count Blind Spot in Alerting

An alert fires only when error rate exceeds 5%. One tenant has 3 transactions in 5 minutes and all 3 fail, while overall regional checkout has 20,000 healthy requests. What could be missed?

**Answer:** **100% failure for a low-traffic tenant** can be hidden in aggregates. Use segmentation, sample checks, business synthetics, and severity rules aligned to customer type or risk—not just global average error rates.

## 19. Summary

**Increased latency** means each request/transaction takes longer; **decreased throughput** means the system completes fewer units of work per unit time; **increased error rate** means a higher failure proportion over **a defined denominator**. The three symptoms often interact through queueing, saturation, timeouts, and retries, yet **no fixed rule dictates they always rise or fall together**.

To manage performance incidents reliably, observe **users + latency distribution + offered/completed/goodput + errors by outcome + queue/data**, separate hypotheses from evidence, coordinate via Incident Command when impact meets thresholds, and verify all recovery criteria rather than a single green chart. Close out incidents with accurate-scope communication, blameless postmortems, and verifiable changes to runbooks, alerts, tests, and game days.
