# Fixing Synchronization, Data, and Fixtures Instead of Arbitrarily Increasing Sleep

A test that passes sometimes and fails other times despite unchanged code usually signals dependence on timing, execution order, or shared state. For example, a test submits an order creation command and sleeps for a fixed two seconds before reading the status. On a developer laptop, the worker finishes in one second so the test passes; on a heavily loaded CI runner, the worker needs three seconds so the test reads too early and fails. Raising sleep to five seconds may make failures rarer, yet it still fails to prove work completed and slows down every single run.

Fixing flaky tests sustainably requires synchronizing on **actual completion conditions**, controlling **initial data and state**, and managing **fixture and resource lifecycles**. Tests must wait for meaningful signals, observe only data belonging to them, and clean up only after associated tasks have stopped. Timeouts remain necessary so tests do not hang forever, but a timeout is a safety bound, not a synchronization mechanism.

## 1. Identifying Flaky Tests and Distinguishing from Product Bugs

A flaky test is a test that can produce varying outcomes when inputs, code versions, and conditions are assumed to be equivalent. Instability can originate from the test, environment, infrastructure, or the product's own behavior.

Common signs:

- Passes when run alone yet fails when run inside the suite.
- Passes immediately on re-run with no code changes.
- Fails more often when CI runs in parallel or under high load.
- Results depend on test ordering, execution time, or leftover data.
- Test reads state before background workers finish.
- Tests share accounts, records, ports, files, queues, or browser sessions.
- Cleanup runs while asynchronous tasks are still using the fixture.

Not every failure appearing once is flaky. If identical inputs and conditions consistently reproduce a regression, that is a deterministic product defect. Preserve attempt history, seeds, workers, environments, and evidence to classify failures rather than blindly retrying until pass.

### 1.1. Classifying Root Causes Before Fixing

| Root-Cause Category | Symptoms | Primary Fix Direction |
|---|---|---|
| Synchronization | Test asserts too early, race between producer and consumer. | Wait for event/condition/future completion. |
| Shared state | Tests interfere with each other when run together in a suite. | Isolate state and avoid mutable globals. |
| Fixture/data | Duplicate records, stale data, or unstable setup ordering. | Create isolated data, explicit seeds, and owner-scoped cleanup. |
| Lifecycle/cleanup | Threads, browsers, or containers stay alive after the test. | Stop tasks before reclaiming fixtures. |
| External dependency | Varying services, networks, clocks, or rate limits. | Controlled fakes/stubs or wait on observable state. |
| Concurrency | Race conditions, lock contention, or resource exhaustion. | Use proper synchronization primitives and bound resources. |
| Test harness | Misconfigured timeouts, retries, or listeners. | Inspect runner, deadlines, and instrumentation. |

A test can involve multiple causes simultaneously. For instance, a shared database row combined with an async worker makes the test sensitive to both order and timing.

## 2. Why `sleep` Is Not a Synchronization Mechanism

`Thread.sleep()` merely pauses the calling thread for a requested duration. It does not confirm another thread finished its work, guarantee data has committed, or establish synchronization between two tasks.

Fragile example:

```java
orderService.submit(order);
Thread.sleep(2_000);

Order saved = orderRepository.findById(order.id()).orElseThrow();
assertEquals(OrderStatus.CONFIRMED, saved.status());
```

This snippet assumes the worker always finishes within two seconds. If the worker runs slower, the test fails; if it finishes in 100 ms, the test wastes nearly two seconds. If the worker errors out and never updates the status, the test finds out only after the sleep expires and fails with an unhelpful message.

### 2.1. Sleep Does Not Establish a Happens-Before Relationship

In concurrent programming, one thread sleeping and waking up does not prove another thread wrote data or that those writes are visible to the current thread. Use synchronization mechanisms with explicit memory visibility guarantees such as `Future`, `CountDownLatch`, locks/conditions, concurrent collections, or framework wait APIs.

### 2.2. When Is Sleep Acceptable?

Sleep can be useful in specialized tests for timers, rate limiters, or backoff where elapsed time itself is the variable under test. Even then, prefer fake clocks or virtual time if supported by the framework. If real sleep must be used, keep durations short, purpose-specific, and verify the resulting condition afterward.

Never use sleep to wait for service readiness, database commits, message delivery, UI rendering, or background job completion.

## 3. Waiting on Conditions with Bounded Deadlines

Instead of sleeping for a fixed period, tests should wait until the required condition holds. Condition waiting typically includes:

1. An observable condition tied to business outcomes.
2. A maximum deadline to avoid waiting indefinitely.
3. An appropriate poll interval or event notification.
4. Error messages capturing the last observed state and context on timeout.

Wait for "the order reaches status `CONFIRMED`," not "two seconds have passed."

### 3.1. Using Awaitility for Asynchronous State

In Java, Awaitility lets you express conditions to be satisfied within a time window:

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

@Test
void orderEventuallyBecomesConfirmed() {
    Order order = orderService.submit(validOrder());

    await()
        .atMost(Duration.ofSeconds(8))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            assertThat(orderRepository.findById(order.id()))
                .hasValueSatisfying(current ->
                    assertThat(current.status()).isEqualTo(OrderStatus.CONFIRMED));
        });
}
```

This snippet is illustrative; add Awaitility/AssertJ dependencies and project repository/service wiring as needed. `atMost` sets the deadline; `pollInterval` sets check frequency. On expiration, the assertion from the last poll details which condition remained unmet.

Poll conditions must be safe to evaluate repeatedly. Never put side effects such as "create order," "submit payment," or "publish message" inside `until`/`untilAsserted`, since the framework executes the callback repeatedly. Trigger actions once before starting to wait.

### 3.2. Choosing Meaningful Conditions

Good conditions reflect the state to be verified:

- Job reaches terminal state `COMPLETED` or `FAILED`.
- Message arrives in the consumer result store.
- Record is committed and readable across the proper API/transaction boundary.
- UI button is enabled and dialog is visible.
- Service health/readiness endpoint reports ready.
- Callback/event carries this test's correlation ID.

Weak conditions like "at least one row exists in the table" can easily read data from another test. Always filter by the ID/namespace created by the test.

### 3.3. Deadlines Must Match Actual Work Scopes

Condition-wait timeouts must be shorter than the overall test deadline, leaving headroom for assertions, diagnostics, and cleanup. Individual poll queries also need timeouts; if one poll query hangs forever, the outer deadline becomes ineffective.

Avoid setting timeouts tight against median latency. Base them on actual CI latency percentiles, variance, and load. Excessively wide timeouts slow down feedback on real failures; overly tight ones generate false flaky failures.

## 4. Using Synchronization Primitives Instead of Guessing Timing

When tests control producers/consumers or async tasks, use proper primitives to await completion signals.

### 4.1. `Future` and `CompletableFuture`

If an API returns a `Future`, wait with a timeout:

```java
Future<PaymentResult> future = paymentExecutor.submit(
    () -> paymentService.authorize(paymentRequest)
);

PaymentResult result = future.get(5, TimeUnit.SECONDS);
assertEquals(PaymentStatus.APPROVED, result.status());
```

`get(timeout, unit)` awaits the result or throws `TimeoutException`. On timeout, cancel when appropriate and shut down the executor. `cancel(true)` only sends an interrupt; uncooperative tasks may keep running. Never leave background threads orphaned after a test ends.

With `CompletableFuture`, compose async steps and await at the test boundary:

```java
CompletableFuture<PaymentResult> resultFuture =
    paymentClient.authorizeAsync(paymentRequest);

PaymentResult result = resultFuture.get(5, TimeUnit.SECONDS);
assertEquals(PaymentStatus.APPROVED, result.status());
```

Avoid unbounded `join()` calls in tests that risk hanging. Choose timeout-bounded APIs or wrap within runner deadlines.

### 4.2. `CountDownLatch` for Completion Signals

When tests await callbacks, `CountDownLatch` provides an explicit signal:

```java
CountDownLatch received = new CountDownLatch(1);
AtomicReference<InventoryEvent> observed = new AtomicReference<>();

Subscription subscription = eventBus.subscribe(event -> {
    if (event.correlationId().equals(testCorrelationId)) {
        observed.set(event);
        received.countDown();
    }
});

try {
    inventoryService.reserve(reservationCommand);

    assertTrue(received.await(5, TimeUnit.SECONDS),
        "Inventory event was not received before deadline");
    assertEquals(ReservationStatus.RESERVED, observed.get().status());
} finally {
    subscription.close();
}
```

This example assumes standard Java imports and a test-specific `testCorrelationId`. `countDown()` must be called only when the callback receives the actual event; never call it right after sending the command, which proves only that the producer dispatched it.

Actions prior to `countDown()` establish a happens-before relationship with actions following a successful `await()`. This guarantees the test thread safely observes values written to `AtomicReference` or published state.

### 4.3. `Semaphore`, `BlockingQueue`, and Barriers

- `Semaphore` suits waiting for multiple signals or bounding concurrent tasks.
- `BlockingQueue.poll(timeout, unit)` suits consumers pushing results to a queue while the test pops bounded events.
- `CyclicBarrier`/`Phaser` synchronize multiple workers at a coordination point in concurrency tests.

Pick primitives matching the relationship under test. Never use barriers just to make tests "run together" without asserting concurrency races or invariants.

### 4.4. Never Swallow Interrupts

If a thread is interrupted, test/helper code must stop or propagate the interrupt. Never catch and ignore `InterruptedException`, as doing so breaks cancellation and timeouts.

```java
try {
    completed.await(5, TimeUnit.SECONDS);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new AssertionError("Test was interrupted", e);
}
```

## 5. Synchronizing UI Tests on State, Not Machine Speed

UI tests often flake because they assume animations, network calls, or rendering finish within a fixed delay.

Unstable example:

```javascript
await page.click("button.save");
await page.waitForTimeout(2000);
expect(await page.locator(".toast").textContent()).toContain("Saved");
```

Replace with state-bound assertions/waits:

```javascript
await page.getByRole("button", { name: "Save" }).click();
await expect(page.getByRole("status")).toHaveText("Saved");
```

Playwright automatically awaits actionability conditions and retries assertions until timeout. Prefer stable locators such as role, accessible label, or test ID over fragile DOM layout selectors or volatile CSS classes.

### 5.1. Wait for the Right UI Signals

Depending on the flow, wait for:

- Dialog appearing or disappearing.
- Button transitioning to enabled/disabled state.
- URL/navigation completing.
- Specific API response completing.
- Status text updating.
- Loading indicator disappearing alongside target data rendering.

Do not wait solely for a spinner to vanish if the UI removes the spinner before rendering new data. Assertions should verify a meaningful final state.

### 5.2. Avoid Ambiguous Locators

If a selector matches multiple elements, the test may click the wrong one depending on DOM order. Use unique roles, accessible names, or test IDs; when multiple similar rows exist, scope locators by the test's record ID.

## 6. Isolating Data Between Tests

Tests sharing data often pass alone yet fail in parallel or after another test. Common culprits include hardcoded record IDs, shared accounts, incomplete cleanup, and relying on data created by earlier tests.

### 6.1. Dedicated Data Namespace per Test

Generate unique IDs per test invocation using a UUID or a prefix built from run ID/test ID:

```java
String testNamespace = "it-" + UUID.randomUUID();
String customerId = testNamespace + "-customer";
String orderId = testNamespace + "-order";
```

Use that namespace across every record, message, object storage key, file, and isolatable external resource. If reproducibility is needed, log random seeds in reports; balance uniqueness against reproducibility.

Never hardcode IDs like `customer-1` or `order-test` in multi-worker environments. Concurrent tests will overwrite or delete each other's data.

### 6.2. Fresh Fixtures per Test

Mutable fixtures should be instantiated fresh within each test's lifecycle. Never share the same mutable object builder, collection, or entity across tests.

Example:

```java
@BeforeEach
void setUp() {
    testData = new TestDataFactory(database, testNamespace);
    customer = testData.createCustomer();
    order = testData.createDraftOrder(customer.id());
}
```

`TestDataFactory` should create data scoped to the current namespace and provide matching cleanup. Avoid global fixtures whose state mutates across prior tests.

### 6.3. Shared Baseline Data Must Be Immutable

Reference data like country codes or product catalog snapshots can be shared if never mutated by tests. Distinguish clearly:

- **Immutable baseline:** Safe to share, versioned, never mutated.
- **Per-test mutable data:** Created per test and cleaned up afterward.
- **Shared external resource:** Requires leases/locks or dedicated namespaces.

If a test needs to alter baseline data, copy it into its own namespace first.

### 6.4. Avoid Test Order Dependencies

Every test must establish its own preconditions and never rely on another test running first. Never use `@Order` to mask shared state unless genuinely testing an ordered workflow. For multi-step workflows, encapsulate sequential steps inside a single scenario with clear lifecycles or dedicated workflow fixtures.

## 7. Cleanup Must Respect Task Lifecycles

Premature cleanup is just as flaky as missing cleanup. Deleting a record right after receiving HTTP `202` can cause an async worker to find missing data. Closing a browser context while callbacks are still running produces intermittent errors.

Cleanup order should follow:

1. Stop generating new work.
2. Wait for or cancel background tasks within a deadline.
3. Confirm consumers/callbacks no longer reference the fixture.
4. Close subscriptions, executors, clients, and connections.
5. Delete data/resources belonging to the test namespace.
6. Log unreclaimable resources for a janitor job.

### 7.1. Use `try/finally` or Bounded Lifecycle Hooks

Register cleanup immediately upon resource creation. Even if later setup steps fail, already-created resources must be reclaimed.

```java
Resource resource = resourceFactory.create();
try {
    runAssertions(resource);
} finally {
    resource.close();
}
```

For multiple resources, use `try-with-resources` when APIs implement `AutoCloseable`. Cleanup itself needs bounded timeouts if closing waits on networks or external processes.

### 7.2. Wait for Workers Before Deleting Fixtures

When async workers process test data, ensure jobs reach a terminal state or workers stop before deleting data. Deleting while workers remain active causes false errors or delayed side effects.

### 7.3. Transaction Rollbacks Do Not Cover All Threads

Test frameworks may roll back the test thread's transaction after each test. However, if application workers process messages on separate threads and transactions, worker changes live outside the test thread's transaction and will not roll back automatically.

For async integration tests, use isolated schemas/tenants/namespaces and clean up by ID, or manage worker lifecycles via fixtures. Never assume `@Transactional` on a test erases side effects committed by background threads.

### 7.4. Cleanup Must Be Idempotent

Cleanup may run after partial setup failures or retries. Delete resources strictly by test namespace/owner ID, tolerate already-deleted resources, and log cleanup errors. Never wipe entire shared tables or shared buckets.

## 8. Managing Fixtures for Databases, Queues, and External Services

### 8.1. Databases

- Create records with test-unique primary keys.
- Seed required relationships in explicit order.
- Avoid depending on pre-existing rows in shared staging databases.
- Use transaction/rollback when all operations stay within one transaction boundary.
- For async workers, clean up by namespace after workers complete.
- Check isolation levels and lock contention in concurrency tests.

If tests only verify repository queries, use lightweight test fixtures. If failures involve DBMS-specific behavior, run against the matching engine/version rather than swapping in a non-equivalent in-memory database.

### 8.2. Message Brokers

- Use per-test/per-run topics/queues or consumer groups when possible.
- Tag messages with `correlation_id` and `test_id` metadata.
- Wait for events carrying the exact ID rather than any message arriving in the queue.
- Verify delivery/terminal state before deleting fixtures.
- Clean up messages/subscriptions strictly within owned namespaces.

### 8.3. HTTP Services and External APIs

For deterministic business-logic tests, use stubs/fake servers for out-of-scope dependencies. Pin responses, errors, latencies, and clock behaviors per scenario. For contract/integration tests, hit real dependencies in controlled environments and log versions/health metadata.

Never share one third-party account across all workers if tests mutate account state. Use dedicated sandbox accounts or resettable fixture services.

### 8.4. Browsers, Files, and Containers

Create isolated browser contexts/profiles per test; never share cookies/sessions. Create temp directories keyed by run/test ID. Tag containers/test databases with owner labels so cleanup reclaims only that test's resources.

## 9. Isolating Tests for Parallel Execution

Parallel execution speeds up suites yet exposes shared state and race conditions.

Measures to apply:

- Never store test data or callback results in static mutable fields.
- Never hardcode ports; allocate dynamic ports or leases.
- Never write to shared file paths or object storage keys.
- Never share mutable accounts/records across tests.
- Never share browser profiles or sessions.
- Never let background threads outlive a test.
- Cap concurrency to match database, browser grid, and dependency limits.
- Log worker ID/test ID to identify resource owners.

### 9.1. Checking Test Order Independence

Running tests in random or reversed order exposes hidden dependencies. When runners support it, log ordering seeds for reproduction. If a test fails only after another test, find the leaked state rather than locking test order.

### 9.2. Repeated Runs Under Controlled Concurrency

Reproduce on the same artifact with one worker, then raise concurrency gradually. Record resource metrics and test order. If failures appear only at high concurrency, inspect shared resources, locks, connection pools, and environment limits instead of immediately raising timeouts.

### 9.3. Locking Resources That Cannot Be Isolated

Some shared resources cannot be namespaced. Use leases or distributed locks with explicit owners and expiries to serialize tests accessing that resource. Locks must have timeouts and cleanup; locking the entire suite destroys parallelism and can hide product races if overused.

## 10. Controlling Clocks, Randomness, and Environmental Conditions

Not all flakiness comes from sleep. Time, randomness, and external dependencies also introduce variance.

### 10.1. Fake Clocks for Time-Dependent Logic

When tests check expiration, billing windows, or schedules, inject a clock:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-11T00:00:00Z"),
    ZoneOffset.UTC
);

ExpiryService service = new ExpiryService(fixedClock);
```

A fixed clock lets tests verify exact boundary states. If scenarios require advancing time, use a controllable/mutable test clock. When testing real scheduler integration, wait with bounded deadlines and observe execution states rather than expecting jobs to fire at an exact millisecond.

### 10.2. Recording and Fixing Random Seeds

When generating random test data, record the seed and use reproducible generators. Fixed seeds aid debugging; controlled varying seeds in stress/property tests broaden input coverage. Never use unlogged randomness to generate unique IDs when reproducibility matters.

### 10.3. Isolating Timezones and Locales

Set explicit timezones/locales in tests verifying formatting, rounding, or date boundaries. Avoid relying on runner defaults. If testing compatibility, run an explicit locale/timezone matrix and record each cell under test.

## 11. Separating State Waiting from Action Retries

Polling conditions should only read state. Retrying actions can trigger duplicate side effects and obscure test intent.

Correct example:

```java
orderService.submit(command); // Submit once.

await()
    .atMost(Duration.ofSeconds(8))
    .until(() -> orderRepository.statusOf(orderId)
        .filter(OrderStatus.CONFIRMED::equals)
        .isPresent());
```

Dangerous example:

```java
await().until(() -> orderService.submit(command).isConfirmed());
```

In the second example, every poll can create another order. If a command genuinely needs retrying, require an idempotency key and dedicated retry policy; never place side effects inside wait conditions.

### 11.1. Eventual Consistency Requires Waiting on the Right Read Model

If the system uses read replicas or asynchronous projections, state may lag behind writes. Wait for the condition on the published read model using correlation/version checks to ensure you observe the expected update. Do not inflate sleeps, as replica lag varies.

### 11.2. Do Not Poll Too Aggressively

Excessively short poll intervals add unnecessary load to databases/services and worsen slowdowns. Choose intervals aligned with latency and query cost; apply backoff when needed. Conditions must have deadlines and query only relevant data.

## 12. Complete Example: Testing Asynchronous Message Processing

Suppose an API creates a shipment and emits `ShipmentRequested`; a worker updates the status to `SHIPPED`. The test must wait for the status of the exact shipment it created.

```java
@Test
void shipmentIsMarkedShippedAfterWorkerProcessesEvent() {
    String testId = UUID.randomUUID().toString();
    Shipment shipment = shipmentFixtures.createPending(testId);

    shipmentService.requestShipment(
        shipment.id(),
        "test-" + testId
    );

    await()
        .alias("shipment " + shipment.id() + " to become SHIPPED")
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(150))
        .untilAsserted(() -> {
            assertEquals(
                Optional.of(ShipmentStatus.SHIPPED),
                shipmentRepository.findStatusById(shipment.id())
            );
        });
}
```

This is an illustrative example; ensure fixtures create an isolated shipment, commands fire once, and workers process messages with matching correlation IDs. In teardown, await job completion or stop fixture workers before deleting the shipment. If the worker stalls, reports must capture job/message IDs and last state for analysis.

## 13. Finding Root Causes with Evidence Instead of Increasing Sleep

When a test fails intermittently, collect enough data to see what the test waited on, which data it used, and which resources were shared.

Capture:

- Test ID, run ID, attempt ID, worker ID, and test order seed.
- Fixture/data namespace and random seed.
- Awaited condition, poll interval, deadline, and poll count.
- State observed on the final poll.
- Job ID, message ID, correlation ID, and trace ID if available.
- Thread dumps or active tasks on timeout.
- Database connection/lock/transaction state when relevant.
- Browser console/network traces or screenshots.
- Created resources and cleanup status.

### 13.1. Comparing Passes and Failures

Compare two attempts on the same source/artifact:

- Which worker ran the test, and which tests ran concurrently?
- Were fixture IDs/seeds identical?
- How long did wait conditions take, and how did final states differ?
- Were any messages/jobs still incomplete?
- Did cleanup fire before background tasks stopped?
- Was there resource contention or connection pool exhaustion?

Vary one factor at a time to test hypotheses. Changing timeout, fixture, and concurrency together prevents knowing which change actually solved the issue.

### 13.2. Use Repeated Runs to Measure, Not to Hide

Repeating the same test helps measure failure rates and catch rare conditions. Record total runs, passes/failures, seeds, workers, and config. A passing re-run does not erase the initial failure; it is evidence of instability.

## 14. Diagnosing by Symptom

| Symptom | Common Cause | How to Verify |
|---|---|---|
| Fails immediately after sending async request | Reads state before worker finishes. | Wait on terminal condition by job/correlation ID. |
| Passes alone, fails in suite | Shared state, order dependency, or missing cleanup. | Run reversed order, check fixture owners and resource leaks. |
| Fails under high CI load | Tight timeout, pool exhaustion, or contention. | Inspect poll timeline, CPU/memory, DB pool, and queue lag. |
| Test picks up another test's record | Hardcoded ID or unfiltered query. | Use unique namespace and assert exact ID. |
| Next test fails because port/file exists | Cleanup skipped or shared resource. | Log owner, check teardown, use isolated ports/temp paths. |
| Message processed twice | Redelivery or non-idempotent command retry. | Inspect message ID, delivery attempts, and idempotency keys. |
| `@Transactional` test leaves data behind | Worker commits transaction on another thread. | Inspect transaction boundaries and clean up by namespace. |
| UI clicks before button is ready | Fixed delay or ambiguous locator. | Use stable locators and actionability/expect assertions. |
| Test times out while thread stays alive | Task ignores interrupt or executor not shut down. | Capture thread dump and manage worker/process lifecycle. |
| Failures change by timezone/date | Relies on default clock/locale. | Inject clock and set explicit timezone/locale. |

## 15. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Alternative |
|---|---|---|
| Raising `sleep` whenever a test fails | Slower tests while races persist. | Wait on bounded events/conditions. |
| Polling with side-effecting actions | Creates duplicate records/messages/payments. | Trigger action once, poll read-only state. |
| Hardcoded record IDs | Tests overwrite or misread data. | Unique namespace/UUID per invocation. |
| Sharing mutable fixtures | Order dependencies and parallel races. | Fresh fixtures or immutable baselines. |
| Cleaning up right after HTTP 202 | Workers have not finished reading data. | Await terminal job or stop workers before cleanup. |
| Assuming test transactions roll back everything | Async workers commit separate transactions. | Clean up by owner/namespace at proper boundaries. |
| Using `Thread.sleep` for UI waits | Sensitive to machine speed and animations. | Locator assertions/actionability waits. |
| Swallowing `InterruptedException` | Tasks ignore timeouts/cancellations. | Restore interrupt flag and abort task. |
| Retrying until pass | Masks flakiness and duplicates side effects. | Bounded retries preserving attempt history. |
| Suite-wide locks to dodge shared state | Kills concurrency and hides design flaws. | Isolate resources; narrow locks only when essential. |

## 16. Flaky Test Fixing Checklist

### Synchronization

- [ ] Test awaits specific business conditions or completion signals.
- [ ] Every wait has a bounded deadline and diagnostic timeout.
- [ ] Poll callbacks only read state without side effects.
- [ ] Async tasks/futures are awaited, cancelled, and shut down cleanly.
- [ ] Interrupts are never swallowed.
- [ ] UI tests use state-waiting locators/assertions instead of sleeps.

### Data and Fixtures

- [ ] Every invocation has a unique namespace/ID for mutable data.
- [ ] Fixtures establish complete preconditions without relying on earlier tests.
- [ ] Shared baselines are immutable.
- [ ] Queries filter strictly by test ID/correlation.
- [ ] Transaction boundaries are clear, especially for async workers.
- [ ] Cleanup deletes only test-owned resources after tasks stop.

### Concurrency and Environment

- [ ] No unintended static mutable state or shared resource paths/ports.
- [ ] Test order/concurrency reproducible via seeds.
- [ ] Clock, timezone, locale, and random seeds controlled.
- [ ] External dependencies stubbed or isolated in proper sandboxes.
- [ ] Resource limits/pools sized for worker count.

### Evidence and CI

- [ ] Reports store attempt, worker, seed, fixture ID, and final status.
- [ ] Timeouts log last observed state and correlation IDs.
- [ ] Retry passes never erase initial failures.
- [ ] Flaky rate tracked with explicit denominators.
- [ ] Quarantine includes owner, issue, expiry, and review.
- [ ] Test runs isolated, in suite, and in parallel on CI before declaring stability.

## 17. Sustaining Stability in CI/CD

Centralize condition-wait helpers, fixture factories, data namespaces, and cleanup utilities in a shared test library. Helpers must enforce sensible default timeouts, emit errors stating unmet conditions, and never auto-retry side effects. Fixture factories must tag resource owners so cleanup reclaims resources accurately.

In CI, monitor first-attempt pass rate, flaky rate, timeout phases, condition-wait durations, retry counts, test order seeds, worker concurrency, and cleanup failures. When tests flake, inspect raw attempt results and compare environments/fixtures rather than bumping suite-wide timeouts.

Run parallel tests and controlled order shuffles to expose shared state. For tests requiring real dependencies, manage service/container lifecycles per run and wait on health checks. When tests enter quarantine, keep running them in an observational lane where feasible with owners and expiries; never let quarantine become a permanent dumping ground for broken tests.

A flaky test is properly fixed when it waits on true signals, owns its own data, and stops all tasks before cleanup. Once those guarantees hold, CI speed can fluctuate while results stay stable—leaving timeouts solely as a guardrail when the system genuinely fails to complete.
