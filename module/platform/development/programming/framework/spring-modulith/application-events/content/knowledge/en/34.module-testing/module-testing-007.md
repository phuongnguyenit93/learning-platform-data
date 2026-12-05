# Testing listeners in a module

## Objectives

Application event listeners often contain critical logic: updating projections, creating follow-up tasks, synchronizing data, or orchestrating part of a business workflow. A unit test calling a listener method directly can test internal logic, yet it does not prove Spring discovered the listener, wired it into the right module, ran it at the right transaction boundary, or delivered events as the running application does.

Spring Modulith provides `@ApplicationModuleTest` to initialize a test context aligned with module boundaries. Combined with `Scenario`, a test can stimulate behavior inside the module and wait for downstream events to arrive, making it a strong fit for asynchronous listeners and multi-step event flows.

After this lesson, you will be able to:

- Pick the right Spring context scope for a module's tests.
- Test listeners using `@ApplicationModuleTest` and `Scenario`.
- Verify that an input event produces the expected business state change or output event.
- Test synchronous, asynchronous, and after-commit listeners.
- Distinguish listener unit tests from module integration tests.
- Test duplicates, listener failures, transactions, and test isolation.

## 1. Why test listeners at the module level?

Suppose the Inventory module receives `OrderPlaced` to reserve stock. The listener may call `InventoryService`, update the database, and publish `InventoryReserved`. Several things must be verified together:

- Does Spring instantiate the Inventory module properly and detect the listener?
- Is the event dispatched to the right listener?
- Does the listener invoke the right business logic and update data accurately?
- Is the output event published after the processing step succeeds?
- Does a transaction rollback prevent side effects?
- Does an asynchronous listener finish within the test timeout?
- Does the module accidentally depend on internal implementations of another module?

Pure unit tests can check a single class with mocks, but they typically do not initialize Spring's event infrastructure, transactional listeners, or module configuration. Module tests add this verification layer inside a scoped Spring context.

Not every listener needs a full application context. Pick the smallest scope that proves the behavior under test; only widen bootstrapping when the listener genuinely depends on other modules.

## 2. Preparing a module test

In Spring Modulith projects, test support is typically provided via the `spring-modulith-starter-test` dependency matching the application's Spring Modulith version.

Example Maven dependency declaration:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

If the project uses Gradle, add the corresponding artifact to the test configuration and let dependency management/the BOM align versions consistently. Never mix different Spring Modulith versions between runtime and test support.

### Placing tests in the module's package

`@ApplicationModuleTest` needs to identify the module under test. Place the test class inside a package belonging to the module, typically the module's root package or an appropriate subpackage matching the application layout.

Example layout:

```text
com.example.shop
  ShopApplication.java
  inventory
    InventoryConfiguration.java
    InventoryService.java
    InventoryEventListener.java
    InventoryRepository.java
  orders
    OrderApplicationService.java
    OrderPlaced.java
```

Listener tests for the `inventory` module can reside in `com.example.shop.inventory` or a subpackage of it. If placed outside the module package, Spring Modulith may fail to resolve the desired module or bootstrap an unintended scope.

### Bootstrap mode

`@ApplicationModuleTest` supports different bootstrap scopes. Common modes:

| Mode | Initialization scope | When to use |
| --- | --- | --- |
| `STANDALONE` | Only the module under test and its required configuration. | Testing the module in isolation; out-of-boundary dependencies must be substituted or configured explicitly. |
| `DIRECT_DEPENDENCIES` | The module under test along with modules it directly depends on. | Testing listeners that need to call public APIs of neighboring modules. |
| `ALL_DEPENDENCIES` | The module under test along with all dependent modules across the dependency graph. | Use only when the behavior under test genuinely spans multiple modules. |

Example explicitly choosing a mode:

```java
@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class InventoryEventListenerTests {
    // Test belonging to the inventory module.
}
```

Mode names and bootstrap behavior must match the Spring Modulith version your project uses. If the test only needs the Inventory module, choose `STANDALONE`; if the listener calls the Orders module via its public API, `DIRECT_DEPENDENCIES` can be appropriate. Avoid choosing `ALL_DEPENDENCIES` out of habit because a large Spring context slows tests down and obscures unnecessary dependencies.

## 3. Sample listener to test

Suppose the Inventory module receives `OrderPlaced`, reserves stock, and emits `InventoryReserved` upon success.

Input event:

```java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        List<OrderLine> lines) {}

public record OrderLine(String sku, int quantity) {}
```

Output event:

```java
public record InventoryReserved(
        UUID orderId,
        String reservationId) {}
```

Listener:

```java
@Component
class InventoryEventListener {

    private final InventoryService inventory;
    private final ApplicationEventPublisher events;

    InventoryEventListener(
            InventoryService inventory,
            ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.events = events;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        Reservation reservation = inventory.reserve(
                event.orderId(), event.lines());

        events.publishEvent(new InventoryReserved(
                event.orderId(), reservation.id()));
    }
}
```

`@ApplicationModuleListener` is an appropriate choice for module listeners that need asynchronous after-commit processing per Spring Modulith semantics. When testing a listener at the module level, trigger the event through the event infrastructure rather than only calling `on(...)` directly.

## 4. Using `@ApplicationModuleTest` and `Scenario`

`Scenario` is Spring Modulith's testing API for stimulating behavior and waiting for another event to arrive. This is especially helpful when listeners are asynchronous: tests do not have to guess when the listener runs using `Thread.sleep()`.

Example:

```java
@ApplicationModuleTest
class InventoryEventListenerTests {

    @Autowired
    Scenario scenario;

    @Test
    void reservesInventoryWhenOrderWasPlaced() {
        UUID orderId = UUID.randomUUID();
        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                List.of(new OrderLine("SKU-100", 2)));

        scenario.publish(event)
                .andWaitForEventOfType(InventoryReserved.class)
                .toArrive();
    }
}
```

The test publishes the input event and waits for `InventoryReserved` to appear. Waiting for the output event gives the listener time to run asynchronously and fails the test if the expected event does not arrive within Scenario's wait timeout.

If you want to verify the entire flow starting from an application service, stimulate the service instead of publishing the event directly:

```java
@ApplicationModuleTest
class OrderToInventoryModuleTests {

    @Autowired
    Scenario scenario;

    @Autowired
    OrderApplicationService orders;

    @Test
    void placingOrderEventuallyReservesInventory() {
        PlaceOrder command = new PlaceOrder(
                customerId,
                List.of(new OrderLineInput("SKU-100", 2)));

        scenario.stimulate(() -> orders.place(command))
                .andWaitForEventOfType(InventoryReserved.class)
                .toArrive();
    }
}
```

The second example verifies the flow starting from the use case, through the event-publishing transaction, to the Inventory module's listener. This is useful when proving an event is published only from a committed business change.

### Waiting for the specific event to observe

If a listener emits multiple events of the same type, use the filtering/matching capabilities provided by your project's Scenario API version, or attach a correlation identifier to events to distinguish them. Do not merely wait for "some event of this type" and assume it belongs to the current test.

Keep tests independent using unique IDs per test. If tests can run in parallel, avoid fixed event IDs or shared database records.

## 5. Checking data state after the listener runs

An output event proves a communication step occurred, yet does not necessarily prove the full persisted state is right. For listeners that update a database, verify the outcome via the module's repository or public query API.

Example:

```java
@ApplicationModuleTest
class InventoryEventListenerTests {

    @Autowired
    Scenario scenario;

    @Autowired
    ReservationRepository reservations;

    @Test
    void persistsReservationForPlacedOrder() {
        UUID orderId = UUID.randomUUID();
        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                List.of(new OrderLine("SKU-100", 2)));

        scenario.publish(event)
                .andWaitForEventOfType(InventoryReserved.class)
                .toArrive();

        Reservation saved = reservations.findByOrderId(orderId).orElseThrow();
        assertThat(saved.items()).containsEntry("SKU-100", 2);
    }
}
```

This example uses the Inventory module's own repository to check state. When testing another module, prefer calling an exposed API/query contract rather than accessing Inventory's internal repository or tables.

Do not inspect only the output event if a listener might emit the event before persistence commits. Place publication inside the appropriate transaction and verify state after Scenario confirms the event arrived; for strict requirements, verify the commit boundary with integration tests as well.

## 6. Testing synchronous and asynchronous listeners

### Synchronous listeners

With synchronous `@EventListener`, the listener normally runs on the event-publishing thread if no async executor or thread-switching mechanism is present. Tests can call the publisher and assert outcomes right after dispatch completes.

```java
@ApplicationModuleTest
class SynchronousListenerTests {

    @Autowired
    ApplicationEventPublisher publisher;

    @Autowired
    AuditRepository audit;

    @Test
    void recordsAuditWhenOrderPlaced() {
        publisher.publishEvent(orderPlaced);

        assertThat(audit.existsByOrderId(orderPlaced.orderId())).isTrue();
    }
}
```

If the listener uses `@TransactionalEventListener`, its transaction phase may cause execution only after commit. In that case, the test must create and commit a transaction explicitly; do not apply the simple synchronous assumption above.

### Asynchronous listeners

With `@ApplicationModuleListener`, avoid asserting immediately after `publishEvent` because the listener may not have finished running. Use `Scenario` to wait for an output event or a completion condition with a timeout. When checking database state, wait for the appropriate confirmation point before reading.

Never use `Thread.sleep(500)` to "give the listener enough time." Tests will flake under CI load or slower machines. Wait on a concrete condition via Scenario, a latch, a future, or Awaitility.

### After-commit listeners

Test both branches:

- Publisher transaction commits: the listener is allowed to process the event.
- Publisher transaction rolls back: the after-commit listener must not process the event from the rolled-back transaction.

Conceptual rollback test example:

```java
@Test
void doesNotRunAfterPublishingTransactionRollsBack() {
    transactionTemplate.executeWithoutResult(status -> {
        orderService.publishOrderPlaced(orderId);
        status.setRollbackOnly();
    });

    // Verify the listener did not create a reservation for this orderId.
    assertThat(reservations.findByOrderId(orderId)).isEmpty();
}
```

This is a skeleton: the transaction manager, listener phase, and test boundary must match actual configuration. When an async executor is involved, use appropriate waiting/observation conditions so assertions do not execute before related work completes.

## 7. Using `@RecordApplicationEvents` to inspect events

Spring Test provides `@RecordApplicationEvents` and `ApplicationEvents` to record application events published during a test. This is useful when asserting output events, event counts, or payloads.

Example:

```java
@RecordApplicationEvents
@ApplicationModuleTest
class InventoryPublicationTests {

    @Autowired
    ApplicationEvents applicationEvents;

    @Autowired
    InventoryApplicationService inventory;

    @Test
    void publishesInventoryReserved() {
        inventory.reserve(orderId, requestedLines);

        assertThat(applicationEvents.stream(InventoryReserved.class))
                .hasSize(1);
    }
}
```

`ApplicationEvents` fits observing publications within test scope. For async listeners, verify the event-recording semantics of your Spring Test version and wait for listeners to complete before asserting. When the goal is synchronizing with asynchronous processing, `Scenario` usually expresses wait intent more clearly.

Do not use event recording as a substitute for checking persisted state when the listener has side effects. A published event does not prove the data-writing transaction committed.

## 8. Testing listeners that call other modules

A listener may need data or APIs from another module. `@ApplicationModuleTest` lets you choose a bootstrap mode to include required dependencies in the context.

Example where a Payments module listener needs to call the Orders module's public API:

```java
@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class PaymentEventListenerTests {

    @Autowired
    Scenario scenario;

    @Test
    void capturesPaymentForConfirmedOrder() {
        scenario.publish(orderConfirmed)
                .andWaitForEventOfType(PaymentCaptured.class)
                .toArrive();
    }
}
```

Tests should use the real implementation of dependent modules if the goal is checking module interaction. For external systems like payment gateways, email providers, or brokers, substitute the boundary adapter with a fake/test double so tests do not hit live services.

Do not mock the internal repository of the module under test in every test. Doing so makes tests verify only method calls while skipping mapping, queries, transactions, and persistence. Mocks belong at external boundaries or when unit-testing an individual collaborator.

### Verifying module boundaries

Module tests verify listener behavior; verifying module architecture is a separate goal. Use `ApplicationModules` in a dedicated architecture test to verify dependencies do not cross declared boundaries. Never conclude that a passing module test implies all dependency rules are satisfied.

## 9. Testing duplicates, retries, and listener failures

Event listeners can be invoked again when incomplete publications are resubmitted or when infrastructure delivers events with at-least-once semantics. Therefore, listener tests must check idempotency if side effects could be duplicated.

Scenarios to include:

- The same event ID is processed twice, yet only one reservation is created.
- The listener throws an exception; the publication remains incomplete per registry configuration.
- Once the dependency recovers, retry/resubmission completes without duplicating side effects.
- An invalid event is quarantined or yields a business outcome per policy.
- If recording a failure record fails, the listener must not swallow the exception and exit cleanly by mistake.

Handler-level duplicate test example:

```java
@Test
void duplicateEventDoesNotCreateSecondReservation() {
    listener.on(orderPlaced);
    listener.on(orderPlaced);

    assertThat(reservationRepository.countByOrderId(orderPlaced.orderId()))
            .isEqualTo(1);
}
```

This illustrates the idempotency requirement; verifying concurrency and unique constraints requires an integration test with a real database rather than calling the method twice sequentially. If the listener is managed by the Event Publication Registry, also check publication/resubmission state according to application configuration.

## 10. Test data, transactions, and test isolation

Listener tests commonly use a database and an executor. Test data must be isolated so tests run independently and safely in parallel.

Principles:

- Generate unique IDs per test rather than hardcoded IDs that can collide.
- Clean up data or use separate databases/schemas per test context.
- Clearly distinguish the test's transaction from the async listener's transaction.
- Never assume rolling back the test's transaction rolls back a separately committed listener transaction.
- Never share mutable static fixtures across tests.
- Use `@DirtiesContext` selectively; never use it to mask state leaks or misconfiguration.
- When verifying constraints/locking, use a compatible real database or Testcontainers.

### Test context and runtime

Booting a Spring context takes time. Keeping packages and bootstrap modes narrow makes tests faster. Tests with identical context configurations can reuse the context cache; varying too many beans/configurations per test reduces cache effectiveness.

Do not boot the whole application just to test a simple listener. Conversely, do not trim the context too small if the goal is verifying real wiring, transactions, and event infrastructure.

## 11. Matrix for testing listeners in a module

| Scenario | What to verify |
| --- | --- |
| Valid event is published | Listener is discovered and performs the right behavior. |
| Listener emits follow-up event | Output event has the right type and payload. |
| Listener writes to database | Persisted state is accurate after processing finishes. |
| Publisher transaction commits | After-commit listener is triggered. |
| Publisher transaction rolls back | After-commit listener produces no side effects. |
| Asynchronous listener | Test waits for completion with Scenario/condition instead of sleep. |
| Listener calls dependent module | Dependency's public API works under the chosen bootstrap mode. |
| Listener receives duplicate event | Side effects are not duplicated. |
| Listener throws exception | Publication/error state reflects policy accurately. |
| Listener retry succeeds | Side effects complete idempotently and publication finishes. |
| Invalid payload/version | Validation and failure routing behave properly. |
| Parallel test execution | No shared fixtures, database rows, or probes cause races. |

## 12. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Only calling listener method directly | Skips Spring wiring and event dispatch checks. | Use `@ApplicationModuleTest` and publish events via `Scenario`. |
| Using full application context for every test | Slow tests and unnecessary dependencies pulled in. | Select bootstrap mode based on the module under test. |
| Asserting right after publishing for async listeners | Test reads data before the listener finishes. | Wait on events/conditions via `Scenario` or synchronization tools. |
| Using `Thread.sleep()` | Tests flake depending on machine/CI speed. | Wait on concrete conditions with a timeout. |
| Confusing published event with committed data | Misses transaction/persistence bugs. | Check state via repository after the listener completes. |
| Skipping rollback tests | Listeners may run erroneously when publisher transaction fails. | Explicitly test both commit and rollback. |
| Mocking every internal dependency | Tests miss wiring or cross-module contract errors. | Use real dependent modules when integration is the goal. |
| Skipping duplicate tests | Retries/resubmissions cause duplicate side effects. | Test idempotency and unique constraints. |
| Using an overly broad bootstrap mode | Tests mask unintended module dependencies. | Keep the context at the smallest appropriate scope. |

## 13. Application workflow

When writing listener tests for a Spring Modulith module:

1. Identify the module owning the listener and place tests in that module's package.
2. Choose `@ApplicationModuleTest` with the appropriate bootstrap mode.
3. Use `Scenario` to publish events or stimulate application services and wait for follow-up events.
4. Verify both output events and required persisted state.
5. For async/after-commit listeners, set proper transaction boundaries and wait for completion with a bounded condition.
6. Use `@RecordApplicationEvents` when inspecting events published within test scope.
7. Test dependent modules via public APIs; substitute only external system adapters where appropriate.
8. Test duplicates, retries, listener failures, and transaction rollbacks.
9. Isolate test data, probes, and executors so parallel runs stay stable.
10. Keep architecture tests separate to enforce module dependency rules.

Listener tests within a module must prove behavior within the exact boundaries and transaction context the application uses. By combining `@ApplicationModuleTest`, `Scenario`, persistence checks, and failure cases, development teams catch missing listener wiring, mishandled events, or unsafe retries early while keeping tests fast and focused.
