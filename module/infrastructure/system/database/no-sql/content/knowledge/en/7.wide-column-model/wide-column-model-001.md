# How to Organize Keyspaces/Tables, Partitions, and Related Rows

## 1. Why Must We Understand the Data Structure of the Wide-Column Model?

A database in the **wide-column** family is typically chosen when an application writes or reads large volumes of data using **predictable access keys**, while also wanting to distribute data across multiple nodes. However, if we simply picture it as "a SQL table with a lot of columns," we will design it wrong right from the primary key.

Three key questions when organizing data are:

1. Which organizational scope and policies do **keyspaces/tables** define?
2. Which records does a **partition** group together so that a query can locate them quickly and distribute load reasonably?
3. According to what rules are **related rows within a partition** identified, ordered, and retrieved?

This lesson uses **Apache Cassandra with CQL** as the primary example, because Cassandra clearly illustrates the concepts of *keyspace*, *partition key*, *clustering columns*, and *row*. Other systems in the wide-column family such as HBase/Bigtable have similar organizational approaches in some respects, but **do not use the exact same CQL model or the exact same query rules**. When applying these concepts to a specific product, you must follow that product's contract.

Imagine an application collecting temperature readings from thousands of devices. The most common query is:

> "Get the 100 most recent events for device D17 belonging to tenant T01 on 2026-11-14."

If organized properly, the database engine can locate the partition containing the data, then scan the device's rows in chronological order. If organized poorly, the application may have to scan many partitions or gather data from multiple places just to return a small page of results.

## 2. The Big Picture: keyspace → table → partition → row → cell

In Cassandra's view, you can picture it as:

~~~text
Cassandra Cluster
└── Keyspace: telemetry
    ├── Table: events_by_device_day
    │   ├── Partition: (T01, D17, 2026-11-14)
    │   │   ├── Row: (08:31:20, event-003) -> temperature, battery, status
    │   │   ├── Row: (08:30:45, event-002) -> temperature, battery, status
    │   │   └── Row: (08:30:10, event-001) -> temperature, battery, status
    │   ├── Partition: (T01, D18, 2026-11-14)
    │   └── Partition: (T01, D17, 2026-11-15)
    └── Table: latest_state_by_device
        ├── Partition: (T01, D17) -> latest state
        └── Partition: (T01, D18) -> latest state
~~~

Each component plays a different role:

| Level | Purpose | What Must Be Decided |
| --- | --- | --- |
| **Cluster** | Nodes cooperating to store and serve data | Node configuration, datacenters, operations |
| **Keyspace** | Logical namespace for tables, along with replication policies | Data domain name, per-datacenter replication, durable writes |
| **Table** | Defines columns, data types, and primary key | Which query the table is built for, which fields are stored |
| **Partition** | Set of rows sharing the **same partition key** | Which key groups the data, how large/busy a partition gets |
| **Row** | A row distinguished by the **clustering key** within a partition | Ordering and uniquely identifying each event |
| **Cell** | Value of a column belonging to a row, along with internal storage metadata | Data type, TTL, updates/deletes |

This is a **conceptual model** for learning. Physically, a partition may have parts of its data in a memtable and across multiple SSTables; the cluster also keeps replicas on different nodes. The tree diagram does not mean each partition is a separate file or each table resides on a single separate machine.

## 3. Keyspace: Grouping Tables and Defining Replication

In Cassandra, a **keyspace** is close to a logical namespace/database for CQL tables. A table has a fully qualified name in the form:

~~~text
keyspace_name.table_name
~~~

For example:

~~~sql
CREATE KEYSPACE telemetry
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};
~~~

Here:

- **telemetry** is the keyspace name.
- **NetworkTopologyStrategy** sets the number of replicas per datacenter recognized by Cassandra.
- **dc1: 3** means the target configuration is **replication factor = 3** in the datacenter named `dc1`, provided the infrastructure has enough nodes and is properly configured.

Datacenter names must match the actual topology configuration. The example only illustrates a datacenter named `dc1`; you should not copy it verbatim into a production cluster without verifying the node count, failure domains, and replica placement strategy.

You can create a table using its fully qualified name:

~~~sql
CREATE TABLE telemetry.latest_state_by_device (
    tenant_id text,
    device_id text,
    observed_at timestamp,
    temperature double,
    status text,
    PRIMARY KEY ((tenant_id, device_id))
);
~~~

**Two misconceptions to avoid:**

1. A keyspace is a namespace boundary and replication configuration; it **does not automatically isolate all data for each tenant onto a separate physical cluster**.
2. Replication factor is the **target number of copies for each partition in the corresponding datacenter**, not "every record is replicated onto every node" or "a table has three partitions."

Read/write consistency policies, datacenter placement, fault tolerance, recovery, and write durability must be considered alongside the replication factor. RF = 3 by itself does not guarantee zero data loss across all failure modes.

### 3.1. Should You Create One Keyspace per Tenant?

Normally, **you should not automatically create a separate keyspace/table per tenant** just because the application is multi-tenant. Increasing the number of schema objects increases management, migration, and cluster metadata overhead.

A more common option is to store **tenant_id** as part of the partition key. However, if tenants genuinely require different replication settings, permissions, data lifecycles, or infrastructure isolation, organizing separate keyspaces/clusters may need to be evaluated. The logical boundary of a keyspace does not replace security and access control requirements at the application layer.

## 4. Tables in Cassandra Are Designed Around Queries

RDBMSs typically start with an entity and relationship model; Cassandra typically starts with the **questions the application needs to answer quickly**.

For a device-monitoring system, three queries might be:

| ID | Frequent Query | Natural Access Key |
| --- | --- | --- |
| Q1 | Get events for a device on a given day, newest first | tenant + device + day |
| Q2 | Get the current state of a device | tenant + device |
| Q3 | Get error events for a tenant by day | tenant + day + severity or status |

A table serving Q1 can store multiple events in the same partition; the table for Q2 only needs one current state per device; Q3 may require another table/projection. In Cassandra, **creating multiple tables to serve different query patterns** is a familiar modeling strategy.

This can cause data duplication. In return, read access paths become predictable. Maintaining multiple copies of data requires clear update mechanisms, error handling, and consistency criteria; you cannot assume Cassandra automatically maintains "foreign key relationships" between tables.

## 5. The Primary Key Determines Partitions and Row Ordering

Consider the main table:

~~~sql
CREATE TABLE telemetry.events_by_device_day (
    tenant_id text,
    device_id text,
    event_day date,
    event_time timestamp,
    event_id uuid,
    temperature double,
    battery_percent int,
    status text,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id ASC
);
~~~

Read the primary key in two parts:

~~~text
PRIMARY KEY (
    (tenant_id, device_id, event_day),   -- composite partition key
    event_time,                          -- first clustering column
    event_id                             -- second clustering column
)
~~~

- The tuple **(tenant_id, device_id, event_day)** identifies **one logical partition**.
- Within that partition, each row is distinguished by **(event_time, event_id)**.
- **event_time DESC** sets the order so newer events come first.
- **event_id ASC** determines the order among rows that share the same event_time.
- **temperature**, **battery_percent**, and **status** are regular data columns and do not determine partition or clustering order.

**Parentheses syntax note:** In Cassandra:

~~~sql
PRIMARY KEY ((a, b), c)
~~~

means composite partition key **(a, b)**, clustering column **c**.

Whereas:

~~~sql
PRIMARY KEY (a, b, c)
~~~

means partition key **a**, clustering columns **b, c**.

The two definitions have the same set of field names, yet **data routing, partition size, and query rules are completely different**.

## 6. Partition: Grouping Rows by the Same Key

### 6.1. How Is the Partition Key Used to Locate Data?

In Cassandra, a partition key value is passed through a **partitioner** to determine a token. With a common configuration such as Murmur3Partitioner, tokens are distributed across the token ring, and Cassandra uses the topology/replication strategy to choose the nodes holding the corresponding replicas.

~~~mermaid
flowchart LR
    A["(tenantId, deviceId, eventDay)"] --> B["Encode partition key"]
    B --> C["Partitioner computes token"]
    C --> D["Distribute token on ring"]
    D --> E["Nodes holding replicas"]
    E --> F["Rows with the same partition key"]
~~~

This is a conceptual diagram, not an exact depiction of every network hop in a query. Cassandra can receive a query via a coordinator node; the coordinator contacts the necessary replicas depending on the consistency level and cluster state.

Key point: **all rows with the same partition key belong to the same logical partition**, even though physical copies of that partition are stored on multiple nodes. Clustering columns **do not automatically spread rows of the same partition across different tokens**.

### 6.2. Example: Which Partition Do Records Go Into?

Suppose there are four events:

| tenant_id | device_id | event_day | event_time | event_id |
| --- | --- | --- | --- | --- |
| T01 | D17 | 2026-11-14 | 08:31:20 | E003 |
| T01 | D17 | 2026-11-14 | 08:30:45 | E002 |
| T01 | D17 | 2026-11-14 | 08:30:10 | E001 |
| T01 | D18 | 2026-11-14 | 08:32:00 | E004 |

The first three rows share the partition key **(T01, D17, 2026-11-14)**, so they belong to the same partition. The last row has **device_id = D18**, so it belongs to a different partition. When **event_day** moves to November 15, device D17 also starts a new partition.

Do not think of a "partition" as the data of an entire keyspace, of a single day across all devices, or of an individual row. A partition is **all rows that share the same partition key value** according to the table's exact definition.

### 6.3. A Composite Partition Key Does Not Imply Supporting Lookups by Individual Components

With the composite partition key **(tenant_id, device_id, event_day)**, query Q1 typically needs to know **all of these components**:

~~~sql
SELECT event_time, event_id, temperature, status
FROM telemetry.events_by_device_day
WHERE tenant_id = 'T01'
  AND device_id = 'D17'
  AND event_day = '2026-11-14'
LIMIT 100;
~~~

You cannot by default omit **device_id** and **event_day** and ask Cassandra to quickly find "all events for T01." Tenant T01's data is split into many partitions by both device and day. If this is a frequent query, you should design an appropriate access path instead of arbitrarily scanning large numbers of partitions.

**Distinction:** The "leftmost prefix of a compound index" rule common in some databases with multi-field indexes cannot be applied directly to Cassandra's **hashed composite partition key**.

## 7. Related Rows in a Partition: Clustering Columns

If the partition key identifies the group of records, then **clustering columns** determine the order and identity of each row **inside that group**.

For partition **(T01, D17, 2026-11-14)**:

~~~text
Partition key:
  tenant_id = T01
  device_id = D17
  event_day = 2026-11-14

Clustering columns: event_time DESC, event_id ASC

  (2026-11-14 08:31:20, E003) -> 26.5 °C, OK
  (2026-11-14 08:30:45, E002) -> 26.3 °C, OK
  (2026-11-14 08:30:10, E001) -> 28.7 °C, WARN
~~~

These rows are "related" because they share a partition key. This lets the application read a useful group in order, but **does not imply the existence of a FOREIGN KEY constraint** like between tables in a relational database.

### 7.1. Clustering Order Helps with Range Queries

To retrieve events from 08:00 to before 09:00:

~~~sql
SELECT event_time, event_id, temperature, status
FROM telemetry.events_by_device_day
WHERE tenant_id = 'T01'
  AND device_id = 'D17'
  AND event_day = '2026-11-14'
  AND event_time >= '2026-11-14T08:00:00Z'
  AND event_time <  '2026-11-14T09:00:00Z'
LIMIT 100;
~~~

Because the **full partition key** is specified, Cassandra can restrict the read to the relevant partition; the range condition on the **first clustering column** restricts the rows within that partition by time.

With **DESC** order, a query on the partition can return newer events first according to the declared clustering order. The actual efficiency of ranges and ordering still depends on row count, tombstones, storage state, and actual size.

### 7.2. Clustering Keys Ensure Row Identity Within a Partition

Suppose two events arrive within the same millisecond. If only **event_time** were the clustering key, writes with the same partition and same event_time would target the same logical row. Depending on the update payload and write timestamps, one event could overwrite the other's data.

Adding **event_id** to the clustering key distinguishes them:

~~~text
(08:30:10.000, E001)
(08:30:10.000, E002)
~~~

Therefore, when modeling event data, you must define **what unit is considered a unique row**. Cassandra performs upserts; writing with the exact same full primary key updates the existing logical row rather than creating a new row by default.

### 7.3. Clustering Columns Cannot Replace the Partition Key

If a partition contains 10 million rows, adding **event_time** as a clustering column helps locate a slice of rows within the partition; it does not split that partition into 10 million partitions to distribute load. To split data across different partitions, you must change the **partition key** (for example, by including a day/month bucket in the key).

## 8. What Does "Wide-Column" Mean?

The name **wide-column** easily leads learners to picture a row with millions of differently named attributes. In classic wide-column systems, the structure may be described in terms of row key, column family, column qualifier, and multiple cells with timestamps/versions. In Cassandra CQL, the common expressive model is **a partition containing many rows ordered by clustering columns**.

For example, an order with 100 line items can be modeled as 100 rows sharing the same **order_id** partition key. The "wide" aspect primarily lies in the **set of rows/cells under a key group**, not necessarily in a table schema with 100 declared columns.

Notes:

- A Cassandra CQL table has an explicit column schema; it does not by default allow every row to arbitrarily name millions of new columns.
- HBase/Bigtable view column families and qualifiers differently, so Cassandra syntax should not be carried over verbatim to them.
- "Wide row/partition" does not mean "the more rows you put into a single partition, the better." An oversized partition can cause read, compaction, repair, and hotspot issues.

## 9. Second Example: Line Items Belonging to the Same Order

An e-commerce application needs to retrieve all line items of an order given **tenant_id** and **order_id**. This is a group of data with a relatively clear access boundary.

A Cassandra table could be:

~~~sql
CREATE TABLE commerce.order_items_by_order (
    tenant_id text,
    order_id text,
    line_no int,
    product_id text,
    product_name_at_purchase text,
    quantity int,
    unit_price decimal,
    PRIMARY KEY ((tenant_id, order_id), line_no)
) WITH CLUSTERING ORDER BY (line_no ASC);
~~~

Assume a `commerce` keyspace is already appropriately configured. When stored:

| Partition key | Clustering key | Data |
| --- | --- | --- |
| (T01, O9001) | line_no = 1 | P10, 2 units |
| (T01, O9001) | line_no = 2 | P20, 1 unit |
| (T01, O9001) | line_no = 3 | P30, 5 units |
| (T01, O9002) | line_no = 1 | P20, 3 units |

The first three rows belong to partition **(T01, O9001)**; the last row is in a different partition. The query:

~~~sql
SELECT line_no, product_id, product_name_at_purchase,
       quantity, unit_price
FROM commerce.order_items_by_order
WHERE tenant_id = 'T01'
  AND order_id = 'O9001';
~~~

provides a suitable access flow: find the partition for order O9001 and then read the lines ordered by **line_no**.

This **does not automatically guarantee a consistent transaction across order creation, inventory deduction, and payment**. Cassandra has its own write and batch semantics; **BATCH in CQL is not an arbitrary SQL transaction across multiple partitions**, nor should it be treated as a tool to speed up bulk inserts. For problems with invariants spanning multiple tables or services, appropriate transaction and reconciliation mechanisms must be designed.

### 9.1. Static Columns: Shared Attributes of a Partition

Cassandra provides **static columns** to store a single shared value across all rows in a partition. For example:

~~~sql
CREATE TABLE commerce.order_lines_with_meta (
    tenant_id text,
    order_id text,
    line_no int,
    customer_id text static,
    product_id text,
    quantity int,
    PRIMARY KEY ((tenant_id, order_id), line_no)
);
~~~

Here **customer_id** is a shared value for the partition **(tenant_id, order_id)**, while **product_id** and **quantity** belong to each **line_no** row.

~~~text
Partition (T01, O9001):
  static customer_id = C088
  line 1 -> product P10, quantity 2
  line 2 -> product P20, quantity 1
~~~

Static columns are useful when there genuinely is shared partition metadata. They should not be abused to stuff in data that needs independent management, has its own lifecycle, or entails invariants across multiple partitions. Nor does a static value turn Cassandra into a model with JOINs or FOREIGN KEYs.

## 10. Creating Multiple Tables for Multiple Query Patterns

Staying with device telemetry data, the table **events_by_device_day** is optimized for Q1, but does not naturally answer Q3: "All ERROR-level events for tenant T01 on November 14."

A separate read table can be designed:

~~~sql
CREATE TABLE telemetry.errors_by_tenant_day (
    tenant_id text,
    event_day date,
    bucket smallint,
    event_time timestamp,
    event_id uuid,
    device_id text,
    error_code text,
    PRIMARY KEY (
        (tenant_id, event_day, bucket),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id ASC
);
~~~

In this example:

- Only error events are written to **errors_by_tenant_day**.
- **bucket** splits traffic according to a stable rule, such as a hash of device_id modulo a fixed bucket count.
- When querying all error events for the day, the application must read **the required buckets** and merge/sort them at the read layer.

If the volume of error events is small, a single partition by **(tenant_id, event_day)** may suffice; there is no need to bucket before observing the risk of large or hot partitions. Bucketing is a way of **trading read fan-out cost for write distribution**, not a free optimization.

Read paths should be explicitly described:

~~~mermaid
flowchart TD
    A["Events from devices"] --> B["Process and validate"]
    B --> C[("events_by_device_day")]
    B -->|"If error"| D[("errors_by_tenant_day")]
    E["Device history API"] --> C
    F["Tenant error list API"] --> D
~~~

The diagram only illustrates logical data paths. If the two tables are written via separate operations, you must handle cases where one table write succeeds while the other fails, duplicate retries, late-arriving data, and projection correctness. An event log/outbox or idempotent sync pipeline can be used depending on system requirements.

## 11. Which Queries Fit the Partition + Clustering Model?

Suppose the table is:

~~~text
PRIMARY KEY (
  (tenant_id, device_id, event_day),
  event_time,
  event_id
)
~~~

Access patterns:

| Query | Fits This Key? | Reason |
| --- | --- | --- |
| Events for T01/D17/day 14, newest first | **Fits** | Full partition key known, has clustering order |
| Events for T01/D17/day 14 within one hour | **Fits** | Range on the first clustering column event_time |
| One event with full partition key + time + id | **Fits** | Fully identifies the row |
| Events for T01/D17 over 30 days | **Must query multiple partitions** | event_day is part of the partition key |
| All events for T01 on a single day | **No simple direct access path** | Missing device_id from partition key |
| All events with status = ERROR | **Not directly suitable** | status is not part of the access key |
| Event by event_id without knowing device/day | **Not directly suitable** | Missing partition key and clustering prefix |

In Cassandra, CQL queries on the primary key must follow partition/clustering rules. You should not assume arbitrary JOINs, flexible analytical `GROUP BY`, or efficient lookups by any attribute.

Some Cassandra versions and distributions offer secondary indexes or **Storage-Attached Index (SAI)**. They can usefully expand the query set, but choosing an index must be based on data size, selectivity, partition distribution, deployment limits, and query plans. Secondary indexes do not make arbitrary queries cheap.

**Do not treat `ALLOW FILTERING` as a fix for the wrong key.** A query may be allowed to run, yet end up reading or filtering large amounts of data, leading to unpredictable latency under load.

## 12. Partition Size: Why Do We Sometimes Split by Day, Hour, or Bucket?

Choosing a **partition key** is a balance between:

1. **Reading few partitions** per query.
2. **Not creating oversized partitions** as data accumulates.
3. **Not concentrating load onto a hot partition**.
4. **Maintaining even data distribution** across the whole cluster.

### 12.1. Mistake: All Events of a Device Forever in One Partition

For example:

~~~text
partition key = (tenant_id, device_id)
clustering    = (event_time DESC, event_id)
~~~

This model lets you fetch all historical data for a device without knowing the date. However, a device writing for many years will cause the partition to grow continuously. Reads, compaction, repairs, or scanning many tombstones can become expensive.

Adding **event_day** to the partition key:

~~~text
partition key = (tenant_id, device_id, event_day)
~~~

bounds each partition's data to a single device-day. In return, multi-day queries must read multiple partitions.

### 12.2. Estimating Row Count and Bytes from Real Data

If a device sends about one event per second:

~~~text
1 event/second × 60 × 60 × 24 = 86,400 events/day/device
~~~

If each row takes up a certain number of bytes after encoding and storage overhead, even a daily partition can become very large. There is no single "universally safe" partition size threshold for all systems, hardware, and workloads. You must measure actual partition size, row count, row width, write/delete frequency, and query p95/p99 latency.

You can partition by **hour** or bucket:

~~~text
(tenant_id, device_id, event_day, hour_bucket)
~~~

Then each partition holds fewer rows, though an API fetching a whole day's data must merge across up to multiple hourly partitions. Choosing day/hour/month must be based on event volume, query window, and acceptable fan-out cost.

### 12.3. Hot Partitions Differ from Large Partitions

**Large partition**: accumulates too much data under one key, even if currently rarely accessed.

**Hot partition**: a key read/written at a rate higher than appropriate processing resources can handle, even if the row count is not yet high.

For example, a gateway device writing tens of thousands of events per second into a single day's partition can be a hot partition. Splitting by day does not solve bursty write load within a few minutes. You need to consider additional bucketing, splitting child devices, or partitioning by event source, while accounting for how to query and aggregate those buckets.

Do not make **current day** the sole partition key for all devices; it can funnel all writes for the day into a single logical partition.

## 13. Logical Partitioning Differs from Physical Replication

Two concepts are easily conflated:

- **Partition key** determines the grouping of rows and the corresponding token.
- **Replication strategy** determines which nodes/datacenters store replicas for that token range.

Suppose a partition for D17 has three replicas by configuration:

~~~text
Logical partition:
  (T01, D17, 2026-11-14)

Replica placements (illustrative):
  Node A -> replica 1
  Node B -> replica 2
  Node C -> replica 3
~~~

Adding replicas **does not split** D17's logical partition into three smaller partitions; replicas hold copies of the same logical data. If a partition is too hot, adding replicas may affect how some read queries are distributed, but it is not a default solution for a poor key model or hot write load.

### 13.1. How Does Consistency Level Relate to Reads/Writes?

In Cassandra, consistency levels such as **ONE**, **QUORUM**, and **LOCAL_QUORUM** govern how many replicas must participate/acknowledge an operation under a specific policy. When designing, consider:

- Availability when one or more replicas fail.
- Desired consistency level and ability to read the latest value.
- Latency, number of regions, and network delay.
- Replication factor and datacenter scope.

A quorum formula often used to reason about overlap is **R + W > RF** over the same replica set under appropriate assumptions. However, simply applying that formula does not replace understanding topology, coordinator behavior, repair, failures, timestamps, and the product's actual semantics.

The **durable write contract** also depends on the write path to commit log, memtable, replicas, and durable writes settings. RF or consistency level does not automatically substitute for backups and recovery drills for accidental deletions.

## 14. What Happens When Writing a New Row?

Suppose the application inserts an event:

~~~sql
INSERT INTO telemetry.events_by_device_day (
    tenant_id, device_id, event_day,
    event_time, event_id, temperature,
    battery_percent, status
) VALUES (
    'T01', 'D17', '2026-11-14',
    '2026-11-14T08:31:20Z',
    11111111-1111-4111-8111-111111111111,
    26.5, 83, 'OK'
);
~~~

At a conceptual level:

1. The coordinator receives the write command and determines the token from the **partition key**.
2. The system locates the replicas responsible for that token.
3. Each replica applies the engine's write path, typically involving the **commit log** and **memtable**, according to the actual write configuration.
4. Later, the memtable is flushed to an **SSTable** on disk; updates/deletes may reside across multiple SSTables.
5. **Compaction** merges stored data according to the configured strategy. On read, the engine reconciles the active logical state from the relevant pieces.

Because Cassandra organizes storage in an LSM style, you should not assume an `UPDATE` immediately seeks and modifies a "single physical row" in one file. **Upserts**, cell timestamps, TTLs, and tombstones all participate in determining the state visible on read.

This is a conceptual description. Exact details of request ordering, write ACKs, fsync, and failure guarantees must be verified in the specific deployed version/configuration.

## 15. Deletes, TTL, and Tombstones in a Multi-Row Partition

Event data often has a retention policy of 7, 30, or 90 days. Cassandra supports TTL at the write level:

~~~sql
INSERT INTO telemetry.events_by_device_day (
    tenant_id, device_id, event_day,
    event_time, event_id, temperature, status
) VALUES (
    'T01', 'D17', '2026-11-14',
    '2026-11-14T08:31:20Z',
    11111111-1111-4111-8111-111111111111,
    26.5, 'OK'
) USING TTL 2592000;
~~~

`2592000` seconds is 30 days. Expired data does not necessarily disappear from every SSTable immediately. Cassandra may use **tombstones** to represent deleted/expired data, after which compaction gets an opportunity to reclaim it under safe conditions.

Implications:

- Querying across many expired rows can incur read overhead and increase latency.
- Bulk deletes or poorly designed multi-column updates can generate many tombstones.
- Compaction strategy, data retention period, repair operations, and failed-replica handling all affect safe tombstone cleanup.
- If data is split into daily partitions, expiring entire ranges can be more favorable for time-based storage strategies, depending on the engine and compaction strategy.

For time-series data, **TimeWindowCompactionStrategy (TWCS)** can be considered when the workload and TTL policy fit. However, TWCS also requires proper configuration of windows, TTLs, write patterns, and late-arriving data handling; not every table with a timestamp is automatically suitable.

## 16. A Partition with Multiple Rows Is Not a Multi-Row Transaction

Rows in the same partition are close in terms of routing and ordering, but **that does not mean multi-row operations automatically achieve full ACID semantics like SQL transactions**.

For example, an order with three lines:

~~~text
Partition (T01, O9001):
  line 1 -> P10
  line 2 -> P20
  line 3 -> P30
~~~

If the application needs a guarantee that "all three lines must appear together or none at all," you must examine the exact atomic batch support, isolation, and boundaries of Cassandra in the version being used. A **logged batch** has specific atomicity guarantees, but does not provide full RDBMS transaction semantics for arbitrary queries or cross-table/cross-service operations.

When data has cross-partition invariants such as money transfers or inventory deduction, placing "related" rows close together is not enough to protect those invariants. You may need conditional writes/LWT within their supported scope, a state machine model, idempotent processing, an outbox, or another transactional datastore.

### 16.1. Distinguishing Query Grouping from Correctness Grouping

Putting two order lines in the same partition because **an API usually reads them together** is a query modeling decision. Computing payment totals and confirming inventory are **business consistency** requirements that need a separate, explicitly specified mechanism.

Do not infer "same partition = same transaction."

## 17. Avoid Treating Partitions as Folders and Clustering as JOINs

A limited analogy:

~~~text
Partition key   ~ Select the data group
Clustering key  ~ Find and order rows within the group
Row             ~ A logical record in the group
~~~

However:

- A partition is not a folder that the application can easily list by any prefix.
- A clustering key is not a foreign key referencing another table.
- A keyspace does not automatically correspond to an independent physical server or tenant.
- A table does not by default correspond to a SQL "normalized entity."
- A partition does not necessarily reside in a single file or on exactly one node.

Keeping these analogies within bounds helps avoid confusing the **logical model**, **access paths**, and **physical storage mechanics**.

## 18. Query-Driven Table Design Workflow: A Complete Example

Suppose a chat application needs to:

1. Get the 50 most recent messages in a room.
2. Scroll through older messages chronologically.
3. Look up a message by ID when the room containing it is known.
4. Retain messages for 12 months.

### Step 1: Choose the Frequent Read Group

Because users primarily view one room at a time, **room_id** should appear in the partition key. However, a room can exist for many years, so do not put all messages of a room into an unbounded partition.

### Step 2: Choose a Time Bucket

Choose **room_id + month_bucket** as the starting partition key. If some rooms have extreme traffic, smaller buckets or other load-splitting schemes can be considered.

### Step 3: Choose Row Ordering

Within a room's month, order by **sent_at DESC** and then **message_id** to distinguish messages with the same timestamp:

~~~sql
CREATE TABLE chat.messages_by_room_month (
    room_id text,
    month_bucket text,
    sent_at timestamp,
    message_id uuid,
    sender_id text,
    body text,
    PRIMARY KEY (
        (room_id, month_bucket),
        sent_at,
        message_id
    )
) WITH CLUSTERING ORDER BY (
    sent_at DESC,
    message_id ASC
);
~~~

The example table assumes the `chat` keyspace is already configured. Month values must follow a consistent format, such as `2026-11`.

### Step 4: Write the Main Query

~~~sql
SELECT sent_at, message_id, sender_id, body
FROM chat.messages_by_room_month
WHERE room_id = 'R100'
  AND month_bucket = '2026-11'
LIMIT 50;
~~~

If this month has fewer than 50 messages, the application must query the previous month and merge the result pages. Cassandra does not automatically execute a month-range query across multiple partitions just because **month_bucket** values are lexicographically ordered.

### Step 5: Design Pagination

For data within a single partition, driver paging can be used with the paging state mechanism provided by the driver/database. When moving from the current month to the previous month, the application layer needs to manage buckets and cursors appropriately.

Do not default to large `OFFSET` pagination as in some SQL patterns. Rules are needed to prevent duplicates or missed messages when new data arrives while the user is scrolling.

### Step 6: Solve Lookup by ID

If both room and month are known, querying by the full primary key can be very direct. If only **message_id** is known without the month, the main table does not support it natively. A separate lookup table can be maintained:

~~~text
message_id -> room_id, month_bucket, sent_at
~~~

The lookup path must be updated reliably, with a strategy for handling duplicate/missing writes and retention-based deletes.

### Step 7: Evaluate Load and Lifecycle

Measure the monthly message count of the largest room, message sizes, delete/edit rates, TTL/tombstones, number of partitions accessed while scrolling, and recovery time. If skew between rooms is high, bucketing may need to be revised before production.

This workflow shows that table structure is a consequence of **primary queries, row uniqueness, and partition bounds**, not just a message's attribute list.

## 19. Comparing the Same Data in SQL and Wide-Column

To see the differences clearly, consider device event history:

| Aspect | Typical RDBMS | Query-Driven Cassandra |
| --- | --- | --- |
| Initial design | Entities, relationships, constraints, queries | Dominant queries, partition key, clustering key |
| Identification | Primary key/unique constraints | Primary key consisting of partition + clustering |
| Filtering on multiple attributes | Indexes, JOINs, SQL optimizer | Prioritizes designed access patterns; secondary indexes have limits |
| Data grouping | Tables and indexes; partitioning if needed | Rows sharing the same partition key |
| Storage/read ordering | Indexes/sort operations per query | Clustering order within a partition |
| Data distribution | Depends on configuration and product | Token/partitioner/replication are core |
| Major query changes | Can add indexes/queries | May need to add tables/projections |
| Relationships between tables | JOIN, FOREIGN KEY, transactions | Often denormalized and coordinated updates |

This is a directional comparison. A modern RDBMS also has partitioning, sharding, and JSON; a modern NoSQL system may support indexes/transactions to varying degrees. You should not choose solely by technology label while ignoring data volume, access patterns, and operational capability.

## 20. Common Modeling Mistakes

### 20.1. Using `tenant_id` as the Sole Partition Key

If a tenant has millions of devices and high write rates, all data piles into one logical partition. You must split by device/time or appropriate access criteria, while also considering tenant-wide query needs.

### 20.2. Thinking Clustering Columns Distribute Data Across Nodes

Clustering columns only order rows **within a partition**. A hot partition stays hot even with millions of clustering key values.

### 20.3. Stuffing Every Relationship Into One Overly Wide Table

A table mixing device profiles, event history, configurations, and alerts with different lifecycles can complicate updates and retention. Choose tables by query and group data with compatible lifecycles; not everything related to a device needs to live in the same partition.

### 20.4. Designing for Average Data

Normal devices emit 100 events/day, whereas gateway devices emit millions of events/day. Skewed distributions cause hot/large partitions. You must measure against the largest group, highest frequency, and actual retention period.

### 20.5. Using `ALLOW FILTERING` by Default

Querying on attributes not in the key can turn into broad scans/filtering. When it is a primary read path, design an appropriate additional table/index instead of relying on post-read filtering.

### 20.6. Assuming Related Rows Have Automatic Transactions

Sharing a partition gives data the same access path, but does not replace concurrency control, atomicity, and business invariants. All consistency requirements must be explicitly defined.

### 20.7. Not Planning for TTL/Tombstones and Late-Arriving Data

Backlogged or TTL-expired data does not physically vanish instantly. If an event arrives many days late, it may fall outside the optimized compaction/retention window. Policies for time windows, compaction, repair, and testing with realistic data are needed.

### 20.8. Confusing Replication Factor with Partition Count

RF = 3 means the target is three replicas for a partition within the configured scope. It does not split a partition into three smaller chunks or turn a cross-partition query into a single-partition query.

## 21. Practice Exercises

### Exercise 1: Identify Rows Belonging to the Same Partition

Given:

~~~sql
PRIMARY KEY ((tenant_id, account_id, year_month), created_at, entry_id)
~~~

Records:

~~~text
(T01, A1, 2026-11, 09:00, E1)
(T01, A1, 2026-11, 09:05, E2)
(T01, A1, 2026-12, 08:00, E3)
(T01, A2, 2026-11, 09:10, E4)
~~~

**Question:** How many partitions are there? Which records are in the same partition?

**Hint:** There are three partitions: the first two records share **(T01, A1, 2026-11)**; the third and fourth records belong to two different partitions. **created_at** and **entry_id** identify/order rows within a partition and do not create new partitions.

### Exercise 2: Choose a Partition Key for Sensor History

Frequent query: fetch data for a single device on a given day. The system has 10,000 devices, some of which are gateways emitting many events per second.

Three options:

~~~text
A. partition key = (day)
B. partition key = (device_id)
C. partition key = (device_id, day)
~~~

**Hint:** **C** is usually a reasonable starting point for the stated query because it both groups by device and bounds history by day. However, when gateways have very high traffic, even a daily partition can become too hot/large; you should measure and consider smaller buckets.

### Exercise 3: Adapting to a New Query

The table is already optimized for:

~~~text
(tenant_id, device_id, day) -> event_time DESC
~~~

A new requirement is to "get all ERROR-level events for a tenant on a day, newest first."

**Hint:** You cannot simply query `status = 'ERROR'` and expect to use the current table efficiently, because device_id is missing from the partition key and status is not part of the key. Consider a projection/table **errors_by_tenant_day**, with bucketing if traffic is large enough; explicitly define the synchronization mechanism.

### Exercise 4: Evaluate an Order Table

Table:

~~~sql
PRIMARY KEY ((tenant_id, order_id), line_no)
~~~

**Question:** What is this table suitable for retrieving? Can it be used directly to fetch all orders of a tenant by day?

**Hint:** The table is suitable for retrieving **the lines of a specific order**, ordered by line_no. Listing a tenant's orders by day requires another read model/index, such as **orders_by_tenant_day** with an appropriate partition and clustering key.

### Exercise 5: Time Buckets and Pagination

An application stores messages by partition **(room_id, month_bucket)**, clustering **sent_at DESC**. A user scrolls past the end of November into October.

**Hint:** Once data from the November partition is exhausted, the API must continue querying the October partition, maintain an appropriate cursor, and merge results. There is no automatic range scan across partitions just because months are comparable.

## 22. Conclusion

In a Cassandra-style wide-column model, a **keyspace** organizes namespace and replication, a **table** defines the schema along with access paths, a **partition key** groups rows so the system can distribute and locate data, and **clustering columns** distinguish and order related rows within a partition. A set of rows sharing a partition can be read very efficiently when a query matches the key, though oversized or hot partitions remain an operational risk.

Sound design starts with **common queries**, followed by choosing partition boundaries, clustering order, row uniqueness, TTL/compaction policies, and secondary read paths. Reading data in multiple ways may require multiple query-serving tables; distribution and replication must also be evaluated separately from atomicity and business data integrity.
