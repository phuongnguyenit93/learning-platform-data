# Relationship Between Write Patterns, TTL, and Time-Based Compaction Strategies

In **time-series** systems running on Apache Cassandra, choosing `timestamp`, `TTL`, and **TimeWindowCompactionStrategy (TWCS)** cannot be done in isolation. These three decisions are tightly coupled to **data write patterns**, late-arrival delays, partition sizes, expiration times, tombstone scan counts, and SSTable reclamation.

A common misconception is: *“The table is bucketed by day, uses a 7-day TTL, and enables 1-day TWCS, so old day data will be cleanly deleted after exactly 7 days.”* In reality, **event date**, **mutation write timestamp metadata**, **TTL start time**, and **compaction windows** are **different quantities**. Late-arriving data, updates to old rows, mixed TTL durations, and replays with unusual write timestamps can cause SSTables to hold cells with wildly different lifetimes, reducing space reclamation efficiency.

This lesson belongs to the **Time-Series Data** chapter of the **SPRING_DATA_CASSANDRA** module. We will design query-driven schemas, work with Spring Data Cassandra (`@Table`, repositories, `CassandraTemplate`), CQL, and the Java Driver; and then connect **time bucketing**, **TTL**, **tombstones**, **TWCS**, **consistency**, **paging**, and operational metrics.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **event time**, **ingestion time**, **CQL `timestamp` value**, **write timestamp metadata**, and **TTL expiration time**.
2. Design time-series tables with **bucketed partition keys** and **clustering order** aligned to queries.
3. Choose **uniform TTL** or **event-deadline TTL**, understanding their differences under **late arrivals/backfills**.
4. Explain that TWCS groups SSTables into **write-time windows**, rather than reading `occurred_at` or `day_bucket` values directly.
5. Recognize why **out-of-order writes**, mixed TTLs, overwrites, repair/streaming, and very late data can block dropping expired SSTables.
6. Read `TTL()`, `WRITETIME()`, and `system_schema.tables` settings; write integration tests and design bounded benchmarks/monitoring.
7. Use repositories/`Slice` to read pages without confusing page row counts with tombstone scan costs.

> **Core takeaway:** `TWCS` is not an automatic data-deletion timer. It is an **SSTable compaction strategy**, most effective when cells within the same window share relatively uniform ages and expiration times.

## 2. Four Time Concepts to Name Clearly

Suppose a sensor sends an event:
 
~~~json
{
  "deviceId": "3bcff89a-a3ee-4b0d-b4a6-e22999fe6775",
  "eventId": "50f70c6e-992f-4b8c-9163-a669e10ff85d",
  "occurredAt": "2026-11-20T12:00:00Z",
  "temperatureC": 31.25
}
~~~

The event might be generated on Nov 20, yet due to a gateway outage, only sync on Nov 25.

| Concept | Example | Who Determines It? | Purpose |
|---|---|---|---|
| **Event time** | Nov 20 12:00 UTC | Device/domain | Orders history by when the event occurred |
| **Ingestion time** | Nov 25 09:00 UTC | Receiving backend | Tracks lag and ingest-anchored retention |
| **CQL `timestamp`** | `occurred_at`, `ingested_at` values | Application written into columns | Business data, millisecond precision |
| **Write timestamp** | Microseconds attached to cell | Driver/coordinator or `USING TIMESTAMP` | Last-write-wins reconciliation rule |
| **TTL expiration** | After N seconds from mutation application, per TTL mechanics | Cassandra and write statement policy | Transitions data into expired state |

Three measurements are often conflated:

~~~text
event time            2026-11-20 12:00Z
    |
    | 5 days offline
    v
ingestion time        2026-11-25 09:00Z
    |
    | INSERT USING TTL 604800
    v
TTL expiration time   approx 2026-12-02 09:00Z
                      (write/ingest-based retention)
~~~

If the business requires **retaining at most seven days from event occurrence**, Nov 20 data **must not stay alive seven more days from Nov 25**. The application must compute remaining TTL to the business deadline or reject overdue events.

**Another point:** TWCS determines windows from the **write timestamps of data inside SSTables** (per the version's SSTable classification logic), rather than reading `occurred_at` or `day_bucket` columns to assign windows.

## 3. Time-Series Write Patterns Govern Storage Design

At least four write patterns (and related cases) must be distinguished:

| Write Pattern | Characteristics | Consequences for TTL/TWCS |
|---|---|---|
| **Append-only, near real-time** | Each event is a new row; write time tracks event time | Usually favorable for uniform TTL and TWCS |
| **Late arrivals** | Older events received/written hours or days later | Event-time bucket may be old while write timestamp belongs to receive time |
| **Historical backfill** | Importing millions of old events today | Can create SSTables mixing old business age with current write age |
| **Random updates/deletes** | Editing or deleting older rows | Introduces new cell versions/tombstones, overlapping old and new data |
| **Mixed retention** | Some columns TTL 1 day, others 90 days or no TTL | Hard to drop whole SSTables while long-lived cells remain |
| **Replay with explicit write timestamp** | `USING TIMESTAMP` sets past/future metadata | Can skew windows, cause LWW conflicts, and hinder cleanup |

Efficient time-series tables usually favor **append-only writes**, infrequent mutations to old rows, consistent TTL/retention, and queries targeting known partitions. That is a design preference, **not a hard Cassandra constraint**; an app can still write late or mutate rows, provided it accepts the associated costs.

### 3.1. Two Different Retention Policies

**Policy A — retain seven days from write time:**

~~~text
Event occurred on Nov 20.
Cassandra receives it on Nov 25.
7-day TTL on INSERT.
=> TTL expires approx Dec 02.
~~~

**Policy B — retain until seven days after occurrence:**

~~~text
Event occurred on Nov 20 at 12:00.
Deadline = Nov 27 at 12:00.
Backend receives on Nov 25 at 09:00.
Remaining TTL approx 2 days 3 hours.
=> TTL expires near the Nov 27 deadline.
~~~

**Choose policies based on product and legal contracts**, not TWCS convenience. Enforcing strict expiration by event time requires handling device clock drift, spoofed timestamps, extreme delays, and clock skew limits.

## 4. Query-Driven Schema Design: Device and Daily Bucket

API requirement:

~~~text
GET /tenants/{tenantId}/devices/{deviceId}/events
    ?day=2026-11-25
    &pageSize=50

Returns the latest events of one device on one day.
~~~

Schema:

~~~sql
CREATE TABLE telemetry_events_by_device_day (
    tenant_id uuid,
    device_id uuid,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    ingested_at timestamp,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, device_id, day_bucket),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

| Column | Role | Meaning for Time-Series |
|---|---|---|
| `tenant_id` | Partition key | Tenant isolation |
| `device_id` | Partition key | Distribute data by device |
| `day_bucket` | Partition key | Bound rows per device/day |
| `occurred_at` | Clustering DESC | Order history by event time |
| `event_id` | Clustering ASC | Distinguish same-timestamp events |
| `ingested_at` | Regular column | Observe ingest latency |
| `event_type`, `payload` | Regular columns | Written/read payload |

Query:

~~~sql
SELECT occurred_at, event_id, ingested_at, event_type, payload
FROM telemetry_events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND day_bucket = ?;
~~~

**You must supply the full composite partition key.** Never run `SELECT * ... WHERE event_type = ?` to scan freely on this table; filtering by type, tenant, or across all devices at a time needs a separately designed and benchmarked access table/index.

### 4.1. Daily Buckets Are Not Always Small Enough

Suppose a device writes **5,000 events/second**:

~~~text
5,000 events/second × 86,400 seconds
= 432,000,000 events in one day
~~~

One partition/day for this device is **far too large in practical designs** for most systems. Consider hourly/minute buckets or controlled sharding. Conversely, for a sensor sending a few dozen events/day, hourly buckets create excessive tiny partitions and complicate history reads.

**Principle:** choose bucket sizes based on **rows/bytes per partition, latency, payload, TTL, device skew, and queries**, not simply “daily” because the chapter is called “time-series”.

### 4.2. Buckets Do Not Equal Compaction Windows

~~~text
day_bucket = 2026-11-20
    => used for partition routing and querying

SSTable written/flushed on 2026-11-25
    => write timestamps may belong to the Nov 25 window

TWCS config: 1-day window
    => manages SSTable groups by write time
~~~

An event row sits inside partition `day_bucket=Nov 20`, while its write metadata belongs to **the Nov 25 TWCS window** because it arrived late. This is completely normal and not automatically a bug.

## 5. Per-Write TTL vs. Table-Level Default TTL

**TTL (Time To Live)** specifies how many seconds written data stays valid under Cassandra's rules. Once TTL expires, values stop returning as live cells; storage still manages tombstones/expiration metadata until safe reclamation.

### 5.1. Setting TTL on an `INSERT`

~~~sql
INSERT INTO telemetry_events_by_device_day (
    tenant_id, device_id, day_bucket, occurred_at, event_id,
    ingested_at, event_type, payload
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
USING TTL 604800;
~~~

`604800` seconds = 7 days. With this mutation, TTL applies to the **written non-key values** per Cassandra semantics. **Primary keys are not treated like ordinary columns whose TTLs can be changed arbitrarily.** Once data cells expire, the row disappears from query results when no live data remains.

### 5.2. Table-Level Default TTL

When all data in a table shares uniform retention, set:

~~~sql
CREATE TABLE telemetry_events_by_device_day (
    tenant_id uuid,
    device_id uuid,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    ingested_at timestamp,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)
  AND default_time_to_live = 604800;
~~~

`default_time_to_live` prevents forgetting TTL on individual `INSERT`s, yet **does not make retention follow `occurred_at` automatically**. Late-arriving data still risks living seven extra days from write time rather than event date.

When changing default TTL on a live table, evaluate existing data, new updates, tombstone generation, and TTL behavior across Cassandra versions. Never run `ALTER TABLE` in production without a migration plan.

### 5.3. TTL Does Not Mean Instant Physical Deletion

~~~text
INSERT at T0, TTL=1 hour
    |
    v
T0 + 1 hour: data expires logically
    |
    v
Data/tombstones can remain inside SSTables
    |
    v
Compaction conditions met: storage may reclaim space
~~~

A `SELECT` returning no rows **does not prove** data was purged from every SSTable, replica, snapshot, or backup.

## 6. What Is TWCS?

**TimeWindowCompactionStrategy** is a **compaction strategy** suited to many chronological time-series workloads, especially when writes arrive roughly in time order with uniform TTLs.

Core idea:

1. SSTables holding data with **write timestamps** are grouped into **time windows**.
2. Within the **current active window**, Cassandra compacts according to TWCS rules and server version.
3. Once a window closes, its SSTables can be compacted to limit file counts.
4. When every piece of data in an SSTable **has expired** and safety checks pass, dropping **the entire SSTable** can be far cheaper than processing individual tombstones.
5. Mixed-age data, overlaps, repairs/streaming, or late writes can reduce that efficiency.

TWCS **is not a scheduled `DELETE WHERE occurred_at < ...`**. Nor does it sort rows by `occurred_at`: query order is governed by **partition/clustering keys**.

### 6.1. Daily Window Example

~~~text
Write timestamps             TWCS Window
------------------------------------------------
Nov 25 00:00 - 23:59      -> Window W25
Nov 26 00:00 - 23:59      -> Window W26
Nov 27 00:00 - 23:59      -> Window W27

SSTable A: holds only cells in W25
SSTable B: holds only cells in W26

With uniform TTLs:
    A can expire together as a group.
    B expires later.

However:
    SSTable C mixes old W25 cells and new W27 cells
    -> dropping the whole SSTable is blocked by live cells.
~~~

This illustrates the principle. TWCS classifies **SSTables** using write-timestamp metadata (notably the maximum timestamp of data in an SSTable per implementation logic), rather than splitting individual cells into exact per-day files. Thus, **an SSTable mixing cells with widely separated timestamps** complicates retention cleanup.

### 6.2. Configuring TWCS in CQL

~~~sql
CREATE TABLE telemetry_events_by_device_day (
    tenant_id uuid,
    device_id uuid,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    ingested_at timestamp,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)
  AND default_time_to_live = 604800
  AND compaction = {
      'class': 'TimeWindowCompactionStrategy',
      'compaction_window_unit': 'DAYS',
      'compaction_window_size': '1'
  };
~~~

This is an **experimental schema example**, not an optimal parameter set for every workload. Verify against your Cassandra version/distribution and tune window size, TTL, partition size, and compaction throughput from actual measurements.

**Note:** `compaction_window_unit='DAYS'` and `compaction_window_size='1'` define a **one-day compaction window**; they neither force all partitions sharing `day_bucket` into one file nor force TTLs to expire right at midnight.

## 7. Choosing Compaction Windows from TTL and Write Patterns

There is no universal “7-day TTL ⇒ 1-day window” formula, yet these questions guide the choice:

| Question | Consideration |
|---|---|
| Do cells share nearly equal TTLs? | More uniform TTLs make whole-SSTable expiration easier |
| Do writes arrive roughly chronologically by ingest time? | TWCS favors append-only workloads with minimal old updates |
| How late do events arrive? | Backfills/late arrivals cause overlap and window skew |
| Is TTL 1 day, 7 days, or 365 days? | Overly large windows hold data with wide expiration spreads |
| How many SSTables form per day? | Tiny windows create many buckets; balance file counts and overhead |
| Are there frequent deletes/TTL updates on old rows? | Can delay purges and create heavy tombstone scans |
| What is compaction throughput, disk, and repair headroom? | Window size alone cannot cure backlogs or resource starvation |

Validate choices by **benchmarking** with production-like distributions: ingest rates, hot devices, late-event ratios, TTL distributions, payload sizes, update/delete rates, and key queries.

### 7.1. Uniform TTL Enables “Drop Whole SSTable”

Suppose most events are written soon after occurrence with uniform 7-day TTLs, and an SSTable holds mostly cells written on Nov 25:

~~~text
Cell A: written Nov 25 09:00, TTL 7 days -> expires Dec 02 09:00
Cell B: written Nov 25 09:10, TTL 7 days -> expires Dec 02 09:10
Cell C: written Nov 25 10:00, TTL 7 days -> expires Dec 02 10:00

Once all cells expire and safety conditions pass,
the entire SSTable becomes eligible to drop cleanly.
~~~

If that same SSTable contains one non-TTL cell or a 90-day TTL cell, the file cannot be dropped just because 99% expired. That is why **you should not mix wildly different retention periods in the same table/SSTable** without assessing the consequences.

### 7.2. Mixed-Age TTLs Can Keep Data Around Too Long

~~~text
SSTable S:
    99,999 cells with 1-day TTL
    1 cell with 180-day TTL

After day 2:
    nearly all data is logically expired,
    yet SSTable S still holds a cell alive for 180 days.

=> "Drop whole SSTable" cannot run just because 99,999 cells expired.
~~~

Compaction can still process and purge expired data under specific conditions, yet you **lose the main advantage** of dropping whole uniform-age SSTables. If policy keeps metadata longer than payloads, consider **splitting tables** with separate TTL/compaction policies rather than mixing ages in one cell group.

## 8. Late Events: Two Retention Options

An event occurred on Nov 20 and arrives on Nov 25. It writes to the **Nov 20 partition** per `day_bucket=LocalDate(occurred_at)`. Nevertheless, the mutation's default write timestamp metadata belongs to **the Nov 25 write**.

### 8.1. Ingestion-Time Retention

~~~text
occurred_at = Nov 20 12:00
ingested_at = Nov 25 09:00
TTL = 604800 seconds

TTL expires approx Dec 02 09:00,
even though day_bucket remains Nov 20.
~~~

This is valid when the goal is **retain every record for seven days after system ingestion**, rather than “never keep event data older than seven days”.

### 8.2. Event-Time Retention

If policy requires expiration seven days from occurrence:

~~~text
deadline = occurred_at + 7 days
remaining = deadline - trustedIngestionNow

If remaining <= 0:
    skip event or route via separate policy flow.
If remaining > 0:
    write with remaining TTL (seconds), after range validation.
~~~

Use a **trusted backend clock** and validate device-reported event times. Never allow mobile/IoT clients to set `occurred_at=2099` to extend retention indefinitely. When converting `Duration` to whole-second TTLs, specify rounding and tolerance; never use `TTL=0` as a bulk deletion trick without checking server version semantics.

### 8.3. How Does This Choice Affect TWCS?

- **Ingestion-time retention** lets cells written in the same window expire around the same time, which favors TWCS.
- **Event-time retention** gives events of different ages arriving on the same day **different remaining TTLs**. Mixed into one SSTable, expiration times diverge and reduce whole-SSTable drops.
- For very old data, **skipping or backfilling to a separate archive tier** can work better than writing into a short-TTL online table.

Never compromise mandatory retention policies just to make TWCS neat; instead, **split data streams/tables** or run controlled backfills.

## 9. Late Writes vs. Past Write Timestamps Are Two Different Things

There are two ways to backfill old event times:

**A — Write now, keep event time in a column:**

~~~text
occurred_at = Nov 20
write timestamp metadata ≈ Nov 25 (actual write time)
~~~

**B — Write now while forcing write timestamp to event time:**

~~~sql
-- DANGEROUS without a strictly controlled metadata protocol.
INSERT INTO telemetry_events_by_device_day (
    tenant_id, device_id, day_bucket, occurred_at, event_id,
    event_type, payload
) VALUES (?, ?, ?, ?, ?, ?, ?)
USING TIMESTAMP ?;
~~~

In B, `USING TIMESTAMP ?` sets **microsecond** write timestamp metadata from event time (if attempted). This can:

1. Cause the mutation to **lose** to an existing higher-timestamp version of the same cell.
2. Create data whose write timestamp mismatches when the SSTable was flushed.
3. Inject very old/new metadata into SSTable groups, causing **out-of-order writes** and degrading TWCS.
4. Trigger hard-to-diagnose LWW and retention bugs when services replay differently.

**Never automatically reuse `Instant eventTime` as the write timestamp.** The event-time column handles query ordering; the write timestamp handles replica reconciliation. They solve **two completely different problems**.

## 10. Updates/Deletes on Old Data Make TWCS Harder

TWCS suits **immutable, append-mostly data**. When an app mutates an older row:

~~~text
Nov 20: INSERT event E, payload="A"
Nov 25: UPDATE same event E, payload="B"
Nov 27: DELETE payload of E
~~~

Cassandra may end up holding multiple cell versions/tombstones for the same key in SSTables across different windows. Reads must reconcile them by **write timestamp**. SSTables holding older values and newer tombstones may be unable to purge independently until safe.

Consequences:

- Reading older rows touches multiple SSTables or versions.
- Tombstones scanned per query rise even when returning a few live rows.
- Mixing data from widely separated write times prevents dropping whole SSTables.
- TWCS cannot fix hot partitions, update-heavy patterns, or inconsistent TTL designs.

If business rules continuously edit historical data, evaluate **a different storage model**, separate mutable state from immutable time series, or pick another compaction strategy after benchmarking. Never enable TWCS solely because a table has an `occurred_at` column.

### 10.1. Repairs and Streaming Must Also Be Accounted For

Repairs, streaming, rebuilds, or migrations can produce SSTables mixing diverse write timestamps and TTL ages. Certain Cassandra versions/settings mitigate this impact, yet **never assume** compaction preserves ideal window boundaries after those operational events.

Inspect outcomes after backfills/repairs: SSTable counts, SSTable timestamps, compaction backlogs, tombstone scans, and reclaimed disk space.

## 11. Tombstones, `gc_grace_seconds`, and Purge Eligibility

When TTL expires, Cassandra does not simply “null the value and forget it”. Expiration/tombstone metadata prevents replicas from resurrecting older versions. Physical data can persist inside SSTables until compaction and safety checks allow removal.

Three commonly confused settings:

| Setting | Unit | Question It Answers |
|---|---|---|
| `USING TTL 604800` | Seconds | How long is the **live value** retained? |
| `gc_grace_seconds` | Seconds | How long are deletion markers protected for replica synchronization before purge? |
| `compaction_window_size/unit` | Time window | Across which write-timestamp intervals are SSTables grouped/compacted? |

**There is no identity rule** like `gc_grace_seconds = TTL` or `TWCS window = TTL`. They serve different purposes.

### 11.1. Expiration and Cleanup Timeline

~~~text
T0: INSERT payload, 7-day TTL
 |
 | Data is live
 v
T1: TTL expiration reached
 |
 | Payload no longer returned as live value.
 | Expiration/tombstone metadata must still be managed.
 v
T2: Repair/replica state and safety checks evaluated
 |
 | SSTable overlaps and live data checked.
 v
T3: Compaction can purge expired data,
    or even drop whole SSTables when eligible.
~~~

**TWCS does not guarantee T3 happens right at T1.** Compaction lag, SSTables containing longer-lived cells, overlaps, tombstones, and safety rules can delay disk space reclamation.

### 11.2. Why Not Arbitrarily Set `gc_grace_seconds = 0`?

A replica might be offline while deletes/TTLs occur. If tombstones are purged before that replica syncs properly, stale data can return (*zombie data*) in some scenarios.

Therefore:

- `gc_grace_seconds` ties to **repair cadence**, replica health, Cassandra tombstone handling, and compaction strategy.
- Certain workloads/architectures may safely lower grace, but only per **version/distribution-specific guidance** and risk review.
- **Never apply `gc_grace_seconds=0` as a blanket rule** for all TWCS tables.
- Compaction does not replace repair, nor does it purge copies in backups/snapshots.

### 11.3. TWCS Does Not Replace Sensitive-Data Deletion Policies

When legal rules mandate “delete user data immediately”, TTL/TWCS **does not prove** simultaneous physical deletion across all SSTables, replicas, backups, or snapshots. Enforce personal-data policies, backup retention, access controls, and deletion/reconciliation workflows matching real requirements.

## 12. Java: Generating Consistent `day_bucket` Values in UTC

Calculating `day_bucket` inconsistently across services can duplicate records into two partitions if service A uses UTC while service B uses the OS timezone.

A policy-explicit helper:

~~~java
package example.telemetry;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

public final class TimeBuckets {
    private TimeBuckets() {}

    public static LocalDate utcDay(Instant eventTime) {
        if (eventTime == null) {
            throw new IllegalArgumentException("eventTime is required");
        }
        return eventTime.atZone(ZoneOffset.UTC).toLocalDate();
    }
}
~~~

Examples:

~~~text
2026-11-25T23:30:00Z
    UTC day_bucket = 2026-11-25

2026-11-26T06:30:00+07:00
    Same instant, UTC day_bucket = 2026-11-25
~~~

Share the exact same bucket helper across **writes, reads, deletes, and replays**. If the product needs local calendar days, pick a fixed tenant zone with an explicit contract, handle DST where applicable, and never depend on the host's default timezone.

### 12.1. Normalize Event Time Before Building Keys

`Instant` carries nanosecond precision, whereas CQL `timestamp` represents milliseconds. Because `occurred_at` is also a **clustering column**, normalize before creating keys so retries never produce different keys:

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

static Instant normalizeEventTime(Instant original) {
    if (original == null) {
        throw new IllegalArgumentException("event time is required");
    }
    return original.truncatedTo(ChronoUnit.MILLIS);
}
~~~

This is **intentional truncation**. If sub-millisecond nanoseconds must not be lost, design another storage column or reject insufficient precision. `event_id` should remain stable to distinguish same-millisecond events.

## 13. Spring Data Cassandra Entity Mapping

Composite key class:

~~~java
package example.telemetry;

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
public class TelemetryEventKey implements Serializable {
    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "device_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "day_bucket", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate dayBucket;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID eventId;

    public TelemetryEventKey() {}

    public TelemetryEventKey(
            UUID tenantId, UUID deviceId, LocalDate dayBucket,
            Instant occurredAt, UUID eventId) {
        this.tenantId = tenantId;
        this.deviceId = deviceId;
        this.dayBucket = dayBucket;
        this.occurredAt = occurredAt;
        this.eventId = eventId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }
    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID value) { deviceId = value; }
    public LocalDate getDayBucket() { return dayBucket; }
    public void setDayBucket(LocalDate value) { dayBucket = value; }
    public Instant getOccurredAt() { return occurredAt; }
    public void setOccurredAt(Instant value) { occurredAt = value; }
    public UUID getEventId() { return eventId; }
    public void setEventId(UUID value) { eventId = value; }

    @Override
    public boolean equals(Object candidate) {
        if (this == candidate) return true;
        if (!(candidate instanceof TelemetryEventKey)) return false;
        TelemetryEventKey that = (TelemetryEventKey) candidate;
        return Objects.equals(tenantId, that.tenantId)
                && Objects.equals(deviceId, that.deviceId)
                && Objects.equals(dayBucket, that.dayBucket)
                && Objects.equals(occurredAt, that.occurredAt)
                && Objects.equals(eventId, that.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(
                tenantId, deviceId, dayBucket, occurredAt, eventId);
    }
}
~~~

Entity:

~~~java
package example.telemetry;

import java.time.Instant;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("telemetry_events_by_device_day")
public class TelemetryEvent {
    @PrimaryKey
    private TelemetryEventKey id;

    @Column("ingested_at")
    private Instant ingestedAt;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public TelemetryEvent() {}

    public TelemetryEvent(
            TelemetryEventKey id, Instant ingestedAt,
            String eventType, String payload) {
        this.id = id;
        this.ingestedAt = ingestedAt;
        this.eventType = eventType;
        this.payload = payload;
    }

    public TelemetryEventKey getId() { return id; }
    public void setId(TelemetryEventKey value) { id = value; }
    public Instant getIngestedAt() { return ingestedAt; }
    public void setIngestedAt(Instant value) { ingestedAt = value; }
    public String getEventType() { return eventType; }
    public void setEventType(String value) { eventType = value; }
    public String getPayload() { return payload; }
    public void setPayload(String value) { payload = value; }
}
~~~

Both `public` classes belong in **two separate Java files** in the same package. Spring Data mapping describes table data and keys; **it neither enables TWCS automatically nor turns `occurredAt` into a write timestamp**. Manage schemas, compaction, and TTLs via CQL migrations and explicit write options.

## 14. Repository, `CassandraTemplate`, and Paging

Repository for single-bucket reads:

~~~java
package example.telemetry;

import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface TelemetryEventRepository
        extends CassandraRepository<TelemetryEvent, TelemetryEventKey> {

    @Query("SELECT * FROM telemetry_events_by_device_day " +
           "WHERE tenant_id = ?0 AND device_id = ?1 " +
           "AND day_bucket = ?2")
    Slice<TelemetryEvent> findInDay(
            UUID tenantId, UUID deviceId,
            LocalDate dayBucket, Pageable pageable);
}
~~~

Starting and advancing pagination:

~~~java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

Slice<TelemetryEvent> first = repository.findInDay(
        tenantId, deviceId, day,
        CassandraPageRequest.first(50));

if (first.hasNext()) {
    Slice<TelemetryEvent> second = repository.findInDay(
            tenantId, deviceId, day,
            first.nextPageable());
}
~~~

**Never pass `CassandraPageRequest.first(50)` again on page two**, or you restart from the beginning. Never reuse Nov 25's paging state for Nov 24; they are two distinct queries/partitions.

### 14.1. The `CassandraTemplate` Path

`CassandraOperations` can use `Query`/`Criteria` and return a `Slice`:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public Slice<TelemetryEvent> readBucket(
        CassandraOperations operations, UUID tenantId,
        UUID deviceId, LocalDate day, Pageable pageable) {

    Query base = Query.query(
            Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("device_id").is(deviceId))
            .and(Criteria.where("day_bucket").is(day));

    return operations.slice(
            base.pageRequest(pageable), TelemetryEvent.class);
}
~~~

`Query.pageRequest(pageable)` returns a new query carrying the paging state/options; **never discard its return value** when building the request. Queries must still follow valid **key paths**.

### 14.2. Why Small Page Sizes Do Not Cure Tombstone Scans

A partition can hold 50,000 TTL-expired cells and only 20 live cells. To return enough live rows, Cassandra **may still scan many tombstones** even when the client passes `pageSize=20` or `LIMIT 20`.

If p99 is high, check:

- Ratio of expired cells in the queried partitions.
- SSTable counts, overlaps, compaction backlogs, and repairs.
- Overly large time buckets, hot partitions, or late arrivals.
- TTL uniformity and TWCS configuration.

**Pagination controls fetch chunk size**; it neither speeds up compaction nor erases tombstones from disk.

## 15. Writing with Explicit TTL Using the Java Driver

Use prepared CQL when TTL varies per event (e.g., event-time retention). The writer below prepares a `PreparedStatement` once:

~~~java
package example.telemetry;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class TelemetryIngestWriter {
    private final CqlSession session;
    private final PreparedStatement insert;
    private final Clock clock;

    public TelemetryIngestWriter(CqlSession session, Clock clock) {
        this.session = session;
        this.clock = clock;
        this.insert = session.prepare(
                "INSERT INTO telemetry_events_by_device_day " +
                "(tenant_id, device_id, day_bucket, occurred_at, " +
                "event_id, ingested_at, event_type, payload) " +
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?) USING TTL ?");
    }

    public boolean storeWithinEventRetention(
            UUID tenantId, UUID deviceId, UUID eventId,
            Instant eventTime, String eventType, String payload) {

        Instant occurred = normalizeToMillis(eventTime);
        Instant now = clock.instant();
        Instant deadline = occurred.plus(Duration.ofDays(7));

        // Event already expired per policy: do not write to online table.
        if (!deadline.isAfter(now)) {
            return false;
        }

        long remainingSeconds =
                Duration.between(now, deadline).getSeconds();

        if (remainingSeconds <= 0 ||
                remainingSeconds > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Unsupported TTL range");
        }

        LocalDate bucket = TimeBuckets.utcDay(occurred);

        session.execute(insert.bind(
                tenantId, deviceId, bucket, occurred, eventId,
                now, eventType, payload, (int) remainingSeconds));
        return true;
    }

    private static Instant normalizeToMillis(Instant value) {
        return value.truncatedTo(
                java.time.temporal.ChronoUnit.MILLIS);
    }
}
~~~

Assumes `eventId` is stable and inputs are validated. `Duration.getSeconds()` **truncates to whole seconds**. Verify rounding, request latency, server clocks, and TTL bounds of your **Cassandra version** before production use. The snippet demonstrates an explicit policy; **it does not promise millisecond-exact expiration**.

If policy is **ingestion-time** retention, use a fixed TTL or table `default_time_to_live` instead of computing remaining TTL. Never stack overlapping TTL mechanisms without verifying precedence on your server version.

### 15.1. Why Spring Data `repository.save()` Alone Cannot Express Varying TTLs

~~~java
repository.save(event);
~~~

`save` handles entity mapping and persistence; **never assume** TTL will be inferred from `event.getId().getOccurredAt()`. If using Spring Data `InsertOptions`/`UpdateOptions`, verify the API for your dependency version, how TTL applies to written columns, and the resulting CQL behavior on a test cluster.

For per-event calculated TTLs, prepared CQL with `USING TTL ?` makes the policy **explicit**; repositories/`CassandraTemplate` can still serve reads/other CRUD under clean contracts.

### 15.2. Avoiding Unintended TTL Refreshes on Retries

Suppose the same `eventId` and key are rewritten 1 hour later:

- If every retry passes a **fixed 7-day TTL**, TTLs on rewritten cells reset and **extend retention**.
- If policy uses a **fixed event-time deadline**, each retry must recompute **remaining TTL to the same deadline** without generating a new event ID.
- Even then, retrying with a new write timestamp can overwrite concurrent mutations; define idempotency/sequence rules and retry classification cleanly.

For data requiring “never extend TTL after first write”, design an explicit ingestion/deduplication protocol; recomputing `remaining` alone does not prevent every multi-writer race.

## 16. Verifying TTL and Write Timestamps with CQL

After writing an event with a TTL, inspect:

~~~sql
SELECT occurred_at, ingested_at, event_type, payload,
       TTL(payload) AS payload_ttl_seconds,
       WRITETIME(payload) AS payload_write_us
FROM telemetry_events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND day_bucket = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

Interpretation:

| Value | Meaning |
|---|---|
| `occurred_at` | Event CQL `timestamp` |
| `ingested_at` | Backend receive CQL `timestamp` |
| `TTL(payload)` | Remaining TTL seconds of the **live TTL cell** |
| `WRITETIME(payload)` | Write timestamp metadata in **microseconds** of the live cell |

Once `payload` expires or is absent, `TTL(payload)`/`WRITETIME(payload)` are not SSTable tombstone counters. Reading `null` **does not prove** physical space was reclaimed.

### 16.1. Reading Table Config from `system_schema`

~~~sql
SELECT table_name, default_time_to_live,
       gc_grace_seconds, compaction
FROM system_schema.tables
WHERE keyspace_name = 'telemetry_ks'
  AND table_name = 'telemetry_events_by_device_day';
~~~

Inspect the `compaction` map for `TimeWindowCompactionStrategy`, `compaction_window_unit`, and `compaction_window_size`. Replace `telemetry_ks` with your test/app keyspace.

**Never trust Java config files or annotations alone**; inspect the live physical schema. Still, `system_schema.tables` only shows the **applied DDL**, not compaction effectiveness. Effectiveness requires metrics and SSTable statistics over representative workloads.

## 17. Integration Tests: Verify TTL Logic, Never Guess Purge Timing

These tests require a test Cassandra instance with keyspaces/tables provisioned via migrations and isolated fixtures; **never run directly against production**.

### 17.1. Testing TTL Decay Over Time

An integration test can use a short TTL (a few seconds) and verify:

1. `INSERT` with TTL using the full primary key.
2. Right after writing, `TTL(payload)` is positive and does not exceed the configured TTL (allowing a few seconds' tolerance).
3. After expiration within a **polling deadline**, `payload` is no longer live.
4. Distinguish “no longer live” from “physical SSTable deleted”.
5. Use fresh fixtures for separate tests to avoid leftover cells/tombstones from prior runs.

JUnit + Java Driver example verifying **TTL logic**:

~~~java
package example.telemetry;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class TelemetryTtlIntegrationTest {
    @Autowired CqlSession session;

    @Test
    void payloadExpiresButOtherPermanentCellRemains()
            throws InterruptedException {

        UUID tenant = UUID.randomUUID();
        UUID device = UUID.randomUUID();
        UUID event = UUID.randomUUID();
        LocalDate day = LocalDate.of(2026, 11, 25);
        Instant occurred = Instant.parse("2026-11-25T09:00:00Z");

        PreparedStatement insert = session.prepare(
                "INSERT INTO telemetry_events_by_device_day " +
                "(tenant_id, device_id, day_bucket, occurred_at, " +
                "event_id, event_type) " +
                "VALUES (?, ?, ?, ?, ?, ?)");
        session.execute(insert.bind(
                tenant, device, day, occurred, event, "SCAN"));

        PreparedStatement writePayload = session.prepare(
                "UPDATE telemetry_events_by_device_day " +
                "USING TTL 3 SET payload = ? " +
                "WHERE tenant_id = ? AND device_id = ? " +
                "AND day_bucket = ? AND occurred_at = ? AND event_id = ?");
        session.execute(writePayload.bind(
                "short-lived", tenant, device, day, occurred, event));

        PreparedStatement select = session.prepare(
                "SELECT event_type, payload, TTL(payload) AS ttl_s " +
                "FROM telemetry_events_by_device_day " +
                "WHERE tenant_id = ? AND device_id = ? " +
                "AND day_bucket = ? AND occurred_at = ? AND event_id = ?");

        Row initial = session.execute(
                select.bind(tenant, device, day, occurred, event)).one();
        assertNotNull(initial);
        assertEquals("short-lived", initial.getString("payload"));
        assertNotNull(initial.getObject("ttl_s"));

        boolean expired = false;
        long deadline = System.nanoTime()
                + java.util.concurrent.TimeUnit.SECONDS.toNanos(10);

        while (System.nanoTime() < deadline) {
            Row current = session.execute(
                    select.bind(tenant, device, day, occurred, event)).one();

            if (current != null && current.isNull("payload")) {
                assertEquals("SCAN", current.getString("event_type"));
                expired = true;
                break;
            }
            Thread.sleep(200);
        }

        assertTrue(expired, "TTL cell did not expire before test deadline");
    }
}
~~~

**Test prerequisite:** the test table must **not have a default TTL** applying to `event_type` (or the test must override with supported non-TTL writes), otherwise the whole event expires together. Since Section 6 showed an example table with `default_time_to_live=604800`, provision a **test table with identical columns and default TTL = 0** or adjust fixtures to isolate `payload`'s TTL.

Using short `Thread.sleep` inside a polling loop is only for **integration tests**; never use it in service runtime paths. Check Cassandra clocks, TTL version semantics, consistency, and test environment stability if tests flake. In STEP 4, JUnit/Gradle execution has **not yet been run**.

### 17.2. Testing Event-Time Retention and Late Arrivals

Write a test using `Clock.fixed` and two events:

~~~text
now = 2026-11-25T09:00:00Z

Event A:
    occurred_at = 2026-11-25T08:00:00Z
    retention = 7 days
    remaining TTL ≈ 6 days 23 hours

Event B:
    occurred_at = 2026-11-10T08:00:00Z
    retention = 7 days
    remaining TTL < 0
    => writer does not insert into online table
~~~

Verify `TimeBuckets.utcDay` returns the exact UTC date and `eventId` stays unchanged across retries. Test Event A's CQL result on a test cluster; for Event B, confirm the writer returns an “already past retention” status without issuing `INSERT`.

**Do not confuse** using `Clock.fixed` in Java TTL math with Cassandra's real server clock. End-to-end tests must account for configured deadlines/clock skew and acceptable tolerances.

### 17.3. Testing TWCS Is Not a Few-Second Unit Test

A test can confirm DDL enabled `TimeWindowCompactionStrategy`, yet **you cannot conclude the strategy reduces tombstone scans** from a test writing five rows and waiting 3 seconds.

Evaluating TWCS requires benchmarks or staging tests with:

- Many SSTables created through natural flushes/compaction or controlled scenarios.
- Append-only uniform-TTL data compared against mixed-TTL and heavy late-arrival workloads.
- Realistic repairs, streaming, and backfills.
- Measured compaction windows, backlogs, disk usage, read latencies, and tombstone scans.
- Representative replication and consistency settings.

Never force endless manual compactions/flushes in production just to “prove” an academic example.

## 18. Performance Monitoring and Evaluating TWCS Choices

| Metric Group | What to Monitor |
|---|---|
| **Write** | Events/sec, latency, batch size, retries, late-arrival lag, write timeouts |
| **Partition** | Rows/partition, bytes/partition, hot bucket counts, hot devices |
| **Read** | p50/p95/p99, SSTables per read, tombstones scanned, timeouts |
| **TTL** | Expired-cell ratio, TTL distribution, deadline policy violations |
| **Compaction** | SSTable counts, pending tasks/backlog, throughput, disk usage |
| **Repair** | Repair schedule, unavailable replicas, duration replicas missed mutations |
| **Data quality** | Duplicate event IDs, event-time skew, out-of-order ingest, schema mismatches |

Where appropriate tooling exists, `nodetool tablestats` and `nodetool compactionstats` help inspect table/compaction health; exact commands, permissions, and metric names vary by version/distribution. **Never run heavy diagnostic tools in production without operational safeguards.**

### 18.1. Checklist Before Deciding Window Size

Gather real measurements or a representative dataset, then answer:

1. Within each 1-day window, how many SSTables are created and how many compact?
2. Do all cells share a 7-day TTL, or do some columns live 30/90 days?
3. What percentage of events arrive >1 hour / >1 day / >1 week late?
4. Do replays/backfills use `USING TIMESTAMP` metadata in the past?
5. How frequent are updates to old rows?
6. Once TTL expires, how long until disk usage actually drops and why?
7. Which partition queries suffer worst p99 from tombstones?
8. If shrinking the time bucket, how much does multi-partition read cost increase?

**Never pick window size from a fixed ratio of TTL alone**, nor compare purely by stored byte count. Balance write amplification, read amplification, SSTable counts, purgeability, and operations.

## 19. Common Mistakes

| Misconception or Bug | Why It Is Wrong | Fix |
|---|---|---|
| Partitioning by `day_bucket` makes TWCS track event dates | Buckets are keys; TWCS uses write timestamps/SSTables | Separate the three mechanisms |
| A 7-day TTL always counts from `occurred_at` | Mutation TTL does not use event time automatically | Pick ingest retention or compute remaining TTL |
| Enabling TWCS purges disk right on the TTL hour | Purge also depends on compaction, overlap, and safety checks | Monitor disk/repair; never promise fixed purge hours |
| Mixing 1-day and 90-day TTLs in one table is free | SSTables holding long-lived cells cannot drop whole | Separate retention policies when warranted |
| Replaying old data with event time as write timestamp | Causes anomalous LWW and skewed TWCS windows | Keep event time in a column; control metadata |
| Repeated updates/deletes on old rows still suit TWCS | Creates overlapping versions/tombstones across windows | Prefer append-only models or another strategy |
| Setting `gc_grace_seconds` to 0 to save disk | Zombie data risk without safety guarantees | Coordinate repairs and operational procedures |
| `SELECT` returning no payload means physical purge | Tombstones/SSTables/backups still exist | Distinguish logical vs. physical expiration |
| Lowering `pageSize` cures tombstone scans | Storage still scans expired cells | Fix partitioning, TTL, and compaction |
| Using `LIMIT 50` to read all events across a tenant | Missing partition key | Design access tables or orchestrate partitions |
| Using `LocalDate.now()` for event buckets | Fails on late events or timezone differences | Compute from event time using UTC/zone policy |
| Daily buckets for a device emitting millions of rows/day | Oversized/hot partitions | Split by hour/shard and benchmark |
| Using `WRITETIME(payload)` as event history time | Only metadata of the winning live cell | Use event time + clustering key |
| Multi-partition logged batches to write faster | Increases batchlog/coordinator overhead | Bounded-concurrency async writes |

## 20. Practice Exercises

A delivery-fleet monitoring platform collects GPS points:

~~~sql
CREATE TABLE gps_points_by_vehicle_hour (
    tenant_id uuid,
    vehicle_id uuid,
    hour_bucket timestamp,
    recorded_at timestamp,
    point_id uuid,
    latitude double,
    longitude double,
    ingested_at timestamp,
    PRIMARY KEY (
        (tenant_id, vehicle_id, hour_bucket),
        recorded_at, point_id
    )
) WITH CLUSTERING ORDER BY (recorded_at DESC, point_id ASC);
~~~

**Note:** `hour_bucket` here uses `timestamp` and must be truncated to the **start of the UTC hour**, never taking server `Instant.now()` for a late point's bucket. Alternative bucket representations/types are fine as long as writers and readers apply the exact same formula.

### Exercise A — Choosing Retention

Record X has `recorded_at = 2026-11-20T10:00:00Z` and reaches the server at `2026-11-25T12:00:00Z`. Policy retains data for **72 hours from when the vehicle recorded it**.

1. Has the event already expired?
2. Should you run `INSERT USING TTL 259200` on receipt?
3. If not, what should happen to expired data?
4. How does wanting to keep payloads in a long-term historical archive affect the online table's policy?

### Exercise B — Choosing TWCS

One table has a 7-day TTL, millions of near-real-time events/day, and only 0.1% arriving >1 day late; another table stores vehicle dimensions/metadata with **no TTL**.

Explain why you should **separate these into two tables with tailored compaction/retention**, rather than mixing infinite-lifetime dimensions with short-TTL GPS points in one TWCS table.

### Exercise C — Handling Historical Updates

Service A writes a position on Nov 20; Service B amends the payload on Nov 25. Describe:

- Why reads may have to reconcile two versions.
- What happens if Service B passes `USING TIMESTAMP` smaller than A's write timestamp.
- Why frequent edits to old data degrade TWCS efficiency.
- If edit history must be preserved, how to model correction events with stable IDs.

### Exercise D — Observation and Verification CQL

Write:

~~~sql
SELECT default_time_to_live, gc_grace_seconds, compaction
FROM system_schema.tables
WHERE keyspace_name = 'your_keyspace'
  AND table_name = 'gps_points_by_vehicle_hour';

SELECT recorded_at, ingested_at,
       TTL(latitude) AS latitude_ttl_seconds,
       WRITETIME(latitude) AS latitude_write_micros
FROM gps_points_by_vehicle_hour
WHERE tenant_id = ?
  AND vehicle_id = ?
  AND hour_bucket = ?
  AND recorded_at = ?
  AND point_id = ?;
~~~

Answer: Does `TTL(latitude)` tell you `hour_bucket`? Is `WRITETIME(latitude)` equal to `recorded_at`? Once TTL expires, can you conclude the SSTable is gone?

### Exercise E — Multi-Bucket Paging

An API wants the 200 latest GPS points for a vehicle over **two days**. The table is bucketed hourly.

1. Can a single `Slice.nextPageable()` span all `hour_bucket`s?
2. Which partitions must be coordinated, how should they be ordered, and how should cursors be stored?
3. Should you change the schema to daily buckets to cut request counts if a vehicle logs 1,000 points/second?
4. Is a separate access table needed for a “latest vehicle location” screen?

### Self-Check Questions

1. Which timestamp does TWCS use to group SSTables: `occurred_at`, `day_bucket`, or write timestamp metadata?
2. Does TTL automatically start counting from an event-time column?
3. When do mixed TTLs prevent dropping whole SSTables?
4. Why can historical backfills overlap TWCS windows?
5. Is `gc_grace_seconds` the same as `default_time_to_live`?
6. Does TTL expiration mean data vanished from snapshots/backups?
7. Why can rewriting the same event with a fixed TTL extend retention?
8. Should an append-only time-series table continuously update old rows?
9. When are hourly buckets better than daily buckets?
10. Do `Slice`/page sizes eliminate tombstone scans?
11. How do CQL `timestamp` and write timestamp differ in precision and meaning?
12. Why should 7-day TTL data and infinite-lifetime metadata not share one TWCS table?

**Short answers:** (1) write timestamps/SSTables; (2) no; (3) when long-lived cells remain; (4) mixed-age cells share SSTables or create extra versions; (5) no; (6) no; (7) refreshes TTL on rewritten cells; (8) minimize updates to benefit from TWCS; (9) when daily partitions grow too large/hot; (10) no; (11) CQL millisecond value vs. microsecond metadata; (12) loses whole-SSTable expiration drops.

## 21. Pre-Deployment Checklist

- [ ] Defined **event time**, **ingestion time**, **write timestamp**, and **TTL deadline**.
- [ ] Retention policy explicitly states **from write time** or **from event time**.
- [ ] Never conflate `day_bucket` (partition key) with TWCS `compaction_window`.
- [ ] `occurred_at` precision and timezone normalized before building clustering keys.
- [ ] `event_id`/command ID remains stable across retries and replays.
- [ ] Partitions stay small enough for real data, not just named day/hour.
- [ ] Queries supply full partition keys; multi-bucket reads are explicitly coordinated.
- [ ] Default TTL and explicit TTLs align consistently; behavior verified on target Cassandra version.
- [ ] Avoided mixing wildly different retention policies in one SSTable without benchmarks.
- [ ] Overdue events skipped/routed under an explicit policy.
- [ ] Backfills/late arrivals never arbitrarily set `USING TIMESTAMP` to event time.
- [ ] Mutable data separated or evaluated separately where TWCS struggles.
- [ ] Compaction/repair schedule and safe `gc_grace_seconds` policy in place.
- [ ] Never treat TTL/TWCS as instant physical deletion from backups/snapshots.
- [ ] `system_schema.tables` reflects expected TTL and compaction settings.
- [ ] Verified `TTL()`/`WRITETIME()` on regular columns with integration tests.
- [ ] Measured p95/p99, SSTables/read, tombstones scanned, backlogs, and disk usage.
- [ ] Never rely on pagination to fix hot partitions or tombstone-heavy reads.
- [ ] Tests and bounds exist before changing window sizes/TTLs in production.
- [ ] Do not treat Markdown authoring alone as completed academic/CI QA or publication.

## 22. Summary

**Write patterns dictate TTL and TWCS effectiveness.** For **append-only, near-real-time data with uniform TTLs**, TWCS groups SSTables by write time to reclaim expired data cleanly. With **late arrivals, backfills, old updates/deletes, and mixed TTLs**, whole-SSTable drops degrade while tombstone and read amplification costs climb.

Never conflate **event time** with **write timestamp**, **bucket date** with **compaction window**, or **TTL expiration** with **physical deletion**. Choose retention from business requirements, design keys from queries, preserve idempotency, and benchmark on realistic workloads before rolling TWCS into production.

## References

- [Apache Cassandra — TimeWindowCompactionStrategy](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/twcs.html).
- [Apache Cassandra — Compaction](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/index.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
- [Apache Cassandra — CQL Data Manipulation and TTL](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html).
- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/ddl.html).
- [Apache Cassandra — Storage Engine](https://cassandra.apache.org/doc/latest/cassandra/architecture/storage-engine.html).
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/object-mapping.html).
- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Apache Cassandra Java Driver 4 — Prepared Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/prepared/).
