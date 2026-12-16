# Fixing Asynchronous Tests That Rely on Fixed Sleeps

Asynchronous tests typically verify an action initiated on another thread, background worker, message broker, scheduler, database, or browser. The action and the observed outcome do not necessarily happen at the same moment. A test using `Thread.sleep(1000)` to wait often appears stable on a personal machine, but can fail when CI is slow, runners are busy, or dependencies respond slower than expected. Increasing the sleep to several seconds only makes tests slower and still does not guarantee the condition has completed.

**The sustainable fix is to synchronize on a meaningful signal or condition, with a finite timeout and diagnostic evidence on expiration.** The test needs to wait for the exact event or state it is verifying: a future completes, a message arrives, a record reaches the expected state, an element becomes interactive, or a worker signals completion. The wait duration is only an upper bound so the test does not hang; it is not an assumption about when the system will definitely finish.

This practice guides identifying fixed sleeps, finding appropriate synchronization signals, fixing tests by async type, setting reasonable timeouts and polling, retaining failure evidence, cleaning up workers/resources, and verifying results in CI. Examples use Java and JUnit 5, though the principles apply across many frameworks.

## 1. Practice Context

Suppose an API receives an order creation request. The API returns immediately after recording the job; a background worker processes payment and updates the order status. The current test submits a request, waits one second, and then reads the database:

~~~java
@Test
void marksOrderAsPaid() throws Exception {
    OrderId orderId = checkoutApi.submitOrder(validRequest());

    Thread.sleep(1_000);

    Order order = orderRepository.findById(orderId).orElseThrow();
    assertEquals(OrderStatus.PAID, order.status());
}
~~~

The test has two problems:

- It assumes the worker always finishes within one second.
- It reads the database only once, even though the state might not be updated yet.

If the worker finishes after 100 ms, the test wastes nearly a full second. If the worker needs 1.2 seconds, the test fails even though the system works correctly. Raising the sleep to 5 seconds still allows the test to fail when the broker or database is slower, while making the whole suite run longer.

The fix objective is to wait for the order to reach the PAID state within a defined maximum window, and if not reached, clearly report the order ID, final status, build, and elapsed wait time.

## 2. Distinguishing Delay from Synchronization

`Thread.sleep(duration)` only pauses the current thread. It does not prove another worker has run, an event was published, a transaction committed, or the UI finished rendering.

Synchronization requires a condition directly related to the outcome:

| Mechanism | What Does the Test Wait For? | Suitable Use Case |
|---|---|---|
| Future/CompletionStage | Async task completes | API returns a future |
| CountDownLatch | One or more steps signal completion | Worker/test harness has synchronization hooks |
| BlockingQueue.poll(timeout) | Message/event appears | Consumer test receiving events |
| Awaitility/condition polling | Observed state satisfies predicate | Database eventual consistency, service state |
| Explicit UI wait | Element/state reaches condition | Selenium/browser automation |
| Test-controlled scheduler/clock | Logical time advances under control | Retries, expiry, scheduled jobs |

Choose the signal closest to the behavior being verified. Do not wait on an internal signal that does not prove the external outcome the test cares about.

## 3. Why Do Fixed Sleeps Create Flaky Tests?

Fixed sleeps create a hidden timing assumption. The actual duration of an operation can vary due to:

- CPU contention and runner scheduling.
- Garbage collection or JVM warm-up.
- Network latency and retries.
- Queue backlog or consumer rebalancing.
- Database locks, commits, and replication lag.
- Container startup and readiness.
- Browser rendering, animations, and asynchronous requests.
- Parallel tests sharing resources.
- Clock/timezone or scheduler behavior.

A sleep that is too short causes random failures. A sleep that is too long increases runtime and hides performance degradation. Both cause tests to deliver poor-quality signals.

## 4. Finding and Classifying Sleeps in Tests

Search for calls that may be used for synchronization:

~~~bash
rg -n "Thread\.sleep|sleep\(" src/test
~~~

Not every sleep has the same meaning. Classify each occurrence:

- Waiting for a worker or future to complete.
- Waiting for a message or event to be received.
- Waiting for database/eventual consistency.
- Waiting for UI rendering or animation.
- Waiting for a scheduler to run.
- Waiting a period of time to verify the absence of an event.
- Intentionally testing time-dependent behavior.

The first several cases can usually be replaced with signals or conditions. For time-dependent behavior, control the clock/scheduler. For negative assertions, use a bounded observation window and a way to prove the event did not occur within that window; you cannot conclude "never happens" from a single instantaneous check.

## 5. Collecting Evidence Before Fixing

Before modifying the test, preserve data that helps understand the failure:

- Test ID, suite, run ID, and attempt.
- Commit SHA, build ID, and dependency versions.
- Time from submission until the test observed the result.
- Order or resource status at each point in time.
- Worker logs, queue offset/message ID, and correlation ID.
- Database transaction/commit reference if available.
- Runner, parallelism, and resource metrics.
- Current sleep duration.
- Fail/pass occurrences and retry history.

Rerunning the test does not mean the cause has been found. Preserve the initial failed attempt, because a passing retry can mask a race condition or timing issue.

## 6. Defining the Success Condition Before Choosing a Wait Mechanism

Explicitly write the test oracle. In this example:

- Trigger: submit a valid order.
- Expected behavior: worker processes and order transitions to PAID.
- Observable condition: repository returns an order with status PAID.
- Maximum wait: e.g., 5 seconds per the test environment's SLA.
- Failure evidence: order ID, final status, wait duration, and correlation ID.

Do not use a weak condition like "worker thread started" if what the test requires is "order has been persisted with status PAID." The start signal only proves the worker was scheduled, not that the business operation finished.

## 7. Fixing with Awaitility for Eventual Consistency States

If the test observes state via a repository without a direct future or event, condition polling is a suitable choice. Awaitility is a popular Java library for waiting until a condition holds within a bounded time.

Illustrative Gradle dependency:

~~~kotlin
dependencies {
    testImplementation("org.awaitility:awaitility:4.2.2")
}
~~~

Illustrative Maven dependency:

~~~xml
<dependency>
    <groupId>org.awaitility</groupId>
    <artifactId>awaitility</artifactId>
    <version>4.2.2</version>
    <scope>test</scope>
</dependency>
~~~

Example fixed test:

~~~java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

@Test
void marksOrderAsPaid() {
    OrderId orderId = checkoutApi.submitOrder(validRequest());

    await()
        .alias("order should become PAID: " + orderId)
        .atMost(Duration.ofSeconds(5))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            Order order = orderRepository.findById(orderId).orElseThrow();
            assertThat(order.status()).isEqualTo(OrderStatus.PAID);
        });
}
~~~

The test finishes as soon as the assertion passes. If five seconds expire, Awaitility reports a timeout and retains the latest exception/assertion as the cause. The timeout is an upper bound; the polling interval is the check frequency, not a fixed wait before asserting.

## 8. Choosing Timeouts Based on SLA and Environment

Do not pick a timeout merely by increasing the number until the test turns green. Base it on:

- SLA or contract of the operation.
- Latency distribution in the test environment.
- Startup/warm-up time.
- Queue backlog and consumer capacity.
- Slowest supported CI runner.
- Time budget allowed for the test suite.
- Criticality of the failure.

The timeout needs to be wide enough to absorb normal variance yet short enough to detect regressions. Different timeouts can be used by operation type: very short for unit-level async, longer for integration with brokers/databases, and UI end-to-end tests may need more time.

Do not set infinite timeouts. Do not use the same default timeout across all systems if SLAs differ.

## 9. Choosing the Polling Interval

The polling interval determines how frequently the condition is checked:

- Too small an interval creates unnecessary load on the database or service.
- Too large an interval increases detection latency and lengthens the test.
- The interval should balance the cost of reading state against desired responsiveness.

For example, 50–200 ms may suit a lightweight local repository test; environments with heavy API/database calls may need longer intervals. These are starting values to measure, not universal standards.

If a direct event or future exists, prefer waiting on the signal instead of continuous polling.

## 10. Setting Aliases and Retaining Failure Diagnostics

A condition wait should have a descriptive name:

~~~java
await()
    .alias("payment event for order " + orderId)
    .atMost(Duration.ofSeconds(8))
    .until(() -> paymentEvents.containsKey(orderId));
~~~

On timeout, the message should help investigators know what was being waited on and which resource was involved. Additional logs/diagnostics can be added upon timeout:

~~~java
try {
    await()
        .alias("order status PAID: " + orderId)
        .atMost(Duration.ofSeconds(5))
        .until(() -> orderRepository.statusOf(orderId) == OrderStatus.PAID);
} catch (ConditionTimeoutException timeout) {
    log.info("Order {} final status: {}", orderId,
        orderRepository.statusOf(orderId));
    log.info("Correlation ID: {}", correlationId);
    throw timeout;
}
~~~

Diagnostics must not mask the original exception. If reading the final status also errors, log the secondary error and keep the original timeout as the primary failure. Avoid putting secrets, tokens, or sensitive data in logs.

## 11. Using Future When the API Provides a Completion Signal

If the production API returns a `CompletableFuture` or `CompletionStage`, wait on the future directly:

~~~java
@Test
void calculatesPriceAsynchronously() throws Exception {
    CompletableFuture<Price> result =
        pricingService.calculateAsync(validCart());

    Price price = result.get(3, TimeUnit.SECONDS);

    assertEquals(new BigDecimal("120.00"), price.total());
}
~~~

`get(timeout, unit)` enforces a time limit and throws `TimeoutException` if the task does not finish. The test does not need to sleep and then inspect a shared variable.

If the API returns a `CompletionStage`, `toCompletableFuture()` can be used when the implementation supports those semantics. Do not call an unbounded `join()` in tests because it can hang indefinitely if the worker never finishes.

## 12. Distinguishing Task Completion from Business Completion

A future may complete when the request is enqueued, not when the business workflow has ended. Check the future's contract:

- Does the future complete when work is accepted?
- When the worker finishes processing?
- When the database commits?
- When the event is published?
- When downstream consumers finish processing?

The test must wait for the exact milestone it verifies. If the future only confirms enqueueing, after `get()` you may still need to wait for business state or an event consumer. Do not infer semantics from a method name like `submitAsync`.

## 13. Using CountDownLatch When the Test Has a Completion Hook

When the test harness controls a callback or listener, CountDownLatch provides a one-shot signal:

~~~java
@Test
void invokesCompletionListener() throws Exception {
    CountDownLatch completed = new CountDownLatch(1);
    AtomicReference<Result> result = new AtomicReference<>();

    service.startAsync(input, value -> {
        result.set(value);
        completed.countDown();
    });

    assertTrue(completed.await(3, TimeUnit.SECONDS),
        "completion callback was not invoked");

    assertEquals(Result.SUCCESS, result.get());
}
~~~

`await(timeout, unit)` returns false on expiration. The assertion should clearly state that the callback was not invoked. `AtomicReference` shares the result between the callback thread and the test thread with proper memory visibility.

Do not create a latch and call `countDown()` immediately after launching the task; that only confirms the test reached that line, not that the worker finished.

## 14. Do Not Use CountDownLatch to Check the Wrong Layer

If the callback is only an internal detail while the behavior to verify is that data was persisted or an event reached a consumer, a latch may signal too early. Place the synchronization boundary closest to the oracle.

For example, a "request accepted" callback is not equivalent to "payment settled." A settlement test should wait on the payment state/event with the corresponding contract. If no observable signal exists, create an appropriate test seam or probe instead of adding a delay.

## 15. Using BlockingQueue to Wait for Messages/Events

For a message consumer in tests, a queue can receive events and wait with a timeout:

~~~java
@Test
void publishesOrderPaidEvent() throws Exception {
    BlockingQueue<OrderPaidEvent> received = new LinkedBlockingQueue<>();
    subscription = eventBus.subscribe(OrderPaidEvent.class, received::offer);

    OrderId orderId = checkoutApi.submitOrder(validRequest());

    OrderPaidEvent event = received.poll(5, TimeUnit.SECONDS);

    assertNotNull(event, "OrderPaidEvent was not received within 5 seconds");
    assertEquals(orderId, event.orderId());
}
~~~

`poll(timeout, unit)` both waits and returns null on expiration. It is more suitable than sleeping and then reading a list that might not be updated yet.

Register the subscriber before triggering to avoid missing the event. Use a correlation ID or order ID to select the right message, especially when multiple tests run in parallel.

## 16. Filtering Events by Correlation ID

A shared queue can receive events from other tests. Do not take the first message and assume it belongs to the current test.

You can wait until the matching correlation is received:

~~~java
OrderPaidEvent matching = await()
    .atMost(Duration.ofSeconds(5))
    .until(() -> receivedEvents.stream()
        .filter(event -> event.orderId().equals(orderId))
        .findFirst()
        .orElse(null), Objects::nonNull);
~~~

In parallel systems, it is better to use a dedicated queue/subscription per test or a consumer that dispatches events by key. Define how consumed events are removed and how to unsubscribe so listeners are not retained between tests.

## 17. Waiting for Database Eventual Consistency

An operation may commit on the primary while the test reads a replica or a projection updated asynchronously. If the contract permits eventual consistency, the test must wait for the observed state to meet the condition.

~~~java
await()
    .alias("customer projection should contain the new email")
    .atMost(Duration.ofSeconds(6))
    .pollInterval(Duration.ofMillis(150))
    .untilAsserted(() -> {
        CustomerView view = customerReadModel.find(customerId);
        assertThat(view.email()).isEqualTo(expectedEmail);
    });
~~~

Read the exact read model used by consumers. Do not read the primary directly to prove the projection updated if the test is checking projection consistency. The timeout should be based on the system's consistency target.

## 18. Do Not Poll Using Weak or Unstable Conditions

The predicate should check the exact expected state and be safe to call repeatedly. Avoid predicates with side effects:

~~~java
// Bad: each poll attempt creates another order.
await().until(() -> checkoutApi.submitOrder(request()) != null);
~~~

Instead, trigger once and poll the created resource:

~~~java
OrderId orderId = checkoutApi.submitOrder(request());
await().until(() -> orderRepository.statusOf(orderId) == OrderStatus.PAID);
~~~

The predicate should not mutate data, resend commands, increment counters, or unintentionally consume messages. If reading has side effects such as queue polling, use an explicit message-receiving mechanism rather than repeating the same operation uncontrollably.

## 19. Waiting on Multiple Related Conditions

A workflow may require multiple conditions: the order is PAID and the event has been published. Both can be waited on in one assertion:

~~~java
await()
    .atMost(Duration.ofSeconds(8))
    .untilAsserted(() -> {
        assertThat(orderRepository.statusOf(orderId))
            .isEqualTo(OrderStatus.PAID);
        assertThat(eventStore.containsOrderPaid(orderId))
            .isTrue();
    });
~~~

Only do this if both conditions belong to the same behavior the test is verifying. If one condition depends on another system and needs separate diagnosis, split into two waits with clear aliases to see which step timed out.

Do not let a single broad wait hide which condition was met and which was not.

## 20. Selenium: Using Explicit Waits for UI

UI tests should not sleep after clicking to guess when the page finishes:

~~~java
driver.findElement(By.id("submit")).click();
Thread.sleep(2_000);
assertEquals("Completed", driver.findElement(By.id("status")).getText());
~~~

Use WebDriverWait with conditions:

~~~java
driver.findElement(By.id("submit")).click();

WebDriverWait wait = new WebDriverWait(driver, Duration.ofSeconds(8));
WebElement status = wait.until(
    ExpectedConditions.visibilityOfElementLocated(By.id("status"))
);

assertEquals("Completed", status.getText());
~~~

Choose the appropriate condition: visibility, clickability, text, URL, attribute, or stale element replacement. `visibility` does not guarantee the element is interactable; if the test needs to click next, wait for `elementToBeClickable`.

## 21. Avoid Arbitrarily Mixing Implicit and Explicit Waits

Selenium implicit waits affect every element lookup; explicit waits wait for a specific condition. Mixing the two mechanisms can make total wait times unpredictable and cause timeouts to extend longer than expected.

Prefer a consistent policy, typically explicit waits for state transitions. Keep implicit waits at a level that does not cause unintended stacking per your framework's guidelines. Do not add a sleep after an explicit wait, because the condition already proves the desired state.

## 22. Waiting for Animations and Network via UI Signals

A UI may display an element before an animation finishes or background requests complete. Choose a condition reflecting actual user interactability:

- Spinner disappears.
- Button is enabled.
- Modal closes.
- Text/status reaches expected value.
- Loading state transitions to ready.
- Critical requests finish if the framework supports observing network activity.

Avoid waiting for a hard-coded animation duration. If the application exposes a state attribute or accessibility signal, use it as the condition. If the animation itself is the behavior under test, use a controllable clock/scheduler in tests or assert transitions per contract instead of arbitrary delays.

## 23. For Scheduled Jobs, Control the Scheduler Instead of Waiting Real Time

If a test needs to check a job that runs after an interval, long sleeps in tests are unnecessary. Decouple time logic from the real scheduler:

- Inject `Clock` to control the current instant.
- Use a test scheduler or virtual time if supported by the framework.
- Invoke the trigger method directly when the goal is to verify job behavior.
- Use a separate integration test to verify real wiring/scheduling.

Do not mock time in a test whose main purpose is verifying production cron configuration if real scheduling is a requirement. In that case, use a bounded integration test with clear evidence.

## 24. Negative Assertions: Verifying Something Did Not Happen

A test may need to prove no message or side effect occurred within an observation window. That cannot be concluded by checking immediately after the trigger, because an event can arrive late.

Approach:

- Define the observation window per contract.
- Use a queue/listener with a timeout to observe events.
- If an event arrives within the window, fail immediately.
- If the window expires with no event, pass with a clearly scoped conclusion.
- Clean up the subscription after the assertion.

Example:

~~~java
OrderCancelledEvent event =
    cancellationEvents.poll(500, TimeUnit.MILLISECONDS);

assertNull(event, "No cancellation event should be published");
~~~

The conclusion applies only to the 500 ms window and chosen environment conditions. Do not write messages claiming "event never occurs" if the test only observes a finite window.

## 25. Placing Timeouts at the Right Layer

Multiple timeouts may exist:

- Operation/future timeout.
- Condition wait timeout.
- HTTP client or database query timeout.
- Test method timeout.
- Test task/pipeline job timeout.

The outermost timeout should be larger than internal timeouts plus reasonable cleanup/diagnostics time. If the test framework timeout is shorter than Awaitility's, the framework may interrupt the test before the condition wait provides a useful message.

Do not set overly large timeouts at every layer. Document which timeout protects which behavior and avoid nested retries inside retries that make actual durations unpredictable.

## 26. Cleaning Up Workers, Listeners, and Resources on Timeout

A test timeout does not mean workers stop automatically. When a test fails, a worker may continue writing to the database or publishing events and affect the next test.

Cleanup needs to:

- Unsubscribe listeners.
- Cancel futures/tasks if the API supports it and cancellation semantics are safe.
- Shut down test-created executors.
- Delete fixtures scoped to the test's namespace.
- Close browsers, clients, and containers.
- Wait for workers to stop within bounds.
- Preserve logs/evidence before deleting resources needed for investigation.

Use `try/finally`, JUnit extensions, or resource abstractions so cleanup always runs. Do not blindly call `shutdownNow()` if tasks hold shared resources; understand worker interrupt handling.

## 27. Example of Safe ExecutorService Management

~~~java
@Test
void backgroundTaskCompletes() throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();

    try {
        Future<String> future = executor.submit(() -> {
            return service.process(input());
        });

        String result = future.get(3, TimeUnit.SECONDS);

        assertEquals("DONE", result);
    } finally {
        executor.shutdown();
        if (!executor.awaitTermination(1, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(1, TimeUnit.SECONDS),
                "Executor did not terminate");
        }
    }
}
~~~

If the executor is a shared test fixture, do not shut it down in individual tests; the lifecycle owner must close it after the corresponding scope. Do not swallow interruptions. If the test thread is interrupted, restore the interrupt flag and exit appropriately.

## 28. Distinguishing Timeout from Retry

A timeout is the limit for waiting on a condition. A retry is re-executing an operation or test. Do not replace a timeout by repeatedly invoking a command.

Dangerous example:

~~~java
await().until(() -> checkoutApi.submitOrder(request()).isAccepted());
~~~

Each poll can create a new order. Trigger the operation once, keep the ID, and then poll only the state of that same resource.

Only retry commands when the operation is idempotent or carries an idempotency key and a defined retry policy. Tests should not accidentally create repeated side effects just to wait for a result.

## 29. Avoiding Turning Retries into a Way to Mask Flaky Tests

If a test fails on the first run and passes on retry, preserve both results. Retries can help diagnose or follow policy, but do not prove a race has been fixed.

When a test must retry a condition, the condition must be safe to observe repeatedly. Do not retry the entire test to hide setup bugs, shared state, or product races. Measure timeout frequency and monitor trends after replacing fixed sleeps.

## 30. Writing Meaningful Wait Helpers

If many tests repeat the same condition, create a domain-specific helper:

~~~java
public final class OrderAwaiter {
    private final OrderRepository orders;

    public OrderAwaiter(OrderRepository orders) {
        this.orders = orders;
    }

    public Order waitUntilPaid(OrderId orderId) {
        AtomicReference<Order> observed = new AtomicReference<>();

        await()
            .alias("order " + orderId + " should become PAID")
            .atMost(Duration.ofSeconds(5))
            .until(() -> {
                Order order = orders.findById(orderId).orElse(null);
                observed.set(order);
                return order != null && order.status() == OrderStatus.PAID;
            });

        return observed.get();
    }
}
~~~

Helpers should make the condition, timeout, and failure diagnostics explicit. Do not create a generic `waitForEverything()` accepting arbitrary lambdas that hides default timeouts or swallows exceptions. Keep timeouts configurable per test if SLAs differ.

## 31. Polling Exceptions: Distinguishing Not-Ready State from Real Errors

During polling, some intermediate states are normal: record does not exist yet, projection not updated yet. However, database connection errors, permission denied, or schema mismatches may be real failures.

Do not catch all exceptions and return false. Doing so turns obvious infrastructure errors into hard-to-diagnose timeouts. Only treat expected "not ready yet" states such as temporary null/not-found as pending; let unexpected exceptions fail immediately and retain the stack trace.

If the polling library supports ignoring exceptions, ignore only analyzed exception types with a specific justification.

## 32. Do Not Poll Too Aggressively Against Real Dependencies

Continuously polling a database or API can create extra load and slow down the very task being awaited. Especially in parallel CI, hundreds of tests polling one service simultaneously can create a feedback loop.

Measures:

- Choose an appropriate poll interval.
- Poll the specific record/key, avoiding full-table queries.
- Use events/webhooks/futures when available.
- Limit remote calls.
- Add jitter/backoff if dependencies are rate-limited and the library supports it.
- Track poll count and wait duration.
- Do not poll production endpoints in tests unless authorized.

Polling is an observation mechanism and should not become the primary load on the test suite.

## 33. Checking Visibility and Memory Ordering

When worker threads update shared state, tests need primitives with proper memory visibility. Unsynchronized plain variables may prevent the test thread from seeing updates even after the worker wrote them.

Prefer:

- `Future.get()` to receive task results.
- `CountDownLatch` or semaphores with happens-before semantics.
- `BlockingQueue` for message handoff.
- `AtomicReference`/`AtomicBoolean` when sharing state.
- Appropriate concurrent collections.

Avoid mutable ArrayLists or plain booleans read/written by multiple threads without synchronization. If state is read through a database/service, follow that source's consistency contract.

## 34. Ensuring Test Isolation and Correlation

An asynchronous test may leave a late worker running after the test fails. This easily causes cross-test contamination.

Use:

- Unique order/customer/test IDs.
- Dedicated correlation ID per invocation.
- Dedicated queue/topic/subscription or filtering by key.
- Appropriate database namespace or transaction isolation.
- Owned temporary resources.
- Cleanup deleting only the current test's data.

Do not use shared fixed IDs when the suite runs in parallel. If deterministic IDs are needed, derive them from test context or an injected generator.

## 35. Complete Practice Example: Before and After

**Before fixing**

~~~java
@Test
void orderIsPaidAfterSubmission() throws Exception {
    OrderId orderId = checkoutApi.submitOrder(validRequest());

    Thread.sleep(2_000);

    Order order = orderRepository.findById(orderId).orElseThrow();
    assertEquals(OrderStatus.PAID, order.status());
}
~~~

**After fixing**

~~~java
@Test
void orderIsPaidAfterSubmission() {
    String correlationId = UUID.randomUUID().toString();
    OrderId orderId = checkoutApi.submitOrder(
        validRequest().withCorrelationId(correlationId)
    );

    AtomicReference<Order> lastObserved = new AtomicReference<>();

    try {
        await()
            .alias("order " + orderId + " should become PAID")
            .atMost(Duration.ofSeconds(5))
            .pollInterval(Duration.ofMillis(100))
            .until(() -> {
                Order order = orderRepository.findById(orderId).orElse(null);
                lastObserved.set(order);
                return order != null && order.status() == OrderStatus.PAID;
            });
    } catch (ConditionTimeoutException timeout) {
        Order finalOrder = lastObserved.get();
        log.error("Timed out waiting for order {}. Last observed status: {}. Correlation: {}",
            orderId,
            finalOrder == null ? "NOT_FOUND" : finalOrder.status(),
            correlationId);
        throw timeout;
    }

    assertThat(orderRepository.findById(orderId).orElseThrow().status())
        .isEqualTo(OrderStatus.PAID);
}
~~~

The test triggers once, waits on the condition for the same order, and retains the last observed status on timeout. In real code, the observed object can be returned from a helper to avoid querying the repository again. Ensure diagnostics do not mask the original exception.

## 36. Analyzing Failures After Replacing Sleep

If the test still times out, do not immediately increase the timeout. Check in order:

1. Was the trigger sent exactly once?
2. Did the worker receive the job/message?
3. Is the consumer running and healthy?
4. Are there deserialization or validation errors?
5. Did the transaction commit?
6. Is the test reading the right database/schema/read model?
7. Is the condition checking the right state?
8. Does the correlation ID match the resource?
9. Is the worker blocked by a lock or shared resource?
10. Is the timeout appropriate for the SLA and CI runner?

Distinguish a test timeout because the condition was not met from a test timeout because a query/poll call hung. Each polling call should have a client-layer timeout if a remote query can block.

## 37. Measuring and Selecting Timeouts with Data

Collect wait durations across multiple runs:

- Median and high percentiles (e.g., p95/p99).
- Timeout rate.
- Poll count.
- Time from trigger to worker start.
- Time from worker start to commit.
- Time from commit to read-model visibility.
- Differences between local/CI and by runner class.

Use data to set timeouts with headroom suited to the environment and SLA. If p99 trends upward, that may be a performance regression or queue backlog; do not simply widen timeouts to mask the trend.

## 38. Integrating into JUnit 5

JUnit 5 can place a timeout on a test method as an outer safeguard:

~~~java
@Test
@Timeout(value = 10, unit = TimeUnit.SECONDS)
void processesOrderWithinExpectedWindow() {
    // Trigger once and wait for a condition with its own timeout.
}
~~~

The method timeout should be larger than the condition timeout plus reasonable assertion/cleanup time. If the method timeout cuts off before the condition timeout, diagnostics from Awaitility might not be logged. Configure executors and cleanup so background threads do not stay alive after the test ends.

Do not treat `@Timeout` as a synchronization mechanism. It only caps total test method duration.

## 39. Verifying the Test After Refactoring

After replacing sleeps:

- Run the standalone test multiple times.
- Run the test within the relevant suite.
- Run with CI-like parallelism.
- Run on supported runners/environments.
- Verify no fixed sleep remains for waiting on that behavior.
- Verify timeout failures contain useful diagnostic information.
- Verify workers/listeners/resources are cleaned up.
- Verify the test does not create repeated side effects.
- Compare runtime before/after.
- Preserve reports and attempt history.

Do not run once and conclude flakiness is gone. Repeated runs and CI evidence confirm the test no longer depends on lucky timing.

## 40. CI/CD Integration and Handling Timeouts

CI reports should retain:

- Test ID and attempt.
- Commit/build/dependency versions.
- Timeout limit and elapsed duration.
- Poll interval and poll count if applicable.
- Trigger/correlation/resource ID.
- Last observed state.
- Worker/consumer logs and exceptions.
- Runner, parallelism, and environment.
- Cleanup result.

If a timeout is due to product behavior slower than the SLA, handle it as a defect/performance issue. If due to the test harness or environment dependencies, classify clearly and create appropriate action items. Do not quarantine a test simply because it timed out after refactoring; evidence is needed to determine root cause and assess coverage risk.

## 41. Anti-Patterns When Synchronizing Asynchronous Tests

| Anti-Pattern | Why It Is Problematic | Fix |
|---|---|---|
| Sleeping a fixed duration then asserting | Guesses completion timing | Wait for signal/condition |
| Increasing sleep to reduce failures | Slower yet still flaky | Define SLA and observable state |
| Unbounded Future | Can hang the test forever | `get(timeout, unit)` |
| Polling re-issues command | Repeated side effects | Trigger once, poll same resource |
| Catching all exceptions and returning false | Hides real errors as timeouts | Handle only expected intermediate states |
| Polling too frequently | Adds load to service/database | Choose interval or event signal |
| Taking first event from shared queue | Picks up another test's event | Correlation ID and isolated subscription |
| Cleanup does not stop workers | Subsequent tests get polluted | Cancel/close/unsubscribe with lifecycle |
| Retrying test to pass | Masks race and initial failure | Preserve attempts, fix synchronization |
| Overly wide timeout | Slows feedback and hides regressions | Base on SLA/latency evidence |

## 42. Fixed-Sleep Refactoring Checklist

~~~markdown
# Async test synchronization checklist

## Understand the behavior
- [ ] Trigger and expected outcome are clearly defined
- [ ] Observable condition/signal proves the exact behavior
- [ ] Task accepted is distinguished from business operation completed
- [ ] Failure evidence and attempt history are preserved

## Replace fixed delay
- [ ] Appropriate Future/latch/queue/event/condition/explicit UI wait is used
- [ ] Operation is triggered exactly once
- [ ] Predicate has no side effects
- [ ] Events are filtered by correlation/resource ID
- [ ] Sleep is not used as synchronization

## Timeout and diagnostics
- [ ] Finite timeout based on SLA/environment
- [ ] Poll interval suited to observation cost
- [ ] Timeout reports the test/resource/condition awaited
- [ ] Last observed state and correlation ID are preserved
- [ ] Real exceptions are not swallowed into timeouts

## Isolation and cleanup
- [ ] Workers/futures have cancellation/termination strategy
- [ ] Listeners/subscriptions are closed
- [ ] Test data and resources have dedicated namespaces
- [ ] Cleanup runs on assertion failure or timeout
- [ ] Late workers do not affect subsequent tests

## CI validation
- [ ] Standalone test and suite run repeatedly
- [ ] Parallel execution verified
- [ ] Runtime and timeout rate checked
- [ ] Evidence is sufficient to distinguish product/test/infra failure
~~~

## 43. Concluding Principles

Fix asynchronous tests that rely on fixed sleeps by identifying the exact behavior to await, and then synchronizing on an observable signal or condition. Use futures when tasks have completion contracts, latches when tests have callbacks, queues when waiting for events, condition polling when eventual consistency states must be observed, and explicit waits for UI.

Every wait needs a finite timeout, clear aliases/diagnostics, a predicate safe for repeated calls, and cleanup for workers/resources. Trigger commands only once; preserve correlation ID, last observed state, and attempt history for timeout analysis. Timeouts are upper bounds, not predictions of completion time. For time-dependent behavior, control the clock or scheduler rather than sleeping against wall-clock time.

The practice flow should maintain **trigger → observable signal/condition → bounded wait → assertion → diagnostic evidence on timeout → cleanup → repeated/CI validation**. When tests wait for the condition they actually need to verify, they run fast when the system responds fast, stay bounded when the system is slow, and produce investigable failures.
