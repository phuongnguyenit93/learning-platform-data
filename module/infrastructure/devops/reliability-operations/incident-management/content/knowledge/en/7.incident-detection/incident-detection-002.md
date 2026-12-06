# Combining Metrics, Logs, Traces, and Synthetic Monitoring to Detect Incidents

> **Chapter:** Incident Detection — **Module:** DEVOPS_INCIDENT_MANAGEMENT. This lesson focuses on how to combine observability data to detect service failures early, determine impact scope, and provide evidence for Incident Command, investigation, mitigation, and recovery verification.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **metrics**, **logs**, **distributed traces**, and **synthetic monitoring** by the questions each source answers, their strengths, and their limitations.
2. Design a minimal observability layer from the user journey down to underlying resources; correlate signals using service, environment, version, and trace ID.
3. Build an alerting strategy focused on user-visible symptoms and impact while also detecting lost monitoring data.
4. Execute a practical triage workflow: from alert to segmented metrics, relevant logs, slow/failing traces, and synthetic evidence.
5. Use observability signals to classify incident severity, coordinate roles, communicate, mitigate, verify recovery, and update runbooks and postmortems.

## 2. Why Are Multiple Observability Sources Needed?

An API may consistently return HTTP 200 while returning wrong results; CPU may look normal while a business queue stops processing; tracing may miss failing requests due to sampling; a synthetic probe may pass because it only calls `/health` while real users cannot check out. No single telemetry type answers all three questions completely:

- **Are users being affected, and to what extent?**
- **Which component or interaction is causing the symptom?**
- **Has the mitigation restored the actual user experience?**

| Source | Primary Question | Data Form | Strengths | Limitations |
| --- | --- | --- | --- | --- |
| **Metrics** | *How many? Since when? What is the trend?* | Time series of counts, ratios, latency distributions, utilization | Fast aggregation; ideal for dashboards, SLIs/SLOs, and alerting | Lacks per-request detail; high-cardinality labels increase cost and degrade performance |
| **Logs** | *Which events happened, and what did the system decide?* | Event records with timestamp, severity, context fields | Explains errors, state transitions, business decisions | High volume, inconsistent, can lag or drop; an `ERROR` line does not always equal a user-facing error |
| **Traces** | *How does an operation flow across components?* | Chains of spans sharing trace context, timestamps, and attributes | Pinpoints slow/failing dependencies, traces execution paths and per-step cost | Sampling drops traces; requires context propagation across async/network boundaries; a failing span does not prove impact scale |
| **Synthetic tests** | *From an external vantage point, does the critical journey actually work?* | Probe results, snapshots/content assertions, per-step latency | Detects failures even with low real traffic; outside-in testing | Covers only chosen scenarios and vantage points; test environment may differ from real users |

**Sensible coordination:** use metrics and SLIs to confirm scope and severity, logs and traces to investigate, and synthetics to prove functionality from the outside and cover low-traffic periods. For some systems, **real user monitoring (RUM)** or **domain events** are also needed because synthetics do not see every device and HTTP metrics do not reflect business success.

### 2.1. Three Different Perspectives

- **White-box:** measuring inside the service with metrics, logs, and traces; answers why the system behaves as it does.
- **Black-box:** synthetics simulating users or partners calling the system from outside; answers whether the service is reachable and the journey can be completed.
- **Business outcome:** business results such as confirmed orders or updated data; answers whether the action actually succeeded.

You can see low CPU, successful HTTP requests, and green `GET /health` synthetics while users are stuck at order confirmation. Therefore, the definition of success must be tied to the **user journey**, not just container status.

## 3. Architecture Combining Four Signals

```mermaid
flowchart TB
    U[Real Users] --> GW[Gateway / Frontend]
    S[Synthetics from Vantage Points] --> GW
    GW --> A[Application Services]
    A --> B[Database / Queue / Dependencies]

    GW --> T[Instrumentation]
    A --> T
    B --> T
    S --> P[Probe Results]

    T --> M[Metrics / SLIs]
    T --> L[Structured Logs]
    T --> R[Distributed Traces]
    P --> M
    M --> AL[Symptom / SLO Alerts]
    AL --> IC[On-Call / Incident Command]
    IC --> D[Dashboard: Confirm Impact]
    D --> L
    D --> R
    IC --> REC[Mitigate and Verify Recovery]
    P --> REC
    M --> REC
```

Telemetry streams can be collected via a collector (such as the OpenTelemetry Collector) and routed to the appropriate metric, log, and trace backends. **The collector does not guarantee correlation by itself:** applications must still emit shared attributes, use synchronized clocks, and propagate trace context across service boundaries.

A minimal convention should be agreed upon across all teams:

| Field | Meaning | Example | Guidance |
| --- | --- | --- | --- |
| `service.name` | Service emitting the signal | `checkout-api` | Stable per service name |
| `deployment.environment` | Environment | `production` | Do not mix staging with production |
| `service.version` | Release version | `2026.12.1` | Helps correlate errors after deploys |
| `region` or `availability_zone` | Impact zone | `ap-southeast-1` | Use meaningful regions only |
| `http.route` | Normalized route | `/orders/{id}` | Avoid URLs with specific IDs in metrics |
| `trace_id` / `span_id` | Correlation for a single operation | Valid random ID | Suitable for logs and traces; **do not use** as metric labels |

Names like `service.name`, `deployment.environment`, and `http.route` follow common OpenTelemetry semantic conventions; systems may use other names if standardized consistently. **PII, tokens, passwords, card details, and sensitive payloads must never be placed in shared observability attributes.**

## 4. Metrics: Detecting Scale, Rate, and Trends

### 4.1. Start from Symptoms, Then Move to Causes

For request-serving systems, the **RED** metrics are:

- **Rate:** volume of requests or business operations over time.
- **Errors:** count and ratio of operations failing success conditions.
- **Duration:** latency distribution, such as p50/p95/p99 or ratio exceeding a threshold.

For resources like CPU, connection pools, or queues, the **USE** method aids investigation:

- **Utilization:** how busy is the resource?
- **Saturation:** how much work is queued or exceeding capacity?
- **Errors:** errors originating from the resource itself.

RED reflects user experience better than CPU/RAM, but when tasks require accurate business outcomes, add metrics for **logical operation success** and data **freshness and completeness**.

For example, checkout may return HTTP 202 (accepted for processing), yet an order only succeeds once the callback is confirmed and no duplicate charge occurs. Transaction SLIs must measure the final outcome rather than treating HTTP 202 as proof of completion.

### 4.2. Which Metric Type Should You Use?

| Type | Examples | When to Use |
| --- | --- | --- |
| **Counter** | `http_requests_total`, `checkout_completed_total` | Monotonically increasing event totals; use `rate()` or `increase()` to measure rate |
| **Histogram** | `http_request_duration_seconds_bucket` | Latency distributions; supports ratios under thresholds or approximate percentiles |
| **Gauge** | `queue_oldest_message_age_seconds`, `inflight_requests` | Point-in-time values that can go up or down |
| **Business SLI** | `checkout_attempts_total{result="good|bad"}` | Proportion of a logical journey meeting requirements |

A metric name is meaningful only when accompanied by **definitions of numerator, denominator, unit, and recording point**. A payment counter needs deduplication rules and handling for retries, timeouts, and overdue pending states; otherwise one operation gets counted multiple times.

### 4.3. PromQL Examples

Assume the application emits a counter `checkout_attempts_total` where each valid checkout is recorded with exactly one final outcome and `result` is `good` or `bad`. This is an **illustrative** convention, not a built-in default metric.

```promql
# Failed checkout ratio over 5 minutes
sum(rate(checkout_attempts_total{result="bad"}[5m]))
/
sum(rate(checkout_attempts_total[5m]))
```

```promql
# Failure ratio by region to locate affected areas
sum by (region) (rate(checkout_attempts_total{result="bad"}[5m]))
/
sum by (region) (rate(checkout_attempts_total[5m]))
```

```promql
# Burn rate for an illustrative 99.9% SLO
(
  sum(rate(checkout_attempts_total{result="bad"}[1h]))
  /
  sum(rate(checkout_attempts_total[1h]))
) / 0.001
```

These divisions can produce undefined results when there are no requests. **Never interpret "no samples" as 100% success.** For production use, check minimum event counts, detect missing telemetry, balance short and long windows, and monitor per region. Burn rate should be evaluated alongside impact level and business context; do not automatically derive severity from a single number.

### 4.4. Be Careful with Labels and Aggregation

- Use labels with bounded values: `service`, normalized `route`, `region`, `result`, `version`.
- Avoid `request_id`, `trace_id`, `session_id`, emails, or URLs with dynamic parameters as metric labels.
- Inspect both the **system-wide** ratio and critical cohorts. A 99.5% average can mask one device group being completely broken.
- Monitor the metrics pipeline itself: stopped exporters, failing collectors, slow scrapes, or counters stuck due to lost instrumentation.
- During low traffic, combine metrics with synthetics and absolute error counts; 1 failure out of 2 transactions should not be interpreted the same way as thousands of errors in the same window.

## 5. Logs: Observing Specific Events and Decisions

Metrics show that checkout failure rates rose; logs explain **which step rejected it**, **which dependency timed out**, or **how transaction state transitioned**.

### 5.1. Structured Logs and Correlation Fields

Example JSON log entry (with sensitive data removed):

```json
{
  "timestamp": "2026-12-01T02:30:15.123Z",
  "severity": "ERROR",
  "service": "checkout-api",
  "environment": "production",
  "region": "region-a",
  "event": "payment_confirmation_timeout",
  "operation": "checkout_confirm",
  "dependency": "payment-callback-processor",
  "elapsed_ms": 120000,
  "trace_id": "9f8c1b4e89a74dfeb6aa7c682be510af",
  "span_id": "ec8cc7f8165ef55c",
  "error_type": "deadline_exceeded",
  "retryable": true
}
```

**Consistent fields and log levels** enable fast querying, incident filtering, and trace linking. Do not require every exception to be `ERROR`: if the application retries successfully, a brief timeout may not impact users; conversely, HTTP 200 with wrong data requires a business event or metric even without an exception.

### 5.2. Designing Logs for Incidents

- Record **significant state transitions** of operations, retry/rollback decisions, timeouts, open circuit breakers, growing backlogs, and reconciliation outcomes.
- Use timestamps with explicit timezones and consistent precision; measure durations with a monotonic clock where appropriate to avoid system clock jumps.
- Propagate request/trace context across gateways, services, and asynchronous consumers so logs across steps can be linked.
- Set retention, access controls, and redaction according to sensitivity. Never log passwords, bearer tokens, card details, PII payloads, or secrets.
- Do not use log volume as a success SLI. A spike in `ERROR` lines could stem from a deploy changing logging behavior; a drop in logs could mean a broken log exporter.

**Example investigation query (pseudocode):**

```text
service = "checkout-api"
AND environment = "production"
AND event = "payment_confirmation_timeout"
AND timestamp BETWEEN incident_start AND now
GROUP BY region, service_version
```

Exact search syntax depends on your log backend; the query above shows the **investigative intent** to compare time ranges, regions, versions, and causes.

## 6. Distributed Traces: Finding Slow or Failing Paths

A trace represents the **spans** of a single operation across multiple components. Each span typically includes an operation name, start/end timestamps, status, attributes, and parent-child relationships or links. In a distributed system:

```text
Trace: checkout
└── gateway POST /checkout                         2 450 ms
    └── checkout-api validate order                  18 ms
        ├── inventory-service reserve                32 ms
        ├── payment-service authorize               300 ms
        └── order-service persist                   2 010 ms
            └── database COMMIT                     1 990 ms
```

From this trace, most of the latency sits in the database commit step. However, to confirm this is an **incident**, correlate it with service-wide metrics and impact scope: one slow trace alone does not prove widespread system degradation.

### 6.1. Correlating Logs and Traces

When trace context propagates across services (commonly via W3C Trace Context: `traceparent`), applications can attach `trace_id` and `span_id` to logs. Starting from a dashboard showing an erroring request group, the on-call engineer:

1. Selects the affected time window and cohort.
2. Opens an exemplar from the metric to a trace if supported, or searches for representative traces by service/endpoint/latency/error.
3. Inspects which span is slow or failing, which dependency is involved, and what retries occurred.
4. Uses `trace_id` to query matching logs for the failure reason and sanitized technical context.
5. Compares against successful traces from the same timeframe to spot differences.

**Exemplars do not appear automatically** just because you run Prometheus and tracing: instrumentation/exporter support and backend configuration are required to link metrics to traces.

### 6.2. Pitfalls to Know

- **Sampling:** only a subset of traces is collected, so rare failures or critical paths may be missed. Consider tail/error-aware sampling where supported, while still keeping aggregated metrics to measure error rates.
- **Async/queues:** consumers may start separate traces; propagate context or use span links to connect them. Do not assume one trace always spans an entire multi-hour transaction.
- **Time:** clock skew between hosts can make timelines misleading; synchronize clocks and examine per-span durations.
- **Overhead and sensitive data:** avoid long or dynamic attributes, control sampling and retention, and avoid attaching customer payloads.
- **Cardinality:** traces can contain specific IDs for investigation, but never copy those IDs into metric time-series labels.

## 7. Synthetic Monitoring: Verifying from the Outside

**Synthetic monitoring** consists of active tasks running periodically from one or more vantage points to test specific journeys. There are several levels:

| Level | Examples | Signal Captured | Blind Spots |
| --- | --- | --- | --- |
| **Basic DNS/TCP/TLS/HTTP** | Resolve domain, connect on 443, check status and certificate | Whether infrastructure is reachable | Does not know if business logic is right |
| **API transaction** | Create test session, call search, check payload and latency | API and some dependencies work together | Ignores browser behavior |
| **Browser journey** | Open page, log in, search product, complete simulated purchase | Near-user experience, JS, and assets | Higher cost, prone to automation flakiness |
| **Business end-to-end** | Create test order in sandbox, confirm completion, clean up data | Validates core functional chain | May cause side effects; requires safe test accounts/data design |

### 7.1. Writing Checks Against the True Success Contract

For a product search journey, a probe must verify the **returned content**, not just HTTP 200:

```text
Scenario: search_product
Given: dedicated synthetic account, valid fixture data
When: login → search "fixture-known-product" → open details
Then:
  - login returns a valid session
  - search results contain the known fixture
  - detail page displays core fields accurately
  - entire journey finishes within 5 seconds
Record:
  - per-step success/failure
  - total duration, region, probe_version, timestamp
Cleanup: close session and remove test data if any
```

If tests use real money transactions or production write operations, specific safeguards are required: test accounts/tenants, reliable sandboxes/stubs or built-in reversal mechanisms, idempotency keys, rate limits, side-effect tracking, and cleanup procedures. Never let probes generate massive real payments just to test availability.

### 7.2. Synthetic Coverage and Reliability

- Run from **multiple regions/network locations** when users are distributed; compare where probes fail against real user cohorts.
- Monitor both probe **results** and **probe data freshness**. A test that stopped running does not equal success.
- Protect probe account secrets; rotate credentials, restrict permissions, and minimize logging.
- Manage fixtures, script versions, deadlines, sensible retries, and UI-change testing processes.
- Avoid paging constantly on a single transient probe network glitch: require consecutive failures or confirmation from a second vantage point unless the journey is exceptionally critical.
- Do not use synthetics as the sole source of truth for user experience. Probes running from data centers may look fine while a mobile app version for real users is broken.

### 7.3. Example Probe Metrics

For a probe system exporting `probe_success{job="checkout-journey",region="..."}` with values 1/0:

```promql
# Vantage points currently reporting failure
probe_success{job="checkout-journey"} == 0
```

```promql
# All probe series missing for more than 10 minutes (illustrative)
absent_over_time(probe_success{job="checkout-journey"}[10m])
```

"Missing probe data" alerts can only verify expected series: if one specific region goes missing while other regions still emit metrics, a global `absent_over_time` query may **not** fire. Configure an explicit list of expected vantage points and matching rules. A 10-minute threshold must fit the probe interval; if probes run every 15 minutes, a 10-minute threshold makes no sense.

## 8. Workflow for Correlating Signals During an Incident

```mermaid
flowchart TD
    A[Alert: SLI / Synthetic Failure] --> B{Is Measurement Data Still Trustworthy?}
    B -- No --> C[Check Exporter, Probe Scheduler, Collector, Ingestion]
    C --> D[Isolate Blind Spots and Use Independent Sources]
    B -- Yes --> E[Identify Service, Journey, Timestamp, Region, and Impact Level]
    D --> E
    E --> F[Metrics: Error Rate, Latency, Traffic, Affected Cohort]
    F --> G[Traces: Slow/Failing Steps and Dependencies]
    G --> H[Logs: Exceptions, State Changes, Deploys, Retries]
    H --> I[Hypotheses and Safe Mitigation]
    I --> J[Re-measure SLI + Synthetic + Business Outcomes]
    J --> K{Is Recovery Sustained?}
    K -- No --> F
    K -- Yes --> L[Close Incident per Process, Postmortem, and Update Runbook]
```

A minimal triage workflow for the on-call engineer:

1. **Verify alert source:** which indicator crossed what threshold, when, over what window, with what sample size and source dashboard? Are probes running, and are there collection errors?
2. **Estimate impact:** how many operations failed, which critical users/regions/tenants are affected, and which core functions are unusable? Distinguish an active outage from mere resource exhaustion risk.
3. **Narrow scope with metrics:** compare routes, regions, versions, traffic shifts, RED/SLIs, dependency latencies, and queue backlogs.
4. **Open representative traces:** pick traces from the failing/slow cohort at the right timestamp; inspect the span tree and divergence points between successful and failing cases.
5. **Find related logs:** filter by trace ID or timestamp + service + event; inspect timeouts, retries, exceptions, config, deploys, and dependency errors.
6. **Verify independently:** run end-to-end synthetics from affected regions; cross-check user reports and business outcome events.
7. **Propose/apply mitigation:** rollback, failover, load shedding, feature disablement, or safe backlog draining; evaluate the side effects of each action.
8. **Verify recovery:** SLIs and synthetics return to acceptable levels **for a representative duration**; backlogs, stuck transactions, and wrong data are checked separately.
9. **Record timeline:** impact start, detection time, coordination, communication, mitigation, verification, and closure; this data feeds the blameless postmortem.

**When Incident Command is activated**, the Incident Commander coordinates the response, assigns technical and communications leads, finalizes decisions, sets update cadences, and defines recovery criteria; investigators use metrics/logs/traces to test hypotheses rather than having everyone stare at the same dashboard without clear ownership.

## 9. Case Study: Green Infrastructure, Checkout Stuck After Consumer Change

### 9.1. Hypothetical Context

An e-commerce service has a gateway, `checkout-api`, a message queue, and a consumer processing payment callbacks. After a consumer deployment, callbacks still enter the queue but are rejected due to a schema error. The gateway keeps returning HTTP 202. CPU/RAM and health checks remain normal.

All figures below are **hypothetical for learning purposes**.

| Time | Metrics / Synthetics | Logs / Traces | Assessment and Action |
| --- | --- | --- | --- |
| **10:00** | Checkout completed within 2 min: 99.95%; probes green | Normal traces; queue age under 20s | Service normal |
| **10:05** | New consumer version deployed; API HTTP 5xx still 0.1% | Logs start showing `schema_validation_failed` | Early internal signal, impact unknown |
| **10:09** | Checkout completion SLI drops to 91%; callback age rises past 4 min | API trace succeeds, but async chain lacks confirmation step; consumer logs reject events | SLI alert triggers triage |
| **10:12** | E2E probes fail at order confirmation in two regions; API `/health` still green | Logs correlate with new version and message type | Isolate scope and activate incident coordination |
| **10:20** | After rollback, callbacks resume processing; backlog drops | Consumer traces/logs show successful processing again | Monitor stuck transactions and verify idempotency |
| **10:32** | SLIs and probes return to normal; backlogged transactions reconciled | No new schema errors, backlog drain logged complete | Verify recovery and publish final impact summary |

Core point: **business metrics** showed real users were failing; **synthetics** corroborated from the outside; **logs** revealed why callbacks were rejected; **traces** mapped the execution path and exposed missing async instrumentation that needs to be added.

### 9.2. From Evidence to Response Decisions

- **Detection:** the checkout SLI alert provided clear grounds to investigate even while HTTP 5xx and resource metrics were green.
- **Severity:** determined by transaction volume, affected cohort, payment criticality, duration, and risk of inconsistent state; never infer severity solely from CPU or a single `ERROR` log.
- **Mitigation:** roll back the consumer and replay backlogged callbacks following idempotency rules; avoid retries that create duplicate charges. If external dependencies remain unstable, use approved communication channels and workarounds from the runbook.
- **Communication:** report the affected function, start time, confirmed scope, active mitigations, and next update time; do not assert root cause before evidence confirms it.
- **Recovery:** probes pass, SLIs stabilize, backlogs return to normal, and transactions are reconciled. Explicitly verify cases where customers were charged without receiving confirmation.
- **Postmortem:** examine why HTTP 202 made the system look healthy, why traces broke across the queue, whether initial schema alerts were actionable enough, and add runbooks/drills for similar scenarios.

## 10. Designing Low-Noise Alerts and Dashboards

Do not page for every fluctuation in metrics, logs, or traces. The alerting system must help on-call engineers decide **what immediate action to take**, while providing early-warning channels for risks that have not yet caused user impact.

| Signal | Appropriate Use | Preventing Noise and Misses |
| --- | --- | --- |
| **SLI error rate / burn rate** | Page when a critical function rapidly burns error budget | Combine short/long windows, sample counts, affected cohorts, and impact |
| **Synthetic E2E failure** | Detect broken journeys when real traffic is low | Monitor probe scheduler, require repeated or multi-region failures, isolate fixture bugs |
| **Increased latency** | Alert when the ratio of operations exceeding user-tolerable latency rises | Inspect distribution, sample count, client-to-server path; never alert on one slow trace |
| **Log anomalies** | Investigative evidence, catching new/uninstrumented failures | Avoid waking on-call solely because `ERROR` line count rose without user impact |
| **Slow/failing traces** | Pinpoint dependencies and bottlenecks | Account for sampling; never use failing trace count as an SLI denominator |
| **Capacity / saturation** | Proactively prevent impending incidents | Evaluate time-to-exhaust, autoscale headroom, dependencies, and runbook |
| **Missing telemetry** | Alert that the system is no longer observable | Monitor exporters, collectors, scrapes, probe schedulers, and delayed ingestion |

**Operational dashboards ordered by question:**

1. **Experience:** SLIs, SLOs, success rates, latency, synthetics, RUM, or business events, with explicit time windows.
2. **Scope:** traffic and errors by region, route, version, and key client/tenant.
3. **Diagnosis:** dependency latency, backlog, saturation, deploy/change markers, and links to logs and traces.
4. **Data quality:** metric freshness, measurable log/trace drop rates, skipped probes, and collection lag.

Example of an alert with sufficient context:

```text
Alert: High Checkout Completion SLO Burn Rate
Service / environment: checkout / production
Affected journey: Checkout confirmation within <= 2 minutes
Observed: 91% SLI over 5 minutes; 420 failed operations
Scope: region-a, region-b; started around 10:09 UTC
Cross-check: synthetic E2E failed, API HTTP 5xx unchanged
Links: SLI dashboard | trace search | log search | runbook
Owner: checkout on-call
Next action: inspect callback consumer and backlog; evaluate opening incident
```

Illustrative figures in alerts must be populated by the system from real measurements; never extrapolate affected user counts from a single log entry or synthetic check.

## 11. Guided Practice Exercise

**Prompt:** A login service consists of a frontend, `identity-api`, a cache, and an identity provider. Over the past 20 minutes, users on a new mobile app version report an infinite login spinner. CPU is normal and 5xx errors have not increased. The on-call team needs to determine whether this is a real incident or noise, and know where to investigate.

### 11.1. Tasks

1. Define success for a **valid login journey** from the user's perspective, explaining why not every HTTP 401/403 should be treated as a service error.
2. Select two symptom metrics (e.g., authentication success rate for valid requests, journey completion time) and two diagnostic metrics (e.g., auth refresh retries, cache latency).
3. Propose structured log fields and spans needed to trace the journey across frontend → `identity-api` → cache/identity provider, including redirects.
4. Write a synthetic browser scenario with explicit assertions, running across key versions/vantage points where feasible.
5. Create a triage sequence from the SLI dashboard to logs/traces, identifying the affected cohort and establishing incident closure criteria.
6. Name two traps that make telemetry report false green and how to detect them: no real users in the measurement window, or the collector/probe itself stopped running.

### 11.2. Suggested Answers

- **SLI:** out of valid login attempts by authorized accounts, the ratio creating a usable session within the target time; if the system reliably distinguishes wrong passwords, do not count them as service errors. Retries within one login attempt should be grouped per **logical operation**.
- **Segmentation:** compare `app_version`, `platform`, `region`, OAuth/SSO flows, and device types. Do not put `user_id` into metric labels.
- **Logs/traces:** emit events for token refresh, redirect callbacks, and session validation; include spans to the identity provider and cache, with trace context preserved across redirects and API hops. Check whether the new mobile release sends mismatched cookies, nonces, or state parameters.
- **Synthetic:** log in with a test account, verify the session can actually access an authenticated page, then log out and clean up test data. Probes should assert the final authenticated step, not just HTTP 200 on the login screen.
- **Alerting:** detect SLI drops on the new version with adequate sample counts and corroborate with synthetic/RUM; if the bug affects only one version, system-wide aggregates may hide it.
- **Recovery:** roll back or fix the relevant config, verify the affected app version can log in again, confirm SLIs stabilize, and verify stuck sessions no longer fail abnormally.

### 11.3. Operational Readiness Checklist

- [ ] User journey, success/failure conditions, measurement points, and owners are defined.
- [ ] Metrics have units, normalized labels, sample counts, missing-data detection, and actionable thresholds.
- [ ] Logs are structured with timestamps, trace IDs, versions, and services, without exposing PII or secrets.
- [ ] Trace context propagates across service and async boundaries; workflows exist to locate slow/failing traces and matching logs.
- [ ] Synthetics verify real functionality across multiple vantage points where needed, with test-data controls and probe monitoring.
- [ ] Alerts include impact scope, dashboards, log/trace links, runbooks, on-call owners, and escalation paths.
- [ ] Runbooks document primary hypotheses, safe mitigations, recovery verification criteria, and communication leads.
- [ ] At least one drill has been conducted for **green infrastructure with a broken user journey** and one for **telemetry pipeline stopping emission**.

## 12. Key Takeaways

**Metrics** reveal magnitude and trends, **logs** explain specific events, **traces** expose execution paths and dependencies, and **synthetics** test the service from the outside. Link all four sources with consistent context, detect issues from user experience, investigate using evidence, and confirm recovery only once business outcomes and journey quality have returned to acceptable levels. These signals enable the Incident Commander to assign work, mitigate safely, communicate with calibrated confidence, and run a blameless postmortem.
