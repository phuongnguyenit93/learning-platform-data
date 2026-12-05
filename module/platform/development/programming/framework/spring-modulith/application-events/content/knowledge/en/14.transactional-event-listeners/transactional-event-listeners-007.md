# fallbackExecution

> **Chapter:** Transactional listener  
> **Module:** `SPRING_MODULITH_APPLICATION_EVENTS` — communicating between Spring Modulith modules via application events to reduce coupling and protect business boundaries; practicing publishers, listeners, post-commit processing, Event Publication Registry, retries, testing, and observing reliable event delivery.

## 1. The problem: same event, two ways of publishing

Suppose the **Orders** module publishes `OrderConfirmed` when an order transitions to confirmed. The **Billing** module uses `@TransactionalEventListener` to create an invoice **after the Orders transaction commits**.

In the standard HTTP flow, `OrderService.confirm()` has `@Transactional`, so the listener runs after commit as expected. However, a batch job, an admin command, a test, or a piece of code calling `ApplicationEventPublisher` **outside a transaction** can publish the same event type.

What happens to the listener?

```java
@TransactionalEventListener
public void on(OrderConfirmed event) {
    invoices.createFor(event.orderId());
}
```

By default, **the listener is not invoked** if the event is published without an eligible transaction. This is intentional: Spring cannot uphold `AFTER_COMMIT` semantics when there is no transaction to commit.

Spring Framework lets you alter this behavior with the attribute:

```java
@TransactionalEventListener(fallbackExecution = true)
public void on(OrderConfirmed event) {
    invoices.createFor(event.orderId());
}
```

When no eligible transaction exists, the listener above **still executes via the fallback path** instead of being skipped. However, **fallback is not a fake commit, does not open a transaction automatically, and does not provide the reliability of the Event Publication Registry**.

The goal of this lesson is to understand when to enable or avoid `fallbackExecution` in a Spring Modulith application, how to protect cross-module communication, and how to test both execution paths properly.

## 2. What is `fallbackExecution`?

`fallbackExecution` is a boolean attribute on `org.springframework.transaction.event.TransactionalEventListener`:

```java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT,
        fallbackExecution = false
)
public void on(OrderConfirmed event) {
    // ...
}
```

The default value is **`false`**. Meaning:

- **When an active, Spring-recognized transaction exists:** the listener is bound to the declared `TransactionPhase`.
- **When no eligible transaction exists:** if `false`, the listener **skips the event**; if `true`, the listener **executes via the fallback path**.
- `fallbackExecution` does not control whether another thread is used, does not turn the event into a message-broker event, and does not make processing "exactly once."

```mermaid
flowchart TD
    P["publishEvent(event)"] --> T{"Eligible\ntransaction?"}
    T -->|"Yes"| R["Register callback\nfor TransactionPhase"]
    R --> O{"Does transaction reach\nselected phase?"}
    O -->|"Yes"| H["Invoke listener at phase"]
    O -->|"No"| S["Do not invoke for that phase"]
    T -->|"No"| F{"fallbackExecution?"}
    F -->|"false (default)"| I["Skip event"]
    F -->|"true"| E["Execute fallback\nwithout waiting for commit phase"]
```

**Sentence to remember:** `fallbackExecution = true` means *"still execute if there is no transaction,"* **not** *"always execute after commit."*

## 3. Behavior matrix by transaction and phase

`@TransactionalEventListener` supports four phases: `BEFORE_COMMIT`, `AFTER_COMMIT` (default), `AFTER_ROLLBACK`, and `AFTER_COMPLETION`.

| Publish context | Declared phase | `fallbackExecution = false` | `fallbackExecution = true` |
|---|---|---|---|
| Transaction present, commits | `BEFORE_COMMIT` | Invoked before commit | Same as left |
| Transaction present, commits | `AFTER_COMMIT` | Invoked after commit | Same as left |
| Transaction present, rolls back | `AFTER_COMMIT` | Not invoked | Not invoked |
| Transaction present, rolls back | `AFTER_ROLLBACK` | Invoked after rollback | Same as left |
| Transaction present, commits or rolls back | `AFTER_COMPLETION` | Invoked when transaction ends | Same as left |
| **No transaction** | **Any phase** | **Skipped** | **Invoked via fallback path; no real phase to wait on** |

Two particularly easy-to-miss consequences:

1. `fallbackExecution = true` **does not cause an `AFTER_COMMIT` listener to run when the source transaction rolls back**. When a transaction actually exists, Spring still honors the phase.
2. `fallbackExecution = true` on an `AFTER_ROLLBACK` listener **can also cause the listener to run when there is no transaction**, even though no actual rollback occurred. The phase name then no longer describes a transaction event that happened.

Therefore, enable fallback only when **the exact same behavior is valid both with and without a transaction**. If the listener acts on a fact valid only after a commit, allowing fallback can break the business contract.

### 3.1. Quick "when to" table

| Question | If the answer is "yes" |
|---|---|
| Should the listener process only when source data has committed? | Keep `fallbackExecution = false`; enforce that the publisher has a transaction |
| Can the event be published in a non-transactional task and still be valid? | Consider `true` after evaluating side effects |
| Must the listener write to DB even when published outside a transaction? | Add a **new** transaction in the consumer; fallback does not open one |
| Want to prevent losing events across crash/retry? | Design persistent publications/outbox and idempotency; do not treat fallback as a solution |
| Is the publisher "sometimes lacking a transaction" due to misconfiguration? | Fix the transaction boundary instead of enabling fallback to hide the bug |

## 4. Small example: skipping non-transactional events by default

Illustrative event:

```java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

A listener that runs only after commit:

```java
package com.acme.shop.billing.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderConfirmedListener {

    private final InvoiceService invoices;

    OrderConfirmedListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    // Equivalent to phase = AFTER_COMMIT, fallbackExecution = false.
    @TransactionalEventListener
    public void on(OrderConfirmed event) {
        invoices.issueFor(event.orderId());
    }
}
```

When the publisher calls inside a transaction:

```java
@Transactional
public void confirm(UUID orderId) {
    orderRepository.confirm(orderId);
    publisher.publishEvent(new OrderConfirmed(
            UUID.randomUUID(), orderId, clock.instant()
    ));
}
```

If the transaction commits, Spring invokes the listener after commit. If the transaction rolls back, the `AFTER_COMMIT` listener does not run.

Conversely:

```java
public void publishWithoutTransaction(UUID orderId) {
    publisher.publishEvent(new OrderConfirmed(
            UUID.randomUUID(), orderId, clock.instant()
    ));
}
```

Assuming this method genuinely runs **outside any transaction**, the default listener **is not invoked**. No mandatory exception reports that a transactional listener was skipped; hence configuration bugs can manifest as **missing reactions**.

**Do not misinterpret:** `publishEvent` returned normally, yet calling the publisher does not prove that every kind of listener processed the event.

## 5. What does enabling `fallbackExecution = true` change?

Update the listener's annotation:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT,
        fallbackExecution = true
)
public void on(OrderConfirmed event) {
    invoices.issueFor(event.orderId());
}
```

Behavior splits into two branches:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant TX as Source transaction
    participant L as Transactional listener
    alt Published inside transaction
        P->>TX: Update data + publish
        TX-->>P: Commit succeeds
        TX-->>L: on(event) at AFTER_COMMIT
    else Published outside transaction
        P->>L: on(event) via fallback
        Note over P,L: No source commit to wait on
    end
```

With the default multicaster and **no `@Async`**, the fallback path typically executes **inline on the publish path**. On the transactional branch, listener invocation is registered and executed at the chosen phase. With async configuration or a custom multicaster, verify the actual dispatch mechanism; `fallbackExecution` itself **does not** configure threads or executors.

### 5.1. What does not change?

Enabling fallback **does not**:

- Create a new transaction for the listener.
- Turn `publishEvent` into a durable or outbox operation.
- Make the method asynchronous.
- Guarantee the listener always receives the event **after commit** when the publisher actually had no transaction.
- Guarantee replay capability if the application crashes.
- Replace checking whether the source business flow actually made a valid state transition.

If the listener method calls a repository, depending on repository/service configuration, lower-level transactions may exist. That **does not mean** fallback provided a transaction spanning the whole handling flow. Design the consumer's transaction explicitly.

## 6. Valid use cases for fallback

Not every event in a system must be published inside a DB transaction. Some events are genuinely independent of persistence:

- `CacheWarmupRequested` from a bootstrap task.
- `ConfigurationReloaded` after the application applies in-memory configuration.
- `ReportSnapshotReady` once a job finishes generating a report into an already-durable store.
- Administrative events that must run even when the process opens no DB transaction.

A listener can observe and record lightweight updates in both scenarios:

```java
public record ConfigurationReloaded(
        String configurationKey,
        Instant occurredAt
) {}

@Component
class ConfigurationAuditListener {

    private final AuditSink audit;

    ConfigurationAuditListener(AuditSink audit) {
        this.audit = audit;
    }

    @TransactionalEventListener(fallbackExecution = true)
    public void on(ConfigurationReloaded event) {
        audit.recordReload(
                event.configurationKey(), event.occurredAt()
        );
    }
}
```

The example assumes recording the audit **is meaningful even without a source transaction**, and `AuditSink` has explicit exception, durability, and retry behavior. If the event never needs a transaction phase, a plain `@EventListener` can be **simpler and easier to understand**.

### 6.1. Using fallback for mixed entry points

An application might emit the same event from:

1. A workflow inside a DB transaction, requiring `AFTER_COMMIT`.
2. A source with its own commit contract, such as an adapter receiving a **confirmed message** from another system and simply notifying the local module.

When both paths carry **an equivalent business fact**, `fallbackExecution = true` can be useful. However, you must prove both sources share **the same semantics**, data meets required preconditions, and listener side effects are safe. If one side is merely a "request to do" while the other is "completed," **do not** share the same event type.

## 7. When NOT to enable fallback for `OrderConfirmed`

For an order-confirmation event, what is published is a fact decided by Orders. The Billing consumer must not issue an invoice unless the order was validly confirmed.

Suppose `@Transactional` is missing because:

- A method was called from the same bean (self-invocation), bypassing Spring's transactional proxy.
- The method resides in a class not managed or proxied by Spring.
- A batch flow calls a helper that does not open a source transaction.
- `Propagation.NOT_SUPPORTED` temporarily suspended the transaction.
- The publisher is called from a callback, thread, or another system lacking the transaction context the author implicitly expected.

If you enable fallback just to "make the listener run," the system may issue an invoice **before the source invariant commits or even before it is ever persisted**.

**Right approach:**

1. Clarify which transaction confirms the order.
2. Open the transaction on the appropriate application service.
3. Publish `OrderConfirmed` only on a valid state transition.
4. Use an `AFTER_COMMIT` listener with `fallbackExecution = false` for reactions requiring committed state.
5. Test HTTP, job, retry, and internal call paths so no publish site accidentally escapes a transaction.

### 7.1. Checking transaction presence when the contract is mandatory

In an imperative application using `PlatformTransactionManager`, you can place a guard at the publish site:

```java
import org.springframework.transaction.support.TransactionSynchronizationManager;

private void publishConfirmed(OrderConfirmed event) {
    if (!TransactionSynchronizationManager
            .isActualTransactionActive()) {
        throw new IllegalStateException(
                "OrderConfirmed must be published inside a transaction"
        );
    }
    publisher.publishEvent(event);
}
```

This guard is a **diagnostic/contract-enforcement** option in a thread-bound transaction environment. It does not by itself prove commit will succeed or that the right transaction manager/datasource is active. For reactive transactions using Reactor context, do not rely on this thread-local guard as the sole source of truth.

Keeping `fallbackExecution = false` and actively **failing fast** at the publisher is usually safer than quietly opening fallback for an event meaningful only after commit.

## 8. `fallbackExecution` does not create a transaction for the consumer

Another trap: a listener receives an event via fallback, updates multiple tables, and the author assumes that because `@TransactionalEventListener` is present, all updates share one transaction.

`@TransactionalEventListener` selects **execution timing based on the source transaction**; it is not equivalent to `@Transactional`.

### 8.1. Persisting data in a new transaction

If the same listener genuinely must support both transactional and non-transactional sources, delegate the work to **another Spring service** with explicit propagation:

```java
package com.acme.shop.billing.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderConfirmedListener {

    private final InvoiceService invoices;

    OrderConfirmedListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @TransactionalEventListener(fallbackExecution = true)
    public void on(OrderConfirmed event) {
        invoices.issueIfAbsent(
                event.orderId(), event.eventId()
        );
    }
}
```

Service responsible for DB writes:

```java
package com.acme.shop.billing.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InvoiceService {

    private final InvoiceRepository invoices;

    public InvoiceService(InvoiceRepository invoices) {
        this.invoices = invoices;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void issueIfAbsent(UUID orderId, UUID eventId) {
        if (invoices.existsByOrderId(orderId)) {
            return;
        }
        invoices.save(Invoice.forOrder(orderId, eventId));
    }
}
```

Putting the transaction on a separate bean ensures the call passes through Spring's proxy under standard AOP. `REQUIRES_NEW` opens an independent transaction for Billing's work, avoiding mistaking a source transaction resource still bound to the thread right after commit for a new committable transaction.

**Do not treat this code as a reason to enable fallback by default for `OrderConfirmed`.** It only demonstrates that if there **already is a valid business reason** to support non-transactional paths, the consumer still must manage its own transaction. For Orders truly requiring prior commit, keep fallback false.

### 8.2. Deduplication is more than calling `existsByOrderId`

When a publication is reprocessed, Billing can receive the same event multiple times. In the "at most one invoice per order" example, enforce a **unique constraint on `invoice.order_id`** and handle concurrency conflicts properly. Two workers can simultaneously see no invoice exists before either inserts.

`eventId` is the identity of one event instance; `orderId` is the proper business key for the invariant above. If an order can have multiple invoices, redesign the key. `fallbackExecution` provides **zero idempotency**.

## 9. Differences from `@EventListener` and `@ApplicationModuleListener`

| Annotation | When published inside transaction | When published outside transaction | Async by default? |
|---|---|---|---|
| `@EventListener` | Usually runs immediately on publish, before commit | Still runs | No |
| `@TransactionalEventListener` | Per `phase`, default `AFTER_COMMIT` | **Skipped** | No |
| `@TransactionalEventListener(fallbackExecution = true)` | Per `phase` | **Runs fallback, no source commit** | No |
| `@Async @EventListener` | Task may run before commit | Async task scheduled | Yes, when async is enabled/configured |
| `@ApplicationModuleListener` | After commit, async, and new transaction | Follows default transactional listener semantics; do not assume fallback handling | Yes |

### 9.1. `@ApplicationModuleListener` in Spring Modulith

Spring Modulith provides `@ApplicationModuleListener` as a shortcut for the pattern:

```java
@Async
@Transactional(propagation = Propagation.REQUIRES_NEW)
@TransactionalEventListener
public void on(OrderConfirmed event) {
    // ...
}
```

It fits **post-commit cross-module communication** with its own listener transaction. This annotation should not be used as a way to "automatically run even when the publisher has no transaction." Use an explicit source transaction for domain events requiring committed state.

If business logic must support both transactional and non-transactional events, design a separate listener with `@TransactionalEventListener(fallbackExecution = true)` and explicit propagation, or split **event types/entry points** for the two sources with different semantics. Do not assume `@ApplicationModuleListener` automatically customizes fallback via an attribute absent from your version's API.

### 9.2. Do not confuse fallback with asynchronous dispatch

`@Async` changes thread/invocation mechanics. `fallbackExecution` changes **whether the listener executes when a source transaction is missing**.

```java
@Async
@TransactionalEventListener(fallbackExecution = true)
public void on(SomeEvent event) {
    // When source transaction is missing: still receives event via fallback
    // and async work must be configured/tested separately.
}
```

In an async setup, never assume the listener runs on the same thread, shares a transaction, or preserves the publisher's MDC/trace context. Rejected or failed tasks still need error handling and observability. `fallbackExecution` has no responsibility for recovering async tasks.

## 10. When the publisher has no transaction: find the cause before enabling fallback

Absence of a transaction **can be intentional** or **an architectural bug**. Distinguish the two groups:

| Context | Intentionally non-transactional? | Handling |
|---|---|---|
| Purely in-memory startup event | Possibly | `@EventListener` or fallback depending on semantics |
| Batch command missing transaction despite atomic DB writes | Usually no | Wrap command in an explicit transactional service |
| Self-invocation of a `@Transactional` method | No | Call through proper bean/proxy, reorganize service |
| `@Transactional(propagation = NOT_SUPPORTED)` method | Intentionally suspended | Do not emit "committed" events without committed state |
| Async listener/worker not opening its own transaction | Design-dependent | Choose transaction scope per unit of work explicitly |
| Domain event for database state change | Usually needs source transaction | Keep fallback false and test |
| Notification independent of DB | Possibly | Use regular event or fallback after review |

### 10.1. Spring proxy and self-invocation

Common mistake:

```java
@Service
class OrderJob {

    public void run(UUID orderId) {
        confirmTransactional(orderId); // Calls this: may bypass proxy.
    }

    @Transactional
    public void confirmTransactional(UUID orderId) {
        // Modifies DB, publishes event...
    }
}
```

Under standard AOP proxy transaction management, an internal call on the same object **bypasses the proxy**, so `@Transactional` may not take effect. Enabling fallback makes the listener run, yet **does not fix Orders' missing transaction bug**.

The solution is moving the unit of work to another Spring-managed service bean, calling properly through a proxy, or explicitly using `TransactionTemplate`/appropriate transaction APIs. Tests must verify **actual commit/rollback**, not merely that an event was emitted.

## 11. Reactive transactions and what "no transaction seen" means

In imperative applications using `PlatformTransactionManager`, a transaction is typically bound to the current thread. With **reactive transactions**, however, the transaction context resides in the **Reactor Context**, not `ThreadLocal`.

Since Spring Framework 6.1, `@TransactionalEventListener` can work with both thread-bound and reactive transactions. On the reactive path, events must propagate the **transaction context** in a framework-supported way, such as using `TransactionalEventPublisher` to attach context to the event source.

```text
Imperative:
  Transaction context -> current thread -> Spring listener recognizes phase

Reactive:
  Transaction context -> Reactor Context
  Event publication must carry the proper transaction context
```

If a reactive event fails to carry proper transaction context, the listener not seeing a transaction **does not prove the publisher actually lacked a transaction**. Turning on `fallbackExecution = true` just to "make it run" can defeat the phase guarantee the system requires.

**Scope of examples in this lesson:** Java snippets using `@Transactional` and `TransactionTemplate` below describe **imperative applications**. With R2DBC/reactive, consult the corresponding Spring documentation and test transaction context propagation; do not use thread-local `TransactionSynchronizationManager.isActualTransactionActive()` to diagnose entire reactive flows.

## 12. `fallbackExecution` does not replace the Event Publication Registry

In Spring Modulith, the **Event Publication Registry** records publications for eligible transactional event listeners so the application can track and reprocess failures when a **persistent publication store** is properly configured.

With a transactional event source:

```mermaid
flowchart TD
    O["Orders: update and publish\nin source transaction"] --> P["Persist publication for matching listener\nin source transaction"]
    P --> C{"Commit?"}
    C -->|"Rollback"| X["Roll back state and publication"]
    C -->|"Success"| L["AFTER_COMMIT listener"]
    L --> S{"Processing succeeds?"}
    S -->|"Yes"| D["Publication completes"]
    S -->|"No"| U["Publication remains failed/incomplete"]
    U --> R["Recover/resubmit per policy"]
    R --> L
```

This path relies on the **source transaction** and an appropriate store so processing intent is recorded durably. When you enable fallback and publish **without a source transaction**, you cannot assume a publication was persisted **atomically** with the source business operation, nor that the fallback path is stored/recovered identically by the registry.

Therefore:

- Do not use `fallbackExecution = true` as a substitute for opening a transaction for DB-writing business logic.
- Do not claim non-transactional events are definitely tracked and safely resubmitted by the registry with the same guarantees.
- Specifically verify listener participation with the registry, persistent store, transaction boundaries, serializer, publication completion, and retry policy of your Spring Modulith version.
- If durability is required even without a source transaction, design an explicit transaction persisting an **outbox/publication** or a durable messaging mechanism with tested semantics.

### 12.1. Differences between fallback and retries

| Mechanism | Question answered | Not guaranteed |
|---|---|---|
| `fallbackExecution` | If an event has no transaction, is the listener invoked? | Durability, retries, commit, idempotency |
| `TransactionPhase.AFTER_COMMIT` | When source transaction commits, in which phase is the listener called? | Crash durability from annotation alone |
| `@Async` | Does the listener run off the caller thread? | Waiting for commit, durable queue |
| Event Publication Registry | Has the publication for a matching listener completed or is it still pending? | End-to-end exactly-once |
| Idempotency key / unique constraint | Does reprocessing create duplicate side effects? | Every publication definitely delivered |

These are **distinct axes of responsibility**. A reliable system must select and combine them according to actual requirements rather than expecting one annotation to solve everything.

## 13. Common issues and observability

### 13.1. Listener doesn't run yet publisher reports no error

If the publisher emits outside a transaction and `fallbackExecution = false`, the listener skips the event. When no invoice appears:

1. Confirm the event was emitted with the expected type.
2. Verify **whether an actual source transaction existed** at publish time.
3. Verify the listener bean is component-scanned and the method is registered properly.
4. Check `phase`, `fallbackExecution`, and whether the transaction committed or rolled back.
5. Check async/executor configuration and the Event Publication Registry if present.

Do not conclude "Spring lost the event" before verifying all the conditions above.

### 13.2. Reactions firing too early after enabling fallback

If a listener uses fallback to read order state, yet the publisher emits while a business step **has not committed**, the handler may read stale data, missing data, or even act on a fact that never persisted. This is not an `AFTER_COMMIT` bug: **there was no source commit** for the listener to wait on.

### 13.3. Structured logs for investigation

Example project-defined log schema:

```json
{
  "eventType": "OrderConfirmed",
  "eventId": "28ce3f0e-0216-4500-bfba-bf10aac1071e",
  "publisher": "OrderService",
  "transactionActiveAtPublish": false,
  "listener": "BillingOrderConfirmedListener",
  "listenerPhase": "AFTER_COMMIT",
  "fallbackEnabled": false,
  "outcome": "SKIPPED_NO_TRANSACTION"
}
```

**This is illustrative observability data, not a log line automatically emitted by Spring when skipping a listener.** To emit `SKIPPED_NO_TRANSACTION`, the application must collect appropriate diagnostics in the publisher/diagnostic layer. Spring does not by default guarantee a separate log entry per skipped listener.

Recommended metrics:

- Publish count with/without an active transaction for critical events.
- Listener invocation and completion counts by event type/consumer.
- Publication backlog, max age, and retry count when using the registry.
- Latency from `occurredAt` to listener completion.
- Executor queue/rejections when processing asynchronously.

Do not put high-cardinality IDs like `eventId`, `orderId`, or `correlationId` into metric labels; they belong in logs/traces. Do not log tokens, excess PII, or entire sensitive payloads.

## 14. Testing default and fallback paths accurately

A unit test calling `listener.on(event)` directly tests none of `@TransactionalEventListener`'s semantics. You must **publish via Spring `ApplicationEventPublisher` inside a real `ApplicationContext`**.

### 14.1. Minimal test matrix

| Test | Publish condition | Default listener | Fallback-enabled listener |
|---|---|---|---|
| A | No transaction | Not invoked | Invoked via fallback |
| B | Transaction commits | Invoked `AFTER_COMMIT` | Invoked `AFTER_COMMIT` |
| C | Transaction rolls back | `AFTER_COMMIT` not invoked | `AFTER_COMMIT` not invoked |
| D | Outer transaction suspended with `NOT_SUPPORTED` | Not invoked in suspended context | Invoked via fallback if truly non-transactional |
| E | Transaction present, phase `AFTER_ROLLBACK` | Runs only on rollback | Same as default; fallback does not alter phase |

Real tests must ensure **an appropriate transaction manager is configured** and that test methods do not inadvertently open/roll back an outer transaction that skews results.

### 14.2. Listener example using counters for observation

Define a test event:

```java
public record ProbeEvent(String id) {}
```

Listener bean:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ProbeListeners {

    private final AtomicInteger defaultCount = new AtomicInteger();
    private final AtomicInteger fallbackCount = new AtomicInteger();

    @TransactionalEventListener
    public void defaultHandler(ProbeEvent event) {
        defaultCount.incrementAndGet();
    }

    @TransactionalEventListener(fallbackExecution = true)
    public void fallbackHandler(ProbeEvent event) {
        fallbackCount.incrementAndGet();
    }

    public int defaultCount() {
        return defaultCount.get();
    }

    public int fallbackCount() {
        return fallbackCount.get();
    }

    public void reset() {
        defaultCount.set(0);
        fallbackCount.set(0);
    }
}
```

The counters are strictly for **behavioral testing**, not representing production storage or idempotency.

### 14.3. Integration test example with `TransactionTemplate`

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class FallbackExecutionTests {

    @Autowired ApplicationEventPublisher events;
    @Autowired PlatformTransactionManager transactionManager;
    @Autowired ProbeListeners probes;

    @BeforeEach
    void resetCounters() {
        probes.reset();
    }

    @Test
    void outsideTransactionOnlyFallbackHandlerRuns() {
        events.publishEvent(new ProbeEvent("without-tx"));

        assertThat(probes.defaultCount()).isZero();
        assertThat(probes.fallbackCount()).isEqualTo(1);
    }

    @Test
    void committedTransactionInvokesBothAfterCommit() {
        new TransactionTemplate(transactionManager)
                .executeWithoutResult(status -> {
                    events.publishEvent(new ProbeEvent("committed"));
                    assertThat(probes.defaultCount()).isZero();
                    assertThat(probes.fallbackCount()).isZero();
                });

        assertThat(probes.defaultCount()).isEqualTo(1);
        assertThat(probes.fallbackCount()).isEqualTo(1);
    }

    @Test
    void rollbackInvokesNeitherAfterCommitListener() {
        assertThrows(IllegalStateException.class, () ->
                new TransactionTemplate(transactionManager)
                        .executeWithoutResult(status -> {
                            events.publishEvent(
                                    new ProbeEvent("rolled-back"));
                            throw new IllegalStateException("rollback");
                        })
        );

        assertThat(probes.defaultCount()).isZero();
        assertThat(probes.fallbackCount()).isZero();
    }
}
```

**Conditions for running the example:** this is an illustrative test suite for an **imperative** application; it requires a `PlatformTransactionManager`, component scanning that finds `ProbeListeners` and `ProbeEvent`, and appropriate JUnit/AssertJ/Spring Test dependencies. Tests must run **without an outer `@Transactional`** and avoid interference from fixtures holding hidden transactions. In applications with multiple transaction managers, inject/qualify **the exact right manager**.

Because the test listeners have **no `@Async`**, expecting `AFTER_COMMIT` callbacks to complete when `TransactionTemplate.executeWithoutResult(...)` returns matches synchronous dispatch. If async is added, replace immediate assertions with polling/`Scenario` and a timeout.

### 14.4. Testing rollback with fallback true is not "fallback after rollback"

A common test error: start a transaction, publish, roll back, and expect `fallbackExecution = true` to invoke an `AFTER_COMMIT` listener because "no commit happened." That is wrong.

**A transaction existed at publish time**, so the listener registered for its phase and `AFTER_COMMIT` will not run on rollback. Fallback is exclusively for **missing an eligible transaction at publish time**, not a backup plan when commit fails.

### 14.5. Testing in `@ApplicationModuleTest` and Spring Modulith

In Spring Modulith, `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario` are useful for verifying:

- Did the publisher emit the expected event type/payload?
- Did the post-commit listener run when the source transaction committed?
- Did a receiving module update its own state properly?
- Did the event publication registry/persistent store recover when the listener failed?

**Do not infer fallback works merely because `PublishedEvents` sees the event:** that proves the event was published, not that a transactional listener was invoked outside a transaction. You need a direct assertion on listener side effects/counters like the tests above.

## 15. `fallbackExecution` and module boundaries

Suppose Orders owns `OrderConfirmed`; Billing consumes that contract without importing Orders' internal services or repositories.

```text
com.acme.shop
├── orders
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderConfirmed.java
│   └── internal
│       ├── OrderService.java
│       └── OrderRepository.java
└── billing
    ├── package-info.java
    └── internal
        └── OrderConfirmedListener.java
```

Expose the event API:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Restrict Billing to use only the `orders::events` contract:

```java
// billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.billing;
```

Architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` helps detect boundary-violating dependencies and cyclic dependencies under the module model. However, it **does not prove the publisher always opens a transaction**, nor does it verify `fallbackExecution` semantics. That is the job of runtime tests.

**Architectural point to uphold:** placing an event in a named interface only allows Billing **to see the contract**; it does not grant Billing authority to assert Orders confirmed the order or to bypass the source transaction.

## 16. Misconceptions likely to cause production bugs

| Misconception | Consequence | Right understanding |
|---|---|---|
| "`fallbackExecution = true` means always after commit" | Listener may process immediately when no transaction exists | Phase applies only when an eligible transaction exists |
| "On rollback, fallback will invoke the listener" | Broken tests and business logic | Rollback of a real transaction still obeys the chosen phase |
| "`@TransactionalEventListener` opens a transaction automatically" | DB updates in listener lack expected transaction | Use `@Transactional(REQUIRES_NEW)` on a handler service if needed |
| "No transaction? Just enable fallback" | Masks self-invocation or transaction manager bugs | Identify why no transaction exists |
| "Fallback makes events durable" | Reactions lost on crash | Use persistent registry/outbox/recovery when required |
| "Enable fallback on all events so none are missed" | Breaks semantics of commit-only events | Enable only when both paths are semantically valid |
| "`@Async` creates AFTER_COMMIT" | Task can run before commit | Async and transaction phase are separate decisions |
| "Registry records every fallback event as inside source TX" | Misunderstands atomicity guarantees | Test specific registry/store/transaction behavior |
| "`@ApplicationModuleListener` automatically falls back" | Non-transactional events missed | Design publisher transaction or separate listener per supported API |
| "`PublishedEvents` seeing event means listener processed it" | False-positive tests | Assert actual side effects and real commit/rollback |
| "Not seeing listener run means it errored" | Misclassified incident | May be intentionally skipped due to missing transaction |
| "Putting `@Transactional` on a method is enough" | Self-invocation prevents transaction from opening | Ensure calls route through appropriate proxy/manager |

## 17. Decision process for enabling fallback

When considering `fallbackExecution = true`, proceed in order:

1. **Define the event:** what fact does it declare? Must it reflect committed data?
2. **Identify all publishers:** HTTP requests, batches, startup hooks, schedulers, other listeners. Which transaction does each entry point have?
3. **Determine the phase:** `AFTER_COMMIT`, `AFTER_ROLLBACK`, or another phase? Without a transaction, does that phase still make sense?
4. **If source commit is required:** keep fallback false and fix the transaction/publisher. Optionally add fail-fast guards and tests.
5. **If both paths are valid:** enable fallback on an appropriate listener and ensure side effects work properly on both paths.
6. **If consumer writes DB:** declare a separate transaction; avoid assuming the listener annotation opens one.
7. **If reliable delivery is required:** configure persistent publication/outbox, recovery, idempotency, and observability—not just annotations.
8. **Write a test matrix:** no transaction, commit, rollback, special propagation, async, retry.
9. **Check module boundaries:** public event contracts are properly placed and leak no internal entities/repositories.
10. **Document:** why fallback is enabled, which entry points may publish non-transactionally, and what counts as success.

A concise statement: **fallback is a decision about listener invocation conditions, not a reliable event-delivery policy**.

## 18. Hands-on exercise: distinguishing "skipped" from "fallback"

**Scenario:** a Spring Boot + Spring Modulith application has Orders and Billing modules. Orders publishes `OrderConfirmed`; Billing must create an invoice **only when the order has committed**. Additionally, the application has `ConfigurationReloaded`, an event meaningful even without a DB transaction.

**Tasks:**

1. Create `OrderConfirmed(eventId, orderId, occurredAt)` in named interface `orders::events`.
2. Make `OrderService.confirm` `@Transactional`, publishing the event after a valid state transition.
3. Create a Billing `@TransactionalEventListener(phase = AFTER_COMMIT)` listener with default fallback false.
4. Publish an `OrderConfirmed` outside a transaction in a test; verify the Billing listener **does not run**.
5. Publish inside a committing transaction; verify the Billing listener runs **after commit**.
6. Publish inside a rolling-back transaction; verify the Billing listener **does not run**.
7. Temporarily enable `fallbackExecution = true` on a separate test listener; compare outcomes across all three cases.
8. Create `ConfigurationReloaded` and a `fallbackExecution = true` listener; prove it works both from non-transactional startup and from a committed transactional source.
9. Use `TransactionTemplate` to drive commit/rollback, avoiding tests wrapped in an outer rolling-back transaction.
10. Induce self-invocation that drops the publisher's transaction; fix it via a separate bean/proxy rather than enabling fallback on `OrderConfirmed`.
11. If Billing writes to DB, move persistence into a service with a new transaction and a proper unique constraint; test retrying the same event.
12. Configure Event Publication Registry/persistent store as required, and test that fallback is not mistaken for a recovery mechanism for non-transactional publications.
13. Log diagnostics showing transaction active at publish time, event type/ID, listener outcome, and publication backlog.
14. Run `ApplicationModules.verify()` to verify Billing depends only on Orders' public contract.

### 18.1. Acceptance criteria

| Criterion | How to verify |
|---|---|
| Properly skipped when transaction missing and fallback false | Integration test publishing outside a transaction |
| Runs properly after commit when transaction present | `TransactionTemplate` commit and assertions |
| Does not run on rollback even with fallback true | Rollback test with `AFTER_COMMIT` listener |
| Non-DB event can validly use fallback | Test `ConfigurationReloaded` |
| Does not mask self-invocation bugs | Transaction boundary / fail-fast tests |
| Consumer writes DB in separate transaction when needed | Billing transaction rollback/commit tests |
| Retries do not create duplicate invoices | Unique constraint and idempotency tests |
| Does not attribute durability guarantees to fallback | Independent registry/outbox/recovery verification |
| No internal package imports across modules | `ApplicationModules.verify()` |
| Skipped listeners can be investigated | Designed diagnostic logs/metrics |

### Self-check questions

1. Does `fallbackExecution` default to `true` or `false`? What happens when publishing without a transaction?
2. Why does `fallbackExecution = true` not mean `AFTER_COMMIT`?
3. Does an event emitted in a transaction that later rolls back trigger an `AFTER_COMMIT(fallbackExecution = true)` listener?
4. Why can an `AFTER_ROLLBACK` listener with fallback true be misleading when published outside a transaction?
5. When is a plain `@EventListener` clearer than `@TransactionalEventListener(fallbackExecution = true)`?
6. Does enabling fallback automatically open a transaction for DB writes inside the handler?
7. Why is `@Transactional` self-invocation something to check before enabling fallback?
8. Which kind of test proves a listener is genuinely skipped when no transaction exists?
9. What are the fundamental differences between fallback, `@Async`, and the Event Publication Registry?
10. Why does publishing reactive events require managing the Reactor transaction context properly?

## 19. Takeaways

`fallbackExecution` is an attribute of `@TransactionalEventListener` that **defaults to `false`**. When publishing **without an eligible transaction**, the listener **does not run** by default; setting `fallbackExecution = true` permits execution via **the fallback path**, **with no source commit to wait on**.

When a real transaction **is present**, Spring still respects `TransactionPhase`: an `AFTER_COMMIT` listener runs only after successful commit, even when fallback is enabled. Therefore, for domain events like `OrderConfirmed` where consumers must react only after source state commits, **keep fallback false and protect the publisher's transaction**.

In Spring Modulith, `fallbackExecution` does not replace `@ApplicationModuleListener`, the Event Publication Registry, consumer transactions, retries, or idempotency. Proper design requires separating **listener invocation conditions, transaction phases, async execution, and publication durability**, then testing **no-transaction, commit, and rollback** paths.

### References

- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `fallbackExecution` semantics, transaction phases, and reactive transaction context.
- [Spring Framework — `TransactionalEventListener` Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html): `phase`, `fallbackExecution`, and invocation conditions.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, Event Publication Registry, publication lifecycle, and resubmission.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module boundaries and named interfaces.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`.
