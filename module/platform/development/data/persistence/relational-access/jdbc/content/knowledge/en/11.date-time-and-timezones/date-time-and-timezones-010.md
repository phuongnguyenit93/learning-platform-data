# Testing Daylight Saving Time Transitions and Day Boundaries in JDBC

Scheduling, order management, or transaction-recording applications often have to answer seemingly simple questions: "At what time did this event occur?", "Which events belong to the user's March 10?", or "Is an appointment at 01:30 valid?" The answers can go wrong on **Daylight Saving Time (DST)** transition days or when converting across timezones.

Within the **Date, Time, and Timezones** chapter of **JDBC**, this lesson focuses on **how to design and test** temporal conversions using Java `java.time`, how to construct accurate date intervals for parameterized SQL queries via `PreparedStatement`, and how to verify values read back through `ResultSet`. The goal is to test both normal days and moments when local clocks jump forward, fall back, or cross into a different date.

## 1. Distinguish Three Concepts Before Writing Tests

| Java Concept | Meaning | Example |
| --- | --- | --- |
| `Instant` | An absolute point on the UTC timeline | `2024-11-03T05:30:00Z` |
| `LocalDateTime` | Date and time on a local clock, **without specifying a timezone** | `2024-11-03T01:30` |
| `ZonedDateTime` | Local date and time paired with a `ZoneId` and the region's historical rules | `2024-11-03T01:30-04:00[America/New_York]` |
| `OffsetDateTime` | Date and time with a UTC offset at a specific point in time | `2024-11-03T01:30-04:00` |
| `LocalDate` | Calendar date, carrying no time or timezone | `2024-11-03` |

**`ZoneId` and `ZoneOffset` are not equivalent.** `America/New_York` is a region with historical DST transition rules; `-05:00` is merely a fixed UTC offset. Using `ZoneOffset.ofHours(-5)` to compute day boundaries in New York around March or November will miss DST shifts.

An `Instant` uniquely pinpoints a position on the timeline. A `LocalDateTime` becomes an absolute instant only once the application knows the timezone and resolves **missing** or **repeated** local hours.

### Connection to SQL and JDBC

| Business data | Recommended Java type | SQL type and notes |
| --- | --- | --- |
| Birth date / calendar date | `LocalDate` | `DATE`; carries no timezone itself |
| Time of day without date or region | `LocalTime` | `TIME`; does not identify an `Instant` |
| Local date and time without region | `LocalDateTime` | `TIMESTAMP` without time zone; does not automatically represent an `Instant` |
| Instant when an event occurred | `Instant` in business layer; UTC `OffsetDateTime` when binding via JDBC 4.2 | `TIMESTAMP WITH TIME ZONE` if DBMS/driver supports the convention properly |
| Appointment in a location's local time | `LocalDateTime` + `ZoneId` + DST resolution policy | May require storing local date-time, zone ID, and offset choice separately, depending on business rules |

**There is no single storage rule that applies uniformly across every database.** `TIMESTAMP WITH TIME ZONE`, UTC normalization, and retention of offsets/zones vary across DBMSs and JDBC drivers. For instance, a column type containing the words "time zone" does not automatically store a `ZoneId` such as `America/New_York`. If business logic needs to remember the original region, store the zone ID in a separate column.

The JDBC examples below adopt an explicit contract: **occurred events are represented as `Instant`, the `occurred_at` column supports `TIMESTAMP WITH TIME ZONE`, and parameters are bound in UTC**. When using another DBMS, verify your driver's mapping instead of assuming all storage behaves identically.

## 2. Which Instants Do DST Transitions Affect?

Many regions adjust clocks seasonally; many others do not observe DST. Transition dates and rules can also change over time due to legislation or historical updates. Use `ZoneId` and the JDK's timezone database (**tzdb**) for calculations rather than hardcoding "spring forward one hour in March, fall back one hour in November" everywhere.

For concrete test cases, consider `America/New_York` in **2024**:

### 2.1. Spring Forward: Nonexistent Local Time (Gap)

On **2024-03-10**, clocks in New York jumped directly from **01:59:59** to **03:00:00**. Local times from **02:00** up to **03:00** never existed in that timezone.

| UTC `Instant` | Time in New York | Remarks |
| --- | --- | --- |
| `2024-03-10T06:59:59Z` | `01:59:59-05:00` | Just before transition |
| `2024-03-10T07:00:00Z` | `03:00:00-04:00` | Immediately after transition |
| None | `2024-03-10 02:30` | Local time **does not exist** |

No `Instant` maps to `2024-03-10T02:30` in `America/New_York`.

If a UI lets users book an appointment at this time, the system must specify whether to **reject it**, **ask for another time**, or **shift it according to business rules**. Do not let Java silently adjust it when strict validation is required.

### 2.2. Fall Back: Repeated Local Time (Overlap)

On **2024-11-03**, clocks in New York turned back from **02:00** to **01:00**. Thus `01:30` occurred **twice**:

| Local time | Offset | UTC `Instant` |
| --- | --- | --- |
| `2024-11-03 01:30` | `-04:00` | `2024-11-03T05:30:00Z` |
| `2024-11-03 01:30` | `-05:00` | `2024-11-03T06:30:00Z` |

Two events can carry the exact same local-time label yet sit 60 minutes apart on the timeline. If you store only `LocalDateTime` without the timezone and selected offset, the data cannot distinguish the two instants.

### 2.3. Detecting Gaps and Overlaps with `ZoneRules`

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

ZoneId zone = ZoneId.of("America/New_York");

LocalDateTime gap = LocalDateTime.of(2024, 3, 10, 2, 30);
List<ZoneOffset> gapOffsets = zone.getRules().getValidOffsets(gap);
// 0 offsets: local time does not exist

LocalDateTime overlap = LocalDateTime.of(2024, 11, 3, 1, 30);
List<ZoneOffset> overlapOffsets =
    zone.getRules().getValidOffsets(overlap);
// 2 offsets: -04:00 and -05:00

LocalDateTime normal = LocalDateTime.of(2024, 2, 15, 10, 0);
List<ZoneOffset> normalOffsets =
    zone.getRules().getValidOffsets(normal);
// 1 offset: local time is uniquely determined
```

You can use the number of valid offsets as a validation step:

- **0 offsets:** gap; reject or handle per scheduling rules.
- **1 offset:** instant is uniquely determined from local date-time and `ZoneId`.
- **2 offsets:** overlap; let the user pick the first or second occurrence, or apply a clearly documented policy.

```java
import java.time.*;
import java.util.List;

public static Instant resolveAppointment(
    LocalDateTime local,
    ZoneId zone,
    ZoneOffset selectedOffset
) {
    List<ZoneOffset> valid = zone.getRules().getValidOffsets(local);

    if (valid.isEmpty()) {
        throw new IllegalArgumentException(
            "Local time does not exist in the selected timezone"
        );
    }
    if (valid.size() > 1 && selectedOffset == null) {
        throw new IllegalArgumentException(
            "Local time occurs twice; an offset must be selected"
        );
    }

    ZoneOffset offset = selectedOffset;
    if (offset == null) {
        offset = valid.get(0); // Only one valid offset remains.
    }
    if (!valid.contains(offset)) {
        throw new IllegalArgumentException(
            "Offset is not valid for the given time and timezone"
        );
    }
    return local.atOffset(offset).toInstant();
}
```

For **events that already occurred**, generally record the absolute instant directly from the clock or event source. For **future appointments in local time**, store or handle sufficient timezone and DST policy metadata. The two domains have different requirements.

## 3. Calendar Day Boundaries Are Not Necessarily 24 Hours Apart

Suppose a user wants to view events on **2024-03-10 in New York**. "Day" here means New York's calendar day, not the UTC day.

The standard search interval is:

```text
[startInclusive, endExclusive)
= [start of local day, start of next local day)
```

For that date:

```text
Start of 2024-03-10 in New York -> 2024-03-10T05:00:00Z
Start of 2024-03-11 in New York -> 2024-03-11T04:00:00Z
Actual span: 23 hours
```

Conversely, **2024-11-03 in New York is 25 hours long**:

```text
Start of 2024-11-03 in New York -> 2024-11-03T04:00:00Z
Start of 2024-11-04 in New York -> 2024-11-04T05:00:00Z
Actual span: 25 hours
```

<details>
<summary>Why can a calendar day differ from 24 hours?</summary>

A local day is the interval during which all instants display the same date under timezone rules. When the offset changes between two consecutive midnights, the duration in seconds changes as well. In regions whose transitions happen right at midnight, even "00:00" might not exist; `LocalDate.atStartOfDay(zone)` returns the earliest valid instant of that day per Java's rules. Certain historical cases even skipped an entire calendar date. Therefore, you must compute the boundaries of **both day starts independently**.

</details>

### 3.1. Helper to Build Safe Day Bounds

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

public final class DayBounds {
    private DayBounds() {}

    public record InstantRange(
        Instant startInclusive,
        Instant endExclusive
    ) {
        public boolean contains(Instant value) {
            return !value.isBefore(startInclusive)
                && value.isBefore(endExclusive);
        }
    }

    public static InstantRange of(LocalDate date, ZoneId zone) {
        Instant start = date.atStartOfDay(zone).toInstant();
        Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();
        return new InstantRange(start, end);
    }
}
```

**Right:** compute `date.plusDays(1).atStartOfDay(zone)` and convert to `Instant`.

**Wrong on DST days:** taking `start.plus(Duration.ofHours(24))`, because that addition assumes every day is exactly 24 hours long.

**Avoid:** querying `BETWEEN start AND end` when `end` is the start of the next day, because `BETWEEN` is inclusive on both ends and can accidentally include records at **00:00 of the next day**.

### 3.2. Different Timezones Yield Different Day Boundaries

For example, the start of **2024-01-01 in `Asia/Ho_Chi_Minh`** corresponds to:

```text
2024-01-01 00:00 +07:00
= 2023-12-31T17:00:00Z
```

A single instant can fall on December 31 in one region and January 1 in another. Therefore, the application must clarify **whose day, in which timezone**: customer, branch, event location, or UTC. Never take `LocalDate.now()` in the server's default timezone as a substitute for a user-selected date.

## 4. Applying Day Boundaries to JDBC Queries

Suppose the `events` table stores absolute event instants in `occurred_at`. On a DBMS supporting `TIMESTAMP WITH TIME ZONE`, an illustrative schema is:

```sql
CREATE TABLE events (
    id          BIGINT PRIMARY KEY,
    occurred_at TIMESTAMP WITH TIME ZONE NOT NULL,
    description VARCHAR(200)
);
```

Actual data types and DDL syntax may vary by vendor; verify with the driver used in production.

Querying events belonging to **one local day** uses a half-open interval:

```sql
SELECT id, occurred_at
FROM events
WHERE occurred_at >= ?
  AND occurred_at < ?
ORDER BY occurred_at, id;
```

Both `?` placeholders are **boundary `Instant` values converted to UTC**, not strings like `2024-03-10 00:00` in a default timezone.

Complete repository example for querying IDs via JDBC 4.2:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class EventRepository {
    private final DataSource dataSource;

    public EventRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<Long> findIdsOnDay(
        LocalDate localDate,
        ZoneId viewerZone
    ) throws SQLException {
        Objects.requireNonNull(localDate, "localDate");
        Objects.requireNonNull(viewerZone, "viewerZone");

        DayBounds.InstantRange bounds =
            DayBounds.of(localDate, viewerZone);

        String sql = """
            SELECT id, occurred_at
            FROM events
            WHERE occurred_at >= ? AND occurred_at < ?
            ORDER BY occurred_at, id
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setObject(
                1,
                bounds.startInclusive().atOffset(ZoneOffset.UTC),
                Types.TIMESTAMP_WITH_TIMEZONE
            );
            ps.setObject(
                2,
                bounds.endExclusive().atOffset(ZoneOffset.UTC),
                Types.TIMESTAMP_WITH_TIMEZONE
            );

            List<Long> ids = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    ids.add(rs.getLong("id"));
                }
            }
            return ids;
        }
    }
}
```

Here `DataSource` supplies `Connection`; `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` even when an exception occurs. When multiple operations must share a single transaction, the caller should manage and pass the `Connection` instead of having each query open its own connection.

When reading instants from the table, you can use `ResultSet.getObject(..., OffsetDateTime.class)` if supported by your driver:

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneId;

// Inside the while (rs.next()) loop:
OffsetDateTime stored = rs.getObject(
    "occurred_at",
    OffsetDateTime.class
);
Instant eventInstant = stored.toInstant();

ZoneId viewerZone = ZoneId.of("America/New_York");
String localDisplay = eventInstant.atZone(viewerZone).toString();
// Display in the timezone chosen by the application.
```

`TIMESTAMP WITH TIME ZONE` and JDBC 4.2 target mapping with `OffsetDateTime`, yet support levels and value normalization depend on the DBMS and driver version. Do not rely on the offset returned from `ResultSet` to infer the original timezone: if you need the original timezone, store `ZoneId` separately. Test write–read round-trips on the **exact database and driver you will deploy**.

## 5. Writing Unit Tests to Verify DST Transitions

Example using **JUnit Jupiter (JUnit 5)** and `java.time` APIs. Pure Java tests require no database connection; they verify the day-interval and gap/overlap algorithms prior to JDBC testing.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.*;
import java.time.zone.ZoneRules;
import java.util.List;
import org.junit.jupiter.api.Test;

class DayBoundsTest {
    private static final ZoneId NEW_YORK =
        ZoneId.of("America/New_York");

    @Test
    void springForwardCreatesNonexistentLocalTime() {
        LocalDateTime missing =
            LocalDateTime.of(2024, 3, 10, 2, 30);
        ZoneRules rules = NEW_YORK.getRules();

        assertTrue(rules.getValidOffsets(missing).isEmpty());
        assertTrue(rules.getTransition(missing).isGap());

        assertEquals(
            LocalDateTime.of(2024, 3, 10, 1, 59, 59),
            Instant.parse("2024-03-10T06:59:59Z")
                .atZone(NEW_YORK).toLocalDateTime()
        );
        assertEquals(
            LocalDateTime.of(2024, 3, 10, 3, 0),
            Instant.parse("2024-03-10T07:00:00Z")
                .atZone(NEW_YORK).toLocalDateTime()
        );
    }

    @Test
    void fallBackCreatesTwoDifferentInstants() {
        LocalDateTime repeated =
            LocalDateTime.of(2024, 11, 3, 1, 30);
        List<ZoneOffset> offsets =
            NEW_YORK.getRules().getValidOffsets(repeated);

        assertEquals(
            List.of(
                ZoneOffset.ofHours(-4),
                ZoneOffset.ofHours(-5)
            ),
            offsets
        );
        assertTrue(
            NEW_YORK.getRules().getTransition(repeated).isOverlap()
        );

        assertEquals(
            Instant.parse("2024-11-03T05:30:00Z"),
            repeated.atOffset(offsets.get(0)).toInstant()
        );
        assertEquals(
            Instant.parse("2024-11-03T06:30:00Z"),
            repeated.atOffset(offsets.get(1)).toInstant()
        );
    }

    @Test
    void springDayHasTwentyThreeHours() {
        DayBounds.InstantRange range = DayBounds.of(
            LocalDate.of(2024, 3, 10), NEW_YORK
        );

        assertEquals(
            Instant.parse("2024-03-10T05:00:00Z"),
            range.startInclusive()
        );
        assertEquals(
            Instant.parse("2024-03-11T04:00:00Z"),
            range.endExclusive()
        );
        assertEquals(
            Duration.ofHours(23),
            Duration.between(
                range.startInclusive(), range.endExclusive()
            )
        );
    }

    @Test
    void fallDayHasTwentyFiveHours() {
        DayBounds.InstantRange range = DayBounds.of(
            LocalDate.of(2024, 11, 3), NEW_YORK
        );

        assertEquals(
            Instant.parse("2024-11-03T04:00:00Z"),
            range.startInclusive()
        );
        assertEquals(
            Instant.parse("2024-11-04T05:00:00Z"),
            range.endExclusive()
        );
        assertEquals(
            Duration.ofHours(25),
            Duration.between(
                range.startInclusive(), range.endExclusive()
            )
        );

        // Both occurrences of 01:30 fall on the same day.
        assertTrue(range.contains(
            Instant.parse("2024-11-03T05:30:00Z")
        ));
        assertTrue(range.contains(
            Instant.parse("2024-11-03T06:30:00Z")
        ));
    }

    @Test
    void rangeIncludesStartButExcludesNextDayStart() {
        DayBounds.InstantRange range = DayBounds.of(
            LocalDate.of(2024, 3, 10), NEW_YORK
        );

        assertFalse(range.contains(
            Instant.parse("2024-03-10T04:59:59Z")
        ));
        assertTrue(range.contains(
            Instant.parse("2024-03-10T05:00:00Z")
        ));
        assertTrue(range.contains(
            Instant.parse("2024-03-11T03:59:59Z")
        ));
        assertFalse(range.contains(
            Instant.parse("2024-03-11T04:00:00Z")
        ));
    }

    @Test
    void localMidnightCanBeOnPreviousUtcDate() {
        ZoneId hoChiMinh = ZoneId.of("Asia/Ho_Chi_Minh");
        DayBounds.InstantRange range = DayBounds.of(
            LocalDate.of(2024, 1, 1), hoChiMinh
        );

        assertEquals(
            Instant.parse("2023-12-31T17:00:00Z"),
            range.startInclusive()
        );
        assertEquals(
            Duration.ofHours(24),
            Duration.between(
                range.startInclusive(), range.endExclusive()
            )
        );
    }
}
```

These dates come from **New York's 2024 DST transition schedule**; do not assert that every year or every timezone transitions on the same dates. For future scheduling problems, test the actual years your business covers and update tzdb across the product lifecycle.

### 5.1. When the Application Computes "Today"

Unit tests should never depend on the CI runner's timezone or wall clock. You can inject a `Clock`:

```java
Clock clock = Clock.fixed(
    Instant.parse("2024-03-10T06:59:59Z"),
    ZoneOffset.UTC
);

LocalDate todayInNewYork =
    LocalDate.now(clock.withZone(ZoneId.of("America/New_York")));
// 2024-03-10

LocalDate todayInTokyo =
    LocalDate.now(clock.withZone(ZoneId.of("Asia/Tokyo")));
// 2024-03-10
```

More critical tests target `Instant` values near midnight, where two timezones produce **different calendar dates**. For example:

```java
Instant moment = Instant.parse("2024-01-01T00:30:00Z");

assertEquals(
    LocalDate.of(2023, 12, 31),
    moment.atZone(ZoneId.of("America/New_York")).toLocalDate()
);
assertEquals(
    LocalDate.of(2024, 1, 1),
    moment.atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate()
);
```

In tests parameterized by timezone, pass `ZoneId` explicitly. Avoid `ZoneId.systemDefault()`, `LocalDate.now()` without `Clock`, or reliance on developer machine configuration.

## 6. JDBC Integration Testing with Boundary-Adjacent Data

Unit tests only verify Java functions. Integration tests must verify the **driver**, **timestamp precision**, **session/connection settings**, **SQL comparisons**, and **result mappings**.

Use a test database with column types matching production; seed `events` with fixture `Instant` values bound as UTC `OffsetDateTime`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.Types;
import java.time.Instant;
import java.time.ZoneOffset;

// Example inside an already-prepared test transaction:
String insertSql =
    "INSERT INTO events (id, occurred_at) VALUES (?, ?)";

try (PreparedStatement ps = connection.prepareStatement(insertSql)) {
    ps.setLong(1, 101L);
    ps.setObject(
        2,
        Instant.parse("2024-03-10T05:00:00Z")
            .atOffset(ZoneOffset.UTC),
        Types.TIMESTAMP_WITH_TIMEZONE
    );
    ps.executeUpdate();
}
```

To avoid discrepancies from differing nano/microsecond precision across DBMSs, the illustrative fixtures use **whole-second precision**. For applications using finer precision, also test rounding/truncation policies on write and read.

### 6.1. Test Dataset for DST Start Day

When querying **2024-03-10** in `America/New_York`, the exact interval is `[2024-03-10T05:00:00Z, 2024-03-11T04:00:00Z)`.

| Fixture ID | Stored UTC instant | Included in result? | Explanation |
| --- | --- | --- | --- |
| 100 | `2024-03-10T04:59:59Z` | No | 1 second before the local day starts |
| 101 | `2024-03-10T05:00:00Z` | Yes | Exact start of day, left boundary included |
| 102 | `2024-03-10T06:59:59Z` | Yes | Right before the 02:00 → 03:00 jump |
| 103 | `2024-03-10T07:00:00Z` | Yes | Right after the jump; no 02:xx instants exist |
| 104 | `2024-03-11T03:59:59Z` | Yes | Final second before the next day's start |
| 105 | `2024-03-11T04:00:00Z` | No | Exact start of the next day, right boundary excluded |

Calling `EventRepository.findIdsOnDay(LocalDate.of(2024, 3, 10), ZoneId.of("America/New_York"))` on a table containing only these six fixtures yields **`[101, 102, 103, 104]`** per the `ORDER BY`.

### 6.2. Test Dataset for DST End Day

For **2024-11-03**, the interval is `[2024-11-03T04:00:00Z, 2024-11-04T05:00:00Z)`.

| Fixture ID | UTC instant | Included in result? | Explanation |
| --- | --- | --- | --- |
| 200 | `2024-11-03T03:59:59Z` | No | Belongs to the previous local day |
| 201 | `2024-11-03T04:00:00Z` | Yes | Exact start of day |
| 202 | `2024-11-03T05:30:00Z` | Yes | First occurrence of 01:30, offset -04:00 |
| 203 | `2024-11-03T06:30:00Z` | Yes | Second occurrence of 01:30, offset -05:00 |
| 204 | `2024-11-04T04:59:59Z` | Yes | Just before the next day |
| 205 | `2024-11-04T05:00:00Z` | No | Exact start of the next day |

The expected result is **`[201, 202, 203, 204]`**. This is a vital verification: both records labeled `01:30` local time must appear once in the result and represent **two distinct `Instant` values**.

An integration test workflow can execute as follows:

1. Start a test-scoped transaction and insert fixtures using `PreparedStatement` with UTC `OffsetDateTime`.
2. Call the repository with the exact `LocalDate` and `ZoneId`, comparing **actual IDs** against the expected list.
3. Read back `occurred_at` values, call `OffsetDateTime.toInstant()`, and verify they preserve the exact `Instant` across the write–read cycle (within the chosen precision).
4. Clean up fixtures via rollback or isolated test cleanup so tests do not interfere with one another.
5. Run on a production-like environment; if the database allows changing session timezones, test under at least two session settings to expose implicit conversions.

**Transaction note:** fixture inserts and queries must see the same data, yet the sample repository opens its own `Connection`. To roll back all fixtures and queries inside a single transaction, provide a repository variant that **accepts a `Connection` from the test** or uses your test framework's transaction management. Do not assume two independent connections share a transaction or see uncommitted data.

## 7. Bugs That Often Surface Only in Production

### 7.1. Adding Exactly 24 Hours to Find End of Day

```java
// Wrong for days with an offset transition:
Instant end = start.plus(Duration.ofDays(1));

// Right: get start of calendar day, then convert to Instant:
Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();
```

This bug typically **drops** one hour on a 25-hour day or **pulls in** one extra hour from the next day on a 23-hour day.

### 7.2. Converting `LocalDateTime` to `Instant` Without Checking DST

```java
LocalDateTime requested =
    LocalDateTime.of(2024, 3, 10, 2, 30);

ZonedDateTime adjusted =
    requested.atZone(ZoneId.of("America/New_York"));
// java.time may shift a gap time to a valid hour;
// that does not mean the user actually chose that time.
```

Similarly, during an overlap, `atZone(zone)` defaults to a valid offset (typically the earlier offset per Java documentation). When the domain needs to distinguish "first" vs. "second," call `ZoneRules.getValidOffsets()` and require an explicit choice.

### 7.3. Using a Fixed UTC Offset Instead of a Timezone Region

`-05:00` cannot substitute for `America/New_York` year-round. For future appointments, today's offset is not necessarily the right offset on the selected date.

### 7.4. Relying Implicitly on Host or Connection Default Timezones

CI machines may run in UTC while laptops run in `Asia/Ho_Chi_Minh`. Conversions through `java.sql.Timestamp`, `getTimestamp()`, or timezone-less SQL types can depend on driver and session config. Specify storage rules, mappings, and display timezones explicitly, then verify on your active driver.

### 7.5. Using `DATE(occurred_at)` to Filter a Day

```sql
-- Be careful: which timezone computes the date?
SELECT id FROM events
WHERE DATE(occurred_at) = ?;
```

Casting a timestamp to a date may use the session timezone rather than the user's chosen zone, and also tends to prevent indexes on `occurred_at` from being utilized. A range `occurred_at >= ? AND occurred_at < ?` with bounds computed in the appropriate zone is easier to verify and typically index-friendly.

### 7.6. Confusing Absolute Time with Future Recurring Schedules

A transaction that **has occurred** can usually be stored as an `Instant`. A meeting **at 09:00 every Monday in New York** is a local-clock rule; if you store only one initial `Instant` and keep adding 7×24 hours to generate subsequent occurrences, the local hour will shift after a DST change. Recurring schedules must preserve local date/time rules plus `ZoneId`, resolving overlaps/gaps per policy.

## 8. Recommended Test Matrix

| Test category | Key inputs | What to confirm |
| --- | --- | --- |
| Normal day | A `LocalDate` in a region with no offset change that day | Interval matches the user-selected day |
| Gap | `2024-03-10T02:30` in New York | Zero valid offsets; rejection/shift policy applied |
| Right before/after gap | `06:59:59Z`, `07:00:00Z` | Jumps from `01:59:59` to `03:00` |
| Overlap | `2024-11-03T01:30` in New York | Two distinct offsets and two `Instant` values |
| DST start day | `2024-03-10` in New York | Day interval spans 23 hours |
| DST end day | `2024-11-03` in New York | Day interval spans 25 hours |
| Midnight | 1s before, exact boundary, 1s after | Left boundary included; next day's boundary excluded |
| Cross-timezone | Same `Instant` in New York and Ho Chi Minh | Can belong to two different `LocalDate` values |
| JDBC write–read | UTC `OffsetDateTime`, same `Instant` | Instant does not shift due to session, driver, or mapping |
| DB precision | Timestamp with fractional seconds | Rounding/truncation behavior is controlled |
| Timezone rule updates | Future dates on the actual JDK/tzdb | Proper tzdb update process and regression tests |

You can use parameterized tests to expand this matrix across multiple `ZoneId` values. However, do not assume every timezone observes DST, or that every DST timezone transitions at 02:00. Tests must reflect the **actual temporal rules governing the selected regions**.

## 9. Self-Check Questions

**Question 1.** Why shouldn't a query for events on 2024-03-10 in New York set `end = start + 24h`?

**Answer:** because DST begins on that date, making it only **23 hours** long in absolute time. You must compute the start of 2024-03-11 using `ZoneId` and convert it to an `Instant`.

**Question 2.** Does `2024-11-03T01:30` in New York identify a unique instant?

**Answer:** no. There are two valid offsets, `-04:00` and `-05:00`, corresponding to two distinct `Instant` values.

**Question 3.** Why is `WHERE occurred_at >= ? AND occurred_at < ?` better than `BETWEEN` when filtering a single day?

**Answer:** because a half-open interval includes the start of the target day while **excluding the start of the next day**. A record falling exactly at midnight will not be counted in two adjacent days.

**Question 4.** A temporal conversion test passes on a laptop yet fails on CI. What should you check first?

**Answer:** JVM default timezone, system `Clock`, timezone database version, database session timezone, how the JDBC driver maps timestamps, and column precision.

**Question 5.** Does storing `TIMESTAMP WITH TIME ZONE` guarantee retrieving `America/New_York`?

**Answer:** no. Many DBMSs normalize or store offsets without retaining the original IANA zone ID. If you need to remember the timezone for interpreting or scheduling under that region's rules, store `ZoneId` separately.

## Summary

To test dates and times reliably in JDBC applications, determine three things before writing SQL: **whether the data is an absolute instant or local calendar time, which timezone defines the day, and what the DST handling policy is**. Use `Instant` for events that occurred, `ZoneId` for determining dates and regional rules, `ZoneRules` for detecting gaps/overlaps, and **`[start of day, start of next day)`** intervals for filtering data.

After unit testing DST milestones and day boundaries, run integration tests against the **real JDBC driver and DBMS**, paying close attention to `PreparedStatement` binding, `ResultSet` reading, and connection timezone settings. That ensures your system returns accurate results on 23-hour days, 25-hour days, and across users in different timezones.
