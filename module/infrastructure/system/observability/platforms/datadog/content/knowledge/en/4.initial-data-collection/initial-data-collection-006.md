# Finding the Same Service Across Metrics, Logs, and Traces

A service can appear in Datadog in multiple forms: request-count metrics, error logs, and spans in APM. If signals carry different service or environment names, an investigator must stitch data together manually and easily misses evidence. When context is unified, you can move from a symptom in metrics to the related group of traces, then find the logs for a specific operation.

This lesson walks through finding the same service across all three signals, starting from a shared identity and drilling down to a single request or job. The goal is to prove the data speaks about the right workload, right environment, and right timeframe, while understanding the degree of linkage each signal supports.

## 1. Two Levels of Correlation to Distinguish

### 1.1. Correlation at the Service and Timeframe Level

Metrics, logs, and traces share:

```text
service:learning-checkout-api
env:lab
version:lab-v1
```

When filtering the same timeframe, learners can inspect the behavior of the same workload group. This is correlation at the service or version level.

For example, metrics show the error rate rising from 10:05 to 10:10; logs of the service in that window contain timeout errors; traces in that window have prolonged dependency calls. These pieces of data support an investigation direction, though they do not yet prove which log line belongs to which request in the chart.

### 1.2. Linking by a Specific Unit of Work

To connect a log to the exact trace or span, tracing context usually needs to be injected into logs through a compatible mechanism. The trace ID identifies the trace; the span ID identifies the operation inside the trace.

An application-generated `request_id` is also useful for finding related records, but it does not automatically become a trace ID. Setting two fields to the same value arbitrarily does not create a valid trace or proper linkage.

| Correlation Level | Commonly Used Context | What Can Be Concluded |
| --- | --- | --- |
| Service | `service`, `env`, time | Data belongs to the same service scope under investigation |
| Version | Add `version` | Data belongs to the selected deployment group or release |
| Trace | Valid trace ID | Record has context associated with that trace as instrumented |
| Span | Matching trace ID and span ID | Record relates to a specific operation within the trace |

Aggregated metrics generally do not retain a per-request ID. Do not expect every metric data point to have a unique link to the exact request that produced it.

## 2. Input Prerequisites

You need a test service with the following configured:

- At least one metric with appropriate service and environment context.
- Logs collected with timestamps and data sufficient to identify the service.
- APM instrumentation producing traces for the operations to observe.
- If jumping directly from logs to traces is desired, correlation mechanisms configured.
- Access permissions for all data types in the right organization/site.

If a signal is not enabled yet, you can still inspect the available signals, but you must clearly note that gap. Do not fabricate a trace field in logs to make the UI look as if APM is present.

Running example throughout the lesson:

| Component | Illustrative Value |
| --- | --- |
| Service | `learning-checkout-api` |
| Environment | `lab` |
| Version | `lab-v1` |
| Normalized route | `/demo/checkout` |
| Test behavior | Normal, slow, or synthetic error |
| Data scope | Data generated specifically for learning |

The metric and log names below are examples to illustrate filtering. If your environment uses different names, substitute the actual emitted and verified data.

## 3. Unifying Identity with service, env, and version

Datadog uses the `service`, `env`, and `version` tags in unified tagging to support data correlation. They must be supplied accurately across each collection pipeline.

```mermaid
flowchart TD
    C["Workload identity: service, env, version"] --> M[Metrics with proper context]
    C --> L[Logs properly recognized]
    C --> T[Instrumented traces and spans]
    T -->|Trace context injected properly| L
```

### 3.1. Service Must Identify the Right Application

Keeping names stable helps locate the same application across environments. For example, you can use `learning-checkout-api` for both lab and production, then distinguish them with `env`.

One service should not turn into multiple names like `checkout`, `checkout-api`, and `checkout-prod` because different teams configured them independently without a convention. Conversely, distinct applications should not be assigned a single service name just so they appear in the same place.

A distributed trace can contain spans from multiple services. You do not need to rename every service to the root service's name to preserve linkage; trace relationships are established by tracing context.

### 3.2. Environment Must Have a Consistent Meaning

`env:lab`, `env:test`, and `env:prod` help separate traffic with different purposes. Before comparing data, confirm they are not mixed across sources.

If metrics use `env:lab` while logs use `env:development`, the same filter will yield different results. If a source gets two conflicting environment values from configuration layers, resolve the conflict instead of adding all values to a query to mask the issue.

### 3.3. Version Helps Compare Changes

`version` should identify a meaningful deployment version. When latency increases after a deploy, filtering by version helps compare new and old groups.

Not every infrastructure metric can be accurately tagged with an application version. A host serving multiple services should not be assigned a single version to force all data into one group. Only correlate by version when the source has that clear relationship.

### 3.4. Inspecting Received Data

Having `service` declared in a configuration file is not enough. Open the actual data in each signal and verify:

| Signal | What to Observe |
| --- | --- |
| Metrics | Whether the tags exist on the metrics in use |
| Logs | Whether service/env/version are parsed and recognized per config |
| Traces | Whether service/env/version of the viewed span or trace group are correct |

Pipelines may use different Agents, libraries, and processing paths. A correct value in logs does not automatically fix a tracer sending a different service name.

## 4. Preparing a Shared Test Window

Generate a small, bounded group of operations in an authorized environment. For example:

1. Record the start time.
2. Send several normal requests.
3. Generate a few slow or synthetic error requests per lab design.
4. Record the end time and running version.
5. If a `request_id` is returned in the response, keep one value to look up details.

Select the same timeframe across Datadog views. If a signal arrives late, expand the window in a controlled way and check the source timestamp.

### 4.1. Clocks and Ingestion Time

When an event happens, when the Agent reads it, and when data becomes queryable do not necessarily coincide. Transport latency or incorrect timestamp parsing can make signals appear misaligned in time.

A log appearing outside the test window does not necessarily belong to a different request. Check timezones and how timestamps are recognized before using time as the basis for stitching data.

### 4.2. Do Not Widen the Window Too Broadly at First

A long range can mix multiple deploys, traffic bursts, and changed resources. Start with a range just wide enough to contain the test, then expand when context is needed.

Keep service and environment filters clear. If investigating a production error, lab data with the same error message is not evidence of that incident.

## 5. Step 1: Finding the Service via Metrics

In metrics exploration or querying, choose a metric actually emitted by the service or clearly related to the service. Verify tags before using it as a starting point.

Suppose the application has a request count metric `learning.checkout.requests`, incremented once per completed operation and carrying appropriate service/env/outcome tags. An illustrative query to view count over an interval is:

```text
sum:learning.checkout.requests{service:learning-checkout-api,env:lab}.as_count()
```

The metric name and counting contract must exist in your environment. For counters via DogStatsD, data may be displayed as a rate; `.as_count()` is used according to counting data semantics to view counts per interval. Do not apply it mechanically to a gauge that does not share that meaning.

If the available metric is a gauge, choose a query and aggregation suited to that quantity. The goal of this step is finding the right service, not forcing every metric into one chart style.

### 5.1. What to Record

- Metric name and meaning.
- Unit, data type, and emitting source.
- Whether `service` and `env` are in query scope.
- Whether version or resource instances can be separated.
- In which interval the symptom under investigation appears.
- Whether traffic volume is sufficient for comparison.

Metrics show magnitude and scope: how many requests, error rates, latency distributions, or resource conditions. From there, choose the operation group and timeframe to inspect deeper.

### 5.2. Avoid Using Host Metrics as the Sole Metric for a Service

A host's CPU may include many processes. A host tag associated with a service does not turn all host CPU into CPU belonging solely to that service.

During investigation, use metrics at the appropriate scope: process, container, service, or application metrics. If only host data is available, note the limitation clearly and cross-check other sources.

### 5.3. Do Not Over-Interpret a Single Aggregated Point

A p95 point describes a percentile of the observed set according to the source mechanism and aggregation used; it is not a single specific request named "the p95 request". A count point may combine requests across multiple instances.

If the UI supports opening traces from a chart, interpret results according to the query scope and provided linking capabilities. Do not assume the first trace is the sole source of the selected metric point.

## 6. Step 2: Finding Logs for the Same Service

In Logs Explorer or the corresponding log search feature, start with the same timeframe and scope:

```text
service:learning-checkout-api env:lab
```

This example uses properly recognized service and env fields/tags. Syntax for a custom attribute may differ from tags or standard fields; inspect the data and how it is parsed.

An application log might contain:

```json
{
  "timestamp": "2026-11-29T03:05:10.250Z",
  "level": "ERROR",
  "service": "learning-checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "message": "Synthetic payment dependency timed out",
  "route": "/demo/checkout",
  "outcome": "dependency_error",
  "duration_ms": 1200,
  "request_id": "lab-demo-001"
}
```

These values are illustrative, not real data in your account. The pipeline must parse timestamps, severity levels, and fields as configured for them to behave as expected in queries.

### 6.1. Narrowing Down with Meaningful Attributes

If you have a synthetic `request_id` from the response and that attribute is parsed, you can search with the corresponding attribute syntax, for example:

```text
service:learning-checkout-api env:lab @request_id:"lab-demo-001"
```

If investigating a group of errors, filter by recognized severity or error type. Avoid searching only for a string like `timeout` across all services and treating every match as related.

### 6.2. Reading Logs for Additional Context

Logs can help determine:

- Specific error or business state.
- Which dependency was called.
- Whether retries occurred.
- Whether the final outcome differed from intermediate errors.
- Which version or attributes were attached to the scenario.

A single request can generate multiple logs or no logs along one branch. The number of error log lines does not automatically equal the number of failed requests. If a request times out and then succeeds on retry, intermediate error logs and the final outcome must be read together.

### 6.3. Missing Logs Must Be Checked as an Evidence Gap

Not finding logs can be due to the source not writing, wrong filters, timestamps outside the window, sampling/filtering, latency, or data policies. Trace through the collection path when the cause is unknown.

Widening the time range only helps certain cases. It does not fix a mislabeled service or an unenabled log source.

## 7. Step 3: Finding Traces for the Same Service

In APM or Trace Explorer, filter by service, environment, and the same timeframe. If version is available, filter further by the test run's version.

An illustrative search scope:

```text
service:learning-checkout-api env:lab
```

Field names, filters, and display can depend on the view in use. Confirm in span details that service/env/version are right, rather than relying only on the page title.

### 7.1. Choosing Traces Relevant to the Question

From the symptom in metrics, select the group to inspect:

- Slow requests to find time-consuming operations.
- Error requests to find where errors originated or were recorded.
- A specific route to avoid mixing different kinds of work.
- A new version to compare deployment changes.

Use multiple representative cases when you need to understand recurring patterns. The single slowest trace might be a rare edge case and not describe all traffic.

### 7.2. Reading Spans and Timing Relationships

Example:

```text
learning-checkout-api: handle checkout
├─ validate input data
├─ call payment dependency
│  ├─ first call timed out
│  └─ retry call
└─ record aggregate result
```

Traces help locate execution paths and time breakdown. Do not sum all spans to infer latency because spans can be nested or execute in parallel.

If a service has a long outer span with no inner detail, note that instrumentation is missing. Do not conclude with certainty that CPU, database, or locks are the cause from a blank span gap alone.

### 7.3. Understanding the Impact of Sampling and Retention

A request that occurred may not have a retained trace available to search. Collection, sampling, selection, and retention mechanisms depend on configuration.

Therefore:

- Not seeing a trace does not prove the request did not exist.
- The number of error traces in search results is not automatically the total number of error requests.
- A set prioritizing slow or error traces may not represent all traffic.

Use appropriate metrics to measure prevalence, and traces to understand mechanisms and execution paths of observed cases.

## 8. Step 4: Moving from a Log to the Exact Trace

### 8.1. Tracing Context Must Be Injected into Logs

Instrumentation and logging libraries can work together to insert correlation identifiers. When supported integration is active, logs can contain fields such as:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "message": "Synthetic dependency timeout",
  "request_id": "lab-demo-001",
  "dd.trace_id": "<TRACE_ID_PROVIDED_BY_TRACER>",
  "dd.span_id": "<SPAN_ID_PROVIDED_BY_TRACER>"
}
```

This illustrates correlation context, not usable IDs. Actual field names and formats must follow the library and log processing rules in use. Do not copy placeholders into live logs to fake links.

Identifiers must remain intact in supported formats. Operations such as converting to numeric types without enough precision, truncating strings, or altering representations can break links.

### 8.2. Checking Proper Execution Context

Logs must be written within the context of the request or task they describe. With asynchronous processing, thread pools, or background tasks, context may need to be propagated using compatible instrumentation mechanisms.

If a log is written after the span context has ended or on another task, it may lack IDs or carry unexpected IDs. This is a context propagation issue, not necessarily a Datadog UI bug.

### 8.3. Confirming Bidirectional Links When Supported

In log details, use the correlation link to the trace if provided. Then check the service, timestamp, operation, and spans to confirm it is the same scenario.

From a trace, search for related logs in the same context if that capability is supported. If there is no direct transition link, you can use the IDs with an appropriate query, while still checking that fields were recognized properly.

A link with a valid ID may still fail to open data if the trace or log was not retained, retention expired, or the user lacks permissions. Distinguish correlation errors from the link target no longer being available.

## 9. A Complete Investigation Workflow

Suppose a synthetic test run shows checkout is slow and has errors on some requests.

### Phase A: Measure the Symptom

Metrics show traffic, errors, and latency changing during the test window. Filter `service:learning-checkout-api`, `env:lab`, then version if available.

Record the scale and timeframe. If there are multiple instances, check whether one specific group differs from the rest.

### Phase B: Find the Execution Path

Open traces for the same service, environment, and test window. Slow traces show time concentrated in the dependency call. Inspect retries and wait durations.

The conclusion at this phase is that the execution path has a noticeably slow segment, not yet that every request to the service shares that issue.

### Phase C: Read Detailed Context

Search logs from the trace or use shared filters if links are not yet present. Logs show a timeout on the first call and whether the subsequent retry succeeded or failed.

Cross-check the final response. Do not confuse an intermediate error log with the end user's final outcome.

### Phase D: Check Versions and Changes

If a deploy happened during that window, compare relevant versions and configurations. Proximity in time creates a hypothesis, requiring more evidence of scope and mechanism.

After a test change or rollback per lab procedure, generate new data and check metrics, traces, and logs together. An error message disappearing is insufficient if traffic also stopped.

### Phase E: Record Conclusions Along with Limitations

Example of an evidence-based statement:

> During the test window, metrics recorded an increase in error requests. Observed traces of the same service and version show retries to a dependency prolonging the operation. Related logs confirm a timeout on the first call. It is not yet confirmed that all slow requests share the same cause because the retrieved trace set is subject to data selection policies.

This phrasing clearly separates magnitude measured by metrics, mechanism seen in traces, and details from logs.

## 10. Troubleshooting Missing Links Table

| Symptom | Possibilities to Check | Required Evidence |
| --- | --- | --- |
| Metrics exist but searching logs for same service finds none | Different service/env, log source unenabled, wrong time | Log at source, collection status, received log context |
| Logs exist but APM lacks corresponding service | Tracer inactive or different name set | Instrumentation config, actual spans, and tracing intake |
| All three signals exist but versions differ | Multiple versions running concurrently or config mismatch | Deployment version and each signal's context |
| Log has request ID but no trace link | Request ID is not tracing context | Tracer-provided trace/span IDs, injection and parsing |
| Log has IDs but cannot open trace | Wrong format, trace not retained, or permissions | ID values, correlation config, retention period, and permissions |
| Metric lacks service tag | Host-scoped metric or lacks context tagging | Metric source meaning and tag design |
| Trace spans multiple services | Can be a normal distributed trace | Span relationships and accurate identity of each service |
| Same service data has misaligned timestamps | Clocks, timestamp parsing, or latency | Source timestamp and ingestion time |
| Counts of logs, traces, and requests do not match | Multiple logs per request, sampling, retention, or count definitions | Per-source contracts and processing policies |
| Clicking a chart opens traces unlike a single point | Metric aggregated multiple observations | Query scope, source grouping, and linking feature in use |

## 11. Keeping Data Useful and Costs Controlled

To correlate the three signals, having the right context matters more than adding every field everywhere.

- Use `service`, `env`, `version` where they are meaningful for the source.
- Keep metric tags within an appropriate value set; avoid trace IDs or request IDs in metric tags.
- Put investigative details into logs or traces according to purpose and data policy.
- Collect enough to detect and explain important scenarios.
- Check the impact of sampling, indexing, and retention on transitioning between signals.

You do not need to log entire bodies or headers to connect a request. Valid tracing context along with selected attributes typically serves correlation better and reduces unnecessary data.

When changing a service name, pipeline, or tracing library, re-verify the linkage paths. A small change in context can cause existing dashboards and queries to miss new data.

## 12. Hands-On Exercise: Finding the Same Service

Choose a test service with authorized data paths already in place. Complete the following table using observed data:

| Item | Result to Record |
| --- | --- |
| Organization/site | Scope being viewed |
| Service/env/version | Values in each signal type |
| Timeframe | Start and end time of the test run |
| Metric | Name, meaning, unit, tags, and query |
| Representative log | Timestamp, outcome, request ID if present |
| Representative trace | Service, operation, notable spans |
| Correlation | Which context links them, whether verified |
| Limitations | Sampling, retention, missing data, or permissions still affecting view |

Then perform:

1. Generate a small test run with known behavior.
2. Find the service in metrics and identify the symptom in the same timeframe.
3. Search logs with the same service/env, then narrow by version or appropriate attributes.
4. Search traces and explain a long or error operation in a representative trace.
5. If correlation is enabled, navigate between the log and trace and confirm they share the same context.
6. If not yet linked, point out the missing link rather than manually fabricating IDs.
7. Explain why log, trace, and request counts are not inherently equal.
8. Choose one small change in tags or instrumentation that would make the investigation clearer.

The lesson is complete when the learner locates the same service across available signals and accurately describes the level of correlation between them. Metrics measure symptoms and scope; traces clarify execution paths; logs supply details. Shared context and properly propagated identifiers turn three data sources into a verifiable investigation workflow.
