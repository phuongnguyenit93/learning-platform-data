# Self-Tracing the Query Service and Controlling Telemetry Cost

In module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, this lesson guides you through observing the Jaeger Query service itself using metrics, logs, and distributed traces while bounding generated telemetry so costs do not grow unexpectedly. The Query service handles listing services, searching traces, and reading trace details. When the UI slows down or query APIs error, looking only at application traces stored in Jaeger is often insufficient: you need to know Query service processing time, storage wait time, backend errors, resource load, and retries.

Jaeger v2 ingests traces via OpenTelemetry/OTLP and operates pipelines built on the OpenTelemetry Collector. However, you must distinguish Collector internal telemetry, Query service metrics/logs, and request traces emitted when the Query API handles calls. A distribution may expose internal metrics yet not automatically generate spans for every query operation. Self-instrumentation support in the Query service, exporter configuration, and component names depend on the release, distribution, and extensions. This lesson presents a verifiable operational model without assuming every Jaeger v2 binary shares identical self-tracing capabilities.

## 1. Goals of Observing the Query Service

The Query service is Jaeger's read path. A request may pass through an ingress or gateway, HTTP handler, authentication, parameter parsing, query planner, storage adapter, backend search, and serialization before returning a response. Each tier can introduce its own latency or errors.

You should be able to answer:

- Which API receives the most requests?
- How are 4xx/5xx error rates and timeouts trending?
- What are the p50, p95, and p99 latencies per route?
- Is time spent in the Query handler or in the storage backend?
- Are any requests querying overly broad ranges or returning excessive traces/spans?
- Is the Query service constrained by CPU, memory, connection pools, or goroutines/threads?
- Can a given query be correlated to logs and a trace of that exact request?
- How many spans, logs, and metrics per minute is internal telemetry generating?

The goal is not to record every detail of every request. The goal is to gather enough signal to explain Query service behavior, isolate bottlenecks, and support incident troubleshooting at predictable cost.

## 2. Distinguishing Metrics, Logs, and Request Traces

The three telemetry types complement one another:

| Type | What it shows | Query service examples |
|---|---|---|
| Metrics | System trends and magnitudes over time | Request rate, error rate, latency histograms, active requests, storage errors |
| Logs | Specific events and diagnostic details | Query timeouts, unavailable backend, invalid parameters, auth failures |
| Traces | Execution path and timing of a single request across components | HTTP handler → query logic → storage adapter → backend |

Metrics detect anomalies and measure SLOs. Logs explain specific events. Traces reveal where time is spent inside a request. Do not substitute traces for metrics: trace sampling can drop part of requests and is unsuitable for computing exact request totals or error rates.

Also distinguish **internal metrics** emitted by the process or Collector from **request traces** describing a call to the Query API. A responding metrics endpoint does not prove Query requests are instrumented as spans. Likewise, a log containing a Trace ID does not prove the entire call chain was linked with proper parent-child spans.

## 3. Identifying Available Telemetry Sources in Jaeger v2

Before adding instrumentation, inventory what your current deployment already emits:

1. Process and runtime metrics.
2. HTTP/gRPC server or Query component metrics.
3. Startup logs, query error logs, and storage error logs.
4. Health/readiness signals.
5. Request traces if the Query server or gateway layer is already instrumented.
6. Storage adapter/backend metrics and traces.
7. OpenTelemetry Collector internal telemetry if the Jaeger v2 distribution uses those components.

Because Jaeger v2 builds on the OpenTelemetry Collector, Collector internal telemetry config and Query component telemetry config can belong to different layers. Do not assume a Collector config automatically instruments every Query service handler. Check release-specific documentation, bundled components, metrics endpoints, and actual emitted telemetry.

In Kubernetes, you can start by inspecting the workload:

~~~bash
kubectl -n <namespace> get pods -o wide
kubectl -n <namespace> get services
kubectl -n <namespace> describe pod <query-pod>
kubectl -n <namespace> logs <query-pod> --since=15m
~~~

Replace namespace and pod name with actual values. Identify containers/images, arguments, config mounts, ports, and Service selectors. Do not guess metrics endpoint names or ports from container names; inspect Services, Pod specs, and the running distribution's documentation.

## 4. Foundational Metrics for the Query Service

Start with the RED model:

- **Rate:** requests per route and method.
- **Errors:** failed, timed-out, or rejected requests.
- **Duration:** request processing time, preferring histograms to compute quantiles.

Add resource and dependency signals:

| Group | Metrics to monitor | Meaning |
|---|---|---|
| HTTP/gRPC server | Request count, active requests, duration, status codes | API load and quality |
| Process/runtime | CPU, memory, heap, GC, goroutines or threads | Resource pressure and leak indicators |
| Query execution | Query count, result count, timeouts, rejected queries | Query complexity and workload |
| Storage client | Request duration, errors, retries, connection pools | Backend dependency latency |
| Backend | CPU, heap, disk I/O, shard/partition health, queues | Capacity to serve queries |
| Kubernetes | Restarts, throttling, OOMKilled, pod readiness | Workload stability |

Exact metric names vary by Jaeger release, Collector distribution, instrumentation library, and backend. Discover live metrics and map them to the groups above; never build dashboards around assumed metric names.

Use histograms for latency instead of relying solely on averages. Averages hide slow subsets of requests. Track p50, p95, and p99 alongside request rate and error rate to tell whether user experience is degrading.

## 5. Creating Request Traces for the Query Service Itself

A useful request trace should start at the HTTP/gRPC boundary called by users or the UI, then traverse key steps of the Query service. If the Query server includes instrumentation, enable and configure it as supported by your release. If not, instrument at the ingress/gateway or proxy layer, or add instrumentation in an organization-controlled service wrapper/plugin.

An ideal trace has this conceptual structure:

~~~text
HTTP server span: GET /api/traces/{traceID}
  |
  +-- authenticate / authorize
  |
  +-- parse and validate query
  |
  +-- query planner
  |
  +-- storage client span
  |      |
  |      +-- backend search request
  |
  +-- transform / assemble trace
  |
  +-- serialize response
~~~

This is an illustrative span model. Span names and step visibility depend on instrumentation. Do not manually create spans for every tiny function; choose operationally meaningful boundaries such as handlers, query execution, storage calls, and serialization.

Keep span names low-cardinality. For example, use the route template `/api/traces/{traceID}` instead of embedding an actual Trace ID in the span name. Trace ID and Span ID already have dedicated fields and do not belong in span names.

If you instrument only at the ingress, traces show total time to the Query service without isolating storage latency. For deep diagnostics, you need instrumentation at the storage client or backend with context propagation across calls.

## 6. Context Propagation and Linking External Requests

If the UI, gateway, or portal already holds trace context, the Query service should extract and propagate that context across internal calls wherever possible. W3C Trace Context typically uses `traceparent` and `tracestate` headers. Over gRPC, context travels in metadata according to the corresponding instrumentation and propagator.

Verify:

- Does the gateway create or continue trace context?
- Does the Query service extract context from inbound requests?
- Does the storage client inject context into outbound calls?
- Is the backend instrumented to create child spans?
- Are sampling decisions preserved consistently across service boundaries?
- Are malformed headers handled safely without failing requests?

Do not blindly trust all trace contexts sent by external clients. For public APIs, you may need to start a fresh trace at the trust boundary or enforce context validation policies so arbitrary clients cannot spoof trace relationships. Exact behavior depends on trust boundaries and propagator configuration.

If the Query service starts an independent trace, you can still use that request's Trace ID to correlate logs. However, linking back to the browser/gateway action trace becomes harder if context is dropped or not propagated.

## 7. Instrumenting Storage Calls and Decomposing Latency

Query latency is heavily influenced by storage. A single search request may invoke multiple backend operations: listing services, searching traces by filter, reading spans by Trace ID, or fetching dependency data. Create spans for storage calls at enough granularity to distinguish operations.

Useful attributes include:

| Attribute | Example | Notes |
|---|---|---|
| `db.system` | Backend type name | Use standardized values |
| `db.namespace` | Database/index namespace | Avoid logging sensitive tenants unnecessarily |
| `server.address` | Target host or service | Never place credentials in attributes |
| `rpc.system`, `rpc.method` | Protocol and operation | Helps classify calls |
| `http.request.method` | `GET`/`POST` | Useful when storage adapter uses HTTP |
| `error.type` | Error category | Standardized; avoid raw messages |
| `server.port` | Backend port | Do not use as a service identifier |

Semantic convention names can evolve across OpenTelemetry versions; follow the schema matching your deployed instrumentation. Do not capture raw queries, raw SQL, full filters containing user data, or response payloads in default spans.

To decompose latency, compare the server span's duration against its child spans. If the server span takes 2 seconds while the storage span accounts for only 100 ms, check query planning, serialization, lock contention, CPU throttling, or uninstrumented steps. If the storage span accounts for 1.8 seconds, shift investigation to the backend, network, indexes/shards, and query shape.

## 8. Distinguishing Query Service Traces from Traces Returned by Query

The Jaeger Query service reads traces of observed applications. When self-tracing is enabled, it can also emit traces describing requests made to the Query API itself. These are two distinct datasets:

- **Application traces:** business traces users search for in Jaeger.
- **Query service traces:** operational traces describing UI/API calls to Query service and Query service accesses to storage.

If both are stored in the same backend, distinguish them by service name, environment, and telemetry scope. For example, assign a dedicated service name like `jaeger-query` consistent per environment; never share a service name with a business application.

Self-tracing helps diagnose slow queries, yet it does not prove application traces are ingesting properly. If the Query service suffers storage errors, its operational traces might still flow through a separate pipeline; if both share the same failing backend, diagnostic telemetry can be impacted too.

For critical systems, consider an independent export path or adequate buffering for operational telemetry so visibility survives main trace-storage outages. Balance isolation against cost and operational complexity.

## 9. Sampling for Self-Tracing

If every Query API request generates multiple spans, recording 100% can inflate telemetry volume rapidly, especially with UI polling or auto-refreshing dashboards. Sampling must reflect observability goals and backend capacity.

Strategies to consider:

- **Ratio head sampling:** keep a fixed percentage globally or per service.
- **Parent-based sampling:** honor the parent trace's sampling decision when context is trusted.
- **Tail sampling:** decide after seeing trace outcomes, such as keeping error or slow traces.
- **Rule-based filtering:** drop health checks, readiness probes, or low-diagnostic-value endpoints where appropriate.

Head sampling is lightweight and cost-predictable, yet does not guarantee capturing all errors or slow requests. Tail sampling can prioritize errors/slow requests, though it requires buffering, memory, and time to assemble spans; distributed setups must route spans of the same trace consistently.

An illustrative policy:

| Request type | Suggested policy to test |
|---|---|
| Health/readiness probes | Do not trace or sample at a very low rate |
| Normal queries | Sample at a measured percentage |
| 5xx error requests | Prioritize keeping if using tail sampling |
| Requests exceeding latency threshold | Prioritize keeping if tail sampler supports it |
| Rare administrative queries | Keep higher rate for diagnostics |

This is a design policy, not Jaeger's default config. Inspect samplers, processors, and tail-sampling support in your active pipeline. Never claim a head sampler selectively retains error requests when the decision is made before the request finishes.

## 10. Controlling Cardinality and Span Size

Cost depends on more than span count. Attribute volume, events, links, and resource metadata affect transport, storage, and indexing footprints. High-cardinality attributes can also bloat metrics or indexes.

Prefer:

- Normalized `http.route` over full URLs.
- Operation names or query types over raw queries.
- Status groups or `error.type` over custom error messages.
- Controlled sets of service names, environments, and backend types.
- Span and event counts matched to investigative goals.

Avoid collecting by default:

- Trace ID or Span ID as metric labels.
- User IDs, emails, session IDs, or tokens.
- Full query strings, raw SQL, or request/response bodies.
- Headers containing cookies, authorization, or personal data.
- Unbounded dynamic index or tenant names.

Trace ID and Span ID are still essential for correlation as trace context/log fields, but should not become labels on every time series. Use exemplars or dedicated correlation mechanisms when supported by the metrics backend.

Cap span sizes and event counts per tested policies. If a processor drops attributes or events, document it clearly so operators understand why expected fields are absent.

## 11. Estimating and Budgeting Telemetry

You can roughly estimate generated span volume with:

~~~text
Spans per day = requests per second x spans per request x 86,400 x sampling ratio
Raw bytes per day = spans per day x average span size
~~~

Where sampling ratio lies between 0 and 1. Actual storage also depends on compression, index overhead, replication, retention, WAL, and backend structures. Use this formula only for initial planning; measure with live data.

Example: the Query service handles an average of 20 requests/second, each producing 4 spans at 10% sampling. Expected daily spans equal 20 × 4 × 86,400 × 0.1 = 691,200 spans. At an average serialized size of 1.5 KiB, raw volume is roughly 1 GiB/day before overhead and replication.

A budget should cover:

- Spans/day and bytes/day.
- Ingest and storage cost across retention.
- Replica counts and replication factors.
- Metric series/cardinality.
- Log volume and retention duration.
- Query cost during investigations and dashboard polling.
- Headroom for incidents, bursts, and temporary sampling increases.

Never set sampling based on percentages alone. Calculate actual span counts and storage sizes after accounting for replicas, attributes, and retention.

## 12. Retention and Separating Operational Telemetry

Query service telemetry is valuable for debugging errors yet rarely needs the same retention as business traces. You can apply separate retention to operational services if storage and architecture support partitioning by index, tenant, or policy.

A layered approach:

| Data | Retention goal | Suggestion |
|---|---|---|
| Query service error traces | Support error and regression investigations | Keep longer than success traces if budget allows |
| Query service success traces | Analyze latency and normal behavior | Lower sampling or shorter retention |
| Metrics | SLOs, capacity, and trends | Downsample or apply tiered retention |
| Operational logs | Diagnose startup, auth, timeouts, and storage | Strip secrets; apply policy-based retention |
| Application traces | Business analysis | Follow data policies and product requirements |

Do not split retention policies unless the backend safely isolates datasets. Before changing retention, confirm how operational services are separated from business services and ensure the UI can still find needed data.

## 13. Dashboards and Alerts for the Query Service

Dashboards should combine RED, resources, and storage dependencies. Useful panels:

1. Request rate by route/method.
2. Error rate by status class and error type.
3. p50/p95/p99 latency by route.
4. Active requests and concurrency.
5. CPU, memory, throttling, restarts, and OOMs.
6. Storage request latency, timeouts, retries, and errors.
7. Response sizes and returned trace/span counts.
8. Span rate, sampled rate, dropped spans, and exporter queues.
9. Telemetry bytes/day and estimated retention cost.

Alert on SLOs rather than every fluctuation. For instance: p95 Query latency breaching threshold continuously across a sufficient window; rising 5xx ratio; rising storage timeouts; growing queue backlogs; or telemetry volume exceeding budget.

Do not alert purely on trace count. Higher daily volume may be normal growth; correlate against error rate, latency, traffic baseline, and per-request cost.

## 14. Step-by-Step Guide to Enabling Self-Observability

1. Document the Jaeger v2 version, image digest, distribution, and Query/storage topology.
2. Inventory existing metrics/logs and actual health endpoints.
3. Check whether the Query server has request-tracing instrumentation or requires gateway/service-wrapper instrumentation.
4. Assign a dedicated service name such as `jaeger-query` with consistent environment and version attributes.
5. Verify context propagation through ingress, Query handlers, and storage clients.
6. Choose meaningful span boundaries: inbound requests, query execution, storage calls, and response assembly.
7. Configure an exporter to an appropriate Collector/observability backend; avoid circular dependencies that lose telemetry when main storage fails.
8. Start with low sampling, measure span rates, and adjust upward if needed.
9. Standardize attributes, strip secrets, and cap payload/cardinality.
10. Establish retention, dashboards, alerts, and bytes/day budgets.
11. Send a test request, capture its Trace ID, and verify the self-observability trace is queryable.
12. Compare server span duration against storage child spans to verify meaningful latency decomposition.

After enabling, measure overhead by comparing CPU, memory, latency, and storage load before and after instrumentation. If self-tracing noticeably slows the Query service, reduce sampling, span counts, or attribute sizes before blindly adding resources.

## 15. Diagnosing Missing Query Service Traces

| Symptom | Possible cause | Investigation step |
|---|---|---|
| Metrics exist, but no request traces | Only internal metrics are enabled; Query handlers are uninstrumented | Check instrumentation and trace exporter |
| Traces show server span without storage child spans | Context not propagated or storage client uninstrumented | Check propagators and client instrumentation |
| Traces break between gateway and Query | Context headers stripped or not extracted | Check `traceparent`/`tracestate` and proxies |
| Traces exist, but error/slow requests are missing | Head sampling dropped them before outcome was known | Use tail sampling if supported or adjust rate |
| Sudden spike in span volume | Polling, health checks, retries, or sampling changes | Analyze routes, services, and sampled rates |
| Metrics backend cardinality grows | Dynamic IDs/URLs used as labels | Normalize routes and drop unbounded labels |
| Telemetry exporter fails alongside storage | Shared failure domain | Consider an independent export/buffer path |
| Query latency rises after instrumentation | Excessive spans/attributes or blocking exporter | Measure overhead, sampling, and queue behavior |
| Logs cannot correlate to traces | Trace ID not logged or wrong field mapping | Check structured logging and context injection |

When metrics work yet request traces are absent, do not assume Jaeger is dropping business traces. The Query service may simply lack instrumentation. Conversely, having Query service request traces does not prove application traces are ingesting properly; both streams require separate dashboards and SLOs.

## 16. Checklist for Query Self-Tracing and Cost Control

- [ ] Internal metrics, logs, and request traces are clearly distinguished as separate signals.
- [ ] Actual Query service instrumentation is verified for the running Jaeger v2 release/distribution.
- [ ] Metrics cover request rate, error rate, and latency histograms.
- [ ] Process, Kubernetes, and storage dependency metrics are collected.
- [ ] Request traces start at appropriate HTTP/gRPC boundaries.
- [ ] Spans exist for query execution and storage calls where instrumentation supports them.
- [ ] Context propagation is verified through gateways and storage clients.
- [ ] Operational telemetry service names are separated from business services.
- [ ] Health/readiness checks and polling are filtered or sampled appropriately.
- [ ] Sampling accounts for head sampling limits vs. tail sampling capabilities.
- [ ] Attributes are standardized; no secrets or sensitive data enter spans.
- [ ] Trace IDs/Span IDs are never used as high-cardinality metric labels.
- [ ] Spans/day, bytes/day, replication, and retention costs are estimated.
- [ ] Dashboards track RED, resources, storage latency, span rate, and dropped spans.
- [ ] Alerts align with SLOs and telemetry budgets.
- [ ] Telemetry export paths are tested during main trace-storage outages.
- [ ] Overhead is measured before and after enabling self-tracing.
- [ ] Runbooks distinguish instrumentation errors, exporter issues, context propagation failures, and storage problems.

Self-tracing the Query service explains latency and errors within the trace-reading layer itself, while metrics and logs provide the broader picture of load and events. To control costs, instrument meaningful boundaries, choose goal-driven sampling, cap cardinality and span sizes, and measure actual bytes/day and retention. Always verify self-instrumentation support in your running Jaeger v2 distribution; never treat internal metrics as proof that every Query request has a distributed trace.
