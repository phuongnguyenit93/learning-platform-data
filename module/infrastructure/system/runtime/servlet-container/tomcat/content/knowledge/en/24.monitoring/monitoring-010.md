# Alerting on Saturation and User Impact

When operating Apache Tomcat for Java web applications, a system can show high CPU while users still transact smoothly, or low CPU while most requests time out because the database is unresponsive. Therefore, a sound monitoring strategy cannot rely on naive rules like “alert whenever CPU exceeds 80%”. You must distinguish **resource saturation** from **actual user impact**, connecting both inside a unified observability and incident-response workflow.

In Tomcat, saturation can occur at the HTTP Connector/Executor, concurrent connection limits, pre-Connector queues, JDBC connection pool, heap/GC, database, or downstream services. User impact manifests as slow requests, rising errors, login failures, failed order creation, or disrupted core workflows. These two signal sets are related yet **not interchangeable**.

This lesson explains designing SLIs/SLOs, selecting Tomcat/JVM/application metrics, setting thresholds and evaluation windows, distinguishing paging from capacity notices, illustrative PromQL/Alertmanager rules, testing rules to cut false positives, and structuring evidence-driven investigation runbooks. Numeric thresholds in examples must be calibrated to actual traffic, capacity, SLOs, and on-call responsibilities; they are not universal defaults for every Tomcat cluster.

## 1. Two dimensions of an alert: users and resources

**User impact** answers: *Are users getting accurate responses fast enough?*

Examples:

- `POST /checkout` returns elevated `500` or `503` responses.
- Logins fail due to application or dependency errors.
- p95/p99 latency on lookup endpoints breaches targets.
- Checkout returns HTTP success yet fails to complete the business transaction.
- Browsers cannot establish WebSockets, or SSE events arrive far too late.
- Certain regions, ISPs, or tenants cannot reach the public endpoint.

**Saturation** answers: *Which resource is nearing or exceeding its capacity limit?*

Examples:

- Worker threads are genuinely busy near the Executor/Connector limit.
- Open connections near `maxConnections`, causing new requests to queue or fail.
- JDBC pool runs out of available connections, leaving threads blocked in `getConnection()`.
- CPU stays high, heap runs out of room, and GC pauses climb.
- Database hits lock contention, connection exhaustion, or I/O overload.
- Proxy/load balancer develops backlogs, upstream resets, and retry storms.

### 1.1. Decision matrix

| User impact | Saturation | Meaning | Appropriate response |
|---|---|---|---|
| None observed | Low | Normal operation or insufficient signals | Monitor baselines and telemetry quality |
| None observed | High | Nearing limit; headroom may suffice or load is normal | Early capacity warning/review; do not auto-page |
| Yes | High | Resource bottleneck likely harming service | Page on SLO; use saturation to pinpoint bottleneck |
| Yes | Low | Software bug, downstream failure, DNS, TLS, auth, or bad metric | Page on impact; **never** ignore because CPU/threads look low |

**Operational principle:** wake on-call primarily for proven user symptoms or imminent SLO loss. Resource signals explain *why* the system may fail, or serve as early capacity warnings with clear preventive actions.

## 2. Request path and potential choke points

An HTTPS request typically traverses multiple resources before reaching the user:

~~~mermaid
flowchart LR
    U[Browser / mobile client] --> P[CDN / load balancer / proxy]
    P --> C[Tomcat Connector]
    C --> E[Executor / Servlet worker]
    E --> A[Application / WAR]
    A --> D[JNDI JDBC pool]
    D --> DB[(Database)]
    A --> X[HTTP downstream]
    P --> ML[Ingress HTTP SLI]
    C --> M1[Connection metrics]
    E --> M2[Thread busy metrics]
    D --> M3[Pool wait metrics]
    DB --> M4[Database latency]
~~~

When `POST /orders` takes 10 seconds, causes can include:

1. The proxy cannot reach the backend, so Tomcat **never sees the request**.
2. Tomcat accepts the connection yet workers are tied up elsewhere.
3. A worker enters the Servlet and blocks borrowing a JDBC connection.
4. A JDBC connection is acquired, yet SQL stalls on locks or an overloaded database.
5. The app waits on another HTTP service while the database stays healthy.
6. The app finishes successfully yet the response fails at the proxy or the client disconnects.

Monitoring `currentThreadsBusy` alone cannot distinguish all these cases. Capture **user-facing SLIs**, instrument each hop, and prove causality with traces and logs.

### 2.1. Measuring from both sides

- **From outside in (black-box):** HTTPS probes, synthetic logins/checkouts, real HTTP response rates, and edge latency. Catches DNS, TLS, LB, routing, and Tomcat failures.
- **From inside out (white-box):** JMX, JVM, app timers, JDBC pools, dependency latency. Pinpoints bottlenecks and predicts saturation.
- **From real users (RUM):** web/mobile timings, JS errors, regional/device UX where required and privacy-protected.

Never let Tomcat's liveness probe stand in for “users can purchase successfully”. Liveness answers whether the process runs, whereas business transactions can fail at any component.

## 3. Golden signals and SLIs for Tomcat applications

Four common signals evaluate service health: **traffic, errors, latency, saturation**.

| Golden signal | Question | Example metrics | Caveats |
|---|---|---|---|
| Traffic | How much work is the service receiving? | Requests/s, login attempts/s, orders/min | Unusually low traffic may be a routing outage, not “healthy” |
| Errors | How many requests miss expectations? | HTTP 5xx, timeouts, checkout failures | Not every 4xx is a server failure; not every 200 is a success |
| Latency | How long do users wait? | p50/p95/p99, fraction under threshold | Separate fast errors from slow successes; never rely solely on mean |
| Saturation | Which component is running out of capacity? | Busy/max threads, DB pool active/max, CPU, heap/GC | High utilization alone does not prove user impact |

### 3.1. Defining “good requests” properly

Suppose `orders` has a checkout SLO. A good request may be defined as **accepted by the app and completing successfully within 2 seconds**, meeting business constraints. Bad requests include:

- HTTP `5xx` from the server or dependencies.
- Deadlines/timeouts leaving users without valid results.
- HTTP `200` responses whose business payload reports a server-side failure.
- Saturation rejections (e.g., `503` or `429` per policy) **when those experiences belong to SLO bad events**.

**Classify 4xx intentionally.** `401` from bad passwords and `404` from invalid client URLs usually do not count as service availability failures. Conversely, `429` hitting legitimate users under overload, or mass `403`s from a post-release permission bug, may need to count as user impact. Keep SLI rules explicit and shared between engineering and product.

### 3.2. SLI scope

Cover critical, owned journeys:

- `POST /orders/checkout`: completion rate and latency.
- `POST /login`: valid auth completion, without confusing bad passwords with outages.
- `GET /catalog`: latency and 5xx on high-traffic browsing.
- WebSocket connect: `101` handshake success; post-handshake real-time UX needs separate metrics.
- SSE/long polling: event delivery latency and reconnects, not just HTTP status.

Use **route templates** like `/orders/{id}` rather than raw paths `/orders/8472901` to prevent high cardinality. Never put request IDs, user IDs, session IDs, or emails into metric labels.

## 4. SLI, SLO, and error budget

An **SLI (Service Level Indicator)** measures user experience, such as the good-request ratio. An **SLO (Service Level Objective)** sets the SLI target over a time window; the **error budget** is the allowed margin of unreliability under that SLO.

For a request-based availability SLO:

\[
\mathrm{SLI}_{\text{good}} = \frac{\text{good requests}}{\text{total eligible requests}}
\]

\[
\mathrm{ErrorRatio}=1-\mathrm{SLI}_{\text{good}}
\]

Example **99.9% good requests** SLO over 30 days:

- Permitted failure ratio under target: **0.1%**, or `0.001`.
- If expressed intuitively as time-based availability with constant traffic: `30 × 24 × 60 × 0.001 = 43.2 minutes`.
- **However, for a request-based SLO**, the budget is **0.1% of eligible requests**, not a fixed 43.2-minute downtime allowance, since traffic fluctuates over time.

### 4.1. What is burn rate?

**Error-budget burn rate** compares the observed error ratio to the SLO's allowed error ratio:

\[
\mathrm{BurnRate} =
\frac{\mathrm{ErrorRatio}_{\text{observed}}}{1-\mathrm{SLOTarget}}
\]

For a 99.9% SLO:

| Observed error ratio | Burn rate | Interpretation |
|---|---|---|
| 0.1% | 1 | Consuming budget right at the allowed average pace |
| 0.6% | 6 | Burning 6x faster than baseline budget |
| 1.44% | 14.4 | Burning 14.4x faster |
| 5% | 50 | Severe impact if traffic sample is representative |

A 5% error rate across **1 minute with 10 requests** differs completely from 5% across **1 hour with 100,000 requests**. Combine windows, sample counts, and impact rather than paging off tiny denominators.

### 4.2. Multiple-window, multiple-burn-rate alerting

A common pattern pairs two windows for each burn rate:

- **Long window:** suppresses pages from fleeting spikes.
- **Short window:** confirms the issue is actively ongoing so resolved spikes do not page late.

Illustrative example for a 99.9% SLO:

| Tier | Two windows | Burn rate | Alerting goal |
|---|---|---|---|
| Fast page | 1 hour and 5 minutes | Above 14.4 | Major ongoing impact needing rapid response |
| Slow page | 6 hours and 30 minutes | Above 6 | Moderate yet persistent impact |
| Ticket/review | 1–3 days and matching short window | Lower | Quality/capacity work; do not wake on-call |

Thresholds and windows must fit your service's actual SLO, traffic volume, and on-call policy; values above are **reference examples**. For low-traffic systems, consider absolute bad-event counts, synthetic probes, or time-window SLIs instead of paging on a single failing request.

## 5. Key saturation metrics in Tomcat

Tomcat exposes telemetry via JMX; exact MBean names and exported Prometheus series **depend on version, Connector, Executor, and JMX exporter mapping**. Verify against live instance metrics/JMX rather than copying example series names blindly.

### 5.1. Connector and Executor

| Signal | Meaning | When concerning | Do not infer |
|---|---|---|---|
| `currentThreadsBusy` | Active workers executing in that ThreadPool/Executor | Approaches effective capacity alongside waits/errors/latency | Every open connection holds a worker |
| `currentThreadCount` | Existing workers in pool | Hits ceiling with sustained busy threads | Always equals `maxThreads` in every config |
| `maxThreads` / Executor max | Configured thread capacity | Sustained high busy ratio | Safely divisible for every Connector without checking shared Executors |
| Connections/open sockets | Open connections on listener if exported | Approaches cap alongside accept delays/rejections | Equals active in-flight requests |
| `maxConnections` | Configured Connector connection limit | Evaluated with occupancy and accept behavior | `acceptCount` shows current queued requests |
| `requestCount`/`errorCount` | Request/error counters in `GlobalRequestProcessor` per Connector | Rising error rate; watch resets and semantics | Equals application SLO “bad requests” |
| `processingTime`/latency | Connector/exporter processing duration | Rises alongside real load | Equals browser end-to-end latency |

**Specifically:** when multiple Connectors share one Executor, read busy/max from that Executor. Connector metrics cannot simply be summed blindly to form a cluster busy ratio. With NIO, idle sockets do not hold worker threads yet still consume connections, FDs, and memory.

### 5.2. `acceptCount` is not a queue depth metric

`acceptCount` is a **configuration limit governing socket/Connector listen backlog**, shaped by the OS and implementation. It is not a gauge saying “50 requests are queued right now”. If suspecting backlog saturation:

- Measure connection attempts and `connect timeout`/reset errors.
- Inspect dropped connections and SYN/accept queues via OS/proxy metrics.
- Correlate `maxConnections`, busy workers, upstream connect times, and `502/503/504`.
- Confirm Connector configuration and listener behavior for your exact Tomcat/JDK/OS.

Never build an alert `queue_utilization = acceptCount/maxConnections`; neither config attribute measures live queue occupancy.

### 5.3. JVM: CPU, heap, and GC

| Metric | Signal | Proper interpretation |
|---|---|---|
| JVM process CPU | CPU-time consumed by process | Compare against **available CPU quota/cores**, factoring in throttling |
| Heap used/max | Heap occupancy | High usage is not OOM; inspect post-GC floor and allocation rate |
| GC pause p95/p99 / GC time | Application stall duration | Long pauses inflate tail latency |
| Post-full/major-GC old-gen | Memory reclaimability | Steady growth suggests leaks or pressure |
| Threads, blocked/waiting states | JVM thread behavior | Pair with controlled thread dumps to separate locks from I/O |
| Container memory / OOM kills | System ceiling | Low heap can still OOM via native/direct memory, metaspace, or threads |

**85% heap is not automatically urgent.** The JVM regularly fills heap before GC reclaims it. Conversely, low CPU alongside GC pauses/locks or DB timeouts can still break UX severely. Combine signals instead of trusting one static ceiling.

### 5.4. JDBC pool and dependencies

Tomcat JNDI `DataSource`s often use DBCP 2 or Tomcat JDBC Pool. Essential metrics:

- Active connections / pool ceiling (`maxTotal` in DBCP 2, `maxActive` in Tomcat JDBC Pool).
- Idle connections, threads waiting for a connection.
- `getConnection()` acquisition latency and timeout rate.
- Connection creation/validation failures.
- Database query/transaction latency, lock waits, and cluster-wide `max_connections` budget.
- Outbound HTTP latency, timeouts, circuit-breaker opens, and retries.

**Never increase pool size solely because active hits max.** If connections are held across slow HTTP calls, larger pools simply let more requests wait on dependencies, overloading the database and worsening the outage.

### 5.5. Sessions and WebSockets

`activeSessions` from Tomcat Manager is **not** in-flight requests. Most sessions sit idle; one session can issue concurrent requests. For WebSocket/SSE, monitor open connections, handshake failures, heartbeats, outbound queues, reconnects, and message latency separately; low `currentThreadsBusy` does not prove ample socket/memory headroom.

## 6. Computing meaningful saturation ratios and headroom

A basic utilization metric:

\[
\mathrm{BusyThreadRatio} =
\frac{\mathrm{currentThreadsBusy}}
{\mathrm{configuredEffectiveMaxThreads}}
\]

For instance, a Tomcat Executor capped at 200 threads with 170 busy:

\[
170/200 = 85\%
\]

This ratio shows capacity usage at sample time, yet **does not guarantee the remaining 15% can absorb a burst**. Meanwhile, a slowing database can make requests hold threads longer and drive usage to 100% rapidly.

For the JDBC pool:

\[
\mathrm{DBPoolUtilization} =
\frac{\mathrm{ActiveConnections}}
{\mathrm{ConfiguredMaxConnections}}
\]

For example, `28/32 = 87.5%`. Always inspect waiter counts and acquire p99 alongside it. A 90% active pool with fast `getConnection()` and a healthy DB can suit short-lived traffic, while a 60% pool suffering frequent acquire timeouts points to driver/network/validation bugs or wrong metrics.

### 6.1. High utilization ≠ high saturation

**Utilization** measures how busy a resource is; **saturation** implies queuing, blocking, or impending exhaustion. When investigating:

- High busy threads + rising HTTP queues/latency → far stronger saturation proof than busy ratio alone.
- High active DB pool + rising waiters + borrow timeouts → clear outage risk.
- High CPU + throttling + rising p99 → investigate capacity or workload.
- High CPU with flat latency/errors, zero queues, and autoscale headroom → review capacity rather than paging immediately.

### 6.2. Ground thresholds in baselines and load tests

A service handling brief traffic bursts might hit 90% busy threads for seconds with zero user impact. Another service hitting 70% for 10 minutes already suffers p99 spikes because remaining threads pile onto a tiny DB pool.

Use:

1. Charts from normal days, peak days, releases, and major traffic events.
2. Load tests measuring throughput, p95/p99, 5xx, queues, and throughput saturation points.
3. Capacity headroom assuming one failed node (`N-1`) where HA applies.
4. Realistic autoscaling latency/cooldowns, readiness, and startup durations.
5. Limits on databases, OS file descriptors, proxies, and downstream systems.

Saturation thresholds are **contextual clues**, not universal constants.

## 7. Prioritizing alerts by severity

Split alerts into two primary groups: **symptoms** and **causes/resource pressure**.

| Alert | Illustrative condition | Reference priority | Action |
|---|---|---|---|
| High SLO error-budget burn rate | Fast/slow burn with sufficient traffic | **Page** | Triage user impact, roll back/isolate/shed load |
| Persistent synthetic checkout/login failure | Multiple probes/regions/confirmation windows | **Page** when core flows break | Check full path edge→app→dependency |
| Sustained poor end-to-end latency SLI | High share of requests missing deadline | **Page** on major SLO breach | Inspect queues, threads, DB, GC, downstream |
| Single Tomcat instance busy ratio high | >85–90% for 10 minutes, zero user impact | Ticket/notification | Forecast capacity, check autoscale/traffic |
| JDBC pool waiters + borrow timeouts | Rising waiters/timeouts impacting users | Page on impact; diagnostic alert | Check leaks, SQL, pool size, and DB |
| Sustained JVM memory/GC pressure | Old-gen/GC pauses rising with latency | Warning/page based on impact | Heap, allocations, GC, OOM risk |
| Backend unscrapable | `up=0` or lost exporter | Warning or page based on replicas/availability | Separate process down from telemetry down |
| HTTP request rate drops near 0 abnormally | Confirmed by historical baseline/synthetic probes | Page if public service lost traffic | Check DNS/LB/ingress/collector |
| Isolated SSO/login error spike | Abnormal auth failure rate per flow | Page if users cannot sign in | Check Realm/IdP/cookies/TLS |

`>85–90%` is merely an example headroom warning. Base priority on **consequences and actionability**: if an alert triggers no nighttime action and threatens no user-facing SLO, it should not wake on-call.

### 7.1. Pages, tickets, and dashboards

- **Page:** active user impact or rapid SLO burn requiring immediate intervention.
- **Ticket:** capacity risk, negative trends, or improvements not needing overnight wakeups.
- **Dashboard:** diagnostic metrics valuable for investigation yet insufficient to alert directly.

Never page on every high metric simultaneously. During a DB outage, firing dozens of “Tomcat busy”, “DB pool empty”, and “error rate high” pages slows response. Use grouping/inhibition/suppression so one incident yields **one contextual alert group**.

### 7.2. `for` duration vs. evaluation windows

A `for: 5m` clause requires the condition to stay true for 5 minutes in the alerting engine; it **does not** mean PromQL measures a 5-minute rate window. Combine both intentionally:

- `rate(metric[5m])`: estimates rate across 5 minutes of samples.
- `for: 5m`: requires the comparison to remain true for at least 5 minutes.

Alerts combining both fire more than 5 minutes after initial onset; budget total latency including scrape interval, evaluation interval, ingestion lag, and response SLA.

## 8. Instrumentation: define the metric contract before writing PromQL

Metrics below are an **illustrative app/exporter schema**, not built-in metric names guaranteed in Tomcat:

| Illustrative metric | Type | Recommended labels | Meaning |
|---|---|---|---|
| `app_http_requests_total` | Counter | `service`, `route`, `method`, `status_class`, `outcome` | Total SLI-eligible requests |
| `app_http_request_duration_seconds_bucket` | Histogram | `service`, `route`, `method`, `le` | Server-side HTTP duration |
| `tomcat_worker_busy_threads` | Gauge | `instance`, `connector`/`executor` | Busy workers |
| `tomcat_worker_max_threads` | Gauge | `instance`, `connector`/`executor` | Effective thread limit |
| `tomcat_connections_open` | Gauge | `instance`, `connector` | Open sockets, if exported |
| `jdbc_pool_active_connections` | Gauge | `service`, `instance`, `pool` | Borrowed connections |
| `jdbc_pool_max_connections` | Gauge | `service`, `instance`, `pool` | Pool ceiling |
| `jdbc_pool_waiting_threads` | Gauge | `service`, `instance`, `pool` | Threads waiting for connection |
| `jdbc_pool_borrow_timeouts_total` | Counter | `service`, `instance`, `pool` | Connection borrow timeouts |
| `jvm_gc_pause_seconds_bucket` | Histogram | `service`, `instance`, `le` | GC pauses per instrumentation |
| `synthetic_journey_success` | Gauge | `journey`, `region` | End-to-end synthetic check outcome |

In production, align names with your chosen stack (Micrometer, OpenTelemetry Collector, JMX exporter, Prometheus instrumentation). **Verify actual metric names, types, units, labels, and series math** before deploying rules. For instance, an exporter using `tomcat_threads_busy` instead of `tomcat_worker_busy_threads` is normal—adapt rule names to real mappings.

### 8.1. Counters, gauges, and histograms

- **Counters** track cumulative events; use `rate()`/`increase()` because counters reset when Tomcat restarts.
- **Gauges** represent instantaneous levels like active connections or busy threads; never apply `rate()` to a gauge and call it utilization.
- **Histograms** compute threshold compliance (SLI) and bucket-based quantiles; classic histograms carry an `le` label.
- **Summary quantiles** cannot be aggregated across instances like histograms; choose what fits cluster-wide analysis.

Never place raw URLs, request IDs, client IPs, or session IDs into labels. Use bounded values like `route="/orders/{id}"` and `status_class="5xx"`.

### 8.2. Measuring at the proxy or the application?

Browser/edge SLOs capture proxy queues, network hops to Tomcat, and pre-Servlet errors. App SLIs measure business logic once requests enter the service. Both matter, yet **never mix numerators and denominators from mismatched sources**.

If `app_http_requests_total` only counts requests reaching the Servlet, it **misses** `502`s when Nginx cannot connect to the backend. For public availability, add edge metrics or synthetic checks, or document an explicitly app-scoped SLO.

## 9. Illustrative PromQL: HTTP errors and latency

Assuming `orders` emits the counters/histograms defined above, HTTP 5xx ratio:

~~~promql
sum(rate(app_http_requests_total{
  service="orders",status_class="5xx"
}[5m]))
/
clamp_min(
  sum(rate(app_http_requests_total{service="orders"}[5m])),
  0.001
)
~~~

`clamp_min()` guards mathematically against division by zero, yet **does not handle low traffic or missing series**. Alert rules should gate on minimum request counts, watch for telemetry gaps, and consider whether HTTP 200 business failures belong in another SLI.

Example requiring **at least 100 requests in 5 minutes** before firing a 5% 5xx ratio alert:

~~~promql
(
  sum(rate(app_http_requests_total{
    service="orders",status_class="5xx"
  }[5m]))
  /
  clamp_min(sum(rate(app_http_requests_total{
    service="orders"
  }[5m])), 0.001)
) > 0.05
and on()
sum(increase(app_http_requests_total{
  service="orders"
}[5m])) >= 100
~~~

This is a **reference rule**. At low traffic, the volume gate can mask a critical broken endpoint. Pair with synthetic probes or dedicated alerts on vital routes. If the error counter does not exist until the first error occurs, check instrumentation and vector matching so “no data” is never mistaken for 0% errors.

### 9.1. p95 latency from classic histograms

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(app_http_request_duration_seconds_bucket{
      service="orders",route="/orders/checkout"
    }[5m])
  )
)
~~~

This estimates p95 **from buckets** over the window, not exact request p95. Accuracy depends on bucket widths and sample counts. Native histograms use different queries and aggregation syntax; consult docs for your Prometheus/exporter version.

For a **latency SLI** like “at least 99% of checkout requests finish under 2 seconds”, compute the fraction exceeding the deadline directly from histogram buckets:

~~~promql
(
  sum(rate(app_http_request_duration_seconds_count{
    service="orders",route="/orders/checkout"
  }[5m]))
  -
  sum(rate(app_http_request_duration_seconds_bucket{
    service="orders",route="/orders/checkout",le="2"
  }[5m]))
)
/
clamp_min(
  sum(rate(app_http_request_duration_seconds_count{
    service="orders",route="/orders/checkout"
  }[5m])),
  0.001
)
~~~

This requires the histogram to actually expose a **`le="2"`** bucket in **seconds**, with matching labels across count and bucket series. Without a 2-second bucket, adjust instrumentation or the target rather than interpolating arbitrarily as a direct metric. Fast-failing errors must also be tracked alongside availability SLIs so instant 500s do not look like “great latency”.

### 9.2. Separating symptom alerts from cause alerts

Error/latency metrics are **symptoms**; busy threads, DB waiters, and GC are **cause evidence**. A rule paging only when error ratio is high **and** busy threads exceed 90% misses database, DNS, or TLS outages where threads stay idle. Therefore, standard design:

1. Page independently on SLO/user impact.
2. Include saturation metrics and dashboard links in alert annotations/runbooks.
3. Keep separate lower-severity saturation alerts, or page only when capacity exhaustion makes user impact imminent.

## 10. Illustrative PromQL: burn-rate alerting

Suppose recording rules already compute **bad-event ratios** across matching windows with a `service` label:

~~~text
slo:availability_bad_ratio:5m
slo:availability_bad_ratio:1h
slo:availability_bad_ratio:30m
slo:availability_bad_ratio:6h
~~~

These series **do not exist automatically** in Tomcat/Prometheus; operators must define them from consistent SLI numerators/denominators, handling low traffic and missing telemetry. At a 99.9% SLO, the baseline error budget is `0.001`.

~~~yaml
groups:
  - name: orders-slo-alerts
    rules:
      - alert: OrdersFastBudgetBurn
        expr: |
          (
            slo:availability_bad_ratio:1h{service="orders"} > 0.0144
            and on(service)
            slo:availability_bad_ratio:5m{service="orders"} > 0.0144
          )
        for: 2m
        labels:
          service: orders
          severity: page
        annotations:
          summary: "Orders is burning error budget rapidly"
          description: "SLO 99.9%, burn rate >14.4 over 1h and 5m."
          runbook_url: "https://runbooks.example.test/orders/slo"

      - alert: OrdersSlowBudgetBurn
        expr: |
          (
            slo:availability_bad_ratio:6h{service="orders"} > 0.006
            and on(service)
            slo:availability_bad_ratio:30m{service="orders"} > 0.006
          )
        for: 5m
        labels:
          service: orders
          severity: page
        annotations:
          summary: "Orders is suffering sustained error budget burn"
          description: "SLO 99.9%, burn rate >6 over 6h and 30m."
          runbook_url: "https://runbooks.example.test/orders/slo"
~~~

**Runbook URLs in this example are placeholders**, not real links. Thresholds translate burn rates into bad ratios: `14.4 × 0.001 = 0.0144`; `6 × 0.001 = 0.006`. These rules require accompanying recording rules, scrape configs, SLI validation, low-traffic handling, and Alertmanager routing before production use.

### 10.1. Why use two windows?

If `1h` still exceeds threshold yet `5m` has recovered, the outage is likely over; no need to page on a past spike lingering in the long window. If `5m` spikes briefly yet `1h` stays fine, wait for corroborating duration before paging. Dual windows curb noise, though they do not replace synthetic alerts for hard outages on low-traffic services.

### 10.2. Error-budget paging does not replace all alerts

A service receiving zero traffic due to DNS failure produces zero application `bad requests`. Security incidents, expiring TLS certificates, filling disks, or stuck queues also need dedicated alerts even before HTTP SLOs degrade. Every supplemental alert should map to a **clear threat model or expected user consequence** and concrete action.

## 11. Illustrative PromQL: Tomcat and DB pool saturation

Assuming exporters emit gauges matching the contract in Section 8:

~~~promql
tomcat_worker_busy_threads
/
clamp_min(tomcat_worker_max_threads, 1)
~~~

This ratio is scoped per `instance`/`connector`/`executor`. **Never use cluster-wide `sum(busy)/sum(max)` when trying to catch a single saturated node**, as cluster averaging masks one node stuck at 100% while peers sit idle.

A headroom warning sending tickets/notifications only:

~~~yaml
groups:
  - name: tomcat-capacity
    rules:
      - alert: TomcatWorkersNearLimit
        expr: |
          (
            tomcat_worker_busy_threads
            /
            clamp_min(tomcat_worker_max_threads, 1)
          ) > 0.90
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Tomcat worker busy >90% for 10 minutes"
          description: "Check p95, 5xx, DB waiters, and shared Executor before increasing maxThreads."
~~~

This rule **should not page directly solely at 90% busy**. Verify the exporter reflects the shared Executor when used; if metrics vanish because the exporter died, this rule will also stay silent.

For JDBC pools, active utilization ratio:

~~~promql
jdbc_pool_active_connections
/
clamp_min(jdbc_pool_max_connections, 1)
~~~

Pair with **waiting and failure** signals:

~~~promql
(
  jdbc_pool_waiting_threads > 0
)
and on(service, instance, pool)
(
  rate(jdbc_pool_borrow_timeouts_total[5m]) > 0
)
~~~

This applies only if metrics share `service, instance, pool` labels and the timeout counter is genuinely instrumented. A 100% active pool with zero waiters or borrow errors may not need paging, whereas borrow timeouts on a critical tenant still warrant immediate attention even at modest average pool utilization.

### 11.1. Saturation metrics are not automatic root causes

When busy worker threads spike, check:

- Thread dumps under proper authorization and data-privacy controls.
- Whether threads wait on DB, `synchronized` locks, remote HTTP, file I/O, or CPU.
- `getConnection()` latency and transaction hold time.
- p99 GC pauses, CPU throttling, and proxy upstream latency.
- Traffic-driven load vs. bugs/dependencies holding workers indefinitely.

**Raising `maxThreads` when the DB pool is exhausted just queues more requests on the DB**, increasing memory and scheduler pressure without raising throughput.

## 12. Detecting “no data” failures and missing traffic

The monitoring pipeline itself can break. A dashboard missing `tomcat_worker_busy_threads` does not mean 0 busy threads; the exporter may be dead, target labels may have drifted, JMX auth may fail, or the collector may fail to scrape.

### 12.1. Monitoring `up` and exporter availability

In Prometheus, `up` reports target scrape health:

~~~promql
up{job="tomcat-jmx-exporter"} == 0
~~~

If a target **vanishes from service discovery**, the series disappears completely, so `up == 0` alone will not catch every missing target. Compare active targets against expected replica inventories, target discovery health, heartbeats, or orchestrator checks.

When one of three Tomcat nodes loses its JMX exporter while still serving HTTP traffic, that is **telemetry degradation**, not necessarily a user outage. Severity depends on lost visibility and remaining coverage. If the entire fleet loses metrics, alert on monitoring pipeline failure even with zero HTTP errors reported.

### 12.2. Low traffic vs. dropped traffic

An overnight service receiving zero requests may be completely normal. A public service normally handling thousands of RPS suddenly dropping to 0 can indicate a DNS, LB, or CDN outage—during which Tomcat's `requestCount` stops moving and logs zero 5xxs.

How to verify:

- Measure incoming traffic at the **edge**, not solely at Tomcat.
- Compare against time-of-day/day-of-week baselines; avoid naive `rps < 1` thresholds across every service.
- Run external synthetic probes to confirm public reachability.
- Verify collector and metric scrapes before assuming traffic truly stopped.
- Account for regional traffic so single-region outages are not masked.

### 12.3. Counter resets and rollouts

When Tomcat or exporters restart, counters reset. `rate()` handles resets properly, yet rollouts changing instance labels replace old series with new ones. Inspect service-level aggregation and service discovery transitions across releases. Never mistake dropping `requestCount` on a draining instance for a service-wide outage.

## 13. Alertmanager: grouping, deduplication, and routing

Suppose a database hangs, driving up latency, `currentThreadsBusy`, JDBC pool waiters, and `5xx` across the entire Tomcat cluster. One incident can fire dozens of alerts. On-call needs **impact, scope, and evidence**, not 30 duplicate notifications.

Key configurations:

- **Grouping:** group by `service`, `environment`, `team`, and optionally `cluster`; avoid splitting identical symptoms into separate pages per instance.
- **Inhibition:** when a service-level alert already signals clear user impact, suppress redundant cause-level notifications or fold them into context.
- **Deduplication:** keep alert fingerprints stable; never put per-request values or timestamps into labels.
- **Escalation:** define on-call schedules, fallback teams, acknowledgment windows, and service owners.
- **Time-bounded silences:** use during approved maintenance with explicit end times, reasons, and owners.
- **Runbook links:** every page must link to its runbook, dashboard, and first-step guidance.

Avoid overly broad inhibition rules that mask **two independent failures** or suppress security/safety-critical alerts. An SLO page should link straight to saturation dashboards rather than requiring 20 separate saturation pages to prove an incident.

### 13.1. What useful alert annotations should say

A notification should include:

~~~text
Service: orders
Environment: production
Impact: Checkout bad-event ratio > SLO burn threshold
Window: 1h and 5m
Affected scope: public /orders/checkout
First look: ingress status/error ratio, per-node latency, Tomcat busy,
            JDBC pool waiters, DB locks, downstream timeouts
Runbook: <approved internal runbook>
Dashboard: <approved service dashboard>
Owner/on-call: orders-platform
~~~

Never stuff raw session IDs, user IPs, URLs with tokens, or request bodies into alerts. Including a **sample request correlation ID** is fine if permitted by policy, yet never put request IDs into labels that create millions of distinct alerts.

## 14. Runbook: investigating a user-impact alert in order

When paged for “high checkout SLO burn”, spend the first 5–10 minutes **confirming impact, scope, and safe mitigation**, not immediately tweaking `maxThreads`.

~~~mermaid
flowchart TD
    A[Receive SLO / synthetic user failure alert] --> B{Are telemetry and user impact real?}
    B -->|Uncertain| C[Check edge metrics, synthetic probes, no-data]
    B -->|Yes| D[Isolate endpoint, region, node, release]
    D --> E{Where does the bottleneck appear?}
    E -->|Connector/Executor| F[Busy, open connections, accepts, thread states]
    E -->|JDBC/DB| G[Pool waiters, SQL latency, DB locks]
    E -->|JVM/CPU| H[GC pauses, heap, CPU throttle, OOM]
    E -->|Proxy/downstream| I[Upstream errors, connect timeouts, dependency latency]
    F --> J[Controlled mitigation]
    G --> J
    H --> J
    I --> J
    J --> K[Verify user SLI error drop and latency recovery]
    C --> K
    K --> L[Postmortem, alert tuning, capacity plan]
~~~

### Step 1. Verify the symptom

- Inspect error rates and latency at the **proxy/ingress**, not just inside the app.
- Check synthetic transactions and user failures across key regions/tenants.
- Verify eligible request volume to rule out tiny-sample anomalies.
- Compare before/after recent releases, config changes, traffic surges, or DB failovers.
- If data is empty, inspect the monitoring pipeline and routing before assuming “errors cleared”.

### Step 2. Narrow the scope

Determine whether errors hit all endpoints or just `/checkout`; all Tomcat nodes or one node; one region or globally; DB-backed endpoints or static assets too.

A single failing node post-release points to WAR/JDK/config drift. If DB-backed APIs fail while static endpoints stay fast, check DB pools/dependencies before raising worker threads.

### Step 3. Locate the saturation source via multiple metrics

| Concurrent signs | Investigation direction | Actions to consider |
|---|---|---|
| Busy workers near max, DB waiters low, CPU high | CPU-bound code, GC, blocking locks | Profile/thread dumps, shed load, scale capacity if warranted |
| High busy workers, high JDBC waiters, rising SQL latency | DB pool bottleneck or long-held connections | Cut hold times, fix SQL/locks, check DB capacity |
| Low busy threads, high edge `502`s | Traffic not reaching backend, TLS/routing/health checks | Check LB, proxy logs, Connector listeners |
| Errors rise post-deploy, utilization normal | Code/auth/config/dependency regression | Canary rollback or quick fix; do not just add servers |
| GC pause p99 climbs, post-GC heap stays high | Memory pressure/leak or allocation burst | Heap/GC analysis, rate limiting, evaluated rolling restarts |
| DB timeouts on specific endpoints | SQL/locks, cluster-wide connection budget | Query plans, `pg_stat_activity`, pool metrics, tx scope |
| WebSocket connections drop, HTTP SLO normal | Idle timeouts, heartbeats, draining | WS-specific SLIs and proxy/LB timeouts |

### Step 4. Mitigate and verify

Depending on cause, roll back a faulty deploy, drain a bad node from the LB, disable a heavy feature flag, curb admission/retries, throttle competing batch jobs, or scale within known capacity. Never auto-restart every node or raise pool caps indefinitely—that drops sessions, triggers reconnect storms, and crushes the DB harder.

After any change, verify **user-facing SLIs**, not merely lower CPU. Dropping CPU because all traffic got blocked is not service recovery.

## 15. Scenario 1: High busy threads without user impact

A three-node Tomcat cluster runs Executors with ~200 workers per node. During a traffic surge:

~~~text
Tomcat worker busy ratio: 88–94% (sustained 8 minutes)
Checkout HTTP error ratio: 0.05%
Checkout latency p95: 450 ms (target < 2 s)
JDBC pool acquire p99: 12 ms
Proxy HTTP 5xx: still at baseline
~~~

In this example, this is a **capacity pressure warning**, not a user-facing incident. Paging “CPU/threads >90%” right now creates noise. Better steps:

1. Observe peak traffic, duration, trend, and autoscaling headroom.
2. Check whether SLOs would still hold if one node failed (`N-1`).
3. Check whether end-of-day bursts repeat regularly.
4. File a capacity ticket if headroom is tight rather than waking on-call without imminent unavoidable SLO loss.

If user-facing latency later climbs and burn rate crosses threshold, page on the **symptom** while busy ratio points straight to the bottleneck.

## 16. Scenario 2: User impact while CPU stays low

Suppose `orders` calls a payment provider and many calls time out:

~~~text
Tomcat process CPU: 22%
Tomcat worker busy: 160/200
DB pool active: 12/40
Payment HTTP timeout rate: spiking sharply
Checkout success ratio: 91%
Checkout p95 latency: 9 s
~~~

Low CPU does not prove Tomcat is healthy: workers are **waiting on I/O**. In this situation:

- Page on checkout success/burn rate and latency.
- Inspect outbound HTTP client timeouts, connection pools, circuit breakers, and retry policies.
- Use distributed traces to confirm time sits inside the payment call.
- Temporarily throttle dependency concurrency or switch to a safe fallback if permitted.
- Ensure retries cannot double-charge; use idempotency keys and sound transaction logic.

Raising `maxThreads` simply pushes more threads onto the failing payment provider, triggering retry storms. **Measure user impact directly, and use saturation metrics to avoid fixing the wrong layer.**

## 17. Scenario 3: DB pool saturation causing an SLO breach

Suppose four Tomcat instances each run a JNDI pool capped at 32 connections. A new release holds DB connections across external HTTP calls instead of releasing them right after SQL:

~~~text
Before release: getConnection p99 8 ms, active 10–15 / 32
After release:  getConnection p99 2.3 s, active 32 / 32
Pool waiters:   climbing rapidly; borrow timeouts appearing
Checkout 5xx:   climbing; checkout p95 exceeds 8 s
~~~

Inspect transaction hold times and thread stacks. If holding connections across network calls is the root cause, rolling back or fixing the lifecycle is far more effective than raising `maxTotal` to 80 per node (320 total), which risks blowing past the database's connection budget.

Response steps:

1. Identify endpoints with rising borrow latency/timeouts.
2. Check active, idle, and waiting counts per instance alongside DB server connections/locks.
3. Correlate release commits against incident onset time.
4. Isolate or perform a controlled rollback if the release caused it.
5. Verify acquire p99, SLO error ratio, and latency recover.
6. Add an alert combining **pool timeouts + user impact**, rather than paging on brief high active counts.

## 18. Testing alerts before production

A plausible-looking alert expression does not guarantee reliable paging. Test realistic scenarios in staging, replay data, or run rule unit tests:

### 18.1. Scenarios to test

| Scenario | Expected outcome |
|---|---|
| Normal traffic, healthy latency and errors | No page |
| Traffic burst, busy threads high for 30s yet SLO holds | No page purely from saturation |
| Errors rise for 5–10 minutes with sufficient samples | Fast-burn alert fires per design |
| Errors recover while 1h window stays elevated | Short window resolves alert promptly as designed |
| Very low traffic, one failing request | No false ratio page; synthetic coverage if critical |
| All edge traffic disappears | External probe/traffic anomaly catches it rather than mistaking 0 errors for health |
| JMX exporter disabled | Telemetry/missing-target alert fires instead of treating missing gauges as 0 |
| Tomcat restarts, counters reset | `rate()` and rules produce no fake spikes |
| One node broken, two healthy | Dashboard highlights broken node; service SLI governs impact |
| DB pool exhausted, latency/errors rise | Symptom pages with DB pool context attached |
| Proxy `502` before reaching Tomcat | Edge SLI/synthetics catch it despite zero app metrics |
| Alertmanager loses notification channel | End-to-end routing/escalation and fallback tests catch it |
| Planned maintenance | Valid, time-bounded silence without masking unrelated incidents |

### 18.2. Testing rules and delivery paths

For Prometheus, validate syntax/rules with tooling such as `promtool check rules` inside approved config pipelines. Valid syntax alone does not prove valid semantics: test against synthetic time series or historical replays to verify firing/resolved timing, low traffic, missing data, vector matching, and labels.

Also verify Alertmanager actually groups and delivers notifications to the right on-call channels; an alert sitting inside Prometheus UI that never reaches responders is an operational failure.

### 18.3. Safe load testing within bounds

To verify saturation alerts, run bounded, authorized load tests in staging/canary—never push production into OOM. Observe:

- Throughput, concurrent requests, p95/p99 latency, 5xx, and pool waiters.
- Worker/connection/DB/GC utilization and queues/backpressure.
- Scaling behavior and readiness checks as nodes are added.
- Impact when a node drains or drops connections.
- Time until alerts fire and resolve once load subsides.
- Retry storm risks and client recovery behavior.

Use load-test observations to calibrate thresholds and capacity plans, not as rigid permanent rules.

## 19. Designing dashboards for on-call responders

Organize dashboards into tiers matching decision order:

**Tier 1 — User experience**

- SLO good/bad ratio and burn rate (`5m`/`1h`, `30m`/`6h`).
- Edge HTTP statuses, success ratios for checkout/login flows.
- p50/p95/p99 and fraction of requests missing deadlines.
- Regional synthetic transactions, plus RUM if available.
- Traffic volume to prevent misreading ratios over tiny samples.

**Tier 2 — Incident scope**

- Traffic/errors/latency by route template, region, deployment, and backend.
- Canary vs. stable, actual traffic share hitting each node.
- Ingress failures before Tomcat vs. errors returned by the application itself.

**Tier 3 — Saturation and dependencies**

- Busy/max threads on the exact Executor, open connections, and listen accept behavior.
- JVM CPU/throttling, GC, post-GC heap, OOM/restarts.
- JDBC active/max, waiters, acquisition latency, borrow timeouts.
- Database SQL latency, locks, connection counts.
- Downstream HTTP timeouts, retries, circuit breakers.

**Tier 4 — Detailed evidence**

- Deep links to logs by correlation ID and traces by trace ID.
- Release/deployment events, config changes, autoscaling events.
- Runbook, on-call owner, incident tickets, and mitigation notes.

Never build dashboards full of red gauges lacking latency, errors, and traffic. A newly paged responder needs immediate answers to “where are users affected?”, “did a deploy just happen?”, and “which hop holds the bottleneck?”.

## 20. Implementation checklist

### SLIs, SLOs, and telemetry

- [ ] Identified critical user journeys and explicit good/bad event criteria.
- [ ] Agreed on SLO targets, evaluation windows, endpoint scope, and ownership.
- [ ] Separated edge-level and app-level SLIs without mixing numerators/denominators across sources.
- [ ] Classified 4xx, 5xx, timeouts, `429`, and HTTP 200 business failures in contract.
- [ ] Histograms/timers carry buckets matching deadlines; labels exclude raw paths and PII.
- [ ] Added synthetic/black-box coverage for failures occurring before requests reach Tomcat.

### Saturation metrics

- [ ] JMX/exporters verified against **exact Tomcat version, Connector/Executor**, and real series names.
- [ ] Busy/max threads measure the shared Executor when used, not just the default Connector.
- [ ] Never confused `acceptCount` with queue depth or `activeSessions` with in-flight requests.
- [ ] Collected JDBC active/idle/waiters/borrow latency, database, and downstream metrics.
- [ ] Tracked GC, CPU throttling, memory, open sockets, and restarts/OOMs.
- [ ] Calibrated saturation thresholds via baselines/load tests and `N-1` capacity where relevant.

### Alerting and triage

- [ ] Pages fire on SLO burn rate/synthetic user impact; capacity warnings have lower severity.
- [ ] Multi-window burn rates plus low-traffic/missing-data guards tested.
- [ ] Alerts carry service/team/environment, clear summaries, and runbook/dashboard links.
- [ ] Grouping, inhibition, and silences are bounded without hiding independent outages.
- [ ] Alerts exist for lost telemetry pipelines, down exporters, and abnormal traffic drops.
- [ ] Drilled at least one proxy failure, one JVM saturation case, and one DB pool case.

### Post-rollout operations

- [ ] Tested alert firing/resolution, routing, and escalation end-to-end.
- [ ] Dashboards separate canary/stable nodes, versions, and deployment markers.
- [ ] Rollback or load-shedding criteria defined when SLOs degrade post-release.
- [ ] Post-incident reviews tune alerts to cut noise without muting real symptoms.
- [ ] Metrics/logs/traces enforce retention, access controls, and data protection.

## Conclusion

In Apache Tomcat, **saturation alerts** warn that headroom is shrinking in worker threads, connections, JVM, JDBC pools, or dependencies; **user-impact alerts** reveal when the service fails success or latency expectations. Effective operations combine both without treating saturation alone as the definition of health.

Anchor urgent pages on SLIs/SLOs and burn rates tied directly to user experience, use JMX and app metrics to pinpoint bottlenecks, add synthetic checks to catch pre-Tomcat outages, and route alerts with clear runbooks and noise suppression. **Low CPU or low busy workers do not prove users are happy; high busy workers do not automatically mean users are suffering.** Only by measuring symptoms, causes, and recovery together can operators take the right action and confirm an incident is truly resolved.
