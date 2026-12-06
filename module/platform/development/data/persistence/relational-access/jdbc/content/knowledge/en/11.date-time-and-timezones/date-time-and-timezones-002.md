# Mapping DATE, TIME, and TIMESTAMP by Data Semantics

When working with relational databases via **JDBC**, choosing date and time types is not merely about choosing display formats like `dd/MM/yyyy` or `HH:mm:ss`. The data type determines **what information is stored**, what information is lost, and whether two systems in different timezones interpret the same value identically. `PreparedStatement` and `ResultSet` pass and retrieve typed values; the most important part is choosing the right **SQL ↔ Java** type pair according to business meaning.

In this lesson, we distinguish the three common types `DATE`, `TIME`, and `TIMESTAMP`, use the `java.time` API with JDBC 4.2 and above, and examine when `TIMESTAMP WITH TIME ZONE` or storing an additional timezone identifier is needed. The examples use `DataSource` to obtain connections, parameterized SQL statements, and `try-with-resources` to close resources properly.

## 1. A Date-Time Value Can Carry Different Meanings

Consider four pieces of information:

- A customer's **birth date**: `2000-04-12`. We care about the date on the calendar, with no need for time or timezone.
- **Daily opening time**: `08:30`. We care about the time on a clock, without specifying a particular date yet.
- **Appointment in local time**: `2026-12-24 09:15` in Ho Chi Minh City. We have a date and time, but need the location's timezone to determine the global instant.
- **Instant when a transaction occurred**: `2026-12-24T02:15:00Z`. We need to identify a *unique point* on the timeline, regardless of where the viewer is located.

You should not force all of the scenarios above into `TIMESTAMP`. Doing so easily leads the program to attach an artificial `00:00:00` time, depend on the server's default timezone, or misinterpret a local time as an absolute instant.

| Data meaning | Appropriate SQL type | Recommended Java type | Has date? | Has time? | Uniquely identifies an absolute instant? |
|---|---|---|---|---|---|
| Calendar date, e.g., birth date | `DATE` | `LocalDate` | Yes | No | No |
| Clock time, e.g., opening time | `TIME` (without time zone) | `LocalTime` | No | Yes | No |
| Local date + time, e.g., appointment | `TIMESTAMP` (without time zone) | `LocalDateTime` | Yes | Yes | No |
| Instant with UTC offset information | `TIMESTAMP WITH TIME ZONE` if DBMS supports it | `OffsetDateTime` | Yes | Yes | Yes, after converting to `Instant` |

> **Core rule:** `LocalDateTime` does **not** contain a timezone or UTC offset. Two identical `2026-12-24T09:15` values in Hanoi and Paris only share the same *clock time*, not the same *instant*.

## 2. `DATE` ↔ `LocalDate`: Calendar Date Only

`DATE` fits birth dates, certificate issue dates, calendar expiration dates, or policy effective dates. With JDBC 4.2 and a supporting driver, it maps directly to `java.time.LocalDate`:

```java
import java.time.LocalDate;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

LocalDate birthday = LocalDate.of(2000, 4, 12);

// Write to a DATE column:
ps.setObject(1, birthday);

// Read from a DATE column:
LocalDate savedBirthday = rs.getObject("birthday", LocalDate.class);
```

`LocalDate` has no time of day, UTC offset, or `ZoneId`. Consequently, there is no business reason to convert a birth date to an `Instant` or add/subtract hours when a user changes timezones. If the UI needs to display `12/04/2000`, format it **after reading**, for example using `DateTimeFormatter`; display formatting does not dictate the column type or how JDBC binds parameters.

In SQL, for example:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    birthday DATE
);
```

Do not use `TIMESTAMP` for a birth date and store `00:00:00`: that assumed value can shift to another day when another system interprets it in its own timezone.

## 3. `TIME` ↔ `LocalTime`: Time Within a Day

`TIME` has no date information and suits opening hours, fixed shift start times, or daily recurring clock times. JDBC 4.2 maps `TIME` without time zone to `LocalTime`:

```java
import java.time.LocalTime;

LocalTime openingTime = LocalTime.of(8, 30);
ps.setObject(1, openingTime); // TIME column

LocalTime savedOpeningTime = rs.getObject("opening_time", LocalTime.class);
```

`08:30` on its own does not state whether it is `08:30` in Vietnam or in Europe. If an opening schedule belongs to a specific branch, the timezone usually resides in the **branch** data, not inside `LocalTime`.

Two easily overlooked details:

1. A time window like `22:00–02:00` **crosses midnight**. Simply comparing `endTime.isAfter(startTime)` yields the wrong result if business rules allow overnight shifts.
2. `TIME` represents *time of day*, not duration. A duration of `90 minutes` should use `Duration` in Java and be stored appropriately as seconds or minutes; do not store it as `TIME '01:30:00'`.

Some databases have `TIME WITH TIME ZONE`, but support levels and semantics vary across DBMSs. Do not assume every `TIME` column preserves or automatically applies a timezone.

## 4. `TIMESTAMP` ↔ `LocalDateTime`: Date and Time **Without Time Zone**

`TIMESTAMP` in the standard SQL sense (*timestamp without time zone*) stores date + time, such as `2026-12-24 09:15:00`. In Java, the corresponding type is `LocalDateTime`:

```java
import java.time.LocalDateTime;

LocalDateTime appointmentLocal =
        LocalDateTime.of(2026, 12, 24, 9, 15);

ps.setObject(1, appointmentLocal); // TIMESTAMP column without time zone

LocalDateTime savedLocal =
        rs.getObject("appointment_local", LocalDateTime.class);
```

This type is suitable when business logic defines date and time by a *clock at a location*: class schedules at 09:15 at an office, service center appointments, or local broadcast start times for a TV program. However, if you need to convert it to an `Instant`, you must know that location's timezone and any seasonal transition rules if applicable.

With only `LocalDateTime`, you cannot know what UTC time `2026-12-24 09:15` corresponds to. `LocalDateTime.now()` also only returns the local time of the running environment, with no timezone information retained in the object.

### Complete JDBC Example: Storing and Reading All Three Types Properly

Suppose a JDBC system manages service dates, opening times, and appointments at a branch. Using SQL supported by the DBMS:

```sql
CREATE TABLE service_schedule (
    id BIGINT PRIMARY KEY,
    service_day DATE NOT NULL,
    opening_time TIME NOT NULL,
    appointment_local TIMESTAMP NOT NULL,
    zone_id VARCHAR(64) NOT NULL
);
```

`zone_id` holds the branch's **IANA timezone ID**, such as `Asia/Ho_Chi_Minh`. This is separate data because a `TIMESTAMP` column does not inherently carry a timezone ID.

The following Java code assumes the application has already configured `javax.sql.DataSource dataSource`. Using `?` placeholders allows JDBC to bind values by type rather than concatenating strings or manually formatting dates/times to build SQL:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZoneId;

// dataSource is provided by the application configuration layer.
LocalDate serviceDay = LocalDate.of(2026, 12, 24);
LocalTime openingTime = LocalTime.of(8, 30);
LocalDateTime appointmentLocal =
        LocalDateTime.of(2026, 12, 24, 9, 15);
String zoneId = "Asia/Ho_Chi_Minh";

String insertSql = "INSERT INTO service_schedule "
        + "(id, service_day, opening_time, appointment_local, zone_id) "
        + "VALUES (?, ?, ?, ?, ?)";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(insertSql)) {
    ps.setLong(1, 1001L);
    ps.setObject(2, serviceDay);       // DATE -> LocalDate
    ps.setObject(3, openingTime);      // TIME -> LocalTime
    ps.setObject(4, appointmentLocal); // TIMESTAMP -> LocalDateTime
    ps.setString(5, zoneId);          // Timezone stored separately
    ps.executeUpdate();
}

String selectSql = "SELECT service_day, opening_time, "
        + "appointment_local, zone_id FROM service_schedule WHERE id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(selectSql)) {
    ps.setLong(1, 1001L);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            LocalDate day = rs.getObject("service_day", LocalDate.class);
            LocalTime opens = rs.getObject("opening_time", LocalTime.class);
            LocalDateTime local =
                    rs.getObject("appointment_local", LocalDateTime.class);
            ZoneId zone = ZoneId.of(rs.getString("zone_id"));

            System.out.println("Service day: " + day);
            System.out.println("Opening time: " + opens);
            System.out.println("Appointment: " + local + " at " + zone);
        }
    }
}
```

With JDBC, querying and commit timing are separate concerns. If writes across multiple tables must succeed or fail together, use transactions via `Connection`; choosing the right date-time types does not replace transaction management.

## 5. When Data Represents an *Instant*, What Should You Use?

An event such as "payment confirmed" needs to be ordered and compared on a single timeline. In Java, `Instant` expresses this requirement precisely. When the DBMS and driver support `TIMESTAMP WITH TIME ZONE`, JDBC 4.2 standardizes mapping with `OffsetDateTime`:

```sql
-- Actual syntax and storage behavior must be verified against the DBMS.
CREATE TABLE audit_event (
    id BIGINT PRIMARY KEY,
    occurred_at TIMESTAMP WITH TIME ZONE NOT NULL
);
```

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

Instant occurredAt = Instant.now();
OffsetDateTime utcValue = occurredAt.atOffset(ZoneOffset.UTC);

// PreparedStatement for INSERT, target column is TIMESTAMP WITH TIME ZONE:
ps.setObject(1, utcValue);

// ResultSet for SELECT:
OffsetDateTime dbValue =
        rs.getObject("occurred_at", OffsetDateTime.class);
Instant sameInstant = dbValue.toInstant();
```

`OffsetDateTime` contains a UTC offset (for example `+07:00`), which is enough to derive an `Instant`. However, **a UTC offset is not a timezone region**: `+07:00` does not carry all historical or transition rules of `Asia/Ho_Chi_Minh`. Many DBMSs store only a normalized instant and may return a different offset than the original one; do not assume a `TIMESTAMP WITH TIME ZONE` column preserves the user-entered offset or timezone name.

If business logic needs to know *which timezone the user chose*, store an additional `zone_id` column such as `Europe/Paris` or `Asia/Ho_Chi_Minh`. For future appointments, you typically need to store both the intended `LocalDateTime` and the `ZoneId` so local clock rules remain clear. When a notification needs to be sent or an action executed at a specific moment, the application resolves that pair to an `Instant` according to business policy.

### Converting Local Time to an Actual Instant

In regions with daylight saving time (DST), the same `LocalDateTime` may not exist or may occur twice. You can check before converting:

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

LocalDateTime chosenLocal = LocalDateTime.of(2026, 10, 25, 2, 30);
ZoneId branchZone = ZoneId.of("Europe/Paris");
List<ZoneOffset> validOffsets =
        branchZone.getRules().getValidOffsets(chosenLocal);

if (validOffsets.isEmpty()) {
    throw new IllegalArgumentException("Local time does not exist due to DST");
}
if (validOffsets.size() > 1) {
    throw new IllegalArgumentException("Local time is repeated: must select offset");
}

Instant appointmentInstant =
        chosenLocal.atOffset(validOffsets.get(0)).toInstant();
```

This validation rule intentionally rejects ambiguous times. A real application may let the user choose one of the two offsets when the time repeats, or suggest another time when the time does not exist. `LocalDateTime.atZone(zone)` has a built-in rule to resolve DST cases automatically; use that default only if business policy accepts it.

## 6. Support Across Databases and JDBC Drivers

Identical column names do not guarantee identical behavior across DBMSs:

| DBMS / column type | Points to note |
|---|---|
| PostgreSQL `DATE`, `TIME`, `TIMESTAMP WITHOUT TIME ZONE` | Clearly separates date, time, and local date-time; `LocalDate`, `LocalTime`, and `LocalDateTime` match semantically. |
| PostgreSQL `TIMESTAMP WITH TIME ZONE` (`timestamptz`) | Stores an instant, does not retain the input timezone name; displayed values depend on the session timezone setting. |
| MySQL `DATETIME` | Stores local date-time values, generally matching `LocalDateTime` semantics rather than `Instant`. |
| MySQL `TIMESTAMP` | Converts based on the session timezone on write/read; should not be assumed equivalent to a timezone-less `TIMESTAMP` in every DBMS. |
| Other JDBC drivers | Not every driver fully supports `setObject(java.time...)` and `getObject(..., Class<T>)`, or the same fractional-second precision. |

The SQL examples in this article illustrate standard types and are not guaranteed to run verbatim on every DBMS. When choosing a driver, verify the JDBC version, exact SQL types, session timezone, and conversion behavior documented by the vendor. In particular, verify any type named `TIMESTAMP` because that name can represent two different semantics across systems.

## 7. Legacy `java.sql.Date`, `Time`, `Timestamp` APIs and Common Pitfalls

Before JDBC 4.2, programs commonly used the `java.sql.*` classes:

| SQL Column | Legacy Type | Explicit Conversion with `java.time` |
|---|---|---|
| `DATE` | `java.sql.Date` | `Date.valueOf(localDate)`; `sqlDate.toLocalDate()` |
| `TIME` | `java.sql.Time` | `Time.valueOf(localTime)`; `sqlTime.toLocalTime()` |
| `TIMESTAMP` | `java.sql.Timestamp` | `Timestamp.valueOf(localDateTime)`; `sqlTimestamp.toLocalDateTime()` |

Example with a driver that does not yet support direct `LocalDate` mapping:

```java
LocalDate date = LocalDate.of(2026, 12, 24);
ps.setDate(1, java.sql.Date.valueOf(date));

java.sql.Date fromDb = rs.getDate("service_day");
LocalDate restored = (fromDb == null) ? null : fromDb.toLocalDate();
```

The legacy APIs carry millisecond-based representations and can involve the default timezone or driver-specific conversion behavior. `java.sql.Time` is also unsuitable if high-precision fractional seconds must be preserved. Therefore, with drivers supporting JDBC 4.2, bind and read using `java.time` and test actual database *round-trip* behavior.

When encountering `setTimestamp(..., Calendar)` or `getTimestamp(..., Calendar)`, understand that `Calendar` only provides timezone context for certain legacy conversions; it does **not turn** a timezone-less `TIMESTAMP` column into a data type containing a `ZoneId`.

### `NULL` Values

`ResultSet.getObject("service_day", LocalDate.class)` returns `null` if the SQL cell is `NULL`. When binding a typed null value, you can use:

```java
import java.sql.Types;

ps.setNull(1, Types.DATE);
ps.setNull(2, Types.TIME);
ps.setNull(3, Types.TIMESTAMP);
```

The `NOT NULL` columns in the `service_schedule` example require non-null values. Controlling `NULL` is a schema and business decision; do not substitute `1970-01-01` or `00:00` if they have no real meaning.

## 8. Precision, Queries, and Consistency

`LocalTime` and `LocalDateTime` can hold nanoseconds, whereas SQL columns and drivers may only keep seconds or a certain number of decimal places. For example, a value ending in `.123456789` can be rounded or truncated when passing through a `TIMESTAMP(3)` column that only stores milliseconds. Precision syntax such as `TIME(p)` and `TIMESTAMP(p)` also depends on the DBMS.

When filtering by a time range, prefer a **half-open** interval `[start, end)` to avoid manually constructing an end-of-day timestamp with maximum fractional seconds:

```java
LocalDate day = LocalDate.of(2026, 12, 24);
LocalDateTime start = day.atStartOfDay();
LocalDateTime end = day.plusDays(1).atStartOfDay();

String sql = "SELECT id FROM service_schedule "
        + "WHERE appointment_local >= ? AND appointment_local < ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setObject(1, start);
    ps.setObject(2, end);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }
    }
}
```

This query filters by the **local date stored in the `appointment_local` column**. If the column holds an *absolute instant*, you must determine the date in the reporting timezone and then convert **both day boundaries** into their corresponding `Instant` values before querying; do not assume every day in every timezone has exactly 24 hours because of DST.

When reproducing a date-shift or hour-shift bug, check simultaneously: the JVM's `ZoneId.systemDefault()`, the DB connection's session timezone, the actual column type, the driver version, and the conversion rules applied by the driver. Do not fix it by hardcoding `+ 7 hours` in the application: a UTC offset cannot replace a `ZoneId`, especially in regions with historical timezone changes.

## 9. Common Mistakes and How to Avoid Them

| Problematic Approach | Why It Is Wrong or Risky | How to Handle |
|---|---|---|
| Storing birth date in `TIMESTAMP` | Creates a fake time of day; can shift dates if interpreted in another timezone. | `DATE` ↔ `LocalDate`. |
| Using `TIME` to store a duration | Clock time differs from elapsed duration. | `Duration` in Java; store seconds/minutes or a supported duration type. |
| Treating `LocalDateTime` as a UTC instant | Has no offset or timezone; cannot determine an `Instant`. | Store `ZoneId` alongside local time, or use a column type that stores instants. |
| Using `TIMESTAMP WITH TIME ZONE` and expecting `Asia/Ho_Chi_Minh` to be preserved | This type may only store a normalized instant. | Store `zone_id` separately if the region name is needed. |
| Concatenating SQL strings like `... VALUES ('" + date + "')` | Depends on literal formatting, error-prone, and bypasses safe parameter binding. | `PreparedStatement#setObject(...)`. |
| Converting date-time to `String` and re-parsing at every layer | Locale/format dependent and can accidentally lose fractional seconds. | Keep `LocalDate`, `LocalTime`, `LocalDateTime`, or `OffsetDateTime` through the data access layer. |
| Assuming all drivers have the same `TIMESTAMP` behavior | DBMSs have different timezone rules and precisions. | Test with the exact driver, schema, and session configuration in the deployment environment. |

## 10. Verification Practice with JDBC

When building a repository/DAO, actually test a **write → read → compare** cycle on the target database. Choose test data that reflects business semantics rather than testing only `now()`:

1. **`DATE`:** normal dates and leap dates like `2024-02-29`; reading back as `LocalDate` must keep the exact date even when the application runs in a different timezone.
2. **`TIME`:** `00:00`, `23:59:59`, and times with fractional seconds if the schema supports them; clearly specify expected precision.
3. **`TIMESTAMP`:** `2026-12-24T09:15` must be read back as the exact stored local time, without adding or subtracting a UTC offset.
4. **Absolute instants:** the same `Instant` written with different offsets—if the DBMS stores an *instant*, compare via `toInstant()` rather than comparing strings or expecting the original offset verbatim.
5. **DST:** for branches using timezones with daylight saving transitions, test one repeated hour and one nonexistent hour, and verify the application enforces the proper policy.
6. **`NULL` and fractional seconds:** verify missing-data handling, rounding, and precision truncation by the driver/schema.

When verifying a specific mapper, you can express the assertion in Java:

```java
LocalDate expectedDate = LocalDate.of(2024, 2, 29);
// After INSERT then SELECT through the target JDBC driver:
LocalDate actualDate = rs.getObject("service_day", LocalDate.class);
if (!expectedDate.equals(actualDate)) {
    throw new AssertionError("DATE did not round-trip accurately");
}
```

This is a verification snippet placed inside an open `ResultSet` positioned on a test row; it does not replace a full integration test.

## 11. Choose the Type Before Writing SQL

Ask **"Is this value a date, a clock time, a local appointment, or an absolute instant?"** before picking the column type:

```text
Calendar date only?                -> DATE                  -> LocalDate
Time of day only?                  -> TIME                  -> LocalTime
Date + time on local clock?        -> TIMESTAMP             -> LocalDateTime
    Need location/timezone?        -> Store zone_id too     -> ZoneId
Single point in time?              -> SQL instant-type      -> OffsetDateTime / Instant
    Have TIMESTAMP WITH TIME ZONE? -> Use after verifying driver behavior
```

In JDBC, `setObject()` and `getObject(..., Class<T>)` keep `java.time` semantics clear; `PreparedStatement` handles parameter values and `ResultSet` returns typed data. Final correctness still depends on **the schema**, **DBMS/driver behavior**, and **business timezone rules**. When these three factors align, a Java application can handle dates and times without arbitrary conversions or formatting in the data access layer.
