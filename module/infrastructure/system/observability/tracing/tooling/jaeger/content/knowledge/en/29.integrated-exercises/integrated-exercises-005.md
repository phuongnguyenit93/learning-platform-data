# Investigating Cascading Failures Using Correlated Traces, Logs, and Metrics

A request traversing multiple services can trigger a cascading failure: the database responds slowly, a dependent service starts timing out, the upstream caller retries, request queues grow, and eventually the API gateway returns errors to users. Each observability system reveals only part of the incident. Metrics show when it started and the scope of impact; logs record specific events; distributed traces reveal call relationships and processing durations across services.

This hands-on exercise combines Jaeger v2 with logging and metrics systems to investigate a cross-service incident. Jaeger stores and queries traces; logs and metrics are typically stored in separate backends such as Loki/Elasticsearch and Prometheus. We correlate them using Trace ID, Span ID, timestamps, service name, environment, and exemplars or dashboard links. Do not assume Jaeger stores logs or metrics simply because a trace displays corresponding attributes.

## 1. Exercise Objectives

After this exercise, learners can:

- Determine the scope and start time of an incident from metrics dashboards.
- Locate representative traces in Jaeger Query/UI by service, operation, time range, and error status.
- Read waterfalls, parent-child spans, durations, events, and statuses to pinpoint anomalous processing segments.
- Open logs sharing the same Trace ID/Span ID to identify specific exceptions, timeouts, or retries.
- Use PromQL or metrics dashboards to verify impact extent and resource saturation.
- Distinguish symptoms in upstream services from root causes in downstream dependencies.
- Document hypotheses, evidence, root causes, and remediation actions.

Investigations must be grounded in evidence across multiple signals. A slow span alone does not prove the database is the root cause; a timeout log does not show which hop the request waited on; high CPU utilization does not prove CPU is the bottleneck. Link evidence across the same time window and the same request/trace.

## 2. Cascading Failure Scenario

We use a simple e-commerce system consisting of a gateway, an order service, an inventory service, and a database:

~~~text
Client
  |
  v
API Gateway
  |
  v
Order Service
  |              \
  |               \--> Payment Service (healthy in this scenario)
  v
Inventory Service
  |
  v
Inventory Database
~~~

During peak hours, database queries from the Inventory Service become unusually slow. The connection pool gradually exhausts, requests wait a long time to acquire connections, and then time out. Order Service retries on certain transient errors; those retries amplify load on Inventory Service. The Gateway waits on Order Service past its deadline and begins returning HTTP 504. Users only see checkout failures, whereas the root cause began at the database connection pool or inventory queries.

Signals that may appear:

| Signal | Initial observation | Question to answer |
|---|---|---|
| Gateway metrics | 5xx/504 rate increases, p95 latency rises | Did the error start at the gateway or upstream? |
| Order metrics | Request duration and retry count increase | Which dependency is Order waiting on? |
| Inventory metrics | Request rate increases, timeouts and connection pool waits rise | Is load increasing from real traffic or retries? |
| Database metrics | Query latency, active connections, or pool waits rise | Is the backend saturated? |
| Logs | `context deadline exceeded`, connection acquire timeouts, retry warnings | Which error appeared first? |
| Traces | Inventory/database spans stretch out, multiple attempts or errors on child spans | Which hop dominates the critical path? |

This is a simulated scenario for learning the workflow. In real systems, the cause could be lock contention, storage I/O, network, DNS, connection pool misconfiguration, a new deployment, or another dependency.

## 3. Roles of Traces, Logs, and Metrics

| Signal | What information does it provide? | Typical question |
|---|---|---|
| Trace | Parent-child relationships, call order, per-span duration, request-level errors | Which service/hop slowed the request down? |
| Log | Detailed messages, exceptions, retry attempts, SQL error codes, request context | What event did the component encounter and why? |
| Metric | Trends over time, rates, percentiles, counts, and saturation | How many requests are affected, when did it start, and which resource is exhausted? |

Traces provide per-request granularity but do not necessarily represent all traffic due to sampling. Logs record detailed events but easily lack cross-service relationships without context. Metrics aggregate all traffic but cannot explain an individual request. Combining all three gives both the big picture and end-to-end tracing for representative requests.

## 4. Preparing Correlation Across the Three Signals

Before investigating, verify that applications propagate trace context and record IDs in logs. OpenTelemetry SDKs typically use W3C Trace Context (`traceparent`, `tracestate`) to pass Trace ID and Span ID over HTTP/gRPC or message propagation.

Recommended fields in structured logs:

| Field | Meaning |
|---|---|
| `service.name` or `service` | Name of the service emitting the log |
| `trace_id` | Trace ID currently being processed |
| `span_id` | Current span |
| `trace_flags` | Sampling/trace flags if recorded by the application |
| `request_id` | Business or gateway request ID if present |
| `timestamp` | Timestamp with explicit timezone or UTC |
| `severity` | Log level |
| `deployment.environment.name` | Runtime environment |

Exact field names depend on the logging framework and backend. Some systems use `traceId`, `spanId`, `trace_id`, or nested objects. Standardize the schema and configure the log backend to support searching by ID.

Abbreviated JSON log example:

~~~json
{
  "timestamp": "2026-12-09T08:14:22.481Z",
  "severity": "ERROR",
  "service": "inventory-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-7f31",
  "message": "Timed out acquiring database connection",
  "pool_active": 40,
  "pool_max": 40
}
~~~

This example illustrates structure only. Do not log access tokens, cookies, request bodies, personal data, or sensitive SQL literals merely for correlation convenience. Trace ID and Span ID should be logged from active context, not generated independently as unrelated IDs.

## 5. Preparing Correlatable Metrics

Services should expose RED metrics (Rate, Errors, Duration) and dependency saturation metrics:

- Request rate by service/route/status class.
- Error rate and timeout count.
- Duration histograms to compute p50/p95/p99.
- Retry attempts and retry exhaustion.
- Connection pool active/idle/waiters/timeouts.
- Database query latency, active connections, lock waits, or queues if available.
- CPU, memory, throttling, restarts, and network errors.

Example metric names may vary by instrumentation. The PromQL below assumes applications expose `http_server_request_duration_seconds` with labels `service_name`, `http_route`, and `http_response_status_code`:

~~~promql
# Request rate per service over 5 minutes
sum by (service_name) (
  rate(http_server_request_duration_seconds_count[5m])
)

# HTTP 5xx ratio by service
sum by (service_name) (
  rate(http_server_request_duration_seconds_count{http_response_status_code=~"5.."}[5m])
)
/
sum by (service_name) (
  rate(http_server_request_duration_seconds_count[5m])
)

# p95 latency by service and route
histogram_quantile(
  0.95,
  sum by (le, service_name, http_route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

These examples use common histogram metric names, not names guaranteed to exist in every Jaeger v2 deployment. Verify metric names and labels in Prometheus before using them. Do not place Trace ID, Span ID, user ID, or request ID into metric labels because cardinality can grow uncontrollably; use logs/traces to locate specific requests.

## 6. Time Synchronization and Choosing the Investigation Window

Traces, logs, and metrics require reliable timestamps. Synchronize node/container clocks with NTP or infrastructure time sync. Store timestamps in UTC or with an explicit timezone. If machines suffer clock skew, log ordering across services can mislead investigators and spans may appear to start before their parent.

When an incident occurs:

1. Record the first alert timestamp and when users reported errors.
2. Select a window before and after that time, such as 10 minutes before to 15 minutes after.
3. Identify the timezone of dashboards and the log backend.
4. Use the same time range to search traces and logs.
5. Widen the window if needed to establish a pre-incident baseline.

Do not inspect only the exact alert minute. Traces can arrive in storage late due to queueing or indexing; logs may be shipped with delay; metric scrapes also run on intervals. Account for ingestion/indexing delay as well as actual event timestamps.

## 7. Step One: Scoping Impact with Metrics

Start from the overview dashboard:

- Did the gateway request rate spike unusually?
- When did the error ratio begin rising?
- How did p95/p99 latency change across the gateway and downstream services?
- Is only the checkout route affected or all routes?
- Does Inventory Service show higher request rate than baseline?
- Did database pool waits or active connections hit their limit?
- Did a deployment, autoscaling event, or traffic shift occur at that time?

Illustrative timeline example:

| UTC Time | Gateway 5xx | Order p95 | Inventory p95 | DB pool active/max |
|---|---:|---:|---:|---:|
| 08:00 | 0.2% | 180 ms | 90 ms | 18/40 |
| 08:10 | 0.3% | 190 ms | 95 ms | 20/40 |
| 08:14 | 3.8% | 1.9 s | 1.5 s | 40/40 |
| 08:16 | 8.1% | 3.2 s | 2.8 s | 40/40 |
| 08:22 | 1.1% | 700 ms | 420 ms | 27/40 |

These figures are simulated data. They suggest DB pool and Inventory degraded before or simultaneously with Order/Gateway. That is not yet enough to conclude the database is the root cause; open traces and logs to determine ordering and wait types.

## 8. Step Two: Finding Representative Traces in Jaeger

Open Jaeger UI/Query and select the matching environment and time range. Search for traces using one of these approaches:

- Service `api-gateway` or `order-service` with the checkout operation.
- The time window where error ratio rose.
- Duration above baseline.
- Error status or tags indicating HTTP 5xx/timeouts if recorded by instrumentation.
- A Trace ID retrieved from gateway logs or a mapped request ID.

When searching by service and time range, start with a small limit and an appropriate duration filter. Pick a trace containing complete spans from gateway down to Inventory. Then inspect several more traces with the same symptom to verify whether the issue repeats or affects only a special request.

Finding no traces in search does not prove requests are uninstrumented. Traces may be dropped by sampling, exporter failures, pipeline drops, storage indexing delays, retention expiration, or wrong filters/timezones. If a Trace ID exists in logs but Jaeger cannot find it, investigate ingest/storage before concluding the app fails to generate traces.

## 9. Step Three: Reading the Waterfall and Finding the Critical Path

Open trace details and check:

1. Whether the root span starts at the gateway or another service.
2. Child spans representing HTTP/gRPC calls, database calls, or messaging.
3. Which span accounts for most of the root request's duration.
4. Whether there is a time gap before child spans begin.
5. Whether spans carry Error status, exception events, or timeout attributes.
6. Whether repeated retry attempts or multiple child spans share the same operation.
7. Whether parent-child relationships remain continuous across service boundaries.

Example waterfall of a slow request:

~~~text
api-gateway  -------------------------------------------  3.4 s
  order-service  ---------------------------------------  3.2 s
    inventory-client  ---------------------------------  2.9 s
      inventory-service  ------------------------------  2.8 s
        db.connection.acquire  -------------------------  1.7 s
        db.query.select_stock  -----------               0.9 s
    payment-client  ---                                   0.1 s
~~~

In this example, most time is spent on the inventory path. Span `db.connection.acquire` takes 1.7 seconds, while the actual query takes 0.9 seconds. This suggests waiting on the connection pool should be investigated first; looking only at total database query duration could miss the cause.

Do not mechanically sum all span durations. Spans can execute in parallel or be nested; summed child span durations can exceed the root span. Identify the critical path and wait times along the dependency chain determining response time.

## 10. Reading Span Attributes, Events, and Status

Inspect diagnostic attributes:

| Group | Example attributes | Question |
|---|---|---|
| HTTP | `http.request.method`, `http.route`, `http.response.status_code` | Which request failed? |
| RPC | `rpc.system`, `rpc.method`, `rpc.response.status_code` | Which service call failed? |
| Database | `db.system`, `db.operation.name`, `server.address` | Which database dependency was called? |
| Error | span status, exception event/type | Did the span fail or only run slowly? |
| Retry | retry attempt, peer/service, or custom bounded attribute | Were there multiple retry calls? |
| Runtime | pool wait, queue depth, timeout class if instrumented | Where was time spent? |

Semantic convention names vary by OpenTelemetry version and instrumentation type. Some fields are custom attributes. Check actual trace data instead of assuming every field is present on every span.

Span status `ERROR` means instrumentation marked a failure; a slow span does not necessarily carry Error status. Conversely, an exception might be logged without setting span status. Combine status, events, durations, and logs so nothing is missed.

## 11. Step Four: Opening Logs by Trace ID and Span ID

Once you have a Trace ID, open the log backend and search for that exact ID in the same time window. Conceptual query example in a log explorer:

~~~text
trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
AND service = "inventory-service"
~~~

If the log backend uses nested fields or different key names, adapt the query to the actual schema. You can filter further by `span_id` to focus on a specific operation. When multiple logs share a trace, sort by timestamp and inspect severity.

Example log sequence:

~~~text
08:14:22.410 order-service INFO    calling inventory
08:14:22.417 inventory-service INFO request accepted
08:14:24.118 inventory-service WARN connection pool wait exceeded threshold
08:14:25.219 inventory-service ERROR timed out acquiring database connection
08:14:25.230 order-service WARN retrying inventory call attempt=2
08:14:25.880 api-gateway ERROR upstream deadline exceeded
~~~

This is simulated data. It shows pool wait and timeout occurring before the retry and gateway error. If logs lack Trace ID, use request ID or timestamp/service/route to narrow the scope, though with lower confidence. Improve instrumentation so logs pull Trace ID/Span ID from the active context.

## 12. Step Five: Checking Service and Dependency Metrics

After the trace points to the Inventory path, return to dashboards for the same time range to verify trends:

- Did Inventory request rate rise due to real traffic or retries?
- Did Inventory error/timeout ratio climb before Order/Gateway?
- Did active connection pool connections hit max?
- Did pool waiters and acquire timeouts increase?
- Did database query p95 increase at the same time?
- Are DB CPU, disk I/O, lock waits, or connection counts abnormal?
- Were there deployments, pool size changes, query plan shifts, or traffic pattern changes?

Illustrative PromQL example for pool utilization assuming the app exposes `db_client_connections_usage` with label `state`:

~~~promql
sum by (service_name) (
  db_client_connections_usage{state="used"}
)
/
sum by (service_name) (
  db_client_connections_max
)
~~~

Metric names and labels here are examples; replace them with your actual connection pool metrics (HikariCP, database client, or custom instrumentation). If pending/idle metrics exist, display them separately to distinguish pool exhaustion from high but healthy utilization.

Metrics answer whether the selected trace represents a broader trend. If one trace shows a pool wait while overall pool metrics are normal, look at individual requests, hot tenant keys, long transactions, or an unevenly loaded replica.

## 13. Finding the Root Cause Instead of Stopping at Symptoms

In this scenario, gateway 504 is the outermost symptom. Order retries are a reaction to a slow dependency. Inventory timeout is an intermediate service symptom. Connection pool wait and database query latency are evidence closer to the root cause.

A hypothesis chain to verify:

1. Database query/locks or connection acquisition slowed down.
2. The connection pool held all connections for extended periods.
3. Inventory requests queued up and timed out.
4. Order Service retried, increasing request volume to Inventory.
5. The Gateway waited on upstream past its deadline and returned 504.

Each step needs its own evidence. Inspect DB logs/slow query/lock metrics; pool metrics; Inventory logs and trace spans; Order retry counts; and gateway upstream timings. If step 1 is not proven, do not record database as root cause based solely on correlation.

Alternative causes could include:

- Pool size too small for normal concurrency.
- Connections not returned due to a leak.
- Transactions holding connections too long.
- Lock contention or query plan regression.
- Packet loss or network latency between Inventory and the database.
- A failing or unbalanced Inventory replica.
- Aggressive retry policy lacking backoff/jitter or retrying non-retryable errors.
- Uncoordinated deadlines across gateway, order, and inventory.

## 14. Using Exemplars or Links from Metrics to Traces

If the metrics pipeline supports exemplars, histogram buckets can carry the Trace ID of a representative observation. Operators can jump directly from a latency spike on a dashboard to the associated trace without manual searching.

A typical linking flow:

~~~text
Prometheus histogram / exemplar
            |
            | Trace ID
            v
      Jaeger trace detail
            |
            | Trace ID / Span ID
            v
       Log explorer
~~~

Exemplars are not present on every metric/client and do not replace a sampling strategy. Prometheus, instrumentation, and Grafana datasource/linking must be configured properly. Without exemplars, dashboards can still construct Jaeger links from Trace IDs stored in exemplars or logs, but you should not create a metric label for Trace ID.

## 15. Distinguishing Cascading Failures from Multiple Independent Errors

Multiple services reporting errors in the same time window does not automatically mean they share a single cause. Use traces and timelines to verify dependency relationships:

| Observation | Hint |
|---|---|
| Errors appear in downstream service first, then upstream times out | Likely a cascading dependency failure |
| Multiple unrelated services fail at the exact same time | Likely shared infrastructure or independent incidents |
| Only one route and one dependency show higher latency | Focus on that route's critical path |
| Errors begin immediately after a single service's deployment | Inspect code/config changes before blaming infrastructure |
| One trace has errors while aggregate metrics look normal | Likely an isolated request, tenant, or edge-case input |
| Error metrics rise but traces contain no error spans | Check sampling, instrumentation status, and propagation |

Cross-check deployment events, autoscaling, feature flags, config changes, and dependency health. A shared timeline establishes correlation; traces show the call path; logs provide specific events.

## 16. Sampling and Investigation Limits

Not every request has a stored trace. Head sampling can drop traces at the SDK; Collector processors or tail sampling can discard traces after ingestion; exporters/storage can drop under overload. Therefore:

- A trace missing from Jaeger does not prove the request never occurred.
- A trace may lack spans if a service is uninstrumented, propagation breaks, or spans are dropped.
- Error sampling policies must be designed to retain critical error/slow traces.
- Tail sampling requires collecting all spans of a trace with adequate memory and decision-wait settings.
- Use logs and metrics to confirm incidents even when traces are sampled out.
- Canary traces should have sampling rules guaranteeing retention.

During investigation, note whether traces are sampled or unsampled if known. If only a few traces are found, do not extrapolate latency figures from an unrepresentative sample without checking histogram metrics.

## 17. Sequential Investigation Workflow

1. Receive alert or report; note route, environment, time, and impact scope.
2. Open metrics dashboards to identify which service/route showed rising error rate or p95 first.
3. Pick a consistent time window and locate representative traces in Jaeger.
4. Read the waterfall to find the critical path, slow spans, error spans, and retries.
5. Copy Trace ID/Span ID and search correlated logs in the log backend.
6. Check saturation metrics for the service/dependency identified by the trace.
7. Compare an error trace, a slow trace, and a normal trace if available.
8. Formulate hypotheses and list evidence needed to confirm or refute them.
9. Check deployment/config/infra events on the same timeline.
10. Identify the root cause and amplifying factors such as retries, timeouts, or queueing.
11. Apply mitigation per runbook; monitor metrics and traces afterward.
12. Document timeline, evidence, impact, root cause, and follow-up actions.

## 18. Hands-On Exercise: Investigating Cross-Service Checkout Timeouts

Perform this in a staging environment with synthetic data:

### Preparation

1. Run `api-gateway`, `order-service`, `inventory-service`, and the test database.
2. Instrument HTTP/RPC and the database client using OpenTelemetry SDKs.
3. Enable W3C Trace Context propagation across services.
4. Configure OTLP export to the Jaeger v2 receiver.
5. Configure structured logs containing Trace ID/Span ID and ship them to the log backend.
6. Expose RED metrics, pool metrics, and database metrics to Prometheus.
7. Verify a normal checkout request generates a complete trace and logs sharing the same Trace ID.

### Injecting a Controlled Failure

1. In staging, increase latency or induce lock contention on the test database per a predefined scenario.
2. Send checkout requests with bounded load; do not generate unbounded traffic.
3. Observe pool active/waiters, Inventory latency/error ratio, Order retry count, and Gateway 5xx.
4. Record the timestamp when the first metric shifts.

### Investigation

1. Use Jaeger Search to find `api-gateway` traces within the incident window.
2. Select a trace with high duration or error status.
3. Read the waterfall and record duration per hop.
4. Inspect Inventory/database spans and separate connection wait time from query execution.
5. Copy the Trace ID and search Order and Inventory logs at matching timestamps.
6. Correlate retry attempts, timeouts, and database/pool metrics.
7. Compare with a successful trace taken before failure injection.
8. Write a root cause hypothesis with supporting evidence.

### Recovery and Verification

1. Restore the test database or remove the slow-down configuration.
2. Watch pool waits, request latency, retries, and gateway error ratio return to baseline.
3. Send a canary request and verify traces and log correlation work.
4. Document mitigation and preventive measures.

Acceptable completion requires identifying the span/hop extending the critical path, finding logs with the same Trace ID, proving the scope with metrics, and distinguishing the root cause from upstream retries and 504 responses.

## 19. Investigation Record Template

You can use this template in an incident ticket:

| Field | Information to record |
|---|---|
| Incident window | Start/end time, timezone |
| Environment/route | Production/staging, affected API/operation |
| User impact | Error rate, latency, request count, or affected user group |
| Representative Trace IDs | One error trace, one slow trace, one normal trace if available |
| Critical path | Main time-consuming service/span and duration |
| Correlated logs | Trace ID, Span ID, error type, timestamp, and request ID |
| Metrics evidence | Error ratio, p95/p99, retries, pool, DB/CPU/disk/queue |
| Change timeline | Deployments, configs, traffic shifts, or infra events |
| Root cause | Proven cause and supporting evidence |
| Contributing factors | Retry policy, timeouts, pool sizing, saturation, or missing instrumentation |
| Mitigation | Action taken and timestamp |
| Follow-up | Owner, deadline, and preventive measures |

Do not include tokens, sensitive payloads, or personal data in incident tickets. Use Trace ID/Span ID and Jaeger links protected by access controls.

## 20. Common Pitfalls

- Looking only at logs: easily misses parent-child relationships and cross-service wait times.
- Looking only at traces: a sampled trace does not represent all traffic and may lack detailed log context.
- Looking only at CPU: bottlenecks may sit in connection pools, locks, network, disk, or queues.
- Treating gateway 504 as root cause: the gateway usually just reports that upstream missed its deadline.
- Summing every span duration: parallel/nested spans mean the sum does not equal wall-clock latency.
- Trusting HTTP 200 as business success: responses may be empty or carry application-level errors in the payload.
- Using Trace ID as a metric label: creates high cardinality; use logs/exemplars instead.
- Unsynchronized clocks: distorts timeline ordering and causes confusion.
- Assuming Jaeger stores logs and metrics: separate backends and pipelines are required, linked via context/exemplars.
- Ignoring sampling: missing traces may have been dropped before reaching storage.

## 21. Production Checklist

- [ ] Services propagate W3C Trace Context across HTTP/RPC/message boundaries.
- [ ] Structured logs include Trace ID and Span ID from active context.
- [ ] Log/trace/metric timestamps have explicit timezones and clocks are synchronized.
- [ ] Dashboards include RED metrics per service/route and dependency saturation metrics.
- [ ] Jaeger Query can locate traces by service, time, and status.
- [ ] The log backend supports searching by Trace ID/Span ID.
- [ ] Metrics expose exemplars/links to traces where supported by the platform.
- [ ] Sampling policies retain enough critical error/slow traces per objectives.
- [ ] Trace ID/Span ID are never used as metric labels.
- [ ] Dashboards and runbooks exist for retries, timeouts, pools, queues, and databases.
- [ ] Canary traces verify ingest, storage, Query, and log correlation.
- [ ] Incident tickets document evidence, timeline, root cause, and contributing factors.
- [ ] Sensitive data is redacted in spans, logs, and dashboards.
- [ ] Cascading failure exercises have been rehearsed in staging.

Effective cascading-failure investigation combines three perspectives: metrics pinpoint timing and scope, traces map the call path and critical path, and logs explain concrete events within each span. Starting from aggregate signals, selecting representative traces in Jaeger, looking up logs by Trace ID/Span ID, and returning to metrics to verify saturation or dependency failures lets operations separate root causes from upstream timeouts and retries, shortening diagnosis time and producing reusable lessons.

## References

- [Jaeger v2 - APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2 - Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/)
- [OpenTelemetry - Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry - Logs data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)
- [OpenTelemetry - Semantic conventions](https://opentelemetry.io/docs/specs/semconv/)
- [Prometheus - Histograms](https://prometheus.io/docs/practices/histograms/)
- [Grafana - Configure trace to logs](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/)