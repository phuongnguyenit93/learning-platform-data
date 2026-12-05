# Latency Trade-offs

## 1. Whose latency is being optimized?

When organizing inter-module communication with **Spring Modulith application events**, one of the most important choices is **synchronous** vs. **asynchronous** processing. This decision affects more than a single HTTP request's response time; it shapes end-to-end business workflow completion time, data consistency, resource utilization, and failure recovery.

Consider an ordering system with four modules:

- `orders` records order confirmation.
- `notifications` sends a confirmation email to the customer.
- `reporting` updates a reporting projection.
- `loyalty` awards loyalty points.

When an order is confirmed, `orders` publishes `OrderConfirmed`. If those three auxiliary tasks run via synchronous listeners, the order-confirmation API may have to wait for them. If they run via post-commit asynchronous listeners, the API can return earlier, yet **the email, report, and loyalty points may not have finished when the customer receives the response**.

~~~mermaid
flowchart TB
    subgraph SYNC["Synchronous reactions"]
        R1["Request"] --> O1["Confirm order"]
        O1 --> E1["Send email"]
        E1 --> A1["Update report"]
        A1 --> X1["Response"]
    end
    subgraph ASYNC["Post-commit asynchronous reactions"]
        R2["Request"] --> O2["Confirm order + publish"]
        O2 --> C2["Commit and response"]
        C2 -.-> Q2["Publication / executor"]
        Q2 --> E2["Send email"]
        Q2 --> A2["Update report"]
    end
~~~

To analyze this accurately, measure **two different kinds of latency**:

1. **Response latency:** the time from when the application receives a request until it returns a response. Users perceive this directly.
2. **Event-to-effect latency:** the time from when a business event commits until a listener finishes its side effect, such as sending an email or updating a read model.

**Moving to async often reduces response latency without automatically reducing event-to-effect latency.** Total work still has to be performed, and sometimes increases due to queuing, separate transactions, registry writes, and retry mechanics.

The goal of this lesson in the **Synchronous and Asynchronous** chapter is to balance these two latencies within `SPRING_MODULITH_APPLICATION_EVENTS` while preserving module boundaries, post-commit transactions, and reliable event delivery.

## 2. Decomposing time on the critical path

The **critical path** is the chain of work a request must wait on before it counts as complete under the API contract. With sequential synchronous execution:

\[
T_{\mathrm{response}} \approx T_{\mathrm{validate}} + T_{\mathrm{write}} + T_{\mathrm{syncListeners}} + T_{\mathrm{commit}} + T_{\mathrm{framework}}
\]

When synchronous listeners execute sequentially, `T_syncListeners` can be close to the sum of each listener's duration. If the application configures a custom multicaster or tasks genuinely run in parallel, the critical path depends on the **longest branch the publisher must wait for**, not a naive sum.

With post-commit asynchronous listeners:

\[
T_{\mathrm{response}} \approx T_{\mathrm{validate}} + T_{\mathrm{write}} + T_{\mathrm{publication}} + T_{\mathrm{commit}} + T_{\mathrm{dispatchOverhead}}
\]

\[
T_{\mathrm{effect}} \approx T_{\mathrm{commit}} + T_{\mathrm{queueWait}} + T_{\mathrm{listenerWork}} + T_{\mathrm{retryDelay}}
\]

These expressions only help reason about **time components**. They are not exact measurement formulas for every Spring configuration; post-commit callbacks, publication persistence, load levels, and thread scheduling can cause components to overlap.

Example **hypothetical figures**, not a Spring Modulith benchmark:

| Component | Assumed duration |
| --- | ---: |
| Validation and persisting order status | 45 ms |
| Sending email via external service | 400 ms |
| Updating reporting table | 120 ms |
| Remaining work, including commit/overhead | 25 ms |

If everything sits on a sequential synchronous path, response latency is roughly **590 ms**. If email and reporting move to async listeners, response latency can drop significantly, while still paying publication-recording and commit costs; you cannot claim it becomes exactly **70 ms** without measuring. Email completion may take **longer than 400 ms** if it waits in a queue.

**Rule:** always ask "which steps genuinely must finish before the response?" before moving anything off the critical path.

## 3. Synchronous listeners: simple, yet they can prolong requests

Spring Framework provides `ApplicationEventPublisher` and `@EventListener`. With the default multicaster, standard listeners run **synchronously on the thread calling `publishEvent(...)`**.

~~~java
// notifications module: illustrative synchronous listener.
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class SynchronousConfirmationListener {
    private final MailGateway mailGateway;

    SynchronousConfirmationListener(MailGateway mailGateway) {
        this.mailGateway = mailGateway;
    }

    @EventListener
    void on(OrderConfirmed event) {
        mailGateway.sendOrderConfirmation(event.orderId());
    }
}
~~~

If the mail gateway takes 1 second, the publish call may block for that long. Worse, if the publisher is inside a transaction and the listener calls an external API **before commit**, the email might be sent and then the order transaction rolls back. The system produces an external side effect that the database cannot undo.

Do not ignore the strengths of synchronous execution:

- The caller can receive exceptions immediately; useful when the task genuinely belongs to **request acceptance preconditions**.
- Easy to trace calls and debug a small execution flow.
- Avoids adding internal queues just to perform a fast local check.

However, `@EventListener` is not a good choice merely because it takes "less code" when the listener makes slow HTTP calls, sends emails, runs heavy computation, or performs work that business rules **do not require finishing before the response**.

Note: `@EventListener` can behave differently if you customize `ApplicationEventMulticaster` or attach async mechanisms. Always check your actual configuration rather than assuming every listener is synchronous in all apps.

## 4. After commit does not mean asynchronous

A common misconception is thinking that using `@TransactionalEventListener` ensures the HTTP response will never wait for the listener.

~~~java
import com.example.shop.orders.OrderConfirmed;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class AfterCommitAuditListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderConfirmed event) {
        // Runs after successful commit, yet is not automatically async.
    }
}
~~~

`@TransactionalEventListener` defaults to the `AFTER_COMMIT` phase. Under normal execution, callbacks for this phase may still run **synchronously on the thread completing the transaction**, before the service/transaction interceptor call returns. Therefore a slow listener **can still slow down the response**, even though source data has already committed.

Distinguish two decision axes:

| Axis | Question | Examples |
| --- | --- | --- |
| **Transaction phase** | Does the listener run before or after source commit? | `@EventListener`, `@TransactionalEventListener(AFTER_COMMIT)` |
| **Execution mode** | Must the publisher wait for the listener? | Synchronous vs. execution via an async executor |

**After commit** serves correctness: never react to an uncommitted fact. **Asynchronous** serves wait decoupling: the publisher does not wait for all listener work. These two properties complement each other; neither replaces the other.

Additionally, post-commit execution does not automatically provide a new write transaction. If a post-commit callback needs to write data, understand the transaction context; in Spring Modulith, `@ApplicationModuleListener` provides a suitable combination for independent module processing.

## 5. `@ApplicationModuleListener` and latency trade-offs

Spring Modulith provides `@ApplicationModuleListener` for inter-module communication. This annotation combines **post-commit**, **asynchronous**, and **new transaction** (`REQUIRES_NEW`) semantics.

~~~java
// com/example/shop/notifications/internal/ConfirmationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ConfirmationListener {
    private final NotificationService notifications;

    ConfirmationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        notifications.sendConfirmationOnce(
                event.eventId(), event.orderId());
    }
}
~~~

`NotificationService.sendConfirmationOnce(...)` is an illustrative API; **the annotation does not guarantee exactly-once by itself**. The receiving module must enforce state and idempotency per business rules. Async support, executors, and transaction managers must also be enabled and configured appropriately for the application.

Latency effects:

- After the source commits, the listener can be scheduled on another thread; the API typically does not wait for email sending to complete.
- The user may receive an **order confirmed** response before the email arrives. This is valid behavior when accurately reflected in the API contract.
- The listener may wait on the executor, database locks, or email service; a faster HTTP response **does not prove auxiliary work finished faster**.
- If the listener fails, the committed order-confirmation transaction cannot roll back. The system needs error tracking and a recovery path instead of assuming "the whole operation succeeded."

When multiple listeners subscribe to the same event, each consumer has its own latency and completion state. There is no guarantee that `notifications` runs before `reporting` or `loyalty` merely from class names or declaration order.

## 6. End-to-end example: confirming an order and emailing after commit

### 6.1. Public event contract

`orders` defines an immutable record in its public package:

~~~java
// com/example/shop/orders/OrderConfirmed.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID correlationId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderConfirmed {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
~~~

`eventId` identifies the logical event for tracing processing; `correlationId` links a multi-event business chain. `orderId` is the business key. Never pass `OrderEntity` or internal `OrderRepository` types to another module.

### 6.2. Publisher updates source state and publishes inside a transaction

~~~java
// com/example/shop/orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher publisher,
                        Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId, UUID correlationId) {
        OrderEntity order = orders.findById(orderId).orElseThrow();
        if (order.isConfirmed()) {
            return; // Do not emit another event if state did not change.
        }

        order.confirm(); // Business invariants owned by orders.
        publisher.publishEvent(new OrderConfirmed(
                UUID.randomUUID(), correlationId, orderId,
                Instant.now(clock)));
    }
}
~~~

`OrderEntity`, `OrderRepository`, and `Clock` are assumed configured components. `order.confirm()` must enforce valid state transitions. Systems handling concurrent requests need optimistic locking, unique constraints, or proper synchronization; checking `isConfirmed()` alone does not prevent every race condition.

Because the event is published **inside the source transaction**, an `AFTER_COMMIT` listener will not execute as if the order were confirmed when the transaction rolls back. `publishEvent(...)` remains only a publication call, not proof that commit has already occurred at that instant.

### 6.3. One request flow, two latency clocks

~~~mermaid
sequenceDiagram
    participant U as Client
    participant O as orders
    participant DB as Database
    participant R as Publication Registry
    participant N as notifications
    U->>O: POST /orders/{id}/confirm
    O->>DB: Update state (transaction A)
    O->>R: Register publication (transaction A)
    O->>DB: COMMIT A
    O-->>U: Confirm order committed
    Note over U,O: Response latency ends
    R-->>N: Deliver event after commit
    N->>N: Wait on executor / send email
    N->>DB: Record processing state (transaction B)
    N-->>R: Completion
    Note over R,N: Event-to-effect latency ends
~~~

This diagram is a **logical** representation, not a strict guarantee of ordering between async callbacks and network response flushing. In practice, a listener may start before the client receives response bytes. Durable registry steps occur only when persistence implementation and transactions are properly configured.

If the client needs to know for sure that the email was sent, the order-confirmation API should **return an accurate status** (such as "order confirmed; notification processing") and provide a way to check delivery status, instead of returning a response implying all tasks finished.

## 7. Average latency does not tell the whole story: p95 and p99

Listener latency often exhibits a **long tail** (*tail latency*): most emails send quickly, while a few requests hit slow DNS, database locks, or timeouts. If the listener sits on the HTTP request's critical path, those tail spikes directly degrade **p95/p99 response latency**.

Definitions:

- **p50**: 50% of observations do not exceed this duration (median).
- **p95**: 95% of observations do not exceed this duration; 5% are slower.
- **p99**: 99% of observations do not exceed this duration; 1% are slower.

**Purely hypothetical illustrative numbers**:

| Metric | Synchronous email listener on request | Asynchronous email listener |
| --- | ---: | ---: |
| HTTP response p50 | 220 ms | 65 ms |
| HTTP response p95 | 900 ms | 130 ms |
| HTTP response p99 | 2,300 ms | 250 ms |
| Email completion p95 from commit | Tied to synchronous path | 1,700 ms (includes queue wait) |

This table cannot be cited as a benchmark; it illustrates how **improved HTTP p99** and **worse email completion time** can happen simultaneously. If dashboards only display HTTP p95 without measuring event-to-effect p95, the system can look faster while customers wait longer for emails.

Never compute total p99 by simply summing component p99s: a percentile of a sum of variables does not equal the sum of percentiles, especially when components correlate. Measure the **actual end-to-end processing chain**.

## 8. Queues and executors: latency can simply relocate

Async needs an execution host, such as a Spring `TaskExecutor`. When incoming event rates exceed processing capacity, queue wait times climb. **Async does not create free processing capacity.**

Suppose during a steady load window:

- 40 events/second need notifications.
- The executor has four workers, each averaging eight events/second.
- Effective capacity is roughly 32 events/second, below the arrival rate.

If this persists, the backlog grows by roughly **8 events/second** (simplified example, ignoring retries and variance), continually worsening event-to-effect latency. Increasing queue capacity only postpones exhaustion; **it does not fix a throughput imbalance**.

By **Little's Law** in a stable system:

\[
L = \lambda W
\]

Where `L` is the average number of items in the system, `λ` is the steady-state arrival/completion rate, and `W` is the average residence time. This formula illustrates the link between backlog and latency; **it does not apply as a steady state** while a queue grows without bound.

### Example bounded executor configuration

~~~java
package com.example.shop.config;

import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncExecutionConfig {

    // Illustrative example: bean named "taskExecutor" for default @Async.
    @Bean(name = "taskExecutor")
    public ThreadPoolTaskExecutor taskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("module-events-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        executor.initialize();
        return executor;
    }
}
~~~

Values 4/8/200 are **for learning only**, not recommended production defaults. `AbortPolicy` rejects excess work instead of buffering an unbounded queue. With post-commit listeners, task rejection errors can happen **after the source transaction has committed**. Configure a durable Event Publication Registry and proper recovery path rather than expecting to roll back a committed order.

Before increasing thread counts, measure the real bottleneck:

- **CPU-bound:** more threads can increase context switching without raising throughput.
- **I/O-bound:** appropriate concurrency can improve throughput, bounded by connection pools, rate limits, and downstream services.
- **Database-bound:** an oversized executor can cause lock contention, exhaust connections, and even slow down source-module transactions.

Configure bounded queues, concurrency limits, timeouts, and backpressure. For massive loads or cross-process distribution, an external message broker may fit better than an in-JVM executor—though brokers still require capacity planning, consumer concurrency tuning, and retry strategies.

## 9. Backpressure: what to do when consumers are slow?

When publishers emit events faster than listeners process them, the system needs a **backpressure** policy rather than blindly adding threads or heap.

| Symptom | Possible cause | Mitigation |
| --- | --- | --- |
| Long queue, active threads pinned at max | Consumer cannot keep up | Measure bottleneck, scale capacity appropriately, or throttle emit rate |
| HTTP p99 looks fine while emails lag minutes | Work moved off critical path yet backlog grows | Set separate delivery SLOs, alert on publication age |
| Frequent timeouts from email API | Downstream overloaded or rate-limited | Timeouts, retries with backoff/jitter, concurrency caps |
| DB connection pool exhausted | Listeners hold too many concurrent transactions | Lower concurrency or optimize queries/transactions |
| Executor rejects tasks | Both queue and workers are full | Durable storage/recovery; track rejections; never drop silently |
| Registry backlog spikes after deploy | Failing listener or incompatible schema | Categorize errors, fix code/config, controlled resubmission |

Not every task can be deferred indefinitely. For an "order confirmed" notification, a delay of a few seconds may be fine. For fraud alerts or deadline-bound shipping dispatch, completion latency can be a strict requirement; set explicit time bounds and priority mechanisms accordingly.

**Never move a mandatory step to async just to make the API look fast.** If a request returns "payment succeeded" when payment capture was only enqueued, the response is wrong from a business perspective. Use an explicit state like `PAYMENT_PENDING` or a verified synchronous outcome depending on the model.

## 10. Event Publication Registry: reliability comes with performance cost

With purely in-memory application events, the JVM can terminate **after the order commits yet before the async listener runs**. Latency then ceases to be a few seconds and becomes permanently lost work.

Spring Modulith provides the **Event Publication Registry** to track publications for transactional listeners. When using a durable backend configured with an appropriate transaction (such as JDBC/JPA), the registry can persist publication records within the source transaction and track completion status per listener.

~~~mermaid
flowchart TB
    P["Publish OrderConfirmed"]
    P --> T["Source transaction"]
    T -->|"commit"| D[("Durable publication registry")]
    D --> L["Async listener"]
    L -->|"success"| C["Record completion"]
    L -->|"fail"| F["Incomplete publication"]
    F --> R["Controlled recovery/resubmission"]
    R --> L
~~~

This diagram omits internal callbacks and transactional registry writes. **Not every setup using `@ApplicationModuleListener` automatically includes a durable registry**; select the starter/implementation, schema, transaction manager, and recovery policy suited to your Spring Modulith version.

Latency trade-offs:

- **Benefit:** tasks can be detected and reprocessed if a listener fails or the process stops.
- **Source cost:** writing publications inside the source transaction adds I/O and can slow commits compared to pure in-memory events.
- **Post-commit cost:** recording completion also adds a database operation and potential contention.
- **Retry cost:** reprocessed events add load, risking a backlog spiral if an underlying failure remains unresolved.

Therefore, measure **response latency with the registry enabled**, not merely with an in-memory demo. The registry improves recoverability, yet does not guarantee **exactly-once** delivery for emails, external APIs, or other side effects.

## 11. Retries and idempotency also add latency

A listener calling an email gateway can time out. Handle failures according to error category:

1. **Transient errors:** network timeouts, rate limits; retry with backoff, jitter, and a retry cap.
2. **Permanent data errors:** invalid addresses, undeserializable payloads; retrying endlessly only bloats the backlog.
3. **Uncertain side-effect state:** timeout after sending the request; the recipient may have processed it. Use an idempotency key or reconcile before retrying.

Example:

~~~text
10:00:00  OrderConfirmed(E1) commits
10:00:01  Listener attempts email #1 -> timeout
10:00:06  Listener retries #2 -> timeout
10:00:20  Listener retries #3 -> succeeds

Confirm HTTP response: already finished at source commit
Event-to-effect latency: ~20 seconds, not 1 second
~~~

This is an illustrative timeline. If retries happen inside the listener itself, they tie up a worker while waiting; if scheduled/resubmitted externally, queuing and operational behavior differ. Avoid using `Thread.sleep(...)` inside a listener for long backoff when the system must survive restarts.

Idempotency makes **retries safe**, not necessarily faster:

- `eventId` identifies a logical event and stays constant across redeliveries of the same event.
- `correlationId` links events in a workflow; do not use it as a deduplication key across all events.
- A business key like `(orderId, notificationType)` fits when only one confirmation email should be sent per order.
- If the email was sent yet the process stopped before the registry recorded completion, the listener may be invoked again; prevent duplicate sends in the receiving module or at the external provider.

Choose retry limits and dead-letter/manual review policies based on **maximum tolerable latency**. A task completing "eventually" hours later fails the contract if business SLAs demand 30 seconds.

## 12. Trading latency against consistency

Synchronous and asynchronous execution also differ in **when consumer data reflects the source**.

| Question | Synchronous in transaction / call | Asynchronous after commit |
| --- | --- | --- |
| Does the client wait for secondary work? | Usually yes | Usually no |
| Has the source module committed before the consumer runs? | Not necessarily | Yes, for post-commit listeners |
| Can the consumer read the latest source data immediately? | Depends on transaction and isolation | Source data committed, though it may keep changing |
| Is the consumer's outcome ready when HTTP returns? | Possibly, if sync path awaits success | Not guaranteed |
| Does a consumer failure roll back a committed source? | If in the same transaction, may trigger rollback | No |
| Are separate retries and idempotency needed? | Depends on side effects; often still yes externally | Essential when delivery can repeat |
| Risk of stale read models? | Lower when on the critical path | Yes: eventual consistency |

**Do not treat async as a purely technical optimization.** Moving from synchronous to post-commit processing requires the business contract to state explicitly which states users may observe while consumers have not finished yet.

For example:

- The order-confirmation API returns `CONFIRMED` once the `orders` transaction commits.
- The "Loyalty Points" page may still show the previous balance until `loyalty` processes `OrderConfirmed`.
- The UI can display "updating points" or query synchronous status appropriately instead of pretending all data is instantaneously consistent.

If a mandatory invariant must be verified before responding, **do not put it in an async listener and assume it finished**. Use a synchronous API on the authoritative module, or design a workflow with explicit intermediate states and delayed confirmation.

## 13. Designing SLOs for both response and delivery

A system can meet its response SLO while missing event delivery targets. Define **independent SLOs**, measured on real production paths.

**Hypothetical** SLO examples for an application:

| Target | Example objective | Where measured |
| --- | --- | --- |
| Order confirmation | p95 HTTP response <= 200 ms | Ingress/API metrics |
| Confirmation email | p95 from commit to sent <= 30 seconds | Listener + notification delivery logs |
| Projection update | p99 from commit to read-model update <= 10 seconds | Reporting projection/consumer |
| Incomplete publications | 99.9% processed within defined operational threshold | Registry monitoring |

These figures are a design exercise, **not Spring Modulith defaults**. For applications needing immediate feedback or strict deadlines, other thresholds apply.

To measure accurately, distinguish timestamps:

~~~text
requestReceivedAt
domainEventCreatedAt
sourceCommittedAt
listenerStartedAt
sideEffectCompletedAt
publicationCompletedAt
httpResponseSentAt
~~~

`occurredAt` in an event is usually a business timestamp, not automatically equal to commit timestamp. If you need exact `commit-to-listener` latency, instrument transactions/event publications or your observability stack appropriately; do not treat an approximate timestamp as exact truth.

Useful metrics include:

- HTTP response p50/p95/p99.
- `commit → listener start` delay (queue wait) and `listener start → effect completed` duration.
- Age of oldest incomplete publication; publication counts per listener.
- Pool active count, queue depth, rejected tasks, DB connection pool saturation.
- Retry counts, errors by category, timeouts, and events requiring manual reconciliation.

**Avoid using UUIDs like `eventId`/`correlationId` as metric tags**, as cardinality explodes. Keep those IDs in structured logs/traces; use low-cardinality metric tags such as module name, event name, listener, outcome, and error category.

## 14. Testing the shift from synchronous to asynchronous

Testing only "the publisher called `publishEvent`" proves neither SLOs nor correctness under async execution. Separate test layers.

### 14.1. Publisher unit tests

Verify that order confirmation emits the event only on genuine state transitions and populates valid `orderId`, `eventId`, and `correlationId`. Mock `ApplicationEventPublisher` to capture payloads; this test does not wait on listeners and cannot measure delivery latency.

~~~java
// Pseudocode focused on event emission conditions, not a complete runnable test.
order.whenIsUnconfirmed();
service.confirm(orderId, correlationId);
verify(publisher, times(1))
        .publishEvent(isA(OrderConfirmed.class));

order.whenIsAlreadyConfirmed();
service.confirm(orderId, correlationId);
verifyNoMoreInteractions(publisher);
~~~

### 14.2. Transaction and listener integration tests

With a Spring context and test database, verify:

1. **Source commit:** invoke `OrderService.confirm(...)` via the Spring bean, let the transaction genuinely commit, and await the listener conditionally with a timeout.
2. **Source rollback:** publish inside a transaction and trigger rollback; confirm `AFTER_COMMIT` listeners do not process it as confirmed.
3. **Latency separation:** use a controllably blocking test gateway; verify the API can return after commit before the gateway finishes, rather than using flaky `Thread.sleep` assertions.
4. **One slow consumer:** slow down `notifications` and verify `reporting` is not artificially blocked if truly independent.
5. **Executor saturation:** with explicit pool/queue bounds, verify rejection/backpressure and that publications remain recoverable instead of vanishing silently.
6. **Retries + idempotency:** induce failure after the side effect and redeliver the same event; verify the business effect is not applied twice.
7. **Compatibility:** events persisted in the registry before a deployment still deserialize and process after contract changes.

**Note:** `@Transactional` test methods roll back by default at the end, which can prevent `AFTER_COMMIT` listeners from ever executing. Structure tests so the source transaction genuinely commits; await async listeners with conditional polling/assertions and timeouts.

### 14.3. Performance and load testing

A benchmark scenario needs at least two metrics:

- **HTTP latency** of order confirmation.
- **Event-to-effect latency** of email/reporting/loyalty.

Ramp load gradually to reveal executor/connection-pool saturation points; run long enough for backlogs to surface; compare under identical database and registry configurations. Never run one low-load test and conclude async is "X times faster."

Test **failure modes** too: slow email gateways, dropped connections, app restarts, large pending publication backlogs, and resubmission after recovery. Tail latency under failure often matters far more than a few milliseconds saved under ideal conditions.

## 15. Matrix for choosing synchronous vs. asynchronous

| Task | Usually suitable approach | Reason |
| --- | --- | --- |
| Permission/precondition checks before confirming order | Synchronous API with explicit outcome | Cannot report success while precondition is unknown |
| Send confirmation email after order commits | Post-commit async `@ApplicationModuleListener` | Emails should not block requests and need retries/idempotency |
| Update daily read reports | Event + async projection | Tolerates delayed updates to optimize read paths |
| Update an invariant needing immediate consistency | Synchronous API/transaction or redesign aggregate | Async does not guarantee immediate consistency |
| Charge via payment gateway | Stateful business workflow with idempotency and clear outcomes | Never assume enqueuing equals payment captured |
| Compliance audit required before response | Durable write designed consistently with transaction | Do not hide mandatory checks in unconstrained async side effects |
| Long background work tolerant of high delay | Async/queue/broker + recovery | Separates latency from HTTP, provided capacity and observability exist |

No single annotation fits every situation. Sound decisions rest on **business invariants, API contracts, load profiles, user expectations, and error-handling capability**.

## 16. Hands-on exercise: optimizing HTTP p95 without losing emails

Suppose an application currently does:

~~~text
orders.confirm()
  -> update orders
  -> publish OrderConfirmed
  -> @EventListener sends email synchronously via gateway
  -> @EventListener updates reporting table
  -> return HTTP 200
~~~

The email gateway occasionally takes over two seconds; users complain that order confirmation feels slow. Redesign it:

1. Draw the critical path before and after moving email/reporting to `@ApplicationModuleListener`. Pinpoint which latencies improve and which may increase.
2. Keep the publisher updating the order and publishing the event **inside the transaction**; consumers process only after commit.
3. Configure an executor with a bounded queue and a rejection policy; describe how to detect saturation.
4. Enable an appropriate durable Event Publication Registry and design recovery when the JVM stops after commit.
5. Add idempotency for notifications keyed by `(orderId, notificationType)` or an equivalent business key; test redelivery of the same event.
6. Set one SLO for HTTP response and another for email completion time. Explain which tools and instrumentation points measure p95/p99.
7. Simulate traffic where event arrival exceeds listener throughput. Describe what happens to backlog, RAM, the registry, and latency.
8. Write tests for commit/rollback, slow gateway, recovery, rejections, and duplicate suppression. Enforce module boundaries with `ApplicationModules.of(ShopApplication.class).verify()`.

**Self-check questions:**

- Why does `@TransactionalEventListener(AFTER_COMMIT)` not automatically make responses faster?
- Which duration does `@ApplicationModuleListener` reduce, and does it reduce total work?
- If requests return fast while pending publications keep climbing, has the system been optimized toward the right goal?
- Why doesn't a larger queue solve a producer that is consistently faster than its consumers?
- If an email was sent before the registry marked completion, which effect requires idempotency?
- When must a mandatory step stay on the critical path instead of moving to async?

## 17. Conclusion

**Latency trade-offs** between synchronous and asynchronous processing are decisions about **execution paths and business commitment points**, not merely slapping on `@Async` to make HTTP respond faster. Synchronous listeners can prolong transactions and degrade request p95/p99; post-commit asynchronous listeners typically shorten publisher wait times while adding queue waits, background work, separate transactions, projection lag, and error-handling duties.

In Spring Modulith, clearly separate **response latency** from **event-to-effect latency**, measure both under load and failure, keep events as public contracts, and configure a durable Event Publication Registry with retries and idempotency when reliable delivery is required. A good design does not merely make responses feel faster to users; it ensures critical effects **complete on time, are never lost, and remain reconcilable when failures happen**.

**Official references:**

- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
