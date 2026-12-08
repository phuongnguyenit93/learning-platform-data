# Durable Queues, Message Acknowledgements, and Consumer Recovery

In a distributed system, producers typically send work to a message broker or queue so consumers can process it asynchronously. This organization decouples send time from processing time, absorbs traffic bursts, and allows scaling the number of workers. Yet for a system to tolerate failures, three questions must be answered: will messages survive a broker restart, how does the producer know when the broker has safely accepted them, and what must a consumer do if its process dies mid-processing?

Three foundational mechanisms are **durable queues / message persistence**, **acknowledgements**, and **consumer recovery**. They work together to reduce message loss and recover work after incidents. However, acknowledgements do not automatically ensure a task executes only once: if a consumer finishes applying a business effect and then crashes before acking, the broker may redeliver the message. Consequently, practical designs usually pair at-least-once delivery with idempotent processing.

## 1. Producers, brokers, queues, and consumers

A message queue typically comprises:

- **Producer:** the application that creates and sends messages.
- **Broker:** the service that receives, stores, routes, and distributes messages.
- **Queue or log:** storage holding unprocessed/uncompleted messages according to the broker's model.
- **Consumer:** the application that receives messages and performs work.
- **Acknowledgement (ack):** a signal telling the broker that a delivery or processing step has reached a defined milestone.

```mermaid
flowchart LR
    P[Producer] -->|Publish message| B[Message broker]
    B --> Q[(Durable queue / log)]
    Q -->|Deliver| C[Consumer]
    C -->|Ack / commit progress| B
    C --> DB[(Database / external service)]
```

Producers and consumers do not need to run simultaneously. The broker can hold messages while a consumer is paused, restarting, or busy with earlier messages.

A queue is a work-queue model; partitioned logs like Kafka store and track progress differently. Principles regarding durability, acknowledgement, retries, and recovery still apply, though exact terms and semantics vary across products.

## 2. Durable queues and persistent messages are two distinct concepts

A **durable queue** describes the ability of queue metadata/structure to survive a broker restart. A **persistent message** describes the requirement to write the message itself to durable storage rather than keeping it solely in RAM.

These two concepts do not substitute for one another:

| Queue | Message | General meaning |
| --- | --- | --- |
| Durable | Persistent | Both queue and messages are configured to survive restarts per broker semantics. |
| Durable | Transient / non-persistent | Queue may survive restart, but messages may be lost. |
| Non-durable | Persistent | Message persistence does not guarantee queue metadata survives to redeliver after restart. |
| Non-durable | Transient | Both queue structure and messages can be lost on broker restart. |

Details depend on the broker and queue type. For example, in RabbitMQ, surviving restarts typically requires declaring a durable queue and publishing messages with persistent delivery mode; publisher confirms inform the producer when the broker has processed the publish up to its confirmation point. A durable queue alone does not make every message persistent.

In Kafka, data is written to on-disk partition logs according to retention and replication settings. The RabbitMQ-style durable queue concept does not map directly to Kafka; producer acknowledgements and consumer offset commits are two distinct progress milestones.

## 3. What makes a message durable?

For a message to survive faults, multiple layers of protection are needed:

1. **Broker receives message:** broker accepts the publish per protocol.
2. **Write to storage:** message or log record is written per broker persistence policy.
3. **Replication (if any):** copies are transmitted to replica nodes per configuration.
4. **Publisher confirmation:** broker informs the producer that the publish reached the defined confirmation milestone.
5. **Retention/queue policy:** unprocessed messages are not evicted by unexpected TTL, size limits, or retention policies.

Durability depends on both configuration and failure model. A confirmed message may be protected against a process restart yet still not survive total disk loss, entire zone failure, or insufficient replica configuration. Clearly define which failure classes you intend to tolerate.

### Disk writes and confirmation

Brokers may batch multiple writes to improve throughput. Therefore, "received" and "durably written per broker criteria" are not always the same instant. Publisher confirms or producer acks have specific semantics by broker, version, and configuration; consult the documentation for the system in use.

If a producer simply writes bytes to a socket and closes the connection without waiting for confirmation, it cannot know whether the broker received, stored, or rejected the message. On connection loss, the producer may need to resend and accept possible duplicates.

## 4. Publisher confirmation vs. consumer acknowledgement

Two confirmation directions are frequently confused:

| Mechanism | Direction | Question answered |
| --- | --- | --- |
| Publisher confirm / producer ack | Broker → Producer | Up to which confirmation milestone has the broker accepted the publish? |
| Consumer ack / offset commit | Consumer → Broker | How far has the consumer processed or recorded progress? |

Publisher confirm does not mean the consumer has processed the message. Consumer ack does not prove the producer knows the message was durably stored. These two milestones protect two different segments of the data pipeline.

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    P->>B: Publish message
    B-->>P: Publisher confirm
    B->>C: Deliver message
    C->>C: Process message
    C-->>B: Consumer ack / commit offset
```

In RabbitMQ, publisher confirms and consumer acknowledgements are independent mechanisms. In Kafka, producer `acks` confirm record writes per replication policy; consumer offset commits record processed positions in a partition. Avoid calling both loosely "message ack" without specifying direction and meaning.

## 5. Consumer acknowledgement: when should we ack?

A consumer ack tells the broker that a message has been processed up to a point committed by the application. For work requiring preservation of business effects, the common safe rule is:

1. Receive message.
2. Validate format and legality.
3. Perform durable business effect, such as committing a database transaction.
4. Only after the effect commits successfully, send ack or commit offset.

If you ack before saving the outcome, the consumer may die right after acking and the broker will not redeliver; the work is lost. If you save the outcome first and then die before acking, the broker may redeliver; the work may run twice. The second case is usually preferred because it can be handled with idempotency.

```mermaid
flowchart TD
    A[Receive message] --> B[Validate]
    B --> C[Apply business effect]
    C --> D{Durable transaction committed?}
    D -->|Yes| E[Ack / commit offset]
    D -->|No| F[Do not ack; retry or route to failure handling]
    E --> G[Broker may remove/advance past message]
```

"Finished processing" must be clearly defined. If a consumer calls an external service, receiving HTTP 200 might not suffice if that service processes asynchronously or has not committed data yet. Inter-system contracts must specify which durable milestone triggers the ack.

## 6. At-most-once, at-least-once, and effectively-once

Delivery semantics describe how a system handles failures and message redelivery:

| Semantics | Typical approach | Trade-off |
| --- | --- | --- |
| At-most-once | Ack/commit before processing, or no retries | No duplicate processing from redelivery, but work can be lost if consumer dies after ack. |
| At-least-once | Process first, ack/commit after success | Reduces risk of message loss, but can duplicate processing if dying before ack. |
| Effectively-once | At-least-once combined with idempotency, deduplication, or appropriate transactions | Can achieve single-occurrence business effects within protected scope; requires state and dedup-key design. |

**Exactly-once** is a phrase to use carefully. A broker can provide exactly-once semantics within a bounded scope, such as processing and writing outputs inside the broker's own transaction ecosystem. When effects also include external databases, emails, payments, or third-party APIs, ensuring the entire chain executes once usually requires coordinating transactions or target-side idempotency.

No ack mechanism alone eliminates every failure window between a broker and external effects.

## 7. Failure windows between processing and ack

Suppose a consumer receives `message-42`, updates an order in the database, and then sends an ack. There are distinct failure points:

| Time consumer fails | What can happen? | Risk mitigation |
| --- | --- | --- |
| Before starting processing | Message is unacked; broker can redeliver. | Redelivery and retry. |
| During processing, before commit | Transaction can roll back; message unacked. | DB transactions and redelivery. |
| After DB commit, before ack | DB mutated, but broker has not recorded ack; message can redeliver. | Idempotency / deduplication. |
| After ack | Broker may drop message/advance offset; if effect was not durable, work can be lost. | Ack only after durable commit. |

This is why designs normally accept duplicate delivery and make repeated processing safe.

## 8. Idempotent consumers and duplicate protection

An **idempotent** operation produces the same observable outcome whether executed once or multiple times with the same input.

For example, setting an order status to `SHIPPED` can be idempotent if the operation merely sets the status to that value. Adding 100 points to an account is not idempotent if each message delivery adds points again.

### Using message IDs and an inbox table

The producer attaches a stable ID to each event, such as `event_id`. The consumer stores processed IDs alongside the business effect within one database transaction:

```text
BEGIN DATABASE TRANSACTION

inserted = INSERT INTO processed_messages (consumer_name, message_id)
           VALUES ('billing-worker', 'event-42')
           ON CONFLICT DO NOTHING
           RETURNING message_id

IF inserted contains a row:
    UPDATE invoices
    SET status = 'PAID'
    WHERE invoice_id = 9001

COMMIT
```

This pseudocode illustrates control flow; `RETURNING` syntax and insert-result checks vary by database engine. Only when the insert actually creates a new row does the consumer update the invoice. A unique key on `(consumer_name, message_id)` prevents the same consumer from re-applying an already-processed message.

Correct flow:

1. Begin DB transaction.
2. Attempt to insert the message ID into the inbox table with a unique constraint.
3. If the ID already exists, skip the business effect because the message was previously processed.
4. If the ID is new, apply the business mutation inside the same transaction.
5. Commit transaction.
6. Ack message to broker.

If the consumer dies after commit but before ack, the message is redelivered. The next run sees the ID already present in the inbox, skips the effect, and acks the message.

### Idempotency keys at external APIs

If a consumer calls a payment API, it can send a stable idempotency key such as `payment-order-9001`. The payment service must store the key and corresponding outcome so repeated requests return the old result rather than creating a new transaction. Simply sending the same key is insufficient if the target API does not actually enforce idempotency semantics.

## 9. Durable queues in RabbitMQ

RabbitMQ clearly illustrates the differences between queue durability, message persistence, publisher confirms, and consumer acks.

### Durable queues and persistent messages

When declaring a queue, an application can set `durable=true`. When publishing a message, it can set the persistent delivery mode. To recover messages across a broker restart, appropriate configuration is required for both the queue and the messages, along with understanding the queue type in use.

Conceptual example:

```text
Declare queue:
  name = orders
  durable = true

Publish message:
  delivery_mode = persistent
  body = {"order_id": 9001}
```

Publisher confirms inform the producer that the broker confirmed the publish per RabbitMQ semantics. If the publisher loses connection before receiving confirmation, the producer does not know whether the broker accepted the message; it may need to republish and rely on message IDs/idempotency to handle duplicates.

### Consumer manual ack

With manual acknowledgement, the consumer acks only after successful processing:

```text
on_delivery(message, delivery_tag):
    try:
        validate(message)
        database_transaction:
            apply_business_change(message)
            record_processed_id(message.id)
        basic_ack(delivery_tag)
    except TemporaryError:
        basic_nack(delivery_tag, requeue=true)
    except PermanentError:
        reject_or_route_to_dead_letter(message)
```

This is pseudocode, not a literal API call across all client libraries. In RabbitMQ, delivery tags are bound to a channel; acks must be sent on the same channel that received the delivery. `basic.ack`, `basic.nack`, and `basic.reject` have distinct semantics; the `requeue` flag determines whether the message returns to the queue.

If a channel or connection closes while unacked deliveries remain, the broker can requeue those messages for other consumers. This is a common recovery mechanism when a consumer crashes.

### Prefetch and in-flight message count

QoS/prefetch caps how many unacked deliveries the broker sends to a consumer. Too high a prefetch lets one consumer hoard messages while other workers sit idle; too low a prefetch can lower throughput when processing has latency. Balance it based on processing duration, memory, and desired parallelism.

## 10. Kafka: offset commits instead of queue-style per-message acks

Kafka stores messages as records in a partition log. Consumers read by offset and track progress by committing offsets. The committed offset typically indicates the next position the consumer group will resume reading from on restart or rebalance.

An important point: Kafka does not use per-message consumer acks like RabbitMQ's queue model. Consumers typically poll a batch of records, process them, and commit offsets. Committing too early can skip unprocessed records; committing late can cause already-processed records to be re-read.

Example of a partition with offsets 100, 101, 102:

```text
Read:    100  101  102
Process:  OK   OK   in progress
Commit next offset = 102
```

Committing offset 102 indicates the consumer finished up through offset 101; upon restart, the consumer starts at 102. If the consumer commits 103 before finishing record 102 and crashes, record 102 may be skipped.

### Auto commit and manual commit

- **Auto commit:** the client automatically commits offsets per configuration. This is convenient, but you must understand commit timing relative to batch processing.
- **Manual commit:** the application decides to commit after successful processing. Avoid committing past unfinished records in the same partition.

With concurrent processing within one partition, if record offset 105 finishes before 104, do not commit offset 106 just because 105 finished. That commit could skip 104 on restart. The application must track the contiguous completed watermark in offset order.

### Consumer groups and rebalancing

Kafka assigns partitions across consumers within the same group. When a consumer dies, leaves the group, or the consumer count changes, the group may rebalance and reassign partitions. A new consumer resumes from the committed offset. Records already processed whose offset was not committed may be reprocessed; records whose offset was committed before business completion may be lost from the pipeline.

## 11. Visibility timeouts in Amazon SQS

Another queue model is the visibility timeout. When a consumer receives a message from SQS, the message is temporarily hidden from other consumers for the duration of the visibility timeout. After successful processing, the consumer calls `DeleteMessage` to remove the message from the queue.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant Q as SQS queue
    C->>Q: ReceiveMessage
    Q-->>C: Message (hidden during visibility timeout)
    C->>C: Process message
    C->>Q: DeleteMessage after commit
    Note over Q: Message removed from queue
```

If the consumer fails to delete the message before the visibility timeout expires, the message becomes visible again and can be delivered to another consumer. Therefore, the visibility timeout must exceed expected processing time; for long tasks, consumers can extend the visibility timeout using the service's mechanism.

A visibility timeout is not an absolute exclusive lock for the entire processing duration: if the timeout expires or extension fails, two consumers may process the same message concurrently. Idempotency remains necessary.

## 12. Comparing acknowledgements across brokers

| System | Producer milestone | Consumer milestone | Typical recovery |
| --- | --- | --- | --- |
| RabbitMQ | Publisher confirms | Manual consumer ack/nack/reject | Unacked deliveries requeue on channel/connection close; retry or DLQ per config. |
| Kafka | Producer `acks` and replication policy | Offset commit per partition | Consumer group rebalances and reads from committed offset. |
| Amazon SQS | API returns message ID when service accepts request | `DeleteMessage` after processing | Message reappears when visibility timeout expires if not deleted. |

API names differ, yet the design questions are identical: at what level does the producer know a message was accepted, after which milestone does the consumer confirm progress, and how does the system recover when a consumer disappears.

## 13. Retries: handling transient errors

Not all processing errors share the same cause:

- **Transient error:** timeout, network error, temporarily overloaded dependency; may succeed on retry.
- **Permanent error:** invalid schema, missing required field, unprocessable payload; continuous retrying rarely helps.
- **Poison message:** a message that consistently causes consumers to error or crash, due to malformed data, parser bugs, or processing bugs.

A retry policy should define:

- Maximum number of attempts.
- Wait interval between attempts.
- Exponential backoff and jitter.
- Which errors are retried vs. routed to DLQ.
- Maximum message lifetime.
- How to avoid retry storms when dependencies are degraded.

### Exponential backoff

Instead of retrying continuously, wait duration can grow with failure count:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n) + jitter
\]

Where `n` is the number of retries performed so far. Random jitter prevents many consumers from retrying simultaneously after an outage.

Example with 1-second base delay and 30-second cap:

| Retry attempt | Base delay before jitter |
| ---: | ---: |
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |
| 6 onward | Max 30 seconds |

Avoid tight retry sleep loops inside a consumer that leave messages unacked for too long if the broker does not support it or operations policies discourage it. Use delayed retry queues, scheduled retries, or platform-native retry mechanisms.

## 14. Dead-letter queues (DLQ)

A **dead-letter queue (DLQ)** stores messages that cannot be processed along the normal path, such as those exceeding retry limits, rejected without requeue, or expiring per dead-letter TTL rules.

DLQs help:

- Stop poison messages from looping infinitely in the main queue.
- Retain payloads and metadata for investigation.
- Allow fixing data or code bugs followed by controlled redrive.
- Monitor error types and message failure rates.

A DLQ needs an operational process:

1. Record the failure reason, timestamp, consumer version, and attempt count.
2. Restrict read access since payloads may contain sensitive data.
3. Set appropriate retention so the DLQ does not grow indefinitely.
4. Provide tooling to inspect, filter, fix, or redrive messages.
5. Avoid redriving everything at once and re-overloading dependencies.

A DLQ does not fix errors on its own. It only isolates messages and supports investigation/recovery.

## 15. Retry queues and message ordering

Retries can alter processing order. Suppose the same order has two messages:

```text
M1: OrderCreated
M2: OrderPaid
```

If M1 hits a transient error and moves to a retry queue, M2 might be processed first. That can produce an invalid business state.

Ways to handle this:

- Partition by aggregate/entity key so messages for the same entity follow one ordered lane.
- Hold later messages behind earlier ones in the same partition or sequence.
- Design consumers to check version/sequence numbers before applying events.
- Group dependent events into the same transaction or workflow state machine.
- Use out-of-band retry queues only when order does not matter or consumers tolerate out-of-order arrival.

Global ordering on distributed queues usually hurts throughput and scalability. Many systems only require per-key ordering, such as by `order_id`.

## 16. Transactional outbox: avoiding lost events between database and broker

A common bug occurs when an application both writes to a database and publishes a message:

1. DB commit succeeds.
2. Application crashes before publishing.
3. Business state changed, yet no message exists to inform other consumers.

Or publishing succeeds and then the DB rolls back, emitting a message describing a change that never existed.

The **Transactional outbox pattern** solves this by writing business changes and an outbox record inside the same DB transaction:

```mermaid
flowchart TD
    A[Application command] --> B[DB transaction]
    B --> C[Update business tables]
    B --> D[Insert outbox event]
    C --> E[Commit]
    D --> E
    E --> F[Outbox relay]
    F --> G[Publish to broker]
    G --> H[Publisher confirm]
    H --> I[Mark outbox event sent]
```

The relay reads unsent events, publishes them to the broker, and marks them sent after receiving confirmation. If the relay crashes after publishing but before marking sent, it may publish again; thus consumers still need idempotency. Outbox prioritizes ensuring events are not forgotten between DB commit and publish, accepting possible duplicates.

## 17. Transactional inbox and applying business effects

Outbox protects the publishing side. The **Inbox pattern** protects the receiving side by saving processed message IDs inside the same transaction as business mutations.

```mermaid
flowchart TD
    A[Receive message] --> B[Begin DB transaction]
    B --> C[Insert inbox ID with unique constraint]
    C --> D{New ID?}
    D -->|No| E[Skip duplicate effect]
    D -->|Yes| F[Apply business update]
    E --> G[Commit]
    F --> G
    G --> H[Ack / commit broker progress]
```

If the transaction rolls back, both inbox ID and business update roll back. If the transaction commits and the consumer crashes before acking, the message is redelivered; the unique constraint catches the duplicate and the consumer can ack without repeating the effect.

Inbox only protects effects inside the same database transaction. If the consumer calls an external service, an idempotency key or downstream workflow/outbox is needed for that side effect.

## 18. Replication, quorum, and failure domains

Durable messages on a single node can still be lost if a disk or server fails. Replication stores copies across multiple nodes to reduce data-loss risk when a node fails.

Concepts to distinguish:

- **Replication factor:** number of data copies.
- **Leader/follower:** node handling writes or coordinating replication per the broker model.
- **Quorum:** minimum number of members required to participate to reach a decision or safe confirmation.
- **Failure domain:** scope capable of failing together, such as process, machine, rack, availability zone, or region.
- **Acknowledgement policy:** conditions under which a producer receives publish confirmation.

Multiple replicas on the same host or same rack offer poor protection against host/rack outages. Distribute replicas across failure domains matching availability and cost requirements.

In Kafka, producer `acks=all` requires the leader to wait for replicas in the in-sync replicas (ISR) set per Kafka semantics; `min.insync.replicas` sets the minimum ISR threshold to accept writes when properly configured. Avoid interpreting `acks=all` as meaning every configured replica regardless of state must acknowledge.

In RabbitMQ, quorum queues use quorum-based replication to improve fault tolerance compared to single-replica queues. Choose queue types, replica counts, and failure domains appropriately; a standalone durable queue is not equivalent to quorum replication.

Replication increases durability and availability during node failures, but increases network and storage costs and can impact latency/availability if quorum is not met.

## 19. Consumer recovery after crash or restart

When a consumer dies, the broker or consumer group must identify unacknowledged work and reassign it to surviving workers.

### General recovery workflow

1. Detect consumer disconnect, heartbeat timeout, or lease expiration.
2. Identify unacked deliveries or uncommitted offsets.
3. Return messages to deliverable state, or reassign partitions to another consumer.
4. New consumer re-reads messages/records from the latest confirmed milestone.
5. Consumer applies idempotency to handle safely if prior effects already committed.
6. After successful processing, ack/commit new progress.

```mermaid
flowchart TD
    A[Consumer processing] --> B[Process crash / connection lost]
    B --> C[Broker detects failure]
    C --> D[Unacked message requeue / partition reassignment]
    D --> E[New consumer receives or resumes]
    E --> F[Check message ID / idempotency]
    F --> G[Apply effect if not already applied]
    G --> H[Commit transaction]
    H --> I[Ack / commit offset]
```

Recovery does not mean messages are immediately redelivered. Failure detection time depends on heartbeats, connection timeouts, visibility timeouts, consumer group protocols, and broker configuration.

### Controlled restarts

During new deployments or normal shutdowns, a consumer should:

1. Stop accepting new messages or stop polling new batches.
2. Wait for in-flight tasks to complete within a grace period.
3. Commit/ack completed tasks.
4. Do not ack incomplete tasks; let the broker redeliver them once the connection closes or visibility timeout expires.
5. Close channels/client connections cleanly.

If shutdown exceeds the grace period, the process may be killed. Idempotent design safely reprocesses unconfirmed work.

## 20. Visibility timeouts, heartbeats, and long-running work

For queues using visibility timeouts or leases, the message hide duration must exceed expected processing time or be renewed periodically. If processing takes longer than the timeout without renewal, the broker may deliver the same message to another consumer while the first consumer is still running.

In RabbitMQ, heartbeats/connection liveness and unacked deliveries govern detecting disconnected consumers; prefetch and ack timeouts (if configured) affect delivery holding behavior. In SQS, visibility timeouts can be extended via the appropriate API. In Kafka, heartbeats and poll intervals govern group membership and rebalancing.

These mechanisms differ, yet all require a timeout to notice when a worker stops making progress. Too short a timeout causes false redeliveries; too long delays crash recovery.

## 21. Backpressure and bounding in-flight messages

If producers send faster than consumers process, queue depth grows. Queues absorb bursts temporarily, but cannot store infinitely. When backlog grows persistently, the system needs backpressure or increased processing capacity.

Measures:

- Bound in-flight/prefetch message counts.
- Bound concurrency according to CPU, memory, and connection pools.
- Slow producers down or return overload signals.
- Scale consumers when downstream dependencies have remaining capacity.
- Apply queue quotas, TTLs, and overflow policies.
- Split workloads with different latencies or priorities into separate queues/topics when needed.

Scaling consumers endlessly can overload databases or downstream APIs, driving up retries and making queues grow even larger. Scale based on actual bottlenecks.

## 22. Ordering, partitions, and poison messages

A simple FIFO queue can maintain delivery order under certain conditions, but retries, multiple consumers, redeliveries, and concurrency can make completion order differ from send order. Kafka maintains record order within a partition; there is no global order across partitions.

If per-entity ordering matters:

- Partition using a stable key such as `customer_id` or `order_id`.
- Maintain sequential processing per key when needed.
- Attach sequence/version numbers to events to detect late arrivals.
- Design conditional updates, such as applying only newer versions.
- Route poison messages to a DLQ after bounded retries to prevent blocking progress.

Global ordering on distributed queues usually impairs throughput and scalability. Many systems only require per-key ordering, such as by `order_id`.

## 23. Observing queue and consumer health

Metrics to monitor:

| Metric | What to detect |
| --- | --- |
| Queue depth / backlog | Is pending work growing continuously? |
| Age of oldest message | How long has the oldest message been waiting? |
| Publish rate and confirm latency | Can producers send and is the broker slow to confirm? |
| Delivery/processing/ack rate | Are consumers keeping up with processing and acking? |
| Unacked/in-flight count | Are consumers holding too many unconfirmed messages? |
| Redelivery rate | Are crashes, timeouts, or late acks causing redeliveries? |
| Retry count and DLQ depth | Are business errors or poison messages rising? |
| Consumer lag (Kafka) | How many records behind the log is the consumer group? |
| Rebalance count/duration | Is consumer group membership thrashing? |
| Processing latency/error rate | Which stage is slow or failing? |

Queue depth alone is insufficient to judge health. A queue with high depth where consumers process fast and oldest-message age stays stable may simply be absorbing a burst. Conversely, small depth with a very old oldest message can signal a stuck partition or message.

Logs should include message ID, correlation ID, queue/topic, partition/offset or delivery tag as appropriate, attempt count, and consumer version. Avoid logging sensitive payloads unnecessarily.

## 24. Troubleshooting lost or duplicated messages

When investigating reports of missing messages, double processing, or stuck queues, trace the chain:

1. Determine whether the producer received publisher confirm / producer ack.
2. Check queue/topic existence, durability, message persistence, replication, and retention.
3. Check whether TTL, max length, overflow, dead-letter, or retention policies dropped messages.
4. Identify when the consumer received the message and when it acked/committed.
5. Inspect consumer logs around crash windows: before or after DB commit, before or after ack.
6. Check redelivery count, visibility timeout, heartbeats, prefetch, and consumer group rebalances.
7. Search the message ID in the inbox/deduplication store to see if the effect was applied.
8. Inspect retry queues and DLQ, classifying transient vs. permanent errors.
9. Check the outbox if events are published after DB transactions.
10. Correlate queue depth, oldest age, confirm latency, ack rate, and consumer lag.

Never delete queues, reset offsets, or purge DLQs to "clean up" before preserving evidence. Those actions can destroy data needed for recovery or root-cause analysis.

## 25. Self-check exercises

### Exercise 1: Ack before or after commit?

A consumer receives a message requesting invoice creation. Should it ack before or after the invoice-creation transaction commits?

**Solution:** Ack after the transaction commits successfully. If it acks before and crashes prior to commit, the broker may not redeliver and the invoice is lost. If it crashes after commit but before ack, the message may be redelivered; use message IDs and inbox/idempotency to avoid creating a second invoice.

### Exercise 2: Is a durable queue enough?

A queue is declared durable, yet the producer sends transient messages. Can you conclude messages are guaranteed to survive a broker restart?

**Solution:** No. A durable queue protects queue metadata; messages must be configured with appropriate persistence, and confirmation semantics, storage, and queue type must be accounted for.

### Exercise 3: Crash after commit before ack

A consumer updates the database successfully and is killed before sending ack. What can happen when another consumer recovers?

**Solution:** The broker may redeliver the message. The new consumer must detect the already-processed message ID or perform an idempotent effect, then ack.

### Exercise 4: Kafka offset commit

A consumer has read offsets 20, 21, and 22. Offsets 20 and 22 finished processing, while 21 is still in progress. Should it commit next offset 23?

**Solution:** No; committing 23 could cause the consumer to skip offset 21 on restart. Commit only up to the contiguous completed watermark—here, at most next offset 21.

### Exercise 5: Visibility timeout

A message takes 8 minutes to process, yet the visibility timeout is 2 minutes and the consumer does not renew it. What is the risk?

**Solution:** After 2 minutes, the message may become visible again and be delivered to another consumer while the first consumer is still processing it. Increase/renew the timeout and protect effects with idempotency.

### Exercise 6: Retry or DLQ?

A consumer receives JSON missing a required field, and retries cannot fix it. Should it retry indefinitely or move to the DLQ?

**Solution:** Classify it as a permanent error and route it to the DLQ or bounded error handling for investigation; infinite retries only create a loop and clog the queue.

## Key takeaways

- Durable queues protect queue structure; persistent messages protect message contents. Both must be configured properly per broker.
- Publisher confirm / producer ack confirms publishing; consumer ack / offset commit confirms processing progress. These are two separate milestones.
- Acking before durable effects can lose work; finishing effects then crashing before ack can cause duplicates.
- At-least-once combined with idempotent consumers is typically the practical way to prevent message loss and handle duplicates.
- RabbitMQ uses consumer ack/nack and unacked deliveries can requeue; Kafka tracks offset commits per partition; SQS uses visibility timeouts and `DeleteMessage`.
- Retries require error classification, backoff, jitter, and attempt bounds; poison messages should be quarantined in a DLQ.
- Outbox protects publishing after DB commit; inbox/deduplication protects consumers applying effects once inside a transaction.
- Replication, quorum, and failure domains determine broker fault tolerance; durability does not equate to surviving every possible outage.
- Consumer recovery relies on unconfirmed deliveries, offsets/leases, and redelivery or reassignment mechanisms.
- Monitor backlog, oldest-message age, unacked counts, redeliveries, retries, DLQ depth, publish confirm latency, and consumer lag to detect faults early.
