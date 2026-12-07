# Distinguishing Span, Datapoint, and Log Record Access Contexts in OTTL

OpenTelemetry Collector can transform telemetry before sending it to backends. In the Transform Processor, statements are written in **OpenTelemetry Transformation Language (OTTL)**. OTTL lets you read and update attributes, rename fields, filter, or normalize data according to the active processing context.

A crucial detail is that an OTTL statement always operates on a specific object type. In traces, the object may be a span or a span event; in metrics, a metric or a datapoint; in logs, a log record. These objects may share a field named `attributes`, yet each field belongs to a different data level.

This lesson explains how to select an OTTL context, distinguish spans, datapoints, and log records, understand their relationship to Resource and Instrumentation Scope, and apply them to traces, metrics, and logs pipelines for Java/Spring Boot applications.

## 1. OTTL Context Is the Scope of a Statement

OTTL is an expression language used in Collector components such as the Transform Processor. A statement reads or updates paths on the object represented by the active context.

The context determines:

- Which type of object the statement runs on.
- Whether one execution corresponds to a span, a datapoint, or a log record.
- Which field `attributes`, `name`, `body`, or `value` refers to.
- How parent objects such as Resource or Instrumentation Scope are accessed.

For example, the following statement updates span attributes when the context is `span`:

~~~yaml
trace_statements:
  - context: span
    statements:
      - set(attributes["app.component"], "checkout")
~~~

If the exact same statement `set(attributes["app.component"], "checkout")` is placed under `context: datapoint`, it updates the attributes of each metric datapoint. The statement looks identical, but the modified object differs.

### 1.1. Context Is the Execution Level, Not the Signal Name

Signal identifies the telemetry type: traces, metrics, or logs. Context specifies the data level inside that signal.

| Signal | Common context | Processed object |
|---|---|---|
| Traces | span | One span |
| Traces | spanevent | One event inside a span |
| Metrics | metric | Definition of one metric |
| Metrics | datapoint | One data point of a metric |
| Logs | log | One log record |
| Multiple signals | resource, scope | Metadata of Resource or Instrumentation Scope |

One trace contains many spans; one span can contain many events. One metric can contain many datapoints. One Resource can be attached to many telemetry records emitted by the same process or service.

Therefore, choosing the right context determines whether a statement affects one object or many objects.

### 1.2. OTTL Context Differs from Java OpenTelemetry Context

In the Java API, `io.opentelemetry.context.Context` holds execution context such as the active span and baggage. It propagates trace context across synchronous or asynchronous calls.

An OTTL context is a concept of the transformation language inside the Collector. It identifies which telemetry object a statement is reading or updating.

Both concepts share the word "Context", yet operate at completely different stages:

- Java `Context` links spans and propagates trace context while the application runs.
- OTTL context helps the Collector select the right data fields when processing received telemetry.

Do not use Java's `Context.current()` to interpret how `context: span` is written in Collector YAML.

## 2. Data Levels Within a Telemetry Record

Before writing OTTL, visualize the data hierarchy the Collector receives.

~~~text
Resource
  └── Instrumentation Scope
        ├── Trace
        │    └── Span
        │         └── Span Event
        ├── Metric
        │    └── Data Point
        └── Log Record
~~~

Resource describes the entity producing telemetry, such as a service, process, host, or container. Instrumentation Scope describes the library or instrumentation component creating the data. Signal records sit beneath these two metadata layers.

Each context has its own paths, though some paths can access parent object information. For example, inside the `span` context, a statement can read `resource.attributes` to retrieve metadata of the service attached to that span.

### 2.1. Resource

Resource describes where telemetry was generated. Common attributes include:

- `service.name`
- `service.namespace`
- `service.version`
- `deployment.environment.name`
- `host.name`
- `cloud.region`
- `k8s.namespace.name`

Resource attributes are typically shared across many spans, metric datapoints, and log records belonging to the same Resource. Modifying Resource can affect how that entire group of telemetry is identified.

Do not put request IDs, user IDs, or message IDs into Resource attributes. Values that change per request belong on the corresponding span, datapoint, or log record, if recording them is truly needed.

### 2.2. Instrumentation Scope

Instrumentation Scope identifies the library or component generating telemetry, usually by name and version. For example, a library may emit metrics under scope `com.example.checkout.metrics`, version `2.1.0`.

Scope distinguishes data created by different instrumentation libraries within the same process. It is not synonymous with Resource: Resource answers "which service/host did this telemetry come from?", whereas Scope answers "which instrumentation library generated this telemetry?".

### 2.3. Signal Record

Beneath Resource and Scope, each signal has its own objects:

- A span describes an operation with start and end times.
- A datapoint holds a metric value at a timestamp or across a time interval.
- A log record holds a log event, including body, severity, timestamp, attributes, and optionally trace correlation.

These objects have distinct schemas. You cannot assume every field on a span also exists on a datapoint or log record.

## 3. Span Context: Processing One Span

The `span` context is used in `trace_statements`. A statement in this context executes for each span in trace data.

A span typically contains fields such as:

| Path in `span` context | Meaning |
|---|---|
| name | Operation name |
| kind | SpanKind such as INTERNAL, SERVER, CLIENT |
| trace_id | Trace ID |
| span_id | Span ID |
| parent_span_id | Parent's Span ID |
| status.code | Span status code |
| status.message | Span status description |
| attributes | Attributes specific to the span |
| start_time | Start timestamp |
| end_time | End timestamp |
| events | Span events |
| links | Links to other span contexts |

Example adding a label to checkout spans:

~~~yaml
processors:
  transform/trace:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["app.component"], "checkout") where name == "checkout.place-order"
          - set(attributes["app.telemetry.source"], "collector")
~~~

Here:

- `name` is the current span's name.
- `attributes` is the current span's attribute map.
- `where` restricts the first statement to spans with a matching name.
- The second statement runs on every span passing through this context.

If the goal is tagging only one kind of span, use a `where` condition. Do not add the same label to every span if the backend does not need it.

### 3.1. Do Not Confuse Span Attributes with Resource Attributes

In the `span` context, these two paths have different scopes:

~~~text
attributes["app.operation"]         -> span attributes
resource.attributes["service.name"] -> Resource attributes
~~~

For example, adding an attribute to a span:

~~~yaml
trace_statements:
  - context: span
    statements:
      - set(attributes["app.layer"], "business")
~~~

When normalizing service metadata, be explicit that you are editing Resource. Editing Resource has a wider blast radius and affects all records sharing that Resource; do not use it in place of a span-specific attribute.

### 3.2. Accessing Span Events

A span event is an occurrence inside a span, such as an exception or a business milestone. The `spanevent` context runs on each event rather than on the parent span.

~~~yaml
trace_statements:
  - context: spanevent
    statements:
      - set(attributes["event.pipeline"], "collector")
~~~

In this context, `name`, `time`, and `attributes` belong to the current event. In the `span` context, `attributes` refers to the span's attributes. Choose `spanevent` when transforming specific events.

### 3.3. When Should You Use Span Context?

Use the `span` context when you need to:

- Normalize span names or span attributes.
- Enrich metadata for trace search.
- Remove sensitive attributes from spans.
- Adjust status or span fields supported by OTTL.
- Filter or conditionally apply operations based on span name, kind, or attributes.

Do not use the `span` context to modify metric values or log bodies. Those fields belong to other contexts.

## 4. Metric Context: Metric Metadata

The `metric` context represents the metric object itself, not individual datapoints. It is suitable when modifying shared metric metadata such as name, description, or unit.

Common paths in the `metric` context:

| Path | Meaning |
|---|---|
| name | Metric name |
| description | Metric description |
| unit | Unit |
| type | Metric type such as Gauge, Sum, Histogram |
| aggregation_temporality | Temporality for metric types that support it |
| is_monotonic | Whether a Sum metric is monotonic |

Example updating a metric description:

~~~yaml
metric_statements:
  - context: metric
    statements:
      - set(description, "HTTP request duration measured by the service") where name == "http.server.request.duration"
~~~

This statement runs once per metric inspected in the context and updates the metadata of the matching metric.

### 4.1. Metric Context Is Not Datapoint Context

A single metric can contain many datapoints. The `metric` context handles metric metadata; the `datapoint` context handles values and attributes of individual data points.

~~~text
Metric: http.server.request.duration
  Unit: s
  Type: Histogram
  ├── Datapoint A: route=/orders, value/count/buckets...
  ├── Datapoint B: route=/payments, value/count/buckets...
  └── Datapoint C: route=/inventory, value/count/buckets...
~~~

Changing `description` or `unit` applies to the metric. Adding a `route` attribute on a datapoint updates only the corresponding datapoint.

Do not use the `metric` context to label individual routes or instances when the goal is classifying individual datapoints.

## 5. Datapoint Context: Processing Individual Data Points

The `datapoint` context runs on each metric datapoint. This is the right place to read or update attributes attached to a data point or access measured values.

Common paths include:

| Path in `datapoint` context | Meaning |
|---|---|
| attributes | Datapoint attributes |
| start_time | Start timestamp of cumulative or delta data points |
| time | Timestamp of the datapoint |
| value | Numeric value of the datapoint for matching metric types |
| flags | Datapoint flags |
| exemplars | Exemplars if supported by the datapoint |

Specific value fields depend on the metric type. Histogram datapoints have count, sum, bounds, and bucket counts; exponential histograms have their own bucket structure. Do not assume every datapoint has a single scalar value.

Example adding an attribute to HTTP metric datapoints:

~~~yaml
metric_statements:
  - context: datapoint
    statements:
      - set(attributes["telemetry.pipeline"], "collector") where metric.name == "http.server.request.duration"
~~~

In this example:

- The context is `datapoint`, so `attributes` refers to the datapoint's attributes.
- `metric.name` accesses the name of the metric containing the current datapoint.
- The `where` condition restricts the change to datapoints belonging to the selected metric.

### 5.1. A Single Metric Can Have Many Datapoints

Suppose `http.server.request.duration` has one datapoint per route or attribute set. When the context is `datapoint`, the statement evaluates for every data point. If a metric has 100 datapoints, the same statement may execute 100 times.

This distinction matters when:

- Adding attributes to individual datapoints.
- Filtering datapoints based on attributes.
- Normalizing values per point.
- Removing unneeded dimensions from datapoints.

If the goal is simply renaming a metric or updating its description, use the `metric` context rather than repeating operations across every datapoint.

### 5.2. Do Not Put Unique Identifiers into Datapoint Attributes

Datapoint attributes typically become metric dimensions in backends. Each attribute combination can create a separate time series. Adding `trace_id`, `span_id`, `request_id`, `user.id`, or message IDs can cause time series counts to explode.

Use dimensions with bounded value sets such as `deployment.environment.name`, `http.request.method`, or normalized outcome categories. Use traces and logs to investigate individual requests.

## 6. Log Context: Processing One Log Record

The `log` context represents a single log record. A log record typically includes:

| Path in `log` context | Meaning |
|---|---|
| body | Main content of the log |
| severity_text | Textual severity |
| severity_number | Numeric severity |
| time | Time the event occurred |
| observed_time | Time the Collector or observer received the record |
| attributes | Attributes of the log record |
| trace_id | Linked Trace ID if present |
| span_id | Linked Span ID if present |
| event_name | Event name if present |
| flags | Log record flags |

Example normalizing an attribute for logs:

~~~yaml
log_statements:
  - context: log
    statements:
      - set(attributes["log.pipeline"], "application")
      - set(attributes["log.severity"], severity_text)
~~~

In this context, `severity_text` and `body` belong to the current log record. `attributes` is the log's attribute map, not the attributes of any span associated with that log.

### 6.1. Body and Attributes Are Two Distinct Parts

`body` typically holds the log message or payload. `attributes` holds key-value metadata for classification and querying.

Example:

~~~json
{
  "severity_text": "ERROR",
  "body": "Payment authorization failed",
  "attributes": {
    "logger.name": "com.example.PaymentService",
    "payment.provider": "acquirer-a"
  },
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

Deleting a field like `user.email` operates on `attributes`. If the email resides inside `body`, deleting attributes will not clean `body`. Determine the body format and apply an appropriate transformation, or avoid logging sensitive data in the application altogether.

### 6.2. Trace ID in a Log Does Not Turn the Log into a Span

A log record can carry `trace_id` and `span_id` so backends can correlate logs with traces. These fields are correlation metadata on the log record.

They do not mean OTTL is running inside a span context. When the context is `log`, `trace_id` and `span_id` belong to the current log record. When the context is `span`, they belong to the current span.

## 7. Comparison Table: Span, Datapoint, and Log Record

The three most commonly used contexts in this lesson differ as follows:

| Characteristic | span | datapoint | log |
|---|---|---|---|
| Signal | Traces | Metrics | Logs |
| One execution unit | One span | One data point | One log record |
| Primary identifying fields | `name`, `trace_id`, `span_id` | `metric.name`, `time`, `value` or histogram structure | `body`, `severity_text`, `time` |
| Attributes map | Span attributes | Datapoint attributes | Log record attributes |
| Timing fields | Start/end time | Datapoint time and start time | `time` and `observed_time` |
| Trace relationship | Directly part of a trace | May reference exemplars, not a span | Can correlate via `trace_id`/`span_id` |
| Transformation goal | Normalize and filter spans | Normalize dimensions and datapoints | Normalize body, severity, and log attributes |

For example, with the same key `attributes["environment"]`:

- In `span`, it is a span attribute.
- In `datapoint`, it is a metric dimension on the datapoint.
- In `log`, it is a log attribute.

Identical key names do not make these three fields shared data. They belong to separate records and pipelines.

## 8. Using Explicit Contexts in the Transform Processor

The Transform Processor allows organizing statements by signal and specifying a context for each group. The following example illustrates one processor handling traces, metrics, and logs:

~~~yaml
processors:
  transform/normalize:
    error_mode: ignore

    trace_statements:
      - context: span
        statements:
          - set(attributes["app.component"], "checkout") where name == "checkout.place-order"
          - delete_key(attributes, "user.email")

    metric_statements:
      - context: metric
        statements:
          - set(description, "HTTP request duration in seconds") where name == "http.server.request.duration"

      - context: datapoint
        statements:
          - set(attributes["telemetry.pipeline"], "collector") where metric.name == "http.server.request.duration"

    log_statements:
      - context: log
        statements:
          - set(attributes["log.pipeline"], "application")
          - delete_key(attributes, "user.email")
~~~

This example illustrates OTTL structure. All paths and functions must be supported by the deployed Collector version and corresponding contexts.

### 8.1. Wiring the Processor into the Right Pipelines

Declaring a processor is not enough. It must be added to `service.pipelines` for each signal to be transformed:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, transform/normalize, batch]
      exporters: [otlp/traces]

    metrics:
      receivers: [otlp]
      processors: [memory_limiter, transform/normalize, batch]
      exporters: [otlphttp/metrics]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, transform/normalize, batch]
      exporters: [otlphttp/logs]
~~~

Processors are invoked in the order declared in the pipeline. In the example, the memory limiter runs first, transform processes data, batch groups it, and the exporter sends it to the backend.

If `transform/normalize` is not referenced in a pipeline, its statements do not run on that signal.

### 8.2. Attach Processors Only to Signals Needing Processing

A single transform processor can declare statements for multiple signals. Even so, you do not have to attach the same processor to all three pipelines. If only logs need redaction, create a dedicated processor for logs and reference it only in the logs pipeline.

Separating processors by purpose makes configurations easier to read, reduces the risk of unintended changes, and simplifies testing.

## 9. Context Inference and Why Explicit Contexts Are Better

OTTL can infer context from path structure in sufficiently unambiguous cases. However, multiple signals share field names such as `attributes`, `name`, or `timestamp`. When an expression does not explicitly state the data level, readers struggle to see which object a statement modifies; inference behavior also depends on the context block and component version.

For instance, `attributes["team"]` can exist in spans, datapoints, and log records. Looking solely at that path cannot tell which target is meant unless context is specified.

Clear syntax:

~~~yaml
trace_statements:
  - context: span
    statements:
      - set(attributes["team"], "checkout")

metric_statements:
  - context: datapoint
    statements:
      - set(attributes["team"], "checkout")

log_statements:
  - context: log
    statements:
      - set(attributes["team"], "checkout")
~~~

The three statements above contain identical assignment calls but modify three different record types.

### 9.1. When Is Context Inference Helpful?

Context inference can shorten configurations when a path unambiguously identifies a single object type in the current block. However, in shared configurations or with common field names, explicit context makes intent much easier to review.

Do not rely on inference to disambiguate an expression with multiple interpretations. Specify the context explicitly and validate the configuration with the exact Collector version.

### 9.2. Reading a Statement Like a Complete Sentence

When reviewing OTTL, check in this order:

1. Is the signal block `trace_statements`, `metric_statements`, or `log_statements`?
2. Is the context `span`, `datapoint`, `metric`, `log`, or another context?
3. Which current object do unprefixed paths belong to?
4. Which parent object do prefixed paths like `resource` or `metric` access?
5. Which records does the `where` condition filter?
6. Which fields does the statement modify, and how many records are affected?

Reading statements this way helps catch edits to the wrong attribute level or wrong context.

## 10. Avoiding Confusion Between Resource, Scope, and Record Attributes

A frequent mistake is putting all metadata into the current record's `attributes`. In practice, Resource, Scope, and record attributes serve distinct purposes.

| Data level | Examples | Scope |
|---|---|---|
| Resource attributes | `service.name`, `host.name` | Telemetry group produced by one Resource |
| Scope attributes | Instrumentation library name/version | Telemetry group produced by one Scope |
| Span attributes | `checkout.channel`, `payment.method` | One span |
| Datapoint attributes | `http.route`, `region` | One datapoint |
| Log attributes | `logger.name`, `error.code` | One log record |

If `service.name` is already on Resource, there is no need to copy it onto every span or datapoint unless there is a clear compatibility reason. Copying shared metadata onto individual datapoints increases payload size and metric dimensionality.

Conversely, do not put `http.route` on Resource because routes vary per request. Choosing the right data level enables backends to filter consistently by service, operation, metric dimension, or log event.

## 11. Redacting and Filtering in the Right Context

When removing sensitive data, locate where the field actually resides.

Example deleting a span attribute:

~~~yaml
trace_statements:
  - context: span
    statements:
      - delete_key(attributes, "user.email")
~~~

Deleting a datapoint attribute:

~~~yaml
metric_statements:
  - context: datapoint
    statements:
      - delete_key(attributes, "customer.id")
~~~

Deleting a log attribute:

~~~yaml
log_statements:
  - context: log
    statements:
      - delete_key(attributes, "user.email")
~~~

The statements above only delete keys from the attribute map of their respective context. If sensitive data resides in Resource, Scope, span events, or log body, handle that exact level. Redacting one field does not automatically scan an entire telemetry record.

### 11.1. Redaction Must Happen Before Exporters

Place the transform processor before exporters so data is cleaned prior to leaving the Collector. If a pipeline fans out to multiple backends, redaction should run before shared exporters so no branch receives raw data.

Do not treat the Collector as the sole line of defense. Applications should avoid emitting secrets or personal data in the first place; the Collector applies additional handling per system data policies.

### 11.2. Be Careful with Log Body

A log body can be a string, map, or other `AnyValue` type. Do not apply a string replacement blindly across all bodies without checking the data type. If a body contains JSON, parse and handle the proper structure, or apply appropriate filtering policies. When sensitive fields cannot be reliably isolated, prevent that log from being exported per policy.

## 12. Common Mistakes When Selecting OTTL Contexts

| Symptom | Possible cause | Remediation |
|---|---|---|
| Spans lack the new attribute | Statement ran in another context or processor is missing from trace pipeline | Check `trace_statements`, context, and pipeline |
| Metric attribute placed at wrong level | Used `metric` context instead of `datapoint` | Use `datapoint` context for individual data points |
| All datapoints have altered metric metadata | Used wrong context when editing `name`, `description`, or `unit` | Use `metric` context |
| Log body unchanged after deleting attribute | Data resides in `body`, not `attributes` | Process `body` according to its actual data type |
| Resource altered unexpectedly | Edited `resource.attributes` instead of record attributes | Check path and Resource scope |
| OTTL reports invalid path | Field does not exist in this context or running version | Check OTTL context/path reference for your version |
| Statement does not run | Processor not wired into pipeline | Check `service.pipelines` |
| Config hard to review | Relied on context inference with generic paths like `attributes` | Declare contexts explicitly |
| Metric cardinality grows rapidly | Added unique IDs into datapoint attributes | Remove IDs and use traces/logs for investigation |
| Sensitive data still appears | Redaction covered only one context or location | Check span, datapoint, log, event, Resource, and body |

When a statement does not produce the expected output, inspect from the outside in: signal pipeline, context, path, `where` condition, data types, and finally processor ordering.

## 13. Testing OTTL by Context

Do not stop at confirming the Collector starts cleanly. A configuration can be valid while statements match zero records or edit the wrong data level.

A test suite should supply distinct inputs for each signal:

- A trace with multiple spans where only one span matches the condition.
- A metric with one metric definition and multiple datapoints having different attributes.
- Logs with varying severities and bodies/attributes.
- A Resource with `service.name` and Scope with instrumentation name.
- A log with trace correlation to confirm OTTL does not confuse `log` context with `span` context.

### 13.1. Testing the Span Context

Send a trace containing a span named `checkout.place-order`. Verify that span receives `app.component=checkout`, non-matching spans remain untouched, and `user.email` is removed from the span attribute map.

### 13.2. Testing the Datapoint Context

Send a metric with multiple datapoints. Verify each datapoint is evaluated independently, only datapoints of the selected metric gain the new attribute, and metric values are not altered unintentionally.

### 13.3. Testing the Log Context

Send logs with body, severity, and attributes. Verify OTTL adds metadata to log attributes, preserves body when no body statement is present, and deletes the targeted keys.

### 13.4. Testing Resource and Scope

Verify Resource attributes and Instrumentation Scope remain untouched when statements target record attributes. If statements edit Resource or Scope, check the impact across all records sharing that metadata.

## 14. Context Selection Checklist Before Writing OTTL

- [ ] Identify the signal being processed: traces, metrics, or logs.
- [ ] Identify the record to modify: span, span event, metric, datapoint, or log record.
- [ ] Use `span` for span attributes.
- [ ] Use `spanevent` for span event attributes.
- [ ] Use `metric` for metric name, description, unit, and metric metadata.
- [ ] Use `datapoint` for attributes and values of individual data points.
- [ ] Use `log` for body, severity, time, observed_time, and log record attributes.
- [ ] Distinguish Resource attributes from record attributes.
- [ ] Distinguish Instrumentation Scope from Resource.
- [ ] Use explicit context when paths could be ambiguous.
- [ ] Review `where` conditions to target only intended records.
- [ ] Check processor order and redaction placement prior to exporters.
- [ ] Avoid adding unique IDs to datapoint attributes.
- [ ] Test each context using representative telemetry.
- [ ] Verify schema and OTTL paths against your deployed Collector version.

## Conclusion

OTTL context specifies which object each Collector statement operates on. `span` processes individual spans, `datapoint` processes individual metric data points, and `log` processes individual log records; `metric` edits shared metric metadata and `spanevent` edits individual span events. Even though these objects share an `attributes` field, they belong to different data levels. Declaring explicit contexts, distinguishing Resource and Instrumentation Scope, and testing per signal ensure OTTL configurations transform the right records, preserve telemetry semantics, and avoid unexpected cardinality growth.
