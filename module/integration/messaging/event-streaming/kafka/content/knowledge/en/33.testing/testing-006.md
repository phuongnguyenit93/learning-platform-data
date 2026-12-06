# Waiting for Asynchronous Results by Condition Instead of Fixed Time

In a Kafka system, sending a record, broker acknowledgement, consumer record delivery, and application processing completion all happen asynchronously. A test cannot assume every step will finish after an exact fixed duration. If you use `Thread.sleep(1000)` and then check the result, the test might pass on a fast machine yet fail in CI or when the broker is under load; increasing the sleep duration only slows down tests without guaranteeing the outcome is ready.

A more reliable approach is waiting on an observable condition with an explicit time limit. For example: waiting for the producer `Future` to complete, waiting for the consumer to poll a record, waiting for a listener to push an event into a queue, or waiting for database state to reach the expected value. Once the condition holds, the test proceeds immediately; if the deadline expires while the condition remains false, the test fails with enough context to investigate.

## Lesson Objectives

After this lesson, you will be able to:

- Explain why `Thread.sleep()` produces slow and flaky tests.
- Distinguish condition-based waiting from waiting for a fixed duration.
- Choose finite timeouts and reasonable polling intervals.
- Await Kafka send results via `Future` or `CompletableFuture`.
- Await consumer records with `poll()` and listener processing with queues, latches, or Awaitility.
- Test eventual state without assuming exact processing durations.
- Write tests with strong diagnostics when timeouts, retries, or consumer lag occur.

## 1. Why Should You Avoid `Thread.sleep()`?

A test often looks like this:

```java
producer.send(record);
Thread.sleep(1_000);
assertThat(repository.findById(orderId)).isPresent();
```

This snippet assumes one second is always enough for the producer to send the record, the broker to store it, the consumer to receive the event, and the database to be updated. Kafka makes no such guarantee. Actual duration depends on the JVM scheduler, networking, broker load, consumer group rebalances, retries, database speed, and the CI environment.

Sleeping causes two bad outcomes:

- **Wait time too short:** the test asserts before work finishes and fails intermittently.
- **Wait time too long:** work finishes early, yet the test sits idle for the remainder of the sleep duration.

Increasing the sleep from one second to five seconds may reduce failure frequency in one environment without fixing the root cause. In another environment, five seconds may still be too short, while healthy tests always pay the full penalty.

Instead, wait directly for the condition:

```java
await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertThat(repository.findById(orderId)).isPresent()
    );
```

The test checks the state repeatedly until assertions succeed or five seconds elapse. If the data appears after 200 ms, the test continues right around then rather than waiting the full five seconds.

## 2. Condition-Based Waiting and Timeout Model

An asynchronous wait should have three components:

1. **Observable condition:** the state the test needs to verify, such as a record being received or a database status becoming `PAID`.
2. **Maximum timeout:** a cap on total time the test is allowed to wait. Timeouts ensure tests finish and report failure rather than hanging indefinitely.
3. **Wait or polling mechanism:** a way to receive completion signals or check the condition periodically.

```mermaid
flowchart TD
    A[Start asynchronous operation] --> B[Check condition]
    B --> C{Condition met?}
    C -- Yes --> D[Continue assertions and finish test]
    C -- No --> E{Timeout reached?}
    E -- No --> F[Wait for signal or polling interval]
    F --> B
    E -- Yes --> G[Fail with state and diagnostic info]
```

The timeout is an upper bound, not a duration that must be waited out. The polling interval is the pause between checks in a polling utility; it should never be used as a fixed pre-assertion sleep.

### 2.1. Choosing Timeouts Based on Environment and Test Goal

Timeouts must be generous enough to absorb reasonable test-environment latency, yet not so large that they hide bugs or slow down feedback. Factors to consider:

- Whether tests run locally or in shared-resource CI.
- Whether Kafka runs embedded, via Testcontainers, or on an integration environment.
- Whether the test waits for consumer group startup/rebalance.
- Whether retries or database writes lie in the path under test.
- What the SLA of the behavior under test is.

Do not apply the same arbitrary timeout to every test. Waiting on a producer future can usually be shorter than waiting for a new consumer group to start up and finish processing. Naming or scoping timeouts by purpose makes tests clearer and easier to tune.

### 2.2. Choosing Polling Intervals

The polling interval is the delay between consecutive condition checks. Too short an interval generates unnecessary queries, especially when checking a database or calling an external service. Too long an interval delays test reaction after the condition is already satisfied.

Pick an interval based on check cost and acceptable latency. For in-memory checks, tens of milliseconds are usually enough. For heavier integration queries, use a longer interval or exponential backoff if supported. What matters is that total blocking time remains bounded by a finite timeout.

## 3. Waiting for a Producer Send to Succeed

The Kafka producer sends records asynchronously. `KafkaProducer.send()` returns a `Future<RecordMetadata>`. Tests can wait on that future with a timeout instead of sleeping and guessing the broker received the record.

```java
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;

ProducerRecord<String, String> record = new ProducerRecord<>(
    "orders",
    "ORD-900",
    "{\"eventType\":\"OrderCreated\",\"orderId\":\"ORD-900\"}"
);

RecordMetadata metadata = producer.send(record).get(5, TimeUnit.SECONDS);

assertThat(metadata.topic()).isEqualTo("orders");
assertThat(metadata.partition()).isGreaterThanOrEqualTo(0);
assertThat(metadata.offset()).isGreaterThanOrEqualTo(0);
```

`get(5, TimeUnit.SECONDS)` is a bounded wait: if the producer does not receive a result within five seconds, the test fails with a `TimeoutException`. If the future completes exceptionally, the send error is propagated to the test. This verifies the send outcome under the producer's configuration; it does not prove a consumer processed the record.

### 3.1. With Spring Kafka and `CompletableFuture`

In Spring Kafka 3.x, `KafkaTemplate.send()` returns `CompletableFuture<SendResult<K, V>>`. Tests can await the future and inspect metadata:

```java
import java.util.concurrent.TimeUnit;
import org.springframework.kafka.support.SendResult;

SendResult<String, String> result = kafkaTemplate
    .send("orders", "ORD-900", payload)
    .get(5, TimeUnit.SECONDS);

assertThat(result.getRecordMetadata().topic()).isEqualTo("orders");
assertThat(result.getRecordMetadata().offset()).isGreaterThanOrEqualTo(0);
```

If you want to verify callbacks, use `CompletableFuture` to chain assertions. Avoid spawning extra threads just to wait on an outcome already represented as a future.

```java
CompletableFuture<SendResult<String, String>> sendFuture =
    kafkaTemplate.send("orders", "ORD-900", payload);

SendResult<String, String> result = sendFuture.get(5, TimeUnit.SECONDS);
assertThat(result.getProducerRecord().key()).isEqualTo("ORD-900");
```

Return types and some Spring Kafka APIs depend on the version. Prior to Spring Kafka 3.x, `send()` may return a `ListenableFuture`; use the API matching your runtime dependency.

## 4. Waiting for Consumer Records with `poll()`

Kafka consumers support waiting for available data directly inside `poll(Duration)`. Instead of calling `poll()` once and sleeping, tests can keep polling until enough records arrive or the deadline expires.

The following example illustrates reading one record from a topic:

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;

List<ConsumerRecord<String, String>> received = new ArrayList<>();
long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);

while (received.isEmpty() && System.nanoTime() < deadline) {
    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(100));

    for (ConsumerRecord<String, String> item : records) {
        received.add(item);
    }
}

assertThat(received)
    .as("consumer should receive an order event before the deadline")
    .hasSize(1);
assertThat(received.get(0).key()).isEqualTo("ORD-900");
```

`poll()` both participates in the consumer group lifecycle and fetches records if available. In integration tests, subscribe to the topic first and let the consumer join the group. If the test needs to confirm assignment, call `poll()` until `consumer.assignment()` is non-empty, using a similar deadline, before publishing records. Waiting for assignment is an observable condition; sleeping a fixed duration after `subscribe()` does not guarantee partitions were assigned.

Example waiting for assignment:

```java
long assignmentDeadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
while (consumer.assignment().isEmpty()
        && System.nanoTime() < assignmentDeadline) {
    consumer.poll(Duration.ofMillis(100));
}

assertThat(consumer.assignment())
    .as("consumer should receive a partition assignment")
    .isNotEmpty();
```

In a real consumer, continue calling `poll()` in its normal loop to maintain group membership. The test example above only illustrates setup synchronization; close the consumer in `finally` or `try-with-resources` after verification.

## 5. Waiting for Listener Processing in Spring Kafka

With `@KafkaListener`, the listener method runs on a thread managed by the listener container. The test thread must not assume the listener finished immediately after `kafkaTemplate.send()`. Create an observable signal such as a `BlockingQueue`, `CountDownLatch`, or repository state.

### 5.1. Using `BlockingQueue`

A thread-safe queue is appropriate when the test wants to inspect payloads received by the listener:

```java
@Component
public class OrderListenerProbe {
    private final BlockingQueue<ConsumerRecord<String, String>> received =
        new LinkedBlockingQueue<>();

    @KafkaListener(topics = "orders", groupId = "orders-test")
    public void onMessage(ConsumerRecord<String, String> record) {
        received.offer(record);
    }

    public ConsumerRecord<String, String> awaitRecord(Duration timeout)
            throws InterruptedException {
        return received.poll(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
```

In the test:

```java
kafkaTemplate.send("orders", "ORD-900", payload)
    .get(5, TimeUnit.SECONDS);

ConsumerRecord<String, String> record =
    orderListenerProbe.awaitRecord(Duration.ofSeconds(5));

assertThat(record).isNotNull();
assertThat(record.key()).isEqualTo("ORD-900");
```

`BlockingQueue.poll(timeout)` returns immediately once an element arrives or when the timeout expires. The test does not wait the full duration if the listener processes quickly. Clear or recreate the queue per test so records from an earlier test do not cause a subsequent test to pass falsely.

### 5.2. Using `CountDownLatch`

If the test only needs to know an action occurred, a `CountDownLatch` expresses a clear completion signal:

```java
class OrderListenerProbe {
    private final CountDownLatch received = new CountDownLatch(1);
    private volatile ConsumerRecord<String, String> lastRecord;

    @KafkaListener(topics = "orders", groupId = "orders-test")
    public void onMessage(ConsumerRecord<String, String> record) {
        lastRecord = record;
        received.countDown();
    }

    boolean await(Duration timeout) throws InterruptedException {
        return received.await(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }

    ConsumerRecord<String, String> lastRecord() {
        return lastRecord;
    }
}
```

The test calls `await(Duration.ofSeconds(5))` and checks the return value. A latch works well for one-off signals; when expecting multiple records or ordered events, a queue is usually more convenient. Create a fresh latch for each test or scenario because once counted down to zero, a latch cannot be reset.

## 6. Using Awaitility to Wait for Eventual Conditions

Awaitility is a Java library for testing asynchronous conditions with readable syntax. It is well suited when tests wait for state to appear in a database, cache, read model, or shared data structure.

Maven dependency:

```xml
<dependency>
    <groupId>org.awaitility</groupId>
    <artifactId>awaitility</artifactId>
    <version>4.2.2</version>
    <scope>test</scope>
</dependency>
```

Example waiting for order status:

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

await()
    .atMost(Duration.ofSeconds(5))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Order order = orderRepository.findById("ORD-900").orElse(null);
        assertThat(order).isNotNull();
        assertThat(order.getStatus()).isEqualTo(OrderStatus.PAID);
    });
```

`untilAsserted` runs the assertion block repeatedly until all assertions succeed or the timeout expires. If the repository still returns the old state, the test keeps waiting. On timeout, Awaitility fails with the assertion details to assist diagnosis.

### 6.1. Waiting on a Condition Instead of an Arbitrary Count

If the listener updates a counter or queue, you can wait until the expected count is reached:

```java
await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertThat(receivedEvents).hasSize(3)
    );
```

If the condition returns a boolean:

```java
await()
    .atMost(Duration.ofSeconds(5))
    .until(() -> orderRepository.existsById("ORD-900"));
```

Polled conditions must be read-only, repeatable operations without side effects. Never put Kafka sends, payment charges, or state mutations inside a lambda executed repeatedly by Awaitility; those operations could execute multiple times unintentionally.

## 7. Distinguishing Completion Milestones in a Kafka Flow

A test must wait for the exact milestone it intends to verify. The following milestones are not equivalent:

| Milestone | Appropriate Evidence | What It Does Not Prove |
|---|---|---|
| Producer received send acknowledgement | `Future`/`CompletableFuture` completes with `RecordMetadata` | Consumer has not necessarily received or processed it |
| Consumer fetched record | `poll()` returns `ConsumerRecord` | Business logic may not have finished |
| Listener was invoked | Queue/latch receives signal | Database or external service may not be updated yet |
| Business side effect completed | Database state or target system outcome meets condition | Consumer group may not have committed the offset |
| Consumer committed progress | Offset commit verified or checked via proper API | Does not prove external side effects were written atomically with the offset |

For example, if a test wants to verify that `OrderPaid` updated the `orders` table, merely waiting for `kafkaTemplate.send()` to succeed is not enough. Wait for the database status to become `PAID`. If a test only checks that the producer writes the right topic/partition/offset, waiting on the future is the right milestone and waiting for a listener is unnecessary.

## 8. Designing Kafka Tests Without Race Conditions

Condition-based waiting still needs proper setup. Common failures stem from unready consumers or stale records left in topics.

### 8.1. Initialize Consumers Before Publishing Records

In integration tests, create the consumer, subscribe to topics, and confirm assignment when needed before the producer sends records. If the producer sends before the consumer is ready, the result also depends on `auto.offset.reset`, the group's committed offsets, and retention.

With a unique group ID per test, controlling offsets and data is much easier. Still, a random group ID does not replace checking assignment if the test must ensure the consumer has joined the group.

### 8.2. Use Isolated Topics and Groups

Parallel tests can read each other's records if they share fixed topics and groups. Create dedicated topics per test or append unique suffixes to topic names, and pick a distinct group ID per test. Clean up resources during teardown appropriately for your test environment.

### 8.3. Clear Shared State Between Tests

Queues, latches, counters, mock invocations, and database rows can persist across tests when using a singleton Spring context. Reset state before each test or design separate fixtures. Otherwise, a condition may evaluate to true immediately from an earlier test's data, creating a false positive.

### 8.4. Never Poll an Operation with Side Effects

A condition checked repeatedly must be safe to run multiple times. State-reading checks like querying a repository or inspecting a queue are appropriate. Sending new records, creating orders, or calling payment APIs must run once outside the polling loop.

## 9. Handling Timeouts and Diagnosing Failures

A timeout is a useful test signal when the test captures enough context. When a wait fails, record:

- Topic, partition, and key of the record under test if known.
- Consumer group and current assignment.
- Count of received records, latest offset, and committed offset state if relevant.
- Database or queue state at the moment of timeout.
- Producer send result, exceptions, and retries if sending failed.
- Elapsed wait time and configured timeout.

For example, with Awaitility, you can add a descriptive alias to make failures clearer:

```java
await()
    .alias("Order ORD-900 should become PAID after OrderPaid event")
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertThat(orderRepository.findStatus("ORD-900"))
            .contains(OrderStatus.PAID)
    );
```

Do not immediately bump timeouts when a test fails. First determine which milestone the test is waiting on and why it did not happen: consumer unassigned, record routed to the wrong topic, deserializer error, listener throwing an exception, retries still running, or database update rejected. A larger timeout is only justified once longer processing time is confirmed as a valid environment characteristic.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `Thread.sleep()` before assertions | Slow tests that may still run before work finishes | Wait on futures, queues, latches, or final state |
| No timeout | Tests may hang forever when consumer or broker fails | Every async wait needs a finite timeout |
| Timeout too short | Flaky tests in CI or during group rebalances | Size timeouts to the environment and milestone |
| Timeout too long | Real bugs are surfaced late, slowing feedback | Choose a reasonable, justified upper bound |
| Awaiting producer ack and assuming listener finished | Test checks the wrong completion milestone | Wait on consumer or target-system state |
| Polling a condition with side effects | Operations or sends execute repeatedly | Execute the action once; poll only state reads |
| Using non-thread-safe queues/counters | Visibility or race conditions in tests | Use `BlockingQueue`, `CountDownLatch`, `Atomic*`, or thread-safe structures |
| Reusing topics/groups and stale data | Tests may consume records from another scenario | Isolate topics, groups, and fixtures |
| Only increasing timeout on failure | Masks configuration or processing bugs | Collect assignment, offset, exception, and final state |

## 11. Self-Check Exercise

A test sends `OrderPaid` using `KafkaTemplate`, then waits for the `orders` table to transition to `PAID`. In CI, the test occasionally fails when waiting one second, yet passes on retry.

Answer the following:

1. Why does `Thread.sleep(1000)` fail to prove the listener finished processing?
2. At which step should you await the producer's `CompletableFuture`, and what does that prove?
3. Which condition should Awaitility check if the goal is confirming the database updated?
4. Why should the polling lambda only read state instead of re-sending `OrderPaid`?
5. If a timeout occurs, what information should be recorded to tell whether the consumer never received the record or the listener failed?
6. If tests run in parallel, what bugs can shared topics and consumer groups cause?

Hint: separate producer ack, consumer receive, and business completion milestones; use finite timeouts; check final state with safe repeated reads; isolate topics/groups and capture diagnostics.

## Conclusion

Asynchronous testing requires synchronizing on observable events or state. Use `Future.get(timeout)`, `poll()`, `BlockingQueue`, `CountDownLatch`, or Awaitility to proceed immediately once the condition holds and fail clearly when the deadline expires. Wait on the exact milestone you need to verify: producer ack, consumer receipt, listener completion, or persisted business side effects. Combining finite timeouts, safe polling conditions, and isolated test fixtures makes Kafka tests faster and far less sensitive to execution environment speed.