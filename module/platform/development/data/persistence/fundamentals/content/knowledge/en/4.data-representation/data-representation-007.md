# Representing Dates, Times, Time Zones, and Time Precision

> **Chapter:** Data Representation  
> **Module:** `DATA_PERSISTENCE_FUNDAMENTALS` — fundamentals of durable persistence in Java, from data models, schemas, queries, and indexes to transactions, isolation, concurrency control, connection error handling, schema evolution, security, backups, and performance.

In a scheduling application, the phrase "appointment at 09:00 on 21/11/2026" is not enough to identify a single point in time: **09:00 where, under which time zone rules, and to what precision—seconds, milliseconds, or microseconds?** Likewise, "date of birth," "order creation instant," "09:00 every Monday," and "query execution duration" all require different data types.

If represented poorly, a Java application can store shifted hours, miss records at day boundaries, double-book during Daylight Saving Time (DST) transitions, lose fractional seconds, or compare timestamps inaccurately after reading back from the database. These bugs directly impact transaction correctness, indexing, auditing, and data recovery.

After this lesson, learners will be able to:

- Distinguish **absolute instants** (`instant`), **civil date/time** (`civil time`), **UTC offsets** (`offset`), and **rule-governed time zones** (`time zone`).
- Choose appropriate `java.time` and SQL types for events, appointments, birthdays, and recurring schedules.
- Explain `TIMESTAMP WITH TIME ZONE` and `TIMESTAMP WITHOUT TIME ZONE` in PostgreSQL without guessing from type names.
- Handle nonexistent hours and repeated hours in regions observing DST.
- Preserve precision across Java, JDBC, database, and JSON boundaries; use half-open intervals for local-date queries.
- Identify clock sources, event occurrence time vs. ingestion time, and operational testing requirements.

## 1. Four Non-Interchangeable Concepts

| Concept | Example | What It Tells You | What It Does **Not** Tell You |
| --- | --- | --- | --- |
| **Calendar date** | `2026-11-21` | A date on a calendar | A point on the global timeline |
| **Local date-time** | `2026-11-21 09:00` | Year, month, day, hour components | UTC offset or geographic region |
| **UTC offset** | `+07:00`, `-04:00` | Fixed offset from UTC at a given moment | Past or future clock transition rules |
| **Regional time zone** | `Asia/Ho_Chi_Minh`, `America/New_York` | Historical and future rules mapping local time ↔ instant | A single constant offset valid for every day |
| **Instant** | `2026-11-21T02:00:00Z` | An exact point on the global timeline | How a user wants it displayed on a local calendar |

For instance, `2026-11-21T09:00:00+07:00` and `2026-11-21T02:00:00Z` denote **the exact same instant**. However, keeping only `+07:00` does not indicate whether the user is in `Asia/Ho_Chi_Minh` or another zone sharing that offset at that time. An offset suffices to pinpoint a specific instant; a **zone ID** is required when local calendar rules must be respected, especially for future appointments or recurring schedules.

```mermaid
flowchart LR
    A["LocalDateTime<br/>2026-11-21 09:00"] --> B{"Valid ZoneId / Offset?"}
    B -- "Yes" --> C["Instant<br/>2026-11-21T02:00:00Z"]
    B -- "No" --> D["Instant not uniquely determined"]
    C --> E["Store event timestamp / compare / sort"]
    C --> F["Display in viewer's ZoneId"]
    F --> G["09:00 Asia/Ho_Chi_Minh"]
```

**UTC is not a user-selected location for every appointment.** UTC is an excellent standard for storing when an event happened; civil schedules, however, depend on zones. Converting all date-time strings to UTC while discarding the user's chosen zone can destroy the meaning of "09:00 New York time every Monday."

## 2. Choosing `java.time` Types by Business Meaning

Prefer Java's `java.time` API over `java.util.Date`/`Calendar` in new designs:

| Need | Java Type | Example | Why |
| --- | --- | --- | --- |
| Birthdays, effective dates without time | `LocalDate` | `2026-11-21` | Calendar date independent of offsets |
| Recurring local opening hours | `LocalTime` | `09:00` | Not tied to a single date or instant |
| User-entered local appointment time | `LocalDateTime` | `2026-11-21T09:00` | Preserves local schedule intent; needs zone/offset to resolve an instant |
| Order creation, commit, event occurrence | `Instant` | `2026-11-21T02:00:00Z` | Compares absolute moments independent of display zone |
| Client-sent timestamp with offset | `OffsetDateTime` | `2026-11-21T09:00+07:00` | Pinpoints an instant and retains payload offset |
| Schedule displayed under regional rules | `ZonedDateTime` | `09:00 Asia/Ho_Chi_Minh` | Carries zone ID and translation rules to instant |
| Measured elapsed time between two instants | `Duration` | `PT30M` | Seconds/nanoseconds on the timeline |
| Calendar-based span | `Period` | `P1M` | Adds one calendar month, not a fixed number of seconds |
| IANA zone and offset | `ZoneId` / `ZoneOffset` | `America/New_York` / `-05:00` | Distinguishes regional rules from an offset at one instant |

A quick self-check: if changing a user's display time zone **must keep the underlying value unchanged**, you likely need `Instant`. If a user says "the 15th of every month" or "09:00 in the chosen city," store the calendar intent via `LocalDate`/`LocalTime` and `ZoneId`, not just a single instant.

### How Does `Duration` Differ from `Period`?

Across a DST transition, adding `Duration.ofDays(1)` adds **24 elapsed hours**; adding one local calendar day (`plusDays(1)` on `ZonedDateTime`) can span **23 or 25 hours**. Likewise, `Period.ofMonths(1)` cannot be replaced by a fixed number of seconds because months vary in length.

```java
import java.time.Duration;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId ny = ZoneId.of("America/New_York");
ZonedDateTime beforeDst = ZonedDateTime.of(2026, 3, 7, 12, 0, 0, 0, ny);
ZonedDateTime nextCalendarDay = beforeDst.plusDays(1);
ZonedDateTime after24Hours = beforeDst.plus(Duration.ofHours(24));
// nextCalendarDay: 12:00 on 08/03 (New York local time).
// after24Hours:    13:00 on 08/03, because clocks sprang forward to 03:00 that day.
```

Never use a fixed millisecond offset to mean "tomorrow at 09:00 in region X" when the domain follows local civil calendars.

## 3. Mapping Java and SQL: Pick Column Types Before Writing JDBC

The examples below use PostgreSQL; SQL type behavior and precision can differ across DBMSs and drivers:

| Value to Store | PostgreSQL | Modern Java / JDBC | Notes |
| --- | --- | --- | --- |
| Date only | `DATE` | `LocalDate` | Calendar date, no timezone |
| Time only | `TIME WITHOUT TIME ZONE` | `LocalTime` | Pair with zone/rules when resolving recurring schedules |
| Date-time *without zone* | `TIMESTAMP WITHOUT TIME ZONE` | `LocalDateTime` | Not auto-converted to UTC; stores bare date-time components |
| Absolute point in time | `TIMESTAMP WITH TIME ZONE` / `TIMESTAMPTZ` | `OffsetDateTime` via PostgreSQL JDBC; convert to `Instant` in domain | PostgreSQL normalizes the instant and formats output using the session timezone |
| User-selected IANA zone | Constrained `TEXT` or `VARCHAR` | `ZoneId` in domain, `String` via JDBC | `TIMESTAMPTZ` **does not store zone names** |
| Original offset for reconciliation | `VARCHAR(9)` or `INTEGER` UTC offset seconds | `ZoneOffset` | Store separately only when auditing/keeping original choice |

PostgreSQL stores `TIMESTAMPTZ` as a normalized point in time; `SELECT` output is formatted according to the session's timezone setting. It **does not retain** the client-supplied offset or zone ID string. Conversely, `TIMESTAMP WITHOUT TIME ZONE` carries no offset information; casting a `+07:00` value into a zoneless column strips the offset semantics. Avoid ambiguous casts, especially with string literals and server default timezones.

Illustrative PostgreSQL session example:

```sql
SET TIME ZONE 'UTC';

SELECT
    TIMESTAMPTZ '2026-11-21 09:00:00+07:00' AS absolute_moment,
    TIMESTAMP '2026-11-21 09:00:00' AS local_wall_time;

-- absolute_moment displays as 2026-11-21 02:00:00+00;
-- local_wall_time remains 2026-11-21 09:00:00.
```

**Rule of thumb:** store past events using an *instant* type; store independent local wall times using a *local* type, and store `ZoneId` separately whenever business meaning requires zone rules. Never pick `TIMESTAMP WITHOUT TIME ZONE` thinking "the app only runs in Vietnam": server settings can change, requests can originate across regions, and the business can expand.

## 4. IANA Time Zones, DST, and Nonexistent Times

IANA names such as `Asia/Ho_Chi_Minh` or `America/New_York` refer to versioned timezone rule sets with historical changes that update whenever governments change rules. `UTC+7` or `-05:00` is merely an **offset**; seasonal transitions cannot be inferred from an offset.

For New York in 2026:

- **2026-03-08, 02:30 local:** clocks spring forward from 01:59:59 to 03:00, so `02:30` **does not exist** (*DST gap*).
- **2026-11-01, 01:30 local:** clocks fall back from 02:00 to 01:00, so `01:30` **occurs twice** (*DST overlap*), corresponding to `-04:00` and `-05:00`.
- **2026-11-21, 09:00 in `Asia/Ho_Chi_Minh`:** corresponds to 02:00 UTC under the rules effective on that date.

```mermaid
flowchart TD
    A["User enters LocalDateTime + ZoneId"] --> B["Look up ZoneRules for that date-time"]
    B --> C{"Number of valid offsets"}
    C -- "0: gap" --> D["Reject / ask for alternative time"]
    C -- "1: normal" --> E["Convert to Instant"]
    C -- "2: overlap" --> F["Require choosing first or second occurrence"]
    F --> E
    E --> G["Store Instant + required schedule info"]
```

Java offers convenience methods like `LocalDateTime.atZone(zone)`, yet during DST gaps or overlaps, default rules silently shift the time or pick an offset. For high-consequence appointments or transactions, **do not silently choose on the user's behalf**.

Full validation and resolution example:

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

record ResolvedAppointment(
        LocalDateTime requestedLocal,
        ZoneId zone,
        ZoneOffset selectedOffset,
        Instant instant) {}

final class AppointmentTimeResolver {
    static ResolvedAppointment resolve(
            LocalDateTime local, String zoneName, ZoneOffset chosenOffset) {
        ZoneId zone = ZoneId.of(zoneName);
        List<ZoneOffset> candidates = zone.getRules().getValidOffsets(local);

        if (candidates.isEmpty()) {
            throw new IllegalArgumentException("Local time is in a DST gap");
        }
        if (candidates.size() > 1 && chosenOffset == null) {
            throw new IllegalArgumentException(
                    "Ambiguous local time: require an offset selection");
        }

        ZoneOffset selected = chosenOffset == null
                ? candidates.get(0)
                : chosenOffset;
        if (!candidates.contains(selected)) {
            throw new IllegalArgumentException(
                    "Offset is not valid for this zone and local time");
        }

        Instant instant = ZonedDateTime.ofLocal(local, zone, selected).toInstant();
        return new ResolvedAppointment(local, zone, selected, instant);
    }
}
```

Here, `chosenOffset` only confirms one of the valid offsets for the **entered date and zone**; any offset outside that list is rejected. When a local time falls in a DST gap, the API can return an error requesting another time; during an overlap, the UI can explicitly ask for the "first occurrence" (`-04:00`) or "second occurrence" (`-05:00`).

**Recurring schedules have distinct rules:** "09:00 Monday mornings in New York" should store `LocalTime`, recurrence rules, and `ZoneId`, then resolve each occurrence's instant using the timezone rules effective on that date. Storing only the first instant and repeatedly adding `7 × 24` hours shifts the displayed hour after DST transitions. Likewise, when a country changes its timezone laws, the system needs a policy deciding whether future appointments preserve the *promised local civil hour* or the *locked-in instant*.

## 5. PostgreSQL Schema for Zone-Aware Appointments

Suppose a user books a *one-off* appointment and needs both fast lookup by absolute time and exact review of the requested wall time and zone. A schema can retain both the resolved instant and the schedule intent:

```sql
CREATE TABLE appointment (
    appointment_id UUID PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    starts_at TIMESTAMPTZ(6) NOT NULL,
    requested_local TIMESTAMP(6) WITHOUT TIME ZONE NOT NULL,
    zone_id TEXT NOT NULL,
    chosen_offset TEXT NOT NULL,
    created_at TIMESTAMPTZ(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    version INTEGER NOT NULL DEFAULT 0 CHECK (version >= 0),
    CHECK (length(zone_id) BETWEEN 1 AND 100)
);

CREATE INDEX idx_appointment_customer_start
    ON appointment (customer_id, starts_at, appointment_id);
```

`starts_at` is the **resolved** instant, used for comparison, sorting, and finding appointments in a UTC window. `requested_local`, `zone_id`, and `chosen_offset` preserve what the user picked for auditing and reconciliation if timezone rules change. Validate `ZoneId` and offsets in the application; the SQL `length` check only bounds string length rather than verifying valid timezone IDs.

For business events needing no local intent tracking, such as `payment_committed_at`, storing just `TIMESTAMPTZ` for the instant suffices. For "date of birth," use `DATE`, because storing 00:00 UTC and displaying in another zone can shift it to **the previous day**, corrupting its meaning.

### Writing via JDBC Without Depending on JVM Default Timezone

In PostgreSQL JDBC, `OffsetDateTime` is the standard Java 8+ type for `TIMESTAMPTZ`; `LocalDateTime` maps to `TIMESTAMP WITHOUT TIME ZONE`. `ZonedDateTime` carries extra zone metadata and should not be expected to persist `ZoneId` inside a `TIMESTAMPTZ` column.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.UUID;
import javax.sql.DataSource;

final class AppointmentRepository {
    private final DataSource dataSource;

    AppointmentRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void insert(UUID id, long customerId, ResolvedAppointment value)
            throws SQLException {
        String sql = """
            INSERT INTO appointment
              (appointment_id, customer_id, starts_at,
               requested_local, zone_id, chosen_offset)
            VALUES (?, ?, ?, ?, ?, ?)
            """;
        try (Connection conn = dataSource.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setObject(1, id);
            ps.setLong(2, customerId);
            ps.setObject(3, OffsetDateTime.ofInstant(
                    value.instant().truncatedTo(ChronoUnit.MICROS),
                    ZoneOffset.UTC));
            ps.setObject(4, value.requestedLocal()
                    .truncatedTo(ChronoUnit.MICROS));
            ps.setString(5, value.zone().getId());
            ps.setString(6, value.selectedOffset().getId());
            ps.executeUpdate();
        }
    }
}
```

This example uses Java 17+ and PostgreSQL JDBC supporting JDBC 4.2 temporal types. **Truncating to microseconds** is an intentional policy so Java values and PostgreSQL columns share the same resolution; other systems may choose rounding or rejecting sub-microsecond inputs, provided writes and reads stay consistent. When writing across multiple tables in one business unit of work, wrap statements in an explicit transaction rather than relying on standalone auto-committed `INSERT`s.

Reading back values:

```java
import java.sql.ResultSet;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;

// rs is the ResultSet returned from SELECT.
OffsetDateTime databaseTime = rs.getObject(
        "starts_at", OffsetDateTime.class);
Instant absoluteTime = databaseTime.toInstant();
LocalDateTime requested = rs.getObject(
        "requested_local", LocalDateTime.class);
ZoneId requestedZone = ZoneId.of(rs.getString("zone_id"));
```

Never assume the offset returned by JDBC matches the offset the user entered. For PostgreSQL `TIMESTAMPTZ`, many driver versions normalize returned `OffsetDateTime` values to UTC. When displaying the originally chosen local schedule, reconstruct from `requested_local`/`zone_id` per business policy; when displaying the committed instant in the current zone rules, use `absoluteTime.atZone(requestedZone)`.

## 6. Precision, Resolution, and Clock Skew

At least three distinct meanings are often lumped under "precision":

| Concept | Example | Question to Answer |
| --- | --- | --- |
| **Resolution** | Clock advances in steps of 1 ms or coarser | How finely can two consecutive clock reads be distinguished? |
| **Representational precision** | Java `Instant` holds nanoseconds; PostgreSQL timestamps typically hold microseconds | How many fractional second digits are stored and returned? |
| **Clock accuracy** | Machine clock drifts from UTC by several seconds | How far is the observed timestamp from true reference time? |

Java's `Instant` stores nanoseconds (`0..999_999_999`), yet **does not guarantee `Instant.now()` actually measures time to nanosecond granularity**; real clock resolution and accuracy depend on OS, hardware, and time synchronization. PostgreSQL `TIMESTAMP`/`TIMESTAMPTZ` typically stores microsecond resolution; `(6)` requests up to 6 fractional second digits without magically creating true microsecond measurement accuracy.

Example of precision loss across the database:

```text
Java Instant:              2026-11-21T02:00:00.123456789Z
Truncated to microseconds: 2026-11-21T02:00:00.123456000Z
Compact ISO output:        2026-11-21T02:00:00.123456Z
```

Without intentional truncation, driver/database rounding or formatting can make read-back values differ from what was written. For `equals` checks, optimistic locking, deduplication, or round-trip tests, define precision **right at the persistence boundary**. Never use timestamps as unique keys for events that might occur within the same microsecond; use explicit IDs/sequences.

In Java:

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant original = Instant.parse("2026-11-21T02:00:00.123456789Z");
Instant normalized = original.truncatedTo(ChronoUnit.MICROS);
boolean identical = original.equals(normalized); // false
```

**Wall-clock time and elapsed-duration measurement are two separate problems.** Use `Instant.now()` or an injected `Clock` to timestamp events; use `System.nanoTime()` to measure elapsed intervals within the same process because it is designed as a monotonic elapsed-time source. Never interpret `System.nanoTime()` as a Unix timestamp or compare its values across different JVMs. System wall clocks can step backward or forward, so `Instant.now()` is not a strictly monotonic counter.

## 7. Event Time, Receipt Time, and Commit Time: What to Store for Reconciliation?

When a device sends an event or an application receives a network command, multiple timestamps exist:

```mermaid
sequenceDiagram
    participant Device as Device / Client
    participant API as Java API
    participant DB as Database
    Device->>Device: event_occurred_at (device clock)
    Device->>API: Payload + event_occurred_at
    API->>API: received_at (server clock)
    API->>DB: INSERT event in transaction
    DB->>DB: stored_at / committed state
    DB-->>API: Commit succeeds
```

- `event_occurred_at`: timestamp reported by the **event source**; assess trustworthiness and potential device clock skew.
- `received_at`: timestamp when the gateway or service first observed the request; useful for ingestion latency analysis.
- `created_at`/`stored_at`: timestamp when the application/database created the row; **not necessarily equal to transaction commit time**.
- Exact commit timestamps require dedicated specification if business rules truly demand them; `DEFAULT CURRENT_TIMESTAMP` does not automatically equal "wall-clock commit time."

In PostgreSQL, `CURRENT_TIMESTAMP`/`now()` returns **transaction start time**; `statement_timestamp()` returns statement start time, whereas `clock_timestamp()` reads the live clock on each invocation (and can advance mid-statement). Similar functions in other DBMSs behave differently; never swap function names across engines assuming identical semantics.

An audit schema might store all three:

```sql
CREATE TABLE device_event (
    id UUID PRIMARY KEY,
    device_id TEXT NOT NULL,
    event_occurred_at TIMESTAMPTZ(6) NOT NULL,
    received_at TIMESTAMPTZ(6) NOT NULL,
    stored_at TIMESTAMPTZ(6) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    payload JSONB NOT NULL
);
```

Be consistent when selecting time sources and measuring latency: subtracting timestamps from two skewed clocks can yield negative durations even when causal order is valid. For auditing and security, log the timestamping source and expected accuracy, protect historical columns from unauthorized edits, and avoid blindly trusting client-supplied timestamps.

## 8. Querying "One Local Day" Must Use Half-Open Intervals

The query "fetch all appointments on 2026-11-01 in New York" cannot be safely solved by adding **24 hours** to the start of the day, because a DST transition day can be 23 or 25 hours long.

The right approach: compute **start of local day** and **start of next local day in the same zone**, convert both to instants, and filter with `>= start` and `< end`.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("America/New_York");
LocalDate localDate = LocalDate.of(2026, 11, 1);
Instant startInclusive = localDate.atStartOfDay(zone).toInstant();
Instant endExclusive = localDate.plusDays(1).atStartOfDay(zone).toInstant();
// The day 2026-11-01 in New York spans 25 hours because DST ends.
```

```sql
SELECT appointment_id, starts_at
FROM appointment
WHERE customer_id = ?
  AND starts_at >= ?
  AND starts_at < ?
ORDER BY starts_at, appointment_id;
```

In JDBC, bind the two boundaries as `OffsetDateTime.ofInstant(startInclusive, ZoneOffset.UTC)` and `OffsetDateTime.ofInstant(endExclusive, ZoneOffset.UTC)` so the driver sends exact absolute instants. The same reasoning applies to "today in Vietnam" reports: determine the calendar date in `Asia/Ho_Chi_Minh` first, then compute the corresponding UTC interval. Never depend on the container or pod's default timezone.

Advantages of half-open interval queries:

1. Never drops end-of-day timestamps with sub-second fractions finer than Java or DB precision.
2. Never double-counts `00:00` of the following day across adjacent daily ranges.
3. Can leverage a B-tree index on `starts_at` alongside `customer_id`; typically superior to wrapping the column in `DATE(starts_at)` in `WHERE` without a matching expression index.
4. Respects the actual duration of a day in the target zone, including 23/25-hour DST days.

When sorting/paginating by timestamp, watch **pagination stability**: multiple records can share the exact same `starts_at` due to finite precision; add a deterministic tie-breaker such as `appointment_id` to `ORDER BY` and cursor predicates to avoid skipping or duplicating rows.

## 9. API Formats, JSON, and Common Conversion Pitfalls

Use ISO 8601 / RFC 3339 with an explicit offset when an API exchanges **an instant**:

```json
{
  "eventId": "ccfb5d04-3346-4b34-9225-f95c853ee974",
  "occurredAt": "2026-11-21T02:00:00.123456Z"
}
```

For appointments preserving local intent and zone:

```json
{
  "requestedLocal": "2026-11-01T01:30:00",
  "zoneId": "America/New_York",
  "chosenOffset": "-05:00"
}
```

The second payload must be **validated**: the offset must be valid for that exact local time and zone. Resolved to an instant, `01:30-05:00` on 2026-11-01 in New York is the second occurrence of 01:30. With a pure `OffsetDateTime` payload, the offset establishes a unique instant yet does not reveal regional rules for future schedules.

Common pitfalls:

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `LocalDateTime.now()` saved as UTC | Hour shift whenever JVM is not in UTC | Capture via `Instant.now()`, store in an instant type |
| Parsing `2026-11-21 09:00` without zone | Cannot determine a unique instant | Require offset or zone in API contract |
| Storing only `+07:00` for recurring schedules | Loses seasonal/legal offset changes | Store IANA `ZoneId` and recurrence rules |
| Treating `LocalDate` as `00:00 UTC` | Displayed date shifts across zones | Keep `DATE` for calendar dates |
| Using `Timestamp.toString()` for interchange | Format depends on legacy API/timezone | Use explicit ISO serializers with offset/type |
| Comparing nanoseconds across DB round-trips | `equals` fails when DB keeps microseconds | Normalize precision at persistence boundary |
| Defining end of day as `23:59:59.999` | Drops finer fractional seconds or breaks on DST | Use `[start, nextStart)` half-open intervals |
| Using timestamps as unique IDs/sequences | Concurrent events can collide on timestamp | Use explicit unique IDs and sequences |
| Trusting client clocks implicitly | Auditing and ordering break under clock skew | Record source, receipt time, reconciliation rules |

**Unix epochs** are commonly expressed in seconds or milliseconds since the epoch. Avoid naming a field merely `timestamp` and sending a unitless `173...` number; specify `epochSeconds` vs. `epochMillis` in the contract and validate range bounds. Reading seconds as milliseconds (or vice versa) causes massive time errors that still parse into valid dates.

## 10. Transactions, Concurrency, and Time Precision

A timestamp never replaces a transaction ID, version column, or business lock. For instance, two appointment updates read `updated_at`; if the database keeps microseconds, closely spaced updates can collide on timestamp, or `CURRENT_TIMESTAMP` stays constant within one transaction. Use optimistic locking with `version`:

```sql
UPDATE appointment
SET starts_at = ?,
    requested_local = ?,
    zone_id = ?,
    chosen_offset = ?,
    version = version + 1
WHERE appointment_id = ?
  AND version = ?;
```

Accept the update only when `executeUpdate()` affects 1 row; if 0 rows, distinguish missing record from version conflict. This guards against concurrent updates to one record, though it does not prevent overlapping bookings across two different appointment IDs; exclusion constraints or appropriate transaction isolation remain necessary.

**Write completion time differs from client response receipt time.** If the DB commits and the connection drops, the client may not receive the response; on retry, rely on idempotency keys and state lookups rather than inferring from `created_at` or `updated_at`. Time is never sole proof of atomicity or commit outcome.

When migrating a legacy `TIMESTAMP WITHOUT TIME ZONE` column to `TIMESTAMPTZ`, determine **which zone each old row was originally interpreted in**, accounting for historical DST and source systems. A blind `ALTER` can interpret rows under the session timezone and shift instants incorrectly. Consider adding a new column, backfilling with verified rules, deploying dual-compatible code, and reconciling before dropping the old column.

## 11. Testing and Operating Temporal Data

For scheduling features, test at least:

1. **Normal day:** `2026-11-21 09:00 Asia/Ho_Chi_Minh` maps to `2026-11-21T02:00:00Z`.
2. **DST gap:** `2026-03-08 02:30 America/New_York` is rejected or prompts re-selection per policy.
3. **DST overlap:** `2026-11-01 01:30 America/New_York` requires `-04:00` vs. `-05:00`; produces two distinct instants.
4. **Day rollover:** an instant just before/after 00:00 in a target zone is not split into the wrong day or dropped.
5. **Precision:** a 9-fractional-digit timestamp is normalized when stored in PostgreSQL microseconds and matches on read-back.
6. **Multi-environment:** JVM, DB session, and container run with different default timezones while instant read/write remains consistent.
7. **Zone rule updates:** simulate tzdb updates and verify the policy (preserve local hour vs. preserve instant) for future appointments.
8. **Concurrency and retries:** two records at the same timestamp get distinct IDs; updates check `version`; commit timeouts do not create duplicate bookings.

In unit tests, inject `Clock` into services instead of calling uncontrolled `Instant.now()`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
        Instant.parse("2026-11-21T02:00:00Z"), ZoneOffset.UTC);
Instant predictableNow = Instant.now(fixed);
```

In operations, synchronize server clocks reliably, monitor clock skew, and keep JDK/OS/DBMS timezone databases updated under change control. After tzdb upgrades, audit future appointments per business rules. **Temporal correctness** cannot be guaranteed solely by picking `TIMESTAMPTZ` if source clocks drift or conversion rules are unclear.

## 12. Applied Exercises

**Exercise A — Type selection:** An `invoice` table has `invoice_date` (billing date), `created_at` (creation instant), `customer_birthday` (date of birth), and `reminder_time` (09:00 in the customer's zone). Pick Java/SQL types for each and explain which require a zone ID.

**Exercise B — Handling DST:** Users book two appointments at `01:30` on `2026-11-01` in `America/New_York`, one picking `-04:00` and one picking `-05:00`. Convert each to an instant, compute the true elapsed difference, and explain why both display 01:30.

**Exercise C — Day-range queries:** Write Java code computing `startInclusive`/`endExclusive` for `2026-03-08` in New York. Why is `start + 86_400s` unsafe? Propose an index for querying by `customer_id` and `starts_at` range.

**Exercise D — Round-trip:** A device sends `2026-11-21T02:00:00.123456789Z` while the database stores microseconds. Define a truncation or rounding policy, verify read-back equality, and determine whether the timestamp can replace an event ID.

**Exercise E — Migration:** A legacy database stores `meeting_time TIMESTAMP WITHOUT TIME ZONE` in local times across multiple countries without `zone_id`. List external sources needed to recover zones, cases where exact recovery is impossible, and a safe migration procedure.

## 13. Temporal Representation Design Checklist

- [ ] Classify every temporal field as calendar date, local wall time, instant, recurring schedule, or duration.
- [ ] Use suitable `java.time` and SQL types; never depend on default JVM/session timezones.
- [ ] For instants, use explicit-offset formats in APIs and `TIMESTAMPTZ` (or equivalent) in the DB.
- [ ] For local schedules, store IANA `ZoneId` alongside recurrence/local-time intent where needed.
- [ ] Define explicit policies for DST gaps and overlaps.
- [ ] Align fractional-second precision across Java, driver, DB, JSON, and round-trip tests.
- [ ] Use `[start, nextStart)` half-open intervals in the target zone for day filters, including 23/25-hour days.
- [ ] Use explicit IDs and versions for concurrency; never use timestamps as unique keys.
- [ ] Distinguish event occurrence, receipt, storage, and commit times; account for clock skew.
- [ ] Test migrations and tzdb rule updates against future scheduled records.

**Principle to remember:** choose temporal representations by **business meaning**, resolve zone/offset explicitly wherever converting to instants, and declare precision at persistence boundaries. Doing so lets Java applications write, query, and reconcile data accurately across time zones while transactions, indexes, security, backups, and upgrades preserve original temporal semantics.
