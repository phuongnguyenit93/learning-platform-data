# Testing Event Ordering

## Objectives

A Spring Modulith module can publish multiple application events within the same transaction, and multiple listeners can process those events asynchronously. When the system executes concurrently, the order in which events are published, the order in which listeners are invoked, and the order in which listeners complete can all differ. Retries, transaction rollbacks, resubmissions, and broker partitions also affect the observed order.

**Testing ordering** verifies that events and listeners adhere to the exact sequence required by business rules. Tests must clarify which parts must be strictly sequential, which parts may run in parallel, and how the system detects late, duplicate, or out-of-order events.

After this lesson, you will be able to:

- Distinguish between publication order, invocation order, and completion order.
- Understand the impact of `@Order`, `@ApplicationModuleListener`, and after-commit processing.
- Test per-aggregate event ordering using sequence/version numbers.
- Detect out-of-order completion in async listeners.
- Test retries, duplicates, resubmissions, and transaction rollbacks.
- Design stable concurrency tests without relying on `Thread.sleep()`.

## 1. There are multiple kinds of ordering

When saying an event must be processed "in order," first specify which milestone you mean:

| Ordering type | Meaning | Example |
| --- | --- | --- |
| Publication order | Order in which the publisher emits events. | `OrderPlaced` is published before `PaymentRequested`. |
| Listener invocation order | Order in which the framework invokes listeners. | A listener with `@Order(10)` is called before `@Order(20)`. |
| Processing/completion order | Order in which listeners actually finish their work. | Listener A commits before listener B. |
| Business sequence | Sequence of state transitions of an aggregate. | `OrderCreated` version 1, `OrderPaid` version 2, `OrderShipped` version 3. |
| Delivery order | Order in which a consumer receives messages from the transport. | Kafka preserves order within the same partition. |

These types of ordering are not automatically equivalent. A publisher may emit A then B, yet if two listeners run on a multi-threaded executor, B can finish before A. A broker may preserve ordering within a partition, yet asynchronous consumer processing can still cause side effects to finish out of order.

State requirements in a testable form, for example: "For the same `orderId`, the projection applies only increasing aggregate versions; events for different orders may execute in parallel." That is much clearer than saying "events must run in order."

## 2. Ordering in Spring application events

### Synchronous listeners and `@Order`

With the default synchronous event multicaster, listeners are invoked on the publishing thread. `@Order` or `Ordered` can specify the invocation order among listeners registered for the same event. Lower order values have higher priority and are called first.

Example:

```java
@Component
class OrderAuditListener {

    @EventListener
    @Order(10)
    void recordAudit(OrderPlaced event) {
        // Record audit before listeners with a higher order value.
    }
}

@Component
class OrderMetricsListener {

    @EventListener
    @Order(20)
    void updateMetrics(OrderPlaced event) {
        // Invoked after the order-10 listener in synchronous dispatch.
    }
}
```

`@Order` controls listener invocation order during dispatch. It does not create a shared transaction, does not guarantee the earlier listener committed its own transaction, and does not control ordering across different events.

### Asynchronous listeners

`@ApplicationModuleListener` is designed for asynchronous, after-commit module listener processing. The framework may submit executions to an executor. Even when dispatch/submission happens in one order, tasks can still run concurrently and finish in a different order.

Example of a publisher emitting two events:

```java
@Transactional
public void confirmOrder(UUID orderId) {
    events.publishEvent(new OrderConfirmed(orderId, 1));
    events.publishEvent(new InvoiceRequested(orderId, 2));
}
```

If both listeners process asynchronously, do not infer that the `OrderConfirmed` listener is guaranteed to finish before the `InvoiceRequested` listener. When a dependency exists, express that relationship in the workflow: have the first listener complete its step before emitting the next event/command, or use a process manager to coordinate.

### Invocation order is not completion order

Even when the framework invokes listener A before B, A might launch an async task and return quickly while B finishes its work immediately. Therefore, a test that only records method invocation order cannot prove the order of side effects or commits.

When business rules require "A completes before B starts," test the actual completion milestone—such as transaction commit or persisted result records—rather than merely testing invocation order.

## 3. After-commit ordering and transaction boundaries

`@TransactionalEventListener` defaults to the `AFTER_COMMIT` phase. `@ApplicationModuleListener` combines the module listener model with asynchronous processing and a dedicated transaction per Spring Modulith configuration and semantics. Therefore, listeners should not be expected to run before the publisher transaction commits.

Cases to test:

- Publisher transaction commits: the listener is allowed to process the event.
- Publisher transaction rolls back: an `AFTER_COMMIT` listener must not process that event.
- Listener runs after commit: committed data from the publisher is visible to the listener's new transaction.
- Listener fails: the publication may remain incomplete and be retried/resubmitted per the configured mechanism.

A test with `@Transactional` and default rollback at the end of the method may fail to trigger after-commit listeners. To test the real lifecycle, commit the transaction explicitly or use an independent transaction boundary in the test.

Example verifying that the listener does not run when the transaction rolls back:

```java
@Test
void doesNotHandleEventWhenPublishingTransactionRollsBack() {
    transactionTemplate.executeWithoutResult(status -> {
        orderService.publishOrderPlaced(orderId);
        status.setRollbackOnly();
    });

    verify(orderListener, never()).on(any(OrderPlaced.class));
}
```

This is an illustrative skeleton. If the listener is async, verify there is no invocation after the transaction rolls back and also inspect publication state according to the registry configuration. Do not use an immediate assertion if the test environment has a background executor; use a probe or a wait condition with an appropriate timeout.

## 4. Testing per-aggregate event ordering

Ordering usually matters within the scope of a single aggregate rather than globally across the whole system. For example, one order has state transitions at versions 1, 2, 3; different orders can be processed in parallel.

Include sequence/version in the event contract:

```java
public record OrderStatusChanged(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        String newStatus,
        Instant occurredAt) {}
```

A projection or listener can track the last applied version. Upon receiving an event:

- `incomingVersion == currentVersion + 1`: apply if events are deltas requiring strict sequential order.
- `incomingVersion <= currentVersion`: duplicate or stale event; deduplicate/ignore according to policy.
- `incomingVersion > currentVersion + 1`: gap detected; wait for missing events, retry, or reload an authoritative snapshot.

Not every event requires gap-free continuity. If an event carries a full snapshot, a newer version can replace an older snapshot. If events are deltas such as "increment quantity by 2," skipping intermediate versions will corrupt the result.

### Example of sequence verification

```java
@Test
void appliesEventsInAggregateVersionOrder() {
    handler.on(event(orderId, 1, "CREATED"));
    handler.on(event(orderId, 2, "PAID"));
    handler.on(event(orderId, 3, "SHIPPED"));

    OrderProjection result = repository.findById(orderId).orElseThrow();

    assertThat(result.version()).isEqualTo(3);
    assertThat(result.status()).isEqualTo("SHIPPED");
}
```

This test verifies a sequential chain on a single thread. Add out-of-order event tests and multi-worker contention tests to prove version/locking mechanisms work under concurrency.

## 5. Testing listener ordering with a probe

For async listeners, record observable milestones using a thread-safe probe. Do not use an unsynchronized `ArrayList` to collect results from multiple threads.

Example probe:

```java
final class EventOrderProbe {

    private final Queue<String> completed = new ConcurrentLinkedQueue<>();
    private final CountDownLatch expected;

    EventOrderProbe(int expectedEvents) {
        this.expected = new CountDownLatch(expectedEvents);
    }

    void completed(String eventName) {
        completed.add(eventName);
        expected.countDown();
    }

    boolean await(Duration timeout) throws InterruptedException {
        return expected.await(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }

    List<String> result() {
        return List.copyOf(completed);
    }
}
```

In the test:

```java
@Test
void observesCompletionOrderOfAsyncListeners() throws Exception {
    publisher.publish(eventA);
    publisher.publish(eventB);

    assertThat(probe.await(Duration.ofSeconds(5))).isTrue();
    assertThat(probe.result()).containsExactly("A", "B");
}
```

Asserting `A` before `B` is valid only if the system has a mechanism guaranteeing completion order. If listeners are permitted to run in parallel, tests must assert appropriate invariants instead of enforcing an arbitrary order. For example, assert that both A and B completed, each event was applied only once, and the final state has the right version.

Probes must be reset between tests or created fresh per test context. Do not use static variables shared across parallel tests.

## 6. Proving async execution can complete out of order

A test can use a latch to intentionally hold event A while letting event B complete first. This proves the system must not assume completion order based solely on publication order.

```java
@Component
class ConcurrentOrderListener {

    private final CountDownLatch releaseA;
    private final EventOrderProbe probe;

    ConcurrentOrderListener(CountDownLatch releaseA, EventOrderProbe probe) {
        this.releaseA = releaseA;
        this.probe = probe;
    }

    @ApplicationModuleListener
    void on(EventA event) throws InterruptedException {
        releaseA.await(5, TimeUnit.SECONDS);
        probe.completed("A");
    }

    @ApplicationModuleListener
    void on(EventB event) {
        probe.completed("B");
        releaseA.countDown();
    }
}
```

This is a test fixture example, not a production listener pattern. In real tests, create latches/probes per test and always release latches in a `finally` block so the executor does not hang. Use a controlled test executor or `CountDownLatch` to force a specific execution schedule.

If B finishes before A, that is not necessarily a framework bug. It shows that two independent async listeners do not form a sequential chain. If business rules require A before B, model that dependency explicitly.

## 7. Designing when ordering is truly required

There are several common approaches, depending on the scope requiring serialization:

### Chained events

The listener processes step A in its own transaction. Once changes commit, the listener emits event B describing the result of A. B is emitted only when A succeeds. This expresses the dependency as an event flow rather than hoping two independent listeners run in order.

```java
@Component
class InventoryListener {

    private final InventoryService inventory;
    private final ApplicationEventPublisher events;

    InventoryListener(InventoryService inventory, ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.events = events;
    }

    @ApplicationModuleListener
    @Transactional
    void reserve(OrderPlaced event) {
        Reservation reservation = inventory.reserve(event.orderId());
        events.publishEvent(new InventoryReserved(
                event.orderId(), reservation.id(), event.aggregateVersion()));
    }
}
```

Adjust the example to match actual transaction boundaries. The follow-up event should only be considered durably emitted when the publication is recorded within the appropriate transaction; for out-of-process side effects, consider an outbox. Do not emit a success event before step A is complete by business definition.

### Process manager/orchestration

For multi-step workflows, a process manager persists current state and sends the next command only upon receiving a valid outcome from the prior step. It can inspect `sagaId`, step, version, and event ID to reject duplicate or out-of-order messages.

### Partitioning by aggregate

With Kafka, using the aggregate ID as the message key routes events for the same aggregate to the same partition, where the broker stores them in partition order. This does not automatically guarantee listeners complete sequentially if the consumer dispatches tasks asynchronously. The consumer must preserve processing order or serialize per key.

### Per-key serial executor

One strategy is to serialize work per aggregate ID while allowing different aggregates to run in parallel. For example, each key has a sequential queue/worker; bound the number of active keys and evict idle workers to avoid memory leaks.

### Optimistic locking and version checks

Conditional database updates by version prevent stale events from overwriting newer state. If an update fails due to a version mismatch, the handler must distinguish duplicates, stale events, and gaps rather than blindly retrying.

## 8. Retries, duplicates, and the Event Publication Registry

Ordering can shift when a listener fails and is retried. For example, event version 2 fails, version 3 is processed, and then version 2 is resubmitted. If the handler does not check versions, the stale event can overwrite newer data.

The Spring Modulith Event Publication Registry tracks publications to listeners and completion state. Incomplete publications can be resubmitted according to application configuration. The registry helps recover event delivery, yet it does not automatically guarantee business ordering across multiple publications.

When testing retries/resubmissions, verify:

- The failing listener's publication remains identified as incomplete per policy.
- On resubmission, the handler does not repeat already-committed side effects.
- Stale events do not overwrite newer versions.
- One succeeding publication is not mistaken for completion of the entire saga/aggregate.
- If the failure handler or registry storage fails, the event is not falsely marked complete.

### Inbox and idempotency

Record processed `eventId` values within the same transaction as the business/projection update. A unique constraint on `(listenerId, eventId)` or `(consumerName, messageId)` prevents duplicates when multiple workers receive the same event.

Idempotency handles duplicates; versions/sequences handle ordering. The two mechanisms complement each other and do not replace one another. A new event ID can still carry a stale business version; conversely, a redelivered event shares the same ID yet must not trigger side effects a second time.

## 9. Testing ordering with Kafka or brokers

When application events are externalized, verify both broker delivery order and consumer completion order.

With Kafka:

- Records with the same key are typically written to the same partition; ordering is preserved within a partition.
- Consumer groups assign partitions across consumers; a partition is assigned to only one consumer in a group at a time.
- If a consumer processes records sequentially within a partition, completion order can match receipt order.
- If a consumer dispatches records to a thread pool and commits offsets without waiting for completion, side effects may finish out of order.
- Rebalances, retry topics, and dead-letter flows can cause events to be processed at different times or on different paths.

With RabbitMQ, ordering depends on queues, consumer counts, prefetch, redeliveries, and concurrent consumer handling. Multiple consumers or requeues can cause completion order to differ from enqueue order.

Integration tests should use a broker/container matching the real transport and verify:

1. Keys/routing send events for the same aggregate to the right partition/queue.
2. Consumers receive messages in the expected order.
3. Async processing does not violate version invariants.
4. Redeliveries/retries do not duplicate side effects.
5. Rebalances/restarts do not drop or misapply events.

Do not conclude that a broker guarantees end-to-end business ordering solely because it preserves message storage order.

## 10. Writing stable tests and avoiding race conditions

Async/ordering tests are prone to flakiness when dependent on machine speed or CI timing.

Recommendations:

- Use `CountDownLatch`, `CompletableFuture`, Awaitility, or a probe with timeouts to await specific conditions.
- Use a controlled executor in tests when a deterministic execution schedule is needed.
- Record completion/commit milestones rather than only recording method invocations.
- Use unique IDs per test and do not share mutable static state.
- Set timeouts large enough for CI yet short enough that failing tests do not hang.
- Always release latches, shut down executors, and clean up data in `finally`/lifecycle hooks.
- Test happy paths, duplicates, out-of-order arrivals, and retries.

Avoid:

- `Thread.sleep(1000)` followed by assuming the listener has finished.
- Asserting order among independent async listeners when the system does not guarantee that order.
- Using `HashSet` or non-thread-safe collections to gather concurrent results.
- Running tests against the same database rows without data isolation.
- Leaving tests that only pass in isolation and fail under parallel execution.

### Example using Awaitility

```java
@Test
void eventuallyProcessesAllExpectedEvents() {
    publisher.publish(eventA);
    publisher.publish(eventB);

    await().atMost(Duration.ofSeconds(5)).untilAsserted(() -> {
        assertThat(probe.completedEventIds())
                .containsExactlyInAnyOrder(eventA.eventId(), eventB.eventId());
    });
}
```

This example fits when two events are allowed to complete in any order. If ordering is a business requirement, replace the assertion with a sequence/version check or an invariant proving the earlier step committed before the later one.

## 11. Ordering test matrix

| Scenario | Expectation |
| --- | --- |
| Two synchronous listeners with different `@Order` | Invocation order follows configured order. |
| Two independent async listeners | No assumption on completion order; both must fulfill their responsibilities. |
| Event published in committed transaction | After-commit listeners are triggered. |
| Publishing transaction rolls back | After-commit listeners do not process rolled-back events. |
| Same aggregate versions 1, 2, 3 | Projection/handler reaches version 3 without out-of-order application. |
| Version 3 arrives before version 2 | Handler detects the gap or applies snapshot per policy. |
| Stale-version event arrives late | Does not overwrite newer version state. |
| Same event ID delivered twice | Side effect happens only once. |
| Prior event fails then retries | Subsequent events do not break invariants while waiting for retry. |
| Publication resubmitted after restart | Handler resumes safely without duplicating side effects. |
| Kafka same key | Records for the same aggregate preserve partition order; consumer completion tested separately. |
| Multiple aggregates run concurrently | Per-aggregate order is preserved; different aggregates may interleave. |

## 12. Common testing mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Confusing `@Order` with async completion order | Test passes yet side effects still run out of order. | Measure completion/commit; serialize when needed. |
| Using `Thread.sleep()` | Tests depend on machine speed and flake easily. | Wait on conditions using latches/futures/Awaitility. |
| Testing only publication order | Misses out-of-order listener completion. | Assert side effects and aggregate versions. |
| Not testing rollbacks | Listeners may process uncommitted events in misconfigured tests. | Test transaction commit/rollback explicitly. |
| Not testing retries and duplicates | Side effects duplicate when registry resubmits. | Use inbox/idempotency and failure injection. |
| Forcing all events to run sequentially | Unnecessarily reduces concurrency and masks real requirements. | Serialize only within the required aggregate/flow scope. |
| Assuming Kafka partitions guarantee full completion order | Async consumers can still finish out of order. | Control consumer dispatch/processing per key. |
| Using timestamps instead of sequences | Clock skew breaks ordering. | Use source-assigned aggregate version/sequence. |

## 13. Application workflow

When testing application event ordering in Spring Modulith:

1. Explicitly document the ordering guarantee required: publication, invocation, completion, or business sequence.
2. Define the serialization scope: global, per listener, per aggregate, or per process.
3. Distinguish synchronous listeners, `@Order`, and async/after-commit listeners.
4. Include event ID, aggregate ID, and sequence/version in the event contract when needed.
5. Design chained events, process managers, per-key serialization, or version checks if business rules require ordering.
6. Write thread-safe probes to observe invocation, completion, and commit.
7. Test commit/rollback, duplicates, retries, resubmissions, and out-of-order arrivals.
8. For brokers, test key/partition/queue routing together with consumer concurrency and completion order.
9. Use latches/futures/Awaitility instead of sleep; isolate data and clean up executors after tests.
10. Monitor incomplete publications, event age, sequence gaps, and optimistic locking errors in operations.

Testing ordering is not meant to force every event to execute sequentially. The goal is to prove that mandatory business dependencies are preserved while independent events can run concurrently. By separating invocation from completion, using sequences/versions, and testing retries and duplicates in a controlled way, a Spring Modulith application can maintain event workflow correctness while benefiting from asynchronous processing.
