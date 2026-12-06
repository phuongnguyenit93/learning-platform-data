# What Data Change Auditing Needs Does Envers Solve

## 1. Opening Question: "Current Value" Is Not Enough to Explain History

A Hibernate application has a `purchase_orders` table:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    customer_id BIGINT NOT NULL
);
```

When viewing an order:

```text
Order #1001
status       = CANCELLED
total_amount = 850000
customer_id  = 42
```

We only know the **current state**. However, support staff, auditors, or administrators may ask many questions:

- When the customer paid, what was `total_amount`?
- Before being cancelled, what status did the Order have?
- In which change batch did the status transition from `PAID` to `CANCELLED`?
- A complaint happened on Tuesday: what did the Order data look like at that time?
- Can we display the saved versions of the record one by one?
- Which entities were added, modified, or deleted in a single edit?
- Can actor information and a reason be attached to the edit?

If the database only stores a single current row, the operation:

```sql
UPDATE purchase_orders
SET status = 'CANCELLED'
WHERE id = 1001;
```

has overwritten the previous state. To investigate history, we must have a data source that stores **previous versions**.

**Hibernate Envers** solves this core need: **recording the state history of entities selected for auditing, by revisions, and querying the state at an older revision**.

However, Envers is not a system that records every event occurring in an enterprise or a tamper-proof security mechanism. This lesson focuses on clarifying **which needs fit, what evidence it can produce, and which limits require other systems**.

## 2. What Is Envers in Hibernate ORM?

Envers is the **entity auditing** module in the Hibernate ORM ecosystem. When integrated and enabled for an entity, Envers uses listeners for changes processed by the ORM to write additional historical data into **audit tables**.

Example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.envers.Audited;

@Entity
@Audited
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    private String status;

    private BigDecimal totalAmount;
}
```

With the common default configuration, an entity table `purchase_orders` has a corresponding history table such as `purchase_orders_AUD`, and a revision metadata table such as `REVINFO`.

An audit row describes **the entity state at a given revision** and the change type; the revision table describes **a revision** that may involve multiple entities.

Do not infer that:

- Every entity in the system is automatically audited.
- Every direct SQL change is recorded.
- Envers automatically knows the identity of the actor.
- History can replace transaction logs, business events, or security monitoring systems.

Those are different requirements that need separate design.

## 3. "Data Change Auditing" Has Multiple Meanings

Product teams often refer to all history requirements collectively as "audit", but in practice there are at least five groups:

| Need | Typical Question | How Well Does Envers Fit? |
|---|---|---|
| **Entity state history** | What did the Order look like at revision N? | **Very suitable** if changes go through the ORM and the entity is audited |
| **Tracking who/when modified** | Who changed the customer's address, and when? | Can add **revision metadata** about the actor; does not automatically know all identities |
| **Business event log** | Why did the customer click "Cancel order"? | Only sees state change; needs domain events/metadata for intent and cause |
| **System-wide security/forensics** | Who ran direct SQL, including DBAs? | Insufficient; requires DB audit, access logs, or dedicated control infrastructure |
| **Rebuilding system from event stream** | Replay all events to recover a projection? | Not the primary goal; does not replace event sourcing |

### A Rule for Choosing Tools

If the question is **"what value did this Java object have at a previous change?"**, Envers is a strong candidate.

If the question is **"what business action happened, who approved it, and what message was sent?"**, a broader audit/domain event design is needed.

If the question is **"has every database change, including from admin tools outside Hibernate, been recorded tamper-resistantly?"**, database-level auditing or a specialized solution is needed.

## 4. Current Entity Record Differs from Historical Record

Consider an order going through three operations:

```text
Revision 1:
  Create Order #1001
  status = NEW
  amount = 850000

Revision 3:
  Confirm payment
  status = PAID
  amount = 850000

Revision 8:
  Cancel order
  status = CANCELLED
  amount = 850000
```

In the main table:

```text
purchase_orders
id=1001, status=CANCELLED, amount=850000
```

In Envers data, we can look up the versions corresponding to revisions 1, 3, and 8.

The **main table** supports current business operations. **Audit tables** support history. These are not two identical copies: the audit table also has revision numbers, operation types, and its own structure.

### History Is Not a Sequence of Full Database Snapshots

If at revision 3 only Order #1001 changed, Envers does not necessarily re-store all other Orders. The historical state of an Order is reconstructed from the audit rows of **that entity itself** matching the requested revision.

Therefore Envers is **per-entity-change**, not a full database snapshot after every transaction.

## 5. What Is a Revision?

A revision is a change milestone created by Envers when a transaction has audited changes that need to be recorded.

One revision can contain the history of multiple entities:

```text
Transaction:
  Order #1001: status NEW -> PAID
  Payment #500: status PENDING -> SETTLED
  Inventory #A: quantity 10 -> 9

Envers revision R42:
  purchase_orders_AUD: (1001, R42, MOD, ...)
  payments_AUD:        (500,  R42, MOD, ...)
  inventory_AUD:       (A,    R42, MOD, ...)
```

If those entities are audited and manipulated through ORM paths tracked by Envers, they can belong to the same transaction revision.

### A Revision Is Not Synonymous with an HTTP Request

One HTTP request can create multiple transactions and therefore multiple revisions. Conversely, a scheduled job or message consumer can create revisions without any HTTP request.

A revision is a concept of **Envers transaction-based change tracking**, not a user interaction ID.

### A Revision Is Not Synonymous with a Single Field Setter Call

Within the same transaction:

```java
order.setStatus(OrderStatus.PAID);
order.setStatus(OrderStatus.CONFIRMED);
```

If only the final state is written on flush and Envers records one entity change, the history may only contain the `CONFIRMED` state at that revision. It does not mean Envers saves every setter call as a separate version.

If every business transition must be known, including intermediate steps within one transaction, you must create **explicit domain events or business logs**.

## 6. Diagram: ORM State and Audit History

```mermaid
flowchart TD
    A["Application calls persist/update/remove via Hibernate"] --> B["Session / Persistence Context"]
    B --> C["Flush within transaction"]
    C --> D["Hibernate writes business table"]
    C --> E["Envers writes audit row"]
    E --> F["entity_AUD table"]
    E --> G["Revision metadata table"]
    D --> H{"Commit succeeded?"}
    F --> H
    G --> H
    H -->|"Yes"| I["Current state and history committed together"]
    H -->|"Rollback"| J["DB writes in transaction rolled back"]
```

In a typical transaction/connection configuration, audit changes written by Envers execute in the same database transaction as the entity changes. If the transaction rolls back, uncommitted audit inserts also roll back.

This avoids the situation where the main table commits successfully while the audit row for that Hibernate operation rolls back separately, **provided that** they share the same transaction and the write path is properly managed by Envers.

Do not confuse "flushed" with "committed". Historical data is not necessarily visible to other transactions before commit.

## 7. Common Structure: Main Table, Audit Table, and Revision Table

Example:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL
);
```

With the common default suffix configuration:

```text
purchase_orders
  id | status | total_amount

purchase_orders_AUD
  id | REV | REVTYPE | status | total_amount

REVINFO
  REV | REVTSTMP
```

`REV` links the audit row to revision metadata; `REVTYPE` describes the type of change. Actual column/table names can be customized and are affected by naming strategy, version, schema, and configuration.

### Data Example

```text
REVINFO
REV | REVTSTMP
  7 | timestamp_R7
  9 | timestamp_R9
 12 | timestamp_R12

purchase_orders_AUD
id   | REV | REVTYPE | status      | total_amount
1001 |   7 | ADD     | NEW         | 850000
1001 |   9 | MOD     | PAID        | 850000
1001 |  12 | DEL     | ...         | ...
```

`ADD`, `MOD`, and `DEL` are the meaningful names of the `RevisionType` enum values; in the schema there is usually a corresponding numeric representation, typically 0/1/2 according to Envers mapping. Do not write application code assuming every deployment necessarily uses the literal text `ADD` in the column.

For DELETE, by default many Envers configurations only keep ID/revision/type on the delete row, while attributes may be NULL. There is an option to store entity data at delete time, which will be explained later.

## 8. Enabling Envers for a Hibernate Project

Add the Envers module with **the same ORM version line** that the application uses.

Gradle example when using matching Spring Boot dependency management/BOM:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.hibernate.orm:hibernate-envers")
}
```

This is an example for Spring Boot managing compatible versions. Do not mix Hibernate ORM core 6.x with Envers 7.x or vice versa; check runtime dependency resolution.

Gradle example without BOM:

```kotlin
dependencies {
    implementation("org.hibernate.orm:hibernate-core:6.6.x.Final")
    implementation("org.hibernate.orm:hibernate-envers:6.6.x.Final")
}
```

`6.6.x.Final` is a **placeholder**, not an artifact version to copy and run directly. Replace it with **an actual matching release** of core and Envers; module coordinates may differ in older Hibernate generations.

### Envers Does Not Automatically Audit Every Class

You must select entities or properties:

```java
@Audited
@Entity
public class PurchaseOrder {
    // Mapped fields.
}
```

Entities not marked for auditing will not automatically have history like audited entities. If a relation involves a non-audited entity, appropriate relation auditing must be designed.

### Schema Migration Is Required

Envers can work with Hibernate schema tooling to create audit tables in dev/test environments. For production with data to preserve, use versioned migrations such as Flyway/Liquibase to add audit tables/constraints/indexes, then `validate` if appropriate.

## 9. Entity Example: Auditing Important Fields

```java
import jakarta.persistence.*;
import org.hibernate.envers.Audited;
import org.hibernate.envers.NotAudited;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
@Audited
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount",
            nullable = false, precision = 18, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @NotAudited
    @Column(name = "internal_processing_hint")
    private String internalProcessingHint;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }

    public void markPaid() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException("Invalid transition");
        }
        status = OrderStatus.PAID;
    }
}
```

`@Audited` on the class requests auditing of supported parts; `@NotAudited` on a field excludes that field from history.

### Why Choose Which Fields to Audit?

Because the more detailed the history:

- The larger the audit tables become.
- Each change writes more data.
- Personal/secret data may appear across many historical versions.
- Retention and read permissions become more complex.

Only audit fields needed to answer business or compliance questions. A temporary cache-like field such as `internalProcessingHint` may not be worth recording in history.

**Do not use `@NotAudited` to hide a sensitive field from business oversight without reviewing actual audit requirements.** Omitting a field may be right for minimization, but the decision must be intentional.

## 10. Insert, Update, Delete: What History Is Recorded?

Suppose a service:

```java
@Service
public class OrderService {

    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void markPaid(Long id) {
        PurchaseOrder order = repository.findById(id)
            .orElseThrow();

        order.markPaid();
    }
}
```

Because `order` is managed by Hibernate, dirty checking can issue an SQL UPDATE on flush. If Order is audited and the Envers listener receives that event, there will be an audit revision for the change made.

Common operations:

| ORM Operation | History Meaning When Audited | Notes |
|---|---|---|
| `persist` new entity | ADD revision | ID generation and flush timing depend on mapping |
| Modify managed entity, flush UPDATE | MOD revision | May not create an audit row if no effective mapped audited change occurs per strategy/event |
| `remove` entity | DEL revision | Field values on delete row depend on config |
| Modify audited collection or association | Related revision may be created | Depends on mapping, owning side, Envers settings |
| Call setter then rollback | No **committed** history | Audit SQL in transaction also rolls back |
| Multiple setters before same flush | Usually records final state | Not a history of every setter call |

These rows describe typical ORM use cases. For entities with generated properties, version fields, listeners, collection tables, or custom types, specific testing is required.

## 11. Reading the Revision List with AuditReader

Envers provides `AuditReader` to query history.

```java
import jakarta.persistence.EntityManager;
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;
import java.util.List;

@Service
public class OrderHistoryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public List<Number> revisionsOf(long orderId) {
        AuditReader reader = AuditReaderFactory.get(em);
        return reader.getRevisions(PurchaseOrder.class, orderId);
    }
}
```

The result might look like:

```text
[7, 9, 12]
```

The list indicates which revisions have history for that entity ID; the numbers themselves are not timestamps or user IDs.

### Read Authorization Checks Are Needed

A service returning `getRevisions` for an arbitrary ID could leak the existence/history of an object belonging to another tenant. Before querying and returning data:

- Verify the user/worker is allowed to read that entity.
- Enforce tenant scope.
- Restrict access to audit endpoints by role.
- Do not assume current Hibernate filters automatically apply to every Envers query like normal entity queries.

Audit tables are sensitive data too.

## 12. Reading Entity State at a Revision

```java
@Transactional(readOnly = true)
public OrderHistoryView atRevision(long orderId, Number revision) {
    AuditReader reader = AuditReaderFactory.get(em);

    PurchaseOrder historical = reader.find(
        PurchaseOrder.class,
        orderId,
        revision
    );

    if (historical == null) {
        throw new HistoryNotFoundException();
    }

    return new OrderHistoryView(
        historical.getId(),
        historical.getStatus(),
        historical.getTotalAmount()
    );
}
```

DTO:

```java
public record OrderHistoryView(
    Long id,
    OrderStatus status,
    BigDecimal totalAmount
) {}
```

### Meaning of find(entity, id, revision)

Envers returns a historical representation for the selected revision; this is **not** a current entity managed in the usual way for users to edit and expect Hibernate to understand modifying the past.

Do not take a historical object and call `repository.save(historical)` to "restore" without a clear workflow. Doing so can overwrite current state, relationships, version, or data created after the old revision.

### After an Entity Is Deleted

Depending on the revision and API semantics, `find` may return `null` if the entity does not exist at the requested revision, such as at a revision where it has been deleted. If you need to view the version before deletion, query an earlier revision or use a history query suitable for delete rows.

## 13. Fetching Entity Snapshot, Metadata, and Revision Type Together

To display a timeline:

```text
09:00  ADD  Order #1001 status=NEW
10:15  MOD  Order #1001 status=PAID
11:30  MOD  Order #1001 amount=850000
13:00  DEL  Order #1001
```

you can use `AuditQuery`:

```java
import org.hibernate.envers.query.AuditEntity;
import org.hibernate.envers.RevisionType;

AuditReader reader = AuditReaderFactory.get(em);

@SuppressWarnings("unchecked")
List<Object[]> rows = reader.createQuery()
    .forRevisionsOfEntity(
        PurchaseOrder.class,
        false,   // Not entity snapshots only; include metadata/type.
        true     // Include delete revisions.
    )
    .add(AuditEntity.id().eq(orderId))
    .addOrder(AuditEntity.revisionNumber().asc())
    .getResultList();

for (Object[] row : rows) {
    PurchaseOrder snapshot = (PurchaseOrder) row[0];
    Object revisionEntity = row[1];
    RevisionType type = (RevisionType) row[2];
    System.out.println(type + " " + snapshot.getId());
}
```

With this query form, each result is typically **entity snapshot, revision entity, RevisionType** when no projection alters the result. Overloads and result return shapes can differ from query APIs that return only snapshots; read the corresponding Javadocs.

### Things to Decide Before Exposing a Timeline

- Should delete rows be included?
- Does the initial ADD version need to be displayed?
- Is pagination needed when there are many revisions?
- Which sensitive fields is the viewer allowed to see?
- Are actor and reason information from revision metadata needed?
- Should only certain business fields be displayed?

Do not serialize the entire historical entity graph directly to a JSON API without actively controlling data and relation loading.

## 14. Revision Number and Revision Timestamp

Envers has metadata for revisions, typically including:

- Revision number.
- A timestamp for the revision.

Javadocs have the annotations:

```java
@RevisionNumber
@RevisionTimestamp
```

A default revision entity typically uses `DefaultRevisionEntity` with this information.

### What Does the Timestamp Tell Us?

The revision timestamp helps sort/look up points in time. However, **do not assume it is the exact database commit time** or that clocks are synchronized across all application nodes.

Depending on how revisions are created, metadata may be assigned before commit. If a transaction rolls back, the uncommitted revision rolls back, but the timestamp is still not evidence of nanosecond-level commit ordering.

If exact commit order comparison across multiple systems is required, stronger tools such as database commit logs/CDC, transaction metadata, or dedicated event ordering design are needed.

### Do Not Equate Revision ID with Time

Revision numbers typically support identifying revisions and ordering within the audit model, but DB sequences/transaction concurrency can create gaps and differ from commit order under concurrent transactions. Do not use `revision + 1` to measure "the next change definitely committed" or infer time intervals.

## 15. Viewing Entities Changed Within One Transaction

If a transaction updates multiple entities, the same revision can link them together.

Example of a service handling order confirmation:

```java
@Transactional
public void confirm(long orderId) {
    PurchaseOrder order = orderRepo.findById(orderId).orElseThrow();
    Payment payment = paymentRepo.findByOrderId(orderId).orElseThrow();

    order.markPaid();
    payment.markSettled();
}
```

If both classes are audited, they can create audit rows under a single revision. This helps answer:

> Within this same committed data change, which audited entities received a new version?

But if the business operation also sends an email or calls an external gateway outside the transaction, Envers **does not automatically record the results of those side effects**.

If the system requires listing entity types changed in a revision, Envers has query/revision tracking mechanisms and cross-type revision changes depending on configuration/version; do not infer from the default `REVINFO` table that it already contains all entity types, field names, or business commands.

## 16. Recording Who Made Changes: Custom Revision Metadata

Default history information is usually enough to know **revision** and **metadata timestamp**. But common auditing needs also ask:

- Who is the actor?
- Which screen did the request come from?
- Correlation/request ID?
- Job ID or message ID?
- Reason for change?
- Which tenant?

Envers allows creating a custom **revision entity** and using `RevisionListener` to populate metadata.

Example:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import org.hibernate.envers.DefaultRevisionEntity;
import org.hibernate.envers.RevisionEntity;

@Entity
@Table(name = "audit_revision")
@RevisionEntity(ActorRevisionListener.class)
public class ActorRevision extends DefaultRevisionEntity {

    @Column(name = "actor_id", length = 120)
    private String actorId;

    @Column(name = "request_id", length = 120)
    private String requestId;

    public String getActorId() { return actorId; }
    public void setActorId(String actorId) { this.actorId = actorId; }

    public String getRequestId() { return requestId; }
    public void setRequestId(String requestId) {
        this.requestId = requestId;
    }
}
```

Listener:

```java
import org.hibernate.envers.RevisionListener;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

public class ActorRevisionListener implements RevisionListener {

    @Override
    public void newRevision(Object revisionEntity) {
        ActorRevision revision = (ActorRevision) revisionEntity;

        Authentication auth = SecurityContextHolder
            .getContext()
            .getAuthentication();

        String actor = auth == null
            ? "SYSTEM"
            : auth.getName();

        revision.setActorId(actor);
    }
}
```

This snippet only illustrates getting the actor from Spring Security on **the thread executing the revision listener**. In background jobs or workers, `SecurityContextHolder` may not contain the user who sent the request; there may be an anonymous principal or service identity. Therefore:

- Actor metadata needs a trusted convention.
- For background jobs, pass/persist `initiatedByUserId` when creating the job, then populate from the job context.
- Do not trust arbitrary headers/query params as an authenticated identity.
- If the listener needs Spring bean injection, use integration appropriate for the Hibernate version, rather than assuming the listener is automatically managed by Spring.
- Any thread-local context must be cleared when a thread pool reuses threads.

**Revision metadata is data written by the application**. If the app omits populating the actor or its context is spoofed, Envers has no magic mechanism to verify identity.

## 17. "Who Did It" and "Why They Did It" Are Two Different Questions

Actor:

```text
actorId = "operator-17"
```

does not explain the reason:

```text
reason = "Customer requested cancellation"
ticketId = "SUP-4821"
```

If the business needs to store `reason`, you must determine how to collect and control it:

- A required field in the command/application service.
- Stored in a domain event or business audit log in the same transaction.
- A custom revision field if it fits the scope of one revision.
- Attaching a correlation ID linking to a ticket/approval record.

### Trap of Revision-Level Reason

If a transaction modifies **multiple entities for different reasons**, a single `reason` attached to the revision may be insufficient. In that case, storing the reason at the **business event or entity change record** level may be more accurate.

Envers prioritizes storing **state snapshots**; it does not read the intent of a service method or understand the contents of an approval workflow.

## 18. Field Change History: Snapshots and Modified Flags

An audit row can contain a snapshot of audited fields:

```text
REV=10
status=PAID
total_amount=850000
shippingAddress="..."
```

To know **which fields changed at that revision**, you can:

1. Compare two consecutive snapshots.
2. Use Envers **modified flags** when configured and supported.

Example:

```java
@Audited(withModifiedFlag = true)
@Entity
public class PurchaseOrder {
    // ...
}
```

In supported versions, the audit table can add flag columns such as `status_MOD`, `totalAmount_MOD`, ... depending on naming/configuration.

### Which Question Do Flags Answer?

Example:

```text
REV=10:
  status = PAID
  status_MOD = true
  totalAmount_MOD = false
```

This helps filter revisions where a property of interest changed, instead of pulling snapshots into Java to compare.

### Limitations

- Flags describe **ORM-detected modified properties**, not business reasons.
- For custom types/collections/associations, verify flag semantics per mapping/version.
- Modified flags increase column count and storage cost.
- Do not enable every flag on every entity just because "more audit is better".

For simple two-version comparison needs, a DTO diff on snapshots may suffice.

## 19. RevisionType: Add/Modify/Delete Does Not Necessarily Say Enough About Business Semantics

`RevisionType.ADD`, `MOD`, and `DEL` help distinguish data operations.

However:

```text
MOD: status NEW -> PAID
```

does not itself say "customer paid by card successfully", "staff manually confirmed", or "reconciliation job fixed the status".

To know the **cause**, you need:

- Business command/event type.
- Actor, channel, ticket/reference ID.
- Transactional outbox/domain event.
- Approval record or workflow state.

A `MOD` change could be a bug fix, admin patch, automated processing, or user action. Envers cannot infer it on its own.

## 20. Strength 1: Investigating a Record's History

Example: support receives a report:

> Yesterday the order price was 1,200,000 VND, today it became 1,350,000 VND.

If `totalAmount` is audited:

1. Check the revisions of the Order ID.
2. Read snapshots before/after the suspected time window.
3. Compare `amount` values.
4. Read revision actor/request metadata if available.
5. Cross-check with logs/payment/approval records.

Useful outcome:

```text
R105 — totalAmount = 1,200,000
R110 — totalAmount = 1,350,000
Actor (if present): operator-17
```

However, if the actual change was run via a SQL maintenance script outside Hibernate, Envers may **not have R110**. Therefore, a history without changes does not always prove the database was never modified.

## 21. Strength 2: Viewing State at an Earlier Point in Time

An application needs to render a view of a contract draft or customer profile at a point before it was edited.

Envers allows querying an entity snapshot at a revision. A timeline can be built:

```text
Customer profile #42:
  Revision 7: phone = 090...
  Revision 9: phone = 091...
  Revision 13: address = "..."
```

### Querying at a Timestamp

Envers supports mechanisms for finding a revision associated with a point in time through `AuditReader`, such as APIs like `getRevisionNumberForDate(...)` in suitable versions.

One step:

```java
AuditReader reader = AuditReaderFactory.get(em);
Number revision = reader.getRevisionNumberForDate(
    Date.from(targetInstant)
);

PurchaseOrder order = reader.find(
    PurchaseOrder.class,
    orderId,
    revision
);
```

This relies on **revision timestamps** and the API's "latest revision not after the point in time" rule. It does not turn Envers into a temporal database with full transaction commit timestamp semantics, bitemporal validity, or consistent snapshots across all systems.

### What Must Be Distinguished

**Transaction time**: when the system recorded the change.

**Valid/effective time**: when the value is considered effective in business terms (which may be entered retroactively).

Envers mainly tracks ORM-written changes by revisions; if the system needs both time axes, an additional **bitemporal model** must be designed.

## 22. Strength 3: Supporting Inspection of Unwanted Changes

An admin operation accidentally updates the wrong status on many Orders.

If those Orders are audited through managed entity updates, you can:

- List affected IDs and revisions.
- View the state before the operation.
- Identify changed values.
- Support building a **compensating** script/command after verification.

### Restoring Does Not Mean "Rewinding the Entire System Clock"

If Order at R10 had `status=PAID`, and then:

```text
R11: Order shipped
R12: Payment refunded
R13: Order cancelled
```

restoring the entire entity from R10 could:

- Violate the state machine.
- Overwrite addresses/amounts validly updated by users.
- Conflict with Payment/Inventory.
- Break `@Version` or optimistic locking.

The right approach is to **read history to support a new business correction** in the current transaction. That correction then creates a new revision, rather than silently editing old audit tables.

## 23. Strength 4: Tracking Changes Across Multiple Audited Entities

Within the same transaction, Envers can link audit rows to a shared revision.

Example:

```text
R500:
  Customer #42  MOD
  Address  #7   MOD
  Order    #91  ADD
```

This helps view the group of data operations processed in the same ORM transaction.

However:

- Not all entities in the whole system are guaranteed to be audited.
- Tables modified by direct SQL are not guaranteed to have audit rows.
- A single revision does not necessarily correspond to exactly one business event.
- Revision metadata does not necessarily contain actor/reason unless customized.

**A revision is a group of audit records, not a complete description of a business transaction.**

## 24. Which Changes Does Envers Not Automatically Record?

This is a core limitation when choosing Envers.

### 24.1. Direct Native SQL

```java
entityManager.createNativeQuery(
    "update purchase_orders " +
    "set status = 'CANCELLED' " +
    "where id = :id"
)
.setParameter("id", id)
.executeUpdate();
```

Direct SQL modifies database rows; it does not process each entity through Envers's normal lifecycle events. **There is no Envers audit row by default**.

### 24.2. HQL/JPQL Bulk UPDATE or DELETE

```java
entityManager.createQuery(
    "update PurchaseOrder o " +
    "set o.status = :status " +
    "where o.createdAt < :cutoff"
)
.setParameter("status", OrderStatus.EXPIRED)
.setParameter("cutoff", cutoff)
.executeUpdate();
```

Bulk DML operates directly at the database row level without loading each entity to invoke listeners. Envers does not audit those rows by default.

### 24.3. JDBC/JdbcTemplate Outside Entity Lifecycle

```java
jdbcTemplate.update(
    "delete from purchase_orders where id = ?",
    orderId
);
```

JDBC statements do not pass through Envers entity event listeners.

### 24.4. Database Jobs, Triggers, and DBA Scripts

If a DBA runs SQL directly or a database trigger modifies a column, Envers does not automatically know about the entire event. Some fields in an entity might be modified by a DB trigger when Hibernate runs SQL, but the audit entry may reflect **the state Hibernate knows** rather than all final values altered by the trigger, depending on mapping/generated property handling.

### 24.5. Changes Outside the Database

Sent emails, published messages, cache evictions, API calls, or generated files are not stored in entity audit tables unless the application persists those events as separate audited entities.

### 24.6. Certain Specialized Hibernate API Paths

`StatelessSession` and operations that bypass the stateful entity event model have different semantics depending on Hibernate version. Do not infer that every `insert/update/delete` call in any API generates Envers history like `Session.persist`/managed updates. **Test the actual write path** if the application uses stateless/bulk pipelines.

## 25. Decision Table by Source of Change

| Change Source | Should You Expect Envers to Record History Automatically? | Notes |
|---|---|---|
| `EntityManager.persist` of `@Audited` entity | Yes, in normal ORM flow | Transaction must commit |
| Modify managed entity then flush | Yes, when an audited update event is produced | Dirty checking and property mapping |
| `EntityManager.remove` of audited entity | Yes, in normal ORM flow | Audit delete row semantics |
| Bulk HQL `update/delete` | **No** | Bypasses per-entity Envers event handling |
| Native `UPDATE` | **No** | Direct SQL |
| JdbcTemplate `UPDATE` | **No** | Does not use Envers |
| DBA modifying table via SQL | **No** | Requires DB-level auditing |
| DB trigger modifying row | No full guarantee | Need to test generated values and DB audit |
| Read-only HTTP request | No history change | Envers is not an access log |
| Sending email, calling external API | No | Needs business event/outbox/log |
| Modifying detached Java object without persisting | No | DB does not change |
| Flush then rollback | No **committed** audit record | Transaction rolls back |

This is the difference between **application-level entity auditing** and **database-wide change auditing**.

## 26. Why Is Envers Not an Access Log?

Data change history auditing and access auditing are two different requirements:

```text
Change audit:
  Who/what event modified Order #1001?
  What were before/after values?

Access audit:
  Who VIEWED record #42?
  Who EXPORTED 10,000 records?
  Did anyone read sensitive data without authorization?
```

Envers primarily records versions of audited entities when they change; **it does not record every SELECT, export, or view operation**.

If the system needs to audit access to health/financial/personal data, there should be access audit logs or database access monitoring with dedicated storage/control policies.

Do not use the absence of new revisions as proof that no one viewed the data.

## 27. How Does Envers Differ from Spring Data JPA Auditing?

Spring Data has annotations:

```java
@CreatedDate
@LastModifiedDate
@CreatedBy
@LastModifiedBy
```

Example:

```java
@Entity
@EntityListeners(AuditingEntityListener.class)
public class Customer {

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant lastModifiedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String modifiedBy;
}
```

To work, appropriate Spring Data auditing configuration is needed, such as `@EnableJpaAuditing` and `AuditorAware` if capturing the actor.

### Key Differences

| Spring Data JPA Auditing | Envers |
|---|---|
| Writes created/last modified metadata onto the current entity | Writes multiple versions of the entity into audit tables |
| Answers "who modified most recently?" | Can answer "what did the entity look like at revision N?" |
| Does not automatically keep all old field values | Records historical snapshots for audited properties |
| Easy to use for current metadata | Suitable for multi-revision change history |
| Still depends on ORM write path | Also depends on audited ORM write path |

The two mechanisms can **complement** each other: the main screen displays `lastModifiedAt` from the current entity, while the history screen reads Envers.

Do not use `@LastModifiedDate` as a substitute for a history table when multiple past versions must be known.

## 28. Envers vs. Database Triggers and CDC

### Database Trigger Audit

A database trigger can record old/new rows when DML occurs:

```text
Any client -> INSERT/UPDATE/DELETE -> DB trigger -> audit table
```

Potential advantages:

- Covers JDBC/native SQL/DB scripts if DML passes through the trigger.
- Can be enforced at the database level without requiring every app to use Hibernate.

Disadvantages and challenges:

- Depends on SQL dialect and DB trigger code.
- Mapping old/new fields, performance, and schema migration are complex.
- May lack business actor/reason if DB session context is not designed.
- High-privilege DBAs can alter/disable triggers without controls.

### Change Data Capture (CDC)

CDC typically reads the database change log to detect row changes:

```text
Database WAL/binlog -> CDC connector -> change events -> downstream
```

CDC supports replication, data pipelines, and tracking database changes more broadly than the ORM. However, it requires:

- Connector/replay semantics.
- Schema evolution.
- Event ordering.
- Retention, deduplication, payload security.
- Distinguishing transaction log operations from business intent.

### Where Does Envers Fit?

Envers fits well when Hibernate is the primary write path and the problem is **reading entity history directly within the same application**. Triggers/CDC fit better when all database writers must be covered or changes must be synced to other systems.

No single tool automatically replaces all capabilities of the others.

## 29. Envers vs. Transactional Outbox

Outbox stores **the intent to publish an event/integration message** in the same transaction:

```text
Order is paid
    |
    +-- UPDATE order
    |
    +-- INSERT outbox_event(type='OrderPaid', payload=...)
    |
    +-- COMMIT
            |
            v
       Dispatcher sends message
```

Envers may also record history:

```text
purchase_orders_AUD: status=PAID at revision R500
```

But this audit row **is not an integration message** with delivery state, retries, consumer acknowledgment, or idempotency protocol.

A system can use both:

- Envers: review data versions.
- Outbox: ensure intent to publish business events is not lost after commit.

Do not send emails or Kafka events based on polling each new revision without designing ordering, duplication, retention, and delivery contracts.

## 30. Envers vs. Event Sourcing

Event sourcing stores a sequence of **domain events as the source of truth**:

```text
OrderCreated
ItemAdded
PaymentConfirmed
ShippingAddressChanged
OrderCancelled
```

Current state is reconstructed from events according to domain rules.

Envers typically stores **snapshots of entity states after changes**, while the current table remains the primary source of state for the application to work with.

### Example

```text
Envers:
  R1: status=NEW, amount=100
  R2: status=PAID, amount=100
  R3: status=CANCELLED, amount=100

Event sourcing:
  E1: OrderCreated(items=[...])
  E2: PaymentCaptured(paymentId=..., provider=...)
  E3: CancellationRequested(reason=...)
  E4: RefundApproved(...)
```

In Envers, the cause of a business transition is not recorded unless separate metadata/events are stored. In event sourcing, domain events can carry richer intent/causality, but require complex event versioning/replay architecture.

**Envers does not automatically turn a CRUD application into an event-sourced system.**

## 31. Is Envers a Tamper-Proof Source of Evidence?

Envers audit tables reside in the database and are typically managed under the same schema/application credentials.

If someone with sufficient database privileges:

- UPDATEs/DELETEs `entity_AUD`.
- Edits `REVINFO`.
- Drops/rebuilds audit tables.
- Disables audited paths or runs bypassing SQL.

then history can be altered or missing without Envers fully preventing it.

Therefore, for strict compliance/forensics requirements, distinguish between:

1. **Functional audit history**: supports product features and business investigation.
2. **Tamper-evident/tamper-resistant evidence**: has mechanisms to detect/prevent tampering, access segregation, immutable log export, hash signing, retention, legal hold.

Envers supports (1). To satisfy (2), independent log systems, WORM/immutable storage, DB auditing, restricting DML permissions on audit tables, and operational process reviews may be needed.

Do not promise "history cannot be deleted" just because an entity has `@Audited`.

## 32. DELETE Audit and the Option to Store State at Delete Time

When deleting an audited entity:

```java
entityManager.remove(order);
```

Envers creates a DEL revision. Under the common default configuration, a DELETE audit row may only have ID/revision/type, while other audited fields are NULL.

Envers has the option:

```properties
org.hibernate.envers.store_data_at_delete=true
```

to store data at delete time in the audit row, depending on mapping/version support.

### Trade-offs

- Storing data at delete: querying deletion history can be more convenient.
- Not storing: less duplicated data; state can be fetched from the revision before deletion.
- For PII: storing deleted data in history may conflict with retention/erasure requirements.

Do not enable `store_data_at_delete` out of habit without determining post-delete data retention requirements.

## 33. Auditing Relations: Entity Graph History Is More Complex Than Single Fields

An Order has Customer and OrderLines:

```java
@Entity
@Audited
public class PurchaseOrder {

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;
}
```

Questions to answer:

- Do you need to know which Customer was assigned to the Order at an older revision?
- Does Customer need to be audited to view **old name/address**?
- If an OrderLine changes quantity, must Order history create a new revision?
- Which side of the relationship is the owning side?
- Which table stores collection data?

### A Relation to a Non-Audited Entity

Some associations can be configured with `targetAuditMode = RelationTargetAuditMode.NOT_AUDITED`:

```java
@Audited(
    targetAuditMode = RelationTargetAuditMode.NOT_AUDITED
)
@ManyToOne
private Country country;
```

This fits some domains where `Country` is reference data that does not need history. However, when viewing an Order at an older revision, the relation to `Country` may resolve to **the target's current state**, not the historical Country version.

If a **full point-in-time graph snapshot** is required, necessary targets must also be audited and relation queries verified. Do not assume `@Audited` on the root suffices to preserve everything in the graph accurately over time.

## 34. Collection Changes and Revision Semantics

Hibernate Envers handles auditing certain changes on audited collections/relations. A common setting:

```properties
org.hibernate.envers.revision_on_collection_change=true
```

Default values and interaction with owning/non-owning sides must be checked per Envers version.

### Scenario

```java
order.getLines().add(line);
```

If adding a line does not update the owning side `line.setOrder(order)` in a bidirectional association, the ORM relation may not be persisted properly; Envers cannot turn a broken object graph into accurate history either.

You should:

- Maintain consistent bidirectional relationships in domain methods.
- Determine which entities are audited.
- Test adding/modifying/removing children and reassigning parents.
- Test querying the root's history after collection changes.
- Do not treat a single revision on the root as enough to infer all child histories.

## 35. Revision Strategies: Default and Validity

Envers supports audit strategies that affect how the effective version at a revision is found.

### DefaultAuditStrategy

Typically stores the starting revision of each audit row. When looking up state at revision N, Envers finds the latest audit record not exceeding N for that entity according to the strategy/query.

Idea:

```text
Entity id=1001:
  REV=7  NEW
  REV=9  PAID
  REV=12 CANCELLED

State at REV=10 -> record REV=9
```

### ValidityAuditStrategy

Can also store the validity end revision (e.g., `REVEND`) so audit records represent a validity interval by revision.

```text
REV=7,  REVEND=9
REV=9,  REVEND=12
REV=12, REVEND=NULL
```

This can help certain historical queries or join patterns, but when writing a new version it typically needs to update the end-revision of the previous record, increasing DML/locking and requiring dedicated migration.

### Illustrative Configuration

```properties
org.hibernate.envers.audit_strategy=org.hibernate.envers.strategy.ValidityAuditStrategy
```

Do not switch the audit strategy on a database that already has history merely by changing the property: existing audit tables may need columns added/validity ranges populated, indexes created, and versioned migration.

**Choose the strategy based on queries and benchmark performance**, rather than concluding one strategy is always faster.

## 36. Envers and Schema Migration

When enabling `@Audited` for an entity that already has data, some cases require:

- Creating the audit table with ID, revision, type, and audited columns.
- Creating the revision table.
- Creating appropriate foreign keys/indexes.
- Defining naming/schema.
- Deciding whether to backfill history prior to the date Envers was enabled.

### History Does Not Appear Retroactively

If Customer existed since 2020 and Envers is only enabled in 2026, Envers does not automatically know all versions from 2020 to 2025.

You can intentionally create a **baseline snapshot** at deployment time to record current state, but that is **not real history** from prior years.

If the business requires history before enablement, it must be imported from audit logs/CDC/backups with clear evidence sources and metadata. Do not fabricate fake revisions as if past actions were directly observed by the system.

### In Production

Use Flyway/Liquibase or a reviewed migration process to add audit tables. Check naming, constraints, data types, and Hibernate version. Do not let `hbm2ddl.auto=update` modify production schema without migration history.

## 37. Envers and Schema Evolution of Audited Fields

When an entity changes:

```java
// Before
@Column(name = "customer_name")
private String customerName;

// After
@Column(name = "display_name")
private String displayName;
```

if the field is audited, you may have to migrate **both the main table and the audit table**, while preserving the semantics of historical data.

A migration that only renames the current column can break Envers historical queries because the audit table still has the old name or loses data.

Changes to consider:

- Renaming fields/columns.
- Changing enum from ORDINAL to STRING.
- Changing type/precision/scale.
- Adding/removing audited properties.
- Changing inheritance mapping.
- Changing associations and collection audit tables.
- Changing revision entity schema or audit strategy.

**Recorded history is production data to preserve**, not a cache that can be dropped and recreated at will.

## 38. Do Not Treat Envers as a Backup Tool

Envers stores audited entity versions in the same database system. It does not replace:

- Backups/PITR.
- Disaster recovery.
- Protection against dropping the database.
- Restoring all indexes/constraints/roles.
- Recovering data from non-audited writers.

If the entire database including main and audit tables is lost, Envers history can also be lost.

**Audit history** supports reviewing changes. **Backup/DR** protects system recoverability against infrastructure failures or destructive operations.

## 39. Retention, Storage, and Growth of Audit Tables

Each audited change can write an additional audit row. An entity updated 100 times creates many versions, not just one.

Suppose:

```text
100,000 Orders
Average 20 revisions per Order

~2,000,000 audit rows for Order
not counting Payment, Customer, Address, lines, indexes, revision metadata
```

This is only an illustrative estimate based on assumptions, not a fixed formula: the actual number of revisions depends on transaction changes, mapped properties, collection behavior, and audit strategy.

### Performance Impact

- Writing extra audit rows increases DB DML, WAL/redo, and storage.
- Audit indexes help queries but increase write cost.
- Historical queries may require joins and subqueries.
- Revision metadata can become a hot contention point depending on workload.
- Huge audit tables need designed archive/partition/retention policies.

### Do Not Arbitrarily Delete Revision History

Audit records have relationships and revision ranges. Deleting part of the data without considering the strategy and foreign keys can make history incomplete or queries wrong.

Before retention/purging:

1. Determine legal and business retention periods.
2. Check legal holds.
3. Define when baseline records must be retained.
4. Check audit strategy and relationships.
5. Test archiving/restoring.
6. Measure query/index impact.

## 40. Personal Data in History: Privacy/GDPR Concerns

Old audit tables may retain:

- Phone numbers before users changed them.
- Old shipping addresses.
- Old emails.
- Identifying information "deleted" from the main table.

If the application only deletes data from the current table while keeping it intact in `_AUD`, privacy/data erasure requirements may not be satisfied.

### Questions to Align On

- Which data types must be retained by regulation?
- Which data is allowed to be anonymized?
- When deleting a customer, may audit history keep PII as-is?
- What about encryption keys/retention?
- Who is allowed to read history?
- Is policy-based redaction or deletion required?

Do not assert on your own that "GDPR forces deleting all history" or "audit is exempt from all erasure requests". Specific obligations depend on applicable laws, legal bases, processing purposes, and organizational policy; collaborate with privacy/compliance specialists.

### Design Suggestions

- Audit selectively.
- `@NotAudited` for high-risk fields that do not need history.
- Isolate sensitive data into modules/stores with separate retention policies.
- Appropriate encryption and key management.
- Role-based read access, redaction in APIs.
- Audited purge/archive policies.

## 41. Envers and History Read Security

An endpoint:

```text
GET /orders/1001/history
```

may return old addresses, old prices, actor IDs, and timestamps. That data is more sensitive than the current Order screen.

Do not expose raw Envers entity objects or revision tables without authorization.

### Checklist

- Authenticate the user.
- Check permission to view **the Order and its history**.
- Check the Order's tenant.
- Apply redaction if the role cannot view old PII.
- Limit page size/rate to prevent bulk history scraping.
- Audit the act of viewing/exporting history itself if needed.
- Keep actor metadata free of leaked emails/tokens.

### Multi-tenancy

Envers tables also need tenant isolation. With shared-table tenancy, audit tables/revision metadata must be designed/queried by tenant appropriately. Do not assume every entity filter applies identically to an audit query, and do not treat a bare order ID as proof of authorization.

If using schema-per-tenant, audit tables must also exist in each schema and be migrated per tenant. Must be tested on the exact Hibernate multi-tenancy setup.

## 42. Limitations of Revision Metadata on Time and Ordering

Envers helps mark revisions, but is not a "perfect global clock".

Example of two concurrent transactions:

```text
Transaction A:
  creates revision R100
  takes long to process
  commits later

Transaction B:
  creates revision R101
  commits before A
```

Number/timestamp allocation order does not necessarily reflect exact **visible commit order** across every database/configuration.

For needs like:

- Syncing messages in exact commit order.
- Global ordering across multiple services/databases.
- Deterministic event replay.

you need transaction logs/CDC, business sequences, or a dedicated event ordering contract.

Do not attach a `REV` sequence and assume you have system-wide event ordering.

## 43. History Query Performance and Indexes

A common query:

```text
Find all revisions of entity id=1001
Sort by revision number
```

Audit tables typically need keys/indexes suited for:

- Entity ID + REV.
- REV for cross-entity queries if needed.
- Tenant ID or business dimensions if querying history by tenant.
- `REVEND` if using validity strategy.
- Modified flags and property search patterns if used.

Index choices should be measured on actual workload. Not every audit query needs a dedicated index for every property.

### Do Not Load Unbounded History

An entity can have thousands of revisions; the API should:

- Paginate or limit the history list.
- Use DTOs instead of serializing graphs.
- Return fields needed for the screen.
- Restrict unbounded queries across all entities/revisions.

If large-scale audit reporting or complex search is needed, build a separate read model/data warehouse from a reliable source instead of running Envers queries directly in hot requests.

## 44. Envers with Optimistic Locking and @Version

An entity using:

```java
@Version
private long version;
```

`@Version` helps Hibernate detect certain optimistic concurrency conflicts on the current entity. It **does not serve the same purpose** as Envers's `REV` number.

| `@Version` | Envers `REV` |
|---|---|
| Controls optimistic concurrency on entity update | Marks a change in audited entity history |
| Tied to a row/entity version | Tied to revision metadata and audit rows |
| Can be used in SQL WHERE during update | Used to query historical records |
| Does not retain all old snapshots | Envers stores audited snapshots |

Some Envers configurations do not audit the optimistic locking field by default. Check `do_not_audit_optimistic_locking_field` and the specific version if you want `@Version` stored in history.

Do not use `REV` instead of `@Version` or infer concurrency safety from the existence of audit rows.

## 45. Creating Revision Metadata for Background Jobs

In an HTTP request there may be a principal. But a task running:

```java
@Scheduled(fixedDelay = 60_000)
public void expireOrders() {
    service.expireOldOrders();
}
```

does not necessarily have a user's `SecurityContext`.

If a clear actor is needed:

```text
actor = "system:expiration-job"
jobId = "expiration-2026-11-15-001"
reason = "Expired after 30 days"
```

Define service/job identities and store trusted metadata. If a job originates from a user request, persist `requestedByUserId` alongside the job payload and enforce appropriate tenant/permission checks at execution time.

### Why Not Propagate the Entire HTTP SecurityContext Automatically?

- Thread-bound context may not follow workers.
- Tokens/principals may expire before the task runs.
- Thread pool reuse risks context leakage if not cleaned up.
- Background operations have different authorization policies than HTTP requests.

RevisionListener should retrieve the actor from an **explicitly designed audit execution context**, with a meaningful fallback like "SYSTEM" that does not obscure the true origin. Do not store passwords/access tokens in audit metadata.

## 46. History Since Audit Enablement: Is Old Data Lost?

Adding `@Audited` does not alter data in the main table. However, changes before enablement will **not be retroactively reconstructed by Envers**.

Example:

```text
2024: Customer created, email A
2025: Customer changed email B
2026: Envers enabled
2026: Customer changed email C
```

Envers can record the change from B -> C after auditing starts, but does not automatically know email A ever existed.

### If a Baseline Is Needed

You can choose a policy:

- Only expose history starting from the audit enablement date.
- Seed a baseline of current state from trusted data, marked with a `baseline` flag.
- Import old history from verified event/audit log sources.

Do not label a baseline with the date 2024 and present it as a real event if it is merely a 2026 snapshot.

## 47. A Service Returning History as a DTO Is Safer Than an Entity Graph

Response example:

```java
public record OrderRevisionView(
    long orderId,
    Number revision,
    String revisionType,
    OrderStatus status,
    BigDecimal totalAmount
) {}
```

Idea:

```java
@Transactional(readOnly = true)
public List<OrderRevisionView> history(long orderId) {
    assertCanReadOrderHistory(orderId);

    AuditReader reader = AuditReaderFactory.get(em);

    @SuppressWarnings("unchecked")
    List<Object[]> rows = reader.createQuery()
        .forRevisionsOfEntity(PurchaseOrder.class, false, true)
        .add(AuditEntity.id().eq(orderId))
        .addOrder(AuditEntity.revisionNumber().desc())
        .setMaxResults(50)
        .getResultList();

    return rows.stream().map(row -> {
        PurchaseOrder snapshot = (PurchaseOrder) row[0];
        Object metadata = row[1];
        RevisionType type = (RevisionType) row[2];

        // Extract revision number from revision entity using actual API/mapping
        // (DefaultRevisionEntity or custom revision entity).
        Number number = extractRevisionNumber(metadata);

        return new OrderRevisionView(
            snapshot.getId(),
            number,
            type.name(),
            snapshot.getStatus(),
            snapshot.getTotalAmount()
        );
    }).toList();
}
```

`assertCanReadOrderHistory` and `extractRevisionNumber` are illustrative **application helpers**, not built-in Envers APIs. In production you must implement authorization by tenant and the custom revision entity mapping in use.

### Note on Delete Rows

With REVTYPE DEL, the snapshot may only contain the ID and other fields as NULL depending on `store_data_at_delete`. The DTO should indicate "Deleted" or fetch the previous revision when prior state needs to be shown.

### Note on Paging

`setMaxResults(50)` only limits the first page; to load more, design a proper offset/keyset/paging contract and avoid unbounded history scans.

## 48. Decision Checklist: When Is Envers a Good Fit?

| Question | If the Answer Is "Yes" |
|---|---|
| Need to review entity values at previous edits? | Envers is a strong choice |
| Most changes go through Hibernate managed entity lifecycle? | Better coverage fit |
| Acceptable to create audit tables and manage separate schema? | Can be deployed sustainably |
| Need to query revisions by ID/timestamp? | AuditReader/AuditQuery are useful |
| Need to add actor/request metadata from the app? | Custom revision entity/listener |
| Need to audit only certain fields? | `@Audited`/`@NotAudited` help |
| Need to know which field changed? | Modified flags or snapshot diff |
| Need to audit DBAs/native SQL/bulk jobs too? | **Envers alone is insufficient** |
| Need every data view/export logged? | Use access audit, not just Envers |
| Need business event intent/delivery? | Use domain events/outbox |
| Need an immutable tamper-proof system? | Need tamper-resistant audit controls |
| Need to replay the whole domain from events? | Consider event sourcing |
| Have PII deletion/retention requirements? | Design audit data policy before enabling |

## 49. Practice 1: Tracking the Order Lifecycle

Create an audited entity PurchaseOrder with `id`, `status`, and `totalAmount`.

1. Create Order and commit.
2. In another transaction, transition `NEW -> PAID` and commit.
3. In a third transaction, change `totalAmount` and commit.
4. Delete Order and commit.
5. Use `AuditReader.getRevisions` to get the list of revisions.
6. Use `AuditReader.find` to view Order at the revision after creation and after payment.
7. Use `forRevisionsOfEntity` to also retrieve `RevisionType`.
8. Compare the main table and the audit table.

Answer: does one revision correspond to a setter, a flush, an HTTP request, or an ORM transaction modifying the entity?

## 50. Practice 2: Does a Rollback Create Committed History?

Scenario:

```java
@Transactional
public void changeAndFail(Long id) {
    PurchaseOrder order = repository.findById(id).orElseThrow();
    order.markPaid();
    entityManager.flush();

    throw new IllegalStateException("Simulated rollback");
}
```

Requirements:

1. Call the method in a transaction actually intercepted by the Spring proxy.
2. Catch the exception outside the transaction boundary.
3. Verify the main state in the DB has not changed.
4. Verify there is no **committed** audit revision for the rolled-back operation.
5. Compare with the case where the method returns normally and commits.

Explain why flush is not equivalent to commit.

## 51. Practice 3: Proving Bulk DML Bypasses Envers

Seed three audited Orders.

1. Use managed entity updates for each Order; observe audit revisions.
2. Use HQL:

```hql
update PurchaseOrder o
set o.status = :status
where o.id in :ids
```

3. Use an equivalent native SQL UPDATE.
4. Compare the main table and audit tables.
5. Explain why the two bulk paths do not go through the same per-entity audit lifecycle.
6. Propose a policy: forbid bulk mutations on audited aggregates, or use designed DB triggers/CDC/business audit records.

Do not work around it by manually inserting a few audit rows without proper revision/strategy semantics.

## 52. Practice 4: Actor and Request Metadata

1. Create a custom `@RevisionEntity` and `RevisionListener`.
2. Add `actorId`, `requestId`, and `tenantId`.
3. Run an authenticated HTTP request and update an audited entity.
4. Run a scheduled job without an HTTP principal.
5. Observe metadata of both revisions.
6. Design a trusted audit context so job metadata is not misattributed to another user.
7. Verify `SYSTEM`/service actor values are clear and do not mask the real actor.

Distinguish "actor metadata" from "business reason".

## 53. Practice 5: Field Snapshots and Modified Flags

Create Order with status and amount:

1. Enable normal auditing; read snapshots of two revisions.
2. Write a function comparing snapshots to see which field changed.
3. Enable `withModifiedFlag` on the entity or appropriate field.
4. Observe the `*_MOD` columns generated in the test audit table.
5. Query history for revisions that changed `status`.
6. Evaluate schema/storage overhead.
7. Ask yourself: does a modified flag tell you "why it changed"?

If production already has history, do not enable modified flags and assume flags on old revisions are automatically backfilled accurately. A migration policy is needed.

## 54. Practice 6: Auditing Relations

Create Customer, PurchaseOrder, and OrderLine.

1. Audit Order and Customer.
2. Assign Order to Customer A, then switch to Customer B.
3. Change Customer A's name after Order was created.
4. Query Order at the older revision.
5. Check how the relation is resolved when the target is audited.
6. Compare with a non-audited target relation configured as `NOT_AUDITED`.
7. Add/remove OrderLines and check collection history.
8. Identify the corresponding owning side/cascade/orphan removal.

Goal: understand why "history of a root entity" does not automatically mean an accurate snapshot of the entire graph.

## 55. Practice 7: Retention and Privacy

Suppose Customer has:

```text
name
phoneNumber
address
accessToken
```

Requirements:

1. Decide which fields have a business need to be audited.
2. Do not store `accessToken` in audit history.
3. Define retention for old phone/address values.
4. Only allow authorized roles to view the timeline.
5. Design a data erasure/redaction policy.
6. Check what remains in `_AUD` and backups when Customer is deleted.
7. Distinguish backups, Envers history, and immutable security logs.

Do not treat "audit all fields" as the best default choice.

## 56. Self-Check Questions

1. What questions does Envers help answer that the current entity table cannot?
2. How does a revision differ from an HTTP request or a setter call?
3. Does Envers save a full database snapshot after every transaction?
4. How do `_AUD` and `REVINFO` differ in role?
5. Do `ADD`, `MOD`, and `DEL` describe data operations or business causes?
6. Does a change that is only flushed and then rolled back leave committed history?
7. What does `AuditReader.getRevisions` return?
8. Is `AuditReader.find` a way to edit a past entity?
9. Why does Envers not automatically know who made a change without custom metadata?
10. Why is `@PostPersist` or a revision listener not an after-commit event?
11. How do modified flags differ from a snapshot diff?
12. Does a bulk HQL UPDATE go through per-entity Envers listeners?
13. Are native SQL/DBA scripts automatically recorded by Envers?
14. Does Spring Data `@LastModifiedDate` preserve full state history?
15. Why is Envers not a transactional outbox?
16. Why is Envers not event sourcing?
17. For forensic tamper-resistant history requirements, what does Envers alone lack?
18. When enabling Envers in 2026, does it automatically know states from 2024?
19. What does `@NotAudited` mean for privacy and storage?
20. When an audited entity renames/changes a column, which other table must also be migrated?
21. What kind of metadata can ValidityAuditStrategy add?
22. Does Envers record every time a user SELECTs data?
23. Why does audit history need separate authorization/tenant isolation?
24. If a record is deleted, which fields can be NULL in the delete revision state?
25. Can you restore a past entity by calling `save` directly without checking business invariants?

**Hints:** (1) historical states; (2) an audit transaction change milestone; (3) no; (4) row history vs. revision metadata; (5) change type; (6) no; (7) list of revision numbers; (8) no; (9) needs trusted actor context; (10) commit may happen after the callback; (11) change flags vs. computing diff; (12) no; (13) no; (14) no; (15) no delivery contract; (16) stores state snapshots rather than domain event stream; (17) immutability/tamper-resistance and DB-wide coverage; (18) no; (19) excludes field from history; (20) both main and audit tables; (21) end revision; (22) no; (23) history contains sensitive data; (24) depends on store_data_at_delete; (25) no.

## 57. Principles to Remember

1. **Envers solves the need for entity state history**, especially when knowing what values an entity had at an earlier revision.
2. **Choose entities/fields to audit intentionally** using `@Audited`/`@NotAudited`; there is no need to record all data.
3. **Audit tables and revision metadata differ from the current table**. One revision can involve multiple audited entities in a transaction.
4. **Envers history is tied to tracked ORM operations and transaction commits**; flushing then rolling back does not create committed history.
5. **Envers does not automatically audit bulk HQL/native SQL, JdbcTemplate, DBA scripts, or all database triggers.** Coverage must be verified on every write path.
6. **Actor/reason are not automatic**. Custom revision metadata and business events help fill them in, but must come from trusted context.
7. **RevisionType ADD/MOD/DEL does not explain business intent.** If causes are needed, store commands/events/approvals separately.
8. **Modified flags help identify which fields changed** but carry cost and do not replace business events.
9. **Auditing relation graphs requires careful design.** A non-audited target may resolve using its current state.
10. **Envers differs from Spring Data auditing, DB triggers/CDC, outbox, and event sourcing.** Each tool addresses a different layer of requirements.
11. **Envers is not tamper-proof immutable evidence**, an access log, or backup/disaster recovery.
12. **Historical data can contain PII and consume large storage**, requiring retention, read authorization, redaction, and archive/purge strategies.
13. **Schema migrations must preserve audit tables too**, especially when renaming fields or changing enums, types, relations, or audit strategies.
14. **Do not fabricate history prior to enabling Envers** without a reliable data source.
15. **Restoring an older version is a new business operation**, requiring validation/concurrency checks and creating a new revision.

Envers's practical strength is giving a Hibernate application a consistent way to ask **"what did this entity look like?"**. When requirements shift to **"who modified all data, using what tool, why, can history be protected from tampering and replayed as business events?"**, a broader auditing architecture is needed, combining Envers with transaction design, security, domain events, database auditing, and appropriate retention policies.

### Official References

- [Hibernate Envers User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#envers)
- [Hibernate ORM Envers Javadocs — Audited](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/envers/Audited.html)
- [Hibernate ORM Envers Javadocs — AuditReader](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/envers/AuditReader.html)
- [Hibernate ORM Envers Javadocs — AuditReaderFactory](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/envers/AuditReaderFactory.html)
- [Hibernate ORM Envers Javadocs — RevisionEntity](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/envers/RevisionEntity.html)
- [Hibernate ORM Envers Javadocs — RevisionListener](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/envers/RevisionListener.html)
- [Hibernate ORM Envers Javadocs — AuditEntity](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/envers/query/AuditEntity.html)
- [Hibernate ORM Envers Javadocs — RevisionType](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/envers/RevisionType.html)
- [Spring Data JPA — Auditing](https://docs.spring.io/spring-data/jpa/reference/auditing.html)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
