# filter Processor and Data Dropping Rules

## Learning Objectives

After this lesson, learners will be able to:

- Explain how the filter processor evaluates OTTL conditions in OpenTelemetry Collector.
- Distinguish dropping a span, span event, metric, metric datapoint, and log record.
- Write filter conditions based on name, attributes, status, and log severity.
- Understand how multiple conditions combine using OR and AND.
- Choose an appropriate error_mode when a filter expression encounters an error.
- Place filters in the right position across traces, metrics, and logs pipelines.
- Distinguish filter from the attributes processor, transform processor, and tail sampling.
- Assess risks of data loss, cardinality, incomplete traces, and distorted metrics.
- Test filter conditions using representative telemetry prior to deployment.

## 1. What Is the filter Processor Used For?

OpenTelemetry Collector receives telemetry from Java/Spring Boot applications and passes it through processors before exporting. Among them, the filter processor uses conditions to drop telemetry that should not be forwarded to downstream processors or backends.

Common scenarios:

- Dropping high-frequency successful health-check spans.
- Dropping metrics that do not need to be stored in the backend.
- Dropping datapoints belonging to a test environment.
- Dropping low-severity logs when the system only needs to keep warnings and errors.
- Dropping span events or log records per operational policy.

Filter is a data-dropping decision. When a condition matches, the corresponding telemetry item is removed from the pipeline. The processor does not modify that item into a trimmed version, nor does it route it to another branch.

~~~text
OTLP receiver
     |
     v
memory_limiter
     |
     v
resource / transform
     |
     v
filter processor
     |
     +---- condition matches ----> drop telemetry
     |
     +---- no match -------------> next processor
                                      |
                                      v
                                    batch
                                      |
                                      v
                                   exporter
~~~

Filtering helps reduce data volume, storage cost, and processing load. However, overly broad conditions can drop evidence needed for incident investigation. Therefore, identify the exact items being dropped and verify the impact before applying.

## 2. Filter Uses OpenTelemetry Transformation Language

The filter processor uses OpenTelemetry Transformation Language (OTTL) to express conditions. OTTL provides access to telemetry fields within their corresponding context and evaluates boolean expressions.

Example dropping spans with route `/health`:

~~~yaml
processors:
  filter/drop_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
~~~

In this configuration:

- `filter/drop_health` is the processor's component ID.
- `error_mode` defines how evaluation errors are handled.
- `traces.span` applies conditions to each span.
- The OTTL expression accesses the span attribute `http.route`.
- When the condition evaluates to true, that span is dropped from the pipeline.

Component names and OTTL contexts must be supported by your running Collector distribution. The filter processor typically comes from Collector Contrib; a minimal Collector build may not include it. Check packaged components and versions before deploying the configuration.

## 3. Filtering Contexts by Signal

Filter provides different contexts for traces, metrics, and logs. Choose the right context so conditions apply at the right data level.

| Signal | Common context | Item that can be dropped |
|---|---|---|
| Traces | traces.span | A span |
| Traces | traces.spanevent | A span event |
| Metrics | metrics.metric | A metric along with its datapoints |
| Metrics | metrics.datapoint | A datapoint |
| Logs | logs.log_record | A log record |

Some processor versions support additional contexts at the resource or instrumentation scope level. Exact syntax and scope depend on the version. This lesson focuses on common contexts at the span, event, metric, datapoint, and log record levels.

Do not confuse metric with datapoint: a metric rule can drop an entire metric, whereas a datapoint condition drops only matching datapoints. Similarly, dropping a span event does not drop the span containing that event.

## 4. Dropping Spans by Attributes

A span can carry operation name, kind, status, attributes, and timing fields. Filters can use those fields to drop unnecessary spans.

Example dropping health-check spans:

~~~yaml
processors:
  filter/drop_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
~~~

Example dropping only successful health checks:

~~~yaml
processors:
  filter/drop_successful_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health" and attributes["http.response.status_code"] != nil and attributes["http.response.status_code"] < 400'
~~~

The second condition matches only when both the route is `/health` and the status code is under 400. Failed health checks are still retained to aid investigation.

HTTP attribute names depend on semantic conventions and instrumentation versions. If an application uses a different route attribute or does not record a status code, the condition may not match. Inspect actual spans in a test environment before writing rules.

### 4.1. Using Span Name and Span Kind

You can filter by span name or kind when their semantics are stable:

~~~yaml
processors:
  filter/drop_internal_poll:
    error_mode: ignore
    traces:
      span:
        - 'name == "internal.scheduler.poll"'
        - 'kind == SPAN_KIND_INTERNAL and name == "cache.refresh"'
~~~

In the example, the first condition drops spans named exactly `internal.scheduler.poll`. The second drops spans with kind `INTERNAL` and name `cache.refresh`.

Span names should be stable and free of dynamic IDs. If names are generated per request, exact-match rules become hard to maintain and may miss data.

### 4.2. Dropping Spans by Status

Span status can be used to retain errors and drop a group of unnecessary operations. However, you should not drop all successful spans merely to reduce data volume: traces may need successful spans to explain dependencies, latency, and execution order.

If your goal is keeping traces that have errors, consider trace-level tail sampling rather than per-span filtering. Tail sampling can decide whether to keep or drop an entire trace based on the status of received spans. Per-span filtering can leave retained traces missing part of their relationship tree.

## 5. Dropping Span Events

A span event is an event attached to a span's lifecycle, such as an exception event or a cache miss event. The `traces.spanevent` filter context can drop events while keeping the enclosing span.

Example dropping overly verbose diagnostic events:

~~~yaml
processors:
  filter/drop_verbose_event:
    error_mode: ignore
    traces:
      spanevent:
        - 'name == "cache.lookup.detail"'
~~~

This condition drops events named `cache.lookup.detail`, not the span itself. If an event provides key evidence such as an exception or retry, do not delete it just because it increases trace size.

Before dropping an event, check:

- Does the event carry error information or retry reasons?
- Does the backend use that event for investigation or alerting?
- Is the event duplicated in another log or span?
- Can data volume be reduced directly at instrumentation instead of deleting at the Collector?

## 6. Dropping Metrics or Metric Datapoints

Filter supports filtering at two levels:

- `metrics.metric`: drops an entire metric whose name or metric attributes match the condition.
- `metrics.datapoint`: drops matching datapoints within a metric.

Example dropping an unneeded metric:

~~~yaml
processors:
  filter/drop_unused_metric:
    error_mode: ignore
    metrics:
      metric:
        - 'name == "app.debug.internal.counter"'
~~~

Example dropping datapoints from a test region:

~~~yaml
processors:
  filter/drop_test_region:
    error_mode: ignore
    metrics:
      datapoint:
        - 'attributes["region"] == "test-lab"'
~~~

Metric conditions evaluate at the metric level; datapoint conditions evaluate per datapoint. Pick the right level to avoid dropping more data than intended.

### 6.1. Impact on Aggregation

Dropping datapoints can alter observed results. For example, if a Histogram has datapoints across several routes and a filter drops one route, the remaining count, sum, or bucket counts no longer represent all original requests.

Do not treat datapoint filtering as a way to hide a dimension from a dashboard. If you want to remove an attribute while keeping the measurements, use an attribute-modifying processor. If you want to drop a specific metric series, define the condition precisely and evaluate its impact on aggregation.

### 6.2. Metric Names and Attributes Must Be Stable

Metric names and attributes can change across instrumentation versions or semantic conventions. Do not build rules around an unstabilized internal metric name if a standard convention-based option exists.

Before filtering, check:

- Metric type and unit.
- Resource attributes and datapoint attributes.
- Temporality and aggregation.
- Number of series affected.
- Which dashboards, alerts, or SLOs rely on that metric.

## 7. Dropping Log Records by Severity

The `logs.log_record` filter context can drop log records by severity, body, or attributes.

Example keeping only WARN and above by dropping logs below WARN:

~~~yaml
processors:
  filter/drop_below_warn:
    error_mode: ignore
    logs:
      log_record:
        - 'severity_number < SEVERITY_NUMBER_WARN'
~~~

OpenTelemetry severity number is a numeric scale with severity ranges. WARN spans 13–16, ERROR spans 17–20, and FATAL spans 21–24. The condition above drops levels below WARN and keeps WARN, ERROR, and FATAL.

Not every log record has `severity_number`. When the field is missing or improperly mapped from a logging framework, the condition may not behave as expected. Inspect actual log records and verify how your logging bridge translates severity.

Example filtering logs by logger attribute:

~~~yaml
processors:
  filter/drop_noisy_logger:
    error_mode: ignore
    logs:
      log_record:
        - 'attributes["logger.name"] == "com.example.health.Poller"'
~~~

Only use logger name or body as conditions when values are stable and controlled. Do not write conditions against dynamic message strings when severity, logger, or structured attributes can be used.

## 8. Combining Conditions with OR and AND

Within a single context list, each expression is an independent condition. Filter drops telemetry if any of those conditions match. In other words, multiple expressions in the list are combined with OR.

Example:

~~~yaml
processors:
  filter/drop_noise:
    error_mode: ignore
    traces:
      span:
        - 'name == "internal.scheduler.poll"'
        - 'attributes["http.route"] == "/health"'
~~~

A span is dropped if its name is `internal.scheduler.poll` or its route is `/health`.

If multiple conditions must all hold true, put them in one expression using the `and` operator:

~~~yaml
processors:
  filter/drop_only_success_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health" and attributes["http.response.status_code"] != nil and attributes["http.response.status_code"] < 400'
~~~

Here, both sides must be true before the span is dropped.

You can use `or`, `and`, and parentheses to express logic clearly:

~~~yaml
processors:
  filter/drop_low_value:
    error_mode: ignore
    traces:
      span:
        - '(attributes["http.route"] == "/health" or attributes["http.route"] == "/ready") and attributes["http.response.status_code"] != nil and attributes["http.response.status_code"] < 400'
~~~

Read the condition like a business rule before putting it into YAML. When expressions get long, split them into smaller conditions or add comments in the configuration so operators can review them easily.

## 9. Handling Missing Attributes and Heterogeneous Data

Not every span, datapoint, or log record has the same attributes. A route may be absent on an internal span; status code may not exist if a request has not received a response; logger name may be absent on logs emitted from another source.

Filter conditions must account for potentially missing fields. Check existence before comparing:

~~~yaml
processors:
  filter/drop_health_success:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] != nil and attributes["http.route"] == "/health" and attributes["http.response.status_code"] != nil and attributes["http.response.status_code"] < 400'
~~~

Data types matter too. If a status code is recorded as a string rather than an integer, numeric comparison may error or fail to match. Verify data types against instrumentation and semantic conventions.

Do not supply arbitrary defaults that turn a missing field into a droppable value. For example, treating a missing status code as 200 can accidentally drop spans for incomplete requests or failures occurring before a response.

## 10. error_mode When Filter Expressions Fail

Filter uses OTTL to evaluate conditions. An expression can fail due to syntax errors, mismatched data types, or unsupported fields/contexts. `error_mode` determines how the processor handles evaluation errors.

Common modes:

| Mode | General behavior |
|---|---|
| ignore | Ignores evaluation errors and continues processing per processor rules |
| silent | Ignores errors without logging evaluation errors |
| propagate | Returns the error to the caller; the batch/item may be dropped per pipeline semantics |

Detailed behavior and default values must be checked for your exact filter processor version. Declare `error_mode` explicitly so readers do not have to infer defaults.

### 10.1. Choosing error_mode Deliberately

`ignore` can fit when an optional field may be absent and you prefer keeping telemetry if the condition cannot be evaluated. However, if the condition is meant to drop sensitive data, ignoring errors can allow data to continue toward the exporter.

`silent` reduces repetitive logs when errors are understood, though it makes broken expressions harder to spot. Use it only when other monitoring is in place.

`propagate` can cause a batch or request to fail when a condition fails to evaluate. It is useful when expression errors must be caught early, though you must understand its impact on receivers, retries, and data loss.

Filter should not be the sole protection layer for confidential data. If the requirement is removing sensitive fields, use redaction/attributes or transform processors with a fail-safe policy, and verify payloads before export.

## 11. Filter Order in a Pipeline

Filter is typically placed after processors that create or normalize attributes the filter conditions read, and before batch/exporters.

Example:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert

  filter/drop_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'

  batch:
    timeout: 5s
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/environment, filter/drop_health, batch]
      exporters: [otlp/backend]
~~~

In this example, filter runs only after the memory limiter controls memory pressure and the resource processor adds environment. If filter conditions reference that newly added resource attribute, this ordering is required.

No single fixed order fits every pipeline. Place filter according to data dependencies:

- Before filter: steps producing fields the condition needs.
- After filter: steps that only need to run on remaining data.
- Before exporter: any step dropping data that must not be sent.
- Before batch is usually an intuitive choice so items are filtered prior to grouping.

## 12. Filter and Tail Sampling Solve Two Different Problems

Filter evaluates individual items within the chosen context, such as a single span or log record. Tail sampling evaluates a trace after the Collector has grouped spans by trace ID during a wait window.

| Criterion | Filter processor | Tail sampling processor |
|---|---|---|
| Decision unit | Span, event, metric, datapoint, or log record | Entire trace |
| Decision basis | OTTL conditions | Policies over received trace |
| Example | Drop health-check spans | Keep traces with errors or high latency |
| Impact | Can leave a trace missing spans | Keeps or drops traces per policy |
| Memory | Depends on batch and processed data | Must retain traces during decision window |

If you want to drop known health-check spans, filter can fit. If you want to keep an entire trace whenever one span errors and drop error-free traces, tail sampling usually matches the goal better.

### 12.1. Do Not Drop Spans Needed for Tail Sampling Decisions

If a filter drops spans with `ERROR` status before the tail sampler evaluates, an error-keeping policy may no longer see the error. Likewise, if a filter drops the root span or key client spans, retained traces will still lack information.

Place a filter before tail sampling only when you are sure dropped data is unneeded by policies and unneeded when reading the trace. If a policy evaluates a span attribute, ensure that attribute still exists when the sampler decides.

In distributed Collectors, all spans of the same trace must be routed to the same tail-sampling instance. Filter cannot compensate for a trace's spans being split across multiple Collectors.

## 13. Filter Does Not Replace Redaction

Filter drops an entire telemetry item when conditions match. It does not remove a single attribute from an otherwise retained item.

For example, if a span contains `user.email` and you need to keep the span without the email, filter is not the right tool. Use the attributes processor:

~~~yaml
processors:
  attributes/redact:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
~~~

Pipeline:

~~~yaml
processors: [memory_limiter, attributes/redact, batch]
~~~

For sensitive data inside bodies or nested structures, use transform or source-side filtering tailored to the data structure. Do not assume the attributes processor deletes fields inside bodies.

Clarify the goal before selecting a processor:

- Do not want to send the whole record: use filter.
- Want to keep the record but delete an attribute: use attributes or transform.
- Want to rename or normalize values: use attributes or transform.
- Want to decide keeping an entire trace based on the state of multiple spans: use tail sampling.

## 14. Filter and Sampling in the SDK

SDK head sampling decides on traces as soon as spans are created. Collector filtering operates after telemetry has already been sent to the Collector. These two steps sit at different places and can affect each other.

For example, if the SDK head sampler drops a trace before export, the Collector receives no spans to filter. Conversely, if the SDK sends a trace but filter drops a span, the trace backend receives a trace missing that span.

Do not use filter as a substitute for sampling when the goal is reducing trace rates system-wide. Per-span filtering can produce incomplete traces and break required relationships. Choose:

- Head sampling when deciding early in the SDK.
- Tail sampling when deciding based on the whole trace in the Collector.
- Filter when dropping a specific class of spans/events/records conditionally.

## 15. Dropping Rules Requiring Caution

Even a seemingly simple rule can have broad consequences:

| Rule | Risk | Risk mitigation |
|---|---|---|
| Drop every span whose status is not ERROR | Traces contain only error spans and lose call context | Keep whole traces using tail sampling if needed |
| Drop all 2xx requests | Loses baseline latency and healthy dependencies | Only drop specific noisy endpoints when justified |
| Drop metrics by approximate name | May drop new metrics or metrics with different semantics | Use exact names and check metric inventory |
| Drop datapoints by region | Skews totals or SLOs | Assess dependent aggregations and dashboards |
| Drop logs below WARN | Loses INFO-level diagnostic context | Retain lower logs at source or another backend if needed |
| Drop all spans missing route | Can delete internal spans that have no route | Combine with kind or instrumentation scope |
| Use body substring conditions | Messages vary by locale or version | Prefer structured attributes |

Do not drop telemetry merely to make dashboards look tidy. Have a clear rationale regarding cost, noise, or data policy, and know what diagnostic data will no longer be available.

## 16. Pipeline Example for Traces, Metrics, and Logs

The example below uses separate filters per signal:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  filter/drop_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'

  filter/drop_debug_metrics:
    error_mode: ignore
    metrics:
      metric:
        - 'name == "app.debug.internal.counter"'

  filter/drop_below_warn:
    error_mode: ignore
    logs:
      log_record:
        - 'severity_number < SEVERITY_NUMBER_WARN'

  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_health, batch]
      exporters: [otlp/backend]

    metrics:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_debug_metrics, batch]
      exporters: [otlp/backend]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_below_warn, batch]
      exporters: [otlp/backend]
~~~

This is an illustrative configuration. Confirm the filter processor and OTTL contexts exist in your Collector build, and configure real TLS for the backend. Before applying the log severity rule, verify logs from Java/Spring Boot carry the expected `severity_number`.

Do not reuse the same filter instance across multiple pipelines if its context configuration or behavior does not fit those signals. Creating dedicated processor instances clarifies rules and scope.

## 17. Testing Rules Before Deployment

A filter rule should be tested on representative telemetry, covering both matching and non-matching cases.

Testing checklist:

1. Identify the exact item type: span, event, metric, datapoint, or log record.
2. Collect samples containing complete attributes, status, severity, and resource.
3. Verify data types for every field referenced in expressions.
4. Test missing fields, null fields, and unexpected values.
5. Test OR/AND using cases matching only one branch and multiple branches.
6. Test `error_mode` when an expression errors.
7. Compare telemetry counts before and after filtering.
8. Check whether filtered traces still retain all needed spans.
9. Verify metric aggregations and dashboards are not distorted unexpectedly.
10. Verify error logs remain sufficient for investigation.
11. Run Collector config validation using the exact target binary version.
12. Roll out gradually first, monitor dropped telemetry, and roll back if rules match too broadly.

A good test checks both dropped and retained data. Simply verifying that one health-check span disappeared is not enough; verify error spans, business spans, and related traces remain intact.

## 18. Monitoring Filter Impact

After deployment, monitor:

- Telemetry volume ingested into the Collector.
- Counts of dropped spans, datapoints, and log records.
- Exported telemetry volume.
- OTTL evaluation errors.
- Rate of traces with missing spans or broken links.
- Changes in metric counts, sums, buckets, and time series.
- Changes in log volume by severity.
- Impact on CPU, memory, and exporter throughput.

Collector internal metric names can vary by version and distribution. Enable internal telemetry, inspect actual names, and build dashboards to match your deployment. Do not hard-code processor metric names from another version without verifying.

If filters are used to cut costs, compare cost savings against remaining investigative capability. Reducing telemetry at the cost of losing critical error traces can raise overall operational cost.

## 19. Diagnosing Filter Errors

| Symptom | Possible cause | Remediation |
|---|---|---|
| Collector fails to start | Filter component missing from distribution or invalid config | Check build and component schema |
| No data is dropped | Wrong context, field, or data type | Inspect sample telemetry and verify expressions |
| Too much data is dropped | Overly broad condition or misunderstood OR semantics | Split conditions and test each clause |
| Health-check spans still appear | Different route attribute or missing attribute | Inspect actual spans and instrumentation |
| Error spans are lost | Route/status rule also matches errors | Add status condition or narrow the rule |
| Trace has child spans but lacks root | Filter dropped root span | Adjust rule or use trace-level tail sampling |
| Total metrics unexpectedly low | Filter dropped datapoints or overly broad metric match | Check metric/datapoint scope and aggregations |
| Very few logs remain | Severity mapping differs from expectations | Check `severity_number` from logging bridge |
| Repeated OTTL errors | Wrong data type or incompatible field | Fix expression and review `error_mode` |
| Sensitive data remains | Filter is not redaction or rule failed to match | Use attributes/transform processors and verify payload |

When investigating, distinguish three cases: filter was not invoked, filter was invoked but conditions did not match, or conditions errored and followed `error_mode`. Each case requires a different fix.

## 20. Guidelines for Java/Spring Boot Applications

Filters should be reserved for intentional, testable, well-scoped dropping rules. For traces, decide whether to drop spans or events; for metrics, whole metrics or datapoints; for logs, which records hold no operational value. Write OTTL conditions matching the exact context and data types.

Place filters after processors that create or normalize attributes read by conditions, and before batch and exporters. If tail sampling is used, do not drop spans beforehand that policies or trace analysis require. When the goal is removing a sensitive field while keeping the record, use the attributes or transform processor instead of filter.

Declare `error_mode` explicitly, test missing fields and data types, compare counts before and after filtering, and monitor post-rollout impact. Filtering is part of data policy: every rule needs a rationale, an owner, and verification tests to avoid losing key diagnostic evidence.

## References

- [OpenTelemetry Collector — Filter Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/filterprocessor)
- [OpenTelemetry Transformation Language (OTTL)](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/pkg/ottl)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Architecture](https://opentelemetry.io/docs/collector/architecture/)
- [OpenTelemetry Trace SDK — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling)

## Conclusion

The filter processor uses OTTL to conditionally drop spans, span events, metrics, datapoints, or log records. Conditions in the same list are combined with OR; use AND inside a single expression when multiple clauses must hold simultaneously. Pick the right context, account for data types and potentially missing fields, declare `error_mode` explicitly, and position filters according to pipeline dependencies. Filter drops telemetry items, whereas attributes/transform processors edit contents and tail sampling decides at the trace level. Test both retained and dropped data before rollout to preserve the information needed for observability and troubleshooting.
