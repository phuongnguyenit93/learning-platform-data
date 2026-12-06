# Reading an Entity at a Revision with AuditReader

## 1. Lesson Objectives

In a Hibernate application, an entity typically changes many times over its lifecycle. For example, an order may be created in `DRAFT` status, confirmed as `CONFIRMED`, and then moved to `PAID`. When a user asks "what did this order look like at change number 12?", querying the current `orders` table cannot answer because it normally holds only the latest state.

**Hibernate Envers** adds the ability to store and query change history for entities configured for auditing. The central API for reading history is `AuditReader`.

After this lesson, you will be able to:

- Understand what a revision is in Envers and how it differs from an entity ID or optimistic-locking version.
- Use `AuditReaderFactory.get(...)` to obtain an `AuditReader` in Hibernate/JPA.
- Call `AuditReader.find(EntityClass.class, entityId, revision)` to reconstruct entity state **at a revision**.
- Understand why you can read an entity at a revision in which that entity has no direct change record.
- Distinguish "did not exist at that time" from "was deleted at that time".
- Retrieve revision lists, correlate timestamps, and read history in a Spring service.
- Avoid wrong assumptions about associations, non-audited fields, bulk SQL, transactions, and security.
- Design integration tests and optimize history read queries for the target DBMS.

This lesson is about **reading history**. Envers does not turn history into a database backup, does not automatically track changes from tools outside Hibernate, and does not allow using historical entities as normal managed entities without careful consideration.

## 2. How Does Envers Participate in Hibernate?

In a standard JPA application:

```text
Application service
       |
       v
EntityManager / Hibernate Session
       |
       v
Current entity table: orders
       |
       v
COMMIT transaction
```

When Envers is enabled and an entity is marked audited, Hibernate integrates audit listeners with the entity lifecycle. Changes processed through the ORM are written to audit tables according to mapping:

```text
Application service
       |
       v
Hibernate Session / entity changes
       |
       +-- Current data ----------> orders
       |
       +-- Envers audit entries --> orders_AUD
       |                              |
       |                              +--> REV / REVTYPE
       |
       +-- Revision metadata ------> REVINFO
       |
       v
One local database transaction
       |
       v
COMMIT / ROLLBACK both data and audit rows
```

Audit and revision table names in the diagram are examples following common naming conventions. They can be changed via configuration, `@AuditTable`, or a custom revision entity.

Envers only stores history for entities/properties configured for auditing and changes passing through appropriate Hibernate mechanisms. An `UPDATE` run directly via native JDBC or bulk HQL may not generate per-entity Envers audit events.

## 3. What Is a Revision?

A **revision** is a numbered change milestone created by Envers to describe audit history. A single transaction modifying multiple audited entities can create **one revision identifier** shared across that transaction's changes.

Example:

```text
Revision 1:
  Order #10 created with status=DRAFT

Revision 2:
  Product #7 changed price
  (Order #10 unchanged)

Revision 3:
  Order #10 changed status=CONFIRMED
  Order #20 created

Revision 4:
  Customer #5 renamed

Revision 5:
  Order #10 changed status=PAID
```

We can ask:

```java
Order historical = reader.find(Order.class, 10L, 4);
```

Order #10's state at revision 4 is `CONFIRMED`, because the most recent change to this Order **at or before** revision 4 was revision 3. Order #10 does not need an `orders_AUD` row at revision 4.

### 3.1. Revision Is Not Entity ID

| Value | Example | Meaning |
|---|---|---|
| Entity ID | `Order.id = 10` | Identifies an Order |
| Revision number | `REV = 4` | Identifies a milestone in audit history |
| Entity version | `@Version = 2` | Used for optimistic locking on updates |
| Business status | `CONFIRMED` | Business state |

Do not use `@Version` in place of an Envers revision. Version can increment by its own rules, may not be audited as a normal field, and does not represent system-wide history.

### 3.2. Revisions Typically Belong to Persistence-Unit Scope

In a typical Envers setup, revision IDs are generated and shared among audited entities belonging to that auditing setup. Do not interpret them as "revision #4 of Order #10 alone". The list of revisions where Order #10 directly changed may only be `[1, 3, 5]`, while you can still read its state at revision 4.

When an application has multiple `EntityManagerFactory` instances, multiple databases, or separate audit setups, do not assume revision 4 in DB A corresponds to the same time/transaction as revision 4 in DB B.

## 4. Current Data Table and Audit Table Structure

Suppose the current table:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(80) NOT NULL,
    status VARCHAR(32) NOT NULL,
    total_amount NUMERIC(19, 2) NOT NULL
);
```

With Envers, conceptually the audit data looks like:

```text
purchase_orders
+----+--------------+--------+--------------+
| id | order_number | status | total_amount |
+----+--------------+--------+--------------+
| 10 | PO-001       | PAID   | 100.00       |
+----+--------------+--------+--------------+

purchase_orders_AUD
+----+-----+---------+--------------+-----------+--------------+
| id | REV | REVTYPE | order_number | status    | total_amount |
+----+-----+---------+--------------+-----------+--------------+
| 10 | 1   | ADD     | PO-001       | DRAFT     | 100.00       |
| 10 | 3   | MOD     | PO-001       | CONFIRMED | 100.00       |
| 10 | 5   | MOD     | PO-001       | PAID      | 100.00       |
+----+-----+---------+--------------+-----------+--------------+

REVINFO
+-----+--------------------+
| REV | REVTSTMP           |
+-----+--------------------+
| 1   | timestamp          |
| 2   | timestamp          |
| 3   | timestamp          |
| 4   | timestamp          |
| 5   | timestamp          |
+-----+--------------------+
```

The strings `ADD`, `MOD`, and `DEL` in the diagram are for readability; Envers's physical `REVTYPE` column usually stores numeric codes/values per mapping/provider, not necessarily those three strings. Actual structure also depends on audit strategy, naming conventions, ID mapping, and schema migrations.

With this storage, `AuditReader.find(Order.class, 10L, 4)` uses Order #10's historical row at revision 3 to construct the state at revision 4.

## 5. Adding Hibernate Envers to a Project

In Maven, you can use:

```xml
<dependency>
    <groupId>org.hibernate.orm</groupId>
    <artifactId>hibernate-envers</artifactId>
</dependency>
```

These are the artifact coordinates for modern Hibernate ORM generations. The Envers version must be **compatible with the Hibernate ORM core** in use; if using Spring Boot dependency management, let Boot or a compatible BOM manage versions instead of mixing mismatched versions.

For some older Hibernate generations, group IDs and API/integration details may differ. Before applying sample code, determine your project's Hibernate major version.

In Gradle:

```kotlin
dependencies {
    implementation("org.hibernate.orm:hibernate-envers")
}
```

The Gradle example assumes the project has dependency management or a version catalog supplying a compatible version.

### 5.1. Distinguishing Envers from Hibernate ORM

- `hibernate-core` provides ORM mechanics, `Session`, mappings, and dirty checking.
- `hibernate-envers` provides audit integration and `AuditReader`.
- Jakarta Persistence specifies `EntityManager` and standard lifecycle, but **does not define `AuditReader`**.
- `AuditReader` is a Hibernate Envers API, not portable to other JPA providers.

## 6. Marking an Entity with `@Audited`

Example of an entity with audited state:

```java
package com.example.orders.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;
import org.hibernate.envers.Audited;

@Entity
@Table(name = "purchase_orders")
@Audited
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(
            String orderNumber, BigDecimal totalAmount) {
        this.orderNumber = orderNumber;
        this.totalAmount = totalAmount;
        this.status = OrderStatus.DRAFT;
    }

    public Long getId() { return id; }
    public String getOrderNumber() { return orderNumber; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Order is not draft");
        }
        status = OrderStatus.CONFIRMED;
    }

    public void markPaid() {
        if (status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("Order is not confirmed");
        }
        status = OrderStatus.PAID;
    }
}

enum OrderStatus {
    DRAFT, CONFIRMED, PAID, CANCELLED
}
```

`@Audited` at the class level applies to persistent properties within audit scope per Envers mapping and configuration. Fields annotated with `@NotAudited` will not have full values stored in historical snapshots. Some special fields such as optimistic-locking version have their own audit policy; do not assume `@Version` equals `REV` or is always present in the audit table.

### 6.1. Why Is a No-Arg Constructor Needed?

JPA entities require a no-argument constructor with appropriate visibility; Hibernate uses instantiation/proxy mechanisms when reading data and building historical state. The example uses `protected PurchaseOrder()` to prevent client code from arbitrarily instantiating empty entities.

### 6.2. Current Mapping and Historical Mapping Are Two Contracts

Adding `@Audited` does not alter the business behavior of `PurchaseOrder.confirm()`; it adds audit persistence for changes going through Hibernate. However, as the schema evolves, audit tables also need corresponding migrations so both old and new history can be read.

## 7. Actions That Create Revisions

Service example:

```java
@Service
public class PurchaseOrderWriteService {
    private final EntityManager em;

    public PurchaseOrderWriteService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public Long create(String number, BigDecimal total) {
        PurchaseOrder order = new PurchaseOrder(number, total);
        em.persist(order);
        return order.getId();
    }

    @Transactional
    public void confirm(Long id) {
        PurchaseOrder order = em.find(PurchaseOrder.class, id);
        if (order == null) {
            throw new IllegalArgumentException("Unknown order");
        }
        order.confirm();
    }

    @Transactional
    public void markPaid(Long id) {
        PurchaseOrder order = em.find(PurchaseOrder.class, id);
        if (order == null) {
            throw new IllegalArgumentException("Unknown order");
        }
        order.markPaid();
    }
}
```

This snippet assumes Spring manages transactions via JPA, Envers is enabled, and the audit schema is ready. Each method is invoked through the Spring proxy in its own transaction, and when audited state changes are flushed/committed, Envers can create a new revision. Simply calling a setter without actually changing data does not guarantee a new audit row will appear.

### 7.1. Revisions Are Created per Audited Transaction

If one transaction modifies two audited entities, they can share a revision. If the transaction rolls back, both current changes and audit rows in the same local database transaction roll back as well.

```text
Transaction T
  UPDATE Order #10
  UPDATE Customer #5
  INSERT related audit rows
  INSERT revision metadata
COMMIT

Both changes reference revision R
```

Do not assume every SQL UPDATE or every method call creates exactly one separate revision. Lifecycle, flush, and transaction boundaries determine which audited work units get committed.

## 8. Getting AuditReader from EntityManager

In a Spring JPA application:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;

@Repository
public class PurchaseOrderHistoryRepository {

    @PersistenceContext
    private EntityManager em;

    public PurchaseOrder findAtRevision(
            Long orderId, Number revision) {
        AuditReader reader = AuditReaderFactory.get(em);
        return reader.find(
            PurchaseOrder.class, orderId, revision);
    }
}
```

`AuditReaderFactory.get(em)` creates/returns an AuditReader bound to the corresponding JPA/Hibernate persistence context. `EntityManager` must belong to the Hibernate provider and remain valid for query operations; do not use an AuditReader from one factory to read audit data for an entity managed by another factory.

You can also use Hibernate `Session`:

```java
Session session = entityManager.unwrap(Session.class);
AuditReader reader = AuditReaderFactory.get(session);
```

The EntityManager route is convenient in Spring Data JPA; the Session route fits when the application uses Hibernate APIs directly.

### 8.1. Do Not Keep One Global AuditReader

Do not store `AuditReader` as a singleton shared across all requests. It relies on a session/persistence context and should not be treated as a globally thread-safe object. Obtain a reader within the transaction/unit of work reading history.

## 9. Core Syntax: `AuditReader.find()`

Most important pattern:

```java
T historical = reader.find(
    EntityClass.class,
    entityId,
    revisionNumber);
```

Example:

```java
AuditReader reader = AuditReaderFactory.get(em);

PurchaseOrder orderAtRevision3 = reader.find(
    PurchaseOrder.class,
    10L,
    3);
```

Parameters:

| Argument | Meaning |
|---|---|
| `PurchaseOrder.class` | Entity class audited by Envers |
| `10L` | Instance identifier |
| `3` | Global revision at which you want to observe state |

The result is the entity state according to audit data **effective at the requested revision**, not necessarily an audit row created at that exact revision.

### 9.1. Conceptual Algorithm

```text
find(Order #10, revision R)
           |
           v
Find the latest audit record of Order #10
with REV <= R, per configured audit strategy
           |
       Record found?
         /     \
       NO      YES
        |       |
        v       v
      null   Is latest record DEL?
                   /       \
                 YES       NO
                  |         |
                  v         v
                null    Build historical state
```

This is a conceptual way to understand semantics, not the exact SQL Hibernate always generates. SQL depends on `DefaultAuditStrategy`, `ValidityAuditStrategy`, identifier mapping, and DBMS dialect.

## 10. Reading As-Of a Revision vs. Reading the Exact Change Row

These two questions are different:

1. "**What was Order #10's state at revision 4?**"
2. "**Did Order #10 change in revision 4?**"

With timeline:

```text
Global revision       1         2         3         4         5
Order #10 event       ADD       --        MOD       --        MOD
Order #10 status      DRAFT     DRAFT     CONFIRMED CONFIRMED PAID
```

`reader.find(PurchaseOrder.class, 10L, 4)` returns the `CONFIRMED` snapshot. It **does not prove** Order #10 was modified in revision 4.

To know which revisions have direct audit entries for Order #10, use `reader.getRevisions(...)` or the AuditQuery API.

## 11. Reading History When the Entity Did Not Exist at the Queried Revision

Suppose Order #20 was only created at revision 7:

```java
PurchaseOrder at5 = reader.find(
    PurchaseOrder.class, 20L, 5);
```

The result will be `null` because at revision 5 no historical state existed for Order #20.

This is not necessarily an error:

- The entity may not have been created yet at that revision.
- The entity may have already been deleted before that revision.
- The entity ID may not exist or audit data may not cover the history.

In a repository/service, do not return a message saying "current entity does not exist" based solely on `null` when reading history; separate historical and current semantics.

### 11.1. Validate Revision Input

Users may pass negative revisions, 0, unparseable strings, or overly large revisions. At the API boundary, validate:

```java
if (revision == null || revision.longValue() <= 0) {
    throw new IllegalArgumentException(
        "Revision must be positive");
}
```

Envers may throw an exception on invalid revisions. Do not expose provider stack traces directly in HTTP responses. For a positive revision that has never been committed, `find()` may return null if no effective data matches the query.

## 12. Reading After an Entity Is Deleted

Suppose:

```text
Revision 2: Order #10 ADD
Revision 5: Order #10 MOD
Revision 8: Order #10 DEL
```

We query:

```java
PurchaseOrder at7 = reader.find(
    PurchaseOrder.class, 10L, 7);

PurchaseOrder at8 = reader.find(
    PurchaseOrder.class, 10L, 8);

PurchaseOrder at9 = reader.find(
    PurchaseOrder.class, 10L, 9);
```

Typically:

- `at7` has the snapshot before deletion.
- `at8` is `null` because the entity was deleted at revision 8.
- `at9` remains `null` unless recreated.

Envers can store a `REVTYPE=DEL` record in the audit table. However, `AuditReader.find()` is used to ask **whether the entity existed at that revision**, not directly to fetch a "deleted entity object" after deletion.

### 12.1. Want to View the Deletion Record?

Use AuditQuery with `selectDeletedEntities=true` or read the revision prior to deletion. Whether fields are retained on the delete record depends on Envers configuration.

Example:

```properties
spring.jpa.properties.org.hibernate.envers.store_data_at_delete=true
```

`store_data_at_delete` allows saving additional data at the deletion revision in supported Envers versions. By default, only identifier/revision metadata may be present while remaining audited fields are null. Check actual configuration and schema, and do not confuse this feature with `find()` returning a live historical entity after deletion.

## 13. Getting the Revisions Where an Entity Changed

Envers provides:

```java
AuditReader reader = AuditReaderFactory.get(em);

List<Number> revisions =
    reader.getRevisions(PurchaseOrder.class, 10L);
```

Example:

```text
revisions = [1, 3, 5, 8]
```

This list contains revisions with an audit record for the entity, usually in ascending order. It excludes global revisions that modified only other entities.

One way to read all change points:

```java
for (Number revision : reader.getRevisions(
        PurchaseOrder.class, orderId)) {

    PurchaseOrder snapshot = reader.find(
        PurchaseOrder.class,
        orderId,
        revision);

    // If this is a deletion revision,
    // snapshot may be null.
}
```

For an entity with thousands of revisions, avoid running this loop unbounded in an API request since it can issue many SQL queries and instantiate large objects. Use AuditQuery/pagination when a long timeline is needed.

## 14. Getting the Latest Revision At or Before a Requested Milestone

Sometimes an API needs to show both "active state" and "when the entity last changed".

Helper example:

```java
static Number lastRevisionAtOrBefore(
        List<Number> entityRevisions,
        long requestedRevision) {

    Number last = null;
    for (Number candidate : entityRevisions) {
        if (candidate.longValue() > requestedRevision) {
            break;
        }
        last = candidate;
    }
    return last;
}
```

For example, `getRevisions() = [1, 3, 5]` and requested revision is 4, then last changed revision = 3.

This illustrates logic on an already-fetched, ascending-sorted list. With large histories, fetching the full list just to find one value is suboptimal; use AuditQuery with a revision predicate, descending order, and limit 1.

Note: "last changed revision" does not always mean the entity still exists; if the latest entry is `DEL`, the state at revisions after deletion is non-existent.

## 15. Revision Entity and Revision Time

Envers stores revision metadata, typically including revision ID and timestamp.

```java
Number revision = 5;
Date changedAt = reader.getRevisionDate(revision);
```

Display example:

```java
Instant instant = changedAt.toInstant();
String utcTime = instant.toString();
```

`getRevisionDate()` converts a revision number to the time stored in revision metadata. Be careful:

- Timestamp is metadata from when the revision was created, not automatically the "exact commit time" on a system-wide clock.
- A transaction can span a long time between revision creation and commit.
- Multiple revisions may have very close timestamps or identical precision.
- Clocks across multiple nodes may skew; design appropriate logging/clock synchronization.
- Do not treat timestamps of two independent Envers databases as a single global distributed snapshot.

### 15.1. Finding a Revision by Date and Time

Envers has an API:

```java
Number revision = reader.getRevisionNumberForDate(
    Date.from(requestedInstant));
```

This API relates a point in time to revision metadata according to Envers/provider semantics. When designing a "view at time T" endpoint, clearly define how revisions are selected at time boundaries, timezones, and when no matching revision exists yet.

Do not assume timestamp order always equals absolute commit order in concurrent or distributed systems. If "committed state at exact time T" is a strict audit contract, verify the timestamp/transaction semantics of the audit solution rather than just calling the date API.

## 16. Reading Revision Metadata Directly

Envers provides a default revision entity or an application-defined revision entity. With appropriate schema/default mapping, you can use:

```java
import org.hibernate.envers.DefaultRevisionEntity;

DefaultRevisionEntity metadata = reader.findRevision(
    DefaultRevisionEntity.class,
    5);
```

Revision metadata can reveal ID, timestamp, and custom fields if configured. The actual class name and revision entity type depend on configuration. Do not call `findRevision(DefaultRevisionEntity.class, ...)` if the application already uses another incompatible custom revision entity.

### 16.1. Global Revision vs. Entity-Specific Revision

`getRevisionDate(5)` queries metadata of global revision 5; `getRevisions(PurchaseOrder.class, 10L)` asks which revisions Order #10 has. Those are two different sets of questions.

## 17. Building a History-Reading Service with Spring Boot

An API service should:

1. Validate revision and ID.
2. Check history read permissions.
3. Obtain `AuditReader` inside a read transaction.
4. Call `find()`.
5. Convert the snapshot to a DTO **inside** the transaction, avoiding exposing proxies/lazy graphs to the web layer.
6. Return results with clear semantics when no snapshot exists.

DTO example:

```java
public record PurchaseOrderRevisionView(
    Long id,
    String orderNumber,
    String status,
    BigDecimal totalAmount,
    long requestedRevision
) {}
```

Service:

```java
@Service
public class PurchaseOrderHistoryService {

    @PersistenceContext
    private EntityManager em;

    private final PurchaseOrderAuthorization authorization;

    public PurchaseOrderHistoryService(
            PurchaseOrderAuthorization authorization) {
        this.authorization = authorization;
    }

    @Transactional(readOnly = true)
    public Optional<PurchaseOrderRevisionView> findAt(
            Long orderId, long revision) {

        if (orderId == null || revision <= 0) {
            throw new IllegalArgumentException(
                "Order ID and positive revision required");
        }

        authorization.requireHistoryReadAccess(orderId);

        AuditReader reader = AuditReaderFactory.get(em);
        PurchaseOrder historical = reader.find(
            PurchaseOrder.class, orderId, revision);

        if (historical == null) {
            return Optional.empty();
        }

        return Optional.of(new PurchaseOrderRevisionView(
            historical.getId(),
            historical.getOrderNumber(),
            historical.getStatus().name(),
            historical.getTotalAmount(),
            revision));
    }
}
```

The example assumes `PurchaseOrderAuthorization` is an application service capable of checking permissions on historical data too. It must actually be implemented; never treat a stubbed method without code as proof of complete security.

### 17.1. Why `@Transactional(readOnly = true)`?

This annotation clearly defines a read service boundary, creates a persistence context suitable for JPA queries, and may affect flush mode/hints depending on integration. However:

- It does not guarantee the query reads a consistent snapshot if transaction isolation is insufficient.
- It does not automatically forbid all write SQL in the DB.
- It does not automatically apply authorization or tenant filtering on audit tables.

For consistency across multiple reads, define specific isolation and DBMS semantics. For security, check permissions in the application or use appropriate database permissions/RLS.

## 18. Writing a Controller Returning Clear Responses

Example:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderHistoryController {
    private final PurchaseOrderHistoryService history;

    public OrderHistoryController(PurchaseOrderHistoryService history) {
        this.history = history;
    }

    @GetMapping("/{id}/revisions/{revision}")
    public ResponseEntity<PurchaseOrderRevisionView> getRevision(
            @PathVariable Long id,
            @PathVariable long revision) {

        return history.findAt(id, revision)
            .map(ResponseEntity::ok)
            .orElseGet(() ->
                ResponseEntity.notFound().build());
    }
}
```

This API treats "no snapshot at requested revision" as 404, but an application may need other semantics: distinguishing an order not yet created, deleted order, missing audit history, or requesting a revision beyond current. This decision belongs to the API contract and should not be arbitrarily inferred from `null`.

Always verify authorization **before returning any historical data**. For sensitive resources, you may intentionally conceal whether an ID exists if the user lacks access.

## 19. Why Not Return Historical Entities Directly Over REST?

Do not have the controller do:

```java
return auditReader.find(PurchaseOrder.class, id, revision);
```

and hand the whole entity to Jackson for serialization. Risks:

- Lazy associations can emit extra SQL after the read transaction ends.
- Jackson may traverse bidirectional graphs causing cycles or oversized payloads.
- Entities may contain internal fields the client should not see.
- Mapping changes break the JSON API contract unexpectedly.
- Historical data may contain PII no longer present in the current entity.

DTOs at the service boundary control which historical fields are exposed, standardize enum/number/time formats, and bound the graph read.

## 20. Historical Entities Are Not Managed Current State

An object obtained from Envers represents **historical state**. Do not treat it as a current entity to modify and call `save()` or `merge()`:

```java
PurchaseOrder historical = reader.find(
    PurchaseOrder.class, id, oldRevision);

// Do not do this reflexively:
// em.merge(historical);
```

If `merge()` copies old state onto the current managed entity, the application may accidentally **overwrite newer data**, violate versions/invariants, bypass domain transitions, or create another audit entry without proper restore meaning.

If a "restore state at revision X" feature is needed, create a **new business command**:

1. Read the historical snapshot.
2. Load the current managed entity.
3. Check permissions and current business invariants.
4. Explicitly choose which fields are allowed to be restored.
5. Apply changes through domain methods or version-aware logic.
6. Commit a current transaction; Envers records a **new revision** representing the restore action.

Restoring state is a new change, not rewinding the global revision clock.

## 21. Differences Between Revisions and Audit Queries

If you only need one entity at one point, `AuditReader.find()` is the simplest API.

If you need to:

- List the most recent changes.
- Filter by `RevisionType.ADD/MOD/DEL`.
- Paginate a timeline.
- Retrieve revision metadata alongside.
- Filter multiple IDs or audited attributes.
- Find audit rows at one specific revision.

then `AuditReader.createQuery()` and `AuditEntity` are usually more suitable.

```java
AuditReader reader = AuditReaderFactory.get(em);

List<?> results = reader.createQuery()
    .forRevisionsOfEntity(
        PurchaseOrder.class,
        false, // selectEntitiesOnly
        true)  // selectDeletedEntities
    .add(AuditEntity.id().eq(orderId))
    .addOrder(AuditEntity.revisionNumber().desc())
    .setMaxResults(20)
    .getResultList();
```

With `selectEntitiesOnly=false`, each result is typically a triple:

```java
for (Object value : results) {
    Object[] row = (Object[]) value;

    PurchaseOrder entityState = (PurchaseOrder) row[0];
    Object revisionEntity = row[1];
    RevisionType changeType = (RevisionType) row[2];

    // Read changeType and revision metadata.
}
```

The concrete type of `revisionEntity` depends on revision entity configuration. `selectDeletedEntities=true` allows receiving audit entries for deletions; it does not mean every property of the deleted snapshot is stored.

## 22. Finding an Audit Entry at Exactly a Specified Revision

When you want to know "did Order #10 change at revision 4?", filter **equal** to revision:

```java
List<?> changes = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.id().eq(10L))
    .add(AuditEntity.revisionNumber().eq(4))
    .getResultList();
```

If Order #10 was not modified at revision 4, the list can be empty even though:

```java
reader.find(PurchaseOrder.class, 10L, 4)
```

still returns a valid historical Order. This is the core difference between **state at a revision** and **a change event at a revision**.

Do not build a "view state at R" API by requiring an audit entry with `REV = R`; that will falsely report "no data" at points where only other entities were modified.

## 23. Using AuditQuery to Identify the Most Recent Change

Example querying audit rows at or before the requested revision:

```java
List<?> rows = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.id().eq(orderId))
    .add(AuditEntity.revisionNumber().le(requestedRevision))
    .addOrder(AuditEntity.revisionNumber().desc())
    .setMaxResults(1)
    .getResultList();

if (!rows.isEmpty()) {
    Object[] record = (Object[]) rows.get(0);
    RevisionType type = (RevisionType) record[2];
    // type can be ADD, MOD, or DEL.
}
```

This query is useful when, beyond state, you need metadata of the latest change. When you only need whether the entity existed at R, prefer calling `reader.find()` directly to reduce code and avoid reimplementing audit strategy logic.

## 24. Reading Two Consecutive Revisions to Compare State

Suppose you want to display "before and after":

```java
PurchaseOrder before = reader.find(
    PurchaseOrder.class, orderId, revisionBefore);

PurchaseOrder after = reader.find(
    PurchaseOrder.class, orderId, revisionAfter);
```

Then compare audited fields:

```java
public record OrderChangeView(
    String statusBefore,
    String statusAfter,
    BigDecimal totalBefore,
    BigDecimal totalAfter
) {}

static OrderChangeView diff(
        PurchaseOrder before,
        PurchaseOrder after) {
    return new OrderChangeView(
        before == null ? null : before.getStatus().name(),
        after == null ? null : after.getStatus().name(),
        before == null ? null : before.getTotalAmount(),
        after == null ? null : after.getTotalAmount());
}
```

This is an example comparing a chosen set of fields, not a general-purpose diff engine. Define semantics for create/delete, numerical precision, associations, and non-audited fields.

### 24.1. Before/After Revisions Are Not Necessarily Consecutive Numbers

If Order #10 has revisions `[1, 3, 5]`, comparing the second change typically compares snapshot 1 with snapshot 3, not 2 with 3. Revision 2 may belong to a different Product and did not modify Order.

Fetch `getRevisions(Order.class, id)` first to identify the entity's change revision pairs, or use AuditQuery for a timeline.

## 25. How Should Associations in Historical Snapshots Be Understood?

An entity often references another entity:

```java
@Entity
@Audited
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;
}

@Entity
@Audited
public class Customer {
    @Id
    private Long id;

    private String name;
}
```

When an association is validly audited, Envers can reconstruct the relationship at the corresponding revision's historical state. However, do not assume any loaded graph is complete or always cached.

### 25.1. Case Where Both Entities Are Audited

Suppose:

```text
Revision 1: Customer #5 name="An"
Revision 2: Order #10 points to Customer #5
Revision 3: Customer #5 name="An Nguyen"
```

When reading Order #10 at revision 2 and accessing the historical Customer accordingly, Envers's goal is to show the relationship snapshot at the queried point per mapping. However, lazy loading, proxy/query construction, and relation mapping capabilities still depend on version/configuration.

Do not test only scalar `order.status` and claim association history works; write integration tests for the relationships actually displayed.

### 25.2. Case Where Target Is Not Audited

An audited entity referencing a non-audited lookup table can use:

```java
@Audited(
    targetAuditMode = RelationTargetAuditMode.NOT_AUDITED)
@ManyToOne(fetch = FetchType.LAZY)
private Country country;
```

This example assumes `Country` is not audited and relation mapping is appropriate. With `RelationTargetAuditMode.NOT_AUDITED`, the target part may resolve to **the current state** of the lookup entity, not Country's history at the old revision.

Therefore, a historical Order may display the latest Country name instead of the Country name at order placement time. If historical accuracy is required, audit the target or store a suitable snapshot value at transaction time.

### 25.3. Target Deletion and Referential Integrity

If a historical Order references a non-audited entity that has been deleted in the current database, loading the relation may fail or not return the expected object depending on mapping. Do not build an audit API that blindly depends on current targets if retention policy allows deleting targets.

## 26. Collection History Is Not Always Cheap

Example:

```java
@OneToMany(
    mappedBy = "purchaseOrder",
    fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();
```

When `PurchaseOrder` and `OrderLine` are fully audited, reconstructing the collection at a revision may require multiple queries against audit tables and link tables, depending on mapping. If an Order has 3,000 lines but the UI only needs status and total, do not load the entire collection.

Points to consider:

- Collections may use separate audit join tables.
- `@ManyToMany` and owning relationships have different mappings from `@OneToMany`.
- Lazy fetching requires an active Session/EntityManager.
- An API listing 100 historical orders can cause N+1 audit queries when traversing associations.
- Auditing large collections over time can be costly in storage and queries.

Design DTOs fetching only fields needed for display. If a line timeline or collection diff is needed, build a separate query/endpoint with pagination/limits.

## 27. `@NotAudited` Makes Historical Snapshots Incomplete

Example:

```java
@Entity
@Audited
public class Customer {
    @Id
    private Long id;

    private String displayName;

    @NotAudited
    private String currentSupportNote;
}
```

When reading Customer at an older revision, `displayName` can be restored from audit history; `currentSupportNote` is not stored as a historical field. Do not expect that field to reflect past values.

This affects:

- Revision comparison DTOs.
- Audit report exports.
- Data restoration.
- Security/retention rules.

Before deciding to audit an entity, determine **which fields must have historical evidence** and which fields should not be saved for privacy or storage reasons.

## 28. How Does Soft Delete Differ from Hard Delete?

Hard delete:

```java
em.remove(order);
```

Typically creates an audit deletion entry for an audited entity per lifecycle.

Soft delete:

```java
order.setDeleted(true);
```

Is an update to the `deleted` field, which can produce a `MOD` audit record instead of `DEL` if that field is audited. Then:

```java
reader.find(PurchaseOrder.class, id, revisionAfterSoftDelete)
```

may still return the historical entity with `deleted=true`, because the physical row still exists and Envers recorded an update, not an entity deletion.

Do not conclude `find()` always returns null after a business "delete". Know whether the system uses a soft-delete flag, a Hibernate-specific soft-delete feature, or actual `EntityManager.remove()`.

### 28.1. Query Restrictions on Current Data

A Hibernate filter or query restriction used to hide soft-deleted entities from normal queries does not automatically prove `AuditReader` applies the same restriction. Security and historical semantics must be tested separately.

## 29. AuditReader Does Not Automatically Enforce Business Authorization

A history-reading API can expose more data than a current-state reading API:

- Old names, old emails, and previously saved addresses.
- Information removed from the current table.
- Past prices, discount policies.
- Order status before cancellation.
- Who performed the change if custom revision metadata stores it.

Therefore you must:

1. Authenticate the caller.
2. Check permission to view the entity's history.
3. Determine whether permissions apply based on **current state**, historical state, or both, depending on business rules.
4. Restrict returned fields via DTO.
5. Log audit access events when sensitive data is read.
6. Apply retention and historical data deletion per appropriate policy/law.

Do not assume that because normal repositories have `WHERE tenant_id = ...`, `AuditReader.find()` automatically adds the tenant predicate as expected.

### 29.1. Tenant Isolation

If multiple tenants share audit tables, check mappings, tenant discriminators, DB-level RLS, and how the reader queries. Solutions with session-level tenant filters or schema-based multi-tenancy must be tested with actual audited mappings.

Tenant ID and security context must come from trusted server-side sources; do not use an arbitrary `tenantId` from a query parameter for access control. A historical ID can leak sensitive data if scope verification is missing, even when the current record no longer exists.

## 30. Transaction Scope When Reading History

Recommended pattern for reading multiple audit values in a service:

```java
@Transactional(readOnly = true)
public OrderHistoryView view(Long id, long revision) {
    AuditReader reader = AuditReaderFactory.get(em);

    PurchaseOrder state = reader.find(
        PurchaseOrder.class, id, revision);

    Date revisionTime = reader.getRevisionDate(revision);

    return toView(state, revision, revisionTime);
}
```

Inside a read transaction:

- Persistence context and JDBC resources have clear lifecycles.
- Needed lazy audited relations can be initialized before the service returns a DTO.
- Exceptions and timeouts are managed by Spring.

However, `readOnly=true` does not determine isolation on its own. If the service reads multiple audit tables concurrently with writes, understand consistency guarantees per DBMS and transaction isolation.

### 30.1. Do Not Keep a Session Open During Long Response Streaming

If exporting a history report of hundreds of thousands of rows and holding a transaction open for the entire client download, database resources/locks can be held too long. Design dedicated pagination, streaming strategies, and transaction boundaries instead of loading all entities into memory.

## 31. Do Not Treat an Entity Revision as a "System-Wide Snapshot"

A revision lets Envers position audited state at a logical point within that audit setup. It does not automatically create:

- A transactionally consistent snapshot of **all databases** across microservices.
- A snapshot of non-audited tables.
- A snapshot of data written via JDBC/native SQL outside listeners.
- A snapshot of files/object storage, message brokers, or external APIs.
- A full copy of all entity properties if `@NotAudited` is used.

If reproducing a historical business decision is required, combine Envers with domain events, immutable snapshots, audit logs in other systems, and revision metadata. Do not promote `AuditReader.find()` as a full-system backup/restore solution.

## 32. Impact of Bulk HQL, Native SQL, and JDBC

Example:

```hql
update PurchaseOrder o
set o.status = :status
where o.createdAt < :cutoff
```

A bulk HQL update does not load each managed entity and does not trigger full per-entity lifecycle/callbacks as individual entity edits do. Envers relies on Hibernate's audit event integration, so **do not assume bulk HQL mutations will create corresponding `*_AUD` rows for every updated row**.

Similarly:

```sql
UPDATE purchase_orders
SET status = 'CANCELLED'
WHERE id = 10;
```

when executed directly via JDBC/admin SQL, does not automatically create an Envers revision via Hibernate listeners.

### 32.1. Consequence When Reading AuditReader

Suppose:

```text
Revision 10: Order #10 status=CONFIRMED (Envers)
Native SQL:   Order #10 status=PAID      (no audit entry)
Revision 11: Customer #5 renamed         (Envers)
```

Then:

```java
reader.find(PurchaseOrder.class, 10L, 11)
```

may continue returning `CONFIRMED` according to audit history, even though the current table has `PAID`. That is not a bug in `find()`; audit history simply never recorded changes made outside Envers.

If batch mutations are mandatory, design separate auditing (database triggers, explicit audit writes, CDC/event log...) and evaluate synchronization with Envers. Do not arbitrarily insert `_AUD` rows without understanding revision metadata, audit strategy, composite keys, and transaction semantics.

## 33. Using AuditTable and Custom Naming

Envers typically uses a suffix such as `_AUD` for audit tables, but this can be customized:

```java
@Entity
@Audited
@AuditTable(name = "purchase_orders_history")
public class PurchaseOrder {
    @Id
    private Long id;
}
```

When reading via `AuditReader`, the application still uses the entity class and revision, **not writing the history table name directly into the API**. Hibernate/Envers reads mapping metadata to generate the corresponding queries.

If a migration renames the audit table without updating the mapping, AuditReader may fail with "relation/table not found". Thus Envers schema must be version-managed in sync with entity mappings.

## 34. Two Audit Strategies Affect History Read SQL

Envers has strategies such as:

- **DefaultAuditStrategy:** determines valid state at R based on the latest revision at or before R, typically using a subquery to select the matching audit row.
- **ValidityAuditStrategy:** also stores the validity end of the audit row, allowing queries by validity range in suitable scenarios.

Conceptual model:

```text
Default:
   ID=10, REV=1, status=DRAFT
   ID=10, REV=3, status=CONFIRMED
   ID=10, REV=5, status=PAID

  read at REV 4 -> select highest REV <= 4

Validity:
   ID=10, REV=1, REVEND=3, status=DRAFT
   ID=10, REV=3, REVEND=5, status=CONFIRMED
   ID=10, REV=5, REVEND=NULL, status=PAID

  read at REV 4 -> interval REV <= 4 < REVEND
```

Exact `REVEND` structure, end timestamp column, and provider SQL depend on version/configuration. Do not switch audit strategies on a system with existing history merely by changing a property and skipping legacy data migration; backfilling validity ranges and adjusting indexes may be required.

### 34.1. Choosing Strategy by Read Workload

If an API frequently reads historical snapshots of a table with millions of audit entries, index layout and strategy can matter significantly. However, no strategy wins by default on every DBMS/volume; benchmark with realistic entity revision distributions and concurrency.

## 35. Indexes for Queries by Entity and Revision

A common Envers query pattern needs to filter:

```text
entity_id = ?
revision <= ?
order by revision desc
```

An index worth considering:

```sql
CREATE INDEX idx_order_aud_id_rev
ON purchase_orders_AUD (id, REV);
```

This is an example for a real audit schema with matching table/column names; an index may already exist from the PK or current migrations. Do not create duplicate indexes without inspecting schema/DBMS.

An audit table usually has a composite key involving `entity ID + revision`. For composite entity IDs, check the exact key columns. With ValidityAuditStrategy, indexes on end-revision/range may be needed for interval queries.

When history queries are slow, measure:

- Actual SQL generated by Envers.
- Execution plan and index usage.
- Audit rows per entity.
- Total audit table size and skew.
- Number of historical association fetches.
- Connection pool wait, query time, and memory.

An index on the current table `purchase_orders` does not help queries on `purchase_orders_AUD`.

## 36. SQL Count and N+1 When Constructing Historical Associations

If an API does:

```java
List<PurchaseOrder> snapshots = ...;
for (PurchaseOrder order : snapshots) {
    System.out.println(order.getCustomer().getName());
}
```

this can trigger many audit queries for Customer or join tables. This is the N+1 problem on the history read path.

The fix is not setting `EAGER` on every association:

1. Return only needed DTO fields.
2. Paginate timelines; do not load all revisions.
3. Batch lookups where appropriate or design use-case projections.
4. If reading a large graph is necessary, measure query counts and design custom hydration.
5. For large historical reports, use a separate read model/ETL outside interactive endpoints.

Audit query performance typically differs from current entity query performance; historical data grows over time with many repeated edits per entity.

## 37. Read Cache and History

Hibernate's first-level cache manages entities within one persistence context, while Envers has its own caching/identity mechanics on the audit read path. Do not rely on the assumption that a current entity in Hibernate L2 cache can substitute for a historical snapshot.

A current `PurchaseOrder` with status PAID cannot serve a request for revision 1 when status was DRAFT.

If the application puts Spring Cache around historical DTOs:

```java
@Cacheable(cacheNames = "order-history-view", key = "#id + ':' + #revision")
public OrderRevisionView read(Long id, long revision) {
    // ...
}
```

This is an illustrative idea; you must decide:

- Cache key includes tenant/security scope if needed.
- Might un-authorized results be cached?
- Can history be modified/backfilled/migrated making cache stale?
- Cache must never accidentally share sensitive snapshots across tenants/users.
- Historical data is usually immutable in the audit sense, yet retention/redaction policies may require cache eviction.

Do not blindly apply `@Cacheable` to all history; measure re-read frequency for the same revision and memory cost first.

## 38. Immutability and What Envers Does Not Prove

Audit tables can provide evidence of changes that went through Hibernate; however, Envers does not by default produce a cryptographically signed tamper-proof ledger or prevent DBAs from directly editing audit tables.

If the system has strict legal requirements:

- Protect permissions on audit tables.
- Record actor/change source via custom revision metadata where appropriate.
- Establish retention/archival policies.
- Consider immutable storage, signatures, or external audit trails.
- Monitor DDL/direct SQL against history tables.
- Test recovery and reconciliation.

`AuditReader.find()` solves querying state in audit data; legal-grade audit integrity also depends on architecture and operations.

## 39. Custom Revision Entity to Know Who Modified

When needing to show "who created the revision?", Envers allows a custom revision entity.

Example:

```java
@Entity
@RevisionEntity(AuditRevisionListener.class)
public class AuditRevision {

    @Id
    @GeneratedValue
    @RevisionNumber
    private int id;

    @RevisionTimestamp
    private long timestamp;

    private String actor;

    public void setActor(String actor) {
        this.actor = actor;
    }
}
```

Revision listener:

```java
public class AuditRevisionListener implements RevisionListener {

    @Override
    public void newRevision(Object revisionEntity) {
        AuditRevision revision = (AuditRevision) revisionEntity;
        String actor = AuditActorContext.currentActorOrSystem();
        revision.setActor(actor);
    }
}
```

`AuditActorContext` in the example is an application abstraction, not a built-in Envers class. It must provide a reliable actor across HTTP requests, background jobs, and message consumers. Avoid storing raw tokens or unnecessary sensitive info in the revision table.

Then you can read:

```java
AuditRevision metadata = reader.findRevision(
    AuditRevision.class, revision);
```

You do not need a custom revision entity just to read an entity at a revision. It is useful when provenance/audit metadata beyond ID and time is required.

## 40. Entity History Across Schema Changes

Suppose an old revision stored:

```text
order status = NEW
```

After several releases, the Java enum drops `NEW` and only keeps `DRAFT`, `CONFIRMED`. Hibernate may fail to deserialize the historical value `NEW`.

Schema/mapping changes to consider:

- Renaming audit columns/tables.
- Changing enum values.
- Changing converters or column SQL types.
- Splitting an entity into multiple tables or changing inheritance mapping.
- Changing identifier types.
- Changing how associations are mapped.
- Adding NOT NULL constraints affecting old audit rows.

Migrate the audit schema alongside the current schema and design for backward compatibility. For historical enum data, maintain valid mappings or migrate historical representations through a controlled process.

**Successfully reading old audit data is a contract to test after upgrades**, not just verifying the app writes new data.

## 41. Testing `AuditReader.find()` Across Multiple Transactions

Tests must prove proper as-of revision semantics, not merely that the current entity is right.

A scenario:

1. Transaction A: create Order #10, commit.
2. Transaction B: modify Order #10 to CONFIRMED, commit.
3. Transaction C: modify another audited entity, commit.
4. Read Order #10's revision list.
5. Assert Order #10 at revision B and revision C has the same state CONFIRMED.
6. Transaction D: Order #10 to PAID, commit.
7. Assert snapshots at A, B, D differ according to data.

```text
After transaction A: Order #10 = DRAFT
After transaction B: Order #10 = CONFIRMED
After transaction C: only Customer changed
After transaction D: Order #10 = PAID

Assertions:
  find(Order #10, revisionA).status == DRAFT
  find(Order #10, revisionB).status == CONFIRMED
  find(Order #10, revisionC).status == CONFIRMED
  find(Order #10, revisionD).status == PAID
```

Do not hardcode that revision IDs must be strictly 1, 2, 3, 4 if the test suite has schema seeding, multiple tests, or a database with existing history. Read actual revision numbers and assert their relationships.

## 42. Avoid Letting One `@Transactional` Test Hide Revision Boundaries

In Spring, `@DataJpaTest` normally runs each test inside a transaction rolled back after the test. If you create an entity and modify it multiple times in **the same transaction**, expecting three independent audit revisions, the test is misdesigned.

Envers typically creates revisions per audited transaction, not per `flush()` or per setter call. To test history, execute **multiple committed transactions**.

Example using `TransactionTemplate`:

```java
@SpringBootTest
class PurchaseOrderHistoryIT {

    @Autowired
    TransactionTemplate tx;

    @PersistenceContext
    EntityManager em;

    @Test
    void readsTheStateAtEarlierRevision() {
        Long id = tx.execute(status -> {
            PurchaseOrder order =
                new PurchaseOrder("PO-TEST", new BigDecimal("100"));
            em.persist(order);
            em.flush();
            return order.getId();
        });

        List<Number> firstRevisions = tx.execute(status ->
            AuditReaderFactory.get(em)
                .getRevisions(PurchaseOrder.class, id));
        Number revisionCreated = firstRevisions.get(0);

        tx.executeWithoutResult(status -> {
            PurchaseOrder order =
                em.find(PurchaseOrder.class, id);
            order.confirm();
        });

        PurchaseOrder oldState = tx.execute(status ->
            AuditReaderFactory.get(em).find(
                PurchaseOrder.class, id, revisionCreated));

        assertEquals(OrderStatus.DRAFT, oldState.getStatus());
    }
}
```

The example assumes JUnit 5, Spring Boot Test, transaction infrastructure, audit schema, and appropriate imports. The test does not place `@Transactional` over the test method; `TransactionTemplate` creates separate transactions. It still needs fixture isolation and cleanup so it does not depend on other test data.

### 42.1. Do Not Read Revisions Before Transaction Commit

After `persist()` and `flush()` but before commit, audit work does not yet have "revision visible to all other transactions" semantics. Tests/history APIs should query committed revisions from an independent transaction, unless intentionally testing intra-transaction behavior.

## 43. Testing Deletion and Revision Time

A deletion test:

```text
TX 1: create Order
TX 2: update Order
TX 3: delete Order

Expect:
  Snapshot at TX 1 revision exists
  Snapshot at TX 2 revision exists
  Snapshot at TX 3 revision is absent
  Query including deleted entities finds DEL audit record
```

A timestamp test:

```java
Date revisionDate = reader.getRevisionDate(revision);
assertNotNull(revisionDate);
```

Do not assert an exact millisecond by comparing to `Instant.now()` if the system runs concurrently, the database has different precision, or revision creation/commit is delayed. Only define acceptable bounds based on clock and test environment.

## 44. Testing Behavior When Entities Lack Audit History

Cases to include in integration tests:

| Scenario | What to Verify |
|---|---|
| Entity created after queried revision | `find()` returns null |
| Entity hard-deleted | `find()` before delete has state; at/after delete absent |
| Entity uses soft delete only | Snapshot has deleted flag instead of disappearing |
| Revision modified another entity | `find()` still returns latest state of queried entity |
| Entity lacks `@Audited` | API throws error/unsupported per Envers contract |
| `@NotAudited` field | Field does not automatically have history |
| Non-audited association target | Verify whether current state is read |
| HQL bulk update | Do not assume per-entity audit revision exists |
| Direct database SQL | Does not automatically create Envers entries |
| User lacks permission to view history | Returns appropriate error without leaking snapshot |
| Wrong tenant | Does not see history outside tenant |
| Audit schema migration | Reads both old and new revisions |

These tests uncover places where history does not cover all data, rather than merely proving the API reads one simple case.

## 45. Optimizing History APIs with Large Revision Counts

For an account edited thousands of times, an endpoint should not do:

```java
List<Number> all = reader.getRevisions(
    Customer.class, customerId);

for (Number r : all) {
    reader.find(Customer.class, customerId, r);
}
```

and return every state to the client. This can trigger many queries and spike memory.

Instead:

1. Paginate the revision timeline by cursor/limit.
2. Display only metadata in the list.
3. When the user selects a revision, call `find()` for that specific snapshot.
4. Limit associations and fields.
5. Place appropriate indexes on entity ID/revision.
6. Consider caching DTOs for frequently re-read revisions with authorization.

Endpoint example:

```text
GET /api/orders/10/revisions?limit=20&beforeRevision=600

GET /api/orders/10/revisions/587
```

The first endpoint uses AuditQuery to fetch bounded metadata/timeline; the second uses `AuditReader.find()` to build the snapshot.

## 46. Distinguishing "Read Current" from "Read at Revision"

| Question | Appropriate API | Result |
|---|---|---|
| What is the Order's current state? | `EntityManager.find(Order.class,id)` | Current DB/entity state |
| What was the Order's state at revision 14? | `AuditReader.find(Order.class,id,14)` | Historical state as-of revision |
| At which revisions did Order change? | `AuditReader.getRevisions(Order.class,id)` | List of milestones with audit entries |
| When did a revision occur? | `AuditReader.getRevisionDate(rev)` | Revision timestamp metadata |
| Who created the revision? | `findRevision(CustomRevisionEntity.class,rev)` | Custom revision metadata |
| Did Order change at exactly rev 14? | AuditQuery with `revisionNumber().eq(14)` | Rows changed at exactly rev |
| Want to view a deletion entry? | AuditQuery with `selectDeletedEntities=true` | Audit row with `RevisionType.DEL` |
| Want to restore old state? | Business command writing a new revision | Not calling `merge()` directly on historical object |

## 47. Common Pitfalls

| Symptom | Common Cause | Resolution |
|---|---|---|
| `AuditReader.find()` always null | Entity not audited, no historical state at point, wrong ID/revision/EMF | Check `@Audited`, audit data, and revision timeline |
| Reading revision 4 though entity only has [1,3] | Misunderstanding revision as per-entity edit count | `find()` uses latest state at or before milestone |
| Reading after delete returns null | `DEL` is deletion, not live state | AuditQuery to view deletion record |
| Field value missing | Field is `@NotAudited` or mapping/schema differs | Verify audit scope; do not infer history beyond scope |
| Association shows new name | Target configured not audited/current resolution | Audit target or store snapshot value |
| `LazyInitializationException` | Historical graph accessed outside persistence context | Map to DTO inside read transaction |
| No new revision after native UPDATE | Bulk/JDBC bypasses ORM audit listeners | Design another audit mechanism |
| Only one revision after multiple flushes | Same audit transaction | Use multiple committed transactions for testing |
| `ClassCastException` on revision metadata | Assumed `DefaultRevisionEntity` while using custom entity | Use actual revision class |
| History query very slow | Huge audit table, missing indexes, N+1 | EXPLAIN, indexes, pagination, and DTOs |
| 404 for a real revision | Mixing `getRevisions()` with as-of semantics | Use `find()` to read state at R |
| Cross-tenant history leaked | Missing authorization/tenant scope in read path | Enforce security and actual DB RLS/filters |
| Current entity overwritten | Accidentally merged historical object | Use a business restore command |
| Mismatch after version upgrade | Audit data schema/enum/converter not migrated | Migrations and backward-compatibility tests |

## 48. Safe Procedure for Reading a Historical Entity

**Step 1 — Identify entity and identifier.** The entity must belong to a persistence unit with Envers auditing.

**Step 2 — Determine the revision.** Positive revision number supplied by API/client or a verified timeline.

**Step 3 — Check access permissions.** Do not look only at permissions on the current entity; history may hold sensitive deleted data.

**Step 4 — Open an appropriate read transaction.** Use EntityManager/Session matching the Hibernate provider and persistence unit.

**Step 5 — Obtain the reader.** `AuditReader reader = AuditReaderFactory.get(em);`.

**Step 6 — Read the snapshot.** `reader.find(EntityClass.class, id, revision);`.

**Step 7 — Handle null explicitly.** The entity may not have been created yet, may have been hard-deleted, or may have no valid state at that milestone.

**Step 8 — Bound the graph.** Retrieve only truly needed fields/associations; never serialize the whole entity over REST.

**Step 9 — Return DTO.** Include requested revision, revision metadata if appropriate, and source/freshness info per API contract.

**Step 10 — Test.** Multi-transaction revisions, deletion, associations, security, schema migration, and performance on target DBMS.

## 49. Envers API Selection Diagram

```text
                      Need entity history?
                                |
                                v
                    Want state at revision R?
                         /                 \
                       YES                 NO
                        |                    |
                        v                    v
               AuditReader.find()     Want change events?
                        |                /           \
                        v              YES            NO
                  Snapshot null?        |              |
                    /     \             v              v
                  YES     NO      getRevisions()   Time metadata?
                   |       |            |              |
                   v       v            v              v
             Not created/ Build safe  AuditQuery      getRevisionDate()
              deleted     DTO        if details      findRevision()
                   \       /          needed           |
                    \     /             |              |
                     v   v              v              v
                    Authorization / tenant isolation
                                |
                                v
                        Transaction/read consistency
                                |
                                v
                        Bounded data response
```

## 50. Summary

`AuditReader.find(EntityClass.class, entityId, revision)` is Hibernate Envers's central API for **reading an audited entity's state at a revision**. A revision is an audit milestone within Envers's mechanism scope, not the Nth edit of each individual entity and not `@Version`. Therefore, `find()` can return a valid snapshot at a revision where that entity did not directly change: it uses the latest state still effective at or before the queried revision.

If the entity was not yet created or was already hard-deleted at the requested revision, `find()` normally returns null. To inspect change occurrences, deletion entries, or metadata, use `getRevisions()`, `getRevisionDate()`, `findRevision()`, and the appropriate AuditQuery API. With associations, non-audited targets, and `@NotAudited` fields, historical snapshots reflect only the historical scope actually recorded.

In Spring Boot, read Envers inside a service with a read transaction, obtain AuditReader from an `EntityManager` of the right persistence unit, and convert historical objects to DTOs before returning from APIs. Do not `merge()` old state directly onto a current entity to "restore". Restoring must be a business command with version checks that creates a new change.

Finally, Envers only reflects changes captured by its audit mechanism: bulk HQL/native SQL and non-Hibernate writers do not automatically create audit rows. Verify security/tenant isolation, schema migrations, indexes/performance, multiple committed transactions, and delete behavior with real integration tests.

**Principle to remember:** Reading state at a revision is an "as-of" query over history recorded by Envers, neither a query on the current table nor a lookup requiring an exact audit row at that revision number.
