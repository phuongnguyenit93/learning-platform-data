# Exporter Queues, wait_for_result, and Response Timing

In a Jaeger v2 pipeline, an exporter can write traces directly to storage or place data into a queue for workers to send later. When queuing is enabled, the `wait_for_result` option determines whether the export call waits for the processing outcome of the queued item or returns immediately once enqueued. This difference affects when the caller receives a response, how errors propagate back to the receiver, and how much backpressure the pipeline applies.

A success response must therefore be interpreted relative to its acknowledgement boundary. It may mean only that data was accepted into the queue; or that the exporter finished sending to the backend per the component's contract. Nor does it necessarily mean the trace is immediately searchable in Jaeger UI, as the backend may still need to refresh or finish internal processing. Evaluating data durability requires knowing exactly where the queue sits, whether it resides in memory or durable storage, and when the response is returned.

## 1. Where Does the Exporter Queue Sit in the Pipeline?

Jaeger v2 uses an architecture based on the OpenTelemetry Collector. Applications send spans via OTLP to a receiver; data flows through processors and reaches an exporter that writes to trace storage or forwards to another system.

When the exporter has a sending queue, the high-level processing flow is:

~~~text
Application / OTLP client
          |
          v
Jaeger v2 receiver
          |
       processors
          |
          v
     Exporter API
          |
       enqueue
          |
          v
    Sending queue
          |
     worker consumers
          |
          v
  Backend exporter request
          |
          v
 OpenSearch / Elasticsearch /
 other storage backend
~~~

The queue decouples data ingestion rate from backend send rate. When the backend is slow, the exporter can continue accepting work until the queue reaches its limit. Workers dequeue items, perform exports, and handle retries per configuration.

The queue may be in-memory or backed by a storage extension for persistence. Configuration details and component support depend on the OpenTelemetry Collector components packaged in the running Jaeger v2 distribution. Not all exporters or binaries support the same queue fields.

## 2. Distinguishing Enqueue Acknowledgement from Export Completion

When a sending queue is enabled, two milestones generally need to be distinguished:

- **Enqueue acknowledgement:** the exporter accepted the item and placed it into the queue.
- **Export completion:** a worker sent the data and received a result from the backend per the exporter's contract.

If `wait_for_result` is false, the export call can return once enqueue succeeds. The caller does not wait for workers to finish. If `wait_for_result` is true, the export call waits for the outcome of the enqueued item; success or failure from sending can propagate back to the caller.

| State | `wait_for_result=false` | `wait_for_result=true` |
|---|---|---|
| Queue receives data | Caller can receive success after enqueue | Caller continues waiting |
| Worker sends to backend | May still be processing after caller received success | Caller waits for processing result |
| Backend returns error | Typically handled in worker; cannot alter already-returned response | Can be returned via export call if component supports result propagation |
| Caller latency | Typically lower, close to enqueue duration | Includes queue wait and export/retry duration |
| Backpressure | Often propagates less upstream until queue fills | Often propagates more clearly because caller waits |

These are general semantics of queued exporters based on exporter helper implementations supporting `wait_for_result`. Verify exact fields and behavior in your component/version. An exporter with a custom queue implementation may have a different contract.

## 3. wait_for_result=false: Returning After Enqueue

With `wait_for_result=false`, the exporter typically acknowledges the call once data is successfully placed into the queue. Workers may not have started sending to the backend when the response returns.

Example:

1. Receiver gets an OTLP batch.
2. Processor hands the batch to the exporter.
3. Exporter adds the batch to the queue.
4. Exporter returns success to the caller.
5. Worker dequeues the batch.
6. Worker sends the batch to OpenSearch/Elasticsearch.
7. Backend returns the write outcome; on retryable errors, the exporter may retry per policy.

In this case, success in step 4 confirms only enqueue. If the worker later hits an error, the response in step 4 cannot change to a failure. Errors must be observed via retry metrics, exporter logs, queue state, or other signals.

The advantage is lower caller wait time and better absorption of short bursts. The risk is that upstream already received success while data is still pending processing. If the queue is in-memory only and the process stops abruptly, unsent items can be lost.

Do not treat an enqueue success response as proof that traces are durably saved in storage.

## 4. wait_for_result=true: Waiting for the Queued Item's Outcome

With `wait_for_result=true`, the export call blocks until a worker processes the corresponding item and returns a result. Response time can include:

- Time waiting for a slot in the queue.
- Time for a worker to pick up and process the batch.
- Time to send the request to the backend.
- Retry time if transient errors occur.
- Time waiting for the backend's final response.

When the backend is healthy and the queue is short, wait time stays close to backend write latency plus minor queue overhead. When the backend is slow or queue backlog is large, responses can take substantially longer.

When the exporter returns a final error, the caller receives that error and upstream pipeline layers have an opportunity to retry or report failure upstream. This holds only if preceding receiver/processor layers preserve and propagate acknowledgements synchronously; an asynchronous processor or another queue boundary can alter where errors are observed.

`wait_for_result=true` does not make a queue durable on its own. It controls whether the caller waits for processing results; durability depends on queue storage, the backend, and other write mechanisms.

## 5. When Responses Propagate Back Through the Pipeline

In a Collector pipeline, the receiver typically invokes the downstream consumer and receives the outcome when downstream processing returns. If the exporter returns success right after enqueue, that success can propagate back to the receiver even while the backend write is still pending. If the exporter waits for results, backend errors can propagate back through synchronous layers.

Timing diagram:

~~~text
wait_for_result=false

Receiver -> Processor -> Exporter enqueue -> return success
                                |
                                +---- Worker -> Backend write later


wait_for_result=true

Receiver -> Processor -> Exporter enqueue -> wait for worker
                                               |
                                               v
                                         Backend write
                                               |
                                  success/error returned back
                                               |
                                               v
                                      Receiver response
~~~

Actual error paths also depend on the batch processor, retry processor, receiver protocol, and how components implement acknowledgement. Do not infer the OTLP client's response from a single exporter field without checking the entire pipeline.

A trace may traverse multiple queues: SDK batch processor, Collector exporter queue, Kafka, and internal queues of the storage backend. Each queue creates a separate ingestion boundary. Explicitly document which response confirms data at which boundary.

## 6. In-Memory Queues vs. Persistent Queues

`wait_for_result` and queue durability are independent concepts.

| Queue type | Where data persists | Behavior on process restart |
|---|---|---|
| In-memory queue | Process RAM | Unprocessed items can be lost when process stops |
| Persistent queue | Configured storage extension or durable mechanism | Can recover items after restart if storage and checkpoints function properly |

Persistent queues commonly use a storage extension such as file-backed storage when supported by the component and distribution. Check how the queue writes data, flushes, checkpoints, recovers, and enforces disk limits. Never assume a persistent queue protects data against all failures: disks can fail, filesystems can fill up, volumes may not remount, or queue data can corrupt.

A configuration with `wait_for_result=true` and an in-memory queue can still lose pending items if the process is killed after a response was returned at another boundary. Conversely, a persistent queue with `wait_for_result=false` can retain data across restarts while callers still receive success before the backend finishes writing. The two options solve different problems.

## 7. Example Sending Queue Configuration

The following example illustrates common configuration concepts in the exporter helper:

~~~yaml
exporters:
  otlp:
    endpoint: trace-backend:4317
    sending_queue:
      enabled: true
      num_consumers: 8
      queue_size: 5000
      wait_for_result: true
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m

extensions:
  file_storage:
    directory: /var/lib/otelcol/queue
~~~

This is a conceptual example, not a configuration you can apply verbatim to every Jaeger v2 exporter. Exporter names, storage extensions, field locations, `queue_size` units, and `wait_for_result` support depend on component/version. Some Jaeger storage exporters may not use the exporter helper or expose the same fields as the example.

Before deploying:

1. Identify your Jaeger v2 version and distribution.
2. Confirm the exporter in use supports a sending queue.
3. Verify the schema includes `wait_for_result` and check its default value in that version.
4. Confirm the storage extension is supported and declared in `service.extensions`.
5. Determine whether `queue_size` counts requests, items, or bytes.
6. Check write permissions, disk capacity, and volume persistence.
7. Test to verify response timing and how errors are returned.

## 8. Queue Capacity and Wait Time

Queues must be large enough to absorb bursts, but should not be treated as a cure for chronic backend under-throughput. If enqueue rate exceeds worker processing rate, backlog grows.

Let:

- `Q` be the number of pending items.
- `C` be the combined processing rate of all workers, in items/second.
- `I` be the new enqueue rate, in items/second.

If `C` is greater than `I`, backlog can shrink. If `C` equals or is less than `I` over a sustained period, the queue cannot drain on its own.

Approximate queue wait time can be estimated as:

\[
W_q \approx \frac{Q}{C}
\]

This is a simplified model; batch size, processing time distribution, and worker count affect the outcome. If a queue holds 4,000 pending batches and workers process 200 batches/second in total, estimated wait time is around 20 seconds, excluding current batch write time and retries.

With `wait_for_result=true`, queue wait becomes part of caller latency. With `wait_for_result=false`, callers may avoid waiting that duration, yet the backlog still exists and risks hitting capacity.

## 9. Queue Size Is Not Always Span Count

`queue_size` may be measured in requests, items, or bytes depending on the exporter helper and version. A queue of 1,000 requests does not mean it holds only 1,000 spans; each request can carry a batch with vastly different span counts.

When sizing capacity, determine:

- Which queue sizer is active.
- Average and high-percentile span counts per batch.
- Serialized batch size.
- Memory overhead of objects and encoding.
- Number of consumers and concurrency.
- Burst ingestion rate and how long the backend may be slow.
- Disk capacity if using a persistent queue.

If the queue measures by requests yet batch size grows 10x, required memory/disk can surge even though request-based queue utilization looks unchanged. Monitor both queue occupancy and process memory/disk to avoid under-sizing.

## 10. Backpressure and Full-Queue Behavior

When the queue is full, the exporter cannot accept more work normally. Behavior depends on configuration and implementation: it may block the caller, return an error, or apply a custom overflow policy.

Some exporter helpers offer a `block_on_overflow` option controlling whether enqueuing waits for space or fails when the queue is full. Field names and semantics must be verified per version. If the queue does not block and returns an error, the receiver can receive an export error if acknowledgements remain synchronous. If the queue blocks, caller latency increases and backpressure propagates upstream.

Backpressure is beneficial when it prevents the system from accepting data beyond capacity. However, if upstream lacks retries or its own buffer, backpressure can cause the application/SDK to drop telemetry. Monitor end-to-end:

- Receiver accepted/refused requests.
- Exporter enqueue failures.
- Queue utilization and queue-full events.
- Upstream retries and dropped telemetry.
- Worker throughput and backend rejections.

Do not set an unbounded `queue_size` to avoid queue-full errors. That can exhaust process RAM or disk and make incidents far worse.

## 11. Retries and Final Error Semantics

Exporters typically retry errors classified as transient. For instance, backend overload or network timeouts may recover after backoff. Configuration errors or invalid data such as mapping conflicts cannot be resolved by retrying.

A retry policy typically includes:

- `initial_interval`: wait before the first retry.
- `max_interval`: cap on wait time between retries.
- `max_elapsed_time`: total maximum retry duration.
- Exponential backoff and jitter to prevent synchronized retry storms.
- Retryable vs. non-retryable classification per component.

With `wait_for_result=true`, the call can wait for the entire retry window of that item before receiving a final result, depending on implementation. That can cause very long responses if `max_elapsed_time` is large. With `wait_for_result=false`, callers may already have received enqueue success while workers keep retrying; final failures must be detected via telemetry and logs.

When retries expire, items may be removed from the queue and recorded as errors. Define the post-exhaustion policy: drop, dead-letter if supported, or forward errors to another component. Never assume a queue retains failed items forever.

## 12. Queues, Retries, and Duplicate Data

If a worker sends a batch to the backend and the backend writes successfully yet the response is lost on the network, the exporter cannot know the outcome and retries. This creates the possibility of resending data the backend already received.

Duplicate impact depends on how the storage exporter generates document IDs and how the backend processes index operations. If IDs are stable and operations are idempotent, retries may overwrite the same document; if new IDs are generated each time, duplicate records can appear. Verify your specific adapter instead of assuming all trace stores share identical semantics.

`wait_for_result` does not eliminate duplicates. It only controls whether the caller waits for queue processing outcomes. Controlling duplicates requires checking retry semantics, document identity, offset commits if Kafka is used, and how the backend handles repeated writes.

## 13. Response Timing and Durability Boundaries

A pipeline can have several success milestones:

| Milestone | What is confirmed | What is not necessarily confirmed |
|---|---|---|
| SDK batch receives span | SDK accepted span into batch processor | OTLP export reached receiver |
| OTLP receiver success | Receiver/pipeline returned success per downstream contract | Backend trace stored durably |
| Exporter enqueue success | Queue accepted the item | Worker sent to backend |
| Export completion | Exporter received success from backend | Document immediately searchable |
| Backend write acknowledgement | Backend confirmed write per contract | Search refresh completed |
| Search visibility | Trace found via query | Long-term backup/replication satisfies all requirements |

Not every deployment exposes distinct milestones or metrics for each one. This table is a mental model for identifying questions to verify. Clearly document which success response acts as the upstream acknowledgement.

For high durability requirements, determine the minimum confirmation upstream needs: enqueue, persistent queue write, or backend write completion. Also factor in latency and backpressure impacts when choosing `wait_for_result`.

## 14. Monitoring the Exporter Queue

A queue dashboard should reflect both queue state and backend send outcomes:

| Group | Signals to monitor | Meaning |
|---|---|---|
| Queue occupancy | Queue size and capacity | Buffer utilization |
| Enqueue | Enqueued requests, enqueue failures | Ingestion acceptance |
| Worker | Active consumers, processing throughput | Processing capacity |
| Queue delay | Queue wait/processing duration if exposed | How long data waits |
| Export | Export duration, backend errors | Storage write health |
| Retry | Retry count, retry exhaustion | Whether backend/network errors are transient or prolonged |
| Drop | Failed/dropped items | Data not forwarded |
| Runtime | Memory, disk, restart count | Risk of queue exhausting resources |

Exact metric names differ by Collector version, exporter, and Jaeger distribution. Use live metrics endpoints/logs to confirm names and units; do not copy dashboards from other components without verification.

Useful alerts:

- Sustained high queue utilization.
- Queue steadily growing while worker throughput stays flat.
- Non-zero enqueue failures or dropped spans.
- Rising retry exhaustion.
- Export duration or backend rejections exceeding thresholds.
- Persistent queue disk approaching full.
- Process restarts while queue still holds a backlog.

## 15. Testing wait_for_result in Staging

Verify semantics using fixture traces with known trace IDs:

1. Send a small batch while the backend is healthy; record export request time and when the trace appears in storage.
2. Enable `wait_for_result=false`, introduce controlled backend latency, and compare when the caller receives success against when the backend writes.
3. Repeat with `wait_for_result=true` and measure caller latency.
4. Fill the queue in a test environment to observe blocking or enqueue errors.
5. Induce a retryable backend error and observe retries, queue occupancy, and responses.
6. Induce a permanent error such as a mapping mismatch in a test index to verify retry exhaustion.
7. Restart the process while the queue holds a backlog; compare in-memory vs. persistent queues if supported.
8. Query the trace by ID and verify span count, attributes, and duplicates.
9. Record response timestamps across SDK/receiver/exporter/backend to establish acknowledgement boundaries.

Never inject faults or fill production queues for testing. Use test storage/indices, bounded load, and dedicated trace IDs. Compare results against the exact Jaeger v2 and exporter versions running.

## 16. Common Pitfalls

| Symptom | Possible cause | Remediation |
|---|---|---|
| Caller gets success yet trace is missing in Jaeger | `wait_for_result=false` only confirmed enqueue; worker/backend failed later | Inspect queue, retries, worker logs, and backend |
| `wait_for_result=true` slows OTLP responses | Queue backlog, backend latency, or prolonged retries | Measure queue wait/export duration and review timeouts |
| Restart loses pending traces | Queue resides only in memory | Use a supported persistent queue and test recovery |
| Queue stays full even after backend recovers | Consumer throughput is lower than ingestion | Increase worker/storage capacity or reduce ingestion cleanly |
| Exporter reports success yet some spans are missing | Partial failures or batch/item-level errors ignored | Verify exporter contract and per-item outcomes |
| Retries climb continuously | Backend overload, network issues, or permanent error | Classify errors, inspect backend, and tune retry policy |
| Traces appear delayed in UI | Backend refresh or query visibility delay | Distinguish write acknowledgement from search visibility |
| Rapid memory growth | Request-based sizer with huge batches or oversized queue capacity | Measure bytes/batch, memory, and adjust capacity |
| Duplicate data after retries | Backend wrote successfully but response was lost; retry resent | Verify document IDs and adapter idempotency |
| Queue fails to recover after restart | Persistent storage unmounted or queue state corrupted | Check storage extension, volume, and recovery logs |

## 17. Best Practices

- Clearly establish whether success responses occur at enqueue or export completion.
- Verify whether `wait_for_result` is supported by your component/version and what its default is.
- Separate `wait_for_result` from queue durability; choose persistent storage if backlogs must survive restarts.
- Measure queue size using the right sizer: requests, items, or bytes.
- Choose queue capacity based on bursts, memory/disk, and expected outage durations.
- Monitor queue occupancy, worker throughput, enqueue failures, retry exhaustion, and dropped spans.
- Classify retryable vs. permanent errors; use bounded backoff.
- Verify overflow behavior and how backpressure propagates to receiver/SDK.
- Inspect bulk/item-level errors when the backend writes in batches.
- Distinguish backend write acknowledgement from refresh/search visibility.
- Test restarts, backend outages, full queues, and retry exhaustion in staging.
- Keep fixture trace IDs to confirm data is truly stored and queryable.
- Verify schemas, components, and semantics in your deployed Jaeger v2 distribution.

## 18. Summary

An exporter queue decouples data ingestion from sending to the backend. When `wait_for_result=false`, callers can receive success right after enqueue while workers are still writing or retrying. When `wait_for_result=true`, callers wait for the queued item's processing outcome and can receive final export errors, though latency and backpressure increase alongside queue wait and backend response time.

`wait_for_result` does not determine whether a queue is durable. In-memory queues can lose pending items when processes stop; persistent queues can recover if the storage extension, volume, and checkpoints work correctly. In Jaeger v2, verify your actual exporter's contract, measure queue/workers/retries, distinguish enqueue acknowledgement from backend writes and search visibility, and test outages and restarts in staging. Only by understanding these acknowledgement boundaries can you accurately interpret success responses and evaluate trace pipeline durability.
