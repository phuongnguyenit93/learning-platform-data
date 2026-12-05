# Predicates for Expected State in Spring Modulith

## 1. Why Must the Expected State Be Defined Precisely?

In Spring Modulith, one module may publish an event for another module to continue processing. For instance, `payments` publishes `PaymentCaptured` while `orders` receives the event and transitions the order status from `AWAITING_PAYMENT` to `PAID`. If the listener handles it asynchronously or after the transaction commits, the state may not have changed yet when the event-publishing call returns.

`Scenario` in `org.springframework.modulith.test` supports testing such flows. After triggering behavior, `andWaitForStateChange(...)` re-reads an observable state and **waits until the expected condition becomes true**. That condition is expressed using a Java `Predicate`.

A good test must answer precisely: **Which change proves the business process has finished?** Does the order exist? Was the event received? Does it have any status? Or has it become `PAID` with complete payment data? These conditions are not equivalent.

This is the *State change* topic in the `SPRING_MODULITH_VERIFICATION_TESTING` module: practicing `@ApplicationModuleTest`, event, database, and integration testing, combined with module boundary verification using `ApplicationModules` to prevent regressions in CI.

**Objectives:** after this lesson, you will be able to design business-accurate `Predicate`s; distinguish wait conditions from assertions; handle `Optional`, `null`, enums, counts, and composite states; recognize overly broad or overly narrow conditions; and write reliable tests when events or databases process asynchronously.

## 2. Where `Predicate` Fits in a Scenario

General flow:

```java
scenario.publish(new DomainEvent(...))
        .andWaitForStateChange(
                () -> stateReader.read(...),
                state -> /* has the expected state been reached? */)
        .andVerify(state -> /* assertion on the satisfied result */);
```

Where:

| Part | Meaning | Design rule |
| --- | --- | --- |
| `publish(...)` or `stimulate(...)` | Triggers the behavior under test. | Use the module's actual communication path whenever possible. |
| `Supplier<S>` | Loads the observed state on each wait iteration. | Read-only, repeatable; never retain stale entities or cause side effects. |
| `Predicate<? super S>` | Returns `true` when the state meets the completion criteria. | Describe the exact business goal, not merely object existence. |
| `andVerify(...)` | Verifies the accepted value. | Write clear assertions; never substitute for the wait condition. |

```mermaid
flowchart TD
    A["Test publishes event / triggers service"] --> B["Listener or service processes"]
    A --> C["Supplier reads fresh state"]
    B --> D[("Database / read model")]
    C --> D
    D --> E{"Predicate(state)"}
    E -->|"false: not yet reached"| C
    E -->|"true: reached"| F["andVerify(state)"]
    E -->|"wait limit exceeded"| G["Test fails due to timeout"]
```

`Predicate<S>` is a Java functional interface:

```java
import java.util.function.Predicate;

Predicate<OrderStatus> paid = status -> status == OrderStatus.PAID;

boolean reached = paid.test(OrderStatus.PAID); // true
```

With `Scenario`, returning `false` means **not yet complete, keep waiting while time remains**; `true` means **ready to proceed to verification**. Throwing an exception inside a predicate is not a safe "not yet reached" signal: it can fail the scenario immediately. Write predicates that tolerate valid intermediate states such as `null` or `Optional.empty()`.

## 3. *Has Data* vs. *Has the Right Data*

Suppose the query `OrderQueries.statusOf(id)` returns `Optional<OrderStatus>`. Right before payment, the query already returns `Optional.of(AWAITING_PAYMENT)`. A "has a value" condition succeeds immediately even though the order is still unpaid.

Compare:

```java
// Wrong target: only confirms the order already exists in storage.
state -> state.isPresent()

// Right target: the order has transitioned to the PAID status.
state -> state.filter(s -> s == OrderStatus.PAID).isPresent()
```

The `Supplier`-only overload of `andWaitForStateChange` uses a default criterion; do not rely on it when you need to inspect the **inner value**. The cases below show why a custom predicate is safer:

| Observed state | Could be mistaken for having a result? | Predicate reflecting business intent |
| --- | --- | --- |
| `Optional.of(AWAITING_PAYMENT)` | `Optional` already holds an element. | `v -> v.filter(s -> s == PAID).isPresent()` |
| Non-`null` `Order` with `status = NEW` | Aggregate already exists. | `o -> o != null && o.getStatus() == PAID` |
| Count `0` | `Integer`/`Long` value is non-`null`. | `n -> n >= expectedCount` if exceeding the threshold is allowed. |
| DTO with `success = false` | DTO was returned. | `result -> result != null && result.success()` |
| `Optional.empty()` | No record exists yet. | Check `Optional` and its content once the record appears. |

**Principle:** define the completion condition via an **observable business transformation**, rather than technical traits of the return value (`non-null`, `isPresent`, non-empty collection).

## 4. Complete Example: Waiting for an Order to Become `PAID`

The example assumes the system has `OrderStatus`, a `PaymentCaptured` event, an `OrderQueries` query port, and an `OrderFixture`. These are application-provided domain classes, not built-in Spring Modulith APIs. `OrderFixture.createAwaitingPaymentAndCommit()` creates the order and **commits** its initial state before the event is published.

```java
import java.util.Optional;
import java.util.UUID;

public enum OrderStatus {
    AWAITING_PAYMENT, PAID, PAYMENT_FAILED
}

public record PaymentCaptured(UUID orderId, String transactionId) {}

public interface OrderQueries {
    Optional<OrderStatus> statusOf(UUID orderId);
}
```

Each `public` declaration in the example belongs in **its own Java file** in a real project. Listeners and fixtures are application-implemented components.

Integration test for the `orders` module:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderStatePredicateTests {

    @Autowired OrderQueries orderQueries;
    @Autowired OrderFixture fixture;

    @Test
    void capturedPaymentMakesOrderPaid(Scenario scenario) {
        UUID id = fixture.createAwaitingPaymentAndCommit();

        // Fixture confirms the test's starting point.
        assertThat(orderQueries.statusOf(id))
                .contains(OrderStatus.AWAITING_PAYMENT);

        scenario.publish(new PaymentCaptured(id, "TX-204"))
                .andWaitForStateChange(
                        () -> orderQueries.statusOf(id),
                        current -> current
                                .filter(status -> status == OrderStatus.PAID)
                                .isPresent())
                .andVerify(current ->
                        assertThat(current).contains(OrderStatus.PAID));
    }
}
```

Execution sequence:

1. `OrderFixture` creates an `AWAITING_PAYMENT` order; the first assertion verifies the input data.
2. `Scenario.publish(...)` dispatches the event as the *stimulus*; the listener processes it and updates the state if bootstrapped in the test context.
3. `Supplier` reads `orderQueries.statusOf(id)` as needed. `Optional.of(AWAITING_PAYMENT)` makes the predicate return `false`; before a record exists, `Optional.empty()` also returns `false`.
4. Once `Optional.of(PAID)` is read, the predicate returns `true`. The scenario proceeds to `andVerify(...)` with the accepted result.
5. If the target state does not appear within the wait duration, the test fails with a timeout; it will never mistakenly treat `PAYMENT_FAILED` as success.

> Scope note: an `@ApplicationModuleTest` does not automatically bootstrap every module across the entire application. If the event listener lives in another module, configure the appropriate dependencies/bootstrap mode or place the scenario at a broader integration-test level. A correct predicate cannot compensate for a listener missing from the test context.

### 4.1. Why Not Put Assertions Inside the Predicate?

Avoid doing this:

```java
// Unsuitable: the assertion may throw on the very first read.
current -> {
    assertThat(current).contains(OrderStatus.PAID);
    return true;
}
```

While the state is still `AWAITING_PAYMENT`, the assertion throws an exception before the scenario is allowed to keep waiting. The wait condition should be **a clean boolean**, while `andVerify(...)` is meant for assertions reporting the final outcome.

## 5. Designing Predicates by State Type

### 5.1. `Optional<T>`: Both Present and Matching the Target Value

An `Optional` may be empty before the entity appears, or hold an intermediate value. Writing the predicate with `filter(...).isPresent()` handles both cases:

```java
// Optional<OrderStatus>
state -> state.filter(s -> s == OrderStatus.PAID).isPresent()

// Optional<OrderSummary>; assumes OrderSummary has paid() and receiptId().
summary -> summary.filter(s -> s.paid() && s.receiptId() != null)
                  .isPresent()
```

This assumes `Supplier` itself never returns `null` instead of an `Optional`. If an API can return `null`, fix the reader contract to return `Optional.empty()`, or guard explicitly before calling `filter`.

### 5.2. Enums and Terminal States

For enums, `==` comparison is both direct and safe when the variable might be `null`:

```java
// Supplier returns OrderStatus or null.
status -> status == OrderStatus.PAID
```

If you want the test to stop early when the workflow reaches **one of the terminal states** (`PAID` or `PAYMENT_FAILED`) and then distinguish success from failure:

```java
scenario.publish(new PaymentCaptured(id, "TX-205"))
        .andWaitForStateChange(
                () -> orderQueries.statusOf(id),
                state -> state.filter(s -> s == OrderStatus.PAID
                                        || s == OrderStatus.PAYMENT_FAILED)
                              .isPresent())
        .andVerify(state ->
                assertThat(state).contains(OrderStatus.PAID));
```

With this approach, `PAYMENT_FAILED` satisfies the **stop-waiting** condition, but the subsequent assertion **fails immediately** because `PAID` was expected. This is useful when the failure state is a terminal state and cannot transition further to success in the scenario. If the business process allows recovery from the failure state, design the condition to match the actual flow instead of assuming failure is final.

### 5.3. Counts, Thresholds, and Exact Conditions

For an import process of 100 records:

```java
scenario.publish(new ImportRequested(batchId))
        .andWaitForStateChange(
                () -> importQueries.completedCount(batchId),
                count -> count >= 100)
        .andVerify(count -> assertThat(count).isGreaterThanOrEqualTo(100));
```

`>= 100` is suitable when the business rule only requires reaching at least 100 units of work. If the element count **must equal exactly** 100, use `count -> count == 100`, paired with an invariant check to detect over-writes. Do not use `count > 0` when the requirement is *the entire batch completed*: that condition only proves part of the work finished.

### 5.4. Aggregates or DTOs with Multiple `AND` Conditions

The `PAID` status alone may be insufficient without a transaction ID and payment timestamp. It is best to read a consistent snapshot through a public query API:

```java
import java.time.Instant;

public record PaymentView(
        OrderStatus status, String transactionId, Instant paidAt) {

    public boolean isComplete() {
        return status == OrderStatus.PAID
                && transactionId != null
                && !transactionId.isBlank()
                && paidAt != null;
    }
}
```

```java
scenario.publish(new PaymentCaptured(id, "TX-206"))
        .andWaitForStateChange(
                () -> orderQueries.paymentViewOf(id), // Optional<PaymentView>
                result -> result.filter(PaymentView::isComplete).isPresent())
        .andVerify(result -> {
            PaymentView payment = result.orElseThrow();
            assertThat(payment.transactionId()).isEqualTo("TX-206");
            assertThat(payment.paidAt()).isNotNull();
        });
```

Here the example assumes `OrderQueries` also declares `Optional<PaymentView> paymentViewOf(UUID id)`. Reading a snapshot lets you verify multiple properties **of the same result**, avoiding mixing a new status with an old field across two unsynchronized queries. When an API returns a JPA aggregate, each poll must also load current state rather than holding a pre-event entity reference.

### 5.5. `OR` Conditions, Collections, and Correlation

`OR` fits when multiple states are acceptable outcomes, such as `SHIPPED` **or** `PICKED_UP`. With collections, decide between `anyMatch` and `allMatch` according to the domain rule:

```java
// Only one item needs to be delivered.
items -> items != null && items.stream().anyMatch(ItemStatus::delivered)

// All items must be delivered, and the batch must not be empty.
items -> items != null && !items.isEmpty()
        && items.stream().allMatch(ItemStatus::delivered)
```

Do not omit `!items.isEmpty()` if an empty list does not count as complete: `Stream.allMatch(...)` returns `true` for an empty stream by vacuous truth.

More importantly, `Predicate` must inspect **the exact entity belonging to the scenario**. If you wait for the system-wide count of `PAID` orders to increase, another test could trigger the condition. Queries should filter by `orderId`, `batchId`, or a per-run correlation ID.

## 6. Properties of a Reliable Predicate

| Property | Meaning | Example |
| --- | --- | --- |
| **On-target** | `true` reflects the business requirement, not technical presence. | `status == PAID`, not `order != null`. |
| **Safe before data arrives** | `null`, `Optional.empty()`, intermediate records yield `false` appropriately. | `result != null && result.isComplete()`. |
| **Pure** | Does not write DB, publish events, invoke side-effecting logic, or mutate test variables. | `snapshot -> snapshot.done()`. |
| **Idempotent / repeatable** | The same state yields the same result; independent of timing, poll count, or randomness. | Compare data; never increment a counter inside the lambda. |
| **Scoped** | Tied to the ID and context of the triggered behavior. | `statusOf(orderId)` rather than `findLatestPaidOrder()`. |
| **Respects module boundaries** | Verified through an API permitted by the owning module. | `OrderQueries`, not importing another module's internal repository. |

### 6.1. Avoiding Side Effects in `Supplier` and `Predicate`

```java
// Bad: each poll mutates domain state itself.
() -> {
    orderService.markPaid(id);
    return orderQueries.statusOf(id);
}

// Bad: predicate modifies the very data it checks.
state -> {
    auditRepository.markVerified(id);
    return state.filter(s -> s == OrderStatus.PAID).isPresent();
}

// Good: Supplier only reads; Predicate only evaluates.
scenario.publish(new PaymentCaptured(id, "TX-209"))
        .andWaitForStateChange(
                () -> orderQueries.statusOf(id),
                state -> state.filter(s -> s == OrderStatus.PAID).isPresent())
        .andVerify(state -> assertThat(state).contains(OrderStatus.PAID));
```

In the final example, both lambdas only read and evaluate, so they can execute repeatedly while waiting. Side effects can alter event ordering, mask production bugs, and make tests non-reproducible.

### 6.2. Do Not Retain Stale Entities in Lambdas

```java
// Risky: `existing` may be a JPA entity loaded before the event.
Order existing = orderRepository.findById(id).orElseThrow();

scenario.publish(new PaymentCaptured(id, "TX-207"))
        .andWaitForStateChange(existing::isPaid, paid -> paid);
```

Reload state every time `Supplier` is invoked:

```java
scenario.publish(new PaymentCaptured(id, "TX-207"))
        .andWaitForStateChange(
                () -> orderRepository.findById(id),
                order -> order.filter(Order::isPaid).isPresent())
        .andVerify(order -> assertThat(order).isPresent());
```

This example uses a repository **inside the module owning the aggregate**. If the test lives in another module, use a public query service instead of depending directly on an internal repository. Even when re-invoking `findById`, JPA's persistence context may return a cached entity within a long-lived test transaction; in that case, design a way to re-read committed data using a projection or an appropriate transaction/persistence context.

## 7. `Predicate`, `andVerify`, and the Point-in-Time Question

Distinguish three questions:

1. **When to stop waiting?** Decided by `Predicate`.
2. **Once waiting stops, are the test expectations met?** Decided by the assertions in `andVerify`.
3. **Does the state remain valid afterward?** A single `true` from the predicate **does not prove** the state is durable.

For example, suppose a bug transitions an order briefly to `PAID` and then back to `AWAITING_PAYMENT`: a test waiting only for `status == PAID` can pass as soon as it sees the transient value. If a stable final state is required, identify a durable completion marker (such as a committed transaction reference, outbox confirmation, or terminal status), and also test invariants in an appropriate test. Do not assume `andWaitForStateChange` verifies state stability over a period of time.

In asynchronous systems, state must be read from a source that **can observe commits**. An entity managed in an old persistence context, snapshot-holding transaction isolation, caching, or read-replica lag can cause the predicate to keep returning `false`. A timeout is a signal to investigate the observation source and listener; increasing the wait duration will not fix a semantic bug.

## 8. Timeout Configuration and Handling Error States

An accurate predicate should be paired with a bounded wait duration. You can configure the limit before specifying the state-change condition:

```java
import java.time.Duration;

scenario.publish(new PaymentCaptured(id, "TX-208"))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forStateChange(
                () -> orderQueries.statusOf(id),
                state -> state.filter(s -> s == OrderStatus.PAID).isPresent())
        .andVerify(state -> assertThat(state).contains(OrderStatus.PAID));
```

`5` seconds is only illustrative and should be chosen based on the actual environment and test SLA. A scenario returning `false` continuously until the limit expires will time out. If a predicate throws an exception due to a programming error (`NullPointerException`, lazy loading outside a transaction, etc.), fix that bug; do not mask it with `Thread.sleep(...)`.

Different error cases require different strategies:

| Observed state | Suitable design | Reason |
| --- | --- | --- |
| Valid `PENDING` transitioning to `PAID`. | Wait for `status == PAID`. | `PENDING` is an intermediate state. |
| Terminal `FAILED` state alongside `PAID`. | Wait for either terminal state; assertion accepts only `PAID`. | Fails fast instead of waiting pointlessly until timeout. |
| Retries possible from `FAILED` to `PAID`. | Wait for the final completion state of the retry workflow. | Avoids stopping prematurely on a transient failure. |
| Result is an increasing counter. | Choose `>= target` or `== target` per the invariant. | Different conditions yield different test semantics. |
| System reads via cache/read model. | Wait on the right consumer API or committed source per test goal. | Prevents false negatives from reading the wrong data layer. |

## 9. Diagnosing Overly Broad, Overly Narrow, and Flaky Predicates

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Scenario exits wait immediately, then `andVerify` fails. | Predicate is too broad (`isPresent`, non-null, `count > 0`). | Check the exact expected enum/field/threshold. |
| Timeout even though event listener wrote data. | Supplier reads stale entity, wrong ID, cache, or transaction misses commit. | Compare DB and supplier output; fix the state reading path. |
| Timeout when state is already `PAYMENT_FAILED`. | Predicate only allows `PAID` while failure is terminal. | Consider waiting for any terminal state, then asserting expected outcome. |
| Test passes despite only partial processing. | `anyMatch` or `count > 0` used instead of full completion. | Use `allMatch` with a non-empty collection check, or exact count comparison. |
| CI passes/fails intermittently. | Overlapping test data across tests, timing, read-model lag. | Unique IDs, explicitly committed fixtures, proper timeouts, and test isolation. |
| Predicate fails with `NullPointerException`. | Value not yet present or DTO contains null fields. | Handle unready state with null-safe conditions. |

When debugging a timed-out test, collect three pieces of information: the scenario's `orderId` or correlation ID, the last state returned by the supplier, and listener processing/commit logs. If the DB state differs from the supplier's result, the issue usually lies in the query/transaction layer. If neither changed, inspect the event, handler, and business conditions.

## 10. Combining Quality Gates and Architectural Verification

In Spring Modulith, correct state-change tests alone are not enough to guarantee architectural boundaries. A predicate can be completely accurate while the test still depends on another module's `internal` repository. Therefore, the verification pipeline should include both:

- **Structural verification:** `ApplicationModules.of(MySpringBootApplication.class).verify()` to catch rule-violating module dependencies. When a project uses `@ApplicationModule(allowedDependencies = ...)` or `@NamedInterface`, those declarations define the allowed dependency APIs.
- **Behavioral verification:** `@ApplicationModuleTest` with `Scenario`, `Predicate`, and assertions on state observable after events.
- **Integration verification:** proper configuration of database, transactions, listeners, and read models so the state supplier reads real outcomes.

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void dependenciesFollowModuleBoundaries() {
        ApplicationModules.of(MySpringBootApplication.class).verify();
    }
}
```

`MySpringBootApplication` is an illustrative name; replace it with the real application configuration class. Include both architecture tests and state tests in the test task run by CI on pull requests. For Gradle projects, the command is typically `./gradlew test` if tests are configured in that task; do not assume every integration test is included in that task when a project uses a separate test suite.

## 11. Practice Exercises

**Exercise A — Avoiding `isPresent`:** Create an `AWAITING_PAYMENT` order and publish `PaymentCaptured`. Write two predicates: `(1) current -> current.isPresent()` and `(2) current -> current.filter(s -> s == PAID).isPresent()`. Observe why the first can stop immediately. Then re-run with the second.

**Exercise B — Success and failure states:** Simulate a flow where `PAID` and `PAYMENT_FAILED` are terminal states. Design a predicate that stops upon encountering either, while the assertion accepts only `PAID`. Explain how failing fast improves diagnostics.

**Exercise C — Multiple invariants:** Given a `PaymentView` containing `status`, `transactionId`, and `paidAt`. Create a buggy fixture that sets `status = PAID` without `paidAt`; write a predicate that **does not** consider it complete. Choose a query/projection or aggregate to read those properties in a single snapshot.

**Exercise D — All-items rule:** A batch must complete exactly `N` items. Compare `anyMatch`, `allMatch`, and `completedCount == N`; test an empty collection to observe the surprising behavior of `allMatch` when a non-empty check is missing.

**Passing criteria:** predicates express the domain-accurate final state, tolerate intermediate states, have no side effects, use the right ID, and read committed data; assertions are clear, and CI catches both behavioral regressions and module boundary violations.

## 12. Takeaways and References

In `Scenario.andWaitForStateChange(...)`, **the predicate is the formal definition of "reached the expected state"**. Making it too broad lets tests pass early; too narrow causes timeouts even after work finishes; depending on stale state makes tests flaky. Start from the domain contract, design an observable read source, and translate the requirement into a pure, testable boolean.

References:

- [Spring Modulith Reference – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): using `@ApplicationModuleTest`, `Scenario`, and waiting for state changes.
- [Spring Modulith Javadoc – `Scenario.When`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andWaitForStateChange(...)`, `forStateChange(...)` overloads, and wait configuration.
- [Spring Modulith Reference – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying dependency relationships between modules.
- [Java SE – `Predicate<T>`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/function/Predicate.html): functional interface contract and `and`, `or`, `negate` combinators.
