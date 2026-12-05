# Catching and Recording Exceptions

In a Spring Modulith application, application events are typically handled by synchronous or asynchronous listeners. When a listener fails, the system needs to know which event failed, which listener raised the error, whether the error can self-recover, and whether the publication should be retried or routed for investigation. If an exception is ignored or logs lack context, an event may be treated as processed even though the business operation did not finish.

**Catching and recording exceptions** means handling errors at the right boundary, preserving the root cause, adding sufficient context for diagnosis, and propagating the failure outcome to the transaction or event publication mechanism. With Spring Modulith, how a listener is invoked directly affects where exceptions surface and how publications can recover.

## 1. Distinguishing Business Errors from Technical Exceptions

Not every unsuccessful outcome is an exception. A module may reject a request due to normal business rules—for example, insufficient inventory or a declined payment. These are business outcomes that consumers can handle via another event.

Conversely, a database timeout, lost connection to a payment service, deserialization failure, or unexpected invariant violation are technical errors that must be recorded and handled under a recovery policy.

| Outcome Type | Examples | Appropriate Representation |
|---|---|---|
| Valid business outcome | Out of stock, payment declined, order ineligible | Outcome event such as `InventoryRejected` or `PaymentDeclined` |
| Transient technical error | Database deadlock, network timeout, broker temporarily disconnected | Retryable exception |
| Data/contract error | Payload missing required field, unsupported schema | Exception without infinite retry; quarantine or fix contract |
| Programming error | Unexpected null, broken invariant | Record fully, alert, and fix root cause |
| Configuration error | Missing credentials, wrong destination, unconfigured bean | Record and fix configuration; avoid tight retry loops |

For example, if an order cannot reserve stock because inventory is zero, the Inventory module should publish `InventoryRejected` with a reason code. Do not throw `RuntimeException` just to force a listener to retry an outcome that retrying cannot change.

## 2. Which Boundaries Do Exceptions Cross?

In Spring Modulith, exceptions can arise at several stages:

1. **Publisher:** errors when creating an event, serializing a payload, or publishing an application event.
2. **Event dispatch:** errors when the framework invokes the listener.
3. **Listener:** errors in handler logic, database access, or dependency calls.
4. **Publication persistence:** errors when recording or updating publication status.
5. **Externalization:** errors when forwarding an event to a broker or external system.
6. **Recovery:** errors when reading incomplete publications or attempting reprocessing.

```mermaid
flowchart TD
    A[Publisher emits application event] --> B[Event Publication Registry]
    B --> C[Dispatch to listener]
    C --> D[Listener processes]
    D --> E{Completed?}
    E -->|Yes| F[Publication marked complete]
    E -->|No| G[Exception propagated to infrastructure]
    G --> H[Log and classify]
    H --> I{Retryable?}
    I -->|Yes| J[Keep incomplete and recover per policy]
    I -->|No| K[Quarantine or intervention needed]
```

Determine which step raised the error before changing retry settings. For example, serialization errors occur before the listener runs; retrying the listener will not fix an undeserializable payload. Similarly, an exception inside an asynchronous listener does not necessarily propagate back to the thread that emitted the event.

## 3. Exception Behavior by Listener Type

### Synchronous `@EventListener`

Synchronous listeners run inline in the event-dispatch flow. If the listener throws an exception and no appropriate handler intercepts it, the exception can propagate back to the `publishEvent()` caller. When the event is published inside a transaction, the exception may trigger a transaction rollback depending on the exception type and transaction configuration.

```java
@Component
class OrderAuditListener {

    @EventListener
    void on(OrderPlaced event) {
        auditService.record(event);
    }
}
```

If `auditService.record()` fails, the synchronous publisher may receive the exception. This is suitable when the listener is a mandatory part of the current operation and the caller must know immediately upon failure. If the listener is merely secondary work, consider the transaction phase and a durable publication mechanism.

### `@TransactionalEventListener`

`@TransactionalEventListener` binds the listener to a transaction phase, defaulting to `AFTER_COMMIT`. When the listener runs after commit, the source transaction has already completed. If the listener throws an exception, the committed source transaction cannot be rolled back. The error must be recorded and recovered on the listener side.

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPlaced event) {
    projectionService.update(event);
}
```

If the listener needs to write to the database after commit, specify an appropriate dedicated transaction, such as calling a service annotated with `REQUIRES_NEW`. Do not assume the source transaction remains open to wrap the listener's writes.

### `@ApplicationModuleListener`

Spring Modulith provides `@ApplicationModuleListener` for listeners at module boundaries. This annotation is designed for asynchronous execution and separate transactions according to the semantics of the Spring Modulith/Spring Framework version in use; common versions combine async, `AFTER_COMMIT`, and `REQUIRES_NEW`.

```java
@Component
class InventoryListener {

    private final InventoryService inventory;

    InventoryListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        inventory.reserve(event.orderId(), event.lines());
    }
}
```

Because the listener runs asynchronously, the caller publishing the event does not wait for the listener to finish and cannot rely on exceptions to observe the outcome directly. Exceptions must be handled by the listener infrastructure, the publication registry, or the corresponding error-observability mechanism. Check the executor, transaction manager, and persistence configuration for your version.

## 4. Only Catch Exceptions When Taking Specific Action

A `catch` block is useful when it does at least one concrete thing: add context, translate the exception to an appropriate type, execute compensation, durably record the failure, or decide on retry/quarantine. Catching an exception only to log it and continue normally usually erases the failure signal.

Example to avoid:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        inventory.reserve(event.orderId(), event.lines());
    } catch (Exception exception) {
        log.error("Cannot reserve inventory", exception);
    }
}
```

In this example, the listener exits normally after logging. The infrastructure may treat the execution as successful and mark the publication complete, even though inventory was not reserved. The event can disappear from the recovery flow.

If the error needs to be retried, rethrow the exception after adding context:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        inventory.reserve(event.orderId(), event.lines());
    } catch (TransientInventoryException exception) {
        log.warn(
            "Temporary inventory failure: eventId={}, orderId={}",
            event.eventId(),
            event.orderId(),
            exception
        );
        throw exception;
    }
}
```

Rethrowing the exception lets the listener infrastructure recognize the execution failed. The exact retry or recovery mechanism still depends on Spring Modulith and application configuration; do not assume every exception is automatically retried immediately.

## 5. Preserve the Root Cause When Translating Exceptions

Sometimes an exception from a library or dependent module must be translated into an exception meaningful to the current module. Keep the original exception as the `cause` so stack traces and diagnostic details are not lost.

```java
try {
    paymentGateway.authorize(request);
} catch (SocketTimeoutException exception) {
    throw new PaymentGatewayUnavailableException(
        "Payment gateway did not respond in time",
        exception
    );
}
```

Do not construct a new exception with only a message and drop the `cause`. Also avoid embedding full response bodies, tokens, or payment details into exception messages because messages are routinely written to logs.

A custom exception can carry safe metadata:

```java
public class EventHandlingException extends RuntimeException {

    private final String eventType;
    private final UUID eventId;

    public EventHandlingException(
        String eventType,
        UUID eventId,
        String message,
        Throwable cause
    ) {
        super(message, cause);
        this.eventType = eventType;
        this.eventId = eventId;
    }

    public String eventType() {
        return eventType;
    }

    public UUID eventId() {
        return eventId;
    }
}
```

Metadata should be limited to identifiers and event types needed for diagnosis. Full payloads should be retrieved from an access-controlled source when investigation is required.

## 6. Classifying Exceptions for Retry Decisions

A clean pattern is to use distinct exception types for transient errors versus errors that cannot self-recover:

```java
public class RetryableEventException extends RuntimeException {
    public RetryableEventException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class InvalidEventPayloadException extends RuntimeException {
    public InvalidEventPayloadException(String message) {
        super(message);
    }
}
```

Policies can be described as follows:

| Exception | Retry? | Action |
|---|---|---|
| `RetryableEventException` | Bounded | Keep publication incomplete and retry per policy |
| `InvalidEventPayloadException` | No infinite retry | Quarantine payload, record reason code, and alert |
| `AccessDeniedException` due to config | No rapid retry | Alert, fix ACL/credentials, and recover cleanly |
| Business rejection | Not a technical error | Emit business outcome event |
| Unexpected programming bug | Must not loop infinitely | Record, alert, and investigate |

Do not use exception names as a substitute for policy. A network error may be retryable on the first attempt yet require transitioning to an intervention state once duration or attempt limits are exceeded. Conversely, a generic `RuntimeException` lacks enough signal to decide on retries.

## 7. Structured Error Recording

Logs should help operators identify the event, listener, process, and attempt without reading the full payload. Useful fields for event handlers include:

- `eventId`: stable event identifier across retries.
- `eventType`: event type per business contract.
- `listener`: listener or handler name.
- `aggregateId` or business key: related business identifier.
- `correlationId` and `causationId`: links the processing chain.
- `attempt`: attempt number if the application tracks counters.
- `durationMs`: processing time prior to failure.
- `exceptionType` and root cause: error type and deepest cause.

Example using SLF4J with placeholders:

```java
try {
    orderProjection.update(event);
} catch (ProjectionStoreUnavailableException exception) {
    log.error(
        "Event listener failed: eventId={}, eventType={}, orderId={}, listener={}",
        event.eventId(),
        "order.placed",
        event.orderId(),
        "OrderProjectionListener",
        exception
    );
    throw exception;
}
```

Pass the exception as the final argument so the logger writes the stack trace. Placeholders keep logs structured and avoid costly string concatenation when the log level is disabled. Do not log the same stack trace at every layer if intermediate layers add no new information; doing so duplicates logs and obscures the root failure.

## 8. Correlation IDs and MDC in Asynchronous Processing

`correlationId` ties together logs of a business flow across multiple listeners or modules. You can place IDs into MDC so the logger automatically includes them in every log line during processing.

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        MDC.put("correlationId", event.correlationId().toString());
        MDC.put("eventId", event.eventId().toString());

        orderService.process(event);
    } catch (RuntimeException exception) {
        log.error(
            "Order event processing failed: orderId={}",
            event.orderId(),
            exception
        );
        throw exception;
    } finally {
        MDC.remove("correlationId");
        MDC.remove("eventId");
    }
}
```

The snippet illustrates setting and clearing MDC on the worker thread. With thread pools, always clear context in `finally` to avoid leaking data from one event into the next event on the same thread. MDC does not automatically propagate across every executor; if context propagation across async boundaries is required, configure a `TaskDecorator` or appropriate context-propagation mechanism. The most reliable practice remains carrying correlation metadata directly in the event contract or governed headers.

Do not use `ThreadLocal` or MDC as a source of business data. They only serve observability during execution; events must carry the identifiers required to recover after restarts.

## 9. Exceptions in Asynchronous Listeners

For `@Async` methods returning `void`, exceptions cannot propagate back to the caller like synchronous calls. Spring provides `AsyncUncaughtExceptionHandler` to receive exceptions not represented via `Future` or `CompletableFuture`.

Example configuration for async methods using the corresponding executor:

```java
@Configuration
@EnableAsync
class AsyncConfiguration implements AsyncConfigurer {

    @Override
    public AsyncUncaughtExceptionHandler getAsyncUncaughtExceptionHandler() {
        return (exception, method, parameters) ->
            log.error(
                "Uncaught async exception: method={}",
                method.toGenericString(),
                exception
            );
    }
}
```

This is the exception-handling mechanism for async invocations under Spring configuration. Do not assume `AsyncConfigurer` is the sole place catching errors from every `@ApplicationModuleListener`; the listener infrastructure and Event Publication Registry have their own lifecycles. Identify the actual executor used by Spring Modulith and configure error handling for your exact version.

If an async method returns `CompletableFuture`, failures are usually represented as exceptional completion and must be observed via `whenComplete`, `handle`, or `exceptionally`. Never discard a failed future.

## 10. Event Publication Registry and Exceptions

The Event Publication Registry tracks application event publications to managed listeners. With an appropriate persistence implementation, the registry stores publications and completion state so the application can detect unfinished publications.

When a listener throws an exception, the corresponding publication should not be marked complete as a successful execution. The registry can keep the publication incomplete so the application can observe and recover it via supported mechanisms. Detailed behavior and recovery APIs must be verified against your specific Spring Modulith version and persistence implementation.

Key points to keep in mind:

- The registry does not automatically fix exceptions or invalid payloads.
- An incomplete publication does not mean the framework retries continuously right away in all configurations.
- Define how to detect, resubmit, and cap recovery attempts.
- If the listener catches an exception and returns normally, the infrastructure may consider the listener completed.
- Do not mark publications complete solely to clear errors from the backlog.
- Do not update registry tables directly to skip a failed publication.

When using a persistent registry, monitor incomplete publication counts, oldest publication age, and recovery counts. Once the root cause is fixed, use supported recovery/resubmission APIs instead of manually editing stored state with SQL.

## 11. Recording Errors Without Losing Transactions

If a listener needs to save error information to the database yet still throw an exception so the publication is treated as failed, watch transaction boundaries. If the error record participates in the same transaction that rolls back, the diagnostic data will also vanish.

One option is writing the error record in a separate transaction:

```java
@Service
class EventFailureRecorder {

    private final EventFailureRepository failures;

    EventFailureRecorder(EventFailureRepository failures) {
        this.failures = failures;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void record(EventFailure failure) {
        failures.save(failure);
    }
}
```

The listener can record context and then rethrow:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        orderService.process(event);
    } catch (RetryableEventException exception) {
        failureRecorder.record(EventFailure.from(event, exception));
        throw exception;
    }
}
```

`REQUIRES_NEW` lets the error record commit independently of the event-processing transaction. Adjust this example to your transaction manager and listener configuration. If writing the error record also fails, do not hide that failure; log a fallback error and leave the publication incomplete.

For non-retryable errors, another option is saving the payload/metadata into durable quarantine and then returning normally from the listener. The publication is then considered complete because intake responsibility has been transferred to the error store. Only do this after the quarantine record has committed and a clear replay workflow exists. If saving to quarantine fails, throw the exception so the event is not lost.

## 12. Quarantine and Unrecoverable Errors

Quarantine is where events that cannot be processed automatically are stored for review by operators or a remediation workflow. Each record should include:

- Event ID and event type.
- Listener or consumer that failed.
- Schema version and payload reference/checksum.
- Exception type, reason code, and failure timestamp.
- Attempt count and application version.
- Investigation status, assignee, and replay history.

Do not store unnecessary sensitive payloads. If retaining the original payload is required, use an access-controlled store with proper retention; logs should contain only references or checksums.

When replaying, preserve the event ID of the same business event so consumer idempotency recognizes duplicates. If the payload must be transformed, record old/new schema versions and migration history. Do not generate a new event ID merely to bypass deduplication.

## 13. Retries and Backoff

Retries suit transient errors such as network timeouts or overloaded dependencies. Use a maximum attempt count and exponential backoff with jitter:

```text
delay = min(max_delay, initial_delay * multiplier^(attempt - 1))
next_attempt = now + delay + random_jitter
```

A retry policy must define:

- Which exceptions are retryable.
- Maximum attempts or maximum total duration.
- Backoff interval and jitter.
- Where attempt counts are persisted so they survive restarts.
- Conditions for routing to quarantine or manual intervention.
- How to replay after fixing the root cause.

Do not infinitely retry errors such as malformed schemas, missing classes, unsupported enums, or wrong ACLs. Fix those root causes before resubmitting. Also avoid unbounded multi-layer retries—such as listener retries, broker redeliveries, and application scheduler retries—without an overall cap.

## 14. Distinguishing Exceptions When Externalizing Events

When events are forwarded to Kafka, RabbitMQ, or external systems, distinguish listener exceptions from publish failures:

| Error | Origin | How to Record |
|---|---|---|
| Listener exception | Consumer/listener logic | Event ID, listener, process state, and root cause |
| Serialization exception | Converting object to payload | Event type, schema version, serializer, and offending field |
| Broker publish failure | Connection or broker rejection | Destination, correlation ID, confirm/return, and attempt |
| Consumer deserialize failure | Consumer decoding payload | Message ID, content type, schema, and payload checksum |
| Publication persistence failure | Writing registry/outbox state | Publication ID, transaction, and database error |

Publisher confirms reflect only how the broker handled the publish under broker semantics; they do not prove a listener completed business processing. Consumer acknowledgements likewise do not prove the publishing module's transaction committed. Each layer must record its own status.

## 15. Avoid Duplicate Logging and Data Exposure

An exception can traverse multiple layers: repository, service, listener, executor, and framework. If every layer logs the same stack trace at `ERROR` level, a single failure produces multiple identical logs.

Useful principles:

- Log the stack trace at the layer that has full event/listener/process context.
- Lower layers may add metadata or translate exceptions without necessarily logging again.
- Use `WARN` for transient errors retried under policy; use `ERROR` for errors needing investigation or exceeding thresholds.
- Never log full payloads, tokens, passwords, payment details, or unnecessary personal data.
- Standardize reason codes so dashboards group errors consistently.
- Avoid putting event IDs, order IDs, or customer IDs into metric labels with unbounded cardinality.

Log messages should describe the failed action and lookup identifiers. Stack traces preserve causes so developers can locate the exact line of code.

## 16. HTTP Exception Handlers Do Not Handle Async Listeners

`@ControllerAdvice` or `@RestControllerAdvice` handles exceptions in the Spring MVC HTTP request flow. It is not the place for exceptions from asynchronous listeners running after the HTTP request has ended.

For instance, if an order-creation API returns success and an `@ApplicationModuleListener` fails a few seconds later, the HTTP response has already been sent. `@ExceptionHandler` cannot alter that response. Failures must be handled inside the listener, publication registry, error recorder, or event operations workflow.

If the API needs to communicate processing status, return a process/order ID and a state such as `PENDING`, and provide an endpoint or notification so clients can track the outcome. Do not hold an HTTP request open waiting on a long asynchronous workflow unless business requirements explicitly demand it.

## 17. Testing Exception Handling

Tests must verify both that exceptions are recorded and that publication/transaction states are handled accurately.

| Scenario | What to Verify |
|---|---|
| Synchronous listener throws exception | Exception propagates to publisher per expected semantics |
| Transaction rollback | Business changes and events do not produce false committed state |
| `AFTER_COMMIT` listener fails | Source transaction remains committed; listener error is observed separately |
| `@ApplicationModuleListener` fails | Caller does not assume exception delivery; listener/publication failure is recorded |
| Transient exception | Retried per limit and backoff |
| Unrecoverable exception | Quarantined or transitioned to requires-intervention state |
| Catch then rethrow | Root cause and stack trace are preserved |
| Catch then return | Occurs only after a durable error-handling action |
| Writing error record fails | Publication is not falsely marked succeeded |
| Event replay | Stable event ID and idempotent consumer |
| MDC in thread pool | Context is cleared and does not leak between events |

In unit tests, verify exception classification, reason codes, and log context if needed. In integration tests, use a persistent Event Publication Registry implementation to confirm publications are not marked complete when a listener fails and can be recovered via supported APIs. Do not merely mock the listener and conclude transaction/registry behavior is correct.

## 18. Observability and Alerting

Track these metrics:

- Listener failures by event type and listener.
- Incomplete publication count and age of the oldest publication.
- Ratio of retryable vs. non-retryable exceptions.
- Retry counts, retry exhaustion, and quarantine counts.
- Listener execution latency and publication recovery time.
- Serialization/deserialization errors and publish transport failures.
- Replayed event count and replay success rate.

Logs and traces should include event ID, event type, listener, correlation ID, aggregate/business key, attempt, exception type, and root cause. Set alerts when publications linger incomplete too long, listener errors spike after deployment, or an event type repeatedly enters quarantine.

During investigation, answer: which event failed, which listener received it, whether the source transaction committed, whether the listener transaction rolled back, whether the publication remains incomplete, whether the error is retryable, and when the next recovery attempt will run.

## 19. Catching and Recording Exceptions Checklist

- [ ] Distinguish business outcomes from technical errors.
- [ ] Identify whether the exception originated at publisher, listener, persistence, or externalization.
- [ ] Know whether the listener is synchronous, `AFTER_COMMIT`, or asynchronous.
- [ ] Catch only when taking a concrete handling action.
- [ ] Rethrow retryable errors so the infrastructure recognizes the failure.
- [ ] Preserve the root cause when translating exceptions.
- [ ] Separate retryable and non-retryable exceptions clearly.
- [ ] Log event ID, event type, listener, correlation ID, and necessary stack traces.
- [ ] Never log sensitive payloads or credentials.
- [ ] Clear MDC/context in `finally` and propagate across async boundaries explicitly.
- [ ] Persist error records/quarantine durably before exiting the listener.
- [ ] Use the Event Publication Registry through supported APIs and recovery mechanisms.
- [ ] Keep retries bounded with backoff and an exhaustion handling procedure.
- [ ] Ensure consumers are idempotent on redelivery or replay.
- [ ] Maintain tests covering transactions, async failures, retries, quarantine, and recovery.
- [ ] Maintain metrics, logs, and alerts for stuck publications.

Properly catching and recording exceptions distinguishes a normal business outcome from a genuine event-processing failure. In Spring Modulith, understand that synchronous, `AFTER_COMMIT`, and `@ApplicationModuleListener` exceptions follow different paths. Preserving root causes, adding event context, avoiding swallowing retryable errors, and durably storing unrecoverable events in quarantine allow the Event Publication Registry and operations workflows to handle events reliably.
