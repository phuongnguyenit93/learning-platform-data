# Querying Change Events and Identifying Add, Modify, or Delete with Hibernate Envers

In an application using Hibernate ORM, current data usually only answers "what status is the order in?". However, many systems also need to know **when the order was created, how many times it was edited, which change was an add/modify/delete, who performed it, and what the previous state was**. Hibernate Envers provides a **revision**-based audit mechanism to record historical versions of entities marked with `@Audited`.

To use Envers properly, two questions must be distinguished:

1. **At which revisions did an entity change?** This is the history of **change events** with type `ADD`, `MOD`, or `DEL`.
2. **What state did an entity have at revision R?** This is an **as-of snapshot** query, even when the entity did not change at revision R itself.

The two questions can produce different results. For example, an order is created at revision 100, modified at 103, while at revision 102 only another customer changed. At revision 102, the order still exists and can be returned by `AuditReader.find`, yet **there is no MOD event for the order at revision 102**.

This lesson dives into Envers `AuditReader`, `AuditQuery`, `RevisionType`, reading revision metadata, filtering events, identifying changed fields, handling deleted records, paginating history, and important limitations when the system also uses bulk DML, JDBC, or stored procedures.

## 1. What Is Envers and What Does It Record?

Envers is Hibernate ORM's auditing module. When an entity is annotated with `@Audited` and modified through an appropriate Hibernate entity lifecycle path, Envers can write additional audit records into history tables.

Example:

```java
@Entity
@Table(name = "purchase_orders")
@Audited
public class PurchaseOrder {
    @Id
    private Long id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    private BigDecimal totalAmount;
}
```

When the application runs:

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class,
    10L
);

order.confirm();
entityManager.flush();
```

Hibernate can execute an UPDATE on the main table. Envers observes the audited entity change and writes the corresponding historical version into the audit table within the transaction.

### What Envers Does Not Automatically Provide

Envers does not automatically record:

- Every time a user opens a form or clicks a button without persisted changes.
- Every setter call.
- All domain events such as "order was paid" or "refund request approved".
- SQL writes bypassing the Hibernate entity lifecycle.
- Actor names if the application has not configured custom revision metadata.
- Exact commit timestamps in all environments.

Thus, Envers is a **history of audited entity versions**, not a full replacement for application event logs, database triggers, or CDC.

## 2. Dependency and Scope

For modern Hibernate ORM lines, the Envers module typically uses the `hibernate-envers` artifact at the same version as `hibernate-core`.

Gradle example:

```kotlin
dependencies {
    implementation("org.hibernate.orm:hibernate-envers:<hibernate-version>")
}
```

Maven example:

```xml
<dependency>
    <groupId>org.hibernate.orm</groupId>
    <artifactId>hibernate-envers</artifactId>
    <version>REPLACE_WITH_HIBERNATE_VERSION</version>
</dependency>
```

In Spring Boot, let dependency management/BOM manage compatible versions. Do not mix Hibernate Core and Envers across different major versions. If the codebase uses Hibernate 5, artifact coordinates and Jakarta/Javax namespaces may differ; verify dependencies for that exact stack.

Entities must declare `@Audited` on the appropriate class/properties. Adding the dependency does not make Envers automatically audit all entities.

## 3. Illustrative Entity for the Whole Lesson

Suppose there is an order entity:

```java
import jakarta.persistence.*;
import org.hibernate.envers.Audited;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
@Audited
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false, unique = true)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @Column(nullable = false)
    private Instant createdAt;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(String orderCode, BigDecimal amount) {
        this.orderCode = Objects.requireNonNull(orderCode);
        this.totalAmount = Objects.requireNonNull(amount);
        this.status = OrderStatus.NEW;
        this.createdAt = Instant.now();
    }

    public void confirm() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException("Cannot confirm");
        }
        status = OrderStatus.CONFIRMED;
    }

    public void changeTotal(BigDecimal newTotal) {
        if (newTotal == null || newTotal.signum() < 0) {
            throw new IllegalArgumentException("Invalid total");
        }
        this.totalAmount = newTotal;
    }

    public Long getId() { return id; }
    public String getOrderCode() { return orderCode; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
}

enum OrderStatus {
    NEW, CONFIRMED, CANCELLED
}
```

`@Audited` causes Envers to track eligible persistent properties of the entity. `@Version` is an optimistic locking field, distinct from Envers's revision number; Envers configuration commonly excludes the version field from auditing by default, though you must check your setup/version.

For a field you do not want audited:

```java
@NotAudited
private String internalCacheHint;
```

An unaudited field will not have complete value history simply because the entity has `@Audited`. Associations, collections, and embeddables carry additional mapping rules.

## 4. What Is a Revision?

A **revision** represents a historical milestone of audited changes recorded by Envers, typically bound to a transaction. One revision can contain changes to multiple entities.

Example:

```text
Transaction A:
  INSERT PurchaseOrder#10
  INSERT OrderLine#201
  INSERT OrderLine#202
COMMIT
  -> REV 41

Transaction B:
  UPDATE PurchaseOrder#10
COMMIT
  -> REV 44

Transaction C:
  DELETE PurchaseOrder#10
COMMIT
  -> REV 52
```

Revision numbers `41`, `44`, `52` are examples, not a requirement that revision numbers for the same entity be consecutive. Other transactions can create revisions in between.

### A Revision Is Not a Setter Call

```java
order.changeTotal(new BigDecimal("200000"));
order.changeTotal(new BigDecimal("250000"));
order.changeTotal(new BigDecimal("300000"));
```

If all statements are in the same transaction and Envers writes the final state, there are generally not three separate revisions just because of three assignments. Envers is not event sourcing recording every method invocation.

### Revision Number Is Not Optimistic-Lock Version

- `@Version` protects concurrent updates of the entity.
- `REV` is the audit revision key.
- Multiple entity IDs can share a single REV.
- REVs can have gaps.
- REV does not equal commit timestamp.

## 5. Domain Table, Audit Table, and Revision Table

Envers typically has an audit table named after the entity table with an `_AUD` suffix, and a default revision metadata table such as `REVINFO`.

A conceptual diagram:

```text
purchase_orders
  id
  order_code
  status
  total_amount
  created_at
  version

purchase_orders_AUD
  id
  REV
  REVTYPE
  order_code
  status
  total_amount
  created_at

REVINFO
  REV
  REVTSTMP
```

Illustrative DDL:

```sql
create table REVINFO (
    REV integer primary key,
    REVTSTMP bigint not null
);

create table purchase_orders_AUD (
    id bigint not null,
    REV integer not null,
    REVTYPE smallint,
    order_code varchar(80),
    status varchar(30),
    total_amount decimal(19,2),
    created_at timestamp,
    primary key (id, REV)
);
```

This is **illustrative** DDL, not a schema guaranteed to be generated identically by Envers. Naming strategies, revision ID generators, Dialect, inheritance, and audit strategies affect names and columns. If the application uses Flyway/Liquibase, manage the audit schema with migrations just like the main schema.

## 6. Meaning of REV, REVTYPE, and REVTSTMP

| Component | Meaning |
|---|---|
| Entity ID | Identity of the audited record |
| `REV` | Revision milestone tied to the audit transaction |
| `REVTYPE` | Entity change type |
| `REVTSTMP` | Time when revision metadata was recorded |
| Audited columns | Entity state stored at the revision |

For entity Order#10:

| REV | REVTYPE | status | totalAmount |
|---:|---|---|---:|
| 41 | ADD | NEW | 250000 |
| 44 | MOD | CONFIRMED | 250000 |
| 49 | MOD | CONFIRMED | 300000 |
| 52 | DEL | *may be null* | *may be null* |

At revision 52, the DEL row usually does not hold all pre-deletion values unless `store_data_at_delete` is enabled. Do not interpret null values in a DEL row as a business update setting fields to null.

## 7. Types of Changes with `RevisionType`

Envers defines the enum:

```java
import org.hibernate.envers.RevisionType;

RevisionType.ADD
RevisionType.MOD
RevisionType.DEL
```

Meaning:

- **`ADD`:** entity was added via Envers-audited path.
- **`MOD`:** entity was updated via audited lifecycle.
- **`DEL`:** entity was removed via Envers-audited path.

In common default schemas, `REVTYPE` stores codes:

| Code | Enum | Suggested Label |
|---:|---|---|
| 0 | `RevisionType.ADD` | CREATED |
| 1 | `RevisionType.MOD` | UPDATED |
| 2 | `RevisionType.DEL` | DELETED |

Do not hardcode 0/1/2 in business services. Use the enum to avoid depending on physical representation and avoid confusion with order status.

### REVTYPE Is Not Business Semantics

`MOD` does not automatically mean "Approved", "Paid", or "Shipped". It only represents a persistence-layer change. If an API needs business labels, compare historical fields or combine with a business event log.

## 8. Obtaining AuditReader

Jakarta Persistence/Hibernate Envers provides:

```java
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;

AuditReader reader =
    AuditReaderFactory.get(entityManager);
```

In a Spring service:

```java
@Service
public class OrderHistoryService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public List<Number> getRevisionNumbers(Long id) {
        AuditReader reader =
            AuditReaderFactory.get(entityManager);

        return reader.getRevisions(
            PurchaseOrder.class,
            id
        );
    }
}
```

`AuditReader` works with the Hibernate persistence context. Keep the EntityManager/Session valid during processing, especially when historical entities have lazy associations.

## 9. `getRevisions`: Milestones Where an Entity Changed

```java
List<Number> revisions =
    reader.getRevisions(PurchaseOrder.class, 10L);
```

Example result:

```text
[41, 44, 49, 52]
```

This is useful when you only need the list of revision numbers for an entity. However, it **does not directly return RevisionType**. You cannot infer:

- The first revision is always ADD if history was truncated by retention.
- The last revision is always DEL.
- Consecutive revisions belong to the same entity.
- `getRevisions.size()` equals the number of Java setter calls.

### When Should You Choose It?

- Showing a short history by revision IDs.
- Identifying candidate revisions to fetch snapshots.
- Checking whether an entity has audited history.
- Finding the previous changed revision of the same entity.

If the UI must know ADD/MOD/DEL, use `forRevisionsOfEntity`.

## 10. `find`: Entity State at a Revision

```java
PurchaseOrder atRevision44 = reader.find(
    PurchaseOrder.class,
    10L,
    44
);
```

This is an **as-of snapshot**: the entity in its effective state at revision 44.

If Order#10 was ADDed at 41 and MODified at 44, then:

```java
PurchaseOrder at43 =
    reader.find(PurchaseOrder.class, 10L, 43);
```

may return the snapshot from revision 41, even though Order#10 did not change at 43.

```text
REV 41: Order#10 ADD, status=NEW
REV 42: Customer#20 MOD
REV 43: Product#9 MOD
REV 44: Order#10 MOD, status=CONFIRMED

find(Order#10, 43) -> status=NEW
find(Order#10, 44) -> status=CONFIRMED
```

**Do not use `find` to infer whether the entity changed at that exact revision.**

### When Does `find` Return Null?

- The entity was not yet created at that revision point.
- The entity was deleted at/before that point.
- Mapping/history conditions render state unavailable.

Therefore, `find()==null` does not by itself prove the entity **was deleted right at the queried revision**. It could also never have existed yet.

## 11. `forEntitiesAtRevision`: Set of States at a Revision

To know **all PurchaseOrders existing at revision 49**:

```java
List<?> orders = reader.createQuery()
    .forEntitiesAtRevision(PurchaseOrder.class, 49)
    .getResultList();
```

An order existing since REV 41 and unchanged at REV 49 can still appear. Thus, the result **is not the list of orders modified at REV 49**.

Comparison:

| API | Question |
|---|---|
| `getRevisions(Order.class,id)` | At which revisions did this ID change? |
| `find(Order.class,id,rev)` | What state did this ID have at rev? |
| `forEntitiesAtRevision(Order.class,rev)` | Which IDs existed at rev and with what state? |
| `forRevisionsOfEntity(Order.class,false,true)` | What are Order's ADD/MOD/DEL change events? |

This comparison table is essential before building an audit screen.

## 12. `forRevisionsOfEntity`: Querying Change Events

This is the central API when you need to identify **add/modify/delete**:

```java
import org.hibernate.envers.query.AuditEntity;
import org.hibernate.envers.query.AuditQuery;

AuditQuery query = reader.createQuery()
    .forRevisionsOfEntity(
        PurchaseOrder.class,
        false,
        true
    )
    .add(AuditEntity.id().eq(orderId))
    .addOrder(AuditEntity.revisionNumber().asc());

List<?> rows = query.getResultList();
```

Two boolean parameters:

```java
forRevisionsOfEntity(
    PurchaseOrder.class,
    selectEntitiesOnly,
    selectDeletedEntities
)
```

- `selectEntitiesOnly=false`: results include entity snapshot, revision metadata, and RevisionType.
- `selectDeletedEntities=true`: includes DEL audit rows.
- If `selectEntitiesOnly=true`, the query usually returns entity versions directly without the RevisionType tuple.
- If `selectDeletedEntities=false`, DEL rows are excluded from results.

**To build a complete ADD/MOD/DEL timeline, normally use `false, true`.**

## 13. Reading the Result Tuple Properly

When `selectEntitiesOnly=false`, each result is typically `Object[]`:

```text
tuple[0] : entity snapshot
tuple[1] : revision entity metadata
tuple[2] : RevisionType
```

Example:

```java
for (Object raw : rows) {
    Object[] tuple = (Object[]) raw;

    PurchaseOrder snapshot =
        (PurchaseOrder) tuple[0];

    Object revisionMetadata =
        tuple[1];

    RevisionType type =
        (RevisionType) tuple[2];

    switch (type) {
        case ADD -> System.out.println("Added");
        case MOD -> System.out.println("Modified");
        case DEL -> System.out.println("Deleted");
    }
}
```

### Two Common Cast Mistakes

**Wrong 1:**

```java
PurchaseOrder order = (PurchaseOrder) rows.get(0);
```

Wrong if the query returns tuples.

**Wrong 2:**

```java
Object[] tuple = (Object[]) rows.get(0);
```

Wrong if you built the query with `selectEntitiesOnly=true` and results are entity instances.

When an audit query uses custom projections, result shape can change. Always check the actual API signature and query configuration.

## 14. Choosing the Right Pair of Booleans

| API Call | Result | Use When |
|---|---|---|
| `forRevisionsOfEntity(E.class,true,false)` | ADD/MOD entity snapshots, omitting DEL | Only need versions with data |
| `forRevisionsOfEntity(E.class,true,true)` | Entity snapshots including deletion revisions | Do not need type metadata |
| `forRevisionsOfEntity(E.class,false,false)` | Tuples snapshot/metadata/type, omitting DEL | Only ADD and MOD |
| `forRevisionsOfEntity(E.class,false,true)` | Tuples snapshot/metadata/type, including DEL | Complete timeline |

If the history page requires "When was it deleted?", the last combination is better because DEL events can be clearly distinguished.

## 15. Filtering by Entity ID

```java
AuditQuery query = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.id().eq(orderId));
```

`AuditEntity.id()` represents the audited entity's ID, not the revision ID.

If the entity uses a composite key:

```java
@EmbeddedId
private OrderLineId id;
```

the passed value must match the identifier mapping. Do not substitute a random `Long` for a composite key.

In multi-tenancy, ID alone may not distinguish tenants. See also the security and tenant isolation sections.

## 16. Filtering by ADD, MOD, and DEL

### ADD Only

```java
List<?> additions = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.id().eq(orderId))
    .add(AuditEntity.revisionType().eq(RevisionType.ADD))
    .getResultList();
```

### MOD Only

```java
List<?> modifications = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.id().eq(orderId))
    .add(AuditEntity.revisionType().eq(RevisionType.MOD))
    .getResultList();
```

### DEL Only

```java
List<?> deletions = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.id().eq(orderId))
    .add(AuditEntity.revisionType().eq(RevisionType.DEL))
    .getResultList();
```

In the code above, `selectDeletedEntities=true` is required for DEL rows to appear. Avoid trying to infer event type by checking whether snapshot fields are null: deletion rows may lack audited fields, yet ADD/MOD can also have nullable properties.

## 17. Ordering by Revision Number

Use:

```java
.addOrder(AuditEntity.revisionNumber().asc())
```

to view oldest to newest.

Use:

```java
.addOrder(AuditEntity.revisionNumber().desc())
```

to view newest first.

Revision number is the standard audit ordering key. Do not use timestamp as the sole ordering key when exact revision milestone order is required, because timestamps may tie or not reflect exact commit order across concurrent transactions.

For admin screens, display both `revision number` and timestamp for easier diagnosis.

## 18. Querying the Latest Change

```java
List<?> latest = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.id().eq(orderId))
    .addOrder(AuditEntity.revisionNumber().desc())
    .setMaxResults(1)
    .getResultList();

if (!latest.isEmpty()) {
    Object[] tuple = (Object[]) latest.get(0);
    RevisionType lastType = (RevisionType) tuple[2];
}
```

If `lastType=DEL`, this is the last deletion event recorded by Envers for that entity identity. Still, soft delete, ID reuse, audit retention, and external writes must be considered before concluding the entity currently does not exist.

**To know current state, read the authoritative domain table under transaction policy**, rather than inferring everything from the audit table.

## 19. Querying Revisions After a Milestone

```java
AuditQuery query = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.id().eq(orderId))
    .add(AuditEntity.revisionNumber().gt(lastSeenRevision))
    .addOrder(AuditEntity.revisionNumber().asc());
```

Other comparators like `ge`, `le`, `lt`, `eq` can be used depending on goal.

This pattern fits an incremental timeline: the client has received up to revision 100 and only wants records with revision greater than 100.

Do not compute `lastSeenRevision + 1` expecting the next revision to exist. Revision IDs can have gaps and can be used by other entities.

## 20. Paginating Audit History

When an entity has thousands of revisions:

```java
List<?> page = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.id().eq(orderId))
    .addOrder(AuditEntity.revisionNumber().desc())
    .setFirstResult(0)
    .setMaxResults(50)
    .getResultList();
```

Fetching the entire history and slicing in Java wastes RAM and DB I/O. Audit tables usually grow indefinitely, so pagination is essential.

### Keyset Pagination by Revision

If the client has a cursor `beforeRevision`:

```java
List<?> nextPage = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.id().eq(orderId))
    .add(AuditEntity.revisionNumber().lt(beforeRevision))
    .addOrder(AuditEntity.revisionNumber().desc())
    .setMaxResults(50)
    .getResultList();
```

This avoids large offsets and reduces duplicate/skipped results as history continues growing. If no cursor is present, build the query without the `lt` condition.

## 21. Reading Revision Metadata

Envers uses a revision entity to store metadata, usually including ID and timestamp. In common default setups, the second element of the tuple is `DefaultRevisionEntity`:

```java
import org.hibernate.envers.DefaultRevisionEntity;

Object[] tuple = (Object[]) raw;

DefaultRevisionEntity revision =
    (DefaultRevisionEntity) tuple[1];

int number = revision.getId();
long epochMillis = revision.getTimestamp();

Instant when = Instant.ofEpochMilli(epochMillis);
```

**Only cast as above if the persistence unit actually uses the default revision entity.** A custom `@RevisionEntity` produces its own metadata class.

Default table/column names such as `REVINFO`, `REV`, `REVTSTMP` may change depending on mapping and naming strategy.

## 22. Getting Time via `getRevisionDate`

If you only have a revision number:

```java
Date date = reader.getRevisionDate(revisionNumber);
Instant at = date.toInstant();
```

This is a convenient API when you do not have the revision metadata tuple. However, in a long timeline, calling it for every revision increases the number of audit queries. It is better to read the timestamp directly from already-fetched metadata.

### Is This Commit Time?

Do not assume so. Revision timestamp is tied to when metadata was created per Hibernate Envers/provider, not an absolute guarantee of commit order across concurrent transactions.

If legally mandated to report "all changes committed within exact UTC interval", consider a separate authoritative commit timestamp mechanism when Envers timestamps do not suffice.

## 23. Finding a Revision Near a Point in Time

`AuditReader` has an API like:

```java
Number revisionForTime =
    reader.getRevisionNumberForDate(
        Date.from(targetInstant)
    );
```

It helps convert a timestamp to a revision per the API contract. Note:

- If no matching revision exists, the API may throw an exception.
- Timestamp precision depends on persistence representation.
- Does not guarantee the revision timestamp is exactly when the user clicked the button.
- Concurrent transactions can create differences between revision order and commit time.

Distinguish "changes that occurred during the day" from "state as-of end of day". The two reports require different queries and interpretations.

## 24. `findRevision` with Custom Metadata

If the project defines a revision entity:

```java
CustomRevisionEntity metadata = reader.findRevision(
    CustomRevisionEntity.class,
    revisionNumber
);
```

You can read actor, correlation ID, or tenant if actually stored by the custom metadata.

However, if you already queried `forRevisionsOfEntity(..., false, true)`, the second tuple element already holds the revision metadata object. Querying `findRevision` again per row can cause N+1 queries.

## 25. Creating a Custom Revision Entity to Record Actor

An illustrative custom revision entity:

```java
import jakarta.persistence.*;
import org.hibernate.envers.*;

@Entity
@Table(name = "audit_revisions")
@RevisionEntity(ActorRevisionListener.class)
public class ActorRevisionEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    @RevisionNumber
    private int id;

    @RevisionTimestamp
    private long timestamp;

    @Column(name = "actor", length = 120)
    private String actor;

    @Column(name = "correlation_id", length = 120)
    private String correlationId;

    protected ActorRevisionEntity() {}

    public int getId() { return id; }
    public long getTimestamp() { return timestamp; }
    public String getActor() { return actor; }
    public String getCorrelationId() { return correlationId; }

    public void setActor(String actor) { this.actor = actor; }
    public void setCorrelationId(String value) {
        this.correlationId = value;
    }
}
```

Listener:

```java
public class ActorRevisionListener
        implements RevisionListener {

    @Override
    public void newRevision(Object revisionEntity) {
        ActorRevisionEntity revision =
            (ActorRevisionEntity) revisionEntity;

        revision.setActor(
            AuditActorContext.currentActorOrSystem()
        );
        revision.setCorrelationId(
            AuditActorContext.currentCorrelationId()
        );
    }
}
```

`AuditActorContext` is an **application-defined** helper, not a built-in Envers class.

### Important Requirements

- Actor must come from a trusted authentication context.
- Handle background jobs and message consumers lacking an HTTP user.
- Avoid leaked thread-locals or lost context in asynchronous execution.
- Revision listener runs when the revision is created, not after commit.
- One revision can contain multiple entity changes; actor metadata belongs to the revision, not automatically a different actor per row.
- If multi-tenant, store tenant identifier appropriately per authorization policy.

## 26. Reading Custom Revision Entity in Tuples

```java
Object[] tuple = (Object[]) raw;

PurchaseOrder snapshot =
    (PurchaseOrder) tuple[0];

ActorRevisionEntity revision =
    (ActorRevisionEntity) tuple[1];

RevisionType type =
    (RevisionType) tuple[2];

System.out.printf(
    "rev=%d, actor=%s, type=%s%n",
    revision.getId(),
    revision.getActor(),
    type
);
```

When using custom revision metadata, do not cast to `DefaultRevisionEntity`.

### Filtering by Actor

```java
List<?> changesByJob = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(
        AuditEntity.revisionProperty("actor")
            .eq("system-job")
    )
    .addOrder(AuditEntity.revisionNumber().desc())
    .getResultList();
```

`revisionProperty("actor")` is a property of revision metadata, not an `actor` field in PurchaseOrder.

## 27. Wrapping Change Type in a Domain-Facing DTO

Do not expose raw Envers tuples directly over HTTP. Create explicit API types:

```java
public enum ChangeAction {
    CREATED,
    UPDATED,
    DELETED
}

public record OrderChange(
    Long orderId,
    int revision,
    Instant changedAt,
    ChangeAction action,
    String actor,
    OrderStatus status,
    BigDecimal totalAmount
) {}
```

Map the Envers enum:

```java
static ChangeAction toAction(RevisionType type) {
    return switch (type) {
        case ADD -> ChangeAction.CREATED;
        case MOD -> ChangeAction.UPDATED;
        case DEL -> ChangeAction.DELETED;
    };
}
```

If an audit entry is DEL and does not store property values at delete, the API can return `status=null` or a dedicated deletion event payload. Do not fill in the last status by assumption without reading the pre-deletion snapshot.

## 28. Service Reading a Timeline with Default Revision Entity

Example:

```java
@Service
public class OrderAuditService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public List<OrderChange> timeline(Long orderId) {
        AuditReader reader =
            AuditReaderFactory.get(entityManager);

        List<?> rows = reader.createQuery()
            .forRevisionsOfEntity(
                PurchaseOrder.class,
                false,
                true
            )
            .add(AuditEntity.id().eq(orderId))
            .addOrder(AuditEntity.revisionNumber().asc())
            .getResultList();

        List<OrderChange> result = new ArrayList<>();

        for (Object raw : rows) {
            Object[] tuple = (Object[]) raw;

            PurchaseOrder snapshot =
                (PurchaseOrder) tuple[0];

            DefaultRevisionEntity revision =
                (DefaultRevisionEntity) tuple[1];

            RevisionType type =
                (RevisionType) tuple[2];

            result.add(new OrderChange(
                snapshot.getId(),
                revision.getId(),
                Instant.ofEpochMilli(
                    revision.getTimestamp()
                ),
                toAction(type),
                null, // Default metadata does not have actor.
                type == RevisionType.DEL
                    ? null : snapshot.getStatus(),
                type == RevisionType.DEL
                    ? null : snapshot.getTotalAmount()
            ));
        }
        return result;
    }
}
```

The example requires suitable imports from `jakarta.persistence`, `org.hibernate.envers`, `org.springframework`, `java.time`, and `java.util`. The record, `toAction` helper, and entity were defined in previous sections.

This illustrates the approach with **default revision entity**. If `ActorRevisionEntity` is configured, update the cast and map actor from that custom class.

## 29. Deletion Events and `store_data_at_delete`

When an entity is removed via Hibernate's Envers-aware lifecycle, the audit table can hold a DEL row. Under the typical default `store_data_at_delete=false`, Envers usually keeps only ID/revision metadata in the DEL row, leaving audited property values null.

There is a common Envers property:

```properties
org.hibernate.envers.store_data_at_delete=true
```

When enabled per matching version/config, the DEL row can store the entity's state immediately before deletion.

| Configuration | Advantage | Trade-Off |
|---|---|---|
| Do not store data at delete | Smaller DEL row | Must look up snapshot before DEL if fields are needed |
| Store data at delete | Easier to display "before deletion" | Duplicates data, larger audit table |

### Migration Between Modes

Enabling the property today does not automatically backfill old DEL rows. APIs may need to handle two cases: older history lacking fields and newer history with fields.

Do not interpret a DEL row with `totalAmount=null` as a business action setting total to null.

## 30. Retrieving the Final State Before Deletion

Suppose:

```text
REV 41 ADD
REV 44 MOD
REV 49 MOD
REV 52 DEL
```

To display "Order had total 300,000 when deleted":

1. Identify the DEL event at revision 52 via `RevisionType.DEL`.
2. Find the previous changed revision of the same Order#10 (here 49).
3. Read the snapshot at 49.
4. Display action DELETED at revision 52's time.
5. Attach last-known state from 49 as a "before delete" field.

If IDs can be reused after deletion, the algorithm must distinguish existence lifecycles. If history was truncated by retention, the previous snapshot may be missing.

**Do not use `REV - 1` to find the entity's previous revision.** Revision 51 may belong to another entity.

## 31. Modified Flags: Knowing Which Property Changed

Envers supports modified flags, allowing tracking of field-level changes.

Example:

```java
@Audited(withModifiedFlag = true)
private OrderStatus status;
```

Or global configuration per version:

```properties
org.hibernate.envers.global_with_modified_flag=true
```

Envers can generate additional audit columns like:

```text
status_MOD
totalAmount_MOD
```

Actual names depend on naming strategy, flag suffix, and annotation overrides.

### Comparing Two Layers of Information

- `REVTYPE.MOD`: entity had an audited change at the revision.
- `status_MOD=true`: the `status` field was marked changed.
- `totalAmount_MOD=false`: total field was not marked changed in that revision.

One MOD event can have multiple true flags.

**Modified flags must be enabled and the audit schema properly migrated before querying**. Adding new flags does not retroactively populate old history accurately.

## 32. Querying When Field `status` Changed

```java
List<?> statusChanges = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.id().eq(orderId))
    .add(AuditEntity.property("status").hasChanged())
    .addOrder(AuditEntity.revisionNumber().asc())
    .getResultList();
```

If you only care about **status updates** (excluding creation/deletion), filter additionally:

```java
List<?> statusUpdates = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.id().eq(orderId))
    .add(
        AuditEntity.revisionType()
            .eq(RevisionType.MOD)
    )
    .add(AuditEntity.property("status").hasChanged())
    .addOrder(AuditEntity.revisionNumber().asc())
    .getResultList();
```

`AuditEntity.property("status")` uses the **entity persistent property name**, not necessarily the physical DB column name `status_code`.

### Is There `hasNotChanged()`?

Envers can also provide a `hasNotChanged()` predicate per property when modified flags are supported. It means the property **did not change in the revision event under examination**, not "the property never changed in the entity's lifetime".

## 33. Comparing Snapshots When Modified Flags Are Absent

If an older audit schema does not store `status_MOD`, you can compare two snapshots:

```java
PurchaseOrder before =
    reader.find(PurchaseOrder.class, orderId, 41);

PurchaseOrder after =
    reader.find(PurchaseOrder.class, orderId, 44);

boolean statusChanged =
    !Objects.equals(
        before.getStatus(),
        after.getStatus()
    );

boolean amountChanged =
    before.getTotalAmount().compareTo(
        after.getTotalAmount()
    ) != 0;
```

For `BigDecimal`, `compareTo` usually expresses numeric equality more accurately than `equals` when scale is not part of business semantics.

### Choosing the Right Previous Revision

If the entity's revisions are `41,44,49`, the previous of 49 is 44. Do not use `48` or simply `49-1`.

One way:

```java
List<Number> revisions =
    reader.getRevisions(PurchaseOrder.class, orderId);

for (int i = 1; i < revisions.size(); i++) {
    Number previousRevision = revisions.get(i - 1);
    Number currentRevision = revisions.get(i);

    // Load and diff, though current may be null if DEL.
}
```

Looping over `getRevisions` is simple but can issue many queries. For long timelines, use snapshots already returned by `forRevisionsOfEntity`.

## 34. Diffing Directly from Timeline Tuples

If history was already queried in ascending order:

```java
PurchaseOrder previous = null;

for (Object raw : rows) {
    Object[] tuple = (Object[]) raw;

    PurchaseOrder current =
        (PurchaseOrder) tuple[0];

    RevisionType type =
        (RevisionType) tuple[2];

    if (type == RevisionType.MOD
            && previous != null) {
        compareSnapshots(previous, current);
    }

    if (type == RevisionType.DEL) {
        showDeleteEventWithLastState(previous);
        previous = null;
    } else {
        previous = current;
    }
}
```

`compareSnapshots` and `showDeleteEventWithLastState` are illustrative application-written helpers.

Note:

- If a page starts mid-history, the previous snapshot is not on that page.
- DEL snapshots may lack audited field values.
- ID reuse can start a new ADD lifecycle after DEL.
- Associations may point to current non-audited entities.
- Diffing business values needs specific semantics for numerics/collections/nulls.

## 35. Custom Revision Metadata and Querying by Actor

Suppose custom `ActorRevisionEntity` has `actor` and `timestamp` fields.

Find changes made by a system job:

```java
List<?> results = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(
        AuditEntity.revisionProperty("actor")
            .eq("nightly-job")
    )
    .addOrder(AuditEntity.revisionNumber().desc())
    .setMaxResults(100)
    .getResultList();
```

`revisionProperty` queries **revision metadata**, not a property of PurchaseOrder.

If filtering by tenant is needed, define tenant identity and security policy clearly. Revision-level tenant metadata may not express enough if one transaction contains changes across multiple tenants; entity audit state must still be filtered appropriately.

## 36. All Changes of One Entity Type in a Revision

```java
List<?> changes = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(
        AuditEntity.revisionNumber()
            .eq(revisionNumber)
    )
    .getResultList();
```

This finds PurchaseOrder changes in the selected revision. If that transaction also modified Customer or OrderLine, the query still returns only **PurchaseOrder**.

If you want "every entity type modified in this transaction", Envers has cross-type revision APIs/configurations in some versions, such as tracking entity names changed in a revision. This may require configuration like `track_entities_changed_in_revision`. Do not assume querying one entity type covers the whole revision.

## 37. One Revision Can Contain Multiple Entity Changes

Example:

```text
REVINFO:
    REV = 100

purchase_orders_AUD:
    id = 10, REV = 100, REVTYPE = MOD

order_lines_AUD:
    id = 201, REV = 100, REVTYPE = ADD
    id = 202, REV = 100, REVTYPE = MOD
```

All three audit rows share the actor/time metadata of REV 100. However, modifying an OrderLine does not necessarily create a MOD on PurchaseOrder, depending on collection auditing mapping, versioning, and actual changes on the parent.

If the business needs "history of the entire aggregate", decide how child entity audit rows will be aggregated, or combine with a dedicated domain event log.

## 38. Time-Range Queries and As-Of Snapshots Are Two Different Problems

Question A:

> At the end of March 31, what was the list of existing orders?

You can determine the revision at that timestamp and use `forEntitiesAtRevision`. This is **as-of state**.

Question B:

> On March 31, which orders were created, modified, or deleted?

You must query **change events**, filtering revision timestamps/ranges and reading `RevisionType`.

Do not use `forEntitiesAtRevision` and label every result "modified today", because many entities may have existed without changing during that interval.

Revision timestamps are not necessarily absolute commit timestamps, so legal reports require clear time semantics.

## 39. Envers Limitations with Bulk DML

A bulk JPQL statement:

```java
int changed = entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = :status
    where o.createdAt < :cutoff
    """)
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

does not load and dirty-check each entity. Therefore, it **does not emit per-row Envers entity change events** like calling domain methods and flushing.

Likewise, bulk DELETE:

```java
entityManager.createQuery("""
    delete from PurchaseOrder o
    where o.status = :status
    """)
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();
```

is not equivalent to looping `em.remove(entity)` and does not automatically create DEL audit entries per row.

### When Auditing Is Mandatory

- Keep entity-by-entity operations in chunks, optionally enabling JDBC batching.
- Or design a set-based audited bulk path with clear transaction and historical data.
- Or shift coverage of all writers to appropriate triggers/CDC.

Do not mix bulk DML with Envers without addressing history gaps.

## 40. JDBC and Stored Procedures Can Also Bypass Envers

If a service uses:

```java
session.doWork(connection -> {
    try (PreparedStatement ps = connection.prepareStatement(
            "update purchase_orders set status=? where id=?")) {
        ps.setString(1, "CONFIRMED");
        ps.setLong(2, orderId);
        ps.executeUpdate();
    }
});
```

this is raw JDBC SQL; Envers does not automatically observe each row as an entity lifecycle event.

A stored procedure can update multiple tables, yet Envers cannot infer side effects inside the procedure. External scripts and ETL can also alter data without Envers history.

**The absence of a MOD row does not prove data never changed.** Inventory all write paths.

## 41. JDBC Batching vs. Bulk DML in Auditing

When Hibernate performs multiple `persist` calls or managed-entity updates through a stateful `Session`, JDBC batching groups SQL executions while entity lifecycle still runs.

Example:

```java
for (PurchaseOrder order : orders) {
    entityManager.persist(order);
}

entityManager.flush();
```

With appropriate `hibernate.jdbc.batch_size` and generator/SQL shape, Hibernate can JDBC-batch inserts. Envers still writes audit changes per entity operation.

By contrast, a bulk JPQL UPDATE is a set-based mutation, skipping per-entity auditing.

The number of **JDBC batch executions** does not equal the number of **Envers revisions**. One transaction can contain many batches yet share one audit revision for all audited changes.

## 42. Transactions and Rollback

Suppose:

```java
@Transactional
public void confirmThenFail(Long id) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    order.confirm();
    entityManager.flush();

    throw new RuntimeException("rollback");
}
```

Envers audit SQL may have already executed in the transaction, but when the transaction rolls back, audit writes also roll back under database transactional semantics.

Therefore, after rollback, history APIs should not see a committed MOD revision for the failed operation.

### Revision IDs Need Not Be Gapless

Sequences/counters allocating revision IDs may consume values before rollback. Gaps do not automatically indicate audit data corruption.

### Revision Metadata Is Not an After-Commit Event

`RevisionListener.newRevision` also runs before the transaction outcome. Do not send emails or Kafka messages from a revision listener assuming the revision has committed. For post-commit external side effects, use a transactional outbox or appropriate post-commit mechanism.

## 43. Soft Delete and REVTYPE

A soft-delete mapping can turn `remove()` into an SQL UPDATE on a flag instead of a physical DELETE. Hibernate versions have features like `@SoftDelete` or custom `@SQLDelete`.

In that case, Envers behavior must be tested per version/mapping:

- Does the remove lifecycle create a DEL row?
- Is the soft-delete flag audited?
- Are restore/undelete supported and how is history recorded?
- Are historical queries affected by current filters?

Do not hardcode "`RevisionType.DEL` = physical SQL DELETE" in business APIs if the app uses soft delete. Do not assume direct SQL updates to the soft-delete flag are audited by Envers.

## 44. Historical Associations Can Be Misleading

With an association:

```java
@Entity
@Audited
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;
}
```

If Customer is also audited, Envers can resolve historical Customer per revision mapping. If Customer is not audited, the application may configure another relation target audit mode, such as `RelationTargetAuditMode.NOT_AUDITED`, causing the association to reference current target state.

This matters when serializing an old Order snapshot: part of the graph may be **historical state**, while another part is **current state**. Do not assume the entire object graph time-traveled to the same revision.

If an API needs accurate history, DTOs should include only fields/relationships with well-defined audit semantics.

## 45. Modified Flags and Migrations

If `withModifiedFlag=true` is enabled after the system has operated for years, the audit table may need new flag columns. However, older revision rows lack reliable flag history.

A migration must decide:

1. Add the modified flag columns.
2. How values for old audit rows (nullable/default/backfill) are defined.
3. Whether legacy history APIs fall back to snapshot diffs.
4. Whether the new Envers mapping matches the schema.
5. Whether `hasChanged` queries should apply only from a certain revision boundary.

Do not run `hasChanged` over old audit history assuming all field-level changes were recorded accurately beforehand.

## 46. DefaultAuditStrategy and ValidityAuditStrategy

Envers has audit strategies affecting how historical state is found.

### DefaultAuditStrategy

An audit row typically has a starting revision. When querying state at R, Envers selects the version with the matching revision, considering deletion semantics and entity identifier.

### ValidityAuditStrategy

Can also store an ending revision to represent validity intervals, usually with columns like `REVEND` and optionally `REVEND_TSTMP`.

Example:

```text
ADD at REV=41    valid until REV=44
MOD at REV=44    valid until REV=49
MOD at REV=49    valid until REV=52
DEL at REV=52    closes entity existence
```

The two strategies can generate different as-of SQL, yet **do not change the meaning of ADD/MOD/DEL**.

Do not switch audit strategies on existing data just via a property config; migrating/backfilling ending revisions may be necessary.

## 47. Indexing Audit Tables

A current entity has just one domain row, yet may have thousands of audit rows:

```text
purchase_orders:
  id = 10, state=current

purchase_orders_AUD:
  (id=10, REV=41)
  (id=10, REV=44)
  (id=10, REV=49)
  ...
  (id=10, REV=20000)
```

Timeline queries commonly filter by `id` and sort by `REV`. Appropriate indexes speed this up.

Conceptual example:

```sql
create index ix_purchase_orders_aud_id_rev
on purchase_orders_AUD (id, REV);
```

If the audit table already has primary key `(id, REV)` and the DBMS index suffices for queries, that extra index may be redundant. Decide based on actual DDL and execution plans rather than creating every sample index mechanically.

Large queries also depend on joins with revision metadata, audit strategy, and page size.

## 48. Beware of Unbounded History Queries Across All Entities

```java
reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .getResultList();
```

On a large system, this can return millions of audit rows. Risks:

- Heap pressure/OutOfMemoryError.
- Query timeout.
- Full table scan.
- Serializing many historical associations.
- Heavy load on the production database.

Add ID, tenant, revision range, action filters, pagination, or move large exports to an offline reporting pipeline.

## 49. Multi-Tenancy and History Viewing Permissions

Audit history holds past data, potentially including data deleted from current tables. Thus, authorization for history must be strict.

A query:

```java
reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.id().eq(requestedId))
    .getResultList();
```

is not necessarily safe if:

- IDs can collide across tenants.
- A user only has permission for a subset of entities.
- An entity changed ownership across revisions.
- Audit queries do not automatically apply every filter used by current entity queries.
- Revision metadata contains PII from other users.

Require tenant-aware keys/filters and authorization at the service boundary, testing with two tenants sharing identical IDs if the model allows it.

### Never Send Snapshot Entities Straight Over the API

Convert to DTOs to restrict fields, hide sensitive audit metadata, and avoid lazy graph traversal. A user allowed to see the current order is not necessarily allowed to see every historical version of that order.

## 50. Retention and History Completeness

Audit tables can grow very fast. A policy may keep:

- All revisions for mandatory-audit data.
- 12/24 months for regular data.
- Older revisions in an archive/warehouse.
- Certain fields anonymized per privacy rules.

If history has been truncated by retention, you cannot conclude "no ADD revision" means the entity was never created. Likewise, previous snapshots used for diffs may no longer exist.

Audit rows across multiple entity types share one revision metadata row; never delete old `REVINFO` rows arbitrarily if other audit tables still reference them. With ValidityAuditStrategy, ending revision references must also be considered.

## 51. History and Personal Data Erasure Requests

Deleting an entity from a domain table does not automatically delete Envers history. If audit snapshots store email, address, or PII, they can outlive current data.

Design:

- Which fields truly need `@Audited`.
- `@NotAudited` for data that should not be versioned.
- Retention/anonymization policies.
- Audit query permissions.
- Backup and archive behavior.
- Encryption, logging, and data access reviews.
- Processes for fulfilling deletion requests per applicable law/policy.

Envers stores history; it does not implement privacy compliance automatically.

## 52. Restoring Old State: Reading Is Not Updating

`AuditReader.find` returns historical state for viewing, **not a current managed entity to mutate arbitrarily**.

Conceptually wrong:

```java
PurchaseOrder historical =
    reader.find(PurchaseOrder.class, orderId, 44);

historical.confirm();
// Do not treat this as updating the current row.
```

To restore:

1. Read the historical snapshot.
2. Verify restore permissions and business constraints.
3. Load the current managed entity via standard EntityManager.
4. Apply restored values via domain methods.
5. Let optimistic locking and database constraints guard the update.
6. Commit the transaction.
7. Envers records a **new revision** for the restore operation if audited state changed.

Do not directly `persist` an old snapshot with its old ID without explicit intent regarding recreation and identity.

## 53. Example: Restoring One Field

```java
@Transactional
public void restoreTotal(Long id, Number oldRevision) {
    AuditReader reader =
        AuditReaderFactory.get(entityManager);

    PurchaseOrder old = reader.find(
        PurchaseOrder.class,
        id,
        oldRevision
    );

    if (old == null) {
        throw new IllegalArgumentException(
            "No state at requested revision"
        );
    }

    PurchaseOrder current =
        entityManager.find(PurchaseOrder.class, id);

    if (current == null) {
        throw new IllegalStateException(
            "Order has been deleted"
        );
    }

    current.changeTotal(old.getTotalAmount());
}
```

This is a scoped restore example. If the current entity was deleted, business recreation logic must consider ID generators, external references, associations, and uniqueness. Do not blindly `merge(old)` expecting history to revert safely.

## 54. Integration Test: ADD, MOD, DEL Across Three Transactions

An important test scenario:

1. Transaction T1: persist Order, commit.
2. Transaction T2: load Order, confirm, commit.
3. Transaction T3: load Order, remove, commit.
4. Transaction T4: query audit history with a separate EntityManager.
5. Assert event types in order ADD → MOD → DEL.
6. Assert ADD/MOD snapshots have accurate values.
7. Assert DEL appears when `selectDeletedEntities=true`.
8. Assert historical as-of states before/between/after revisions.

Skeleton example:

```java
@Test
void recordsAddModifyDelete() {
    Long id = createOrderAndCommit();
    confirmOrderAndCommit(id);
    removeOrderAndCommit(id);

    List<RevisionType> types =
        readRevisionTypesInNewTransaction(id);

    assertEquals(
        List.of(
            RevisionType.ADD,
            RevisionType.MOD,
            RevisionType.DEL
        ),
        types
    );
}
```

Helpers need corresponding test infrastructure and transaction setup. Do not perform ADD/MOD/DEL in **one transaction** and expect three separate revisions; Envers records history per transaction/unit of work.

## 55. Testing That Rollback Leaves No Committed Revision

```java
@Test
void rollbackDoesNotKeepModRevision() {
    Long id = createOrderAndCommit();

    int before = readRevisionNumbers(id).size();

    assertThrows(RuntimeException.class, () ->
        transactionTemplate.executeWithoutResult(tx -> {
            PurchaseOrder order =
                entityManager.find(PurchaseOrder.class, id);

            order.confirm();
            entityManager.flush();

            throw new RuntimeException("rollback");
        })
    );

    int after = readRevisionNumbers(id).size();

    assertEquals(before, after);
}
```

After rollback, read through a fresh transaction/EntityManager. Never reuse a persistence context that hit an exception to inspect audit state.

## 56. Testing Modified Flags

With `@Audited(withModifiedFlag=true)`:

- Persist entity `status=NEW`, commit.
- Update only `totalAmount`, commit.
- Update only `status`, commit.
- Query `RevisionType.MOD` + `status.hasChanged()`.
- Assert only the revision changing status is returned.
- Same for amount.
- Verify the schema has the flag columns.
- Run against the real DBMS/driver.

If a field uses a custom converter, embeddable, or mutable type, dirty checking/flag semantics may need dedicated tests.

## 57. Testing Bulk DML Bypassing Envers

```java
@Test
void bulkUpdateSkipsPerEntityAudit() {
    Long id = createOrderAndCommit();
    int before = readRevisionNumbers(id).size();

    transactionTemplate.executeWithoutResult(tx -> {
        entityManager.createQuery("""
            update PurchaseOrder o
            set o.status = :status
            where o.id = :id
            """)
            .setParameter("status", OrderStatus.CANCELLED)
            .setParameter("id", id)
            .executeUpdate();
    });

    int after = readRevisionNumbers(id).size();

    assertEquals(before, after);
}
```

If the test proves the database changed yet Envers history did not grow, that is an important finding about **audit coverage**. Do not ignore it when compliance requires auditing every change.

## 58. Testing on a Production-Equivalent Database

Audit tables and revision metadata depend on Hibernate Dialect, generators, SQL types, and schema migrations. H2 may not reflect PostgreSQL/Oracle/MySQL/SQL Server behavior.

Use a database matching production, typically via Testcontainers or a managed test environment:

- Hibernate/Envers versions match production.
- Migrations create domain/audit schemas accurately.
- Revision ID generators/sequences work.
- Constraints and indexes exist.
- Transaction rollback is verified.
- IDENTITY/SEQUENCE behavior is checked.
- Timeline pagination has reasonable query plans.
- Custom revision actor/tenant metadata works in both HTTP and background jobs.

Do not just run `hbm2ddl.auto=create-drop` and conclude Flyway production schema is compatible.

## 59. Common Errors

### DEL Row Missing

Perhaps `selectDeletedEntities=false`. Use `true` and verify deletion went through Envers-aware entity removal.

### `ClassCastException` from `getResultList()`

`selectEntitiesOnly=false` returns `Object[]` tuples, not entities directly. Cast all three elements properly.

### Casting `DefaultRevisionEntity` Fails

The application uses a custom `@RevisionEntity`. Cast to the actual class instead.

### `find` Returns Entity at a Revision Where It Did Not Change

That is as-of semantics. Use `forRevisionsOfEntity` if you need events at that exact revision.

### Revisions Have Gaps

Do not require gapless sequences; other entities and sequence allocation/rollbacks create gaps.

### DEL Row Has Null Fields

`store_data_at_delete=false` or corresponding mapping. Fetch the last pre-delete snapshot.

### `hasChanged()` Does Not Work

Modified flags not enabled, schema missing column, or query uses wrong property name.

### Audit Missing When Using Bulk JPQL

Bulk mutations bypass per-entity Envers event listeners. Design another write/audit path.

### History Incomplete Due to Retention

Old revisions may have been purged/archived. APIs must communicate completeness limits.

### Latest Change Is MOD Yet Database Has Different State

External JDBC/procedure/ETL writers may have bypassed Envers. Audit all write paths.

## 60. Change History Design Checklist

- Which entities and properties have `@Audited`?
- Is Hibernate Envers at the same version as Core?
- Is the audit schema managed by Flyway/Liquibase?
- Is the revision entity default or custom?
- Are actor, tenant, and correlation ID needed?
- Are **change events** or **as-of snapshots** needed?
- Should DEL rows be included?
- What is `store_data_at_delete` set to?
- Can entity IDs be reused?
- Are modified flags needed for field-level diffs?
- Have old audit schemas been backfilled with flags?
- Are pagination/cursors and indexes designed?
- Is there multi-tenant authorization for historical data?
- Is PII controlled in audit APIs?
- Are there external/native/bulk write paths invisible to Envers?
- Are there soft-delete mappings or DB triggers?
- Is the audit strategy Default or Validity?
- Are revision timestamps sufficient for time-based reporting?
- Does retention/archiving truncate early history?
- Have ADD/MOD/DEL/rollback been tested on the production DBMS?
- Is N+1 avoided when reading metadata and diffs?

## 61. API Selection Flowchart

```mermaid
flowchart TD
    A["Need to query Envers"] --> B{"Main question?"}
    B --> C["At which revisions did entity change?"]
    B --> D["Entity state at revision R?"]
    B --> E["All entities existing at R?"]
    B --> F["ADD/MOD/DEL events?"]
    C --> G["AuditReader.getRevisions"]
    D --> H["AuditReader.find"]
    E --> I["forEntitiesAtRevision"]
    F --> J["forRevisionsOfEntity false,true"]
    J --> K["Filter ID / REVTYPE / revision range"]
    K --> L{"Need to know which field changed?"}
    L -->|Modified flags available| M["property.hasChanged"]
    L -->|Not available| N["Diff consecutive snapshots"]
    M --> O["Map DTO + paginate + authorize"]
    N --> O
    G --> O
    H --> O
    I --> O
```

The diagram helps separate **state at a historical point** from **change events at that point**.

## 62. An End-to-End Flow for a REST Audit Timeline

Suppose a client wants GET history of Order#10:

1. Service authenticates user/tenant authorization to read historical data.
2. Opens a read transaction, obtains `AuditReader` from `EntityManager`.
3. Uses `forRevisionsOfEntity(PurchaseOrder.class,false,true)`.
4. Filters `AuditEntity.id().eq(10L)`.
5. Sorts `revisionNumber.desc()`.
6. Applies `setMaxResults(50)` and revision cursor.
7. Unpacks tuple: snapshot, metadata, `RevisionType`.
8. Maps `ADD/MOD/DEL` to an API action enum.
9. Reads timestamp/actor from the real revision metadata class.
10. For DEL, determines whether data at delete exists or pre-delete snapshot is needed.
11. If UI requires field-level changes, uses flags or diffs.
12. Converts to DTO; never serializes entity graphs directly.
13. Returns cursor to load more.
14. Records latency and error rate metrics.
15. Tests rollback, soft delete, external writes, and audit retention.

A good API not only returns records; it accurately communicates what audit history truly **guarantees** and its known limits.

## 63. Summary: Identifying ADD/MOD/DEL Correctly with AuditQuery

Hibernate Envers allows reading entity history by revisions. To **query change events and distinguish add, modify, and delete**, remember:

1. **`@Audited`** defines which entities/properties are tracked.
2. **`REV`** is a shared revision ID for a transaction's audited changes, distinct from entity `@Version`.
3. **`REVTYPE`** is represented by `RevisionType.ADD/MOD/DEL`.
4. **`getRevisions`** returns the revision numbers where an entity changed, without event type.
5. **`forRevisionsOfEntity(Entity.class,false,true)`** is the natural choice to fetch tuples of snapshot + revision metadata + RevisionType, including DEL.
6. **`selectDeletedEntities=true`** is required if the UI needs to see deletion events.
7. **`find(Entity.class,id,R)`** returns the effective state at R, not proof that a change happened at R.
8. **`forEntitiesAtRevision`** is an as-of set query, not a list of change events at that revision.
9. **`hasChanged()` needs modified flags**; without flags, compare snapshots at revisions where the entity actually changed.
10. **DEL rows may lack property values**; use `store_data_at_delete` or pre-delete snapshots per policy.
11. **Custom `@RevisionEntity`** can add actor/correlation metadata, but does not automatically store all business events.
12. **Bulk DML, JDBC, stored procedures, and external SQL** can bypass Envers auditing; design system-wide coverage.
13. **Rollbacks do not create committed audit history**, though revision IDs may have gaps.
14. **Pagination, indexes, retention, authorization, and PII minimization** are critical as audit history scales.
15. **Integration tests on a real DBMS** should test ADD → MOD → DEL, rollback, modified flags, and query result types.

The decisive question when using Envers is: **"Do I need a snapshot of the data at that revision, or do I need to know what changed in that revision?"** Pick the right API for the question first, then use `RevisionType`, ID filters, revision metadata, and field-level diffs to construct accurate history. Once these two query forms are separated, an audit screen ceases to be a misleading list of snapshots and becomes a tool for inspecting additions, modifications, and deletions with clear meaning and well-defined boundaries.
