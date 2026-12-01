# Wide-Column: Partitioning, Rows, and Ordering Within Data Groups

Among NoSQL database families, a **wide-column store** (often called a *column-family database*) is designed to store and access large volumes of data by **partition key** and, depending on the DBMS, by **row ordering within each partition**. This organization fits use cases with predefined query patterns: device event histories, user activity timelines, service logs, per-customer state, or time-range measurement data.

The most important aspect of learning the wide-column model is separating three questions:

1. **Partition:** which data is placed together in a group that can be located by a key?
2. **Row:** what distinguishes individual records inside that group?
3. **Clustering order:** in what order are rows of the same partition organized to support range reads, fetching the newest items, or efficient pagination?

This article uses **Apache Cassandra and CQL syntax** for concrete illustration. Similar concepts exist in many wide-column systems, though you must not assume that Apache HBase, Cassandra, ScyllaDB, and all products in the same family share identical syntax, distribution mechanisms, or consistency guarantees.

## 1. What Is the Wide-Column Model?

A relational database is typically taught starting from tables, columns, keys, and relationships, with the ability to compose flexible ad-hoc queries. In the wide-column model, choosing **access keys and data grouping** becomes the core of the design. Applications usually need to know upfront by which criteria they will query and organize tables directly around those queries.

The name *wide-column* can be misleading. It is **not synonymous with a columnar analytical database** optimized for scanning and aggregating an entire column. Here, "wide" originates from the history of column-family models where a row/group could contain many columns or cells; modern CQL-based systems typically represent data as **many rows sharing the same partition key and clustering columns**.

| Concept | Practical meaning in Cassandra/CQL | Common misconception to avoid |
|---|---|---|
| Table | Dataset with field definitions, keys, and storage properties | Not a SQL table supporting arbitrary JOINs |
| Partition | Group of rows sharing the same *partition key* value | Not identical to a single physical server |
| Row | A record identified by the full *primary key* | The partition key alone does not uniquely identify a row |
| Clustering column | Key component that identifies and orders rows within a partition | Not a global index sorting across all partitions |
| Regular column | Standard attribute of each row | Does not participate by default in key lookup/ordering |
| Static column | Attribute shared at the partition level in CQL | Not an independent per-row value |

Do not carry over the "put everything into one big table and filter freely" mindset from SQL to wide-column stores. Good access paths are built directly into the *primary key*, and a new screen may require a separate table organized around a different key.

## 2. Partition Key: Which Data Resides in the Same Group?

The **partition key** consists of one or more columns used to identify a logical partition. Every row with the same partition key value belongs to the same partition; different partition keys define different groups.

Consider a system recording temperatures from many devices. If data is organized by `(tenant_id, device_id, bucket_day)`, a partition can be understood as: "all measurements of device D07 belonging to tenant T01 on 2026-11-14."

```text
Table: readings_by_device_day

Partition key = (tenant_id=T01, device_id=D07, bucket_day=2026-11-14)
┌────────────────────────────────────────────────────────────────────────┐
│ event_time (descending) │ event_id │ temperature_c │ quality           │
├────────────────────────────────────────────────────────────────────────┤
│ 09:25:00                │ ...003   │ 26.8          │ OK                │
│ 09:20:00                │ ...002   │ 26.5          │ OK                │
│ 09:10:00                │ ...001   │ 26.1          │ OK                │
└────────────────────────────────────────────────────────────────────────┘

Partition key = (tenant_id=T01, device_id=D08, bucket_day=2026-11-14)
┌────────────────────────────────────────────────────────────────────────┐
│ 09:24:00                │ ...014   │ 27.3          │ OK                │
│ 09:11:00                │ ...013   │ 27.1          │ OK                │
└────────────────────────────────────────────────────────────────────────┘
```

For a query that provides the full partition key, the database can locate the group to read. That is why the partition key is typically chosen from fields that **always appear in critical query predicates**.

### Logical Partitions and Distribution Across Nodes

In Cassandra, the partition key value passes through a **partitioner** to produce a token; the token determines placement and the replicas responsible for the data across the cluster. On reads or writes, a coordinator routes requests to the appropriate replicas. The software manages placing partitions and copies according to topology/replication configuration.

```mermaid
flowchart LR
    R[Query knows partition key] --> K[Encode partition key]
    K --> T[Compute token / determine owning range]
    T --> N[Route to replicas]
    N --> P[Read rows in partition]
```

**One partition does not mean one node.** A single node manages many partitions, and depending on the replication factor, a partition's data may be replicated across multiple nodes. Nor should you assume an entire partition is always one contiguous file on disk: the engine may store data across multiple structures and files. The logical model guides query design; physical storage depends on the product and compaction processes.

### Single vs. Composite Keys

A single-column partition key is a simple key, such as `device_id`. A multi-column partition key is a *composite partition key*, such as `(tenant_id, device_id, bucket_day)`.

A composite key does not mean each field becomes an independent lookup key. With a three-part partition key, the application normally must supply all parts to target a specific partition via the primary access path.

## 3. Rows and Clustering Keys: What Distinguishes Records?

In CQL, the **primary key** has two parts:

```text
PRIMARY KEY ((partition_key_1, partition_key_2, ...),
             clustering_key_1, clustering_key_2, ...)
```

- The part inside **double parentheses `((...))`** comprises the columns of the composite partition key.
- The columns listed **after** the partition key are clustering columns.
- Together, the entire partition key and clustering columns uniquely identify a row.

Example:

```sql
PRIMARY KEY ((tenant_id, device_id, bucket_day), event_time, event_id)
```

Read this as: `(tenant_id, device_id, bucket_day)` determines the **row group**; within that group, the pair `(event_time, event_id)` identifies **which row**. If two writes share the entire primary key value, the write updates the data at the same logical key rather than automatically creating a separate second row.

Note that CQL parenthesis syntax differs from many other languages:

```sql
-- Partition key is user_id; created_at is a clustering column.
PRIMARY KEY (user_id, created_at)

-- Partition key is (user_id, month); created_at is a clustering column.
PRIMARY KEY ((user_id, month), created_at)

-- Partition key is (user_id, month); followed by two clustering columns.
PRIMARY KEY ((user_id, month), created_at, event_id)
```

The difference between `PRIMARY KEY (a, b)` and `PRIMARY KEY ((a, b))` is huge. In the first case, the partition key is `a`, while `b` distinguishes/orders rows within the partition. In the second case, **both `a` and `b` together form the partition key**, leaving no clustering columns. Parenthesis structure must be understood before attempting any query.

## 4. Row Ordering Within a Partition

Clustering columns are not merely the remainder of the primary key. They define **the ordering that can be leveraged when querying inside a partition**. With two clustering columns `(event_time, event_id)`, key comparison proceeds left-to-right: `event_time` takes priority, and `event_id` breaks ties/orders when timestamps are equal.

When creating a Cassandra table, ascending/descending direction can be specified via `CLUSTERING ORDER BY`:

```sql
WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC)
```

In the example above, the newest record by `event_time` appears first in clustering order; if timestamps match, ascending `event_id` is the secondary tie-breaker. This is useful for queries fetching the 20 most recent measurements without scanning and sorting a large set of records in the application.

Compare two orderings:

| Clustering columns | Logical order within a partition | Suitable queries |
|---|---|---|
| `(event_time DESC, event_id ASC)` | Prioritize newest time across the device/day | Fetch the N most recent events |
| `(event_type ASC, event_time DESC)` | Group by event type first, then order by time within each type | Fetch the N most recent events **of a given type** |

The second model **does not provide a global chronological order** within the partition when `event_type` is omitted, because rows are grouped by type first. The position of a clustering column changes both query semantics and query efficiency, not merely presentation.

## 5. Designing a CQL Table from Access Requirements

Suppose an IoT service has the following requirements:

- Each tenant has many temperature-measuring devices.
- Each device emits many measurements over time, occasionally with two measurements sharing the same timestamp.
- The main UI fetches **the 20 newest measurements of a device on a given day**, or views a specific hour range within that day.
- Data can accumulate long-term; partitions must not grow without bound.
- Another query may need to aggregate data across multiple devices, though that is not the primary read path of this table.

From those requirements, choose partition key `(tenant_id, device_id, bucket_day)` and clustering key `(event_time, event_id)`. The day serves as a *time bucket* to split a device's long time series into clearly bounded partitions.

### 5.1. Creating a Keyspace and Table for Practice

The following example is for a **single-node Cassandra learning environment**; `SimpleStrategy` with replication factor 1 is only for local experimentation, **not a production configuration**. Multi-datacenter environments require designing topology and replication strategies accordingly.

```sql
CREATE KEYSPACE IF NOT EXISTS nosql_lab
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

USE nosql_lab;

CREATE TABLE IF NOT EXISTS sensor_readings_by_device_day (
    tenant_id text,
    device_id text,
    bucket_day date,
    event_time timestamp,
    event_id uuid,
    temperature_c double,
    quality text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id ASC
);
```

In this table:

| Column | Role | Explanation |
|---|---|---|
| `tenant_id` | Partition key, part 1 | Isolates tenant namespaces in the access path |
| `device_id` | Partition key, part 2 | Queries by device |
| `bucket_day` | Partition key, part 3 | Splits the time series into daily partitions |
| `event_time` | Clustering column, part 1 | Sorts newest timestamps first |
| `event_id` | Clustering column, part 2 | Disambiguates events with the same timestamp |
| `temperature_c`, `quality` | Regular columns | Measurement value and quality status |

Here `event_id` is assumed to be assigned by the application and remain stable across retries of the same event. If each retry generates a new UUID, a business duplicate can turn into two separate rows. Idempotency must be designed independently of simply having a `uuid` in the primary key.

### 5.2. Writing Data and Observing Row Grouping

```sql
INSERT INTO sensor_readings_by_device_day
    (tenant_id, device_id, bucket_day, event_time, event_id,
     temperature_c, quality)
VALUES
    ('T01', 'D07', '2026-11-14', '2026-11-14T09:10:00Z',
     550e8400-e29b-41d4-a716-446655440001, 26.1, 'OK');

INSERT INTO sensor_readings_by_device_day
    (tenant_id, device_id, bucket_day, event_time, event_id,
     temperature_c, quality)
VALUES
    ('T01', 'D07', '2026-11-14', '2026-11-14T09:20:00Z',
     550e8400-e29b-41d4-a716-446655440002, 26.5, 'OK');

INSERT INTO sensor_readings_by_device_day
    (tenant_id, device_id, bucket_day, event_time, event_id,
     temperature_c, quality)
VALUES
    ('T01', 'D07', '2026-11-14', '2026-11-14T09:25:00Z',
     550e8400-e29b-41d4-a716-446655440003, 26.8, 'OK');
```

All three rows share `(T01, D07, 2026-11-14)`. The insertion order does not determine clustering order: rows are accessed according to the declared key ordering within the same partition.

Fetching the latest data:

```sql
SELECT event_time, event_id, temperature_c, quality
FROM sensor_readings_by_device_day
WHERE tenant_id = 'T01'
  AND device_id = 'D07'
  AND bucket_day = '2026-11-14'
ORDER BY event_time DESC
LIMIT 20;
```

Filtering by a time range within **that same partition**:

```sql
SELECT event_time, temperature_c
FROM sensor_readings_by_device_day
WHERE tenant_id = 'T01'
  AND device_id = 'D07'
  AND bucket_day = '2026-11-14'
  AND event_time >= '2026-11-14T09:00:00Z'
  AND event_time <  '2026-11-14T10:00:00Z';
```

In CQL, the time string literals above are parsed according to the `timestamp` column type. Applications should standardize on UTC and derive `bucket_day` using one fixed timezone, especially around day boundaries; deriving the date in a different timezone than the query can place events into an unexpected partition.

### 5.3. Expected Output Along the Read Path

```text
Partition (T01, D07, 2026-11-14)

09:25:00Z  | ...003 | 26.8 | OK
09:20:00Z  | ...002 | 26.5 | OK
09:10:00Z  | ...001 | 26.1 | OK

Read LIMIT 2 by event_time DESC:
  -> 09:25:00Z, 09:20:00Z
```

In practice, queries may require paging when many rows exist. `LIMIT` only caps the number of rows returned in a single query; traversing subsequent pages must follow the driver's paging mechanism, preserve query conditions, and never assume pagination represents an immutable snapshot if concurrent writes occur.

## 6. Why Clustering Keys Must Follow a Prefix

In Cassandra, queries perform best when the **full partition key** is known and clustering columns are constrained in key order. Having two clustering columns `(event_time, event_id)` allows range filtering on `event_time` within the partition. However, a predicate filtering only on `event_id` while skipping `event_time` cannot directly exploit left-to-right clustering order in that way.

Another example:

```sql
CREATE TABLE activity_by_user_month (
    user_id text,
    bucket_month text,
    activity_type text,
    happened_at timestamp,
    activity_id uuid,
    payload text,
    PRIMARY KEY (
        (user_id, bucket_month),
        activity_type,
        happened_at,
        activity_id
    )
) WITH CLUSTERING ORDER BY (
    activity_type ASC,
    happened_at DESC,
    activity_id ASC
);
```

This structure works well when the application asks "fetch the latest `LOGIN` activities of user U in month M": partition is known, `activity_type` is known, and results are fetched by `happened_at`. If the actual screen requires "fetch the 50 newest activities **of all types**," the key above is not organized for global chronological ordering. A more suitable option may be another table whose clustering starts with `happened_at`.

| Query pattern | Fits `activity_by_user_month`? | Why |
|---|---|---|
| User, month, type; fetch most recent activities | Suitable | Uses full partition and `activity_type` prefix |
| User, month, type; filter `happened_at` range | Suitable | Can range-bound clustering column after equality on prefix |
| User, month; fetch most recent activities of all types | Suboptimal | Leading order is `activity_type`, not global time |
| Only `activity_id` known, search across all users | Unsuitable for this key path | No partition key to locate the group |
| Only month known; aggregate across all users | Unsuitable for single-partition interactive queries | Must touch many partitions or use another model/analytics layer |

Exact syntax and limitations of `WHERE`, `ORDER BY`, `IN`, and secondary indexes vary by product version. The design principle remains: **verify the query path against the keys actually supplied**, and never assume any column can be filtered at equal cost.

## 7. Partition Size and the Hot Partition Problem

The partition key governs both **routing** and **load distribution**. Three situations must be avoided:

1. **Unboundedly growing partitions:** `PRIMARY KEY (device_id, event_time)` puts every event over a device's lifetime into one partition. It can grow too large and slow down reads, repairs, or background operations.
2. **Skewed key distribution:** one tenant or device receives thousands of times more traffic than other keys, creating a hot partition even when overall cluster load is modest.
3. **Too many tiny partitions:** overly short buckets force a historical query to touch hundreds or thousands of partitions, increasing round trips and coordination overhead.

### Time Bucketing

Instead of partitioning solely by `device_id`, you can add `bucket_day` or `bucket_hour`. Suppose a device sends one record per second:

| Bucketing strategy | Estimated events per partition | When reading 7 days of history |
|---|---:|---|
| No bucket | Grows continuously with device age | Few partitions, risk of huge partitions |
| Daily | About 86,400 records/day | About 7 partitions per device |
| Hourly | About 3,600 records/hour | About 168 partitions per device |

This calculation assumes a **steady rate of 1 event/second**, not a technical limit of Cassandra. Actual size depends on value size, overhead, tombstones, compression, cell version counts, and engine internals. There is no universal threshold such as "a partition is always safe below X MB" across all workloads; measure on your target version and environment.

Rough estimation:

```text
Rows per partition ≈ write rate of one key × bucket duration

Logical size ≈ number of rows × average row size
               + overhead of keys, metadata, and auxiliary data
```

Assuming an average row size of 250 bytes, a device emitting 1 record/second generates roughly 21.6 MB of row data per day before overhead. This number only helps compare daily vs. hourly buckets; you cannot deduce exact disk size or read/compaction performance from simple multiplication.

### When One Tenant Is Too Large

A table partitioned by `(tenant_id, bucket_day)` can funnel an entire large tenant's daily events into one group and one replica set. Adding `device_id` splits load across devices if queries mostly read per device. If a single device still carries very high traffic, a shorter bucket or a deterministic shard suffix may be required. Every change has a flip side: splitting data across more partitions requires more reads and result merging.

To choose a bucket size, answer simultaneously:

- How many rows per second and per day are written per partition key value?
- What is the typical time window requested by screens?
- On the densest partition, how do p95/p99 latency and resource usage behave?
- How many partitions does a typical query read, and can fan-out be bounded?
- When changing bucket granularity, how is historical data read and migrated?

## 8. Querying Across Multiple Partitions: Application Responsibility

The `sensor_readings_by_device_day` table is optimized for **one device on one day**. When a user selects 30 days, the query must process **30 daily partitions**, then appropriately limit or merge results. Do not expect `ORDER BY event_time DESC` in a query that only knows `device_id` to automatically sort across all partitions like a general-purpose SQL table.

An application-level approach:

```text
Input: tenant T01, device D07, [start, end), pageSize=20

1. Compute the list of bucket_day values intersecting [start, end).
2. For each required bucket, query using the full partition key
   and bound event_time within the bucket.
3. Read in newest-bucket-first order, or merge streams
   if querying in parallel and global ordering is required.
4. Return exactly pageSize; maintain a cursor with enough state to resume.
5. Enforce bounds on bucket count / time span, timeouts, and concurrency.
```

If UTC day boundaries are kept consistent and events land in the bucket matching `event_time`, you can optimize by scanning the newest buckets first. However, late-arriving data and timestamp corrections must be accounted for when defining pagination completeness and stability.

For a tenant-wide dashboard, scanning every device and every bucket can be prohibitively expensive. You typically need **a separate read table**, an aggregation pipeline, or a dedicated analytical database. Wide-column modeling encourages designing tables per read need rather than forcing a single table to serve every requirement.

## 9. One Event, Multiple Access Paths: Query-Driven Table Modeling

Suppose a screen is added for "the 20 newest measurements across all devices in a tenant/day." The per-device table lacks a shared chronological order across devices. You can design a dedicated **projection**:

```sql
CREATE TABLE IF NOT EXISTS sensor_readings_by_tenant_day (
    tenant_id text,
    bucket_day date,
    event_time timestamp,
    device_id text,
    event_id uuid,
    temperature_c double,
    PRIMARY KEY (
        (tenant_id, bucket_day),
        event_time,
        device_id,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    device_id ASC,
    event_id ASC
);
```

In this new table, the partition key is `(tenant_id, bucket_day)`; rows are ordered primarily by `event_time`. It can serve the newest events of a tenant on a given day:

```sql
SELECT event_time, device_id, event_id, temperature_c
FROM sensor_readings_by_tenant_day
WHERE tenant_id = 'T01'
  AND bucket_day = '2026-11-14'
LIMIT 20;
```

However, this model has a clear trade-off: a large tenant can produce a **hot and very large partition** receiving data from all devices. Beyond empirical limits, you may need hourly buckets or sharding, and then handle merging results. If the primary requirement is hourly aggregate reporting, a periodic summary table can be far more sensible than duplicating every raw event.

Two tables serving two different queries:

| Table | Partition key | Clustering key | Primary query |
|---|---|---|---|
| `sensor_readings_by_device_day` | Tenant + device + day | Time + id | Single-device history |
| `sensor_readings_by_tenant_day` | Tenant + day | Time + device + id | Most recent events across tenant |

Intentional data duplication makes reads efficient, yet the application must handle **synchronization, retries, idempotency, and repairing missed projection updates**. Writing to two partitions/tables does not automatically form a global transaction with full isolation. If real-time exactness is required, design appropriate guarantees rather than relying solely on two consecutive `INSERT` statements.

## 10. Sparse Rows, Regular Columns, and Static Columns

In historical wide-column models, rows could have vastly different sets of columns. In CQL, a table defines its columns, though many values may remain unset on individual rows. Internal engine representation, interaction with nulls/deletes, and storage costs depend on the implementation; do not assume adding arbitrary columns infinitely is free.

In CQL, besides partition keys and clustering columns, two column kinds must be distinguished:

- **Regular column:** value belonging to a specific row, such as `temperature_c` or `quality`.
- **Static column:** value shared across an entire partition, such as a group label or metadata that only varies per partition.

Another small table example:

```sql
CREATE TABLE reports_by_team_month (
    team_id text,
    bucket_month text,
    report_time timestamp,
    report_id uuid,
    month_owner text static,
    report_title text,
    PRIMARY KEY ((team_id, bucket_month), report_time, report_id)
) WITH CLUSTERING ORDER BY (report_time DESC, report_id ASC);
```

`month_owner` is tied to one `(team_id, bucket_month)` partition rather than being an independent copy per report row. A static column is appropriate only when the value truly shares the exact lifetime scope of the partition. If the owner is determined per report, make it a regular column; if the owner applies to the whole team across many months, a separate entity/table may be a better fit.

Do not treat static columns as a substitute for JOINs or a global metadata store. They simply alter the scope of a value within the partition model.

## 11. Not All `WHERE` and `ORDER BY` Clauses Are Equal

In relational databases, a `SELECT` statement can use arbitrary conditions and the optimizer chooses an index scan, full scan, or sort. Cassandra's CQL requires queries to respect the access paths supported by the table and indexes; many unsuitable filters are rejected or incur huge cost if forced to scan.

Consider the device/day table:

```sql
-- Fits the key path: full partition known and clustering range filtered.
SELECT event_time, temperature_c
FROM sensor_readings_by_device_day
WHERE tenant_id = 'T01'
  AND device_id = 'D07'
  AND bucket_day = '2026-11-14'
  AND event_time >= '2026-11-14T09:00:00Z';
```

A request such as "find all records with `quality='ERROR'` across all devices in the month" **is not served efficiently by the current primary key alone**. Options to consider include: creating a table keyed by error type/day, maintaining an error-event projection, using an appropriate index if supported by the engine/version/workload, or offloading analytics to a dedicated system.

Do not simply add `ALLOW FILTERING` to make a query execute and assume performance will stay stable. Depending on selectivity, filtering may still read huge numbers of rows or partitions. `ORDER BY` on clustering columns likewise does not turn Cassandra into a global sorting service across arbitrary partitions.

If a group of queries must scan nearly the entire dataset, re-evaluate whether the wide-column store is the right source for those queries or should instead feed events into an analytical system.

## 12. How Writes, Updates, Deletes, and Aging Data Affect Partitions

Partition design must account for the full data lifecycle, not just initial row creation.

### Duplicate Key Writes

In the CQL model, a row is identified by its **entire primary key**. Writing with the same primary key can update column values on that same row. This helps certain idempotent writes if the same event always maps to the same key and update rules are sound. However, last-write-wins semantics, write timestamps, retries, and concurrency must still be evaluated under the chosen technology and consistency level. Generating a new UUID for the same event creates a different key and can duplicate data.

### Time-Based Updates

If a device resends a measurement with a corrected `event_time`, the clustering key changes. That is **no longer an update to the same row**: the application must decide whether to delete the old key and insert the new key, or store a separate correction record. If the event moves to a different day, the partition key changes too, requiring an explicit migration procedure.

### TTL, Deletes, and Tombstones

Cassandra supports configuring a Time-To-Live for data in many cases. When data expires or is deleted, the engine uses **tombstones** to represent deletions in a replicated LSM storage environment; do not assume deleting means data instantly vanishes from every file on disk. Excessive tombstones can degrade reads, compaction, and maintenance.

For time-series tables, design retention policies alongside bucket-level drops or TTL depending on product capabilities, understanding the impact on repair and tombstone lifecycles. Avoid a "bulk delete old data" job without benchmarking its cost.

### Batches Are Not Arbitrary SQL Transactions

CQL provides a `BATCH` statement, but its purpose, atomicity guarantees, and efficiency depend on partition scope and batch type. Multi-partition batches are not a way to speed up bulk INSERTs or replace multi-table relational transactions with full isolation. Before using batches to synchronize multiple projections, read the exact guarantees of your engine/version and test partial failures, retries, and idempotency.

## 13. Relationship Between Partitioning, Clustering, and Replication

These mechanisms answer different questions:

```text
Partition key       -> which logical group does the data belong to?
Clustering key      -> which row and what order within the group?
Replication         -> how many copies of the group exist, and where?
Consistency level   -> how many replicas must respond to a read/write?
```

For example, the same partition can have three replicas when keyspace and topology are configured accordingly. Choosing a good partition key does not by itself guarantee write durability or that reads always see the latest value under all conditions. You must consider consistency level, replication factor, failover behavior, repair mechanisms, and business requirements.

A common misconception is "data lives in the same partition, so all updates in the group are automatically a global transaction." Cassandra has specific guarantees for single-row operations, conditional updates, and lightweight transactions; you must distinguish single-row updates, multi-row writes within a partition, cross-partition writes, and business isolation/serialization needs. Full ACID guarantees cannot be inferred merely from data co-location.

## 14. Method for Choosing Partition Keys and Clustering Columns from Access Patterns

A practical workflow starts with the **queries**, and only then writes table definitions:

```mermaid
flowchart TD
    A[Write business queries] --> B[Identify mandatory filter fields]
    B --> C[Determine scope of data group to read]
    C --> D[Choose partition key]
    D --> E[Choose filter, range, and display order]
    E --> F[Choose clustering columns + sort direction]
    F --> G[Estimate partition size / distribution]
    G --> H[Test with realistic data and measure query path]
    H --> I{Meets targets?}
    I -->|No| D
    I -->|Yes| J[Document design and monitor in production]
```

For a read feature, fill out a design worksheet like this:

| Question | Example with device measurements |
|---|---|
| What does the core query need? | 20 newest measurements of device D07 today |
| Which fields does the caller always know? | `tenant_id`, `device_id`, current date |
| Sensible data group? | One device on one day |
| Partition key? | `(tenant_id, device_id, bucket_day)` |
| What must it be sorted by? | `event_time DESC`; add `event_id` to break timestamp ties |
| How large does one group grow? | Estimated events/day × average row size |
| Which secondary queries are hard? | Multi-day queries, tenant-wide queries, filtering by `quality` |
| How to handle secondary queries? | Bounded multi-bucket reads; separate projection or analytics system |
| What must be validated? | p95/p99 latency, partitions read, hot keys, tombstones, write cost |

This approach can lead to multiple tables storing overlapping data because each table serves a specific query. When it does, document which table is the source of truth, who updates projections, how drift is detected, and how read tables are rebuilt.

## 15. Experimentation: Two Options for the Same Query

Do not declare a partition key "correct" simply because a demo query with three records runs fast. Compare at least two options under the same environment and workload.

**Option A:** `PRIMARY KEY (device_id, event_time, event_id)` with the entire device history in one partition.

**Option B:** `PRIMARY KEY ((tenant_id, device_id, bucket_day), event_time, event_id)` partitioned by device/day.

Suppose simulated data has 10,000 devices, each sending one event per second; some devices send 100× faster, and screens typically query the last 30 minutes to 7 days. This is only **hypothetical input for experiment design**.

| Metric to measure | Why it matters |
|---|---|
| Distribution of row count / size per partition | Detect oversized partitions and key skew |
| Peak-hour write throughput | Identify hot partitions or node/replica bottlenecks |
| p50, p95, p99 of single-day queries | Verify the primary read path |
| p95 and sub-request count of 7-day queries | Measure multi-bucket read cost in Option B |
| Latency and resource usage under increasing load | Evaluate scalability of both options |
| CPU, I/O, network, compaction, tombstones | Surface background costs missed by point latency alone |
| Errors, timeouts, retries, replica lag | Assess stability and correctness under varied load conditions |

Run tests with warm-up, sufficient data per partition, and fixed node/driver/consistency configurations. Repeat runs to observe variance; check achieved throughput alongside target throughput. Compare when **one primary variable changes**, while documenting every unavoidable secondary difference (for example, A and B have different key sets due to bucketing).

If B makes single-day queries faster while 7-day queries must merge multiple partitions, that is a **reasoned trade-off**. If an ultra-active device still bottlenecks a single daily partition, test shorter buckets or a sharding strategy with bounded fan-out. No model is optimal independently of access patterns and key distribution.

## 16. Common Design Mistakes

| Mistake | Symptom | Fix |
|---|---|---|
| Choosing `tenant_id` as the sole partition key for all events | Large tenant becomes a giant or hot partition | Add dimensions and bucketing aligned with queries |
| Changing `(user_id, month)` to `(user_id)` just for shorter queries | One partition grows over the user's entire lifetime | Bound partition growth; use buckets and multi-bucket reads |
| Putting `status` before `created_at` when a global timeline is needed | Rows group by status first, not chronologically | Order clustering columns by actual query order or add a read table |
| Thinking `PRIMARY KEY ((a, b))` equals `PRIMARY KEY (a, b)` | Partition key and clustering key roles change completely | Diagram partition and row boundaries for every key |
| Using `ORDER BY` alone to patch the model | Trying to sort arbitrarily across many partitions | Redesign keys/read tables, do bounded merges, or offload to analytics |
| Adding `ALLOW FILTERING` for every predicate | Wide scans and unpredictable latency | Design tables per query; evaluate dedicated indexes/projections |
| Daily buckets too small or too large | Excessive fan-out or hot/oversized partitions | Measure size, load, and query span, then tune bucket granularity |
| Combining all projections in one large batch | Hard-to-control write cost and failure semantics | Define source of truth, idempotency, retries, and reconciliation |
| Forgetting retention/TTL and tombstone impact | Reads degrade over time even as active data stays flat | Design lifecycle, test compaction/repair and recovery |
| Picking keys without accounting for "hot" keys | Uniform benchmarks look fine while production chokes | Test skewed distributions and extreme tenants/devices |

## 17. Practice Exercise: Designing for Two Screens

A platform collects user events containing `user_id`, `event_time`, `event_id`, `event_type`, and `payload`. Data grows daily. Two screens:

- **Screen A:** view the 30 most recent activities of a user in a selected month.
- **Screen B:** view the 30 most recent logins (`event_type = 'LOGIN'`) of the user in the month.

Complete the following tasks yourself:

1. Propose a partition key with bounded growth; justify choosing daily, weekly, or monthly buckets based on event rate.
2. For Screen A, write a `PRIMARY KEY` and `CLUSTERING ORDER BY` sufficient to retrieve events newest-first. Explain the role of `event_id` if timestamps collide.
3. For Screen B, evaluate placing `event_type` before `event_time` in the clustering key. Analyze how that affects Screen A; choose one table or two tables and note synchronization costs.
4. Write two `SELECT` queries using only predicates directly served by your designed keys, with `LIMIT 30`.
5. Estimate row counts per partition for a typical user and a power user. Estimate how many partitions must be read to query three months of history.
6. Propose a benchmark scenario comparing one-table vs. two-table options: read ratio per screen, write throughput, p95/p99 latency, partition size, and projection sync failure rates.
7. Describe how to handle a duplicate event delivery, a late-arriving event, and data deletion under a retention policy.

**Self-Check Questions:**

- Why is knowing `event_time` insufficient for a fast lookup without a partition key?
- How do `PRIMARY KEY ((tenant_id, user_id), created_at)` and `PRIMARY KEY (tenant_id, user_id, created_at)` organize partitions differently?
- When clustering is `(event_type, event_time)`, what difficulty arises for "newest across all types"?
- What cost increases when shrinking partition size with shorter buckets if users browse long histories?
- Why cannot replication factor substitute for load-balanced partition key design?
- If an event must appear in two different read tables, which component is responsible for deduplication and reconciling missed writes?

## 18. Connecting the Logical Model to Engineering Decisions

Whenever designing a wide-column table, read the key definition from the outside in: **the partition key defines the group that is located and distributed, clustering columns define rows and order within the group, and regular/static columns hold data at the appropriate scope**. Then read backward from each application query: is the full partition key known, do predicates on clustering columns follow a valid prefix order, and does rows-per-partition have an acceptable growth bound?

Model correctness is not proven merely when a `SELECT` statement runs. You must also verify key distribution, partition sizes, multi-bucket fan-out, late-arriving data handling, deletes/TTL, consistency, and the synchronization cost of read tables. When requirements change, re-write the access paths and re-measure trade-offs rather than merely adding filter predicates or columns to an existing table.
