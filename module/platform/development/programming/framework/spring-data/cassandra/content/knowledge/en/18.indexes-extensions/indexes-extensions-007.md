# Materialized Views and Comparison with Application-Maintained Query Tables

Apache Cassandra encourages **query-driven data modeling**. A single business entity may be stored in multiple shapes: a lookup table by ID, a listing table by tenant, or a table for the newest records in a day. Two common ways to add supplementary access paths are Cassandra-maintained **materialized views (MVs)** and **query tables** maintained directly by the application or a data pipeline.

Both solutions let you read data by a different key, yet they are **not equivalent** in key structure, data control, consistency, write cost, recoverability, and operations. This lesson belongs to the **Indexes and Extensions** chapter of the **SPRING_DATA_CASSANDRA** module, connecting directly to `CassandraRepository`, `CassandraTemplate`, `CqlTemplate`, entity mapping, and CQL queries.

> **Version boundary:** Whether materialized views can be enabled, support status, schema restrictions, and synchronization mechanics differ across Apache Cassandra versions and managed Cassandra services. Do not assume MVs are enabled or recommended for every production cluster. Before deploying, verify the **version, documentation, configuration, and support policy** of your specific system. The examples below use CQL MV syntax common in Apache Cassandra.

## 1. Why Can One Table Not Serve Every Query?

Consider an order service with primary table `orders_by_id`. Its main query is "find the order with `order_id`":

```sql
-- Assume the commerce keyspace has been created with a suitable replication strategy.
CREATE TABLE commerce.orders_by_id (
    order_id uuid PRIMARY KEY,
    tenant_id text,
    order_day date,
    created_at timestamp,
    status text,
    total_amount decimal
);
```

This table is optimized for:

```sql
SELECT *
FROM commerce.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

However, the product also wants to:

1. "List **all orders for tenant `shop-42`**."
2. "Fetch the **20 newest orders for tenant `shop-42` on `2026-11-25`**."
3. "Find orders currently in status `PAID` for a tenant."

You cannot assume the following queries will be efficient:

```sql
-- tenant_id is not the partition key of orders_by_id.
SELECT * FROM commerce.orders_by_id
WHERE tenant_id = 'shop-42';

-- status is also not in this table's primary key.
SELECT * FROM commerce.orders_by_id
WHERE status = 'PAID';
```

Depending on indexes and predicates, Cassandra may reject these CQL statements or execute an expensive read path. `ALLOW FILTERING` is not a default solution for large workloads.

**Principle:** To support a new access pattern, consider a separate read structure with suitable keys, then decide **who owns updating that structure**.

## 2. What Is a Materialized View?

A **materialized view** in Cassandra is a stored data structure with a **different primary key from the base table**, defined from that base table. Once an MV is created and built, Cassandra maintains view records as the base table changes, within the scope of the feature's mechanisms and limits.

Do not confuse an MV with virtual views in some RDBMSs: an MV **consumes actual disk storage and update resources**, much like an additional data access path.

```mermaid
flowchart LR
    APP["Application writes orders_by_id"] --> BASE["Base table: orders_by_id"]
    BASE -->|"Maintained by Cassandra"| MV["Materialized view: orders_by_tenant_mv"]
    READ1["Lookup by order_id"] --> BASE
    READ2["Lookup by tenant_id"] --> MV
```

Main effects:

- Allows **reading by the view's primary key** instead of the base table's primary key.
- The application **does not write two separate INSERT statements** just to keep the MV updated under Cassandra's mechanism.
- Under the hood it is still **denormalized/duplicated data for queries**, so operational performance and consistency must be accounted for.

### 2.1. Example: Creating an MV to Read Orders by Tenant

From `orders_by_id` keyed by `order_id`, create an MV placing `tenant_id` in the partition key:

```sql
CREATE MATERIALIZED VIEW commerce.orders_by_tenant_mv AS
    SELECT order_id, tenant_id, order_day, created_at, status, total_amount
    FROM commerce.orders_by_id
    WHERE tenant_id IS NOT NULL
      AND order_id IS NOT NULL
    PRIMARY KEY ((tenant_id), order_id);
```

Explanation:

| Structure | Partition Key | Clustering Column | Read Path |
| --- | --- | --- | --- |
| Base table `orders_by_id` | `order_id` | None | Find an exact order by ID. |
| View `orders_by_tenant_mv` | `tenant_id` | `order_id` | Find a tenant's orders; distinguished by ID. |

Querying the view:

```sql
SELECT order_id, status, total_amount
FROM commerce.orders_by_tenant_mv
WHERE tenant_id = 'shop-42'
LIMIT 20;
```

This query matches the **view's partition key**. However, **the first 20 rows do not mean the 20 newest orders**: the view's clustering column is `order_id uuid`, not `created_at`. Adding `ORDER BY created_at DESC` does not turn a regular column into a clustering column.

This point is crucial when choosing between an MV and an application-maintained table.

### 2.2. How Do Reads and Writes Happen?

After the view is created, a valid write to the base table:

```sql
INSERT INTO commerce.orders_by_id (
    order_id, tenant_id, order_day, created_at, status, total_amount
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'shop-42',
    '2026-11-25',
    '2026-11-25T09:00:00Z',
    'PENDING',
    250000.00
);
```

is processed by Cassandra to reflect the corresponding data in the view via its MV maintenance mechanism. The application **does not send a second `INSERT` to the MV**.

If `tenant_id` changes, the record must be reflected at the new view key location and removed from the old location. If the base record is deleted or cells expire via TTL, the view must reflect those changes too. **Do not treat those maintenance steps as an ACID transaction across two structures that clients can immediately read as a single snapshot.**

Specifically, receiving an ACK for the base write **does not guarantee every query to the MV on every replica immediately observes the exact same state**. Synchronization lag, node failures, repairs, view-build progress, and consistency levels must all be factored into read SLAs.

## 3. Crucial Limitations of MVs

Cassandra MVs are **not** a tool to "take any `SELECT` statement and save it as a view."

### 3.1. An MV's Primary Key Is Constrained by the Base Table

In Cassandra's standard MV model:

- **Every column in the base table's primary key must appear in the view's primary key.**
- The view can swap partition/clustering roles to serve a different access pattern.
- Typically, **at most one non-base-primary-key column may be added to the view's primary key**.
- Columns participating in the view key must satisfy appropriate non-`null` checks; the view definition's `WHERE` clause is subject to specific restrictions, not arbitrary filter predicates.

For `orders_by_id`, the view `PRIMARY KEY ((tenant_id), order_id)` uses exactly one non-base-key column (`tenant_id`), fitting this rule.

Conversely, the following MV structure is **not a valid way to build a read table by tenant, day, and time** from a base key containing only `order_id`:

```sql
-- Illustrates an INVALID idea under standard MV restrictions:
-- tenant_id, order_day, and created_at are all outside the base primary key.
--
-- PRIMARY KEY ((tenant_id, order_day), created_at, order_id)
```

Adding three non-base-key columns to the MV primary key violates the rule above. If you need to query by tenant/day and sort by time, **designing an application-maintained query-driven table** is usually the more direct approach.

### 3.2. Do Not Use MVs as Arbitrary Business Filters

A view with conditions like:

```sql
-- Do not assume Cassandra MVs arbitrarily support:
-- WHERE status = 'PAID' AND created_at > ...
```

is not equivalent to an arbitrary materialized query in an RDBMS. Allowed `WHERE` predicates when defining an MV are restricted by key/`IS NOT NULL` rules and Cassandra version. If you want "PAID orders from the last 7 days" with optimal pagination, design a dedicated read path rather than expecting an MV to maintain arbitrary filters and sorts.

### 3.3. MVs Do Not Replace Partition and Clustering Design

From `orders_by_tenant_mv`:

- `tenant_id` having few values or one huge tenant can create a **hot/large partition**.
- The view does not automatically bucket tenants by day.
- Ordering inside the partition is governed by `order_id`, not creation timestamp.
- `SELECT ... LIMIT 20` does not change underlying partition size or guarantee "newest" records.

Partition keys, clustering order, replica counts, and query patterns must be evaluated **just like a regular Cassandra table**.

### 3.4. Feature Flags and Version Limits

When considering MVs, verify:

1. Do your Cassandra cluster and managed service support **`CREATE MATERIALIZED VIEW`**?
2. Is the feature enabled in the operational configuration of that version?
3. What are the limits regarding base schemas, static columns, counter columns, TTLs, permissions, and schema changes?
4. Are there supported mechanisms for checking **view build completion**, repairs, and resolving divergence?
5. Does production support/recommendation status align with your organization's policies?

**Never infer that MVs are safe for production just because `CREATE MATERIALIZED VIEW` succeeded in dev.** Cassandra's MV synchronization and bug-fix history varies heavily by version.

## 4. What Is an Application-Maintained Query Table?

An **application-maintained query table** is a normal Cassandra table whose primary key is designed for a specific query, where **the application, a consumer, or a pipeline** is responsible for writing and syncing data into it.

Instead of asking Cassandra to derive an MV, we explicitly create the read table:

```sql
CREATE TABLE commerce.orders_by_tenant_day (
    tenant_id text,
    order_day date,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((tenant_id, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

This table directly solves the query:

```sql
SELECT created_at, order_id, status, total_amount
FROM commerce.orders_by_tenant_day
WHERE tenant_id = 'shop-42'
  AND order_day = '2026-11-25'
LIMIT 20;
```

Because it provides the **full composite partition key** and `created_at DESC` clustering order, Cassandra can read a tenant's newest orders for the day by design without sorting the entire dataset in the application.

| Column | Role |
| --- | --- |
| `tenant_id` | First partition key component. |
| `order_day` | Second partition key component, daily bucket. |
| `created_at` | First clustering column, descending order. |
| `order_id` | Second clustering column to disambiguate orders sharing a timestamp. |
| `status`, `total_amount` | Data displayed in the list. |

**Note:** `order_day` must be computed consistently with business timezone/day rules (e.g., UTC day). That is a business logic choice, not something Cassandra infers automatically from `created_at`.

### 4.1. Greater Control Means Greater Responsibility

A self-maintained table lets you:

- Pick **as many columns as needed** for partition and clustering keys to satisfy the query.
- Pick day/hour/hash buckets to prevent partitions from becoming too large or too hot.
- Create projections holding only UI-needed fields, omitting large payloads.
- Represent transformed data from multiple sources if business rules require it.
- Control update schedules, TTLs, retries, backfills, reconciliation, and write permissions.

In return, the application must handle **dual writes**, sync lag, event ordering, deleting stale rows, schema upgrades, and fixing divergent data. Cassandra will not know this table is derived from `orders_by_id` unless the application implements the maintenance flow.

```mermaid
flowchart TB
    API["Order API"] --> CMD["Write workflow / domain event"]
    CMD --> BASE["orders_by_id: ID-based source"]
    CMD --> PROJ["Projection worker / sync"]
    PROJ --> QUERY["orders_by_tenant_day: read table"]
    READ["List API"] --> QUERY
    FIX["Reconciliation / backfill"] --> QUERY
```

This diagram is a logical pattern. A system might write synchronously to both tables or emit events for a consumer to update the read table. **There is no single pattern suited to every latency and fault-tolerance requirement.**

## 5. Comparing MVs with Application-Maintained Tables

| Criterion | Materialized View | Application-Maintained Query Table |
| --- | --- | --- |
| Who defines the schema? | Cassandra MV DDL within primary key/WHERE limits. | Application/data team designs a regular CQL table. |
| Who updates when base changes? | Cassandra maintains via MV mechanics. | Service, worker, CDC, or pipeline implemented by the system. |
| Ability to change partition/clustering keys | Constrained by base keys and MV rules. | More flexible; query-first design. |
| Can add day/hour buckets? | Only if base schema and MV limits allow. | Yes; application computes and writes the bucket. |
| Can transform data or aggregate arbitrarily? | Limited; do not treat MVs as arbitrary aggregation engines. | Possible via custom code/pipelines. |
| Data freshness | Depends on MV maintenance and replica convergence. | Depends on dual-write/event/worker strategy. |
| Write amplification | Base write + view updates and internal operations. | Base write + one or more writes to read tables. |
| Development cost | Less dual-write code; higher MV operational responsibility. | More code, retries, observability, and backfills. |
| Handling divergence | Depends on version's view repair/rebuild capabilities. | Application team designs reconciliation/replay. |
| Reading via Spring Data Cassandra | Can query the view as a CQL source with matching mapping/permissions. | Uses normal repositories/templates on the read table. |
| Production viability | Must verify version/provider support and risks. | Common Cassandra query-table pattern, though still requires proper operations. |

**Core point:** MVs reduce synchronization code **at the cost of key-modeling flexibility**. Application-maintained tables increase flexibility **while shifting consistency and recovery responsibility onto the application**.

## 6. How Does Spring Data Cassandra Read a Materialized View?

On the CQL side, a view has its own name, schema, and primary key. Spring Data Cassandra can read rows from it using valid `SELECT` statements.

### 6.1. Querying CQL via CqlTemplate

Example returning only `order_id` and `status`:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.stereotype.Service;

@Service
public class TenantOrderViewReader {

    private final CqlTemplate cqlTemplate;

    public TenantOrderViewReader(CqlTemplate cqlTemplate) {
        this.cqlTemplate = cqlTemplate;
    }

    public List<String> listStatuses(String tenantId) {
        return cqlTemplate.query(
            "SELECT order_id, status FROM commerce.orders_by_tenant_mv " +
            "WHERE tenant_id = ? LIMIT 20",
            (row, rowNum) -> row.getUuid("order_id")
                + ":" + row.getString("status"),
            tenantId
        );
    }
}
```

Here, `?` is a **CqlTemplate/driver CQL bind marker**, not the `?0` positional placeholder of repository `@Query` annotations. `tenantId` is passed separately rather than concatenated into the CQL string.

Returning `List<String>` only illustrates row mapping; real projects should use strongly typed DTOs like `OrderSummary(UUID id, String status)`. `SELECT` privileges on the view must be granted to the appropriate application identity.

### 6.2. Can You Use Entities and Repositories?

You can map an entity solely for **reading the view** with `@Table("orders_by_tenant_mv")` and the **view's** primary key metadata, then declare a repository or use `CassandraTemplate`. However:

- Key metadata must match the **view's primary key** (`tenant_id, order_id`), not the base table's key.
- Lookups like `findById(...)` require the **view's full primary key**; to fetch all orders for a tenant, write a query by `tenant_id`.
- **Never design services to write to an MV** via `repository.save(...)`, `CassandraTemplate.insert(...)`, or direct CQL INSERT/UPDATE statements. View maintenance flows from the base table; the view is a **read** path.
- Mapping annotations do not guarantee the view exists or has finished building; DDL management and build status belong to deployment/operations.

Using `CqlTemplate` in the view-reading example avoids mistaking the view for a writable entity. If you use a repository, restrict the interface to expose only designed read methods rather than letting business APIs arbitrarily invoke inherited CRUD write methods.

## 7. Spring Data Cassandra Writing to a Separate Query Table

With `orders_by_tenant_day`, the application actively writes one record for the ID-lookup path and one for the tenant/day listing path.

Illustrative example with `CqlTemplate`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

public record NewOrder(
    UUID orderId,
    String tenantId,
    Instant createdAt,
    String status,
    BigDecimal totalAmount
) {
    public LocalDate orderDayUtc() {
        return LocalDate.ofInstant(createdAt, ZoneOffset.UTC);
    }
}
```

```java
import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderWriteService {
    private final CqlTemplate cqlTemplate;

    public OrderWriteService(CqlTemplate cqlTemplate) {
        this.cqlTemplate = cqlTemplate;
    }

    public void createOrder(NewOrder order) {
        // Write ID-based lookup source.
        cqlTemplate.execute(
            "INSERT INTO commerce.orders_by_id " +
            "(order_id, tenant_id, order_day, created_at, status, total_amount) " +
            "VALUES (?, ?, ?, ?, ?, ?)",
            order.orderId(), order.tenantId(), order.orderDayUtc(),
            order.createdAt(), order.status(), order.totalAmount()
        );

        // Write tenant/day read path.
        cqlTemplate.execute(
            "INSERT INTO commerce.orders_by_tenant_day " +
            "(tenant_id, order_day, created_at, order_id, status, total_amount) " +
            "VALUES (?, ?, ?, ?, ?, ?)",
            order.tenantId(), order.orderDayUtc(), order.createdAt(),
            order.orderId(), order.status(), order.totalAmount()
        );
    }
}
```

The two operations above are **two separate CQL requests**. This example merely illustrates responsibility; **it is not safe enough for a production workflow** with strong consistency requirements.

If the write to `orders_by_id` succeeds while writing to `orders_by_tenant_day` fails, the API can leave an order searchable by ID yet missing from the tenant/day list. **Putting `@Transactional` on a Java method does not turn two Cassandra writes into a cross-partition ACID transaction.**

### 7.1. Why Not Use BATCH by Default?

Cassandra supports `BEGIN BATCH ... APPLY BATCH`, yet batches are not multi-record, multi-partition relational transactions. Batches are designed for specific mutation patterns; logged batches add coordinator overhead and do not provide general read isolation for readers.

Across two access paths in **different partitions**, grouping into a batch does not guarantee **all readers see both structures simultaneously**. Define desired atomicity semantics, batch limits, payload sizes, and topology before choosing batches. Never use large batches just to optimize throughput.

### 7.2. Event-Driven Projection Pattern

If **eventual consistency** is acceptable, you can:

1. Designate `orders_by_id` or an event log as the source of truth.
2. Persist business data through a recoverable workflow.
3. Publish `OrderCreated`/`OrderUpdated` via a mechanism designed not to lose events.
4. Have a consumer update `orders_by_tenant_day` using idempotent primary-key statements.
5. Monitor projection lag, consumer errors, and replay/rebuild capability.

```mermaid
sequenceDiagram
    participant API as Order API
    participant BASE as orders_by_id
    participant EVENT as Durable event pipeline
    participant WORKER as Projection worker
    participant QUERY as orders_by_tenant_day
    API->>BASE: Write order
    API->>EVENT: Publish event via reliable protocol
    EVENT-->>WORKER: OrderCreated (retryable)
    WORKER->>QUERY: UPSERT by query table key
    WORKER-->>EVENT: Ack after successful write
```

This sequence illustrates the goal; **it does not by itself close the gap between writing the base table and publishing the event**. Without an atomic or recoverable mechanism linking those two steps, the base write can succeed while the event is lost. Design a reliable outbox/protocol, suitable CDC, reconciliation, or a durable event source the application can replay.

## 8. When Data Changes: Updates, Key Changes, Deletes, and TTLs

Maintaining read tables goes beyond inserting one row when creating an order.

### 8.1. Updating Regular Columns

Suppose status transitions `PENDING -> PAID`. With a query table, the application can update both records under their respective keys:

```sql
UPDATE commerce.orders_by_id
SET status = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111;

UPDATE commerce.orders_by_tenant_day
SET status = 'PAID'
WHERE tenant_id = 'shop-42'
  AND order_day = '2026-11-25'
  AND created_at = '2026-11-25T09:00:00Z'
  AND order_id = 11111111-1111-1111-1111-111111111111;
```

This example intentionally keeps `tenant_id`, `order_day`, and `created_at` immutable. If they can change, the application must know the **old key** to delete the record from the old partition/row before writing the new key.

With an MV, updating a base table column leaves Cassandra responsible for updating the view per its mechanics, yet **does not immediately guarantee every replica returns a synchronized snapshot**.

### 8.2. Changing a Column in the Read Table's Primary Key

In Cassandra, **you cannot UPDATE a primary key in place** like a regular data column. If an order's tenant or day changes, `orders_by_tenant_day` must treat it as a **record move**:

1. Know the full old key of the read record.
2. Delete or tombstone the record at the old key.
3. Insert/upsert the record at the new key.
4. Prevent duplicates and handle retries safely.
5. If steps partially fail, reconcile to restore the right state.

With an MV, mutating a column participating in the view key also forces the system to manage old/new view positions—a source of complexity and maintenance overhead, not a free operation.

### 8.3. Deletes and TTLs

When deleting a base row, an MV must reflect the deletion per its maintenance mechanics. When a table is application-maintained, **the application must delete or mark deleted rows in the query table as well** according to data policy.

```sql
DELETE FROM commerce.orders_by_tenant_day
WHERE tenant_id = 'shop-42'
  AND order_day = '2026-11-25'
  AND created_at = '2026-11-25T09:00:00Z'
  AND order_id = 11111111-1111-1111-1111-111111111111;
```

For TTLs, decide whether the read table retains data for the exact same duration as the base table. TTLs apply per written cell value, generating tombstones and increasing read/compaction cost. **Never slap a short TTL onto a few columns of a query table and assume the entire record vanishes cleanly at the exact same moment.**

### 8.4. Duplicate Events and Event Ordering

Consumers receiving events under at-least-once delivery may encounter:

- The same `OrderCreated` delivered multiple times.
- `OrderUpdated(PAID)` arriving before `OrderCreated(PENDING)`.
- A stale event arriving late after the status already changed.

Therefore, implement an idempotency and ordering strategy: event IDs, business version numbers, appropriate timestamps, and/or conditional writes (`IF`/LWT) where necessary. Relying solely on "Cassandra INSERT is an upsert" **will not** prevent a stale event from overwriting newer state if timestamps/concurrency protocols are left unchecked.

## 9. Consistency: Why Can Two Structures Temporarily Diverge?

Compare a newly created order across stages:

| Stage | Base Table | Cassandra-Maintained MV | Application-Maintained Read Table |
| --- | --- | --- | --- |
| Before write | No order | No view row | No query row |
| Just received base write | Readable by ID depending on CL/replicas | MV maintenance/read may not have converged | Query row may not be written yet |
| After sync completes | Order present | View row present | Query row present |
| Node or consumer failure | Check replicas/repair | May require view repair/rebuild per version | May require retry, replay, or reconciliation |
| Delete / TTL | Base reflects CQL mutation | Must be maintained by MV mechanics | Application/pipeline must handle accordingly |

A `SELECT` on an MV or query table **does not read the base table directly and implicitly JOIN with the latest state**. It reads whichever structure the query names, and results reflect that structure's state at read time.

Choosing `LOCAL_QUORUM` for requests can improve convergence guarantees under certain conditions, yet **does not merge base + view/query table updates into a single atomic transaction**. When read-after-write semantics matter, explicitly define freshness SLAs, timeouts, retries, and a "projection caught up" signal.

### 9.1. Observing and Repairing Divergence

For MVs, consider version-specific operations and cluster guidance:

- Monitor initial view build status and post-incident builds.
- Track write errors, timeouts, view update failures, and lag.
- Run repairs/recovery using supported procedures.
- Sample or fully reconcile base vs. view data when divergence is suspected.

For application-maintained tables:

- Track/measure `projectionLag`, event backlogs, retry counts, and dead-letter queues.
- Maintain a **rebuild** tool from the source of truth or reliable event replay.
- Reconcile keys present in base yet missing from the query table, and vice versa.
- Establish policies for deletes, expired records, and out-of-order versions.
- Throttle backfills so they do not create hot partitions or overwhelm the cluster.

Never take **matching total row counts** as proof of correctness: a base row might be excluded from an MV due to a null key, while a query table might bucket or store different row shapes. Reconcile by **exact mapping contracts and keys**.

## 10. Performance: Trading Write Cost for Read Cost

Cassandra optimizes reads when the partition key is known. Both MVs and read tables trade **storage and write resources** for **suitable read paths**.

### 10.1. Cost of an MV

Maintaining a view can increase:

- Mutations and disk storage usage.
- Read-before-write/reconciliation work against old values when updating view key columns.
- Inter-node traffic, I/O, compaction, and repair demands.
- Complexity during schema changes, view rebuilds, or incident recovery.

A view with a new partition key **can still suffer hot partitions**. If millions of orders belong to one tenant and an MV partitions solely by `tenant_id`, enabling an MV does not split that partition into safe buckets.

### 10.2. Cost of a Query Table

The application can choose `(tenant_id, order_day)` to keep data split, at the cost of:

- At least one extra write whenever base data changes and the projection must update.
- Queues/event pipelines, consumers, retries, checkpoints, and replay support.
- Operational costs for schema migrations, stale data, and reconciliation.
- Lag between when the base write completes and when the query table reflects it.

If you maintain many read tables for different access patterns, write amplification grows substantially. Do not duplicate data for every ad-hoc filter; identify **critical queries**, measure load, and keep read table counts reasonable.

### 10.3. How to Measure When Choosing an Option

Evaluate using realistic workloads:

| Metric Group | What to Measure |
| --- | --- |
| Reads | p95/p99 latency, partitions touched, rows/bytes returned, paging. |
| Writes | p95/p99 latency, write timeouts, request throughput, retries. |
| Storage | Sizes of base, view, and query tables, compaction/tombstones. |
| Operations | View build duration, projection lag, backlog, repair/backfill. |
| Data correctness | Missing/extra keys, version skew, stale status rates vs. SLA. |
| Change cost | Impact of adding access patterns, changing keys, schema migrations. |

If the actual requirement is "20 newest orders per tenant/day", benchmark `SELECT ... WHERE tenant_id=? AND order_day=? LIMIT 20` rather than measuring a single-order `order_id` lookup and extrapolating to list endpoints.

## 11. Materialized Views, Secondary Indexes, and Query Tables

MVs are not the only way to add access paths. Cassandra offers **secondary index** variants (mechanics and features depend on version, e.g., SAI in supporting releases), yet indexes differ from both MVs and read tables:

- **Secondary indexes** support lookups on certain columns/predicates permitted by the index mechanism. Efficiency depends on selectivity, data layout, partition count, and version.
- **Materialized views** store a structure with its **own primary key** maintained by Cassandra, tightly coupled to the base schema.
- **Query tables** are standard tables written by the application, flexible in partitioning/clustering, TTLs, and data shape.

| Need | Initial Consideration |
| --- | --- |
| Find an order by `order_id` | Base table `orders_by_id`, no index needed. |
| Find orders by `tenant_id`, no time sorting needed | MV may be a candidate if cluster supports it and restrictions/partition sizing fit. |
| Fetch newest orders by `tenant_id + order_day` | Query table with composite partition key and exact clustering order. |
| Selective filter on an infrequently used column | Evaluate a supported index, measure cost, and avoid huge scans. |
| Aggregations, transformations, bucketing, joining external data | Pipeline/application-maintained read model; do not expect an MV to handle it. |

Do not decide based solely on the word "index" or "view"; cross-check **access pattern, schema, desired consistency, and acceptable operational complexity**.

## 12. Migration Strategies and Safe Choices

### 12.1. When Considering Creating an MV

A cautious workflow:

1. Verify the Cassandra version and confirm MV support is enabled on the target cluster.
2. Prove the base schema permits the desired view key without violating `WHERE`/primary key rules.
3. Estimate storage, added write costs, and potentially hot partitions.
4. Create the MV in a test environment with representative data and observe build/backfill.
5. Test inserts, updates, deletes, TTLs, node failures, and supported repair/recovery procedures.
6. Measure read-after-write, convergence lag, stale-result rates, and performance.
7. Enable read traffic only after verifying the view has finished building and meets acceptance criteria.
8. Establish a divergence runbook and a rollback/access-path switch plan if the MV misses SLAs.

Creating an MV on a large populated table can trigger a resource-intensive build. **Never assume that as soon as DDL finishes, all historical data is immediately ready for accurate queries.**

### 12.2. When Creating a New Query Table

For `orders_by_tenant_day`:

1. Finalize partition and clustering keys around **product queries**.
2. Design the schema migration and designate which table/columns act as the source of truth.
3. Build writers/consumers with retries, idempotency, versioning, and projection lag metrics.
4. Backfill historical data from the trusted source with rate limits.
5. Track the gap between backfill and live writes during cutover; avoid dropping or overwriting newer events.
6. Reconcile both missing and extra records, checking statuses, timestamps, and TTLs.
7. Gradually shift read traffic to the query table; prepare a fallback or rollback path.
8. Keep rebuild tooling and runbooks for consumer/projection failures.

**Simply creating the new table and pointing the API to read it immediately** skips a critical step: historical data and in-flight updates during cutover must be verifiably synchronized.

## 13. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `CREATE MATERIALIZED VIEW` is rejected | Cluster/account unsupported, MV disabled, DDL violates limits. | Check version/config, schema privileges, and keys/WHERE. |
| MV query by tenant does not return "newest orders" | Clustered by `order_id`, not `created_at`. | Use a query table with clustering order matching the use case. |
| MV misses data right after creation | View build/backfill has not completed. | Monitor build status before shifting traffic. |
| View/base temporarily differ after write | Maintenance and replica convergence not yet complete. | Assess SLA, CL, node failures, and version repair procedures. |
| One tenant overloads a node/partition | View partitioned solely by `tenant_id` for a huge tenant. | Redesign access path; bucket by time/hash in an application table. |
| API base write succeeds, yet list misses the order | Second query-table write failed or consumer lagged. | Retry/replay, reconcile, measure projection lag. |
| After changing tenant/day, order appears in two partitions | Old query-table row was not deleted. | Track old key, delete/tombstone, and upsert new key safely. |
| Order status regresses from PAID to PENDING | Stale event arrived late without timestamp/version checks. | Add idempotency/version CAS and out-of-order handling. |
| Tombstones/compaction spike sharply | Heavy TTLs/deletes across auxiliary structures. | Evaluate data lifecycle, compaction, repair, and bucketing. |
| Repository `save` on a view-mapped entity fails | Views are not actively writable tables. | Read only from views; write to base tables. |
| `LOCAL_QUORUM` still sees stale read model data | CL does not create atomicity across base/view/query tables. | Measure and manage sync pipelines rather than just tweaking CL. |
| `ALLOW FILTERING` scan runs slowly | Missing table/index serving the access pattern. | Design proper read keys and eliminate scan queries. |

## 14. Decision Checklist: MV or Query Table?

Before choosing, answer:

1. **What is the exact query?** By ID, tenant, day, status, or time?
2. Can the desired read path's primary key be expressed within **MV restrictions** on the existing base schema?
3. Do you need bucketing, timestamp sorting, business filtering, complex projections, or multi-source data?
4. Does the actual cluster **support and permit MVs** under current SLAs and operational policies?
5. Can the application tolerate **convergence lag** from base to read path, and how will you measure it?
6. Are the extra **write amplification, storage footprint, and compaction overhead** acceptable?
7. For a query table, do you have **reliable events, retries, idempotency, replay, and reconciliation**?
8. For an MV, do you have version-appropriate **view build, repair, incident, and recovery procedures**?
9. Who owns the data, schemas, runbooks, access permissions, and future business changes?
10. Have you run integration tests and benchmarks with **your largest tenant, hot partitions, and failure scenarios**?

### Scenario-Based Recommendations

- **Scenario A:** You only need to look up a tenant's orders by `tenant_id`; base key is `order_id`. `orders_by_tenant_mv` can satisfy the syntax if the cluster supports MVs and tenant partitions stay bounded. Still verify production suitability and consistency.
- **Scenario B:** You need the 20 newest orders per tenant/day, stable paging, and bounded partitions. An application-maintained `orders_by_tenant_day` table fits the query-first model much better.
- **Scenario C:** You need a read record combining payments, shipments, and orders. A Cassandra MV over a single base table cannot solve multi-source transformations; use a dedicated read model/pipeline.
- **Scenario D:** The team lacks reliable event infrastructure and the cluster disables MVs. Before adding a read path, build a sync/backfill plan or revisit alternative query designs; never pick an option lacking data-integrity guarantees.

## 15. Self-Check Exercises

**Question 1.** A base table has `PRIMARY KEY (order_id)`. Why can an MV with `PRIMARY KEY ((tenant_id), order_id)` be a candidate, whereas an MV with `PRIMARY KEY ((tenant_id, order_day), created_at, order_id)` violates standard MV limits?

**Question 2.** MV `orders_by_tenant_mv` uses `PRIMARY KEY ((tenant_id), order_id)`. Does `WHERE tenant_id = 'shop-42' LIMIT 20` guarantee returning the 20 newest orders by `created_at`?

**Question 3.** Why should an application not call `save()` on a `CassandraRepository` mapped to a view as if it were a regular table?

**Question 4.** Does a successful write to `orders_by_id` guarantee the query table already holds the corresponding record? If the application runs two separate INSERT statements, where is the failure point?

**Question 5.** Two tables share `order_id` but show different `status`. If a consumer receives an old event, how do you prevent status regression?

**Question 6.** Does `LOCAL_QUORUM` create an atomic transaction across a base table and a view or query table?

**Question 7.** When a tenant has millions of records in a single MV partition, why does `LIMIT 20` not solve the problem?

**Question 8.** After creating a new read table, why must you backfill and reconcile data before switching read traffic?

**Suggested Answers:**

1. An MV must include all base primary key columns, and typically may add at most one non-base-key column to the MV primary key. `tenant_id` is one extra column; the second example attempts to add `tenant_id`, `order_day`, and `created_at`.
2. No. Clustering order is `order_id`, not `created_at`; `LIMIT 20` only caps returned rows.
3. MVs are maintained by Cassandra from the base table; the application should write to the base table and use the view strictly for reads.
4. No. After writing to the base table, the query-table write can fail or the consumer can lag. Retries, replay, and reconciliation are needed.
5. Attach meaningful versions/sequence numbers, apply idempotent writes and/or conditional writes when needed, and prevent stale events from overwriting newer state.
6. No. CL governs replica acknowledgments, not transactions across distinct data structures.
7. The partition remains huge and hot, driving write, compaction, tombstone, and load imbalance costs. `LIMIT` does not alter partition distribution.
8. Historical data does not flow automatically into the query table, while live data continues changing. You must ensure no gaps or overwritten events occur during cutover.

**Key takeaway:** **Materialized views** provide a Cassandra-maintained read path tightly bound by **primary-key restrictions and version support status**. **Application-maintained query tables** give you full freedom over partition keys, bucketing, and clustering for queries, in exchange for handling **dual writes, eventual consistency, retries, idempotency, and reconciliation**. With Spring Data Cassandra, start from access patterns and data SLAs—never pick a view or index just to avoid writing one more repository.

### Version-Specific References

- [Apache Cassandra — CQL materialized views](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/mvs.html)
- [Apache Cassandra — CQL data modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/index.html)
- [Spring Data Cassandra — Repository support](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories.html)
- [Spring Data Cassandra — CQL template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
