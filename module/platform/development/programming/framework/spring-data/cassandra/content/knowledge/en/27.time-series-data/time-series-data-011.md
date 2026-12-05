# Testing Load Distribution, Timezone Changes, and Day Boundaries

## 1. The Problem: Time-Series Data Can Be “Right on Write” Yet Wrong on Read

An IoT platform ingests temperature readings from thousands of sensors. Each event has an ID, occurrence timestamp, and measured value. The API has two requirements:

- Ingest continuously at high rates without letting one hot sensor bottleneck most of the Cassandra cluster.
- Display data for **one day in the user's timezone**, even when that day spans two UTC days or crosses a daylight saving time (DST) transition.

A design that looks fine on a developer's laptop can still fail in production:

1. Using `LocalDate.now()` in the server's timezone to pick the partition, causing writers in two regions to write into two different buckets.
2. Querying `2026-11-25` by UTC date even though the user wants **Nov 25 in Vietnam**.
3. Reading from `00:00` to `23:59:59`, dropping values with milliseconds from `23:59:59.001` to `23:59:59.999`.
4. Using `plus(Duration.ofDays(1))` to find end-of-day in a DST zone: a transition day can be 23 or 25 hours long.
5. Bucketing by sensor without sharding; one sensor carrying 1,000× the traffic of others creates a hot partition.
6. Testing with uniformly random keys and concluding the cluster is balanced, while the real workload has one tenant or sensor driving 80% of traffic.

**This lesson is about testing those exact properties**, not merely how to create a time-series table.

In the `SPRING_DATA_CASSANDRA` module, we combine **Apache Cassandra**, Spring Data entity mapping, repositories, `CassandraTemplate`, CQL queries, partition keys, consistency levels, paging, and performance observability to make decisions verifiable by tests.

### Learning Outcomes

After this lesson, you can:

- Model time cleanly separating `Instant`, `LocalDate`, `ZoneId`, and bucket keys.
- Design partitions by **sensor + UTC bucket + shard**, identifying the trade-offs of bucket sizing.
- Build local-day queries using half-open `[startInclusive, endExclusive)` ranges and scan the exact overlapping UTC buckets.
- Write tests for normal days, midnight boundaries, DST transitions, user profile timezone changes, and late-arriving events.
- Generate skewed/hot-key workloads to test load distribution, partition sizes, shard counts, read fan-out, and tail latency.
- Verify CQL `timestamp` millisecond precision, duplicate event IDs, paging, consistency, and races during live writes.
- Distinguish client benchmarks, partition-distribution measurements, and cluster fault tolerance—never generalizing from a single `RF=1` test.

> Examples use Java 17, Spring Data Cassandra, and Java Driver 4.x in idiomatic ways. Cluster configuration, driver behavior, and schemas must be verified on **your actual target deployment version**. This lesson has not executed Gradle/Docker or a dedicated Content QA pass.

## 2. Define Time Semantics Before Defining the Partition Key

### 2.1. Four Quantities Often Conflated

| Quantity | Example | Meaning |
| --- | --- | --- |
| **Absolute instant** `Instant` | `2026-11-24T17:30:00Z` | A point on the UTC timeline; suited for `event_at`. |
| **Calendar date** `LocalDate` | `2026-11-25` | A timezone-less date label; meaning depends on the business zone. |
| **Rule-based timezone** `ZoneId` | `Asia/Ho_Chi_Minh`, `Europe/Berlin` | Holds offsets and historical/future offset transition rules. |
| **UTC bucket key** | `2026-11-24` | Partition label derived from `event_at` in UTC, not the user-visible local date. |

The same `Instant` can fall on different calendar dates depending on `ZoneId`:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;

Instant instant = Instant.parse("2026-11-24T17:30:00Z");

System.out.println(instant.atZone(ZoneOffset.UTC).toLocalDate());
// 2026-11-24

System.out.println(
    instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate()
);
// 2026-11-25
```

Cassandra `timestamp` stores an instant (millisecond resolution); **it does not store the original `ZoneId`**. If the application must remember which offset a device sent, store separate metadata. You cannot recover `Asia/Ho_Chi_Minh` or `Europe/Berlin` from a lone `timestamp`.

### 2.2. UTC Is the Storage Convention; Business Timezone Is the Query Convention

In this lesson we choose:

- `event_at`: `Instant` normalized to **milliseconds**.
- `bucket_day`: `event_at` converted to `UTC` and then `LocalDate`.
- `requestedDay`: the date selected by the user on screen.
- `requestedZone`: `ZoneId` of the query context, e.g., `Asia/Ho_Chi_Minh`.
- `startInclusive/endExclusive`: two `Instant`s bounding the entire local day.
- `shard`: deterministic value derived from the event ID, bounded by the configured shard count.

**Benefit:** When a user changes their profile timezone, stored records **never need to move across partitions**. The API simply recomputes the corresponding UTC interval and selects the overlapping UTC buckets.

**Trade-off:** A single local day can overlap two (occasionally more) UTC days. The API must fan out with bounds across the required buckets/shards and merge results. Never assume “one local day = one Cassandra partition”.

### 2.3. Never Substitute Ingest Time for Event Time Accidentally

```text
event_at     = device measured at 23:59:59.900
received_at  = server received at 00:00:02.100 next day
bucket_day   = UTC date of event_at (per chosen policy)
```

If a writer calls `LocalDate.now()`, late events land in the wrong bucket. If business rules deliberately partition by **processing time** instead of event time, that is a distinct design that must be documented and tested separately—never mix both policies in the same table.

## 3. Cassandra Schema by Sensor and UTC Bucket

### 3.1. Lab Keyspace

```sql
-- Only for a single-node lab in datacenter dc1.
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};
```

In production, replication factor must reflect node count, datacenters, and fault-tolerance policy. `RF=1` proves neither `RF=3` read/write quorums nor offline-node scenarios.

### 3.2. Table for Reading One Sensor over a Time Range

```sql
CREATE TABLE IF NOT EXISTS learning.telemetry_by_sensor_utc_day (
    tenant_id uuid,
    sensor_id uuid,
    bucket_day date,
    shard int,
    event_at timestamp,
    event_id uuid,
    event_type text,
    reading double,
    received_at timestamp,
    PRIMARY KEY (
        (tenant_id, sensor_id, bucket_day, shard),
        event_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_at DESC,
    event_id ASC
)
AND default_time_to_live = 0;
```

Breakdown:

| Column | Role | Testing Note |
| --- | --- | --- |
| `tenant_id` | Partition key component | Enforce tenant authorization in the application. |
| `sensor_id` | Partition key component | Never equate a hot sensor's load with average tenant load. |
| `bucket_day` | Partition key component | **UTC date of `event_at`**, not local date. |
| `shard` | Partition key component | Splits one sensor/day across multiple partitions. |
| `event_at` | Clustering key, descending | Orders by occurrence time; CQL `timestamp` has ms precision. |
| `event_id` | Second clustering key | Distinguishes same-ms events; stable ID across retries. |
| `event_type`, `reading` | Payload columns | Measurement and type; never filter arbitrarily with `ALLOW FILTERING`. |
| `received_at` | Ingest metadata | Used to measure lag/late arrivals; does not decide buckets in event-time policies. |

Because boundary tests need exact observation without rows disappearing, the lab table sets `default_time_to_live = 0`. When enabling 7/30/90-day retention, also test TTLs, tombstones, and compaction.

### 3.3. A Valid CQL `INSERT`

```sql
INSERT INTO learning.telemetry_by_sensor_utc_day (
    tenant_id, sensor_id, bucket_day, shard,
    event_at, event_id, event_type, reading, received_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    '2026-11-24',
    0,
    '2026-11-24T17:30:00.000Z',
    33333333-3333-3333-3333-333333333333,
    'TEMPERATURE',
    28.4,
    '2026-11-24T17:30:01.000Z'
);
```

This is **17:30 UTC on Nov 24**, which is **00:30 on Nov 25 in Vietnam**. Hence `bucket_day = '2026-11-24'` is **correct** under the UTC-bucket policy, even though the Nov 25 UI view will display it.

### 3.4. Queries Always Supply the Full Partition Key

```sql
SELECT event_at, event_id, event_type, reading, received_at
FROM learning.telemetry_by_sensor_utc_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND sensor_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-24'
  AND shard = 0
  AND event_at >= '2026-11-24T17:00:00.000Z'
  AND event_at <  '2026-11-25T17:00:00.000Z'
LIMIT 100;
```

This is only **part** of the “Nov 25 in Vietnam” query: you must also query UTC bucket `2026-11-25`, plus any other `shard` values.

**Never omit `bucket_day` or `shard` expecting Cassandra to scan across partitions automatically**. The application must resolve buckets and shard counts upfront, coordinate subqueries, and merge. Querying all sensors in a tenant by day is a **different query pattern** requiring a dedicated read model table.

## 4. A Local Day Is a Half-Open Interval, Not a `23:59:59` Endpoint

### 4.1. The Right Rule

Given `LocalDate day` and `ZoneId zone`:

```java
Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();
```

The query interval is:

\[
[start,\ end)
\]

meaning `event_at >= start` and `event_at < end`.

Thus, an event at **the exact start of the next day** is never double-counted, while an event at `23:59:59.999` of the current day is still included.

### 4.2. Why Not Use `BETWEEN` with End-of-Day?

```sql
-- Not recommended: hardcoded end-of-day easily drops milliseconds.
WHERE event_at >= '2026-11-25T00:00:00Z'
  AND event_at <= '2026-11-25T23:59:59Z';
```

This query is also wrong when the business day uses `Asia/Ho_Chi_Minh` instead of UTC. Instead, compute start/end in `ZoneId`, convert to `Instant`, and bind into CQL using `>=` and `<`.

### 4.3. November 25, 2026 in Vietnam Time

Vietnam uses `Asia/Ho_Chi_Minh` (+07:00 offset at this date). Local-day bounds:

```text
Selected date: 2026-11-25, Asia/Ho_Chi_Minh

Start: 2026-11-25 00:00 +07:00
     = 2026-11-24T17:00:00Z

End:   2026-11-26 00:00 +07:00
     = 2026-11-25T17:00:00Z

UTC range: [2026-11-24T17:00:00Z,
            2026-11-25T17:00:00Z)
```

This single local day intersects **two UTC buckets**: `2026-11-24` and `2026-11-25`.

### 4.4. Diagram of Reading Across a UTC Boundary

```mermaid
flowchart LR
    A["User selects<br/>2026-11-25 in Vietnam"] --> B["ZoneId Asia/Ho_Chi_Minh"]
    B --> C["Compute [Nov 24 17:00Z,<br/>Nov 25 17:00Z)"]
    C --> D["UTC bucket 2026-11-24"]
    C --> E["UTC bucket 2026-11-25"]
    D --> F["Shard 0..N-1<br/>query by PK"]
    E --> F
    F --> G["Merge + sort + filter<br/>by range and event ID"]
```

Shard count and bucket count determine potential subquery fan-out. Therefore, distributing writes via shards must be balanced against **read fan-out**.

## 5. Changing Timezone Does Not Mean Changing the Stored `Instant`

### 5.1. A User Moves from Vietnam to Berlin

An event has:

```text
event_at = 2026-11-24T23:30:00Z
```

Depending on display timezone:

- In `Asia/Ho_Chi_Minh`: `2026-11-25 06:30`, belonging to **Nov 25**.
- In `Europe/Berlin` (standard time): `2026-11-25 00:30`, also belonging to **Nov 25**.
- In `America/Los_Angeles`: falls on **Nov 24** in local time.

**Same exact event**, yet its “on-screen date” shifts by zone. Under the UTC-bucket schema, partition keys **never change**. Data is simply **filtered and presented differently** per the request's `ZoneId`.

### 5.2. Selectable Policies

| Policy | Meaning | What Must Be Tested |
| --- | --- | --- |
| **Read in user's current zone** | Same event can shift local date when user changes profile zone. | After profile zone change, query returns the new day's set without moving rows. |
| **Pin historical zone at event time** | Event retains business date per write-time rule. | Store `source_zone_id`/business date or policy version; reads ignore current profile. |
| **Fixed accounting day** | All tenants close on one designated zone. | Rule reads zone/version from tenant policy, never device/server defaults. |
| **UTC reporting** | Independent of user zone; immune to DST. | Query exact UTC day and label UTC clearly in UI. |

No single policy fits every domain. **Test the chosen contract**, not merely whether code calls `atZone(...)`.

### 5.3. Why Is `ZoneId.systemDefault()` Dangerous?

```java
// WRONG in partition routing under a stable policy:
LocalDate bucket = instant.atZone(
    ZoneId.systemDefault()
).toLocalDate();
```

Results depend on the host: a Vietnam laptop, a UTC pod, and a US build runner can pick different buckets. Never call `TimeZone.setDefault(...)` in parallel integration tests to simulate zones; JVM-global state causes flaky tests.

Pass an explicit parameter instead:

```java
public LocalDate utcBucket(Instant eventAt) {
    return eventAt.atZone(ZoneOffset.UTC).toLocalDate();
}

public LocalDate businessDay(Instant eventAt, ZoneId businessZone) {
    return eventAt.atZone(businessZone).toLocalDate();
}
```

Test by passing different `ZoneId` instances rather than mutating process-wide timezone settings.

## 6. DST: Days Can Be 23 or 25 Hours Long

### 6.1. Daylight Saving Transitions in Berlin

In `Europe/Berlin`, in 2026:

- **2026-03-29** springs forward to DST, so the local day lasts **23 hours**.
- **2026-10-25** falls back to standard time, so the local day lasts **25 hours**.

Those two days **cannot** be expressed as “start of local day + exactly 24 hours”.

| Berlin Date | Start UTC | End UTC (exclusive) | Duration |
| --- | --- | --- | ---: |
| 2026-03-28 | `2026-03-27T23:00:00Z` | `2026-03-28T23:00:00Z` | 24 hours |
| **2026-03-29** | `2026-03-28T23:00:00Z` | `2026-03-29T22:00:00Z` | **23 hours** |
| **2026-10-25** | `2026-10-24T22:00:00Z` | `2026-10-25T23:00:00Z` | **25 hours** |
| 2026-10-26 | `2026-10-25T23:00:00Z` | `2026-10-26T23:00:00Z` | 24 hours |

These timestamps reflect current Java tzdb rules for that zone and year. Whenever national timezone laws change or JDK/tzdb updates, re-verify historical data and policy reproducibility.

### 6.2. Computing Properly Without Adding 24 Hours

```java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId berlin = ZoneId.of("Europe/Berlin");

LocalDate springDay = LocalDate.of(2026, 3, 29);
Instant springStart = springDay.atStartOfDay(berlin).toInstant();
Instant springEnd = springDay.plusDays(1)
    .atStartOfDay(berlin).toInstant();

System.out.println(Duration.between(springStart, springEnd).toHours());
// 23

LocalDate autumnDay = LocalDate.of(2026, 10, 25);
Instant autumnStart = autumnDay.atStartOfDay(berlin).toInstant();
Instant autumnEnd = autumnDay.plusDays(1)
    .atStartOfDay(berlin).toInstant();

System.out.println(Duration.between(autumnStart, autumnEnd).toHours());
// 25
```

Doing `end = start.plus(Duration.ofDays(1))` on either date produces **the wrong boundary** relative to the next local midnight.

### 6.3. Non-Existent or Repeated Local Times

In Berlin:

- `2026-03-29 02:30` is a **non-existent local wall-clock time** because clocks jump from 02:00 to 03:00.
- `2026-10-25 02:30` occurs **twice**, corresponding to two distinct offsets.

Storing `"2026-10-25T02:30"` without a zone/offset is **ambiguous**. To record events accurately, require inputs with offsets or absolute instants:

```text
2026-10-25T02:30:00+02:00 -> 2026-10-25T00:30:00Z
2026-10-25T02:30:00+01:00 -> 2026-10-25T01:30:00Z
```

They share identical local clock text yet represent **two different `Instant`s**. For offsetless local date-time inputs, define an explicit API policy: reject ambiguous/gap inputs or require the caller to specify an offset—never guess silently and lose data.

### 6.4. Query Boundaries Must Never Drop the “Repeated Hour”

Oct 25, 2026 in Berlin must return both `02:30` events above if both occurred that day. Using `[startOfDay(berlin), startOfNextDay(berlin))` over `Instant` captures **both**. Filtering by local string `"02:00"` cannot tell them apart.

## 7. Choosing Shards by Load Rather Than Habit

### 7.1. Why Can Daily Buckets Still Run Hot?

A `(tenant_id, sensor_id, bucket_day)` partition is fine for a sensor emitting 1 event/minute (~1,440 events/day). Yet a sensor sampling thousands of times/second puts millions of events into one day. Consequences:

- One replica set absorbs most writes for that partition.
- Huge partitions slow range reads/paging and raise I/O and compaction times.
- Memory/GC pressure, SSTable reads, and tombstone scans increase.
- A super-hot sensor cannot be “balanced” merely by raising RF or switching `LOCAL_ONE` to `LOCAL_QUORUM`.

Adding `shard` to the **partition key** distributes writes at the expense of read fan-out. For time-series, you can also shrink buckets from **daily to hourly**; measure both partition counts and read patterns.

### 7.2. Shards Must Be Computed Deterministically from Event Identity

```java
package com.example.telemetry;

import java.util.UUID;

public final class StableShard {

    private StableShard() {
    }

    public static int of(UUID eventId, int shardCount) {
        if (eventId == null || shardCount <= 0) {
            throw new IllegalArgumentException(
                "eventId and shardCount must be valid"
            );
        }

        long folded = eventId.getMostSignificantBits()
            ^ eventId.getLeastSignificantBits();

        return (int) Math.floorMod(folded, (long) shardCount);
    }
}
```

This is an illustrative **UUID-bit deterministic** algorithm. It never incorporates pod names, `ThreadLocalRandom` per retry, or round-robin counters into the key. Resending the same `eventId` must always yield **the exact same shard**.

Keep in mind:

- If event IDs have skewed bit patterns, bit-based sharding can skew too; measure on real ID distributions.
- `shardCount` is **part of the routing version**; changing it can send the same event ID to a different shard on replay.
- Test stability across JVMs/languages if producers are polyglot, using fixed test vectors.
- Never use `Math.abs(hash) % N` because `Math.abs(Long.MIN_VALUE)` stays negative.
- `shard` is an application key; Cassandra still hashes the **full partition key** into a token to route to nodes/replicas.

### 7.3. More Shards Are Not Free

| Configuration | Benefit | Read / Operational Cost |
| --- | --- | --- |
| Single `shard=0` | One partition per sensor/day; minimal read fan-out. | Can run hot if sensor writes heavily. |
| `shardCount=4` | Splits sensor/day load across up to 4 partitions. | Full-day queries read up to 4 partitions per UTC bucket. |
| `shardCount=16` | Lowers per-partition write load under uniform hashes. | 16× fan-out; heavier caching, result merging, and deadline pressure. |
| Hourly bucket + fewer shards | Smaller time partitions. | Daily reads touch more buckets; late events hit older buckets. |

**There is no universal “right” shard count.** Choose from events/sec, bytes/event, read distribution, SLAs, and load tests on a production-like cluster.

### 7.4. Increasing Shard Count Requires a Migration Strategy

If on Dec 01 you change `N=4` to `N=8`, old events live across 4 shards while new events use 8 shards. A Nov 30 query must know that day's shard count. If a single day spans both routing versions during a multi-writer rollout, readers must know active versions or run data migration/reconciliation.

Plan explicitly:

1. Routing policy version and effective date/epoch.
2. Ability to read both legacy and new data.
3. Idempotency when old events replay through new code.
4. Producer/consumer rollout synchronization and rollback steps.
5. Tests ensuring zero missed events across deploy boundaries.

If the business requires **one row per event**, you cannot ignore “same ID shifting shards” when changing `N`.

## 8. Java: Planning UTC Buckets for a Local Day

### 8.1. A Planner Independent of the Server Clock

A helper responsible for **translating a business date into an `Instant` interval and overlapping UTC dates**:

```java
package com.example.telemetry.time;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class UtcDayPlanner {

    private UtcDayPlanner() {
    }

    public record Window(
        LocalDate requestedDay,
        ZoneId zone,
        Instant startInclusive,
        Instant endExclusive,
        List<LocalDate> utcBuckets
    ) {
    }

    public static Window forLocalDay(
            LocalDate day, ZoneId zone) {

        Objects.requireNonNull(day, "day");
        Objects.requireNonNull(zone, "zone");

        Instant start = day.atStartOfDay(zone).toInstant();
        Instant end = day.plusDays(1)
            .atStartOfDay(zone).toInstant();

        if (!start.isBefore(end)) {
            // Anomalous boundary from historical zone rules
            // (e.g., skipped calendar day). Requires business policy.
            throw new IllegalArgumentException(
                "Local day has no valid time range"
            );
        }

        LocalDate first = start
            .atZone(ZoneOffset.UTC).toLocalDate();

        LocalDate last = end.minusNanos(1)
            .atZone(ZoneOffset.UTC).toLocalDate();

        List<LocalDate> buckets = new ArrayList<>();
        for (LocalDate cursor = first;
                !cursor.isAfter(last);
                cursor = cursor.plusDays(1)) {
            buckets.add(cursor);
        }

        return new Window(
            day, zone, start, end, List.copyOf(buckets)
        );
    }
}
```

`end.minusNanos(1)` is used solely to find **the last UTC date overlapping the half-open interval**, never as a `<=` CQL bound. Queries still use `event_at < endExclusive` to avoid duplicates and millisecond rounding bugs.

Because zone rules can change historically, the planner guards against local dates with zero duration. In apps that might query a historically skipped calendar day, define an **explicit policy** (return empty, return error, or use an alternate calendar) instead of blindly assuming 24 hours.

### 8.2. Planner Usage Example

```java
var vn = UtcDayPlanner.forLocalDay(
    LocalDate.of(2026, 11, 25),
    ZoneId.of("Asia/Ho_Chi_Minh")
);

System.out.println(vn.startInclusive());
// 2026-11-24T17:00:00Z

System.out.println(vn.endExclusive());
// 2026-11-25T17:00:00Z

System.out.println(vn.utcBuckets());
// [2026-11-24, 2026-11-25]
```

For Berlin DST, `Window` likewise carries exact `start/end` bounds so 23-hour and 25-hour days are covered accurately. **No need to assume every day has 86,400 seconds**.

### 8.3. Guard Bucket Counts on Multi-Day Range Queries

The helper above handles **one local day**. If an API lets start and end dates sit months apart, never materialize every bucket and fire thousands of concurrent queries at once.

Enforce:

- Maximum date span for interactive APIs.
- Maximum `buckets × shards × sensors` per request.
- API-level pagination or offloading to export jobs.
- Concurrency caps and cancellation/deadlines.
- Dedicated aggregated tables for long-range dashboards.

## 9. Java: Resolving Buckets and Precision on Ingest

### 9.1. Immutable Event DTO

```java
package com.example.telemetry.ingest;

import java.time.Instant;
import java.util.UUID;

public record TelemetryEvent(
    UUID tenantId,
    UUID sensorId,
    UUID eventId,
    Instant eventAt,
    String eventType,
    double reading,
    Instant receivedAt
) {
}
```

### 9.2. Centralized Routing Policy

```java
package com.example.telemetry.ingest;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.Objects;

import com.example.telemetry.StableShard;

public final class TelemetryRouting {

    private final int shardCount;

    public TelemetryRouting(int shardCount) {
        if (shardCount <= 0) {
            throw new IllegalArgumentException(
                "shardCount must be positive"
            );
        }
        this.shardCount = shardCount;
    }

    public record Destination(
        LocalDate utcDay,
        int shard,
        Instant cqlEventAt
    ) {
    }

    public Destination forEvent(TelemetryEvent event) {
        Objects.requireNonNull(event, "event");

        if (event.tenantId() == null
                || event.sensorId() == null
                || event.eventId() == null
                || event.eventAt() == null
                || event.receivedAt() == null
                || event.eventType() == null
                || !Double.isFinite(event.reading())) {
            throw new IllegalArgumentException(
                "Invalid required event fields"
            );
        }

        // Cassandra timestamp has millisecond precision.
        Instant normalizedAt = Instant.ofEpochMilli(
            event.eventAt().toEpochMilli()
        );

        LocalDate utcDay = normalizedAt
            .atZone(ZoneOffset.UTC).toLocalDate();

        int shard = StableShard.of(
            event.eventId(), shardCount
        );

        return new Destination(utcDay, shard, normalizedAt);
    }
}
```

Idempotency conditions:

- Retries with the same `eventId` and `eventAt` must produce **the same bucket and shard**.
- If a producer changes `eventAt` or mints a new `eventId` on retry, the system can create **a second row**.
- When two distinct IDs share the same millisecond `eventAt`, clustering key `event_id` separates them.
- Java `Instant` can hold nanoseconds while CQL `timestamp` stores milliseconds; normalize **before computing buckets, deduplicating, and comparing**.
- `reading` uses CQL `double`: fine for ordinary sensor metrics, unsuitable for monetary amounts needing exact decimal precision (use `decimal`/`BigDecimal` when required).
- `receivedAt` measures lag and must not alter `utcDay` under an event-time policy.

### 9.3. Avoid Misreading Source Timezone Strings

If a producer sends:

```json
{
  "occurredAt": "2026-11-25T00:30:00+07:00"
}
```

parse it into the exact `Instant`:

```java
import java.time.OffsetDateTime;

Instant eventAt = OffsetDateTime.parse(
    "2026-11-25T00:30:00+07:00"
).toInstant();

// 2026-11-24T17:30:00Z
```

Never slice `"2026-11-25"` out of the string to route into a UTC bucket. If a producer sends only a `LocalDateTime` lacking offset/`ZoneId`, the API must apply an explicit zone policy or reject it because a reliable `Instant` cannot be inferred.

## 10. Spring Data Cassandra: Entity Mapping Preserving Key Semantics

### 10.1. Entity with Composite Partition Key and Clustering

```java
package com.example.telemetry.entity;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("telemetry_by_sensor_utc_day")
public class TelemetryRow {

    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "sensor_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private UUID sensorId;

    @PrimaryKeyColumn(
        name = "bucket_day", ordinal = 2,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(
        name = "shard", ordinal = 3,
        type = PrimaryKeyType.PARTITIONED)
    private Integer shard;

    @PrimaryKeyColumn(
        name = "event_at", ordinal = 0,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant eventAt;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 1,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING)
    private UUID eventId;

    @Column("event_type")
    private String eventType;

    private Double reading;

    @Column("received_at")
    private Instant receivedAt;

    protected TelemetryRow() {
    }

    public TelemetryRow(
            UUID tenantId, UUID sensorId,
            LocalDate bucketDay, int shard,
            Instant eventAt, UUID eventId,
            String eventType, double reading,
            Instant receivedAt) {
        this.tenantId = tenantId;
        this.sensorId = sensorId;
        this.bucketDay = bucketDay;
        this.shard = shard;
        this.eventAt = eventAt;
        this.eventId = eventId;
        this.eventType = eventType;
        this.reading = reading;
        this.receivedAt = receivedAt;
    }

    public UUID getTenantId() { return tenantId; }
    public UUID getSensorId() { return sensorId; }
    public LocalDate getBucketDay() { return bucketDay; }
    public Integer getShard() { return shard; }
    public Instant getEventAt() { return eventAt; }
    public UUID getEventId() { return eventId; }
    public String getEventType() { return eventType; }
    public Double getReading() { return reading; }
    public Instant getReceivedAt() { return receivedAt; }
}
```

Remember that entity mapping only reflects the designed keys; annotations **do not automatically guarantee load distribution**. If a writer computes `bucketDay` from the server timezone or picks the wrong `shard`, Spring Data still writes a schema-valid row that violates the business model.

### 10.2. Persisting via `CassandraTemplate`

```java
package com.example.telemetry.ingest;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.stereotype.Service;

import com.example.telemetry.entity.TelemetryRow;

@Service
public class TelemetryWriter {

    private final CassandraTemplate template;
    private final TelemetryRouting routing;

    public TelemetryWriter(
            CassandraTemplate template,
            TelemetryRouting routing) {
        this.template = template;
        this.routing = routing;
    }

    public void insert(TelemetryEvent event) {
        TelemetryRouting.Destination dest =
            routing.forEvent(event);

        TelemetryRow row = new TelemetryRow(
            event.tenantId(), event.sensorId(),
            dest.utcDay(), dest.shard(),
            dest.cqlEventAt(), event.eventId(),
            event.eventType(), event.reading(),
            event.receivedAt()
        );

        template.insert(row);
    }
}
```

`TelemetryRouting` should be wired as a Spring bean configured with the tenant/sensor shard policy. This snippet omits bean configuration, authorization checks, and retries, which belong in the full application.

**Warning:** plain `template.insert(row)` does not mean “insert only if the event does not exist yet”. Cassandra writes have upsert semantics by primary key; when you must reject the same ID with a different payload, use `INSERT ... IF NOT EXISTS`/LWT or ingestion-layer deduplication and measure its cost.

### 10.3. `MapId` Repository for Entity Access

```java
package com.example.telemetry.repository;

import org.springframework.data.cassandra.core.mapping.MapId;
import org.springframework.data.cassandra.repository.CassandraRepository;

import com.example.telemetry.entity.TelemetryRow;

public interface TelemetryRepository
        extends CassandraRepository<TelemetryRow, MapId> {
}
```

When `@PrimaryKeyColumn` fields sit directly on the entity, `MapId` is one way to represent the multi-part ID. Any repository method omitting part of the partition key or attempting a cross-bucket scan requires revisiting the query pattern rather than tweaking derived query names.

## 11. Querying a Local Day Across Multiple UTC Buckets and Shards

### 11.1. CQL Template for One Bucket/Shard

```sql
SELECT event_at, event_id, event_type, reading, received_at
FROM learning.telemetry_by_sensor_utc_day
WHERE tenant_id = ?
  AND sensor_id = ?
  AND bucket_day = ?
  AND shard = ?
  AND event_at >= ?
  AND event_at < ?;
```

The `?` placeholders bind in order: `tenantId`, `sensorId`, `utcDay`, `shard`, `startInstant`, `endInstant`.

Because the query provides the full partition key, Cassandra uses a clustering range scan without `ALLOW FILTERING`.

### 11.2. Prepared Query Using Java Driver 4.x

```java
package com.example.telemetry.query;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class TelemetryRangeGateway {

    private final CqlSession session;
    private final PreparedStatement range;

    public TelemetryRangeGateway(CqlSession session) {
        this.session = session;
        this.range = session.prepare(
            "SELECT event_at, event_id, event_type, reading, received_at " +
            "FROM learning.telemetry_by_sensor_utc_day " +
            "WHERE tenant_id = ? AND sensor_id = ? " +
            "AND bucket_day = ? AND shard = ? " +
            "AND event_at >= ? AND event_at < ?"
        );
    }

    public BoundStatement boundRange(
            UUID tenantId, UUID sensorId,
            LocalDate utcDay, int shard,
            Instant start, Instant end) {

        return range.bind(
            tenantId, sensorId, utcDay, shard, start, end
        )
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setPageSize(100)
        .setIdempotent(true);
    }
}
```

`LOCAL_QUORUM` and `pageSize(100)` are illustrative; pick values based on RF/CL/SLOs and real load characteristics. A single successful query may still require **multiple page fetches** to exhaust the range; one `ResultSet` page or `AsyncResultSet.currentPage()` is not automatically the full partition.

### 11.3. Query Planning Rules

```text
Input:
  tenantId
  sensorId
  requestedDay = 2026-11-25
  requestedZone = Asia/Ho_Chi_Minh
  shardCount = 4

Planner:
  start = 2026-11-24T17:00:00Z
  end   = 2026-11-25T17:00:00Z
  UTC buckets = {2026-11-24, 2026-11-25}

Subqueries:
  (bucket24, shard0..3) -> 4 queries
  (bucket25, shard0..3) -> 4 queries

Total possible queries = 2 buckets * 4 shards = 8
```

Never fire all 8 queries unconditionally at once without controls: enforce per-tenant in-flight caps, HTTP deadlines, sensor ID limits, and bucket caps. For a dashboard scanning thousands of sensors, fan-out can reach tens of thousands of queries—build a rollup or query-specific read table instead.

## 12. Unit Testing Time Logic: Fast, Deterministic, No Database Needed

### 12.1. Fixture Design Principles

A good test **never reads current wall-clock time** to compute expected outputs. Use fixed `Instant.parse(...)` and `LocalDate.of(...)` literals, and specify `ZoneId` explicitly.

Essential edge points:

- Just before UTC midnight: `23:59:59.999Z`.
- Exact UTC midnight: `00:00:00.000Z`.
- Just before Vietnam local midnight: `16:59:59.999Z`.
- Exact Vietnam local midnight: `17:00:00.000Z`.
- Berlin spring DST transition day: 2026-03-29.
- Berlin autumn standard-time transition day: 2026-10-25.
- User changes `ZoneId` while `eventAt`/UTC bucket remain constant.
- Events carrying nanoseconds where Cassandra `timestamp` keeps milliseconds.
- Late events where `receivedAt` does not move the bucket away from `eventAt`.

### 12.2. JUnit 5: Vietnam Day Crossing Two UTC Buckets

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.example.telemetry.time.UtcDayPlanner;

class UtcDayPlannerTest {

    @Test
    void vietnameseDayCrossesTwoUtcDateBuckets() {
        var window = UtcDayPlanner.forLocalDay(
            LocalDate.of(2026, 11, 25),
            ZoneId.of("Asia/Ho_Chi_Minh")
        );

        assertEquals(
            Instant.parse("2026-11-24T17:00:00Z"),
            window.startInclusive()
        );
        assertEquals(
            Instant.parse("2026-11-25T17:00:00Z"),
            window.endExclusive()
        );
        assertEquals(
            List.of(
                LocalDate.of(2026, 11, 24),
                LocalDate.of(2026, 11, 25)
            ),
            window.utcBuckets()
        );
    }

    @Test
    void endIsExclusiveAndBoundaryBelongsToNextDay() {
        var day25 = UtcDayPlanner.forLocalDay(
            LocalDate.of(2026, 11, 25),
            ZoneId.of("Asia/Ho_Chi_Minh")
        );

        Instant before = Instant.parse(
            "2026-11-25T16:59:59.999Z"
        );
        Instant boundary = Instant.parse(
            "2026-11-25T17:00:00.000Z"
        );

        assertTrue(!before.isBefore(day25.startInclusive())
            && before.isBefore(day25.endExclusive()));

        assertFalse(boundary.isBefore(day25.endExclusive()));
        assertEquals(
            boundary,
            UtcDayPlanner.forLocalDay(
                LocalDate.of(2026, 11, 26),
                ZoneId.of("Asia/Ho_Chi_Minh")
            ).startInclusive()
        );
    }
}
```

With the same test style, verify adjacent days have zero gaps and zero overlaps:

```text
end(day D, zone Z) == start(day D+1, zone Z)
```

This invariant holds for `atStartOfDay` across normal days even with DST; for local dates completely skipped by historical timezone changes, apply your explicitly defined policy.

### 12.3. JUnit 5: Testing 23/25-Hour Berlin Days

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

import org.junit.jupiter.api.Test;

import com.example.telemetry.time.UtcDayPlanner;

class DstWindowTest {

    private final ZoneId berlin = ZoneId.of("Europe/Berlin");

    @Test
    void springForwardDayHas23Hours() {
        var w = UtcDayPlanner.forLocalDay(
            LocalDate.of(2026, 3, 29), berlin
        );

        assertEquals(
            Instant.parse("2026-03-28T23:00:00Z"),
            w.startInclusive()
        );
        assertEquals(
            Instant.parse("2026-03-29T22:00:00Z"),
            w.endExclusive()
        );
        assertEquals(
            23,
            Duration.between(
                w.startInclusive(), w.endExclusive()
            ).toHours()
        );
    }

    @Test
    void fallBackDayHas25Hours() {
        var w = UtcDayPlanner.forLocalDay(
            LocalDate.of(2026, 10, 25), berlin
        );

        assertEquals(
            Instant.parse("2026-10-24T22:00:00Z"),
            w.startInclusive()
        );
        assertEquals(
            Instant.parse("2026-10-25T23:00:00Z"),
            w.endExclusive()
        );
        assertEquals(
            25,
            Duration.between(
                w.startInclusive(), w.endExclusive()
            ).toHours()
        );
    }
}
```

Keep these DST tests as **regression tests** across JDK/tzdb upgrades or business timezone policy changes.

## 13. Testing Non-Existent and Repeated Local Times

### 13.1. Check Valid Offsets Before Parsing into `Instant`

If an API accepts a `LocalDateTime` plus a zone name, check whether that local time is valid and unambiguous. When clocks spring forward, certain local minutes **never exist**; when clocks fall back, the same minute occurs **twice**.

```java
package com.example.telemetry.time;

import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

public final class LocalTimeValidator {

    private LocalTimeValidator() {
    }

    public static ZoneOffset requireUnambiguous(
            LocalDateTime local, ZoneId zone) {

        List<ZoneOffset> offsets =
            zone.getRules().getValidOffsets(local);

        if (offsets.isEmpty()) {
            throw new IllegalArgumentException(
                "Local time does not exist due to timezone transition"
            );
        }

        if (offsets.size() > 1) {
            throw new IllegalArgumentException(
                "Ambiguous local time: specific offset required"
            );
        }

        return offsets.get(0);
    }
}
```

When only one valid offset exists, convert via `local.atOffset(offset).toInstant()`. When two offsets exist, the caller must **choose an offset** or send an `OffsetDateTime`; never silently pick the first occurrence.

### 13.2. Testing Gaps and Overlaps

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.Instant;
import java.util.List;

import org.junit.jupiter.api.Test;

class AmbiguousLocalTimeTest {

    private final ZoneId berlin = ZoneId.of("Europe/Berlin");

    @Test
    void springGapHasNoValidOffset() {
        var local = LocalDateTime.of(2026, 3, 29, 2, 30);
        assertTrue(berlin.getRules()
            .getValidOffsets(local).isEmpty());
    }

    @Test
    void autumnOverlapHasTwoValidOffsets() {
        var local = LocalDateTime.of(2026, 10, 25, 2, 30);
        var offsets = berlin.getRules().getValidOffsets(local);

        assertEquals(2, offsets.size());

        List<Instant> instants = offsets.stream()
            .map(offset -> local.atOffset(offset).toInstant())
            .toList();

        assertEquals(
            List.of(
                Instant.parse("2026-10-25T00:30:00Z"),
                Instant.parse("2026-10-25T01:30:00Z")
            ),
            instants
        );
    }
}
```

Tests must verify not only row counts, but also that **two distinct `Instant`s** are persisted under the same Berlin business date without getting deduplicated due to sharing `"02:30"`.

### 13.3. Testing a Non-DST Timezone

`Asia/Ho_Chi_Minh` has no DST in 2026. Yet never extrapolate from that that all `ZoneId`s or all historical years have 24-hour days.

```java
var zone = ZoneId.of("Asia/Ho_Chi_Minh");
var window = UtcDayPlanner.forLocalDay(
    LocalDate.of(2026, 11, 25), zone
);

assertEquals(
    24,
    java.time.Duration.between(
        window.startInclusive(), window.endExclusive()
    ).toHours()
);
```

Vietnam tests check **UTC date shifts**; Berlin tests check **DST**. These are two very different classes of bugs.

## 14. Testing User `ZoneId` Changes and Historical Policies

### 14.1. Profile Timezone Changes Do Not Alter Cassandra Keys

Suppose an event has:

```text
event_at     = 2026-11-25T02:00:00.000Z
bucket_day   = 2026-11-25
shard        = 2
event_id     = E
```

When the user switches zones from `Asia/Ho_Chi_Minh` to `America/Los_Angeles`:

- In Vietnam, the event falls on **Nov 25**.
- In Los Angeles (PST at that date), the event falls on **Nov 24**.
- Stored `bucket_day` and `shard` **do not change**.
- Querying Nov 25 recomputes the UTC window under the new zone and no longer includes E.
- Querying Nov 24 under the new zone now includes E.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.LocalDate;

Instant at = Instant.parse("2026-11-25T02:00:00Z");

assertEquals(
    LocalDate.of(2026, 11, 25),
    at.atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate()
);
assertEquals(
    LocalDate.of(2026, 11, 24),
    at.atZone(ZoneId.of("America/Los_Angeles")).toLocalDate()
);
assertEquals(
    LocalDate.of(2026, 11, 25),
    at.atZone(ZoneOffset.UTC).toLocalDate()
);
```

### 14.2. Keep the Zone Fixed Within One Pagination Session

A subtle bug:

```text
Page 1: user zone = Asia/Ho_Chi_Minh
  -> [Nov 24 17:00Z, Nov 25 17:00Z)

User updates profile zone.

Page 2: user zone = America/Los_Angeles
  -> completely different UTC range
```

If the cursor carries only `page=2` without preserving **zone, `requestedDay`, time range, and routing version**, consecutive pages skip or duplicate events.

Safe policy:

1. Snapshot `requestedDay`, `ZoneId`, `start/end`, and shard policy at the start of the query.
2. Bind cursors to query identity and authorization context.
3. To apply a new zone, start **a new query** rather than reusing an old paging state.
4. Never trust client-supplied zones/cursors unchecked; sign tokens and enforce TTLs.
5. Cursors do not create an immutable snapshot; live inserts/TTLs between pages can still change results.

### 14.3. When Historical Stability Across `tzdb` Updates Is Required

`ZoneId` embeds timezone rules from the runtime `tzdb`. Governments occasionally alter offset laws; upgrading the JDK/`tzdb` can shift past or future conversions.

If accounting/legal reports must be reproducible:

- Decide whether business dates are **frozen at event time** or always recomputed under current rules.
- If frozen, store `business_date`, `business_zone_id`, and policy version in an appropriate read model.
- Never alter an event's UTC partition just because a profile zone changed.
- Run regression tests against fixed `Instant`s whenever upgrading JDK/`tzdb`.
- Maintain migration/reconciliation plans if laws change calendar boundaries.

A raw offset like `+07:00` **does not replace** a named `ZoneId` with historical transition rules; an offset only describes one instant.

## 15. Testing 00:00, Nanoseconds, and Late Arrivals

### 15.1. Four Instants Around Vietnam Local Midnight

| Event UTC | Vietnam Time | In Nov 25 Query? | UTC Bucket |
| --- | --- | --- | --- |
| `2026-11-24T16:59:59.999Z` | Nov 24 23:59:59.999 | No | 2026-11-24 |
| `2026-11-24T17:00:00.000Z` | Nov 25 00:00:00.000 | **Yes** | 2026-11-24 |
| `2026-11-25T16:59:59.999Z` | Nov 25 23:59:59.999 | **Yes** | 2026-11-25 |
| `2026-11-25T17:00:00.000Z` | Nov 26 00:00:00.000 | No | 2026-11-25 |

A lone query `WHERE bucket_day = '2026-11-25'` **does not** return all of Nov 25 in Vietnam.

### 15.2. Precision of Cassandra `timestamp`

`Instant` holds nanoseconds while CQL `timestamp` uses milliseconds. Two values:

```text
2026-11-25T00:00:00.123456789Z
2026-11-25T00:00:00.123999999Z
```

both serialize as `2026-11-25T00:00:00.123Z` once normalized to milliseconds.

Therefore:

- Normalize `eventAt` before building keys, deduplicating, or constructing query bounds.
- Keep `event_id` to distinguish distinct events sharing a millisecond.
- Never rely on nanosecond differences to assume two events have distinct clustering keys when `event_id` also collides.
- Test pre-Unix-epoch timestamps if your domain handles historical dates.
- Use the exact same truncation/rounding policy across all writers and read cursors.

### 15.3. Separating Event Time from Ingestion Time

```text
eventAt    = 2026-11-24T23:59:59.999Z
receivedAt = 2026-11-25T00:00:10.000Z
bucketDay  = 2026-11-24
```

The event arrives 10 seconds late yet still writes into UTC bucket `2026-11-24`. Test writers across midnight and verify `bucketDay` matches `eventAt`, **not `receivedAt`**.

For events backfilled days later, `receivedAt` reflects today while the event-time bucket remains historical. If the table uses TTL, write-based TTL does not start at `eventAt` automatically.

### 15.4. Replay Does Not Automatically Mean Unique Insert

Sharing `eventId`, `eventAt`, and routing version targets the same primary key on retry; still, ordinary Cassandra `INSERT` is an upsert. Replaying with a modified payload overwrites values via write timestamp/LWW. When an ID must stay immutable, use conditional inserts/ingest deduplication and assert `[applied]`.

## 16. Load Distribution Metrics: Counting Partitions, Measuring Replicas, and Measuring Reads

### 16.1. Three Measurement Layers

**Application layer:**

- Event counts per tenant/sensor/UTC bucket/shard.
- Partition bytes and rows; write throughput on hot keys.
- p50/p95/p99/max events per partition.
- Number of `UTC buckets × shards` read per business day.

**Cassandra layer:**

- Token placement of the full partition key around the ring and replica placement per RF.
- Node CPU, GC, disk/network, read/write latency, pending compactions.
- Hot partitions even when per-node disk usage looks balanced.
- Tombstone scans, SSTable reads, and replica timeouts.

**Service layer:**

- In-flight driver requests, queue depths, bounded concurrency.
- Read/write p95/p99, error rates, retry counts.
- Subqueries per UI page, merge cost, memory/cursor sizes.

Never conclude a cluster is balanced merely because a Java partition histogram looks smooth; token/replica topology and RF govern which nodes do the work. Conversely, equal disk usage across nodes does not prove no hot keys exist.

### 16.2. Metrics to Collect

From `Map<PartitionKey, Long>` event counts:

- `distinctPartitionCount`.
- `maxPartitionEvents` and `p95/p99PartitionEvents`.
- `max / average`, and share of events landing in the hottest 1% of partitions.
- Per-shard histogram for **the hottest sensor**.
- Write rates over 1-minute/5-minute windows instead of daily totals alone.
- Read fan-out and p99 as shard count grows.

More shards spread writes, while also multiplying the streams daily queries must read—measure both sides.

### 16.3. Estimate Before Benchmarking

One sensor at `1,000 events/s` over 24 hours produces **86,400,000 events/day**. With ~300-byte application payloads, raw payload alone exceeds 25 GB/day **before replication, SSTable overhead, and compaction**. That immediately signals the need for hourly buckets and multiple shards, rather than defaulting to one daily partition.

This is an illustrative calculation, **not a Cassandra storage benchmark**. Real footprints depend on compression, data types, indexes, RF, and compaction.

## 17. Generating Reproducible Skewed Workloads

### 17.1. One Hot Sensor Driving 80% of Traffic

The generator below uses deterministic IDs across 100,000 events, with 80,000 belonging to one sensor and the rest spread across 500 sensors.

```java
package com.example.telemetry.load;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

import com.example.telemetry.StableShard;

public final class SkewedFixture {

    public record Partition(
        UUID tenantId,
        UUID sensorId,
        LocalDate utcDay,
        int shard
    ) {
    }

    private static UUID stableId(String text) {
        return UUID.nameUUIDFromBytes(
            text.getBytes(StandardCharsets.UTF_8)
        );
    }

    public static Map<Partition, Long> build(
            int eventCount, int hotPercent, int shards) {

        if (eventCount < 0 || hotPercent < 0
                || hotPercent > 100 || shards <= 0) {
            throw new IllegalArgumentException("Invalid fixture");
        }

        UUID tenant = stableId("tenant-A");
        UUID hotSensor = stableId("sensor-HOT");
        Instant start = Instant.parse(
            "2026-11-25T00:00:00Z"
        );

        Map<Partition, Long> counts = new HashMap<>();
        int hotCount = (int) (
            (long) eventCount * hotPercent / 100L
        );

        for (int i = 0; i < eventCount; i++) {
            UUID sensor = i < hotCount
                ? hotSensor
                : stableId("sensor-" + (i % 500));

            UUID eventId = stableId("event-" + i);

            long msIntoDay =
                Math.floorMod(i * 7919L, 86_400_000L);

            Instant eventAt =
                start.plusMillis(msIntoDay);

            Partition key = new Partition(
                tenant,
                sensor,
                eventAt.atZone(ZoneOffset.UTC).toLocalDate(),
                StableShard.of(eventId, shards)
            );

            counts.merge(key, 1L, Long::sum);
        }

        return counts;
    }
}
```

This fixture creates intentional skew; do not claim it represents all production distributions. Supplement with anonymized real inputs for IDs with uneven entropy.

### 17.2. Testing Hot Sensor Spread Across 8 Shards

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import com.example.telemetry.load.SkewedFixture;

class ShardDistributionTest {

    @Test
    void hotSensorShouldSpreadAcrossEightShards() {
        var counts = SkewedFixture.build(100_000, 80, 8);

        UUID hot = UUID.nameUUIDFromBytes(
            "sensor-HOT".getBytes(StandardCharsets.UTF_8)
        );

        long total = counts.entrySet().stream()
            .filter(e -> e.getKey().sensorId().equals(hot))
            .mapToLong(Map.Entry::getValue)
            .sum();

        long largest = counts.entrySet().stream()
            .filter(e -> e.getKey().sensorId().equals(hot))
            .mapToLong(Map.Entry::getValue)
            .max().orElse(0);

        assertEquals(80_000L, total);

        // N=8: expected average is 12.5%/shard.
        // Wide learning threshold of 20%; not a general SLO.
        assertTrue(largest <= total / 5);
    }
}
```

Distribution depends on input event IDs and routing logic; real benchmarks must inspect histograms and node/replica load rather than relying on one assertion with a fixed fixture.

### 17.3. Comparing `shardCount=1` vs. `shardCount=8`

- `N=1`: the hot sensor concentrates all 80,000 events into **one partition/day**.
- `N=8`: splits the hot sensor across up to **eight partitions/day**.
- However, full-day queries for that sensor must check up to 8 shards per UTC bucket.

**What to prove:** max partition size and write p99 drop **while** read fan-out/p99 remain within budget.

### 17.4. Other Skew Scenarios

1. **Hot tenant:** 1% of tenants produce 90% of traffic.
2. **Midnight burst:** 50% of events arrive in the 10 minutes around midnight.
3. **Historical backfill:** millions of events target the same old bucket.
4. **Reconnect:** thousands of offline devices flush buffered data simultaneously.
5. **Zone-switch:** many users switch zones, shifting queries to different UTC buckets.
6. **Ordered/low-entropy IDs:** shard hashes may distribute less evenly than random UUIDs.
7. **Read-hot sensors:** writes are uniform yet dashboards hammer a few sensors.
8. **Routing version rollout:** `N=4` and `N=8` writers coexist.

Uniform random keys are a **baseline**, not representative of production.

## 18. Benchmark Matrix and Controlling Variables

| Scenario | Variable Under Test | Key Metrics |
| --- | --- | --- |
| **Uniform** | 1,000 sensors, even load, shard=1 | Node/replica distribution, p95/p99. |
| **Hot sensor** | 80% writes on one sensor | Hot partition and tail latency. |
| **Shard comparison** | Same events with 1/4/8/16 shards | Max partition rows, read fan-out. |
| **Hour bucket** | Switch daily buckets to hourly | Partition size and daily read query counts. |
| **Local midnight** | Burst around 00:00 Vietnam | Accurate UTC buckets/range; missing/duplicate bugs. |
| **Berlin DST** | 23h/25h days, gaps/overlaps | Accurate dates and returned event IDs. |
| **Late arrival** | 10% events 1 day late, a few 30 days late | Old buckets, TTL, compaction. |
| **Replay** | Retries with same event identity | Stable keys/routing, zero duplicates. |
| **Read-heavy** | Dashboard reading many sensors | Subqueries, paging, and p99. |
| **Failure** | Multi-replica cluster faults | Timeouts, CL, and recovery. |

### 18.1. Keep Background Variables Constant

When comparing options:

- Same `event IDs`, event times, payload sizes, and tenant/sensor distributions.
- Same Cassandra version, RF, local DC, CL, compression, and driver config.
- Same arrival rate, concurrency, and timeout/retry policies.
- Same warm-up procedure and multiple runs.
- Report **error rates** alongside latency: low p99 with high timeouts is not a win.
- Never extrapolate multi-DC `RF=3` latency/availability from an `RF=1` cluster.

### 18.2. What a Benchmark Record Should Capture

```text
scenario_name
event_count
target_events_per_second
accepted_events_per_second
tenant_count
sensor_count
distinct_partitions
max_events_per_partition
p95_partition_events
shard_count
read_subqueries_per_request
write_p95_ms / write_p99_ms
read_p95_ms / read_p99_ms
timeout_rate
retry_count
node_cpu / disk / network
replica_read_write_latency
```

Measure in 1-minute, 5-minute, and 1-hour windows so daily averages never mask midnight bursts.

## 19. Reading Across Multiple Buckets/Shards: Merging and Paging

### 19.1. Order Inside One Partition Is Not Global Order

With clustering `event_at DESC, event_id ASC`, each partition is sorted by key. When one local day overlaps two UTC buckets and eight shards, the app must merge.

```text
(bucket24, shard0): 23:59Z, 23:30Z
(bucket24, shard1): 23:58Z, 23:10Z
(bucket25, shard0): 00:15Z, 00:01Z
(bucket25, shard1): 00:10Z, 00:02Z
```

For small datasets, sorting directly works:

```java
Comparator<TelemetryRow> newestFirst =
    Comparator.comparing(TelemetryRow::getEventAt)
        .reversed()
        .thenComparing(TelemetryRow::getEventId);
```

For larger datasets, use a **k-way merge** with a priority queue and bounded page fetches; never load entire buckets into RAM just to sort.

### 19.2. One Page from One Shard Does Not Yield Global Top-N

Suppose the API wants the 50 latest events. Querying 50 rows from shard 0 is not enough: shard 1 may hold newer events.

Suggested algorithm:

1. Compute UTC buckets from the local day.
2. Fetch valid shards per routing version.
3. Open `(bucket, shard)` streams with bounded concurrency.
4. Hold each stream's head element per the sort key.
5. Pick the next event using a priority queue.
6. When a stream's current page empties, fetch the next page **for that exact stream**.
7. Stop at N rows and save a cursor if continuation is required.
8. If a stream fails, return an error or labeled partial result—never silently report it as complete.

### 19.3. Multi-Stream Cursors Are More Complex Than One Paging State

Java Driver paging state binds to **one query and its bind values**, not a fan-out query across many partitions. An API cursor must preserve or reference:

- `requestedDay`, `ZoneId`/`start/end`.
- `tenantId`, `sensorId`, authorization context.
- Routing version, bucket/shard list.
- Per-stream position/paging state and buffered lookahead rows not yet emitted.
- Tie-breaker of the last row; cursor size/lifetime caps.
- Cryptographic signature or server-side store before accepting back from clients.

Never stitch raw paging-state bytes arbitrarily to guess a combined cursor. When safe multi-stream continuation isn't feasible, narrow the API or offer an export job.

### 19.4. Paging Does Not Create an Immutable Snapshot

While fetching page 2, new events may land in an old bucket, or already-read events may expire via TTL. Neither paging states nor `CL=QUORUM` turn multiple requests into a transactional snapshot.

API contracts should distinguish:

- **Live view**: accepts shifts and refreshes.
- **Historical finalized view**: uses watermarks/cutoffs and reconciliation.
- **Reproducible export**: requires an immutable dataset/snapshot or dedicated pipeline.

## 20. TTL, TWCS, and Late Arrivals: Another Layer of Testing

### 20.1. Event Time Differs from TTL Start Time

`USING TTL 604800` is **7 days from write time**, not automatically from `event_at`.

Suppose an event occurred on Nov 01, is backfilled on Nov 25, and is written with a 7-day TTL. It can survive into early December even though “7 days from `eventAt`” expired before the backfill.

If policy is anchored to event time, compute **remaining** TTL:

```java
import java.time.Duration;
import java.time.Instant;

Instant eventAt = Instant.parse("2026-11-01T10:00:00Z");
Instant now = Instant.parse("2026-11-25T10:00:00Z");

Instant deadline = eventAt.plus(Duration.ofDays(7));
long remainingSeconds =
    Duration.between(now, deadline).getSeconds();

if (remainingSeconds <= 0) {
    // Event passed retention deadline:
    // skip or route to audit flow per policy.
}
```

Production code must specify rounding, min/max TTL bounds, clock skew, and far-future deadlines. Never assume `default_time_to_live=2592000` handles event-time retention for late writes.

### 20.2. Which Workloads Fit TWCS?

For time-series written mostly chronologically with uniform TTLs, `TimeWindowCompactionStrategy` (TWCS) can fit well:

```sql
-- ILLUSTRATIVE ONLY; do not apply to production without evaluation.
ALTER TABLE learning.telemetry_by_sensor_utc_day
WITH compaction = {
    'class': 'TimeWindowCompactionStrategy',
    'compaction_window_unit': 'DAYS',
    'compaction_window_size': '1'
};
```

Before choosing, test:

- Chronological writes vs. heavy **late/out-of-order writes**?
- Uniform TTLs vs. multiple retention tiers?
- Frequent and heavy historical backfills?
- Actual partition and SSTable sizes?
- Tombstone scans, read amplification, and compaction backlogs?
- Do expirations spike into bursty cleanup workloads?

TWCS **does not fix bad bucket keys**, does not guarantee physical disk drops immediately upon TTL expiry, and is not the default answer for every time-series table.

### 20.3. `gc_grace`, Offline Replicas, and Compaction

TTL-expired data stops being live, yet tombstones/SSTables persist until safe cleanup. `gc_grace_seconds`, repair cadence, and replica health prevent deleted data from resurfacing.

Never drop `gc_grace_seconds` to `0` just to “see disk drop faster”. Testing replication/repair safety requires a multi-replica cluster and operational runbooks, not a single-node lab.

## 21. Consistency, Asynchronous I/O, and Read-After-Write in Tests

### 21.1. Async Does Not Fix the Data Model

Spring Data repositories, `CassandraTemplate`, Java Driver `executeAsync`, and Reactive Cassandra expose different APIs while obeying the same fundamentals:

- Partition keys and token routing.
- Replication factor, replica placement, local datacenter.
- Read/write consistency levels.
- Timestamps and last-write-wins on overwrites.
- LWT/optimistic locking when conditional updates are needed.
- Paging, read amplification, tombstones.
- Timeouts/retries and mutation idempotency.

Switching from `execute` to `executeAsync` frees application threads waiting on I/O; **it never cools down a hot partition**.

### 21.2. Read-After-Write Requires the Right Order and Keys

When testing “write then read back the event”, minimum steps:

1. Wait for the write to report **success** per client contract.
2. Bind the **exact same partition key and clustering key** when reading.
3. Choose CL to match goals. With `RF=3` in one DC, `LOCAL_QUORUM` reads and writes overlap under normal conditions.
4. Watch for concurrent writers, write timestamps, and same-event-ID payload overwrites.
5. In multi-DC setups, never assume `LOCAL_QUORUM` in two different DCs provides single-DC quorum overlap.
6. If a row is missing on read, check timezone/bucket/shard before blaming Cassandra for data loss.

**A wrong-key bug** looks uncannily like “eventual consistency” when the writer puts an event in UTC bucket Nov 24 and the reader queries bucket Nov 25.

### 21.3. Timeouts Do Not Prove Rollback

If a write times out, some replicas may still have applied the mutation. Retries must reuse stable event IDs, `eventAt`, and routing versions; upserting with a different timestamp/TTL can still alter values.

When an event ID must accept only one immutable payload, design conditional inserts/deduplication and assert `[applied]`. Never confuse this with Cassandra counter increments: `total=total+1` is not idempotent.

## 22. Integration Tests Against Real Cassandra

### 22.1. Setup and Verification

Use an authorized test keyspace/container or cluster with the schema from Section 3.

1. Use isolated IDs per test run so concurrent suites do not collide.
2. Write events through **the exact same routing policy** as production.
3. Read back with full partition keys, never taking `ALLOW FILTERING` shortcuts.
4. Compare **sets of event IDs**, `eventAt`, and values—not just row counts.
5. Read every shard once and verify merge ordering.
6. Test two adjacent local days: a boundary event belongs to **exactly one day**.
7. Verify the same event across two `ZoneId`s keeps its stored `bucket_day` unchanged.
8. Test same-millisecond `eventAt` with distinct event IDs.
9. Log CL, error classes, and request timeouts.
10. Clean up fixtures through authorized procedures; never run bulk `DELETE`s on production tables.

### 22.2. Expected-ID Test Pattern at Local Midnight

Prepare events A/B/C/D for the same sensor:

```text
A = 2026-11-24T16:59:59.999Z
B = 2026-11-24T17:00:00.000Z
C = 2026-11-25T16:59:59.999Z
D = 2026-11-25T17:00:00.000Z
```

When querying `2026-11-25` in `Asia/Ho_Chi_Minh`, the result must contain **exactly B and C**, excluding A and D. This test catches:

- Using UTC date instead of local business date.
- Omitting the first or last UTC bucket.
- Using `<= endExclusive`.
- Losing millisecond precision.
- Duplicates in merges or missing shards.

### 22.3. Testing Routing Policy When Changing `shardCount`

Configure two writer settings `N=4` and `N=8` with the same `eventId`. For some event IDs, the two settings produce different shards. Tests must verify:

- Which policy version applies to older events?
- Where does the same ID route if replayed post-upgrade?
- How do readers know which version's shards to scan?
- How does migration avoid missing or duplicating data?
- Can a rollback re-enable the old writer safely?

Never mask bugs with full-table scans or `ALLOW FILTERING`.

### 22.4. `RF=1` Suffices Only for Functional Tests

A single-node lab proves **CQL, codecs, routing, query boundaries, and integration logic**. It does not prove replication safety, CL availability, or node load balance under `RF=3`.

Fault injection like stopping nodes or altering topologies must only run inside an **authorized lab cluster**.

## 23. Four-Phase Test Plan

### Phase A — Baseline

- Uniform load across many sensors.
- Measure write/read p50/p95/p99, throughput, error rates.
- Measure partition histograms, sizes, row counts, and token/replica load.
- Keep fixtures reproducible with deterministic event IDs.
- Verify a local-day query reads all overlapping UTC buckets.

### Phase B — Hot Partitions and Read Fan-Out

- Run 80% single-sensor skew with `shard = 1/4/8/16`.
- Compare daily vs. hourly buckets.
- Measure max partition size, write p99, replica CPU/network.
- Measure subquery counts, memory/cursors, and read p99.
- Add midnight bursts and reconnect/backfill waves.

### Phase C — Calendar and Timezone Correctness

- Test Vietnam day crossing two UTC days.
- Test Berlin 23h/25h days, gaps, and overlaps.
- Test UTC midnight and ±1 ms around local midnight.
- Change profile `ZoneId` and re-query the same events.
- Change zone between page 1 and page 2: old cursor must preserve policy or require restart.
- Test `OffsetDateTime` inputs, nanosecond timestamps, and late arrivals.
- Run regressions on JDK/`tzdb` upgrades if historical reporting requires reproducibility.

### Phase D — Recovery and Operations

- Inject timeouts/network faults **in an authorized environment**.
- Verify retries preserve `eventId`/`eventAt`/shard version.
- Test one shard timing out mid-fan-out.
- Test CL/RF and replica failures on a true multi-replica cluster.
- Test TTL, tombstones, and compaction with late data.
- Verify backpressure/quotas when fan-out exceeds budget.

### Acceptance Criteria

| Category | Condition to Prove | Method |
| --- | --- | --- |
| **Correct dates** | No missing/duplicate IDs on UTC/local midnight and DST fixtures. | Compare expected sets over `[start,end)`. |
| **Stable routing** | Same ID/`Instant`/policy always maps to the same key. | Golden vectors across writers/versions. |
| **Shard skew** | Hot sensor stays within reviewed thresholds. | Per-shard histograms, benchmarks. |
| **Partition size** | p99/max under operational budget. | Sampling + Cassandra metrics. |
| **Read fan-out** | Query counts and memory stay within budget. | API tracing + merge/cursor tests. |
| **Latency** | p95/p99 under SLO at acceptable error rate. | Repeated load tests. |
| **Recovery** | Timeouts not mistaken for rollback; replays reuse keys. | Fault injection + reconciliation. |
| **Consistency** | Real CL/RF meets availability needs. | Multi-node integration tests. |

**Never treat** `p99=100ms` or `max partition=100MB` as universal “Cassandra limits”; derive thresholds from actual SLOs, clusters, and workloads.

## 24. Troubleshooting Table and Diagnostic Flow

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| 00:30 Vietnam event missing | Query reads only UTC bucket 25, skipping 24. | Planner with `ZoneId`, all UTC dates. |
| End-of-day event vanishes | Using `<=23:59:59`, dropping milliseconds. | Half-open `[start,end)`. |
| Event appears in two days | Using `<=end` and `>=nextStart`. | Enforce exclusive end. |
| Berlin query misses an hour on DST | Adding 24h instead of next local midnight. | 23h/25h JUnit tests. |
| Two `02:30` events collapsed | Dropped offset/`Instant`, deduped by local string. | `ZoneRules.getValidOffsets`. |
| Zone switch breaks paging | Cursor omits query zone/window. | Snapshot params or restart. |
| Pods write to wrong buckets | Using `systemDefault`/`LocalDate.now`. | Route from UTC `eventAt`. |
| Hot sensor causes write timeouts | Single partition/day too large/hot. | Hot-key test, shards/hourly buckets. |
| Many shards slow down reads | Fan-out and merge/paging overhead. | Subquery metrics, concurrency caps. |
| Replay creates a new row | `eventAt`/ID/`shardCount` changed. | Stable IDs and routing versions. |
| Same-ms pair loses one event | Clustering uses only timestamp. | Add event ID, normalize ms. |
| Late event lands in today's bucket | Used `receivedAt` instead of `eventAt`. | Backfill/midnight tests. |
| Queries slow despite async | Tombstones, partition scans, CL/replicas. | Cassandra-side metrics. |
| Read-after-write misses event | Wrong key, CL, competing timestamps. | Check bucket/shard first, then replicas. |
| TTL expired yet disk unchanged | Tombstones/compaction haven't purged yet. | Grace, repairs, TWCS, and backups. |
| Benchmark balanced, production skewed | Fixture used uniform random keys. | Hot tenant/sensor/burst tests. |

```mermaid
flowchart TD
    A["Read misses events or load is skewed"] --> B{"Accurate Instant and ms precision?"}
    B -->|"No"| C["Normalize event time / offset / identity"]
    B -->|"Yes"| D{"UTC bucket and shard deterministic?"}
    D -->|"No"| E["Fix routing, ZoneId, shard policy"]
    D -->|"Yes"| F{"Query covers all UTC buckets/shards?"}
    F -->|"No"| G["Fix [start,end), fan-out, cursor"]
    F -->|"Yes"| H{"Paging/merge/CL correct?"}
    H -->|"No"| I["Fix keyset, ordering, error handling"]
    H -->|"Yes"| J["Measure hot partitions, replica load,<br/>tombstones, timeouts, and p99"]
```

When debugging production, log correlation IDs, UTC buckets, shards, `ZoneId`, and query fingerprints **per security policy**. Never log raw payloads, tenant PII, or auth tokens.

## 25. Practice Exercises

### Exercise A — One Vietnam Day, Two UTC Buckets

Given:

```text
E1: 2026-11-24T16:59:59.999Z
E2: 2026-11-24T17:00:00.000Z
E3: 2026-11-25T01:30:00.000Z
E4: 2026-11-25T16:59:59.999Z
E5: 2026-11-25T17:00:00.000Z
```

Compute UTC `bucket_day`, list events on Nov 25 in Vietnam, and sketch the subqueries when `shardCount=4`.

**Expected answer:** E2, E3, E4; E1 and E5 fall outside the range.

### Exercise B — Berlin DST

Write JUnit tests confirming:

- 2026-03-29 is 23 hours long.
- 2026-10-25 is 25 hours long.
- Spring `02:30` does not exist.
- Autumn `02:30` has two valid offsets.
- Both autumn `02:30` `Instant`s appear in the Oct 25 query.

### Exercise C — Sharding a Hot Sensor

Run `SkewedFixture.build(100_000, 80, N)` for `N=1/4/8/16`. Measure max rows/partition, p95/p99 distribution, local-day read subqueries, and explain why token/replica metrics must still be measured.

### Exercise D — Profile Timezone Change

An event `2026-11-25T02:00Z` falls on Nov 25 in Vietnam and Nov 24 in Los Angeles. Design an API cursor preserving query identity when the user switches zones between two pages.

### Exercise E — Late Event / TTL

An event occurred on Nov 01 and is ingested on Nov 25. Design retention of **7 days from event time**, compute remaining TTL, and decide how to handle expired records. Never apply a fixed 7-day TTL to all backfills.

### Exercise F — Multi-Stream Paging

There are 2 UTC buckets × 8 shards, each stream holding 100 events; the API needs the 50 newest.

1. Describe a k-way merge without loading everything into RAM.
2. Design a cursor storing per-stream positions and query identity.
3. Test two events sharing a millisecond with distinct IDs.
4. Test an insert arriving between page 1 and page 2.
5. Test one shard timing out without reporting “complete data”.

## 26. Pre-Deployment Checklist

- [ ] Defined `eventAt` as the event's `Instant`, separate from `receivedAt`.
- [ ] UTC buckets always derive from `eventAt`/UTC, never server default timezone.
- [ ] Business days use explicit `ZoneId` and half-open `[start,end)` intervals.
- [ ] Tested UTC/local midnight boundaries and events ±1 ms from edges.
- [ ] Tested 23h/25h DST days plus local-time gaps/overlaps.
- [ ] Offsetless local-datetime inputs handled under an explicit policy.
- [ ] `Instant` values normalized to CQL millisecond precision.
- [ ] Partition keys combine tenant/sensor/bucket/shard with `eventAt`/`eventId` clustering.
- [ ] Bucket sizes/`shardCount` chosen from skewed workloads, not uniform random alone.
- [ ] Shard routing is deterministic across retries and versioned for migrations.
- [ ] Queries select all required UTC buckets and shards without `ALLOW FILTERING`.
- [ ] Read fan-out, page sizes, memory, and concurrency are bounded.
- [ ] Cursors bind `ZoneId`, `start/end`, and routing policy.
- [ ] Merges follow global ordering with event ID tie-breakers.
- [ ] Never promise immutable snapshots across pages while writes/TTLs run.
- [ ] Spring Data, driver code, and ingest jobs share **the exact same routing helper**.
- [ ] Tested replays, late writes, backfills, TTLs, and consistency levels.
- [ ] Node/replica metrics collected alongside application partition histograms.
- [ ] Load tests include hot tenants, hot sensors, midnight bursts, and reconnects/backfills.
- [ ] Kept CQL/CL/RF/payloads/concurrency identical across benchmark runs.
- [ ] p95/p99 SLOs and partition-size/fan-out guardrails reviewed with operations.
- [ ] Evaluated TWCS, tombstones, and repairs/backups before modifying production.
- [ ] `ZoneId`/`tzdb` upgrades covered by regression tests and historical policies.
- [ ] Tenant authorization and PII-safe logging enforced.

## 27. References

When implementing, check **your exact target versions**:

- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/) — entity mapping, repositories, `CassandraTemplate`, CQL, and paging.
- [Apache Cassandra CQL DDL](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/ddl.html) — partition/clustering keys, `date`/`timestamp`, and table options.
- [Apache Cassandra CQL DML](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html) — queries, ranges, TTL, conditional mutations.
- [Apache Cassandra Architecture](https://cassandra.apache.org/doc/latest/cassandra/architecture/overview.html) — partitioning, replication, consistency.
- [Apache Cassandra Compaction](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/index.html) — tombstone lifecycle, TWCS.
- [Java ZoneId API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/ZoneId.html) — timezone regions and offset rules.
- [Java LocalDate API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/LocalDate.html) — calendar dates and start-of-day.
- [Java Driver 4.x](https://apache.github.io/cassandra-java-driver/) — prepared statements, async paging, and client metrics.

**Conclusion:** Testing time-series in Spring Data Cassandra must prove both **calendar correctness** and **load resilience**. Keep `Instant` and UTC buckets stable, use `ZoneId` to build half-open day intervals, and test 23/25-hour DST days plus millisecond bounds on both ends. For hot sensors, generate skewed workloads and compare buckets/shards via both partition histograms **and** node/replica metrics. Whenever data can arrive late, replay, expire via TTL, or paginate across streams, test routing versions, idempotency, consistency, merges/cursors, and reconciliation.
