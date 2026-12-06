# History Storage Strategies and Trade-Offs Between Query Performance and Storage

In a system using Hibernate, history storage needs go beyond adding `createdAt` and `updatedAt` to business tables. Common questions include: **What status did the order have at revision 150? Who changed the price? Was an entity ever deleted? At closing date, what did the record set contain?**

Hibernate Envers is an extension of Hibernate ORM designed to store **entity version history** when create, modify, and delete operations pass through ORM paths tracked by Envers. When auditing is enabled, Envers typically saves audited states into a history table, such as `purchase_orders_AUD`, and links them to a shared revision table such as `REVINFO`.

However, a history can grow to millions or billions of versions. As scale grows, you face trade-offs among:

- **Write cost:** how many SQL statements and index updates does each entity change generate?
- **Storage cost:** how many snapshots, audit columns, foreign keys, indexes, and retention data?
- **Query cost:** to find state at a revision, must we find the matching record via a subquery or check a validity interval?
- **Operational cost:** partitioning, archiving, cleanup, migrations, replication, backups, and auditing.
- **Correctness:** revisions, transaction times, actors, relationships, deletions, bulk updates, and access control.

This lesson belongs to the **History with Envers** chapter and focuses on **DefaultAuditStrategy** and **ValidityAuditStrategy**, alongside other decisions on snapshots/deltas, audit scope, modified flags, and retention. The goal is not picking the "fastest" strategy by slogan, but understanding how data is stored, how historical SQL is typically executed, and how to evaluate against real workloads.

---

## 1. What Problem Does Envers Solve?

Suppose entity:

~~~java
package com.example.orders;

import jakarta.persistence.*;
import org.hibernate.envers.Audited;
import java.math.BigDecimal;

@Entity
@Audited
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public void changeStatus(OrderStatus nextStatus) {
        this.status = nextStatus;
    }

    public void changeTotal(BigDecimal nextTotal) {
        this.totalAmount = nextTotal;
    }
}
~~~

~~~java
public enum OrderStatus {
    DRAFT, PAID, COMPLETED, CANCELLED
}
~~~

If the entity goes through:

~~~text
Revision 12: INSERT   Order 9001, status=DRAFT,     total=100
Revision 19: UPDATE   Order 9001, status=PAID,      total=100
Revision 27: UPDATE   Order 9001, status=PAID,      total=120
Revision 41: UPDATE   Order 9001, status=COMPLETED, total=120
Revision 58: DELETE   Order 9001
~~~

We want to query:

- Order 9001's status at revision 25.
- Which revisions modified Order 9001.
- Who performed revision 27.
- At revision 35, how many Orders were in PAID status?
- When deleted at revision 58, what information remains in audit history?

That is Envers's goal: **tracing entity states across revisions**.

### 1.1. Envers Does Not Replace Business Tables

The `purchase_orders` table still holds **current state** to serve regular read/write requests. Audit tables record revisions observed by Envers.

~~~mermaid
flowchart LR
    A["JPA entity write"] --> B["Hibernate flush"]
    B --> C["purchase_orders: current state"]
    B --> D["Envers audit action"]
    D --> E["purchase_orders_AUD: history"]
    D --> F["REVINFO: revision metadata"]
    G["AuditReader"] --> E
    G --> F
~~~

Do not replace normal business queries with audit queries: history tables serve a different purpose, with different cardinalities and index strategies.

### 1.2. Revision Is Not a Timestamp

A revision is a **change milestone recorded by Envers**. Multiple entities modified in the same transaction can belong to the same revision. The revision entity can hold a timestamp and write metadata.

Revision numbers are not a real-time clock and do not automatically match commit order across all concurrency scenarios. If legal ordering by exact commit time is required, verify specific transaction/database contracts; Envers is not an absolute global commit-order log.

### 1.3. State History Differs from Business Events

An audit record recording:

~~~text
status: DRAFT → PAID
~~~

does not itself explain **why** it changed or guarantee a `PaymentSucceeded` event happened outside the DB. Envers stores entity-state history, not full event sourcing, message delivery, or immutable compliance logs.

## 2. Basic Envers Setup

In a Maven project using Hibernate ORM 6.x, add the Envers module at a version compatible with Hibernate core (usually managed by BOM/dependency management):

~~~xml
<dependency>
    <groupId>org.hibernate.orm</groupId>
    <artifactId>hibernate-envers</artifactId>
</dependency>
~~~

With Hibernate 5.x, group/artifact coordinates and configuration may differ. Always keep Envers and ORM on the same supported release line.

Basic annotation:

~~~java
import org.hibernate.envers.Audited;

@Entity
@Audited
public class Customer {
    @Id
    private Long id;

    private String name;
}
~~~

Envers tracks changes to entities/properties configured for auditing via **normal ORM write paths**.

### 2.1. Tables Commonly Created

Illustrative structure example, not exact DDL for every dialect:

~~~sql
CREATE TABLE REVINFO (
    REV INTEGER PRIMARY KEY,
    REVTSTMP BIGINT NOT NULL
);

CREATE TABLE purchase_orders_AUD (
    id BIGINT NOT NULL,
    REV INTEGER NOT NULL,
    REVTYPE SMALLINT,
    status VARCHAR(30),
    total_amount DECIMAL(19,2),
    PRIMARY KEY (id, REV),
    FOREIGN KEY (REV) REFERENCES REVINFO(REV)
);
~~~

Table/column names, key types, constraints, and ID strategies depend on naming strategies, Envers config, mappings, and the database. Some schemas add relation columns, flag columns, or end-revision columns.

### 2.2. Meaning of the Three Common Components

| Column | Role |
| --- | --- |
| `id` | Identifier of the audited entity |
| `REV` | Revision at which this version appeared |
| `REVTYPE` | Operation type: ADD, MOD, DEL |

Envers typically represents `RevisionType` as:

- `ADD`: entity was created.
- `MOD`: entity was modified.
- `DEL`: entity was deleted.

Stored codes are usually 0/1/2 respectively, yet application code should use the API/enum instead of relying on unversioned raw numbers in its contracts.

## 3. Does Envers Store Snapshots or Deltas?

An important misconception is "Envers only writes changed columns". Under normal entity auditing, Envers stores **the state of audited properties** at the revision, which is close to a *full-state snapshot per change*, not a diff containing only modified properties.

Suppose Order has:

~~~text
id = 9001
status = PAID
totalAmount = 100
customerId = 77
shippingAddress = "A"
~~~

If only `totalAmount` changes, the new audit row still typically contains:

~~~text
id = 9001
REV = 27
REVTYPE = MOD
status = PAID
totalAmount = 120
customerId = 77
shippingAddress = "A"
~~~

### 3.1. Why Do Snapshots Help Queries?

To know the entity state at revision 27, you only need to locate **the audit version effective at that revision**. You do not have to replay every delta since the entity was created.

### 3.2. The Cost Paid

If an entity has 30 audited fields and each edit only changes 1 field, the new audit row still repeats values of many unchanged fields. With millions of updates, storage cost can be substantial.

### 3.3. Modified Flags Do Not Turn Envers into a Delta Log

When modified flags are enabled, Envers adds information indicating **which field changed** at the revision. This does not mean unchanged columns are omitted from the audit row.

Example:

~~~java
@Entity
@Audited(withModifiedFlag = true)
public class PurchaseOrder {
    // ...
}
~~~

The audit table can gain columns such as:

~~~text
status_MOD
totalAmount_MOD
shippingAddress_MOD
~~~

A row after changing amount might be:

~~~text
status_MOD = false
totalAmount_MOD = true
shippingAddress_MOD = false
~~~

The snapshot still stores the audited values alongside those extra flags. Thus it is **easier to query "which field changed?" at the expense of extra storage and write overhead**.

## 4. Envers's Two Main Audit Strategies

Envers provides two notable strategies:

1. **DefaultAuditStrategy**.
2. **ValidityAuditStrategy**.

Both store revision history; they differ primarily in how **they determine which version is effective at a historical revision**.

### 4.1. Conceptual Comparison Table

| Aspect | DefaultAuditStrategy | ValidityAuditStrategy |
| --- | --- | --- |
| Audit row has `REV` | Yes | Yes |
| Audit row has end revision `REVEND` | No by default | Yes |
| Finding state at revision R | Pick largest revision not exceeding R | Check interval `REV <= R < REVEND` |
| Writes on entity update | Usually INSERT new audit row | INSERT new row **and UPDATE** end revision of previous row |
| Write cost | Usually lower | Usually higher |
| Storage cost per row | Fewer columns | Extra end-revision metadata |
| History queries | May use correlated subquery | May use range predicates |
| Indexes/partitions | Optimized by id, revision | Optimized by id, REV/REVEND, and timestamp if enabled |
| Read-heavy audit tables | Can work well if workload small/indexed well | Often worth testing when as-of queries are large/frequent |
| Extremely write-heavy workloads | Usually favors writes | Must measure overhead of updating previous row |
| Migration from another strategy | Does not convert data automatically | Needs backfilling end revisions and testing |

**There is no rule that "Validity is always faster".** Consider query types, data distribution, indexes, database optimizer, concurrency, storage, and retention.

## 5. `DefaultAuditStrategy`: Storing Start REV

Follow Order 9001 across revisions:

| id | REV | REVTYPE | status | total_amount |
| ---: | ---: | --- | --- | ---: |
| 9001 | 12 | ADD | DRAFT | 100 |
| 9001 | 19 | MOD | PAID | 100 |
| 9001 | 27 | MOD | PAID | 120 |
| 9001 | 41 | MOD | COMPLETED | 120 |
| 9001 | 58 | DEL | *detailed data not stored by default* | — |

To return the state at revision 35, select the largest revision `<= 35`, namely **27**.

### 5.1. Conceptual SQL of Default Strategy

~~~sql
SELECT a.*
FROM purchase_orders_AUD a
WHERE a.id = :orderId
  AND a.REV = (
      SELECT MAX(x.REV)
      FROM purchase_orders_AUD x
      WHERE x.id = a.id
        AND x.REV <= :targetRevision
  )
  AND a.REVTYPE <> 2;
~~~

This SQL **illustrates semantics**, not a promise that Hibernate generates these exact aliases or subqueries for every mapping/dialect.

The condition `REVTYPE <> DEL` excludes deletion rows. After revision 58, the largest revision is DEL, so the entity no longer exists in that snapshot.

### 5.2. Querying One Entity by ID Can Perform Well

If an index exists:

~~~sql
CREATE INDEX idx_orders_aud_id_rev
ON purchase_orders_AUD (id, REV DESC);
~~~

the database can locate the latest revision of an ID quite efficiently. For workloads primarily doing "open history of one order", default strategy can still perform well.

Do not assume default is always slow just because it uses a subquery. Good indexes, moderate revisions/entity, and modern query planners help significantly.

### 5.3. As-Of Queries Across Many Entities Are Harder

A question:

> At revision 50,000, which orders belonging to tenant 42 had status PAID?

This requires selecting **the latest audit row <= 50,000 for every entity**, then filtering status/tenant accordingly. It is not a single-ID lookup, but a multi-key-group problem.

A correlated max-revision pattern over a huge history table can be expensive. Optimizer, distribution, filter selectivity, and index design determine actual cost.

## 6. `ValidityAuditStrategy`: Adding End Revision

Validity strategy adds the end boundary of each version's validity.

Example:

| id | REV | REVEND | REVTYPE | status | total_amount |
| ---: | ---: | ---: | --- | --- | ---: |
| 9001 | 12 | 19 | ADD | DRAFT | 100 |
| 9001 | 19 | 27 | MOD | PAID | 100 |
| 9001 | 27 | 41 | MOD | PAID | 120 |
| 9001 | 41 | 58 | MOD | COMPLETED | 120 |
| 9001 | 58 | NULL | DEL | — | — |

Each audit row states that the version starts at `REV` and ends **before** `REVEND`.

For example, the REV 27 row is effective at:

~~~text
27 <= targetRevision < 41
~~~

The newest row typically has `REVEND = NULL` because no subsequent audit revision exists yet for that entity. After DELETE, the deletion row may be the final version letting Envers know the entity no longer exists.

### 6.1. Half-Open Interval Formula

For revision R:

\[
\mathrm{REV} \le R \land
(\mathrm{REVEND} > R \lor \mathrm{REVEND\ IS\ NULL})
\]

The `[REV, REVEND)` form ensures each revision matches at most one valid version of an entity when historical data is consistent.

### 6.2. Conceptual SQL

~~~sql
SELECT a.*
FROM purchase_orders_AUD a
WHERE a.id = :orderId
  AND a.REV <= :targetRevision
  AND (
      a.REVEND > :targetRevision
      OR a.REVEND IS NULL
  )
  AND a.REVTYPE <> 2;
~~~

This SQL often expresses version validity more cleanly and can let the database use range predicates/indexes. Still, predicates with `OR ... IS NULL`, selectivity, and index layout require benchmarking.

### 6.3. Why Is Write Cost Higher?

When updating Order at revision 41, the strategy must:

1. Insert the new audit row starting at 41.
2. Close the prior row by setting `REVEND = 41`.

Conceptual SQL:

~~~sql
UPDATE purchase_orders_AUD
SET REVEND = 41
WHERE id = 9001 AND REV = 27;

INSERT INTO purchase_orders_AUD
    (id, REV, REVEND, REVTYPE, status, total_amount)
VALUES
    (9001, 41, NULL, 1, 'COMPLETED', 120);
~~~

This adds **an extra UPDATE on the history table** compared to an insert-only audit strategy. It can increase:

- Write amplification.
- WAL/redo/transaction logs.
- Index maintenance.
- Row locks on the previous audit row.
- Vacuum/bloat costs depending on database.
- Rollback and migration complexity.

Do not look solely at the extra column in the audit table and conclude validity's storage overhead is just `REVEND`'s size. Updating old rows also carries operational cost.

## 7. Configuring Default and Validity in Hibernate

Configuring `DefaultAuditStrategy` uses the Envers class:

~~~properties
org.hibernate.envers.audit_strategy=org.hibernate.envers.strategy.DefaultAuditStrategy
~~~

Switching to validity:

~~~properties
org.hibernate.envers.audit_strategy=org.hibernate.envers.strategy.ValidityAuditStrategy
~~~

Spring Boot `application.yml` example:

~~~yaml
spring:
  jpa:
    properties:
      org.hibernate.envers.audit_strategy: org.hibernate.envers.strategy.ValidityAuditStrategy
      org.hibernate.envers.audit_strategy_validity_store_revend_timestamp: true
~~~

These property names belong to Envers configurations of matching Hibernate versions. Check documentation for your actual ORM/Envers version, especially when upgrading from Hibernate 5 to 6/7.

### 7.1. Do Not Treat Changing Config as Data Migration

If an application already has `_AUD` tables under the default strategy, merely switching the property to validity **does not populate `REVEND` for existing audit history**.

You must:

- Add the corresponding columns/schema.
- Backfill end revisions for each entity key.
- Verify revision ordering and deletion rows.
- Execute the migration under controlled concurrency.
- Validate `AuditReader` results before and after.
- Have a rollback plan and backups.

Skipping this step can cause as-of queries to return multiple versions or wrong results.

### 7.2. Customizing End-Revision Column Names

Envers has properties to customize end-revision and end-timestamp column names in appropriate versions, such as `REVEND`, `REVEND_TSTMP` defaults. If using custom naming strategies or schema conventions, inspect generated DDL rather than guessing fixed names.

### 7.3. A Persistence Unit Needs One Consistent Strategy

Do not assume you can mix default for one audited entity and validity for another within the same Envers configuration without special extensions/architecture. The audit strategy is chosen at the persistence unit/session factory Envers config level; account for all history tables during migration.

## 8. `REVEND_TSTMP`: End Timestamp for Data Operations

Validity strategy can also store the ending revision's timestamp:

~~~properties
org.hibernate.envers.audit_strategy_validity_store_revend_timestamp=true
~~~

When configured, each audit row can get a corresponding column such as `REVEND_TSTMP`.

### 8.1. `REVEND` vs. `REVEND_TSTMP`

- `REVEND`: the next revision number that ended this version.
- `REVEND_TSTMP`: timestamp tied to that end revision, helpful for time-based operations/partitioning/retention.
- `REVINFO.REVTSTMP`: timestamp of when the starting revision was recorded.

`REVEND_TSTMP` is not "when the user first edited the entity" and is not automatically an exact commit timestamp.

### 8.2. Why Store the Extra Timestamp?

To manage audit tables by time, you may want to identify versions **whose validity ended before a cutoff**. That can make partitioning/archiving easier than joining `REVINFO` to look up every row's end revision timestamp.

### 8.3. The Price Paid

- Extra column on audit rows.
- Potential extra index.
- Updating the previous audit row must also write the end timestamp.
- Timestamp conversion/precision must stay consistent.
- Migration backfills must look up the ending revision's timestamp.
- Currently valid rows have `REVEND_TSTMP = NULL`.

### 8.4. Cannot Purge Old Rows Based Solely on Created Timestamp

A row started at a 2020 revision may still be the effective version in 2026. Deleting it simply because its `REVINFO.REVTSTMP` is old can strip away the baseline for current or recent as-of queries.

Retention/partitioning must rely on **the version span still needed**, not merely the audit row's creation date.

## 9. Visual Comparison of the Two Strategies

~~~mermaid
flowchart TD
    A["Revision 12: ADD"] --> B["Revision 19: MOD"]
    B --> C["Revision 27: MOD"]
    C --> D["Revision 41: MOD"]
    D --> E["Revision 58: DEL"]
    F["Default strategy"] --> G["Append audit row REV each time"]
    H["Validity strategy"] --> I["Insert row REV + close prior row with REVEND"]
    G --> J["As-of query: MAX REV <= target"]
    I --> K["As-of query: REV <= target < REVEND"]
~~~

An important conclusion:

**Both strategies write a new audit version on every audited change. Validity does not eliminate snapshots; it adds validity-interval metadata to improve certain query patterns.**

## 10. `AuditReader`: Reading Historical Versions

Envers APIs typically start with:

~~~java
import jakarta.persistence.EntityManager;
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;

AuditReader reader = AuditReaderFactory.get(entityManager);
~~~

### 10.1. Finding One Entity at a Revision

~~~java
PurchaseOrder stateAt27 =
    reader.find(PurchaseOrder.class, 9001L, 27);
~~~

The result represents the entity's historical state at revision 27 per Envers. It is not a managed live entity to edit expecting dirty checking to update the current business table.

### 10.2. Finding All Revision Numbers of an Entity

~~~java
List<Number> revisions =
    reader.getRevisions(PurchaseOrder.class, 9001L);
~~~

Example output:

~~~text
[12, 19, 27, 41, 58]
~~~

Exact history depends on which changes were audited by Envers. Modifying an `@NotAudited` field without other audited changes may not create a revision for that entity.

### 10.3. Looking Up Revision Metadata

~~~java
import org.hibernate.envers.DefaultRevisionEntity;

DefaultRevisionEntity revision =
    reader.findRevision(DefaultRevisionEntity.class, 27);
~~~

When using a **custom revision entity**, replace `DefaultRevisionEntity.class` with the project's custom revision class. Timestamp/actor metadata follows that revision entity mapping.

### 10.4. As-Of at a Point in Time

Envers has an API such as:

~~~java
Number revisionNumber =
    reader.getRevisionNumberForDate(
        java.util.Date.from(
            java.time.Instant.parse("2026-11-15T08:00:00Z")
        )
    );
~~~

The point in time maps to a revision using timestamps stored by Envers. **It is not perfect time-travel by commit timestamp** across all concurrency scenarios or backfilled data. Check API/version semantics and handle times outside revision history bounds.

### 10.5. Do Not Measure Performance Solely Through the AuditReader API

Two systems can both call `reader.find()`, yet one uses default strategy and the other validity; SQL and index access paths differ. Enable SQL logging and inspect execution plans to see real queries.

## 11. `AuditQuery`: Viewing Multiple Revisions of an Entity

Example:

~~~java
import org.hibernate.envers.query.AuditEntity;
import org.hibernate.envers.query.AuditQuery;

AuditQuery query = reader.createQuery()
    .forRevisionsOfEntity(
        PurchaseOrder.class,
        false,
        true
    )
    .add(AuditEntity.id().eq(9001L))
    .addOrder(AuditEntity.revisionNumber().asc());

List<?> results = query.getResultList();
~~~

In `forRevisionsOfEntity(EntityClass, selectEntitiesOnly, selectDeletedEntities)`, when `selectEntitiesOnly = false`, results are elements containing:

1. Entity snapshot.
2. Revision entity.
3. `RevisionType`.

~~~java
for (Object item : results) {
    Object[] tuple = (Object[]) item;
    PurchaseOrder snapshot = (PurchaseOrder) tuple[0];
    Object revisionEntity = tuple[1];
    org.hibernate.envers.RevisionType type =
        (org.hibernate.envers.RevisionType) tuple[2];

    // Map to a DTO for API response; do not expose raw JPA graphs.
}
~~~

Result shapes and property-query capabilities depend on API/Envers version. When building a revision timeline UI, map cleanly to DTOs and limit revisions per request.

### 11.1. Reading All Versions Can Be Very Expensive

If an entity has been updated 100,000 times, querying the entire history into memory is unsuitable. Paginate/filter by revision range, cap row counts, and project only needed fields.

### 11.2. History UIs Often Need Two Queries

A typical design consists of:

- Listing revision metadata (revision, actor, timestamp, type).
- When the user opens a revision, fetching the detailed snapshot.

This reduces payload bytes and object hydration compared to loading full entity snapshots immediately on page open.

## 12. Querying the State of a Set of Entities at a Revision

Envers supports queries like:

~~~java
List<?> paidOrders = reader.createQuery()
    .forEntitiesAtRevision(
        PurchaseOrder.class,
        1000
    )
    .add(
        AuditEntity.property("status")
            .eq(OrderStatus.PAID)
    )
    .getResultList();
~~~

Meaning: fetch audited entities satisfying the condition **at the requested historical revision**.

### 12.1. Different from Querying the Current Table

~~~hql
select o
from PurchaseOrder o
where o.status = :status
~~~

Live queries see only **current state**. Envers as-of queries must resolve the valid version for every entity; cost is usually higher.

### 12.2. Default Strategy May Need a Subquery per Group

With large audit histories, finding the latest revision <= R across many IDs is a heavy workload. Depending on the database, correlated subquery/max patterns can trigger many index lookups or scans.

### 12.3. Validity Strategy Expresses State as an Interval

For each row:

~~~text
REV <= R
AND (REVEND > R OR REVEND IS NULL)
~~~

Interval conditions can be friendlier to query planners in many cases. Yet when queries filter many properties, join associations, and return hundreds of thousands of entities, indexes and physical design still dominate latency.

### 12.4. Querying Many Revisions Is Expensive Under Both

If a report needs 365 daily snapshots across 5 million entities, even validity strategy represents heavy computation. You may need:

- Materialized daily snapshots.
- Warehouse analytics.
- Incremental aggregate tables.
- Partitioned/cold historical storage.
- Bounded reports by tenant/time.

Do not force massive analytical history reports through online `AuditReader`.

## 13. When You Only Want to Know "Which Field Changed?"

Envers modified flags can support querying revisions that changed a specific property.

### 13.1. Enabling on Class or Property

~~~java
@Entity
@Audited(withModifiedFlag = true)
public class PurchaseOrder {
    // ...
}
~~~

Or mark individual properties per Envers version API:

~~~java
@Audited(withModifiedFlag = true)
private BigDecimal totalAmount;
~~~

### 13.2. Querying Revisions Where a Property Changed

~~~java
List<?> changes = reader.createQuery()
    .forRevisionsOfEntity(
        PurchaseOrder.class,
        false,
        true
    )
    .add(AuditEntity.id().eq(9001L))
    .add(
        AuditEntity.property("totalAmount").hasChanged()
    )
    .getResultList();
~~~

This is a clear win when an audit UI asks for "price changes". Modified flags must be enabled for the property used with `hasChanged()` per Envers contract.

### 13.3. Cost of Modified Flags

Suppose an entity has 50 audited properties and flags are enabled for all. The audit table can gain roughly 50 boolean columns, increasing:

- Row width and schema complexity.
- Data/index storage if flags are indexed.
- Cost of INSERTing audit rows.
- Migration effort when new fields appear.
- Query/reporting complexity.

Only enable flags on fields actually queried, or when the product requires broad diff UIs. **Modified flags do not replace snapshot history**, nor do they produce an audit event explaining the cause of change.

### 13.4. Computing Diffs by Comparing Two Snapshots

With few revisions, the UI can load two consecutive versions and compare audited fields. This avoids extra flag columns at the cost of extra read/CPU work, especially on wide entities or high request volume.

This is a trade-off between **pre-storing change metadata** and **computing on read**.

## 14. `@Audited` and `@NotAudited` Scope Impacts Storage

Not every property is worth storing at every revision.

Example:

~~~java
@Entity
@Audited
public class Product {

    @Id
    private Long id;

    private BigDecimal listPrice;

    private String displayName;

    @org.hibernate.envers.NotAudited
    @Lob
    private String htmlDescription;

    @org.hibernate.envers.NotAudited
    private Long transientViewCounter;
}
~~~

If `htmlDescription` is very large and `transientViewCounter` increments continuously, excluding them from auditing can dramatically shrink history size and write frequency.

### 14.1. Do Not Audit Technical Counters Without Business Value

High-frequency counters like view count, lastSeen, or cache refresh timestamps rarely belong in permanent business history. Keeping them on audited entities generates excessive audit rows and adds noise to business history.

Consider:

- Moving counters to an unaudited table/entity.
- Using separate aggregate metrics.
- Recording sampled events for analytics.
- Auditing only business-critical fields.

### 14.2. Narrowing Audit Scope Changes Snapshot Completeness

If `htmlDescription` is `@NotAudited`, do not claim Envers reconstructs **the entire entity** accurately at every revision. Excluded fields have no corresponding history.

Non-audited relation targets also resolve current data instead of history; review carefully before presenting "last year's state".

### 14.3. Splitting Aggregates into Well-Scoped Entities

If an entity has 100 fields yet only 10 change frequently and require auditing, consider:

- Splitting structures into entities/value objects with appropriate lifecycles.
- Auditing business-critical parts.
- Leaving cached/derived data unaudited.
- Without breaking aggregate invariants merely to reduce audit rows.

Proper domain design still takes priority over blind storage optimization.

## 15. Entity Relationships and History Explosion

Envers does not audit only scalar properties. Associations can cause audit rows and audit join tables to multiply rapidly.

Suppose:

~~~java
@Entity
@Audited
public class PurchaseOrder {

    @Id
    private Long id;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;
}
~~~

~~~java
@Entity
@Audited
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private PurchaseOrder order;

    private int quantity;
}
~~~

One transaction might modify the parent, add 10 lines, and edit 5 lines. Depending on mapping, ownership, and Envers relation auditing, many audit rows can be written across related tables, not just one `PurchaseOrder_AUD` row.

### 15.1. When Collection Changes Create Revisions

Envers has `revision_on_collection_change` configuration governing how changes on non-owning collections are handled. Default behavior and details depend on Envers version/mapping.

For aggregates with frequently changing collections, measure:

- Revision rows on parent.
- Revision rows on children.
- Rows in audit join tables.
- Validity write amplification.
- SQL queries needed to reconstruct relations at old revisions.

### 15.2. `@ManyToMany` and Audit Join Tables

A many-to-many association can require a dedicated audit table storing link history. Adding/removing N links grows row counts independently of business entity updates.

Do not estimate storage using "1 entity update = 1 audit row" if graphs include collections.

### 15.3. Audited Relation Pointing to Non-Audited Target

In supported scenarios, Envers provides APIs such as:

~~~java
@Audited(
    targetAuditMode =
        org.hibernate.envers.RelationTargetAuditMode.NOT_AUDITED
)
@ManyToOne(fetch = FetchType.LAZY)
private Currency currency;
~~~

If the relation target is unaudited, history may reference **the target's current values** rather than its state at the older revision. This can suit immutable lookup tables (`Currency`), yet is risky if target names/attributes change over time.

Even though the audit table is smaller, relationship history may fail to show "exact data as of that time" as users expect.

## 16. Revision Entity and Actor Metadata

Envers allows custom revision entities to capture actor, tenant, request ID, or source system.

Example:

~~~java
import jakarta.persistence.*;
import org.hibernate.envers.*;

@Entity
@RevisionEntity(ActorRevisionListener.class)
@Table(name = "audit_revision")
public class ActorRevision {

    @Id
    @GeneratedValue
    @RevisionNumber
    private int id;

    @RevisionTimestamp
    private long timestamp;

    @Column(name = "actor_id", length = 100)
    private String actorId;

    @Column(name = "source_system", length = 50)
    private String sourceSystem;

    public void setActorId(String actorId) {
        this.actorId = actorId;
    }

    public void setSourceSystem(String sourceSystem) {
        this.sourceSystem = sourceSystem;
    }
}
~~~

Listener:

~~~java
import org.hibernate.envers.RevisionListener;

public class ActorRevisionListener
        implements RevisionListener {

    @Override
    public void newRevision(Object revisionEntity) {
        ActorRevision rev = (ActorRevision) revisionEntity;

        AuditActor actor = AuditActorContext.current();
        rev.setActorId(actor.id());
        rev.setSourceSystem(actor.sourceSystem());
    }
}
~~~

`AuditActor` and `AuditActorContext` are application-implemented abstractions drawing from authenticated context. Do not assume an Envers listener is automatically a Spring bean or always able to inject `SecurityContext` like a normal service.

### 16.1. Shared Revision Entity Across Multiple Entity Changes

One transaction updating multiple audited entities can share one revision entity. Thus actor, timestamp, and request ID at revision level fit well when changes stem from one operation.

If **different actors for individual changes in the same transaction** are needed, revision-level metadata is insufficient. Design per-change audit events or dedicated metadata.

### 16.2. Keep Revision Entities Lean

If every revision stores multi-KB JSON payloads, the revision table grows larger and joins in audit queries get heavier.

Usually store only key identifiers/correlation metadata in the revision entity; detailed payloads belong in separate event storage with appropriate access control and retention.

### 16.3. Do Not Rely on Client-Supplied Actors

Actor IDs must come from server-verified principal/job contexts. An HTTP request sending `updatedBy = admin` should never dictate the audit author.

### 16.4. Thread and Async Boundaries

Security context or custom `ThreadLocal` does not propagate automatically to other threads in jobs/`@Async`. If an audit listener runs in a worker, pass context safely and clear it after every task to prevent misattributing actors across requests.

## 17. Why Can Validity Read Faster Yet Write Slower?

### 17.1. Default: More Work at SELECT Time

Default strategy typically stores:

~~~text
(id, REV, REVTYPE, audited fields...)
~~~

During as-of queries, the database must find the row with the highest REV not exceeding target for each entity. Some queries optimize well via indexes; across large sets of entity groups, finding MAX can become costly.

### 17.2. Validity: More Work at UPDATE Time

Validity stores:

~~~text
(id, REV, REVEND, REVTYPE, audited fields...)
~~~

When writing a new version, the prior row's end revision is updated earlier/concurrently within the transaction. The work of determining validity intervals is **paid upfront on write**.

### 17.3. Trade-Off Rule

> Default usually trades **less write work** for **more read work on history queries**. Validity usually trades **extra write and storage work** to **simplify certain as-of queries**.

This is a tendency, not an absolute guarantee. A workload mostly viewing single-ID revision timelines may see little benefit from Validity; conversely, multi-entity as-of reports may benefit significantly.

## 18. Storage Estimation Model

Let:

- `E`: number of audited entities created within the retention period.
- `U`: total audited entity updates.
- `D`: number of deletes producing audit rows.
- `W`: average audit row size including audited columns and basic metadata, **excluding indexes/storage overhead**.
- `V`: average extra storage for validity end revision/timestamp.
- `F`: extra storage for modified flags.
- `I`: index/WAL/TOAST/partition/storage overhead, DB-dependent.

Rough estimate:

\[
N_{\text{audit}} \approx E + U + D
\]

\[
S_{\text{default}} \approx N_{\text{audit}}\times W + I
\]

\[
S_{\text{validity}} \approx
N_{\text{audit}}\times (W+V+F) + I'
\]

`I'` can exceed `I` due to `REVEND`/timestamp indexes and write amplification, though DB compression and physical layout also matter.

### 18.1. Quantitative Example

Suppose:

- 20 million Orders created.
- 80 million total updates to audited fields.
- 5 million deletes with audit records.
- Average 500 physical bytes per audit row under simple assumptions.

Then:

~~~text
Audit rows ≈ 20M + 80M + 5M = 105M rows

Raw audit data ≈ 105M × 500 bytes
               = 52.5 billion bytes
               ≈ 52.5 GB (decimal)
~~~

This number **excludes** indexes, page overhead, TOAST/LOB, WAL, replication, vacuum bloat, backups, and the revision table. Real footprint can differ substantially.

If adding 24 bytes/row for end metadata/flags under an illustrative assumption:

~~~text
105M × 24 bytes ≈ 2.52 GB additional raw data
~~~

That is only **row storage**; validity strategy also UPDATEs prior rows, generating extra WAL/index work, so it cannot be evaluated by 2.52 GB alone.

### 18.2. What Usually Matters Most Is Update Frequency

A 50-million-row table whose rows rarely change can have a smaller audit history than a 1-million-row table updated hundreds of times per row.

Measure:

- Audited changes/entity/day.
- Distribution: are most entities rarely edited or do hot entities churn heavily?
- Size of audited columns.
- Collection/link churn.
- Retention duration.
- Snapshots queried per day.
- Read/write ratio in the audit workload.

## 19. Change Frequency and Hot Entities

An order usually changes only a few times: DRAFT → PAID → SHIPPED → COMPLETED. Yet an aggregate account, counter, or mutable config record might change thousands of times an hour.

If Envers audits both identically, hot entities can bloat audit tables and increase write contention.

### 19.1. Separate High-Churn Data

If `viewCounter` changes 10,000 times/day without legal need to track every increment, separating it from the audited entity or marking `@NotAudited` cuts audit churn.

### 19.2. Validity Updates Can Cause Contention

Every new version must close the previous row; if multiple transactions concurrently modify the same entity, entity locking/versions already create contention, while validity adds operations on the previous audit row. Test hotspot scenarios under real isolation and optimistic locking, not just benchmarks writing independent IDs.

### 19.3. Excluding a Field Requires Understanding the Trade-Off

If changes touch only `@NotAudited` fields, Envers may not create a new entity revision. This saves storage yet means history does not record every write operation on the entity.

Maintain a clear contract of "which fields have history", avoiding calling a heavily excluded dataset a "full audit".

## 20. Performance Metrics to Compare

Do not benchmark just a single `reader.find()` call.

| Metric | Why It Matters |
| --- | --- |
| Entity writes/second | Business transaction throughput |
| P95/P99 write latency | Does validity slow down the write tail? |
| JDBC statements/update | Reveals extra audit row UPDATEs |
| Audit rows/transaction | How much do collection/relation changes amplify? |
| WAL/redo bytes/second | Estimates write amplification |
| Index page reads/writes | Actual index behavior |
| P95 as-of entity lookup | Single-ID history |
| P95 as-of list/report | Multi-ID history |
| Revision timeline latency | Reading full revisions or ranges |
| Audit table/index size | Storage and backups |
| Deadlocks/lock waits | Hot entities and concurrency |
| DB CPU/IO/memory | Query plan cost |
| Retention/archival duration | Operational viability at scale |

### 20.1. Measure on Identical Datasets and Workloads

Comparing two strategies across different datasets skews results. Benchmarks need:

- Same updates/deletes ratio per entity.
- Same column/relation sizes.
- Same page caches and DB versions.
- Same transactions/concurrency/isolation.
- Optimal indexes tuned for each strategy.
- Same single-ID and multi-entity as-of queries.

Save results alongside SQL EXPLAIN/metrics, never an uncontextualized table claiming "Validity is 3x faster".

## 21. Indexes for `DefaultAuditStrategy`

For timelines or finding a version by entity ID:

~~~sql
CREATE INDEX idx_orders_aud_id_rev_desc
ON purchase_orders_AUD (id, REV DESC);
~~~

This index can assist queries like:

~~~sql
SELECT *
FROM purchase_orders_AUD
WHERE id = :id
  AND REV <= :revision
ORDER BY REV DESC
FETCH FIRST 1 ROW ONLY;
~~~

`FETCH FIRST` SQL is illustrative; syntax and plans depend on the DB.

### 21.1. Index on `REV` Alone Is Rarely Enough

If workloads consistently query history by one ID, a composite index `(id,REV)` usually makes far more sense than `(REV)` alone. Time-based timelines or system-wide audit analytics may need different indexes.

### 21.2. Do Not Index Every Audited Property

If an audit table has 50 fields and you index all of them, storage/write overhead can outweigh benefits. Choose indexes based on real query patterns, such as actor/time, status at revision, or ID/revision.

### 21.3. Multi-Entity As-Of List Queries Need Separate Planning

An `(id,REV)` index great for single-ID lookups may not solve "all entities at R with status X". Another index/projection/reporting path may be needed; inspect `EXPLAIN (ANALYZE, BUFFERS)` on the target database.

## 22. Indexes for `ValidityAuditStrategy`

Validity queries typically have:

~~~sql
WHERE a.id = :id
  AND a.REV <= :target
  AND (a.REVEND > :target OR a.REVEND IS NULL)
~~~

Candidate index:

~~~sql
CREATE INDEX idx_orders_aud_id_rev_revend
ON purchase_orders_AUD (id, REV, REVEND);
~~~

Or split:

~~~sql
CREATE INDEX idx_orders_aud_id_rev
ON purchase_orders_AUD (id, REV);

CREATE INDEX idx_orders_aud_id_revend
ON purchase_orders_AUD (id, REVEND);
~~~

Do not blindly create both variants. Index selection depends on query selectivity, table size, DB capabilities, and execution plans.

### 22.1. `REVEND` Often Has Many NULLs

Currently active rows can have `REVEND IS NULL`. The NULL ratio depends on live entity count vs. historical version count. Index behavior with NULLs varies by DB; partial indexes can be considered where supported, after benchmarking.

### 22.2. End-Timestamp Index for Retention

When `REVEND_TSTMP` is enabled:

~~~sql
CREATE INDEX idx_orders_aud_end_time
ON purchase_orders_AUD (REVEND_TSTMP);
~~~

This index helps identify rows whose validity ended before a cutoff. Weigh update/index overhead and partitioning plans; with effective partition pruning, identical per-partition indexes may be unnecessary.

## 23. Partitioning Audit Tables

When audit tables grow huge, partitioning can help:

- Prune partitions when queries/filters align.
- Archive/drop expired partitions.
- Reduce individual partition index sizes.
- Improve maintenance and backup strategies in some systems.

### 23.1. Why Is Partitioning by Start `REV` Simple Yet Hard to Clean Up?

If partitioned by `REV` at version start, a row created in 2020 might still be the active version needed for an as-of query in 2026. Dropping the entire 2020 partition would destroy the baseline for later versions.

### 23.2. `REVEND_TSTMP` Helps Once Versions Have Ended

With `ValidityAuditStrategy` and end timestamps, you can explore partitioning/retention based on **when validity ended**, making expired versions prior to a cutoff easier to isolate.

Yet practical design remains complex:

- Still-active rows have `REVEND_TSTMP=NULL`.
- Partition keys can change when a row closes, triggering row movement depending on DB.
- Foreign keys to the revision table can block dropping partitions.
- Audit queries need a baseline for the earliest retained cutoff.
- Child/relationship histories may need longer retention than the root.
- Revision metadata may be shared across multiple audit tables.

Do not describe "turn on `REVEND_TSTMP` and drop old partitions" as an effortless built-in Envers feature.

### 23.3. Cold Archives Do Not Keep `AuditReader` Working Automatically

If you move audit rows to object storage or a warehouse and delete them from the main DB, `AuditReader` connected to the live DB will not automatically search archived history.

Establish a clear API contract: recent data queried online, older history queried via an archive service or restored through an operational workflow. Product stakeholders must accept these boundaries.

### 23.4. PostgreSQL Partitioning Has Its Own Schema Constraints

Support for primary keys/unique constraints on partitioned tables, foreign keys, partition key updates, and local indexes depends on database version/config. Before partitioning `_AUD` tables, test Envers migrations/DDL/queries on the real target DB version; never just write assumed DDL.

## 24. Retention: How Long Should History Be Kept?

Requirements vary:

- 30–90 days for recent operational debugging.
- 1–3 years for customer support.
- 5–10 years or longer for finance/compliance per regulations.
- Legal holds requiring keeping certain records longer.
- Privacy policies requiring erasing/anonymizing personal data.

### 24.1. Envers Does Not Automatically Enforce Per-Entity TTL

An `@Audited` entity does not automatically purge its audit rows after 365 days. Retention is a separate operational/application decision.

### 24.2. Never Arbitrarily `DELETE` Audit Rows

Dangerous example:

~~~sql
DELETE FROM purchase_orders_AUD
WHERE REV < :cutoffRevision;
~~~

Under default strategy, this can delete **the last audit record before cutoff** of a still-existing entity, leaving post-cutoff as-of queries without a baseline.

Under validity strategy, deleting rows by REV without considering `REVEND` and relationships also breaks correctness.

### 24.3. A Baseline Policy Is Required

When trimming history, decide:

- Are as-of queries before the cutoff permitted?
- Is a baseline snapshot retained at cutoff for each entity?
- How are entities deleted before cutoff handled?
- Are relationships and reference histories still coherent?
- Must range boundaries or revision mappings be adjusted?
- What should `AuditReader` return if a user requests a purged revision?

Retention may require **re-materializing a milestone snapshot** or archiving, not merely deleting old rows.

### 24.4. `REVINFO` Holds Shared Revisions

One revision can be referenced by many audit tables. Deleting `REVINFO` rows because one audit table purged data can break FKs/history of other entities.

Account for the revision metadata reference graph, per-entity retention differences, and deletion ordering.

## 25. Entity Deletion and `store_data_at_delete`

Under common setups, a DEL audit row records ID and revision type while leaving many audited field values NULL. Because the pre-deletion snapshot already holds data, pre-delete state can be read from the immediately preceding revision.

Envers has the property:

~~~properties
org.hibernate.envers.store_data_at_delete=true
~~~

to store additional entity data in the deletion revision per supported capability/version.

### 25.1. Advantages

When inspecting a deletion event, the delete audit row itself holds the data as of deletion without needing to look up the preceding row to display details.

### 25.2. Costs

- Duplicates data already stored in the prior revision.
- Enlarges deletion audit rows.
- Can increase write/backup time.
- May affect sensitive data retention/erasure requirements.

If deletes are rare, cost may be small. If the system creates/deletes data heavily, weigh carefully.

### 25.3. Deletion Is Not Audit Purge

Deleting an entity in the main table does not delete Envers history. If personal data erasure is required, establish a dedicated process for audit history respecting retention/legal holds and checking all copies/backups.

## 26. `@NotAudited` and Privacy

Audit history can preserve past versions of:

- Email, phone number, address.
- Payment details.
- Tokens/secrets (should not be stored).
- User-generated content.
- PII modified or deleted in the main table.

If `@Audited` is enabled on an entity with sensitive data, old values can linger long in audit tables.

### 26.1. Do Not Audit Secrets

Never store passwords, API tokens, session secrets, encryption keys, or confidential secrets in audit tables simply because the entity contains them. Use `@NotAudited` or split storage/masking appropriately.

### 26.2. Encryption Does Not Replace Retention

Encrypted audit rows can still be subject to privacy policies. Manage keys, access rights, retention, and intentional deletion/erasure workflows.

### 26.3. Envers Is Not a Tamper-Proof Audit Log by Itself

Audit tables are database tables. Users with sufficient SQL privileges can UPDATE/DELETE rows unless restricted. `@Audited` does not automatically provide cryptographic integrity chains, WORM storage, or tamper-evident legal proof.

If non-repudiation/compliance is needed, consider append-only storage, DB privileges, signed logs, external archival, and independent monitoring.

## 27. Bulk HQL, Native SQL, and Changes Missed by Envers

A critical risk across all strategies:

~~~java
int affected = em.createQuery("""
    update PurchaseOrder o
       set o.status = :newStatus
     where o.status = :oldStatus
    """)
    .setParameter("newStatus", OrderStatus.COMPLETED)
    .setParameter("oldStatus", OrderStatus.PAID)
    .executeUpdate();
~~~

Bulk HQL/JPQL DML does not operate via dirty checking on individual managed entities, so **it does not by default create per-entity audit revisions along the Envers lifecycle path**.

Similarly:

~~~sql
UPDATE purchase_orders
SET status = 'COMPLETED'
WHERE status = 'PAID';
~~~

when executed via JDBC/native SQL/scripts outside the ORM is not automatically audited by Envers.

### 27.1. Impact on Historical Correctness

Suppose Order at revision 27 had `status=PAID`. A native UPDATE changes it to COMPLETED without Envers recording it. Afterward, `AuditReader` as-of queries still see PAID in history even though the main table holds COMPLETED.

That is not a bug in Default/Validity queries; **the write path was unaudited**.

### 27.2. Ways to Handle It

- For changes needing Envers auditing, use managed entity updates inside proper transactions.
- If bulk DML is unavoidable, design dedicated DB/application-level auditing and test it.
- With multiple writers outside the ORM, consider DB triggers/CDC or a unified audit service.
- If history must be strictly complete, never claim Envers is the single source of truth while non-ORM writers exist.

### 27.3. Do Not Arbitrarily `INSERT` into `*_AUD`

Manually writing audit rows to "patch history" involves revision entities, revision ordering, REVTYPE, associations, validity REVEND updates, and constraints. Do not perform ad hoc raw INSERTs; it easily corrupts Envers invariants.

If legacy history must be imported, run a dedicated migration with invariant checks and backup/rollback plans.

## 28. Default vs. Validity When Data Is Deleted and Recreated

If an entity is deleted and another entity is created with the same identifier (e.g., reused IDs in a legacy system), audit history can have multiple ADD/DEL lifecycles for one ID.

Both strategies must handle:

- Accurate ADD/DEL revisions.
- Null snapshots after deletion.
- Subsequent new ADD.
- Non-overlapping end intervals.
- Queries by ID and revision not mixing lifecycles incorrectly.

**Reusing primary keys is discouraged** wherever avoidable, especially in systems requiring clean history. When migrating from legacy systems, verify ID reuse behaviors against the Envers data model.

## 29. Optimizing History Queries: Read Only What Is Needed

Query types:

1. **Timeline by ID:** list revisions and actors of one entity.
2. **Snapshot by ID + revision:** fetch state at R.
3. **Diff two revisions:** view property changes.
4. **Multi-entity as-of query:** filter historical states of a set.
5. **Audit activity feed:** view recent changes by actor/time.
6. **Compliance reports:** multi-year retrieval with aggregates/cross-entity relations.

Optimization strategies differ per pattern.

### 29.1. For Timelines: Read Revision Metadata First

Instead of hydrating 100 revisions of full entities/collections, query revisions first and load snapshots only when a user opens one. This cuts data transfer and heap pressure.

### 29.2. For Diffs: Modified Flags vs. Snapshot Comparison?

- Rare diff requests: comparing two snapshots may suffice.
- Very frequent filtering by changed property: modified flags may pay off.
- True delta compression: consider specialized audit/event storage if Envers row snapshots cost too much.

### 29.3. For Large As-Of Reports: Materialize

If you regularly need "state of all contracts at month-end", build dedicated monthly snapshots/materialized views from the authoritative source instead of running the same as-of query across hundreds of millions of audit rows each time.

Control correctness, refresh policies, and traceability back to source revisions.

### 29.4. Do Not Fetch the Whole Graph Unnecessarily

An audited entity may have deep associations; deserializing the whole graph can emit many SQL queries or heavy hydration cost. Return DTO projections or bound fields and choose suitable query paths. History query APIs must enforce pagination, timeouts/limits, and authorization.

## 30. Optimizing Reads with EXPLAIN

Illustrative PostgreSQL example for default strategy:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT a.*
FROM purchase_orders_AUD a
WHERE a.id = 9001
  AND a.REV = (
      SELECT MAX(x.REV)
      FROM purchase_orders_AUD x
      WHERE x.id = a.id
        AND x.REV <= 50000
  )
  AND a.REVTYPE <> 2;
~~~

Validity:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT a.*
FROM purchase_orders_AUD a
WHERE a.id = 9001
  AND a.REV <= 50000
  AND (a.REVEND > 50000 OR a.REVEND IS NULL)
  AND a.REVTYPE <> 2;
~~~

These queries illustrate semantics, not replacing actual SQL generated by Envers. Inspect:

- Index scan vs. sequential scan?
- Rows examined vs. rows returned?
- Nested loops/subplan executions?
- Shared buffers hit/read?
- Sort/hash aggregates?
- P95 latency on representative queries?
- Significant variance between older vs. newer revisions?
- Does the query properly enforce tenant/authorization scope?

### 30.1. EXPLAIN on Representative Data

Benchmarking an entity with 4 revisions does not reflect an entity with 20,000 revisions. Similarly, a system with 1 million entities of 2 revisions each differs from 10,000 entities of 200 revisions each.

Include test populations for:

- Long-tail low-churn entities.
- Hot entities with huge revision counts.
- Deleted datasets.
- High-churn relationships.
- Single-row queries vs. bulk-row queries.

### 30.2. Prettier SQL Is Not Always Faster

Validity predicates look simpler, yet if the database picks a suboptimal index, it can still scan heavily. Conversely, correlated max queries can optimize very well with the right index. **Let measured results decide.**

## 31. Migrating from Default to Validity

A project initially picks default for fast writes; years later history grows large and as-of reports slow down. Switching to validity requires planning.

### 31.1. Pre-Migration Analysis

- Total audit tables and row counts.
- Entities with composite IDs.
- Deletions/recreations with the same ID.
- Audit join tables/relations.
- Metadata stored in the revision table.
- Whether DB has sufficient disk/transaction log space for backfill.
- Whether writers can pause or migration can run in consistent batches.
- Downtime and dual-write/backfill constraints.
- Whether current as-of results have a complete baseline.

### 31.2. Backfilling `REVEND` from Next Revision

Relational idea:

~~~sql
WITH next_versions AS (
    SELECT
        id,
        REV,
        LEAD(REV) OVER (
            PARTITION BY id
            ORDER BY REV
        ) AS next_rev
    FROM purchase_orders_AUD
)
UPDATE purchase_orders_AUD a
SET REVEND = n.next_rev
FROM next_versions n
WHERE a.id = n.id
  AND a.REV = n.REV;
~~~

This is **PostgreSQL SQL illustrating the algorithm**, not a migration safe to run directly in production. You may need different syntax, batching, constraints, table locks, multi-column logical IDs, proper delete semantics, and handling when no next revision exists.

If `REVEND_TSTMP` is enabled, join the revision table to look up the timestamp for `next_rev` with matching precision/type mapping.

### 31.3. Dry Run on a DB Clone

- Back up first.
- Migrate on a production-like clone.
- Compare `AuditReader.find()` across a large sample of IDs/revisions.
- Compare revision timelines/deletion semantics.
- Compare relationship history.
- Run EXPLAIN and write-load tests.
- Verify no overlapping ranges or unexpected gaps.
- Test the migration rollback strategy.

### 31.4. Do Not Mix Strategies Across Application Nodes

In a rolling deployment, if some nodes run default and others run validity against the same audit schema, nodes will write conflicting invariants. Coordinate cutover cleanly to avoid incompatible mixed writers.

### 31.5. Consider Separating Read Workloads Instead of Switching Strategy

If only one heavy historical report struggles, building a materialized snapshot/reporting store while keeping default auditing can carry lower risk than migrating all audit tables.

## 32. Migrating from Validity Back to Default

Switching back is also not just dropping columns. If the app already used validity, reporting tools, retention partitions, or indexes may depend on `REVEND`/`REVEND_TSTMP`.

Before reverting to default:

- Verify `AuditReader` query semantics on existing data.
- Evaluate as-of query performance without end-range columns.
- Check retention/backfill of purged history.
- Keep historical columns during a compatibility phase if needed.
- Schedule schema cleanup with a rollback plan.

In practice, retention and storage management often matter more than switching audit strategies after years of accumulated data.

## 33. Envers Compared to Other History Storage Models

To pick the right strategy, distinguish several architectures:

| Model | How It Stores | Advantages | Costs/Limits |
| --- | --- | --- | --- |
| Envers Default | Snapshot of audited state at REV | Simpler writes, ORM-integrated | As-of queries may use max-rev subqueries |
| Envers Validity | Snapshot + end revision | Range-as-of queries favorable | Extra UPDATE, end metadata, index overhead |
| Application diff log | Stores only changes | Change size can be small | State reconstruction needs replay/baseline, complex logic |
| Periodic full snapshots | Daily/monthly snapshots | Fast periodic point reports | Misses intermediate revisions, extra storage |
| Event sourcing | Append-only business events | Preserves cause/source of behavior, business replay | Complex domain design and event evolution |
| DB temporal/system-versioned tables | DB manages history natively | Covers many SQL writes per DB | Vendor lock-in, different semantics/retention |
| CDC log | Captures DB changes from logs | Fits streaming, analytics | Lacks actor/domain meaning, different retention/outcomes |
| Audit trigger | Trigger records before/after | Can cover SQL writers | DB code, maintenance, complex consistency auditing |

### 33.1. Envers Is Not Event Sourcing

Envers audits entity state snapshots. Event sourcing stores domain events like `PaymentCaptured`, `OrderShipped`. One state change can stem from many business causes, and Envers does not automatically record that cause.

### 33.2. Envers Is Not a Bitemporal Database

Bitemporal data distinguishes:

- **Transaction time:** when the system recorded the version.
- **Valid time:** the time span during which data is effective in business terms, which may differ from when the system recorded it.

Envers revision history follows audited ORM change milestones. Validity's `REVEND` is **end by revision**, not automatically business valid-time end.

If the business needs backdated contracts or past/future legal effectiveness, model `validFrom`/`validTo` or separate temporal tables with clear semantics.

### 33.3. Combining Multiple Models Can Make Sense

Example:

- Envers stores order business state history.
- Outbox publishes domain events.
- Warehouse stores daily revenue snapshots.
- CDC streams DB data to analytics.
- DB triggers manage timestamps for non-ORM writers.

Give each layer clear ownership, retention, and consistency contracts; avoid retaining 5 redundant copies of history indefinitely without justification.

## 34. Multi-Tenant Auditing and Access Control

A multi-tenant system may store shared audit rows. History often holds more sensitive data than current tables because it keeps prior values.

### 34.1. Do Not Rely on Live Entities Already Being Filtered

An API accepting:

~~~http
GET /orders/9001/history
~~~

must never call `AuditReader.find()` and return results merely because the caller knows the ID. Verify permission to view history for the right tenant/subject.

### 34.2. Historical Authorization vs. Current Authorization

Define a policy:

- Can a user allowed to view the current order view all of its history?
- If an order changed tenants or ownership, which time's permissions apply?
- If a record was deleted, who is allowed to retrieve its history?
- Can support/admin view fields hidden on the live table?

Envers does not decide business answers on its own. Enforce authorization in the service/reporting layer and test every query path.

### 34.3. Tenant in Revision Metadata Alone Is Insufficient

If the revision entity has `tenantId` yet a transaction can touch multiple tenants (e.g., background maintenance), a revision-level tenant field cannot accurately represent all audit rows. Consider tenant on audited entities or an appropriate per-change scoping model.

### 34.4. AuditReader and Filters

Do not assume Hibernate filters/soft-delete/tenant restrictions on live entities apply identically to all Envers audit queries. Inspect actual SQL and add necessary authorization predicates/partitioning.

## 35. Querying History After Schema Evolution

Java entities evolve across application releases:

~~~text
v1: Order(id, status, amount)
v2: Order(id, status, amount, currency)
v3: Order(id, status, grossAmount, taxAmount, currency)
~~~

Audit tables must also be migrated to match schema mappings.

### 35.1. Adding an Audited Field

If `currency` is added to an audited entity, old audit rows lack true historical values for the new field. Backfills may only guess rather than producing real history.

Choose a policy:

- NULL/unknown for older revisions.
- Default value labeled as inferred.
- Migration from a reliable historical data source.
- Reporting DTOs aware of revision schema versions.

### 35.2. Renaming or Changing Field Types

Changing `amount` to `grossAmount` is not just a Java refactor; migrate audit tables, indexes, queries, and history consumers. If semantics change (gross vs. net), do not simply rename and treat history as equivalent.

### 35.3. Switching Strategy During Schema Changes Raises Risk

Do not combine Default→Validity, inheritance changes, adding modified flags, and partition migrations into one poorly tested deploy. Separate migrations so each is reversible with independent checkpoints.

## 36. Transactional Consistency of Audit and Entities

When writing entities properly through Hibernate/Envers, audit rows are written in the same transaction as entity changes; if the transaction rolls back, audit inserts/updates roll back too.

This prevents "succeeded" audit states for rolled-back entity writes, **yet does not make external non-DB business side effects atomic**.

### 36.1. Do Not Send Emails Directly Inside an Envers Listener

Even after a revision row is created, the transaction may still roll back. Sending emails/webhooks before commit can emit false notifications.

If reliable post-commit events are needed, use a same-transaction outbox or after-commit hooks with awareness of failure windows.

### 36.2. Envers Does Not Auto-Audit All SQL Writers

If an administrator directly UPDATEs the live table, Envers has no ORM transaction event to record a corresponding historical row. Control DB write privileges or add database-level auditing.

### 36.3. Retries and Duplicate Effects

When a transaction fails, callers retry in a new transaction. Envers generally keeps only committed audit changes of successful transactions, while external business events must still be idempotent. Do not treat revision existence as proof an external message was sent only once.

## 37. Revision Timestamps and Point-in-Time History by Date

A feature:

> Show the order's state "at 00:00 on Nov 1".

Clarify:

- Which timezone defines the milestone?
- Which clock supplies the revision timestamp?
- Does Envers record the timestamp at revision creation or commit?
- Can concurrency cause revision order to diverge from wall-clock order?
- Did data migrations/backfills create revisions out of business-time order?

### 37.1. Do Not Treat `REV` as a Unix Timestamp

`REV = 50000` is a revision sequence number, not epoch time. To filter by time, use the revision entity timestamp or an appropriate time-to-revision API.

### 37.2. Business As-Of Differs from Transaction As-Of

If a contract took effect on Jan 1 yet was entered into the system on Jan 5, Envers records entry time; business `validFrom` must be a separate field.

A legal report needing accurate business effective dates may need to combine Envers transaction history with a temporal business model.

## 38. Paginating Large Histories

An endpoint returning every revision of an entity at once can cause:

- Heap pressure.
- N+1 queries when fetching relationships.
- Oversized JSON responses.
- High query latency.
- Difficulty enforcing tenant/authorization bounds.
- Timeouts and connection pool contention.

### 38.1. Paginating by Revision

For one entity's revision timeline:

~~~sql
SELECT REV, REVTYPE
FROM purchase_orders_AUD
WHERE id = :id
  AND REV < :beforeRevision
ORDER BY REV DESC
LIMIT 50;
~~~

PostgreSQL-style illustrative SQL. When `REV` is unique within an entity's timeline, keyset pagination by REV works well to read older revisions without deep OFFSETs.

### 38.2. Separating Metadata List and Snapshot Detail

Return:

~~~json
{
  "items": [
    { "revision": 41, "type": "MOD", "actor": "user-17" },
    { "revision": 27, "type": "MOD", "actor": "batch-2026" }
  ],
  "nextBeforeRevision": 27
}
~~~

Only when the client selects revision 27 do you call `AuditReader.find()` to load the detailed snapshot. This significantly reduces data-loading overhead.

### 38.3. Searching by Changed Field

If the product asks to "show only revisions that changed price", modified flags can outperform comparing two snapshots on every revision. Enable flags only for fields that need querying; test query results/indexes/storage.

## 39. Operating Backups, Replication, and Disaster Recovery

Audit tables often outgrow live tables within a few years. Decisions:

- Full or incremental backups?
- Are `REVINFO` and `*_AUD` restored synchronously?
- Do audit tables share the same replication policy as live tables?
- Are legal holds/retention different from live data?
- How long does rebuilding indexes take?
- Can recovery hit a tight enough RPO?

### 39.1. Do Not Restore Audit and Live to Incompatible Points in Time

If live tables are restored to time T yet audit tables to T+2 hours, `AuditReader` may show revisions lacking matching live states, or miss history for a period. Plan disaster recovery for **the related schema group together**.

### 39.2. Validity Write Amplification Affects Replicas

Adding UPDATEs to prior audit rows increases WAL/redo and replication traffic. With many DB replicas or heavy writes, measure this cost component.

### 39.3. Backup Size Is Also Storage Cost

Beyond primary disk space, audit indexes, full/incremental backups, offsite copies, restore durations, and cold storage all drive total cost of ownership.

## 40. Strategy Selection Matrix

| Situation | Option to Evaluate First | Why |
| --- | --- | --- |
| Write-heavy audit, rare as-of reads | Default | Avoids extra work updating prior audit rows |
| History mostly by single ID | Default or Validity | Index ID+REV may suffice; benchmark |
| Frequent as-of queries across large batches of entities | Validity | Range predicates can cut subquery cost |
| Need retention partitioning based on end-of-validity | Validity + REVEND_TSTMP | Has end-time metadata; requires real partition design |
| Tables with hot entities updated constantly | Benchmark carefully | Validity adds UPDATEs/row locks/WAL |
| Many audited LOB fields | Trim audit scope/split data | Strategy alone does not remove full snapshot overhead |
| Frequent "which field changed?" queries | Selective modified flags | Avoids read-time snapshot diffs, widens rows |
| Need legal immutable logs | Not Envers alone | Tamper protection/retention/provenance needed |
| Multiple non-Hibernate SQL writers | DB-level audit/CDC or unified write policy | Envers does not automatically see direct SQL |
| Multi-year historical reports on huge datasets | Reporting snapshots/warehouse | Online AuditReader can be too expensive |
| System planning ORM/DB migration | Consider portability | Envers/validity is a Hibernate extension |
| Multi-year Default history already exists | Tested migration or separate reporting path | Changing config does not backfill REVEND |

**Final choices must rest on read/write mix, representative data, retention policies, and DB capabilities**, not merely column count.

## 41. Production Envers Design Checklist

- [ ] Identify which entities and fields truly need auditing.
- [ ] Distinguish state history from domain events/business valid time.
- [ ] Choose Default or Validity based on measured workload.
- [ ] Understand `REV` and `REVEND` are revision numbers, not commit timestamps.
- [ ] If using Validity, account for extra prior-row UPDATEs and WAL/index costs.
- [ ] If enabling `REVEND_TSTMP`, design retention/partitioning per DB capabilities.
- [ ] Never mistake modified flags for turning snapshots into a delta log.
- [ ] Assess costs of LOBs, collections, link tables, and hot entities.
- [ ] Do not audit secrets or unnecessary sensitive fields.
- [ ] Ensure ID/revision queries have appropriate indexes.
- [ ] Benchmark both single-ID as-of and multi-entity as-of queries.
- [ ] Measure write latency, WAL/redo, and table/index sizes.
- [ ] Paginate revision timelines.
- [ ] Establish actor/source/correlation policies in revision metadata.
- [ ] Enforce tenant/authorization controls on `AuditReader` APIs.
- [ ] Check bulk HQL/native SQL writers since they can bypass Envers.
- [ ] Test creation, update, delete, rollback, and associations.
- [ ] Never delete old audit rows ignoring baselines/end intervals.
- [ ] Define retention, archive, legal hold, and privacy policies.
- [ ] Plan schema/strategy migrations, backfills, and rollbacks.
- [ ] Back up/restore `REVINFO` and audit tables consistently.
- [ ] If anti-tampering is required, implement independent protections.
- [ ] Restrict history data access at least as tightly as live data.

## 42. Practice Exercises

### Exercise 1 — Revision Snapshot

Order has revisions 12 (ADD, DRAFT), 19 (MOD, PAID), 27 (MOD, PAID amount=120), 41 (MOD, COMPLETED), 58 (DEL). What is the state at revision 35? Does it still exist at revision 59?

### Exercise 2 — Default Query

Write illustrative SQL using `MAX(REV) <= :targetRevision` to fetch an entity's version at revision R. Why must `REVTYPE` be considered?

### Exercise 3 — Validity Intervals

Given rows `(REV=12,REVEND=19)`, `(19,27)`, `(27,41)`, `(41,58)`, which row is effective at R=27? At R=41?

### Exercise 4 — Validity Write Cost

When updating an entity from revision 27 to 41, which audit SQL operations do Default and Validity require? Why can Validity consume more WAL and locks?

### Exercise 5 — `REVEND_TSTMP` Source

How do `REVEND` and `REVEND_TSTMP` differ? Why is this timestamp useful for retention/partitioning yet not equal to commit timestamp?

### Exercise 6 — Modified Flags

An entity has 40 audited fields and enables modified flags on all of them. Do audit rows become delta logs storing only changed fields? Analyze the storage vs. query trade-off.

### Exercise 7 — Sizing

A system has 10 million entities, each averaging 8 additional revisions, average audit row 400 bytes. Estimate row count and raw data size before indexes. Which cost components are still missing?

### Exercise 8 — Hot Counter

`Product.viewCount` changes 50,000 times/day without needing per-increment traceability. What should be done to cut audit churn? Does switching to Validity solve it?

### Exercise 9 — Multi-Entity As-Of

A report needs the state of all Orders at revision 100,000. Why might Default be more expensive? When is Validity still insufficient?

### Exercise 10 — Indexes

Propose an index for querying a revision timeline by `id` and `REV`. For Validity, which candidate indexes should be tested for `REV <= R AND (REVEND > R OR REVEND IS NULL)`?

### Exercise 11 — Relationships

Order has 200 OrderLines with frequent line additions/removals. Why can't audit storage be estimated solely from Order update counts? Which audit tables must be measured?

### Exercise 12 — Non-Audited Target

An audited Order points to a non-audited Currency lookup. If `Currency.name` changes a year later, which currency name might the historical Order show? Why consider lookup immutability?

### Exercise 13 — Bulk HQL

A job uses HQL UPDATE to change 1 million Order statuses. Does Envers automatically create per-entity revisions? How should auditing be designed if history is mandatory?

### Exercise 14 — Cleanup

An audit table has an Order row started in 2020 and unchanged until 2026. Why can deleting all rows with REV timestamps before 2023 break an as-of query for 2025?

### Exercise 15 — Default→Validity Migration

List the steps to switch strategy for a 100-million-row audit database. What does `LEAD(REV) OVER (PARTITION BY id ORDER BY REV)` help backfill?

### Exercise 16 — Revision Actor

One transaction modifies 50 entities for a job. How does storing actor/jobId on the revision entity help? If the same transaction modifies entities across multiple tenants, how can a revision-level `tenantId` go wrong?

### Exercise 17 — Large Timeline Queries

An entity has 500,000 revisions. Design a paginated history endpoint instead of returning all snapshots. Why is keyset pagination by REV appropriate?

### Exercise 18 — Snapshot vs. Delta

When can a diff log save more space than Envers snapshots? What trade-off emerges when reconstructing state at an old revision?

### Exercise 19 — Privacy

An audited Customer has phone, address, and password hash. Which fields should be audited? Does Envers automatically stop DBAs from editing `*_AUD` tables or automatically fulfill right-to-erasure?

### Exercise 20 — Business Valid Time

A contract took effect on Jan 1 yet was only entered into the DB on Jan 10. Are REV/REVEND enough to model a contract effective Jan 1? Which other fields/models are needed?

### Exercise 21 — Benchmark

Design a benchmark comparing Default and Validity with: 1 ID having 1,000 revisions, 1 million IDs having 3 revisions, 50 concurrent writers, and an as-of list query. How should latency, buffer reads, WAL, and lock waits be measured?

### Exercise 22 — Outbox and Envers

Envers audited `Order.status=PAID`. Does that guarantee the "payment confirmed" email is sent strictly once? If not, what mechanism is needed?

### Exercise 23 — Schema Migration

Add field `taxAmount` to audited Order in a new release. Do older audit revisions hold accurate `taxAmount`? If the business needs historical tax reporting, how should this be handled?

### Exercise 24 — Choosing a Strategy for a Project

System A has 200,000 writes/hour and only 10 single-ID history reads/day. System B has 5,000 writes/hour and 20,000 as-of reports/day. Choose a starting strategy for each system and specify what benchmark result would make you reverse the decision.

### Answer Hints

- **Exercise 1:** Revision 27; after DEL at 58, state no longer exists afterward.
- **Exercise 2:** Select MAX REV not exceeding R, exclude DEL if the final version is deletion.
- **Exercise 3:** R=27 matches `[27,41)`; R=41 matches `[41,58)`.
- **Exercise 4:** Default inserts an audit row; Validity inserts a row and closes `REVEND` on the prior row.
- **Exercise 5:** REVEND is a revision number; REVEND_TSTMP is the timestamp tied to end revision, not automatically commit time.
- **Exercise 6:** No; snapshots still store audited fields, flags add columns.
- **Exercise 7:** Roughly 90 million rows if "8 additional revisions" after creation; ~36 GB raw, excluding indexes/WAL/relations/backups.
- **Exercise 8:** `@NotAudited` or split counters; Validity does not reduce snapshots and adds update overhead.
- **Exercise 9:** Default finds latest REV per entity; Validity uses ranges, yet querying lots of data remains expensive.
- **Exercise 10:** `(id, REV DESC)`; for Validity test indexes including `REVEND` and EXPLAIN.
- **Exercise 11:** Child/link audit tables, collection change revisions, and relations.
- **Exercise 12:** May display current target values depending on relation audit mode; need immutable lookups or audited targets.
- **Exercise 13:** Bulk DML generally bypasses Envers; need ORM-managed updates or a separate audit path.
- **Exercise 14:** Old row may be the baseline still needed for newer revisions.
- **Exercise 15:** Schema migration, LEAD to find next rev, backfill REVEND/timestamp, consistency tests/cutover.
- **Exercise 16:** Revision-level actor is handy for one transaction; tenant field cannot represent multiple tenants changed in one revision.
- **Exercise 17:** Paginate timeline by REV DESC with `beforeRevision` cursor; load snapshot details only on demand.
- **Exercise 18:** Deltas are small when few fields change; reconstructing old state needs replay/checkpoints and complex queries.
- **Exercise 19:** Avoid auditing secrets; PII retention requires policy; Envers is not tamper-proof.
- **Exercise 20:** No; need business `validFrom`/`validTo` or a bitemporal model.
- **Exercise 21:** Compare on identical datasets/DB indexes and measure write/read/IO/WAL/locks, not just API duration.
- **Exercise 22:** No; need outbox/idempotent delivery.
- **Exercise 23:** No real historical data exists automatically; backfill from trusted source or mark unknown.
- **Exercise 24:** Write-heavy/low-read starts with Default; read-heavy as-of tests Validity, yet benchmarks decide.

---

## Summary

**Envers stores entity history across revisions, yet how the effective version is determined heavily affects write cost, query latency, and storage.**

- **DefaultAuditStrategy** usually only appends an audit row per revision and locates historical versions via the latest revision not exceeding the queried point. It generally favors write-heavy workloads or single-ID timelines with matching indexes.
- **ValidityAuditStrategy** also stores `REVEND` (and optionally `REVEND_TSTMP`), expressing revision validity intervals to make certain as-of queries easier to optimize. In return, each new version typically closes the previous audit row, increasing write amplification and index maintenance.
- **Modified flags** tell which fields changed without turning audit snapshots into a delta log. **`@NotAudited`** and entity/relationship structure govern history growth rate.
- **Indexes, partitioning, and retention** matter as much as the audit strategy. Purging without baselines or migrating `REVEND` carelessly can break historical state reconstruction.
- **Envers does not automatically capture bulk/native SQL, guarantee tamper resistance, store business valid time, or replace event sourcing/outbox.** Thoroughly test write paths and enforce strict history access controls.

Selection rule: **measure write throughput, as-of query latency, storage/IO, and operational cost simultaneously on representative data; then pick the strategy fitting real history-retention needs rather than assuming one strategy always beats the other.**
