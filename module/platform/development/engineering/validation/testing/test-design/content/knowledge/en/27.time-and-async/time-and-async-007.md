# Timeouts, Cancellation, and Work Continuing After Waiting Stops

## Objectives

Timeouts and cancellation often appear together yet describe two distinct actions. A timeout limits how long an operation is waited on or allowed to run. Cancellation is a signal requesting an operation to stop. When a timeout occurs, the caller may stop waiting while underlying work keeps running. If tests only verify that the caller received a timeout error, they can miss workers still writing data, issuing payments, emitting messages, or holding resources after the user believes the action ended.

Test design must track the entire lifecycle of an operation: starting, running, receiving a stop signal, completing or cancelling, releasing resources, and handling late-arriving results. Distinguish the state of the external call from the true state of background work. These two states can diverge temporarily or permanently if the system lacks a stop mechanism.

Within the scope of VALIDATION_TESTING_TEST_DESIGN, this lesson focuses on timeouts, cancellation, and work continuing after the caller stops waiting. Topics include state models, cooperative cancellation, deadline propagation, structured concurrency, races between completion and timeout, post-timeout side effects, cleanup, test doubles for clocks/schedulers, order-deterministic tests, and examples across APIs, payments, queues, and workers. The goal is producing test cases with explicit expected results for both the caller's response and the underlying work's final state.

## 1. Timeout and Cancellation Are Two Different Concepts

A timeout is a time limit. Once exceeded, the system may return an error, mark the request expired, stop waiting, or ask work to stop. Exact behavior depends on the contract.

Cancellation is a request to abort an active operation. Many runtimes implement cooperative cancellation: the caller sends a signal, and the operation must inspect the signal or propagate it to dependencies and exit cleanly. Sending a signal does not mean the operation has stopped immediately.

### 1.1. Wait Timeout

A timeout wrapper may merely bound how long the caller waits for a result:

~~~text
result = await operation.withTimeout(3 seconds)
~~~

After three seconds, the wait expression may return `Timeout` while `operation` keeps running. Unless the API explicitly specifies cancelling the operation, tests must not assume the work stopped.

### 1.2. Timeout Triggering Cancellation

Another contract may specify that upon timeout, the system sends cancellation to the operation and awaits cleanup within a grace period:

~~~text
on timeout:
    requestCancellation(operation)
    await cleanup(operation, gracePeriod)
    return Timeout
~~~

In this case, tests must verify cancellation was emitted, the operation reacted in a supported manner, resources were released, and no side effects occurred past the effective cancellation point.

### 1.3. Cancellation Does Not Always Stem from Timeouts

An operation may be cancelled because:

- The user clicked Cancel.
- The client disconnected.
- The parent task was cancelled.
- The application is shutting down.
- A newer request supersedes the older request.
- A business condition makes the work unnecessary.
- An orchestrator determines the result is no longer needed.

These causes may carry different policies regarding retries, logging, responses, and side effects.

### 1.4. Comparison Table

| Concept | Core Question | Example |
|---|---|---|
| Timeout | How long may the caller wait? | API returns timeout after 3 seconds |
| Cancellation request | Was the operation asked to stop? | Sending a cancellation token |
| Cancellation acknowledged | Did the operation observe and react to the signal? | Worker exits loop |
| Operation terminated | Has the work actually finished? | Task completes and stops running |
| Cleanup completed | Have resources been freed? | Connection closed |
| Late completion | Result arrives after caller timed out | Provider returns Approved late |

Do not collapse these states into a single `cancelled` boolean when the system must distinguish them.

## 2. Operation Lifecycle Model

An asynchronous operation can be modeled using the following states:

~~~text
Created
   |
   v
Running ---------------------> Completed
   |
   +---- cancellation requested
   |              |
   |              v
   |          Cancelling
   |              |
   |              v
   |          Cancelled
   |
   +---- timeout observed
                  |
                  v
             TimedOut
                  |
                  +---- operation may still be Running
~~~

The diagram illustrates that `TimedOut` can be the wait call's state while the operation itself remains `Running`. In another design, timeout emits cancellation and the operation moves through `Cancelling` to `Cancelled`.

### 2.1. Separate Caller State from Operation State

Track two state machines:

**Caller/request**

- `Waiting`.
- `ReturnedSuccess`.
- `ReturnedFailure`.
- `ReturnedTimeout`.
- `ReturnedCancelled`.

**Operation**

- `NotStarted`.
- `Running`.
- `CancellationRequested`.
- `Completed`.
- `Cancelled`.
- `Failed`.

For example, the caller can be in `ReturnedTimeout` while the operation remains `Running`. This is a critical state to inspect if the operation creates side effects or holds resources.

### 2.2. Define Terminal States

A terminal state is one in which the operation no longer executes business work. Common states:

- `Completed`.
- `Cancelled`.
- `Failed`.

`TimedOut` may be terminal for the caller without necessarily being terminal for the operation. If the system treats timeout as an operation state, define what proves the worker has stopped.

### 2.3. Specify Transitions Explicitly

For every transition, document:

- Trigger condition.
- Actor sending the signal.
- When the transition takes effect.
- Before and after states.
- Permitted side effects.
- Behavior on repeated signals.
- Behavior on competing transitions.

For instance, `Running` to `CancellationRequested` only indicates a signal was sent. `CancellationRequested` to `Cancelled` occurs only after the operation terminates per system rules.

## 3. Modeling Work Continuing After Timeout

Once the caller stops waiting, work may continue in another thread, process, worker, or remote service. Treat this as an essential business and operational scenario to test.

### 3.1. Basic Scenario

1. Caller starts operation A.
2. A calls a dependency or performs computation.
3. Caller's wait expires and returns timeout.
4. A has not received cancellation or does not support cancellation.
5. A continues executing.
6. A produces a side effect or returns a result.
7. No caller remains waiting to receive that result.

This is an orphaned operation from the caller's perspective. It can still consume CPU, memory, connections, or mutate data.

### 3.2. Risks

- Persisting data after the request was treated as failed.
- Charging or issuing commands twice when clients retry.
- Publishing messages that trigger invalid downstream actions.
- Holding connections, locks, file handles, or worker slots.
- Increasing background load from abandoned operations.
- Stale results overwriting newer results.
- Logs and metrics showing request timeouts while hiding still-running work.

### 3.3. Questions Tests Must Answer

- Does a timeout only stop waiting, or must it ask the operation to stop?
- If the operation cannot be stopped, who owns tracking it?
- Are late results discarded, logged, or reconciled?
- Which side effects can still happen after timeout?
- Can client retries spawn a second effective operation?
- Is there a limit on concurrent orphaned operations?
- When are resources released?

## 4. Defining the Timeout Contract

Before writing tests, translate "request times out after N seconds" into observable behavior.

### 4.1. Different Types of Timeouts

- Caller wait timeout: caller stops waiting for a result.
- Execution timeout: operation is disallowed from continuing past a limit.
- Dependency timeout: a call to a dependency has its own limit.
- Queue wait timeout: a message or task cannot sit in a queue too long.
- Overall deadline: the entire workflow shares one time budget.
- Idle timeout: a connection or session sees no activity for an interval.

A single request may involve nested timeouts. Clarify which timeout is under test and whether it propagates to dependencies.

### 4.2. Example Contract Table

| Condition | Caller Behavior | Operation Behavior | Side Effects |
|---|---|---|---|
| Finishes before deadline | Returns result | `Completed` | Per outcome |
| Timeout, cancellation supported | Returns `Timeout` | Receives signal and stops per policy | No side effects after cancellation point |
| Timeout, uncancellable dependency | Returns `Timeout` | May keep running | Must guard late results and side effects |
| Caller cancels before deadline | Returns `Cancelled` | Receives stop signal | Per commit point and policy |
| Operation finishes concurrently with timeout | Per arbitration rule | `Completed` or `Cancelled` | Only one outcome commits |

### 4.3. Define the Timeout Anchor Point

A deadline may be measured from:

- When the request is received.
- When request processing starts.
- When the operation is enqueued.
- When the worker starts executing.
- When the dependency call starts.

Without agreeing on the start point, tests using the same timeout duration can expect different outcomes.

### 4.4. Absolute Deadlines vs. Durations

A duration timeout like "wait at most 2 seconds" is typically converted into an internal deadline. In distributed systems, propagating an absolute deadline or remaining budget prevents each hop from adding another full timeout.

Never pass raw monotonic timestamps from one process as an absolute deadline to another process. Pass an exchangeable format or remaining budget per contract.

## 5. Cooperative Cancellation and Stoppability

Cooperative cancellation requires an operation to actively respond to signals. Runtimes may provide cancellation tokens, contexts, interrupts, or signals. Mechanisms vary, yet testing principles remain similar.

### 5.1. Cancellation Checkpoints

Operations should check for cancellation at safe points:

- Before starting expensive work.
- Between batches or loop iterations.
- Before calling the next dependency.
- Before committing side effects.
- While awaiting I/O if the dependency supports cancellation.
- During cleanup steps.

Not every instruction can be halted safely. For transactions or irreversible operations, clearly define the commit point and policy.

### 5.2. Cancellation Tokens

Tokens pass cancellation signals across one or more components:

~~~text
token = CancellationToken()
task = startWork(token)

token.cancel()
await task
~~~

Tests must verify:

- The token transitions to cancelled once or per chosen semantics.
- The operation observes the signal.
- The signal propagates to child dependencies.
- The operation exits within cleanup bounds.
- The cancellation reason is preserved if the contract distinguishes timeout, user cancel, and shutdown.

### 5.3. Checking at Safe Points

If cancellation arrives before commit, the operation can stop and roll back. If cancellation arrives after commit, the system may return the committed outcome or an uncertain state. Never assume cancellation erases an external side effect that already happened.

### 5.4. Dependencies That Do Not Support Cancellation

An HTTP client or third-party library may not support true cancellation. Cancelling a coroutine or abandoning a response wait does not necessarily close the socket or halt the remote server.

In such cases:

- Configure timeouts on the adapter where supported.
- Bound concurrency and connection pools.
- Set deadlines for results no longer needed.
- Discard or reconcile late results per policy.
- Guarantee idempotency for side effects.
- Monitor operations continuing past timeout.

Tests must simulate dependencies ignoring cancellation to verify fallback handling.

## 6. Structured Concurrency and Cancellation Scope

Structured concurrency ties child task lifecycles to their parent task. When the scope ends, child tasks are awaited or cancelled per policy rather than left orphaned.

### 6.1. Parent and Child Tasks

~~~text
Request scope
   |
   +-- load customer
   |
   +-- calculate price
   |
   +-- check inventory
~~~

If the request is cancelled, related child tasks usually need cancellation. If one child fails, the scope may cancel sibling tasks depending on runtime semantics.

### 6.2. Testing Propagation

- Parent cancellation propagates to all children that must stop.
- No child continues running after the scope exits, unless intentionally detached.
- One child finishing does not prematurely end the parent while other needed children remain.
- Child exceptions are handled per policy.
- Child cleanup is awaited within specified bounds.

### 6.3. Detached Tasks

Detached tasks may outlive the parent scope. This can be intentional—such as writing audits or sending notifications via background jobs. However, such tasks must have clear ownership, monitoring, retries, and shutdown behavior.

Do not spawn detached tasks for work tied to expired request state without properly transferring data and ownership.

### 6.4. Testing Scope Lifecycles

Create a parent task with two children having controllable checkpoints. Cancel the parent, then verify both children receive the signal, cleanup completes, and neither child emits out-of-policy side effects. Add a case where one child commits right before the parent cancels.

## 7. Races Between Completion, Timeout, and Cancellation

Three events can happen closely together:

- The operation completes.
- The timeout fires.
- Cancellation is requested.

The outcome depends on processing order and what the system defines as the final decision point.

### 7.1. Ordering Matrix

| Order | Scenario | Outcome to Specify |
|---|---|---|
| Completion before timeout | Operation finishes prior to deadline | Return success result |
| Timeout before completion | Caller expires before result arrives | Timeout; handle late completion per policy |
| Cancellation before completion | Cancel requested while operation runs | Stop or complete per commit point |
| Completion concurrent with cancellation | Both race | One consistent terminal outcome |
| Completion concurrent with timeout | Completion callback and timer both ready | Per arbitration rule |
| Timeout followed by caller retry | Old operation may still run | Prevent duplicate side effects |

### 7.2. Choosing a Winner Atomically

When completion and timeout both attempt to record an outcome, a mechanism must guarantee only one wins: atomic state transitions, compare-and-set, promise settlement, or conditional transactions.

Tests must verify:

- Only one terminal outcome is published.
- Late completion callbacks never overwrite committed timeouts.
- Timeouts never overwrite previously completed results.
- Side effects match only the winning outcome.
- Retries never spawn a second effective operation.

### 7.3. Do Not Rely on Accidental Callback Order

Do not assume a timer always fires before a completion callback just because displayed timestamps match. Schedulers may enqueue both callbacks and execute them in varying orders. If the contract demands one outcome, code needs arbitration logic; tests must exercise both orderings.

### 7.4. Linearization Points

The linearization point is the logical instant at which an outcome takes effect—such as promise settlement, transaction commit, or state transition success. Document this point so tests can determine whether completion came before or after.

## 8. Handling Late Results

After the caller times out or cancels, the operation may still produce a result. Systems must define a policy for that result.

### 8.1. Common Policies

- Discard: drop the result if no longer useful.
- Observe only: log metrics/events without mutating business state.
- Reconcile: query or check the dependency to determine whether side effects occurred.
- Persist for later: store results for an owned background workflow.
- Compensate: execute a compensating action if an invalid side effect is reversible.

No single policy suits all domains. Payments, emails, search index updates, and pure computations carry different risks.

### 8.2. Late Results Must Not Overwrite Newer State

Suppose request A times out. The user sends request B, and B succeeds. Then A delivers its stale result. If A overwrites B's state, the system displays outdated data.

Use versions, request IDs, fencing tokens, or conditional updates to prevent stale results from overwriting newer states. Tests must explicitly reproduce the ordering where B finishes before A arrives.

### 8.3. Late Results from Payment Providers

A client-side timeout does not prove the transaction went uncharged. If the provider returns `Approved` after timeout:

- Correlate the result with the original payment attempt and idempotency key.
- Do not create a new payment attempt just because the caller retried.
- Update state or reconciliation records per policy.
- Do not emit two payment-succeeded events.
- Record correlation IDs for investigation.

### 8.4. Late Results from Pure Computations

If an operation only computes values without side effects, late results can be discarded. Even then, verify tasks stop or are reclaimed so they do not waste CPU/memory or exhaust worker pools.

## 9. Side Effects and Commit Points

Side effects are externally observable mutations beyond the current computation: database writes, charges, emails, emitted messages, file edits, or external service calls.

### 9.1. Breaking an Operation into Phases

~~~text
Validate input
      |
      v
Prepare work
      |
      v
External / irreversible action
      |
      v
Commit result
      |
      v
Cleanup
~~~

Cancellation prior to side effects can halt cleanly. Cancellation after side effects requires an explicit outcome: retain, compensate, reconcile, or mark uncertain.

### 9.2. Inspecting Post-Timeout Side Effects

Tests should observe:

- Number of created records.
- Number of effective transactions.
- Number of emitted events.
- Number of emails or notifications sent.
- Resource state after late operation completion.
- Whether resources and locks remain held or freed.

Do not inspect only the caller's response. The caller may have received a timeout while the side effect still happened.

### 9.3. Idempotency

Idempotency ensures multiple submissions of the same logical command produce at most one effective outcome. This is a vital safeguard when timeouts leave the caller unsure whether the operation completed.

Tests must verify:

- Same idempotency key with same payload.
- Same key with different payload.
- Retry before the old operation completes.
- Retry after the old operation completes.
- First result arriving late after a retry.
- Key expiration or eviction per policy.

### 9.4. Compensation Is Not Automatic Rollback

A compensating action is a new business operation that can itself fail and require retries—for instance, refunding an unwanted charge. Tests must verify intermediate states, compensation outcomes, duplicate compensation prevention, and reconciliation capabilities.

## 10. Deadline Propagation Across Layers

A request often traverses gateways, services, repositories, and external providers. If each layer sets a full independent timeout, total time can exceed the caller's budget.

### 10.1. Propagating Deadlines or Remaining Budgets

Suppose the caller has a 5-second total budget:

~~~text
overall deadline = request start + 5 seconds
remaining budget = overall deadline - current monotonic time
~~~

Each layer uses the remaining budget and reserves appropriate time for cleanup. Never grant another fresh 5 seconds to every dependency.

### 10.2. Verifying Propagation

- Child deadlines do not exceed the overall deadline if required by contract.
- Dependencies receive the right remaining budget.
- Layers do not start new work once the budget is exhausted.
- Child timeouts map to appropriate parent errors.
- Cleanup grace periods are budgeted separately or included per policy.

### 10.3. Deadlines and Clock Domains

Within the same process, monotonic deadlines measure durations. Across network boundaries, pass serializable deadlines or remaining durations with clock-skew safeguards. Never send raw monotonic ticks across machines.

### 10.4. Nested Timeouts

If a service has 4 seconds, a database call has 2 seconds, and a provider call has 3 seconds, tests must clarify how these limits are anchored and whether they share an overall budget. If the database takes 2 seconds, the provider cannot automatically take another 3 seconds when only 2 seconds remain in the request budget.

## 11. Cleanup and Resource Release

When an operation times out or cancels, cleanup is part of the operational contract.

### 11.1. Resources to Release

- Database connections and transactions.
- HTTP connections or response bodies.
- File handles and temporary files.
- Locks, semaphores, and leases.
- Worker slots or threads.
- Subscriptions and event listeners.
- Timers, scheduled callbacks, and queue reservations.
- Memory buffers or streams.

### 11.2. Cleanup Must Be Safe to Run Multiple Times

Cancellation may be sent repeatedly or cleanup triggered from multiple paths. Cleanup should be idempotent or guarded by state so it does not throw errors when closing already-freed resources.

Test cases:

- Cleanup after success.
- Cleanup after failure.
- Cleanup after cancellation.
- Cleanup after timeout.
- Repeated cleanup.
- Cleanup when a dependency already closed the resource.

### 11.3. Shutdown Grace Periods

A system may give an operation a short window to stop and clean up after cancellation. Once the grace period expires, a supervisor may force-terminate or abandon the worker. Tests must distinguish:

- Cancellation requested.
- Grace period started.
- Cleanup completed.
- Grace period expired.
- Force termination or escalation.

Do not treat grace-period expiration as proof resources were freed if the runtime did not confirm it.

### 11.4. Cleanup Exceptions

Cleanup itself can fail. Specify how cleanup errors are recorded and whether they suppress the original error. If an operation fails and cleanup also fails, tests should verify the original error is preserved and the cleanup error is attached or logged per policy.

## 12. Designing Test Doubles for Timeouts and Cancellation

Tests must control time and operation progress without depending on real schedulers.

### 12.1. Fake Clocks and Schedulers

Fake clocks control instants. Fake schedulers control callbacks and timers. For timeout durations, prefer schedulers using monotonic time.

Tests can:

1. Start the operation.
2. Pause the operation at a checkpoint.
3. Advance the fake clock to right before the deadline.
4. Verify the caller is still waiting.
5. Advance to the deadline.
6. Verify timeouts and cancellation signals per contract.
7. Let the operation respond or resume to check late results.

### 12.2. Deferred Operations

A deferred operation lets the test decide exactly when a task finishes:

~~~text
gate = Deferred()
task = service.startWork(gate)

assert task.state == Running
gate.resolve(result)
assert await task == result
~~~

To test late completion, keep `gate` unresolved across the timeout and resolve it afterward.

### 12.3. Cancellation-Aware Fakes

Fake dependencies can record cancellation signals and allow tests to select reactions:

- Stop immediately.
- Stop at the next checkpoint.
- Ignore cancellation and finish late.
- Stop only after I/O returns.

These modes test both cooperative and uncancellable dependencies.

### 12.4. Do Not Over-Mirror Production Inside Fakes

Fakes only need to model semantics relevant to the test. If a fake implements complex production-like cancellation logic, it may replicate the same bugs. Use integration tests for real runtime or adapter behavior.

## 13. Writing Deterministic Tests for Races

Races among timeouts, cancellations, and completions must be driven by checkpoints or synchronization primitives.

### 13.1. Test: Completion Before Timeout

~~~text
test "returns result when work completes before deadline":
    scheduler = FakeScheduler()
    operation = DeferredOperation()
    caller = service.run(operation, timeout = 5 seconds)

    operation.complete(result)
    scheduler.flushReadyTasks()

    assert await caller == result
    assert operation.state == Completed
~~~

### 13.2. Test: Timeout While Work Continues

~~~text
test "reports timeout while uncancellable work continues":
    scheduler = FakeScheduler()
    operation = DeferredOperation(ignoresCancellation = true)
    caller = service.run(operation, timeout = 5 seconds)

    scheduler.advanceBy(5 seconds)

    assert await caller == Timeout
    assert operation.state == Running

    operation.complete(lateResult)
    assert service.stateWasNotOverwritten
~~~

This test applies when the dependency ignores cancellation and the contract permits work to continue. Assertions on side effects must be tailored to the system.

### 13.3. Test: Cooperative Cancellation Handled

~~~text
test "waits for cooperative cancellation and cleanup":
    operation = ControlledOperation()
    caller = service.run(operation, timeout = 5 seconds)

    scheduler.advanceBy(5 seconds)
    assert operation.cancellationRequested

    operation.reachCancellationCheckpoint()
    await caller

    assert operation.state == Cancelled
    assert operation.resourcesReleased
~~~

### 13.4. Test: Completion Concurrent with Timeout

Create two controlled execution schedules:

- Completion callback runs before timeout callback.
- Timeout callback runs before completion callback.

In each ordering, verify only one terminal outcome is published and late callbacks never overwrite state.

### 13.5. Test: Repeated Cancellation

Send cancellation two or more times. Verify the operation produces no duplicate side effects, cleanup does not re-run unsafely, and the final state obeys the contract. If a second cancel carries a different reason, check which cancellation reason policy selects or retains.

## 14. Testing Business Scenarios

Timeouts and cancellations are not purely technical errors. They impact user experience and business state.

### 14.1. User Cancels Upload

Verify:

- Uncommitted upload: temporary files cleaned up.
- Committed upload: valid file retained per policy.
- Chunked upload retried: chunks are not duplicated.
- Cancel arrives during finalization: only one terminal state.
- Worker continues after cancel: cancelled file is not published.

### 14.2. Cancelling a Reservation

A reservation request might time out after inventory was held. Tests must verify the hold is released or tracked; client retries do not create two bookings; late results do not overwrite newer bookings.

### 14.3. Cancelling a Background Report

When a user cancels report generation:

- Job transitions to `CancelRequested`.
- Worker observes signal at checkpoint.
- Temporary files are deleted.
- Incomplete artifacts are not published.
- Final job status is `Cancelled` or equivalent.
- Worker resources are released.

### 14.4. API Client Disconnects

A client disconnect may send cancellation to the server, though not every operation should stop. For instance, an already-committed payment may need to finish bookkeeping. Tests must distinguish response-scoped work from work required to finish by business commitments.

## 15. Test Matrix for Timeouts, Cancellation, and Late Work

The matrix below serves as a template for case design. Replace expected results with your product's actual contract.

| ID | Scenario | Caller | Operation | Side Effect Verification |
|---|---|---|---|---|
| TC-01 | Finishes before timeout | Receives result | `Completed` | Side effect occurs exactly once |
| TC-02 | Timeout, cooperative operation | `Timeout` | `Cancelled` after cleanup | No side effects past cancellation point |
| TC-03 | Timeout, uncancellable operation | `Timeout` | May stay `Running` | Late result never overwrites state |
| TC-04 | User cancels before timeout | `Cancelled` | Stops per policy | Uncommitted steps do not run |
| TC-05 | Completion racing cancellation | Single outcome | Single terminal state | No double commit |
| TC-06 | Completion racing timeout | Per arbitration | `Completed` or stopped | No callback overwrites |
| TC-07 | Caller retries after timeout | Retry result | Old operation may still run | Idempotency prevents duplicates |
| TC-08 | Parent task cancelled | `Cancelled` | Children receive signal | All children reclaimed |
| TC-09 | Cleanup fails | Timeout/cancel per policy | Cleanup error occurs | Preserves original error and logs cleanup error |
| TC-10 | Shutdown while running | Per shutdown policy | Stops or drains | Resources released |
| TC-11 | Stale result arrives after new request | Receives new result | Stale result discarded/reconciled | Does not overwrite newer state |
| TC-12 | Cancellation sent multiple times | Single outcome | Safe cleanup | No duplicate side effects |

## 16. Observing and Tracing Orphaned Operations

If operations can continue after caller timeout, the system needs sufficient observability to know they exist and how they ended.

### 16.1. Correlation and Operation IDs

Attach relevant identifiers:

- Request ID.
- Operation ID.
- Parent/child task IDs.
- Correlation ID and trace ID.
- Idempotency key.
- Cancellation reason.
- Deadline and timeout budget.

Do not substitute Request ID for Operation ID if a single request spawns multiple independent operations.

### 16.2. Useful Metrics

- Active operations still running after caller timeout.
- Cancellation requests sent.
- Cancellation acknowledgement rate.
- Time from cancellation request to termination.
- Operations exceeding cleanup grace periods.
- Late completions discarded or reconciled.
- Side effects confirmed after timeout.
- Resources still held after terminal outcomes.

### 16.3. Logs Should Reflect State Transitions

Log start times, timeouts, cancellation requests, cancellation acknowledgements, operation termination, cleanup completion, and late results. Link events via the same operation ID.

Avoid logging sensitive payloads or tokens. Log enough metadata to investigate without exposing data.

### 16.4. Test Traceability

Every test should link to:

- Requirement or business rule.
- Timeout/deadline policy.
- Components and dependencies.
- State transitions tested.
- Permitted and forbidden side effects.
- Operation ID/correlation ID in evidence.
- Cleanup result and final state.

## 17. Design Flaws and Test Anti-Patterns

| Anti-Pattern | Risk | Mitigation |
|---|---|---|
| Assuming timeout auto-cancels operation | Work keeps running and mutating state | Inspect operation state and cancellation semantics |
| Asserting only caller received `Timeout` | Misses late work | Observe operations, state, and resources |
| Cancelling task without awaiting cleanup | Leaked resources | Define grace periods and verify cleanup |
| Using sleep to trigger races | Flaky tests | Use barriers, latches, deferred tasks, and fake schedulers |
| Retrying right after timeout without idempotency | Duplicate side effects | Use stable keys and reconciliation |
| Catching all errors as timeout | Loses real root cause | Distinguish timeout, cancellation, and failure |
| Ignoring cleanup exceptions | Resource leaks | Surface cleanup errors while preserving primary error |
| Detached tasks without ownership | Orphaned work hard to manage | Enforce supervisors, registries, and shutdown policies |
| Per-layer timeouts with no overall budget | Total duration breaches SLA | Propagate deadlines or remaining budgets |
| Late callbacks overwriting newer state | Stale result corruption | Use versions, tokens, or conditional updates |
| Test mocks always succeed cancellation | Hides uncooperative dependencies | Test both cancellation-aware and uncancellable fakes |
| Increasing timeouts to mask deadlocks | Hides real bugs | Investigate scheduling, locks, and cleanup |

## 18. Test Design Process

1. **Identify the operation:** where work starts, who owns it, and which side effects it produces.
2. **Define timeouts:** anchor point, timeout type, deadline, and expected caller response.
3. **Define cancellation:** who can request it, how far signals propagate, and whether the operation supports stopping.
4. **Model states:** caller state, operation state, terminal state, and cleanup state.
5. **Identify commit points:** which side effects have already occurred when cancellation arrives.
6. **Choose late-result policy:** discard, observe, reconcile, persist, or compensate.
7. **Test races:** completion, timeout, cancellation, and retries competing.
8. **Select seams:** controllable clocks, schedulers, cancellation tokens, deferred dependencies, and resource fakes.
9. **Design assertions:** caller response, operation termination, state, side effects, and cleanup.
10. **Verify propagation:** parent/child tasks, dependency timeouts, and overall deadlines.
11. **Ensure reproducibility:** use fake time and synchronization instead of guesswork sleeps.
12. **Ensure traceability:** capture operation IDs, correlation IDs, reasons, deadlines, and state transitions.
13. **Add regressions:** retain minimal tests for discovered late side effects, duplicate operations, and resource leaks.

## 19. Pre-Finalization Checklist for the Test Suite

- [ ] Caller wait timeouts are distinguished from operation execution timeouts.
- [ ] Whether timeout emits cancellation or merely stops waiting is specified.
- [ ] Separate states are tracked for caller and operation.
- [ ] Evidence exists proving the operation actually stopped.
- [ ] Cancellation signals propagate to child tasks and required dependencies.
- [ ] Tests cover dependencies that do not support cancellation.
- [ ] Races between completion, timeout, and cancellation are tested across multiple orderings.
- [ ] Only one terminal outcome and one effective side effect commit.
- [ ] Late results never overwrite newer state.
- [ ] Retries after timeout are guarded by idempotency or reconciliation.
- [ ] Side effects before and after commit points are tested separately.
- [ ] Cleanup runs after success, failure, timeout, and cancellation.
- [ ] Repeated cleanup and cleanup exceptions follow policy.
- [ ] Parent cancellation propagates to child tasks.
- [ ] Detached tasks have clear owners and monitoring.
- [ ] Deadlines/remaining budgets propagate properly across layers.
- [ ] Fake clocks, schedulers, and deferred operations make tests reproducible.
- [ ] Races are induced with synchronization primitives instead of fixed sleeps.
- [ ] Orphaned operations are observable via IDs, metrics, and logs.
- [ ] Tests trace back to requirements, risks, state transitions, and side effects.

Timeout tells you the caller waited long enough; cancellation tells you the system asked the work to stop. These two are equivalent only when both contract and runtime guarantee the operation has terminated. When designing tests, always track both caller and operation, and verify late results, side effects, and cleanup. Doing so uncovers defects a single timeout response hides, while ensuring retries and asynchronous processing never corrupt business state or data.
