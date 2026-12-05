# Do Not Swallow Errors

In an event-driven system, an exception is the signal that a listener has not finished its work under the processing contract. If a listener catches an exception and exits normally, the framework may assume the event was processed successfully. The publication is marked completed, the message may be acknowledged, and the system loses the chance to retry or recover.

**Do not swallow errors** means never hiding an unhandled failure. When a listener cannot complete its work, it must let the exception reach the component responsible for retries or error management. If the application has already handled the error according to a valid business decision, that outcome must be explicitly recorded before the listener exits normally.

In Spring Modulith, application events enable modules to communicate across business contracts. The Event Publication Registry tracks event delivery to listeners and supports recovering incomplete publications. This mechanism is only meaningful when listeners accurately reflect processing outcomes. Swallowing an exception can turn a failed execution into a publication considered completed.

## 1. What Is Error Swallowing?

Error swallowing happens when code catches an exception without propagating it, taking a sufficient compensating action, or recording a recoverable failure state.

Example:

~~~java
@ApplicationModuleListener
void on(OrderPaid event) {
    try {
        accountingService.recordPayment(event);
    } catch (Exception ex) {
        log.warn("Cannot record payment", ex);
    }
}
~~~

If `recordPayment` fails, the listener still finishes normally. To the publication management mechanism, the listener returning normally can be treated as completed processing. The system no longer has a reliable signal that the work is unfinished and requires retry.

An even more dangerous variant is merely logging or ignoring the exception:

~~~java
try {
    inventoryService.reserve(event.orderId());
} catch (RuntimeException ignored) {
    // ignored
}
~~~

Logs do not replace processing state. Without a retry, dead-letter, compensation, or persisted business decision, the event can be treated as processed even though stock was never reserved.

Error swallowing often comes from trying to keep the application running smoothly or avoid disrupting the publisher. However, with asynchronous events, hiding errors in a listener usually drops work silently and creates inconsistent business state.

## 2. Why Exceptions Matter for Event Publications

The Event Publication Registry tracks publications to each listener. When a listener completes normally, the corresponding publication can be marked completed. When a listener fails and an exception propagates out of the handler call, the publication can remain incomplete so it can be recovered according to application policy.

High-level flow:

~~~mermaid
flowchart TD
    A["Event emitted"] --> B["Registry records publication"]
    B --> C["Listener processes"]
    C --> D{"Processing completed?"}
    D -->|Yes| E["Publication completed"]
    D -->|No, exception propagated| F["Publication remains incomplete"]
    F --> G["Retry or recover"]
    G --> C
    D -->|Swallow exception and return normally| H["May be marked completed"]
    H --> I["Failed work lost"]
~~~

The registry tracks publication delivery; it does not understand the business meaning of exceptions. It cannot know whether the listener actually processed a payment, updated inventory, or posted a ledger entry if the listener reports normal completion.

Therefore, listeners should follow a simple rule:

- Completed the work properly, or handled the error via a clearly recorded business outcome: finish normally.
- Incomplete and needs retry or recovery: throw an exception so the error-management mechanism detects the failure.
- Unrecoverable error: move to quarantine or a tracked manual-handling workflow, and only then exit according to the defined policy.

Do not use log messages as a retry-control mechanism. Exceptions and publication states must accurately reflect processing results.

## 3. Distinguishing Synchronous and Asynchronous Listeners

How exceptions propagate depends on how the listener is invoked.

### Synchronous Listeners

With synchronous listeners, the listener invocation happens inline in the event-publishing flow. If the listener throws an exception and nothing intercepts it, the exception can propagate back to the publisher. When the event is published inside a transaction, the exception may roll back the transaction depending on exception type and transaction configuration.

However, distinguish ordinary synchronous listeners from listeners bound to a transaction phase. If a listener runs after transaction commit, an exception occurring post-commit cannot roll back the already-completed business transaction.

### Asynchronous Listeners

`@ApplicationModuleListener` is provided by Spring Modulith to declare module-boundary listeners with asynchronous execution and separate transactions per framework configuration. Because the listener runs on a separate thread, the initial publisher cannot receive exceptions like a standard synchronous call.

In this case, exceptions must still propagate out of the listener so the asynchronous infrastructure and publication registry recognize the incomplete execution. If the listener catches the exception and returns, the system may record the publication complete even though the work failed.

Example of a listener preserving exceptions:

~~~java
@Component
class AccountingListener {

    private final AccountingService accountingService;

    AccountingListener(AccountingService accountingService) {
        this.accountingService = accountingService;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        accountingService.recordPayment(event);
    }
}
~~~

The service owns the transaction and lets exceptions propagate:

~~~java
@Service
class AccountingService {

    @Transactional
    public void recordPayment(OrderPaid event) {
        accountingRepository.record(
            event.orderId(),
            event.paymentId(),
            event.amount()
        );
    }
}
~~~

If the repository throws an exception, the listener does not catch and ignore it. The handler step's transaction can roll back and the framework can recognize that the listener failed.

Exact transaction phase, executor, retry, and publication storage details depend on application configuration and Spring Modulith version. Verify the actual mechanism in use; do not assume every listener runs synchronously or that every exception returns to the publisher.

## 4. When Is Catching an Exception Acceptable?

Catching an exception is necessary when the application can make a concrete decision based on the error type. The problem is catching errors without handling the outcome.

Valid cases include:

- Adding context to logs and then rethrowing the exception.
- Translating a technical exception into a more meaningful domain exception and rethrowing it.
- Classifying errors to select retry or dead-letter routing.
- Executing compensation or updating error state in a separate transaction.
- Handling a business rejection defined in the contract and persisting that outcome.

Example of logging and rethrowing:

~~~java
@ApplicationModuleListener
void on(OrderPaid event) {
    try {
        accountingService.recordPayment(event);
    } catch (DataAccessException ex) {
        log.error(
            "Cannot record payment for orderId={}",
            event.orderId(),
            ex
        );
        throw ex;
    }
}
~~~

Example of translating a technical exception into an application-level handleable exception:

~~~java
try {
    shippingGateway.createShipment(command);
} catch (SocketTimeoutException ex) {
    throw new TemporaryShippingFailure(
        command.orderId(),
        ex
    );
}
~~~

The new exception must still be thrown if the business step has not finished. Classification helps the retry policy decide the next action.

Do not catch `Exception` or `Throwable` at every layer just to keep execution flowing. Catching too broadly can hide serious programming bugs, configuration errors, or failures that the current layer does not know how to handle.

## 5. Distinguishing Technical Errors from Business Outcomes

Not every unsuccessful outcome requires an exception. Distinguish technical errors from valid business outcomes.

For example, a payment request may be declined by a bank. That can be a normal business outcome rather than an infrastructure failure. The Payment module can record `DECLINED` and emit `PaymentDeclined`. A process manager or Order module receives this event to decide whether to cancel the order or request another payment method.

Conversely, if calling the bank times out and it is unknown whether the transaction was processed, that is an unknown technical state. Do not turn it into `PaymentDeclined` just to let the listener finish normally.

| Scenario | Classification | Appropriate Behavior |
|---|---|---|
| Card declined by bank rules | Business outcome | Persist `DECLINED` and emit outcome event |
| Payment service returns HTTP 503 | Transient error | Throw exception to retry per policy |
| Connection times out, unclear if transaction succeeded | Unknown outcome | Reconcile or query status before retrying |
| Payload missing required field | Data/contract error | Quarantine or dead-letter, avoid infinite retries |
| Invariant violation from programming bug | Application error | Let error be detected, alerted, and fixed |
| Order no longer in state allowing shipment | Business outcome or stale event | Record business decision per rules |

A business rejection must be represented in the domain model or event contract. Do not use exceptions as the sole mechanism to express every unsuccessful business outcome.

## 6. Classifying Errors to Decide Retries

When a listener throws an exception, the system needs a policy specifying which errors can be retried and which need isolation. Do not infinitely retry every exception type.

| Error Category | Examples | Handling Direction |
|---|---|---|
| Transient | Timeout, connection reset, HTTP 503 | Retry with backoff and jitter |
| Overload | Rate limit, broker or target service overloaded | Slow down and retry after a wait interval |
| Configuration | Wrong credentials, nonexistent destination | Alert, fix configuration, then recover |
| Invalid data | Payload missing fields, incompatible schema | Dead-letter and investigate |
| Programming bug | Unexpected null, mapping bug | Record, alert, and fix code |
| Business rule violation | State forbids action | Record outcome or compensate per rules |

A retry policy should define max attempts, backoff intervals, retryable exception groups, dead-letter conditions, and recovery ownership.

For example, timeout errors might retry after 5 seconds, 30 seconds, and 2 minutes. Malformed-schema payloads should not be resent thousands of times because the root cause will not disappear on its own.

Note that the Event Publication Registry and incomplete-publication resubmission APIs do not by themselves define a complete business retry policy. The application must manage retry schedules, attempt limits, dead-lettering, and appropriate operational workflows.

## 7. Transaction Rollbacks and Exceptions

An exception can only trigger a rollback when it occurs inside an active transaction and matches the transaction manager's rollback rules.

With post-commit listeners, the event-publishing transaction has already completed before the listener runs. If the listener fails, you cannot roll back the original transaction merely by throwing an exception. Instead, the listener's own transaction can roll back and the publication must be recovered.

With Spring transactions, unchecked exceptions like `RuntimeException` trigger rollback by default; checked exceptions do not roll back by default in all configurations. You can declare `rollbackFor` when business logic requires rollback on checked exceptions:

~~~java
@Transactional(rollbackFor = ExternalServiceException.class)
public void applyPayment(OrderPaid event)
        throws ExternalServiceException {
    paymentRepository.record(event);
    ledgerRepository.update(event);
}
~~~

Place transactions at appropriate boundaries and check actual exception behavior. If an exception is caught inside a transactional method and the method returns normally, the transaction may commit. If a lower layer already marked the transaction rollback-only, catching the exception will not restore the transaction to a committable state.

Do not use `noRollbackFor` or catch exceptions to conceal an incomplete data change. Only choose commit policies when the resulting state is genuinely valid.

## 8. Do Not Turn Errors into Success by Returning Defaults

Another form of swallowing errors is catching an exception and returning a default value:

~~~java
boolean reserveInventory(UUID orderId) {
    try {
        return inventoryClient.reserve(orderId);
    } catch (Exception ex) {
        return false;
    }
}
~~~

If the caller cannot distinguish `false` due to insufficient stock from `false` due to a service timeout, the system can make wrong business decisions.

Represent outcomes explicitly:

~~~java
sealed interface ReservationResult {
    record Reserved(UUID reservationId)
        implements ReservationResult {}

    record Rejected(String reason)
        implements ReservationResult {}
}
~~~

A business rejection can be returned and persisted normally. Technical errors lacking a reliable outcome must be thrown or represented by an explicit unknown result type that the workflow knows how to recover. Never force a technical error into a fake business outcome.

## 9. Deliberate Error Handling and Completing Publications

There are cases where the application decides not to retry an event—for instance, an old incompatible payload or an order already cancelled by business rules. In these cases, the listener may finish normally after persisting the handling decision.

Conditions for finishing normally must be explicit:

1. The error or business outcome has been identified.
2. The decision state, reason, and event ID have been persisted.
3. A dead-letter record, compensation request, or investigation task has been created if needed.
4. State persistence operations run under appropriate transactions.
5. An audit trail exists so operators know why the event did not continue.

For example, a handler can place an invalid event into a quarantine table:

~~~java
@Transactional
public void quarantine(InvalidOrderEvent event, String reason) {
    quarantineRepository.save(
        event.eventId(),
        event.orderId(),
        reason,
        Instant.now()
    );
}
~~~

If the quarantine operation succeeds and policy dictates isolating the event rather than retrying, the listener can finish normally. If saving to quarantine fails, the exception must propagate out so the publication is not treated as completed.

Do not merely log and return. Logs can be lost, lack unique constraints, and are insufficient for replay or reconciliation.

## 10. Combining the Event Publication Registry with Retries

The Event Publication Registry records publications per listener. When a listener fails, the publication can remain incomplete to be resubmitted once the root cause is resolved.

In Spring Modulith, you can use incomplete-publication management APIs, such as `IncompleteEventPublications`, to query or resubmit incomplete publications per application policy. Exact APIs and storage configuration must match your Spring Modulith version.

A controlled recovery workflow typically includes:

1. Find incomplete publications and identify the failing listener.
2. Inspect the event ID, event type, failure timestamp, and latest exception.
3. Classify the error as transient, configuration, data, or business.
4. Fix the root cause or choose dead-letter/compensation.
5. Verify the listener is idempotent to tolerate redelivery.
6. Resubmit the specific publications needing recovery.
7. Confirm publications complete or are quarantined with an audit trail.

Do not blindly bulk-resubmit while a listener is experiencing widespread failures. That can generate heavy load and worsen the incident.

Nor does the registry replace an inbox/idempotency store. A listener may have committed its side effect before the publication could be marked completed; resubmissions must be handled safely.

## 11. Errors in Asynchronous Listeners Must Be Observed Separately

With asynchronous listeners, the initial publisher does not wait for the listener to finish. Therefore, seeing no exception in an HTTP API request or publishing transaction does not prove the listener succeeded.

Monitor listener status via dedicated signals:

- Incomplete publication count per listener.
- Age of the oldest incomplete publication.
- Listener failure rate and retry success rate.
- Count of events moved to quarantine or dead-letter.
- Count of compensations triggered.
- Time from event emission to listener completion.

Structured logs should include event ID, event type, listener ID, receiving module, correlation ID, attempt number, and exception type. Do not log full payloads if they contain sensitive data.

Alerts should be based on business impact. For instance, a stalled payment-event publication requires earlier alerting than a batch analytics event.

## 12. Idempotency When Listeners Are Retried

Not swallowing errors lets the framework know a listener failed, but retries mean the listener can be called multiple times. Hence, every side effect needs an appropriate idempotency mechanism.

For side effects in the same database, you can store the processed event ID in the same transaction as the business mutation. A unique constraint prevents two concurrent deliveries from executing the side effect twice.

~~~java
@Transactional
public void handle(OrderPaid event) {
    if (!inbox.registerIfAbsent(
            "accounting",
            event.eventId())) {
        return;
    }

    revenueRepository.record(
        event.orderId(),
        event.paymentId(),
        event.amount()
    );
}
~~~

`registerIfAbsent` must be an atomic insert backed by a unique constraint. If recording revenue fails, the inbox marker must roll back in the same transaction.

If the listener calls an external system, pass a stable event ID or idempotency key to the target service if supported. If a timeout outcome is unclear, query state or reconcile before re-invoking an operation that can produce side effects.

Do not catch exceptions to avoid retries simply because you lack idempotency. That only hides errors and destroys recoverability.

## 13. Common Mistakes

**Catching an exception and only logging it.** The listener finishes normally and the publication may be marked complete. Rethrow the exception if work is incomplete.

**Catching an exception and returning a default value.** Technical errors get misinterpreted as business outcomes. Distinguish clearly between rejected, failed, and unknown.

**Swallowing exceptions in asynchronous listeners.** The publisher never sees the error and the registry may not know the listener failed. Let exceptions reach listener-management infrastructure.

**Assuming exceptions always roll back the publishing transaction.** Post-commit listeners run in separate transactions. Understand transaction phases and rollback boundaries.

**Infinitely retrying every exception.** Data or configuration errors do not heal themselves. Classify errors, bound retries, and use dead-letter/quarantine.

**Catching `Throwable` at every layer.** This can hide severe JVM errors. Catch only exception types the current layer can handle purposefully.

**Marking publications complete after only logging errors.** Logs are not durable business state. Persist an explicit quarantine, compensation, or processing outcome.

**Omitting idempotency design.** When exceptions trigger retries, side effects can repeat. Use an inbox, unique constraints, and idempotency keys.

## 14. Testing Failure Behavior in Listeners

Tests must prove exceptions are not hidden and publications retain proper state.

Scenarios to verify:

- When a listener succeeds, the publication is marked complete.
- When a listener throws an exception, the publication remains incomplete per registry behavior.
- When a listener catches and rethrows, the failure signal is preserved.
- Catching and returning is recognized as behavior that can mark completion, preventing accidental misuse.
- Listener transaction rolls back on exceptions matching the rollback policy.
- Post-commit listener does not roll back the event-publishing transaction.
- Transient errors are retried per configured limits and backoff.
- Data errors are quarantined instead of retried infinitely.
- Failures while persisting quarantine entries still propagate out.
- Resubmission does not produce duplicate side effects thanks to idempotency.
- Asynchronous listeners are observed via the publication registry, logs, and metrics.
- Events handled under a business-rejection decision preserve clear state and audit trails.

Use integration tests with the application's real publication registry and storage to verify incomplete state. Unit tests that only assert a listener throws an exception are insufficient to prove the registry and transaction manager behave accurately.

## Conclusion

Not swallowing errors preserves the proper signal between listeners, transactions, and the Event Publication Registry. When work is incomplete, exceptions must reach the retry or recovery mechanism. When an error is handled via a business decision, the application must persist that outcome clearly before the listener finishes normally.

In Spring Modulith, asynchronous and post-commit listeners have separate failure boundaries from the original publisher. Combining exception propagation, error classification, bounded retries, quarantine, idempotency, and observability ensures events are never falsely marked complete and modules can recover work while protecting business boundaries.
