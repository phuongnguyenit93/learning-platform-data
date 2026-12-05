# Time bucketing to bound partition size

In **Apache Cassandra**, rows sharing the same **partition key** belong to one partition. If the partition key consists solely of a device ID, customer ID, or account ID, event data can accumulate into an ever-growing partition. When an application uses **Spring Data Cassandra** via entities, repositories, `CassandraTemplate`, or CQL, the framework does not automatically split partitions: that must be designed into the **partition key** and **query path**.

**Time bucketing** is the technique of including a time interval—such as a day, hour, or month—in the partition key. This splits an entity's data into multiple partitions whose growth is bounded per interval. This lesson in the **Keys and Partitioning** chapter focuses on choosing buckets by query, estimating size, CQL design, handling late-arriving data, and reading/paging across multiple buckets in a distributed model.

## 1. Why does an ID-only partition key easily become a problem?

Suppose a system collects IoT device events. A screen needs to show **the 100 newest events for one device**, occasionally filtered by date range.

An initial table might be designed as follows:

~~~sql
-- Illustrates a choice that easily leads to an ever-growing partition.
CREATE TABLE telemetry_ks.events_by_device (
    device_id   uuid,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    payload_ref text,
    PRIMARY KEY (device_id, occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
~~~

Here, **the partition key is only `device_id`**; `occurred_at` and `event_id` are **clustering columns** used to distinguish and order rows within the partition. Consequently, all events for one device reside in **a single partition** regardless of how many months they span.

~~~text
Partition (device_id=A)
  ├── November events
  ├── October events
  ├── September events
  ├── ...
  └── events from previous years
~~~

A large partition can increase read/write cost, SSTable operations, compaction, streaming, and repair overhead, especially with many tombstones or wide reads. Moreover, the same partition key can create a **hot partition** if device A writes too fast: the replicas holding that partition must absorb a large share of traffic.

Adding `LIMIT 100` does not shrink the number of rows stored in the partition. It only limits the read result. Nor can clustering keys make Cassandra automatically distribute different months across different partitions.

## 2. How does a time bucket change the partition key?

Replace the `device_id` key with **`(device_id, bucket_day)`**, where `bucket_day` is the date derived consistently from the event timestamp.

~~~text
Before bucketing:
  (device A)
     └── all events across many years

After daily bucketing:
  (device A, 2026-11-23) ── Nov 23 events
  (device A, 2026-11-24) ── Nov 24 events
  (device A, 2026-11-25) ── Nov 25 events
~~~

For the same device, each day becomes a distinct partition. If many events are added on Nov 25, that day's partition grows; Nov 26 events are written to a different partition.

**Distinguish the two key layers:**

| Component | Example | Role |
| --- | --- | --- |
| Partition key | `(device_id, bucket_day)` | Groups events for the same device and day; determines distribution token |
| Clustering key | `(occurred_at, event_id)` | Identifies rows and event order inside the partition |
| Full primary key | `(device_id, bucket_day, occurred_at, event_id)` | Uniquely identifies one row in the table |

**A bucket does not mean a new table.** All days still live in the same table; they differ only in partition key value. Replicas are still selected by Cassandra based on the token and the keyspace's replication configuration.

## 3. Designing a CQL table with daily buckets

Scenario: given `device_id`, read events in a day in descending chronological order.

~~~sql
CREATE TABLE telemetry_ks.events_by_device_day (
    device_id   uuid,
    bucket_day  date,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    payload_ref text,
    PRIMARY KEY ((device_id, bucket_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
~~~

The inner parentheses around `(device_id, bucket_day)` indicate a **composite partition key**. If you write:

~~~sql
PRIMARY KEY (device_id, bucket_day, occurred_at, event_id)
~~~

then **only `device_id` is the partition key**; `bucket_day` becomes a clustering column, and the goal of splitting partitions by day **is not achieved**. This is a common data-modeling mistake when transitioning from relational SQL design to Cassandra.

Querying within a single bucket:

~~~sql
SELECT occurred_at, event_id, event_type, payload_ref
FROM telemetry_ks.events_by_device_day
WHERE device_id = ? AND bucket_day = ?
LIMIT 100;
~~~

The `?` placeholders represent bound parameters in a prepared statement. The query supplies **both partition key components**, allowing Cassandra to route to the replicas of that partition. Because the table uses `CLUSTERING ORDER BY (... DESC)`, rows are read in the declared clustering order.

Further filtering a time range within the known partition:

~~~sql
SELECT occurred_at, event_id, event_type
FROM telemetry_ks.events_by_device_day
WHERE device_id = ?
  AND bucket_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT 100;
~~~

A range condition on the first clustering column fits the key model above. Keep in mind that CQL has strict rules on clustering column order and restrictions; you cannot arbitrarily filter by any column and expect Cassandra to handle it like an RDBMS.

## 4. Choosing bucket width based on load and queries

A daily bucket is not always optimal. The narrower the time interval, the less data per partition typically, yet the more partitions must be read for longer queries.

| Bucket | One device's slice per partition | Read cost when viewing 30 days |
| --- | --- | --- |
| **Monthly** | One month of events | May need 1–3 partitions depending on month boundaries |
| **Daily** | One day of events | May need about 30–31 partitions |
| **Hourly** | One hour of events | May need about 720 partitions |
| **15-minute** | 15 minutes of events | May need about 2,880 partitions |

The partition counts above are only **typical upper-bound bucket counts for a time span**, which can vary due to range boundaries, timezones, and empty buckets. Do not read hundreds or thousands of partitions just to display a few events when a wider bucket already satisfies operational limits.

### Estimating expected row count and data size

Let:

- `R`: number of **new rows with distinct primary keys** generated by one device in an average second.
- `T`: number of seconds in one bucket.
- `B`: average bytes/row based on measurements or planning assumptions.

Initial estimation formulas:

~~~text
Rows/bucket ≈ R × T
Size/bucket ≈ rows/bucket × B + overhead
~~~

Hypothetical example: one device produces **360,000 events per day**, averaging **400 bytes** per row for planning purposes.

| Option | Rows/partition if uniform | Estimated payload size |
| --- | ---: | ---: |
| One daily bucket | 360,000 | 144 MB |
| One 6-hour bucket | 90,000 | 36 MB |
| One hourly bucket | 15,000 | 6 MB |

Here MB is **decimal**, excluding metadata, compression, tombstones, temporary SSTables, or operational overhead. This is an **illustrative scenario**, not a hard ceiling or actual required Cassandra footprint.

**Do not plan solely on averages.** If 80% of events concentrate in one peak hour, the peak hourly bucket can hold roughly **288,000 rows** (115.2 MB under the assumption) instead of 15,000 rows. Load skew and worst-case partition size matter far more than the mean.

When finalizing bucket width, measure simultaneously:

1. Maximum rows/partition and p95/p99 percentiles per device type or tenant.
2. Actual bytes/row, payload variance, updates, deletes, and TTL.
3. Peak read/write rate hitting **a single partition**, not just total cluster throughput.
4. The time span the UI or API normally queries.
5. Number of buckets touched per result page and merging capability.
6. Growth over 3, 6, and 12 months plus retention period.

Cassandra has no universal "always-safe MB/partition" threshold for every system; measure against your specific row sizes, query volumes, hardware, version, and compaction strategy.

## 5. Computing buckets consistently on writes

Event time (`occurred_at`) and ingestion time (`received_at`) **can differ**. Before bucketing, decide which timestamp governs grouping.

**If querying by event time:** the bucket is computed from `occurred_at`. An event occurring on the 24th but arriving at the server on the 25th still belongs to the bucket for the 24th. This fits true chronological event history.

**If querying by ingestion time:** you can compute the bucket from `received_at`, provided clustering columns and business logic follow the same convention. Mixing the two calculations between writes and reads can prevent the application from finding records even though they are stored.

Example computing a **UTC** date in Java:

~~~java
Instant occurredAt = event.occurredAt();
LocalDate bucketDay =
    occurredAt.atZone(ZoneOffset.UTC).toLocalDate();
~~~

In production implementations, define the bucket timezone explicitly:

- **UTC:** stable for technical telemetry and cross-region events; compute the UTC date in both writers and readers.
- **Local business date:** use a fixed `ZoneId` per tenant/business rule; carefully test day boundaries and regions with daylight saving time transitions.

For **hourly** buckets, store an unambiguous interval identifier, such as a UTC timestamp truncated to the start of the hour or an epoch-hour integer. Avoid bare "hour 01" because local hours can repeat or vanish during DST changes.

### Key generation during retries and duplicate writes

If the same event is resent, using the same `device_id`, bucket, `occurred_at`, and `event_id` directs the retry to **the exact same primary key** instead of accidentally creating a new row. This is part of key-level idempotency; still verify update/timestamp semantics and related side effects.

Changing the bucket definition for already-written data—such as switching from UTC to another timezone—**changes the partition key**. You must have a compatibility or migration plan; you cannot simply change the bucket function and expect old readers to find historical data.

## 6. Reading a time range across multiple buckets

A query fetching events from **23:50 on Nov 24 to 00:10 on Nov 25** spans two daily partitions:

~~~text
[2026-11-24 23:50, 2026-11-25 00:00) -> bucket_day = 2026-11-24
[2026-11-25 00:00, 2026-11-25 00:10) -> bucket_day = 2026-11-25
~~~

The application layer must determine which buckets intersect `[from, to)`, then query each partition using all partition key components:

~~~sql
-- Run separately per bucket, with from/to adjusted to the range being read.
SELECT occurred_at, event_id, event_type, payload_ref
FROM telemetry_ks.events_by_device_day
WHERE device_id = ?
  AND bucket_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT 100;
~~~

Execution flow:

~~~text
HTTP: /devices/A/events?from=...&to=...&limit=100
   |
   +--> identify days to read per bucket rule
           |
           +--> day 25: query partition (A, 25)
           +--> day 24: query partition (A, 24)
                  |
                  +--> merge and sort by occurred_at, event_id
                           |
                           +--> return up to 100 events
~~~

For "latest events", you can read from the newest bucket to older buckets and stop once enough results are gathered, if bucket order and filter bounds permit. If reading multiple buckets in parallel, you must **merge results by the sort key**; clustering order is **local to each partition** and does not create a global order automatically.

**Avoid inappropriate shortcuts:**

- Querying only by `occurred_at` while omitting `device_id`/`bucket_day` does not match the designed partition key.
- Using `ALLOW FILTERING` to "search all days" usually turns reads into large scans/filters with unpredictable latency.
- Using `IN` across many partition keys does not replace a bounded fan-out read plan; exact support and performance depend on the query shape and Cassandra version.
- Automatically querying every bucket over several years for an interactive UI action indicates misaligned queries and data modeling.

When you need statistics across all devices for a time range, that is a **different query** from one device's history. It may require a dedicated read table, an analytics system, or an index suited to the workload; do not force one table to serve every query.

## 7. Paging when results cross bucket boundaries

Cassandra supports pagination via **paging state** in the appropriate driver/API, while each bucket is a separate partition. When an API returns 100 events per page, distinguish:

1. **Paging within one partition:** the driver can resume reading using the paging state for that query.
2. **Paging across multiple buckets:** the application must track which bucket is currently being read, which buckets are exhausted, and any active paging state.
3. **Paging across parallel partitions/shards:** you need a mechanism tracking each source's state and merging in global order.

Example API response with an **application-defined** continuation token (illustrative, not the driver's internal token format):

~~~json
{
  "items": [
    {"occurredAt": "2026-11-25T09:20:00Z", "eventId": "example-1"}
  ],
  "nextCursor": "<opaque-application-cursor>"
}
~~~

The application cursor can bundle the current bucket, the appropriate continuation token, and filter criteria; it should be encrypted/signed and bound to the exact query rather than left client-editable. Manage cursor expiration and schema/query changes.

**Do not assume `PageRequest.of(50, 100)` equates to instantaneously skipping 5,000 rows** as expected in some SQL engines. CQL paging does not provide cheap random access by offset. Data inserted or deleted during pagination can also keep pages from representing a fixed snapshot; if business logic requires immutable results, design a separate snapshot/checkpoint mechanism.

## 8. Time bucketing alone does not cure hot partitions

Suppose a device emits 200,000 events in 5 minutes. Whether using hourly or daily buckets, **all 5 minutes still land in one partition**, so the current partition can run hot in writes/s or reads/s.

In that case, consider adding a **shard** inside the time bucket:

~~~sql
CREATE TABLE telemetry_ks.events_by_device_day_shard (
    device_id   uuid,
    bucket_day  date,
    shard       smallint,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    PRIMARY KEY ((device_id, bucket_day, shard), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
~~~

Example splitting 200,000 events on the same day roughly evenly across 4 shards:

~~~text
(A, 2026-11-25, 0) -> ~50,000 rows
(A, 2026-11-25, 1) -> ~50,000 rows
(A, 2026-11-25, 2) -> ~50,000 rows
(A, 2026-11-25, 3) -> ~50,000 rows
~~~

If the shard is derived from a stable hash of `event_id`, writers must apply the same rule on retries and readers must know which shards to query. For full-day history queries, readers may need to query **all shards** and merge by `occurred_at` and `event_id`. In return, size and load per partition drop when distribution is reasonably uniform.

There is no "more shards is always better" formula: increasing shards also increases partition/query counts, paging states, and merge cost. Base the count on **measured peak load**, not simply because the cluster has many nodes. RF = 3 stores three replicas of a partition; it does not replace three or four independent shards.

## 9. TTL, late-arriving data, and compaction

Time bucketing **limits how much a partition grows per time interval**; it **does not automatically delete** old partitions. If 30-day retention is required, the application needs its own retention policy, typically using TTL or an appropriate data management mechanism.

Example of a 30-day default TTL for newly written columns in a table (value in seconds):

~~~sql
ALTER TABLE telemetry_ks.events_by_device_day
WITH default_time_to_live = 2592000;
~~~

This is an example of a **write-time** TTL policy, which does not automatically mean "delete exactly 30 days after `occurred_at`." An event occurring on day 01 but written on day 03 can expire later than retention measured from **event time**. If retention must adhere strictly to event time, compute remaining TTL or use a suitable cleanup mechanism and handle already-expired events.

**Late-arriving data:** if the bucket is derived from `occurred_at`, an event arriving on the 26th that occurred on the 24th is written into the partition for the 24th. It still belongs to the accurate event-time history; however, an older bucket's data can keep mutating after the day has "ended".

**Tombstones and compaction:** TTL expiration or deletes can generate tombstones; physical disk space in SSTables is not necessarily reclaimed the instant TTL expires. Read latency and disk usage depend on write patterns, tombstones, compaction, and replica state. For time-series workloads that are largely **append-only, TTL-driven, and rarely receive late writes**, you can evaluate **TimeWindowCompactionStrategy (TWCS)** as an option; verify applicability conditions, version behavior, and real-world characteristics. Nor does TWCS replace partition key selection.

If devices frequently update historical data or events routinely arrive very late, using compaction windows needs careful scrutiny. Never treat "the bucket has closed" as a guarantee that the partition is immutable.

## 10. Mapping time buckets in Spring Data Cassandra

The entity must accurately mirror the primary key declared in CQL. Abbreviated example for `events_by_device_day`; imports, constructors, accessors, and `equals/hashCode` are omitted to focus on annotations:

~~~java
@PrimaryKeyClass
public class EventKey implements Serializable {

    @PrimaryKeyColumn(
        name = "device_id", ordinal = 0, type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(
        name = "bucket_day", ordinal = 1, type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(
        name = "occurred_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID eventId;
}

@Table("events_by_device_day")
public class EventRow {

    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload_ref")
    private String payloadRef;
}
~~~

Core points:

- Both `PARTITIONED` columns form the **composite partition key**. If the Java mapping omits `bucketDay` or mislabels it `CLUSTERED`, it no longer mirrors the table accurately.
- `occurredAt` and `eventId` are clustering columns. `ordinal` and `ordering` must match the order in the CQL schema.
- `bucketDay` computation must happen **before writes**, in a shared domain/mapper layer, rather than guessing ad hoc after querying.
- `CassandraRepository<EventRow, EventKey>` uses the full key for row-level operations; to fetch daily history, a repository query or `CassandraTemplate` must supply the full partition key and appropriate limits.
- For multi-day queries, the service layer must stitch per-bucket queries together. The framework does not automatically turn a cross-partition time-range query into an optimal read path.

Example of a direct query method with the full partition key:

~~~java
public interface EventRepository
        extends CassandraRepository<EventRow, EventKey> {

    @Query("SELECT * FROM events_by_device_day " +
           "WHERE device_id = ?0 AND bucket_day = ?1 LIMIT 100")
    List<EventRow> latestInDay(UUID deviceId, LocalDate bucketDay);
}
~~~

This example assumes Spring Data is configured to access the right keyspace. For tables outside the default keyspace, declare the qualified keyspace in CQL or configure mapping accordingly. Exact pagination and repository/`CassandraTemplate` APIs must match the project's Spring Data and Java Driver versions.

## 11. Example workflow for choosing buckets for a history API

Suppose a feature needs to view events for one device over the last 7 days, 100 events/page; peak expected load is 120,000 events/day/device.

**Step 1 — Lock down the query:** filter exact `device_id`, order `occurred_at DESC, event_id DESC`, time span bounded to 7 days. If there is also a system-wide search by `event_type`, treat that as a separate access pattern.

**Step 2 — Measure volume:** gather events/day and peak hourly rate for the busiest device; measure bytes/row on real payloads. At 120,000 rows/day and an assumed 500 bytes/row, a daily partition holds roughly `60 MB` of logical data before overhead.

**Step 3 — Compare options:** daily buckets create about 7–8 partitions for 7 days, whereas hourly buckets could create 168 partitions. If daily buckets satisfy size, throughput, and latency checks, do not split finer just to be "safe".

**Step 4 — Define key and calendar:** `(device_id, bucket_day)`, standardized on UTC or business timezone. Choose `occurred_at` as the clustering column and `event_id` as the tie-breaker.

**Step 5 — Design bounded fan-out:** the service identifies buckets intersecting the 7 days, reads newest to oldest, and caps queries/buckets per product limits. Support a continuation token when crossing buckets.

**Step 6 — Test boundary conditions:** events at exactly 00:00, late-arriving events, retries, empty days, DST transitions, extra-large buckets, next page right on a bucket boundary, and concurrent writes.

**Step 7 — Monitor in production:** track rows/partition, per-partition load, p95/p99 latency, tombstones, SSTables, and replica sizes; adjust buckets or shards proactively as workload grows.

### Common mistakes

| Mistake | Consequence or fix |
| --- | --- |
| Using `PRIMARY KEY (device_id, bucket_day, occurred_at)` thinking days are partitioned | `bucket_day` is actually a clustering column; need `PRIMARY KEY ((device_id, bucket_day), occurred_at)` |
| Choosing daily buckets yet always reading "all years of history" | Huge fan-out; bound the time span, change access pattern, or add another table/query solution |
| Computing buckets using server local time on writes and UTC on reads | Can hit the wrong partition; standardize timestamps and timezone |
| Assuming a daily bucket always stays below a fixed size | A burst day can still grow huge; measure peaks and consider narrower buckets/shards |
| Thinking `LIMIT` or paging shrinks the partition | They only cap or chunk fetched results; they do not change stored row count |
| Thinking TTL physically frees disk right on expiration day | Disk reclamation depends on tombstones and compaction |
| Raising RF to solve hot partitions | RF adds replicas; it does not split a partition key into independent pieces |

## 12. Self-check

**Question 1.** With `PRIMARY KEY ((account_id, event_month), occurred_at, event_id)`, which key identifies the partition?

**Answer:** The `(account_id, event_month)` pair. The last two columns are clustering columns. Different months for the same account belong to different partitions.

**Question 2.** A device emits 72,000 events/day, uniformly across hours, assuming 600 bytes per row. How many rows and how much data does an hourly partition hold?

**Answer:** `72,000 / 24 = 3,000` rows and roughly `1.8 MB` of data per hourly partition, excluding overhead.

**Question 3.** A user wants the 50 newest events from 23:55 yesterday to 00:05 today with daily buckets. Can you read a single partition?

**Answer:** No, this window intersects two daily buckets. You must query the corresponding partitions, sort/merge results, and return up to 50 rows.

**Question 4.** An event occurs on the 20th but arrives on the 22nd. If the bucket is derived from `occurred_at`, which partition should it go into?

**Answer:** The bucket for the 20th under the agreed timezone. Writers and readers must use the same bucket calculation rule.

**Question 5.** Will switching from daily buckets to hourly buckets definitely eliminate a hot partition caused by 100,000 events arriving within 2 minutes?

**Answer:** No. Those 2 minutes still fall inside a single hourly bucket. You may need additional sharding and fan-out cost evaluation, or write-tier load absorption strategies.

---

**Takeaway:** time bucketing places a time interval into the **partition key**, bounding how long data accumulates in a single partition. Choose bucket width based on **real queries, peak rows/bytes, peak read/write rates, and retention**; at the same time, design bucket lookup, multi-partition querying, pagination, and late-arriving event handling. In Spring Data Cassandra, mapping annotations and repositories must stay consistent with the CQL primary key and the application's bucket calculation rules.
