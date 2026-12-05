# Choosing Publishing Scope: Internal Events vs. Integration Events in Spring Modulith

## 1. Why Must Publishing Scope Be Decided?

In the **Spring Modulith Application Events** model (`SPRING_MODULITH_APPLICATION_EVENTS`), modules can announce business changes via application events instead of calling each other's implementation details directly. For example, when `orders` completes an order, `notifications` needs to send an email and `reporting` needs to update metrics. Here, an `OrderPlaced` event lets both modules react independently.

However, that same business fact may also interest a CRM system, a shipping partner, or a commission service in another application. Publishing every event externally from the outset exposes internal changes, inflates message volume, and forces support for unnecessary external contracts. Keeping events strictly in-process prevents external systems from receiving updates through this mechanism.

**Choosing publishing scope** means deciding **who is allowed to receive event information, across which boundary, and under what delivery guarantees**. That decision must rest on business and architectural needs, not merely whether a class is `public` or a listener carries `@Async`.

Three common scopes:

1. **Within one module:** The event is intended by design solely for components in the same module—for example, recalculating derived data inside `orders`.
2. **Between modules in the same application:** The event serves as a contract between `orders`, `notifications`, and `reporting`, yet is still emitted via application events **within the same Spring application context**.
3. **Across systems:** An integration event is delivered via a broker, outbox/relay, or external transport mechanism so another application can receive and process it.

Key point to remember: both of the first two scopes can use Spring application events. Spring's `ApplicationEventPublisher` **does not have a built-in mode that automatically restricts emission to a single module**; any matching listener in the same application context can be invoked. Module boundaries are upheld through APIs, dependency conventions, and architectural verification—not a default per-module runtime filter.

## 2. Distinguishing Module Boundaries and System Boundaries

In a modular monolith, modules are **units of business organization and source-code dependencies**; they typically still run inside a single Java process. When crossing into another application, events cross **process and deployment boundaries**, introducing networking, brokers, schemas, security, tracing, and operational concerns.

| Criterion | Internal application event | External integration event |
| --- | --- | --- |
| Recipients | Listeners of modules in the same Spring application context | Consumers in another process, application, service, or organization |
| Common channels | `ApplicationEventPublisher`, `@EventListener`, transactional listeners | Broker, event transport, outbox and relay, integration gateway |
| Payload | Java object / internal event contract | Message with format and schema suited to the transport channel |
| Dependencies | Depends on Java APIs and business semantics | Depends on schemas, routing, versioning, security, and delivery semantics |
| Transactions | Can tie to the publisher's database transaction via listener mechanisms | No automatic shared database transaction across processes |
| Latency | Can be synchronous or asynchronous | Usually asynchronous, though other integration patterns exist |
| Ordering/durability | Depends on listeners, registry, and configuration | Depends on outbox, broker, partitions, consumers, and configuration |
| Contract changes | Modules can deploy together in one application version | Multiple consumers may upgrade independently; needs compatibility strategy |

**Internal vs. integration is classified by ownership/deployment boundary, not by speed or thread.** An asynchronous `@ApplicationModuleListener` is still an application-internal listener. A synchronous HTTP call to a partner is still external system integration even without events.

Diagram illustrating the two publishing paths:

```mermaid
flowchart LR
    subgraph APP["Spring Modulith application"]
        O["orders: place order"]
        D["OrderPlaced: domain/application event"]
        N["notifications listener"]
        R["reporting listener"]
        X["Integration adapter / outbox"]
        O -->|"publishEvent"| D
        D --> N
        D --> R
        O -->|"or controlled translation"| X
    end
    X -->|"broker/transport"| B["Messaging system"]
    B --> C1["CRM"]
    B --> C2["Fulfillment"]
```

An outbound path should exist only when there is a real external consumer need. **Do not publish every event by default** just because the application uses a broker.

## 3. How to Decide Scope: Ask Who Owns the Need

When a business event arises, answer in order:

1. **Who truly needs to know?** Only an internal service, a few modules in the same application, or another application/partner?
2. **Is the outcome a prerequisite to completing the transaction?** If an immediate result is mandatory, you likely need a synchronous call or orchestrated workflow rather than a deferred event.
3. **Does the consumer need data as of event time or current state?** If looking up current data suffices, an ID may be enough. If exact history is required, consider a snapshot.
4. **Who operates the consumer and upgrades contracts?** External consumers or those owned by another team require stronger contract stability.
5. **What must happen if the consumer is down or the app restarts?** External integrations typically require durable message storage, retries, idempotency, backlog observability, and reconciliation.
6. **Is the data allowed to leave the application boundary?** Check secrets, personal data, access rights, and per-recipient data minimization.

Storefront examples:

| Need | Scope to consider | Reason |
| --- | --- | --- |
| Recalculate a secondary derived value on the order aggregate | Internal to `orders` | No cross-module consumer needs this contract |
| Send confirmation email from `notifications` in the same app | Inter-module event | Email module reacts post-commit without coupling `orders` to its implementation |
| Update reports from `reporting` in the same app | Inter-module event | Accepts eventual consistency and controlled retries |
| Sync CRM in a standalone application | Integration event | Crosses process boundaries and deployment lifecycles |
| Send order info to a shipping partner | Selective integration event | Needs an explicit data contract scoped to partner access rights |
| Mandatory inventory check before accepting order placement | Synchronous API or orchestrated workflow | Order acceptance directly depends on check/reservation outcome |

There is no rule stating "one business action can have only one event type." The same fact can have an **internal domain event** and a **purpose-built integration event** when content and delivery requirements differ.

## 4. First Scope: Events Used Within One Module

Suppose the `orders` module needs to refresh an internal statistic when an order's shipping address changes. If no other module cares, there is no reason to publish an app-wide event.

```java
// File: com/example/shop/orders/internal/ShippingAddressChanged.java
package com.example.shop.orders.internal;

import java.util.UUID;

record ShippingAddressChanged(UUID orderId) {}
```

A listener in the same internal package can handle it:

```java
// File: com/example/shop/orders/internal/ShippingProjectionListener.java
package com.example.shop.orders.internal;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class ShippingProjectionListener {
    private final ShippingProjection projection;

    ShippingProjectionListener(ShippingProjection projection) {
        this.projection = projection;
    }

    @EventListener
    void on(ShippingAddressChanged event) {
        projection.refresh(event.orderId());
    }
}
```

`ShippingProjection` is an illustrative abstraction owned by `orders`. The `ShippingAddressChanged` record sits in an internal package with package-private visibility; other modules must not depend on it.

**Limitation to understand:** If you emit this object using `ApplicationEventPublisher.publishEvent(...)`, the event still passes through the application context's event mechanism—**not a private queue dedicated to `orders`**. Package-private visibility and boundary checks keep the contract internal at design time; they are not a runtime security sandbox. When restricting listeners or data is genuinely required, design delivery and access controls accordingly.

Sometimes a direct method call inside the module is simpler and clearer than creating an event. For example, if updating the statistic must succeed in the same transaction to uphold an invariant, a synchronous method is usually easier to reason about for errors and transactions.

## 5. Second Scope: Events Between Modules in the Same Application

When `orders` wants to announce "an order was placed" to `notifications` and `reporting`, a public event can act as the inter-module contract.

### 5.1. Public Event Owned by the Publishing Module

```java
// File: com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(UUID eventId, UUID orderId, Instant occurredAt) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

Under Spring Modulith's default conventions, an event type in the **base package** of `orders` is part of the API other modules can reference. If placed in a subpackage like `orders.events`, expose it via `@NamedInterface` and enforce `allowedDependencies`.

### 5.2. Publishing the Event Inside the Order-Placement Transaction

```java
// File: com/example/shop/orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderService {
    private final OrderRepository repository;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderService(OrderRepository repository, ApplicationEventPublisher events, Clock clock) {
        this.repository = repository;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        var created = repository.create(command);
        var event = new OrderPlaced(
                UUID.randomUUID(), created.id(), Instant.now(clock));
        events.publishEvent(event);
        return created.id();
    }
}
```

`OrderRepository`, `PlaceOrderCommand`, and the `Clock` bean are illustrative components to be defined/configured in the application. The code shows that the publishing module **does not need to know which listeners exist**.

Note: `publishEvent` is called **while the transaction is open**. A standard `@EventListener` can run immediately upon publish before commit; if it throws an exception, it can fail the publisher's transaction. That is a semantic choice to consider, not a default "fire-and-forget."

### 5.3. Post-Commit Listener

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
        sender.sendOnce(event.eventId(), event.orderId());
    }
}
```

`@ApplicationModuleListener` is Spring Modulith's convenience annotation for an asynchronous listener triggered post-commit and executing in its own transaction. `ConfirmationSender.sendOnce(...)` is an illustrative API: to avoid duplicate emails after retries, its implementation needs an idempotency key or reconciliation with the mail provider.

This event remains **application-internal** even though the listener executes asynchronously. With an appropriately configured Event Publication Registry, publications to supported transactional listeners can be tracked and reprocessed if incomplete. The registry does not by itself guarantee emails are sent only once or create an inter-process channel.

## 6. Third Scope: Integration Events to Other Systems

Suppose CRM and the shipping system are deployed independently. They do not share an `ApplicationContext` with the storefront app, so they will **not automatically receive** `OrderPlaced` emitted by `ApplicationEventPublisher`. A distribution mechanism such as a message broker or integration service is required.

An easily governed option is defining a **dedicated integration event** for external recipients:

```java
// Example public DTO for the integration adapter, not a framework-mandated type.
package com.example.shop.orders.integration;

import java.time.Instant;
import java.util.UUID;

public record OrderPlacedV1(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        String eventType,
        int schemaVersion
) {}
```

Here, the payload intentionally contains only shareable fields. For a partner needing a shipping address, design **a specialized contract matching partner permissions** rather than putting all customer data into every event.

### 6.1. Contract Translation Is an Architectural Step

```text
Internal domain/application event
    OrderPlaced(eventId, orderId, occurredAt)
        |
        | mapping, shareable-data check, schema version
        v
Integration event
    OrderPlacedV1(eventId, orderId, occurredAt, eventType, schemaVersion)
        |
        | serialize + route
        v
Broker/topic/queue → External consumer
```

Separating the two types lets internal application details evolve without forcing external consumers to upgrade. Any schema change to the integration event must be checked for compatibility against consumers' independent deployment schedules.

You do not always need two classes. If a domain event is already a small, stable contract containing no hidden sensitive data and backed by a versioning policy, the system may choose to externalize it directly. Still, make that decision **deliberately**, because once published externally, the contract becomes a long-term commitment.

### 6.2. Event Externalization in Spring Modulith

Spring Modulith offers **Event Externalization** capabilities when paired with compatible modules and transports: selecting application events eligible for export, mapping/routing to messaging systems, and integrating with configured publication tracking. Direct usage of APIs, annotations, event selectors, and routing expressions depends on your Spring Modulith version and chosen transport technology.

To apply it safely, clearly specify:

- **Allowlist of externalized events**: only events with external consumers or approved use cases; never export an entire internal package indiscriminately.
- **Destination/routing**: topics, queues, or routing keys reflecting the integration contract, avoiding turning arbitrary Java class names into permanent contracts.
- **Payload mapping**: select shareable fields, schema versions, encodings, and required headers.
- **Durability and recovery**: verify broker adapter configuration, publication persistence, retry behavior, and replay ownership.
- **Observability**: logs/correlation IDs, incomplete publication counts, failed events, latency, and alerts.

Do not treat adding an externalization annotation as proof of atomicity between your business database and broker. Test **when publications are recorded**, **adapter failures**, **restarts**, and **resends** on a real stack.

## 7. Preventing Event Loss Across System Boundaries

With integration events, a classic bug occurs:

1. The order-creation transaction **commits** successfully.
2. The application **crashes** before sending the event to the broker.
3. The CRM never learns the order was placed.

Reversing the order does not help either: sending to the broker first and then rolling back the order transaction exposes an order externally that was never accepted.

### 7.1. Transactional Outbox

A common solution is persisting the integration event message into an **outbox within the same database transaction as the business change**, then having a separate relay send it to the broker:

```mermaid
sequenceDiagram
    participant API as HTTP Client
    participant O as orders
    participant DB as Orders DB + Outbox
    participant REL as Outbox relay
    participant MQ as Broker
    participant CRM as CRM consumer
    API->>O: Place order
    O->>DB: INSERT order and outbox (same transaction)
    DB-->>O: COMMIT succeeded
    O-->>API: Order accepted
    REL->>DB: Read unsent outbox rows
    REL->>MQ: Send integration event
    MQ-->>CRM: Deliver message
    REL->>DB: Mark sent status
    Note over REL,CRM: Duplicates possible if crash occurs before marking
```

The Java example below illustrates an **application-built outbox interface**, without claiming it is a built-in Spring Modulith API:

```java
@Service
class PlaceOrderUseCase {
    private final OrderRepository orders;
    private final IntegrationOutbox outbox;

    PlaceOrderUseCase(OrderRepository orders, IntegrationOutbox outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        var created = orders.create(command);
        var integrationEvent = new OrderPlacedV1(
                UUID.randomUUID(),
                created.id(),
                created.placedAt(),
                "order.placed",
                1
        );
        outbox.insert(integrationEvent); // Written in the same DB transaction
        return created.id();
    }
}
```

This is an **architectural pattern**, not a mandatory replacement for Spring Modulith's Event Publication Registry. If using a custom outbox, `outbox.insert(...)` must genuinely write to the same database/transaction; writing to a separate database or making an HTTP call inside this method will **not** provide the desired atomicity.

When the relay sends to the broker successfully but crashes before marking the outbox row sent, the message may be sent again. Thus, a transactional outbox typically **closes the loss window between business commit and dispatch**, while still requiring **idempotent consumers**, duplicate handling, and backlog monitoring.

### 7.2. How Do the Event Publication Registry and an Outbox Differ?

| Component | Primary goal | What to verify |
| --- | --- | --- |
| Spring Modulith Event Publication Registry | Tracks publications to supported transactional listeners for identifying and reprocessing incomplete publications | Publication store backend, transactions, tracked listeners, version-specific retry/resubmission |
| Transactional outbox | Persists outbound integration event intent **in the same business transaction**; a relay forwards externally | Outbox and business in same DB transaction, safe relay, delivery/ack, deduplication |
| Message broker | Transports, stores, and routes messages per transport characteristics | Durability, acks, retention, retries, partitions, consumer groups, ACLs |

These mechanisms can complement or integrate with one another, yet they are **not three names for the same feature**. Never promise "exactly-once delivery" merely because one of them is used. Conclude durability guarantees only after testing your real configuration under crash scenarios.

## 8. Filtering Data When Publishing Externally

Internal events serve needs inside the same application; integration events cross security and organizational boundaries. Outbound payloads must be treated as **governed public contracts**.

For example, internal `OrderPlaced` might hold details needed for billing/analytics, whereas CRM only needs `orderId`, `customerId`, and acceptance timestamp. A shipping partner needs the delivery address, yet has no reason to see internal discount calculations.

| Data | Internal event | Integration event |
| --- | --- | --- |
| `orderId`, `eventId` | Often useful | Often useful for correlation/dedup |
| Monetary/currency snapshots | When business consumers need them | Send only to authorized consumers that need them |
| Email, address, phone number | Review data permissions even inside the app | Share only with clear purpose, protections, and access control |
| JPA entities, lazy proxies | Should not be inter-module contracts | Never use as integration payloads |
| Access tokens, passwords, session cookies | Do not belong in business event contracts | Never include in integration payloads |
| Internal debug fields, stack traces | Should not be module APIs | Never publish externally |

Also address **tenant isolation**, consumer/topic authorization, encryption in transit/at rest as required, retention periods, and policy-compliant deletion/redaction. Never treat Java package names or `public` modifiers as an access-control mechanism.

## 9. Versioning and Independent Upgrade Rights

Within a modular monolith, modules are usually built and deployed together; Java event changes are caught by the compiler and `ApplicationModules.verify()`. An external integration event, by contrast, may be read by consumers running **older versions** operated by other teams.

Example integration contract:

```json
{
  "eventId": "1b3dcf6c-f60e-4d3a-bcf2-93e4d5ca825e",
  "eventType": "order.placed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T08:00:00Z",
  "data": {
    "orderId": "9ad434c7-7b74-4d75-b0e6-72e6bd50752d"
  }
}
```

This is an **illustrative JSON format**; internal Spring application events pass Java objects, whereas external integration transports/serializers depend on application config. Fields like `eventId`, `eventType`, `schemaVersion`, and `occurredAt` are not automatically injected by Spring Modulith into every message.

When evolving an integration contract:

- **Adding fields:** evaluate whether older consumers can safely ignore them and whether older messages lack newly required values.
- **Removing/renaming fields:** can break older consumers reading messages.
- **Changing semantics:** can break business logic with zero parse errors; consider a new event type.
- **Renaming Java classes/packages:** must not accidentally rename external event types; identify routing and external contracts explicitly.
- **Stored/in-flight records:** must remain readable during upgrades; otherwise provide migrations/upcasters.

A `schemaVersion` is useful when paired with a compatibility strategy, serializers, and migrations; **adding a version number alone does not automatically transform old data**.

## 10. Choosing Scope by Consistency and Latency Needs

Events reduce module coupling, yet do not solve every business constraint automatically.

Suppose order creation has three steps:

1. Validate order and reserve inventory.
2. Persist the accepted order.
3. Send email and sync CRM.

If inventory reservation must be confirmed before creating an order, step 1 is a **mandatory prerequisite**; use a synchronous API or explicit stateful workflow to decide. Once the order commits, email is an internal side effect suited to `@ApplicationModuleListener`; CRM in another application requires an integration event and durable delivery path.

```mermaid
flowchart TD
    A["New business requirement"] --> B{"Need immediate result to accept transaction?"}
    B -->|"Yes"| C["Synchronous API or stateful workflow"]
    B -->|"No"| D{"Where is the consumer?"}
    D -->|"Same module"| E["Direct method or intra-module event"]
    D -->|"Other module in same app"| F["Application event with public module API"]
    D -->|"Other app / external partner"| G["Integration event over transport"]
    F --> H["Choose listener, transaction, registry, idempotency"]
    G --> I["Choose payload, outbox/registry, broker, retries, security"]
```

Moving from internal to external typically raises operational demands: when a consumer is offline for hours, the system must know where messages are held, how to replay them, who monitors the backlog, and how duplicates are handled. Accepting eventual consistency must be an **explicit product/API decision**, not an accidental consequence of an async listener.

## 11. Limitations to Declare Before Publishing

**Limitation 1 — Application events do not automatically distribute across instances.** Running two Spring Boot instances means an event published in instance A does not automatically reach listeners in instance B. Cross-instance work requires an appropriate delivery and ownership mechanism.

**Limitation 2 — Internal packages are not a runtime subscriber list.** Placing an event in `orders.internal` does not turn `ApplicationEventPublisher` into a sealed private channel; it governs architectural dependencies. Never use Java import rules as a substitute for security.

**Limitation 3 — `@Async` does not equal integration.** An asynchronous listener in the same application context is still internal processing; it does not automatically supply a broker, retention, or durable queue.

**Limitation 4 — Externalization does not equal exactly-once.** Brokers can redeliver, outbox relays can resend, and listeners can succeed before completion is recorded. Consumers need idempotency and reconciliation policies.

**Limitation 5 — "Post-commit" must be proven.** `@TransactionalEventListener(AFTER_COMMIT)` and `@ApplicationModuleListener` differ semantically from plain `@EventListener`. Events published outside a transaction also require understanding `fallbackExecution` and actual config.

**Limitation 6 — One event should not broadcast all data.** Minimize payloads per consumer, protect sensitive fields, and separate external contracts when needed.

**Limitation 7 — External contracts have independent lifecycles.** Internal Java records can change in lockstep with one deploy; external schemas must tolerate staggered consumer upgrades, backlogs, and replays.

## 12. Testing by Scope

Once you choose a scope, test the exact boundaries the event crosses.

| Scope | Test scenario | What to prove |
| --- | --- | --- |
| Same module | Listener processes valid event | No business invariant violated; synchronous errors controlled |
| Inter-module | `ApplicationModules.verify()` | Receiving modules do not import internal repositories/entities |
| Inter-module, post-commit | Order-creation transaction rolls back | No side effects from post-commit transactional listeners |
| Inter-module, retry | Same event runs twice | Consumer is idempotent and produces no corrupt results |
| Integration | Business transaction rolls back | No integration event emitted for uncommitted transactions per chosen mechanism |
| Integration | Commit succeeds, process crashes before broker send | Configured outbox/registry retains publication trace for recovery |
| Integration | Broker receives message, relay crashes before ack/mark complete | Consumer tolerates duplicates |
| Integration | Two messages for same aggregate arrive out of order | Version/state check or ordering keeps final state accurate |
| Integration | Consumer runs older version | Payload/serializer compatible per agreed contract |
| Integration | Aggregate contains sensitive data | Mapping leaks no unauthorized fields |
| All scopes | Listener fails long-term | Metrics/logs and procedures exist for stalled publications |

For inter-module scope, an architecture test can look like:

```java
import com.example.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Calling `verify()` checks module structure and dependencies; it **does not confirm messages reached the CRM**, simulate crashes, or verify exactly-once semantics. To validate external transport, write integration tests running against a broker, outbox, or adapter matching your deployment environment.

## 13. Exercise: Choosing Scopes for an E-Commerce System

Given a modular monolith storefront with `orders`, `notifications`, and `reporting`, plus a separate CRM:

| Requirement | Approach | Accompanying conditions |
| --- | --- | --- |
| Recalculate shipping fee during order confirmation | Synchronous method in the owning module | Guarantees required invariants before commit |
| Send email once order is accepted | Public inter-module application event | Post-commit listener, idempotency, failure observability |
| Update dashboard for new orders | Inter-module application event | Accepts eventual consistency; protects projection against retries |
| Sync customers/orders to CRM | Selective integration event | Stable schema, data mapping, outbox/transport, deduplication |
| Send delivery data to shipping partner | Dedicated integration contract or permissioned destination | Never emit internal pricing or unnecessary details |

Suppose CRM asks to add a `customerTier` field. Do not rush to add it to every internal domain event if only CRM uses it. Evaluate where this data is owned, sharing rights, and how to map it into the integration contract. If CRM truly needs the tier **as of order placement time**, lock down snapshot semantics rather than ambiguously querying the current tier later.

Advanced scenario: CRM goes offline for three hours while orders continue arriving. With integration events, the system must have durable storage per its retention contract, backlog monitoring, and duplicate-safe consumer recovery. With a pure in-JVM `@EventListener`, none of those guarantees exist automatically.

## 14. Publishing-Scope Selection Checklist

Before creating an event or enabling externalization, verify:

1. **Consumer scope:** Same-module component, another module in the same app, or an external system? Is the need real today?
2. **Intent:** Does the event describe a fact that happened, or is it really a command needing an immediate answer?
3. **Ownership:** Which module owns the name, semantics, and payload? Who approves adding external consumers?
4. **Boundaries:** Does the event sit in the appropriate module API/named interface; are internal classes unimported by consumers?
5. **Transactions:** Does the listener need to be synchronous, after-commit, or asynchronous? How are events outside transactions handled?
6. **Durability:** If leaving the app, how are messages persisted and recovered upon crashes or broker outages?
7. **Retries:** Do consumers have idempotency keys and handling for duplicates, out-of-order arrivals, and unrecoverable errors?
8. **Schemas:** How are external payloads routed, versioned, and kept compatible with older consumers?
9. **Security:** Does the payload contain only necessary data fitting the recipient and tenant/ACL policies?
10. **Observability:** Can you measure publication backlogs, latency, retries, and trace events from publisher to consumer?
11. **Testing:** Have you verified business rollbacks, crashes before/after broker send, consumer downtime, retries, and old schemas?

**Takeaway:** Publish events **only as broadly as needed to meet business requirements**. A Spring Modulith application event primarily coordinates modules within the same application; an integration event carries a carefully selected contract across system boundaries. Choosing the right scope early reduces coupling, prevents over-exposing data, and pinpoints exactly where post-commit transactions, Event Publication Registry, outbox, retries, idempotency, testing, and monitoring are required.
