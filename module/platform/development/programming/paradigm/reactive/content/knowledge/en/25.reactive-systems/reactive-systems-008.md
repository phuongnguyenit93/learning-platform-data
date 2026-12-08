# Message Delivery Guarantees, Deduplication, and Processing Order

In a reactive system, events pass through multiple independent components: producers create messages, brokers store and distribute them, and consumers receive them to update state or call other services. Each boundary can fail independently. A producer may lose its connection after the broker received data but before receiving acknowledgement; a consumer may finish processing yet stop before committing its offset; a message may be redelivered; multiple consumers may complete related messages in different orders.

Delivery guarantees are therefore not just a matter of selecting a broker setting. The application must define when a message is considered received, when side effects are durable, how repeated processing is detected, and the scope within which ordering must be preserved. In a reactive pipeline, backpressure regulates consumption rate, whereas acknowledgement and commits confirm delivery progress. The two mechanisms are related but do not replace each other.

This lesson belongs to the **Reactive Systems** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; this content applies `Mono`, `Flux`, operators, schedulers, error handling, and Java pipeline testing to reliable message delivery.

Examples use Project Reactor and illustrate consumers in the style of Reactor Kafka. Names such as `eventRepository`, `brokerSender`, or `OrderEvent` represent application components; supply corresponding imports, domain types, broker configuration, and transaction manager when applying them to a project.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish at-most-once, at-least-once, and exactly-once according to the boundary the system actually guarantees.
- Explain why acknowledgement or offset commits must follow the point at which processing achieves required durability.
- Design idempotent consumers to handle redelivered messages safely.
- Use inbox and outbox patterns to coordinate message delivery with database changes.
- Preserve ordering by business key or partition without serializing the entire system.
- Design retries, dead-letter queues, and poison-message handling.
- Distinguish backpressure in `Flux` from broker acknowledgements and durable storage.
- Test duplicates, retries, processing order, commits, and crash scenarios at critical boundaries.

## 1. A Message Traverses Multiple Boundaries That Can Fail

~~~text
Producer
   |
   | publish message
   v
Broker / durable log
   |
   | deliver
   v
Consumer
   |
   | validate + process
   v
Database / external service
   |
   | acknowledge or commit offset
   v
Broker advances delivery position
~~~

Every arrow can fail or time out. A producer that sends a message and loses connectivity before receiving publish confirmation does not know whether the broker persisted the message. If it resends, the message may appear twice. If it does not resend, the message may be lost if the broker never received it.

On the consumer side, there is also a failure window: the consumer receives a message, updates the database successfully, and then the process stops before the acknowledgement or offset commit is confirmed by the broker. The broker may redeliver the message when the consumer restarts or the subscription is re-established. The consumer could then execute the side effect a second time.

This is why at-least-once delivery often leads to duplicate processing. Configuring retries alone does not eliminate this failure window. The consumer must recognize an event that has already been applied previously.

You must also define what counts as "processed." Placing a message in an in-memory queue may not be enough. If the process dies and the queue disappears, data can still be lost. For business operations requiring guarantees, acknowledge only after the database transaction commits or after the target system confirms durable persistence.

## 2. Three Common Delivery Models

At-most-once, at-least-once, and exactly-once describe how many times a message or effect is observed within a defined scope. They do not automatically imply that an entire distributed business workflow shares the same guarantee.

| Model | Typical Confirmation Timing | Consequence on Failure | Trade-off |
|---|---|---|---|
| At-most-once | Acknowledge or commit before processing | Messages can be lost if the process stops after commit but before side effects | Accepts data loss to avoid redelivery from processing failures |
| At-least-once | Process successfully, then acknowledge or commit | Redelivery possible if side effect finishes yet commit is unconfirmed | Avoids losing messages in the processing window; requires idempotency |
| Exactly-once within supported scope | Outcome and progress commit atomically in the same transaction | Eliminates duplicate outcomes within that transaction boundary | Covers only resources participating in the transaction |

### At-Most-Once

The consumer commits the offset or acknowledges before processing. If the process stops after committing, the broker considers the message consumed even though the side effect never occurred. This approach may suit telemetry where data loss is acceptable, but is unsuitable for payment commands or balance updates.

### At-Least-Once

The consumer processes first and acknowledges or commits afterward. If processing fails, the message remains unacknowledged and can be redelivered. If the side effect commits yet the acknowledgement is lost, the message may also be redelivered. Therefore, consumers require idempotency. This is the standard model for business workflows that must avoid message loss; combine it with bounded retries, deduplication, and backlog monitoring.

### Scoped Exactly-Once

Brokers supporting transactions can guarantee reading, processing, and writing messages within the same broker transaction. For example, Kafka supports transactional consume-transform-produce, where output records and consumer offsets commit in the same Kafka transaction. Downstream consumers read with an appropriate isolation level so they do not observe uncommitted transaction data.

This guarantee does not automatically cover external databases, emails, HTTP services, or physical devices. If a consumer updates a database and then commits a Kafka offset, those two operations do not become an atomic transaction merely because broker exactly-once is enabled. For side effects outside the broker, use idempotency, inbox/outbox, or an appropriate coordination protocol. Whenever stating exactly-once, always specify the exact scope guaranteed: messages inside the broker, outcomes inside a single transaction, or observable business effects.

## 3. Acknowledgements and Offset Commits Must Follow Processing

In queue brokers, acknowledgement typically signals that the consumer has processed a message. In Kafka, consumer offset commits record partition consumption progress. API details vary, but the design principle is the same: confirm only after protected work has reached a durable state.

With Reactor Kafka, the receiver emits `ReceiverRecord`; each record carries a `ReceiverOffset` to acknowledge or commit:

~~~java
Flux<ReceiverRecord<String, OrderEvent>> records =
    receiver.receive();

Flux<Void> processing =
    records.concatMap(record ->
        processOrder(record.value())
            .then(record.receiverOffset().commit())
    );
~~~

This is the simplest form: finish processing the record, then commit the offset. `concatMap` preserves processing order within this subscription and advances to the next record only after the current record's Publisher completes. This is easy to reason about, though it limits throughput to sequential execution for this stream.

In Reactor Kafka, `acknowledge()` marks an offset as processed so configured commit mechanics can batch multiple offsets; `commit()` requests committing acknowledged offsets up to that position. Consult the documentation and configuration of your Reactor Kafka version to understand commit intervals, batch sizes, retries, and rebalance behavior. Do not treat an `acknowledge()` call as proof of immediate broker commit confirmation. With manual-acknowledgement queue brokers, ack only after side effects complete or are persisted durably for continued processing.

### Why Not Commit Before Side Effects?

~~~java
receiver.receive()
    .concatMap(record ->
        record.receiverOffset().commit()
            .then(processOrder(record.value()))
    );
~~~

If the commit succeeds and `processOrder` fails or the process stops, the broker will not redeliver that record under the committed offset. The side effect is lost. That is an at-most-once choice. For at-least-once, the order must be process first, then commit. Still, if processing commits to the database and the offset commit fails, the broker may replay the record. The consumer must tolerate that scenario.

### Offset Commits Do Not Confirm Individual Records Independently

Kafka tracks offsets per partition. Committing a record's offset typically represents the next position to read, so committing a higher offset can mark lower offsets as consumed as well. If records within the same partition are processed in parallel and a higher-offset record finishes before a lower-offset one, committing the higher offset too early can lose the lower-offset record if the process stops.

~~~text
Partition P:
offset 10 ---- still processing slowly
offset 11 ---- processing finished
offset 12 ---- processing finished

Committing up to 13 may cause the broker to skip offset 10 upon restart.
~~~

When processing per partition, preserve completion order or commit only up to the highest contiguous offset whose preceding records have all finished. The simplest approach is `concatMap` per partition. If parallelism is required, track contiguous completed offsets and test thoroughly across rebalances and crashes.

## 4. Idempotency: Repeating Processing Without Repeating Side Effects

An idempotent operation can be executed multiple times with the same key or input without duplicating the final business outcome. For example, setting an order status to `SHIPPED` can usually be designed idempotently; adding 100,000 VND to a balance is not naturally idempotent if invoked twice.

Messages should carry a stable `eventId` generated by the producer and preserved across all retries. Consumers use `eventId` to recognize already processed messages.

~~~java
Mono<Void> handle(OrderEvent event) {
    return transactionalOperator.transactional(
        inboxRepository.insertIfAbsent(event.eventId())
            .flatMap(inserted -> {
                if (!inserted) {
                    return Mono.empty();
                }
                return orderRepository.apply(event);
            })
    );
}
~~~

Assume `insertIfAbsent` returns `Mono<Boolean>` and the database enforces a unique constraint on `event_id`. If `eventId` already exists, the insert returns `false` and the business update is skipped. If absent, the inbox record and business change execute in the same database transaction.

A critical requirement is that the inbox record and business update participate in the same transaction. If the inbox write commits and the business update happens in a separate transaction, the process can stop between the two steps: a redelivery sees `eventId` already exists and skips, even though the business change never happened.

### Why Unique Constraints Matter

Two copies of the same `eventId` can arrive nearly simultaneously from two consumers or two retry paths. An application-level check-then-insert has a race condition: consumer A and consumer B both see the event is absent and both apply the business update. A database unique constraint serves as the atomic arbiter. Only one insert succeeds; the other consumer detects the duplicate record and skips reapplying the side effect.

If multi-step event processing is needed, store inbox statuses such as `RECEIVED`, `PROCESSING`, `COMPLETED` and manage leases/timeouts. Complex state machines are only needed when business rules require mid-step recovery; for a short transaction, writing the inbox and business change together is usually simpler.

### Idempotency Keys Must Be Stable

Do not generate a new `eventId` on each retry. If a retry creates a new key, the consumer cannot recognize it as the same event. Keys must be generated at the business source or derived from stable producer message identity. For client commands, an idempotency key can be attached to the request and stored with its result; if the client resends the request after a timeout, the server returns the result of the already executed operation rather than running it again.

## 5. Outbox: Saving Business Changes and Events in the Same Transaction

A common bug occurs when an application updates the database and then publishes an event:

~~~java
orderRepository.save(order)
    .flatMap(saved ->
        brokerSender.send(new OrderCreated(saved.id()))
            .thenReturn(saved)
    );
~~~

If the database commits yet publishing fails, the system has an order with no event. If publishing succeeds yet the database rolls back, consumers may receive an event for a non-existent order.

Transactional outbox resolves this non-atomicity by writing the event inside the same database transaction as the business change:

~~~java
Mono<Order> createOrder(Order order) {
    return transactionalOperator.transactional(
        orderRepository.save(order)
            .flatMap(saved ->
                outboxRepository.insert(
                    OutboxEvent.orderCreated(saved)
                ).thenReturn(saved)
            )
    );
}
~~~

After commit, both the order and outbox record exist, or both roll back. A separate publisher reads the outbox and sends events to the broker:

~~~java
Flux<Void> publishOutboxBatch() {
    return outboxRepository.findUnpublishedBatch(100)
        .concatMap(entry ->
            brokerSender.send(entry.event())
                .then(outboxRepository.markPublished(entry.id()))
        );
}
~~~

This example assumes the `Mono` from `brokerSender` completes only after the broker acknowledges receipt of the event. If the API only confirms placement into an internal buffer, await proper publisher confirmation before marking published.

The outbox eliminates the gap between database commit and event record creation, yet the publisher can still fail after the broker receives the message and before `markPublished` completes. On the next run, it resends the same event. Therefore, outbox typically yields at-least-once delivery; consumers still need idempotency.

### Preventing Two Publishers from Sending the Same Outbox Record

If multiple workers read unpublished records concurrently, use a claim mechanism so they do not send the same record simultaneously. You can use status fields, leases, conditional updates, or `SELECT ... FOR UPDATE SKIP LOCKED` depending on the database. Claims must have an expiration or recovery mechanism if a worker dies while holding a lease.

Do not mark a record published before the broker confirms. Doing so risks losing the event if publishing fails. If the broker received the message yet the database mark failed, accept potential duplicate delivery and rely on stable `eventId` plus consumer deduplication.

## 6. Inbox on the Consumer Side

Outbox ensures the producer has a durable record to resend. Inbox helps the consumer handle redeliveries safely. The two patterns complement each other:

~~~text
Producer database transaction
  +-- update business data
  `-- insert outbox(eventId)
             |
             v
       Outbox publisher
             |
             v
           Broker
             |
             v
       Consumer handler
  +-- insert inbox(eventId) with unique key
  +-- apply business update
  `-- commit one database transaction
~~~

When the consumer receives `eventId` for the first time, the inbox insert and business update commit together. If it receives the same `eventId` again, the unique constraint signals a duplicate and the consumer skips the already completed side effect.

An inbox record should be considered complete only when the associated business change has committed. If multi-step processing state is required, define explicit intermediate states and recovery paths.

### Deduplication Retention Period

Do not delete inbox records too early. Brokers may replay from old offsets, messages may be resent after prolonged outages, or operators may rerun batches. If the deduplication record was purged before the replay window closed, old events can be applied again.

Retention should exceed the maximum system replay or retry window, accounting for backup restores, disaster recovery, and operational procedures. For financial or audit workflows, long-term trails or unique-constrained business keys may be needed.

## 7. Processing Order: Defining the Scope to Preserve

Ordering has multiple levels: the order a producer sends into a partition or queue; the order a broker delivers to a consumer; the order a consumer completes side effects; the order changes become visible in the database; and global order across partitions or producers.

Brokers typically guarantee ordering only within a specific scope. Kafka guarantees order within a single partition, with no global order across partitions. A queue may deliver in FIFO order, yet concurrent processing of multiple messages can still make completion order differ from arrival order.

### Partitioning by Business Key

If events for the same order must preserve ordering, use `orderId` as the message key so the broker routes them to the same partition:

~~~text
order-101: CREATED -> PAID -> SHIPPED  (same partition)
order-202: CREATED -> CANCELLED       (may be in another partition)
~~~

Consumers can process different partitions in parallel while preserving order within each partition. This provides scalability while keeping per-aggregate ordering intact. Do not use a single constant key for all messages if global ordering is unnecessary, because it funnels all data into one partition; likewise, do not use random keys for events of the same aggregate if ordering must be kept.

### Sequential Processing Within Each Partition

Reactor Kafka exposes partitioned streams via `receivePartitioned()` in versions supporting this API. You can process each partition sequentially while running multiple partitions concurrently:

~~~java
receiver.receivePartitioned()
    .flatMap(
        partition ->
            partition.concatMap(record ->
                processIdempotently(record.value())
                    .then(record.receiverOffset().commit())
            ),
        partitionConcurrency
    );
~~~

`concatMap` preserves ordering inside each partition. The outer `flatMap` lets multiple partitions run concurrently. `partitionConcurrency` should match assigned partition count and database capacity. This is a general pattern; verify exact APIs and offset commit mechanics for your Reactor Kafka version. When using batched commits or `acknowledge()`, still ensure you never commit past an earlier unfinished record in the same partition.

### There Is No Free Global Ordering

If two aggregates live in different partitions, consumers may process them concurrently and finish in a different order. If business rules truly require global ordering, a single serialization point or single ordering source is needed. That usually reduces scalability and must be justified by business requirements.

## 8. Parallel Processing and Offset Commits Can Lose Data

`flatMap` increases concurrency yet can complete records out of arrival order. In Kafka, offset commits track per-partition progress, not independent per-record acknowledgements.

Suppose offset 40 is slow and offset 41 finishes quickly. If the consumer commits next offset 42 before offset 40 finishes, the broker may resume from 42 after a restart. Offset 40 is skipped even though its side effect never ran.

Three strategies exist:

1. **Serialize within a partition:** use `concatMap` so the previous record finishes before starting the next. This is easy to understand and safe for ordering.
2. **Parallelize across partitions:** each partition has one sequential stream; partitions execute concurrently.
3. **Track contiguous completed offsets:** allow parallel execution inside a partition, but commit only the highest offset where all preceding offsets have completed. This is complex and must handle gaps, retries, rebalances, and cancellation.

Do not run unbounded `flatMap` over a partition and commit records independently without understanding cumulative commit semantics. Test crashes occurring after a later record completes while an earlier record is still running to catch such bugs.

## 9. Retries, Backoff, and Dead-Letter Queues

Retries help with transient errors such as timeouts, broker unavailability, or database connection resets. Infinite retries can stall a partition, hold connections, and grow backlogs. Retries need bounds, backoff, and error classification.

~~~java
Mono<Void> processRecord(ReceiverRecord<String, OrderEvent> record) {
    return Mono.defer(() ->
            processIdempotently(record.value())
        )
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(3))
                .filter(this::isTransient)
        )
        .then(record.receiverOffset().commit());
}
~~~

`Mono.defer` ensures each retry re-invokes the processing operation. Retries apply only to errors classified as transient. If retries are exhausted, the Publisher emits an error and the commit does not run; the unconfirmed record may be redelivered according to broker configuration and consumer lifecycle.

| Error Type | Example | Handling Approach |
|---|---|---|
| Transient | Brief timeout, intermittent DB connection, temporary rate limit | Bounded retry with backoff |
| Invalid data | Missing required field, unsupported schema | Write to dead-letter with payload and cause |
| Rejectable business error | Order already closed, insufficient limit | Record business rejection according to domain model |
| Programming bug | Unexpected null, invariant violation | Do not retry blindly; alert or escalate for investigation |

### Commit Only After Dead-Letter Delivery Is Confirmed

~~~java
Mono<Void> processOrDeadLetter(ReceiverRecord<String, OrderEvent> record) {
    OrderEvent event = record.value();

    return processIdempotently(event)
        .onErrorResume(
            this::isPermanent,
            error -> deadLetterSender.send(
                event.eventId(), event, error
            ).then()
        )
        .then(record.receiverOffset().commit());
}
~~~

This pattern assumes the dead-letter sender's `send` completes only after the broker confirms message receipt. If dead-letter publishing succeeds yet the original offset commit fails, the original record may be redelivered and the dead-letter entry sent twice. Dead-letter consumers also need `eventId` and idempotent handling.

Do not send transient errors straight to a DLQ if the system can recover. Likewise, do not commit a permanently failed record before its payload and failure cause are durably stored for investigation.

### Retries Can Break Ordering

If record A fails and is delayed for retry while record B for the same aggregate keeps processing, B can finish before A. If business rules require ordering, pause the partition/queue, hold subsequent records until A resolves, or route A into a bounded error workflow before continuing. Do not apply independent per-record retry delays while ignoring ordering dependencies.

## 10. Backpressure Is Not Acknowledgement

In Reactor, backpressure governs how many elements downstream requests from upstream. It prevents a reactive consumer from receiving more elements than it currently demands. However, backpressure does not confirm that messages were durably processed.

| Mechanism | Question Answered | What It Does Not Guarantee |
|---|---|---|
| `request(n)` | How many more elements can the consumer receive? | Whether side effects committed or messages were acked |
| Pipeline buffer | How many waiting elements are held? | Whether data survives a process crash |
| Acknowledge | Up to where does the consumer report processing? | Whether external side effects outside the broker are atomic |
| Offset commit | What consumption progress does the broker persist? | Whether database and broker committed in one transaction |
| Inbox/idempotency | Does repeated processing re-run side effects? | Whether a message is always delivered if producer publishing failed |

For example, `buffer(100)` groups 100 records into a batch. That does not mean the broker saved or the consumer acknowledged the batch. If the process dies before committing, the broker can redeliver those records. If the buffer lives in memory, it disappears when the process stops.

Similarly, `limitRate` throttles requests at a reactive boundary without replacing queue bounds in brokers, databases, or HTTP clients. Monitor demand, prefetch, in-flight records, lag, pending acknowledgements, and commit latency.

## 11. Testing Duplicates, Retries, and Ordering

A delivery test suite must verify boundaries, not just check that a mapping function returns the right object.

### Duplicates Must Not Apply Side Effects Twice

~~~java
@Test
void duplicateEventIsAppliedOnlyOnce() {
    OrderEvent event = new OrderEvent("evt-100", "order-7");

    StepVerifier.create(handle(event).then(handle(event)))
        .verifyComplete();

    StepVerifier.create(orderRepository.findById("order-7"))
        .assertNext(order ->
            assertEquals(1, order.appliedEventCount())
        )
        .verifyComplete();
}
~~~

The test assumes `handle` uses an inbox with a real unique constraint and transaction. Sending the same `eventId` twice applies the business effect only once. In integration tests, verify the inbox record and business change reside in the same transaction.

### Commit Runs Only After Successful Processing

~~~java
AtomicBoolean processed = new AtomicBoolean();
AtomicBoolean committed = new AtomicBoolean();

Mono<Void> work =
    Mono.fromRunnable(() -> processed.set(true))
        .then(Mono.fromRunnable(() -> {
            if (!processed.get()) {
                throw new IllegalStateException("commit too early");
            }
            committed.set(true);
        }));

StepVerifier.create(work).verifyComplete();
assertTrue(processed.get());
assertTrue(committed.get());
~~~

This tests simulated pipeline ordering. Integration tests with a broker must verify offsets are actually committed after side effects commit, and verify records can be redelivered when processing fails before commit.

### Processing Errors Must Not Commit

~~~java
AtomicBoolean committed = new AtomicBoolean();

Mono<Void> work =
    Mono.<Void>error(new IllegalStateException("database unavailable"))
        .then(Mono.fromRunnable(() -> committed.set(true)));

StepVerifier.create(work)
    .expectErrorMessage("database unavailable")
    .verify();

assertFalse(committed.get());
~~~

When processing errors, the commit step after `then` does not run. This test verifies control flow; complement it with integration tests verifying the real broker can still redeliver the record.

### Ordering Within a Partition

~~~java
StepVerifier.create(
        Flux.just(1, 2, 3)
            .concatMap(value ->
                Mono.delay(Duration.ofMillis(10)).thenReturn(value)
            )
    )
    .expectNext(1, 2, 3)
    .verifyComplete();
~~~

`concatMap` waits for each inner Publisher to finish before starting the next element, so output preserves source order. Replacing it with `flatMap` can alter completion order when tasks take varying times. With a real broker, test multiple records on one partition, multiple partitions, and rebalance scenarios.

### Testing the Crash Window

Create an integration test simulating: the consumer updates the database and commits the transaction; the test intentionally skips committing the offset or stops the consumer before the commit step; restart the consumer so the record is redelivered; verify the inbox detects the already processed `eventId` and does not duplicate the business effect. This is a crucial test for at-least-once delivery. A unit test merely calling `handle` twice does not fully simulate broker redelivery after a process crash.

## 12. Operational Observability and Recovery

Delivery guarantees require continuous monitoring. Code-correct pipelines can still stall when backlogs grow or DLQs accumulate.

Monitor:

- **Consumer lag:** gap between the latest offset and committed offset.
- **Processing latency:** time from receipt until side effects complete.
- **Commit latency and commit failures:** duration and failure count of commits.
- **Redelivery/duplicate rate:** count of messages redelivered or flagged as duplicates by the inbox.
- **Retry count:** retries broken down by error type.
- **DLQ volume and age:** count and age of messages awaiting investigation.
- **In-flight records:** records received but not yet finished/committed.
- **Partition assignments/rebalances:** rebalance frequency and consumer pause duration.
- **Outbox backlog:** unpublished records and age of the oldest pending entry.

When lag climbs, distinguish whether producers are emitting too fast, consumers are slow, the database is bottlenecked, commits are failing, or a partition is blocked by a poisoned message. Simply adding consumers does not always raise throughput: consumer count in a consumer group is bounded by assigned partition count.

### Controlled DLQ Recovery

A DLQ is not a place to dump data and forget it. Store `eventId`, key, payload, schema version, failure timestamp, and cause; classify whether the failure requires a data fix or code fix; check whether the message remains valid in business order upon replay; fix the data or consumer and replay with the stable `eventId`; rely on inbox/idempotency so replay does not duplicate already completed side effects; record who or which job replayed it, when, and the outcome.

If replaying an older message after the aggregate has already moved to a newer state, the consumer should check version or sequence so stale data does not overwrite newer state.

## 13. Common Design Mistakes

- **Acknowledging before side effects are durable:** a process crash after ack can lose business work. Under at-least-once, process and commit side effects first, then ack/commit offset.
- **Assuming finished processing means the broker knows:** side effects may commit while the acknowledgement never reaches the broker. Messages can still be redelivered; idempotency is required.
- **Generating a new UUID on every retry:** each attempt looks like a brand-new message and deduplication fails. Keep `eventId` stable.
- **Checking duplicates only in application code:** two consumers can pass the check concurrently. Use a unique constraint or atomic operation in the deduplication store.
- **Writing inbox and business effects in separate transactions:** crashing between them can mark the event processed without applying business changes. Combine them in one transaction when sharing a database.
- **Publishing messages then updating the database without an outbox:** systems can diverge when one step succeeds and the other fails. Persist outbox records in the business transaction.
- **Committing offsets past unfinished records:** parallel partition processing can drop records after a crash. Serialize or commit only contiguous completed offsets.
- **Assuming brokers guarantee global order:** ordering usually holds only within a single queue or partition. Partition by aggregate key when entity ordering matters.
- **Infinitely retrying a poison message:** a single record can stall a partition and inflate lag. Classify errors, bound retries, and use controlled DLQs.
- **Confusing backpressure with durable delivery:** `request(n)` regulates in-memory flow; it does not persist data across crashes or replace acks/commits.
- **Calling the whole system exactly-once:** broker transactions do not automatically cover external databases or emails. State exact guarantee boundaries and use outbox/inbox for external side effects.

## 14. Delivery Guarantee Design Process

Before deploying a consumer or producer, answer:

1. **Is message loss acceptable?** Choose at-most-once or at-least-once based on business requirements.
2. **What defines successful processing?** After database write, after API call, or after durable queue persistence?
3. **Where does acknowledgement/commit occur?** Confirm only after protected work completes.
4. **What is the event identity?** Is there a stable key across retries, replays, and producer restarts?
5. **Where does deduplication live?** Is there a unique constraint and shared transaction with business updates?
6. **Does the producer need an outbox?** If database changes and publishing must coexist atomically, write an outbox record in the transaction.
7. **At what scope must ordering hold?** Aggregate key, partition, queue, or global?
8. **How does concurrency affect offsets?** Could offsets commit past unfinished records?
9. **How are errors classified?** Transient retries, permanent DLQ, alerts for programming bugs.
10. **How are backpressure and buffers bounded?** Track demand, prefetch, in-flight items, and broker lag.
11. **Is replay safe?** Preserve `eventId`, validate sequence/version, and enforce idempotency.
12. **Have crash windows been tested?** Simulate successful side effects followed by failed ack/commit.

A reliable design never hinges on a single broker flag. It combines stable identity, properly timed confirmation, idempotent processing, clearly scoped ordering, and observable recovery workflows.

## 15. Practice Exercise

An e-commerce service receives `OrderCreated` from a broker. The consumer must create a shipment record in the database and then emit `ShipmentRequested` to another topic. Events for the same order must be processed in order. The consumer may restart at any time.

Design the producer and consumer, then answer:

1. How should the producer creating `OrderCreated` assign a stable `eventId` so retries do not create new identities?
2. If the producer saves orders to the database and publishes `OrderCreated`, why does a transactional outbox avoid the state where an order is committed yet the message was never sent?
3. Should the consumer commit its offset before or after the transaction creating the shipment record finishes? What happens if the process stops between the two steps?
4. If the database commits yet the offset is not committed, what must the consumer do when `OrderCreated` is redelivered?
5. Within which transaction must the unique-constrained inbox reside alongside creating the shipment record?
6. How do you partition by `orderId` to preserve event ordering for the same order?
7. Why can concurrent `flatMap` processing within one partition commit offsets past unfinished records?
8. How should database timeout errors be retried? Through what workflow should invalid payloads go to a DLQ?
9. If sending `ShipmentRequested` succeeds yet marking the outbox entry published fails, where will the duplicate be handled?
10. Write an integration test simulating a successful database commit, failed offset commit, consumer restart, and record redelivery.

The exercise should clearly define transaction boundaries across the database, broker, and consumer. If `ShipmentRequested` is emitted to the broker, use a second outbox inside the shipment-creation transaction so you do not depend on a publish call outside the database transaction.

## Conclusion

Reliable message delivery requires precisely defining when processing is considered complete. At-most-once can lose data; at-least-once can redeliver and requires idempotent consumers; exactly-once is meaningful only within the transaction boundary a broker or system genuinely supports. Inbox and outbox coordinate databases with message brokers, while partition keys and per-partition sequential processing preserve ordering within the required business scope. Backpressure controls pipeline demand, while acknowledgements/offset commits confirm durable progress. Combining these mechanisms with bounded retries, DLQs, metrics, and crash-window tests allows reactive systems to recover safely from failures.
