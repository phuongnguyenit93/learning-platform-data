# Distinguishing Envers, Event Sourcing, and Compliance Audit Logs

When building a Java application with Hibernate, a familiar requirement is: **"We need to save the history of all changes so later we know what happened."** That sentence sounds simple yet can represent three very different needs:

1. Wanting to know **what state an entity in the database had at a previous point in time or revision**.
2. Wanting to model the entire domain via **an immutable sequence of events that occurred**, from which current state is constructed.
3. Wanting **audit evidence and traceability** of who performed which action, when, why, whether it succeeded or failed, and whether records suffered unauthorized edits/deletions.

The three corresponding common approaches are:

- **Hibernate Envers:** auditing state change history of JPA/Hibernate entities marked for tracking.
- **Event sourcing:** storing unskippable business events as the source of truth to recompute state.
- **Compliance audit log** (*compliance/security audit log*): collecting evidence per security, legal, internal, and operational requirements; usually requiring tamper resistance, independent access control, and explicit retention.

They can coexist, yet **none automatically replaces the other two completely**.

For example, an order transitions from `DRAFT` to `PAID`. Envers can save a copy of `status=PAID` at a new revision. Event sourcing can store a `PaymentCaptured` event carrying the payment transaction identifier and business decision. An audit log can store evidence that a request from user X with role Y submitted the confirm-payment command, the authorization outcome, and the correlation ID — even when the request was denied and no entity update happened at all.

**Lesson goal:** understand the source of truth, types of data stored, observation scope, query mechanisms, and trust level of each approach; know how to choose technologies by real requirements, combine them when needed, and avoid using Envers as an "event store" or a default compliance log system.

> **Version context:** examples use Jakarta Persistence and Hibernate Envers as commonly used on Hibernate 6.x/7.x. Hibernate 5.x typically uses the `javax.persistence` namespace and has different dependencies/some APIs/configurations. Check Javadocs and migration guides for your exact running version, especially when creating custom revision entities, configuring audit strategies, or handling lazy associations.

---

## 1. Quick Answer: Three Mechanisms Answer Three Different Questions

| Question | Envers | Event Sourcing | Compliance Audit Log |
| --- | --- | --- | --- |
| "What value did Order#10 have before the edit?" | Very suitable | Can reconstruct by replay | Possible, if log stores enough data |
| "Why was the Order paid?" | Does not necessarily know | Business event can explain | Records actor/reason/decision, if designed |
| "Can state be recomputed from scratch?" | Not its design goal | Central principle | Not by default |
| "Who read this sensitive record?" | Does not track normal SELECTs | Does not auto-track reads | Must be logged by access audit mechanism |
| "Who tried to edit yet was denied?" | No entity change usually means no revision | Usually no successful domain event | Can/sometimes must log failed attempts too |
| "Is there proof records were not edited by a DBA?" | Not guaranteed automatically | Not guaranteed automatically | Needs integrity protection controls |
| "Can the write transaction roll back?" | Audit row normally rolls back with entity | Event append also has transaction semantics | Failure/security logs may need independent writes |
| "What is the source of truth?" | Usually current entity tables | Event stream | Depends on evidence scope; not domain state source by default |

**Practical rule:** before choosing a technology, rewrite the requirement as a verifiable question instead of using the generic word "audit".

## 2. Three Data Layers in an Application

A system may have this architecture:

```mermaid
flowchart TB
    C["Command / API request"] --> S["Application service"]
    S --> E["Hibernate Entity / Current state"]
    E --> V["Envers *_AUD + REVINFO"]
    S --> O["Transactional outbox / Domain events"]
    O --> P["Broker / Consumers / Read models"]
    C --> L["Security / compliance audit events"]
    S --> L
    L --> I["Protected audit storage / SIEM / Archive"]
```

This diagram shows a **combined system**, not a mandatory pattern for every application.

- Entity tables hold **current state**.
- Envers tables hold **revision history of audited entities**.
- The event store holds **business events** if the architecture chooses event sourcing.
- Outbox can reliably deliver domain/integration events to a broker; using outbox alone **does not mean the system is event-sourced**.
- Security/compliance logs store **interaction, access, and outcome evidence** per control requirements.

A simple design may only need entity tables and Envers. A financial system or one with strict traceability rules may need both dedicated audit logs and an event-oriented architecture.

## 3. Basic Vocabulary

### Current State

Current state queried directly from the business table, for example:

```sql
SELECT id, status, total_amount
FROM purchase_orders
WHERE id = 10;
```

### Revision

A change milestone recorded by Envers with a **revision number** and related metadata. Multiple audited entities modified in the same transaction typically share one revision.

### Audit Row

A record in an entity's audit table, such as `purchase_orders_AUD`. It carries the entity's state at the corresponding revision per storage strategy.

### Domain Event

A **business event that has occurred**, carrying domain meaning, such as `PaymentCaptured`, `OrderCancelled`, or `CreditLimitChanged`.

### Event Stream

A sequence of events for an aggregate/stream identity, appended in order under concurrency rules.

### Projection/Read Model

Data built from an event stream or queries to serve reads. In event sourcing, current state is typically the result of replay or snapshot+replay.

### Compliance/Security Audit Record

Information usable as evidence: actor, action, resource, time, outcome, reason, source, correlation ID, and provenance/integrity metadata.

**Revision**, **domain event**, and **audit record** are not three names for the same object.

## 4. Running Example: An Order Gets Paid

Suppose an order has:

```text
Order ID: 10
Status: DRAFT
Total: 250.00 USD
```

A payment request leads to:

```text
DRAFT -> PAID
Payment reference: pay_abc_123
Actor: user-42
Request: req-9fe
```

Three ways to record the information:

**Envers** might store:

```text
REV=102, REVTYPE=MOD
order_id=10, status=PAID, total_amount=250.00
```

**Event sourcing** might store:

```json
{
  "eventId": "evt-1002",
  "streamId": "order-10",
  "streamVersion": 7,
  "eventType": "PaymentCaptured",
  "schemaVersion": 2,
  "payload": {
    "paymentId": "pay_abc_123",
    "amount": "250.00",
    "currency": "USD"
  }
}
```

**Audit log** might store:

```json
{
  "auditEventId": "audit-88",
  "actorId": "user-42",
  "action": "order.capture-payment",
  "resourceId": "order-10",
  "requestId": "req-9fe",
  "outcome": "SUCCESS",
  "occurredAt": "2026-11-15T07:10:00Z",
  "policyVersion": "payments-v3"
}
```

These values are **illustrative** data. A real compliance record needs appropriate schema, access control, time source, integrity controls, retention, and validation.

The biggest difference: Envers shows **how state changed**; event sourcing records **which business fact caused state to change**; an audit log aims to prove **who/what source performed which action and in what context**.

---

## 5. At Which Layer Does Envers Operate?

Hibernate Envers is a history extension module for JPA/Hibernate entities.

When an entity/field is marked `@Audited` and modified through an ORM lifecycle supported by Envers, Envers writes history into audit tables within the corresponding transaction unit.

Example:

```java
import jakarta.persistence.*;
import org.hibernate.envers.Audited;
import org.hibernate.envers.NotAudited;

import java.math.BigDecimal;

@Entity
@Audited
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(nullable = false)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @NotAudited
    private String ephemeralUiHint;

    protected PurchaseOrder() {}

    public OrderStatus getStatus() {
        return status;
    }

    public void markPaid() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only DRAFT orders can be paid"
            );
        }

        status = OrderStatus.PAID;
    }
}
```

In this example:

- The entity is audited via `@Audited`.
- `status`, `totalAmount`, and other audited properties can have historical states.
- `ephemeralUiHint` is not audited by Envers due to `@NotAudited`.
- No domain event type or event stream is required just for Envers to work.

**Envers is a mechanism for storing ORM-managed state history**, not a service logging every operation against the database.

## 6. Envers Dependency Must Match Hibernate ORM

With Hibernate ORM 6/7, the standard artifact is:

```kotlin
dependencies {
    implementation("org.hibernate.orm:hibernate-envers")
}
```

When using an appropriate Spring Boot BOM/dependency management, versions are centrally managed. If declaring versions manually, `hibernate-envers` and `hibernate-core` must be compatible, usually the same release line.

With Hibernate 5, dependency coordinates and namespaces may differ. Do not mix `hibernate-envers` 5.x with `hibernate-core` 6.x.

Enabling Envers does not mean Hibernate automatically audits all entities: actual mappings/components must be configured per the tech stack in use. In production applications, audit table schemas should be created via controlled migrations rather than unreviewed `hbm2ddl.auto=update`.

## 7. Which Tables Does Envers Create?

With default mappings, you may see:

```text
purchase_orders          -- current state table
purchase_orders_AUD      -- audited state history
REVINFO                  -- revision metadata
```

Actual names can be customized via annotations/properties and naming strategies.

An audit row typically has:

| Column | Role |
| --- | --- |
| `id` | Identifier of the audited entity |
| `REV` | Revision number |
| `REVTYPE` | Change type: add, modify, delete |
| `status` | Entity status value at the revision |
| `total_amount` | Audited property value |
| Other columns | States of audited properties per mapping |

The revision metadata table can contain:

| Column | Role |
| --- | --- |
| `REV` | Revision identifier |
| `REVTSTMP` | Revision timestamp |
| Additional properties | Actor, tenant, correlation ID... if using a custom revision entity |

This is a conceptual structure. With complex associations/mappings, Envers can generate additional audit join tables; column names, keys, and indexing depend on schema/mapping.

### `REVTYPE`

Envers enum values:

- `ADD`: entity was added.
- `MOD`: entity was modified.
- `DEL`: entity was deleted.

Do not read `REVTYPE=MOD` as "PaymentCaptured". It only states there was an **entity modification**, without explaining the domain cause.

## 8. One Revision Is Not Synonymous with One API Request

Inside a transaction:

```java
@Transactional
public void payOrder(Long orderId) {
    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId
    );

    order.markPaid();

    Payment payment = new Payment(orderId);
    em.persist(payment);
}
```

If both Order and Payment are audited, Envers can write multiple audit rows sharing **the same revision number** for audited changes within the transaction.

One request can initiate multiple transactions; one transaction can handle multiple commands; the system can run background jobs untied to any HTTP request.

Hence never infer:

```text
1 HTTP request = 1 revision = 1 domain event
```

These are distinct boundaries.

### Revision Timestamp Is Not Guaranteed Legal Timestamp

Revision timestamps typically reflect when Hibernate created the revision metadata, not by default the **verified real database commit time** or "when the user clicked the button".

If commit ordering, transaction IDs, trusted time sources, or certified timestamps are needed, design them separately.

## 9. Reading an Entity at a Specific Revision

Envers provides `AuditReader`:

```java
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;

AuditReader reader = AuditReaderFactory.get(entityManager);

PurchaseOrder oldOrder = reader.find(
    PurchaseOrder.class,
    orderId,
    revisionNumber
);
```

Meaning: read PurchaseOrder's historical state at the requested revision, if the entity existed at that revision per Envers semantics.

`reader.find(...)` **does not** undo past transactions. Results serve for reading, comparing, and constructing historical DTOs.

To list revisions:

```java
List<Number> revisions = reader.getRevisions(
    PurchaseOrder.class,
    orderId
);
```

Revision numbers can be used to build a "View change history" screen.

### History Is Not a Self-Explaining "Before/After" Record from Envers

You can compare state at prior and subsequent revisions:

```java
PurchaseOrder before = reader.find(
    PurchaseOrder.class, id, revBefore
);

PurchaseOrder after = reader.find(
    PurchaseOrder.class, id, revAfter
);
```

Yet the reason for the state transition, which command was sent, external payment references, or actor are not necessarily inside those two snapshots.

## 10. Querying History and Change Types

You can query revisions via `AuditQuery`:

```java
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;
import org.hibernate.envers.RevisionType;
import org.hibernate.envers.query.AuditEntity;

AuditReader reader = AuditReaderFactory.get(em);

@SuppressWarnings("unchecked")
List<Object[]> changes = reader.createQuery()
    .forRevisionsOfEntity(
        PurchaseOrder.class,
        false, // returns entity + revision metadata + revision type
        true   // include deleted revisions
    )
    .add(AuditEntity.id().eq(orderId))
    .addOrder(AuditEntity.revisionNumber().asc())
    .getResultList();

for (Object[] change : changes) {
    PurchaseOrder snapshot = (PurchaseOrder) change[0];
    Object revisionMetadata = change[1];
    RevisionType type = (RevisionType) change[2];

    // Map snapshot + type + metadata into a history DTO.
}
```

When `selectEntitiesOnly=false`, Envers returns tuples of entity snapshot, revision entity, and revision type per the query API.

An audit trail screen requires pagination and bounding: never return all history of an aggregate with millions of revisions in a single request.

### Query by Revision or by Wall-Clock Time?

`REV` is a logical revision number. You can look up revisions by time via AuditReader/revision metadata, yet never assume revision timestamps equal commit timestamps or maintain perfect chronological ordering across all nodes.

If reports demand when the business event took effect (*effective time*), store that attribute separately.

## 11. Audit Strategy: Default and Validity

Envers has two common audit strategies.

| Strategy | How Validity Is Represented | Trade-Off |
| --- | --- | --- |
| `DefaultAuditStrategy` | Find audit row with highest revision not exceeding queried revision | Simple writes; as-of queries may use subqueries |
| `ValidityAuditStrategy` | Record start and end revisions for each validity interval | As-of queries can be simpler/faster; writes must update prior audit row |

### Default

Concept:

```text
Order#10:
REV 1: DRAFT
REV 4: CONFIRMED
REV 9: PAID

At REV 6 -> CONFIRMED
```

Envers must pick the closest audit row not exceeding `REV=6` and check deletion semantics.

### Validity

Concept:

```text
REV_START=1, REV_END=4: DRAFT
REV_START=4, REV_END=9: CONFIRMED
REV_START=9, REV_END=NULL: PAID
```

The DB can locate the revision interval containing the queried point.

Hibernate-specific configuration:

```properties
spring.jpa.properties.org.hibernate.envers.audit_strategy=org.hibernate.envers.strategy.ValidityAuditStrategy
```

Check property/class names and schema per version. Switching from Default to Validity when audit tables already contain data is not just changing a property: migrating/backfilling `REVEND` and indexes may be necessary.

**Do not pick Validity merely believing it is "more legally compliant".** It is a storage/query trade-off, not a higher level of evidence.

## 12. Does Envers Store State or Deltas?

Envers typically stores the state of audited properties at revisions. By default it does not store a business event containing behavior, reason, and all command inputs.

Example:

```text
REV 30: status=DRAFT, total=250
REV 31: status=PAID,  total=250
```

From these two rows you can deduce `status` changed, yet cannot deduce:

- Was payment by card or bank transfer?
- How many retries occurred?
- What result did the payment gateway return?
- Which user approved?
- Did payment succeed before or after reserving inventory?
- Why did business rules allow the status transition?

Some info can be added via revision metadata or entity fields, yet **audit snapshots do not inherently carry full causal domain semantics**.

### Modification Flags

Envers supports modification flags on properties, for example:

```java
@Audited(withModifiedFlag = true)
@Entity
public class PurchaseOrder {
    // ...
}
```

You can query whether a property changed via an API such as:

```java
reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.property("status").hasChanged());
```

This helps tell which field changed, without turning a snapshot into a `PaymentCaptured` event. Flag column names and query support depend on mapping/configuration.

## 13. Adding Actor, Request ID, and Reason to Envers

Envers's default revision metadata **does not automatically know authenticated user, ticket, or change intent**. You can extend the revision entity with `@RevisionEntity` and `RevisionListener`.

Structural example:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

import org.hibernate.envers.DefaultRevisionEntity;
import org.hibernate.envers.RevisionEntity;

@Entity
@Table(name = "app_revision")
@RevisionEntity(ActorRevisionListener.class)
public class AppRevision extends DefaultRevisionEntity {

    @Column(name = "actor_id", length = 128)
    private String actorId;

    @Column(name = "request_id", length = 128)
    private String requestId;

    public String getActorId() {
        return actorId;
    }

    public void setActorId(String actorId) {
        this.actorId = actorId;
    }

    public String getRequestId() {
        return requestId;
    }

    public void setRequestId(String requestId) {
        this.requestId = requestId;
    }
}
```

Revision listener:

```java
import org.hibernate.envers.RevisionListener;

public class ActorRevisionListener
        implements RevisionListener {

    @Override
    public void newRevision(Object revisionEntity) {
        AppRevision revision = (AppRevision) revisionEntity;

        revision.setActorId(
            AuditContext.currentActorIdOrSystem()
        );

        revision.setRequestId(
            AuditContext.currentRequestIdOrNull()
        );
    }
}
```

`AuditContext` in the example is **an adapter the application must implement**; it is not a Hibernate class. It can integrate Spring Security/context propagation per the application's contract.

### Mandatory Notes

- The revision listener can be called during transaction/flush lifecycle; do not assume it executes right when the controller begins.
- Request context and thread-locals may **not exist** in scheduled jobs, async tasks, or message consumers.
- Actor ID must come from an authenticated/authorized source; never trust arbitrary client-sent values.
- One revision covers multiple entity changes in the same transaction, so revision-level metadata cannot substitute for per-operation actors if one transaction serves multiple actors (a design best avoided).
- Never send emails, Kafka messages, or call remote services from `newRevision(...)`.
- If actor/context is missing in a compliance-sensitive action, have a policy to block or flag the error; never silently write `"unknown"` and treat compliance as met.

Custom revision metadata makes Envers history more useful, yet still does not create **immutable, complete evidence** for compliance auditing.

## 14. Envers Does Not Record SELECT/Read Access

Envers primarily observes state changes of audited entities through the ORM. A read-only request:

```java
@Transactional(readOnly = true)
public CustomerDto viewCustomer(Long id) {
    Customer customer = em.find(Customer.class, id);
    return mapToDto(customer);
}
```

does not cause Envers to create a revision simply because someone viewed a record.

In systems requiring:

- Who viewed salary data?
- Who exported the customer list?
- Who downloaded medical records?
- Who viewed another tenant's data?
- How many read requests were denied?

you need a dedicated **access audit** at the API/security/query boundary, not just `@Audited`.

### Auditing Reads Is Even Harder Than Auditing Writes

A single SQL SELECT can return thousands of rows. Statement-level DB audits know the query yet may not know which fields the app exposed after applying authorization/filters. API audits know the user and endpoint yet may lack all returned IDs.

Define evidence granularity:

- Request/resource-level.
- Record-level.
- Field-level or category-level.
- Export/bulk retrieval.
- Administrative data access.

Storage costs, privacy, and log protection vary dramatically across these levels.

## 15. Envers Does Not Capture Every Database Write Path by Default

Several update paths bypass the entity lifecycle:

- JPQL/HQL bulk UPDATE/DELETE.
- Native SQL via `EntityManager.createNativeQuery` or `Session.doWork`.
- Plain JDBC.
- Database triggers.
- External ETL/imports running outside Hibernate.
- Other services writing to the shared database.
- DBA/manual SQL.
- Stored procedures with side effects.

Example:

```java
em.createQuery(
    "update PurchaseOrder o " +
    "set o.status = :newStatus " +
    "where o.status = :oldStatus"
)
.setParameter("newStatus", OrderStatus.CANCELLED)
.setParameter("oldStatus", OrderStatus.DRAFT)
.executeUpdate();
```

Bulk HQL DML executes directly against the database and **does not mean Envers writes per-entity revisions as when updating managed entities**.

If the application uses bulk DML, never advertise that "Envers tracks every change in the table" unless the system has a complementary mechanism auditing those write paths.

### Why Is This a Design Limit?

Envers integrates with Hibernate persistence events to know which entities changed. An SQL UPDATE with a complex predicate can affect millions of rows without Hibernate materializing each entity. To capture complete database-level history, DB triggers, CDC, temporal tables, or another auditing solution may be needed.

Even when using DB triggers/CDC, you still must address actor identity, integrity, completeness, and compliance semantics.

## 16. Envers and Transaction Rollback

If inside a transaction:

```java
@Transactional
public void cancelOrder(Long id) {
    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        id
    );

    order.cancel();

    throw new BusinessException("Cannot complete");
}
```

and the outer transaction rolls back per policy, both entity changes and Envers audit writes belonging to that transaction normally roll back.

This is desirable for **committed state history**: no revision is saved showing a DB change that never succeeded.

Yet for **compliance/security**, rejected requests or failed transactions may still require evidence:

```text
User X tries to cancel Order#10
Authorization: DENIED
Entity state: unchanged
Envers revision: none
Security audit event: may be mandatory to record
```

Therefore, do not depend on Envers to log unsuccessful attempts.

### Do Not Write Compliance Audits "in the Same Transaction" Expecting Them to Survive Rollback

If you call `auditRepository.save(...)` inside the business transaction and the transaction rolls back, that audit record can disappear too.

For failure/denial logging, use a write mechanism with appropriate failure isolation/acknowledgement, such as an audit pipeline independent of the rejected action, with durability and error monitoring.

Conversely, for `OrderPaid` success audits, publishing them **before commit** into an independent pipeline is also dangerous because it can record a success event for a transaction that later rolls back. Separate **attempts** from **committed outcomes**.

---

## 17. What Is Event Sourcing?

Event sourcing is a persistence architecture where **the sequence of domain events that occurred** is the source of truth for aggregate state.

Instead of:

```sql
UPDATE purchase_orders
SET status = 'PAID'
WHERE id = 10;
```

being the sole source of truth, the system appends a domain fact:

```text
OrderPlaced
LineAdded
PaymentAuthorized
PaymentCaptured
```

Current state can be computed by applying events sequentially.

```mermaid
flowchart LR
    A["Command: CapturePayment"] --> B["Domain logic / aggregate"]
    E["Event store"] --> B
    B --> N["New event: PaymentCaptured"]
    N --> E
    E --> P["Projection builder"]
    P --> R["Current order read model"]
```

In principle, the event store is the **authoritative record**; current-state tables are projections/caches/read models rebuildable from event history (provided events and necessary dependencies are preserved completely).

### "Events" Here Must Carry Business Meaning

```text
Good:
PaymentCaptured(paymentId, amount, currency)
OrderCancelled(reason)
AddressChanged(old/new or meaningful new address)

Weak:
OrderRowUpdated
FieldStatusSetToPaid
EntityDirty
```

Technical shapes are not necessarily wrong, yet if an event store only stores "entity updated" with serialized snapshots and no semantics, the main value of event sourcing diminishes sharply.

## 18. Restoring an Aggregate from Events

A heavily simplified Java model:

```java
sealed interface OrderEvent
        permits OrderOpened, PaymentCaptured,
                OrderCancelled {}

record OrderOpened(
    long orderId,
    BigDecimal totalAmount
) implements OrderEvent {}

record PaymentCaptured(
    String paymentId
) implements OrderEvent {}

record OrderCancelled(
    String reason
) implements OrderEvent {}
```

Domain state:

```java
public final class OrderState {

    private boolean exists;
    private boolean paid;
    private boolean cancelled;
    private BigDecimal totalAmount;

    public void apply(OrderEvent event) {
        if (event instanceof OrderOpened opened) {
            exists = true;
            totalAmount = opened.totalAmount();
        } else if (event instanceof PaymentCaptured) {
            paid = true;
        } else if (event instanceof OrderCancelled) {
            cancelled = true;
        } else {
            throw new IllegalArgumentException(
                "Unsupported event: " + event
            );
        }
    }

    public static OrderState from(
            List<OrderEvent> events) {
        OrderState state = new OrderState();

        for (OrderEvent event : events) {
            state.apply(event);
        }

        return state;
    }
}
```

This pattern illustrates replay, **not a complete production state machine**. It omits ordering checks, "cannot pay a cancelled order", event IDs, schema evolution, aggregate versioning, or multiple currencies.

### Command ≠ Event

- Command: "Pay the order".
- Domain event: "Payment was successfully captured".

A command can be rejected, producing no success event. Or one command can emit multiple domain events in the same transaction.

## 19. Event Stores Must Have Append and Concurrency Contracts

An event stream usually stores:

| Field | Role |
| --- | --- |
| `event_id` | Event identifier supporting deduplication |
| `stream_id` | Aggregate/stream identifier |
| `stream_version` | Position/version in stream |
| `event_type` | Domain fact type name |
| `schema_version` | Payload version |
| `payload` | Data needed for replay/consumption |
| `metadata` | Actor/correlation/causation per contract |
| `recorded_at` | Storage timestamp per chosen clock source |

Conceptual DDL example:

```sql
CREATE TABLE order_events (
    event_id VARCHAR(80) PRIMARY KEY,
    stream_id VARCHAR(80) NOT NULL,
    stream_version BIGINT NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload_json TEXT NOT NULL,
    recorded_at TIMESTAMP NOT NULL,
    UNIQUE (stream_id, stream_version)
);
```

This is an **illustrative schema**. Production event stores also need metadata, indexes, retention/partitioning, payload serialization, uniqueness/idempotency, atomic append, and multi-tenant safeguards.

### Optimistic Concurrency

Suppose stream `order-10` is at version 7. Two concurrent commands attempt to append version 8:

```text
Command A: expectedVersion=7
Command B: expectedVersion=7
```

Only one append should succeed; the other command must reload/re-evaluate business invariants or report conflict.

Do not solve this by reading `MAX(stream_version)+1` and INSERTing without uniqueness/transaction protocols. A unique index is the final guardrail, while applications need expected-version checks and proper retry policies.

## 20. Replay Differs from Reading Envers Snapshots

**Envers:**

```text
REV 10 -> OrderState {DRAFT, 250}
REV 20 -> OrderState {PAID, 250}
```

To read state at REV 20, query the corresponding history row.

**Event sourcing:**

```text
OrderOpened(250)
LineAdded(...)
PaymentAuthorized(...)
PaymentCaptured(...)
    |
    v
apply all events in order
    |
    v
OrderState {PAID, 250}
```

Differences:

- Envers holds **historical state snapshots/revisions** after ORM changes.
- Event sourcing holds **facts and state transition logic**.
- Event sourcing can recompute read models for new projections, provided events hold enough info.
- Envers can compare field changes, yet does not guarantee sufficient domain semantics to re-run the business model.

### Never "Replay Side Effects" Carelessly

When rebuilding event-sourced state, `apply(event)` must be a deterministic state transformation and **must not send emails, call payment gateways, or ship goods** again.

Side effects belong at command/workflow boundaries or idempotent projection consumers. Replaying events recomputes state, not re-executing external world actions.

## 21. Snapshots in Event Sourcing Do Not Eliminate the Event Store

Long event streams can make replaying from the start slow. Event-sourced systems often create snapshots:

```text
Snapshot at streamVersion=10,000
  + Events 10,001..10,123
  = Current state at 10,123
```

Snapshots are a **recovery optimization**, not a replacement for event history in systems requiring a complete event store.

Store:

- Snapshot schema version.
- Last included event version.
- Aggregate type/identity.
- Checksum/validation if design requires.
- Invalidation policy when business rules/upcasters change.

If snapshots are missing/corrupt, the system should still recover from valid events within committed retention bounds.

## 22. Event Sourcing Carries High Development and Operational Cost

Do not introduce event sourcing into every CRUD service merely to get history.

Costs include:

- Designing durable, domain-meaningful event types.
- Expected-version optimistic concurrency.
- Idempotency and duplicate event handling.
- Event schema evolution/upcasters.
- Snapshot/replay performance.
- Read projections and eventual consistency lag.
- Rebuilding projections after logic changes.
- Event ordering, partitioning, and causal relationships.
- GDPR/privacy, retention, and erasure rights in append-only streams.
- Monitoring corrupt streams, missing events, and replay drift.
- Independent evidentiary auditing if compliance requires it.

For an internal management app that only needs "view record values before an update", Envers is usually smaller and more beneficial than rewriting all persistence around event sourcing.

## 23. Domain Events in CRUD Do Not Equal Event Sourcing

A service can store current entities:

```java
@Transactional
public void markPaid(Long orderId) {
    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId
    );

    order.markPaid();

    outbox.save(
        PaymentCapturedEvent.of(orderId)
    );
}
```

If `purchase_orders` remains **the source of truth**, while `PaymentCapturedEvent` only notifies other systems, this is a CRUD + domain/integration events + outbox architecture — **not event sourcing** in the full sense.

### Do Not Equate Event-Driven Architecture with Event Sourcing

| Event-Driven | Event-Sourced |
| --- | --- |
| System emits/receives events to coordinate services | Event stream is the source of truth to rebuild state |
| State may live in traditional CRUD tables | Current state is derived from events |
| Event retention can be short or per integration policy | Events must be retained long enough to rebuild per contract |
| May not replay state | Replay/rebuild is a core capability |
| Easy to add to a CRUD service | Requires changing how persistence is modeled |

A system can be **both event-driven and event-sourced**, yet the two labels are not interchangeable.

## 24. Can Envers Coexist with Event Sourcing?

Yes, provided you know what each stores to avoid pointless duplication.

An event-sourced system can:

- Store events as the source of truth.
- Build projections into relational tables.
- Use Hibernate to read/write projections.
- Use Envers on certain projection tables if needing history of how a projection was updated.

However, Envers history on a projection **is not the original source of truth**. Rebuilding projections from events can alter or multiply projection audit entries depending on how rebuilds run. You may need to disable auditing during replay or distinguish rebuild revisions from business changes.

Conversely, a CRUD system with Envers can emit business events without thereby becoming event sourcing.

### Choose One Canonical Source of Truth

Never have two competing sources of truth:

```text
Order table says PAID
Event stream says CANCELLED
Both treated as canonical
```

Explicitly designate for each aggregate whether the event store or current-state DB is canonical; the other updates as a projection/derived view with reconciliation.

---

## 25. What Is a Compliance Audit Log?

In this lesson, a *compliance audit log* is a system recording evidence to satisfy requirements set by the organization, customers, industry, or law.

It differs from **application debug logs**:

```text
DEBUG: findById(10) took 7 ms
```

and differs from **Envers revisions**:

```text
REV 20, Order status=PAID
```

An audit record may need:

```text
Actor:
  user, service account, role, session identity

Action:
  read/modify/delete/export data, approve, login, change roles

Target:
  resource type and ID, tenant or data scope

Context:
  request ID, IP/client context per policy,
  business reason, approval/ticket reference

Time:
  event time, recorded time, time source

Outcome:
  SUCCESS / DENIED / FAILED / PARTIAL

Evidence:
  changed fields or before/after hashes per policy,
  revision/transaction correlation,
  integrity metadata

Control:
  retention, access control, tamper resistance, search/recovery
```

**Not every system needs all fields above.** Actual schemas depend on specific policies; logging excessive sensitive data is itself a security and privacy risk.

## 26. Recording Actions That Do Not Modify Entities

Events Envers does not automatically record yet compliance may mandate:

| Action | Modifies a JPA Entity? | Might Need Separate Audit Log? |
| --- | --- | --- |
| Failed login | No | Yes |
| Viewing customer profile | No | Yes if policy requires |
| Downloading report containing PII | Probably not | Yes |
| Changing access roles | Possibly yes | Yes, including actor and approval |
| Request denied due to missing permission | No | Yes |
| Querying data via DBA SQL console | Bypasses Hibernate | Yes, via DB/security tooling |
| Changing security configuration | Not necessarily via entity | Yes |
| Sending payment command then timing out | Transaction may not commit | Yes, with distinct outcome |
| Background job processing data | Possibly yes | Yes if policy scope requires |
| Creating/editing account via service | Possibly yes | Can combine Envers and security audit |

Thus "we put `@Audited` on all entities" **is not enough** to claim all audit requirements are met.

## 27. Audit Log Integrity Is an Operational Property

An `audit_log` table in the same database as the application can help, yet if the application account or DBA has UPDATE/DELETE privileges on audit rows, it is not self-proving tamper-resistant evidence.

Control layers that may be needed:

- **Append-only access policy:** the application can only append, never modify or delete.
- **Separation of duties:** application operators lack permission to delete evidence logs.
- **Protected storage:** object storage with retention locks/WORM.
- **Secure transport:** TLS and authentication between producer and collector.
- **Integrity protection:** hash chains, HMAC/signatures, or external timestamps/anchors if threat models require.
- **Centralization:** collect logs from app, DB, gateway, identity provider, and infrastructure.
- **Monitoring:** alert on lost heartbeats, log gaps, producer errors, or integrity mismatches.
- **Backup/retention:** separate backups, restore testing, deletion policies aligned with legal rules.
- **Auditing log access:** who views/exports the audit records themselves.

No single tool provides all these layers automatically.

### The Threat Model Must Be Defined

Preventing an app employee from editing logs is one level. Protecting against a high-privilege DBA or a compromised cloud administrator is another. A hash chain stored in the same DB can be recomputed by someone controlling the entire DB. Detecting that requires **anchors/attestation outside the mutable trust boundary**, paired with independent verification.

## 28. Hash Chains Do Not Automatically Prove Logs Are Complete

Conceptual example:

```text
H0 = trusted initial anchor
H1 = HASH(H0 || canonicalize(record1))
H2 = HASH(H1 || canonicalize(record2))
H3 = HASH(H2 || canonicalize(record3))
```

If someone alters record2 without updating the chain, integrity checks detect it.

However:

- Anyone with write access to the whole chain can recompute it if there is no external anchor/key protection.
- If an event **was never recorded**, the hash chain cannot know it happened in the real world.
- Without stable canonical ordering, verification breaks.
- Timestamps generated by a compromised host do not automatically become trusted time.
- Plain hashes do not prove who created the event; identity/signatures or other evidence are needed.

**Tamper-evident**, **tamper-resistant**, **complete**, **authentic**, and **legally admissible** are distinct requirements. Never collapse them into one `"audit=true"` checkbox.

## 29. Is Envers Tamper-Resistant?

Envers stores inside the database. It does not automatically prevent:

- A DBA editing/deleting audit tables.
- A migration script wiping out history.
- An application superuser deleting audit rows.
- An entity update outside the ORM lacking an audit row.
- Audit entries going missing because a producer failed.
- Lack of digital signatures/independent timestamping.
- Immutable retention across legal timeframes.
- Independent third-party chain verification.

You can layer DB privileges, backups, CDC, exports, protected storage, and monitoring to strengthen Envers. Yet **Envers alone** should be evaluated as an **ORM history feature**, not a complete compliance solution.

## 30. Is Event Sourcing Automatically Tamper-Resistant?

Event sourcing is often described as *append-only*. Yet "the application only appends" differs from "storage prevents edits/deletions by privileged accounts".

An event store written into an SQL table by admin credentials can still be altered.

To use an event store as part of compliance evidence, you may need:

- Privilege models and append-only enforcement.
- Event IDs, sequences, optimistic concurrency.
- Integrity checks and external anchors.
- Backups/protected archives.
- Policy-aligned retention.
- Reconciliation with external sources.
- Recording attempts/reads/denied actions absent from the domain event store.

**Business source of truth** does not automatically equal **complete security evidence source**.

## 31. A Centralized Audit Log Layer Can Combine Three Sources

An architecture can ingest:

```text
Hibernate/Envers change notifications
Business domain/integration events
HTTP gateway authorization events
Identity provider login/MFA events
Database access/change logs
Infrastructure/admin actions
           |
           v
Audit normalization / correlation
           |
           v
Protected storage + search + monitoring
```

Each source has different coverage.

For example, the Envers record says Order moved `DRAFT → PAID`. The payment event says payment capture succeeded. The API security audit says the action by `user-42` was permitted. Correlated by `requestId`/`correlationId`/`transactionId`, the system supports thorough investigations.

Still, correlation does not create absolute causal ordering. Sequence/version/time models and clock-skew handling are needed to avoid misordering events across services.

## 32. A Dedicated AuditRecord Model

Example DTO for an audit pipeline:

```java
import java.time.Instant;
import java.util.Map;

public record SecurityAuditRecord(
    String auditId,
    String actorId,
    String action,
    String resourceType,
    String resourceId,
    String tenantId,
    String requestId,
    String outcome,
    Instant occurredAt,
    Instant recordedAt,
    Map<String, String> attributes
) {}
```

This is an illustrative model, not yet sufficient for every compliance mandate and lacking integrity metadata.

### Why Have Both `occurredAt` and `recordedAt`?

- `occurredAt`: when the emitter says the action occurred.
- `recordedAt`: when the audit collector ingested/stored the event.

These two timestamps diverge under queue/network delays.

If high evidentiary time accuracy is required, establish clock synchronization, trusted timestamping, and explicit provenance. Never rely on `Instant.now()` on an arbitrary host as an infallible time source.

### Data in `attributes` Must Have an Allowlist

Never log entire HTTP request bodies or entity JSON unconditionally: they can contain passwords, tokens, card numbers, personal data, or trade secrets.

Enforce explicit schemas, masking/redaction, and data classification.

## 33. Saving Success Audits After Commit: The Dual-Write Problem

Suppose:

```text
1. Commit Order = PAID in DB.
2. Send audit message to external system.
```

If the process crashes between steps 1 and 2, Order is PAID yet the audit event can be lost.

If you swap the order:

```text
1. Send audit message "Order paid".
2. Commit Order.
```

and the DB transaction rolls back, the audit pipeline falsely records "Order paid".

This is the **dual-write problem**.

### Transactional Outbox

A common solution when messages must reflect committed changes:

```text
In the same DB transaction:
    UPDATE orders SET status=PAID
    INSERT INTO outbox(eventType, payload, correlationId)
COMMIT

After commit:
    Relay reads outbox -> publishes audit/business event
    Mark delivered/retry
```

The outbox row commits alongside the entity change, preventing success events from publishing before commit and preventing lost publication intent after commit when the relay has durability/retries.

However:

- Relays can publish **at least once**, so consumers must be idempotent.
- A success event does not cover requests denied before reaching a transaction.
- Outbox still needs permissions and its own lifecycle.
- It does not automatically provide WORM, retention, or forensic integrity.

**Outbox is a delivery consistency mechanism**, not synonymous with event sourcing or a full compliance solution.

## 34. How to Record Failed Attempts

When a request is denied before a business transaction:

```java
if (!authorization.canApprove(actor, orderId)) {
    auditPublisher.recordDeniedAttempt(
        actor,
        "order.approve",
        orderId
    );

    throw new AccessDeniedException(
        "Missing approval permission"
    );
}
```

`auditPublisher` is an application abstraction; its implementation must follow security policy.

Decisions required:

- If writing the audit fails, reject the operation (*fail closed*)?
- For read-only actions, keep serving requests if the collector is unavailable?
- Is there a durable local queue or retry buffer?
- Under request abuse, rate-limit audit events to avoid DoSing logging infrastructure?
- How do you prove no log gaps occurred after an outage?
- Might PII leak into logs if exceptions carry raw inputs?

No single answer fits every industry. Still, failure logging needs semantics **independent** of rolled-back business transactions.

## 35. "Exactly Once" Does Not Come Automatically from Envers or Brokers

Inside one Hibernate transaction, Envers audit rows can be written atomically with entity updates per the DB transaction.

Once messages leave the DB:

- Producers can retry.
- Brokers can redeliver.
- Consumers can process and crash before acking.
- Two events from the same request can arrive out of network order.
- Clients can retry actions.

Therefore audit pipelines and event projections generally need:

- Unique `eventId`/`auditId`.
- Idempotent consumers.
- Deduplication/unique constraints.
- Ordering per aggregate/stream.
- Retries/backoff and dead-letter queues.
- Reconciliation/monitoring.

Never claim "exactly once end to end" merely because you use `@Transactional`, Envers, or Kafka transactions. Analyze every resource and consumer side effect.

## 36. Comparing State Recovery Capabilities

| Recovery Need | Envers | Event Sourcing | Compliance Log |
| --- | --- | --- | --- |
| View entity state at old revision | Directly | Replay up to event/version | Only if log holds sufficient data |
| Rebuild current state after losing projection table | Not a general guarantee | Yes, if stream complete and replay logic sound | Not its purpose |
| "Undo" a business operation | Needs domain command/compensation | Emit compensating event per business rule | Only records evidence |
| Restore multiple aggregates consistently | Needs transactions/schemas and historical relations | Needs global ordering/process model | Does not solve alone |
| Recover data after physical entity deletion | Historical revision may exist if unpurged | Yes if events retained | Depends on retention/payload |
| Restore old rules/calculation versions | Not automatically guaranteed | Needs versioned event schemas/rules or logic | Not automatically guaranteed |

### Envers "Restore" Should Never Be `persist(oldSnapshot)`

An entity read from history may hold IDs, associations, and states no longer valid under current schemas/domains.

To restore:

1. Read historical state.
2. Verify requester and permissions.
3. Compare with current state.
4. Validate current invariants/business rules.
5. Execute a **new command**/transaction applying permitted fields.
6. Record actor/reason and audit the restoration action.

Never copy a historical entity graph wholesale and call `merge` ignoring versions/concurrency/constraints.

## 37. Event Sourcing "Undo" Is Also Usually Compensation

A `PaymentCaptured` event that occurred should not be "erased from the past" just because a user requested a refund.

Instead:

```text
PaymentCaptured(paymentId, 250 USD)
PaymentRefunded(refundId, paymentId, 250 USD)
```

New state is derived from both facts.

This is a strength of event sourcing for domains with immutable facts and clear business compensations. Still, emitting compensation requires transactions, authorization, idempotency, and real side effects — not simply replaying events backward.

## 38. Is Querying "Who Did What?" with Envers Enough?

Suppose `actorId` is added to a custom revision entity.

You can query:

```text
Revision 110
actorId = user-42
Order#10 changed DRAFT -> PAID
```

That is helpful, yet questions remain:

- How was the user authenticated?
- Was there delegation on someone else's behalf?
- Which policy version approved the action?
- Was the request altered by a proxy?
- Is IP/client context trustworthy?
- Were there direct DB operations outside the ORM?
- Does anyone have permission to edit `app_revision`?
- Were DENIED requests logged?
- Are records retained for the required period and protected from deletion?

Envers metadata can be **one input** into an audit trail, without fulfilling all evidentiary requirements on its own.

## 39. When Is Using Envers Alone Reasonable?

Example: an internal product catalog management app:

- Admins edit name, description, suggested price.
- Need to see who changed which field and review previous values.
- No need to trace per-record read access.
- Changes go primarily through the ORM.
- No requirement for independent immutable evidence.
- Can manage audit tables/retention inside the database.

Then you can use:

- `@Audited` on entities needing history.
- `@NotAudited` on unnecessary or temporary sensitive fields.
- Custom revision metadata for actor/request.
- `AuditReader` to display history.
- Audits of bulk SQL/native writes, DB privileges, backups, and retention.

**A good-enough solution** does not require migrating the whole system to event sourcing or building a complex SIEM.

## 40. When Is Event Sourcing Worth Considering?

Signs:

- The domain naturally forms a clear sequence of decisions/events.
- State must be explained and reconstructed from business facts.
- Multiple distinct read models/projections need to be built from the same stream.
- Need to replay a processing history under new logic.
- Need full business history to investigate decisions.
- The team has the capability to manage schema evolution, replay, concurrency, and operational complexity.

Examples may include ledgers, complex workflows, orders with rich state transitions, or systems needing business-state simulation. Yet "having an audit requirement" alone is not reason enough to choose event sourcing.

### Ledger Warning

Event sourcing **does not automatically equal** an accounting ledger with balanced double-entry, reconciliation, and standard controls. A ledger is its own domain/constraint model. If using event sourcing for finance, you must still enforce specific invariants and regulatory controls.

## 41. When Is a Dedicated Audit Log Needed?

Evaluate seriously when requirements include:

- Recording and querying logins/failures/denied actions.
- Tracking access to sensitive data.
- Evidence of actor, approval, reason, and outcome.
- Storing logs beyond the edit/delete reach of application admins.
- Merging sources from apps, DBs, identity providers, and infrastructure.
- Retention/tamper evidence/forensic investigations.
- Exporting audit evidence within controlled scopes.

This does not mean all data must be **duplicated verbatim**. You can store references/hashes/correlation IDs and fetch Envers/event history under controls, provided reference data has matching retention and integrity.

## 42. Decision Table for Four Scenarios

| Scenario | Recommended Foundation | Additions When Needed |
| --- | --- | --- |
| Product management CRUD needing edit history | Envers | Actor revision metadata, access logging if mandated |
| Multi-event payment workflow with replay | Event sourcing or event-oriented domain per requirements | Envers on projections if helpful; compliance log for actions |
| Accessing sensitive records needing read and denial audits | Security/compliance audit log | Envers for content edits, DB audit for privileged access |
| Legacy system with relational source of truth needing integrations | CRUD + outbox | Envers for history; dedicated audit pipeline for controls |

Avoid choosing tech by labels like "enterprise", "advanced", or "audit-ready". Start with testable acceptance criteria.

---

## 43. What Should Be Recorded to Correlate Envers, Events, and Audit Records?

Useful correlation fields:

| Field | Meaning |
| --- | --- |
| `requestId` | Tracks an HTTP/API request |
| `correlationId` | Links a workflow across services |
| `causationId` | Which event/command caused this event |
| `actorId` | Executing person or service |
| `tenantId` | Tenant scope |
| `aggregateId` | Business object |
| `transactionId` or revision | Links transaction/Envers revision when present |
| `eventId` | Deduplication and lookup |
| `schemaVersion` | How to interpret payload |
| `policyVersion` | Applied authorization/decision policy |
| `occurredAt`/`recordedAt` | Distinguishes event time from ingestion time |

Not every record needs every field everywhere. Personally identifiable fields need access controls and retention aligned with policy.

### Do Not Rely Solely on Timestamps to Link Events

Two events occurring in the same millisecond can arrive in different orders due to network/clock skew. When causal relationships matter, use correlation/causation/stream versions/transaction mappings rather than merely sorting by `createdAt`.

## 44. Schema Evolution Differs Between Envers and Event Stores

### Envers

Audit tables typically carry columns corresponding to audited entity state.

When an entity adds `currency_code`:

- The live table needs migration.
- The `_AUD` table may need the corresponding column.
- Old historical rows do not automatically gain currency codes.
- Historical reports must distinguish legacy NULLs from business NULLs.
- If changing types/columns, new-version mappings and `AuditReader` must still read old-structured history.

Envers does not automatically guarantee all old history remains readable after every entity refactor. Migration strategies and integration tests on real audit data are needed.

### Event Sourcing

Events are immutable historical facts under versioned schemas:

```text
OrderPlaced v1 {amountCents}
OrderPlaced v2 {amount, currency}
```

Consumers need:

- Versioned upcasters/decoders.
- Never silently changing the meaning of an old event type.
- Ability to rebuild projections across all supported versions.
- Schema registries/contracts when using message formats.
- Policies retiring old event versions only when retention/migrations allow.

This is a long-term cost of event sourcing: event payload schemas cannot be treated as arbitrary JSON changed casually on every deploy.

## 45. Do Not Use `@Audited` Unconditionally on All Fields

An entity may contain:

- Password hashes or secret material.
- API tokens.
- Sensitive payment data.
- PII text.
- Large blobs/files.
- Derived values that can be recomputed.
- Temporary data needing no history.

If you attach `@Audited` to everything:

- Audit tables swell in size.
- Sensitive data gets copied into many places.
- Erasure/redaction rights become complicated.
- Retention/backups can hold PII longer than intended.
- History query systems gain larger attack surfaces.

Use `@NotAudited` or controlled mappings; consider storing hashes/references instead of raw content when appropriate, remembering low-entropy hashes can still allow value guessing.

### Same Applies to Sensitive Data in Event Streams

An append-only event store can hold PII long after the current-state DB deletes it. Apply data minimization, encryption/key management, tokenization, and deletion/restriction models matching applicable laws and policies.

Never promise "an event store never deletes anything" if the enterprise has legal data-erasure duties. Design so **immutability and data subject rights** are addressed within real threat models and compliance policies.

## 46. Retention: Keeping Everything Forever Is Not Always Good

Three kinds of data can have different retentions:

| Data | Retention Possibility | Risk |
| --- | --- | --- |
| Current-state entity | Per business lifecycle | Loses state upon deletion |
| Envers audit history | Per history needs and policy | Storage/PII growth, hard relational purging |
| Event source history | Per committed replay horizon | Payload evolution, privacy, long-term cost |
| Compliance/security logs | Per policy/legal mandate | Under-/over-retention, access rights, evidence integrity |

Do not invent one universal retention duration for every industry. Audit and legal obligations vary by region, data class, and contracts.

### Purging Audit History Requires Consistency Awareness

Arbitrarily deleting audit rows can break `AuditReader` for old revisions or corrupt history reconstruction. Use designed and tested lifecycle/archive/purge processes, especially with `ValidityAuditStrategy` or cross-revision links.

### Purging Event Stores Can Break Replay

If the application promises full replay from scratch yet purged early events, snapshots and retention policies must be redefined. Once events are gone, full rebuilds in the original sense are no longer guaranteed.

## 47. History Access Permissions Are Often More Sensitive Than Live Tables

Current-state tables may have removed old info, while audit history still keeps it. A user allowed to view Order today is not automatically allowed to view:

- Old partner prices.
- Addresses prior to customer deletion requests.
- Past HR records.
- Details of cancelled orders.
- Internal approvals and notes.
- Other people's actor identities.

The application needs authorization on **audit APIs**, not just CRUD APIs.

In multi-tenancy, querying Envers by entity ID must enforce tenant scope; never assume history caches/queries automatically know every request access rule.

### Audit UIs Should Not Return Historical Entities Directly

Use explicit DTOs:

```java
public record OrderHistoryDto(
    long revision,
    String status,
    BigDecimal totalAmount,
    String actorId,
    Instant revisionTime
) {}
```

Map historical data to DTOs inside an appropriate transaction, limiting fields and permissions. Avoid serializing raw entity history graphs, which may pull in sensitive associations or unexpected lazy data.

## 48. Linking Audited Entities with Non-Audited Associations

For example, `PurchaseOrder` is audited while `Category` is not audited. When querying Order at an old revision, an association pointing to current Category may not reflect Category at the historical point.

Hibernate Envers has `RelationTargetAuditMode.NOT_AUDITED` for relations to non-audited targets, e.g.:

```java
@Audited(
    targetAuditMode =
        RelationTargetAuditMode.NOT_AUDITED
)
@ManyToOne(fetch = FetchType.LAZY)
private Category category;
```

Apply appropriately to associations/targets matching your chosen mapping. When the target lacks history, accessed target values may reflect **current state**, not target state as-of the revision.

This is a critical distinction when building history:

```text
Order at REV 5 -> category_id=7
Category#7 today -> name="Home & Living"
Category#7 at REV 5 -> used to be "Furniture"
```

If Category is not audited, Envers cannot deduce the old name merely from linking to current Category.

### Need Graph-Wide Historical Consistency?

If a snapshot of "the whole aggregate as of REV 5" is required, audit the necessary entities/relationships and understand relation semantics, or design snapshot DTOs with data denormalized at write time. Never assume `reader.find(Order, REV5)` automatically yields a point-in-time consistent graph of every related entity.

## 49. Soft Delete and Hard Delete

With Envers:

- Hard delete via audited ORM lifecycle can create a `DEL` revision.
- Default config usually does not store full deleted entity state on the DELETE audit row.
- Setting `org.hibernate.envers.store_data_at_delete=true` changes delete-time storage, at extra storage cost.
- Soft delete is usually a status/flag UPDATE: Envers may see a MOD revision, not DEL.
- Bulk SQL DELETE outside Hibernate may produce no Envers history.

Do not read `REVTYPE=DEL` as "user deleted record for reason X". Explaining why requires domain commands/reasons and separate audit metadata.

### Restoring After Hard Delete

Even when Envers keeps a pre-deletion snapshot, recreating an entity can be blocked by unique constraints, FKs, deleted related data, or retention rules. "Restore" needs a dedicated application command evaluating current business validity.

## 50. History Accuracy: Multiple Updates in One Transaction

Suppose within the same transaction:

```java
order.setStatus(CONFIRMED);
order.setStatus(PAID);
entityManager.flush();
```

Envers may write the final state per ORM transaction/revision handling, rather than recording a separate revision for every setter call.

Even if Hibernate emits multiple SQL updates within one transaction, Envers still uses revision-level semantics, not guaranteeing one domain event per in-memory value change.

Event sourcing can record two distinct business facts if command/domain logic decides:

```text
OrderConfirmed
PaymentCaptured
```

Even when appended in the same transaction, the stream holds two events with distinct meanings.

**Envers is persistence state history, not a call trace of every Java setter/method.**

## 51. Time Queries: Transaction Time vs. Business-Effective Time

A business process can have:

```text
Actual payment event:      10:00
System receives callback:  10:02
DB commit:                 10:03
Envers revision created:   around transaction commit processing
```

These milestones are not identical.

- **Recorded/transaction time:** when the system learned/stored the info.
- **Effective/valid time:** when the event became effective in business terms.
- **Ingestion time:** when the log collector received it.
- **Revision number:** logical order in Envers, not a legal standard timestamp.

If **bitemporal history** is required (state effective in business over a time span plus when the system learned it), Envers alone is usually insufficient. Model `valid_from`/`valid_to` and explicit transaction-time, or use a suitable temporal database.

Event sourcing also lacks bitemporal semantics automatically unless event payloads carry effective dates and rules handle late-arriving events.

## 52. Where Do CDC and Database Temporal Tables Fit?

Beyond the three main concepts, there are also:

### Change Data Capture (CDC)

Reads changes from database logs or equivalents. CDC can catch non-ORM writers invisible to Envers, depending on source/config.

Still, CDC records are usually **row-level data changes**, lacking business intent/actor identity/compliance protection on their own.

### Temporal/System-Versioned Tables

Some DBMSs offer system-versioned temporal tables or flashback features to inspect state by transaction/database time.

They can fit row-level history across all write sources, yet do not explain domain events and do not meet all compliance mandates on their own.

### Application Audit Logs

Record actor/action/context at request/service/security boundaries.

Can combine with CDC/Envers to provide both "what changed in the DB" and "who the app allowed to do what".

**Do not pick Envers vs. CDC vs. temporal tables by buzzword**; examine data write paths, query patterns, retention, performance, and access controls.

## 53. Comparison Scenario: Changing Customer Address

Requirement: "Show the address before July 1 and who modified it."

**Envers:**

- Audit Customer's address property.
- Query the revision prior to the matching milestone.
- Custom revision metadata records the actor.
- Verify whether any writers bypass the ORM.

**Event sourcing:**

- Domain event `CustomerAddressChanged` contains old/new or new address plus business context.
- Replay customer state as-of event version.
- Actor metadata if needed.

**Compliance log:**

- Record the address edit action, actor, and authentication source.
- Log denied attempts too if policy requires.
- Protect records from unauthorized edits/deletions with retention.

If you only need address history for support handling complaints, Envers may suffice. If legal evidence with integrity/approvals is needed, add controls. If an event-sourced CRM feeds multiple projections, keep the event stream canonical.

## 54. Comparison Scenario: Duplicate Refund

Requirement: "Why did the customer receive two refunds?"

Envers might show:

```text
Refund.status:
PENDING -> COMPLETED
PENDING -> COMPLETED
```

yet does not necessarily explain two payment gateway requests, retry keys, causation, and state machines.

Event sourcing/business events can store:

```text
RefundRequested
RefundAuthorizationGranted
RefundSentToGateway
RefundConfirmed
```

with reference/idempotency keys. This clarifies the workflow, provided sensitive data is not over-logged.

Compliance logs tell which operator approved, which policy allowed it, who exported data, and whether anyone attempted to replay a denied request.

Here you may need **both event/business traces and security audits**, not Envers alone.

## 55. Comparison Scenario: Viewing Sensitive Records

Requirement: "Who viewed record #123 in the last 90 days?"

Envers **is not the primary choice**, because SELECT is not an entity update.

Event sourcing is also not the default: `"UserViewedRecord"` could be modeled, yet cramming every view into the record's canonical event stream adds noise and does not serve state rebuilding.

An audit log at the API/security/data-access boundary is the central choice. Combine with DB auditing if DBAs or external apps also query it.

Define data policies:

- Record user ID, record ID, timestamp, purpose?
- Record result count and data classification?
- Distinguish view from export?
- Record denied requests?
- Behavior if the audit collector fails?
- Who is allowed to query the audit logs themselves?

## 56. Comparison Scenario: Table Altered via SQL Migration

Requirement: "Who changed the status of 50,000 orders using an SQL statement?"

If run via direct SQL/DB script, Envers does not automatically record 50,000 ORM entity revisions.

Event sourcing does not emit domain events if migrations bypass the event store; doing so breaks the source-of-truth model.

Compliance/audit infrastructure must record:

- Change ticket/approval.
- Actor/service account.
- Safe query or migration identifier.
- Timestamp and scope of change.
- Outcome and row count.
- Operational/DB update evidence.

If domain state is event-sourced, never silently update projection rows and pretend canonical state changed; perform event migration/compensation or rebuild under policy.

---

## 57. Performance and Storage Impact

| Criterion | Envers | Event Sourcing | Compliance Audit |
| --- | --- | --- | --- |
| Write cost | Extra audit rows and revision metadata | Append events + optional projection/outbox updates | Multi-source ingestion/storage |
| History read cost | Query audit tables/indexes | Replay or snapshots+replay | Search/indexes/archives |
| Storage growth | Per audited changes/fields | Per events/payloads/snapshots | Per actions/accesses/retention |
| Current state queries | Current entity tables | Projections/read models | Never used as UI source |
| Bulk DML impact | Can bypass ORM auditing | Must append matching events | Needs separate migration auditing |
| Operational burden | Schemas/indexes/cache/purges | Replay, schema versions, concurrency | Security, integrity, retention, access controls |

### Envers Has Real Write Cost

An entity UPDATE can cause an INSERT into `_AUD` and revision metadata; with `ValidityAuditStrategy` it also updates the prior audit row.

If tables update very frequently or entities have many fields, audit storage and write throughput impact can be significant.

### Event Sourcing Is Not Automatically Cheaper

A single command may append multiple events, update projections, and publish integrations. Account for consistency and event store indexing/partitioning.

### Compliance Auditing Costs Heavily in Read-Heavy Systems

Logging every record viewed or every row exported can generate massive log volumes. Use sampling **only if policy allows**, aggregation, or explicitly defined batch audit semantics; never drop mandatory logs simply to save disk.

## 58. Permissions and Security on Audit Tables

A Hibernate design using Envers should review:

1. App account has SELECT/INSERT on audit tables as needed.
2. Can UPDATE/DELETE on audit tables be revoked?
3. Do maintenance jobs need elevated rights?
4. Who accesses history APIs?
5. Do DB backups/replicas protect PII inside `_AUD`?
6. If evidence is required, is there protected archive export?
7. Is there detection if an audit table is truncated/altered?
8. Is there an approved data retention/purge workflow?
9. Do indexes speed queries without excessive overhead?
10. Is audit coverage reconciled for non-ORM SQL writers?

**Never grant broad UPDATE/DELETE permissions to the application account and claim audit rows are "immutable".** Immutability must be enforced according to the threat model.

## 59. Multi-Tenancy and Auditing

A shared-schema system might have:

```text
tenant_id, order_id, status
```

Every audit/history/event/compliance query must enforce tenant scoping:

- Envers audit rows/queries need tenant identification and authorization matching the mapping.
- Event stream keys should isolate tenants if IDs are not globally unique.
- Compliance logs need tenant context supplied by trusted systems.
- Cache keys/search indexes must avoid mixing tenant data.
- Cross-tenant admin audit access needs its own policy/justification.
- Retention/export obligations may differ per tenant.

Do not assume a table named `orders_AUD` with an AUD suffix is automatically multi-tenant safe.

## 60. How to Write Testable Requirements

A vague statement:

> "All changes must be audited."

Should be translated into concrete acceptance criteria:

- For an Order updated through ORM, there is an audit revision with before/after state and revision metadata.
- For a bulk SQL update, there is evidence and history storage per policy (without assuming Envers does it automatically).
- For a DENIED request, there is a security audit record with actor/action/resource/outcome.
- For a successful business operation, the audit event is emitted post-commit or via an atomic outbox.
- Application administrators cannot edit/delete protected audit records.
- Audit query APIs enforce authorization, pagination, and tenant filtering.
- Approved retention and purge/archive workflows exist.
- Tests verify audit pipeline failures/DB failovers and coverage alerts.
- Integrity can be verified within the defined threat model.

Once requirements are concrete, choosing between Envers, event sourcing, or a dedicated audit log becomes clear.

## 61. Technology Selection Checklist

### If Leaning Toward Envers

- [ ] Do important write paths go through the Hibernate entity lifecycle?
- [ ] Is historical entity state needed more than domain event semantics?
- [ ] Do audit table/migration/retention costs fit the budget?
- [ ] Are there fields/associations that should not be audited?
- [ ] Is actor metadata required?
- [ ] Are there bulk/native SQL paths needing another solution?
- [ ] Is history queried via DTOs with authorization?
- [ ] Are deletion, audit strategy, and non-audited target relations understood?

### If Leaning Toward Event Sourcing

- [ ] Is the event stream truly the source of truth?
- [ ] Are domain events business-meaningful and sufficient for rebuild?
- [ ] Are expected-version concurrency/idempotency designed?
- [ ] Are schema evolution/upcasters ready?
- [ ] Are snapshots/projection rebuilds and monitoring designed?
- [ ] Are side effects isolated from replay?
- [ ] Are PII/retention and multi-tenancy planned?
- [ ] Does the team accept the long-term operational cost?

### If a Compliance Audit Log Is Needed

- [ ] Are required event types defined: read/write/deny/export/admin?
- [ ] Are trusted actor identity, action, outcome, and context available?
- [ ] Are post-commit successes and failed attempts clearly separated?
- [ ] Does the audit pipeline have durability/retries/idempotency?
- [ ] Are independent permissions, protected storage, and tamper evidence ready if needed?
- [ ] Are retention, access control, and privacy/redaction defined?
- [ ] Are missing events and audit log tampering detected?
- [ ] Are evidence retrieval/inspection rights aligned with policy?

A system can check boxes in all three groups, provided it knows why and which component answers which exact question.

## 62. Practice 1 — Enabling Envers

Create entity `PurchaseOrder` with `@Audited`; execute in three separate transactions:

1. INSERT Order DRAFT.
2. UPDATE status=CONFIRMED.
3. UPDATE status=PAID.

Use `AuditReader.getRevisions` to list revision numbers, then `reader.find` to fetch state at each revision. Cross-check `_AUD` and `REVINFO` data per actual schema.

## 63. Practice 2 — Actor Metadata

Create a custom `@RevisionEntity` recording `actorId` and `requestId` via `RevisionListener`.

Test:

- HTTP request with an authenticated user.
- Background job running without HTTP context.
- Async consumer processing a message.
- Transaction updating two entities.

Define an actor fallback policy and verify one revision can contain multiple entity changes.

## 64. Practice 3 — Rollback

In a new transaction, modify an entity and deliberately throw an unchecked exception to trigger rollback.

Re-read in another Session/transaction and confirm:

- Current state is unchanged.
- No new Envers revision reflects the rolled-back change.
- If policy requires logging failed attempts, the separate audit pipeline still records the right outcome.

## 65. Practice 4 — Bulk SQL

Compare:

```java
em.find(PurchaseOrder.class, id)
  .markPaid();
```

with:

```java
em.createQuery(
    "update PurchaseOrder o " +
    "set o.status = :s where o.id = :id"
)
.setParameter("s", OrderStatus.PAID)
.setParameter("id", id)
.executeUpdate();
```

Observe audit rows of both write paths. Explain why bulk DML does not trigger Envers per-entity by default.

## 66. Practice 5 — Modification Flags

Enable `@Audited(withModifiedFlag=true)`, modify status and totalAmount sequentially across revisions. Use `AuditEntity.property("status").hasChanged()` to find matching revisions.

Compare knowing **which field changed** with knowing **which business action caused the change**.

## 67. Practice 6 — Event Sourcing from Scratch

Create an Order stream:

```text
OrderOpened
LineAdded
PaymentCaptured
```

Write `apply(OrderEvent)` to rebuild current state. Test that replaying twice yields the same result without triggering any external side effects.

## 68. Practice 7 — Expected-Version Append

Suppose stream version=4 and two commands attempt to append version 5 concurrently.

Design a unique index `(stream_id, stream_version)` and optimistic append protocol. Verify only one command succeeds and the other handles conflict cleanly without silent duplicate writes.

## 69. Practice 8 — Outbox vs. Event Sourcing

Create a CRUD service updating `Order.status` and writing `outbox_events` in the same transaction.

Explain:

- Why outbox enables publishing business messages after commit.
- Why the entity table remains the source of truth.
- Why consumers must be idempotent.
- Why this architecture is not yet event sourcing.

## 70. Practice 9 — Compliance Denied Access

Design an audit record for a request viewing a sensitive record that was denied permission. Evidence must include actor/action/resource/outcome/time without logging raw secrets.

Explain why no Envers revision exists and why a domain event store does not necessarily contain this action.

## 71. Practice 10 — Testing Tamper Resistance

Create an append-only audit log in a test table. Simulate an admin user altering one row:

- Check what vulnerability remains if the hash chain lacks an external anchor.
- With an external anchor, verify mismatch detection.
- Distinguish detecting a modified record from detecting an event that was never emitted.

## 72. Practice 11 — Deletion and Privacy Rights

A Customer requests personal data erasure. Answer:

- How is the current entity handled?
- Does Envers retain old PII?
- Do stored event payloads contain PII?
- What might compliance records need to retain per policy?
- Who retains access after erasure?
- Are there real retention/legal hold obligations?

Do not answer "it's append-only so it can't be deleted" as an excuse to ignore privacy rights.

## 73. Practice 12 — Actor and Transaction Outcome

A `CapturePayment` request:

1. Authorization succeeds.
2. ORM UPDATEs Order PAID.
3. Publishes audit message to broker.
4. DB transaction rolls back.

Point out the logic flaw if step 3 published successfully before commit. Redesign using outbox plus a security audit record tracking attempt/outcome with separate semantics.

## 74. Practice 13 — Link History

Order is audited yet Category is not audited.

Rename Category after an older revision, then read historical Order. Check how the target association resolves per mapping and why the resulting graph cannot be treated as a full historical snapshot.

## 75. Practice 14 — Audit Data Quality

Define a reconciliation check across:

- Committed business transactions.
- Expected domain/outbox events.
- Ingested audit records.
- Publish/retry/dead-letter errors.
- Recorded access denials.

Explain scenarios where one Envers audit row does not correspond 1-to-1 with a business command/event.

## 76. Practice 15 — Architectural Decision

Given three requirements:

A. "Want to view Product state before every edit."

B. "Want to rebuild the ledger from business facts and recover projections."

C. "Want to prove who viewed and exported records, including denied attempts, protecting logs from alteration."

Recommend Envers, event sourcing, or audit logs (or combinations) and describe additional controls needed.

---

## 77. Common Mistakes

### Mistake 1: Treating Envers as Event Sourcing

Audit rows store state changes, not a sequence of semantic/replayable domain facts.

**Fix:** define the canonical source of truth and replay requirements.

### Mistake 2: Treating `@Audited` as Compliance-Ready

Lacks complete evidence of reads, denied accesses, tampering, or external writes.

**Fix:** define requirements and add an audit pipeline/controls.

### Mistake 3: Assuming Envers Knows the Actor Automatically

Default revision metadata does not automatically capture the authenticated principal.

**Fix:** custom revision entity/listener with trusted context.

### Mistake 4: Equating One Revision with One API Command

One transaction can modify multiple entities; one request can span multiple transactions.

**Fix:** use request/correlation/causation IDs.

### Mistake 5: Expecting `@PreUpdate` to Audit Bulk SQL

Bulk/native SQL can bypass the ORM lifecycle.

**Fix:** audit coverage analysis and DB audit/CDC/triggers or command-level logging where appropriate.

### Mistake 6: Writing Failed Attempts in the Transaction That Rolls Back

The audit row rolls back along with business work.

**Fix:** separate pipeline for denied/failed actions with explicit outcomes.

### Mistake 7: Publishing "Success" Before Commit

Can emit events even though the DB rolls back.

**Fix:** outbox or commit-aware delivery mechanisms.

### Mistake 8: Calling Outbox Event Sourcing

Outbox solves integration delivery; it does not make the event stream the source of truth.

**Fix:** distinguish persistence architecture from messaging architecture.

### Mistake 9: Replaying Events Calls Payment Gateways Again

Causes duplicate side effects and double-charging.

**Fix:** `apply(event)` performs deterministic state updates only.

### Mistake 10: Event Store Without Expected-Version Concurrency

Two commands can append conflicting events.

**Fix:** stream version, atomic append, unique constraint, and conflict policy.

### Mistake 11: Treating an In-DB Hash Chain as Unforgeable

Admins can rewrite the entire chain without an external trust anchor.

**Fix:** design threat models/keys/anchors.

### Mistake 12: Logging Secrets

Audit storage turns into a leak of tokens, credentials, or PII.

**Fix:** allowlist fields, mask, encrypt, classify data.

### Mistake 13: Auditing Whole Entities Without Classifying Fields

Expands sensitive data, storage, and retention complexity.

**Fix:** `@NotAudited` and per-field policies.

### Mistake 14: Reading History Without Authorization

Audit tables can hold info already deleted or hidden from live views.

**Fix:** guard history APIs, enforce tenant scope, and audit access to history itself.

### Mistake 15: Treating Non-Audited Association Targets as Old State

Targets can resolve to current state.

**Fix:** audit needed dependencies or store appropriate historical DTO snapshots.

### Mistake 16: Using Envers to Undo via `merge(old)`

Can overwrite newer updates or break domain invariants.

**Fix:** restore via commands, authorization, optimistic locking, and validation.

### Mistake 17: Deleting Events to "Undo" Payments

Alters the history of business facts.

**Fix:** compensating events such as `RefundIssued`.

### Mistake 18: Expecting Deleted Entities to Keep Full Audit Rows

DELETE audit data depends on configuration.

**Fix:** understand `store_data_at_delete` and read the revision before DEL.

### Mistake 19: Forgetting Schema Migrations for `_AUD`

New entity adds a column while the audit table lags behind.

**Fix:** migrate both current and audit schemas.

### Mistake 20: Using Audit Timestamps as Strict Global Ordering

Clocks and revision creation times have limits.

**Fix:** stream versions/transaction sequences/causal IDs.

### Mistake 21: Using Compliance Logs as Current-State Database

Audit logs lack invariants and projection models.

**Fix:** separate state sources from evidence.

### Mistake 22: Assuming Event Sourcing Satisfies Retention/Erasure Automatically

Append-only events can retain PII long-term.

**Fix:** privacy-by-design and legal review per specific policy.

### Mistake 23: Not Measuring Audit Storage Write Overhead

Envers and audit pipelines raise IO/storage.

**Fix:** benchmark, index/partition/archive policies.

### Mistake 24: Assuming Every DB Writer Goes Through Hibernate

ETL, triggers, and admin SQL can bypass Envers.

**Fix:** write-path inventory and controls at DB/source boundaries.

### Mistake 25: Failing to Detect Lost Audit Events

Producer/queue outages can create silent gaps.

**Fix:** delivery monitoring, reconciliation, heartbeats, and alerts.

### Mistake 26: Putting `@Audited` on Rebuildable Read Models and Calling It Domain Truth

Projection rebuilds produce technical audit entries, not business facts.

**Fix:** distinguish canonical events from projection history.

### Mistake 27: Judging Completeness Solely by Audit Row Counts

One revision can map to many rows; an action not touching an entity may emit zero rows.

**Fix:** check coverage against defined actions/transactions/outcomes.

### Mistake 28: Using One Retention Tier for All Logs

History, events, and compliance records carry different duties.

**Fix:** separate policies by data class/source and jurisdiction.

### Mistake 29: Ignoring Duplicates During Outbox Relay

At-least-once delivery duplicates audit events.

**Fix:** `eventId`, deduplication, idempotent consumers.

### Mistake 30: Believing "Having Enough Logs" Equals "Trustworthy Evidence"

Completeness, authenticity, integrity, and access controls must be verified separately.

**Fix:** acceptance criteria, threat models, and forensic control tests.

## 78. Self-Check Questions

**1. What primary question does Envers answer?**

What state an audited entity had at a revision and how it changed across revisions.

**2. How does event sourcing differ from Envers?**

Event sourcing uses domain events as the source of truth and rebuilds state by replay; Envers stores state history of ORM-managed entities.

**3. What does a compliance audit log emphasize?**

Evidence of actor/action/resource/outcome/context along with integrity, security, retention, and policy-based access control.

**4. Does `@Audited` track every SELECT?**

No.

**5. Does Envers automatically know the authenticated actor?**

No; custom revision metadata or another mechanism is required.

**6. Is a revision number synonymous with an HTTP request ID?**

No.

**7. One transaction updates three audited entities; how many revisions might that create?**

Usually one shared revision for the transaction's audited changes, with multiple audit rows across the entities.

**8. Does bulk HQL UPDATE guarantee per-row Envers revisions?**

No.

**9. If a transaction rolls back, should Envers store uncommitted PAID state?**

No; audit writes inside the DB transaction normally roll back with the entity.

**10. How do you audit a DENIED request?**

Write a security/compliance audit event independently of ORM entity updates per policy.

**11. Do modification flags turn Envers into event sourcing?**

No; they show a property changed, without carrying business meaning.

**12. How do `DefaultAuditStrategy` and `ValidityAuditStrategy` differ?**

They differ in how valid revision intervals are represented/queried and in write cost.

**13. Does event sourcing need meaningful business events for replay?**

Yes, to rebuild state faithfully per the domain.

**14. Are snapshots in event sourcing the source of truth?**

Usually they are a replay optimization; the event stream is the source of truth.

**15. How does a domain event differ from a command?**

A command requests performing an action; an event is a business fact that already occurred.

**16. Does publishing domain events from CRUD prove event sourcing?**

No; that may simply be event-driven integration.

**17. What problem does transactional outbox solve?**

Committing state changes and storing message-publishing intent atomically in the same DB transaction.

**18. Does outbox automatically prevent duplicate delivery?**

No; relays/consumers typically need idempotency.

**19. Does an append-only event store automatically stop DBAs from modifying data?**

No; appropriate controls and threat models are required.

**20. Does a hash chain automatically detect an event skipped from the beginning?**

No; it protects the integrity of records already entered into the chain under proper trust/anchor assumptions.

**21. Can Envers know the history of a non-audited target association?**

Not completely; non-audited targets may resolve to current state.

**22. Does Envers automatically record full state on hard delete?**

Not under all configurations; check `store_data_at_delete` and pre-DEL history.

**23. Why does the `AuditReader` API need authorization?**

History can retain sensitive data changed or deleted from current state.

**24. Why should side effects never be replayed?**

Replay can run multiple times, and external side effects like charging payments must not repeat.

**25. When is Envers usually a better fit than event sourcing?**

When a CRUD application needs historical entity state without needing a domain event stream as the source of truth.

**26. When is event sourcing valuable?**

When meaningful events are the source of truth, replay/projections are needed, and evolution/operational complexity is acceptable.

**27. When is a dedicated audit log needed?**

When accesses, denials, actors, and administrative actions must be recorded, or protected evidence/retention is required.

**28. Can a system use all three?**

Yes, if responsibility boundaries and sources of truth are clear.

**29. Why is Envers not an immutable audit log by default?**

Audit tables live in the DB without built-in WORM/independent integrity or protection against privileged tampering.

**30. Why is schema evolution a dedicated concern for event stores?**

Old events must remain decodable/replayable as producers and domain models evolve.

**31. Is revision time equivalent to business event time?**

Not necessarily; distinguish event time, recorded/transaction time, and revision semantics.

**32. Should compliance audit logs store every request body?**

No; apply data minimization, allowlists, masking, and retention.

**33. Who should be permitted to view audit history?**

Roles authorized by tenant/data classification and audit-access policy.

**34. Can Envers rows be deleted arbitrarily to save storage?**

No; an archive/retention/purge strategy preserving history and consistency is needed.

**35. What is the biggest difference between "what changed", "what happened", and "who did what"?**

They correspond respectively to entity-state history, domain event semantics, and evidence/actor-outcome auditing.

---

## 79. Practical Adoption Roadmap

A balanced rollout path:

**Step 1 — Write down the exact questions to answer.** E.g., "state before edit", "payment decision sequence", or "who viewed the record".

**Step 2 — Inventory read/write paths.** ORM entity lifecycle, bulk SQL, ETL, admin SQL, message consumers, API/gateways, and background jobs. From this, determine whether Envers covers the requirements.

**Step 3 — Pick the source of truth.** Current-state relational tables or a domain event store? Never create two canonical sources for one aggregate without a reconciliation protocol.

**Step 4 — If using Envers,** mark exact entities/fields, prepare schemas/migrations, revision metadata, and authorized `AuditReader` APIs.

**Step 5 — If using event sourcing,** design domain event contracts, stream versions, atomic appends, replay, snapshots, and read projections. Never let replay trigger external side effects.

**Step 6 — If compliance requirements exist,** define event taxonomy, actor identity, outcomes, access logs, storage integrity, retention, data minimization, and audit pipeline failure behavior.

**Step 7 — Connect sources with meaningful identifiers.** Request/correlation/causation/aggregate/event/revision IDs where appropriate.

**Step 8 — Test failures.** Rollbacks, denied access, broker outages, duplicate messages, bulk SQL, DB admin edits, stale caches, read access, and restore/retention.

**Step 9 — Measure and operate.** Storage growth, audit query latency, event replay duration, delivery lag, missing-event alerts, and audit record access rights.

**Step 10 — Review periodically.** Compliance rests on verified requirements and controls, not an `"audit enabled"` checkbox.

## 80. Summary

- **Hibernate Envers**: records *entity state* history tied to audited ORM changes; strong at reading older revisions and comparing states.
- **Event sourcing**: stores *business facts* as the source of truth; strong at replay, rebuilding projections, and modeling domain progression.
- **Compliance/security audit log**: records *action and access evidence*; strong when designed with actor identity, outcomes, integrity, retention, and independent controls.
- **Envers does not automatically know all actors, data reads, failed attempts, native/bulk SQL, or external writer changes.**
- **Event sourcing does not automatically become a tamper-proof evidence system**, and domain events do not automatically log denials/read accesses.
- **Append-only is not synonymous with tamper-proof.** Define threat models, privilege separation, protected storage, and verification capabilities.
- **Outbox solves the dual-write risk when publishing events after DB commit**, yet does not turn CRUD into event sourcing or guarantee full compliance.
- **Pick technologies by questions and acceptance criteria**; all three can work together around one clear source of truth.
- **History often holds sensitive data longer than current state**, so proper authorization, data minimization, and retention are mandatory.
- **Test rollbacks, bulk writes, audit pipeline failures, and unauthorized access** before declaring a system reliably traceable.

**Final takeaway:** "Knowing what value a record *used to have*" is a state-history problem; "knowing *which business event happened*" is an event-sourcing problem; and "proving *who did what, when, and whether the evidence is trustworthy*" is an auditing and compliance problem. Choosing the right boundaries gives Hibernate applications useful history without misplacing expectations on Envers or over-engineering an unnecessary event-sourcing architecture.

---

## Further Reading

- [Hibernate ORM User Guide — Envers](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#envers): configuration, revision entities, audit strategies, and querying history.
- [Hibernate Envers `AuditReader` Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/envers/AuditReader.html): finding state at revisions and listing revisions.
- [Hibernate Envers `AuditQueryCreator` Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/envers/query/AuditQueryCreator.html): querying revisions and tuples.
- [Hibernate Envers `RevisionListener` Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/envers/RevisionListener.html): extending revision metadata.
- [Martin Fowler — Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html): foundational concepts of event streams, replay, and projections.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): guidance on security event types, sensitive data, tamper resistance, and log governance.

These resources offer a starting point for verifying APIs and concepts. You cannot conclude a system satisfies a specific compliance standard merely by using Envers, event sourcing, or an audit log table; evaluate the requirements and controls applied to the actual system.
