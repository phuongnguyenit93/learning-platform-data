# Processing Order, Error Behavior, and Impact on Data

In OpenTelemetry Collector, processors execute in the order declared inside each signal pipeline. This ordering determines which metadata is available during filtering, which data gets dropped, when telemetry is batched, and how errors at one step affect preceding or subsequent steps. A processor configuration is therefore more than a list of components; it defines the semantics of data flowing through the Collector.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications typically send traces, metrics, and logs over OTLP. The Collector must protect memory, enrich Resource, filter data deliberately, and forward safely when backends temporarily fail. This lesson explains processor ordering, `memory_limiter` backpressure, OTTL errors, `batch` buffering, exporter retries and sending queues, and how each behavior affects telemetry completeness and reliability.

## 1. Processors Run in Each Pipeline's Declared Order

In `service.pipelines`, the `processors` list executes from left to right. Each processor receives data from the preceding step, may read or mutate it, and passes the result to the next step.

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resourcedetection, resource/service, filter/drop-health, batch]
      exporters: [otlp/backend]
```

The flow above means:

1. `memory_limiter` controls memory pressure early in the pipeline.
2. `resourcedetection` supplements metadata from the environment.
3. `resource/service` normalizes Resource attributes.
4. `filter/drop-health` drops spans matching selected conditions.
5. `batch` groups remaining data before sending to the exporter.

Each signal has its own pipeline. The processor order for traces does not automatically apply to metrics or logs. To enforce the same policy across all three signals, reference the appropriate processors in each pipeline.

## 2. Designing Order Around Data Dependencies

No single processor chain fits every Collector. Identify which data downstream processors need from upstream processors.

| Processing group | Typical position | Rationale |
|---|---|---|
| `memory_limiter` | Beginning of pipeline | Throttles incoming data when the Collector is under memory pressure |
| Resource detection / Kubernetes enrichment | Before steps needing that metadata | Adds host, service, or pod attributes |
| Resource/attributes/transform | Once source metadata is available | Normalizes or transforms data |
| Filter | After enrichment if conditions read enriched metadata | Filters on populated Resource/span/log/metric attributes |
| Tail sampling | Before batch and with trace-aware routing | Evaluates all spans of a trace before deciding keep/drop |
| `batch` | Near exporter | Batches data after transformation/filtering steps |

For example, if a filter checks `k8s.namespace.name`, `k8sattributes` must run before that filter. If the filter relies only on `http.route` already present on spans, you do not need Kubernetes enrichment just for that condition.

### 2.1. Reference Processing Flow Diagram

```mermaid
flowchart TD
    A[OTLP receiver] --> B[memory_limiter]
    B --> C[Resource detection]
    C --> D[Kubernetes / Resource enrichment]
    D --> E[Filter and transform]
    E --> F[Batch]
    F --> G[Exporter queue]
    G --> H[Retry and export]
    H --> I[Backend]
```

This diagram is a design pattern. If a pipeline uses tail sampling, routing, connectors, or multiple exporters, add the corresponding branches and verify each component's semantics.

## 3. memory_limiter: Protecting the Collector and Creating Backpressure

`memory_limiter` monitors the Collector's memory consumption. As memory approaches configured thresholds, the processor can temporarily refuse new batches to relieve pressure and propagate backpressure toward receivers.

Example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256
```

- `check_interval` sets how often memory is checked.
- `limit_mib` sets the memory ceiling used for throttling.
- `spike_limit_mib` reserves headroom for rapid memory spikes; choose values based on your version and actual container/host memory limits.

Place `memory_limiter` early in every pipeline so downstream processors do not keep adding load when the Collector is already overloaded. The numbers above are illustrative; account for heap, non-heap overhead, batches, queues, and container limits.

### 3.1. Backpressure Does Not Guarantee Retries Succeed

When `memory_limiter` refuses data, the error propagates backward through the consumer chain as a temporary error per the processor contract. Receivers can signal senders to retry if the protocol and implementation support it. If the sender lacks retry capability or has already acknowledged data prior to completion, data can still be lost.

Check both sides:

- Does the Collector record rising refused data counts when memory is high?
- Do receivers or OTLP clients retry on temporary errors?
- Can retries cause thundering-herd spikes while the Collector has not recovered?
- Are queues sized to absorb traffic spikes?

Do not raise `limit_mib` beyond the pod's memory limit just to silence warnings. When the Collector gets OOMKilled, all in-memory batches and queues can be lost.

## 4. Enrichment and Transform: Processor-Specific Error Behavior

Processors such as `resourcedetection`, `resource`, `attributes`, `k8sattributes`, and `transform` behave differently on errors.

- Invalid configs or missing components can prevent the Collector from starting.
- Kubernetes API errors can leave metadata unenriched while telemetry still continues depending on processor and version.
- Resource/attributes processors mutate or delete metadata according to configured actions.
- OTTL-based transform/filter processors can error when expressions fail to evaluate or encounter unexpected data types.

Do not assume every enrichment error drops telemetry. Inspect Collector logs, component metrics, and documented behavior for your running processor version. Missing metadata can break queries or grouping even if spans/logs still reach the backend.

### 4.1. Order Determines Whether Filter Conditions Can Evaluate

Suppose you want to drop health-check spans by `k8s.namespace.name`. If filter runs before `k8sattributes`, the condition may not match because the attribute does not exist yet. When filter runs after enrichment, the condition has data to evaluate.

```yaml
processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name

  filter/drop-health:
    error_mode: ignore
    traces:
      span:
        - 'resource.attributes["k8s.namespace.name"] == "monitoring" and attributes["http.route"] == "/health"'

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [k8sattributes, filter/drop-health, batch]
      exporters: [otlp/backend]
```

This is an illustrative OTTL example; confirm syntax and `resource`/`span` contexts for your running filter processor version. Matching filter conditions drop the corresponding spans from further processing. Do not push filters to production without testing against real telemetry samples.

## 5. Filter: Intentional Data Dropping

The filter processor drops spans, metric datapoints, or log records based on conditions. This is intentional data removal from that pipeline, not an export failure.

Cases worth considering for filtering:

- High-frequency health-check spans not useful for investigation.
- Debug logs unneeded in the production backend.
- Unused metric series or metrics violating cardinality policies.
- Data outside agreed storage scope.

Before filtering, answer:

1. Exactly which data will be dropped, and is the condition tight enough?
2. Could data needed for SLOs, auditing, incident response, or security be lost?
3. Does the filter apply to one signal or all three signals?
4. Does the condition depend on metadata added by an earlier processor?
5. When expressions error, will the pipeline ignore, log, or propagate errors?

Do not filter error spans or warning logs solely to cut costs without assessing the impact on incident response.

## 6. OTTL error_mode: Handling Expression Errors

OTTL-based processors such as `filter` and `transform` expose `error_mode` to specify behavior when a statement/condition errors. Common values include:

| Value | General meaning |
|---|---|
| `ignore` | Ignores evaluation error per processor semantics and continues processing |
| `silent` | Ignores error without emitting corresponding error logs |
| `propagate` | Returns the error up the consumer pipeline rather than continuing silently |

Exact semantics can vary by processor and version. Read documentation for your running component before setting `error_mode`.

`ignore` does not mean dropping the failing record from the pipeline. In filter, if a condition cannot evaluate and the error is ignored, the record is usually not dropped by that condition. In transform, the failing statement may not apply its change while subsequent statements continue. With `propagate`, the error can fail the batch or request at the receiver depending on consumer/retry mechanisms.

### 6.1. Choosing error_mode by Goal

- Use `ignore` when records may lack optional fields and retaining telemetry is preferred.
- Use `silent` when alternative monitoring exists and repetitive expression error logs must be suppressed; ensure errors remain visible via tests/metrics.
- Use `propagate` when transformation errors render data unsafe to proceed and upstream systems handle failures properly.

Do not pick `silent` just to tidy Collector logs. Masked OTTL errors can silently break metadata or filtering rules for extended periods.

## 7. Batch: Buffering and Latency Impact

The `batch` processor groups telemetry into batches prior to forwarding. This reduces export requests and improves network/backend efficiency, while adding latency and holding memory while waiting to batch.

Example:

```yaml
processors:
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048
```

- `timeout` is the maximum wait before flushing a batch per processor mechanics.
- `send_batch_size` is the trigger threshold to send a batch, not a hard maximum record limit.
- `send_batch_max_size` sets the maximum batch size when configured.

Values must be tuned to payload sizes, ingestion rate, exporter/backend limits, and memory constraints. A large `send_batch_size` reduces overhead at the cost of higher memory and latency. Smaller batches reduce latency at the cost of more requests.

### 7.1. Batch Is Not a Durable Queue

The batch processor holds data temporarily in memory. It does not persist across restarts or OOMs. If buffering across backend outages is required, evaluate the exporter's sending queue and persistent storage extensions supported by the exporter.

Place `batch` near the exporter so upstream processors can filter/transform items beforehand. If tail sampling is used, normally place tail sampling before batch so the sampler observes spans by trace and decides before data is split into export batches.

## 8. Exporter Retry: Temporary vs. Permanent Failures

Exporters can encounter network faults or temporary backend unavailability. `retry_on_failure` enables retrying with backoff for a configured duration when supported by the exporter/component.

Illustrative configuration:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s
```

Field meanings:

- `initial_interval`: initial delay before the first retry.
- `max_interval`: maximum wait interval between retries.
- `max_elapsed_time`: total retry time limit for a single send; exact values and semantics depend on the exporter helper version.

Retries help with transient issues such as timeouts, reset connections, or brief backend pauses. Retries do not resolve persistent configuration errors such as wrong endpoints, invalid TLS certificates, rejected authentication, or unsupported payloads. Those require fixing configuration or backend state.

### 8.1. Retries Do Not Guarantee Exactly-Once Delivery

If the Collector cannot tell whether the backend already accepted data before a connection dropped, a retry can create duplicates depending on protocol and backend idempotency. Do not assume exporter retries provide exactly-once delivery. Downstream queries and processing must tolerate potential retries/duplicates per system semantics.

## 9. Sending Queue and Persistent Storage

The sending queue decouples pipeline ingestion from when the exporter sends to the backend. When a backend slows down or becomes temporarily unavailable, the queue buffers batches up to capacity and allows the exporter to retry.

In-memory queue example:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      queue_size: 1000
```

`queue_size` and its exact unit depend on the exporter helper/version; monitor queue utilization rather than sizing purely by record counts. An in-memory queue still loses data if the Collector restarts or OOMs.

If the exporter supports a storage extension, a persistent queue can be configured:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

A persistent queue requires a durable volume, proper write permissions, and sufficient disk capacity. It survives certain restarts, yet is not infinite storage. When disk fills or the queue hits capacity, new data can still be refused or lost per component behavior.

## 10. When the Queue Fills or the Exporter Cannot Send

If a backend stays down longer than the retry window or the queue runs out of capacity, the Collector cannot hold data indefinitely. Final behavior depends on the receiver, exporter helper, queue policy, and source protocol.

Scenarios to distinguish:

| Scenario | Potential behavior | Required action |
|---|---|---|
| Brief backend outage | Exporter retries and queue accumulates | Monitor retries, queue, and recovery time |
| Prolonged backend outage | Queue grows to capacity | Restore backend or expand capacity carefully |
| Queue full | New batches may be refused or dropped per component semantics | Monitor dropped/refused data and reduce source load |
| Wrong endpoint/TLS/auth | Retries repeat while error persists | Fix configuration instead of merely extending retry duration |
| Collector OOM/restart | In-memory batches/queues may be lost | Use memory limiter and persistent queue where appropriate |
| Persistent volume full | Queue cannot write more data | Alert on disk usage and manage storage |

Do not enlarge queues without accounting for ingestion rate, batch size, expected backend outage length, and storage capacity. Larger queues can also lengthen how long data sits inside the Collector before reaching the backend.

## 11. Error Behavior Across Layers

| Layer | Error examples | Impact on data |
|---|---|---|
| Config/startup | Invalid YAML, missing component, bad reference | Collector may fail to start |
| Receiver | Wrong protocol, bad payload, auth/network failure | Requests may be refused before entering pipeline |
| Processor | OTTL error, Kubernetes API error, memory pressure | May skip transform, return upstream error, or refuse data depending on component |
| Filter | Condition matches | Record/span/datapoint is intentionally dropped |
| Batch | Buffering until timeout/size | Data arrives later at backend; buffered in memory |
| Exporter | Timeout, TLS, auth, or backend unavailable | Retries/queues if supported; may eventually drop/refuse |
| Storage queue | Disk full, permissions, or corruption | Cannot guarantee retaining data across failures |

Crucially, determine whether an error occurs before or after the Collector accepts and acknowledges data. A request refused at the receiver can be retried by the client; a batch already queued has a different lifecycle; a record dropped by filter is a deliberate decision.

## 12. Impact of Processors on Traces, Metrics, and Logs

A processor may apply across one or more signals, but filtering/transformation consequences differ:

| Signal | Impact of filtering or modifying data |
|---|---|
| Traces | Dropping spans can leave traces partial; dropping root or error spans breaks latency/error analysis |
| Metrics | Dropping datapoints or editing attributes alters aggregations, time series, and SLO calculations |
| Logs | Dropping log records loses event evidence; altering severity/body changes alerts/queries |

For instance, dropping all spans with `http.route=/health` cuts trace backend load, yet if health checks diagnose readiness failures, filtering removes operational context. Likewise, filtering `ERROR` logs due to high volume can strip incident-response data.

When enriching Resource, ensure the same policy applies to traces, metrics, and logs if dashboards correlate all three signals. Adding a processor to only one pipeline leaves the other signals without that metadata.

## 13. Tail Sampling and Special Ordering

Tail sampling decides whether to keep or drop a trace after the Collector observes its spans. Therefore:

- Place the memory limiter early to protect the Collector.
- Route spans with the same trace ID to the same tail-sampling instance.
- Place tail sampling before batch/export so the sampler collects spans within the wait window.
- Do not split traces across independent gateways without trace-aware routing.

Example relative ordering:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, tail_sampling, batch]
      exporters: [otlp/backend]
```

This shows ordering only; a complete tail sampling setup also needs policies, decision wait, expected new traces per second, and load-balancing architecture. If the SDK head sampler already dropped a trace prior to sending, the Collector tail sampler cannot restore those spans.

## 14. Observing the Collector Itself

To pinpoint where data is stalled or dropped, monitor Collector internal telemetry and component logs. Metric names vary by version and component, yet track these signal groups:

- Telemetry accepted and refused by receivers.
- Data dropped or failed by processors.
- Exporter send failures, retries, and successful batch sends.
- Sending queue size, capacity, and enqueue failures.
- Collector memory, CPU, and OOM/restart events.
- Pipeline processing time and export latency.
- Kubernetes API, metadata detection, or OTTL evaluation errors.

`health_check` checks the Collector process, but a healthy endpoint does not prove every exporter is delivering data successfully. Combine health checks, internal metrics, component logs, and backend verification.

## 15. Balanced Pipeline Example for Java/Spring Boot Applications

The example below places memory limiter first, enriches metadata, filters health-check spans, batches, and exports via retry/queue:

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

  resource/service:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert

  filter/drop-health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'

  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s
    sending_queue:
      enabled: true
      queue_size: 1000

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/service, filter/drop-health, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, resource/service, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, resource/service, batch]
      exporters: [otlp/backend]
```

This example only shows how components wire together. Verify exporter/backend TLS, authentication, filter OTTL, component availability, and memory/queue limits for your Collector version and deployment. The filter applies only to traces; metrics and logs are unaffected by that condition. `resource/service` applies across all three signals to keep environment metadata consistent.

## 16. Testing Error Behavior

Before production deployment, test cases that can alter or lose telemetry:

1. Send normal traces/metrics/logs and confirm delivery to the backend.
2. Send records missing attributes referenced by OTTL conditions; confirm `error_mode` behaves as intended.
3. Send data matching filters; confirm only intended record types are dropped.
4. Increase load in staging to verify memory limiter and backpressure.
5. Temporarily disconnect the backend briefly; confirm retries and queues operate.
6. Extend the backend outage near queue capacity; observe refused/dropped data.
7. Restart the Collector to test in-memory batches and persistent queues if configured.
8. Check post-recovery data for duplicates or gaps.
9. Verify traces, metrics, and logs share consistent Resource attributes.
10. Document alert thresholds for memory, queue utilization, exporter errors, and dropped data.

Do not intentionally trigger OOM or fill disks in production to test. Use staging or a bounded, recoverable test environment.

## 17. Common Errors and Remedies

| Symptom | Possible cause | Remediation |
|---|---|---|
| Filter fails to match though attribute appears in backend | Filter ran before enrichment processor or used wrong OTTL context | Check processor order and context |
| More data dropped than expected | Filter condition too broad or OR semantics | Test each clause with sample data |
| OTTL errors without alerts | `error_mode: silent` or log level | Monitor metrics and test error cases |
| Collector refuses telemetry under load | Memory limiter reached threshold | Check memory, batches, queues, and receiver backpressure |
| Slow backend inflates queue | Export throughput lower than ingestion rate | Restore/scale backend or tune capacity carefully |
| Full queue causes data loss | Prolonged backend outage or undersized queue | Configure persistent queue and alert on queue capacity |
| Retries fail to clear errors | Wrong endpoint, TLS, auth, or payload | Fix root cause instead of raising retry window |
| Batch delays data delivery | Timeout or batch size too large | Adjust for latency requirements and traffic |
| Traces miss spans after tail sampling | Spans of same trace routed to different instances | Use trace-aware routing and check decision wait |
| Traces have metadata while logs/metrics lack it | Processor wired into only one pipeline | Attach processor to all required signal pipelines |

## 18. Design and Operations Workflow

1. Map the data flow for each signal from receiver to exporter.
2. Place `memory_limiter` early in every pipeline.
3. Order enrichment ahead of transform/filter if downstream steps need that metadata.
4. Filter data only under clear policy and test its impact.
5. Choose `error_mode` according to how the system should react to OTTL errors.
6. Place `batch` near exporters and tune timeout/size to traffic.
7. Configure exporter retries and sending queues based on backend capacity and expected outage duration.
8. Use persistent storage if queues must survive restarts and the exporter supports it.
9. Monitor receiver refusals, processor errors/drops, exporter failures, queues, and memory.
10. Test transient errors, config errors, full queues, and restarts in staging.
11. Confirm impact on completeness of traces, metrics, and logs prior to broad rollout.

## 19. Key Takeaways

- Processors run in the exact order listed in each signal pipeline; each signal requires its own configuration.
- `memory_limiter` generally sits first in a pipeline to control memory and trigger backpressure.
- Enrichment must precede filter/transform when conditions rely on newly added metadata.
- Filter matches represent deliberate data drops; assess impacts on SLOs, auditing, and incident investigation.
- OTTL `error_mode` controls expression error handling; `ignore` does not mean dropping the record.
- `batch` buffers data temporarily in memory; `send_batch_size` is a trigger threshold, whereas `send_batch_max_size` sets the upper bound when configured.
- Exporter retries and sending queues tolerate brief backend outages but do not guarantee exactly-once delivery or infinite retention.
- Full queues, full disks, OOMs, or exhausted retries can still lead to refused/lost telemetry.
- Tail sampling requires trace-aware routing and typically precedes batching.
- Monitor the Collector internally and test failure modes in staging to see which layer drops or blocks data.
