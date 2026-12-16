# Cleanup After a Test Times Out or Is Cancelled

A test can time out while waiting on an API, database, message consumer, or UI; it can also be cancelled because a user stopped the job, CI ran out of time, a worker received a shutdown signal, or another test requested termination. In those moments, simply marking the test as failed is not enough. The test may have created a database, opened a browser, spawned child processes, bound ports, leased test accounts, published messages, or left uncommitted transactions behind. If these resources are not reclaimed properly, subsequent test runs may read stale state, contend for resources, or continue producing unexpected side effects.

**Cleanup after timeout or cancellation** is the process of returning test-owned resources to a safe state after work is stopped, while retaining sufficient evidence for root-cause analysis. Cleanup needs its own timeout, must be safe to re-run repeatedly, and must have a fallback when the worker itself is no longer alive to perform teardown.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, cleanup is part of the test-run lifecycle: stop new work, propagate cancellation signals, wait for workers to stop mutating state, collect evidence, release resources by ownership, and verify final states. You must distinguish among the test stopping, the process stopping, and external side effects being handled; these three do not always happen at the same time.

## 1. What Can Timeouts and Cancellations Leave Behind?

Suppose a test creates an order, triggers a notification worker, and waits for the order status to transition to `CONFIRMED`. The test times out before receiving the result. At that moment:

- The HTTP request may have reached the server and committed the order.
- An `OrderPlaced` message may have been published before any consumer processed it.
- A consumer may be calling the inventory or email service.
- The test's database transaction may still be open or a connection still held from the pool.
- A browser may remain open holding a logged-in session.
- A mock server, container, or child process may still be running.
- Downloaded files, temporary screenshots, or logs may not have flushed.
- An account lease, distributed lock, or port may still be held.

If you merely exit the test method without stopping these activities, they can continue running after the test is reported as timed out. A retry test could create a second order while the first is still processing; cleanup of a new attempt could delete data that the old attempt is still using.

Resources commonly needing cleanup include:

| Resource group | Examples of leftover state |
|---|---|
| Processes and threads | Executors, background workers, servers, unstopped child processes |
| Network | Listening sockets, in-flight HTTP requests, WebSockets, port mappings |
| Database | Uncommitted transactions, connection pools, schemas/databases, and test records |
| Messaging | In-flight messages, consumer groups, offsets, retry queues, or DLQs |
| Browser | Browser contexts, cookies, sessions, downloads, and active trace recordings |
| Identity | Account leases, tokens, refresh sessions, MFA/session states |
| Filesystem | Temp directories, incomplete files, lock files, and artifacts |
| Infrastructure | Containers, namespaces, test deployments, volumes, and cloud resources |
| Coordination | Distributed locks, semaphores, leases, or slots in a resource pool |

## 2. Distinguishing Ways a Test Ends

Not every termination path allows the same in-process cleanup path.

| Case | What happens | In-process cleanup capability |
|---|---|---|
| Assertion/test failure | Test ends due to expected vs. actual mismatch or exception | Teardown/lifecycle hooks can usually run |
| Operation timeout | A request or operation exceeds its limit | Operation can be cancelled and cleanup continued if timeout is handled inside the test process |
| Test timeout | Framework ends the test after configured limit | Depends on framework, thread mode, and whether code responds to interruption |
| Explicit cancellation | Orchestrator or test calls cancel | Cleanup possible if cancellation propagates to child tasks |
| Worker shutdown | CI sends stop signal or worker exits | Cleanup time limited to the shutdown grace period |
| Process kill/crash | Process forcibly terminated, crashed, or machine loses power | `finally`, teardown, and shutdown hooks may not run; external cleanup required |

**Timeout does not mean all activities stopped.** A cancelled `Future` does not prove the running code inside stopped; an HTTP client that stopped waiting does not prove the server did not process the request; a finished test method does not prove child processes exited.

Therefore, the process needs two layers: proactive cleanup inside the worker while alive, and external reconciliation/cleanup to reclaim leftover resources if the worker disappears.

## 3. Cleanup Objectives

A sound cleanup process should achieve the following goals:

1. **Prevent new work:** stop accepting new tests, messages, or requests for the cancelled scope.
2. **Stop running activities:** send cancellation to test-owned threads, processes, browsers, consumers, and requests.
3. **Wait with bounds:** give activities time to exit safely without letting cleanup hang forever.
4. **Preserve evidence:** save logs, traces, screenshots, resource IDs, and final states before deleting resources needed for investigation.
5. **Release by ownership:** only close, reset, or delete resources owned by the run/worker.
6. **Protect data:** roll back uncommitted transactions where appropriate; never assume committed side effects can be undone.
7. **Be repeatable:** repeated cleanup executions must not cause further corruption or delete the wrong resources.
8. **Report clearly:** distinguish test failure, timeout, cancellation, and cleanup failure.
9. **Have a fallback:** a janitor or CI provisioner handles orphaned resources when a worker cannot clean up itself.

Cleanup does not mean deleting everything. Some resources must be preserved for analysis; some side effects need a compensating business action; some messages belong in a DLQ; some accounts need quarantine for investigation. Decisions depend on resource type and system policy.

## 4. Handling Order When a Test Times Out or Is Cancelled

A general sequence applicable across many frameworks:

1. **Mark scope as cancelling:** record run ID, test ID, worker ID, attempt, and reason.
2. **Stop dispatching new work:** stop scheduling new tests, producers, retries, or messages in that scope.
3. **Propagate cancellation:** interrupt/cancel tasks, abort requests, dispose subscriptions, or ask child processes to stop.
4. **Wait boundedly for quiescence:** verify workers are no longer executing state-mutating operations.
5. **Collect evidence:** save logs, traces, screenshots, DB states, message metadata, and resource manifests.
6. **Clean up in dependency order:** stop consumers/servers, close clients/connections, roll back uncommitted work, reset or delete isolated data.
7. **Release leases and locks:** return resources only after state is reset or marked for quarantine.
8. **Verify:** check that processes stopped, connections closed, and resources released, or record cleanup pending.
9. **Report:** preserve the original timeout/cancel reason and attach any cleanup errors.

```mermaid
flowchart TD
    A[Test timeout or cancellation] --> B[Mark run/worker/attempt]
    B --> C[Stop accepting new work]
    C --> D[Propagate cancel signal to tasks and child processes]
    D --> E[Wait for stop within grace period]
    E --> F[Collect logs, traces, and final state]
    F --> G[Clean up resources by ownership]
    G --> H{Release verified?}
    H -->|Yes| I[Record cleanup complete]
    H -->|No| J[Mark cleanup pending]
    J --> K[Janitor/provisioner handles later]
    I --> L[Report test and cleanup result]
    K --> L
```

The exact order may change based on architecture. For example, stop producers before draining queues; stop database-writing processes before dropping schemas; capture screenshots before closing browsers. Describe resource dependencies explicitly rather than using a single indiscriminate cleanup command.

## 5. Distinguishing Operation, Test, and CI Job Timeouts

Timeouts should be hierarchical. If a test timeout equals the CI job timeout, the runner may be killed before teardown and artifact upload complete.

| Timeout | Scope | Example |
|---|---|---|
| Operation timeout | One HTTP request, query, or browser action | Wait for API up to client policy limit |
| Wait/assertion timeout | Waiting for a specific state | Wait for UI to show final status |
| Test timeout | Total duration of one test case | Limit test method and fixtures per framework |
| Worker/job timeout | One process or CI job | Limit shard/job runtime |
| Pipeline timeout | Entire pipeline | Limit total time before system cancels the run |
| Cleanup grace period | Time reserved specifically for teardown | Stop processes, collect artifacts, and release resources |

Reserve a dedicated cleanup window within the job budget. For instance, if test execution has an 8-minute deadline, the job must not be hard-killed right at minute 8; add margin for cancellation, cleanup, and report upload per CI platform limits.

Budget expression:

```text
job deadline >= execution deadline
               + cancellation grace
               + cleanup budget
               + artifact/report upload margin
```

Numbers must be grounded in SLOs, suite size, and actual environment timings. Do not set arbitrary large timeouts; measure setup, execution, cancellation, cleanup, and upload durations to tune them.

## 6. Using Monotonic Deadlines for Cleanup Duration

When computing remaining time for cleanup, do not rely on a wall clock that can be adjusted by NTP or administrative actions. In Java, use `System.nanoTime()` to measure elapsed time within the same process.

```java
long cleanupStarted = System.nanoTime();
long cleanupBudgetNanos = Duration.ofSeconds(20).toNanos();

long elapsed = System.nanoTime() - cleanupStarted;
long remaining = cleanupBudgetNanos - elapsed;
if (remaining > 0) {
    // Convert remaining into timeout for the next cleanup step.
}
```

This illustrates budget duration tracking; `nanoTime()` is not a timestamp for logging or comparing across machines. Across multiple cleanup steps, share one overall deadline so each step does not wait up to 20 seconds on its own and make teardown run indefinitely.

If cleanup involves independent resources, some steps can run in parallel within the shared budget, while preserving order among dependent resources. For instance, never drop a database while a worker could still write to it.

## 7. Cancellation Must Propagate to Child Tasks

A test can spawn many activities: HTTP requests, executor tasks, browser actions, message consumers, and external processes. When a test is cancelled, child activities must receive corresponding cancellations.

Common mechanisms:

- Java threads: use interruption and require cooperative stopping.
- `Future`: call `cancel(true)` to interrupt the executing thread if the executor supports it.
- `ExecutorService`: stop accepting new tasks, wait boundedly for completion, then request stopping remaining tasks.
- HTTP clients: invoke the client's request cancel/abort API; interrupting the caller does not always cancel transport-level requests.
- Reactive streams: dispose/cancel subscriptions to stop emitting and receiving signals.
- Browser automation: close pages/contexts or call the framework's cancellation API.
- Child processes: send graceful shutdown signal, wait, then forcibly terminate only if needed.
- Message consumers: stop polling/subscribing, handle in-flight messages per semantics, and stop the consumer.

No `cancel()` API guarantees external side effects stopped. Cancellation is usually a cooperative request. Bound the wait step with a timeout and inspect resource state afterward.

## 8. Java Interruption and the Limits of `Future.cancel(true)`

In Java, `Future.cancel(true)` attempts to interrupt the thread running the task. Task code must respond to interruption to exit properly.

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
Future<?> future = executor.submit(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        doOneBoundedUnitOfWork();
    }
});

try {
    future.get(5, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true);
} finally {
    executor.shutdownNow();
    if (!executor.awaitTermination(3, TimeUnit.SECONDS)) {
        // Record that the worker did not stop within cleanup grace period.
    }
}
```

This illustrates a task cooperating by checking the interrupt flag. In production code, `doOneBoundedUnitOfWork()` must be time-bounded and must not swallow `InterruptedException`.

If a method catches `InterruptedException` to run cleanup and continue, it should restore the interrupt status via `Thread.currentThread().interrupt()` before returning unless handled higher up. Never write infinite loops or catch-and-ignore interruptions; workers can keep running after the test has timed out.

`CompletableFuture.cancel(true)` also does not guarantee underlying computation or I/O stops. Hold handles to real tasks/requests and call their respective cancellation APIs. If an external service already committed a transaction, client-side cancellation does not undo that transaction.

## 9. JUnit Lifecycle and Test Timeouts

In JUnit Jupiter, `@AfterEach` and extension callbacks are typically where fixtures are released after a test, even when the test method fails. However, timeout behavior depends on thread mode configuration and whether code responds to interruption. If a test method runs on a separate thread and ignores timeout interruption, it can keep mutating resources while teardown on the coordinating thread has already begun.

Example fixture structure:

```java
class OrderIntegrationTest {
    private TestEnvironment environment;

    @BeforeEach
    void setUp() {
        environment = TestEnvironment.startForCurrentWorker();
    }

    @Test
    @Timeout(value = 30, unit = TimeUnit.SECONDS)
    void createsOrderAndProcessesEvent() {
        environment.submitOrder();
        environment.awaitOrderConfirmed();
    }

    @AfterEach
    void tearDown() {
        if (environment != null) {
            environment.close();
        }
    }
}
```

This is an illustrative structure; `TestEnvironment.close()` must have an internal timeout, be idempotent, and record cleanup failures. Never assume `@AfterEach` can clean up if the JVM is killed or the runner dies. For tests with multiple resources, use `AutoCloseable`/try-with-resources or JUnit extensions to keep ownership and teardown order clear.

## 10. Using `try-with-resources` to Keep Cleanup Close to Allocation

Java `try-with-resources` automatically invokes `close()` on resources implementing `AutoCloseable`, even if the block body throws an exception. This is effective for resources scoped to a block.

```java
try (TestEnvironment environment = TestEnvironment.start()) {
    environment.runScenario();
}
```

If `runScenario()` throws an exception, Java still calls `close()`. When both the body and `close()` throw, the body's exception is preserved as the primary exception and the resource close error is attached as a suppressed exception. This prevents cleanup errors from masking the original test failure.

`try-with-resources` cannot guarantee execution on forced process kills, power loss, or JVM crashes. For out-of-process resources, TTLs, owner tags, and janitors are still necessary.

## 11. Do Not Let Cleanup Mask the Original Failure

A test timeout is the primary failure and must remain intact in the report. If cleanup also fails, record both errors:

- **Primary failure:** test timeout, cancellation, or assertion failure.
- **Cleanup failure:** browser failed to close, process did not stop, database failed to drop, or lease was not released.

Avoid this pattern:

```java
try {
    runTest();
} finally {
    cleanup(); // If it throws, it can mask the original failure.
}
```

In real code, use try-with-resources or catch cleanup errors separately and attach them as suppressed/secondary failures. Never swallow cleanup exceptions. If a cleanup failure could affect subsequent runs, mark the resource `CLEANUP_PENDING` and generate an alert or artifact for a janitor to handle.

## 12. Stopping in Dependency Order

Cleanup must follow dependency order so you do not delete resources another process is still actively using. A typical order:

1. Stop issuing new requests/messages within the test scope.
2. Stop schedulers, producers, or test drivers generating work.
3. Instruct active workers/consumers to stop or finish a safe boundary.
4. Wait for processes/tasks to stop within the grace period.
5. Collect logs, traces, screenshots, and message/DB state.
6. Close browser contexts, HTTP clients, sockets, and connection pools.
7. Roll back open transactions; handle outbox/messages per policy.
8. Reset or delete test-namespace-owned data.
9. Stop containers/servers and release ports/volumes.
10. Reset accounts/sessions and return leases/locks.
11. Verify resources were released; if not, record cleanup pending.

Order can vary by architecture. For example, if a browser is writing a download, close the browser before deleting the download directory; if a process still writes to a DB, do not drop the schema before the process stops; if messages are needed for investigation, do not drain or purge queues before saving metadata.

## 13. Collecting Evidence Before Deleting Resources

Cleanup should not erase traces needed for failure analysis. Before deleting databases/schemas, containers, queues, or browser contexts, collect relevant evidence:

- Test ID, run ID, worker ID, attempt ID, and timeout/cancel reason.
- Start time, deadline, cancellation time, and cleanup time.
- Stack traces, thread dumps, or process exit codes.
- Screenshots, browser traces, DOM snapshots, and console logs.
- Redacted HTTP request/response metadata, correlation IDs, and trace IDs.
- Database transaction/status, record IDs, and migration/seed versions.
- Message IDs, topics/queues, partitions/offsets, retry counts, and DLQ metadata.
- Container/process IDs, endpoints/ports, resource owners, and readiness state.
- Executed cleanup actions, durations, and exceptions.

Do not store passwords, access tokens, refresh tokens, cookies, secrets, or sensitive payloads in artifacts. Use dummy data and redaction. If a resource must be kept for investigation, attach an owner/TTL and mark it `QUARANTINED` rather than leaving it around indefinitely.

## 14. Database and Transaction Cleanup

When a timeout occurs inside an uncommitted transaction, rolling back and closing the connection is usually the right cleanup step. Yet rollback only affects changes remaining inside that transaction.

Cases to distinguish:

- **Uncommitted transaction:** can be rolled back to release locks and discard uncommitted changes.
- **Committed transaction:** subsequent rollback cannot undo committed data.
- **Multiple connections:** rolling back one connection does not undo transactions on another connection.
- **Background workers:** other consumers or services may have committed side effects independently.
- **Sequences/identities:** some counters do not revert upon rollback.
- **External side effects:** emails, payments, webhooks, or object storage live outside standard database transactions.

Recommended workflow:

1. Stop producers/workers that could write further into the namespace.
2. Wait for in-flight operations to stop or determine commit status.
3. Roll back uncommitted transactions.
4. Close connections and pools.
5. Collect record IDs, transaction errors, and logs before deleting data.
6. Delete dedicated databases/schemas/tenants if owned by the worker and not kept for investigation.
7. If resources cannot be deleted yet, mark owner and cleanup pending.

Never run `TRUNCATE` or reset shared databases during a single worker's cleanup. If an action already committed a business side effect, use a compensating mechanism designed for that domain instead of assuming rollback reverses everything.

## 15. Message Queue and Consumer Cleanup

When an asynchronous test times out, messages may already be published or under consumer processing. Before deleting queues:

- Stop producers in the test scope.
- Stop consumers or instruct consumers to stop after reaching a safe state.
- Record message IDs, correlation IDs, delivery counts, offsets/delivery tags, and ack statuses.
- Keep failed messages in DLQs if needed for investigation; do not purge before saving evidence.
- Do not ack messages merely to empty the queue if business processing did not succeed.
- Only drain/delete test-owned queues or subscriptions after verifying ownership.
- Do not reset offsets or delete topics shared with other workers.

If a consumer timed out after performing side effects but before acking, the broker may redeliver the message. Consumers must be idempotent; cleanup should not delete deduplication markers or processed-message records before determining processing status. For new retry attempts, use distinct namespaces/correlation IDs and decide whether to replay old messages or create a fresh scenario.

## 16. Stopping Child Processes and Containers

Tests can spawn servers, browser drivers, mock servers, database containers, or child scripts. On timeout, stop only processes owned by the test.

In Java, `ProcessHandle` lets you inspect processes and descendants. You can request graceful destruction, wait briefly, and only then call `destroyForcibly()` if still alive. When walking process trees, verify parent/child relationships and ownership; never kill solely by executable name or port, as you might stop another worker's process.

```java
Process process = new ProcessBuilder(command).start();

try {
    process.waitFor(20, TimeUnit.SECONDS);
} catch (InterruptedException interrupted) {
    process.toHandle().descendants().forEach(ProcessHandle::destroy);
    process.destroy();
    Thread.currentThread().interrupt();
}
```

This is a simplified example. Real code must wait for descendants to exit within a grace period, check liveness before forcible termination, close stdout/stderr streams, and handle already-terminated processes. Sending destroy does not guarantee immediate termination.

For containers, attach labels/run ID/worker ID at creation time. Cleanup stops and removes only containers, networks, and volumes belonging to the run. Avoid global cleanup commands like pruning all containers/volumes on shared runners.

## 17. Safe Filesystem Cleanup

Timeouts can occur while files are still being written or downloaded. Never delete a directory while a file-writing task is still running.

Procedure:

1. Cancel the file-writing task and wait for it to finish.
2. Flush/close streams if the process is alive and the API supports it.
3. Determine whether the file is complete or a partial artifact.
4. Copy artifacts worth keeping to a dedicated report location.
5. Verify the cleanup path sits inside a root owned by the worker.
6. Handle symlinks/reparse points to avoid deleting outside the namespace.
7. Delete isolated files/directories or mark cleanup pending.

Never clean up using broad wildcards like deleting all of `test-output` when multiple workers share a workspace. Use separate temp directories per run/worker/attempt and store paths in a resource manifest. If artifacts are needed on failure, copy them before the framework deletes temp directories.

## 18. Releasing Accounts, Locks, and Leases

Accounts or resource pools can remain held after timeouts if a worker fails to return a lease. TTL expiration alone does not prove the old worker stopped.

A lease should include:

- Resource alias and lease ID.
- Owner containing run ID, worker ID, and attempt ID.
- Grant time, expiry, and status.
- Fencing token/version if a resource could be accessed by an old worker after lease revocation.
- Reset, session revocation, and verification steps before re-issuance.

When a test is cancelled:

1. Stop new requests using the account/lock.
2. Close browsers/sessions and revoke tokens if policy requires.
3. Reset profiles or mutable account data.
4. Verify no active sessions or workers remain on the resource.
5. Return the lease if reset succeeded.
6. If unable to verify, isolate the account and mark `QUARANTINED` instead of handing it to another worker.

Do not return an account to the pool immediately when the test method ends if a browser or request could still use that session. Fencing tokens allow resources to reject operations from old owners after a lease transfers to a new owner, where supported.

## 19. Browser and UI Test Cleanup

When a UI test times out, the browser may still have active dialogs, downloads, requests, or sessions. Collect artifacts before closing context:

- Attempt screenshot and trace.
- Current URL, viewport, and browser version.
- Redacted console/page errors and network failures.
- Download paths and download states.
- Test ID, worker ID, and account alias.

Then close pages/contexts/browsers in the order supported by the framework. Do not share browser profiles across workers; clean up profiles only after the browser process stops. If a browser process hangs, use process/container owner metadata to reclaim the exact instance.

If a test times out while clicking submit, never automatically click again during teardown. The request may have already been processed by the server. Before retrying the scenario, check business state by ID/correlation ID or use an idempotency key per contract.

## 20. Cleanup Must Be Idempotent

Cleanup may be called multiple times: `@AfterEach` runs, then a shutdown hook runs; a worker tries to delete a resource while the CI janitor also spots it; cleanup retries after an API timeout without knowing whether the previous call succeeded.

An idempotent cleanup operation can be invoked repeatedly without causing unintended effects. For example:

- Close a resource if still open; if already closed, record as released.
- Delete an exact resource ID if it exists; if already deleted, treat as complete.
- Release a lease only if lease ID and owner still match.
- Transition state from `IN_USE` to `CLEANUP_PENDING` then `RELEASED` using checked transitions.
- Never delete a new resource just because it shares the same name as an old one; match immutable IDs/owner tags.

Do not check only by resource name and delete. A new retry may have created a resource with the same name or names may be reused. Store provider-assigned resource IDs and fencing/owner metadata to clean up the exact instance.

## 21. Resource Registry and Cleanup States

For tests spanning multiple infrastructure types, register resources as soon as they are created instead of aggregating at the end. If a worker crashes between setup and teardown, the registry helps the janitor find orphaned resources.

Manifest example:

```yaml
run_id: ci-8421
worker_id: worker-2
attempt_id: attempt-1
status: CLEANUP_PENDING
resources:
  database_id: db-resource-73a1
  container_id: container-4c20
  account_lease_id: lease-9f31
  workspace: artifacts/ci-8421/worker-2/attempt-1
reason: TEST_TIMEOUT
created_at: "2026-12-11T04:00:00Z"
cleanup_deadline: "2026-12-11T04:02:00Z"
```

This is metadata only; never store passwords, tokens, or secrets. A resource registry can use statuses such as:

| Status | Meaning |
|---|---|
| `ALLOCATED` | Resource created and tagged with owner |
| `READY` | Resource ready for testing |
| `IN_USE` | Test is actively using the resource |
| `CANCEL_REQUESTED` | Stop requested |
| `CLEANUP_PENDING` | Worker has not yet verified release |
| `QUARANTINED` | Resource isolated, not yet permitted for reuse |
| `RELEASED` | Cleanup verified complete |

State transitions must verify owner and resource ID. Never let a janitor transition an `IN_USE` resource to `RELEASED` merely because TTL expired without verifying the old worker stopped.

## 22. Janitor Handling of Orphaned Resources

A janitor is an out-of-worker process that periodically finds temporary resources past TTL or belonging to finished runs that have not been released. It is especially vital when processes are killed, runners disappear, or shutdown hooks do not run.

Safe procedure:

1. Find resources with valid tags/labels and owner metadata.
2. Check the status of the corresponding pipeline/job/worker.
3. Verify no leases, processes, connections, or operations remain active.
4. Transition the resource to `CLEANUP_PENDING` or `QUARANTINED` before reclaiming if needed.
5. Save minimum required metadata/evidence.
6. Delete resources by immutable ID against an allowlist of resource types.
7. Record outcome, duration, and cleanup errors.
8. Retry cleanup boundedly or escalate to operators when unsafe.

TTL is a signal to inspect, not an unconditional license to delete. A long test run can still be valid; the janitor must inspect heartbeats/leases and job status to avoid deleting resources actively in use.

## 23. Shutdown Signals in CI and Shutdown Hook Limits

CI runners may send stop signals before terminating processes. On Unix-like systems, `SIGTERM` followed after a grace period by `SIGKILL` is common; Windows uses different process-termination mechanisms. Use platform-supported cancellation/shutdown hooks and allocate time for cleanup.

Shutdown hooks or signal handlers are only best-effort cleanup opportunities. They do not run on forced kills, JVM crashes, or sudden power loss. Handlers should stay short, avoid unbounded waits, and avoid complex operations prone to deadlocks.

Never catch signals and ignore them to keep tests running indefinitely. Upon receiving cancellation, the worker should stop accepting new work, halt child tasks, gather evidence, and clean up within the grace period. If time runs out, write a manifest so the janitor can finish later.

## 24. Distinguishing Cancellation from Business Rollback

Cancelling a test does not automatically cancel every submitted business operation. A payment request may have been processed by a provider before client timeout; an email may have gone out; a message may have reached a consumer; a database transaction may have committed.

For committed side effects, use one of the following:

- Query state by business ID/correlation ID to determine the outcome.
- Use an idempotency key to retry safely if the contract supports it.
- Issue a compensating command such as cancelling a reservation or issuing a sandbox refund where appropriate.
- Keep resources quarantined for investigation if outcome remains unknown.
- Mark the test `INCONCLUSIVE`/`BLOCKED` per convention if final state cannot be determined.

Never automatically issue compensating actions before knowing whether the side effect occurred; repeated compensation can create new errors. Technical cleanup and business compensation are related but distinct processes.

## 25. Retry Tests Only After Handling the Previous Attempt

A retry can spawn a new attempt while the old attempt is still running if cancellation did not propagate completely. Two attempts could write to the same database, use the same account, or consume the same message.

Principles:

- Each attempt has its own ID and namespace or a verified reset mechanism.
- Before retrying, verify the old attempt stopped or resources are fenced.
- Never reuse the old attempt's account lease, port, queue, or database before release.
- Use idempotency keys for business operations repeatable per contract.
- Keep artifacts from the initial failed attempt; never overwrite them with retry artifacts.
- Report each attempt's result and the final outcome; do not hide the initial timeout.
- If cleanup is incomplete, run retries only in a separate namespace or wait until resources are safely released.

A passing retry does not prove the prior attempt produced no side effects. Reconcile business records, message IDs, and cleanup state to avoid creating duplicate data.

## 26. Java Example: Managing Multiple Resources with `AutoCloseable`

A test environment can wrap resources and clean them up in reverse initialization order:

```java
final class TestEnvironment implements AutoCloseable {
    private final DatabaseFixture database;
    private final MessageConsumerFixture consumer;
    private final TestServer server;
    private boolean closed;

    private TestEnvironment(
            DatabaseFixture database,
            MessageConsumerFixture consumer,
            TestServer server) {
        this.database = database;
        this.consumer = consumer;
        this.server = server;
    }

    static TestEnvironment start() {
        DatabaseFixture database = DatabaseFixture.start();
        MessageConsumerFixture consumer = MessageConsumerFixture.start(database);
        TestServer server = TestServer.start(database, consumer);
        return new TestEnvironment(database, consumer, server);
    }

    @Override
    public synchronized void close() throws Exception {
        if (closed) return;

        Exception cleanupFailure = null;
        cleanupFailure = closeAndAccumulate(server, cleanupFailure);
        cleanupFailure = closeAndAccumulate(consumer, cleanupFailure);
        cleanupFailure = closeAndAccumulate(database, cleanupFailure);

        if (cleanupFailure != null) {
            // Keep closed=false so subsequent calls can retry.
            throw cleanupFailure;
        }
        closed = true;
    }

    private static Exception closeAndAccumulate(
            AutoCloseable resource, Exception primaryFailure) {
        try {
            resource.close();
        } catch (Exception failure) {
            if (primaryFailure == null) return failure;
            primaryFailure.addSuppressed(failure);
        }
        return primaryFailure;
    }
}
```

This is a structural example, not a complete production implementation. Each child resource needs an idempotent `close()` with a finite timeout. `TestEnvironment` closes in reverse initialization order, aggregates multiple cleanup errors via suppressed exceptions, and sets `closed` only when all resources close successfully. If one step fails, subsequent calls can retry; in larger implementations, track per-resource status to retry only failed steps.

## 27. Example Handling Cleanup with Primary and Suppressed Exceptions

Even without manual `finally` logic, `try-with-resources` preserves the original failure and attaches cleanup errors to it:

```java
void testScenario() throws Exception {
    try (TestEnvironment environment = TestEnvironment.start()) {
        environment.runScenario();
    }
}
```

With `AutoCloseable`, `try-with-resources` retains exceptions from `runScenario()` as the primary error and adds exceptions from `close()` as suppressed exceptions. If the test succeeds but `close()` fails, the cleanup error becomes the test failure. This avoids hand-rolled `finally` blocks and overly broad `Throwable` catches; for resources requiring step-by-step retries, add a dedicated cleanup registry/state.

## 28. End-to-End Example: UI Test Times Out While Creating an Order

Suppose a UI test clicks "Create order", waits for `CONFIRMED`, and times out. The test may have successfully sent the request while the backend is processing events.

**When the timeout is detected**

1. Record `run_id`, `worker_id`, `test_id`, `attempt_id`, and order reference.
2. Stop further UI actions; do not click "Create order" again.
3. Wait for the in-flight request to finish within test bounds; if the client supports it, cancel the pending request while noting the server may have already processed it.
4. Save screenshots, browser traces, URL, console logs, and redacted request/response metadata.
5. Query order status by order reference/correlation ID via an authorized API or test backend.
6. If the order was created, record the actual state and run sandbox compensation per procedure if the test requires rollback.
7. If outcome cannot be determined, keep data in the namespace and mark cleanup pending/quarantined.
8. Close browser context and app client; wait for test-scoped server/consumer work to stop.
9. Collect broker logs, outbox state, and consumer state before cleaning queues/databases.
10. Reset accounts/sessions and return leases after verifying no active operations still use them.
11. Clean up the attempt's namespace; report timeout and cleanup status separately.

Retries should use a new attempt ID and check the old order reference first. If the initial attempt created the order, the new attempt must not unintentionally create a second order. This is why idempotency keys or queryable business states are essential.

## 29. Reporting Status After Cleanup

Do not collapse every outcome into `FAILED`. An operational report can record fields separately:

| Field | Example value | Meaning |
|---|---|---|
| `test_outcome` | `TIMED_OUT` | Test did not complete within deadline |
| `cancellation_state` | `REQUESTED` / `ACKNOWLEDGED` | Whether cancellation was sent and acknowledged |
| `worker_state` | `STOPPED` / `STILL_RUNNING` / `UNKNOWN` | Worker state after grace period |
| `cleanup_state` | `RELEASED` / `CLEANUP_PENDING` / `QUARANTINED` | Resource cleanup outcome |
| `cleanup_duration_ms` | `1840` | Cleanup duration |
| `cleanup_errors` | list of error codes | Cleanup steps that failed |
| `resource_manifest` | redacted IDs/aliases | Resources owned by the attempt |
| `evidence_uri` | artifact reference | Location where attempt evidence is stored |

Reports should separate "test timed out" from "worker stopped" and "resources were reclaimed." If a step remains unverified, record `UNKNOWN` or `CLEANUP_PENDING`; never mark `RELEASED` just because a cleanup API was invoked.

## 30. Anti-Patterns to Avoid

- **Relying solely on `finally` or `@AfterEach`:** process kills/crashes can prevent hooks from running.
- **Assuming a cancelled `Future` means the task stopped:** code may ignore interruption.
- **Running cleanup without timeouts:** teardown can hang longer than the test itself.
- **Setting job timeout equal to test timeout:** CI kills the worker before artifacts and cleanup finish.
- **Dropping databases while consumers still run:** processes may keep writing or produce confusing errors.
- **Purging queues before collecting message metadata:** loses evidence and may delete another worker's messages.
- **Returning account leases as soon as the test method exits:** sessions or requests may still be active.
- **Swallowing cleanup exceptions:** orphaned resources go undetected.
- **Cleaning up by name or wildcard:** can delete new resources or another worker's resources.
- **Using shutdown hooks as the sole guarantee:** hooks do not run on forced kills or power loss.
- **Retrying immediately when an old attempt times out:** two attempts can both create side effects.
- **Assuming rollback undoes emails/payments/API calls:** external side effects outside transactions are not rolled back.
- **Deleting all artifacts on test failure:** destroys data needed for failure analysis.
- **Treating TTL as an unconditional delete command:** resources may still be used by live workers.
- **Marking cleanup complete just because close/delete was sent:** final state must be verified.

## 31. Cleanup Checklist After Timeout or Cancellation

**When timeout/cancel is detected**

- [ ] Record run ID, worker ID, test ID, attempt ID, and stop reason.
- [ ] Stop dispatching new work within the cancelled scope.
- [ ] Propagate cancellation to tasks, requests, subscriptions, consumers, and child processes.
- [ ] Use a finite grace period to wait for activities to stop.
- [ ] Do not start retries while the old attempt can still mutate state.

**Collect evidence**

- [ ] Save stack traces, thread/process states, and timeout timestamps.
- [ ] Save screenshots, traces, network metadata, and redacted logs.
- [ ] Save DB/message/resource IDs and final states.
- [ ] Preserve artifacts needed for investigation before deleting resources.
- [ ] Never record secrets, tokens, cookies, or sensitive data.

**Clean up resources**

- [ ] Stop producers/workers before deleting databases or queues.
- [ ] Roll back uncommitted transactions and close connections/pools.
- [ ] Stop browsers/servers/containers/processes by ownership.
- [ ] Reset accounts/sessions before returning leases.
- [ ] Clean up exact namespaces and immutable resource IDs.
- [ ] Ensure cleanup has timeouts, is idempotent, and preserves the primary error.

**Reconciliation and reporting**

- [ ] Verify workers/processes actually stopped.
- [ ] Record `RELEASED`, `CLEANUP_PENDING`, or `QUARANTINED` based on evidence.
- [ ] Resource registry tracks owner, TTL, and status for janitor handling.
- [ ] Janitor checks runs/leases before reclaiming orphaned resources.
- [ ] Retries use separate attempt namespaces or run only after cleanup is verified.
- [ ] Report separates test outcome, cancellation state, and cleanup state.

Cleanup after timeout or cancellation must stop work by ownership, wait boundedly, preserve evidence, and release resources in dependency order. `finally`, `@AfterEach`, and shutdown hooks help while a worker is alive, but do not replace a resource registry and janitor when processes are killed or runners vanish. When cleanup is idempotent, independently time-bounded, preserves the root error, and accurately reports release states, test suites avoid resource leaks and maintain CI/CD reproducibility.
