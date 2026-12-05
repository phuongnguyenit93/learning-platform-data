# `andWaitForStateChange`: Tracking State Changes in Spring Modulith

## 1. Objectives and Context

In a Spring Modulith application, modules typically coordinate via **application events**. One module publishes an event; another module handles it, updates the database, or changes business state. If the listener runs asynchronously or executes after the transaction commits, an assertion immediately after publishing the event may see stale state. Using `Thread.sleep(...)` to wait only makes tests slow, flaky, and dependent on CI runner speed.

The `andWaitForStateChange(...)` method on `Scenario.When` solves this problem by **repeatedly reading the observed state until the completion condition is satisfied or the timeout expires**. It belongs to the `org.springframework.modulith.test.Scenario` API and is commonly used in integration tests with `@ApplicationModuleTest`.

After this lesson, you will be able to:

- Distinguish between *having published an event* and *the business state having actually changed*.
- Write a `Scenario` that triggers behavior and then waits for a specific state, even with asynchronous processing.
- Understand which values are treated as success by default and when you must provide a custom `Predicate`.
- Tune timeouts, verify results after waiting, and diagnose flaky tests.
- Place state-change tests into a quality gate alongside module boundary verification with `ApplicationModules`.

> Scope: this lesson focuses on **state changes observable from a module**. It belongs to the testing side of `SPRING_MODULITH_VERIFICATION_TESTING`: verifying behavior through `@ApplicationModuleTest`, events, and the database, while combining architectural checks to prevent invalid dependencies and regressions in CI.

## 2. A Typical Scenario

Suppose the `payment` module publishes a `PaymentCaptured(orderId)` event after capturing payment. The `order` module receives the event and updates the order status from `AWAITING_PAYMENT` to `PAID`.

```mermaid
flowchart LR
    A["Test: order is AWAITING_PAYMENT"] --> B["Scenario.publish(PaymentCaptured)"]
    B --> C["Listener handles event"]
    C --> D["Persists PAID status"]
    B --> E["andWaitForStateChange: reads status via API"]
    D --> E
    E -->|"Predicate = true"| F["andVerify: asserts PAID"]
    E -->|"Timeout expires"| G["Test fails"]
```

The key is that the test observes state through a **module query API** (for example, `OrderQueryService.statusOf(orderId)`). It does not need to call the listener directly or read another module's table. This approach both respects architectural boundaries and reflects behavior that external consumers of the module can actually use.

A successful `publish(...)` call only indicates that the trigger action ran; it **does not prove** that event handling, commit, and state update have completed. `andWaitForStateChange(...)` ties the trigger process to a business-meaningful completion condition.

## 3. API Structure and Semantics

A scenario has three parts:

```java
scenario.publish(new SomeDomainEvent(...))          // 1. Trigger behavior
        .andWaitForStateChange(                      // 2. Re-read state
                () -> queryService.findState(...),
                state -> /* condition is met */)
        .andVerify(state -> /* assertion */);       // 3. Verify result
```

`Scenario` is injected into the test as a `@Test` method parameter within an `@ApplicationModuleTest` context. You can also start with `scenario.stimulate(...)` when you want to invoke a business method instead of publishing an event directly.

| Component | Role | Notes |
| --- | --- | --- |
| `publish(event)` | Publishes an event as the scenario input. | Suitable for testing a module's reaction to an event. |
| `stimulate(supplier)` | Invokes an application behavior as the input. | Useful when you want to test via a business API. |
| `andWaitForStateChange(Supplier<S>)` | Repeats the state read and uses the default success criteria. | `Supplier` must **only observe**, without causing state changes. |
| `andWaitForStateChange(Supplier<S>, Predicate<? super S>)` | Waits until the read result satisfies a custom condition. | Use when you need to distinguish intermediate states from the target state. |
| `andVerify(Consumer<S>)` | Runs assertions on the accepted state result. | This assertion only runs **after** the wait condition succeeds. |
| `andWaitAtMost(Duration)` or `customize(...)` | Sets the wait limit for the scenario. | Choose a threshold appropriate for actual processing and the CI environment. |

### 3.1. Default Completion Condition

With the overload that only takes a `Supplier`, Spring Modulith treats the following values as completion signals:

| Result of `Supplier` | Met by default? | Explanation |
| --- | --- | --- |
| `null` | No | No result observed yet. |
| `Optional.empty()` | No | No value present yet. |
| `Optional.of(value)` | Yes | Only checks **presence of a value**, not its content. |
| `Boolean.FALSE` / `false` | No | Condition state is still false. |
| `Boolean.TRUE` / `true` | Yes | Condition is true. |
| `0`, empty string, empty list, or a non-`null` object | Yes | Non-`null` values are accepted; magnitude, size, or properties are not inspected. |

**Common pitfall:** `orderQueries.statusOf(id)` returns `Optional.of(AWAITING_PAYMENT)` from the start. If you use the default overload, waiting terminates immediately because the `Optional` already holds a value, and then `andVerify` discovers it is not yet `PAID`. It does not keep waiting after the assertion fails.

Therefore, when the target state is the content of an object, an `Optional`, a count, or a collection, use the overload with a `Predicate` to describe **precisely** the state to reach.

## 4. Integration Example: Waiting for an Order to Transition to `PAID`

Here is a Java example modeled closely after a real project. Assume the `order` module already provides `OrderQueryService.statusOf(UUID)` returning `Optional<OrderStatus>`, has an `OrderStatus` enum with `AWAITING_PAYMENT` and `PAID`, and has a listener handling `PaymentCaptured`. `OrderTestData` is a project fixture used to create an initial order and **commit** the data before starting the scenario. Replace these illustrative domain/fixture types with the components present in your application.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderPaymentStateTest {

    @Autowired OrderQueryService orderQueries;
    @Autowired OrderTestData testData;

    @Test
    void paymentCapturedChangesOrderStateToPaid(Scenario scenario) {
        UUID orderId = testData.createAwaitingPaymentAndCommit();

        // Confirm the fixture's starting state.
        assertThat(orderQueries.statusOf(orderId))
                .contains(OrderStatus.AWAITING_PAYMENT);

        scenario.publish(new PaymentCaptured(orderId))
                .andWaitForStateChange(
                        () -> orderQueries.statusOf(orderId),
                        status -> status.filter(s -> s == OrderStatus.PAID).isPresent())
                .andVerify(status ->
                        assertThat(status).contains(OrderStatus.PAID));
    }
}
```

**Actual execution flow:**

1. The fixture creates an order record in the `AWAITING_PAYMENT` state and commits; the initial assertion confirms the starting point.
2. `scenario.publish(new PaymentCaptured(orderId))` dispatches the event into the test's application context. The listener may handle it synchronously or asynchronously depending on configuration.
3. The `Supplier` reads `statusOf(orderId)` repeatedly as needed. `Optional.of(AWAITING_PAYMENT)` **does not** satisfy the predicate; only `Optional.of(PAID)` does.
4. `andVerify(...)` receives the exact result of the read that satisfied the condition for final verification. If the condition is not met within the allowed time, the scenario fails due to timeout.

The most important part is the `Predicate`: the wait targets a **specific business state**, rather than stopping as soon as the order is found.

### 4.1. When Can the Default Overload Be Used?

If the query method only returns `true` when actually complete, it can be written more concisely:

```java
scenario.publish(new PaymentCaptured(orderId))
        .andWaitForStateChange(() -> orderQueries.isPaid(orderId))
        .andVerify(isPaid -> assertThat(isPaid).isTrue());
```

Here `isPaid` has type `boolean` or `Boolean`, returning `false` when unpaid and `true` when paid. If the method returns an `int`, `List`, or a non-`null` object in both states, **do not** use the default overload to express the completion condition.

### 4.2. Setting Timeouts Intentionally

Integration environments typically require an explicit wait time limit. You can configure it before the read operation:

```java
import java.time.Duration;

scenario.publish(new PaymentCaptured(orderId))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forStateChange(
                () -> orderQueries.statusOf(orderId),
                status -> status.filter(s -> s == OrderStatus.PAID).isPresent())
        .andVerify(status -> assertThat(status).contains(OrderStatus.PAID));
```

After `andWaitAtMost(...)`, the `forStateChange(...)` API expresses the same expectation as `andWaitForStateChange(...)`. You can also use `customize(conditionFactory -> conditionFactory.atMost(Duration.ofSeconds(5)))` when more flexible Awaitility configuration is needed. Do not pick an arbitrarily low timeout: consider event processing time, the database, the CI environment, and the desired reliability of the test.

### 4.3. Counts or Aggregate Object States

For counts, `0` is non-`null`, so the default overload would finish too early:

```java
scenario.publish(new ItemsImported(batchId))
        .andWaitForStateChange(
                () -> importQueries.countCompletedItems(batchId),
                completed -> completed >= expectedCount)
        .andVerify(completed -> assertThat(completed).isGreaterThanOrEqualTo(expectedCount));
```

For an object like `OrderSummary`, you must also check the property representing completion:

```java
scenario.publish(new PaymentCaptured(orderId))
        .andWaitForStateChange(
                () -> orderQueries.summaryOf(orderId),
                summary -> summary != null && summary.status() == OrderStatus.PAID)
        .andVerify(summary -> assertThat(summary.status()).isEqualTo(OrderStatus.PAID));
```

The examples above illustrate how to choose a `Predicate`; event names, query APIs, and data types are hypothetical domain contracts.

## 5. Designing State Observation Aligned with Module Boundaries

`andWaitForStateChange` is a wait mechanism at the **behavioral testing** level. In Spring Modulith, a well-designed wait should also help catch defects right at module boundaries:

- **Read through the public API of the module under test**: use query services, application services, or permitted named interfaces. Avoid having tests bypass multiple layers and depend directly on another module's internal entities or repositories.
- **Prepare initial state that is persisted and committed**: especially when the listener uses `@TransactionalEventListener(phase = AFTER_COMMIT)`. If the transaction does not commit or the fixture remains inside an unfinished transaction, the listener may not be triggered as expected.
- **Ensure the query sees fresh data**: avoid holding stale entities in the test's persistence context. Use a read approach aligned with the module's actual transaction and persistence mechanism.
- **Separate triggering from observation**: the `Supplier` must be safe to invoke repeatedly. Do not put `save(...)`, `publish(...)`, HTTP command calls, or side-effecting operations inside the supplier.
- **Scope the integration scenario**: `@ApplicationModuleTest` bootstraps the module and its configured dependencies. Ensure the beans, event listeners, and database/test infrastructure required for the scenario are actually present in the test context.

A test observing the `PAID` state does not prove that all modules obey dependency rules. That requires dedicated architectural verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(MySpringBootApplication.class).verify();
    }
}
```

Combining `ApplicationModules.verify()` with rules such as `@ApplicationModule(allowedDependencies = ...)` and `@NamedInterface` (when used by the project) helps catch invalid dependencies at the structural level; `@ApplicationModuleTest` plus `andWaitForStateChange` helps catch regressions at the behavioral and data level. These two layers of protection address different classes of defects.

## 6. Comparison with Event Waiting and Other Testing Approaches

| Testing approach | When to use | Limitations to note |
| --- | --- | --- |
| `andWaitForStateChange(...)` | The expected outcome is persisted state or a queried value. | Requires the right `Predicate`, data observability, and consistent transactions. |
| `andWaitForEventOfType(...).matching(...).toArriveAndVerify(...)` | The **published event itself** is the outcome to verify. | Event arrival does not necessarily mean database updates have finished. |
| Assertion immediately after `publish(...)` | The processing flow is guaranteed synchronous and state is updated before the method returns. | Error-prone with asynchronous listeners and post-commit processing. |
| `Thread.sleep(...)` then assertion | Almost never recommended for observable wait conditions. | Slow when state is reached early; flaky when CI runners are slow. |

If the business requirement is "published `OrderPaid`", verifying the event is appropriate. If the requirement is "the module's API returns the order in `PAID` status", verifying the state change expresses the goal more accurately. For critical integration flows, you can verify both events and state in appropriate cases without conflating the two completion signals.

## 7. Diagnosing Common Failures

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `andVerify` sees the old state immediately. | `Supplier` returns a pre-existing object/`Optional`, causing the default condition to succeed prematurely. | Use the `(Supplier, Predicate)` overload targeting the specific final state. |
| Timeout expires even though listener logs show execution. | Listener failed, transaction rolled back, data not committed, wrong `orderId`, or query cannot see the new record. | Check logs, transactions, correlation IDs, and the data read path. |
| Test passes locally but fails in CI. | Timeout too low; timing or external infrastructure dependency; unisolated fixtures. | Set a reasonable timeout, isolate data, remove `Thread.sleep`, and use stable test infrastructure. |
| Test passes even though the target state was not reached. | Returns `int`, collection, string, or non-`null` object; default condition is too broad. | Write a predicate checking the actual target value or property. |
| `AFTER_COMMIT` event causes no change. | Transaction did not commit, or test wrapped in `@Transactional` does not end like the production flow. | Prepare committed fixtures; inspect how `Scenario` triggers work and the listener's transaction boundaries. |
| Tests interfere with each other when run in parallel. | Reusing the same ID or long-lived data; supplier reads records from another run. | Unique IDs per test, independent fixtures, and proper cleanup. |

When a timeout occurs, prioritize inspecting the **last observed state**, listener logs, and transactions to identify the real fault. Increasing the timeout only helps if the system is correct but needs more time; it will not fix missing commits or wrong predicates.

## 8. Integrating into the CI Quality Gate

A Spring Modulith verification pipeline should run both architectural tests and integration tests on every pull request. For example, with a Gradle project whose `test` task includes the JUnit tests above:

```bash
./gradlew test
```

With Maven, the equivalent command is typically `./mvnw test`. The database and supporting services for the test environment must be provisioned according to the project's setup (such as Testcontainers or an isolated test database). The build must return a non-zero exit code when module boundary verification, assertions, or scenario timeouts fail; CI uses that exit code to block regressions.

For the tests to provide real value as a quality gate:

1. Clearly define the initial state and target state; use fresh test data for each run.
2. Trigger via public APIs or events matching how modules actually communicate.
3. Use a business-meaningful `Predicate`; do not treat "object exists" as proof of "completed".
4. Read state through the module's interface; inspect timeouts and logs on failure.
5. Run both `ApplicationModules.verify()` and `@ApplicationModuleTest` in CI, and verify `allowedDependencies` rules if configured.

## 9. Self-Verification Exercises

**Exercise A – Order state:** write a test for the `PaymentCaptured` event, with a fixture in `AWAITING_PAYMENT`, then wait for `PAID`. Try removing the custom `Predicate` while `statusOf(id)` already returns a value from the start; observe why the test fails early. Restore the predicate and confirm the test passes.

**Exercise B – Verifying a background process:** simulate an event requesting the import of a batch containing multiple items. Have an API return the number of completed items and use the predicate `completed == expectedCount`. Try setting an overly short wait threshold to inspect the timeout message; then adjust it to match realistic processing time.

**Exercise C – Architecture protection:** place an `ApplicationModules.of(...).verify()` test alongside the two tests above. Experimentally introduce a dependency on an internal package of another module on a test branch and verify that the quality gate reports a structural error; revert this change after testing.

**Completion criteria:** tests express the exact target state, remain stable across repeated runs, avoid `Thread.sleep(...)`, and CI catches both behavioral bugs and architectural boundary violations.

## 10. Takeaways and References

`andWaitForStateChange` enables testing **observable outcomes**, not just that an event was sent. The input is a triggering action; the wait condition is a repeated read; `andVerify` confirms the achieved result. When state lives inside an `Optional`, an object, or a count, **actively defining a `Predicate` for the final state** is what determines test quality.

- [Spring Modulith Reference – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): how to use `Scenario`, state changes, and timeout configuration.
- [Javadoc `Scenario.When`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andWaitForStateChange` overloads, default acceptance criteria, `forStateChange`.
- [Javadoc `Scenario.When.StateChangeResult`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.StateChangeResult.html): `andVerify(...)` callback and follow-up verification options.
