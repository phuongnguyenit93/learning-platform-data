# Integrating Date and Time Data with JDBC in Java

## 1. Objectives and Scope

Applications often store birth dates, invoice dates, order creation timestamps, timezone-aware appointments, payment deadlines, or when an event occurred. When passing temporal data through JDBC, the critical question is **whether the value represents a calendar date, a local wall time, or an absolute instant**. Choosing the wrong Java type or SQL type can lose offsets, shift dates across time zones, break query boundaries, or discard nanoseconds.

This lesson belongs to the **Practice** group and focuses on exchanging date and time values between a Java domain and a database via JDBC. Java introduced the **java.time** API in Java 8, and JDBC 4.2 added mappings for modern temporal types. In new code, use **LocalDate, LocalTime, LocalDateTime, OffsetTime, OffsetDateTime, Instant, and ZoneId**, paired with **PreparedStatement.setObject** and **ResultSet.getObject(column, Type.class)** when supported by the JDBC driver. The `java.time` APIs and JDBC 4.2 mappings presented here remain maintained on modern JDKs.

This lesson uses **Java 17+**, compiling examples with **javac --release 17**; the standalone demo programs were verified on **OpenJDK 24.0.2**. Actual JDBC execution requires a compatible database and driver; exact mapping behavior depends on the driver and database, so always test against the target deployment system.

After this lesson, you can:

1. Distinguish SQL `DATE`, `TIME`, `TIMESTAMP`, `TIME WITH TIME ZONE`, and `TIMESTAMP WITH TIME ZONE`.
2. Choose the right Java type for calendar dates, local wall times, zoneless timestamps, and offset instants.
3. Bind temporal parameters using `PreparedStatement.setObject` and read them using typed `ResultSet.getObject`.
4. Convert `Instant` to UTC `OffsetDateTime` when persisting an absolute instant.
5. Understand why `LocalDateTime` cannot identify an `Instant` on its own.
6. Store `ZoneId` separately when business logic needs to reconstruct local wall time or recurring schedules.
7. Compute date boundaries per `ZoneId` and query using half-open intervals `[start, end)`.
8. Handle DST gaps/overlaps, midnight boundaries, and 23/25-hour days.
9. Understand database timestamp precision and avoid assuming nanoseconds are always preserved.
10. Use transactions, `PreparedStatement`, `try-with-resources`, and connection pools with proper lifecycles.
11. Test mappings against a real database/driver, including session time zones, DST, and boundary inputs.
12. Avoid relying on default time zones or implicit environment conversions.

## 2. Choosing Data Types by Business Semantics

Before writing SQL, answer what the data to store represents:

- **Calendar date**: birth date, holiday, invoice date — no time zone needed.
- **Local wall-clock time**: daily store opening hour — no absolute instant needed.
- **Local date and time**: an appointment time before a zone is attached — requires a `ZoneId` before becoming an `Instant`.
- **Absolute instant**: when a transaction was created or an event arrived — must store a single point on the timeline.
- **Regional civil schedule**: meeting at 09:00 every Monday in Paris — requires local time, `ZoneId`, and recurrence rules.

### Common JDBC 4.2 Mapping Table

| SQL type | Appropriate Java type | Meaning |
|---|---|---|
| DATE | LocalDate | Calendar date, no time |
| TIME | LocalTime | Local time, no date/zone |
| TIMESTAMP | LocalDateTime | Local date + time, carries no offset |
| TIME WITH TIME ZONE | OffsetTime | Time + UTC offset |
| TIMESTAMP WITH TIME ZONE | OffsetDateTime | Date-time + UTC offset |
| Absolute instant in the application | Instant | Single point on the timeline; convert to UTC `OffsetDateTime` for portable JDBC mapping |

The table above describes standard JDBC 4.2 mappings. **The driver and database must support the corresponding SQL type**; some systems do not fully implement `TIME WITH TIME ZONE` or give `TIMESTAMP WITH TIME ZONE` distinct semantics. Check driver documentation, metadata, and run integration tests on the real database.

### `DATE` is not a timestamp at midnight

SQL `DATE` represents a calendar date. Do not convert `LocalDate` into `LocalDateTime` at `00:00` to write a `DATE`; doing so adds information outside the column's meaning. When reading `DATE`, use `LocalDate`. **Important database-specific exception:** Oracle Database `DATE` also stores hours, minutes, and seconds. If an Oracle `DATE` column contains a time component, reading it as `LocalDate` loses information; check the Oracle JDBC driver mapping and use a type that preserves time, or normalize the schema to match data semantics. Never assume all databases implement `DATE` identically.

### `TIMESTAMP` does not mean `Instant`

SQL `TIMESTAMP` (without `WITH TIME ZONE`) represents a date-time value such as `2025-01-31 09:00:00` without specifying a time zone. Its JDBC mapping is `LocalDateTime`. If your system treats this column as UTC by convention, that is an **application convention**, not an attribute stored in SQL `TIMESTAMP`; document it explicitly and enforce it across every writer and reader.

### `TIMESTAMP WITH TIME ZONE` does not store a full `ZoneId` either

`OffsetDateTime` carries an offset such as `-05:00` or `+07:00`. It does not store an IANA region ID like `America/New_York`, nor does it record full DST history. Many databases normalize values to an instant or UTC and discard the original offset; exact behavior depends on the database.

If you need to display or schedule future occurrences in the original region, store **`ZoneId`** in a separate column. Never expect `TIMESTAMP WITH TIME ZONE` alone to reconstruct `America/New_York`.

## 3. Java Temporal Types and Safe Conversions

### `LocalDate`

Use for dates without time or zone:

~~~java
LocalDate birthday = LocalDate.of(1995, 7, 20);
~~~

SQL `DATE` mapping is typically `PreparedStatement.setObject(index, birthday)` and `ResultSet.getObject(column, LocalDate.class)`.

### `LocalTime`

Use for local wall time without a date:

~~~java
LocalTime opening = LocalTime.of(9, 30);
~~~

Maps to SQL `TIME`. A time like `01:30` can occur twice on a DST overlap day; if a real point on the timeline is required, you also need a date and a `ZoneId`.

### `LocalDateTime`

Use when SQL `TIMESTAMP` stores only date and time fields, such as a scheduled wall time without a resolved zone:

~~~java
LocalDateTime appointment = LocalDateTime.of(2025, 3, 8, 9, 0);
~~~

Do not call `appointment.toInstant()` because `LocalDateTime` has no no-arg `toInstant`; you must supply a `ZoneOffset` or `ZoneId` and handle gaps/overlaps. `LocalDateTime` should not be used instead of `Instant` for columns representing global instants.

### `OffsetDateTime` and `Instant`

`OffsetDateTime` combines a local date-time with an offset:

~~~java
OffsetDateTime value =
        OffsetDateTime.of(2025, 1, 31, 9, 0, 0, 0, ZoneOffset.UTC);
Instant instant = value.toInstant();
~~~

If business logic starts with an `Instant`, create a UTC `OffsetDateTime` via `instant.atOffset(ZoneOffset.UTC)` to bind into SQL `TIMESTAMP WITH TIME ZONE` when the driver supports it. When reading `OffsetDateTime`, call `toInstant()` if the application needs an absolute instant.

### `ZoneId` must be stored separately when needed

`ZoneId.of("Asia/Ho_Chi_Minh")` identifies regional rules. Do not collapse `ZoneId` into a fixed `ZoneOffset` if local regional rules must be applied over time. When a schedule is defined by local wall time, store the necessary parts such as `LocalDateTime` + `ZoneId`, and also store the confirmed `Instant`/offset if auditing or reconstructing the exact occurrence is required.
## 4. JDBC 4.2: Binding and Reading `java.time` Types

JDBC 4.2 adds standard mappings for many `java.time` types. When supported by the driver, you can pass temporal objects directly into `PreparedStatement` and ask `ResultSet` to return the desired Java type.

~~~java
// ps is PreparedStatement; rs is ResultSet.
ps.setObject(1, LocalDate.of(2025, 1, 31));
ps.setObject(2, LocalTime.of(9, 30));
ps.setObject(3, LocalDateTime.of(2025, 1, 31, 9, 30));
ps.setObject(4, OffsetDateTime.now(ZoneOffset.UTC));

LocalDate date = rs.getObject("event_date", LocalDate.class);
LocalTime time = rs.getObject("event_time", LocalTime.class);
LocalDateTime local = rs.getObject("local_stamp", LocalDateTime.class);
OffsetDateTime occurred = rs.getObject(
        "occurred_at", OffsetDateTime.class);
~~~

### Why use `getObject(column, Type.class)`?

It asks the JDBC driver to return data as the expected Java type, avoiding converting through strings and parsing manually. If the driver does not support that conversion, the call may throw `SQLException` or `SQLFeatureNotSupportedException`. Verify your actual driver and use a version supporting JDBC 4.2 or newer.

### Do not bind date-times with arbitrary formatted strings

Never pass strings such as `31/01/2025 09:30` into a timestamp column. Such strings depend on database/session format, locale, and parsing rules. Bind typed values via `setObject`; use strings only if the schema/protocol deliberately defines the column as text with an explicit machine-readable format.

### Mapping does not automatically make all drivers behave alike

JDBC 4.2 standardizes the API and type mappings, yet a database may lack a given SQL type or a driver may have limitations. For example, `TIME WITH TIME ZONE` is not supported identically across databases. Read driver documentation, check metadata, and write integration tests against the actual running database and driver.

## 5. Integration Example: Writing and Reading Date-Time Data

An illustrative schema might look like:

~~~sql
CREATE TABLE appointment_record (
    appointment_id BIGINT PRIMARY KEY,
    event_date DATE NOT NULL,
    local_start TIME NOT NULL,
    local_appointment TIMESTAMP NOT NULL,
    occurred_at TIMESTAMP WITH TIME ZONE,
    zone_id VARCHAR(64) NOT NULL
);
~~~

DDL may need adjustments for a specific database. Column meanings:

- `event_date` stores a calendar date, mapped to `LocalDate`.
- `local_start` stores a local wall time, mapped to `LocalTime`.
- `local_appointment` stores a zoneless local date-time, mapped to `LocalDateTime`.
- `occurred_at` stores an instant with an offset, mapped to `OffsetDateTime`.
- `zone_id` stores an IANA `ZoneId` separately, e.g. `Asia/Ho_Chi_Minh` or `America/New_York`.

~~~java
import java.sql.*;
import java.time.*;

public final class AppointmentRepository {
    public void insert(Connection connection, long id,
                       LocalDate eventDate, LocalTime localStart,
                       LocalDateTime localAppointment,
                       Instant occurredAt, ZoneId zoneId)
            throws SQLException {
        String sql = "INSERT INTO appointment_record "
                + "(appointment_id, event_date, local_start, "
                + "local_appointment, occurred_at, zone_id) "
                + "VALUES (?, ?, ?, ?, ?, ?)";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setObject(2, eventDate);
            ps.setObject(3, localStart);
            ps.setObject(4, localAppointment);
            ps.setObject(5, occurredAt.atOffset(ZoneOffset.UTC));
            ps.setString(6, zoneId.getId());
            ps.executeUpdate();
        }
    }
}
~~~

This is a repository class for compilation; running it requires a `Connection` from a compatible driver and database. The `occurred_at` column is bound as UTC `OffsetDateTime`. If a database lacks `TIMESTAMP WITH TIME ZONE` or the driver does not support the mapping, pick a schema and adapter documented for that database/driver; never silently switch to `LocalDateTime` and lose instant semantics.

Reading data with typed `getObject`:

~~~java
String sql = "SELECT event_date, local_start, local_appointment, "
        + "occurred_at, zone_id FROM appointment_record "
        + "WHERE appointment_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, id);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            LocalDate date = rs.getObject("event_date", LocalDate.class);
            LocalTime time = rs.getObject("local_start", LocalTime.class);
            LocalDateTime local = rs.getObject(
                    "local_appointment", LocalDateTime.class);
            OffsetDateTime timestamp = rs.getObject(
                    "occurred_at", OffsetDateTime.class);
            ZoneId zone = ZoneId.of(rs.getString("zone_id"));
            Instant occurredInstant =
                    timestamp == null ? null : timestamp.toInstant();
        }
    }
}
~~~

If `occurred_at` allows `NULL`, `getObject` returns `null` on SQL `NULL`. Do not call `toInstant` before checking for `null`. If the column is `NOT NULL`, both the schema and domain model should reflect that constraint.

### Storing `ZoneId` as a validated string

`ZoneId.getId()` returns the ID, such as `Asia/Ho_Chi_Minh`. On read, `ZoneId.of(id)` can throw `DateTimeException` if the ID is invalid or missing in the runtime. For external input, validate against a product-approved allowlist of zones. If legacy raw IDs must be retained for audit, store the ID alongside a migration policy; never silently replace it with a fixed offset.

## 6. Converting `Instant` to an Offset JDBC Value

`Instant` represents a single moment on the timeline, whereas the standard JDBC 4.2 mapping for `TIMESTAMP WITH TIME ZONE` is `OffsetDateTime`. Convert explicitly to UTC:

~~~java
Instant instant = Instant.parse("2025-01-31T23:30:00Z");
OffsetDateTime jdbcValue = instant.atOffset(ZoneOffset.UTC);
Instant restored = jdbcValue.toInstant();
~~~

Choosing UTC gives a consistent representation for binding and reading; the database may normalize offsets on storage. If business logic needs the original offset or original `ZoneId` for display, persist that information separately. Never infer the original offset from an `OffsetDateTime` read back after database normalization.

### `OffsetDateTime` is not `ZonedDateTime`

`OffsetDateTime` carries a concrete offset. `ZonedDateTime` carries a `ZoneId` and applies offsets according to regional rules. JDBC 4.2 standardizes `OffsetDateTime` for `TIMESTAMP WITH TIME ZONE`; do not assume drivers accept `ZonedDateTime` directly.

If you need to record a regional local schedule, store `ZoneId` in a separate column or schedule table. On read, use `OffsetDateTime.toInstant()` for the confirmed instant and `ZoneId.of(zoneIdString)` to restore regional rules per application policy.

## 7. SQL Timestamp Precision and Nanoseconds

`java.time` has nanosecond resolution. Databases and drivers may store fewer fractional second digits. A timestamp column with precision 6 retains only up to microseconds; lower nanosecond digits may be truncated or rounded by the database.

~~~java
Instant value = Instant.parse("2025-01-31T23:30:42.123456789Z");
Instant micros = value.truncatedTo(ChronoUnit.MICROS);
~~~

This is purely an illustrative truncation normalization. A real database may round, truncate, or reject precision exceeding the column's scale; consult the SQL type and driver docs. Do not apply manual truncation if the contract requires rounding or full precision preservation.

### Testing round-trips properly

- Choose a known schema precision.
- Write values with nanoseconds at boundary positions.
- Read back using typed `getObject`.
- Compare according to the precision guaranteed by the database.
- Test timestamps right at query boundaries.
- Do not assert nanosecond equality if the column stores only microseconds.

### Do not fake precision by switching to `String`

Formatting an `Instant` as a 9-digit-nanosecond string and storing it in `VARCHAR` does not give that column timestamp semantics. You lose temporal comparisons, indexing, date arithmetic, and database type validation. Store text only when the schema/protocol intentionally specifies text.
## 8. Computing Day Boundaries for JDBC Queries

A report query for a local calendar day should compute two bounds using `LocalDate` and `ZoneId`, then bind them as two parameters:

~~~java
LocalDate date = LocalDate.of(2024, 3, 10);
ZoneId zone = ZoneId.of("America/New_York");

Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();

OffsetDateTime from = start.atOffset(ZoneOffset.UTC);
OffsetDateTime until = end.atOffset(ZoneOffset.UTC);
~~~

SQL should use a half-open interval:

~~~sql
SELECT event_id, occurred_at
FROM event_log
WHERE occurred_at >= ?
  AND occurred_at < ?
ORDER BY occurred_at
~~~

Bind `from` to the first parameter and `until` to the second parameter with `setObject`. This avoids constructing end-of-day literals like `23:59:59.999999`, which depend on database precision.

### Why not add 24 hours?

A local calendar day can be 23 or 25 hours long across a DST transition. The start of the next day must be computed via `LocalDate.plusDays(1)` and `atStartOfDay(zone)`, not `start.plus(Duration.ofHours(24))`.

### What if the column is zoneless `TIMESTAMP`?

If the system's convention is that a zoneless `TIMESTAMP` column stores UTC, convert both `Instant`s to UTC `LocalDateTime` before binding:

~~~java
LocalDateTime fromUtc =
        LocalDateTime.ofInstant(start, ZoneOffset.UTC);
LocalDateTime untilUtc =
        LocalDateTime.ofInstant(end, ZoneOffset.UTC);
~~~

The convention that "zoneless `TIMESTAMP` always holds UTC" must be documented in the schema/docs and followed by every writer. Never bind a `LocalDateTime` in the server's local zone and expect the database to know it is UTC.

### Indexes and query predicates

Prefer direct comparison predicates on the timestamp column using two parameters. Avoid wrapping the column in date-conversion functions in `WHERE` unless required, because that can prevent index usage and make results depend on the session time zone. Inspect the execution plan on the actual database.

## 9. Complete Java Example 1 — Computing Day Query Parameters Across DST

Create file **JdbcDayWindowDemo.java**:

~~~java
import java.time.*;

public class JdbcDayWindowDemo {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2024, 3, 10);
        ZoneId zone = ZoneId.of("America/New_York");
        Instant start = date.atStartOfDay(zone).toInstant();
        Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();
        OffsetDateTime from = start.atOffset(ZoneOffset.UTC);
        OffsetDateTime until = end.atOffset(ZoneOffset.UTC);

        System.out.println("from=" + from);
        System.out.println("until=" + until);
        System.out.println("elapsedHours="
                + Duration.between(start, end).toHours());
        System.out.println("sql=occurred_at >= ? AND occurred_at < ?");
    }
}
~~~

Run:

~~~text
javac --release 17 JdbcDayWindowDemo.java
java JdbcDayWindowDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
from=2024-03-10T05:00Z
until=2024-03-11T04:00Z
elapsedHours=23
sql=occurred_at >= ? AND occurred_at < ?
~~~

**Analysis:** The UTC start of the New York day is `05:00Z`, while the start of the next day is `04:00Z` because the offset shifts from `-05:00` to `-04:00`. The query window spans 23 hours, matching one local calendar day.

## 10. Transactions, Connections, and Resource Lifecycle

A repository typically receives a `Connection` from a transaction management layer or `DataSource`. Key rules:

- Use `PreparedStatement` for parameterized statements; never concatenate user data into SQL strings.
- Use `try-with-resources` for `PreparedStatement` and `ResultSet` to release resources.
- Pooled connections should be closed with `close` when finished; the pool typically returns the connection to the pool rather than closing the physical socket.
- Do not hold a connection open while waiting on user input, making HTTP calls, or running long non-database work.
- Transaction boundaries should be owned by the service/use-case layer when a business flow spans multiple repository operations.
- If a repository receives a `Connection` from a caller, do not commit or roll back the caller's transaction on its own.
- If a method opens a transaction itself, set `setAutoCommit(false)`, `commit` on success, and `rollback` on failure; handle rollback exceptions and restore appropriate state.

### Example of a service-managed transaction

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        repository.insert(connection, appointment);
        auditRepository.insert(connection, auditEvent);
        connection.commit();
    } catch (SQLException | RuntimeException ex) {
        connection.rollback();
        throw ex;
    }
}
~~~

This is an illustrative snippet. In applications using a transaction manager/framework, let the framework manage commit/rollback and avoid manually nesting transactions outside policy.

### `PreparedStatement` typed values and SQL `NULL`

If a timestamp can be `null`, never bind the string `"null"`. Use:

~~~java
if (occurredAt == null) {
    ps.setNull(5, Types.TIMESTAMP_WITH_TIMEZONE);
} else {
    ps.setObject(5, occurredAt.atOffset(ZoneOffset.UTC));
}
~~~

The SQL type constant must match the column type and be supported by the driver/database. When SQL `NULL` is read via `getObject(column, Type.class)`, the result is `null`; check before calling methods on the object.

## 11. Session Time Zones and Database Configuration

Databases and drivers may have session time zones or connection settings that affect how timestamps are parsed or displayed. Some SQL types carry no time zone, yet a driver might still use a configured time zone when converting to or from Java types along certain code paths.

To avoid host-dependent results:

1. Define each column's semantics explicitly: local timestamp, UTC convention, or timestamp with offset.
2. Bind typed Java temporal objects instead of locale/session-dependent string literals.
3. Use `Instant`/`OffsetDateTime` for absolute instants; `LocalDateTime` for zoneless date-times.
4. Configure session time zones consistently per driver/database recommendations.
5. Test when JVM time zone and database session time zone differ.
6. Test values near UTC midnight and local midnight.
7. Store `ZoneId` separately when DST-aware regional rules are required.

### Do not let the default time zone dictate business logic

An application running in a UTC container talking to a database session set to `America/Los_Angeles` can misinterpret local timestamps if the driver converts implicitly. Never rely on a developer machine sharing production's time zone. Write integration tests that intentionally place JVM and DB session in different zones to catch implicit conversions.

### Does a database `TIMESTAMP WITH TIME ZONE` column preserve the region?

Usually no. The SQL type may store an offset or normalize the instant, whereas a `ZoneId` like `Europe/Paris` is a regional rule identifier. If you need to reconstruct schedules under regional rules, store the ID in a separate column and validate the ID on read.

## 12. Complete Java Example 2 — Converting `Instant` to UTC `OffsetDateTime`

Create file **JdbcInstantMappingDemo.java**:

~~~java
import java.time.*;

public class JdbcInstantMappingDemo {
    public static void main(String[] args) {
        Instant event = Instant.parse("2025-01-31T23:30:00Z");
        OffsetDateTime jdbcValue = event.atOffset(ZoneOffset.UTC);
        Instant restored = jdbcValue.toInstant();
        ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

        System.out.println("instant=" + event);
        System.out.println("jdbcValue=" + jdbcValue);
        System.out.println("restored=" + restored);
        System.out.println("sameInstant=" + event.equals(restored));
        System.out.println("businessLocal="
                + event.atZone(businessZone));
        System.out.println("storedZoneId=" + businessZone.getId());
    }
}
~~~

Run:

~~~text
javac --release 17 JdbcInstantMappingDemo.java
java JdbcInstantMappingDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
instant=2025-01-31T23:30:00Z
jdbcValue=2025-01-31T23:30Z
restored=2025-01-31T23:30:00Z
sameInstant=true
businessLocal=2025-02-01T06:30+07:00[Asia/Ho_Chi_Minh]
storedZoneId=Asia/Ho_Chi_Minh
~~~

**Explanation:** UTC `OffsetDateTime` is the representation used to bind absolute instants. The business `ZoneId` is stored separately; the same `Instant` can render as February 1 in Vietnam even though in UTC it is still January 31.

## 13. SQL `NULL` and JDBC Types

When a temporal parameter can be `null`, the driver needs to know its SQL type. Use `setNull` with the matching JDBC type:

~~~java
ps.setNull(1, Types.DATE);
ps.setNull(2, Types.TIME);
ps.setNull(3, Types.TIMESTAMP);
ps.setNull(4, Types.TIMESTAMP_WITH_TIMEZONE);
~~~

The constants `TIME_WITH_TIMEZONE` and `TIMESTAMP_WITH_TIMEZONE` are part of JDBC 4.2. The database and driver must still support the corresponding SQL type. If a database lacks a timestamp-with-time-zone type, choose an alternative storage model with clearly documented semantics.

For non-null values, use `setObject` with the appropriate Java type. Never pass the string `"NULL"`, and do not use `setObject(index, null)` without a SQL type when the driver cannot infer the parameter type.

### Reading SQL `NULL`

`getObject(column, LocalDate.class)` returns `null` when the SQL value is `NULL`. For primitives like `getLong`, JDBC uses `wasNull()` to distinguish SQL `NULL` from `0`; temporal object mappings need no primitive sentinel like that.

### `NULL` and `NOT NULL` must align with the domain

If the domain requires `occurredAt` to always have a value, enforce `NOT NULL` on the column and validate before writing. If `null` means "not yet occurred" or "unknown", model it explicitly in the domain; never use `Instant.EPOCH` or a fake date as a sentinel.

## 14. `TIME WITH TIME ZONE` and Recurring Schedules

`OffsetTime` represents a wall time with an offset, such as `09:00+07:00`. However, a 09:00 opening hour for a store in New York should not be stored solely as `OffsetTime`, because that region's offset changes with DST.

For daily opening schedules, a suitable model is usually:

- `LocalTime`: local wall time, e.g. `09:00`.
- `ZoneId`: applicable region, e.g. `America/New_York`.
- Day of week or recurrence rule.
- Gap/overlap policy if the recurring time can hit a DST transition.

For a confirmed appointment on a specific date, you can store `LocalDateTime` + `ZoneId` to preserve civil intent and store the resolved `Instant`/offset to preserve the exact moment. Which stored value is authoritative follows business rules: future schedules may need updated `tzdb` rules applied, whereas past transactions must preserve the recorded `Instant`.

## 15. Complete Java Example 3 — Identifying JDBC 4.2 Mappings

Create file **JdbcTemporalMappingDemo.java**:

~~~java
import java.sql.JDBCType;
import java.time.*;

public class JdbcTemporalMappingDemo {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2025, 1, 31);
        LocalTime time = LocalTime.of(9, 30);
        LocalDateTime local = LocalDateTime.of(date, time);
        Instant instant = Instant.parse("2025-01-31T09:30:00Z");
        OffsetDateTime offset = instant.atOffset(ZoneOffset.UTC);

        System.out.println("DATE=" + JDBCType.DATE.getName()
                + " -> LocalDate");
        System.out.println("TIME=" + JDBCType.TIME.getName()
                + " -> LocalTime");
        System.out.println("TIMESTAMP=" + JDBCType.TIMESTAMP.getName()
                + " -> LocalDateTime");
        System.out.println("TIME_TZ="
                + JDBCType.TIME_WITH_TIMEZONE.getName()
                + " -> OffsetTime");
        System.out.println("TIMESTAMP_TZ="
                + JDBCType.TIMESTAMP_WITH_TIMEZONE.getName()
                + " -> OffsetDateTime");
        System.out.println("date=" + date);
        System.out.println("time=" + time);
        System.out.println("localTimestamp=" + local);
        System.out.println("offsetTimestamp=" + offset);
        System.out.println("instantRoundTrip=" + offset.toInstant().equals(instant));
    }
}
~~~

Run:

~~~text
javac --release 17 JdbcTemporalMappingDemo.java
java JdbcTemporalMappingDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
DATE=DATE -> LocalDate
TIME=TIME -> LocalTime
TIMESTAMP=TIMESTAMP -> LocalDateTime
TIME_TZ=TIME_WITH_TIMEZONE -> OffsetTime
TIMESTAMP_TZ=TIMESTAMP_WITH_TIMEZONE -> OffsetDateTime
date=2025-01-31
time=09:30
localTimestamp=2025-01-31T09:30
offsetTimestamp=2025-01-31T09:30Z
instantRoundTrip=true
~~~

This is a demo of Java types and `JDBCType` constants, not a substitute for driver integration tests. Whether a driver can actually bind and read each SQL type must be verified against a real database.

## 16. Complete Java Example 4 — Controlling Microsecond Precision

Create file **JdbcPrecisionDemo.java**:

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

public class JdbcPrecisionDemo {
    public static void main(String[] args) {
        Instant original =
                Instant.parse("2025-01-31T23:30:42.123456789Z");
        Instant truncated = original.truncatedTo(ChronoUnit.MICROS);
        System.out.println("original=" + original);
        System.out.println("truncatedToMicros=" + truncated);
        System.out.println("nanos=" + truncated.getNano());
        System.out.println("lostNanos="
                + (original.getNano() - truncated.getNano()));
    }
}
~~~

Run:

~~~text
javac --release 17 JdbcPrecisionDemo.java
java JdbcPrecisionDemo
~~~

Stdout:

~~~text
original=2025-01-31T23:30:42.123456789Z
truncatedToMicros=2025-01-31T23:30:42.123456Z
nanos=123456000
lostNanos=789
~~~

The example illustrates truncation to microseconds. This is **not a guarantee that every database truncates**; some databases round or handle precision per column declaration. Apply normalization rules only when the schema/driver contract is defined.

## 17. Complete Java Example 5 — Resolving Local Schedules Across DST

Create file **JdbcAppointmentZoneDemo.java**:

~~~java
import java.time.*;
import java.time.zone.ZoneRules;
import java.util.List;

public class JdbcAppointmentZoneDemo {
    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("America/New_York");
        ZoneRules rules = zone.getRules();

        LocalDateTime gap = LocalDateTime.of(2024, 3, 10, 2, 30);
        List<ZoneOffset> gapOffsets = rules.getValidOffsets(gap);
        System.out.println("gapOffsetCount=" + gapOffsets.size());

        LocalDateTime overlap = LocalDateTime.of(2024, 11, 3, 1, 30);
        List<ZoneOffset> offsets = rules.getValidOffsets(overlap);
        ZonedDateTime first = ZonedDateTime.of(overlap, zone);
        ZonedDateTime second = first.withLaterOffsetAtOverlap();
        System.out.println("overlapOffsets=" + offsets);
        System.out.println("firstInstant=" + first.toInstant());
        System.out.println("secondInstant=" + second.toInstant());
        System.out.println("zoneId=" + zone.getId());
    }
}
~~~

Run:

~~~text
javac --release 17 JdbcAppointmentZoneDemo.java
java JdbcAppointmentZoneDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
gapOffsetCount=0
overlapOffsets=[-04:00, -05:00]
firstInstant=2024-11-03T05:30:00Z
secondInstant=2024-11-03T06:30:00Z
zoneId=America/New_York
~~~

**Application to JDBC:** Local schedules may need to store local date-time, `ZoneId`, and the confirmed offset/`Instant` selection. The two occurrences of `01:30` in an overlap are two distinct moments in time; storing only a zoneless `TIMESTAMP` is insufficient to distinguish them without an explicit policy.

## 18. Integration Testing with the Target Database and Driver

Successful compilation only proves the code uses valid Java APIs. It **does not prove the driver can round-trip temporal types**. To confirm integration, run tests against the target database engine and driver.

### Recording environment versions

`DatabaseMetaData` exposes information about the database, driver, and the JDBC level the driver reports:

~~~java
DatabaseMetaData meta = connection.getMetaData();
System.out.println(meta.getDatabaseProductName());
System.out.println(meta.getDatabaseProductVersion());
System.out.println(meta.getDriverName());
System.out.println(meta.getDriverVersion());
System.out.println(meta.getJDBCMajorVersion() + "."
        + meta.getJDBCMinorVersion());
~~~

This information aids diagnostics. However, a driver reporting JDBC 4.2 **does not substitute** for testing concrete mappings for `DATE`, `TIME`, `TIMESTAMP`, or `TIMESTAMP WITH TIME ZONE`.

### Inspecting column types and precision

`ResultSetMetaData` helps confirm the schema returned by a query:

~~~java
ResultSetMetaData columns = resultSet.getMetaData();
int sqlType = columns.getColumnType(1);
String typeName = columns.getColumnTypeName(1);
int precision = columns.getPrecision(1);
int scale = columns.getScale(1);
~~~

Combine metadata with database documentation to understand actual types, scale, and precision. SQL type names in metadata may use dialect-specific names rather than portable DDL names.

### Integration tests to run

1. Create a temporary table or dedicated schema with `DATE`, `TIME`, `TIMESTAMP`, and any timezone-aware type supported by the database.
2. Insert `LocalDate`, `LocalTime`, `LocalDateTime`, and `OffsetDateTime` using `setObject`.
3. Read back using typed `getObject(column, Type.class)`.
4. Compare values according to column precision.
5. Test SQL `NULL` and `NOT NULL`.
6. Test `Instant`s right before and after midnight in the business `ZoneId`.
7. Test DST gaps and overlaps when storing local schedules.
8. Vary JVM time zone and database session time zone to uncover implicit conversions.
9. Test rollback to ensure temporal data and related tables obey transactions together.
10. Re-run against the exact production driver and database versions.

Use Testcontainers or a dedicated integration environment if project infrastructure supports it. H2 or SQLite can be convenient for fast checks, but **never prove identical semantics to PostgreSQL, Oracle, SQL Server, or MySQL**.

### Do not test only that `setObject` succeeded

Some drivers accept a parameter yet normalize, truncate, or convert it unexpectedly. Tests must read the value back, check its type, offset/instant, precision, and boundary queries. `executeUpdate` succeeding alone is not enough.

## 19. Complete Java Example 6 — The Same `Instant` Across Regions

Create file **JdbcSessionZoneDemo.java**:

~~~java
import java.time.*;

public class JdbcSessionZoneDemo {
    public static void main(String[] args) {
        Instant stored = Instant.parse("2025-01-31T23:30:00Z");
        OffsetDateTime jdbcValue = stored.atOffset(ZoneOffset.UTC);
        ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
        ZoneId newYork = ZoneId.of("America/New_York");

        System.out.println("jdbcUtc=" + jdbcValue);
        System.out.println("vietnam=" + stored.atZone(vietnam));
        System.out.println("newYork=" + stored.atZone(newYork));
        System.out.println("sameInstant="
                + stored.equals(jdbcValue.toInstant()));
    }
}
~~~

Run:

~~~text
javac --release 17 JdbcSessionZoneDemo.java
java JdbcSessionZoneDemo
~~~

Stdout on OpenJDK 24.0.2:

~~~text
jdbcUtc=2025-01-31T23:30Z
vietnam=2025-02-01T06:30+07:00[Asia/Ho_Chi_Minh]
newYork=2025-01-31T18:30-05:00[America/New_York]
sameInstant=true
~~~

A single `Instant` can display as different calendar dates in different regions. When storing absolute instants, keep `Instant`/`OffsetDateTime`; convert to a user's `ZoneId` only at the presentation layer or when applying local schedule rules.

## 20. Driver Configuration, SQL Dialects, and Support Capabilities

### JDBC version and driver version

JDBC 4.2 added `java.time` mappings, but requires a sufficiently recent driver that implements them. Do not check only the JDK version; check:

- Driver version and JDBC major/minor version.
- Database product and version.
- Whether the SQL type exists in the database.
- Whether the driver supports `setObject`/`getObject` for the specific Java type.
- Behavior for `NULL`, precision, session time zone, and conversions.

### SQL dialects vary

An illustrative schema uses `DATE`, `TIME`, `TIMESTAMP`, and `TIMESTAMP WITH TIME ZONE`. Real databases may:

- Use dialect-specific names for timezone-aware timestamps.
- Not support `TIME WITH TIME ZONE`.
- Have different default fractional-second precisions.
- Normalize timestamps to UTC.
- Have session time zone rules that affect conversion.
- Have different limits on offsets or time zone regions.

Put DDL in database-specific migrations. Never copy an illustrative schema blindly across engines without verification.

### Drivers without direct mapping support

If a legacy driver or database lacks a type, choose an adapter per driver documentation and schema design. A compatible representation may be required, yet it must preserve semantics: for example, storing `Instant` under a well-documented UTC convention, or storing epoch seconds/nanos in numeric columns if intentionally designed in the schema. Never implicitly fall back to localized strings or zoneless `LocalDateTime`.

**Never write production runtime fallbacks that try one type and switch to another on error** without guaranteeing preserved data semantics. Decide the schema and mapping strategy up front, version migrations, and test compatibility.

## 21. Nulls, Exceptions, and Conversion Errors

Errors can arise at several stages:

| Stage | Common Error | Handling |
|---|---|---|
| `setObject` | `SQLException` / `SQLFeatureNotSupportedException` | Check driver mapping and SQL type |
| `setNull` | Unsupported SQL type | Use the type matching the schema |
| `executeUpdate` | Constraint violation / `SQLException` | Check `NOT NULL`, range, precision, and transaction |
| `getObject(type)` | `SQLException` or unsupported conversion | Check type returned by driver and driver docs |
| `ZoneId.of` | `DateTimeException` | Validate zone ID per policy |
| `LocalDateTime` to zone | Gap/overlap | Check `ZoneRules` and business policy |
| Timestamp precision | Value rounded/truncated | Test against column scale |

### Do not swallow `SQLException`

Log with context (operation, table, driver/database version, parameter type), while avoiding logging sensitive personal data. Propagate the exception to the appropriate handler or wrap in a clear domain error. Never catch `SQLException` and return success with a default timestamp.

### Do not confuse driver errors with business data errors

- `SQLFeatureNotSupportedException` may indicate a feature unsupported by the driver.
- `SQLDataException` may indicate a data/conversion failure.
- `DateTimeException` may arise when parsing/resolving a zone.
- Constraint violations are schema/constraint errors.

Classify root causes so you know whether to upgrade a driver, fix schema, validate input, or adjust policy; never blindly retry a deterministic mapping error indefinitely.

## 22. Storing Appointments and Events: Choosing the Right Model

### Events that already happened

For example, payment captured at a single instant:

- Store `Instant` or UTC `OffsetDateTime` in a timestamp column with instant semantics.
- Optionally store the display `ZoneId`/offset if auditing requires that context.
- Never store only `LocalDateTime`, because that value can be ambiguous across DST shifts.

### One-time appointments by local time

For example, user chooses `09:00` on May 20 in Paris:

- Store `LocalDateTime`.
- Store `ZoneId` `Europe/Paris`.
- Resolve to `Instant` using `ZoneRules` and gap/overlap policy.
- Store the confirmed `Instant` for exact execution.
- If the schedule is edited or regional laws change, define whether local wall time or the confirmed `Instant` is authoritative.

### Recurring schedules by civil time

For example, `09:00` every Monday in New York:

- Store `LocalTime`, recurrence rule, and `ZoneId` `America/New_York`.
- Compute each occurrence from its local calendar date and `ZoneRules` on that date.
- Define policy when `09:00` falls in a gap/overlap (if the region transitions at that hour).
- Never replace `ZoneId` with a fixed offset.

### Birth dates or calendar-only effective dates

Use `LocalDate`/SQL `DATE`. Never append `00:00 UTC`, because that can shift the calendar day when displayed in other zones.

## 23. Common Mistakes

### 23.1. Storing everything in `TIMESTAMP`

Birth dates, opening hours, and transaction instants have distinct semantics. Choose SQL and Java types to match data meaning.

### 23.2. Assuming SQL `TIMESTAMP` defaults to UTC

`TIMESTAMP` carries no zone. If the application adopts a UTC convention, document it explicitly and ensure every reader/writer follows it.

### 23.3. Using `LocalDateTime` for a global instant

`LocalDateTime` lacks offset/zone. Use `Instant` or `OffsetDateTime` for a concrete point on the timeline.

### 23.4. Expecting `TIMESTAMP WITH TIME ZONE` to store `ZoneId`

`OffsetDateTime` carries only an offset. Store `ZoneId` separately when regional rules must be reconstructed.

### 23.5. Binding date-times as `String`

Strings depend on format and session settings. Use `setObject` with typed values when supported by the driver.

### 23.6. Using `getString` and parsing every temporal column

You take on format, locale, offset, and precision handling yourself. Prefer `getObject(column, Type.class)` under JDBC 4.2.

### 23.7. Assuming all drivers support `TIME WITH TIME ZONE`

SQL types and mappings vary across databases. Verify with your specific driver and database.

### 23.8. Treating `Instant` as a direct universal JDBC type

The standard JDBC 4.2 mapping for `TIMESTAMP WITH TIME ZONE` is `OffsetDateTime`. Convert `Instant` to UTC `OffsetDateTime` for portable mapping.

### 23.9. Losing the original zone after reading a timestamp

Databases may normalize offsets. Store `ZoneId` separately if business logic needs regional display or civil schedules.

### 23.10. Adding 24 hours to get tomorrow's start of day

DST creates 23- or 25-hour days. Compute the next day via `LocalDate.plusDays(1).atStartOfDay(zone)`.

### 23.11. Using `LocalDateTime` to query a UTC timestamp without zone conversion

`LocalDateTime` has no zone. Convert `Instant` to UTC `LocalDateTime` per column convention, or use `OffsetDateTime` for timezone-aware columns.

### 23.12. Querying end-of-day with `23:59:59.999999`

Database precisions differ. Use `[start,end)` with the next day's start as an exclusive upper bound.

### 23.13. Ignoring database precision

Nanoseconds may be truncated or rounded. Check column scale and assert at the guaranteed precision.

### 23.14. Assuming `executeUpdate` success proves round-trip correctness

Drivers can convert or normalize values. Read back and compare by semantics and precision.

### 23.15. Letting the JVM default time zone dictate data

Containers and databases may have different default zones. Pass explicit `ZoneId`/`OffsetDateTime` and test session time zones.

### 23.16. Storing recurring schedules solely as `TIME WITH TIME ZONE`

Without a date, full regional DST rules cannot be applied. Store `LocalTime` + `ZoneId` + recurrence.

### 23.17. Committing inside a repository when the caller manages transactions

This breaks transactions spanning multiple operations. Keep transaction boundaries at the service/use-case layer.

### 23.18. Failing to close `PreparedStatement`/`ResultSet`

Use `try-with-resources`. Pooled connections return to the pool on `close` per pool contract.

### 23.19. Opening a new connection per statement without pooling

Connection setup is expensive and can exhaust resources. Use a `DataSource`/connection pool configured and managed by the application.

### 23.20. Testing only on H2 and assuming production behaves the same

Dialects, time zones, precision, and JDBC driver mappings may differ. Run integration tests against the production database and driver.

## 24. Pre-Integration Checklist for Date-Time with JDBC

- Is every column classified as calendar date, local wall time, local timestamp, or instant?
- Does SQL `DATE` map to `LocalDate`?
- Does SQL `TIME` map to `LocalTime`?
- Does SQL `TIMESTAMP` map to `LocalDateTime` with documented semantics?
- Does `TIMESTAMP WITH TIME ZONE` map to `OffsetDateTime` if supported by the driver?
- Is `Instant` explicitly converted to UTC `OffsetDateTime` when binding?
- Is `ZoneId` stored separately if business logic needs to reconstruct the region?
- Is driver/database support for JDBC 4.2 mappings verified?
- Are typed `setObject`/`getObject` used instead of string parsing wherever possible?
- Is SQL `NULL` bound with the matching SQL type?
- Are timestamp column precision and scale defined?
- Are round-trips tested at actual column precision?
- Are day boundaries computed per business `ZoneId` using `[start,end)`?
- Are 23/25-hour days, DST gaps/overlaps, and midnights tested?
- Are JVM time zone and DB session time zone tested independently?
- Do `PreparedStatement`/`ResultSet`/`Connection` have clear lifecycles?
- Does a single layer own transaction boundaries?
- Do queries bind parameters and preserve indexability?
- Are there integration tests on the target production database and driver?
- Are JDK, driver, and database versions recorded in test reports?

## 25. Self-Check Exercises

**Q1.** Which Java type should SQL `DATE` map to?

*Answer:* `LocalDate`, because it represents only a calendar date.

**Q2.** Which Java type corresponds to SQL `TIMESTAMP` without `WITH TIME ZONE` in JDBC 4.2?

*Answer:* `LocalDateTime`; it carries no offset or zone.

**Q3.** What is the standard JDBC 4.2 mapping for `TIMESTAMP WITH TIME ZONE`?

*Answer:* `OffsetDateTime`. The driver and database must still support that type.

**Q4.** Should you assume `Instant` is mapped directly by every JDBC 4.2 driver?

*Answer:* No. Convert `Instant` to UTC `OffsetDateTime` for more portable mapping.

**Q5.** Why does `OffsetDateTime` not replace `ZoneId`?

*Answer:* `OffsetDateTime` stores only a concrete offset; `ZoneId` holds regional rules that change over time.

**Q6.** How do you bind `LocalDate` to a `PreparedStatement` in modern JDBC?

*Answer:* `setObject(index, localDate)`, if the driver supports JDBC 4.2 mapping.

**Q7.** How do you read `DATE` as `LocalDate`?

*Answer:* `ResultSet.getObject(column, LocalDate.class)`.

**Q8.** Why should you avoid binding timestamps with strings like `31/01/2025 09:30`?

*Answer:* It depends on format/locale/session; typed `setObject` is strongly typed and avoids ambiguous parsing.

**Q9.** How do you query all events on a New York day with a DST shift?

*Answer:* Compute `start` with `date.atStartOfDay(zone)`, `end` with `date.plusDays(1).atStartOfDay(zone)`, convert to `Instant`/`OffsetDateTime`, and query `start <= value < end`.

**Q10.** Why can a day be 23 or 25 hours long?

*Answer:* DST changes the offset during the day; a local calendar day does not always equal 24 elapsed hours.

**Q11.** Must a database always preserve nanoseconds?

*Answer:* No. Precision depends on column type, database, and driver; test at the declared scale.

**Q12.** When a SQL value is `NULL`, what does `getObject(column, LocalDate.class)` return?

*Answer:* `null`; check before invoking methods on the result.

**Q13.** Why pass an explicit JDBC type to `setNull`?

*Answer:* The driver needs to know the SQL type of the null parameter, especially when it cannot infer it from a Java object.

**Q14.** Can a global appointment store only `LocalDateTime`?

*Answer:* Not sufficient if an `Instant` must be identified; you must add `ZoneId`/offset and a gap/overlap policy.

**Q15.** Why is testing on H2 insufficient for production PostgreSQL/Oracle?

*Answer:* SQL dialects, time zones, precision, and JDBC driver mappings may differ.

**Q16.** When do you need to store `ZoneId` in a separate column?

*Answer:* When you need to reconstruct local wall time, display in a specific region, or compute civil schedules across DST.

**Q17.** Who should manage commit/rollback when multiple repositories participate in one use case?

*Answer:* The service/use-case layer or transaction manager; repositories use the passed-in `Connection` and never commit the caller's transaction themselves.

## 26. Maintained Official Documentation

- Oracle Java SE 25 — **java.sql.PreparedStatement**: `setObject`, `setNull`, and parameter binding: https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html
- Oracle Java SE 25 — **java.sql.ResultSet**: `getObject(column, Class<T>)` and SQL `NULL`: https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/ResultSet.html
- Oracle Java SE 25 — **java.sql.JDBCType**: SQL type constants in JDBC: https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/JDBCType.html
- Oracle Java SE 25 — **java.sql.DatabaseMetaData**: driver, database version, and metadata: https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/DatabaseMetaData.html
- Oracle Java SE 25 — **java.sql.ResultSetMetaData**: column SQL type, precision, and scale: https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/ResultSetMetaData.html
- Microsoft — **JDBC 4.2 compliance**: example of a driver documenting Java 8 date/time and newer SQL type mappings: https://learn.microsoft.com/en-us/sql/connect/jdbc/jdbc-4-2-compliance-for-the-jdbc-driver?view=sql-server-ver17
- Oracle — **JDBC Reference Information**: note on Oracle `DATE` including a time portion and driver-specific mapping: https://docs.oracle.com/en/database/oracle/oracle-database/26/jjdbc/JDBC-reference-information.html
- Oracle Java SE 25 — **java.time.LocalDate**: calendar dates and zone conversions: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html
- Oracle Java SE 25 — **java.time.OffsetDateTime**: offset date-times and conversion to `Instant`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/OffsetDateTime.html
- Oracle Java SE 25 — **java.time.ZoneId**: region IDs and timezone rules: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZoneId.html
- Oracle Java SE 25 — **java.time.zone.ZoneRules**: gaps, overlaps, and valid offsets: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/zone/ZoneRules.html
- Oracle — **JDBC 4.2 Specification**: mapping Java 8 date/time types: https://jcp.org/en/jsr/detail?id=221
- PostgreSQL — **Date/Time Types**: date/time/timestamp and timezone semantics: https://www.postgresql.org/docs/current/datatype-datetime.html
- MySQL — **Date and Time Data Types**: precision and timezone behavior: https://dev.mysql.com/doc/refman/8.4/en/date-and-time-types.html

**Conclusion:** Integrating dates and times with JDBC starts with choosing the right semantics: `LocalDate` for calendar dates, `LocalTime` for local wall times, `LocalDateTime` for zoneless timestamps, `OffsetDateTime` for timestamps with offset, and `Instant` for absolute instants in the domain. JDBC 4.2 supports typed `setObject`/`getObject`, while the driver and database determine actual mapping support and precision. Store `ZoneId` separately when civil schedules are needed, compute day bounds per region, and query with `[start,end)`. Test round-trips on the real database and driver with DST, session time zones, `NULL`, and precision; never rely on localized strings or the default time zone.