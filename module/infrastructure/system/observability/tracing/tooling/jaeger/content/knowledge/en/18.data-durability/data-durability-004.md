# How the Batch Processor Affects Early Acknowledgement Before Data Is Written

In Jaeger v2, traces typically flow from the application through the OTLP receiver, OpenTelemetry Collector processors, exporters, and finally to trace storage. When the `batch` processor is added, the Collector can return success to the sender after spans are received into an in-memory buffer, while exporting and writing to storage still happen later. Therefore, **a successful OTLP request does not mean the trace has been durably stored**.

This is a critical boundary when designing for data durability. Batching reduces the number of exporter calls and improves throughput, but creates a time window in which data exists only in process memory. If the Collector is OOMKilled, crashes, or the node loses power before the batch is flushed and written to storage, spans already accepted by the receiver can still be lost. To accurately assess guarantees, acknowledgement must be distinguished at each layer: client, receiver, processor, exporter, queue, and backend.

## 1. Span Path and Acknowledgement Milestones

A typical traces pipeline:

```text
Application / OpenTelemetry SDK
             |
             | OTLP Export request
             v
        OTLP receiver
             |
             | pipeline receives telemetry
             v
     memory_limiter / filter
             |
             v
        batch processor
       [in-memory buffer]
             |
     batch full or timeout
             v
       storage exporter
             |
             v
       Jaeger storage
             |
             v
        Jaeger Query
```

To analyze durability, mark the following milestones:

| Milestone | What has happened | What cannot yet be concluded |
|---|---|---|
| A. Application sends request | SDK constructed the OTLP payload and sent it to the receiver | Receiver may not have received or accepted the payload |
| B. Receiver returns success | Receiver and pipeline accepted the data under their processing contract | Storage may not have received the spans |
| C. Batch receives spans | Spans sit in the batch processor's buffer | Data may exist only in RAM and has not yet been exported |
| D. Exporter receives batch | Batch has been handed to the exporter or exporter queue | Queue may still reside in RAM; backend may not have written the data |
| E. Exporter reports success | Exporter completed its send operation per component semantics | Data may not be replicated or durably flushed per system requirements |
| F. Backend acknowledges write | Storage confirmed the write operation per backend configuration | Final durability still depends on replication, fsync, quorum, and backend policies |
| G. Jaeger Query finds trace | Data is queryable via the current Query path | Does not prove every span of the trace was received or every replica is synchronized |

An OTLP response typically confirms only that the receiver/pipeline processed the request at the level that component guarantees. When the batch processor buffers data asynchronously, the response can be returned before the export milestone. Do not use HTTP 200 or gRPC success as sole proof that traces reached Elasticsearch, OpenSearch, Cassandra, or another backend.

## 2. How Does the Batch Processor Affect Acknowledgement?

The batch processor accumulates multiple spans before passing them down to the exporter. It typically flushes upon reaching a size threshold or when a timeout expires. While waiting, spans are held in the Collector's memory.

Example configuration:

```yaml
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

In this example:

- `send_batch_size` is the threshold that triggers a flush when the batch reaches the corresponding element count; it is not a hard maximum limit.
- `send_batch_max_size` sets the maximum limit on batch size when splitting batches is needed.
- `timeout` flushes an under-threshold batch after the wait period.
- `memory_limiter` helps control memory pressure, but does not write data to disk and does not turn batching into a persistent queue.

Once the batch processor has placed spans into its buffer, upstream may receive a success response before the exporter performs the write operation. If export subsequently fails, the error occurs at flush time and usually cannot propagate back to the original OTLP request because that request has already finished. How errors are logged, retried, and handled depends on the processor/exporter and Collector version; monitor downstream errors rather than looking only at application responses.

## 3. Window of Potential Data Loss

Suppose a batch has a 2-second timeout and has not yet reached its size threshold. An OTLP request is accepted by the receiver at time `t0`; the batch holds spans in RAM. If the process stops at `t0 + 500 ms`, the spans may not have been sent to the exporter yet.

```text
t0                 t0 + 500 ms                t0 + 2 s
|-----------------------|--------------------------|
Receiver gets spans     Collector crashes         Expected timeout
OTLP success            Batch not flushed          Never occurs
                        Spans may be lost
```

This is the failure window introduced by batching. The window size does not always equal the timeout: batches can flush early when reaching the size threshold; conversely, a slow downstream can cause flushed data to keep waiting in the exporter or queue.

Scenarios that can lose data during this window:

- Container is OOMKilled or process crashes.
- Pod is force-deleted or receives a stop signal without enough shutdown time.
- Node reboots, loses power, or suffers a kernel crash.
- Deployment rollout stops the process before flushing completes.
- Batch flushed, but the exporter lacks an appropriate queue/retry and the backend is failing.
- In-memory-only queue is lost when the process restarts.

Batching reduces write overhead, but does not provide durability by itself. Reducing risk requires combining graceful shutdown, a persistent queue if supported by the exporter, appropriately bounded retries, and a properly configured durable backend.

## 4. The Batch Processor Is Not a Persistent Queue

Both mechanisms can hold data temporarily, but their purposes and protection levels differ:

| Mechanism | Where is data held? | Purpose | Risk on process crash |
|---|---|---|---|
| Batch processor | RAM memory | Groups spans to reduce export call count | Unflushed batches can be lost |
| In-memory exporter sending queue | Exporter RAM memory | Decouples processor receive rate from send rate | Queue can be lost when process stops |
| Persistent exporter queue | Durable storage supported by exporter, often via `file_storage` | Retains pending requests across certain restarts | Still depends on filesystem, queue implementation, and write durability |
| Kafka | Brokers and log segments replicated per configuration | Distributed buffering, retention, and replay | Depends on replication, ISR, retention, producer acknowledgement, and broker health |
| Jaeger trace storage | Trace storage backend | Serves Search/Query after writing | Depends on backend durability/replication |

If the batch processor has already handed data off to a persistent sending queue, data loss risk decreases significantly compared to buffering only in RAM. However, not every exporter supports sending queues or persistent storage; exact configuration depends on the component. Check the schema and documentation of the exporter in use, especially for the Jaeger storage exporter.

Do not add `sending_queue` or `retry_on_failure` keys to an exporter merely because another Collector example includes them. If the component does not support those options, the configuration may be rejected or fail to behave as expected.

## 5. What Retries Help With—and What They Do Not

Retries allow an exporter to attempt resending when the backend is temporarily unavailable or returns a recoverable error. Retries are useful after a batch has flushed, yet protect only data still retained in processing state or a queue.

An illustrative Collector exporter configuration supporting queue/retry might look like:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp:
    endpoint: downstream-collector:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage]
```

The example above illustrates an OTLP exporter that supports a persistent sending queue. It does not claim that `jaeger_storage_exporter` in every Jaeger v2 release shares the same schema or supports the same options. If the storage exporter does not support queuing, you can place an intermediate Collector with an OTLP exporter/receiver and persistent queue, or Kafka, and have the subsequent tier write to Jaeger storage.

Retries are bounded. When `max_elapsed_time` expires, the queue fills, or backend errors persist, data may still be dropped or rejected depending on the component. Retries can also create duplicates if the backend wrote successfully but the response was lost before reaching the exporter. Do not assume retries provide exactly-once delivery.

## 6. Distinguishing OTLP Acknowledgement from Storage Durability

OTLP is a telemetry transport protocol. A success response from the receiver indicates the request was accepted under the receiver/pipeline contract; the protocol itself does not require the receiver to wait for every backend to flush data to durable storage media.

End-to-end durability depends on each layer:

1. **Application-side SDK/exporter:** does it retry on connection failure, is its queue bounded, and does process shutdown flush?
2. **Collector receiver:** how far through the pipeline is a request processed before being accepted?
3. **Processor:** does batching or an asynchronous processor buffer data in RAM?
4. **Exporter queue:** is the queue in RAM or persistent; can the queue fill up?
5. **Storage exporter:** which backend response defines success?
6. **Backend:** does write acknowledgement wait for replicas/quorum or only acknowledge the receiving node?
7. **Query path:** does data require refresh/indexing before becoming searchable?

A trace not appearing in Jaeger Search immediately after OTLP success is not necessarily lost. It may sit in a batch buffer, exporter queue, Kafka, or await backend refresh/indexing. Conversely, OTLP success does not guarantee data will survive a crash if it resides only in RAM.

## 7. At What Level Does the Backend Acknowledge Writes?

When an exporter sends a batch to storage, the backend can acknowledge writes under different semantics. For example:

- Elasticsearch/OpenSearch can acknowledge writes on the primary before all replicas finish syncing, depending on configuration and response semantics.
- Configuring `wait_for_active_shards` can require a number of shard copies to be active before processing writes, though it does not by itself replace fsync or disaster recovery guarantees.
- Cassandra consistency level determines how many replicas must respond to a write operation; consistency must be chosen alongside replication factor and durability goals.
- Embedded backends like Badger write to the local filesystem; recoverability depends on volume persistence, the filesystem, and backups.

A uniform durability level cannot be inferred solely from an exporter returning success. You must understand the specific storage backend, replication/consistency settings, flush mechanisms, and snapshots. Jaeger Query finding a trace is useful evidence that the data was indexed/readable, but is not a comprehensive test of surviving node failures or losing an entire zone.

## 8. Processor Ordering and Impact on Acknowledgement

Batching is typically placed after processors that filter or transform telemetry and close to the exporter to aggregate processed data. For example:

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

This ordering bounds memory, strips sensitive data, and then batches. However, every processor can influence how data is accepted or dropped. Filters can intentionally drop spans; the memory limiter can refuse data when memory pressure crosses thresholds. Those cases differ from losing data after backend acknowledgement.

If batching precedes another processor, downstream processors receive data in batches rather than per original request. Check pipeline ordering and per-processor semantics; do not infer acknowledgement guarantees solely from a component's position in YAML.

## 9. Graceful Shutdown and Kubernetes Termination

The Collector typically has a lifecycle shutdown mechanism to attempt flushing retained data across components. The batch processor can push remaining data when shut down cleanly; exporters/queues can also finish in-flight requests. This is a best-effort mechanism depending on version, component, shutdown budget, and backend state—not a guarantee against data loss under every condition.

In Kubernetes, coordinate:

- `terminationGracePeriodSeconds` long enough for the Collector to close receivers, flush batches, and complete target exports.
- Readiness/draining so the Pod stops receiving new traffic before shutdown.
- `preStop` only when truly needed, factoring hook duration into the grace period.
- Never use `kubectl delete pod --force --grace-period=0` as a routine rollout procedure.
- Monitor shutdown logs, exporter queues, and the backend during rollouts.
- With persistent queues, mount durable storage and ensure only a single process accesses a queue directory per component requirements.

Example Pod configuration:

```yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: collector
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
```

This snippet merely illustrates grace periods and hooks; do not add mechanical `sleep` delays if the process already has an appropriate draining mechanism. Choose durations based on batch size, queue backlog, export speed, and actual timeouts. If the backend stays down longer than the grace period, shutdown may still terminate before all data finishes writing.

## 10. Memory, Batch Size, and Probability of Data Loss

Larger batches retain more spans in RAM and can lengthen flush waits under low traffic. Smaller batches flush more frequently, shortening buffering time while increasing exporter call counts and overhead.

A rough estimate of spans that can accumulate in a batch within one timeout period:

\[
N \approx R \times T
\]

Where \(R\) is the span rate per second and \(T\) is the timeout in seconds. This is a traffic estimate rather than an exact per-batch limit because size thresholds, bursts, metadata grouping, and multiple replicas also apply.

For example, at 2,000 spans/second and a 2-second timeout, roughly 4,000 spans can enter within one timeout interval if size thresholds have not triggered a flush. If the process stops abruptly during this interval, buffered data is at risk of loss. Shortening the timeout reduces the average wait window, yet does not eliminate crash risk right after receiver acknowledgement.

Do not increase batch size solely for throughput without accounting for memory. Do not drop the timeout extremely low when the backend is already overloaded, as higher export call rates can worsen downstream pressure. Measure memory, export latency, queue utilization, and storage throughput before choosing values.

## 11. Failure Window Table by Layer

| When the failure occurs | Where might data still be? | Risk and mitigation |
|---|---|---|
| Before receiver gets request | SDK or network | SDK retries; monitor application-side exporter |
| Receiver processing but response not sent | Request in flight | Client may retry; check idempotence/duplicates and receiver errors |
| Receiver returned success, batch not flushed | Batch processor RAM | Can be lost on crash; graceful shutdown and downstream persistent queues do not protect data still in batch |
| Batch flushed, exporter queue in RAM only | Exporter queue RAM | Can be lost on process restart; use persistent queue if supported by exporter |
| Exporter retrying backend | Request/queue in processing | Retries are bounded; monitor queue fullness and outage duration |
| Persistent queue written to volume | Queue storage | Can survive process restarts; still depends on volume, filesystem, and flush mechanism |
| Backend accepted write but not sufficiently replicated | Backend primary/replica | Configure appropriate durability/consistency and backups |
| Backend wrote but Query does not show it | Backend index/refresh path | Check refresh/index latency; do not conclude data loss prematurely |

An easily overlooked point: a persistent exporter queue only protects data after the batch processor hands it over to the queue. If the batch processor is the last place holding spans in RAM and the Collector crashes before flushing, the downstream persistent queue never received those spans to store.

## 12. At-Least-Once, At-Most-Once, and Duplicates

In a telemetry pipeline, delivery semantics emerge from multiple mechanisms working together:

- If data is acknowledged before a durable copy exists and is not retried on crash, at-most-once / data loss risk exists.
- If an exporter/consumer retries until receiving acknowledgement, a message may be sent or processed multiple times, yielding at-least-once and potential duplicates.
- End-to-end exactly-once requires coordination across source, queue, consumer offsets, and storage transactions/idempotency; it cannot be inferred solely from Kafka, batching, or OTLP responses.

With Kafka, a consumer can re-read records after a rebalance or crash if offsets were not committed; if storage was written before offset commit, re-reading can write duplicates. With exporter retries, the backend may have accepted a write whose response was lost, causing the exporter to resend. Trace IDs and span IDs help identify logical records, though how storage handles duplicates depends on the backend and exporter.

Explicitly define system priorities: accept duplicates to lower trace loss risk, or bound retries to avoid amplifying load during backend errors. Monitor duplicates and exporter errors to evaluate impact.

## 13. Observing Acknowledgement Milestones via Metrics and Logs

No single metric captures the entire chain from OTLP request to durable storage. Combine measurements across layers:

| Layer | Metrics or logs to monitor | Question |
|---|---|---|
| Application | OTLP export success/failure, retries, queue size if exposed by SDK | Did the SDK send and receive a response? |
| Receiver | `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans` if available | How many spans did the Collector accept and refuse? |
| Processor | Memory usage, refused data, batch flush/error logs if exposed | Are spans still buffered or refused? |
| Exporter | `otelcol_exporter_sent_spans`, `otelcol_exporter_send_failed_spans`, queue size/capacity if available | Was data sent to the backend or retrying? |
| Backend | Write latency, rejected writes, replica/consistency health, disk/heap | At what level did storage acknowledge writes? |
| Query | Search latency, refresh/index status, and trace ID results | Is the data queryable yet? |

Metric names and labels can change across Collector/Jaeger versions. Verify the actual metrics exposed in your environment. If the backend exporter does not expose per-span acknowledgements, combine exporter logs, backend metrics, and sample trace ID checks.

To measure latency from receiver to Query, send a test trace with a known trace ID, record send timestamp, receiver accepted timestamp if available, exporter sent timestamp, and when Search finds it. Gaps between milestones pinpoint buffering, export, indexing, or query delays.

## 14. Investigation Procedure When OTLP Succeeds but Traces Do Not Appear

1. Record the trace ID, send timestamp, service name, and OTLP endpoint.
2. Check SDK export results, retries, and sampling policy.
3. Check receiver accepted/refused metrics alongside Collector logs.
4. Determine whether the pipeline includes a batch processor; check timeout, size thresholds, and shutdown state.
5. Check exporter sent/failed metrics, retries, and queue utilization.
6. If Kafka or a persistent queue is present, check whether the topic/queue contains records, consumer lag, and oldest message age.
7. Inspect storage backend write errors, capacity, authentication, indices, and replication health.
8. Verify Jaeger Query is reading the right backend, tenant, and time range.
9. Distinguish unindexed/unrefreshed traces from lost traces.
10. If crashes/restarts occurred, correlate incident timestamps against batch timeouts, exporter queues, and shutdown logs.

Do not simply increase `timeout` or `send_batch_size` when traces go missing. If the cause is unflushed batches, increasing timeout keeps data in RAM even longer. If the cause is a slow backend, shrinking batches can raise request counts and overload the backend further. Adjustments must target the exact boundary where data stops progressing.

## 15. Lab Exercise: Proving OTLP Success Is Not a Durable Write

Perform in a local/staging environment with Jaeger v2 and an inspectable trace backend:

1. Configure an OTLP receiver, a batch processor with a sufficiently long timeout, and the Jaeger storage exporter.
2. Send a single trace, recording the trace ID and the timestamp when the client receives OTLP success.
3. While the batch has neither hit its size threshold nor timed out, check Jaeger Search to observe that the trace does not yet appear.
4. Wait for the batch to flush, search the trace ID again, and record when Search finds the trace.
5. Repeat with a shorter timeout to compare visibility latency.
6. In a safely resettable lab, send a new trace and abruptly stop the Collector before the batch flushes; verify the trace may fail to appear after restart. Never perform data-loss tests in production.
7. Enable a persistent sending queue on a supported exporter, mount the queue directory on a durable volume, and repeat the test with data already accepted by the queue.
8. Compare outcomes between data still sitting in RAM batches and data already written to the persistent queue.
9. Record receiver responses, exporter metrics, queue state, backend logs, and trace visibility.

The exercise succeeds when you demonstrate at least three distinct milestones: OTLP receiver acceptance, batch flush/export, and trace appearance in Jaeger Query. Explain why a downstream persistent queue does not protect unflushed batches, and why backend success must still be interpreted according to storage durability semantics.

## 16. Acknowledgement and Durability Design Checklist

- [ ] Defined what SDK/OTLP receiver acknowledgement means in the pipeline.
- [ ] Accounted for the batch processor holding data in RAM with a pre-flush failure window.
- [ ] Selected `send_batch_size`, `send_batch_max_size`, and `timeout` based on load and target latency.
- [ ] Treated `memory_limiter` as memory protection, not persistence.
- [ ] Verified whether the specific exporter supports sending queues, retries, and persistent storage.
- [ ] If using a persistent queue, placed the queue directory on a durable volume with appropriate backups/permissions.
- [ ] Evaluated retries/duplicates and avoided assuming end-to-end exactly-once.
- [ ] Configured backend write acknowledgement, replication, and consistency per requirements.
- [ ] Tested graceful shutdown, readiness/draining, and Kubernetes grace periods.
- [ ] Collected metrics/logs for receiver, processor, exporter, queue, backend, and Query.
- [ ] Tested outages/restarts in staging and measured trace loss/visibility.
- [ ] Runbook distinguishes unflushed data, queue backlogs, backend write failures, and query/index delays.

The batch processor can cause the Collector to acknowledge OTLP requests before traces are written to Jaeger storage, because spans sit in a RAM buffer and export only when the batch fills or times out. Consequently, receiver acknowledgement is only evidence that data was accepted at one pipeline layer. Raising guarantees requires understanding each exporter/backend's semantics, using persistent queues where supported, configuring proper retries and storage replication, and testing shutdowns and crashes. Only by observing all milestones from receiver to Query can you accurately determine whether data was accepted, written, or is still sitting in a buffer.

## References

- [OpenTelemetry Collector - Batch processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/batchprocessor)
- [OpenTelemetry Collector - Resiliency and queues](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Protocol - OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector Contrib - File Storage extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/storage/filestorage)
