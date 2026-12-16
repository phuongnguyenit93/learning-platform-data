# Paths Through Exception Handlers, Finally Blocks, and Cleanup

A business operation can pass through many steps before completing: opening a file, acquiring a connection, holding a resource, calling a service, persisting data, and returning a result. If a step raises an exception, the program must decide where to handle the error, whether the error is transformed or propagated, and how acquired resources should be released. Error paths can therefore differ substantially from the happy path.

When designing test cases, trace the entire path through **exception handlers**, **finally blocks**, and **cleanup**. The exception handler determines how to react to failure; `finally` is the block executed when control leaves a `try/catch` construct per language rules; cleanup releases resources or restores the system to a safe state. A test checking only the returned exception type can miss unclosed connections, unreleased reservations, or an original error masked by a cleanup failure.

This lesson focuses on modeling normal and error paths, choosing controlled fault-injection points, verifying execution order, and asserting final state. Every expectation must rest on the contract of the language, framework, and business domain under test, because exception and cleanup semantics vary across platforms.

## Learning Objectives

After this lesson, learners can:

- Distinguish exceptions, exception handlers, `finally` blocks, and cleanup.
- Describe exception propagation across nested functions and handling blocks.
- Design tests for normal flow, caught errors, transformed errors, and propagated errors.
- Verify `finally` executes properly across normal and abnormal exit paths.
- Verify resources are released in the right order and exact count.
- Analyze cases where cleanup itself fails and how to preserve the primary error.
- Distinguish technical cleanup from business compensation actions.
- Design fault injection at every critical boundary.
- Test timeouts, cancellations, and asynchronous handling per contract.
- Maintain traceability from error rules to test cases and evidence.

## 1. Concepts to distinguish

### 1.1. Exception

An exception is a mechanism representing an abnormal situation that alters regular execution flow. Exceptions can be raised by the program, runtime, libraries, or external components.

Examples:

- Record not found.
- Insufficient access permissions.
- Database connection lost.
- Payment service returns an error.
- Invalid data during parsing.
- Timeout or cancelled operation.

Not every unsuccessful business outcome must be an exception. Some APIs represent business rejections with return values or error types. Tests must reflect the real contract rather than assuming every failure throws an exception.

### 1.2. Exception handler

An exception handler is code receiving a specific exception type to perform a defined action:

- Recover and continue processing if possible.
- Translate a technical exception into a meaningful business or API error.
- Record logs, audits, or attach context.
- Execute compensation actions if a side effect already happened.
- Rethrow the exception for a higher caller to handle.

Handlers must catch the appropriate scope of errors. Catching too broadly can hide programming bugs or turn severe failures into false successes. Conversely, failing to catch errors meant for the current layer can leave resources unreleased or violate response contracts.

### 1.3. finally

`finally` is a block attached to `try/catch` in certain languages. Under normal semantics, this block runs when control exits the `try/catch` structure, whether via normal completion, `return`, or thrown exceptions.

`finally` is commonly used to:

- Close files, sockets, or connections.
- Release locks or semaphores.
- Stop timers or temporary workers.
- Delete temporary files and intermediate data.
- Free resources acquired in the processing scope.

Execution details depend on language and runtime. `finally` cannot guarantee execution when a process is forcefully killed, power is lost, or the runtime halts abruptly. For async tasks, test cancellation and termination per the specific contract.

### 1.4. Cleanup

Cleanup is the work of returning resources or temporary state to a permitted state after an operation ends. Cleanup can live inside `finally`, destructors, scope guards, `defer` statements, automatic resource management constructs, or dedicated teardown steps.

Examples:

- Closing a file handle after reading.
- Returning a connection to the connection pool.
- Releasing a temporary reservation if payment fails.
- Deleting temporary working directories.
- Releasing a lock after updating data.

Technical cleanup and business compensation serve different goals. Closing a connection is technical cleanup; refunding money after a transaction was charged is business compensation. Do not assume `finally` can automatically undo a transaction already committed in an external system.

## 2. Modeling paths through try, catch, and finally

An error-handling structure can have the following main paths:

1. **Success:** `try` completes and `finally` runs before the function continues or returns.
2. **Caught error:** an exception occurs inside `try`, a matching handler catches it, then `finally` runs.
3. **Transformed error:** the handler creates a more meaningful exception—typically preserving the original exception as the cause—and the new exception propagates.
4. **Rethrown error:** the handler logs or enriches context and rethrows the exception.
5. **Uncaught locally:** the exception unwinds up the call stack; `finally` blocks of exited scopes execute per language semantics.
6. **Error inside handler:** a new exception occurs inside `catch`; corresponding `finally` blocks still need verification.
7. **Error inside finally or cleanup:** cleanup fails and can impact the pending return value or propagating exception.

High-level diagram:

~~~mermaid
flowchart TD
    A[Start try] --> B[Execute operation]
    B --> C{Exception thrown?}
    C -- No --> D[Normal path]
    C -- Yes --> E{Matching handler?}
    E -- Yes --> F[Run catch handler]
    E -- No --> G[Mark exception propagating]
    F --> H[Proceed to finally]
    D --> H
    G --> H
    H --> I[Cleanup]
    I --> J{Cleanup succeeded?}
    J -- Yes --> K[Continue or return result]
    J -- No --> L[Apply cleanup error policy]
    L --> M[Return error or propagate per contract]
~~~

This diagram illustrates the concept. If the handler throws a new exception, propagation continues once `finally` completes. If cleanup also fails, the final outcome depends on language rules and how code handles secondary exceptions.

### 2.1. Exception propagation and stack unwinding

When an exception goes unhandled in the current function, the runtime searches callers up the stack for a matching handler. As each call scope exits, cleanup mechanisms attached to that scope can execute. This process is called stack unwinding.

Example:

~~~text
controller()
  -> enrollmentService()
       -> paymentGateway()
            -> throw PaymentTimeout
~~~

If `paymentGateway` does not catch `PaymentTimeout`, the error propagates to `enrollmentService`. The service layer may reconcile the transaction, mark it pending, or rethrow. The controller may map it to an API response. `finally`/cleanup blocks in exited scopes must be verified in actual execution order.

### 2.2. Matching handlers and catch order

A handler should catch only exception types for which it can make sound decisions. With multiple handlers, handler selection depends on the language:

- In Java and typed-catch languages, specific exception handlers must generally precede superclass handlers; otherwise the specific handler becomes unreachable.
- In JavaScript, a single `catch` receives the thrown value and inspects types or properties manually to decide behavior.
- Other languages may use pattern matching, exception filters, or distinct error-return mechanisms.

Do not transfer one language's ordering rules blindly to another. Verify which handler runs for each failure type in the project's runtime.

## 3. Designing tests for each path

Before writing tests, list every point that can raise an exception and the expected outcome at each layer.

| Path | Scenario | What to verify |
|---|---|---|
| Normal | No errors inside `try` | Success outcome; `finally`/cleanup runs properly |
| Catch and recover | Handler resolves a recoverable error | Accurate recovery outcome; cleanup finishes |
| Catch and transform | Technical error mapped to business error | Error type, error code, cause, and message per contract |
| Rethrow | Handler adds logs then rethrows | Error reaches exact upper layer; cause preserved |
| No local handler | Error propagates up call stack | Upper handler selected; exited layers' cleanup runs |
| Error in `catch` | Handler itself fails | New error handled or propagated per contract |
| Error in cleanup | Resource closing fails | Cleanup failure recorded; primary error not unintentionally lost |

### 3.1. Success flow

Success-flow tests must verify:

- Business outcome is right.
- `finally` executes per contract.
- Each resource is released exactly once.
- No unexpected exceptions occur.
- No leftover temporary state remains.

Do not check only that the function returns success. A function can return the right value while leaving connections open or locks unreleased.

### 3.2. Exception caught and recovered

For example, a service tries reading from cache; if cache is unavailable, it falls back to the primary source. Tests must verify:

- Only eligible cache errors trigger fallback.
- Non-fallback errors are still surfaced.
- The primary source is called only per policy.
- Returned data comes from the right source.
- Cache resources are released.
- No false success is reported if both sources fail.

### 3.3. Exception transformed

A layer may map technical errors into business or API errors. For example, a payment-provider error maps to `PaymentUnavailable`.

Tests should verify:

- New exception type or error code.
- Business code and HTTP status if applicable.
- Original exception preserved as `cause` when required by contract.
- Context such as `paymentId` or `correlationId` preserved safely.
- Sensitive details not leaked in public responses.
- `finally` and cleanup still run before the error leaves scope.

Do not compare only display messages; wording can vary across locales or versions. Prefer checking error types, stable codes, and `cause` structure.

### 3.4. Exception propagated

If the current layer cannot handle an error, it should let the error propagate to a layer with enough context. Tests must verify:

- The exception reaches the intended upper handler.
- No overly broad handler swallows the error earlier.
- Current layer's cleanup completed.
- Stack trace or `cause` is preserved per contract.
- No false business side effects occur, such as confirmed enrollment.

## 4. finally and exit paths

`finally` is typically used to ensure cleanup runs when leaving `try/catch`. Key exit paths to inspect:

| Exit mechanism from `try/catch` | Does `finally` run under normal semantics? | What to verify |
|---|---|---|
| Reach end of `try` normally | Yes | Cleanup runs before continuing |
| `return` inside `try` | Yes | Cleanup runs before return value completes |
| Caught exception | Yes | Cleanup runs after matching handler |
| Uncaught exception at this layer | Yes during normal stack unwinding | Cleanup runs before error propagates to caller |
| `return` inside `catch` | Yes | Cleanup runs before function returns |
| New exception inside `catch` | Yes | Cleanup still runs upon leaving construct |
| `finally` itself throws | `finally` already started | Final error outcome may change per language semantics |
| Process forcefully terminated | Not guaranteed | Needs recovery outside `finally` if business requires it |

### 4.1. Testing `finally` with `return`

An easily missed bug is testing a `return` inside `try` without verifying `finally` ran. Use fakes or spies on cleanup operations to record call counts.

Pseudocode example:

~~~text
function readValue():
    resource = openResource()
    try:
        return resource.read()
    finally:
        resource.close()
~~~

Tests must verify:

- When `read` returns data, `close` is called exactly once.
- When `read` throws an exception, `close` is still called.
- If `openResource` fails before returning a resource, `close` is not called on an uncreated resource.
- If `close` fails, cleanup errors are handled per policy.

### 4.2. Avoiding unintended `return` or `throw` inside `finally`

In some languages, `return` or `throw` inside `finally` can replace a pending return value or mask the original exception. For example, in Java, a `return` inside `finally` can discard a propagating exception; a new exception inside `finally` can also become the final observed error.

This is usually confusing and error-prone. Tests should detect if code accidentally:

- Returns success even though `try` failed.
- Masks the original exception with a cleanup failure.
- Skips business errors because `finally` produces another result.

Prefer avoiding arbitrary `return` or `throw` statements inside `finally`. If the language provides a mechanism to attach secondary exceptions, use it to preserve primary error details.

### 4.3. Limits of `finally` guarantees

`finally` is not a recovery mechanism for every crash mode. If a process is forcefully killed, the runtime crashes, power fails, or execution stops without stack unwinding, `finally` may never execute.

If business rules require recovering resources or state after process death, implement durable mechanisms such as time-limited leases, transaction recovery, outboxes, periodic cleanup jobs, or reconciliation workflows. Tests for these scenarios must simulate restarts or process termination at integration/system levels.

## 5. Resource cleanup and execution order

Cleanup must be verified according to actual resource types and lifecycles.

| Resource | Expected cleanup | Evidence |
|---|---|---|
| File handle | Closed after completion or failure | Spy, handle state, or reopen test |
| Database connection | Closed or returned to pool | Pool metrics, mock verify, or connection count check |
| Lock/semaphore | Released when leaving scope | Another thread acquires lock; lock state |
| Temporary file | Deleted or retained per policy | Path and content check |
| Temporary reservation | Confirmed, released, or expired | Reservation status and capacity check |
| Timer/background task | Cancelled or awaited | Task status, callbacks, and logs |
| Transaction | Committed or rolled back per outcome | Data state and transaction logs |

### 5.1. Cleanup exactly once

Some resources are unsafe to close multiple times; some APIs make `close` idempotent. Tests must follow the resource's contract:

- Cleanup is called at least once after successful acquisition.
- Cleanup is not called if acquisition failed before creating the resource.
- Cleanup is not called twice due to both `catch` and `finally` running it.
- Even if `close` is safely idempotent, verify call count if the contract mandates once-only invocation.

### 5.2. Cleanup order

When multiple resources depend on one another, release order matters. Typically the most recently acquired resource is released first, like reverse stack order.

Example:

1. Start transaction.
2. Acquire connection.
3. Open cursor.
4. Read data.
5. Close cursor.
6. Return connection.
7. Commit or roll back transaction per contract.

Actual ordering depends on resource and transaction management. Tests must verify required order, especially when closing a child resource requires the parent resource to still be open.

### 5.3. Mid-way acquisition failure

Suppose code acquires a connection successfully yet fails opening a cursor. Cleanup must close the acquired connection; there is no created cursor to close. With multiple resources, inject failures at each acquisition step in turn to verify only actually created resources get released.

Do not test only the case where all resources succeed. Mid-acquisition failures are where leaks frequently hide.

## 6. Cleanup can fail too

Cleanup is executable code and can throw exceptions. Closing a file can fail with I/O errors; returning a connection to a pool can fail; deleting a temp file can hit permission errors.

When both a primary error and a cleanup error occur, policy must decide which is primary and which is secondary.

| Scenario | Expectation to confirm |
|---|---|
| Main operation succeeds, cleanup fails | Does the overall outcome count as failure; how is cleanup error reported or logged |
| Main operation fails, cleanup succeeds | Primary error continues returning or propagating |
| Main operation fails, cleanup also fails | Primary error preserved and cleanup error stored per contract |
| Multiple cleanups fail | All secondary errors recorded; remaining resources still cleaned if possible |

### 6.1. Preventing cleanup errors from hiding the original error

Suppose a data read throws `ReadFailure`, then `close` throws `CloseFailure`. If `CloseFailure` completely replaces `ReadFailure`, operators lose the real cause of failure.

Good design preserves the primary error and attaches cleanup failures as secondary details using the language or framework mechanism. For instance, Java `try-with-resources` attaches close exceptions as *suppressed exceptions* when an exception already occurred inside `try`. Other languages have different mechanics; verify exact platform semantics.

Tests must verify:

- Primary error remains identifiable.
- Cleanup error is preserved or logged per contract.
- No secondary error is silently swallowed without intent.
- Cleanup of remaining resources still proceeds if required by policy.

### 6.2. Multiple resources and close failures

With multiple resources, test failure on each close step:

- Last resource close fails.
- Middle resource close fails.
- Multiple close operations fail.
- Error inside `try` combined with one or more close failures.

When using automatic resource management, check closing order and secondary-error retention against runtime docs. Do not assume every language auto-closes in reverse order or retains suppressed errors just like Java.

## 7. Technical cleanup vs. business compensation

Technical cleanup releases temporary resources within the processing scope. Business compensation reverts or adjusts effects already recorded in business systems.

Example: paid course enrollment:

| Step | Effect | If a later step fails |
|---|---|---|
| Hold seat | Temporary reservation reduces available capacity | Release reservation |
| Submit payment request | Provider may have received request | Reconcile before retrying |
| Charge succeeds | Account was debited | May require refund per policy |
| Confirm enrollment | Enrollment becomes active | May require cancelling enrollment or holding pending state |
| Grant access | Learner can access course | Revoke access if required by business rules |

You cannot rely on `finally` assuming a charge committed in an external system will automatically roll back. Compensation typically needs durable state, retries, idempotency, and reconciliation.

### 7.1. Testing compensation actions

When a side effect occurred before an error surfaced, tests must verify:

- Original record or transaction is identified by a stable ID.
- Compensation action runs once or is idempotent per contract.
- Final state clearly reflects compensated, pending, or manual-review status.
- Access is not granted nor success reported when business flow did not complete.
- Retries do not create duplicate charges, refunds, or operations.

These are integration or distributed-workflow tests; unit testing a `finally` block does not prove end-to-end compensation succeeded.

## 8. Fault injection for testing error paths

Fault injection deliberately induces failures at controlled points to verify handlers and cleanup. Fakes, mocks, stubs, test hooks, or sandbox environments can be used.

### 8.1. Selecting fault-injection points

For each step that can fail, record:

- Execution point.
- Error type to inject.
- Resources acquired prior to the failure point.
- Side effects already occurred.
- Expected handler.
- Cleanup or compensation that must run.
- Final state and evidence.

Example for a file-reading flow:

| Injection point | Acquired resources | Outcomes to verify |
|---|---|---|
| Open file fails | No handle yet | `close` not called |
| Read file fails | Handle open | Matching handler; handle closed |
| Parse data fails | Handle open; data read | Parse error reported; handle closed |
| Close file fails | Handle open | Cleanup error logged per contract |
| Save result fails after read | Handle open; intermediate data may exist | No partial result state; cleanup completes |

### 8.2. Deterministic fault injection

Failure tests should be reproducible. Avoid relying on random network drops or unstable real timing when errors can be simulated via interfaces.

Examples:

- Fake repository throws `DatabaseUnavailable` on the second call.
- Mock gateway returns `PaymentTimeout` after recording receipt of request.
- Fake resource throws `CloseFailure` when `close` is called.
- Fake clock expires a reservation.
- Test hook fails a consumer right before acknowledging a message.

If failures depend on timing or concurrency, use barriers, latches, or deterministic synchronization to hit the exact contention point.

### 8.3. Do not mock away the very behavior under test

If the goal is verifying `finally` calls `close`, a fake resource recording `close` calls works. If the goal is verifying a connection pool actually reclaims connections, add integration tests with a real pool or equivalent environment.

Mocking every layer proves code calls interfaces correctly, not that runtimes, drivers, or libraries clean up properly. Match test levels to behavioral risk.

## 9. Testing cancellation, timeouts, and async tasks

In asynchronous systems, flows can terminate due to cancellation or timeout rather than standard exceptions.

Scenarios to examine:

- User cancels a request while an operation is running.
- Request times out while an external service may have already processed it.
- Worker is cancelled while holding resources.
- Child task fails while parent task is waiting.
- Cancellation occurs during cleanup.

### 9.1. Does cancellation execute `finally`?

This depends on the runtime and how cancellation is represented. In many async models with structured unwinding, cancellation propagates as an abnormal exit and `finally`/cleanup gets to run. However, forceful process termination or runtime shutdown still offers no guarantee.

Tests must establish:

- Is cancellation conveyed via exception, token, or separate state?
- Does `finally` run when a task is cancelled?
- Is cleanup permitted to finish without being cancelled mid-way?
- Are child tasks awaited or orphaned?
- Does business state move to Cancelled, Pending, or Reconciliation-needed?

### 9.2. Timeouts do not always mean the operation never happened

A timeout may simply mean the caller did not receive a response in time. The external service may still have processed the request.

Tests must verify:

- Retries do not create duplicate requests.
- An idempotency key or identifier exists to look up status.
- Local resource cleanup finishes.
- Uncertain business effects are reconciled.
- Definite failure is not reported while true status remains unknown.

### 9.3. Asynchronous cleanup

If cleanup returns a Promise, Future, or Task, await its completion per contract before concluding final state. A `finally` block that fails to await async cleanup can let the function exit before cleanup completes.

Tests should verify:

- Cleanup starts.
- Cleanup is awaited or tracked properly.
- Cleanup errors are observed and handled.
- No orphaned background cleanup tasks keep running unintentionally after the test ends.

## 10. End-to-end example: reading data and releasing resources

Suppose a service reads course data from storage, parses its content, and returns the result. The resource is opened before reading and must be closed regardless of whether reading or parsing succeeds or fails.

### 10.1. Pseudocode

~~~text
function loadCourse(courseId):
    resource = openCourseFile(courseId)
    try:
        content = resource.read()
        course = parseCourse(content)
        validateCourse(course)
        return course
    catch ParseError as error:
        raise InvalidCourseData(cause = error)
    finally:
        resource.close()
~~~

Assume contract specifies:

- File not found translates to `CourseNotFound` before a resource is created.
- Parse errors translate to `InvalidCourseData` while preserving the cause.
- Read or other I/O errors propagate as defined storage errors.
- Opened resources must be closed on all normal or exception exits.
- If `close` fails alongside a primary error, the primary error remains identifiable and the `close` error is recorded as secondary.

This is an illustrative policy. Real systems must define exact exception types, error codes, and secondary-error storage.

### 10.2. Test matrix

| Test ID | Fault injection point | Primary result | Expected cleanup |
|---|---|---|---|
| TC-EX-01 | No error | Returns valid course object | Closed exactly once |
| TC-EX-02 | Open file fails | `CourseNotFound` | Do not close uncreated resource |
| TC-EX-03 | Read file fails | `StorageReadError` or contractual error | Close opened resource |
| TC-EX-04 | Parse fails | `InvalidCourseData`, preserves `ParseError` cause | Close opened resource |
| TC-EX-05 | Validate fails | `ValidationError` per contract | Close opened resource |
| TC-EX-06 | Close fails after successful read | Cleanup error reported per policy | Record close failure |
| TC-EX-07 | Parse and close both fail | Parse error remains primary; close error secondary | Cleanup attempted and secondary error retained |

### 10.3. Detailed test for parse error

**Preconditions**

- Fake storage returns a valid resource.
- Resource returns malformed content.
- `close` is trackable and does not fail.

**Execution**

1. Call `loadCourse` with a test `courseId`.
2. Resource opens successfully.
3. `read` returns invalid content.
4. `parse` raises `ParseError`.
5. Handler converts it to `InvalidCourseData`.
6. `finally` invokes `close`.

**Outcomes to verify**

- Caller receives `InvalidCourseData`.
- Cause is `ParseError` per contract.
- `close` is called exactly once.
- No valid `Course` object is returned.
- Resource is not left open.

### 10.4. Test when cleanup also fails

**Preconditions**

- `read` returns malformed content.
- `parse` raises `ParseError`.
- `close` raises `CloseFailure`.

**Outcomes to verify**

- Parse error remains identifiable per policy.
- `CloseFailure` is stored in suppressed exceptions, error metadata, or platform-appropriate logs.
- No false success result.
- Other resources are not skipped if managing multiple resources.

If the runtime lacks suppressed-exception support, define an alternative secondary-error mechanism. Do not apply Java assumptions to other platforms.

## 11. Writing test cases for exceptions and cleanup

A test case should include these fields:

| Field | Content |
|---|---|
| ID and name | Unique identifier and path to test |
| Source rule | Requirement, error contract, or cleanup rule |
| Fault injection point | Call or boundary raising the exception |
| Error type | Exception, cancellation, or timeout |
| Preconditions | Which resources were acquired; which side effects already ran |
| Expected handler | Layer and handler expected to match |
| Propagation flow | Caught, transformed, rethrown, or propagated onward |
| finally/cleanup | Which operations must run, order, and count |
| Primary result | Final exception or return value |
| Secondary error | Handling if cleanup also fails |
| Final state | Data, resources, and business state |
| Evidence | Spies, logs, resource counts, transactions, APIs, or events |

Each test should verify both positive and negative outcomes:

- Positive: right handler called, resource closed, error transformed accurately.
- Negative: wrong handler not called, no confirmed enrollment created, no locks or connections held after completion.

## 12. Measuring error-path coverage

Do not measure only lines executed inside `catch` or `finally`. Track key dimensions:

| Coverage dimension | Question |
|---|---|
| Handler coverage | Was every required handler triggered? |
| Exception type coverage | Were critical exception types exercised? |
| Propagation coverage | Were errors caught, transformed, rethrown, and propagated properly? |
| Finally coverage | Did `finally` execute across all required exit paths? |
| Cleanup coverage | Was each cleanup tested on both success and failure? |
| Acquisition-failure coverage | Were failures at each resource-acquisition step tested? |
| Secondary-error coverage | Were combined primary and cleanup failures tested? |
| Cancellation/timeout coverage | Were async paths and unknown states handled? |
| State/side-effect coverage | Are final state and side effects accurate? |

Exception coverage depends on tools and project definitions. Some tools measure catch blocks or exception branches; some do not track `finally` as a standalone criterion. Report measurement methods, code scope, and excluded exceptions clearly.

### 12.1. Risk-based prioritization

Prioritize error paths capable of causing:

- Leaks of connections, file handles, locks, or bounded resources.
- Partial data writes or inconsistent transactions.
- Charging money without business confirmation.
- Granting access despite failed operations.
- Losing root exceptions, hindering diagnosis.
- Retries producing duplicate side effects.
- Missing cleanup during cancellation or timeout flows.

Rare paths can still carry high risk. Low frequency is not by itself grounds to drop scope.

## 13. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Checking only returned exceptions | Misses resource leaks or skipped cleanup | Verify resource state and cleanup call counts |
| Testing only the happy path | Handlers and `finally` on error paths remain untested | Inject faults at each boundary |
| Catching exceptions too broadly | Programming bugs turned into normal outcomes | Catch handleable error types and propagate others |
| Throwing new errors without cause | Loses original root cause | Preserve `cause` or metadata per contract |
| Returning from `finally` | Can overwrite return values or mask exceptions | Avoid control flow inside `finally` |
| Assuming `finally` runs when process is killed | Misses crash recovery | Use leases, recovery, and durable cleanup |
| Assuming cleanup cannot fail | Secondary error masks primary error | Test cleanup failures and preserve original error |
| Cleaning up twice | Double-closing resources or invalid releases | Verify ownership and invocation counts |
| Ignoring mid-acquisition failures | Leaks previously opened resources | Induce errors at every acquire step |
| Using `finally` to undo external commits | Cannot revert committed external effects | Design business compensation and reconciliation |
| Treating timeouts as definite failures | Retries create duplicate transactions | Reconcile via IDs and idempotency |

## 14. Review checklist for exception handlers, finally, and cleanup

- [ ] All potential exception-raising points are listed.
- [ ] Error types and matching handlers are identified.
- [ ] Normal, caught, transformed, rethrown, and propagated paths are examined.
- [ ] Handler ordering matches language and runtime semantics.
- [ ] `finally` is tested when `try` finishes normally.
- [ ] `finally` is tested when `return` or exceptions exit the scope.
- [ ] Cases of forceful process termination are distinguished.
- [ ] Resources are cleaned up only after successful acquisition.
- [ ] Each cleanup executes the exact number of times and in proper order.
- [ ] Failures at every acquisition step are tested.
- [ ] Cleanup failures are tested explicitly.
- [ ] Primary errors are not unintentionally masked by cleanup errors.
- [ ] Remaining resources still clean up when one cleanup fails.
- [ ] Technical cleanup is separated from business compensation.
- [ ] Timeouts, cancellations, and retries are tested per contract.
- [ ] Final state, side effects, and evidence are verified.
- [ ] Test cases trace to requirements and error rules.

## Conclusion

Designing tests for paths through exception handlers, `finally` blocks, and cleanup requires tracking both control flow and resource state. Handlers must catch the right error types and preserve root-cause details; `finally` must be verified across normal and abnormal exit paths; cleanup must release the right resources, in the right order, with a defined policy when cleanup itself fails. Fault injection at each boundary, testing secondary errors, cancellations, timeouts, and compensation actions uncover defects happy-path tests cannot see. Coverage results carry value only when paired with clear oracles, evidence, and traceability.
