# Query-Driven Table Design and Read Ordering Within a Partition

In the **wide-column** NoSQL model, the first question when designing data is usually not "what entities exist?" but rather **"which keys will the application read data by, in what order, and at what frequency?"** For Apache Cassandra and ScyllaDB-style systems, a table is organized around a **partition key** and **clustering columns**: the partition key determines the group of data to access, while clustering columns determine the order of rows within that group.

An appropriate design lets a query read the first few rows of a partition without scanning the entire dataset. A poor design can force a "20 newest events" dashboard to scan many partitions, read excessive rows, or rely on expensive filtering.

This lesson builds an end-to-end example: **storing IoT device telemetry readings to view the latest data, query data by time range, and look up an event by ID**. Through it, we will choose the partition key, clustering key, sort order, bucketing scheme, and tables serving each query.

> **Scope:** Examples use Cassandra-style CQL syntax. Certain choices around transactions, physical partitioning, indexes, and operational limits differ across wide-column products. The statements are design examples for learning, not benchmark results from a specific cluster.

## 1. Read Business Requirements Before Drawing the Schema

Suppose a monitoring platform has multiple organizations (*tenants*). Each organization has many devices. A device may send temperature, battery, and alert-level readings every few seconds.

A measurement record:

~~~json
{
  "tenantId": "factory-a",
  "deviceId": "sensor-17",
  "readingId": "85c1bdc5-9367-4648-a283-408cfc74e5db",
  "observedAt": "2026-11-14T12:05:23Z",
  "temperatureC": 28.4,
  "batteryPercent": 83,
  "severity": "NORMAL"
}
~~~

Keep **`observedAt`** as the time the device recorded the data, which may differ from server receipt time `receivedAt`. If data arrives late or out of order, the dashboard must still define which timestamp is used for ordering.

Important read requirements:

| Code | Application Question | Filter Conditions | Ordering, Limit |
| --- | --- | --- | --- |
| **Q1** | Get the 20 newest readings for a device | `tenantId`, `deviceId` | Newest first, `LIMIT 20` |
| **Q2** | View device data over 30 minutes | Tenant, device, time range | Chronological, paginated |
| **Q3** | Find reading details knowing only `readingId` | Tenant and reading ID | Returns one record |
| **Q4** | List the newest CRITICAL alerts for a tenant | Tenant, alert level | Newest first, across many devices |
| **Q5** | View hourly average temperature for a device | Tenant, device, hour range | Hourly |

Each query has a different access path. In particular, Q1 and Q2 always know the **device**, whereas Q4 needs to read **across many devices**. Therefore, you should not assume a single table will serve all of them well.

### 1.1. Visualizing the Read Path

~~~mermaid
flowchart LR
    A["Dashboard: device sensor-17"] --> B["Tenant + Device + hour range"]
    B --> C["Locate partition"]
    C --> D["Read rows by observedAt DESC"]
    D --> E["Return 20 newest records"]
~~~

Notable point: if the input already identifies the key group to access and rows inside that group are stored in the appropriate order, the database can serve the query without sorting a system-wide dataset.

## 2. Partition Key, Clustering Key, and Primary Key

In CQL, a *primary key* can consist of two parts:

~~~sql
PRIMARY KEY ((partition_key_columns), clustering_columns)
~~~

The **partition key** identifies the logical partition containing the rows. **Clustering columns** determine row order inside the partition and enable conditional slice access along the sorted columns.

A short example:

~~~sql
CREATE TABLE readings_demo (
    device_id text,
    event_time timestamp,
    reading_id uuid,
    value double,
    PRIMARY KEY ((device_id), event_time, reading_id)
) WITH CLUSTERING ORDER BY (event_time DESC, reading_id ASC);
~~~

Here:

- `device_id` is the **partition key**: readings for the same device belong to one logical partition.
- `event_time` is the first clustering column: newer records are placed first.
- `reading_id` is the second clustering column: distinguishes records with the same timestamp and establishes deterministic ordering for ties.
- `value` is a regular data column and does not determine a row's position in the partition.

A partition can be visualized as:

~~~text
partition: device_id = sensor-17
┌────────────────────────┬──────────────────┬───────┐
│ event_time (DESC)      │ reading_id (ASC) │ value │
├────────────────────────┼──────────────────┼───────┤
│ 2026-11-14 12:05:23    │ 85c1...          │ 28.4  │
│ 2026-11-14 12:02:00    │ 0a12...          │ 28.1  │
│ 2026-11-14 12:02:00    │ 9d20...          │ 28.2  │
│ 2026-11-14 12:01:10    │ 51a2...          │ 27.9  │
└────────────────────────┴──────────────────┴───────┘
~~~

With `ORDER BY event_time DESC, reading_id ASC`, the `12:05:23` record precedes `12:02:00`; among records sharing `12:02:00`, `reading_id` breaks the tie.

### 2.1. Primary Key Does Not Mean a Single ID Column

In the relational model, learners are used to using `id` to identify a row. In wide-column databases, a row can be identified by the **combination of partition key and clustering columns**. Two rows are allowed to have the same `device_id` and `event_time` if `reading_id` differs.

The key combination:

~~~text
(device_id, event_time, reading_id)
~~~

must uniquely identify a single row. If the design uses only:

~~~sql
PRIMARY KEY ((device_id), event_time)
~~~

then two writes for the same device and same timestamp target the exact same row. Because Cassandra uses *upsert* write semantics for that key, one write can update/overwrite the value according to write-version resolution rules instead of creating an independent record. Adding `reading_id` when multiple events can occur at the same timestamp prevents data-loss bugs caused by an insufficiently distinct key.

### 2.2. Composite Partition Keys

Example:

~~~sql
PRIMARY KEY ((tenant_id, device_id, hour_bucket), observed_at, reading_id)
~~~

The three columns `tenant_id`, `device_id`, and `hour_bucket` **together form one partition key**. These are not three independent sorting levels.

To access a partition efficiently, a typical query must supply **all partition key components** via equality predicates; for instance, you cannot supply only `tenant_id` and expect the database to automatically locate and chronologically sort data across all devices.

### 2.3. Distinguish Ordering Within a Partition from Whole-Table Ordering

Partitions are distributed across nodes via the system's partitioning mechanism. **Clustering order only governs row ordering inside a single partition**; it does not guarantee that all rows across different partitions are returned in a global chronological order.

~~~text
Partition (factory-a, sensor-17, 2026-11-14T12)
  12:59 -> 12:58 -> 12:57 -> ...

Partition (factory-a, sensor-17, 2026-11-14T11)
  11:59 -> 11:58 -> 11:57 -> ...

Partition (factory-a, sensor-18, 2026-11-14T12)
  12:59 -> 12:56 -> 12:55 -> ...
~~~

If an API needs "the 20 newest records across **all devices**," a per-device table alone is not enough. The application must merge data from multiple partitions or build a table dedicated to that query pattern.

## 3. From Q1/Q2 to the Main Table: readings_by_device_hour

Because queries usually fetch readings for **one device over a time interval**, we choose:

- Partition key: `(tenant_id, device_id, hour_bucket)`.
- First clustering column: `observed_at DESC`.
- Second clustering column: `reading_id ASC` to distinguish readings at the same timestamp.
- Display-only fields: `temperature_c`, `battery_percent`, `severity`.

`hour_bucket` is a UTC string in `YYYY-MM-DDTHH` format, such as `2026-11-14T12`. Using such a string keeps the example readable; real products can choose another data type or bucketing technique as long as **bucket generation is consistent between writes and reads**.

### 3.1. CQL Table Creation

~~~sql
CREATE TABLE readings_by_device_hour (
    tenant_id text,
    device_id text,
    hour_bucket text,
    observed_at timestamp,
    reading_id uuid,
    temperature_c double,
    battery_percent int,
    severity text,
    received_at timestamp,
    PRIMARY KEY (
        (tenant_id, device_id, hour_bucket),
        observed_at,
        reading_id
    )
) WITH CLUSTERING ORDER BY (
    observed_at DESC,
    reading_id ASC
);
~~~

In this table, one partition holds data for **exactly one tenant, one device, and one UTC hour**. Rows inside are accessed in descending `observed_at` order.

### 3.2. Sample Data

~~~sql
INSERT INTO readings_by_device_hour (
    tenant_id, device_id, hour_bucket,
    observed_at, reading_id,
    temperature_c, battery_percent, severity, received_at
) VALUES (
    'factory-a', 'sensor-17', '2026-11-14T12',
    '2026-11-14T12:01:10Z',
    51a2b1a0-7b56-4afc-bddb-7519c13af175,
    27.9, 84, 'NORMAL', '2026-11-14T12:01:11Z'
);

INSERT INTO readings_by_device_hour (
    tenant_id, device_id, hour_bucket,
    observed_at, reading_id,
    temperature_c, battery_percent, severity, received_at
) VALUES (
    'factory-a', 'sensor-17', '2026-11-14T12',
    '2026-11-14T12:05:23Z',
    85c1bdc5-9367-4648-a283-408cfc74e5db,
    28.4, 83, 'NORMAL', '2026-11-14T12:05:24Z'
);

INSERT INTO readings_by_device_hour (
    tenant_id, device_id, hour_bucket,
    observed_at, reading_id,
    temperature_c, battery_percent, severity, received_at
) VALUES (
    'factory-a', 'sensor-17', '2026-11-14T12',
    '2026-11-14T12:02:00Z',
    0a128a16-0c9d-422a-b28d-a0a58e173cc1,
    28.1, 84, 'NORMAL', '2026-11-14T12:02:03Z'
);

INSERT INTO readings_by_device_hour (
    tenant_id, device_id, hour_bucket,
    observed_at, reading_id,
    temperature_c, battery_percent, severity, received_at
) VALUES (
    'factory-a', 'sensor-17', '2026-11-14T12',
    '2026-11-14T12:02:00Z',
    9d205f51-ac25-4317-b8c6-904e0371f94b,
    28.2, 84, 'NORMAL', '2026-11-14T12:02:06Z'
);
~~~

Even though the `INSERT` statements do not execute in chronological order, reading a partition still follows the clustering order. **Write order into the database is not what determines read order within a partition**.

### 3.3. Query Q1: 20 Newest Records

~~~sql
SELECT observed_at, reading_id, temperature_c,
       battery_percent, severity
FROM readings_by_device_hour
WHERE tenant_id = 'factory-a'
  AND device_id = 'sensor-17'
  AND hour_bucket = '2026-11-14T12'
LIMIT 20;
~~~

Because the full partition key is provided and the default clustering order is already descending by time, the query does not need to sort after receiving the whole partition.

You can make the intent explicit:

~~~sql
SELECT observed_at, reading_id, temperature_c
FROM readings_by_device_hour
WHERE tenant_id = 'factory-a'
  AND device_id = 'sensor-17'
  AND hour_bucket = '2026-11-14T12'
ORDER BY observed_at DESC, reading_id ASC
LIMIT 20;
~~~

In Cassandra's model, `ORDER BY` is constrained by clustering order and partition key conditions; it is **not an arbitrary sort on any field** as learners might expect from a general SQL query.

With the sample data, the expected order is:

| Position | observed_at | reading_id (short) | temperature_c |
| --- | --- | --- | ---: |
| 1 | 12:05:23 | 85c1… | 28.4 |
| 2 | 12:02:00 | 0a12… | 28.1 |
| 3 | 12:02:00 | 9d20… | 28.2 |
| 4 | 12:01:10 | 51a2… | 27.9 |

The two `12:02:00` records are ordered by ascending `reading_id`. This is why tie-breaking order should be designed right away whenever timestamps may collide.

### 3.4. Query Q2: Time Range Within the Same Partition

For example, finding data from 12:02 to before 12:04:

~~~sql
SELECT observed_at, reading_id, temperature_c
FROM readings_by_device_hour
WHERE tenant_id = 'factory-a'
  AND device_id = 'sensor-17'
  AND hour_bucket = '2026-11-14T12'
  AND observed_at >= '2026-11-14T12:02:00Z'
  AND observed_at <  '2026-11-14T12:04:00Z';
~~~

The `observed_at` predicate is a **clustering slice** within the specified partition. It works because `observed_at` comes first in the clustering column list.

If you also need to filter `temperature_c > 30`, the `temperature_c` column is in neither the partition key nor the clustering key. The database does not naturally have an efficient access path for that predicate. If this is an important query, a dedicated model or index suited to the product and workload must be considered.

## 4. Why Not Put All Data for a Device Into One Partition?

An intuitive initial choice:

~~~sql
PRIMARY KEY ((tenant_id, device_id), observed_at, reading_id)
~~~

All history for device `sensor-17` would belong to the same logical partition, even when written over many years. This lets you fetch the newest records directly, but the partition can grow very large.

Suppose a device produces **5 records/second**, with each row having an average logical data size of around **800 bytes**:

~~~text
Records/day = 5 × 86,400 = 432,000
Logical data/day = 432,000 × 800 bytes
                 = 345,600,000 bytes
                 ≈ 329.6 MiB

Records/hour = 5 × 3,600 = 18,000
Logical data/hour = 18,000 × 800 bytes
                  = 14,400,000 bytes
                  ≈ 13.7 MiB
~~~

These numbers exclude metadata, tombstones, storage structures, compression, and replicas. Splitting **by hour** substantially reduces the logical data inside a single partition under these assumptions.

There is no single optimal partition size limit applicable to every Cassandra cluster. Suitable size also depends on row payload, update frequency, tombstones, query patterns, engine version, compaction, memory capacity, and SLAs. Hence, **hourly bucketing is only a design hypothesis derived from the example workload** and must be validated against real data and cluster measurements.

### 4.1. Choosing Bucket Size Based on Growth Rate

| Bucket | Advantage | Trade-off |
| --- | --- | --- |
| No bucketing | Device history queries can target a single partition | Unbounded partition growth, high long-term risk |
| Daily | Fewer partitions, easy to fetch a day's data | For high-write devices, partitions can get large |
| Hourly | Bounds rows per partition in high-event workloads | Multi-hour queries must read multiple partitions |
| Every 5 minutes | Even smaller partitions | Many partitions and long-range queries need greater fan-out |
| Time + shard count | Can split load for ultra-hot devices | Must query, merge, and sort results across multiple shards |

A rough formula:

~~~text
Rows/bucket ≈ write rate of one device (rows/sec)
              × seconds in bucket

Logical data/bucket ≈ rows/bucket
                      × average row size
~~~

Remember to measure **p95/p99 row size** and the **highest-rate device**, not just the fleet-wide average rate.

### 4.2. Bucket Generation Rules Must Be Consistent

For example, data at `2026-11-14T12:59:59Z` belongs to `hour_bucket = 2026-11-14T12`; data at `13:00:00Z` belongs to `2026-11-14T13`.

A pseudocode function:

~~~python
from datetime import datetime, timezone

def utc_hour_bucket(observed_at: datetime) -> str:
    if observed_at.tzinfo is None:
        raise ValueError("Timestamp must have a timezone")
    return observed_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H")
~~~

If service A computes buckets in UTC while service B computes them in local time, the same event can be written to a different partition than the reader queries. That is a key-modeling bug, not a `SELECT` feature bug.

### 4.3. Late-Arriving Data

An event recorded at 11:58 but received by the server at 12:10 still belongs to **bucket 11** if the design orders by `observed_at`. Thus writes do not necessarily hit only the current hour's partition.

If device clocks are untrustworthy, you must clearly define whether `observed_at`, `received_at`, or both are used, along with how skewed timestamps are handled. Read ordering on a column is only valid for the **chosen meaning of time**.

## 5. When Queries Cross Multiple Partition Boundaries

Q1 asks for the "20 newest records," yet the current hour might only have 3 records so far. Querying a single bucket returns only 3, even though thousands exist in the previous hour.

An application algorithm:

~~~text
INPUT: tenant_id, device_id, now, limit=20
results = []
bucket = UTC_HOUR(now)

WHILE len(results) < 20 AND bucket is still within retention:
    need = 20 - len(results)
    batch = QUERY readings_by_device_hour
            WHERE partition=(tenant_id, device_id, bucket)
            ORDER BY observed_at DESC
            LIMIT need
    APPEND batch to results
    bucket = previous_utc_hour(bucket)

RETURN results[:20]
~~~

Because buckets are **disjoint and contiguous time intervals**, if data is bucketed consistently by `observed_at`, you can read the current hour first and then previous hours to construct newest-first order.

If data is further spread across multiple **shards within the same hour**, you cannot simply concatenate shard 0 followed by shard 1: you must **merge by the sort key** to guarantee the global top 20.

### 5.1. Range Queries Spanning Two Hours

For instance, viewing `11:45` to `12:15`. The application must read two partitions:

~~~text
(factory-a, sensor-17, 2026-11-14T11)
  observed_at >= 11:45 and < 12:00

(factory-a, sensor-17, 2026-11-14T12)
  observed_at >= 12:00 and < 12:15
~~~

The application combines results by `observed_at` and `reading_id`. A `WHERE hour_bucket >= ...` query is not a general solution because `hour_bucket` is a **component of the partition key**; Cassandra does not provide free global sorting across partition key ranges the way a relational system might with a different index.

### 5.2. Choosing a Pagination Strategy

When reading multiple pages within **one partition**, Cassandra drivers commonly support **paging state** to resume query results:

~~~python
# Illustrative code following the Cassandra Python driver model.
statement = session.prepare("""
    SELECT observed_at, reading_id, temperature_c
    FROM readings_by_device_hour
    WHERE tenant_id = ?
      AND device_id = ?
      AND hour_bucket = ?
""")

bound = statement.bind(("factory-a", "sensor-17", "2026-11-14T12"))
bound.fetch_size = 100
result = session.execute(bound)

for row in result:
    consume(row)
~~~

`fetch_size` specifies the page size exchanged between driver and server; it is **not a limit on total rows**. The loop can cause the driver to fetch multiple pages. If the API only needs 20 rows, use `LIMIT 20`; if the API allows a "next page," design storage and usage of paging state consistent with the driver and access controls.

**Paging state is not an immutable snapshot.** Under concurrent writes or deletes, a multi-request pagination walk can observe a changing dataset. For APIs needing stable results, you can fix an **upper time boundary** (*high-water mark*) and design a cursor containing the last sort key, current bucket, and query parameters. Cursors are access-control inputs whose integrity and tenant scope must be validated.

### 5.3. Multi-Bucket Pagination Requires Tracking Multiple States

When a page ends partway through `hour_bucket=12`, the next page must resume from the remaining position **inside that bucket** before moving to bucket 11. At minimum, the cursor must know:

- Authenticated tenant/device and filter conditions.
- Current bucket being read.
- Last position or corresponding paging state.
- Upper time boundary if stability across pages is needed.

Do not use a large offset `OFFSET 100000` out of SQL habit: typical wide-column queries are optimized for **sequential key and cursor reads**, not skipping arbitrary numbers of rows across the entire dataset.

## 6. Designing a Dedicated Table for Q3: Access by readingId

Suppose a detail page receives the URL:

~~~text
/readings/85c1bdc5-9367-4648-a283-408cfc74e5db
~~~

The application knows only `readingId` and the authenticated tenant; it does not know `deviceId`, `hourBucket`, or `observedAt`. The table `readings_by_device_hour` **has no lookup path by readingId alone** because `reading_id` is a clustering column positioned after `observed_at`.

One design direction is creating a table directly serving Q3:

~~~sql
CREATE TABLE reading_by_id (
    tenant_id text,
    reading_id uuid,
    device_id text,
    observed_at timestamp,
    hour_bucket text,
    temperature_c double,
    battery_percent int,
    severity text,
    PRIMARY KEY ((tenant_id, reading_id))
);
~~~

Query:

~~~sql
SELECT *
FROM reading_by_id
WHERE tenant_id = 'factory-a'
  AND reading_id = 85c1bdc5-9367-4648-a283-408cfc74e5db;
~~~

**Why is `(tenant_id, reading_id)` enclosed in partition key parentheses?** Because we want direct lookup by *both* tenant and ID; if written as `PRIMARY KEY (tenant_id, reading_id)`, then `tenant_id` would be the partition key and `reading_id` would become a clustering column, piling every reading of a tenant into one huge partition.

The new table **duplicates part of the data** from the first table to support Q3. This is the *query-first* design common in wide-column modeling: multiple tables with different key layouts for different queries.

### 6.1. Writing to Both Tables

~~~text
On receiving reading R:
  1. Compute hour_bucket from observedAt in UTC.
  2. Write R to readings_by_device_hour.
  3. Write R to reading_by_id.
~~~

With two independent write operations, step 1 may succeed while step 2 fails. The application needs a strategy for **safe retries, event/outbox patterns, synchronization, or secondary data rebuilding**, depending on required business consistency. You must not conclude that two tables are automatically in sync simply because they live in the same cluster.

Using the same `reading_id` and deterministic keys on retries avoids creating extra logical rows in each table. However, standard CQL writes have upsert semantics by primary key; if payloads differ or two writers have different write timestamps, conflict resolution rules must also be handled. "Same key" is only one part of idempotency design.

## 7. Q4: CRITICAL Alerts Across Multiple Devices

Query:

~~~text
For tenant factory-a, get the 50 newest CRITICAL alerts
across all devices in the last 1 hour.
~~~

The per-device table is **ill-suited** to answer this. If the tenant has 100,000 devices, scanning every device to look for alerts is far too expensive.

Because Q4 is an important access path, you can maintain an **additional table containing only CRITICAL alerts** keyed by tenant + hour bucket:

~~~sql
CREATE TABLE critical_readings_by_tenant_hour (
    tenant_id text,
    hour_bucket text,
    shard_no smallint,
    observed_at timestamp,
    reading_id uuid,
    device_id text,
    temperature_c double,
    PRIMARY KEY (
        (tenant_id, hour_bucket, shard_no),
        observed_at,
        reading_id
    )
) WITH CLUSTERING ORDER BY (
    observed_at DESC,
    reading_id ASC
);
~~~

`shard_no` is a way to spread load if a tenant produces too many alerts in a single hour. For example, the application computes:

~~~text
shard_no = stable_hash(reading_id) mod 8
~~~

Queries must read the relevant shards and **merge results chronologically**:

~~~sql
SELECT observed_at, reading_id, device_id, temperature_c
FROM critical_readings_by_tenant_hour
WHERE tenant_id = 'factory-a'
  AND hour_bucket = '2026-11-14T12'
  AND shard_no = 0
LIMIT 50;
~~~

Iterate across the required shards, then run a top-50 merge algorithm in the application to obtain the exact 50 alerts across the tenant. If the previous hour is also needed, continue into earlier buckets chronologically.

**Clear trade-offs:**

- No sharding: fewer read calls, but a device-heavy tenant may suffer hot or oversized partitions.
- Sharding: better write dispersion, but requires read fan-out and merging, adding cost and complexity.
- If Q4 is rarely used, consider asynchronous analytics or another query engine; there is no need to build secondary tables for every imaginable question.

Rows with `severity` equal to CRITICAL are **filtered at the write step into this table**; this table is a *materialized read model* managed by the application or pipeline. If a reading's severity changes, the workflow must know how to add/remove or adjust the record in the read model so resolved alerts are not displayed as new ones.

## 8. Q5: Hourly Statistics Differ from Reading Individual Events

A dashboard needs the hourly average temperature of `sensor-17` over 30 days. Computing this by scanning all raw readings for every hour requires reading a massive number of rows.

An aggregation table can be designed:

~~~sql
CREATE TABLE temperature_stats_by_device_day (
    tenant_id text,
    device_id text,
    day_bucket date,
    hour_start timestamp,
    sample_count bigint,
    temperature_sum double,
    min_temperature double,
    max_temperature double,
    PRIMARY KEY (
        (tenant_id, device_id, day_bucket),
        hour_start
    )
) WITH CLUSTERING ORDER BY (hour_start DESC);
~~~

Query daily aggregated data:

~~~sql
SELECT hour_start, sample_count, temperature_sum,
       min_temperature, max_temperature
FROM temperature_stats_by_device_day
WHERE tenant_id = 'factory-a'
  AND device_id = 'sensor-17'
  AND day_bucket = '2026-11-14';
~~~

The application computes:

~~~text
average_temperature = temperature_sum / sample_count
                      (if sample_count > 0)
~~~

If late-arriving or updated events occur, you must define how to update statistics **without double-counting on retries**. Separating `sum` and `count` makes aggregation explainable, yet independent counter increments across two fields do not inherently provide exactly-once semantics. Complex workloads require an event-processing pipeline, per-`readingId` state, and a strategy for correcting results when late data arrives.

Here we already have three table patterns for three different needs:

~~~mermaid
flowchart TD
    W["A new measurement record"] --> A["readings_by_device_hour<br/>Q1/Q2: history by device"]
    W --> B["reading_by_id<br/>Q3: lookup by readingId"]
    W --> C{"Is CRITICAL?"}
    C -->|Yes| D["critical_readings_by_tenant_hour<br/>Q4: newest alerts"]
    W --> E["Aggregation stream<br/>Q5: hourly stats"]
    E --> F["temperature_stats_by_device_day"]
~~~

There is no immutable "one table equals one entity" rule. A single entity may appear in multiple tables so frequent access paths avoid unintended scanning or filtering costs.

## 9. Key Rules When Using Clustering Columns

### 9.1. Column Order in the Key Matters Greatly

Compare two schemas:

~~~sql
-- Design A: prioritize time filtering, then distinguish reading
PRIMARY KEY ((tenant_id, device_id, hour_bucket), observed_at, reading_id)

-- Design B: prioritize reading_id before time
PRIMARY KEY ((tenant_id, device_id, hour_bucket), reading_id, observed_at)
~~~

Design A serves queries over `observed_at` ranges. Design B does not share the same efficient path to fetch "the 20 newest records," because the first clustering column is `reading_id` and rows are ordered by ID before time is considered.

**You cannot swap two clustering columns and expect query capabilities to stay the same.**

### 9.2. Conditions on Clustering Columns Follow Prefix Rules

Suppose:

~~~sql
PRIMARY KEY ((tenant_id, device_id), reading_type, observed_at, reading_id)
~~~

Rows in the partition are grouped by `reading_type` first, and only then by `observed_at`. This favors:

~~~sql
SELECT *
FROM some_readings_table
WHERE tenant_id = 'factory-a'
  AND device_id = 'sensor-17'
  AND reading_type = 'TEMPERATURE'
  AND observed_at >= '2026-11-14T12:00:00Z';
~~~

However, if Q1 needs **the newest readings of all types** for the device, putting `reading_type` first splits the data into multiple groups and does not provide the desired overall chronological order.

The design takeaway is: **every preceding clustering column affects how subsequent columns can be range-scanned**. The designer must order columns according to actual queries.

### 9.3. Ascending and Descending Order Do Not Replace Filtering

`CLUSTERING ORDER BY (observed_at DESC)` puts newer data first in a partition, which is ideal for Q1. It does not automatically answer "all records where temperature is greater than 35 degrees." `ORDER BY` is a sorting mechanism on **clustering columns**; it does not turn every column into a searchable key.

### 9.4. Conditions Covering Multiple Partitions Do Not Yield a Global Sort

Even when every partition has `observed_at DESC`, combining data from multiple devices or buckets still requires application-side or query-engine merge logic. Do not confuse "each sublist is sorted" with "the entire list is sorted."

## 10. Why ALLOW FILTERING Is Not a Fix for Key Modeling

When encountering a query that does not match the partition/clustering key, learners sometimes try adding `ALLOW FILTERING` so CQL permits execution. This does not create a directly traversable index; the database may have to read or inspect massive amounts of data just to filter down to a few rows.

For example:

~~~sql
-- A query pattern that may be rejected, or require expensive filtering:
SELECT *
FROM readings_by_device_hour
WHERE severity = 'CRITICAL'
ALLOW FILTERING;
~~~

If the table has billions of records and only 0.01% are CRITICAL, the number of rows inspected can vastly exceed the rows actually returned. Even with `LIMIT 50`, you cannot assume the server only needs to inspect 50 rows to find 50 matching results.

To handle this:

1. Determine whether this is a **frequent and critical** query.
2. If yes, build an access path such as `critical_readings_by_tenant_hour` or an index suited to the technology and workload.
3. If only used for periodic analytics, consider a pipeline/export to a suitable analytical system.
4. Use `ALLOW FILTERING` only when you clearly understand the cost and data scope the query must inspect—never treat it as a default table-design method.

Some Cassandra versions provide secondary indexes, Storage-Attached Indexes, or other capabilities to support query predicates. The existence of those features does not replace evaluating selectivity, data distribution, result size, and critical read paths.

## 11. Fast Queries Require Moderate Partitions and Balanced Load Distribution

Designing the right partition key is not only about **query shape** but also about **data scale and traffic skew**.

### 11.1. Oversized Partitions

For a device writing continuously for many years, an unbucketed `(tenant_id, device_id)` partition can grow huge. Consequences can include:

- Heavy resource consumption when reading/compacting/repairing data.
- Wide range reads pulling in many SSTables and many tombstones.
- Some queries taking a long time or producing excessive pagination.
- Harder maintenance tasks and load distribution.

Time bucketing bounds the number of logical rows/partition, though you still must verify against **actual data and latency targets**.

### 11.2. Hot Partitions

Suppose `sensor-17` emits 50,000 events/second, while most devices emit only one event/minute. Even though the partition key includes many distinct devices, `sensor-17`'s write stream can create a **hotspot** in the current bucket.

Options to consider:

- Use smaller time buckets if data/partition grows too fast.
- Shard by adding a component to the partition key to spread writes when necessary.
- Use appropriate buffering/batching to absorb peaks.
- Redesign queries to accept fan-out and merging if sharding is introduced.
- Measure load per partition/tenant/device and during peak hours, not just cluster-wide QPS.

Adding more nodes does not automatically fix every hot partition: if one logical partition receives too many operations, the key strategy itself can still be the bottleneck.

### 11.3. Overly Small Partitions

Splitting every second into a separate bucket for a device that writes only a few times a day can create enormous numbers of tiny partitions. That increases metadata overhead, the number of partitions scanned in long-range queries, and cursor management complexity.

The goal is **appropriate partition size and traffic**, not making partitions as small as possible.

## 12. TTL, Deletes, and Tombstones Affect Read Ordering

IoT devices may only need raw records kept for 30 days. Cassandra can support TTL:

~~~sql
INSERT INTO readings_by_device_hour (
    tenant_id, device_id, hour_bucket,
    observed_at, reading_id, temperature_c, battery_percent, severity
) VALUES (
    'factory-a', 'sensor-17', '2026-11-14T12',
    '2026-11-14T12:06:00Z',
    12345678-1234-4234-8234-1234567890ab,
    28.6, 82, 'NORMAL'
) USING TTL 2592000;
~~~

`2592000` seconds equals **30 days × 24 hours × 3600 seconds**. TTL expresses lifetime measured from write time as implemented by the engine; if the requirement is **30 days from when the device observed the reading**, you must check how policy applies to late-arriving data rather than blindly using the same TTL from ingest time.

Expired or deleted data can leave behind **tombstones** until compaction and safety conditions allow reclamation. When querying a time slice containing many expired rows, the system may have to read past many deletion markers to locate live rows.

Design considerations:

- If all data in a bucket shares a similar lifecycle, investigate compaction strategies suited to time-series data.
- Avoid large-scale random updates/deletes in partitions the application reads continuously, if bucket-based retention can be designed instead.
- Monitor tombstones, read latency, and compaction metrics over long-term retention operation.
- If the same reading appears across multiple secondary tables, TTL/deletion policies and cleanup mechanisms must cover every representation.

`LIMIT 20` only limits rows returned by the query; it **does not guarantee the storage engine avoids inspecting additional expired or non-matching data**.

## 13. Consistency, Duplicate Writes, and Chronological Data

### 13.1. Cassandra Accepts Upserts by Primary Key

An `INSERT` on an existing key typically carries *upsert* semantics, unlike a typical SQL unique constraint enforced by default.

Therefore:

- If two genuinely distinct records accidentally share the same `partition + clustering key`, one record can overwrite/update the other's values.
- If you want **idempotent ingest**, `reading_id` must remain stable across retries, and the application must preserve the same partition/clustering key values.
- If data can be modified, explicit versioning, timestamp, and conflict policies are required; you cannot rely solely on HTTP request arrival order to deduce the final version in every distributed scenario.

### 13.2. Read Consistency and Replicas

Having a deterministic clustering key does not guarantee every replica immediately contains the newest value. Read freshness also depends on consistency level, replication, topology, and cluster health.

For a monitoring dashboard, slight display lag may be acceptable. For device control actions or safety decisions, consistency requirements may differ. Choosing consistency is simultaneously a decision about **freshness, latency, and fault tolerance**, and must be tied to the product specification in use.

### 13.3. Do Not Mix Event Order with Commit Order

If a record observed at 12:01 arrives after a 12:05 record, clustering order by `observed_at` still places 12:05 first. That matches the requirement for "data ordered by device observation time."

But if an API needs "records **most recently received by the system**," design around `received_at` or create a separate table ordered by ingest time. **A clustering order choice reflects a specific definition of 'newest'**.

## 14. Practice: Verifying Order Within a Partition Yourself

This section uses `cqlsh` and a running test Cassandra cluster. The commands below illustrate the kinds of operations learners can run; use your own keyspace and environment.

### 14.1. Create a Test Keyspace

Example for a **single-node lab**; do not use this replication configuration in production:

~~~sql
CREATE KEYSPACE IF NOT EXISTS nosql_lab
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

USE nosql_lab;
~~~

Next, run `CREATE TABLE readings_by_device_hour ...` from Section 3.1 and the `INSERT` statements from Section 3.2.

### 14.2. Read the Partition in Declared Order

~~~sql
SELECT observed_at, reading_id, temperature_c
FROM readings_by_device_hour
WHERE tenant_id = 'factory-a'
  AND device_id = 'sensor-17'
  AND hour_bucket = '2026-11-14T12';
~~~

Observed output:

~~~text
12:05:23  85c1...  28.4
12:02:00  0a12...  28.1
12:02:00  9d20...  28.2
12:01:10  51a2...  27.9
~~~

Note the relationship between this order and `CLUSTERING ORDER BY (observed_at DESC, reading_id ASC)`. The `INSERT` statements were intentionally executed out of chronological order, yet reads still return rows in clustering order.

### 14.3. Change the Query, Not the Table

Try:

~~~sql
SELECT observed_at, reading_id, temperature_c
FROM readings_by_device_hour
WHERE tenant_id = 'factory-a'
  AND device_id = 'sensor-17'
  AND hour_bucket = '2026-11-14T12'
  AND observed_at >= '2026-11-14T12:02:00Z'
  AND observed_at < '2026-11-14T12:06:00Z'
LIMIT 2;
~~~

With the sample data, the two returned rows have timestamps 12:05:23 and 12:02:00 (reading ID 0a12…). Explain why `LIMIT 2` selects those exact two rows by key order rather than picking the first two `INSERT` statements.

### 14.4. Test a Query Violating the Partition Key

~~~sql
-- Used to understand query limitations:
SELECT *
FROM readings_by_device_hour
WHERE device_id = 'sensor-17';
~~~

This query **omits `tenant_id` and `hour_bucket`**; in standard Cassandra CQL, it does not match the partition key read path and may be rejected. Do not immediately add `ALLOW FILTERING` just to make the query run: go back to the business question and design another table if that query is genuinely needed.

### 14.5. A Test Adding Data with the Same Timestamp

Insert a fifth record at 12:02:00 with a different `reading_id`, then read again. Observe that `reading_id` determines position **within the same-timestamp group**. Changing `temperature_c` does not alter the order because it is not a clustering column.

## 15. Evaluating the Schema via Real Metrics

Query-driven design must be validated against real workloads; correct key theory alone does not guarantee meeting SLAs as data and traffic grow.

| Metric | Validation Question |
| --- | --- |
| **p50/p95/p99 latency** of Q1–Q5 | Do critical read paths meet their targets? |
| **Rows read / rows returned** | Is the query inspecting too many rows to return a few results? |
| **Partition size distribution** | Are p95/p99 partitions too large, or only a few anomalous devices? |
| **Hot partitions / hot keys** | Which device or tenant concentrates excessive writes/reads? |
| **Partitions per query** | How many buckets/shards must Q2 or Q4 read per call? |
| **Tombstones scanned** | Are TTLs/deletes slowing down queries despite small `LIMIT`? |
| **Read/write throughput** | How much do multiple read-model tables amplify writes and storage? |
| **Secondary table consistency lag** | For how long can Q1, Q3, and Q4 return divergent results? |
| **Compaction/repair/GC metrics** | Are partition sizes and churn causing operational pressure? |

### 15.1. Three Scenarios Worth Benchmarking

1. **Normal devices:** a few records/second, most requests are Q1 with `LIMIT 20`.
2. **Hot devices:** a very small group of devices emitting thousands of records/second; check for hot partitions and sharding needs.
3. **Long-retention data:** 30–90 days with TTL, delayed writes, multi-bucket queries; inspect tombstones, compaction, and pagination.

During benchmarking, generate keys following the **realistic access distribution**. Writing uniformly at random across millions of devices can miss the exact hotspots that production will encounter.

## 16. Common Mistakes

| Design or Assumption | Problem | Fix |
| --- | --- | --- |
| "One table storing all readings is enough for every query." | Queries with different keys require scanning, filtering, or fan-out | List important queries and add appropriate read models |
| `PRIMARY KEY ((tenant_id), device_id, observed_at)` for the whole tenant | A tenant partition can become gigantic and hot | Put device/time buckets into the partition key per workload |
| `PRIMARY KEY ((device_id), reading_id, observed_at)` to fetch newest data | Rows sort by reading ID without prioritizing time | Place `observed_at` first when Q1 reads chronologically |
| Using only timestamp as row identifier | Two events at the same timestamp share one primary key | Add reading ID or an appropriate tie-breaker component |
| Using arbitrary `ORDER BY` on a non-key column | Does not match clustering sort mechanics | Design table/keys around query order |
| Using `ALLOW FILTERING` for every filter | Risks scanning huge volumes of data | Build query-specific tables or use appropriate indexes/analytics |
| Reading only the current hour bucket for "20 newest" | Loses results when the current hour has few rows | Walk backward through time buckets and merge results |
| Using `LIMIT 20` per shard and concatenating lists | Final output may not be the true global top 20 | Merge by timestamp and tie-breaker |
| Treating multiple denormalized tables as an implicit transaction | Out-of-sync states can occur | Design retries, synchronization, consistency, and data checks |
| Choosing tiny buckets without checking read paths | Increases fan-out, metadata, and pagination cost | Balance partition size against partitions per query |

## 17. Design Exercises

### Exercise 1 — Changing Query Patterns

Initially the system needed Q1: "20 newest records per device." Later, product adds a requirement:

> "Over the last 24 hours, list the 100 readings with temperature above 40°C across all devices of tenant factory-a, newest first."

Tasks:

1. Explain why `readings_by_device_hour` lacks a good direct access path for the new requirement.
2. Propose a read-model table keyed by tenant, time, and alert classification.
3. Specify the partition key, clustering columns, bucketing scheme, and how to handle very large tenants.
4. Define the write path that keeps the secondary table updated when events arrive or are corrected.

### Exercise 2 — Tuning Buckets to Load

Device A writes 1 record/minute, while device B writes 2,000 records/second, each row having 500 logical bytes.

Calculate the number of records and logical bytes in a **1-hour bucket** for each device. From there, explain why a single bucket width for all devices may be ineffective. State when to move to smaller buckets or add sharding, and the impact on Q1/Q2.

### Exercise 3 — Choosing Clustering Order

An application requires:

- Viewing a device's data by `reading_type`, newest first.
- Viewing a device's data across **all types**, newest first.

Compare two keys:

~~~sql
PRIMARY KEY ((tenant_id, device_id, hour_bucket),
             reading_type, observed_at, reading_id)

PRIMARY KEY ((tenant_id, device_id, hour_bucket),
             observed_at, reading_id)
~~~

Which key favors which requirement? If both requirements are critical and frequent, should you create two tables or another indexing mechanism? Explain the additional write and storage costs.

### Exercise 4 — Ordering with Late-Arriving Data

A device sends:

~~~text
receivedAt=12:08, observedAt=12:05, readingId=R1
receivedAt=12:06, observedAt=12:06, readingId=R2
receivedAt=12:09, observedAt=12:04, readingId=R3
~~~

If the clustering order is `observed_at DESC`, state the Q1 order of R2, R1, and R3. If product changes the requirement to "events most recently received by the server," how must the access path be changed or supplemented?

## Conclusion

Query-driven wide-column design starts by determining the **right partition to read** and the **right clustering order inside the partition**:

- The **partition key** answers "which group of data must be located?" and governs most of the data and load distribution strategy.
- **Clustering columns** answer "within that group, which row comes first, and what range can be read efficiently?"
- **Clustering order** allows `LIMIT`, newest-first queries, and range queries to operate over pre-arranged structure, though only within a partition's scope.
- **Bucketing** bounds partition size over time in exchange for handling queries across multiple buckets.
- **Query-driven tables** let you serve Q1–Q5 with well-matched keys, while requiring plans for synchronizing duplicated data, controlling storage footprint, and managing consistency.

A good schema is not simply about "storing the right data"; it must also **return the right data in the order the application needs, with stable read/write costs as data volume and access load grow**.
