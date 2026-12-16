# Awaitility or Bounded Polling Mechanisms to Await Recovery

## Learning Objectives

After this lesson, learners will be able to:

- Explain why recovery testing must wait for eventual state rather than assuming the system is ready immediately after an action.
- Use Awaitility to await asynchronous conditions with clear timeouts, poll intervals, and diagnostics.
- Build an alternative bounded polling mechanism based on a monotonic clock.
- Choose recovery conditions that reflect business flows, data, and SLIs/SLOs rather than checking only a health endpoint.
- Avoid retrying side effects, ignoring overly broad exceptions, or creating polling load that worsens an incident.
- Evaluate wait outcomes against timeouts, RTO, and post-recovery stability criteria.

## 1. Why Bounded Waiting Is Needed When Testing Recovery

In distributed systems, recovery actions rarely finish instantaneously. After a database failover, the new endpoint may accept connections while replicas are still catching up. After restarting a service, readiness may turn healthy before caches warm up or consumers drain backlogs. After removing a fault injection, older requests may still be retrying or queues may still hold pending items.

If a test checks once immediately, it may fail due to a valid intermediate state. If it uses a fixed `Thread.sleep()`, it may wait too long when the system recovers quickly or still check too early when the system recovers slowly. A reliability test must wait until the desired condition genuinely holds, yet enforce a time bound so it never hangs indefinitely.

That is the role of **bounded polling**:

1. Execute the action that triggers state transition once.
2. Read observable state periodically.
3. Return immediately once the condition is met.
4. Fail clearly when the deadline expires.
5. On failure, provide enough data to show which state failed to recover.

Awaitility is a Java library supporting asynchronous condition waiting in this style. A custom polling loop can be used when adding a library is not possible, while still preserving principles around deadlines, intervals, exceptions, and diagnostics.

## 2. Separating Action, Intermediate State, and Recovery Condition

A common mistake is repeating the triggering action inside every poll iteration—for instance, calling `restartDatabase()` inside each check of whether the database is ready. That can prevent the system from ever stabilizing.

Separate three parts:

- **Action:** the operation starting recovery, such as removing a fault, promoting a replica, or restarting an instance. Typically executed once.
- **Observation:** reading current state, such as fetching the leader, reading replication lag, or querying a transaction by ID. Repeatable if safe.
- **Assertion:** the condition that must hold before the test proceeds, such as the new leader accepting writes and acknowledged data remaining intact.

Example failover flow:

```text
Record transaction watermark
             |
             v
Trigger failover once
             |
             v
Poll topology / leader state
             |
             v
New leader confirmed?
       |             |
      Not yet       Yes
       |             |
       v             v
  Wait next      Verify business read/write
   poll                |
                       v
              Replication and data accurate?
                 |           |
                Not yet     Yes
                 |           |
                 v           v
             Continue       Finish PASS
              polling
```

Recovery conditions should be defined according to the service contract. "Process is running", "HTTP 200", or "pod Ready" may be necessary signals, yet are usually insufficient to prove business flows work properly.

## 3. Using Awaitility for Asynchronous Conditions

### 3.1 Basic structure

In Java, Awaitility lets you declare a maximum timeout, an interval between checks, and the target condition. The following example uses Awaitility 4.x with AssertJ:

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

await()
    .alias("database becomes ready after failover")
    .pollInterval(Duration.ofMillis(200))
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(databaseClient.isReady()).isTrue()
    );
```

The test evaluates `databaseClient.isReady()` repeatedly at each poll interval until the assertion passes or 15 seconds elapse. When the condition passes early, the test proceeds right away without waiting out the full timeout.

`alias` names the awaited condition, making timeout error messages easier to identify. Timeouts must be finite and aligned with the recovery duration allowed by the scenario.

### 3.2 `until` and `untilAsserted`

Two common forms:

- `until(...)` is used when an expression returns a boolean or an inspectable value.
- `untilAsserted(...)` is used when running an assertion on each evaluation; if the assertion fails, polling continues until it passes or times out.

Example with a boolean condition:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(250))
    .until(() -> healthClient.isServing());
```

Example checking converged data:

```java
await()
    .alias("replica catches up to recovery watermark")
    .atMost(Duration.ofSeconds(30))
    .pollInterval(Duration.ofMillis(500))
    .untilAsserted(() -> {
        long appliedPosition = replicaClient.lastAppliedPosition();
        assertThat(appliedPosition).isGreaterThanOrEqualTo(targetPosition);
    });
```

If the condition returns `false` or the assertion fails, polling continues. When writing conditions, keep each evaluation short and enforce its own timeout on inner network calls or queries.

### 3.3 Waiting for sustained stability

A condition passing transiently does not guarantee the system has stabilized. For example, readiness may flap as a dependency remains unstable. You can require the condition to remain true for a duration:

```java
await()
    .alias("service remains healthy")
    .during(Duration.ofSeconds(3))
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(250))
    .until(() -> healthClient.isServing());
```

`during` is useful when verifying state stability across multiple observations. The hold duration must fit the failure mode and does not replace checking actual data or transactions.

## 4. Choosing Timeout and Poll Interval

### 4.1 Timeouts must be finite and justified

A timeout should not be an arbitrary number. Determine:

- The service's RTO or target recovery time.
- Remaining test time budget after setup and fault injection.
- Maximum duration of a single observation call.
- Typical latency and acceptable variance in CI/test environments.
- Time needed to verify data and side effects after endpoints become ready.

If RTO is 60 seconds, do not let a single polling step wait 60 seconds before starting business verification; total elapsed time would then exceed the objective. Allocate budget across failover, readiness, data catch-up, and business validation.

### 4.2 Poll interval is a load choice

Polling too frequently increases check requests and can add load to a recovering service. Polling too sparsely delays detecting when the condition was met. Choose the interval based on the latency of the observed process and the cost of each check.

| Condition Type | Starting Reference Interval | Notes |
| --- | --- | --- |
| Lightweight health/readiness | 100–500 ms | Suitable only when endpoint is cheap and concurrent tests are few. |
| Topology/leader state | 250 ms–1 s | Avoid hammering management APIs too frequently. |
| Replication lag or backlog | 500 ms–2 s | Metrics may update on their own cadence. |
| Expensive business query reconciliation | 1–5 s or longer | Use small indexed queries; never scan full tables each poll. |

These ranges are illustrative starting points. Measure observation cost, metric update cadence, and concurrent test count. If multiple tests poll the same endpoint, use longer intervals or jitter to avoid synchronized request waves.

### 4.3 Poll delay and start timing

If the system definitely requires an initialization interval before the condition can possibly pass, a poll delay can be set. However, do not use fixed delays to replace polling. If the state can be reached earlier, early polling shortens test runtime; if it takes longer, the timeout still bounds total wait time.

## 5. Handling Exceptions During Polling

During recovery, some transient errors are expected: `connection refused` while a service starts, a replica not yet promoted, or an API returning unavailable. However, do not ignore all exceptions indiscriminately, or configuration, authentication, or bad-data bugs may stay hidden until timeout.

Ignore only exception types identified as expected transient states. For example, with a client that may throw `TransientDataAccessException` while the database switches over:

```java
await()
    .alias("database accepts queries after restart")
    .ignoreException(TransientDataAccessException.class)
    .pollInterval(Duration.ofMillis(300))
    .atMost(Duration.ofSeconds(20))
    .until(() -> databaseClient.ping());
```

Exception names and classification must match your actual driver/framework. Do not broadly call `ignoreExceptions()` without a clear reason. Errors such as access denied, schema mismatch, or bad-data assertions should usually fail fast rather than be treated as waiting states.

If a non-ignored exception occurs, let the test fail with the root cause. If an exception is ignored, record its occurrence count or last details so you know what states the system passed through during recovery.

## 6. Polling Conditions Must Be Safe and Repeatable

Polling means the expression is invoked repeatedly. Therefore, the condition should primarily read state. Never put side-effecting operations inside a polling lambda.

**Avoid:**

```java
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    orderService.createOrder(command); // May create multiple orders
    assertThat(orderRepository.countByCustomer(customerId)).isEqualTo(1);
});
```

**Prefer:** execute the action once, then poll the result by ID:

```java
String orderId = orderService.createOrder(command); // Call only once

await()
    .alias("created order becomes visible")
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Order order = orderRepository.findById(orderId).orElseThrow();
        assertThat(order.getStatus()).isEqualTo(OrderStatus.CONFIRMED);
    });
```

If a read may temporarily not find a record, use a boolean condition or ignore the specific "not yet visible" exception. Still, avoid ignoring all query or connection errors.

For retryable operations, use an idempotency key or transaction ID to query the same logical outcome. Never create a new payment, order, message, or external side effect on every poll.

## 7. Building Polling for Reliability Recovery Conditions

A recovery test should verify multiple layers, typically progressing from lightweight signals to business assertions:

| Layer | Condition to Await | Observation Examples |
| --- | --- | --- |
| Process | Process/container exists and is not restart-looping | Pod state, restart count, process health. |
| Readiness | Instance can accept traffic per contract | Readiness endpoint or service registry. |
| Dependency | Database, broker, or dependency responds | Bounded ping, connection acquisition, leader status. |
| Data convergence | Replica, cache, or consumer caught up to watermark | Applied LSN, replication lag, consumer offset. |
| Queue recovery | Backlog drops to threshold and oldest age is valid | Queue depth, oldest message age, retry/DLQ count. |
| Business correctness | Acknowledged transaction exists with right status | Query by transaction ID, invariant reconciliation. |
| Stability | SLIs stay stable over an observation window | Error rate, latency percentiles, and success ratio. |

Not every test must poll each layer sequentially. Independent conditions can be combined into a composite assertion if observations are cheap and diagnostics are clear. Still, on failure, it must be clear which layer did not pass.

### 7.1 Waiting for the database after failover

```java
await()
    .alias("database leader is writable")
    .pollInterval(Duration.ofMillis(500))
    .atMost(Duration.ofSeconds(30))
    .untilAsserted(() -> {
        assertThat(databaseClient.currentRole()).isEqualTo("PRIMARY");
        assertThat(databaseClient.canCompleteReadOnlyProbe()).isTrue();
    });
```

Once the leader is ready, add assertions for acknowledged transactions and new write capability. Do not repeat a write probe if it leaves uncleaned data; use an isolated test transaction with a unique key or an idempotent operation.

### 7.2 Waiting for a replica to catch up

```java
await()
    .alias("replica has applied the recovery watermark")
    .pollInterval(Duration.ofMillis(500))
    .atMost(Duration.ofSeconds(45))
    .untilAsserted(() ->
        assertThat(replicaClient.appliedPosition())
            .isGreaterThanOrEqualTo(recoveryWatermark)
    );
```

Watermarks must have comparable semantics on the same log/partition. Do not compare offsets from two independent partitions or timestamps from two nodes as if they formed a global order.

### 7.3 Waiting for backlogs to drain

```java
await()
    .alias("recovery queue drains")
    .pollInterval(Duration.ofSeconds(1))
    .atMost(Duration.ofMinutes(2))
    .untilAsserted(() -> {
        assertThat(queueMetrics.depth()).isZero();
        assertThat(queueMetrics.oldestMessageAge()).isLessThan(Duration.ofSeconds(5));
    });
```

Zero queue depth may be only a transient snapshot. If producers are still emitting messages, check arrival rate, processing rate, and a stability window together. Also check dead-letter queues and retry backlogs; an empty main queue does not mean all messages succeeded.

### 7.4 Waiting for a business flow to complete

```java
await()
    .alias("confirmed payment is visible after recovery")
    .pollInterval(Duration.ofMillis(300))
    .atMost(Duration.ofSeconds(20))
    .untilAsserted(() -> {
        Payment payment = paymentClient.getByReference(paymentReference);
        assertThat(payment.status()).isEqualTo("CONFIRMED");
        assertThat(payment.amount()).isEqualByComparingTo(expectedAmount);
    });
```

This assertion matters more than a health check because it verifies business state. If a payment result can be `unknown` after a timeout, the test must reconcile by reference/idempotency key before concluding or retrying.

## 8. Writing Bounded Polling Without Awaitility

When adding a library is not possible, use `System.nanoTime()` to compute deadlines. Never use `System.currentTimeMillis()` for elapsed time because wall clocks can be adjusted.

Simple helper example:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import java.util.function.BooleanSupplier;

static void awaitCondition(
        String description,
        Duration timeout,
        Duration pollInterval,
        BooleanSupplier condition) throws TimeoutException, InterruptedException {

    long timeoutNanos = timeout.toNanos();
    long intervalNanos = pollInterval.toNanos();
    if (timeoutNanos <= 0 || intervalNanos <= 0) {
        throw new IllegalArgumentException("timeout and interval must be positive");
    }

    long deadline = System.nanoTime() + timeoutNanos;
    while (true) {
        if (condition.getAsBoolean()) {
            return;
        }

        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            throw new TimeoutException("Timed out waiting for: " + description);
        }

        long sleepNanos = Math.min(intervalNanos, remaining);
        long millis = sleepNanos / 1_000_000L;
        int nanos = (int) (sleepNanos % 1_000_000L);
        Thread.sleep(millis, nanos);
    }
}
```

This helper handles only basic boolean conditions and timeouts. In production-grade test code, add:

- An explicit exception policy: which exceptions are transient vs. fail-fast.
- Last check value, poll count, and elapsed time in the timeout message.
- A time limit on `condition.getAsBoolean()` itself so one slow read cannot overrun the deadline too far.
- Proper interrupt handling. If catching `InterruptedException`, propagate it or restore the interrupt flag before exiting.
- Overflow protection when computing deadlines with invalid or huge timeouts.
- Appropriate metrics/logging if the helper is widely used.

Do not turn a simple helper into a complex retry framework when Awaitility or a standard library already meets the need.

## 9. Nested Timeouts and Time Budgets

Polling has an overall timeout, yet each condition evaluation may make an HTTP, JDBC, or management API call. If a single call hangs longer than the overall timeout, the test can still finish late. Therefore, observation timeouts must be smaller than the remaining budget and explicitly bounded.

Example budget allocation:

| Component | Illustrative Budget |
| --- | ---: |
| Trigger failover | 5 seconds |
| Await leader readiness | 20 seconds |
| Await replica catch-up | 25 seconds |
| Business reconciliation | 10 seconds |
| Total target | 60 seconds |

Numbers are illustrative. In real tests, steps may overlap or depend on one another. What matters is that total duration does not exceed the target RTO and multiple independent timeouts do not stack unexpectedly.

Maintain three layers of bounds:

1. **Operation timeout:** bounds each individual observation call.
2. **Condition timeout:** bounds total polling time for one condition.
3. **Test/experiment deadline:** bounds the entire scenario, including setup, fault, cleanup, and recovery.

If the test framework enforces a global timeout, ensure it leaves room for cleanup while remaining tight enough to catch unbounded waits.

## 10. Diagnosing Polling Timeouts

A timeout indicates only that the condition was not met within the allowed window. It does not by itself explain why. Error messages should answer:

- Which condition was awaited and what timeout was configured?
- How many polls ran and when was the last one?
- What was the last observed value?
- Which service instance, endpoint, leader, or dependency was checked?
- What were the last queue depth, replication lag, error rate, or transaction state?
- Did any transient exceptions occur while waiting?

With Awaitility, set aliases and use listeners/diagnostic hooks supported by your version to record evaluations or final state. Avoid logging sensitive payloads or logging excessively on every poll. Capture a metric snapshot on timeout instead of dumping full data on every iteration.

Sample diagnostic output on failure:

```text
Condition: replica applied recovery watermark
Timeout: 45 s
Elapsed: 45.1 s
Poll count: 91
Expected position: 840120
Last observed position: 839870
Replication lag: 250 records
Database role: REPLICA
Last transient error: connection reset at 12:04:18Z
```

Values are illustrative. They help distinguish a replica making progress that has not caught up yet from one completely stuck or unreachable.

## 11. Common Polling Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Fixed `Thread.sleep()` then single assert | Slow when recovery is fast and flaky when recovery is slow. | Poll condition with a finite timeout. |
| Polling without a timeout | Test hangs indefinitely if the system never recovers. | Always set a deadline and per-operation timeouts. |
| Polling too aggressively | Adds load to the recovering service or skews metrics. | Choose interval based on observation cost and concurrency. |
| Condition has side effects | Action executes repeatedly, creating duplicate data or transactions. | Run action once; poll state by ID. |
| Ignoring all exceptions | Hides configuration, permission, or data errors. | Ignore only identified transient exceptions. |
| Checking only a health endpoint | Service may be healthy while data is inconsistent. | Add dependency, watermark, and business flow assertions. |
| HTTP timeout exceeds polling timeout | A single poll overruns the deadline. | Keep operation timeout smaller than condition/test deadlines. |
| Not recording final state | Hard to tell why timeout occurred or which step failed to recover. | Log last observed value, elapsed time, poll count, and metrics. |
| Waiting for queue depth == 0 once | Backlog may climb again right after or messages went to DLQ. | Combine oldest age, ingress/egress rate, DLQ, and stability window. |

## 12. Checklist Before Accepting a Recovery Test

- [ ] Recovery-triggering action runs once and is separated from condition polling.
- [ ] Awaited conditions reflect the readiness, dependency, data, or business state to verify.
- [ ] Timeout is finite and grounded in RTO/SLO and total scenario budget.
- [ ] Poll interval suits observation cost and concurrent test count.
- [ ] Every operation inside the condition has its own timeout.
- [ ] Ignored exceptions are restricted by type and justified.
- [ ] Condition is safe to invoke repeatedly with zero side effects.
- [ ] Diagnostics on timeout include last value, elapsed time, poll count, and metrics.
- [ ] Data, watermarks, backlogs, and business invariants are verified after the service is healthy.
- [ ] Stability over a hold window is checked if failure modes can recur.
- [ ] Cleanup and rollback still run if polling fails.

## Conclusion

Awaitility and bounded polling enable testing asynchronous states without relying on fixed sleeps. Execute the triggering action once, poll safe read-only conditions with appropriate timeouts and intervals, ignore only known transient errors, and capture final state on expiration. In reliability testing, final conditions must prove dependencies, data, backlogs, and business flows recovered within the RTO/SLO budget, rather than showing only that a process or health endpoint responded.
