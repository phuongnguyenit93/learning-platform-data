# Filtering Spans, Events, and the Risk of Broken Trace Relationships

## Objectives and Context

A distributed system can generate a very large volume of traces. That data often includes repetitive health-check requests, low-value internal spans, overly verbose diagnostic events, or sensitive attributes that should not be stored. The OpenTelemetry Collector provides processors to filter and transform telemetry before writing to the backend. Jaeger v2 runs on the Collector framework and includes the Filter Processor in its standard distribution, enabling filtering rules right in the ingest pipeline.

Trace filtering requires care because a trace is a relational structure. Each span carries `trace_id`, `span_id`, `parent_span_id`, resource, attributes, and optionally span events. Dropping a parent span while keeping child spans can break parent-child relationships in the remaining data. Jaeger v2 explicitly warns that the Filter Processor can produce broken traces. Conversely, dropping a span event usually only removes detail inside the span; even if all events are dropped, the span itself is retained.

This lesson explains how to filter spans and span events using OpenTelemetry Transformation Language (OTTL), how to distinguish filtering from redaction and sampling, how to place the processor in a Jaeger v2 pipeline, and how to validate changes so traces are not corrupted when reducing volume.

## Traces Consist of Relational Data Layers

A trace is not just a flat list of independent spans. The data has a hierarchical structure:

```text
Resource
  └── Instrumentation Scope
        └── Span
              ├── Attributes
              ├── Events
              └── Links
```

| Component | Role | Consequence If Filtered |
|---|---|---|
| Resource | Describes source such as `service.name`, version, pod, or namespace | Resource-level filtering can drop all spans belonging to that resource. |
| Instrumentation scope | Describes the library or instrumentation emitting spans | Scope-level filtering can drop spans belonging to that scope. |
| Span | Represents an operation; carries trace ID, span ID, and parent relationship | Dropping a span can leave child spans referencing a missing parent. |
| Span attributes | Attributes describing requests, databases, messaging, or business logic | Can be deleted/transformed individually while keeping the span. |
| Span event | Timestamped event inside a span's lifetime, e.g., an exception | Dropping events removes details; the span itself can still be kept. |
| Span link | Link to another span, often for async or fan-in relationships | If the linked span is dropped, remaining links may point to data absent from stored traces. |

Key identifying fields:

- `trace_id` identifies the trace.
- `span_id` identifies the span.
- `parent_span_id` identifies the parent span in the tree model.
- `links` represent supplementary relationships that are not necessarily parent-child.
- `service.name` identifies the service emitting the span and is used by Jaeger to group data by service.

The Filter Processor only drops telemetry matching conditions. It does not automatically locate child spans to cascade-delete, choose a new parent, or rewrite `parent_span_id` to repair the tree structure. Therefore, any span-filtering rule must be evaluated against the entire trace relationship, not solely against the name or attributes of the target span.

## How Span Filtering Differs from Span-Event Filtering

The Filter Processor supports conditions across multiple OTTL contexts. For traces, these contexts include resource, scope, span, and span event. Data is evaluated hierarchically from higher levels down to lower levels.

| Condition Level | Data Dropped on Match | What Remains? |
|---|---|---|
| Resource | All data belonging to that resource | Neither the resource nor any child spans/events proceed. |
| Scope | Data belonging to that instrumentation scope | Other scopes under the same resource may still proceed. |
| Span | Matching spans | Other spans in the trace may still proceed; parent-child links may break. |
| Span event | Only matching events | The parent span remains; non-matching events are kept. |

If a span is dropped at the span level, the processor stops evaluating span-event conditions for that span. If all span events of a span are dropped, the span itself is still preserved. This distinction matters when you want to strip diagnostic events or exception details while keeping span duration, status, and span relationships.

Conditions in a filter list are combined with OR: matching any single condition drops the corresponding telemetry. To combine multiple criteria for a single decision, use `and`, `or`, and parentheses within a single OTTL expression.

## OTTL and the Filter Processor in Jaeger v2

OpenTelemetry Transformation Language (OTTL) is an expression language for reading and transforming telemetry. The Filter Processor uses OTTL to decide when to drop resources, spans, or span events. Commonly used fields for trace filtering include:

- `resource.attributes["service.name"]`: name of the service emitting the data.
- `span.name`: operation name.
- `span.kind`: span kind such as server, client, internal, producer, or consumer.
- `span.status.code`: span status.
- `span.attributes["http.route"]`: HTTP request route template if provided by instrumentation.
- `span.attributes["http.response.status_code"]`: HTTP response code if present.
- `spanevent.name`: span event name.
- `spanevent.attributes[...]`: event attributes.

Semantic convention names and data types can vary by instrumentation version. Before writing rules, inspect actual attributes in sample traces and verify value types. Never assume all libraries emit identical keys.

Jaeger v2.23 lists the Filter Processor among its packaged OpenTelemetry components. However, Filter Processor configuration syntax depends on the Collector/Contrib version bundled in the Jaeger binary. Newer releases support `trace_conditions` with context inference; legacy configurations using `traces.span` and `traces.spanevent` remain supported for compatibility in applicable versions. Check the documentation for your exact Jaeger release and validate the configuration before rollout.

## Example: Dropping Health-Check Spans and an Unneeded Event

The example below uses Filter Processor syntax with context inference (`trace_conditions`). The span conditions drop health-check spans; the span-event condition drops a diagnostic event named `debug.marker`.

```yaml
processors:
  filter/drop_noise:
    error_mode: ignore
    trace_conditions:
      - span.attributes["http.route"] == "/health"
      - span.name == "GET /health"
      - spanevent.name == "debug.marker"
```

Because conditions are ORed:

- Spans with `http.route` equal to `/health` are dropped.
- Spans named `GET /health` are dropped.
- Span events named `debug.marker` are dropped, while the containing span is retained.

The first two conditions evaluate in the span context; the final condition evaluates in the span-event context. If a span matches a span condition, the processor drops the span first and skips checking its events.

If the Collector framework in your image does not yet support context inference syntax, the equivalent legacy configuration takes this form:

```yaml
processors:
  filter/drop_noise:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
        - 'name == "GET /health"'
      spanevent:
        - 'name == "debug.marker"'
```

These two forms are alternative configuration styles for the same goal; do not declare both simultaneously. The legacy syntax places expressions inside the span or spanevent context, so fields omit the `span.`/`spanevent.` prefix. Verify the schema and component version before choosing a format.

## Wiring the Processor into a Jaeger v2 Pipeline

Declaring a processor is not enough to run it. It must be referenced in `service.pipelines.traces.processors`. The example below ingests OTLP, limits memory, filters spans/events, and writes to storage:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 80
    spike_limit_percentage: 25
  filter/drop_noise:
    error_mode: ignore
    trace_conditions:
      - span.attributes["http.route"] == "/health"
      - spanevent.name == "debug.marker"
  batch:
    timeout: 5s

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory

extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: local_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_noise, batch]
      exporters: [jaeger_storage_exporter]
```

In this pipeline, data passes through processors in declared order:

1. `memory_limiter` protects the process when memory grows.
2. `filter/drop_noise` drops matching spans/events.
3. `batch` groups remaining data before export.
4. `jaeger_storage_exporter` writes data to the `local_memory` backend.

This configuration is illustrative for test environments. `local_memory` is not persistent when the process stops. In production, replace storage with an appropriate backend and verify exporter durability settings. If the filter processor is absent from a custom binary, Jaeger will report an unknown component; use a distribution containing the component or build a custom distribution with Collector Builder.

## How Can Span Filtering Break Traces?

### Dropping a parent span while keeping child spans

Suppose the original trace is:

```text
checkout-service  SERVER  POST /checkout   span=A
  |
  +-- inventory-service  CLIENT  reserve    span=B parent=A
        |
        +-- inventory-service SERVER reserve span=C parent=B
```

If the filter drops span A while keeping B and C, the remaining trace may look like:

```text
inventory-service CLIENT reserve    span=B parent=A (A is gone)
  |
  +-- inventory-service SERVER reserve span=C parent=B
```

Span B still references `parent_span_id=A`, but span A has been dropped from stored data. Jaeger lacks enough spans to reconstruct the root and may display a trace missing its top or with a detached branch. The Filter Processor does not automatically re-parent span B to a new root.

### Dropping a child span while keeping the parent span

If span B is dropped, spans A and C may remain. Span C then references a missing parent B. Viewers may see span C as an orphaned fragment lacking its expected connection to span A.

### Dropping spans of one service in a cross-service call

A filter rule based on `service.name` can drop every span from a service. If other services keep their caller/callee spans, the link between them becomes one-sided. The service dependency graph may also lack sufficient data to infer that dependency.

### Dropping a resource or scope

Resource-level conditions have broader impact than span conditions. If a resource matching `service.name=checkout-service` is dropped, every span emitted by that resource is dropped. A rule intended to drop only one operation type can accidentally erase all traces for a service if placed at the resource level.

## Filtering Span Events: Keep Structure, Reduce Detail

A span event is an occurrence within a span's lifetime. A common example is an exception event with attributes `exception.type`, `exception.message`, and `exception.stacktrace`. An event has its own timestamp, but is not an independent span and has no `span_id`/`parent_span_id` like a span.

If the goal is to drop high-frequency debug events while preserving spans and inter-service relationships, filtering in the `spanevent` context generally impacts trace structure far less than span filtering. Example:

```yaml
processors:
  filter/drop_debug_events:
    error_mode: ignore
    trace_conditions:
      - spanevent.name == "cache.lookup.detail"
      - spanevent.attributes["debug.level"] == "verbose"
```

After filtering, the span retains its start/end time, status, attributes, and parent-child links; matching events are removed. If all events on a span are dropped, the span remains intact. Still, verify whether those events hold evidence needed for investigations. Dropping exception events can strip stack traces and error details, even though the span still carries status `Error`.

Do not confuse span events with log records. Depending on instrumentation, an exception may be recorded as a span event, a log record, or both. Filtering span events does not automatically delete related logs in the logs pipeline, and vice versa.

## Using the Attributes Processor When Redaction Is Needed

Not all data that should not be stored requires dropping the entire span. If the goal is to mask sensitive information while keeping the timeline and trace relationships intact, consider an attribute-transforming processor. Jaeger v2 includes the Attributes Processor; it can delete, hash, update, or insert attributes depending on component configuration.

Example deleting certain attributes from spans:

```yaml
processors:
  attributes/redact:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: user.email
        action: delete
      - key: payment.card.number
        action: delete
```

Then add `attributes/redact` to the pipeline before the exporter. If classification cues must be retained, replace values with a normalized string or an approved hash per policy. Verify that keys match what instrumentation actually emits; nested attributes, resource attributes, and event attributes may require different configurations or components.

Redaction keeps the span while altering its contents. Filtering drops spans/events altogether. Choose the right operation for your goal:

| Goal | Approach to Consider |
|---|---|
| Remove tokens or PII from spans while keeping the trace | Appropriate Attributes Processor or Transform Processor |
| Remove unneeded debug events | Filter by span event |
| Remove low-value health-check requests altogether | Controlled span filtering, after verifying trace structure |
| Reduce stored trace count while keeping selected traces whole | Head sampling or tail sampling |
| Shrink payloads caused by overly long attributes | Redact, truncate, or cap span attributes at SDK/processor |

Do not rely on hiding fields only in the Jaeger UI to protect sensitive data. Once data is ingested and persisted in the backend, it remains accessible in storage, APIs, or backups.

## Span Filtering Differs from Sampling

Both filtering and sampling can reduce data volume, yet they make decisions at different levels.

| Mechanism | Decision Unit | Behavior | Impact on Trace Relationships |
|---|---|---|---|
| Span filter | Individual span | Drops spans matching conditions | Can leave orphaned child spans or broken links. |
| Span-event filter | Individual event inside a span | Drops events matching conditions | Preserves spans and span links; removes event details. |
| Head sampling | Trace at start time, usually in SDK | Decides early whether to record/export the trace | With consistent trace sampling, keeps or drops the whole trace at source. |
| Tail sampling | Whole trace after Collector receives spans | Decides based on trace status, latency, or attributes | Can keep/drop whole traces, but requires complete spans and Trace-ID routing. |

If your goal is keeping full error traces while dropping unimportant successful traces, tail sampling is usually better suited than per-span filtering. Tail sampling must receive all relevant spans, and spans of the same trace must route to the same sampler instance. If spans were already filtered out before tail sampling evaluates them, policies may fail to see critical error spans or dependencies.

If your goal is removing an operation that never needs analysis, span filtering can make sense. Even then, evaluate whether that operation serves as a parent, child, or crucial link in another service's trace.

## Processor Order and the Impact of Each Step

Processors execute in the order declared in the pipeline. Order determines which data filters see and which trace sampling evaluates.

Guidelines:

- Place `memory_limiter` early to protect the Collector under load spikes.
- Place redaction processors before telemetry reaches any exporter or system barred from seeing sensitive data.
- Place tail sampling after steps needed to gather spans and before batch/export if policies need to inspect the full trace.
- If tail sampling evaluates errors on child spans, do not filter out those child spans before the sampler.
- Configure span/event filters for targeted goals; avoid broad resource-level rules when targeting a single operation.
- `batch` usually sits near the end of the pipeline to group processed data.

Example order with redaction and tail sampling:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - memory_limiter
        - attributes/redact
        - tail_sampling
        - filter/drop_known_noise
        - batch
      exporters: [jaeger_storage_exporter]
```

This is only a reference order. If tail sampling conditions rely on spans that `filter/drop_known_noise` would drop, keep the filter after sampling or adjust the policy. If a filter rule is used to drop sensitive data, redaction must run before any component that can write or forward that data. Actual ordering must satisfy privacy, sampling, and trace completeness requirements simultaneously.

## OTTL Conditions: Writing Accurate Expressions

### Combining multiple attributes

If you only want to drop health checks for one specific service, do not use a bare `span.name == "GET /health"` condition when multiple services share that operation name. Combine resource and span attributes:

```yaml
trace_conditions:
  - resource.attributes["service.name"] == "checkout-service" and span.attributes["http.route"] == "/health"
```

With context inference, an expression referencing both `resource` and `span` evaluates in the appropriate lower context while still accessing that span's resource. If using legacy syntax, place the expression under `traces.span` and omit the `span.` prefix per schema.

### Keeping only a group of services

Because the Filter Processor drops telemetry when a condition evaluates to true, you can drop spans outside the target service group:

```yaml
trace_conditions:
  - resource.attributes["service.name"] != "checkout-service" and resource.attributes["service.name"] != "payment-service"
```

This rule is broad: it drops data from every other service. In systems with many dependencies, dropped spans can remove evidence along request paths. Use this only when the pipeline strictly serves that set of services and limited dependency visibility is acceptable.

### Filtering by status or duration

Example condition filtering non-error spans shorter than one second:

```yaml
trace_conditions:
  - (span.end_time - span.start_time) < Duration("1s") and span.status.code != STATUS_CODE_ERROR
```

This condition drops successful spans with durations under one second. It can discard fast child spans inside a slow trace or parent errors, so do not use it to "keep only slow spans" if full-trace analysis is needed. When keeping high-latency traces, use tail sampling based on trace duration rather than dropping individual short spans.

### Avoiding ambiguous conditions

- Check key existence before comparing if data may be missing.
- Verify attribute types: string, integer, boolean, or enum.
- Use stable route templates instead of URLs containing dynamic IDs.
- Use `and` when multiple conditions must match together; separate list items are ORed.
- Test conditions against spans with missing attributes, unset status, and incomplete resources.
- Document the rationale and owner for each rule so stale rules do not keep deleting needed data.

## `error_mode` and the Risk of Dropping Whole Payloads on Expression Errors

The Filter Processor provides `error_mode` to specify how runtime OTTL expression errors are handled. Common modes:

| Mode | Behavior on Expression Error |
|---|---|
| `ignore` | Logs the error and continues evaluating subsequent conditions; usually the right choice so one expression error does not drop the entire payload. |
| `silent` | Ignores errors without logging; harder to troubleshoot. |
| `propagate` | Propagates the error up the pipeline; the affected payload may be dropped from the Collector. |

Explicitly declare `error_mode: ignore` in new filter rules unless there is a clear reason for configuration errors to become pipeline failures. Note, however, that `ignore` does not mean a broken expression safely evaluates to false in all scenarios; errors are logged and subsequent conditions are checked. Monitor logs to catch rules not behaving as intended.

If you select `propagate`, an OTTL error from a missing attribute, type mismatch, or unsupported function can drop the entire payload. A single syntax or logic mistake in a filter can then cause widespread trace loss. Test rules on representative data before enabling them in production.

## Testing Rules Before Applying

Do not deploy filter rules directly to production without observing their effect. Testing workflow:

1. Collect a sample trace dataset covering successful requests, error requests, multi-service traces, async traces, traces with span links, and traces with exception events.
2. Record span/event counts and parent-child relationships prior to filtering.
3. Run rules in a test environment or standalone Collector with the exact same component version.
4. Compare dropped spans, dropped events, and resulting trace structures after processing.
5. Verify critical traces still retain root spans, error spans, dependency spans, and relationships needed for investigation.
6. Test cases with missing attributes, null values, unexpected types, and expression errors.
7. Run representative load to measure processor CPU, memory, and throughput.
8. Roll out incrementally while monitoring refused/dropped telemetry and trace searchability in Jaeger.

A test suite should include these cases:

| Case | Expectation |
|---|---|
| Health-check span without children | Span dropped per rule; health-check trace disappears if no other spans exist. |
| Health-check span with child spans to keep | Explicitly decide whether orphaned children are acceptable; typically requires trace-level rules or keeping parent. |
| Span with exception event | Critical event remains intact when rules target only debug events. |
| Span with multiple events, all matching event condition | Span still exists but contains no events. |
| Trace with parent in service A and child in service B | Rule must not inadvertently drop A or B if full dependency view is required. |
| Span missing an attribute referenced in rule | Rule must not drop the entire payload due to an unintended error. |
| Span with Error status and short duration | Retained if policy prioritizes error traces. |

## Diagnosing Missing Traces or Broken Relationships

| Symptom in Jaeger | Possible Cause | How to Check |
|---|---|---|
| Trace has no root span | Root filtered out or trace context/instrumentation failed to create root | Check span filters, resource conditions, `parent_span_id`, and input data. |
| Child spans appear without parent | Parent span filtered out or never sent | Check span rules, SDK sampling, and Collectors upstream of Jaeger. |
| A service disappears from dependency graph | Service spans filtered, sampled out, or missing instrumentation | Compare pipeline rules, receiver/exporter metrics, and pre-filter traces. |
| Span exists without exception details | Span events filtered out or instrumentation did not record events | Check `spanevent` conditions, logs, and span status. |
| Trace has fewer spans after config change | Filter conditions too broad or processor order changed | Count spans before/after, inspect OTTL debug logs, and check OR conditions. |
| Entire batch lost after condition error | `error_mode: propagate` or processor error | Read Collector logs, switch to `ignore` after evaluation, and fix expression. |
| Sensitive spans still appear in storage | Rule targeted wrong key or only masked in UI | Inspect raw spans/attributes and place redaction before exporter. |
| Error traces vanish while success traces stay | Filter drops error spans or tail-sampling policy fails to retain trace | Check status/error attributes, filter/tail-sampling order, and SDK sampling. |

### Pipeline-by-pipeline investigation procedure

1. Confirm whether applications send spans to Jaeger's receiver or an intermediate Collector.
2. Check receiver accepted spans and exporter sent spans.
3. Review `service.pipelines.traces.processors` to verify exact active processor order.
4. Inspect every `filter` instance, OTTL condition, and `error_mode`.
5. Enable bounded debug logging in a test environment to see whether conditions match; OTTL debug logs can be very verbose.
6. Compare sample traces before and after filtering using trace ID, span ID, and parent span ID.
7. Check tail sampling, storage exporter, backend, and query if the receiver accepted spans yet UI still lacks data.

Do not conclude filtering caused data loss merely from UI trace counts. Traces could be dropped by SDK head sampling, Collector tail sampling, expired retention, or storage errors. Identify which layer dropped the data.

## Principles for Safe Rule Design

- Prioritize dropping clearly identified low-value spans/events; never filter simply because a span name looks unfamiliar or rare.
- Before dropping a span, verify whether it is a root, parent, critical child, or dependency bridge.
- When the goal is privacy, prefer redacting attributes over dropping the whole span if trace relationships are still needed.
- When the goal is dropping verbose events, filter span events to keep spans and timelines intact.
- When the goal is reducing trace volume, consider head/tail sampling instead of per-span filtering.
- Write specific conditions using appropriate service/route/status checks and test missing attributes.
- Set `error_mode` explicitly and monitor OTTL errors.
- Check processor order, especially when tail sampling needs to see spans targeted by filters.
- Document the rationale, scope, owner, and review date for every rule.
- Periodically review rules as services, instrumentation, or semantic conventions change.

## Pre-Deployment Filter Checklist

- [ ] Defined the objective: noise reduction, data protection, cost reduction, or dropping a specific operation.
- [ ] Confirmed whether rules apply at resource, scope, span, or span-event level.
- [ ] Assessed impact on parent-child relationships and span links.
- [ ] Considered redaction or sampling instead of span-level filtering.
- [ ] Verified the Jaeger/Collector version supports the OTTL syntax in use.
- [ ] Checked OR conditions and `and`/`or` expressions.
- [ ] Set `error_mode` explicitly.
- [ ] Tested on successful, error, async, and multi-service traces.
- [ ] Verified root spans, error spans, and critical dependencies remain intact.
- [ ] Checked dropped span/event metrics and OTTL error logs.
- [ ] Rolled out with controls and a rule rollback plan.

## Remember

Jaeger v2's Filter Processor can drop spans and span events using OTTL. Span-level conditions can remove parents or children without repairing remaining links; span-event conditions drop only events and keep the span, even if all events are dropped. Consequently, span filtering risks producing incomplete traces and must be evaluated across the full trace structure.

Distinguish filtering from redaction and sampling. Use the Attributes Processor to remove sensitive details while preserving spans; use span-event filtering when you only want to strip event verbosity; use tail sampling when selecting whole traces by error or latency. Order processors carefully, declare `error_mode` explicitly, and test traces before and after filtering to ensure remaining data still answers operational questions.

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): OpenTelemetry components packaged in Jaeger v2, including Filter Processor and warnings on broken traces.
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): pipeline, processor, exporter, and extension structure.
- [OpenTelemetry Collector – Filter Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/filterprocessor): OTTL conditions, span/spanevent contexts, error modes, and telemetry drop behavior.
- [OpenTelemetry – Transforming telemetry](https://opentelemetry.io/docs/collector/transforming-telemetry/): examples for filtering and transforming telemetry prior to export.
- [OpenTelemetry Collector – Components](https://opentelemetry.io/docs/collector/components/): roles and composition of receivers, processors, exporters, connectors, and extensions.
