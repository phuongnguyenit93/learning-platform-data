# Going from Trace to Log by Service, Identifier, and Time

## 1. The Investigation Problem

A payment request passes through the API gateway, checkout service, payment service, database, and an external provider. Grafana Tempo displays a trace with a checkout root span and a child span calling payment. One span is unusually prolonged. The on-call engineer wants to open related logs to see what the service recorded: timeout, retry, HTTP status, or database error.

To go from trace to log accurately, three groups of information must be combined:

- **Service/resource:** service name, namespace, cluster, pod, or environment.
- **Identifier:** trace ID to find logs across the entire trace; span ID to narrow down to a single span if logs record span IDs.
- **Time:** span start/end and a buffer window to offset differences between span timing and log timestamps.

Selecting the right time range alone is not enough. A query may return logs from multiple services at the same time. Filtering only by service is also insufficient if the service logs thousands of concurrent requests. Identifiers and metadata must match Loki's actual schema.

This lesson belongs to the **Signal Correlation** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module teaches how to design Grafana dashboards to query and visualize **metrics, logs, traces** from **Prometheus, Loki, Tempo**, or compatible sources; learners use **Explore, panels, variables, transformations, signal correlation, access control, and provisioning** to analyze incidents.

### Learning Objectives

After this lesson, learners can:

1. Open logs from a span in the trace view.
2. Configure **Trace to logs** on the Tempo data source to query Loki.
3. Map span/resource attributes to the exact Loki stream labels.
4. Choose time shifts appropriate to actual timestamps.
5. Distinguish filtering by **trace ID** from filtering by **span ID**.
6. Write custom LogQL queries using template variables from the trace/span.
7. Distinguish indexed labels, structured metadata, and parsed fields.
8. Verify results in Explore and diagnose missing links or No data.
9. Understand the relationship between trace-to-logs and the reverse logs-to-trace direction.
10. Maintain accurate correlation across service, tenant, access permissions, and data scope.

> **Principle:** A trace → logs link is only useful when the generated query matches the right **service + identifier + time window**. A visible link does not mean logs already match; results must be verified with an actual query and a sample span.

## 2. What Is Trace-to-Logs?

**Trace to logs** links a span in the trace view to related log records. When configured, Grafana displays the **Logs for this span** action in span details; selecting it opens logs in the configured log data source, typically Loki.

For Tempo, configuration lives on the **Tempo data source**. It defines how Grafana constructs queries to the log data source, including target data source, time window around the span, tag/attribute-to-label mappings, filtering by trace ID or span ID, and a custom query if the default query is insufficient.

The Loki data source has its own **Derived fields** setting to create reverse links from log lines to traces. Both directions serve different goals; this lesson focuses on **from trace/span to logs**.

### 2.1. Data Flow

```mermaid
flowchart LR
    A["Application<br/>OpenTelemetry SDK"] --> B["OpenTelemetry Collector"]
    B --> C["Tempo<br/>Trace storage/query"]
    B --> D["Loki<br/>Log storage/query"]
    E["Grafana Explore<br/>Trace view"] --> C
    E -->|"Logs for this span"| F["Trace to logs config"]
    F -->|"service + ID + time"| D
    D --> G["Logs panel / Explore<br/>related results"]
```

Both telemetry streams are collected separately. Tempo does not store application log lines itself; Grafana uses span information to build queries against Loki.

### 2.2. Three Information Groups

| Component | Question | Example |
| --- | --- | --- |
| Service | Which workload do the logs belong to? | `service.name=checkout` |
| Identifier | Which trace/span do the logs belong to? | `trace_id`, `span_id` |
| Time | Around which operation did the logs occur? | Span 06:12:30–06:12:31, expanded ±2 seconds |

Without an identifier, a time filter may return too many logs from the same service. Without a service filter, trace ID can find the entire trace, but it is harder to isolate logs per workload. Too narrow a time range can miss logs even if they belong to the same request.

## 3. Inspect Span Data Before Configuring Mappings

A span typically carries information in two layers:

- **Resource attributes:** describe the service/process/resource emitting the span, such as `service.name`, `service.namespace`, `deployment.environment.name`, `k8s.cluster.name`.
- **Span attributes:** describe the specific operation, such as `http.request.method`, `http.response.status_code`, `url.path`, `db.system`, `k8s.pod.name`.

Grafana allows mapping tags present in the span to log data source labels. Names and values must exist in the span context when displayed.

### 3.1. Resource Service Name Differs from Stream Label Name

For example, a span has:

```json
{
  "resource": {
    "service.name": "checkout",
    "service.namespace": "commerce",
    "deployment.environment.name": "prod"
  },
  "span": {
    "name": "POST /payment",
    "http.response.status_code": 504,
    "k8s.pod.name": "checkout-7f8d9c-abc12"
  }
}
```

The Loki stream might use labels:

```text
service_name="checkout"
service_namespace="commerce"
environment="prod"
namespace="commerce"
cluster="cluster-a"
```

Attribute names in traces and labels in Loki **do not necessarily match**. For example, `service.name` is often remapped to `service_name`. Do not assume Grafana automatically replaces dots with underscores for every custom tag.

### 3.2. Do Not Map Nonexistent Fields

If a span lacks `k8s.pod.name`, mapping `pod` produces no pod value. The link might not appear if none of the configured tags are present on the span. If only some spans have that tag, the link may appear only on those spans.

Before adding mappings, open a sample trace and inspect resource attributes, span attributes, service/operation name, trace ID, span ID, and any empty/null tags.

### 3.3. Standardize Service Names

Trace resources might record `checkout-api`, Loki labels might record `checkout`, Kubernetes workloads might record `checkout-deployment`, and dashboard variables might use `checkout-prod`. If unaligned, define intentional mappings. Do not assume similar-looking names refer to the same service.

## 4. Prepare Loki Logs for Correlation

For span queries to work, logs must be sent to Loki with matching metadata and identifiers.

JSON log example:

```json
{
  "timestamp": "2026-12-08T06:12:30.450Z",
  "level": "error",
  "service_name": "payment",
  "service_namespace": "commerce",
  "environment": "prod",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "upstream timeout",
  "status": 504
}
```

### 4.1. Indexed Labels

Loki stream selectors use **indexed labels**. For example:

```logql
{service_name="payment", environment="prod"}
```

Labels should have low cardinality and describe stable log sources, such as service, environment, namespace, or cluster. Each combination of label values creates a stream; labels with too many distinct values increase stream count and ingestion/query costs.

### 4.2. Structured Metadata

High-cardinality values such as `trace_id`, `span_id`, or certain pod identifiers may fit better as **structured metadata**, depending on Loki configuration. Metadata attaches to log entries without creating extra stream index labels for each value.

Structured metadata keys cannot be placed inside stream selectors as if they were indexed labels. Use pipeline filters in custom queries instead.

### 4.3. Parsed Fields

If the trace ID is in a JSON body or logfmt text, a LogQL parser can extract it:

```logql
{service_name="payment", environment="prod"}
  | json
  | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

The parser creates fields for filtering in the query; those fields do not automatically become indexed stream labels. Check field names and data types after parsing.

### 4.4. Identifiers Must Be Logged

To filter by trace ID or span ID, the application must include the corresponding ID in the log record (in the body or appropriate metadata). If logs only contain a request ID, you cannot automatically filter by trace ID unless a reliable mapping/translation exists.

## 5. Configuring Trace to Logs on the Tempo Data Source

Before configuring, you need a Tempo data source able to query traces, a Loki data source able to query logs, applications emitting traces and logs with a shared identifier such as trace ID (or sufficiently reliable service name/time context), and Editor/Admin permissions to edit data sources unless configured via provisioning.

### 5.1. Configuration Steps

1. Open **Connections → Data sources**.
2. Select the Tempo data source to configure.
3. Locate the **Trace to logs** section.
4. Under **Data source**, select the Loki data source.
5. Configure **Span start time shift** and **Span end time shift**.
6. Add **Tags** to map span/resource attributes to Loki label names.
7. Enable **Filter by trace ID** and/or **Filter by span ID** if logs contain those IDs.
8. If the default query does not fit your schema, enable **Use custom query** and write LogQL.
9. Click **Save & test**.

Menu names/locations may vary by Grafana release. If fields are locked, the data source may be provisioned or a managed Cloud data source; update the provisioning source or create an editable copy per governance policy.

### 5.2. Choose the Right Target Data Source

If a dashboard has multiple Loki datasources, use clear names like `Loki-prod`, `Loki-staging`, and `Loki-archive`. A production Tempo trace querying staging Loki by mistake may display the link but return No data.

### 5.3. Save & Test Is Not Enough

Save & test only partially verifies connectivity/configuration. Afterward, open a real trace, select a span with tags, click **Logs for this span**, inspect the generated query, and verify returned logs match the service/time/ID.

## 6. Tag Mapping: Connecting Span Attributes to Loki Labels

In Trace to logs, each **Tag** maps an attribute name from the span to a label name in Loki.

| Span/Resource Attribute | Loki Label | Purpose |
| --- | --- | --- |
| `service.name` | `service_name` | Select service |
| `service.namespace` | `service_namespace` | Select application namespace |
| `cluster` or `k8s.cluster.name` | `cluster` | Select cluster |
| `namespace` or `k8s.namespace.name` | `namespace` | Select Kubernetes namespace |
| `hostname` | `hostname` | Select host if label exists |
| `k8s.pod.name` | `pod` | Select pod if schema matches |

Actual attribute keys depend on OpenTelemetry semantic conventions, SDK, and instrumentation; Loki label names must match ingested data.

### 6.1. Default Tags

Grafana Tempo Trace to logs has common default tags:

- `cluster`
- `hostname`
- `namespace`
- `pod`
- `service.name` (remapped to `service_name`)
- `service.namespace` (remapped to `service_namespace`)

If no custom tags are configured, Grafana uses these defaults. Dot-to-underscore remapping only applies to documented default tags. For custom tags, explicitly enter the remapped Loki label name.

### 6.2. Label Names Must Match Exactly

For example, if Loki has `service_name` but the mapping enters `service.name` as the Loki label, it will not match. This error can silently cause correlation to return no results without necessarily showing a configuration error.

Open Explore → Loki and run a selector with the exact expected label name/value. If the selector returns no data, fix the mapping before testing the trace link.

### 6.3. Only Configure Tags That Actually Exist

Grafana builds queries from tags present on the span. If none of the mapped tags have values, **Logs for this span** may not appear. When only a few tags are present, the query may be built using just those tags, potentially returning broader results than desired.

Do not add many tags just to “filter tightly.” Choose stable attributes that actually exist on the spans needing investigation.

### 6.4. Cardinality: Do Not Use Trace ID as a Stream Label

Every trace ID and span ID is nearly unique. Making them Loki indexed labels creates extremely high cardinality and can lead to hundreds of thousands or millions of streams.

Prefer `service_name`, `namespace`, and `cluster` as indexed labels when cardinality is reasonable; put `trace_id` and `span_id` in structured metadata or parsed fields. Use pod/host as labels only after evaluating cardinality and system scale.

## 7. Span Start Time Shift and Span End Time Shift

Span timestamps and log timestamps do not always align perfectly. A span may start when a request arrives while logs are emitted after a processing step; or logger/collector timestamps may differ slightly.

Trace to logs provides two options:

- **Span start time shift:** shifts the start boundary of the query window.
- **Span end time shift:** shifts the end boundary of the query window.

Current Grafana documentation describes the default as `0` for both. A common starting point is `-2s` for start shift and `2s` for end shift; for slow/batch operations, you can test wider windows such as 5 seconds and re-verify.

### 7.1. Time Window Calculation Example

Span starts at 06:12:30.000 and ends at 06:12:31.200. If start shift = `-2s` and end shift = `2s`:

- Query starts: 06:12:28.000.
- Query ends: 06:12:33.200.

The buffer window captures logs emitted right before/after span boundaries.

### 7.2. Choosing Shifts by Operation Type

| Span Type | Starting Point to Try | Why |
| --- | --- | --- |
| Short HTTP request | `-2s` / `2s` | Compensate small timestamp skew |
| DB query | `-2s` / `2s` | Capture logs right before/after operation |
| Batch job | May widen by several seconds or more | Logs may emit around boundaries |
| Async queue consumer | Adjust around publish/consume times | Events may sit outside processing span |
| Long trace | Check actual time range and custom query | A single span does not represent the whole trace |

These values are starting points for testing, not mandatory configurations for every system.

### 7.3. Too Narrow vs. Too Wide

- Too narrow: misses logs due to delayed timestamps, clock skew, or logger firing before the span.
- Too wide: retrieves many unrelated logs, especially on high-traffic services.

Do not expand shifts indefinitely just to “be sure to get logs.” Compare span timestamps with raw log records, verify clock synchronization, and widen step by step.

### 7.4. Time Shift Does Not Fix Timestamps

Time shift only expands the query window. It does not modify ingested timestamps, does not alter span start/end, and does not prove a log occurred inside that specific operation.

## 8. Filter by Trace ID and Filter by Span ID

Tempo Trace to logs provides two important toggles.

### 8.1. Filter by Trace ID

When enabled, Grafana filters logs by **trace ID**. This is suitable when you want all log records written while a request/trace traversed multiple services.

It does not restrict results solely to the selected span. Logs from multiple spans in the same trace may appear, depending on service tags and time window.

Prerequisite: the application must include trace ID in log lines or metadata in a filterable way. If logs lack trace IDs, the feature may fall back to filtering only by time range.

### 8.2. Filter by Span ID

When enabled, Grafana filters logs by **span ID**, which is appropriate when you need logs for a single specific operation.

Prerequisite: log records must contain span ID. If only trace ID is logged, the span ID filter cannot distinguish logs across spans within the same trace.

### 8.3. Comparison

| Criterion | Filter by Trace ID | Filter by Span ID |
| --- | --- | --- |
| Scope | Whole trace | Single span |
| Filter value | Trace ID | Span ID |
| Logs must contain | Trace ID | Span ID |
| Use when | Viewing the full request journey | Viewing logs of one operation |
| Risk | Results broader than selected span | No results if logs do not record span ID |

### 8.4. “Logs for This Span” Link Can Return Logs for the Whole Trace

The action is named Logs for this span, yet when Filter by trace ID is enabled, the query filters by trace ID. Therefore, results can include logs from the **entire trace**, not just the selected span.

If you need logs strictly for the current span, logs must carry span ID and you must enable Filter by span ID, or write a custom query using span ID.

### 8.5. When Logs Lack Trace/Span IDs

If logs do not record IDs, queries can rely on service tags and time windows. Results are merely logs from the same service in that time range, not guaranteed to belong to the same request. Do not call those the exact logs of a trace. Add trace context to the logging pipeline if request-level investigation is required.

## 9. Use Custom Query: When the Default Query Is Not Enough

The default query works well when span tags map directly to Loki indexed labels and trace/span IDs can be filtered by standard settings.

Enable **Use custom query** when trace ID resides in a JSON body or structured metadata; pod/host is stored in structured metadata instead of an indexed label; you need to filter by both span ID and trace ID using pipeline parsers; or you need to normalize field names and query multiple conditions.

When Use custom query is enabled, both **Filter by trace ID** and **Filter by span ID** toggles are disabled because the custom query takes direct responsibility for filtering.

### 9.1. Available Template Variables

Tempo Trace to logs custom queries support variables from the trace/span:

| Variable | Meaning |
| --- | --- |
| ${__tags} | Generates tag matchers from configured mappings |
| ${__span.spanId} | Currently selected span ID |
| ${__span.traceId} | Trace ID of the span |
| ${__span.duration} | Span duration |
| ${__span.name} | Span name |
| ${__span.tags} | Namespace to access span tags |
| ${__trace.traceId} | Trace ID |
| ${__trace.duration} | Total trace duration |
| ${__trace.name} | Trace name |

Variables must be written in `${...}` syntax. For tag keys containing dots, use bracket notation, e.g., `VAR_SPAN_TAG_HTTP`. Only use variables in queries when the corresponding data is present on the trace/span.

### 9.2. Basic Query by Service and Trace ID

If Loki has indexed label `service_name` and log body is logfmt:

```logql
{${__tags}} | logfmt | trace_id="${__trace.traceId}"
```

`${__tags}` inserts mapped label filters into the stream selector. `logfmt` extracts fields from the log body; the pipeline filter keeps logs with the matching trace ID.

If logs are JSON, replace the parser with `json`:

```logql
{${__tags}} | json | trace_id="${__trace.traceId}"
```

Ensure the parser outputs the exact field name `trace_id`. If the field is `traceId` or `traceID`, update the query to match the schema.

### 9.3. Query by Exact Span ID

If every log record has trace ID and span ID:

```logql
{${__tags}} | json | trace_id="${__span.traceId}" | span_id="${__span.spanId}"
```

This query narrows logs to the selected span, provided the log body/metadata parser extracts fields with the exact names.

### 9.4. Structured Metadata Does Not Go in Stream Selectors

Suppose `pod` is stored in Loki structured metadata rather than an indexed label. An auto-generated query like:

```logql
{pod="checkout-7f8d9c-abc12"}
```

will not work as intended because `pod` is not a stream label.

Use a custom query to move the condition into the pipeline:

```logql
{${__tags}} | pod="${__span.tags["k8s.pod.name"]}" |= "${__trace.traceId}"
```

This follows how Loki queries structured metadata; verify the metadata key name, parser/filter, and actual data format.

### 9.5. If Trace ID Is in Log Text Without Parsing

A line filter can be used if the body contains the ID string:

```logql
{${__tags}} |= "${__trace.traceId}"
```

This searches for the trace ID string anywhere in the log line. It may match inside other message text, payloads, or unrelated fields, so when multiple fields could share strings or formatting is inconsistent, use a more specific parser/filter.

### 9.6. Custom Queries Must Be Tested Independently

Do not rely only on the Logs for this span button. Copy the interpolated query into Loki Explore with the same time range, and inspect the stream selector, pipeline stages, and log record count. If the custom query has syntax errors or uninterpolated variables, the link may appear yet return no results.

## 10. Trace Tags and Loki Metadata: Map According to Storage Layer

A span attribute may correspond to one of three data forms in Loki:

| Loki Data Form | Usable in Stream Selector? | How to Filter |
| --- | --- | --- |
| Indexed stream label | Yes | `{service_name="checkout"}` |
| Structured metadata | No | Pipeline filter, custom query |
| Parsed field from body | No before parser | Parser then label filter |

### 10.1. Example: Same Name, Different Storage

A span has `k8s.pod.name`. In Loki:

- If pod is ingested as indexed label `pod`, you can map the tag to `pod`.
- If pod is stored in structured metadata `pod`, use a custom query/pipeline filter.
- If pod is inside the JSON body, use `| json` then filter the corresponding field.

Identical display names do not indicate the storage layer. Check Loki labels, structured metadata, and parsed fields before choosing the query.

### 10.2. Mapping Does Not Move Metadata Automatically

Adding `k8s.pod.name → pod` in Tempo data source settings does not turn pod into a Loki stream label. Mapping only constructs query conditions using the target label name. If Loki stores pod in metadata, write the query for the right storage layer.

### 10.3. Some Services Lack the Same Attributes

Some spans have `service.name`, while others have both `service.name` and `k8s.pod.name`. If mapping includes both, Grafana only uses present tags; a link can still appear when at least one mapped tag has a value. Design queries to remain safe when only a single service condition remains.

## 11. Service Name, Namespace, and Environment Must Align

In microservices systems, one trace may contain spans from many services. Querying from a checkout span should open checkout logs, not every log in the cluster.

### 11.1. Service Mapping

| Trace Resource | Loki Stream Label |
| --- | --- |
| `service.name=checkout` | `service_name="checkout"` |
| `service.name=payment` | `service_name="payment"` |
| `service.namespace=commerce` | `service_namespace="commerce"` |

If Loki uses `app` instead of `service_name`, the mapping must point to `app`. Do not guess label names.

### 11.2. Environment Mapping

A trace may carry `deployment.environment.name=prod` while Loki uses `environment`. Add the corresponding mapping if the attribute exists on spans/resources and the Loki label actually exists.

Do not rely on an `environment` dashboard variable to replace tenant permissions. Environment filters narrow results, whereas authorization must be enforced at the backend/data source.

### 11.3. Namespace/Cluster Helps Isolate Workloads

Two clusters can run the same service name. Mapping cluster/namespace reduces accidentally pulling logs from another environment. Pick labels with reasonable cardinality, and ensure trace resources record the same values as Loki.

### 11.4. Pod Is Not Always a Good Label

Pod names change frequently; in large systems this can create many streams. If you only need service logs, mapping service/namespace/cluster may be enough. Map pod only when there is a specific investigation need and cardinality/retention have been evaluated.

## 12. Time Range and Identifiers Must Work Together

A trace ID can be unique, yet log queries still need a time window to bound scope and avoid scanning excessive data.

### 12.1. When Trace ID Is Present in Logs

Filtering by trace ID finds logs belonging to the trace within the query window. However, logs may be written slightly late; time shifts must appropriately cover span boundaries.

### 12.2. When Trace ID Is Absent from Logs

Here, service tags + time window serve as the primary filter. Results may include many requests from the same service in that interval. Do not call them exact logs of a single trace.

### 12.3. Long Spans or Long Traces

If a span lasts 20 minutes, ±2 second start/end shifts only expand the two ends, without trimming the middle; the span window already spans 20 minutes. If query logic only uses the selected span's timestamps, it will not necessarily capture logs from other spans in the trace.

To retrieve logs across the entire trace, use the trace ID filter and understand how the time window is constructed; inspect the actual generated query.

### 12.4. Clock Skew and Ingest Delay

Logs and traces may travel through different collectors. Skewed clocks or timestamps assigned at ingest rather than event time can push logs outside the window. Inspect raw timestamps and synchronize clocks before setting overly large shifts.

## 13. Reading the Generated Query and Verifying Results

When clicking **Logs for this span**, Grafana builds a query from the Tempo configuration. To verify:

1. Open a trace and select a span.
2. Click Logs for this span.
3. Inspect the generated/interpolated Loki query.
4. Confirm the stream selector has the right service/namespace/cluster.
5. Confirm trace ID or span ID filters are right if enabled.
6. Confirm the time range expanded appropriately.
7. Re-run the query in Loki Explore if needed.
8. Open log details, verify raw timestamp, trace ID/span ID, and message.
9. Compare a log entry against span attributes and timing.

### 13.1. Results Broader Than Expected

If Filter by trace ID is enabled, results may include logs from multiple spans in the same trace. This is expected behavior. To isolate a single span, use span ID or a custom query filtering by span ID.

### 13.2. Results Only Contain Same-Service/Same-Time Logs

If logs lack trace IDs, the query may filter solely by service tags and time range. The result is **contemporaneous context**, not proof that every line belongs to the request under investigation.

### 13.3. Query Returns Too Many Lines

Narrow by service, namespace, cluster, and trace ID/span ID if available; reduce time shift appropriately; add route/status filters when spans have attributes and logs store them accordingly. Do not add high-cardinality indexed labels solely to narrow queries.

## 14. Trace to Logs vs. Trace Correlations

Grafana provides multiple linking mechanisms.

### 14.1. Trace to Logs

- Configured on the Tempo data source.
- Provides tag mappings, time shifts, filter by trace ID/span ID, and custom query.
- Used to navigate from a span to related logs.

### 14.2. Trace Correlations

Grafana has a **Trace correlations** mechanism for customizable links based on trace/span attributes, targeting data sources or external URLs. It is configured separately in Correlations/Plugins and data depending on version, offering more flexibility than Tempo's defaults.

Use it when business-specific conditional links are needed, such as opening an incident management page by incident ID, deployment records by version, a service catalog by service name, or another query to a log/search backend.

Do not use Trace correlations to replace a Trace to logs query that already meets your needs; the two features have different configurations and purposes.

## 15. Reverse Direction Logs → Trace Is a Complementary Configuration

Trace to logs on the Tempo data source creates the **span → logs** path. To jump back from a log line to a trace, configure **Derived fields** on the Loki data source.

### 15.1. Loki Derived Fields

- Extract trace ID from the log body or appropriate metadata.
- Select Internal link to the Tempo data source.
- Use the corresponding query value, typically `${__value.raw}`.
- Regex must capture the exact ID group when using Regex in log line.

### 15.2. Do Not Confuse the Two Directions

| Direction | Where to Configure | Result |
| --- | --- | --- |
| Trace/span → logs | Tempo datasource: Trace to logs | Logs for this span |
| Log → trace | Loki datasource: Derived fields | Link opening trace from log line |

Configuring Tempo alone does not create links on every log line. Configuring Loki alone does not create Logs for this span in the trace view.

## 16. Security and Access Control in Correlation

Trace attributes and logs can contain service names, tenant IDs, URLs, user identifiers, request payloads, SQL statements, or other sensitive data.

- Grant read access to Tempo and Loki under consistent tenant/environment policies.
- Do not treat trace ID as a secret replacing authentication.
- Do not allow a trace in tenant A to query logs in tenant B.
- Avoid mapping broad tags like `cluster` if values do not isolate tenants strictly enough.
- Do not put tokens, cookies, or PII into span attributes where custom queries might expose them.
- Review dashboard sharing permissions, datasource permissions, and log downloads.
- Use service accounts/appropriate read-only permissions for investigation dashboards.
- If datasources are provisioned, manage secrets via the environment's secure mechanism rather than hardcoding them in examples or Git.

A visible link does not prove a user is safely authorized across all backends. Backends and datasources must enforce authorization; query filters only narrow results and do not replace ACLs.

## 17. Provisioning Trace to Logs

The Tempo data source can be provisioned with **`tracesToLogsV2`** settings in the datasource YAML. This is useful when dashboards and datasources are managed via Git/CI/CD.

A provisioning configuration can contain target log datasource UID, span start/end time shifts, tag mappings, filter by trace ID/span ID, and custom query enablement/LogQL template.

Exact schemas may vary by Grafana version; consult the corresponding provisioning documentation for exact keys/formats. Do not copy a YAML fragment from another version straight into production.

### 17.1. Provisioned Datasources May Be Read-Only in UI

If Trace to logs fields are locked, the datasource may be managed via provisioning or Cloud configuration. Update the source file/governance workflow or create an authorized editable copy. Temporary UI edits are not guaranteed to survive reloads.

### 17.2. Post-Deployment Testing

1. Confirm Tempo and Loki datasource UIDs.
2. Check tag mappings and custom queries in source.
3. Deploy to staging.
4. Open a sample trace and check Logs for this span.
5. Verify query and results.
6. Check tenant/environment.
7. Repeat after reload/restart to ensure configuration persists.

## 18. Lab A — Configure Trace → Loki Logs by Service

**Objective:** open logs for the service currently selected in a trace.

1. Prepare a Tempo datasource with lab traces and a Loki datasource with lab logs.
2. A sample span has `service.name=checkout`; Loki has stream label `service_name="checkout"`.
3. Connections → Data sources → Tempo → Trace to logs, select Loki.
4. Set start shift `-2s` and end shift `2s` as a starting point.
5. Add mapping `service.name → service_name`.
6. If the span has namespace/cluster and matching Loki labels exist, add appropriate mappings.
7. Save & test, open the lab trace, and select the checkout span.
8. Verify Logs for this span appears and the Loki query contains the right service label.

**Pass criteria:** opens logs for the exact service and explains the role of tag mapping.

## 19. Lab B — Filter by Trace ID and Span ID

**Objective:** compare the scope of the two filtering modes.

Lab dataset has three log records in the same trace:

| Log | trace_id | span_id | service |
| --- | --- | --- | --- |
| A | T1 | S1 | checkout |
| B | T1 | S2 | payment |
| C | T1 | S3 | payment |

1. Enable Filter by trace ID, select span S2, and click Logs for this span. You may see A, B, C depending on tag mapping/time window.
2. Ensure logs have span_id; enable Filter by span ID and retry with S2. Expected results contain only logs carrying S2 within the query scope.
3. Remove the span_id field from the test dataset and retry. Document why narrowing by span fails.

**Pass criteria:** distinguishes whole-trace vs. single-span scope and does not label trace-wide results as logs of a single span.

## 20. Lab C — Time Shifts and Timestamp Alignment

**Objective:** choose a time window just wide enough to capture related logs.

Span: 06:12:30.000–06:12:31.200. Logs were emitted at 06:12:29.700 and 06:12:32.100.

1. Set start/end shift to `0`, click Logs for this span, and record which lines appear/do not appear.
2. Set start shift `-2s`, end shift `2s`; re-run and record results.
3. Try a larger shift, e.g., 30 seconds, and observe how unrelated logs increase.
4. Identify raw timestamp, event time, and ingest time.
5. Choose the minimal shift that covers related logs.

**Pass criteria:** explains why default 0 can miss logs and why overly wide shifts introduce noise.

## 21. Lab D — Mapping Service, Namespace, and Cluster

Span:

```text
service.name=payment
service.namespace=commerce
k8s.cluster.name=cluster-a
k8s.namespace.name=payments
```

Loki labels:

```text
service_name="payment"
service_namespace="commerce"
cluster="cluster-a"
namespace="payments"
```

1. Map each span attribute to the right Loki label.
2. Try mistyping `service.name` as the target label and confirm the query does not match.
3. Fix it to `service_name`.
4. Open the payment span and verify the query selector.
5. Test a trace in cluster-b to verify the cluster filter.

**Pass criteria:** mapping matches schema and prevents pulling logs from another workload by mistake.

## 22. Lab E — Custom Query When Trace ID Is Inside JSON

Log body:

```json
{"service_name":"checkout","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","span_id":"00f067aa0ba902b7","message":"payment timeout"}
```

1. Map `service.name → service_name`.
2. Enable Use custom query.
3. Use sample query:

```logql
{${__tags}} | json | trace_id="${__trace.traceId}"
```

4. Select a span, click Logs for this span.
5. Inspect the interpolated query, parser output, and returned logs.
6. Try the span-specific query:

```logql
{${__tags}} | json | trace_id="${__span.traceId}" | span_id="${__span.spanId}"
```

**Pass criteria:** accurately filters trace and span using JSON fields; understands custom query overrides automatic toggles.

## 23. Lab F — Structured Metadata and Custom Query

**Objective:** filter metadata that is not an indexed label.

Suppose the Loki stream only has `service_name`, while `pod` and `trace_id` are stored as structured metadata.

1. Open Loki Explore and verify schema.
2. Try a selector with service_name and pod; note it cannot be used for unindexed metadata.
3. Enable custom query in Tempo Trace to logs.
4. Use pipeline filters for metadata according to supported Loki query syntax.
5. Compare results with actual logs.
6. Do not add pod/trace ID to indexed labels solely to pass the test without evaluating cardinality.

**Pass criteria:** distinguishes indexed labels from structured metadata and writes queries at the right data layer.

## 24. Lab G — Diagnosing Missing Links or No Data

With a sample span:

1. Confirm Loki datasource exists and is queryable.
2. Check whether the span has at least one mapped tag with a value.
3. Check whether Loki label names/values match exactly.
4. Check whether Filter by trace ID/span ID is enabled appropriately for log conditions.
5. If custom query is enabled, verify automatic toggles are disabled and the query actually filters IDs.
6. Widen time shift under control.
7. Run the query directly in Loki Explore.
8. Check environment/tenant.
9. Review permissions and query errors.
10. Document the specific cause: missing tag, label mismatch, field location, time window, ID absent, auth/tenant, or retention.

**Pass criteria:** identifies a verifiable root cause rather than vaguely concluding “Grafana is broken.”

## 25. Lab H — Comparing Default Query and Custom Query

| Case | Default Query | Custom Query |
| --- | --- | --- |
| service.name maps to indexed service_name | Suitable | Unnecessary |
| Trace ID queried via standard mechanism | Suitable if logs have ID | Can be used |
| trace_id in JSON body | May be insufficient | Use `json` pipeline |
| pod in structured metadata | Cannot use default selector | Pipeline filter |
| Exact span ID filter required | Depends on config and present fields | Explicit query |
| Multiple fields/business logic | Limited | More flexible |

1. Create two lab configurations with the same data source.
2. Test a span with service.name, trace ID, and JSON logs.
3. Record the query generated in default mode.
4. Enable custom query and run an equivalent query.
5. Compare results and maintainability.
6. Keep the simplest configuration that still meets requirements.

**Pass criteria:** do not enable custom query if tag mapping/default query already suffices; know that custom queries carry full responsibility for filters.

## 26. Troubleshooting: Missing Link, Overly Broad Query, or Wrong Logs

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Logs for this span missing | Loki datasource not selected | Check Tempo Trace to logs |
| Link only appears on some spans | Only some spans have mapped tags | Open span attributes/resource |
| Link missing even though span has service | Wrong attribute/tag mapping name | Check actual keys and values |
| Link appears but No data | Loki label mismatch | Run selector directly in Loki Explore |
| service.name does not match service_name | Custom tag remap incorrect | Explicitly map to service_name |
| Query returns logs from multiple services | Missing service/namespace/cluster filter | Add tag mapping or custom query |
| Filter by trace ID fails to narrow | Logs lack trace ID or field unparsed | Inspect body/metadata and query |
| Results broader than selected span | Filter by trace ID retrieves full trace | Use span ID/custom query if field exists |
| Filter by span ID returns nothing | Logs lack span ID | Add span ID to log context or use trace ID |
| Link misses logs right at span start/end | Shift = 0 or too narrow | Try start -2s/end +2s then measure |
| Link returns too many logs | Shift too wide or missing filters | Narrow window and service scope |
| Pod mapping fails to match | Pod is in structured metadata, not a label | Use custom pipeline filter |
| Custom query errors | Bad LogQL/variable syntax | Copy interpolated query into Loki Explore |
| Custom query enabled and trace filter toggle grayed out | By design | Add trace/span filter directly into query |
| ${__tags} lacks pod | Tag absent on span | Inspect span/resource attributes |
| Tags present but query too broad | Only one mapped tag included in query | Inspect interpolated tags |
| Logs lack trace ID | Logging context propagation disabled | Instrument logger/collector |
| Logs have wrong trace ID | Inconsistent field format/casing | Standardize trace context fields |
| Trace ID right yet logs missing | Different tenant/environment or expired retention | Check datasource/tenant/time |
| Logs time skewed from trace | Clock skew or ingest timestamp | Check raw timestamps and NTP |
| Production logs appear in staging | Mapping lacks environment/tenant | Fix datasource/authorization/filter |
| Only some services can be queried | Inconsistent schema/log pipeline | Standardize labels/structured metadata |
| Datasource fields locked | Provisioned/Cloud-managed datasource | Update provisioning or authorized clone |
| Mapping lost after restart | UI change not saved to source | Update `tracesToLogsV2` provisioning |
| Link opens but user cannot read | RBAC/tenant policy | Check permissions on both Tempo and Loki |
| Trace-to-logs works one way | Loki Derived fields unconfigured | Configure logs→trace direction if needed |

## 27. Checklist Before Releasing Trace-to-Logs

1. **Backend:** Can the Tempo datasource query traces?
2. **Logs datasource:** Is Loki or the target log source operational?
3. **Span tags:** Are service/resource attributes actually present in spans?
4. **Mapping:** Do Loki label names match exactly?
5. **Default tags:** Is service.name/service.namespace remapping understood?
6. **Custom tags:** Is the post-remap target name entered?
7. **Cardinality:** Are trace/span IDs kept out of indexed labels?
8. **Metadata:** Do you know whether pod/trace fields live in labels, structured metadata, or body?
9. **Time shift:** Are start/end aligned with real log timestamps?
10. **Clock:** Are logs/traces free of time skew?
11. **Trace ID:** Do logs have properly formatted trace IDs?
12. **Span ID:** Do logs have span IDs if span-specific filtering is desired?
13. **Filter scope:** Do you understand trace ID filter returns the whole trace?
14. **Custom query:** If enabled, does it filter trace/span ID itself?
15. **Template variables:** Do tags/trace/span variables interpolate properly?
16. **Query test:** Was the query run directly in Loki Explore?
17. **Service:** Do results match the selected service?
18. **Environment:** Is staging separated from production?
19. **Tenant:** Are headers/permissions right?
20. **No data:** Were label mismatch, time range, ID, and retention checked?
21. **Logs→trace:** Do Loki Derived fields need separate configuration?
22. **Trace correlations:** Are custom rule-based links truly needed?
23. **Provisioning:** Is `tracesToLogsV2` saved in the proper source?
24. **Privacy:** Do logs/attributes avoid exposing secrets/PII?
25. **RBAC:** Can users only read authorized data sources?
26. **Regression:** Tested spans with tags, missing tags, logs without IDs, bad queries, and wrong tenants?

## 28. Self-Check Questions

**Question 1.** What is Trace to logs on the Tempo data source used for?

*Answer:* Creating a path from a span in the trace view to related logs in a log data source, typically Loki.

**Question 2.** Why must service.name be mapped to service_name?

*Answer:* Span attributes and Loki stream labels may use different names; the query needs the exact label name ingested.

**Question 3.** What are the default start/end time shifts according to current Grafana documentation?

*Answer:* 0; -2s and 2s are common starting values to test, not mandatory.

**Question 4.** Does Filter by trace ID only retrieve logs of the selected span?

*Answer:* No. It filters logs by trace ID, which may include logs from the entire trace.

**Question 5.** When does Filter by span ID work?

*Answer:* When log records include span ID and the query can filter on that exact field.

**Question 6.** What happens if logs lack trace IDs?

*Answer:* The query may fall back to time-range filtering; results are merely logs from the same time window/service, not guaranteed to belong to that request.

**Question 7.** Why might tag mapping have the exact right name yet the link still not appear?

*Answer:* The span might not contain any mapped tag with a value; the link only appears when at least one matching tag is present.

**Question 8.** What does `${__tags}` do in a custom query?

*Answer:* Interpolates mapped tag filters into the log data source query syntax, using only tags present on the span.

**Question 9.** Why can't structured metadata be placed in the stream selector with pod?

*Answer:* Stream selectors only filter indexed labels; structured metadata must be filtered in pipeline stages/custom queries.

**Question 10.** When Use custom query is enabled, what happens to the two filter toggles?

*Answer:* Filter by trace ID/span ID are disabled; the custom query handles filtering directly.

**Question 11.** Is a larger time shift always better?

*Answer:* No. It can pull in many unrelated logs and increase query cost.

**Question 12.** Does configuring Tempo Trace to logs automatically create links from Loki log lines back to traces?

*Answer:* No. The logs→trace direction requires configuring Loki Derived fields separately.

## 29. Official References and Version Notes

UI and Trace to logs options may vary by Grafana release. Cross-check with your running version:

- [Grafana — Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/): target data source, time shifts, tag mappings, trace/span ID filters, custom query, Loki Derived fields, and provisioning.
- [Grafana — Configure the Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/): Trace to logs, Trace to metrics, Trace to profiles, and custom query variables.
- [Grafana — Additional settings and custom query variables](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/additional-settings/): span/trace variables and datasource settings.
- [Grafana — Troubleshoot Tempo data source issues](https://grafana.com/docs/grafana/latest/datasources/tempo/troubleshooting/): missing links, queries returning no data, tag mismatches, structured metadata, and time shifts.
- [Grafana Loki — Log queries](https://grafana.com/docs/loki/latest/query/log_queries/): stream selectors, parsers, and pipeline filters.
- [Grafana Loki — Labels](https://grafana.com/docs/loki/latest/get-started/labels/): label cardinality and organizing labels/metadata.
- [Grafana — Trace correlations](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/trace-correlations/): custom links based on trace/span context.

Service names, labels, IDs, timestamps, and LogQL in this lesson are training examples. Replace them with actual schemas and test queries in Explore before applying to production.

## 30. Summary

To **go from trace to log by service, identifier, and time**, configure Trace to logs on the Tempo data source to select the right Loki datasource, map resource/span attributes to exact Loki labels, and set appropriate time shifts. Filter by trace ID is useful for viewing logs across the entire trace; filter by span ID only narrows accurately when logs include span IDs. When log schemas use JSON, structured metadata, or non-default fields, enable custom query and use variables such as `${__tags}`, `${__trace.traceId}`, and `${__span.spanId}` to build suitable LogQL.

What must be verified is that the generated query genuinely matches **service, tenant, identifier, and time**. Tag mapping does not automatically turn metadata into an indexed label; time shifts do not fix timestamps; links do not create logs; and contemporaneous results do not prove they belong to the same request. When the reverse direction is needed, configure Loki Derived fields separately. Reliable correlation lets on-call engineers open the right logs from a span and continue investigating without mixing services, missing entries due to time skew, or inflating cardinality unnecessarily.
