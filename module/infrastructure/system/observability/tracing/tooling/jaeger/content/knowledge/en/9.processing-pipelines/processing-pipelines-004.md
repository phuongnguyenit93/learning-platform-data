# Memory Limiter and Backpressure Mechanisms Under Memory Pressure

Jaeger v2 ingests traces through a pipeline based on the OpenTelemetry Collector. During traffic spikes, traces with many spans, or slow storage responses, the Collector must hold data in memory longer. If data volume continues to climb, the process can exceed the container memory limit, be terminated by the operating system, or drop spans. The `memory_limiter` processor protects the Collector by monitoring memory usage and temporarily refusing data as the process approaches configured thresholds.

This mechanism creates backpressure: instead of accepting data beyond its processing capacity, the Collector returns a retryable error to the upstream sender. If the sender supports retries and has an adequate queue, data can be resent once memory drops. If the transport lacks retry support or the sender's queue also fills up, spans can still be lost. Therefore, `memory_limiter` is part of a protection and load-shedding strategy, not a durable buffer.

## 1. Why Does the Collector Need Memory Limits?

A trace can consist of many spans across multiple services. The Collector receives OTLP batches, passes them through processors, and exports them to Jaeger storage. Under normal conditions, data flows through quickly and memory is continuously freed. Whenever a link in the chain becomes slower than the input rate, data starts accumulating.

Situations that commonly drive up memory usage:

- Sudden trace volume surges caused by traffic spikes or large retry storms.
- Slow, disconnected, or write-rejecting storage causing the exporter to retain data for retries.
- Tail sampling holding many traces in memory while waiting for spans to arrive and reach a decision.
- Oversized batches or long timeouts keeping data in the pipeline longer.
- Spans containing many attributes, events, or stack traces increasing the size of each record.
- The Collector handling many concurrent connections or running too many active pipelines/components.

Without appropriate limits, Collector memory consumption can grow until the container is OOMKilled. When a process terminates abruptly, data residing only in memory can be lost; the Collector also has to restart and re-establish upstream/downstream connections.

## 2. How Does the Memory Limiter Work?

The memory limiter is an OpenTelemetry Collector processor. It periodically checks process memory usage and compares it against configured thresholds. When memory exceeds the soft limit, the processor can refuse new data with a non-permanent error to create backpressure. When pressure crosses the hard limit, the processor can trigger garbage collection and continue refusing data if memory stays high.

Two common parameters:

- `limit_mib`: the maximum memory threshold used by the processor as the hard limit.
- `spike_limit_mib`: the headroom separating the soft limit from the hard limit.

The soft limit is conceptually calculated as:

```text
soft_limit = limit_mib - spike_limit_mib
hard_limit = limit_mib
```

For example, if `limit_mib` is 1536 MiB and `spike_limit_mib` is 256 MiB, the soft limit is 1280 MiB. When memory crosses the soft limit, the processor starts exerting backpressure; the headroom gives the Collector time to react before hitting the hard limit.

Other important parameters:

| Parameter | Meaning | Consideration |
|---|---|---|
| `check_interval` | Memory check interval | Shorter intervals react faster but perform checks more frequently |
| `limit_mib` | Absolute memory limit | Set below the container limit to leave room for runtime and native memory |
| `spike_limit_mib` | Headroom between soft and hard limits | Choose based on memory volatility and load growth rate |
| `limit_percentage` | Limit as a percentage of total available memory | Useful when the environment's memory limit is accurately detected |
| `spike_limit_percentage` | Headroom as a percentage | Used with percentage mode according to the version's schema |

Do not configure absolute and percentage variants simultaneously if the component version specifies they are mutually exclusive. Verify the `memory_limiter` schema in your exact Collector/Jaeger v2 distribution before deploying.

## 3. Placing `memory_limiter` at the Start of the Pipeline

The memory limiter is usually placed as the first processor to protect downstream steps. When this processor refuses data, the Collector avoids allocating additional memory for batch, transform, tail sampling, or exporters.

Configuration example:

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
    limit_mib: 1536
    spike_limit_mib: 256

  batch:
    timeout: 1s
    send_batch_size: 512

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

This is an example of ordering and parameters, not a complete Jaeger v2 configuration. The exporter and storage extension must be declared for the actual backend; the build must contain the corresponding receiver, processor, and exporter.

Do not place `batch` or memory-consuming processors before `memory_limiter` if the goal is to protect the entire pipeline. Order in the `processors` list determines execution order; declaring `memory_limiter` at the top of the YAML `processors` block while referencing it after `batch` in the pipeline will not produce the desired execution order.

## 4. How Does Backpressure Propagate Upstream to the Sender?

The memory limiter does not directly throttle request rates in the application. It refuses data at the Collector with a retryable error; upstream layers decide whether to retry, buffer in a queue, or drop data.

Overview flow:

```mermaid
flowchart LR
    A[Application and SDK] --> B[OTLP receiver]
    B --> C[Memory limiter]
    C -->|Sufficient memory| D[Next processor]
    C -->|Exceeds soft limit| E[Temporary refusal]
    E --> F[Sender receives error]
    F --> G{Retries and queue?}
    G -->|Yes| H[Wait backoff then resend]
    H --> B
    G -->|No or queue full| I[Risk of span loss]
    D --> J[Storage exporter]
```

With OTLP/gRPC or OTLP/HTTP, the receiver can return an error status so the client knows the request was not processed as expected. The SDK exporter can retry errors classified as retryable according to its policy and limits. When the Collector receives traces from another Collector, the upstream exporter/queue can also retry if configured and supported by the components.

Three scenarios must be distinguished:

1. **Retry succeeds:** the sender holds the batch, waits through backoff, and resends once the Collector can accept data.
2. **Prolonged retries:** the sender keeps data in its queue; the queue can grow to its limit and create memory pressure on the sender side.
3. **Unable to retry:** the protocol or client lacks a mechanism to retain data; refused requests can result in lost spans.

UDP lacks transport-level acknowledgments and retries, so you cannot rely on `memory_limiter` to create reliable backpressure for UDP senders. For streams requiring high durability, prefer OTLP/HTTP or OTLP/gRPC through a Collector with proper retry and queue settings.

## 5. Choosing Thresholds Based on Container Memory Limits

In Kubernetes, the container memory limit is the final boundary. If `memory_limiter` is set equal to or higher than the container limit, the process may be OOMKilled before the processor has a chance to refuse data. Leave headroom for heap/runtime, goroutines, network buffers, native libraries, and other components.

For example, a container with a 2 GiB memory limit does not mean `limit_mib` should be set to 2048. Start with a lower threshold, then measure actual memory usage under normal and peak load to tune it. Exact margins depend on Go runtime settings, batch sizes, traces retained by tail sampling, and exporter queues.

A threshold-selection process:

1. Identify the Pod or container memory requests/limits.
2. Measure memory usage under normal load and elevated load.
3. Estimate memory overhead for the runtime, native allocations, networking, and non-pipeline components.
4. Set `limit_mib` below the container limit with sufficient headroom.
5. Choose `spike_limit_mib` so the soft limit triggers early enough before hitting the hard limit.
6. Monitor refused spans, memory usage, GC, queues, and OOM events during load tests.
7. Tune based on measured numbers rather than sticking to a single default value.

If the Collector runs in an environment without clear memory limits, configuring in absolute MiB can be more predictable. If using percentages, verify that the runtime and container memory limit are detected accurately.

## 6. Combining `memory_limiter` with Batch and Tail Sampling

Different processors have different memory profiles:

- Batch holds data until reaching its size threshold or timeout.
- Tail sampling keeps spans for many traces during the decision wait window.
- Transform and attributes processors can allocate copies or alter data size depending on operations.
- Exporter queues can hold data when storage is slow or unavailable.

Therefore, `memory_limiter` generally comes first, ahead of processors that can increase memory usage. Example pipeline with tail sampling:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 256

  tail_sampling:
    decision_wait: 10s
    num_traces: 30000
    expected_new_traces_per_sec: 500
    policies:
      - name: retain-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

  batch:
    timeout: 1s
    send_batch_size: 512

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
```

These values are illustrative. Tail sampling needs enough memory to hold traces during `decision_wait`; if the limit is too low, `memory_limiter` may refuse data before the sampler collects enough spans. Increasing `num_traces` or `decision_wait` requires recalculating the memory budget. When deploying multiple replicas, routing spans of the same trace to the same sampler remains essential.

The memory limiter protects the process, but it is not a substitute for tail sampling capacity planning. If the system repeatedly hits the threshold, reduce concurrent tracked traces, shorten the wait time if appropriate, distribute load, or add resources.

## 7. Memory Limiter Is Not a Persistent Queue

The memory limiter only controls accepting and processing data under memory pressure. It does not persist spans to disk and does not guarantee rejected data will automatically return. Durability depends on upstream senders and queues ahead of the Collector.

Additional safeguards:

- Configure retry/backoff in the SDK or exporter where supported by components.
- Use a bounded sending queue to absorb short downstream disruptions at the exporter.
- Consider a persistent queue backed by file storage if data must survive restarts and the exporter/distribution supports it.
- Use Kafka as a buffering tier when decoupling producers and consumers, paired with appropriate retention and replication.
- Monitor queue utilization and retry duration to prevent sustained queue saturation.
- Test behavior when the Collector stops, storage loses connectivity, and queues reach capacity.

Not every Jaeger v2 exporter offers identical queue or persistent storage capabilities. Verify the specific component before relying on an option. Disk-backed queues also require storage capacity, write permissions, cleanup policies, and filesystem monitoring.

## 8. Responding to Memory Pressure in Kubernetes

When the Collector runs in Kubernetes, `memory_limiter` and container limits must be configured together. For example, a deployment might specify resource requests/limits:

```yaml
resources:
  requests:
    cpu: 500m
    memory: 1Gi
  limits:
    cpu: "2"
    memory: 2Gi
```

These are only resource examples, not defaults for every workload. The processor limit must stay below the container memory limit to preserve headroom.

In operations, monitor:

- Container working set and RSS.
- Count of times the memory limiter refuses data or reports memory pressure.
- GC frequency and pause durations.
- Queue size, queue utilization, and exporter retries.
- Accepted/refused/dropped span counts.
- Pod restart counts and OOMKilled events.
- Storage write latency and error rates.

If one Pod repeatedly hits the memory limit while other Pods sit idle, check load distribution and routing. With tail sampling, scaling replicas without Trace ID routing can split a single trace across samplers. For stateless pipelines, scaling replicas generally increases ingest capacity, provided load balancing and storage capacity are verified.

HPA based on CPU or memory can help scale the Collector, but scaling out does not instantaneously absorb a sudden spike and will not fix bottlenecked storage. Combine signals such as queue/lag, throughput, and export errors when the platform supports custom metrics.

## 9. Diagnosing When `memory_limiter` Refuses Traces

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Collector reports memory limit exceeded | Soft/hard limits too low or traffic increased | Check memory limit, spike limit, working set, and span rate |
| Refused spans increase | Processor refusing data under high memory | Check upstream retries, queues, and Collector capacity |
| SDK reports export timeout or retry | Collector overloaded or network congested | Compare exporter logs, receiver errors, backoff, and queues |
| Pod OOMKilled despite limiter enabled | Limiter threshold above container limit or spike grew too fast | Lower `limit_mib`, increase headroom, and measure memory spikes |
| Tail sampling drops traces or misses spans | Sampler holds too many traces, late spans, or refused spans | Check `num_traces`, `decision_wait`, routing, and refused spans |
| Queue fills when storage is slow | Export rate lower than ingest rate | Check storage latency, queue capacity, retries, and throughput |
| Traces vanish on Collector restart | Data held only in memory or non-persistent queue | Consider persistent queue/Kafka and test recovery |
| Memory grows steadily over time | Load exceeds capacity, growing queue, or long-lived state in components | Inspect queue trends, tail sampling, batch, and exporter |

Investigation workflow:

1. Identify which Pod/instance crossed the threshold and when it started.
2. Compare working set/RSS against `limit_mib`, `spike_limit_mib`, and container memory limit.
3. Inspect `memory_limiter` logs and accepted/refused spans metrics.
4. Determine which processor holds the most data: tail sampling, batch, transform, or queue.
5. Inspect storage latency and exporter retries to find downstream bottlenecks.
6. Verify whether senders retry; confirm whether queues are full or timing out.
7. Adjust one parameter at a time and re-run load tests to measure the effect.

## 10. Controlled Backpressure Testing

Before rolling out configuration to production, test in an environment with similar resource limits:

1. Send traces at normal rate and record baseline memory.
2. Gradually increase request/span rate to observe when the memory limiter begins refusing data.
3. Slow down or pause the storage exporter to simulate downstream pressure.
4. Confirm the sender receives a retryable error and resends once the Collector recovers.
5. Fill the queue under controlled conditions to verify behavior at capacity.
6. Restart the Collector to verify which data survives.
7. Reconcile counts of sent, accepted, refused, retried, and Jaeger-visible spans.

Do not test by generating unbounded load in production. Use dedicated test trace IDs to measure span counts and avoid mixing test data with live traffic.

## 11. Best Practices

- Place `memory_limiter` at the start of every traces pipeline requiring protection.
- Set `limit_mib` below the container memory limit, leaving headroom for runtime/native memory.
- Choose `spike_limit_mib` large enough for the Collector to react before being OOMKilled.
- Monitor refused spans, memory usage, GC, queues, exporter retries, and OOM events.
- Configure retry/backoff upstream and understand SDK/receiver limits.
- Use a persistent queue or Kafka when durable buffering is needed; do not treat `memory_limiter` as data storage.
- Budget memory separately for tail sampling based on concurrent traces and `decision_wait`.
- Size batches reasonably; avoid oversized batches that inflate memory and slow exports.
- Scale the Collector according to actual throughput and bottlenecks; ensure storage has sufficient capacity.
- Test storage outages, restarts, full queues, and burst traffic before broad deployment.
- Verify field names and capabilities of `memory_limiter` for your specific Collector/Jaeger v2 version.

## 12. Summary

The memory limiter protects the Jaeger v2 Collector from exceeding available memory by monitoring memory usage and temporarily refusing data above thresholds. `limit_mib` sets the hard limit; `spike_limit_mib` creates headroom and defines the soft limit. Placing the processor at the beginning of the pipeline shields downstream processing steps.

When data is refused, it is only preserved if the sender implements retries and has adequate queue capacity. Thus, backpressure must be designed end-to-end from upstream SDKs/Collectors through Jaeger v2; the memory limiter is not a persistent queue. In Kubernetes, keep thresholds below the container memory limit, monitor refused spans/queues/OOMs, and test under slow storage or Collector restarts.
