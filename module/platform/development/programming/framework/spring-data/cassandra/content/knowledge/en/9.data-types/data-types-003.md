# `date`, `time`, `timestamp`, `duration`, and Java Time Types

In **Spring Data Cassandra**, temporal data is one of the easiest places for silent bugs to appear: records save successfully yet end up shifted by a day, lose precision, or cause queries to miss expected results. The root cause is usually conflating four distinct concepts: **calendar date**, **time of day**, **absolute instant**, and **duration**.

Apache Cassandra provides the CQL types `date`, `time`, `timestamp`, and `duration`. Java provides `LocalDate`, `LocalTime`, `Instant`, `LocalDateTime`, `ZonedDateTime`, `Duration`, and `Period`. They do not map one-to-one in every case. Selecting the right type is the first step before defining `@Table`, creating a `CassandraRepository`, writing queries with `CassandraTemplate`, or executing raw CQL.

This lesson belongs to the **Data Types** chapter and uses the Java Time API and Java Driver 4 (namespace `com.datastax.oss.driver.api`) as its baseline. API names and any additional conversions should be verified against your project's actual Spring Data Cassandra and driver versions.

## 1. Choosing Data Types from Business Semantics

| CQL | What Meaning Does It Store? | Java Type for Driver 4 | Stores Time Zone Info? | Business Example |
| --- | --- | --- | --- | --- |
| `date` | A calendar date without time | `java.time.LocalDate` | No | Birth date, report date, daily bucket |
| `time` | Time of day without date | `java.time.LocalTime` | No | Opening hours, local scheduled time |
| `timestamp` | A point on the timeline, stored as epoch milliseconds | `java.time.Instant` | Does not store original zone or offset | Event occurrence time, update time |
| `duration` | Duration consisting of months, days, and nanoseconds | `com.datastax.oss.driver.api.core.data.CqlDuration` | No | Calendar-based duration, e.g., 1 month 2 days |

A quick self-check before choosing a type:

- "November 25, 2026" needing neither time nor geographic location → `date`/`LocalDate`.
- "09:30 every day in Vietnam time" → `time`/`LocalTime` **plus** a separate time-zone rule if actual instants must be derived.
- "System received the event at 02:15 UTC on November 25, 2026" → `timestamp`/`Instant`.
- "Renew for one calendar month" → CQL `duration` or `Period` in the domain model; do not assume 30 × 24 hours.

No temporal type automatically determines **partition key**, **clustering order**, or **consistency level**. For instance, storing event times as `timestamp` does not mean Cassandra knows how to query all events for a day unless the table is designed for that query.

## 2. `date` ↔ `LocalDate`: Calendar Date Without Time Zone

`date` represents only a calendar day, with no hours/minutes/seconds and no time zone. In Spring Data Cassandra with Java Driver 4, the idiomatic Java type is `LocalDate`:

```java
import java.time.LocalDate;

LocalDate reportDay = LocalDate.of(2026, 11, 25);
```

CQL stores this date using the syntax:

```sql
-- Example values for a date column.
INSERT INTO daily_reports (tenant_id, report_day, title)
VALUES ('tenant-a', '2026-11-25', 'Daily report');
```

The `INSERT` above assumes a `daily_reports` table with matching columns already exists; it only illustrates passing a `date` literal, not a complete schema script. In application code, prefer **binding `LocalDate`** over concatenating date strings into CQL.

### 2.1. Choose Date in UTC or User Time Zone?

A single `Instant` can fall on **two different calendar dates** when displayed in two time zones:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;

Instant eventTime = Instant.parse("2026-11-24T18:30:00Z");
LocalDate utcDay = eventTime.atZone(ZoneOffset.UTC).toLocalDate();
LocalDate vnDay = eventTime.atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
                           .toLocalDate();

// utcDay = 2026-11-24
// vnDay  = 2026-11-25
```

If `event_day` is part of the partition key, writers and readers must apply the **same bucketing rule**. If writers use the UTC date while readers derive the date in Vietnam time, the application will read the wrong partition. It is good practice to explicitly name/define `event_day_utc` or document in the data contract that `event_day` is computed in UTC.

In local scheduling or branch reporting domains, `LocalDate` may represent a date in the branch's or user's local time zone; in that case, **the time zone is business data that must be stored or configured separately**.

## 3. `time` ↔ `LocalTime`: Time of Day, Not an Instant

`time` represents nanoseconds since midnight in CQL, and Driver 4 maps it to `LocalTime`. It carries no **date**, **time zone**, or **UTC offset**:

```java
import java.time.LocalTime;

LocalTime openingTime = LocalTime.of(9, 30);
LocalTime preciseTime = LocalTime.of(9, 30, 15, 123_456_789);
```

`time` supports up to **nanosecond** precision, though that does not guarantee the system captures real-world time with nanosecond accuracy: clock resolution, event sources, and application logic may still be coarser.

Example daily schedule:

```sql
CREATE TABLE business_hours_by_branch (
    branch_id    text,
    day_of_week  int,
    opens_at     time,
    closes_at    time,
    zone_id      text,
    PRIMARY KEY (branch_id, day_of_week)
);
```

`zone_id` is a `text` column, such as `Asia/Ho_Chi_Minh`, used to interpret `opens_at` and `closes_at` at the physical location. If operating hours cross midnight, what "closing after opening" means must be defined in business logic—it cannot be inferred solely by comparing two `LocalTime` values.

To turn a local time into a concrete instant, you must know both the **date and zone**:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;

LocalDate day = LocalDate.of(2026, 11, 25);
LocalTime opensAt = LocalTime.of(9, 30);
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant opensInstant = day.atTime(opensAt)
        .atZone(businessZone)
        .toInstant();
```

In regions observing **Daylight Saving Time (DST)**, a `LocalDateTime` may not exist or may occur twice during clock transitions. `atZone()` applies default resolution rules for those cases, though critical scheduling applications may need explicit policies for skipped or ambiguous times.

Never store `LocalTime` directly to represent "when a record was created"; lacking a date and zone permanently loses unrecoverable information.

## 4. `timestamp` ↔ `Instant`: Absolute Point in Time

The CQL `timestamp` type stores a value representing **milliseconds since the Unix epoch** (`1970-01-01T00:00:00Z`). It is an absolute point on the timeline; Cassandra **does not retain the original time zone string or offset** supplied by the caller.

```java
import java.time.Instant;

Instant createdAt = Instant.parse("2026-11-25T07:30:00Z");
long epochMillis = createdAt.toEpochMilli();
```

For example, `2026-11-25T07:30:00Z` and `2026-11-25T14:30:00+07:00` represent the **exact same instant**. When stored as `timestamp`, they correspond to the same epoch millisecond value.

### 4.1. Use `Instant` Instead of Relying on the Machine's Local Zone

For fields such as `created_at`, `updated_at`, or `occurred_at`, a clean choice is:

```java
Instant occurredAt = Instant.now();
```

When displaying in a specific region:

```java
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZonedDateTime viewInHcm = occurredAt.atZone(
        ZoneId.of("Asia/Ho_Chi_Minh"));
```

By contrast, `LocalDateTime` **contains no time zone or offset**, so it does not uniquely identify an `Instant`. When receiving a local date-time from a form, obtain the user's or branch's `ZoneId` and convert at the system boundary. Do not implicitly apply the server's default time zone or call `LocalDateTime.toInstant(ZoneOffset.UTC)` unless the data contract explicitly defines the input as UTC.

### 4.2. Beware of Precision Loss

Java `Instant` supports nanosecond precision, whereas CQL `timestamp` only stores **milliseconds**. When writing an `Instant` with sub-millisecond fractional digits, reading it back will not preserve the full original precision.

```java
Instant input = Instant.parse("2026-11-25T07:30:00.123456789Z");
Instant storedPrecision = Instant.ofEpochMilli(input.toEpochMilli());

// storedPrecision = 2026-11-25T07:30:00.123Z
```

If `timestamp` is used as a **clustering column** in an event table, multiple events can occur within the same millisecond. To keep each row distinct and maintain deterministic ordering, add `event_id` as a second clustering column or consider `timeuuid` if appropriate for the event semantics. Never assume `Instant.now()` always returns unique values.

### 4.3. Watch Out for Timestamp Literals Without an Offset

A date-time string without a zone/offset can be interpreted differently depending on client configuration or library version. In application code, prefer binding `Instant` values through the driver rather than building CQL via string concatenation.

If you need to parse local-format strings, use `DateTimeFormatter` with an explicit `ZoneId`. When comparing two points in time, compare `Instant`s; choose a user time zone only at display time.

## 5. `duration` ↔ `CqlDuration`: Calendar-Aware Length

The CQL `duration` type is not merely a count of milliseconds or seconds. It stores **three components**:

1. **Months** – number of calendar months.
2. **Days** – number of calendar days.
3. **Nanoseconds** – sub-day duration represented in nanoseconds.

Java Driver 4 provides `CqlDuration`:

```java
import com.datastax.oss.driver.api.core.data.CqlDuration;

CqlDuration window = CqlDuration.from("1mo2d3h");

int months = window.getMonths();
int days = window.getDays();
long nanos = window.getNanoseconds();

// months = 1; days = 2; nanos equals 3 hours.
```

In Cassandra, `1mo` **does not equal** a fixed number of seconds because months have varying numbers of days. Similarly, `1d` on a calendar does not necessarily equal 24 wall-clock hours in regions with DST transitions. Therefore, not every `CqlDuration` can be converted to `java.time.Duration` while preserving its exact semantics.

| Java Type | Components | Best Suited For |
| --- | --- | --- |
| `Duration` | Seconds and nanoseconds, no calendar months | Timeouts, elapsed time, fixed-second TTL |
| `Period` | Calendar years, months, and days; no hours/minutes/seconds | Adding 1 calendar month; daily recurring schedules |
| `CqlDuration` | CQL months, days, and nanoseconds | Reading and writing Cassandra `duration` values intact |

### 5.1. Why `Period.ofDays(1)` Differs from `Duration.ofDays(1)`

Consider `America/New_York` transitioning to DST in March 2026:

```java
import java.time.Duration;
import java.time.Period;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId zone = ZoneId.of("America/New_York");
ZonedDateTime start = ZonedDateTime.of(
        2026, 3, 7, 12, 0, 0, 0, zone);

ZonedDateTime calendarDayLater = start.plus(Period.ofDays(1));
ZonedDateTime exactly24HoursLater = start.plus(Duration.ofDays(1));

// calendarDayLater:   2026-03-08 12:00, UTC-04:00
// exactly24HoursLater: 2026-03-08 13:00, UTC-04:00
```

This difference matters for expiration dates, appointments, subscriptions, and local daily reports. When a business rule states "1 day" or "1 month," clarify whether it means an **exact elapsed duration** or a **calendar step**.

### 5.2. Practical Limitations of `duration`

Because components like months and days do not have a constant nanosecond equivalent, `duration` has no total ordering like a plain number. Cassandra does not allow `duration` in a **primary key**, and you should not design range or sort queries that compare `duration` values the way you compare `timestamp`.

If you need to find "all jobs whose execution time exceeded 5 seconds," store the **measured length in a fixed unit**, such as `elapsed_millis bigint`, for querying and analysis. A `duration` such as "1 month 2 days" serves calendar semantics, unlike job runtime.

### 5.3. `duration` Is Not a TTL

In Cassandra, cell/row TTL is typically specified in **seconds** (e.g., `USING TTL 86400`), not directly as a CQL `duration` type:

```sql
-- TTL illustration: 86400 seconds = fixed 24 hours.
UPDATE telemetry_by_tenant_day USING TTL 86400
SET payload = ?
WHERE tenant_id = ? AND event_day = ?
  AND occurred_at = ? AND event_id = ?;
```

An 86,400-second TTL differs from "expire at the end of the local day" on a 23-hour or 25-hour DST day. For critical retention/expiry logic, verify both the expiration semantics and TTL limits of your Cassandra version before shipping.

## 6. Complete CQL Example Using All Four Temporal Types

Suppose an application ingests multi-tenant telemetry. It needs to query events by tenant, UTC date, and time window while preserving occurrence order:

```sql
CREATE TABLE telemetry_by_tenant_day (
    tenant_id         text,
    event_day         date,
    occurred_at       timestamp,
    event_id          uuid,
    time_of_day       time,
    processing_window duration,
    payload           text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

Here:

- `event_day date` is the **UTC date** derived from `occurred_at`, not a UI date dependent on the user's time zone. Together with `tenant_id`, it forms the partition key.
- `occurred_at timestamp` captures **when the event occurred**, and acts as a clustering column for time-based queries.
- `event_id uuid` serves as a tie-breaker so events within the same millisecond do not overwrite each other and results remain deterministically ordered.
- `time_of_day time` stores only the event's time of day under a **documented convention**—in this example, UTC time. It carries no zone metadata of its own.
- `processing_window duration` holds a CQL-semantic duration; it is a regular column, outside the primary key.

CQL to read a partition:

```sql
SELECT tenant_id, event_day, occurred_at, event_id,
       time_of_day, processing_window, payload
FROM telemetry_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
LIMIT 50;
```

CQL to read a time range within the **same partition**:

```sql
SELECT * FROM telemetry_by_tenant_day
WHERE tenant_id = ?
  AND event_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT 50;
```

You must supply the **full partition key**—both `tenant_id` and `event_day`—before filtering a range on the `occurred_at` clustering column. You cannot simply add a `findByOccurredAtBetween(...)` method and expect Cassandra to scan across all tenants and days efficiently. If a query window crosses UTC midnight, the service must explicitly query each day's partition, control fan-out, and merge the results.

## 7. Entity Mapping in Spring Data Cassandra

The Java entity demonstrates all four temporal types with a composite key matching the CQL schema.

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class TelemetryKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private UUID eventId;

    public TelemetryKey() {}

    // Add constructor, getters/setters, equals(), and hashCode()
    // with value semantics to safely use as an entity key.
}
```

```java
import java.time.LocalTime;
import com.datastax.oss.driver.api.core.data.CqlDuration;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("telemetry_by_tenant_day")
public class TelemetryRecord {

    @PrimaryKey
    private TelemetryKey key;

    @Column("time_of_day")
    private LocalTime timeOfDay;

    @Column("processing_window")
    private CqlDuration processingWindow;

    @Column("payload")
    private String payload;

    public TelemetryRecord() {}

    // Add constructors and getters/setters, including getKey().
}
```

This is intentionally a **mapping skeleton**, not two ready-to-compile production classes: add the noted methods. `CqlDuration` here is the Java Driver 4 native type; if the domain requires `Duration` or `Period`, manage conversions explicitly—such as via a custom converter—instead of assuming the types are interchangeable.

Example constructing a key from an event using UTC for both date and time of day:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneOffset;
import java.util.UUID;

Instant occurredAt = Instant.now();
LocalDate eventDay = occurredAt.atZone(ZoneOffset.UTC).toLocalDate();
LocalTime timeOfDay = occurredAt.atOffset(ZoneOffset.UTC).toLocalTime();
UUID eventId = UUID.randomUUID();

// Create TelemetryKey(tenantId, eventDay, occurredAt, eventId)
// and TelemetryRecord(..., timeOfDay, processingWindow, payload)
// using constructors once completed in your project.
```

Because `timestamp` stores milliseconds, if `timeOfDay` is derived from `occurredAt`, consider truncating `occurredAt` to milliseconds **before** deriving `timeOfDay` and building the key for consistent round-trips. If `time` retains nanoseconds while `timestamp` drops sub-millisecond digits, the two columns can diverge in precision despite representing the same event.

## 8. How Repository, `CassandraTemplate`, and `CqlTemplate` Handle Temporal Types

### 8.1. Repository: Passing Typed Java Values

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface TelemetryRepository
        extends CassandraRepository<TelemetryRecord, TelemetryKey> {

    @Query("SELECT * FROM telemetry_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 " +
           "AND occurred_at >= ?2 AND occurred_at < ?3 LIMIT 50")
    List<TelemetryRecord> findInUtcWindow(
            String tenantId, LocalDate eventDay,
            Instant fromInclusive, Instant toExclusive);
}
```

`LocalDate` binds to CQL `date` and `Instant` to `timestamp`; `TelemetryRecord` populates `LocalTime` and `CqlDuration` through entity mapping. Naming the method `findInUtcWindow` reinforces that both the time bounds and the day bucket must follow UTC rules.

In production, validate `fromInclusive < toExclusive` and bound both window length and result count. This example demonstrates **a single UTC day bucket**; if a window crosses UTC midnight, do not pass only `fromInclusive`'s date and expect records from subsequent days.

### 8.2. `CassandraTemplate`: Building Typed `Query` Predicates

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public List<TelemetryRecord> findWithTemplate(
        CassandraTemplate template, String tenantId, LocalDate day,
        Instant fromInclusive, Instant toExclusive) {

    Query query = Query.query(Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("event_day").is(day))
            .and(Criteria.where("occurred_at").gte(fromInclusive))
            .and(Criteria.where("occurred_at").lt(toExclusive))
            .limit(50);

    return template.select(query, TelemetryRecord.class);
}
```

In this example, the full partition key is provided; `Query` and mapping translate values using entity metadata. Even with `CassandraTemplate`, Cassandra's constraints on **clustering order, partition keys, and `LIMIT`** still apply.

### 8.3. `CqlTemplate` and Java Driver: Reading Raw Rows

`CqlTemplate` works at a lower CQL level; Java Driver 4 provides typed getters on `Row`, such as:

```java
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.data.CqlDuration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;

// row is a Row returned from CqlTemplate or CqlSession.
LocalDate day = row.getLocalDate("event_day");
Instant occurredAt = row.getInstant("occurred_at");
LocalTime timeOfDay = row.getLocalTime("time_of_day");
CqlDuration window = row.getCqlDuration("processing_window");
```

At this layer, the application explicitly chooses getters and maps rows; with Repositories or `CassandraTemplate`, Spring Data mapping handles most of that work. When a CQL value may be `null`, check for null and apply domain rules before using it.

## 9. Filtering by a User's Local Day: Do Not Assume a Fixed 24 Hours

Suppose an API needs "all events on March 8, 2026 in New York." That local date includes a DST spring-forward transition, so the **calendar day** is not 24 hours long.

Computing the proper bounds:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("America/New_York");
LocalDate userDay = LocalDate.of(2026, 3, 8);

Instant fromInclusive = userDay.atStartOfDay(zone).toInstant();
Instant toExclusive = userDay.plusDays(1)
        .atStartOfDay(zone).toInstant();

// This window is 23 hours long in New York on the DST transition day.
```

Using a **`[fromInclusive, toExclusive)`** interval avoids end-of-day bugs caused by differing `timestamp` and application precision. It also lets consecutive days chain seamlessly without counting a boundary millisecond twice.

However, queries on `telemetry_by_tenant_day` partition by **UTC day**. Converting a local day window to UTC can span **two different `event_day` partitions**. The service must determine which UTC dates intersect the window and query each partition, or introduce a different read table if this is a hot access pattern. You cannot simply pass `userDay` into `event_day` when writers bucket by UTC date.

Determining whether a time window reads multiple partitions is part of **query design before writing repositories**; adding a date-conversion annotation will not prevent Cassandra fan-out.

## 10. Common Pitfalls

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Using `LocalDateTime` as an absolute instant | Same data shifts by hours when servers run in different zones | Use `Instant` for `timestamp`; convert `LocalDateTime` using an explicit `ZoneId` |
| Querying with client-timezone `LocalDate` against UTC-partitioned writes | Missing or unfound events | Standardize bucketing rules and convert ranges to UTC before resolving partitions |
| Assuming `time` includes date or time zone | Cannot reconstruct appointment instants | Store date and `ZoneId` alongside `time` when needed |
| Assuming `timestamp` preserves nanoseconds | Sub-millisecond digits lost on readback or duplicate clustering keys | Truncate to milliseconds and add a tie-breaker key |
| Converting month-bearing `CqlDuration` to `Duration` via fixed seconds | Incorrect end dates across months or DST | Preserve calendar semantics; use `Period`/`ZonedDateTime` per business rules |
| Using `duration` in a primary key or for sorting | Rejected by CQL or lacks deterministic comparison order | Use `timestamp`/epoch/fixed numeric columns for sortable durations |
| Using `duration` in place of TTL | Misunderstood units and expiration times | TTL is in seconds; define expiry semantics explicitly |
| Table-wide filtering via `WHERE occurred_at BETWEEN ...` | Query violates partition key rules | Partition by tenant/bucket; bound and control fan-out |
| Paginating via `OFFSET` or full-table `COUNT(*)` | Excessive reads and high latency | Use paging state/cursors by clustering key, limit, and bucket |
| Using arbitrary string formats for timestamps | Parsing inconsistencies or offset drift across environments | Bind `Instant`; standardize an interchange format with explicit offset |

## 11. Pre-Production Checklist

1. **Clarify semantics:** is the column a calendar date, time of day, absolute instant, or calendar-component duration?
2. **Choose Java types:** prefer `LocalDate`, `LocalTime`, `Instant`, and `CqlDuration` aligned with CQL; add custom converters only with well-defined conversion rules.
3. **Lock down time zones at boundaries:** store `ZoneId` when reconstructing local schedules; store event instants as `Instant`.
4. **Account for precision:** Cassandra `timestamp` is millisecond-precision; `time` supports nanoseconds; add tie-breaker keys for stable ordering.
5. **Design queries first:** every `WHERE` and `ORDER BY` must align with partition/clustering columns; an API fetching one local day may span multiple UTC buckets.
6. **Control retention:** TTL is in seconds—clarify fixed 24-hour vs calendar expiration and evaluate tombstone impact.
7. **Test edge cases:** midnight, New Year's Eve, leap days, DST transitions, same-millisecond events, and multi-region time zones.
8. **Monitor consistency and performance:** track conversion errors, p95/p99 latency, paging, fan-out, and read accuracy against query contracts.

## 12. Self-Check Exercises

**Exercise A.** A scheduling system in `Asia/Ho_Chi_Minh` receives `2026-11-25` and `09:30`. Can you write `09:30` straight into a `timestamp` column?

**Suggested Answer:** Not directly. You must combine `LocalDate`, `LocalTime`, and `ZoneId`, apply zone rules, and then derive an `Instant`. If the business rule is a recurring schedule ("09:30 every day"), store the local time and zone rather than a single `Instant`.

**Exercise B.** A sensor emits two events at `07:30:00.123456Z` and `07:30:00.123789Z`, with CQL `timestamp` as the sole clustering key in the same partition. What is the risk?

**Suggested Answer:** Both truncate to `07:30:00.123Z` at millisecond precision and collide on the row key. Add `event_id` to the clustering key to keep both rows distinct with a stable order.

**Exercise C.** A policy states "expiration extends by 1 month from activation date." Should you convert `1mo` into 30 × 86,400 seconds and add it to `Instant`?

**Suggested Answer:** No, if the requirement is by calendar month. Apply rules using `LocalDate`/`ZonedDateTime` with `Period` or the calendar components of `CqlDuration`, because month lengths vary.

**Exercise D.** A table is partitioned by `(tenant_id, event_day_utc)`, while the UI filters by a local day in New York. Is a single repository call passing `event_day_utc = userDay` guaranteed to return complete data?

**Suggested Answer:** No. Compute the `[fromInclusive, toExclusive)` `Instant` bounds for the local day, determine which UTC buckets intersect that range, and query those partitions. If fan-out is high, review the data model or restrict query windows.

## Conclusion

In Cassandra, `date`, `time`, `timestamp`, and `duration` answer **four distinct questions**: which calendar date, which time of day, which absolute instant, and which component-based duration. With Spring Data Cassandra and Java Driver 4, the standard corresponding Java types are **`LocalDate`, `LocalTime`, `Instant`, and `CqlDuration`**.

When designing entities and repositories, establish **time zones, precision, bucketing rules, clustering order, and duration semantics** before writing data. Those decisions determine whether CQL queries return accurate results across day and DST boundaries, and whether the application reads efficiently over Apache Cassandra's distributed partition model.
