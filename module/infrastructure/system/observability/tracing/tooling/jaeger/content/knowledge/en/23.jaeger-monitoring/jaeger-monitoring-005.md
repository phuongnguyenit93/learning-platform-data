# Query Latency, Traffic, Errors, and Trace-Opening Experience

Jaeger must not only be monitored for its ability to ingest and store spans. Users also need to search traces quickly, open full waterfalls, and query metadata reliably during incidents. A backend may still ingest traces normally while investigative experience degrades because the Query service is slow, storage is overloaded, indexes are not ready, a gateway times out, or the UI fails to load API responses.

To monitor Jaeger v2, track at least four signals for Query/UI: **latency, traffic, errors, and saturation**. Then combine those signals with user-perceived trace-opening time, storage health, and canary trace data. The goal is to detect issues before on-call engineers have to wait too long or cannot open traces during an investigation.

## 1. Distinguishing Two Observation Signal Types

Two metric groups are frequently confused:

1. **Jaeger Query/UI metrics:** measure requests to the Query API, Search duration, HTTP errors, in-flight requests, process resources, and storage query duration. This group reflects the health of the Jaeger system itself.
2. **Trace-derived service-level metrics (SPM/RED):** describe request rate, error rate, and duration of instrumented applications, derived from spans or the metrics pipeline. This group reflects the health of the observed services.

For example, the error rate chart for the `checkout` service in Jaeger Monitor is not the error rate of the Query API. The Query API may be returning HTTP 200 while `checkout` has many errors; conversely, `checkout` may be healthy while Jaeger Search still times out. Dashboards should place both signal groups side by side but name them clearly.

| Group | Question answered | Examples |
|---|---|---|
| Jaeger Query health | Can users find and open traces? | Search p95, HTTP 5xx, request rate, Query CPU, storage latency |
| Traced service RED | Are the monitored applications performing well? | Checkout request rate, error rate, and duration |
| Ingestion health | Are traces being received and written completely? | Receiver accepted/refused spans, exporter failures, Kafka lag |
| User experience | Can on-call open a trace in acceptable time? | Time from clicking a link until the waterfall renders |

Do not rely on one metric to represent everything. Correlate signals by time, service, environment, Query instance, and test trace ID.

## 2. Defining SLIs for the Query Service

A Service Level Indicator (SLI) measures actual user experience. For Jaeger Query, define SLIs around the actions users perform:

- Listing services and operations.
- Searching traces by service, time, tags, or duration.
- Opening a trace by Trace ID.
- Loading all spans and required details for the waterfall.
- Querying dependencies or the monitor view if used by the system.

A foundational SLI set:

| SLI | How measured | Initial target example |
|---|---|---|
| Search availability | Fraction of valid Search requests completing successfully | 99.9% over a 30-day window |
| Search latency | p95/p99 response time for bounded queries | p95 under 2 seconds |
| Trace detail availability | Fraction of valid Trace ID open requests returning data or a valid not-found status | 99.9% |
| Trace open latency | Time from requesting a trace to the UI displaying a usable waterfall | p95 under 3 seconds |
| Query error rate | Ratio of 5xx and backend errors to total requests | Under 0.1% |

These numbers are only examples to start SLO discussions. Measure a baseline based on trace size, span count, storage, network, and on-call needs before selecting targets. Do not lump 4xx errors caused by invalid input or access permissions together with system 5xx errors; classify them separately so the SLI accurately reflects service responsibility.

## 3. Measuring Query Traffic

Traffic shows how many requests Query receives and which request types generate load. Total requests/second can remain flat while Search spikes sharply or trace detail returns much larger payloads.

Separate traffic by route or operation group:

- Search traces (`/api/traces`).
- Fetch trace by ID (`/api/traces/{traceID}`).
- List services and operations.
- Dependency queries.
- UI documents and static assets.
- Monitor/SPM endpoints if enabled.

Monitor request rate, concurrency, and response bytes. Search imposes a different backend load profile than fetching a trace by a known ID. A dashboard showing only total requests/second can miss a script running wide-time-range Searches that consume most resources.

Do not use Trace IDs, user IDs, raw query strings, or URLs with dynamic IDs as metric labels. Those values have very high cardinality and can exhaust Prometheus memory. Use route templates such as `/api/traces/{traceID}`, method, status class, instance, and environment. When investigating a specific Trace ID, use structured logs or trace/log correlation instead of metric labels.

## 4. Measuring Latency with Histograms and Percentiles

Latency should be measured using histograms so quantiles can be calculated across all replicas. Averages can hide the tail of the distribution: most requests may be fast, while a group of Searches taking tens of seconds still prevents on-call engineers from using the tool.

Commonly used percentiles:

- **p50:** experience of the median request.
- **p90/p95:** represents the majority of requests and is useful for SLOs.
- **p99:** exposes tail latency, especially when storage or a specific replica is unstable.

Maintain separate histograms or appropriate route dimensions for Search and trace detail. Combining all routes allows fast `/api/services` requests to pull overall percentiles down while Search remains slow.

The PromQL examples below assume HTTP server metrics are exported as a Prometheus histogram named `http_server_request_duration_seconds`. Actual metric and label names depend on the telemetry provider, Prometheus exporter, and Jaeger/Collector version; check `/metrics` before using them:

```promql
# Request rate over 5 minutes
  sum by (http_route) (
    rate(http_server_request_duration_seconds_count{service_name="jaeger-query"}[5m])
  )

# p95 latency by route
  histogram_quantile(
    0.95,
    sum by (le, http_route) (
      rate(http_server_request_duration_seconds_bucket{service_name="jaeger-query"}[5m])
    )
  )

# p99 latency by route
  histogram_quantile(
    0.99,
    sum by (le, http_route) (
      rate(http_server_request_duration_seconds_bucket{service_name="jaeger-query"}[5m])
    )
  )
```

These illustrate a common histogram metric pattern. If your system uses different names exposed by Jaeger instrumentation, substitute the actual names and map the route/service labels properly. Never copy PromQL verbatim if the metric does not exist.

## 5. Measuring Errors and Separating User Errors from System Errors

Error rates should be broken down by HTTP status and backend cause:

| Group | Example | Interpretation |
|---|---|---|
| 2xx | Search returns results or a valid empty list | Request succeeded at HTTP layer; inspect payload to understand result |
| 3xx | Redirect to login or canonical host | Can be normal gateway/UI behavior |
| 4xx | Invalid query parameters, unauthorized, unauthenticated, route not found | Usually client, policy, or routing; do not assume Query bug by default |
| 429 | Rate limit/quota | System is protecting resources or client is sending too much |
| 5xx | Query error, gateway upstream error, storage unavailable | Service error signal requiring investigation |
| Timeout | Client, gateway, or backend deadline exceeded | Must identify which layer timed out |

Example calculating 5xx ratio, assuming the histogram has an `http_response_status_code` label:

```promql
  sum(rate(http_server_request_duration_seconds_count{
    service_name="jaeger-query",
    http_response_status_code=~"5.."
  }[5m]))
  /
  sum(rate(http_server_request_duration_seconds_count{
    service_name="jaeger-query"
  }[5m]))
```

Status labels may be named differently or formatted as `status_code`; verify the live metric. If a gateway returns 401/403 before requests reach Query, Query metrics will not see those requests. Therefore, collect gateway access/error metrics alongside Query metrics to distinguish auth failures, routing failures, and backend errors.

An HTTP 200 response with an empty trace list is not necessarily a system error. Filters may be wrong, the time range may lack data, traces may have passed retention, or sampling may have dropped spans. To measure "canary trace found", use a synthetic check inspecting response content rather than checking HTTP 200 alone.

## 6. Configuring Telemetry Metrics for Jaeger v2

Jaeger v2 uses the OpenTelemetry Collector platform. Service telemetry configuration can enable metric levels and a pull reader for Prometheus scraping. Exact syntax must match the running Jaeger v2 release:

```yaml
service:
  telemetry:
    logs:
      level: info
    metrics:
      level: detailed
      readers:
        - pull:
            exporter:
              prometheus:
                host: 0.0.0.0
                port: 8888
```

In this example, the metrics endpoint listens on port `8888` on the Pod. Do not expose this port publicly. Create a dedicated internal Service or scrape Pods directly via Prometheus Operator, depending on how cluster monitoring is managed. Metric level `detailed` can produce more metrics and add overhead; evaluate cardinality and resource usage before enabling it at scale.

Example ServiceMonitor for Prometheus Operator:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: jaeger-query
  namespace: observability
spec:
  selector:
    matchLabels:
      app: jaeger-query
  namespaceSelector:
    matchNames: [observability]
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
```

The selected Service must expose a port named `metrics` pointing to `8888`. Label selectors, namespaces, and CRDs must match your installed Prometheus Operator. Jaeger v2 can run multiple components within a single process; the metrics endpoint may contain telemetry from several components, not just Query. Use available labels/resource attributes to filter for the exact component; do not assume every metric on the endpoint is a Query metric.

## 7. Monitoring Query and Storage Saturation

Latency typically increases before errors appear. Track saturation to uncover root causes:

- Query Pod CPU utilization and throttling.
- Memory working set, heap/GC if exposed by runtime, OOMKilled events, and restarts.
- In-flight requests, goroutines/threads, or connection pools if metrics exist.
- Network throughput and storage connection errors.
- Storage search latency, rejected requests, thread pool queues, heap/disk, and shard health.
- Number of Ready Query replicas and request distribution across replicas.

If Query CPU is low while Search is slow, storage or the network may be the bottleneck. If one replica is noticeably slower, check that specific Pod/node, connection pools, and inconsistent configs. If latency rises alongside CPU throttling, review CPU limits and concurrency. If latency rises alongside storage rejections/queues, scaling Query will not solve the root issue.

## 8. Monitoring Search Latency and Trace Detail Separately

Search and trace detail have different load profiles:

| Operation | Typical impact | What to observe |
|---|---|---|
| Search by service + short time range | Queries index by time and service | p95, hit count, storage search latency |
| Wide-time-range Search | May scan many indexes/segments | p95/p99, timeouts, storage CPU/heap, request size |
| High-cardinality tag filter | Can make queries expensive depending on mapping/index | Latency by filter type, storage query cost |
| Fetch trace by ID | Reads spans belonging to one trace | Response bytes, span count, trace detail p95/p99 |
| Dependency query | Aggregation or reading dependency data | Time range, query latency, and cache behavior if applicable |

High Search latency can stem from storage indexes, query fan-out, poor filters, too many indexes, wide time ranges, or concurrency. Slow trace detail can stem from huge traces, many events/attributes, or large response payloads. Do not merge both operations into the same SLO if they have different experience requirements.

## 9. Measuring User-Perceived Trace-Opening Experience

On-call engineers care about the time from clicking a trace link until a readable waterfall appears. That journey spans multiple steps:

```text
Click deep link
     |
     v
DNS + TLS + gateway authentication
     |
     v
Load HTML / JavaScript / CSS
     |
     v
Call Query API for trace detail
     |
     v
Query reads storage and serializes response
     |
     v
Browser parses spans, renders waterfall
     |
     v
User can investigate
```

Measure milestones separately:

1. **Navigation time:** time from click until the page starts loading.
2. **UI ready:** time when JavaScript and basic UI become ready.
3. **Trace API latency:** time for the trace fetch request to complete.
4. **Render time:** time for the browser to parse data and draw the waterfall.
5. **Usable time:** time when the trace displays enough detail for on-call to begin investigating.

The API can respond quickly yet the browser still lags if a trace contains tens of thousands of spans or heavy events/attributes. Conversely, the UI page can load quickly while the Query API times out. Therefore, measuring server latency alone is insufficient to represent the trace-opening experience.

## 10. Synthetic Monitoring with Canary Traces

A reliable way to test the entire path is to emit periodic canary traces. A test workload sends a trace with a dedicated service/operation and identifying attribute to Jaeger, then checks that the trace can be found and opened.

Canary workflow:

1. Generate a trace with a service name like `jaeger-canary` and a stable operation.
2. Send spans through the same OTLP endpoint used by real workloads.
3. Record the Trace ID and send timestamp.
4. Wait within the acceptable ingest/indexing delay window.
5. Call the Query API with canary credentials to look up the trace by ID or deterministic filter.
6. Confirm the response includes all expected spans and the Trace ID matches.
7. Measure time from send to discovery and from request to response.
8. Alert if the trace does not appear by the deadline or the API fails repeatedly.

Canaries should use small payloads, synthetic data, and no user information. Set sampling policies so canary traces are never dropped; otherwise, a lookup miss may reflect sampling rather than storage failure. If operating multiple clusters/tenants, run dedicated canaries for each critical ingest and Query path.

Canaries only prove the path of the test trace at the time of the check. They do not guarantee every service, trace size, or tenant is healthy. Combine canaries with aggregate metrics and test large traces in staging.

## 11. Designing a Four-Perspective Dashboard

An operational dashboard should contain four rows:

### Row 1 — Query RED

- Request rate by route.
- Search p50/p95/p99.
- Trace detail p50/p95/p99.
- 4xx, 5xx, timeout, and rate-limit ratios.

### Row 2 — User Experience

- Synthetic trace lookup success.
- Canary time from ingest to Search visibility.
- End-to-end trace open time if browser/RUM measurements exist.
- Span count and response bytes of canary traces.

### Row 3 — Saturation and Dependencies

- Query CPU, memory, throttling, restarts, and Ready replicas.
- Storage search/write latency, rejections, queues, disk/heap, and shard health.
- Gateway upstream latency, 502/504s, and authentication failures.
- Network errors and connection pool saturation.

### Row 4 — Ingestion and Data

- Receiver accepted/refused spans.
- Exporter sent/failed spans and queue utilization.
- Kafka producer/consumer rates and lag if Kafka is used.
- Missing/late canary traces and index visibility delay.

Organize dashboards by environment and cluster. Enable drill-downs from Query p99 to route, Query replica, gateway request ID, and storage backend. Avoid dashboards showing only CPU/RAM; resources can look fine while Search experience has already degraded.

## 12. Alerting by SLO and User Symptoms

Do not alert on a single slow Search request. Use time windows and error ratios large enough to suppress noise, paired with fast alerts for complete outages.

Suggested alerts:

| Alert | Example condition | Meaning |
|---|---|---|
| Query error ratio high | 5xx exceeds threshold over 5–10 minutes with sufficient request volume | Query/gateway/storage is failing |
| Search p95 high | p95 exceeds SLO continuously for 10 minutes | Search is slow for most users |
| Trace detail p99 high | p99 spikes sharply over baseline | Certain traces or storage lookups are very slow |
| Canary missing | Canary trace not found within deadline | Ingestion, indexing, or Query path has an issue |
| Query replicas unavailable | Insufficient Ready replicas | Serving capacity is degraded |
| Storage rejection/queue | Rejected requests or queue exceeds threshold | Backend is bottlenecked or unhealthy |
| Gateway 502/504 | Upstream errors increasing | Query is unavailable or too slow |

For SLOs, use error budget burn rates to alert when error rates or latency violations consume budget too quickly. Combine fast alerts for severe incidents with slower alerts for gradual degradation. Every alert should include a runbook, dashboard link, and guidance for isolating the failing layer.

## 13. Avoiding High Cardinality and Sensitive Data in Metrics

Never put the following values in metric labels:

- Trace ID or span ID.
- User ID, email, session ID, or request ID.
- Full URLs with dynamic path parameters or query strings.
- Exception messages or SQL statements.
- Arbitrary client-supplied attributes.

These values have high cardinality, can bloat Prometheus memory, and may contain sensitive data. Use route templates, status classes, normalized services/operations, instances, and environments. Per-request details belong in logs/traces under separate access policies.

If you need to categorize Search queries, create bounded groups such as `search_by_service`, `search_by_trace_id`, or `dependency_query`; do not attach raw query strings to labels. For OTel Collector metrics, inspect resource attributes and transform processors to prevent dynamic attributes from becoming unbounded labels.

## 14. Diagnosing Common Scenarios

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Normal request rate but rising Search p95 | Slow storage search, wide query time range, or expensive filters | Separate by route, check storage latency/index, and inspect request parameters |
| Good Query p95 but users report slow trace opening | Browser rendering, large payloads, assets, or slow gateway auth | Measure navigation, API, response bytes, and render time |
| Rising 5xx alongside storage rejections | Backend overloaded or out of resources | Check shard/heap/disk/queue and exporter/query logs |
| Gateway 504 but Query logs no errors | Gateway timed out before Query finished or logs lack correlation | Correlate request ID, upstream timing, and Query latency |
| Canary ingested successfully but not found | Sampling, exporter failure, Kafka lag, or indexing delay | Check canary policy, accepted/sent metrics, queues, and storage |
| Only one Query replica is slow | Node CPU throttling, Pod resources, or config mismatch | Compare per-instance metrics and placement |
| Trace detail p99 grows with span count | Huge traces, heavy serialization/transfer/rendering | Check span count, response bytes, and browser render |
| Rising 401/403 while Query 5xx is unchanged | Authentication/authorization at gateway | Inspect gateway metrics and policy logs |
| Metrics endpoint stops reporting | Scrape config, ServiceMonitor selector, or network policy | Check target health, endpoint, and scrape errors |

## 15. Investigation Workflow When Jaeger Is Slow

1. Identify which operation is slow: Search, opening a trace by ID, dependency, or loading the UI.
2. Determine the scope: all users, one environment, one tenant, one Query replica, or one trace type.
3. Inspect request rate, p95/p99, and error ratio by route.
4. Check gateway authentication, upstream latency, 502/504s, and request IDs.
5. Check Query CPU, memory, throttling, restarts, concurrency, and replica readiness.
6. Check storage latency, rejections, queues, disk/heap, and shard/index health.
7. Compare Search time ranges/filters against normal requests; inspect payloads and span counts if trace opening is slow.
8. Check ingestion metrics, Kafka lag, or exporter queues if new traces are missing/delayed.
9. Run or review canary results to verify the OTLP → storage → Query path.
10. Record changes, timestamps, and request/trace IDs before adjusting configuration.

Do not immediately add Query replicas when Search is slow if storage is already the bottleneck. Do not raise timeouts just to hide 5xx errors or backend rejections. Target the remediation to the layer causing the symptom: optimize queries, scale storage capacity, adjust resources, fix gateway routes, or restore ingestion.

## 16. Lab Exercise: RED Dashboard and Trace-Open Canary

Execute in a staging environment:

1. Enable telemetry metrics for Jaeger v2 and configure internal Prometheus scraping.
2. Verify the metrics endpoint, actual metric names, and labels via `/metrics`.
3. Build a dashboard showing traffic by route, Search/trace detail p50/p95/p99 latencies, and HTTP error ratios.
4. Add Query CPU/memory/restarts, gateway upstream latency, and storage health.
5. Deploy a `jaeger-canary` workload periodically sending a small trace via OTLP.
6. Write a check calling the Query API to confirm the canary Trace ID is searchable with all expected spans.
7. Record send time, discovery time, and API response time; compute ingest-to-visible latency.
8. Open the canary deep link in a browser and measure time until the waterfall is usable.
9. In staging, generate controlled Search load and observe p95/p99, error ratio, CPU, and storage latency.
10. Simulate slow storage or an unready Query replica per test scenario; confirm alerts and runbooks point to the right layer.
11. Clean up canary data according to retention policy if needed and verify dashboards do not introduce high cardinality.

Outcomes are satisfactory when dashboards distinguish Query health from service SPM, display traffic/latency/errors/saturation, the canary catches missing traces, and learners can explain the difference between API latency and the time it takes a user to open a waterfall.

## 17. Production Checklist

- [ ] Separate SLIs exist for Search, trace detail, and trace-opening experience.
- [ ] Dashboards distinguish Query metrics from service-level RED/SPM.
- [ ] Traffic is broken down by route and environment.
- [ ] Histograms are used to compute p50/p95/p99, not just averages.
- [ ] 4xx, 5xx, 429, and timeouts are classified separately.
- [ ] Query CPU, memory, throttling, restarts, and replica readiness are monitored.
- [ ] Storage latency, rejections, queues, disk/heap, and index/shard health are monitored.
- [ ] Gateway upstream latency and auth error metrics are collected.
- [ ] A synthetic canary traverses OTLP, storage, and Query.
- [ ] Ingest-to-visible latency and trace-open user experience are measured.
- [ ] Metric labels do not contain Trace IDs, user IDs, raw URLs, or sensitive data.
- [ ] Metric names/labels are verified against the live endpoint of the release.
- [ ] Alerts include SLO thresholds, sufficient request volume, runbooks, and dashboard links.
- [ ] Slow Search, storage outages, unavailable Query replicas, and large traces have been tested in staging.

Monitoring Jaeger must reflect both Query service health and actual investigative usability. Track traffic, percentile latency, layered errors, and saturation to catch Query or storage degradation. Supplement with canary traces and waterfall-opening measurements to confirm users can actually locate traces rather than relying on HTTP 200 or ingestion metrics alone. When dashboards clearly separate Query RED, service SPM, ingestion, and user experience, operators can isolate the slow layer and resolve issues before incident investigation stalls.

## References

- [Jaeger v2 - Monitoring and telemetry](https://www.jaegertracing.io/docs/2.23/operations/monitoring/)
- [Jaeger v2 - Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/)
- [OpenTelemetry Collector - Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [Prometheus - Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus - Alerting](https://prometheus.io/docs/practices/alerting/)
