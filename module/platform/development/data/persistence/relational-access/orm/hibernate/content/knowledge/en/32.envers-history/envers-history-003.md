# History Tables, Revision Numbers, and Change Metadata in Hibernate Envers

In an application using Hibernate, updating an entity normally leaves only **the current state** in the business table. For example, if a customer changes their shipping address three times, the current `customer` row usually holds only the last address. If you need to answer "what was the value before editing?", "who changed it?", "what did the data look like at a previous point in time?", or "which entities were updated in the same transaction?", a history-recording mechanism is needed.

**Hibernate Envers** is an auditing module integrated with Hibernate ORM. When an entity is configured with `@Audited` and modified through ORM paths tracked by Envers, Envers can write additional data into **history tables** and associate that data with a **revision** — a change milestone in the database. A revision can also carry metadata such as timestamp and actor.

Three questions run through this lesson:

1. **What does the history table store?** Why does `product_AUD` typically contain multiple rows with the same business ID but different `REV` values?
2. **What does the revision number represent?** Is a revision one property edit, one `save()` call, or one transaction?
3. **Where does change metadata come from?** How do we read timestamp, operation type, actor/request ID, and what are the limitations of metadata?

Examples in this lesson are based on Hibernate ORM/Envers 6.x APIs in the Jakarta Persistence style. Class names, packages, options, and DDL strategies may differ across Hibernate series; check the Javadocs and actual configuration of your project before applying. Do not take illustrative schemas directly as production migrations without review.

> **Core principle:** `@Audited` determines **which entity/property has history**; `*_AUD` tables store **audited states by revision**; the revision table (commonly `REVINFO`) stores **revision event metadata**; `REV` links these tables. Envers records history through the ORM; it is not an immutable audit system, CDC, or monitor for all external SQL.

---

## 1. The Problem with Tables Storing Only Current State

Suppose the `product` table has data:

| id | sku | name | price | active |
|---:|---|---|---:|---|
| 42 | KB-01 | Mechanical Keyboard | 1,200,000 | true |

An administrator makes sequential changes:

- 08:00: adds product priced at 1,000,000.
- 10:30: changes price to 1,100,000.
- 14:15: changes display name.
- Next day: changes price to 1,200,000.

The current table only knows the final row. It **does not prove** what price was saved earlier, who changed it, or whether other orders were modified at the same time.

One way to build history yourself is writing triggers or audit tables. Envers supports this model at the ORM layer and builds audit data automatically for declared entities.

### 1.1. History Is Not Like Application Logs

A log entry:

```text
INFO Admin updated product 42
```

usually lacks exact state, may be rotated, and is hard to query by revision. A structured audit table is clearer:

```text
product_id=42, rev=17, action=MOD, price=1100000
```

However, audit records still need authorization, data protection, retention rules, and write-path controls. Do not automatically treat them as tamper-proof legal evidence.

## 2. Where Does Envers Sit in Hibernate?

```mermaid
flowchart TD
    A["Service + @Transactional"] --> B["EntityManager / Hibernate Session"]
    B --> C["Hibernate entity state + flush"]
    C --> D["SQL INSERT/UPDATE/DELETE business table"]
    C --> E["Hibernate event listeners + Envers audit work"]
    E --> F["SQL to entity_AUD"]
    E --> G["SQL to REVINFO / revision entity"]
    D --> H["Same database transaction"]
    F --> H
    G --> H
```

In supported ORM operations:

- Hibernate manages entities in the persistence context.
- On flush, Hibernate determines insert/update/delete and fires internal lifecycle events.
- Envers collects audit work and issues SQL for audit rows.
- In a typical database transaction setup, business data, audit rows, and revision metadata participate in **the same transaction**.
- If the transaction rolls back, changes in both business and audit tables roll back too.

Envers **does not** rely on every repository method manually writing logs. Therefore Spring Data JPA `save()`, JPA `EntityManager`, and Hibernate `Session` can all participate in auditing when going through operations tracked by Envers.

### 2.1. Envers vs. Spring Data Auditing

| Aspect | Hibernate Envers | Spring Data JPA Auditing |
|---|---|---|
| Focus | Store historical states by revision | Populate `createdBy`, `lastModifiedBy`, `createdDate`... |
| Data stored | `*_AUD` rows + revision entity | Fields on the current entity |
| Querying old versions | Has `AuditReader`/`AuditQuery` | Not built in |
| ADD/MOD/DEL operation type | `REVTYPE` | No standard revision type |
| Actor | Can extend revision entity/listener | `AuditorAware` for auditing fields |
| Coverage of native/bulk SQL | Does not auto-audit bulk/direct DB changes | Also does not auto-guarantee per-entity callbacks |

The two solutions can complement each other. Do not confuse `@CreatedDate` with `@RevisionTimestamp`.

## 3. Adding the Envers Dependency

Gradle example in a Spring Boot application:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.hibernate.orm:hibernate-envers'
    runtimeOnly 'org.postgresql:postgresql'
}
```

With Maven, the corresponding dependency typically has coordinates:

```xml
<dependency>
  <groupId>org.hibernate.orm</groupId>
  <artifactId>hibernate-envers</artifactId>
</dependency>
```

The examples above assume Spring Boot dependency management provides a compatible version. Without a BOM, you must specify **an Envers version compatible with Hibernate ORM**. Do not arbitrarily mix Hibernate core 6.x with Envers 5.x or 7.x.

### 3.1. Checking Runtime Version

```java
String version = org.hibernate.Version.getVersionString();
System.out.println(version);
```

In an actual build, inspect resolved dependencies to ensure `hibernate-core` and `hibernate-envers` match the release train. When upgrading Hibernate, test mappings, audit schema, and existing history, not just current CRUD.

### 3.2. Jakarta Packages and Older Versions

In Hibernate ORM 6.x, entity mappings typically use `jakarta.persistence.*`. Older Hibernate 5.x projects may still use `javax.persistence.*` and different artifact/module names. Do not copy imports from old tutorials and assume only `@Audited` needs to change.

## 4. Marking an Audited Entity with `@Audited`

Entity:

```java
import jakarta.persistence.*;
import org.hibernate.envers.Audited;
import java.math.BigDecimal;

@Entity
@Audited
@Table(name = "product")
public class Product {

    @Id
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 64)
    private String sku;

    @Column(name = "display_name", nullable = false, length = 200)
    private String displayName;

    @Column(name = "unit_price", nullable = false, precision = 18, scale = 2)
    private BigDecimal unitPrice;

    @Column(nullable = false)
    private boolean active;

    @Version
    private long version;

    protected Product() {}

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getDisplayName() { return displayName; }
    public BigDecimal getUnitPrice() { return unitPrice; }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        this.unitPrice = newPrice;
    }

    public void rename(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.displayName = name;
    }
}
```

`@Audited` tells Envers that the entity needs to be tracked. When `Product` is inserted/updated/deleted through supported Hibernate ORM paths, Envers records history by revision.

### 4.1. What Does Not Happen?

`@Audited` does not:

- Write a copy every time there is a `SELECT`.
- Automatically audit every table in the database.
- Capture all SQL sent from JDBC outside Hibernate.
- Emit a new revision just because a service calls a getter.
- Create an actor ID if you have not configured actor metadata.
- Replace transactions or optimistic locking.
- Guarantee every field outside annotations is stored in history.

### 4.2. Auditing by Property

If a field does not need auditing:

```java
import org.hibernate.envers.NotAudited;

@NotAudited
@Column(name = "temporary_render_cache")
private String temporaryRenderCache;
```

This field remains a current entity attribute but does not participate in Envers history in the normal way. When reading an audit record, do not expect this field's historical value to be restored.

## 5. Business Table, Audit Table, and Revision Table

For `Product`, a typical schema has three parts:

```text
product       -> Current state
product_AUD   -> Multiple historical versions of product
REVINFO       -> Shared revision metadata for audited entities
```

Exact default names and DDL depend on naming strategy, Hibernate version, and configuration.

```mermaid
erDiagram
    PRODUCT {
        BIGINT id PK
        STRING sku
        STRING display_name
        DECIMAL unit_price
        BOOLEAN active
    }
    PRODUCT_AUD {
        BIGINT id PK
        INTEGER REV PK,FK
        SMALLINT REVTYPE
        STRING sku
        STRING display_name
        DECIMAL unit_price
        BOOLEAN active
    }
    REVINFO {
        INTEGER REV PK
        BIGINT REVTSTMP
    }
    PRODUCT ||--o{ PRODUCT_AUD : "has many audit records"
    REVINFO ||--o{ PRODUCT_AUD : "one revision has many rows"
```

In many schemas, the audit table primary key consists of **business ID + revision number**. If the entity uses a composite key, the business key components appear correspondingly. Do not assume every `*_AUD` table has only a two-column key.

### 5.1. The `product` Table

Stores current state; typically has one row per existing ID. On physical deletion, the row disappears.

### 5.2. The `product_AUD` Table

Stores audited states by revision. Multiple rows can share the same `id` with different `REV` values.

### 5.3. The `REVINFO` Table

Stores **revision** metadata, not individual property edits. One revision row can link to multiple `*_AUD` tables.

## 6. The `REV` and `REVTYPE` Columns

A default audit table typically has:

| Column | Role |
|---|---|
| `id` | Business entity ID |
| `REV` | Revision number associated with this change |
| `REVTYPE` | Operation type: add, modify, delete |
| `sku`, `display_name`, `unit_price`... | Audited properties in the corresponding state |
| `REVEND` (depending on strategy) | Revision ending the validity of this audit record |
| `REVEND_TSTMP` (depending on config) | End timestamp for certain retention strategies |

`REVTYPE` is typically encoded as:

- `0`: `ADD` — entity was added.
- `1`: `MOD` — entity was modified.
- `2`: `DEL` — entity was deleted.

In Java, use `org.hibernate.envers.RevisionType` rather than hardcoding numeric literals 0/1/2 in business code unless necessary.

### 6.1. Do Not Confuse REVTYPE with Business Status

`REVTYPE=MOD` only says "Envers recorded a change on the entity". It does not say the order moved from `NEW` to `PAID` or only a note changed. To know specifically which fields changed, compare two revisions or use *modified flags* if configured.

## 7. Practical Example: One Product Across Four Changes

Suppose:

| Time | Transaction | Action |
|---|---|---|
| T1 | TX-A | INSERT product ID 42 |
| T2 | TX-B | change price |
| T3 | TX-C | change name |
| T4 | TX-D | DELETE product |

Illustrative `product_AUD` state when using the default audit strategy:

| id | REV | REVTYPE | display_name | unit_price |
|---:|---:|---|---|---:|
| 42 | 10 | 0 / ADD | Mechanical Keyboard | 1,000,000 |
| 42 | 14 | 1 / MOD | Mechanical Keyboard | 1,100,000 |
| 42 | 19 | 1 / MOD | RGB Mechanical Keyboard | 1,100,000 |
| 42 | 23 | 2 / DEL | null* | null* |

Note `*`: with default settings, DEL rows typically do not store full entity data beyond ID/revision/type; configuring `org.hibernate.envers.store_data_at_delete=true` can change this. See the dedicated section on DELETE.

Illustrative `REVINFO` table:

| REV | REVTSTMP |
|---:|---:|
| 10 | 1790000000000 |
| 14 | 1790000900000 |
| 19 | 1790003600000 |
| 23 | 1790090000000 |

Timestamp numbers are merely illustrative epoch milliseconds, **not** a specific calendar timeline to rely on. The audit table stores the revision ID, while the time associated with the revision usually comes from `REVINFO.REVTSTMP`.

### 7.1. Why Does REV Have Gaps 10, 14, 19, 23?

A revision number is an identifier in a shared revision namespace, not Product 42's own change count. Revisions 11, 12, 13... may belong to other entities, other transactions, or be skipped due to sequence/rollback behavior.

**Do not assume revisions per entity increment sequentially 1, 2, 3.**

## 8. One Revision Can Include Multiple Entities

Suppose a payment transaction performs two audited operations:

```java
@Transactional
public void payOrder(Long orderId) {
    PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
    order.markPaid();

    InventoryItem stock = em.find(InventoryItem.class, order.getSku());
    stock.reserve(1);
}
```

Suppose both `PurchaseOrder` and `InventoryItem` are `@Audited`. Under normal auditing in the same Hibernate Session/transaction, Envers can write:

```text
REVINFO
  REV = 101

purchase_order_AUD
  (order_id=5001, REV=101, REVTYPE=MOD, status=PAID)

inventory_item_AUD
  (sku=KB-01, REV=101, REVTYPE=MOD, reserved=1)
```

The same `REV=101` links the audited changes in the transaction. One revision **does not mean only one entity** or **only one SQL UPDATE**.

### 8.1. One Transaction May Modify the Same Entity Multiple Times

```java
Product p = em.find(Product.class, 42L);
p.changePrice(new BigDecimal("1100000"));
p.changePrice(new BigDecimal("1200000"));
```

If both setters are called before flush, Hibernate may only issue SQL for the final state. Envers does not promise to record a separate revision for **each setter call**. History follows changes observed by the ORM within transaction boundaries, not a log of every in-memory computation step.

### 8.2. A Transaction With No Changes to Audited Entities

If a transaction only reads or only changes non-audited entities/properties, a new Envers revision is not necessarily created. Therefore `REV` is not a counter of **every transaction** in the database.

## 9. What Is a Revision Number and What Is It Not?

A **revision number** is the identifier of the revision entity created by Envers when audit data needs to be recorded.

Characteristics to understand:

1. Usually generated by Hibernate/database identifier generation mechanisms.
2. Has a shared namespace within the persistence unit/revision infrastructure.
3. Referenced by audit rows via `REV`.
4. Not the ID of Product/Order/Customer.
5. Not a timestamp.
6. Does not necessarily match the **actual commit order** of concurrent transactions.
7. Not guaranteed to be contiguous without gaps.
8. Not the "entity version" of `@Version`.

### 9.1. Revision vs. Optimistic Locking `@Version`

| `@Version` | Envers `REV` |
|---|---|
| Tied to each entity row | Tied to a shared audit revision |
| Used to detect stale concurrent updates | Used to identify historical state |
| Increments on managed entity update | References audited changes |
| Does not store old snapshots | `*_AUD` tables hold snapshots |
| Appears in `UPDATE ... WHERE version=?` | Used to join/query history with revision table |

A Product with `version=4` does not mean its Envers revision is `4`. Product could be created at REV=100, updated at REV=215, and have `version` increase from 0 to 1.

### 9.2. Revision Is Not Absolute Commit Order

With multiple concurrent transactions:

```text
TX-A is allocated REV=70, not yet committed.
TX-B is allocated REV=71, commits quickly.
TX-A commits afterward.
```

Depending on the generator and when the revision is created, numeric order may not exactly reflect wall-clock commit order. Likewise, `REVTSTMP` is not necessarily a database-provided commit timestamp.

Do not use `REV` as the sole source to prove inter-transaction commit order when strict legal/business auditing demands it; use an appropriate DB/change-log protocol.

## 10. `REVINFO` and Timestamps

Envers's default revision table typically has fields such as:

```sql
REVINFO (
    REV      INTEGER PRIMARY KEY,
    REVTSTMP BIGINT NOT NULL
)
```

`REVTSTMP` is typically an **epoch milliseconds** value. Example converting in Java:

```java
long millis = revisionEntity.getTimestamp();
Instant time = Instant.ofEpochMilli(millis);
```

With `DefaultRevisionEntity`, `getTimestamp()` accesses the revision time. When displaying to users, convert `Instant` to the required timezone at the UI/API layer; do not treat millis as "local time".

### 10.1. When Is the Timestamp Captured?

The timestamp is typically tied to when Envers creates the revision entity during flush/transaction work, **not necessarily** the timestamp of individual setters, business events, or database commit time.

If a transaction is very long, the revision timestamp may be far from when the transaction finishes. Under concurrency, two revisions can have close timestamps yet commit in a different order.

### 10.2. If Separate Business Time Is Needed

For example, the business event "payment confirmed by payment gateway at 14:03:05" has its own timestamp and should be stored on the domain event/transaction record. `REVTSTMP` tells when Envers recorded the revision; it does not replace all kinds of business timestamps.

## 11. When Is a Revision Durably Recorded?

Visualization:

```mermaid
sequenceDiagram
    participant S as Service
    participant H as Hibernate/Envers
    participant D as Database
    S->>H: persist/update audited entity
    S->>H: flush()
    H->>D: business + audit + revision DML
    Note over H,D: SQL may have run but is not yet committed
    S->>H: transaction commit
    H->>D: COMMIT
    D-->>S: Commit confirmed
```

Key takeaways:

- `persist()` does not confirm audit SQL has been sent.
- `flush()` synchronizes pending work but **is not commit**.
- If the transaction rolls back after flush, the revision row and audit rows must also roll back under standard shared-DB-transaction setup.
- On successful commit, history becomes durable data.
- If the client loses the commit ACK, the outcome must be verified from the database rather than guessed.

### 11.1. Revision Numbers Can Still Have Gaps After Rollback

A sequence/ID allocator may dispense a number and then the transaction rolls back; that number is not necessarily "returned". History can end up with gaps even without a corresponding revision row.

Therefore do not use `MAX(REV) - MIN(REV) + 1` to count committed revisions.

## 12. Envers Stores State as Snapshots by Revision

For each audited entity, `*_AUD` rows typically contain the entity's audited properties at that revision. That is a snapshot-by-revision model, **not merely a row describing "price changed from X to Y"**.

Example:

| id | REV | name | price |
|---:|---:|---|---:|
| 42 | 10 | Keyboard | 1,000,000 |
| 42 | 14 | Keyboard | 1,100,000 |

To know the change:

```text
Old price = 1,000,000
New price = 1,100,000
Delta     = +100,000
```

you can compare two snapshots. If you need to query "at which revision did property X change?", Envers has a *modified flags* mechanism that must be configured beforehand; not every default audit table has a Boolean column per property.

### 12.1. An Audit Row Is Not "Copying the Whole Entity Graph"

An audit row represents the entity and its audited properties/relationships per mapping. It does not guarantee a JSON blob containing all nested Customer, OrderLines, Inventory, and associations at the same revision. Relationship history must be mapped and queried separately per Envers policy.

## 13. Auditing Add, Modify, and Delete

### 13.1. `ADD`

A new entity is persisted and the transaction commits:

```text
Product(id=42, price=1000000)
product_AUD(id=42, REV=10, REVTYPE=ADD, ...)
```

### 13.2. `MOD`

An existing entity has its audited state changed:

```text
Product(id=42, price=1100000)
product_AUD(id=42, REV=14, REVTYPE=MOD, ...)
```

If only a non-audited field changes, a revision/audit row for the entity does not necessarily get created, depending on mapping and event behavior. Do not assume every SQL `UPDATE` corresponds to `MOD` if the ORM does not manage that operation.

### 13.3. `DEL`

The entity is removed via the ORM:

```text
product row disappears
product_AUD(id=42, REV=23, REVTYPE=DEL, ...)
```

By default, many audited columns may be null in the DEL row; the final pre-delete version remains in the previous MOD/ADD revision.

### 13.4. Storing State on Delete

Hibernate Envers configuration:

```properties
org.hibernate.envers.store_data_at_delete=true
```

can request saving entity data on the DEL record, depending on mapping and Hibernate version. This increases storage and may duplicate information from the pre-delete audit record.

**Do not enable it just to "query audit more easily" without weighing retention, PII, and storage.**

## 14. Reading History with `AuditReader`

Envers provides `AuditReaderFactory`:

```java
import jakarta.persistence.EntityManager;
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;

AuditReader reader = AuditReaderFactory.get(entityManager);
```

`EntityManager` is the persistence context managed by Spring/JPA; the reader uses Hibernate's current infrastructure to query audit tables.

### 14.1. Getting Revisions of an Entity

```java
Long productId = 42L;

List<Number> revisions =
    reader.getRevisions(Product.class, productId);
```

Illustrative result:

```text
[10, 14, 19, 23]
```

Each element is a **revision number**, not the entity `@Version`. Do not use `getRevisions(Product.class, 42L)` to count system-wide revisions or treat the result as Product's independent transaction count.

### 14.2. Reading State at a Revision

```java
Product beforeRename =
    reader.find(Product.class, productId, 14);
```

The result represents the entity's state under "as of revision 14" semantics, typically the latest audit record with `REV <= 14` and not yet deleted at that revision.

If the entity did not exist at the requested revision, `find` may return `null`. After a delete revision, the entity is typically considered non-existent at subsequent revisions. To view the **DEL event** or delete metadata, use a revision query with appropriate operation types rather than assuming `find` always returns an object.

### 14.3. AuditReader Does Not Modify History

Entity objects returned from audit queries serve snapshot reading, not a live managed `Product` whose setters will update the database with normal semantics. Do not call `save` on a historical record as if "selecting an old revision to edit directly".

If data must be restored, create a **new business operation**: load the current entity, validate the old state, copy permitted properties, apply optimistic concurrency, and commit as a current change. A restore operation should create a new audit revision.

## 15. Reading Revision Metadata

`AuditReader` has APIs to retrieve timestamps and revision entities.

Example with the default revision entity:

```java
import org.hibernate.envers.DefaultRevisionEntity;

DefaultRevisionEntity metadata =
    reader.findRevision(DefaultRevisionEntity.class, 14);

int revisionNumber = metadata.getId();
long revisionTimestamp = metadata.getTimestamp();

Instant changedAt = Instant.ofEpochMilli(revisionTimestamp);
```

This snippet applies when the application uses `DefaultRevisionEntity` as the revision entity. **If a custom `@RevisionEntity` is declared**, you must use that custom class when calling `findRevision`.

### 15.1. Getting Timestamp via Reader API

```java
Date changedAt =
    reader.getRevisionDate(14);
```

`getRevisionDate` returns `Date` per the Envers API; convert to `Instant` with `changedAt.toInstant()` when needed. Time precision and semantics follow revision timestamp mapping.

### 15.2. Finding a Revision by Date

```java
Number revisionAtOrBefore =
    reader.getRevisionNumberForDate(
        Date.from(Instant.parse("2026-11-01T12:00:00Z"))
    );
```

This API's semantics find a revision matching the queried time within Envers's supported scope; it may throw an exception when no matching revision exists. It does not turn `REV` into a perfect commit clock, and care is needed with concurrent transactions/timestamps.

Do not write a business API claiming "accurate to the exact microsecond" based solely on millisecond-resolution revision timestamps when higher precision is required.

## 16. Fetching Entity Together with Revision Metadata and Operation Type

`AuditReader.createQuery()` provides `AuditQuery`. A common query retrieves history for entity ID 42:

```java
import org.hibernate.envers.query.AuditEntity;
import org.hibernate.envers.RevisionType;

@SuppressWarnings("unchecked")
List<Object[]> rows = reader.createQuery()
    .forRevisionsOfEntity(Product.class, false, true)
    .add(AuditEntity.id().eq(42L))
    .addOrder(AuditEntity.revisionNumber().asc())
    .getResultList();
```

With `forRevisionsOfEntity(Product.class, false, true)`, results typically contain three elements:

```text
row[0] = Product state at the audit row
row[1] = revision entity metadata
row[2] = RevisionType.ADD / MOD / DEL
```

You can iterate:

```java
for (Object[] row : rows) {
    Product snapshot = (Product) row[0];
    DefaultRevisionEntity revision =
        (DefaultRevisionEntity) row[1];
    RevisionType type = (RevisionType) row[2];

    System.out.printf(
        "rev=%d, type=%s, time=%s%n",
        revision.getId(),
        type,
        Instant.ofEpochMilli(revision.getTimestamp())
    );
}
```

If using a custom revision class, cast `row[1]` to that class. Do not hardcode `DefaultRevisionEntity` in shared code if actor metadata will be added later.

### 16.1. What Do the Two Boolean Parameters Mean?

In this overload:

- `selectEntitiesOnly=false`: returns tuples of snapshot, revision entity, and revision type instead of entities alone.
- `selectDeletedEntities=true`: includes DELETE revisions.

API syntax/overloads may vary across Hibernate series; check Javadocs for your project's version.

### 16.2. Getting Only State Without Metadata

If you only care about snapshots, use an appropriate `selectEntitiesOnly=true` variant. But when you need "who, when, what operation", retrieve the revision entity/type or query metadata separately.

## 17. Querying Entity States at a System-Wide Revision

Two different kinds of questions:

1. "Which revisions are in Product 42's history?"
2. "At revision 100, which Products existed and matched a condition?"

For the second question:

```java
@SuppressWarnings("unchecked")
List<Product> activeProducts = reader.createQuery()
    .forEntitiesAtRevision(Product.class, 100)
    .add(AuditEntity.property("active").eq(true))
    .getResultList();
```

This query reconstructs "as of revision" using the audit schema and active audit strategy. It does not necessarily query the current `product` table.

### 17.1. Only Filter Audited Properties

If a property is marked `@NotAudited`, Envers lacks complete history for it to evaluate predicates at older revisions. Do not treat `AuditEntity.property(...)` on a non-audited property as a "time-travel query" with valid data.

### 17.2. Cost of As-Of Revision Queries

Historical queries may use subqueries or validity-range joins. When audit tables grow large, indexes and query plans matter greatly. Do not assume `forEntitiesAtRevision` has the same cost as a current PK SELECT.

## 18. Customizing the Revision Table to Store "Who Modified"

Default metadata mainly has revision number and timestamp. If actor, operation source, or request correlation is needed, define a **custom revision entity**.

```java
import jakarta.persistence.*;
import org.hibernate.envers.RevisionEntity;
import org.hibernate.envers.RevisionNumber;
import org.hibernate.envers.RevisionTimestamp;

@Entity
@Table(name = "audit_revision")
@RevisionEntity(ActorRevisionListener.class)
public class ActorRevisionEntity {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "audit_revision_id_gen"
    )
    @SequenceGenerator(
        name = "audit_revision_id_gen",
        sequenceName = "audit_revision_seq",
        allocationSize = 1
    )
    @RevisionNumber
    private int id;

    @RevisionTimestamp
    @Column(name = "revision_time_ms", nullable = false)
    private long timestamp;

    @Column(name = "actor_id", length = 100)
    private String actorId;

    @Column(name = "request_id", length = 100)
    private String requestId;

    protected ActorRevisionEntity() {}

    public int getId() { return id; }
    public long getTimestamp() { return timestamp; }
    public String getActorId() { return actorId; }
    public String getRequestId() { return requestId; }

    public void setActorId(String value) {
        this.actorId = value;
    }

    public void setRequestId(String value) {
        this.requestId = value;
    }
}
```

A persistence unit should have **one consistent revision entity configuration**. Do not declare another custom revision entity alongside a different one without understanding Envers bootstrap rules.

### 18.1. Annotation Reference

| Annotation | Purpose |
|---|---|
| `@Entity` | Revision entity managed by JPA |
| `@RevisionEntity(ActorRevisionListener.class)` | Specifies the listener creating metadata |
| `@RevisionNumber` | Field marked as the revision number |
| `@RevisionTimestamp` | Field marked as the revision time |
| `@Id`/`@GeneratedValue` | Primary key and identifier generation |
| `@Column` | Customizes column name/length storing metadata |

Sequence name and ID generation strategy must match the Hibernate version/DBMS and schema migration. If the schema already has `REVINFO` with old revisions, switching to `audit_revision` **is not a Java-only change**: a plan to migrate historical data/keys/foreign keys is required.

## 19. `RevisionListener` Populating Actor and Request ID

Envers invokes `RevisionListener.newRevision(...)` when creating a revision entity.

Simple example with Spring Security and SLF4J MDC (if the application uses these two libraries):

```java
import org.hibernate.envers.RevisionListener;
import org.slf4j.MDC;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

public class ActorRevisionListener implements RevisionListener {

    @Override
    public void newRevision(Object revisionEntity) {
        ActorRevisionEntity rev =
            (ActorRevisionEntity) revisionEntity;

        Authentication auth =
            SecurityContextHolder.getContext()
                .getAuthentication();

        String actor = auth != null && auth.isAuthenticated()
            ? auth.getName()
            : "system";

        rev.setActorId(actor);
        rev.setRequestId(MDC.get("requestId"));
    }
}
```

This illustrates fetching the actor from the current thread's context. If using anonymous authentication, define a dedicated policy to avoid storing `anonymousUser` as a real person.

### 19.1. Listeners Are Not Always Spring-Managed Beans

`RevisionListener` is instantiated by Hibernate/Envers via framework mechanisms. Do not assume constructor injection/`@Autowired` in a listener works like a Spring `@Service`. If dependencies are needed, study the integration strategy for your exact version or use a clearly designed context provider.

Do not wire a slow-I/O service into a revision listener just to look up a user's display name.

### 19.2. Async Jobs Lack HTTP Security Context

In schedulers, queue consumers, or batch workers, `SecurityContextHolder` may be empty. Actors should be defined by policy:

```text
system:nightly-price-sync
service:catalog-importer
admin:1234
```

You can also store `sourceSystem` or `jobId`. Do not assume every revision comes from an HTTP request with a logged-in user.

### 19.3. Request ID Is Not Business Transaction ID

One HTTP request can open multiple DB transactions; one transaction can come from a job without an HTTP request. `requestId` is useful to correlate logs, but does not replace `REV`, business event ID, or idempotency key.

## 20. Custom Revision Entity DDL and Relationship with Audit Rows

For `ActorRevisionEntity`, illustrative DDL:

```sql
CREATE SEQUENCE audit_revision_seq
    START WITH 1 INCREMENT BY 1;

CREATE TABLE audit_revision (
    id INTEGER PRIMARY KEY,
    revision_time_ms BIGINT NOT NULL,
    actor_id VARCHAR(100),
    request_id VARCHAR(100)
);
```

The `product_AUD` table has `REV` referencing the **revision number** of the custom revision entity's ID; actual Hibernate mapping/schema generation determines column/FK names.

```mermaid
erDiagram
    AUDIT_REVISION ||--o{ PRODUCT_AUD : "REV = id"
    AUDIT_REVISION {
        INTEGER id PK
        BIGINT revision_time_ms
        VARCHAR actor_id
        VARCHAR request_id
    }
    PRODUCT_AUD {
        BIGINT id PK
        INTEGER REV PK
        SMALLINT REVTYPE
        DECIMAL unit_price
    }
```

**Note:** the default revision table may be `REVINFO` with `REV`/`REVTSTMP`. When switching to a custom entity, table and revision metadata column names are determined by the new mapping; do not assume custom schemas always match REVINFO.

### 20.1. Querying Custom Metadata

```java
ActorRevisionEntity meta =
    reader.findRevision(ActorRevisionEntity.class, 101);

System.out.println(meta.getActorId());
System.out.println(meta.getRequestId());
System.out.println(
    Instant.ofEpochMilli(meta.getTimestamp())
);
```

Map metadata to an API DTO instead of returning a revision entity containing internal info directly.

## 21. Revision Metadata vs. Per-Entity Metadata

One transaction can modify Product 42 and Product 43:

```text
REV=101
  actor=admin-7
  requestId=req-abc

product_AUD:
  id=42, REV=101, REVTYPE=MOD
  id=43, REV=101, REVTYPE=MOD
```

Actor/request ID in the revision table is usually **shared across the entire transaction/revision**. If you need to know "modified Product 42 for reason X, Product 43 for reason Y" within the same transaction, revision-level metadata may **not be granular enough**.

Options:

- Store reason/business event ID on each domain entity/audit-specific record.
- Create a custom audit event table with entity ID and reason.
- Split use cases into separate transactions if the business genuinely requires distinct revision boundaries.
- Use Envers modified entity metadata to know which entity types changed (not synonymous with per-row detailed reasons).

Do not cram all business metadata into `RevisionListener` merely because it runs when creating a revision.

## 22. Revision Listeners Should Be Lightweight and Deterministic

Do not do:

```java
@Override
public void newRevision(Object entity) {
    billingApi.charge(...);
    emailService.send(...);
    remoteUserService.fetchProfile(...);
}
```

Reasons:

- Revision listeners may execute during ORM flush.
- External side effects do not roll back with DB transactions.
- I/O prolongs transactions.
- Transaction retries may invoke the listener multiple times.
- Network errors can cause business writes to fail.
- Hard to test and creates circular dependencies between persistence and application services.

Better: read actor ID/correlation ID already present in context and set scalar fields. If post-commit events must be emitted, consider a transactional outbox and idempotent consumers.

## 23. Modified Flags: Knowing Which Property Changed

By default, an audit row stores snapshots of audited fields, without necessarily having a per-property Boolean column reporting "this field changed".

Envers supports optional modified flags; for example:

```java
@Audited(withModifiedFlag = true)
@Entity
@Table(name = "product")
public class Product {
    // ...
}
```

When properly configured, the audit table can gain columns following the pattern:

```text
display_name_MOD
unit_price_MOD
active_MOD
```

Suffix/details are configurable and vary across versions. Modified flags tell you a property was marked changed in audit work; not necessarily every business difference between two API requests.

### 23.1. Querying Whether a Property Changed

```java
@SuppressWarnings("unchecked")
List<Object[]> priceChanges = reader.createQuery()
    .forRevisionsOfEntity(Product.class, false, false)
    .add(AuditEntity.id().eq(42L))
    .add(AuditEntity.property("unitPrice").hasChanged())
    .getResultList();
```

`hasChanged()` requires appropriate modified flags metadata; if unconfigured, certain queries are unsupported or cannot yield expected results.

### 23.2. Storing Flags Increases Schema/Storage Cost

If an entity has many fields, each tracked property can add a flag column. Evaluate indexes, schema migrations, storage, and query benefits. For rare requests, comparing snapshots in a service may be simpler.

## 24. Listing Entity Types Changed in a Revision

In some use cases, you need to know "which entity types did revision 101 touch?". Envers supports tracking entity names by revision in certain configurations/versions.

Example configuration property:

```properties
org.hibernate.envers.track_entities_changed_in_revision=true
```

Depending on version, Envers may use a specialized revision entity or write additional association metadata to store the list of changed entity types.

Additionally, a custom revision listener can implement the corresponding tracking interface such as `EntityTrackingRevisionListener` in supported Envers versions.

### 24.1. Not Equivalent to Listing Every Changed Field or Entity ID

Entity type tracking usually returns type names such as:

```text
Product
PurchaseOrder
InventoryItem
```

It does not automatically tell you all IDs, field deltas, or business reasons. To get a per-entity event feed, use audit queries by revision or an appropriate custom change event model.

### 24.2. Schema Impact

Enabling tracking options can create additional metadata storage structures. In production, manage this schema via versioned migrations and test on your target version/dialect. Do not enable the option on a database with existing history while skipping DDL planning.

## 25. Default Audit Strategy: Finding the Closest Snapshot

Hibernate Envers has a default audit strategy commonly called `DefaultAuditStrategy`. Conceptually, a snapshot at revision R is found via the audit row where:

```text
entity_id = X
REV is the largest number <= R
and not deleted at the target revision
```

Conceptual SQL:

```sql
SELECT a.*
FROM product_AUD a
WHERE a.id = :id
  AND a.REV = (
      SELECT MAX(a2.REV)
      FROM product_AUD a2
      WHERE a2.id = a.id
        AND a2.REV <= :requestedRev
  );
```

This is simplified SQL to illustrate **the concept of finding the nearest record**; Envers also handles `REVTYPE`, relationships, inheritance, and other filters. Do not take this raw query as a replacement for Envers audit queries.

### 25.1. Why Are Indexes Needed?

Queries finding the max revision for an entity may have to scan many audit rows. An index on `(id, REV)` or an equivalent structure helps optimize this; default audit schemas may create that primary key, yet you should still inspect execution plans on large datasets.

## 26. Validity Audit Strategy: Marking Validity Intervals

Another option is:

```properties
org.hibernate.envers.audit_strategy=org.hibernate.envers.strategy.ValidityAuditStrategy
```

Under this strategy, each audit row can store:

- `REV`: revision when validity begins.
- `REVEND`: revision when validity ends, written when a newer revision arrives for the same entity.

Example:

| id | REV | REVEND | price |
|---:|---:|---:|---:|
| 42 | 10 | 14 | 1,000,000 |
| 42 | 14 | 19 | 1,100,000 |
| 42 | 19 | 23 | 1,200,000 |
| 42 | 23 | null | null (DEL) |

Ignoring DELETE details to focus on range, an audit record is alive at revision R if:

```text
REV <= R
AND (REVEND > R OR REVEND IS NULL)
```

In real queries, `REVTYPE=DEL` must be considered so an entity deleted at revision R is not returned.

### 26.1. Trade-Offs of the Validity Strategy

**Advantages:**

- Can query by revision range instead of a max-finding subquery.
- Certain "as of revision" and validity-interval reports are easier to express.
- May offer performance advantages depending on database/indexes/workload.

**Trade-offs:**

- When inserting a new revision, Envers typically must **update the previous audit row** to set `REVEND`, so it is not an immutable INSERT-only model.
- Increases writes/updates on audit tables.
- Brings locking/concurrency and index requirements.
- Switching from default to validity on existing data requires migrating/backfilling revision ranges.

**Do not change strategy in production solely by toggling a property** without migrating audit schema/data and testing queries.

## 27. End Timestamps and Retention

With the validity strategy, some configurations support storing the end revision's timestamp, e.g.:

```properties
org.hibernate.envers.audit_strategy_validity_store_revend_timestamp=true
```

The column name is typically `REVEND_TSTMP` by default; naming can be configured accordingly.

Benefit of end timestamp: supports certain strategies for partitioning/purging old audit rows based on when validity ended.

However:

- Requires proper schema column migration.
- Does not automatically turn the audit table into a partitioned table.
- Requires appropriate queries and indexes.
- If retention deletes old audit rows, querying ancient revisions will change.
- Deleting audit rows can involve FKs to the revision table and entity associations.

Do not apply raw retention on `REVTSTMP` if the business needs to preserve state at a long-term historical point.

## 28. Revision Table vs. Audit Table: Where to Place Indexes?

A common history reading pattern:

```sql
SELECT a.id, a.REV, a.REVTYPE, a.unit_price, r.REVTSTMP
FROM product_AUD a
JOIN REVINFO r ON a.REV = r.REV
WHERE a.id = :productId
ORDER BY a.REV;
```

This is illustrative SQL for the default revision entity/schema.

Indexes to consider:

- Primary key `(id, REV)` on the audited entity table.
- Index on `REV` if frequently asking "which entities changed at revision R".
- Index `(REV, entityId)` or similar per workload/reports.
- Index on revision timestamp if frequently filtering by time.
- `REVEND` for validity range queries/partitioning.
- Index on actor/request ID if metadata is searched by actor.

Do not mechanically add every index to every audit table. Every index increases write/space cost; use query plans and real metrics.

## 29. Auditing Relations: Graph History Is Not Free

Suppose `PurchaseOrder` has:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

If Order is audited but Customer is not audited, Envers may require specifying how to handle the target relation per mapping/version.

One option in suitable situations:

```java
@Audited(
    targetAuditMode =
        org.hibernate.envers.RelationTargetAuditMode.NOT_AUDITED
)
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

The semantics of `NOT_AUDITED` on a relation treat the target as non-audited. When reading history, the reference may resolve to **the current Customer**, not a Customer snapshot at the old revision.

### 29.1. Why Can This Easily Produce Wrong History Reports?

Order revision 10 had customer ID 7, then named "An". Customer later changed name to "Nguyen An" in the current table without being audited. When reconstructing order history, fetching the current Customer makes the UI show "Nguyen An" for revision 10.

For cross-entity historical accuracy, audit the related entities/associations and design appropriate "as of revision" queries.

### 29.2. Collections and Join Tables

For `@OneToMany`, `@ManyToMany`, or link tables, Envers may need to audit association changes and create additional audit join tables per mapping. Understand:

- Which side has ownership.
- Whether the relationship is audited.
- Whether the target entity is audited or not audited.
- Whether the join table has history.
- Lazy loading of the historical graph.
- Whether querying one revision issues many SQL statements.

Do not place `@Audited` on every large graph and expect full historical queries to be cheap.

## 30. Bulk HQL UPDATE/DELETE Does Not Automatically Go Through Envers

This is a very important boundary.

Managed entity update:

```java
@Transactional
public void renameProduct(Long id, String value) {
    Product product = em.find(Product.class, id);
    product.rename(value);
}
```

Hibernate dirty checking handles the entity and Envers can write the corresponding audit record.

But bulk HQL DML:

```java
int affected = em.createQuery(
    """
    update Product p
    set p.unitPrice = p.unitPrice * :factor
    where p.active = true
    """
)
.setParameter("factor", new BigDecimal("1.05"))
.executeUpdate();
```

Bulk HQL/JPQL UPDATE turns directly into database DML, **not operating as sequential updates on managed entities**. It generally does not emit the per-entity events Envers uses to create history rows.

Therefore, after a bulk price update, the `product` table changes while `product_AUD` **does not reflect those changes** through normal auditing.

### 30.1. Other Write Paths to Watch

- `CriteriaUpdate`/`CriteriaDelete`.
- Native SQL UPDATE/DELETE.
- Direct JDBC via `JdbcTemplate`.
- Stored procedures.
- DB scripts/migrations.
- Triggers or writers from other applications.
- Data import/ETL outside Hibernate.

Envers is not a database trigger and does not capture all non-ORM changes.

### 30.2. How to Handle Mandatory Bulk Operations

Options depending on requirements:

1. For moderate volumes, load managed entities and update in chunks so Envers can audit; optimize JDBC batching/flush/clear.
2. For large bulk SQL, design **explicit bulk auditing** in the same SQL transaction or triggers/CDC if history must be preserved.
3. Record a business event/bulk job record with version and modified scope.
4. Consider database temporal tables when the product must audit non-Hibernate writers too.
5. Test source-of-truth and reconciliation between business table/audit store.

Do not claim "every product price has history" if an admin bulk UPDATE bypasses Envers without another mechanism.

## 31. Envers and Spring Data JPA

Spring Data repositories still use Hibernate when Hibernate is the JPA provider.

```java
public interface ProductRepository
        extends JpaRepository<Product, Long> {
}
```

Service:

```java
@Service
public class ProductCommandService {

    private final ProductRepository repository;

    public ProductCommandService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void updatePrice(Long id, BigDecimal amount) {
        Product product = repository.findById(id)
            .orElseThrow();

        product.changePrice(amount);
        // Hibernate dirty checking -> Envers audits on commit.
    }
}
```

You do not need to call an `audit()` method on the repository after every `save()` if Envers is configured with mappings and event listeners.

### 31.1. Do Not Treat `saveAll` as a Guarantee for All Changes

With `saveAll`, entity lifecycle/flush semantics still dictate what Envers writes; batch performance depends on JDBC settings/ID generators. Conversely, `@Modifying` repository methods using bulk HQL DML can bypass Envers as noted above.

### 31.2. Querying History in a Separate Service

```java
@Service
public class ProductHistoryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public List<Number> revisions(Long id) {
        AuditReader reader = AuditReaderFactory.get(em);
        return reader.getRevisions(Product.class, id);
    }
}
```

Keep one repository for current CRUD, and let the history service expose a clear contract returning history DTOs. Do not expose revision entities or Hibernate proxies directly in REST responses without good reason.

## 32. Why Should Revision Metadata Return a Dedicated DTO?

A history API should present:

```json
{
  "entityId": 42,
  "revision": 19,
  "operation": "MOD",
  "changedAt": "2026-11-15T08:05:00Z",
  "actorId": "admin-7",
  "requestId": "req-123",
  "snapshot": {
    "displayName": "RGB Mechanical Keyboard",
    "unitPrice": 1100000
  }
}
```

The payload above is **sample JSON** only. When implementing, derive `changedAt` from the revision timestamp converted via `Instant` to ISO-8601; actor/request IDs come from the custom revision entity.

Illustrative Java DTO:

```java
public record ProductHistoryRow(
    Long productId,
    int revision,
    RevisionType operation,
    Instant changedAt,
    String actorId,
    String requestId,
    String displayName,
    BigDecimal unitPrice
) {}
```

You should determine:

- Should the API include DEL rows?
- If DEL, is the snapshot null or the previous state?
- Are queries by timestamp/range allowed?
- Is `actorId` allowed to be visible to this role?
- Is pagination needed when history has thousands of revisions?
- Is filtering by modified properties needed?
- Are `@NotAudited` fields omitted or returned as null?
- Is a soft-deleted entity treated as DEL?

## 33. Paginating the Revision List

If an entity has tens of thousands of revisions, you should not always call `getRevisions(...)` and load all snapshots to serve one API call.

You can use AuditQuery:

```java
@SuppressWarnings("unchecked")
List<Object[]> page = reader.createQuery()
    .forRevisionsOfEntity(Product.class, false, true)
    .add(AuditEntity.id().eq(42L))
    .addOrder(AuditEntity.revisionNumber().desc())
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

### 33.1. Revision Number Is Not a Page Index

Cursor-based pagination can rely on revision numbers, but revision IDs have gaps. To get the page after revision 100, use a revision comparison predicate rather than computing `REV - pageSize` assuming every number exists.

### 33.2. History COUNT Can Be Expensive

A revision page with actor/time/property filters may need a separate count query. When an endpoint only needs "Load more", a slice-like UX can avoid querying total revision counts.

### 33.3. Sorting and Concurrent Revisions

`REV DESC` orders by revision number. If exact ordering by commit time or wall-clock event time is required, `REV`/`REVTSTMP` may not strictly satisfy it under concurrent transactions; define the API's semantics explicitly.

## 34. History Authorization Differs from Current Data Authorization

A user authorized to view the current Product is not necessarily authorized to see all historical prices or who made edits. Audit tables can hold sensitive data removed from the current entity.

Control:

- Who can call the history API.
- Tenant scope for ID and revision.
- Which fields are displayed.
- Whether actor information is visible.
- Whether audits of deleted entities are accessible.
- Whether history exports have limits/rate limits.
- Whether logs accidentally print PII from snapshots.
- Audit table backups/retention.

### 34.1. Envers Does Not Perform Authorization Automatically

`AuditReader.find(Product.class, 42L, rev)` does not ask whether the current user has permission to view ID 42's history. The service/API must apply policy before returning data.

In multi-tenant apps, **do not rely solely on checking the current entity** if the entity was deleted or changed tenants. You may need the tenant ID audited at the corresponding revision, tenant-scoped queries, or a clearer security model.

### 34.2. Data Erasure and Retention

Deleting personal data from the current table does not mean PII disappeared from `*_AUD`. When legal or policy deletion/retention obligations exist, design controlled data retention, masking, key destruction, or purging for both audit tables and backups.

Do not assume "audit history is kept forever" in every system.

## 35. Revision Tables Do Not Guarantee Immutability, Tamper Resistance, or Legal Admissibility

Envers typically stores history in regular relational tables. Anyone with suitable SQL privileges can:

- UPDATE/DELETE rows in `product_AUD`.
- Delete metadata in `REVINFO`.
- Alter foreign keys or revision numbers.
- Disable triggers/permissions per DBMS.
- Edit the current table directly, putting audit out of sync.

The validity strategy also **actively updates `REVEND`** on older audit rows.

Therefore, an Envers-style audit log is not inherently a tamper-evident/append-only ledger. If compliance requires immutable evidence, consider:

- Separate DB permissions for writing vs. reading history.
- Immutable/WORM storage or centralized audit logs.
- Hash chains, signing, trusted timestamps.
- CDC or database-native auditing.
- Monitoring schema and audit table changes.
- Backup integrity/retention and incident response.

Envers is useful for entity history and business recovery; high legal requirements need additional architectural safeguards.

## 36. Revisions, Soft Delete, and Hard Delete

**Hard delete** via `EntityManager.remove` can generate `REVTYPE=DEL`.

**Soft delete** typically updates a flag:

```java
@Column(nullable = false)
private boolean deleted;
```

When the service sets `deleted=true` on a managed entity, Envers usually records `REVTYPE=MOD` if the audited field changes, **not DEL**, because the business row still exists.

In Hibernate versions with a dedicated soft-delete feature, operation semantics and event listeners must be checked per version/mapping.

### 36.1. Restoring a Soft-Deleted Entity

When setting `deleted=false`, that is a new update that can create a MOD revision. Earlier revisions still show the deleted/non-deleted periods if the field is audited.

### 36.2. Restoring After Hard Delete

If an entity was hard-deleted, recreating an entity with the same ID can create a new ADD revision, depending on identity strategy and domain constraints. Guard foreign keys, uniqueness, and business state, and avoid treating it as "reversing a transaction".

## 37. Do Not Use Envers for Every Event Sourcing Problem

Envers records entity snapshots on ORM changes. **Event sourcing** stores domain events like `OrderPlaced`, `PaymentCaptured`, `OrderCancelled`, then builds state from the sequence of business events.

Comparison:

| Hibernate Envers | Event Sourcing |
|---|---|
| Based on entity persistence events | Based on a domain event stream |
| Stores audit snapshots in `*_AUD` | Stores events with business meaning |
| `REVTYPE=MOD` says the entity changed | `PriceApproved` says why/what happened |
| Can query state at revision | Can rebuild state from events by design |
| Does not auto-capture non-Hibernate writers | Event store is source of truth when built properly |
| Minimal changes to CRUD architecture | Changes how domain/read models are designed |

If the question is "what was the price at revision X?", Envers fits. If you need to precisely replay business decisions, idempotency, and distributed workflows, event sourcing or a domain event log may fit better.

## 38. Schema Generation and Audit Table Migrations

In local/test disposable databases, Hibernate schema tools can generate `product_AUD` and the revision table per Envers mapping.

In production, however, migration tools like Flyway/Liquibase are typically used. When adding `@Audited` to an existing entity, create:

- Audit table with business ID and `REV`.
- `REVTYPE`.
- Audited columns.
- Appropriate foreign keys/indexes.
- Revision table or custom revision entity table.
- Sequence/identity generator for revisions.
- Modified flag columns if enabled.
- `REVEND`/timestamp if using validity strategy.

### 38.1. Do Not Use `ddl-auto=update` to Migrate Production History

`update` does not fully understand data backfill rules, renames, audit strategy changes, legal retention, and zero-downtime strategies. Manage schemas with reviewable migrations.

Example `application-prod.yml`:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
```

Do not assume Hibernate's validator checks every audit constraint/index/version drift; integration migration tests are needed.

### 38.2. Auditing Historical Data Prior to Enabling Envers?

If production already has 10 million product rows without Envers enabled, adding `@Audited` today **cannot automatically deduce all older versions**.

Strategies:

- Start auditing from the enablement date, non-retroactively.
- Seed a "baseline" snapshot for current rows with an initial revision via careful migration.
- Import history from an existing trusted source.
- Attach `historyAvailableFrom` metadata to the API so the UI does not mistake "no earlier revision" for "entity did not exist".

Seeding a baseline requires planning revision IDs/foreign keys; do not arbitrarily insert audit rows without understanding the strategy and entity state.

## 39. Changing Fields/Mappings Across Application Versions

Example V1:

```java
@Column(name = "display_name")
private String displayName;
```

V2 renames to:

```java
@Column(name = "product_title")
private String title;
```

Decisions needed for historical mapping:

- Should the audit table rename the corresponding column?
- How should old audit values be migrated?
- Can the new entity class still read old snapshots?
- Can revisions be queried where a newly added field did not exist in older revisions?
- Are default/null semantics needed in the history API?

New Hibernate mappings do not carry a "this is a rename" intent for old audit data. Migrate both the business table **and the audit table**, and test deserialization of historical snapshots.

### 39.1. Changing Enums

If `ProductStatus.ARCHIVED` is changed to `DISCONTINUED`, old audit rows may still contain the string `ARCHIVED`. Hibernate deserialization can fail when reading history with the new enum unless data migration or mapping compatibility is handled.

Test reading old revisions after every significant entity schema change.

## 40. Performance When Audit Tables Grow Large

Each audited entity change can trigger extra writes:

```text
1 business row UPDATE
+ 1 audit row INSERT
+ revision metadata work
+ optional previous audit row update (validity)
+ optional modified flags / tracking metadata
```

If one transaction modifies 1,000 audited entities, revision metadata is typically shared within the transaction, while audit rows may be around 1,000 or more if association changes occur, depending on mapping.

Factors to measure:

- Audit INSERT/UPDATE statements.
- JDBC batching and SQL shape.
- Transaction duration/lock contention.
- Audit table size/index bloat.
- History query latency by ID/revision/time.
- Retention/purge cost.
- As-of revision query latency.
- Modified flags and revision tracking overhead.

### 40.1. Every Change Has Write Amplification

Auditing adds storage and write load. Do not blindly enable `@Audited` on every entity without measuring cost. Entities updated very frequently (counters, heartbeats, volatile caches) can produce massive audit rows with low business value.

### 40.2. Batching Does Not Mean Everything Is a Single SQL Statement

Hibernate can JDBC-batch multiple audit inserts depending on mapping/ID generator, but there is no guarantee of "one transaction emits 1 SQL statement" when using Envers. Measure on the real DBMS/driver.

## 41. Basic Test: One Revision for Multiple Entity Changes

Fixture:

- Product 42 and Product 43 already exist.
- One service transaction modifies both.
- Both are audited.

Expected checks:

1. Business rows are updated after commit.
2. Both have an audit entry for the transaction.
3. Entries share the same revision number per configured semantics.
4. Revision metadata contains timestamp and actor populated by the listener.
5. `REVTYPE` is MOD.
6. `AuditReader.find` at the new revision sees the post-update state.
7. `AuditReader.find` at the previous revision sees the pre-update state.

### 41.1. Separate Real Transactions in Tests

A `@DataJpaTest`/Spring test may run inside a transaction that rolls back at the end of the method. If a test updates and queries audit within the same transaction and concludes "audit was committed", that conclusion is inaccurate.

To verify durability after commit:

- Use `TransactionTemplate`/real service transaction boundaries.
- Commit changes.
- Open another transaction/persistence context to read Envers.
- Confirm audit rows exist only after commit.
- Test rollback separately.

## 42. Testing Rollback: Audit Must Not Remain After Failure

Test concept:

```java
assertThrows(
    RuntimeException.class,
    () -> transactionalService.changeAndFail(productId)
);

// Use a new EntityManager/transaction:
List<Number> after =
    AuditReaderFactory.get(em)
        .getRevisions(Product.class, productId);

// No new revision from the rolled-back operation may exist.
```

`changeAndFail` is an illustrative test helper that modifies a managed entity and throws an exception causing rollback. When implementing, ensure the call passes through the Spring transactional proxy and rollback is configured for the thrown exception.

Do not use the same managed entity from the failed transaction to inspect persistence; reload from a fresh transaction.

## 43. Testing Bulk UPDATE Bypassing Envers

A very important test:

1. Create audited Product 42.
2. Read current revision list.
3. Execute bulk HQL `update Product ...`.
4. Commit transaction.
5. Read the new price in the business table.
6. Read `getRevisions(Product.class, 42L)`.
7. Confirm Envers did not automatically create corresponding history for that bulk DML path.
8. Decide whether this behavior is acceptable or separate SQL auditing is needed.

If the product requires full audit coverage, this test result can justify prohibiting bulk HQL on that entity or mandating a complementary mechanism.

## 44. Testing Actor Metadata and Async Context

Scenario:

- User A changes price via HTTP.
- Nightly job changes price via scheduler.
- User B edits name within a single request that has two DB transactions.
- One transaction rolls back.
- A concurrent transaction commits after a transaction with a higher revision ID.

Verify:

- Actor ID is accurate or falls back to `system` per policy.
- Request ID does not leak across threads.
- Revision timestamp has timezone/precision per contract.
- Rollback leaves no revision row behind.
- Do not rely on revision number to assert commit order.
- Exposed information matches caller authorization.

If context is passed across an async thread pool, have an explicit propagation/cleanup strategy; never let MDC or SecurityContext leak from an earlier request.

## 45. Troubleshooting: "Revision Does Not Increment" Despite Calling Setter

Possible causes:

- Entity/property is not `@Audited` or is `@NotAudited`.
- New value equals old value, so Hibernate sees no dirty state.
- Entity is detached; setter does not affect managed state.
- Transaction rolled back.
- Code uses HQL/Criteria bulk UPDATE or native/JDBC bypassing ORM events.
- Flush has not occurred or transaction has not committed.
- Envers module not bootstrapped/wrong version.
- Update went to another table/view per mapping.
- Listener/schema/config error.

**Do not conclude Envers is broken** merely because `save()` was called. Inspect entity lifecycle, business/audit SQL, transaction outcome, and mapping.

## 46. Troubleshooting: Revision Metadata Missing Actor

Common causes:

- Still using default revision entity instead of custom entity.
- Custom `@RevisionEntity` not recognized by Hibernate.
- `RevisionListener` not registered/another class in use.
- Empty SecurityContext due to scheduler or async.
- Principal is anonymous and listener writes a default name.
- Request ID not put into MDC.
- Context cleared before flush.
- SQL write path bypassed Envers so no revision exists.
- Actor column nullable or missing schema migration.
- Operation executed on a different thread from the initial request.

Diagnostic method:

1. Confirm whether the revision row actually exists.
2. Check whether the custom revision class was bootstrapped.
3. Check whether `newRevision` ran on that thread/transaction.
4. Inspect actor data **at revision creation time**, not just at the start of the HTTP request.
5. Check column schema and SQL bind values (masking sensitive data).
6. Review integration tests with both user and system actors.

## 47. Practice A — Reading Three History Tables

Given:

```text
product:
  (42, "KB-01", 1200000)

REVINFO:
  (5, t5)
  (7, t7)
  (11, t11)

product_AUD:
  (42, 5, ADD, 1000000)
  (42, 7, MOD, 1100000)
  (42, 11, MOD, 1200000)
```

**Questions:**

1. What is the price at revision 6?
2. What is the price at revision 10?
3. How many revisions does Product 42 have?
4. Can you conclude revisions 8, 9, and 10 do not exist anywhere in the DB?
5. What does row 11's `REVTYPE` tell you, and what does it not tell you?
6. Where do you find the time metadata?

**Hints:**

- "As of 6" takes the closest snapshot `REV=5`, price 1,000,000.
- "As of 10" takes `REV=7`, price 1,100,000.
- Product 42 has 3 audit entries in the example.
- Other revisions may belong to other entities.
- `MOD` says the entity was modified, without identifying which property.
- Revision time comes from `REVINFO`/custom revision table.

## 48. Practice B — One Transaction, Two Entities

Inside a `@Transactional` method:

```java
Product p1 = em.find(Product.class, 42L);
Product p2 = em.find(Product.class, 43L);

p1.changePrice(new BigDecimal("1200000"));
p2.changePrice(new BigDecimal("850000"));
```

**Tasks:**

1. Predict the number of revision entities when both audited changes commit in one normal transaction.
2. Predict the number of Product audit rows.
3. Explain why REV is not a per-Product version.
4. If the transaction rolls back, do the revision/audit rows exist?
5. If Product 43 had no actual change, must there be a MOD audit row?

**Hint:** Typically one shared revision for the transaction and one audit row per Product that actually changed; Hibernate dirty checking determines whether a change occurred. Rollback leaves no committed audit rows.

## 49. Practice C — Actor Metadata

**Tasks:**

- Create a custom `@RevisionEntity` with `@RevisionNumber` and `@RevisionTimestamp`.
- Add `actorId` and `requestId`.
- Use `RevisionListener` to populate both fields.
- Provide a fallback for schedulers without a principal.
- Read back metadata using `AuditReader.findRevision`.
- Test on both committed and rolled-back transactions.

**Follow-up question:** Why not make an HTTP request from a revision listener to look up the actor's name? Because I/O and side effects inside callbacks impact transactions and retries, and are unnecessary when storing just the actor ID.

## 50. Practice D — DELETE and Snapshots

Given Product 42 has:

```text
REV=5 ADD, price=1000000
REV=7 MOD, price=1100000
REV=9 DEL
```

**Questions:**

1. What state does `reader.find(Product.class, 42L, 8)` return?
2. What does `reader.find(Product.class, 42L, 9)` typically return?
3. How do you view the DEL event along with metadata?
4. Why might price be null in the DEL row?
5. What trade-offs come with enabling `store_data_at_delete`?
6. If soft-deleting with `deleted=true`, is the type usually MOD or DEL?

**Hint:** Revision 8 uses the MOD state at 7; at the delete revision the entity no longer exists under as-of semantics; use `forRevisionsOfEntity(..., false, true)` to retrieve DEL events; soft delete is usually MOD.

## 51. Practice E — Audit Strategy and Schema Migration

A system already has 50 million `product_AUD` rows under the default audit strategy. The team wants to enable ValidityAuditStrategy.

**Tasks:**

1. State the purpose of `REVEND`.
2. Write the validity interval formula `[REV, REVEND)`.
3. Explain why changing the property alone is insufficient.
4. Describe how to backfill `REVEND` from the next revision for the same business ID.
5. Check DELETE semantics and latest row `REVEND=NULL`.
6. Assess index/lock/backfill duration.
7. Test `AuditReader.find` and `forEntitiesAtRevision` before/after migration.
8. Prepare a backup/rollback or forward-fix plan.

**Hint:** This is a large-scale, risky audit data migration. Test on a representative DB copy first; never switch production automatically.

## 52. Practice F — Bulk UPDATE and Compliance

Suppose the requirement is: "Every product price change must have an actor, timestamp, and before/after state." An admin tool uses:

```java
@Modifying
@Query("""
    update Product p
    set p.unitPrice = p.unitPrice * :factor
    where p.active = true
    """)
int increasePrices(BigDecimal factor);
```

**Questions:**

1. Why is there a risk of missing Envers history?
2. Can simply adding `@Audited` on Product solve it?
3. If keeping bulk SQL, what audit solution is needed?
4. If switching to loading managed entities in chunks, what transaction/batching/checkpointing is needed?
5. If a transaction rolls back midway through many updates, how are audit rows handled?
6. Who is allowed to view full price history?

**Hint:** Bulk DML bypasses per-entity events. Use managed updates or dedicated DB/SQL auditing; everything must have transactions/idempotency and history read authorization.

## 53. Practice G — Designing a History API

Design endpoint:

```text
GET /products/{id}/history?limit=20&beforeRevision=100
```

Requirements:

- Return revision number, operation, timestamp, actor, and snapshot.
- Use server-side tenant/authorization guards.
- Bound page size.
- Support DEL and null snapshot semantics.
- Sort `REV DESC` per contract.
- Never load millions of revisions into a single List.
- Never expose JPA entities directly.
- Include tests for deleted Product history.
- Do not confuse business timestamp with revision timestamp.

**Hint:** AuditQuery by entity ID and revision boundary, project to DTO, read revision metadata, validate user permissions before returning data. For concurrent transactions, clearly document revision ordering semantics.

## 54. Production Envers Checklist

- [ ] `hibernate-envers` version compatible with `hibernate-core`.
- [ ] Audit only entities/properties with clear business needs.
- [ ] Understand `*_AUD` and the revision table are two distinct data layers.
- [ ] Understand `REV` is not `@Version`, timestamp, or an absolute transaction count.
- [ ] Do not assume revision IDs are contiguous or reflect absolute commit order.
- [ ] Distinguish `ADD`, `MOD`, `DEL`, and soft-delete.
- [ ] Understand `store_data_at_delete` and DEL snapshot storage/PII impact.
- [ ] Custom revision entity has proper `@RevisionNumber` and `@RevisionTimestamp`.
- [ ] RevisionListener is lightweight, free of I/O/side effects, and has an actor fallback.
- [ ] Prevent SecurityContext/MDC leaks on async threads.
- [ ] Use AuditReader/AuditQuery with clear DTOs and pagination.
- [ ] Test as-of revision, delete, rollback, actor metadata, and concurrency.
- [ ] Do not assume bulk HQL/SQL/JDBC changes are automatically audited by Envers.
- [ ] Relation auditing/`targetAuditMode` match historical accuracy needs.
- [ ] Modified flags used only when needed and with matching schema migrations.
- [ ] Default/validity audit strategy chosen based on query patterns, retention, and write cost.
- [ ] Envers schema/data migrations and cross-release compatibility are managed.
- [ ] Audit tables have indexes and partitioning/retention policies matched to workload.
- [ ] History API enforces tenant/authorization/PII controls.
- [ ] Do not treat Envers as a tamper-proof log or event sourcing.
- [ ] Verified on production DBMS/driver/Hibernate versions.

## 55. Summary

**Envers turns ORM changes of `@Audited` entities into historical data queryable by revision.** The right mental model for the three main parts:

- **Current entity table** such as `product`: the latest business state.
- **Audit table** such as `product_AUD`: audited states keyed by `(business ID, REV)`, with operation type `REVTYPE`.
- **Revision table** such as `REVINFO` or custom `ActorRevisionEntity`: revision number, timestamp, and shared metadata for changes within the same revision.

Key points to remember:

1. One revision can include multiple entities modified in the same transaction.
2. Revision number is not entity `@Version` and is not guaranteed contiguous.
3. Revision timestamp typically represents revision creation time, not an absolute database commit timestamp.
4. `AuditReader` reads state at a revision; `AuditQuery` reads the change stream with snapshots, metadata, and `RevisionType`.
5. `@RevisionEntity`/`RevisionListener` add actor/request/source metadata, but do not automatically provide per-entity business reasons.
6. `DefaultAuditStrategy` and `ValidityAuditStrategy` differ in query structure/DDL/write cost; changing strategies requires migration.
7. `@NotAudited`, relation mappings, modified flags, and delete storage govern what history actually contains.
8. HQL/JPQL bulk DML, native SQL, non-Hibernate JDBC, and other writers **are not automatically captured by Envers**.
9. Technical history requires authorization, migrations, retention, rollback testing, and performance monitoring.
10. When immutable history or capturing every database change is required, supplement with DB auditing/CDC, tamper protection, or an appropriate event log architecture.

Understanding the exact relationship between **history tables, revision numbers, and change metadata** lets you answer "which state was saved at which revision, by whom, via what operation", while clearly recognizing the gaps an ORM-based audit system cannot bridge on its own.
