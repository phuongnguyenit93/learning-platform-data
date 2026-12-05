# Transient Errors

An application event can be published successfully while a listener still fails during processing. For example, the order module publishes `OrderConfirmed`; the inventory module's listener needs to call an inventory service, but that service times out for a few seconds. If the listener immediately concludes the order cannot be processed, a brief infrastructure glitch can disrupt the business workflow. If the listener retries infinitely, it can tie up workers, put heavier load on the struggling service, and keep the publication in an incomplete state for too long.

Transient errors need to be handled with a bounded retry policy. In Spring Modulith, application events decouple the producer from the listener; the Event Publication Registry tracks publications to each listener to help detect and recover incomplete executions. Retries must classify errors, set a retry budget, space out attempts, and ensure the listener is safe when receiving the same event again.

## Objectives

After this lesson, you will be able to:

- Distinguish transient errors from permanent errors in a listener.
- Define a retry budget by attempt count and total wait time.
- Use exponential backoff, jitter, and timeouts to avoid adding load when a dependency is failing.
- Apply retries in a listener using Spring Retry or an equivalent mechanism.
- Combine listener-level retries with the Event Publication Registry and resubmit incomplete publications.
- Design idempotency, retry state, and handling when attempts are exhausted.
- Test and observe transient errors across publications, listeners, and external dependencies.

## 1. Identifying Transient Errors

A transient error is one that is likely to disappear if retried after a reasonable interval. It typically occurs when a dependency is overloaded, experiences a brief network interruption, or is temporarily unavailable. Not every exception is a transient error.

| Error Category | Examples | Usually Appropriate Handling |
|---|---|---|
| Connection or network | Connection reset, temporary DNS resolution failure, socket timeout | Bounded retry; check timeout and endpoint health |
| Service overloaded | HTTP 429, HTTP 503, broker temporarily refusing connections | Backoff; respect `Retry-After` if the contract supports it |
| Database temporarily busy | Deadlock victim, lock timeout, brief failover | Retry the transaction appropriately after rollback |
| Dependency not ready | Service just starting up, circuit recovering | Wait with backoff, limit total duration |
| Invalid data or rule | Payload missing fields, business state disallowed | Do not retry automatically until data or conditions change |
| Authentication or misconfiguration | Expired credentials, wrong URL, missing permissions | Usually requires fixing configuration or permissions; continuous retry will not solve the root cause |

Classify by root cause and the dependency's contract, not solely by a generic exception class. A `RuntimeException` can represent a permanent data error or a transient connection error. If the error type cannot be determined, handle it conservatively and enrich classification details instead of retrying every exception.

For example, a listener updating inventory state can retry `InventoryServiceUnavailableException`, but must not retry `UnknownProductException`. When a product does not exist, waiting will not make the data valid on its own.

## 2. Defining a Retry Budget

Retries need a stopping point. A basic policy consists of:

- `maxAttempts`: maximum total number of executions, including the initial attempt.
- `initialDelay`: wait interval after the first failure.
- `multiplier`: factor by which the wait interval increases after each failure.
- `maxDelay`: maximum wait interval for a single retry.
- `maxElapsedTime`: maximum total time allocated for retries.
- `timeout`: maximum duration for each dependency call.
- `jitter`: randomness added to the wait interval to spread out concurrent retries.

With exponential backoff, the base delay after the `k`-th failure can be calculated as:

\[
d_k = \min(d_{max}, d_0 \times m^{k-1})
\]

Where `d0` is `initialDelay`, `m` is `multiplier`, and `dmax` is `maxDelay`. Jitter prevents listeners from retrying all at the exact same moment right after a service recovers.

Example with `maxAttempts = 4`, `initialDelay = 500 ms`, `multiplier = 2`, and `maxDelay = 5 seconds`:

| Execution | Expected Relative Time | On Failure |
|---|---:|---|
| 1 — initial | 0 seconds | Wait ~0.5 seconds |
| 2 — 1st retry | 0.5 seconds | Wait ~1 second |
| 3 — 2nd retry | 1.5 seconds | Wait ~2 seconds |
| 4 — 3rd retry | 3.5 seconds | Budget exhausted; route to final error handling |

Actual elapsed time also depends on execution duration, jitter, and worker scheduling. Therefore, attempt count does not replace a total time limit. If each call has a 30-second timeout, four attempts can still occupy a worker for over two minutes.

The budget should align with the business SLA. A listener updating a projection can wait longer than a listener holding a time-sensitive resource. If a reservation expires in a few minutes, retrying for hours can render the workflow meaningless.

## 3. Listener Retries with Spring Retry

Spring Retry can perform retries directly within a listener invocation. The example below retries only an exception representing a transient dependency error:

```java
import java.util.UUID;

public record OrderConfirmed(UUID eventId, UUID orderId) {}
```

Integration bean that retries only the transient exception:

```java
import org.springframework.retry.annotation.Backoff;
import org.springframework.retry.annotation.Retryable;
import org.springframework.stereotype.Service;

@Service
class InventoryReservationClient {

    private final InventoryGateway gateway;

    InventoryReservationClient(InventoryGateway gateway) {
        this.gateway = gateway;
    }

    @Retryable(
        retryFor = InventoryServiceUnavailableException.class,
        maxAttempts = 4,
        backoff = @Backoff(
            delay = 500,
            multiplier = 2.0,
            maxDelay = 5_000,
            random = true
        )
    )
    ReservationResult reserve(OrderConfirmed event) {
        return gateway.reserve(
            event.orderId(),
            event.eventId().toString()
        );
    }
}
```

Listener invoking the retryable bean through the Spring proxy:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedListener {

    private final InventoryReservationClient reservations;

    OrderConfirmedListener(InventoryReservationClient reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        reservations.reserve(event);
    }
}
```

The application needs the Spring Retry dependency and `@EnableRetry` enabled in configuration. The example uses the `retryFor` attribute from Spring Retry 2.x; in older versions, the exception selection attribute name may differ. Placing the retry method in a separate bean ensures calls go through the proxy; calling another `@Retryable` method within the same instance (self-invocation) will not trigger the proxy interceptor as expected.

`maxAttempts = 4` means at most four calls to `reserve`, consisting of one initial attempt and three retries. Only `InventoryServiceUnavailableException` is retried. Other exceptions propagate out of the method and the listener fails immediately, unless another policy handles them.

`eventId` is passed as an idempotency key so that if the first call was accepted by the gateway but the response was lost, the retry does not create a second reservation. The gateway or inventory service must actually support and persist the idempotency key; simply passing an ID string does not create idempotency by itself.

### Do Not Swallow Exceptions When Publications Should Remain Incomplete

When listener retries are exhausted, the final exception must propagate out of the listener if you want the Event Publication Registry to keep the publication marked incomplete. If a recovery method catches the exception and returns normally, the listener is considered complete; the registry may mark the publication as successful even though the business work was not processed.

If the application intentionally moves the failed event into a manual-handling queue or persists a final failure state, returning normally can be appropriate, provided that the recording is guaranteed to be committed and observable. That is a deliberate handling outcome, not a way of ignoring the exception.

## 4. Role of `@ApplicationModuleListener`

`@ApplicationModuleListener` is Spring Modulith's convenience annotation for module listeners. It combines asynchronous processing with a transaction-bound listener according to Spring Modulith semantics—typically running in a new transaction and only after the event-publishing transaction commits. This prevents the listener from reading data from a source transaction that rolled back.

```java
@Component
class InventoryProjectionListener {

    private final InventoryProjection projection;

    InventoryProjectionListener(InventoryProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        projection.apply(event);
    }
}
```

If the listener throws an exception, that execution fails. With a properly configured Event Publication Registry, the corresponding publication can remain in an incomplete state for recovery. Clearly determine whether retries occur inside the listener invocation or via publication resubmission; both mechanisms can stack their execution counts.

An asynchronous listener does not make external side effects part of the database transaction. If the listener calls HTTP or a broker, rolling back the listener transaction cannot undo a request already accepted by an external system. Idempotency and reconciliation are needed for external side effects.

## 5. Combining Internal Retries with the Event Publication Registry

The Event Publication Registry tracks event publications to each listener. With a persistent store, the registry records the publication in the appropriate transaction and can identify incomplete publications. When a listener succeeds, the publication is marked completed; when the listener fails and the exception propagates out, the publication can remain incomplete.

Spring Modulith provides `IncompleteEventPublications` to find and resubmit incomplete publications. Example:

```java
import java.time.Duration;
import org.springframework.modulith.events.IncompleteEventPublications;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class IncompletePublicationRecovery {

    private final IncompleteEventPublications incomplete;

    IncompletePublicationRecovery(IncompleteEventPublications incomplete) {
        this.incomplete = incomplete;
    }

    @Scheduled(fixedDelayString = "PT1M")
    void resubmitOldPublications() {
        incomplete.resubmitIncompletePublicationsOlderThan(
            Duration.ofMinutes(2)
        );
    }
}
```

The example illustrates a periodic recovery mechanism; the application needs scheduling enabled and a persistent Event Publication Registry configured. Choose an appropriate age threshold so you do not resubmit a listener that is still running. In multi-instance deployments, consider how the scheduler is coordinated to prevent multiple instances from triggering recovery for the same publication simultaneously.

Resubmit resends an incomplete publication; it does not automatically create an overarching retry budget across the entire lifecycle. If the listener uses `maxAttempts = 4` and the scheduler resubmits the publication multiple times, total dependency calls can exceed four. For example, four internal attempts per delivery plus three resubmissions can produce up to twelve calls.

If you need to limit total executions across restarts and resubmissions, persist retry state per publication and listener. You can store `attemptCount`, `nextAttemptAt`, `lastFailure`, `state`, and `updatedAt`. The coordinator only grants a retry attempt when budget remains and the attempt is due. Counter updates must be atomic so multiple instances do not grant the same attempt simultaneously.

## 6. Distinguishing Retry, Resubmit, and Final Handling

These three mechanisms are often confused:

| Mechanism | Scope | Purpose |
|---|---|---|
| Listener retry | A single listener invocation | Quickly retry transient errors with short backoff |
| Publication resubmit | An incomplete publication | Recover from prolonged failures, restarts, or listener re-execution |
| Final handling | Publication out of budget or non-retryable error | Store the error, alert, route to manual handling or compensation |

Explicitly designate which layer owns the retry counter. If the HTTP client, Spring Retry, the resubmit job, and the broker all retry independently without a shared budget, actual calls can multiply. A single request could be attempted four times in the client, four times in the listener, and multiple times via resubmit.

A common policy is short retries inside the listener for glitches lasting hundreds of milliseconds to a few seconds; if it still fails, let the exception escape so the registry keeps the publication incomplete. Another coordinator can inspect older publications, classify the error, and resubmit on a slower schedule. When the overall limit is reached, the coordinator transitions to a requires-intervention state and raises an alert.

## 7. Idempotency When Listeners Are Re-invoked

Retries and resubmissions mean the same event can reach a listener multiple times. Consumers must be designed so duplicate deliveries do not create additional business effects.

For example, with reservations, you can store `eventId` or an operation key alongside the processing outcome:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional
ReservationResult reserveOnce(OrderConfirmed event) {
    var existing = reservations.findByEventId(event.eventId());
    if (existing.isPresent()) {
        return existing.get().toResult();
    }

    var reservation = reservations.create(
        event.orderId(),
        event.eventId()
    );

    return reservation.toResult();
}
```

The example assumes `eventId` has a unique constraint and the find/create operation is protected against race conditions. Checking first and then inserting without a unique constraint can create two reservations if two deliveries run concurrently. On a unique constraint conflict, re-read the stored record and return the corresponding result.

If the listener calls an external service, pass a stable idempotency key tied to the event or business action. Store the external reference to reconcile cases where a timeout occurs after the external system already executed the effect but the response did not arrive. Do not generate a new random key for each retry because the external service will treat them as distinct requests.

## 8. Timeouts, Circuit Breakers, and Concurrency Limits

Retries should not be the only measure for handling a failing dependency. Every call needs a timeout so it does not hold a worker indefinitely. When a dependency fails continuously, a circuit breaker can temporarily stop sending requests to reduce load and give the system recovery time. Concurrency limits prevent hundreds of listeners from calling an overloaded service at once.

These mechanisms serve different roles:

- **Timeout:** limits the duration of a single call.
- **Retry:** re-attempts errors classified as recoverable.
- **Backoff and jitter:** spreads out retry timestamps.
- **Circuit breaker:** prevents further calls when a dependency has a high failure rate.
- **Concurrency limit/bulkhead:** caps concurrent operations and isolates resources.
- **Rate limit:** keeps traffic below the threshold the dependency can serve.

If the circuit is open, the listener may receive an exception indicating the dependency is unavailable. Only retry that exception on an appropriate schedule; do not create a tight loop where listeners constantly wake up and fail immediately. When using a circuit breaker and retry together, define the decorator/interceptor ordering and cap total duration so call counts do not multiply unexpectedly.

## 9. Handling Retry Budget Exhaustion

When a transient error persists or attempts are exhausted, the system needs an actionable outcome. Options include:

1. Keep the publication incomplete so operators or a coordinator can continue recovering it per policy.
2. Save the event along with the last error to a manual-handling queue or queryable error table.
3. Send alerts to the teams owning the module and the failing dependency.
4. Execute a compensating action if the business domain has an appropriate rule.
5. Mark the operation or saga as requiring intervention, preserving full correlation and external references.

Do not mark the listener as succeeded when the business operation has not been processed just to clear the publication from the registry. If you decide to close the publication after saving to a final error sink, ensure the error record has committed and there is a workflow for tracking, redriving, or manual resolution.

A transient error can turn into a non-self-recovering error after some time. For instance, a partner API has been down for hours or a reservation has expired. The policy needs a `maxElapsedTime` or business deadline, not just an attempt counter.

## 10. Testing Retries and Publication Recovery

Tests should prove the policy is bounded and publications remain in the right state:

| Scenario | What to Verify |
|---|---|
| Dependency succeeds immediately | Listener is invoked once and publication completes |
| Transient error then success | Retries the exact expected number of times with configured backoff |
| Permanent error | Does not retry exceptions outside the allowlist |
| Fails all `maxAttempts` | Exception propagates out of listener and publication stays incomplete |
| Recovery method handles final failure | Publication completes only after the error is deliberately persisted/routed |
| Publication resubmit | Listener is re-invoked and idempotency prevents duplicate effects |
| Application restart | Incomplete publication is recovered from the persistent registry |
| Multiple instances recovering | No duplicate retry attempt granted when using a retry ledger |
| Timeout after external system processed | Retry uses the same idempotency key and does not duplicate effects |
| Total time exhausted | Operation transitions to a terminal or requires-intervention state |

In unit tests, mock the dependency to simulate two failures followed by success; verify the call count and retried exception type. In integration tests, publish the event through the application context, make the listener fail, and verify the publication record and resubmit behavior. With a database-backed registry, verify the publication persists across an application restart or context recreation.

Do not use fixed `Thread.sleep` calls to wait for asynchronous listeners. Use Awaitility or a condition wait with a timeout. Test backoff using a controllable clock/scheduler if the retry mechanism supports it; avoid making the test suite sleep for many seconds just to verify a timing calculation.

## 11. Observing Transient Errors

A good retry policy should tell operations which dependency is failing and which publications are stuck. Track at minimum:

- Retry counts by listener, exception category, and dependency.
- Success rate after retry.
- Count of incomplete publications and age of the oldest publication.
- Count of resubmitted publications and the outcome of each recovery pass.
- Elapsed time from first failure until listener completion or final error routing.
- Timeouts, circuit breaker open/half-open states, and active concurrency.
- Count of events moved to manual intervention or compensation.

Logs should include the event ID, target publication/listener, current attempt, `maxAttempts`, exception type, expected wait time, correlation ID, and external reference. Do not use event IDs as high-cardinality metric labels; keep IDs in logs and traces, and group metrics by listener, exception category, dependency, and outcome.

Set alerts when the age of incomplete publications exceeds a threshold, retry failure rates spike, or a circuit breaker stays open too long. Dashboards should distinguish internal listener errors, database errors, broker errors, and HTTP dependency errors so operations knows where to act.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Retrying every exception | Pointless loops on data or configuration errors | Explicitly specify retryable exceptions |
| Infinite retries | Ties up workers and keeps publications incomplete forever | Cap attempts and elapsed time |
| No timeouts | A single hung call blocks a worker indefinitely | Set timeouts per dependency SLA |
| No backoff/jitter | Many listeners retry simultaneously and overload dependencies | Exponential backoff with jitter |
| Swallowing exceptions after exhaustion | Registry may mark publication complete even though business logic didn't finish | Only recover after deliberately persisting a final outcome |
| In-memory-only retries | Restart loses retry state | Use a persistent Event Publication Registry and retry ledger when needed |
| Stacking retries across layers | Actual call count exceeds expected budget | Designate a single layer to own the overall budget |
| Non-idempotent listener | Resubmit causes duplicate side effects | Use stable event IDs and idempotency keys |
| Resubmitting too early | Collides with a still-running listener | Choose an age threshold and coordinate across instances |

## 13. Transient Error Handling Flow

```mermaid
flowchart TD
    A[Listener receives application event] --> B[Execute processing with timeout]
    B --> C{Succeeded?}
    C -->|Yes| D[Complete publication]
    C -->|No| E{Retryable error?}
    E -->|No| F[Record final error or handle business outcome]
    E -->|Yes| G{Budget and deadline remaining?}
    G -->|Yes| H[Backoff and jitter]
    H --> B
    G -->|No| I[Leave publication incomplete]
    I --> J[Registry/coordinator performs bounded recovery]
    J --> K{Overall budget remaining?}
    K -->|Yes| B
    K -->|No| L[Manual intervention or compensation]
```

Transient errors require targeted, bounded, and observable retries. Classify exceptions, set timeouts on every call, apply backoff and jitter, ensure listeners are idempotent, and combine short retries with the Event Publication Registry to recover incomplete publications. When the budget or deadline is exhausted, persist the final failure state and transition to deliberate handling so business workflows do not get stuck in a retry loop.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — IncompleteEventPublications API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/IncompleteEventPublications.html)
- [Spring Retry — Reference Documentation](https://github.com/spring-projects/spring-retry)
