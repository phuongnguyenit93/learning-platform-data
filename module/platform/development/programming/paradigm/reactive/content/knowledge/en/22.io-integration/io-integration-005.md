# Connecting Message Queues and Controlling Consumption Rate

Message queues let services exchange data without needing to run at the same time. Producers write messages to a broker; consumers receive and process them when they have capacity. In a reactive application, the consumer typically exposes the message source as a `Flux`, then composes business processing, concurrency control, message acknowledgement, and error handling within a single pipeline.

However, Reactive Streams backpressure and broker throttling mechanisms are two related yet distinct layers. `request(n)` expresses demand at the publisher/subscriber boundary inside the application. A broker may use batch fetching, prefetch, credit, acknowledgements, or its own pause/resume mechanism. The adapter must coordinate both layers so the consumer neither pulls too much data, nor acknowledges messages before processing succeeds, nor loses data when errors occur.

This lesson belongs to the **I/O Integration** chapter of the `REACTIVE_PROGRAMMING` module, where learners practice asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure alongside `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. The main examples use Reactor Kafka to illustrate how to receive messages, regulate consumption rate, commit offsets, and recover when the consumer encounters failures.

## 1. Data flow from producer to reactive consumer

A message broker typically sits between producers and consumers:

```text
Producer A ----+
               |
Producer B ----+----> Message broker ----> Consumer adapter
               |                               |
Producer C ----+                               v
                                           Flux<Message>
                                                |
                                                v
                                      Reactive processing
                                                |
                                                v
                                      Acknowledge / commit
```

The broker retains messages according to system policy. The consumer adapter reads messages and feeds them into the reactive pipeline. Once processing finishes, the consumer acknowledges or commits the read position according to the broker protocol.

In a reactive consumer, the typical steps are:

1. Configure connection settings, consumer group, topic, or queue.
2. Subscribe to the message source to create a `Flux` stream.
3. Deserialize payloads into domain types and validate data.
4. Execute business processing with appropriate concurrency.
5. Acknowledge or commit only after successful processing according to the chosen policy.
6. On failure, apply bounded retries, route unprocessable messages to a dead-letter queue (DLQ), or let the broker redeliver.
7. When the service shuts down or the subscription is canceled, release the consumer and related resources.

Message consumption streams are usually long-lived. Therefore, treat the subscription as a service resource with an explicit startup and shutdown lifecycle.

## 2. Application backpressure vs. broker flow control

Reactive Streams defines demand via `Subscription.request(n)`. The subscriber requests `n` more items; the publisher must not emit beyond the total granted demand. This allows operators to coordinate pace along the pipeline.

Brokers may regulate delivery in their own ways:

- Kafka reads in batches via poll/fetch and manages offsets and partition assignments.
- RabbitMQ provides prefetch / quality-of-service settings and delivery acknowledgements.
- Some brokers or clients use credit, flow control, or limits on unacknowledged messages.

The reactive adapter bridges these two layers. For example, when downstream has no remaining demand, the adapter can hold a bounded number of prefetched items and pause reading more from the broker. When downstream resumes requesting, the adapter can resume receiving.

Do not assume `request(1)` always means the broker sends exactly one message. The broker may already have fetched a batch, and the adapter may be holding several records in an internal buffer. Demand controls emission from publisher to subscriber; fetch sizes, prefetch, and internal queues still depend on client configuration.

### Limits that need coordination

| Layer | Parameter or mechanism | Purpose |
|---|---|---|
| Reactive Streams | `request(n)` | Bounds how many items the subscriber requests. |
| Reactor Kafka | `receive(prefetch)` | Adjusts how many records are pre-requested at the receiver boundary. |
| Kafka consumer | `max.poll.records` | Caps the maximum number of records returned in a single poll. |
| Kafka consumer | `max.poll.interval.ms` | Bounds the interval between polls before a consumer may be considered inactive. |
| RabbitMQ | `basic.qos` / prefetch count | Limits how many unacknowledged deliveries the broker sends to a consumer. |
| Pipeline | `flatMap` concurrency | Bounds the number of active inner publishers or processing operations. |
| Operator | `publishOn` prefetch, buffers | Bounds how many items are prefetched or queued across an asynchronous boundary. |

These limits do not substitute for one another. For example, bounding `flatMap` concurrency does not automatically bound how many records the client has already fetched into memory. Conversely, a low broker prefetch does not automatically limit how many tasks downstream spawns if the pipeline opens many concurrent inner publishers.

## 3. Connecting to Kafka with Reactor Kafka

Reactor Kafka provides `KafkaReceiver` to expose record consumption as `Flux<ReceiverRecord<K, V>>`. Each record carries a key, value, Kafka metadata, and a `ReceiverOffset` used to acknowledge or commit.

Example receiver configuration:

```java
Map<String, Object> consumerProperties = new HashMap<>();
consumerProperties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
consumerProperties.put(ConsumerConfig.GROUP_ID_CONFIG, "order-projection");
consumerProperties.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class);
consumerProperties.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class);
consumerProperties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
consumerProperties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

ReceiverOptions<String, String> receiverOptions =
    ReceiverOptions.<String, String>create(consumerProperties)
        .subscription(Set.of("order-events"))
        .commitInterval(Duration.ofSeconds(3))
        .commitBatchSize(100);

KafkaReceiver<String, String> receiver =
    KafkaReceiver.create(receiverOptions);
```

In this example:

- `bootstrap.servers` points to the broker.
- `group.id` identifies the consumer group.
- Deserializers convert keys and values into `String`.
- `enable.auto.commit=false` disables Kafka client auto-commit so the application controls acknowledgement/commits via Reactor Kafka.
- `auto.offset.reset=earliest` specifies where to start when the group has no valid committed offset; it does not make the consumer re-read from the beginning on every restart once offsets are committed.
- `commitInterval` and `commitBatchSize` configure committing acknowledged offsets.

`ReceiverOptions` can accept additional Kafka consumer properties such as `max.poll.records`, `max.poll.interval.ms`, `session.timeout.ms`, and security settings. Choose values based on processing throughput, maximum processing time, partition count, and broker configuration.

## 4. Receiving records as a `Flux` and processing sequentially

`KafkaReceiver.receive()` provides a `Flux` of records. You can pass a prefetch value to adjust how many records are pre-requested:

```java
Flux<ReceiverRecord<String, String>> records = receiver.receive(32);
```

Example processing each record in order of arrival:

```java
Mono<Void> consumeOrders() {
    return receiver.receive(32)
        .concatMap(record -> processOrder(record.value())
            .then(Mono.fromRunnable(
                record.receiverOffset()::acknowledge
            ))
        )
        .then();
}
```

`concatMap` moves to the next record only after the publisher processing the current record completes. Thus, this simple example preserves processing order across the received stream. `acknowledge()` is called only after `processOrder` completes successfully.

`acknowledge()` marks the offset as processed so Reactor Kafka commits it according to the configured interval or batch policy. It does not necessarily send a commit immediately. If you need to commit right at that step, `ReceiverOffset.commit()` returns a `Mono<Void>` so it can be composed directly:

```java
Mono<Void> processAndCommit(ReceiverRecord<String, String> record) {
    return processOrder(record.value())
        .then(record.receiverOffset().commit());
}
```

When using `commit()`, the pipeline waits for the commit operation to finish before proceeding. This approach is straightforward, though committing every record individually can reduce throughput. Under heavy load, batch/interval acknowledgement is usually more efficient, provided the system tolerates the corresponding redelivery window.

## 5. Choosing concurrency while preserving per-partition order

Kafka guarantees record order within a single partition. If the application needs to preserve business order per partition, do not process records from the same partition concurrently and commit offsets out of order.

One approach is to group by `TopicPartition`, process sequentially inside each group, and allow different partitions to run concurrently:

```java
int maxAssignedPartitions = 12;

Flux<Void> processing = receiver.receive(64)
    .groupBy(record -> record.receiverOffset().topicPartition())
    .flatMap(partitionRecords ->
        partitionRecords.concatMap(record ->
            processOrder(record.value())
                .then(Mono.fromRunnable(
                    record.receiverOffset()::acknowledge
                ))
        ),
        maxAssignedPartitions
    );
```

In this example:

- `groupBy` creates a group for each partition currently being received.
- `concatMap` preserves processing order within each partition.
- `flatMap` allows different partitions to be processed concurrently.
- `maxAssignedPartitions` must be large enough to consume all partition groups that could be assigned to the receiver under the active configuration.

If concurrency is smaller than the number of groups that can be created, some `GroupedFlux` instances may never be subscribed to. Unconsumed groups can hold records in queues and stall the source. Account for the maximum partitions assigned to a consumer, rebalances, and resource limits before choosing concurrency.

If parallel processing across partitions is unnecessary, `concatMap` over the entire received stream is simpler. If higher concurrency within the same partition is needed, you must design controlled offset committing. Never commit a higher offset while an earlier record in the same partition has not yet finished processing, because on consumer restart the unfinished record could be skipped.

## 6. Acknowledging and committing offsets at the right time

In Kafka, committing an offset indicates where the consumer group will resume reading. The committed offset is the next position to read, so committing after processing a record is critical to balancing no data loss against minimal duplicate processing.

Key principles:

- Do not acknowledge/commit before business processing succeeds if you want failed records to be redelivered.
- Acknowledge a record only after required side effects have been durably persisted.
- Handle duplicates, because a consumer can reprocess a record after a crash or before an offset commit completes.
- Preserve commit order within each partition, or use a configured deferred-commit mechanism whose semantics you understand.
- Do not treat `acknowledge()` as proof that the broker immediately persisted the offset; it marks the record processed and the commit may occur on a batch/interval schedule.

### At-most-once, at-least-once, and exactly-once

| Model | When acknowledgement happens | Consequence |
|---|---|---|
| At-most-once | Commit before processing. | Records may be lost if processing fails after commit. |
| At-least-once | Process successfully, then commit. | Records may be reprocessed if a crash occurs after the side effect but before commit. |
| Exactly-once within supported scope | Combine transactions/idempotency with appropriate broker mechanisms. | Requires synchronized design between offsets and side effects; not achieved automatically by reactive operators alone. |

For typical business processing, at-least-once combined with idempotency is usually the practical choice. For instance, use `eventId` as a unique key in a processed-events table or perform upserts keyed by aggregate version so redelivered records do not cause duplicate side effects.

If you need exactly-once across Kafka and an external database, you must use an appropriate transaction protocol or outbox/inbox pattern. `Mono.then(commit())` only sequences steps within the pipeline; it does not create a distributed transaction between broker and database.

## 7. Error handling, retries, and dead-letter queues

When a record fails, the application must decide whether the failure is retriable or an unprocessable data error. Do not let a single poison record stall the entire stream indefinitely without a policy.

Example error classification:

```java
Mono<Void> processRecord(ReceiverRecord<String, String> record) {
    return processOrder(record.value())
        .retryWhen(Retry.backoff(3, Duration.ofMillis(200))
            .filter(this::isTransientFailure))
        .then(Mono.fromRunnable(
            record.receiverOffset()::acknowledge
        ))
        .onErrorResume(PermanentMessageException.class, error ->
            deadLetterPublisher.publish(
                    record.key(), record.value(), error
                )
                .then(Mono.fromRunnable(
                    record.receiverOffset()::acknowledge
                ))
        );
}
```

Processing flow:

1. Invoke business logic `processOrder`.
2. Retry only errors identified as transient by `isTransientFailure`.
3. If processing succeeds, acknowledge the record.
4. If `PermanentMessageException` occurs, publish the record info and error to the DLQ.
5. Acknowledge the original record only after publishing to the DLQ succeeds.

If publishing to the DLQ fails, the original record remains unacknowledged so it can be redelivered. The DLQ should retain sufficient metadata such as topic, partition, offset, key, timestamp, event ID, and failure cause to support investigation.

Do not retry indefinitely with fixed backoff. Unbounded retries can stall a partition from advancing, increase lag, and turn a transient issue into a prolonged bottleneck. Cap attempts, use exponential backoff with jitter where appropriate, and classify errors clearly.

### Unrecovered errors terminate the subscription

If an error escapes `onErrorResume`, the publisher receives a terminal `onError`. The subscription receives the terminal signal and the consumer may need to be restarted per service policy. If you want a single failed record not to terminate the entire stream, handle errors inside that record's inner publisher and ensure the acknowledge/DLQ decision is executed properly.

Do not apply `onErrorContinue` as a general-purpose solution for message consumers. It can skip errors on specific operators without guaranteeing the record was saved or handled properly; for important messages, use an explicit error branch.

## 8. RabbitMQ: prefetch and acknowledgement

With RabbitMQ, the broker pushes deliveries to the consumer based on prefetch/quality-of-service. When the consumer has not acknowledged prior deliveries, the broker caps the number of outstanding messages by the prefetch count.

A reactive adapter like Reactor RabbitMQ can expose deliveries as a `Flux`. With manual acknowledgement mode, the application acknowledges a delivery after processing succeeds:

```java
Flux<AcknowledgableDelivery> deliveries =
    receiver.consumeManualAck("order-queue");

Flux<Void> handled = deliveries.concatMap(delivery ->
    processOrder(delivery.getBody())
        .then(Mono.fromRunnable(delivery::ack))
);
```

This snippet illustrates manual ack: `ack()` runs only after `processOrder` finishes. If processing fails, choose `nack`/reject with an appropriate requeue or dead-letter policy. Exact APIs and payload types depend on the Reactor RabbitMQ version in use.

Prefetch count limits how many unacknowledged deliveries the broker sends to a consumer. If prefetch is too large, the consumer can hold many messages in memory. If too small, throughput can drop when handling high-latency messages. Tune it based on processing duration, consumer count, and downstream capacity.

### Auto ack vs. manual ack

| Mode | When the broker considers the message acknowledged | Risk |
|---|---|---|
| Auto ack | When the delivery is sent/received in auto-ack mode. | Messages can be lost if the consumer fails before finishing processing. |
| Manual ack | When the application sends ack after processing. | Messages can be redelivered if the consumer fails before ack; requires idempotency. |

For business work that must not drop messages, manual ack after durably saving results is usually more suitable. If a message is rejected, decide explicitly whether to requeue or send to a DLQ. Continuously requeuing an unprocessable message can create a hot loop.

## 9. Bounding concurrency and in-flight work

A consumer may receive records faster than downstream services can process them. `flatMap` lets multiple inner publishers run concurrently, yet concurrency must be bounded:

```java
Flux<Void> handled = receiver.receive(64)
    .flatMap(record -> processRecord(record), 8);
```

In this example, at most eight inner publishers are processed concurrently. Prefetch 64 and concurrency 8 are two separate limits: one bounds how many records are pre-requested at the receiver, and one bounds how many concurrent processing tasks run in the operator.

If each task calls an HTTP service limited to 20 concurrent requests, setting `flatMap` concurrency much higher can overload that service. Conversely, setting concurrency too low may underutilize available capacity. Measure throughput, latency, connection counts, consumer lag, and queued records.

### Calculating accumulated work

Suppose a consumer receives an average of 700 messages/second while downstream processes only 500 messages/second. The 200 messages/second gap accumulates to roughly 12,000 messages in one minute if the source is not throttled or paused.

Queues can build up at multiple layers:

- Broker messages not yet read by the consumer.
- Records fetched/polled by the client but waiting in the receiver.
- Operators with internal prefetch or buffers.
- Inner publishers waiting on external services.
- Scheduler queues holding tasks not yet executed.
- Pending DLQ publish or commit operations.

Observing only a single queue can miss the true accumulation point. Monitor consumer lag, prefetch, in-flight record counts, queue sizes, processing duration, and retry counts.

## 10. Coordinating schedulers with I/O and business processing

If the consumer uses reactive drivers, you can keep the pipeline non-blocking and avoid thread hops just to process messages. If a step must invoke a blocking API such as synchronous JDBC or a legacy client, isolate that call on `boundedElastic`.

```java
Mono<Void> processOrder(String payload) {
    return Mono.fromCallable(() -> legacyOrderDao.apply(payload))
        .subscribeOn(Schedulers.boundedElastic())
        .then();
}
```

Do not call `block()` inside a record-receiving callback. Return the `Mono` of the processing operation so `concatMap` or `flatMap` manages lifecycle and concurrency.

If a processing step is heavily CPU-bound, you can shift that transformation onto `Schedulers.parallel()`:

```java
Mono<ValidatedOrder> validate(String payload) {
    return Mono.fromCallable(() -> expensiveValidation(payload))
        .subscribeOn(Schedulers.parallel());
}
```

Use `parallel` only for non-blocking CPU-bound work. Putting JDBC or network-waiting operations on `parallel` can block workers and delay other tasks.

## 11. Rebalance, shutdown, and consumer lifecycle

A Kafka consumer group can rebalance when a new instance joins, an old instance leaves, or partition assignments change. During a rebalance, a consumer may lose ownership of partitions and must stop processing records belonging to those partitions per the client protocol.

Key considerations:

- Keep processing times within bounds compatible with `max.poll.interval.ms` and receiver configuration.
- Do not let processing tasks hang indefinitely without timeouts or cancellation mechanisms.
- Do not commit offsets for records that have not finished processing successfully.
- When partitions are revoked, finish or stop in-flight work safely before relinquishing the partitions.
- When the service shuts down, dispose of the record-receiving subscription and await required cleanup within a bounded grace period.

Reactor Kafka exposes assignment/revocation callbacks via `ReceiverOptions` so the application can observe partition changes. You can use these callbacks to log, update metrics, or coordinate processing state. Avoid long blocking operations inside rebalance callbacks.

Example attaching assignment observation listeners:

```java
ReceiverOptions<String, String> options =
    ReceiverOptions.<String, String>create(consumerProperties)
        .subscription(Set.of("order-events"))
        .addAssignListener(partitions ->
            log.info("Assigned partitions: {}", partitions)
        )
        .addRevokeListener(partitions ->
            log.info("Revoked partitions: {}", partitions)
        );
```

These callbacks should only be used for quick observation and lightweight state updates. Flushing or committing in-flight work must be designed according to the receiver API and broker protocol.

## 12. Testing reactive consumers

Separate single-message processing logic from the broker adapter so it can be tested with `StepVerifier`. The adapter is responsible for receiving records and acknowledging; the business service is responsible for turning payloads into outcomes.

Example handler taking a message and an acknowledgement function:

```java
record IncomingMessage(String id, String payload) {}

interface Acknowledger {
    Mono<Void> acknowledge();
}

Mono<Void> handle(
    IncomingMessage message,
    Acknowledger acknowledger
) {
    return orderService.process(message.payload())
        .then(acknowledger.acknowledge());
}
```

Testing acknowledgement only after successful processing:

```java
AtomicBoolean acknowledged = new AtomicBoolean();
IncomingMessage message = new IncomingMessage("evt-1", "order-data");

StepVerifier.create(handle(
        message,
        () -> Mono.fromRunnable(() -> acknowledged.set(true))
    ))
    .verifyComplete();

assertTrue(acknowledged.get());
```

Testing when business processing fails:

```java
AtomicBoolean acknowledged = new AtomicBoolean();

StepVerifier.create(handle(
        message,
        () -> Mono.fromRunnable(() -> acknowledged.set(true))
    ))
    .expectError(ValidationException.class)
    .verify();

assertFalse(acknowledged.get());
```

This test verifies that the handler does not acknowledge when the business publisher emits an error. In real tests, you can mock the service and acknowledger, while verifying call ordering: processing succeeds first, ack runs second.

### Scenarios worth testing

- Subscriber cancels: the receiver is disposed and stops emitting records downstream.
- Successful processing: the record is acknowledged/committed according to policy.
- Transient error: retried the exact configured number of times with backoff.
- Permanent error: published to DLQ successfully before acknowledging the original record.
- DLQ publish failure: the original record remains unacknowledged.
- Duplicate records: idempotency prevents duplicate side effects.
- Multiple records in the same partition: processing and commit order are preserved as required.
- Multiple partitions: concurrency does not exceed configured limits.
- Backpressure: prefetch and demand prevent unbounded queue growth.
- Rebalance and shutdown: in-flight work is stopped or completed according to policy.

For integration tests, you can run a test broker in the test environment and verify offsets, redelivery, DLQs, partition assignment, and consumer restart behavior. Unit tests with `StepVerifier` do not replace broker protocol tests.

## 13. Real-world scenario: updating an order projection from Kafka

A projection service consumes `OrderEvent` records from the `order-events` topic, updates an order status table, and must ensure an event is not marked processed before the database transaction commits.

One way to organize a sequential pipeline:

```java
Flux<Void> consumeOrderEvents(KafkaReceiver<String, String> receiver) {
    return receiver.receive(32)
        .concatMap(record -> {
            OrderEvent event = deserialize(record.value());

            return reactiveTransactionManager.inTransaction(
                orderRepository.apply(event)
            ).then(Mono.fromRunnable(
                record.receiverOffset()::acknowledge
            ));
        });
}
```

The example assumes `inTransaction` returns a publisher that completes only after the transaction has committed. Then the offset is acknowledged only after the projection update is durable. If the application crashes after database commit but before Kafka commits the offset, the event may be redelivered; `orderRepository.apply` should be idempotent by `eventId` or aggregate version.

For higher throughput, you can process in parallel across partitions and sequentially within each partition as shown earlier. If the database transaction and Kafka offset require an atomic guarantee across systems, you must use an appropriate transaction architecture or outbox/inbox pattern; merely placing `then(acknowledge)` does not create an atomic commit between two systems.

## 14. Reactive message consumer design checklist

- Use a broker adapter returning `Flux` or an appropriate publisher; bind the subscription to the service lifecycle.
- Distinguish Reactive Streams demand from broker fetch, poll, prefetch, and acknowledgements.
- Bound prefetch, poll batch sizes, buffers, scheduler queues, and concurrency to real resource capacity.
- Disable auto-commit if the application needs to control offsets based on processing outcomes.
- Acknowledge/commit only after required side effects are durably persisted.
- Preserve processing and commit order per partition/queue when required by business logic.
- Design for idempotency because at-least-once delivery can replay messages.
- Classify transient vs. permanent errors; apply bounded retries and backoff.
- Acknowledge the original record only after DLQ publishing succeeds.
- Never run blocking I/O on the event loop or CPU-bound schedulers.
- Handle cancellation, rebalance, and shutdown to release consumers properly.
- Monitor consumer lag, in-flight records, processing time, retries, DLQs, and commit latency.
- Unit test with `StepVerifier` and integration test against a broker for offsets, redelivery, and rebalances.

Integrating a message broker with Reactor works effectively when the adapter coordinates demand, prefetch, and acknowledgement properly. The pipeline needs to limit prefetched data, control concurrency, preserve per-partition order when required, and acknowledge messages only after durable processing. Combining these rules with idempotency, bounded retries, DLQs, and cancellation lifecycle lets consumers sustain steady throughput while preserving fault resilience.
