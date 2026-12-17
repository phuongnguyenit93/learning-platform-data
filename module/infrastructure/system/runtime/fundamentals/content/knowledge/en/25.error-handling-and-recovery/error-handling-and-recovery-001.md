# Classification of Data Errors, Resource Errors, Environment Errors, and Programming Errors

## 1. Why Is Error Classification Needed?

When a program cannot complete an operation, the first thing needed is to know what failed and which category the cause belongs to. An invalid input record needs to be rejected or quarantined; temporarily insufficient memory may require load shedding; an unreachable dependent server may require bounded retries; and a programming error that violates an invariant usually requires fixing the code or stopping the affected component.

If all errors are handled in the same way, the program can easily produce dangerous behavior:

- Infinitely retrying malformed input.
- Continuing execution after memory state or data structures have been corrupted.
- Ignoring access permission errors and reporting the operation as successful.
- Shutting down the entire service because of a single invalid user request.
- Masking the original cause with a generic message such as "operation failed".

**Error classification** is the practice of grouping failure situations by primary cause, blast radius, and recoverability in order to choose the appropriate response. This lesson focuses on four common categories: **data errors, resource errors, environment errors, and programming errors**.

In the **RUNTIME_FUNDAMENTALS** module, runtime is understood as the mechanisms and services supporting the execution of **programs and software in general**, independent of any single programming language. The principles below apply to processes, services, desktop applications, background tools, and software systems in general; specific error representations depend on the operating system, runtime, and application architecture.

### Learning Objectives

After this lesson, learners can:

1. Distinguish between data errors, resource errors, environment errors, and programming errors.
2. Identify whether an error is transient, persistent, expected, or unexpected.
3. Choose responses such as rejection, retry, fallback, rollback, quarantine, restart, or fail fast.
4. Design error contracts with clear codes, context, and causes.
5. Manage resources and state when an operation fails midway.
6. Avoid unsafe retries, hiding root causes, or letting errors propagate unchecked.
7. Test error paths and collect evidence for diagnosis and recovery.

## 2. Error, Cause, and Failure Are Not the Same Concept

In practice, the terms error, fault, and failure are sometimes used interchangeably. For systematic analysis, they can be distinguished as follows:

- **Fault:** a condition or defect that can lead to an incorrect result, such as corrupted data, missing configuration, or a logic bug.
- **Error:** an internal system state that deviates from the correct state, such as an unexpectedly negative counter or an invalid reference.
- **Failure:** an observable failure where the service fails to meet its contract, such as an incomplete request, returning wrong data, or process termination.

A fault might not cause a failure if it is detected and isolated. An internal error might be corrected before the user sees it. Conversely, a single failure can be caused by a combination of multiple faults.

### 2.1. Classification by Cause and by Recoverability

The four categories in this lesson classify by **source of cause**:

1. Invalid or inconsistent data.
2. Insufficient or unusable resources.
3. Unresponsive environment, configuration, or external dependencies.
4. Broken program logic or assumptions.

Another classification axis is recoverability:

- **Transient:** may resolve on its own after some time or when load decreases.
- **Persistent:** continues to exist until data, configuration, permissions, or code are changed.
- **Expected:** falls within scenarios accounted for by the system contract.
- **Unexpected:** falls outside normal processing flows or indicates a violated assumption.

These two axes complement each other. A resource error can be transient during a traffic spike or persistent when the configured quota is too low. Data errors usually require fixing the input, though an external data service might temporarily return a record that is not yet ready.

### 2.2. A Single Incident Can Span Multiple Categories

For example, a process fails to write a file:

- A full disk is a resource issue.
- A non-existent path is an environment or configuration issue.
- An invalid filename submitted by a user is a data issue.
- The program opening the file in the wrong mode is a programming error.

You should not rely solely on surface error codes. It is necessary to identify both the proximate cause and the root cause, while recording all relevant dimensions.

## 3. Overview of the Four Error Categories

| Category | Typical Cause | Examples | Usually Appropriate Response |
| --- | --- | --- | --- |
| **Data Errors** | Input, records, or data state fail to meet the contract | Missing required field, wrong type, checksum mismatch | Validate, reject, request correction, quarantine, or recover from a replica |
| **Resource Errors** | Required resources are insufficient, limited, or contended | Out of memory, descriptor exhaustion, full queue, out of disk space | Shed load, release resources, bounded wait, backpressure, or increase quota |
| **Environment Errors** | OS, configuration, permissions, or dependent services fail to respond | Missing config variable, DNS failure, expired certificate, external service unavailable | Verify configuration, bounded retry, fallback, alert operations, or recover dependency |
| **Programming Errors** | Program logic, invariants, lifecycle, or synchronization are broken | Unexpected null, out-of-bounds access, data race, invalid state | Fix the bug, fail fast, or isolate the component; do not retry blindly |

This is a pragmatic classification, not a mutually exclusive list. A specific error should be tagged with its primary cause and may carry secondary labels such as transient, severity, retryable, or user-action-required.

## 4. Data Errors

Data errors occur when input data, stored data, or exchanged data fails to satisfy the structure, value domain, business rules, or integrity required by the program.

Common sources:

- User submits missing or incorrect fields.
- Data has the wrong type or wrong format.
- Value falls outside the allowed domain.
- Record references a non-existent object.
- Data is truncated, misencoded, or fails checksum verification.
- Incompatible schemas between components.
- Stale data or conflict with a newer version.
- Inconsistent stored record after a partial write.

### 4.1. Input Validation Errors

For example, a request to create an account requires a name and a contact address:

~~~text
request = {
    name: "",
    contact: "not-an-address"
}

validate(request)
    -> INVALID_NAME
    -> INVALID_CONTACT
~~~

These are usually expected errors. The system should return enough information for the sender to fix the data, without leaking internal details or sensitive rules.

### 4.2. Type Mismatch, Format Error, and Domain/Range Error

These three errors are distinct:

- **Type mismatch:** a field expects a number but receives a string that cannot be converted.
- **Format error:** the value has the right type but violates syntax, such as a malformed date.
- **Domain/range error:** the syntax is valid but the value is disallowed, such as a negative quantity when business rules only accept positive numbers.

They should be distinguished in error codes so the UI, API, or ingestion system can respond appropriately.

### 4.3. Inconsistent Data

A record may be valid per individual field yet violate relationships across fields. For example, an end timestamp earlier than a start timestamp, line-item totals not matching the invoice total, or a reference to a non-existent version.

Consistency checks must be performed at the right boundary. If multiple processes update data concurrently, validating before writing is insufficient; transactions, constraints, or synchronization mechanisms are required to prevent state from changing between validation and commit.

### 4.4. Corrupted or Incomplete Data

Signs include:

- File ends mid-record.
- Checksum or signature mismatch.
- Payload cannot be decoded.
- Record has an unsupported version.
- Partially written data after an abrupt process or device stop.

You should not silently replace corrupted data with default values if doing so could distort business logic. Depending on the data type, you can reject the record, quarantine it, read a replica, replay a journal, or request re-entry.

### 4.5. Data Schemas and Versioning

When multiple components evolve independently, a producer might send a new schema while a consumer still understands only the old schema. You need to define:

- Schema version.
- Required and optional fields.
- Meaningful default rules.
- How to safely ignore unrecognized fields if safe to do so.
- Policy for rejecting incompatible versions.
- Migration procedures for stored data.

You should not assume that data produced by a newer version is always backward-compatible.

### 4.6. Handling Data Errors

| Situation | Response |
| --- | --- |
| Invalid user input | Reject with explanation and allow correction |
| Malformed import record | Quarantine the record, log the reason, and continue if business rules permit |
| Corrupted data | Stop processing the affected portion, try a replica, or perform controlled recovery |
| Version conflict | Re-read fresh state, merge, or request conflict resolution |
| Unsupported schema | Explicitly reject or route through a defined migration step |

### 4.7. Do Not Retry the Same Invalid Data

If a payload is missing fields or malformed, resending the exact same payload usually will not change the outcome. Retrying only makes sense if data might change at an external source or if a read error was transient; otherwise, fix or reject the data.

## 5. Resource Errors

Resource errors occur when a program cannot acquire, hold, or use a required resource. Resources include memory, CPU, threads, descriptors, sockets, storage space, connections, locks, quotas, or queue slots.

### 5.1. Out of Memory

A system may fail to allocate memory because:

- The process is near its configured limit.
- The host or container is running low on memory.
- A workload allocates too many objects or buffers.
- Memory is fragmented or the requested region cannot be satisfied.
- Resources are retained due to a leak.

The response depends on scope and severity. You can reject new requests, reduce batch sizes, evict regenerable caches, or degrade processing. If process state is no longer reliable after a severe error, continuing execution can be dangerous.

### 5.2. Handle or Descriptor Exhaustion

Sockets, files, pipes, and many system objects consume handles. If an error branch forgets to close one, the process can hit its limit and fail to create new resources.

Monitor open handle counts, resource age, open/close rates, and open errors. Continuously retrying when descriptors are exhausted usually just increases load and hides the leak.

### 5.3. Out of Disk Space or Quota Exceeded

Writes can fail when the disk is full, a user quota is exceeded, or temporary storage runs out of space. Before retrying, check the cause and ensure a partial write has not left behind data that appears complete.

### 5.4. Contention and Failure to Acquire Resources

An operation may fail to immediately acquire a lock, connection slot, or worker. This can be temporary if the resource will be returned. Distinguish between:

- Unavailable immediately, but can wait.
- Wait deadline exceeded.
- Resource already closed or no longer valid.
- System cannot grant the resource due to a fixed limit.

Do not turn every case into an infinite retry.

### 5.5. CPU Saturation and Excessive Work

CPU saturation typically manifests as rising latency, growing queues, and runnable workers waiting to be scheduled. Not every case returns a "resource exhausted" code. The runtime needs to measure utilization, queue depth, wait time, and throughput to detect it.

Mitigations include concurrency limits, smaller batch sizes, backpressure, prioritizing critical work, or scaling capacity if the architecture permits.

### 5.6. Resource Errors Can Cascade

For example, connection pool exhaustion causes requests to wait longer; waiting requests hold buffers; memory usage climbs; the process begins rejecting allocations; eventually many requests fail simultaneously. When investigating, look for the initial bottleneck rather than treating only the final out-of-memory symptom.

## 6. Environment Errors

Environment errors occur when conditions external to the program fail to meet execution requirements. The program code may be correct, yet unable to finish work due to configuration, permissions, the operating system, networking, devices, or dependent services.

### 6.1. Missing or Misconfigured Settings

Examples:

- Missing path to a configuration file.
- Wrong dependent service endpoint.
- Inappropriate port or network interface.
- Missing certificate or key installation.
- Unreasonable timeout or quota values.
- Inconsistent configuration across nodes.

Configuration should be validated early at startup. If mandatory configuration is missing, failing startup with a clear message is usually better than running partially and failing obscurely on the first request.

### 6.2. Access Permissions

A process may lack permission to read a file, write to a directory, bind a port, access a device, or connect to a resource. Distinguish permission errors from non-existent resources and transient errors.

Do not automatically elevate or relax access permissions to "fix" the error. The proper response is to clearly report the denied resource and operation while preserving security boundaries.

### 6.3. Dependent Service Unavailable

A program may depend on a database, DNS, external API, message broker, or authentication service. A dependency might:

- Be unreachable.
- Respond slowly or time out.
- Temporarily reject requests due to overload.
- Return authentication or authorization errors.
- Change its schema or protocol.
- Leave the outcome unknown after a client timeout.

Policies must account for the error type and the dependency's contract. Not every HTTP error or connection error is safe to retry.

### 6.4. Networking and Name Resolution

DNS failures, missing routes, connection resets, or network partitions can cause operations to fail. Some resolve on their own, while others reflect misconfiguration or infrastructure issues. Log the endpoint, error type, and timestamp, without putting secrets or sensitive data into logs.

### 6.5. Time, Certificates, and Clocks

System clock skew can cause certificates to appear not yet valid or expired, tokens to expire at the wrong time, or deadlines to misbehave. Distinguish wall clock from monotonic clock and check time synchronization where appropriate.

### 6.6. Operating System, Drivers, and Devices

A device may be disconnected, a driver may fail to load, the OS version may lack a feature, or a sandbox policy may block an operation. These cases should be reported at the operations layer or handled via a fallback path if functionality can degrade gracefully.

### 6.7. Handling Environment Errors

- Check and validate configuration at startup.
- Distinguish permissions, resource exhaustion, and network errors.
- Perform bounded retries for transient errors.
- Use fallback when a safe alternative exists.
- Alert operations when configuration or infrastructure changes are needed.
- Do not report success if a mandatory dependency has not been satisfied.

## 7. Programming Errors

Programming errors stem from faulty logic, data structures, lifecycle management, or assumptions within the program itself. Examples:

- Null dereference or invalid reference.
- Array or buffer out-of-bounds access.
- Use-after-close of a resource.
- Double free.
- Data race or deadlock.
- Invalid state transition.
- Business invariant violation due to faulty logic.
- Incorrect handling of partial I/O or timeout outcomes.
- Unhandled case that an API can return.

### 7.1. Detectable vs. Latent Errors

Some errors are detected immediately by the runtime or OS, such as an invalid memory access in a checked environment. Other errors produce wrong results while the program keeps running, such as a wrong formula or a missed update branch.

### 7.2. Invariant Violation

An invariant is a condition that must always hold at defined points in a program. Examples:

- The number of items in a queue is non-negative.
- A request has only one terminal state.
- A socket is closed only once by its owner.
- Total allocations do not exceed the committed limit.

If an invariant is violated, it usually signals a logic bug, a race condition, or corrupted data. Do not simply patch the observed value and continue without knowing what state remains trustworthy.

### 7.3. Do Not Blindly Retry Programming Errors

If a function consistently accesses out of bounds or enters an invalid state transition, retrying the same operation usually repeats the error. Record the context, isolate the blast radius, and fix the root cause.

### 7.4. Selective Fail Fast

Fail fast means stopping early upon detecting a state in which the program cannot continue reliably. This is appropriate when a critical invariant is broken or memory state is unsafe.

Do not fail the entire process on every user error or every dependency failure. The stop scope should match the scope of corrupted state:

- Reject a single request if only that request is invalid.
- Stop a single worker if worker state is corrupted and can be isolated.
- Restart a component if a supervisor can restore a clean state.
- Terminate the process if continuing risks data corruption or safety violations.

## 8. Distinguishing Errors Across Multiple Dimensions

Simply tagging an error as "data/resource/environment/programming" may not suffice to pick a handler. Additional dimensions can be added:

| Dimension | Question |
| --- | --- |
| **Transient / persistent** | Will the error resolve on its own, or does it require changing data/config/code? |
| **Retryable** | Is retrying likely to succeed and safe to perform? |
| **Expected / unexpected** | Does this scenario fall within the normal contract? |
| **Scope** | Does it affect a field, a request, a worker, or the whole process? |
| **Severity** | Does it cause data loss, security breach, or service outage? |
| **Action required** | What must the user, operator, or developer do? |
| **Outcome known** | Does the system know whether the operation did not happen, happened, or is unknown? |

### 8.1. Retryable Does Not Mean Transient

An error may be transient, yet retrying is unsafe if the operation already caused side effects before the client lost the response. Conversely, an operation that failed due to a version conflict can be retried after reading and merging the newer state.

### 8.2. Expected Does Not Mean Ignorable

A timeout may be an expected scenario, yet you must still return an error, release resources, and update request state. "Accounted for" does not mean "needs no handling".

### 8.3. Scope Determines Recovery Boundaries

A bad record can be quarantined without halting the batch. An invariant violation in a shared structure may require stopping the worker or process. Avoid both extremes: recovering too broadly and continuing too far.

## 9. Detecting Errors at the Right Boundary

Errors should be detected as close as possible to where enough information exists to identify the cause, while the response should be executed at the appropriate boundary.

### 9.1. Input Boundary

Validate structure, types, sizes, value domains, and permissions as data enters the system. Early validation prevents data errors from penetrating deep layers.

### 9.2. Resource Boundary

When allocating memory, opening sockets, acquiring connections, or submitting workers, check the result immediately. Never assume resources are always available.

### 9.3. Dependency Boundary

When calling the OS or external services, translate platform errors into an error model understood by the application layer, while preserving the root cause for diagnostics.

### 9.4. Business Boundary

Verify invariants and business conditions before committing. If an operation must update multiple fields, use a transaction or synchronization mechanism to validate and update as an appropriate unit.

### 9.5. Process Boundary

At the highest layer, decide whether a request fails, a worker is replaced, the service degrades, or the process must stop. Individual lower layers should not unilaterally trigger system-wide shutdowns without a shared policy.

## 10. Structured Error Contracts

An error that is useful to both programs and operators needs more information than a generic text string.

A conceptual model:

~~~text
Error {
    category: RESOURCE
    code: CONNECTION_POOL_EXHAUSTED
    retryable: true
    severity: DEGRADED
    operation: "acquire-connection"
    resource: "primary-database-pool"
    requestId: "req-..."
    cause: "pool-at-capacity"
    userMessage: "Service is busy, please try again later"
}
~~~

Fields may include:

- Stable category and code.
- Failing operation or component.
- Root cause or underlying error.
- Retryability and retry conditions.
- Severity and blast radius.
- Request ID, operation ID, or correlation ID.
- Relevant timestamp and deadline.
- Safe user-facing message.
- Technical context for internal logs.

Not every system needs every field. What matters is having stable error codes, preserving causes, and preventing sensitive information from leaking externally.

### 10.1. Error Codes Are More Stable Than Prose

Other applications may rely on error codes to decide whether to retry, display guidance, or aggregate metrics. Wording can change by language or version; never use message text as a machine-to-machine protocol.

### 10.2. Preserve the Cause

When translating errors from the OS layer up to the business layer, you can add context while preserving the original cause. For example, a failed request should retain whether the cause was DNS resolution, permission denied, or connection timeout.

### 10.3. Do Not Return Internal Details to Users

Stack traces, internal paths, host addresses, tokens, queries, or credentials can be sensitive. User-facing messages should describe the required action; technical details belong in controlled operational channels.

## 11. Error Representation Is Not Error Classification

A runtime or API can represent errors using:

- Return codes.
- Exceptions or error objects.
- Signals or events.
- Status in a completion record.
- Sentinel values or tagged success/failure results.
- Process status or exit codes.

These are **error transport mechanisms**, not the error's cause. For example, the same failure return code might represent a data error, a resource error, or an environment error depending on the API.

### 11.1. Exceptions

Exceptions help propagate errors across many layers without checking return codes on every line. However, you must define which exceptions are expected cases, which are unexpected bugs, and which boundaries must catch or transform them.

Do not catch all exceptions and ignore them. That can hide programming errors and let the program continue in an invalid state.

### 11.2. Error Codes and Statuses

Return codes suit system APIs, libraries, or protocols requiring explicit results. Distinguish success, failure, no data, would-block, EOF, and retryable statuses if the API defines them.

### 11.3. Signals and Events

Signals/events can notify that a condition or error occurred. The handler still needs to retrieve detailed status via the corresponding API; a notification does not necessarily carry the full cause.

### 11.4. Exit Codes

Exit codes inform a parent process, scheduler, or supervisor of the state in which a process terminated. Define stable exit code groups instead of cramming all diagnostics into a single number.

## 12. Controlled Retries

Retrying means repeating an operation after a failure. It is useful for transient errors but can worsen an incident if misused.

### 12.1. Conditions for Retrying

Before retrying, answer:

1. Is the error likely transient?
2. Could the previous attempt have produced side effects?
3. Is the retry idempotent or protected by a deduplication key?
4. Is there time remaining within the deadline?
5. Will the retry add load to an already overloaded system?
6. Are there limits on attempt count and wait intervals?

### 12.2. Exponential Backoff and Jitter

A common policy increases the wait interval between retries and adds jitter so multiple clients do not retry in lockstep:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt)
wait = randomBetween(0, delay)
retryUntil(deadline)
~~~

This is illustrative pseudocode. Limit the number of attempts, total duration, and randomization range. If a dependent service returns a retry-after hint, respect that contract within the deadline.

### 12.3. Do Not Retry Non-Self-Healing Errors

For instance, schema errors, permission denials, or deterministic logic errors usually do not resolve by waiting. Retrying the same request only wastes resources.

### 12.4. Retries Can Amplify Overload

When a service is already overloaded, simultaneous client retries generate extra traffic and impede recovery. Backoff, jitter, concurrency limits, circuit breakers, and admission control help prevent retry storms.

## 13. Idempotency and Unknown Outcomes

An operation is **idempotent** when repeating it with the same intent does not alter the final outcome beyond the first execution. Reading a value is generally idempotent; creating an order or debiting money is usually not inherently idempotent without a deduplication mechanism.

### 13.1. A Timeout Does Not Prove an Operation Did Not Happen

A client can time out after the server committed, before the response reached the client. The client does not know whether the outcome succeeded or failed. Retrying blindly can create a duplicate transaction.

### 13.2. Idempotency Keys

A request can carry a stable ID. The server stores the result or processing state keyed by that ID; a retry with the same ID is recognized as the same business operation.

~~~text
handle(request):
    if resultStore.contains(request.idempotencyKey):
        return resultStore.get(request.idempotencyKey)

    result = performOperation(request)
    resultStore.save(request.idempotencyKey, result)
    return result
~~~

This is a conceptual model. In implementation, the business operation and saving the idempotency record must be coordinated via a transaction or consistent protocol to avoid crashing between the two steps.

### 13.3. Exactly-Once Requires a Broader Contract

A single network send or message receipt does not guarantee business-level execution exactly once. Usually you must combine at-least-once delivery with deduplication, transactions, idempotency, or durable state.

## 14. Fallback and Graceful Degradation

When a component is unavailable, a program can fall back to an alternative as long as critical contracts hold.

Examples:

- Serve cached reads when the primary data service is temporarily unreachable.
- Disable an optional feature when an auxiliary service fails.
- Return approximate results if business rules allow.
- Use a durable queue to defer work.
- Switch to read-only mode when writes cannot be performed safely.

### 14.1. Fallbacks Must Be Conditional

Caches can be stale; approximate results may be unacceptable for financial transactions; deferred queues cannot satisfy tight deadlines. A fallback must specify which data may be stale, which operations are disabled, and which statuses may be returned.

### 14.2. Do Not Mask Errors with Default Values

Returning an empty list when the database fails can mislead users into thinking no data exists. Returning 0 when a calculation fails can corrupt business outcomes. Only use a default when it is a meaningful value under the contract.

### 14.3. Circuit Breaker

A circuit breaker tracks errors from a dependency. When errors exceed a threshold, it temporarily halts new requests to that dependency to avoid overloading the system, then probes again in a controlled manner.

Conceptual states:

~~~text
CLOSED -> OPEN -> HALF_OPEN
   ^                 |
   +---- success ---+
          failure -> OPEN
~~~

A circuit breaker does not fix the dependency's bug. It protects the calling system from continuously waiting on a failing service and gives it room to recover.

### 14.4. Bulkhead

Bulkheads partition resources by workload or dependency. If one group is blocked, other groups can still make progress. For example, separate pools for slow queries and CPU work prevent one class of failure from exhausting all shared workers.

## 15. Transactions, Rollback, and Compensation

When an operation spans multiple steps, a mid-flight failure can leave partial state. You must define how to return the system to a valid state.

### 15.1. Rollback

Rollback undoes uncommitted changes within a supporting transaction scope. It fits when steps can execute within a single transactional boundary.

### 15.2. Compensation

In distributed systems or long-running workflows, not every step can be rolled back technically. A compensating action may be needed to restore business meaning, such as canceling a created reservation or refunding a recorded payment.

Compensation does not necessarily erase history. It emits a new event to bring the business state to an acceptable outcome.

### 15.3. Saga

A saga structures a multi-step workflow as a sequence of local transactions, each paired with a compensating action if the workflow fails. Sagas must handle retries, duplicates, timeouts, and failures of compensating actions themselves.

### 15.4. Checkpoints and Recovery

For long-running tasks, checkpoints can be saved after completed steps. When a process stops, the system can resume from the checkpoint instead of restarting from scratch. Checkpoints must be persisted durably and stay consistent with committed data.

## 16. Handling Partial State and Unknown Outcomes

An operation can fail after producing partial side effects:

- Partially writing a file.
- Sending only part of a message.
- Updating one service but not another.
- Creating a resource and failing before returning its handle to the caller.
- Committing successfully but losing the response.

### 16.1. Do Not Report Success Prematurely

In a multi-step workflow, report success only after commit conditions are satisfied. If part of the work occurred without completing, the state should reflect PENDING, PARTIAL, or UNKNOWN per contract instead of pretending full success or full failure.

### 16.2. Persist Progress and Operation IDs

Operation IDs allow status lookup when the client does not know the outcome. Systems can expose an API to query progress or results by ID rather than forcing the client to initiate a new operation.

### 16.3. Recovery Must Be Safe to Repeat

If a worker restarts and resumes from a checkpoint, each step must determine whether it has already completed. Use sequence numbers, transactions, idempotency, or durable state to prevent repeating side effects.

## 17. Resource Cleanup on Error

When an operation fails, the program must still release previously acquired resources. This is a core part of error handling.

Example:

~~~text
resourceA = acquireA()
resourceB = acquireB()

try:
    performOperation(resourceA, resourceB)
finally:
    releaseIfOwned(resourceB)
    releaseIfOwned(resourceA)
~~~

### 17.1. Cleanup in Reverse Order

If resource B depends on A, you usually need to release B before releasing A. Cleanup order must follow dependency relationships, not merely variable declaration order.

### 17.2. Partial Initialization

If initializing multiple resources fails on the third step, the first two may already have succeeded. Track explicitly which resources were created and clean up only those currently owned.

### 17.3. Cleanup Itself Can Fail

Closing a socket, flushing data, or releasing a resource can return an error. Decide whether a cleanup error alters the primary outcome or is merely recorded additionally.

Do not let a cleanup error mask the primary cause that failed the operation. Keep the main error as the primary cause and attach the cleanup error.

### 17.4. Cleanup Must Be Reentrancy/Idempotency-Safe If Needed

In cancellation, timeout, and shutdown paths, multiple flows may trigger cleanup simultaneously. State machines or ownership guards ensure only one path performs the actual release, preventing double-close and double-free.

## 18. Propagation: Passing Errors Across Layers

An error often travels through multiple layers:

~~~text
Operating system / library
          |
          v
Adapter or runtime boundary
          |
          v
Service / domain logic
          |
          v
API or user interface
          |
          v
Logs, metrics, and traces
~~~

Each layer should add relevant context without losing the root cause.

### 18.1. Translate Errors at Boundaries

For example, an OS error opening a file can be translated into a domain error like REPORT_STORAGE_UNAVAILABLE, with the original cause preserved as permission denied or disk full. Business callers do not need to depend directly on OS-specific error codes.

### 18.2. Do Not Catch and Ignore

A "catch-all and continue" block can turn a programming bug into corrupted data or discard diagnostic information. If recovery is not possible at the current layer, propagate the error up to a layer with enough context to decide.

### 18.3. Handle Errors Only Where Decisions Can Be Made

A low-level layer may know a socket closed, but not whether the request can be retried. A higher layer knows business idempotency, deadlines, and side effects. Keep technical details below and place recovery policies at the layer with sufficient context.

### 18.4. Error Translation Must Not Alter the Truth

When mapping errors, never convert a timeout into "not found" or a permission error into "empty data" just to make things easier for the caller. The new error code must preserve the true meaning and cause.

## 19. Isolation Scope and Recovery Scope

Good recovery limits the blast radius.

| Error Scope | Example | Potentially Appropriate Response |
| --- | --- | --- |
| Data field | One invalid field | Reject the field or record |
| Single record | Bad checksum | Quarantine the record, process other records if safe |
| Single request | Timeout or invalid input | End the request and clean up its resources |
| Single worker | Worker hits unrecoverable state | Isolate, log diagnostics, and replace worker if shared state is safe |
| Pool/dependency | Database or connection pool failure | Circuit breaker, bulkhead, load shedding |
| Single process | Critical invariant broken | Controlled shutdown or let supervisor restart |
| Entire system | Essential dependency lost or untrusted data | Enter maintenance mode, fail closed, or follow recovery plan |

### 19.1. Do Not Recover More Broadly Than Necessary

One bad record should not halt an entire batch if it can be safely quarantined. One failed request should not take down the entire service. Smaller isolation scopes increase availability.

### 19.2. Do Not Recover More Narrowly Than Safe

If an error corrupted a shared structure, simply returning an error for one request and continuing to use that structure can cause cascading failures. When state validity cannot be proven, stop or recreate the component at the appropriate scope.

### 19.3. Supervisors and Restarts

A supervisor can detect abnormal child process exits and restart them. Restarting only helps when:

- State can be recovered from durable storage.
- In-flight work can be safely retried or marked unknown.
- The new process does not duplicate side effects.
- The environmental trigger is gone or a backoff policy is in place.

Continuously restarting a process that always fails creates a crash loop. Rate-limit restarts, record exit reasons, and transition to an intervention-required state if thresholds are exceeded.

## 20. Graceful Degradation and Safe Modes

When full functionality cannot be provided, a program can transition into degraded mode:

- Read-only mode when writes are unsafe.
- Disabling features that depend on a failing service.
- Returning cached data with freshness metadata if business rules allow.
- Pausing new request intake to drain the current queue.
- Rejecting sensitive operations when permissions or state cannot be verified.

### 20.1. Fail Open vs. Fail Closed

For certain decisions, a system must choose:

- **Fail open:** continue permitting operations when a condition cannot be verified.
- **Fail closed:** deny operations when verification fails.

The choice depends on risk. For instance, if access permissions cannot be verified, fail closed is usually required. For a non-essential display widget, a fallback may allow the rest of the page to proceed.

### 20.2. Degradation Must Be Explicitly Communicated

If returning stale data, approximate results, or partially disabled features, the UI and API should indicate the degraded status. Do not return a response that looks complete when a mandatory step was skipped.

## 21. Timeout, Deadline, and Cancellation

A timeout is a limit on waiting duration; a deadline is the final point in time by which the entire operation must finish; cancellation is a request to stop work. They are related, not synonymous.

### 21.1. Timeouts Need a Budget

One request may call multiple services sequentially. If each call has an independent timeout longer than the remaining time, total duration can exceed the deadline. Propagate deadlines or remaining time budgets across layers.

### 21.2. Timeouts Do Not Prove an Operation Did Not Occur

Over a network in particular, a client timeout can occur after the server already committed. Operation IDs or idempotency keys are needed to query and retry safely.

### 21.3. Cancellation Must Propagate in a Controlled Manner

When a request is canceled, subtasks and pending I/O should receive cancellation signals if the API supports them. However, wait for terminal states before releasing resources they are still using.

### 21.4. Do Not Retry After the Deadline Expires

If the request has exhausted its allowed time, retrying creates extra load with no chance of returning a timely result. Work may be logged for background processing if the contract allows; otherwise, terminate the request.

## 22. Logging, Metrics, and Tracing for Errors

Diagnostics must answer: what error occurred, where it happened, who it affected, how often it repeats, and whether it recovered.

### 22.1. Structured Logging

A structured log record might include:

~~~text
timestamp=...
level=ERROR
category=ENVIRONMENT
code=DEPENDENCY_TIMEOUT
operation=load-profile
request_id=req-...
dependency=profile-service
attempt=2
retryable=true
cause=connect-timeout
~~~

Specific fields depend on the system. Avoid logging passwords, tokens, secret keys, sensitive payloads, or unnecessary personal data.

### 22.2. Metrics

Useful metrics:

- Error counts by category and code.
- Error rate over total requests.
- Retry counts and retry successes.
- Timed-out and canceled request counts.
- Queue depth and resource wait times.
- Open handle/socket counts.
- Memory, CPU, disk, and connection pool utilization.
- Circuit breaker open counts.
- Worker or process restart counts.

Do not use request IDs or free-form error messages as high-cardinality labels. Use stable error codes and appropriate resource groups.

### 22.3. Tracing

Traces link errors across layers or services. Attach spans to dependency calls, retries, transactions, and cleanup. This helps distinguish application bugs from external service failures.

### 22.4. Separate User Errors from System Errors

Dashboards should separate expected validation errors from resource, environment, and programming errors. Lumping everything into a single error rate can mislead operations on incident severity.

## 23. Testing Error Paths and Recoverability

A program tested only on the happy path often hides bugs in cleanup, timeouts, and partial state.

### 23.1. Data Testing

- Missing fields, wrong types, malformed formats, and out-of-range values.
- Payloads exceeding limits.
- Old and new schema versions.
- Duplicate, missing, or inconsistent records.
- Truncated data or bad checksums.

### 23.2. Resource Testing

- Failed memory allocations.
- Descriptor or connection pool exhaustion.
- Full queues.
- Disk full or quota exceeded.
- Long-held locks and blocked workers.
- CPU saturation and sudden traffic bursts.

### 23.3. Environment Testing

- Missing or malformed configuration files.
- Denied access permissions.
- Unreachable DNS or dependent services.
- Timeouts, connection resets, and invalid certificates.
- Disappearing devices or mount points.
- System clock skew.

### 23.4. Programming Error Testing

- Violated invariants in test environments.
- Races, deadlocks, and use-after-close.
- Invalid states during cancellation or shutdown.
- Failures at every intermediate step of multi-step workflows.
- Duplicate completions and late callbacks.

### 23.5. Fault Injection

Fault injection deliberately induces failure conditions to verify responses: making a dependency call time out, failing an allocation, completing a write only partially, or stopping a worker mid-step.

Run this in controlled test environments with scoped blast radius. The goal is to verify invariant preservation, proper cleanup, and diagnosable error reporting.

### 23.6. Verify Recovery, Not Just Error Detection

After injecting an error, verify:

- Were resources released?
- Does data remain consistent?
- Does the request have a clear terminal state?
- Did retries create duplicate side effects?
- Did the component return to normal service?
- Are logs and metrics sufficient to understand what happened?

## 24. Comprehensive Example: Handling a Report Generation Request

Suppose a service receives a request to generate a report, reads data from a database, writes an output file, and returns the path to the user.

### 24.1. Possible Errors

| Step | Error | Primary Category | Response |
| --- | --- | --- | --- |
| Receive request | Missing date range | Data | Reject and request correction |
| Validate | End date before start date | Data | Return business validation error |
| Acquire connection | Pool temporarily out of slots | Resource | Bounded wait or controlled rejection |
| Query | Database timeout | Environment | Bounded retry if operation is safe |
| Process | Formula violates invariant | Programming | Log diagnostics, halt request or appropriate component |
| Write file | Disk full | Resource/Environment | Do not publish partial file; alert operations |
| Send response | Client disconnected | Environment/Comm | Clean up resources; save result if contract supports status polling |

### 24.2. Stateful Workflow

~~~text
RECEIVED
   |
   v
VALIDATED
   |
   v
DATA_LOADED
   |
   v
REPORT_BUILT
   |
   v
FILE_COMMITTED
   |
   v
COMPLETED

Any step may transition to:
FAILED / CANCELLED / TIMED_OUT
~~~

Do not return COMPLETED before the file is written and committed per contract. If file writing fails midway, temporary files must be cleaned up or quarantined; never let users download an incomplete result.

### 24.3. Retry and Status Lookup

If the client times out after the server committed the file, the request can be queried using an operation ID. If the client resends with the same idempotency key, the server can return the saved result instead of generating a second report.

## 25. Decision Workflow for Error Handling

Upon receiving an error, follow this sequence:

1. **Establish the facts:** did the operation occur, not occur, or is the outcome unknown?
2. **Classify the cause:** data, resource, environment, or programming.
3. **Determine attributes:** transient/persistent, expected/unexpected, retryable or not.
4. **Determine scope:** single record, request, worker, dependency, or process.
5. **Protect state:** stop unsafe operations, preserve invariants, and prevent duplicate side effects.
6. **Clean up:** release resources according to ownership and dependency order.
7. **Select response:** reject, retry, fallback, rollback, compensate, quarantine, restart, or fail fast.
8. **Propagate error:** preserve cause, stable error code, and necessary context.
9. **Observe:** emit logs, metrics, and traces without exposing sensitive data.
10. **Verify recovery:** check post-error state and ability to continue serving.

## 26. Common Misconceptions

**Misconception 1 — "Every error should be retried."**  
Data errors and programming errors usually do not self-heal; retrying can duplicate side effects or overload systems.

**Misconception 2 — "Transient means retrying is always safe."**  
The operation might have committed before the response was lost. Idempotency and outcome must be evaluated.

**Misconception 3 — "Data errors are only user errors."**  
Corrupted stored data, incompatible schemas, or inconsistent state are also data errors.

**Misconception 4 — "Resource exhaustion is always an environment error."**  
It can be caused by leaks, unbounded queues, or algorithms spawning excessive work; the root cause lies in the program.

**Misconception 5 — "Misconfiguration is a programming error."**  
The code may be correct while the deployment environment supplied configuration violating the contract.

**Misconception 6 — "Catching an exception and continuing constitutes recovery."**  
If state is corrupted, continuing can trigger cascading failures. Scope and consistency must be established.

**Misconception 7 — "Rollback can undo everything."**  
External service side effects or committed operations may require compensation instead of technical rollback.

**Misconception 8 — "A timeout means the operation did not happen."**  
The client might lose the response after the server finished. Use status lookups or idempotency keys.

**Misconception 9 — "Default values always keep the program running safely."**  
Meaningless defaults can hide errors and corrupt business data.

**Misconception 10 — "Restarting always fixes the bug."**  
Restarts do not fix corrupted data, bad config, or deterministic logic bugs; they can create crash loops.

**Misconception 11 — "Cleanup is secondary after handling an error."**  
Improper cleanup causes leaks, double-closes, or failures in subsequent executions.

**Misconception 12 — "One generic error code is enough."**  
Callers and operations teams need stable codes, categories, causes, and context to choose the right action.

## 27. Knowledge Self-Check

### Scenario A: Malformed Data

A request sends an unparseable date. Should the same payload be retried after a few seconds?

**Hint:** No. This is a persistent data error for that payload; return a validation error so the sender can fix it.

### Scenario B: Connection Pool Full

A request fails to acquire a connection because all slots are busy. What must be checked before retrying?

**Hint:** Check queue wait, deadline, connection hold times, and whether the pool is leaking or overloaded. Retries/waits must be bounded and paired with backpressure.

### Scenario C: Permission Denied

The program cannot read a config file due to missing permissions. Which category is this and how should it respond?

**Hint:** Environment/permission error. Report the denied resource and operation; fix permissions per policy without auto-elevating privileges.

### Scenario D: Broken Invariant

A queue shows a negative item count due to a concurrency bug. Should you just reset it to 0 and continue?

**Hint:** Not before understanding the state. This indicates a programming or synchronization bug; isolate and protect data, and gather diagnostics.

### Scenario E: Timeout After Commit

A client times out creating an order, though the server may have committed. What can retrying create?

**Hint:** Duplicate orders. Use an idempotency key or a status query API by operation ID.

### Scenario F: Mid-Write Failure

A report is partially written before the disk fills up. Should you return the file path as a success?

**Hint:** No. Publish only after commit; temporary files must be cleaned up or quarantined.

### Scenario G: Dependency Failing Continuously

Multiple workers retry immediately against an overloaded service. What can happen?

**Hint:** A retry storm increases load and prolongs the outage. Use backoff, jitter, concurrency limits, and circuit breakers.

### Scenario H: Repeated Restarts

A supervisor restarts a process, yet it keeps crashing due to missing configuration. What needs to change?

**Hint:** Fail startup with a clear configuration error, cap restarts/backoff, and require configuration fixes rather than looping endlessly.

## 28. Key Takeaways

**Classifying errors by cause guides appropriate handling and recovery scope.** The four main categories are data errors, resource errors, environment errors, and programming errors; each has distinct characteristics and risks.

- Data errors require validation, rejection, quarantine, or data recovery; never retry the exact bad payload.
- Resource errors require load limiting, cleanup, backpressure, and checking leaks/quotas.
- Environment errors require verifying configuration, permissions, the OS, and dependencies; retry only conditionally.
- Programming errors require protecting invariants, gathering diagnostics, fixing logic, or isolating untrusted scopes.
- Transient/persistent, retryable, severity, and scope are complementary dimensions to causal classification.
- Retries must have deadlines, limits, backoff, and guaranteed idempotency when side effects exist.
- Fallback, rollback, compensation, checkpoints, and restarts address different kinds of state.
- Resource cleanup is part of error handling; cleanup errors must not mask the primary cause.
- Stable error codes, causes, request IDs, logs, metrics, and traces aid diagnosis and recovery.
- Testing must cover invalid data, exhausted resources, failing environments, partial state, and shutdown paths.

A resilient system not only detects errors but also maintains consistent state, limits blast radius, and applies appropriate recovery. This is a foundational principle of **program and software runtimes in general**, independent of programming language.
