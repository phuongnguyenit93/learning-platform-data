# memory_limiter and Memory Pressure Control

OpenTelemetry Collector receives traces, metrics, and logs from multiple applications, processes them through processors, and sends them to backends. When traffic spikes suddenly, an exporter is slow, batches are large, or a backend is temporarily unavailable, data can accumulate in the Collector's memory. If the process continues receiving data faster than it can process and export it, memory can grow up to the container or host limit, causing the Collector to be terminated by the operating system.

The `memory_limiter` processor helps control this situation by monitoring memory usage and creating backpressure when thresholds are exceeded. It can temporarily refuse new data to slow down ingestion while triggering garbage collection when memory hits the hard limit. This is a resource-protection mechanism inside the pipeline; it is not a durable queue and does not guarantee that all telemetry will be retained when the Collector is overloaded.

## Why Does the Collector Need a Memory Limiter?

The Collector can consume memory from many sources:

- The batch processor holds spans, metric data points, or log records before sending.
- The exporter queue accumulates data when the backend is slow or disconnected.
- Stateful processors, such as data requiring aggregation or tail sampling.
- Connectors that convert or generate new signals from incoming data.
- Attributes, events, log bodies, and large payloads that increase the size of each record.
- Multiple pipelines or multiple tenants generating load concurrently on a single process.

A short burst can cause memory to rise faster than average. If the Collector relies solely on default garbage collection without limiting ingestion, it can still accept additional data while queues and processors are occupying memory. `memory_limiter` sets a threshold so the Collector proactively reduces data ingestion before the process exceeds safe limits.

## Soft Limit and Hard Limit Mechanisms

`memory_limiter` uses two main thresholds:

- **Hard limit (`limit_mib`):** the maximum memory threshold that the processor uses as a protective ceiling.
- **Spike buffer (`spike_limit_mib`):** a reserve buffer reserved for rapid memory increases between two checks.

The soft limit is calculated as:

\[
\text{soft limit} = \text{limit\_mib} - \text{spike\_limit\_mib}
\]

For example, if `limit_mib` is 1,500 MiB and `spike_limit_mib` is 300 MiB, the soft limit is 1,200 MiB.

```text
0 MiB --------------------- 1.200 MiB --------------------- 1.500 MiB
      Normal operation             Soft limit                    Hard limit
                                   Start refusing data           GC trigger threshold
```

When memory exceeds the soft limit, the processor starts refusing new data and returning temporary errors so receivers can propagate backpressure upstream. When memory exceeds the hard limit, the processor requests the runtime to perform garbage collection to reclaim releasable memory. Because checks happen periodically, memory can still rise past thresholds between two checks; the spike buffer provides a safety margin for this situation.

The soft limit does not mean already-received data is automatically deleted. It controls accepting additional data. Nor is the hard limit a hard boundary enforced by the operating system; the Collector still needs enough headroom to handle bursts and other memory overhead.

## Configuring memory_limiter in the Collector

The example below uses a 1,500 MiB limit, reserves 300 MiB as a spike buffer, and checks every second:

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
    limit_mib: 1500
    spike_limit_mib: 300
  batch:
    send_batch_size: 1024
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
```

In each pipeline, `memory_limiter` is placed before `batch`. When the Collector starts becoming overloaded, the limiter can refuse data before the batch processor holds even more records in memory. The debug exporter is only suitable for testing configuration; production requires replacing it with an exporter to an appropriate backend.

The values 1,500/300 MiB are only examples. They are not defaults and do not fit every Collector. Choose them based on the container memory limit, actual usage, number of pipelines, payload size, and volume of data to process.

## Why Should memory_limiter Be the First Processor?

Placing `memory_limiter` at the start of the processor list in each pipeline checks memory pressure before data passes through processors that may retain or duplicate data. For example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  attributes/sanitize:
    actions:
      - key: user.email
        action: delete
  batch:
    send_batch_size: 1024
    timeout: 5s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/sanitize, batch]
      exporters: [otlp]
```

Processors execute in the order declared. In the example above, the limiter checks first, then the attributes processor removes sensitive fields, and batch groups the data. If batch is placed before the limiter, batch can hold additional data in memory before the limiter checks.

Not every processor increases memory equally. Even so, placing the limiter first is a safe operational rule to restrict the amount of data entering deeper into the pipeline when the Collector is already under pressure.

## Choosing check_interval and the Spike Buffer

`check_interval` determines how frequently the processor checks memory usage. A short check interval detects pressure faster but increases the number of checks; an overly long interval allows the Collector to accept much more data before reacting.

`spike_limit_mib` reserves room for fluctuations between two checks. If the buffer is too small, a burst can push memory past the hard limit before the next check. If the buffer is too large, the soft limit will be significantly lower and the Collector may refuse data prematurely.

Tune both parameters by observing:

- Ingestion rate per second and average size per record.
- Time it takes the exporter to complete a batch.
- Memory fluctuations during bursts.
- Time needed for the Collector to recover after a slow backend.
- Percentage of data refused when the limiter triggers.

Do not set an extremely small `check_interval` just to react faster without metrics proving it is necessary. Balance reaction speed against check overhead and runtime memory characteristics.

## Sizing Against Container Limits

When running the Collector in Kubernetes or Docker, the container memory limit should be treated as the final safety boundary. `limit_mib` should be lower than the container limit to leave room for the runtime, stacks, native memory, exporters, queues, the OS, and sudden spikes.

Example of a container with a 2 GiB memory limit:

| Component | Illustrative budget |
| --- | ---: |
| Container limit | 2,048 MiB |
| Hard limit for memory_limiter | 1,500 MiB |
| Spike buffer | 300 MiB |
| Soft limit | 1,200 MiB |
| Remaining headroom to container limit | 548 MiB |

These numbers only illustrate the calculation, not a default recommendation. If the Collector runs multiple stateful processors, has a large exporter queue, or processes large payloads, measure memory usage under representative load and adjust accordingly. If the container has sidecars or other agents sharing the same cgroup, account for the memory they consume as well.

Do not set `limit_mib` equal to the container's memory limit. When the limiter reacts, the runtime still needs memory to process existing batches, build error responses, write logs, and run garbage collection. Without headroom, the OS may kill the Collector before the limiter has time to relieve pressure.

## Using Percentage-Based Limits

Some versions of `memory_limiter` support ratio-based configuration such as `limit_percentage` and `spike_limit_percentage`, alongside absolute MiB values. Percentage-based configuration is useful when the same manifest runs across multiple machine/container sizes, though you need to understand how the Collector version determines total memory as the calculation baseline.

Illustrative percentage configuration example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15
```

Do not mix MiB and percentage modes arbitrarily. Check the documentation for the exact Collector version for precedence rules, container-environment calculation behavior, and supported limits. If you need a predictable absolute budget, `limit_mib` together with `spike_limit_mib` is usually easier to verify.

## How Does Backpressure Work?

When the soft limit is exceeded, `memory_limiter` refuses new data with a non-permanent error. The receiver can propagate this error back to the client or upstream component so the sender slows down or retries later. This is backpressure: pressure on the Collector side is pushed back toward the data source.

```mermaid
sequenceDiagram
    participant A as Application / Upstream
    participant R as OTLP Receiver
    participant M as memory_limiter
    participant E as Exporter
    A->>R: Export telemetry
    R->>M: Process batch
    M-->>R: Refuse temporarily (soft limit)
    R-->>A: Retryable error / backpressure
    Note over A: Wait and retry per exporter policy
    A->>R: Resend after backoff
    M->>E: Accept when memory drops
```

With an OTLP exporter, temporary errors can trigger retries according to protocol rules and exporter configuration. However, retry capability also depends on the receiver, client, and sender. Not every receiver can instruct upstream to retry in the same way.

`memory_limiter` does not persist refused data to a durable queue. If upstream does not retry, exhausts its retry window, or already drops data at an earlier layer, telemetry can be lost. Therefore, the limiter protects the Collector by reducing ingestion; it is not a delivery guarantee mechanism.

## Distinguishing memory_limiter from batch and Exporter Queue

The three components solve three different problems:

| Component | Goal | Under pressure |
| --- | --- | --- |
| `memory_limiter` | Limit Collector memory and create backpressure. | Temporarily refuses new data when exceeding the soft limit. |
| `batch` processor | Group data for more efficient exporting. | Holds data in memory until the batch meets send conditions. |
| Exporter sending queue | Decouple ingestion from backend speed and hold data awaiting export. | Queue grows; when full, data may be refused or dropped depending on configuration. |

Batch is not a memory limiter. Increasing batch size can reduce export requests but can also increase memory holding data. The exporter queue can help absorb a slow backend, but a larger queue also consumes more memory. `memory_limiter` protects the overall process by refusing data when memory is already high.

Do not increase batch size, exporter queue, and memory limit simultaneously without measuring. These changes can compound and cause memory to grow faster than expected.

## Monitoring Memory Pressure and Refused Data

The Collector provides internal telemetry to observe process and pipeline state. Depending on the version/distribution, metrics can reflect:

- Process memory and heap/runtime allocation.
- Number of spans, metric data points, and log records accepted or refused by receivers.
- Amount of data refused by processors.
- Exporter queue size and capacity.
- Number of export failures or dropped data items.
- CPU, garbage collection, and processing time.

Internal metric names and stability status can change across Collector versions and feature gates. Check the actual telemetry exposed by the running binary instead of hard-coding dashboards to metric names from another release.

When the limiter frequently refuses data, inspect memory usage, accepted/refused rates, exporter queue, and backend latency together. If memory rises while the exporter queue grows, the cause may be a slow backend. If memory rises even when the queue is small, check stateful processors, large payloads, cardinality, or the number of pipelines.

## Combining memory_limiter with Other Processors

A production pipeline typically places the limiter before other processors, followed by batch and export:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 3000
    spike_limit_mib: 600
  attributes/drop_sensitive:
    actions:
      - key: user.email
        action: delete
  batch:
    send_batch_size: 2048
    timeout: 5s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/drop_sensitive, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, attributes/drop_sensitive, batch]
      exporters: [otlp]
```

In the example, the limiter applies to all three signals. The attributes processor removes sensitive fields from traces and logs before batching; metrics pass through the limiter and batch. The 3,000/600 MiB values only illustrate a process with a larger memory budget than the previous example.

If the pipeline uses tail sampling, spanmetrics, or stateful connectors, factor the memory of those components into the budget. In particular, tail sampling holds spans for a period of time to make decisions, so memory pressure can grow with the number of traces waiting for sufficient data.

## Limitations and Things to Avoid

- Do not treat `memory_limiter` as a substitute for proper Collector sizing.
- Do not set the hard limit right up against the container limit.
- Do not place the limiter after batch or high-state processors if avoidable.
- Do not increase queues indefinitely to mask a slow backend.
- Do not assume refused data will definitely be resent.
- Do not look only at RSS or heap; examine queue, processors, and ingest load together.
- Do not reuse a fixed set of values across all environments without checking actual memory limits.
- Do not rely on garbage collection as the only way to handle memory leaks or unbounded state growth.

If memory usage grows continuously even when ingestion is throttled, investigate stateful components, memory leaks, cardinality configuration, or unreleased queues. `memory_limiter` helps protect the process, but it cannot fix the root cause of unbounded memory consumption.

## Testing Memory Pressure

Test in staging under representative load with resource limits similar to production:

1. Set the container memory limit and configure `limit_mib` below that level.
2. Send telemetry at normal rates to establish baseline memory.
3. Increase ingestion rate or slow down the backend to create memory pressure.
4. Observe when the soft limit is exceeded and how much data is refused.
5. Confirm upstream OTLP exporters receive temporary errors and retry per policy.
6. Restore the backend or reduce load; verify memory and queues drop back down.
7. Test short bursts to evaluate the spike buffer and check interval.
8. Verify the Collector is not OOMKilled and pipelines recover once pressure subsides.

Do not try to trigger OOM directly in production. In staging, apply controlled limits and load; record memory usage, accepted/refused data, exporter queue, and recovery time to tune the configuration.

## Diagnosing Common Scenarios

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Collector gets OOMKilled despite having a limiter | `limit_mib` too close to container limit, spike buffer too small, or check interval too long. | Lower hard limit, increase headroom, and adjust check interval. |
| Refused telemetry rises continuously | Ingestion rate exceeds processing/export capacity or limiter is set too low. | Check backend latency, queues, processor state, and sizing. |
| Memory rises alongside exporter queue | Slow backend or prolonged exporter retries. | Check backend, retry, and queue capacity; consider scaling exporter/backend. |
| Memory rises despite low queue | Stateful processor, large payloads, cardinality, or leak. | Check tail sampling, connectors, attributes, and memory profile. |
| Upstream does not retry on refusal | Client/receiver lacks support or retry policy is unsuitable. | Check OTLP responses, retry configuration, and upstream buffering capability. |
| Frequent GC but memory does not drop | Live data remains large or state holds references. | Reduce ingest/state, adjust pipeline, and investigate reference-holding components. |

## Deployment Checklist

- Place `memory_limiter` as the first processor in each pipeline to protect.
- Choose a hard limit below the container memory limit and leave headroom for runtime/OS.
- Calculate the soft limit as hard limit minus spike buffer.
- Choose `check_interval` according to memory fluctuation speed and ingestion load.
- Configure the limiter for traces, metrics, and logs as needed.
- Place batch after the limiter; size batch and exporter queue with the memory budget in mind.
- Verify backpressure and retries upstream; do not assume the limiter stores data durably.
- Monitor memory, refused data, queue size, export failures, and OOM events.
- Test bursts, slow backends, recovery, and shutdown in staging.
- Re-verify configuration against the Collector version and actual container limits.

`memory_limiter` is an important protective layer for OpenTelemetry Collector when telemetry traffic fluctuates or backends process slowly. Place it at the start of the pipeline, choose hard/soft limits with headroom suited to the container, combine batch and exporter queues in a controlled manner, and monitor refused data alongside memory usage. This mechanism helps the Collector apply backpressure before the process runs out of memory, though ultimate reliability still depends on upstream retry/buffering capabilities and how the system handles refused data.
