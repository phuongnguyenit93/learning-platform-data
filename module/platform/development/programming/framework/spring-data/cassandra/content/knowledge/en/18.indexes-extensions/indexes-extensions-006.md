# Storage-Attached Indexing and Compatibility Conditions

In Apache Cassandra, the most efficient query path is usually locating data by **partition key**, then narrowing it with **clustering columns**. Yet a Spring Data Cassandra application sometimes also needs to filter by `status`, `amount`, signup date, product tags, or vector embeddings—fields outside the primary key. Creating a brand-new table for every possible question can multiply the number of read models and the effort needed to keep data in sync.

**Storage-Attached Indexing (SAI)** is a secondary index mechanism integrated into **Apache Cassandra 5.0**, allowing non-partition-key columns to be indexed and used to filter results in CQL. SAI attaches index data directly to **memtables and SSTables** on the nodes storing the data, differing from traditional secondary indexes (commonly called `2i`). SAI expands supported query patterns, but it **does not turn Cassandra into a relational SQL system capable of arbitrary filtering and sorting**, does not guarantee low latency for every predicate, and does not replace understanding partition keys, paging, or consistency.

This lesson belongs to the **Indexes and Extensions** chapter of the **SPRING_DATA_CASSANDRA** module. The scope spans all three layers: **Cassandra Server** must support SAI; the **Java driver** sends CQL and binds values; and **Spring Data Cassandra** can use repositories, `CassandraTemplate`, or the `@SaiIndexed` annotation to integrate mapping and schema management.

> Examples focus on **Apache Cassandra 5.0** and **Spring Data Cassandra 4.5.x** with Java driver 4.x. Some Cassandra service providers had proprietary SAI mechanisms earlier or differing from open-source Apache Cassandra; verify documentation and capabilities on **the exact server/cluster you connect to**, never inferring from a product name.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **SAI**, its relationship with SSTables/memtables, and how it differs from **primary indexes**, **2i**, and **SASI**.
2. Identify SAI support milestones on **Cassandra Server**, client requirements, and the role of **`@SaiIndexed`** in Spring Data Cassandra.
3. Create SAI indexes using `CREATE INDEX ... USING 'sai'` and check when an index is **queryable**.
4. Write `SELECT` queries using SAI for **text equality**, **numeric ranges**, `AND` combinations, and collection `CONTAINS`.
5. Distinguish supported data types and operators from cases **where SAI cannot be applied**, such as `LIKE` for arbitrary substring searches or `UPDATE` by an indexed-only column.
6. Use `CassandraRepository`, `@Query`, `CassandraTemplate`, and `CqlSession` to query the same schema.
7. Evaluate **index build** costs, write amplification, selectivity, query fan-out, paging, and operational metrics before deploying to production.
8. Know when to **create a dedicated read model** instead of trying to solve every access pattern with SAI.

## 2. Where Does SAI Sit in Cassandra's Architecture?

### 2.1. Primary Index, 2i, and SAI

| Mechanism | Platform | Purpose and Limits |
|---|---|---|
| **Primary index / partition routing** | All Cassandra versions | Locates partitions by partition key, then reads clustering ranges; usually the most efficient read path |
| **Traditional secondary index (2i)** | Present in Cassandra before 5.0 | Legacy local index with significant limits under certain distributed/cardinality workloads |
| **SASI (SSTable-Attached Secondary Index)** | Separate secondary index extension/type in supporting environments | Not synonymous with SAI; differs in syntax, capabilities, and lifecycle |
| **Storage-Attached Indexing (SAI)** | **Apache Cassandra 5.0** | Column-level index attached to memtables/SSTables; fits filtering many value types, numeric ranges, collections, and vectors |
| **Denormalized read model** | Application-designed in any version | Optimizes a specific access pattern via partition/clustering keys; application owns data maintenance |

SAI does not remove a table's **primary key**. Rows remain stored by the declared partition key and clustering keys. The index simply helps Cassandra locate **candidate keys** matching conditions on other columns.

### 2.2. What Does "Storage-Attached" Mean?

When the application writes to Cassandra, data flows through the commit log and **memtable**, then flushes into immutable **SSTables**. SAI maintains corresponding index structures for data inside the memtable and for each SSTable. As flushes and compactions occur, the index lifecycle stays tied to the storage lifecycle.

```mermaid
flowchart TD
    A["INSERT/UPDATE via Java driver"] --> B["Memtable holding row"]
    A --> C["Commit log"]
    B --> D["SAI memtable index for indexed column"]
    B --> E["Flush to SSTable"]
    D --> F["Write corresponding SAI component"]
    E --> F
    G["SELECT WHERE indexed_column = value"] --> H["Coordinator handles SAI query"]
    H --> I["Indexes in memtable and SSTables"]
    I --> J["Candidate primary keys / rows"]
    J --> K["Read/verify matching rows"]
    K --> L["CQL results returned to driver"]
```

Key characteristics to understand:

- **Indexes are per column**: a table can have multiple SAI indexes, which does not mean a single arbitrary index spans every column.
- **Write path changes**: inserting, updating, or deleting data involving indexed columns triggers index maintenance work. SAI optimizes cost over older approaches in many scenarios, but it is not a "free index".
- **Read path remains distributed**: if a query only supplies `status = 'PAID'` and `PAID` rows span many partitions/nodes, the coordinator may still need to query multiple token ranges. Having an index does not mean a query always hits **a single node**.
- **Results are still Cassandra rows**: SAI does not alter consistency levels, primary keys, TTLs, tombstones, or how denormalized tables stay synchronized.

### 2.3. SAI Is a Filter, Not a Full-Text Search Engine

SAI supports conditions like `status = 'PAID'`, `amount_cents >= 100000`, and `tags CONTAINS 'spring'` on appropriately indexed collections. It is **not** a search engine offering full linguistic analysis, fuzzy matching, relevance ranking, stemming, and arbitrary substring matching.

For instance, `customer_name LIKE '%an%'` does not become a valid SAI query just because you indexed `customer_name`. If you need advanced full-text search, choose an appropriate search design and engine; SAI primarily serves **value-based filtering** and specific query forms supported in Cassandra 5.0.

## 3. Compatibility Conditions: Server, Driver, Spring Data

### 3.1. Capability Matrix by Layer

| Layer | Version / Scenario | What Can It Do with SAI? |
|---|---|---|
| **Open-source Apache Cassandra 3.x / 4.0 / 4.1** | Before Cassandra 5.0 | **No built-in SAI like Cassandra 5.0**; `USING 'sai'` is not valid by default |
| **Apache Cassandra 5.0** | Built-in SAI | Create, build, monitor, and query SAI via CQL; supports vector indexes for ANN |
| **Another Cassandra service or distribution** | Provider dependent | May offer SAI or a similar feature with release/syntax differences; verify independently |
| **Java driver 4.x** | Driver speaking CQL to Server 5.0 | For **SAI on regular scalars/collections**, no special `SaiQuery` API is needed: send valid `CREATE INDEX`/`SELECT` and bind parameters |
| **Java driver with vector support** | Initial CQL vector support in **4.16**; improved API from **4.17** | Required if the application binds/reads `vector<float, N>` via the `CqlVector` codec |
| **Spring Data Cassandra before 4.5** | No standard 4.5 `@SaiIndexed` | Can still send CQL directly to Server 5.0 via driver/`CqlTemplate` if compatible; do not assume the annotation exists |
| **Spring Data Cassandra 4.5+** | `@SaiIndexed` introduced in **4.5** | Provides metadata annotation for **schema generation**; queries still depend on the actual server/index |

**Distinguish client and server capabilities:** a project that upgrades Spring Data Cassandra to 4.5 while still running Cassandra 4.1 will **not** magically gain SAI. Conversely, a client without `@SaiIndexed` can still query an index created via CQL migrations on Cassandra 5.0.

### 3.2. Inspect the Actual Server Before Testing

In `cqlsh`:

```sql
SELECT release_version, data_center
FROM system.local;
```

This statement describes **the node the cqlsh session connected to**; in multi-node clusters or during rolling upgrades, verify the version and state of **the entire cluster** via operational tools. Never rely solely on the Java driver version on a developer laptop.

Items to verify with your DBA/SRE:

1. Every node serving SAI runs a supporting server version and configuration.
2. Schema agreement is reached; no incomplete rolling upgrade is in progress.
3. The cluster uses a compatible partitioner; Cassandra 5.0 SAI documentation specifies **Murmur3Partitioner**.
4. Index creation permissions and build resources (disk, heap/direct memory, I/O) are available.
5. If data already exists, the **index build** has completed and the index is queryable.
6. Backup/restore, node bootstrap, repair, compaction, and monitoring plans include SAI.

### 3.3. Do Not Confuse 2i with SAI

A statement omitting `USING 'sai'`:

```sql
CREATE INDEX some_status_idx
ON sdc_sai_lab.orders_by_id (status);
```

cannot be assumed by default to create an SAI index per Cassandra 5.0 documentation. To get SAI, state it explicitly:

```sql
CREATE INDEX some_status_sai_idx
ON sdc_sai_lab.orders_by_id (status)
USING 'sai';
```

The first example is only to **contrast syntax**; do not run it alongside the second index in the lab. Verify the actual index type, configuration, and default creation behavior via the server and schema metadata, not by seeing "sai" in an index name.

## 4. Hands-On: Creating Tables and SAI Indexes on Cassandra 5.0

We design a table to fetch **order details by `order_id`** using the primary key, while testing filtering queries by **tenant, status, and numeric range** with SAI.

### 4.1. Keyspace and Test Table

```sql
CREATE KEYSPACE IF NOT EXISTS sdc_sai_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS sdc_sai_lab.orders_by_id (
    order_id uuid PRIMARY KEY,
    tenant_id uuid,
    status text,
    amount_cents bigint,
    created_at timestamp,
    tags set<text>
);
```

This is a **single-node lab** example, not a production replication template. For multi-datacenter deployments, use `NetworkTopologyStrategy` with appropriate replication factors.

Distinguish:

- `order_id` is a **single-column partition key** already used by Cassandra for routing; **do not create SAI** on this sole column.
- `tenant_id`, `status`, `amount_cents`, `created_at`, and `tags` are **regular columns**.
- `tags set<text>` should hold only a bounded set of values; if tag/event counts grow unboundedly, use a separate table model.

### 4.2. Seed Small Sample Data

```sql
INSERT INTO sdc_sai_lab.orders_by_id
(order_id, tenant_id, status, amount_cents, created_at, tags)
VALUES (
    00000000-0000-0000-0000-000000000001,
    11111111-1111-1111-1111-111111111111,
    'PAID', 150000,
    '2026-11-25T08:00:00Z',
    {'spring', 'backend'}
);

INSERT INTO sdc_sai_lab.orders_by_id
(order_id, tenant_id, status, amount_cents, created_at, tags)
VALUES (
    00000000-0000-0000-0000-000000000002,
    11111111-1111-1111-1111-111111111111,
    'CREATED', 70000,
    '2026-11-24T08:00:00Z',
    {'cassandra'}
);

INSERT INTO sdc_sai_lab.orders_by_id
(order_id, tenant_id, status, amount_cents, created_at, tags)
VALUES (
    00000000-0000-0000-0000-000000000003,
    11111111-1111-1111-1111-111111111111,
    'PAID', 200000,
    '2026-11-23T08:00:00Z',
    {'spring', 'database'}
);

INSERT INTO sdc_sai_lab.orders_by_id
(order_id, tenant_id, status, amount_cents, created_at, tags)
VALUES (
    00000000-0000-0000-0000-000000000004,
    22222222-2222-2222-2222-222222222222,
    'PAID', 180000,
    '2026-11-25T10:00:00Z',
    {'frontend'}
);

INSERT INTO sdc_sai_lab.orders_by_id
(order_id, tenant_id, status, amount_cents, created_at, tags)
VALUES (
    00000000-0000-0000-0000-000000000005,
    22222222-2222-2222-2222-222222222222,
    'CANCELLED', 30000,
    '2026-11-22T08:00:00Z',
    {'spring'}
);
```

After seeding, there are five rows and **five distinct partitions** because each `order_id` is unique. Each row includes `tenant_id`, `status`, and `tags` to test filtering. A tiny dataset only proves syntax and mapping; **it does not prove SAI latency across millions of rows**.

### 4.3. Create the SAI Indexes Needed for Queries

```sql
CREATE INDEX IF NOT EXISTS orders_tenant_sai_idx
ON sdc_sai_lab.orders_by_id (tenant_id)
USING 'sai';

CREATE INDEX IF NOT EXISTS orders_status_sai_idx
ON sdc_sai_lab.orders_by_id (status)
USING 'sai';

CREATE INDEX IF NOT EXISTS orders_amount_sai_idx
ON sdc_sai_lab.orders_by_id (amount_cents)
USING 'sai';
```

These three indexes serve the example filters. **Each index is declared on a single column.** In Cassandra 5.0, SAI can combine conditions across multiple indexes, yet merging and reading candidates still carries cost; having multiple indexes does not mean every predicate combination is fast.

**Do not add indexes "just in case".** In production, document the exact query pattern, selectivity, and load threshold before deciding on each index.

### 4.4. Inspect Indexes in the Schema

```sql
DESCRIBE TABLE sdc_sai_lab.orders_by_id;
```

The `DESCRIBE` output should list the corresponding `CREATE INDEX ... USING 'sai'` statements. If the table already held data requiring a build, **seeing the DDL alone is not enough** to confirm the index is ready to serve queries.

Cassandra 5.0 provides a virtual table:

```sql
SELECT index_name, is_building, is_queryable
FROM system_views.indexes
WHERE keyspace_name = 'sdc_sai_lab'
  AND table_name = 'orders_by_id'
  AND index_name = 'orders_status_sai_idx';
```

- `is_building = true`: the index is currently building (do not treat it as ready yet).
- `is_queryable = true`: the index can serve queries according to system state.
- Virtual tables report **per-node information**; verify across all relevant nodes via operational procedures.
- On clusters/versions without this virtual table, consult your distribution's exact documentation instead of guessing.

## 5. SAI Queries: Text Equality, Numeric Range, AND

### 5.1. Finding Orders by Status

```sql
SELECT order_id, tenant_id, status, amount_cents, created_at
FROM sdc_sai_lab.orders_by_id
WHERE status = 'PAID'
LIMIT 20;
```

With the sample data, there are **three `PAID` orders**. There is no `WHERE order_id = ...`; the query relies on the SAI index `orders_status_sai_idx` to locate candidate rows.

**Do not conclude** that SAI "reads a single partition." Even when only 20 rows are requested, `PAID` values appear across multiple nodes in a real cluster, so the coordinator may query many token ranges.

### 5.2. Querying by Numeric Range

```sql
SELECT order_id, status, amount_cents
FROM sdc_sai_lab.orders_by_id
WHERE amount_cents >= 100000
  AND amount_cents < 200000
LIMIT 20;
```

With the sample data, orders with **150000** and **180000** match, whereas **200000** does not because `<` is an exclusive upper bound.

Numeric ranges are a scenario where SAI offers advantages over earlier secondary index types. Still, if the range is very wide and millions of rows match, the query must still process large volumes of data. An index does not shrink **the size of the matching result set**.

### 5.3. Intersection of Multiple Conditions

```sql
SELECT order_id, tenant_id, status, amount_cents
FROM sdc_sai_lab.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND status = 'PAID'
LIMIT 20;
```

With the sample data, two rows are `PAID` for tenant `1111...`. These conditions rely on the `tenant_id` and `status` SAI indexes created earlier.

**Keep in mind:**

- `AND` can narrow results, but **it does not mean the server always intersects every index for free**. Cassandra may optimize candidate evaluation order and post-filter certain predicates.
- Combining multiple indexes in a query can increase CPU/I/O/latency to merge and filter rows.
- `status` typically has low cardinality: a condition like `status = 'PAID'` can match many partitions, raising fan-out.
- Having `tenant_id` indexed does not automatically provide **tenant isolation**. The application must always enforce authorization; never let callers supply arbitrary tenant IDs and treat that as sufficient security.

### 5.4. Do Not Use LIKE or Arbitrary Text CONTAINS

SAI on `status text` supports equality filtering; it does **not** automatically support:

```sql
-- Not an SAI-supported query:
SELECT * FROM sdc_sai_lab.orders_by_id
WHERE status LIKE '%AID%';
```

`CONTAINS` is an operator applied to **collections** in the SAI examples below, not arbitrary substring searches inside a `text` column. If you need fuzzy phrase search, prefix matching, stemming, or full-text scoring, choose an appropriate search engine and index model.

### 5.5. LIMIT Does Not Produce Global Ordering

```sql
SELECT *
FROM sdc_sai_lab.orders_by_id
WHERE status = 'PAID'
LIMIT 10;
```

This query **does not guarantee the 10 newest `PAID` orders**, because `created_at` is a regular column and rows sit in different partitions. To get an ordered, reliably paginated "newest by tenant/status" list, see the read model design in Section 11.

## 6. SAI on Collections and Specific Limitations

SAI also supports `set`, `list`, and `map` collection types using appropriate index and operator syntax.

### 6.1. Indexing `set<text>`

Using the existing table:

```sql
CREATE INDEX IF NOT EXISTS orders_tags_sai_idx
ON sdc_sai_lab.orders_by_id (tags)
USING 'sai';
```

Query:

```sql
SELECT order_id, status, tags
FROM sdc_sai_lab.orders_by_id
WHERE tags CONTAINS 'spring'
LIMIT 20;
```

With the seeded data, three rows carry the `spring` tag: orders `...0001`, `...0003`, and `...0005`.

**Limit:** `CONTAINS` on a collection is not equivalent to `LIKE`/substring matching on a `text` column. Never let a collection grow unboundedly just because it has an SAI index: large collections incur distinct mutation and read costs.

### 6.2. Maps Support Indexing Keys, Values, and Entries

Another illustrative table:

```sql
CREATE TABLE IF NOT EXISTS sdc_sai_lab.catalog_metadata (
    item_id uuid PRIMARY KEY,
    attrs map<text, text>
);
```

In Cassandra 5.0, map index syntax must select the **indexing granularity** matching the query type:

```sql
-- Index map keys:
CREATE INDEX IF NOT EXISTS catalog_attrs_keys_sai_idx
ON sdc_sai_lab.catalog_metadata (KEYS(attrs))
USING 'sai';

-- Index map values:
CREATE INDEX IF NOT EXISTS catalog_attrs_values_sai_idx
ON sdc_sai_lab.catalog_metadata (VALUES(attrs))
USING 'sai';

-- Index map key/value entries:
CREATE INDEX IF NOT EXISTS catalog_attrs_entries_sai_idx
ON sdc_sai_lab.catalog_metadata (ENTRIES(attrs))
USING 'sai';
```

These indexes are shown to **compare features**. In production, create only the index required by confirmed queries; each index type adds overhead.

Example:

```sql
INSERT INTO sdc_sai_lab.catalog_metadata (item_id, attrs)
VALUES (
    99999999-9999-9999-9999-999999999999,
    {'color': 'blue', 'size': 'M'}
);

SELECT item_id, attrs
FROM sdc_sai_lab.catalog_metadata
WHERE attrs CONTAINS KEY 'color';

SELECT item_id, attrs
FROM sdc_sai_lab.catalog_metadata
WHERE attrs CONTAINS 'blue';

SELECT item_id, attrs
FROM sdc_sai_lab.catalog_metadata
WHERE attrs['color'] = 'blue';
```

These three queries correspond to **KEYS**, **VALUES**, and **ENTRIES** indexes. Never assume a single index over the whole map covers all key, value, and entry filters.

### 6.3. Column Types to Avoid or That Are Unsupported

According to Cassandra 5.0 documentation, SAI supports many scalar types, collections, vectors, and certain `frozen` UDTs. Important limitations include:

- **`counter`:** not supported for SAI indexing.
- **Non-frozen UDTs:** not supported as standard SAI indexes.
- **Single-column partition key:** creating SAI on that sole column is rejected because a primary index already exists.
- **Part of a composite partition key:** can be SAI-indexed if an access pattern needs to filter on that component alone; verify thoroughly since cost can be high.
- **Provider-specific types/features:** do not infer support from scalar examples. For geospatial or other extensions, check documentation for your exact server/distribution.

Specifically, since `orders_by_id` has `order_id uuid PRIMARY KEY`, the statement:

```sql
-- Intentionally illustrates an error: do not create SAI on a single-column partition key.
CREATE INDEX invalid_order_id_sai_idx
ON sdc_sai_lab.orders_by_id (order_id)
USING 'sai';
```

will be rejected by Cassandra 5.0. The proper way to fetch a row by ID is:

```sql
SELECT *
FROM sdc_sai_lab.orders_by_id
WHERE order_id = 00000000-0000-0000-0000-000000000001;
```

This primary-key read **needs no SAI**.

## 7. Text Index Options: Case Sensitivity, Unicode, and ASCII

For text columns like `customer_name` or `country`, SAI provides string-processing options.

Separate table example:

```sql
CREATE TABLE IF NOT EXISTS sdc_sai_lab.customers_by_id (
    customer_id uuid PRIMARY KEY,
    display_name text
);

CREATE INDEX IF NOT EXISTS customers_name_sai_idx
ON sdc_sai_lab.customers_by_id (display_name)
USING 'sai'
WITH OPTIONS = {
    'case_sensitive': 'false',
    'normalize': 'true',
    'ascii': 'false'
};
```

Meaning:

| Option | Documented Default | When Adjusted |
|---|---|---|
| `case_sensitive` | `true` | `false` for case-insensitive matching per SAI rules |
| `normalize` | `false` | `true` to apply supported Unicode normalization (NFC) |
| `ascii` | `false` | `true` to fold certain non-Basic-Latin characters to ASCII equivalents where available |

**Do not interpret `normalize = true` as stripping all Vietnamese diacritics.** Unicode NFC normalization and ASCII folding are two different concepts. SAI is not a natural-language processing engine.

Whichever options you enable, test matching behavior against real data, including mixed case, composed/decomposed Unicode, accented characters, and homographs.

**Changing index options:** SAI indexes do not support arbitrary `ALTER INDEX`. To change options, you must plan a drop/recreate and wait for rebuild; never do this in production without assessing downtime on queries relying on the index.

## 8. Spring Data Cassandra: Entity Mapping and @SaiIndexed

### 8.1. @SaiIndexed Introduced in Spring Data Cassandra 4.5

Annotation:

```java
import org.springframework.data.cassandra.core.mapping.SaiIndexed;
```

Spring Data Cassandra 4.5 Javadoc defines `@SaiIndexed` to describe a Storage-Attached Indexing index on a property. This annotation relates to **schema generation/creation**; it is **not mandatory** on entities if indexes are created via CQL migrations.

Entity example:

```java
import java.time.Instant;
import java.util.Set;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.SaiIndexed;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("tenant_id")
    @SaiIndexed("orders_tenant_sai_idx")
    private UUID tenantId;

    @Column("status")
    @SaiIndexed("orders_status_sai_idx")
    private String status;

    @Column("amount_cents")
    @SaiIndexed("orders_amount_sai_idx")
    private Long amountCents;

    @Column("created_at")
    private Instant createdAt;

    @Column("tags")
    private Set<String> tags;

    public OrderById() {}

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID value) { orderId = value; }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public Long getAmountCents() { return amountCents; }
    public void setAmountCents(Long value) { amountCents = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }

    public Set<String> getTags() { return tags; }
    public void setTags(Set<String> value) { tags = value; }
}
```

Assume `CqlSession`/Spring Boot sets the default keyspace to `sdc_sai_lab`. With `@Table("orders_by_id")`, the entity maps to that table in the session's keyspace.

**Key differences:**

- `@SaiIndexed("orders_status_sai_idx")` is **declarative metadata of intent**, not a trigger to "create the index immediately when a repository runs."
- The index appears when schema creation is enabled and executed by the framework as configured; if the application manages DDL via migrations, create the index via **controlled CQL migrations**.
- The application can query an SAI index **without `@SaiIndexed`**, as long as the CQL is valid and the index exists and is queryable.
- Do not enable schema creation in production just for convenience. Building indexes on populated tables can consume substantial resources and stall application startup.

### 8.2. How @Indexed, @SASI, and @SaiIndexed Differ

| Annotation | Primary Meaning |
|---|---|
| `@Indexed` | Describes a **traditional secondary index (2i)** in Spring Data mapping |
| `@SASI` | Describes a SASI index for systems/versions supporting SASI |
| **`@SaiIndexed`** | Describes **Storage-Attached Indexing** (Spring Data Cassandra 4.5+) |
| `@VectorType` | Describes a **CQL vector data type**, typically needed for vector column schema generation; does not itself replace an SAI index |

Do not swap `@Indexed` for `@SaiIndexed` as a purely Java refactoring and expect the cluster to automatically swap index types. That is a **database schema change** with its own build and lifecycle costs.

### 8.3. Advice on Schema Ownership

Within a development team, establish clear ownership:

1. **Migration scripts / DBA:** versioned CQL `CREATE INDEX` statements, controlled rollout timing, and monitored index builds. Java entities may retain `@SaiIndexed` as metadata documentation or omit it when schema generation is disabled.
2. **Spring Data schema generation:** suitable only for deliberately managed environments, typically labs/tests; control permissions and startup timing.

Avoid having every application instance simultaneously attempt to recreate heavy indexes during scale-out, especially on large production tables.

## 9. Querying SAI from CassandraRepository

Once the index exists, repositories use **normal CQL queries**. There is no requirement for a special "SAI repository."

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {

    @Query("""
        SELECT order_id, tenant_id, status, amount_cents, created_at, tags
        FROM orders_by_id
        WHERE tenant_id = ?0 AND status = ?1
        LIMIT 20
        """)
    List<OrderById> findByTenantAndStatus(UUID tenantId, String status);

    @Query("""
        SELECT order_id, tenant_id, status, amount_cents, created_at, tags
        FROM orders_by_id
        WHERE amount_cents >= ?0 AND amount_cents < ?1
        LIMIT 20
        """)
    List<OrderById> findByAmountRange(long minInclusive, long maxExclusive);
}
```

Notes:

- `?0`, `?1` are **Spring Data Cassandra repository** parameter-binding syntax, avoiding direct string concatenation of UUIDs/values into CQL.
- `findByTenantAndStatus` requires suitable SAI indexes on `tenant_id` and `status` in the lab schema; it is not a primary-key lookup.
- `List` materializes the query rows. `LIMIT 20` caps total returned rows but **does not sort globally by time**.
- A query that routinely matches large sets may need `Slice`/paging state; even with SAI, load must still be bounded.
- Make sure `@Query` is imported from `org.springframework.data.cassandra.repository.Query`, not `org.springframework.data.jpa.repository.Query`.

### 9.1. Calling from a Service and Validating Inputs

```java
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class IndexedOrderSearchService {

    private final OrderByIdRepository repository;

    public IndexedOrderSearchService(OrderByIdRepository repository) {
        this.repository = repository;
    }

    public List<OrderById> search(UUID tenantId, String status) {
        if (tenantId == null || status == null || status.isBlank()) {
            throw new IllegalArgumentException("Missing filter criteria");
        }

        // Verify tenantId access permissions at the API/security layer.
        return repository.findByTenantAndStatus(tenantId, status);
    }
}
```

**Do not treat `WHERE tenant_id = ?` as automatic security.** If a shared DB account has table-wide read rights, the application must authenticate the caller and bind the tenant ID from a trusted security context rather than an unchecked request parameter.

### 9.2. CassandraTemplate Using the Same Index

`CassandraTemplate` can build queries with `Criteria`:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public class OrderTemplateSearch {

    private final CassandraTemplate template;

    public OrderTemplateSearch(CassandraTemplate template) {
        this.template = template;
    }

    public List<OrderById> search(UUID tenantId, String status) {
        Query query = Query.query(
            Criteria.where("tenant_id").is(tenantId),
            Criteria.where("status").is(status)
        ).limit(20);

        return template.select(query, OrderById.class);
    }
}
```

Spring Data relies on mapping metadata to read rows and instantiate entities. **SAI executes on the server** via CQL/DDL; switching between repositories and `CassandraTemplate` neither removes indexes nor creates them on tables.

### 9.3. Direct Java Driver CqlSession

For specialized CQL queries, use prepared statements:

```java
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public class OrderDriverSearch {

    private final CqlSession session;
    private final PreparedStatement byTenantAndStatus;

    public OrderDriverSearch(CqlSession session) {
        this.session = session;
        this.byTenantAndStatus = session.prepare("""
            SELECT order_id
            FROM sdc_sai_lab.orders_by_id
            WHERE tenant_id = ? AND status = ?
            LIMIT 20
            """);
    }

    public List<UUID> searchIds(UUID tenantId, String status) {
        return session.execute(
            byTenantAndStatus.bind(tenantId, status)
        ).all().stream()
            .map(row -> row.getUuid("order_id"))
            .toList();
    }
}
```

`all()` is shown here only with `LIMIT 20`, so the maximum row count is small. Do not copy `all()` into unbounded queries that could return millions of rows; use controlled streaming/paging instead.

**Driver 4.x needs no separate `SaiStatement` class** for text/numeric index queries. Prepared CQL goes through the standard driver. Queries involving vector columns require appropriate driver codecs/vector APIs as covered next.

## 10. SAI and Vector Search: Another Branch of Capability

Apache Cassandra 5.0 also introduces the **`vector<float, N>`** type and nearest-vector search using **ANN (Approximate Nearest Neighbor)** via a matching SAI index.

This is an **additional capability** built on the same SAI foundation—not every SAI index on `text` becomes "semantic search."

### 10.1. Illustrative 3D Vector Schema

```sql
CREATE TABLE IF NOT EXISTS sdc_sai_lab.documents_by_id (
    document_id uuid PRIMARY KEY,
    title text,
    embedding vector<float, 3>
);

CREATE INDEX IF NOT EXISTS documents_embedding_sai_idx
ON sdc_sai_lab.documents_by_id (embedding)
USING 'sai'
WITH OPTIONS = {
    'similarity_function': 'COSINE'
};
```

Sample writes:

```sql
INSERT INTO sdc_sai_lab.documents_by_id
(document_id, title, embedding)
VALUES (
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,
    'Spring Data',
    [0.9, 0.1, 0.0]
);

INSERT INTO sdc_sai_lab.documents_by_id
(document_id, title, embedding)
VALUES (
    bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb,
    'Cassandra',
    [0.1, 0.9, 0.0]
);
```

ANN example:

```sql
SELECT document_id, title
FROM sdc_sai_lab.documents_by_id
ORDER BY embedding ANN OF [1.0, 0.0, 0.0]
LIMIT 2;
```

**Requirements specific to the vector branch:**

- Server supports `vector<float, 3>`, SAI vector indexes, and `ANN OF` (Apache Cassandra 5.0).
- Query vectors must match the schema's exact **dimensions**; elements cannot be null.
- In the Java driver, use a version supporting `CqlVector` (starting in 4.16, improved API in 4.17+) to bind/read vector values.
- Spring Data Cassandra 4.5 offers `@VectorType(dimensions = ...)` and `@SaiIndexed` for metadata; having the annotations does not make Server 4.1 support vectors.
- ANN is **approximate nearest neighbor search**, not guaranteed to return exact nearest-neighbor order across every index/load state.
- Choosing `COSINE`, `DOT_PRODUCT`, or `EUCLIDEAN` must match the embedding model and be validated on real data.

If you only need `status = 'PAID'`, **you do not need vectors**. If you need semantic similarity search, SAI text equality cannot substitute for embeddings and vector ANN.

## 11. When Do You Need a Dedicated Read Model Instead of SAI?

SAI expands flexibility, but an index on a regular column does not change how Cassandra **orders rows by clustering columns within a partition**.

### 11.1. Example: Top 20 Newest Orders per Tenant

Requirement:

> "Show the 20 newest `PAID` orders for a tenant, with a Load More button."

Against `orders_by_id`, an SAI query:

```sql
SELECT order_id, tenant_id, status, amount_cents, created_at
FROM sdc_sai_lab.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND status = 'PAID'
LIMIT 20;
```

**does not guarantee "newest"**: `created_at` is a regular column, while each `order_id` sits in a separate partition. You cannot arbitrarily add `ORDER BY created_at DESC` and expect Cassandra to sort cluster-wide by that column.

A more suitable read model:

```sql
CREATE TABLE IF NOT EXISTS sdc_sai_lab.orders_by_tenant_status_month (
    tenant_id uuid,
    status text,
    order_month text,
    created_at timestamp,
    order_id uuid,
    amount_cents bigint,
    PRIMARY KEY (
        (tenant_id, status, order_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Query:

```sql
SELECT order_id, created_at, amount_cents
FROM sdc_sai_lab.orders_by_tenant_status_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND status = 'PAID'
  AND order_month = '2026-11'
LIMIT 20;
```

This read path now has:

- A **composite partition key** holding tenant, status, and monthly bucket.
- Explicit **clustering order** by `created_at DESC`.
- `LIMIT 20` applied inside the targeted partition.
- Paging state usable to continue reading history in table order.

Trade-off: you must manage **synchronizing read models**. When an order transitions from `CREATED` to `PAID`, the application must write to the new bucket and handle the old bucket's row per consistency design. That is application responsibility—SAI does not do it automatically.

### 11.2. Selection Criteria

| Need | Starting Choice |
|---|---|
| Fetch exact row by `order_id` | Use primary key, **no SAI needed** |
| Infrequent secondary filter by `status`/numeric value | Consider SAI if server and selectivity fit |
| Multi-column filter without global sort requirement | SAI may help; measure cardinality and fan-out |
| Strict-SLA newest list with chronological paging | Read model by partition/clustering keys |
| Mandatory tenant-scoped access at massive scale | Partition-aware read model; SAI only supplementary |
| Full-text search, fuzzy matching, complex ranking | Dedicated search engine/service |
| Vector nearest-neighbor over embeddings | Cassandra 5.0 + SAI vector index; validate ANN and model |
| Write/delete rows by regular column | Typically read keys first, then write/delete **by primary key**; SAI primarily serves `SELECT` |

**There is no rule that "SAI is always better than a read model."** In many Cassandra systems, a read model with the right partition key remains the higher-efficiency, more predictable latency/cost option for hot paths.

## 12. Queryability Does Not Mean UPDATE/DELETE via Index

SAI serves **`SELECT`**, not replacing the primary key with indexed predicates in `UPDATE` or `DELETE`.

**Invalid** examples against the lab table:

```sql
-- Intentionally invalid: only status condition, no order_id.
UPDATE sdc_sai_lab.orders_by_id
SET amount_cents = 0
WHERE status = 'CANCELLED';

-- Intentionally invalid: DELETE by regular indexed column.
DELETE FROM sdc_sai_lab.orders_by_id
WHERE status = 'CANCELLED';
```

Even with SAI on `status`, these mutations do not turn into relational-style "update/delete all rows matching the index."

How to handle business requirements that must modify many rows:

1. Read **primary keys** via bounded/paginated SAI queries with proper authorization.
2. Process sequentially or via throttled jobs/batches.
3. Write/delete by **full primary key** on each row, accounting for concurrency races.
4. Design idempotency, checkpoints, and concurrency limits for large jobs.

For large-scale processing, consider dedicated read models or data pipelines rather than calling `findAllByStatus` and loading every row onto the heap.

## 13. Operational Metrics and Index Lifecycle

### 13.1. Building an Index on Existing Data

SAI can be created **before or after** a table holds data. When created afterward, Cassandra must build the index from existing data. This process can consume substantial CPU, I/O, memory, and disk space.

Safe rollout procedure:

1. Measure the existing table: SSTable count, size, write rate, and read latency.
2. Verify sufficient disk/memory headroom and cluster health.
3. Create the index within a controlled deployment window.
4. Monitor `is_building` and `is_queryable` **across the relevant nodes**.
5. Route traffic relying on the index only once it is queryable.
6. Measure read latency, write latency, index disk usage, and query fan-out post-rollout.
7. Prepare a rollback to the previous read model/endpoint if the index fails SLAs.

Never execute `DROP INDEX`/`CREATE INDEX` in production as a "quick fix" for query timeouts without assessing rebuild impact.

### 13.2. SAI Indexes Cannot Be Directly ALTERed

To change index options (such as case sensitivity or similarity function), you typically must:

```sql
-- Illustrates index replacement workflow in a permitted environment only.
DROP INDEX IF EXISTS sdc_sai_lab.customers_name_sai_idx;

CREATE INDEX customers_name_sai_idx
ON sdc_sai_lab.customers_by_id (display_name)
USING 'sai'
WITH OPTIONS = {
    'case_sensitive': 'true',
    'normalize': 'false'
};
```

Between dropping and finishing the rebuild/reaching queryable state, queries depending on the index **cannot be assumed to work**. Use staging, plan traffic cutover, and watch metrics.

### 13.3. SAI Metrics and Tracing

Cassandra 5.0 documentation describes virtual tables:

- `system_views.indexes`: index state, SSTable count, and build status.
- `system_views.sstable_indexes`: per-SSTable/index metadata.
- `system_views.sstable_index_segments`: per-segment metadata.

Via **JMX/metrics**, you can observe:

| Metric / Observation Group | Meaning |
|---|---|
| `DiskUsedBytes` | Disk space consumed by the index |
| `TotalIndexBuildsInProgress` | Indexes currently building |
| `TotalQueryableIndexCount` | Number of queryable indexes |
| `PartitionReads` | How many partitions were read for SAI queries |
| `RowsFiltered` | Level of post-filtering on rows |
| `SSTableIndexesHit` | Number of SSTable index components accessed |
| `QueryLatency` | Latency of SAI queries |
| Driver request latency/timeouts | Impact seen by the client application |
| Node CPU, direct memory, disk I/O | Background resources during builds/queries/compaction |

The metric names above come from **SAI monitoring** documentation, not necessarily default Micrometer metrics out of the box in every Spring Boot app. Integrate the appropriate JMX/exporter/monitoring setup for your cluster.

In a test environment:

```sql
TRACING ON;

SELECT order_id, status
FROM sdc_sai_lab.orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND status = 'PAID'
LIMIT 20;

TRACING OFF;
```

Query tracing can reveal index components, segments, and post-filtered row counts. **Tracing incurs overhead**; never turn it on broadly in production.

### 13.4. Guardrails and Index Count

Cassandra 5.0 includes guardrails to prevent creating excessive SAI indexes; the FAQ docs mention `sai_indexes_per_table_failure_threshold` with a default of **10**. This is a **configurable threshold**, not a law stating every cluster can only ever hold exactly 10 indexes.

Even if the threshold can be raised, do not assume adding more indexes always improves performance:

- Every index adds work along the write, flush, and compaction paths.
- Every index consumes storage and build overhead.
- Multi-predicate queries can incur merging, intersection, and post-filtering.
- Cardinality, data distribution, and partition count still govern cost.

**Real workload evaluation** matters far more than index count.

## 14. Interaction with Paging, Consistency, and Prepared Statements

### 14.1. SAI Does Not Create Cluster-Wide Ordering

`SELECT ... WHERE status = ? LIMIT 20` only asks for at most 20 matching rows; when an index query spans multiple partitions, it does not guarantee a stable ordering by `created_at`.

For "Load more" APIs, use **paging state** provided by the driver or Spring Data `Slice` where the query method supports it, keeping in mind:

- There is no **arbitrary offset** like RDBMS `OFFSET 100000`.
- You must preserve the exact query shape and bind values across pages.
- Concurrent writes/deletes can shift page contents; paging is not an immutable snapshot.
- Page size/fetch size only controls data **per fetch round trip**, not total rows.
- If fixed chronological order is required, use a read model with an appropriate clustering order.

### 14.2. Consistency Does Not Fix Access Patterns

Consistency settings (such as `LOCAL_QUORUM`) govern replica acknowledgment requirements; they **do not create new indexes** and do not turn a broad SAI filter into a single-partition lookup.

When benchmarking, keep consistency settings, replication strategy, page size, and load levels constant; otherwise it becomes hard to isolate the impact of the index.

### 14.3. Prepared CQL and Bind Markers Remain Essential

Example:

```java
PreparedStatement search = session.prepare("""
    SELECT order_id, status
    FROM sdc_sai_lab.orders_by_id
    WHERE tenant_id = ? AND status = ?
    LIMIT 20
    """);

var rows = session.execute(
    search.bind(tenantId, "PAID")
);
```

Even for an SAI query, always **bind parameters** as `UUID`/`String` rather than interpolating raw request values into CQL. Prepared statements separate data from syntax; they **do not make an unindexed column indexable**.

## 15. Common Errors and How to Investigate

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `CREATE INDEX ... USING 'sai'` reports unsupported | Server below Cassandra 5.0 or different distribution | Check `release_version` and actual cluster docs |
| Spring cannot find `@SaiIndexed` | Spring Data Cassandra earlier than 4.5 | Use CQL migrations or upgrade to a compatible version |
| `@SaiIndexed` present, yet CQL shows no index | Schema generation disabled; annotation is metadata only | Run controlled `CREATE INDEX` migration; check `DESCRIBE TABLE` |
| Index exists, yet query is rejected | Index still building/not queryable or invalid query | Check `system_views.indexes`, data types, and operators |
| Creating index on `order_id` is rejected | `order_id` is a **single-column** partition key | Query `WHERE order_id = ...` via the primary index |
| `LIKE '%foo%'` fails | Text SAI is not substring search | Use dedicated search or another design |
| `CONTAINS` on a text column fails | `CONTAINS` is a collection operator in this context | Index `list`/`set`/`map` properly or use equality on text |
| SAI query by `status` is slow | Low-cardinality value matching many nodes/partitions | Add narrowing constraints or design a read model |
| Multiple indexes slow down writes | Added write/flush/compaction overhead | Re-benchmark workload; drop unused indexes carefully |
| SAI returns 20 rows, yet not the newest | `LIMIT` does not sort cluster-wide | Use a read table keyed by tenant/status/time |
| `UPDATE WHERE status = ...` is rejected | SAI primarily serves `SELECT` | Fetch primary keys first, mutate by key |
| Query leaks another tenant's data | Missing authorization or trusted tenant filter | Enforce API-layer security; never trust client-supplied tenants |
| Cannot change options via `ALTER INDEX` | SAI indexes do not support direct ALTER | Plan drop/rebuild migration |
| ANN/vector query fails to bind | Missing driver vector codec or dimension mismatch | Use Server 5.0, driver 4.16+/4.17+, matching schema/`@VectorType` |
| Disk spikes after index build | Index storage and temporary build files | Monitor `DiskUsedBytes`, SSTables, I/O, and capacity |

### 15.1. Layered Investigation Workflow

1. **Server:** verify actual version, cluster/distribution type, partitioner, and schema agreement.
2. **Schema:** `DESCRIBE TABLE`; the index must explicitly show `USING 'sai'` on the right column.
3. **Lifecycle:** check building/queryable status via `system_views.indexes` on required nodes.
4. **CQL:** confirm supported operators; test the equivalent query with literals in `cqlsh` before blaming Java mapping.
5. **Spring Data:** inspect `@SaiIndexed`, `@Table`, `@Column`, and repository `@Query` versions.
6. **Driver:** check codecs/bind types, especially for `vector`, collections, and maps.
7. **Performance:** measure row counts, selectivity, partition counts, index segments, disk I/O, memory, and p95/p99.
8. **Design decision:** if a hot query needs durable ordering and paging, evaluate a read model instead of endlessly adding indexes.

## 16. Practice Exercises

### Exercise 1 — Diagnosing Version Requirements

An application uses Java driver 4.19 and Spring Data Cassandra 4.5, while the server runs Cassandra **4.1**.

**Question:** Is simply adding `@SaiIndexed` to an entity enough to use SAI?

**Answer:** No. Open-source Cassandra 4.1 does not include built-in SAI like Apache Cassandra 5.0; upgrading client libraries does not add server features.

### Exercise 2 — Querying by Status

From `orders_by_id`, create `orders_status_sai_idx`, then run:

```sql
SELECT order_id, status
FROM sdc_sai_lab.orders_by_id
WHERE status = 'PAID'
LIMIT 20;
```

**Question:** How many `PAID` rows exist in the lab dataset? Does the query route to a single specific partition?

**Answer:** Three rows. No: SAI may have to search across multiple partitions/token ranges.

### Exercise 3 — Numeric Range

Using `amount_cents`, write CQL to fetch orders from **100000 (inclusive)** up to **200000 (exclusive)**. Why is an order with amount **200000** excluded?

**Answer:** Because `amount_cents < 200000` is used; `<` excludes the upper bound.

### Exercise 4 — Collection CONTAINS

Create SAI on `tags` and fetch orders tagged `'spring'`. Explain why `tags CONTAINS 'spring'` differs from `status LIKE '%spring%'`.

**Answer:** `CONTAINS` here filters elements of a `set<text>`; `LIKE` is a text pattern match not supported by scalar SAI.

### Exercise 5 — Checking Index Readiness

Write a query against `system_views.indexes` filtering by `keyspace_name`, `table_name`, and `index_name` to read `is_building`/`is_queryable`. Why should you not route traffic immediately after CQL `CREATE INDEX` returns if the cluster is still building?

**Answer:** The index may not yet be queryable on all relevant nodes; verify completion per rollout procedures.

### Exercise 6 — Spring Data @SaiIndexed

Add `@SaiIndexed("orders_status_sai_idx")` to `status` on `OrderById`. Distinguish between:

1. Java metadata describing the index.
2. Actual CQL creating the index on the server.
3. A repository method binding parameters and using an existing index.

**Hint:** (1) does not automatically imply (2) if schema generation is off; (3) does not require (1) if the index was already created.

### Exercise 7 — Is UPDATE/DELETE by Index Valid?

A teammate writes:

```sql
DELETE FROM sdc_sai_lab.orders_by_id
WHERE status = 'CANCELLED';
```

**Question:** Does SAI on `status` allow a `DELETE` like this?

**Answer:** No. To delete, you must know and supply the full primary key. For bulk operations, design a checkpointed job reading keys first and mutating by key.

### Exercise 8 — SAI or Read Model?

API requirement: "For each tenant, show the 20 newest `PAID` orders with a cursor and low p95." Design `orders_by_tenant_status_month` with partition key `(tenant_id, status, order_month)` and clustering `created_at DESC`. Compare it with the SAI query `WHERE tenant_id = ? AND status = ? LIMIT 20`.

**Guided answer:** The read model delivers per-partition ordering and an access-pattern-aligned read path, in exchange for managing multiple copies of data. SAI is simpler for ad-hoc filtering, yet cannot provide global sorting.

### Exercise 9 — Vector Index

Create `documents_by_id` with `vector<float, 3>`, an SAI index on `embedding`, and test `ORDER BY embedding ANN OF [1.0, 0.0, 0.0] LIMIT 2`. List three mandatory requirements across server, driver, and Spring Data if mapping vectors from Java entities.

### Exercise 10 — Measuring Performance

A table holds millions of orders, 80% having `status = 'PAID'`. Compare two queries:

- `WHERE status = 'PAID' LIMIT 20`.
- `WHERE tenant_id = ? AND status = 'PAID' LIMIT 20`.

Measure latency, `PartitionReads`, `RowsFiltered`, bytes, and index/replica requests. Explain why **per-predicate selectivity** and data distribution matter more than merely looking at `LIMIT`.

## 17. Self-Check Questions

1. **In which open-source Apache Cassandra release was SAI integrated?** **5.0**.
2. **What is the SAI index creation syntax?** `CREATE INDEX ... ON table(column) USING 'sai'`.
3. **Does SAI replace the partition key?** No; primary keys and token placement remain governed by the schema.
4. **Does SAI turn Cassandra into a full-text search engine?** No. It is primarily an indexing/filtering mechanism.
5. **In which Spring Data Cassandra release did `@SaiIndexed` appear?** **4.5**.
6. **Is `@SaiIndexed` required to query an index created via migration?** No.
7. **Can you create SAI on a single-column partition key `order_id`?** No; use the existing primary index.
8. **Is SAI supported on `counter` or non-frozen UDTs?** No.
9. **Can SAI be used on `set<text>` with `CONTAINS`?** Yes, once the corresponding index is created.
10. **Does text SAI support `LIKE '%foo%'`?** No.
11. **Does SAI replace `WHERE` primary key for `UPDATE`/`DELETE`?** No.
12. **Should an SAI index with `is_building = true` be considered ready?** No; check `is_queryable`.
13. **Can multiple indexes be combined with `AND`?** Yes, within CQL/SAI limits; measure query and post-filter costs.
14. **Does `LIMIT 20` with SAI return the 20 newest orders cluster-wide?** No.
15. **What does vector ANN on Cassandra 5.0 require?** A vector column, an SAI vector index, an `ANN OF` query, and matching Java mapping/codecs across the stack.
16. **What is the first option to evaluate for a high-frequency API with strict chronological order?** Evaluate designing a read model aligned by partition/clustering keys.
17. **Why not add SAI to every column?** Indexes cost CPU, memory, disk, and maintenance work; many access patterns are not optimized by indexes anyway.
18. **When should an SAI index be considered good?** When realistic workloads prove acceptable latency/load and stable operations—not merely because CQL executes without error.

## 18. Summary

- **SAI** is a storage-engine-attached secondary index integrated into **Apache Cassandra 5.0**; it does not replace primary keys or read models.
- Use `CREATE INDEX ... USING 'sai'` and monitor `system_views.indexes` to ensure an index **is queryable** before shifting critical queries.
- SAI supports equality, numeric ranges, combined predicates, and collection indexing; **it does not automatically support full-text `LIKE`** or `UPDATE`/`DELETE` mutations based solely on indexed columns.
- Java driver 4.x can send CQL using SAI normally; **Spring Data Cassandra 4.5** adds `@SaiIndexed` for metadata/schema generation. The server must actually support SAI.
- **SAI vector indexes** serve ANN queries on `vector<float, N>` with specific server/driver/mapper prerequisites.
- Choose indexes by measuring **selectivity, token distribution, fan-out, write cost, SSTable/index metrics, and p95/p99**; for queries needing stable ordering and bounded partitions, read models remain a strategy worth prioritizing.

## References

1. [Apache Cassandra 5.0 — Indexing Concepts](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/indexing-concepts.html): primary indexing, 2i, and SAI across versions.
2. [Apache Cassandra 5.0 — Storage-Attached Indexing Overview](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/sai/sai-overview.html): concepts and usage scope.
3. [Apache Cassandra 5.0 — SAI Concepts](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/sai/sai-concepts.html): memtable/SSTable read/write paths and lifecycle management.
4. [Apache Cassandra 5.0 — SAI Quickstart](https://cassandra.apache.org/doc/stable/cassandra/getting-started/sai-quickstart.html): creating tables, indexes, sample data, and queries.
5. [Apache Cassandra 5.0 — Working with SAI](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/sai/sai-working-with.html): `CREATE INDEX`, maps/collections, queries, and vectors.
6. [Apache Cassandra 5.0 — SAI FAQ](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/sai/sai-faq.html): operators, column types, guardrails, partitioner, and limits.
7. [Apache Cassandra 5.0 — CREATE INDEX](https://cassandra.apache.org/doc/stable/cassandra/reference/cql-commands/create-index.html): `USING 'sai'` syntax and unsupported column types.
8. [Apache Cassandra 5.0 — Monitor SAI Indexes](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/sai/operations/monitoring.html): `system_views.indexes` and JMX metrics.
9. [Spring Data Cassandra 4.5 — @SaiIndexed JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/mapping/SaiIndexed.html): introduced in 4.5, index name, and options.
10. [Spring Data Cassandra 4.5 — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/4.5/object-mapping.html): mapping annotations, index creation, and schema generation impact.
11. [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): `@Query`, parameters, and mapping.
12. [Apache Cassandra Java Driver — Prepared Statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/prepared/): fixed CQL queries and safe bind values.
13. [Apache Cassandra 5.0 — Vector Search Quickstart](https://cassandra.apache.org/doc/stable/cassandra/getting-started/vector-search-quickstart.html): SAI vector indexes and `ANN OF`.
