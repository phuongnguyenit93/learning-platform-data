# Detecting Errors at the Source and Propagating Errors Across Layers

## 1. Why Should Errors Be Detected Close to Their Origin?

When an operation fails, the component directly executing it usually knows best what happened: file not found, socket reset, insufficient buffer, permission denied, malformed data, or unresponsive device. If this information is discarded or passed upward merely as a generic message like "operation failed", upper layers struggle to decide whether to retry, fall back, ask the user to fix the input, or stop work.

Conversely, low-level layers usually do not understand the business semantics of the operation. A database timeout error might mean the request needs a retry, needs to return a temporary status, or has an uncertain transaction outcome. This decision requires the calling layer's context.

This lesson belongs to the **Error Handling and Recovery** chapter of **RUNTIME_FUNDAMENTALS** — exploring runtimes independently of any programming language. Runtime here refers to the runtime of **programs and software in general**, not tied to any single programming language. These principles apply to multi-layered systems, native runtimes, virtual machines, libraries, APIs, workers, processes, and distributed services.

**Key takeaway:** detect and describe errors as close to their origin as possible; propagate errors across boundaries with the necessary cause and context; handle or translate error types only at the layer that has enough information to make the right decision.

## 2. Three Distinct Activities: Detection, Propagation, and Handling

Three activities are often conflated into one:

- **Detection:** recognizing that an operation cannot complete per contract, an invariant has been violated, or an abnormal condition has occurred.
- **Propagation:** passing error information to the next responsible component without losing critical cause details.
- **Handling:** deciding to recover, retry, fall back, roll back, reject the request, record the incident, or terminate work.

A component may detect an error yet lack sufficient context to handle it. For example, a file-reading layer knows the OS returned permission denied, but only the business layer knows whether a default file can be used or the request must be rejected.

### Assignment Principles

| Activity | Typically Appropriate Location |
| --- | --- |
| Detecting technical errors | Component directly executing the operation |
| Enriching context | Layers along the error propagation path |
| Translating errors to an appropriate abstraction/domain | Boundaries between layers or modules |
| Deciding retry/fallback/rollback | Layer understanding semantics and side effects |
| Returning errors externally | API, UI, process, or protocol boundaries |

Not every error needs to travel to the topmost layer. If a layer can safely recover and fulfill its contract, it can handle the error locally.

## 3. Errors Must Be Detected Where Evidence Exists

The point of origin usually holds concrete evidence:

- Return values from system calls or I/O APIs.
- Error codes from drivers, filesystems, databases, or network stacks.
- Format or checksum verification results.
- Invariant violations in data structures.
- Timeouts of specific operations.
- Task cancellation or loss of resources.

The directly executing component should inspect results per contract. Never assume an operation succeeded merely because no exception was raised, and never interpret a generic error code as a specific cause when the API provides no evidence for it.

### File Reading Example

~~~text
read_file(path):
    result = operating_system_read(path)

    if result indicates permission denied:
        return a permission error with path context

    if result indicates file not found:
        return a not-found error with path context

    if result indicates partial data:
        continue or return partial-result status according to API contract

    return data
~~~

This is pseudocode. The goal is to distinguish outcomes per the API contract rather than collapsing all situations into a single generic error.

## 4. Distinguishing Technical Errors from Business Errors

A failed technical operation can be translated into a business error appropriate for the calling layer.

Examples:

| Low-Level Error | Possible Meaning at Business Layer |
| --- | --- |
| File does not exist | Document has not been uploaded or configuration has not been created |
| Permission denied | User lacks permission to perform the operation |
| Database timeout | Service temporarily unable to confirm state |
| Unique constraint violation | Resource already exists or request was submitted twice |
| Connection reset | Dependency could not complete communication |
| Invalid byte sequence | Input data violates expected format |

Business errors should not merely be arbitrary renamings of technical errors. The translating layer must understand the operation being executed and determine the appropriate interpretation. If sufficient information is lacking, keep the technical cause intact and propagate it upward for a higher layer to decide.

## 5. Propagating Errors Across Layers

A layered system typically follows a call flow like this:

~~~text
Presentation / API
        |
        v
Application service
        |
        v
Domain logic
        |
        v
Repository / infrastructure
        |
        v
Operating system / device / remote service
~~~

If an operation in a lower layer fails, error information can travel back up through the layers. Each layer can:

1. Pass the error through unchanged if it still fits the layer's contract.
2. Add context identifying the operation and related entities.
3. Translate the technical error into an error type at the current abstraction while preserving the cause.
4. Handle it if a safe recovery path exists.
5. Propagate it onward if lacking authority or context to decide.

### Example

A repository reads a record from a database and encounters a timeout. The application service knows whether this request can be retried. The API boundary knows which status code to return and what content is safe to show the client.

Each layer contributes its own context; no layer needs to pretend to know every detail of the entire system.

## 6. Preserving the Root Cause (Error Cause)

When translating an error to another abstraction, preserve a link to the original cause if the error mechanism supports it.

Example:

~~~text
DatabaseTimeout
    caused by SocketReadTimeout
        caused by NetworkOperationTimeout
~~~

An error at the application layer might carry a type like `ServiceUnavailable`, yet it should retain `DatabaseTimeout` or the underlying I/O error as its cause for diagnostics.

### Why Is a Cause Chain Needed?

- Helps pinpoint the original technical cause.
- Distinguishes application bugs from dependency failures.
- Supports logging, tracing, and incident analysis.
- Prevents losing original error codes during abstraction translation.
- Enables tools to display the error chain rather than just the final message.

If the runtime lacks built-in cause chain support, the original cause can be stored in a context field or a typed error structure.

## 7. Enriching Context During Propagation

An error with a technical code but lacking context is often hard to investigate. Upper layers can add:

- Operation name: load configuration, create order, send message.
- Related resource: file, database table, endpoint, or device.
- Request/job/transaction ID.
- Tenant or business scope if permitted to log.
- Processing stage and dependency.
- Deadline, retry count, or cancellation status.

Example:

~~~text
Low-level cause:
    connection reset

Context added by repository:
    operation = load_customer_profile
    dependency = customer_store

Context added by application service:
    operation = prepare_checkout
    request_id = ...
~~~

Add only genuinely useful information. Do not place passwords, tokens, personal data, or sensitive content into error messages/logs without proper protection mechanisms.

## 8. Do Not Lose Errors During Abstraction Translation

An error can be translated from a technical type to a domain/application type:

~~~text
catch low_level_error:
    raise service_unavailable
~~~

This example is incomplete if it drops the cause. Conceptually better:

~~~text
catch low_level_error:
    raise service_unavailable(
        context = operation_context,
        cause = low_level_error
    )
~~~

Field names and syntax depend on the runtime. What matters is that the new error preserves the causal relationship and enriches context rather than obscuring the original evidence.

### When Should You Avoid Translating Error Types?

- The error already matches the caller's abstraction.
- The caller needs to distinguish specific error codes to handle them.
- Translation loses critical information.
- Context is not yet sufficient to determine a business error.

Translate types only when doing so clarifies the layer's contract.

## 9. A Layer's Error Contract

A module or API should define:

- Which kinds of errors can occur.
- Which errors are returned directly vs. propagated.
- Which cases can be retried.
- Whether the outcome can be in an unknown state.
- Which resources are cleaned up before returning an error.
- What the caller must do upon receiving each error type.

Example repository contract:

| Result Type | Meaning | Caller Responsibility |
| --- | --- | --- |
| Found | Record found | Continue processing |
| NotFound | No record exists | Handle missing-data case |
| Unavailable | Dependency temporarily unavailable | Decide retry/fallback |
| InvalidData | Stored data violates schema | Stop or route to error-handling flow |
| Cancelled | Work was canceled | Stop continuing and clean up |

Contracts should distinguish "no data exists" from "unable to read data". Not finding a record can be a valid outcome, whereas a database timeout is an execution error.

## 10. Error as a Result or an Exception?

Runtimes and libraries can represent errors in multiple ways:

| Mechanism | Propagation Style |
| --- | --- |
| **Error return/status code** | Function returns a code or result structure containing success/error |
| **Exception** | Error is thrown and propagates down the call stack to a handler |
| **Result type** | Value holding a success or failure branch |
| **Callback error channel** | Callback receives both result and error, or has a separate error callback |
| **Future/promise/task** | Error is stored in the completion object and observed upon await/get |
| **Process exit status** | Process exits with a status code; details may live in logs or IPC |
| **Protocol error response** | Error is encoded into a response/message across network boundaries |

No single representation fits every runtime. Use one consistently within each API and ensure callers have a way to observe errors.

## 11. When Should Exceptions Be Used?

Exceptions generally suit errors that interrupt normal control flow and need handling at a higher boundary. For example, reading mandatory configuration fails and the application cannot continue starting up.

Do not use exceptions as ordinary control flow for predictable cases such as "not found" if it is a common outcome that the API can represent clearly with `Result`/`NotFound`.

### Principles

- Use exceptions according to the runtime/library contract.
- Do not swallow exceptions without a recovery plan.
- Do not catch too broadly and continue with an undefined state.
- Preserve causes when translating exceptions.
- Clean up resources on every exit path.

## 12. Do Not Swallow Errors (Error Swallowing)

**Error swallowing** is catching or observing an error without handling it, propagating it, or recording it in an observable way.

Example:

~~~text
try:
    save_important_record()
catch any_error:
    continue_as_if_saved()
~~~

If the save operation fails yet the program continues as though it succeeded, downstream layers may make wrong decisions.

### When Can an Error Be Ignored?

Ignore an error only when:

- The error is proven not to affect correctness.
- A clear fallback exists.
- State remains safe.
- Ignoring it is recorded if needed for operations/investigation.

For instance, failure to delete a cache entry may be ignored if the cache is regenerable and the primary data was saved successfully. The same policy cannot be applied to failures writing primary data.

## 13. Catch and Rethrow: When Is It Useful?

A layer may catch an error to add context before forwarding it:

~~~text
try:
    load_configuration()
catch error:
    add_context(error, "loading service configuration")
    rethrow_preserving_cause(error)
~~~

Catching and rethrowing is useful when the layer adds information explaining which operation failed. If it merely catches and rethrows verbatim without adding context, recovering, or clarifying the contract, the catch block may be unnecessary.

### Avoid Replacing with a Generic Error

Do not convert every error into a generic `InternalError` if callers need to distinguish timeouts, permission denials, invalid inputs, or cancellations. Even if internal details must be hidden at a public API, preserve the internal cause and error category.

## 14. Handle Only at the Layer With Sufficient Context

A layer should handle an error when it can make the right decision and fulfill its contract.

Examples:

- A cache layer can handle a cache miss by reading from the primary source.
- A repository layer can retry a transient connection error if the read is safe and policy permits.
- An application service can use default data when a non-critical auxiliary dependency fails.
- An API boundary can translate domain errors into appropriate responses.
- A process supervisor can restart a worker when the worker terminates abnormally.

If a layer cannot recover, it should propagate the error to a caller with better context. Do not retry or fall back merely to avoid returning an error.

## 15. Retries Must Be Based on Error Type and Operation Safety

Not every error can be retried:

| Error Type | Retry? | Reason |
| --- | --- | --- |
| Temporary network failure | Possibly | If operation and protocol allow |
| Timeout with unknown outcome | With caution | Side effects may have already occurred |
| Permission denied | Usually not | Permissions or configuration must be fixed |
| Invalid input | No | Retrying with the same data will not eliminate the error |
| Resource temporarily unavailable | Possibly | Requires backoff and limits |
| Device permanently failed | Not via the same path | Requires failover or intervention |
| Cancelled | Usually do not auto-retry | Caller requested to stop |

### Retry Rules

- Retry only recoverable errors.
- Check whether the operation is idempotent.
- Set a deadline and maximum retry count.
- Use exponential backoff and jitter where appropriate.
- Avoid retrying simultaneously across multiple layers if it multiplies load.
- Record retry attempts and causes.

Lower layers usually know the error code; higher layers know whether the operation can be safely repeated.

## 16. Timeouts and Unknown Outcomes

A timeout does not always mean the operation was not executed.

For example, a client sends a command to create a transaction to a server. The server may commit the transaction, yet the response is lost. The client exceeds its wait time and receives a timeout, leaving the business state **unknown from the client's perspective**.

In this case:

- Do not assert that the transaction failed.
- Do not retry blindly if doing so could create duplicate side effects.
- Use a transaction ID/idempotency key to query or deduplicate.
- If necessary, call a status-check API before retrying.

Errors must carry enough information for the handling layer to know whether the operation definitively failed or has an unknown outcome.

## 17. Cleanup When Errors Occur

Errors can occur after some resources have been allocated or state has changed. When propagating an error upward, the originating layer must ensure its resources are handled properly:

- Release locks.
- Close files/sockets/handles if no longer used.
- Return connections to the pool or discard broken connections.
- Cancel timers/subscriptions/callbacks.
- Free buffers once I/O is no longer using them.
- Roll back transactions or mark state as needing recovery.

### Cleanup Before Propagating Errors

~~~text
resource = acquire_resource()
try:
    perform_operation(resource)
catch error:
    cleanup(resource)
    rethrow_preserving_cause(error)
finally:
    release_remaining_local_state()
~~~

Pseudocode illustrates the idea only. Avoid double cleanup if `catch` and `finally` both manage the same resource. Clearly define ownership and released state.

### Exception Safety and Invariants

If an error occurs mid-way through multi-step updates, releasing locks alone is not enough. State must be rolled back, completed transactionally, or marked invalid to prevent other layers from using it as normal data.

## 18. Propagating Errors in Asynchronous Execution

In synchronous operations, errors typically travel via return values or the call stack. In asynchronous operations, errors may appear after the initiating function has already returned:

- Callbacks receive an error/completion.
- Futures or promises store a failure state.
- Tasks become rejected or faulted.
- Event loops dispatch an error event.
- Completion queues return an error status.

### Errors Must Be Observed

If a caller launches a task and drops its reference without a supervisor or error handler, the error may go unhandled. Define who owns the task and who is responsible for observing completion.

Example:

~~~text
task = start_async_operation()

try:
    result = await task
catch error:
    handle_or_propagate(error)
~~~

If a task is detached, a centralized mechanism is needed to record and handle errors; never assume the runtime automatically routes all async errors back to the original caller.

## 19. Errors in Threads and Workers

An error occurring in a thread/worker does not automatically propagate onto the call stack of the thread that created it.

Common propagation mechanisms:

- Futures/tasks holding the worker's result or exception.
- Join/result APIs returning termination status.
- Messages sent back to a coordinator.
- Supervisors monitoring worker failures.
- Shared error state protected by synchronization.

### Parent-Child Tasks

If a parent task spawns child tasks, specify:

- Does the parent task wait for all child tasks?
- If one child fails, are remaining siblings canceled?
- Which error takes priority if multiple tasks fail concurrently?
- Are partial results used?
- Who performs cleanup and logging?

Structured concurrency or task groups help manage these relationships. If child tasks run detached, ownership and error reporting must be designed explicitly.

## 20. Errors Across Process Boundaries

In-memory exceptions or error objects cannot implicitly transfer intact to another process. When processes communicate via IPC, pipes, queues, or RPC, errors must be represented as data:

- Stable error code.
- Error category.
- Safe message for the caller.
- Retryability or retry-after if allowed by the contract.
- Request/correlation ID.
- Internal cause details kept in server-side logs.

The receiving process must understand the message schema/version. Never arbitrarily serialize stack traces or internal objects as a public contract.

### Process Crash vs. Application Error

If a process dies before sending an error response, the caller may see only a closed pipe, connection reset, or exit status. It cannot know for sure whether the last operation executed. Use transaction IDs, durable logs, or status-query mechanisms when side effects are critical.

## 21. Errors Across Network/API Boundaries

When errors are returned over HTTP, RPC, or message brokers, the system must translate internal errors into a protocol contract:

- Stable error codes independent of internal exception names.
- Distinguishing client errors, server errors, dependency errors, and transient errors.
- Descriptions sufficient for caller action without exposing stack traces, queries, sensitive paths, or secrets.
- Correlation IDs linking to server-side logs/traces.
- Providing retry-after or retryability only when semantics are reliable.

### Mapping Examples

| Internal Error | Potential Response/Protocol Mapping |
| --- | --- |
| Invalid input | Client error with specific field/code |
| Not found | Resource-not-found response |
| Permission denied | Authorization/forbidden response |
| Dependency unavailable | Service-unavailable or retryable error |
| Internal invariant violation | Internal error with correlation ID |
| Request cancelled | Cancellation status if protocol supports it |

Specific status codes depend on the protocol. Do not map every exception to the exact same response when callers must take different actions.

## 22. Error Boundaries and External Translation Points

An **error boundary** is the boundary where errors are converted into a form suitable for callers outside a component.

Examples:

- UI boundaries convert errors into user-understandable notifications.
- HTTP boundaries convert domain/application errors into responses.
- Worker boundaries record task failures and update job state.
- Process boundaries convert errors into exit codes or IPC messages.
- Plugin boundaries convert internal errors into contracts understood by the host.

Boundaries must:

1. Record error type and correlation context.
2. Avoid exposing unsafe internal data.
3. Convert into appropriate statuses/responses.
4. Ensure resources have been cleaned up.
5. Never report success if the operation is incomplete.

Do not place all recovery logic in a single global handler. Global handlers suit recording unhandled errors, returning final responses, or safely shutting down; they typically lack the context to retry a specific operation.

## 23. Logging: Log Once Where Context Is Appropriate

If every layer logs the same error before rethrowing, one incident can produce duplicate logs, hindering root-cause search and inflating storage costs.

One way to organize this:

- The originating layer preserves error codes and causes.
- Intermediate layers enrich context as needed without necessarily logging at every hop.
- The layer deciding handling logs the recovery outcome or failure decision.
- Error boundaries record the final error if unhandled above.

### Useful Log Contents

- Error code/category.
- Operation and dependency.
- Request/job/transaction ID.
- Cause chain.
- Retry attempt and deadline.
- Cleanup/rollback outcome.
- Side effect state: definitely not executed, committed, or unknown.

Do not log secrets, tokens, passwords, or sensitive payloads. Stack traces belong in internal observability systems with proper access control, never sent verbatim to clients.

## 24. Metrics and Tracing for Error Propagation Paths

In addition to logs, measure:

| Metric/Trace | Question Answered |
| --- | --- |
| Error rate by code/category | Which error type is rising? |
| Error rate by dependency | Which external component is failing? |
| Retry count/success rate | Are retries aiding recovery? |
| Timeout rate | Which workloads are exceeding deadlines? |
| Unhandled async error count | Are tasks failing unobserved? |
| Worker/process restart count | Which components frequently exit abnormally? |
| Rollback/compensation count | How many operations require recovery? |
| Trace error span | At which step in the request did the error occur? |
| Error propagation depth | How many layers did the error traverse before being handled? |

Distributed tracing links requests across layers and processes using trace IDs/span IDs. Preserve correlation context when crossing queues or async tasks.

## 25. Distinguishing Errors, Cancellations, and Normal Business Outcomes

Not every unexpected outcome is a runtime error:

| Outcome | Example | Appropriate Representation |
| --- | --- | --- |
| Success | Record found | Success |
| Normal outcome with no data | Optional profile not found | NotFound/Empty result per contract |
| Input error | Invalid data | Validation error |
| Execution error | Disk I/O failure | Operational error |
| Dependency failure | Database unavailable | Dependency error |
| Cancellation | Caller requested stop | Cancelled state, not necessarily a failure |
| Deadline exceeded | Processing time exhausted | Timeout/deadline error |
| Invariant violation | Inconsistent queue metadata | Internal consistency failure |

Treating cancellation as a normal server error can cause incorrect log severity or trigger retries on work the caller stopped. Treating `NotFound` as an infrastructure error can cause futile retries.

## 26. Multiple Concurrent Errors (Aggregate Errors)

A composite operation may execute multiple sub-tasks. Multiple sub-tasks can fail simultaneously:

- Profile read failed.
- Order history read timed out.
- Shipping status check denied permission.

Returning only the first error can lose information about the others. Depending on the contract, you can:

- Stop immediately when one error renders remaining steps pointless.
- Wait for all and return a list of errors.
- Return partial results alongside a list of failed parts.
- Pick a primary error and retain secondary errors in cause/metadata.

### Identifying the Primary Error

Do not arbitrarily treat the first error by completion order as the most important. Prioritize errors that prevent the request from continuing, fatal errors, or errors from mandatory dependencies.

## 27. Recovery and Fallbacks Must Preserve Invariants

When handling errors, the goal is not merely keeping the program running. Post-recovery state must be valid:

- If a write partially fails, roll back or mark data incomplete.
- If a worker dies, leases/job state must be reclaimed or moved to retry.
- If a connection drops, do not reuse stale sockets.
- On a cache miss, read from the primary source and publish only valid data.
- If a dependency is unavailable, fallbacks must satisfy acceptable business consistency levels.

A fallback may preserve availability at the cost of stale data or reduced functionality. Expose that status to the caller if it affects decisions.

## 28. Error Handling and Circuit Breakers

Circuit breakers can prevent a system from continuing to call a persistently failing dependency. However, they must rely on error classification:

- Timeouts, connection resets, or temporary server errors can contribute to opening the breaker.
- Individual invalid-input request errors generally should not trip the breaker.
- Permission/configuration errors may require alerting and config fixes rather than retries.
- Caller cancellations are not necessarily dependency failures.

Counting all errors equally allows bad user requests to falsely mark a dependency unhealthy. The layer with dependency context should decide which errors contribute to health state.

## 29. Comprehensive Example: Payment Processing

A payment request passes through an API, application service, payment adapter, and network client:

1. The API validates request structure.
2. The application service validates order state and generates a transaction ID.
3. The payment adapter calls the payment provider.
4. The network client sends the request and awaits a response.
5. The provider may commit the payment while the response is lost.

### Context-Aware Error Propagation

- The network client detects the timeout and preserves timeout details.
- The payment adapter translates it into `PaymentOutcomeUnknown` because it does not know whether the provider processed it.
- The application service uses the transaction ID to query status or retries with an idempotency key.
- The API boundary returns an appropriate status with a lookup code; it does not claim payment failed while the outcome is uncertain.

### Mistakes to Avoid

- Immediately turning the timeout into `PaymentFailed`.
- Retrying with a new transaction ID, creating a second transaction.
- Swallowing the error and reporting success.
- Logging payloads containing sensitive payment details.
- Failing to clean up connections or request context after cancellation.

This example shows technical errors should be detected where evidence exists, while interpretation and recovery require business context.

## 30. Error Propagation Design Process

1. **Enumerate failure modes:** API, I/O, validation, timeout, cancellation, resource exhaustion, invariant violation.
2. **Identify detection points:** which component holds direct evidence?
3. **Define error contracts:** codes, categories, context, cause, and outcome states.
4. **Trace propagation paths:** which layers, tasks, threads, processes, or protocols do errors cross?
5. **Select abstraction boundaries:** which layers translate technical errors into business errors?
6. **Assign handling ownership:** which layers can retry, fall back, roll back, or return errors?
7. **Preserve causes and context:** do not drop root causes when wrapping/translating.
8. **Design cleanup:** how are locks, handles, buffers, transactions, and tasks released/recovered?
9. **Handle asynchrony:** who observes future/task/callback failures?
10. **Handle external boundaries:** map safely to responses/exit statuses/IPC messages.
11. **Design observability:** logs, metrics, traces, and correlation IDs.
12. **Test failure paths:** errors before, during, and after side effects; timeouts; cancellations; process crashes; concurrent failures.

## 31. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Lower layers must handle every error they detect." | Lower layers hold technical evidence; higher layers often hold the context needed to decide recovery. |
| "Passing an error message string is enough." | Error types/codes, causes, and context are needed for callers to decide. |
| "Converting technical errors to a generic error is enough." | Abstraction translation must preserve causes and avoid losing key classifications. |
| "Catching an exception and continuing means handling the error." | Continuing while state is unrecovered can mask and spread errors. |
| "Every layer should log errors." | Duplicate logs add noise; log at layers with appropriate context and ownership. |
| "Retry all transient-looking errors." | Consider idempotency, side effects, deadlines, and unknown outcomes. |
| "Timeout means the operation did not happen." | The operation may have committed while the response was lost. |
| "A failing child task automatically fails the parent." | Explicit await, task groups, futures, or supervisors are needed to propagate errors. |
| "Exceptions transfer intact across processes/networks." | Across boundaries, serialize into protocol error contracts. |
| "Cancellation is a server error." | Cancellation is usually a distinct control signal requiring separate semantics. |
| "A global handler can decide every recovery strategy." | Global handlers usually lack context to retry or roll back specific operations. |
| "Returning the most detailed internal error to clients is best." | Internal details can be sensitive; clients need stable codes and correlation IDs. |

## 32. Self-Check

**Question 1.** Why is the component directly executing an operation usually best suited to detect technical errors?

**Question 2.** Why is the point of error detection not necessarily where retry decisions should be made?

**Question 3.** When translating `DatabaseTimeout` to `ServiceUnavailable`, why preserve the cause?

**Question 4.** When should a layer catch an error and propagate it onward?

**Question 5.** Why should the same error not be logged at every layer along the propagation path?

**Question 6.** An async task is created but never awaited or supervised. What are the risks?

**Question 7.** Can exceptions be propagated directly across process boundaries? Why or why not?

**Question 8.** A client times out calling a payment operation. Why might the outcome be unknown?

**Question 9.** Why should cancellation be distinguished from operational failure?

**Question 10.** What details should a public error boundary return vs. keep internal?

### Answer Hints

1. Because that component directly observes API outcomes, error codes, device status, or violated invariants.
2. Because retries depend on business semantics, idempotency, side effects, deadlines, and load policies that lower layers may not know.
3. To preserve the technical root cause, supporting tracing and diagnosis instead of leaving only a generic label.
4. When it needs to enrich context, translate abstractions per contract, or clean up before propagating upward; never catch just to swallow errors.
5. Because it generates duplicate logs, increases noise, and obscures where the error was handled; log where appropriate context/ownership resides.
6. Errors may go unobserved, tasks may continue after the caller finishes, and resources may leak without cleanup.
7. **Not implicitly.** Exceptions are in-process objects/control flow; IPC/RPC must encode errors as data per protocol contracts.
8. The server may have committed the payment while the response was lost or delayed; the client cannot verify whether side effects occurred.
9. Cancellation is a request to stop work, not necessarily a dependency fault; retrying or logging it as failure violates semantics.
10. Public boundaries return stable error codes, safe messages, and correlation IDs; keep stack traces, detailed causes, queries, and sensitive data in controlled internal observability.

## 33. Key Takeaways

When designing multi-layer error handling, ask:

1. **Who holds direct evidence?** At which API, device, library, or invariant is the error detected?
2. **Which layer understands the meaning?** Which layer knows whether to retry, fall back, roll back, or stop?
3. **What information must be preserved?** Error codes/types, cause chains, context, request IDs, and side-effect states.
4. **Which boundaries does the error cross?** Call stacks, futures/tasks, threads, processes, IPC, or network protocols?
5. **Who owns cleanup and completion observation?** Are resources released and tasks supervised?
6. **What do external callers need to know?** Which stable error codes, safe messages, and correlation IDs should be returned?

Detecting errors at the source preserves accurate technical evidence; propagating across layers must preserve causes and enrich context; handling should happen at layers with enough context to decide recovery. Never swallow errors, never collapse all errors into one generic type, never retry blindly, and never assume async/thread/process errors automatically reach callers. Clear error contracts, proper cleanup, safe boundaries, and good observability enable systems to recover without hiding causes.

For **program and software runtimes in general**, proper error propagation design separates layer responsibilities, preserves diagnostic information, prevents duplicate side effects, and builds consistent recovery behavior from the lowest I/O operations to external APIs or processes.
