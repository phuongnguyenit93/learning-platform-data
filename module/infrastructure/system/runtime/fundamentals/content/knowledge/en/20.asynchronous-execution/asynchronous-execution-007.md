# Error Propagation and Guaranteed Cleanup Across Asynchronous Boundaries

In a synchronous flow, errors are usually returned or thrown back to the waiting caller. With asynchronous processing, an operation may complete after the registering function has returned, a callback may run on another worker, a future may be consumed at another time, or a message may pass through a queue to another process. Consequently, errors do not automatically follow the original call stack. Runtimes and applications need an explicit mechanism to **record, propagate, handle errors, and clean up resources**.

Another common failure mode also arises: a resource is allocated in an early step, yet the operation fails or is cancelled in a later step. If cleanup exists only on the success path, buffers, file handles, connections, permits, or operation contexts can leak. Conversely, if multiple paths clean up without coordination, a resource may be closed or freed twice.

This lesson belongs to the **Asynchronous Execution** chapter of **RUNTIME_FUNDAMENTALS**. "Runtime" here refers to the runtime of programs and software in general, not tied to any single programming language. The principles apply to callbacks, futures/promises, tasks, event loops, worker pools, queues, I/O, and cross-process/service communication; specific primitives depend on the platform.

## 1. Why Are Errors Hard to Propagate Across Asynchronous Boundaries?

In a synchronous call, the caller normally stays on the call stack until the callee returns a result. If the callee fails, the error can be returned directly or propagated up the call layers.

With an asynchronous operation:

1. The caller registers the work.
2. The registering function returns before the work finishes.
3. The caller proceeds to do other work.
4. The work fails at a later point in time.
5. The error must be delivered via a callback, future, completion record, task result, or error channel.

The original call stack may have already unwound. Without an explicit error channel in the runtime, errors can be lost, show up only in logs, or get attributed to the wrong request.

Example:

```text
request_handler():
    submit_async(read_file, callback)
    return SUCCESS

callback(result):
    if result.failed:
        handle_error(result.error)
```

Returning SUCCESS from the registering function only means the operation was accepted. It does not prove the subsequent file read succeeded.

## 2. Distinguishing Registration Errors, Execution Errors, and Completion-Handling Errors

An asynchronous operation can fail at multiple stages:

| Error Category | When Does It Happen? | Examples | Where Typically Handled |
| --- | --- | --- | --- |
| Submit/registration error | Unable to register work | Invalid handle, full queue, insufficient resources | Immediately by caller at submit step |
| Execution error | Work was accepted but fails during execution | Lost connection, read error, device failure | Completion handler/future/task result |
| Completion-dispatch error | Unable to deliver or run handler | Executor shut down, callback queue error | Runtime/executor or fallback error channel |
| Cleanup error | Resource cleanup fails | File/socket close failure, flush failure | Cleanup owner or error aggregator |
| Reporting error | Unable to log/send error to monitoring | Log sink or telemetry backend failure | Error-reporting subsystem |

Do not collapse all of these into a single "async failed" state. Each category has different timing, ownership, and retryability.

### 2.1. Failed Submits May Emit No Completion

If the API indicates submit failed immediately, no operation may have been created and no callback/completion record may ever fire. The caller must handle the error on the spot.

Conversely, if submit succeeds and the operation fails later, the error usually arrives via completion. Do not wait for a failure callback in a case where the API explicitly states registration failed.

## 3. Errors Must Have an Owner

Every error needs a component responsible for deciding what happens next:

- Forward the error to the caller.
- Retry per policy.
- Convert into a handleable business result.
- Record and terminate the operation.
- Mark the request failed.
- Report to monitoring if no caller remains to receive it.

Without a defined owner, errors are easily handled twice or never handled at all.

### 3.1. Error Ownership Across Layers

Consider a request creating three operations:

```text
API request
  -> orchestration task
      -> profile operation
      -> inventory operation
      -> payment operation
```

Each operation can report its own error. The orchestration task owns aggregating results and deciding whether the request succeeds or fails. The API layer owns delivering the final response to the client. Logging/telemetry records by correlation ID, but does not replace error handling.

### 3.2. Handling Errors Does Not Mean Only Logging

Logging makes incidents observable, yet it does not restore valid operation state. If a transaction fails, the application must still decide whether to rollback, retry, return an error, or move to a reconciliation state.

An error that is logged without an owning handler can still cause resource leaks, half-finished state, or hung requests.

## 4. Errors Through Callbacks

A callback receives the outcome when an operation completes. It generally needs to handle both branches:

```text
on_complete(result):
    if result.success:
        process_value(result.value)
    else:
        handle_operation_error(result.error)
```

Never write only the success branch. If a callback fails to check for errors, invalid data may be used or failures silently dropped.

### 4.1. Errors Raised Inside a Callback

Even when the underlying operation succeeds, the callback itself can fail while handling the result:

- Parsing invalid data.
- Writing results to a database fails.
- Invoking the next callback throws an error.
- Cleanup inside the handler fails.

The runtime needs a policy for errors inside callbacks. Depending on the platform, the error may route to an executor, an error hook, the next promise, or be treated as an unhandled failure. Do not assume an error in a callback automatically returns to the original caller.

### 4.2. Nested Callbacks Easily Lose Errors

If callback A registers callback B, and B registers callback C, every boundary needs an error propagation path. If A handles errors only from the first operation without observing B/C failures, the chain can fail with nobody responsible.

Consolidate error handling at clear boundaries rather than letting each callback swallow errors or merely log them.

## 5. Errors Through Futures and Promises

A future represents an unready result whose final outcome can be success or failure. A promise or completion source is the side completing the future.

Model:

```text
future = submit_async_operation()

next = future.then(transform_result)
final = next.then(store_result)

final.catch(handle_error)
```

If any step in the chain fails, the error can propagate down to subsequent futures/continuations per API contract. However, if the caller fails to observe the final future or attach an error handler, the failure may become unobserved/unhandled.

### 5.1. Errors in Continuations

A continuation can:

- Return a new success value.
- Return another future to continue the chain.
- Raise an error.
- Be cancelled or skipped due to cancellation.

The runtime must define which output future receives a continuation's error. Callers should retain and observe the final future representing the entire chain of work.

### 5.2. Avoid Swallowing Errors Unintentionally

A handler might catch an error to recover, yet if it simply logs and returns a default value, upper layers may mistakenly assume the operation succeeded.

If an error is handled and converted to a fallback result, explicitly represent that state—for instance, as a degraded result or fallback data source—rather than pretending the original result arrived.

## 6. Errors Through Tasks, Workers, and Completion Queues

With tasks or worker pools, errors can be stored in task results for the spawner to observe on join/await. If a background task has no waiting caller, the runtime needs a destination for unobserved errors.

With a completion queue:

1. Worker dequeues a completion record.
2. Looks up the corresponding operation ID and state.
3. Inspects the result code.
4. Delivers the error to the operation's owner.
5. Runs cleanup and transitions to terminal state.

If the operation ID no longer exists, the record may be a late completion, a duplicate, or a mapping bug. Do not discard silently; log per policy and still handle any resources attached to the record if an owner exists.

## 7. Errors Through Queues and Message Passing

When a producer sends a message to a consumer, the producer usually does not directly catch exceptions thrown inside the consumer. Errors must be expressed via protocol:

- Consumer sends a success or failure acknowledgement.
- Message is placed into a retry queue.
- Message is routed to a dead-letter queue after max retry attempts.
- Job status is updated for the producer or orchestrator to query.
- An error event is emitted to a monitoring target.

### 7.1. No Shared Call Stack Between Producer and Consumer

The producer may have finished long before the consumer processes the message. Thus "throw error back to caller" is no longer viable. A job/message ID, durable state, and a feedback channel are needed.

### 7.2. Acknowledgements and Retries

If a consumer finishes processing yet its acknowledgement is lost, the broker may redeliver the message. The consumer could run the same work multiple times.

Therefore, error handling and retries must be paired with idempotency or deduplication. Delivery count alone does not indicate whether side effects already occurred.

## 8. Errors Across Process or Service Boundaries

When an operation crosses IPC, RPC, or network boundaries, errors cannot be passed as in-process exceptions. They must be translated into a serializable representation:

- Stable error code.
- Error category (validation, authorization, unavailable, timeout, conflict...).
- Message appropriate for the caller to understand.
- Operation/correlation ID.
- Retryability hints if supported by contract.
- Technical details redacted per security policy.

Do not expose stack traces, secrets, internal paths, or sensitive data directly to external clients. Internal logs may capture greater detail while remaining subject to access control and sensitive-data protections.

### 8.1. Transport Errors vs Application Errors

| Error Type | Examples | Meaning |
| --- | --- | --- |
| Transport error | DNS, connection, TLS, or socket failure | Unclear whether target service received the request |
| Timeout | Caller wait duration expired | Target service may still be processing |
| Protocol error | Malformed response or unsupported version | Parties disagree on contract |
| Application error | Insufficient inventory, locked account | Request reached service, rejected by business logic |
| Remote internal error | Target service hit internal fault | Needs error code/correlation ID for investigation |

In particular, a timeout does not prove the remote operation did not happen. The caller may have lost the response after the service executed side effects.

## 9. Guaranteeing Cleanup with Scopes and Finally

Every resource with a finite lifetime needs an owner responsible for cleanup:

- Buffers and memory regions.
- File handles, sockets, and connections.
- Semaphore permits or locks.
- Temporary files.
- Transactions or sessions.
- Operation contexts and callback registrations.

A basic pattern:

```text
resource = acquire_resource()
try:
    await perform_operation(resource)
finally:
    release_resource(resource)
```

In asynchronous execution, cleanup must run on:

- Success.
- Operation failure.
- Caller cancellation.
- Timeouts.
- Errors thrown in continuations.
- Shutdown requests.

Languages/runtimes may offer `finally`, `defer`, scope guards, RAII, or structured resource management. Regardless of naming, the goal is binding cleanup to ownership lifetime rather than placing it solely at the end of the success path.

### 9.1. Cleanup Must Sit in the Right Scope

If an operation is submitted and the caller returns, buffer cleanup cannot reside solely in the `finally` block of the submit function if the OS still uses the buffer. Ownership must transfer to the operation context/completion handler, cleaning up only once the operation reaches terminal state per API contract.

### 9.2. Async Cleanup

Some resources require asynchronous cleanup—such as flushing and closing a stream, sending a release command to a device, or waiting for workers to exit. In that case, cleanup itself is an operation that can fail and must be awaited/observed.

Do not mark a resource as freed before async cleanup finishes if the system could still access it.

## 10. Cleanup on Cancellation and Timeout

Cancellation commonly creates a race among:

- Normal operation completion.
- Processing of the cancel request.
- Timeout ending the caller's wait.
- Late completions.

A state machine should guarantee only one path transitions the operation to terminal state and claims cleanup authority.

```mermaid
flowchart TD
    A["Operation pending"] --> B{"Which event arrives first?"}
    B -->|Success/error completion| C["Record final result"]
    B -->|Cancel request| D["Request cancel"]
    D --> E{"API confirms status?"}
    E -->|Cancelled| F["Terminal: cancelled"]
    E -->|Completed| C
    E -->|In progress| G["Continue awaiting final result"]
    G --> C
    C --> H["Cleanup exactly once"]
    F --> H
    H --> I["Close handle / return buffer / release permit"]
```

If a timeout only ends the caller's wait, the operation may keep running. In that case, the caller can mark the request expired while the operation owner keeps buffers and context alive until final completion/cancellation.

### 10.1. Cancellation Shielding

Some systems allow shielding a short cleanup section from immediate cancellation. This helps when returning connections, releasing permits, or completing transaction cleanup. However, shielding must not turn cleanup into an unbounded wait; timeouts or shutdown policies still apply.

### 10.2. Never Clean Up Before the Operation Stops Using the Resource

If I/O is still writing into a buffer, freeing the buffer immediately after a cancel request can cause use-after-free. Wait until the API confirms the operation stopped or enforce ownership guarantees ensuring no further access occurs.

## 11. Cleanup Can Also Fail

A primary error occurs during work, and then cleanup raises another error. Examples:

- Transaction fails, and rollback also fails.
- File processing fails, and flush/close also fails.
- Request is cancelled, and returning a connection to the pool fails.
- Operation fails, and writing an audit log also fails.

If a cleanup error overwrites the original error, the most critical diagnostic information can be lost.

### 11.1. Preserve the Primary Error and Record Cleanup Errors

A generally useful policy:

1. Preserve the primary error that caused the operation to fail.
2. Execute all required cleanup steps.
3. Collect cleanup errors separately.
4. Return or log the primary error alongside secondary errors if the structure supports it.
5. Never declare cleanup successful if resources were not actually released.

Example output:

```text
OperationError:
    primary: "database write failed"
    cleanup_errors:
        - "rollback acknowledgement timed out"
        - "temporary file close failed"
```

If the platform does not support multiple errors in one result, keep the primary error as the cause and attach cleanup errors in diagnostic context. Never silently replace the primary error with the last cleanup error.

### 11.2. Cleanup Order

Cleanup should generally proceed in reverse order of acquisition:

- Stop producers/new operations.
- Wait for or cancel active work using the resources.
- Revoke ownership/permits.
- Close dependent resources.
- Free buffers/contexts last.

Exact ordering depends on dependencies. Do not close a handle while a worker might still use it; do not release a permit before the resource is truly returned.

## 12. Retry Is Not Cleanup

Retrying creates a new execution attempt. It does not automatically resolve the state of the previous attempt.

Before retrying, verify:

- Did the previous attempt fail before or after side effects occurred?
- Is retrying safe?
- Were resources from the previous attempt cleaned up?
- Is the old operation still running, or could a late completion arrive?
- Is an idempotency key or deduplication token needed?
- Does enough deadline remain for the next attempt?

### 12.1. Idempotency

An idempotent operation can be executed repeatedly while leaving the final business state equivalent to executing it once per contract.

For instance, "set order status to CONFIRMED" can be idempotent if version checks and side effects are controlled. "Debit account by 100 units" is not naturally idempotent if each call deducts again.

For non-idempotent operations, idempotency keys, transactions, deduplication, or reconciliation mechanisms are needed to prevent duplicate side effects.

### 12.2. Backoff and Retry Budgets

Uncontrolled retries can worsen an already degraded service. Configure:

- Maximum attempt count.
- Exponential backoff or controlled retry schedule.
- Jitter to prevent synchronized client retries.
- Overall request deadline.
- Classification of retryable vs non-retryable errors.
- Circuit breakers or backpressure if downstream is overloaded.

Retries should begin only after the prior attempt's state is understood and its resources are safely handled.

## 13. Structured Concurrency and Aggregating Task-Group Errors

A request may launch multiple child tasks. If the parent task exits while child tasks keep running unmanaged, they may continue using buffers, mutating data, or raising errors after the request has disappeared.

**Structured concurrency** organizes task lifetimes by parent-child scopes:

- Parent task creates a group of child tasks.
- Parent task is responsible for awaiting group completion or requesting cancellation.
- Child task errors propagate to the group's scope/owner.
- The scope completes only when child tasks reach terminal states per contract.

### 13.1. Group Error Policies

A task group may use policies such as:

- **Fail-fast:** if one task fails, request cancellation of remaining tasks and await their cleanup.
- **Collect-all:** wait for all tasks to finish, then return the collection of results and errors.
- **Best-effort:** continue with remaining tasks, aggregating secondary errors per business rules.
- **Quorum/threshold:** require only a fixed number of valid results; remaining tasks may be cancelled or allowed to finish per policy.

No single policy fits every request. Querying three replicas might use first-success; a transaction requiring all three steps may need fail-fast and rollback.

### 13.2. Cancelling Child Tasks Still Requires Waiting for Cleanup

Requesting cancellation on a child task does not mean the task has stopped. The parent task must know when child tasks truly finish before freeing shared context.

## 14. Guaranteeing Cleanup During Shutdown

Service or runtime shutdown requires an ordered sequence:

1. Stop accepting new operations.
2. Stop submitting new background work.
3. Mark shutdown state and wake waiting workers.
4. Let running operations finish within a grace period or request cancellation.
5. Collect completions and handle final errors.
6. Run resource cleanup according to dependencies.
7. Log operations unable to finish before the shutdown deadline.
8. Close executors, queues, handles, and background resources.

Closing completion queues or executors too early can leave cleanup callbacks with nowhere to run. Waiting indefinitely for every operation can hang shutdown. Deadlines, drain policies, and error reporting for unfinished work are required.

## 15. Example: Asynchronous Order-Processing Pipeline

A pipeline has steps:

1. Receive request and create operation context.
2. Read customer info.
3. Check inventory.
4. Record payment.
5. Update order and emit event.

Each step may run against another service and complete asynchronously.

### 15.1. Mid-Pipeline Failure

If inventory check fails:

- The orchestrator receives a completion error.
- Does not proceed to the payment step.
- Closes handles or buffers no longer needed.
- Marks the request failed with correlation ID.
- If a temporary inventory reservation occurred, invokes release/rollback per protocol.

### 15.2. Failure After Side Effects

If payment was accepted yet the response was lost:

- The caller cannot conclude payment did not happen simply because of a timeout.
- Do not blindly retry a new charge command with a different operation ID.
- Query status by idempotency key or payment reference.
- Reconcile the outcome before continuing or rolling back per business rules.

### 15.3. Cleanup

The operation context holds the correlation ID, step states, and required resources. Cleanup runs only after child operations reach terminal states or ownership transfers safely. Cleanup errors are recorded alongside the primary error rather than hiding the root cause.

```mermaid
flowchart TD
    A["Receive request / create context"] --> B["Submit read profile"]
    B --> C{"Completion succeeded?"}
    C -->|No| X["Record primary error"]
    C -->|Yes| D["Submit check inventory"]
    D --> E{"Completion succeeded?"}
    E -->|No| X
    E -->|Yes| F["Submit payment"]
    F --> G{"Payment outcome?"}
    G -->|Success| H["Update order / emit event"]
    G -->|Uncertain due to timeout| I["Reconcile via idempotency key"]
    G -->|Confirmed failure| X
    I --> H
    H --> J["Complete request"]
    X --> K["Cleanup/rollback per state"]
    J --> L["Release context and resources"]
    K --> M["Record cleanup errors if any"]
    M --> L
```

## 16. Measurement and Diagnostics

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Submit failure count | Errors occurring immediately at registration |
| Execution failure count | Operations failing after acceptance |
| Unhandled/unobserved error count | Errors lacking an observing or handling owner |
| Cleanup failure count | Number of failed cleanups |
| Cleanup duration | Time spent cleaning up resources |
| Pending operation count | Operations not yet terminal |
| Late completion count | Completions arriving after timeout/cancel/request terminal |
| Duplicate terminal handling | Number of times an operation underwent terminal/cleanup handling more than once |
| Retry count and outcome | Retry counts and final outcomes |
| Resource in-flight count | Buffers, connections, permits, or handles currently held |
| Orphan operation count | Operations lacking a clear request owner |
| Error propagation latency | Time from when an error occurs until the owner receives it |

### 16.1. Symptoms and Possible Causes

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Request reports success while background op fails | Confusing submit success with completion success | Check error channels and terminal state |
| Errors never reach caller | Callback/future/task error not observed | Locate unhandled errors and chain owner |
| Buffers/connections grow after failures | Cleanup skipped or operations not terminal | Track resource ownership and late completions |
| Resource closed twice | Cancel path and completion path both clean up | Atomic state transitions and cleanup gate |
| Original error lost | Cleanup exception overwrites operation error | Error aggregation and cause chains |
| Retries duplicate transactions | Timeout after side effect, missing idempotency | Reconcile by operation/idempotency key |
| Shutdown hangs | Child tasks or async cleanup unfinished | Pending tasks, grace periods, and executor lifecycle |
| Completion arrives but request missing | Mapping removed too early or ID reused | Generation/version, orphan records, and correlation |

### 16.2. Investigation Workflow

1. Log operation ID and correlation ID at submit time.
2. Separate submit errors from execution/completion errors.
3. Identify the owner responsible for handling each error.
4. Track operation states and every transition to terminal.
5. Inspect which resources are acquired, who owns them, and cleanup conditions.
6. Verify whether cancellation/timeout actually stops the operation.
7. Check whether cleanup errors overwrite the primary error.
8. Cross-check retries against side effects and idempotency.
9. Measure pending operations, late completions, and in-flight resources.
10. Test with failure injection at every step, including during cleanup and shutdown.

## 17. Design Principles

- **Every error has an owner:** define where errors are received, decided, and terminated.
- **Separate submit errors from completion errors:** do not wait mistakenly for callbacks.
- **Do not swallow errors:** if recovering, represent the fallback result explicitly; otherwise propagate.
- **Bind cleanup to ownership:** only the current owner is responsible for releasing resources.
- **Clean up exactly once:** use state machines/gates to coordinate cancel and completion.
- **Preserve the primary error:** collect cleanup errors separately without overwriting the root cause.
- **Maintain lifetime until terminal:** buffers, handles, and contexts must remain valid while still in use.
- **Retry conditionally:** verify side effects, idempotency, deadlines, and retry budgets.
- **Manage task groups:** parent tasks must handle child errors and await child exit before freeing shared contexts.
- **Shutdown with draining and deadlines:** do not close executors before necessary completions/cleanups finish.

## 18. Common Misconceptions

**"If submit returns success, the work succeeded."** Incorrect. Submit usually only confirms registration/acceptance per API contract.

**"Exceptions in callbacks automatically return to the original caller."** Not necessarily. The original call stack may have ended; errors must travel via callbacks/futures/task error channels.

**"Logging counts as handling an error."** Incorrect. State updates, cleanup, retries, or returning results to the owner are still required.

**"Timeout means the operation stopped."** Incorrect. The caller may have timed out while the background operation continues.

**"Calling cancel lets you free the buffer right away."** Incorrect. Confirm the operation is no longer accessing the buffer.

**"Cleanup cannot fail."** Incorrect. Closing, flushing, rolling back, or releasing resources can also raise errors.

**"Cleanup errors can replace the original error."** Avoid this. Keep the primary error and record cleanup errors separately so the root cause is not lost.

**"Retries solve all transient failures."** Incorrect. If side effects already occurred, non-idempotent retries can execute work twice.

**"When the parent task ends, child tasks stop automatically."** Not by default. Structured lifecycles, cancellation, and awaiting child cleanup are required.

## 19. Self-Check

**Question 1.** Submitting an operation returns success, yet completion later reports an error. Which category is this error?

**Answer:** Execution/completion error. The caller must receive and handle it through the operation's error channel.

**Question 2.** Why might an exception inside a callback not return to the caller that registered the callback?

**Answer:** The callback may run after the original call stack has unwound or on a different executor/thread. Errors must propagate through dedicated callback/future/task mechanisms.

**Question 3.** The caller times out while I/O is still running. Can the buffer be freed immediately?

**Answer:** No. The buffer must stay valid until the operation finishes or cancellation is confirmed per API contract.

**Question 4.** An operation fails and rollback also fails. Which error should be reported?

**Answer:** Keep the operation error as the primary error and record the rollback failure as a cleanup/secondary error so the root cause is preserved.

**Question 5.** Why must cleanup be guaranteed to execute exactly once?

**Answer:** Cancellation and completion can race. If both close a handle or release a permit, resources can be double-freed; if neither cleans up, resources leak.

**Question 6.** Does an RPC timeout prove the target service did not execute side effects?

**Answer:** No. The response may have been lost after the service performed the operation. Reconcile using an idempotency key or operation status before retrying.

**Question 7.** Why must a parent task wait for child tasks to finish cleanup before freeing shared context?

**Answer:** Child tasks may still reference buffers or context. Freeing early can cause use-after-free or lose completion data.

**Summary:** Across asynchronous boundaries, errors do not automatically follow the original call stack; they must travel via callbacks, futures, task results, completion queues, or error channels. Every error needs an owner, and every resource needs a cleanup owner. Separate submit errors from execution errors, keep buffers/contexts alive until terminal state, coordinate cancellation and completion for exactly-once cleanup, preserve primary errors when cleanup fails, and retry only when side effects can be handled safely. These principles apply to runtimes of programs and software in general, independent of programming language.
