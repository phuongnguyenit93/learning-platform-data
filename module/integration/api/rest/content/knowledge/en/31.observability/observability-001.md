# Defining SLIs and SLOs by Availability, Latency, and Business Outcome

## 1. Observing a REST API from the User's Perspective

A Spring Boot application is still running, the health endpoint returns 200, and CPU is normal, yet buyers cannot create orders because the payment queue is stuck. Conversely, a few requests rejected with 400 due to invalid input do not mean the API is losing availability. To evaluate accurately, operations teams must distinguish between **measurements**, **quality objectives**, and **actionable alerts**.

Within the **INTEGRATION_API_REST** module, this lesson connects resource design, HTTP status codes, timeouts, pagination, idempotency, caching, OpenAPI, security, and Java/Spring testing with API reliability objectives.

- **SLI (Service Level Indicator):** a concrete measurement reflecting an aspect of user experience—for example, the ratio of valid requests served successfully, the ratio of responses within 300 ms, or the ratio of orders reaching completion within 5 minutes.
- **SLO (Service Level Objective):** a quantitative target for an SLI over a defined **time window**—for example, at least 99.9% of valid requests completing successfully over a rolling 28-day window.
- **SLA (Service Level Agreement):** an agreement with consumers that may include commitments, exclusions, and remedies. **An internal SLO is not automatically a legal SLA.**
- **Error budget:** the permissible share of unmet outcomes within the SLO window, helping balance release velocity and system stability.

> A good SLI must answer: **Who is using which operation? What counts as a valid service opportunity? What condition constitutes a good outcome? Where is it measured? Over what duration?**

After this lesson, learners can write SLI definitions with clear numerators, denominators, and measurement boundaries; design availability, latency, and business outcome SLOs; export and read metrics from Micrometer/Spring; write PromQL queries and recognize skew from caching or retries; configure alerts based on error-budget burn rate; and test the measurements themselves—not just HTTP status codes.

## 2. Turning Vague Promises into Calculable SLIs

The statement "the API is 99.9% stable" is not yet measurable: 99.9% of **process uptime**, 99.9% of **requests returning 2xx**, or 99.9% of **order creation intents producing the right outcome**? Each choice yields a different observation set.

For an event-ratio SLI:

\[
\mathrm{SLI} = \frac{\text{eligible events meeting the good criteria}}{\text{total eligible events}}
\]

The denominator must include the "bad" events the objective aims to detect, not only events that already succeeded. A common mistake is **counting requests returning 2xx in both the numerator and the denominator**, keeping the metric near 100% even when the server returns many 5xx responses.

### 2.1. Four Mandatory Decisions in a Definition

| Component | Design Question | Example for GET /api/orders/{id} |
|---|---|---|
| **Population** | Which requests/intents are eligible? | Authenticated GETs on the matching route with valid input; 5xx responses must be included |
| **Good event** | What condition counts as good service? | Returns an authorized representation, or a valid 304; does not return 5xx |
| **Measurement point** | Observed at proxy, app, client, or workflow store? | Edge proxy combined with HTTP app metrics; captures requests failing before the app |
| **Window / aggregation** | Computed per request or per time, over what span? | Per-request ratio over a rolling 28 days, split by critical endpoint |

**Do not rely mechanically on HTTP codes**: a 404 for a nonexistent resource can be correct behavior; a 200 with malformed JSON, another tenant's data, or a duplicate order is still a bad experience. Therefore, explicitly specify which 4xx responses are excluded from the availability SLI, which are eligible, and which business SLIs are needed to catch "green HTTP, red business outcome."

### 2.2. Choosing the Unit of Opportunity: Request, Time, or Order

- **Request-based:** each eligible HTTP request is one opportunity; suitable for availability and latency. A user sending 10 retries can generate 10 samples for a single business intent.
- **Time-based:** each time window—for example, one minute—is evaluated as good or bad; suitable for services needing continuous readiness, though it ignores request distribution between peak and off-peak hours.
- **Intent/order-based:** each deduplicated order-creation intent or accepted order is one opportunity; suitable for measuring final workflow outcomes.

Do not mix the three units in the same fraction. With request ratios, an aggressive retry loop can lower measured quality by inflating attempts; with order ratios, use a **deduplicated business key/intent ID**, not HTTP request IDs, as the denominator.

### 2.3. Separating SLIs by User Journey

| Journey | SLIs to Track | What It Does Not Replace |
|---|---|---|
| GET order detail | Availability and p99 / ratio under threshold | Correctness of data authorization |
| GET collection with cursor | Latency and contract-compliant pagination rate | Stability of ordering / cursor |
| POST create order | HTTP acceptance, latency, and business completion | 201/202 alone does not confirm workflow completion |
| POST create payment | Intent-based outcome and duplicate-charge prevention | HTTP retry success rate |
| Async report export | Completion time, job success rate | Latency of the job-submission POST |

**Do not let a single aggregate SLO hide critical operations.** A high-traffic health-check route or cache-hit GET can make overall averages look great while POST checkout suffers significant failures.

## 3. Availability SLI: Defining "Served" in HTTP Terms

An initial definition for **GET order detail**:

**Population:** HTTP GETs to route template **/api/orders/{id}** that are eligible for processing, measured at the client-facing API boundary, including service-fault 5xx and timeout requests. Exclude authentication/ACL failures or invalid input **if clearly documented in policy**; never exclude 5xx caused by DB or system overload.

**Good:** the request is served with a contract-compliant response. In a status-only measurement for the sample GET, **2xx and 304 after authorization checks** approximate good, while **5xx** is bad; other 3xx redirects are good only if permitted by the contract. A 404 when the resource genuinely does not exist is an **expected outcome** to classify properly or exclude per policy.

**Example SLO:** at least **99.9% good / eligible HTTP requests** over **28 rolling days**, measured per request. This is a design target for illustration, not an "industry standard" for every API.

~~~http
GET /api/orders/ord-17 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 10

{"type":"about:blank","title":"Service Unavailable","status":503}
~~~

The request above is a **bad event** if caused by the system's inability to serve. If replaced by 401 for an expired JWT, that is a caller authentication error and is typically **excluded from the resource-serving availability denominator**; however, measuring 401/403 separately helps detect broken auth configuration. **429** can be either legitimate plan throttling or a sign of global overload: decide explicitly which SLO counts 429 as bad rather than excluding it by default.

### 3.1. When 2xx Does Not Mean "Good"

- The server returns **200** with a truncated JSON body, invalid schema, or another owner's data: detect via contract checks and security tests, not just an HTTP success counter.
- The client times out before receiving headers: application metrics may not record a "completed request"; edge/client-side measurement or synthetic checks are needed.
- **202 Accepted** only confirms the work was accepted per contract; fulfillment has not occurred. HTTP availability can be good while the business outcome SLI is bad.
- Returning **304 Not Modified** for a conditional GET **after authorization checks** is a correct outcome; do not treat all 3xx codes as errors.
- **499 / client disconnects** at the proxy and broken streams must be classified by cause; do not silently drop them if slow system responses caused users to abandon the request.

### 3.2. Time-Based Availability vs. Request-Based Availability

Example request-based measurement: in 28 days there are **1,000,000 eligible requests**; a 99.9% target allows at most **1,000 bad requests**. That is a **request error budget**, not a fixed 40 minutes of downtime.

If **measured by time**, 28 days have 40,320 minutes and 0.1% equals **40.32 minutes** not meeting criteria. Convert a request-based SLO into "downtime minutes" only when uniform traffic is assumed and the measurement definition permits it; if errors strike during peak hours, 5 minutes can consume most of the request error budget.

**No requests does not mean the service achieved 100% SLO.** When the denominator is 0, the query should indicate **no data / insufficient data**, supplemented by synthetic monitoring if the product requires availability even during low traffic. Do not write expressions that force empty windows to 1.0.

## 4. Latency SLI: Ratio Below Threshold, Not Just Mean Time

Buyers feel slow requests or stalled checkouts even if the server eventually returns 200. A latency SLO should state **what percentage of requests finish below which threshold**, measured **from where to where**, and how failed requests are classified.

Examples:

| Operation | SLI | Illustrative SLO |
|---|---|---|
| GET /api/orders/{id} | Eligible requests with elapsed time ≤ **300 ms** | ≥ **99%** over 28 days |
| GET /api/orders?cursor=... | Eligible requests ≤ **700 ms** | ≥ **95%** over 28 days |
| POST /api/orders | Valid requests **accepted** ≤ **1 s** | ≥ **99%** over 28 days |
| Async order completion | Accepted intents reaching terminal outcome ≤ **5 minutes** | Tracked under **business SLO**, not HTTP acceptance latency |

These are **illustrative thresholds** only. Measure baselines, user needs, critical paths, downstream budgets, and traffic before choosing targets. Do not apply a single threshold across health GETs, heavy searches, and asynchronous payments.

### 4.1. Why p99 Cannot Be Derived from the Average

Suppose 99 requests take 50 ms and 1 request takes 10 seconds. The average is about 149.5 ms, seemingly well below a 300 ms threshold; yet 1% of requests suffer a 10-second delay. The product team must decide acceptable tail latency rather than displaying only the mean.

Two common approaches exist:

- **Threshold SLI:** fraction of requests with latency **≤ 300 ms**. Directly maps to **good / eligible** and a latency error budget.
- **Percentile (p95/p99):** latency value at the corresponding quantile. Useful on dashboards, but you cannot **average p99 values** across multiple pods to get system-wide p99.

Compute cluster-wide percentiles from appropriate **histogram buckets** / distributions; never average per-instance percentiles. Histograms have bucket resolution: without a bucket at **0.3 seconds**, you cannot accurately measure the ≤300 ms ratio from bucket metrics.

### 4.2. Latency Measurement Boundaries

A server timer typically measures from when the request enters the application until instrumentation marks processing complete. User experience can also include **DNS/TLS/network/gateway/queueing/download**. Combine signals:

1. **Edge latency** for real client journeys through the gateway/CDN.
2. **Application latency** for the Spring MVC/WebFlux service.
3. **Downstream spans** to diagnose DB/Redis/payment.
4. **Browser RUM or synthetic tests** if the user screen is the ultimate target.

Do not take latency from a **sampled** trace as an unbiased SLI sample if the sampling strategy drops normal requests or errors. Request SLIs should come from **counters/histograms with verified coverage**; tracing supports root-cause analysis.

**Timeouts must be accounted for too:** a gateway request returning 504 after 5 seconds can be bad availability **and** bad latency. If a latency calculation keeps only 2xx, excluding the slowest failing requests makes the latency SLI artificially rosy. Document the denominator clearly: in this example, include eligible 5xx requests in latency when duration is observed.

## 5. Business Outcome SLI: Green HTTP, Incomplete Orders

A `POST /api/orders` can return **202 Accepted** in 80 ms while the order stays stuck in `PENDING_PAYMENT` for hours. The HTTP acceptance SLI stays healthy; users never get an outcome.

Define a dedicated workflow SLI:

**Population:** **valid order-creation intents accepted by the API** that have aged past the observation window (e.g., more than 5 minutes since acceptance). Each idempotent logical intent is counted **once**.

**Good:** the intent reaches a **valid technical terminal state** (e.g., `CONFIRMED` or `REJECTED_WITH_BUSINESS_REASON`) within **5 minutes**. A rejection due to a legitimate business rule can be a *good terminal outcome for reliability* even though it is a *failed conversion* from a commercial perspective.

**Illustrative SLO:** at least **99.5% of eligible intents** reach a technical terminal outcome within 5 minutes, measured by acceptance cohort over a rolling 28 days.

### 5.1. Technical Completion vs. Commercial Success

| Scenario | HTTP SLI | Technical Completion SLI | Business Conversion |
|---|---|---|---|
| 201, order CONFIRMED quickly | Good | Good | Likely good |
| 202, job reaches CONFIRMED in 3 minutes | Good | Good | Likely good |
| 202, job stays PENDING past 5 minutes | Good at intake | **Bad** | Undetermined / failed per policy |
| 202, rejected for insufficient funds per valid rule | Good | Can be **good** if clearly terminated on time | Non-converting |
| 201 but creates two orders for one intent | HTTP may be 2xx | **Bad for correctness / idempotency** | Corrupted business data |
| 500 yet payment provider already charged | Bad HTTP | Unknown outcome, requires reconciliation | Risk of double charge |

Do not label "order approval rate" a **reliability SLO** when it reflects user behavior, credit, fraud, or supply. Measure conversion separately rather than blaming API availability for it.

### 5.2. Choosing the Source of Truth and Observation Cutoff

In multi-service workflows, "completed" events must come from a **durable order state/event log** or reconciled business table—not merely an HTTP controller log saying "message sent." Useful fields:

~~~text
intent_id              // unique per business intent
tenant_id              // partitioning and security
accepted_at            // timestamp when intent was durably accepted
terminal_at            // timestamp of technical terminal outcome
terminal_reason        // CONFIRMED, RULE_REJECTED, TECHNICAL_FAILURE...
workflow_version       // helps explain criteria changes
~~~

One way to compute an **aged cohort** in PostgreSQL (illustrative, before policy exclusions):

~~~sql
SELECT
  COUNT(*) AS eligible_intents,
  COUNT(*) FILTER (
    WHERE terminal_at IS NOT NULL
      AND terminal_at <= accepted_at + INTERVAL '5 minutes'
      AND terminal_reason IN ('CONFIRMED', 'RULE_REJECTED')
  ) AS good_intents
FROM order_intents
WHERE accepted_at >= :window_start
  AND accepted_at < :window_end
  AND accepted_at <= :measurement_now - INTERVAL '5 minutes';
~~~

SLI = **good_intents / eligible_intents** when denominator > 0. **Do not** treat intents accepted 10 seconds ago as "not done in 5 minutes" and mark them bad; conversely, do not filter the denominator to only already-completed orders. Filter by **tenant/permissions** when displaying data to individual customers; system-wide SLOs require authorized monitoring access.

When using Kafka or queues, events can arrive late or duplicated; **deduplicate by intent ID** and account for event-time vs. processing-time, late-arrival correction, clock skew, and backfill data. If telemetry is missing, never assume the metric is good by default.

### 5.3. How Idempotency and Retries Affect Business SLIs

HTTP attempts sharing an `Idempotency-Key` are not separate intents. A payment that "retried 5 times and succeeded" must count as **one intent** in the business SLI while potentially counting as multiple attempts in the request SLI. Without separating these two levels, an aggressive SDK retry policy skews ratios in ways that do not reflect how many customers were affected.

For jobs accepted with 202, **measure the SLO from committed `accepted_at`**, not from when the user clicked before the server received the request, if the data source cannot observe client clicks. If the product promises end-to-end latency from click, add a client-side journey clock and measure network/interaction latency too.

## 6. Error Budgets and Burn Severity

With a **99.9%** availability SLO, the bad-event budget is **0.1%** of eligible opportunities. Given 1,000,000 requests in 28 days, the budget is **1,000 bad requests**. Once 750 bad events occur, **75% of the budget is spent**; if 3 days remain in the window, the rate at which errors accumulate becomes the key signal.

With a **99% ≤300 ms** latency SLO, the budget is **1% slow/non-compliant eligible requests**. With **99.5% ≤5 minutes** business completion, the budget is **0.5% eligible intents missing the deadline**. These are **three separate budgets**; do not sum them into an arbitrary combined percentage.

### 6.1. Burn Rate

\[
\mathrm{burn\ rate} =
\frac{\text{bad-event fraction in observation window}}{1 - \mathrm{SLO\ target}}
\]

For example, a 99.9% SLO has an error-budget fraction of **0.001**. If **1.44%** of events in the past hour were bad, burn rate = **14.4×**. Over a rolling 28-day target, one hour at this pace consumes roughly **2.14%** of the budget assuming uniform traffic; for request-based SLIs, do not convert short-term burn rate into an absolute budget percentage while ignoring request volume in that window.

**Multi-window, multi-burn-rate alerts** reduce noise: for instance, a fast-burn page when both **1-hour and 5-minute** windows show high burn rate, and a slow-burn alert when **6-hour and 30-minute** windows are both elevated. Thresholds like **14.4×/6×** are familiar reference points in certain alert designs, **not mandatory standards**. Tune them to your **28-day SLO window**, request volume, false-positive tolerance, and on-call workflow.

### 6.2. Using the Budget to Drive Decisions

- **Plenty of budget left:** continue releasing, while still requiring tests, canarying, rollback plans, and SLI monitoring.
- **Budget burning fast:** prioritize investigation and blast-radius reduction (rollback, feature flags, controlled load shedding).
- **Budget nearly exhausted:** consider pausing high-risk changes and focusing on user-impacting reliability work rather than vanity metrics.

An SLO **is not a tool to punish individuals**; it is a transparent basis for balancing reliability, product demand, and cost. A good alert correlates with **user impact** and links to an actionable runbook rather than paging merely on high CPU.

## 7. Collecting HTTP SLIs with Spring Boot, Micrometer, and Prometheus

In Spring MVC, HTTP server observations can be recorded via **Spring Boot Actuator + Micrometer**. WebFlux also supports observability, though request/response streaming completion semantics must be verified against your version and runtime. Data from **HTTP timers** computes availability and latency; it **does not know on its own** whether an order completed at the business layer.

### 7.1. Illustrative Measurement Architecture

~~~mermaid
flowchart LR
    C[Browser / Java client] --> E[Gateway / edge]
    E --> S[Spring MVC or WebFlux]
    S --> D[DB / downstream]
    E --> M[Edge metrics]
    S --> A[Micrometer observations]
    A --> P[Prometheus / metrics backend]
    M --> P
    D --> W[Durable workflow states]
    W --> B[Business SLI aggregation]
    B --> P
    P --> G[Dashboard + SLO / burn-rate alerts]
    S --> T[OpenTelemetry spans + logs]
~~~

**Data boundaries:**

- The gateway observes requests failing **before reaching Spring** (TLS, queueing, upstream timeouts) that server metrics never see.
- Application timers observe **URI template/method/status/outcome**. Raw IDs in paths must not become labels; tag by **route template** to prevent cardinality explosion.
- The DB/event store is the **source of truth** for business outcomes; real-time counters help fast alerting, but must be reconciled and protected against duplicate/missing events.
- OpenTelemetry tracing correlates spans while logs capture details; **do not use sampled traces as an availability SLI denominator** without verified sampling correction.

### 7.2. Spring Boot Configuration (Illustrative; Verify by Version)

With **spring-boot-starter-actuator**, **micrometer-registry-prometheus**, and appropriate security/config, a configuration might look like:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    distribution:
      slo:
        http.server.requests: 300ms,1s
~~~

The **management.metrics.distribution.slo.http.server.requests** setting requests histogram/SLO buckets at 300 ms and 1 s for that timer when supported by your Micrometer/Spring Boot version. **Verify the actual emitted metrics**; without a 0.3-second bucket, you cannot run the PromQL latency example below and assume valid results. Some versions or registries also require separate distribution statistics tuning.

Never expose **/actuator/prometheus** publicly to the Internet. Place it on a separate management interface or protected observability network with authentication, TLS, and network policies. Restrict sensitive details on the health endpoint as well. Adding metric labels containing raw paths, JWTs, `userId`, `tenantId`, idempotency keys, or `orderId` causes **cardinality explosion** and data leaks.

### 7.3. Reading HTTP Metrics Conditionally

In a Prometheus registry, a Spring timer may appear as:

~~~text
http_server_requests_seconds_count{
  method="GET",
  uri="/api/orders/{id}",
  status="200",
  outcome="SUCCESS"
} 152394

http_server_requests_seconds_bucket{
  method="GET",
  uri="/api/orders/{id}",
  status="200",
  le="0.3"
} 150812
~~~

These are **illustrative names and labels matching a common Prometheus export format**; actual output varies with Micrometer version, conventions, histogram config, and gateway. Do not hardcode labels in runbooks before inspecting the application's real metrics. Timers capture HTTP observations only; **200 does not prove the JSON matches the business contract or that the caller was authorized**.

### 7.4. PromQL for Availability over a 28-Day Window

Example status-only SLI: **eligible = GET to the target route returning 2xx/304/5xx**, excluding 4xx per the example policy; **good = eligible excluding 5xx**. Other redirects are included only if in contract and reflected in the query. Query:

~~~promql
1 -
(
  sum(increase(http_server_requests_seconds_count{
    method="GET",uri="/api/orders/{id}",status=~"5.."
  }[28d]))
  /
  sum(increase(http_server_requests_seconds_count{
    method="GET",uri="/api/orders/{id}",status=~"2..|304|5.."
  }[28d]))
)
~~~

This example is **not yet a complete end-to-end availability SLI**: it cannot detect malformed JSON responses, buggy 404s, proxy timeouts, requests blocked before the app, or overload 429s. Incorporate **edge metrics**, synthetic/contract checks, and your real status population definition—especially whether 429 counts as bad. Do not sum request counts from edge and app into the **same denominator** if a single request is measured twice.

**Empty windows** make the denominator 0: handle no-data explicitly rather than substituting "100% good." If metrics disappear, a scrape target goes down, or a label is renamed, fire a **telemetry coverage / target absent** alert rather than assuming the service meets its SLO.

For **increase(...[28d])** to be meaningful, the metrics backend must retain data for the full window with appropriate recording rules and query performance. **`increase` handles counter resets across observed samples**, but it cannot reconstruct traffic lost during scrape outages.

### 7.5. PromQL for Ratio Under the 300 ms Latency Threshold

Assuming Prometheus exports bucket **le="0.3"**, using the same eligible set as above:

~~~promql
sum(increase(http_server_requests_seconds_bucket{
  method="GET",uri="/api/orders/{id}",
  status=~"2..|304|5..",le="0.3"
}[28d]))
/
sum(increase(http_server_requests_seconds_count{
  method="GET",uri="/api/orders/{id}",
  status=~"2..|304|5.."
}[28d]))
~~~

This yields **good latency / eligible requests**. If clients time out at the edge without server completion, an app-only query misses them; user-experience SLOs must add edge measurements or explicitly account for incomplete events.

To **inspect p99** of GET on a dashboard:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      method="GET",uri="/api/orders/{id}"
    }[5m])
  )
)
~~~

This query requires **classic histogram buckets**; native histograms use different syntax. A histogram-based p99 is an **estimate**, not equivalent to "99% of requests under 300 ms" when buckets or thresholds differ. Never compute p99 via **avg(p99_per_pod)**. Use the ratio under threshold for error-budget math and percentiles for investigating tail latency.

### 7.6. Java/Spring: Recording Business Outcomes with Controlled Cardinality

A simple Micrometer recorder can capture **confirmed state transitions**, rather than recording an event for every HTTP retry:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
final class OrderOutcomeMetrics {
    private final Counter completed;
    private final Counter failed;

    OrderOutcomeMetrics(MeterRegistry registry) {
        completed = Counter.builder("orders.workflow.outcomes")
            .description("Durable terminal order outcomes")
            .tag("result", "completed")
            .register(registry);
        failed = Counter.builder("orders.workflow.outcomes")
            .description("Durable terminal order outcomes")
            .tag("result", "technical_failure")
            .register(registry);
    }

    void recordUniqueTerminalTransition(boolean success) {
        if (success) completed.increment();
        else failed.increment();
    }
}
~~~

**This is an illustrative recorder** and does not enforce uniqueness by itself: call it only after a **durable transition has been committed**, deduplicating events by intent ID first if sourced from at-least-once messaging. In-memory/Prometheus counters reset on pod restarts and can lose samples during scrape gaps, so **do not treat them as the sole source of truth** for multi-day business SLOs. Source business SLO reporting from a state store or event warehouse with replay and reconciliation.

Never add **`orderId`, `accountId`, email, token, or `traceId`** as tags. Use bounded outcomes (**completed**, **technical_failure**, **rule_rejected**) or stable operation groups. When investigating a specific order, use **access-controlled traces/logs**, not a dedicated metric time series.

## 8. Traces, Logs, and Metrics Serve Different Roles

| Signal | Primary Question | Usage Caveats |
|---|---|---|
| **Metrics** | How bad is the SLI? What are the rate, trend, and error budget? | Scrape gaps, sampling bias, cardinality, and aggregation pitfalls |
| **Traces** | Which gateway/DB/downstream hops did this request take and where did it stall? | Sampling can omit requests; trace context is not a credential |
| **Structured logs** | What exact event, reason code, outcome, or exception occurred? | PII/secrets, log injection, and storage cost |
| **Synthetic checks / RUM** | Can external users still complete the journey? | Synthetics don't cover all traffic; RUM has browser bias |
| **Business state/event store** | Which orders were accepted, completed on time, or duplicated? | Late/duplicate events, access control, and state correctness |

**W3C Trace Context** uses headers like **`traceparent`** to link spans. When a client retries, individual attempts can have separate spans while **`Idempotency-Key`** remains tied to the logical intent. Never use a trace ID as an idempotency key, and never use sampled span counts as an order count.

A useful log might include **`operation=orders.create`**, **`status=503`**, **`error_code=PAYMENT_UPSTREAM_TIMEOUT`**, duration bucket, environment, service version, and trace ID when permitted by policy. Never log raw **`Authorization`, cookies, request bodies with PII**, or credentials in baggage/`tracestate`. Each service must enforce authentication and authorization independently of tracing; receiving `traceparent` from the Internet does not establish caller trust.

## 9. SLO Specification: From Measurements to Dashboards and Alerts

An SLO is actionable only when it has **an owner, measurement source, calculation rule, target, window, and response action**. Sample SLO specification table:

| Field | GET Availability | GET Latency | Workflow Completion |
|---|---|---|---|
| **Service/operation** | orders-api / GET detail | orders-api / GET detail | orders workflow / create intent |
| **Population** | Eligible GET 2xx/3xx/5xx per policy | Same eligible GETs | Unique accepted intents aged 5 minutes |
| **Good** | Contract-valid 2xx/304; 5xx is bad | Request finishes in ≤300 ms | Technical terminal outcome ≤5 minutes |
| **Target** | ≥99.9% | ≥99% | ≥99.5% |
| **Window** | 28 rolling days | 28 rolling days | 28-day rolling cohort, aged adequately |
| **Primary source** | Reconciled edge + app metrics | Histogram at chosen boundary | Durable order intent states |
| **Owner** | API platform + Orders team | Orders team | Orders/Payment owners |
| **Alert/runbook** | 5xx burn, edge vs. app diff | Slow-request burn, dependency latency | Stuck intents, reconciliation backlog |

Before implementation, align on **whether throttling 429s count**, **whether 404s masking nonexistent resources count as good/neutral**, **how client disconnects are scored**, whether health/synthetic requests enter the denominator, and whether older route versions share the objective. Otherwise, Team A can report 99.9% and Team B 99.5% for the exact same system while both are "right according to their own query."

### 9.1. Alerting on Burn Rate, Not Just CPU Thresholds

For a 99.9% availability SLO, the error-budget fraction = **0.001**. Illustrative rule:

~~~text
bad_fraction_1h = bad_requests_1h / eligible_requests_1h
bad_fraction_5m = bad_requests_5m / eligible_requests_5m

fast_burn =
    (bad_fraction_1h / 0.001 > 14.4)
    AND (bad_fraction_5m / 0.001 > 14.4)

slow_burn =
    (bad_fraction_6h / 0.001 > 6)
    AND (bad_fraction_30m / 0.001 > 6)
~~~

This is **alert pseudocode**, not a complete Prometheus rule; you still need labels, grouping, minimum request-volume thresholds, a no-data policy, and routing to on-call responders. **Do not page on a single 500 request in five minutes during tiny traffic** without considering statistical confidence; use synthetic checks when availability matters regardless of organic volume.

Alerts should link to **dashboards broken down by route, service version, deployment region, gateway/app split, 429/5xx rates, latency histograms, saturation, and dependencies**. Avoid slicing metrics by raw `userId`/`orderId`; for individual investigations, use logs/traces with proper access controls and retention.

### 9.2. When an SLO No Longer Reflects the Objective

Revisit definitions when migrating from **synchronous 201 to asynchronous 202**, adding caching/CDN layers, changing gateway timeouts, altering business terminal-state rules, upgrading Spring observation semantics, or switching 429 from excluded to bad. **Version your SLI/SLO definitions**, annotate changes on dashboards, and never splice two incompatible series together to claim quality improved.

Conversely, **never alter the denominator just to turn a dashboard green**. Any exclusion (bot traffic, health checks, client-invalid requests) needs a documented rationale, scope, effective date, and test coverage.

### 9.3. Connecting to OpenAPI and the HTTP Contract

**OpenAPI** documents requests/responses, security, status codes like **200, 202, 409, 429, 503**, `Retry-After` headers, and **Problem Details** schemas when the API exhibits those behaviors. Yet OpenAPI cannot guarantee **99.9% availability**, workflow deadlines, or business intent uniqueness. **The HTTP contract is what the server must uphold on every request; the SLO measures what share of requests/intents achieve the defined experience over time.** Moving from 201 to 202 requires updating OpenAPI, integration tests, and the **business completion SLI**.

## 10. Testing the Measurements, Not Just the Endpoints

### 10.1. Unit Testing Formulas and Micrometer Recorders

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SliMetricTest {
    static double goodRatio(long good, long eligible) {
        if (eligible <= 0 || good < 0 || good > eligible) {
            throw new IllegalArgumentException("Invalid SLI sample");
        }
        return (double) good / eligible;
    }

    @Test
    void calculatesRatioAndAvoidsNoTrafficAsSuccess() {
        assertEquals(0.999, goodRatio(999, 1000), 1e-9);
        assertThrows(IllegalArgumentException.class,
            () -> goodRatio(0, 0));
    }

    @Test
    void recordsOnlyApprovedOutcomeLabels() {
        try (var registry = new SimpleMeterRegistry()) {
            var recorder = new OrderOutcomeMetrics(registry);
            recorder.recordUniqueTerminalTransition(true);
            assertEquals(1.0,
                registry.get("orders.workflow.outcomes")
                    .tag("result", "completed")
                    .counter().count());
        }
    }
}
~~~

This test verifies the **basic formula** and in-memory counter increment; it **does not prove events are deduplicated or that the metrics exporter runs in production**. Add integration tests against a DB/event queue delivering the **same intent ID** multiple times to ensure metrics do not double-count, and re-test across process restarts and backfills.

### 10.2. MockMvc / WebTestClient: Testing HTTP and Metrics Together

Use **MockMvc** for Spring MVC and **WebTestClient** for WebFlux. Within an integration test with an authenticated fixture:

~~~java
// Fragment: MockMvc with configured SecurityFilterChain and controller.
mvc.perform(get("/api/orders/{id}", "ord-17")
        .with(jwt()
            .jwt(j -> j.claim("tenant_id", "tenant-A"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders.read"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value("ord-17"));

// After the HTTP call, inspect MeterRegistry or scrape the test endpoint
// and verify exact route template/method/status, with NO
// orderId/JWT/tenantId in labels.
~~~

In practice, wire the proper registry/observation config and **verify the emitted metric after the request**; a unit test mocking a service without passing through Servlet/WebFlux instrumentation does not prove HTTP SLIs. **`jwt()`** creates a mock principal in Spring Security Test and does not verify signatures, issuer, or audience; test `JwtDecoder` separately. When traffic flows through a gateway, also verify **each request is counted once at the chosen boundary**.

### 10.3. Mandatory Failure-Injection Scenarios

| Scenario | Expected Observation |
|---|---|
| Authorized GET returns 200 | Good availability; correct latency bucket |
| Invalid JWT / cross-tenant access | HTTP 401/403/404 per policy, no data leak; consistent SLI classification |
| DB outage returns 503 | Bad availability, latency counted if eligible; not "masked" as 404 |
| Gateway timeout before app receives request | Bad edge SLI; app metric may be absent, reconcile both |
| GET served from CDN cache hit | Edge serves client; app metric may not increment |
| 202 accepted then workflow stalls | Good HTTP acceptance, **bad business completion** after window |
| POST retried with same Idempotency-Key | Multiple HTTP attempts, **one logical intent** |
| Terminal event delivered twice | Business SLI does not double-count |
| Prometheus scrape down for 20 minutes | Telemetry coverage alert fires; do not assume 100% |
| SSE sends 200 then stream drops | Cannot retroactively turn 200 into 500; maintain separate stream completion/error SLI |
| Plan quota 429 vs. overload 429 | Separated classification and policy as defined |
| 0.3s latency SLO bucket removed | Contract test flags missing bucket so dashboard cannot silently miscompute |

Define the **allowed blast radius** for failure injection and avoid running uncontrolled outage tests in production. In Testcontainers or staging, use a fake `Clock` for workflow deadlines, fault simulation for payment/timeouts, and persistent test data for late/duplicate events instead of arbitrary sleeps.

## 11. Practice Exercises

**Exercise 1 — Numerator/denominator.** On a given day, order GET receives 9,970 2xx/3xx requests, 30 5xx requests, and 100 401 requests from expired tokens. Policy excludes 401 from eligible requests. **Answer:** eligible = 10,000, good = 9,970; availability SLI = **99.7%**. Against a 99.9% SLO, this window misses target.

**Exercise 2 — Error budget.** Over 28 days there are 2,000,000 eligible requests and a 99.9% SLO; 1,600 bad requests occurred. **Answer:** budget = **2,000** bad requests; **80%** spent, 400 remaining. Do not conclude "8 minutes of downtime left" for a request-based SLI.

**Exercise 3 — p99 and average.** 99 requests take 50 ms and 1 request takes 10 seconds. Is the average sufficient to conclude 99% are under 300 ms? **Answer:** No; count requests with latency ≤300 ms: 99/100 = 99%. p99 and average have different interpretations and depend on percentile definitions/estimators.

**Exercise 4 — 202 Accepted.** The API returns 202 in 50 ms, yet 20% of jobs fail to reach a terminal state within 5 minutes. **Answer:** The HTTP acceptance SLI can pass, while the **business completion SLI** fails if the target exceeds 80%. You need a workflow intent cohort, not just an HTTP timer.

**Exercise 5 — PromQL.** An availability query counts `status=200` in both numerator and denominator and always returns 100%. **Answer:** The denominator is wrong; it must include eligible bad responses such as 5xx. Separate expected 4xx per policy and account for edge timeouts.

**Exercise 6 — Duplicate events.** A Kafka consumer receives the terminal event for the same intent three times and increments the `completed` counter by three. **Answer:** You need idempotent event processing/deduplication by intent ID or aggregation from durable state; counters do not enforce uniqueness automatically.

**Exercise 7 — Latency histogram.** Product requires 99% of GETs ≤300 ms, but Prometheus only has 0.1s and 1s buckets. **Answer:** You cannot accurately measure the ratio under 300 ms from those two buckets; configure a 0.3s bucket or appropriate metric design and verify the exporter output.

**Exercise 8 — Operational signals.** App metrics report 99.99% availability while the gateway reports many 504s during peak traffic. **Answer:** The app never saw requests that timed out at the edge. Define the SLO boundary from the client side and combine edge + app metrics carefully without double-counting.

## 12. Pre-Deployment SLO Checklist

- [ ] Are the service, operation, users, eligible population, and good/bad criteria explicitly specified?
- [ ] Are the measurement source, unit (**request/time/intent**), and rolling window defined?
- [ ] Does availability exclude intended 4xx/429s without hiding 5xx or edge timeouts?
- [ ] Does latency have matching thresholds/buckets and distinguish histogram ratios from percentiles?
- [ ] Are business outcomes based on **durable terminal states**, deduplication, and aged cohorts?
- [ ] Are error budgets tracked per SLO, with multi-window burn-rate alerts and a no-data policy?
- [ ] Are Micrometer/Actuator/Prometheus configured and **verified in real output** after deploy?
- [ ] Are metric labels free of raw paths, JWTs, PII, `userId`, `orderId`, and high-cardinality keys?
- [ ] Are traces/logs/counters cross-referenced without using sampled traces as the denominator?
- [ ] Do dashboards slice by route/version/region and link to an owner and runbook?
- [ ] Do MockMvc/WebTestClient, DB integration, fault-injection, and telemetry-coverage tests exist?
- [ ] When contracts change (202, caching, quotas, versioning), is the SLO reviewed and versioned?

**Conclusion:** An **SLI** is a measurement defined by **eligible events, good events, measurement source, and time window**; an **SLO** sets concrete targets for availability, latency, and business outcomes. A REST API is truly observable only when metrics reflect **what users actually receive**, not merely whether the process is alive or HTTP returned 200. Spring, Micrometer, and Prometheus provide the request-measurement foundation, while **business state, security, HTTP contracts, and fault testing** determine whether the resulting SLOs are trustworthy enough to act upon.
