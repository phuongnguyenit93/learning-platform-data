# Testing Listeners in Spring Modulith

A listener is where an application event is turned into a business action: updating a read model, reserving inventory, creating an invoice, or starting a follow-up workflow. A listener can run synchronously, after transaction commit, or asynchronously; it can also be redelivered when processing fails. Therefore, testing listeners must verify both business logic and execution timing, module boundaries, and how the system responds when failures occur.

In the `SPRING_MODULITH_APPLICATION_EVENTS` module, publishers and listeners communicate through application events to reduce direct coupling between modules. Spring Modulith adds `@ApplicationModuleListener`, `@ApplicationModuleTest`, and the `Scenario` API to test communication across module boundaries. A good test suite must prove that the listener receives the right event, produces the right changes, does not run in the wrong transaction phase, and can recover safely when an event is redelivered.

## 1. Identify the behavior to test

Before writing tests, describe the observable behavior from a business perspective. For example, when an order completes, the inventory module receives `OrderCompleted` and confirms that stock has been reserved. Tests must prove that inventory results change appropriately according to the event, while not mutating order data belonging to another module.

A listener typically has several aspects to verify:

- **Event contract:** the listener receives the right event type and interprets data fields accurately.
- **Business effect:** data or state owned by the listener is updated accurately.
- **Transaction phase:** the listener runs only at the expected time, for example after commit.
- **Module boundary:** the listener is discovered and operates within the expected module scope.
- **Failure behavior:** errors are propagated properly so transactions or publications are handled appropriately.
- **Idempotency:** redelivering the same event does not cause unintended side effects.
- **Asynchronous behavior:** tests wait for completion conditions instead of assuming the listener finished immediately after publishing.
- **Observability:** errors and processing outcomes carry enough information for investigation without exposing sensitive data.

Not every test needs to check all aspects. Unit tests focus on listener logic; module integration tests focus on communication between components; database/broker tests focus on transactions and storage infrastructure.

## 2. Choose the right testing level

Listener tests can be divided into the following layers:

| Level | Scope | Objective |
| --- | --- | --- |
| Unit test | Listener or event-handling service with mocked dependencies | Verify mapping, business branches, and input data |
| Spring integration test | Real application context, publisher, and listener | Verify event dispatch and listener invocation |
| Module integration test | One Spring Modulith module with required dependencies | Verify communication and module boundaries |
| Transaction test | Source transaction, listener phase, and processing transaction | Verify commit/rollback affects the listener properly |
| Persistence test | Real Event Publication Registry and repositories | Verify publications are stored, completed, or left incomplete properly |
| Broker integration test | Adapter, broker, and consumer | Verify messages are forwarded, received, and acknowledged per configuration |

Start at the smallest level capable of proving the behavior, then add integration tests for guarantees that depend on Spring, databases, or brokers. A unit test calling the listener method directly does not prove that annotations were registered by Spring or that the transaction phase works properly.

## 3. Unit testing listener logic

A listener should be thin: receive the event, check required data, and delegate work to a service that owns the business logic. Then unit tests can call the listener directly and verify that the service receives the right information.

Example event:

```java
public record OrderCompleted(
        UUID eventId,
        UUID orderId,
        Instant completedAt
) {}
```

Inventory module listener:

```java
@Component
class InventoryOnOrderCompleted {

    private final InventoryService inventory;

    InventoryOnOrderCompleted(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        inventory.confirmOrder(event.orderId());
    }
}
```

Unit tests can use Mockito:

```java
@ExtendWith(MockitoExtension.class)
class InventoryOnOrderCompletedTests {

    @Mock
    InventoryService inventory;

    @InjectMocks
    InventoryOnOrderCompleted listener;

    @Test
    void confirmsInventoryForCompletedOrder() {
        UUID orderId = UUID.randomUUID();
        OrderCompleted event = new OrderCompleted(
                UUID.randomUUID(), orderId, Instant.now()
        );

        listener.on(event);

        verify(inventory).confirmOrder(orderId);
        verifyNoMoreInteractions(inventory);
    }
}
```

This test verifies that the listener passes the right `orderId` to the service. It does not boot a Spring context and does not execute `@ApplicationModuleListener` semantics; that part must be tested at the integration level.

### Verifying data and business branches

If a listener contains data transformation logic, verify the key fields rather than merely confirming a method was called. For example, when an event contains multiple line items, tests should verify that the exact product codes, quantities, currency units, and business identifiers are passed to the service.

If the listener only forwards events, avoid putting too much logic inside the listener. Complex business rules should live in a service that can be tested independently.

## 4. Testing event dispatch in a Spring context

Unit tests do not confirm that Spring discovered the listener. An integration test can create an application context, publish an event via `ApplicationEventPublisher`, and verify that the listener creates real changes in a repository.

Example test structure:

```java
@SpringBootTest
class InventoryEventIntegrationTests {

    @Autowired
    ApplicationEventPublisher events;

    @Autowired
    InventoryRepository inventory;

    @Test
    void updatesInventoryWhenOrderCompleted() {
        UUID orderId = UUID.randomUUID();
        inventory.save(InventoryReservation.forOrder(orderId));

        events.publishEvent(new OrderCompleted(
                UUID.randomUUID(), orderId, Instant.now()
        ));

        // Only suitable if the listener processes synchronously in the same test flow.
        assertThat(inventory.findReservation(orderId).orElseThrow())
                .isConfirmed();
    }
}
```

This is an example for a synchronous listener. If the listener uses `@ApplicationModuleListener` or an asynchronous executor, do not read the repository immediately after `publishEvent()` and assume the work has finished. Wait for an observable condition or use Spring Modulith's test support.

For database-backed tests, create initial data explicitly and clean up after the test. Avoid depending on test execution order or leftover data from other tests.

## 5. Using `@ApplicationModuleTest` to test module boundaries

Spring Modulith provides `@ApplicationModuleTest` to create a test context focused on a single application module. This is useful when you want to test a listener belonging to the inventory module without booting the entire application and every unrelated module.

Example:

```java
@ApplicationModuleTest
class InventoryModuleEventTests {

    @Autowired
    ApplicationEventPublisher events;

    @Autowired
    InventoryRepository inventory;

    @Test
    void handlesOrderCompletedEvent() {
        UUID orderId = UUID.randomUUID();
        inventory.save(InventoryReservation.forOrder(orderId));

        events.publishEvent(new OrderCompleted(
                UUID.randomUUID(), orderId, Instant.now()
        ));

        // Verify state using an appropriate synchronous or await mechanism.
    }
}
```

`@ApplicationModuleTest` helps test a module within Spring Modulith's architectural boundaries. Depending on bootstrap configuration and module dependencies, tests may need to import extra beans or replace an out-of-module dependency with a test double. Do not expand the context to the entire application just to get a listener test running if doing so masks unwanted module dependencies.

## 6. Using `Scenario` to test event flows

Spring Modulith provides `Scenario` as a test API to describe publishing an event and waiting for another event to be emitted. This is useful when testing interactions between publishers and listeners without manually managing latches or calling `Thread.sleep()`.

Illustrative example:

```java
@ApplicationModuleTest
class OrderCompletionScenarioTests {

    @Test
    void publishesInventoryConfirmedAfterOrderCompletion(
            Scenario scenario
    ) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderCompleted(
                        UUID.randomUUID(), orderId, Instant.now()))
                .andWaitForEventOfType(InventoryConfirmed.class)
                .matching(event -> event.orderId().equals(orderId))
                .toArrive();
    }
}
```

This example demonstrates scenario-based testing: publish an input event, wait for a resulting event, and filter by business data. The resulting event type `InventoryConfirmed` must actually be emitted by the application if that is part of the flow contract. Exact `Scenario` syntax and how the test API is injected must match the Spring Modulith version in your project.

If the listener only updates the database and does not emit a follow-up event, inspect repository state using a bounded-timeout await mechanism or an explicit test signal. Do not add production events solely to satisfy a test if the business flow does not need that event.

## 7. Testing listeners that run after commit

With `@TransactionalEventListener`, the listener is typically invoked in the configured transaction phase, commonly `AFTER_COMMIT`. The goal is to react only to committed business changes. Tests must prove that the event was published inside a transaction and that the listener runs only after the transaction finishes successfully.

Scenarios to test:

- Transaction commits: the listener is invoked after commit.
- Transaction rolls back: an `AFTER_COMMIT` listener performs no action.
- No active transaction: behavior follows `fallbackExecution`; by default, transaction-bound listeners are not invoked without a suitable transaction.
- Listener needs to write to the database: a dedicated processing transaction is opened as designed.

Rollback tests can use a Spring-managed test transaction and actively terminate it in the manner supported by the test framework. Note that many `@Transactional` tests roll back by default at the end of the method; without an actual commit, `AFTER_COMMIT` listeners will not run. A test that simply publishes an event inside a test transaction and checks whether the listener ran may be based on a false assumption.

One way to structure this is to call the transactional business service from a test without an outer transaction, so the service's transaction commits before assertions run. If a test needs manual commit/rollback control, use the test transaction API and verify the exact point at which the transaction ends.

### After-commit listeners with their own transactions

Once the source transaction commits, the listener no longer participates in that transaction. If the listener needs to update the database, design a separate processing transaction, for example by having the service invoked by the listener annotated with `@Transactional`. Tests must verify that the listener's changes commit or roll back independently as required.

## 8. Testing asynchronous listeners

Asynchronous listeners may run on a different thread after the publisher returns. As a result, immediate assertions easily cause flaky tests.

Do not write:

```java
events.publishEvent(event);
Thread.sleep(500);
assertThat(repository.findById(id)).isPresent();
```

A fixed wait does not guarantee the listener has executed; on a slow machine the test can still fail, while on a fast machine it wastes time.

Instead, wait for a meaningful condition with a bounded timeout:

```java
await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
                assertThat(repository.findById(id))
                        .isPresent()
        );
```

This example uses Awaitility; declare the corresponding test dependency. You can use Spring Modulith's `Scenario` when testing event flows. The timeout should be sufficient for CI environments but not so long that it hides hung listeners.

### Avoiding shared-executor races in tests

If multiple tests share a common executor or queue, one listener may process another test's event. Use distinct identifiers per test, clean up data properly, and wait on conditions tied to a specific ID. Do not merely wait for a global counter to increment, because another event could make the assertion pass.

## 9. Testing failing listeners and incomplete publications

Listeners can throw exceptions when the database is unavailable, dependencies time out, or payloads are invalid. With the Event Publication Registry, verify that incomplete publications are retained per configuration and can be observed and recovered.

An integration test scenario can:

1. Use the persistent Event Publication Registry matching the application.
2. Configure the test listener to fail based on a flag or mocked dependency.
3. Publish the event inside an appropriate transaction.
4. Verify that the listener fails and the publication remains incomplete.
5. Clear the failure condition in the test.
6. Resubmit the publication via the API supported by your Spring Modulith version.
7. Verify that the listener completes and the publication is marked completed.

Do not merely assert that an exception was thrown and conclude the registry works properly. Verify publication state in the repository/API as well as the business outcome after recovery.

`IncompleteEventPublications` is the right abstraction for working with incomplete publications. The exact way to list or resubmit them depends on the specific version's API; use public APIs rather than modifying registry tables with SQL in tests or production.

## 10. Testing idempotency and duplicate event delivery

A listener can complete its business changes yet the process stops before the registry records the publication as completed. When the publication is redelivered, the listener must avoid creating duplicate side effects.

Key tests:

- Publish the same event twice and verify that the business change is applied only once.
- Deliver two events with the same `businessOperationId` but different `eventId` values if business rules require a single logical action.
- Process the same event concurrently across two instances or two threads and verify that unique constraints protect the data.
- Force the listener to fail before commit and then retry, verifying that transaction rollback leaves no trace of partial processing.
- Simulate a failure after an external side effect and before completion is recorded; verify that provider idempotency keys or reconciliation processes prevent duplicate effects.

Assertions should check final business state, record counts, and total amounts. Merely verifying a method was called once in Mockito does not prove the database has unique constraints or handles concurrency safely.

## 11. Testing listeners across multiple modules

One module can publish an event that multiple other modules listen to. When testing, verify that each listener is responsible for its own behavior and that the publisher does not need to know the list of consumers.

For example, `OrderCompleted` may be received by:

- The inventory module to confirm the reservation.
- The billing module to generate an invoice.
- The notification module to schedule sending customer information.

Do not write one giant test that boots the entire application and checks every side effect in a single assertion. Write separate tests per listener module, then add a few end-to-end tests for critical business flows.

With `@ApplicationModuleTest`, each module test focuses on the module owning the listener and its allowed dependencies. Module architecture tests can be added to ensure dependencies between modules do not expand unexpectedly.

## 12. Testing externalized events and broker consumers

If a listener or adapter forwards events to Kafka/RabbitMQ, separate application listener tests from broker tests. Unit tests should not require a running broker; broker integration tests should verify the exact guarantees of the adapter.

Scenarios to test:

| Scenario | What to verify |
| --- | --- |
| Event is externalized | The right exchange/topic and routing key are used |
| Serialization | The consumer reads the payload according to the published schema |
| Broker unavailable | The publication is not mistakenly marked complete when sending fails |
| Acknowledgement timeout | The system tolerates redelivery and the consumer is idempotent |
| Consumer succeeds | Offset/acknowledgement is committed only in the chosen transaction order |
| Consumer throws exception | Retry/DLQ policy operates as configured |
| Invalid message | Quarantined or dead-lettered according to policy |

Use Testcontainers to run an isolated broker in integration tests. Add broker tests only when the test needs to verify protocol, topology, or the real adapter; do not spin up a broker container for every listener unit test.

## 13. Testing security and event data

Listeners receive data from event contracts and may write it to read models, logs, or external API calls. Tests must verify that listeners do not accidentally expose sensitive data or trust unverified metadata.

Appropriate checks include:

- Event DTOs only contain fields the listener is authorized to receive.
- Logs do not record full payloads or unnecessary personal information.
- Consumers enforce tenant/resource authorization when events are data-scoped.
- Invalid events or those missing required fields are handled according to error policy.
- Correlation IDs and event IDs are not used in place of authentication credentials.
- Listeners do not call services in other modules through internal access paths that violate published boundaries.

These checks should rely on actual application contracts and permissions rather than merely asserting literal strings in a sample log.

## 14. Managing test data and test isolation

Event listeners are often invoked asynchronously or after commit, so they may continue running after a test finishes if the test does not wait. This leaks data across tests and causes hard-to-reproduce failures.

To keep tests stable:

- Use a unique UUID or business key for each test.
- Wait for listeners to complete before the test exits.
- Clean up test-created data in alignment with transactions and lifecycles.
- Do not share a single queue or static counter without resetting it safely.
- Configure executors and timeouts appropriately for CI environments.
- Do not rely on test execution order.
- With brokers, use separate queues/topics or consumer groups per test suite when isolation is needed.

If a listener uses `AFTER_COMMIT`, check whether the test actually commits its transaction. If the listener runs asynchronously, wait for completion state using an appropriate API rather than relying on fixed sleep durations.

## 15. Testing failures and resilience

A reliable listener needs clear behavior when dependencies fail or the process is interrupted. Scenarios may include:

1. Repository throws an error before data changes commit.
2. External dependency times out.
3. Listener stops after a side effect occurred but before the publication is marked completed.
4. Publication is resubmitted after an application restart.
5. A poison event fails repeatedly while other events still need to make progress.
6. Multiple events for the same aggregate arrive concurrently or out of order.

Tests must verify transaction rollback, incomplete publications, idempotency, and final state. For external side effects, use a fake server or sandbox that can simulate a timeout after receiving the request; this is a critical scenario for testing idempotency keys.

Do not test resilience merely by throwing an exception at the start of the listener and concluding every crash window is covered. Simulate different failure points between receiving the event, mutating data, calling external systems, and recording completion.

## 16. Example of a layered test suite

For the `InventoryOnOrderCompleted` listener, a test suite can be organized as follows:

| Test | Level | Primary assertion |
| --- | --- | --- |
| `confirmsInventoryForCompletedOrder` | Unit | Service receives the right order ID |
| `updatesReservationWhenEventIsPublished` | Spring integration | Event dispatches to listener and reservation changes state |
| `handlesOrderCompletedWithinInventoryModule` | Module test | Inventory module receives event in the right context |
| `waitsForListenerCompletion` | Async integration | Test waits for updated state instead of sleeping |
| `doesNotHandleEventAfterSourceRollback` | Transaction integration | Rollback does not trigger after-commit listener |
| `doesNotReserveTwiceForDuplicateEvent` | Persistence integration | Redelivered event does not reserve stock twice |
| `resubmitsIncompletePublication` | Registry integration | Failed publication can be recovered |
| `handlesBrokerRedelivery` | Broker integration | Consumer handles redelivery safely and acks at the right time |

You do not have to implement every test in every module. Choose tests corresponding to how the listener actually runs and the risk level of the business action.

## 17. Common listener testing mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Calling only the listener method directly | Does not test Spring dispatch or annotations | Add integration tests |
| Asserting immediately after `publishEvent()` for async listeners | Flaky tests because listener has not finished | Await condition or use `Scenario` |
| Using fixed `Thread.sleep()` | Slow and unstable in CI | Use Awaitility or test support with timeouts |
| Testing `AFTER_COMMIT` inside an always-rollback transaction | Listener does not run as expected | Commit a real transaction in the test |
| Only verifying a mock was called | Does not prove data was committed properly | Verify repository state and transaction behavior |
| Not testing duplicate delivery | Side effects duplicate on retries | Test idempotency via event/business keys |
| Completely mocking the Event Publication Registry | Misses persistence and recovery behavior | Include integration tests with a real repository |
| Booting the whole application for every listener test | Slow tests with broad module coupling | Use `@ApplicationModuleTest` when appropriate |
| Not waiting for listener completion before cleanup | Other tests are affected by late-running events | Wait for final state before finishing |
| Only testing the happy path | Misses retry, poison event, and timeout bugs | Add failure/recovery tests based on risk |

## 18. Workflow for building listener tests

When adding a listener for an application event, follow this order:

1. Identify the listener type, transaction phase, sync/async mode, and side effects.
2. Write unit tests for mapping and business logic with mocked dependencies.
3. Write Spring integration tests to confirm the event is dispatched to the real listener.
4. Use `@ApplicationModuleTest` to test the listener within appropriate module boundaries.
5. Use `Scenario` or a bounded-timeout await mechanism for asynchronous flows.
6. Test commit, rollback, and the listener's own transaction if applicable.
7. Test duplicates, failures, incomplete publications, and resubmission with a persistent registry when recovery is required.
8. Add broker integration tests for externalization/consumers when the flow involves a broker.
9. Verify logs, sensitive data handling, access permissions, and test isolation.
10. Run appropriate tests in CI and keep timeouts short enough to detect hung listeners.

Testing listeners must prove both business behavior and how events are delivered at runtime. When combining unit tests, `@ApplicationModuleTest`, `Scenario`, transaction tests, and registry/broker integration tests as needed, the team can catch dispatch bugs, wrong commit timing, duplicate processing, and recovery failures early while keeping module boundaries clear.
