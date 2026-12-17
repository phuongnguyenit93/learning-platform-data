# Message Broker Prefetch and In-Flight Message Counts

Message brokers decouple producers from consumers and absorb load fluctuations with queues. However, the broker protects only part of your resources. When a consumer receives messages faster than it can process them, messages accumulate in client buffers, executor queues, or unacknowledged delivery lists. Those messages retain heap, buffers, threads, connections, and potentially database transactions or network resources.

**Prefetch** caps how many deliveries the broker may send before the consumer acknowledges earlier ones. It bounds messages in flight, yet it does not equal the number of workers actively processing. If prefetch exceeds concurrency plus queue capacity, many messages sit waiting in consumer memory. If prefetch is too small, workers may sit idle while messages remain in the broker.

Consumer design must coordinate at least four bounds:

- Number of messages delivered by the broker but not yet acknowledged.
- Number of workers processing concurrently.
- Number of tasks allowed to wait in internal queues.
- Total payload bytes and object graphs retained by the consumer.

Within **RUNTIME_RESOURCE_MANAGEMENT**, this lesson covers delivery lifecycles, prefetch/QoS, unacked messages, worker concurrency, bounded queues, ack/requeue, backpressure, memory budgets, shutdown, and metrics. RabbitMQ serves as the primary example; Kafka and SQS use different throttling mechanisms that must be distinguished.

## Learning objectives

After this lesson, learners can:

- Distinguish ready, delivered/unacked, locally queued, and actively processing messages.
- Explain prefetch and QoS in RabbitMQ.
- Distinguish per-consumer limits from channel-level prefetch.
- Size prefetch from worker concurrency, queue capacity, and processing duration.
- Estimate in-flight message counts and memory budgets.
- Acknowledge after work completes durably.
- Handle nacks, requeues, dead-letter queues, and poison messages.
- Avoid incorrect out-of-order acknowledgements under parallel processing.
- Apply backpressure and load limits across multiple consumers.
- Contrast RabbitMQ prefetch with Kafka poll/fetch and SQS visibility timeouts.
- Stop consumers and drain in-flight tasks safely.
- Monitor ready/unacked counts, worker queues, ack rates, redeliveries, and memory.

## 1. Message lifecycle inside a consumer

A message typically moves through several states from producer publish to consumer acknowledgement:

~~~mermaid
flowchart TD
    A["Producer publish"] --> B["Broker queue: ready"]
    B --> C["Broker delivers to consumer"]
    C --> D["Client receives message: unacked"]
    D --> E["Local worker queue"]
    E --> F["Worker processes"]
    F --> G{"Outcome"}
    G -->|Durable success| H["ACK"]
    G -->|Retryable error| I["NACK / retry policy"]
    G -->|Unprocessable error| J["Dead-letter"]
    H --> K["Broker removes delivery from unacked"]
    I --> B
    J --> L["DLQ / quarantine"]
~~~

Separate three concepts:

- **Ready:** message remains in the broker and has not been delivered to a consumer.
- **Unacked/in-flight:** broker has delivered the message but has not received a valid acknowledgement.
- **Actively processing:** an application worker is executing business logic for the message.

A message can be unacked while still sitting in a local queue before processing starts. Conversely, if the application acks too early, the message leaves unacked even while the worker is still processing it.

### 1.1. Why unacked counts matter for resources

Unacked messages can hold:

- Payload `byte[]` or client-library buffers.
- Deserialized objects and associated object graphs.
- Delivery metadata, headers, correlation IDs, and tracing contexts.
- Tasks/`Runnable`s inside executor queues.
- References to connections/channels or callbacks.
- Transactions, files, response bodies, or dependency resources in active use by workers.

If a consumer pulls too many messages at once, heap climbs and queue latency lengthens. If it acks before processing completes, the broker treats the message as done and unacked count no longer bounds real work.

## 2. Prefetch and QoS in RabbitMQ

In RabbitMQ, consumer acknowledgements and prefetch work together to cap unacknowledged deliveries. With manual acknowledgement, the broker stops sending beyond the configured prefetch limit for the consumer/channel until earlier deliveries are acknowledged or otherwise released from the unacked state.

### 2.1. Prefetch count

Prefetch count is the maximum outstanding deliveries permitted within the QoS scope. Example:

~~~java
channel.basicQos(20);
~~~

With the RabbitMQ Java client, the `basicQos(int)` overload sets per-consumer prefetch (`global=false`). Once a consumer has 20 unacked messages, the broker pauses sending more to that consumer. When the consumer acks one message, a slot opens for the next delivery.

In RabbitMQ, a prefetch count of 0 means unlimited. Never use 0 to disable prefetch on consumers with large payloads or long processing times unless another strict limit bounds intake.

### 2.2. Per-consumer vs. channel-level prefetch

RabbitMQ supports two QoS scopes:

| Setting | Scope of limit |
|---|---|
| `basicQos(prefetch, false)` | Each consumer on the channel has its own limit |
| `basicQos(prefetch, true)` | One limit shared across all consumers on the channel |

`basicQos(prefetch)` corresponds to per-consumer scope in the RabbitMQ Java client. With multiple consumers on the same channel, per-consumer prefetch applies individually to each consumer. Channel-level QoS can enforce an additional shared cap across the channel.

For example, a channel has 4 consumers, each with prefetch 10: total unacked can reach roughly 40 unless a lower channel-level limit applies. If each consumer uses a separate channel, total service-wide unacked also scales with channel count and replica count.

Do not confuse a channel-level limit with a service-wide or cluster-wide limit. To bound the whole service, sum consumers across all connections/channels/replicas or add application-level admission control.

### 2.3. Manual ack vs. auto ack

With manual acknowledgement:

~~~java
channel.basicConsume(queueName, false, deliverCallback, cancelCallback);
~~~

Passing `false` requires the consumer to acknowledge explicitly. The broker keeps deliveries unacked until the application acks/nacks/rejects or the channel closes.

With auto acknowledgement, the broker marks a delivery done as soon as it is sent to the consumer. The broker does not wait for workers to finish. Auto ack therefore cannot bound in-flight work during slow processing and risks losing messages if the process crashes after receipt but before completion.

For reliable processing or long-held resources, manual ack is normally appropriate. However, manual ack requires clear timeouts, retries, idempotency, and dead-letter policies.

## 3. Prefetch is not the number of running workers

Suppose a consumer has:

- 8 parallel workers.
- A local queue with capacity 24 tasks.
- Prefetch set to 32.

At most roughly 8 messages are actively processing and up to 24 wait in the local queue. If the client library buffers additional deliveries prior to callback handoff, they still count toward the broker's prefetch cap.

Basic relationship:

\[
N_{\text{unacked}} \le P
\]

Where P is per-consumer prefetch. If each delivery is handed off to a worker executor and not acked until processing completes, configure compatible bounds:

\[
P \le C + Q + R
\]

Where:

- C: concurrent worker count.
- Q: local queue capacity for waiting deliveries.
- R: finite capacity of any internal client-library dispatch buffer; if callbacks hand off immediately with no backlog at that layer, R can be treated as 0.

If multiple consumers share one executor, sum prefetch across all consumers before sizing queue capacity.

### 3.1. Prefetch too large

- Client receives and retains many payloads in heap.
- Many unacked messages wait long before workers start them.
- One consumer can hoard most messages, starving sibling consumers.
- When a consumer dies, the broker must redeliver a huge batch.
- Memory pressure and GC climb, slowing processing further.

### 3.2. Prefetch too small

- Workers sit idle waiting for the broker to push the next delivery.
- Network round trips and ack latency limit throughput.
- A consumer may lack enough buffered work to smooth out processing-time variance.

### 3.3. Should prefetch equal worker count or be higher?

If processing time is steady, starting prefetch near worker count is easy to reason about. If processing time varies, setting prefetch slightly higher keeps workers busy when some messages run slow. Any excess must fit within your local queue capacity and memory budget.

There is no universal optimal number. Measure worker utilization, queue wait, payload sizes, processing latency, and backend capacity before increasing it.

## 4. Estimating concurrency and prefetch

### 4.1. Using Little's Law

A practical estimate is:

\[
N \approx \lambda \times W
\]

Where:

- λ: target throughput, in messages/second.
- W: average processing duration, in seconds.
- N: average in-flight messages needed to sustain that throughput.

Example: target 200 messages/second with 50 ms average processing time:

\[
N \approx 200 \times 0.05 = 10
\]

Roughly 10 concurrent tasks are needed to achieve that throughput assuming no other bottlenecks. You might start with 10–12 workers and measure. Prefetch can sit slightly above worker count to absorb jitter, staying within queue and memory budgets.

Little's Law describes steady state; it does not prove the backend can handle that throughput. If each message needs a database connection and the DB allocates only 6 connections to the consumer, setting 20 workers only increases connection acquisition wait.

### 4.2. Summing across multiple consumers

Suppose:

- 3 replicas.
- 2 channels per replica.
- 2 consumers per channel.
- Prefetch 16 per consumer.

Theoretical maximum unacked deliveries:

\[
3 \times 2 \times 2 \times 16 = 192
\]

This excludes ready messages still in the broker and does not mean 192 workers are executing. It shows up to 192 deliveries can be pinned across all consumers when prefetch scopes are independent.

### 4.3. Calculating a byte-based memory budget

Prefetch count bounds message count, not total bytes. A 1 KiB message and a 20 MiB message have vastly different resource footprints.

Conservative estimate:

\[
B_{\text{in-flight}} \approx P \times S_{\text{budget}} \times E
\]

Where:

- P: prefetch count.
- S_budget: representative payload size at p95/p99 or hard max.
- E: expansion factor from deserialization, object graphs, copies, and buffers.

For example, prefetch 20, a 2 MiB payload budget, and an expansion factor of 2.5 can pin roughly 100 MiB for a single consumer. This is a budgeting estimate, not an exact measurement.

When payload sizes vary widely, cap per-message size and total pending bytes. Use a byte-weighted semaphore or stream large payloads to disk/object storage instead of materializing them in heap.

## 5. Handing off deliveries to a bounded worker pool

Never receive deliveries and push them into an unbounded executor queue. When workers slow down, the queue grows until heap comes under pressure.

A consumer can combine:

- Finite worker count C.
- Finite queue capacity Q.
- Prefetch P not exceeding C + Q + R.
- Manual ack after durable completion.
- Ack commands serialized on the channel's owner thread.

### 5.1. Configuration example

~~~java
int workers = 8;
int queueCapacity = 16;
int prefetch = workers + queueCapacity;

ThreadPoolExecutor processingPool = new ThreadPoolExecutor(
        workers,
        workers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        new ThreadPoolExecutor.AbortPolicy());

channel.basicQos(prefetch); // RabbitMQ: per-consumer
~~~

This assumes callbacks hand off immediately with negligible dispatch backlog (R ≈ 0) and the executor is dedicated to this consumer. If multiple consumers submit to a shared executor, sum prefetch and use total worker/queue capacity instead of per-consumer math.

### 5.2. Acknowledging after worker completion

Pseudocode showing delivery handoff and serialized acks:

~~~java
DeliverCallback callback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    byte[] body = delivery.getBody();

    try {
        processingPool.execute(() -> {
            ProcessingResult result;
            try {
                processAndCommitBusinessEffect(body);
                result = ProcessingResult.success();
            } catch (Exception failure) {
                result = ProcessingResult.failure(failure);
            }

            channelOwner.execute(() -> {
                try {
                    if (result.isSuccess()) {
                        channel.basicAck(tag, false);
                    } else {
                        // Configure dead-letter/retry routing.
                        channel.basicNack(tag, false, false);
                    }
                } catch (IOException channelFailure) {
                    closeChannelAndRecover(channelFailure);
                }
            });
        });
    } catch (RejectedExecutionException overloaded) {
        channelOwner.execute(() -> {
            try {
                // Do not requeue immediately in a hot loop.
                channel.basicNack(tag, false, false);
            } catch (IOException channelFailure) {
                closeChannelAndRecover(channelFailure);
            }
        });
    }
};
~~~

This pseudocode illustrates ownership; `channelOwner` is a serial executor/thread responsible for invoking channel methods. Never invoke a channel concurrently from multiple worker threads. `basicAck`, `basicNack`, `basicCancel`, and `close` must follow the client library's threading contract. `channelOwner`'s queue must also be bounded; since each delivery emits at most one ack command, capacity should match outstanding deliveries, and shutdown must drain or close the channel if acks cannot be sent.

In the example, `basicNack(..., requeue=false)` is only safe when the broker has a configured dead-letter exchange or retry route; otherwise the message can be discarded. Production code must explicitly choose policies for business errors and overload errors.

### 5.3. Why not ack right after submit?

If you ack right when submitting to the executor queue:

1. The broker drops the message from unacked.
2. The worker may not have started processing yet.
3. The process crashes or the executor shuts down.
4. Since the message was acked, the broker will not redeliver it.

With manual ack, acknowledge only after required side effects have committed or been persisted durably per contract.

### 5.4. Delivery tags belong to a channel

A RabbitMQ delivery tag is meaningful only on the channel that delivered the message. Never use a tag from one channel to ack on another channel. When a channel closes, unacked deliveries on that channel are handled by the broker per redelivery semantics.

## 6. Ack, nack, requeue, and dead-letter

### 6.1. Ack after commit

When a message requires a database update, the typical order is:

1. Receive delivery.
2. Validate and process.
3. Commit database transaction.
4. Send ack to broker.

If the process crashes after commit but before ack, the broker may redeliver and the logic may run again. This is standard at-least-once behavior; consumers need idempotency keys, unique constraints, or inbox/deduplication records.

Acking before commit risks losing messages if the database rolls back afterward.

### 6.2. Nack and requeue

Nacking with `requeue=true` places the message back in the queue. If a consumer repeatedly pulls and fails it, the message can redeliver immediately in a hot loop, burning workers and network.

For transient errors, use delayed/backoff retries via a retry queue or dead-letter routing. For unprocessable data errors, route messages to a DLQ for inspection instead of retrying infinitely.

### 6.3. Poison messages

A poison message repeatedly fails consumer processing. Ensure:

- Maximum retry attempts.
- Recorded failure reason and correlation ID.
- Quarantine/DLQ routing once attempts are exhausted.
- No logging of full sensitive payloads.
- Controlled replay tooling once the bug is fixed.

### 6.4. Multiple ack and parallel processing

RabbitMQ's `basicAck(deliveryTag, multiple=true)` acknowledges all delivery tags up to the specified tag on that channel. Under parallel processing, a higher tag can finish before a lower tag. Multiple-acking at the higher tag will prematurely ack the lower message even though its worker is still running.

With parallel/out-of-order completion, usually pass `multiple=false` per delivery. If batch acking is desired, track contiguous completed ranges per channel and ack only up to the highest delivery tag where all preceding tags are complete.

## 7. Prefetch and fairness across consumers

Brokers distribute deliveries across registered consumers. Large prefetch lets one consumer pull and hoard many messages while sibling consumers sit idle. This harms fairness and increases message wait times.

Smaller prefetch lets the broker redistribute work more frequently as consumers ack. Larger prefetch can boost throughput when network/ack latency is significant, at the cost of message hoarding and memory retention.

When consumers process at different speeds:

- Use moderate prefetch.
- Monitor per-consumer utilization and unacked counts.
- Consider consumer priorities if business logic warrants it.
- Prevent slow consumers from holding excessive deliveries.
- Keep concurrency aligned with downstream capacity.

Prefetch is not a rate limit. If you need to cap messages/second, use a token bucket, rate limiter, or broker policy. Prefetch bounds outstanding messages, not long-term rate.

## 8. Backpressure when workers or dependencies overload

Backpressure stops producers/brokers from pushing work into a consumer faster than it can process.

### 8.1. Broker-side backpressure via unacked limits

With manual ack, prefetch creates an outstanding window. Once full, the broker pauses further deliveries to that consumer. As workers finish and ack, the broker resumes sending.

### 8.2. Consumer-side backpressure

Applications can:

- Temporarily pause/cancel consumers when local queues near capacity.
- Reduce worker concurrency when backends saturate.
- Reject new tasks under an explicit policy.
- Cap total pending bytes.
- Pause consumption when a dependency circuit breaker opens.

When using pause/cancel, understand client-library semantics and handle deliveries already in flight. Cancelling a consumer does not automatically revoke already-unacked deliveries.

### 8.3. Dependency bulkheads

If each message calls a database, consumer concurrency should not exceed the connections allocated to that workload. If calling HTTP dependencies, separately cap concurrent in-flight requests to each dependency.

Never block message-processing threads waiting indefinitely on a semaphore. Use acquire timeouts/deadlines with explicit retry or rejection policies.

## 9. Message size and memory budgets

Prefetch count counts messages only. With large messages, even small prefetch can pin excessive bytes.

### 9.1. Capping message size

Enforce hard maximum payload sizes at producer, broker, and consumer wherever supported. Validate sizes before deserialization to prevent huge object-graph allocations from untrusted payloads.

### 9.2. Weighted byte budgets

A consumer can enforce a byte budget:

1. Read payload size from delivery metadata/body.
2. Reserve byte budget before pushing into the worker queue.
3. If insufficient budget remains, pause/reject per policy.
4. Release the byte reservation after workers close/free all buffers and finish.

Do not release the budget when a handler returns if the worker still retains the payload, stream, or direct buffer inside an async callback.

### 9.3. Streaming large payloads

For large payloads, consider placing only an object key/URI and metadata in the message while storing actual content in object storage or a file service. Consumers stream data in chunks with backpressure and bounded pending bytes.

If bodies must travel inside messages, use streaming parsers where possible and avoid copying entire payloads across layers.

## 10. Consumer timeouts and message redelivery

If a consumer fails to ack within the broker's permitted window, the broker applies its acknowledgement timeout policy. In RabbitMQ, configured consumer acknowledgement timeouts can cause the broker to close the channel; other brokers have their own semantics. Once the channel closes, unacked messages can be redelivered to other consumers.

Sizing timeouts must factor in:

- Queue wait before worker pickup.
- Business processing duration.
- Database/HTTP dependency wait.
- Commit duration.
- Acknowledgement send latency.

If processing can exceed the acknowledgement timeout, redesign using chunking, leases/heartbeats, or broker timeout policies; never assume prefetch automatically extends processing timeouts.

Redelivered messages can run concurrently with an older worker if that older worker has not actually stopped after losing its channel. Business-layer idempotency and fencing/leases prevent duplicate side effects.

## 11. Comparing RabbitMQ, Kafka, and SQS

All brokers need to bound in-memory consumer work, though terminology and APIs differ.

| System | Relevant mechanism | What it bounds |
|---|---|---|
| RabbitMQ | Consumer prefetch/QoS | Unacked deliveries per consumer or channel |
| Kafka | `max.poll.records` | Maximum records returned in one `poll()` |
| Kafka | `max.partition.fetch.bytes`, `fetch.max.bytes` | Fetched data size per partition/request, with exceptions to ensure progress |
| SQS | `ReceiveMessage` batch size | Messages returned per receive call, max 10 |
| SQS | Visibility timeout | Duration a message stays hidden from other consumers after receive |

### 11.1. Kafka

Kafka consumers pull records via `poll`; `max.poll.records` caps records returned per `poll`, not a RabbitMQ-style prefetch/unacked window. The consumer may also hold already-fetched data in client buffers.

`max.poll.interval.ms` limits the gap between polls before a consumer is considered stalled and removed from the group. For slow message processing, decouple polling from worker execution, pause partitions once enough records are in flight, and keep polling per contract to maintain group membership.

With parallel processing, committed offsets must reflect records completed contiguously per partition. Never commit a higher offset while a lower record remains incomplete if doing so could lose that record after a restart.

### 11.2. Amazon SQS

SQS returns a batch of messages from `ReceiveMessage`; batch size does not cap total messages processed across the whole consumer. Visibility timeout hides a message temporarily after receipt. If processing exceeds the timeout without extending visibility, the message reappears and can be processed concurrently by another consumer.

Bound total receives/workers, extend visibility against deadlines where appropriate, and handle duplicates idempotently.

### 11.3. Do not copy settings across brokers blindly

RabbitMQ prefetch, Kafka poll/fetch, and SQS visibility/batching all govern message lifecycles, yet their semantics differ. Read your specific client and broker contracts before tuning limits.

## 12. Shutting down and draining consumers

Shutdown must stop taking new deliveries while giving running workers enough time to finish.

Typical sequence:

1. Mark the consumer as no longer accepting new work.
2. Cancel the consumer or pause new deliveries.
3. Keep channels open during the grace period so workers can finish and ack.
4. Wait for serialized ack commands to finish sending.
5. When the deadline expires, cancel remaining tasks per policy.
6. Close channels so the broker redelivers remaining unacked messages.
7. Shut down worker executors and byte-budget trackers.
8. Record counts of completed, cancelled, and to-be-redelivered messages.

Never ack messages just to speed up shutdown if business effects are incomplete. If workers keep running after the channel closes, they can cause side effects while the broker redelivers the message; consumers need idempotency and explicit cancellation/leases.

## 13. Observability and diagnostics

Monitor broker state and application state together:

| Metric | Meaning |
|---|---|
| Ready messages | Messages waiting for broker delivery |
| Unacked messages | Delivered messages not yet acked |
| Prefetch configured | Configured QoS limit |
| Active workers | Workers actively processing |
| Worker queue depth | Tasks waiting for workers |
| Consumer capacity/utilization | Fraction of time the queue can immediately deliver to consumers per broker definition; not CPU utilization |
| Delivery rate | Broker delivery rate |
| Ack rate | Consumer acknowledgement rate |
| Processing latency | Time to process a message |
| Queue wait latency | Time a delivery waits for a worker |
| Redelivery count | Count of redelivered messages |
| Nack/DLQ rate | Error and dead-letter rates |
| Payload bytes in-flight | Total payload bytes currently retained |
| Connection/channel count | Consumer connections and channels |
| Downstream pool wait | Wait time for DB/HTTP resources |
| Heap/direct memory and GC | Consumer memory pressure |

### 13.1. High unacked, busy workers

If active workers are near max, processing latency is high, and downstream pool wait climbs, the consumer is likely backend-bound. Raising prefetch will mainly grow the local queue. Inspect database/HTTP capacity before increasing concurrency.

### 13.2. High unacked, idle workers

Deliveries may be stuck in client buffers or local executor queues; workers may be blocked on another resource, or handoff is broken. Compare active worker count against unacked count and queue depth.

### 13.3. High ready, low unacked

Consumers may be missing, paused/cancelled, configured with tiny prefetch, or disconnected. Check consumer count, connection health, and consumer utilization.

### 13.4. Rising redeliveries

Check channel closures, acknowledgement timeouts, consumer crashes, requeue loops, and retry policies. High redeliveries add load even when producer rates stay flat.

## 14. Common pitfalls

- **Treating prefetch as worker count:** unacked messages may be sitting in client queues.
- **Unlimited prefetch (0):** consumers can pin uncontrolled payloads.
- **Sizing for a single consumer:** total unacked multiplies across consumers, channels, and replicas.
- **Acking immediately after submit:** the broker drops the message before the worker finishes.
- **Auto ack for long tasks:** the broker stops tracking worker completion.
- **Immediate continuous requeue:** poison messages trigger hot loops.
- **Using `multiple=true` ack with out-of-order completion:** can prematurely ack unfinished messages.
- **Calling channels concurrently from workers:** violates client ownership/thread-safety contracts.
- **Using prefetch count to limit bytes:** varying message sizes can blow memory budgets.
- **Raising prefetch to cure slow backends:** queues and memory grow without increasing throughput.
- **Ignoring replica totals:** small per-consumer settings still add up to huge service-wide totals.
- **Closing channels before draining:** unacked deliveries redeliver while old workers may still be running.
- **Lacking idempotency:** crashing after commit before ack can duplicate side effects.
- **Confusing Kafka `max.poll.records` with RabbitMQ prefetch:** different semantics.

## 15. Procedure for choosing prefetch and concurrency

**1. Verify broker semantics.** Clarify per-consumer/channel prefetch, manual/auto ack, and delivery timeouts.

**2. Measure processing latency.** Use averages and p95/p99, not just a single average.

**3. Define target throughput.** Estimate required in-flight work using Little's Law.

**4. Determine worker capacity.** Size concurrency against CPU, DB/HTTP pools, and downstream SLOs.

**5. Set queue capacity.** Use bounded queues capping waiting tasks and pending bytes.

**6. Pick prefetch.** Start near worker count or modestly higher; ensure total prefetch fits within worker + queue + internal dispatch buffer capacity.

**7. Calculate service-wide totals.** Multiply across consumers, channels, and replicas; add payload byte budgets.

**8. Set ack policy.** Ack after durable completion; use nack/DLQ/retries with backoff and idempotency.

**9. Load test.** Measure throughput, worker utilization, queue wait, unacked counts, redeliveries, and memory.

**10. Tune gradually.** Adjust prefetch in steps while watching backend pressure.

**11. Test shutdown and failures.** Verify unacked deliveries redeliver and duplicate side effects remain controlled.

## 16. Operational checklist

- [ ] Ready, unacked, locally queued, and actively processing are clearly distinguished.
- [ ] RabbitMQ manual ack is enabled for tasks requiring completion tracking.
- [ ] Prefetch is explicitly configured; 0 (unlimited) is avoided without another budget.
- [ ] Per-consumer and channel-level QoS are distinguished.
- [ ] Total prefetch is summed across all consumers, channels, and replicas.
- [ ] Worker count and executor queue are both bounded.
- [ ] Prefetch does not exceed worker + queue + internal dispatch buffer capacity.
- [ ] Message size and total pending bytes have hard budgets.
- [ ] Ack occurs only after required side effects commit.
- [ ] Nack/retries have backoff, DLQs, and poison-message policies.
- [ ] Concurrent completion uses per-delivery acks or contiguous ack tracking.
- [ ] Channel operations are serialized per client contract.
- [ ] Downstream DB/HTTP concurrency is isolated with bulkheads.
- [ ] Consumer timeouts and shutdown grace periods are configured.
- [ ] Redeliveries are handled idempotently.
- [ ] Kafka/SQS are configured per their own semantics, not copied prefetch settings.
- [ ] Ready/unacked, worker queues, ack rate, latency, redeliveries, and memory are monitored.
- [ ] Overload, worker failure, channel closure, and graceful shutdown are tested.

Prefetch bounds the window of unacknowledged deliveries, whereas worker concurrency determines how many messages execute simultaneously. A safe consumer balances prefetch with workers, queues, and byte budgets; acknowledges only after durable completion; and totals in-flight limits across all consumers and replicas. Monitoring these alongside ready/unacked counts, queue latency, redeliveries, and downstream pool usage lets you tune throughput without turning client buffers or executor queues into unbounded message stores.
