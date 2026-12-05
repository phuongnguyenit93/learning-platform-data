# Isolating Executors and Message Brokers in Spring Modulith Testing

## 1. Problem: The Test Finished, Yet Asynchronous Work Is Still Running

In a Spring Modulith application, the `orders` module emits an `OrderPlaced` event. The `inventory` module handles it to reserve stock; the `notifications` module may continue by sending a message to a message broker for an external service. When a test runs, not every step finishes at the same moment as the event-publishing call:

- An `@Async` listener may still be sitting in the `TaskExecutor` queue.
- A `@TransactionalEventListener(phase = AFTER_COMMIT)` listener is only triggered after the event-publishing transaction commits.
- An externalizer or integration adapter may push a message into Kafka/RabbitMQ inside a separate transaction or processing thread.
- A broker consumer may receive the message after the test method returns, retry on failure, or continue processing a leftover message from a previous test.

Therefore, **merely creating separate database records is not enough for test isolation**. Suppose test A uses the same topic and consumer group as test B; leftover messages from A can be processed by the consumer during B. If test B only checks "there is a reservation in `RESERVED` state," it might pass due to unrelated data/events. Conversely, test B might time out because a task from A saturates the executor or because the consumer offset was already committed in an earlier run.

**Isolating executors and message brokers** means clarifying the boundaries of asynchronous work, message identity, shared resources, synchronization points, and cleanup policies; thereby ensuring each scenario relies solely on the events and state it established itself.

This lesson belongs to the *Test isolation* chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` unit. The unit builds skills in verifying architectural boundaries with `ApplicationModules`, practicing `@ApplicationModuleTest`, event testing, database testing, integration testing, and organizing CI quality gates to block invalid dependencies and regressions.

**Learning outcomes:**

1. Distinguish in-process executors, application events, and external message brokers.
2. Design tests independent of worker thread timing or another test's messages.
3. Isolate executors, task queues, topics/queues, consumer groups, offsets, and dead-letter/retry state appropriately.
4. Use `Scenario` to await state through public APIs, with timeouts and correlation IDs.
5. Test real broker paths with Testcontainers when needed, without overusing brokers in unit/module tests.
6. Handle cleanup, duplicate delivery, rollbacks, and background work after timeouts.
7. Protect module boundaries and maintain stability in CI.

## 2. Three Communication Layers to Distinguish

| Layer | Example Mechanism | Default Scope | What Needs Isolation |
| --- | --- | --- | --- |
| **Application event** | Spring `ApplicationEventPublisher`, `@EventListener` | Within one Spring application context | Event types, bootstrapped listeners, transactions, event correlation |
| **Asynchronous executor** | `@Async`, `TaskExecutor`, `ThreadPoolTaskExecutor` | Worker threads/queues inside the JVM | Running/queued tasks, executor beans, shutdown lifecycle, thread-local state |
| **Message broker** | Kafka, RabbitMQ via adapter or Spring Modulith event externalization | Outside the JVM, often persisting messages/offsets/queues | Topics/queues, consumer groups, offsets, acks, retries, DLQs, broker lifecycle |

A call to `applicationEventPublisher.publishEvent(event)` **does not automatically send a message to Kafka/RabbitMQ**. Externalizing application events must be configured through the application/Spring Modulith mechanism or a dedicated adapter. Similarly, an `@Async` listener merely offloads handling to an executor; it does not create a durable out-of-process queue by itself.

This directly shapes testing:

- Testing **in-JVM event-handling modules** can use `@ApplicationModuleTest` + `Scenario`, with no real broker needed.
- Testing **outbound message producers** requires verifying the adapter's payload, routing, and serialization rules.
- Testing **message broker consumers** requires verifying acknowledge/offset/retry behavior, deserialization, business effects, and errors.
- Testing **end-to-end** requires the real producer → broker → consumer → state path, with scoped database and infrastructure isolation.

### 2.1. An Illustrative Execution Path

```mermaid
sequenceDiagram
    participant Test as Test scenario
    participant Orders as orders module
    participant Exec as Async executor
    participant Inventory as inventory listener
    participant Broker as Kafka / RabbitMQ
    participant External as Broker consumer
    participant DB as Business DB

    Test->>Orders: placeOrder(orderId)
    Orders->>Orders: COMMIT OrderPlaced
    Orders-->>Exec: Dispatch async listener
    Exec-->>Inventory: Handle OrderPlaced
    Inventory->>DB: Reserve stock, COMMIT
    Inventory->>Broker: Publish StockReserved message
    Broker-->>External: Deliver per group/queue
    External->>DB: Update downstream projection
    Test->>DB: Read state via public API
```

The diagram shows steps that **may** occur; exact ordering and transaction boundaries depend on design. For example, publishing to the broker might happen via another listener, a publication registry/outbox, or a direct adapter. Do not infer from this diagram that DB commit and message delivery form one atomic transaction.

## 3. Sources of Cross-Contamination from Executors

Spring can cache `ApplicationContext` across multiple test classes with matching configuration. Singleton beans in the context, including executors, can be **reused**. A task does not magically vanish just because a test method returns.

Three common failure modes:

1. **A task from an earlier test is still running:** it commits data or publishes an event after the next test has started.
2. **Tasks pile up in the queue:** the executor has few workers, and old work occupies capacity so the new test times out even when its logic is right.
3. **Thread-local state leaks:** `SecurityContext`, MDC, tenant, or transaction-related context is set/read improperly on reused threads; messages can be processed with the wrong metadata.

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| Test passes alone, fails in suite | Leftover tasks or mutable singletons | Correlation IDs, queue depth, active tasks |
| Assertion runs before listener | `@Async` executes after the test thread | State-waiting predicates, not immediate assertions |
| Handler sees wrong tenant/user | Faulty context propagation | `TaskDecorator` config, MDC/`SecurityContext` lifecycle |
| Test B times out while CPU is busy | Saturated executor | Pool size, active count, queue size, blocking tasks |
| Side effects persist after `@DirtiesContext` | Work/DB/broker lives outside the context | Shutdown behavior and external resources |

**A fresh context does not undo side effects already written to a database or broker.** Closing an executor also does not revert already-sent messages or committed transactions.

## 4. Choosing Explicit Executors Instead of Implicit Defaults

For a listener targeting a specific executor name, application code can express intent with:

```java
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final ReservationService reservations;

    OrderPlacedListener(ReservationService reservations) {
        this.reservations = reservations;
    }

    @Async("orderEventsExecutor")
    @EventListener
    public void on(OrderPlaced event) {
        reservations.reserveFor(event.orderId(), event.sku(),
                event.quantity());
    }
}
```

`OrderPlaced` and `ReservationService` are application-defined types. `@Async` must have Spring async support enabled (typically via `@EnableAsync`), and the handler must be invoked through the appropriate Spring mechanism. Calling an annotated method via **self-invocation** within the same object may bypass proxy-based async execution.

Illustrative executor configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class OrderAsyncConfiguration {

    @Bean(name = "orderEventsExecutor")
    ThreadPoolTaskExecutor orderEventsExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(40);
        executor.setThreadNamePrefix("orders-events-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(10);
        return executor;
    }
}
```

These parameters are illustrative only, not production defaults. Pool/queue sizes must be tuned for actual load and backpressure policies. When an executor is managed by Spring, the framework coordinates bean initialization/shutdown according to its normal lifecycle.

**Key takeaway for tests:** a dedicated business-named executor makes it easier to observe and configure the exact thread pool under test, rather than sharing an opaque default executor across all modules. Still, naming a bean does not automatically create isolation between test methods; the same context can still reuse the same executor.

### 4.1. Does Using a Synchronous Executor Make Tests Stable?

Some unit tests replace the executor with `SyncTaskExecutor` to run callbacks on the caller thread. This can help verify deterministic logic **when concurrency is not part of the test goal**.

However, it changes system semantics:

- Race conditions and queueing are masked.
- Exceptions surface on a different thread than in production.
- `@Async` no longer truly decouples work from the caller if replaced synchronously.
- Transaction or thread-local propagation may behave differently from production.

Therefore, **do not use a synchronous executor as proof of correctness for an asynchronous workflow**. Separate unit tests of logic from real integration tests with real executors, timeouts, transactions, and isolated data.

### 4.2. Do Not Spawn Ad-Hoc Executors per Assertion

If a test needs to wait for a handler, do not call `new Thread(...)`, spin up arbitrary executors, or let a polling loop spawn new threads. Doing so increases nondeterminism, complicates shutdown, and can prevent the test process from exiting.

Use Spring-managed executors scoped to the test while designing explicit **completion signals** or state predicates; bound worker counts and define when work is genuinely finished.

## 5. Testing Async Handlers: Wait for Behavior, Not for a Fixed Duration

A common anti-pattern:

```java
publisher.publishEvent(new OrderPlaced(orderId, "SKU-7", 2));
Thread.sleep(1000);
assertThat(reservationQueries.statusOf(orderId))
        .contains(ReservationStatus.RESERVED);
```

One second is no proof that the listener ran or committed. On fast machines, sleep merely slows tests down; on busy CI runners, one second may be too short. If the worker was not bootstrapped, the listener errored, or the transaction never committed, sleeping longer will not fix it.

In Spring Modulith, use `Scenario` to trigger and wait for state:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class InventoryAsyncHandlerTests {

    @Autowired ReservationQueries reservations;
    @Autowired ReservationFixture fixture;

    @Test
    void orderEventuallyReservesStock(Scenario scenario) {
        UUID orderId = fixture.pendingReservationAndCommit(
                "SKU-7", 2);

        assertThat(reservations.statusOf(orderId))
                .contains(ReservationStatus.PENDING);

        scenario.publish(new OrderPlaced(orderId, "SKU-7", 2))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> reservations.statusOf(orderId),
                        state -> state.filter(s ->
                                s == ReservationStatus.RESERVED)
                                .isPresent())
                .andVerify(state ->
                        assertThat(state).contains(
                                ReservationStatus.RESERVED));
    }
}
```

This is a **composite example**: `ReservationQueries`, `ReservationFixture`, `OrderPlaced`, `ReservationStatus`, and the listener belong to the illustrative application and must be declared/imported per your project. `ReservationFixture.pendingReservationAndCommit(...)` must create committed data before listeners on another thread/transaction need to read it.

This test proves **state observed through the `inventory` module's read API**; it does not prove an external broker received a message—that is a different contract.

### 5.1. Wait on the Right Correlation ID

If another test left a `RESERVED` reservation behind, an assertion checking "at least one reservation is reserved" can pass falsely. Read state using **the scenario's own `orderId`** and verify SKU/quantity if those are invariants.

Example public DTO:

```java
// File: com/example/shop/inventory/ReservationView.java
package com.example.shop.inventory;

import java.util.UUID;

public record ReservationView(
        UUID orderId,
        String sku,
        int requestedQuantity,
        int reservedQuantity,
        ReservationStatus status) {

    public boolean completed() {
        return status == ReservationStatus.RESERVED
                && requestedQuantity == reservedQuantity;
    }
}
```

```java
// File: com/example/shop/inventory/ReservationQueries.java
package com.example.shop.inventory;

import java.util.Optional;
import java.util.UUID;

public interface ReservationQueries {
    Optional<ReservationView> findByOrderId(UUID orderId);
}
```

A solid predicate waits for:

```java
state -> state.filter(ReservationView::completed).isPresent()
```

and then `andVerify(...)` checks `orderId`, `sku`, and quantity. Checking `Optional.isPresent()` alone is insufficient if the `PENDING` record already existed before the event.

## 6. Has the Task Finished, or Has Only the State Been Reached?

For many handlers, the checked state is updated **before** other side effects:

```text
Async listener:
    1. Update reservation = RESERVED, commit
    2. Publish StockReserved to broker
    3. Record audit or completion marker
```

If a test waits only for `RESERVED` and immediately deletes the order or closes the broker, steps 2 and 3 may still be running. Therefore:

- **State predicate:** proves a specific business outcome.
- **Task completion signal:** proves a worker passed a required checkpoint before cleanup or negative side-effect checks.
- **Broker delivery/ack signal:** proves a message was sent by a producer, received by a consumer, or settled at the corresponding contract level.

Use completion signals matched to your goal; do not force a single `RESERVED` enum to carry all responsibilities.

### 6.1. Deliberate Synchronization with Test Probes

When you need to control a race condition, you can provide a **test hook** at a valid boundary, such as pausing right before the publish step. Example pure-Java test helper:

```java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class TaskGate {

    private final CountDownLatch entered = new CountDownLatch(1);
    private final CountDownLatch release = new CountDownLatch(1);

    void enterAndWait() throws InterruptedException {
        entered.countDown();
        release.await();
    }

    boolean awaitEntered(Duration timeout) throws InterruptedException {
        return entered.await(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }

    void release() {
        release.countDown();
    }
}
```

This is purely a **test-support utility**, not a Spring Modulith API. Inject the gate into an adapter/listener via dependency injection or an intentional test-only hook; never put static latches into production code. In the test:

1. Wait for the worker to signal it reached the exact point (with timeout).
2. Verify conditions before that processing checkpoint.
3. Release the gate in a `finally` block so the executor does not hang if an assertion fails.
4. Wait for subsequent completion and assert the corresponding state/side effects.

Do not share a single `CountDownLatch` across test methods when the context is cached: a latch counted down to 0 in an earlier run will not reset. Create probes/gates per scenario or reset them under safe synchronization. For failures/schedulers, always enforce timeouts so CI never hangs indefinitely.

### 6.2. Why Checking Active Thread Count Is Insufficient

`executor.getActiveCount() == 0` does not guarantee all work is done: tasks may still sit in the queue, have been handed off to another executor, sent a broker message not yet consumed, or spawned follow-up callbacks. Pool metrics are for **diagnosis**, not a substitute for business completion signals.

## 7. Transactions and Executors: Test Rollback Does Not Roll Back Other Workers

A transaction is normally bound to the executing thread. When `@Async` runs on a worker thread, the test/publisher's transaction does not automatically transfer to that worker. If a test creates data inside `@Transactional` without committing:

- The worker may not see the initial row.
- The listener may read stale state or fail to find the aggregate.
- `@TransactionalEventListener(AFTER_COMMIT)` may not run if the original transaction rolls back.
- A listener service running in an independent transaction may commit data **not rolled back** by the test.

A clean fixture design uses `TransactionTemplate`:

```java
import java.util.UUID;

import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

final class CommittedOrderFixture {

    private final OrderRepository orders;
    private final TransactionTemplate transactions;

    CommittedOrderFixture(
            OrderRepository orders,
            PlatformTransactionManager transactionManager) {
        this.orders = orders;
        this.transactions = new TransactionTemplate(transactionManager);
        this.transactions.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    }

    UUID pendingAndCommit(String sku, int quantity) {
        return transactions.execute(status -> {
            UUID id = UUID.randomUUID();
            orders.save(Order.pending(id, sku, quantity));
            return id;
        });
    }
}
```

`OrderRepository` and `Order.pending(...)` are application-built components. A test-support fixture should only depend on the repository **of its owning module**, never making another module's repository part of a public API. `REQUIRES_NEW` fits when you must commit independently of an outer test transaction; if the test is not inside a transaction and an `@Transactional` fixture bean using `REQUIRED` suffices, do not force `REQUIRES_NEW` everywhere.

**Note:** data committed via an independent fixture must be cleaned up by scope. Test rollback afterward will not undo it automatically.

### 7.1. `@TransactionalEventListener` Needs an Event-Publishing Transaction

A listener:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Async("orderEventsExecutor")
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderPlaced event) {
    reservationService.reserveFor(
            event.orderId(), event.sku(), event.quantity());
}
```

is an **illustrative method in a Spring bean**, requiring `reservationService` and proper transaction/async configuration. An after-commit listener generally runs only when the event is published within a transaction that commits; without a transaction, it does not run by default unless `fallbackExecution` is intentionally enabled.

When handled asynchronously, the state-writing service must have its own proper transaction. Calling `publishEvent(...)` in a test does not by itself verify the business write committed, much less prove a message broker received data.

## 8. Message Brokers Are State Sources Independent of the Spring Context

When integrating Kafka/RabbitMQ, broker state can outlive a test class or context:

- Topics/queues and bindings still exist.
- Unconsumed/unacked or requeued messages remain.
- Kafka consumer group committed offsets are preserved.
- Retry topics and dead-letter topics/queues (DLT/DLQ) may hold old messages.
- Consumers may still be running and accessing shared resources.
- Producers may still be sending just as test cleanup begins.

`@DirtiesContext` only tells Spring TestContext to refresh the application context; it **does not wipe external broker state**. When strong isolation is needed, use dedicated topics/queues/groups/namespaces or brokers/containers with matching lifecycles.

### 8.1. Four Tiers of Evidence with a Broker

| Milestone | Example Evidence | What Remains Unproven |
| --- | --- | --- |
| Adapter calls publish/send | Mock port or producer callback | Whether the broker persisted/acked the message |
| Broker confirms send | Send result/ack matching client/config | Whether the consumer processed it |
| Consumer receives or acks/commits offset | Consumer log/ack/offset outcome | Whether the business DB definitely committed invariants |
| Public read API returns right state | Query state after commit/convergence | Whether duplicate or other outstanding messages exist |

Do not treat a single call to `KafkaTemplate.send(...)` as proof that the downstream listener updated the DB. Conversely, a correct final DB state does not by itself prove the broker payload was accurate or free of duplicate messages.

## 9. Kafka: Isolating Topics, Groups, Offsets, and DLTs

Kafka differs from standard queues: messages are stored in **topic partitions**, while consumer groups track **read positions / committed offsets**. Topics can be read independently by multiple groups.

Testing risks:

| Unsafe Usage | Why It Breaks | How to Isolate |
| --- | --- | --- |
| Static consumer group on a shared broker | Offsets from an earlier run affect later tests. | Dedicated group IDs per test suite/appropriate group. |
| Two tests sharing a group in parallel | Consumers rebalance and split partitions; one test "steals" the other's messages. | Never share a group across independent tests; separate groups/topics. |
| Using `auto.offset.reset=earliest` assuming it always reads from the start | The policy applies only when the group has no valid offset. | Fresh group IDs or deliberate seek/offset setup. |
| Consumer subscribes after publish with `latest` | Can miss records emitted before the group started reading. | Ensure partition assignment/offset setup before publishing, or choose the right strategy. |
| Inspecting only the main topic | Retry/DLT topics still contain messages from previous scenarios. | Isolate and inspect related retry topics/DLTs. |
| Keying only by `orderId` without payload filtering | Old messages with the same key can still be miscounted. | Dedicated event IDs and transaction IDs, full assertions. |

**Dedicated topics** give stronger isolation than **dedicated groups** when a test covers both producer and consumer and must guarantee no foreign messages. However, creating a new topic per test method carries provisioning cost; commonly, using dedicated topics per test class/suite and distinct event IDs per method—with matching consumer groups/test probes—works well.

### 9.1. Message Key Is Not the Same as Event ID

With Kafka, a key routes messages for the same aggregate to an appropriate partition, e.g., `orderId`; an event ID identifies **the uniqueness of an emission** or serves as the idempotency key of the logical event.

```java
// Application message envelope design idea:
public record StockReservedMessage(
        UUID eventId,
        UUID orderId,
        String sku,
        int quantity) {}
```

A consumer test should assert `eventId` and `orderId`/SKU/quantity; not merely that a record of the right type appeared.

With Spring Kafka, producer/consumer serializers, topic properties, group IDs, and ack modes must all be configured compatibly. Do not assume a Java record gets sent over a broker without proper serialization setup.

### 9.2. Test Consumer Observers Must Not Steal Messages from Application Consumers

To observe an outbound Kafka message, a test can use a **separate consumer group**. This allows the observer to receive an independent copy of the logical stream rather than competing for partitions with the business consumer in the same group.

However, the observer needs to:

1. Configure valid offsets before the stimulus is published.
2. Wait for partition assignment before relying on the subscription when using `latest`.
3. Filter by the scenario's event ID.
4. Enforce a finite timeout.
5. Close the consumer and release resources within the test scope.

Pair this with a separate business-consumer test to prove DB state; an observer consumer receiving a message does not prove the main handler committed.

## 10. RabbitMQ: Isolating Queues, Routing Keys, Acks, and DLQs

With RabbitMQ, messages are routed from an **exchange** to a **queue** via bindings and routing keys. Unlike Kafka group offsets, multiple consumers on the same queue compete for messages; ack/nack/requeue governs delivery status.

Typical risks:

- Two tests share the same queue name; test A's consumer receives a message sent by B.
- Durable queues retain messages from an earlier run.
- Unacked messages are requeued when a consumer disconnects.
- DLQs hold failed messages from an old scenario.
- The publisher sends to an exchange, but test bindings are misconfigured so the message never reaches the expected queue.

Isolation strategies:

| Component | Typically Sensible Strategy |
| --- | --- |
| Exchange | Use exchanges dedicated to the integration-test suite, never production exchanges. |
| Queue | Unique queue names per class/scenario, or server-named/exclusive auto-delete queues when appropriate. |
| Routing key | Add a test namespace or explicit correlation key if the contract permits. |
| Consumer | Use dedicated test queues; never let a test observer compete for messages with a business consumer on the same queue. |
| Ack/Nack | Wait for the consumer to actually ack/settle as intended; do not infer completion from a message-received callback. |
| Retry/DLQ | Track and clean up by scope before/after scenarios so old error messages do not affect other tests. |

**Exclusive/auto-delete queues** are very useful for temporary observers/test consumers, but do not replace verifying real topology in an integration test specifically covering durable queues. If the production contract requires a durable queue, test at least one path matching those semantics.

### 10.1. Avoid Negative Assertions Immediately After Publishing

An assertion claiming "after publish there are no messages in the DLQ" can pass simply because the consumer has not run yet. To prove no spurious DLQ/retry occurred, the test must synchronize on processing completion first before checking post-conditions.

Conversely, when intentionally testing the failure path, verify that **the message with the matching event ID** arrived in the DLQ with expected error metadata, rather than only counting total messages in a shared queue.

## 11. Testcontainers: Real Brokers in Intentional Environments

Testcontainers helps spin up near-production brokers to verify serialization, routing, consumer groups, offsets, or acknowledgments. Illustrative example of a test class with `RabbitMQContainer`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class RabbitBrokerIntegrationTests {

    @Container
    @ServiceConnection
    static RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:3.13-management");

    @Test
    void publishesAndConsumesThroughBroker() {
        // Initialize dedicated test queue/binding.
        // Publish message, wait for right consumer completion, and verify state.
    }
}
```

This code is a **skeleton**, not a complete test: your application needs Spring AMQP, Testcontainers, Spring Boot Testcontainers, and a version supporting `@ServiceConnection`, plus concrete broker topology and assertions. The chosen container version must be compatible with the CI environment. Kafka tests follow a similar pattern using the Kafka container/client and corresponding broker configuration.

### 11.1. Container Scope Must Match `ApplicationContext` Scope

A subtle failure: a static Testcontainer stops when test class A finishes, yet Spring TestContext cache reuses an application context/DataSource/broker connection factory wired to A's stopped container during test class B.

Solutions:

1. Isolate the context whenever container lifecycles actually change.
2. Scope containers compatibly with the context cache and test suite.
3. Use properly managed dynamic connection properties.
4. Never assume every new test class automatically gets a fresh context.
5. Never assume a fresh container starts with a clean broker if configured with persistent volumes/external storage.

**Testcontainers does not delete messages/topics/queues per method** if the same broker container is reused. Per-scenario namespaces or cleanup are still required.

### 11.2. When Should You Not Run a Real Broker?

A unit test checking aggregate state transitions or an adapter test using a mock port does not need Kafka/RabbitMQ. If every module test starts a broker, the suite becomes slow, Docker-dependent, and hard to localize failures.

An effective layering:

- **Unit tests:** test domain/mapper/serializer logic independently with pure objects/test doubles.
- **`@ApplicationModuleTest`:** test beans, event listeners, and state at the module boundary, optionally replacing external brokers with fake ports.
- **Adapter integration:** test real producers/consumers against a broker container, asserting routing, serialization, acks/retries.
- **End-to-end:** test the producer → broker → consumer → database path with consumer-visible state.

## 12. Minimal Test Harness for a Broker Publisher Port

Business modules should communicate via contracts rather than depending directly on queue/topic details unnecessarily.

Example public port owned by the `inventory` module:

```java
// File: com/example/shop/inventory/StockNotificationPort.java
package com.example.shop.inventory;

import java.util.UUID;

public interface StockNotificationPort {
    void stockReserved(UUID eventId, UUID orderId, String sku, int quantity);
}
```

An internal adapter can use `KafkaTemplate` or `RabbitTemplate` per application configuration; other modules do not need to import that adapter class. In module tests, you can supply a test double to record notifications by event ID.

```java
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class RecordingStockNotificationPort implements StockNotificationPort {

    private final ConcurrentMap<UUID, StockReservedMessage> messages =
            new ConcurrentHashMap<>();

    @Override
    public void stockReserved(
            UUID eventId, UUID orderId, String sku, int quantity) {
        messages.put(eventId,
                new StockReservedMessage(eventId, orderId, sku, quantity));
    }

    StockReservedMessage observed(UUID eventId) {
        return messages.get(eventId);
    }

    void remove(UUID eventId) {
        messages.remove(eventId);
    }
}
```

`StockReservedMessage` is the illustrative record from the Kafka section and must be imported from its package. This is a **test double**, not a real broker adapter. It helps verify port calls by ID without sharing queues. If multiple tests share the same Spring context, the collection still persists across tests; each scenario needs a distinct `eventId` and synchronized cleanup/reset after the handler finishes.

Do not use this test double to claim serializers, broker routing, or consumer acks work: those concerns require dedicated integration tests.

## 13. Tying Completion Signals to the Exact Message and Handler

A test asserting "message X was processed" must identify X across every step.

You can standardize an envelope:

```java
// File: com/example/shop/contracts/MessageEnvelope.java
package com.example.shop.contracts;

import java.time.Instant;
import java.util.UUID;

public record MessageEnvelope<T>(
        UUID eventId,
        UUID aggregateId,
        String eventType,
        Instant occurredAt,
        T payload) {}
```

Such a contract helps:

- Correlate logs and traces across producers/consumers.
- Filter state and messages for the exact test.
- Define idempotency keys.
- Distinguish retried events from new events.
- Inspect relevant payload fields inside messages.

Not every project needs a generic envelope; Kafka/RabbitMQ headers paired with explicit payloads also work. What matters is that **identifiers survive serialization and the broker**, rather than existing only in the publisher's `ThreadLocal`.

### 13.1. `ThreadLocal` Does Not Automatically Cross Executors or Brokers

`MDC`, `SecurityContext`, and transaction contexts are typically thread-bound. If an async listener needs metadata, pass it deliberately (event parameters, headers/messages, `TaskDecorator`, or an appropriate context-propagation mechanism) rather than assuming every `ThreadLocal` magically appears on worker threads.

If using `TaskDecorator` to propagate MDC/`SecurityContext`, always clear/restore context in a `finally` block; otherwise, thread pools reusing threads will carry metadata from prior tasks. Never put sensitive user data directly into messages just to make test observation easier.

## 14. The Event Publication Registry Is Not a Message Broker

Spring Modulith provides the Event Publication Registry to track application-event publications to eligible listeners and help reprocess incomplete publications per configuration. Enabling the registry **does not automatically mean** Kafka/RabbitMQ has received the event.

For externalization paths, distinguish:

1. The application event is published.
2. The publication is tracked by the registry per supported mechanism.
3. The adapter/externalizer executes the send to the broker.
4. The broker confirms receipt/persistence per configuration.
5. The consumer receives the message.
6. The consumer commits its business transaction and acks/commits the offset.
7. The public query API observes the final state.

A completed registry entry may only show that a **tracked publication/listener checkpoint** finished, not that the entire downstream has converged. Conversely, an incomplete registry entry may exist even though business side effects already committed, if completion marking failed. Retries can cause duplicates: **idempotency is a separate responsibility**.

### 14.1. Why Should You Not Clean the Registry While Async Workers Are Still Running?

If a test deletes registry rows or purges queues while a worker is still processing, the completion attempt may fail to find the publication; the worker may replay or raise unexpected errors. Determine when work is genuinely quiescent before cleaning up, or isolate the entire registry/broker environment and discard it after the test.

**Never run a full `TRUNCATE` on a shared registry/broker during parallel tests.** It can break other tests and turn the suite into a source of nondeterministic failures.

## 15. Choosing Resource Isolation by Test Level

| Test Level | Executor | Broker | State/Cleanup |
| --- | --- | --- | --- |
| Domain unit | No executor needed, or synchronous for targeted logic | Fake port | Fresh objects, no external side effects |
| Async module listener | Dedicated/explicitly configured executor, predicate wait | No real broker needed if testing state only | Committed fixture, distinct IDs, wait for required handlers |
| Outbound publisher adapter | Can use real executor if adapter is async | Kafka/RabbitMQ container | Test topic/queue, message ID, and send ack |
| Inbound consumer integration | Worker/concurrency matching real config | Broker container with isolated group/queue | Wait for consumer and DB commit |
| Retry/DLT/idempotency | Synchronization points controlling failure/replay | Broker + retry/DLT isolation | Verify side effects do not duplicate |
| End-to-end | Involved executors | Real broker/test environment | Public APIs and end-to-end correlation |

Within a project, not every test method needs a brand-new container and executor. **The minimum isolation level** is the level that still prevents cross-test interference and still verifies the exact semantics being protected.

## 16. A Reproducible Outbound Kafka Test Plan

Suppose the `inventory` module publishes `StockReservedMessage` to topic `stock-reserved-test-*` in an integration test. A practical workflow can be:

```text
Setup
  - Start a Kafka container dedicated to the suite/class.
  - Create a test topic managed under the suite's namespace.
  - Create a consumer observer with a fresh group ID.
  - Ensure the observer has appropriate partition/offset assignment.
  - Generate distinct orderId, eventId, SKU; commit fixture.

Stimulus
  - Invoke the real use case/module event to emit StockReservedMessage.

Await
  - Wait for producer send outcome per the ack policy under test.
  - Consumer observer polls with bounds and filters for exact eventId.
  - If testing consumer business behavior, await the consumer's public query API.

Verify
  - Check key, headers, eventId, payload, schema/serialization.
  - Check count/logical uniqueness per contract.
  - If needed, check DB state and invariants after commit.

Cleanup
  - Stop observer and confirm related tasks are quiescent.
  - Clean topic/consumer group per policy or destroy dedicated container.
  - Clean domain data by scoped ID; avoid affecting other tests.
```

**Note:** simply using a consumer observer with its own group can still see messages from other tests if sharing the same topic; you must filter by event ID. Using a dedicated topic per suite/test class provides stronger isolation. When retry/DLT is enabled, inspect the auxiliary topics and corresponding consumer groups as well.

### 16.1. A Similar RabbitMQ Test

For RabbitMQ, swap "topic/group offset" for exchange/routing/queue/ack:

```text
Setup:
  test exchange + independent test queue + right routing key binding.
  test consumer does not compete for the same queue as business consumer.

Stimulus:
  invoke the application's producer adapter.

Await:
  confirm broker/consumer received message with matching correlation ID.

Verify:
  payload, routing key, headers, ack/error path.
  business state via API if that is the goal.

Cleanup:
  wait for consumer to settle, stop consumer, delete test queue.
  clean DLQ/retry and DB within test scope.
```

If a test wants to verify the real consumer, let the business consumer read from a queue created for **that test**, and observe outcomes via the public read API; do not attach a competing observer to the same queue and steal messages from the business consumer.

## 17. Failure Testing: Retries, Duplicate Delivery, and Dead-Letters

Failure scenarios are where isolation breaks most often.

### 17.1. Listener Fails After Database Commit

Suppose a consumer receives `StockReservedMessage`, updates the DB, and fails before acking/committing the offset. The broker may redeliver the same message. Two deliveries must not create two independent reservations or deduct inventory twice.

Test scenario:

1. Create a distinct event ID/aggregate and record the baseline.
2. Let the handler process the first delivery and commit business data.
3. Inject a failure at the point before ack (in the test environment only).
4. Wait for the broker to actually redeliver or deliberately trigger replay through a supported mechanism.
5. Wait for the reprocessed attempt to finish, rather than merely observing state already reached on the first attempt.
6. Check invariants, record/ledger/receipt counts, and idempotency keys.

`assertThat(status).isEqualTo(RESERVED)` alone is insufficient: status can look right while quantity was deducted twice.

### 17.2. Testing DLQs

When a consumer encounters an unprocessable message and policy routes it to a DLQ/DLT:

- Ensure retries ran up to the contracted threshold.
- Filter DLQ messages by the distinct event ID.
- Check error type/metadata appropriately without leaking sensitive payloads.
- Confirm business data was not erroneously committed.
- Clean up the test-scoped DLQ or destroy dedicated resources.

A negative assertion claiming "no DLQ messages immediately after publishing" is meaningless if the consumer has not started processing yet.

### 17.3. Poison Messages from an Earlier Test

If test A intentionally produces an unparseable message and fails to clean up the queue/topic, test B can be blocked by retries/rebalancing/requeueing of that message. Such scenarios often pass in isolation but fail in the CI suite.

To fix this: use dedicated topics/queues for fault-injection tests, controllable retry/DLQ policies, and cleanup after consumers reach quiescence. Never let an exercise poison message become shared state for every test.

## 18. Cleaning Up Executors and Brokers in the Right Order

A common misconception is "test passes → clean up immediately." In async flows, a passing predicate only proves the wait condition was met. Tasks or messages outside the predicate's scope may still be unfinished.

An intentional cleanup sequence:

1. **Stop producing new stimuli:** the test emits no more events/messages.
2. **Wait for relevant handlers to reach quiescence:** use completion signals, acks, consumer offset outcomes, or event tracking as appropriate.
3. **Stop test observers/consumers:** prevent observers from polling after topics/queues are deleted.
4. **Stop or close executors/test apps per lifecycle:** prevent tasks from accessing cleaned-up resources.
5. **Clean up dedicated broker resources:** queues/topics, retry/DLQs, and consumer groups if within scope.
6. **Clean up business/registry data by ID:** only after no handlers are still accessing that state.
7. **Verify post-conditions:** no leftover events/side effects from this test can pollute the next test.

Depending on design, steps 4 and 5 may need a different coordination order; for example, keeping the broker alive until the executor finishes all pending sends. **The goal is never to close the broker before producers finish, and never to delete data before consumers finish.**

### 18.1. A Timeout Is a Failure Branch, Not a "Delete Everything" Command

When a test times out, a task may still be running. If `@AfterEach` wipes the DB/queue immediately, the worker can keep hitting vanished resources, causing cascading errors in the next test.

For complex fault-injection/integration tests, the safe approach is isolating **containers/schemas/namespaces per class** so the environment can be preserved for diagnosis or destroyed after closing the involved workers. Never wipe global resources shared with other tests to "restore cleanliness" without knowing which workers are still alive.

## 19. Running in Parallel on CI: Avoiding Resource Contention

Two tests with different `orderId` values can still interfere if:

- They share a thread-limited executor pool.
- They share a Kafka consumer group or RabbitMQ queue.
- One test creates a topic/queue and another test deletes it.
- Both share the same username/tenant and the same quota/inventory.
- One test enables global resubmission/retry while another test is running.
- Test A triggers `@DirtiesContext` while tasks are still using that context's DataSource/broker.

To run safely in parallel, isolate resources at **any point of potential contention**: distinct event/aggregate IDs, dedicated topics/queues/groups, separate DBs/schemas/tenants when needed, executors free of shared mutable state or blocking tasks, and no global resets.

| Resource | Can Be Shared If... | Should Be Separated When... |
| --- | --- | --- |
| `ApplicationContext` | Beans are stateless/safely reset, configs match. | Tests mutate global beans or change profiles/configs. |
| Executor | Tasks are properly correlated, pool is sufficient, completion is synchronized. | Fault injection causes blocking, saturation, or shared state. |
| Kafka cluster | Topic/group namespaces and IDs are independent. | Tests reset offsets/administer topics or need strong isolation. |
| RabbitMQ broker | Queues/bindings are independent, consumers do not compete. | Tests alter topology, shared DLQs, or shared retries. |
| Database | Fixtures are unique and cleanup does not contend. | Global truncates, shared quotas, or concurrency tests. |
| Publication registry | No cross-test resubmission worker runs and data is scoped. | Recovery/replay tests scan all incomplete publications. |

**Do not fix flaky tests by bumping timeouts indefinitely.** Inspect pool queues, broker lag, offsets/acks, transaction visibility, correlation IDs, and resource lifecycles to find the source of pollution.

## 20. Protecting Module Boundaries in Async/Broker Tests

An architectural mistake is letting `orders` import `inventory.internal.InventoryRepository` or `notifications.internal.KafkaPublisher` directly just so a test can interact with the broker.

Instead:

- The data-owning module exposes public query APIs/DTOs needed for assertions.
- The event-emitting module exposes event contracts, optionally via `@NamedInterface`.
- Broker adapters stay inside the owning module or appropriate infrastructure; other consumers see only contracts/ports.
- Test-only probes use technical infrastructure in test source sets, without turning internal tables/queues into production APIs.
- When integrating multiple real modules is needed, place the test in an appropriate integration scope rather than forcing invalid production dependencies.

Example exposing an event contract:

```java
// File: com/example/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

And restricting a receiving module's dependencies:

```java
// File: com/example/shop/inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events")
package com.example.shop.inventory;
```

Module/interface names must match the project structure. Architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void applicationModuleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an illustrative Spring Boot application class. `verify()` checks dependency relationships between modules; it **does not** prove executors have drained or broker queues are empty. Different test layers complement each other.

## 21. Quick Diagnosis by Real-World Symptoms

| Symptom | Hypothesis | How to Verify |
| --- | --- | --- |
| `Scenario` times out despite event | Listener did not run, transaction did not commit, pool blocked | Event ID, listener logs, worker queue, commit |
| Producer test passes, yet broker has no record | Only tested application event; externalizer did not run/errored | Adapter send/ack, topic/exchange/routing |
| Kafka test fails only after another test | Stale group offset, rebalance, shared topic | Group ID, committed offsets, topic namespace |
| RabbitMQ test randomly loses messages | Two consumers competing on the same queue | Queue name, bindings, and consumer count |
| Old message reappears after context restart | Broker/registry still holds durable data | Correlation ID, retry/DLQ, storage scope |
| DB state reached, yet downstream unfinished | State predicate completed before broker step | Add completion signal for the target checkpoint |
| Cleanup causes errors in listener | Task/consumer still running when data is deleted | Trace timing, wait for quiescence |
| Consumer processes event twice | Redelivery after ack/offset failure | Idempotency key, unique constraint, receipt count |
| Test passes with `SyncTaskExecutor`, fails with thread pool | Race/transaction/thread-local issues masked | Test real executor with deliberate synchronization |
| Messages persist after `@DirtiesContext` | Broker lives outside context or container is reused | Clean broker/schema, not just context |
| CI hangs on fault-injection listener | Gate/latch unreleased; worker fails to shut down | `finally`, timeouts, thread dump/pool metrics |
| Test misses invalid dependency | Checked only state/broker without structural check | `ApplicationModules.verify()` |

When investigating, record test name, `eventId`, `orderId`, topic/queue, consumer group, listener target, publish timestamp, producer ack, consumer ack/offset, DB commit, final state, and timeout. Do not log real customer data or sensitive content.

## 22. Organizing CI Quality Gates

A pipeline protecting both architecture and behavior should include:

1. **Architecture tests:** `ApplicationModules.of(...).verify()` to block invalid imports of other modules' APIs.
2. **Module tests:** `@ApplicationModuleTest` and `Scenario` verifying listener state transitions via public APIs, with committed fixtures and distinct IDs.
3. **Executor integration:** selected scenarios running real executors to verify async, races, transactions, and completion.
4. **Producer adapter tests:** checking message payloads, serialization, topic/exchange/routing, and broker send outcomes.
5. **Consumer integration:** using real/container brokers with isolated groups/queues, testing acks/retries and DB state.
6. **Failure paths:** duplicate delivery, retries, DLQs, poison messages, shutdown/restart, and idempotency.
7. **Isolation verification:** running tests standalone, in the full suite, and in parallel for groups capable of safe isolation.
8. **Failure reporting:** timeouts or wrong states must fail CI with full correlation/context logs, never masking flakiness with arbitrary retries.

With a Gradle project configuring tests in the `test` task:

```bash
./gradlew test
```

If integration/broker tests live in a separate task, CI must run that task as well. Never assume every project has Docker, Kafka, or RabbitMQ in CI: required dependencies must be provisioned appropriately, or tests grouped into suites with explicit execution conditions. Skipping broker tests due to missing infrastructure must be reported as a **verification gap**, not counted as passing tests.

### 22.1. Review Checklist

- [ ] Are application events, executors, and brokers clearly distinguished for the scenario?
- [ ] Does the module test use the smallest scope sufficient to verify real handlers?
- [ ] Does the fixture have distinct IDs/correlation and a committed baseline?
- [ ] Are finite timeouts and business predicates used instead of `Thread.sleep`?
- [ ] Are executors explicitly configured/lifecycle-managed so old tasks do not run uncontrolled?
- [ ] Is there a synchronization checkpoint before cleanup when tasks have post-state side effects?
- [ ] Are Kafka topics/groups/offsets or RabbitMQ queues/acks properly isolated?
- [ ] Do observers avoid competing with business consumers?
- [ ] Do retry/DLT/DLQ and the Event Publication Registry have an isolation strategy?
- [ ] Do duplicate tests wait for the replay attempt to complete before asserting idempotency?
- [ ] Are container/context lifecycles compatible and is cleanup safe?
- [ ] Does CI run module, broker integration, and architecture tests where appropriate?

## 23. Hands-on Exercises

**Exercise A — Isolating executors:** Configure `orderEventsExecutor` with a dedicated thread name/pool, write an `@Async` listener, and write an `@ApplicationModuleTest` awaiting state via `Scenario`. Demonstrate why asserting immediately after publishing suffers from a race.

**Exercise B — Synchronous executor simulation:** Use a same-thread executor in a unit test, then switch to a real pool in an integration test. Analyze differences in timing, exceptions, transactions, and `ThreadLocal` behavior.

**Exercise C — Leftover tasks from a prior test:** Create a listener using a test gate and deliberately delay completion in an isolated environment; run a follow-up test and observe side effects when the gate is released. Design `finally` cleanup and resource separation to prevent pollution.

**Exercise D — Kafka group offsets:** Use a Kafka test cluster. Reuse the same consumer group across two runs and document how committed offsets affect reads; then create dedicated group IDs, set up assignment/offsets properly, and filter by event ID.

**Exercise E — RabbitMQ queue sharing:** Have two test observers intentionally consume the same queue; observe message competition. Switch to dedicated test queues/bindings and inspect each message by correlation ID.

**Exercise F — Broker container:** Run an adapter integration test with RabbitMQ or Kafka via Testcontainers; publish a valid payload, await broker/consumer outcomes, and assert headers/routing/serialization. Verify that the context cache does not hold connections to a stopped container.

**Exercise G — Retries and DLQ:** Send a poison message into a **dedicated** queue/topic, verify retries/DLQ by event ID, and clean up after the consumer finishes. Ensure failed messages do not affect other tests.

**Exercise H — At-least-once:** Simulate a consumer committing to the DB but failing before ack/offset commit, followed by redelivery of the same event. After the second attempt completes, verify state and ensure no duplicate receipt/ledger entries exist.

**Exercise I — Transactions and async:** Have a fixture only flush without committing so the async listener fails to find the order. Fix it with a genuinely committed fixture transaction; re-verify state. Discuss the implications of `@TransactionalEventListener(AFTER_COMMIT)` and `REQUIRES_NEW`.

**Exercise J — Architecture/CI:** Run `ApplicationModules.verify()` together with executor and broker tests; on a learning branch, try letting an external module import an `internal` repository and verify the architecture gate catches it. Revert before finishing.

**Completion criteria:** Scenarios use distinct IDs, executor/broker resources are managed by scope, tasks and messages synchronize at the right checkpoints, cleanup does not disrupt live work, tests are independent standalone and in the full suite, and quality gates catch both behavioral bugs and module dependency violations.

## 24. Summary and References

**Isolating executors and message brokers means isolating asynchronous work, not merely isolating Java objects.** An `ApplicationContext` can be cached, tasks can remain in queues, messages can remain on brokers, consumer groups can retain old offsets, and retries/DLQs can carry events from one scenario into the next. Therefore, a trustworthy test must define **who emits the event, which executor runs it, which broker resources are used, when processing genuinely completes, and who owns cleanup**.

In Spring Modulith, use `@ApplicationModuleTest` and `Scenario` to protect state transitions via public APIs; use test adapters/ports or real brokers when verifying transport; keep correlation IDs, transaction boundaries, idempotency, and resource lifecycles explicit; and run `ApplicationModules.verify()` in CI to prevent module boundary violations.

References:

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and event/state tests.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): listeners and the publication registry.
- [Spring Modulith — Event Externalization](https://docs.spring.io/spring-modulith/reference/events.html#externalization): publishing application events to messaging infrastructure per configuration.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()`.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Async`, executors, and lifecycles.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and commit phases.
- [Spring for Apache Kafka Reference](https://docs.spring.io/spring-kafka/reference/): topics, consumer groups, offsets, and listener/error handling.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): exchanges, queues, ack/retry, and message handling.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): reusing Spring TestContext.
- [Testcontainers for Java](https://java.testcontainers.org/): integrating message brokers/databases in test environments.
