# Distinguishing the Wide-Column Model from Relational Tables and Columnar Analytical Warehouses

## 1. Three Concepts Easily Confused Because All Share "Rows" and "Columns"

When exploring NoSQL, you will see **wide-column databases**, **column-family stores**, **relational databases**, and **columnar databases** all using the words *table*, *row*, and *column*. Yet these words describe **different aspects** of a storage system:

- The **wide-column / column-family model** focuses on organizing data by **row key or partition key**, related columns/cells, and pre-designed access paths. Apache Cassandra, Apache HBase, and Google Cloud Bigtable are prominent examples, even though their exact models are not identical.
- The **relational model** organizes data into **relations** with schemas, attributes, keys, and relational operations. An RDBMS such as PostgreSQL provides SQL, JOINs, constraints, and transactions within the capabilities of the product and configuration.
- A **columnar analytical store** primarily refers to **physically laying out data by column** and techniques for reading large datasets for aggregation. ClickHouse, systems using Parquet, and many data warehouses leverage columnar storage for OLAP workloads.

**You cannot infer from the word "column" that a wide-column database stores data the same way or serves the same queries as a columnar analytics engine.** Likewise, table-like syntax in Cassandra CQL does not mean those tables share the semantics and query capabilities of relational tables.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish three layers: **logical model**, **keys and access patterns**, and **physical storage layout**.
2. Read a Cassandra/Bigtable design without imposing assumptions from relational SQL.
3. Explain why columnar analytical stores excel at aggregating millions of rows yet do not automatically replace wide-column stores for key-based lookups.
4. Choose appropriate access paths for transactional, event, time-series, and analytical workloads.
5. Recognize misconceptions around JOINs, indexes, transactions, partitioning, schemas, and "flexible columns."

## 2. Conceptual Comparison Map

| Perspective | Relational Tables | Wide-Column Model | Columnar Analytical Store |
|---|---|---|---|
| Core focus | Data as relations and relational operations | Accessing rows/row groups via designed row keys or partition keys | Reading and computing over vast row counts, often touching only a few columns |
| Examples | PostgreSQL, MySQL | Cassandra, HBase, Bigtable | ClickHouse, Parquet-based systems / columnar warehouses |
| Logical structure | Tables, rows, columns, primary/foreign keys, relations | Keyspace/table or row key + column family + qualifier, depending on product | Tables/events/datasets; often presented via SQL |
| Common strengths | Flexible queries, JOINs, data integrity, transactional workloads | High-volume reads/writes by key/partition and predetermined access patterns | Scanning, filtering, grouping, aggregating over massive datasets |
| Efficient access | Depends on indexes, optimizer, statistics, partitioning | Heavily depends on partition key/row key and clustering/range | Often leverages reading only needed columns, compression, and block processing |
| JOINs | Standard operation in relational SQL | Not provided by default; Cassandra CQL lacks general relational JOINs | Many OLAP engines support SQL JOINs; cost varies by engine |
| Transactions | Many RDBMSs provide ACID and isolation levels | Atomicity/transaction scope varies by product and operation | Transaction scope and update mechanics vary by engine |
| Schema | Typically declares data types and constraints | Cassandra CQL has declared schemas; Bigtable/HBase have a more flexible column model | Has logical schema or column metadata, often tied to analytics pipelines |
| Notable costs | JOINs, indexes, locking/MVCC, multi-table writes | Hot partitions, wide partitions, tombstones, duplicated data, off-key queries | High-volume scans, ingestion, merges/compaction, data freshness |
| First question | "What relationships and invariants does the data have?" | "Which keys will the application read and write by?" | "Which columns and how many records must be analyzed?" |

This table is a **directional map**. It does not define every feature of every product: an RDBMS can have columnstore indexes; an analytical store can support point lookups; a wide-column store can offer extended indexing mechanisms. Real decisions must rest on version documentation, configuration, and workload measurements.

## 3. One Dataset, Three Perspectives

Suppose an IoT system ingests temperature readings from devices.

| tenant_id | device_id | observed_at (UTC) | temperature_c | battery_pct |
|---|---|---|---:|---:|
| t17 | d42 | 2026-11-14 08:00 | 28.1 | 93 |
| t17 | d42 | 2026-11-14 08:01 | 28.3 | 93 |
| t17 | d77 | 2026-11-14 08:00 | 30.2 | 77 |
| t21 | d15 | 2026-11-14 08:00 | 26.9 | 81 |

The application has three types of questions:

- **Q1:** Get the 20 newest readings for **one device** on **one day**.
- **Q2:** Update or look up metadata for a device, while managing relationships across devices, customers, and contracts.
- **Q3:** Compute **daily average temperature** across **all devices** over three months.

All three use data with rows and columns, yet their **access paths** differ starkly. A layout serving Q1 is not necessarily good for Q3, and Q2 carries business constraint requirements that cannot be judged solely by write throughput.

### 3.1. Visualizing Access Structures

```mermaid
flowchart LR
    A["Data read requirement"] --> B{"Primary access path?"}
    B -->|"By ID, relationships, and varied predicates"| C["Relational tables + indexes/JOINs"]
    B -->|"By known partition/row key"| D["Wide-column: partition → related rows/cells"]
    B -->|"Aggregating across many records"| E["Columnar analytics: read required columns"]
```

These three choices can **cooperate within the same system**. They can also have overlapping capabilities; the diagram simply clarifies design thinking.

## 4. Relational Tables: Tables as Relations and SQL Objects

In an RDBMS, a table normally has explicit column structures, data types, and constraints. To store IoT readings, a simple design might include:

```sql
-- Syntax example close to PostgreSQL.
CREATE TABLE devices (
    tenant_id       text NOT NULL,
    device_id       text NOT NULL,
    display_name    text NOT NULL,
    installed_at    timestamptz,
    PRIMARY KEY (tenant_id, device_id)
);

CREATE TABLE readings (
    tenant_id       text NOT NULL,
    device_id       text NOT NULL,
    event_id        uuid NOT NULL,
    observed_at     timestamptz NOT NULL,
    temperature_c   numeric(6,2),
    battery_pct     integer,
    PRIMARY KEY (tenant_id, device_id, event_id),
    FOREIGN KEY (tenant_id, device_id)
        REFERENCES devices(tenant_id, device_id)
);

CREATE INDEX readings_device_time_idx
    ON readings (tenant_id, device_id, observed_at DESC);
```

Key points:

- The `readings` table holds uniformly structured records and can declare a **foreign key** referencing `devices`.
- The RDBMS can use **indexes** to accelerate certain access paths and a **query optimizer** to pick execution plans.
- SQL can JOIN data across multiple tables to answer business questions.
- Transactions can group multiple mutations and maintain invariants within chosen capabilities and isolation levels.

To fetch a device's 20 newest measurements:

```sql
SELECT observed_at, temperature_c, battery_pct
FROM readings
WHERE tenant_id = 't17'
  AND device_id = 'd42'
ORDER BY observed_at DESC
LIMIT 20;
```

SQL itself does not guarantee fast queries; performance depends on indexes, table size, data distribution, statistics, and execution plans. The defining trait of the relational model is **flexible expression of filters, JOINs, and aggregates**, together with data-constraint enforcement.

### 4.1. Relational Primary Keys and Wide-Column Partition Keys Do Not Mean the Same Thing

In an RDBMS, `PRIMARY KEY` primarily enforces **uniqueness** and `NOT NULL` constraints on the chosen attribute set. The system typically builds a corresponding index, yet primary-key placement is not always a mandatory rule governing physical data distribution across nodes.

In Cassandra, a CQL table's `PRIMARY KEY` also encodes the **partition key** and **clustering columns**: it dictates how partitions are located and logical row order inside each partition. Ignoring this distinction easily leads to writing queries incompatible with the data model.

### 4.2. Having a Schema Does Not Mean "Row-by-Row Processing Only"

An RDBMS may store data primarily row-wise while still using indexes, partitioning, materialized views, vectorized execution, or columnstore extensions/indexes depending on the product. Do not claim "SQL = always reads entire rows" because planners can serve queries from indexes or other optimized structures.

**The relational model concerns logical data representation and manipulation.** How bytes sit on disk or in memory is a separate implementation decision.

## 5. Wide-Column: Designing Around Row Keys or Partition Keys

The wide-column group is named after early systems organizing data into rows capable of holding many key-addressed columns/cells and/or column groups. Still, "wide-column" is a broad classification label, not a single API or storage format standard.

### 5.1. Bigtable/HBase Column-Family Thinking

A Bigtable-style model can be pictured as a sparse mapping across row key, column, and timestamp version:

\[
(\text{row key},\ \text{column family:qualifier},\ \text{timestamp}) \longrightarrow \text{cell value}
\]

Conceptual layout:

```text
Row key: sensor#d42#2026-11-14T08:00
   meta:tenant             -> "t17"
   reading:temperature     -> "28.1"
   reading:battery         -> "93"

Row key: sensor#d42#2026-11-14T08:01
   meta:tenant             -> "t17"
   reading:temperature     -> "28.3"
   # reading:battery cell may be absent
```

Meaning:

- **Row key** is the primary identifier for locating a row; row-key ordering and range design affect scan paths.
- **Column family** is a column group defined and managed per product mechanics.
- **Qualifiers** can vary from row to row; not every row has to contain every column.
- Cells can carry **timestamp-based versions**, depending on mechanics and configuration.
- A dataset with many optional fields can be stored **sparsely**, avoiding forcing every row to carry values for every field.

This is a conceptual reading model. Exact details on retained version counts, per-row atomicity, range scans, tablets/regions, and garbage collection must be checked in specific Bigtable/HBase documentation. Never transfer those features directly onto Cassandra.

### 5.2. Cassandra Uses a Different Variant: CQL Tables, Partitions, and Clustering

Cassandra is commonly placed in the wide-column/column-family camp, yet modern CQL schemas have **typed, declared columns** that superficially resemble SQL tables.

How to read Cassandra accurately:

1. **Partition key** determines which logical rows group into the same partition and governs routing/storage placement.
2. **Clustering columns** determine how rows are ordered within a partition.
3. **Other data columns** store each row's payload.
4. **Query patterns** generally must align with the designed partition/clustering layout.

One partition can hold many rows with different clustering values. Thus, "wide" in Cassandra modeling refers to **one partition holding many rows/events**; it does not mean creating rows with millions of arbitrary dynamic fields like a schemaless JSON object.

### 5.3. A Cassandra Design for Q1

We want to read a device's measurements by day, newest first. A table directly serving that path can be:

```sql
-- Cassandra CQL: illustrative example of query-driven design.
CREATE TABLE readings_by_device_day (
    tenant_id       text,
    device_id       text,
    bucket_day      date,
    observed_at     timestamp,
    event_id        uuid,
    temperature_c   decimal,
    battery_pct     int,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        observed_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (observed_at DESC, event_id ASC);
```

In the `PRIMARY KEY` above:

- `(tenant_id, device_id, bucket_day)` is the **composite partition key**.
- `observed_at` and `event_id` are **clustering columns**.
- One partition represents measurements of one device belonging to one tenant on one day.
- Using `event_id` as a tie-breaker ensures events sharing `observed_at` keep distinct identities, provided the application assigns unique IDs.

Querying the exact partition:

```sql
-- Cassandra CQL: must specify all partition key components.
SELECT observed_at, event_id, temperature_c, battery_pct
FROM readings_by_device_day
WHERE tenant_id = 't17'
  AND device_id = 'd42'
  AND bucket_day = '2026-11-14'
LIMIT 20;
```

Thanks to the configured clustering order, this read targets the newest events within the known partition. This illustrates **access-pattern modeling**, not an absolute latency guarantee. Real deployments must also account for partition size, load, replication, consistency levels, paging, and drivers.

### 5.4. Why Split by Day?

If only `(tenant_id, device_id)` were the partition key and a device wrote every second for years, one partition could accumulate massive numbers of records. Oversized partitions increase access, compaction, repair, and operational costs.

Adding `bucket_day` bounds data over time:

```text
Partition (t17, d42, 2026-11-13)
    23:59 -> ...
    23:58 -> ...

Partition (t17, d42, 2026-11-14)
    08:01 -> ...
    08:00 -> ...
```

In exchange, querying "the 20 newest events across multiple days" may require reading multiple partitions and merging results in the application layer. Whether one day fits depends on write rate, retention, record size, and read patterns; some systems need hourly splits, others weekly.

**Buckets have no universal ideal size.** Calculate rows/partition, data skew, hot partitions, and multi-bucket query costs.

## 6. Reading Data: The Difference Lies in "Which Access Path Is Optimized?"

### 6.1. Partitioned Lookups Are a Strength of Many Wide-Column Stores

Suppose Q1 is called hundreds of thousands of times per day:

> "Give me the 20 newest records for device d42 on November 14."

The Cassandra table `readings_by_device_day` places all known fields directly in the partition key. Once the driver and cluster locate the right partition, rows inside can be scanned in clustering order, matching the requirement to fetch the newest data.

A SQL database can also handle Q1 well with an appropriate index. The difference is not "Cassandra can do it while SQL cannot," but **how Cassandra requires structuring tables and keys tightly around queries**, which is often more explicit for distributed access paths.

### 6.2. Queries Violating the Partition Key Can Be Hard or Costly

Suppose the application suddenly wants:

> "Find all records with `temperature_c > 40` across all devices and all days."

On the Cassandra table just created, `temperature_c` is a payload column outside the partition/clustering key. You cannot simply write an arbitrary SQL-like CQL query and expect Cassandra to scan or pick an optimal index automatically.

Example of an approach **not to treat as a valid/efficient default query for the designed table**:

```sql
-- Do not assume this executes efficiently
-- merely because the CQL table has a temperature_c column.
SELECT *
FROM readings_by_device_day
WHERE temperature_c > 40;
```

Depending on product and version, secondary indexes, storage-attached indexes, search integrations, or server-side filtering options may exist. Yet those features have specific limits, costs, and conditions. Mechanically adding `ALLOW FILTERING` in Cassandra does not turn a full scan into a cheap access path.

An alternative design is a **dedicated table or stream for alerts**, such as storing anomalous events by tenant and time bucket, or feeding an analytics engine. That can introduce duplicated data and consistency requirements across logical copies.

### 6.3. The Relational Model Allows More Flexible Queries, Still at a Cost

In an RDBMS, SQL expresses diverse predicates easily; optimization relies on indexes, statistics, and execution plans. At very large scale, however, a query lacking a good index can still perform a broad table scan, burning I/O and CPU.

What to compare:

- **Query expressiveness** (which questions can be written?).
- **Execution path** (what do the query planner and data structures actually read?).
- **Performance under real workloads** (latency, throughput, concurrency, storage, cost).

Avoid equating "flexible SQL" with "every query is fast," just as avoid equating "distributed wide-column" with "never scans."

## 7. Columnar Analytics: "Columnar" Refers to Storage and Execution

Now consider Q3:

> "Compute daily average temperature across all devices over three months."

We do not know a single `device_id`. The job may need to examine vast numbers of records, yet each record only needs a couple of fields: timestamp and temperature.

**Columnar storage** organizes values of the same column contiguously in storage structures, typically paired with compression and metadata enabling skipping regions that do not need reading.

### 7.1. Comparing Row-Oriented vs. Column-Oriented Storage Conceptually

Given three data rows:

```text
R1 = (d42, 08:00, 28.1, 93)
R2 = (d42, 08:01, 28.3, 93)
R3 = (d77, 08:00, 30.2, 77)
```

An intuitive **row-oriented** layout:

```text
[d42 | 08:00 | 28.1 | 93]
[d42 | 08:01 | 28.3 | 93]
[d77 | 08:00 | 30.2 | 77]
```

An intuitive **column-oriented** layout:

```text
device_id:      [d42, d42, d77]
observed_at:    [08:00, 08:01, 08:00]
temperature_c:  [28.1, 28.3, 30.2]
battery_pct:    [93, 93, 77]
```

When only averaging `temperature_c`, a columnar engine can focus on reading that column and any columns required for filtering/grouping. Homogeneous data compresses well with specialized encodings. Many engines also process data in blocks/vectors rather than invoking per-row functions individually.

This diagram illustrates **physical storage principles**, not a claim that every engine stores literally four contiguous arrays. For example, Apache Parquet uses row groups, column chunks, and pages; ClickHouse uses data parts/marks and engine-specific indexes. Specifics depend on the format and product.

### 7.2. Why Does This Layout Benefit OLAP?

Large-scale analytical computations commonly exhibit these traits:

1. Huge numbers of **rows** must be examined.
2. Only a small subset of **columns** is needed.
3. Aggregations, grouping, filtering, sorting, or JOINs run over huge record sets.
4. A separate batch or streaming ingestion strategy is acceptable for analytics.
5. Scan throughput across large volumes matters more than single-cell update latency.

Illustrative SQL query on an analytical warehouse containing a `bucket_day` column:

```sql
SELECT
    bucket_day,
    AVG(temperature_c) AS avg_temperature,
    COUNT(*) AS reading_count
FROM readings_analytics
WHERE bucket_day >= DATE '2026-09-01'
  AND bucket_day < DATE '2026-12-01'
GROUP BY bucket_day
ORDER BY bucket_day;
```

This query computes across many records while reading only relevant fields. Columnar engines can leverage **column pruning**, compression, predicate/partition pruning, vectorized execution, and distributed processing where supported.

**"Reading only needed columns" does not mean skipping every irrelevant row automatically.** Efficiency also depends on how data is sorted/partitioned, zone/min-max statistics, storage-level filter pushdown, and predicate selectivity.

### 7.3. Is a Columnar OLAP Store Always Good for Single-Record GETs?

No. A request such as:

> "Update an attribute of device d42, verify contract constraints, and return the transaction result immediately."

may demand single-record transactional updates, constraint checks, and low latency. Some analytical stores support writes, `UPDATE`/`DELETE`, and key lookups, yet **their costs and semantics are not automatically equivalent to an OLTP RDBMS**.

Conversely, relational SQL engines can serve analytics via indexes/materialized views/columnstores; evaluate the specific product and load. The labels **OLTP/OLAP** describe dominant workloads, not a classification banning cross-over features.

## 8. Three Diagrams Highlighting the Core Differences

### 8.1. Relational Tables

```text
devices
+----------+-----------+------------------+
|tenant_id |device_id  |display_name      |
+----------+-----------+------------------+
|t17       |d42        |Warehouse A - sen |
+----------+-----------+------------------+

readings
+----------+-----------+----------------+--------------+
|tenant_id |device_id  |observed_at     |temperature_c |
+----------+-----------+----------------+--------------+
|t17       |d42        |08:00           |28.1          |
|t17       |d42        |08:01           |28.3          |
+----------+-----------+----------------+--------------+

JOINs and constraints link readings to devices.
```

Here the focus is **logical relationships**, invariants, and querying combined data.

### 8.2. Partition + Clustering Wide-Column (Cassandra)

```text
readings_by_device_day

Partition key = (tenant=t17, device=d42, day=2026-11-14)
    observed_at DESC   event_id   temperature   battery
    08:01              e-02       28.3          93
    08:00              e-01       28.1          93

Partition key = (tenant=t17, device=d77, day=2026-11-14)
    observed_at DESC   event_id   temperature   battery
    08:00              e-03       30.2          77

Fast when full partition key is supplied; cross-partition scans
require designing a matching access path.
```

Here the focus is **routing to a partition and reading related rows in clustering order**.

### 8.3. Columnar Analytical Store

```text
readings_analytics (logical illustration of a data block)

Time block: 2026-11-14
    device_id:      [d42, d42, d77, ...]
    observed_at:    [08:00, 08:01, 08:00, ...]
    temperature_c:  [28.1, 28.3, 30.2, ...]
    battery_pct:    [93, 93, 77, ...]

Query AVG(temperature_c) by day
    -> needs primarily day + temperature_c
    -> scans/aggregates across many records
```

Here the focus is **optimizing column reads and computation over large datasets**.

These diagrams capture different dimensions: **relationships**, **key-based access paths**, and **physical layout for columnar scans**. They are not three renderings of the same storage engine.

## 9. Distinguishing Two Key Wide-Column Families: Cassandra and Bigtable/HBase

Lumping everything into "wide-column has arbitrary columns" misrepresents Cassandra; lumping everything into "each partition holds many CQL rows" misrepresents Bigtable/HBase.

| Question | Cassandra (CQL) | Bigtable/HBase (Column-Family Model) |
|---|---|---|
| Primary access identifier | Partition key + clustering columns | Row key; data accessed by key/range per API capabilities |
| Schema | CQL columns typically declare names and types | Column families are defined; qualifiers can vary flexibly per row |
| Data representation | CQL rows inside a partition, ordered by clustering | Cells by row key, family, qualifier; supports cell versioning |
| What does "wide-column" refer to? | A partition can hold many rows across clustering keys | A row can hold many cells/qualifiers; sparse data |
| Access ordering | Clustering order within a partition | Row-key ordering/ranges per product architecture |
| Multi-attribute queries | Needs key design or suitable indexes | Needs row-key/index design or auxiliary query solutions |
| Transactions and consistency | Tunable consistency levels and specific operations; check version | Specific atomicity/consistency behavior per row, operation, and product |

Do not equate guarantees across the three products. For example, updating multiple cells in a single Bigtable row does not imply equivalent semantics to a multi-partition operation in Cassandra or a multi-table transaction in PostgreSQL.

### 9.1. A "Column Family" Is Not a "Warehouse Measurement Column"

In Bigtable/HBase, a **column family** is a way to group columns/cells for storage management per the product's model. In a warehouse, **columnar storage** places values of the same column together for efficient scans/aggregations.

Both systems can be described as "column-oriented" in some sense, yet the access structures, processing engines, and optimized workloads are not the same.

### 9.2. "Wide" Does Not Mean "Unbounded"

A partition with too many rows or a row with too many cells causes performance, size, and operational problems. "Wide-column" is not advice to create unbounded partitions/rows or dump all data for a tenant under one giant key.

In Cassandra, watch **wide partitions, hot partitions, tombstones, compaction, repair, and paging**. In HBase/Bigtable, watch hotspot row keys, row sizes, region/tablet distribution, and key-range design. Severity varies by product, topology, and version.

## 10. Schemas, Constraints, JOINs, and Denormalization

### 10.1. Tables with Identical Column Names Do Not Imply Relational Modeling

A Cassandra CQL table:

```sql
CREATE TABLE orders_by_customer (
    customer_id text,
    order_time  timestamp,
    order_id    uuid,
    total       decimal,
    status      text,
    PRIMARY KEY (customer_id, order_time, order_id)
);
```

has SQL-like syntax, yet is designed to query by `customer_id` ordered by `order_time`. The main goal is not building a general normalized relation for arbitrary multi-table JOINs.

An RDBMS might split data into `customers`, `orders`, and `order_items`, declare foreign keys, and JOIN on read. A Cassandra design may deliberately create query-serving tables such as:

```text
orders_by_customer         -> read orders by customer_id
orders_by_status_day       -> read orders by status and day
order_details_by_id        -> read details by order_id
```

This is **intentional query-based modeling / denormalization**. A single order may appear across multiple structures to serve different access paths.

### 10.2. Denormalization Solves Reads but Creates Write Costs

If an order transitions from `PENDING` to `PAID`, the "by customer," "by status," and "by day" views may all need updating or moving data. You must design:

- Which structure holds the **source of truth**?
- When one logical change touches multiple records/partitions, how are partial updates handled?
- Does the system tolerate **eventual consistency** on secondary lookup tables?
- Is there a replay/reconciliation mechanism to repair divergent data?
- When deleting/updating source records, are secondary copies synced properly?

For invariants needing strict transactions across many entities, a relational model with suitable transactional support may be simpler. Still, never conclude an RDBMS is universally better: weigh load, distribution, latency requirements, and each engine's capabilities.

### 10.3. Do Not Confuse Flexible Schemas with Having No Data Contract

- **Relational tables:** typically use DDL to declare types and constraints.
- **Cassandra CQL:** also uses DDL with schemas and types; it is not a key–value store letting every row invent arbitrary columns without schema updates.
- **Bigtable/HBase:** allow more flexibility in qualifiers and cell presence, yet still require data conventions, family management, and API bounds.
- **Columnar analytical stores:** usually maintain dataset schemas/metadata, with schema evolution varying by engine and format.

Even when the store does not enforce foreign keys, **business invariants still exist**. Not having the database reject bad writes does not make corrupt data valid.

## 11. Transactions, Consistency, and Distribution

Here we must distinguish **conceptual definitions** from **product guarantees**.

### 11.1. RDBMS ACID Does Not Mean Every Query Always Sees the Same Snapshot

RDBMSs support multiple isolation levels; a transaction under `READ COMMITTED` observes data differently from one under `REPEATABLE READ` or `SERIALIZABLE`. Having ACID does not automatically guarantee distributed scaling or zero data loss during whole-region outages.

If a system is sharded across nodes or uses read replicas, check that specific system's contract. Transactional capabilities are strong, yet still bound by configuration, scope, contention, and cost.

### 11.2. Wide-Column Emphasizes Distribution, While Guarantees Depend on the Engine

Cassandra provides replication models and selectable consistency levels for many operations, plus conditional mechanisms like lightweight transactions where appropriate. However, operation **consistency level** is not equivalent to **multi-table, multi-partition ACID transactions** as in an RDBMS.

Bigtable/HBase have their own specifications for single-row atomicity and cell versioning. Never extrapolate features across products merely because both sit in the wide-column family.

A practical decision must specify:

1. Under what condition is a write acknowledged (ACK)?
2. After ACK, what are reads on the same node, another replica, or another region guaranteed to see?
3. When multiple clients update the same key/partition, how are conditional writes and conflicts handled?
4. Is there atomicity/transactions across multiple items, partitions, or tables?
5. On timeout or failover, how does a client verify whether an operation succeeded?

### 11.3. Analytical Stores Usually Have Different Ingestion and Update Strategies

Many analytical stores optimize for **append/ingestion and aggregate reads**. How `UPDATE`/`DELETE`, data merging, snapshot transactions, deduplication, or materialized-view freshness behave depends on the engine. Never assume they offer PostgreSQL-like OLTP transactions or ingest single events at the same per-row cost as a real-time store.

Supporting SQL queries does not imply sharing RDBMS transaction semantics.

## 12. Performance Trade-Offs by Query Type

### 12.1. Q1 — "20 Newest Readings for One Device"

- **RDBMS:** indexes by device and time can handle this efficiently; advantage is combining cleanly with metadata tables and constraints.
- **Cassandra:** partitioning by device + daily bucket and clustering by time provides a natural read path.
- **Columnar OLAP:** can serve this, especially if data is appropriately sorted/partitioned, yet is not automatically ideal for ultra-low-latency point queries.

### 12.2. Q2 — "Transferring Devices Across Contracts, Updating Status and Constraints"

- **RDBMS:** transactions and relational constraints usually keep invariants clear.
- **Wide-column:** feasible to design, yet requires understanding atomicity boundaries and multi-view sync overhead.
- **Columnar:** useful for analyzing contract history, yet multi-entity business mutations require examining transactional specs.

### 12.3. Q3 — "Daily Nationwide AVG Temperature Over 90 Days"

- **RDBMS:** achievable with SQL, though may need indexes, partitioning, materialized views, or a dedicated analytical system at scale.
- **Cassandra:** a table optimized for Q1 may have to scan very many partitions to compute Q3. Adding a daily summary table or analytics pipeline fits better if Q3 is frequent.
- **Columnar:** well suited for reading many rows, few columns, `GROUP BY`, and aggregations; benefits from column pruning, compression, and vectorized scans where supported.

### 12.4. Quick Scoring Matrix by Workload

| Workload | Relational | Wide-Column | Columnar Analytics |
|---|---|---|---|
| Lookup by known ID or key | Good with proper indexes | Often the optimal case | Depends on engine and layout |
| Heavy writes across many partitions | Depends on config/scaling | A common design target | Depends on ingestion pipeline and batching |
| Multi-entity JOINs with constraints | Usually natural | Requires different modeling/sync; Cassandra CQL lacks relational JOINs | Many engines support analytical JOINs |
| Modifying multiple entities in one transaction | Well supported by many RDBMSs | Depends on specific atomicity scope | Engine-dependent; rarely the focus |
| Reading 2–5 columns across billions of records | May need analytical design | May require wide scans and separate aggregation | Typically a core strength |
| Ad-hoc queries with many predicates | SQL + indexes/optimizer | Usually constrained by designed keys/structures | Typically supports ad-hoc analytics well |
| Sparse data with varying qualifiers | Needs tailored schema design | Bigtable/HBase fit naturally; Cassandra differs | Can handle, depending on schema/format |
| Observations by device and day | Can use partitioning/indexes | Fits partition + clustering cleanly | Fits historical aggregation |

"Good" does not mean universally faster. Benchmark under matching request types, node counts, datasets, key distributions, consistency levels, and budgets.

## 13. Common Architectural Mistakes

### 13.1. Taking SQL-Like CQL Syntax as Proof of Free-Form JOINs

Cassandra uses `CREATE TABLE`, `SELECT`, and `WHERE`, yet query rules differ from relational SQL. Cassandra table design should start from **known queries**. If flexible JOINs are heavily needed, evaluate another model or maintain query-specific data copies.

### 13.2. Thinking Wide-Column Equals a Columnar Analytical Warehouse

Cassandra, HBase, and Bigtable do not automatically share the columnar batch-execution architecture of an OLAP warehouse. Having the term **column family** does not mean `AVG` over billions of records across many partitions will be cheap.

Conversely, calling ClickHouse "wide-column NoSQL" merely because it stores data column-wise also distorts understanding of its architecture and target workloads.

### 13.3. Creating One Giant Partition to "Read Everything Quickly"

One partition holding years of events for a tenant can trigger hot partitions, oversized storage, and heavy compaction/repair. Calculate buckets, retention, row counts, and access volume.

### 13.4. Modeling Data Before Asking About Queries

If you create tables just to mirror a relational model and then apply CQL, off-partition queries can become cripplingly expensive. Start by asking:

- Do clients query by device ID, tenant, or time?
- How much data should one partition hold?
- Which sort order is needed?
- Will any query need cross-partition scans?
- Must multiple tables be maintained for different access patterns?

### 13.5. Ignoring the Cost of Denormalization

A second table serving a new query can turn every write into multiple operations and introduce drift risk. Never measure only read latency while ignoring write amplification, deduplication, and rebuilding secondary data.

### 13.6. Thinking "Columnar" Defines SQL or NoSQL

Some RDBMSs support columnstores, and many analytical warehouses speak SQL. **SQL is a query language; relational is a data model; columnar is a physical storage/execution layout.** These concepts sit on different axes.

## 14. Combined Design: One Data Source, Multiple Access Paths

A large application may use all three system types for distinct roles:

```mermaid
flowchart LR
    I["Devices emit events"] --> W["Wide-column: reads/writes by device & time"]
    I --> P["Event / ingestion pipeline"]
    P --> A["Columnar analytics: reports & aggregations"]
    M["Admin application"] --> R["RDBMS: devices, customers, contracts"]
    R -. "Metadata per sync policy" .-> A
    W -. "Controlled export/CDC" .-> A
```

In this approach:

- **RDBMS** holds configurations, relationships, contracts, permissions, and tightly invariant transactions.
- **Wide-column** holds event streams and fast partition-based reads accessed frequently by the application.
- **Columnar analytics** stores historical data for reporting, aggregation, and multi-dimensional queries.

This is an **illustrative architecture**, not a mandatory template. Some projects need only an RDBMS; others use one engine covering both transactional and analytical workloads. Adding multiple storage engines only pays off when benefits exceed infrastructure cost and synchronization complexity.

### 14.1. Issues That Arise When Using Multiple Stores

1. **Source of truth:** which attribute is updated where?
2. **Sync lag:** how far behind real-time data can dashboards lag?
3. **Idempotency:** will an event sent twice double-count measurements?
4. **Event ordering:** are late-arriving events processed into the right day and version?
5. **Schema evolution:** when adding fields, how do writers and analytical readers adapt?
6. **Backfill/replay:** can historical data be reloaded without corrupting metrics?
7. **Authorization and deletion:** sensitive data must be protected and purged across all copies per policy.
8. **Cost:** storage duplication, pipeline operations, error monitoring, and recovery workflows.

An analytics pipeline does not automatically ensure consistency across these systems. It requires data contracts, observability, and reconciliation checks.

## 15. Selection Workflow for a Concrete Problem

Before choosing wide-column, relational, or columnar, answer in sequence:

### Step 1 — Write Down Access Questions Explicitly

Examples:

- "Fetch exactly one device by ID."
- "Fetch the 100 newest events of one device within 24 hours."
- "Create a contract and attach 20 devices atomically."
- "Aggregate 2 billion events by country and month."

Do not start with a database product name. A single workload may combine multiple access paths with different priorities.

### Step 2 — Classify Workload Traits

| Question | Implication |
|---|---|
| Are full IDs/partition keys known before reading? | Favors point/partition lookups |
| Are many JOINs or flexible changing filter predicates needed? | Relational/SQL query engines may be convenient |
| Must strict invariants hold across multiple entities? | Requires appropriate transactions/constraints |
| Do most queries touch millions of rows but only a few columns? | Columnar analytics is worth evaluating |
| Is write throughput high with stable access paths? | Wide-column may fit well |
| Must data freshness be near-instant or is lag acceptable? | Shapes pipeline, index, and consistency design |

### Step 3 — For Wide-Column, Derive Keys and Partitions from Queries

For Cassandra, write explicitly:

```text
Query:
    20 newest readings of one device on a day.

Partition key:
    (tenant_id, device_id, bucket_day)

Clustering:
    (observed_at DESC, event_id)

Value columns:
    temperature_c, battery_pct

Expected partition size:
    based on events/day and bytes per event

Additional query:
    aggregate by country over 90 days
    -> needs a dedicated structure or analytical engine
```

For Bigtable/HBase, express the problem in terms of **row keys, column families, qualifiers, and row-scan ranges** per that product's mechanics—never copy CQL syntax.

### Step 4 — Specify Data Guarantees

Document:

- Write acknowledgment and crash durability.
- Atomicity scope of single and multi-step operations.
- Consistency when reading from another replica/region.
- Handling duplicate writes, out-of-order data, and retries.
- RPO/RTO, backups, restores, and retention windows.

A model label cannot substitute for concrete specs and product documentation.

### Step 5 — Compare Using Realistic Workloads

Evaluate with representative data, measuring:

- p50/p95/p99 latency per query class.
- Read/write throughput under concurrent load.
- Scalability as partition counts, data sizes, and node counts grow.
- Hot partitions, compaction, index builds, and storage amplification.
- Operational and storage costs.
- Runtime, memory footprint, and network shuffle for analytical queries.

A benchmark claiming "database X is faster than Y" only means something when both systems solve the same problem with clear guarantees and documented configurations.

## 16. Practice Exercises

### Exercise A — Identify the Right Model

Classify each statement as **relational**, **wide-column**, **columnar analytics**, or **not uniquely one category**:

1. "I want to store records sharing `device_id` close together to read chronologically."
2. "I want a foreign key from order to customer and atomic updates across multiple tables."
3. "I want to read only revenue, month, and region columns across billions of transactions to sum them."
4. "I want to use SQL to filter data."
5. "I want a row with many qualifiers that may appear sparsely over time."

**Hint:** (1) wide-column partition/clustering design; (2) classic RDBMS capability; (3) workload favoring columnar analytics; (4) insufficient to classify because SQL exists across many engines; (5) suggests a Bigtable/HBase model, check product details.

### Exercise B — Cassandra Design for Explicit Queries

Requirement: "Get the 100 newest events by `device_id` and `tenant_id`; retain data for 90 days; each device writes 10 events/second."

Answer:

1. If one partition holds 90 days, what is the theoretical event count? What risks does an oversized partition carry?
2. Should hourly or daily buckets be tested; what extra metrics are needed?
3. When querying the 100 newest events crosses bucket boundaries, what must the client do?
4. Which field distinguishes events sharing the same timestamp?
5. What happens if you suddenly need to query "all alert events across all devices"?

**Hint:** at 10 events/sec, one day has \(10 \times 86{,}400 = 864{,}000\) events; 90 days hold 77,760,000 events per device at steady rate. Daily buckets still need size and load verification; shorter buckets may be needed. Cross-bucket queries must read relevant buckets and merge-sort. Alert queries require another access path/index/table or pipeline.

### Exercise C — Why Do Analytical Warehouses Use Columnar Storage?

A dataset has 2 billion rows, each with 40 columns. A report needs only three columns: `day`, `country`, and `revenue`.

Explain:

- Why can a columnar engine read fewer bytes than a layout optimized solely for reading whole rows?
- How does compressing homogeneous data help?
- Which data chunks can daily partitioning and min/max metadata skip?
- Why can a query still consume heavy resources if it must read too many rows or run a high-cardinality `GROUP BY`?

**Hint:** column selection cuts I/O when the engine supports column pruning; compression and vectorized processing speed up scans/aggregations. Still, no technology makes aggregating over massive datasets completely free.

### Exercise D — Choosing Models for a Real Project

An e-commerce platform needs to:

- Place orders and deduct inventory with strict invariants.
- Ingest 500,000 interaction events per minute.
- View the 50 most recent events for one customer.
- Analyze weekly conversion rates by campaign.

Propose a **data path** for each requirement and explain when a single system suffices versus when combining multiple systems is warranted. For each decision, specify required consistency and synchronization costs.

**Hint:** order/inventory logic requires evaluating transactions/constraints; event logs and per-customer lookups may fit a partitioned store; campaign analytics may benefit from a columnar engine. Still, at moderate scale and budget, an RDBMS with indexes/partitioning plus an aggregation pipeline might suffice. No single answer follows solely from model names.

## 17. Glossary and Further Reading

| Term | Meaning in This Lesson |
|---|---|
| **Relational model** | Relational data model, relational operations, and data constraints |
| **Row-oriented storage** | Physical layout prioritizing keeping values of a single row contiguous |
| **Columnar storage** | Physical layout prioritizing keeping values of the same column contiguous, typically for scans/aggregates |
| **Wide-column / column-family** | Distributed storage family keyed by row/partition key with related column/cell structures |
| **Partition key** | Key component identifying a data partition, per product semantics |
| **Clustering column** | Column governing logical ordering among rows within a Cassandra partition |
| **Column qualifier** | Sub-column name inside a column family, in the Bigtable/HBase model |
| **Sparse data** | Data where many cells/fields may be absent |
| **Denormalization** | Intentionally storing duplicated data or auxiliary structures to serve read paths |
| **OLTP** | Interactive transactional/read–write workload |
| **OLAP** | Analytical query workload scanning/aggregating many records |
| **Column pruning** | Skipping reading columns not needed by a query |
| **Predicate/partition pruning** | Skipping data regions incapable of matching predicates based on metadata/indexes |
| **Hot partition** | A partition receiving disproportionate traffic or data, creating a bottleneck |
| **Tombstone** | Deletion marker in certain LSM engines; affects reads and cleanup |

To check specifications rather than inferring from model labels, start from official documentation:

- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — CQL, partition keys, clustering, data modeling, consistency, and operations.
- [Google Cloud Bigtable documentation](https://cloud.google.com/bigtable/docs) — row keys, column families, cells, sparse data, and tablets.
- [Apache HBase Reference Guide](https://hbase.apache.org/book.html) — regions, row keys, column families, and the cell model.
- [PostgreSQL Documentation](https://www.postgresql.org/docs/) — table models, constraints, query plans, indexes, and transactions.
- [Apache Parquet format](https://parquet.apache.org/docs/) — columnar file format, row groups, and column chunks.
- [ClickHouse Documentation](https://clickhouse.com/docs) — columnar processing, MergeTree, analytical queries, and ingestion.

Documentation for each product may vary by version, topology, and managed service. When relying on a specific guarantee, consult the exact documentation for the system you are running.

## 18. Conclusion: Identify the Exact Question Each Model Solves

**Relational tables** center on logical data structure, relationships, and transactional queries. **Wide-column** emphasizes grouping and accessing data by row/partition key, proving especially effective when applications have clear access patterns and need distributed load. **Columnar analytics** focuses on storing and processing data to read few columns while computing across many rows.

Whenever you encounter the word "column," ask clearly: **are we talking about a column in a relational schema, a column family in a wide-column model, or column-wise physical storage for analytical queries?** Once you answer that question, you have the right foundation to read product documentation, design keys, choose queries, and benchmark performance for your own workload.
