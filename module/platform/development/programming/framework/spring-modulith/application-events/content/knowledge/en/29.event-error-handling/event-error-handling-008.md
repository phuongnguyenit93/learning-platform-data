# Isolating Failing Listeners

An application event in Spring Modulith can be observed by multiple modules. For example, after an order is created, the inventory module reserves stock, the billing module prepares payment capture, and the notification module sends an email. If one listener fails, the system needs to contain the impact to that specific work so independent reactions can still proceed.

Isolating failing listeners means organizing transactions, executors, retries, and publication states so that one failing listener does not drop the event, force already-completed listeners to re-run, or exhaust resources across the entire application. Spring Modulith provides foundational building blocks such as `@ApplicationModuleListener` and the Event Publication Registry; the application must still design appropriate error classification, reprocessing, and observability.

## 1. Why Isolate by Listener?

Suppose the `orders` module emits `OrderPlaced` and three listeners subscribe:

- `InventoryOnOrderPlaced` reserves stock in inventory.
- `BillingOnOrderPlaced` creates a payment request.
- `NotificationOnOrderPlaced` sends a confirmation email.

If the email service is temporarily down, sending the email may fail. That failure should not undo stock reservation or prevent the billing module from finishing its work. Conversely, if the inventory listener fails, the system must retain the inventory listener's incomplete state for later handling.

An unisolated design can cause several problems:

- A failing listener disrupts the event-emitting flow or other listeners.
- Retrying the entire event causes listeners that already succeeded to repeat side effects.
- A slow dependent service ties up all threads, starving unrelated listeners.
- Exceptions get caught and ignored, making the system believe the publication completed.
- No trace exists showing which listener failed, for how long, or what work needs recovery.

The goal is to track and recover each event delivery to each listener individually while preventing a failure in one branch from spreading to independent branches.

## 2. Understanding Error Boundaries for Application Events

An application event can be emitted inside the source module's transaction. With an ordinary synchronous listener, the listener may run inline in the publishing flow. If the listener throws an exception, the exception can propagate back to the caller and affect the publishing flow.

For work that should run after the source transaction commits, Spring Modulith provides `@ApplicationModuleListener`. This annotation is a convenient choice for asynchronous listeners invoked after commit and executed in a separate transaction under Spring Modulith's mechanics.

```mermaid
flowchart TD
    A[Orders module] --> B[Transaction saves order]
    B --> C[Commit]
    C --> D[Event publication registry]
    D --> E[Inventory listener]
    D --> F[Billing listener]
    D --> G[Notification listener]
    E --> H[Inventory transaction]
    F --> I[Billing transaction]
    G --> J[Notification transaction]
```

For transactional listeners tracked by the registry, Spring Modulith manages a separate publication per listener. One event with three transactional listeners can correspond to three independent publications. When the notification listener fails, the notification publication can remain incomplete while the inventory and billing publications have completed.

Key distinctions:

| Component | Responsibility Boundary |
| --- | --- |
| Source transaction | Persists business changes and registers publications in the same transaction. |
| Listener transaction | Encloses the internal side effects of a single listener. |
| Event Publication Registry | Tracks publication status per listener. |
| Executor | Supplies threads for asynchronous listeners; bounds execution resources. |
| Retry/recovery | Returns incomplete publications to processing per application policy. |

Having separate transactions does not automatically isolate all resources. Listeners may still share executors, connection pools, CPU, databases, or external services. To limit blast radius when one listener group is overloaded, design dedicated bulkheads and capacities wherever contention risk exists.

## 3. Using `@ApplicationModuleListener` for Independent Listeners

Place each listener in the module that owns the business reaction. Each listener should have a single clear responsibility and receive enough event data to perform its work without calling back into the source module to mutate its state.

Illustrative event:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {
}
```

Source module emitting the event inside a transaction:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    UUID placeOrder(OrderRequest request) {
        Order order = orders.save(Order.create(request));
        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), order.getId(), Instant.now()));
        return order.getId();
    }
}
```

Types like `Order`, `OrderRepository`, and `OrderRequest` belong to the illustrative domain model. In a real application, the event ID must be generated once per logical emission and remain stable across reprocessing.

Inventory listener:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderPlaced {

    private final InventoryService inventory;

    InventoryOnOrderPlaced(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void reserve(OrderPlaced event) {
        inventory.reserveFor(event.orderId());
    }
}
```

Notification listener:

```java
@Component
class NotificationOnOrderPlaced {

    private final NotificationService notifications;

    NotificationOnOrderPlaced(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void sendConfirmation(OrderPlaced event) {
        notifications.sendOrderConfirmation(event.orderId());
    }
}
```

Both listeners have separate publications. Failure while sending notifications should not force the inventory listener to run again if the inventory publication is already marked completed. Execution still depends on executors and runtime configuration, so monitor both publication status and the health of shared resources.

## 4. Never Let Exceptions Be Swallowed

The Event Publication Registry can only detect a listener failure if the error propagates out of the listener call according to the framework's handling mechanism. If the listener catches an exception and exits normally, the framework may treat the invocation as successful and mark the publication complete.

Example to avoid:

```java
@ApplicationModuleListener
void sendConfirmation(OrderPlaced event) {
    try {
        notifications.sendOrderConfirmation(event.orderId());
    } catch (RuntimeException ex) {
        log.error("Cannot send order confirmation", ex);
        // Normal return: the framework may treat the listener as succeeded.
    }
}
```

If you want to log or attach metadata, record it and rethrow the exception whenever work is genuinely incomplete:

```java
@ApplicationModuleListener
void sendConfirmation(OrderPlaced event) {
    try {
        notifications.sendOrderConfirmation(event.orderId());
    } catch (NotificationUnavailableException ex) {
        log.warn("Notification delivery failed for order {}", event.orderId(), ex);
        throw ex;
    }
}
```

Catch without rethrowing only when the application has finished handling the error via a well-defined workflow—for example, persisting an alternative business state where sending the notification is no longer a condition for completion. Even then, record the handling outcome so operators and observability systems understand why the listener was considered complete.

Do not use a blanket `catch (Exception)` to turn every failure into success. Distinguish retryable errors, unrecoverable data errors, and deliberately handled errors.

## 5. Classify Errors Before Retrying

Not every exception should be retried. Retrying a permanent data error only increases load and lengthens the backlog. Conversely, ignoring a transient timeout can leave valid work unfinished forever.

| Error Category | Examples | Handling Direction |
| --- | --- | --- |
| Transient | Timeout, connection reset, overloaded dependency. | Retry with backoff and attempt/time limits. |
| Fixable via configuration | Expired credentials, wrong endpoint, rate-limit quota. | Fix configuration or permissions, then retry cleanly. |
| Invalid data | Missing business code, unsupported enum, malformed payload schema. | Route to investigation or manual handling; no infinite retries. |
| Business rule violation | Order cancelled, account locked, insufficient inventory. | Record business outcome or emit appropriate compensation. |
| Programming bug | Null dereference, wrong mapping, violated invariant. | Fix code and deploy patch; then evaluate retrying affected publications. |

An error can change category over time. For example, an authentication failure starts as a configuration error; after credentials are fixed, the publication can succeed. Thus, error state should retain enough details for investigation without permanently locking every error into an un-updatable label.

## 6. Retry Only the Failing Listener

With the Event Publication Registry, publication status is tracked per transactional listener. When one listener fails, recover that specific publication rather than re-emitting the entire source event.

Spring Modulith provides the `IncompleteEventPublications` API in supported versions to query and resubmit incomplete publications. The example below illustrates selecting publications by event type and order ID:

```java
import java.util.UUID;

import org.springframework.modulith.events.IncompleteEventPublications;
import org.springframework.stereotype.Service;

@Service
class OrderPublicationRecovery {

    private final IncompleteEventPublications publications;

    OrderPublicationRecovery(IncompleteEventPublications publications) {
        this.publications = publications;
    }

    void retryOrder(UUID orderId) {
        publications.resubmitFailedPublications(publication ->
                publication.getEvent() instanceof OrderPlaced event
                        && event.orderId().equals(orderId));
    }
}
```

This is an illustrative API example; verify exact method names and filtering capabilities for your project's Spring Modulith version. In operational tooling, display the target listener, publication ID, event type, emission timestamp, and business key before allowing a retry.

Recovery guidelines:

- Select only incomplete publications and the specific listener needing processing.
- Confirm the root cause is resolved before resubmitting.
- Cap the batch size of publications resubmitted in one pass.
- Monitor post-retry outcomes and preserve traces of prior failures.
- Never update the completion column directly in the database to force a publication complete.

Recovery APIs do not replace automated retry policies. The application must define what is retried automatically, what requires operator intervention, and how reprocessing rates are throttled.

## 7. Isolate Resources with Executors and Bulkheads

`@ApplicationModuleListener` allows asynchronous execution, yet listeners can share an executor. If one listener calls a slow external service and consumes every thread, other listeners can still be delayed even though their publications are independent.

Consider these measures when resource contention risks exist:

- Bound the executor's thread count and queue capacity.
- Assign separate executors to listener groups with different load profiles if your application's configuration mechanism supports it.
- Cap concurrent calls to a dependent service with a semaphore or bulkhead.
- Set timeouts on I/O calls so threads are never held indefinitely.
- Reject or slow down new work when queues fill rather than accumulating unboundedly.
- Monitor queue depth, active threads, rejection counts, and wait times.

An executor configuration must balance throughput, database connection count, and downstream service capacity. Raising thread counts will not increase throughput if the database pool or an external API is already the bottleneck.

If using multiple executors, explicitly verify which listener runs on which executor and how Spring Modulith configures dispatch. Do not arbitrarily create a global asynchronous `ApplicationEventMulticaster`: that change can affect every listener, transaction semantics, ordering, and exception propagation. Prefer configuration mechanisms supported by your Spring Modulith/Spring version.

## 8. Use Timeouts and Circuit Breakers for Dependent Services

A listener can fail because an external service stops responding. If every retry hammers an impaired service, the system can generate extra load and slow down unrelated flows.

Timeouts cap how long a single call may wait. Circuit breakers temporarily block new calls when failure rates cross a threshold, giving the dependency time to recover. Bulkheads cap concurrent calls so one dependency cannot consume all application resources.

These mechanisms have distinct effects:

| Mechanism | Effect |
| --- | --- |
| Timeout | Bounds the wait duration of a single call. |
| Retry | Re-attempts an operation after a recoverable error. |
| Backoff and jitter | Spaces out retry timestamps and prevents multiple instances retrying in lockstep. |
| Circuit breaker | Temporarily halts calls to a service showing sustained failure. |
| Bulkhead | Caps resources allocated to a task group or dependency. |

Do not retry rapidly inside a listener and also let the listener retry the whole publication without an overarching plan. Two retry layers can multiply call counts drastically. Define an overall retry budget, total timeout, and clear ownership for each attempt.

## 9. Idempotency So Retries Do Not Duplicate Side Effects

A listener may finish its side effect and then the process terminates before the registry marks the publication complete. When the publication is resubmitted, the listener may execute the same operation again.

Therefore, listeners must be idempotent. Processing the same event multiple times must yield a single correct business outcome.

Common techniques:

- Use a stable `eventId` as an idempotency key.
- Persist the processed event ID in the same transaction as the listener's data change.
- Enforce unique constraints on reservations, payment operations, or notification deliveries.
- Pass an idempotency key when calling external APIs if the provider supports it.
- Check business state before transitioning and update conditionally inside a transaction.

Example module-owned inbox table:

```sql
CREATE TABLE processed_event (
    listener_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (listener_name, event_id)
);
```

Record the event ID and update projection or business data in the same transaction. If the unique constraint indicates the event was already processed, the listener can exit according to the defined duplicate rule. Never record inbox success first and perform side effects in another transaction if that could leave a processed marker when actual work failed.

For external APIs, the idempotency key must stay stable across every retry of the same operation. Generating a new event ID on each redelivery makes the target system treat them as separate requests.

## 10. Handling Poison Events and Unrecoverable Errors

A poison event is an event that consistently causes a listener to fail, typically due to invalid payload, incompatible schema, or unprocessable business data. Retrying a poison event infinitely keeps the publication alive forever and wastes resources.

A suitable handling workflow:

1. Detect repeated failures by event type, listener ID, and root cause.
2. Preserve the original payload and metadata needed for investigation.
3. Move the publication into a requires-intervention state per application operations workflow; never arbitrarily mark it complete.
4. Classify the failure: fix data, deploy compatible code, emit a replacement event, or execute compensation.
5. Once resolved, retry the specific publication or process it via a new business command.
6. Record the outcome and root cause to prevent recurrence.

Not every application needs a separate dead-letter table for internal listeners. If you create an error table or queue, define who owns it, how long payloads are retained, how data is protected, and how it links back to the original publication. Avoid creating two conflicting sources of truth between the registry and a custom dead-letter system.

## 11. One Failing Listener Must Not Re-trigger Succeeded Listeners

Suppose `OrderPlaced` has three publications:

| Listener | Status | Action |
| --- | --- | --- |
| Inventory | Completed | No need to resend. |
| Billing | Completed | No need to resend. |
| Notification | Incomplete | Investigate and retry this publication. |

If the application re-emits `OrderPlaced` as a new event to fix the email error, the inventory listener may reserve stock again and the billing listener may create a duplicate payment action. That introduces side effects outside the original failure scope.

Distinguish clearly:

- **Retry publication:** redeliver the same work solely to the failing listener.
- **Republish event:** emit a new event, potentially triggering every registered listener again.
- **Compensation:** issue a new business action to offset an effect that already occurred.

When the goal is to recover one listener, use the targeted publication-retry mechanism. Emit a new event only when the business state has genuinely changed or a new notification with its own identifier and meaning is needed.

## 12. Observing Listeners and Backlogs

To detect failures early, observe per listener instead of counting only total emitted events.

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Incomplete publications per listener | Identifies which module or listener has a backlog. |
| Age of oldest incomplete publication | Detects work stuck longer than business thresholds. |
| Listener processing duration | Finds slow listeners or high-latency dependencies. |
| Listener error rate | Detects rising failure rates per listener/event type. |
| Executor active threads and queue depth | Spots resource exhaustion or queue growth. |
| Retry count and recovery result | Tracks whether reprocessing succeeds. |
| Circuit breaker state | Shows which dependencies are temporarily tripped. |

Logs and traces should carry this metadata:

- Event ID and event type.
- Publication ID and listener ID if available.
- Aggregate/business ID and correlation ID.
- Emission timestamp, listener start time, and finish time.
- Attempt number, error type, and involved dependency.

Do not log full payloads if metadata alone suffices for investigation. Events may contain customer details, payment info, or internal data; apply masking, access restrictions, and log retention policies.

Useful alerts typically trigger on incomplete publication age, backlog trends, or sustained error rates. Do not alert just because a brand-new publication is incomplete for a few milliseconds, since asynchronous listeners naturally take time to run.

## 13. Testing Listener Isolation

Unit tests for individual listeners verify isolated logic, while integration tests are required to confirm the registry, transactions, and dispatch work properly.

Important scenarios:

- **One listener fails:** publish an event with multiple transactional listeners; make one throw an exception and assert its publication remains incomplete.
- **Other listeners still complete:** confirm publications for independent listeners are processed and marked complete.
- **Selective retry:** recover the failed publication and verify already-succeeded listeners are not unexpectedly re-invoked.
- **Exception propagation:** verify exceptions are not caught and swallowed causing false completion.
- **Source transaction rollback:** verify publications are not committed when the source transaction rolls back.
- **Listener transaction rollback:** verify listener data mutations roll back when the listener fails.
- **Duplicate delivery:** redeliver the same event and verify idempotency prevents duplicate side effects.
- **Executor saturation:** simulate a slow listener and verify resource caps, queueing, and rejections are observable.
- **Dependency outage:** make an external service time out or fail and verify retry/circuit breaker behavior follows policy.
- **Poison event:** verify data errors do not retry infinitely and have an investigation path.

For after-commit listeners, tests wrapped in a transaction that rolls back may not fire the listener as in production. Establish clear transaction boundaries and ensure the source transaction actually commits before inspecting publication status or listener data.

## 14. Runbook When a Listener Fails

A concise runbook helps operators act within the right scope and avoid repeating already-succeeded side effects.

### Step 1: Identify the Listener and Publication

- Locate incomplete publications exceeding the alert threshold.
- Record publication ID, listener ID, event type, event ID, and business reference.
- Check the status of other listeners for the same event.

### Step 2: Classify the Root Cause

- Read related exceptions and traces.
- Check databases, executors, and external dependencies.
- Determine whether the cause is transient, configuration, data, or business logic.
- Check whether side effects may have occurred before the process stopped.

### Step 3: Choose a Recovery Path

- Fix dependency/configuration and retry if recoverable.
- Fix code or schema and retry if the listener failed due to a deployment bug.
- Move to manual handling or compensation if the event is no longer valid.
- Escalate if it is unclear whether side effects already happened.

### Step 4: Bounded Retry

- Target the exact publication and listener.
- Cap batch sizes and watch the executor.
- Keep the original event ID/idempotency key.
- Never re-emit the source event if only one listener failed.

### Step 5: Verify and Close the Incident

- Confirm the publication is marked complete after the listener genuinely succeeds.
- Verify business state and side effects at the dependency.
- Record the operator, timestamp, reason, and recovery result.
- Add alerts or tests if the root cause can recur.

## 15. Common Pitfalls

- Using synchronous listeners for slow work or external calls without evaluating impact on the source transaction.
- Catching exceptions and returning normally so the registry thinks the listener succeeded.
- Retrying the entire event when only one listener failed.
- Assuming separate transactions mean executors and all resources are isolated.
- Sharing a single unbounded executor across all listener groups.
- Retrying fast and infinitely while a dependency is down.
- Failing to design idempotency for external side effects.
- Updating publication status directly in the database to clear backlogs.
- Treating the Event Publication Registry as a general event store or dead-letter queue.
- Failing to monitor publication age and backlog per listener.

## Design Checklist

- [ ] Each listener has one clear business responsibility and belongs to the module owning that work.
- [ ] Post-commit work uses an appropriate transactional listener, such as `@ApplicationModuleListener`.
- [ ] Each listener has independent publication tracking when recovery is needed.
- [ ] Unhandled exceptions propagate out so the registry detects failure.
- [ ] Errors are classified before retrying.
- [ ] Retries target only the failing publication and are bounded.
- [ ] Listeners are idempotent and preserve a stable event ID across retries.
- [ ] Executors, queues, and dependencies have appropriate resource limits.
- [ ] Timeouts, backoff, and circuit breakers protect external service calls.
- [ ] Procedures exist for poison events and manual handling.
- [ ] Metrics/logs include listener, publication, event, and correlation IDs.
- [ ] Integration tests verify a failing listener does not corrupt independent listeners' state.

Isolating failing listeners lets applications contain blast radius and recover individual pieces of work in a controlled way. When transactions, the publication registry, executors, retries, and idempotency are designed together, a failing listener can be investigated and reprocessed without repeating side effects already completed in other modules.
