# Distinguishing Proper Error Reporting from Unintentional Error Suppression

When an operation fails, the system must make clear what happened, which work completed, which did not, and who is responsible for handling it next. Properly reported errors enable callers to fix data, retry, request permissions, or escalate incidents to operators. Conversely, if code catches an exception and ignores it, returns a default value, or turns a failure into a false success, the system may continue in a broken state without anyone noticing.

Not every exception must propagate straight to the user. A layer may handle an error if it understands that error, has a valid recovery path, and can prove the outcome after recovery. For instance, a repository may translate a connection error into a contextualized infrastructure error; an API boundary may map a validation error into a 400 response; a worker may retry a transient error per policy. What matters is that errors are handled intentionally, retain necessary cause, and remain observable.

This lesson explains how to distinguish proper error handling from unintentional error suppression. The focus is on error classification, handling ownership, catch boundaries, preserving causes, fallbacks/retries, async error handling, cleanup, logging, and designing tests proving errors are not swallowed.

After this lesson, learners will be able to:

- Distinguish error reporting, error handling, error propagation, and error suppression.
- Classify errors by recoverability and handling responsibility.
- Determine which layer should catch exceptions and which should let errors propagate.
- Identify error-swallowing patterns such as empty catches, returning defaults, or logging and continuing.
- Wrap exceptions while preserving cause and context.
- Design fallbacks, retries, and cancellations without turning failures into false successes.
- Test synchronous errors, Promise/async errors, cleanup, and errors thrown during recovery.
- Design tests verifying error contracts, side effects, logs/traces, and uncorrupted data.

## 1. Distinguishing error reporting from error handling

The following concepts are often confused:

| Concept | Meaning | Example |
|---|---|---|
| Raising/throwing | An operation cannot continue along the success path and produces an error signal | Function throws `PaymentDeclinedError` |
| Propagation | Error passes up to the caller so a layer with sufficient context can decide | Repository cannot handle DB error so propagates it to service |
| Handling | Responsible layer takes a valid action when the error occurs | API turns `ValidationError` into a 400 response |
| Reporting | Communicating error details to caller, logs, metrics, traces, or ops channels | Recording error code and correlation ID |
| Recovery | Taking action so the system continues in a valid state | Retrying an idempotent request or rolling back a transaction |
| Suppression | Removing or distorting the error signal so callers/observers miss the failure | Catching exception and returning `true` |

An error can be handled at one layer and reported at another. For example, a service performs rollback while still throwing a business error to the API boundary; the API boundary maps the error to a structured response; telemetry records the error with a request ID. This is intentional handling, not suppression.

### 1.1. Proper handling does not always mean rethrowing

If the current layer has sufficient information to recover and verify the outcome, it may handle the error instead of propagating it. Examples:

- Cache is unavailable, but the primary data source can be read and return accurate results per policy.
- A transient connection error is retried within limits and the retry succeeds.
- A missing optional field is replaced with a contract-specified default.
- A validation error is converted into a structured list of input errors.

In these cases, recovery behavior must conform to the contract and must not hide critical errors. If the fallback also fails, the failure must be reported clearly.

### 1.2. When is ignoring an error suppression?

Ignoring an exception is suspicious when:

- The caller receives a successful outcome even though the primary operation did not finish.
- An undefined default value is returned as if it were real data.
- Data is only partially written, yet the response reports completion.
- Errors are logged at low severity or without context, making them undetectable.
- An error is replaced with a generic exception without preserving its cause.
- Retries or fallbacks fail, yet execution continues.
- A serious programming defect is treated like an ordinary input error.

## 2. Classifying errors before deciding how to handle them

Do not use the same strategy for every exception. Classify by origin, recoverability, impact, and owning layer.

| Error group | Example | Typically appropriate handling |
|---|---|---|
| Validation/input | Missing required field, bad format, out of range | Return structured error; no automatic retry |
| Business/domain | Insufficient stock, disallowed state, payment declined | Return clear business outcome; do not treat as infra error |
| Authentication/authorization | Expired token, unauthorized | Reject per security contract; do not leak data |
| Transient infrastructure | Timeout, brief connection loss, recoverable rate limit | Bounded retry if safe; otherwise report error |
| Permanent infrastructure/configuration | Wrong credential, wrong endpoint, incompatible schema | Report operational error; do not retry indefinitely |
| Data/integrity | Unique key violation, foreign key violation, conflicting data | Map by cause; protect transaction and investigate |
| Concurrency/conflict | Optimistic lock conflict, deadlock victim | May retry entire operation if safe and bounded |
| Programming/defect | Unexpected null dereference, broken invariant | Do not turn into generic business error; report clearly to fix |
| Cancellation/deadline | Caller cancels, request expires | Stop work and clean up; avoid unintended continued effects |

### 2.1. Business errors are not necessarily unexpected exceptions

Some systems represent business errors using response types or result objects rather than exceptions. For instance, a declined payment is a predictable business outcome. Whether using exceptions or `Result` types, tests must still verify callers receive a clear status and never mistake it for a successful payment.

### 2.2. Transient vs. permanent errors

An error should only be retried when there is reason to believe a subsequent attempt may succeed and retrying is safe. Network timeouts may be transient; wrong credentials usually do not fix themselves a few milliseconds later. Retrying configuration errors indefinitely only generates load and masks the root cause.

### 2.3. Do not classify solely by exception name

A `DatabaseException` can represent a temporary timeout, a constraint violation, or a configuration mistake. Read error codes, causes, operations, and context. Never treat every exception from one library as identical.

## 3. Who is responsible for handling errors?

An error should be handled at the layer with enough context to make a meaningful decision. Lower layers typically provide technical context and preserve causes; higher layers understand business impact and decide responses or recovery.

### 3.1. Example division of responsibilities

```mermaid
flowchart TD
    A[Database driver] -->|DB exception + cause| B[Repository]
    B -->|DataAccessError + cause| C[Domain service]
    C -->|Domain result/error| D[API boundary]
    D -->|HTTP status + safe error body| E[Client]
    B --> F[Structured logs / traces]
    C --> F
    D --> F
```

This diagram illustrates one layering approach. Real systems may organize differently, yet must clearly define which layer:

- Can recover from the error.
- Can map the error to business concepts.
- Can decide the response to the client.
- Is responsible for logging/metrics/tracing.
- Is responsible for cleanup or rollback.

### 3.2. Repositories should not pretend reads succeeded

If a DB query fails due to timeout, a repository should not return an empty list as if zero records existed, unless the contract explicitly defines that data source as optional with a verified fallback. `[]` and "unable to read data" are two distinct states.

### 3.3. Services should not collapse all errors into generic business errors

If a service catches every exception and throws `OrderRejectedError`, the caller cannot distinguish an order rejected by business rules from an unavailable database. Preserve error type and cause, or intentionally map to sufficiently specific error codes.

### 3.4. API boundaries should not return internal details

The API boundary may convert internal errors into safe 500 responses, while internal logs retain stack traces/causes and correlation IDs per policy. Never include stack traces, SQL, tokens, or sensitive data in public responses.

## 4. Narrow vs. broad catch blocks

`catch` creates a boundary where code can handle, transform, or record errors. The broader the catch scope, the easier it is to accidentally catch errors belonging to another layer's responsibility.

### 4.1. Prefer catching specific error types

Example pseudocode:

```java
try {
    paymentGateway.charge(command);
} catch (PaymentDeclinedException ex) {
    return PaymentResult.declined(ex.reason());
} catch (TransientGatewayException ex) {
    throw new PaymentUnavailableException("Payment provider unavailable", ex);
}
```

Payment declines become a business outcome; transient infrastructure failures preserve cause and propagate to the layer owning retry or response policy.

### 4.2. Risks of broad catches

```java
try {
    createOrder(command);
} catch (Exception ex) {
    return OrderResult.failed();
}
```

This code can catch validation errors, database errors, programming bugs, serialization errors, or unrelated library errors. Callers get only a generic result and may not know why the operation failed.

Broad catches belong only at true protective boundaries, such as top-level worker loops or API boundaries. Even there, you must:

- Record the error with appropriate context and severity.
- Map to a safe outcome without claiming success.
- Ensure cleanup.
- Avoid catching control signals like cancellation and continuing normally.
- Preserve cause and classification so operations can investigate.

### 4.3. Empty catches

```javascript
try {
  await repository.save(order);
} catch (error) {
  // ignored
}
```

An empty catch is a strong sign of swallowed errors. If saving is mandatory, subsequent code might send an email or return success even though data was never persisted.

If an error truly can be ignored, document the exact rationale in code, restrict which error type may be ignored, and test that this behavior matches the contract. Never use generic comments like `ignore error` as a substitute for a design decision.

## 5. Common error-suppression patterns

### 5.1. Catching and returning a default value

```python
def load_balance(account_id):
    try:
        return repository.read_balance(account_id)
    except Exception:
        return 0
```

If the real balance is 500,000 but the database times out, the caller gets 0 and may make wrong decisions like declining payments or displaying an empty account. Default values are valid only when the contract explicitly specifies them as fallbacks for the exact error type.

### 5.2. Catching and returning success

```javascript
try {
  await sendConfirmation(order);
} catch (error) {
  return { success: true };
}
```

If sending confirmation is mandatory for completing the operation, returning `success: true` is wrong. If email is a post-commit side effect retryable later, the business operation may succeed, yet the system must record the email as pending rather than pretending it was sent.

### 5.3. Logging and continuing

```javascript
try {
  await reserveInventory(order);
} catch (error) {
  logger.warn("reserve failed");
}

await markOrderConfirmed(order.id);
```

If reservation is mandatory, continuing to confirm the order creates inconsistent state. Logging is not error handling. After logging, code must still halt, roll back, transition to a failed state, or run a defined fallback.

### 5.4. Turning errors into `null`, `false`, or an empty list

These values usually carry specific business meanings:

- `null`: no value or not found.
- `false`: condition not met.
- `[]`: zero items.

Using them to represent "failed to read due to error" prevents callers from distinguishing genuinely empty data from failed operations. Use result types distinguishing success/error or throw an appropriate error.

### 5.5. Catching, logging, and failing to rethrow

```java
try {
    repository.save(entity);
} catch (DataAccessException ex) {
    logger.error("save failed", ex);
}
```

Logs contain the stack trace, yet the caller proceeds as if save succeeded. If the current layer cannot handle it, let the error propagate or throw a new error with cause. Avoid logging and rethrowing at every single layer to prevent duplicate logs; choose one layer to own primary reporting.

## 6. Preserving cause when wrapping exceptions

Sometimes low-level technical errors should not leak directly into high-level abstractions. Wrapping an error with an exception suited to the current abstraction is fine, provided the cause is preserved.

### 6.1. Wrapping with cause preserved

```java
try {
    database.execute(query);
} catch (SQLException ex) {
    throw new OrderStoreUnavailableException(
        "Cannot persist order " + orderId,
        ex
    );
}
```

The new exception adds order-layer context while preserving the original SQL error as cause for diagnostics.

### 6.2. Wrapping while losing cause

```java
catch (SQLException ex) {
    throw new RuntimeException("Order save failed");
}
```

This snippet drops the root cause. Logs show only a generic message, making it hard to distinguish timeouts, constraint violations, and connection failures.

### 6.3. Preserving error type and context

When translating exceptions, preserve:

- Cause/inner exception.
- Meaningful error code or category.
- Operation being executed.
- Necessary resource ID or business key, if non-sensitive.
- Retryability or transient status when determinable.
- Correlation/trace ID at the observability layer.

Never stuff full request bodies, tokens, passwords, or personal data into exception messages. Context must aid investigation without causing data leaks.

### 6.4. Avoiding semantic distortion during translation

Do not turn `PaymentDeclinedException` into `PaymentUnavailableException`; business errors and infrastructure errors have different retry behaviors. Similarly, do not turn authorization errors into "not found" errors unless the security contract requires hiding resource existence.

## 7. Intentional fallbacks

A fallback is an alternative plan when the primary source or operation is unavailable. A fallback is valid only when specified and when it does not degrade correctness beyond permitted limits.

### 7.1. Valid fallback examples

- Cache unavailable, read primary source if primary is healthy.
- Recommendation service unavailable, return pre-approved popular list if product permits.
- Avatar service fails, display default image because avatars are optional.
- Non-essential feature unavailable, continue main flow and mark secondary feature incomplete.

### 7.2. Dangerous fallback examples

- Cannot read balance, return 0 and proceed with payment.
- Cannot check permissions, default to allow.
- Cannot fetch price, use client-supplied price.
- Cannot reserve stock, still confirm order.
- Cannot write audit, skip even though audit is mandatory.

### 7.3. Defining fallbacks in the contract

A fallback must define:

1. Which error types trigger the fallback.
2. Where replacement data comes from.
3. How stale or imprecise replacement data may be.
4. Whether the caller is notified of the fallback.
5. Whether metrics/logs/traces monitor it.
6. Whether fallback has time or count bounds.
7. What the final outcome is if the fallback also fails.

Without defining these points, fallbacks easily become error-suppression paths.

## 8. Retries and distinguishing retryable errors

Retries can recover transient failures, but retrying the wrong error type or retrying non-idempotent operations makes things worse.

### 8.1. Conditions for safe retry

- Error is classified as transient or retryable.
- Operation is idempotent or has an idempotency key/deduplication capability.
- Prior transaction rolled back or unknown outcome is resolved via safe lookup.
- Attempt limit and overall deadline exist.
- Backoff is used, optionally with jitter.
- Every attempt is traceable.

### 8.2. Do not retry permanent errors

Examples that usually should not auto-retry:

- Malformed request schema.
- Unauthorized access.
- Payment declined for insufficient funds.
- Wrong or expired credentials without refresh.
- Invariant violation from invalid data.

Retrying only increases load or repeats the same failure.

### 8.3. Exhausted retries must be clearly reported

If retries hit the limit and still fail, the caller must receive the appropriate final error. Do not return false success or fake defaults. Preserve attempt count, final error, and key causes.

### 8.4. Do not blindly retry when commit outcome is unknown

If a request may have committed while the response was lost, retrying a payment creation call could double-charge. Use an idempotency key or look up state by business key before resending.

## 9. Handling exceptions in asynchronous code

Async errors are easier to swallow because exceptions happen after the current function returns or Promises/Futures are not awaited.

### 9.1. Unawaited or unreturned Promises

```javascript
async function createOrder(command) {
  notifyWarehouse(command); // Promise left floating
  return repository.save(command);
}
```

If `notifyWarehouse` rejects, the caller may never observe the failure; depending on the runtime, it may become an unhandled rejection. If notification is mandatory, `await` and handle it per contract. If it is a post-commit side effect, use a durable mechanism such as an outbox or worker.

### 9.2. Catching errors in async callbacks

```javascript
items.forEach(async item => {
  await processItem(item);
});
```

`forEach` does not wait for Promises to settle. Exceptions inside the callback do not automatically propagate to the enclosing function. Use `Promise.all`, a `for...of` loop, or orchestration matching batch semantics.

### 9.3. Promise chains swallowing errors

```javascript
return saveOrder(order)
  .catch(error => {
    logger.error(error);
  });
```

The `.catch()` handler returns normally, so the resulting Promise may resolve successfully with `undefined`. If not recovering, rethrow or return an explicit error result type.

### 9.4. Background workers

Workers need per-message processing boundaries:

- Success: ack message after durable processing.
- Retryable error: do not ack or schedule retry per broker mechanism.
- Non-retryable error: move to dead-letter or an investigable error state.
- Unexpected error: log/trace, avoid accidental ack, and avoid uncontrolled crash loops.

Do not catch all errors and ack the message merely to keep the worker running; that can permanently lose work.

## 10. Cancellation and timeout are not ordinary errors

Cancellation is a signal requesting work to stop. Timeout is exceeding a time limit. Some runtimes represent them via exceptions or cancellation tokens.

### 10.1. Do not swallow cancellation

If code catches all exceptions and continues, it may ignore the caller's cancellation signal. The system keeps calling downstream services or writing data when no one is waiting anymore.

Upon cancellation:

- Stop safely stoppable work.
- Cancel or propagate cancellation to child calls.
- Clean up resources and transactions.
- Avoid starting unnecessary new side effects.
- Preserve framework cancellation semantics.

### 10.2. Timeouts across different layers

Client timeouts, HTTP server timeouts, query timeouts, lock wait timeouts, and downstream timeouts can have different causes and states. Do not map all of them to one generic error if callers need different retry decisions.

### 10.3. Testing cancellation

- Cancel before operation starts.
- Cancel while awaiting a dependency.
- Cancel after partial work executed.
- Verify cleanup and rollback per transaction boundaries.
- Verify no unintended continued effects occur.
- Verify caller receives cancellation or timeout status per contract.

## 11. Cleanup and errors thrown during cleanup

`finally`, `defer`, `using`, context managers, or try-with-resources ensure resources are released regardless of success or failure. However, cleanup itself can throw errors.

### 11.1. Cleanup must not mask the primary error

Suppose a write operation throws `SaveError`, and then closing the stream throws `CloseError`. If the cleanup error overwrites the primary error, investigators may see only `CloseError` and lose why the write failed.

Some languages/frameworks support suppressed exceptions to attach secondary errors alongside primary ones. Understand the exact semantics.

### 11.2. Precedence rules

- If the primary operation failed and cleanup also fails, preserve the primary error and attach cleanup errors as suppressed/secondary causes when possible.
- If the primary operation succeeded but cleanup fails, decide whether cleanup is mandatory or a warning per contract.
- Never ignore cleanup failures on critical resources like transactions/connections if that could poison a pool or leave locks held.

### 11.3. Java try-with-resources example

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        repository.save(connection, order);
        connection.commit();
    } catch (Exception primary) {
        try {
            connection.rollback();
        } catch (Exception rollbackError) {
            primary.addSuppressed(rollbackError);
        }
        throw primary;
    }
}
```

This example illustrates preserving the primary error and recording the rollback error. Production code must adapt exception types, transaction frameworks, and connection handling to the actual libraries used.

## 12. Structured and observable error reporting

Proper error reporting provides enough information for recipients to understand the error class and act, without exposing sensitive data.

### 12.1. Structured error responses

Example validation error response:

```json
{
  "code": "ORDER_VALIDATION_FAILED",
  "message": "Order request is invalid",
  "details": [
    {
      "field": "items[0].quantity",
      "reason": "must be between 1 and 10"
    }
  ],
  "correlationId": "req-test-1001"
}
```

Public responses contain only client-appropriate information. Exclude stack traces, SQL statements, credentials, tokens, and unnecessary personal data.

### 12.2. Structured logs

Internal logs may record:

- Error category/code.
- Operation and component.
- Permitted resource ID or business key.
- Request/correlation/trace ID.
- Retry attempt and retryability.
- Exception type, cause chain, and stack trace per policy.
- Transaction/workflow state if relevant.

Do not log secrets, access tokens, passwords, payment credentials, or full sensitive payloads. Mask or strip sensitive fields.

### 12.3. Log once at the owning layer

If every layer logs the same exception and rethrows, one failure generates duplicate log entries. This creates noise and skews incident counts. Decide:

- Lower layers add technical context and preserve cause.
- Recovering layers record retries/fallbacks.
- The final layer handling or terminating the request logs the official failure.

Multiple layers may log if each records a distinct event, but avoid repeating the same raw stack trace with no new information.

### 12.4. Metrics and traces

Metrics track error counts by category, retry rates, fallbacks, dead-letters, timeouts, and recoveries. Traces link requests to downstream calls and workers. An isolated log message without a correlation ID is very difficult to trace in distributed systems.

## 13. Error contracts and error mapping

An error contract describes how an operation represents failure modes. It helps clients distinguish fixable errors, retryable errors, and errors requiring support.

### 13.1. Components of an error contract

- Status or result category.
- Stable error code.
- Safe, understandable message.
- Field-level details when appropriate.
- Retryability or action guidance when committed.
- Correlation/request ID.
- Rules regarding post-error side effects and state.

### 13.2. Do not let one error code represent every cause

If `ORDER_FAILED` is used for validation, authorization, database timeout, and programming bugs, clients cannot react properly. Provide categories or codes specific enough for callers to choose behavior without exposing internals.

### 13.3. Do not leak internal information in responses

For example, SQL errors should not return raw queries or database hostnames. Return `SERVICE_UNAVAILABLE` with a correlation ID, while internal logs retain controlled causes and stack traces.

## 14. Designing tests to catch swallowed errors

Tests must induce errors at specific dependencies or steps and verify errors are handled per contract—not merely check that code does not crash.

### 14.1. Questions for each test

- Which error was induced?
- Which layer receives the error first?
- Which layer is responsible for handling it?
- What does the final caller observe?
- Was any error turned into success, null, false, or an empty result?
- Did any side effect occur after an error that was required to halt?
- Are cause, error code, and correlation ID preserved?
- Are there retries/fallbacks; what are their limits and final outcome?

### 14.2. Testing empty or broad catches

Inject an error into the repository during order creation:

- Repository throws a deterministic error.
- Service/API must not return an order-created success response.
- No partial order or order items exist.
- Error response has the expected code.
- Logs/traces contain request ID and category per contract.
- Error is not turned into an empty list or zero total.

### 14.3. Testing cause preservation

- Dependency throws an original error with an identifiable code or message.
- Adapter wraps the error in an appropriate exception.
- Test checks the cause chain still contains the original error.
- New error category reflects the true nature—not turning business errors into infrastructure errors or vice versa.

### 14.4. Testing fallbacks

- Inject the exact error type allowed to trigger fallback.
- Verify fallback is called and output meets the contract.
- Inject an error outside fallback scope and verify it is not suppressed.
- Inject an error into the fallback itself and verify the final failure is clearly reported.

### 14.5. Testing retries

- First attempt hits transient error, next succeeds: verify call count and outcome.
- All attempts fail: verify caller receives final error.
- Permanent error: verify no retry.
- Deadline expires: verify stop and cleanup.
- Non-idempotent request: verify no blind retry or duplicate side effects.

## 15. Decision table for error handling

Example email-sending step after order commit:

| Condition | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| Is email a mandatory effect to complete the request? | Yes | No | No | No |
| Is the error transient? | Yes | Yes | No | Yes |
| Is there a durable outbox/retry? | No | Yes | Yes | No |
| Action | Report failure per contract; do not fake success | Mark pending send and retry in background | Route to error/dead-letter state or ops handling | Report clear error or incomplete status; do not ignore |

Table is illustrative. If email is not a business completion condition and an outbox committed alongside the order, the API can return order-creation success while email is pending. However, the system must persist that pending status and have a resending mechanism.

## 16. Verifying zero post-error side effects

A swallowed error often shows up as code continuing to run operations that should have halted.

For example, when inventory reservation fails:

- Order must not be confirmed if reservation is mandatory.
- Payment capture request must not be sent.
- `OrderConfirmed` event must not be emitted.
- Transaction must roll back if writes share the transaction.
- If prior effects committed, workflow must transition to a defined recovery state.

Tests should check both "what must happen" and "what must not happen". Spies/mocks can verify downstream calls were not invoked; database assertions verify no partial data exists.

## 17. End-to-end example: errors during order creation

Suppose the flow is:

1. Validate request.
2. Create order and order items in a transaction.
3. Reserve inventory.
4. Commit order and reservation.
5. Write outbox event in the same transaction.
6. Worker sends confirmation email after commit.

### 17.1. Validation error

Expected result:

- API returns structured validation error.
- No transaction opened or no data written.
- Inventory, payment, and email are not called.
- No retry.

### 17.2. Database error before commit

Expected result:

- Transaction rolls back.
- No partial order, item, reservation, or outbox event in the transaction.
- API reports appropriate error, does not return success.
- Cause is retained in internal logs/traces.

### 17.3. Inventory unavailable yet retryable

Expected result depends on policy:

- If synchronous and inventory is mandatory, bounded retry; on exhaustion, report error and roll back uncommitted changes.
- If asynchronous workflow, may save pending/reservation-pending state and resume via worker, yet status must be represented clearly.
- Do not confirm order or charge payment if mandatory prerequisites are incomplete.

### 17.4. Email worker fails after commit

Expected result:

- Order and outbox event still exist because they committed.
- Worker does not mistakenly ack the message when sending fails.
- Retries per policy or moves to dead-letter after limit.
- Order creation API must not claim the email was sent if it was not.
- Email delivery state is observable and traceable.

## 18. Test case template for verifying error reporting and recovery

```markdown
## Test ID: ERR-ORDER-DB-01

- Requirement/Rule ID:
- API/operation:
- Component under test:
- Error category:
- Error owner/handling layer:

### Preconditions
- Initial data:
- Transaction boundary:
- Dependencies and state:
- Request/correlation ID:

### Fault injection
- Failure point:
- Exception/error code type:
- Retryable or permanent:
- Max attempts:

### Expected result
- Caller/API observes:
- Error code/category:
- Cause preserved:
- Fallback/retry/recovery:
- Post-error data state:
- Allowed/disallowed side effects:

### Observability
- Expected logs/metrics/traces:
- Sensitive data to mask:
- Correlation ID:

### Cleanup and evidence
- Transactions/resources released:
- Before/after snapshots:
- Retry attempts and outcomes:
- Execution status:
```

## 19. Common mistakes

**Catching and returning a default value.** Defaults can be mistaken for real data. Use only if the contract defines fallback for that exact error type.

**Empty catches or comment-only catches.** Callers have no idea the operation failed. Handle intentionally, rethrow, or return an explicit error result.

**Logging and continuing dependent operations.** Logging does not turn a failed operation into success. Stop, roll back, or transition to an appropriate recovery state.

**Catching all exceptions at every layer.** Destroys ownership and duplicates logs. Catch where handling decisions belong; let errors pass to the right layer.

**Wrapping exceptions without cause.** Loses diagnostic context. Use constructors/fields supporting inner causes.

**Turning business errors into infrastructure errors.** Callers might retry an operation that was permanently rejected. Preserve category and semantics.

**Infinite retries or retrying permanent errors.** Generates load and masks root causes. Limit attempt counts, deadlines, and classify retryability.

**Swallowing Promise rejections or failing to await mandatory tasks.** Functions may report success before tasks fail. Coordinate Promises/Futures properly.

**Swallowing cancellation.** Work keeps running after the caller cancelled. Propagate cancellation and clean up.

**Letting cleanup errors mask primary errors.** Preserve the primary exception and attach cleanup failures via language mechanisms.

**Returning internal errors to clients.** Can leak stack traces or secrets. Return safe error contracts and keep details in controlled telemetry.

**Testing only responses, not side effects.** API may return an error while data was still partially written. Read back state and check downstream calls.

## 20. Error handling review checklist

- Have error types and recoverability been classified?
- Does the catching layer have enough context and responsibility to handle it?
- Is the catch narrow to the error types being handled?
- Are there empty catches, log-only blocks, or default returns dropping error signals?
- When wrapping exceptions, are cause and error category preserved?
- Are business, auth, infrastructure, and programming errors distinguished?
- Are fallback triggers, replacement data, and status clearly defined?
- Do retries have limits, deadlines, backoff, and proper idempotency?
- Are Promises/Futures/async tasks awaited or coordinated properly?
- Are cancellation and timeouts propagated and cleaned up properly?
- Can cleanup errors mask primary errors?
- Do callers receive a clear error contract without false success?
- Does post-error data satisfy invariants and did transactions roll back/commit accurately?
- Are disallowed side effects prevented?
- Do logs/metrics/traces contain correlation and cause without exposing sensitive data?
- Are there tests for errors at each critical point, failed fallbacks, and exhausted retries?

## 21. Self-check questions

1. Why can catching an exception and returning `[]` hide a database read error?
2. When should a layer handle an error instead of rethrowing?
3. Why must wrapping an exception preserve its cause?
4. If retries are exhausted and still fail, what should the caller receive?
5. Why can `forEach(async ...)` prevent callback errors from propagating to the caller?
6. When cleanup throws an error while the primary operation already failed, what information must be kept?
7. Why should you not blindly retry when a client times out after a payment may have committed?
8. What test proves an inventory reservation failure is not swallowed and does not falsely confirm an order?

**Suggested answers:**

1. Because `[]` usually means zero records; callers cannot distinguish genuinely empty data from a failed query.
2. When the layer understands the error, has a valid recovery action, and can verify the outcome—such as falling back from cache to primary source or mapping validation errors.
3. Cause retains the original error, error code, and stack trace to distinguish causes like timeout, constraint, or connection failure.
4. A clear final error with appropriate category/cause; never false success or fake defaults.
5. `forEach` does not await callback Promises; rejections are not automatically awaited or propagated to the enclosing function.
6. Preserve the primary error and record cleanup errors as suppressed/secondary errors if the runtime supports it.
7. Because payment may have been processed despite the lost response; retrying can double-charge or create duplicate transactions if not idempotent.
8. Inject an error at inventory; verify the caller receives an error/pending state per contract, the order is not confirmed, payment/email are not called, and data rolls back or transitions to the proper recovery state.

## 22. Key takeaways for distinguishing proper error reporting from suppression

- Catch errors only at layers with sufficient context and responsibility to handle them.
- Empty catches, logging and continuing, or returning defaults can turn failures into false successes.
- Distinguish validation, domain, authorization, transient, permanent, concurrency, programming, and cancellation errors.
- If an error is not handled locally, let it propagate or wrap it while preserving cause and semantics.
- Fallbacks and retries must have conditions, limits, deadlines, and observable states.
- Never swallow Promise rejections, Future failures, or cancellation.
- Cleanup must execute without masking primary errors; record secondary errors.
- API responses must be safe; internal logs/traces need enough cause and correlation without secrets.
- Error tests must verify callers, post-error data, side effects, retries, and traceability.
- An error is only considered handled when recovery conforms to the contract and no corrupted state remains hidden.
