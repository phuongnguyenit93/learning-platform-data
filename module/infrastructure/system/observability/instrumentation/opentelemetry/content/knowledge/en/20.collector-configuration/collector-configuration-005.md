# Processors and Processing Order in Each Pipeline

## Learning Objectives

After completing this lesson, learners will be able to:

- Describe the path of telemetry through receivers, processors, and exporters in the OpenTelemetry Collector.
- Read a `service.pipelines` configuration and determine processor execution order.
- Select processors for resource protection, resource normalization, attribute modification, data filtering, sampling, and batching.
- Explain why `memory_limiter` typically comes first and `batch` typically comes last in a pipeline.
- Place `tail_sampling` in the right position to decide on trace data grouped by trace ID.
- Separate traces, metrics, and logs pipelines according to each processor's capabilities.
- Predict the impact of reordering processors on data, cost, and export results.
- Validate configurations and diagnose cases where telemetry is unexpectedly modified or dropped.

## 1. OpenTelemetry Collector Pipelines

The OpenTelemetry Collector receives telemetry, processes it through a chain of processors, and forwards data to exporters. A pipeline is built from three component groups:

- **Receiver:** ingests telemetry from applications or other systems, such as the OTLP receiver accepting traces, metrics, and logs.
- **Processor:** processes telemetry inside the Collector, such as memory limiting, adding resource attributes, removing sensitive data, filtering, or sampling.
- **Exporter:** sends telemetry to a backend or next destination, such as the OTLP exporter.

Basic flow:

~~~text
Java / Spring Boot Application
          |
          | OTLP
          v
      Receiver
          |
          v
      Processor 1
          |
          v
      Processor 2
          |
          v
      Processor 3
          |
          v
       Exporter
          |
          v
    Telemetry backend
~~~

The Collector does not automatically run every component simply because it is declared at the top level of the YAML file. Receivers, processors, and exporters must be enabled under `service.pipelines`. The list of processors in a pipeline determines the data processing order.

## 2. Pipeline Configuration Structure

Minimal example:

~~~yaml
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
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

This is an illustrative configuration for a test environment. `tls.insecure: true` disables TLS verification and is unsuitable for sending telemetry over untrusted networks; production requires TLS and authentication matching the backend.

In the configuration above:

- `otlp` is the receiver ID.
- `memory_limiter` and `batch` are processor IDs.
- `otlp/backend` is the exporter ID, where `otlp` is the component type and `backend` is the instance name.
- Each pipeline lists the receivers, processors, and exporters used for that signal.

A component declared at the top of the file but not referenced in a pipeline will not participate in that pipeline's processing path. Similarly, adding a processor to one pipeline does not automatically add it to the remaining pipelines.

## 3. Order in the Processor List Is the Execution Order

The Collector passes data through processors in the exact order listed in `service.pipelines.<signal>.processors`. The output of the previous processor becomes the input to the next processor.

Example:

~~~yaml
processors: [memory_limiter, resource/environment, attributes/redact, batch]
~~~

This means:

1. `memory_limiter` controls memory pressure and can reject new data when thresholds are exceeded.
2. `resource/environment` adds or updates resource attributes.
3. `attributes/redact` deletes specified span, datapoint, or log attributes.
4. `batch` groups data before handing it off to the exporter.

Changing the order can change the result. If you filter before adding an attribute used as the filter condition, the filter processor will not see that attribute. If you batch before a processor that needs to evaluate individual traces or records, the downstream processor may receive data at a different cadence and grouping than expected.

The order must reflect dependencies between steps, not just readability.

## 4. Processors Only Operate on Supported Signals

The OpenTelemetry Collector has separate pipelines for traces, metrics, and logs. A processor may support one or more signals; not every processor can be used in all three pipeline types.

| Signal | Processed data | Example goals |
|---|---|---|
| Traces | ResourceSpans, ScopeSpans, and spans | Enrich resource, filter spans, tail sampling |
| Metrics | ResourceMetrics, ScopeMetrics, and datapoints | Normalize resource, filter metrics, adjust attributes |
| Logs | ResourceLogs, ScopeLogs, and log records | Enrich resource, remove sensitive fields, filter logs |

Before adding a processor to a pipeline, check the component documentation and the deployed Collector version to confirm supported signals. If a processor does not support that pipeline type, the Collector may reject the configuration at startup.

Do not assume a processor with a generic name like `attributes` or `resource` behaves identically across every signal. Configuration actions and data paths can differ by telemetry type.

## 5. Place `memory_limiter` at the Start of the Pipeline

`memory_limiter` protects the Collector when memory usage approaches configured limits. The processor checks memory periodically and can refuse new data when thresholds are crossed to reduce the risk of the OS terminating the process due to out-of-memory (OOM).

Example:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
    spike_limit_mib: 128
~~~

Typically, `memory_limiter` should be first in the pipeline:

~~~yaml
processors: [memory_limiter, resource/environment, batch]
~~~

Placing this processor early lets the Collector throttle incoming data before subsequent steps perform transformations, allocate intermediate structures, or hold data in buffers. If placed too late, preceding processors can still consume memory while the Collector is already under pressure.

Parameters must be chosen based on container or host memory limits:

- `limit_mib`: memory threshold the Collector should stay below.
- `spike_limit_mib`: allowance for memory spikes.
- `check_interval`: memory check frequency.

Do not set `limit_mib` higher than the container limit and expect the processor to prevent OOM. Leave headroom for the runtime, exporters, queues, and other components. Suitable values should be verified under realistic load.

When the memory limiter refuses data, upstream callers may receive temporary errors and apply retry/backpressure depending on receiver capabilities. If pressure persists, data can still be lost when queues fill up or retry limits expire. The memory limiter is a resource protection mechanism, not a guaranteed delivery buffer.

## 6. Resource Processor: Normalizing Telemetry Sources

Resource attributes describe the service or entity producing telemetry. The `resource` processor can insert, update, delete, or hash resource attributes according to configuration.

Example:

~~~yaml
processors:
  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: service.namespace
        value: commerce
        action: upsert
~~~

Pipeline:

~~~yaml
processors: [memory_limiter, resource/environment, batch]
~~~

`upsert` inserts the attribute if missing or replaces the existing value. If you want to preserve values sent by the application, consider `insert`, which only adds when the key does not yet exist. To remove a key, use the corresponding delete action supported by the processor.

Resource attributes help unify how telemetry from multiple Java/Spring Boot applications is grouped—for instance by namespace, deployment environment, or cluster. Do not use the resource processor to record request ID, user ID, or order ID because those values vary per operation and do not describe a service-level resource.

If the same resource attribute was already set by the SDK, decide whether the Collector is allowed to normalize or overwrite it. Unintentionally overwriting `service.name` can merge multiple services under a single name in the backend.

## 7. Attributes Processor: Modifying Telemetry Attributes

The `attributes` processor operates on span, metric datapoint, or log record attributes depending on the signal. It can insert, update, delete, hash, extract, or convert certain values via supported actions.

Example deleting fields that must not be sent externally:

~~~yaml
processors:
  attributes/redact:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
~~~

Place the sensitive-data deletion step before `batch` and before exporters:

~~~yaml
processors: [memory_limiter, attributes/redact, batch]
~~~

If sensitive data is already sent through an exporter before being deleted in another pipeline, deleting it in a downstream branch does not retract already-sent data. Therefore, check all pipeline branches and all exporters receiving the same telemetry.

The `attributes` processor only handles the keys and scopes configured. It does not automatically detect all secrets or personal data. Combine it with collection policies in the application, explicit allowlists/denylists, and payload inspection in a test environment.

## 8. Filter Processor: Dropping Unnecessary Data

The `filter` processor can drop spans, metric datapoints, metrics, or log records based on conditions. It helps cut high-volume data with low operational value, such as successful health checks.

Illustrative example filtering health check spans by route:

~~~yaml
processors:
  filter/drop_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
~~~

Place `filter` after any processor that adds or normalizes attributes if the filter condition depends on values produced by the earlier step:

~~~yaml
processors: [memory_limiter, resource/environment, filter/drop_health, batch]
~~~

Filter conditions must be tested against real telemetry. If the route is represented by a different attribute or absent from the span, the condition may not match as expected. `error_mode` determines how the filter handles expression evaluation errors; choose a mode based on data safety requirements and the Collector version's behavior.

Filtering removes dropped data from that pipeline. Do not use filters to hide important operational errors or strip child spans in ways that break trace relationships. For traces requiring tail sampling, consider the effect of filtering before the sampler sees the full set of spans.

## 9. Transform Processor: Conditional Data Normalization

The `transform` processor uses OpenTelemetry Transformation Language (OTTL) to modify telemetry via expressions. It supports more complex operations than a fixed list of actions.

Illustrative example updating a span attribute:

~~~yaml
processors:
  transform/normalize:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - 'set(attributes["deployment.tier"], "backend")'
~~~

In the pipeline configuration, `transform` must come before any processor that depends on the new attribute:

~~~yaml
processors: [memory_limiter, transform/normalize, filter/drop_health, batch]
~~~

OTTL has distinct syntax and contexts for traces, metrics, and logs. Do not copy a span statement into a metric datapoint or log record without updating the context and verifying supported functions.

`transform` is powerful, but it can alter telemetry semantics. Before applying it, clarify:

- Which keys are added, renamed, or deleted.
- Which values could be overwritten.
- Whether statements apply at the resource, span, datapoint, or log record level.
- What happens when an expression fails.
- Whether downstream processors rely on modified fields.

## 10. Batch Processor Typically Comes Last

The `batch` processor groups telemetry into batches by size or time to reduce exporter calls and improve transport efficiency.

Example:

~~~yaml
processors:
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048
~~~

Meaning:

- `timeout`: maximum wait time before sending a batch due to timeout.
- `send_batch_size`: threshold that triggers sending a batch; not necessarily a hard limit.
- `send_batch_max_size`: hard upper bound on batch size when configured.

`batch` is usually placed at the end of the processor list so data is normalized, filtered, and sampled before being grouped for export:

~~~yaml
processors: [memory_limiter, resource/environment, attributes/redact, batch]
~~~

If `batch` is placed before `transform` or `filter`, downstream processors still process data, but they receive already-batched data delayed by the batch cadence. This can slow down processors that make per-trace decisions or increase latency before further processing.

Batching does not reduce the number of datapoints or spans in business terms. It primarily groups data for more efficient transmission. Do not confuse `send_batch_size` with the total telemetry queue capacity the Collector can hold.

## 11. Tail Sampling and Its Position in the Traces Pipeline

Tail sampling decides whether to keep or drop a trace after the Collector has received the necessary spans to evaluate it. Unlike SDK head sampling, a tail sampler must buffer spans by trace ID and wait a period of time to evaluate traces based on status or latency.

Example configuration:

~~~yaml
processors:
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
~~~

In a traces pipeline, tail sampling is usually placed after `memory_limiter` and before `batch`:

~~~yaml
processors: [memory_limiter, resource/environment, tail_sampling, batch]
~~~

Points to note:

- `decision_wait` is the waiting window to receive additional spans before making a decision.
- `num_traces` and `expected_new_traces_per_sec` must be sized according to traffic and memory.
- Policies should reflect trace-retention goals, such as error traces or traces exceeding a latency threshold.
- Attributes referenced in policies must exist before the tail sampler evaluates them.
- A filter before tail sampling might drop spans that a policy needs to inspect; evaluate whether traces still have enough information for decisions.

In a distributed Collector setup, spans belonging to the same trace must arrive at the same tail-sampling instance so decisions are made with complete data. Putting `tail_sampling` in the pipeline is not enough if a load balancer spreads spans of one trace across multiple Collectors. Design trace-ID-based routing or an appropriate architecture.

Do not place `batch` before the tail sampler in standard setups. The tail sampler needs continuous spans to group by trace and manage decision timing; batching should happen after traces are kept or dropped.

## 12. Processor Order by Goal

Some common orderings:

| Goal | Suggested order | Reason |
|---|---|---|
| Memory protection and basic export | `memory_limiter`, `batch` | Control memory early, batch before export |
| Resource normalization | `memory_limiter`, `resource`, `batch` | Enrich resource before export |
| Sensitive data deletion | `memory_limiter`, `attributes`, `batch` | Strip attributes before sending out |
| Filtering on normalized attributes | `memory_limiter`, `resource`/`transform`, `filter`, `batch` | Filter condition sees the required values |
| Traces tail sampling | `memory_limiter`, required transforms, `tail_sampling`, `batch` | Sampler receives needed spans before batching |
| Simple metrics pipeline | `memory_limiter`, `resource`, `attributes`/`filter`, `batch` | Normalize and filter datapoints before export |
| Logs pipeline | `memory_limiter`, `resource`, `attributes/redact`, `filter`, `batch` | Normalize and protect log records before export |

These are starting orders, not mandatory lists for every Collector. Actual processors must be chosen based on signal, security requirements, policies, and component versions.

## 13. Separating Traces, Metrics, and Logs Pipelines

A Collector can share an OTLP receiver and exporter across multiple signals, while each pipeline maintains its own processor list.

Example:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resource/environment
        - attributes/redact
        - tail_sampling
        - batch
      exporters: [otlp/backend]

    metrics:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resource/environment
        - attributes/redact
        - batch
      exporters: [otlp/backend]

    logs:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resource/environment
        - attributes/redact
        - batch
      exporters: [otlp/backend]
~~~

This example shows several processors referenced across all three pipelines, while `tail_sampling` appears only in `traces`. Do not place the tail sampler in `metrics` or `logs`.

A pipeline can have multiple receivers or exporters. Data enters the pipeline from the declared receivers and is forwarded to the configured exporters. Inspect the topology whenever the same receiver/exporter is reused across pipelines to avoid mistakenly assuming each component has only one path.

## 14. Processors Can Drop or Alter Data

Processors do not merely format data. Some processors can drop spans, datapoints, or log records; some modify resources or attributes; the tail sampler can drop entire traces based on policies.

Before rolling out a new processor, determine:

- What data could be dropped?
- Could drop conditions match unintentionally?
- Are any fields overwritten or deleted?
- Does the processor alter attributes used by the backend for grouping?
- Is remaining data sufficient for tail sampling and diagnostics?
- Can the config be rolled back quickly if dropped telemetry spikes?

For `filter`, `transform`, or sampling processors, test in staging and compare input/output counts. Do not only verify that the Collector starts successfully; a syntactically valid configuration can still drop data logically.

## 15. Processor Error Handling and Internal Telemetry

Some processors allow configuring `error_mode` to determine behavior when an expression or operation fails. For example, OTTL `transform`/`filter` can ignore errors, log them, or halt processing depending on options supported by the version.

Do not mechanically set ignore-errors on every processor. If a transform that redacts sensitive data fails yet the pipeline keeps exporting the raw record, that creates a security risk. Conversely, halting an entire pipeline because an optional attribute is missing can cause unnecessary telemetry loss.

Choose error handling based on the impact of the processing step:

- For sensitive-data protection steps, prefer fail-safe behavior and thorough testing.
- For optional attributes, allow continuation if missing values do not break semantics.
- For filter conditions, clarify whether expression errors should keep or drop data.
- Monitor Collector internal logs and metrics to detect processor errors, refused data, and dropped data.

Collector internal telemetry should be sent to an observation path that can operate independently. If the Collector sends its own metrics to the exact endpoint experiencing an outage, diagnostic visibility may also be lost.

## 16. Complete Pipeline Example for Java/Spring Boot

The example below ingests OTLP from applications, normalizes resources, deletes certain sensitive attributes, tail-samples error traces, and batches data before export:

~~~yaml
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
    limit_mib: 1024
    spike_limit_mib: 256

  resource/environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: service.namespace
        value: commerce
        action: upsert

  attributes/redact:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete

  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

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
      processors:
        - memory_limiter
        - resource/environment
        - attributes/redact
        - tail_sampling
        - batch
      exporters: [otlp/backend]

    metrics:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resource/environment
        - attributes/redact
        - batch
      exporters: [otlp/backend]

    logs:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resource/environment
        - attributes/redact
        - batch
      exporters: [otlp/backend]
~~~

This is a skeleton configuration. Add TLS certificates, authentication, and the actual backend endpoint; verify the processors and exporter exist in the running Collector distribution. `limit_mib`, `spike_limit_mib`, `num_traces`, and `expected_new_traces_per_sec` must be tuned for actual resources and traffic.

The `traces` pipeline places tail sampling after normalization and redaction so policies can use needed attributes without passing sensitive data into downstream processing. If a policy relies on an attribute that was deleted, adjust the order or policy to avoid wrong decisions.

## 17. Checking Configuration and Processing Order

A verification workflow:

1. Confirm the Collector distribution has the declared receivers, processors, and exporters.
2. Check that each processor supports the pipeline's signal.
3. Confirm all component IDs in `service.pipelines` are defined.
4. Read the processor list from left to right and trace how data is transformed at each step.
5. Confirm `memory_limiter` is placed early for resource protection.
6. Confirm `batch` is placed last or after any processor that needs unbatched data.
7. Confirm `tail_sampling` is only in `traces` and receives all spans of each trace.
8. Test filter/sampling conditions with representative telemetry.
9. Verify sensitive data is stripped before exporters.
10. Start the Collector with the config validation mode supported by the version.
11. Send sample requests from the Spring Boot application and verify data at the backend.
12. Compare received, processed, dropped, and exported counts via Collector internal telemetry.

The validation command name may vary across Collector distributions or versions. Use the binary and documentation matching the deployed version; do not use results from a different version as proof for production configurations.

## 18. Diagnosing Processor Ordering Issues

| Symptom | Possible cause | What to check |
|---|---|---|
| Collector fails to start | Wrong processor ID or component missing from distribution | Check component type, instance name, and build |
| Pipeline ignores processor | Processor declared but not referenced in pipeline | Check `service.pipelines` |
| Missing resource attribute | Resource processor disabled or overwritten downstream | Check order and action |
| Sensitive data still reaches backend | Missing key in redaction or placed in wrong pipeline | Check all branches and export payloads |
| Health checks still appear | Filter condition does not match actual name/attribute | Inspect span attributes and test expression on sample data |
| Tail sampling drops error traces | Error spans do not hit same Collector or filtered before sampler | Check trace-ID routing and filter order |
| Trace kept but missing spans | Filter or sampling drops some spans before/after decision | Inspect each processor and policy |
| Collector memory spikes | Tail sampler/queue/batch holds too much data or limiter placed too late | Check memory, trace volume, and order |
| High export latency | Large batch timeout or slow upstream processor | Measure per-stage duration and tune batch |
| Metrics/logs fail to export | Processor does not support signal or missing pipeline | Check component signal support and separate pipeline configs |

When a trace is missing spans, distinguish spans never sent by the SDK, spans refused by the receiver, spans dropped by processors, and spans failing to reach the same tail-sampling instance. Looking only at the final backend result is usually insufficient to pinpoint the step causing data loss.

## 19. Pipeline Design Principles

An operable pipeline has an order reflecting clear goals:

- Place `memory_limiter` early to protect the Collector.
- Normalize resources and attributes before steps that depend on them.
- Remove sensitive data before export.
- Place filters where conditions have sufficient data and dropping is intentional.
- Place tail sampling in `traces` after steps needed by policies and before `batch`.
- Place `batch` near the end to group data before exporters.
- Separate pipelines by signal and verify each processor supports the corresponding data type.

Treat every reordering as a change in pipeline semantics. Test input/output data, dropped counts, and actual traces before wide rollout. In particular, tail sampling requires all spans of the same trace on a single Collector instance; correct processor order cannot compensate for broken routing.

## References

- [OpenTelemetry Collector — Architecture](https://opentelemetry.io/docs/collector/architecture/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [Collector Contrib — Memory Limiter Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/memorylimiterprocessor)
- [Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [Collector Contrib — Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor)

## Conclusion

In the OpenTelemetry Collector, processors execute sequentially in the order declared in each pipeline. The order determines which data is normalized, filtered, sampled, or batched before export. Place the memory limiter early to protect memory, normalize and redact before steps that depend on that data, place tail sampling in `traces` before `batch`, and place `batch` near the end of the pipeline. Separate traces, metrics, and logs according to component capabilities, test the impact of each processor, and verify output data before broad deployment. A syntactically valid pipeline can still drop or alter telemetry unexpectedly if the order is wrong.
