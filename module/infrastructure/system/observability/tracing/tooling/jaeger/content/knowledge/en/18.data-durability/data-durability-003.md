# Propagating Write Errors Back Through the Pipeline to the Sender

A tracing pipeline is reliable only when the system can clearly distinguish whether data has been stored, is pending processing, or was rejected. When an application sends spans via OTLP to Jaeger v2, errors can occur at the receiver, processor, exporter, storage backend, or an intermediate layer such as Kafka. If errors are not propagated back properly, the application may receive a success response even though spans were not durably stored. Conversely, if the pipeline returns an error after data has already been written, the application may retry and create duplicate records.

Error propagation is the mechanism of returning processing outcomes from the final stage back to the sender. This mechanism depends on whether each step processes synchronously or asynchronously, where data is acknowledged, how retries operate, and when consumers commit offsets. You cannot simply enable retries in the SDK and assume the entire path will never lose traces.

This article analyzes error paths in Jaeger v2 and the OpenTelemetry Collector, distinguishes OTLP responses from queue/broker acknowledgements, explains how to design backpressure and retries, and shows how to test so you know exactly what the sender is being acknowledged for.

## 1. Span Path and Error Path

In a direct transmission path, the application sends OTLP to Jaeger v2. The receiver passes data through processors, and the exporter writes to storage. If each step returns results synchronously with no asynchronous buffers, errors from downstream layers can propagate back to the receiver and become the response returned to the application.

~~~text
Application / OTLP exporter
          |
          | 1. Export request
          v
     OTLP receiver
          |
          v
        Processor
          |
          v
   Jaeger storage exporter
          |
          v
     Storage backend

Storage write error
     |
     v
Exporter returns error
     |
     v
Processor/receiver returns error
     |
     v
OTLP response to application
~~~

The diagram illustrates the logical flow. In practice, processors or exporters may buffer data, dispatch in the background, or retry. In that case, the receiver may return success immediately after the data enters a buffer, before storage finishes writing. If an error occurs only after that point, there is no longer an open synchronous request to return the error to the application.

Therefore, clarify what each success response means:

- The receiver accepted the payload into memory.
- The Collector placed the payload into a queue.
- The Kafka broker acknowledged the record according to its acknowledgement configuration.
- The storage exporter wrote the data to the backend.
- The data is readable by the Query service.

These are distinct milestones. A pipeline can complete an earlier milestone without having completed a later one.

## 2. Error Propagation in a Synchronous OTLP Path

With direct OTLP/gRPC or OTLP/HTTP, the client sends an Export request and waits for a response. If the receiver invokes the downstream consumer synchronously and downstream returns an error before the receiver finishes, the receiver can return an error status to the client.

Example flow:

1. SDK creates a batch of spans.
2. OTLP exporter sends the batch to Jaeger v2.
3. OTLP receiver decodes the request.
4. Pipeline passes the batch to the storage exporter.
5. Storage backend returns a write error.
6. The error propagates back up the pipeline if components preserve the error.
7. Receiver returns an error response to the OTLP exporter.
8. SDK exporter decides to retry, log, or report failure according to its retry policy.

If the path is genuinely synchronous, this is the closest way for the application to know a write failed. However, each component's behavior must still be verified: a processor may hold batches in a buffer; an exporter may queue requests; an adapter may turn an error into partial success or a different response.

Not every internal error is returned verbatim to the client. The receiver may map errors to a gRPC status or HTTP status. The client typically receives only the status code and protocol-formatted error information, not necessarily the storage backend's stack trace.

### Illustrative Direct Pipeline Configuration

The example below shows the receiver, processor, and Jaeger storage exporter in the same traces pipeline:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: primary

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

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter]
      exporters: [jaeger_storage_exporter]
~~~

The memory backend is suitable only for examples or testing; data is lost when the process stops and cannot be used to prove production durability. For a real backend, configure the storage extension according to your Jaeger v2 release and corresponding driver. The example also omits the batch processor and exporter queue to keep the direct processing path clear. Whether a specific error propagates back to OTLP must still be verified against the deployed image and components.

## 3. When Can Errors Not Propagate Back?

An asynchronous boundary arises when a receiving layer acknowledges data before downstream layers finish their work. Beyond this boundary, late-occurring errors cannot be attached to the original request's response.

Common examples:

- The batch processor aggregates spans and sends them in the background.
- The exporter sending queue accepts requests and returns success before export completes.
- The Kafka exporter receives an acknowledgement from the broker before the consumer processes it.
- A message broker retains records within retention for later consumer processing.
- An intermediate service accepts requests and forwards them via a background job.

Example with Kafka:

~~~text
Application
   |
   | OTLP
   v
Collector producer
   |
   | produce record
   v
Kafka broker
   |
   | consumer reads later
   v
Jaeger v2 consumer pipeline
   |
   v
Storage backend

Application receives acknowledgement from the Collector/Kafka path.
A storage error occurring afterward cannot return to the already-closed OTLP request.
~~~

Once Kafka acknowledges a record, the producer knows the broker received the record according to the acknowledgement policy. That does not prove the Jaeger consumer has read it or storage has written it. Tracking through to storage requires metrics, logs, consumer offsets/lag, retries, and a separate reconciliation mechanism.

## 4. Distinguishing Immediate Errors from Post-Acknowledgement Errors

| Scenario | Can an error be returned to the sender? | How to handle |
|---|---|---|
| Receiver cannot decode request | Yes, in the current response | Client fixes payload or configuration |
| Processor rejects synchronously | Possible, if error returns before receiver finishes | Check status and root cause |
| Storage exporter returns error synchronously | Possible, if pipeline does not buffer asynchronously | Client retries if error is transient |
| Batch processor accepted batch then export fails | Usually cannot return to completed request | Monitor exporter errors and queue |
| Exporter queue accepted request then storage fails | Cannot return late error to old response | Retry inside Collector, alert on retry exhaustion |
| Kafka broker rejects produce before acknowledgement | Can propagate error back to producer | Retry per producer policy |
| Kafka acked but consumer fails to write storage | Cannot return to original application | Consumer retries, lag monitoring, and replay |
| Query does not show trace immediately after success response | Not necessarily a write error | Check eventual visibility, indexing, and ingest delay |

The definition of success must be tied to a specific acknowledgement milestone. If the product requires the application to consider spans stored only when storage completes, a synchronous path or a dedicated end-to-end confirmation protocol is needed. If queue-based buffering is acceptable, the application must understand that a success response only confirms acceptance into an intermediate layer.

## 5. Classifying Errors Before Retrying

Not all errors should be retried. They can be divided into three groups:

### Transient Errors

Examples:

- Storage timeouts due to traffic spikes.
- Backend temporarily unavailable during restarts or failovers.
- Network connection resets.
- Kafka broker temporarily disconnected.
- Rate limits recoverable after a wait period.

These errors can be retried with exponential backoff and jitter over a bounded period.

### Configuration or Permanent Errors

Examples:

- Incorrect endpoint or protocol.
- Authentication/authorization failure.
- Incompatible schema or encoding.
- Invalid payload.
- Storage schema not created or incompatible migration.
- A field or data rejected by policy.

Continuous retrying will not fix configuration errors. Report the error clearly, preserve evidence, and fix the configuration or data.

### Partial Errors

A request can be partially accepted. OTLP provides a partial success mechanism to report the count of rejected spans and associated information. Clients must distinguish a partial success response from a standard transport error. Do not assume the entire batch was stored merely because the RPC did not return a gRPC error; conversely, do not blindly retry the whole batch because doing so may resend spans that were already accepted.

Record the rejected span count, accompanying message, and client/receiver versions. If the rejected portion needs recovery, a procedure is required to identify which data remains salvageable and resend it without causing unintended duplicates.

## 6. Retries at the SDK and Retries at the Collector

Multiple retry layers may exist:

- SDK/OTLP exporter retries requests to the Collector.
- Collector exporter retries writes to storage or forwarding to the next backend.
- Kafka producer retries writes to the broker.
- Kafka consumer retries record processing or storage export.
- Storage driver retries read/write operations according to its own behavior.

Multi-tier retries can increase recovery probability for transient errors, but also amplify load when the backend is already overloaded. If every layer retries for a long time, requests persist longer, queues grow, and latency cascades.

Retry design must define:

1. Which error types are retryable.
2. Maximum retry count or total retry duration.
3. Initial interval, maximum interval, and backoff.
4. Jitter so multiple producers do not retry simultaneously.
5. Request deadlines and per-layer timeouts.
6. Behavior upon exhausting the retry budget.
7. How errors are reported or records preserved for investigation.

The retry policy of an OTLP client and the exporter helper are not necessarily identical. Use the configuration and semantics of the exact component. Do not assume an SDK retry setting controls retries in the Collector or Kafka consumer.

## 7. Backpressure: Slowing the Sender When the Pipeline Is Full

Backpressure is how downstream signals upstream that it cannot accept more data at the current rate. If storage is slow, the exporter queue fills; the Collector must then refuse or slow down acceptance rather than continuing to accumulate unbounded data in RAM.

A backpressure chain can look like this:

~~~text
Storage latency increases
       |
       v
Exporter processes slowly
       |
       v
Sending queue grows
       |
       v
Queue reaches limit
       |
       v
Collector stops accepting more
       |
       v
OTLP receiver returns error / rejects
       |
       v
SDK slows down or retries per policy
~~~

Backpressure can propagate to the application only if preceding layers maintain synchronous links or queues reject before acknowledging. If an intermediate layer has already accepted and returned success, downstream errors must be handled internally.

Do not configure unbounded queues. Oversized queues only delay filling up and can increase memory usage, wait times, recovery times, and the volume of data lost when a process fails. Choose queue capacity based on throughput, outage budget, and resources.

## 8. Batch Processor and Exporter Queue Alter Semantics

The batch processor groups spans by size or time to reduce exporter call counts. It improves performance but introduces buffered state in the pipeline. When the batch processor accepts data and returns before export, the original OTLP request may already be acknowledged. If export subsequently fails, the error is recorded at the Collector layer and cannot return to the previous client.

The exporter sending queue has similar semantics: once enqueue succeeds, the upstream producer can proceed. The queue can reside in RAM or use a persistent storage extension if supported by the component. A persistent queue improves survival across restarts, though it does not by itself guarantee data has been written to Jaeger storage.

Before enabling a queue, verify:

- Whether the exporter supports a sending queue.
- Whether the queue sits before or after retries per component semantics.
- Whether queue size is measured in requests, batches, or another unit.
- Whether the queue resides in RAM or persistent storage.
- Whether a disk queue has sufficient capacity and write permissions.
- When the queue is full, whether upstream receives an error or requests are dropped.
- When retries time out, whether records are dropped, reported as errors, or sent to a DLQ.

Do not copy another exporter's queue configuration onto the Jaeger storage exporter if that component does not support the schema. Check the configuration for your exact Jaeger v2 image and exporter.

## 9. Kafka Acknowledgement Is Not Storage Acknowledgement

When using Kafka as a buffer, separate three milestones:

1. **Producer acknowledgement:** the broker received the record according to acks and replication settings.
2. **Consumer processing:** the consumer read and processed the record.
3. **Storage acknowledgement:** the Jaeger storage exporter wrote the spans to the backend.

The producer receives acknowledgement at milestone 1. If storage fails at milestone 3, the original application cannot receive an error response for an already-ended request. The consumer must retry or hold the offset to reprocess.

Committing consumer offsets too early can lose data: if the offset is committed before durable storage writes and the process stops, Kafka will not redeliver that record to the consumer group. If committed after storage writes, a consumer crash between the two steps can cause the record to be reprocessed and create duplicates. This is the classic at-least-once trade-off.

Do not claim end-to-end exactly-once solely because Kafka producer idempotence or transactions are enabled. Kafka transactions do not automatically cover writes to Jaeger storage without dedicated coordination mechanisms.

## 10. Timeouts and Deadlines

A timeout limits how long one layer waits for a response. A deadline is the final point in time by which the entire request must finish. If timeouts across layers are misaligned, the following can occur:

- The SDK hits its deadline before the Collector finishes.
- The Collector keeps writing to storage after the client has disconnected.
- The client retries while the old request may still succeed in writing.
- Multiple layers simultaneously hit timeouts and retry, increasing load.
- Queues hold requests longer than the caller is willing to wait.

For example, the SDK waits at most 5 seconds while the Collector can retry storage for 30 seconds. The SDK may receive a timeout error at second 5 and resend, while the Collector continues processing the first request. Both executions may write data.

Design timeouts around the total latency budget. Each layer's timeout should align with upstream deadlines and retry policies. Do not allow internal retries to extend indefinitely after the caller has given up unless there is a durable queue with clear semantics.

## 11. Duplicates and Idempotency During Retries

Retries can create duplicates if the first request was written but the response was lost over the network. The client cannot tell whether storage succeeded, so it resends the same batch.

Sources of duplicates:

- Storage write succeeded, but the OTLP response timed out.
- Collector exporter retries after an error with an unknown commit state.
- Kafka consumer finished processing but had not committed the offset yet.
- Replaying from an older offset.
- Dual-writing to two topics or two pipelines during a migration.

Trace IDs and span IDs help identify the same span, but do not automatically assume every storage backend or Jaeger extension deduplicates identically. Verify the backend and version semantics. If the system requires duplicate prevention, a supported and tested idempotency or deduplication mechanism is needed.

In operations, log trace ID, span ID, topic/partition/offset, or request ID to distinguish retry-induced duplicates from two legitimate spans with similar content.

## 12. Persistent Queues and Durability Limits

A persistent queue can store requests on disk before the exporter processes them. Compared to a RAM-only queue, it helps retain data across certain restarts or process crashes. However, the guarantee depends on how the queue writes, flushes, fsyncs, the filesystem, volume, and node failure modes.

A persistent queue does not protect against all scenarios:

- Lost or corrupted volume.
- Disk full.
- Loss of both node and storage in the same failure domain.
- Queue records incompatible with a newer version.
- Data exhausting its retry budget and being dropped.
- Failure occurring before the request is written to the queue.
- An operator deleting a volume or replacing a pod without preserving the persistent volume.

If using queues on Kubernetes, define PVC, access mode, storage class, quotas, backups, and pod rescheduling behavior. A queue on an ephemeral filesystem does not become durable simply by being called a disk queue.

## 13. Jaeger Storage Errors and Upstream Responses

Jaeger v2 writes traces to backends through a storage extension/exporter. Errors can stem from:

- Backend unavailable.
- Authentication or TLS failure.
- Schema/index not created or incompatible.
- Rate limits, write timeouts, or exhausted connection pools.
- Disk full or backend write rejections.
- Query/storage extension pointing to the wrong backend or keyspace/index.

In a synchronous path, the exporter can return errors back to the pipeline and the receiver can return an error to the OTLP client. In an asynchronous path, errors are typically handled by retries/queues and show up in Collector logs/metrics. Do not assume all storage extensions share the same retry or error-propagation capabilities; verify the release's implementation and configuration.

If the storage write succeeded but Query does not yet see the trace, that may be indexing latency or eventual visibility. A successful export response does not guarantee the trace immediately appears in every search query. Distinguish write acknowledgement from query visibility.

## 14. Partial Success in OTLP

OTLP can respond to a request with partial success, indicating that some spans were rejected. This differs from a whole-request transport error. Applications must record the rejected spans field and accompanying message.

Key considerations:

- Do not treat a normal success status as proof that all spans in the batch were accepted.
- Inspect `partial_success` in the response if the client SDK exposes it.
- Do not blindly retry the entire batch when the response reports partial success.
- Record the rejected span count and investigate root causes in processors, validation, or the backend.
- Ensure the Collector's own telemetry can alert on rejected spans.

Partial success usually does not provide a complete list of rejected span IDs so the client can resend only the failed subset. Therefore, recovery strategies must rely on protocol and component semantics rather than guessing which spans were stored.

## 15. Observing Error Propagation

To see which layer stopped errors, track these signals:

| Layer | Signals to monitor | Question |
|---|---|---|
| SDK/exporter | Export failures, retry count, timeouts | Did the application receive errors? |
| OTLP receiver | Accepted/refused spans, request errors | Did the Collector receive the payload? |
| Processor | Dropped/refused spans, queue/batch state | Did any processor drop or hold the data? |
| Exporter | Send failures, retry attempts, queue size | Was the storage exporter able to write? |
| Kafka | Produce errors, acks, consumer lag, offsets | Did records reach the broker and consumer? |
| Storage | Write latency, timeouts, rejected writes | Did the backend acknowledge the write? |
| Query | Trace lookup and indexing delay | Is the trace queryable yet? |

Specific metric names depend on Collector, Jaeger, and exporter versions. Before writing alerts, inspect the live metrics endpoint and confirm labels/units.

Important alerts:

- Rising exporter failures.
- Sending queue nearly full or rising enqueue failures.
- Rising OTLP receiver refused spans.
- Kafka consumer lag exceeding the outage budget.
- Increasing storage write latency/timeouts.
- Persistent queue disk usage nearing capacity.
- Occurrence of partial success/rejected spans.
- Unusual drop in trace ingestion while application traffic remains steady.

## 16. Investigation Procedure When the Application Receives Success but Traces Do Not Appear

1. Record the trace ID and request timestamp.
2. Determine whether the OTLP response was full success or partial success.
3. Determine whether the Collector returns success after storage writes or after enqueuing.
4. Check the batch processor and exporter sending queue.
5. If Kafka is used, inspect records, partitions, offsets, and consumer groups.
6. Check consumer lag, decode errors, and retries.
7. Check storage exporter errors and backend write outcomes.
8. Check query/index visibility and time range.
9. Reconcile accepted/refused spans against the number of spans exported by the application.
10. Record the last acknowledgement milestone achieved.

If the application receives success as soon as Kafka acks, a downstream storage failure is not an error lost on the return path; it lies beyond the acknowledgement boundary and must be handled at the consumer. If the application receives success from a direct synchronous path yet storage lacks the data, check whether a component buffered or translated it into partial success.

## 17. Designing Retries Without Amplifying Incidents

When storage is overloaded, retries from SDKs, Collectors, and consumers can simultaneously increase load. Principles:

- Use exponential backoff with jitter.
- Cap total retry duration.
- Distinguish retryable from permanent errors.
- Bound queues and alert on queue pressure.
- Do not infinitely retry invalid payloads.
- Tune concurrency to match storage capacity.
- Avoid multiple retry layers with uncoordinated budgets.
- Use circuit breaking or admission control if supported by components.
- When retries are exhausted, log errors and transition to a defined recovery procedure.

Do not increase retry duration without checking retention and capacity. A queue may hold data longer than Kafka retention or longer than the backend retains sufficient disk space. Establish an end-to-end outage budget for each layer.

## 18. Intentional Failure Testing

A pipeline's error propagation can be considered well-understood only after testing failure modes. Use a staging environment and synthetic trace data; never induce failures in production just to test.

| Test | How to inject fault | Outcome to verify |
|---|---|---|
| Receiver unavailable | Stop OTLP endpoint | SDK receives error and retries per policy |
| Synchronous storage unavailable | Block backend connection in test | Determine whether error returns in OTLP response |
| Storage fails after queue | Make backend reject after queue accepts data | Queue retries, metrics/logs report errors; sender was already acknowledged at enqueue |
| Queue full | Reduce capacity or stop consumers | Enqueue failures/backpressure observed |
| Kafka unavailable | Pause broker in test | Producer receives error if unacked |
| Consumer stopped | Scale consumer to 0 | Lag grows, records remain within retention |
| Poison message | Send malformed encoding payload | Consumer does not stall forever or clear runbook exists |
| Response timeout | Slow storage beyond deadline | Check for duplicates caused by retries and old requests |
| Partial success | Send batch with item rejected under test conditions | Client records rejected count |
| Collector restart | Restart while queue holds data | Verify surviving data per queue/volume type |

For each test, record:

- Sample trace ID/span ID.
- Send timestamp and received response.
- Final layer confirming success.
- Retry count, queue depth, and lag.
- Whether the data ultimately appears in Jaeger.
- Whether any duplicates or lost spans occurred.

## 19. End-to-End Design Checklist

Before production, verify:

- Success acknowledgement is defined at every boundary.
- Synchronous and asynchronous paths are clearly identified.
- OTLP partial success is distinguished from transport errors.
- Synchronous storage errors propagate back to the receiver as intended.
- Retries apply only to transient errors and are bounded.
- Deadlines across SDK, Collector, and backend do not conflict.
- Batch/exporter queues have explicit capacity and full-queue behavior.
- Persistent queues use tested durable storage.
- Kafka acks are distinguished from storage acknowledgements.
- Consumers commit offsets only after a defined processing milestone.
- Duplicates/replays are either tolerated or controlled.
- Alerts exist for rejected spans, exporter errors, queue pressure, and consumer lag.
- A DLQ or poison message handling procedure is in place if needed.
- Restarts, timeouts, backend outages, and queue-full scenarios have been tested.
- Runbooks specify which data is recoverable and which data may be lost.

## 20. Conclusion

Propagating write errors back to the sender is feasible only when errors occur while the synchronous request is still open and every component along the path returns errors instead of acknowledging early. Batch processors, exporter queues, and Kafka introduce asynchronous boundaries: the sender can receive success when data is merely buffered or broker-acknowledged, whereas subsequent storage errors must be handled through retries, queues, offsets, replays, and internal alerting.

In Jaeger v2, precisely define the meaning of every acknowledgement from the OTLP receiver to storage. Classify errors, set retry budgets and backpressure, control queue/consumer offsets, handle partial success, and measure post-write queryability. Only by testing failure modes end-to-end across the pipeline can operations teams know where data was accepted, to whom errors propagate, and how to recover when the backend cannot write traces.
