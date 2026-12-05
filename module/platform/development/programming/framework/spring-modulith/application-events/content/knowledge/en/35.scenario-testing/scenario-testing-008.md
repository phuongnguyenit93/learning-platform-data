# Verifying event sequences in Spring Modulith

A business workflow can emit multiple application events in succession. When an order is placed, the inventory module reserves stock, the payment module authorizes the transaction, and the shipping module creates a shipment request. Each step may be handled by a different listener. If an event is published out of order, goes missing, or appears multiple times, the final business state may become inconsistent.

**Verifying event sequences** means confirming that events are published in the exact chain and causal order required by business rules. With Spring Modulith, you can combine `Scenario` to trigger an event and wait for a resulting event with `@RecordApplicationEvents` to observe events published during the test. Distinguish event publish order from listener completion order: the two are not always identical, especially when listeners run asynchronously.

## 1. What is an event sequence?

An event sequence is a series of events representing the progress of a business operation. For example, an order placement flow might include:

1. `OrderPlaced`: the order is recorded.
2. `InventoryReserved`: stock is reserved for the order.
3. `PaymentAuthorized`: payment is authorized.
4. `ShipmentRequested`: a shipment request is created.

```mermaid
flowchart TD
    A[OrderPlaced] --> B[InventoryReserved]
    B --> C[PaymentAuthorized]
    C --> D[ShipmentRequested]
```

This chain represents a linear workflow. In real systems, a single event can spawn multiple independent branches. For instance, `OrderPlaced` may simultaneously trigger stock reservation and customer notification. In that case, there is no mandatory global ordering between the two branches; what matters is that each branch respects its own dependencies.

Sequence testing confirms that:

- The initial event is published when the business action happens.
- Subsequent events appear only after preceding preconditions are met.
- Events carry the right aggregate ID, correlation ID, and required data.
- No follow-up event is published when a prior step fails or the source transaction rolls back.
- Unintended duplicate events are not emitted when listeners are redelivered.
- Parallel branches can progress independently without imposing unnecessary ordering.

## 2. Distinguishing publish order and processing order

An application event is published when the producer calls `ApplicationEventPublisher.publishEvent()`. Spring then dispatches the event to matching listeners. Listeners may run synchronously, after commit, or on an asynchronous executor.

Therefore, distinguish three milestones:

| Milestone | Meaning | What can it verify? |
| --- | --- | --- |
| Event published | Producer published the event into the application event mechanism | Event emission order and event payload |
| Listener started | Listener began executing its work | Processing start order |
| Listener completed | Listener finished side effects and its processing transaction | Completion order and business state |

`@RecordApplicationEvents` captures application events published within the test context. It is useful for checking which events were emitted and their publish order. It does not by itself prove that every listener completed its side effects. To verify final state, query a repository or use `Scenario`/await utilities to wait for completion conditions.

With asynchronous listeners, event A can be published before event B while B's listener finishes before A's listener. A test that only inspects the list of published events cannot prove processing completion order. To verify processing order, use a dedicated observable signal such as business state, a processing probe, or an audit record written when a listener finishes.

## 3. Modeling an event chain with identity and version

To verify sequences accurately, each event should carry a business entity identifier and ordering metadata when business rules require it.

Example:

```java
public interface OrderWorkflowEvent {
    UUID orderId();
    long sequence();
}

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        long sequence
) implements OrderWorkflowEvent {}

public record InventoryReserved(
        UUID eventId,
        UUID orderId,
        long sequence
) implements OrderWorkflowEvent {}

public record PaymentAuthorized(
        UUID eventId,
        UUID orderId,
        long sequence
) implements OrderWorkflowEvent {}

public record ShipmentRequested(
        UUID eventId,
        UUID orderId,
        long sequence
) implements OrderWorkflowEvent {}
```

`eventId` identifies a specific event; `orderId` identifies the aggregate; `sequence` expresses business order within the defined scope. If sequences increment per aggregate, do not compare versions across two different orders as if they belonged to the same stream.

Not every event needs a dedicated sequence number. If a test only needs to verify publish order in a simple workflow, filtering by `orderId` and comparing event types may suffice. For flows involving concurrency, retries, or replays, an explicitly sourced sequence helps detect stale, missing, or out-of-order events.

## 4. Building workflow publishers and listeners

Suppose the orders module publishes `OrderPlaced`. The inventory module receives it, reserves stock, and publishes `InventoryReserved`. The payment module receives that event, authorizes payment, and publishes `PaymentAuthorized`. Finally, the shipping module receives the payment success event and publishes `ShipmentRequested`.

```java
@Service
class OrderApplicationService {

    private final ApplicationEventPublisher events;
    private final OrderRepository orders;

    OrderApplicationService(
            ApplicationEventPublisher events,
            OrderRepository orders
    ) {
        this.events = events;
        this.orders = orders;
    }

    @Transactional
    public void place(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.place();

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId, 1
        ));
    }
}
```

Inventory module listener:

```java
@Component
class InventoryOnOrderPlaced {

    private final InventoryService inventory;
    private final ApplicationEventPublisher events;

    InventoryOnOrderPlaced(
            InventoryService inventory,
            ApplicationEventPublisher events
    ) {
        this.inventory = inventory;
        this.events = events;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        inventory.reserve(event.orderId());
        events.publishEvent(new InventoryReserved(
                UUID.randomUUID(), event.orderId(), 2
        ));
    }
}
```

Subsequent listeners follow a similar structure: emitting the next event only after completing their own business step. This example illustrates causality; in production systems, post-commit listener transactions, idempotency, and error handling must be configured per business requirements.

## 5. Verifying event chains with `@RecordApplicationEvents`

Spring Test provides `@RecordApplicationEvents` to record application events within a test scope. You can inject `ApplicationEvents`, filter events by type or interface, and then assert publish order.

Example test:

```java
@ApplicationModuleTest
@RecordApplicationEvents
class OrderEventSequenceTests {

    @Autowired
    OrderApplicationService orders;

    @Autowired
    ApplicationEvents applicationEvents;

    @Test
    void publishesOrderWorkflowEventsInExpectedOrder() {
        UUID orderId = UUID.randomUUID();

        orders.place(orderId);

        List<Class<?>> sequence = applicationEvents
                .stream(OrderWorkflowEvent.class)
                .filter(event -> event.orderId().equals(orderId))
                .map(event -> event.getClass())
                .toList();

        assertThat(sequence).containsSubsequence(
                OrderPlaced.class,
                InventoryReserved.class,
                PaymentAuthorized.class,
                ShipmentRequested.class
        );
    }
}
```

The example uses AssertJ to verify that the events appear in relative order. `containsSubsequence` allows other events in between. If the contract requires strictly those four events and no other workflow events, use `containsExactly(...)` after filtering down to the right aggregate and event type.

This test assumes the publish steps form an observable chain in the same test context before assertions run. If listeners run asynchronously, wait for the final event or final state before reading the recorded list. Do not rely on `orders.place()` returning as proof that every listener has finished.

## 6. Using `Scenario` to wait for resulting events

Spring Modulith Test's `Scenario` lets you express a test case: publish an input event, wait for a resulting event of a given type, and optionally filter by content. This fits post-commit or asynchronous listeners because the test waits for a meaningful outcome rather than sleeping for a fixed duration.

```java
@ApplicationModuleTest
class OrderScenarioTests {

    @Test
    void orderPlacedEventuallyRequestsShipment(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPlaced(
                        UUID.randomUUID(), orderId, 1))
                .andWaitForEventOfType(ShipmentRequested.class)
                .matching(event -> event.orderId().equals(orderId))
                .toArrive();
    }
}
```

This test confirms the final workflow event arrived. It does not on its own prove every intermediate event was emitted in the right order. When sequence is part of the contract under verification, combine it with event recording or versioned state to verify intermediate steps.

The `Scenario` API can vary across Spring Modulith versions. Use the syntax and default/custom timeouts matching your project's dependency version. Do not invent a fake API or fall back to `Thread.sleep()` instead of the test support's wait mechanism.

## 7. Verifying relative order vs. exact order

Two common assertion styles are relative order and exact order:

| Check style | Meaning | Appropriate assertion |
| --- | --- | --- |
| Relative order | Key events appear in order, other events may interleave | `containsSubsequence(...)` |
| Exact order | Workflow event list matches strictly, no extras or omissions | `containsExactly(...)` |
| Presence regardless of order | All expected events appear | `containsExactlyInAnyOrder(...)` |
| Single occurrence of an event type | Event is not emitted multiple times | `hasSize(1)` or `singleElement()` |

Choose the assertion based on the business contract. For example, `OrderPlaced`, `InventoryReserved`, `PaymentAuthorized` must occur in order, while the system might also emit `AuditRecorded` in between. In that case, `containsSubsequence` fits better. When testing the exact contract of a public event sequence, `containsExactly` helps catch extra or missing events.

Do not use `containsExactlyInAnyOrder` for a workflow where ordering is a business requirement. That assertion would still pass even if events were emitted out of order.

## 8. Verifying sequences per aggregate

In systems processing multiple orders concurrently, events across different aggregates can interleave:

```text
Order-A: OrderPlaced -> InventoryReserved -> PaymentAuthorized
Order-B: OrderPlaced -> InventoryReserved -> PaymentAuthorized
```

The global list might look like:

```text
OrderPlaced(A)
OrderPlaced(B)
InventoryReserved(B)
InventoryReserved(A)
PaymentAuthorized(A)
PaymentAuthorized(B)
```

This is not necessarily a bug. What needs confirmation is that each aggregate maintains its own valid sequence. Therefore, filter by `orderId` before comparing:

```java
Map<UUID, List<Class<?>>> sequences = applicationEvents
        .stream(OrderWorkflowEvent.class)
        .collect(Collectors.groupingBy(
                OrderWorkflowEvent::orderId,
                Collectors.mapping(Object::getClass, Collectors.toList())
        ));

assertThat(sequences.get(orderA)).containsSubsequence(
        OrderPlaced.class,
        InventoryReserved.class,
        PaymentAuthorized.class
);

assertThat(sequences.get(orderB)).containsSubsequence(
        OrderPlaced.class,
        InventoryReserved.class,
        PaymentAuthorized.class
);
```

This example illustrates splitting sequences by aggregate. If the test uses asynchronous listeners, wait for each aggregate's final event before snapshotting the recorded list.

## 9. Verifying correlation and causation

In long workflows, one event arises from a preceding event. `correlationId` links events within the same process; `causationId` can point to the event that directly caused the current event.

Example:

```java
public record WorkflowMetadata(
        UUID eventId,
        UUID correlationId,
        UUID causationId
) {}
```

When the inventory module receives `OrderPlaced`, the resulting `InventoryReserved` event can preserve `correlationId` and set `causationId` to `OrderPlaced`'s `eventId`. The payment module continues this metadata chain.

Tests should verify:

- Every event in a workflow shares the same correlation ID.
- Causation ID points to the event that directly triggered the next step.
- Events belonging to a different aggregate do not receive the wrong correlation ID.
- Retries preserve the event/business operation identity per idempotency rules without fabricating false causal links.

Do not use correlation ID as proof of ordering. It only links events within the same workflow; ordering must be verified via sequence/version numbers or observed publish/processing events.

## 10. Testing missing, extra, and out-of-order events

Sequence tests should cover failure cases as well as happy paths:

| Scenario | What to verify |
| --- | --- |
| Missing intermediate event | Final event is not published if mandatory preconditions are incomplete |
| Out-of-order event | Projector/consumer rejects or buffers the event according to policy |
| Duplicate event | Side effects are not applied twice |
| Interleaved events from another aggregate | Sequence of the aggregate under test is unaffected |
| Listener failure | Next event is not emitted if the business step failed |
| Source transaction rollback | Post-commit events do not appear |
| Late-arriving event | Does not regress state or overwrite newer results |
| Parallel branches | Each branch satisfies its own condition; no unnecessary global order enforced |

For missing events, specify whether the listener should retry, stay pending, emit a warning, or transition to a state needing intervention. Avoid tests that merely assert the final event is absent without confirming the cause and intermediate state.

## 11. Verifying transaction phase and post-commit sequences

When an input event is published inside a business transaction and the listener uses `@TransactionalEventListener(phase = AFTER_COMMIT)` or `@ApplicationModuleListener`, the downstream sequence should begin only after the source transaction commits per configured semantics.

Two critical cases:

- **Commit:** producer emits `OrderPlaced`, transaction commits, listener processes and publishes `InventoryReserved`.
- **Rollback:** source transaction rolls back, post-commit listener does not execute the next step; downstream events never appear.

Tests need real commits when verifying `AFTER_COMMIT` listeners. A test method annotated with `@Transactional` that defaults to rolling back at test end can prevent the listener from ever being called. Structure tests to invoke transactional services from outside a test transaction or control commit/rollback explicitly.

If a listener needs to write to the database after commit, it requires its own processing transaction. When testing sequences, wait for the listener's transaction to finish before reading state or expecting the next event.

## 12. Testing asynchronous listeners and parallel branches

For listeners running on an executor, start or completion order across independent listeners is not guaranteed by publish order alone. A single event may trigger multiple listeners, each with different processing latencies.

Example:

```mermaid
flowchart TD
    A[OrderPlaced] --> B[Inventory branch]
    A --> C[Notification branch]
    B --> D[InventoryReserved]
    C --> E[CustomerNotified]
    D --> F[Continue fulfillment]
```

If `InventoryReserved` and `CustomerNotified` do not depend on each other, the test should confirm both appear within the timeout, without asserting which branch finishes first. You can use two `Scenario` expectations or wait on both branches' states, each filtered by the same order ID.

If a step may run only after both branches finish, model an explicit convergence condition, such as a process manager or an aggregated `OrderReadyForFulfillment` event. Sequence tests then verify that the convergence event is published only after both conditions are met.

Do not use a global event list to enforce an ordering across independent asynchronous listeners. Test the true causal relationships of the workflow.

## 13. Verifying processing order, not just publish order

If business requirements dictate that listener A must finish before listener B starts, event recording alone is insufficient. You must observe the processing lifecycle.

One approach is using a probe in tests to record start/completion milestones:

```java
final class ProcessingProbe {

    private final List<String> steps = new CopyOnWriteArrayList<>();

    void started(String step) {
        steps.add(step + ":started");
    }

    void completed(String step) {
        steps.add(step + ":completed");
    }

    List<String> snapshot() {
        return List.copyOf(steps);
    }
}
```

Test listeners can record:

```java
probe.started("inventory");
inventory.reserve(orderId);
probe.completed("inventory");
events.publishEvent(new InventoryReserved(...));
```

In tests, probes must be thread-safe and purely observational; never let test instrumentation alter production logic. A probe can be replaced by an audit record or domain state if processing order is a requirement that the real system must trace.

When listeners are asynchronous, `CopyOnWriteArrayList` only protects list reads and writes; it does not create an ordering relationship across threads. Tests must wait for the necessary milestones and assert only the ordering actually guaranteed by the architecture.

## 14. Event sequences with brokers and partitions

When externalizing events to Kafka or AMQP, ordering also depends on broker semantics:

- Kafka guarantees ordering within a single partition; events for the same aggregate typically need the same partition key if per-aggregate ordering matters.
- An AMQP queue preserves FIFO delivery order within the queue, yet multiple consumers, requeues, retries, and prefetching can make processing completion order differ from enqueue order.
- Multiple queues receiving the same event via an exchange have no global completion ordering across consumers.

With Kafka, sequence tests should verify that events for the same aggregate route to the same partition when partition ordering is required. Do not compare offsets across partitions as a global sequence.

With RabbitMQ, if strict processing order is required for a queue, account for consumer concurrency, prefetch counts, acknowledgements, and retry/requeue settings. When multiple consumers process concurrently, the second message may finish before the first even though it was fetched later.

In integration tests, use a real broker or Testcontainers when verifying partition/routing/ack semantics. Publisher unit tests cannot prove the broker preserves ordering.

## 15. Testing duplicates and sequence versions

An event sequence can see redeliveries due to retries. Tests must confirm duplicates do not advance the sequence wrongly or trigger downstream events multiple times.

Example of a version-checking projector:

```java
@Transactional
public void apply(InventoryReserved event) {
    long current = checkpoints.current("order", event.orderId());

    if (event.sequence() <= current) {
        return; // stale or duplicate event
    }

    if (event.sequence() != current + 1) {
        throw new EventSequenceGapException(
                event.orderId(), current + 1, event.sequence()
        );
    }

    projection.apply(event);
    checkpoints.advance("order", event.orderId(), event.sequence());
}
```

The example assumes a contiguous sequence within an aggregate's stream. In production, projection updates and checkpoint updates must share the same transaction; checkpoint reads/writes must be protected against concurrency via locks, optimistic versioning, or appropriate unique constraints.

Tests should deliver event sequences `1`, `2`, then redeliver `2` and confirm the projection does not change again. Next, send `4` while the checkpoint is at `2` and verify the system does not skip sequence `3` when contiguous delivery is required.

## 16. Managing timeouts and avoiding flaky tests

Asynchronous sequence tests require finite timeouts and explicit wait conditions. Never use fixed sleeps because listener execution time varies by machine, load, and CI environment.

Guidelines:

- Wait for the final event sharing the aggregate/correlation ID.
- Read the event recorder or projection state only after the final event arrives.
- Give each test unique IDs so tests never pick up events from other tests.
- Keep timeouts aligned with reasonable test execution times without masking hung listeners.
- Clean up data after listeners finish.
- When testing parallel branches, wait for completion conditions across every branch.

Example with Awaitility:

```java
await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
                assertThat(repository.findByOrderId(orderId))
                        .hasValueSatisfying(order ->
                                assertThat(order.status())
                                        .isEqualTo(OrderStatus.READY_FOR_SHIPMENT)
                        )
        );
```

Awaitility fits when final state provides clear proof. When you need to verify specific events were emitted, `Scenario` or `ApplicationEvents` is more appropriate. Both can be combined if a workflow requires verifying both event sequence and persisted state.

## 17. Common pitfalls when verifying event sequences

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming publish order equals processing completion order | False test conclusions with async listeners | Distinguish publish/start/complete |
| Waiting only for the final event without checking intermediate steps | Out-of-order or extra events may go unnoticed | Combine Scenario with event recording |
| Comparing a global sequence across multiple aggregates | Valid interleaved events are flagged as failures | Filter by aggregate ID or partition |
| Using `containsExactlyInAnyOrder` when order matters | Test passes even when sequence is wrong | Use `containsSubsequence` or `containsExactly` |
| Using `Thread.sleep()` | Slow and flaky tests | Wait conditionally with a timeout |
| Failing to filter by correlation ID | Events from another workflow make tests pass falsely | Attach and filter by correlation ID |
| Asserting ordering across parallel branches | Test enforces an ordering not guaranteed by the architecture | Test partial orders and convergence conditions |
| Omitting rollback tests | Downstream events may appear despite failed source transactions | Test real commits and rollbacks |
| Failing to test duplicates/version gaps | Retries or late events corrupt state | Test idempotency and sequence checkpoints |
| Using ApplicationEvents to prove listener completion | Event was published but side effects may still be uncommitted | Verify persisted state or a processing probe |

## 18. Workflow for verifying event sequences

When testing a Spring Modulith workflow involving multiple events, proceed in order:

1. Map out the business chain and distinguish mandatory sequential steps from independent branches.
2. Identify the required event types, aggregate ID, event ID, correlation ID, and sequence/version.
3. Determine whether listeners are synchronous, after-commit, or asynchronous.
4. Use `@ApplicationModuleTest` to bootstrap the module or required module scope.
5. Use `Scenario` to publish the input event and wait for meaningful resulting events.
6. Use `@RecordApplicationEvents`/`ApplicationEvents` to inspect which events were published and their relative or exact order.
7. Filter events by aggregate/correlation ID to avoid mixing concurrent workflows.
8. Verify persisted state or a processing probe when listener completion order must be proven.
9. Add tests for missing events, extra events, duplicates, sequence gaps, rollbacks, and parallel branches.
10. For brokers, test partition/routing/ack semantics in dedicated integration tests.
11. Use finite timeouts, isolated test data, and wait for listeners to finish before cleanup.

Verifying event sequences confirms that modules collaborate according to business causality. When tests distinguish publish order from processing order, filter by aggregate/correlation, combine `Scenario` with event recording, and cover duplicates, rollbacks, and concurrency, teams catch missing or out-of-order events early without imposing guarantees that an asynchronous architecture does not provide.
