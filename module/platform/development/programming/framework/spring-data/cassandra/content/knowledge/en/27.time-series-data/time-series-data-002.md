# Choosing `timestamp` and `timeuuid` Based on Read Order Guarantees

An application storing time-ordered data often has to answer the question **“which data came first, and which came later?”**. For example, a device dashboard wants to display the 100 most recent measurements; an order history wants to sort by **the time the event actually occurred**; a logging system wants to let users view records in **the order they were received**. These three requirements sound similar, yet they can lead to **two different clustering key types** in Apache Cassandra: `timestamp` and `timeuuid`.

With **Spring Data Cassandra**, both types can be accessed through entity mapping, `CassandraRepository`, `CassandraTemplate`, or CQL sent via `CqlTemplate`/Java driver. Choosing the column type is only part of the picture: read ordering depends on **the partition key, clustering columns, CLUSTERING ORDER BY, time source, tie-breaker, and pagination strategy**.

**Core takeaway:** `timestamp` sorts by **a point in time you supply**; `timeuuid` identifies and sorts by **the time component inside a version 1 UUID**. **Neither proves absolute business order across multiple writers by itself**. If your system requires “event #102 must strictly follow event #101 regardless of clock skew”, you need a **sequence/version from an authoritative ordering source**, not just a different column type.

This lesson is in the **Time-Series Data** chapter of the **SPRING_DATA_CASSANDRA** module, focusing on accessing Apache Cassandra with Spring Data using entity mapping, repositories, `CassandraTemplate`, and CQL queries, while applying query-driven table design, partition keys, consistency, paging, and performance control. Examples reference Apache Cassandra CQL, **Java driver 4.19**, **Spring Data Cassandra 4.5.x**, and Java 17+; verify compatibility with your actual stack before deployment.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **event time**, **ingest/receive time**, **Cassandra write timestamp**, and **timeuuid creation time**.
2. Explain the CQL types **`timestamp` (milliseconds since Unix epoch)** and **`timeuuid` (UUID v1, 128-bit containing 100 ns tick timestamps)**.
3. Choose the right clustering key for the question: “read by event occurrence time” vs. “read by ingest time”.
4. Identify the **overwrite risk when using `timestamp` as the sole clustering key** and how to add an `event_id` tie-breaker.
5. Use `CLUSTERING ORDER BY (... DESC)` to fetch the latest data **within a partition** without sorting a wide dataset.
6. Generate a `timeuuid` with CQL `now()` or Java driver `Uuids.timeBased()`; never put a UUID v4 in a `timeuuid` column.
7. Query `timeuuid` ranges using `min_timeuuid`/`max_timeuuid` or driver `Uuids.startOf`/`endOf`.
8. Understand that **100 ns representation resolution in UUID v1 does not mean 100 ns clock accuracy**, and does not guarantee global system-wide ordering.
9. Design **time buckets** for partitions, half-open `[start, end)` queries, pagination, and multi-bucket reads.
10. Map both data types in Spring Data Cassandra using `Instant`, `UUID`, and composite primary keys.
11. Recognize when a **monotonically increasing sequence, single writer, or CAS/LWT** is mandatory to protect business ordering.
12. Write integration tests verifying ordering, same-millisecond events, range filtering, and pagination stability.

## 2. Before Choosing a CQL Type: What Does “Order” Mean?

Let us clarify three timestamps associated with an event:

| Name | Scenario | Question It Answers |
|---|---|---|
| **Event time** (`event_at`) | Sensor measures temperature at 09:00:01.123 UTC | When was the event **actually recorded at the source**? |
| **Ingest time** (`received_at`) | Server receives the message at 09:00:07 UTC | When did the system **receive** the event? |
| **Persistence/write time** | Cassandra processes the mutation | With which clock and write timestamp was the mutation **written**? |

Consider a network outage lasting 10 minutes:

```text
09:00:00  Sensor generates event A
09:00:01  Sensor generates event B
09:10:00  Gateway resends event B
09:10:02  Gateway resends event A
09:10:03  Cassandra receives the mutations
```

If sorting by **event time**, we want `A, B`.

If sorting by **ingest time**, we may see `B, A`.

If sorting by **request arrival order at the coordinator**, even ingest time/`timeuuid` does not automatically give a system-wide order when requests flow through **multiple JVMs, coordinators, and clocks**.

### 2.1. Ordering Guarantees Come in Multiple Levels

| Read Requirement | Desired Guarantee Level | Starting Choice |
|---|---|---|
| Dashboard: events **by measurement time** | Ordered by source-supplied timestamp | `event_at timestamp` + `event_id` tie-breaker |
| Feed: events **by API ingest time** | Ordered by key generation time at ingest | `ingest_id timeuuid` (UUID v1) |
| Receiving multiple events in the same 1 ms | Must not overwrite/lose events | `timestamp + event_id` or independently generated `timeuuid` |
| Fetching data by time range | Time-based clustering range within a partition | Either, with different bound syntax |
| Same event retried multiple times | One logical event appears only once | **Stable event ID/idempotency key**, do not generate a new ID on retry |
| “102 must follow 101” regardless of clock | **Strict business order** | `sequence bigint` allocated by a single ordering source/CAS |
| Aggregating multiple devices by time | **Global** ordering after reading multiple partitions | Application/read-model merge; not just Cassandra `ORDER BY` |

Do not pick `timeuuid` just because it has “time” in its name, or `timestamp` just because it is easy to display. Write the **most important query** first, then pick the primary key.

### 2.2. Three Different Kinds of Timestamps

**Special note:**

- CQL `timestamp` column: a point-in-time value stored as **milliseconds** since the Unix epoch.
- Time component of `timeuuid`: UUID v1 uses **100-nanosecond ticks** since the Gregorian epoch **1582-10-15**, combined with a clock sequence/node identifier.
- Cassandra **write timestamp** (used for LWW resolution): mutation metadata measured in **microseconds** since the Unix epoch, retrievable via `WRITETIME(column)` for regular columns.

They do not automatically synchronize or replace one another. A row having `event_at` in 2025, a `timeuuid` generated in 2026 during backfill, and `WRITETIME(payload)` from the 2026 import—all three can be valid at once.

## 3. The `timestamp` Type: Explicit Points in Time

### 3.1. Data Representation and Resolution

Cassandra stores `timestamp` as a signed 64-bit integer representing **milliseconds since 1970-01-01T00:00:00Z**.

```sql
SELECT *
FROM system.local;
```

The `SELECT` above is just a basic CQL example; when creating a table with a `timestamp` column, you can pass literals with an explicit timezone:

```sql
CREATE TABLE IF NOT EXISTS sdc_time_lab.timestamp_demo (
    id uuid PRIMARY KEY,
    occurred_at timestamp
);

INSERT INTO sdc_time_lab.timestamp_demo (id, occurred_at)
VALUES (
    11111111-1111-4111-8111-111111111111,
    '2026-11-25T09:00:00.123Z'
);
```

`09:00:00.123Z` is stored as a **UTC instant**, not the raw input timezone string. When displaying it, cqlsh/clients may apply a different timezone; format/represent UTC explicitly to avoid confusion.

**Do not confuse** `timestamp` with CQL `time`: the `time` type represents time-of-day at nanosecond resolution **without a date**, making it unsuitable for ordering logs spanning multiple days.

### 3.2. Mapping Java `Instant` to CQL `timestamp`

The Java driver/Spring Data typically maps:

```java
Instant eventAt = Instant.parse("2026-11-25T09:00:00.123Z");
```

to CQL `timestamp`.

If upstream supplies an `Instant` with nanoseconds, a Cassandra `timestamp` column **does not preserve nanosecond precision**. For example, `...123456789Z` loses its sub-millisecond digits after a round-trip through a CQL `timestamp` column. Write equality assertions at **millisecond** resolution rather than asserting full nanoseconds.

### 3.3. `timestamp` Is Not a Unique Key by Itself

If a schema only has:

```sql
CREATE TABLE sdc_time_lab.bad_samples (
    device_id uuid,
    day_bucket date,
    event_at timestamp,
    value double,
    PRIMARY KEY ((device_id, day_bucket), event_at)
);
```

then two events with the same `device_id`, `day_bucket`, and `event_at` **have the same primary key**. The later mutation will **overwrite or reconcile the same row** rather than creating a new row.

```text
Event A: event_at=09:00:00.123, value=20.0
Event B: event_at=09:00:00.123, value=21.0
Same partition + same clustering key -> same logical row
```

**This is the most common design bug when picking `timestamp` as a clustering key for high-frequency workloads.** Never assume “sensors only send 10 events per second, so they will never collide within a millisecond” when retries, multiple sources, batch imports, or clock rounding exist.

### 3.4. The Fix: `timestamp` + Tie-Breaker

Add a clustering column `event_id uuid`:

```sql
PRIMARY KEY ((device_id, day_bucket), event_at, event_id)
```

Two events in the same millisecond with different `event_id` values become **two distinct rows**. Sorting orders by time down to the millisecond, then uses the UUID value for **deterministic ordering when timestamps collide**.

**Do not interpret a UUID v4 tie-breaker as “which event happened first”.** UUID v4 distinguishes events, but byte/UUID ordering between two same-timestamp events does not represent actual physical order.

## 4. The `timeuuid` Type: UUID v1 with an Embedded Time Component

### 4.1. `timeuuid` Is Not Just a Simple Timestamp

CQL `timeuuid` only accepts **UUID version 1** (time-based UUID). This UUID is 128 bits long, containing a timestamp field measured in **100-nanosecond ticks** since 1582-10-15; the remaining bits include a clock sequence and node identifier.

Comparison:

| CQL Type | Logical Size | Contains Time? | Contains Disambiguating Component? |
|---|---:|---|---|
| `timestamp` | 8 bytes | Yes, Unix epoch milliseconds | **No** |
| `uuid` | 16 bytes | No timestamp guarantee; may be UUID v4 | Has identifier, but no reliable time order |
| `timeuuid` | 16 bytes | Yes, UUID v1 timestamp | Has clock sequence/node identifier |

Cassandra has a dedicated comparator for `timeuuid` that sorts by the time component first before comparing the remaining bits. This makes `timeuuid` useful as a **clustering key for feeds and event logs**.

### 4.2. CQL `now()` Generates a `timeuuid`

```sql
CREATE TABLE IF NOT EXISTS sdc_time_lab.feed_by_source_day (
    source_id uuid,
    ingest_day date,
    ingest_id timeuuid,
    payload text,
    event_at timestamp,
    PRIMARY KEY ((source_id, ingest_day), ingest_id)
) WITH CLUSTERING ORDER BY (ingest_id DESC);
```

When writing:

```sql
INSERT INTO sdc_time_lab.feed_by_source_day
(source_id, ingest_day, ingest_id, payload, event_at)
VALUES (
    22222222-2222-4222-8222-222222222222,
    '2026-11-25',
    now(),
    'Received sample',
    '2026-11-25T08:55:00Z'
);
```

**Lab note:** `now()` generates a timeuuid based on **the executing coordinator's clock**, whereas `ingest_day = '2026-11-25'` is entered manually. When running on a different day, update `ingest_day` to match the actual date so the time key and bucket do not diverge. Production code should generate both the key and the bucket from a consistent time source strategy.

`now()` is useful during INSERT. **Never** use `WHERE ingest_id = now()` to look up a newly inserted row: every call to `now()` generates a brand-new UUID that will not match any previously inserted value.

### 4.3. `timeuuid` Gives Ingest Order, Not Event Order

Suppose an event was measured at 08:00 but received at 09:00. If `now()` is called at ingest time:

```text
event_at  = 08:00 (provided by sensor)
ingest_id = UUID v1 with 09:00 timestamp
```

When querying by `ingest_id DESC`, the row is ordered as **an event received at 09:00**, not as an event that occurred at 08:00.

If you want to sort by **source-provided event time**, choose `event_at timestamp` as the primary clustering key with a tie-breaker, or use another design with authoritative ordering. Never relabel `ingest_id` as `event_id` and implicitly treat it as event time.

### 4.4. `timeuuid` Does Not Guarantee Cluster-Wide Absolute Order

Even though UUID v1 uses 100 ns ticks:

- **Representation resolution** does not mean machine clocks are accurate to 100 ns.
- Each JVM/coordinator has its own clock, which can skew or be adjusted by NTP/VM hypervisors.
- Concurrent writers do not share a global sequence.
- Retrying an event while generating a **new timeuuid** creates **a new row** if the ID is a clustering key.
- The same event can be processed by a different coordinator at a different time.
- When timestamps are rounded or equal, the clock sequence/node bits give deterministic order, **not business order**.

Therefore, **`timeuuid` is a convenient sorting key by creation time**, not a “globally monotonically increasing event sequence”.

### 4.5. Do Not Use `UUID.randomUUID` for `timeuuid`

In Java:

```java
UUID randomId = UUID.randomUUID(); // UUID v4
```

UUID v4 fits a CQL `uuid` column, **not** a `timeuuid` column. A prepared INSERT passing a UUID v4 into a `timeuuid` column will be rejected by the server because the type only allows UUID v1.

Instead, use:

```java
import com.datastax.oss.driver.api.core.uuid.Uuids;
import java.util.UUID;

UUID ingestId = Uuids.timeBased(); // UUID v1
```

Driver `Uuids.timeBased()` generates a UUID v1 using the **JVM's time at creation**. CQL `now()` generates it on the **coordinator**. Both fit their respective system recording times, but **they should not be mixed without evaluating clock policies and ordering**.

## 5. Aligning Clustering Columns with Queries

### 5.1. Cassandra Does Not Support Arbitrary `ORDER BY` Like Traditional SQL

Cassandra only supports `ORDER BY` within queries aligned with the **partition key** and **clustering order**. Results are returned by default in the defined clustering order; you may request a **valid** complete reversal of that clustering order.

A query like:

```sql
SELECT *
FROM sdc_time_lab.feed_by_source_day
ORDER BY ingest_id DESC;
```

does not automatically become a “system-wide top feed”: without a partition key predicate, it will be rejected or require an inappropriate scan. **You must restrict the partition**.

### 5.2. `DESC` Fetches Newest First

In `feed_by_source_day`:

```sql
PRIMARY KEY ((source_id, ingest_day), ingest_id)
WITH CLUSTERING ORDER BY (ingest_id DESC)
```

Querying the exact partition:

```sql
SELECT ingest_id, payload, event_at
FROM sdc_time_lab.feed_by_source_day
WHERE source_id = 22222222-2222-4222-8222-222222222222
  AND ingest_day = '2026-11-25'
LIMIT 20;
```

Returns up to 20 rows in **descending timeuuid order** within that bucket. No `ALLOW FILTERING` needed.

### 5.3. Mixed Ordering Across Multiple Clustering Columns

With `timestamp` and `uuid`:

```sql
WITH CLUSTERING ORDER BY (event_at DESC, event_id ASC)
```

rows are ordered:

1. **Newest `event_at` first**.
2. If two `event_at` values match to the millisecond, `event_id` is ordered by the `uuid` comparator **ascending** to maintain deterministic results.

You cannot request an arbitrary ordering combination that differs from the declared clustering order. Cassandra generally permits **the declared order or its complete reverse**, not reversing a single arbitrary clustering column.

### 5.4. Not a Global Sort Across Multiple Partitions

When reading buckets for Nov 24 and Nov 25, or two different devices, `ORDER BY event_at DESC` inside each query **does not globally sort** all rows across both partitions.

To display a unified timeline, you must:
- Query the relevant partitions/buckets.
- **Merge** the sorted streams at the application layer with a consistent tie-breaker.
- Or build a **shared timeline read model** if the access pattern requires it.
- Enforce bounds on partition count, row count, concurrency, and deadlines.

Do not use `ALLOW FILTERING` just to “get a cluster-wide ORDER BY”.

## 6. Design A: Event-Time Data Using `timestamp` + `UUID`

This is the starting choice for telemetry or events carrying timestamps supplied by **the data source**.

### 6.1. Lab Keyspace

```sql
CREATE KEYSPACE IF NOT EXISTS sdc_time_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};
```

Note: example tables in Sections 3 and 4 assume this keyspace already exists. When running sequentially in `cqlsh`, **run `CREATE KEYSPACE` before** the `CREATE TABLE` statements.

`SimpleStrategy` and replication factor 1 are only for a single-node lab; multi-datacenter production requires `NetworkTopologyStrategy` and appropriate RF/consistency.

### 6.2. Schema with Primary `timestamp` and Disambiguating `UUID`

```sql
CREATE TABLE IF NOT EXISTS sdc_time_lab.measurements_by_device_day (
    device_id uuid,
    bucket_day date,
    event_at timestamp,
    event_id uuid,
    temperature_c double,
    received_at timestamp,
    PRIMARY KEY (
        (device_id, bucket_day),
        event_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_at DESC,
    event_id ASC
);
```

Design choices:

- `device_id + bucket_day` forms the **composite partition key**, bounding partition size per day.
- `event_at` is the **primary clustering key**, representing event time.
- `event_id` distinguishes same-millisecond events as a deterministic tie-breaker.
- `received_at` retains the ingest timestamp for latency analysis, **without dictating read order**.
- `temperature_c` is a regular column.
- `bucket_day` uses the **UTC date of `event_at`**. When event time comes from the source, late arrivals still land in the day bucket when they occurred.

### 6.3. Seeding Same-Millisecond Data

```sql
INSERT INTO sdc_time_lab.measurements_by_device_day
(device_id, bucket_day, event_at, event_id,
 temperature_c, received_at)
VALUES (
    33333333-3333-4333-8333-333333333333,
    '2026-11-25',
    '2026-11-25T09:00:00.123Z',
    aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa,
    24.5,
    '2026-11-25T09:00:05Z'
);

INSERT INTO sdc_time_lab.measurements_by_device_day
(device_id, bucket_day, event_at, event_id,
 temperature_c, received_at)
VALUES (
    33333333-3333-4333-8333-333333333333,
    '2026-11-25',
    '2026-11-25T09:00:00.123Z',
    bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb,
    24.6,
    '2026-11-25T09:00:06Z'
);

INSERT INTO sdc_time_lab.measurements_by_device_day
(device_id, bucket_day, event_at, event_id,
 temperature_c, received_at)
VALUES (
    33333333-3333-4333-8333-333333333333,
    '2026-11-25',
    '2026-11-25T09:00:01.100Z',
    cccccccc-cccc-4ccc-8ccc-cccccccccccc,
    24.7,
    '2026-11-25T09:00:07Z'
);
```

Expected result is **3 rows**, where two rows share timestamp `09:00:00.123Z` with distinct `event_id` values. If the schema only had `event_at` as a clustering key, those two events would share the same key and **would no longer stay two separate rows**.

### 6.4. Querying Latest Rows in One Bucket

```sql
SELECT event_at, event_id, temperature_c, received_at
FROM sdc_time_lab.measurements_by_device_day
WHERE device_id = 33333333-3333-4333-8333-333333333333
  AND bucket_day = '2026-11-25'
LIMIT 50;
```

Because of `CLUSTERING ORDER BY (event_at DESC, event_id ASC)`, row `09:00:01.100Z` appears before the two `09:00:00.123Z` rows. Within the same-millisecond group, `event_id` decides a deterministic order, though **it cannot tell which event occurred first** if the sensor provides no separate sequence.

### 6.5. Half-Open Range Query `[start, end)`

```sql
SELECT event_at, event_id, temperature_c
FROM sdc_time_lab.measurements_by_device_day
WHERE device_id = 33333333-3333-4333-8333-333333333333
  AND bucket_day = '2026-11-25'
  AND event_at >= '2026-11-25T09:00:00.000Z'
  AND event_at <  '2026-11-25T09:01:00.000Z'
LIMIT 100;
```

The **`[start, end)`** interval has two benefits:

- Avoids double-counting events lying exactly on the `end` boundary when stitching consecutive windows.
- Simplifies day/bucket transitions and keeps rules unambiguous.

**Note:** for `event_at` of type `timestamp`, bounds must be aligned to CQL's **millisecond resolution**. If the source uses nanoseconds, define truncation/rounding rules before writing and querying.

### 6.6. Late Events and Backfill

An event that actually occurred on Nov 24 but is ingested by the gateway on Nov 25:

```text
event_at     = 2026-11-24T23:59:55Z
received_at  = 2026-11-25T00:10:00Z
bucket_day   = 2026-11-24
```

If the requirement is an **event-time timeline**, the bucket is derived from **`event_at`**, not write time. You must accept that older data can be inserted into an **earlier position** of the timeline after a client has already fetched the first page.

**There is no frozen snapshot simply because a query uses `ORDER BY`.** When late events occur, clients must define watermarks, allowed lateness, or refresh/merge behavior.

## 7. Design B: Feed by Key Creation Time Using `timeuuid`

### 7.1. `timeuuid` Schema

```sql
CREATE TABLE IF NOT EXISTS sdc_time_lab.feed_by_source_day (
    source_id uuid,
    ingest_day date,
    ingest_id timeuuid,
    event_at timestamp,
    payload text,
    PRIMARY KEY (
        (source_id, ingest_day),
        ingest_id
    )
) WITH CLUSTERING ORDER BY (ingest_id DESC);
```

In this design, `ingest_id` serves as **both the row identifier and the read time axis**. Each event receives a new timeuuid upon ingest.

### 7.2. CQL Write Using `now()`

```sql
INSERT INTO sdc_time_lab.feed_by_source_day
(source_id, ingest_day, ingest_id, event_at, payload)
VALUES (
    22222222-2222-4222-8222-222222222222,
    '2026-11-25',
    now(),
    '2026-11-24T23:59:55Z',
    'Late event received today'
);
```

When running on a different UTC date, change `ingest_day` to match the time `now()` runs. In real applications, it is better to **generate the timeuuid in the application first and compute `ingest_day` from that exact UUID**, avoiding bucket mismatches at midnight boundaries (see Section 9).

To insert another row:

```sql
INSERT INTO sdc_time_lab.feed_by_source_day
(source_id, ingest_day, ingest_id, event_at, payload)
VALUES (
    22222222-2222-4222-8222-222222222222,
    '2026-11-25',
    now(),
    '2026-11-25T09:05:00Z',
    'Another event'
);
```

### 7.3. Reading the Latest `timeuuid` Rows

```sql
SELECT ingest_id, event_at, payload
FROM sdc_time_lab.feed_by_source_day
WHERE source_id = 22222222-2222-4222-8222-222222222222
  AND ingest_day = '2026-11-25'
LIMIT 20;
```

Rows are ordered by **`ingest_id DESC`** within the partition. If you run the example days after Nov 25, 2026, the timeuuid carries the actual execution timestamp while residing in the manually specified bucket; that is a **lab example mismatch**, not Cassandra automatically fixing partition keys.

### 7.4. Extracting the Embedded Time from `timeuuid`

CQL provides conversion functions:

```sql
SELECT ingest_id,
       to_timestamp(ingest_id) AS uuid_time,
       to_unix_timestamp(ingest_id) AS uuid_unix_ms,
       event_at,
       payload
FROM sdc_time_lab.feed_by_source_day
WHERE source_id = 22222222-2222-4222-8222-222222222222
  AND ingest_day = '2026-11-25'
LIMIT 20;
```

`to_timestamp(ingest_id)` returns the timestamp **at millisecond precision**, and `to_unix_timestamp(ingest_id)` returns Unix epoch **milliseconds**. **Sub-millisecond ticks inside UUID v1 are lost upon conversion** to CQL `timestamp`; never assume two timeuuids with the same `to_timestamp` are the same UUID.

### 7.5. Generating `timeuuid` in the JVM Instead of the Coordinator

In a Java service:

```java
import com.datastax.oss.driver.api.core.uuid.Uuids;
import java.util.UUID;

UUID ingestId = Uuids.timeBased();
```

Advantage: you have the UUID **before sending the INSERT**, making it easy to persist as an idempotency key, log correlation ID, and compute the bucket. Trade-off: the time component uses the **client-side clock**, not the coordinator clock. Across multiple JVMs with clock skew, feed order may not reflect “which request reached Cassandra first”.

`Uuids.timeBased()` also does not accept arbitrary event times; it generates a timeuuid **at the moment it is called**. For historical events, keep a separate `event_at timestamp` column if you need to measure event–ingest lag.

## 8. Range Queries for `timeuuid`: `min_timeuuid` and `max_timeuuid`

### 8.1. Why Not `WHERE timeuuid = dateString`?

A `timeuuid` is a **full UUID**, not a timestamp string:

```sql
-- Do not use an equality expression like this to search a range:
SELECT *
FROM sdc_time_lab.feed_by_source_day
WHERE ingest_id = '2026-11-25T09:00:00Z';
```

To filter ranges by the timestamp embedded in UUID v1, Cassandra provides functions that generate **synthetic boundary UUIDs**:

- `min_timeuuid(t)`: the smallest sentinel timeuuid at millisecond `t` under Cassandra's comparator.
- `max_timeuuid(t)`: the largest sentinel timeuuid at millisecond `t`.
- Older CQL documentation sometimes writes `minTimeuuid`/`maxTimeuuid` in camelCase; examples here use **snake_case per current CQL documentation**.

**Important:** these UUIDs are **only for query bounds**, not real UUID v1 values to INSERT. They do not follow valid unique timeuuid generation.

### 8.2. Half-Open Interval `[start, end)`

Suppose you want events with time components **from 08:00 up to before 09:00 UTC**:

```sql
SELECT ingest_id, payload
FROM sdc_time_lab.feed_by_source_day
WHERE source_id = 22222222-2222-4222-8222-222222222222
  AND ingest_day = '2026-11-25'
  AND ingest_id >= min_timeuuid('2026-11-25 08:00:00+0000')
  AND ingest_id <  min_timeuuid('2026-11-25 09:00:00+0000')
LIMIT 100;
```

For normal v1 timeuuids, using **`>= min_timeuuid(start)`** and **`< min_timeuuid(end)`** expresses the interval **`[start, end)`** at the millisecond resolution of the arguments. UUIDs generated within the `start` millisecond are included.

### 8.3. Open Interval `(start, end)`

If you want to **exclude all UUIDs generated right in the `start` and `end` milliseconds**, use:

```sql
SELECT ingest_id, payload
FROM sdc_time_lab.feed_by_source_day
WHERE source_id = 22222222-2222-4222-8222-222222222222
  AND ingest_day = '2026-11-25'
  AND ingest_id > max_timeuuid('2026-11-25 08:00:00+0000')
  AND ingest_id < min_timeuuid('2026-11-25 09:00:00+0000');
```

Comparison:

| Requirement | Expression for `timeuuid` |
|---|---|
| Start **including** all UUIDs in ms `start` | `ingest_id >= min_timeuuid(start)` |
| Start **strictly after** ms `start` | `ingest_id > max_timeuuid(start)` |
| End **strictly before** ms `end` | `ingest_id < min_timeuuid(end)` |
| End **including** all UUIDs in ms `end` | `ingest_id <= max_timeuuid(end)` |

**Do not** use `>= max_timeuuid(start)` thinking it includes UUIDs at timestamp `start`: the `max` sentinel sorts **after** real timeuuids in that millisecond.

### 8.4. Never Use Fake `timeuuid` Values as Write Keys

Do **not** do the following:

```sql
-- Anti-pattern illustration only, DO NOT INSERT:
-- ingest_id = min_timeuuid('2026-11-25 09:00:00+0000')
```

These functions return synthetic UUIDs for comparisons, do not guarantee uniqueness, and may not be properly generated UUID v1 values. Assigning multiple events to the same boundary will cause key collisions and data loss.

## 9. Java Driver `Uuids.timeBased()`, `startOf()`, `endOf()`

UUID v1 utilities live in `com.datastax.oss.driver.api.core.uuid.Uuids` in Java driver 4.19.

### 9.1. Generating Properly Typed IDs

```java
import com.datastax.oss.driver.api.core.uuid.Uuids;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

public class IngestKeyFactory {

    public record IngestKey(
        UUID ingestId,
        LocalDate ingestDay,
        Instant derivedIngestAt
    ) {}

    public IngestKey newKey() {
        UUID id = Uuids.timeBased();

        // unixTimestamp(UUID) -> epoch MILLISECONDS, unlike UUID.timestamp()
        long unixMillis = Uuids.unixTimestamp(id);
        Instant derived = Instant.ofEpochMilli(unixMillis);

        return new IngestKey(
            id,
            LocalDate.ofInstant(derived, ZoneOffset.UTC),
            derived
        );
    }
}
```

This derives `ingestDay` from **the timeuuid itself** rather than calling `LocalDate.now()` separately and generating a UUID on a different date. Consistency **between bucket and key** is much better, even though the JVM clock can still skew against real wall time.

**Technical note:** Java's `UUID.timestamp()` returns 100 ns ticks since **1582**, not Unix milliseconds. Always use `Uuids.unixTimestamp(uuid)` when you need epoch milliseconds.

### 9.2. `Uuids.startOf`/`endOf` Are Query Sentinels

```java
import com.datastax.oss.driver.api.core.uuid.Uuids;
import java.time.Instant;
import java.util.UUID;

Instant start = Instant.parse("2026-11-25T08:00:00Z");
Instant end = Instant.parse("2026-11-25T09:00:00Z");

UUID inclusiveStart = Uuids.startOf(start.toEpochMilli());
UUID exclusiveEnd = Uuids.startOf(end.toEpochMilli());

UUID inclusiveEnd = Uuids.endOf(end.toEpochMilli());
```

- `startOf(unixMillis)` creates the smallest boundary UUID at that millisecond.
- `endOf(unixMillis)` creates the largest boundary UUID at that millisecond.
- **Never INSERT these sentinel UUIDs.**
- Never pass `uuid.timestamp()` directly into `startOf` because the epoch and unit differ.
- `startOf`/`endOf` use **Cassandra's timeuuid comparator**; Java's `UUID.compareTo` **does not share the same ordering**. Never sort on the client with Java's default comparator and expect it to match Cassandra timeuuid order.

### 9.3. Prepared CQL for Range Reads

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.uuid.Uuids;

public class FeedRangeDao {

    private final CqlSession session;
    private final PreparedStatement readWindow;

    public FeedRangeDao(CqlSession session) {
        this.session = session;
        this.readWindow = session.prepare("""
            SELECT ingest_id, event_at, payload
            FROM sdc_time_lab.feed_by_source_day
            WHERE source_id = ?
              AND ingest_day = ?
              AND ingest_id >= ?
              AND ingest_id < ?
            LIMIT ?
            """);
    }

    public ResultSet read(
        UUID sourceId, LocalDate day,
        Instant start, Instant end, int limit
    ) {
        if (!start.isBefore(end) || limit < 1 || limit > 500) {
            throw new IllegalArgumentException("Invalid range or limit");
        }

        UUID startBound = Uuids.startOf(start.toEpochMilli());
        UUID endBound = Uuids.startOf(end.toEpochMilli());

        BoundStatement stmt = readWindow.bind(
            sourceId, day, startBound, endBound, limit
        ).setPageSize(50);

        return session.execute(stmt);
    }
}
```

**Notable limitations:**

- `Instant.toEpochMilli()` truncates to milliseconds; this code uses **millisecond boundaries**. If a caller passes `start = ...123456Z`, semantics are no longer exact to micro/nanoseconds. Validate that `start/end` are normalized to milliseconds.
- Ranges on `ingest_id` are only useful if **the bucket date matches the embedded timestamp**. If backfill data uses current IDs for historical events, event-time queries must use a separate timestamp table.
- `setPageSize(50)` is the target page size, not `LIMIT 50`; here `LIMIT ?` is bound separately.
- `ResultSet` may fetch additional pages; production code must control total rows and processing time.

### 9.4. Inserting UUID v1 with `PreparedStatement`

```java
PreparedStatement insert = session.prepare("""
    INSERT INTO sdc_time_lab.feed_by_source_day
    (source_id, ingest_day, ingest_id, event_at, payload)
    VALUES (?, ?, ?, ?, ?)
    """);

IngestKeyFactory.IngestKey key = new IngestKeyFactory().newKey();

session.execute(insert.bind(
    sourceId,
    key.ingestDay(),
    key.ingestId(),
    eventAt,
    payload
));
```

This example combines with `FeedRangeDao` and `IngestKeyFactory` in an actual service. `sourceId`, `eventAt`, and `payload` must be validated/initialized from the request. When retrying **the same logical event**, preserve `ingestId` if the contract is one row per event—do not unconditionally call `newKey()` on every retry.

## 10. Spring Data Cassandra Mapping for `timestamp`

### 10.1. Composite Primary Key by Event Time

`MeasurementKey.java`:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class MeasurementKey implements Serializable {

    @PrimaryKeyColumn(
        name = "device_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID deviceId;

    @PrimaryKeyColumn(
        name = "bucket_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private LocalDate bucketDay;

    @PrimaryKeyColumn(
        name = "event_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant eventAt;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING
    )
    private UUID eventId;

    public MeasurementKey() {}

    public MeasurementKey(
        UUID deviceId, LocalDate bucketDay,
        Instant eventAt, UUID eventId
    ) {
        this.deviceId = deviceId;
        this.bucketDay = bucketDay;
        this.eventAt = eventAt;
        this.eventId = eventId;
    }

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID value) { deviceId = value; }

    public LocalDate getBucketDay() { return bucketDay; }
    public void setBucketDay(LocalDate value) { bucketDay = value; }

    public Instant getEventAt() { return eventAt; }
    public void setEventAt(Instant value) { eventAt = value; }

    public UUID getEventId() { return eventId; }
    public void setEventId(UUID value) { eventId = value; }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof MeasurementKey other)) return false;
        return Objects.equals(deviceId, other.deviceId)
            && Objects.equals(bucketDay, other.bucketDay)
            && Objects.equals(eventAt, other.eventAt)
            && Objects.equals(eventId, other.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(deviceId, bucketDay, eventAt, eventId);
    }
}
```

The `ordering = Ordering.DESCENDING` and `Ordering.ASCENDING` annotations reflect the clustering order defined in the schema. **Do not set ordering expecting it to alter an existing production schema**: the CQL schema and entity mapping must match, as Cassandra table migrations cannot simply alter primary keys in place.

### 10.2. Entity Mapped to the Right Table

```java
import java.time.Instant;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("measurements_by_device_day")
public class Measurement {

    @PrimaryKey
    private MeasurementKey key;

    @Column("temperature_c")
    private Double temperatureC;

    @Column("received_at")
    private Instant receivedAt;

    public Measurement() {}

    public Measurement(
        MeasurementKey key, Double temperatureC, Instant receivedAt
    ) {
        this.key = key;
        this.temperatureC = temperatureC;
        this.receivedAt = receivedAt;
    }

    public MeasurementKey getKey() { return key; }
    public void setKey(MeasurementKey value) { key = value; }

    public Double getTemperatureC() { return temperatureC; }
    public void setTemperatureC(Double value) { temperatureC = value; }

    public Instant getReceivedAt() { return receivedAt; }
    public void setReceivedAt(Instant value) { receivedAt = value; }
}
```

With this entity:

- `key.eventAt` maps to CQL `event_at timestamp` → Java `Instant`.
- `key.eventId` maps to CQL `event_id uuid` → Java `UUID` (may be UUID v4).
- `key.bucketDay` maps to CQL `date` → `LocalDate`.
- `receivedAt` is only a regular column; **it does not determine clustering order**.

### 10.3. Assigning the Right Key from Event Time

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

public Measurement toEntity(
    UUID deviceId, UUID stableEventId,
    Instant eventAt, double temperatureC, Instant receivedAt
) {
    // Align with CQL timestamp millisecond resolution.
    Instant normalized = Instant.ofEpochMilli(
        eventAt.toEpochMilli()
    );

    LocalDate bucket = LocalDate.ofInstant(
        normalized, ZoneOffset.UTC
    );

    MeasurementKey key = new MeasurementKey(
        deviceId, bucket, normalized, stableEventId
    );

    return new Measurement(key, temperatureC, receivedAt);
}
```

Take `stableEventId` from the source if the event already carries an ID. If a new UUID is generated **on every retry**, one logical event can produce multiple rows because `event_id` is in the primary key. When there is no source event ID, design idempotency (e.g., fingerprinting by source, sequence, event time, and payload) consistent with your collision/duplicate policy.

### 10.4. Bounded CQL Repository Reads

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface MeasurementRepository
        extends CassandraRepository<Measurement, MeasurementKey> {

    @Query("""
        SELECT *
        FROM measurements_by_device_day
        WHERE device_id = ?0
          AND bucket_day = ?1
          AND event_at >= ?2
          AND event_at < ?3
        LIMIT ?4
        """)
    List<Measurement> findEventWindow(
        UUID deviceId,
        LocalDate bucketDay,
        Instant startInclusive,
        Instant endExclusive,
        int limit
    );
}
```

`@Query` here uses plain CQL with positional bind markers, rather than generating multi-partition scan queries. `LIMIT` bounds rows, **without replacing the partition key**. For workloads reading millions of rows, do not materialize everything into a `List`; use managed paging/streaming and measure partition sizes.

**Important:** in Cassandra, `@Query`/entity mapping does not make `LIMIT 100` mean “top 100 events across the entire table”—it means **100 rows within one partition in clustering order**.

### 10.5. When `CassandraTemplate` or Prepared CQL Is Needed

`CassandraTemplate` provides entity mapping and a query DSL. A snippet illustrating a CQL query by composite partition key can use `CqlTemplate` via Spring infrastructure or the Java driver:

```java
PreparedStatement p = session.prepare("""
    SELECT event_at, event_id, temperature_c
    FROM sdc_time_lab.measurements_by_device_day
    WHERE device_id = ? AND bucket_day = ?
      AND event_at >= ? AND event_at < ?
    LIMIT ?
    """);

ResultSet rows = session.execute(
    p.bind(deviceId, bucketDay, start, end, 100)
);
```

When full entity mapping with `@PrimaryKeyClass` is needed, use `MeasurementRepository`/`CassandraTemplate`; when only a few columns are needed, lower-level prepared CQL can be simpler. `session`, `deviceId`, `bucketDay`, `start`, and `end` are validated/initialized variables in service scope.

## 11. Spring Data Cassandra Mapping for `timeuuid`

### 11.1. Java `UUID` for a `timeuuid` Column

Spring Data and the Java driver use Java **`UUID`** for CQL `timeuuid`. However, **the Java `UUID` type itself does not enforce UUID v1**. The application must ensure IDs written to a `timeuuid` column are generated with the right version.

Example composite key:

```java
import java.io.Serializable;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class FeedKey implements Serializable {

    @PrimaryKeyColumn(
        name = "source_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID sourceId;

    @PrimaryKeyColumn(
        name = "ingest_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private LocalDate ingestDay;

    @PrimaryKeyColumn(
        name = "ingest_id", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private UUID ingestId;

    public FeedKey() {}

    public FeedKey(UUID sourceId, LocalDate day, UUID ingestId) {
        this.sourceId = sourceId;
        this.ingestDay = day;
        this.ingestId = ingestId;
    }

    public UUID getSourceId() { return sourceId; }
    public void setSourceId(UUID value) { sourceId = value; }

    public LocalDate getIngestDay() { return ingestDay; }
    public void setIngestDay(LocalDate value) { ingestDay = value; }

    public UUID getIngestId() { return ingestId; }
    public void setIngestId(UUID value) { ingestId = value; }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof FeedKey other)) return false;
        return Objects.equals(sourceId, other.sourceId)
            && Objects.equals(ingestDay, other.ingestDay)
            && Objects.equals(ingestId, other.ingestId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(sourceId, ingestDay, ingestId);
    }
}
```

This `UUID` mapping corresponds to the CQL column **`ingest_id timeuuid`**, and will not automatically convert a UUID v4 passed to the setter into a UUID v1.

### 11.2. `timeuuid` Entity

```java
import java.time.Instant;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("feed_by_source_day")
public class FeedEntry {

    @PrimaryKey
    private FeedKey key;

    @Column("event_at")
    private Instant eventAt;

    @Column("payload")
    private String payload;

    public FeedEntry() {}

    public FeedEntry(
        FeedKey key, Instant eventAt, String payload
    ) {
        this.key = key;
        this.eventAt = eventAt;
        this.payload = payload;
    }

    public FeedKey getKey() { return key; }
    public void setKey(FeedKey value) { key = value; }

    public Instant getEventAt() { return eventAt; }
    public void setEventAt(Instant value) { eventAt = value; }

    public String getPayload() { return payload; }
    public void setPayload(String value) { payload = value; }
}
```

### 11.3. Feed Write Service Preserving Keys Across Retries

```java
import com.datastax.oss.driver.api.core.uuid.Uuids;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

public class FeedEntryFactory {

    public FeedEntry newEntry(
        UUID sourceId, Instant sourceEventAt, String payload
    ) {
        UUID ingestId = Uuids.timeBased();
        long ingestMillis = Uuids.unixTimestamp(ingestId);

        LocalDate bucketDay = LocalDate.ofInstant(
            Instant.ofEpochMilli(ingestMillis), ZoneOffset.UTC
        );

        return new FeedEntry(
            new FeedKey(sourceId, bucketDay, ingestId),
            sourceEventAt,
            payload
        );
    }
}
```

Once the entity is created, **preserve the same `FeedKey`** across retries/queues if the goal is one row per logical event. Never regenerate `ingestId` on each attempt.

You can use a repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface FeedEntryRepository
        extends CassandraRepository<FeedEntry, FeedKey> {
}
```

When calling `repository.save(entry)`, the mapping sends the same UUID v1 inside the composite key. `save` performs a write with Cassandra semantics, **not “create exactly once”** without business conditions/idempotency.

## 12. When Absolute Ordering Guarantees Are Needed: Sequences, Not Clocks

This is the most critical section whenever requirements use the word **“guarantee”**.

### 12.1. Three Different Guarantees

| Guarantee | `timestamp` + UUID | `timeuuid` | Authoritative Sequence |
|---|---|---|---|
| **Deterministic** order within a partition | Yes, by timestamp and UUID tie-break | Yes, by timeuuid comparator | Yes, by sequence |
| Order reflects **source-provided event time** | Yes by **source value** (if source is accurate) | No if generated at ingest | Only if sequence is assigned in event order |
| Does not overwrite two same-millisecond events | Yes, if IDs differ | Usually yes, with valid unique IDs | Yes, if sequence is unique |
| **Physically accurate** order across skewed clocks | Not guaranteed automatically | Not guaranteed automatically | Possible, if allocator provides proper contract |
| **Cluster-wide / cross-partition** order | Not via CQL ORDER BY | Not via CQL ORDER BY | May need dedicated service/merge/transactions |
| Replaying same event produces one row | Only if ID stays stable | Only if timeuuid stays stable | Only if sequence/ID stays stable |

**Deterministic ordering** means the order is reproducible given the same set of rows and comparator. It **does not mean** causal ordering, happens-before, or global commit order across services.

### 12.2. Sequence Example Within a Stream

A stream with a single writer or an authoritative sequence allocator:

```text
event A -> sequence = 101
event B -> sequence = 102
event C -> sequence = 103
```

Can be stored as:

```sql
CREATE TABLE IF NOT EXISTS sdc_time_lab.events_by_stream_bucket (
    stream_id uuid,
    bucket_id int,
    sequence bigint,
    event_id uuid,
    event_at timestamp,
    payload text,
    PRIMARY KEY ((stream_id, bucket_id), sequence)
) WITH CLUSTERING ORDER BY (sequence ASC);
```

**Critical requirement:** a CQL schema **does not allocate or lock sequences automatically**. The application must guarantee:

- A single source actually issues increasing sequences in the desired order.
- Two writers never assign the same sequence to two different events.
- Crash/retry/replay handling and missing-sequence detection.
- Ordering rules across buckets when bucketing is used.
- If using CAS/LWT to issue numbers, accepting the cost and single-aggregate/partition constraints.

Never use `System.currentTimeMillis()` as a stand-in sequence, and never increment a per-JVM `AtomicLong` and treat it as a cluster-wide sequence.

### 12.3. When Multiple Writers Exist

If two JVMs can write to the same stream, safe choices depend on requirements:

1. **Single writer per stream/partition** under an explicit ownership mechanism.
2. **A durable, monotonic sequencer service**.
3. **Compare-and-set/LWT** on version state when stale writers must genuinely be fenced.
4. **An ordered event log** (such as ordering within one Kafka partition), then writing to Cassandra preserving the source sequence.
5. When strict ordering is unnecessary, accept **event-time order + tie-breaker** and handle late events.

Simply attaching a `timeuuid` cannot replace any of the ordering guarantees above.

### 12.4. “Guarantee” Must Also Specify Scope

A system might guarantee **per-device** ordering without guaranteeing **global** ordering across all devices; often that is the most sensible choice. Write an explicit contract, for example:

> Measurements for each device are ordered by the `event_at` reported by that device; when timestamps collide, `event_id` provides a deterministic order without implying physical order. Late-arriving events may appear on earlier pages.

Or:

> Events for each `stream_id` carry a monotonically increasing `sequence` issued by one sequencer; the API displays them by sequence, not machine clocks.

This is a contract you can test, monitor, and explain clearly to consumers.

## 13. Time Bucketing: Keeping Partition Sizes Manageable

### 13.1. Why Bucket?

A table partitioned solely by `device_id` can accumulate hundreds of millions of rows for one device. Overly wide partitions increase read, compaction, repair, and paging costs; operations can time out even when a query only requests a few rows.

A common pattern:

```text
partition key = (device_id, bucket_day)
clustering    = event_at DESC, event_id ASC
```

or:

```text
partition key = (source_id, ingest_day)
clustering    = ingest_id DESC
```

Daily bucketing is an **example**, not a mandatory rule; some workloads require hourly, weekly, or daily + sharded buckets.

### 13.2. Derive the Bucket from the Right Time Axis

- `measurements_by_device_day` sorts by **event time**: derive `bucket_day` from `event_at`.
- `feed_by_source_day` sorts by **ingest time/timeuuid**: derive `ingest_day` from the timeuuid's embedded timestamp or a consistent ingest clock.
- When backfilling from legacy sources, define the **backfill** policy up front; never assign today's bucket while sorting by historical `event_at` and expect a Nov 24 query to find it.

### 13.3. Buckets That Are Too Large vs. Too Small

| Bucket | Pros | Risks |
|---|---|---|
| **Hourly** | Smaller partitions, easier TTL cleanup | 24-hour queries require more partitions |
| **Daily** | Balanced for many use cases | High-frequency devices still build large partitions |
| **Monthly** | Fewer partitions for multi-day queries | High risk of wide partitions |
| **Daily + sharded** | Reduces hot partitions under very high write rates | Reads must fan out across shards and merge |

Evaluate using **rows/partition, bytes/partition, p95/p99, and query patterns**, rather than picking “one day” just because it is convenient to code.

### 13.4. Querying Across Midnight

If data is needed from 23:55 on Nov 24 to 00:05 on Nov 25, two partitions may be read:

```text
(device_id, 2026-11-24) -> event_at >= 23:55
(device_id, 2026-11-25) -> event_at < 00:05
```

Then merge the two result sets using the comparator **(event_at DESC, event_id ASC)**. Do not write a single CQL `ORDER BY event_at` expecting Cassandra to combine multiple partitions into a global order.

**With multiple devices**, the number of partitions grows further; a different read model may be required for fleet-wide dashboards.

## 14. Paging, Cursors, and Deterministic Ordering

### 14.1. `LIMIT` Differs from Fetch Size

```sql
SELECT event_at, event_id, temperature_c
FROM sdc_time_lab.measurements_by_device_day
WHERE device_id = 33333333-3333-4333-8333-333333333333
  AND bucket_day = '2026-11-25'
LIMIT 50;
```

`LIMIT 50` caps the total rows returned by this query; the Java driver's page/fetch size only tunes the target rows per fetch round-trip. `LIMIT` does not guarantee an immutable snapshot while data changes across queries or pages.

### 14.2. Cursors Must Include Full Ordering Keys

With `timestamp` + `UUID`, storing only:

```text
cursor = event_at
```

is **insufficient** when two events share the same millisecond. Advancing to the next page using only `event_at < lastEventAt` can **skip** same-timestamp events that did not fit on the previous page.

A logical cursor needs:

```text
(device_id, bucket_day, event_at, event_id)
```

and you must correctly handle **mixed DESC/ASC clustering order** when constructing tuple predicates or continuation logic. Unless you validate keyset predicates against your exact Cassandra version's schema/ordering, use the **driver paging state** with an unchanged query and bound values.

### 14.3. `timeuuid` Has a More Natural Cursor Within One Bucket

With `ingest_id timeuuid DESC`, a single cursor—the **last row's timeuuid on the page**—can fetch “older” rows:

```sql
SELECT ingest_id, payload
FROM sdc_time_lab.feed_by_source_day
WHERE source_id = 22222222-2222-4222-8222-222222222222
  AND ingest_day = '2026-11-25'
  AND ingest_id < 8d6b24e0-9e2c-11f1-8d70-0242ac120002
LIMIT 20;
```

The UUID in the example is a v1-formatted literal illustrating **a cursor returned by the previous page**. In a real application, the cursor must be **the actual ID of the last row**; never guess or fabricate literals. If timeuuids are generated with skewed clocks/devices, ordering still follows the UUID comparator and will not automatically correct clock skew.

Do not treat `min_timeuuid(time)` as an **exact row cursor**: it is only a millisecond sentinel. Use the full ID to resume right after **that specific row** and avoid skips/duplicates when multiple events share a millisecond.

### 14.4. Paging State Is Not a Snapshot

The Cassandra driver provides an opaque paging state to continue **the same query, parameters, and compatible configuration**. It is not a long-lived transactional snapshot. While fetching pages:

- Late-arriving events can be inserted between clustering keys.
- Rows can be deleted or expire via TTL.
- Retries/ingest can create new rows.
- Switching buckets or filters invalidates the previous paging state.

If the frontend needs “an immutable report for an export session”, design a **watermark/cutoff**, dedicated snapshot/export dataset, or an appropriate data source; do not force Cassandra pagination to act like an ACID snapshot.

### 14.5. Deterministic Order vs. Immutable Data

A full-key cursor prevents tie-breaking bugs over a **fixed set of rows**. It does not prevent concurrent inserts/deletes. Document clearly to clients:

- “Pages are sorted deterministically as of query execution.”
- “New data may appear upon refresh.”
- “Late-arriving events may be inserted into earlier pages.”
- “Pages are not a fixed historical snapshot.”

## 15. Time Quality: Clock Skew, Out-of-Order Events, and Retries

### 15.1. Clock Skew Across Sensors and Services

Sensor A runs 30 seconds fast, while Sensor B keeps accurate time. When querying by `event_at`, Sensor A's data can look like it “came from the future”.

Similarly, two servers generating timeuuids can have clock skew; `ingest_id DESC` order may differ from the actual Kafka/HTTP request arrival order. **No Cassandra column type can fix a broken clock**.

Mitigations:

1. Sync clocks with NTP/chrony on all controllable hosts.
2. Record and monitor both **`event_at` and `received_at`**.
3. Track clock drift, late arrivals, and invalid event times.
4. Establish a **watermark** for stream processing when late events are allowed.
5. For strict ordering invariants, use sequences/CAS instead of clocks.

### 15.2. Retries and Duplicate IDs

With a `timestamp + UUID` schema:

```text
retry event A with same event_id -> same primary key (if event_at/bucket unchanged)
retry event A with new event_id  -> adds another row
```

With a `timeuuid` schema:

```text
retry with same ingest_id         -> same primary key
retry with new Uuids.timeBased()  -> new row
```

You need more than “unique UUIDs”: **if the problem requires idempotent ingest, the UUID must be stable per logical event**. Adding `IF NOT EXISTS` prevents key overwrite when all attempts use **the same key**, but cannot eliminate duplicates carrying different keys.

### 15.3. When Is an Event Overwritten?

Cassandra evaluates **every component of the primary key**. If two mutations share the same partition key and clustering columns, they address the same row and undergo last-write-wins/tombstone semantics per cell.

- Single `timestamp` clustering key: easily collides within the same ms.
- `timestamp + event_id`: collides only if both timestamp and ID match.
- `timeuuid`: collides only on identical IDs (requires a proper generator and key policy).
- `sequence`: collides if two events are issued the same sequence.

In all cases, business-level uniqueness protection remains necessary when sources are untrusted or multiple writers exist.

### 15.4. Write Timestamp and TTL Do Not Dictate Clustering Order

CQL `USING TIMESTAMP` sets the **microsecond write timestamp** for cell version resolution; **it does not change row position** under `event_at` or `ingest_id` clustering in the primary key.

`USING TTL 3600` controls **how long values live**, without creating a new read order. Once a row's TTL expires, queries stop returning it even though its sorting key remains in SSTables/tombstones until compaction.

**Never use `WRITETIME(payload)` as an event sequence.** It is write metadata for a regular column, not business proof of cluster-wide send/receive order.

## 16. Performance Limits in Time-Series Workloads

### 16.1. Overly Wide Partitions

A device writing 100,000 events/hour into a daily bucket generates millions of rows/day. If queries usually read only the latest 5 minutes, an hourly bucket or alternative strategy may make more sense.

Measure:

- Row counts and estimated byte sizes per partition.
- p95/p99 latency for `LIMIT 50` and range queries.
- Number of partitions/buckets fanned out in a single API request.
- SSTable counts, compaction behavior, and tombstones.
- Whether queries read from the newest clustering end in the intended direction.
- Whether unusual event ID collisions, retries, or backfills occur.

### 16.2. Comparators Do Not Replace Physical Data Modeling

`CLUSTERING ORDER BY` enables efficient storage and ordered reads within a partition. It does not build a **global secondary ordering index** and does not solve queries over non-key columns. Querying “all events with temperature > 50 across all devices” is **a different access pattern**; build an appropriate read model/index rather than blindly adding `ALLOW FILTERING`.

### 16.3. TTL and Compaction for Time-Ordered Data

For telemetry with retention limits, TTL/TWCS can be beneficial. However:

- TTL generates tombstones upon expiration.
- Backfills/writes into old partitions can disrupt compaction windows.
- Mixing short/long TTLs and non-TTL data hinders SSTable reclamation.
- `gc_grace_seconds` governs repair safety, not how long data stays readable.
- Do not choose TWCS just because a table has a `timestamp` column; evaluate **write paths, late writes, and retention**.

Choosing clustering types and choosing TTL/compaction policies are **two related but distinct decisions**.

## 17. Design Scenarios and Analysis Exercises

### 17.1. Sensor Collecting Data with Device Timestamps

**Scenario:** Sensors supply device timestamps, may deliver late, and can produce multiple measurements in the same millisecond. The API must display events in sensor-timestamp order.

**Proposal:** `PRIMARY KEY ((device_id, bucket_day), event_at, event_id)`, `event_at timestamp DESC`, `event_id uuid ASC`. Bucket by UTC event day. To preserve **physical order among same-timestamp events**, the source must also provide a sequence; UUID only ensures a deterministic tie-break.

### 17.2. Audit Feed by API Receive Time

**Scenario:** Requirement is “show the records most recently received by the system first” and retain an ID for pagination.

**Proposal:** `PRIMARY KEY ((source_id, ingest_day), ingest_id)`, `ingest_id timeuuid DESC`. Generate `Uuids.timeBased()` in the ingestion service or use Cassandra `now()`, pick **one consistent policy**, and keep the key stable across retries.

**Limitation:** Clock skew across services/coordinators, no global order, and no guarantee of source event order.

### 17.3. Event Stream Requiring Strict Per-Stream Order

**Scenario:** A Kafka stream guarantees monotonically increasing offsets per partition, and the consumer wants Cassandra reads in exact offset order.

**Proposal:** Store **`offset`/`sequence` `bigint`** as the clustering key or part of the key. Maintain an appropriate stream→partition mapping. Never convert the offset into a timeuuid and lose authoritative ordering.

### 17.4. Multi-Device Aggregation Dashboard

**Scenario:** “Display the 100 latest events across all 10,000 devices”.

**Not suitable:** Querying a device-partitioned table with `ORDER BY event_at DESC LIMIT 100` without a partition key.

**Proposal:** A group/time-bucketed read model, bounded fan-out and merge, or a dedicated aggregation pipeline. Consider hot partitions, shards, and fan-out. A `timeuuid` column does not turn this into a global order on its own.

### 17.5. System Receiving Data from the Future

**Scenario:** Some sensors send timestamps in year 2099 due to faulty clocks. `event_at DESC` queries always pin them at the top of the dashboard.

**Proposal:** Validate event time against receive time, quarantine out-of-bounds events, distinguish event vs. ingest time, and avoid arbitrarily rewriting history. A `timeuuid` generated at ingest avoids display-order breakage from sensor clocks, though if the business needs event time, it must still be stored and handled separately.

## 18. Integration Test: Two Same-Millisecond Events Must Not Be Lost

### 18.1. Spring Data Repository Test

Example using `MeasurementRepository` and entities from Section 10:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class MeasurementOrderingIT {

    @Autowired
    MeasurementRepository repository;

    @Test
    void shouldKeepTwoEventsWithinSameMillisecond() {
        UUID deviceId = UUID.randomUUID();

        Instant at = Instant.parse("2026-11-25T09:00:00.123Z");
        LocalDate day = LocalDate.ofInstant(at, ZoneOffset.UTC);

        Measurement first = new Measurement(
            new MeasurementKey(deviceId, day, at, UUID.randomUUID()),
            24.5, Instant.now()
        );
        Measurement second = new Measurement(
            new MeasurementKey(deviceId, day, at, UUID.randomUUID()),
            24.6, Instant.now()
        );

        repository.save(first);
        repository.save(second);

        List<Measurement> rows = repository.findEventWindow(
            deviceId,
            day,
            Instant.parse("2026-11-25T09:00:00Z"),
            Instant.parse("2026-11-25T09:01:00Z"),
            100
        );

        assertThat(rows).hasSize(2);
        assertThat(rows)
            .extracting(m -> m.getKey().getEventAt())
            .containsOnly(at);

        assertThat(rows)
            .extracting(m -> m.getKey().getEventId())
            .containsExactlyInAnyOrder(
                first.getKey().getEventId(),
                second.getKey().getEventId()
            );
    }
}
```

Prerequisites: the Cassandra test cluster already has the keyspace/table created, Spring Boot points to the right keyspace, and no other writer uses the same device UUID. `@SpringBootTest` does not start Cassandra automatically; use Testcontainers or a dedicated test cluster as needed.

### 18.2. Testing `DESC` When Timestamps Differ

```java
Instant older = Instant.parse("2026-11-25T09:00:00Z");
Instant newer = Instant.parse("2026-11-25T09:00:01Z");

// Insert two rows (same device/day) with distinct UUIDs.
// Read findEventWindow(...) -> assert eventAt[0] == newer,
// eventAt[1] == older when no other rows exist.
```

This is a test outline; create entities, save them, and use fresh UUIDs as in Section 18.1. The test should assert **the order returned by Cassandra clustering**, without re-sorting the list in Java prior to asserting.

### 18.3. Testing Valid `timeuuid` Type and Creation Time Proximity

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.uuid.Uuids;

@Test
void shouldGenerateTimeBasedUuid() {
    Instant before = Instant.now();
    UUID id = Uuids.timeBased();
    Instant embedded = Instant.ofEpochMilli(
        Uuids.unixTimestamp(id)
    );
    Instant after = Instant.now();

    assertThat(id.version()).isEqualTo(1);
    assertThat(embedded).isBetween(
        before.minusSeconds(2),
        after.plusSeconds(2)
    );
}
```

The test uses a **tolerance window** because clock measurements and OS scheduling can vary. It only verifies a UUID v1 created in **one JVM**, **and does not prove strict ordering across multiple hosts**.

### 18.4. Testing Range Boundaries

Generate IDs with `Uuids.timeBased()`, write them to a test table, and record `Uuids.unixTimestamp(id)`. For each millisecond window `[start,end)`, verify every UUID whose embedded millis fall in the range is returned by SELECT, while IDs outside the range do not appear.

**Never** use `Uuids.startOf(...)` as a test row ID, since that is a **synthetic boundary UUID**. And if the test generates UUIDs via `timeBased()` very close together, control clocks/precision rather than relying on `Thread.sleep(1)` to assert absolute ordering.

### 18.5. What Can Tests Not Prove?

A test running on a single JVM/single node can verify mapping, CQL, sorting, and range filtering. It **does not prove** the absence of clock skew across multiple writers/coordinators, does not prove a global sequence, and does not prove snapshot pagination while data continuously mutates.

To validate strict requirements, use fault injection, multiple writers, clock-skew simulation, and system-level ordering contracts.

## 19. Troubleshooting: “Out-of-Order” Data

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Newly received event sorts ahead of earlier event | Using `timeuuid` ingest order instead of `event_at` | Pick the right time axis and read model |
| Two same-millisecond events leave only one row | PK has only `timestamp`, missing tie-breaker | Add `event_id` to clustering key via new table/migration |
| `UUID.randomUUID()` rejected when writing `timeuuid` | UUID v4 is invalid for CQL `timeuuid` | Use `Uuids.timeBased()` or CQL `now()` |
| Client sort differs from Cassandra order | Using `UUID.compareTo` on `timeuuid` | Use a comparator matching CQL `timeuuid` or preserve server query order |
| `WHERE ingest_id = now()` returns no row | `now()` generates a new UUID on each call | Store the generated ID and bind the real ID |
| Range query misses events on the `start` boundary | Incorrectly used `max_timeuuid(start)` | Use `>= min_timeuuid(start)` for inclusive start |
| Range query returns too many/few rows at end | Confused inclusive/exclusive bounds | Standardize `[start, end)`, test at millisecond boundaries |
| Backfill appears on unexpected day | Bucketed by ingest day while querying event time | Separate event-time and ingest-time models |
| `ORDER BY` rejected | Missing partition key or order mismatches clustering | Design PK/CLUSTERING ORDER to match the query |
| “Future” data appears | Sensor/server clock skew | Check NTP, event validation, watermarks |
| Retries create multiple rows per event | Generating a new UUID on every attempt | Keep event ID/timeuuid stable |
| Pagination skips same-millisecond events | Cursor has only timestamp, missing UUID | Use full clustering key or paging state of the same query |
| `ORDER BY` across multiple days not globally sorted | Each bucket is a separate partition | Merge read results or use a different read model |
| `Uuids.startOf(uuid.timestamp())` gives wrong bound | `UUID.timestamp()` uses 100 ns ticks from 1582 | Use `Uuids.unixTimestamp(uuid)` or epoch millis |
| `WRITETIME(payload)` differs from `event_at` | Write metadata differs from event time | Never use WRITETIME as business event time |
| CQL `timestamp` loses nanoseconds | `timestamp` type has millisecond precision | Normalize precision or store extra precision separately |
| Partition too large despite small `LIMIT` | Inappropriate bucket size | Tune bucket/shard for workload and benchmark |
| Mapping `CLUSTERING ORDER BY` differs from schema | Annotations do not migrate PK automatically | Create new table/migration and backfill |

### 19.1. Investigation Checklist

1. State clearly whether ordering must follow **event time, ingest time, or sequence**.
2. Read the CQL `CREATE TABLE` and identify the **partition key + clustering order**.
3. Confirm the query `WHERE` supplies the full partition key and valid clustering range.
4. Check **milli-/micro-/nanosecond** precision; CQL `timestamp` does not retain nanoseconds.
5. For `timeuuid`, verify `uuid.version() == 1`, generation source, and clock.
6. Check event ID/tie-breakers when two events share a millisecond.
7. Verify buckets are computed from **the right time source**.
8. Inspect page size, `LIMIT`, cursors, and whether the query changes between pages.
9. Check late events, replays/retries, and key idempotency.
10. If strict ordering is required, check **sequencer/single writer/CAS**, not just timestamps.
11. Measure partition sizes, p95/p99, compaction, TTL/tombstones, and query fan-out.
12. Add single-partition integration tests and multi-writer tests where needed.

## 20. Practice Exercises

### Exercise 1 — Spot the Timestamp Collision

A table has:

```sql
PRIMARY KEY ((device_id, bucket_day), event_at)
```

Two distinct events from the same device both have `event_at='2026-11-25T09:00:00.123Z'`.

**Question:** Are there two rows or one row? How do you fix the schema?

**Answer:** Same primary key, so it is **one logical row**—unsafe for two events. Add a clustering key `event_id uuid` to distinguish them.

### Exercise 2 — Choose the Time Axis

An event is measured by a sensor at 09:00, but the service only receives it at 09:10.

**Question:** If the dashboard shows the timeline by measurement time, use `event_at timestamp` or `ingest_id timeuuid` as the primary clustering key?

**Answer:** `event_at timestamp`, plus an event ID tie-breaker. Keep ingest time separately to measure latency.

### Exercise 3 — Does UUID v4 Fit `timeuuid`?

```java
UUID id = UUID.randomUUID();
```

**Answer:** No. Java creates a UUID v4, whereas CQL `timeuuid` requires UUID v1. Use `Uuids.timeBased()`.

### Exercise 4 — `timeuuid` and Strict Order

Two services A and B have 30 seconds of clock skew; both call `Uuids.timeBased()`.

**Question:** Was the larger ID necessarily written to Cassandra last?

**Answer:** No. The comparator uses the timestamp embedded inside the UUID; there is no global sequence, and clocks can skew.

### Exercise 5 — Inclusive Start

Fetch timeuuids from exactly 08:00:00.000 UTC up to before 09:00:00.000 UTC.

**Answer:** Use `ingest_id >= min_timeuuid(start) AND ingest_id < min_timeuuid(end)` with the full partition key.

### Exercise 6 — Exclude the Entire First Millisecond

Fetch events **strictly after** all UUIDs in millisecond `08:00:00.000`.

**Answer:** Use `ingest_id > max_timeuuid('...08:00:00.000...')`.

### Exercise 7 — Right Java Epoch

Why is `Uuids.startOf(uuid.timestamp())` wrong?

**Answer:** `UUID.timestamp()` returns 100 ns ticks since 1582; `Uuids.startOf(long)` takes Unix **milliseconds**. Use `Uuids.unixTimestamp(uuid)`.

### Exercise 8 — Same Bucket or Different Bucket?

Two events belong to the same device on UTC days Nov 24 and Nov 25 respectively. Does querying one partition for Nov 25 return both?

**Answer:** No. They belong to two composite partition keys; query both buckets and merge.

### Exercise 9 — Millisecond-Only Timestamp Cursor

A page ends at `event_at=09:00:00.123Z`, with three more events at that exact timestamp still unread.

**Question:** Should the next page use `WHERE event_at < '09:00:00.123Z'`?

**Answer:** No; it will skip same-millisecond events. The cursor must include the full clustering key or use the driver's paging state with the same query.

### Exercise 10 — Idempotent Retry

A retry of the same message generates a new timeuuid, creating an extra row.

**Fix:** Assign the ID once per logical event and preserve the ID and bucket across retries; if the source supplies a reliable event ID, use it as the idempotency key.

### Exercise 11 — Authoritative Sequence

A Kafka stream has offsets 100, 101, 102. Design a table to read in exact offset order regardless of host clocks.

**Hint:** `PRIMARY KEY ((stream_id, bucket_id), offset)` with `offset bigint`; define the offset source, bucket strategy, and replay handling, rather than replacing offsets with timeuuid.

### Exercise 12 — Testing Sorting

Create 3 events for the same device/day:
- Event A: 08:00:00.123
- Event B: 08:00:00.123
- Event C: 08:00:01.000

**Requirement:** Use a Spring Data repository to assert C comes first; both A and B exist, without asserting physical order between A and B when using only a UUID v4 tie-breaker.

### Exercise 13 — Choosing Bucketing

A device writes 10,000 events/second with 30-day retention; queries mainly fetch the latest 15 minutes.

**Requirement:** Compare daily/hourly buckets and sharding options. Measure rows/partition, hot partitions, and merge costs before choosing.

### Exercise 14 — Global Read Results

An API needs the “100 latest events across 500 devices”. Why is `ORDER BY event_at DESC LIMIT 100` insufficient with a device/day partition key?

**Answer:** Cassandra sorts within each partition, not globally across partitions. You need a suitable read model or bounded fan-out and merge.

### Exercise 15 — `timeuuid` Boundary and Date

If `Uuids.timeBased()` generates an ID at 00:00:00.001 UTC on Nov 26, but the service uses `LocalDate.now()` and gets Nov 25 due to a different timezone, what happens?

**Answer:** The bucket key and UUID timestamp diverge. Standardize on UTC and compute the bucket from the timestamp embedded inside the UUID.

## 21. Self-Check Questions

1. **What resolution does CQL `timestamp` have?** Milliseconds since the Unix epoch.
2. **Which UUID version does CQL `timeuuid` accept?** UUID v1.
3. **In what units does UUID v1 store its time component?** 100 ns ticks since 1582-10-15.
4. **Does 100 ns resolution guarantee 100 ns clock accuracy?** No.
5. **Is the CQL write timestamp the same as a `timestamp` column?** No; write timestamp is microsecond metadata.
6. **If multiple events occur in the same ms, is using only `timestamp` as the clustering key safe?** No.
7. **What is the common way to avoid collisions on `timestamp`?** Add a stable `event_id` to the clustering key.
8. **Can a UUID v4 tie-breaker represent physical order between two same-ms events?** No.
9. **What does `now()` generate?** A UUID v1 `timeuuid` on the coordinator.
10. **What does `Uuids.timeBased()` generate?** A UUID v1 in the JVM.
11. **Can Java `UUID.randomUUID()` be used in a CQL `timeuuid` column?** No, it produces UUID v4.
12. **Does `WHERE timeuuid = now()` find the row just written?** No, `now()` creates a new UUID.
13. **Is `min_timeuuid` used for INSERT?** No; it is only for query bounds.
14. **Which condition expresses a half-open `timeuuid` range?** `>= min_timeuuid(start) AND < min_timeuuid(end)`.
15. **Does `Uuids.startOf` take milliseconds or UUID ticks?** Unix milliseconds.
16. **What does `Uuids.unixTimestamp(uuid)` return?** The timestamp embedded in a UUID v1 in Unix milliseconds.
17. **Should you sort `timeuuid` with Java `UUID.compareTo` and assume it matches CQL order?** No, the comparators differ.
18. **Does `ORDER BY` sort data cluster-wide?** No; it is scoped by partition/clustering.
19. **What does `CLUSTERING ORDER BY (event_at DESC, event_id ASC)` mean?** Newest first; same-ms rows sorted deterministically by UUID.
20. **Should you bucket by event time or ingest time?** By the time axis the table/query was designed for.
21. **Does paging state freeze a snapshot?** No.
22. **Can a timestamp-only cursor skip rows?** Yes, if multiple events share a timestamp.
23. **Does `timeuuid` guarantee Kafka offset order?** No.
24. **What should you use for strict per-stream order regardless of clocks?** An authoritative sequencer / single writer / appropriate CAS.
25. **Can retrying an event with a new ID create duplicates?** Yes.
26. **Does TTL determine clustering order?** No.
27. **Does `WRITETIME` prove when an event occurred?** No.
28. **Does a query across multiple day buckets automatically produce a globally merged order?** No.
29. **To read the top N by time, what key conditions are needed?** Full partition key and matching clustering order.
30. **Can a single-JVM test prove global ordering across multiple services?** No.

## 22. Summary

- **Start from the read question:** do you need ordering by **event time**, **ingest time**, or **business sequence**? These are three different contracts.
- **`timestamp`** represents Unix epoch milliseconds; suited when **the event source supplies the time**. Add **`event_id`** to the clustering key to preserve same-millisecond events.
- **`timeuuid`** is a UUID v1 with a 100 ns tick timestamp and identifier bits; suited for feeds sorted by **ID creation time**. Generate via CQL `now()` or Java driver `Uuids.timeBased()`, never UUID v4.
- `timeuuid` provides **deterministic ordering within a partition**, but does not guarantee 100 ns clock accuracy, a global sequence, or true event ordering across skewed hosts.
- Use `min_timeuuid`/`max_timeuuid` or `Uuids.startOf`/`endOf` for **range boundaries**; these synthetic UUIDs **must never be used as INSERT keys**.
- `CLUSTERING ORDER BY` defines order **within a partition**, not a cluster-wide `ORDER BY`. Daily/hourly buckets bound partition sizes but require reading and merging multiple buckets across boundaries.
- In Spring Data Cassandra, use `Instant` for CQL `timestamp`, `UUID` for CQL `uuid`/`timeuuid`; `@PrimaryKeyColumn(ordering=...)` must match the schema, and code must ensure UUIDs targeting `timeuuid` columns are actually v1.
- **Cursors/paging must preserve full ordering keys**, and paging state must never be treated as a transactional snapshot; late events, retries, TTL, and deletes can change results.
- When **strict business ordering** is required, use an authoritative sequence allocator, single writer, or appropriate CAS; never substitute `timestamp` or `timeuuid` and expect stronger guarantees than they provide.

## References

1. [Apache Cassandra — CQL Data Types](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/types.html): `timestamp` in Unix milliseconds, `timeuuid` UUID v1, `date`/`time`, and timezone formats.
2. [Apache Cassandra — Native Protocol: Data Types](https://cassandra.apache.org/doc/stable/cassandra/reference/native-protocol.html): 8-byte `timestamp` and 16-byte UUID v1 `timeuuid` encoding.
3. [Apache Cassandra — CQL Functions](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/functions.html): `now()`, `min_timeuuid`, `max_timeuuid`, `to_timestamp`, `to_unix_timestamp`.
4. [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html): `PRIMARY KEY`, `CLUSTERING ORDER BY`, and schema alteration limits.
5. [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `WHERE`, ranges on clustering columns, `ORDER BY`, `LIMIT`, and `ALLOW FILTERING`.
6. [Apache Cassandra Java Driver 4.19 — Uuids API](https://apache.github.io/cassandra-java-driver/4.19.0/api/com/datastax/oss/driver/api/core/uuid/Uuids.html): `timeBased()`, `startOf`, `endOf`, `unixTimestamp`, and warnings on differences from Java `UUID.compareTo`.
7. [Apache Cassandra Java Driver 4.19 — Prepared Statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/prepared/): binding UUID/Instant/LocalDate and reusing prepared CQL.
8. [Spring Data Cassandra 4.5 — PrimaryKeyColumn](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/mapping/PrimaryKeyColumn.html): `ordinal`, `PrimaryKeyType`, and `ordering`.
9. [Spring Data Cassandra 4.5 — Ordering](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/cql/Ordering.html): `Ordering.ASCENDING` and `Ordering.DESCENDING`.
10. [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): composite primary keys, entity mapping, `@Table`, `@PrimaryKey`.
11. [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html): `CassandraRepository` and CQL `@Query`.
12. [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): query-first design, partition keys, clustering, and avoiding wide partitions.
13. [Apache Cassandra — TimeWindowCompactionStrategy](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/twcs.html): using TWCS for time-series/TTL workloads under suitable conditions.
