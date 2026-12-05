# Event Contract Publisher

> **Chapter:** Event Contracts  
> **Module Scope:** `SPRING_MODULITH_APPLICATION_EVENTS` — inter-module communication in Spring Modulith using application events to reduce coupling and preserve business boundaries; practicing publishers, listeners, post-commit processing, Event Publication Registry, retries, testing, and observing reliable event delivery.

## 1. Who Has the Right to Declare That an Event Has Occurred?

In a sales system, when an order transitions to `CONFIRMED`, other modules may need to react:

- **Billing** generates an invoice.
- **Notifications** sends a confirmation email.
- **Loyalty** credits reward points.
- **Reporting** updates reports.

Suppose Billing creates and publishes `OrderConfirmed` on its own because it just received an invoicing request. This situation can lead to inconsistency: Billing starting to generate an invoice is **not proof** that Orders validly confirmed the order and committed that state.

An **event contract publisher** (*event contract publisher/producer*) is the component responsible for **publishing a business fact** according to the defined event contract. In a modular monolith design, this responsibility must belong to **the module that owns the business fact**.

```mermaid
flowchart LR
    R["Order confirmation request"] --> O["Orders\ndecides and publishes"]
    O --> E(("OrderConfirmed"))
    E --> B["Billing\nreacts"]
    E --> N["Notifications\nreacts"]
    E --> L["Loyalty\nreacts"]
```

For example, **Orders** owns the order state, so it is the **owner** of the `OrderConfirmed` contract. Inside Orders, a service or aggregate may create the event, and a service uses `ApplicationEventPublisher` to publish it. Billing is allowed to **consume** that contract, but must not unilaterally publish an event meaning "Orders has confirmed the order."

## 2. Distinguishing Four Commonly Confused Roles

| Role | Responsibility | Example |
|---|---|---|
| **Business/event owner** | Decides semantics, conditions, and contract lifecycle | The Orders module owns `OrderConfirmed` |
| **Contract maintainer** | Manages Java definitions, documentation, and compatible changes | The team responsible for Orders source code |
| **Runtime publisher** | Instantiates the event and invokes the publishing mechanism at a valid point | `OrderService.confirm(...)` calls `publishEvent(...)` |
| **Consumer/listener** | Receives and reacts using data and business logic within its own module | Billing creates an invoice upon receiving `OrderConfirmed` |

The same team may hold multiple roles, yet they are not synonymous:

- **The owner of an event type** determines *who may conclude that the fact has occurred*.
- **The runtime publisher** is the specific code that publishes an *event instance*.
- **The contract maintainer** approves structural changes, versioning, documentation, and compatibility rules.
- **The consumer** depends on the public contract and designs its own reaction.

In Spring, `ApplicationEventPublisher` is **a technical interface for publishing events**, not an identifier of business ownership. Any bean injected with this interface can technically call `publishEvent`; rules on who **should** publish which event type must be enforced through design, code review, and tests.

## 3. What Does the Contract Published by a Publisher Include?

An event contract is not just a Java `record`. It must describe **what is guaranteed to be true when the event is published**, along with the data consumers can rely on.

| Contract Component | Question the Publisher Must Answer | Example with `OrderConfirmed` |
|---|---|---|
| **Name and meaning** | What happened? | The order was confirmed according to Orders rules |
| **Owner module** | Who has authority to publish this fact? | Orders |
| **Publishing condition** | When does a new occurrence happen? | A valid state transition to `CONFIRMED` |
| **Transaction boundary** | Is source data committed before listeners act? | Publisher emits within the transaction; critical consumers process after commit |
| **Payload** | What data can consumers rely on? | `eventId`, `orderId`, `occurredAt` |
| **Immutability** | Can data be mutated after publishing? | Use immutable `record` and value objects |
| **Compatibility** | When changing the contract, how are old consumers supported? | Consider remaining publications, versioning, migration |
| **Re-emission rules** | Does an HTTP retry create a new event? | Do not create a new event when no new state transition occurs |
| **Observability** | Which keys correlate events and consumer outcomes? | `eventId`, `orderId`, `correlationId` |

**A good contract expresses a fact, not a disguised command.** `OrderConfirmed` announces an event that multiple modules may care about. `CreateInvoiceNow` is a request to perform a specific action and is command-like; using an event to disguise a command can make the system hard to understand and failures difficult to control.

## 4. Choosing the Right Publisher Based on Business Ownership

Consider several events:

| Event | Appropriate Owner Module | Evidence Required to Publish | Potential Consumers |
|---|---|---|---|
| `OrderConfirmed` | Orders | Order state validly transitions to confirmed | Billing, Notifications |
| `PaymentCaptured` | Payments | Payment capture result confirmed by Payments workflow | Orders, Accounting |
| `InvoiceIssued` | Billing | Invoice has been validly issued | Notifications, Reporting |
| `StockReserved` | Inventory | Stock has been successfully reserved in Inventory | Orders, Shipping |
| `OrderCancelled` | Orders | Order validly transitions to cancelled | Inventory, Notifications |

An event should originate from **the module that knows the fact**, not necessarily the module that first receives the HTTP request. An HTTP controller only receives a `confirmOrder` request; Orders decides whether that request is accepted.

### 4.1. Does Calling `publishEvent` in Multiple Places Mean Multiple Owners?

Not necessarily. Orders may have multiple valid confirmation flows (user action, batch job, or automated process) that all publish `OrderConfirmed` through a unified business entry point.

What must be ensured is that every flow:

1. Uses **the same confirmation semantics and invariants**.
2. Publishes the event **only when an appropriate state transition occurs**.
3. Produces **consistent metadata and payload**.
4. Does not accidentally publish duplicates when requests retry or two flows execute concurrently.

You can centralize creation and publishing in an application service, or let the aggregate record domain events and have the service publish them at the appropriate transaction point. Pick one consistent convention to avoid multiple publishers producing inconsistent contract variants.

### 4.2. Consumers Should Not Publish Events on Behalf of the Owner

An incorrect approach:

```java
package com.acme.shop.billing.internal;

// Ownership violation: Billing unilaterally declares that Orders has confirmed.
publisher.publishEvent(new OrderConfirmed(
        UUID.randomUUID(), orderId, Instant.now()
));
```

In Java, this **can compile** if Billing can see the `OrderConfirmed` type. However, it breaks semantics: **Billing has no authority to confirm Orders state**.

A better approach: Billing only publishes `InvoiceIssued` after the invoice is actually issued inside the Billing module. Orders can listen to `InvoiceIssued` if business logic needs the result.

```mermaid
flowchart TD
    O["Orders confirms"] --> E1(("OrderConfirmed"))
    E1 --> B["Billing issues invoice"]
    B --> E2(("InvoiceIssued"))
    E2 --> N["Notifications sends invoice notice"]
```

Here each module publishes **facts under its own ownership**; consumers do not need to call another module's internal service to trigger post-processing.

## 5. Placing Event Contracts in an Accessible Package

Spring Modulith supports structuring a Spring Boot application into **application modules**. Under the default package strategy, public types in the **base package** of a closed module belong to the public API; subpackages are considered internal unless exported via a **named interface**.

For cross-module event contracts, you can place them in `orders.events` and expose it intentionally:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderConfirmed.java
│   └── internal
│       ├── OrderService.java
│       ├── OrderRepository.java
│       └── Order.java
├── billing
│   ├── package-info.java
│   └── internal
│       └── OrderConfirmedListener.java
└── notifications
    └── internal
        └── ConfirmationListener.java
```

Declaring the named interface:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Defining the contract:

```java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        UUID correlationId
) {
    public OrderConfirmed {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(correlationId, "correlationId");
    }
}
```

This is a **POJO/record event** usable with `ApplicationEventPublisher`; Spring does not require extending `ApplicationEvent`. A `record` provides reference-level immutability; if a field holds a mutable object or collection, perform a defensive copy to ensure true immutability.

A consumer can restrict its dependency strictly to this named interface:

```java
// billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.billing;
```

This allows Billing to reference `OrderConfirmed` without being permitted to depend on `orders.internal.OrderRepository` under module rules. **Exporting an event type lets consumers see the contract; it does not grant consumers business authority to publish that event themselves.** Enforcing ownership-based publishing rights requires additional conventions and tests.

## 6. The Publisher Emits the Event Once an Invariant Is Satisfied

Place a clear publishing point inside the Orders application service:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId, UUID correlationId) {
        Order order = orders.findById(orderId).orElseThrow();

        // true only when the order actually transitions to CONFIRMED.
        if (!order.confirmIfAllowed()) {
            return;
        }

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now(clock),
                correlationId
        ));
    }
}
```

Assume `Order` is a JPA entity managed within the transaction and `confirmIfAllowed()` returns `true` only after verifying all required state, stock, and business rules. Calling `publishEvent(...)` does not prove the commit will definitely succeed: the transaction can still roll back due to database or business errors occurring afterward.

The critical design point is that **the event is emitted once per actual state transition**. If an HTTP client retries the request after a timeout, the code must distinguish:

- Order **already confirmed** with no new state transition: do not create a new `OrderConfirmed`.
- Order **not yet confirmed**: perform business checks and confirm validly.
- Two **concurrent** requests: use locking, optimistic locking, or proper concurrency control to prevent both from seeing the stale state and emitting two events with different IDs for a single transition.

Do not use "service method was invoked" as the sole condition for publishing an event. The publisher must verify **the fact that the event declares**.

### 6.1. Choosing Where to Create Events: Aggregate or Application Service?

Both models can be valid:

| Model | How It Works | Pros and Conditions |
|---|---|---|
| Application service creates and publishes the event | Service calls domain method, then `publishEvent` | Clear transaction boundaries, simple for moderate workflows |
| Aggregate records domain events | Aggregate changes state and adds events to a collection; infrastructure/service publishes them | Clear domain ownership of the fact; requires accurate publishing and clearing of recorded events |

If using a domain event collection or integrating repository events, you must understand **when the framework actually publishes** (which may be before commit) and how it interacts with rollback. The rule that consumers react only **after the source transaction commits** must still be properly enforced.

## 7. Which Transactions Is the Contract Publisher Responsible For?

An event may be created within the publisher's transaction, while listeners can run under different mechanisms:

| Listener Type | Typical Processing Timing | Contract Consequence |
|---|---|---|
| `@EventListener` | Synchronously when `publishEvent` is called | May run before commit; synchronous listener errors can affect the source transaction |
| `@TransactionalEventListener` | Bound to a transaction phase, defaulting to `AFTER_COMMIT` | Does not react if the source transaction rolls back; not async by default |
| `@ApplicationModuleListener` | After commit, asynchronous, in a new transaction | Suitable for cross-module reactions, with eventual consistency |

Billing listener example:

```java
package com.acme.shop.billing.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedListener {

    private final InvoiceService invoices;

    OrderConfirmedListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        invoices.issueIfAbsent(
                event.orderId(),
                event.eventId(),
                event.correlationId()
        );
    }
}
```

`@ApplicationModuleListener` combines a transactional event listener, `@Async`, and a new transaction (using `REQUIRES_NEW` semantics for the reaction). The application must enable/configure async execution appropriately, such as `@EnableAsync` and a resource-bounded executor.

```mermaid
sequenceDiagram
    participant U as Client
    participant O as Orders
    participant DB as Database
    participant B as Billing
    U->>O: confirm(orderId)
    O->>DB: Update Order state (transaction A)
    O->>O: publish OrderConfirmed
    DB-->>O: Commit A succeeds
    O-->>B: Deliver event after commit
    B->>DB: Create Invoice (transaction B)
    DB-->>B: Commit B
    O-->>U: Confirmation result
```

The diagram illustrates causal relationships; it does not dictate the physical ordering between the HTTP response and when the async listener executes. Billing may process later after Orders has committed. This is **eventual consistency** by deliberate design.

**Scope of the publisher's commitment:** Orders commits that the event reflects Orders state according to published rules. Orders cannot promise that all consumers have finished by the moment Orders' transaction commits.

## 8. Who Is Responsible When a Consumer Fails?

An event-driven flow has three distinct groups of guarantees:

1. **Publisher:** emits the right event type, with the right payload, inside transaction boundaries and only after a valid state transition.
2. **Publication mechanism:** tracks publications awaiting completion to enable detection and recovery after failures.
3. **Consumer:** processes validly, deduplicates, persists its own state, and publishes its own outcome if needed.

If Billing fails to issue an invoice, the already-committed Orders transaction **does not automatically roll back**. Billing can retry or report an appropriate business state; if the business requires a compensating workflow, it must be designed explicitly.

### 8.1. The Event Publication Registry Does Not Replace Publisher Responsibility

Spring Modulith provides an **Event Publication Registry** to track publications to transactional event listeners when an appropriate persistence mechanism is used. With a properly configured **persistent publication store**, incomplete publications can be recorded and reprocessed according to application policy and framework version.

```mermaid
flowchart TD
    A["Orders transitions state and publishes"] --> R["Record publication for transactional listeners"]
    R --> C{"Source transaction commits?"}
    C -->|No| X["Roll back data + publication"]
    C -->|Yes| L["Billing processes after commit"]
    L --> S{"Succeeded?"}
    S -->|Yes| D["Mark publication complete"]
    S -->|No| P["Incomplete publication"]
    P --> Q["Recovery / resubmit per policy"]
    Q --> L
```

Key conditions to understand:

- Simply injecting `ApplicationEventPublisher` **does not automatically guarantee durable delivery**.
- The registry stores publications for listeners using supported mechanisms; not every `@EventListener` receives the same guarantees.
- The publication store, transactions, resubmission mechanism, and operational policy must be configured and tested against the actual Spring Modulith version in use.
- The registry helps manage publications, but **does not promise exactly-once execution**. Duplicate processing can occur if a listener finishes its work but the completion status fails to persist.
- The publisher-generated `eventId` is **not by default** the publication record ID used by the registry.

The publisher should emit events with stable metadata, while the consumer must design **idempotency** at its own boundary.

### 8.2. Consumer Deduplication Example

If at most one invoice may be issued per order, Billing should key off the business key `orderId`:

```java
@Service
public class InvoiceService {

    private final InvoiceRepository invoices;

    public InvoiceService(InvoiceRepository invoices) {
        this.invoices = invoices;
    }

    @Transactional
    public void issueIfAbsent(
            UUID orderId,
            UUID eventId,
            UUID correlationId
    ) {
        if (invoices.existsByOrderId(orderId)) {
            return;
        }
        invoices.save(Invoice.forOrder(
                orderId, eventId, correlationId
        ));
    }
}
```

Beyond the `existsByOrderId` check, **the database must enforce an appropriate unique constraint** matching the invariant "one invoice per order." Two concurrent listeners can still both pass the existence check before inserting.

For sending emails or calling payment APIs, external side effects lie outside Billing's database transaction. You need an external system idempotency contract, a state machine, or an appropriate compensation mechanism.

## 9. Publisher Manages Contract Lifecycle; Consumers Coordinate Changes

The contract owner is responsible for keeping the event **semantically stable and evolvable**. Adding a consumer or altering event content can ripple across multiple modules.

### 9.1. Which Changes Require Review?

| Contract Change | Potential Impact | Publisher/Owner Responsibility |
|---|---|---|
| Adding an optional field | Old consumers may keep running, depending on serializer/validation | Publish semantics and test compatibility |
| Adding a required field | Constructors, serializers, and old publications may fail to read | Plan migration or a new version |
| Renaming/removing a field | Consumers fail to compile or fail deserialization | Inventory users and provide a replacement path |
| Changing meaning of `OrderConfirmed` | Listeners may process incorrectly even while compiling | Prefer a new event and explicit migration |
| Changing publishing conditions | Events may occur more or less frequently | Document new conditions and test the publisher |
| Moving from internal to a message broker | Different serialization, routing, and security contracts | Manage an independent integration event if needed |
| Stopping event publication | Listeners may stop receiving update signals | Agree on deprecation with consumers |

For example, if `OrderConfirmed` was previously emitted once payment was merely authorized, and later is emitted only after stock has been reserved, that is a **change in business semantics**, which can be a breaking change even if the Java record stays identical.

### 9.2. Backlog Publications and New Code Versions

When using a persistent Event Publication Registry, an event persisted by an old version may be reprocessed after deploying a new version of the code. In that case:

1. The new consumer/serializer must be able to read old data or have a conversion process.
2. Old event invariants must not be silently reinterpreted.
3. The contract owner must decide whether to drain the backlog before deployment, support multiple versions, or introduce a new event type.
4. Compatibility tests must use old publication/payload samples, not only construct events with the new constructor.

There is no mandatory rule that every internal event must carry a `schemaVersion` field. However, if events are persisted durably, sent over a broker, or consumed by independently deployed consumers, deliberate versioning and compatibility decisions are required.

## 10. Event Catalog: Documenting Publishers and Consumers Clearly

As the number of events grows, teams should maintain an **event catalog** describing contract relationships. This is team-maintained governance documentation, not a runtime registry where calling a single `EventCatalog` API causes Spring to automatically generate all metadata.

An example catalog entry:

```yaml
eventType: OrderConfirmed
ownerModule: orders
maintainer: orders-team
semantic: "Order validly transitioned to CONFIRMED status"
publisher:
  class: "OrderService"
  method: "confirm"
  transaction: "Orders transaction; reliable consumers process after commit"
  trigger: "One successful confirmation state transition"
contract:
  package: "com.acme.shop.orders.events"
  namedInterface: "events"
  payload:
    eventId: UUID
    orderId: UUID
    occurredAt: Instant
    correlationId: UUID
consumers:
  - module: billing
    purpose: "Create invoice"
    idempotencyKey: "orderId"
  - module: notifications
    purpose: "Send order confirmation"
status: active
```

This is an **illustrative format chosen by the project**; Spring Modulith does not mandate YAML with this schema. You can use `ApplicationModules` and `Documenter` to generate diagrams or a module canvas depicting part of the event relationships, then supplement owner, semantics, and reliability policies with business documentation.

A catalog helps contract maintainers answer "who is using this event?" before renaming fields, changing publishing conditions, or retiring an event.

## 11. Publisher-Generated Metadata and Scope of Responsibility

Metadata supplied by the publisher typically includes:

| Metadata | Why Is It Useful? | Principle |
|---|---|---|
| `eventId` | Distinguishes event instances; aids retry/tracing | One ID per occurrence; keep unchanged across reprocessing |
| `occurredAt` | Indicates when the fact was recorded | Use `Instant`/UTC; do not confuse with commit timestamp |
| `orderId` | Identifies the business entity | Do not reuse it in place of every event ID |
| `correlationId` | Links multiple steps of the same flow | Propagate across publisher/consumers per contract |
| `causationId` (if used) | Identifies the command/event that directly caused this event | Use only when workflows need causal linking |
| `schemaVersion` (if used) | Manages payload compatibility | Does not replace migration logic on its own |
| `tenantId` (if needed) | Identifies tenant in multi-tenant applications | Must enforce isolation/access controls |

Do not include passwords, tokens, unnecessary personal data, or internal JPA entities in events. An event contract may be shared with multiple consumers, persisted in a registry, or forwarded outside the application.

**Distinguish event metadata from infrastructure metadata:** the Event Publication Registry has its own publication ID and state; tracing systems have `traceId`; brokers have message headers. They can be linked with `eventId`, but are not by default the same identifier.

## 12. Verifying the "Right Publisher" in Spring Modulith

`ApplicationModules.verify()` helps verify dependency boundaries, but **does not by itself prove that only Orders can call `publishEvent(new OrderConfirmed(...))`**. Any module with visibility to the event contract can still instantiate the record in Java.

Therefore, multiple layers of verification are needed.

### 12.1. Verifying Package Boundaries

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test detects dependencies on internal packages and cyclic module dependencies under the Spring Modulith model. It **does not replace** a custom architectural rule governing who may publish which event types.

### 12.2. Testing the Publisher with `PublishedEvents`

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to verify published events:

```java
@ApplicationModuleTest
class OrderPublishingTests {

    @Autowired
    OrderService orders;

    @Test
    void publishesOnlyWhenOrderBecomesConfirmed(
            PublishedEvents publishedEvents
    ) {
        UUID orderId = createConfirmableOrder();
        UUID correlationId = UUID.randomUUID();

        orders.confirm(orderId, correlationId);

        assertThat(publishedEvents.ofType(OrderConfirmed.class)
                .matching(OrderConfirmed::orderId, orderId)
                .matching(OrderConfirmed::correlationId, correlationId))
                .hasSize(1);
    }

    private UUID createConfirmableOrder() {
        // Replace with a fixture matching your project's business rules.
        throw new UnsupportedOperationException("Implement test fixture");
    }
}
```

This is an **illustrative skeleton**; you must supply imports, fixtures, and real test setup. Add separate tests for already-confirmed orders, invalid orders, retried requests, and two competing requests to prove that a single state transition does not produce unwanted extra events.

### 12.3. Testing Listeners and After-Commit Guarantees

With `@TransactionalEventListener` or `@ApplicationModuleListener`, you need integration tests with a **real commit**. If the test-wrapping transaction rolls back, an `AFTER_COMMIT` listener may not execute. For asynchronous listeners, await outcomes conditionally using tools such as Spring Modulith's `Scenario` instead of fixed `Thread.sleep(...)`.

Test cases should include:

| Scenario | Expected Outcome to Verify |
|---|---|
| Orders confirms validly and commits | Correct event type/payload emitted; Billing can create the invoice |
| Orders rolls back | After-commit listener does not create an invoice |
| Already-confirmed order is confirmed again | No new event published if no state transition occurs |
| Two concurrent confirmation requests | No duplicate business event emitted due to a race |
| Billing fails after commit | Orders state is not rolled back |
| Publication is retried | Event preserves its identity; no duplicate invoice created |
| New code receives an old publication | Deserialization and semantics remain correct |
| External module publishes `OrderConfirmed` on its own | Additional architecture rule/test detects the ownership violation |

To enforce the constraint "only code in the Orders module may publish `OrderConfirmed`," the team can write an **ArchUnit rule or custom architecture test** scanning where events are constructed or published and reviewing exceptions. `ApplicationModules.verify()` alone is insufficient to verify such business ownership.

## 13. When Does Having Multiple Producers for One Event Make Sense?

In a modular monolith, the generally safe rule is **one owner module per business fact**. However, there can be multiple **entry points**:

- HTTP API confirming an order.
- Batch job confirming orders past a timeout window.
- Job reacting to successful payment.

If all three go through **Orders' application service**, enforce the same invariants, and emit the same `OrderConfirmed` type when a genuine state transition occurs, that is still **one owner**. Entry points are pathways into the business logic, not three independent sources of truth.

When an event is an **aggregated integration event** from multiple external systems, there must be a contract owner in the integration layer: an adapter receives external messages, validates them, and translates them into a business fact the application is authorized to publish. Do not let each consumer fabricate its own `OrderConfirmed` variant from unverified external data.

If you genuinely want multiple peer modules publishing the same event type, clarify:

1. Does the event have identical semantics across all sources?
2. May consumers rely on a single authoritative source?
3. Do event identity and idempotency prevent collisions across producers?
4. Who is responsible when one producer changes data, versions, or publishing conditions?

Without clear answers, use **distinct event types per source/meaning** or consolidate ownership.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Consumer publishes the owner's event itself | Announces an unverified fact | Let the owner module publish after checking business conditions |
| Equating `ApplicationEventPublisher` with business owner | Any bean injected with the API can publish events arbitrarily | Define owners, write tests, and review publish sites |
| Publishing an event merely because a method was called | Emits duplicate events even when state didn't change | Publish only on valid state transitions |
| Placing events in `orders.internal` | Consumers must import internal details | Expose via base package or named interface |
| Payload contains internal JPA entities | Coupling, lazy proxies, and serialization issues | Use IDs and appropriate immutable value objects/snapshots |
| Treating `publishEvent` as already committed | Synchronous listeners may run before commit | Choose the appropriate listener phase |
| Assuming all events are async | `@EventListener` is synchronous by default | Configure async explicitly and test |
| Treating the registry as exactly-once | Failure between side effect and completion write can trigger retries | Design idempotency and unique constraints |
| Changing event semantics without notifying consumers | Listener logic misinterprets data | Govern semantics and versioning/migration |
| Testing only event emission without rollback | Discrepancies when source rolls back | Write integration tests for after-commit and persistence |
| Not monitoring backlog publications | Consumer fails silently after HTTP 200 | Track metrics, logs, and latency alerts |

## 15. Process for Publishing a New Event Contract

When creating `OrderConfirmed` for the first time:

1. **Choose the owner:** Which module actually owns the state transition? Assign one accountable owner.
2. **Write the definition statement:** For example, "`OrderConfirmed` means Orders has completed a valid confirmation state transition."
3. **Define the trigger:** At what point after business validation is the event created? Distinguish accepted request from committed state.
4. **Design the payload:** What data do consumers genuinely need? Choose appropriate IDs, timestamps, and correlation fields.
5. **Choose the public location:** Public type in the base package or a named interface; avoid exposing internal entities/repositories.
6. **Implement the runtime publisher:** Place emission in a transactional business flow with clear concurrency and idempotency policies.
7. **Align with consumers:** Specify listeners, transaction phases, latency tolerance, retries, and idempotency.
8. **Decide durability:** If crash recovery is required, configure a persistent Event Publication Registry and resubmission matching your framework version.
9. **Write tests:** Test conditional emission, rollback, concurrency, listeners, retries, and module boundaries.
10. **Document in event catalog and observability:** Publish owner/contract/consumers, backlog metrics, and handling for failed publications.

A new contract is truly useful only when both its **business meaning** and **practical processing guarantees** are understood by all involved parties.

## 16. Hands-On Exercise: Who May Publish `OrderConfirmed`?

**Context:** a Spring Boot/Spring Modulith application containing `Orders`, `Payments`, `Billing`, and `Notifications`.

Requirements:

- Clients call `Orders.confirmOrder(id)`.
- `Payments` may emit `PaymentCaptured` upon successful payment capture.
- `Orders` decides order confirmation based on business rules; if valid, it publishes `OrderConfirmed`.
- `Billing` listens to `OrderConfirmed` and generates an invoice after commit.
- `Notifications` listens to `InvoiceIssued` or `OrderConfirmed` depending on the notification meaning required.

**Tasks:**

1. Draw the event flow diagram, marking the owner of each event.
2. Write an unambiguous one-sentence contract definition for `OrderConfirmed`; distinguish it from `ConfirmOrder`.
3. Place `OrderConfirmed` in the `orders::events` named interface and allow Billing to depend on this API.
4. Implement the publisher so `publishEvent` is called only when `Order.confirmIfAllowed()` actually transitions state.
5. Design HTTP retry and concurrency handling so one state transition yields one logical event.
6. Write the Billing `@ApplicationModuleListener` with a unique constraint preventing two invoices for the same order.
7. Configure a publication store/recovery matching your Spring Modulith version if business rules require never missing post-commit reactions.
8. Test publisher behavior, rollback, duplicate events, retries, and after-commit listeners.
9. Intentionally add code in Billing that calls `publishEvent(new OrderConfirmed(...))`; write/apply an ownership check rule to catch the violation.
10. Write a catalog entry containing owner, trigger, payload, consumers, and error-handling policy.

### Acceptance Criteria

| Criterion | Verification Method |
|---|---|
| `OrderConfirmed` has one clear owner | Catalog and architecture review |
| No other module publishes `OrderConfirmed` | Custom architecture test or rule-based code check |
| Event is emitted only after a valid state transition | Publisher tests with before/after states |
| Public contract leaks no internal data | `ApplicationModules.verify()` and payload review |
| Source rollback produces no after-commit side effects | Transaction integration tests |
| Billing never creates duplicate invoices | Retry integration test + unique constraint |
| Failed publications are observed and recovered if configured | Persistent store/resubmit tests and monitoring |
| Consumers understand event semantics and version | Contract tests and catalog documentation |

### Self-Check Questions

1. What is the difference between **business owner**, **contract maintainer**, **runtime publisher**, and **consumer**?
2. Why shouldn't Billing publish `OrderConfirmed` even though it can import the public event record?
3. Can a single owner have multiple entry points that publish the same event type? What conditions must hold?
4. When might a `confirmOrder` request be invoked without publishing `OrderConfirmed`?
5. How do `@NamedInterface` and `allowedDependencies` help share event contracts?
6. Why might a synchronous `@EventListener` observe an event before commit?
7. Does the registry guarantee every consumer executes only once? What additional mechanisms are required?
8. Why can changing an event's meaning be a breaking change even when fields stay unchanged?
9. Does `ApplicationModules.verify()` enforce exclusive business-level event publishing rights?
10. When publisher and consumer are maintained by two teams, who should decide on deprecating an event?

## 17. Key Takeaways

The **event contract publisher** is the party authorized and responsible for announcing a **business fact**. In Spring Modulith, the contract owner should be **the module owning the state and invariants** described by the event. The runtime publisher uses `ApplicationEventPublisher` to emit events; consumers depend only on the public contract and handle processing within their own modules.

Designing the publisher properly requires defining **owner, trigger, payload, transactions, duplicate-emission prevention, and a contract evolution process**. Module boundaries reduce coupling; after-commit listeners, Event Publication Registry, retries, idempotency, testing, and observability make reactions reliably executable per business requirements. Each mechanism solves one part of the problem and must be verified against real behavior.

### References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application modules, base package API, named interfaces, and explicit dependencies.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, transactional events, and Event Publication Registry.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, and testing application behavior.
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events): `ApplicationEventPublisher`, `@EventListener`, and Spring event mechanics.
