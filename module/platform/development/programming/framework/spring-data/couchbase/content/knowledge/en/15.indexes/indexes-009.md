# Managing Indexes per Scope and Collection in Spring Data Couchbase

A Spring Data Couchbase application may use the same bucket to store orders, customers, events, and historical data. Those documents are often separated into multiple **scopes** and **collections**. When a repository query runs slowly or reports no matching index, checking "does the bucket have an index?" is not enough: **SQL++ indexes are defined on a specific keyspace**, so you must know the exact collection the query reads.

This lesson belongs to the **Indexes** chapter of the **SPRING_DATA_COUCHBASE** module, focusing on managing indexes per bucket/scope/collection when building the access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++. Decisions about where indexes are placed also impact performance, access permissions, deployability, operations, TTL handling, CAS, transactions, and reactive API choices.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of **bucket**, **scope**, **collection**, and **document ID**; identify the exact keyspace the Query Service actually queries.
2. Write SQL++ `CREATE INDEX`, `CREATE PRIMARY INDEX`, and `EXPLAIN` using full collection paths.
3. Use `system:indexes` to inspect indexes by the triple `bucket_id`, `scope_id`, `keyspace_id`, avoiding confusion between same-named collections.
4. Map Spring Data Couchbase entities/repositories to the right scope and collection, while distinguishing SQL++ queries from KV operations by document ID.
5. Organize the index lifecycle from development to production: permissions, DDL versioning, data migration ordering, build status, query verification, retiring old indexes, and cost monitoring.

## 2. What Boundaries Do Bucket, Scope, and Collection Define?

Couchbase organizes data in this hierarchy:

```text
Cluster
└── bucket: commerce
    ├── scope: sales
    │   ├── collection: orders
    │   ├── collection: order_events
    │   └── collection: customers
    └── scope: archive
        ├── collection: orders
        └── collection: order_events
```

In this example:

| Component | Meaning | Value |
| --- | --- | --- |
| Bucket | Storage and resource organization unit with associated policies | `commerce` |
| Scope | Namespace grouping collections to organize data domains and management boundaries | `sales`, `archive` |
| Collection | Independently accessed set of documents within a bucket/scope | `orders`, `order_events` |
| Document ID | Key identifying a document **within a collection** | `order::1001` |

Full paths of the two order collections:

```text
commerce.sales.orders
commerce.archive.orders
```

They share the **same collection name**, yet are **two distinct keyspaces**. Both can hold a document with ID `order::1001` because the KV key namespace belongs to each collection; that does not make them the same document.

**Consequence for indexes:** An index on `commerce.sales.orders` does not index documents in `commerce.archive.orders`, even if their JSON structures are identical. Nor does creating an index on `commerce.sales.orders` automatically apply to every collection in the `sales` scope.

> In Couchbase SQL++, when referring to an index for a feature, always state **which collection the index belongs to**, rather than saying "an index in the commerce bucket."

### 2.1. Relationship with the Default Collection

Buckets in the collections model have a default scope and collection named `_default`. Example of a full keyspace path:

```sql
SELECT META(d).id AS id
FROM `commerce`.`_default`.`_default` AS d
LIMIT 10;
```

Legacy applications may query a bucket while implicitly targeting the default collection, whereas newer applications use `commerce.sales.orders`. Never assume both point to the same data: before migrating repositories or creating indexes, verify **the actual keyspace** used by the SDK/framework and your deployed Couchbase version.

## 3. Documents and Three Query Patterns in One Application

Suppose an active order in `commerce.sales.orders` has ID `order::1001`:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "customerId": "C-42",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "total": 1500000
}
```

An event in `commerce.sales.order_events` has ID `event::3001`:

```json
{
  "_class": "orderEvent",
  "tenantId": "TENANT-A",
  "orderId": "order::1001",
  "eventType": "PAYMENT_CONFIRMED",
  "eventTime": "2026-11-20T08:16:00Z"
}
```

An archived order in `commerce.archive.orders` may have the same structure as an active order, yet queries read from the historical keyspace. In these examples, timestamp fields use normalized UTC ISO-8601 strings; projects using `Instant` and converters must check the real JSON value before building range or sort indexes.

Three query goals:

**A — List active orders for a tenant by status:**

```sql
SELECT META(o).id AS orderId, o.status, o.createdAt, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

**B — List events for an order:**

```sql
SELECT META(e).id AS eventId, e.orderId, e.eventType, e.eventTime
FROM `commerce`.`sales`.`order_events` AS e
WHERE e.orderId = "order::1001"
ORDER BY e.eventTime DESC;
```

**C — Look up orders in the archive scope:**

```sql
SELECT META(o).id AS orderId, o.status, o.createdAt
FROM `commerce`.`archive`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
ORDER BY o.createdAt DESC
LIMIT 20;
```

Although all three queries live in bucket `commerce`, they read **three different collections**. A composite index on `tenantId` and `createdAt` in collection A does not help B or C.

## 4. Creating Indexes on the Right Collection with SQL++

### 4.1. Full Keyspace Path

Common design syntax:

```sql
CREATE INDEX index_name
ON `bucket_name`.`scope_name`.`collection_name`(
    field1, field2
);
```

In deployment DDL, prefer full keyspace paths to avoid depending on the current **query context**. Backticks surrounding bucket/scope/collection names quote identifiers in SQL++; this is especially helpful if names match reserved words or contain characters needing escaping.

Indexes for the three cases above:

```sql
-- A: active orders
CREATE INDEX ix_sales_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    `tenantId`,
    `status`,
    `createdAt` DESC
);

-- B: order events
CREATE INDEX ix_sales_events_order_time
ON `commerce`.`sales`.`order_events`(
    `orderId`,
    `eventTime` DESC
);

-- C: archived orders
CREATE INDEX ix_archive_orders_tenant_created
ON `commerce`.`archive`.`orders`(
    `tenantId`,
    `createdAt` DESC
);
```

Index names here are chosen to clearly identify environment/domain, yet **the keyspace in the `ON` clause** is what determines which documents are indexed. Never rely only on a name containing `archive` or `sales`; names are just team conventions.

### 4.2. Primary Indexes Also Belong to a Specific Keyspace

To experiment with general SQL++ queries in a development environment:

```sql
CREATE PRIMARY INDEX ix_sales_orders_primary
ON `commerce`.`sales`.`orders`;
```

This primary index belongs to **collection `sales.orders`**, not to every collection in scope `sales` or every scope in bucket `commerce`. Do not create primary indexes everywhere just to "make every query run" in production: it can cause queries lacking proper secondary indexes to scan huge numbers of documents.

**Distinct from primary index:** `findById("order::1001")` by document ID normally uses the KV path; it needs neither a SQL++ primary index nor a secondary index. Adding `@Id` to a Java entity also does not automatically require creating a SQL++ primary index.

### 4.3. One Scope Does Not Mean One Shared Index

You might wish to create one index for every collection containing `tenantId` under scope `sales`. Couchbase does not let a single `CREATE INDEX` automatically span all collections. Instead:

1. List the exact collections whose queries need indexes.
2. Write corresponding DDL for each keyspace.
3. Create and verify per collection.
4. Validate queries from repositories/templates for each document type.

You should not necessarily create identical indexes on every collection: `orders` needs `(tenantId, status, createdAt)`, whereas `order_events` may need `(orderId, eventTime)`. Design around **each collection's queries and data characteristics**, not a "scope-wide template index."

## 5. Query Context and Relative Paths

SQL++ has a query context mechanism that resolves relative keyspace names against a selected bucket/scope. Thus a statement like:

```sql
SELECT META(o).id AS id, o.status
FROM orders AS o
WHERE o.status = "PAID";
```

is interpreted according to the active context. If the context is `commerce.sales`, the target is `commerce.sales.orders`; if the context switches to `commerce.archive`, the exact same name `orders` points to a different collection.

This easily causes confusion in:

- Manual SQL++ executed in Query Workbench.
- `Cluster.query(...)` calls via the Java SDK, where query context is part of execution options.
- Dynamic queries built by services or `CouchbaseTemplate`.
- Migration scripts using relative collection names.

**Recommendation:** For DDL/migrations and when investigating failing queries, prefer **three-part names** `bucket.scope.collection` in SQL++ so there is zero ambiguity about which collection is queried. If an application intentionally uses query context, document, test, and monitor that configuration explicitly.

Never conclude "the index is missing" from a relative SQL++ statement without verifying which query context it ran in.

## 6. Inspecting the `system:indexes` Catalog by Bucket, Scope, and Collection

A common operational mistake: an index check returns `ix_orders_tenant_created`, so the team assumes the index is ready—when that index actually lives in a **different scope**. To avoid mix-ups, filter the catalog by the full keyspace.

### 6.1. Inspecting a Specific Collection

```sql
SELECT name,
       state,
       is_primary,
       index_key,
       condition,
       bucket_id,
       scope_id,
       keyspace_id
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders";
```

Reading each field:

| Catalog Field | Purpose |
| --- | --- |
| `bucket_id` | Confirms which bucket the index belongs to |
| `scope_id` | Confirms the specific scope |
| `keyspace_id` | Confirms the specific collection |
| `name` | Index name used to locate it in plans/status |
| `state` | Build/readiness state; typically needs `online` to serve queries |
| `is_primary` | Distinguishes primary indexes from secondary indexes |
| `index_key` | List of key expressions in actual order |
| `condition` | Partial index predicate, if any |

Note when running catalog queries: metadata permissions, Couchbase version, and cluster topology can affect what is visible; if a query lacks privileges, check the account and permissions rather than concluding the index does not exist.

### 6.2. Inspecting Same-Named Collections Across Two Scopes

```sql
SELECT bucket_id, scope_id, keyspace_id, name, state, index_key
FROM system:indexes
WHERE bucket_id = "commerce"
  AND keyspace_id = "orders"
  AND scope_id IN ["sales", "archive"];
```

Omitting `scope_id` from the filter can cause an index row for `archive.orders` to be mistaken for an index on `sales.orders`. In multi-bucket or multi-environment systems, record cluster/environment in inspection logs alongside these metadata fields.

### 6.3. Comparing Actual Definition Against Expected DDL

After creating an index, verify:

- Right keyspace? `commerce.sales.orders` or `commerce.archive.orders`?
- Right index name? Are there similar indexes left over from an earlier deployment?
- Right `index_key` order? For example, `tenantId, status, createdAt DESC`.
- Any unexpected `condition` predicate? It could exclude some documents.
- Is the index `online`? If not, diagnose the build process.

An accepted index creation command **does not guarantee** the index is already online and immediately usable by the optimizer, especially on large collections.

## 7. Which Collection Does Spring Data Couchbase Map an Entity To?

### 7.1. Entity for Active Orders

Mapping example:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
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
    private String tenantId;
    private String customerId;
    private String status;
    private Instant createdAt;
    private long total;

    // Constructors, getters, setters omitted.
}
```

In this illustrative configuration, the bucket is configured in the application's Couchbase configuration class (e.g., `commerce`). `@Scope("sales")` and `@Collection("orders")` define the storage location in Spring Data Couchbase's scope/collection mapping model.

**Do not overlook the bucket in runtime config.** Having `@Scope("sales")` and `@Collection("orders")` on an entity does not by itself prove the repository uses bucket `commerce`; the bucket comes from active configuration/operations mapping.

### 7.2. Entity for Events Lives in a Different Collection

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@TypeAlias("orderEvent")
@Scope("sales")
@Collection("order_events")
public class OrderEvent {
    @Id
    private String id;
    private String tenantId;
    private String orderId;
    private String eventType;
    private Instant eventTime;

    // Constructors, getters, setters omitted.
}
```

This entity is in the **same scope** as `SalesOrder` yet in a **different collection**. Even though both have `tenantId`, an index on `tenantId` created in `orders` does not help queries against `order_events`.

If you have a separate class for archived data, such as `ArchivedOrder` with `@Scope("archive")` and `@Collection("orders")`, its repository targets a different keyspace. When migrating from scope `sales` to `archive`, prepare indexes in both places during the transition window.

### 7.3. Repository Queries and Actual SQL++

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    List<SalesOrder> findByTenantIdAndStatusOrderByCreatedAtDesc(
        String tenantId,
        String status
    );
}
```

Property-based query methods are normally translated into SQL++; the Query Service needs an index on the exact collection mapped by the repository. It may add an entity discriminator condition, such as `_class`, depending on metadata and mapping configuration.

Therefore, when a repository fails to use an index even though hand-written SQL++ can, check:

1. Which entity/class is the repository bound to?
2. What are the actual runtime bucket, scope, and collection?
3. Does the generated SQL++ add a type filter or full-entity projection?
4. Is the index on the exact keyspace and queried JSON fields `online`?

Never infer a keyspace from repository or package names; verify it from configuration and **actual executed queries**.

### 7.4. `@Query` and `CouchbaseTemplate`

A `@Query` example in a repository:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND tenantId = $1 AND status = $2 " +
           "ORDER BY createdAt DESC LIMIT 20")
    List<SalesOrder> findRecentOrders(String tenantId, String status);
}
```

`#{#n1ql.selectEntity}` and `#{#n1ql.filter}` help select fields/metadata for mapping and filter by entity type. They do not auto-create GSIs or replace confirming the query runs against the expected keyspace.

`CouchbaseTemplate` or SQL++ via the Java SDK gives flexible query control. When querying `commerce.archive.orders` instead of `commerce.sales.orders`, the query plan and usable indexes can differ completely even with an identical `WHERE` clause. Explicitly control query context/collection paths in dynamically constructed queries.

### 7.5. Reactive Repositories Do Not Change Collection Boundaries

`ReactiveCouchbaseRepository` and reactive templates enable asynchronous I/O and backpressure, yet the Query/Index Service still targets the **named keyspace**. A reactive query cannot borrow an index from another collection. If an API reads equivalent data from the archive scope, design dedicated indexes in the archive scope; changing the return type to `Flux` does not bypass that.

## 8. Using `EXPLAIN` to Verify the Index on the Exact Keyspace

Suppose `ix_sales_orders_tenant_status_created` is online in `commerce.sales.orders`. Analyze:

```sql
EXPLAIN
SELECT META(o).id AS orderId,
       o.tenantId, o.status, o.createdAt
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

In the plan, look for:

| Indicator | What to Verify |
| --- | --- |
| Keyspace/scan operator | Is it scanning `commerce.sales.orders`? |
| `IndexScan`, `IndexScan3`, or equivalent operator name | Does the selected index belong to this keyspace or another? |
| `spans` | Does the index narrow by `tenantId` and `status`? |
| `Fetch` | Does the query have to fetch original documents? |
| `Order` | Does `createdAt DESC` reuse index order? |
| `covers` | Does the index contain all fields for the selected projection? |
| `Limit` | Is the result limit pushed down appropriately? |

Operator names and JSON layout can vary across Couchbase versions. Missing an expected index may stem from a different keyspace, incompatible predicates, an index not yet `online`, or the optimizer choosing a lower-cost access path.

Repeat the exact same query, changing `FROM` to:

```sql
EXPLAIN
SELECT META(o).id AS orderId,
       o.tenantId, o.status, o.createdAt
FROM `commerce`.`archive`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.status = "PAID"
ORDER BY o.createdAt DESC
LIMIT 20;
```

This is **a different query in terms of keyspace**, not merely "the same query on different data." `ix_sales_orders_tenant_status_created` on `sales.orders` is not an access path for `archive.orders`. If the archive collection also filters frequently by `status`, you may need to widen the archive index or add another suitable index.

## 9. Creating and Managing per-Collection Indexes in Production

When a system moves from a single shared collection to multiple scopes/collections, treat indexes as part of the **migration and operations plan**, not just a few `CREATE INDEX` lines.

### 9.1. Index Inventory by Keyspace

Maintain an inventory showing **exact keyspace and purpose**:

| Keyspace | Primary Query | Candidate Index | Owner |
| --- | --- | --- | --- |
| `commerce.sales.orders` | Order list by tenant + status, newest | `(tenantId,status,createdAt DESC)` | Order service team |
| `commerce.sales.order_events` | Event history by order ID | `(orderId,eventTime DESC)` | Event service team |
| `commerce.archive.orders` | History by tenant and time | `(tenantId,createdAt DESC)` | Archive/reporting team |

These are **design candidates**, not a mandatory index set. The actual indexes kept should be decided by scan counts, `Fetch`, `Order`, latency, and write overhead for each collection.

### 9.2. Managing DDL by Environment

In local/test, Spring Data Couchbase can create indexes from `@QueryIndexed` or `@CompositeQueryIndex` when `autoIndexCreation()` is enabled on supported versions/configs. In production, it is usually best to manage DDL via migrations or an independent pipeline:

1. Specify DDL version, keyspace name, index name, and dependent queries.
2. Verify the target collection already exists; if not, collection provisioning must precede DDL.
3. Use a deployment account with **index management privileges** on the appropriate scope.
4. Create the index, monitor the build, and confirm usable state.
5. Run `EXPLAIN` on actual SQL++ from repositories/templates.
6. Deploy/enable features reading the new keyspace only after indexes and queries are ready.
7. Monitor post-release; drop old indexes once confirmed no dependencies remain.

Avoid granting index create/drop privileges to every runtime instance solely for startup execution. Exact privileges depend on RBAC configuration and Couchbase version; follow the principle of least privilege.

### 9.3. Create Target Collection Indexes Before Shifting Traffic

An order archival workflow:

```mermaid
flowchart TD
    A["Application currently reads commerce.sales.orders"] --> B["Prepare commerce.archive.orders"]
    B --> C["Create dedicated indexes for archive.orders"]
    C --> D["Wait for indexes online; test EXPLAIN"]
    D --> E["Migrate/copy data in a controlled manner"]
    E --> F["Reconcile document counts, contents, and freshness"]
    F --> G["Enable historical read path to archive.orders"]
    G --> H["Monitor before retiring old read path/indexes"]
```

The exact sequence depends on migration mechanics and SLA requirements; this example illustrates the mindset of **preparing destination indexes before turning on dependent query flows**. After migration, verify that mutations occurring during the transition window were handled properly rather than checking a one-off document count alone.

### 9.4. Code Rollback Differs from Index Rollback

If new code is rolled back, you do not automatically have to drop the newly created index. Batch jobs, other APIs, or other app versions may still use it. Before dropping an index:

- Check active queries and running application versions.
- Confirm whether the optimizer still picks the index or whether it serves a fallback role.
- Weigh temporary retention cost against accidental deletion risk.
- Put removal inside a controlled migration/maintenance task.

Never run `DROP INDEX` based solely on an index name sounding "old"; in multi-scope systems, verify the **exact index path**, collection, and environment.

## 10. Permissions: Scope/Collection Is a Governance Boundary, Not a Global Index Rule

Couchbase supports resource-scoped authorization depending on roles and version. When organizing multiple collections, separate:

- **Document read/write privileges** for the application runtime.
- **SQL++ query privileges** on required resources.
- **Index/DDL management privileges** for deployment tools or operations teams.

Do not assume a service authorized to query `commerce.sales.orders` automatically has permission to create indexes on `commerce.archive.orders`. Nor should you treat an index containing only one collection's documents as a **security boundary**: data access must be controlled via RBAC and business authorization checks.

For multi-tenant applications sharing the `orders` collection, `tenantId = ?` filtering and tenant authorization checks must remain in access logic. A composite index leading with `tenantId` narrows scans; it does **not** replace authorization.

## 11. Same Collection Name, Different Consistency and Lifecycle Needs

### 11.1. Active Collection vs. Archive Collection

`commerce.sales.orders` typically experiences high write/status-update rates; `commerce.archive.orders` may receive more time-range reads and far fewer mutations. Therefore:

| Property | `sales.orders` | `archive.orders` |
| --- | --- | --- |
| Primary queries | Filter status, tenant, newest | Filter tenant, historical time ranges |
| Write rate | Usually more updates | Usually batch ingestion or mostly reads |
| Candidate index strategy | `(tenantId,status,createdAt DESC)` | `(tenantId,createdAt DESC)` |
| Write cost budget | Carefully weigh indexes on frequently changing fields | Consider import/build load and long-term storage |

This table illustrates two workload profiles. If the archive collection also serves heavy `status` reports, it may need extra keys/indexes. Do not mechanically copy every index from the active collection to the archive collection.

### 11.2. TTL

TTL governs document lifetime. When documents expire, the system reflects the change in related indexes. However, **creating an index on a collection does not configure TTL for that collection**, nor does it automatically move data to the archive scope.

If active data is archived before expiration, design:

1. Copy/migration mechanism and reconciliation.
2. When archive reads are allowed to start.
3. Policy rules for deleting/expiring source documents.
4. Suitable independent indexes at the destination.

Avoid treating source deletion and archive indexing as one atomic operation merely because both live in the same bucket. Consistency guarantees depend on the writes, transactions, and sync pipelines implemented by the application.

### 11.3. CAS, Transactions, and Data Sync

CAS detects update conflicts on a single document; transactions handle atomic scopes under supported protocols. Neither creates indexes or replaces identifying the keyspace.

For example, two services updating `order::1001` in `sales.orders` can use CAS to prevent overwrites. Yet `archive.orders` may also hold a document with **the same ID**: that is a separate record in a separate collection requiring its own sync rules. Never assume the source document's CAS is the destination document's CAS.

### 11.4. SQL++ Scan Consistency Still Depends on GSI

After `save(...)` completes, GSI may not yet have caught up with new mutations. This applies independently per collection's indexes:

| Scan Consistency Level | Impact |
| --- | --- |
| `NOT_BOUNDED` | Query does not wait for indexes to catch up with mutations before scanning; results may be temporarily stale |
| `REQUEST_PLUS` | Query waits for indexes to catch up with relevant mutations at query time, improving freshness at potential latency cost |

When copying data to a destination collection, "document written via KV" and "SQL++ query on the destination index sees the document" are **two separate states to check**. Choose scan consistency according to SLAs and read-after-write needs rather than looking only at an index's `online` state.

## 12. Troubleshooting Issues by Keyspace

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Repository reports missing index despite bucket having many indexes | Index lives in a different collection or scope | Filter `system:indexes` by all three: `bucket_id`, `scope_id`, `keyspace_id` |
| Hand-written SQL++ works, repository fails | Different query context, scope/collection mapping, or `_class` filter | Inspect SQL++ emitted by Spring Data and actual keyspace |
| Same index name appears multiple times in cluster-wide reports | Metadata rows belong to different keyspaces | Display bucket/scope/collection in all monitoring tables |
| After moving collections, queries run slower | Destination lacks dedicated indexes or indexes are not `online` yet | Check destination DDL, `EXPLAIN`, and build state |
| Catalog query shows no index | Wrong keyspace filter or insufficient metadata read privileges | Verify filter, account, and privileges |
| `SELECT` by tenant still scans heavily | Index has unsuitable leading key or uses primary scan | Inspect `IndexScan`, `spans`, and data distribution |
| Archive has documents, yet SQL++ search misses them | Destination GSI has not caught up with new data | Check scan consistency and import completion |
| After adding many collections, index costs spike | Copying identical indexes despite different workloads | Build a per-keyspace index inventory and drop unused indexes |
| Accidentally dropped an active index | Confused same-named collections or skipped dependency checks | Enforce full-keyspace reviews and query analysis before removal |

### Troubleshooting Sequence

1. **Identify the query:** SQL++ or KV, from repository, `@Query`, template, or SDK?
2. **Identify the target:** exact cluster/environment, bucket, scope, and collection?
3. **Inspect actual indexes:** which indexes exist on that keyspace? What are their build states and `index_key`?
4. **Read `EXPLAIN`:** is there a matching `IndexScan`, selective spans, and needed `Fetch`/`Order`?
5. **Inspect data:** does the collection contain the expected documents, fields, and discriminators?
6. **Check operations:** are privileges, Index Service quotas/resources, and data freshness healthy?

This workflow separates **targeting the wrong collection** from **misdesigning an index inside the right collection**, which require completely different fixes.

## 13. Practice Exercise: Indexes for Three Independent Collections

Prepare three keyspaces (in an environment permitted to create collections/indexes):

```text
commerce.sales.orders
commerce.sales.order_events
commerce.archive.orders
```

Assume each collection holds sample documents matching the structures in section 3.

### Step 1 — Write a Query Inventory

| Screen | Primary Query | Keyspace |
| --- | --- | --- |
| Active orders list | `tenantId = ? AND status = ? ORDER BY createdAt DESC` | `commerce.sales.orders` |
| Single order timeline | `orderId = ? ORDER BY eventTime DESC` | `commerce.sales.order_events` |
| Historical orders list | `tenantId = ? ORDER BY createdAt DESC` | `commerce.archive.orders` |

Define matching indexes with key order and sort directions. Then create all three indexes via SQL++ as shown in section 4, in a test environment.

### Step 2 — Inspect Metadata per Keyspace

```sql
SELECT bucket_id, scope_id, keyspace_id,
       name, state, index_key
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id IN ["sales", "archive"]
  AND keyspace_id IN ["orders", "order_events"];
```

Results may include other pre-existing indexes in the environment. Filter/match by the **keyspace triple**, not by `name` alone. Wait for available status before testing dependent queries.

### Step 3 — Use `EXPLAIN` to Compare

Run `EXPLAIN` for the three SQL++ statements in section 3. Record index names, scan ranges, and presence of `Fetch`/`Order`. Next, intentionally change `FROM commerce.sales.orders` to `FROM commerce.archive.orders` in one query and explain why the selected index may differ.

### Step 4 — Compare Spring Data Mapping with SQL++

Write/inspect `SalesOrder` with `@Scope("sales")`, `@Collection("orders")` and the event entity with `@Scope("sales")`, `@Collection("order_events")`. Invoke repository queries filtering on `tenantId`/`orderId`, inspect the actual SQL++, and confirm the right collections are targeted.

If a hand-written SQL++ layer uses relative query context while Spring Data uses mapped keyspaces, verify both before blaming the index. When reading archive data, configure the appropriate entity/operations mapping or query `commerce.archive.orders` explicitly.

### Step 5 — Draft a Safe Rollout Plan

Write a short plan to move 6 months of older orders from `sales.orders` to `archive.orders`. Your plan must specify:

1. Preparing indexes on `archive.orders`.
2. Copy/migration mechanics, integrity checks, and mutations occurring during migration.
3. When APIs are allowed to read the archive and what consistency level is needed.
4. Rollback handling if the new queries miss SLA targets.
5. Prerequisites before dropping source indexes or deleting source documents.

### Self-Check Questions

1. Why can't an index on `commerce.sales.orders` serve `commerce.archive.orders` even though both collections are named `orders`?
2. Can document ID `order::1001` exist in two different collections? How does that relate to KV lookups?
3. Why should queries against `system:indexes` filter by `bucket_id`, `scope_id`, and `keyspace_id`?
4. What does a SQL++ query using `FROM orders` depend on to determine which collection to read?
5. When a repository fails with a missing-index error while Query Workbench succeeds, which details should you compare?
6. Why do `@Scope` and `@Collection` not create indexes automatically, and why does `@Id` not imply a SQL++ primary index?
7. Once new data is copied to the archive collection, why might a `NOT_BOUNDED` SQL++ query not see it immediately?
8. Why should you retain the old scope's index while two application versions run side by side?

## 14. Summary

Index management in Spring Data Couchbase must start with the question: **"Which bucket, scope, and collection is this query running against?"** A SQL++ index is a resource bound to a specific keyspace: same-named collections in two scopes have separate indexes, and different collections in the same scope do not share indexes.

Map entities and repositories to the exact storage location, write DDL with full keyspace paths, inspect `system:indexes` across all three levels, verify scan paths with `EXPLAIN`, and organize migrations, index builds, and monitoring per collection. This discipline helps **SPRING_DATA_COUCHBASE** applications use repositories and `CouchbaseTemplate` effectively while safely managing permissions, write costs, TTL, CAS, transactions, consistency, and reactive APIs in multi-collection systems.
