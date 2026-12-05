# Measuring Coverage Without Inspecting Assertion Quality

**Core mistake:** line coverage and branch coverage only tell you which code executed, not whether tests detect wrong outcomes. In a Spring Modulith application, a test suite with high coverage can still miss business bugs, wrong event payloads, unpersisted data, or dependencies crossing module boundaries.

The examples below use JUnit 5, AssertJ, and Spring Modulith. Assume the sample application has `ShopApplication`, an `orders` module with `OrderService.complete(UUID)`, `OrderRepository`, `OrderStatus` (`NEW`, `COMPLETED`), exception `OrderNotFoundException`, and event record `OrderCompleted(UUID orderId)`. The fixture helper `givenPendingOrder()` creates and returns the ID of an order in `NEW` status. These are illustrative domain names; replace them with your project's real APIs when applying.

## 1. Calling a Method and Assuming a Green Test Means It Works

A test that only calls `orders.complete(id)` increases coverage even if the method never updates status. Assert **observable business outcomes**, not merely the absence of exceptions.

```java
@Test
void completingOrderChangesItsStatus() {
    UUID id = givenPendingOrder();

    orders.complete(id);

    assertThat(repository.findById(id).orElseThrow().getStatus())
            .isEqualTo(OrderStatus.COMPLETED);
}
```

If `complete` were replaced with a no-op, the assertion must fail; that signal matters far more than the number of lines executed.

## 2. Overly Weak Assertions: `notNull`, `isPresent`, or `isNotEmpty`

`assertThat(order).isNotNull()` still passes when the order status is wrong. `isPresent()` only confirms a record exists. Assertions should verify exact values against the business contract.

```java
Order actual = repository.findById(id).orElseThrow();

assertThat(actual.getStatus())
        .as("Order must be completed after complete")
        .isEqualTo(OrderStatus.COMPLETED);
```

When multiple outputs matter, verify each one: status, total amount, and subject ID. Avoid assertions tied to non-contract internal details.

## 3. Checking an In-Memory Entity and Thinking You Tested the Database

In JPA tests, re-reading the same entity from the persistence context can hide persistence failures. In an `@ApplicationModuleTest` with JPA, call `flush()` and `clear()` before querying again; the test must run inside a transaction.

```java
@ApplicationModuleTest
class OrderPersistenceTests {

    @Autowired OrderService orders;
    @Autowired OrderRepository repository;
    @PersistenceContext EntityManager entityManager;

    @Test
    @Transactional
    void completionIsPersisted() {
        UUID id = givenPendingOrder();

        orders.complete(id);
        entityManager.flush();
        entityManager.clear();

        assertThat(repository.findById(id).orElseThrow().getStatus())
                .isEqualTo(OrderStatus.COMPLETED);
    }
}
```

`flush()` checks that SQL writes were sent to the database within the transaction; `clear()` forces the subsequent read not to return the already-managed entity. This test **does not** prove commit succeeded: if you need to check post-commit behavior, write a separate integration test with an appropriate transaction boundary.

## 4. Asserting Only the Happy Path and Skipping Failure Cases

High coverage on the success branch does not guarantee calls with a non-existent ID behave properly. Verify both the exception and **that no success event is emitted**.

```java
@Test
void missingOrderDoesNotPublishCompletion(PublishedEvents events) {
    UUID missingId = UUID.randomUUID();

    assertThatThrownBy(() -> orders.complete(missingId))
            .isInstanceOf(OrderNotFoundException.class);
    assertThat(events.ofType(OrderCompleted.class)).isEmpty();
}
```

In a module test, `PublishedEvents` captures Spring events emitted within the test's scope. This condition guards both the error branch and side effects.

## 5. Having Branch Coverage Without Boundary Data

Both `true/false` branches may execute while still missing a bug changing `>=` to `>`. For a policy requiring at least two items, test immediately before, exactly at, and immediately above the threshold.

```java
@ParameterizedTest
@CsvSource({
    "1, false",
    "2, true",
    "3, true"
})
void minimumItemCountIsInclusive(int count, boolean expected) {
    assertThat(orderPolicy.canPlaceOrder(count)).isEqualTo(expected);
}
```

If someone changes `count >= 2` to `count > 2`, the `count = 2` case must go red. Boundary assertions catch off-by-one defects that identical branch coverage percentages miss.

## 6. Treating `verify(mock)` as a Substitute for Checking Real Outcomes

In unit tests, `verify(repository).save(any())` only says `save` was called, even if the passed entity had the wrong state. At minimum, verify arguments carrying business meaning:

```java
verify(repository).save(argThat(order ->
        order.getStatus() == OrderStatus.COMPLETED));
```

Mockito verification remains helpful for checking interactions, yet does not prove records persisted or modules integrated properly. Complement it with `@ApplicationModuleTest` using a real repository and database readback assertions as in Section 3 for critical paths.

## 7. Counting Events Without Verifying Payload Contents

`assertThat(events.ofType(OrderCompleted.class)).isNotEmpty()` can pass when the event carries another order's ID, or fires multiple times. Assert **exactly one** event with **the matching ID**:

```java
@Test
void publishesExactlyOneMatchingCompletion(PublishedEvents events) {
    UUID id = givenPendingOrder();

    orders.complete(id);

    assertThat(events.ofType(OrderCompleted.class))
            .singleElement()
            .extracting(OrderCompleted::orderId)
            .isEqualTo(id);
}
```

This asserts the cross-module event contract, not merely that a branch containing `publishEvent(...)` ran.

## 8. Asserting Asynchronous Events Immediately

With asynchronous processing, asserting right after the call or using `Thread.sleep(100)` leads to flaky tests. Spring Modulith provides `Scenario` to trigger behavior and await events matching a condition:

```java
@Test
void eventuallyPublishesCompletion(Scenario scenario) {
    UUID id = givenPendingOrder();

    scenario.stimulate(() -> orders.complete(id))
            .andWaitForEventOfType(OrderCompleted.class)
            .matching(event -> id.equals(event.orderId()))
            .toArrive();
}
```

If the listener uses `@TransactionalEventListener` at `AFTER_COMMIT`, configure the stimulus to run inside a committing transaction; a test transaction that rolls back will never trigger this phase. Only awaiting the right event and condition verifies behavior reliably.

## 9. Running `@ApplicationModuleTest` and Assuming the Architecture Is Valid

`@ApplicationModuleTest` tests behavior inside the bootstrapped module scope; a context starting successfully **does not replace** verifying module dependency rules. Add an architecture test to the JUnit suite:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTests {

    @Test
    void modulesRespectDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` throws an error on boundary or applicable dependency-rule violations; thus JUnit marks the test failed even without `assertThat`. Service coverage cannot measure this class of architectural defects.

## 10. Quality Gates Looking Only at Coverage Percentages

A “coverage >= 80%” rule can be satisfied by weak tests like those above. In CI, run the full JUnit suite covering business assertions, event tests, database tests, and `ApplicationModules.verify()`; coverage thresholds are only a supplementary signal. For example, a Maven job running `./mvnw -B verify` when the project configures tests and coverage plugins in the lifecycle.

Assess assertion quality with intentional probes: temporarily change `>=` to `>` in Section 5, swap `COMPLETED` for `NEW`, or emit an event with the wrong ID; the corresponding tests **must turn red**. Mutation testing can automate this check. If breaking changes still leave CI green, improve assertions and test data before raising coverage thresholds.

**Signs of success:** every key test clearly states input conditions, expected outcomes, and specific assertions; failure branches produce no side effects; events are verified by payload; data is verified at the storage layer; and module boundaries are checked independently. Only then does coverage reflect how thoroughly a regression-capable suite covers the code.
