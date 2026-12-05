# Limiting retry attempts

When an application event listener fails, the system must decide whether to retry or move the event to a separate handling state. If retries run infinitely, a prolonged outage can create an error loop, exhaust workers, increase load on the failing service, and keep publications incomplete for a long time. If retries stop too early, a transient error can interrupt a business workflow that could have recovered on its own.

In Spring Modulith, application events enable modules to communicate via event contracts. The Event Publication Registry tracks publications per listener and can persist incomplete publications when the application is configured with an appropriate store. The registry provides the foundation for recovering processing; the attempt-limiting policy still needs to be explicitly designed at the application level.

## Objectives

After this lesson, you can:

- Determine which errors are retryable and which should terminate immediately.
- Set a cap on total executions, including the initial attempt.
- Choose progressive wait intervals, cap wait durations, and prevent multiple consumers from retrying concurrently.
- Combine listener retries with the Event Publication Registry without accidentally creating infinite retries.
- Persist retry state, handle exhausted publications, and ensure business operations are idempotent.
- Test and observe a publication's lifecycle from failure occurrence to completion or transition to compensation.

## 1. Why must retry attempts be limited?

A listener can fail for many reasons: an external service is temporarily unreachable, a rate limit is exceeded, the database is busy, input data is invalid, or a business rule is violated. These causes do not share the same resolution.

Retry fits errors that are likely to disappear over time. It cannot fix a malformed request, a non-existent account, or a forbidden business state. When the system repeats an operation that cannot succeed, each attempt consumes more resources and can worsen overload.

Limiting attempts establishes a deterministic stopping point. When the limit is reached, the system can record the publication as needing intervention, emit an alert, or launch a compensation workflow designed for that business case.

### Classifying errors before retrying

| Error category | Examples | Handling approach |
|---|---|---|
| Transient | Timeout, dropped connection, HTTP 503, temporary rate limit | Retryable with backoff; respect service-returned wait duration if provided |
| Permanent or data-related | Payload missing required field, non-existent customer ID, failed validation | Do not retry automatically; record error and route to data or business handling |
| Self-resolving conflict | Optimistic locking conflict, resource currently being updated | Retry only if the operation can re-run safely and the conflict is likely to clear |
| Unclassified | Exception of unknown cause | Default to conservative handling; add classification before allowing broad retries |

Do not classify solely based on whether an exception is a `RuntimeException`. Use exception type, response code, and business context to decide. For instance, HTTP 429 can usually be retried after a wait; HTTP 400 should generally only be retried after data or the request is corrected.

## 2. Defining the retry budget

`maxAttempts` is the maximum total number of executions for a publication at a single listener, including the first attempt. Thus, `maxAttempts = 3` means one initial run and at most two retries.

The budget should be chosen based on dependency recovery characteristics and how long the business process can wait. A simple status update may use a short budget. An external integration with longer outages may need larger wait intervals, while still imposing a total time cap.

A policy typically includes the following parameters:

| Parameter | Meaning |
|---|---|
| `maxAttempts` | Maximum total number of executions, including the first attempt |
| `initialDelay` | Wait time after the first failure |
| `multiplier` | Factor by which wait time increases after each failure |
| `maxDelay` | Maximum wait cap for a single retry |
| `maxElapsedTime` | Maximum total duration allocated to retries |
| `jitter` | Randomness added to wait time to prevent multiple workers from retrying simultaneously |

With exponential backoff, the base delay after the `k`-th failure can be computed as:

\[
d_k = \min(d_{max}, d_0 \times m^{k-1})
\]

Where `d0` is `initialDelay`, `m` is `multiplier`, and `dmax` is `maxDelay`. Jitter can be added to the base delay to spread out retries. Jitter is especially helpful when many publications fail together due to a shared dependency.

For example, with `maxAttempts = 4`, `initialDelay = 1 second`, `multiplier = 2`, and `maxDelay = 10 seconds`, the expected schedule is:

| Execution | Relative time | If it fails |
|---|---:|---|
| 1 — initial | 0 seconds | Wait ~1 second |
| 2 — 1st retry | After ~1 second | Wait ~2 seconds |
| 3 — 2nd retry | After ~3 seconds | Wait ~4 seconds |
| 4 — 3rd retry | After ~7 seconds | Budget exhausted; transition to terminal handling |

Actual elapsed time may be longer due to jitter, execution time, and worker scheduling. Therefore, also check `maxElapsedTime`; a small attempt count can still take too long if each execution has a large timeout.

## 3. Applying bounded retries to a listener

The example below models a payment module publishing an application event after recording a payment request. The listener calls a payment gateway integration bean. The integration bean retries only transient exceptions and limits total calls.

```java
import java.util.UUID;

public record PaymentRequested(UUID eventId, UUID paymentId) {}
```

The module publishes the event via `ApplicationEventPublisher`:

```java
applicationEventPublisher.publishEvent(
    new PaymentRequested(eventId, paymentId)
);
```

The integration bean uses Spring Retry. The example assumes the application has added the Spring Retry dependency and enabled `@EnableRetry`:

```java
import org.springframework.retry.annotation.Backoff;
import org.springframework.retry.annotation.Retryable;
import org.springframework.stereotype.Service;

@Service
class PaymentGatewayClient {

    private final PaymentGateway gateway;

    PaymentGatewayClient(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    @Retryable(
        retryFor = TemporaryGatewayException.class,
        maxAttempts = 3,
        backoff = @Backoff(
            delay = 500,
            multiplier = 2.0,
            maxDelay = 5_000
        )
    )
    Receipt charge(UUID paymentId, UUID eventId) {
        return gateway.charge(paymentId, eventId.toString());
    }
}
```

The listener calls the integration bean through the Spring proxy:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaymentRequestedListener {

    private final PaymentGatewayClient paymentGatewayClient;

    PaymentRequestedListener(PaymentGatewayClient paymentGatewayClient) {
        this.paymentGatewayClient = paymentGatewayClient;
    }

    @ApplicationModuleListener
    void on(PaymentRequested event) {
        paymentGatewayClient.charge(event.paymentId(), event.eventId());
    }
}
```

In this example, `maxAttempts = 3` caps a single `charge` invocation at at most three executions. Only `TemporaryGatewayException` is retried. Once the budget is exhausted, the final exception propagates out of the listener so publication tracking records that the listener has not completed. If you add a final outcome handler method, do not silently swallow the exception while the business operation remains unhandled; if the listener returns normally, the publication could be marked completed.

`eventId` is passed to the payment gateway as an idempotency key. If the first call was accepted by the payment gateway but the response was lost, a retry may arrive after the operation has already succeeded. The idempotency key lets the payment gateway recognize duplicate requests and avoid creating multiple transactions for the same event. If an external service does not support idempotency, design a reconciliation step before resending operations with financial impact.

## 4. Combining the Event Publication Registry with a retry budget

Spring Modulith tracks publications per listener. When a listener completes successfully, the corresponding publication is marked completed. When a listener fails, the publication remains in an incomplete state so the application can inspect and resubmit it. To recover after a process stop, configure a durable publication store implementation, such as a JDBC, JPA, or MongoDB store appropriate for the application.

Spring Modulith provides `IncompleteEventPublications` to work with incomplete publications. The following example requests resubmission of publications that have been incomplete for longer than two minutes:

```java
import java.time.Duration;

import org.springframework.modulith.events.IncompleteEventPublications;
import org.springframework.stereotype.Component;

@Component
class IncompletePublicationRecovery {

    private final IncompleteEventPublications incompleteEventPublications;

    IncompletePublicationRecovery(
            IncompleteEventPublications incompleteEventPublications) {
        this.incompleteEventPublications = incompleteEventPublications;
    }

    void resubmitOldPublications() {
        incompleteEventPublications
            .resubmitIncompletePublicationsOlderThan(Duration.ofMinutes(2));
    }
}
```

Age-based resubmission is a publication recovery mechanism; by itself, this operation is not an end-to-end retry budget. If a job invokes it at every interval, the same publication can be resubmitted across multiple rounds. Each round runs the listener again and may trigger additional inner retries within the listener. Thus, relying solely on Spring Retry's `maxAttempts` is insufficient if the business requirement is to bound total executions across multiple resubmissions, restarts, or application instances.

When a cross-cutting limit is needed, persist retry state durably keyed by publication identifier and target listener. A retry record may contain:

- `publicationKey`: stable identifier of the publication together with its target listener.
- `attemptCount`: number of executions granted or started.
- `nextAttemptAt`: earliest timestamp when a retry is allowed.
- `lastFailureType` and `lastFailureMessage`: normalized details of the most recent failure.
- `state`: `RETRY_WAIT`, `COMPLETED`, `EXHAUSTED`, or the corresponding business state.
- `updatedAt`: timestamp of the latest update to support monitoring and reconciliation.

The coordination flow can be illustrated with the following pseudocode. The names `RetryLedger`, `PublicationReader`, and `PublicationResubmitter` are application-defined abstractions, not Spring Modulith API names:

```java
for (IncompletePublication publication : publicationReader.findIncomplete()) {
    RetryState state = retryLedger.findOrCreate(publication.key());

    if (state.isExhausted()) {
        terminalHandler.recordForManualReview(publication, state);
        continue;
    }

    if (state.isDue(clock.instant())
            && retryLedger.claimNextAttempt(publication.key())) {
        publicationResubmitter.resubmit(publication);
    }
}
```

`claimNextAttempt` must update atomically so two instances do not simultaneously grant a retry turn for the same publication. This can use a transaction, row lock, or conditional update based on the current `attemptCount`. If a worker crashes after claiming a turn but before processing, a lease or claim timeout lets the system reclaim the abandoned turn. Incrementing the counter before calling the listener is the conservative choice: a crash may consume one attempt, but it cannot exceed the budget due to unrecorded executions.

In this coordinator model, `attemptCount` counts the turns granted by the coordinator for the publication. If each turn also triggers internal retries via Spring Retry, either count internal calls toward the same budget or disable internal retries so the coordinator is the sole authority deciding execution turns. Otherwise, the counter in the ledger will undercount actual invocations.

Standardize on a single place responsible for counting attempts. If the listener, resubmission job, and a client layer each have separate retries, actual calls can multiply. For example, three listener attempts multiplied by four resubmissions can yield up to twelve calls to a dependency. A global budget must account for all retry layers or designate a single layer permitted to retry.

## 5. Handling exhausted attempts

Once a publication reaches `maxAttempts`, stop placing it back into the regular retry schedule. Move it into an observable, actionable terminal state. Depending on business needs, this step can:

1. Store the publication along with the final error, attempt count, and correlation details in a manual-review queue.
2. Emit an alert to the operations team or the owning module's team.
3. Create a reconciliation task to verify state in the external system.
4. Publish a compensation event if the business domain has clearly defined a compensating action.

Retry and compensation solve two different problems. Retry repeats the same operation expecting a transient error to clear. Compensation performs a new business action to bring the system to an acceptable state, such as releasing a held quota or reversing a reservation. Never compensate automatically merely because an exception occurred; first determine whether the initial operation already took effect in the external system.

If a listener succeeded in calling an external system but failed before completing its local transaction, a re-run could repeat the external effect. Therefore, design idempotency at integration boundaries, store external operation reference IDs, and support reconciliation. Marking `EXHAUSTED` should also preserve enough data so an operator can decide to continue, safely skip, or publish a compensating event.

## 6. Keeping retries safe in multi-instance environments

In a multi-instance deployment, the following rules keep the retry budget consistently enforced:

- Store attempt counters and retry timestamps in a shared store, not in a single instance's memory.
- Claim retry turns using an atomic operation to prevent two schedulers from submitting the same publication together.
- Use expiring leases to reclaim claims from workers that stopped abnormally.
- Separate listener concurrency limits from `maxAttempts`; capping attempts does not automatically limit concurrent listener executions.
- Use backoff and jitter to reduce multiple workers calling a newly recovered service simultaneously.
- Set per-call timeouts and cap total retry duration so a worker cannot be tied up indefinitely.
- Maintain retry state per target listener. One event may be handled by multiple modules; a succeeding listener must not erase another listener's failure state.

Transaction boundaries must also be clearly defined. For listeners updating data within the same database, transactions can roll back local changes upon failure. That transaction cannot roll back an HTTP request or a transaction already accepted by an external system. Use idempotency, a transactional outbox/inbox, or reconciliation steps aligned with system boundaries to handle effects outside the transaction.

## 7. Testing attempt-limit policies

Tests should verify behavior at both the retry-policy level and the publication-flow level:

| Scenario | What to verify |
|---|---|
| Dependency succeeds immediately | Listener runs only once and publication completes |
| Transient failure then success | Call count matches needed attempts; wait intervals follow policy |
| Continuous failures | Total executions do not exceed `maxAttempts` |
| Permanent error | No retry; error is recorded for appropriate handling |
| Limit reached | Publication transitions to terminal state and emits required operational signals |
| Application restart | Counter and `nextAttemptAt` are recovered from durable storage |
| Two instances scanning concurrently | A publication is claimed only once per turn |
| External effect succeeded but response lost | Retry does not create duplicate transactions or business effects |
| Event has multiple listeners | Completion state and retry budget are tracked independently per listener |

In unit tests, directly verify backoff math, exhaustion conditions, and exception classification. In integration tests, publish events through the application context, make listeners fail under deterministic scenarios, and verify that publications are completed or remain incomplete as expected. For durable retry state, include restart or coordinator-recreation tests to prove counters are not reset when instances change.

## 8. Observability and operations

A retry policy is only useful when the team can see how it behaves. Monitor at a minimum:

- Number of incomplete publications and age of the oldest incomplete publication.
- Retry counts by listener and error category.
- Number of publications with exhausted budgets awaiting handling.
- Time from first failure to completion or transition to a terminal state.
- Post-retry success rate and repeat failure rate by dependency.

Logs should include event ID, publication key, target listener, current attempt, `maxAttempts`, next retry timestamp, and correlation ID. Avoid using event ID or publication key as high-cardinality metric labels; those values belong in logs and traces. Metrics should group by listener name, error category, or dependency.

In operations, distinguish publications waiting for backoff from publications stuck due to workers, configuration errors, or data errors. Do not raise `maxAttempts` right away when seeing the incomplete queue grow. First inspect publication age, exception categories, dependency health, and retry success rate to choose the proper action.

## 9. Decision flow

```mermaid
flowchart TD
    A[Listener receives application event] --> B[Perform processing]
    B --> C{Processing succeeded?}
    C -->|Yes| D[Mark publication completed]
    C -->|No| E{Error retryable?}
    E -->|No| F[Record terminal error]
    E -->|Yes| G{Budget and time remaining?}
    G -->|Yes| H[Save attempt and nextAttemptAt]
    H --> I[Wait for backoff then retry]
    I --> B
    G -->|No| J[Mark EXHAUSTED]
    J --> K[Reconcile, manual handling, or compensation]
```

Before putting a policy into operation, be able to answer four questions: how many times at most can a publication be tried; which exceptions are permitted for retry; do counters survive resubmissions and restarts; and what does the system do when attempts run out. Once these answers are clear, the Event Publication Registry can take on tracking incomplete publications while the retry policy keeps recovery bounded, predictable, and operable.
