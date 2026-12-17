# Designing an Investigation Journey from Metrics to Logs, Traces, and Profiles

> **Chapter:** Signal Correlation  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal correlation, access control, and provisioning to investigate incidents. This lesson extends that journey to continuous profiling to understand CPU, memory, and execution time costs at the function level.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the roles of **metrics, logs, traces, and profiles** within a single system observability workflow.
2. Design an investigation flow from aggregated signals that detect anomalies to detailed evidence by request, span, log event, and stack trace.
3. Distinguish **correlation** (contextual linking) from **causation** (causal relationship); do not conclude root cause simply because two signals coincide in time.
4. Identify common attributes that need standardization: service name, environment, region, version, namespace, trace ID, and span ID.
5. Explain how trace context is propagated across services via HTTP, gRPC, and message queues, along with the role of W3C Trace Context or a compatible propagator.
6. Use **exemplars** to jump from metric data points to traces when supported by the backend and instrumentation.
7. Configure a journey from Loki logs to Tempo traces using trace IDs, parsed fields, derived fields, or appropriate data links.
8. Configure a journey from traces to logs by service, trace ID, time, and an accessible datasource.
9. Understand how to correlate traces with continuous profiles from Grafana Pyroscope or a compatible profiling source, while recognizing the limitations of sampling and data without trace context.
10. Preserve time range, variables, labels, datasource UID, and access permissions when navigating between dashboards and Explore.
11. Diagnose correlation failures caused by missing context propagation, mismatched attribute names, clock skew, sampling, retention, tenant, or link configuration.
12. Complete a checkout incident investigation lab and document evidence, hypotheses, and data limitations before drawing conclusions.

**Central question:** “From a chart showing an anomaly, can the on-call engineer trace the exact service, time, and request to find the related logs, trace, and profile?”

## 2. Four Signals Answer Four Types of Questions

Observability is not just putting four types of data on a single dashboard. Each signal has a different data model, resolution, and sampling approach.

| Signal | Typical Data | Primary Question | Strengths | Limitations to Remember |
|---|---|---|---|---|
| **Metrics** | Numeric time series with labels | What is increasing, decreasing, or crossing a threshold? | Fast aggregation, trend comparison, and alerting | Does not retain full details of every individual request |
| **Logs** | Events with timestamps and content | What did the component record at that moment? | Messages, error codes, application context | Can be missing, delayed, duplicated, or overly noisy |
| **Traces** | Trace composed of linked spans | Which components did a request pass through, and where was it slow? | Shows the execution path and duration of each span | Sampling may omit requests; context propagation can break |
| **Profiles** | Stack/call path samples aggregated over time | Which function is consuming CPU or resources? | Finds hot paths, allocations, and contention | Typically statistical samples, not an exact record of every request |

### 2.1. Example of a Checkout Incident

In the last 10 minutes:

- Prometheus shows the p95 latency of the checkout service rising from 180 ms to 1.4 s.
- The 5xx error ratio increases, but only concentrated in one region.
- Loki has many logs reporting timeouts when calling payment.
- Tempo shows a group of traces with a prolonged span calling payment.
- Pyroscope shows increased CPU in the payload encryption function in checkout.

These facts are **correlated by service, time, or request**, but they do not by themselves prove that the encryption function caused the payment timeout. There could be two parallel issues. The investigator must compare traces/spans, logs, profiles, and deployment changes to form and test hypotheses.

### 2.2. Overall Journey

~~~mermaid
flowchart TD
    A["Metrics: detect p95 / 5xx anomaly"] --> B["Select service, region, version, and time range"]
    B --> C["Exemplar or data link opens trace"]
    C --> D["Trace: find slow / error span"]
    D --> E["Trace-to-logs: open logs matching trace and time"]
    D --> F["Trace-to-profile: view stack samples if correlated"]
    E --> G["Cross-check events, dependencies, and deployments"]
    F --> G
    G --> H["Verify hypothesis with independent data"]
~~~

Each arrow requires a configured and tested linking mechanism. Without exemplars, trace IDs, context propagation, or datasource permissions, a dashboard cannot automatically infer the related request.

## 3. Standardizing Identity Across Signals

Correlation is only reliable when sources can refer to the same entity. You should agree on semantic conventions or a clear internal convention.

### 3.1. Attributes to Align

| Concept | Illustrative Prometheus Labels | Illustrative Loki Labels/Fields | Illustrative Tempo Resource/Span Attributes | Illustrative Profile Labels |
|---|---|---|---|---|
| Service | service | service_name | service.name | service_name |
| Environment | environment | env | deployment.environment | env |
| Region | region | region | cloud.region | region |
| Namespace | namespace | namespace | k8s.namespace.name | namespace |
| Version | version | version | service.version | version |
| Instance | instance, pod | pod, host | service.instance.id | instance |
| Request correlation | exemplar trace ID | trace_id field | Trace ID | Only available if profile integration/context supports it |

The names in the table are common examples, not a mandatory schema for every stack. With OpenTelemetry, resource attributes and semantic conventions can vary by version; verify the actual data in each datasource.

### 3.2. Keeping Service Identity Stable

Use a stable logical service name throughout:

- service.name represents the logical service;
- service.version represents the release version;
- deployment.environment represents the environment;
- service.instance.id represents the instance if needed.

Do not change the service name to the pod name or release name on every deploy. If metrics use service=checkout while logs use service_name=checkout-api-v2 and traces use service.name=checkout, name-based links may fail to match. You need a managed mapping or standardization at the instrumentation/collector level.

### 3.3. Do Not Turn Every Attribute into a Metric Label

Trace IDs, request IDs, user IDs, and raw URLs typically have high cardinality. Making them Prometheus labels will cause the number of time series to explode. Use:

- exemplars to attach a trace ID to a metric data point when supported;
- log fields or structured metadata for trace IDs;
- span attributes in traces;
- profile labels with controlled cardinality.

Do not put secrets, tokens, emails, or personal data into labels or URLs.

## 4. Trace Context: Prerequisite for Linking the Right Request

A trace does not automatically connect services just because they share a name. Applications require **instrumentation** and **context propagation**.

### 4.1. Trace ID and Span ID

- **Trace ID:** overall trace identifier, used to group spans belonging to the same request/operation.
- **Span ID:** identifies a single span within a trace.
- **Parent span ID:** indicates the parent-child relationship between spans.
- **Trace flags:** carry control information such as the sampled flag in compatible formats.

A trace can include spans from gateway, checkout, payment, and database. A shared Trace ID allows finding the entire trace; the Span ID helps pinpoint a specific operation.

### 4.2. W3C Trace Context

For HTTP, W3C Trace Context typically propagates context via the **traceparent** header and optionally **tracestate**. Illustrative header example:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

The segments represent version, trace ID, parent span ID, and trace flags. The value above is only a format example, not a real system trace ID.

OpenTelemetry SDKs/agents typically use a propagator to inject/extract context. If a service receives a request but does not extract or forward context, the trace may split into multiple independent traces.

### 4.3. Propagating Context Across Boundaries

Inspect these flows separately:

- HTTP/gRPC service-to-service;
- message queue producer → broker → consumer;
- background jobs or scheduled tasks;
- callbacks/asynchronous workers;
- gateways/proxies that filter or overwrite headers.

For queues, context may need to be injected into message metadata/headers and extracted at the consumer. Do not assume HTTP headers automatically pass through every asynchronous system.

### 4.4. Trace ID in Logs

Applications should record the trace ID and, when useful, the span ID in structured log records. When a log is emitted within a span context, investigators can find logs for that specific request.

Illustrative JSON example:

~~~json
{
  "timestamp": "2026-12-08T10:15:30.120Z",
  "level": "error",
  "service_name": "checkout",
  "environment": "prod",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "payment dependency timeout"
}
~~~

This is an example structure. Verify field names, casing, and ID format in the actual application.

### 4.5. Not Every Log Has a Trace ID

Logs occurring outside a request context (startup, cron, background processes, errors before span creation) may not have a trace ID. Do not generate a random ID and treat it as a real trace. You can search by service, timestamp, instance, business correlation ID, or other attributes, but you must explicitly note the lower level of certainty.

## 5. Metrics → Traces Using Exemplars

An exemplar is metadata attached to a metric sample/data point to provide a link to a specific observation, usually a trace. It helps move from an aggregated chart to a trace representing a single request.

### 5.1. What Do Exemplars Answer?

A latency histogram may aggregate thousands of requests in each bucket. An exemplar can attach the trace ID of a sample request to the corresponding metric point. When Grafana and the datasource are properly configured, viewers can select the exemplar to open the trace.

**An exemplar is not a record of every request.** It only appears when instrumentation, client/exporter, Prometheus or the metrics backend, and Grafana support storing/displaying exemplars.

### 5.2. Exemplar Flow

~~~mermaid
sequenceDiagram
    participant App as Instrumented Application
    participant Prom as Prometheus
    participant Graf as Grafana
    participant Tempo as Tempo
    App->>Prom: Metric sample + exemplar trace ID
    Prom-->>Graf: Query metrics and exemplars
    Graf->>Tempo: Open trace by exemplar
    Tempo-->>Graf: Trace and spans
~~~

### 5.3. Conditions to Verify

1. The application emits metrics with exemplars, typically from histogram observations or compatible instrumentation.
2. The exemplar contains a valid trace ID, and the trace is exported to the traces backend.
3. Prometheus/metrics backend is configured to accept and retain exemplars according to version capabilities.
4. The Prometheus datasource in Grafana can return exemplars.
5. The Grafana panel/visualization displays exemplar markers.
6. The Tempo datasource is selected as the trace destination, and the viewer has access permissions.
7. The ID is passed in the correct format; the trace is still within retention and can be found.

Configuration names, storage limits, and UI paths depend on the Prometheus/Grafana version and compatible backend. Check the actual configuration instead of copying a parameter from another version without verification.

### 5.4. Selecting an Exemplar on Time Series

When exemplars are enabled and data is available:

- Select the time range containing the latency/5xx spike.
- Observe the exemplar markers on the chart.
- Open the marker and verify the trace ID/target datasource.
- Verify that the trace service, timestamp, and duration match the metric point.
- If the trace is not found, check sampling, retention, ID mapping, and time range.

If there are no markers, instrumentation may not be emitting exemplars or the backend may not be storing/returning them. Do not conclude that metrics have no errors just because there are no exemplars.

### 5.5. Exemplars and Cardinality

Exemplars are the appropriate place to attach a sample trace ID to a metric observation; there is no need to create a Prometheus trace_id label on every time series. Using trace ID as a regular label can create a new series for every request, causing massive cardinality and storage costs.

## 6. Metrics → Logs When Exemplars Are Unavailable

Not every stack emits exemplars. A data link from a metrics panel to Loki Explore is still useful if it can pass service, environment, region, and time range.

### 6.1. Link by Scope Instead of Pretending to Have a Request ID

For example, a 5xx-by-service panel can open Loki with:

- service name;
- environment;
- region if the label exists;
- time range surrounding the spike;
- an appropriate level/error filter or status code field.

This is **correlation by scope and time**, and does not guarantee that every log belongs to the exact request that produced the metric point.

### 6.2. Illustrative Loki Query

Suppose Loki has stream labels service_name, env, region, and level is a JSON field:

~~~logql
{service_name="checkout", env="prod", region="ap-southeast-1"}
| json
| level="error"
~~~

Before using it, inspect labels in Loki Explore. If level is already a stream label, you do not need to parse JSON to filter it. If the JSON field has a different name, adjust the query to match the actual schema.

### 6.3. Creating a Data Link from a Panel

A data link typically requires:

1. Target datasource set to Loki or an appropriate dashboard/Explore view.
2. Target query containing the necessary service/environment variables or values.
3. Time range passed from the current view or a window around the selected point.
4. Safe URL/target containing no credentials.
5. Viewer users having read permissions on the Loki datasource.

Grafana has different context variables and data link mechanisms depending on panel/version. Use the editor in the deployed version to pick the right fields/variables rather than hard-coding unsupported syntax.

## 7. Logs → Traces Using Trace ID and Derived Fields

This is a common journey: read an error log, click the trace ID to open the corresponding trace in Tempo.

### 7.1. Log Record Requirements

The log needs to contain the trace ID in a parseable field. For example:

~~~json
{
  "level": "error",
  "service_name": "checkout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "message": "payment dependency timeout"
}
~~~

The field can be in JSON, logfmt, or a structured text format. Avoid unstable fields embedded in free-form messages if structured logging can be used.

### 7.2. Derived Fields in the Loki Datasource

The Grafana Loki datasource can support configuring **derived fields** to extract a value from a log line/parsed field and create a link to another datasource, such as Tempo.

Conceptual setup:

1. Open the managed Loki datasource configuration.
2. Add a derived field with a display name, e.g., Trace ID.
3. Choose the parsed field or a regex matching the log format.
4. Configure the target datasource as Tempo.
5. Choose how to pass the extracted value into the trace query/URL according to version features.
6. Save the configuration per governance procedures and test with a log record that has a real trace.

The UI may call this Derived fields, Correlations, or use a different editor depending on the version. Do not edit a production datasource directly without authorization.

### 7.3. Illustrative Regex

For a 32-character hex trace ID in text logs, a conceptual regex:

~~~regex
trace_id[=: ]+([0-9a-fA-F]{32})
~~~

The regex must be adjusted for the actual log format. If the trace ID is in an already parsed JSON field, using structured field extraction is usually more reliable than a regex on the raw line.

### 7.4. Trace ID Is Not a Good Default Stream Label

In Loki, stream labels determine grouping/streams and strongly impact cardinality. Making trace_id a stream label creates a huge number of streams. Generally, keep trace ID in the log body/parsed field or structured metadata depending on pipeline and version capabilities, then use a derived field to create the link.

### 7.5. Testing the Link

- Pick a log with a real trace ID.
- Click the link.
- Confirm Tempo receives the exact trace ID.
- Verify the trace displays the matching service and time.
- Test a log without a trace ID.
- Test a malformed ID.
- Test with a Viewer who lacks Tempo permissions.

If there is no trace ID, the link must be absent or indicate this clearly; do not send the user to a random trace.

## 8. Traces → Logs: Viewing Events Around a Span

From a trace in Tempo, investigators often want to view logs from the same service during the span's execution window.

### 8.1. Trace-to-Logs Requires Attribute Mapping

The configuration needs to know:

- The trace resource attribute containing the service name;
- span/resource attributes containing environment, namespace, pod, or instance if present;
- the corresponding log stream label/field;
- the trace ID field in logs if exact filtering is desired;
- the target Loki datasource UID;
- how to open logs within the appropriate time window.

Some Grafana/Tempo versions support configuring Trace to logs or trace-to-logs correlation. Field names and context passing methods may vary; test with the exact plugin/version.

### 8.2. Two Levels of Log Lookup

**Level 1 — By trace ID:** most accurate when logs contain the trace ID:

~~~logql
{service_name="checkout"} |= "4bf92f3577b34da6a3ce929d0e0e4736"
~~~

This example searches for the trace ID string in the log line. If the trace ID is a parsed field, a structured field filter may be better. This query does not assume trace ID is a stream label.

**Level 2 — By service and time range:** used when logs lack a trace ID or only broad context is needed:

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

Level 2 may return logs from many concurrent requests. Do not claim every line belongs to the trace being viewed.

### 8.3. Time Window

A span has a start time and duration. Logs have their own timestamps. When jumping from a trace to logs, you may need:

- a window surrounding the span with some buffer before/after;
- consistent timezones;
- checking for clock skew between hosts;
- accounting for log ingestion delay;
- preserving the trace ID if available.

If you only use the entire dashboard's time range when the trace occurred over a very short interval, the log results may be overly broad.

## 9. Profiles: From Traces/Metrics to Stacks and Hot Paths

Continuous profiling adds a perspective on **execution cost**. Grafana Pyroscope or a compatible profiling backend can collect and display profiles by service, time, and labels.

### 9.1. What Do Profiles Show?

Depending on the runtime, agent, and profile type, you may have:

- CPU profile: where CPU is spent;
- allocation/alloc-space: where allocations are created;
- in-use/heap: memory currently retained;
- goroutine/thread profile: state of execution threads;
- mutex/block/wait: contention or waiting if supported by the runtime.

Not all languages, agents, or environments support all types. Verify the actual profile types before naming panels.

### 9.2. Flame Graph

A flame graph represents stack samples:

- The width of a branch typically reflects its relative sample share/proportion.
- Function frames are stacked by call stack.
- A wide branch can be a hot path worth investigating.
- Height represents stack depth, not the individual duration of a single request.

Flame graphs are based on sampling/statistics. Do not interpret a wide branch as sole proof that the function caused latency for a specific trace.

### 9.3. Profiles by Service and Time Range

The typical journey is:

1. Metrics show checkout CPU or latency increasing.
2. Select the matching service/environment/time range.
3. Open the Pyroscope profile datasource.
4. Select the profile type (e.g., CPU).
5. Compare the window before and during the incident.
6. Use the flame graph/differential view to find function stacks with increased share.
7. Return to traces/logs to check whether the function or request is related.

Profiles typically aggregate many operations over a time interval and are not necessarily tied to a single trace ID.

### 9.4. Trace-to-Profile Correlation

Some stacks/versions may support linking between spans and profiles or span profiles. This capability depends on instrumentation, profile format, labels, and datasource integration. Do not assume every trace has a corresponding profile.

For reliable correlation:

- service identities must match;
- time range/profile window must cover the span;
- profile type and runtime must be compatible;
- if span/trace context exists in profiles, it must be collected and preserved accurately;
- target datasource must be accessible;
- sampling/profile granularity must be sufficient for the question.

If only service-level and time-range aggregated profiles are available, document it as **service/time-window level evidence**, not the exact stack of that single request.

### 9.5. Do Not Confuse CPU Profiles with Latency Breakdown

A CPU profile shows where threads spent CPU during sampled intervals. A slow span may be waiting on network/database/locks and consume very little CPU. When a trace shows a DB span taking 900 ms while the CPU profile shows no corresponding hot function, that is not a contradiction: wait time does not equal CPU time.

## 10. Configuring Grafana Correlations and Data Links

Grafana provides several linking mechanisms. Choose the mechanism based on the question and datasource capabilities.

| Mechanism | Common Source → Target | When to Use |
|---|---|---|
| **Exemplars** | Metrics → Trace | Metric observation has a sample trace ID |
| **Data links** | Panel/field → dashboard or Explore | Navigate by labels, time range, or field |
| **Derived fields** | Loki log field → Tempo | Extract trace ID from log line/field |
| **Trace to logs** | Tempo span → Loki | View logs by service/time/trace ID |
| **Correlations** | Field/context in one datasource → another datasource query | Create mapped links |
| **Profiles links** | Trace/metrics → Pyroscope | Investigate stacks/profiles in the relevant window |

Names and capabilities may vary by Grafana version, datasource plugin, and edition. Check the menus/configuration of the deployed environment.

### 10.1. What Should a Data Link Pass?

A link from a metrics panel may need:

- service;
- environment;
- region/cluster;
- version;
- timestamp or time range;
- trace ID if available;
- target datasource.

Do not pass all labels unconditionally. Only pass dimensions that are meaningful at the destination and permitted.

### 10.2. Correlation Does Not Replace the Underlying Query

A link can open Explore with pre-filled filters. The user still needs to inspect the actual query, datasource, and time range. Do not treat being able to click a link as proof that the target query returns the right data.

### 10.3. Avoid Hard-Coding Wrong Environment Datasource UIDs

Provisioned dashboards in lab, staging, and prod may use different datasource UIDs. Use datasource variables or appropriate provisioning configuration when needed; verify the UID in the target environment. Do not copy an Explore URL with a lab UID and ship it expecting it to work in prod.

## 11. Preserving Time and Timezone Across the Journey

Correlation often fails even with a valid trace ID because logs/metrics fall outside the viewed time range.

### 11.1. Different Timestamps

- Metric sample timestamp;
- exemplar timestamp;
- trace start/end;
- log event timestamp;
- log ingestion timestamp;
- profile sample/window;
- deploy/incident time.

An event may occur at 10:00:01 UTC but be ingested into Loki at 10:00:08 UTC. If the log query is too narrow or uses the wrong timestamp field, the log line may not appear.

### 11.2. Clock Skew

Nodes with unsynchronized clocks can make event ordering look wrong. Check NTP/clock synchronization and display timezones. Do not infer causal ordering from timestamps when clocks across systems are not yet trustworthy.

### 11.3. Expanding Time Range Intentionally

When clicking from an exemplar, you usually need the specific trace. When clicking from a service-level panel, you may need a window surrounding the spike. When opening logs from a span, the window should cover the span plus log delay.

Avoid opening a full 24 hours on every click if the goal is just inspecting a few minutes of an incident; too many logs/traces slow down investigation and make it easy to miss details.

### 11.4. Relative and Absolute Time

A dashboard using Last 1h shifts with the current time. A concluded incident needs an absolute time range to reproduce. When sharing URLs, ensure from/to or time range parameters are passed properly per Grafana's supported mechanism rather than manually constructing invalid URLs.

## 12. Sampling, Retention, and Correlation Gaps

In many systems, there is not a trace for every request. Sampling can be head-based, tail-based, or backend-policy-driven. Profiles are also sampled; logs can be dropped or retention-limited.

### 12.1. Not Finding a Trace Does Not Mean the Request Never Happened

Possibilities:

- The request was not sampled.
- The trace was dropped in the pipeline.
- Context propagation broke, resulting in a different trace ID.
- The trace expired past retention.
- Wrong tenant/datasource.
- Trace ID was parsed incorrectly.
- Incorrect query time range/timezone.

Check sampling status and the pipeline before concluding the application failed to create traces.

### 12.2. Exemplars Do Not Guarantee Trace Persistence

Metrics may be retained longer than traces. An old exemplar may have a validly formatted trace ID whose trace has expired past retention. The link should clearly indicate that the trace was not found, and the on-call engineer can pivot to logs or aggregated data.

### 12.3. Profiles Have Sampling Bias

Profile samples depend on the profiler, runtime, interval, and profile type. A short, rarely executed function may not appear. A profile lacking that function does not prove the function was never executed.

### 12.4. Logs Can Be Missing or Duplicated

- Log sampling;
- drops due to pipeline/backpressure;
- retries causing duplicates;
- incorrect multiline parsing;
- incorrect timestamp parsing;
- inconsistent log levels.

Counting error logs does not equal counting failed requests. Use proper metrics for rates/totals, logs to understand events, and traces to inspect request paths.

## 13. Security and Access Control in Signal Correlation

A dashboard might allow a Viewer to read Prometheus while prohibiting access to sensitive logs or another tenant's traces.

### 13.1. Permissions Must Be Checked at the Target Datasource

Verify:

- dashboard/folder permissions;
- Prometheus/Loki/Tempo/Pyroscope access permissions;
- tenant/organization scope;
- datasource proxy and credentials;
- permission to open Explore;
- permission to access the target dashboard.

A link may work for an Admin but fail for a Viewer. Acceptance-test using the actual operational role.

### 13.2. Do Not Embed Secrets in Links

Do not put API keys, bearer tokens, passwords, or session secrets into data links/URLs, panel descriptions, variables, or screenshots. Use managed datasource credentials and authentication mechanisms.

### 13.3. Filtering Sensitive Data

Logs and traces can contain emails, phone numbers, user IDs, request/response bodies, authorization headers, session IDs, or payment data. Configure redaction at the instrumentation/collector/pipeline layer and verify access controls. Use trace ID solely as a correlation key; do not let traces carry sensitive data outside policy.

### 13.4. Tenant Boundaries

If Prometheus, Loki, and Tempo use multi-tenancy, links must open the right tenant. An identical trace ID in two tenants does not mean the same trace. Check tenant context and datasource UID instead of just looking at the service name.

## 14. Diagnostic Procedure When a Link Fails

| Symptom | Check in Order |
|---|---|
| Exemplar marker does not appear | Does the metric have exemplars? Does instrumentation/exporter support it? Does backend ingest and return exemplars? Does the panel support it? |
| Clicking exemplar fails to find trace in Tempo | Trace ID, target datasource, tenant, sampling, retention, time range |
| Log has trace ID but no link | Field extraction, derived field regex, datasource mapping, config/plugin |
| Link opens Tempo but shows wrong trace | Regex captures wrong ID, wrong field format, wrong URL interpolation |
| Trace-to-logs returns too many logs | Missing trace ID filter, wide time range, insufficient service mapping |
| Trace-to-logs returns No data | Attribute mapping, Loki labels, log ingestion delay, permissions |
| Profile link is empty | Profile datasource, service labels, profile type, retention/window |
| Profile does not match span | Only service-level profile available; missing span context; time mismatch |
| Viewer cannot open Explore | RBAC, datasource permissions, folder/datasource access |
| Link works in lab, fails in prod | UID, tenant, labels, URL/base path, provisioning |
| Service name differs across sources | Instrumentation/collector mapping and per-backend schema |
| Trace is split into multiple parts | Propagator, headers, async context, gateway, messaging |
| Log timestamp appears unexpectedly early/late | Clock skew, timestamp parsing, timezone, ingestion delay |

### 14.1. Check End-to-End, Not Just the URL

When a link breaks:

1. Record the source panel/log/span and selected field value.
2. Verify the trace ID/service/region value was extracted accurately.
3. Open the target datasource directly in Explore.
4. Run the query manually with the same time range and tenant.
5. Compare results with the generated link.
6. Test as a Viewer.
7. Check whether provisioning/config overwrote UI changes.

### 14.2. Do Not Fix Errors by Granting Unconditional Permissions

If a Viewer lacks Loki read permissions, do not grant Admin just to make the link work. Determine what data is allowed to be viewed and design the investigation path appropriately for that role.

## 15. Case Study: Checkout p95 Spike and Payment Timeouts

### 15.1. Initial Signals

Grafana dashboard for service checkout, environment prod, region ap-southeast-1:

- p95 rises from 180 ms to 1.4 s;
- 5xx ratio rises from 0.2% to 4.8%;
- RPS is relatively stable;
- a new deployment version appeared near the spike time.

These are indicators to investigate, not a conclusion that the deployment caused the failure.

### 15.2. Step 1 — From Metrics to Exemplar/Trace

The on-call engineer opens the p95 Time series, locates the spike region, and selects an exemplar if available. The opened trace shows:

- root span belongs to checkout;
- span calling payment lasts 900 ms;
- other spans are shorter;
- the trace was sampled and has a trace ID.

If no exemplar exists, the engineer can search traces by service/time in Tempo, though the result set is broader and not guaranteed to be the exact request that produced the metric point.

### 15.3. Step 2 — From Trace to Logs

From the trace, open logs by trace ID or by service/time:

~~~logql
{service_name="checkout", env="prod"}
| json
| trace_id="TRACE_ID_FROM_LAB"
~~~

Replace TRACE_ID_FROM_LAB with an actual ID from the lab trace. If the pipeline already parses JSON, the query uses a field filter after json. If the pipeline stores trace ID under a different name, adjust for the actual schema.

Logs show a payment dependency timeout message. The investigator continues by checking payment service logs with the same trace ID if context was propagated across.

### 15.4. Step 3 — From Trace to Profile

Open checkout's CPU profile in a window surrounding the spike. The flame graph shows CPU share in the encode payload function increased compared to before the deployment.

This suggests a CPU regression hypothesis in checkout. However, a 900 ms slow payment span may be I/O wait time; the checkout CPU profile does not by itself explain the payment timeout.

### 15.5. Step 4 — Verifying the Hypothesis

Compare:

- traces of the old and new versions;
- payment span duration;
- CPU profile before/after deploy;
- payment timeout logs;
- CPU, connection pool, and dependency latency metrics;
- same region and time range.

If the new version only appears in the failing region, CPU profile increases concurrently, and traces show a longer encode span, evidence for a regression is stronger. If payment spans are slow while checkout CPU is normal, investigate network/payment/database further.

### 15.6. Measured Conclusion

An appropriate conclusion might read: “During this time window, checkout p95 and 5xx increased in region A; sample traces show a slow payment span, and logs with the same trace record timeouts; checkout profile shows increased CPU in encode after rollout. Further payment/network checks are needed before asserting a single root cause.”

This phrasing distinguishes **observation**, **correlation**, **hypothesis**, and **confirmatory evidence**.

## 16. Lab: Building the Metrics → Logs → Traces → Profiles Journey

### 16.1. Prerequisites

- Grafana with a Prometheus datasource.
- Loki datasource if performing log correlation.
- Tempo datasource if performing trace correlation.
- Pyroscope/profile datasource if performing profiling.
- Viewer account or lab role with permissions to read the appropriate sources.
- Lab data or authorized data.

If a datasource is unavailable in the environment, mark the corresponding section **NOT APPLICABLE/BLOCKED** and state the reason. Do not assume the stack has all four signals.

### 16.2. Step A — Verify Service and Metrics

In Prometheus Explore:

~~~promql
up
~~~

If a request metric exists:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab"
  }[5m])
)
~~~

Record the service, labels, time range, sample freshness, and query duration. If the metric lacks a service label, use a verified label or note the missing dependency.

### 16.3. Step B — Verify Trace Context

Send a lab request across at least two instrumented services. Verify:

- the trace has a root span;
- child span belongs to the downstream service;
- trace ID remains unchanged across the boundary;
- propagation headers/message context work;
- the trace is exported and found in Tempo.

Do not use production requests or customer data as fixtures.

### 16.4. Step C — Verify Logs Have Trace ID

Generate or select a lab log record emitted within a trace context. Verify the structured trace ID field and span ID if present.

In Loki Explore:

~~~logql
{service_name="checkout", env="lab"}
| json
| trace_id="TRACE_ID_FROM_LAB"
~~~

Replace TRACE_ID_FROM_LAB with an actual ID from the lab trace. If the pipeline does not parse JSON yet, inspect the log line and adjust the parser accordingly.

### 16.5. Step D — Configure Log-to-Trace Link

1. Open the Loki datasource config in the lab environment.
2. Add a derived field using the trace ID field/regex.
3. Select the target Tempo datasource.
4. Save per lab permissions.
5. Open a log with a trace ID.
6. Click the link and compare the trace ID.
7. Test a log without a trace ID and a Viewer without Tempo permissions.

Record the result for each case.

### 16.6. Step E — Verify Metrics Exemplars

If supported by instrumentation and Prometheus:

1. Emit a metric observation with an exemplar in the lab.
2. Verify the exemplar is stored/returned by the backend.
3. Open the corresponding Time series in Grafana.
4. Enable/observe exemplar markers.
5. Click the exemplar to open Tempo.
6. Cross-check the trace ID and time.

If exemplar support is absent, clearly note this part could not be executed. You may build a service/time data link instead, but do not mark it as an exemplar test PASS.

### 16.7. Step F — Trace-to-Logs

From a trace in Tempo, use the trace-to-logs configuration if available. Verify:

- service mapping;
- trace ID mapping;
- time range;
- Loki datasource UID;
- Viewer permissions;
- results do not return logs outside the tenant/scope.

If logs lack trace IDs, test the service/time path and explicitly note the lower precision.

### 16.8. Step G — Profiles

If Pyroscope is available:

1. Select a service and profile type that has data.
2. Select a time range before and during the lab scenario.
3. Open the flame graph.
4. Compare top stack functions/differential profile.
5. If the stack supports span profiles/correlation, open the profile from a trace and verify context.
6. Otherwise, note that profiles only correlate at the service/time-range level.

Do not conclude that a profile lacking a hot path means there is no bottleneck; review the sampling interval, runtime, and profile type.

### 16.9. Step H — Complete the Acceptance Table

| Journey | PASS When | Evidence |
|---|---|---|
| Metrics → Explore | Query has accurate service/scope/time | Query and labels |
| Metrics → exemplar → trace | Marker opens the exact trace ID | Redacted screenshot/trace ID |
| Metrics → data link → logs | Loki opens with the right service/time | Target query and results |
| Logs → trace | Derived field opens the exact Tempo trace | Log record and trace |
| Trace → logs | Logs share the trace or stated scope | Loki query |
| Trace → profile | Matching profile exists or service/time-level clearly noted | Profile type/window |
| Viewer permissions | Target role can open allowed data | Permission test results |
| No data/retention | Does not falsely report Healthy; reason identified | Query results |
| Time consistency | Timestamps/timezones match within acceptable margin | Timestamps |

## 17. Dashboard Design for Correlation

A good dashboard for an investigation journey should organize panels in sequence:

~~~text
[Variables: environment / region / service / version]
[Time range]

1. User impact
   - Availability, 5xx ratio, RPS, p95
   - Freshness / No data

2. Timeline
   - Error/latency time series
   - Deployment / incident annotations
   - Exemplars if available

3. Scope
   - Errors by region/version/route
   - Dependency metrics
   - Top error patterns

4. Investigation links
   - Explore Loki
   - Tempo trace search
   - Pyroscope profiles
   - Runbook / release dashboard
~~~

### 17.1. Panel Links Must Preserve Scope

If a panel aggregates by region, the link should pass the selected region. If a panel breaks down by service/version, the link should preserve both service and version when the target datasource has that attribute. Do not pass a broad All value to a target query if it could make the query too large or cross tenants.

### 17.2. Preserve a Return Path

Investigators need to return to the overview dashboard with the previous time range and variables. Use supported dashboard links or navigation; check the URL after switching to ensure context is not lost.

### 17.3. Avoid Cramming All Raw Data into One Dashboard

An overview dashboard should aid detection and orientation. Explore Loki/Tempo and profile views are where to inspect details. A raw logs table with thousands of rows does not improve correlation if it lacks filters and context.

## 18. Provisioning and Managing Correlation Configuration

Correlation may be configured in dashboard JSON, datasource settings, plugin configs, or provisioning depending on the feature. Not everything lives in a single dashboard file.

### 18.1. Configurations to Manage

- datasource UIDs and mappings across Prometheus/Loki/Tempo/Pyroscope;
- exemplar settings;
- derived fields;
- trace-to-logs settings;
- correlations/data links;
- variables and query filters;
- time range behavior;
- permissions/tenant scope;
- redaction and secret handling.

### 18.2. Per-Environment Review

When promoting a dashboard from lab to staging/prod:

1. Check datasource UIDs/variables.
2. Check service labels and resource attributes.
3. Check target links, base URL, and tenant.
4. Check Viewer permissions.
5. Check trace retention/sampling and Loki retention.
6. Check profile datasource and profile types.
7. Test actual links after provisioning.
8. Document any version/plugin dependencies in the configuration.

### 18.3. Avoid UI Edits Getting Overwritten by Provisioning

If datasources or dashboards are managed as code, update the configuration source under version control and review. UI-only edits may not survive the next sync.

Do not commit API keys or datasource secrets into dashboard JSON. Use secret management supported by the organization.

## 19. Checklist Before Publishing a Correlation Journey

- [ ] Service identity is consistent or has a documented mapping.
- [ ] Environment/region/version/namespace have clear names and semantics.
- [ ] Trace context is injected/extracted across services that need correlation.
- [ ] Async/message queues have dedicated context propagation mechanisms.
- [ ] Logs include structured trace IDs when emitted inside a request context.
- [ ] Trace ID is not placed into high-cardinality Prometheus/Loki stream labels.
- [ ] Exemplars are tested end-to-end if used.
- [ ] Metrics panels have fallback data links when exemplars are absent.
- [ ] Loki derived fields extract the exact trace ID and target the right Tempo datasource.
- [ ] Trace-to-logs preserves service/time/trace ID when available.
- [ ] Profile datasource has accurate service labels and profile types.
- [ ] Aggregated profiles are not interpreted as a single request's exact stack without span correlation.
- [ ] Time range, timezone, clock skew, and ingestion delay have been verified.
- [ ] Sampling/retention are explained when traces/profiles are not found.
- [ ] Links work for Viewers, not just Admins.
- [ ] Tenant boundaries and datasource UIDs match the environment.
- [ ] No credentials, tokens, or sensitive data appear in links/screenshots.
- [ ] Correlation has been tested with a real lab trace ID.
- [ ] Missing trace IDs are handled gracefully by links.
- [ ] No data/timeout/permission errors are not mistaken for Healthy.
- [ ] Correlation supports hypothesis testing and is not presented as automatic causal proof.
- [ ] Configuration is provisioned/reviewed and protected from unexpected overwrites.
- [ ] Runbook/return path to the overview dashboard is available.

## 20. Self-Assessment Exercises

### Exercise A — Choosing Signals

A dashboard shows 95% CPU, 2s p95 latency, and rising 5xx errors. Describe the questions metrics, logs, traces, and profiles can answer. State one limitation for each signal.

### Exercise B — Broken Trace Context

Gateway generates trace ID A, while checkout service generates trace ID B. List the checkpoints across propagator, HTTP headers, async tasks, and instrumentation. Why does matching timestamps not prove A and B belong to the same request?

### Exercise C — Exemplar Fails to Open Trace

A panel has an exemplar marker, but clicking it fails to find the trace. List at least five possibilities and the inspection order: trace ID, Tempo datasource, tenant, sampling, retention, time range, and permissions.

### Exercise D — Logs-to-Trace

A JSON log has trace_id but no link. Design a derived field, explaining how to choose the Tempo datasource, regex/field extraction, and a test with a log lacking a trace ID.

### Exercise E — Trace-to-Logs

A span runs from 10:00:00 to 10:00:02. Logs are ingested with an 8-second delay. Why might a very narrow query based on ingestion time miss the log? Propose a time window and how to verify timestamps.

### Exercise F — Profile Shows No Bottleneck

A trace shows a DB span waiting 900 ms, while the CPU profile shows no obvious hot function. Why do these two facts not contradict each other? What wait times, network/database metrics, and profile types should be checked?

### Exercise G — Cardinality

A team plans to add trace_id to metric labels to create links. Explain the impact on time series count and propose exemplars or log fields/derived fields instead.

### Exercise H — Wrong Service Correlation

Prometheus uses service=checkout, Loki uses service_name=checkout-api, and Tempo uses service.name=checkout. Propose a mapping/standardization approach and test queries to prove the link is accurate.

### Exercise I — Viewer Permissions

Admin can open logs/traces, while Viewer can only view metrics. Should the dashboard grant Admin to everyone so links work? Design an appropriate permission scheme and how to display states when a Viewer lacks access.

### Exercise J — Trace Not Found

A log has a valid trace ID, but Tempo has no trace. Distinguish sampling, export failure, retention, wrong tenant, and parse error. Each hypothesis requires a check.

### Exercise K — Evaluating Conclusions

Metrics show p95 rose after deploy, traces show a slow payment span, and profiles show increased encode CPU. Write a conclusion separating: observations, correlations, hypotheses, and missing evidence before blaming the deployment.

## 21. Key Takeaways

**Correlation is the path that preserves context across signals.** Metrics detect and scope issues; exemplars can link a metric point to a trace; logs provide events and trace IDs; traces reveal request paths and span timings; profiles help locate stacks/hot paths over time. No single signal completely replaces the others.

Standardize service identity and resource attributes, propagate trace context across all necessary boundaries, keep trace IDs in logs/fields rather than high-cardinality labels, and configure links with matching schemas, time ranges, datasources, tenants, and permissions. Profiles are usually statistical evidence at the service/time-window level unless the stack supports span-level correlation. Finally, test each journey with lab data and clearly distinguish **linked**, **correlated**, and **proven causal**.
