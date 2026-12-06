# Checking Data Scope Before Large Update or Delete Operations

An `UPDATE` or `DELETE` statement missing a `WHERE` clause can affect **an entire table**. Yet even more dangerous is a statement that **has a `WHERE` clause, runs cleanly, reports no errors, and still modifies more data than business rules allow**. In JPA-based systems, this risk is especially pronounced when using **JPQL bulk update/delete**, Criteria API mutations, or native SQL: these operations act at the row-set level without passing through individual entity lifecycles like `find()` followed by `remove()` or mutating managed object attributes.

Business example: a system only wants to move **cancelled orders of tenant A created before the retention cutoff** to archived status. The JPQL query:

```java
em.createQuery(
    "update PurchaseOrder o " +
    "set o.status = :archived " +
    "where o.status = :cancelled")
  .setParameter("archived", OrderStatus.ARCHIVED)
  .setParameter("cancelled", OrderStatus.CANCELLED)
  .executeUpdate();
```

may be syntactically valid yet **wrong in scope**: it checks neither tenant, cutoff time, orders under legal hold, nor other secondary business states. If the application holds millions of orders, the number of modified rows can be massive.

The safe approach is treating a bulk modification as a **verifiable plan**: define the target set, **preview via `SELECT`/`COUNT`**, evaluate direct and indirect impacts, enforce guard thresholds/predicates at execution time, manage transactions, and verify outcomes before committing.

**Lesson objectives:** build a pre-mutation scope-checking workflow in JPA; understand the difference between preview and execution; use JPQL/Criteria to count, sample, lock scope, and update/delete; identify race conditions, foreign-key cascades, triggers, soft deletes, stale persistence contexts, and optimistic locking; and design rollback, batching, approvals, and tests suitable for large datasets.

## 1. What Is "Data Scope"?

The *scope* of an update/delete operation is more than a row count:

- **Target:** which entity or table is directly targeted?
- **Business partition:** which tenant, organization, branch, account, or project?
- **Status:** only `CANCELLED` orders or also in-progress ones?
- **Time boundary:** created before which timestamp, in which timezone, and is the boundary inclusive?
- **Exclusions:** orders under *legal hold*, already invoiced, or still within retention?
- **Relationships:** are there child rows, join tables, or external off-DB data depending on the entity?
- **Scale:** how many root entities, how many rows in related tables, and what estimated index/log/lock volume?
- **Timing:** can data change between inspection and execution?
- **Operational impact:** how many rows might the query lock, how long will it take, and what features might it disrupt?

A complete scope definition must answer **"exactly who/what is allowed to change?"**, not merely "how many rows will change?".

### 1.1. Three Types of Scope to Distinguish

| Type | Example | Why It Must Be Checked |
|---|---|---|
| **Direct target** | 8,000 `purchase_orders` rows to delete | `executeUpdate()` generally reflects only the direct target of bulk DML |
| **Impact from DB constraints** | 75,000 `order_lines` deleted via FK `ON DELETE CASCADE` | Consequences are not necessarily included in the count JPQL reports |
| **Off-DB business impact** | Search index, object storage, event consumers, audit/retention | Database transactions do not automatically revert external side effects |

**A parent DELETE removing 8,000 orders can cause far more than 8,000 records to vanish from the database.** When planning, account for the full *dependency graph*, rather than relying on a single `COUNT` on the parent table.

## 2. Example Model: Multi-Tenant Purchase Orders

Suppose a SaaS application stores orders for multiple tenants within the same schema.

### 2.1. `PurchaseOrder` Entity

```java
package example.order;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(
    name = "purchase_orders",
    indexes = {
        @Index(
            name = "idx_orders_tenant_status_created",
            columnList = "tenant_id,status,created_at,id"
        )
    }
)
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false, length = 64)
    private String tenantId;

    @Column(name = "status", nullable = false, length = 30)
    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at")
    private Instant updatedAt;

    @Column(name = "legal_hold", nullable = false)
    private boolean legalHold;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public OrderStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public boolean isLegalHold() { return legalHold; }
}
```

Enum:

```java
package example.order;

public enum OrderStatus {
    DRAFT,
    PAID,
    SHIPPED,
    CANCELLED,
    ARCHIVED
}
```

Additional child entity example:

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku", nullable = false)
    private String sku;

    protected OrderLine() {}
}
```

Assume tables `invoices`, `refunds`, and `order_audit` also reference `purchase_orders`. Whether deleting orders **is allowed to lose these tables** is a separate business and legal decision, never to be inferred from foreign keys.

### 2.2. An Illustrative Dataset

| ID | tenant_id | status | created_at (UTC) | legal_hold |
|---:|---|---|---|---|
| 101 | TENANT_A | CANCELLED | 2025-01-01 | false |
| 102 | TENANT_A | CANCELLED | 2025-03-01 | true |
| 103 | TENANT_A | PAID | 2025-02-01 | false |
| 104 | TENANT_B | CANCELLED | 2025-01-01 | false |
| 105 | TENANT_A | CANCELLED | 2026-10-01 | false |
| 106 | TENANT_A | CANCELLED | 2025-01-15 | false |

Business requirement:

> Archive only orders of `TENANT_A` in `CANCELLED` status, created before `2026-01-01T00:00:00Z`, and **not under legal hold**.

In the example above, **IDs 101 and 106** are the two targets. ID 102 is excluded by `legal_hold`, ID 104 belongs to another tenant, and ID 105 is not old enough.

This illustrates why `status = CANCELLED` alone is **insufficient**.

## 3. Bulk Mutations in JPA Behave Differently from Entity Lifecycles

JPA offers two ways to modify data with very different semantics.

### 3.1. Modifying a Managed Entity

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

// Assume the domain provides an appropriate method:
order.markArchived(now);
// Dirty checking writes changes at flush/commit.
```

When operating via a managed entity:

- The provider tracks state in the persistence context.
- `@PreUpdate`, `@PostUpdate`, and lifecycle callbacks can apply per the JPA contract.
- `@Version` can participate in optimistic locking.
- Domain methods can enforce invariants.
- Applicable relationship cascades run according to their lifecycle.

### 3.2. JPQL Bulk UPDATE

```java
int affected = em.createQuery(
        "update PurchaseOrder o " +
        "set o.status = :archived " +
        "where o.tenantId = :tenantId " +
        "and o.status = :cancelled")
    .setParameter("archived", OrderStatus.ARCHIVED)
    .setParameter("tenantId", "TENANT_A")
    .setParameter("cancelled", OrderStatus.CANCELLED)
    .executeUpdate();
```

Bulk JPQL executes at the **target entity set level** via database update statement(s), **without iterating through each managed entity to call setters/domain methods**.

### 3.3. JPQL Bulk DELETE

```java
int affected = em.createQuery(
        "delete from PurchaseOrder o " +
        "where o.tenantId = :tenantId " +
        "and o.status = :status " +
        "and o.createdAt < :cutoff")
    .setParameter("tenantId", "TENANT_A")
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

This is not completely equivalent to:

```java
for (PurchaseOrder order : orders) {
    em.remove(order);
}
```

Bulk mutations generally:

- **Do not trigger lifecycle callbacks** such as `@PreUpdate`/`@PreRemove` for each affected entity.
- **Do not execute JPA cascade REMOVE/`orphanRemoval`** per element like entity-lifecycle operations.
- **Do not automatically synchronize already-loaded managed instances** in the persistence context.
- **Do not automatically apply per-entity `@Version` optimistic locking** like normal managed-entity updates.
- Still trigger **database foreign keys, triggers, constraints, and locks**, because SQL executes in the DB.

Therefore, pre-mutation checks for bulk mutations must be broader than checking a Java loop.

### 3.4. Bulk Mutation APIs Require a Transaction

`executeUpdate()` is a data-modifying operation requiring an appropriate transaction. With a resource-local `EntityManager`:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();
try {
    int affected = query.executeUpdate();
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

This snippet illustrates a transaction boundary; in Spring or Jakarta EE/JTA, the service/container typically manages transactions—do not call `em.getTransaction()` directly on a container-managed `EntityManager`.

## 4. The "Preview First, Mutate Second" Workflow

A safe workflow should look like this:

```mermaid
flowchart TD
    A["Bulk UPDATE/DELETE Request"]
    B["Normalize scope\nTenant + status + cutoff + exclusions"]
    C["Check permissions, retention, business constraints"]
    D["SELECT COUNT + sample IDs + distribution"]
    E["Inspect dependencies\nFK cascades, triggers, audits"]
    F["Check EXPLAIN / estimate locks, indexes, runtime"]
    G{"Valid within thresholds?"}
    X["Reject / adjust scope / request approval"]
    H["Execute transaction\nwith protective predicates"]
    I["executeUpdate()"]
    J{"Row count & invariants valid?"}
    K["COMMIT"]
    R["ROLLBACK + alert"]
    L["Post-commit verification + audit/metrics"]

    A --> B --> C --> D --> E --> F --> G
    G -->|"No"| X
    G -->|"Yes"| H --> I --> J
    J -->|"Yes"| K --> L
    J -->|"No"| R
```

A preview **is not a guarantee that data will stand still**. While an operator inspects counts, other transactions can insert, modify, or delete records. Hence:

1. Preview helps **understand and approve** intent.
2. Predicates inside the mutation statement are the **direct execution guardrail**.
3. Transactions, locking/isolation, and checking `affected` govern behavior when data changes.
4. Post-commit verification and auditing detect actual effects.

Never replace steps 2 and 3 solely with a confirmation dialog displaying "10,000 orders will be modified".

## 5. Write the `WHERE` Clause Before Writing `UPDATE` or `DELETE`

For the sample data, the standard condition:

```sql
WHERE tenant_id = :tenant_id
  AND status = :cancelled
  AND created_at < :cutoff
  AND legal_hold = FALSE
```

Role of each predicate:

| Condition | What Does It Protect? |
|---|---|
| `tenant_id = :tenant_id` | Prevents affecting other tenants |
| `status = :cancelled` | Prevents touching `PAID`/`SHIPPED` |
| `created_at < :cutoff` | Retains records not old enough |
| `legal_hold = FALSE` | Prevents affecting records under hold |

### 5.1. Use Parameterization

Good:

```java
"where o.tenantId = :tenantId " +
"and o.createdAt < :cutoff"
```

and:

```java
query.setParameter("tenantId", tenantId);
query.setParameter("cutoff", cutoff);
```

Do not concatenate request input directly:

```java
String jpql = "delete from PurchaseOrder o " +
              "where o.tenantId = '" + tenantFromHttp + "'";
```

Named parameters reduce injection and escaping bugs while allowing preview and execution to use the exact same explicit input set.

### 5.2. Control Time and Timezones

Example:

```java
Instant cutoff =
    Instant.parse("2026-01-01T00:00:00Z");
```

`Instant` represents an absolute point in time. If retention is defined as "before the start of the local day", convert properly from the business timezone to `Instant` before querying.

For example, "before Jan 1" and "through the end of Jan 1" are not the same condition:

```sql
created_at < :startOfJan1
```

versus:

```sql
created_at < :startOfJan2
```

Using **half-open bounds** is usually clearer than `<= 23:59:59.999`, since timestamp precision can differ between Java and the DB.

### 5.3. Nulls and Three-Valued Logic

If `legalHold` is nullable in a legacy schema, the condition:

```sql
legal_hold = FALSE
```

does not automatically include rows with `NULL`. Clarify explicitly: does `NULL` mean "not held", "unknown", or corrupt data?

When unsure, **exclude them by default from destructive mutations** so unverified records are not deleted.

### 5.4. Do Not Take Tenant from Unauthenticated Input

`tenantId` must come from an authenticated/authorized context or a verified administrative operation with validated permissions and scope. Having `WHERE o.tenantId = :tenantId` provides no security if clients can freely supply someone else's tenant ID.

## 6. First Check Step: `COUNT` with the Same Predicates

Before bulk mutation:

```java
long candidateCount = em.createQuery(
        "select count(o) " +
        "from PurchaseOrder o " +
        "where o.tenantId = :tenantId " +
        "and o.status = :status " +
        "and o.createdAt < :cutoff " +
        "and o.legalHold = false",
        Long.class)
    .setParameter("tenantId", "TENANT_A")
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("cutoff", cutoff)
    .getSingleResult();
```

`COUNT` returns `Long`. If no records match, the result is normally `0L`, not a `NoResultException` for an ungrouped aggregate query.

### 6.1. How Does Pre-Counting Help?

- Detects **0-row** runs caused by bad inputs.
- Detects impacts far larger than anticipated.
- Enforces thresholds requiring approval.
- Estimates execution time and workload size.
- Supplies figures for operational reporting prior to modification.

### 6.2. Pre-Counting Does Not Guarantee Exactness at Execution Time

If a preview at 10:00 returns `2,000` rows and the mutation runs at 10:05, new eligible rows may appear in those 5 minutes. Even when `COUNT` and `UPDATE` are inside the same transaction, under isolation levels like `READ COMMITTED`, visible data between statements can still differ.

**`COUNT` is an observation; `WHERE` + transaction are the execution-time control mechanism.**

### 6.3. Watch Out for Duplicates in `COUNT` Over JOINs

Wrong when ignoring multiplicity:

```java
Long n = em.createQuery(
        "select count(o) " +
        "from PurchaseOrder o join o.lines l " +
        "where l.sku = :sku",
        Long.class)
    .setParameter("sku", "A-001")
    .getSingleResult();
```

If an order has two lines with the same SKU, the `JOIN` produces two rows. To count **distinct orders**:

```java
Long n = em.createQuery(
        "select count(distinct o.id) " +
        "from PurchaseOrder o join o.lines l " +
        "where l.sku = :sku",
        Long.class)
    .setParameter("sku", "A-001")
    .getSingleResult();
```

Do not compare a joined row count against the affected count of a root-entity `UPDATE`/`DELETE` without accounting for cardinality.

## 7. Second Check Step: Sampling IDs and Key Attributes

`COUNT` reveals scale, yet does not verify whether **specific orders** are actually eligible for modification.

Sampling query:

```java
List<PurchaseOrder> sample = em.createQuery(
        "select o from PurchaseOrder o " +
        "where o.tenantId = :tenantId " +
        "and o.status = :status " +
        "and o.createdAt < :cutoff " +
        "and o.legalHold = false " +
        "order by o.createdAt asc, o.id asc",
        PurchaseOrder.class)
    .setParameter("tenantId", "TENANT_A")
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("cutoff", cutoff)
    .setMaxResults(20)
    .getResultList();
```

This is a **deterministically ordered** sample: the 20 oldest records, with an ID tie-breaker.

### 7.1. DTO Projection Instead of Loading Entities

For inspection-only jobs:

```java
package example.order;

import java.time.Instant;

public record OrderCandidate(
    Long id,
    String tenantId,
    OrderStatus status,
    Instant createdAt
) {}
```

JPQL:

```java
List<OrderCandidate> sample = em.createQuery(
        "select new example.order.OrderCandidate(" +
        "o.id, o.tenantId, o.status, o.createdAt) " +
        "from PurchaseOrder o " +
        "where o.tenantId = :tenantId " +
        "and o.status = :status " +
        "and o.createdAt < :cutoff " +
        "and o.legalHold = false " +
        "order by o.createdAt, o.id",
        OrderCandidate.class)
    .setParameter("tenantId", "TENANT_A")
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("cutoff", cutoff)
    .setMaxResults(20)
    .getResultList();
```

DTOs avoid creating managed entities for each candidate and fetch only fields needed for review. The `select new` construct requires a matching constructor and fully qualified class name.

### 7.2. Looking Only at the First 20 Records Misses the Distribution

If the query matches 100,000 rows, the first 20 rows ordered by `createdAt` do not represent the full set. Also inspect:

- A tail sample by time or ID.
- Breakdown by status, tenant, and day/month.
- Minimum/maximum values of timestamp fields.
- Count of exclusions/held records.
- High-risk groups, such as orders with invoices.

### 7.3. Do Not Dump Sensitive Data into Preview Logs

Authorized previews can show IDs and a few business attributes. Never dump full addresses, payment details, or personal data into chat/logs/tickets just to "check if it looks right". Retain only necessary fields and apply log retention/redaction.

## 8. Third Check Step: Analyzing Distribution and Exclusions

A single total `COUNT` can hide faulty filtering in a small subgroup.

Example counting by status:

```java
List<Object[]> byStatus = em.createQuery(
        "select o.status, count(o) " +
        "from PurchaseOrder o " +
        "where o.tenantId = :tenantId " +
        "and o.createdAt < :cutoff " +
        "group by o.status",
        Object[].class)
    .setParameter("tenantId", "TENANT_A")
    .setParameter("cutoff", cutoff)
    .getResultList();
```

This statistic is **broader** than the target set, letting operators see how many `PAID`/`SHIPPED`/`CANCELLED` orders exist before the cutoff. It catches accidentally omitting `status` in the mutation. Because the query has `GROUP BY`, multiple groups may return; use `getResultList()`, not `getSingleResult()`.

### 8.1. Counting Records Excluded by Legal Hold

```java
Long heldCount = em.createQuery(
        "select count(o) from PurchaseOrder o " +
        "where o.tenantId = :tenantId " +
        "and o.status = :status " +
        "and o.createdAt < :cutoff " +
        "and o.legalHold = true",
        Long.class)
    .setParameter("tenantId", "TENANT_A")
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("cutoff", cutoff)
    .getSingleResult();
```

Operators can see: "2,000 eligible orders, 75 orders with the same status/time under legal hold". Exclusion metrics are often just as important as the candidate count.

### 8.2. Counting Related Child Rows

Suppose `OrderLine` has an `order` relation:

```java
Long lineCount = em.createQuery(
        "select count(l) from OrderLine l " +
        "where l.order.tenantId = :tenantId " +
        "and l.order.status = :status " +
        "and l.order.createdAt < :cutoff " +
        "and l.order.legalHold = false",
        Long.class)
    .setParameter("tenantId", "TENANT_A")
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("cutoff", cutoff)
    .getSingleResult();
```

If the job intends to **delete** orders and the `order_lines.order_id` foreign key has `ON DELETE CASCADE`, `lineCount` is a crucial estimate of indirect deletion volume.

However, this remains a point-in-time observation; actual counts can change due to concurrent writes or database triggers.

## 9. Pattern for Declaring Explicit Scope in Java

Do not let every service concatenate different predicates independently. Parameters can be standardized:

```java
package example.order;

import java.time.Instant;

public record ArchiveScope(
    String tenantId,
    OrderStatus sourceStatus,
    Instant createdBefore
) {
    public ArchiveScope {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Tenant is required");
        }
        if (sourceStatus == null || createdBefore == null) {
            throw new IllegalArgumentException(
                "Status and cutoff are required");
        }
        if (sourceStatus != OrderStatus.CANCELLED) {
            throw new IllegalArgumentException(
                "Only CANCELLED orders may be archived");
        }
    }
}
```

For a specific scope, `ArchiveScope` expresses **intent**. It does not by itself prove the user has permission for that tenant; authorization still belongs in the service.

### 9.1. A Shared `WHERE` Clause

To reduce the risk of preview and mutation having mismatched conditions, define a **static, developer-controlled** fragment:

```java
private static final String ARCHIVE_WHERE =
    " where o.tenantId = :tenantId " +
    "and o.status = :sourceStatus " +
    "and o.createdAt < :createdBefore " +
    "and o.legalHold = false";
```

Then:

```java
String countJpql =
    "select count(o) from PurchaseOrder o" + ARCHIVE_WHERE;

String updateJpql =
    "update PurchaseOrder o " +
    "set o.status = :archivedStatus" + ARCHIVE_WHERE;
```

**Concatenating an internal constant fragment is safe**, because no untrusted input enters the syntax. All data values pass through `setParameter`.

### 9.2. Identical Predicate Strings Do Not Mean Identical Data Snapshots

Even though `countJpql` and `updateJpql` share the exact same `WHERE` string, they remain **two separate database statements**. Concurrent transactions can alter the matching set. That is the difference between **predicate identity** and **row-set identity over time**.

### 9.3. When Using the Criteria API

Build `WHERE` from a method accepting `Root`/`CriteriaBuilder` and returning a new `Predicate`. **Do not reuse a single `Predicate` or `Root` instance from a `CriteriaQuery` inside another `CriteriaUpdate`/`CriteriaDelete`**; each query owns its own expression tree and root. Helpers only reuse **predicate-building logic**, not query-tree nodes.

## 10. What Is a Dry-Run, and What Is It Not?

A **dry-run** in bulk mutations is a mode that:

- Runs the necessary `SELECT`/`COUNT`/`EXPLAIN` queries.
- Returns a **preview plan**: scope, candidate count, sample IDs, exclusions, and relationship warnings.
- **Does not send SQL `UPDATE`/`DELETE`** mutating real data.
- Lets operators confirm the plan before execution.

Example response:

```json
{
  "mode": "PREVIEW",
  "operation": "ARCHIVE_CANCELLED_ORDERS",
  "scope": {
    "tenantId": "TENANT_A",
    "status": "CANCELLED",
    "createdBefore": "2026-01-01T00:00:00Z",
    "legalHold": false
  },
  "candidateCount": 2000,
  "sampleIds": [101, 106, 208, 311],
  "exclusionSummary": {
    "legalHoldCount": 75
  },
  "requiresApproval": true
}
```

This JSON illustrates plan data, not a mandatory JPA REST API.

### 10.1. Dry-Run Is Not "Run DELETE Then ROLLBACK"

Some teams try executing:

```sql
BEGIN;
DELETE FROM purchase_orders WHERE ...;
ROLLBACK;
```

In many databases, rollback reverts transactional data changes; yet **never treat this as a completely harmless dry-run**:

- The `DELETE` statement still locks rows and consumes heavy resources.
- Transaction log/undo and runtime overhead still occur.
- Database sequences or non-transactional side effects may not roll back as desired.
- Triggers/procedures may interact with external systems or non-transactional mechanisms.
- Under concurrent workloads, the test still causes contention.

To **preview scope**, use `SELECT`/`COUNT` instead of executing destructive SQL and hoping for rollback. When a real rehearsal is required, prefer an appropriate database snapshot or staging environment.

### 10.2. Distinguish Dry-Run from `EXPLAIN`

**Dry-run** is a non-mutating business mode. **`EXPLAIN`** is a database tool inspecting SQL execution plans. It is useful, yet does not replace `COUNT`, sampling, permission checks, or dependency reviews.

## 11. Critical Warning: Preview and Execution Can Drift

Suppose:

```text
10:00:00  Preview COUNT => 10,000 orders
10:00:10  Operator confirms
10:00:12  Another service creates 500 more eligible orders
10:00:13  UPDATE ... WHERE ... affects 10,500 orders
```

Previewing 10,000 did not prevent the mutation from touching 10,500.

Conversely:

```text
10:00:00  Preview COUNT => 10,000
10:00:12  3,000 orders transition to SHIPPED
10:00:13  UPDATE ... WHERE status=CANCELLED => 7,000
```

Because the mutation keeps `status=CANCELLED` in `WHERE`, it avoids updating orders whose status changed. That is why **business preconditions must live inside the SQL mutation itself**, not only in the preview step.

### 11.1. Three Types of Drift

| Drift | Example | Risk |
|---|---|---|
| **Added candidates** | New rows become eligible | Actual affected > preview |
| **Lost candidates** | Status changed, row deleted | Actual affected < preview |
| **Substituted ID set** | Some IDs leave scope, others enter scope; total count stays equal | Count matches yet **not the same target objects** |

The third point is especially important: **`affected == previewCount` does not prove only the approved IDs were touched**.

### 11.2. Progressive Levels of Control

1. **Complete protective predicates**: tenant/status/cutoff/flags right inside `UPDATE`/`DELETE`.
2. **Re-count immediately before execution**: shrinks the drift window, though does not eliminate races completely.
3. **Cap maximum impact and check `affected` inside the transaction**: roll back if thresholds are exceeded.
4. **Snapshot approved ID list**: mutation may touch only those IDs, viable when the list size fits.
5. **Locking/isolation/workflow state**: used when stronger concurrency control is needed.
6. **Approval tied to ID manifest/hash**: reduces risk of mutating the wrong set, though still requires DB verification at execution time.

No single tactic fits every data scale and concurrency requirement.

## 12. Checking Safety Thresholds Before and After `executeUpdate()`

A straightforward policy:

- Reject `0` rows if the operation requires existing data.
- If expecting more than 50,000 rows, require higher approval or batching.
- If actual rows **exceed an absolute ceiling**, roll back.
- If actual rows **deviate from planned rows** beyond approved tolerance, roll back and alert.

Example:

```java
public record BulkGuard(
    long minRows,
    long maxRows,
    long expectedRows
) {
    public BulkGuard {
        if (minRows < 0 || maxRows < minRows
                || expectedRows < 0) {
            throw new IllegalArgumentException(
                "Invalid guard bounds");
        }
    }
}
```

Before execution:

```java
if (previewCount < guard.minRows()
        || previewCount > guard.maxRows()) {
    throw new IllegalStateException(
        "Preview outside approved range");
}
```

After execution (but **before COMMIT**):

```java
int affected = query.executeUpdate();

if (affected < guard.minRows()
        || affected > guard.maxRows()) {
    throw new IllegalStateException(
        "Unexpected mutation scope: " + affected);
}
```

In a framework-managed transaction, throwing a runtime exception out of the transaction boundary typically causes Spring to roll back under default policy. If code catches and **swallows the error and commits**, the guard becomes meaningless.

### 12.1. Do Not Check Thresholds Only Before `UPDATE`

Pre-execution `COUNT` might equal 10,000, while actual mutation hits 10,500 due to drift. Always check `affected` while the transaction can still roll back.

### 12.2. Do Not Apply Row-Count Thresholds Without Business Context

For a periodic archive job, `affected = 0` may be completely valid. For a data-fix job targeting exactly 13 IDs from an incident ticket, `affected != 13` may be a signal to abort. Guards must match the **operation type** and risk appetite rather than applying one rigid threshold to all batches.

### 12.3. Affected Count Alone Cannot Capture Indirect Impact

`executeUpdate()` of a JPA bulk mutation reflects the number of entity instances/rows per the bulk operation contract, **not the sum of all rows deleted by foreign key cascades, triggers, or other database logic**. Indirect impacts must be assessed in a dedicated review step.

## 13. Spring Service Example Executing Bulk UPDATE with Guards

A design using Spring `@Transactional`. The snippet below highlights the critical sequence; real validation and authorization should be added at the service boundary.

```java
package example.order;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Instant;

@Service
public class OrderArchiveService {

    @PersistenceContext
    private EntityManager em;

    private static final String WHERE =
        " where o.tenantId = :tenantId " +
        "and o.status = :oldStatus " +
        "and o.createdAt < :cutoff " +
        "and o.legalHold = false";

    @Transactional
    public int archiveApproved(
            ArchiveScope scope,
            long approvedExpected,
            long maximumRows,
            Instant now) {

        if (maximumRows < 1
                || approvedExpected < 1
                || approvedExpected > maximumRows) {
            throw new IllegalArgumentException(
                "Invalid approval limits");
        }

        // If relevant pending managed changes exist beforehand:
        em.flush();

        long count = em.createQuery(
                "select count(o) from PurchaseOrder o" + WHERE,
                Long.class)
            .setParameter("tenantId", scope.tenantId())
            .setParameter("oldStatus", scope.sourceStatus())
            .setParameter("cutoff", scope.createdBefore())
            .getSingleResult();

        if (count != approvedExpected || count > maximumRows) {
            throw new IllegalStateException(
                "Scope changed before mutation: " + count);
        }

        int affected = em.createQuery(
                "update PurchaseOrder o " +
                "set o.status = :newStatus, " +
                "o.updatedAt = :now" + WHERE)
            .setParameter("newStatus", OrderStatus.ARCHIVED)
            .setParameter("now", now)
            .setParameter("tenantId", scope.tenantId())
            .setParameter("oldStatus", scope.sourceStatus())
            .setParameter("cutoff", scope.createdBefore())
            .executeUpdate();

        if (affected != approvedExpected
                || affected > maximumRows) {
            // Runtime exception -> Spring transaction rollback
            // when exiting transactional method per policy.
            throw new IllegalStateException(
                "Unexpected affected rows: " + affected);
        }

        // Bulk JPQL bypasses the managed entity state.
        em.clear();
        return affected;
    }
}
```

### 13.1. Conditions for This Example to Be Safe

**Do not treat the code above as a complete production approval system.** It assumes:

- `ArchiveScope` comes from an authenticated/approved request.
- `approvedExpected` and `maximumRows` come from a **trusted approval record**, never freely populated by clients.
- The method is invoked **through the Spring transaction proxy**, not via self-invocation `this.archiveApproved()` which can bypass `@Transactional`.
- The transaction manager actually governs the injected `EntityManager`.
- No business rule depends on automatic per-entity `@PreUpdate`/`@Version` during the bulk update.
- Other managed edits have been flushed, or the transaction uses an isolated persistence context before `clear()`.
- An appropriate drift-handling strategy was chosen. Comparing `COUNT` and `affected` **does not guarantee IDs were not substituted**.

### 13.2. Why Call `em.flush()` Before Bulk?

If a transaction made managed entity edits before bulk, unflushed data may affect the scope. `em.flush()` synchronizes pending edits under transactional semantics before `SELECT`/`UPDATE`; it **does not commit**.

Never call `clear()` while unflushed managed changes remain that you do not want to lose; `clear()` detaches all entities from the persistence context.

### 13.3. Why Call `em.clear()` After Bulk?

Previously managed entities may still hold `status=CANCELLED` even though the database updated to `ARCHIVED`. `clear()` detaches the entire context to avoid continuing to use stale managed state.

If unrelated managed entities must be kept or a complex workflow continues, **use a dedicated persistence context/transaction for the bulk mutation** or consider targeted refresh/eviction rather than mechanically clearing the entire context.

### 13.4. Need to Verify Before Commit?

If the application must check a DB invariant post-mutation, run a `SELECT` inside the same transaction after `executeUpdate()` before returning. Remember the persistence context may be stale; call `clear()` before re-querying or use an appropriate DB read approach. Checking `affected` and postconditions does not replace inspecting DB constraints and triggers.

## 14. Atomicity of a Bulk Statement and Transaction

A bulk mutation usually translates to one or more provider-generated database statements. Inside a transaction:

```text
BEGIN
  SELECT COUNT(...)
  UPDATE ... WHERE ...
  CHECK affected + postconditions
  COMMIT / ROLLBACK
```

If a guard detects `affected` exceeding a threshold, the application can roll back the transaction, preventing transactional data changes from being persisted.

However, "rollback" does not mean:

- Zero row locks, log generation, or IO occurred.
- Emails, HTTP calls, or broker publishes triggered by triggers or application code automatically rolled back.
- A migration/DDL or DB-specific autonomous transaction necessarily shares the same rollback boundary.

Do not send external off-transaction side effects while attempting a bulk mutation if the outcome might roll back. For post-commit events, use a **transactional outbox** or equivalent workflow.

### 14.1. Overly Large Transactions Also Carry Risks

A transaction deleting 3 million rows can:

- Hold locks for a long time.
- Generate massive WAL/redo/undo logs.
- Cause replication lag.
- Impact database cleanup/vacuum/GC.
- Block other user transactions.
- Increase the likelihood of deadlocks or timeouts.

A guard blocking "too many" deletes is insufficient if the transaction already consumed massive resources before the guard reads `affected`. Hence preview, `EXPLAIN`, batching, or maintenance windows should be planned **before execution**.

## 15. Race Conditions Between Inspection and Modification

This is a form of *time-of-check to time-of-use* (TOCTOU):

```mermaid
sequenceDiagram
    participant A as Bulk Job
    participant D as Database
    participant B as Other Service

    A->>D: SELECT COUNT WHERE status=CANCELLED
    D-->>A: 1000
    B->>D: INSERT/UPDATE 200 more matching rows
    D-->>B: COMMIT
    A->>D: UPDATE WHERE status=CANCELLED
    D-->>A: affected=1200
    A->>D: ROLLBACK due to scope overflow
```

In this example, the transaction guard rolls back when the count mismatches. Yet if the job approved "only 1,000 specific IDs" and between steps some IDs swapped in and out, `affected=1000` does not prove the ID set remained unchanged.

### 15.1. Option A — Put Protective Predicates Directly Inside the Mutation

```java
"update PurchaseOrder o " +
"set o.status = :newStatus " +
"where o.tenantId = :tenantId " +
"and o.status = :expectedStatus " +
"and o.createdAt < :cutoff " +
"and o.legalHold = false"
```

This is the minimum baseline for bulk mutations: do not update a row if it no longer satisfies business conditions when the statement executes.

### 15.2. Option B — Mutate Only Approved IDs

When scope is bounded:

```java
List<Long> approvedIds = List.of(101L, 106L, 208L);

int affected = em.createQuery(
        "update PurchaseOrder o " +
        "set o.status = :archived " +
        "where o.id in :approvedIds " +
        "and o.tenantId = :tenantId " +
        "and o.status = :cancelled " +
        "and o.legalHold = false")
    .setParameter("archived", OrderStatus.ARCHIVED)
    .setParameter("approvedIds", approvedIds)
    .setParameter("tenantId", "TENANT_A")
    .setParameter("cancelled", OrderStatus.CANCELLED)
    .executeUpdate();
```

This restricts **which targets can be updated** to an ID manifest while still preserving current invariant predicates.

However:

- `IN` lists have parameter/size limits depending on the database.
- Large ID sets should be batched or placed into a managed staging table.
- Approval must bind to the exact tenant/operation/cutoff to prevent out-of-scope reuse.
- An ID deleted or changing status can make `affected` smaller than the ID list.
- If a row with the same ID could have its business meaning altered in other ways, ID alone may not suffice; require versioning or an immutable identity policy.

### 15.3. Option C — Lock Rows Before Updating

JPA provides:

```java
List<PurchaseOrder> selected = em.createQuery(
        "select o from PurchaseOrder o " +
        "where o.tenantId = :tenantId " +
        "and o.status = :status " +
        "and o.createdAt < :cutoff " +
        "and o.legalHold = false",
        PurchaseOrder.class)
    .setParameter("tenantId", "TENANT_A")
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("cutoff", cutoff)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .getResultList();
```

Locking selected rows reduces the risk of **them being modified or deleted** by another transaction before mutation.

However, it:

- Can acquire very many locks when candidate counts are large.
- Does not by default block newly appearing **phantom rows** across every DB and isolation level.
- Does not replace row-level authorization/invariants.
- May be unsuitable for operations over hundreds of thousands of rows.
- Requires an active transaction and DB/provider support for that lock mode.

Do not use pessimistic locking as a "free trick to make `COUNT` exact".

### 15.4. Option D — Stronger Transaction Isolation

`REPEATABLE READ` or `SERIALIZABLE` can provide stronger consistency guarantees depending on the DB. Exact mechanics vary:

- Snapshot transactions stabilize reads, yet do not by default prevent all new concurrent writers.
- Serializable isolation detects conflicts and requires retries.
- Scanning/locking large sets under strong isolation can increase contention.

**Never claim "wrapping `COUNT` and `DELETE` in one transaction is completely race-free"** without specifying the DB, isolation level, and row-selection method.

## 16. How Are `@Version` and Optimistic Locking Affected?

Entity:

```java
@Version
private long version;
```

When updating a managed entity, the provider normally uses `version`:

```sql
UPDATE purchase_orders
SET status = ?, version = ?
WHERE id = ? AND version = ?;
```

This detects when state was modified by another transaction.

**Bulk JPQL `UPDATE`/`DELETE` does not automatically check and increment `@Version` per entity under normal semantics.** Hence the query:

```java
em.createQuery(
    "update PurchaseOrder o " +
    "set o.status = :archived " +
    "where o.status = :cancelled")
  .executeUpdate();
```

does not automatically detect that specific orders had their version modified by another transaction the way a loop of entity updates does.

### 16.1. Version Predicates Can Be Added for Single-ID Updates

```java
int updated = em.createQuery(
        "update PurchaseOrder o " +
        "set o.status = :archived, " +
        "o.version = o.version + 1 " +
        "where o.id = :id " +
        "and o.version = :expectedVersion " +
        "and o.status = :cancelled")
    .setParameter("archived", OrderStatus.ARCHIVED)
    .setParameter("id", orderId)
    .setParameter("expectedVersion", expectedVersion)
    .setParameter("cancelled", OrderStatus.CANCELLED)
    .executeUpdate();

if (updated != 1) {
    throw new IllegalStateException(
        "Order changed or no longer eligible");
}
```

This pattern shows an **explicit version predicate** with a numeric version. Ensure the mapping/version type and provider support the expression. For many IDs with distinct versions, passing `(id, expectedVersion)` pairs is much more complex; you may need a staging table or per-entity processing when optimistic locking is essential.

### 16.2. Incrementing Version Alone Does Not Provide Full Optimistic Locking

If a bulk update only runs:

```java
set o.version = o.version + 1
```

without checking expected version per row, it may help other managed-entity transactions detect a stale version later, yet **does not prevent the bulk job from overwriting prior changes on any row**. Distinguish:

- **Version bump**: updating the version value.
- **Version predicate**: updating only when version equals the expected value.
- **Business predicate**: updating only when status/tenant/cutoff remains valid.

All three serve different goals.

### 16.3. Callbacks and Auditing

Per-entity `@PreUpdate`/`@PreRemove` do not run along the normal lifecycle path for bulk DML. If a project relies on listeners to populate `updatedAt` or write audits, bulk queries must handle equivalent effects **deliberately**.

The service example above explicitly sets `o.updatedAt = :now`. If complex per-entity audit rules exist, a single bulk statement may no longer be suitable.

## 17. Persistence Context After Bulk Mutation

Example:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 101L);
// order.getStatus() == CANCELLED

em.createQuery(
        "update PurchaseOrder o " +
        "set o.status = :archived where o.id = :id")
    .setParameter("archived", OrderStatus.ARCHIVED)
    .setParameter("id", 101L)
    .executeUpdate();

// order may still return CANCELLED in the persistence context.
System.out.println(order.getStatus());
```

Bulk JPQL modifies database rows without going through setters/domain methods on the managed `order` object. The provider does not force Java instances to reflect the new SQL automatically.

### 17.1. When to Call `flush()` and `clear()`?

A common pattern:

```java
em.flush(); // Synchronize necessary pending managed changes.

int affected = bulkQuery.executeUpdate();

em.clear(); // Detach managed entities that may be stale.
```

**Do not apply this mechanically**:

- `flush()` may emit other pending SQL changes; understand the transaction scope.
- `clear()` detaches **the whole context**; objects referenced downstream become detached.
- If unflushed changes exist before `clear()`, they may no longer be tracked by the persistence context.
- `clear()` does not evict provider second-level caches or external application caches.
- With caching providers, native SQL, triggers, or DB cascades, design dedicated invalidation when appropriate.

A service performing only bulk mutations in its own transaction/context is easier to manage when no other entities need to stay managed.

### 17.2. Re-Reading After Mutation

If you need to be sure an ID moved to `ARCHIVED`, after bulk:

```java
em.clear();
PurchaseOrder refreshed =
    em.find(PurchaseOrder.class, 101L);
```

This re-reads in a context free of the old managed instance. Still, it runs under the active transaction and isolation level; visibility and results must be interpreted per DB semantics.

## 18. Deleting a Parent Can Cascade to Children: Counting Total Impact

Suppose the database has:

```sql
ALTER TABLE order_lines
ADD CONSTRAINT fk_order_lines_order
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE;
```

On a DB supporting this FK action, a statement:

```sql
DELETE FROM purchase_orders
WHERE tenant_id = 'TENANT_A'
  AND status = 'CANCELLED'
  AND created_at < TIMESTAMP '2026-01-01 00:00:00'
  AND legal_hold = FALSE;
```

can delete **root orders** along with **every referencing `order_lines` row**. If `order_lines` has a `line_adjustments` table with another cascade, the deletion chain continues across multiple levels.

### 18.1. `CascadeType.REMOVE` Does Not Run on JPQL Bulk DELETE

Java mapping:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines;
```

does not mean JPQL:

```java
em.createQuery(
    "delete from PurchaseOrder o where o.status = :cancelled")
  .setParameter("cancelled", OrderStatus.CANCELLED)
  .executeUpdate();
```

will iterate over each `OrderLine` and run JPA lifecycle cascading. If the database **lacks** an `ON DELETE CASCADE` FK and lines still reference the parent, bulk DELETE may fail due to referential integrity.

### 18.2. Differences from Database `ON DELETE CASCADE`

| Characteristic | JPA Cascade REMOVE | Database FK `ON DELETE CASCADE` |
|---|---|---|
| Triggered by `em.remove(parent)` per mapping | Yes | Possibly, if parent row is actually DB-deleted |
| Triggered by JPQL bulk DELETE | Does not propagate lifecycle | Possibly, because DB executes parent DELETE |
| `@PreRemove` on child | Per JPA entity lifecycle | Not invoked by the DB |
| `executeUpdate()` row count includes child rows? | Do not rely on it | Do not rely on it |
| Can leave managed children stale? | Provider handles cascaded lifecycle | Clear risk when DB deletes outside JPA |

### 18.3. Count Dependent Relationships Before Deleting

Determine:

- Number of `OrderLine`s belonging to candidate orders.
- Number of invoice/refund/audit rows referencing candidate orders.
- Which FKs are `RESTRICT` or `NO ACTION`, and which are `CASCADE`.
- Which triggers delete or modify other tables.
- Which data must be kept for retention.
- Whether external apps/services depend on these records.

Without inspecting the actual schema, a `count(o)` query **is insufficient** to decide it is safe to delete the root.

## 19. Soft Delete: An UPDATE Operation with Different Scope from Physical DELETE

Some systems preserve history by marking:

```java
@Column(name = "deleted_at")
private Instant deletedAt;
```

and running bulk:

```java
int affected = em.createQuery(
        "update PurchaseOrder o " +
        "set o.deletedAt = :now " +
        "where o.tenantId = :tenantId " +
        "and o.status = :cancelled " +
        "and o.createdAt < :cutoff " +
        "and o.deletedAt is null " +
        "and o.legalHold = false")
    .setParameter("now", now)
    .setParameter("tenantId", tenantId)
    .setParameter("cancelled", OrderStatus.CANCELLED)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

The `deletedAt is null` predicate helps make the mutation tend toward **idempotency**: re-running does not touch already-marked rows. Overall idempotency still depends on side effects/audits and other conditions.

### 19.1. Soft Delete Does Not Trigger DB `ON DELETE CASCADE`

`ON DELETE CASCADE` fires when the database executes a `DELETE` on the referenced row. Updating `deleted_at` is an `UPDATE`; child rows are not automatically deleted by FK `ON DELETE CASCADE`.

If there is a requirement to hide children when a parent is soft-deleted, child queries/filters or child soft-delete workflows must be designed separately.

### 19.2. Soft Delete Also Needs Scope Review

Soft delete is generally easier to reverse than physical delete, yet can still:

- Make data vanish from UI/queries.
- Skew financial reports or inventory calculations.
- Bypass JPA callbacks in bulk UPDATE.
- Leave managed entities stale.
- Affect unique constraints or partial indexes in the database.

Never treat soft delete as a harmless operation simply because rows remain in the DB.

## 20. Native SQL and Criteria API Mutations

Besides JPQL, JPA supports **`CriteriaUpdate`** and **`CriteriaDelete`**, while database-specific logic can use native SQL.

### 20.1. `CriteriaUpdate`

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> order =
    update.from(PurchaseOrder.class);

update
    .set("status", OrderStatus.ARCHIVED)
    .where(cb.and(
        cb.equal(order.get("tenantId"), tenantId),
        cb.equal(order.get("status"), OrderStatus.CANCELLED),
        cb.lessThan(order.get("createdAt"), cutoff),
        cb.isFalse(order.get("legalHold"))
    ));

int affected = em.createQuery(update).executeUpdate();
```

This example uses the string-attribute overload to be self-contained; if the project has a generated JPA static metamodel, typed attributes like `PurchaseOrder_.status` and `PurchaseOrder_.tenantId` can be used.

**Warning:** `CriteriaUpdate` is also a bulk mutation. It does not automatically traverse entity lifecycle/`@Version` just because it uses the Criteria API.

### 20.2. `CriteriaDelete`

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> order =
    delete.from(PurchaseOrder.class);

delete.where(cb.and(
    cb.equal(order.get("tenantId"), tenantId),
    cb.equal(order.get("status"), OrderStatus.CANCELLED),
    cb.lessThan(order.get("createdAt"), cutoff),
    cb.isFalse(order.get("legalHold"))
));

int affected = em.createQuery(delete).executeUpdate();
```

`CriteriaDelete` does not mean `em.remove` runs per row. **It is a bulk delete.**

### 20.3. Limitations of Modifying Queries

JPQL/Criteria bulk mutations have limits compared to `SELECT`:

- JPQL bulk `UPDATE`/`DELETE` applies to a single root target entity per statement.
- You cannot arbitrarily write `JOIN` syntax in `UPDATE`/`DELETE` like in `SELECT`; some conditions can be expressed with subqueries depending on JPQL version/provider.
- `CriteriaUpdate`/`CriteriaDelete` do not support multiple roots/joins like ordinary `SELECT`s.
- Do not assume `setMaxResults()` on `Query` is a portable way to cap rows of a JPQL bulk `DELETE`; result pagination is clearly defined only for queries returning result sets.
- Extensions like `UPDATE ... RETURNING`, `DELETE ... USING`, or `ORDER BY ... LIMIT` in mutations are **database-specific** or provider-specific, not portable JPQL.

When you need to limit each batch to 500 IDs, **`SELECT` 500 IDs first** and then mutate with `WHERE id IN :ids` plus protective guards.

### 20.4. Native SQL Can Be More Powerful Yet Harder to Control

```java
int affected = em.createNativeQuery(
        "UPDATE purchase_orders " +
        "SET status = :archived " +
        "WHERE tenant_id = :tenantId " +
        "AND status = :cancelled " +
        "AND created_at < :cutoff " +
        "AND legal_hold = false")
    .setParameter("archived", "ARCHIVED")
    .setParameter("tenantId", tenantId)
    .setParameter("cancelled", "CANCELLED")
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

With native SQL, enum inputs may require the database-stored value (e.g., string `"ARCHIVED"`) instead of a Java enum object, depending on driver/provider binding.

Native SQL can leverage database-specific features, yet tightly couples to the schema/SQL dialect and still bypasses JPA lifecycle and context synchronization. Scope verification becomes even more vital.

## 21. Building `COUNT` + Sample + Mutation Consistently from Criteria

The Criteria API reduces string concatenation for dynamic filters, though remember **each query has its own root and predicates**.

Example predicate builder over a `PurchaseOrder` root:

```java
private static Predicate eligible(
        CriteriaBuilder cb,
        Root<PurchaseOrder> root,
        ArchiveScope scope) {

    return cb.and(
        cb.equal(root.get("tenantId"), scope.tenantId()),
        cb.equal(root.get("status"), scope.sourceStatus()),
        cb.lessThan(
            root.get("createdAt"), scope.createdBefore()),
        cb.isFalse(root.get("legalHold"))
    );
}
```

`COUNT`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Long> countQuery = cb.createQuery(Long.class);
Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

countQuery
    .select(cb.count(countRoot))
    .where(eligible(cb, countRoot, scope));

long count =
    em.createQuery(countQuery).getSingleResult();
```

`DELETE`:

```java
CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);
Root<PurchaseOrder> deleteRoot =
    delete.from(PurchaseOrder.class);

delete.where(eligible(cb, deleteRoot, scope));
int affected = em.createQuery(delete).executeUpdate();
```

Both queries **share Java logic**, while each receives its own `Predicate` nodes from `eligible`. This is better design than storing a static `Predicate` and attaching it across multiple query trees.

### 21.1. Adding Optional Conditions

If business rules allow filtering by category, region, or `lastUpdated`, use a predicate list:

```java
List<Predicate> predicates = new ArrayList<>();
predicates.add(eligible(cb, root, scope));

if (regionId != null) {
    predicates.add(cb.equal(
        root.get("regionId"), regionId));
}

Predicate where =
    cb.and(predicates.toArray(Predicate[]::new));
```

This snippet assumes `PurchaseOrder` has a persistent attribute `regionId`. If the entity lacks it, add the mapping first; do not treat a field appearing in a Criteria query as proof it exists.

**Never let mandatory tenant/status/cutoff conditions become optional** simply because a builder accepts dynamic filters.

## 22. Checking Database Cost with Execution Plans

Before deleting millions of rows, understand how the database will locate candidates.

A query suitable for `EXPLAIN`:

```sql
SELECT id
FROM purchase_orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND created_at < :cutoff
  AND legal_hold = FALSE
ORDER BY id;
```

For PostgreSQL, you can use:

```sql
EXPLAIN
SELECT id
FROM purchase_orders
WHERE tenant_id = 'TENANT_A'
  AND status = 'CANCELLED'
  AND created_at < TIMESTAMP '2026-01-01 00:00:00'
  AND legal_hold = FALSE
ORDER BY id;
```

On other databases, syntax and plan output differ.

### 22.1. Factors to Inspect

- Do indexes fit the tenant/status/time filters?
- How many rows does the database scan compared to candidate count?
- Is there a large sort caused by `ORDER BY`?
- Are there unoptimized joins or subqueries?
- For `DELETE`, must FK checks scan child rows, and are FK columns indexed?
- What is the impact on transaction logs, locks, replication, and maintenance windows?
- Do triggers execute extra SQL beyond the statement being examined?

### 22.2. Do Not Use `EXPLAIN ANALYZE DELETE` as a Harmless Preview

In PostgreSQL, `EXPLAIN ANALYZE` **actually executes the statement** to measure timing and actual row counts. Hence:

```sql
EXPLAIN ANALYZE DELETE FROM purchase_orders WHERE ...;
```

is destructive if run in production without a controlled transaction/rollback. Even with rollback, it still incurs lock, log, and potentially non-transactional side-effect costs.

To inspect a plan without executing the mutation, use `EXPLAIN` without `ANALYZE` per your database syntax; to measure real timings, use a test environment or controlled rehearsal.

### 22.3. Indexes Cannot Be Chosen from `WHERE` Syntax Alone

An index:

```sql
CREATE INDEX idx_orders_tenant_status_created
ON purchase_orders(tenant_id, status, created_at, id);
```

can assist certain filter/sort patterns, yet effectiveness depends on data distribution, selectivity, table statistics, and the execution plan. Indexes also increase write overhead. Do not add indexes arbitrarily for every cleanup query; inspect actual workloads and the database.

## 23. Batching Updates/Deletes When Scope Is Too Large

Suppose preview confirms 2 million orders need archiving. One single transaction updating everything can cause massive locks and transaction logs.

You can batch:

1. Select up to 500 eligible IDs.
2. Update/Delete **only those IDs** with guards.
3. Commit the batch.
4. Record checkpoint and repeat.

### 23.1. `SELECT` IDs in Deterministic Order

```java
List<Long> ids = em.createQuery(
        "select o.id from PurchaseOrder o " +
        "where o.tenantId = :tenantId " +
        "and o.status = :status " +
        "and o.createdAt < :cutoff " +
        "and o.legalHold = false " +
        "order by o.id",
        Long.class)
    .setParameter("tenantId", tenantId)
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("cutoff", cutoff)
    .setMaxResults(500)
    .getResultList();
```

If the list is empty, the batch loop terminates.

### 23.2. `UPDATE` by IDs While Keeping Safety Predicates

```java
int affected = em.createQuery(
        "update PurchaseOrder o " +
        "set o.status = :archived " +
        "where o.id in :ids " +
        "and o.tenantId = :tenantId " +
        "and o.status = :cancelled " +
        "and o.createdAt < :cutoff " +
        "and o.legalHold = false")
    .setParameter("archived", OrderStatus.ARCHIVED)
    .setParameter("ids", ids)
    .setParameter("tenantId", tenantId)
    .setParameter("cancelled", OrderStatus.CANCELLED)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

**If `ids` is empty, do not issue the mutation.** `IN :ids` with an empty list may lack portable semantics/syntax across providers.

### 23.3. Avoid Offset Paging Over a Mutating Set

Dangerous:

```text
SELECT candidates OFFSET 0 LIMIT 500
UPDATE 500 rows -> they no longer satisfy status=CANCELLED
SELECT candidates OFFSET 500 LIMIT 500
```

Because the candidate set just shrank, `OFFSET 500` can **skip the next 500 rows**.

Instead, choose:

- Always query the **first batch** of remaining candidates.
- Use keyset `WHERE id > :lastId` if IDs are monotonic/immutable and business rules allow.
- Snapshot an ID manifest into a staging table with a processed status.

### 23.4. Separate Transaction per Batch

To reduce lock duration, each batch typically gets its own transaction:

```text
Batch 1: BEGIN -> select IDs -> update -> verify -> COMMIT
Batch 2: BEGIN -> select IDs -> update -> verify -> COMMIT
...
```

However, this **loses whole-job atomicity**. If Batch 1 committed and Batch 2 fails, rolling back Batch 2 **does not revert Batch 1**. Therefore you need:

- Idempotent operations or a resume mechanism.
- Checkpoints/manifests and job state tracking.
- Summing affected counts across batches.
- Business acceptance of partial completion or compensating workflows.
- Blocking new eligible writes/edits if the job requires a stable snapshot.

### 23.5. Do Not Assume `@Transactional` Creates a New Transaction via Self-Invocation

In Spring proxy mode, calling `this.processBatch()` internally within the same object can bypass the transaction interceptor. If each batch requires its own transaction, place that method in a separate Spring bean or use appropriate transaction infrastructure and test the actual boundary.

## 24. Saving an ID Snapshot and Approval Manifest

For high-risk mutations, an approval record recording only:

```text
tenant = TENANT_A
status = CANCELLED
count = 100000
```

is insufficient to guarantee operators approved **the exact set of IDs**.

A stronger mechanism:

```text
bulk_job
  job_id
  operation
  tenant_id
  cutoff
  candidate_count
  approved_by
  approved_at
  status

bulk_job_target
  job_id
  order_id
  expected_version (if applicable)
  processing_status
```

These tables are an **illustrative design**, not mandatory for every application.

### 24.1. Manifest Benefits

- Pins the exact list of IDs reviewed by an authorized person.
- Enables resuming from checkpoints.
- Supports pre/post-mutation reconciliation.
- Allows splitting stable batches without repeatedly querying a shifting `WHERE` set.
- Can store `expectedVersion`/initial status for stronger concurrency control.

### 24.2. Manifests Still Need Execution-Time Validation

Suppose ID 101 is in the manifest yet transitioned to `PAID` or had `legalHold = true` set. The `UPDATE` statement must still re-check business predicates. **Never treat an approved list as permission to bypass current invariants.**

### 24.3. Hashes Do Not Replace Storing Needed Lists

You can store a manifest hash to detect tampering with the list. However, hashes/counts do not provide enough detail to retry individual IDs, investigate discrepancies, or build compensations. When exact auditing is needed, store manifests/reconciliation records in a trusted system and handle sensitive data per policy.

## 25. Distinguishing Hard Delete, Soft Delete, and Archive

Three operations may share names like "old data cleanup" yet carry different consequences:

| Strategy | Example | Row Lost Immediately? | Reversible? |
|---|---|---|---|
| **Hard delete** | `DELETE FROM purchase_orders` | Yes | Only via uncommitted rollback or appropriate backup/restore |
| **Soft delete** | `UPDATE SET deleted_at = now()` | No | Flag can be flipped if schema/logic allow |
| **Archive** | `status = ARCHIVED` or move data to archive storage | Depends on design | Depends on archival process |

### 25.1. Archive Does Not Necessarily Mean Updating Status

An archival pipeline may:

1. Copy data to an archive table/store.
2. Verify row totals, checksums, and dependencies.
3. Mark as archived.
4. Physically delete rows only after verifying retention/restoreability.

Do not equate `status=ARCHIVED` with "safely backed up" if no real archive store exists.

### 25.2. Per-Object Retention

For instance, an order has an issued invoice. Even if the `CANCELLED` order is over 2 years old, invoice records may have to be retained longer under legal/financial policy. `legalHold=false` is just one clause; the system may also need:

```text
NOT EXISTS invoice still within retention
NOT EXISTS refund in progress
NOT EXISTS unresolved dispute
```

If safe exclusion predicates cannot be proven, **block hard deletion** or design an appropriate archive/soft-delete flow.

## 26. Dependency Graph and Foreign Keys

Before `DELETE`, inspect tables as a graph:

```text
PurchaseOrder
   |
   +--> OrderLine
   |       |
   |       +--> LineAdjustment
   |
   +--> Invoice
   |
   +--> Refund
   |
   +--> OrderAudit
```

Each edge may carry a policy:

- `ON DELETE CASCADE`: deletes referencing rows.
- `ON DELETE RESTRICT/NO ACTION`: blocks deletion if related rows exist (check timing varies by DB).
- `ON DELETE SET NULL`: sets FK to null if allowed.
- No FK yet still linked by business logic or external services.

### 26.1. One SQL DELETE Can Delete More Than Expected

Suppose:

```text
1000 PurchaseOrder
5000 OrderLine
10000 LineAdjustment
```

If FKs use cascades, a bulk DELETE affecting 1,000 root rows can pull thousands of other rows down with it. `executeUpdate()` does not report the whole tree.

### 26.2. Deletion May Be Blocked Instead of Cascading

If `invoices.order_id` has an FK `RESTRICT`, deleting an invoiced order will fail. That may be an **intentional business constraint**, not a bug to "fix" by blindly turning on `ON DELETE CASCADE`.

### 26.3. Triggers Can Cause Side Effects Beyond Direct SQL

Database triggers can write audits, mutate other tables, or block DML. Inspect trigger definitions and schema, not just JPA annotations. Application JPA lifecycle callbacks and database triggers are two separate mechanisms.

### 26.4. Data Outside the Database

An order may have:

- Invoice PDFs in object storage.
- Documents in a search index.
- Event projections in other services.
- Distributed caches.

A DB transaction does not automatically roll back off-DB side effects; cleanup jobs therefore need an outbox/cleanup workflow with proper retry and compensation mechanics.

## 27. Security and Controlling Permissions to Run Bulk Jobs

Just because an application has a database account permitting `DELETE` does not mean any user may request arbitrary `DELETE`s.

### 27.1. Role Separation by Operation and Scope

Separate:

- Who can **preview**.
- Who can **propose**.
- Who can **approve**.
- Which job/service identity can **execute**.

For sensitive data or large volumes, enforce **two-person approval**.

### 27.2. Never Let Clients Decide Maximum Guards

Wrong:

```json
{
  "tenantId": "TENANT_A",
  "maxRows": 999999999,
  "approved": true
}
```

A client-submitted request does not become its own authority for bulk modification. `approved`, `maxRows`, and scope must be bound to server-side approval records, policies/roles, and job identities.

### 27.3. What Should Auditing Record?

At minimum:

- Operation/job ID, whether `UPDATE` or `DELETE`.
- Requesting actor/service and approver.
- Tenant and predicate parameters (redacted if sensitive).
- Preview count and sample/manifest reference.
- Timestamps of preview, approval, and execution.
- Actual affected rows and indirect row counts if measured.
- Transaction outcome, batch progress, and retry counts.
- Links to backups/snapshots or incident tickets if relevant.

Do not log raw personal data or secrets merely to prove a job ran.

## 28. Test Environments and Rollback Plans

Before a large production mutation:

1. Test on a **test/staging database with an equivalent schema**.
2. Use data representative in volume and dependencies.
3. Verify FKs, triggers, and schema migrations.
4. Measure execution plans, locks, and transaction duration.
5. Verify batch behavior and resuming.
6. Test access permissions, auditing, and postconditions.
7. Confirm backups/PITR/snapshots matching the system's RPO/RTO.

### 28.1. Transaction Rollback vs. Post-Commit Recovery

**Before commit:** if the mutation is inside a database transaction with no non-transactional side effects, rollback can undo the transactional DML changes.

**After commit:** rolling back a finished transaction **is no longer an option**. Recovery may require backups/point-in-time recovery, restoring tables/rows, version history, or compensating workflows. Each carries its own costs and risks.

### 28.2. Define "Successful Recovery" Before Deleting

For example:

```text
If a job accidentally deletes 200,000 orders,
how long will restoring orders and child rows take?
Can transactional relations and FKs be restored?
Will valid writes made after the backup timestamp be lost?
Must search indexes, caches, and outboxes be restored too?
```

If there is no reliable recovery plan for irreversible hard deletion, consider soft delete, archival, or small canary steps first.

### 28.3. Canary Batches

For a new job:

- Run a small approved batch.
- Verify no other tenants were touched, no legal holds were deleted, and no FK errors occurred.
- Inspect latency, locks, DB logs, and downstream effects.
- Then increase batch size if appropriate.

Canaries reduce operational blast radius, yet never turn a wrong predicate into a right one. Scope review remains mandatory.

## 29. Postconditions: Verifying After the Mutation Runs

A job must not finish merely with:

```text
executeUpdate() returned 10000
```

Verify business objectives:

### 29.1. For `UPDATE CANCELLED → ARCHIVED`

Verify:

- Within the target scope, did `CANCELLED` rows drop as expected?
- Did rows outside tenant/cutoff/legal hold retain their statuses?
- Were `updatedAt` or tracking fields updated per rules?
- Did skipping `@Version`/callbacks affect any other workflow?
- Do downstream search/cache/reporting systems need synchronization?

### 29.2. For `DELETE`

Verify:

- Candidate IDs were handled properly.
- No orphan rows violate foreign key policies.
- Audit/retention records that must remain are still intact.
- The job aggregated direct and indirect affected counts properly.
- The database exhibits no abnormal lingering locks or replication lag afterward.

### 29.3. In-Transaction Verification vs. Post-Commit Verification

Pre-commit checks allow rolling back when discrepancies appear. Post-commit checks confirm visible state for the system and operations. Both complement each other and neither completely replaces the other.

## 30. Designing an Operator Runbook

A runbook can be structured as follows:

| Phase | Action | Artifacts to Record |
|---|---|---|
| **Define** | Choose operation, tenant, status, cutoff, exclusions | Scope/approval request |
| **Preview** | `COUNT`, sample IDs, exclusion distribution | Preview report |
| **Dependencies** | Inspect FKs/triggers/retention and count child rows | Dependency impact report |
| **Performance** | `EXPLAIN`, index/lock/resource estimates | Execution plan notes |
| **Approve** | Verify permissions, `maxRows`, manifest/version | Approval ID |
| **Canary** | Run small batch inside transaction | Row count, postconditions |
| **Execute** | Mutation guards, affected check, roll back on drift | Job logs/checkpoints |
| **Verify** | Check IDs/statuses/FKs/audits/tenants | Verification report |
| **Close job** | Record outcome, metrics, backup reference | Final status |

### 30.1. Record Both Predicates and Concrete Values

A ticket saying:

```text
DELETE old orders
```

cannot be audited well. Record at minimum:

```text
Operation: ARCHIVE_CANCELLED_ORDERS
Tenant: TENANT_A
Old status: CANCELLED
New status: ARCHIVED
Created before: 2026-01-01T00:00:00Z
Exclude: legal_hold = true
Approved max rows: 3000
Preview count: 2000
Execution transaction/batch plan: ...
```

You do not need to log raw SQL containing sensitive literal values; log the SQL template alongside a protected parameter record.

### 30.2. Locking Scope Against Concurrent Runs

If two schedulers run the same cleanup job simultaneously, they can race for IDs and produce skewed metrics or lock contention. Use job leases/locks, unique job keys, database advisory locks (if supported), or workflow states to prevent two runs on the same scope.

Job-level locks do not replace transaction guards, and database-specific advisory locks are not a portable JPA feature.

## 31. Incident Example: Forgetting Tenant in the `UPDATE` Statement

Scenario:

```java
long preview = em.createQuery(
        "select count(o) from PurchaseOrder o " +
        "where o.tenantId = :tenantId " +
        "and o.status = :status",
        Long.class)
    .setParameter("tenantId", "TENANT_A")
    .setParameter("status", OrderStatus.CANCELLED)
    .getSingleResult();
```

Preview = 2,000.

Yet the mutation is:

```java
int affected = em.createQuery(
        "update PurchaseOrder o " +
        "set o.status = :archived " +
        "where o.status = :cancelled")
    .setParameter("archived", OrderStatus.ARCHIVED)
    .setParameter("cancelled", OrderStatus.CANCELLED)
    .executeUpdate();
```

Actual = 20,000.

**The bug here is not JPQL syntax.** The flaw is preview and mutation using **different predicates**. When both the mutation and guard share the same transaction, checking `affected > maxRows` before commit triggers a rollback.

Durable fix:

- Canonicalize the scope builder / `WHERE` fragment.
- Test that queries include the tenant guard.
- Never allow callers to "skip tenant" with a `null` parameter.
- Enforce authorization at the service layer.
- Guard actual `affected` inside the transaction.

### 31.1. When `COUNT` Differs Yet `affected` Still Matches

A trickier case: 2,000 rows were approved, then 10 rows left scope and 10 other rows entered scope. Actual is still 2,000. Therefore **count equality is a signal**, not proof of exact IDs.

When exact IDs are mandatory, use a manifest/update by approved IDs with preconditions or appropriate isolation/locking.

## 32. Incident Example: Deleting Data with FK Cascades

Preview:

```text
COUNT purchase_orders = 150
```

DB schema:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

Each order averages 40 lines; some lines also have adjustments.

Execution:

```java
int affected = em.createQuery(
        "delete from PurchaseOrder o " +
        "where o.tenantId = :tenantId " +
        "and o.status = :status")
    .setParameter("tenantId", tenantId)
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();
```

`affected = 150` does not mean only 150 rows disappeared. With active FK cascades, thousands of child rows may have been deleted.

Resolution:

1. Count/estimate child rows for the exact candidate set before execution.
2. Review every FK action and trigger.
3. Confirm child lifecycle/retention permits hard deletion.
4. Approve based on **total impact** rather than root count alone.
5. When exact auditing is required, store manifests/changelogs at the appropriate layer.

## 33. Incident Example: Lost Updates Because Bulk Bypassed `@Version`

Suppose:

```text
T1: load Order #101 version=4, status=CANCELLED
T2: bulk UPDATE status=ARCHIVED, without incrementing version
T1: modify Order #101 and flush
```

If the bulk update did not change version, T1 may not notice a bulk operation altered the row under normal optimistic locking mechanics. Depending on mapping/provider and generated SQL, T1 risks overwriting state.

Solutions to consider:

- Use managed-entity updates when per-entity callbacks/versioning are required.
- Add version predicates and version increments to appropriate mutations.
- Use business status preconditions to prevent invalid state transitions.
- Separate transactions/workflows so bulk updates do not collide with sets actively edited by other services.
- Test real concurrency.

Do not assume putting `@Version` on an entity makes every bulk DML from everywhere automatically protected.

## 34. Incident Example: Batch Offset Skipping Data

Faulty pseudocode:

```java
int offset = 0;
while (true) {
    List<Long> ids = selectEligibleIds(offset, 500);
    if (ids.isEmpty()) break;

    archiveIds(ids); // Just-updated rows are no longer eligible.
    offset += 500;
}
```

Because batches shrink the eligible set, the next `OFFSET 500` skips the first 500 remaining rows.

Better alternatives:

```java
while (true) {
    List<Long> ids = selectFirst500EligibleIds();
    if (ids.isEmpty()) break;

    archiveIds(ids); // Separate transaction if designed so.
}
```

or keyset:

```java
long lastId = 0L;
while (true) {
    List<Long> ids = selectEligibleIdsAfter(lastId, 500);
    if (ids.isEmpty()) break;

    archiveIds(ids);
    lastId = ids.get(ids.size() - 1);
}
```

**Both are simplified sketches.** Guard against concurrent inserts/updates if the job must hit a fixed snapshot or finish an exact approved ID set. If using keyset pagination, enforce deterministic ID ordering, immutable keys, and handle retries/checkpoints.

## 35. Testing a High-Risk Bulk Mutation

Do not merely unit-test the JPQL string. Prepare fixtures covering business boundaries.

### 35.1. Test Matrix

| Test Case | Data | Expectation |
|---|---|---|
| Valid scope | TENANT_A, CANCELLED, old, no hold | Updated |
| Wrong tenant | TENANT_B, CANCELLED, old | Not updated |
| Wrong status | TENANT_A, PAID | Not updated |
| Too recent | TENANT_A, CANCELLED, recent | Not updated |
| Legal hold | TENANT_A, CANCELLED, old, hold=true | Not updated |
| No candidates | Zero matching rows | Job handles per policy without widening scope |
| `COUNT` exceeds ceiling | Too many matching rows | Rejected before mutation |
| Actual exceeds ceiling | Data changed between preview/execution | Rolled back |
| Concurrent status change | Row changed to SHIPPED | Predicate prevents mutation |
| `@Version` | Entity updated concurrently | Version strategy behaves properly |
| Context already has managed entity | Entity loaded before bulk | Stale instance is not reused |
| FK cascade | Related child rows | Impact matches plan |
| FK restrict | Parent has invoice | Retention preserved; error handled |
| Batch retry | Batch partially committed | No wrong updates or duplicate side effects |
| Audit/outbox | Operation succeeded/failed | Record matches transaction outcome |

### 35.2. JUnit Integration Test Skeleton

```java
@Test
void archiveOnlyEligibleRows() {
    // Fixtures:
    // 101: TENANT_A CANCELLED old no hold
    // 102: TENANT_A CANCELLED old legal hold
    // 103: TENANT_A PAID old
    // 104: TENANT_B CANCELLED old
    // 105: TENANT_A CANCELLED recent

    ArchiveScope scope = new ArchiveScope(
        "TENANT_A",
        OrderStatus.CANCELLED,
        Instant.parse("2026-01-01T00:00:00Z"));

    int affected = archiveService.archiveApproved(
        scope, 1L, 10L, Instant.now());

    assertEquals(1, affected);

    // Re-read DB/fresh context and verify 101 is ARCHIVED,
    // while IDs 102..105 retain their original statuses.
}
```

This is a **test skeleton** needing the project's repositories, fixtures, and transaction infrastructure. In `@Transactional` tests that auto-roll back at the end, ensure calls go through the transactional service proxy and verify in the right context so the identity map does not mislead you.

### 35.3. Race Tests Cannot Be Mocked Simply

To test concurrency:

- Use two independent transactions/connections.
- Synchronize at a point between `COUNT` and `UPDATE`.
- T1 previews; T2 modifies a row; T1 mutates.
- Verify guard, rollback, or conflict behavior.
- Run on an RDBMS and isolation level matching production.

A unit test mocking `EntityManager` cannot verify row locks, MVCC, transaction isolation, or FK cascades.

## 36. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| UPDATE affects all tenants | Missing `tenantId` in `WHERE` | Enforce tenant in mutation, not just preview |
| DELETE removes too many rows | Broad predicates / missing cutoff | `COUNT`/sample/guards and rollback |
| `COUNT` matches yet wrong IDs changed | Candidate set shifted with equal count | ID manifest or stronger concurrency strategy |
| Preview unexpectedly shows 0 | Wrong status, timezone, scope | Verify inputs and queries before execution |
| `executeUpdate()` reports less than preview | Concurrent writes or mismatched filter | Check drift, versions, timestamps, rollback policy |
| `executeUpdate()` reports more than preview | New candidates or mismatched `WHERE` | `maxRows` guard and transactional rollback |
| Child rows vanish unexpectedly | FK `ON DELETE CASCADE`/triggers | Review schema/dependencies |
| Bulk DELETE fails on FK | `RESTRICT`/`NO ACTION` constraint with children | Never toggle cascade blindly; handle lifecycle/retention |
| `@PreUpdate` does not run | Bulk JPQL bypasses entity lifecycle | Move audit logic into matching workflow |
| `@Version` stays unchanged | Bulk DML has no automatic per-entity versioning | Explicit strategy or managed entity updates |
| Java entity still reports old status | Stale persistence context | `flush`/`clear`/new context or deliberate `refresh` |
| Job holds locks too long | Overly large transaction | Batching, indexes, maintenance windows |
| Batch skips records | Offset over shrinking set | Keyset/first-batch/manifest |
| Fast in dev, slow in production | Different data volume/indexes/statistics | `EXPLAIN` and load-test on representative data |
| "Dry-run" still locks table | Using `DELETE` then `ROLLBACK` | Preview via `SELECT`/`COUNT`; avoid executing destructive SQL |
| `setMaxResults` fails to limit DELETE | Bulk mutations ignore result pagination | Select IDs first then mutate by IDs |
| Multiple job instances run simultaneously | Missing lease/lock/job state | Idempotent job orchestration |
| Audit succeeds despite rollback | Events emitted before commit | Transactional outbox/after-commit workflow |
| Restore lacks child rows | Backup/recovery missed dependency graph | Design full recovery scope before hard delete |
| Client raises `maxRows` arbitrarily | Authorization/approval in wrong layer | Server-owned policies/approvals |

### 36.1. Wrong: Using `delete from PurchaseOrder` Without `WHERE`

```java
em.createQuery("delete from PurchaseOrder")
  .executeUpdate();
```

This deletes every entity root, carrying extreme risk. Use only when **wiping all rows is intentionally approved**, such as resetting an isolated test database, with full awareness of foreign keys and triggers. Never use it as a default production cleanup.

### 36.2. Wrong: Assuming One `COUNT` Is Sufficient

```java
long before = countEligible();
// 5 minutes and many concurrent transactions later...
int affected = deleteEligible();
```

Treat `COUNT` as a preview and embed guards inside `DELETE` itself. When exact IDs are required, store a manifest or apply suitable locking.

### 36.3. Wrong: Using `setMaxResults(500)` to Cap Bulk DELETE

```java
em.createQuery("delete from PurchaseOrder o where ...")
  .setMaxResults(500)
  .executeUpdate();
```

This is not a portable guarantee of deleting only 500 root rows. Select 500 IDs first, then `DELETE` by IDs with protective predicates.

### 36.4. Wrong: Using `getSingleResult()` to Preview a List

```java
PurchaseOrder one = em.createQuery(
    "select o from PurchaseOrder o where ...",
    PurchaseOrder.class
).getSingleResult();
```

With 0 or multiple results, this throws `NoResultException`/`NonUniqueResultException`. Previews need `getResultList()` for sample lists and a separate `COUNT` aggregate.

### 36.5. Wrong: Treating `affected == approvedCount` as Absolute Proof

Counts can match while IDs differ; or database cascades may delete child rows beyond that number. Compare manifests/invariants and analyze side effects.

### 36.6. Wrong: Calling `clear()` to "Fix All Caches"

`em.clear()` detaches first-level managed entities. It does not clear second-level caches or external system caches. For native/bulk mutations, review invalidation per provider and architecture.

## 37. Practice Exercises

### Exercise 1 — Writing a Safe Scope

Given:

```text
PurchaseOrder(id, tenantId, status, createdAt, legalHold)
```

**Requirement:** write a JPQL preview and `UPDATE` transitioning only `CANCELLED` to `ARCHIVED` for the current tenant, created before `cutoff`, and not under legal hold. Use named parameters; never concatenate tenant/cutoff inputs into the JPQL string.

**Hint:**

```sql
where o.tenantId = :tenantId
  and o.status = :status
  and o.createdAt < :cutoff
  and o.legalHold = false
```

### Exercise 2 — `COUNT` and Sample of 20 IDs

Write two queries from the same scope:

1. `select count(o)` to obtain candidate count.
2. `select o.id ... order by o.createdAt, o.id` with `setMaxResults(20)`.

Explain why both the total count and representative samples are needed, and why taking only the earliest sample by time does not reflect the whole distribution.

### Exercise 3 — Catching a Missing Tenant

Preview filters `TENANT_A`, yet the mutation filters only `status=CANCELLED`.

**Requirement:** identify the bug, rewrite the query, add pre/post-execution guards, and propose an integration test proving Tenant B remains untouched.

### Exercise 4 — Race Between Preview and Mutation

T1 previews 100 rows. T2 inserts 30 matching rows. T1 executes.

**Questions:**

- Why can actual be 130?
- How does a guard handle it?
- What if count remains 100 while IDs changed?
- How do an ID manifest or locking/isolation improve safety, and what limits remain?

### Exercise 5 — Hard Delete and FK Cascade

One parent has 12 lines, each line has 3 adjustments. `ON DELETE CASCADE` spans two levels.

**Requirement:** calculate all row groups at risk when deleting one parent; distinguish `executeUpdate()`'s affected root count from total indirect deletions; propose `COUNT` queries and dependency reviews.

### Exercise 6 — Batching 500 IDs

Write a job selecting 500 eligible `PurchaseOrder.id` values per iteration, then updating via `IN :ids` with tenant/status/cutoff guards. Explain why `OFFSET += 500` can skip rows after each batch.

### Exercise 7 — `@Version` with Bulk Update

Given `PurchaseOrder` with a version. Two transactions concurrently modify one row.

**Requirement:** explain why bulk JPQL does not automatically provide per-entity optimistic locking; write a query for one ID with `where version=:expected` and numeric version increment; explain why this approach does not scale verbatim to hundreds of thousands of IDs with distinct versions.

### Exercise 8 — Soft Delete

Design a bulk `UPDATE` setting `deletedAt` for old orders, only when `deletedAt is null`. Check idempotency and explain why FK `ON DELETE CASCADE` does not trigger.

### Exercise 9 — Execution Plan

Create an index fitting the tenant/status/`createdAt` scope on a test DB. Compare plans with and without the index, inspecting scanned rows, sorts, and cost. Explain why `EXPLAIN ANALYZE DELETE` can alter real data.

### Exercise 10 — Criteria API

Write a `CriteriaQuery<Long>` counting candidates and a `CriteriaUpdate<PurchaseOrder>` updating the same scope. Create a helper building fresh `Predicate`s for each root; do not reuse one `Predicate` object across two query trees.

### Exercise 11 — Incident Recovery

Suppose a job accidentally deletes 20,000 rows and commits.

**Requirement:** identify what cannot be solved with `rollback()`; list backups/PITR/child rows/search indexes/outboxes to inspect; propose reducing incident probability via approvals + manifests + canaries.

### Exercise 12 — Interpreting Affected Counts

Preview shows 500 root orders; the database also deletes 4,000 lines and 10,000 adjustments via FK cascade. `executeUpdate()` returns 500.

**Question:** is 500 wrong? To produce an impact report, what other data sources or counts are needed?

## 38. Self-Check Questions

**1. Why can't you look at a `WHERE` clause that seems reasonable and execute immediately?**

Because `WHERE` may miss tenant, cutoff, status, exclusions, or other business conditions; you must preview the target set and indirect impacts.

**2. Which JPA API executes JPQL bulk `UPDATE`/`DELETE`?**

`Query.executeUpdate()` inside an appropriate transaction.

**3. What role does `getResultList()` play in previewing?**

Returns a list of sample candidate rows/DTOs; returns an empty list when no data matches.

**4. What type does `COUNT` return?**

Typically `Long` in JPQL.

**5. Can `COUNT` with `GROUP BY` return multiple rows?**

Yes, one result per group; use `getResultList()` when multiple groups are valid.

**6. When joining children, can `count(o)` double-count?**

Yes. Use `count(distinct o.id)` to count unique root entities.

**7. Does `setMaxResults(500)` guarantee `UPDATE`/`DELETE` modifies only 500 rows?**

Not under portable JPQL bulk mutation semantics; select IDs first and then mutate with guards.

**8. Does previewing 2,000 rows guarantee actual `UPDATE` will be 2,000?**

No. Data can change via concurrent transactions or mismatched query predicates.

**9. If `affected == previewCount`, are the exact same IDs guaranteed?**

Not yet. Ten IDs could leave scope while ten other IDs enter scope.

**10. Why must the tenant predicate be inside the `UPDATE`/`DELETE` itself?**

So the DB operates only on the authorized tenant at execution time, independent of an earlier preview.

**11. Does `@PreUpdate` run per entity during JPQL bulk `UPDATE`?**

Not under normal entity lifecycle semantics.

**12. Does JPA `CascadeType.REMOVE` run during JPQL bulk `DELETE`?**

No. Bulk DML does not traverse the entity graph to cascade lifecycles.

**13. Can database `ON DELETE CASCADE` still run during bulk `DELETE`?**

Yes, because the FK action is executed by the DB when the parent row is deleted.

**14. Does `executeUpdate()` count all child rows deleted by FK cascade?**

Do not assume so; review and measure indirect impacts separately.

**15. Does bulk `UPDATE` auto-increment `@Version` like managed entity updates?**

Not by default in JPA bulk DML; an explicit strategy is needed if concurrency requires it.

**16. Why can the persistence context become stale after bulk?**

SQL updates DB rows directly, while managed Java objects may retain old state.

**17. Does `em.clear()` commit the transaction?**

No. It detaches entities from the first-level persistence context.

**18. Does `em.clear()` evict all second-level caches?**

No. Cache eviction/invalidation must be handled separately when appropriate.

**19. Why can running `COUNT` and `UPDATE` in the same transaction still race?**

Because isolation/locking govern visibility and concurrent writes; not every transaction uses snapshot/serializable guarantees keeping the matching set immutable.

**20. Does `PESSIMISTIC_WRITE` on sample rows block all new phantom rows?**

Do not assume so—depends on DB/isolation and lock range; it primarily protects locked rows.

**21. Does an already-committed batch roll back when a later batch fails?**

No. Each transaction commits/rolls back independently; checkpoints and resume/compensation policies are required.

**22. Why can `OFFSET` pagination skip rows while updating candidates?**

Because the eligible set shrinks between batches, causing `OFFSET` to skip unprocessed rows.

**23. Should a dry-run run `UPDATE` and then roll back?**

Do not treat that as a harmless preview; prefer non-destructive `SELECT`/`COUNT`/`EXPLAIN`.

**24. Does `EXPLAIN ANALYZE DELETE` actually execute `DELETE` on PostgreSQL?**

Yes. It runs the statement to measure execution; exercise extreme caution in production.

**25. Does soft delete trigger FK `ON DELETE CASCADE`?**

No, because it is an `UPDATE` rather than a physical `DELETE` of the parent row.

**26. Does `@Version` automatically protect JPQL bulk `DELETE` from overwriting concurrent modifications?**

Not under normal per-entity optimistic-lock semantics.

**27. Should clients be allowed to set `maxRows` and `approved=true`?**

No. Those belong to server-side authorization/approval policies.

**28. After a hard `DELETE` commits, does calling `rollback()` restore data?**

No. You need backups/restore/PITR or appropriate compensating workflows.

**29. In high-risk jobs, why is an ID manifest more useful than logging only a count?**

Because it identifies the exact target set, supporting reconciliation, retries, batching, and drift control.

**30. Why do integration tests need a real or equivalent database?**

Because FK cascades, triggers, locking, MVCC, execution plans, and transaction behavior cannot be fully verified with mocks.

## 39. Checklist Before Approving a Bulk Mutation

Before clicking "Execute", the responsible owner needs clear answers:

1. **Operation:** `UPDATE`, `DELETE`, soft delete, or archive? Is the effect reversible?
2. **Right tenant:** does the query include tenant/organization boundaries in the **mutation `WHERE`**?
3. **Right status:** which state transitions are permitted?
4. **Right time:** are cutoff, timezone, and boundaries accurate?
5. **Exclusions:** are legal holds, invoices, disputes, refunds, retention, and security constraints addressed?
6. **Preview:** have `COUNT`, sample IDs, distributions, and outliers been reviewed?
7. **Predicate consistency:** do preview and mutation share the exact same business conditions?
8. **Concurrency:** can data change between preview/approval/execution; are manifests/locking/isolation needed?
9. **Cardinality:** is `COUNT` inflated by `JOIN`s?
10. **Relationship effects:** FK `CASCADE`/`RESTRICT`, triggers, child counts, external dependencies?
11. **JPA semantics:** bulk bypasses callbacks, cascades, `@Version`, and stales the context?
12. **Performance:** indexes/`EXPLAIN`/locks/WAL/replication/timeouts and maintenance windows?
13. **Thresholds:** are min/max/expected rows stored server-side and checked before/after DML?
14. **Transaction:** is there a real rollback path; do exceptions propagate properly?
15. **Batching:** if split, are checkpoints, idempotency, and partial-completion policies in place?
16. **Approval:** does the actor/service have permission; is scope/manifest approved by an authorized person?
17. **Recovery:** is post-commit recovery defined if a failure occurs?
18. **Verification:** are postconditions, audits, metrics, monitoring, and tests adequate?

Not every tiny operation needs an elaborate approval pipeline. However, **as destructiveness, multi-tenant blast radius, or record counts increase**, these questions should become mandatory criteria for a safe bulk job.

## 40. Summary

Checking data scope before large updates or deletes is an activity that **protects data correctness and system operations**, not merely adding a `SELECT COUNT(*)` statement.

Key principles:

1. **Define full scope:** tenant, status, timestamps, business exclusions, and data relationships must be explicit before mutating.
2. **Preview with `COUNT` + sample list + distribution stats:** know not just "how many", but "which ones" and "why".
3. **Keep protective predicates inside `UPDATE`/`DELETE` itself:** never check only in a prior `SELECT` and then run a broader mutation.
4. **Previews do not freeze data:** TOCTOU/races, phantoms, or ID substitution can occur even when counts stay identical.
5. **Guard counts before and after `executeUpdate()`**, checking before commit so out-of-scope runs roll back.
6. **Understand JPA bulk DML:** JPQL/Criteria bulk mutations bypass per-entity callbacks/cascades/optimistic locking and do not auto-sync the persistence context.
7. **Assess indirect impacts:** FK `ON DELETE CASCADE`, triggers, child rows, audits, retained records, and downstream systems can expand consequences beyond the affected root count.
8. **Design batching deliberately:** never use `OFFSET` on a shrinking candidate set; recognize that committed batches do not roll back together.
9. **Evaluate cost before deleting:** `EXPLAIN`, indexes, locks, WAL/redo, replication, and recoverability all matter.
10. **Store approvals/manifests/audits matching risk:** row counts never replace exact target-set records and execution authorization.

A reliable bulk mutation boils down to four questions: **Which exact rows am I intending to modify? What evidence shows it is the right set? What could change between checking and writing? How will I detect and recover if the result differs from expectations?**

Answering all four with clear scopes, verification queries, transaction guards, and sound operational procedures turns JPA bulk `UPDATE`/`DELETE` into an effective tool while keeping large-data risks under control.
