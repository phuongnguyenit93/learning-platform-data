# Building a Flow from Overview Dashboard to Logs and Trace of a Failing Request

> **Chapter:** Integrated Practice  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents. This lab connects metrics → logs → traces to investigate a failing request from a high-level overview down to the specific request.

## 1. Practice Objectives

After completing this lesson, learners can:

1. Explain the roles of metrics, logs, and traces in an incident investigation.
2. Build a service overview dashboard with request rate, error ratio, and latency.
3. Use PromQL to identify a service with a rising error ratio and narrow the time range.
4. Distinguish service/time drill-down from linking to a specific trace via exemplars.
5. Define the correlation contract across the application, OpenTelemetry, log pipeline, Prometheus, Loki, and Tempo.
6. Emit logs carrying consistent `trace_id`/`span_id` and service/environment attributes.
7. Query logs in Loki by service, environment, time, and trace ID.
8. Use Grafana derived fields or data links to jump from logs to traces in Tempo.
9. Configure links from traces back to logs via Trace to logs when supported by data source/version.
10. Preserve service, environment, time range, and tenant context across investigation steps.
11. Distinguish trace IDs from metric labels and avoid putting trace IDs into high-cardinality Prometheus labels.
12. Verify access permissions, tenant isolation, and sensitive data hygiene throughout the flow.
13. Measure time from overview to trace, inspect query errors, and confirm findings with evidence.
14. Complete an end-to-end lab with a sample error, report root cause, and propose remediation.

**Expected outcome:** Starting from a panel showing rising error ratio, on-call identifies the affected service and time window, locates the failing request's log, opens the corresponding trace, and pinpoints the slow or failing span/operation.

## 2. Sample Incident Context

A checkout system consists of `gateway`, `checkout`, `payment`, `inventory`, and `database` services. Gateway receives HTTP requests; checkout orchestrates; payment calls the payment gateway; inventory reserves stock; database persists order state.

During an interval, users report checkout errors. The overview dashboard shows rising error ratio and elevated p95 latency. On-call must answer:

1. Which service is affected?
2. When did errors start?
3. Which requests failed?
4. What do the logs say and do they share a trace ID?
5. Which span in the trace slowed down or failed?
6. Did the error originate in checkout, payment, inventory, or another dependency?

~~~mermaid
flowchart TD
    A["Overview dashboard: error ratio rising"] --> B["Select service + time range"]
    B --> C["Service detail / exemplar"]
    C --> D["Loki: filter logs by service and trace_id"]
    D --> E["Open trace in Tempo"]
    E --> F["Analyze spans and dependencies"]
    F --> G["Root cause conclusion + evidence"]
~~~

### 2.1. Three Signals Answer Three Questions

| Signal | Answers | Does Not Answer Completely Alone |
|---|---|---|
| Metrics | How widespread is the issue, when did it start, which service is impacted? | What happened inside one specific request |
| Logs | Which events/errors did the app record, with what context? | Full call sequence and span durations |
| Traces | Which services/dependencies did a request traverse, and which span failed/lagged? | Fleet-wide frequency and ratios |

Combined, the three signals form an end-to-end investigation workflow. Never rely on one signal to replace the other two entirely.

## 3. Architecture and Data Flow

~~~mermaid
flowchart LR
    U["Client / Load generator"] --> G["Gateway"]
    G --> C["Checkout"]
    C --> P["Payment"]
    C --> I["Inventory"]
    P --> DB["Database / payment dependency"]
    I --> DB
    G -. "metrics" .-> PR["Prometheus"]
    C -. "metrics" .-> PR
    P -. "metrics" .-> PR
    I -. "metrics" .-> PR
    G -. "logs" .-> LK["Loki"]
    C -. "logs" .-> LK
    P -. "logs" .-> LK
    I -. "logs" .-> LK
    G -. "traces" .-> OT["OTel Collector"]
    C -. "traces" .-> OT
    P -. "traces" .-> OT
    I -. "traces" .-> OT
    OT --> TM["Tempo"]
    PR --> GF["Grafana"]
    LK --> GF
    TM --> GF
~~~

### 3.1. Components

- Applications instrumented for metrics, logs, and traces.
- Prometheus scrapes metrics.
- Loki ingests logs with structured fields.
- OpenTelemetry Collector or equivalent pipeline receives traces and forwards to Tempo.
- Grafana has all three data sources configured with stable UIDs.
- Dashboards provide panels, variables, data links, and Explore workflows.

### 3.2. Grafana's Role

Grafana coordinates visualization and investigation. Grafana cannot fabricate a valid trace ID if the app fails to propagate context; cannot recover logs dropped by the pipeline; and cannot correlate signals when schemas/attributes diverge.

### 3.3. Use Stable UIDs

| Datasource | Example Lab UID | Role |
|---|---|---|
| Prometheus | prometheus | Metrics and exemplars |
| Loki | loki | Structured logs |
| Tempo | tempo | Trace search/detail |

Display names do not replace UIDs in provisioning or links. Use your environment's actual UIDs.

## 4. A Unified Correlation Contract

The metrics → logs → traces flow works only if every system agrees on service identity, environment, and trace context.

| Field | Metrics | Logs | Traces |
|---|---|---|---|
| service | Bounded-cardinality label | Appropriate structured field/label | Resource attribute `service.name` |
| environment | Environment label | Field/label | Resource attribute |
| region | Label if bounded cardinality | Field/label | Resource attribute |
| trace_id | Exemplar or trace context, not regular label | Structured field | Trace identity |
| span_id | Generally not a metric label | Structured field | Span identity |
| route/operation | Bounded route template | Field | Span name/attribute |
| status | Bounded status class/code | Field | Span status/status code |
| timestamp | Sample timestamp | Event timestamp | Span start/end |

Exact field names vary by instrumentation, collector processors, and log formats. Establish an organization-wide schema and maintain explicit mappings across sources.

### 4.1. Never Put `trace_id` in Prometheus Labels

Each request generates a distinct trace ID. Using `trace_id` as a regular metric label causes cardinality to grow nearly linearly with request volume, severely straining Prometheus memory and CPU.

Use exemplars to attach selected metric observations to a trace ID when instrumentation, exporters, Prometheus, and Grafana data sources support it. Without exemplars, drill down to logs or trace search via service/time/route.

### 4.2. Trace ID Must Share One Request Context

Gateway and downstream services must propagate trace context using a standard such as W3C Trace Context. Never generate a fresh root trace ID at every hop if you expect connected distributed traces.

### 4.3. Logs Must Record Trace Context

Log records should emit `trace_id` and `span_id` whenever an active span exists. Keep trace IDs as strings; never cast them to numbers. Trace IDs are typically fixed-length hex strings, while span IDs have a shorter length.

### 4.4. Service Naming Must Be Consistent

If metrics use `checkout-api`, logs use `checkout`, and traces use `checkout-service`, dashboards need explicit mapping or producer standardization. Never rely on panel display titles to guess underlying resource names.

## 5. Instrumentation: Producing Correlatable Metrics, Logs, and Traces

### 5.1. Metrics

Applications should emit metrics sufficient for overview questions:

- Request counts by service/status;
- Request duration histograms;
- Dependency request/error metrics;
- Queue/database metrics where relevant.

Verify metric names and labels directly from actual exporters. Example names in this lesson do not guarantee availability in every app.

### 5.2. Structured Logs

Example JSON log for a failing request:

~~~json
{
  "timestamp": "2026-12-08T09:15:32.418Z",
  "level": "error",
  "service_name": "checkout",
  "environment": "prod",
  "region": "ap-southeast-1",
  "message": "payment authorization failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "http_route": "/orders/{orderId}/checkout",
  "http_status_code": 502,
  "error_type": "PaymentGatewayTimeout"
}
~~~

This is a synthetic record. Never log emails, access tokens, payment card numbers, raw order payloads, or secrets.

### 5.3. Traces

An example trace might include:

| Span | Service | Duration | Status |
|---|---|---:|---|
| POST /checkout | gateway | 1.8 s | Error |
| checkout.process | checkout | 1.7 s | Error |
| payment.authorize | payment | 1.5 s | Error |
| db.update_order | database | 40 ms | Unset/OK |

The trace reveals the `payment` span consumes most time and fails. Span names and attributes follow actual instrumentation schemas.

### 5.4. Timestamps and Clock Skew

Metrics, logs, and traces need sufficiently synchronized clocks. Clock skew across hosts can push logs outside the trace window or distort event ordering.

### 5.5. Log Pipelines Must Preserve Correlation Fields

If a collector/agent parses JSON and retains only `message` and `level`, `trace_id` vanishes. Verify end-to-end across parsing, relabeling, structured metadata, and retention policies.

## 6. Preparing Grafana Datasources

### 6.1. Prometheus Datasource

Verify URL/server reachability, authentication/TLS, stable UID, query timeouts/limits, default scrape interval, exemplar configuration if used, and organization/tenant access permissions.

### 6.2. Loki Datasource

Verify stable UID, URL/auth/TLS, tenant headers or organization mapping, log labels/structured metadata, derived fields extracting trace IDs, query limits, and timeouts.

### 6.3. Tempo Datasource

Verify stable UID, URL/auth/TLS, search API/query support, Trace to logs mapping if used, service/operation attributes, tenant context, and trace retention.

### 6.4. Datasource Links

In Grafana, data source UIDs wire links between sources. Test permissions and mappings as Viewer; testing solely as Admin is insufficient.

### 6.5. Version Compatibility

Menu names and provisioning JSON/YAML schemas evolve across Grafana/plugin versions. Configurations shown here are conceptual guides; verify exact fields in your active UI/docs.

## 7. Building the Overview Dashboard

Suggested dashboard title: Service Reliability Overview.

Top-level controls:

- environment;
- service;
- region if applicable;
- time range;
- refresh interval aligned with scrape/ingest latency.

### 7.1. Panel 1: Request Rate

Example counter metric with `service` and `environment` labels:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="$environment"
  }[5m])
)
~~~

This returns RPS per service when the metric is a valid request counter with matching labels.

### 7.2. Panel 2: Error Rate

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="$environment",
    status_code=~"5.."
  }[5m])
)
~~~

### 7.3. Panel 3: Error Ratio

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="$environment",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="$environment"
  }[5m])
)
~~~

Set units matching ratio/percent. When the denominator is `0`, define explicit No data/undefined semantics; never treat zero traffic automatically as Healthy.

### 7.4. Panel 4: p95 Latency

Classic histogram example:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="$environment"
    }[5m])
  )
)
~~~

Keep `le` when aggregating buckets. Metric schemas vary; native histograms require appropriate queries.

### 7.5. Panel 5: Availability / Freshness

Add target health status or latest sample timestamp matching the source. No-data panels must distinguish scrape failure, no traffic, query error, and zero.

### 7.6. Ordering Panels by Question

- Is the system healthy?
- Which service has a high error ratio?
- Did errors start alongside a deploy?
- Which service needs drill-down?

Never start an overview with dozens of continuously tailing log panels.

## 8. Variables and Preserving Context

### 8.1. Minimum Variables

| Variable | Example | Role |
|---|---|---|
| environment | prod/staging | Environment scope |
| service | checkout/payment | Service scope |
| region | ap-southeast-1 | Regional scope |
| trace_id | Value supplied on drill-down | Look up a specific trace |

### 8.2. Query Variables

Query variables populate options from a data source. Pick appropriate refresh modes and avoid overly broad option queries. Verify multi-value/All interpolation in Query Inspector.

### 8.3. Default Values

Pick safe, lightweight defaults. Never default to All if the dashboard uses repeated panels or expensive wide queries.

### 8.4. Variables Are Not Authorization

Users can alter URLs or queries to change variable values. Backend data source permissions and tenant isolation must enforce access controls.

### 8.5. Preserving Context Across Dashboard Links

Data links should forward `service`, `environment`, `region`, and `from`/`to`. Conceptual path to a detail dashboard:

~~~text
/d/service-detail/service-detail?var-environment=ENVIRONMENT&var-service=SERVICE&from=FROM&to=TO
~~~

Replace placeholders using your Grafana link editor's supported interpolation syntax. Verify URL encoding and matching variable names on the destination dashboard.

## 9. From Error Panel to Service Detail

When error ratio rises:

1. Identify the service with elevated errors.
2. Narrow the time range around the error onset.
3. Open the Service Detail dashboard.
4. Preserve environment/service/region/time range.
5. Compare error rate with RPS and p95.
6. Check deployment annotations and dependency panels.
7. Pick a sample failing request/trace to inspect next.

### 9.1. Data Link on Service Row

In a Table panel, create a data link on the `service` field using field value and dashboard variables to open the detail dashboard. Exact interpolation syntax depends on field context and Grafana version.

Standard built-in link variables typically include current field value, `from`/`to`, and field labels. Pick them from Grafana's variable picker and test the resolved URL instead of typing placeholders from memory.

### 9.2. Do Not Dump Full Label Cardinality into URLs

Forward only required fields. URLs get logged in browser history, proxy logs, and audit trails. Never pass secrets or PII.

## 10. Metrics to Traces via Exemplars

An exemplar links a metric observation to a trace context, letting you jump from an aggregated chart directly to a concrete trace without turning `trace_id` into a regular metric label.

~~~mermaid
flowchart LR
    A["Prometheus histogram observation"] --> B["Exemplar with trace ID"]
    B --> C["Grafana time-series panel"]
    C --> D["Exemplar marker"]
    D --> E["Tempo trace detail"]
~~~

### 10.1. Prerequisites

- Application instrumentation emits exemplars carrying trace context;
- Exporter/client library supports exemplars;
- Prometheus scrape/storage path preserves exemplars;
- Prometheus data source/Grafana supports reading and rendering them;
- Exemplar trace ID label mapping is accurate;
- Tempo holds the trace and the user has permission to view it.

If any link in this chain breaks, markers may vanish or fail to open traces.

### 10.2. Enabling Exemplar Display

In panel/query options, enable exemplar display if supported by the data source/plugin. In the Prometheus data source configuration, map the trace ID label to your Tempo data source per your running UI/version.

Never assume option names or provisioning JSON match identically across versions.

### 10.3. Illustrative Histogram Query

~~~promql
sum by (le) (
  rate(http_request_duration_seconds_bucket{
    service="checkout",
    environment="prod"
  }[5m])
)
~~~

Exemplars attach to observations on instrumented histograms/counters; queries and client libraries must preserve exemplar paths. Not every aggregated output point carries an exemplar.

### 10.4. One Exemplar Does Not Represent Every Failure

Exemplars are sampled examples, not exhaustive logs of every request. To inspect all errors, search logs or traces by service/time/status within sampling policy limits.

### 10.5. When Exemplars Are Unavailable

Use Service Detail to open logs filtered by service/environment/time, then click a trace ID from a log line. Or search traces by service/operation/time range in Tempo. Document this explicitly as the fallback path.

## 11. Metrics to Logs via Service and Time Range

Not every setup supports direct metrics-to-logs links. A common workflow links from a service panel to a logs dashboard or Explore carrying filters and time range.

### 11.1. Service Log Query

~~~logql
{service_name="checkout", environment="prod"}
~~~

Label names must match your real Loki schema. Some setups store `environment` in structured metadata or JSON bodies rather than indexed stream labels.

### 11.2. Filtering Errors Only

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
~~~

Pick the parser matching your log format. If logs are not JSON, adjust the pipeline parser/filters accordingly.

### 11.3. Data Links Preserving Time Range

Links to Logs dashboards/Explore should forward `environment`, `service`, `region` if used, `from`/`to`, and safe query filters. Use absolute time ranges from panel context so log searches cover the exact incident window.

### 11.4. Never Query All Logs by Default

Overview dashboards may show error counts/top messages if needed; raw logs should load on drill-down. This keeps scan costs down and avoids exposing sensitive log payloads on overview pages.

## 12. Finding Trace IDs in Loki Logs

### 12.1. Structured Log Record

~~~json
{
  "level": "error",
  "service_name": "checkout",
  "environment": "prod",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment authorization failed"
}
~~~

### 12.2. LogQL Filtering by Trace ID

~~~logql
{service_name="checkout", environment="prod"}
| json
| trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
~~~

In practice, pass `trace_id` through a variable or data link. Never hardcode a single request's ID into a shared dashboard.

### 12.3. Trace ID Need Not Be a Loki Indexed Label

Storing `trace_id` as structured metadata or a body field avoids massive indexed-label cardinality. Reserve indexed stream labels for dimensions with bounded cardinality and high filter utility.

### 12.4. Inspect the Pipeline

Open raw logs in Explore and verify `trace_id` is not misparsed, altered in casing unexpectedly, truncated, or stripped.

## 13. Logs to Traces via Derived Fields

Derived fields let Grafana detect a field inside logs and generate a link to a trace data source.

### 13.1. Configuration Concept

| Property | Example | Meaning |
|---|---|---|
| Name | trace_id | Field name |
| Matcher | Appropriate regex/JSON extraction | How ID is extracted |
| Datasource UID | tempo | Target trace source |
| Display label | View trace | Link label shown |

Provisioning property names vary across Grafana/plugin versions; verify in the data source editor or version-specific docs.

### 13.2. Illustrative Regex

If JSON logs emit a 32-hex-character `trace_id`, a matcher can extract the capture group:

~~~regex
"trace_id"\s*:\s*"([0-9a-fA-F]{32})"
~~~

This is only an example. When Loki parsers already extract `trace_id`, prefer derived fields configured against supported field/JSON extraction rather than brittle regexes.

### 13.3. Opening the Trace

Once Grafana detects `trace_id` on a log line, clicking `View trace` opens the matching trace in Tempo. Verify data source UID, ID format, and tenant context.

### 13.4. When the Link Does Not Appear

- Regex fails to match log format;
- Different JSON escaping;
- Trace ID missing;
- Field sits in structured metadata instead of body;
- Wrong data source UID;
- User lacks Tempo permissions;
- Trace expired past retention;
- Plugin/Grafana version mismatch with config.

## 14. Traces to Logs via Trace to Logs

Tempo data sources can provide Trace to logs to query logs around a span/trace.

### 14.1. Attribute Mapping

| Trace Resource / Span Attribute | Loki Label / Field |
|---|---|
| `service.name` | `service_name` |
| `deployment.environment.name` | `environment` |
| `cloud.region` | `region` |
| `trace_id` | `trace_id` in structured logs |

Attribute/label names must align across instrumentation and Loki schema.

### 14.2. Time Shifts

Logs may precede or trail span timestamps due to buffering, async work, or clock skew. Trace to logs can widen the search window before/after a span. Pick enough margin without scanning overly wide windows.

### 14.3. Filter by Trace ID

If logs include `trace_id`, enable trace ID filtering where supported. Otherwise, filtering only by service + time + span attributes returns approximate matches mixed with neighboring logs.

### 14.4. Verify Bidirectional Navigation

- Click from log to Tempo trace;
- From the trace, click back to logs around the span;
- Cross-check trace ID and service;
- Check time range and tenant;
- Confirm no full-tenant unbounded query executes.

## 15. TraceQL and Analyzing Failing Requests

Tempo supports searching traces by time and attributes using TraceQL or the search UI depending on version.

Conceptual query example:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Attribute/status syntax varies by TraceQL version and UI builder. Verify queries directly against your Tempo instance.

### 15.1. Start with Service and Duration

Find slow `checkout` traces in the incident window. Open trace detail and inspect root span, child spans, start/end times, duration, status, error events, service/resource attributes, and parent-child hierarchy.

### 15.2. Identify the Failing Span

Do not look solely at the longest span. A long parent span may simply be waiting downstream; the actual error may sit in a child span. Cross-check statuses, exception events, and log messages.

### 15.3. Trace Sampling

If head or tail sampling drops a trace, a `trace_id` present in logs may not exist in Tempo. That is a collection/sampling limitation, not necessarily a broken Grafana link.

### 15.4. Retention

Traces may expire sooner than logs. Align retention policies and investigate within incident SLAs.

## 16. Preserving Time Range and Variables Across the Journey

### 16.1. Time Context

From overview, narrow around the incident spike. When pivoting to logs/traces, pass `from`/`to` or use span-scoped windows.

### 16.2. Service Context

Keep `service` and `environment` across links. When tracing into `payment`, investigators still need to see `checkout` as the originating service and `payment` as the downstream dependency.

### 16.3. Region / Cluster Context

When logs/traces span multiple tenants or regions, preserve filters where backends support them. Never widen scope silently just because a target dashboard lacks a variable.

### 16.4. Trace ID Variable

You can add a `trace_id` text box variable so users can paste an ID to query logs/traces. Validate format, escape input, and enforce access controls.

### 16.5. Query Interpolation

Verify interpolated queries in Query Inspector. Multi-value selections, regex escaping, empty selections, and All can distort queries unexpectedly.

## 17. Data Links: Design and Testing

### 17.1. Link from Service Table

A Table row carries `service`, error ratio, and region fields. A data link opens the detail dashboard passing row field values and current time range.

### 17.2. Link from Trace ID Field

In Logs panels, derived fields act as the primary link; otherwise, add a data link on the `trace_id` field where supported by the panel.

### 17.3. Link from Exemplar

When exemplar markers carry trace IDs with proper mappings, clicking a marker opens the trace. Verify the label name carrying the ID matches data source settings.

### 17.4. URL Encoding

Service names can contain hyphens or special characters. Use built-in interpolation/URL encoding rather than unescaped string concatenation.

### 17.5. Never Put Secrets in URLs

Never forward bearer tokens, session tokens, user emails, or sensitive payloads. URLs appear in browser history, reverse proxy logs, and referrer headers.

### 17.6. Test Links as Real Users

Test as Viewer, not solely Editor/Admin. Confirm target data sources and dashboard folders are authorized.

## 18. Service Detail Dashboard

Create a Service Detail dashboard with `environment`, `service`, `region`, and time range variables.

Suggested panels:

1. Request rate and error ratio;
2. p50/p95/p99 latency;
3. Error breakdown by status/route;
4. Dependency latency/errors;
5. Deployment annotations;
6. Error logs summary;
7. Links to Explore/traces.

### 18.1. Per-Service Query

~~~promql
sum by (status_code) (
  rate(http_requests_total{
    environment="$environment",
    service="$service"
  }[5m])
)
~~~

### 18.2. Error Count by Status

~~~promql
sum by (status_code) (
  rate(http_requests_total{
    environment="$environment",
    service="$service",
    status_code=~"5.."
  }[5m])
)
~~~

### 18.3. Dependency Panels

Plot client request duration/errors where instrumented. Keep dependency labels at bounded cardinality.

### 18.4. Do Not Make Detail a Second Overview

Include only dimensions aiding the next investigation decision. If route/status tables grow too wide, use Top N or link to targeted Explore queries.

## 19. Logs Dashboard or Explore

### 19.1. Default Query

~~~logql
{service_name="$service", environment="$environment"}
| json
| level=~"error|warn"
~~~

Ensure `level` is a JSON field and the parser matches. If `level` is an indexed stream label, filter inside the stream selector instead of the pipeline.

### 19.2. Fields to Display in Log Table

- Timestamp;
- Level;
- Service;
- Message;
- Trace ID;
- Span ID;
- Route/status;
- Region.

Mask sensitive payloads and avoid overly wide tables.

### 19.3. Filtering by Trace

~~~logql
{service_name="$service", environment="$environment"}
| json
| trace_id="$trace_id"
~~~

If `trace_id` sits outside the JSON body, adapt the filter to your real schema.

### 19.4. Explore

Explore fits ad hoc queries, widening time windows, and switching data sources. Carry query context from dashboards where supported by your Grafana version/workflow.

### 19.5. Query Limits

Cap time ranges, log volumes, and result counts. Searching by `trace_id` narrows scans considerably, whereas broad service-level searches can scan large volumes.

## 20. Handling Missing Traces

| Symptom | Possible Cause | Check |
|---|---|---|
| Trace link opens No data | Trace not ingested yet | Check collector/Tempo ingest delay |
| Wrong Trace ID | Field parse/truncation bug | Compare raw log and ID format |
| Trace expired | Retention | Check time range/retention |
| Link missing | Derived field matcher failed | Test regex/field mapping |
| Trace missing child spans | Context propagation or sampling | Check SDK/collector |
| Search finds nothing | Wrong attribute filter | Look up trace directly by ID if known |
| Viewer denied | Datasource/RBAC/tenant | Test with exact role |
| Trace opens wrong tenant | Broken context mapping | Check auth/tenant headers |
| Timestamp offset | Clock skew/buffering | Compare event and span times |
| No exemplars | Missing instrumentation/storage/config | Check exemplar pipeline |

### 20.1. Do Not Assume the App Failed to Emit Traces

A missing trace can stem from sampling, retention, ingest delay, query scope, or permissions. Verify each layer before drawing conclusions.

## 21. Security and Access Control

- Trace IDs are correlation identifiers, not credentials; yet combined with data source permissions they expose internal details.
- Never log passwords, tokens, payment info, or sensitive request bodies into logs/traces.
- Prometheus, Loki, and Tempo may use distinct tenancy/auth models; links must never drop tenant context.
- Test Viewer, Editor, and service accounts under least privilege.
- Never pass sensitive data in URL query parameters.
- Audit browser history, reverse proxy logs, and external referrers.
- Dashboard UI variables are never a security boundary; backend permissions enforce isolation.

## 22. Performance and Investigation Experience

### 22.1. Keep Overview Lightweight

Metrics overviews use bounded queries and periodic refresh. Detail logs/traces should load on demand or via lightweight summary panels.

### 22.2. Do Not Auto-Refresh Heavy Trace Searches

Wide trace searches and log scans rarely need 5-second auto-refresh. Use manual refresh or on-demand drill-down links where appropriate.

### 22.3. Keep Query Time Ranges Narrow

Start from the error spike with a tight window, widening only if context demands it. Never default Loki/Tempo panels to 24-hour full scans.

### 22.4. Measure the End-to-End Journey

Track time to open overview, time to identify service, time to load logs, time to open trace, query count, query p95 duration, errors/timeouts, and data completeness.

### 22.5. Minimize Clicks Without Skipping Evidence

Good links carry context straight to the right trace. Investigators must still verify trace ID, service, and timestamp before concluding.

## 23. Troubleshooting Across System Boundaries

| Boundary | Common Failure | Evidence |
|---|---|---|
| App → OTel SDK | No span/trace ID generated | App instrumentation diagnostics |
| Service → service | Context not propagated | Parent/child trace relationship |
| App → logs | Logs missing `trace_id` | Raw log record |
| App → metrics | Inconsistent labels | Prometheus series |
| Exporter → Prometheus | Exemplars dropped | Scrape/exemplar inspection |
| Collector → Tempo | Export failure/sampling | Collector logs/metrics |
| Loki → Grafana | Derived field mismatch | Loki query + field mapping |
| Tempo → Grafana | Wrong data source/search config | Trace query/permissions |
| Panel → link | Wrong placeholder/UID | Resolved URL |
| Viewer → datasource | RBAC/tenant denial | Role-specific test |

### 23.1. Debug Bottom-Up from Source

When links fail, first confirm `trace_id` exists in logs and the trace exists in Tempo. Only then inspect derived fields, data source mappings, and UI links. Never alter dashboards to mask instrumentation bugs.

### 23.2. Debug Top-Down from Destination

If manual trace ID lookup succeeds in Tempo while clicking from logs fails, the bug lies in extraction/linking/context rather than Tempo ingestion.

## 24. Incident Drill Walkthrough

1. Open Service Reliability Overview.
2. Select environment and time range.
3. Identify the service with rising error ratio.
4. Check request rate to confirm active traffic.
5. Inspect p95 and deployment annotations.
6. Open Service Detail via data link.
7. Narrow the time window around errors.
8. Pick an exemplar if present, or open Logs/Explore.
9. Filter logs by service, environment, and level.
10. Copy `trace_id` from a failing request log.
11. Open the trace in Tempo.
12. Inspect root/child spans, status, duration, and attributes.
13. Cross-check log messages against span error events.
14. Identify the failing or slow dependency/operation.
15. Propose next action and archive evidence.

### 24.1. Minimum Evidence

- Dashboard UID/revision;
- Environment/service/region;
- Absolute time range/timezone;
- Error ratio/RPS/p95;
- Redacted log timestamp/level/message;
- Trace ID and trace link;
- Failing/slow span;
- Query expressions and data source UIDs;
- Persona permissions used.

### 24.2. Conclusions Must Not Exceed Evidence

One failing trace does not prove every incident failure shares that exact cause. Corroborate against metric trends, multiple sample logs/traces, and deployment/dependency context.

## 25. Lab: Building the Metrics → Logs → Traces Flow

### 25.1. Prerequisites

- Lab or staging Grafana;
- Prometheus data source with HTTP metrics;
- Loki data source with structured logs;
- Tempo data source with traces;
- Demo app or telemetry fixture generating failing requests;
- OpenTelemetry SDK/Collector if available;
- Required Viewer/Editor accounts;
- Never execute against production without explicit authorization.

If any backend is absent, complete all verifiable pieces and mark unavailable integrations `BLOCKED`. Never mark `PASS` using imagined data.

### 25.2. Step A — Prepare a Controlled Failing Endpoint

Use a demo service endpoint simulating a dependency failure, e.g., payment timeout. Never inject errors into production services.

Record route template, expected status, service name, environment, region, and correlation/trace context.

### 25.3. Step B — Verify Trace Propagation

Send a request through `gateway → checkout → payment`. Confirm one shared trace ID spans all services with proper parent-child spans.

If traces split, fix instrumentation/propagation before proceeding.

### 25.4. Step C — Verify Logs

Open Loki Explore and filter by service/environment/time. Inspect raw logs for `trace_id`/`span_id`, timestamp, message, and status. Verify zero PII/secrets appear.

### 25.5. Step D — Verify Metrics

In Prometheus, verify request counters and duration histograms carry expected labels. Never add `trace_id` as a metric label. If using exemplars, confirm exemplars survive scrape/storage.

### 25.6. Step E — Build Overview Dashboard

Add RPS, error ratio, p95 latency, and service status/freshness panels. Use `environment`/`service` variables and a refresh interval aligned to scrape interval.

### 25.7. Step F — Add Service Drill-Down

Build a Table by service/status/region with Data links passing `environment`/`service`/`from`/`to` to Service Detail. Test as Viewer.

### 25.8. Step G — Configure Metrics-to-Trace

If exemplar support exists:

- Enable exemplar display on the panel;
- Map the exemplar trace ID label;
- Point to the Tempo data source UID;
- Click an exemplar marker;
- Verify the right trace opens.

If unavailable:

- Mark `BLOCKED/NOT AVAILABLE` for the exemplar path;
- Proceed with fallback via logs and trace search;
- Never stuff trace IDs into metric labels as a workaround.

### 25.9. Step H — Configure Loki Derived Field

Configure a matcher extracting trace ID from log records and linking to the Tempo data source. Verify field name, regex, data source UID, and display label for your version.

### 25.10. Step I — Configure Tempo Trace to Logs

Map service/environment attributes to Loki labels/fields; configure time shifts; enable trace ID filtering if supported. Open a trace and jump back to logs.

### 25.11. Step J — Rehearse a Failure

- Trigger a fresh failing request;
- Wait for telemetry ingestion;
- Spot the service on overview;
- Open its logs and trace;
- Match timestamps/trace ID/service;
- Identify the failing span;
- Document the evidence-backed cause.

### 25.12. Step K — Test Negative Cases

Test logs missing `trace_id`, uningested traces, expired retention traces, Viewer lacking Tempo access, wrong service variable, overly narrow time range, and malformed trace IDs.

Verify the UI clearly displays errors/No data rather than showing unrelated results as if linked cleanly.

### 25.13. Step L — Lab Report

| Criterion | Outcome | Evidence |
|---|---|---|
| Metrics overview | PASS/FAIL/BLOCKED | |
| Error ratio | PASS/FAIL/BLOCKED | |
| Service drill-down | PASS/FAIL/BLOCKED | |
| Variables/time context | PASS/FAIL/BLOCKED | |
| Exemplar path | PASS/FAIL/BLOCKED/N/A | |
| Loki query | PASS/FAIL/BLOCKED | |
| Trace ID extraction | PASS/FAIL/BLOCKED | |
| Logs → Tempo | PASS/FAIL/BLOCKED | |
| Tempo → logs | PASS/FAIL/BLOCKED/N/A | |
| Trace spans | PASS/FAIL/BLOCKED | |
| Viewer/RBAC | PASS/FAIL/BLOCKED | |
| Privacy | PASS/FAIL/BLOCKED | |
| Performance | PASS/FAIL/BLOCKED | |
| Negative cases | PASS/FAIL/BLOCKED | |

## 26. Integrated Acceptance Matrix

| ID | Check | PASS When |
|---|---|---|
| I-01 | Service naming | Metrics/logs/traces map cleanly |
| I-02 | Environment | Scope stays consistent |
| I-03 | Trace propagation | Parent/child span chain intact |
| I-04 | Log correlation | Logs carry `trace_id`/`span_id` |
| I-05 | Metrics | Request/error/latency metrics accurate |
| I-06 | Cardinality | `trace_id` never used as metric label |
| I-07 | Exemplars | Markers/links work where supported |
| I-08 | Overview | Error spike clearly visible |
| I-09 | Service detail | Links preserve service/time |
| I-10 | Loki | Query returns expected logs |
| I-11 | Derived field | Extracts trace ID accurately |
| I-12 | Tempo | Opens exact trace by ID |
| I-13 | TraceQL | Search filters accurately |
| I-14 | Trace to logs | Context/filters work where supported |
| I-15 | Time range | Incident window preserved cleanly |
| I-16 | Variables | Interpolation verified |
| I-17 | Tenant | Tenant scope never lost |
| I-18 | RBAC | Viewer sees only authorized sources |
| I-19 | Privacy | Zero PII/secrets leaked |
| I-20 | Retention | Trace/log retention limits understood |
| I-21 | Sampling | Sampling limits documented |
| I-22 | Clock | Timestamps sufficiently synchronized |
| I-23 | Performance | Queries/latency within budget |
| I-24 | Negative cases | Errors/No data distinguished |
| I-25 | Evidence | Trace/log/query/time context captured |

Outcomes must be backed by evidence. If exemplar support or a data source is missing, record `NOT APPLICABLE/BLOCKED` with justification rather than marking `PASS`.

## 27. Case Study: Rising Error Ratio Without Trace Links

The dashboard shows `checkout` error ratio rising. Logs record payment timeout errors, yet no Tempo link appears.

Layer-by-layer investigation:

1. Inspect raw logs to confirm `trace_id` exists.
2. If missing, check app instrumentation, context propagation, and log enrichment.
3. If present, look up the trace ID directly in Tempo.
4. If found in Tempo, check Loki derived field matcher and data source UID.
5. Test Viewer permissions and tenant context.
6. Check trace retention and time range.

If logs contain `trace_id` and Tempo resolves the trace manually while derived fields fail to show links, the bug is in extraction/linking. If Tempo lacks the trace, check sampling/export/retention before changing links.

## 28. Case Study: Trace Opens While Logs Are Empty

Possible causes:

- Log pipeline failed to enrich trace context;
- `trace_id` field sits elsewhere than the parser expects;
- Log labels differ on service/environment;
- Trace-to-logs mapping uses wrong attribute keys;
- Time shift too narrow;
- Tenant mismatch;
- Logs expired past retention or delayed in ingestion.

Run LogQL by service/time first without filtering by `trace_id`. If logs appear, inspect field structure. If none appear, check ingestion/retention/tenant. Only then re-add the `trace_id` filter.

Widen time shifts deliberately while watching scan cost. Never drop all filters just to "make something show up".

## 29. Case Study: Exemplar Points to a Nonexistent Trace

Possible causes:

- Exemplar recorded a `trace_id`, yet the trace was dropped by sampling;
- Tempo ingestion delay;
- Trace retention shorter than metrics retention;
- Wrong ID label mapping;
- Incomplete exemplar backend/storage path;
- Tenant or auth context mismatch.

Verify instrumentation sampling strategy, exporter/collector delivery, retention, mapping, and permissions. Keep fallback navigation via logs and communicate trace availability limits clearly.

Exemplars provide helpful pointers, never a guarantee that every metric point has a stored trace forever.

## 30. Pre-On-Call Workflow Checklist

- [ ] Operational questions and service owner defined.
- [ ] Consistent service naming across metrics/logs/traces.
- [ ] Environment/region attributes mapped cleanly.
- [ ] Trace context propagates across services.
- [ ] Logs include `trace_id`/`span_id` when a span is active.
- [ ] `trace_id` never placed in regular Prometheus labels.
- [ ] Exemplar support verified if used.
- [ ] Prometheus/Loki/Tempo data source UIDs stable.
- [ ] Query scopes and time ranges sensible.
- [ ] Overview displays RPS/error ratio/latency/freshness.
- [ ] Histogram p95 query follows proper semantics.
- [ ] Variables have safe defaults and interpolation.
- [ ] Service links preserve environment/time range.
- [ ] Loki derived fields extract trace IDs cleanly.
- [ ] Tempo trace detail opens matching traces.
- [ ] Trace to logs mappings accurate if enabled.
- [ ] Log/trace retention covers incident SLAs.
- [ ] Sampling limits documented.
- [ ] Clock synchronization verified.
- [ ] RBAC and tenant isolation tested as Viewer.
- [ ] No PII/secrets exposed in logs or URLs.
- [ ] Query performance/refresh fits system load.
- [ ] Negative cases behave clearly.
- [ ] Evidence allows full investigation replay.
- [ ] Owner and runbook exist for broken correlation.

## 31. Self-Assessment Exercises

### Exercise A — Three Signals

Metrics show rising error ratio; logs hold error messages; traces hold spans. What question does each signal answer and what are its limits?

### Exercise B — Cardinality

Why avoid adding `trace_id` as a label on `http_requests_total`? Describe how exemplars solve this instead.

### Exercise C — Context Propagation

Gateway and checkout record different trace IDs. List what to check in instrumentation and propagation.

### Exercise D — Structured Logs

Write a minimal JSON log record with `timestamp`, `service_name`, `environment`, `level`, `trace_id`, `span_id`, and `message`.

### Exercise E — LogQL

Write a query finding `checkout` error logs in `prod`, then filtering for a specific `trace_id`. Identify which fields are indexed labels vs. parsed fields.

### Exercise F — Derived Field

Logs include `trace_id` yet the `View trace` link does not appear. List five causes and how to verify the matcher.

### Exercise G — Exemplars

Exemplar markers appear, yet clicking opens No data. How do you check instrumentation, Prometheus, Tempo, mapping, retention, and tenancy?

### Exercise H — Trace to Logs

Traces open cleanly, yet logs are empty. How do you check service attribute mapping, time shifts, trace ID filtering, and Loki schema?

### Exercise I — Variables

A data link opens the detail dashboard with an empty `service` variable. Check URL interpolation, URL encoding, and target variable names.

### Exercise J — Security

Why do trace IDs still require access control even though they are not credentials? Explain URL/query-parameter risks.

### Exercise K — Sampling

Why can logs hold a trace ID while Tempo lacks the trace? Distinguish sampling, ingest delay, retention, and broken links.

### Exercise L — Incident Timeline

Design a time range to locate an error at `09:15:32Z` accounting for log buffering and minor clock skew. Which metadata should you record?

### Exercise M — Performance

Overview is fast while 24h log searches crawl. Propose ways to narrow scope without hurting investigation ability.

### Exercise N — Evidence

List sufficient evidence for another engineer to replay the journey from error panel to failing span.

### Exercise O — Root Cause Conclusion

One sample trace shows a payment timeout. What additional evidence is required before concluding payment caused the entire incident?

## 32. Key Takeaways

**A strong investigation workflow bridges broad scope to request-level proof.** Metrics identify magnitude and timing; logs expose events and context; traces reveal execution paths and durations. Grafana connects them via variables, data links, exemplars, Loki derived fields, and Tempo Trace to logs.

Correlation holds only when service/environment naming aligns, trace context propagates, logs retain `trace_id`/`span_id`, exemplars are preserved where used, and data source permissions/tenant contexts are enforced. Avoid high-cardinality `trace_id` metric labels, keep secrets/PII out of logs, and never assume every exemplar resolves to a stored trace given sampling and retention.

Practice stepping from overview to service detail, logs, traces, and spans; preserve time range and context at every step; verify queries and permissions as Viewer; and capture evidence reproducible by peers. **The goal is not merely opening a trace, but binding the exact trace to the exact error, service, timestamp, and corroborating proof.**
