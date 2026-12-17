# Integrating Jaeger with Grafana and Navigating Between Metrics, Logs, and Traces

Jaeger stores and queries traces; Grafana provides an investigation workspace where operators can place traces alongside metrics and logs. When properly integrated, an anomaly on a Prometheus chart can lead to a representative request trace, a span can open related logs in Loki or Splunk, and a log line containing a Trace ID can jump back to the exact trace in Jaeger. These links shorten context switching across the three observability signals.

Each data source's role must be clearly distinguished. The Jaeger data source in Grafana handles trace and service dependency queries; it does not replace metrics or logs data sources. Prometheus continues serving time series, and Loki or Splunk serves log events. Grafana configures links between them using span attributes, metric labels, Trace IDs, and time windows. Thus, integration is not merely entering a Jaeger URL: instrumentation must emit consistent correlation identifiers, data sources must map matching UIDs, and backends must hold the corresponding data.

This lesson walks through connecting Grafana to Jaeger v2 Query, provisioning data sources via YAML, enabling Node Graph, configuring trace-to-logs and trace-to-metrics, building logs-to-traces links via derived fields, and metrics-to-traces via Prometheus exemplars. Finally, you will assemble an investigation flow from an anomalous metric to traces and logs, and troubleshoot common issues involving networking, UIDs, time ranges, labels, sampling, and dependency data.

## Learning Objectives

After this lesson, you will be able to:

- Describe the roles of Jaeger, Grafana, Prometheus, and Loki/Splunk in an observability workflow.
- Connect the Jaeger data source to the Jaeger v2 HTTP Query endpoint.
- Distinguish the OTLP ingestion port from the HTTP Query port serving Grafana.
- Search traces by service, operation, tags, duration, or Trace ID in Grafana Explore.
- Display Node Graph and dependency graphs over a time range.
- Configure navigation from spans to logs using trace-to-logs.
- Configure navigation from spans to metrics using trace-to-metrics.
- Create links from log lines back to Jaeger using Loki derived fields.
- Create links from metric exemplars to Jaeger using Prometheus exemplar destinations.
- Provision data sources with stable UIDs and file-managed configuration.
- Verify propagation of Trace ID, service name, pod, namespace, and timestamps across signals.
- Diagnose link failures, access permissions, time ranges, and incomplete data.

## 1. Three-Signal Integration Architecture

An observability system typically relies on three complementary data types:

| Signal | Common Backend | Core Question |
|---|---|---|
| Metrics | Prometheus or PromQL-compatible backend | What is increasing, decreasing, or breaching thresholds? |
| Logs | Loki, Splunk, or another log backend | What event did a component record? |
| Traces | Jaeger v2 | Which services/spans did a request traverse and where was time spent? |

Grafana connects to each backend via a dedicated data source. The Jaeger data source queries traces via Jaeger Query; Prometheus queries time series; Loki queries log streams. Grafana links them together through correlation settings.

```mermaid
flowchart TB
    A["Application instrumented with OpenTelemetry"]
    A -->|OTLP spans| J["Jaeger v2 Collector"]
    A -->|Metrics| P["Prometheus"]
    A -->|Logs with Trace ID| L["Loki / Splunk"]
    J --> S[("Jaeger trace storage")]
    S --> Q["Jaeger Query"]
    G["Grafana"] -->|Jaeger data source| Q
    G -->|Prometheus data source| P
    G -->|Loki / Splunk data source| L
    P -. "Exemplar: metric → trace" .-> G
    L -. "Derived field: log → trace" .-> G
    Q -. "Span → logs / metrics" .-> G
```

A typical investigation flow:

1. A Prometheus dashboard shows P95 latency increasing for the checkout service.
2. The operator selects an exemplar or opens Explore to find a representative request.
3. Grafana opens the Trace ID in Jaeger.
4. The trace shows that the span calling payment accounts for most of the duration.
5. From that span, the operator opens logs for the same service/pod and time range.
6. Log lines carrying the Trace ID can link back to the trace to inspect the full request.

### Prerequisites for Data Correlation

For links to work, several attributes must align:

- Trace ID is propagated across the request and written into logs.
- Spans carry a stable `service.name`.
- Resource attributes such as namespace, pod, cluster, and service are recorded consistently.
- Metrics carry labels matching the attributes used by trace-to-metrics.
- Log timestamps fall close enough to span times; otherwise adjust time shifts.
- The trace still exists in Jaeger storage when the user clicks the link.

A Grafana link only builds a query or opens the target data source. It does not synthesize missing traces, logs, or metrics.

## 2. Distinguishing Jaeger OTLP Ports and Query Ports

Jaeger v2 receives traces and serves queries through different components and ports. Grafana needs the Query service address, not the OTLP receiver address.

| Function | Common Port | Client |
|---|---:|---|
| OTLP gRPC receiver | 4317 | SDK/Collector sending spans |
| OTLP HTTP receiver | 4318 | SDK/Collector sending spans |
| Jaeger Query HTTP | 16686 | Grafana Jaeger data source and Jaeger UI |
| Jaeger Query gRPC | 16685 | Clients using the Query gRPC API |

In Grafana, the URL typically looks like:

```text
http://jaeger-query.observability.svc.cluster.local:16686
```

Use a hostname and port reachable by the Grafana server. If Grafana runs inside a container or Kubernetes, `localhost` refers to the Grafana container/pod itself; it does not point to another Jaeger container automatically.

Do not append `/api` to the data source URL. Grafana calls the required endpoints itself. If Jaeger sits behind a reverse proxy with a base path, proxy configuration and URL must match the published path; do not guess endpoints.

### Access Mode and Network Path

With proxy access mode, the Grafana backend sends requests to Jaeger. Therefore, network traffic must be allowed from the Grafana server/pod to Jaeger Query. The user's browser does not necessarily need direct access to Jaeger.

If Grafana cannot resolve the service DNS or is blocked by a NetworkPolicy, Save & test will time out even though Jaeger is healthy in the cluster. Test connectivity from the actual Grafana runtime environment, not just from an admin laptop.

## 3. Adding the Jaeger Data Source in Grafana

The Jaeger data source is built into current Grafana OSS/Enterprise releases; depending on version, the plugin may be bundled with Grafana or updated independently. Check the Data sources/Plugins page of your running version if Jaeger is not listed.

UI configuration steps:

1. Open **Connections → Data sources**.
2. Click **Add data source**.
3. Search for and select **Jaeger**.
4. Give it an identifiable name, e.g., `Jaeger - Observability`.
5. Enter the Query service URL, e.g., `http://jaeger-query.observability.svc.cluster.local:16686`.
6. Choose the appropriate access mode; server/proxy access is normally used.
7. Configure authentication, custom headers, or TLS if Jaeger Query is behind a protected proxy.
8. Click **Save & test**.
9. Confirm Grafana reports the data source is working.

The Jaeger data source is primarily for trace queries. Grafana does not use this data source to query metrics or logs; configure Prometheus and Loki/Splunk separately.

### Authentication and TLS

The Grafana Jaeger data source supports authentication methods such as Basic Auth, forwarding OAuth identity, and custom HTTP headers. You can configure TLS client certificates, CA certificates, and server names under Additional settings.

Operational principles:

- Use credentials with only the trace-read permissions required.
- Store passwords/tokens in secure fields or secret management, never in dashboard JSON.
- Use valid CAs/certificates when Jaeger Query is protected by TLS.
- Do not enable Skip TLS verify in production; that option is only for controlled testing.
- If a proxy requires custom headers, confirm they are sent server-side by Grafana.

## 4. Searching and Viewing Traces in Grafana Explore

Once the data source connects successfully, open **Explore** and select Jaeger. The query editor supports key query types:

| Query type | Purpose |
|---|---|
| Search | Search traces by service, operation, tags, and duration |
| TraceID | Open a specific trace by Trace ID |
| Dependency graph | Display service relationships over a time range |
| Import trace | Upload a Jaeger-formatted trace JSON file for viewing |

### Searching by Service and Operation

Select Search, then fill in:

- Service Name: service to investigate.
- Operation Name: specific operation or All.
- Tags: conditions in logfmt syntax.
- Min Duration/Max Duration: duration bounds.
- Limit: maximum number of traces returned.

Example tags:

```text
error=true http.status_code=500
```

You can search for traces with a specific database statement:

```text
db.system.name=postgresql db.operation.name="SELECT"
```

Tag names must match span data stored by Jaeger. Do not rely on memory for attribute names if instrumentation changed schemas; open a sample trace to verify.

### Querying by Trace ID

Select TraceID and enter a valid Trace ID. This is the fastest path when you already have an ID from logs, alert annotations, or exemplars.

The Trace ID must be a valid hexadecimal string matching the trace data format. If using a dashboard variable, verify the variable is non-empty and free of trailing whitespace.

### Using Template Variables in Dashboards

The Jaeger query editor supports template variables in fields such as service, operation, Trace ID, tags, and duration. For example:

```text
$service
${trace_id}
```

A dashboard can let users pick a service, then pick an operation, and view matching traces within the same time range. Ensure parent variables are selected before dependent variables and variable queries return real values from Jaeger.

## 5. Displaying Node Graph and Service Dependency Graph

Grafana has two trace-related graph views to distinguish.

### Node Graph in Trace View

Node Graph can be enabled in the Jaeger data source settings. When enabled, Grafana renders the service/span relationship structure above the trace view. This gives a quick overview of which components a request traversed.

Configuration:

```yaml
jsonData:
  nodeGraph:
    enabled: true
```

Node Graph may be disabled by default. If the trace view only displays the timeline, check this setting.

### Dependency Graph by Time Range

The Jaeger query editor includes a Dependency graph query type to show relationships between services over a time window. Grafana uses the dashboard's time range to query dependency data from Jaeger and render it as a Node Graph:

- Nodes represent services.
- Edges represent calls between services.
- Edge labels show aggregated call counts in the dataset.

The Jaeger instance must have dependency data for the selected time window. With distributed storage, this data may require a Spark/Flink aggregation job or dedicated aggregation pipeline. If the graph is empty, do not conclude there are no inter-service calls; check dependency processing and the time window.

The `/api/dependencies` endpoint is used by Grafana's Jaeger integration for the dependency graph. It is an internal endpoint of the Jaeger UI/API surface; avoid building external integrations coupled to this internal endpoint when a more suitable stable API exists.

## 6. Navigating from Traces to Logs

Trace-to-logs lets users select a span and open related log entries. In the Jaeger data source, this lives in the Trace to logs section.

Two configuration styles exist:

- **Simple configuration:** builds log queries from tags mapped from span/resource attributes.
- **Custom query:** lets you write a custom query for the target data source using trace/span template variables.

The Jaeger data source supports selecting target log data sources such as Loki or Splunk depending on current capabilities. Verify the running plugin type and version before deployment.

### Tag Mapping and Time Shift

Suppose a span has these attributes:

```text
service.name = checkout
k8s.namespace.name = production
k8s.pod.name = checkout-7c9f6d9d5f-abc12
```

In the log backend, the corresponding fields might be named:

```text
service_name
namespace
pod
```

Mapping configuration ensures Grafana uses the log backend's exact label names:

| Span/resource attribute | Log label |
|---|---|
| service.name | service_name |
| k8s.namespace.name | namespace |
| k8s.pod.name | pod |

Span start/end time shifts expand or offset the log window around the span's duration. For example:

- Start shift: -2m
- End shift: 2m

This window helps capture logs whose timestamps skew slightly from spans due to buffering, clock skew, or log pipeline lag. If set too wide, log queries may return excessive results.

Enable **Filter by trace ID** when logs include the corresponding Trace ID field. You can also enable Filter by span ID if logs contain Span IDs and you need to narrow down to a single span.

### Example Jaeger Data Source Provisioning

The following example references a Loki data source with UID `loki-ds`. Replace UIDs and labels to match your real environment:

```yaml
apiVersion: 1

datasources:
  - name: Jaeger
    type: jaeger
    uid: jaeger-ds
    url: http://jaeger-query.observability.svc.cluster.local:16686
    access: proxy
    jsonData:
      tracesToLogsV2:
        datasourceUid: loki-ds
        spanStartTimeShift: '-2m'
        spanEndTimeShift: '2m'
        tags:
          - key: service.name
            value: service_name
          - key: k8s.namespace.name
            value: namespace
          - key: k8s.pod.name
            value: pod
        filterByTraceID: true
        filterBySpanID: false
      nodeGraph:
        enabled: true
```

This is a simple configuration example. If the log backend needs custom query syntax or filtering on other fields, enable custom query and use span variables such as `${__span.traceId}`, `${__span.spanId}`, `${__span.name}`, `${__span.tags.method}`, or `${__tags}`. When provisioning via YAML, escape dollar signs per Grafana provisioning rules, e.g., `$${__span.traceId}`.

The link only appears when required variables resolve to values and the log backend contains matching data. If a span lacks `service.name` or a pod tag required by the query, the link may not render or may return empty results.

## 7. Navigating from Logs to Traces Using Loki Derived Fields

The reverse direction is log-to-trace: an operator is inspecting a log line in Loki and wants to open the corresponding trace. This is configured on the Loki data source using **Derived fields**.

Applications should write the Trace ID into structured logs, for example:

```text
level=error service_name=checkout trace_id=4bf92f3577b34da6a3ce929d0e0e4736 message="payment authorization timed out"
```

JSON logs can also be used:

```json
{
  "level": "error",
  "service_name": "checkout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "message": "payment authorization timed out"
}
```

In the Loki data source, add a derived field:

- Name: TraceID.
- Type: Regex in log line.
- Regex: matches the Trace ID and has exactly one capture group.
- Internal link: enabled.
- Data source: Jaeger.
- Query/URL: value extracted from the log line.

Provisioning example:

```yaml
apiVersion: 1

datasources:
  - name: Loki
    type: loki
    uid: loki-ds
    url: http://loki.observability.svc.cluster.local:3100
    access: proxy
    jsonData:
      derivedFields:
        - datasourceUid: jaeger-ds
          matcherRegex: 'trace_id=([0-9a-fA-F]{16,32})'
          name: TraceID
          url: '$${__value.raw}'
          urlDisplayLabel: 'Open in Jaeger'
```

The UID `jaeger-ds` must match the Jaeger data source's UID. If logs use JSON, adjust the regex to match that format, e.g.:

```text
"trace_id"\s*:\s*"([0-9a-fA-F]{16,32})"
```

A derived field only extracts a value and builds a link. It does not create traces. If the Trace ID does not exist in Jaeger or has passed retention, Grafana can still open Jaeger, but the result will be empty.

A log line with only a Trace ID is usually enough to open the trace; to target a specific span, applications can also log Span ID and configure a separate derived field. Do not combine multiple capture groups into one derived field, because Grafana uses the first capture group as the value.

## 8. Navigating from Traces to Metrics

Trace-to-metrics allows users to select a span and run one or more related metrics queries. Metrics are still fetched from Prometheus or a compatible data source; the Jaeger data source only supplies span context to construct the link.

Suppose a span has:

```text
service.name = checkout
k8s.pod.name = checkout-7c9f6d9d5f-abc12
cluster = prod-a
```

The metrics backend has labels:

```text
service
pod
cluster
```

Mapping configuration:

| Span attribute | Metric label |
|---|---|
| service.name | service |
| k8s.pod.name | pod |
| cluster | cluster |

Then create a linked query using `$__tags`:

```promql
sum(rate(http_server_requests_total{$__tags}[5m]))
```

This query only works if the metrics backend has `http_server_requests_total` and the mapped labels exist. You can add queries for error rates or histogram quantiles depending on your metrics schema.

### Provisioning Configuration

```yaml
jsonData:
  tracesToMetrics:
    datasourceUid: prometheus-ds
    spanStartTimeShift: '-2m'
    spanEndTimeShift: '2m'
    tags:
      - key: service.name
        value: service
      - key: k8s.pod.name
        value: pod
      - key: cluster
    queries:
      - name: 'Request rate'
        query: 'sum(rate(http_server_requests_total{$$__tags}[5m]))'
      - name: '5xx rate'
        query: 'sum(rate(http_server_requests_total{status_code=~"5..",$$__tags}[5m]))'
```

The UID `prometheus-ds` must match the Prometheus data source. `$$__tags` is escaped for provisioning; when executed, Grafana replaces it with label matchers extracted from the span.

### Time Shift

Spans have their own start/end times; metrics queries need an adequate window for comparison with the request. Use time shift to widen the query window around the span. If the window is too narrow, metrics may lack enough data points to compute rates or quantiles.

### Trace-to-Metrics Does Not Generate Metrics

This link only runs queries over metrics that have already been collected. It does not convert spans into metrics. To generate RED metrics from traces, you need a pipeline such as the OpenTelemetry SpanMetrics Connector or Jaeger Service Performance Monitoring fitting your architecture. Prometheus will then have time series for Grafana to query.

## 9. Navigating from Metrics to Traces Using Prometheus Exemplars

An exemplar is a sample trace attached to a metric measurement within a time interval. It lets users look at an aggregated chart and jump to a specific request representing a data point.

For instance, a latency histogram can store an exemplar carrying the Trace ID of a slow request. Grafana renders exemplars on the chart; users click an exemplar to open the trace in Jaeger.

### Prerequisites

- Prometheus must ingest and store exemplars.
- Metric exposition/client libraries must emit exemplars in a supported format.
- Exemplars must include a Trace ID.
- The Grafana Prometheus data source must map the Trace ID field to the Jaeger data source UID.
- The corresponding trace must exist in Jaeger storage.

In the Prometheus data source, configure the exemplar destination:

```yaml
jsonData:
  exemplarTraceIdDestinations:
    - datasourceUid: jaeger-ds
      name: traceID
```

The name `traceID` must match the label holding the Trace ID inside the exemplar. If instrumentation/exporters use `trace_id`, set `name: trace_id` accordingly.

After configuring, open Explore or a dashboard with a Prometheus query containing exemplars. Select an exemplar marker on the graph and click the Jaeger data source link to open the trace.

### Data Flow Example

```text
http_server_request_duration_seconds_bucket{
  service="checkout",
  le="0.5"
} 42 # {traceID="4bf92f3577b34da6a3ce929d0e0e4736"} 0.42
```

This illustrates the exposition format with an exemplar. Exact syntax and exemplar emission depend on client libraries, OpenMetrics/Prometheus scrape configuration, and backend versions. Inspect the actual metrics endpoint to confirm Trace IDs are emitted.

Not every data point carries an exemplar. Exemplars are representative samples selected by instrumentation/client libraries; do not expect every request to produce an exemplar or treat them as a replacement for trace storage.

## 10. Provisioning All Data Sources with YAML

Provisioning keeps UIDs and links consistent across environments. Provisioning files are typically placed in Grafana's configuration directory, e.g.:

```text
/etc/grafana/provisioning/datasources/
```

You can separate files for Jaeger, Loki, and Prometheus or combine them into one file. What matters is that referenced UIDs match.

Example Jaeger data source configuration:

```yaml
apiVersion: 1

datasources:
  - name: Jaeger
    type: jaeger
    uid: jaeger-ds
    url: http://jaeger-query.observability.svc.cluster.local:16686
    access: proxy
    isDefault: false
    jsonData:
      nodeGraph:
        enabled: true
      traceIdTimeParams:
        enabled: true
      spanBar:
        type: Duration
      tracesToLogsV2:
        datasourceUid: loki-ds
        spanStartTimeShift: '-2m'
        spanEndTimeShift: '2m'
        tags:
          - key: service.name
            value: service_name
          - key: k8s.namespace.name
            value: namespace
          - key: k8s.pod.name
            value: pod
        filterByTraceID: true
        filterBySpanID: false
      tracesToMetrics:
        datasourceUid: prometheus-ds
        spanStartTimeShift: '-2m'
        spanEndTimeShift: '2m'
        tags:
          - key: service.name
            value: service
          - key: k8s.pod.name
            value: pod
          - key: cluster
        queries:
          - name: 'Request rate'
            query: 'sum(rate(http_server_requests_total{$$__tags}[5m]))'
```

The Loki file must carry the referenced UID:

```yaml
apiVersion: 1

datasources:
  - name: Loki
    type: loki
    uid: loki-ds
    url: http://loki.observability.svc.cluster.local:3100
    access: proxy
    jsonData:
      derivedFields:
        - datasourceUid: jaeger-ds
          matcherRegex: 'trace_id=([0-9a-fA-F]{16,32})'
          name: TraceID
          url: '$${__value.raw}'
          urlDisplayLabel: 'Open in Jaeger'
```

The Prometheus file must declare the exemplar destination:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus
    type: prometheus
    uid: prometheus-ds
    url: http://prometheus.observability.svc.cluster.local:9090
    access: proxy
    jsonData:
      exemplarTraceIdDestinations:
        - datasourceUid: jaeger-ds
          name: traceID
```

The URLs above are examples for Kubernetes service DNS. Replace namespaces, service names, ports, labels, and queries to match your environment.

### Managing Provisioning Changes

- Provisioned data sources are typically read-only in the UI.
- Update provisioning files and reload/restart Grafana per your deployment mechanism.
- UID is a stable identifier; do not change UIDs arbitrarily while dashboards, derived fields, or exemplars reference them.
- Never store plain-text passwords/tokens in Git.
- Use secret management or appropriate `secureJsonData` mechanisms.
- Check Grafana logs for invalid YAML, duplicate UIDs, or unloaded data sources.

## 11. Organizing Dashboards for Investigation Workflows

A well-designed dashboard places metrics and trace links where operators can easily transition between them.

Example layout:

```text
Dashboard: Checkout Service Health

Row 1 - Golden signals
  - Request rate
  - Error rate
  - P50 / P95 / P99 latency

Row 2 - Resource context
  - CPU / memory
  - Pod restarts
  - Queue depth

Row 3 - Trace investigation
  - Jaeger search link
  - Recent exemplar traces
  - Service dependency graph

Row 4 - Logs
  - Error logs by service/pod
  - Trace ID links
```

Metrics panels should use the Prometheus data source. Logs panels should use Loki/Splunk. Trace search or TraceID panels use Jaeger. Do not build a Jaeger panel to query metrics or logs, because the Jaeger data source does not execute those query types.

### Dashboard Variables

Commonly useful variables:

- `service`: service name.
- `namespace`: Kubernetes namespace.
- `pod`: pod name.
- `cluster`: cluster.
- `environment`: environment.

Keep label names consistent across metrics and logs. If metrics use `service` while spans use `service.name`, map them explicitly in trace-to-metrics; there is no need to rewrite your entire telemetry schema just to make links work.

### Choosing Time Ranges

When transitioning from metrics to traces, the dashboard time range bounds the trace set. When opening logs from a span, Grafana uses span start/end plus time shifts. When opening metrics from a span, time shifts create a wider measurement window to inspect trends.

Avoid using an overly wide time range for every step. Trace search, log queries, and PromQL have different query costs; narrow down service, pod, and time once the investigation scope is known.

## 12. Real-World Investigation Workflow: metric → trace → log → metric

Suppose a dashboard shows checkout P95 latency spiking after a deployment.

**Step 1 — Confirm the anomaly with metrics.**

Open the request duration panel and inspect P50/P95/P99, request rate, and error rate. Select the right service, namespace, and time range. Identify when the spike began.

**Step 2 — Pick an exemplar or open trace search.**

If Prometheus has exemplars, pick a representative exemplar to open its Trace ID in Jaeger. If no exemplars exist, open Grafana Explore with Jaeger and search by service, operation, duration, or error tags in the same time window.

**Step 3 — Analyze the trace.**

Inspect the root span, critical path, span durations, error status, and downstream calls. Identify spans with long durations or error statuses. Confirm service name, pod, and namespace from resource/span attributes.

**Step 4 — Open logs from the span.**

Select Logs for this span. Grafana uses mapped tags, Trace ID, and time shifts to query Loki/Splunk. Look for timeouts, retries, database errors, or downstream messages.

**Step 5 — Jump back to the trace from logs.**

If a log line contains a Trace ID, click the TraceID field created by the derived field. Grafana switches to the Jaeger data source and queries the exact trace. This is useful when logs are shared in an incident channel or when investigations start from Explore logs.

**Step 6 — Compare against metrics.**

From the span, open Metrics for this span. Run request rate, error rate, or latency queries by service/pod. Determine whether the issue is isolated to one pod or widespread across the service.

**Step 7 — Conclude from evidence.**

Combine metrics, logs, and traces to pinpoint the component causing the slowdown. Metrics reveal scope and trends; traces reveal the request execution path; logs provide concrete event messages.

## 13. Verifying Instrumentation for Correlation

Grafana can only link signals when telemetry includes the corresponding data. Standardize resource attributes and log context at the application level.

### Trace Context in Logs

Applications should log Trace ID and Span ID from the active context:

```json
{
  "timestamp": "2026-12-08T10:15:30.123Z",
  "severity": "ERROR",
  "service.name": "checkout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment authorization timed out"
}
```

Field names must match the regex/derived field. If some services log `traceId` while others log `trace_id`, configure multiple derived fields or standardize the format.

### Resource Attributes

Prefer stable attributes:

- `service.name`
- `service.namespace`
- `deployment.environment.name`
- `k8s.namespace.name`
- `k8s.pod.name`
- `host.name`
- `cloud.region`

Do not use request ID, user ID, or URLs containing dynamic IDs as unbounded-cardinality metric labels. Those values may be appropriate in spans/logs for controlled filtering, but should not automatically become metric labels.

### Time Synchronization

Traces, logs, and metrics need a shared time reference. Synchronize NTP across nodes/container hosts and verify timestamp timezones. If logs are buffered or shipped late, time shifts can widen queries, but cannot fix large clock skew or malformed timestamps.

## 14. Security When Connecting Grafana to Jaeger

Traces and logs can hold sensitive data in attributes, events, or messages. Protect both the network path and telemetry contents:

- Allow only the Grafana server to access the Query endpoint via network policies or a controlled proxy.
- Enable TLS/mTLS when traffic traverses untrusted networks.
- Use Basic Auth/OAuth/custom headers per your environment's authentication policy.
- Store credentials in a secret store, not in dashboard JSON or repositories.
- Enforce RBAC in Grafana and the Jaeger gateway/proxy.
- Never write tokens, passwords, session IDs, or personal data into spans/logs.
- Restrict who can view traces containing business payloads.
- Do not share dashboard URLs containing variables or queries with sensitive data outside the team.

If Grafana uses proxy access mode, requests travel from the Grafana backend to Jaeger. Secure the server-to-server path as well; hiding the Jaeger URL from the browser does not substitute for authentication.

## 15. Troubleshooting Integration Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Save & test times out or connection refused | Grafana server cannot reach Jaeger Query | Check service DNS, port 16686, firewall, and NetworkPolicy |
| Save & test returns 404 | URL includes an incorrect path, e.g., appended `/api` | Use the base Query URL and let Grafana call APIs |
| 401/403 | Missing or invalid authentication/header | Check Basic Auth, OAuth forwarding, and custom headers |
| TLS/x509 error | CA, hostname, or certificate mismatch | Configure valid CA/server name and certificate |
| Service/operation dropdowns empty | Query endpoint unreachable or time/data issue | Check Save & test, Query logs, and service data |
| Search returns no traces | Wrong time range, service, tags, or duration | Expand time range and verify logfmt tags |
| TraceID query returns empty | Unresolved variable or invalid ID | Check hex Trace ID and dashboard variable |
| Trace-to-logs link missing | Missing tag mapping or span lacks attribute | Open span to inspect attributes/resources and mapping |
| Trace-to-logs opens logs with no lines | Time shift too narrow, different log label, or Trace ID not logged | Check log schema, time range, and `filterByTraceID` |
| Log line has no Jaeger link | Derived field regex does not match or wrong UID | Use Show example log message and verify `datasourceUid` |
| Log link opens Jaeger with empty trace | Trace was not ingested or exceeded retention | Verify Trace ID in Jaeger Query |
| Trace-to-metrics has no results | Labels do not match or metric does not exist | Check mapping and run query directly in Prometheus |
| Metrics have no exemplars | Client/exporter not emitting or Prometheus not storing exemplars | Check instrumentation, exposition, and exemplar settings |
| Exemplar opens wrong data source | Wrong UID or exemplar label name | Check `datasourceUid` and `name` |
| Dependency graph empty | Jaeger lacks dependency data for time range | Check dependency aggregation and time window |
| Cannot edit settings in UI | Data source is provisioned | Edit provisioning file and reload Grafana |

### Isolation Workflow

1. Test the Jaeger Query endpoint from the Grafana server.
2. Run Save & test.
3. Open Jaeger Explore and look up a known Trace ID.
4. Confirm the span contains the attributes used for correlation.
5. Verify log lines contain a properly formatted Trace ID.
6. Run the log query directly in Loki/Splunk.
7. Run the metrics query directly in Prometheus.
8. Inspect exemplars in the metric data.
9. Verify UIDs of all referenced data sources.
10. Cross-check time ranges and time shifts.
11. Check Jaeger dependency data if Node Graph/dependency graph is empty.
12. Inspect Grafana server logs and Jaeger Query logs for HTTP statuses and upstream errors.

Do not repeatedly tweak regexes or widen time ranges before determining whether the failure lies in the data source, data presence, or UIDs. Test each layer using a known sample Trace ID.

## 16. Hands-on Lab: Building Metric, Log, and Trace Links

Goal: configure a bidirectional investigation workflow across Prometheus, Loki, and Jaeger.

### Phase A — Prepare Telemetry

1. Run Jaeger v2 Query and confirm the HTTP endpoint is reachable.
2. Run Prometheus and Loki.
3. Instrument a demo service with OpenTelemetry.
4. Send traces with service name `checkout-lab`.
5. Write Trace IDs into structured logs.
6. Create request counter/histogram metrics with `service`, `pod`, and `cluster` labels.
7. Emit exemplars containing Trace IDs if supported by the client/exporter.
8. Confirm traces, logs, and metrics all contain data.

### Phase B — Provision Data Sources

1. Create Jaeger data source with UID `jaeger-ds`.
2. Create Loki data source with UID `loki-ds`.
3. Create Prometheus data source with UID `prometheus-ds`.
4. Configure Jaeger `tracesToLogsV2` referencing `loki-ds`.
5. Configure Jaeger `tracesToMetrics` referencing `prometheus-ds`.
6. Configure Loki derived field referencing `jaeger-ds`.
7. Configure Prometheus exemplar destination referencing `jaeger-ds`.
8. Reload Grafana and verify data source provisioning.

### Phase C — Verify Each Direction

- Open a Jaeger trace, select a span, and open Logs for this span.
- Open the same trace and run the linked metrics query.
- Open a Loki log line containing `trace_id` and click Open in Jaeger.
- Open a Prometheus panel with exemplars and click the Trace ID link.
- Open Dependency graph over a time range with data.

### Phase D — Inject a Test Incident

1. Generate a high-latency request in the demo service.
2. Confirm P95 rises in Prometheus.
3. Pick an exemplar or search traces by service/duration.
4. Open the trace and identify the slow span.
5. Open logs around the span.
6. Identify the error message or downstream delay.
7. Jump back from the log to the trace and verify the Trace ID.
8. Open metrics by service/pod to determine the blast radius.

Expected outcome: you can transition from metrics to traces, from traces to logs/metrics, and from logs back to traces using the configured UIDs and correlation fields.

## 17. Pre-Production Checklist

- [ ] Jaeger data source uses the right Query HTTP endpoint, typically port 16686.
- [ ] Grafana server has network access to Jaeger Query.
- [ ] URL does not contain a manually appended `/api` path.
- [ ] Save & test succeeds.
- [ ] Jaeger, Loki, and Prometheus have stable UIDs.
- [ ] Jaeger `tracesToLogsV2` references the exact Loki UID.
- [ ] Jaeger `tracesToMetrics` references the exact Prometheus UID.
- [ ] Loki derived field references the exact Jaeger UID.
- [ ] Prometheus exemplar destination references the exact Jaeger UID.
- [ ] Trace ID is written into structured logs.
- [ ] Derived field regex matches the log format and has one capture group.
- [ ] Span/resource attributes match log labels and metric labels.
- [ ] Time shift fits clock behavior and log pipeline lag.
- [ ] Metrics actually emit exemplars if metric-to-trace is needed.
- [ ] Jaeger has dependency data if the dependency graph is needed.
- [ ] Authentication/TLS is properly configured.
- [ ] Credentials are not committed to repositories.
- [ ] Data source provisioning is managed as versioned configuration.
- [ ] All directions—metric → trace, trace → logs, trace → metrics, and logs → trace—have been tested.

## Conclusion

Integrating Jaeger with Grafana works smoothly when each data source keeps its proper role and links share consistent identifiers. The Jaeger data source queries traces; Prometheus supplies metrics; Loki or Splunk supplies logs. Grafana connects them via trace-to-logs, trace-to-metrics, Loki derived fields, and Prometheus exemplars. For a reliable workflow, configure the Query endpoint accurately, maintain consistent UIDs, standardize Trace ID/service/pod attributes, align time ranges, and verify data in each backend. Once connected, operators can move from a metric symptom to a request trace, from a span to logs, and back to the trace to pinpoint root causes.

## References

- [Grafana — Jaeger Data Source](https://grafana.com/docs/grafana/latest/datasources/jaeger/)
- [Grafana — Configure the Jaeger Data Source](https://grafana.com/docs/grafana/latest/datasources/jaeger/configure/)
- [Grafana — Jaeger Query Editor](https://grafana.com/docs/grafana/latest/datasources/jaeger/query-editor/)
- [Grafana — Troubleshoot Jaeger Data Source Issues](https://grafana.com/docs/grafana/latest/datasources/jaeger/troubleshooting/)
- [Grafana — Configure the Loki Data Source and Derived Fields](https://grafana.com/docs/grafana/latest/datasources/loki/configure/)
- [Grafana — Configure the Prometheus Data Source and Exemplars](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/)
- [Grafana — Introduction to Exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/)
- [Jaeger v2.23 — APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
