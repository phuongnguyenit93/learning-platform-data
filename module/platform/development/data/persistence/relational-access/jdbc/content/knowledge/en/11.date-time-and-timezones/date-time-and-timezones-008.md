# Handling Conversions via `Calendar` for Legacy JDBC API Compatibility

In the **Date, Time, and Timezones** chapter, a common source of skew occurs when a Java application already uses `java.time` yet still has to interact with legacy libraries, older JDBC drivers, or method signatures accepting `java.util.Calendar`. For instance, the same instant **02:30 UTC** can be displayed as **09:30 in Vietnam**. If an application writes data using one timezone and reads it back using another, results can be off by several hours even when the SQL executes without error.

JDBC provides overloads such as `PreparedStatement.setTimestamp(..., Calendar)` and `ResultSet.getTimestamp(..., Calendar)` to specify the timezone the driver uses when converting between SQL date-time values and `java.sql` types. This lesson explains how to use these overloads intentionally, how to convert between `Calendar` and `java.time`, and how to distinguish **absolute instants** from **local dates/times** when performing CRUD operations via `DataSource`, `PreparedStatement`, and `ResultSet`.

## 1. Distinguish Data Before Choosing an API

Not every date-time type represents a point on the timeline.

| Business meaning | Example | Modern Java type | Common SQL type |
| --- | --- | --- | --- |
| Date only, no time or timezone | Payment due date 2026-11-17 | `LocalDate` | `DATE` |
| Time on a clock, no date or timezone | Store opens at 09:00 | `LocalTime` | `TIME` |
| Local date and time, timezone unspecified | Meeting at 09:30 on Nov 17 | `LocalDateTime` | `TIMESTAMP` without time zone |
| An absolute instant | Event occurred at 02:30 UTC | `Instant` or `OffsetDateTime` | Depends on design: `TIMESTAMP WITH TIME ZONE` or `TIMESTAMP` under UTC convention |
| Instant paired with a region having historical rules | 09:30 in `Asia/Ho_Chi_Minh` | `ZonedDateTime` | Usually requires storing `ZoneId` separately if original region must be preserved |

**Three core concepts:**

- **`Instant`** identifies a point on the timeline, independent of display timezone.
- **`ZoneId`** such as `Asia/Ho_Chi_Minh` or `America/New_York` identifies a region and its time-change rules over history; **`ZoneOffset`** such as `+07:00` is merely a UTC offset at a single point in time.
- **`LocalDateTime`** holds only a date and clock time. Without knowing a timezone or offset, a unique `Instant` cannot be derived.

`Calendar` holds timezone information and a point in time represented as milliseconds since the epoch, while also allowing access to calendar fields. However, **the `Calendar` parameter in JDBC does not magically give a timezone to a SQL column that does not store one**. It only participates in the conversion performed by the driver.

## 2. When Should You Use `Calendar` with JDBC?

The legacy overloads directly relevant to this lesson:

| Write to `PreparedStatement` | Read from `ResultSet` | Legacy Java type |
| --- | --- | --- |
| `setDate(index, date, calendar)` | `getDate(column, calendar)` | `java.sql.Date` |
| `setTime(index, time, calendar)` | `getTime(column, calendar)` | `java.sql.Time` |
| `setTimestamp(index, timestamp, calendar)` | `getTimestamp(column, calendar)` | `java.sql.Timestamp` |

Under the JDBC contract, the driver uses the supplied `Calendar` to govern how SQL date-time values are converted, rather than relying solely on the JVM's default timezone. Exact details per SQL type, precision, and zoned columns can still vary across drivers and DBMSs.

Use `Calendar` when:

1. A legacy API strictly accepts or returns `Calendar`.
2. An older driver or persistence layer uses `java.sql.Date`, `Time`, or `Timestamp` and requires specifying the conversion timezone.
3. The system has an explicit contract that a timezone-less `TIMESTAMP` column is written and read in the same timezone, such as UTC.

When your application and driver support JDBC 4.2 or higher, prefer direct `java.time` mappings via `setObject`/`getObject` for suitable SQL types. `Calendar` is a compatibility bridge; there is no need to introduce it into every new date-time operation.

## 3. Converting Correctly Between `Calendar` and `java.time`

### Converting an Instant and Timezone to `Calendar`

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.Calendar;
import java.util.TimeZone;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant eventInstant = Instant.parse("2026-11-17T02:30:00Z");

Calendar legacy = Calendar.getInstance(TimeZone.getTimeZone(zone));
legacy.setTimeInMillis(eventInstant.toEpochMilli());

System.out.println(legacy.get(Calendar.HOUR_OF_DAY)); // 9
System.out.println(legacy.get(Calendar.MINUTE));      // 30

// Convert back: retrieve the same absolute instant.
Instant restoredInstant = Instant.ofEpochMilli(legacy.getTimeInMillis());
ZonedDateTime displayed = restoredInstant.atZone(zone);
System.out.println(displayed); // 2026-11-17T09:30+07:00[Asia/Ho_Chi_Minh]
```

Key takeaways:

- `legacy.getTimeInMillis()` is an absolute point in time in milliseconds; it **does not add 7 hours** simply because `Calendar` displays in Vietnam time.
- `Calendar` has millisecond resolution. Converting an `Instant` with nanoseconds to `Calendar` loses sub-millisecond precision.
- `Calendar` is mutable and not thread-safe to share across threads. Create a new instance for each conversion or JDBC operation.

If you have a `ZonedDateTime` and need a `GregorianCalendar`, Java supports direct conversion:

```java
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.GregorianCalendar;

ZonedDateTime scheduled = ZonedDateTime.of(
        2026, 11, 17, 9, 30, 0, 0,
        ZoneId.of("Asia/Ho_Chi_Minh"));

GregorianCalendar legacyCalendar = GregorianCalendar.from(scheduled);
ZonedDateTime restored = legacyCalendar.toZonedDateTime();
```

`restored` represents the same instant and timezone at millisecond resolution. Conversely, copying only year/month/day/hour fields while dropping `ZoneId` can turn one instant into another.

**Note when accessing `Calendar` fields:** months are 0-based (`Calendar.JANUARY == 0`), whereas months in `LocalDate`/`LocalDateTime` are 1-based. `Calendar.HOUR` uses a 12-hour clock, while `Calendar.HOUR_OF_DAY` uses a 24-hour clock.

### Do Not Silently Accept Invalid Timezone Names

`TimeZone.getTimeZone("VietNam/TyPo")` can silently fall back to GMT when given an invalid ID. For region names coming from configuration or user input, validate with `ZoneId.of(...)` first:

```java
ZoneId zone = ZoneId.of(configuredZoneId); // Invalid ID -> DateTimeException
TimeZone timeZone = TimeZone.getTimeZone(zone);
Calendar calendar = Calendar.getInstance(timeZone);
```

## 4. Writing and Reading `TIMESTAMP` Consistently via `Calendar`

Suppose a legacy audit system uses a **timezone-less** `TIMESTAMP` column and stipulates that every value in the column is interpreted in UTC.

```sql
CREATE TABLE legacy_audit_event (
    id          BIGINT PRIMARY KEY,
    occurred_at TIMESTAMP NOT NULL
);
```

A consistent JDBC flow creates a `Timestamp` from an `Instant`, then uses a UTC `Calendar` for **both writing and reading**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Calendar;
import java.util.Optional;
import java.util.TimeZone;
import javax.sql.DataSource;

public final class LegacyAuditRepository {
    private final DataSource dataSource;

    public LegacyAuditRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    private static Calendar utcCalendar() {
        // Fresh instance on every call; never share Calendar across threads.
        return Calendar.getInstance(TimeZone.getTimeZone(ZoneOffset.UTC));
    }

    public void insert(long id, Instant when) throws SQLException {
        String sql = """
                INSERT INTO legacy_audit_event (id, occurred_at)
                VALUES (?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            statement.setTimestamp(2, Timestamp.from(when), utcCalendar());
            statement.executeUpdate();
        }
    }

    public Optional<Instant> findOccurredAt(long id) throws SQLException {
        String sql =
                "SELECT occurred_at FROM legacy_audit_event WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return Optional.empty();
                }

                Timestamp raw =
                        result.getTimestamp("occurred_at", utcCalendar());

                // NOT NULL column per schema.
                return Optional.of(raw.toInstant());
            }
        }
    }
}
```

*This example uses Java 15+ SQL text blocks; on older Java versions, replace with regular strings.* `DataSource` supplies connections, `PreparedStatement` parameterizes the SQL, and `try-with-resources` closes the connection, statement, and result set.

With `Instant.parse("2026-11-17T02:30:00Z")`, if the driver adheres to this convention, the `TIMESTAMP` column will store the date-time corresponding to **2026-11-17 02:30:00** in UTC. When read back with the same UTC `Calendar`, the result is the exact same `Instant`.

If you write with UTC but read with `Asia/Ho_Chi_Minh`, the driver may interpret 02:30 as Vietnam time, shifting the resulting instant by **7 hours** in this example. Both sides must adhere to the **same time interpretation contract**, not merely call the same method names.

> **Important limitation:** `TIMESTAMP` behavior still depends on the DB, actual column type, connection session timezone, driver, and fractional-second precision. Always verify round-trips on your target DBMS. Passing a UTC `Calendar` alone does not guarantee every database stores UTC.

## 5. Extra Care with `DATE`: Preserving the Calendar Date

A `DATE` column represents a **calendar date**, not an instant at 00:00 UTC. Thus, the goal when reading/writing `DATE` is to keep `LocalDate` intact, even when the JVM runs in a different timezone.

In the legacy API, `java.sql.Date` still holds an internal millisecond value. `java.sql.Date.valueOf(localDate)` uses conversion rules tied to the JVM's default timezone. If you construct a `Date` using the JVM default and then pass a `Calendar` in a different timezone to `setDate`, the date can shift to the previous or next day.

Compatibility example when the contract requires converting `DATE` using `Asia/Ho_Chi_Minh`:

```java
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Calendar;
import java.util.TimeZone;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate dueDate = LocalDate.of(2026, 11, 17);

// Build java.sql.Date from start of day IN the same zone used for binding.
long millis = dueDate.atStartOfDay(zone).toInstant().toEpochMilli();
Date legacyDate = new Date(millis);
Calendar writeCalendar =
        Calendar.getInstance(TimeZone.getTimeZone(zone));

// Example: statement has a DATE parameter at index 1.
statement.setDate(1, legacyDate, writeCalendar);

// Example: result points to a row with a due_date column.
Calendar readCalendar =
        Calendar.getInstance(TimeZone.getTimeZone(zone));
Date readDate = result.getDate("due_date", readCalendar);

LocalDate restoredDueDate = null;
if (readDate != null) {
    Calendar fields = Calendar.getInstance(TimeZone.getTimeZone(zone));
    fields.setTimeInMillis(readDate.getTime());
    restoredDueDate = LocalDate.of(
            fields.get(Calendar.YEAR),
            fields.get(Calendar.MONTH) + 1,
            fields.get(Calendar.DAY_OF_MONTH));
}
```

This is an **illustrative snippet used inside a method with active `statement` and `result`**; both must come from a real `PreparedStatement`/`ResultSet` matching the SQL query. It avoids `Date.valueOf` depending on the JVM default timezone when passing another `Calendar` to JDBC. A cleaner approach on drivers supporting JDBC 4.2 is passing `LocalDate` directly.

Similarly, `TIME` holds only time of day. If using `java.sql.Time` with `setTime/getTime` and `Calendar`, clarify how the driver converts without a date and offset; applying a DST-observing timezone to a date-less time can create ambiguity. For pure `TIME` data, prefer `LocalTime` via JDBC 4.2 whenever possible.

## 6. Replacing Legacy APIs with `java.time` Mappings Where Appropriate

JDBC 4.2 defines support for common modern date-time mappings; the driver and DBMS must implement them properly:

```java
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.OffsetDateTime;

// Statements and matching column types are already prepared.
statement.setObject(1, LocalDate.of(2026, 11, 17));          // SQL DATE
statement.setObject(2, LocalTime.of(9, 30));                // SQL TIME
statement.setObject(3, LocalDateTime.of(2026, 11, 17, 9, 30)); // SQL TIMESTAMP

LocalDate date = result.getObject("due_date", LocalDate.class);
LocalTime time = result.getObject("opening_time", LocalTime.class);
LocalDateTime localTimestamp =
        result.getObject("appointment_at", LocalDateTime.class);

// When DB/driver supports TIMESTAMP WITH TIME ZONE:
OffsetDateTime recordedAt =
        result.getObject("recorded_at", OffsetDateTime.class);
```

In this example, `statement` and `result` represent queries with matching parameters and columns. The `OffsetDateTime` mapping applies when the SQL type and driver support offset values. **`Instant` is not a universal JDBC 4.2 mapping you can assume every driver supports via `setObject`/`getObject`.** When `Instant` is needed with legacy APIs, use `Timestamp.from(instant)` and `timestamp.toInstant()` under a consistent timezone contract as shown above.

A `TIMESTAMP WITH TIME ZONE` column does not necessarily retain a **`ZoneId` name** such as `America/New_York`: many systems store only a normalized instant or offset. If reopening an appointment under local timezone rules is required, store the zone ID separately, such as in a `zone_id VARCHAR(64)` column.

## 7. Timezones with Daylight Saving Time (DST): `Calendar` Cannot Resolve Ambiguity

Consider `America/New_York` in 2026:

- During spring forward, **02:30 on 2026-03-08** does not exist on local clocks.
- During fall back, **01:30 on 2026-11-01** occurs twice with two different offsets.

With `LocalDateTime` data, you must establish rules when a time falls into a nonexistent or repeated window. `Calendar` may normalize or pick an interpretation silently without the application noticing. Before converting to legacy APIs, validate the offset:

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime local = LocalDateTime.of(2026, 11, 1, 1, 30);

List<ZoneOffset> offsets = zone.getRules().getValidOffsets(local);
if (offsets.size() == 0) {
    throw new IllegalArgumentException("Local time does not exist");
}
if (offsets.size() > 1) {
    throw new IllegalArgumentException("Local time is repeated: offset must be chosen");
}

ZonedDateTime resolved =
        ZonedDateTime.ofStrict(local, offsets.get(0), zone);
```

For repeated times, a valid application may **prompt the user to choose an offset** rather than throwing an error as in the sample above. Only after resolving the exact offset should you convert `resolved.toInstant()` to `Timestamp` or `Calendar`. This rule is critical for scheduling, time-sensitive payments, and auditing.

## 8. Common Pitfalls and How to Prevent Them

| Pitfall | Why it happens | How to handle |
| --- | --- | --- |
| `setTimestamp` with UTC, `getTimestamp` with another timezone | The same `TIMESTAMP` value is interpreted in two timezones | Define storage contract clearly; use consistent timezone in both directions |
| Omitting `Calendar` in legacy APIs | Driver may use the JVM default timezone | Use `Calendar` overloads when conversion contract needs an explicit timezone |
| Treating `LocalDateTime` as if it were already `Instant` | Local date-time lacks offset or zone | Determine `ZoneId` and resolve DST before converting to `Instant` |
| Calling `TimeZone.getTimeZone` with a typo | May silently fall back to GMT | Validate zone name using `ZoneId.of` |
| Sharing a `static` `Calendar` across threads | `Calendar` is mutable and not thread-safe | Create a new instance per operation |
| Using `Date.valueOf(LocalDate)` then binding with a non-JVM `Calendar` | Can shift dates on `DATE` columns | Use JDBC 4.2 `LocalDate` or construct/convert legacy objects in the same zone |
| Relying on `Calendar` to preserve nanoseconds | `Calendar` only has millisecond resolution | Keep `Instant`/`Timestamp` when nanoseconds matter; verify SQL column precision |
| Confusing `TIMESTAMP` with `TIMESTAMP WITH TIME ZONE` | Different semantics and conversion rules across DBs | Check the real column type and driver behavior |
| Ignoring SQL `NULL` | Object getters can return `null` | Check retrieved values before converting |

### Round-Trip Verification on Real Systems

With your active JDBC driver, perform write → read → compare across these scenarios:

1. An instant near UTC midnight that has already crossed into the next day in Vietnam; verify no date/hour shift occurs.
2. JVM running under different default timezones; results for the same record must obey the chosen contract.
3. `DATE` right before/after a DST transition in a DST region; the date value must remain unchanged.
4. Missing or repeated DST times; the application enforces the proper handling policy.
5. `NULL` and values with sub-millisecond fractional seconds; confirm how the driver and SQL column retain or round precision.

## 9. Hands-On Scenario

A JDBC system must both call a legacy auditing API accepting `Calendar` and store events in the `legacy_audit_event` table under a UTC convention.

```java
import java.time.Instant;
import java.time.ZoneId;
import java.util.Calendar;
import java.util.TimeZone;

Instant event = Instant.parse("2026-11-17T02:30:00Z");
ZoneId displayZone = ZoneId.of("Asia/Ho_Chi_Minh");

// Serve legacy API that displays/accepts Calendar in Vietnam time.
Calendar forLegacyApi =
        Calendar.getInstance(TimeZone.getTimeZone(displayZone));
forLegacyApi.setTimeInMillis(event.toEpochMilli());

// Need to save to DB: use the Instant directly, do not extract Calendar hour fields
// and manually subtract 7 hours.
Instant forDatabase = Instant.ofEpochMilli(forLegacyApi.getTimeInMillis());

// Repository in section 4 binds Timestamp with a UTC Calendar.
repository.insert(42L, forDatabase);
Instant restoredEvent = repository.findOccurredAt(42L).orElseThrow();

System.out.println(restoredEvent.equals(event)); // true if DB keeps sufficient precision
```

This snippet assumes `repository` is an initialized `LegacyAuditRepository` backed by a `DataSource` and key `42` is not yet used. Exact comparison depends on column/driver precision and the verified timezone contract.

**Key takeaway:** In JDBC, `Calendar` is a compatibility tool for supplying **timezone conversion context** to legacy `java.sql` APIs. Use `Instant` for absolute instants, `LocalDate`/`LocalTime` for pure dates and times, `LocalDateTime` for local times, and `ZoneId` when regional rules apply. Maintain a clear read/write convention, validate DST transitions, and verify real driver behavior before deploying.
