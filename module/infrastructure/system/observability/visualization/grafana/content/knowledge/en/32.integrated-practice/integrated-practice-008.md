# Linking Metrics, Exemplars, and Traces to Investigate Rising Latency

## Goal and Real-World Scenario

One afternoon, the `checkout-api` dashboard shows p95 latency jumping from roughly 180 ms to nearly 1.4 seconds. Error rate remains low, request rate has not dropped, and CPU and memory are still below alert thresholds. On-call knows the service is slow, yet does not know which requests are slow, which span is stalled, or which dependency is stretching processing time.

Looking only at metrics tells the team **latency rose and when it rose**, but cannot isolate an individual request. Opening Tempo directly forces manual hunting across massive trace volumes. **Exemplars** bridge that gap: a metric sample can attach an observed example—typically carrying a Trace ID—so on-call jumps straight from a metric chart to a related trace.

This lab walks through an integrated investigation workflow:

1. Use metrics to detect elevated latency, identifying the service and time window.
2. Use histograms and percentiles to understand the latency distribution.
3. Use an exemplar to locate a representative trace linked to a metric sample.
4. Open the trace in Tempo to pinpoint slow spans and dependencies.
5. Cross-check logs, deployment annotations, and auxiliary metrics to validate root cause.
6. Record evidence, sampling caveats, and post-remediation verification.

This lesson belongs to the **Integrated Practice** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The module uses Grafana to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; learners practice Explore, panels, variables, transformations, signal correlation, permissions, and provisioning to analyze incidents.

### Expected Outcomes

After this lesson, you can:

- Design a latency dashboard covering request rate, error rate, p50/p95/p99, and histogram distributions.
- Explain histogram buckets, `histogram_quantile`, and the limitations of percentiles.
- Describe what an exemplar is, how it differs from regular metric labels, and why Trace IDs must never become time-series labels.
- Inspect instrumentation, trace context propagation, exemplar generation, scraping/export, and storage.
- Configure a Grafana Prometheus data source to recognize Trace ID labels and link to Tempo.
- Enable/inspect exemplar markers on appropriate panels, pick a marker, and open its trace.
- Investigate slow spans, critical paths, downstream calls, retries, queueing, and database operations.
- Use logs, annotations, and metrics to confirm or refute hypotheses.
- Distinguish missing traces from unexecuted requests; understand sampling, retention, and ingestion delay.
- Test the metric → exemplar → trace flow with test traffic and a Viewer identity.
- Archive evidence and write reproducible conclusions.

> **Core principle:** Metrics show trends and impact magnitude; an exemplar provides a link to a sample trace; the trace reveals the span path and timings within that request. One exemplar does not prove every request has a trace, and one single trace does not represent the entire latency distribution.

---

## 1. Big Picture: Metric → Exemplar → Trace

### 1.1. Three Signals Answer Three Questions

| Signal | Primary Question | Example |
| --- | --- | --- |
| Metrics | How severe is the phenomenon, when, and over what scope? | p95 latency, requests/s, 5xx rate |
| Exemplars | Is there an observed example attached to this metric sample? | Trace ID of a high-latency request |
| Traces | Which services/spans did that request traverse and where was time spent? | checkout-api → payment-api → PostgreSQL |

Metrics excel at aggregation, stable query cost, dashboards, and alerting. Traces excel at per-request, per-span, and dependency detail. Exemplars link both worlds through a contextualized sample.

### 1.2. Reference Data Flow

~~~mermaid
flowchart LR
    APP[Application instrumentation] --> MET[Metrics SDK / Prometheus client]
    APP --> TRACE[Tracing SDK]
    MET --> EXP[Histogram samples + exemplars]
    TRACE --> OTLP[OTel Collector / trace exporter]
    EXP --> PROM[(Prometheus)]
    OTLP --> TEMPO[(Tempo)]
    PROM --> GRAF[Grafana]
    TEMPO --> GRAF
    GRAF --> DASH[Latency dashboard]
    DASH --> CLICK[Select exemplar marker]
    CLICK --> TRACEVIEW[Open related trace]
~~~

Real pipelines may use OpenTelemetry SDKs, Prometheus clients, OpenTelemetry Collectors, remote write, or compatible backends. Component names matter less than ensuring **the Trace ID inside an exemplar points to a stored, queryable trace in the target backend**.

### 1.3. What Is an Exemplar?

An exemplar is an observation sample attached to a metric sample alongside supplementary labels/context. For latency troubleshooting, an exemplar typically includes:
- Trace ID to look up the request trace.
- Possibly a span ID or extra attributes depending on instrumentation/exporter.
- Timestamp/value of the exemplar.
- Association with the metric series/bucket it was recorded on.

Illustrative example:

~~~text
metric:
  http_request_duration_seconds_bucket{
    service_name="checkout-api",
    le="1"
  }

exemplar:
  trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
  observed_value=0.83
~~~

This is a logical depiction, not the exact storage wire format of every exporter. The label name may be `trace_id`, `traceID`, or another identifier; Grafana's mapping must match the exact stored label name.

### 1.4. Exemplars Are Not Regular Time-Series Labels

Never attach `trace_id` as a label on metric time series per request. Doing so explodes cardinality:
- Every request creates a new Trace ID.
- Every label combination creates a separate time series.
- TSDB index and storage grow rapidly.
- Queries and retention become prohibitively expensive.

Exemplars store selected samples attached to metric observations without turning every Trace ID into a regular time-series dimension. Keep metric labels bounded—such as service, environment, route template, status class, and region—while Trace IDs travel via exemplars and trace context.

### 1.5. Why Is an Exemplar Not "the p95 Percentile Request"?

p95 is an aggregate statistic over a distribution of requests in a time window. An exemplar is one or more observations selected by instrumentation/SDK/backend sampling mechanisms. A trace attached to an exemplar may be very slow and insightful to inspect, yet it is not necessarily the exact request sitting at p95 or representative of that exact quantile.

Accurate phrasing:
- "Metric p95 increased during this interval."
- "An exemplar provides a sample trace in a high-latency metric bucket."
- "This sample trace shows the database span accounts for most elapsed time."
- "More samples and backend metrics are needed to confirm how widespread this cause is."

Never claim: "This is the exact p95 request" unless the system explicitly proves it.

---

## 2. Lab Scenario and Reference Architecture

### 2.1. Sample Application

Simulated system components:
- `frontend`: receives user requests.
- `checkout-api`: orchestrates checkout and calls payment.
- `payment-api`: handles authorization/payment.
- PostgreSQL: stores orders/payments.
- Prometheus: stores metrics and exemplars.
- Tempo: stores traces.
- Loki: stores logs.
- Grafana: dashboards, Explore, and signal linking.

Failure injection scenario: `payment-api` database queries slow down due to an index change or connection pool saturation. `checkout-api` blocks waiting downstream, pushing overall p95 upward.

### 2.2. Signals Architecture

~~~mermaid
flowchart TB
    U[User / Load generator] --> FE[frontend]
    FE --> CO[checkout-api]
    CO --> PA[payment-api]
    PA --> DB[(PostgreSQL)]
    FE --> OTEL[OpenTelemetry SDK / Collector]
    CO --> OTEL
    PA --> OTEL
    OTEL --> TEMPO[(Tempo traces)]
    OTEL --> LOGPIPE[Log pipeline]
    LOGPIPE --> LOKI[(Loki logs)]
    FE --> PM[Prometheus scrape/export]
    CO --> PM
    PA --> PM
    PM --> PROM[(Prometheus metrics + exemplars)]
    PROM --> G[Grafana]
    TEMPO --> G
    LOKI --> G
~~~

Simplified diagram. In practice, metrics and traces may both route through a Collector or export separately; logs may flow via a separate agent/collector. Always verify exact paths in your real environment.

### 2.3. Prerequisites

Before starting the lab:
- A test/staging Grafana instance with Edit dashboard permission.
- Prometheus or a compatible backend with exemplar support enabled.
- A working Tempo data source with trace query permissions.
- Application latency histogram metrics.
- Instrumentation emitting exemplars containing Trace IDs.
- Trace context propagation working across services.
- Grafana Prometheus data source configured with an exemplar destination.
- Test traffic generating stored traces.
- System clocks and telemetry timestamps sufficiently synchronized.
- Data free of secrets/PII or properly sanitized.

If any prerequisite is missing, complete standalone metrics/traces dashboard parts while noting that end-to-end exemplar verification is blocked.

### 2.4. Lab Scope and Safety

Generate load and change configurations only in authorized environments. Use test services/tenants—never inject artificial load on production. Never disable sampling, increase cardinality, or amplify backend load without owner approval.

---

## 3. Standardizing Metrics and Trace Context

### 3.1. Latency Metrics Should Use Histograms

Histograms store buckets/counts describing observation distributions. Classic Prometheus histograms typically emit:
- `http_request_duration_seconds_bucket` with label `le`.
- `http_request_duration_seconds_sum`.
- `http_request_duration_seconds_count`.

Example buckets:

| Bucket `le` | Cumulative Observations |
| --- | ---: |
| 0.1 | 1200 |
| 0.25 | 2200 |
| 0.5 | 2900 |
| 1 | 3200 |
| +Inf | 3300 |

Values are illustrative. Buckets are **cumulative**: bucket `le="0.5"` includes all observations less than or equal to 0.5 seconds, not solely those between 0.25 and 0.5 seconds.

### 3.2. Choosing Diagnostically Useful Labels

A latency histogram may include:
- `service_name`
- `environment`
- `http_route` or route template
- `http_method`
- `status_class`
- `region`

Avoid high-cardinality labels such as:
- `trace_id`
- `span_id`
- `user_id`
- `order_id`
- URL paths containing dynamic IDs
- request IDs

Trace IDs belong in exemplars/traces, not regular time-series labels.

### 3.3. Trace Context Propagation

For exemplars to resolve to valid traces:
1. SDK starts a span and Trace ID for the request.
2. Context propagates between services via W3C Trace Context or a compatible mechanism.
3. Metric instrumentation records the observation within active trace context.
4. Exemplar reservoir/filter selects an observation and attaches trace context.
5. Trace exporter ships spans to Tempo.
6. Metrics exporter/scrape path preserves exemplars.
7. Grafana reads Trace ID and builds the Tempo link.

If context drops at any hop, traces fragment or exemplars lack matching Trace IDs.

### 3.4. W3C Trace Context

HTTP requests commonly carry context in the W3C `traceparent` header, encoding trace ID, parent span ID, and trace flags. Avoid hand-rolling `traceparent` in application code when SDKs manage context automatically.

Verify:
- Inbound instrumentation starts spans.
- Outbound HTTP/gRPC clients inject context.
- Downstream servers extract context.
- Async jobs/queues propagate context appropriately.
- Never log or expose raw headers containing sensitive data.

### 3.5. How Sampling Affects Things

Sampling decides which traces get exported/stored. An exemplar may hold a Trace ID whose trace cannot be found if:
- The trace was dropped by sampling policy.
- Parent-based sampling did not keep that trace.
- Collector/exporter dropped spans.
- Tempo ingestion/retention lacks or expired the data.
- The Trace ID in the exemplar mismatches actual trace context.

Exemplar generation and trace sampling must be designed together. Depending on SDK/implementation, exemplar filters/reservoirs may prioritize sampled traces or behave differently. Verify SDK and pipeline behavior; never assume every exemplar resolves to a complete trace.

---

## 4. Verifying Instrumentation Emits Exemplars

### 4.1. Identify the Metric Source

Before touching Grafana, verify:
- Which histogram metric measures HTTP server duration?
- Is it produced by a Prometheus client library or OpenTelemetry SDK?
- Does the exporter support exemplars?
- What is the exemplar label name?
- Are exemplars recorded while an active span exists?
- What is the active trace sampling policy?

Grafana cannot invent exemplars if the application/exporter never emits them.

### 4.2. OpenTelemetry Metrics

In OpenTelemetry, SDKs attach exemplars to metric measurements based on active trace context and configured exemplar filters/reservoirs. Exact behavior depends on language, SDK version, exporter, and configuration.

Verify:
- Histogram instrument created with accurate unit.
- Measurements recorded inside valid active span context.
- Exemplar filter retains sampled trace contexts as intended.
- Exporter/Collector forwards exemplars.
- Backend ingests and stores exemplars.

### 4.3. Prometheus Client / Instrumentation

In Prometheus client libraries, exemplar APIs and support depend on language and client version. Never copy one language's API verbatim into another runtime. Read docs for your exact client and send a traced test request.

### 4.4. Never Turn Trace ID into a Metric Label

Anti-pattern example:

~~~text
http_request_duration_seconds{
  service_name="checkout-api",
  trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

This is a regular series label, potentially spinning up a new series for every trace. The proper design keeps stable metric series while attaching exemplar metadata to observations/samples per backend format.

### 4.5. Verify Exemplar Data at the Source

Before opening Grafana:
- Query/inspect the histogram metric.
- Use Prometheus/backend exemplar APIs or tools to confirm exemplars are stored in the time range.
- Verify the exemplar carries a Trace ID label.
- Confirm that Trace ID exists in Tempo.
- Compare exemplar timestamp with span start time.
- Record backend/version/retention details for reproducibility.

If the backend stores zero exemplars, fix pipeline/storage before debugging Grafana visualizations.

---

## 5. Prometheus: Histograms, Percentiles, and Exemplar Queries

### 5.1. Querying p95 from a Classic Histogram

Illustrative PromQL for classic histograms:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name) (
    rate(http_request_duration_seconds_bucket{
      service_name="checkout-api",
      environment="production"
    }[5m])
  )
)
~~~

The query:
- Computes bucket counter rates.
- Aggregates by `le` and `service_name`.
- Estimates the 0.95 quantile from the bucket distribution.

Ensure actual metrics match these names/labels and buckets. For native histograms, syntax/behavior differs per Prometheus/backend documentation.

### 5.2. p50, p95, p99

Build quantile series:

~~~promql
histogram_quantile(0.50, sum by (le) (rate(http_request_duration_seconds_bucket{service_name="checkout-api"}[5m])))
~~~

~~~promql
histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{service_name="checkout-api"}[5m])))
~~~

~~~promql
histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket{service_name="checkout-api"}[5m])))
~~~

Never interpret p99 as the latency of one single request; it is a percentile estimate across the selected window and population.

### 5.3. Request Rate and Error Rate

Request rate:

~~~promql
sum by (service_name) (
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production"
  }[5m])
)
~~~

5xx rate:

~~~promql
sum by (service_name) (
  rate(http_requests_total{
    service_name="checkout-api",
    environment="production",
    status_class="5xx"
  }[5m])
)
~~~

Error ratio requires matching scope and a valid denominator:

~~~promql
sum(rate(http_requests_total{service_name="checkout-api",status_class="5xx"}[5m]))
/
sum(rate(http_requests_total{service_name="checkout-api"}[5m]))
~~~

When denominator is zero or series are missing, output may be empty/NaN/Inf depending on data. Never force `0% healthy` without verifying telemetry coverage.

### 5.4. Exemplars Require Querying Appropriate Series

Crucial point: a p95 panel running `histogram_quantile(...)` is an aggregate expression. Exemplars attach to source observations/bucket series, and are not automatically preserved as markers across arbitrary aggregate functions.

To display exemplar markers, create a dedicated Time series panel querying metric series carrying exemplars, such as a histogram bucket selector:

~~~promql
http_request_duration_seconds_bucket{
  service_name="checkout-api",
  environment="production",
  le="+Inf"
}
~~~

The exact selector depends on how instrumentation attaches exemplars. In many implementations, exemplars attach to their corresponding histogram bucket observation; the selector must target series holding exemplars. Never assume `le="+Inf"` is the sole series holding exemplars across all implementations; verify via raw metrics and backend exemplar APIs.

Some backends/plugins query exemplars differently. Follow your active version's configuration and query model.

### 5.5. Why Use Two Panels?

| Panel | Query | Purpose |
| --- | --- | --- |
| Latency percentiles | `histogram_quantile(...)` | Track p50/p95/p99 over time |
| Histogram / exemplar source | Bucket series holding exemplars | Render exemplar markers and open traces |

Splitting panels reinforces that p95 is a statistic while exemplars are observation samples. Place them side by side sharing time range and variables for easy visual correlation.

### 5.6. Rate Window and Scrape Interval

Pick a window aligned with scrape interval and dashboard goals:
- Too short causes noise or missing samples.
- Too long delays visibility when incidents start.
- Too coarse a step skips spikes.
- Too fine a step burdens queries.
- Histogram p95 accuracy depends on bucket layout and traffic volume.

Document the window in panel titles/descriptions or query docs. When comparing p95 against an exemplar trace duration, keep differing statistical windows and timestamps in mind.

---

## 6. Configuring Prometheus Datasource and Exemplar Destination in Grafana

### 6.1. Verify the Datasource First

In Grafana:
1. Open Connections / Data sources per your version's navigation.
2. Select your lab Prometheus data source.
3. Verify backend URL, UID, authentication, and tenant.
4. Click Save & test or equivalent test action.
5. Confirm regular metric queries work.
6. Confirm Grafana version and data source plugin support the exemplar workflow.

Do not configure Tempo links before Prometheus queries succeed.

### 6.2. Declare the Exemplar Destination

In Prometheus data source settings, locate the **Exemplars** or exemplar trace destinations section for your version. Configure:
- Label name carrying Trace ID in exemplars.
- Destination type: internal link to Tempo data source or approved link.
- Target Tempo data source.
- URL/field mapping if using URL labels.
- Display options available in your version.

Conceptual example:

| Property | Illustrative Value |
| --- | --- |
| Exemplar label | `trace_id` |
| Destination | Internal Tempo datasource |
| Datasource | `tempo-main` |
| Query target | Trace ID from exemplar |

UI/JSON field names and internal/external link options evolve across Grafana versions. Never copy config blindly from a different version without checking current schema.

### 6.3. Label Mapping Must Match Real Data

If exemplars store `traceID` while Grafana maps `trace_id`, markers may appear yet clicks fail to open the trace. Conversely, mapping the wrong label builds empty URLs or invalid IDs.

Before saving:
- Inspect real exemplars in Prometheus/backend.
- Copy the exact case-sensitive label name.
- Verify values match valid Trace ID formats.
- Verify the Tempo data source UID.
- Never map a label that could hold tokens/PII as a URL destination.

### 6.4. Internal Link vs. External Link

**Internal links** to a Tempo data source keep users inside Grafana using configured permissions and data sources. This is usually preferred when Tempo is managed inside the same Grafana instance.

**External links** point to an external trace UI or URL. When using them:
- URLs must be controlled and free of secrets.
- Trace IDs must be properly URL-encoded.
- Destinations must enforce authentication per policy.
- Viewers must hold permissions in the target system.
- Never construct arbitrary links from untrusted fields.

### 6.5. Verify Tempo Datasource Permissions

A Viewer may open a dashboard yet lack permission to query Tempo. Check:
- Dashboard/folder permissions.
- Datasource permissions/RBAC if supported by your edition.
- Tenant headers or data source scope.
- Viewer Explore/trace detail access.
- Link targets the right Tempo data source.

Never embed Admin credentials in URLs to make exemplar links work.

---

## 7. Building the Latency Investigation Dashboard

### 7.1. Layout Driven by Operational Questions

A lab dashboard should include these sections:

| Section | Panels | Question |
| --- | --- | --- |
| Overview | Request rate, error ratio, p95/p99 | Incident scope and severity? |
| Latency detail | p50/p95/p99, histogram | How is latency distribution shifting? |
| Exemplars | Histogram bucket/time series with markers | Are sample requests available for drill-down? |
| Dependency | Downstream latency/errors | Which dependency looks abnormal? |
| Logs | Error logs by service/time | Are matching messages or exceptions logged? |
| Deployments | Annotations | Did a release/config change occur simultaneously? |

Do not cram all raw logs and traces onto the overview. Overview dashboards link into detailed investigation views.

### 7.2. Variables

Useful variables:
- `$environment`
- `$service`
- `$region`
- `$cluster` if applicable

Design practices:
- Default to a specific environment rather than All if All broadens queries excessively.
- Align variable semantics across Prometheus, Loki, and Tempo.
- Verify multi-value/All interpolation.
- Avoid variables backed by ultra-high-cardinality labels.
- Variables filter UI queries only; backend/data source/tenant policies must enforce access control.

### 7.3. Panel 1 — Request Rate

Query rate by service/environment to see if traffic changed alongside latency. If latency spikes simultaneously with a traffic surge, capacity/load saturation is plausible; if request rate is flat, look for downstream saturation or code/config changes.

### 7.4. Panel 2 — Error Ratio

Divide 5xx rate by total request rate over the same scope and window. Show No data/Unknown when denominator or telemetry coverage is missing. Never convert empty vectors into healthy zeros.

### 7.5. Panel 3 — Latency Percentiles

Plot p50, p95, and p99 from histograms. Keep units consistent (seconds or milliseconds) with clear service/environment legends. If p50 holds steady while p95/p99 jump, the issue concentrates in tail latency or specific requests/dependencies.

### 7.6. Panel 4 — Histogram Distribution

Histograms show distribution shifts:
- Low buckets may grow normally.
- High buckets surging indicate many slow requests.
- Compare cumulative bucket rates under matching scope.
- Never sum cumulative buckets together as if they were disjoint intervals.

### 7.7. Panel 5 — Exemplar Markers

Build a Time series panel querying series holding exemplars in the backend. In the Prometheus query editor's query options/Exemplars section, enable exemplar display if available in your version.

Verify:
- Query returns expected metric series.
- Exemplar markers render across test traffic intervals.
- Marker timestamps align reasonably.
- Tooltips/markers display exemplar labels.
- Trace ID mapping targets the right Tempo destination.

The p95 panel and exemplar panel share the same time picker and variables, though you should never assume markers appear automatically on every aggregate query.

### 7.8. Panel 6 — Dependency Latency

If client metrics exist per dependency, display downstream service or database latency/errors. Otherwise, rely on traces to identify dependency spans rather than inventing high-cardinality metric labels.

### 7.9. Panel 7 — Logs and Annotations

- Logs panel filtered by service/environment and time range.
- Log lines include trace IDs where policy permits.
- Data links from logs to Tempo support secondary drill-down.
- Deployment/release annotations mark change milestones.
- Keep secrets and sensitive raw payloads off dashboards.

---

## 8. Clicking an Exemplar to Open a Trace

### 8.1. Verification Steps

1. Open the test dashboard with `service`/`environment` selected.
2. Pick a time range covering test traffic.
3. Observe p95/p99 and the exemplar panel.
4. Locate an exemplar marker in the elevated latency region.
5. Open the marker/tooltip as supported by your UI version.
6. Inspect Trace ID/labels.
7. Click the Tempo link or action.
8. Confirm trace detail opens the exact Trace ID.
9. Check trace timestamp is near the exemplar timestamp.
10. Verify matching service and operation.

Exact click/tooltip interactions vary across Grafana versions, panel visualizations, and data source plugins.

### 8.2. If No Markers Appear

Check in order:

1. Does the metric query return series in the time range?
2. Do the series have exemplars in the backend?
3. Is exemplar storage enabled and retaining data?
4. Do exporters/Collectors preserve exemplars?
5. Does the panel query target the right series/bucket?
6. Are exemplars enabled in query options?
7. Does your Grafana data source/plugin support them?
8. Does the time range span the exemplar timestamp?
9. Was there enough traffic/observations for the exemplar filter to select one?

Do not tweak Tempo links before confirming exemplars exist at the source.

### 8.3. If Markers Appear Yet Clicking Fails to Open Traces

Check:
- Does the exemplar label name match configuration?
- Is the Trace ID well-formed and untruncated?
- Is the Tempo data source UID right?
- Was the trace actually ingested/stored?
- Does the Trace ID belong to the active tenant?
- Does Viewer have query permission?
- Is the internal/external link mapping accurate?
- Does the link target require a time range parameter?

Markers can render even after a trace expires from retention or is dropped by sampling; a marker never guarantees permanent trace availability.

### 8.4. If the Trace Opens Yet Looks Mismatched to the Exemplar

Compare:
- Full Trace ID.
- Exemplar timestamp vs. trace start/end.
- Service/resource attributes.
- Clock skew.
- Trace IDs from another environment/tenant.
- Metric series labels and variables.

Do not assume correlation is broken merely because trace start time differs slightly from exemplar timestamp; exemplars record at observation time while traces span start-to-end durations.

### 8.5. Recording an Investigation Trail

Example evidence:

~~~text
Dashboard: checkout-latency
Environment: staging
Service: checkout-api
Time range: 14:00–14:30 UTC
Metric: p95 increased from baseline
Exemplar series: http_request_duration_seconds_bucket
Exemplar timestamp: 14:18:22 UTC
Exemplar trace_id: [redacted test trace ID]
Tempo trace: opened successfully
Slow span: payment-api / database query
Observed span duration: [measured value]
Related log: connection pool wait
Conclusion: hypothesis supported; verify with additional traces and DB metrics
~~~

This is a recording template; populate real lab measurements rather than illustrative placeholders.

---

## 9. Reading a Trace to Pinpoint Where Latency Grew

### 9.1. Traces and Spans

A trace captures one end-to-end request. A span captures one operation inside it:
- Server span receiving a request.
- Client span calling downstream.
- Downstream service server span.
- Database/client span.
- Internal work or queue processing.

Traces carry parent-child hierarchies and timestamps. Root span duration includes downstream wait time; never mechanically sum all span durations because spans nest and run in parallel.

### 9.2. Finding the Critical Path

In Tempo trace view:
1. Locate the root server span.
2. Scan the timeline and duration of each span.
3. Spot long spans lying on the critical execution path.
4. Check whether child spans overlap/run in parallel.
5. Notice gaps where no child span runs while the root span stays active.
6. Check for retries, queue waits, lock waits, and client-side timeouts.
7. Compare slow traces against normal traces for the same operation.

The critical path is the dependency chain dictating total completion time. A long parallel span off the critical path may not drive response latency.

### 9.3. Locating Downstream Latency

Trace example:
- `checkout-api` root: 1.45 s.
- `payment-api` client span: 1.30 s.
- `payment-api` server span: 1.26 s.
- Database query span: 1.05 s.
- Connection pool wait: 0.18 s.

Numbers are illustrative. When database spans dominate elapsed time, inspect DB query plans, locks, connection pools, network, and saturation. Look beyond span names to span attributes/events and backend metrics.

### 9.4. Comparing Slow Traces Against Normal Traces

Match on:
- Service/operation.
- Environment/region.
- Request class/route.
- Deployment version.
- Trace instrumentation.
- Sampling policy.

Look for differences in:
- Span durations.
- Child span counts.
- Retry counts.
- Sanitized database statements/operation names.
- Queue waits.
- HTTP statuses.
- Resource attributes.
- Exception events.

One sample trace is rarely enough; gather additional exemplars/traces from the same window and quantify fleet impact via metrics.

### 9.5. Do Not Confuse Span Duration with CPU Time

Span duration is wall-clock elapsed time from start to finish, including I/O waits, network, locks, scheduler delays, or downstream calls. It does not mean CPU time. To diagnose CPU saturation, check process/container CPU metrics and runtime profiling where available.

### 9.6. Inspecting Retries and Fan-Out

Requests slow down due to:
- Repeated retries.
- Wide fan-out across downstream services.
- One slowest parallel branch gating response.
- Timeouts/backoffs.
- Queue backlogs.
- Exhausted connection pools.

Traces reveal span structure; metrics for retry counts, queue depth, pool utilization, and dependency latency quantify frequency and overall impact.

---

## 10. Combining Logs to Validate Hypotheses

### 10.1. Logs Add Operational Context

When traces highlight slow database spans, search logs matching:
- Service.
- Environment/tenant.
- Time window.
- Trace ID or span ID if available.
- Request/operation class.

Logs may reveal connection pool wait or query timeouts. One log line does not prove frequency; verify against metric/log counts.

### 10.2. From Trace to Logs

In trace view:
- Check span attributes/events for trace ID and service context.
- Use data links or derived fields if configured.
- Preserve an appropriate time range.
- Query the Loki data source for the right tenant.
- Respect Viewer permissions.

If logs lack trace IDs, filter by service/time/operation instead, noting lower correlation precision.

### 10.3. From Logs to Trace

In Loki:
- Parse/extract `trace_id` if supported by schema.
- Build data links from the validated trace ID field.
- Target the exact Tempo data source.
- Encode URL parameters cleanly.
- Verify permissions and tenant.

Never build links via unchecked string concatenation from raw log bodies; rely on validated/encoded fields.

### 10.4. Logs Do Not Replace Traces

Logs record discrete events/exceptions without necessarily capturing full end-to-end timing. Traces expose where time waited even when zero error logs fire. Metrics quantify frequency. Use each signal for its strength.

---

## 11. Cross-Checking Deployment Annotations and System Changes

### 11.1. Overlay Annotations on the Same Time Range

When latency spikes right after a release:
- Inspect deploy annotations on the dashboard.
- Compare deploy timestamp against metric inflection.
- Check deployment version/resource attributes inside traces.
- Identify which service changed.
- Check concurrent config/feature flag updates.

Temporal correlation never proves causation by itself. Gather supporting evidence.

### 11.2. Formulating Falsifiable Hypotheses

Example hypothesis: "The new release slowed payment queries due to an index change."

Supporting evidence:
- Latency rose immediately post-release.
- Slow traces show elongated database spans.
- Query duration metrics rose.
- Logs show matching query plan/timeout signals.
- Trace/resource attributes confirm the new version.

Refuting evidence:
- Slow traces hit services that did not deploy.
- DB latency stayed flat.
- Latency rose before the release started.
- Bottleneck sits in queueing or network instead.

### 11.3. Separating Symptom, Location, and Root Cause

- Symptom: `checkout` p95 latency rose.
- Location: `payment-api`/database span elongated.
- Suspected cause: pool saturation or query plan regression.
- Root cause: confirmed only after DB metrics/logs/config/plans prove it and competing hypotheses are ruled out.

State confidence levels explicitly; never label something "root cause" from a single exemplar alone.

---

## 12. End-to-End Investigation Workflow for Latency Spikes

### 12.1. Step 1 — Confirm Symptom via Metrics

On the dashboard:
1. Select the specific environment/service.
2. Select a time range covering incident onset.
3. Compare p50, p95, and p99.
4. Check request rate and error ratio.
5. Check latency by route/region if available.
6. Note onset timestamp and magnitude vs. baseline.

Questions:
- Did only p99 move or p50/p95 as well?
- Did traffic surge simultaneously?
- Did error ratio rise too?
- Is one service/route/region affected or the whole fleet?
- Are metrics stale or missing series?

### 12.2. Step 2 — Locate Panels Carrying Exemplars

Open the histogram/exemplar panel:
- Confirm markers fall inside the time range.
- Inspect series labels.
- Record exemplar timestamp.
- Pick a marker linked to a trace destination.
- If no markers appear, verify instrumentation/storage/query options; never assume no slow requests occurred.

### 12.3. Step 3 — Open Trace and Find Critical Path

In Tempo:
- Confirm Trace ID.
- Confirm service/environment.
- Identify root span.
- Read the span timeline.
- Identify long spans on the critical path.
- Inspect child spans and retry/queue/database calls.
- Compare against a healthy trace of the same operation.

### 12.4. Step 4 — Cross-Check Logs

Open logs by trace ID or service/time:
- Look for timeouts, retries, pool waits, locks, DNS/network errors.
- Compare log timestamps to span boundaries.
- Inspect exceptions/statuses.
- Read surrounding log context.
- Never judge from one single log line; check volume and frequency.

### 12.5. Step 5 — Check Dependency Metrics

If traces point to a database:
- DB connection pool in-use/idle/wait.
- Query duration.
- Active connections.
- Lock waits/deadlocks.
- CPU, I/O, and storage latency.
- Database queues/saturation.

If traces point to downstream HTTP:
- Client request duration.
- Retry counts.
- Connection errors/timeouts.
- Dependency request rate/error ratio.
- Network latency and saturation.

### 12.6. Step 6 — Check Changes and Annotations

Check release/config annotations:
- Did a deploy coincide?
- Any schema/migration/index changes?
- New feature flags?
- Autoscaling or resource limit adjustments?
- Which version appears in trace resource attributes?

### 12.7. Step 7 — Write an Evidence-Backed Conclusion with Confidence Level

Template:

~~~text
Symptom:
  checkout-api p95 increased from [baseline] to [observed].

Scope:
  environment=[...], route=[...], region=[...], time=[...]

Metric evidence:
  p50=[...], p95=[...], p99=[...], request_rate=[...], 5xx_ratio=[...]

Exemplar:
  source series=[...], timestamp=[...], trace_id=[redacted]

Trace evidence:
  root span=[...], critical path=[...], slow span=[...]

Log evidence:
  matching events=[...], time correlation=[...]

Dependency evidence:
  database/client metrics=[...]

Change correlation:
  deployment/config annotation=[...]

Conclusion:
  confirmed / likely / inconclusive

Next action:
  owner, test, rollback or follow-up
~~~

Mark "confirmed" only when evidence is solid and key competing hypotheses have been tested.

### 12.8. Step 8 — Post-Remediation Verification

After remediation:
- Did p95/p99 return to baseline?
- Are request rate and error ratio normal?
- Do exemplars still resolve to traces?
- Did dependency metrics recover?
- Have timeouts/retries ceased in logs?
- Do new traces show the bottleneck gone?
- Was the dashboard checked as Viewer?
- Did annotations record the fix/rollback timestamp?

Never close an incident just because one new trace looks fast; confirm across the metric population over an adequate observation window.

---

## 13. Failure Modes of the Metric → Exemplar → Trace Flow

### 13.1. Metrics Present, Exemplars Missing

Possible causes:
- SDK/exporter did not generate exemplars.
- No active trace context existed when metrics recorded observations.
- Exemplar filter/reservoir did not sample an observation.
- Prometheus/backend did not store exemplars.
- Collector/remote write stripped metadata.
- Grafana query did not target series holding exemplars.
- Time range excluded stored exemplars.

Resolution: trace hop by hop from application to backend.

### 13.2. Exemplars Present, Trace ID Invalid

Possible causes:
- Wrong label mapping.
- Trace ID truncated or mis-encoded.
- Exemplar recorded an ID from another tracing system.
- Invalid trace context.
- Field mapping targeted the wrong label.

Compare raw exemplar values and Trace ID format before blaming Tempo.

### 13.3. Exemplars Present, Trace Missing in Tempo

Causes:
- Trace dropped by sampling.
- Exporter/Collector failed to deliver.
- Tempo ingestion delay.
- Retention expired the trace.
- Tenant mismatch.
- Wrong Trace ID mapping.

Markers and trace storage have independent lifecycles; exemplars never guarantee traces persist just as long.

### 13.4. Trace Exists in Tempo, Exemplar Link Missing

Causes:
- Metric exporter failed to attach Trace ID.
- Label name mismatched mapping.
- Wrong destination data source.
- Panel exemplar display disabled.
- Query incompatible with exemplar retrieval.
- Viewer lacks permission on destination.

Inspect one layer at a time; never rewrite all tracing config simultaneously.

### 13.5. Trace Fragmented Across Services

If a trace has a root span without downstream spans:
- Missing outbound client instrumentation.
- Header propagation failed to inject/extract.
- Downstream service uninstrumented.
- Collector pipeline dropped spans.
- Mismatched sampling policies across services.
- Async messaging broke context propagation.

Compare Trace ID, parent span ID, `service.name`, and trace flags at every hop.

### 13.6. Trace Exists Yet Lacks Expected Spans

A trace may miss spans due to:
- Sampling/instrumentation gaps.
- Collector tail sampling.
- Export failures.
- Span processor limits.
- Uninstrumented database/client libraries.

Never conclude a dependency isn't slow simply because its span is missing; instrumentation may be incomplete.

### 13.7. Timestamp Skew

Systems can exhibit clock skew:
- Exemplar timestamp differs from metric sample timestamp.
- Span timestamps drift relative to logs.
- Collector/remote write buffering delays.
- UI timezone differs from UTC.

Sync NTP/clocks, verify UTC, and widen search windows slightly when locating traces. Never alter display timezones to "fix" skewed source timestamps.

### 13.8. Sampling Bias

Exemplars are sampled observations; sampling may favor or drop certain traces. One ultra-slow trace helps spot a bug yet says nothing about what fraction of traffic hits it.

Rely on histograms/metrics for quantification and multiple traces to confirm patterns.

---

## 14. Quick Diagnostic Table

| Symptom | Metric / Exemplar | Tempo | Logs / Backend | Priority Focus |
| --- | --- | --- | --- | --- |
| p95 up, no markers | Histogram has data? | Standalone trace search works? | Exemplar API/storage | Instrumentation/export/storage/query |
| Marker visible, click fails | Trace ID label right? | Datasource/tenant? | Grafana link mapping | Label/destination/RBAC |
| Marker opens empty trace | Exemplar time/ID | Sampling/retention/ingestion | Collector/export logs | Trace pipeline |
| Trace has root, lacks child | Metrics still rising? | Parent/child IDs | SDK/collector pipeline | Context propagation/instrumentation |
| Trace has long DB span | p95 DB/query metrics | Critical path? | DB logs/locks/pool | Database owner |
| Logs lack trace ID | Exemplars still work? | Trace detail | Log schema/pipeline | Log correlation fields |
| p99 up, p50 flat | Tail distribution | Compare multiple traces | Dependency outliers | Tail latency investigation |
| Trace fast while p95 stays high | Population metric | Sample bias? | Sampling/traffic mix | Gather more traces, review sampling |
| Link works for Editor, fails Viewer | Same marker/label | Viewer access? | Datasource RBAC/tenant | Least-privilege permissions |
| Timestamp mismatch | Exemplar timestamp | Span times | NTP/ingestion delay | Clocks/time range |

---

## 15. Security, Permissions, and Sensitive Data

### 15.1. Trace IDs Are Identifiers, Not Credentials

Trace IDs do not grant access by themselves, yet they link to sensitive operational details in logs/traces. Never post trace links publicly if trace backends lack authentication.

### 15.2. Keep PII Out of Exemplar Labels

Keep exemplar labels minimal, typically just Trace ID plus required metadata. Never attach:
- Emails.
- User IDs.
- Order IDs.
- Authorization tokens.
- Session IDs.
- Raw URLs/query strings.

For business-identifier lookups, use access-controlled systems with proper redaction.

### 15.3. RBAC and Tenant Isolation

Verify:
- Do dashboard viewers have Prometheus permission?
- Do viewers have Tempo permission?
- Does clicking links preserve tenant context?
- Do internal links reference the right data source UID?
- Do logs panels leak out-of-scope data?
- Are variables ever mistakenly relied upon as security boundaries?

Dashboard filters never replace backend authorization.

### 15.4. Sanitize Trace Attributes and Logs

Trace spans can capture SQL statements, URLs, exception messages, and resource attributes. Logs can capture payloads. Before sharing screenshots or exports:
- Redact PII/secrets.
- Strip authorization headers.
- Avoid sharing raw SQL statements containing sensitive values.
- Use test datasets.
- Store evidence in access-controlled systems.

### 15.5. Exemplar Storage and Retention

Prometheus exemplar storage has deployment/version-specific limits. Tempo retention may differ from Prometheus retention. Balance retention around:
- Incident investigation windows.
- Exemplar/trace storage cost.
- Sampling rates.
- Privacy/compliance policies.
- How long links must remain resolvable.

Never promise an exemplar link will still open a trace days later if retentions differ.

---

## 16. End-to-End Testing and Acceptance Criteria

### 16.1. Hop-by-Hop Testing

| Hop | Test | PASS When |
| --- | --- | --- |
| Application → span | Send test request | Expected Trace ID and spans created |
| Trace context → downstream | Call `payment-api` | Parent/child share Trace ID |
| Metric observation → exemplar | Record histogram inside active span | Exemplar carries Trace ID |
| Export/scrape → Prometheus | Query exemplar at backend | Exemplar shows timestamp/label |
| Prometheus → Grafana | Open exemplar panel | Markers render |
| Exemplar → Tempo | Click marker | Opens exact Trace ID |
| Trace → logs | Filter by trace ID/time | Matching logs appear if pipeline carries field |
| Viewer → all datasources | Test as Viewer identity | Sees only authorized scope |

### 16.2. Dashboard Smoke Test

- Variables select intended service/environment.
- Request rate and error ratio return data.
- p50/p95/p99 use consistent units.
- Exemplar markers appear inside the test range.
- Clicking opens the right trace.
- Trace shows root and downstream spans.
- Logs link opens the right tenant/time.
- Deployment annotations match UTC/timezone.
- Viewer holds appropriate permissions.
- No data/Error states display honestly without false healthy status.

### 16.3. Regression Tests When Changing Instrumentation

If a PR updates SDKs/exporters/Collectors:
- Test trace context propagation.
- Test exemplar label names.
- Test exemplar storage.
- Test histogram metric names/labels.
- Test p95 queries.
- Test trace links.
- Verify sampling/retention assumptions.
- Run end-to-end tests in staging.

### 16.4. Regression Tests When Changing Dashboards

If a PR updates data source UIDs, exemplar mappings, queries, variables, or panels:
- Review JSON/config diffs.
- Preserve panel IDs/links where referenced.
- Verify query selectors.
- Verify exemplar display options.
- Verify Tempo destination config.
- Test as Viewer.
- Save redacted evidence.
- Deploy and read back the live dashboard.

### 16.5. Acceptance Criteria

The lab passes when learners demonstrate:
1. Metric p95 rises within an identified time range.
2. Histogram/exemplar panel renders markers from the backend.
3. Exemplar carries a valid Trace ID.
4. Clicking the marker opens the exact trace in Tempo.
5. The trace identifies a span/dependency worth investigating.
6. Auxiliary logs/metrics support or refute hypotheses.
7. Symptom, location, and root cause are clearly separated.
8. Workflow succeeds under an authorized Viewer identity.
9. Evidence, limitations, and retest results are documented.

---

## 17. Case Study 1 — p95 Rises While Exemplar Panel Has No Markers

### Context

Dashboard shows `checkout` p95 spiking for 15 minutes. The exemplar panel stays empty despite high request rates.

### Investigation

1. Verify the p95 panel uses a histogram metric with data.
2. Inspect the exemplar panel query to confirm it targets the right bucket series.
3. Query the Prometheus/backend exemplar API directly for the time range.
4. Confirm application instrumentation has active span context when recording histogram observations.
5. Verify exporters/Collectors preserve exemplars.
6. Check exemplar storage and retention limits.
7. Confirm panel query options have exemplars enabled.

### Probable Cause

Histogram metrics export cleanly, yet exemplar generation or exemplar storage is not configured. The p95 dashboard works; only the drill-down path is missing.

### Remediation

Fix instrumentation/export/storage for your running versions, generate traced test traffic, and confirm exemplars appear in the backend before revisiting Grafana panels.

**Lesson:** Having p95 data does not prove exemplars are generated or stored.

---

## 18. Case Study 2 — Markers Appear, Yet Tempo Cannot Find the Trace

### Context

The time series displays exemplar markers. Clicking a marker opens Tempo reporting "trace not found".

### Investigation

- Copy Trace ID from raw exemplar labels.
- Compare label mapping and URL parameters.
- Check data source UID and tenant.
- Query Tempo directly by Trace ID.
- Check trace sampling, Collector export errors, and ingestion delay.
- Compare Tempo retention against Prometheus exemplar storage.

### Probable Cause

The exemplar persisted in Prometheus while the trace was dropped by sampling/export or expired past retention. Another possibility is truncated/mis-encoded label mapping.

### Remediation

If mapping is broken, fix destination config. If traces aren't retained, adjust sampling/export/retention policies per operational goals. Never broaden permissions or disable production sampling solely to satisfy one test marker.

**Lesson:** Exemplars and traces follow separate lifecycles; a marker never guarantees the trace still exists.

---

## 19. Case Study 3 — Trace Contains Only `frontend` and `checkout-api`

### Context

Clicking an exemplar opens a trace containing only a root span and one client span; `payment-api` and database spans are absent.

### Investigation

1. Compare Trace IDs and parent span IDs.
2. Check `checkout-api` outbound client instrumentation.
3. Check downstream server instrumentation.
4. Check W3C context injection/extraction.
5. Inspect Collector logs/drop counters.
6. Check sampling policies per service.
7. Confirm all services export to the same Tempo tenant.

### Probable Cause

One service failed to propagate context or downstream spans were dropped. Database instrumentation may not be enabled.

### Remediation

Fix instrumentation/context propagation, verify parent-child spans with a fresh test request, and add smoke tests for downstream spans.

**Lesson:** A trace can look valid yet remain incomplete; missing spans never prove a dependency is fast.

---

## 20. Case Study 4 — Exemplar Opens a Trace from Another Environment

### Context

Dashboard selects `production`, yet clicking an exemplar opens a `staging` trace.

### Investigation

- Inspect exemplar series labels.
- Check Prometheus data source UID/tenant.
- Check if test fixtures collided Trace IDs across environments.
- Check Tempo data source/tenant mapping.
- Check variable interpolation and data links.
- Check whether exporters push multi-environment metrics into shared series.

### Probable Cause

Insufficient environment scoping on metric labels or inconsistent data source/tenant mapping. The Trace ID link resolves by ID, and that ID belongs to another dataset.

### Remediation

Fix labels and routing at the source, separate tenants/data sources cleanly, and enforce `environment` selectors on queries. Retest using two requests with distinct Trace IDs.

**Lesson:** A Trace ID identifies a trace; it does not enforce dashboard environment context or authorization.

---

## 21. Case Study 5 — p95 Is Flat While Individual Traces Are Very Slow

### Context

On-call spots traces with root durations exceeding 5 seconds while dashboard p95 looks steady.

### Investigation

- Check request volume and percentile population.
- Check whether exemplar sampling specifically surfaces outliers.
- Compare trace operations/routes/regions.
- Break down latency distribution by route or status.
- Check p99 and tail buckets.
- Verify whether the trace belongs to the aggregated metric population.

### Probable Cause

Rare outliers don't move overall p95, or broad metric aggregation masks a low-volume route. Exemplars can highlight rare outliers.

### Remediation

Add bounded-cardinality breakdowns by route/service/region, watch p99 and tail buckets, and use traces to understand outliers while relying on metrics for prevalence.

**Lesson:** One slow trace does not prove the whole service slowed down; metric distributions reveal prevalence.

---

## 22. Case Study 6 — Long Trace Duration with Normal CPU

### Context

A `payment-api` trace shows a 1.8-second span while container CPU stays low without throttling/saturation.

### Investigation

- Inspect span timeline and child spans.
- Look for idle waiting intervals lacking CPU-heavy work.
- Check connection pool waits, DB queries, network, and queues.
- Cross-check DB connection/lock wait metrics.
- Check retry/backoff events.
- Compare against healthy traces.

### Probable Cause

The request blocked waiting on connections or I/O; span duration is wall-clock elapsed time, not CPU time.

### Remediation

Tune pool sizes, queries, locks, or dependencies per evidence. Never raise CPU limits without proving CPU is the bottleneck.

**Lesson:** Span duration measures elapsed time; pair with other metrics to separate compute from wait.

---

## 23. Case Study 7 — Exemplar Markers Missing on the p95 Panel

### Context

Histogram metrics carry exemplars and Tempo stores traces, yet the `histogram_quantile` p95 panel displays zero markers.

### Investigation

- Confirm exemplars attach to underlying bucket series.
- Verify the p95 panel uses an aggregate expression.
- Add a separate panel querying the bucket series carrying exemplars.
- Enable exemplar display/query options.
- Check whether the data source/plugin supports exemplar retrieval on that query.

### Cause

Exemplars live on source series; aggregate percentile expressions do not necessarily preserve or retrieve exemplar markers.

### Remediation

Split percentile panels from exemplar-source panels sharing the same time picker and variables, keeping drill-down clear.

**Lesson:** Never assume raw histogram markers automatically pass through every PromQL aggregation.

---

## 24. Case Study 8 — Exemplar Link Works for Editor, Fails for Viewer

### Context

An Editor clicks a marker and opens Tempo. A Viewer sees the marker yet receives "Access denied".

### Investigation

- Confirm identical Trace ID and destination.
- Compare data source permissions.
- Check folder/dashboard roles.
- Check tenant headers and identity mappings.
- Check Explore/trace detail permissions.
- Confirm whether Viewers are authorized to view those traces.

### Cause

Dashboard visibility and data source/tenant permissions are separate access layers. Editors hold broader privileges than Viewers.

### Remediation

Grant least-privilege trace access if Viewers require it; otherwise document escalation paths. Never embed Admin credentials or public links to bypass permissions.

**Lesson:** Correlation workflows must work within the intended recipient's permissions, not solely the dashboard author's.

---

## 25. Practice A — Verifying Histograms and Percentiles

**Objective:** Build metric panels confirming elevated latency prior to exemplar investigation.

### Preparation

- Staging Grafana.
- Test Prometheus data source.
- Service latency histogram.
- Sufficient test traffic to generate observations.
- Explore/Inspect permissions.

### Steps

1. Record actual metric name, unit, and labels.
2. Query bucket series in Explore.
3. Confirm `le` buckets exist and are cumulative.
4. Create a Request rate Time series panel.
5. Create p50/p95/p99 from the histogram.
6. Create an error ratio panel with matching service/environment.
7. Lock down time range and variables.
8. Send normal baseline test traffic.
9. Record baseline p50/p95/p99 and request rate.
10. Inject controlled latency in test (e.g., downstream mock delay).
11. Observe tail latency and histogram buckets shift.
12. Verify units and No data semantics.
13. Archive queries and sanitized evidence.

### Passing Criteria

Learner demonstrates p95/p99 increase across the metric population, explains cumulative histogram buckets, and never substitutes one trace for a percentile.

---

## 26. Practice B — Verifying Exemplars from App to Prometheus

**Objective:** Verify exemplars are emitted and stored in the backend.

### Steps

1. Pick a test request with tracing enabled.
2. Record Trace ID from test trace context.
3. Confirm the trace exports to Tempo.
4. Confirm histogram measurements record while span context is active.
5. Check SDK/client exemplar support and filter/reservoir config.
6. Confirm Collectors/exporters do not drop exemplars.
7. Query the histogram metric in Prometheus.
8. Use the backend exemplar API/tool to inspect exemplars in the time range.
9. Compare exemplar Trace ID against the stored trace.
10. Check exemplar timestamp against span timeline.
11. Repeat across multiple requests to evaluate exemplar sampling.
12. Record backend/client/SDK versions and outcomes.

### Passing Criteria

Evidence proves a stored exemplar carries a valid Trace ID matching an existing trace in Tempo. If failing, identify the exact hop where it dropped.

---

## 27. Practice C — Configuring Grafana and Opening a Trace from a Marker

**Objective:** Wire the path from Prometheus exemplar markers to Tempo.

### Steps

1. Verify Prometheus and Tempo data sources work.
2. Record each data source's UID.
3. Open Prometheus data source configuration.
4. Locate Exemplars / trace destinations.
5. Map the exact label name carrying Trace ID.
6. Choose internal link to Tempo data source or approved destination.
7. Save and confirm metric queries still work.
8. Create a Time series panel for histogram buckets carrying exemplars.
9. Enable exemplar display/query option if available.
10. Match time range with the p95 panel.
11. Send test traffic and wait for scrape/ingestion.
12. Pick a marker and inspect its Trace ID.
13. Open the Tempo trace and verify the match.
14. Repeat as a Viewer identity.
15. Document exact UI labels/version since menus vary.

### Passing Criteria

Markers appear, clicking opens the exact Trace ID in Tempo, and Viewers only access authorized data.

---

## 28. Practice D — End-to-End Investigation of Rising Latency

**Objective:** Combine metrics, exemplars, traces, logs, and deployment annotations to pinpoint a bottleneck with evidence.

### Scenario

In staging, introduce controlled latency in the payment dependency without impacting production. Available:
- Latency histograms.
- Request/error metrics.
- Exemplars.
- Tempo traces.
- Loki logs.
- Deployment annotations.

### Steps

1. Record baseline p50/p95/p99 and request rate.
2. Trigger the controlled test delay.
3. Pinpoint when p95 increased.
4. Pick an exemplar marker inside that time range.
5. Open the trace and verify service/operation.
6. Identify root span and critical path.
7. Record the slowest span along the dependency chain.
8. Open logs by Trace ID/service/time.
9. Check dependency metrics like DB latency/pool waits or downstream request duration.
10. Compare deployment annotations/config changes.
11. Formulate at least two competing hypotheses.
12. List supporting and refuting evidence for each hypothesis.
13. State conclusion: confirmed / likely / inconclusive.
14. Apply remediation in test per lab instructions.
15. Confirm p95/p99 and dependency metrics recover.
16. Send a new request, click a new exemplar, and confirm trace linking still works.
17. Save redacted report.

### Passing Criteria

Report documents the evidence chain metric → exemplar → trace → logs/dependency metrics, distinguishes symptom/location/root cause, and verifies recovery.

---

## 29. Capstone Exercise — Investigating Post-Release Checkout p95 Spike

### Prompt

A new checkout release just shipped. The dashboard shows:
- p50 nearly unchanged.
- p95 tripled.
- p99 climbed even steeper than p95.
- Request rate steady.
- Error ratio rose only slightly.
- Exemplars appear on the histogram bucket panel.
- Several exemplars open Tempo traces showing long `payment-api`/database spans.
- Loki logs show connection pool waits on some requests.
- A deployment annotation marks the recent release.

Learners must plan the investigation, gather evidence, and propose next steps.

### Requirements

1. Define scope: environment, service, route, region, time range.
2. Verify histogram metric and p50/p95/p99 queries.
3. Explain why p50 stayed flat while the tail surged.
4. Inspect exemplar markers and Trace IDs.
5. Confirm traces belong to the right environment/service.
6. Compare at least three slow traces against healthy traces of the same operation.
7. Identify critical paths and slow spans.
8. Correlate logs showing connection pool waits.
9. Check DB pool utilization, wait time, query duration, and saturation.
10. Inspect deployment version in trace resource attributes.
11. Propose at least two root-cause hypotheses.
12. State evidence capable of refuting each hypothesis.
13. Distinguish temporal correlation from causation.
14. Propose mitigation/rollback steps in an appropriate environment.
15. Define post-remediation validation criteria.
16. Verify Viewer access and evidence redaction.

### Output Report Template

~~~text
Incident:
  [ID / title]

Scope:
  environment:
  service:
  route:
  region:
  time range:

Metrics:
  p50:
  p95:
  p99:
  request rate:
  error ratio:

Exemplar:
  source series:
  timestamp:
  trace ID: [redacted]

Trace:
  root span:
  critical path:
  slow span:
  deployment version:

Logs:
  matching event:
  frequency/context:

Dependencies:
  database/pool/network metrics:

Hypotheses:
  H1:
  evidence for:
  evidence against:
  H2:
  evidence for:
  evidence against:

Conclusion:
  confirmed / likely / inconclusive

Action and validation:
  owner:
  change:
  expected recovery:
  retest evidence:
~~~

### Grading Rubric

| Criterion | Passes When |
| --- | --- |
| Metrics | Percentiles/histograms share matching population and window |
| Exemplars | Trace ID and timestamp verified |
| Traces | Finds critical path, not merely longest span |
| Logs | Correlated by context and timing |
| Dependencies | Auxiliary metrics verify bottleneck |
| Reasoning | Competing hypotheses and refuting evidence documented |
| Security | Viewer scope and redaction verified |
| Recovery | Retest metrics and new traces verified |

---

## 30. Self-Check Questions

### Question 1 — Metrics
What does metric p95 represent over a time window?

### Question 2 — Histogram
Why are classic histogram buckets cumulative?

### Question 3 — Percentile
Is p99 the latency of a single concrete request?

### Question 4 — Exemplar
How do exemplars connect metrics and traces?

### Question 5 — Cardinality
Why shouldn't Trace ID be added as a regular metric label?

### Question 6 — Representative Sample
Is an exemplar always the exact p95 request?

### Question 7 — Trace Context
Across which components must trace context propagate?

### Question 8 — W3C
What information does the `traceparent` header carry?

### Question 9 — Sampling
Why can an exemplar exist while Tempo cannot find the trace?

### Question 10 — Instrumentation
Does Grafana generate exemplars automatically when a panel enables the Exemplars option?

### Question 11 — SDK
Which components should be checked when OpenTelemetry generates exemplars?

### Question 12 — Storage
Why check exemplar storage in Prometheus/the backend?

### Question 13 — Query
Why might p95 queries and exemplar source queries need two separate panels?

### Question 14 — Histogram Query
In a classic histogram, what does the `le` label represent?

### Question 15 — Grafana Mapping
What happens if Grafana's configured exemplar label name mismatches the real label?

### Question 16 — Internal Link
What conditions must hold for an internal link to Tempo to work?

### Question 17 — Critical Path
Why can't you sum all span durations to get root duration?

### Question 18 — Wall-Clock
How does span duration differ from CPU time?

### Question 19 — Logs
What evidence do logs add when a trace reveals a slow database span?

### Question 20 — Annotations
Does a deployment annotation prove a release caused an incident?

### Question 21 — Missing Span
Does a trace missing downstream spans prove the downstream dependency isn't slow?

### Question 22 — Tail Latency
Why can several very slow traces occur while overall p95 stays steady?

### Question 23 — Error Ratio
Why never force an empty denominator to `0% healthy`?

### Question 24 — Freshness
Which timestamps should be compared when verifying exemplars and traces?

### Question 25 — Retention
Do Prometheus exemplar retention and Tempo trace retention need alignment?

### Question 26 — Permissions
Why might an Editor open a trace while a Viewer gets Access denied?

### Question 27 — Security
Which data must never go into exemplar labels?

### Question 28 — Dashboard
Which panel groups should a latency investigation dashboard include?

### Question 29 — End-to-End
When does a metric → exemplar → trace flow pass acceptance?

### Question 30 — Root Cause
Why avoid concluding root cause from a single exemplar?

---

## 31. Reference Answers

1. p95 estimates the 95th percentile of latency observations in the queried population, scope, and window; ~95% of observations fall at or below that value by definition.
2. Each `le` bucket counts observations less than or equal to that bound; higher buckets include observations from lower buckets.
3. No. p99 is a distribution statistic, not a single request.
4. Exemplars attach metadata such as Trace ID to a metric observation/sample so users can open the related trace.
5. Trace IDs change almost every request, creating unbounded cardinality and heavy TSDB index/storage/query overhead.
6. No. An exemplar is a sampled observation; it may be a slow request without being the exact p95 value.
7. From inbound request through service handler, outbound HTTP/gRPC clients, downstream servers, and async messaging/queues if present.
8. Trace ID, parent span ID, and trace flags so downstream hops continue the same W3C Trace Context.
9. Sampling/drops, exporter/Collector failures, ingestion delay, retention expiration, or tenant mismatch can leave Tempo without the trace.
10. No. Applications/SDKs/exporters/backends must generate and store exemplars; Grafana only queries/displays them and builds links.
11. Histogram instrument, active span context, exemplar filter/reservoir, SDK/exporter, Collector translation, and backend storage.
12. Because exemplars may be disabled, capped, expired, or dropped during export/scrape; Grafana cannot plot unstored data.
13. p95 is an aggregate expression, whereas exemplars attach to source bucket/observation series; not every aggregation preserves markers.
14. `le` denotes the bucket upper bound ("less than or equal to"); bucket values count cumulative observations up to that bound.
15. Markers may lack valid links or construct empty/broken Trace ID URLs.
16. Exact label mapping, valid Tempo data source UID/tenant, stored trace existence, and viewer query permissions.
17. Spans can nest or execute in parallel; summing durations double-counts overlapping time.
18. Span duration is wall-clock elapsed time (including I/O/network/lock waits); CPU time measures only CPU execution.
19. Logs reveal timeouts, retries, pool waits, exceptions, and request context around the slow span; check frequency across logs.
20. No. It only establishes temporal correlation; traces, metrics, logs, config, and DB evidence are needed for causation.
21. No. Instrumentation, propagation, sampling, or Collectors may have omitted spans.
22. Outliers may be rare or isolated to a low-traffic route/region, leaving overall p95 largely unchanged.
23. Empty denominators / missing telemetry do not prove zero errors; `0% healthy` masks missing data.
24. Exemplar timestamp, metric sample timestamp, trace start/end, and log event timestamps, checking clock skew/ingestion delay.
25. They should align with investigation needs; if traces expire before exemplars, links break.
26. Dashboard/folder permissions are separate from data source/tenant/trace detail permissions.
27. PII, user/order IDs, tokens, session IDs, request IDs, and sensitive URLs/query parameters.
28. Overview rate/error/p95; latency percentiles/histograms; exemplar source; dependency metrics; logs; deployment annotations.
29. Metric queries return valid data, exemplars persist with valid Trace IDs, clicking opens matching traces, Viewer permissions hold, and end-to-end evidence is recorded.
30. One exemplar is only a single sample; multiple traces, population metrics, logs, and dependency evidence are required to confirm cause and scope.

---

## 32. Metric → Exemplar → Trace Acceptance Checklist

### A. Metrics and Histograms

- [ ] Latency metric name/unit/labels clearly documented.
- [ ] Classic histograms provide bucket/count/sum, or native histograms are supported.
- [ ] Cumulative bucket semantics understood properly.
- [ ] p50/p95/p99 queries use matching scope and time window.
- [ ] Request rate and error ratio share service/environment.
- [ ] Trace ID is never used as a regular metric label.
- [ ] No data / zero / zero-denominator distinguished.
- [ ] Query step/rate window aligns with scrape interval.

### B. Instrumentation and Exemplars

- [ ] SDK/client version supports exemplars.
- [ ] Histogram observations record inside active trace context.
- [ ] Exemplar filter/reservoir verified.
- [ ] Trace context propagation works across downstream calls.
- [ ] Exemplars carry Trace ID under the exact expected label name.
- [ ] Exporter/Collector preserves exemplars.
- [ ] Prometheus/backend stores exemplars in the time range.
- [ ] Exemplar timestamp/Trace ID verified.

### C. Tempo and Traces

- [ ] Tempo data source/tenant operational.
- [ ] Trace ID from exemplar resolves to a stored trace.
- [ ] Trace includes root span.
- [ ] Downstream parent/child relationships valid.
- [ ] Critical path identified.
- [ ] Span duration not confused with CPU time.
- [ ] Sampling/retention/ingestion delay understood.
- [ ] Multiple traces compared where needed to confirm patterns.

### D. Grafana Dashboard and Links

- [ ] Prometheus data source UID accurate.
- [ ] Exemplar label mapping accurate.
- [ ] Tempo destination points to right data source/URL.
- [ ] Exemplar markers enabled on appropriate panels.
- [ ] p95 panel and exemplar source panel share time picker/variables.
- [ ] Clicking markers opens exact Trace IDs.
- [ ] Log links and deployment annotations preserve context.
- [ ] Units/legends/titles clearly describe semantics.
- [ ] Markers are not assumed present on every aggregate expression.

### E. Investigation and Evidence

- [ ] Baseline p50/p95/p99 and request/error rates captured.
- [ ] Time range and service/environment scope captured.
- [ ] Exemplar timestamp and redacted Trace ID captured.
- [ ] Trace critical path/slow span evidence captured.
- [ ] Corroborating logs or dependency metrics captured.
- [ ] Competing hypotheses and refuting evidence documented.
- [ ] Symptom/location/root cause distinguished.
- [ ] Post-remediation validation recorded.

### F. Security and Operations

- [ ] Viewers access only authorized data sources/tenants.
- [ ] Zero PII/secrets in exemplar labels.
- [ ] Trace/log exports properly redacted.
- [ ] Prometheus exemplar retention and Tempo retention aligned.
- [ ] Production sampling/load unchanged outside policy.
- [ ] Dashboard changes reviewed/provisioned by owners.
- [ ] Runbook exists for missing markers or missing traces.
- [ ] Clear owners assigned for instrumentation, metrics, traces, and dashboards.

---

## 33. Summary and References

### 33.1. Workflow to Remember

~~~text
1. Metrics detect rising tail latency
        |
        v
2. Histograms show distribution and scope
        |
        v
3. Exemplars supply a sample Trace ID
        |
        v
4. Grafana opens the trace in Tempo
        |
        v
5. Trace isolates critical path and slow spans
        |
        v
6. Logs + dependency metrics + annotations verify
        |
        v
7. Conclude, remediate, and retest
~~~

### 33.2. Key Principles

- Metrics quantify the phenomenon; traces explain a request; exemplars link the two signals.
- Histograms ground percentiles; exemplars are not guaranteed p95 samples.
- Trace IDs belong solely in exemplars/context, never regular metric labels.
- Trace context propagation must stay unbroken across services.
- Exemplars can outlive traces due to sampling, export drops, or shorter trace retention.
- p95 queries and exemplar source queries often require separate panels.
- Span duration is elapsed time, not CPU time.
- One trace alone never confirms root cause.
- Dashboard filters never replace data source/tenant authorization.
- Conclude only after gathering evidence and completing end-to-end retests.

### 33.3. Official References

Consult official documentation matching your deployed SDK, Prometheus, Grafana, Loki, and Tempo versions:

- [Grafana — Prometheus data source and exemplars](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
- [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [Prometheus — Exemplars](https://prometheus.io/docs/prometheus/latest/feature_flags/#exemplars-storage)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [OpenTelemetry — Metrics API](https://opentelemetry.io/docs/specs/otel/metrics/api/)
- [OpenTelemetry — Exemplars](https://opentelemetry.io/docs/specs/otel/metrics/data-model/#exemplars)
- [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/)
- [Grafana Loki — Query logs](https://grafana.com/docs/loki/latest/query/)
- [Grafana Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/)

Menu names, exemplar destination settings, exemplar query behavior, storage flags/limits, and SDK APIs vary by Grafana/Prometheus/Tempo/SDK version. Check version-matched documentation before applying changes to real environments.

### 33.4. Closing Note

A solid latency investigation workflow never stops at "p95 is high". It answers:
- When did the spike start and which service/route did it hit?
- How did histograms show tail latency shifting?
- Which exemplar supplies a sample trace?
- Which span/dependency sits on the trace's critical path?
- Do logs and dependency metrics corroborate the hypothesis?
- After remediation, do fresh metrics and traces confirm recovery?

When operators move cleanly from **metric → exemplar → trace → dependency evidence → retest**, Grafana becomes an operational investigation hub across observability signals rather than a passive chart viewer.
