# Timeouts in scenarios

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, an application event can trigger synchronous or asynchronous listeners, update module state, and emit follow-up events. When testing this flow with the Spring Modulith Scenario API, a test often must wait for an outcome to appear after the initial stimulus. **Timeouts in scenarios** define the maximum duration a test is willing to wait for that outcome.

Timeouts keep tests bounded when events fail to arrive, listeners throw errors, or the system processes slowly. Choosing the right timeout separates functional failures from real latency, reduces hanging tests, and avoids fixed `Thread.sleep` calls. However, a Scenario timeout only limits how long the test waits; it does not cancel a listener, roll back committed work, or stop a running asynchronous task.

## 1. Why do scenarios need timeouts?

A scenario typically consists of a stimulus and an outcome:

1. The test publishes an application event or invokes a module component.
2. Listeners process the stimulus, potentially after commit or on a dedicated executor.
3. Listeners update data or emit follow-up events.
4. Scenario waits for the outcome and verifies it.

For example, a test publishes `OrderConfirmed` and waits for `InventoryReserved`. If the listener never runs, throws an exception, the source transaction never commits, or the resulting event is never emitted, the test could wait forever without a limit.

A timeout sets a deadline on the expectation:

- The expected event must arrive before the deadline.
- Or the module state must meet the condition before the deadline.
- For negative tests, the event must not appear throughout the entire wait window.

Once the deadline expires, Scenario finishes with a corresponding timeout failure. This makes failures observable and prevents the test suite from hanging indefinitely.

## 2. How Scenario timeouts differ from other timeouts

An event-driven system has multiple timeout layers. Do not use a single value for all of them.

| Timeout | Scope | Meaning |
|---|---|---|
| Scenario timeout | One expectation in the Scenario API | Maximum time to wait for an event or state condition |
| JUnit test timeout | The entire test method | Total time limit a test method is allowed to run |
| Listener/service timeout | Business processing or downstream calls | Time limit for an operation inside the application |
| HTTP/client timeout | A network request | Time limit waiting for a response from an external service |
| Broker/consumer timeout | Transport and consumer | Depends on broker, acknowledgements, and client configuration |
| Build/test task timeout | Test runner or CI job | Time limit for a test suite or entire pipeline |

The Scenario timeout should be shorter than the JUnit timeout by enough margin for cleanup and clear error reporting. If the JUnit timeout is shorter, JUnit may terminate the test before Scenario reports which event expectation expired.

A Scenario timeout is not a listener timeout. When a test times out, the listener may still be executing or may emit an event afterward. Therefore, design cleanup and test isolation so late-arriving work does not affect subsequent tests.

## 3. Setting a timeout on an individual scenario

Spring Modulith lets you configure wait times directly in the Scenario fluent chain. For an expected event, call `andWaitAtMost(Duration)` before declaring the event type to wait for.

Example:

~~~java
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class InventoryScenarioTests {

    @Test
    void reservesInventoryWithinDeadline(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        OrderConfirmed input = new OrderConfirmed(orderId);

        scenario.publish(input)
            .andWaitAtMost(Duration.ofSeconds(3))
            .andWaitForEventOfType(InventoryReserved.class)
            .matching(event -> event.orderId().equals(orderId))
            .toArriveAndVerify(event ->
                assertThat(event.orderId()).isEqualTo(orderId)
            );
    }
}
~~~

In this example, Scenario waits up to three seconds for an `InventoryReserved` event with the matching order ID. If a matching event arrives before the deadline, the verification callback runs. If no matching event arrives within that window, the scenario fails with a timeout.

Use a `matching` predicate whenever the same test context can publish multiple events of the same type. Waiting by class alone risks an unrelated event making the test pass by mistake.

`Duration.ofSeconds(3)` is only illustrative. Choose durations according to your listener, executor, and test environment characteristics.

## 4. Timeouts for expecting an event not to arrive

Some tests need to verify that an event is **not** published. For example, when an order is rejected, the system must not emit `ShipmentRequested`.

To prove an event does not appear, Scenario must wait for the entire configured window. If a matching event arrives during that window, the test fails immediately; if none arrives before the deadline, the negative expectation succeeds.

Example:

~~~java
@Test
void rejectedOrderDoesNotRequestShipment(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderRejected(orderId))
        .andWaitAtMost(Duration.ofMillis(800))
        .forEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .notToArrive();
}
~~~

With `notToArrive()`, the test runs for the full wait duration. This is a key difference from positive event expectations: positive expectations finish as soon as a matching event arrives; negative expectations can only conclude after the observation window expires.

Avoid setting too short a timeout for negative tests. Listeners may run asynchronously and an unwanted event might appear after a slight delay. Pick a wait window long enough to cover the processing path under test.

## 5. Timeouts when waiting for state changes

Not every outcome is a new event. A listener may update a read model or module state without publishing a follow-up event. Scenario can wait on read results from an exposed component.

Example:

~~~java
@Test
void reservationBecomesVisibleWithinDeadline(
    Scenario scenario,
    InventoryManagement inventory
) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderConfirmed(orderId))
        .andWaitAtMost(Duration.ofSeconds(3))
        .andWaitForStateChange(() -> inventory.findReservation(orderId))
        .andVerify(reservation ->
            assertThat(reservation).isPresent()
        );
}
~~~

In this example, Scenario polls the result of `findReservation` until a qualifying result appears or the deadline expires. By default, Scenario treats a non-null value, a present `Optional`, and boolean `true` as signals of a meaningful result. For more complex business conditions, use the overload taking a predicate to define the accepted state explicitly.

Avoid using a value that is already non-null before the stimulus and therefore proves no new update occurred. Check a version, status, or timestamp that verifies the change originated from the event just published.

## 6. Customizing wait conditions with customize

Beyond dedicated timeout methods, Scenario lets you customize Awaitility's `ConditionFactory` via `customize(...)`. This helps when adjusting multiple wait properties, such as maximum duration or polling interval.

Example setting a two-second limit:

~~~java
scenario.publish(new OrderConfirmed(orderId))
    .customize(conditionFactory ->
        conditionFactory.atMost(Duration.ofSeconds(2))
    )
    .andWaitForEventOfType(InventoryReserved.class)
    .matching(event -> event.orderId().equals(orderId))
    .toArriveAndVerify(event ->
        assertThat(event.orderId()).isEqualTo(orderId)
    );
~~~

`andWaitAtMost(Duration)` directly expresses setting a deadline for an event expectation. `customize(...)` fits when finer-grained `ConditionFactory` configuration is needed. Do not use both at once if they specify overlapping limits without a clear purpose.

Specific APIs must match the Spring Modulith and Awaitility versions used in the project. Prefer the Scenario API provided by your current dependency.

## 7. Default timeouts across multiple scenarios

When many tests share the same wait budget, you can standardize defaults using a `ScenarioCustomizer` registered as a JUnit extension. The customizer supplies default configuration for Scenarios in a test class.

This helps when:

- Multiple modules share similar asynchronous processing characteristics.
- CI speed is predictable and the team wants standardized wait durations.
- A uniform polling interval or Awaitility condition should apply.
- You want defaults configurable in one place instead of repeating setup in every test.

Avoid imposing an overly short global timeout across all flows. Listeners sending email, updating databases, and calling external services have different latencies. Keep a reasonable default timeout and override it for scenarios with special requirements.

For critical tests, placing the timeout right next to the expectation helps readers understand how long the test waits and why.

## 8. Choosing reasonable timeout values

Timeouts should be based on observed processing times in the test environment plus headroom for schedulers, thread contention, and CI load.

One practical approach:

1. Measure listener completion times under steady workload.
2. Inspect high percentiles like p95 or p99 rather than only the average.
3. Account for differences between local machines and CI runners.
4. Add a reasonable safety margin.
5. Keep the timeout below the total test suite limit.
6. Adjust when dependencies or processing architecture change.

For instance, if a listener normally completes in 100–300 ms and p99 is under 700 ms in CI, a two- or three-second timeout may be a good starting point. If a listener starts a container or performs slow I/O, evaluate it separately. These numbers are only illustrative; no single timeout fits every project.

Too short a timeout produces flaky tests failing due to machine load or scheduling. Too long a timeout slows down feedback and masks hung listeners. The goal is being long enough to absorb normal variance while short enough to surface anomalies promptly.

## 9. Timeouts do not replace completion conditions

A scenario must wait for the right business condition. A timeout only answers "how long to wait at most," not "what counts as success."

For example, waiting for any `InventoryReserved` event may not suffice if the event belongs to a different order. Filter with `matching` by order ID or correlation ID. For state changes, verify the status/version actually reached the expected value.

Conditions to define clearly:

- Target event type to receive.
- Related aggregate or business ID.
- Correlation ID when multiple flows run concurrently.
- Version or sequence when ordering needs verification.
- Final state to reach.
- Whether duplicate events or intermediate results are acceptable.

If the condition is too loose, the test may pass despite a broken business flow. If the condition is too strict, the test may time out even though the listener emitted a valid event that failed to match the predicate.

## 10. Do not use Thread.sleep to wait for events

A common pattern is:

~~~java
publish(event);
Thread.sleep(1000);
assertThat(repository.findById(orderId)).isPresent();
~~~

This has two problems. If the listener finishes in 20 ms, the test still wastes nearly a full second. If the listener takes over a second on CI, the test fails even though the system would finish normally.

The Scenario API combined with conditional waiting ends the test as soon as the outcome appears or the timeout expires. It clearly communicates intent and eliminates dependence on arbitrary fixed sleep intervals.

`Thread.sleep` is not a reliable test synchronization mechanism. When verifying that an event does not appear during a time window, use `notToArrive()` with an explicit timeout to state that intent clearly.

## 11. Distinguishing timeouts from listener failures

When a Scenario times out, it only means the expected condition was not observed before the deadline. The underlying cause may vary:

- The input event was never published.
- The stimulus transaction did not commit as the test expected.
- The listener was not registered or fell outside the module context.
- The listener threw an exception.
- The listener is waiting on an executor or queue.
- A database or external API dependency is slow.
- The outgoing event was emitted, yet the predicate did not match.
- The state query does not return an accepted value.
- The timeout is too short for the execution environment.

A timeout by itself does not reveal the root cause. When a test fails, inspect exceptions, listener logs, publication state, executor queues, and matching criteria. If needed, add assertions or trace metadata exposing event IDs and correlation IDs.

Do not raise the timeout immediately before understanding the cause. Bumping from two seconds to thirty seconds may turn the test green while hiding a listener or dependency bug.

## 12. Events arriving after the deadline

An event can still be published after Scenario times out. This happens when a slow listener continues executing or a downstream call responds late.

Consequently:

- A timeout is not a listener cancellation command.
- A timeout does not roll back an already committed transaction.
- A timeout does not delete pending publications from the Event Publication Registry.
- A timeout does not guarantee zero side effects after the test ends.
- Tests must clean up data and isolate asynchronous tasks that might arrive late.

If an event arrives late, subsequent tests may be affected if business IDs or data are shared. Use unique IDs per test, clean up by ID, and avoid sharing state across test cases.

For external side effects such as email or brokers, prefer fake adapters or isolated test environments. Never let a timed-out test leave stray messages in a shared broker that interfere with another test.

## 13. Interaction with transactions and AFTER_COMMIT

Scenario executes the stimulus inside a transaction callback so events are published within a transaction compatible with transactional event listeners. This mechanism may start a new transaction even if the test method already runs inside a transaction. As a result, data changes made by the stimulus may commit and will not automatically roll back with the test method's transaction.

This matters when testing listeners using `@TransactionalEventListener(phase = AFTER_COMMIT)`:

- The event is processed only after the stimulus transaction commits.
- Scenario waits for the post-stimulus outcome and can observe asynchronous listeners.
- If the test times out, the stimulus transaction may already have committed.
- Cleanup must be registered or performed explicitly, even when the scenario fails.

Use Scenario's cleanup callback when appropriate for test data. Do not assume automatic rollback will erase every mutation performed inside the stimulus transaction.

## 14. Coordinating JUnit timeouts and Scenario timeouts

JUnit `@Timeout` can act as an outer safeguard on total test method duration. However, Scenario timeouts should govern specific event/state expectations.

Illustrative example:

~~~java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class InventoryScenarioTimeoutTests {

    @Test
    @Timeout(value = 8, unit = TimeUnit.SECONDS)
    void publishesInventoryResultWithinScenarioDeadline(Scenario scenario) {
        scenario.publish(new OrderConfirmed(UUID.randomUUID()))
            .andWaitAtMost(Duration.ofSeconds(3))
            .andWaitForEventOfType(InventoryReserved.class)
            .toArrive();
    }
}
~~~

Scenario has up to three seconds for the event expectation; JUnit sets an eight-second overall cap covering stimulus, assertions, and cleanup. Pick values based on actual test execution time.

Do not set the JUnit timeout equal to or shorter than the Scenario timeout when the test still needs context initialization, stimulus execution, and cleanup. When JUnit times out first, diagnostics are less specific and cleanup may not run as intended.

## 15. Polling intervals and test load

Scenario uses conditional waiting. Polling too frequently can generate repeated database queries or constant getter calls; polling too infrequently delays detection even after an event has finished.

When waiting for state changes:
- Keep the supplier lightweight, fast, and free of side effects.
- Ensure queries use appropriate indexes.
- Avoid calling external APIs on every poll cycle.
- Increase the polling interval only when there is evidence of excessive query load.
- Do not use polling as a substitute for event-driven assertions when an event is the direct expected outcome.

When waiting for event publications, the framework observes events via Scenario/`AssertablePublishedEvents`. Matching predicates should be pure and fast, without calling services or mutating state.

## 16. Diagnosing timeouts in Scenario

When a test times out, check in order:

1. **Stimulus:** was the event or component invocation actually executed?
2. **Transaction:** did the stimulus transaction commit so transactional listeners could run?
3. **Listener registration:** is the listener inside the application module context and discovered?
4. **Execution:** was the listener invoked, or does the executor have a backlog?
5. **Failure:** did the listener throw an exception or enter retry?
6. **Outcome:** was the resulting event published or state updated?
7. **Matching:** did the predicate filter out a valid event?
8. **Deadline:** is the timeout sufficient for the workload and CI environment?
9. **Cleanup:** could a late listener or message be interfering from another test?

Include event type, event ID, aggregate ID, correlation ID, and wait duration in test logs when possible. Never log sensitive payloads purely for diagnostics.

If the listener is managed by the Event Publication Registry, inspect incomplete publications and their errors. The registry provides a signal about event delivery to listeners; it does not replace checking executors, downstreams, or business logic.

## 17. Example: verifying an event does not arrive within a window

Suppose a rejected order must not create a shipment request. The test must wait long enough to confirm no matching `ShipmentRequested` arrives.

~~~java
@Test
void rejectedOrderMustNotStartShipment(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderRejected(orderId))
        .andWaitAtMost(Duration.ofSeconds(1))
        .forEventOfType(ShipmentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .notToArrive();
}
~~~

This result only proves no matching event arrived during the one-second observation window. It does not prove an event could never be emitted in the future. If business rules require a long-term invariant, verify the corresponding state machine or domain invariants rather than relying solely on a short wait.

## 18. Common pitfalls

**Not setting a timeout.** A listener that never emits an event can cause tests to wait far too long or hit build-level limits.

**Too short a timeout.** Tests fail intermittently on CI due to machine load, JIT warmup, or thread scheduling.

**Too long a timeout.** Feedback slows down and listener bugs take longer to notice.

**Waiting for the wrong event.** A test waits for the right event type without matching on business ID, allowing another test's event to pass it.

**Using `notToArrive` with an unreasonable window.** Events arriving slightly slower than the observation window can still cause side effects after the test passes.

**Confusing Scenario timeout with cancellation.** Listeners may continue running even after the test's wait expires.

**Using `Thread.sleep`.** Tests become both slow and unstable as processing speeds vary.

**Overlooking transaction commits.** Post-commit listeners do not run because the stimulus did not produce a committed transaction as expected.

**Skipping cleanup.** Leftover data or late asynchronous tasks corrupt subsequent tests.

**Increasing timeouts to hide bugs.** Hung listeners, failing dependencies, or broken predicates remain unfixed.

## 19. Timeout checklist for the Scenario API

- [ ] Every asynchronous expectation has an explicit timeout or a controlled default.
- [ ] Timeouts fit observed latencies and the CI environment.
- [ ] Scenario timeout is shorter than the JUnit test timeout, leaving room for cleanup.
- [ ] Expected event types are clearly specified.
- [ ] Matching predicates filter by business ID/correlation ID where needed.
- [ ] Negative expectations use `notToArrive()` and wait the full observation window.
- [ ] State changes use predicates expressing the true expected state.
- [ ] Polling suppliers are lightweight and side-effect-free.
- [ ] `Thread.sleep` is never used to wait for listeners.
- [ ] The team understands timeouts do not cancel listeners or roll back committed transactions.
- [ ] Cleanup handles both data and late-arriving asynchronous work.
- [ ] On timeout, logs, publication state, and executor/dependency status can be inspected.
- [ ] Timeouts are never raised solely to mask an undiagnosed bug.
- [ ] Scenario API usage matches the Spring Modulith version in use.

## 20. Guidelines for using timeouts in scenarios

Timeouts in the Spring Modulith Scenario API bound how long a test waits for an event or state change after a stimulus. Use `andWaitAtMost(Duration)` for a specific expectation, `customize(...)` when tuning `ConditionFactory`, and `ScenarioCustomizer` to standardize defaults across a test group. For absent-event expectations, `notToArrive()` must wait for the entire configured duration.

Choose timeouts based on real latency, distinguish them from JUnit and service timeouts, match the right events, and prepare cleanup for late work. When a timeout occurs, investigate transactions, listeners, executors, publications, and predicates before raising the wait limit. That way, scenario tests remain both well-bounded and faithful to the asynchronous behavior of application events.
