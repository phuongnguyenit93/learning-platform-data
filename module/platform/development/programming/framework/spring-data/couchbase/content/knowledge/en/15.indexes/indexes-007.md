# `@QueryIndexed` and `@CompositeQueryIndex` in Supported Spring Data Couchbase Models

In Spring Data Couchbase, developers can declare certain **secondary indexes for SQL++ queries directly on Java entities** using the `@QueryIndexed` and `@CompositeQueryIndex` annotations. When **automatic index creation** is enabled and the Spring Data Couchbase version supports this mechanism, the framework can use entity metadata to request that Couchbase create the corresponding indexes.

The most important point: **declaring an annotation does not mean the index has been created, is ready, or is optimal for queries**. By default, Spring Data Couchbase expects development teams to manage indexes themselves; annotation-driven index creation must be explicitly enabled. This approach is helpful during learning, local development, and prototyping, whereas production systems typically require a controlled schema/index management process.

This lesson belongs to the **Indexes** chapter of the **SPRING_DATA_COUCHBASE** module: building the Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++, designing buckets/scopes/collections, and ensuring performance, consistency, and operability. Examples focus on **annotations, enabling index creation, support conditions, and verification methods**; TTL, CAS, transactions, and reactive APIs are connected in the operations section.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of `@QueryIndexed`, `@CompositeQueryIndex`, and `@CompositeQueryIndexes` in **automatic index management**.
2. Place annotations properly on Java fields or classes, using supported attributes `name`, `direction`, and `fields`.
3. Distinguish between **declaring an index**, **enabling index creation**, **an index existing in Couchbase**, and **the optimizer selecting an index for a query**.
4. Write and evaluate examples with entities, repositories, `@Query`, and SQL++ using composite indexes matching `WHERE` / `ORDER BY`.
5. Know when to create indexes via SQL++/migrations instead of annotations and how to verify with `system:indexes`, `EXPLAIN`, and metrics.

## 2. Why Do Entity Annotations Relate to SQL++ Indexes?

Suppose the `commerce.sales.orders` collection contains a document like this (ID: `order::1001`):

```json
{
  "_class": "salesOrder",
  "tenantId": "T-A",
  "customerId": "C-42",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "total": 1500000
}
```

Examples use bucket `commerce`, scope `sales`, and collection `orders`. The `_class` field illustrates type metadata Spring Data may use for entity mapping; the actual value may be an alias or full class name depending on configuration. `createdAt` illustrates a consistently stored UTC ISO-8601 string; always verify the format persisted by converters in your application before indexing on timestamps.

An application has two typical access patterns:

| Call | How Couchbase Finds Data | Does This Call Need a GSI? |
| --- | --- | --- |
| `repository.findById("order::1001")` | Key-value (KV) lookup by document ID | No |
| `findByCustomerId("C-42")` | Repository usually generates a SQL++ query by property | Usually needs a matching index |
| `findByTenantIdAndStatusOrderByCreatedAtDesc(...)` | SQL++ with multiple conditions and sorting | Should have a corresponding composite index |
| `@Query` or `CouchbaseTemplate` running SQL++ | Query Service plans using existing indexes | Depends on actual SQL++; usually needs an index |

**`@QueryIndexed` is not for `@Id` just because the ID is called a "primary key."** When the document ID is known, the Data Service looks up the key directly. The annotations covered here are for the **Query Service** and secondary indexes on fields/expressions used in SQL++.

Overview flow:

```mermaid
flowchart TD
    A["Java entity with index annotations"] --> B{"autoIndexCreation configured?"}
    B -->|"false (default)"| C["Java metadata only"]
    B -->|"true; supported version"| D["Spring Data processes index metadata"]
    D --> E["Sends request to create matching index to Couchbase"]
    E --> F["Index Service builds the index"]
    F --> G["Index ready, e.g. state=online"]
    H["Repository / @Query / Template sends SQL++"] --> I["Query optimizer selects access path"]
    G --> I
    I --> J["IndexScan; possible extra Fetch / Order"]
```

This diagram illustrates **the intent and verification steps**, not a guarantee that every index is created or chosen in every configuration. Index creation also depends on Couchbase privileges, the target collection existing, the Index Service, application bootstrap behavior, and framework version.

## 3. `@QueryIndexed`: Declaring an Index for a Single Field

### 3.1. Placement and Supported Attributes

In supported versions of Spring Data Couchbase, the annotation:

```java
import org.springframework.data.couchbase.core.index.QueryIndexed;
```

is placed on an entity **field** (the API also allows using it on annotation definitions). Two notable attributes:

| Attribute | Type | Meaning |
| --- | --- | --- |
| `name` | `String` | Desired index name; defaults to empty string so the framework handles naming |
| `direction` | `QueryIndexDirection` | Index key direction, defaults to `ASCENDING`; enum has `ASCENDING` and `DESCENDING` |

Simple entity example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.index.QueryIndexed;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
public class SalesOrder {
    @Id
    private String id;

    @QueryIndexed(name = "ix_orders_customer")
    private String customerId;

    private String tenantId;
    private String status;
    private String createdAt;
    private long total;

    // Constructors, getters and setters omitted.
}
```

In intent, the annotation on `customerId` represents an index on this field, similar to SQL++:

```sql
CREATE INDEX ix_orders_customer
ON `commerce`.`sales`.`orders`(`customerId`);
```

This is an **equivalent DDL statement in purpose**, not a claim that the framework emits this exact DDL string. The actual name, expression, scope, collection, and creation mechanism must be verified in Couchbase after application startup.

### 3.2. Defining Descending Direction

If queries frequently sort on a single field, the API allows declaring direction:

```java
import org.springframework.data.couchbase.core.index.QueryIndexed;
import org.springframework.data.couchbase.core.index.QueryIndexDirection;

@QueryIndexed(
    name = "ix_orders_created_desc",
    direction = QueryIndexDirection.DESCENDING
)
private String createdAt;
```

The snippet above is **an illustrative field to place inside an entity**, not a standalone Java class. It declares a descending secondary index on `createdAt`.

If the real endpoint uses `WHERE tenantId = ? AND status = ? ORDER BY createdAt DESC`, a single-field index on `createdAt` may not suffice: the system would still have to filter many entries from other tenants or statuses. In that case, consider a **composite index** with the filter keys first.

### 3.3. What `@QueryIndexed` Does Not Do Automatically

- Does not enforce uniqueness on `customerId` like a unique constraint in a relational database.
- Does not turn `findById` into a SQL++ query, nor replace the key-value mechanism.
- Does not guarantee a derived repository method will choose the declared index.
- Does not trigger index creation if `autoIndexCreation()` remains disabled.
- Does not automatically solve `NULL`/`MISSING`, `_class` type conditions, pagination, or GSI consistency.

## 4. `@CompositeQueryIndex`: Declaring Composite Indexes on an Entity

### 4.1. Placed on the Class, Not a Field

`@CompositeQueryIndex` is placed on the **class** and has:

| Attribute | Required? | Meaning |
| --- | --- | --- |
| `fields` | Yes | String array describing the ordered keys of the composite index |
| `name` | No | Desired index name; defaults to empty |

Example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.index.CompositeQueryIndex;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
@CompositeQueryIndex(
    name = "ix_orders_tenant_status_created",
    fields = {"tenantId", "status", "createdAt DESC"}
)
public class SalesOrder {
    @Id
    private String id;
    private String tenantId;
    private String customerId;
    private String status;
    private String createdAt;
    private long total;

    // Constructors, getters and setters omitted.
}
```

`fields` is an **ordered** list, and Spring Data Couchbase documentation includes sort direction strings such as `"name desc"`. The example above uses `"createdAt DESC"` with the same idea. Verify the generated index definition on your framework version and cross-check with actual JSON field names.

Equivalent DDL intent:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `status`,
    `createdAt` DESC
);
```

This index aligns with the query:

```sql
SELECT META(o).id AS orderId,
       o.tenantId, o.status, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

The first two keys are constrained with `=`; `createdAt DESC` is the next sort key. If a query omits `tenantId`, this index may have to scan a much wider range.

### 4.2. Element Order in `fields` Is a Design Decision

Compare:

```java
@CompositeQueryIndex(fields = {"tenantId", "status", "createdAt DESC"})
```

and:

```java
@CompositeQueryIndex(fields = {"status", "tenantId", "createdAt DESC"})
```

Both contain similar fields, but have different leading keys. If the API almost always filters by tenant and sometimes skips status, leading with `tenantId` can serve more variations. If a system-wide dashboard filters by `status` without tenant, leading with `status` may make sense.

The order in which conditions are written in `WHERE` does **not** determine index order; the order in `fields` defines the composite index structure.

### 4.3. `@CompositeQueryIndexes` and Multiple Declarations

When an entity has multiple query patterns, Spring Data Couchbase provides `@CompositeQueryIndexes` as a container for multiple `@CompositeQueryIndex` entries; `@CompositeQueryIndex` is also repeatable directly on the class.

Example with two query patterns:

```java
@Document
@CompositeQueryIndex(
    name = "ix_orders_tenant_status_created",
    fields = {"tenantId", "status", "createdAt DESC"}
)
@CompositeQueryIndex(
    name = "ix_orders_tenant_customer_created",
    fields = {"tenantId", "customerId", "createdAt DESC"}
)
public class SalesOrder {
    // Entity fields and @Id omitted.
}
```

Repeatable annotations keep code readable, but **you should not add an index for every repository method**. Every index adds storage, Index Service resources, and update work when documents change. Group query patterns that can share a composite index and measure effectiveness before deciding on index count.

## 5. Enabling Automatic Index Management: A Required Step

### 5.1. Not Enabled Automatically by Default

Spring Data Couchbase documents that automatic index creation from annotations is **disabled by default**. If an entity has:

```java
@QueryIndexed
private String customerId;
```

but the application has not enabled index creation, the annotation is just metadata on the Java class. You cannot conclude an index exists merely because the application compiles and starts cleanly.

### 5.2. Configuration When Using `AbstractCouchbaseConfiguration`

In a configuration class **extending** `AbstractCouchbaseConfiguration` that already provides the necessary connection/bucket settings, you can override:

```java
import org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CouchbaseConfiguration extends AbstractCouchbaseConfiguration {

    // Other required Couchbase configuration overrides
    // (connection string, credentials, bucket name...) omitted.

    @Override
    protected boolean autoIndexCreation() {
        return true;
    }
}
```

This is an **illustrative snippet**, not a standalone runnable configuration class since mandatory connection methods are omitted. When using Spring Boot autoconfiguration or custom configuration, identify **the active configuration class** before deciding where to override. Declaring an extra `AbstractCouchbaseConfiguration` class can conflict with existing configuration.

Verification checklist:

1. Check whether the project's Spring Data Couchbase version supports both annotations and the `autoIndexCreation()` hook.
2. Enable index creation in the **active configuration**, only in environments where permitted.
3. Ensure the service account has privileges to create indexes, the target bucket/scope/collection exists, and the cluster runs the required services.
4. Start the application; inspect index logs and any build/authorization errors that appear.
5. Query `system:indexes` and run `EXPLAIN` to prove the index was genuinely created and can serve SQL++.

**Important distinction:** `autoIndexCreation() == true` only enables *metadata processing*. It does not guarantee every query has an optimal index, every index is already `online`, or annotation edits automatically migrate old index structures as desired.

### 5.3. Recommendations by Environment

| Environment | Approach |
| --- | --- |
| Learning, local experiments | Can enable auto index creation to observe annotation behavior |
| Shared development | Enable selectively; inspect created indexes, avoid name collisions and build cost |
| Staging | Run the same index creation process as production; measure query plans and write impact |
| Production | Typically manage DDL via scripts/migrations and an approved deployment workflow; do not rely on app startup to alter indexes |

When multiple Spring Boot instances boot simultaneously, auto index creation can trigger duplicate creation requests or unwanted DDL work during scaling. Depending on privileges, index states, and existing management tooling, prefer separating **index deployment** from application instance scaling in critical environments.

## 6. Where Annotations Stop and Manual SQL++ Takes Over

Both annotations support declaring indexes from **fields** and **field lists**. They are not a full DDL language covering every Couchbase capability.

| Need | `@QueryIndexed` / `@CompositeQueryIndex` | Approach When Deep Control Is Needed |
| --- | --- | --- |
| Single-field index | Fits supported mechanism | SQL++ `CREATE INDEX` if managing via migrations |
| Composite index with multiple fields and order | `@CompositeQueryIndex(fields = {...})` | SQL++ to control name, keys, status, and rollout plan |
| Descending index | `direction` or field string with `DESC` | Verify generated DDL and optimizer choice |
| Partial index `WHERE _class = ...` / `status = ...` | Neither annotation has a dedicated `WHERE` attribute | Create index with SQL++ `CREATE INDEX ... WHERE ...` |
| Array index `DISTINCT ARRAY ... FOR ... IN ... END` | No dedicated annotation API for array expressions as a full DDL model | Create and test array indexes with SQL++ |
| Expression indexes, covering, and advanced tuning | Expressiveness depends on `fields` strings and version; do not assume full coverage | Manage DDL, `EXPLAIN`, and metrics |
| Renaming, replacing, or dropping old indexes | Do not rely on annotation edits to infer a full migration plan | Migration scripts with dependency checks and rollback plan |

Example partial index by entity type and business status:

```sql
CREATE INDEX ix_open_orders_by_tenant_created
ON `commerce`.`sales`.`orders`(
    `tenantId`, `createdAt` DESC
)
WHERE `_class` = "salesOrder"
  AND `status` = "OPEN";
```

This is appropriate DDL to place in an index management tool if the workload focuses on `OPEN` orders and queries actually include matching predicates. This index differs from a full composite index `(tenantId, status, createdAt DESC)`: it stores only documents matching `_class = "salesOrder" AND status = "OPEN"`.

Conditional indexes are especially sensitive to **the actual SQL++ sent**. If a repository generates `status = $2`, the optimizer may not deduce that the parameter is always `OPEN` for prepared queries; check `EXPLAIN` in the real runtime context. Simple annotations do not solve this on their own.

## 7. Connecting Annotations to Repository Queries

### 7.1. From Method Name to SQL++

Illustrative repository:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    List<SalesOrder> findByCustomerId(String customerId);

    List<SalesOrder> findByTenantIdAndStatusOrderByCreatedAtDesc(
        String tenantId, String status
    );
}
```

Index connection:

- `findByCustomerId`: single-field index on `customerId` is the first candidate, though if extra entity type or tenant conditions exist, check `EXPLAIN`.
- `findByTenantIdAndStatusOrderByCreatedAtDesc`: composite index `(tenantId, status, createdAt DESC)` is a candidate if the app always filters both equality keys and wants newest first.
- Inherited `findById`: typically uses KV and needs no SQL++ index for IDs.

A derived repository method does not automatically pick an index just because the Java entity has `@CompositeQueryIndex`. The Query Service chooses an access path based on the emitted SQL++ and indexes **that actually exist and are ready**.

### 7.2. `@Query` and Entity Mapping Conditions

Example explicitly writing a query for top 20 orders:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenantId = $1 AND status = $2 " +
           "ORDER BY createdAt DESC LIMIT 20")
    List<SalesOrder> findRecentByTenantAndStatus(
        String tenantId, String status
    );
}
```

`#{#n1ql.selectEntity}` selects fields/metadata needed for entity mapping, while `#{#n1ql.filter}` adds the mapping's entity type discriminator condition. Positional parameters `$1`, `$2` pass query values safely.

A `_class` condition can prevent an index from covering the query or require an extra filter/`Fetch` step. Do not assume `@Query` needs no fetch just because annotations created an index: inspect the actual projection and conditions.

### 7.3. `CouchbaseTemplate` and Reactive APIs

`CouchbaseTemplate` lets you build conditional queries and map results. When the execution path sends SQL++ to the Query Service, indexes created by annotations and indexes created by manual DDL are evaluated identically by the optimizer.

Similarly, `ReactiveCouchbaseRepository` and reactive APIs change how the application coordinates I/O, not the need for good SQL++ indexes. A `Flux<SalesOrder>` does not make an unselective index scan cheaper. Prioritize proper `WHERE`/`ORDER BY`/projections/indexes before benchmarking reactive throughput under load.

## 8. Mapping, Scope, and Field Names: Verify the Real Model

### 8.1. Java Field Names May Differ from JSON Keys

Example:

```java
import org.springframework.data.couchbase.core.mapping.Field;

@Field("created_at")
private String createdAt;
```

`@Field` maps a Java property to a different JSON name. However, since `@CompositeQueryIndex(fields = {...})` takes **strings** describing keys, verify how your framework version resolves mapping and what final key is created in Couchbase.

Do not assume `fields = {"createdAt DESC"}` definitely indexes `created_at` in every version. Inspect `index_key` in `system:indexes` and run `EXPLAIN` with the actual SQL++:

```sql
SELECT o.created_at
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A"
ORDER BY o.created_at DESC
LIMIT 20;
```

If key mapping mismatches, the index exists yet may go unused. When you need absolute control over target JSON expressions, write SQL++ DDL directly against the verified schema.

### 8.2. Bucket, Scope, and Collection Must Match

The entity is mapped with `@Scope("sales")` and `@Collection("orders")`. The bucket is typically configured in the Couchbase configuration class or repository operations mapping. If your environment has:

```text
commerce.sales.orders
commerce.archive.orders
commerce.sales.order_events
```

then an index on `commerce.sales.orders` will not help queries against `commerce.archive.orders`. After enabling auto-index, check that the index was created on the **exact target keyspace**, not just by searching for the index name cluster-wide.

### 8.3. Entity Type Field `_class` and `@TypeAlias`

If a collection mixes multiple document types, Spring Data may filter by discriminator. `@TypeAlias("salesOrder")` may control the stored type metadata value. Verify both:

1. Which type discriminator field and value appear in actual documents?
2. What type predicate does derived repository/`@Query` SQL++ emit?

Field index annotations do not replace type mapping. If queries filter strictly by `_class`, you may need a composite/partial index via manual DDL based on `EXPLAIN` results.

## 9. Verifying Four States: Code, Index, Plan, Performance

### 9.1. State A — Declared in Java

Check that the class is scanned by Spring Data and contains:

```java
@CompositeQueryIndex(
    name = "ix_orders_tenant_status_created",
    fields = {"tenantId", "status", "createdAt DESC"}
)
```

Do **not** conclude from this code alone that the index exists.

### 9.2. State B — Index Actually Exists and Is Ready

Run SQL++:

```sql
SELECT name, state, is_primary, index_key, condition
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders";
```

Compare the name, expressions, and key order; check `state = "online"` or the equivalent available state in your version. A creation request being accepted does not mean building has finished, especially on large collections.

### 9.3. State C — Query Service Selects the Index

Run:

```sql
EXPLAIN
SELECT META(o).id AS orderId,
       o.tenantId, o.status, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Inspect the plan:

| Component | What to Check |
| --- | --- |
| `IndexScan` / `IndexScan3` | Is the chosen index the expected one? |
| `spans` / ranges | Does it narrow by both `tenantId` and `status`? |
| `Fetch` | Does it need to read original JSON for `total` or entity mapping conditions? |
| `Order` | Does sorting happen outside the index? |
| `covers` | Does the index cover the desired projection? |
| `Limit` | Is the result limit pushed down early? |

There is no rule that the optimizer must pick the newest index or one named after a repository method. Another index may fit better based on cost, conditions, or statistics.

### 9.4. State D — The Query Is Actually Fast and Worth Maintaining

`EXPLAIN` shows the plan, not real measurements. On representative data, use Query Profile/metrics to inspect:

- Index entries scanned compared to rows returned.
- Documents fetched, sort time, and query cost.
- Latency under realistic load, especially p95/p99.
- Index size, Index Service CPU/memory, and write impact.

If the new index does not improve enough, keeping it still incurs operational cost. Adjust key order, projection, or DDL management approach according to the workload.

## 10. Practical Choice: Annotations or DDL Migrations?

### 10.1. When Trying Annotations Fits Well

A sample project quickly needs an index on `customerId` and a composite index on `tenantId + status + createdAt`, and the local environment permits auto-creation. Placing `@QueryIndexed` and `@CompositeQueryIndex` near the entity helps learners see the link between **data** and **SQL++ patterns**.

Use this approach to:

1. Explore the Spring Data Couchbase API.
2. Spin up isolated test environments.
3. Observe annotation metadata turning into real indexes.
4. Cross-check indexes against `EXPLAIN`.

### 10.2. When to Manage Indexes via Migrations/Scripts

When you need partial indexes, array indexes, multi-field/complex expression indexes, specialized covering indexes, per-environment rollouts, or version-controlled DDL, a tested SQL++ process is usually clearer.

Example managed index:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    `tenantId`, `status`, `createdAt` DESC
);
```

Deployment processes must prevent name collisions and unintended duplicates, monitor builds, measure impact on Query/Index Services, and verify query migration before dropping old indexes. Never simply edit an annotation and expect old indexes to be cleanly replaced or dropped automatically.

### 10.3. Do Not Manage the Same Index from Two Conflicting Sources

If production uses SQL++ migrations to control index names and structures, be careful about also enabling `autoIndexCreation()` with differently structured annotations. Two sources describing the same goal can cause confusion over which index is active, its name, and when it is created. Agree on one **primary source of truth** and monitor for drift between source code and the Couchbase cluster.

## 11. Write Performance, TTL, CAS, Transactions, and Consistency

### 11.1. Adding Indexes Means Adding Maintenance Work

When inserting, updating, or deleting documents, Couchbase must maintain affected GSIs. Annotations make declaring indexes convenient, yet the resulting indexes consume storage, Index Service memory/CPU, and update work identically to indexes created via SQL++.

With many entities, putting `@QueryIndexed` on every field and adding many `@CompositeQueryIndex` declarations can multiply index count rapidly. Changing an order's `status` from `OPEN` to `PAID` forces indexes keyed on `status` to reflect that mutation. Avoid an unmeasured "index every field" strategy.

### 11.2. TTL Does Not Make Index Annotations Manage Data Lifecycles

TTL is a document expiration mechanism. When documents expire, related indexes must reflect that they are no longer valid, yet `@QueryIndexed` and `@CompositeQueryIndex` are **not** TTL configuration annotations and do not make documents expire faster.

If an API queries "orders from the last 7 days," design an appropriate timestamp field, range filter, and index; TTL can be chosen separately if the business genuinely wants automatic document deletion after a lifetime.

### 11.3. CAS and Transactions Solve Write Problems

**CAS** detects concurrent update conflicts on a document; **transactions** ensure atomicity and consistency across an operation scope via Couchbase's transaction protocol. Neither automatically creates composite indexes matching SQL++ patterns, nor do index annotations replace CAS or transactions.

When querying recently written data via SQL++, account for asynchronous GSI updates. After `repository.save(order)` succeeds, `findByTenantIdAndStatus(...)` may still temporarily miss the new mutation under default scan consistency.

| Common Scan Consistency Level | Meaning |
| --- | --- |
| `NOT_BOUNDED` | Query does not wait for indexes to catch up with prior mutations; typically lower latency, though results may be temporarily stale |
| `REQUEST_PLUS` | Waits for indexes to catch up with relevant mutations up to query time; fresher results, though wait time can increase |

Index annotations control **which access path can be built**; scan consistency controls **how fresh data is when the Query Service reads an index**. If you already know the document ID to read back, KV `findById` is usually better than a SQL++ query just to confirm one record.

### 11.4. Reactive APIs Do Not Bypass Index Design

`ReactiveCouchbaseRepository` or reactive `CouchbaseTemplate` APIs handle I/O asynchronously, yet SQL++ queries still execute on the Query Service/Index Service. Indexes created by annotations or scripts share the exact same key, consistency, and scan-cost constraints. Prioritize suitable `WHERE`/`ORDER BY`/projections/indexes before evaluating reactive throughput under load.

## 12. Common Errors and How to Handle Them

| Symptom | Possible Cause | How to Check and Fix |
| --- | --- | --- |
| Added `@QueryIndexed` but no index appears | Auto index creation disabled; entity not scanned; missing privileges | Check active `autoIndexCreation()`, bootstrap, logs, and `system:indexes` |
| Index exists but queries do not use it | Condition misses leading key, query includes `_class`, or optimizer picks another index | Inspect actual SQL++ and `EXPLAIN` |
| `@CompositeQueryIndex` exists yet query still sorts | Field order in `fields` is incompatible with `ORDER BY` | Check `Order` operator, try adjusting key design |
| Query Workbench is fast, repository is slow | Repository selects full entity or adds a type filter | Compare `SELECT`, `WHERE`, and actual parameters from the app |
| Used `@Field("created_at")` but index has wrong key | JSON mapping and `fields` string mismatch | Check `index_key` and test `EXPLAIN` with actual JSON field |
| Duplicate index names or creation errors when multiple instances start | Concurrent auto-creation or conflict with management scripts | Check logs and DDL; designate one source of truth for index management |
| Index exists but `state` is not `online` | Build not finished yet | Wait for or troubleshoot build; do not mark index ready prematurely |
| Query for `OPEN` orders still scans too much | Needs a partial index with fixed predicate or different filter keys | Design DDL from workload, measure scan/`Fetch` |
| Reading stale data immediately after `save` | Asynchronous GSI updates and scan consistency | Choose appropriate consistency level, or KV read by ID |
| Added many annotations and writes slowed down | Too many indexes to update | Measure Index Service resources and drop redundant indexes via change control |

## 13. Practice Exercise: From Annotations to Query Plans

Goal: create two experimental indexes on `commerce.sales.orders`, then confirm whether Spring Data queries actually use them.

### Step 1 — Declare the Entity

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.index.QueryIndexed;
import org.springframework.data.couchbase.core.index.CompositeQueryIndex;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
@CompositeQueryIndex(
    name = "ix_practice_orders_tenant_status_created",
    fields = {"tenantId", "status", "createdAt DESC"}
)
public class SalesOrder {
    @Id
    private String id;
    @QueryIndexed(name = "ix_practice_orders_customer")
    private String customerId;
    private String tenantId;
    private String status;
    private String createdAt;
    private long total;

    // Constructors, getters and setters omitted.
}
```

### Step 2 — Intentionally Enable Index Creation

In the Couchbase configuration active in your practice environment, enable:

```java
@Override
protected boolean autoIndexCreation() {
    return true;
}
```

Start the application configured with the connection, index-creation privileges, and required collection. Avoid testing directly on a production cluster managed by DDL scripts.

### Step 3 — Verify Index Structure

```sql
SELECT name, state, index_key, condition
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders";
```

Record: which indexes were created? Does the composite index `index_key` have all three keys in the expected order? Do JSON field names match the application's mapping? Are the indexes `online`?

### Step 4 — Run `EXPLAIN` on Two Queries

```sql
EXPLAIN
SELECT META(o).id AS orderId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.customerId = "C-42";

EXPLAIN
SELECT META(o).id AS orderId, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "T-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Observe which index the optimizer chooses, scan range limits, and whether `Fetch` or `Order` appears. Next, remove the `tenantId` condition from the second query and test again to observe the impact of the **leading key**.

### Step 5 — Check Real Repository Queries

Invoke the methods:

```java
repository.findByCustomerId("C-42");
repository.findByTenantIdAndStatusOrderByCreatedAtDesc("T-A", "PAID");
```

Enable query logging appropriate for your application version to see the emitted SQL++. Compare it with your hand-written `EXPLAIN` queries, especially `_class` conditions and projections. Whenever the real SQL++ differs from the example, prioritize analyzing the real SQL++.

### Step 6 — Make a Deployment Decision

Compare the benefits and costs of both indexes; check whether either overlaps with indexes already managed by migrations. If the application needs partial indexes, array indexes, or specialized covering indexes, propose controlled manual DDL.

### Self-Check Questions

1. Why is placing `@QueryIndexed` on `customerId` not enough to claim Couchbase has the corresponding index?
2. How do `@QueryIndexed` and `@CompositeQueryIndex` differ in placement and attributes?
3. In `fields = {"tenantId", "status", "createdAt DESC"}`, why does the order of the three elements matter more than the order of `AND` conditions in a query?
4. Why does `findById` usually not need a SQL++ index even though the entity has `@Id`?
5. When a class uses `@Field("created_at")`, what must you verify before trusting that an index on `createdAt` was created properly?
6. Why is automatic index creation suitable for local/dev yet requires tighter control in production?
7. If you need an index `WHERE status = "OPEN"`, do either of the two annotations in this lesson have an attribute to declare a `WHERE` predicate directly?
8. Why are `EXPLAIN` and metrics still necessary even after an index has been created from Java annotations?
9. Can index annotations replace CAS, transactions, TTL, or scan consistency?

## 14. Reference Documentation for Version-Specific API Checks

- [Spring Data Couchbase — Couchbase repositories, Automatic Index Management section](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): annotation placement, composite index examples, and how to enable `autoIndexCreation()`.
- [`QueryIndexed` Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/index/QueryIndexed.html): `name` and `direction` attributes.
- [`CompositeQueryIndex` Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/index/CompositeQueryIndex.html): `fields` and `name` attributes, repeatability.
- [`CompositeQueryIndexes` Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/index/CompositeQueryIndexes.html): container annotation holding multiple composite indexes.
- [`AbstractCouchbaseConfiguration` Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/config/AbstractCouchbaseConfiguration.html): `autoIndexCreation()` hook in configuration classes.

These examples are written for **Spring Data Couchbase versions that support the APIs above**. Before applying them to a specific project, check your dependency version, repository/mapping configuration, and actual indexes in Couchbase.

**Conclusion:** `@QueryIndexed` and `@CompositeQueryIndex` let you describe secondary indexes directly in the Spring Data Couchbase model, but they only create indexes when **automatic index management is enabled and active in a supported configuration**. To use them properly, choose fields and composite index key order from actual SQL++, verify indexes are created on the right collection, inspect `EXPLAIN`, and measure read/write costs. For advanced requirements or production environments, managing indexes with SQL++ and controlled rollout workflows generally provides clearer operability.
