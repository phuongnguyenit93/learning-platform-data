# Traditional Secondary Indexes and Suitable Access Patterns

In **Spring Data Cassandra**, `CassandraRepository`, `CassandraTemplate`, and `CqlTemplate` help express read/write operations, but they do not decide where Cassandra looks up data. Routing capability and query cost come primarily from the **partition key**, **clustering columns**, column types, and designed supplementary access paths. When wanting to filter by a regular column, developers often think immediately of a **secondary index**. In Apache Cassandra, this choice needs far more careful consideration than adding an index to a relational SQL table.

This lesson belongs to the **Indexes and Extensions** chapter and focuses on **traditional secondary indexes — 2i**: how they work in a cluster, which access patterns may be acceptable, why a valid `WHERE` clause can still be slow, and when to choose a **query-driven read table** or another index type. The goal is to design read paths with predictable costs, not merely to make Cassandra accept CQL syntax.

## 1. Why Do Cassandra Tables Need Clear Access Patterns?

In Cassandra, data is distributed by the **partition key's token**. For a query providing the full partition key, the coordinator can determine the replica set owning that partition. **Clustering columns** order rows inside the partition, enabling valid prefix/range reads.

Suppose an order management application needs to view a tenant's orders for a given day, newest first:

```sql
CREATE TABLE orders_by_tenant_day (
    tenant_id     text,
    order_day     date,
    created_at    timeuuid,
    order_id      uuid,
    status_code   text,
    customer_id   text,
    total_minor   bigint,
    PRIMARY KEY ((tenant_id, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
```

Here:

| Column | Role | Impact on Queries |
| --- | --- | --- |
| `tenant_id` | Partition key component | Scopes the tenant |
| `order_day` | Partition key component | Identifies the daily bucket |
| `created_at` | First clustering column | Reads orders in chronological order within the partition |
| `order_id` | Second clustering column | Distinguishes orders sharing the same `created_at` |
| `status_code` | Regular column | No default lookup path by status |
| `customer_id` | Regular column | No default lookup path by customer |

A query matching the table:

```sql
SELECT created_at, order_id, status_code, total_minor
FROM orders_by_tenant_day
WHERE tenant_id = ?
  AND order_day = ?
LIMIT 30;
```

The CQL statement provides the **full partition key**. Cassandra can route to a single partition and leverage clustering order to fetch the first rows.

Conversely:

```sql
-- No partition-key read path on the initial schema.
SELECT * FROM orders_by_tenant_day
WHERE status_code = 'PAID';
```

`status_code` is neither in the partition key nor a clustering column, and has no index yet. Cassandra does not automatically perform a full-table scan like a relational database to satisfy arbitrary queries. In this situation, you must **design the access path**: a supported index, a dedicated read table, or another business approach.

## 2. What Is a Traditional Secondary Index (2i)?

**2i** is Apache Cassandra's traditional secondary index type. It maintains an auxiliary lookup structure linking the **indexed column's value** to the rows containing that value. As a result, CQL can support certain filter conditions not served directly by the primary key.

Example of creating an index on `status_code`:

```sql
CREATE INDEX IF NOT EXISTS orders_status_2i
ON orders_by_tenant_day (status_code);
```

Once the index exists and has **finished building**, a corresponding query can execute:

```sql
SELECT tenant_id, order_day, created_at,
       order_id, status_code, total_minor
FROM orders_by_tenant_day
WHERE status_code = 'REFUNDED'
LIMIT 20;
```

Key point: traditional 2i is maintained **locally on the nodes owning the data** rather than becoming a global table partitioned by `status_code` like an application-designed read model. When a query provides only the indexed value and **no partition key**, the coordinator may have to search across multiple nodes/token ranges to find matching rows.

```mermaid
flowchart TB
    A["SELECT ... WHERE status_code = ?"] --> C["Coordinator"]
    C --> N1["Node 1: local 2i"]
    C --> N2["Node 2: local 2i"]
    C --> N3["Node 3: local 2i"]
    N1 --> R["Locate matching rows and fetch data"]
    N2 --> R
    N3 --> R
    R --> M["Aggregate results, enforce LIMIT"]
    M --> APP["Application"]
```

This diagram only illustrates **scatter/gather** conceptually; Cassandra may optimize routing or issue different requests depending on version, index, and execution plan. Do not assume every 2i query always sends exactly one request to every node.

**First takeaway:** An index can turn a rejected query into a supported query, but it **does not automatically turn it into a single-partition point lookup**.

## 3. Selectivity and Cardinality: Understanding Both

Two concepts are commonly used to evaluate indexed columns:

- **Cardinality**: the number of **distinct values** in a column. `status_code` may only have `NEW`, `PAID`, `CANCELLED`, `REFUNDED` -> low cardinality.
- **Selectivity**: the fraction of data matched by the condition. If 40% of orders are `PAID`, the condition `status_code = 'PAID'` has poor selectivity because it matches too many rows.

Suppose there are **50 million orders** in the cluster:

| Hypothetical Condition | Matching Row Ratio | Estimated Matching Rows | Assessment |
| --- | ---: | ---: | --- |
| `status_code = 'PAID'` | 40% | 20,000,000 | Very broad filter; 2i may generate heavy read load |
| `status_code = 'REFUNDED'` | 0.2% | 100,000 | More selective, yet still many rows and distributed |
| A very rare code | 0.001% | 500 | Smaller result set; still needs fan-out and SLA review |

These are **illustrative numbers**, not official Cassandra benchmarks or thresholds. A column with few distinct values is **not automatically suitable for 2i**: if each value appears in millions of records, querying by a single value still touches a lot of data. On the other hand, a nearly unique column has good selectivity but can also produce a large, distributed index; if querying by ID is a primary read path, placing the ID as the **partition key in a lookup table** is usually clearer.

When evaluating an index, consider simultaneously:

1. **Actual number of matching rows**, not just the count of distinct values.
2. **Distribution across tenants, buckets, and nodes**: are values spread out or concentrated?
3. **Query frequency** and concurrent request volume.
4. **Write/update/delete rates** mutating the index.
5. **Row size and TTLs/tombstones** affecting how much data must be scanned/read.
6. **Ordering and pagination requirements**: does the query need any 20 rows or the 20 *newest* rows?

## 4. When Can Traditional 2i Be Suitable?

2i can be an acceptable choice once the **entire workload** and Cassandra version have been verified. Situations worth considering include:

- **Secondary, infrequent lookups**, not the hottest API path—for example, an investigation tool for a rare status.
- Conditions matching **few rows on real datasets**, measured over time and with bounded results.
- Data and cluster scale where distributed search cost stays within SLA, with room in timeout and concurrency budgets.
- Columns whose types, operators, and **index implementation** are supported by the Cassandra version in use.
- The team accepts the **write and storage cost of the index** to avoid building a separate read model table for a rare need.
- Index builds, monitoring, degraded-node behavior, and schema change plans have been verified.

| Access Pattern | Considering Traditional 2i | Reason |
| --- | --- | --- |
| Admin lookup for a rare status, a few times per hour | **Worth testing** | Low query rate and potentially small result set |
| Feed of newest `PAID` orders across all tenants every second | **Usually unsuitable** | Many matching rows, no global order, fan-out |
| Look up a single order by known ID | **Not preferred** | `orders_by_id` table with ID in partition key is clearer |
| Frequent lookup of `PAID` orders for a tenant/day | **Prefer a dedicated table** | Full partition key by tenant/status/day |
| Filtering a regular column within a known tiny partition | **Can read partition and process with bounds** | May not need a new index |
| Substring/full-text search or ranking | **Not a basic 2i capability** | Requires purpose-built search technology/query path |

**Do not treat "very few rows returned in the UI" as proof that an index is efficient.** `LIMIT 20` does not mean Cassandra always checks only 20 rows in a couple of partitions. If the index condition matches widely, finding 20 rows or ensuring proper ordering can still be resource-intensive.

## 5. Distinguishing Valid Queries from Efficient Queries

After creating a 2i on `status_code`, the following two queries serve different purposes:

```sql
-- Index lookup across a broad data scope:
SELECT order_id, status_code
FROM orders_by_tenant_day
WHERE status_code = 'REFUNDED'
LIMIT 20;
```

```sql
-- Read by full partition key, no index needed for this read path:
SELECT order_id, status_code
FROM orders_by_tenant_day
WHERE tenant_id = 'tenant-a'
  AND order_day = '2026-11-25'
LIMIT 20;
```

The first query may be valid once the index is created, but it **makes no guarantee of returning the "20 newest refunded orders"**: matching rows come from many partitions, whereas clustering order is meaningful only within each partition.

The second query targets a single partition; it returns rows in clustering order but **does not filter specifically for refunded orders**. If the partition is small and tightly bounded, the service can fetch bounded data and apply some filtering logic, though this approach is not optimal when partitions grow large and viewed data spans many pages.

A query combining `tenant_id`, `order_day`, and `status_code` may have different execution behavior and restrictions depending on the index type, Cassandra version, and query planner handling. **Never promise that "once an index exists, adding any WHERE condition will work."** You must test the exact CQL query on the target cluster and measure performance.

### `ORDER BY` Does Not Become a Global Sort Thanks to 2i

Cassandra supports sorting by **clustering order** in cases permitted by CQL, typically when the partition key is properly constrained. A 2i on `status_code` does not organize all `PAID` orders across the cluster into a single list ordered by `created_at`.

If the UI needs the **top K newest per tenant and status**, you must have a data path ordered by those keys, or a bounded aggregation strategy with measured cost. Trying to add `ORDER BY created_at DESC` to a query relying solely on an index may be rejected or fail to deliver the expected semantics.

## 6. Operational Impact: Writes, TTLs, Tombstones, and Index Builds

Indexes are not free. When data is written, updated, or deleted, Cassandra must maintain enough information for the index to reflect changes in the base table.

**Costs to evaluate:**

- **Write overhead:** updating `status_code` from `NEW` to `PAID` not only modifies the base table cell, but also involves maintaining old/new index entries.
- **Disk and compaction:** indexes store auxiliary structures, generating I/O and consuming disk space; specifics depend on the index implementation.
- **TTL/delete:** expired or deleted data creates tombstones and cleanup work; indexed queries can incur extra cost when lots of data has been deleted or expired.
- **Repair/rebuild:** in certain incident or upgrade scenarios, indexes may need to be checked or rebuilt following procedures for the specific Cassandra version.
- **Index creation phase on an existing table:** `CREATE INDEX` may trigger background indexing of historical data. **Schema agreement** does not guarantee every node has finished building the index and that it is ready for production load.

If a table has hundreds of millions of rows, creating a new 2i in production must be treated as a **risky operational change**: test with representative data, monitor index build progress using tools for your running version, inspect nodes/disks, and prepare a stop or recovery plan.

Do not let every Spring Boot pod automatically create indexes at startup. DDL must be deployed via **versioned migrations separated from the application lifecycle**, with controlled schema permissions.

## 7. Query-Driven Table Design Instead of 2i for Hot Read Paths

Suppose a critical feature is:

> Fetch the 20 newest `PAID` orders for tenant `tenant-a` on UTC day `2026-11-25`.

Instead of indexing `status_code` and scanning for matching rows, we can create a **read model by tenant, status, and day**:

```sql
CREATE TABLE orders_by_tenant_status_day (
    tenant_id     text,
    status_code   text,
    order_day     date,
    created_at    timeuuid,
    order_id      uuid,
    total_minor   bigint,
    PRIMARY KEY ((tenant_id, status_code, order_day),
                 created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
```

Query aligned with the primary key:

```sql
SELECT created_at, order_id, total_minor
FROM orders_by_tenant_status_day
WHERE tenant_id = ?
  AND status_code = ?
  AND order_day = ?
LIMIT 20;
```

Because the partition key is `(tenant_id, status_code, order_day)`, the coordinator can locate **a single partition for the use case**, and clustering order matches fetching the newest orders.

```mermaid
flowchart TB
    E["Order event / status change"] --> W1["Write orders_by_tenant_day"]
    E --> W2["Update orders_by_tenant_status_day"]
    API1["Feed by tenant + day"] --> W1
    API2["Feed by tenant + status + day"] --> W2
    W1 --> C[("Cassandra")]
    W2 --> C
```

Trade-offs:

1. **Write amplification:** the same order may need to be written to multiple tables.
2. **State transitions:** when an order moves `NEW -> PAID`, the writer must delete/update the record in the old status partition per policy and insert a record in the new status partition, if the read model is meant to reflect current state only.
3. **No arbitrary multi-partition ACID transactions:** there may be periods when one table is updated while another is not; idempotency, retries, a reliable event source, and reconciliation are required.
4. **Hot partitions:** a tenant with too many `PAID` orders in one day can still create a large partition; smaller buckets or sharding are needed if measurements show risk.
5. **TTL/retention:** both tables must have consistent expiration policies and synchronized deletions.

**Benefit:** query cost is typically far more predictable because queries use exact keys rather than cluster-wide index scatter/gather. This is the pattern Cassandra generally favors: **intentional data duplication aligned with access patterns**.

## 8. Integrating 2i into Spring Data Cassandra

**Entity mapping does not guarantee an index exists in the cluster.** `@Table`, `@PrimaryKey`, and `@Column` describe tables/columns and mappings, whereas a 2i must exist in the actual schema before a repository query relies on it.

Mapping example for `orders_by_tenant_day`:

```java
import java.io.Serializable;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "order_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate orderDay;

    @PrimaryKeyColumn(name = "created_at", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private UUID createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private UUID orderId;

    public OrderKey() {}
    // Add constructor, getters/setters, equals(), and hashCode().
}
```

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_tenant_day")
public class OrderRecord {
    @PrimaryKey
    private OrderKey key;

    @Column("status_code")
    private String statusCode;

    @Column("customer_id")
    private String customerId;

    @Column("total_minor")
    private Long totalMinor;

    public OrderRecord() {}
    // Add constructor and getters/setters to complete the mapping.
}
```

This is a **mapping skeleton**: the commented methods must be completed before use in a project. The `created_at timeuuid` column maps to `UUID`, but when **writing** you must generate a valid time-based UUID; `UUID.randomUUID()` is typically v4 and is **not valid** for a CQL `timeuuid` column.

### 8.1. Index-Backed Repository Queries

```java
import java.util.List;
import java.time.LocalDate;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderRepository
        extends CassandraRepository<OrderRecord, OrderKey> {

    @Query("SELECT * FROM orders_by_tenant_day " +
           "WHERE status_code = ?0 LIMIT 20")
    List<OrderRecord> findSomeByStatus(String status);

    @Query("SELECT * FROM orders_by_tenant_day " +
           "WHERE tenant_id = ?0 AND order_day = ?1 LIMIT 20")
    List<OrderRecord> findLatestInDay(String tenantId, LocalDate day);
}
```

`findSomeByStatus` **depends** on an index and cluster-supported querying. Without an index, declaring `@Query` or naming a method `findByStatusCode` does not automatically create an access path. The result of `findSomeByStatus` is **an arbitrary set of matching rows with no guarantee of global ordering**, so do not name it `findLatestByStatus` or feed it directly into a chronologically ordered feed.

`findLatestInDay` uses the full partition key and does not need a 2i for the primary read path. This method is a better fit for the tenant/day listing requirement the table was designed to serve.

**Two independent issues:** a repository may generate valid CQL that reads very slowly due to index fan-out; conversely, a repository method without an index cannot be "fixed" merely by raising the consistency level.

### 8.2. CqlTemplate with Bind Values

When you need control over raw CQL and row mapping, you can use `CqlTemplate`:

```java
import java.util.List;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

public record OrderSummary(
        String tenantId, UUID orderId, String statusCode) {}

public List<OrderSummary> findIndexed(
        CqlTemplate cql, String statusCode) {

    if (statusCode == null || statusCode.isBlank()) {
        throw new IllegalArgumentException("Missing status_code");
    }

    SimpleStatement statement = SimpleStatement.builder(
            "SELECT tenant_id, order_id, status_code " +
            "FROM orders_by_tenant_day " +
            "WHERE status_code = ? LIMIT 20")
            .addPositionalValue(statusCode)
            .build();

    return cql.query(statement, (row, rowNum) ->
            new OrderSummary(
                    row.getString("tenant_id"),
                    row.getUuid("order_id"),
                    row.getString("status_code")));
}
```

Bind markers avoid concatenating user input into CQL, but they **do not change the power of the index**, the number of nodes contacted, or ordering guarantees. In a multi-tenant application, a CQL query filtering solely by status can access rows from multiple tenants; if tenant isolation policies apply, **do not expose this global query on regular user-facing APIs**. Designing a table with tenant in the partition key is usually clearer for both security and performance.

## 9. Collection Indexes and Data Type Limitations

In addition to scalar columns like `status_code text`, Cassandra also provides syntax for indexing certain collection types, such as `set`, `list`, or `map`, depending on 2i capabilities and the specific version.

Suppose the table adds:

```sql
tags       set<text>
attributes map<text, text>
```

In CQL:

- `tags CONTAINS 'priority'` checks **elements** of a set.
- `attributes CONTAINS KEY 'region'` checks **keys** of a map.
- `attributes CONTAINS 'apac'` checks **values** of a map.

To use these expressions in `WHERE`, verify the **index type, syntax, operator support**, and performance on your Cassandra version. Indexes for **map keys**, **map values**, and **map entries** are not necessarily identical; an index type supporting `CONTAINS` on values does not guarantee `CONTAINS KEY` is supported as well.

A Java `@Column` of type `Set<String>` or `Map<String,String>` only provides mapping—it does not unlock every membership query automatically. You should also avoid using `CONTAINS` on a `text` column for **substring** searches; traditional 2i is not a full-text search tool.

If searching posts by tag is a hot read path, building a `posts_by_tenant_tag_day` table keyed by tenant/tag/day typically yields much more predictable cost than relying on a collection 2i on a huge table.

## 10. Comparing Traditional 2i, SAI, and Read Model Tables

**Storage-Attached Index (SAI)** is an indexing mechanism distinct from traditional 2i, supported in specific Cassandra versions and distributions. SAI addresses several 2i limitations regarding index organization and query workloads, yet it **does not eliminate all distributed architecture constraints** and does not replace query-driven design.

| Criterion | Traditional 2i | SAI (when supported by cluster) | Query-Driven Table |
| --- | --- | --- | --- |
| How read paths are added | Index on selected columns | Index stored alongside SSTable data structures per implementation | Partition/clustering keys of a new table |
| Dependent on version/type/operator | Yes | Yes, must verify supported features | Primarily driven by CQL primary key/schema |
| Queries without partition key | May need to search across multiple nodes | Still requires evaluating routing/distributed scans | Key designed to identify partition clearly |
| Global newest-first | Not guaranteed automatically | Not guaranteed automatically | Can be served via chosen partition/clustering |
| Writes and storage | Index maintenance cost | Different index maintenance cost | Cost of writing duplicated data |
| Fit for hot APIs with fixed query contracts | Requires thorough benchmarking | Requires version/index-specific benchmarking | Usually more predictable when properly designed |

In newer Cassandra deployments where SAI is supported, SAI is often worth evaluating **before adding more traditional 2i** for non-primary-key filtering cases. However, do not assume SAI supports every operator or yields globally sorted results; check documentation for your **exact cluster version** and measure on representative data.

When access patterns are stable, data volume is large, and p95/p99 SLAs are strict, a **dedicated table** with appropriate keys usually provides a cleaner cost model than either index type.

## 11. Creating and Managing Indexes in Production

To deploy 2i safely, separate **schema migrations** from Spring Boot application startup:

1. **Define the query contract:** who calls it, how often, what inputs exist, and what SLAs and ordering are required?
2. **Measure baseline:** match ratio of indexed values, partition/row sizes, write/update rates, TTLs, and pre-change latencies.
3. **Check supportability:** Cassandra version, column types, index implementation, and exact CQL.
4. **Test in staging:** data representative of distribution/volume as well as hot and rare values.
5. **Review migration:** `CREATE INDEX` with clear naming, execution order, and metadata verification plan.
6. **Controlled rollout:** monitor schema agreement, **index build progress**, CPU/IO, disk, and latency of customer-facing queries.
7. **Smoke test index queries:** verify results and latency on both newly written and pre-existing data.
8. **Canary API using the index:** ramp query traffic gradually and watch cluster load before enabling full traffic.
9. **Prepare a fallback path:** toggle off the feature or revert to the previous query if index queries raise latency; schedule destructive DDL changes separately.

You can inspect index metadata in the system schema of your Cassandra version, for example:

```sql
SELECT index_name, kind, options
FROM system_schema.indexes
WHERE keyspace_name = 'orders'
  AND table_name = 'orders_by_tenant_day';
```

`'orders'` is an illustrative keyspace name. Metadata showing an index **does not mean the index has finished building on all nodes**, nor does it prove queries meet SLAs. Also check build status and metrics provided by your Cassandra version and operational tooling.

**Note on `IF NOT EXISTS`:** this syntax prevents certain errors when an index with the same name already exists, but it does not guarantee that the index was declared on the expected column and options. A proper migration pipeline must detect **schema drift**, rather than treating a non-failing statement as success.

## 12. Consistency and Data Changing During a Query

A 2i query is still a Cassandra operation with a specific **consistency level** such as `LOCAL_ONE` or `LOCAL_QUORUM` (depending on access path/driver). Choosing CL affects replica acknowledgment requirements, latency, and availability, but **does not make an index query cheaper or supply a missing partition key**.

For an index query scanning multiple partitions:

- There is no single transactional snapshot across the entire row set while writers continue updating statuses.
- Results on page one and subsequent pages may reflect data from different points in time.
- Changing `status_code` mid-read can cause neighboring requests to return differing results; the application must have clear business rules for what data freshness is acceptable.
- If a query touches multiple nodes, a single slow or unresponsive node can impact tail latency.

For APIs requiring immediate read-after-write accuracy, review **both write CL and read CL**, replication factor, topology, and concurrency edge cases. An index does not turn a `read -> check -> write` sequence into an atomic transaction; if business logic requires `IF NOT EXISTS` or compare-and-set conditions, evaluate **LWT** and its dedicated cost.

## 13. Common Mistakes

| Mistake | Consequence | Better Approach |
| --- | --- | --- |
| "When `WHERE` lacks a partition key, just add 2i" | Valid query, yet massive fan-out | Analyze query contract and partition count |
| "A low-cardinality column makes a good index" | One value matches millions of rows | Measure actual selectivity |
| "`LIMIT 20` means the index only reads 20 rows" | Underestimates distributed search cost | Measure p95/p99, rows/partitions touched, and node load |
| Using 2i for cluster-wide newest feeds | No global ordering from clustering | Purpose-built feed/read model table |
| Creating production indexes without monitoring builds | Disk/CPU spikes, incomplete results | Controlled migration and verified index build |
| Assuming `@Query` or derived methods create indexes | CQL is generated, but schema lacks the index | Deploy indexes via migrations |
| Adding `ALLOW FILTERING` when index queries are rejected | Risk of expensive scans | Fix schema, index type, or query |
| Using global indexes in tenant-isolated APIs | Easy cross-tenant reads, authorization risks | Tenant-scoped read models and authorization |
| Ignoring updates, deletes, and TTLs | Index overhead, tombstones, slow queries | Monitor write workload, TTLs, and compaction |
| Treating 2i and SAI as identical | Wrong expectations for syntax and behavior | Identify exact implementation and version |

## 14. Secondary Index Selection Checklist

Before deciding to create a 2i on a column, answer:

1. **What query was the current table designed for?** Are partition keys, clustering columns, and ordering right?
2. **How frequent is the query needing the index?** Is this an auxiliary feature or a core product read path?
3. **How many rows does the filter value match?** Do not look only at cardinality; measure selectivity and changes over time.
4. **Are latest-first ordering, tenant isolation, paging, or top-K required?** 2i does not create global ordering.
5. **Does the cluster support the index type and operators?** Test the exact CQL statement.
6. **Are write amplification, TTL, tombstone, and index build costs acceptable?**
7. **Can you create a read model by tenant/status/bucket instead of a global index?**
8. **Have you compared 2i against SAI if your version supports it?**
9. **Have you tested on representative data and concurrent load matching SLAs?**
10. **Do you have migration, observability, canary, and application-level rollback plans?**

## 15. Self-Check Exercises

**Scenario A — Common Status.** A table holds 50 million orders, with roughly 40% having `status_code = 'PAID'`. An API called hundreds of times per second needs the 20 newest `PAID` orders for a tenant. Should you simply create a 2i on `status_code` and use `LIMIT 20`?

**Hint:** Do not do this by default. The number of `PAID` rows is huge and a global index does not provide per-tenant newest-first ordering. Evaluate an `orders_by_tenant_status_day` table with a partition key containing tenant/status/bucket and time-based clustering, and measure partition sizes.

**Scenario B — Rare Query.** An operations tool needs to look up a rare status code a few times a day, matching very few rows in a small cluster. Can you test 2i?

**Hint:** Possibly, if the column/index type is supported by your version and testing shows acceptable latency, load, and resilience. This is a **candidate for benchmarking**, not a universal optimality conclusion.

**Scenario C — Adding Only the Repository.** A developer declares `List<OrderRecord> findByStatusCode(String status)` and assumes Spring Data Cassandra automatically creates a secondary index. What is wrong?

**Hint:** Derived queries generate CQL predicates; indexes are separate schema structures. Without a compatible index or read path, the query may be rejected or require filtering. You need a controlled migration or a different read table.

**Scenario D — Index Build.** After `CREATE INDEX`, schema agreement succeeds and the application immediately routes 100% of traffic to the new query. What step is missing?

**Hint:** You need to verify that the index has finished building on all nodes, test old and new data, evaluate CPU/IO/latency, and canary first. Metadata agreement alone does not prove the index is ready for production load.

**Scenario E — Sorting.** A 2i query `WHERE status_code = 'REFUNDED' LIMIT 20` returns 20 rows. Can you claim these are the 20 newest refunded orders across the cluster?

**Hint:** No. Indexes do not guarantee global sorting by `created_at`, whereas clustering order applies only within a partition. Clarify the query contract and design a read path with appropriate ordering.

## Conclusion

**Traditional secondary indexes (2i)** are a supplementary tool in Cassandra when data needs to be looked up by regular columns, but they carry **index maintenance overhead** and the risk of **multi-node distributed reads** if queries lack a partition key. Evaluating 2i requires examining **selectivity, cardinality, frequency, updates/TTLs, matching row counts, index build behavior, result ordering, and SLAs**, not merely whether CQL syntax is accepted.

In Spring Data Cassandra, repositories and templates help author data-access calls; they do not replace data modeling. When queries by tenant, status, and time are hot read paths, favor **query-driven tables** with appropriate partition/clustering keys; consider 2i or SAI when your workload and cluster version prove they are effective. The practical sequence is **define access pattern -> choose keys or index -> inspect CQL -> benchmark and observe -> roll out with controls**.
