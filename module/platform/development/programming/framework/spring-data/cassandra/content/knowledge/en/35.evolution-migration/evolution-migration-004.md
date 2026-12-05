# Changing Query Patterns and Creating a New Access Table

In **Spring Data Cassandra**, tables are usually designed to serve **a specific set of queries**. Suppose a system initially displays orders only by customer, but later operations need to view all orders in `PAID` status over time within each tenant. The new query does not match the partition key of the old table. Simply adding a `Repository` method or using `ALLOW FILTERING` does not change how Cassandra distributes data; this is when you need to **evolve the read model** by creating a new access table.

This lesson belongs to the **Evolution and Migration** chapter of the `SPRING_DATA_CASSANDRA` module. It covers identifying query-pattern changes, designing denormalized tables with partition and clustering keys, wiring entities/repositories/`CassandraTemplate` to the new table, backfilling historical data, syncing live changes, shifting read traffic safely, and handling rollback. Examples use CQL alongside Apache Cassandra Java Driver 4.x and Spring Data Cassandra; verify exact API details and behavior against your project's versions.

## 1. Why Do Query Changes Often Lead to a New Table?

Cassandra performs best when read requests route directly to the required **partition**. The partition key determines which replica group stores the data; the clustering key determines ordering within a partition. A table organized by `customer_id` does not naturally serve queries searching across thousands of customers by `status`.

| Business Query | Appropriate Table | Query-Driving Key |
| --- | --- | --- |
| List a customer's orders over time | `orders_by_customer` | `(tenant_id, customer_id)` |
| List `PAID` orders in a month for a tenant | `orders_by_tenant_status` | `(tenant_id, status, month_bucket)` |
| Look up one order by `order_id` without knowing customer | May need `orders_by_id` | `order_id` or `(tenant_id, order_id)` |

These tables may **intentionally duplicate data**. That is the *query-based denormalization* model: storing one record across multiple access structures so every critical query has a predictable read path. The trade-off is that a single business change may need to update multiple tables; Cassandra **does not automatically keep** all access copies synchronized instantaneously.

```mermaid
flowchart TD
    Q[New query: PAID orders by tenant/month] --> A{Does old table partition key fit?}
    A -->|Yes| B[Check clustering, page limits, load]
    A -->|No| C[Design new access table]
    C --> D[DDL + compatible code]
    D --> E[Sync live changes + backfill]
    E --> F[Reconcile and shadow read]
    F --> G[Controlled read cutover]
    G --> H[Monitor, roll back, or complete]
```

## 2. Old Table and New Query Requirement

Suppose the application uses keyspace `commerce_app` with the following table:

```sql
CREATE TABLE commerce_app.orders_by_customer (
    tenant_id uuid,
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    total decimal,
    PRIMARY KEY ((tenant_id, customer_id), created_at, order_id)
)
WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

The current query aligns cleanly with the primary key:

```sql
SELECT order_id, created_at, status, total
FROM commerce_app.orders_by_customer
WHERE tenant_id = ? AND customer_id = ?
LIMIT 50;
```

The new requirement is: **"Within tenant T, display the 50 newest `PAID` orders for November 2026, regardless of customer."** A query like the following does not provide the full partition key of the old table:

```sql
-- Not a suitable access path for orders_by_customer:
SELECT order_id, created_at, total
FROM commerce_app.orders_by_customer
WHERE tenant_id = ? AND status = 'PAID';
```

On the old table, `tenant_id` is only **part of a composite partition key** `(tenant_id, customer_id)`. Cassandra does not maintain a single shared partition holding all customers of a tenant. Adding `ALLOW FILTERING` can trigger scanning large volumes of data, produce unpredictable latency, increase cluster load, and be rejected unless a valid query plan is clear. Do not use it as a migration strategy for an important endpoint.

### Specify the Query Before Designing the Schema

| Question to Lock Down | Example Answer |
| --- | --- |
| Who calls it and along which dimensions? | Admin dashboard by `tenant_id`, `status`, month. |
| Is there a time bound? | One month or a specified month range. |
| How many rows per page? | 50 rows/page, typically viewing the first page. |
| Required ordering? | `created_at DESC`; `order_id` as tie-breaker for identical timestamps. |
| Can status change? | Yes: `CREATED -> PAID -> SHIPPED -> CANCELLED` per business rules. |
| Scale? | Large tenants may generate millions of orders/month. |
| Consistency expectations? | E.g., admin list tolerates brief sync lag; explicitly document the sync SLO. |

There is no universal rule that a monthly partition is always small enough: **estimate the tenant/status/month distribution from real data**, checking for large partitions and hot keys before choosing a bucket size.

## 3. Designing the New Query-Driven Access Table

An initial design might look like:

```sql
CREATE TABLE IF NOT EXISTS commerce_app.orders_by_tenant_status (
    tenant_id uuid,
    status text,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    total decimal,
    PRIMARY KEY ((tenant_id, status, month_bucket), created_at, order_id)
)
WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

The new query uses the **full partition key**:

```sql
SELECT order_id, customer_id, created_at, total
FROM commerce_app.orders_by_tenant_status
WHERE tenant_id = ?
  AND status = ?
  AND month_bucket = ?
LIMIT 50;
```

In this example, `month_bucket` is a `YYYY-MM` string computed from `created_at` in **UTC**, such as `2026-11`. The application must apply the exact same calculation when **writing**, **reading**, and **deleting** rows. If services use different time zones, an order near a month boundary can be written to and queried from two different buckets.

| Key Component | Purpose | Note |
| --- | --- | --- |
| `(tenant_id, status, month_bucket)` | Routes queries to the right partition | All three components must be supplied. A dominant status for a large tenant can still form a hot partition. |
| `created_at DESC` | Reads newest orders first within the partition | No cluster-wide sort needed. |
| `order_id ASC` | Breaks ties for orders with the same timestamp | Keeps ordering deterministic within a partition; include in cursor logic if building custom paging. |
| `customer_id`, `total` | Display fields copied from the source | Any relevant change requires a synchronization mechanism. |

`created_at` is an immutable order attribute in this example; if the application allows editing it, updating a Cassandra primary key equates to **deleting the row under the old key and inserting under the new key**. The same applies when `status` changes because `status` is part of the **partition key** in the new access table.

### Buckets and Hot Partition Risk

Monthly buckets bound the time span per partition, but they do not guarantee safe partition sizes. If `PAID` accounts for most orders of a large tenant, a `(tenant_id, PAID, 2026-11)` partition can still grow very wide and attract concentrated traffic. In that case, consider **daily** buckets, an additional deterministic **shard** bucket, or an alternative table design. The trade-off is that reading across an entire range requires fanning out across multiple partitions and merging results in the application. Decide based on read SLOs, write rate, data distribution, and operational cost—not just average row counts.

## 4. Comparing a New Table with Alternative Options

| Option | Strengths | Limitations to Evaluate |
| --- | --- | --- |
| **New access table** | Explicit partition-key read path, control over ordering/paging and UI projection fields | Extra storage, requires sync/backfill and delete/status-transition handling. |
| **Secondary index / SAI** (if supported by version) | Supports certain predicates without maintaining separate tables | Feature scope, selectivity, fan-out, index overhead, and SLAs vary by version/workload; not a universal fix for every query. |
| **Materialized view** | Cassandra partially manages view updates per definition | Has key/property constraints, feature status considerations, and operational overhead; must evaluate for your exact version/cluster. |
| **`ALLOW FILTERING`** | Can be useful for controlled exploration on small data | Easily produces unpredictable scan queries; unsuitable as a default solution for production load. |

When a new access pattern is a core business feature requiring stable time-ordered pagination and a predictable read path, a **dedicated access table** is usually worth considering. However, that does not mean creating a new table for every filter. First evaluate usage frequency, selectivity, data size, and whether mechanisms supported by your running Cassandra version fit better.

## 5. Integrating the New Table with Spring Data Cassandra

In Spring Data Cassandra, the new table can be mapped to its own entity. The example below defines the **composite partition key** and **clustering keys** explicitly to avoid confusion between old and new tables:

```java
import java.io.Serializable;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@PrimaryKeyClass
public class OrderStatusKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "status", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private String status;

    @PrimaryKeyColumn(name = "month_bucket", ordinal = 2,
                      type = PrimaryKeyType.PARTITIONED)
    private String monthBucket;

    @PrimaryKeyColumn(name = "created_at", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 4,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.ASCENDING)
    private UUID orderId;

    // Constructors, getters/setters, equals/hashCode for the primary key value object.
}

@Table("orders_by_tenant_status")
public class OrderByTenantStatus {
    @PrimaryKey
    private OrderStatusKey key;

    @Column("customer_id")
    private UUID customerId;

    @Column("total")
    private BigDecimal total;

    // Constructors, getters/setters per project mapping conventions.
}
```

This is an **illustrative entity skeleton**; add constructors, getters, setters, and value-object `equals/hashCode` following project conventions. In Spring Data Cassandra, `@PrimaryKeyColumn` supplies partition/clustering metadata for mapping, **but it does not enable querying if the table does not exist in Cassandra yet**. CQL DDL should be created via controlled migrations before new code reads the table.

If you prefer not to rely on long, hard-to-verify derived query names, you can declare explicit CQL on the repository:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderStatusRepository
        extends CassandraRepository<OrderByTenantStatus, OrderStatusKey> {

    @Query("""
        SELECT * FROM orders_by_tenant_status
        WHERE tenant_id = :tenantId
          AND status = :status
          AND month_bucket = :monthBucket
        LIMIT 50
        """)
    List<OrderByTenantStatus> findFirstPage(
        @Param("tenantId") UUID tenantId,
        @Param("status") String status,
        @Param("monthBucket") String monthBucket);
}
```

**Important note on paging:** a method returning `List` with `LIMIT 50` fetches only the first slice of results. Depending on your API/framework, multi-page navigation and paging state require `Slice`/paging abstractions or calling `CqlSession` directly to control `pageSize`, `pagingState`, and fetch timing explicitly. Do not treat the `List` method above as a solution for traversing all pages or counting total orders. Additionally, named parameters in `@Query` depend on your Spring Data Cassandra version/configuration; if parameter binding like the example is unsupported, use positional bind markers `?0`, `?1`, `?2` for your version.

A manageable pattern during schema changes is placing a `CqlSession` or `CassandraTemplate` gateway behind a clean interface so a feature flag can switch between old and new tables without coupling endpoints directly to table names.

## 6. A Paginated Java Driver Query

When using the Java Driver directly to obtain paging state, bind all parameters (never concatenate client-supplied strings into CQL):

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.UUID;

public final class StatusQueryGateway {
    private final CqlSession session;

    public StatusQueryGateway(CqlSession session) {
        this.session = session;
    }

    public ResultSet queryBucket(UUID tenantId, String status, String monthBucket) {
        SimpleStatement statement = SimpleStatement.builder("""
                SELECT order_id, customer_id, created_at, total
                FROM orders_by_tenant_status
                WHERE tenant_id = ? AND status = ? AND month_bucket = ?
                """)
            .addPositionalValues(tenantId, status, monthBucket)
            .setPageSize(50)
            .setIdempotent(true)
            .build();

        return session.execute(statement);
    }
}
```

`setPageSize(50)` asks the driver to fetch roughly 50 rows per network page; **it does not cap the total result set at 50 rows**; iterating a synchronous `ResultSet` past the first page automatically fetches subsequent pages. If only the first page is needed, stop iterating at 50 rows and inspect paging state via `ExecutionInfo`/the corresponding API for your version. Across multiple paginated requests, a paging state is only valid within **the context of the same query and the exact same parameter values**—never treat it as an arbitrary mutable token or apply it to a different query.

If the UI asks for the newest `PAID` orders **across multiple months**, the application must query multiple `month_bucket` values and merge results in order. Cassandra does not run a cross-partition `ORDER BY` for you. Design a cursor capturing the current bucket, position, and strategy for newly arriving records; never assume one Cassandra paging state can walk across multiple buckets.

## 7. Migration Workflow: Expand, Sync, Backfill, Cutover

Access-pattern migration is a **data and processing-pipeline change**, not merely running `CREATE TABLE`. A safe rollout plan usually follows these phases:

| Phase | Action | Gate to Advance |
| --- | --- | --- |
| 1. **Expand** | Create the new table via migration; verify schema agreement and permissions | Table/keys/columns match DDL; runtime has required permissions. |
| 2. **Capture changes** | Deploy sync path for all creates/updates/deletes affecting the new table | Changes are recorded durably and replayable; sync lag is measured. |
| 3. **Backfill** | Copy historical data from authoritative source via checkpointed pipeline | Progress observable; supports re-runs and error remediation. |
| 4. **Reconcile** | Compare rows, statuses, values, TTLs, and stale data | Drift within published acceptance threshold. |
| 5. **Shadow read** | Read the new table in verification mode without serving primary responses | Accuracy/paging/latency meet criteria. |
| 6. **Cutover** | Gradually shift endpoint reads to the new table via feature flag | Monitor errors, `p95/p99`, results, and replication lag. |
| 7. **Contract** | Remove unneeded code and access tables after observation period | Confirmed zero readers/writers still depend on the old table. |

```mermaid
flowchart LR
    W[Write service] --> S[Source of truth / orders_by_customer]
    W --> E[Replayable change event / CDC]
    S --> B[Checkpointed backfill]
    E --> P[Projection updater]
    B --> P
    P --> N[orders_by_tenant_status]
    N --> SR[Shadow read / reconciliation]
    SR --> C{Criteria met?}
    C -->|Yes| R[Switch reads via feature flag]
    C -->|No| P
```

During the transition, keep the old table serving the old read path. Do not stop updating the old table as soon as the new table starts receiving writes; it may still be the authoritative source for existing queries or recovery.

## 8. Syncing Live Changes: The Hard Case Is Changing `status`

Because `status` is part of the new table's partition key, transitioning from `CREATED` to `PAID` is not just `UPDATE status` on an index row. You must **delete the row in the old-status partition** and **insert the row in the new-status partition**.

Example for an order with `created_at` in `2026-11`:

```sql
-- Source row uses old primary key; only status is a mutable attribute:
UPDATE commerce_app.orders_by_customer
SET status = 'PAID'
WHERE tenant_id = 2b06b38a-3d2c-4aad-93c2-95bd8bac960b
  AND customer_id = 1eb1930a-8524-4bb0-afd4-8a8b567c9cea
  AND created_at = '2026-11-20T08:30:00Z'
  AND order_id = 0b9f0fb9-195f-47d3-9485-480b3cf9d395;

-- Remove access row under the old status:
DELETE FROM commerce_app.orders_by_tenant_status
WHERE tenant_id = 2b06b38a-3d2c-4aad-93c2-95bd8bac960b
  AND status = 'CREATED'
  AND month_bucket = '2026-11'
  AND created_at = '2026-11-20T08:30:00Z'
  AND order_id = 0b9f0fb9-195f-47d3-9485-480b3cf9d395;

-- Insert access row under the new status:
INSERT INTO commerce_app.orders_by_tenant_status
    (tenant_id, status, month_bucket, created_at,
     order_id, customer_id, total)
VALUES (
    2b06b38a-3d2c-4aad-93c2-95bd8bac960b,
    'PAID', '2026-11', '2026-11-20T08:30:00Z',
    0b9f0fb9-195f-47d3-9485-480b3cf9d395,
    1eb1930a-8524-4bb0-afd4-8a8b567c9cea,
    125.50
);
```

These CQL statements illustrate the **desired net effect**, not an atomic cross-table transaction. If the service fails after updating the source but before updating the new table, users may see stale status or miss the order in the new list. If a `PAID` event is processed before a `CREATED` event due to consumer retries or lag, a stale index row could reappear.

### Why Synchronous Dual-Write in the Request Is Not Enough

Issuing two consecutive statements from a service method is simple to write, yet leaves a **failure window** when the first statement succeeds and the second times out or fails. Client retries cannot assume the prior statement was definitely not applied. Cross-partition batches also do not turn the overall business flow into an isolated relational transaction; never assume readers observe all tables updating simultaneously.

Design a proper **recovery model**: a durable, replayable change stream (CDC, an event system backed by an outbox from the authoritative source, or equivalent), idempotent projection consumers, bounded retries, and reconciliation jobs. If building a custom Cassandra outbox table, you still must solve split failures between writing the source and writing the outbox; **adding an outbox table does not create atomicity by itself**.

### Using Versioned Events and Idempotent Handlers

A normalized event might look like:

```json
{
  "event_id": "fa99a884-e47e-4761-a8cf-349064d09536",
  "order_id": "0b9f0fb9-195f-47d3-9485-480b3cf9d395",
  "tenant_id": "2b06b38a-3d2c-4aad-93c2-95bd8bac960b",
  "customer_id": "1eb1930a-8524-4bb0-afd4-8a8b567c9cea",
  "created_at": "2026-11-20T08:30:00Z",
  "old_status": "CREATED",
  "new_status": "PAID",
  "version": 12
}
```

`version` must be assigned by a **reliable per-order ordering source**, not merely the consumer's receipt timestamp. Handlers must tolerate duplicate events, out-of-order events, missing prior states, and missing fields. One technique is tracking/checking per-order version in the projection worker and accepting only newer changes; if multiple consumers can update the same order, that check must be safe under concurrent updates (via per-key ordered processing, appropriate CAS/LWT, or a reliable coordinator).

Cassandra uses timestamps and cell/tombstone conflict resolution; **do not rely on coordinator clock last-write-wins as a business version check**. Replaying an old event with a fresh timestamp can resurrect stale state. If a change is processed multiple times, `DELETE` statements targeting the **exact key**, `INSERT` statements with identical payloads, and consistent version/TTL rules must yield the same final state as a single execution.

## 9. Backfilling Historical Data Without Blocking Traffic

Once the new table is created, pre-existing data **does not appear automatically**. Backfill must read from the authoritative source, transform into the new partition key, and write to the projection.

Choose the method based on data volume:

| Scale and Source Accessibility | Implementation Approach |
| --- | --- |
| Known set of `tenant_id/customer_id`, small dataset | Read each old partition with bounded paging, map, and write to new table. |
| Large volume across many partitions, data infra available | Use distributed jobs/connectors/ingestion suited to Cassandra and token ranges with throughput caps. |
| System already has an event source or clean snapshot | Restore/snapshot plus replay of changes after the consistency watermark. |

Never write a production job that runs `SELECT * FROM orders_by_customer` and loads everything into RAM. Cassandra requires an explicit scan/partitioning plan, pagination, concurrency control, and attention to replica impact. If scanning by `customer_id`, you need a way to **enumerate all partitions** to backfill; you cannot assume a customer list exists from `orders_by_customer` alone if the system does not maintain one.

A reliable backfill requires:

1. **Checkpointing** by tenant/partition, token range, or batch, supporting resume and re-runs.
2. **Bounded concurrency/rate limiting** to avoid starving live traffic of I/O, CPU, and compaction.
3. **Deterministic transforms**: UTC bucketing, preserving `order_id`, `created_at`, and approved attributes.
4. **Idempotence**: re-running a batch never creates duplicate rows under different keys or corrupts state.
5. **Watermark/catch-up**: record the snapshot watermark and process all changes occurring during the scan.
6. **Reconciliation**: compare data after backfill rather than only checking written row counts.

### Avoiding Backfill Overwriting Newer Changes

Suppose the job reads `CREATED` at 08:00 while the order transitions to `PAID` at 08:01. If at 08:05 the job inserts the `CREATED` row into the new table, the result may show **both `CREATED` and `PAID` rows**. Raising consistency levels on the snapshot read cannot fix this.

The fix belongs in pipeline design: combine snapshot + change stream with a verified watermark, apply events by version, re-check source records during reconciliation, and delete stale projection rows. You can backfill first and then replay all events from before the snapshot/cutover watermark; the critical piece is a **per-order total order/version rule** so late backfill never reverses the final outcome.

### TTL and Deleted Data

If the old table uses TTL, copying values to the new table with a fresh TTL starting at backfill time will **unintentionally extend data lifetime**. If the new table is allowed a different retention period, document that as an explicit business decision. If the original expiration must be preserved, inspect per-column remaining expiry/TTL and recompute it consistently in the pipeline, avoiding assuming one uniform TTL across all cells.

`DELETE` and tombstones matter too: if an order was deleted from the source while backfill reads an older snapshot, the job can re-insert an expired row. Catch-up must include deletes and reconciliation; counting successful `INSERT`s alone does not prove the new table is accurate.

## 10. Data Reconciliation: Beyond Comparing `COUNT(*)`

A new access table can be wrong in many ways even when total row counts match: orders in the wrong `month_bucket`, stale statuses, missing `total`, duplicate rows under different statuses, or incorrect ordering. Running `COUNT(*)` on large tables is also expensive and unsuitable for frequent production checks.

Run reconciliation in bounded batches over controlled partitions:

| Check | What It Detects |
| --- | --- |
| Compare `(tenant_id, order_id)` pairs with authoritative source | Missing or extra orders in the projection. |
| Compare `status`, `created_at`, `customer_id`, `total` | Stale values, mapping bugs, or missing fields. |
| Verify UTC bucket derived from `created_at` | Orders placed into wrong month/time zone. |
| Check whether the same order appears in multiple statuses | Unremoved row under the old status. |
| Check deletes/TTL/retention | Deleted or expired rows still lingering. |
| Compare first-page results, order, and paging | New query returns the expected subset/sort without boundary drops. |

Example CQL verifying one specific partition:

```sql
SELECT order_id, created_at, customer_id, total
FROM commerce_app.orders_by_tenant_status
WHERE tenant_id = 2b06b38a-3d2c-4aad-93c2-95bd8bac960b
  AND status = 'PAID'
  AND month_bucket = '2026-11'
LIMIT 50;
```

Compare against the expected list derived from the authoritative source over **the same scope**, recording error counts and categories. For large datasets, use targeted sampling, background per-partition/bucket reconciliation, or checksums over defined snapshots; never rely on one ad-hoc aggregate query as sole proof.

## 11. Shadow Reads and Gradual Traffic Cutover

Before serving the new table to all users, run **shadow reads**: for a fraction of live requests or known admin queries, execute the equivalent query against the new table while still returning the response from the existing path/authoritative source. Compare results and record mismatch metrics.

Note: the new tenant+status query has no cheap equivalent in the old table. To validate shadow reads, use a reference order set from the business source, controlled queries, or pre-computed reconciliation datasets; **never issue a cluster-wide `ALLOW FILTERING` query per request** just for shadow comparison.

A feature-flagged cutover roadmap:

1. Read from the new table only in integration tests, measuring key-based queries and paging.
2. Enable shadow reads or a small canary cohort limited to tenants/buckets already backfilled and caught up with the change stream.
3. Shift a small percentage of live read traffic to the new table, watching read errors, `p95/p99`, timeouts, sync lag, and data discrepancies.
4. Ramp traffic percentage and tenant scope against quantitative gates, keeping rollback to the old path ready.
5. Remove the old read mechanism only once no use cases depend on it and rollback needs are satisfied by retention/rebuild capabilities.

**A feature flag only switches the read path**, not data recovery. If the projection is corrupted, rolling back to the old path assumes the old path stayed fully maintained and still satisfies product needs. For a *brand-new* endpoint with no equivalent query on the old table, practical rollback may mean **disabling the new endpoint**, returning a controlled error, or routing to a pre-designed fallback.

## 12. Performance and Paging After Migration

A new access table may allow valid key lookups yet miss operational targets if certain partitions grow too wide, hot tenants emerge, or requests fetch excessive pages. Track these metrics during and after cutover:

| Group | Metrics and Questions |
| --- | --- |
| Latency | `p50/p95/p99` by operation, tenant cohort, or low-cardinality workload group; success/error counts. |
| Throughput | Read volume on old/new tables and write amplification across multiple projections. |
| Consistency | Change-event application lag, consumer backlog, failed events, and reconciliation discrepancy counts. |
| Data shape | Partition sizes per bucket, hot partitions, rows and bytes per page. |
| Cluster | Per-node CPU, disk I/O, GC, compaction backlog, timeouts, and tombstone scans. |
| Paging | Pages consumed per request, first-page latency, load-more latency, cursor stability. |

With an access table keyed by `(tenant_id, status, month_bucket)`, `SELECT ... LIMIT 50` on one partition is fast, whereas a dashboard asking for **every month of the year** must query multiple partitions. If global cross-month sorting is needed, the application must merge bounded streams and store enough cursor context to resume. Never use `COUNT(*)` on large partitions or simulate offsets by reading and discarding rows as a default pagination design.

With continuously updated data, pagination does not automatically provide an immutable snapshot across requests. A row changing `status` mid-pagination may vanish from the current bucket or appear in another. Clearly state UI semantics (near real-time, eventual, or fixed-watermark snapshot if infrastructure supports it) and test row movement across page boundaries.

## 13. Testing Migration and Rollback

Unit tests that only mock repositories cannot verify primary keys, clustering order, TTL behavior, or CQL correctness. Write integration tests against real Cassandra (e.g., Testcontainers with a matching version), separating functional tests from multi-node benchmarks.

| Test | Verification Target |
| --- | --- |
| DDL creating new table | Schema matches partition/clustering keys and column names; `IF NOT EXISTS` does not mask wrong schemas. |
| Order creation | Source and projection appear under correct keys and UTC bucket. |
| `CREATED -> PAID` transition | `CREATED` row is deleted; `PAID` row appears after pipeline catches up. |
| Duplicate / out-of-order events | Final projection does not revert to stale state. |
| Consumer pause and recovery | Backlog replays cleanly without losing changes. |
| Backfill re-run | Produces no unwanted duplicates and does not resurrect stale status. |
| Deletes and TTL | Projection does not retain expired data beyond policy. |
| Paging | First page, next page, bucket boundaries, and ties in timestamp behave properly. |
| Canary/rollback | Feature flag switches read paths cleanly; old source remains accurate while needed. |

In fault-injection tests, deliberately inject failures **between writing the source and writing the projection**, or re-deliver the same event after a timeout. Happy-path-only tests miss these cases. If using multi-node topologies/consistency levels, test on an appropriate cluster; a single Cassandra container cannot simulate every distributed behavior or production failure mode.

### Checking Consistency Conditions

If your environment runs RF=3 in a single datacenter, `LOCAL_QUORUM` reads and writes can help improve visibility of recently acknowledged writes. Even so, **there is no cross-table transaction** just because both operations use quorum. You must verify business-level synchronization, replayability, idempotency, and timestamp/concurrency rules.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding `findByStatus(...)` on the old table expecting Cassandra to find rows | Missing partition key, CQL errors, or expensive full scans | Design a new access-pattern table; inspect actual CQL. |
| Using `ALLOW FILTERING` for primary endpoints | Unpredictable tail latency, high cluster load | Choose the right partition key or an evaluated indexing approach. |
| Creating the table and switching reads immediately | New table lacks all historical data | Capture writes, backfill, reconcile, and shadow read first. |
| Completing backfill while forgetting events emitted during backfill | Lost updates during the migration window | Snapshot/watermark + change stream replay. |
| Only `INSERT`ing the row under the new status | One order appears under multiple statuses | Delete the old-status row by full primary key; reconcile stale rows. |
| Using event receipt timestamp as business version | Late old event overwrites newer state | Enforce reliable per-order ordering/versioning. |
| Using cross-table batches like ACID transactions | Readers observe out-of-sync tables without relational rollback | Design eventual pipelines, retries, and reconciliation. |
| Backfilling with a fresh default TTL | Extends lifetime of nearly expired records | Define retention and migrate TTL/expiry per policy. |
| Overly large or hot bucket partitions | Replica group becomes overloaded | Measure distribution and tune buckets/sharding. |
| Reusing one partition's paging state on another partition | Invalid results or missing/duplicate rows | Scope paging state to the exact query and parameters; build multi-bucket cursors. |
| Dropping old table right after cutover | Cannot roll back; breaks other use cases | Retain until monitoring completes and zero dependencies remain. |

## 15. Design and Deployment Checklist

- [ ] Documented the new query: `WHERE`, sort order, paging, data volume, load, freshness, and consistency.
- [ ] Verified why the old table's partition/clustering keys cannot serve it; avoided defaulting to `ALLOW FILTERING`.
- [ ] Designed the new table with a selective partition key, appropriate buckets/shards, and only necessary display columns.
- [ ] Created schema via controlled migrations; verified metadata/schema agreement and runtime permissions before code deployment.
- [ ] Mapped entity/repository/`CassandraTemplate` or `CqlSession` accurately to the new table/keys; tested real CQL, not just method names.
- [ ] Established an authoritative source and a **replayable** change pipeline; handled failures between source write and projection update.
- [ ] Implemented key-relocation logic for status/bucket changes, duplicate/out-of-order event handling, and idempotency guards.
- [ ] Built backfill with checkpoints, rate limits, watermark/catch-up, delete handling, and clear TTL policy.
- [ ] Implemented key- and state-level reconciliation rather than checking only `COUNT(*)` or job write counts.
- [ ] Configured shadow reads/canary/feature flags, phase gates, and a rollback plan matching old-path capabilities.
- [ ] Monitored `p95/p99`, timeouts, sync lag, hot/large partitions, write amplification, and compaction during traffic ramp.
- [ ] Scheduled old code/table removal only after monitoring completes and zero dependencies remain.

**Key takeaway:** In Cassandra, **changing a query pattern usually means changing the storage model for the new access path**. Creating the new table is only the first step; migration quality depends on **syncing live updates during transition, re-runnable backfills, delete/TTL handling, reconciliation, and phased read cutover**. When schema, business logic, and operations are designed together, Spring Data Cassandra can scale to new query needs while preserving correctness and performance in a distributed system.
