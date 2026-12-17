# Ack/Nack Timing and Per-Message Resource Lifecycles

A message delivered by a broker to a consumer is not merely data to process. For as long as the delivery remains outstanding, the system may retain the payload in heap or buffers, a prefetch/in-flight slot, delivery state, channels/connections, visibility timeout timers, transactions, and resources borrowed by the handler. When a consumer sends an ack or nack therefore directly affects message reliability, redelivery behavior, and how long runtime resources remain pinned.

Acking too early can mark a message as processed even though the database or side effect has not completed. Acking too late holds in-flight slots, buffers, transactions, and connection pools longer than needed; if the consumer crashes before acking, the message can be redelivered and cause duplicate effects. Nacking or rejecting improperly can trigger redelivery loops, heat up queues, and exhaust CPU, threads, network, and downstream resources.

This lesson examines the message lifecycle from broker delivery to ack/nack, connects delivery guarantees to resource ownership, and shows how to handle transactions, async callbacks, retries, cancellations, backpressure, and graceful shutdown safely.

## Learning objectives

After this lesson, learners can:

- Describe key message states from enqueue to terminal outcome.
- Distinguish ack, nack, reject, timeout, and offset commits across broker semantics.
- Choose ack timing based on completed durable business outcomes.
- Explain at-most-once, at-least-once, and the boundaries of exactly-once.
- Identify the failure window between data commits and message acks.
- Design idempotency/inbox tables to handle redeliveries safely.
- Manage payload buffers, delivery slots, channels, transactions, and connections per message.
- Retain ownership until async callbacks or background tasks truly finish.
- Size prefetch, concurrency, and bounded queues appropriately.
- Build bounded retries with backoff and dead-letter queues.
- Handle acks/nacks in proper offset or delivery-tag order per broker.
- Shut down consumers safely without losing in-flight messages.
- Monitor unacked messages, redeliveries, lag, ack latency, and resource pressure.

## 1. General lifecycle of a message

A message commonly moves through these stages:

1. Producer creates a message and sends it to the broker.
2. Broker persists or routes the message per durability/replication policy.
3. Broker delivers the message to a consumer.
4. Consumer receives the payload along with delivery metadata/handle.
5. Handler validates, parses, and executes business logic.
6. Handler commits the outcome or classifies a failure.
7. Processing resources no longer needed (e.g., DB cursors/connections or body streams) are closed.
8. Consumer acks, nacks/rejects, commits offsets, or lets delivery time out depending on the broker.
9. Broker completes delivery, retains for retry, or routes to a dead-letter path.
10. Consumer drops remaining payload/context references and frees resources per owner contract.

~~~mermaid
flowchart TD
    A[Producer publishes] --> B[Broker stores/routes]
    B --> C[Broker delivers]
    C --> D[Consumer owns delivery]
    D --> E[Validate and process]
    E --> F{Business outcome}
    F -- Durable success --> G[ACK / commit progress]
    F -- Retryable failure --> H[NACK / retry policy]
    F -- Permanent failure --> I[Reject / dead-letter]
    G --> J[Delivery completed]
    H --> K[Redelivery later]
    I --> L[Dead-letter or terminal failure]
    J --> M[Release message-scoped resources]
    K --> N[New delivery attempt]
    L --> M
~~~

This is a general model. Specific brokers use per-delivery acks, partition offset commits, receipt-handle deletion, or other mechanisms. No single ack/nack call shares identical semantics across every system.

### Delivery does not mean successful processing

Broker delivery means the consumer has temporarily assumed responsibility per protocol. It does not prove business state has committed.

A handler may have:

- Read the payload but not finished parsing.
- Parsed the payload but not called the database.
- Sent a downstream request without receiving a response.
- Written to the database without committing the transaction.
- Committed the transaction without sending an ack.
- Sent an ack without receiving broker confirmation.
- Finished business logic while still holding buffers or callbacks.

You must identify the exact boundary that counts as durable success and which resources are still needed beyond that point.

## 2. What do ack and nack mean?

### Ack

An ack signals to the broker that the delivery or processing progress is confirmed under broker semantics.

Depending on the system, acking can:

- Remove a delivery from the queue.
- Confirm a specific delivery tag.
- Commit an offset so the broker does not redeliver earlier records to the consumer group.
- Delete a message via its receipt handle.
- Free an outstanding/prefetch slot.
- Permit the broker to send further deliveries.

Acking does not automatically drop all in-process payload references. The application may still retain objects, byte arrays, closures, or buffers after acking.

### Nack

A nack signals that the consumer cannot confirm successful processing. Depending on the broker, the consumer can request:

- Requeuing the message for redelivery.
- Not requeuing and instead dead-lettering or discarding.
- Letting the message's visibility timeout expire for automatic redelivery.
- Skipping offset commit so records are re-read after restart/rebalance.
- Routing to a separate retry queue/topic.

Do not assume nack always means "put the message immediately back at the front of the queue." Ordering, delays, dead-lettering, and redelivery depend on the broker and its configuration.

### Reject

Some brokers distinguish rejecting a single delivery from nacking one or multiple deliveries. For instance, RabbitMQ offers `basicReject` for a single delivery and `basicNack` supporting single or multiple delivery tags plus a requeue flag. API names never replace reading your broker/client version's semantics.

### Ack is not resource close

Acking ends delivery responsibility at the broker layer. It does not automatically:

- Close a borrowed JDBC `Connection`.
- Close a `ResultSet` or `InputStream`.
- Evict payload objects from heap.
- Cancel a `CompletableFuture` or task.
- Close the consumer's physical channel or connection.
- Commit a database transaction.
- Free library-allocated buffers.

Each resource still requires its own owner and cleanup.

## 3. Choosing ack timing based on durable outcomes

For consumers with side effects, the standard safe rule is:

**Acknowledge only after the business outcome needing protection has committed durably.**

Example for an order-writing message:

1. Receive message.
2. Validate and parse.
3. Begin DB transaction.
4. Write order and inbox/idempotency record.
5. Commit DB transaction.
6. Close `ResultSet`/`Statement` and return DB connection.
7. Ack delivery.

If you ack before commit, the process may crash after acking and before committing. The broker discards the message while business data remains unsaved.

If the DB commits but the process crashes before ack, the broker can redeliver the message. That is valid redelivery under at-least-once semantics; the application must be idempotent.

### Is acking after parsing enough?

Only when the business contract defines acceptance as "received and durably persisted into a durable inbox/local queue," and subsequent processing has independent ownership and retry.

If parsing merely allocates a heap object and you ack, a process crash loses unpersisted work.

### Is acking after calling downstream enough?

Verify whether downstream confirmed durable success or merely accepted the request. An HTTP 202 or completed future might mean the request was queued, not that the final side effect committed.

The downstream contract must define its confirmation boundary and deduplication support.

## 4. Acking too early vs. acking too late

| Ack point | Primary risk | Resource consequence |
|---|---|---|
| Immediately upon receipt | Message lost if process crashes before handling | Broker frees slot early, but work is not durable |
| After parsing | Data loss if not persisted | Heap objects can be lost on restart |
| After submitting a task | Task may not run yet or may be dropped | Message is acked while local task/queue is non-durable |
| After DB commit | Redelivery if crash before ack | Side effects may repeat; requires idempotency |
| After all side effects | Better reliability if side effects are durable | Delivery slot and payload held longer |
| After returning response to caller | Potentially too late if caller does not govern durable outcome | Unacked slot, buffers, and connections pinned long |

No single ack point suits all messages. Choose by durability boundary and resource-retention limits.

### Acking immediately after task submission is a common bug

~~~java
deliveryQueue.submit(() -> process(message));
channel.basicAck(deliveryTag, false);
~~~

If the process crashes, the executor rejects the task, the local queue empties on restart, or the task is cancelled, the broker has already received the ack and will not redeliver.

Ack after submission only when the local handoff is durably persisted and local workers provide recovery. An in-memory executor queue is not a durable handoff.

### Acking too late also causes bottlenecks

If a handler keeps a delivery unacked while waiting on unrelated tasks, prefetch slots stay pinned. The broker slows new deliveries, pending queues grow, and throughput falls.

Shorten holding duration by:

- Not waiting on unnecessary operations before the durable boundary.
- Using bounded concurrency.
- Splitting out post-processing once a durable handoff exists.
- Closing DB transactions early.
- Not holding connections while awaiting remote callbacks.
- Tracking ack latency and unacked age.

## 5. At-most-once and at-least-once

### At-most-once

The consumer acknowledges or commits progress before finishing processing. Messages are not redelivered across certain failure windows, so work can be lost.

In return, the system avoids some duplicate processing. These semantics fit only when message loss is acceptable or data can be recovered from another source.

### At-least-once

The consumer acks/commits only after successful processing. If the process crashes after committing side effects but before acking, the message can be redelivered.

This prevents message loss across many failure windows, at the cost of handling duplicates.

### Exactly-once

"Exactly-once" must be scoped carefully. A broker may support transactions or exactly-once processing within a broker-native pipeline, yet external side effects to databases, HTTP services, emails, or other systems still require coordination/deduplication.

Calling ack once never makes an entire end-to-end workflow exactly-once.

Common techniques:

- Stable idempotency keys per message/business operation.
- Inbox tables recording processed messages inside the same DB transaction.
- Unique constraints blocking duplicate business keys.
- Transactional outboxes for publishing events after DB commit.
- Broker transactions when pipelines stay inside a single transaction domain.
- Reconciliation for failures with unknown outcomes.

## 6. The failure window between DB commit and ack

A consumer can hit these states:

| Failure point | DB state | Broker state | Possible outcome |
|---|---|---|---|
| Before DB commit | Uncommitted | Unacked | Redelivery |
| Mid-transaction | Rolled back or connection lost | Unacked | Redelivery |
| After DB commit, before ack | Committed | Unacked | Redelivery and duplicate attempt |
| While sending ack | Committed | Unclear if client got confirmation | Redelivery may occur |
| After broker confirms ack | Committed | Completed | No further processing for that delivery |
| Ack before DB commit, then crash | Uncommitted | Completed | Message may be lost |

### Inbox/idempotency pattern

Create an inbox table keyed uniquely by message ID or business operation ID. Within one transaction:

1. Insert message ID into the inbox.
2. On unique conflict, the message was already processed.
3. On new insert, apply the business update.
4. Commit transaction.
5. Ack message.

~~~sql
CREATE TABLE processed_message (
    message_id VARCHAR(200) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        boolean firstDelivery =
            insertMessageIdIfAbsent(connection, message.id());

        if (firstDelivery) {
            applyBusinessChange(connection, message);
        }

        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}

acknowledge(message.deliveryHandle());
~~~

This is illustrative pseudocode. `insertMessageIdIfAbsent` must rely on a unique constraint and appropriate database syntax; never rely on a separate `SELECT` then `INSERT` due to races across consumers. Acking must follow the client/broker threading contract. If acking fails after commit, redelivery sees the existing message ID and skips repeating the business change.

In production, rollback failures must be preserved as suppressed exceptions or logged separately; never mask the original exception.

### Idempotency keys must be stable

Never generate a fresh UUID on each retry. Keys must be generated stably by the producer or derived by the consumer from a unique business operation.

Include tenant/account/scope in the key if the same message ID can exist across domains. Do not arbitrarily hash payloads if two legitimate operations can share identical payloads yet must execute separately.

## 7. Transactional outbox when consumers emit new events

A consumer may read a message, update a DB, and publish another event. If DB commit and broker publish are independent steps, failure windows open:

- DB commits, publish fails.
- Publish succeeds, DB rolls back.
- Publish happens, producer misses confirmation and resends.

A transactional outbox writes business updates and outgoing events into the same DB transaction. A separate publisher reads the outbox, sends events, and marks them published. The publisher can still send duplicates if it crashes after publishing before marking, so downstream consumers need idempotency.

Outbox ensures atomicity between DB state and publish intent within that DB. It does not by itself make system-wide delivery exactly-once.

## 8. Resources held while a message is unacked

A delivery can retain several resource types:

| Resource | Why held | What to manage |
|---|---|---|
| Payload byte array/object | Handler holds reference | Size caps and lifetime |
| Broker delivery slot | Message not yet acked/committed/deleted | Prefetch, visibility timeout, offset progress |
| Consumer channel/session | Protocol deliveries and acks flow here | Ownership, serialization, and shutdown |
| TCP connection | Consumer stays connected to broker | Connection lifecycle and heartbeats |
| DB connection | Handler running queries/transactions | Checkout duration and transaction scope |
| `ResultSet`/LOB stream | Reading DB data | Scoped closing |
| Worker thread/task | Handler running or waiting | Bounded executor and cancellation |
| Retry timer | Waiting on retry/backoff | Bounded scheduling |
| Trace/context | Tracking delivery | End span and drop references |
| Output buffer | Building response/event | Byte budget and cleanup |

Acking frees the broker-side delivery slot, not the consumer channel/connection. DB connections should be returned as soon as DB work finishes—do not wait for the broker ack if the transaction has committed and no more DB work remains.

### Separating resource lifetimes

A clean sequence:

1. Receive delivery and own payload/handle.
2. Parse within bounded memory.
3. Borrow DB connection strictly for the transaction scope.
4. Commit or rollback DB.
5. Close `ResultSet`/`Statement` and return DB connection.
6. Send ack/nack per broker contract.
7. Finish delivery span and drop payload references.
8. Scope consumer connections to consumer lifecycle, not per message.

Do not hold a DB connection while awaiting ack confirmation if DB work is done. Never close a shared channel after every message.

## 9. Prefetch and in-flight message counts

Prefetch limits how many deliveries the broker can push to a consumer or channel before prior deliveries are confirmed, depending on the broker and configuration.

Prefetch too large:

- Many payloads sit in heap.
- Unacked count climbs.
- One slow consumer hoards messages.
- Post-crash redeliveries create huge bursts.
- Local queue wait times rise.
- DB pool/worker capacities can be overrun.

Prefetch too small:

- Broker may wait on acks before pushing the next message.
- Consumer fails to utilize concurrency or hide network latency.
- Throughput suffers when per-message processing takes longer.

### Estimating in-flight memory

Rough model:

\[
InFlightMemory \approx
Prefetch \times AveragePayloadBytes \times ExpansionFactor
\]

`ExpansionFactor` accounts for object overhead, parsed representations, decompression, and application context. It is not constant; a 1 MiB JSON payload can expand into a much larger object graph.

Example:

- Prefetch: 100.
- Average payload: 256 KiB.
- Estimated expansion factor: 3.

Rough in-flight memory is around 75 MiB, excluding threads/tasks, client buffers, retry state, and downstream responses.

Use p95/p99 payload sizes and burst distributions when budgeting; averages hide huge messages.

### Prefetch is not a complete concurrency limit

If a consumer receives 100 messages and pushes them into an executor with only 10 workers, 90 messages sit in the local queue while still unacked. Coordinate prefetch with:

- Active handler concurrency.
- Executor queue capacity.
- DB pool capacity.
- Downstream request limits.
- Total in-flight bytes.
- Message processing deadlines.

Never size prefetch purely by thread count.

## 10. Bounded queues and backpressure

Consumers should have explicit caps on active messages and waiting tasks.

One model:

~~~mermaid
flowchart TD
    A[Broker deliveries] --> B[Bounded admission]
    B --> C{Capacity available?}
    C -- Yes --> D[Worker handles message]
    C -- No --> E[Pause / reduce demand]
    E --> F[Wait for capacity]
    F --> B
    D --> G[Commit business result]
    G --> H[Ack delivery]
    H --> I[Release in-flight slot]
~~~

When brokers support pull or pause/resume, reduce intake when worker/DB capacity exhausts. With push consumers, use prefetch or flow control to cap deliveries.

### Never use unbounded queues

Unbounded local queues retain payloads, ack handles, futures, trace contexts, and closures. When producers outpace consumers, heap climbs until GC thrashing or OOM.

When the queue fills:

- Reduce requests from the broker.
- Pause the consumer if the API supports it.
- Never ack messages just to free slots if work is not durable.
- Nack/requeue per policy, avoiding immediate requeue loops.
- Use bounded waits and deadlines.
- Emit overload signals/metrics.

### Byte-based admission

Message count is insufficient when payload sizes vary widely. Enforce simultaneously:

- Maximum active messages.
- Maximum pending messages.
- Maximum total payload bytes.
- Maximum decompressed bytes.
- Maximum downstream calls.

A single 10 MiB message can consume more memory than hundreds of small messages.

## 11. Broker-specific acks: RabbitMQ

RabbitMQ consumers receive channel-scoped delivery tags. With manual acknowledgement:

- `basicAck` confirms delivery.
- `basicNack` signals failure with optional requeue.
- `basicReject` rejects a single delivery.
- Closing a channel/connection with unacked deliveries causes the broker to requeue outstanding deliveries.
- Delivery tags are channel-scoped; never use a tag from another channel.

With auto-ack/no-ack enabled, the broker treats deliveries as confirmed as soon as they are sent. The consumer loses manual nack control and can lose messages if the process crashes mid-handling. For protected side effects, use manual acknowledgement and choose ack points around durable outcomes.

### Acking a single delivery

~~~java
channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
~~~

`multiple=false` confirms only that exact delivery tag. With `multiple=true`, the channel confirms all outstanding delivery tags up to and including the specified tag on that channel. Use it only when the application has completed every delivery in that range.

### Nack and requeue

~~~java
channel.basicNack(deliveryTag, false, true);
~~~

`requeue=true` asks the broker to requeue the delivery. If the handler immediately pulls the same message and nacks again, a hot loop forms.

For unretryable errors, `requeue=false` discards the message or routes it to a dead-letter exchange if the queue is configured accordingly. Verify actual DLX, routing keys, and policies.

Without an active dead-letter route/policy, `requeue=false` can drop messages. Test actual routing instead of assuming every reject lands in a DLQ.

### Multiple ack requires tracking completion order

Under parallel processing, delivery tag 12 may finish before tag 11. Multiple-acking up to 12 would ack delivery 11 before it finishes. With parallel workers, normally ack per delivery or track contiguous completed ranges before multiple-acking.

### Channel thread-safety

RabbitMQ Java `Channel` instances should not be called concurrently across threads in ways unsupported by the client; sending acks/nacks must be serialized per client contract. Workers may finish on different threads, then dispatch ack commands through a channel owner/dispatcher if needed.

Never let two workers call channel methods concurrently assuming thread safety. Check documentation for your client version.

## 12. Broker-specific acks: Kafka

Kafka does not use per-message acks like RabbitMQ. Consumers manage offsets per partition. Committing an offset denotes the next position the consumer group will read; committing offset N generally means records before N have been processed per consumer contract.

### Commit offsets after processing

If a consumer processes offset 100 and commits offset 101, the group resumes from 101 after a restart or rebalance. Committing before processing completes can skip records.

Finishing processing but crashing before committing causes records to be re-read.

### Parallel processing and contiguous offsets

Suppose a partition has offsets 100, 101, 102:

- 100 finishes.
- 101 is still running.
- 102 finishes.

Never commit offset 103 just because 102 finished. Committing 103 risks skipping 101 after a crash. Commit only the next offset after a contiguous completed sequence of delivered records: right now commit 101; once 101 finishes, commit 103.

~~~text
completed records in partition order: 100, 102
incomplete record: 101
safe commit position: 101

after record 101 completes:
completed records in partition order: 100, 101, 102
safe commit position: 103
~~~

Maintain a completion watermark in delivered partition order. Numeric offsets may contain gaps from log compaction or control records; "contiguous" means not skipping any incomplete delivered record, not that every integer offset exists. During a rebalance, stop accepting new records, finish or cancel outstanding work per policy, and commit only the next position after contiguously completed records within current partition ownership.

`KafkaConsumer` is not thread-safe. Keep `poll`, `pause`/`resume`, and commits on the consumer-owning thread; processing workers send completions back to that thread to advance watermarks and commit safely. Never invoke `commit` concurrently from multiple workers simply because they finish records at different times.

### Auto commit

`enable.auto.commit` commits periodically independent of when business processing completes. For side-effecting workloads, understand auto-commit timing and the risk of committing unfinished records. Manual commits offer tighter control over durable processing boundaries.

### Kafka transactions and exactly-once in Kafka pipelines

Kafka transactions can atomically bind output records and consumed offsets for certain Kafka-to-Kafka pipelines. They do not extend to external database transactions or HTTP side effects.

When writing to a DB, use idempotency/inbox or another integration pattern. Never claim end-to-end exactly-once merely because a producer uses idempotent or transactional APIs.

## 13. Broker-specific acks: Amazon SQS

SQS does not have a RabbitMQ-style per-message nack command. When a consumer receives a message, it becomes invisible for a visibility timeout window.

- On successful processing, call `DeleteMessage` with the corresponding receive's receipt handle.
- If not deleted before visibility timeout expires, the message becomes visible again and can be redelivered.
- Consumers can extend visibility timeout if processing needs more time.
- Receipt handles belong to a specific receive; use the latest handle per SQS contract.
- Redrive policies move messages to a DLQ after configured receive counts.

Too short a visibility timeout triggers concurrent redelivery of in-flight messages. Too long a timeout delays recovery after consumer crashes.

When processing times vary, extend visibility via bounded heartbeats up to a total deadline. Never extend indefinitely for a hung handler; use watchdogs and terminal policies.

## 14. Retries, nacks, and dead-letter queues

Retries suit transient errors such as:

- Brief backend timeouts.
- Network resets.
- Rate limits with `Retry-After`.
- Database failovers.
- Temporarily unavailable dependencies.

Never retry data or code errors infinitely:

- Invalid schema.
- Missing required fields.
- Business invariant violations.
- Unsupported message versions.
- Oversized payloads.
- Invalid authorization.

### Bounded retries

A sound policy includes:

- Maximum attempts.
- Exponential backoff.
- Jitter.
- Maximum delay.
- Time-based retry budget.
- Dead-letter routing after exhausting attempts.
- Classification of retryable vs. permanent errors.

~~~text
delay(attempt) =
    min(max_delay, base_delay * 2^(attempt - 1))
    + random_jitter
~~~

Jitter spreads failing messages so they do not retry in lockstep. Guard against delay overflow as attempts grow; cap exponents and delays.

### Immediate requeue can cause hot loops

If the broker requeues immediately, the message redelivers right away. The consumer hits the same error repeatedly, burning CPU, logs, network, and DB connections without giving dependencies time to recover.

Use delayed retry queues, scheduled retries, bounded visibility extensions, or broker-specific retry features. Avoid sleeping on consumer threads while holding delivery resources whenever possible.

### Dead-letter queues

DLQs hold messages that cannot or should not be retried automatically. Store:

- Original message ID.
- Attempt count/redelivery metadata.
- Failure category.
- First/last failure timestamps.
- Consumer/service version.
- Safe correlation/trace ID.
- Reason excluding secrets or sensitive payloads.

DLQs need retention, alerts, access controls, and replay procedures. Replays must be idempotent and rate-limited; never dump an entire DLQ back into production all at once.

## 15. Poison messages and retry budgets

A poison message always fails due to payload or logic. With unlimited retries, a single message keeps occupying delivery slots and blocks healthy messages.

Classification:

- Permanent data errors: dead-letter early.
- Transient dependency errors: retry with backoff.
- Unknown errors: bounded retries then quarantine/DLQ.
- Consumer bugs: circuit breakers or pause rollout to prevent mass retries.

Monitor redelivery counts and failure fingerprints. If the same message or schema version fails repeatedly, alert by group rather than firing millions of individual alerts.

## 16. Ack batching and trade-offs

Some brokers allow confirming multiple deliveries or committing offsets in batches. Batching cuts protocol overhead at the cost of widening the unconfirmed window.

Benefits:

- Fewer round trips / commit operations.
- Potentially higher throughput.
- Lower metadata/protocol overhead.

Risks:

- Crashes cause larger redelivery batches.
- Multiple acks can prematurely confirm unfinished deliveries under parallel execution.
- Committing the wrong offset watermark can skip records.
- Large batches pin more payloads and transactions/resources simultaneously.
- Ack latency rises while waiting for batches to fill.

Size batches and maximum wait times against memory budgets, redelivery tolerance, and latency SLOs. Never batch acks by submitted count; batch only messages completed according to broker ordering/semantics.

## 17. Payload streaming and message resource cleanup

Message payloads may arrive as byte arrays, compressed bodies, streams, or client-managed buffers.

For small payloads, parse into immutable DTOs and drop byte-array references when finished. For large payloads, use streaming parsers and bounded buffers.

### Do not ack and keep using payloads out of scope

Acking does not guarantee the client library keeps payload references alive forever. Some APIs use short-lived buffers or pooled objects that get recycled. Never stash raw buffers for async processing after ack unless the API explicitly guarantees buffer lifetime.

If post-ack work is required, copy to an independent representation or transfer ownership per contract. Copies also require byte budgets and cleanup.

### Closing streams and buffers

If a message body exposes an `InputStream`, `ByteBuf`, pooled buffer, or native slice, close/release per its API. Reference-counted buffers leak if forgotten and cause use-after-free if double-released.

Never apply one cleanup assumption across all libraries. Identify the true owner: framework, callback, or application.

### Payload decompression

Cap both compressed bytes and decompressed bytes. A small compressed payload can expand into huge objects. Enforce max message size, max decompressed size, and processing deadlines.

## 18. Transactions and per-message resource scope

Each message should follow a crisp transaction scope:

1. Acquire DB connection.
2. Begin transaction.
3. Run required queries/updates.
4. Record inbox/idempotency entry.
5. Commit or rollback.
6. Close `ResultSet`/`Statement` and return connection.
7. Ack/nack delivery.

Avoid opening a DB transaction and waiting on slow remote calls when steps can be separated. Long transactions pin connection pool slots, locks, and snapshots.

### Never ack while a transaction is still uncommitted

If ack runs before commit, a DB rollback can lose the message. If commit runs before ack, duplicates can occur; idempotency handles duplicates.

### Never hold a DB connection across a retry delay

On transient errors, rollback and return the connection before waiting to retry. Never hold transactions, connections, or `ResultSet`s during backoff.

## 19. Async handlers and delivery ownership

When handlers return `CompletableFuture`/`CompletionStage`, the contract must specify which stage represents durable completion.

General pattern:

~~~java
CompletionStage<Outcome> processAsync(Message message);

processAsync(message).whenComplete((outcome, failure) -> {
    if (failure == null && outcome.isCommitted()) {
        ack(message);
    } else {
        retryOrDeadLetter(message, failure);
    }
});
~~~

This is pseudocode. Ensure:

- The stage completes successfully only after durable business commit.
- Exceptions in callbacks are observed and handled.
- Ack/nack runs under the proper channel/consumer threading contract.
- Cancellation does not complete the stage before the worker actually stops.
- Payloads and delivery handles remain valid until the ack/nack decision.
- Handler resources close before or after ack per defined ownership contract.
- Each delivery receives at most one terminal decision.

### Future cancellation does not prove processing stopped

`Future.cancel(true)` only requests an interrupt. JDBC drivers, network clients, or native operations may not stop immediately.

Never nack or free buffers while a worker might still be reading them. Use cancellation tokens, interrupt-aware operations, and cleanup inside the true owner's `finally` block.

### Exactly one terminal decision

Ack and nack must never both fire for a single delivery. Use a state machine or atomic guard so only one callback wins:

~~~text
PENDING -> ACKING -> ACKED
PENDING -> NACKING -> NACKED
PENDING -> CANCELLED / EXPIRED
~~~

If sending an ack fails ambiguously (unclear whether the broker received it), do not immediately issue a nack as if the ack definitely failed. Redelivery may occur; rely on idempotency and broker-specific reconnect/recovery.

## 20. Delivery timeouts and processing deadlines

Brokers use different mechanisms:

- RabbitMQ: unacked deliveries live in channel/connection scope; consumer timeouts or connection failures can trigger requeues per configuration.
- Kafka: no SQS-style per-record visibility timeout; group membership, poll interval, session timeout, and rebalances govern partition ownership.
- SQS: visibility timeout governs when messages reappear.

Applications need their own business deadlines:

- Resource acquisition timeout.
- DB query/transaction deadline.
- Downstream call timeout.
- Total message processing deadline.
- Maximum retry age.

Never set delivery timeouts shorter than valid processing time. Conversely, never extend deliveries indefinitely for hung workers.

### Deadline budgets

Example message with a 10-second total deadline:

| Step | Budget |
|---|---:|
| Queue/admission wait | 500 ms |
| DB connection acquire | 500 ms |
| DB transaction | 3 s |
| Downstream call | 4 s |
| Commit + ack margin | 2 s |
| Total | 10 s |

This is a planning example. Per-step timeouts should share one absolute deadline so earlier wait time is not inadvertently added on top.

## 21. Consumer shutdown and graceful drain

During deploys or shutdowns:

1. Mark consumer to reject new deliveries.
2. Pause/stop intake per broker API.
3. Keep consumer channels/connections open during the drain window if the protocol requires it.
4. Wait for in-flight handlers to reach durable outcomes.
5. Ack committed deliveries.
6. Nack/release or leave unfinished deliveries for broker redelivery per policy.
7. Close payload streams/buffers and return DB connections.
8. Commit Kafka offsets only up to the contiguous completed watermark.
9. Close consumer channels/connections.
10. Report handlers that exceeded the grace deadline.

~~~mermaid
flowchart TD
    A[Consumer RUNNING] --> B[Stop new intake]
    B --> C[Wait for in-flight handlers]
    C --> D{Grace deadline reached?}
    D -- No --> E{Handler completed?}
    E -- Yes --> F[Commit outcome and ACK]
    F --> G{Outstanding count is zero?}
    G -- No --> C
    G -- Yes --> H[Close consumer resources]
    D -- Yes --> I[Cancel remaining work safely]
    I --> J[Leave uncommitted/unacked for recovery]
    J --> H
~~~

Never ack all outstanding messages just to shut down faster. Uncommitted messages must remain eligible for redelivery.

### Shutdown races

A delivery can arrive right as the consumer starts pausing. Synchronize admission state and delivery registration so new handlers are never omitted from the in-flight counter.

Never close the DB pool before handlers commit/rollback and return connections. Never close channels before acks/nacks are dispatched per contract.

## 22. Observability for the ack/nack lifecycle

Track these metrics:

### Delivery

- Deliveries received.
- Active/in-flight messages.
- Unacked count for brokers with manual delivery acknowledgement.
- Pending local tasks.
- Payload bytes in-flight.
- Delivery age.
- Redelivery count.
- Processing duration.

Unacked is the right term for brokers like RabbitMQ; Kafka requires tracking application in-flight records alongside consumer lag and committed offsets, while SQS tracks invisible messages, age, and receive count. Do not compare metrics with different semantics under one name.

### Terminal outcome

- Ack count.
- Nack/reject count by reason.
- Ack latency from receipt to terminal decision.
- Ack send failures / unknown outcomes.
- Retry count and retry delay.
- Dead-letter count.
- Duplicate/idempotency hits.

### Queue/consumer

- Queue depth and oldest message age.
- Consumer lag per partition for Kafka.
- Prefetch utilization.
- Visibility timeout expirations for SQS.
- Consumer count and rebalance count.
- Handler concurrency and executor queue depth.

### Resources

- DB pool active/idle/pending.
- DB connection checkout duration.
- Heap used/live set and allocation rate.
- Payload/in-flight bytes.
- Thread count and blocked time.
- Channel/connection count.
- Direct buffers/native memory.
- GC pauses and CPU.

Never put raw message IDs, customer IDs, or delivery tags into metric labels. Use stable queue/topic, consumer group, handler type, outcome class, and error category labels. Message IDs may appear in controlled traces/logs if free of sensitive data.

### Ack latency needs percentiles

Average ack latency can look low while a few messages pin resources for minutes. Monitor p50/p95/p99 and maximum/oldest in-flight age. Alert when unacked age exceeds processing deadlines or when queue depth climbs alongside handler saturation.

## 23. Diagnosing rising unacked counts and falling throughput

When unacked count rises:

1. Check deliveries received vs. handler completion rate.
2. Inspect executor active/queue/rejection metrics.
3. Measure parsing, DB, downstream, and commit times.
4. Check whether ack callbacks are blocked or not executing.
5. Check channel/connection health.
6. Check if prefetch is oversized relative to worker capacity.
7. Check payload sizes and heap pressure.
8. Inspect DB pool pending waits and checkout durations.
9. Check retry/nack loops and redelivery counts.
10. Check whether handlers retain deliveries across callbacks or futures.
11. Check for ongoing shutdowns or rebalances.
12. Tune concurrency and prefetch to match resource budgets.

Rising unacked counts do not necessarily indicate broker bugs. Usually they reflect consumers admitting more work than they can complete or failing to send terminal decisions promptly.

### Diagnosing rising queue depth with low unacked counts

Consumers may not be receiving enough messages:

- Low consumer count.
- Prefetch/concurrency too small.
- Consumers paused.
- Acquisition queues or downstream admission limits blocking intake.
- Network/broker delivery throttling.
- Consumer lag growing due to partition assignments or poll loops.

Raising prefetch helps only when workers and downstream still have headroom.

## 24. Common pitfalls

| Mistake | Consequence | Correct approach |
|---|---|---|
| Acking immediately on receipt | Message lost if process crashes | Ack after durable outcome |
| Acking right after task submit | Task may be rejected/dropped | Ack only after durable handoff |
| Acking before DB commit | Message lost on rollback/crash | Commit then ack |
| Committing DB without idempotency | Redelivery duplicates side effects | Inbox/unique key |
| Infinite immediate nack-requeue | Hot loops and backend overload | Backoff, retry budgets, DLQs |
| Multiple ack under parallel execution | Confirms unfinished deliveries | Track contiguous completion |
| Committing highest completed Kafka offset | Skips incomplete lower offsets | Commit contiguous watermark |
| SQS visibility timeout too short | Concurrent duplicate deliveries | Size/extend timeout by deadline |
| Extending SQS visibility infinitely | Messages stay pinned on hung workers | Maximum age and watchdog |
| Prefetch too large | Heap/unacked grow | Bound in-flight count and bytes |
| Unbounded local queues | OOM and rising latency | Bounded queues/backpressure |
| Holding DB connections during retry wait | Pool exhaustion | Rollback/close before backoff |
| Acking then continuing to use pooled buffers | Use-after-release | Copy or transfer ownership |
| Cancelling Future and closing resources immediately | Worker may still be using them | Wait for operation to stop |
| Acking all outstanding during shutdown | Loses uncommitted messages | Drain and leave for broker redelivery |
| Using raw IDs as metric labels | Cardinality explosion | Use low-cardinality group labels |

## 25. Code review checklist

- [ ] Durable business outcome is clearly defined before acking.
- [ ] Ack/nack semantics match the exact broker and client version.
- [ ] Each delivery receives only one terminal decision.
- [ ] DB commits occur before acking when DB is the durability boundary.
- [ ] Idempotency/inbox handling exists for redeliveries.
- [ ] Emitting new events uses outbox or proper coordination.
- [ ] Never ack merely for submitting a task to an in-memory executor queue.
- [ ] Async stages complete only after the underlying operation truly ends.
- [ ] Cancellation never frees resources while workers still use them.
- [ ] RabbitMQ multiple ack is used only with contiguously completed deliveries.
- [ ] Kafka commits offsets by contiguous per-partition watermark.
- [ ] SQS visibility timeout matches processing deadlines.
- [ ] Retries are bounded with backoff, jitter, and DLQs.
- [ ] Prefetch aligns with workers, DB pool, and payload byte budgets.
- [ ] Local queues are bounded with backpressure.
- [ ] DB transactions/connections close before retry waits.
- [ ] Payload streams/buffers have explicit owners and cleanup.
- [ ] Shutdown stops intake, drains, and handles outstanding deliveries cleanly.
- [ ] Metrics cover ack latency, unacked age, redeliveries, and resource usage.
- [ ] Crash windows, duplicates, nack loops, timeouts, and shutdown races are tested.

## Conclusion

Ack and nack instruct the broker on how to handle a delivery next, yet they do not manage all in-process resources by themselves. Acking too early risks losing non-durable work; acking too late pins delivery slots, payloads, buffers, and associated resources. Nacking without backoff can trigger redelivery loops and exhaust downstream capacity.

Place ack points after clearly defined durable outcomes. For database side effects, commit transactions before acking and use inbox/idempotency patterns to handle crash-induced redeliveries. In Kafka, commit offsets only across contiguously completed records; in SQS, manage visibility timeouts and receipt handles; in RabbitMQ, respect delivery tags, channels, and multiple-ack semantics.

Bound prefetch, worker concurrency, queue depth, and in-flight bytes within one coherent budget. Scope DB connections and payload streams tightly, never holding resources across retry waits or unrelated callbacks. On shutdown, stop intake and drain received messages; ack only durable outcomes and let the broker recover the rest. Monitor ack latency, unacked age, redeliveries, queue lag, and resource pressure to catch bottlenecks early in the message lifecycle.
