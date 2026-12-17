# Batching with the Batch Processor and Trade-offs with Write Acknowledgment

In Jaeger v2, traces typically pass through an OpenTelemetry Collector pipeline before being written to the backend. As traffic grows, sending individual spans or very small groups can generate many requests, increase network overhead, and force the backend to handle excessive write operations. The `batch` processor groups telemetry into batches before forwarding, improving efficiency and reducing exporter calls.

In return, data can remain in memory for a period before being forwarded. A success response from an OTLP client or receiver does not always prove that a trace has been durably written to storage. You must distinguish when the receiver accepts data, when the batch processor accepts data, when the exporter sends successfully, and when the backend acknowledges persistence. Understanding these milestones helps choose batch size, timeout, and retry mechanisms tailored to both latency and reliability targets.

## 1. Where Does the Batch Processor Sit in the Pipeline?

The batch processor receives telemetry from the preceding component, holds data in an in-process buffer, and forwards a batch once a size threshold is reached or a wait timeout expires. For traces, it groups spans before the exporter sends them to Jaeger storage.

```text
Java Application / OpenTelemetry SDK
              |
              | OTLP/gRPC or OTLP/HTTP
              v
        Jaeger v2 receiver
              |
              v
       memory_limiter
              |
              v
          batch
       [RAM buffer]
              |
    size threshold or timeout reached
              |
              v
     Jaeger storage exporter
              |
              v
        Trace backend
              |
              v
       Jaeger Query / UI
```

A minimal traces pipeline can use an OTLP receiver, `memory_limiter`, `batch`, and the storage exporter:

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
    limit_mib: 512
  batch:
    timeout: 2s
    send_batch_size: 1024
    send_batch_max_size: 2048

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

This example only illustrates how to wire the pipeline. `jaeger_storage_exporter` and the storage backend must be declared according to your deployed Jaeger v2 configuration. These memory and batch values are not universally optimal; measure real traffic, container limits, and backend capacity before applying them.

Usually, `memory_limiter` is placed early to control memory pressure, while `batch` is placed near the end of the pipeline to group data after filtering or transformation steps. Exact ordering still depends on processing requirements: if sensitive attributes must be stripped, redaction must run before data is forwarded to the exporter or other components.

## 2. When Is a Batch Sent?

The batch processor typically uses two main conditions to decide when to flush:

- **Size threshold (`send_batch_size`):** when the number of items in the batch reaches the threshold, the processor forwards the batch to the next component.
- **Timeout (`timeout`):** if the size threshold has not been met, the processor still flushes after the wait interval so low-traffic data is not held too long.

`send_batch_size` is a flush trigger threshold, not a hard maximum cap on a batch. If you need to limit maximum batch size, configure `send_batch_max_size` as well. When setting a maximum value, ensure it is not smaller than `send_batch_size` per the validation rules of the processor version in use. Without a maximum limit configured, a batch can exceed the threshold depending on how data arrives and gets split.

Example:

```yaml
processors:
  batch:
    timeout: 1s
    send_batch_size: 500
    send_batch_max_size: 1000
```

With this illustrative configuration, a batch is flushed upon reaching 500 items or after one second; `send_batch_max_size` caps the upper batch size. A short timeout makes traces appear faster in Jaeger during low traffic, while the size threshold groups more spans during high traffic.

The batch processor operates per pipeline and per process instance. Each Jaeger/Collector replica has its own buffer; it does not merge cluster-wide data into a single batch. When running multiple replicas, each replica receives a portion of traffic and forms batches independently.

### Illustration by span rate

Suppose a pipeline receives an average of 2,000 spans per second and the timeout is 500 ms. Under steady traffic, roughly 1,000 spans may arrive within one timeout window. If the size threshold is 800, batches typically flush by size before the timeout expires. If traffic drops to 100 spans per second, only about 50 spans arrive in 500 ms; the timeout becomes the primary flush trigger.

Rough estimate:

\[
N \approx R \times T
\]

Where:

- (N) is the expected number of spans arriving within one wait interval.
- (R) is the average span rate, in spans/second.
- (T) is the interval duration, in seconds.

This is only an estimate for choosing trial values. Real traffic often has bursts, concurrent requests, and multiple pipelines/replicas; actual batch sizes also depend on how the receiver splits requests, the batch processor, and metadata grouping if enabled.

## 3. Trade-offs Between Throughput and Latency

Larger batches generally reduce exporter call frequency and make better use of backend connections. However, larger batches also hold more data in RAM, can increase wait times, and cause a single write failure to affect more spans.

| Choice | Benefits | Costs or Risks |
|---|---|---|
| Small batch | Traces forwarded frequently, low batch wait latency | More write requests, higher network and CPU overhead |
| Large batch | Fewer exports, better efficiency under high load | Higher transient memory, larger blast radius on batch failure, potential latency increase |
| Short timeout | Low-volume data flushes quickly | Batches are often smaller during low traffic |
| Long timeout | More time to accumulate data into larger batches | New traces may wait longer before export |
| Bounded `send_batch_max_size` | Controls maximum batch size | Batches may need splitting into multiple exports |

There is no single optimal batch configuration for every system. For environments needing near-real-time visibility, prioritize short timeouts and moderate batch sizes. For high-throughput pipelines with backends that handle heavy writes and tolerate extra latency, size thresholds can be increased after measuring throughput, CPU, memory, and export duration.

## 4. Distinguishing Batch Processor from Exporter Sending Queue

The batch processor and the sending queue solve two different problems:

| Mechanism | Role | Where Is Data Held? |
|---|---|---|
| `batch` processor | Groups multiple spans into a batch before forwarding | In-memory buffer inside the batch processor |
| Exporter sending queue | Decouples receive rate from exporter send rate, creating a pending queue | Exporter queue; usually in RAM, optionally persistent if supported by exporter/queue and configured |
| Retry | Retries failed export operations according to retry conditions | Data held in the active attempt or queue depending on implementation |

Batching does not create a persistent queue, guarantee infinite retries, or replace the exporter's queuing mechanism. A flushed batch may still have to wait for the exporter to send it; if the exporter supports a queue, data can remain queued after the batch processor forwards it.

Configuring `sending_queue` and `retry_on_failure` under an exporter depends on the specific exporter and component version. Not every exporter, including every Jaeger-specific exporter, supports the exact same set of options. Check the schema of the exporter in use before adding these keys. If a queue supports persistent storage, you must configure a storage extension and appropriate disk permissions; an in-RAM queue can still lose data on an abrupt process termination.

## 5. Does a Success Response Confirm That Traces Were Written?

This is a critical point in pipeline design. There are multiple distinct acknowledgment milestones:

1. **Client send succeeds:** the SDK/agent sends an OTLP request and receives a response from the receiver.
2. **Receiver accepts:** the receiver decodes the payload and passes data into the pipeline.
3. **Batch processor receives data:** spans are held in an in-RAM buffer and may not have reached the exporter yet.
4. **Exporter send succeeds:** the exporter completes forwarding data to the backend or target component according to the exporter's contract.
5. **Backend persists durably:** the backend confirms data has been written under its storage durability guarantees and can subsequently be queried.

These milestones are not synonymous. When the batch processor accepts spans, it can return control to upstream after buffering the data, while flushing happens later upon threshold or timeout. Thus, a successful OTLP response may only indicate that the receiver/pipeline accepted the data—not proof that the batch flushed or that the trace exists durably in storage.

Even when an exporter reports success, its final meaning depends on the exporter and backend contract. An exporter may enqueue data internally before the backend confirms a write. A backend may acknowledge writes to a buffer or to replicas that have not yet fully synchronized. Understand the acknowledgment semantics of each layer instead of treating every HTTP/gRPC success response as a durable write confirmation.

### Data loss scenario examples

Suppose the batch processor holds 300 spans in RAM and the flush threshold is 1,000. The OTLP client already received a success response after the receiver passed those 300 spans into the pipeline. If the Pod is OOMKilled or the host loses power before the timeout fires, the 300 unflushed spans can be lost.

Another scenario: the batch flushes, but the backend is temporarily unavailable. If the exporter lacks suitable retries or its queue is full, export may fail and data may be dropped after reporting an error. Batching improves efficiency, but by itself it does not provide durable delivery guarantees.

## 6. Impact of Batching on Memory and Backpressure

Each batch holds a number of spans in memory. Actual memory consumption depends on span count, attributes, events, links, string lengths, and resource structures. Two batches with the same span count can occupy very different amounts of memory.

Increasing `send_batch_size`, increasing `timeout`, or increasing metadata groups can increase transient memory usage. With multiple replicas, total system memory is the sum of buffers across every replica plus queues, retries, and other data structures.

If the exporter or storage is slow, the pipeline can experience backpressure. Depending on exporter and queue implementations, flush calls may block, queues may grow to capacity, or the exporter may reject data. When queues fill up, the receiver may begin returning errors or dropping data per component policy.

`memory_limiter` should be configured based on actual container memory limits, leaving headroom for the runtime, queues, and other components. It helps protect the process but does not replace capacity planning. If the memory limiter frequently rejects spans, investigate traffic, batch size, exporter throughput, and storage before merely raising RAM limits.

Signs to monitor:

- Process memory growing steadily or frequently approaching the memory limit.
- Increasing count of receiver refused spans.
- Increasing exporter send-failed spans or retry counts.
- Longer export durations and queues nearing maximum capacity.
- Accepted spans growing faster than sent spans over extended periods.

Collector metric names can vary by version. Common metrics include `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans`, `otelcol_exporter_sent_spans`, and `otelcol_exporter_send_failed_spans`. Inspect the actual metrics exposed by your running Jaeger v2 instance and cross-check with exporter/storage logs.

## 7. Processor Order and Batching by Metadata Groups

Typically, the batch processor is placed after processors that filter or transform spans so finalized data is batched right before export. Example:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  attributes/redact:
    actions:
      - key: user.email
        action: delete
  batch:
    timeout: 1s
    send_batch_size: 800

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/redact, batch]
      exporters: [jaeger_storage_exporter]
```

This example illustrates the order: control memory, delete sensitive attributes, and then batch for export. The `attributes` configuration must be supported in the distribution in use; the `actions` field must match the processor version's schema.

The batch processor may support grouping by metadata via `metadata_keys` and capping metadata combinations via `metadata_cardinality_limit` in corresponding versions. This mechanism helps keep groups of data separated by tenant or request metadata. However, each group can maintain its own buffer; high cardinality creates many small batches, reducing batching efficiency and increasing memory usage. Only enable metadata grouping when there is a clear requirement and cap combinations appropriately.

Do not add tenant ID, user ID, or request ID to metadata keys if they have very high cardinality. For data requiring tenant isolation, thoroughly evaluate security, storage, and query requirements; metadata batching does not by itself create security or access-control boundaries at the backend.

## 8. Shutdown, Rollouts, and Unflushed Batch Data

Because the batch processor typically holds data in RAM, process lifecycle affects unflushed data. When the Collector receives a graceful shutdown signal, components can run shutdown routines and attempt to forward buffered data as implemented. However, do not treat shutdown hooks as a guarantee of zero data loss under all circumstances.

In Kubernetes, a rollout or scale-down can terminate a Pod holding batches. You should:

- Give the process a sufficient termination grace period to complete shutdown and export.
- Avoid `kill -9` or force-deleting Pods unless necessary.
- Monitor shutdown logs and exporter metrics during rollouts.
- Ensure proper readiness and traffic draining so Pods stop receiving new requests before terminating.
- Verify the actual behavior of Jaeger v2 and the storage exporter in the running version.

If zero-loss guarantees are critical, evaluate persistent queues, retries, durable storage, and recovery capabilities. The batch processor alone cannot protect data across process crashes or node failures.

## 9. Choosing Batch Values Through Measurement

Do not choose `send_batch_size` solely from online examples. Start from traffic and operational targets:

1. Measure average and peak span rates during busy hours.
2. Define the maximum acceptable latency from when an application creates a span to when the trace appears in Jaeger.
3. Estimate spans arriving within the timeout using (N \approx R \times T).
4. Pick initial `send_batch_size` and `send_batch_max_size` matching the rate, then measure export request count and payload size.
5. Monitor CPU, memory, queues, export errors, and backend query times.
6. Adjust one parameter at a time and compare throughput, latency, and error rates.

For example, if a pipeline receives about 1,500 spans/second and the batch wait target is under one second, you can test a 500 ms timeout and a 700-span threshold, then measure in practice. If the backend handles writes well and export request counts remain high, increase batch size gradually. If traces appear too late or memory rises, decrease timeout/threshold or scale processing capacity.

Test both steady load and bursts. Steady load shows batching efficiency under normal conditions; bursts reveal oversized batches, full queues, and backpressure when many requests arrive simultaneously.

## 10. Diagnosing Delayed or Missing Traces

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Trace appears slowly but eventually shows up | Long timeout or low traffic not hitting batch threshold | Check `timeout`, `send_batch_size`, and request timestamps |
| Traces lost after Pod restart | Batch or queue held only in RAM, incomplete shutdown | Check shutdown logs, termination grace period, and persistent queue if any |
| Receiver accepted rises while exporter sent lags | Batch buffering data, slow exporter, or slow backend | Monitor batch size, export duration, queue, and exporter logs |
| Exporter failed increases | Backend error, timeout, wrong TLS/auth, or overload | Check logs, storage connectivity, retries, and backend health |
| Sharp memory rise after increasing batch | Oversized batches, many metadata groups, or growing queue | Reduce batch/timeout, cap metadata cardinality, and check backpressure |
| OTLP client gets success but trace not found | Receiver/batch accepted data not yet flushed or Query reads wrong backend | Wait out timeout, check exporter, and verify Query reads same storage |
| Small batches despite large configured threshold | Low traffic, many metadata groups, or short timeout | Measure per-pipeline span rate and check `metadata_keys` |
| Some spans missing in trace | Filter/sampling, exporter drop, or memory limit | Check processors in order, refused/failed metrics, and logs |

Investigation should follow the acknowledgment milestones:

1. Did the application create and send spans?
2. Did the receiver accept or refuse spans?
3. Did the batch processor flush, and were there forwarding errors?
4. Did the exporter send successfully or is it retrying/queuing?
5. Did the backend persist the data and is Query reading the right backend?
6. Was the trace dropped by sampling, filtering, or retention?

Do not increase timeout to work around a slow exporter; doing so can keep data in RAM longer. Likewise, do not shrink batch size if the backend is already overloaded without testing the impact of higher export request counts. Base adjustments on metrics and logs at the boundary where the bottleneck occurs.

## 11. Practice Lab: Observing Batching and Write Acknowledgment

Perform this in a local or staging environment running Jaeger v2 with a traces pipeline using the batch processor:

1. Configure `timeout: 2s`, `send_batch_size: 100`, and an appropriate `send_batch_max_size` cap.
2. Send a single trace via OTLP and record the timestamp when the client receives its response.
3. Search for the trace in the Jaeger UI and record when the trace becomes visible.
4. Send a small burst exceeding 100 spans and observe exporter send counts alongside appearance times.
5. Try raising the timeout to 5 seconds in the test environment, send a few spans, and compare appearance latency.
6. Monitor receiver accepted/refused, exporter sent/failed metrics, and process memory.
7. If the environment allows, perform a controlled rollout and observe shutdown logs along with queryable trace counts.

Recorded results should include throughput, latency from send to Search visibility, export count, memory, and error span count. The OTLP success response timestamp must be logged separately from the time the trace appears in storage; comparing these two milestones illustrates the difference between data acceptance and write acknowledgment.

## 12. Batch Processor Operations Checklist

- [ ] `memory_limiter` and required processors are placed in the appropriate order.
- [ ] `batch` sits near the end of the pipeline, after required filtering/transformation steps.
- [ ] `timeout` aligns with the trace visibility latency tolerated by applications.
- [ ] `send_batch_size` is chosen based on span rate and measured results.
- [ ] `send_batch_max_size` is configured if a hard upper batch size limit is needed.
- [ ] Batch, queue, and container memory are budgeted together.
- [ ] Exporter retry/queue settings match the capabilities of the specific component.
- [ ] Success responses at each layer and backend write guarantees are well understood.
- [ ] Shutdown, rollouts, and termination grace periods have been verified.
- [ ] Metrics/logs monitor accepted, refused, sent, failed, queue, memory, and latency.
- [ ] Tested under steady load, bursts, and temporary backend unavailability.

The batch processor helps Jaeger v2 process traces more efficiently by grouping spans before export. To operate it safely, balance batch size, timeout, memory, and backend capacity—while keeping receiver acceptance clearly separated from durable backend writes. Only by observing each of these milestones can operations teams pinpoint precisely where a trace was delayed, lost, or rejected.
