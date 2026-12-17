# Comparing Representative Traces Before and After Application Changes

When deploying a new application version, traces help determine how changes affected request execution paths. By comparing representative traces before and after a change, operations teams can spot newly introduced spans, increases or decreases in downstream calls, shifts in database wait times, emerging errors, and changes in service-to-service relationships. Comparisons are most meaningful when both traces represent the same type of operation, similar load conditions, and clear application version metadata.

In Jaeger v2, applications emit spans via OpenTelemetry/OTLP, the Collector pipeline processes and writes them to storage, and Jaeger Query serves traces for analysis. The Jaeger UI makes it easy to search and open individual traces, yet analysts still need controlled sample selection. One pre-change trace and one post-change trace having different durations do not by themselves prove the new release is faster or slower. You must compare service, operation, input characteristics, load, sampling, span structure, and relevant dependencies.

## 1. Purpose and Scope of the Comparison

Before opening traces, define the question you need to answer. For example:

- Did a cache change reduce database call counts and database wait time?
- Did an API call refactor reduce client span count or retry attempts?
- Did a refactoring add extra service calls or lengthen the critical path?
- Did the new version increase errors, timeouts, or spans with status ERROR?
- Did a configuration change alter sampling, propagation, or trace completeness?

Each question requires a clear unit of comparison, typically the same service and operation. If a change affects only `POST /orders`, do not compare against a `GET /health` trace. If a change is enabled only for a specific tenant or request type, select traces matching that exact condition.

A sound comparison separates three layers:

1. **Application behavior:** which spans are emitted, call order, call counts, status, and attributes.
2. **Performance:** end-to-end duration, individual span durations, wait intervals, and degree of parallelism.
3. **Data reliability:** sampling, missing spans, Resource attributes, and instrumentation differences.

Jaeger displays trace data that was successfully emitted and stored. If the new version changes sampling or instrumentation, the visible trace set can look different even if application behavior did not change. Always verify data reliability before interpreting results.

## 2. Preparing Version Labels to Distinguish Traces

The simplest way to distinguish pre- and post-rollout traces is attaching version metadata to Resource attributes. Common attributes include:

| Attribute | Example | Purpose |
|---|---|---|
| `service.name` | `checkout` | Identify the service |
| `service.version` | `2.7.0` or `2.8.0` | Distinguish application versions |
| `deployment.environment.name` | `staging`, `production` | Distinguish environments |
| `service.namespace` | `commerce` | Group services by domain |
| `k8s.namespace.name` | `commerce-prod` | Identify Kubernetes namespace |
| `k8s.pod.name` | `checkout-7d9c...` | Support instance isolation |

Keep `service.name` stable across versions of the same service; use `service.version` to represent the release version. Changing `service.name` on every rollout fragments service lists and dependency graphs into separate logical services, making comparisons difficult.

Example of configuring Resource attributes in an OpenTelemetry application:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_RESOURCE_ATTRIBUTES=service.version=2.8.0,deployment.environment.name=production,service.namespace=commerce
```

In Kubernetes, the version value can come from the image tag or release metadata. Ensure all replicas in the same rollout report the same `service.version`. If a Deployment runs two versions concurrently during a rolling update, each trace carries the version of the specific pod that handled that request.

Do not treat `service.version` as a substitute for authenticated identity. Resource attributes are telemetry supplied by the application or Collector; they aid analysis and are not an authorization mechanism. If a gateway relies on version for routing or access control, verify metadata provenance per your security design.

## 3. Selecting Representative Traces Before and After Changes

Representative traces must reflect the same request class and comparable context. Do not automatically pick the fastest or slowest trace. Extreme traces may stem from unusual payloads, cache misses, retries, or transient glitches.

Select multiple sample groups:

- **Traces near the median:** reflect typical behavior for the request group.
- **Traces near p95 or the slow tail:** show how the change impacts slower requests.
- **Error traces:** when the change targets reliability or exception handling.
- **Traces sharing business conditions:** same route, operation type, data cohort, or dependency.

Example sample set:

| Group | Before change | After change | Purpose |
|---|---|---|---|
| Typical request | Trace near median for version 2.7.0 | Trace near median for version 2.8.0 | Compare typical behavior |
| Slow request | Trace near p95 for version 2.7.0 | Trace near p95 for version 2.8.0 | Compare latency tail |
| Error request | Corresponding error trace in 2.7.0 | Matching error trace in 2.8.0 | Compare error handling |
| Cache miss request | Cache miss trace before rollout | Same condition trace after rollout | Evaluate cache changes |

A single trace per version is only an illustrative case. Review multiple traces and aggregated metrics to avoid mistaking random variance for code impact.

### Pairing Conditions

When choosing two traces, verify:

- Same `service.name` and operation.
- Same deployment environment.
- Same request type or input cohort.
- Same cache state if caching strongly alters the code path.
- Same set of dependencies and relevant configuration.
- No major differences in load, retries, or infrastructure incidents.
- Complete spans across the steps being compared.

If two traces with matching conditions cannot be found, note that difference explicitly in your analysis. Never force a comparison between fundamentally different requests just to form a pair.

## 4. Finding Traces of Both Versions in the Jaeger UI

A typical search workflow:

1. Select the target service, e.g., `checkout`.
2. Select the operation to inspect, e.g., `POST /orders`.
3. Set the time window prior to rollout and find a trace for the old version.
4. Open trace details and record trace ID, version, duration, and key spans.
5. Switch to the post-rollout time window, keeping the same service and operation.
6. Filter or inspect the Resource attribute `service.version` to pick a trace from the new version.
7. Select a trace with conditions equivalent to the baseline sample.
8. Open both traces in separate tabs or record comparison fields side by side.

Direct searchability by Resource attributes depends on Jaeger UI version, Query API, and storage backend. An attribute may appear in trace details even if the backend does not support querying by it. If you cannot filter directly by `service.version`, open traces to inspect Resource, or use tags/filters supported by your backend.

Keep search parameters consistent between both phases. If the pre-rollout trace was searched over 10 minutes while the post-rollout trace used a 2-hour window, sample populations may differ by load and time of day. Record lookback, operation, tag filters, duration filters, and result limits.

If a rolling update runs both versions concurrently, you can query both version cohorts inside the same time window. That reduces time-of-day load variance, though you still must verify request mix and traffic distribution across replicas.

## 5. Comparing Total Duration and Critical Path

Start with the duration of the root/server span or overall trace. Duration reflects end-to-end time in the trace; do not sum all span durations since child spans may run in parallel or be nested.

Next, identify the critical path: the sequence of operations and waits governing when the request finishes. In the waterfall, the longest individual span is not always the sole factor; a child span might run in parallel with another branch and not determine the request completion timestamp.

Example:

| Metric | Before 2.7.0 | After 2.8.0 | Observation |
|---|---:|---:|---|
| Root span duration | 920 ms | 610 ms | Overall time decreased |
| Database span | 420 ms | 180 ms | Potentially linked to query optimization |
| Payment client span | 260 ms | 250 ms | Nearly unchanged |
| Inventory call count | 3 | 1 | Possibly eliminated redundant calls |
| Retry count | 1 | 0 | Verify via attributes or logs |

These numbers illustrate how to record observations. In real analysis, pull durations and attributes from specific traces and inspect multiple samples. If root span time drops while the database span stays flat, the improvement may lie in logic before or after the database. If one span shrinks while overall request time stays unchanged, that branch likely runs in parallel off the critical path.

Do not infer overall system performance from a single trace pair. Use traces to understand mechanics, then inspect latency histograms or metrics over larger request volumes. Percentiles p50, p95, and p99 evaluate distributions before and after changes under comparable load and measurement conditions.

## 6. Comparing the Span Tree and Dependency Call Order

Open trace details and compare the span tree tier by tier:

- Root/server span: inbound request handling and completion.
- Internal spans: business logic or computation steps.
- Client spans: HTTP, RPC, database, or messaging calls.
- Downstream server spans: corresponding request handling in called services.
- Events and links: exceptions, retries, messages, or asynchronous relationships.

A useful comparison checklist table:

| Question | Before trace | After trace |
|---|---|---|
| Are there new or missing spans? | Note name and expected reason | Note name and expected reason |
| Number of dependency calls | Corresponding client span count | Corresponding client span count |
| Call ordering | Sequential or parallel | Sequential or parallel |
| Are there retries? | Count and indicators | Count and indicators |
| Are there exceptions / status ERROR? | Relevant span and event | Relevant span and event |
| Parent-child structure | Parent span ID and trace ID | Parent span ID and trace ID |

If the new version replaces a synchronous call with asynchronous processing, the span tree can change markedly. A new span is not necessarily a regression; it may reflect richer instrumentation. Separate changes in application behavior from changes in instrumentation granularity.

If a span branch disappears, check whether code removed the call, instrumentation changed, context propagation broke, or sampling/filtering dropped the data. Never conclude the application stopped calling a dependency solely because the span is absent from the trace.

## 7. Comparing Attributes, Status, and Errors

Span attributes explain request specifics: HTTP method, route, response status, database operation, retry count, cache hit/miss, or business category. When comparing before/after, pick a meaningful attribute set and verify key names, data types, and values.

Example:

| Attribute | Before change | After change | Question |
|---|---|---|---|
| `http.response.status_code` | `200` | `200` | Did HTTP outcome remain intact? |
| `app.cache.result` | `miss` | `hit` | Did caching behave as intended? |
| `app.retry.count` | `1` | `0` | Did retries drop? |
| `db.operation.name` | `SELECT` | `SELECT` | Did query type change? |
| `error.type` | Absent | `TimeoutError` | Did a new error appear? |

The `app.*` keys in the table are illustrative custom attributes; the application must instrument them consistently. Not every Jaeger version or storage backend indexes all attributes for search. You may need to open spans directly to read details.

Inspect span status and exception events. A span with status ERROR flags failure on that specific operation; the root span can still succeed if the application handles the error and returns a valid response. Conversely, an HTTP 200 response does not guarantee all downstream operations succeeded from a business perspective. Read status, exception events, and relevant business attributes together.

Do not place tokens, cookies, passwords, or personal data in comparison tables. When sharing trace IDs or screenshots of trace details, follow access policies and redact sensitive data.

## 8. Identifying Differences Caused by Sampling and Instrumentation

Pre- and post-change traces are only comparable if you know how data was collected. A release might simultaneously change SDK versions, samplers, or Collector pipelines. When that happens, trace volume and span structure can shift due to observability changes rather than business code changes.

Items to verify:

- Does SDK head sampling use the same rate and sampler type?
- Does Collector tail sampling use the same policies, `decision_wait`, and limits?
- Did a new filter processor drop a class of spans or attributes?
- Was the Java Agent or SDK instrumentation upgraded?
- Did propagators change such that some services start new traces instead of joining existing ones?
- Did storage or Query change result limits or indexing?

If the new version retains more error traces due to a tail sampling policy change, the fraction of error traces in the UI may rise even if the real error rate is flat. If the SDK lowers head sampling rate, visible trace counts drop. Thus, comparing trace counts in the UI is no substitute for request count, error rate, and latency metrics.

When updating instrumentation, record agent/SDK versions and exporter config as part of the rollout. When possible, deploy code changes and sampling changes separately so you know what caused any observed differences.

## 9. Example: Evaluating a Cache Optimization Change

Suppose version `2.8.0` updates caching logic in the checkout service. The goal is reducing database queries during order creation requests.

Before rollout, a representative trace has these spans:

```text
checkout POST /orders       920 ms
├── validate-order           40 ms
├── cache lookup             15 ms  (miss)
├── database SELECT         420 ms
├── payment request         260 ms
└── inventory request       180 ms
```

After rollout, an equivalent trace looks like:

```text
checkout POST /orders       610 ms
├── validate-order           38 ms
├── cache lookup              8 ms  (hit)
├── payment request         250 ms
└── inventory request       175 ms
```

In this example, the `database SELECT` branch no longer appears in the post-rollout trace because of a cache hit. Still, one trace does not prove every request hits cache. Inspect multiple traces of the same request class, verify cache attributes, and cross-check cache hit rates and database latency via metrics.

A sound trace-level conclusion is: for this sample request, the post-change path omits the `database SELECT` span, cache recorded a hit, and root duration is lower. System-wide conclusions require corroborating evidence from multiple traces and before/after metrics under comparable load.

If slower traces appear after rollout, inspect cache misses, cold starts, invalidations, or lock contention. A caching change can speed up typical requests while adding latency to another subset of requests. Analyze both the median and the slow tail so edge-case regressions are not missed.

## 10. Tabulating Findings and Separating Evidence from Hypotheses

After reviewing representative traces, document findings in a consistent table:

| Item | Before change | After change | Confidence level |
|---|---|---|---|
| Service/version | `checkout / 2.7.0` | `checkout / 2.8.0` | Observed metadata |
| Operation | `POST /orders` | `POST /orders` | Matching operation |
| Root duration | 920 ms | 610 ms | Observed on sample |
| Database calls | 1 span | 0 spans | Confirm with cache/metrics |
| Retry | 1 | 0 | Observed if attribute instrumented |
| Error status | None | None | Sample traces only |
| Sampling/config | State policy explicitly | State policy explicitly | Comparison condition |

Separate three categories of information:

- **Observation:** data read directly from the trace, such as duration, span name, status, or attributes.
- **Hypothesis:** plausible explanation, such as a cache hit eliminating the database query.
- **Confirmation:** corroborating evidence from metrics, logs, profiles, databases, or load tests.

Do not write "the new version is 34% faster" based on one pair of traces. Instead write "the sample trace dropped from 920 ms to 610 ms," and state clearly that latency distributions across many requests must be checked. When citing aggregated metrics, document time range, request count, percentiles, and load conditions.

## 11. Diagnosing When Two Traces Cannot Be Compared

| Issue | Possible cause | What to check |
|---|---|---|
| Cannot find traces for new version | Resource version missing, wrong service, or rollout received no traffic | Check Resource attributes and rollout timing |
| Trace ID differs across two services | Context propagation broken or format changed | Check `traceparent`, B3, and propagators |
| Span tree differs sharply despite minor code change | SDK/agent instrumentation changed or spans filtered | Compare instrumentation versions and pipeline |
| New version has fewer traces | Head sampling, tail sampling, or traffic dropped | Check sampling config and request count metrics |
| Wide duration gap | Different request inputs, cache state, load, or dependencies | Match samples by condition and check metrics |
| Downstream spans missing | Downstream uninstrumented, sampled, or export error | Check Collector, propagation, and storage |
| Attribute not searchable | Storage does not index field or type changed | Open trace detail and verify query support |
| New trace shows different service name | `service.name` changed per version or config | Standardize service name; use `service.version` to differentiate |

If two comparable traces cannot be found, document why and pick another comparison method, such as grouping traces by operation and version within the same time window. Never force a pair by ignoring differences in request shape or load.

## 12. Comparison Workflow During a Rollout

A practical workflow to apply on every release:

1. **Before rollout:** confirm `service.name`, `service.version`, environment, and sampling policy are recorded in traces.
2. **Select baseline:** find traces for critical operations on the current version; save trace IDs and search criteria.
3. **Deploy new version:** record rollout timestamp, image/version, and traffic scope.
4. **Wait for steady state:** ensure the new version has handled representative traffic, avoiding traces while pods are restart-looping.
5. **Select candidate:** locate traces for the same service/operation and matching conditions on the new version.
6. **Compare root spans:** note Duration, status, and end-to-end timing.
7. **Compare span trees:** check added/removed spans, call counts, ordering, parallelism, retries, and dependencies.
8. **Compare attributes/events:** check cache outcomes, response codes, exceptions, and metadata.
9. **Correlate metrics/logs:** verify changes across a larger request population and rule out infrastructure fluctuations.
10. **Decide:** proceed with rollout, monitor longer, or roll back according to predefined criteria.

For canary rollouts, you can compare canary and stable traces within the same time window. Still, verify that traffic routing and input distributions are equivalent. Canary may receive a different subset of requests than stable due to routing rules or feature flags.

Define evaluation criteria prior to deployment, such as p95 latency staying within bounds, error rate not increasing, and database call counts not growing unexpectedly. Traces explain the mechanics behind those numbers; metrics remain the proper basis for evaluating traffic-wide trends.

## 13. Pre-Conclusion Checklist for Application Changes

- Both traces share the same service, operation, and environment.
- `service.version` distinguishes the releases.
- Request conditions, cache state, input data, and dependencies are comparable.
- Time windows and search filters are documented.
- Sampling policy and instrumentation did not change outside known scope.
- Root duration is compared separately from child span durations.
- Span tree, call counts, ordering, and critical path have been inspected.
- Status, exceptions, retries, and key attributes have been compared.
- Missing traces/spans were checked for propagation, sampling, and export issues.
- Conclusions separate observations, hypotheses, and confirming evidence.
- Metrics/logs verified outcomes across a sufficient volume of requests.
- Criteria to continue rollout or roll back were defined upfront.

Comparing traces before and after changes clarifies how the application altered request paths, wait times, and dependency interactions. Selecting equivalent traces, distinguishing releases via Resource attributes, reading the root span alongside the span tree, and checking sampling make comparisons dependable. Jaeger v2 offers request-level visibility; combining it with metrics and logs enables confident assessment of a release's impact across the system.
