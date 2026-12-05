# Handler Error Classification

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help Spring Modulith modules communicate via business events, reducing direct dependencies and protecting business boundaries. When a listener receives an event, processing can fail for many reasons: a dependency is temporarily unavailable, the payload is invalid, business logic rejects the request, concurrency conflicts occur, or a programming error happens. Each error type requires a different response.

**Handler error classification** is the step of identifying the nature, recoverability, and next action when an event listener throws an exception or cannot complete the business operation. Proper classification enables bounded retries, avoids duplicate side effects, prevents hiding data errors, and provides clear information for operations.

## 1. Why Classify Errors?

Suppose the Inventory module receives `OrderConfirmed` to reserve stock. If the database temporarily loses connection, retrying after a short delay may succeed. If the event is missing `orderId`, retrying with the same payload will continue to fail. If stock is insufficient, that may be a business outcome requiring publishing `InventoryUnavailable` rather than treating it as an infrastructure error. If the handler has already reserved stock but the process stops before the publication is confirmed completed, the event may be redelivered and the handler must recognize the operation already performed.

A blanket policy that catches every exception and retries creates many problems:

- Permanent errors are retried endlessly, consuming resources and growing the backlog.
- Normal business errors are recorded as technical errors, causing false alerts.
- Programming errors are masked by retries, slowing down root-cause investigation.
- Side effects may be executed multiple times if the outcome of the previous attempt is unclear.
- Operators do not know which errors can self-recover and which require intervention.

Each handler should clearly identify which errors can be retried, which should terminate processing, which must transition to another business workflow, and which require investigation.

## 2. Common Error Categories

There is no single taxonomy that fits every system. The table below provides a practical model for classifying errors when handling application events:

| Error Category | Examples | Common Handling Approach |
| --- | --- | --- |
| Transient infrastructure | Database timeout, connection reset, broker or service temporarily disconnected. | Retry with backoff and limits; check the dependency. |
| Load throttling | HTTP 429, rate limit, exhausted pool, overloaded service. | Respect `Retry-After` if present, slow down, and retry in a controlled manner. |
| Contract/data error | Payload missing required fields, unsupported schema, deserialization failure. | Stop automatic retries; quarantine or dead-letter for investigation. |
| Business rejection | Insufficient stock, order already cancelled, payment declined. | Represent the business outcome with an appropriate state or event. |
| Concurrency conflict | Optimistic lock conflict, deadlock, unique constraint violation due to race condition. | Evaluate whether the transaction can be retried or the conflict must be handled. |
| Programming error | `NullPointerException`, violated invariant, mapping bug. | Record the error, fix the code; avoid blind retries. |
| Unknown outcome | Request timeout after the external system may have already executed the side effect. | Reconcile state and use an idempotency key before resending. |
| Configuration/permission error | Expired credentials, missing access permissions, wrong endpoint. | Stop the retry loop quickly; alert and fix configuration/permissions. |

Category names do not determine behavior mechanically. For example, a connection error may be transient, whereas incorrect DNS or a persistent firewall block will not resolve on its own. HTTP 5xx is often retryable, yet some 5xx responses can still occur after the target system has committed the side effect. Always consider the context and the dependency's contract.

## 3. Distinguishing Technical Errors from Business Outcomes

A listener does not always need to throw an exception when it cannot perform an action. If the result is a valid branch of the business logic, model it as a dedicated result or event.

For example, Inventory receives `ReserveInventoryRequested`:

- Database temporarily disconnected: technical error, retryable.
- Reservation ID does not exist: may be a data error or an invalid request.
- Insufficient stock: business outcome, can publish `InventoryUnavailable`.
- Order already cancelled: check state and return an appropriate result according to domain rules.

Do not throw `RuntimeException` for every insufficient-stock case and let the error handler retry repeatedly. That does not create more inventory and does not help a process manager understand which branch the saga should take.

An explicit result type can help separate business outcomes from technical exceptions:

~~~java
public sealed interface ReservationResult {
    record Reserved(UUID reservationId) implements ReservationResult {}
    record Unavailable(String reason) implements ReservationResult {}
    record OrderAlreadyCancelled() implements ReservationResult {}
}
~~~

Listener handling the result:

~~~java
@Component
@RequiredArgsConstructor
class ReserveInventoryListener {

    private final InventoryService inventory;
    private final ApplicationEventPublisher events;

    @ApplicationModuleListener
    void on(ReserveInventoryRequested request) {
        ReservationResult result = inventory.reserve(request);

        if (result instanceof ReservationResult.Reserved reserved) {
            events.publishEvent(new InventoryReserved(
                request.sagaId(),
                request.orderId(),
                reserved.reservationId()
            ));
        } else if (result instanceof ReservationResult.Unavailable unavailable) {
            events.publishEvent(new InventoryUnavailable(
                request.sagaId(),
                request.orderId(),
                unavailable.reason()
            ));
        } else if (result instanceof ReservationResult.OrderAlreadyCancelled) {
            events.publishEvent(new InventoryReservationRejected(
                request.sagaId(),
                request.orderId(),
                "ORDER_CANCELLED"
            ));
        }
    }
}
~~~

The records and service in the example are illustrative models. What matters is expressing business outcomes using meaningful data types or events, while reserving exceptions for situations where processing cannot complete under the technical contract.

## 4. Classification by Recoverability

A more practical question than the exception name is: if the same event is sent again, does the chance of success increase, and could it cause duplicate side effects?

| Recoverability | Indicators | Policy |
| --- | --- | --- |
| Retryable | The cause may resolve on its own after a short time and the operation can be safely repeated. | Retry with backoff, jitter, and limits. |
| Non-retryable | Fixed payload or condition causes subsequent attempts to keep failing. | Stop retrying; store error details and route to manual handling/DLT. |
| Business outcome | The system processed correctly, but the business outcome is rejection or unmet condition. | Publish an outcome event or transition business state. |
| Reconciliation required | Unknown whether the side effect at the target system has already occurred. | Look up state before retrying or compensating. |

Retryable does not mean infinite retries. A transient error can still persist; limit the number of attempts, total duration, and load. Non-retryable also does not mean deleting the event. The event can be kept in a dead-letter/quarantine store for data correction or controlled replay.

## 5. Building a Clear Exception Taxonomy

Creating exceptions aligned with handling semantics makes handlers and error policies easier to read. For example:

~~~java
public class RetryableEventException extends RuntimeException {
    public RetryableEventException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class NonRetryableEventException extends RuntimeException {
    public NonRetryableEventException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class EventContractException extends NonRetryableEventException {
    public EventContractException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

The code snippet illustrates a simple hierarchy; in Java, the parent class constructors should be designed to match the project's inheritance model and exception API. Separate classes can be used for connection errors, unsupported schemas, business errors, or unknown outcomes.

Do not classify solely by matching message strings. Messages can change across library versions or locales. Prefer exception types, structured error codes, and information from dependencies. If you must inspect the cause chain, limit the scope and preserve the original exception as the cause when wrapping.

Example of translating dependency errors:

~~~java
try {
    paymentGateway.capture(command);
} catch (SocketTimeoutException ex) {
    throw new RetryableEventException(
        "Payment gateway timed out",
        ex
    );
} catch (InvalidPaymentRequestException ex) {
    throw new EventContractException(
        "Payment request is invalid",
        ex
    );
}
~~~

In practice, an SDK may throw a more generic exception or wrap socket errors across multiple layers. Use the exception types and status codes provided by the official client, and distinguish timeouts before sending a request from timeouts after the request may have already been processed.

## 6. Errors in Synchronous and Asynchronous Listeners

Observed behavior depends on how the listener is invoked:

| Listener Style | Error Characteristics |
| --- | --- |
| Synchronous `@EventListener` | The listener typically runs on the publisher's dispatch thread; exceptions may propagate back to the publishing site depending on the multicaster and configuration. |
| `@TransactionalEventListener` | The listener is bound to a transaction phase; exceptions occur when the listener is invoked in the corresponding phase. |
| `@Async` listener | The listener runs asynchronously; exceptions cannot propagate back like a normal synchronous call. Requires appropriate async error configuration and observability. |
| `@ApplicationModuleListener` | Spring Modulith's module listener is processed asynchronously and after commit as configured by the annotation; the publication registry can track completion and incomplete publications. |

Do not assume the publisher receives every exception from an asynchronous listener. `publishEvent` may return before the listener finishes. If reliable internal event delivery tracking is needed, use an appropriate transactional listener and configure the Event Publication Registry with a persistent repository according to durability requirements.

With synchronous listeners, an exception propagating back to the publisher can fail the calling flow; that does not automatically mean the event has been durably stored for retry after a restart. With asynchronous listeners, rely on dedicated error handling and tracking mechanisms rather than only the publisher's logs.

## 7. Error Classification in Spring Modulith

The Spring Modulith Event Publication Registry tracks publications to transactional listeners. When a listener processes successfully, the publication is marked completed. If the listener fails and completion is not recorded, the publication may remain incomplete so the application can find and recover/resubmit it according to the API, configuration, and version in use.

The registry helps identify which deliveries have not been confirmed completed. It does not automatically decide whether every exception is retryable or non-retryable, does not distinguish business outcomes on behalf of the domain, and does not provide a safe infinite retry policy.

A classification flow might look like:

~~~mermaid
flowchart TD
    A[Listener receives event] --> B[Execute processing]
    B --> C{Exception thrown?}
    C -->|No| D[Commit processing and confirm publication]
    C -->|Yes| E[Classify root cause]
    E --> F{Valid business outcome?}
    F -->|Yes| G[Publish outcome event or update state]
    F -->|No| H{Safe to retry?}
    H -->|Yes| I[Retry with limit and backoff]
    H -->|No| J[Quarantine/DLT or intervention needed]
    I --> K{Limit reached?}
    K -->|No| B
    K -->|Yes| J
~~~

If using a persistent publication repository, test writing the publication and completion within the appropriate transaction boundaries. If using an in-memory store, incomplete state may be lost when the process stops; recovery capabilities after restart will be limited.

## 8. Controlled Retries

Retries are suitable for transient errors, but require a clear policy:

- Limit the number of attempts or total retry duration.
- Use exponential backoff and jitter where appropriate.
- Respect `Retry-After` or rate limits from the dependency.
- Do not retry fixed contract errors or permanent business errors.
- Avoid retrying too many events concurrently when a dependency is overloaded.
- Record attempts, causes, and retry timestamps.

For example, for a transient database error, you might retry after 1 second, 2 seconds, 4 seconds, and then stop or move to manual handling. This is only an example; backoff must be tuned to the system's latency and SLA.

Listener-level retries and publication retries are two different layers. An error handler may retry the same invocation before throwing the error out; the publication registry can help recover an incomplete publication afterward. Avoid configuring two retry layers that multiply unexpectedly. For example, 3 retries at the listener combined with 5 resubmits can produce far more executions than operators expect.

## 9. Dead-Letter and Quarantine for Non-Retryable Errors

When an event cannot be processed automatically, the system needs to retain information for investigation. With a broker, records can be routed to a dead-letter topic/queue. With internal application events, a quarantine table or a dedicated error-storage workflow can be used depending on the architecture.

Information that should be stored:

| Field | Purpose |
| --- | --- |
| `eventId` | Identifies the original event and supports idempotent replay. |
| `eventType`/`schemaVersion` | Identifies the payload contract. |
| `listener`/`module` | Identifies where processing failed. |
| `failureCategory`/`errorCode` | Classifies the error without depending on message text. |
| `firstFailedAt`/`lastFailedAt` | Tracks how long the error has existed. |
| `attemptCount` | Shows how many attempts have been made. |
| `correlationId` | Links the event to the business process. |
| `payload reference` | Reference to a safely stored payload if needed for investigation. |

Do not write tokens, passwords, or sensitive data to DLT/quarantine without proper access control and retention policies. If the payload contains personal data, define a retention period and deletion process.

Replay should only be performed after fixing the root cause or making a business decision. Preserve the original `eventId` to prevent duplicate effects; record who replayed it, why, when, and what the result was.

## 10. Idempotency When Handlers Can Re-run

An incomplete publication may be redelivered. A listener may also execute a side effect successfully and then the process stops before the registry records completion. Therefore, safe retries must go hand in hand with idempotency.

Common approaches:

- Use a stable `eventId` to identify an event.
- Store the processed `eventId` in the same transaction as the business state change.
- Use a unique constraint or an inbox table to prevent duplicate inserts.
- For external APIs, use a stable idempotency key for the same action.
- Before creating a side effect, check the current business state.

Do not generate a new `eventId` on each retry of the same event. If `eventId` changes, the receiving system may treat the retry as a new business operation and perform the effect again.

## 11. Handling Unknown Outcomes from External Systems

Timeouts or connection drops can occur after the target system has already executed the side effect. This is a special error category that needs separate classification, such as a payment request timing out when it is unknown whether the transaction was captured.

Do not immediately mark it failed and resend the command with a new idempotency key. Instead:

1. Store the step state as `UNKNOWN` or `RECONCILIATION_REQUIRED`.
2. Look up the transaction using the business key or the idempotency key already used.
3. If it succeeded, record the success outcome.
4. If it was not executed, retry with the same key according to the provider's contract.
5. If still unknown, keep the state requiring intervention and raise an alert.

Distinguish errors where the request could not be sent from errors where the response was lost after the request reached the target system. The two cases have different safety levels for retrying.

## 12. Do Not Swallow Exceptions or Falsely Mark Completion

A dangerous mistake is catching an exception and only logging it:

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    try {
        inventory.reserveFor(event.orderId());
    } catch (Exception ex) {
        log.error("Could not reserve inventory", ex);
    }
}
~~~

In this example, the listener finishes normally after catching the exception. The framework may consider the invocation completed, while the inventory reservation has not succeeded. The publication may be marked completed and the recovery mechanism will no longer know the event needs to be redelivered.

If the error must be retried or the publication needs to remain incomplete, let an appropriate exception propagate out of the listener after necessary logging, or route the error to an explicit business/quarantine workflow. Only finish normally when the handler has succeeded or recorded a valid business outcome.

Do not catch `Throwable` and hide severe JVM errors. If adding context is needed, wrap the exception while preserving the original cause. Avoid logging the same exception across multiple layers with repeated stack traces; choose a place with sufficient context to log it clearly once.

## 13. Testing Error Classification

Unit tests should verify that each exception or outcome is classified correctly. Integration tests need to check listeners, transactions, and the publication registry under configurations similar to production.

Cases to cover:

| Scenario | What to Verify |
| --- | --- |
| Dependency temporarily fails | Exception is classified as retryable and retried with limits. |
| Payload has wrong schema | No infinite retries; event is quarantined or contract error is reported. |
| Business rejection | Publishes an appropriate outcome event instead of treating it as an infrastructure error. |
| Optimistic lock conflict | Transaction is retried in a controlled way or conflict is handled explicitly. |
| Programming error | Not masked by infinite retries; logged and alerted. |
| Timeout after side effect | Reconciled before resending the operation. |
| Listener catches and swallows exception | Test detects publication is falsely marked complete or handler must be fixed. |
| Listener throws exception | Publication remains incomplete per registry behavior and can recover per configuration. |
| Retry succeeds | Side effect appears only once thanks to idempotency. |
| Retry limit exhausted | Event is moved to DLT/quarantine or requires-intervention state. |

Test the crash window: the side effect has committed but completion has not been recorded. When the event is redelivered, the handler must detect the duplicate and finish safely.

## 14. Observing Handler Errors in Production

Logs and metrics need to reflect both the error type and where it occurred. Useful fields include `eventId`, `eventType`, `listenerId`, `module`, `correlationId`, `failureCategory`, `errorCode`, `attemptCount`, and the publication identifier if available.

Metrics to track:

- Success/failure rates by listener and event type.
- Counts of retryable errors, non-retryable errors, and business outcomes.
- Retry counts, age of incomplete publications, and processing latency.
- Number of events in DLT/quarantine and age of the oldest event.
- Deserialization/schema mismatch error rate.
- Number of unknown-outcome errors awaiting reconciliation.
- Replay count and replay success rate.

Alerts should be based on thresholds and trends, not just total exception counts. A spike in timeout errors may indicate a degrading dependency; a single schema mismatch event after a deploy can indicate an incompatible publisher and consumer.

When investigating, identify the event and listener first, then examine the exception type/cause, failure category, transaction state, publication status, and whether side effects may have already occurred. Avoid logging the full payload if it contains sensitive data.

## 15. Handler Error Classification Checklist

- Each handler has a list of possible technical errors and business outcomes.
- Transient infrastructure errors are distinguished from data, configuration, and programming errors.
- Business rejections are expressed with appropriate domain results/events.
- Exception taxonomy is based on type or error code, not message strings.
- Retries have limits, backoff, jitter where appropriate, and do not retry permanent errors.
- `UNKNOWN` outcomes are reconciled before retrying or compensating.
- Handlers do not swallow exceptions when publications require recovery.
- Listeners are idempotent to tolerate duplicates and crash windows.
- DLT/quarantine retains enough metadata for investigation and controlled replay.
- Event Publication Registry is distinguished from business state and domain retry policies.
- Integration tests cover error categories, transactions, retries, replays, and side effects.
- Dashboards/alerts categorize errors by listener, event type, dependency, and backlog age.

Handler error classification helps the system choose the right response for each root cause: retry when recoverable, branch when it is a business outcome, quarantine when the payload cannot be processed, and reconcile when the side effect is unclear. Combining an exception taxonomy, idempotent listeners, the publication registry, bounded retries, and event-level observability makes application-event communication reliable without hiding errors or duplicating business effects.
