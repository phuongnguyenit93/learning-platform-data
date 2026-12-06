# Using LocalDate, LocalTime, and LocalDateTime with JDBC

When developing Java applications that connect to relational databases, date and time data types should reflect **true business semantics** before choosing SQL columns or JDBC calls. A delivery date, an opening hour, and an appointment start time may all look like date-time values when displayed, yet they carry different meanings. The `java.time` API expresses these values clearly; starting with JDBC 4.2, compliant drivers can directly accept and return `LocalDate`, `LocalTime`, and `LocalDateTime` via `PreparedStatement` and `ResultSet`.

This lesson focuses on the three **timezone-less** value types in `java.time` and how they map to `DATE`, `TIME`, and `TIMESTAMP` columns. After this lesson, you will be able to:

- Choose the right Java and SQL types for dates, times, or local date-times.
- Write and read values using `setObject` / `getObject(..., Class)` in JDBC 4.2.
- Use `java.sql.Date`, `Time`, and `Timestamp` conversion methods when compatibility with older drivers is required.
- Avoid confusing local time, timezones (`ZoneId`), and absolute instants (`Instant`).
- Spot issues related to `NULL`, fractional-second precision, timezone shifts, daylight saving transition days, and DBMS compatibility.

## 1. Choosing Types by Data Meaning

Three classes in `java.time` describe three distinct concepts:

| Business data | Java type | Common SQL type | Example |
| --- | --- | --- | --- |
| Calendar date, no time needed | `LocalDate` | `DATE` | Delivery date: `2026-11-17` |
| Time of day, no date needed | `LocalTime` | `TIME` or `TIME WITHOUT TIME ZONE` | Opening time: `09:30:00` |
| Date and time on a local calendar | `LocalDateTime` | `TIMESTAMP` or `TIMESTAMP WITHOUT TIME ZONE` | Appointment: `2026-11-17T09:30:00` |

`LocalDate` has **no time of day**. `LocalTime` has **no date**. `LocalDateTime` holds both, yet has **no timezone and no UTC offset**.

That means:

~~~java
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;

LocalDate day = LocalDate.of(2026, 11, 17);
LocalTime opening = LocalTime.of(9, 30);
LocalDateTime appointment = LocalDateTime.of(day, opening);

System.out.println(day);         // 2026-11-17
System.out.println(opening);     // 09:30
System.out.println(appointment); // 2026-11-17T09:30
~~~

The value `appointment` states that the appointment starts at 09:30 on November 17, 2026 on a local calendar, but by itself it **cannot answer** "09:30 in which city or timezone?" or "what is the corresponding UTC instant?".

**Do not infer from the word "timestamp" that the value is always UTC.** `LocalDateTime` fits `TIMESTAMP WITHOUT TIME ZONE` when business logic requires preserving exact wall-clock date and time fields, whereas representing an absolute instant requires a different policy.

## 2. Creating and Manipulating `java.time` Values

`LocalDate`, `LocalTime`, and `LocalDateTime` are **immutable**: methods like `plusDays` or `plusHours` return new values.

~~~java
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;

LocalDate checkInDay = LocalDate.parse("2026-11-17");
LocalTime checkInHour = LocalTime.parse("14:30:00");
LocalDateTime checkIn = LocalDateTime.of(checkInDay, checkInHour);

LocalDate checkOutDay = checkInDay.plusDays(2);
LocalDateTime reminder = checkIn.minusHours(1);

System.out.println(checkOutDay); // 2026-11-19
System.out.println(reminder);    // 2026-11-17T13:30

DateTimeFormatter displayFormat =
        DateTimeFormatter.ofPattern("dd/MM/uuuu HH:mm");
System.out.println(checkIn.format(displayFormat)); // 17/11/2026 14:30
~~~

You should clearly separate **data values** from **display strings**:

- `LocalDate.parse("2026-11-17")`, `LocalTime.parse("14:30:00")`, and `LocalDateTime.parse("2026-11-17T14:30:00")` parse their respective default ISO formats.
- `DateTimeFormatter` is used when parsing or formatting a specific pattern.
- When saving via JDBC, pass the `java.time` object as a **typed parameter** rather than formatting it into a string and concatenating it into SQL. The driver and database handle data type mapping.
- If an input string uses a space between date and time instead of `T`, use an appropriate formatter or input-layer parser; do not assume default `LocalDateTime.parse` accepts every SQL format.

### Current Values Depend on the Clock and Timezone

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock businessClock = Clock.system(businessZone);

LocalDate todayAtBranch = LocalDate.now(businessClock);
LocalDateTime localNowAtBranch = LocalDateTime.now(businessClock);
~~~

This example produces the date and time in the business timezone. The resulting `LocalDateTime` **retains only the date and time**, not the `ZoneId` that was used. If you need to reconstruct the exact instant later, you must also store the timezone or use an appropriate absolute-instant representation.

## 3. Mapping Java Time to SQL via JDBC 4.2

Here is the common mapping when using SQL temporal types **without a timezone**:

~~~mermaid
flowchart LR
    LD["LocalDate"] --> SET["PreparedStatement.setObject"]
    LT["LocalTime"] --> SET
    LDT["LocalDateTime"] --> SET
    SET --> DB["SQL DATE / TIME / TIMESTAMP"]
    DB --> GET["ResultSet.getObject(..., Class)"]
    GET --> LD2["LocalDate"]
    GET --> LT2["LocalTime"]
    GET --> LDT2["LocalDateTime"]
~~~

Since JDBC 4.2, applications can pass modern temporal objects directly:

~~~java
LocalDate serviceDate = LocalDate.of(2026, 11, 17);
LocalTime openingTime = LocalTime.of(9, 30);
LocalDateTime beginsAtLocal =
        LocalDateTime.of(2026, 11, 17, 10, 0);

String sql = """
    INSERT INTO service_windows
        (id, service_date, opening_time, begins_at_local)
    VALUES (?, ?, ?, ?)
    """;

// In projects using Java 8–14, replace the text block above with a regular SQL string.
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 101L);
    ps.setObject(2, serviceDate);
    ps.setObject(3, openingTime);
    ps.setObject(4, beginsAtLocal);
    ps.executeUpdate();
}
~~~

**Note on Java versions:** Text blocks `"""..."""` are Java 15+ syntax; the JDBC calls in the example still work on Java 8+ once the SQL statement is replaced with a regular string.

`setObject` informs the driver of the Java value so it maps to the corresponding SQL type. If you need to specify the SQL type explicitly, you can use an overload taking `SQLType` or an `int` SQL type, such as `ps.setObject(2, serviceDate, java.sql.JDBCType.DATE)`, on drivers that support it; actual compatibility must be verified with your driver. In standard workflows, declaring the right column type and passing the matching `java.time` value is sufficient.

To avoid any ambiguity about how the application structures and accesses data, the next section uses a more complete example with `DataSource`, `PreparedStatement`, and `ResultSet`.

## 4. Minimal CRUD Example with `DataSource`

Suppose a service system needs to store an operating day, opening time, and the start time of a service window in the branch's local clock.

### 4.1. Database Schema

~~~sql
CREATE TABLE service_windows (
    id BIGINT PRIMARY KEY,
    service_date DATE NOT NULL,
    opening_time TIME NOT NULL,
    begins_at_local TIMESTAMP NOT NULL
);
~~~

In this model, `begins_at_local` is strictly the branch's **wall-clock time**. The application must know the branch timezone from configuration or a separate column if it needs to convert to an absolute instant. Specific syntax and `TIMESTAMP` semantics can differ across DBMSs; this example assumes the `TIMESTAMP` column holds date and time **without a timezone**.

### 4.2. Repository Using JDBC

The following code is Java 8+ compatible, provided the driver supports JDBC 4.2 `java.time` mappings:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class ServiceWindowRepository {
    private final DataSource dataSource;

    public ServiceWindowRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void insert(
            long id,
            LocalDate serviceDate,
            LocalTime openingTime,
            LocalDateTime beginsAtLocal) throws SQLException {

        Objects.requireNonNull(serviceDate, "serviceDate");
        Objects.requireNonNull(openingTime, "openingTime");
        Objects.requireNonNull(beginsAtLocal, "beginsAtLocal");

        String sql = "INSERT INTO service_windows "
                + "(id, service_date, opening_time, begins_at_local) "
                + "VALUES (?, ?, ?, ?)";

        try (Connection con = dataSource.getConnection();
             PreparedStatement ps = con.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setObject(2, serviceDate);
            ps.setObject(3, openingTime);
            ps.setObject(4, beginsAtLocal);
            ps.executeUpdate();
        }
    }

    public Optional<LocalDateTime> findStart(long id)
            throws SQLException {
        String sql = "SELECT begins_at_local "
                + "FROM service_windows WHERE id = ?";

        try (Connection con = dataSource.getConnection();
             PreparedStatement ps = con.prepareStatement(sql)) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty(); // Row not found.
                }

                LocalDateTime result =
                        rs.getObject("begins_at_local",
                                     LocalDateTime.class);
                if (result == null) {
                    // Schema has NOT NULL; this is invalid data.
                    throw new SQLException(
                            "begins_at_local unexpectedly NULL");
                }
                return Optional.of(result);
            }
        }
    }
}
~~~

Usage example once the application has configured `DataSource` and the `service_windows` table:

~~~java
ServiceWindowRepository repo =
        new ServiceWindowRepository(dataSource);

LocalDate day = LocalDate.of(2026, 11, 17);
LocalTime open = LocalTime.of(9, 0);
LocalDateTime start = LocalDateTime.of(2026, 11, 17, 9, 30);

repo.insert(101L, day, open, start);

LocalDateTime loaded = repo.findStart(101L)
        .orElseThrow(() -> new IllegalStateException("Not found"));

System.out.println(start.equals(loaded)); // Expected: true
~~~

Depending on SQL dialect, column precision, and driver, nanoseconds may be rounded or truncated. The `equals` expectation above applies to the minute-precision example; do not infer that every `TIMESTAMP` column preserves nanoseconds.

Key technical characteristics:

1. **Parameters are 1-indexed.** The second column in `INSERT` receives `ps.setObject(2, serviceDate)`.
2. **`PreparedStatement` supports parameterization.** Do not concatenate dates and times directly into SQL strings, avoiding formatting issues, locale dependencies, SQL quoting issues, and SQL injection risks.
3. **`ResultSet.getObject(column, LocalDateTime.class)`** retrieves data as the desired Java type; similarly use `LocalDate.class` and `LocalTime.class` for `DATE` and `TIME`.
4. **`try-with-resources`** closes `ResultSet`, `PreparedStatement`, and `Connection`, even if an exception occurs.
5. **No timezone conversion occurs inside `LocalDateTime`.** Only the date and time matching the column's meaning are read/written; drivers or DBMSs may still apply specific policies for certain column types and connections.
6. When multiple writes must succeed together, use `Connection.setAutoCommit(false)` and `commit()/rollback()`; date-time type mapping does not replace transaction management.

### 4.3. Reading All Three Fields

~~~java
String sql = "SELECT service_date, opening_time, begins_at_local "
           + "FROM service_windows WHERE id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 101L);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            LocalDate date =
                    rs.getObject("service_date", LocalDate.class);
            LocalTime time =
                    rs.getObject("opening_time", LocalTime.class);
            LocalDateTime dateTime =
                    rs.getObject("begins_at_local",
                                 LocalDateTime.class);

            // Process values according to business logic.
        }
    }
}
~~~

`getObject` returns `null` if the SQL value is `NULL`. For `NOT NULL` columns, receiving null usually indicates corrupt data or a mapping anomaly. For nullable columns, explicitly model its meaning, such as "appointment time not set yet."

### 4.4. Writing Typed SQL `NULL`

For a column that allows missing date-times:

~~~java
import java.sql.Types;

if (cancelledAtLocal == null) {
    ps.setNull(2, Types.TIMESTAMP);
} else {
    ps.setObject(2, cancelledAtLocal);
}
~~~

This is an isolated snippet for a `PreparedStatement` whose parameter 2 corresponds to a nullable `TIMESTAMP` column. Similarly, `Types.DATE` or `Types.TIME` applies to the corresponding columns. Explicitly specifying the type when passing null reduces ambiguity in drivers or SQL statements that require type inference.

## 5. Compatibility with Legacy JDBC APIs

Some older systems or drivers still use `java.sql.Date`, `java.sql.Time`, and `java.sql.Timestamp`. These classes have conversion methods to and from `java.time`, but you must watch their semantics and precision:

| Modern Type | Corresponding `java.sql` Type | Java → Legacy JDBC | Legacy JDBC → Java |
| --- | --- | --- | --- |
| `LocalDate` | `java.sql.Date` | `Date.valueOf(localDate)` | `date.toLocalDate()` |
| `LocalTime` | `java.sql.Time` | `Time.valueOf(localTime)` | `time.toLocalTime()` |
| `LocalDateTime` | `java.sql.Timestamp` | `Timestamp.valueOf(localDateTime)` | `timestamp.toLocalDateTime()` |

~~~java
import java.sql.Date;
import java.sql.Time;
import java.sql.Timestamp;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;

LocalDate day = LocalDate.of(2026, 11, 17);
LocalTime time = LocalTime.of(9, 30);
LocalDateTime dateTime = LocalDateTime.of(2026, 11, 17, 9, 30);

ps.setDate(1, Date.valueOf(day));
ps.setTime(2, Time.valueOf(time));
ps.setTimestamp(3, Timestamp.valueOf(dateTime));

// After executing the query:
Date sqlDate = rs.getDate("service_date");
Time sqlTime = rs.getTime("opening_time");
Timestamp sqlTimestamp = rs.getTimestamp("begins_at_local");

LocalDate readDay = sqlDate == null ? null : sqlDate.toLocalDate();
LocalTime readTime = sqlTime == null ? null : sqlTime.toLocalTime();
LocalDateTime readDateTime =
        sqlTimestamp == null ? null : sqlTimestamp.toLocalDateTime();
~~~

Notes:

- `java.sql.Date`, `Time`, and `Timestamp` are legacy API types inheriting the epoch-based mechanism of `java.util.Date`. Conversions involving the default timezone, `Calendar`, or driver settings can produce unexpected behavior.
- `java.sql.Time` can lose fractional-second precision when using legacy conversion methods, whereas `LocalTime` can hold up to nanoseconds. If sub-second precision is needed, prefer direct mapping with a JDBC 4.2 driver and test the actual `TIME` column.
- `Timestamp` can hold nanoseconds, yet stored precision still depends on the DBMS and column definition.
- Using `LocalDate`, `LocalTime`, and `LocalDateTime` directly keeps business code clearer. Use legacy types only at compatibility boundaries when needed.

**Do not convert `LocalDateTime` to `java.util.Date` or `Instant` arbitrarily.** That conversion requires a `ZoneId` or `ZoneOffset` to determine an exact instant.

## 6. Timezones: The Three `Local*` Types Carry No Region Information

Suppose two stores have an "opens at 09:00" schedule:

- The branch in `Asia/Ho_Chi_Minh` opens at 09:00 local time.
- The branch in `Europe/Paris` also opens at 09:00 local time.

A `LocalTime.of(9, 0)` can store **the local-time opening rule** for both. However, the same clock time does not mean both begin operating at the same global instant.

| Type | Has date? | Has time? | Has offset/timezone? | Identifies an instant? |
| --- | --- | --- | --- | --- |
| `LocalDate` | Yes | No | No | No |
| `LocalTime` | No | Yes | No | No |
| `LocalDateTime` | Yes | Yes | No | No |
| `OffsetDateTime` | Yes | Yes | UTC offset | Yes |
| `ZonedDateTime` | Yes | Yes | `ZoneId` and offset | Yes |
| `Instant` | Represents UTC instant | Yes | UTC reference | Yes |

`ZonedDateTime` preserves timezone rules (`ZoneId`). `OffsetDateTime` keeps the offset at a point in time, which is insufficient to represent all historical or future transitions of a region. `Instant` represents a single point on the timeline.

### Converting Local Date-Time to an Absolute Instant

If the application has a `LocalDateTime` from a branch schedule and knows the corresponding `ZoneId`:

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

LocalDateTime localStart =
        LocalDateTime.of(2026, 11, 17, 9, 30);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime zonedStart = localStart.atZone(zone);
Instant instant = zonedStart.toInstant();

System.out.println(instant); // 2026-11-17T02:30:00Z
~~~

This example uses a normal date-time in Ho Chi Minh City (UTC+07:00). In timezones with daylight saving transitions, `atZone` applies default rules to resolve nonexistent or repeated times. If business rules require a uniquely defined instant, **validate the time before converting**.

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

ZoneId paris = ZoneId.of("Europe/Paris");
LocalDateTime candidate =
        LocalDateTime.of(2026, 3, 29, 2, 30);

List<ZoneOffset> offsets =
        paris.getRules().getValidOffsets(candidate);

if (offsets.isEmpty()) {
    System.out.println("Time does not exist due to daylight saving transition");
} else if (offsets.size() > 1) {
    System.out.println("Ambiguous time: multiple valid offsets exist");
} else {
    ZonedDateTime resolved =
            ZonedDateTime.ofLocal(candidate, paris, offsets.get(0));
    System.out.println(resolved.toInstant());
}
~~~

For example, in Paris, **2026-03-29 at 02:30** does not exist when springing forward to daylight saving time; **2026-10-25 at 02:30** occurs twice when falling back to standard time. Thus, `LocalDateTime` alone is not enough to guarantee an appointment or event corresponds to exactly one instant.

### Designing Data by Purpose

- **Birth dates, calendar due dates:** use `LocalDate` + `DATE`.
- **Daily opening hours:** use `LocalTime` + `TIME`; store `ZoneId` for branches elsewhere if tied to real instants.
- **Local appointments:** use `LocalDateTime` + `ZoneId` (usually as an IANA string like `Asia/Ho_Chi_Minh`) if conversion to `Instant` is needed. Define a policy for repeated or nonexistent times.
- **Record creation or transaction instants:** prefer an absolute instant model, such as `Instant` or `OffsetDateTime` with a SQL type and UTC policy appropriate to the DBMS. Do not assume that a `LocalDateTime` saved in a `TIMESTAMP` column will automatically be accurate as UTC.

DBMSs differ significantly. For example, `TIMESTAMP WITHOUT TIME ZONE` and `TIMESTAMP WITH TIME ZONE` are two distinct SQL concepts; some DBMSs use a type named `TIMESTAMP` with their own session-timezone conversion behavior or semantics. Check documentation and test on the **exact database, driver, and connection configuration** your application uses.

## 7. Pitfalls When Reading and Writing Dates and Times

### 7.1. Fractional-Second Precision

`LocalTime` and `LocalDateTime` support precision down to **nanoseconds**, but SQL columns, drivers, or databases may only support milliseconds or microseconds.

~~~java
LocalTime preciseTime =
        LocalTime.of(9, 30, 15, 123_456_789);

LocalDateTime preciseDateTime =
        LocalDateTime.of(2026, 11, 17, 9, 30, 15, 123_456_789);
~~~

A `TIME(3)` column may keep only milliseconds; `TIMESTAMP(6)` may keep microseconds if the DBMS supports that syntax and precision. When writing `123456789` nanoseconds into a lower-resolution column, the driver/database may truncate, round, or reject it. A normalization policy should be clearly defined for the application.

For example, to drop nanoseconds below microseconds right in Java:

~~~java
import java.time.temporal.ChronoUnit;

LocalDateTime normalized =
        preciseDateTime.truncatedTo(ChronoUnit.MICROS);
// 2026-11-17T09:30:15.123456
~~~

This is **truncation**, not rounding. If business rules require rounding, design the appropriate rule and test values that roll over into a new second, minute, or day.

### 7.2. `LocalDateTime` and JVM / SQL Session Timezones

In domain semantics, `LocalDateTime` contains no timezone. However, an application can inadvertently alter values when converting to `Timestamp`, when the SQL column applies timezone conversion, or when the driver uses the JVM/session timezone.

To minimize bugs:

1. Choose column types that reflect the exact meaning (timezone-less or absolute instant).
2. Prefer `setObject` / `getObject(..., Class)` with JDBC 4.2 when supported by the driver.
3. Configure JVM and connection timezones consistently if required by the driver/DBMS.
4. Write real tests running under **two different JVM or SQL session timezones**, especially around DST transition days.
5. Inspect driver/DBMS-specific settings instead of assuming all JDBC drivers interpret `TIMESTAMP` the same way.

### 7.3. Formatting, Locale, and SQL Statements

Do not store date-time values as locally formatted strings such as `17/11/2026 09:30` in text columns if you need date-range queries, sorting, or temporal constraints. Also do not write:

~~~java
// Avoid: prone to formatting errors or SQL injection.
String unsafe = "SELECT * FROM service_windows "
        + "WHERE service_date = '" + userInput + "'";
~~~

Replace with:

~~~java
LocalDate date = LocalDate.parse(userInput); // For example, ISO input.
String sql = "SELECT * FROM service_windows "
        + "WHERE service_date = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setObject(1, date);
    try (ResultSet rs = ps.executeQuery()) {
        // Read results.
    }
}
~~~

When finding all records for a given day, use `DATE` when the domain genuinely stores a calendar date. If using a column representing absolute instants, convert **both boundaries of the day in the business timezone** into an appropriate time range; do not arbitrarily strip the date using the JVM's timezone.

### 7.4. Historical Data and Date Ranges

`LocalDate` uses the ISO-8601 calendar system (`proleptic Gregorian` calendar extended backward). Databases may apply different range limits, display formats, or historical rules. For dates far in the past or future, test read/write behavior through the driver and DBMS. Do not assume every valid `LocalDate` value can be stored in every `DATE` column.

## 8. Verifying a JDBC Date-Time Flow

An integration test should use the **application's exact database and driver**, create a table with `DATE`, `TIME`, and `TIMESTAMP`, and run at least the following cases:

| Case | Test value | What to verify |
| --- | --- | --- |
| Calendar date | `2026-11-17` | `LocalDate` reads back the same date |
| Time of day | `09:30:00` | `LocalTime` does not shift hours |
| Local date-time | `2026-11-17T09:30:00` | `LocalDateTime` preserves exact date and time fields |
| Fractional seconds | `09:30:15.123456789` | Stored precision; whether truncation or rounding occurs |
| `NULL` in nullable column | `null` | `getObject` returns null and application handles it properly |
| DST transition day | Paris `2026-03-29T02:30` and `2026-10-25T02:30` | Detects nonexistent or repeated hours when converting to `Instant` |
| Different timezones | Run with different JVM/DB settings | Local date-time values do not shift unexpectedly |

When comparing round-trip results, use `equals` when **all fields** must remain intact and sufficient precision was chosen; if rules allow losing fractional-second precision, normalize both input and output to the same resolution before comparing. Do not rely on `toString` as the primary correctness check for data types.

### Self-Check Questions

1. A store opens at `08:00` every day. Should you choose `LocalTime` or `LocalDateTime`? Why?
2. Is the value `2026-11-17T09:30` stored in `LocalDateTime` enough to know a unique `Instant`?
3. What three calls write `LocalDate`, `LocalTime`, and `LocalDateTime` into a `PreparedStatement` using JDBC 4.2?
4. When reading a `DATE` column into `LocalDate`, which `ResultSet` overload is provided?
5. Why might the nanosecond part of a `LocalTime` differ after reading back from the database?
6. For an appointment at 02:30 in Paris on a daylight saving transition day, what information must the application check before creating an `Instant`?

**Suggested answers:** (1) `LocalTime`, because it is a time-of-day rule; (2) no, you need `ZoneId` or `ZoneOffset` and may need to resolve ambiguous times; (3) `setObject(index, value)` for each type; (4) `getObject(column, LocalDate.class)`; (5) column/driver precision may be lower than nanoseconds; (6) `ZoneId`, valid offset rules, and a policy for nonexistent or repeated times.

Using `LocalDate`, `LocalTime`, and `LocalDateTime` properly with JDBC begins with **choosing data types according to business semantics**. When using `PreparedStatement` and `ResultSet` per JDBC 4.2, ensuring a matching SQL schema, and thoroughly testing timezone boundaries, a Java application can store and query dates and times clearly and consistently.
