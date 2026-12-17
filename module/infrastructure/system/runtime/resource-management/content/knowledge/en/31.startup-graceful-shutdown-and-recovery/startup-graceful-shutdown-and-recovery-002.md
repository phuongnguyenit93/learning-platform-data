# Setting Timeouts and Rolling Back Incomplete Startup

A process should only transition to a ready state once required components have finished initializing and necessary checks have passed. If a startup step hangs, exceeds its deadline, or fails, the application must stop the startup process within a bounded time, release allocated resources, and report the error clearly enough for operations to act on.

Timeouts bound waiting time. Rollback returns the system to a safe state by reclaiming resources created during the failed startup attempt. Both mechanisms must be designed together: a timeout without rollback can leave dangling sockets, threads, or connection pools; a rollback without a time limit can keep the process stuck longer than the failing startup step itself.

## 1. Learning Outcomes

After this lesson, learners can:

- Define startup phases and the conditions required for the application to be marked READY.
- Set an overall startup deadline, per-phase timeouts, and I/O operation timeouts.
- Use a shared deadline so retries do not extend startup time indefinitely.
- Reclaim resources in reverse allocation order when startup fails.
- Preserve the original startup error and record errors occurring during rollback separately.
- Test timeout scenarios, mid-startup failures, rollback failures, and startup tasks unresponsive to interruption.

## 2. Startup Is a State Sequence with a Clear Completion Point

An application typically must execute several steps before serving traffic:

1. Read and validate configuration.
2. Initialize logging, telemetry, and foundational components.
3. Establish connections to databases, message brokers, or dependent services.
4. Create connection pools, caches, and task schedulers.
5. Load initial data or run required warm-up.
6. Open listeners and perform health checks.
7. Transition to READY to accept traffic.

Not every application needs this exact order. Arrange steps according to actual dependency relationships. For example, repositories need the database before caches can load data; HTTP handlers may be created early but only accept requests after required dependencies are ready.

The lifecycle can be represented as a state machine:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> STARTING
    STARTING --> READY: All required steps succeed
    STARTING --> FAILED: Error or deadline expired
    FAILED --> ROLLING_BACK
    ROLLING_BACK --> STOPPED: Resource reclamation attempted
    READY --> STOPPING: Stop request received
    STOPPING --> STOPPED
~~~

READY is an operational commitment: the application can accept work under its serving contract. Having opened sockets or threads is not sufficient to conclude the application is ready. If a required dependency is not yet connected, readiness must remain unready.

Distinguish three milestones:

- **Process start**: the operating system creates the process.
- **Application initialized**: internal components have been created.
- **Ready to serve**: the application passes required checks and can accept load.

Monitors or orchestrators can use these milestones to decide whether to keep waiting, mark the instance unready, or restart the process.

## 3. Designing Multi-Level Timeouts

A single timeout value is rarely sufficient. Set bounds at three levels and ensure they work together.

| Timeout level | Scope | Purpose |
|---|---|---|
| Startup deadline | The entire startup attempt | Bounds total time from STARTING to READY |
| Phase timeout | One step such as pool creation or warm-up | Detects abnormally slow steps and pinpoints where failure occurred |
| Operation timeout | A single network call, connection acquisition, or data read | Bounds low-level blocking operations |

### 3.1. Overall Deadline

The overall deadline is the final timestamp by which startup is allowed to finish. All phases share this deadline. When one phase finishes, the next phase receives only the remaining time.

For example, startup has a 40-second budget:

| Phase | Phase limit | Remaining budget when completed on time |
|---|---:|---:|
| Configuration validation | 3 seconds | 37 seconds |
| Database connection | 10 seconds | 27 seconds |
| Pool and broker initialization | 8 seconds | 19 seconds |
| Cache warm-up | 12 seconds | 7 seconds |
| Readiness check | 5 seconds | 2 seconds reserve |

These numbers only illustrate allocation. In real setups, measure startup under normal conditions and when dependencies are slow. Choose a budget large enough for reasonable variance while reserving time for rollback and orchestrator handling.

If each phase starts a fresh timer without checking the overall deadline, five 10-second retries can turn an expected 40-second startup into several minutes. A shared deadline prevents unexpected accumulation.

### 3.2. Per-Phase Timeout

A phase timeout helps isolate root causes. For example:

- Reading local configuration usually takes a short time.
- Connecting to a database may take longer due to DNS, TCP, TLS, and authentication.
- Cache warm-up depends on data size and dependency load.
- Readiness checks should verify essential conditions, not re-run heavy initialization tasks.

A phase timeout must not exceed the remaining time of the startup deadline. A step's effective budget is the smaller of the step's own timeout and the global remaining time.

### 3.3. Blocking Operation Timeouts

An orchestration-layer deadline does not automatically interrupt a blocked call. Every potentially blocking API must have appropriate timeouts, such as:

- HTTP connect timeout and request timeout.
- JDBC login timeout or query timeout as supported by the driver.
- Connection pool acquire timeout.
- Socket connect/read timeout.
- Timeouts when waiting on locks, semaphores, or background tasks.

Check the documentation of the library and driver in use to confirm which stage a timeout applies to. A connect timeout does not necessarily bound response read time; a query timeout does not necessarily bound connection acquisition time from the pool.

### 3.4. Using a Monotonic Clock

Measure durations using a monotonic clock, such as `System.nanoTime()` in Java. Do not compute deadlines using a wall clock like `LocalDateTime` or `System.currentTimeMillis()`, because the system clock may be synchronized or adjusted while the application is running.

A deadline is an elapsed-time boundary, not a calendar timestamp. Pass the remaining duration down to steps rather than passing a timezone-dependent timestamp.

## 4. Choosing a Budget and Handling Retries

The startup budget should be determined from actual steps:

- For sequential steps, expected total time is the sum of step durations.
- For parallel steps, group duration is close to the slowest step, plus coordination overhead and subsequent dependent steps.
- Add a reserve for reasonable variance and rollback time.
- Cross-check against the deployment environment's startup timeout so the application has enough time to clean up before being force-stopped.

Do not set timeouts so short that the application constantly restarts while a dependency is merely recovering slowly. Nor set them so long that a failing instance holds deployment resources and slows recovery.

### 4.1. Retry Only Recoverable Errors

Consider retrying transient errors such as connection refused while a database is booting. Do not retry indefinitely on misconfiguration, missing secrets, expired certificates, or incompatible schemas.

A retry policy needs:

- Maximum attempt count.
- Increasing backoff with jitter so multiple instances do not retry in lockstep.
- Per-attempt timeout.
- An overall deadline that is never reset after each attempt.
- Clear stopping criteria when the error is non-recoverable.

For example, if 6 seconds remain for startup but the next backoff is 8 seconds, do not execute that attempt. Record the budget-exhaustion reason and transition to rollback.

### 4.2. Retries Must Be Safe

A startup operation may only be retried when the effect of the previous attempt is clear. If the first call created a resource on the service side but the client timed out before receiving the response, the second call could create duplicate records or subscriptions.

Use idempotency keys, stable resource names, upsert operations, or a pre-creation state check when appropriate. For operations that cannot be safely repeated, verify the previous attempt's outcome before retrying.

## 5. Rolling Back Allocated Resources

Startup typically creates multiple resources in dependency order. If a database pool is created before a cache, the cache may depend on the pool. When a later step fails, rollback should close the cache first and then close the pool.

Core principles:

1. **Register cleanup immediately after resource creation.** Do not wait until the end of startup to record the reclamation list.
2. **Reclaim in reverse order.** Resources created later often depend on resources created earlier.
3. **Cleanup must be idempotent.** Repeated close calls must not corrupt state or generate unnecessary errors.
4. **Each step handles its own partial allocations.** If a step creates three objects and fails on the third, that step must close the two already-created objects before throwing.
5. **Rollback is time-bounded.** A hung close operation must not keep the process stuck in cleanup indefinitely.
6. **Preserve the original error.** The startup error is the primary cause; cleanup errors are attached or recorded separately.

Rollback compensates in-process resources. It does not automatically reverse external side effects such as sent emails, messages already processed by another consumer, or committed transactions. Those side effects require transactions, idempotency, or business-level compensation mechanisms.

### 5.1. Distinguishing Rollback from Normal Shutdown

Rollback occurs when startup has not completed. The application needs to close resources created during the current startup attempt and transition to a failed/stopped state.

Graceful shutdown occurs after the application has reached READY. It must stop admitting new work, wait for in-flight work within the allowed deadline, and then close resources in the appropriate order.

A shared resource-closing function can be used if it is idempotent and aware of current state. However, the rollback flow should not wait to drain requests like a serving instance, since the instance was not yet permitted to accept load.

## 6. Java Implementation Example

The following example illustrates an overall deadline, per-step timeouts, and a cleanup stack. Each startup step receives the remaining budget and returns an `AutoCloseable` representing the resource to reclaim.

~~~java
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;
import java.util.concurrent.TimeoutException;

final class StartupDeadline {
    private final long deadlineNanos;

    StartupDeadline(Duration total) {
        if (total == null || total.isZero() || total.isNegative()) {
            throw new IllegalArgumentException("total timeout must be positive");
        }
        this.deadlineNanos = System.nanoTime() + total.toNanos();
    }

    Duration remaining() throws TimeoutException {
        long nanosLeft = deadlineNanos - System.nanoTime();
        if (nanosLeft <= 0) {
            throw new TimeoutException("startup deadline exceeded");
        }
        return Duration.ofNanos(nanosLeft);
    }

    Duration cap(Duration phaseLimit) throws TimeoutException {
        if (phaseLimit == null || phaseLimit.isZero() || phaseLimit.isNegative()) {
            throw new IllegalArgumentException("phase timeout must be positive");
        }

        Duration left = remaining();
        return left.compareTo(phaseLimit) < 0 ? left : phaseLimit;
    }
}

interface StartupStep {
    Duration timeout();

    // Must respect the budget and clean up partial allocations if throwing.
    AutoCloseable start(Duration budget) throws Exception;
}

final class StartupRunner {
    static Deque<AutoCloseable> startAll(
            List<StartupStep> steps,
            Duration totalTimeout) throws Exception {

        StartupDeadline deadline = new StartupDeadline(totalTimeout);
        Deque<AutoCloseable> acquired = new ArrayDeque<>();

        try {
            for (StartupStep step : steps) {
                Duration budget = deadline.cap(step.timeout());
                long phaseStartedAt = System.nanoTime();

                AutoCloseable resource = step.start(budget);
                if (resource == null) {
                    throw new IllegalStateException(
                            "startup step did not return a cleanup handle");
                }

                // Register immediately so a timeout detected after the step returns
                // still reclaims the newly created resource.
                acquired.push(resource);

                if (System.nanoTime() - phaseStartedAt > budget.toNanos()) {
                    throw new TimeoutException("startup phase exceeded its budget");
                }

                deadline.remaining();
            }

            // Retain this stack in the application object for LIFO closing.
            return acquired;
        } catch (Exception startupFailure) {
            while (!acquired.isEmpty()) {
                try {
                    acquired.pop().close();
                } catch (Exception rollbackFailure) {
                    startupFailure.addSuppressed(rollbackFailure);
                }
            }
            throw startupFailure;
        }
    }
}
~~~

In the example, `push` places the newest resource at the top of the stack. On error, `pop` closes the newest resource first, matching the exact reverse order of initialization. If closing one resource fails, the loop continues attempting to close remaining resources; cleanup errors are added to the startup error via `addSuppressed`.

When startup succeeds, the stack is returned to the application's lifecycle manager. That object retains the stack to perform graceful shutdown later. Do not discard the stack after startup succeeds, or the application loses lifecycle management for the newly created resources.

The example only checks whether a step exceeded its budget after the step returns. It cannot automatically interrupt a hung `start()` call. In real implementations, blocking operations must use library timeouts or run within a time-bounded execution mechanism. If using `Future.get(timeout)`, `cancel(true)` can be called on expiration, but an interrupt is only a stop request signal. The task must actively check interruption and release resources itself; `cancel(true)` does not guarantee that a native call or an interrupt-ignoring library terminates immediately.

A startup step is responsible for its own internal allocations. For example, if a step creates two sockets and fails binding the second socket, that step must close the first socket before throwing. The runner can only roll back handles that were successfully returned.

### 6.1. Bounding Rollback Time

`AutoCloseable` does not define a timeout for `close()`. Therefore, each resource's contract must specify that `close` completes within a finite time or provide a time-bounded close API. For operations that may wait on the network, configure appropriate close timeouts and record when cleanup exceeds its budget.

A dedicated reserve should be set aside for rollback. If the orchestrator's entire time window is consumed by startup, the process may be killed before cleanup completes. Account for the startup deadline, rollback reserve, and the deployment environment's hard stop time when configuring settings.

Do not run cleanup in parallel arbitrarily. If a cache needs the connection pool to close cleanly, closing the pool before the cache can cause cleanup to fail. Only parallelize operations that do not depend on one another and have explicit time-bounding mechanisms.

## 7. Handling Readiness and Failure Reporting

During STARTING, readiness must return unready. When startup succeeds, the application updates its state to READY after all required steps complete. If a timeout or error occurs:

- Set the state to FAILED before starting rollback so other components do not continue accepting work.
- Stop opening additional resources or initializing further dependencies.
- Perform rollback in reverse order.
- Record the original error, failing phase, elapsed time, and cleanup errors.
- Exit startup with an appropriate error code so the process manager can decide the next action.

Do not report READY first and run warm-up or dependency checks in the background if those tasks are required prerequisites for serving requests. If an optional initialization part exists, clearly define which features are permitted to operate beforehand and ensure readiness accurately reflects that contract.

Error reports should indicate:

- Name of the failing phase.
- Configured timeout and actual time waited.
- Related dependency, if any.
- Original error and root cause of the timeout when identifiable.
- Number of retries performed.
- Rollback outcome, including resources that failed to close.

Do not log secrets, tokens, passwords, or connection strings containing credentials.

## 8. Monitoring and Investigating Slow Startups

Track at least the following metrics:

| Metric | Meaning |
|---|---|
| startup_duration_seconds | Total time from startup start to READY or FAILED |
| startup_phase_duration_seconds | Duration of each phase |
| startup_timeouts_total | Count of timeouts per phase |
| startup_failures_total | Count of startup failures by cause category |
| startup_retries_total | Retry count |
| rollback_duration_seconds | Time spent performing rollback |
| rollback_failures_total | Count of failed resource closes |

Metric names and labels must follow the conventions of the observability system in use. Use bounded-cardinality labels such as `phase` and `error_type`; avoid putting request IDs, dynamic connection addresses, or exception messages into metric labels because they increase cardinality.

Logs per startup attempt should include a startup attempt ID to correlate events. Record timestamp, phase, elapsed time, remaining budget, timeout limit, retry count, and cleanup result. Do not use the attempt ID as a high-cardinality metric label.

When investigating, compare per-phase durations across startups. If database connect spikes, check DNS, network, TLS, authentication, and connection limits. If warm-up grows, check data volume, queries, cache misses, and dependency load. If rollback drags on, identify which `close` is blocking and which resource depends on it.

## 9. Testing Timeouts and Rollback

A startup test must verify both failure outcomes and post-failure resource state. Fake dependencies or test doubles with configurable wait times and failure injection points can be used.

| Scenario | Outcome to verify |
|---|---|
| A phase completes within budget | Startup proceeds to the next phase |
| A phase returns after its phase timeout | Startup fails and the just-created handle is rolled back |
| Overall deadline expires before the next phase starts | The new phase is not started |
| Dependency times out repeatedly | Retries stop when attempts or deadline are exhausted |
| Failure in the third phase | Resources from phase two then phase one are closed |
| A `close()` throws an exception | Remaining resources are still attempted to be closed |
| A phase partially allocates resources then fails | That phase itself closes unhanded-over resources |
| Startup thread is interrupted | Task stops cleanly, preserving interrupt status where appropriate |
| Startup fails | Readiness does not transition to READY |
| Cleanup called multiple times | Produces no errors or unexpected side effects |
| Retrying a resource-creation operation | Does not spawn duplicate resources |
| Cleanup hangs | Has timeout/monitoring and logs identifying the hanging resource |

Use a fake clock or time abstraction if fast, deterministic deadline tests are needed. Avoid relying on long sleeps in unit tests because results fluctuate with test-runner machine load.

An integration test should simulate a slow-starting or connection-refusing dependency, then verify that the application does not accept traffic, releases created pools/sockets, and terminates within the configured time limit. Also check logs and metrics to confirm the timeout cause can be traced.

## 10. Common Design Mistakes

- **Setting per-phase timeouts but forgetting the overall deadline:** sequential phases and retries cause startup to far exceed expected duration.
- **Placing timeouts only at the outer layer:** a blocked I/O call may not respond when the overall deadline expires.
- **Using sleep to wait for dependencies:** the application waits a fixed period even when the dependency is already ready, or keeps waiting after the deadline expires. Use retries with backoff, jitter, and a deadline.
- **Retrying every exception:** configuration or authentication errors cannot self-heal and only slow down recovery.
- **Closing resources in creation order:** a dependent component is closed before the dependency it needs for cleanup.
- **Logging only rollback errors:** the original startup error is masked, making root cause investigation difficult.
- **Marking READY too early:** requests arrive while pools or required dependencies are still unready.
- **Believing `cancel(true)` always stops a task:** tasks can ignore interrupts and continue holding resources.
- **Not cleaning up partial allocations inside a phase:** the runner has not yet received a cleanup handle and therefore cannot reclaim those resources.

## 11. Implementation Workflow

When designing or fixing a startup process, execute sequentially:

1. List phases, dependencies, and resources created by each phase.
2. Define READY criteria and separate required steps from optional steps.
3. Measure startup duration normally, with slow dependencies, and under elevated load.
4. Set the overall deadline, per-phase timeouts, and blocking operation timeouts.
5. Pass remaining budget down to each phase; do not reset the deadline on retries.
6. Register cleanup immediately after successful allocation and close in reverse order.
7. Ensure phases clean up themselves if errors occur before returning a handle.
8. Bound rollback duration and record cleanup errors.
9. Transition to READY only when all required conditions are met.
10. Test timeouts, retries, rollback, interruption, and readiness before deployment.

A solid startup process clearly answers three questions: how long the application is permitted to wait, which resources were created if a step fails, and how to confirm the process has returned to a safe state. When these three questions are reflected in code, configuration, and telemetry, startup incidents become far easier to contain and investigate.
