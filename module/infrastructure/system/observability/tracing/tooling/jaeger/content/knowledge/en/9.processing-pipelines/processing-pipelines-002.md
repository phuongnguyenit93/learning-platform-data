# Processor Order and Its Impact on Stored Data

## Objectives

Jaeger v2 uses the OpenTelemetry Collector pipeline model to ingest, process, and write traces. A traces pipeline typically connects an OTLP receiver to a chain of processors and then forwards the data to a storage exporter. Processors can enrich resource attributes, normalize span attributes, filter data, perform sampling, limit memory, or batch spans. Their order determines what data subsequent processors see and which spans Jaeger ultimately stores.

A pipeline is not just a list of components. It is an ordered chain of data transformations. If a filter runs before an attribute is added, the filter cannot rely on that new attribute. If a filter drops error spans before the tail sampler, the tail sampler will no longer see those error spans to retain the trace. If batching runs before tail sampling, spans of the same trace can reach the tail sampler in separate batches and complicate decision-making.

After this lesson, you will be able to:

- Describe the receiver → processors → exporter path in Jaeger v2.
- Read processor order in `service.pipelines.traces` and predict its impact.
- Distinguish between resource attributes, span attributes, filters, sampling, and batching.
- Choose appropriate positions for the memory limiter, enrichment, filter, tail sampling, and batch.
- Explain why traces stored in Jaeger may miss spans or differ from what applications sent.
- Verify pipeline changes using sample traces, logs, and before/after processing metrics.

## How Does Data Flow Through the Pipeline?

In an OpenTelemetry Collector configuration, the traces pipeline declares receivers, processors, and exporters. The receiver produces the input data. Processors are applied sequentially in the order listed. Finally, the exporter receives the output after all processors have completed.

```mermaid
flowchart LR
    A[OpenTelemetry Application] -->|OTLP| B[OTLP receiver]
    B --> C[Memory limiter]
    C --> D[Resource / attributes]
    D --> E[Filter / sampling]
    E --> F[Batch processor]
    F --> G[Jaeger storage exporter]
    G --> H[(Trace storage)]
    H --> I[Jaeger Query and UI]
```

The diagram shows an illustrative sequence. The actual pipeline must match your processing goals, the components available in the Jaeger binary, and the characteristics of the storage backend. Jaeger v2 does not automatically include every processor found in another OpenTelemetry Collector distribution; verify the packaged components and configuration for the exact version in use.

A pipeline can use multiple processors of the same type with different instance names, such as `attributes/add_environment` and `attributes/normalize_http`. The part before `/` is the component type, and the part after is the instance name. Both instances must be declared under `processors` and referenced in the intended order in the pipeline.

Basic structure example:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

The `processors` list defines execution order. Do not sort it alphabetically or rely on YAML declaration order; the order inside the pipeline dictates data flow. A processor declared in the file that does not appear in the pipeline will not participate in processing that pipeline's data.

## Why Does Processor Order Matter?

Each processor can read input data, modify it, drop part of it, or delay forwarding it. The next processor receives the output already processed by the previous one.

| Processor | Primary Effect | Order-Dependent Consequence |
|---|---|---|
| `memory_limiter` | Protects the process against memory pressure | Should be placed early to limit data before memory-intensive steps |
| `resource` | Adds, modifies, or deletes resource attributes | Runs before filter/sampling if those steps depend on new resource attributes |
| `attributes` | Modifies span attributes | Runs before filter if the filter relies on normalized attributes |
| `filter` | Drops spans or data matching conditions | Running before sampling can deprive sampling of signals; running after sampling can leave retained traces missing spans |
| `tail_sampling` | Decides to keep a trace after observing its spans | Must receive the required spans of the trace before deciding |
| `batch` | Groups data into batches for downstream export | Usually placed near the end of the pipeline; specifically after tail sampling |

A sensible order depends on your goals:

- To filter based on `deployment.environment.name` added by the pipeline, the resource processor must run before the filter.
- To keep traces with errors, error spans must not be dropped before the tail sampler evaluates the error policy.
- To use batching to reduce exporter overhead, batching usually runs after transformation and sampling steps.
- If a filter drops a parent or child span, the trace displayed in Jaeger may appear broken even though the remaining spans were stored successfully.

## Distinguishing Resource Attributes and Span Attributes

Resource attributes describe the source generating telemetry, typically a service or process: `service.name`, `service.version`, `deployment.environment.name`, `service.namespace`, `k8s.namespace.name`, or `cloud.region`. Spans from the same resource share this set of attributes.

Span attributes describe a specific operation: `http.request.method`, `http.route`, `http.response.status_code`, `db.system.name`, or controlled business attributes. One trace can contain multiple spans with different attributes sharing the same resource.

In Jaeger, `service.name` plays a special role because it is used to group spans by service in queries and the UI. If a processor overwrites `service.name` incorrectly or sets a dynamic value per request, search results and the dependency view become fragmented. Never use request ID, pod UID, or user ID as a service name.

Example adding environment to the resource:

```yaml
processors:
  resource/add_environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
```

Example normalizing a span attribute:

```yaml
processors:
  attributes/normalize_http:
    actions:
      - key: http.route
        action: upsert
        value: /orders/{orderId}
```

The examples above illustrate component structure. In practice, only assign a normalized route if the processor has sufficient data to identify the route accurately; do not assign the same route to every HTTP span. Using `upsert` inserts the attribute if absent and updates it if present, so make sure you understand whether you are overwriting instrumentation-generated values.

If a filter or tail sampler relies on resource attributes, ensure those attributes are added before the decision step. If filtering on `service.name`, verify it is properly sent by the SDK or normalized beforehand by a resource processor.

## Enrichment Before Filtering: An Example

Suppose applications send resources with `service.name` but omit `deployment.environment.name`. The pipeline needs to add the environment and then keep only traces from production.

```yaml
processors:
  resource/set_environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert

  filter/keep_production:
    error_mode: ignore
    traces:
      span:
        - 'resource.attributes["deployment.environment.name"] != "production"'

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/set_environment, filter/keep_production, batch]
      exporters: [jaeger_storage_exporter]
```

With this order, the filter sees the newly added resource attribute and drops spans not belonging to production. Reversing the two processors causes the filter to evaluate data before the environment attribute exists; the outcome can be completely different. The filter expression uses OTTL and must be verified against the schema of the filter processor included in your distribution.

Note: this example only makes sense when all data entering the pipeline genuinely belongs to production or when pipelines are already separated by environment. Stamping `production` on every span without verifying the source causes the filter to rubber-stamp data rather than classify real traffic. In multi-environment systems, obtain environment from trusted SDK resources, Kubernetes metadata, or a gateway that authenticates the data source.

## How Filtering Changes What Gets Stored

The filter processor can drop spans based on resource, span attributes, span name, status, or supported OTTL conditions. A span dropped by a filter never reaches that pipeline's exporter. Because Jaeger only queries written data, dropped spans cannot appear in the UI.

Example dropping health-check spans:

```yaml
processors:
  filter/drop_health_checks:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'
        - 'attributes["url.path"] == "/ready"'
```

Conditions in the same span filter list act as exclusion criteria. Verify actual attribute names from instrumentation; `http.route` is typically a route template, whereas `url.path` may contain a concrete path. If the application does not send that attribute, the condition will not match as expected.

Filtering individual spans can leave traces incomplete. For instance, dropping the server span of `/health` while keeping the client span calling that endpoint can leave a dangling edge without a displayed target. To drop entire traces by criteria, design trace-level conditions or appropriate sampling instead of deleting individual spans arbitrarily.

`error_mode: ignore` controls how the processor handles expression evaluation errors; it does not mean "bypass filter" or "keep all error spans". Choose an error mode based on data safety requirements and monitor OTTL errors. Do not deploy complex conditions without testing against sample payloads.

### Consequences of Misplaced Filters

| Order | Possible Outcome |
|---|---|
| Enrichment → Filter | The filter can use the newly added metadata |
| Filter → Enrichment | Spans are dropped before enrichment runs; only remaining data gets metadata |
| Filter → Tail sampling | The tail sampler does not see dropped spans, including error spans used as signals |
| Tail sampling → Filter | The tail sampler decides on a fuller trace, yet a subsequent filter can still leave selected traces missing spans |
| Filter before batch | Only remaining data is batched and exported |

## Sampling and Tail Sampling Placement

Head sampling typically happens in the SDK before spans are sent to Jaeger. When the SDK decides not to sample a trace, its spans may never be exported to the receiver. The Jaeger pipeline cannot retain spans it never received.

Tail sampling occurs in the Collector after spans arrive. The processor waits to observe a trace and decides whether to keep it based on errors, latency, attributes, or probability. This fits use cases prioritizing slow or error traces, but requires memory, wait time, and proper routing so all spans of the same trace reach the same sampler instance.

Conceptual order example:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/set_environment, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
```

The tail sampling processor must be configured separately with the desired policies; the YAML snippet only illustrates relative placement. Placing batch after tail sampling is an important rule because the tail sampler needs to observe spans before deciding. Placing the batch processor first can delay or break the sampling processor's assumptions about trace completeness due to batch splitting.

In multi-replica environments, tail sampling requires all spans with the same Trace ID to be routed to the same stateful instance. If some spans arrive at replica A and others at replica B, each instance may decide on an incomplete trace. A load-balancing layer with Trace ID routing is usually required before the tail sampler. Verify which routing and tail sampling components are included in your deployed Jaeger/Collector distribution.

If a filter is placed before tail sampling, dropped spans cannot serve as sampling signals. For example, a policy keeping traces with `StatusCode=ERROR` will not work as expected if a preceding processor already dropped error spans. If a filter is placed after tail sampling, selected traces can still lose filtered spans, so what ends up in Jaeger no longer reflects the intact trace evaluated by the sampler.

## Batch and Memory Limiter

### Memory limiter placed early

The memory limiter monitors process memory usage and can refuse new data or trigger backpressure when thresholds are exceeded. Place it early in the pipeline to throttle data before processors that retain or allocate additional memory.

Example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256
```

Values must account for container/pod memory limits, actual heap or RSS usage, and memory needed by the storage exporter. `limit_mib` should not be set close to or above the container limit; if the process is OOM-killed before the limiter reacts, the processor cannot protect data. The memory limiter may refuse some data to keep the process alive, so monitor refused spans and client-side retry/backpressure.

### Batch usually placed last

The batch processor groups spans before forwarding them to the exporter, reducing downstream call count and improving transfer/write efficiency. It is typically placed after enrichment, filter, and sampling processors so data is finalized before batching.

```yaml
processors:
  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024
```

`send_batch_size` is the threshold triggering a batch send, not a hard cap. `send_batch_max_size` sets an upper limit on the number of spans in a batch. `timeout` forces a flush during low traffic so data is not held too long. Larger batches reduce overhead but increase wait latency, memory usage, and request size sent to the exporter.

Some exporters, such as the Jaeger storage exporter, also have their own batching and queue. Avoid enabling multiple batching layers without understanding their combined impact. Specifically, durability configurations on `jaeger_storage_exporter` may require omitting the Collector batch processor. Follow Jaeger v2 delivery guarantees documentation for your storage type and queue mode; do not copy sample pipelines from other Collectors while ignoring write-acknowledgment semantics.

## Combined Pipeline Example

The following example illustrates a pipeline with memory limiter, resource attribute addition, span attribute normalization, health-check filtering, and batching before the storage exporter. It assumes the `jaeger_storage` extension and `primary` backend are already declared in the storage configuration.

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
    limit_mib: 1024
    spike_limit_mib: 256

  resource/add_environment:
    attributes:
      - key: deployment.environment.name
        value: staging
        action: upsert

  attributes/normalize_route:
    actions:
      - key: app.component
        action: upsert
        value: checkout

  filter/drop_health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'

  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/add_environment, attributes/normalize_route, filter/drop_health, batch]
      exporters: [jaeger_storage_exporter]
```

Reading the pipeline in order:

1. The OTLP receiver ingests spans from SDKs or upstream Collectors.
2. The memory limiter protects the process from memory pressure.
3. The resource processor adds `deployment.environment.name=staging`.
4. The attributes processor adds `app.component=checkout` to spans.
5. The filter drops health-check spans based on `http.route`.
6. Batch groups the remaining spans before the exporter.
7. The Jaeger storage exporter writes data to the `primary` backend.

This configuration is illustrative for learning ordering, not a universal policy for all environments. In production deployments, do not assign `staging` to all data if the receiver ingests multiple environments. Do not add `app.component=checkout` to every span if the pipeline serves multiple services. Separate pipelines by source or use reliable attributes to enrich the right targets. Verify that the processor components exist in your specific Jaeger binary before running.

## Different Pipelines Can Store Different Data

One receiver can be used across multiple independent traces pipelines. Each pipeline has its own processor list and exporter. Data entering the receiver can be forwarded to those pipelines as configured; each pipeline processes its own stream of data through its own processor chain. This helps when you need one path storing full traces for debugging and another path filtering or transforming data for a different purpose, though it increases load and requires avoiding unintended duplicate writes.

Conceptual example:

```yaml
service:
  pipelines:
    traces/full:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]

    traces/filtered:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_health, batch]
      exporters: [secondary_exporter]
```

Pipeline names can take a suffix to create multiple pipelines for the same signal. However, the second exporter and backend must be declared and supported in the distribution. Do not create two pipelines writing to the same backend unintentionally, as this can create duplicate data or increase costs.

## Verifying the Impact of Order

Before rolling out a new processor to production, create a test trace dataset covering different scenarios:

- A successful trace with a normal route.
- A trace containing a span with status ERROR.
- A slow trace exceeding expected latency thresholds.
- A trace containing a health-check span.
- A trace with complete resource attributes and one missing environment.

Send the same dataset through different pipeline configurations in staging. For each configuration, record spans received, spans filtered out, traces retained by sampling, spans exported, and spans queryable in Jaeger.

| Test | Order A | Order B | What to Observe |
|---|---|---|---|
| Filter by environment | Resource → Filter | Filter → Resource | Whether the filter sees the added attribute |
| Tail sampling error traces | Filter → Tail sampling | Tail sampling → Filter | Whether the policy still sees the error span |
| Batch and tail sampling | Batch → Tail sampling | Tail sampling → Batch | Whether the sampler receives complete spans and decides correctly |
| Filter health spans | Filter → Batch | Batch → Filter | Spans sent to exporter and whether traces miss spans |

Do not compare trace counts alone. Open several representative traces and inspect parent-child spans, status, attributes, events, resources, and links. A pipeline can preserve the right trace count while dropping critical spans, leaving traces without enough context for investigation.

## Diagnosing When Stored Data Differs from Sent Data

| Symptom in Jaeger | Possible Cause | Check |
|---|---|---|
| All traces from an environment missing | Filter runs before enrichment or wrong environment attribute | Check resource processor order and OTTL conditions |
| Trace exists but misses health or dependency span | Filter drops spans by route/name/status | Check filter conditions and original spans from SDK |
| Error traces are not retained | Filter before tail sampling drops error spans or wrong sampler policy | Check filter/tail sampler order and policies |
| Trace retained but misses some spans | Filter after sampling, upstream head sampling, or export errors | Compare input and output data at each step |
| Fragmented `service.name` | Resource processor overwrites or inserts unstable values | Check resource attributes before/after enrichment |
| Collector memory growth or OOM | Large batch/queue, tail sampling buffer, or traffic exceeding capacity | Check memory limiter, batch, tail sampler, and queue |
| Exporter writes fewer spans than receiver accepts | Processor drops spans or exporter/storage encounters errors | Check drop/refused counters, exporter errors, and storage latency |
| Incomplete traces when scaling tail sampler | Spans of the same Trace ID reach different replicas | Check Trace-ID routing and load-balancing layer |

Isolation procedure:

1. Verify the SDK sent traces and the OTLP receiver received them.
2. Check exact processor order in `service.pipelines.traces`.
3. Inspect the configuration and logs of each processor, especially filters and sampling.
4. Compare span input/output counts across processors using Collector telemetry metrics.
5. Check the exporter queue, write errors, and storage backend.
6. Search for the trace in Jaeger using Trace ID, service, and an appropriate time range.
7. Open JSON or span details to determine which attributes changed or which spans are missing.

Specific metric and counter names depend on component/version. Inspect the metrics endpoint of your running Jaeger v2 instance rather than assuming every distribution emits identical metric names.

## Pipeline Design Principles

- Place the memory limiter early to protect the process.
- Enrich and normalize resource/span attributes before processors that depend on them.
- Place filters after all metadata required by filter conditions is available.
- Do not drop error spans or critical spans before the tail sampler evaluates traces.
- Place tail sampling before the batch processor and route spans with the same Trace ID to the same sampler instance.
- Place batch near the end to group transformed and selected data.
- Understand built-in queuing/batching in the exporter and Jaeger v2 durability requirements.
- Monitor dropped spans, refused data, queues, memory, export errors, and storage write latency.
- Test processor order with sample traces before applying to production.

## Review Checklist

- [ ] Receivers and exporters are wired into the right traces pipeline.
- [ ] The pipeline processor list has an explicit and reviewed order.
- [ ] The memory limiter runs before steps that buffer or transform large amounts of data.
- [ ] Resource attributes are added before filter/sampling if policies rely on them.
- [ ] `service.name` is stable and not erroneously overwritten.
- [ ] Filter conditions rely on attributes that actually exist on spans.
- [ ] Filter impact on parent-child relationships and trace completeness has been evaluated.
- [ ] Tail sampling sees required spans and routes by Trace ID when scaled.
- [ ] Batch sits after tail sampling and aligns with exporter/storage durability mode.
- [ ] Tested with successful, error, slow, and health-check traces.
- [ ] Compared span counts before/after processors and verified data in Jaeger.
- [ ] Processor components exist in the deployed Jaeger binary.

## Key Takeaways

Processors execute in the order declared in the traces pipeline; the output of one step becomes the input of the next. Enrichment must run before filtering if filters rely on new metadata. Filters can leave traces missing spans. Tail sampling needs to see critical spans and is usually placed before batch. The memory limiter protects the pipeline early, while batch usually sits close to the exporter. Inspect data before and after each step to understand exactly why Jaeger stores a different set of spans than the application generated.

## References

- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — declaring receivers, processors, exporters, and traces pipelines.
- [OpenTelemetry Collector Configuration](https://opentelemetry.io/docs/collector/configuration/) — component structure and pipeline ordering.
- [OpenTelemetry Collector Processors](https://opentelemetry.io/docs/collector/components/processor/) — memory limiter, attributes, resource, filter, batch, and sampling processors.
- [OpenTelemetry Filter Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/filterprocessor) — OTTL conditions and span-dropping behavior.
- [OpenTelemetry Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor) — policies, buffering, and trace routing requirements.
- [Jaeger Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/) — interaction between pipelines, batching, and storage exporters.
