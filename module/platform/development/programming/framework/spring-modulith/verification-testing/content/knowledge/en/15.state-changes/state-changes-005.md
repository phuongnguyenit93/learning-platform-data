# Timeout When State Does Not Change in Spring Modulith Testing

## 1. Context and Objectives

In a Spring Modulith application, one module can request work in another module via application events. For example, the payment module publishes `PaymentCaptured`, and the order module receives the event and updates the status from `AWAITING_PAYMENT` to `PAID`. When the listener runs asynchronously or is bound to a transaction, the state at event publication time is not necessarily the final state.

Spring Modulith's `Scenario` supports testing this behavior through `andWaitForStateChange(...)`: repeatedly reading state and stopping when a business condition becomes true. A **timeout** occurs when that condition is not satisfied within the wait limit. It signals that the test did not observe the expected outcome, yet by itself it **does not determine** whether the cause is a broken listener, a slow database, or an incorrect state reader.

This lesson belongs to the *State change* chapter of `SPRING_MODULITH_VERIFICATION_TESTING`, practicing verification via `@ApplicationModuleTest`, events, the database, and integration, while combining module boundary verification using `ApplicationModules` and CI quality gates.

After this lesson, you will be able to:

- Explain why state fails to change within the wait limit and how timeouts are determined.
- Choose clear expected conditions, reliable state read sources, and bounded wait durations.
- Distinguish event-publishing, listener, transaction, data, and predicate faults using evidence.
- Design tests that avoid fixed sleeps, avoid false positives, and reduce CI flakiness.
- Handle terminal failure states that stop early instead of merely waiting until timeout.

## 2. What Does a State-Change Timeout Actually Mean?

A scenario has three sequential parts: **triggering behavior**, **reading current state**, and **evaluating whether the target condition is met**.

```java
scenario.publish(new PaymentCaptured(orderId, "TX-001"))
        .andWaitForStateChange(
                () -> orderQueries.statusOf(orderId),
                state -> state.filter(s -> s == OrderStatus.PAID).isPresent())
        .andVerify(state -> assertThat(state).contains(OrderStatus.PAID));
```

In this example:

1. `publish(...)` produces a stimulus via a domain event.
2. `Supplier` reads the `Optional<OrderStatus>` value through a query API.
3. `Predicate` returns `true` **only when** the value inside the `Optional` is `PAID`.
4. If the predicate is not yet true and time remains, waiting continues observing.
5. If the predicate is true, `andVerify(...)` runs with the achieved value. If time expires beforehand, the scenario fails with a timeout.

The diagram shows the two exit paths:

```mermaid
flowchart TD
    A["Scenario: publish / stimulate"] --> B["Listener or service triggered"]
    A --> C["Supplier reads current state"]
    B --> D[("Database / read model")]
    C --> D
    D --> E{"Predicate true?"}
    E -->|"Yes"| F["andVerify and finish"]
    E -->|"Not yet, time left"| C
    E -->|"Time expired"| G["Timeout: test fails"]
```

Not every read has to return the same value: state can move from `AWAITING_PAYMENT` to `PROCESSING` and then `PAID`. The predicate only needs to recognize the valid target. If state stays at `AWAITING_PAYMENT`, or only transitions to an unaccepted state, waiting expires.

**A timeout has at least three distinct possibilities:** the system did not produce the new state; the state was produced but the supplier cannot see it; or the state appeared but the predicate does not recognize it. Therefore, increasing the timeout is not the default fix.

### 2.1. Distinguishing Three Types of Timeout

| Timeout | Scope | Meaning when triggered |
| --- | --- | --- |
| **State-change timeout** of `Scenario` | Waiting on the state predicate. | The target condition was not observed within the configured time. |
| **Test-method timeout** of JUnit or test framework | Limit on total method execution time. | The entire test exceeded its budget, possibly due to setup, DB, deadlock, or waiting for state. |
| **Job timeout** of CI | Limit on the entire job/pipeline. | The job was terminated, likely without specific assertion failure reports. |

Budget timeouts so that the state-change timeout fires **before** the overall test and CI job limits. This ensures failure messages reflect the exact violated condition rather than simply seeing a killed job. Do not apply an identical timeout value across all layers.

## 3. Common Mistakes: Asserting Too Early or Fixed Sleeping

When a listener runs asynchronously, checking immediately after publish introduces a race condition:

```java
eventPublisher.publishEvent(new PaymentCaptured(orderId, "TX-002"));

// May read before the listener finishes updating and committing.
assertThat(orderQueries.statusOf(orderId))
        .contains(OrderStatus.PAID);
```

This test may pass when the listener is fast yet fail when the CI runner is busy. A seemingly convenient fix is:

```java
eventPublisher.publishEvent(new PaymentCaptured(orderId, "TX-003"));
Thread.sleep(2000);
assertThat(orderQueries.statusOf(orderId))
        .contains(OrderStatus.PAID);
```

However, a fixed 2-second sleep cannot distinguish a listener that finished in 50 ms from one that completely failed. If the work takes more than 2 seconds, the test still fails; if it finished early, the test wastes time.

For asynchronous behavior, conditional waiting allows finishing as soon as the target state is reached, while placing a bound so it does not wait forever. **Timeout is the fault-detection boundary**, while the predicate is the success condition. Both must be designed intentionally.

## 4. Integration Example: Waiting for `PAID` with an Explicit Timeout

Assume the system has an `OrderStatus` enum, a `PaymentCaptured` event, and a public `OrderQueries` API. These types belong to the illustrative application, **not** components auto-generated by Spring Modulith. `public` declarations should be placed in separate Java files in a real project:

```java
import java.util.Optional;
import java.util.UUID;

public enum OrderStatus {
    AWAITING_PAYMENT, PROCESSING, PAID, PAYMENT_FAILED
}

// Separate Java file:
public record PaymentCaptured(UUID orderId, String transactionId) {}

// Separate Java file:
public interface OrderQueries {
    Optional<OrderStatus> statusOf(UUID id);
}
```

Test using `Scenario`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderStateTimeoutTests {

    @Autowired OrderQueries orderQueries;
    @Autowired OrderFixture fixture;

    @Test
    void paymentEventuallyMarksOrderPaid(Scenario scenario) {
        // Application-provided fixture; creates data and commits.
        UUID orderId = fixture.awaitingPaymentAndCommit();

        assertThat(orderQueries.statusOf(orderId))
                .contains(OrderStatus.AWAITING_PAYMENT);

        scenario.publish(new PaymentCaptured(orderId, "TX-004"))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(
                        () -> orderQueries.statusOf(orderId),
                        current -> current.filter(
                                status -> status == OrderStatus.PAID).isPresent())
                .andVerify(current ->
                        assertThat(current).contains(OrderStatus.PAID));
    }
}
```

`OrderFixture`, `awaitingPaymentAndCommit()`, `PaymentCaptured`, and `OrderQueries` are hypothetical contracts to be implemented in the application. The example uses `andWaitAtMost(Duration)` followed by `forStateChange(...)` to express a scenario with an explicit wait limit. `5` seconds is only illustrative, not a mandatory standard timeout.

**Why this test is more reliable:**

- The starting point `AWAITING_PAYMENT` is persisted and verified before triggering the event.
- The test tracks **the exact order** via `orderId`, avoiding collisions with other tests.
- Every time the supplier is invoked, it re-queries state without holding a stale Java entity.
- The predicate checks for `PAID`, rather than merely seeing a present `Optional`.
- `andVerify` runs only once the wait condition is met, keeping assertions focused on the business result.

An `@ApplicationModuleTest` does not automatically start every module in the system. For the example to actually run, the listener must be inside the module test scope or configured via appropriate dependencies/bootstrap mode. If the handler requires another module that is not included in the context, a timeout is expected even when production code is correct.

### 4.1. A Timeout Is Not a Post-Condition Assertion Failure

If the predicate returns `false` throughout the wait window, the scenario times out and never reaches the verification callback. If the predicate returns `true` for the wrong state, the callback can run prematurely and the **assertion fails**, which is a different kind of failure.

Example of an overly broad condition:

```java
scenario.publish(new PaymentCaptured(orderId, "TX-005"))
        .andWaitForStateChange(
                () -> orderQueries.statusOf(orderId),
                state -> state.isPresent()) // Wrong: order exists from the start!
        .andVerify(state -> assertThat(state).contains(OrderStatus.PAID));
```

This test can fail **immediately**, without even waiting until timeout, because `Optional.of(AWAITING_PAYMENT)` already satisfies `isPresent()`. Therefore, before increasing wait time, check whether the predicate expresses the exact domain goal.

## 5. Categories of Causes When State Does Not Change

| Cause category | Observable symptom | Evidence to look for |
| --- | --- | --- |
| Event not published via real path | No publish logs or correlation ID. | Check triggering action, inputs, and event type. |
| Listener missing from test context | Publish finishes but handler never runs. | Check `@ApplicationModuleTest` scope, bootstrap/dependencies, and bean config. |
| Listener throws or rejects handling | Error logs, exceptions, validation failures. | Check exceptions, retries, event filters, and transaction rollbacks. |
| Transaction not committed | Handler calls repository, yet reader sees nothing. | Check `@Transactional`, `AFTER_COMMIT`, propagation, and commit timing. |
| Wrong query key or event ID | Another record updates; test always reads old record. | Compare `orderId`/correlation ID across event, handler, and supplier. |
| State read source is stale | Database is `PAID` yet supplier keeps returning `AWAITING_PAYMENT`. | Check persistence context, cache, isolation level, read replica. |
| Predicate can never be true | State moves to another target or condition is too strict. | Log observed states and compare against state transition rules. |
| Processing infrastructure too slow | Final state eventually appears, but frequently misses CI limit. | Measure actual latency; check DB load, queues, and commit timing. |

Two failures that look very similar on the surface are **no update occurred** and **update occurred but reads cannot see it**. Do not conclude a handler never ran based solely on a timeout.

### 5.1. Events, Listeners, and Module Scope

First, check whether the event actually reaches the listener. `Scenario.publish(...)` triggers event publication inside the test context; it does not prove that a listener in another module was loaded.

In a Modulith application, each module has boundaries and declared dependencies. If the listener lives outside the bootstrapped module, expand the test scope via Spring Modulith configuration or use an appropriate integration test. Do not fix the test by injecting an `internal` repository from another module, as doing so can introduce invalid architectural dependencies.

### 5.2. Asynchronous Listeners and Post-Commit Processing

In Spring, a listener can execute via `@Async` or `@TransactionalEventListener(phase = AFTER_COMMIT)`. The two mechanisms mean different things:

- `@Async` can move execution to another thread; the publish call does not guarantee that thread has finished.
- `AFTER_COMMIT` binds event reception to the commit phase of the transaction containing the event. If the transaction does not commit or no suitable transaction exists, the handler may not execute as expected. Behavior without a transaction also depends on the `fallbackExecution` setting.
- If the listener writes after the publisher commits, that write operation needs its own suitable transaction rather than relying on the publisher's already-completed transaction.

An illustrative listener example:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

// This method lives in a Spring bean.
@Async
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(PaymentCaptured event) {
    // Call a service with its own write transaction via a Spring-managed bean.
    orderApplicationService.markPaid(
            event.orderId(), event.transactionId());
}
```

The project must enable the corresponding async support, ensure the event is published in a proper transaction, and define where data commits. When encountering a timeout, verify these conditions before concluding the wait limit is too short.

### 5.3. Supplier Reading a Stale Entity

An incorrect example:

```java
Order cached = orderRepository.findById(orderId).orElseThrow();

scenario.publish(new PaymentCaptured(orderId, "TX-006"))
        .andWaitForStateChange(cached::isPaid, paid -> paid);
```

`cached` was loaded before the event. When a handler in another thread/transaction commits, this Java object can still retain the old state. The supplier is called repeatedly yet keeps querying **the exact same object**, causing a timeout even though the database is already updated.

A better way to observe:

```java
scenario.publish(new PaymentCaptured(orderId, "TX-006"))
        .andWaitForStateChange(
                () -> orderQueries.statusOf(orderId),
                status -> status.filter(s -> s == OrderStatus.PAID).isPresent())
        .andVerify(status -> assertThat(status).contains(OrderStatus.PAID));
```

Even when the supplier re-calls `repository.findById(...)`, JPA's first-level cache inside a long-lived persistence context can still return the managed entity. Structure committed fixtures, pick a query projection or query service that sees committed state, and verify isolation and caching in the test environment.

### 5.4. Predicate Demanding an Unreachable State

Suppose `PaymentCaptured` only transitions `AWAITING_PAYMENT -> PAID`, while the test waits for `CANCELLED`. This timeout indicates a **wrong condition**, unrelated to handler speed.

Similarly, waiting for `completedCount == 100` is wrong if the system processes 101 items under an "at least 100" rule. Conversely, `>= 100` is too broad when the domain requires **exactly 100**. The predicate must match the real invariant and permitted terminal states.

## 6. Choosing the Right Timeout: An Evidence-Based Budget

The wait duration should be long enough for the system to finish under normal conditions, yet short enough to detect failures before wasting CI resources. There is no universal 1-, 5-, or 30-second threshold that fits every scenario.

Consider:

1. **Legitimate domain latency:** synchronous work, background jobs, or read models updated via a broker?
2. **Test infrastructure:** embedded database, Testcontainers, queues, startup and executor latency.
3. **Empirical data:** latency distribution across stable CI runs, especially legitimate slower runs.
4. **Total suite budget:** many tests waiting 30 seconds on failure can substantially lengthen the pipeline.
5. **Debuggability:** the scenario timeout must trigger before the CI job is killed.

| Strategy | Outcome | Recommendation |
| --- | --- | --- |
| `Thread.sleep(5000)` then assert | Waits a full 5 seconds even when state arrives early. | Avoid for pollable state. |
| Ultra-short timeout tuned to local laptop | Fails easily under CI load or scheduler shifts. | Avoid unmeasured thresholds. |
| Very long timeout to "make tests pass" | Masks real bugs, slows down feedback. | Diagnose root cause before increasing. |
| State polling with timeout based on valid latency | Exits early when reached; reports failure on expiry. | Fits `Scenario`. |

If you want to configure a specific threshold in a scenario, the `andWaitAtMost(...)` plus `forStateChange(...)` pattern states intent clearly:

```java
import java.time.Duration;

scenario.publish(new PaymentCaptured(orderId, "TX-007"))
        .andWaitAtMost(Duration.ofSeconds(8))
        .forStateChange(
                () -> orderQueries.statusOf(orderId),
                state -> state.filter(s -> s == OrderStatus.PAID).isPresent())
        .andVerify(state -> assertThat(state).contains(OrderStatus.PAID));
```

8 seconds merely illustrates a scenario-specific policy. When a real timeout happens, prioritize measuring and fixing the root cause rather than blindly bumping from 8 to 15 to 30 seconds.

## 7. If State Ends in Failure: Don't Just Wait Until Timeout

A business flow may lead to two terminal states: `PAID` (success) and `PAYMENT_FAILED` (failure). If the test only waits for `PAID`, it will time out even after the handler finished and determined payment failed. That result does not clearly distinguish a **business failure** from a **listener that never ran**.

You can stop once **any terminal state** is observed, then use the assertion to require the desired outcome:

```java
scenario.publish(new PaymentCaptured(orderId, "TX-008"))
        .andWaitForStateChange(
                () -> orderQueries.statusOf(orderId),
                state -> state.filter(s ->
                        s == OrderStatus.PAID
                        || s == OrderStatus.PAYMENT_FAILED).isPresent())
        .andVerify(state ->
                assertThat(state).contains(OrderStatus.PAID));
```

If `PAYMENT_FAILED` is seen, waiting stops and the assertion fails immediately, yielding much clearer feedback than a timeout. Apply this only when `PAYMENT_FAILED` is truly a terminal state. With a retry mechanism that can recover from `PAYMENT_FAILED` to `PAID`, this stopping condition would exit too early.

**Do not throw assertions directly inside the predicate** to flag intermediate states. The predicate should return a boolean on the current state; assertions or terminal outcome checks belong in `andVerify`.

## 8. Evidence-Based Timeout Diagnosis Workflow

When a test fails to see state change, inspect in this order:

1. **Verify input data.** Is the record in the starting state? Did the fixture commit? Is `orderId` fresh and unique to this test?
2. **Verify the stimulus.** Right event class, right ID, right trigger conditions? Did `publish`/`stimulate` invoke the intended domain path?
3. **Verify the listener.** Is the listener in the test context, Spring-managed, and not filtered out by conditions? For `@Async`, is the executor enabled?
4. **Verify the transaction.** Did the handler throw, roll back, or stall before commit? For `AFTER_COMMIT`, did the originating transaction commit?
5. **Verify the database/primary state.** Does a direct diagnostic query show the record updated? Was the right business ID written?
6. **Verify the supplier.** Does the polled value match the committed database? Is a cache, persistence context, or read replica causing lag?
7. **Verify the predicate.** Did the observed state actually fail to reach the goal, or is the wait condition wrong/too strict?
8. **Evaluate timing.** Only when the pipeline behaves correctly yet experiences legitimate latency should you consider tuning the timeout.

You can use the following decision table:

| Event/handler | Database | Supplier | Most likely cause |
| --- | --- | --- | --- |
| Handler not seen | Unchanged | Unchanged | Event did not arrive, context lacks listener, or `AFTER_COMMIT` did not fire. |
| Handler errors/rolls back | Unchanged | Unchanged | Business processing or transaction failed. |
| Handler completed | Updated | Still old | State reader layer, cache, transaction isolation, or wrong ID. |
| Handler completed | Updated | Sees target | Predicate too strict/wrong type; or waiting on a different state. |
| Handler legitimately slow | Updates after timeout | Sees target late | Wait threshold too low or unstable test infrastructure. |

When logging, prioritize **correlation ID, event publish timestamp, handler commit timestamp, last state read by supplier, and configured timeout**. Avoid logging sensitive payment data. Identifier-linked diagnostic logging pinpoints root causes much faster than re-running tests hoping for a pass.

### 8.1. Parallel Execution Pitfalls

Two tests sharing the same `orderId` or static fixture can interfere with each other. One test might observe another test's data and falsely pass, or have its state unexpectedly altered. Assign a fresh ID per scenario, isolate data, clean up after tests properly for async transactions, and do not rely on test rollback to automatically undo commits made on other threads.

## 9. Placing Timeouts Within Modulith Architectural Boundaries

A test waiting only for `PAID` does not prove inter-module dependencies are valid. For instance, a test can observe state changes while application code still imports a repository from another module's `internal` package.

To preserve boundaries:

- When testing inside the module that owns the state, you may use an appropriate repository of that module.
- When testing from another module, prefer a public query API or permitted named interface; never reach into an internal repository just to avoid a timeout.
- If the listener resides in another module, review `@ApplicationModuleTest`'s bootstrap mode/dependencies; use broader-scoped integration tests when needed.
- Verify architectural structure alongside behavioral tests.

Example boundary check:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleBoundariesTest {

    @Test
    void verifiesDependencies() {
        ApplicationModules.of(MySpringBootApplication.class).verify();
    }
}
```

`MySpringBootApplication` is an illustrative application class. Depending on the application, `@ApplicationModule(allowedDependencies = ...)` and `@NamedInterface` can declare/restrict permitted dependencies. Invalid dependencies and state-change timeouts are **two distinct classes of defects** requiring two complementary checks.

## 10. Quality Gate in CI

A useful quality gate provides clear feedback when state fails to reach its target. Suggested verification sequence:

1. Run `ApplicationModules.verify()` tests to catch dependency violations and internal module access.
2. Run `@ApplicationModuleTest` with event and state-change tests using isolated input data.
3. Provision test infrastructure matching the contract under test: database, async listeners, executors, broker/read models if applicable.
4. Configure evidence-based state-change timeouts and ensure test reports are archived on failure.
5. Let failing test exit codes block merges/quality gates; do not enable unconditional retries to hide flaky tests.

In a Gradle project with tests configured in the `test` task, an example command is:

```bash
./gradlew test
```

If integration tests use a separate task or test suite, CI must run that task too. Bounded timeouts, accurate predicates, and contextual logs help distinguish **business regressions** from **environment incidents**. Do not raise CI limits across the board just because of one flaky test.

## 11. Practice Exercises and Evaluation Scenarios

**Exercise A — Reproduce a timeout:** create a test publishing `PaymentCaptured` while intentionally disabling the handler in the exercise environment. Use `andWaitAtMost(Duration.ofSeconds(2))` and `forStateChange(...)` to observe a bounded failure. Re-enable the handler and verify the test passes once state reaches `PAID`.

**Exercise B — Supplier reading the wrong ID:** create two orders with distinct IDs; the event updates order A, while the supplier intentionally reads order B. Confirm the timeout is caused by the **wrong observation key**, then fix it to A and re-run.

**Exercise C — Database state vs. cache:** retain an entity before the event and use a method reference as the supplier. Compare with a query service reading committed state. Explain why invoking the supplier repeatedly does not help if it keeps reading the same stale object.

**Exercise D — Wrong wait condition:** test expects `PAID`, yet the predicate is `isPresent()`; describe why the assertion callback fails immediately. Then update the predicate to wait properly for `PAID` and check `PAYMENT_FAILED` as a terminal state.

**Exercise E — Timeouts in CI:** collect timings from event publication to observing the new state across multiple runs. Propose an appropriate budget from the data and verify that JUnit/CI limits exceed the scenario timeout.

**Exercise F — Architecture protection:** place an `ApplicationModules.of(...).verify()` test alongside the state-change test. Try introducing a disallowed dependency between two modules on a practice branch, verify the gate catches it, then revert the change.

Completion criteria:

- Tests explicitly define initial state, target state, and deadline to reach the target.
- `Thread.sleep` is never used to guess completion timing.
- The supplier reads committed state, and the predicate succeeds only on the right business condition.
- On timeout, you can trace the investigation path: event → listener → transaction → database → supplier → predicate.
- CI detects both state-change failures and module boundary violations.

## 12. Takeaways and References

A timeout from `andWaitForStateChange(...)` means that **within the allowed window, the test has not yet observed the expected state condition**. To fix the real cause, inspect both the state-producing path, the state-reading path, and the wait condition. Set bounded timeouts based on valid behavior; separate terminal failure states from lack of progress; and use dedicated architectural verification to prevent invalid cross-module dependencies.

References:

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and state changes.
- [Spring Modulith Javadoc — Scenario.When](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): wait steps and scenario timeout configuration.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and module dependencies.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and transaction behavior.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Async` and executor mechanisms.
