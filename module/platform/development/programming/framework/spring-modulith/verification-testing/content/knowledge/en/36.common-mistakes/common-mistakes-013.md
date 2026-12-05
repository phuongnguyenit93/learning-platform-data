# Running Green Tests Without Any Real Assertions

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, the goal is not merely getting the application to boot, but verifying behavior, events, and boundaries across Spring Modulith modules. A test showing *green* only means JUnit recorded no failure during that run; if the test performed no real verification, the green result does not prove the requirement holds.

This lesson belongs to the **Common Mistakes** group and focuses on spotting, fixing, and experimenting with “false green” tests. Examples use Java 17+, JUnit 5, AssertJ, Mockito, and Spring Modulith. Assume the `ShopApplication` app has an `ordering` module: `OrderService.confirm(UUID)`, `OrderRepository.findById(UUID)`, `OrderStatus.CONFIRMED`, and public event `OrderConfirmed(UUID orderId, String sku, int quantity)`. The `inventory` module consumes the event to record a `Reservation`; `ReservationRepository.findByOrderId(UUID)` returns `Optional<Reservation>`, and the entity exposes `getQuantity()`. The fixture helper `givenDraftOrder()` creates a draft order and returns its ID. **These business APIs are illustrative assumptions**—snippets must be placed in appropriate test classes with imports added; do not assume they are built into Spring Modulith.

## 1. Test Calls a Method Without Checking Postconditions

The test below runs through `confirm`, yet still passes even if the method makes no state change:

```java
@Test
void confirmsOrder_butDoesNotAssertAnything() {
    UUID id = givenDraftOrder();
    orders.confirm(id);
}
```

Turn the business requirement into an observable check:

```java
@Test
void confirmsOrder() {
    UUID id = givenDraftOrder();

    orders.confirm(id);

    Order saved = repository.findById(id).orElseThrow();
    assertThat(saved.getStatus()).isEqualTo(OrderStatus.CONFIRMED);
}
```

**Self-verification:** temporarily replace `confirm`'s implementation with a no-op. The first test can still stay green; the second must turn red. Revert production code after the experiment.

## 2. Writing `assertThat(...)` and Forgetting the Terminal Comparison

The snippet below constructs an assertion object without asking it to check any condition:

```java
// Wrong: the two statements below define no pass/fail condition.
assertThat(saved.getStatus());
assertThat(saved.getTotal());
```

Chain it with a verifying operation such as `isEqualTo`, `isPositive`, `contains`, or `satisfies`:

```java
assertThat(saved.getStatus())
        .as("Order must be confirmed")
        .isEqualTo(OrderStatus.CONFIRMED);
assertThat(saved.getTotal()).isPositive();
```

Do not count occurrences of `assertThat` to measure effectiveness. Inspect what the assertion actually compares, and test changing expected values to ensure the test fails in the right place.

## 3. Placing Assertions Inside an Unexecuted Branch

When `findById` returns `Optional.empty()`, the code below skips the assertion altogether:

```java
@Test
void checksStatusOnlyIfOrderExists() {
    repository.findById(id).ifPresent(order ->
            assertThat(order.getStatus()).isEqualTo(OrderStatus.CONFIRMED));
}
```

This is a **vacuous pass**: the test passes when the data under test does not even exist. When existence is part of the contract, force the test to fail if data is missing:

```java
Order order = repository.findById(id)
        .orElseThrow(() -> new AssertionError("Order not found " + id));
assertThat(order.getStatus()).isEqualTo(OrderStatus.CONFIRMED);
```

Likewise, avoid writing `if (events.stream().findFirst().isPresent()) { assert... }` when the event must exist. For collections, use `singleElement()`, `hasSize(1)`, or content assertions instead of silently skipping when empty.

## 4. Swallowing Errors in `try/catch` or Failing to Verify Expected Exceptions

A test tries to catch an exception yet does not fail if the method **never throws**:

```java
@Test
void shouldRejectMissingOrder_butCanPassWithoutException() {
    try {
        orders.confirm(UUID.randomUUID());
    } catch (OrderNotFoundException ignored) {
        // No assertion; the branch that throws nothing also passes.
    }
}
```

Verify the exact error type with JUnit:

```java
@Test
void rejectsMissingOrder() {
    UUID missingId = UUID.randomUUID();

    assertThrows(OrderNotFoundException.class,
            () -> orders.confirm(missingId));
}
```

If the contract also states database state must remain unchanged, add assertions on record counts or pre/post state. `assertDoesNotThrow` is also a valid check, though only appropriate when the contract literally specifies “must not throw.”

## 5. Stubbing Mockito Without Verifying Any Interaction

`when(...).thenReturn(...)` only sets up return data; stubbing alone does not turn a test into a check. The test below passes even if `orders.confirm` forgets to emit the event:

```java
when(repository.findById(id)).thenReturn(Optional.of(draftOrder));
orders.confirm(id); // Missing interaction and outcome verification.
```

If the contract requires emitting **exactly one** `OrderConfirmed`, verify both the call and its payload:

```java
ArgumentCaptor<Object> eventCaptor = ArgumentCaptor.forClass(Object.class);

orders.confirm(id);

verify(publisher, times(1)).publishEvent(eventCaptor.capture());
assertThat(eventCaptor.getValue())
        .isInstanceOfSatisfying(OrderConfirmed.class, event -> {
            assertThat(event.orderId()).isEqualTo(id);
            assertThat(event.sku()).isEqualTo("BOOK-01");
            assertThat(event.quantity()).isEqualTo(2);
        });
```

This example assumes `draftOrder` contains `sku="BOOK-01"`, `quantity=2`, and `publisher` is injected into the service. `Mockito.verify(...)` **is a genuine check**: it fails the test if the expected interaction never happened. However, verifying a mock does not prove real listeners handled it or data persisted.

## 6. `@ApplicationModuleTest` Context Boots Successfully, Leading to Assuming Business Logic Works

```java
@ApplicationModuleTest
class OrderingModuleTests {
    @Test
    void contextLoads() { }
}
```

This test is useful as a *smoke test* when the goal is loading the context, yet it verifies neither `confirm`, nor the repository, nor events. Place behavioral tests alongside the smoke test:

```java
@ApplicationModuleTest
class OrderingBehaviorTests {
    @Autowired OrderService orders;
    @Autowired OrderRepository repository;

    @Test
    void confirmationPersistsCorrectStatus() {
        UUID id = givenDraftOrder();
        orders.confirm(id);

        assertThat(repository.findById(id).orElseThrow().getStatus())
                .isEqualTo(OrderStatus.CONFIRMED);
    }
}
```

To verify **architectural boundaries**, JUnit needs a test running `ApplicationModules.verify()`:

```java
@Test
void verifiesModuleBoundaries() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

`verify()` throws an exception when module dependencies violate rules; hence this test **has a pass/fail oracle even without calling `assertThat`**. Do not automatically conclude a test lacks assertions simply because there are no `Assertions.assert*` calls.

## 7. Having `PublishedEvents`, Only to Query and Discard It

Spring Modulith provides `PublishedEvents` to observe events emitted during a test:

```java
@Test
void collectsEventsWithoutCheckingThem(PublishedEvents events) {
    orders.confirm(id);
    events.ofType(OrderConfirmed.class); // Queries only; no assertion.
}
```

Version with assertions checking exact event count and payload:

```java
@Test
void publishesExpectedConfirmation(PublishedEvents events) {
    UUID id = givenDraftOrder();

    orders.confirm(id);

    assertThat(events.ofType(OrderConfirmed.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(id);
                assertThat(event.sku()).isEqualTo("BOOK-01");
                assertThat(event.quantity()).isEqualTo(2);
            });
}
```

Here the fixture must prepare an order whose SKU and quantity match the expected values. The test proves the publisher emitted the event; it **does not prove** the `inventory` module received and persisted the reservation. Add the consumer integration test in the next section.

## 8. Asynchronous Listener Has Assertions, Yet the Test Finishes Before Checking

An assertion running inside async work that JUnit does not wait for can fail after the test was already reported green:

```java
@Test
void assertionsRunAfterTestHasReturned() {
    CompletableFuture.runAsync(() ->
            assertThat(reservations.countByOrderId(id)).isEqualTo(1L));
    // No join/get; JUnit simply sees the test method return normally.
}
```

For tasks spawned by the test itself, await `future.get(timeout, unit)` or `join()` so failures inside the future propagate back to the test. For `@ApplicationModuleListener` handling events at `AFTER_COMMIT`, observe **real side effects** using `Scenario`. Example placed in the `inventory` module package so that module's listener and repository beans load:

```java
@ApplicationModuleTest
class InventoryEventTests {
    @Autowired ApplicationEventPublisher publisher;
    @Autowired PlatformTransactionManager txManager;
    @Autowired ReservationRepository reservations;

    @Test // Do not add @Transactional which causes automatic rollback.
    void confirmedOrderEventuallyCreatesReservation(Scenario scenario) {
        UUID id = UUID.randomUUID();
        OrderConfirmed event = new OrderConfirmed(id, "BOOK-01", 2);

        scenario.stimulate(() ->
                    new TransactionTemplate(txManager).executeWithoutResult(
                            status -> publisher.publishEvent(event)))
                .andWaitForStateChange(() -> reservations.findByOrderId(id))
                .andVerify(result -> {
                    Reservation saved = result.orElseThrow();
                    assertThat(saved.getQuantity()).isEqualTo(2);
                });
    }
}
```

The test requires the real registered listener and an isolated test database. The transaction commits when `TransactionTemplate` finishes so the `AFTER_COMMIT` listener gets a chance to run. If the listener fails to create the reservation, `Scenario` never sees the expected state and the test must fail. `Scenario` includes both waiting **and verification steps**; merely providing a publisher/lambda is not enough.

## 9. Tests `@Disabled`, Skipped, or Undiscovered by CI

A build job can appear green even when target tests never ran. Signs to audit:

- `@Disabled` or `Assumptions.assumeTrue(false)` skips the test; the result may be **skipped/aborted**, not passed.
- Test class names mismatch JUnit 5/Surefire/Failsafe configuration, so tests are never discovered.
- CI runs `package -DskipTests`, `-Dmaven.test.skip=true`, or filters that exclude integration tests.
- The `ApplicationModules.of(ShopApplication.class).verify()` architecture test sits in a file not executed by any runner.

With Maven, you can configure Surefire to fail the build if no unit-phase tests are found:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <failIfNoTests>true</failIfNoTests>
    </configuration>
</plugin>
```

Run `./mvnw -B verify` in CI, configure Failsafe if integration tests follow `*IT`, and inspect **run / failures / errors / skipped** counts in test reports. Surefire's `failIfNoTests` does not replace confirming that integration and architecture suites were actually discovered. A green job with 0 tests does not satisfy a verification quality gate.

## 10. Anti-“False Green” Checklist Before Approving a PR

Use this checklist when reviewing an `@ApplicationModuleTest`, repository test, event test, or CI run:

- [ ] A clear behavior/contract is stated: which inputs must lead to which outputs?
- [ ] The test exercises real behavior; all fixtures and input assumptions are prepared.
- [ ] There is a **pass/fail oracle**: `assertThat(...).isEqualTo(...)`, `assertThrows`, `verify(mock)`, `ApplicationModules.verify()`, or an equivalent mechanism that throws on failure.
- [ ] The oracle does not sit behind `ifPresent`, `if`, `return`, or a branch that can silently skip.
- [ ] Assertions inside lambdas/futures/event listeners are **awaited until completion** and propagate failures back to JUnit.
- [ ] Event tests verify type, count, and payload; subscriber tests affirm real outcomes in the receiving module.
- [ ] With `@TransactionalEventListener`, events are emitted inside an appropriate transaction and committed when the contract requires `AFTER_COMMIT`.
- [ ] DB tests re-read data to verify persistence instead of relying on mocks to claim persistence.
- [ ] CI genuinely discovers and executes the matching test classes; reports show no unintended 0-test runs.
- [ ] Intentionally corrupting a key output turns at least one relevant test **red**.

**15–20 minute exercise:** take three green tests in your project and one by one (1) skip updating status in `confirm`; (2) remove the `publishEvent` call; (3) disable the reservation-creating listener. For each change, record **which test turns red and which assertion catches the bug**. If no test turns red, add an oracle: check order status, `PublishedEvents` with payload, or `Scenario` and the reservation record. Revert each change before moving to the next step.

| Intentional defect | Test expected to turn red | Evidence to observe |
| --- | --- | --- |
| `confirm` does not update status | `confirmsOrder` | Status differs from `CONFIRMED` |
| `OrderConfirmed` not emitted | `publishesExpectedConfirmation` | Not seeing exactly one event with expected payload |
| Listener does not write reservation | `confirmedOrderEventuallyCreatesReservation` | No valid reservation observed within wait window |
| Add rule-violating module dependency | `verifiesModuleBoundaries` | `verify()` reports violation |

**Acceptable outcome:** every green test is explained by a verified outcome, intentionally injected defects fail the tests, and CI reports confirm tests actually ran. Only then is “green” trustworthy evidence for blocking regressions in Spring Modulith.
