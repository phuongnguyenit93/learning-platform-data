# Delayed Events in Spring Modulith: Detection, Handling, and Recovery

In a Spring Modulith system, application events let modules communicate without directly calling each other’s implementations. For instance, the `orders` module publishes `OrderPlaced` when an order is created; `billing` listens to issue an invoice; `notifications` sends confirmation. Yet if an order is saved successfully and **many minutes later the invoice still has not appeared**, where is the event delayed? Was the event lost, did the listener fail, has the transaction not committed, or is the receiver waiting on resources?

This belongs to **Event Delivery Reliability** in `SPRING_MODULITH_APPLICATION_EVENTS`. This lesson focuses on **delayed event delivery/processing**: distinguishing unintended delays from intentional delays, measuring latency accurately, identifying bottlenecks in the lifecycle, operating the Event Publication Registry and recovery, handling retries/idempotency, avoiding stale out-of-order updates, and testing real-world scenarios.

> **Core takeaway:** A delayed event is **not necessarily lost**; a published event is **not necessarily processed**; and an `INCOMPLETE` publication **does not prove on its own** that the cause is a slow executor. Establish timestamps and statuses for **each listener** before deciding to resubmit or ignore.

## 1. What Does “Delayed Event” Mean?

In an event flow, several distinct delays exist:

1. **Pre-publish delay:** business logic started, but the event has not been created or `publishEvent(...)` has not been called yet.
2. **Transaction delay:** the event was published inside a transaction, so an `AFTER_COMMIT` listener must wait for the source transaction to commit.
3. **Dispatch/queue wait delay:** the transaction committed, yet the async listener is queued in an executor or broker.
4. **In-flight processing delay:** the handler started but is waiting on database locks, I/O, external APIs, or retries.
5. **Recovery delay:** the handler failed, the publication remains incomplete, and it is waiting on retry/resubmit scheduling or operator action.
6. **Intentional delay:** business rules schedule execution for a future time, such as sending a payment reminder after 24 hours.

Do not collapse all of these into one generic “event latency” metric. **Start delay** differs from **processing duration** and **post-failure recovery wait**.

| Symptom | Observable evidence | Initial interpretation |
| --- | --- | --- |
| Order not committed yet | After-commit listener has not fired | May be normal during a long-running transaction |
| Order committed, publication recorded, listener not run | Publication is pending | Check executor, scheduling, startup/recovery |
| Listener started but not finished | High processing duration | Check DB locks, HTTP timeouts, resource pools |
| Handler failed, publication incomplete | Recent error/attempt | Check root cause and retry policy |
| Event sent to broker, slow consumer | Message in broker, high consumer lag | Delay is in the integration system, not internal Spring listener |
| Event never published or no matching target | No publication trace | Likely not a “delay”; inspect producer/transaction/registration |

One event can be delayed for `billing` while `notifications` completes on time. Thus **the unit of observation is usually event–listener/publication**, not just the event.

## 2. Running Example: Order Created, Invoice Arrives Late

Suppose we have three modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlaced.java
│   └── internal
│       └── PlaceOrderService.java
├── billing
│   └── internal
│       ├── OrderPlacedInvoiceListener.java
│       └── InvoiceService.java
└── notifications
    └── internal
        ├── OrderPlacedNotificationListener.java
        └── NotificationService.java
```

`orders` owns order creation. `billing` owns invoice issuance. `notifications` owns sending notifications. Both consumers only need to know `orders`’s public event and must not depend on `orders.internal.OrderRepository`.

### Illustrative Timeline

```text
10:00:00.000  orders: executes PlaceOrder
10:00:00.120  orders: publishes OrderPlaced(E-19)
10:00:00.155  orders: transaction COMMITS
10:00:00.180  notifications: starts E-19
10:00:00.290  notifications: completes E-19
10:00:00.155  billing: publication pending
10:03:30.000  billing: handler starts E-19
10:03:31.000  billing: creates Invoice successfully
```

From the user’s viewpoint, “the invoice arrived over 3 minutes late.” Operationally, separate:

- Wait time from commit to `billing` start: roughly 3 minutes 30 seconds.
- Time `billing` spent running the handler: roughly 1 second.
- `notifications` finished early, proving both subscribers have independent states.

These numbers are **purely illustrative**. Never treat them as Spring Modulith defaults.

```mermaid
flowchart LR
    O[orders commit] --> P[OrderPlaced]
    P --> N[notifications listener]
    P --> BQ[billing publication pending]
    BQ -->|Awaiting executor / recovery| B[billing listener]
    B --> I[InvoiceIssued]
    N --> C[Confirmation sent]
```

Key point: the publisher does not need to know whether `billing` is overloaded; however, **operations** must know which publications are backlogged and impacting business SLAs.

## 3. Timestamps Must Be Defined Clearly

An event may carry a producer-generated `occurredAt`, yet this is **not automatically** the transaction commit time or listener receive time.

| Symbol | Milestone | How to capture |
| --- | --- | --- |
| `t_business` | Business fact recorded | Immutable metadata in event |
| `t_publish` | Code calls `publishEvent` | Instrument at publisher; does not guarantee commit |
| `t_commit` | Source transaction commits | Instrument transaction/lifecycle if needed |
| `t_eligible` | Listener becomes eligible to run | Typically after commit for transactional listeners |
| `t_start` | Handler actually starts | Instrument at start of handler |
| `t_finish` | Handler finishes per contract | Instrument after side effect and transaction commit |
| `t_completed` | Publication marked completed by registry | Registry status per adapter/backend |

Measurements:

```text
Publication wait        = t_start - t_eligible
Handler processing time = t_finish - t_start
End-to-end completion   = t_completed - t_business
Publication outstanding = now - t_eligible (if not yet completed)
```

**Note:** These subtractions are valid only if timestamps are collected reliably with consistent clocks or distributed correlation. Within one JVM, monotonic clocks are better for accurate durations; across machines, synchronize clocks and bound clock skew.

If you only have `occurredAt` and `startedAt`, name the metric “event age until processing start”—**do not call it exact post-commit latency**.

### Which SLAs Should Be Agreed Upon?

A product might define:

- Orders must confirm as soon as the order-creation transaction commits.
- Invoices must exist within a permitted business window after commit.
- Confirmation emails may trail invoices, or vice versa.
- Analytics can tolerate longer delays since it sits off the order-processing critical path.

Each listener target should have its **own SLO/SLA**. An alert like “any event delayed over 30 seconds” is rarely helpful when consumers vary widely in processing time and criticality.

## 4. Common Delay Points in Spring Application Events

From an internal application event’s perspective, the flow looks like:

```mermaid
flowchart TB
    A[orders application service] --> B[publishEvent]
    B --> C{Source transaction}
    C -->|Running| W[Wait for commit]
    W -->|Commit| D[Dispatch after-commit listeners]
    W -->|Rollback| X[Do not run AFTER_COMMIT]
    D --> Q[Executor queue if async]
    Q --> H[billing handler]
    H --> R[DB / API / broker / business rules]
    R --> S{Succeeded?}
    S -->|Yes| F[Publication completed]
    S -->|No| E[Incomplete, needs investigation/recovery]
```

Causes to inspect in order:

1. **Long-running source transaction:** `@TransactionalEventListener(AFTER_COMMIT)` cannot start until the transaction commits.
2. **Saturated executor:** busy workers, long queues, thread starvation.
3. **Scheduling errors:** executor rejecting tasks or application shutting down.
4. **Stuck handler:** waiting on DB transaction locks, connection pools, or HTTP calls lacking timeouts.
5. **Retry/backoff mechanisms:** publications held back before retrying after errors.
6. **Restart/deployment:** incomplete work awaiting recovery; without durable storage, it may be lost.
7. **Listener/transaction conditions:** listener unregistered or condition unmatched; **this may be an unprocessed event, not a delayed one**.

Always check transaction boundaries and listener registration before enlarging thread pools. If `@TransactionalEventListener` isn’t running because events are published outside a transaction, adding workers fixes nothing.

## 5. Choosing the Right Listener Timing: Sync, Async, and After-Commit

| Mechanism | Default timing | Delay-related characteristics |
| --- | --- | --- |
| `@EventListener` | Runs synchronously on publish | Can lengthen source transaction or request latency |
| `@Async @EventListener` | Scheduled async on publish | Can run before commit; queue can lag |
| `@TransactionalEventListener` | Default `AFTER_COMMIT`, not async | Waits for transaction; handler may run on commit thread |
| `@Async @TransactionalEventListener` | Waits for commit then runs async | Uses queue and workers; DB writes need a new transaction |
| `@ApplicationModuleListener` | After commit, async, new transaction | Suits cross-module reactions; still subject to executor/handler/recovery delays |

For invoicing after an order commits, `@ApplicationModuleListener` is usually a clean choice in Spring Modulith. However:

- It does not guarantee invoicing completes before the HTTP response returns.
- It does not guarantee publications persist without registry storage configured.
- It does not preclude handlers receiving the same event multiple times during recovery.

### Public Event Example

```java
// com.example.shop.orders.OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        long orderVersion,
        Instant occurredAt,
        UUID correlationId
) {}
```

`orderVersion` is an **application-defined** aggregate version used to handle late or out-of-order events. It is not a mandatory Spring Modulith field. `correlationId` aids cross-flow observability and should be generated/propagated consistently.

### Publisher Emits One Business Fact

```java
// com.example.shop.orders.internal.PlaceOrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PlaceOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    PlaceOrderService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public UUID place(UUID customerId, String sku, int quantity,
                      UUID correlationId) {
        // Order and OrderRepository are internal domain/persistence types
        // implemented per the orders module's rules.
        Order order = Order.place(customerId, sku, quantity);
        orders.save(order);

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                order.version(),
                Instant.now(clock),
                correlationId
        ));
        return order.id();
    }
}
```

The example requires a `Clock` bean and domain/repository implementations in a real project. `publishEvent(...)` executes **inside the transaction, before commit**; if the transaction rolls back, `AFTER_COMMIT` listeners do not execute.

### After-Commit Invoice Listener

```java
// com.example.shop.billing.internal.OrderPlacedInvoiceListener.java
package com.example.shop.billing.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedInvoiceListener {

    private final InvoiceService invoices;

    OrderPlacedInvoiceListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Perform billing work without writing to orders tables.
        invoices.issueOnce(
                event.orderId(),
                event.eventId(),
                event.orderVersion()
        );
    }
}
```

`InvoiceService.issueOnce(...)` is an illustrative business method. It must handle idempotency by order key and decide how to interpret late events. The listener annotation decouples processing from `orders`’s transaction; **it does not define a timeout/SLA for `billing` on its own**.

## 6. Event Publication Registry: What Is an Incomplete Publication?

Spring Modulith provides the **Event Publication Registry** to track publications to transactional event listeners when a suitable storage implementation is configured (such as JDBC, JPA, or MongoDB depending on version).

Key concepts:

- One event like `OrderPlaced(E-19)` can be delivered to **multiple target listeners**.
- The registry can persist one publication per event/target pair.
- When a handler is recorded as succeeding, that publication is marked **completed**.
- Until completion is recorded, the publication stays **incomplete**—whether because the handler has not run yet, is waiting, failed, crashed, or hit another issue.
- Recovery/resubmission should follow configured mechanisms and policies; do not assume the system always retries immediately.

**Logical** example table (not the official SQL schema of every version):

| Event | Target | Observed state | Notes |
| --- | --- | --- | --- |
| `E-19` | `billing.on(OrderPlaced)` | INCOMPLETE | Waiting or failed; needs investigation |
| `E-19` | `notifications.on(OrderPlaced)` | COMPLETED | Completed for this listener |
| `E-20` | `billing.on(OrderPlaced)` | COMPLETED | No recovery needed |
| `E-21` | `billing.on(OrderPlaced)` | INCOMPLETE | Check retry/backoff |

**Incomplete does not mean failed.** A publication might simply be queued in an executor or awaiting completion marking. Resubmitting too aggressively can trigger two executions concurrently. Therefore, distinguish aged publications, actively running tasks, and genuinely stuck publications.

### The Registry Does Not Replace Schedulers or Brokers

The registry tracks and assists recovery for application events per version/configuration. It does not natively provide **scheduling delivery for a specific future business time**, nor does it automatically push events to Kafka/RabbitMQ. For broker messages or scheduled delivery, build an appropriate adapter/outbox/scheduler.

### Publication Records Must Be Durably Persisted

If the goal is preventing task loss on post-commit JVM crashes, verify:

1. Appropriate registry storage dependency and configuration exist.
2. Publications are written within the right source business transaction/lifecycle.
3. Registry storage is available and not disabled/schema-broken during deployments.
4. Mechanisms exist to query incomplete publications and recover them per policy.
5. Re-processing an event in the listener remains safe.

Never assume durability solely from seeing `@ApplicationModuleListener`. Without registry storage and recovery, slow async tasks can be lost when the process stops.

## 7. Distinguishing Backlogs, Handler Failures, and Truly Lost Events

These symptoms require different responses:

| Case | Symptoms | Appropriate action |
| --- | --- | --- |
| **Normal backlog** | Queue grows during traffic spikes while processing progresses | Monitor age and throughput; scale capacity if justified |
| **Slow handler** | Task started, processing duration rises | Investigate DB locks, I/O timeouts, downstream |
| **Listener failure** | Exceptions logged, publication incomplete | Classify errors, fix root cause, then retry |
| **Task rejected** | Executor rejection, unprocessed | Retain publication marker, alert, and recover |
| **App recently restarted** | Pending events after shutdown | Trigger recovery per policy |
| **Event never published** | No event/registry record found | Inspect producer, rollback, transaction, listener conditions |
| **Event reached broker, slow consumer** | Consumer lag rising | Inspect broker/consumer; do not arbitrarily resubmit app listener |
| **Processed yet completion unrecorded** | Side effect exists, registry incomplete | Deduplicate and mark result properly via retry/idempotency |

Never declare an “event lost” merely because the user does not see the invoice immediately. Conversely, **never claim an event is guaranteed to arrive** without durable storage, recovery, and crash-point testing.

## 8. Executor Backlogs and Backpressure

For async listeners, the executor is a common bottleneck. Suppose the system receives 100 events/sec while handlers average 30 events/sec under current settings. If the imbalance persists, the queue grows and events fall further behind.

Example executor configuration for `@Async("reliableEventExecutor")`:

```java
// com.example.shop.config.EventAsyncConfig.java
package com.example.shop.config;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class EventAsyncConfig {

    @Bean(name = "reliableEventExecutor")
    Executor reliableEventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("event-worker-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        executor.initialize();
        return executor;
    }
}
```

These parameters are **purely illustrative** and must be chosen based on real load, downstream capacity, processing duration, and business requirements. Naming a bean `reliableEventExecutor` does not automatically bind every `@ApplicationModuleListener` unless configured/pointed to it. Verify your actual async configuration and how the framework selects executors.

Pairing explicitly with a listener:

```java
@Component
class BillingAfterCommitListener {

    private final InvoiceService invoices;

    BillingAfterCommitListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @Async("reliableEventExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        invoices.issueOnce(event.orderId(), event.eventId(),
                           event.orderVersion());
    }
}
```

This snippet assumes matching imports, a configured executor bean, and `InvoiceService` opening a suitable transaction for writes. An after-commit `@TransactionalEventListener` **does not open a new transaction automatically**; if the handler writes to the DB, start a new transaction in the service. This is an **alternative** to `@ApplicationModuleListener`—never register both for the same task unless intentional and protected by idempotency.

### What Happens When the Queue Is Full?

The executor can throw a rejection exception, run the task on the caller thread (depending on rejection policy), or react per config. Notably, `CallerRunsPolicy` can cause “async” work to block the request/transaction thread.

Establish a clear policy:

- Bound queue capacity to avoid unbounded memory growth.
- Measure queue depth, active threads, rejection counts, and wait times.
- Configure HTTP/database timeouts so workers never hang forever.
- Ensure rejected tasks **are never falsely marked completed**.
- For non-loss-tolerant work, rely on durable publications and recovery; never treat a bounded in-memory queue as durable.

## 9. Retry Mechanisms: Delays Waiting for Retries

Not every delayed event is waiting on a worker. Some publications are waiting on **intentional retries after errors**.

Example:

```text
10:00  billing receives OrderPlaced E-19
10:00  database lock timeout -> failure
10:01  retry #1 -> still fails
10:03  retry #2 -> succeeds
10:03  publication marked completed
```

These timestamps illustrate an application-defined policy. Spring Modulith does not promise a 1-minute, 2-minute retry schedule across all versions/backends.

A good retry policy specifies:

| Decision | Example guideline |
| --- | --- |
| Retryable errors? | Timeouts, transient network failures, deadlocks |
| Non-blind-retry errors | Invalid schema, permanent permission errors, unsatisfiable business rules |
| Max retries | Attempt count/budget based on criticality |
| Spacing | Exponential backoff, jitter, avoid thundering herds |
| Per-attempt timeout | Never wait indefinitely on external APIs |
| When budget exhausted | Alert, route to manual intervention or dead-letter handling |
| Deduplication keys | Event ID, business keys, uniqueness, and side-effect idempotency |

*Illustrative backoff algorithm* (not a built-in registry API):

```text
baseDelay = 5 seconds
maxDelay  = 5 minutes

for attempt = 1, 2, 3, ...:
    delay = min(maxDelay, baseDelay * 2^(attempt - 1))
    delay = delay + randomJitter(delay)
    nextEligibleAt = now + delay
    persist retry state in a durable store when required
```

Crucially, **persist retry schedules** if they must survive restarts. Never use `Thread.sleep(...)` inside a listener to “wait 5 minutes”: it occupies a worker thread, increases backlogs, and vanishes on JVM shutdown.

### Retries Can Amplify Delays

If every retry hits an already overloaded external system, synchronized retries worsen the outage. Bound concurrency, apply backoff, set timeouts, add circuit breakers where appropriate, and monitor actual recovery rates.

## 10. Late Events Must Still Be Processed Business-Correctly

**The second issue after delay is correctness when data has moved on.** For example:

```text
10:00 OrderPlaced(orderId=O-42, orderVersion=1)
10:01 OrderCancelled(orderId=O-42, orderVersion=2)
10:05 billing finally receives OrderPlaced version 1
```

If `billing` blindly issues an invoice 5 minutes later without checking business rules, it might invoice a cancelled order.

Two main strategies:

1. **Snapshot-based events:** events carry immutable facts/details from when they occurred; consumers apply business rules based on the snapshot and emitted version.
2. **State-aware consumers:** consumers check current state via a public query API or their own local state machine to decide whether a stale event still needs processing.

You cannot apply a blanket rule “always ignore late events”. For an issued invoice, an **adjustment/refund entry** may be needed rather than ignoring historical truth. For a “new order” email, skipping it when the order is already cancelled may be right. **Lateness handling is a per-subscriber business rule**, not a universal technical rule.

### Versioning and Ordering

A public event can include `orderVersion` so consumers know the aggregate’s change sequence. Yet versions help only when the producer assigns them consistently and consumers store/compare them properly.

| Case | Behavior to consider |
| --- | --- |
| Event version equals processed version | Duplicate; handle idempotently |
| Event version lower than consumer’s current version | Stale event; ignore or compensate per business rules |
| Event version is the exact next number | Eligible to apply if state machine permits |
| Event version jumps ahead by a gap | Predecessors may be missing; buffer or reconcile per policy |
| Different event types arrive out of order | Never assume async callbacks share global ordering |

Never rely solely on `occurredAt` for strict ordering; close timestamps, clock skew, or retries can produce wrong conclusions.

## 11. Idempotency: Recovery Can Cause Redeliveries

Suppose `billing` creates an invoice successfully, then crashes **before the publication is marked completed**. On restart, the registry sees the incomplete publication and operators resubmit it. The handler runs again.

Without idempotency, a delayed event can create two invoices. Handling code must both guard against duplicate deliveries and enforce business invariants.

```java
// Pseudocode inside billing; omits full domain/repository types.
@Transactional
public void issueOnce(UUID orderId, UUID eventId, long version) {
    if (invoiceRepository.existsByOrderId(orderId)) {
        return;
    }

    if (!invoicePolicy.canIssue(orderId, version)) {
        return; // Business decision: checked that state already moved on.
    }

    invoiceRepository.save(
            Invoice.forOrder(orderId, eventId)
    );
    // Database requires an appropriate UNIQUE(order_id) business constraint.
}
```

In a real system, note:

- `existsByOrderId(...)` then insert **cannot prevent race conditions** under concurrent workers; use proper unique constraints/locking.
- If business rules allow multiple invoice types per order, the uniqueness key must match that exact invariant rather than blindly using `orderId`.
- If the handler must query `orders`, use only public APIs—never import `orders.internal.OrderRepository`.
- If policy decides to skip an event, distinguish **valid business skips** from **retryable failures**. Never swallow an exception and return success just because an order query temporarily failed.
- For email or external APIs, use dedicated idempotency keys and reconciliation; marking processed in a DB does not make external side effects exactly-once.

### Where Does a Stable Event ID Matter?

Keep `eventId` unchanged when retrying **the same event**. Generating a new `eventId` on every resubmission breaks event-ID deduplication. Still, **business-key** idempotency remains necessary because two differently identified events can refer to the same business fact.

## 12. Intentionally Delayed Events: Do Not Abuse the Registry

Not every delay is an incident. Some use cases wait deliberately:

- Cancel an order if unpaid after 30 minutes.
- Send a payment reminder after 24 hours.
- Send a survey 3 days after delivery.
- Run reconciliation sync at end of day.

These are **scheduled commands/jobs** or **deferred workflows** with deadlines, not merely slow listeners.

### Choose a Durable Deadline Model

For example, cancelling an order if unpaid after 30 minutes:

1. `orders` persists `OrderCreated` and a `paymentDeadline` alongside business state.
2. A scheduler/job queries orders whose deadline has passed and remain unpaid.
3. The scheduler **invokes a use case on `orders`** to execute `ExpireOrder` (command).
4. `orders` checks current state and transitions to `EXPIRED` only if valid.
5. On successful transition, `orders` publishes `OrderExpired`.
6. Other modules listen to `OrderExpired` under appropriate phase/transaction semantics.

```mermaid
flowchart LR
    A[orders creates order + deadline] --> DB[(DB storing deadline)]
    C[Scheduler] -->|Query expired orders| DB
    C -->|ExpireOrder command| O[orders use case]
    O --> S{Order still unpaid?}
    S -->|Yes| E[Set EXPIRED + publish OrderExpired]
    S -->|No| K[Skip, do not emit expiry event]
```

**Do not** sleep an `@ApplicationModuleListener` for 30 minutes with `Thread.sleep` or expect the registry to hold publications until an arbitrary future deadline. That is not the Event Publication Registry’s primary purpose.

When durable scheduling is needed, use a scheduler/workflow/delayed-queue with proper persistence, idempotency keys, and restart recovery.

### “Due” Does Not Mean “Execute Blindly”

Even when a job fires on time, the order might have been paid seconds earlier or hit a race condition. **The use case owning the state must re-verify invariants inside a transaction**; never let a scheduler directly update tables across module boundaries.

## 13. Recovering Stuck Publications: Operations Runbook

When alerted about late invoices, a safe operational workflow follows this sequence:

### Step 1 — Verify the Source Truth

Locate `orderId`, `eventId`, committed transaction, and `occurredAt`. If the order never actually committed, **do not manually publish `OrderPlaced`** to “fix” it.

### Step 2 — Check Target Listeners and Publication State

Verify `billing` has a compatible listener registered, the registry holds a corresponding publication, and whether `notifications` finished. Never infer one subscriber’s state from another’s.

### Step 3 — Check for In-Flight Processing

Inspect active threads/workers, queue depth, current handler runtime, DB locks, and API timeouts. If a publication is legitimately executing, premature resubmission creates unnecessary contention.

### Step 4 — Classify the Error

Check exceptions and recent attempts: transient (network/DB lock), permanent (schema/config), resource exhaustion (pool/queue), business rule error, or stale event. Each requires a different fix.

### Step 5 — Fix the Root Cause Before Resubmitting

For example, restore connectivity, fix configuration, deploy compatibility fixes, or scale workers with measurement. For stale events, confirm overdue handling policies.

### Step 6 — Controlled Resubmission

Use the **recovery/resubmission mechanism of your Spring Modulith version and registry backend**; do not re-invoke `PlaceOrder` or publish a new event with a different `eventId` just to force execution. Apply rate limits, batch sizes, and publication filters.

### Step 7 — Verify Side Effects and Completion

Confirm the invoice actually exists, the target publication is marked completed, no duplicates were created, and the backlog is shrinking.

### Step 8 — Monitor for Recurrence

Track p95/p99 latency, incomplete publication age, and retry rates per listener. Simply clearing alerts without fixing causes lets backlogs regrow.

**Note:** Specific query/resubmission APIs of the Event Publication Registry vary by version. This lesson presents a design-level runbook without inventing hypothetical method names as official APIs.

## 14. Quick Diagnostic Table

| Symptom | Hypothesis | Priority check |
| --- | --- | --- |
| `PublishedEvents` sees event, after-commit listener didn’t run | Test transaction rolled back or published outside transaction | Transaction manager, real commit, `fallbackExecution` |
| No publication in registry | No matching transactional listener, storage misconfig, or source rolled back | Bean registration, listener condition, transaction, backend |
| Registry incomplete, executor queue very long | Throughput backlog | Queue age, active workers, handler duration |
| Registry incomplete, handler hits DB timeout | Processing failed and awaits retry | Stack trace, retry policy, DB locks/pool |
| Registry incomplete yet invoice exists | Side effect succeeded before crash/completion failure | Idempotent replay, uniqueness |
| Invoice created for cancelled order | Stale or out-of-order event | State machine, snapshot/aggregate version |
| Message in broker, large consumer lag | Bottleneck in external consumer | Broker lag, consumer instances, retries |
| Pending items unrecovered after restart | Missing recovery policy or non-durable backend | Registry persistence, startup/replay config |
| Rejection count spiking | Executor overloaded | Pool/queue/rejection policy, backpressure |
| Event seen in `orders` but missing in `billing` | Missing target listener or filter | Component scan, conditions, module boundaries |

For every issue, verify before acting; **never manually delete registry rows** just to lower pending counts, or you may erase the record of unfinished work.

## 15. Testing Delayed Events

### 15.1. Distinguish Publication Tests from Completion Tests

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to verify a module emits events:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersEventTest {

    @Autowired Orders orders;

    @Test
    void orderPlacementPublishesEvent(PublishedEvents events) {
        UUID orderId = orders.place(
                new PlaceOrder(UUID.randomUUID(), "BOOK-01", 2)
        );

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
            .hasSize(1);
    }
}
```

This assumes `Orders.place(PlaceOrder)` public API, domain, persistence, and test setup exist. The test only proves **the event was published**. It does not prove the listener ran after commit, the invoice exists, the publication completed, or the event wasn’t delayed.

### 15.2. Testing After-Commit with Real Transactions

Use `TransactionTemplate` to ensure the test transaction truly commits, then await async listener effects with timeout assertions:

```java
// Integration test pseudocode:
UUID orderId = transactionTemplate.execute(status ->
        orders.place(validCommand)
);

// Do not assert invoice immediately: async listener may not have run yet.
// await().atMost(Duration.ofSeconds(10))
//        .untilAsserted(() -> assertThat(
//              invoices.countForOrder(orderId)).isEqualTo(1));
```

This is illustrative: configure test transactions/persistence, and watch propagation on `orders.place(...)` if already `@Transactional`. Avoid fixed `Thread.sleep(1000)` as a success criterion; tests will flake on slow CI.

### 15.3. Testing Delays, Failures, and Recovery

| Scenario | What to prove |
| --- | --- |
| Executor holds task in controlled queue | Publisher/transaction commit does not block on handler completion |
| Handler paused at barrier then released | Publication is incomplete beforehand; completes once handler succeeds |
| Source transaction rolls back | `AFTER_COMMIT` listener does not run |
| Handler times out or throws exception | Unfinished side effect is not falsely marked completed |
| Registry holds incomplete publication across JVM restart | Recovery/resubmission works per config; event is not lost |
| Publication resubmitted twice rapidly | Consumer is idempotent and does not double side effects |
| Place-order event arrives after cancel event | State machine/version protects invariants |
| Queue full, executor rejects | Failure marker and recovery work, no silent drops |
| Event exceeds business deadline | “Skip / compensate / continue” policy executes verified |
| Two modules receive the same event | Success/failure states remain independent per target |

To reproduce delays deterministically, use **barriers/latches or controllable test executors** rather than long arbitrary sleeps. Always release barriers in cleanup so CI never hangs.

### 15.4. Testing Module Boundaries

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void verify() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test catches dependency structure violations detected by Spring Modulith. It **does not test** late events, retries, transaction timing, or idempotency; those need dedicated integration tests.

## 16. Observability: Dashboards for Slow Events

A good dashboard answers not just **how many events are incomplete**, but also **why and for how long**.

| Metric | Purpose |
| --- | --- |
| Incomplete publication count by event type/target | Identify which module still has pending work |
| Oldest incomplete publication age | Spot the longest-stuck task |
| Queue depth / active workers / rejected tasks | Identify executor capacity shortages |
| Start delay p50/p95/p99 | Measure wait time before handler starts |
| Processing duration p50/p95/p99 | Measure real execution speed |
| Retry count and last error category | Distinguish recurring failures from backlogs |
| Commit-to-completion latency | Monitor eventual consistency / SLOs |
| Duplicate suppression count | Assess replay volume and idempotency |
| Orders without invoices beyond threshold | Business KPI, not just technical metrics |
| Consumer lag if externalized to broker | Isolate integration delays outside the app |

Useful fields in traces/logs:

```json
{
  "eventType": "OrderPlaced",
  "eventId": "e2842cc9-30f3-4f52-96f0-067f5e927614",
  "sourceModule": "orders",
  "aggregateId": "2d629d26-64fb-47ea-a832-e4ef24284cf1",
  "targetListener": "billing.OrderPlacedInvoiceListener",
  "correlationId": "1a2cd093-52eb-4cb6-bdfe-0c4c3bf1924c",
  "publicationState": "INCOMPLETE",
  "lastErrorCategory": "DATABASE_TIMEOUT",
  "retryAttempt": 2,
  "ageSeconds": 210
}
```

This JSON is an **application-defined example schema**, not a Spring Modulith default format or official status enum list. Never log payment details, emails, customer addresses, or sensitive payloads without sound justification and policy.

### Designing Low-Noise Alerts

- Alert by **severity and age**, not raw counts alone.
- Distinguish freshly created publications, actively running tasks, retry-waiting items, and genuinely stuck items.
- Alert on **recovery health**: continuous retries, steadily climbing oldest pending age.
- Link alerts to runbooks and correlation/event IDs for rapid triage.
- For intentionally delayed events, measure against **business deadlines** rather than creation age to avoid false alarms.

## 17. Anti-Patterns When Handling Slow Events

| Mistake | Risk | Right direction |
| --- | --- | --- |
| Immediately resubmitting every incomplete publication | Duplicate work, extra DB/API load | Classify backlog vs. running vs. failed; conditional recovery |
| Re-invoking `PlaceOrder` to re-emit the event | Can create a new order or different event | Resubmit the target publication or idempotent workflow |
| Simply adding threads when handlers hit DB locks | Worse DB contention, no speedup | Find the real bottleneck resource |
| Using `Thread.sleep(...)` to delay business events | Ties up workers, lost on restart | Durable scheduled jobs/queues |
| Assuming `@Async` implies `AFTER_COMMIT` | Handler reads uncommitted data | Use phase-appropriate transactional listeners |
| Claiming async tasks cannot be lost without a registry | Crash window wipes in-memory tasks | Configure durable store/recovery |
| Swallowing exceptions and returning success | Registry may falsely mark completed | Propagate errors, use controlled retries |
| Minting a new `eventId` per retry | Breaks dedup and tracing | Preserve stable event ID |
| Not guarding against duplicate side effects | Double invoices/emails on replay | Unique keys, inbox, idempotency |
| Dropping all stale events without business checks | Loses mandatory actions / breaks audit | State-aware policy, compensation |
| Always applying events by arrival time | Corrupts state when out of order | Aggregate version / state machine |
| Using one SLA for every listener | Noisy alerts or missed incidents | Per-workload SLOs |
| Reading publisher JPA entities from async workers | Boundary leaks, lazy-loading failures | Public immutable events/DTOs |
| Deleting registry rows to clear pending counts | Destroys recovery capability | State-driven operational runbooks |

## 18. Case Study Exercises

The `shop` app has `orders`, `billing`, `notifications`, and an external analytics service.

**Scenario A — Full queue:** `orders` commits an order at 10:00. `billing` uses an async listener, but the executor queue holds thousands of tasks. By 10:05 the invoice finally begins creation.

**Scenario B — Crash after side effect:** `billing` finishes creating the invoice, then the JVM stops before the registry records completion. After restart, the publication remains incomplete.

**Scenario C — Stale event:** `OrderPlaced(version=1)` arrives late after `OrderCancelled(version=2)` has already been processed.

**Scenario D — Intentional delay:** business requires cancelling an order after 30 minutes if unpaid.

**Scenario E — External delay:** the application event was externalized to a broker, yet the analytics service has not processed it after 20 minutes.

Answer:

1. For A, which metrics distinguish a queue backlog from a slow handler? Should you immediately resubmit all incomplete publications?
2. For B, why is idempotency still needed despite the registry? Which key should guard invoices?
3. For C, should version 1 events always be discarded? When is compensation or a state machine needed?
4. For D, why is `Thread.sleep(30 * 60 * 1000)` in a listener wrong? Who decides when an order is expired?
5. For E, check the Spring application listener or the broker/consumer first? Why?
6. Does a test using `PublishedEvents` prove the invoice is created within SLA?

<details>
<summary>Suggested Solutions</summary>

- **A:** Monitor queue depth, queue wait/start latency, active workers, handler processing duration, and oldest incomplete age. Do not bulk-resubmit while tasks may still sit in the queue, as that increases duplicates and load.
- **B:** The registry may still show incomplete even if side effects committed before a crash. Use appropriate business uniqueness—such as one invoice per `orderId`/invoice type—paired with `eventId` to deduplicate deliveries.
- **C:** There is no single rule for every event. A “new order” email can be skipped if cancelled; accounting flows may require recording or adjusting historical facts. Consumers must use versions and state machines.
- **D:** Sleeping ties up threads and is lost on restart. Persist deadlines durably; a scheduler calls an `orders` use case, and `orders` verifies the order is still unpaid and emits `OrderExpired` after a successful transition.
- **E:** Verify the producer received a broker ACK and the message exists; if present, inspect consumer lag, retries, DLQs, and contracts in the analytics service. Internal publication completion does not mean external consumers have processed it.
- **F:** No. `PublishedEvents` only verifies publication. You need integration tests that commit transactions, await handlers with timeouts, and verify side effects, registry state, and business deadlines.

</details>

## 19. Summary

- A “delayed event” may be **awaiting commit**, **awaiting an executor**, a **slow handler**, **awaiting retry/recovery**, or an **intentional delay**. Never apply one label to different causes.
- In Spring Modulith, distinguish **event published**, **transaction committed**, **listener started**, **listener completed**, and **publication marked completed**. Track state **per target listener**.
- `@ApplicationModuleListener` provides after-commit, async, separate-transaction execution, yet **does not guarantee crash recovery on its own** without suitable publication persistence and recovery.
- The Event Publication Registry tracks incomplete publications; **incomplete does not always mean failed**, and resubmission must be conditional to avoid load spikes and duplicates.
- A delayed event can become a **stale event**. Protect business state with aggregate versions, state machines, snapshots, and overdue-handling policies.
- Retries, recovery, and broker redeliveries can all deliver duplicates; consumers need idempotency, business uniqueness constraints, and side-effect observability.
- For business-required delays, use **durable deadlines/schedulers/workflows**, not sleep calls or treating the registry as a timer.
- Measure latency, backlogs, completions, and business impact; test with real transactions, barriers/controlled executors, crash/restarts, and resubmissions.

**Official References:**

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Application Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
