# Distinguishing Published Events from Processed Events

## 1. The Problem: A Single Log Line Does Not Prove Business Execution

In the **Asynchronous Events** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, we use Spring Modulith to observe interactions between application modules in a Spring Boot application. The module graph shows architectural boundaries, while events, metrics, tracing, and context propagation help verify those interactions **at runtime**.

Suppose the `orders` module confirms an order and emits an `OrderConfirmed` event. The `notifications` module listens to enqueue an email job; the `inventory` module listens to reserve stock. The API returns `200 OK` and logs show:

~~~text
11:00:00.100 [http-nio-8080-exec-1] INFO Order confirmed: ORD-42
11:00:00.102 [http-nio-8080-exec-1] INFO Published OrderConfirmed: ORD-42
~~~

We **cannot yet conclude** that the email was sent, stock was reserved, or even that listeners were invoked. With asynchronous execution, the HTTP request can finish while listeners are still queued, running, or failing.

**Core principle:**

> **Published** describes the act of emitting a message inside the application; **processed** describes a specific listener handling that message. They differ in timing, responsible components, and verification evidence.

By the end of this lesson, you will be able to:
- Distinguish `publishEvent(...)`, a publication persisted in the registry, listener execution start, listener completion, and actual business outcome.
- Explain the roles of transactions, `@TransactionalEventListener`, `@Async`, and `@ApplicationModuleListener`.
- Use the Event Publication Registry to find pending events, handle failures, and resubmit; understand differences between Spring Modulith 1.x and 2.x.
- Distinguish `module.events.published` from processing-success metrics; use logs, Actuator, traces, and tests properly.
- Design idempotent handlers that tolerate redelivery after failures.

## 2. Five Milestones of an Event: Do Not Collapse Them into One

Name each milestone accurately:

| Milestone | What Happened | What **Cannot** Yet Be Inferred |
| --- | --- | --- |
| **1. Publish invoked** | Code calls `ApplicationEventPublisher.publishEvent(event)`. | That the transaction will commit; that any listener cares; that processing succeeded. |
| **2. Publication recorded** | With Event Publication Registry configured, a record is persisted for each matching transactional listener inside the originating transaction. | That the listener has started or finished. |
| **3. Listener received and started** | Dispatcher/async executor hands the event to a listener; handler code begins running. | That no error is thrown, the listener's transaction committed, or external side effects completed. |
| **4. Listener completed** | The listener returns normally; the registry records completion per configuration. | That an external system has definitely completed work that may continue asynchronously after the call. |
| **5. Business outcome confirmed** | Evidence such as a committed stock reservation row, an accepted email job, or final confirmation from an external service. | That every other subscriber also finished; or that the event ran only once. |

**Note on "publish":** this is Spring's operation name. If logged before the transaction commits, the log only proves *publish was called*; it is not proof that order data and the publication durably committed. Notably, a rolled-back transaction can still leave behind an earlier `publishEvent` log.

**Note on "processed":** always specify **which listener** and **to what level of completion**. An event may succeed in `inventory` while failing in `notifications`. Never rely on a single "event processed" flag shared across all consumers.

### Timeline Diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Orders service
    participant TX as DB transaction
    participant R as Event Publication Registry
    participant A as Async executor
    participant L as Notifications listener
    participant N as Notifications DB

    O->>TX: Update order = CONFIRMED
    O->>O: publishEvent(OrderConfirmed)
    O->>R: Record publication for listener
    Note over TX,R: Same source transaction if registry is configured properly
    TX-->>O: COMMIT
    Note over O,L: Publish + commit does not mean processed
    R-->>A: After commit: dispatch event
    A->>L: Invoke @ApplicationModuleListener
    L->>N: Write mail job (separate transaction)
    N-->>L: COMMIT
    L-->>R: Listener completed
    R->>R: Record completion
    Note over R,N: Mail job saved; does not yet mean email reached inbox
~~~

Failure branches to remember:
- If the source transaction **rolls back**, default `AFTER_COMMIT` transactional listeners do not run and publications recorded in that transaction roll back too.
- If the source transaction **commits** but a listener fails, the order update remains persisted. A failing listener never reverses a committed source transaction.
- If the process dies **after commit but before the listener runs**, without a durable publication registry, in-memory events risk being lost.
- If the process dies **after the listener produces a side effect but before completion is saved**, a retry can duplicate that side effect unless the consumer is idempotent.

## 3. Not Every Spring Event Automatically Runs Asynchronously

Behavior depends on listener registration and event multicaster configuration.

| Listener Type | Typical Timing / Thread | Consequence |
| --- | --- | --- |
| Standard `@EventListener` | Synchronous on the publisher's thread under the default multicaster. | Listener can complete or throw before `publishEvent` returns. No default "background queue." |
| `@TransactionalEventListener` (default `AFTER_COMMIT`) | Triggered when the source transaction commits; **not asynchronous on its own**. | Does not run after rollback; if no transaction is active, skips listener by default (unless `fallbackExecution` is enabled). |
| `@Async` + `@TransactionalEventListener` | Schedules processing onto an executor after commit when `@Async` support is enabled. | Publisher does not wait for listener completion; requires managing executor, errors, and retries. |
| `@ApplicationModuleListener` | Spring Modulith shorthand for an **async** transactional event listener running in a new transaction (`REQUIRES_NEW`). | Suited for cross-module integration, yet still needs the Event Publication Registry for durable tracking/recovery. |

`@ApplicationModuleListener` is semantically equivalent to the combination:

~~~java
@Async
@Transactional(propagation = Propagation.REQUIRES_NEW)
@TransactionalEventListener
void on(OrderConfirmed event) {
    // Processed independently of the source transaction.
}
~~~

In practice, use the concise `@ApplicationModuleListener` annotation to signal clearly that this is an application module integration point.

**Do not confuse two kinds of success:**

1. `publishEvent(...)` returning without error does **not** mean every async listener succeeded.
2. A listener completing cleanly in the framework does **not** mean an external system (email, Kafka consumer, payment gateway) finished its own workflow. Define separate success criteria and evidence for each.

## 4. Spring Modulith Example: Confirming an Order and Creating a Mail Job

Context with two application modules:

~~~text
com.acme.shop
├── orders
│   ├── OrderService.java
│   └── OrderRepository.java
│   └── api
│       └── OrderConfirmed.java
└── notifications
    ├── OrderNotificationListener.java
    └── MailJobRepository.java
~~~

The event lives in the `orders` module's public API so `notifications` can depend on the event type without directly accessing repositories or internal classes of `orders`. The module graph documents this dependency direction; module structure alone **does not guarantee** the listener ran.

### 4.1. Declaring the Event and Publishing in the Source Transaction

~~~java
// com.acme.shop.orders.api.OrderConfirmed
package com.acme.shop.orders.api;

import java.util.UUID;

public record OrderConfirmed(UUID eventId, UUID orderId) {}
~~~

~~~java
// com.acme.shop.orders.OrderService
package com.acme.shop.orders;

import com.acme.shop.orders.api.OrderConfirmed;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.confirm();
        orders.save(order);

        // This is a publish call inside the transaction, not yet the processing outcome.
        events.publishEvent(new OrderConfirmed(UUID.randomUUID(), orderId));
    }
}
~~~

Assume `Order` and `OrderRepository` are existing JPA components in the app. The event carries only required identifiers—never managed JPA entities, connections, or request-scoped objects. After commit, the listener uses `orderId` to reload needed data in its own transaction if required.

**Note:** if `confirm(...)` is called directly from another method in the same bean bypassing the Spring proxy, `@Transactional` may not take effect. Then the assumption "published inside the source transaction" fails. Tests must prove the transaction actually runs.

### 4.2. Listening in Another Module

~~~java
// com.acme.shop.notifications.OrderNotificationListener
package com.acme.shop.notifications;

import com.acme.shop.orders.api.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderNotificationListener {

    private final MailJobRepository jobs;

    public OrderNotificationListener(MailJobRepository jobs) {
        this.jobs = jobs;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        // The repository requires UNIQUE(eventId, consumer) to prevent duplicate jobs.
        // This is an illustrative business API implemented by the application.
        jobs.insertIfAbsent(event.eventId(), "notifications", event.orderId());
    }
}
~~~

`insertIfAbsent(...)` is an **illustrative method**, not a built-in Spring Data method. Implement it using an atomic database operation (such as `INSERT ... ON CONFLICT DO NOTHING` on supported engines) and a unique constraint on `(eventId, consumer)`. Do not merely call `existsBy...` then `save(...)`, because two concurrent executions can both observe "not found."

When `on(...)` returns normally, the corresponding publication can be marked completed. What is guaranteed in this example is that **creating the mail job succeeded inside the listener's transaction**. Actually sending the email is a separate step handled by a `MailJob` worker, which needs its own status tracking such as `QUEUED → SENT/FAILED`.

### 4.3. Minimal Configuration Foundation

For Gradle, illustrating the relevant components (versions managed by a Spring Modulith BOM compatible with your project's Spring Boot version):

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-jdbc'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
~~~

Choosing `spring-modulith-starter-jdbc` here persists publications via JDBC even when domain entities use JPA. You may substitute `spring-modulith-starter-jpa` per deployment needs; just pick a suitable store, configure transactions/serializers, and run the corresponding schema migrations. Adding `spring-modulith-starter-core` alone is **not enough** for a durable event publication log.

Configure an executor for async listeners and ensure `@Async` is enabled per application conventions. Example explicit application configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration
@EnableAsync
class AsyncEventConfiguration {
    // Configure pool bounds, queue capacity, and overload rejection policy in production.
}
~~~

In production systems, configure thread/queue limits, overload rejection policies, and graceful shutdown. If the background executor saturates or shuts down prematurely, you cannot assume every publication will be processed promptly.

## 5. What Does the Event Publication Registry Do?

Spring Modulith integrates an **Event Publication Registry** with Spring's event publishing mechanism. With a suitable persistence starter and transaction, the framework creates **one publication per registered transactional listener** when an event is published. These publications are saved in the same source transaction so incomplete listeners can be identified.

For example, `OrderConfirmed(E-77)` is published with two listeners:

| Consumer | Observed State at a Point in Time | Meaning |
| --- | --- | --- |
| `notifications.on(OrderConfirmed)` | `COMPLETED` | The `notifications` listener finished successfully. |
| `inventory.on(OrderConfirmed)` | `FAILED` / incomplete | The `inventory` listener has not finished; needs recovery or error handling. |

Do not count "one event = one publication" when multiple listeners subscribe. One published event can create multiple registry records.

### 5.1. Lifecycle Starting from Spring Modulith 2.0

Since **Spring Modulith 2.0**, `EventPublication.Status` distinguishes detailed lifecycle states:

~~~mermaid
flowchart TD
    A[PUBLISHED - recorded, awaiting processing] --> B[PROCESSING - listener running]
    B -->|success| C[COMPLETED]
    B -->|throws exception| D[FAILED]
    D -->|resubmit| E[RESUBMITTED]
    E --> B
    D -->|policy stops retries, from 2.2| F[ABANDONED]
~~~

| Status | Accurate Interpretation |
| --- | --- |
| `PUBLISHED` | Publication saved and awaiting/starting dispatch to listener. **Not yet processed.** |
| `PROCESSING` | Listener picked up the attempt; may still be running, hung, or process may have died. |
| `COMPLETED` | Listener invocation succeeded; completion data persisted per configured mode. |
| `FAILED` | Listener threw an exception or publication was marked failed by staleness policy. |
| `RESUBMITTED` | Failed publication re-entered the retry workflow; completion not yet guaranteed. |
| `ABANDONED` | From Modulith **2.2**, publication abandoned per policy after errors; this is distinct from success. |

The **1.x** branch relies primarily on whether a publication has a completion date and on APIs for incomplete publications. Do not mechanically apply newer status enums to 1.x systems. Before writing monitoring SQL or integrating registry APIs, verify your deployed major/minor version and schema.

**Critical rule:** if a listener catches an exception, logs it, and returns normally, the framework may view the listener as successful and mark `COMPLETED`. When required work cannot finish, let the error escape or use an explicit failure-recording mechanism per system design.

### 5.2. When Does the Registry Protect Events?

In a normal scenario:

1. `orders`'s transaction updates the order and writes the publication.
2. The transaction **commits**: both order changes and publications persist.
3. The listener runs after commit in its own transaction.
4. Once the listener succeeds, the registry records completion per configuration.

If the app crashes after step 2 but before step 4, the publication remains available for inspection, recovery, and retry depending on framework/config capabilities. The registry does **not** automatically make every listener "exactly once"; retries can run the listener multiple times.

Without a corresponding registry/persistence store, an in-memory async event can be lost if the process crashes. **Having a "Published" log is never enough to prove an event was persisted durably.**

### 5.3. Resubmission and Choosing a Completion Mode

Illustrative configuration:

~~~yaml
spring:
  modulith:
    events:
      # Default saves completion via UPDATE.
      completion-mode: update

      # Recover outstanding events on restart only when suited to your topology.
      republish-outstanding-events-on-restart: false
~~~

Three common completion modes available since Spring Modulith 1.3:

- `UPDATE` (default): stamps completion time on the publication row; requires housekeeping for old records.
- `DELETE`: deletes the publication upon completion; you cannot query the registry for completed history afterward.
- `ARCHIVE`: moves completed entries to a separate archive store, supporting auditing per storage backend.

For proactive recovery, Spring Modulith offers `IncompleteEventPublications`; from **2.0** onward, `FailedEventPublications` and `ResubmissionOptions` allow filtering/retrying failed publications specifically with batch sizes and minimum age. Especially in multi-instance deployments, **never blindly enable** `republish-outstanding-events-on-restart` on every node: one node may retry while another is still processing. Coordinate ownership, staleness policies, concurrency, and idempotency.

Since 2.0, `spring.modulith.events.staleness.*` properties support marking publications stuck in `PUBLISHED`, `PROCESSING`, or `RESUBMITTED` as `FAILED` after corresponding age thresholds. **Staleness thresholds default to 0**, so the monitor will not automatically mark stale entries failed unless configured. Do not mistake a long-running `PROCESSING` state for "successfully processed."

## 6. Observability: Published Metrics Are Not Processed Metrics

Spring Modulith supports observing module interactions via Micrometer Observation/Tracing; `spring-modulith-starter-insight` adds Actuator and observability integrations with the appropriate dependencies. This provides **runtime** observability complementing static boundary diagrams/module graphs.

### 6.1. What Do Built-In Metrics Measure?

Per the observability documentation, Spring Modulith creates counters:

- `module.events.published`: total event publications emitted across the app (tagged with event type and module).
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: per-event-type counter.

These counters answer **"How many events did the application publish?"**, not **"How many listeners succeeded?"**. Publish counters also do not prove the business transaction committed or that durable publications were saved. One event with multiple consumers makes direct comparison between published and completed counts even more misleading.

Example:

~~~text
module.events.published{module.event.type="OrderConfirmed"} 100
registry notifications completed = 98
registry inventory completed = 94
registry inventory failed = 3
registry inventory processing/pending = 3
~~~

These are illustrative numbers only. Never summarize this as "98/100 events processed" across the whole system: each consumer has its own state, and events may be in flight, retried, or rolled back. When building real dashboards, align time windows, filter by event type/consumer, and account for registry retention/completion mode.

### 6.2. Measuring Processed Milestones Explicitly

To track real outcomes, measure at least:

| Operational Metric | Purpose | Suggested Source |
| --- | --- | --- |
| Total events published by module/type | Event emission rate | `module.events.published` |
| Pending/running/failed publications per listener | Spot backlogs and errors | Event Publication Registry, controlled queries or monitoring APIs |
| Age of incomplete publications | Alert on stalled processing | Registry timestamps vs. current time |
| Processing attempt count, retry count | Detect poison events | Completion attempts / logs and custom metrics |
| Listener success/failure counts | Measure consumer outcomes | Custom counters/timers in listener and error paths |
| Committed/confirmed business effects | Measure real outcomes | `MailJob` table, inventory state, external acknowledgments |

Code idea illustrating recording a **business** metric after the job-creating transaction succeeds rather than incrementing "success" at handler entry. When strict consistency between DB state and metrics matters, treat the DB as the source of truth for `processed` counts; in-memory metrics serve near-real-time monitoring and can diverge on crashes.

~~~java
// Illustrates observation idea; how to obtain observation/transaction events
// depends on the application's actual configuration.
@ApplicationModuleListener
void on(OrderConfirmed event) {
    // 1. Write the job idempotently inside the listener's transaction.
    // 2. On error: throw exception so the registry marks it incomplete.
    // 3. On success: log the event with eventId/consumer.
    jobs.insertIfAbsent(event.eventId(), "notifications", event.orderId());
    log.info("event.listener.succeeded type=OrderConfirmed consumer=notifications eventId={}",
        event.eventId());
}
~~~

A `listener.succeeded` log is a helpful diagnostic signal, yet if logged **before commit** and the transaction later fails, that log is still not final confirmation. Accurate observability combines the registry and committed business data.

### 6.3. Tracing and Context Propagation

A single trace can contain spans for the order-confirmation HTTP request and processing in another application module. Spring Modulith attaches metadata such as `module.name`, `module.method`, and `module.invocation-type` for instrumented interactions. However:

- Async listeners run on different threads; MDC, security context, baggage, and tracing context are **not automatically guaranteed** to cross every executor.
- Check Micrometer Context Propagation / `TaskDecorator` configuration and support levels for your Spring Boot/Modulith versions.
- If propagation fails, the listener can still succeed while appearing in a separate trace or missing correlation context.
- Traces are sampled; a **missing span** in a dashboard does not prove the listener never ran.
- Event identities like `eventId` or `orderId` are ideal for controlled log/trace correlation; avoid putting high-cardinality IDs into Micrometer counter tags.

**Actuator application modules** reflect detected application structure; they help confirm modules and dependency boundaries, but **do not replace** the Event Publication Registry or checking per-listener business state.

## 7. Investigating an Incident: API OK, Yet Email Never Arrived

Suppose a user confirms order `ORD-42`. The API returns success and a `Published OrderConfirmed` log exists, yet 15 minutes later no email has arrived.

Investigate using evidence, not assumptions from a single log line:

1. **Verify the source transaction:** is the order `CONFIRMED` in the DB? If not, check rollbacks, `@Transactional` scope, and transaction errors.
2. **Verify the publication:** does a publication exist for consumer `notifications`? If not, check registry dependencies, Spring bean registration of the listener, annotations, and transaction presence.
3. **Inspect listener state:** `PUBLISHED`/`PROCESSING`/`FAILED` or `COMPLETED`? Check timestamps, completion attempts, and errors.
4. **Inspect listener output:** if `COMPLETED`, does a matching `MailJob` exist in the DB? If not, check skip logic, swallowed exceptions, or premature completion marking.
5. **Inspect email delivery:** if `MailJob` exists, check the job worker, SMTP/provider responses, bounces, and worker retries. Do not blame event publication when the failure sits in the email transport.
6. **Check correlated traces and logs:** search by `eventId`, `orderId`, and consumer name; verify propagation and sampling before concluding a trace is missing.
7. **Controlled recovery:** for failed/incomplete publications, use the appropriate resubmission mechanism; ensure consumer idempotency before retrying.

Illustrative interpretation table:

| Event / Consumer | Registry | MailJob | Reasonable Conclusion |
| --- | --- | --- | --- |
| E1 / notifications | `PUBLISHED` | None | Listener invocation not confirmed; check executor/dispatch. |
| E2 / notifications | `FAILED` | None | Listener failed or went stale; inspect root cause and recover. |
| E3 / notifications | `COMPLETED` | Present, `QUEUED` | Listener succeeded; email delivery step has not completed. |
| E4 / inventory | `COMPLETED` | N/A | Only `inventory` succeeded; do not infer `notifications` succeeded. |
| E5 / notifications | Publication not found | None | Possible rollback, missing registry, ineligible listener, or `DELETE` completion mode after success. Cross-check further. |

## 8. Tolerating Duplicates and Consistency

Event handling is generally designed to tolerate retries. A consumer can produce a side effect and crash before the framework saves completion state. On recovery, the same event is invoked again.

**Failure example:** a listener sends an email directly over SMTP, SMTP accepts it, and the JVM crashes before completion is recorded. Reprocessing can send the email a second time. The registry cannot know SMTP's final state on its own unless the external system supports an acknowledgment/idempotency protocol.

Safeguards:
- Give each event a durable `eventId` and reuse the **same ID** when reprocessing an old publication; never generate a new ID inside the listener.
- Persist consumption markers in a table with a unique key such as `(consumer, eventId)` within the same transaction as internal mutations being guarded.
- For external non-DB effects, use downstream-supported idempotency keys or a transactional outbox/job table to manage external dispatch and record status separately.
- Distinguish transient failures (network timeouts) from permanent errors (invalid data); bound retry attempts, apply backoff, and handle poison events.
- Never assume processing order matches publish order: multiple listeners and async executors run concurrently, and retries reorder deliveries.
- In multi-node clusters, coordinate recovery of outstanding publications to prevent nodes from racing or duplicating work.

**The practical design goal** is at-least-once processing (within what persistence/retry supports) **paired with consumer idempotency**, rather than claiming an annotation alone makes every effect run exactly once.

## 9. Testing Publish and Process Milestones Separately

Do not write a single test like "call confirm and see an event" and claim the entire pipeline is verified. Split tests by what they prove.

### 9.1. Proving the Event Was Published

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents`/`AssertablePublishedEvents` to verify events published within the test scope.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.orders.api.OrderConfirmed;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersEventTest {

    @Autowired OrderService orders;

    @Test
    void publishesOrderConfirmed(PublishedEvents events) {
        // orderId must reference a valid order in the test fixture.
        orders.confirm(orderId);

        assertThat(events.ofType(OrderConfirmed.class)
            .matching(OrderConfirmed::orderId, orderId))
            .hasSize(1);
    }
}
~~~

This snippet illustrates the test API; `orderId`, entities, and fixtures must be created in a real project. **This assertion only proves the event was published during the test.** It does not prove the listener ran, the transaction committed, or side effects occurred.

### 9.2. Proving the Listener Processed Successfully

For a full integration test:
- Run the application with a transaction manager, persistence starter, realistic test DB, and async executor.
- Invoke `orders.confirm(...)` from a transaction that genuinely commits. Avoid wrapping the entire test in a rolling-back transaction that suppresses `AFTER_COMMIT`.
- Wait with a bounded timeout condition (such as Spring Modulith's `Scenario` API or Awaitility), never fixed `Thread.sleep(...)`.
- Assert the DB has exactly **one** `MailJob` for the receiving `eventId` and `consumer`.
- Check publication completion according to the configured completion mode—do not infer failure simply from a missing row under `DELETE` mode.
- Simulate listener failure: source business state stays committed, listener leaves a failed/incomplete publication; recover after clearing the fault.
- Simulate replaying the same event: no duplicate `MailJob` is created.
- Simulate publisher rollback: `AFTER_COMMIT` listener creates no `MailJob`.

| Test | Required Evidence |
| --- | --- |
| Publisher emits event | `PublishedEvents` contains `OrderConfirmed` with expected `orderId`. |
| Publisher rolls back | Order data does not commit; listener produces no side effect. |
| Listener succeeds | Job/effect is committed and publication completes per configuration. |
| Listener throws exception | No false-success side effect; publication remains recoverable. |
| Listener re-invoked | Idempotency constraint prevents duplicate records/effects. |
| Two listeners receive same event | Each publication's status is independent. |
| Process crash / restart | Publication persists durably and recovers per policy. |

### 9.3. Self-Verification Exercise

1. Add logs in `OrderService.confirm` at `publishEvent(...)` and at the start/end of `OrderNotificationListener.on`.
2. Delay the listener by a few seconds; observe the HTTP request finishing and log ordering.
3. Have the listener intentionally throw an exception and inspect publication status; confirm the order remains `CONFIRMED`.
4. Remove the fault and resubmit the publication using the API/config suited to your project version.
5. Resend the same `eventId` and prove the unique constraint prevents creating a duplicate job.
6. Check `module.events.published` and compare with registry state; explain why the two metrics cannot substitute for each other.
7. Use the module graph and Actuator to verify `notifications` depends on `orders`'s event API, then use traces/logs to observe when the listener actually ran.

## 10. Self-Check Questions

1. What does `publishEvent(...)` returning without error allow you to conclude, and what does it not allow you to conclude?
2. Does `@TransactionalEventListener` automatically run on a different thread by default? What is `@Async`'s role?
3. Why can the same `OrderConfirmed` event have one completed publication and one failed publication?
4. If the source transaction rolls back, does an `AFTER_COMMIT` listener run? What value, if any, does a pre-rollback publish log have?
5. In Spring Modulith 2.x, how do `PUBLISHED`, `PROCESSING`, `COMPLETED`, and `FAILED` differ?
6. When completion mode is `DELETE`, does a query returning "no record found" prove the listener hasn't run yet?
7. Why doesn't counting `module.events.published` tell you how many emails were sent?
8. When a process crashes after sending an email but before recording completion, what bug can reprocessing cause, and how do you design against it?
9. Why is a trace missing an async processing span insufficient proof that the event never ran?
10. What different things do a `PublishedEvents`-only test and a `Scenario`/business-postcondition test prove?

## References

- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners, publication registry, lifecycle, recovery, and testing published events.
- [Spring Modulith Reference — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator, module observability, traces, and `module.events.published`.
- [Spring Modulith Reference — Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html): completion modes, restart republication, and staleness.
- [Spring Modulith API — `@ApplicationModuleListener`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html): async transactional event listener with a dedicated transaction.
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): behavior of `@TransactionalEventListener` and transaction phases.
- [Spring Framework Reference — Annotation Support for Async](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Async`, executors, and asynchronous execution.
