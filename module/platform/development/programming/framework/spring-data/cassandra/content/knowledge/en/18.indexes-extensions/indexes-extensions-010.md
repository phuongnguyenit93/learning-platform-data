# Deploying Indexes, Waiting for Readiness, and Observing Load Impact

## Learning Objectives

After this lesson, you will be able to:

- Explain **why indexes are needed in Apache Cassandra**, when querying by partition key is the better option, and why an index does not turn Cassandra into a relational database supporting arbitrary filters.
- Distinguish **traditional secondary indexes (2i)**, **Storage-Attached Indexes (SAI)**, and version/distribution-specific extensions; avoid using index syntax unsupported by your cluster.
- Plan index deployments on live data: verify version, schema, selectivity, replication factor, topology, read/write traffic, disk space, and resource budgets.
- Understand three separate states: **DDL accepted**, **schema known by nodes**, and **historical data built into the index with the query path ready**.
- Write index-creation and diagnostic CQL, deploy via controlled migrations, and keep applications **from routing real traffic** until full verification completes.
- Observe impacts on read latency, write latency, CPU, heap/GC, disk I/O, compaction, index footprint, timeouts, unavailables, tombstones, and load resilience.
- Integrate indexed queries into **Spring Data Cassandra repositories**, **CassandraTemplate**, or the Java Driver while still enforcing query contracts, consistency, paging, and retries.
- Design canaries, stop conditions, rollbacks, index rebuilds when guided appropriately, and alternatives using **query-driven data tables**.
- Apply a runbook to deploy indexes to staging/production without confusing "`CREATE INDEX` succeeded" with "zero performance impact."

This lesson sits in the **Indexes and Extensions** chapter of **SPRING_DATA_CASSANDRA**. This module covers accessing Apache Cassandra via Spring Data Cassandra with entity mapping, repositories, `CassandraTemplate`, CQL, partition keys, consistency levels, paging, and performance control in distributed systems. In Cassandra, an index is a tool for **specific read paths**, not a shortcut replacing partition keys, clustering keys, and query-driven data modeling.

> **Operational principle:** `CREATE INDEX` completing does not mean the cluster has finished building the index over existing data, nor does it mean the new query is fast enough under real load. You must verify schema, build status on the relevant nodes, query results, and system impact before enabling the new read path.

## 1. Why Does Cassandra Require Thinking Differently About Indexes?

In an RDBMS, applications typically design normalized tables and add B-tree indexes to optimize `WHERE` / `ORDER BY` predicates. Cassandra prioritizes **placing rows frequently read together into the same partition** and using clustering columns to support ordering inside that partition.

For example, a product system has a base table:

~~~sql
CREATE TABLE products_by_id (
    product_id uuid PRIMARY KEY,
    brand text,
    category text,
    price decimal,
    status text,
    updated_at timestamp
);
~~~

The table's most efficient query looks up by `product_id`:

~~~sql
SELECT product_id, brand, category, price, status
FROM products_by_id
WHERE product_id = ?;
~~~

However, if a new requirement says:

> "View products belonging to a brand, optionally filtering by category."

then a query containing only `brand` lacks a partition key:

~~~sql
SELECT product_id, brand, category, price
FROM products_by_id
WHERE brand = ?;
~~~

Without a supporting index or access path, Cassandra generally does not execute this query the way a relational system with a B-tree index would. Depending on syntax and schema, the server rejects it or requires suitable filtering/scanning; **`ALLOW FILTERING` is not a default solution**.

There are two directions:

1. **Dedicated read table:** `products_by_brand` with `brand` as the partition key (potentially bucketed/sharded when a brand has very many products) and clustering aligned with UI needs.
2. **Supported index:** add an index on `brand` on the base table when query shape, selectivity, read/write ratio, and data size fit.

Choosing between the two depends on business questions, SLAs, data volume, selectivity, and operational capacity. An index does not automatically provide cluster-wide sorting or reduce partitions touched for every query type.

### 1.1. Three Read Paths, Three Strategies

| Query Path | Query-Driven Table | Supplementary Index | Notes |
| --- | --- | --- | --- |
| Product details by `product_id` | Ideal fit for `products_by_id` | Not needed | Direct partition key |
| Products by `brand`, bounded return count | Can build `products_by_brand` | Can evaluate SAI | Measure match counts and fan-out |
| Brand's top 20 products by `updated_at DESC` | Table partitioned by brand, clustered by time | Index on `brand` is **not enough** for global ordering | Needs an access pattern with explicit ordering |
| Reporting `COUNT(*)` of all products by status | Separate aggregate/read model | Do not assume indexes make COUNT free | Can incur heavy data scanning |
| Full-text search with relevance ranking, typo tolerance | Dedicated search system | Do not equate CQL indexes to search engines | Capabilities depend on technology |

**Rule:** Write out the target query first. If the query is a core read path with high throughput, low latency, and fixed ordering, a purpose-built table is usually the more predictable choice. An index makes sense when it genuinely supports a specific filter predicate at an acceptable operational cost.

## 2. Indexing Mechanisms: 2i, SAI, and Extensions

Cassandra has multiple generations and mechanisms of indexes. Names and support depend on **Apache Cassandra version**, distribution, and cluster configuration. Never copy syntax from another version's docs straight into production.

| Mechanism | Overview | Points to Watch |
| --- | --- | --- |
| Traditional secondary index (2i) | Node-local index on column values | Queries touching many partitions or with low selectivity can cause fan-out and slowdowns |
| Storage-Attached Index (SAI) | Index tied to SSTable storage layout, designed for more efficient filtering across supported predicates | Requires real cluster support; monitor build/compaction, disk footprint, and concurrency |
| SASI / legacy extensions | Version-specific extensions with varying limits and support status | Do not adopt as default for new deployments without verifying support/lifecycle |
| Distribution index/vector/search | May add proprietary APIs and semantics | Use only when matching the exact distribution, version, and workload |

In modern Apache Cassandra versions that include **SAI**, it is usually the candidate evaluated first for new indexed queries. However, **SAI is not present on every older cluster**. Examples in this lesson use `StorageAttachedIndex` syntax assuming a supporting environment; verify documentation and configuration for the Cassandra release you run.

### 2.1. 2i and SAI Are Not the Same DDL

Standard secondary index example:

~~~sql
-- Traditional secondary index mechanism in supporting versions:
CREATE INDEX IF NOT EXISTS product_brand_2i
ON catalog.products_by_id (brand);
~~~

SAI example:

~~~sql
-- Run only when your Apache Cassandra version supports SAI:
CREATE CUSTOM INDEX IF NOT EXISTS product_brand_sai
ON catalog.products_by_id (brand)
USING 'StorageAttachedIndex';
~~~

These are **two illustrative alternative options** for the same goal, not two commands to run simultaneously on one column. Clear index names simplify migration control and rollbacks. `IF NOT EXISTS` avoids name-collision errors in certain cases, yet **does not prove the existing index definition matches what you intended**: cross-check metadata.

### 2.2. Not Every Column or Expression Is Indexed Identically

Indexing support depends on CQL type (scalar, collection, UDT, frozen, vector, etc.), predicate form (equality, range, contains, etc.), and index implementation version. An index on `brand text` does not mean:

- You can filter with any CQL operator on any column.
- You get `LIKE '%text%'`, full-text ranking, stemming, and typo correction like a search engine.
- You get global `ORDER BY price ASC` or `ORDER BY updated_at DESC`.
- You can join tables or run arbitrary aggregations.
- You can query arbitrary elements inside collections/UDTs without matching syntax and support.

For vector search, geospatial search, or complex collections, check compatibility across **Cassandra server, driver, Spring Data mapping, and CQL syntax**; never assume having an index makes any query valid.

## 3. Planning Before Running CREATE INDEX

Before running a migration, draft an assessment sheet for the specific query. Example:

~~~text
Business requirement:
  Find products by brand on products_by_id

Current path:
  Only lookup by product_id is efficient

Proposed path:
  SELECT ... FROM products_by_id WHERE brand = ? LIMIT 20

Possible alternative:
  products_by_brand partitioned by brand/bucket with suitable clustering

Safety question:
  How much will creating and building the index affect a cluster under active writes?
~~~

### 3.1. Gather Minimum Baseline Facts

| Information Group | Questions |
| --- | --- |
| Version / distribution | Which Cassandra release is running? Is SAI available? |
| Topology | How many DCs, nodes, racks, RF? Are any nodes down or bootstrapping? |
| Schema | Keyspace, table, columns, types, primary key, existing indexes? |
| Volume | Rows/SSTables/bytes, partition sizes, TTLs, tombstone counts? |
| Selectivity | How many rows match the most popular brand? What does the long tail look like? |
| Workload | Read QPS, write QPS, p95/p99, peak-hour traffic? |
| Resources | Free disk, CPU, heap/GC, compaction backlog, disk throughput? |
| SLAs | Target latency for the new query, maximum impact allowed on existing traffic? |
| Migration | Who controls schemas; are there test windows, feature flags, and rollbacks? |
| Permissions | Does the migration account hold `CREATE INDEX` privileges in the keyspace? |

Selectivity is critical. If `brand='POPULAR'` matches millions of partitions, `LIMIT 20` does not automatically make the query cheap in all cases: finding the first matches can still touch many index segments, nodes/replicas, or filtering/consistency work. In particular, indexing low-cardinality fields like `status='ACTIVE'` can produce huge match sets.

Conversely, if looking up by `external_reference` is nearly unique, an index can serve bounded queries, though a **reference-keyed table** is still worth considering if it is a critical high-QPS read path.

### 3.2. Capture Baseline Metrics Before Changing Anything

Do not measure only the new query. During an index build, existing traffic can also suffer from shared resource contention.

Baseline metrics should cover:

- Latency p50/p95/p99 and timeouts of **existing** queries.
- Read/write throughput and driver concurrency/in-flight request levels.
- CPU, heap, GC pauses, disk read/write IOPS, and bandwidth.
- Compaction backlog, pending tasks, free disk space, and tombstone warnings.
- Node/coordinator read/write latency, unavailables, and dropped messages.
- Per-DC/per-node resources to avoid looking only at cluster averages.

Record measurement duration and traffic intensity. Never compare off-peak p99 before migration with peak-hour p99 after migration and blame the entire difference on the index.

### 3.3. Define Stop Conditions Before Starting

Example operational rule:

> "If p99 of critical read paths, timeout rates, or compaction backlogs exceed the threshold approved by operations during the observation window, stop ramping indexed traffic, halt the rollout, and investigate."

Never invent universal numeric thresholds for every cluster. CPU, disk, latency, and error-budget caps must be derived from your real baseline, SLAs, and capacity.

## 4. Preparing Schema and Creating SAI

Assume staging runs a Cassandra version supporting SAI and keyspace `catalog` was created with topology-appropriate replication. Create the illustrative table:

~~~sql
CREATE TABLE IF NOT EXISTS catalog.products_by_id (
    product_id uuid PRIMARY KEY,
    brand text,
    category text,
    price decimal,
    status text,
    updated_at timestamp
);
~~~

Key-based detail query:

~~~sql
SELECT product_id, brand, category, price, status
FROM catalog.products_by_id
WHERE product_id = ?;
~~~

To test querying by `brand`, create SAI:

~~~sql
CREATE CUSTOM INDEX IF NOT EXISTS product_brand_sai
ON catalog.products_by_id (brand)
USING 'StorageAttachedIndex';
~~~

**Important:** Use this DDL only when the server supports the `StorageAttachedIndex` class. In environments that do not support it, stop or use a mechanism supported by that version; never substitute `ALLOW FILTERING` to keep the same performance contract.

### 4.1. Indexed Query

~~~sql
SELECT product_id, brand, category, price, status
FROM catalog.products_by_id
WHERE brand = 'ExampleBrand'
LIMIT 20;
~~~

Once the index is ready, this query can leverage SAI to locate matching rows. However:

- There is no guaranteed order by `updated_at`, `price`, or `product_id`.
- `LIMIT 20` caps returned rows, yet **does not** enable a second page via offset.
- Performance depends on match counts, data distribution, server/driver versions, and workload.
- If multiple filters are needed, check operator support, execution plans, and selectivity of each index; never assume single-column indexes automatically optimize arbitrary combinations.

### 4.2. Querying Index Metadata

~~~sql
SELECT index_name, kind, options
FROM system_schema.indexes
WHERE keyspace_name = 'catalog'
  AND table_name = 'products_by_id';
~~~

`system_schema.indexes` reports **declared indexes** in the schema: name, kind, and options (depending on Cassandra version). It is **not** a universal indicator that building historical data has finished across all nodes.

In `cqlsh`, you can run:

~~~text
DESCRIBE TABLE catalog.products_by_id;
~~~

`DESCRIBE` is a `cqlsh` utility, not a CQL command for application prepared statements. Cross-check output against your migration, expected index name, and implementation class.

### 4.3. Note on IF NOT EXISTS

Re-running a migration:

~~~sql
CREATE CUSTOM INDEX IF NOT EXISTS product_brand_sai
ON catalog.products_by_id (brand)
USING 'StorageAttachedIndex';
~~~

may avoid creating a duplicate index when `product_brand_sai` already exists. However, that **does not** prove the existing index points to the right column, uses the right implementation, or is in a healthy build state. Post-checks must inspect the **actual definition** and readiness, not merely catch DDL exceptions.

## 5. Safe Deployment Phases

An index rollout can be structured into six phases:

~~~mermaid
flowchart TD
    A["0. Baseline & capacity"] --> B["1. Test in staging with data"]
    B --> C["2. Create index via migration"]
    C --> D{"3. Schema + build readiness?"}
    D -->|Not yet| E["Watch logs/metrics, keep traffic off"]
    E --> D
    D -->|Ready| F["4. Canary query at low load"]
    F --> G{"5. SLO and correctness met?"}
    G -->|No| H["Disable feature, investigate / rollback"]
    G -->|Yes| I["6. Ramp traffic, monitor writes & reads"]
~~~

### 5.1. Phase 0: Baseline and Capacity

- Verify the cluster is not experiencing outages, near-full disks, or dangerous compaction backlogs.
- Identify which nodes will build the index over existing data; data size dictates the workload.
- Document schema, CQL, expected query traffic, and the **non-index fallback plan**.
- Prepare dashboards, log/metric access, and controls to disable the new query path.
- Ensure sufficient disk, CPU, and I/O headroom to build and maintain the index.

### 5.2. Phase 1: Representative Staging

Test on a table with representative data covering:

- Row counts and brand/category distributions.
- SSTable counts, sizes, compaction strategies, TTLs, and tombstones.
- Write/update/delete and read rates.
- Both low- and high-cardinality values and queries matching many rows.

A staging table with 100 rows cannot prove an index will perform well on hundreds of millions of rows. If staging lacks full-scale data, reduce risk via narrow canaries and stricter stop thresholds.

### 5.3. Phase 2: Create Index Without Enabling Client Queries

Execute the migration within an approved window. Record:

- Timestamp and schema version.
- Exact CQL command and result.
- Index name, keyspace/table/column.
- Healthy nodes/DCs at creation time.
- Build/compaction status and any incidents.

Do not enable application code querying the index at the exact moment the build starts unless readiness across all relevant nodes is verified first.

### 5.4. Phase 3: Wait for Build and Verify Readiness

Perform the **multiple independent checks** detailed in Section 6 below. Schema propagation to nodes does not mean historical data is indexed yet. When builds take a long time, decide whether to throttle or reschedule based on metrics, not "we already waited 5 minutes."

### 5.5. Phase 4: Canary

Only after readiness passes, enable the new query for:

- A small, controlled fraction of requests.
- Brand values spanning varying selectivity.
- Results cross-checked against trusted sources or prepared test cases.
- Consistency levels and execution profiles matching (or closely resembling) production.

Wire a feature flag or routing policy so indexed traffic can be turned off **without** immediately dropping the index if issues surface.

### 5.6. Phases 5–6: Gradual Ramp and Extended Observation

After canary validation, step up request percentages gradually while watching p95/p99, timeouts, compaction, and write latency. Do not measure only the first few seconds; observe through flush/compaction cycles and peak hours. If the new query degrades the write path, re-evaluate the index's value against a dedicated read model.

## 6. Waiting for Index Readiness: Three Verification Layers

The most common point of confusion when deploying an index on existing data:

| Status Layer | How to Verify | Not Yet Sufficient to Claim |
| --- | --- | --- |
| **DDL accepted** | CQL `CREATE INDEX` returns success | Nodes received schema; build completed |
| **Schema agreement** | Node metadata/schema versions match | Historical data is indexed on every replica |
| **Build/query readiness** | Node build/index signals, smoke-test queries, and light-load metrics | SLAs still hold under full production load |

### 6.1. Layer 1 — Verify Schema Declaration

~~~sql
SELECT index_name, kind, options
FROM system_schema.indexes
WHERE keyspace_name = 'catalog'
  AND table_name = 'products_by_id';
~~~

Output should include `product_brand_sai` with options matching the expected index class/column for your version. If missing, check migration/permissions rather than firing a storm of DDL retries.

### 6.2. Layer 2 — Schema Agreement and Node Health

Reference operational commands (run only where permitted):

~~~text
nodetool status
nodetool describecluster
~~~

`nodetool status` shows nodes/DCs, up/down status, and data ownership; `describecluster` helps inspect schema versions depending on version. They **are not commands confirming SAI build completion**. If the cluster shows schema disagreement or down nodes, never rush traffic onto the new index.

### 6.3. Layer 3 — Actual Build Progress

When creating an index on a populated table, the implementation must build structures for existing SSTables. Observe:

- Server logs across **all relevant nodes/replicas** for index build progress, completion, or failures.
- Version-appropriate SAI implementation metrics/JMX/virtual views.
- Changes in disk footprint, CPU, I/O, and compaction/backlog during the build.
- Query errors indicating the index is unavailable or index read/bind failures, if emitted by your version.
- Topology stability: no nodes bootstrapping, replacing, or overloaded.

**Never assume a single CQL table or `nodetool` command across every Cassandra version returns `ready=true`.** Metric names, `nodetool` capabilities, and logs vary across releases. Your runbook must name the **exact version** and readiness signals supported by your operations team.

### 6.4. Controlled Smoke Tests

Once build-completion signals appear, run canary queries:

~~~sql
SELECT product_id, brand
FROM catalog.products_by_id
WHERE brand = 'ExampleBrand'
LIMIT 20;
~~~

Test all of:

- Values present **before creating the index**.
- Product values freshly written **after creating the index**.
- Values with zero records.
- Rare values and very common values.
- Updates and deletes on the indexed column, followed by reads verifying expected consistency.

Compare returned rows against trusted datasets/expected keys. A query returning 20 rows **does not prove all historical rows are indexed**, as `LIMIT 20` may touch only a slice of data.

### 6.5. Readiness in Multi-DC Clusters

If the new query will be called from multiple DCs, verify:

- Every DC has sufficient healthy nodes/replicas per RF.
- Index build and schema status across nodes capable of serving queries.
- Canary queries executed from **each deployment region** with proper local-DC routing.
- Concurrent read/write behavior and cross-DC latency.

Testing once against a coordinator in DC A **does not** guarantee every node in DC B is ready. `LOCAL_QUORUM` does not magically make an unbuilt index on certain replicas invisible; verify before multi-region rollout.

## 7. Observing Load Impact: Not Just Indexed Queries

An index carries costs across the **write, storage, and operational paths**. Adding a new index requires building over existing data, maintaining the index on inserts/updates/deletes, and managing index lifecycle across flushes and compactions.

### 7.1. Sources of Cost

~~~mermaid
flowchart LR
    A["INSERT / UPDATE / DELETE"] --> B["Base table"]
    A --> C["Index maintenance"]
    D["Existing SSTables"] --> E["Index build"]
    F["Flush / Compaction"] --> G["Index lifecycle work"]
    B --> H["CPU + Disk IO + Memory"]
    C --> H
    E --> H
    G --> H
    I["Indexed SELECT"] --> J["Index lookup + base row reads"]
    J --> H
~~~

Exact internals vary by index implementation and version. Nevertheless, measure **overall workload before and after**, not just the latency of the new `SELECT`.

### 7.2. Metrics to Monitor

| Group | Signals | What to Catch |
| --- | --- | --- |
| Existing reads | p50/p95/p99, read timeouts | Does the index build slow down previously stable read paths? |
| Indexed reads | p95/p99, result counts, query latency | Does SAI meet SLAs across different brand values? |
| Writes | write latency, throughput, write timeouts | Does maintenance/build slow the write path? |
| CPU / heap | CPU saturation, heap occupancy, GC pauses | Does index work pressure memory or CPU? |
| Disk | Read/write IOPS, bandwidth, free bytes | Does building cause heavy I/O or exhaust disk capacity? |
| Compaction | Pending tasks, bytes compacted, backlog | Does index work disrupt SSTable compaction cycles? |
| SAI / index | Build progress, index size, failures, version-specific query metrics | Are any nodes still building, failing index lookups, or spiking costs? |
| Distributed health | Unavailables, dropped messages, in-flight pools, retries/speculation | Does the new load destabilize coordinators or replicas? |
| Data | Tombstone warnings, TTLs, partition sizes | Are queries scanning dead records or hitting hot partitions? |
| Application | Error budget, HTTP p99, canary vs. control | Is any degradation visible to end users? |

Do not hardcode 70% CPU or 10 ms latency thresholds for all systems. Define **hourly baselines**, compare canary against control traffic, and tie alerts to approved SLAs.

### 7.3. Low-Cardinality Queries Easily Mislead

Suppose a table holds 50 million products, 40 million having `status='ACTIVE'`. An index on `status` matches the predicate yet can yield a huge candidate set; `LIMIT 20` does not guarantee the query stays cheap if it traverses many nodes/index segments to retrieve matching rows.

Therefore, when testing indexes:

- Do not test only rare values; test **hot values**.
- Do not measure only averages; p95/p99 and timeouts matter.
- Do not test only 1 request; drive concurrency near realistic load.
- Do not measure only `SELECT`; writes and compaction can degrade.
- Do not stop measuring right after build; measure after sustained index operation.

### 7.4. Compaction, TTLs, and Tombstones

If a table sees frequent `UPDATE`/`DELETE` traffic or uses TTLs, SSTable and index lifecycles incur extra work. Expired or deleted data does not disappear physically immediately. When indexed queries touch many rows or fetch base rows, tombstones and compaction pressure still affect latency.

Plan to observe through at least several flush/compaction cycles under real workloads rather than ending verification as soon as the first canary query passes.

## 8. Indexed Queries Do Not Remove CQL Limits

Suppose SAI is created on `brand`. The query:

~~~sql
SELECT product_id, brand, category, price
FROM catalog.products_by_id
WHERE brand = 'ExampleBrand'
LIMIT 20;
~~~

can use the index. Yet the following requests still require separate consideration:

- "Sort all products of a brand by `price ASC`."
- "Jump to page 500."
- "Count all matching products accurately in real time."
- "Combine 20 arbitrary user-selected filters."
- "Fuzzy keyword search with relevance ranking."
- "Join products, inventory, and orders by foreign key."

An index does not create a global B-tree order or a full RDBMS query planner. In distributed storage, every added predicate can alter fan-out, nodes/replicas queried, latency, and resource consumption.

### 8.1. You Can Add a Second Index, but Measure It

If your SAI version supports combining required conditions, you may evaluate adding an index on `category`:

~~~sql
-- Second index only after an independent cost/benefit assessment:
CREATE CUSTOM INDEX IF NOT EXISTS product_category_sai
ON catalog.products_by_id (category)
USING 'StorageAttachedIndex';
~~~

The application may want:

~~~sql
SELECT product_id, brand, category, price
FROM catalog.products_by_id
WHERE brand = 'ExampleBrand'
  AND category = 'Laptop'
LIMIT 20;
~~~

Verify syntax, planner/index support, and performance of this combination on your real Cassandra version. Each added index means **extra write maintenance overhead**, disk footprint, and potential compaction load. Never slap indexes onto every field "for future flexibility."

### 8.2. `ALLOW FILTERING` Is Not a Safe Fallback

When an index is not yet created or ready, never automatically fall back to:

~~~sql
-- NOT recommended as a production fallback:
SELECT *
FROM catalog.products_by_id
WHERE brand = 'ExampleBrand'
ALLOW FILTERING;
~~~

`ALLOW FILTERING` may permit a query that reads and filters unpredictable volumes of data; as the table grows, cost can explode and crush the entire cluster. Safer fallbacks are **keeping the previous query path**, using an existing read model, or temporarily disabling the feature with a clear message.

### 8.3. Paging and LIMIT on Indexed Queries

`LIMIT 20` caps **total rows returned by CQL**, while the driver's `setPageSize(20)` controls the target fetch size per round trip. For subsequent pages, use paging state/cursors; Cassandra has no general `OFFSET 50000 LIMIT 20`.

~~~java
PreparedStatement prepared = session.prepare(
    "SELECT product_id, brand, category, price " +
    "FROM catalog.products_by_id WHERE brand = ?"
);

BoundStatement statement = prepared.bind(brand)
    .setPageSize(20)
    .setIdempotent(true);
~~~

If the service only needs at most 20 rows, put `LIMIT 20` into the CQL or corresponding API contract. Never fetch unbounded results into a `List` and display only 20: the driver may fetch multiple pages and generate heavy load.

Moreover, row order from an indexed query must not be treated as a stable business ordering. If the UI needs ordering by `price` or `updated_at`, use a table with matching clustering order or a search engine with appropriate sorting contracts.

### 8.4. COUNT Is Not Free Just Because an Index Exists

~~~sql
SELECT COUNT(*)
FROM catalog.products_by_id
WHERE brand = 'ExampleBrand';
~~~

Even when permitted by the version/query, computing total matches can still traverse many results rather than reading an instant count metadata counter. If the UI requires "about N products", consider as-of-time aggregates, analytics jobs, or caches, with explicit update and reconciliation rules.

## 9. Using Indexes Through Spring Data Cassandra

Spring Data Cassandra handles entity and query mapping, yet **does not guarantee index readiness** and does not turn CQL lacking proper keys/predicates into an efficient access pattern.

### 9.1. Entity for the Base Table

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("products_by_id")
public class ProductById {

    @PrimaryKey("product_id")
    private UUID productId;

    @Column("brand")
    private String brand;

    @Column("category")
    private String category;

    @Column("price")
    private BigDecimal price;

    @Column("status")
    private String status;

    @Column("updated_at")
    private Instant updatedAt;

    public ProductById() {
    }

    // Constructors, getters, and setters...
}
~~~

Entities must map to the right keyspace/table and CQL types. `@Table("products_by_id")` does not ask Cassandra to create SAI. When Spring Boot uses `spring.cassandra.schema-action: none`, schemas/indexes must be managed by external migrations.

### 9.2. CassandraTemplate Querying an Indexed Column

~~~java
import java.util.List;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public class ProductSearchReader {

    private final CassandraTemplate template;

    public ProductSearchReader(CassandraTemplate template) {
        this.template = template;
    }

    public List<ProductById> findByBrand(String brand) {
        Query q = Query.query(
            Criteria.where("brand").is(brand)
        ).limit(20);

        return template.select(q, ProductById.class);
    }
}
~~~

`CassandraTemplate` uses entity metadata to build and map CQL. The query behaves as expected only when **a matching index actually exists and is ready on the cluster**, or another valid access path exists. The template does not wait for background index builds to complete.

If the application needs a DTO return type, you can use fluent projections (depending on Spring Data version) or CQL selecting only needed columns, yet projections **do not** fix a query path or turn a scan into an index lookup.

### 9.3. Repository with Explicit CQL

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductByIdRepository
        extends CassandraRepository<ProductById, UUID> {

    @Query(
        "SELECT product_id, brand, category, price, status, updated_at " +
        "FROM products_by_id " +
        "WHERE brand = :brand LIMIT 20"
    )
    List<ProductById> findFirstTwentyByBrand(
        @Param("brand") String brand
    );
}
~~~

This is a **read path dependent on SAI/secondary index**. Never enable this method for all traffic just because it compiles. Index migration and readiness must finish first. If called against a schema lacking a suitable index path, the server may raise an error or require filtering/scanning unexpectedly.

### 9.4. Java Driver and Prepared Statements

When explicit consistency, timeout, and page size are needed:

~~~java
import java.time.Duration;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.ConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

PreparedStatement prepared = session.prepare(
    "SELECT product_id, brand, price " +
    "FROM catalog.products_by_id WHERE brand = ? LIMIT 20"
);

BoundStatement statement = prepared.bind(brand)
    .setConsistencyLevel(ConsistencyLevel.LOCAL_QUORUM)
    .setTimeout(Duration.ofSeconds(2))
    .setPageSize(20)
    .setIdempotent(true);
~~~

Values above are illustrative; choose them from actual RF, local DC, and SLAs. `setIdempotent(true)` fits pure `SELECT` queries, though it does not automatically make retries of index-related mutations safe.

### 9.5. Managing Schemas via Migrations

Do not let every Spring Boot instance run index-creation DDL uncoordinated at startup, especially across dozens of pods:

~~~yaml
spring:
  cassandra:
    keyspace-name: catalog
    local-datacenter: dc1
    schema-action: none
~~~

This configuration shows the application **does not auto-generate schemas**; index DDL is executed by an operations-controlled migration workflow. DC and keyspace names must match your real environment. The application retains appropriate `SELECT`/`INSERT`/`UPDATE` privileges; DDL belongs to the migration pipeline with least-privilege scoping.

## 10. Write Path, Compaction, and Index Lifecycle

When an index exists, a mutation on the base table must maintain corresponding structures. Exact impact varies across SAI/2i and versions, yet three phases require monitoring:

1. **Initial build:** indexing existing data and SSTables.
2. **Steady-state writes:** new inserts, updates to indexed columns, deletes, or TTL expirations.
3. **SSTable lifecycle:** flushes, compactions, streaming/repairs, and administrative actions involving index work.

An index is not a denormalized table manually updated by the application through another repository. For Cassandra-supported indexes, the server maintains index structures tied to base data. However, if a **separate business read model** exists (e.g., `products_by_brand`), Spring Data does not sync it automatically; the application must manage its own write path.

### 10.1. Updating Indexed Column Values

Example:

~~~sql
UPDATE catalog.products_by_id
SET brand = 'NewBrand'
WHERE product_id = ?;
~~~

Queries for `brand='OldBrand'` and `brand='NewBrand'` must be tested under realistic consistency and mutation states. Indexes are designed to reflect base updates, yet reading from a lagging replica or during timeouts/compaction can exhibit behaviors your SLAs must account for.

Transitioning business state across multiple denormalized tables remains completely separate from maintaining a single table's physical index.

### 10.2. TTLs and Deletes

~~~sql
DELETE FROM catalog.products_by_id
WHERE product_id = ?;
~~~

Cassandra uses tombstones to mark deleted data; physical cleanup depends on lifecycle, repairs, and compaction. On tables with heavy TTLs/deletes, monitor query latency, tombstone scans, disk footprint, and index maintenance. Never assume deleting a row immediately reclaims every byte inside the index.

### 10.3. Repair and Rebuilding Indexes

When severe issues arise from missing or corrupt indexes, verify:

- The Cassandra version and index implementation in use.
- Which nodes/partitions are affected.
- The error type and evidence in logs/metrics.
- Rebuild/recreate feasibility and I/O/disk cost.
- How to disable the new query path during remediation.

Never run cluster-wide rebuild/repair/compaction commands blindly just because one canary slowed down. Commands like `nodetool rebuild_index` (if supported by your version) must be checked for exact version syntax/semantics and receive operational approval, as they generate heavy load. Rebuilding does not replace root-cause analysis.

## 11. Rollback: Disable Features First Before Altering Schema

An index rollout should have **two rollback tiers**.

### 11.1. Tier 1 — Disable the Indexed Query Path

If the new query causes timeouts, degrades writes, or returns wrong results:

1. Turn off the feature flag/routing for the indexed query.
2. Fall back to the old endpoint, an existing read model, or return a temporary unsupported notice.
3. Preserve metrics and logs for investigation.
4. Ensure in-flight requests drain within safe deadlines/timeouts.
5. Re-enable only after root cause, readiness, and performance checks pass.

This usually cuts risk quickly without forcing immediate schema changes.

### 11.2. Tier 2 — Drop the Index via Migration

If you conclude the index is not worth keeping, plan:

~~~sql
DROP INDEX IF EXISTS catalog.product_brand_sai;
~~~

Check `DROP INDEX` syntax and permissions against your Cassandra version and deployment. Dropping an index frees storage structures per the implementation's lifecycle, yet **never assume disk I/O and capacity snap back to baseline instantly**. Monitor the operation and verify post-DDL state.

**Important:** Before running `DROP`, confirm zero production query paths still depend on the index. If any remain, queries will fail or fall back into bad behavior. Recreating later will re-incur full historical build costs.

### 11.3. Keep Evidence to Inform Decisions

Rollback notes should capture:

- Which query/feature was disabled and canary start/stop times.
- Before/after latency, error, CPU, disk, and compaction data.
- Which nodes/DCs built slowly or raised errors.
- Index definition and migration version.
- Next steps: tune query, replace with a read model, keep index with QPS caps, or remove permanently.

Never declare an index successful merely because "queries run"; total cluster impact is the operational criterion.

## 12. Example Deployment Runbook from Staging to Production

A solid runbook defines explicit checkpoints and owners. Below is a customizable template.

### Step 1 — Confirm Environment

~~~text
[ ] Cassandra version/distribution supports SAI
[ ] Finalized keyspace/table/column/type
[ ] Evaluated alternative: products_by_brand
[ ] Have baseline read/write SLAs and metrics
[ ] Sufficient disk/capacity headroom for index build
[ ] All DCs/nodes/replicas are healthy
[ ] Feature flag exists to turn off the new query
[ ] Assigned owner monitoring deployment and stop conditions
~~~

### Step 2 — Create Schema in Staging

~~~sql
CREATE CUSTOM INDEX IF NOT EXISTS product_brand_sai
ON catalog.products_by_id (brand)
USING 'StorageAttachedIndex';
~~~

Inspect metadata:

~~~sql
SELECT index_name, kind, options
FROM system_schema.indexes
WHERE keyspace_name = 'catalog'
  AND table_name = 'products_by_id';
~~~

Compare the schema against the desired definition. If an index with the same name targets the wrong column or implementation, halt the migration to resolve the conflict; never treat `IF NOT EXISTS` as technical success.

### Step 3 — Monitor Builds Across Nodes

~~~text
[ ] Schema agreement verified
[ ] No relevant nodes down or below RF
[ ] Logs/metrics confirm build completion for the running version
[ ] Zero unresolved build or index availability errors
[ ] Disk, CPU, I/O, heap, and compaction remain within thresholds
[ ] Existing read/write traffic has not degraded outside error budgets
~~~

There is no universal wait time. Large tables, SSTable counts, topology, and live load can make build durations diverge wildly between staging and production.

### Step 4 — Reconcile Data

Prepare a few products that existed before `CREATE INDEX`, some freshly inserted, and some with updated `brand`. Run:

~~~sql
SELECT product_id, brand, price
FROM catalog.products_by_id
WHERE brand = 'ExampleBrand'
LIMIT 20;
~~~

Compare results against expected keys from a controlled test dataset. Test empty values, non-existent values, and high-match brands. Verify not only that rows return, but also that zero index build/availability errors occur on coordinators and replicas used.

### Step 5 — Run Controlled Benchmarks

Ramp load gradually, including:

- Direct queries by `product_id` (control).
- New queries by `brand` (indexed).
- Mixed read/write workloads at representative QPS.
- Concurrent inserts/updates/deletes of `brand` while querying.
- Multiple brands with skewed distributions.

Log numbers alongside baseline, p95/p99, tail timeouts, and write-path impact. If SLAs fail, halt before moving to production.

### Step 6 — Production DDL Under Existing Traffic

Create the index once via migration while keeping new traffic off. Confirm schema and build status across production topology, especially every DC the app may hit.

### Step 7 — Enable Canary

Enable the query via feature flag for a small traffic slice. Watch dashboards; keep the kill switch ready. Never raise percentages simply because no exceptions appeared in the first few requests.

### Step 8 — Ramp Traffic and Evaluate Long-Term Impact

If the canary stays accurate and stable, ramp up gradually; record impact across flush/compaction cycles and peak hours. Re-assess index benefit vs. maintenance cost before declaring deployment complete.

## 13. Practice Exercise: Deciding Between an Index and a Separate Table

### 13.1. Requirements

A catalog has:

- 10 million products.
- Primary query: lookup by `product_id`.
- Secondary query: find products by `brand`, returning up to 20 items.
- Upcoming query: "20 most recently updated products by `brand`".

You need to design a rollout that does not disrupt the detail-lookup API.

### 13.2. Design Questions

**A.** Should you immediately add an index on `brand` to support both secondary queries?

Hint: an index can support **filtering by brand** within version/query limits, yet it does not guarantee **sorting all products of a brand by `updated_at`**. The sorted query usually needs a brand-keyed table with appropriate clustering keys/bucketing, or a search/index system with matching sort semantics.

**B.** Can you create SAI and immediately switch 100% of traffic on?

No. You must wait for schema agreement, node/implementation build readiness, correctness smoke tests, and canary performance checks.

**C.** Why must you also benchmark the existing `product_id` query?

Index builds and maintenance share resources with existing traffic. Improving brand queries could degrade product-detail p99; a rollout succeeds only when the entire system stays within SLAs.

**D.** If `brand='PopularBrand'` matches 3 million rows, does `LIMIT 20` make the query as cheap as `WHERE product_id=?`?

No. Indexed queries and partition-key lookups use different access paths; selectivity, fan-out, load, and index layout must be measured separately.

**E.** If the migration succeeds and `system_schema.indexes` lists the index name, can it be considered "ready"?

Not yet. That is only the declaration layer; verify build progress/completion on relevant nodes and run query smoke tests.

### 13.3. Proposing a Dedicated Table for the Sorted Feed

If the product needs a recently-updated list per brand, you can design:

~~~sql
CREATE TABLE catalog.products_by_brand_month (
    brand text,
    month_bucket text,
    updated_at timestamp,
    product_id uuid,
    category text,
    price decimal,
    status text,
    PRIMARY KEY ((brand, month_bucket), updated_at, product_id)
) WITH CLUSTERING ORDER BY (
    updated_at DESC,
    product_id ASC
);
~~~

Query:

~~~sql
SELECT product_id, updated_at, category, price
FROM catalog.products_by_brand_month
WHERE brand = ?
  AND month_bucket = ?
LIMIT 20;
~~~

This table enables ordered reads within a `brand/month` partition. If `updated_at` changes, because it is a clustering key, you must handle both old and new key rows, denormalized synchronization, and tombstones. `month_bucket` bounds partition size, though reading across multiple months requires application-level cursors and merging.

This trades **an extra table and write cost** for a clear, ordered read path. There is no universal rule saying "indexes are always good" or "never use indexes"; decide based on access patterns and real measurements.

### 13.4. Integration Test Cases in Spring Data

With the `ProductById` entity declared, test these scenarios:

| Test Case | Expectation to Verify |
| --- | --- |
| Query by ID without index | Continues reading; p99 shows no significant regression after rollout |
| Query by brand on staging before index | Never treat `ALLOW FILTERING` as an SLA-compliant fallback |
| Query by brand after index and readiness | Results match data fixtures with zero errors |
| Insert new product with indexed brand | Brand query reflects write per chosen consistency level |
| Update product's brand | No lingering stale results; verify sync and index lifecycle |
| Delete product with index | Tombstones/compaction cause no abnormal load spikes |
| Very popular brand value | Latency, resources, and timeouts stay within SLAs |
| Query adding category filter | Enable only if version/index supports it, benchmarked, with separate migration |
| Node down / multi-DC | Verify availability and build status in each region |
| Feature flag OFF | Stops sending new index-dependent queries |
| Experimental index DROP | Zero remaining query paths depend on it |
| Index recreate | Re-runs full build, readiness, and benchmark checks |

## 14. Common Mistakes

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `CREATE CUSTOM INDEX` fails | Cluster/version lacks SAI or missing privileges | Check version, index class, and DDL permissions |
| DDL succeeds, yet queries error | Schema/index not ready or unsupported CQL | Check agreement, build logs/metrics, schema, and query |
| `system_schema.indexes` lists index, yet canary returns wrong data | Metadata does not prove full build or test data is flawed | Verify builds on replicas and compare against source data |
| Existing SELECT p99 spikes after CREATE | Build competes for CPU/I/O/compaction | Pause ramp, throttle load, check capacity and window |
| High write latency once index is active | Index maintenance, compaction, or heavy writes | Compare against baseline, evaluate cost vs. benefit |
| Free disk drops unexpectedly | Index footprint, build, or lifecycle files | Monitor index size, SSTables/compaction, and capacity |
| Queries for popular brands are very slow | Huge match counts, low selectivity/high fan-out | Benchmark hot values; consider a read model |
| `ORDER BY updated_at DESC` does not behave as expected | Indexed filters do not create global ordering | Design a table with brand + clustering order |
| Using `ALLOW FILTERING` to dodge index errors | Unbounded scanning/filtering | Disable indexed path; fix schema/query instead of forcing scans |
| `LIMIT 20` still has high p99 | Index lookup and underlying reads can be costly | Inspect data skew, node metrics, query plan/tracing |
| Using one canary to declare multi-DC readiness | DCs/nodes differ in readiness | Verify each region, routing, and CL |
| Assuming `IF NOT EXISTS` guarantees schema match | Name exists, yet definition may differ | Query `system_schema.indexes` and compare |
| Dropping index breaks application | Query path still depends on index | Toggle off feature/route first, then run migration |
| Adding indexes everywhere because every field has a filter | Cumulative write/disk/compaction costs surge | Prioritize high-value queries, measure, and cap index counts |

## 15. Self-Check Questions

**Question 1.** Why is `CREATE INDEX` returning success insufficient to enable indexed traffic?

*Hint:* Schema declaration, schema agreement, and index build/query readiness are three separate states.

**Question 2.** Does `nodetool status` prove an index build has finished?

*Answer:* No. It reports node/topology state, not index readiness over existing data.

**Question 3.** Why must you measure p99 of the existing `WHERE product_id=?` query after creating SAI on `brand`?

*Hint:* Initial builds, write maintenance, and compaction share CPU, I/O, and disk resources.

**Question 4.** Does an index on `brand` guarantee `ORDER BY price ASC` across all matching products?

*Answer:* No. Index filters do not automatically create global sorting on another column.

**Question 5.** When no suitable SAI exists, why not add `ALLOW FILTERING` by default?

*Hint:* It can trigger scans/filtering across many partitions, causing timeouts and unpredictable load.

**Question 6.** Two queries for the same brand: one returns 50 matches and the other 2 million. Should you benchmark only the first?

*Answer:* No. Test both rare and popular values and real distributions.

**Question 7.** What does `system_schema.indexes` verify?

*Hint:* Index existence and definition in the schema—not a universal readiness flag.

**Question 8.** Why does SAI not automatically sync an application-created `products_by_brand` table?

*Hint:* Cassandra maintains a table's physical index, whereas a read model is a separate business table needing its own write path.

**Question 9.** Why turn off queries via a feature flag before running `DROP INDEX`?

*Hint:* Avoids breaking requests still relying on the index; dropping and recreating also incurs rebuild costs.

**Question 10.** Why are `LIMIT 20` and `setPageSize(20)` not the same thing?

*Hint:* `LIMIT` caps total CQL rows; page size only sets the target fetch size per round trip.

**Question 11.** If production spans two data centers, where must readiness be confirmed?

*Hint:* Across all nodes/replicas/regions actually serving queries, not just a single coordinator.

**Question 12.** When should you prefer `products_by_brand_month` over just putting SAI on `brand`?

*Hint:* When business rules require strict `updated_at DESC` ordering, high throughput, predictable latency, and bucketed pagination.

## 16. Production Deployment Checklist

- **Version:** confirmed Apache Cassandra/distribution supports the chosen index type; never copy DDL from another version.
- **Query-driven:** have concrete CQL and business SLAs; compared index vs. partition/clustering table options.
- **Selectivity:** know value distributions; tested both rare matches and common/hot values.
- **Schema:** verified tables, columns, types, primary keys, existing indexes, and migration versions.
- **Capacity:** captured baselines for CPU, disk, heap, compaction, throughput, p95/p99, and error budgets.
- **Permissions:** migration pipeline holds proper DDL rights; runtime apps do not need `CREATE INDEX` privileges.
- **Build:** never treat DDL accepted or schema agreement as index-ready; inspect version-appropriate logs/metrics on relevant nodes.
- **Canary:** validated old/new data, multi-region queries, CL, and representative workloads.
- **Traffic:** ramp behind feature flags with defined stop conditions and dashboards.
- **Read + write:** monitor latency and errors across existing queries, indexed queries, and mutations.
- **Paging:** use `LIMIT`, page size, and cursors appropriately; never promise SQL OFFSET or global `ORDER BY`.
- **Consistency:** aligned RF/DC, `LOCAL_ONE`/`LOCAL_QUORUM`, and stale-data tolerances.
- **Lifecycle:** watch index disk footprint, flush/compaction, TTLs, tombstones, and node recovery events.
- **Rollback:** disable indexed path first, `DROP` only when safe, and keep rebuild runbooks ready.
- **Maintenance:** assigned metric owners, log access, and reconciliation procedures for anomalous results.
- **No STEP_6 QA here:** the STEP_4 article is knowledge content; in-depth academic testing/evaluation steps are carried out in the subsequent flow.

## References

- [Apache Cassandra — Documentation](https://cassandra.apache.org/doc/latest/): verify SAI features, secondary indexes, CQL, and operational commands per server version.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html): `CREATE INDEX`, `SELECT`, partition keys, `LIMIT`, consistency, and query constraints.
- [Spring Data Cassandra — Reference](https://docs.spring.io/spring-data/cassandra/reference/): mapping, repositories, `CassandraTemplate`, and schema configuration.
- [Apache Cassandra Java Driver](https://apache.github.io/cassandra-java-driver/): prepared statements, request options, paging, and metrics (choose docs matching your driver version).
- [Apache Cassandra Operations](https://cassandra.apache.org/doc/latest/cassandra/managing/): `nodetool`, node health, logging, compaction, and operational guides.

## Conclusion

Deploying an index in Cassandra is **a data-infrastructure change with direct load impact**, not just adding a `CREATE INDEX` statement. Success requires picking the right query, index implementation, and version; verifying metadata, schema agreement, **and build readiness across replicas**; and only then enabling canaries, ramping traffic, and tracking reads/writes, CPU, disk, heap, compaction, timeouts, and consistency.

In **SPRING_DATA_CASSANDRA**, repositories, `CassandraTemplate`, and the Java Driver issue CQL but **do not replace index operational ownership**. A well-chosen SAI index can unlock useful filtering paths, yet it will not solve arbitrary sorting, counting, offset pagination, or synchronizing multiple denormalized tables. For core queries requiring strict ordering and SLAs, compare directly against a table designed with partition and clustering keys. Declare a rollout complete only when data accuracy, readiness, and cluster-wide performance all remain within acceptable bounds.
