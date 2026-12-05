# Waiting for asynchronous processing

In Spring Modulith, application events are often processed asynchronously so the publishing module does not have to wait for every listener to finish. This design reduces runtime coupling, but means a listener's outcome does not necessarily appear immediately after the publish call. When writing scenario tests, the test must wait for the exact business condition under verification rather than assuming background work has already completed.

Waiting for asynchronous processing is part of testing system behavior: trigger a use case, wait for the target event or state to appear within a bounded timeframe, and then verify the result. A good test completes quickly once the condition is met, fails clearly when time expires, and does not depend on the speed of the machine running the test.

## 1. Why must scenario tests wait?

Suppose the Orders module confirms an order and publishes `OrderConfirmed`. The Inventory module receives the event to update an inventory projection. The call `orders.confirm(orderId)` may return as soon as the Orders transaction commits, while the Inventory listener is still running on a different executor.

~~~mermaid
sequenceDiagram
    participant T as Scenario test
    participant O as Orders
    participant DB as Orders database
    participant L as Inventory listener
    participant P as Inventory projection
    T->>O: confirm(orderId)
    O->>DB: Update order
    DB-->>O: Commit
    O-->>T: Return
    Note over T,L: Listener is still running asynchronously
    O-->>L: OrderConfirmed
    L->>P: Update projection
    P-->>L: Commit
    T->>P: Wait for projection update condition
~~~

If the test reads the projection right after `confirm` returns, it may observe stale data. The result depends on thread scheduling and environment load; the test can randomly pass or fail even when no code changes.

Asynchronous waiting requires three components:

1. **Trigger:** the action that initiates the work, such as calling a use case or publishing an event.
2. **Condition:** the observable outcome to wait for, such as the event reaching a listener, the projection having a new version, or a task transitioning to COMPLETED.
3. **Timeout:** the maximum duration allowed for the condition to appear; upon expiry, the test must fail with enough information to investigate.

## 2. Waiting on a condition instead of a fixed sleep

A simple but unreliable approach is calling `Thread.sleep` after publishing an event:

~~~java
orders.confirm(orderId);
Thread.sleep(1_000);
assertThat(projections.findByOrderId(orderId)).isPresent();
~~~

This test always waits one full second even when the listener finishes in 20 ms. If the CI environment takes longer than one second, the test can still read too early. Increasing the sleep slows down the suite without eliminating the race condition.

Instead, wait for a concrete condition with a timeout:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;

orders.confirm(orderId);

await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
        assertThat(projections.findByOrderId(orderId))
                .isPresent());
~~~

`untilAsserted` re-runs the assertion until it succeeds or the timeout expires. The test finishes immediately once the projection appears. If the listener never runs or errors out, Awaitility throws an assertion/timeout failure instead of hanging forever.

Choose the timeout based on SLAs and the test environment. For fast internal listeners, a few seconds may suffice; for integration tests using brokers or containers, a larger window is needed. The timeout must be finite and short enough to catch bugs early.

## 3. Using the Spring Modulith Scenario API

Spring Modulith provides `Scenario` in its test support to trigger an action and wait for resulting events. This API works well when tests describe business flows in a Given/When/Then style without manually managing polling for events.

Example scenario test waiting for `OrderConfirmed` after calling a use case:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderConfirmationScenarioTests {

    @Autowired OrderApplicationService orders;
    @Autowired Scenario scenario;

    @Test
    void publishesOrderConfirmedAfterConfirmation() {
        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() -> orders.confirm(orderId))
                .andWaitForEventOfType(OrderConfirmed.class)
                .toArrive()
                .matching(event -> event.orderId().equals(orderId));
    }
}
~~~

`Scenario` triggers the action in the test and waits for an event of the expected type. The `matching` predicate distinguishes the current use case's event from other events that might be published concurrently in the same application context.

The Scenario API is suited for verifying that an event was published and observed. If the goal is verifying that a listener updated the database or produced a side effect, wait for that target state as well. An event being published does not mean every listener has finished.

APIs and test support configuration may vary across Spring Modulith versions; use a library version aligned with the application and verify the corresponding `org.springframework.modulith.test` imports.

## 4. Waiting for listener outcomes, not just events

A scenario often needs to verify the final effect. For example, after `OrderConfirmed`, the Inventory listener updates a read model. You can call the use case and wait for the projection to reach the expected state:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class InventoryProjectionScenarioTests {

    @Autowired OrderApplicationService orders;
    @Autowired InventoryProjectionRepository projections;

    @Test
    void updatesProjectionAsynchronously() {
        UUID orderId = UUID.randomUUID();

        orders.confirm(orderId);

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() -> {
            var projection = projections.findByOrderId(orderId);
            assertThat(projection).isPresent();
            assertThat(projection.orElseThrow().status())
                    .isEqualTo("CONFIRMED");
        });
    }
}
~~~

Do not mark a test as successful merely because the listener method was invoked. Verify the outcome that matters to users or consuming modules: a row was written, a status changed, a message was sent, or a task transitioned to the expected state.

If a listener makes multiple changes, wait for a condition representing the complete state. Waiting for a single row to appear before related rows are written can cause the test to finish prematurely.

## 5. Choosing stable wait conditions

A condition must reflect a business outcome and be safe for repeated reads. Suitable conditions include:

- A projection whose aggregate version equals or exceeds the event's version.
- A task with status COMPLETED.
- An outbox record marked SENT.
- A reply event with the matching correlation ID having arrived.
- A record count reaching the expected value.

Avoid unstable conditions such as active thread count, CPU time, or an incidental log line. Such signals can change without proving that the business work completed.

If a test only needs to wait for an event, use the Scenario API. If it needs to wait on a database or external state, use Awaitility or a synchronization mechanism tailored to that resource.

## 6. Configuring Awaitility explicitly

Awaitility allows configuring the maximum wait time, polling interval, and initial delay before the first check:

~~~java
import static org.awaitility.Awaitility.await;
import static java.util.concurrent.TimeUnit.MILLISECONDS;

await()
        .pollDelay(50, MILLISECONDS)
        .pollInterval(100, MILLISECONDS)
        .atMost(5, java.util.concurrent.TimeUnit.SECONDS)
        .untilAsserted(() ->
                assertThat(projections.findByOrderId(orderId))
                        .isPresent());
~~~

Too short a polling interval can generate excessive database queries or unnecessary load. Too long an interval makes tests sluggish after the condition is already met. Pick a moderate value based on check cost and expected latency.

A default timeout can be set at the test suite level, yet important tests should state their own timeout so readers understand the expectation. Never use massive timeouts to mask a hung listener.

## 7. Avoiding test transactions holding back uncommitted events

Spring Modulith typically processes application events after the publishing transaction commits. If a test is annotated with `@Transactional`, the test's transaction may not commit until the test method finishes; many test frameworks even roll back that transaction. In that case, listeners registered for `AFTER_COMMIT` will not run while the test is waiting.

For scenarios testing post-commit processing:

- Prefer letting the use case open and commit its own transaction; do not wrap the entire test in an outer transaction.
- If transaction control inside the test is needed, commit explicitly with the appropriate test transaction mechanism before waiting for listeners.
- Do not wait for events from an uncommitted transaction and conclude that the listener is broken.

Example test without `@Transactional` on the class or method:

~~~java
@SpringBootTest
class AfterCommitEventTests {

    @Autowired OrderApplicationService orders;
    @Autowired InventoryProjectionRepository projections;

    @Test
    void listenerRunsAfterBusinessCommit() {
        UUID orderId = UUID.randomUUID();

        orders.confirm(orderId); // Use case transaction commits when method returns.

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
                assertThat(projections.findByOrderId(orderId)).isPresent());
    }
}
~~~

This lets the test observe the real production transaction boundary. When testing rollback behavior, write a separate scenario verifying that the event is not processed when the source transaction rolls back.

## 8. Waiting on concurrent listeners and avoiding race conditions

Asynchronous listeners can run on an executor thread different from the test thread. Therefore:

- Do not read or write a shared `ArrayList`/`HashMap` without proper synchronization.
- Use a repository or thread-safe structure to observe results.
- Give each test unique IDs to avoid picking up data created by other tests.
- Do not share a singleton `AtomicInteger` across parallel tests without resetting/isolating it.
- Wait by the scenario's ID or correlation ID rather than waiting on a global total event count.

Parallel tests can cause a listener to receive events from another scenario. A predicate on aggregate ID or event ID keeps the wait condition tied to the right flow.

## 9. Using CountDownLatch for single-point synchronization

In some low-level tests, you need to confirm that a callback passed through a specific point. `CountDownLatch` can provide a clear signal:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

CountDownLatch handled = new CountDownLatch(1);

// Test listener decrements the latch once it reaches the verification point.
boolean completed = handled.await(5, TimeUnit.SECONDS);

assertThat(completed).isTrue();
~~~

A latch must have a timeout; never call `await()` unboundedly. It fits a one-time signal, whereas Awaitility fits polling repository state or conditions that evolve over time. Do not use a latch to skip verifying business outcomes.

## 10. Waiting for retries and publication recovery

When a listener suffers a transient failure, the Event Publication Registry can keep the publication in an incomplete state so the application can recover or resubmit it according to policy. Scenario tests can verify the stages:

1. Publish the event and wait for the first processing attempt to fail.
2. Verify the publication remains incomplete.
3. Trigger the retry or resubmission mechanism configured by the application.
4. Wait for the listener to finish.
5. Verify the publication is no longer incomplete and the side effect appears only once.

Do not assume the registry automatically schedules retries at a specific interval if the application has not configured a scheduler or resubmission flow. Tests should trigger the application's real retry mechanism or invoke the retry-coordinating abstraction owned by the system.

For backoff retries, do not wait a fixed duration and guess that a retry occurred. Observe the attempts, publication state, or side effects, and set a timeout larger than the expected retry budget.

## 11. Testing externalization and asynchronous consumers

When an event is externalized to Kafka or another broker, there are multiple asynchronous hops:

~~~mermaid
flowchart LR
    A[Business transaction] --> B[Publication registry]
    B --> C[Externalization listener]
    C --> D[Broker]
    D --> E[Consumer]
    E --> F[Consumer database]
~~~

Tests need to wait at the appropriate boundary:

- When testing the publisher/adapter, wait for the send result or the message appearing in the test broker.
- When testing the consumer, wait for state in the consumer's database or a reply event.
- When testing end-to-end, wait for the final business outcome using a correlation ID.

Do not treat the externalization listener completing as proof that the consumer processed the message. With Kafka, consumer lag and offset commits are operational signals; business tests should prioritize verifying the state written by the consumer.

## 12. Timeouts and diagnostics when tests fail

A timeout is part of the test contract. When time expires, the failure should help distinguish:

- The trigger never ran or the transaction did not commit.
- The event was never published.
- The listener was not registered or was not invoked.
- The listener is running but blocked on a dependency.
- The listener failed and the publication remains incomplete.
- The listener completed, yet the test is querying the wrong database, tenant, or ID.

In failure messages, include the event ID, aggregate ID, listener, timeout, and expected state. Never log or embed sensitive payloads in assertion messages or test logs.

Avoid immediately raising the timeout when a test turns red. First check whether the condition is right, whether the listener was triggered, whether the transaction committed, and whether dependencies respond. Increase timeouts only when legitimate environment latency is genuinely higher.

## 13. Test cleanup and data isolation

Listeners may continue executing after a test method finishes if the test timed out or cleaned up too early. To avoid affecting subsequent tests:

- Wait for listeners to reach a terminal state before deleting fixture data.
- Use unique IDs per test and filter queries by ID.
- Clean up projections, processed events, and tasks only after confirming processing completed.
- Isolate executors or reset fake dependencies when the test context is shared.
- Do not delete pending publications while a listener might still process them.

If tests run in parallel, consider disabling parallelism for scenarios sharing global resources or provide a dedicated namespace per test.

## 14. Mistakes to avoid

- Using `Thread.sleep` to guess that a listener finished.
- Waiting only for event publication when the test goal is the listener's outcome.
- Waiting without a timeout, causing the test suite to hang indefinitely.
- Wrapping the test in an uncommitted transaction when testing `AFTER_COMMIT` listeners.
- Using hardcoded IDs that cause parallel tests to read each other's data.
- Waiting for a total event count instead of events matching the scenario's ID/correlation ID.
- Treating a completed publication as proof that an external consumer finished.
- Testing retries by calling the listener directly and concluding the event pipeline is verified.
- Increasing timeouts to hide trigger, transaction, or dependency bugs.

## Conclusion

Scenario tests for asynchronous processing must trigger the use case, wait for an observable condition, and bound the wait duration. Use Spring Modulith's Scenario API to wait for events, Awaitility to wait for projection or database state, and a latch when a one-time synchronization signal is needed. Verify that transactions commit, tie wait conditions to event ID/correlation ID, isolate data, and distinguish publication, listener, broker, and consumer responsibilities. Intentional waiting keeps tests stable, fast, and precise in pinpointing which processing stage failed to complete.
