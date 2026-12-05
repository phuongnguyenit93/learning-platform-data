# Testing Multiple Listeners

## Why test multiple listeners receiving the same event?

In Spring Modulith, a single application event can have multiple listeners registered to receive it. For example, when Orders publishes OrderConfirmed, independent listeners may update a read model, create a shipment request, record information for Billing, and create a customer notification.

A single publishEvent call only proves that the application published the event. It does not prove that every listener was invoked, every side effect committed, or every publication completed. This is especially important when listeners run asynchronously or after transaction commit.

Testing multiple listeners must verify three layers of behavior:

1. The event is published once with the expected data and identifier.
2. Each appropriate listener receives the event and executes its own responsibility.
3. Failures, retries, ordering, and transactions of one listener do not corrupt the outcome of other listeners according to the designed semantics.

~~~mermaid
flowchart TD
    P[Orders publishes OrderConfirmed] --> R[Event dispatch]
    R --> L1[Order summary listener]
    R --> L2[Fulfillment listener]
    R --> L3[Billing listener]
    R --> L4[Notification listener]
    L1 --> D1[(Read model)]
    L2 --> D2[(Shipment request)]
    L3 --> D3[(Billing record)]
    L4 --> D4[(Notification outbox)]
    D1 --> V[Assertions per listener]
    D2 --> V
    D3 --> V
    D4 --> V
~~~

Each listener can have its own transaction, processing time, and error policy. Therefore, tests should observe the outcome of each branch instead of only checking the total number of emitted events.

## Distinguishing publish, dispatch, and listener completion

The following milestones are not equivalent:

| Milestone | What has been verified |
|---|---|
| Event published | The publisher submitted the event to the application event mechanism |
| Listener invoked | A listener has started executing |
| Listener completed | The listener logic has finished |
| Listener transaction committed | The listener's data changes have committed |
| Publication completed | The registry recorded the listener's publication as completed per its implementation |
| Downstream action completed | An external system has performed the follow-up action, if any |

With synchronous listeners, the publish call usually runs on the same thread and waits for the listener to finish. With asynchronous listeners, publish may return before the listener starts or finishes.

If a listener uses @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT), it is processed only after the transaction that published the event commits successfully. If the transaction rolls back, the listener is not called under that phase.

Spring Modulith's @ApplicationModuleListener is a convenient choice for listeners running asynchronously after commit and in their own transaction according to the framework's semantics. When using this annotation, tests must wait for side effects to commit before asserting.

Do not use the return of publishEvent as the sole condition to conclude that all listeners have completed.

## Understanding how multiple listeners are executed

One event can be received by multiple listeners, yet execution depends on configuration:

- Default synchronous listeners can run sequentially on the publishing thread.
- @Order can specify invocation order for ordered synchronous listeners.
- Asynchronous listeners are dispatched via an executor and may run concurrently.
- For asynchronous listeners, start or completion order must not be assumed without a dedicated serialization mechanism.
- Transactional listeners can commit or roll back independently of the publisher's transaction and other listeners' transactions.

If ordering between listeners is a business requirement, model that dependency as an explicit workflow or event chain. Do not rely on accidental thread scheduler ordering.

For example, if Notification should only be sent after Fulfillment successfully creates a shipment, have Fulfillment emit ShipmentPrepared and have Notification listen to that new event. This expresses causality more clearly than expecting two listeners receiving OrderConfirmed to run in a specific order on their own.

## Choosing the test scope

You do not need a single test type to verify every behavior. Splitting by responsibility keeps tests fast, stable, and easy to diagnose.

| Test level | Scope | What to verify |
|---|---|---|
| Listener unit test | Call each listener directly with sample events | Mapping and listener processing rules |
| Publisher test | Invoke the event-publishing use case | Event type, payload, and publish count |
| Module integration test | Boot the module with relevant listeners | Wiring, component scan, and module boundaries |
| Application event scenario test | Publish events through Spring Modulith test support | Event is published and follow-up events reach the right listeners |
| Async integration test | Run listeners with the test context's real executor | Final side effects of each listener |
| Persistence test | Use an appropriate test database | Transactions, rollbacks, unique constraints, and publication state |
| Broker integration test | Use a test broker when externalization is in scope | Adapter, routing, serialization, and acknowledgements |

Unit tests can verify that a listener handles an event properly, yet they do not prove Spring registered the listener in the ApplicationContext. Conversely, a full-context integration test verifies wiring but is usually slower.

Keep most mapping rules in unit tests and use a focused set of integration tests to verify fan-out, transactions, and async behavior.

## Verifying the event is published

Before checking listeners, confirm that the use case emits the right event after the business update.

With Spring Test, you can use @RecordApplicationEvents and ApplicationEvents to capture application events in tests:

~~~java
@SpringBootTest
@RecordApplicationEvents
class OrderConfirmationTests {

    @Autowired
    OrderConfirmationService confirmationService;

    @Autowired
    ApplicationEvents applicationEvents;

    @Test
    void publishesOrderConfirmed() {
        UUID orderId = UUID.randomUUID();

        confirmationService.confirm(orderId);

        assertThat(applicationEvents.stream(OrderConfirmed.class))
            .hasSize(1);
    }
}
~~~

This is an illustrative example; fixtures and data setup must match the application's test context. For after-commit events, tests must ensure the publisher transaction actually commits before expecting listeners to be invoked.

Check additional key attributes:

- Event ID is non-empty and stable.
- Aggregate ID matches the updated entity.
- Aggregate version reflects the post-change state.
- Event type and payload conform to the contract.
- No event is emitted if business validation rejects the action or the transaction rolls back.

Checking only the event count is insufficient if the payload is wrong or the event was emitted before business data became valid.

## Verifying each listener via observable outcomes

Suppose OrderConfirmed has three listeners:

- OrderSummaryProjection updates the read model table.
- ShipmentRequestListener creates a shipment request.
- BillingListener creates a billing record.

In an integration test, invoke the real use case and wait for each outcome to satisfy the expected condition:

~~~java
@SpringBootTest
class OrderConfirmedFanOutTests {

    @Autowired
    OrderConfirmationService confirmationService;

    @Autowired
    OrderSummaryRepository summaries;

    @Autowired
    ShipmentRequestRepository shipments;

    @Autowired
    BillingEntryRepository billingEntries;

    @Test
    void updatesAllRegisteredReadAndBusinessModels() {
        UUID orderId = createConfirmedTestOrder();

        confirmationService.confirm(orderId);

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() -> {
            assertThat(summaries.findByOrderId(orderId))
                .isPresent();

            assertThat(shipments.existsByOrderId(orderId))
                .isTrue();

            assertThat(billingEntries.existsByOrderId(orderId))
                .isTrue();
        });
    }
}
~~~

await().untilAsserted(...) illustrates using Awaitility to wait for asynchronous listeners. Tests must configure an appropriate timeout and assert final committed data.

Independent assertions reveal which listener has not completed. If you only wait for any single listener or only inspect one table, the test may pass while the remaining listeners have not run.

Prefer asserting business outcomes or persistence state rather than only verifying a mock was called. Mock interactions are useful in unit tests, whereas integration tests need to confirm real wiring and transactions.

## Using Spring Modulith's Scenario API

Spring Modulith provides test support for testing application event flows in a behavior-driven way. With @ApplicationModuleTest, you can inject Scenario, publish an event, and wait for a subsequent event to arrive.

Example:

~~~java
@ApplicationModuleTest
class OrderEventScenarioTests {

    @Autowired
    Scenario scenario;

    @Test
    void publishesFollowUpEvent() {
        OrderConfirmed event = new OrderConfirmed(
            UUID.randomUUID(),
            UUID.randomUUID()
        );

        scenario.publish(event)
            .andWaitForEventOfType(ShipmentPrepared.class)
            .toArriveAndVerify(shipmentPrepared ->
                assertThat(shipmentPrepared.orderId())
                    .isEqualTo(event.orderId())
            );
    }
}
~~~

This example verifies that a follow-up event is published in the module flow. When multiple independent listeners exist, verify the outcome of each listener with additional assertions or by awaiting each corresponding event or outcome.

The Scenario API is well suited for testing event chains and asynchronous flows without managing sleeps manually. Checking database side effects still requires corresponding repository or state assertions.

Package names, module test configuration, and exact APIs must match the Spring Modulith version in use.

## Verifying multiple listeners receive the same event

A good fan-out test should verify all branches. You can design fixtures so each listener produces an outcome queryable by the same aggregate ID or event ID.

Example table of expected outcomes:

| Listener | Side effect | Assertion |
|---|---|---|
| OrderSummaryProjection | Upsert order summary | Exactly one summary exists with expected version |
| ShipmentRequestListener | Create shipment request | Request exists for the order ID with right initial status |
| BillingListener | Create billing entry | Entry exists with accurate amount and currency |
| NotificationListener | Write notification outbox | Notification exists with right recipient and template |

For each listener, verify both important data fields and record counts. A listener could be invoked twice and create two separate records; checking only exists would miss the duplicate.

If multiple listeners write to the same database, you can query those tables within the same integration test. If they write to separate databases or independent systems, use test fixtures or observation APIs appropriate for each system. Do not access another module's internal repository just for test convenience.

## Testing transactions and after-commit behavior

For events published inside a transaction, cover two basic cases:

**Transaction commit**

- Write model data is committed.
- After-commit listeners become eligible to run.
- Listener side effects commit in their own transaction if the listener is configured as transactional.
- Corresponding publications are marked complete when listeners succeed according to the registry implementation.

**Transaction rollback**

- Write model data is not committed.
- After-commit listeners do not process events from the rolled-back transaction.
- No read model or downstream side effects appear for uncommitted changes.

A rollback test needs to open a real transaction, publish the event, and actively roll back. Do not merely mock a repository to throw an exception, as that does not prove transactional events and listeners coordinate properly.

Watch out for @Transactional on test classes: Spring Test normally rolls back the transaction at the end of the test. After-commit listeners will not run if the transaction never commits. Use non-transactional tests or commit explicitly using the appropriate test transaction mechanism.

## Testing failure in one listener

Multiple listeners may handle the same event, yet there is no single atomic transaction spanning every listener and every side effect. When one listener fails, the outcome of other listeners depends on how dispatch, executors, and transactions are configured.

Cases to verify:

| Scenario | What to verify |
|---|---|
| Listener A succeeds, B fails | A retains committed results; B remains recoverable according to policy |
| Listener A fails, B succeeds | Do not assume B rolls back with A if they run independently |
| Synchronous listener throws exception | Verify exception propagation and whether subsequent listeners run per multicaster config |
| Asynchronous listener throws exception | Error is recorded, not swallowed in the executor |
| Listener transaction rolls back | That listener's side effects do not persist after rollback |
| Listener retry | That listener's effects are not duplicated |

Do not assume a failing listener will never affect other listeners. For synchronous listeners, an exception can propagate back to the publisher and affect subsequent dispatch. For asynchronous listeners, each listener can run independently, yet the executor and error handler still determine how errors are handled.

If you need to guarantee that every listener is attempted independently, configure and test those semantics explicitly.

## Testing the Event Publication Registry

The Spring Modulith Event Publication Registry tracks publications for managed transactional listeners. When an event has multiple listeners managed by the registry, each listener has its own publication lifecycle.

Therefore, tests should verify:

- The event creates publications for the right tracked listeners.
- Succeeding listeners are recorded as completed.
- Failing listeners are not mistakenly marked completed.
- Incomplete publications can be recovered according to persistence and resubmission configuration.
- Completing one listener does not erase the state of another listener.

Do not assert by hard-coding internal registry table names or schemas if they are not part of the implementation's public contract. Prefer management/observation APIs supported by the version in use, or verify behavior through listeners and persistence outcomes.

The registry is not an infinite event store. Completed publications may be purged according to retention policy; tests should not assume every historical publication remains forever.

## Testing retries and idempotency per listener

When a listener fails, publications may be resubmitted according to configuration. Because a listener may receive the same event again, idempotency must be tested individually for each consumer.

Examples:

- Projection listeners use aggregate version to avoid overwriting a newer snapshot with an older event.
- Shipment listeners use event ID or order ID as an idempotency key to avoid creating duplicate shipment requests.
- Notification listeners write to an outbox with an appropriate unique key so the same notification is not sent twice.

Tests should simulate:
1. The listener fails on the first attempt.
2. The publication remains in an incomplete state.
3. The listener is retried after the transient error is resolved.
4. The final side effect appears only once.
5. Other listeners that already succeeded are not re-executed outside their policy.

If retrying the whole event causes multiple listeners to be called again, already-succeeded listeners must also be idempotent. Do not rely on an assumption that the registry will only retry the failing listener unless the implementation and configuration guarantee it.

## Testing ordering and concurrency

Multiple asynchronous listeners may complete in different orders. Tests should not assert temporal ordering unless the business contract specifies ordering.

If listeners are expected to run in parallel, verify:
- All final side effects eventually appear.
- No race conditions occur when updating the same aggregate or shared record.
- Unique constraints and optimistic locking work properly.
- No deadlocks or connection pool exhaustion occur under expected concurrency.

If listeners require ordering:
- Express dependencies through an event chain or workflow.
- Use aggregate version/sequence to detect out-of-order events.
- Serialize by aggregate when needed.
- Do not rely solely on @Order when listeners execute asynchronously.

A concurrency test should use barriers, latches, or controlled synchronization primitives to create contention. Avoid using sleep in hopes that two listeners will run concurrently.

## Verifying listeners are registered in the right module

A listener might not be invoked because the bean is missing from the ApplicationContext, component scanning is misconfigured, or module dependencies disallow access to a needed component.

Module tests should verify:
- The listener bean is discovered in the expected module.
- The event type matches the listener method.
- Module dependencies are declared properly within boundaries.
- No duplicate listeners exist due to duplicated component scanning or configuration.
- The listener does not depend directly on internal repositories of another module.

With Spring Modulith, @ApplicationModuleTest helps test modules within an appropriate scope. You can add module structure tests using Spring Modulith's testing tools to detect invalid dependencies.

Do not merely assert that the bean exists; publish the event and verify listener behavior to prove the wiring works.

## Isolating tests and avoiding flakiness

Tests with multiple listeners easily become flaky if asynchronous listeners keep running after a test exits or if data is shared across tests.

Recommendations:
- Use isolated databases/schemas or clean up data per test.
- Generate distinct aggregate IDs and event IDs for each test.
- Wait for final conditions using Awaitility or the Scenario API with a bounded timeout.
- Set timeouts generous enough for CI environments yet short enough not to hide bugs.
- Do not use fixed Thread.sleep calls.
- Do not share a static counter across parallel tests.
- Clean up executors and test resources aligned with context lifecycles.
- Avoid running multiple tests that write to the same fixed aggregate ID.

If using @DirtiesContext, use it only when necessary because it increases test suite execution time. Prefer isolated data and intentional cleanup.

## Testing externalized events and brokers

If one of the listeners is an externalization adapter sending events to Kafka or RabbitMQ, testing internal listeners does not prove messages reach the broker.

Split tests by layer:

- Test the publisher and event contract.
- Test externalization mapping: target, routing key, payload, and headers.
- Test producer acknowledgements with a test broker.
- Test consumers receiving messages and applying side effects.
- Test duplicates, retries, and dead-letter handling per broker configuration.

A broker test can verify that an event was sent to the right destination. If multiple independent consumer groups must receive the same event, test each group or corresponding subscription; a single competing queue does not prove every independent consumer receives the message.

Do not mock the entire broker in a single test and conclude that end-to-end fan-out works.

## Suggested test matrix

You can use the following matrix to avoid missing branches:

| Scenario | Listener A | Listener B | Listener C | Outcome to verify |
|---|---|---|---|---|
| Valid event | Succeeds | Succeeds | Succeeds | All three side effects are accurate |
| A transient failure | Retries | Succeeds | Succeeds | B/C are not lost; A recovers |
| B data error | Succeeds | Quarantine/failure | Succeeds | B is not falsely marked succeeded |
| Publisher rollback | Does not run | Does not run | Does not run | No side effects |
| Duplicate event delivery | Deduplicate | Deduplicate | Deduplicate | Effects are not duplicated |
| Two listeners run concurrently | Succeeds | Succeeds | Not applicable | No races or deadlocks |
| One listener is slow | Slow | Succeeds | Succeeds | Test waits on right conditions, independent of order |

Adjust the matrix according to the actual number of listeners and semantics. Not every application needs to test every failure combination; prioritize listeners with critical business effects or separate persistence.

## Workflow for writing multi-listener tests

When adding a new listener for an event, follow this sequence:

1. List all listeners expected to receive the event and the module owning each listener.
2. Specify whether each listener is synchronous, after-commit, or asynchronous.
3. Identify each listener's side effects and transaction boundaries.
4. Write unit tests for mapping and business rules of each listener.
5. Write integration tests confirming the event is published with the right payload.
6. Wait for and assert each listener's side effects using independent conditions.
7. Test publisher rollback and listener failures.
8. Test retries, duplicates, and idempotency.
9. Test ordering/concurrency if required by business rules.
10. If externalized, add broker integration tests for each consumer group that must receive the event.

A solid multi-listener test suite proves that events cross the right boundaries, each listener fulfills its own responsibility, and failures are handled per defined policy. When tests rely on committed side effects, bounded asynchronous waits, and avoid uncontracted ordering assumptions, the suite stays reliable as the number of listeners grows.

## References

- Spring Modulith Reference — Application Events: https://docs.spring.io/spring-modulith/reference/events.html
- Spring Modulith Reference — Testing Application Modules: https://docs.spring.io/spring-modulith/reference/testing.html
- Spring Framework Reference — Application Events and Listeners: https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html
- Spring Framework Reference — Transaction-bound Events: https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html
- Awaitility — Usage: https://github.com/awaitility/awaitility/wiki/Usage
