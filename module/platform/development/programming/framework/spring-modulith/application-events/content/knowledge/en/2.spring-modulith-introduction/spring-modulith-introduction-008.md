# The Role of the Event Catalog

> **Chapter:** Spring Modulith  
> **Scope:** `SPRING_MODULITH_APPLICATION_EVENTS` — organizing communication across Spring Modulith modules with application events to reduce coupling and protect business boundaries; practicing publishers, listeners, post-commit processing, the Event Publication Registry, retries, testing, and observing reliable event flows.

## 1. The Problem: Modules Exchange Events Yet Nobody Knows the Full Contract

Suppose an e-commerce application is organized with Spring Modulith:

- **Orders** confirms orders and publishes `OrderConfirmed`.
- **Billing** listens to `OrderConfirmed` to issue invoices.
- **Notifications** listens to `OrderConfirmed` to send notifications.
- **Loyalty** listens to `OrderConfirmed` to award loyalty points.

Each module may work properly within its own scope, yet as the system grows, the team faces many questions:

1. Which module **owns** the `OrderConfirmed` event?
2. **When** is the event emitted: before commit, after commit, or once another business step completes?
3. Which listeners are receiving the event? If the payload changes, which modules are affected?
4. What data does the event carry, and does it contain sensitive information?
5. If a listener fails, is the event recorded and retried?
6. Can an event change be verified as safe before deployment?

Inspecting individual `@EventListener` or `@ApplicationModuleListener` classes alone makes it hard to answer thoroughly. An **event catalog** solves this by creating a structured picture of **event types, semantics, owners, emission points, and consumers**, along with the details needed for development and operations.

```mermaid
flowchart LR
    O["Orders\npublisher"] --> E(("OrderConfirmed"))
    E --> B["Billing\nlistener"]
    E --> N["Notifications\nlistener"]
    E --> L["Loyalty\nlistener"]
    C["Event catalog\ncontracts and relationships"] -. describes .-> O
    C -. describes .-> E
    C -. describes .-> B
    C -. describes .-> N
    C -. describes .-> L
```

**Core distinction:** In this lesson, an *event catalog* is the application's **documentation directory and event-contract governance discipline**. Spring Modulith can **help generate inputs** for the catalog via its module model and `Documenter` (especially the *Application Module Canvas*); do not assume the framework ships a runtime registry named `EventCatalog` or automatically manages all business metadata listed in this article.

## 2. What Is an Event Catalog?

An event catalog is a reference directory of the **event types** an application publishes or receives, together with definitions of their architectural roles.

A catalog entry answers the question: *"What does `OrderConfirmed` mean, which module publishes it, which modules listen to it, what is its data contract, and what guarantees must it uphold?"*

The catalog manages **event types** (`OrderConfirmed`), while specific messages occurring at runtime are distinct **instances**:

```text
Event type in catalog: OrderConfirmed
  ├── instance eventId=e-101, orderId=o-10, occurredAt=...
  ├── instance eventId=e-102, orderId=o-11, occurredAt=...
  └── instance eventId=e-103, orderId=o-12, occurredAt=...
```

The catalog describes **contracts**; logs or the Event Publication Registry track **specific emit/receive/completion occurrences**. The two datasets complement each other while serving different responsibilities.

### 2.1. Primary Goals

| Goal | How the Catalog Helps | Practical Outcome |
|---|---|---|
| **Discovery** | Look up existing events and where they are used | Developers find the right event before inventing a new one |
| **Clarify ownership** | Designate the publishing module and contract maintainer | Prevents other modules from redefining a business fact |
| **Dependency governance** | Visualize publisher → event → listener relationships | Assess impact when modifying an event |
| **Understand semantics** | Document emission conditions, meaning, and timing | Prevents confusing events with commands or technical signals |
| **Standardize payloads** | Specify data structure and compatibility rules | Reduces errors when renaming, removing, or changing field meanings |
| **Define reliability** | Document transactions, retries, idempotency, and latency | Aligns listener designs around shared expectations |
| **Testing and operations** | Link events to tests, logs, metrics, and dashboards | Traces failures from event types down to individual listeners |

A catalog becomes especially valuable as the number of modules and events grows. It reduces reliance on tribal knowledge and prevents two teams from using the same event name for two different meanings.

## 3. Information That Should Be in a Catalog Entry

A good catalog does not need to be overly complex, yet it must contain enough information for **publishers**, **consumers**, and **operators**.

| Information Group | Suggested Fields | Meaning |
|---|---|---|
| Identification | `eventType`, `name`, `description`, `version` | Contract identity and semantics |
| Ownership | `ownerModule`, `maintainer` | Authoritative module for publishing and maintaining |
| Emission source | `publisher`, `trigger`, `businessInvariant` | Condition and location where the event is created |
| Data | `payload`, `requiredFields`, `sensitivity` | Data types, field meanings, data needing protection |
| Consumers | `consumers`, `handler`, `purpose` | Which modules listen and why |
| Transaction context | `transactionBoundary`, `listenerPhase`, `async` | When listeners execute relative to commit |
| Reliability | `publicationStore`, `retryPolicy`, `idempotencyKey` | How recovery works upon failures or duplicates |
| Observability | `correlationId`, `metrics`, `alerting` | Data sources for diagnostics |
| Contract lifecycle | `status`, `deprecation`, `migrationNotes` | Active, superseded, or scheduled for removal |

Not every project needs every column on day one. Start minimally with **name, meaning, owner, publisher, consumers, and payload**, then add **transaction/retry/idempotency** details for critical events.

### 3.1. Example Catalog Entry

This is a **team-authored documentation template**, not a mandatory Spring Modulith configuration format:

```yaml
eventType: OrderConfirmed
ownerModule: orders
description: "The order has validly transitioned to CONFIRMED."
version: 1
publishedBy: "OrderService.confirmOrder"
trigger: "Order confirmation succeeded inside Orders' transaction"
payload:
  eventId: "UUID - identifies the event emission instance"
  orderId: "UUID - order identifier"
  occurredAt: "Instant - business occurrence timestamp"
consumers:
  - module: billing
    handler: "OrderConfirmedListener.on"
    purpose: "Create invoice if it does not already exist"
  - module: notifications
    handler: "ConfirmationListener.on"
    purpose: "Send confirmation notification"
delivery:
  context: "In-process Spring application event"
  listenerPhase: "AFTER_COMMIT"
  async: true
  registry: "Persistent publication store when configured"
  retry: "Resubmit incomplete publications per application policy"
  idempotency: "Billing unique constraint on orderId"
observability:
  correlationKeys: ["eventId", "orderId"]
  alert: "Backlogged publications exceed business threshold"
status: active
```

This document distinguishes **what the framework can do when configured** from **application commitments**. For example, `async: true` describes how the current consumer is designed; it does not mean all Spring application events are asynchronous. `registry` describes the publication store that needs to be configured; it does not enable itself merely because the catalog says so.

## 4. The Catalog Clarifies Contracts Between Application Modules

A Spring Modulith application organizes code into application modules with clear boundaries. Modules own their business logic and resources, while events act as **communication contracts** between modules.

Example:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderConfirmed.java        # Public event contract
│   ├── OrderService.java          # Publisher
│   └── internal
│       └── OrderRepository.java   # Internal details
├── billing
│   └── internal
│       └── OrderConfirmedListener.java
└── notifications
    └── internal
        └── ConfirmationListener.java
```

Under standard Spring Modulith module conventions, classes placed in the module's **base package** can serve as public API components; code in subpackages is typically considered internal unless exposed via a **named interface**. For instance, if `OrderConfirmed` is moved into `orders.api`, a named interface can be declared for that package rather than letting other modules access all internal classes by default.

An event catalog helps teams avoid situations such as:

- Billing directly importing `OrderRepository` or internal entities of Orders.
- Notifications inferring order status from fields outside the contract.
- Two modules both emitting `OrderConfirmed` even though only Orders owns the confirmation decision.
- A listener relying on an internal Java field that was never exposed or guaranteed to stay stable.

**A catalog does not enforce module boundaries on its own.** You need Spring Modulith architecture tests, such as `ApplicationModules.verify()`, to catch boundary violations and cyclic dependencies. The catalog helps humans understand contract intent; module tests verify code structure.

## 5. How Does Spring Modulith Support Building a Catalog?

Spring Modulith maintains an **application module model** represented by `ApplicationModules`. From this model, `Documenter` can generate:

1. **Component diagrams** (such as C4 or UML): depict modules and relationships among them, including event-listening relationships when detected.
2. **Application Module Canvas**: a table per module listing components such as Spring beans, aggregate roots, **published events**, and **events listened to**.
3. **Aggregated documentation**: an AsciiDoc page linking the generated diagrams and canvases.

This provides a convenient foundation to **extract part of the event directory from code**. Teams can supplement it with governed fields such as business meaning, security sensitivity, retry policies, owner contacts, and compatibility rules.

### 5.1. Generating Module Canvases with `Documenter`

Add the `spring-modulith-docs` library in **test scope** matching the dependency management (BOM) in use. Gradle example:

```groovy
dependencies {
    testImplementation "org.springframework.modulith:spring-modulith-docs"
}
```

Then create a documentation-generating test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModulithDocumentationTests {

    private final ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    @Test
    void generateModuleDocumentation() {
        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeModuleCanvases();
    }
}
```

`ShopApplication` here is the actual Spring Boot application class. Running the test generates documentation under the `spring-modulith-docs` folder in the build tool's **build output** by default. This is a **build/test-time documentation generation task**, not a runtime API for querying a "catalog."

An illustrative Canvas snippet for Orders:

```text
Application module: orders
Base package: com.example.shop.orders
Published events:
  - com.example.shop.orders.OrderConfirmed
Events listened to:
  - com.example.shop.payments.PaymentCaptured
```

Billing's Canvas may show:

```text
Application module: billing
Events listened to:
  - com.example.shop.orders.OrderConfirmed
```

Viewing the tables and diagrams together, the team can trace part of the **Orders → OrderConfirmed → Billing** relationship, identifying which module depends on which module's contract.

### 5.2. Conditions for Detecting Published Events

According to the official `Documenter` documentation, the **Published events** section includes event types annotated with **jMolecules `@DomainEvent`** or implementing the `org.jmolecules.event.types.DomainEvent` interface. This differs from `ApplicationEventPublisher`'s requirement: Spring can publish an ordinary POJO/`record` without any jMolecules marker.

Example when a project chooses jMolecules to assist documentation discovery:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.jmolecules.event.annotation.DomainEvent;

@DomainEvent
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

Using this annotation requires adding the appropriate jMolecules dependency. **Do not attach `@DomainEvent` believing it automatically enables async, transactions, retries, or the Event Publication Registry.** It expresses the role of a domain event and enables discovery by `Documenter`'s detection mechanism.

The **Events listened to** section of the Canvas is extracted by Spring Modulith from recognized Spring listener methods (such as `@EventListener`, `@TransactionalEventListener`), jMolecules `@DomainEventHandler`, or beans implementing `ApplicationListener`. `@ApplicationModuleListener` is a convenience annotation built on transactional event listeners and is therefore also detectable under the annotation mechanism.

### 5.3. Limitations of Auto-Generated Data

| What Spring Modulith Can Extract | What Designers Still Need to Add to the Catalog |
|---|---|
Module names, packages, and dependency relationships | Business rationale for why the event exists |
Event types detected as published | Exact definition of when the event may be emitted |
Event types listeners register to handle | Whether a listener is mandatory or an auxiliary reaction |
Spring components, aggregates, and configuration properties | Owner, priority level, and flow SLA |
Architecture diagrams and module canvases | Schema compatibility, sensitive data, retry policies |

**Do not treat the Canvas as proof that every runtime event is completely cataloged.** Events that do not match the detection mechanism, custom listener registrations, runtime-only emission conditions, or external integration behaviors may require additional documentation and testing.

## 6. Complete Example: Defining, Publishing, Listening, and Recording in the Catalog

### 6.1. Event and Publisher in Orders

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.confirm(); // Only called when the order can be confirmed.

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now()
        ));
    }
}
```

The snippet assumes `Order.confirm()` validates state and performs **one valid state transition**; a real application must define behavior for duplicate confirmation requests so unnecessary duplicate events are not emitted accidentally. With JPA, entity changes are persisted when the transaction flushes and commits.

In the catalog:

- **Owner:** Orders.
- **Condition:** valid order confirmation; event published after business state transition inside the transaction.
- **Semantics:** the order has been validly confirmed per Orders' rules; the outcome is only durable once the source transaction commits.
- **Payload:** `eventId`, `orderId`, `occurredAt`.

### 6.2. Billing's Listener

```java
package com.example.shop.billing.internal;

import com.example.shop.orders.OrderConfirmed;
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
        invoices.createIfAbsent(event.orderId(), event.eventId());
    }
}
```

`@ApplicationModuleListener` is a convenient shorthand for an **asynchronous transactional listener in a new transaction**. Asynchronous execution and appropriate executor resources must be configured in the application. Billing's outcome is not a precondition for Orders' transaction to commit; **eventual consistency** can exist between the two steps.

In the catalog, specify clearly:

- **Consumer:** Billing.
- **Timing:** after source transaction commit.
- **Output:** an invoice corresponding to the order.
- **Idempotency:** at most one invoice per order per the example invariant; a unique database constraint is an essential safeguard.
- **Retry capability:** requires a persistent event publication store and a recovery policy for incomplete events if reliable delivery is required.

### 6.3. Dependency Diagram Viewed from the Catalog

```mermaid
flowchart LR
    subgraph O["Orders"]
        P["OrderService.confirm"]
        E["OrderConfirmed"]
        P --> E
    end
    subgraph B["Billing"]
        H["OrderConfirmedListener"]
        I["InvoiceService"]
        H --> I
    end
    subgraph N["Notifications"]
        NH["ConfirmationListener"]
    end
    E --> H
    E --> NH
```

When adding a new consumer, the team updates the catalog to reflect the **newly triggered behavior** while running module boundary tests. The catalog answers "what does changing `OrderConfirmed` affect?" even before editing code.

## 7. Separating the Event Catalog from Other Kinds of Registries

The word **registry** appears often in event-driven architecture, yet not all registries share the same responsibility:

| Component | What Does It Manage? | Question Answered | Note |
|---|---|---|---|
| **Event catalog** | Directory of **event types**, contracts, owners, consumers | "What is `OrderConfirmed` and who uses it?" | Team-governed architectural documentation |
| **Event Publication Registry** | Publications for transactional listeners and processing status | "Has this listener's delivery finished yet?" | Spring Modulith runtime mechanism when configured |
| **Schema registry** | Schemas and serialization compatibility rules, usually at messaging boundaries | "Does the new payload version match the schema?" | Typically an external system, not provided by Spring Modulith by default |
| **Event store** in event sourcing | Stream of business events as source of truth for reconstructing state | "How is an aggregate rebuilt from event history?" | Distinct business storage model |
| **Broker/topic** | Message transport between producers/consumers, especially across processes | "Which infrastructure does the message travel through?" | Kafka/RabbitMQ, etc., not identical to Spring application events |

Concrete example:

- The catalog documents that `OrderConfirmed` means "order confirmed" and that Billing listens to it.
- The Event Publication Registry may hold a publication entry for event instance `eventId=e-101` targeting Billing's listener, along with its processing state.
- When publishing to Kafka, a schema registry (if used) may store JSON/Avro/Protobuf schema definitions and validate compatibility.
- If the application uses event sourcing, an event store persists the sequence of domain events as the primary data source.

**Do not use the catalog as proof of successful delivery**, and do not use publication logs to replace event semantics and ownership documentation.

## 8. The Catalog Helps Govern Transactions and Reliability

With Spring Modulith, when a listener executes is an essential part of the business contract. The catalog should explicitly record three independent axes:

1. **Communication style:** publishing an event rather than calling the target service directly.
2. **Execution timing:** synchronous, during a specific transaction phase, or asynchronous after commit.
3. **Recoverability:** whether a persistent publication store, resubmission, idempotency, and observability are in place.

| Listener | Notable Default Behavior | Information to Record in Catalog |
|---|---|---|
| `@EventListener` | Typically synchronous immediately on publish; may run before commit | "Shares source invocation; can fail the transaction" |
| `@TransactionalEventListener` | Default `AFTER_COMMIT`, not automatically async | Phase and whether execution occurs outside transactions |
| `@ApplicationModuleListener` | Transactional listener + async + new transaction | "Cross-module post-commit reaction, separate transaction" |

Note: `@TransactionalEventListener` does not execute by default if published outside a transaction (unless `fallbackExecution = true` is configured). For post-commit processing that writes new data, a new transaction is typically opened for the write. The catalog can document these conditions as rules agreed upon by both publisher and consumer.

### 8.1. The Publication Registry Solves Only Part of the Risk

Spring Modulith provides the Event Publication Registry to record publications for transactional listeners using a suitable store when configured. Publication records help identify incomplete work and apply reprocessing policies. However:

- Default in-process Spring event dispatch does not inherently provide message-broker durability.
- The registry must be configured with appropriate persistence and transactions; a catalog entry does not enable that feature.
- **Retries can cause duplicate execution**; consumers still require idempotency.
- There is no atomic guarantee spanning an already-committed source transaction and all subsequent side effects.
- Exact guarantees (publication states, failure policies, automatic resubmission) depend on the Spring Modulith version and application configuration.

The catalog should document the **actual guarantee of each consumer**, such as "invoice is created at most once per `orderId`; incomplete publications are tracked and resubmitted," rather than generically writing "exactly once."

### 8.2. Should the Catalog Be Updated When Adding a New Listener?

Yes. A new listener changes the responsibility map and blast radius. When adding Loyalty to listen to `OrderConfirmed`, evaluate:

1. Which field snapshots at confirmation time does Loyalty need, and is the current payload sufficient?
2. When the event is published inside a transaction, in which phase should the listener run?
3. Is awarding points required to happen exactly once, even across retries?
4. How will slowdowns or failures in Loyalty be detected?
5. Does this change expose internal Orders data or introduce a module dependency cycle?

The catalog creates a **design checkpoint** for these questions.

## 9. Lifecycle and Versioning of Event Contracts

Event contracts often outlive a single deployment. An event may be emitted under new code while older publications are still waiting to be reprocessed. Therefore, changes to event structure and semantics must be governed intentionally.

### 9.1. Common Changes

| Change | Risk | How to Govern |
|---|---|---|
| Add an optional field | Older consumers/serializers may ignore or reject unknown fields | Test serialization and compatibility |
| Rename or remove a field | Older consumers fail to read the payload | Consider a new contract or conversion mechanism |
| Change a data type | Deserialization or listener logic may break | Create a migration plan and test against old payloads |
| Keep event name but alter business meaning | Consumers misinterpret the event | Treat as a breaking semantic change; consider a new event |
| Move event from internal to broker | Introduces serialization, topic, versioning, and security constraints | Distinguish internal vs. integration contracts |
| Remove an old event | Old listeners and remaining publications may fail | Track users, stop publishing, drain backlog, then remove |

**Important:** Adding `version` to the catalog helps contract governance, though that version does not necessarily have to be a Java field on every event. For events persisted durably or externalized, design practical compatibility rules for payloads and serializers.

### 9.2. Recommended Change Workflow

```mermaid
flowchart TD
    A["Propose changing OrderConfirmed"] --> B["Check catalog: owner, consumers, semantics"]
    B --> C["Classify: compatible or breaking"]
    C --> D["Agree on version / migration plan"]
    D --> E["Update contract and consumers"]
    E --> F["Test modules, transactions, old payloads"]
    F --> G["Update catalog + generated docs"]
    G --> H["Deploy and monitor backlogged publications"]
```

Changing an event is more than editing a `record`. Having complete owner/consumer records in the catalog tells teams who needs to participate in the review.

## 10. How to Keep the Catalog from Going Stale?

A purely hand-written catalog easily drifts out of date as code evolves. Yet generating purely from code often lacks business explanations. A practical approach is **combining auto-discovery with team-maintained metadata**.

### 10.1. Build/Test-Time Workflow

1. Use `ApplicationModules.of(ShopApplication.class)` to construct the module model.
2. Verify structure and dependencies with `modules.verify()`.
3. Generate `Documenter.writeModuleCanvases()` and module diagrams.
4. Extract detected events and listeners and reconcile them against the team-maintained catalog.
5. If an event or consumer is added without an owner/description, require updating the catalog before completing review.

Architecture test example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The test above verifies boundaries according to Spring Modulith rules; **it does not automatically validate every column of the event catalog**. Catalog reconciliation can be implemented as a separate CI step or review checklist item.

### 10.2. Separating Sources of Truth

| Content | Preferred Source |
|---|---|
| Event Java class names, detected publishers/listeners | Code and documentation generated by `Documenter` |
| Module ownership and permitted APIs | Module architecture + business review |
| Event semantics and emission conditions | Contract approved by the owner |
| Payload structure | Code, schema/serialization tests, and catalog |
| Retry, idempotency, and SLA policies | Design decisions and actual configuration/deployment |
| Runtime succeeded/failed publication counts | Event Publication Registry, logs, metrics, tracing |

The catalog should **link** to the corresponding source rather than duplicating whole snippets of code, avoiding synchronization drift.

## 11. How Does the Event Catalog Support Testing?

When reading a catalog row, the team can translate each commitment into test cases:

| Catalog Commitment | Recommended Test |
|---|---|
| Orders only publishes `OrderConfirmed` on valid confirmation | Test publisher under both valid and invalid states |
| Billing listens to `OrderConfirmed` after commit | Integration test with a genuinely committed transaction |
| Orders rollback creates no invoice | Integration test for rollback and listener |
| Billing is idempotent on `orderId` | Redeliver event and assert only one invoice exists |
| Registry and recovery are configured | Test with real publication store, failure, and resubmission |
| Payload contract supports existing persisted data | Serialization/deserialization tests with historical payloads |
| No module boundary violations | `ApplicationModules.verify()` |
| Metrics for backlogged publications | Verify instrumentation and related alerts |

Spring Modulith provides testing utilities such as `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`. Use each for its purpose: verify the publisher emits the right event; verify async/post-commit listener flows; and verify resulting state. For post-commit handling, watch out for **default test transaction rollbacks** that can prevent listeners from running. For async listeners, use conditional waits instead of fixed `Thread.sleep(...)` calls.

**A catalog does not replace tests.** The catalog states what must hold true; tests provide partial evidence that those commitments are met.

## 12. How Does the Catalog Help Observability and Incident Response?

A realistic scenario: a user confirms an order successfully, yet 15 minutes later no invoice has appeared.

Operators can move from the catalog to runtime state:

1. Look up `OrderConfirmed`, identifying Orders as owner and Billing as the invoicing consumer.
2. Check Billing's transaction/phase as post-commit, noting results may arrive asynchronously.
3. Search `eventId` or `orderId` in logs and tracing to locate the corresponding emission.
4. Inspect Billing listener's publication in the Event Publication Registry if configured.
5. Check failure reason, retry count, publication age, and resubmission policy.
6. Verify idempotency constraints before triggering reprocessing.

A catalog useful during incidents should capture **operational lookup pointers**, for example:

| Catalog Field | Suggested Value |
|---|---|
| `consumer` | Billing |
| `listener` | `OrderConfirmedListener.on` |
| `correlationKeys` | `eventId`, `orderId` |
| `expectedLatency` | Business threshold agreed by the team |
| `metrics` | Incomplete publication count, processing latency, retry rate |
| `failureRunbook` | Link to inspection, remediation, and resubmission procedure |

Avoid documenting an event as "processed successfully" solely because **the publisher returned HTTP 200**. With post-commit or async listeners, a successful source request does not prove downstream modules finished.

## 13. Common Mistakes When Designing an Event Catalog

| Misconception or Bad Practice | Why It Is Wrong | Correction |
|---|---|---|
| "Spring Modulith provides an `EventCatalog` runtime API out of the box" | The catalog here is a governance artifact; `Documenter` helps generate canvases and diagrams | Use accurate terminology and name actual tools |
| "Having an Application Module Canvas guarantees enough metadata" | Canvases do not capture semantics, retries, SLAs, or security decisions | Supplement with owner-reviewed metadata |
| "The catalog is the Event Publication Registry table" | The registry stores runtime publications; the catalog describes event types and contracts | Keep the two concerns separate |
| "Recording only `eventType` without an owner is enough" | Nobody is accountable for changes and compatibility | Always designate an owning module |
| "Adding a new consumer doesn't require updating the catalog" | Impact scope, idempotency, and operations change | Update the catalog and tests |
| "`@DomainEvent` automatically guarantees delivery" | The marker expresses domain events and aids doc discovery | Configure listeners and the registry separately |
| "Adding `@ApplicationModuleListener` implies exactly-once" | Reprocessing can still happen after failures | Design and test idempotency |
| "Renaming a field without changing event meaning is safe" | Deserialization and older consumers can still break | Review compatibility and test |
| "Every event must go to Kafka" | Internal Spring app events can suffice for a modular monolith | Externalize only at appropriate system boundaries |
| "The catalog is done once written initially" | Consumers, payloads, and operational policies evolve continuously | Tie updates to code changes and CI |

## 14. Practice Exercise: Building a Catalog from a Spring Modulith Application

**Context:** an application has four modules: Orders, Billing, Notifications, and Inventory. Assumed events:

| Event | Owner | Trigger | Consumers |
|---|---|---|---|
| `OrderConfirmed` | Orders | Order is confirmed | Billing, Notifications |
| `InvoiceIssued` | Billing | Invoice issuance completes | Notifications |
| `StockReserved` | Inventory | Stock reservation succeeds | Orders |
| `OrderCancelled` | Orders | Order is validly cancelled | Inventory, Notifications |

**Requirements:**

1. Write a minimal catalog table for the four events: meaning, owner, publisher source, listeners, payload, and processing timing.
2. Pick `OrderConfirmed` to add post-commit configuration details, retry strategy, idempotency, observability approach, and accountable owner.
3. Implement event contracts under each publisher module's public API; ensure listeners only depend on permitted APIs.
4. Use Spring Modulith `Documenter` to generate Application Module Canvases and compare detected events/listeners against your catalog table.
5. Create an architecture test; add integration tests for commit, rollback, reprocessing the same event, and a listener failure.
6. Describe a breaking change—such as changing the meaning of `OrderConfirmed`—and write an impact assessment procedure based on the catalog.

**Expected deliverable** is a developer-readable catalog table, module docs generated from source code, and tests proving key commitments. No custom database needs to be built solely to store the catalog in this exercise.

### Self-Check Questions

1. Does an event catalog manage **event types** or **individual event emissions**? How does the distinction matter?
2. How does the Event Publication Registry's role differ from the catalog?
3. Which catalog details can Spring Modulith `Documenter` generate? Which parts require business decisions?
4. Why does the jMolecules `@DomainEvent` marker help populate Published Events in the Canvas, yet isn't required for Spring to publish a `record`?
5. If a Loyalty listener is added for `OrderConfirmed`, which catalog columns should be reviewed?
6. Why can changing an event affect incomplete publications even after new listener code is deployed?
7. Through which steps does the catalog help investigate "request succeeded yet invoice is missing"?

## 15. Key Takeaways

An **event catalog** is the map of an application's **event contracts**: what an event means, which module owns it, where it is emitted, which modules receive it, its data, and accompanying processing commitments. With it, teams understand and govern inter-module relationships when organizing communication via application events in Spring Modulith.

**Spring Modulith `Documenter` and Application Module Canvases** help extract part of that map directly from code, while the **Event Publication Registry** tracks and recovers runtime publications when configured. Combining a governed catalog, module boundary verification, transaction/retry/idempotency tests, and operational observability reduces coupling while keeping ownership and reliability clear.

### References

- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): `ApplicationModules`, `Documenter`, component diagrams, Application Module Canvas, published/listened events.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event listeners, `@ApplicationModuleListener`, Event Publication Registry, and publication management mechanisms.
