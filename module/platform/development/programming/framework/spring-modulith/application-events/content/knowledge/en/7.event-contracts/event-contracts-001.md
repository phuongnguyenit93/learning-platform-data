# What Is an Event Contract in Spring Modulith?

## 1. Event Contract: Agreement Between Publisher and Consumer Modules

In Spring Modulith, an **application event** announces that a business fact has just occurred. The publishing module (publisher) publishes the event; the receiving modules (consumers/listeners) decide whether to react. For example, the `orders` module publishes `OrderPlaced` after an order is accepted, while `notifications` and `reporting` send a confirmation and update reports, respectively.

An **event contract** is the set of commitments that the publisher and consumer modules must share to communicate accurately. The contract includes **the event name and meaning, payload structure, publishing timing, module boundaries, processing expectations, error handling, and rules for change over time**.

This is an architectural and business contract, not merely the signature of a Java `record`. Two applications can both compile against `OrderPlaced(UUID orderId)` and still behave incorrectly if one side interprets "order placed" as **request received** while the other interprets it as **order committed and eligible for fulfillment**.

In the `SPRING_MODULITH_APPLICATION_EVENTS` learning module, the event contract is the link connecting core goals: reducing coupling between modules, protecting business boundaries, using publishers/listeners properly, processing after commit, tracking publications with the Event Publication Registry, performing controlled retries, and testing reliable event delivery.

### Visualizing an Event Contract

```mermaid
flowchart LR
    subgraph O["orders Module"]
        S["Place order"]
        C["Public contract: OrderPlaced"]
        S -->|"publish"| C
    end
    subgraph N["notifications Module"]
        L1["Confirmation listener"]
    end
    subgraph R["reporting Module"]
        L2["Report update listener"]
    end
    C -->|"type + semantics + processing conditions"| L1
    C -->|"type + semantics + processing conditions"| L2
```

`orders` does not need to know whether `notifications` uses SMTP or which summary table `reporting` writes to. In return, consumers must understand the exact contract of `OrderPlaced`. **Reducing coupling to implementations does not eliminate coupling to the contract.**

## 2. What Does an Event Contract Commit To?

A practical contract typically includes the following components:

| Component | Question to Answer | Example with `OrderPlaced` |
| --- | --- | --- |
| **Name and owner** | Which module owns the event and may define its meaning? | `orders` owns `OrderPlaced` |
| **Business semantics** | What exactly happened? | The order was accepted according to ordering rules |
| **Publishing condition** | When does the publisher emit it? | After creating a valid order inside the order placement transaction |
| **Payload** | What fields exist, and what are their types, units, and constraints? | `eventId`, `orderId`, amount, currency, timestamp |
| **Processing timing** | May the consumer process before or after commit? | Send email after a successful commit |
| **Delivery and errors** | Can events be delayed, lost, duplicated, or out of order? Who retries? | Listeners may retry; must be idempotent |
| **Compatibility** | How are type, field name, and meaning changes managed? | Preserve the ability to read old publications during upgrades |
| **Boundaries** | Which types may receiving modules depend on? | Public event; entities and repositories remain internal |
| **Operations** | How are successes/failures observed? | Correlate logs and publications by `eventId` |

Not every event needs all metadata in the table to be **embedded in the payload**. For instance, retry strategies, access permissions, maximum expected latency, and event semantics can be documented or configured separately. What matters is that all parties understand the same commitments, and what is **not guaranteed**.

## 3. Distinguishing Events from Commands and API Calls

Events are typically named after **something that has already happened**, whereas commands describe **something the system is asked to do**.

| Message | Type | Design Consequence |
| --- | --- | --- |
| `OrderPlaced` | Event: an order has been placed | Multiple consumers can react independently |
| `PaymentCaptured` | Event: payment has been captured | Listeners must not assume a shared transaction |
| `SendConfirmationEmail` | Command: request to send an email | Has a specific executor and a clear success/failure policy |
| `reserveStock(orderId)` | Synchronous API/command | The caller may need an immediate result to decide whether to accept the order |

If "reserving stock" is a mandatory condition before accepting an order, emitting an event and returning success immediately is **not enough** to enforce that invariant. A synchronous call or a stateful orchestration workflow may be required. Conversely, sending emails or synchronizing a read model after the order commits are side effects that usually fit application events well.

**An event contract establishes a fact.** It does not promise that all listeners have finished before the publisher returns, unless the system explicitly chooses and proves those semantics.

## 4. Event Contract Example in Java

Suppose the business contract is:

> `OrderPlaced` is emitted when the `orders` module records a valid order. Consumers may execute external side effects only after the order placement transaction commits. `amountAtPlacement` is the amount at the time the order was accepted, denominated in `currencyCode`. The event carries a stable ID for correlation and deduplication upon redelivery.

### 4.1. Defining the Event Type in the Public API

Under Spring Modulith's default module detection, the event can be placed in the **base package of the publishing module**:

```java
// File: com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

/**
 * An order has been accepted by the orders module.
 *
 * eventId: Unique ID of this event occurrence, preserved across retries.
 * orderId: Order ID.
 * amountAtPlacement: Amount locked in when the order was placed.
 * currencyCode: ISO 4217 currency code, e.g., "VND".
 * occurredAt: Timestamp when the application created the event, not by default the commit time.
 */
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        BigDecimal amountAtPlacement,
        String currencyCode,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(amountAtPlacement, "amountAtPlacement");
        Objects.requireNonNull(currencyCode, "currencyCode");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (amountAtPlacement.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        if (!currencyCode.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency code format");
        }
    }
}
```

Checking `[A-Z]{3}` only ensures a **three-uppercase-letter format**; it does not verify whether the code actually exists in ISO 4217. If the business requires strict validation, an appropriate currency-code validation policy is needed. Putting validation directly in the record prevents publishers and tests from accidentally creating invalid payloads.

This represents **field-level immutable data**: `UUID`, `Instant`, `BigDecimal`, and `String` are all suitable. If an event contains a `List` or `Map`, a defensive copy is needed; a `record` does not automatically guarantee deep immutability for mutable objects.

### 4.2. The Publisher Retains Data Ownership

```java
// File: com/example/shop/orders/internal/PlaceOrderService.java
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
    private final ApplicationEventPublisher events;
    private final Clock clock;

    PlaceOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID place(PlaceOrderCommand input) {
        var order = orders.createFrom(input);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                order.amountAtPlacement(),
                order.currencyCode(),
                Instant.now(clock)
        ));

        return order.id();
    }
}
```

`OrderRepository`, `PlaceOrderCommand`, and the return type of `createFrom(...)` here are illustrative components defined by the `orders` module. To run in a real project, you must implement them, provide a `Clock` bean, and expose a public business API for calling modules to place orders. Event consumers **do not need to import internal repositories or entities**.

Important: `publishEvent(...)` inside a `@Transactional` method executes **before the transaction finishes**. The business contract "the order has been accepted" must only be guaranteed upon a successful commit, so non-rollbackable side effects must be processed **after commit**.

### 4.3. Consumers Depend Only on the Contract

```java
// File: com/example/shop/notifications/internal/OrderEmailListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderEmailListener {
    private final ConfirmationSender sender;

    OrderEmailListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // sendOnce is an illustrative API; the implementation must handle duplicates.
        sender.sendOnce(event.eventId(), event.orderId());
    }
}
```

Spring Modulith's `@ApplicationModuleListener` combines an **asynchronous, after-commit listener model with its own processing transaction**. It is suitable for side effects that do not need to block the order-placement request from completing. The annotation itself does **not** make email sending a rollbackable side effect or guarantee that an email is sent only once. `sender.sendOnce(...)` must implement an idempotency/reconciliation strategy appropriate for the email service provider.

In the example, `notifications` imports only the event type in the public API of `orders`. This organization allows changing how orders are stored or how emails are sent without changing the contract between the two modules.

## 5. Transaction and Timing Contracts

Within the same Spring Boot application, how a listener is declared affects its behavior:

| Listener | Timing Under Default Configuration | Contract Meaning |
| --- | --- | --- |
| `@EventListener` | Invoked at publish time, usually synchronously on the same thread | Listener may run before commit, slowing down or failing the publisher |
| `@Async` on a listener | Runs on an executor in another thread | Does not automatically wait for the publisher's transaction to commit |
| `@TransactionalEventListener(phase = AFTER_COMMIT)` | When the publisher transaction commits successfully | Not inherently asynchronous or durable |
| `@ApplicationModuleListener` | Asynchronous, after commit, with its own transaction for the listener | Requires error handling and redelivery according to actual configuration |

Example of an expected timeline with an after-commit listener:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as orders
    participant DB as Database
    participant E as Spring Events
    participant N as notifications
    C->>O: placeOrder
    O->>DB: Write order (transaction)
    O->>E: publish OrderPlaced
    O->>DB: COMMIT
    E-->>N: Trigger listener after commit
    N->>N: Process confirmation
    O-->>C: Order creation result
    Note over E,N: Listener may finish after the HTTP response
```

The order shown in the diagram is the logical flow; **do not use the arrow sequence to assume an exact execution schedule** between post-commit callbacks, async threads, and the HTTP response. If the publisher rolls back, a transactional listener in the `AFTER_COMMIT` phase will normally not be invoked. If an event is published **outside a transaction**, `@TransactionalEventListener` does not run by default unless `fallbackExecution = true` is configured; fallback execution does not turn that operation into a commit.

The contract should specify:

- At **which point in time** does the event describe a fact: when received, when validated, or when committed?
- Is the consumer allowed to see **uncommitted** data?
- Are updates in the consumer **mandatory synchronous** or **eventually consistent**?
- Does the publisher need to care about the listener's execution result?

If a synchronous after-commit listener needs to write to the database, keep in mind that the transaction has already completed at that point. For new writes, consider a new transaction such as `REQUIRES_NEW`; do not rely on the just-committed transaction's resources as if it will commit a second time.

## 6. Delivery Contracts: Delay, Duplication, Failure, and Ordering

Do not treat `ApplicationEventPublisher.publishEvent(...)` as a guarantee of "delivered and processed by all listeners." Spring application events are primarily an in-process communication mechanism. Actual outcomes depend on the listener type and infrastructure:

| Scenario | Impact on Contract | How to Respond |
| --- | --- | --- |
| Publisher commits, but listener has not finished | Projections or emails may arrive late | Document eventual consistency and observe latency |
| Listener finishes side effect, then fails before marking completion | The same event may be processed again | Use a stable `eventId` and idempotency |
| Listener fails or application stops | Publication may remain incomplete | Inspect the registry/storage and recovery procedures |
| Newer event arrives before older event | State may be overwritten incorrectly | Use a version/sequence or read current state |
| Multiple listeners receive the same event | One listener succeeds while another fails | Each listener is responsible for its own outcome and recovery |

### 6.1. Role of the Event Publication Registry

Spring Modulith provides an **Event Publication Registry** to track event publications for supported transactional listeners when the application integrates a suitable publication storage backend. The registry helps detect publications not yet marked as complete, serving as the basis for reprocessing mechanisms.

However, the contract **must not promise** behaviors that have not been configured or verified:

- Not every `@EventListener` is automatically tracked.
- You must verify the publication storage backend, transactions, library versions, and recovery configuration.
- Do not assume events will be retried indefinitely or recovered automatically without proper operational mechanisms.
- A completed publication status does not equal an **exactly-once** guarantee for an email, HTTP call, or external payment system.

When forwarding events to a message broker or another application, you must also consider contracts for topology, serialization format, acknowledgments, partitioning/ordering, and broker/consumer retry policies. **An in-JVM application event does not automatically become a cross-process or cross-instance message.**

### 6.2. Event Identity and Duplicate Handling

The two IDs below solve two different problems:

```text
orderId = order identity, which may appear across multiple events
eventId = identity of a single event occurrence, preserved across retries/replays
```

If a consumer records processing markers, it can use a unique key on `(consumer_name, event_id)`. To prevent marker recording from corrupting outcomes, the processed marker and business update should reside in **the consumer's same transaction**. When the side effect is an email or an external API outside the database, you must also design a receiver-side idempotency key or a reconciliation process.

Conversely, `eventId` is not mandatory in every payload. If a consumer only evicts a cache entry by `orderId`, deleting the same key again can already be idempotent. Add metadata only when there is a verifiable need.

### 6.3. Ordering Is Not Guaranteed by Default

`OrderPlaced(orderId)` and `OrderCancelled(orderId)` may arrive at a consumer in a different order than published when listeners are asynchronous or retried. If snapshots must be processed sequentially, the contract can add a monotonically increasing `aggregateVersion`, or require consumers to load the latest state instead of applying stale events onto a projection.

Do not replace a version with `occurredAt` by default: timestamps can collide, clocks can drift, and retries arrive late.

## 7. How Are Event Contracts Exposed Across Module Boundaries?

A `public` Java type is not necessarily an API that other modules should depend on. Under Spring Modulith's default layout, a module's **base package** is treated as its public API, while subpackages are internal unless declared as a **named interface**.

Example:

```text
com.example.shop/
  orders/
    OrderPlaced.java          <-- public event/API of orders
    internal/
      PlaceOrderService.java  <-- private implementation of orders
      OrderRepository.java    <-- internal repository
  notifications/
    internal/
      OrderEmailListener.java <-- consumer owning the listener
```

If you want to group events under `orders.events`, you can expose a named interface:

```java
// File: orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

Then events published in this package are part of `orders::events`. A receiving module can declare an explicit constraint on this interface:

```java
// File: notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.notifications;
```

This example requires the event types to actually reside in `orders.events`. With `allowedDependencies` configured as above, `notifications` may only depend on the interfaces declared for that module. **Named interfaces and allowed dependencies help verify structural dependencies; they do not change transaction semantics or event delivery durability.**

To verify the architecture:

```java
import com.example.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleContractTests {
    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test can catch a consumer importing types from an internal package or violating declared module dependencies. It does not prove that the payload has correct semantics, that listeners run after commit, or that retries are safe: those commitments must be tested separately.

## 8. Evolving Contracts as the System Changes

An event contract has a longer lifecycle than a single publisher method. Especially with an Event Publication Registry, transactional outbox, or broker, an event **persisted by a previous application version** may still be read in a later version.

### 8.1. Changes Requiring Evaluation

| Change | Risk | Approach |
| --- | --- | --- |
| Adding an optional field with a sensible default | Old readers or old data lack the field | Verify serializer and consumer fallback logic |
| Renaming/removing a field | Old consumers or publications fail to read | Migration, adapter, or a new event version |
| Renaming the event package/class | Old records may contain Java type information | Test deserialization/replay against old data |
| Changing `BigDecimal` to `double` | Loss of monetary precision | Preserve domain types and numeric contracts |
| Changing unit from "dong" to "thousand dong" | Data still parses, but meaning is wrong | Rename/version and coordinate consumer updates |
| Changing meaning from "placed" to "paid" | Breaks logic even though signature is unchanged | Create a separate `PaymentCaptured` event |
| Switching a listener from synchronous to after-commit | Changes execution order and data visibility | Re-evaluate consistency requirements |

**Schema compatibility and semantic compatibility are two separate dimensions.** An event that still deserializes is not necessarily safe if its business meaning has changed.

### 8.2. Contract Evolution Workflow

A practical workflow:

1. Identify the **owning module** and all known consumers.
2. Clarify the change: payload, semantics, publishing timing, or delivery policy.
3. Classify compatibility with consumers and **pending publications**.
4. If needed, introduce a new event type, an adapter for reading the old version, or data conversion.
5. Test the new version with events persisted by the old version; monitor incomplete publications during rollout.
6. Retiring support for the old contract only after verifying that old consumers and legacy data have been handled.

A `schemaVersion` field can be useful when payloads are stored or transmitted across system boundaries, but the version number itself **does not automatically provide migration logic**. Versioning and serializer policies must be defined according to the actual infrastructure.

## 9. Consumer Contracts: What Is Expected?

The publisher is responsible for emitting the event accurately in business terms and with the right payload. The consumer is responsible for **handling it in accordance with the published commitments**, including:

- Depending only on public event/API types, without directly accessing the publisher's internal entities or repositories.
- Knowing clearly whether event data is a **historical snapshot** or a **key to query current state**. If only an ID is provided, re-reading the source after commit may return an already-changed state.
- Never assuming the publisher's transaction is still open inside an after-commit listener.
- Handling duplicate delivery, delays, or out-of-order arrival if the delivery path allows those scenarios.
- Logging errors, latency, attempt counts, and outcomes with correlatable identifiers while avoiding logging sensitive data.
- Reporting or leaving failures incomplete rather than silently swallowing errors and leaving publications stuck unnoticed.

For example, a listener that increments `dailyOrderCount` via `count + 1` on every received event can double-count on retries. If the goal is one record per order, the consumer can write keyed by `orderId` or `eventId` with a unique constraint and an appropriate transaction.

A listener should not be considered **successfully processed** simply because the method did not throw an exception if it swallowed an error from an external API and the business state is incomplete. Rules defining "completion" are also part of the operational contract.

## 10. Sample Contract Specification for Cross-Module Discussion

The following example is a **human-readable contract document**, not a mandatory default Spring Modulith configuration format:

| Attribute | Commitment for `OrderPlaced` |
| --- | --- |
| Owner | `orders` |
| Meaning | An order has been recorded as valid |
| Publishing condition | Inside the order placement transaction; consumer side effects run only upon successful commit |
| Payload | `eventId: UUID`, `orderId: UUID`, `amountAtPlacement: BigDecimal`, `currencyCode: String`, `occurredAt: Instant` |
| Monetary meaning | Total amount at order placement, per the agreed business definition |
| Synchronization | Consumers accept eventual consistency; publisher does not wait for email or reporting to finish |
| Duplication | The same event may be reprocessed during recovery; `eventId` stays unchanged |
| Ordering | No strict ordering guaranteed across listeners; consumers handle ordering if they depend on it |
| Recovery | Uses the configured registry and recovery workflow, with monitoring of incomplete publications |
| Public scope | Base package `orders` or a dedicated named interface for events |
| Compatibility | Test legacy events before changing payload or Java types; never silently alter semantics |

This specification helps when multiple listeners exist: the `notifications` author can ask "if the email sends successfully but marking the publication fails, will a retry send a duplicate?", while the `reporting` author can ask "is the amount a snapshot or the current value?". Both answers directly shape consumer design.

## 11. Testing Event Contracts

Good tests should verify not only Java structure, but also operational commitments:

| Test Group | Scenario to Prove |
| --- | --- |
| **Payload validation** | Cannot construct an event missing `eventId` or with a negative amount |
| **Semantic test** | Publisher emits `OrderPlaced` only when order creation succeeds |
| **Transaction test** | Publisher rollback does not trigger after-commit listener side effects |
| **Module boundary test** | Consumer imports only the public contract; `ApplicationModules.verify()` passes |
| **Duplicate delivery** | Reprocessing the same `eventId` does not corrupt counts/emails/payments |
| **Ordering test** | Older events cannot overwrite a newer projection if the contract requires versioning |
| **Recovery test** | Incomplete publications are reread and processed under the actual registry configuration |
| **Compatibility test** | New version can read legacy events that still require replay |
| **Observability test** | Failures/backlogs are reported and correlatable by event |

Example unit test for record constraints:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.example.shop.orders.OrderPlaced;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderPlacedContractTest {
    @Test
    void rejectsNegativeAmount() {
        assertThrows(IllegalArgumentException.class, () -> new OrderPlaced(
                UUID.randomUUID(),
                UUID.randomUUID(),
                new BigDecimal("-100.00"),
                "VND",
                Instant.parse("2026-01-01T00:00:00Z")
        ));
    }
}
```

The test above checks only a single payload invariant. To prove **"after commit"** or **"reprocessed on failure"**, you need integration tests using the exact transaction, listener, and Event Publication Registry configuration deployed by the application. If a publication store is used, include serialization compatibility tests with representative data from previous versions.

## 12. Common Pitfalls When Defining Contracts

**Pitfall 1 — Documenting only classes and fields without semantics.** Consumers do not know whether the event is emitted before or after business conditions are confirmed, leading to bugs even when the code compiles.

**Pitfall 2 — Passing internal entities or repositories.** Events leak persistence details, inviting lazy loading issues, mutable state, and Spring Modulith boundary violations.

**Pitfall 3 — Assuming `@Async` implies after-commit.** A listener may read data before the publisher transaction commits; choose the right transactional listener and phase.

**Pitfall 4 — Promising "exactly-once execution" based solely on the registry.** A completed publication does not automatically guarantee an HTTP or email side effect happened only once; listeners need idempotency and sometimes reconciliation.

**Pitfall 5 — Changing event meaning while keeping the same name.** Legacy consumers may continue running and produce wrong data without throwing exceptions.

**Pitfall 6 — Treating an in-process event as a message broker.** When deploying multiple instances or services, application events do not automatically provide cross-process channels, work distribution, backpressure, or retention.

**Pitfall 7 — Failing to define observability for error handling.** Failed publications without backlog metrics or recovery procedures cause data to gradually drift out of consistency.

## 13. Checklist Before Publishing an Event Contract

1. **Name and owner:** Does the event describe a clear business fact, and which module owns contract changes?
2. **Conditions:** When is that fact considered to have happened? Has the transaction committed?
3. **Payload:** What minimal fields are truly needed? Are types, units, nullability, and historical semantics specified?
4. **Boundaries:** Does the event belong to the public API, and do consumers avoid depending on publisher internals?
5. **Execution:** Which listeners must run after commit, synchronously or asynchronously? Is eventual consistency acceptable?
6. **Failures:** Can events be retried, duplicated, delayed, or reordered? How do consumers handle them safely?
7. **Recovery:** Are the publication registry/storage and recovery mechanism configured, verified, and monitored?
8. **Compatibility:** Will legacy event data and old consumers continue to work when the contract evolves?
9. **Data protection:** Do payloads and logs appropriately restrict sensitive data and size?
10. **Testing:** Are there tests for schema, business semantics, boundaries, commit/rollback, retries, and recovery?

**Remember:** An event contract is a **data and behavioral agreement for inter-module communication**, not merely the name of a class. When you accurately define the business fact, payload, public boundaries, and processing expectations, Spring Modulith helps modules collaborate with looser coupling. Reliability requirements must still be completed through after-commit listeners, publication tracking, retries/idempotency, testing, and deliberate observability.
