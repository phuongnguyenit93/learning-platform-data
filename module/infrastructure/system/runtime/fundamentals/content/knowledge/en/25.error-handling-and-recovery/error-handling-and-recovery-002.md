# Error Values, Status Codes, and Exceptions When Supported by the Model

## 1. Why Do Runtimes Need Multiple Ways to Represent Errors?

A program operation can succeed, fail, or complete only partially. Reading a file may encounter permission denied; sending a request may time out; a task may be canceled; input data may be invalid; a dependent service may be temporarily down. Runtimes and applications need to represent outcomes so callers know what happened and can decide the next step.

There are multiple representations:

- **Error value / result:** the error is part of the return value, explicitly checked by the caller.
- **Error code or status code:** an agreed-upon value indicating the outcome category; may be accompanied by detailed data.
- **Exception:** if supported by the execution model, an error can be raised from the operation and propagated back up the call stack to an appropriate handler.

These approaches are not mutually exclusive. An API can return a result object containing a status code; an exception can carry an error code; a protocol boundary can convert an internal exception into a status response. What matters is establishing **who is responsible for checking errors, across which boundaries errors propagate, and when the program can safely recover**.

This lesson belongs to the **Error Handling and Recovery** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring the runtime of programs and software in general, independent of programming language. Exceptions are merely one model supported by certain languages/runtimes; many systems use error values, status codes, or callback completions without exceptions.

| Term | Meaning |
|---|---|
| **Error value** | A value representing an error returned or stored in a result |
| **Result** | An outcome that can represent either a success or failure branch |
| **Error code** | A stable code used to identify an error category |
| **Status code** | A code describing the outcome of an operation, request, or protocol |
| **Exception** | A non-local control-flow error propagation mechanism when supported by the runtime |
| **Error propagation** | The process of passing an error across layers/functions/components |
| **Error boundary** | A boundary responsible for converting errors into an appropriate form or deciding how to handle them |
| **Recovery** | An action that restores a program/system to a state where it can continue |
| **Root cause** | The underlying cause leading to the observed error |
| **Error context** | Information helping identify the operation, resource, and circumstances causing the error |

**An error is not just a message string.** Programs need machine-processable, stable information, while humans need clear context for diagnosis.

## 2. Distinguishing Failure, Error, Fault, and Exception

These terms are sometimes used interchangeably in conversation, but distinguishing them yields clearer reasoning:

- **Fault:** a defect or erroneous condition in software/systems, such as a wrong assumption, hardware failure, or misconfiguration.
- **Error:** an incorrect state or result arising from a fault or adverse condition.
- **Failure:** a service failing to meet its committed requirements, such as a failed request or wrong output returned externally.
- **Exception:** a mechanism for representing/propagating errors in certain runtime models.

For instance, an unexpectedly deleted file is an error-inducing condition; a read returning `NOT_FOUND` is an error result; if the service cannot fulfill the request, that is a failure from the caller's perspective. Whether the runtime has exceptions only determines one propagation mechanism, not the nature of the failure.

Not every error comes from a bug. Errors can stem from invalid input, network interruptions, disk exhaustion, access permissions, quota limits, or valid user cancellation.

## 3. Error Values and Result: Error as a Result Branch

### 3.1. Explicit Outcome Model

An operation can return one of two branches:

~~~text
Result:
    Success(value)
    Failure(error)

read_configuration(path):
    if file_not_found:
        return Failure(NOT_FOUND)
    if permission_denied:
        return Failure(PERMISSION_DENIED)
    return Success(configuration)
~~~

The caller must check the branch before using the value:

~~~text
result = read_configuration(path)

if result is Success:
    use(result.value)
else:
    handle(result.error)
~~~

This is conceptual pseudocode. Some APIs represent this as a `(value, error)` pair, some use a tagged union, discriminated result, error object, or status + output parameter.

### 3.2. Advantages

- Error flow is explicit at the call site.
- Callers see failure cases in the data type/API signature.
- Requires no language-level exception mechanism.
- Can enforce checking or forwarding outcomes per API conventions.
- Fits operations with frequent expected errors such as parsing, lookups, I/O, and validation.

### 3.3. Limitations

- Callers might forget to check the result.
- Forwarding error values across many layers can make code verbose.
- Returning only a generic code may lose root-cause details.
- Unhandled errors may be ignored if the API lacks an enforcement mechanism.

A `Result` does not guarantee the program recovers properly. It only makes the failure branch an explicit part of the interface.

## 4. Error Codes and Status Codes

### 4.1. Error Codes

An error code identifies an error category by stable convention. Examples:

| Illustrative Code | Meaning |
|---|---|
| `NOT_FOUND` | Resource not found |
| `PERMISSION_DENIED` | Insufficient permissions |
| `INVALID_INPUT` | Invalid input data |
| `RESOURCE_EXHAUSTED` | Resource depleted or limit exceeded |
| `TIMEOUT` | Did not complete within the time limit |
| `CANCELLED` | Operation requested to stop |
| `UNAVAILABLE` | Dependent component currently unavailable |
| `INTERNAL` | Internal error not more specifically classified at this boundary |

These names are merely examples. A system should define namespaces, scopes, and code stability.

### 4.2. Status Codes

A status code can describe the state of:

- A function call or system call.
- An I/O operation.
- A terminating process.
- An HTTP or RPC request/response.
- A transaction or job.
- A message in a broker.

Status codes do not always represent errors exclusively. They can denote success, in-progress, retry needed, empty result, or intermediate states.

### 4.3. Error Codes Differ from Status Codes in Purpose

Error codes generally answer "what kind of error is this?". Status codes generally answer "what state is the operation/request in?". An API may have status `FAILED` and error code `PERMISSION_DENIED`; the status indicates the failed outcome, while the error code states the reason.

### 4.4. Numeric and Symbolic Codes

Codes may be integers, enums, symbolic strings, or namespaced identifiers. Numeric codes are compact and easy to transmit in protocols; symbolic codes are readable and easy to debug. Regardless of format, do not let meanings shift across versions without a versioning or compatibility policy.

## 5. Error Objects: Error Codes Need Context

A useful error typically needs more than a code:

~~~text
Error:
    code: PERMISSION_DENIED
    message: "Cannot read configuration"
    operation: "open"
    resource: "/etc/service/config"
    cause: OS_PERMISSION_ERROR
    retryable: false
    correlation_id: "..."
~~~

Fields may include:

| Field | Purpose |
|---|---|
| **code** | Machine-processable classification |
| **message** | Brief description for operators/developers |
| **operation** | Failing operation |
| **resource** | Relevant resource, if safe to record |
| **cause** | Lower-level error or prior cause |
| **retryable** | Hint on whether the error can be retried per policy |
| **correlation/trace ID** | Links logs, traces, and requests |
| **details** | Structured supplementary information |

Not every error requires every field. Avoid placing passwords, tokens, secrets, personal data, or sensitive payloads in messages/logs. Error objects should carry enough context for diagnosis without leaking unnecessary information.

## 6. Exceptions: Propagating Errors Across the Call Stack

### 6.1. What Is an Exception?

In languages/runtimes supporting exceptions, an operation can raise an exception instead of returning a normal error value. Control flow exits the current location and searches for an appropriate handler according to runtime rules.

~~~text
caller():
    try:
        load_configuration()
        start_service()
    catch ConfigurationError:
        use_fallback_configuration()
    catch Error:
        report_failure()
~~~

This is pseudocode. Syntax, exception types, and handler lookup rules vary across languages.

### 6.2. Stack Unwinding

In many exception-capable runtimes, when an exception propagates back up the call stack, the runtime performs **stack unwinding**: exiting frames and executing cleanup handlers/destructors/finally/defer blocks per environment rules. This can release locks, file handles, or registered cleanup resources.

Do not assume every runtime supports stack unwinding or automatic cleanup. In models without exceptions, cleanup is typically written explicitly on every error branch or consolidated into an equivalent `defer`/scope guard/finally mechanism if supported.

### 6.3. Advantages

- Avoids passing error values manually through intermediate layers that cannot handle them.
- Allows consolidating handling at an error boundary.
- Useful for abnormal errors or failures that cannot be handled locally.
- Can preserve cause chains and stack traces depending on runtime capabilities.

### 6.4. Limitations

- Error control flow can be harder to see at the call site.
- Uncaught exceptions can terminate a task or process.
- Unwinding and cleanup incur overhead, especially if exceptions are used for normal control flow.
- Exceptions can cross many unrelated layers and be caught too broadly.
- Not all languages/runtimes support exceptions.

An exception is an error propagation mechanism, not a recovery policy. Catching an exception only handles the error if the caller knows what state changed and can proceed safely.

## 7. When to Use Error Values, Status Codes, or Exceptions?

| Scenario | Typically Appropriate Representation | Reason |
|---|---|---|
| Parsing potentially invalid input | Result/error value | Failure is an expected outcome for the caller to handle |
| Lookup that may find nothing | Result or status + value | Not found can be a normal business branch |
| Low-level system/API calls | Error code/status code | Matches OS/API contracts |
| Calling functions in an exception runtime | Exception for errors needing propagation to a boundary | Avoids boilerplate forwarding across layers that do not handle them |
| Communicating over a network | Protocol status + structured error payload | Must serialize across processes/machines |
| Process termination | Exit status/code | Reports outcome to shell, supervisor, or caller |
| Task cancellation or timeout | Dedicated cancellation/timeout result or exception | Control state that must be distinguished from internal bugs |
| Internal invariant violation | Fatal error/panic/exception per runtime | Continuing may corrupt data or create hazards |

There is no strict rule requiring a project to pick only one style. You can use error values in low-level layers, exceptions in application layers, and status codes at RPC boundaries. What is essential is clear mapping across layers.

## 8. Classify Errors Before Deciding Recovery

Do not treat all errors with the same action. A pragmatic taxonomy:

| Category | Examples | Common Handling Direction |
|---|---|---|
| **Validation/input** | Missing field, wrong format | Return error to caller; do not retry verbatim |
| **Not found** | File or record missing | Handle per business logic; may be a normal outcome |
| **Permission/security** | Insufficient rights, auth failure | Reject; do not retry blindly |
| **Transient** | Network reset, service temporarily unavailable | Bounded retry allowed if operation is safe |
| **Resource exhaustion** | Out of memory, connections, or quota | Shed load, apply backpressure, or reject |
| **Timeout** | Deadline exceeded | Cancel/mark outcome unneeded; verify state if side effects may have occurred |
| **Cancellation** | Caller or supervisor requested stop | Stop cooperatively and clean up; usually not logged as system error |
| **Conflict/concurrency** | Version mismatch, optimistic lock conflict | Re-read state and retry per business rules |
| **Permanent dependency error** | Schema mismatch, non-existent endpoint | Fix config/code; do not retry repeatedly |
| **Invariant/programming fault** | Unexpected null state, corruption | Halt affected scope, record, and investigate |

### 8.1. Expected Errors vs. Unexpected Failures

Expected errors are branches accounted for by the API: invalid input, not found, duplicate key, or conflict. Unexpected failures are conditions code did not anticipate, possibly due to bugs, corruption, or abnormal dependency failures.

Do not use exceptions or severe error logs for routine business outcomes. Conversely, do not turn a serious invariant violation into a generic status and keep running as if nothing happened.

### 8.2. Transient vs. Permanent

Transient errors may self-resolve after some time, such as a network timeout from a brief glitch. Permanent errors will not resolve by retrying the same input, such as an invalid schema or permission denial. Misclassification causes wasted load from futile retries or premature abandonment.

### 8.3. Cancellation Is Not Necessarily Failure

A user closing a screen or a supervisor stopping a task may be normal control flow. Represent cancellation distinctly so it is not logged as a system error, does not trigger retries, and does not skew error rates.

## 9. Error Propagation: Which Layers Do Errors Traverse?

A request may pass through multiple layers:

~~~mermaid
flowchart TD
    A["API / caller"] --> B["Application service"]
    B --> C["Domain operation"]
    C --> D["Storage / network adapter"]
    D --> E["OS / runtime"]
    E --> F["Failure occurs"]
    F --> D
    D --> C
    C --> B
    B --> A
~~~

Each layer must decide:

1. Can the error be handled here?
2. If not, can it be forwarded as-is?
3. Should context of the current operation be added?
4. Should it be converted into this layer's error type/status?
5. Are there resources or state requiring cleanup/rollback?

### 9.1. Preserve the Cause

When converting a low-level error into a higher-level error, preserve the cause chain:

~~~text
ServiceUnavailable
    caused_by: DatabaseConnectionFailed
        caused_by: SocketTimeout
~~~

Business callers might only need to know `SERVICE_UNAVAILABLE`; operators still need the deeper cause to diagnose. Replacing an error while dropping the cause loses investigative evidence.

### 9.2. Add Context Without Distorting the Cause

A layer can add the operation, resource, or request ID:

~~~text
Error:
    code: CONFIGURATION_LOAD_FAILED
    operation: "load service configuration"
    cause: PERMISSION_DENIED
~~~

Do not convert every error to `INTERNAL` too early or craft a new message that discards the original code/cause. Retain the underlying error internally and map to public codes at the boundary when needed.

### 9.3. Do Not Swallow Errors

A dangerous pattern:

~~~text
try_operation()
catch any_error:
    continue_as_if_successful()
~~~

If the error left state un-updated, continuing as if successful can corrupt data. If an error is intentionally ignored, code must explain why state remains valid and log it at an appropriate observability level.

## 10. Error Boundaries: Translating Errors to External Contracts

An error boundary is the point where internal errors are transformed into a form suited for the caller or external environment:

- API boundaries convert domain errors into response/status codes.
- Process boundaries convert final outcomes into exit codes.
- Worker boundaries record job failures and decide retry/dead-letter handling.
- Plugin/module boundaries convert internal exceptions into stable error objects.
- UI boundaries display understandable messages while keeping technical details in logs.

### 10.1. Do Not Arbitrarily Leak Internal Errors

Do not send stack traces, internal paths, queries, tokens, or sensitive configuration details to end users. Boundaries should return stable codes and safe messages, while internal logs retain causes and correlation IDs according to security policies.

### 10.2. Mapping Must Be Stable

If an internal error maps to a public status, that mapping should stay consistent across versions. Callers typically write logic against error codes and should not have to parse message strings to decide retries or UI behavior.

### 10.3. Top-Level Boundaries Need a Fallback

If no handler matches, the runtime or process may terminate. In high-reliability systems, a top-level handler should record unhandled errors, clean up whatever resources can be safely cleaned, and terminate the failed scope per policy. Do not catch all errors and continue if state is no longer trustworthy.

## 11. Retry: Retry Only With Justification

### 11.1. Which Errors Suit Retries?

Retries generally suit transient errors and operations that can be safely repeated. For example, idempotent reads can be retried after a connection reset. However, issuing a payment command or creating a resource with side effects requires idempotency mechanisms before retrying.

### 11.2. Exponential Backoff and Jitter

A common policy increases wait times with retry count:

~~~text
delay = min(max_delay, base_delay * 2^attempt)
delay = random_between(0, delay)   // jitter
~~~

Jitter reduces the likelihood of many clients retrying simultaneously. Enforce maximum attempts, an overall deadline, and a retry budget; never retry infinitely.

### 11.3. Idempotency

An idempotent operation can be repeated such that the final net effect equals a single execution. For non-idempotent operations, a request ID/idempotency key allows the server to recognize retries of the same request and return the previous result.

### 11.4. Timeout Does Not Prove Operation Failure

A caller may time out after the server committed, before the response arrives. Blindly retrying can cause side effects twice. Use status queries, idempotency keys, or transaction protocols to resolve uncertain outcomes.

## 12. Cleanup, Rollback, and Post-Error Consistency

When an operation fails, the program must determine which resources and state changed:

- File handles, sockets, locks, or connections.
- Memory buffers, temporary objects, and tasks.
- Transactions or partial updates.
- Semaphore reservations/permits.
- Entries written to a queue or message broker.
- Side effects sent to external systems.

### 12.1. Resource Cleanup

If the runtime supports scoped cleanup like destructors, `finally`, `defer`, or context guards, use them per environment semantics to release resources on both success and error. Otherwise, write explicit cleanup paths on every branch.

### 12.2. Rollback Is Not Always Available

Database transactions can roll back uncommitted changes. However, sending emails, calling external APIs, or publishing messages to other systems may be irreversible. Never assume a multi-step operation can roll back entirely like a local transaction.

### 12.3. Compensating Actions

In multi-system workflows, if a later step fails, a compensating action may be needed—such as canceling a created reservation or issuing a refund. Compensation does not erase past event history; it issues a new action to bring business state to an acceptable outcome.

### 12.4. Cleanup Itself Can Fail

If a primary error occurs and cleanup also fails, preserve both pieces of information. Usually the primary error is what caused the operation to fail; cleanup failures should be attached/logged separately so they do not mask the original error.

## 13. Errors in Asynchronous Operations

With tasks/futures/promises or callbacks, errors may surface after the initiating function has already returned:

~~~text
task = start_async_operation()

// Sometime later:
task completes with Success(value)
// or
task completes with Failure(error)
~~~

The caller must observe the completion result or register an error handler. Ignoring a future/task can turn the error into an unobserved failure, merely logged by the runtime or even lost depending on the platform.

### 13.1. Error Propagation via Await/Continuation

An async operation can convey errors through a task result. When the caller awaits, the error may be returned as an error value or rethrown as an exception depending on the runtime model. Understand the specific API.

### 13.2. Errors in Callbacks

If a callback is invoked from an event loop, an exception will not necessarily return to the original caller because the caller has already exited. The runtime needs an event-loop error boundary, or the callback must explicitly send errors to an error channel.

### 13.3. Cancellation and Timeouts

A canceled task is not necessarily a technical fault. A timeout indicates failure to meet a deadline; the underlying operation may still be running. Propagate cancellation to lower layers when possible and ensure cleanup/permit release executes exactly once.

## 14. Process Exit Codes and Program Outcomes

When a process finishes, it can return an **exit status/code** to the shell, parent process, service manager, or job scheduler:

- Code 0 is conventionally treated as success.
- Non-zero codes typically indicate some form of failure or special outcome.
- Detailed code meanings are defined by the program and environment.

Do not use a single code for every failure if callers need to differentiate handling. Yet do not invent hundreds of unmanageable codes either. Define stable, documented code groups and keep detailed messages/logs in a separate channel.

Exit codes are process-boundary outcomes; they do not replace internal error handling. A process may serve many requests, log individual failed requests, and still exit with code 0 if its overall mission succeeded per policy.

## 15. Status Codes at API and Protocol Boundaries

APIs or protocols typically use statuses to convey outcomes across process/network boundaries. Examples:

- Valid request processed successfully.
- Caller sent invalid data.
- Caller lacks permission.
- Resource does not exist.
- Server is overloaded or temporarily unavailable.
- Request requires authentication.
- Outcome is being processed asynchronously.

### 15.1. Status and Error Payload

A response may include:

~~~text
Response:
    status: FAILED
    error:
        code: RESOURCE_EXHAUSTED
        message: "Service is temporarily busy"
        retry_after: 2
        correlation_id: "..."
~~~

Status indicates the overall outcome; the error payload provides code and details. Callers should rely on stable codes/metadata rather than parsing messages.

### 15.2. Distinguish Caller Errors from Server Errors

Invalid input or insufficient permissions usually require the caller to fix the request/permissions. Server unavailable or resource exhausted may be transient. Wrong status mapping can trick clients into retrying permanent errors or skipping retries on transient ones.

### 15.3. Do Not Leak Internal Details

Public responses should provide enough information for the caller to act without exposing stack traces, internal paths, secrets, or infrastructure topology. Use correlation IDs so operators can look up logs safely.

## 16. Error Handling Across Scopes: Local, Request, and Process

Handling can be organized into three scopes:

| Scope | Examples | Responsibilities |
|---|---|---|
| **Local operation** | Parsing fields, reading files, calling dependencies | Check results, clean up, and handle expected errors |
| **Request/job boundary** | A single request or background job fails | Map errors to statuses, decide retry/dead-letter, or notify caller |
| **Process/service boundary** | Unhandled error, broken invariant | Record, safely stop, or restart per supervisor policy |

Do not let minor errors crash the process if they can be handled safely locally. Conversely, do not keep a process running when global state is corrupted or fundamental invariants are broken.

## 17. Logging, Diagnostics, and Error Context

A diagnosable error should link to its request, operation, and cause:

~~~text
timestamp
severity
error_code
operation
resource_id
request_id / correlation_id
cause
retry_attempt
component
~~~

### 17.1. Distinguish Log Messages from Error Codes

Human-readable messages may change phrasing, get translated, or gain extra context. Error codes should remain stable so dashboards, alerts, and caller logic do not depend on wording.

### 17.2. Severity

Levels such as debug, info, warning, error, and critical/fatal can be used. Severity expresses attention priority, not error type. A `NOT_FOUND` may be info during an optional lookup, yet an error if the resource is mandatory.

### 17.3. Avoid Duplicate Logging at Every Layer

If every layer both logs and rethrows the same error, one failure can generate dozens of identical logs. Designate which layer owns final logging; other layers add context or propagate the error upward.

### 17.4. Protect Sensitive Data

Do not log passwords, access tokens, session secrets, personal data, or full sensitive payloads in error messages. Mask/redact sensitive fields and restrict log access.

## 18. Common Anti-Patterns

| Anti-Pattern | Problem | Improvement |
|---|---|---|
| **Catch-all and ignore** | Errors are hidden, state may be invalid | Catch only handleable errors; otherwise propagate |
| **Returning one generic code** | Callers cannot tell whether to fix input, retry, or stop | Use stable codes by error category |
| **Parsing messages to decide** | Messages may change or be translated | Use error codes and structured fields |
| **Retrying all errors** | Retries permanent errors and amplifies load | Classify transient/permanent and limit retries |
| **Retrying without idempotency** | Side effects may duplicate | Use idempotency keys/deduplication |
| **Catching exceptions too broadly** | May mask bugs or invariant violations | Catch at appropriate boundaries and preserve causes |
| **Throwing exceptions for normal branches** | Obscures control flow and adds overhead | Use results/statuses for expected outcomes where appropriate |
| **Swallowing cancellation** | Tasks hold resources after callers stop waiting | Propagate cancellation and clean up |
| **Exposing stack traces to users** | Leaks internal details | Return safe messages and correlation IDs |
| **Translating low-level errors without cause** | Loses root cause | Preserve cause chain and add context |
| **Continuing after invariant failure** | Risks further data corruption | Halt affected scope per policy |
| **Logging the same error at every layer** | Creates noise and increases cost | Designate an error boundary responsible for logging |

## 19. Example: An API Using Internal Results, Optional Runtime Exceptions, and External Statuses

Suppose a service loads configuration and initializes a component:

~~~text
load_configuration(path) -> Result<Config, Error>

start_component(config):
    may return Result or raise ComponentStartError

handle_request(request):
    result = load_configuration(config_path)
    if result is Failure:
        return map_error_to_response(result.error)

    try:
        start_component(result.value)
    catch ComponentStartError as error:
        return map_error_to_response(error)

    return SuccessResponse
~~~

This pseudocode mixes representations. If the runtime lacks exceptions, `start_component` can also return a `Result`. The key point is that the `handle_request` boundary translates internal errors into responses with stable statuses and error codes.

Illustrative mapping:

| Internal Error | Illustrative API Outcome | Caller Action |
|---|---|---|
| `INVALID_CONFIGURATION` | Client/input error | Fix configuration/request |
| `PERMISSION_DENIED` | Authorization error | Check permissions |
| `DEPENDENCY_UNAVAILABLE` | Temporary unavailable | Retry with backoff if safe |
| `RESOURCE_EXHAUSTED` | Overloaded | Slow down or try again later |
| `INVARIANT_VIOLATION` | Internal failure | Alert operations; do not retry blindly |

## 20. Error Design and Handling Process

When building an API or workflow, follow these steps:

1. Enumerate possible failure conditions.
2. Classify expected, transient, permanent, cancellation, and fatal cases.
3. Choose appropriate representations: `Result`, error/status codes, or exceptions if supported.
4. Define stable codes and structured error context.
5. Identify which layer has enough information to recover.
6. Propagate errors across boundaries while preserving causes and context.
7. Clean up/roll back or compensate for changed state.
8. Retry only with appropriate deadlines, budgets, and idempotency.
9. Emit logs/traces at the responsible layer, avoiding sensitive data exposure.
10. Test primary errors, cleanup errors, and errors around timeouts/cancellations.

### 20.1. Testing Error Paths

Do not test only the success branch. Check:

- Invalid or missing input.
- Permission denied and resource not found.
- Timeouts before and after side effects may have occurred.
- Partial I/O or dependency resets.
- Exhausted retry budgets.
- Cancellation while holding resources.
- Cleanup failures.
- Exceptions unhandled at expected layers.
- Error mapping at API/process boundaries.

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Every runtime has exceptions." | Many environments rely solely on error values, status codes, or callback results. |
| "Error codes and status codes are the same." | Error codes classify causes; status codes describe outcomes/states per contract. |
| "Having exceptions eliminates error values." | Expected failures can still be represented explicitly via `Result`. |
| "Catching an exception means recovery succeeded." | Recovery occurs only when state and resources are restored to a valid level. |
| "Every error should be retried." | Permanent errors, invalid inputs, and non-idempotent side effects cannot be retried blindly. |
| "Timeout proves the operation never occurred." | The server may have completed the operation while the response was delayed/lost. |
| "Cancellation is a system error." | It is typically normal control flow and requires distinct handling. |
| "Error messages serve as API contracts." | Messages are for human readers; callers should depend on stable codes/fields. |
| "Converting exceptions to INTERNAL is enough." | Causes, context, and proper caller mappings must be preserved. |
| "Cleanup always succeeds." | Cleanup can fail too; preserve both primary and cleanup errors. |
| "Rollback undoes all side effects." | Effects on external systems may require compensation or idempotency. |
| "Logging stack traces everywhere improves debugging." | Duplicate logs create noise and risk exposing sensitive data. |

## 22. Mental Model for Error Values, Status Codes, and Exceptions

~~~text
             OPERATION
                 |
           SUCCESS / FAILURE
                 |
       CHOOSE REPRESENTATION
        /         |          \
     RESULT    STATUS CODE   EXCEPTION*
        \         |          /
          ERROR PROPAGATION
                 |
          ERROR BOUNDARY
                 |
       CLASSIFY / MAP / LOG
                 |
       CLEANUP / RETRY / RECOVER
                 |
       RETURN RESULT OR FAIL SCOPE
~~~

`*` Exceptions apply only when supported by the language/runtime model.

Error values make failure an explicit outcome branch; error/status codes provide stable identifiers for callers and protocols; exceptions propagate errors up the call stack in supporting runtimes. These mechanisms can work together across layers as long as contracts are clear and causes are preserved.

When designing error handling, determine **what category the error belongs to, what callers need to know, which layer can recover, which codes remain stable, how causes/context are preserved, which resources must be cleaned up, and whether retries are safe**. Distinguishing expected errors from unexpected failures, timeouts from cancellations, and internal handling from public statuses keeps software runtimes operating under control independently of any specific programming language.
