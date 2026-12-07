# Exporter Sending Queue in the Collector

The OpenTelemetry Collector often receives telemetry faster or slower over time; the destination backend can also be slow, rate-limited, or temporarily disconnected. If an exporter sends synchronously without an appropriate queue, a brief backend issue can stall the pipeline or cause data to be rejected. The exporter's **sending queue** creates a buffer between the processing pipeline and outbound sends, helping the Collector absorb bursts and hold requests awaiting retry.

A queue does not make the backend faster on its own, nor does it guarantee durable storage. An in-memory queue can lose data when the Collector restarts or is OOMKilled. If data needs to survive restarts, the queue can be configured to use a storage extension such as `file_storage`, paired with a persistent volume and disk usage monitoring. Ultimate reliability depends on queue capacity, retry policy, storage, shutdown handling, and backend recovery.

## Where Does the Sending Queue Sit in the Pipeline?

In the Collector, an exporter receives data after the pipeline's processors and sends it to the backend. For exporters supporting the exporter-helper sending queue, data is placed into the queue before workers perform the export:

```mermaid
flowchart LR
    A[OTLP Receiver] --> B[Processors]
    B --> C[Exporter sending queue]
    C --> D[Export consumers]
    D --> E[Backend]
    E -. transient failure .-> D
    D -. retry with backoff .-> E
```

The queue belongs to each exporter's configuration. It sits after the pipeline's receiver and processors, and before network sends to the backend. If a pipeline has multiple exporters, each exporter can have its own queue, retries, and storage. For example, traces may be sent to a tracing backend via one exporter while metrics are sent to a metrics backend via another; the two queues do not automatically share capacity.

The sending queue can help:

- Absorb short bursts when ingest rate temporarily exceeds export rate.
- Hold requests waiting for worker sends.
- Allow retrying transient errors without forcing the pipeline to immediately recreate data.
- Decouple processing speed inside the Collector from backend acceptance speed within queue limits.
- Use a storage extension to persist the queue across some restarts if configured and backed by suitable storage.

The queue does not replace `memory_limiter`, the `batch` processor, or the retry policy. These components solve different problems and must be sized together.

## Configuring Sending Queue and Retry

Example configuration of an OTLP exporter with an in-memory queue and retries for transient errors:

```yaml
exporters:
  otlp/traces:
    endpoint: traces-backend:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 1000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
```

`queue_size` is the number of request slots the exporter queue can hold, not the number of spans, metric data points, or log records. One request can contain a batch of many telemetry items; therefore, actual memory consumption also depends on batch size and payload. `num_consumers` controls how many concurrent workers pull requests from the queue to export. Increasing consumers can boost throughput, but also increases concurrent load on the backend and resource consumption.

Values in the example are only starting points for testing. `queue_size: 1000` does not mean the queue always uses a fixed amount of memory; 1,000 small requests and 1,000 large requests can have very different footprints.

`retry_on_failure` controls retries for transient errors. `initial_interval` is the initial wait time, `max_interval` caps the wait between retries, and `max_elapsed_time` caps total retry duration. Check the documentation for your running exporter and Collector version because not every exporter uses the same exporter-helper or supports all options.

## In-Memory Queue vs. Persistent Queue

### In-Memory Queue

If `sending_queue.storage` is not configured, the queue typically resides in the Collector process's memory. This is simple and low-latency, but pending data can be lost if the process restarts, crashes, or is OOMKilled.

An in-memory queue is suitable when:

- Expected backend outages are short and losing some telemetry is acceptable.
- The Collector can be restarted without needing to preserve the queue across startups.
- You want a simple setup without managing volumes and disk space.
- Other telemetry sources or sampling/aggregation capabilities exist to control load.

### Persistent Queue with file_storage

To preserve the queue across restarts, an exporter can use a storage extension such as `file_storage`. The extension writes queue data to the filesystem; the storage directory must exist, be writable, and should be mounted on a persistent volume when running in containers/Kubernetes.

```yaml
extensions:
  file_storage/queue:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/traces:
    endpoint: traces-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage/queue
      queue_size: 10000
      num_consumers: 10
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage/queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
```

The exporter references the exact extension ID under `sending_queue.storage`; the extension must also be enabled under `service.extensions`. If the Collector runs in a container, `/var/lib/otelcol/queue` must be mounted on a durable volume. If the directory only sits on the container's ephemeral filesystem, the queue can still be lost when the pod is replaced.

A persistent queue reduces data loss risk during process restarts, but it is not an absolute guarantee. Disk corruption, out-of-space errors, wrong file permissions, detached volumes, filesystem errors, or incompatible queue data after upgrades can still break recovery. Maintain appropriate backup/retention, monitor disk usage, and test recovery procedures in staging.

## Distinguishing Queue, Retry, and Batch

These three mechanisms often work together but serve different purposes:

| Mechanism | Role | What it does not solve |
| --- | --- | --- |
| Batch processor | Groups telemetry into larger requests before export. | Does not persist data across restarts and does not retry backend failures on its own. |
| Sending queue | Holds requests waiting for exporter consumers to process. | Does not fix backend errors and does not guarantee survival if the queue is RAM-only. |
| Retry on failure | Retries requests on transient errors. | Does not help indefinitely if the queue fills up or retry time expires. |
| Persistent storage | Saves queue to disk so it can recover after restart. | Does not guarantee exactly-once or protect against all storage failures. |

A typical pipeline uses `memory_limiter` early to bound memory, `batch` to group data, and the exporter sending queue to decouple export workers from the pipeline flow. Retries handle transient errors on the exporter-to-backend leg. These mechanisms must be configured together so the queue does not become an unbounded accumulation point.

## Full Queue and Overflow Behavior

When the rate of requests entering the queue exceeds the rate at which consumers export them for long enough, the queue grows to capacity. When the queue is full, the Collector can no longer keep every request in the queue. Depending on configuration and version, exporter-helper may reject/fail enqueueing or apply blocking behavior on overflow if the component supports that option.

Do not assume a full queue will always propagate backpressure all the way back to the Java application. Actual behavior depends on the exporter, receiver, pipeline, and the `block_on_overflow` setting if available. When using this option, check component docs and test the impact on request handling; blocking can propagate backpressure upstream, but it can also increase latency or hold resources in earlier layers.

When the queue is full or enqueueing fails, telemetry can be dropped. A persistent queue also has a capacity limit; writing to disk does not mean capacity is infinite. Set alerts before the queue reaches 100% and define operational actions when the queue grows continuously.

## Sizing the Queue by Rate and Outage Duration

The queue should be sized based on export request rate, how long the backend may be disrupted, and processing capacity once the backend recovers. Because `queue_size` measures request slots, estimate export requests per second rather than just counting spans.

A simple estimate:

\[
\text{queue slots} \approx \text{export requests/second} \times \text{outage seconds} \times \text{safety factor}
\]

For example, the Collector produces an average of 20 export requests/second and needs to tolerate a 60-second outage. Using a safety factor of 1.5:

\[
20 \times 60 \times 1.5 = 1800\text{ queue slots}
\]

This is an initial estimate. Measure batch size, payload bytes/request, consumer throughput, and RAM/disk capacity. If each request carries many spans or log records, a 1,800-slot queue may use more memory or disk than expected.

When the backend recovers, export throughput must exceed the incoming new request rate for the queue to shrink. If the new rate equals or exceeds backend throughput, the queue will never drain completely even after the backend is back up.

## Tuning num_consumers and Batch Size

`num_consumers` controls the number of workers sending requests concurrently. Increasing consumers can speed up queue draining, but also sends more parallel requests to the backend. If the backend is already overloaded, adding consumers can worsen the condition.

The `batch` processor determines how many telemetry items are grouped into an export request. Larger batches generally reduce request count, but increase payload size and memory per queue slot. Smaller batches create more requests, increasing overhead and consuming more slots for the same amount of telemetry.

When tuning:

- Monitor request rate and payload bytes/request.
- Increase consumers incrementally and watch backend latency/errors.
- Adjust batch size to match backend acceptance limits.
- Calculate the memory/disk budget for the queue at max capacity.
- Avoid sizing the queue much larger than the outage duration you actually need to tolerate.
- Check drain time after the backend recovers.

## Retry Policy and Request Retention Time

Retries help handle transient errors such as network resets, HTTP 429/503, or gRPC `UNAVAILABLE` per exporter/protocol rules. Exponential backoff progressively increases the wait between attempts to avoid retry storms. `max_elapsed_time` limits how long a request continues to be retried; once expired, the request can be dropped from the pipeline.

Not all errors are retryable. Authentication errors (401/403), wrong endpoints, invalid payloads, or partial success must be investigated according to the response. Retrying the exact same payload indefinitely will not fix bad configuration or invalid data.

Queue and retry work together as follows:

1. A request is placed into the queue.
2. A consumer pulls the request and calls the exporter.
3. If successful, the request is removed from the queue.
4. On a transient error, the retry policy waits for backoff and retries within limits.
5. If retries time out or the queue fills up, data may be dropped and should be observed via internal telemetry/logs.

Retries do not guarantee exactly-once delivery. If the backend already received the request but the response was lost, the client may retry and the backend may see duplicate data. Do not build business assumptions treating the OTLP exporter as an exactly-once delivery protocol.

## Monitoring the Sending Queue with Internal Telemetry

The Collector emits internal metrics to track exporter queue state and export outcomes. Depending on version/distribution, common metrics can include:

- `otelcol_exporter_queue_size`: number of requests waiting in the queue.
- `otelcol_exporter_queue_capacity`: configured queue capacity.
- `otelcol_exporter_enqueue_failed_spans`, `otelcol_exporter_enqueue_failed_metric_points`, `otelcol_exporter_enqueue_failed_log_records`: telemetry rejected on enqueue by signal.
- `otelcol_exporter_send_failed_spans` and corresponding send-failed metrics: failed sends.
- Sent/accepted metrics per signal to compare incoming vs. outgoing throughput.

Metric names and suffixes may vary across Collector versions or internal telemetry configurations. Verify the actual metrics exposed by your running binary before writing dashboards or alerts.

Signals to alert on:

- Queue size growing continuously or staying near capacity.
- Enqueue failures or dropped telemetry greater than 0 or spiking.
- Export failures and retries rising alongside backend latency.
- Persistent queue disk usage nearing volume limit.
- Queue not shrinking after backend recovery.
- Collector memory, CPU, or restarts rising when the queue is large.

Do not alert only when the queue hits 100%. Alert on capacity percentage and growth rate so there is time to act before enqueueing starts failing.

## Persistent Queue in Kubernetes

When using `file_storage` in Kubernetes, mount a PersistentVolume to the Collector's storage directory. Each replica needs its own storage area unless the component/storage backend is explicitly designed to be safely shared. Do not mount the same queue directory across multiple Collector replicas without guarantees around concurrency and file locking.

Example Pod volume fragment:

```yaml
volumeMounts:
  - name: collector-queue
    mountPath: /var/lib/otelcol/queue

volumes:
  - name: collector-queue
    persistentVolumeClaim:
      claimName: otel-collector-queue
```

In real deployments, the PVC and pod lifecycle must be designed so the queue reattaches to the proper Collector replica on restart/reschedule. A StatefulSet is often easier for managing per-replica identity and dedicated volumes than a Deployment when a persistent local queue is needed; the final choice depends on storage class, topology, and operations.

Monitor disk usage, inodes, IOPS, latency, and volume health. If the volume fills up, the Collector cannot write new queue entries even if RAM is available. Set quotas/alerts and maintain a runbook for handling disk pressure.

## Collector Shutdown, Restart, and Upgrade

When the Collector stops, an in-RAM queue loses unexported requests. A persistent queue can recover after a restart if the volume and storage metadata remain intact, the component is properly configured, and the new version is compatible with the written data.

Before upgrading:

1. Check queue size and drain status; avoid upgrading while the queue is nearly full if possible.
2. Read release notes for changes to exporter-helper and storage extensions.
3. Verify the new version can read persistent queue data created by the old version.
4. Back up or retain the volume according to appropriate policy.
5. Test restarts/upgrades in staging with a non-empty queue.
6. Confirm the queue recovers and requests resume exporting.

Do not assume persistent queues automatically migrate across all versions. Also, never delete the storage directory to "clean up" the queue without evaluating pending data; doing so can wipe out unsent telemetry.

## Distinguishing Agent and Gateway Queues

In an agent-to-gateway architecture, each tier has its own queue:

```text
Spring Boot app
   |
   v
Collector agent queue
   |
   | OTLP
   v
Collector gateway queue
   |
   | OTLP
   v
Backend
```

The agent queue protects the agent-to-gateway hop; the gateway queue protects the gateway-to-backend hop. If the gateway loses its backend connection, the gateway queue can grow even while the agent sends successfully. If the agent cannot reach the gateway, the agent queue can grow while the gateway queue remains unchanged.

Create separate dashboards and alerts for each tier to pinpoint where data is accumulating. Do not sum the two queues as if they were one storage pool; each tier has different capacity, payload, retry, and storage characteristics.

## Testing Queue and Resilience

In staging, test the following scenarios:

1. Healthy backend: measure baseline queue, export throughput, and payload size.
2. Make backend temporarily unavailable: confirm queue grows and retries begin.
3. Recover backend: confirm queue shrinks and throughput is high enough to drain.
4. Generate a burst larger than capacity: confirm overflow behavior and enqueue failures are observed.
5. Restart Collector with an in-memory queue: confirm pending data is lost as designed.
6. Restart Collector with `file_storage`: confirm the queue recovers from the volume.
7. Fill the volume or make it unwritable in a test environment: confirm alerts and error behavior.
8. Upgrade Collector in staging while the queue still has data: confirm storage compatibility.

Record queue size, capacity, enqueue failures, send failures, retry duration, disk usage, memory usage, and drain time. Do not simulate outages or fill storage in production to test.

## Diagnosing Common Errors

| Symptom | Possible causes | Action |
| --- | --- | --- |
| Queue grows while backend is healthy | Too few consumers, large batch/payload, or low exporter throughput. | Measure request latency, increase consumers carefully, and review batching. |
| Queue hits capacity | Backend outage, rate limit, or throughput below ingest. | Check backend, retries, scale exporter/gateway, and adjust capacity. |
| Enqueue failures rising | Queue full, storage error, or overflow policy rejecting data. | Check queue metrics, disk, and block/overflow config. |
| Queue lost after restart | RAM-only queue or non-persistent/improperly mounted volume. | Configure `file_storage`, PVC, and `service.extensions`. |
| Persistent queue cannot write | Disk full, wrong directory permissions, or volume error. | Check filesystem, permissions, capacity, and mounts. |
| Queue does not drain after backend recovery | Backend throughput does not exceed ingest or retries are still waiting. | Reduce ingest, increase backend processing capacity, and monitor retries. |
| Backend receives duplicate data | Response lost after server accepted, client retried. | Do not assume exactly-once; use deduplication capabilities if needed. |

## Production Configuration Checklist

- Verify the exporter in use supports `sending_queue` and retry options.
- Enable a queue for each exporter that needs to tolerate bursts/outages.
- Size `queue_size` based on export request rate, outage duration, and payload size.
- Choose `num_consumers` based on throughput and backend load tolerance.
- Configure retries with appropriate backoff and duration limits.
- Use `file_storage` with a persistent volume when the queue must survive restarts.
- Monitor queue size/capacity, enqueue failures, send failures, and disk usage.
- Size `memory_limiter`, batch, and exporter queue as one overall budget.
- Test queue overflow, backend outages, recovery, restarts, and upgrades.
- Do not treat queues/retries as an exactly-once guarantee or infinite storage.

The sending queue helps the Collector decouple telemetry processing from backend response speed and absorb short interruptions. For Java/Spring Boot sending OTLP through a Collector, configure queues per exporter, combine them with bounded retries, and choose in-memory or persistent storage according to recovery requirements. Size queues by request rate, outage duration, and payload; monitor capacity, enqueue failures, send failures, and disk usage. When an agent/gateway topology has multiple tiers, monitor each hop's queue separately to know where data is accumulating and recover the right component.