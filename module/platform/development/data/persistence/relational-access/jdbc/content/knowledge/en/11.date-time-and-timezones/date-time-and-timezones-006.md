# Working with java.sql.Date, Time, and Timestamp in Legacy Code

Many Java applications accessing relational databases via **JDBC** were written before the `java.time` API existed. In the DAOs and repositories of those applications, you frequently encounter `java.sql.Date`, `java.sql.Time`, and `java.sql.Timestamp` along with `PreparedStatement#setDate`, `setTime`, `setTimestamp` and `ResultSet#getDate`, `getTime`, `getTimestamp`. Understanding these classes thoroughly helps you maintain systems, fix date-time shift bugs, and incrementally upgrade to modern Java without corrupting stored data.

This lesson focuses on the **legacy JDBC date-time APIs**, their meaning when mapped to SQL types, how they differ from `java.util.Date` and `java.time`, the effects of timezones and precision, and how to refactor legacy code safely. Examples use `DataSource`, `PreparedStatement`, and `ResultSet` to demonstrate parameterized SQL, CRUD, and connection management with standard JDBC APIs.

## 1. Understand the Semantics Before Reading Code

| SQL column type | Legacy JDBC class | Business data | Modern Java type |
|---|---|---|---|
| `DATE` | `java.sql.Date` | Calendar date, such as birth date or effective date | `LocalDate` |
| `TIME` (without time zone) | `java.sql.Time` | Time of day, such as opening time | `LocalTime` |
| `TIMESTAMP` (without time zone) | `java.sql.Timestamp` | Local date and time, such as a branch appointment | `LocalDateTime` |
| Absolute instant | Commonly `java.sql.Timestamp` in legacy code | An event that occurred at a unique point in time | `Instant`; `OffsetDateTime` if the SQL type is suitable |

All three classes—`java.sql.Date`, `java.sql.Time`, and `java.sql.Timestamp`—extend `java.util.Date`, which does not mean they represent the same information:

- `java.sql.Date` carries only **date** semantics when working with SQL `DATE`. Its internal time portion is not a business time.
- `java.sql.Time` carries only **time-of-day** semantics when working with SQL `TIME`. Its internal date portion is not a business date.
- `java.sql.Timestamp` holds date, time, and fractional seconds; the name `Timestamp` alone **does not assert that the SQL value has a timezone**.

The legacy classes use an epoch-millisecond-based internal representation, so constructing or interpreting values can be affected by the JVM or driver timezone. Conversely, a SQL `DATE` column generally has no instant concept, and a `TIMESTAMP WITHOUT TIME ZONE` column holds only date-time fields without a timezone name.

### Distinguishing `java.util.Date` and `java.sql.Date`

In legacy projects, reading the `import` section carefully is vital:

```java
import java.util.Date;

Date utilDate = new Date(); // Legacy point-in-time semantics

// SQL DATE is a different type:
java.sql.Date sqlDate = java.sql.Date.valueOf("2026-11-17");
```

`PreparedStatement#setDate` requires `java.sql.Date`, and does not directly accept `java.util.Date`. When both appear in the same file, write fully qualified class names to avoid confusion. Never convert a birth date into an `Instant` merely because `java.sql.Date` exposes `getTime()`.

## 2. Common JDBC Methods

| Operation | JDBC API | Java Type |
|---|---|---|
| Write `DATE` column | `ps.setDate(index, value)` | `java.sql.Date` |
| Read `DATE` column | `rs.getDate(column)` | `java.sql.Date` or `null` |
| Write `TIME` column | `ps.setTime(index, value)` | `java.sql.Time` |
| Read `TIME` column | `rs.getTime(column)` | `java.sql.Time` or `null` |
| Write `TIMESTAMP` column | `ps.setTimestamp(index, value)` | `java.sql.Timestamp` |
| Read `TIMESTAMP` column | `rs.getTimestamp(column)` | `java.sql.Timestamp` or `null` |
| Select timezone for legacy conversion | Overloads accepting `Calendar` | `Calendar` supplying timezone context |

Parameter indices in `PreparedStatement` start at **1**. When reading a `ResultSet`, you can use a column name or column index. Getters return `null` if the SQL cell is `NULL`, so always check before calling conversion methods.

### Creating Objects via Factories

```java
import java.sql.Date;
import java.sql.Time;
import java.sql.Timestamp;

Date serviceDay = Date.valueOf("2026-11-17");
Time opensAt = Time.valueOf("08:30:00");
Timestamp appointment = Timestamp.valueOf("2026-11-17 09:15:30.123456");

System.out.println(serviceDay);  // 2026-11-17
System.out.println(opensAt);     // 08:30:00
System.out.println(appointment); // Date-time with fractional seconds
```

The `valueOf(String)` methods expect API-defined formats, not arbitrary strings like `17/11/2026`. If UI strings arrive in another format, parse them according to business rules first; never concatenate them directly into SQL statements.

## 3. DAO Example: Using `Date`, `Time`, and `Timestamp` for CRUD

Suppose a database has a service schedule table:

```sql
CREATE TABLE legacy_schedule (
    id BIGINT PRIMARY KEY,
    service_day DATE NOT NULL,
    opening_time TIME NOT NULL,
    appointment_local TIMESTAMP NOT NULL
);
```

`service_day` is a calendar date, `opening_time` is a time of day, and `appointment_local` is the facility's local date and time. The SQL illustrates common data types; exact syntax and precision must be verified on your DBMS.

The following DAO accepts `java.time` inputs while using legacy JDBC APIs at the data boundary. This is a transitional approach when a system cannot yet swap out its driver:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Time;
import java.sql.Timestamp;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;

public final class LegacyScheduleDao {
    private final DataSource dataSource;

    public LegacyScheduleDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void create(long id,
                       LocalDate serviceDay,
                       LocalTime openingTime,
                       LocalDateTime appointmentLocal) throws SQLException {
        String sql = "INSERT INTO legacy_schedule "
                + "(id, service_day, opening_time, appointment_local) "
                + "VALUES (?, ?, ?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setDate(2, Date.valueOf(serviceDay));
            ps.setTime(3, Time.valueOf(openingTime));
            ps.setTimestamp(4, Timestamp.valueOf(appointmentLocal));
            ps.executeUpdate();
        }
    }

    public LocalDateTime findAppointment(long id) throws SQLException {
        String sql =
                "SELECT appointment_local FROM legacy_schedule WHERE id = ?";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return null; // No matching row
                }
                Timestamp saved = rs.getTimestamp("appointment_local");
                return saved == null ? null : saved.toLocalDateTime();
            }
        }
    }

    public int updateOpeningTime(long id, LocalTime newTime)
            throws SQLException {
        String sql =
                "UPDATE legacy_schedule SET opening_time = ? WHERE id = ?";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setTime(1, Time.valueOf(newTime));
            ps.setLong(2, id);
            return ps.executeUpdate();
        }
    }

    public int delete(long id) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(
                     "DELETE FROM legacy_schedule WHERE id = ?")) {
            ps.setLong(1, id);
            return ps.executeUpdate();
        }
    }
}
```

Strengths of this example:

- `?` and `set...` methods pass typed parameter values without manually formatting SQL strings.
- `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection`, returning connections to the pool if `DataSource` uses pooling.
- Conversions to `java.time` happen near the JDBC boundary; the business layer avoids passing mutable `java.sql.*` objects around.

**Limitations of the legacy API:** `Time.valueOf(LocalTime)` is not a path that preserves high-precision fractional seconds. `Timestamp.valueOf(LocalDateTime)` can depend on the default timezone when mapping to the legacy representation. If a business operation writes to multiple tables simultaneously, keep all statements within the same `Connection` and transaction; choosing date-time types does not replace `commit`/`rollback`.

## 4. Converting Safely to `java.time`

Distinguish **local date/time conversions** from **absolute instant conversions**.

### 4.1. Date, Time, and Local Date-Time

```java
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;

LocalDate day = LocalDate.of(2026, 11, 17);
java.sql.Date sqlDay = java.sql.Date.valueOf(day);
LocalDate restoredDay = sqlDay.toLocalDate();

LocalTime opens = LocalTime.of(8, 30, 15);
java.sql.Time sqlClock = java.sql.Time.valueOf(opens);
LocalTime restoredClock = sqlClock.toLocalTime();

LocalDateTime local = LocalDateTime.of(2026, 11, 17, 9, 15);
java.sql.Timestamp sqlLocal = java.sql.Timestamp.valueOf(local);
LocalDateTime restoredLocal = sqlLocal.toLocalDateTime();
```

`LocalDate`, `LocalTime`, and `LocalDateTime` contain no UTC offset or timezone ID. These conversions fit **timezone-less** SQL columns with matching semantics. Still, because the legacy objects have epoch-related representations, test actual behavior when servers or drivers change timezones.

Do not call `java.sql.Date.toInstant()` or `java.sql.Time.toInstant()`:

```java
java.sql.Date onlyDate = java.sql.Date.valueOf("2026-11-17");
java.sql.Time onlyTime = java.sql.Time.valueOf("08:30:00");

// Both calls below throw UnsupportedOperationException:
// onlyDate.toInstant();
// onlyTime.toInstant();
```

A birth date or opening hour does not identify a point on the timeline, so trying to derive an `Instant` from either is semantically invalid.

### 4.2. Same `Timestamp` Class, Two Different Conversions

```java
import java.sql.Timestamp;
import java.time.Instant;
import java.time.LocalDateTime;

// Case where business logic has an absolute instant:
Instant happened = Instant.parse("2026-11-17T02:15:00Z");
Timestamp forInstant = Timestamp.from(happened);
Instant recoveredInstant = forInstant.toInstant();

// Case where business logic has a local date/time:
LocalDateTime planned = LocalDateTime.of(2026, 11, 17, 9, 15);
Timestamp forLocal = Timestamp.valueOf(planned);
LocalDateTime recoveredLocal = forLocal.toLocalDateTime();
```

`Timestamp.from(Instant)`/`toInstant()` preserves point-in-time semantics **within the Java object**. `Timestamp.valueOf(LocalDateTime)`/`toLocalDateTime()` serves local date/time semantics. When writing via JDBC, actual meaning still depends on the SQL column type and driver conversion rules. Do not mix these two pairs to "fix a timezone offset."

If an appointment is at 09:15 at a location, you must first know the location's timezone to derive an instant:

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;

LocalDateTime appointmentLocal = LocalDateTime.of(2026, 11, 17, 9, 15);
ZoneId branchZone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant appointmentInstant =
        appointmentLocal.atZone(branchZone).toInstant();
```

In regions with daylight saving time (DST), a local time may be repeated or nonexistent. `atZone` applies default handling, but scheduling applications should establish an explicit policy for those cases instead of assuming every day has 24 hours.

## 5. Why Can Legacy Code Shift Dates or Hours When Moving Servers?

Consider:

```java
Timestamp value = Timestamp.valueOf("2026-11-17 09:15:00");
ps.setTimestamp(1, value);
```

Java's `Timestamp` has an epoch-based representation, whereas a **timezone-less** SQL `TIMESTAMP` typically stores date and time fields. The driver must translate between the two representations. With the overload that does not take a `Calendar`, the driver may use the JVM's default timezone or related settings. If the JVM switches from `Asia/Ho_Chi_Minh` to UTC, or the DB session timezone changes, the same data can map differently on write and read.

Legacy JDBC provides overloads taking `Calendar` to specify the timezone for conversion:

```java
import java.sql.Timestamp;
import java.util.Calendar;
import java.util.TimeZone;

// Assuming eventInstant is a known Instant:
Calendar utcWrite = Calendar.getInstance(TimeZone.getTimeZone("UTC"));
ps.setTimestamp(1, Timestamp.from(eventInstant), utcWrite);

Calendar utcRead = Calendar.getInstance(TimeZone.getTimeZone("UTC"));
Timestamp restored = rs.getTimestamp("occurred_at", utcRead);
```

This example is appropriate only if the system **intentionally conventions the timezone-less `TIMESTAMP` column to store UTC** for instant-valued events and verifies that the driver uses `Calendar` as expected. Both write and read must be consistent. `Calendar` does not make the SQL column store a `ZoneId`, nor does it turn `Timestamp` into a zoned object.

`setDate(..., Calendar)`, `setTime(..., Calendar)`, `getDate(..., Calendar)`, and `getTime(..., Calendar)` also exist. They are legacy API conversion helpers and **do not mean a timezone-less `DATE` or `TIME` column stores a timezone**. Do not force UTC onto birth dates or opening times simply because UTC fits event logs.

### DBMS Differences to Recognize

| DBMS / column | Key point when maintaining JDBC |
|---|---|
| PostgreSQL `TIMESTAMP WITHOUT TIME ZONE` | Local date/time; stores no timezone name. |
| PostgreSQL `TIMESTAMP WITH TIME ZONE` (`timestamptz`) | Stores an instant; display depends on session timezone, and input zone name is not retained. |
| MySQL `DATETIME` | Typically stores local date/time values. |
| MySQL `TIMESTAMP` | Converts using the session timezone; not identical to timezone-less `TIMESTAMP` across all DBMSs. |
| SQL Server, Oracle, and other drivers | Column types and mappings differ; check documentation for the exact deployed driver version. |

When encountering "works on dev laptop, shifts hours on server," check the column type, how `Timestamp` is constructed, JVM timezone, DB session timezone, and driver config before changing code. Never hardcode adding or subtracting `7 hours`: a location's UTC offset can change over time.

## 6. Fractional-Second Precision and Inheritance Pitfalls

### `Timestamp` Has Separate Nanoseconds

`java.sql.Timestamp` stores fractional seconds down to nanoseconds inside the Java object:

```java
import java.sql.Timestamp;

Timestamp ts = Timestamp.valueOf("2026-11-17 09:15:30.123456789");
System.out.println(ts.getNanos()); // 123456789

ts.setNanos(987654321);
System.out.println(ts.toLocalDateTime().getNano()); // 987654321
```

`getTime()` returns epoch milliseconds (including the millisecond portion from `getNanos()`), so **it alone cannot preserve all nine fractional digits**. Actual stored precision also depends on the SQL column definition, such as `TIMESTAMP(3)` or `TIMESTAMP(6)`, and the DBMS's rounding/truncation behavior. A Java value carrying nanoseconds does not mean SQL will preserve them.

### `Timestamp.equals` and Mutable Objects

```java
Timestamp first = Timestamp.valueOf("2026-11-17 09:15:30.123");
Timestamp second = Timestamp.valueOf("2026-11-17 09:15:30.123");
System.out.println(first.equals(second)); // true

second.setNanos(124000000);
System.out.println(first.equals(second)); // false
```

`Timestamp` extends `java.util.Date` but defines its own `equals` rule; comparing a `Timestamp` against a `java.util.Date` can be **asymmetric**. `java.sql.Date`, `Time`, and `Timestamp` are all mutable legacy types. Do not use these mutable objects as `Map` keys or `Set` elements if they might be modified afterward. For unambiguous comparisons, convert to `Instant` (point in time) or `LocalDateTime` (local time) according to semantics.

### `TIME` and Duration Are Not the Same

`TIME '01:30:00'` is **01:30 on the clock**, not **a 90-minute duration**. For duration logic, use `Duration` in Java and choose a suitable storage format such as seconds or minutes; do not store durations in a `TIME` column merely because they look alike.

## 7. `NULL` Data and Range Queries

JDBC returns `null` if a `DATE`, `TIME`, or `TIMESTAMP` column is SQL `NULL`:

```java
java.sql.Date dbBirthday = rs.getDate("birthday");
LocalDate birthday =
        dbBirthday == null ? null : dbBirthday.toLocalDate();

java.sql.Timestamp dbEvent = rs.getTimestamp("processed_at");
Instant processedAt =
        dbEvent == null ? null : dbEvent.toInstant();
```

In the second example, the `processed_at` column must be explicitly defined by the system as an **absolute instant** with proper conversion rules; calling `toInstant()` alone does not prove the data was stored properly. To write `NULL`, use:

```java
import java.sql.Types;

ps.setNull(1, Types.DATE);
ps.setNull(2, Types.TIME);
ps.setNull(3, Types.TIMESTAMP);
```

Do not substitute `NULL` with `1970-01-01`, `00:00:00`, or another sentinel value unless business rules explicitly define it. Sentinel values blur the line between real data and missing data.

When filtering a single day on a timezone-less `TIMESTAMP` column, use a **half-open interval** `[start of day, start of next day)` to avoid guessing "end of day" at 3, 6, or 9 fractional digits:

```java
LocalDate queryDay = LocalDate.of(2026, 11, 17);
LocalDateTime start = queryDay.atStartOfDay();
LocalDateTime end = queryDay.plusDays(1).atStartOfDay();

String sql = "SELECT id FROM legacy_schedule "
        + "WHERE appointment_local >= ? AND appointment_local < ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setTimestamp(1, Timestamp.valueOf(start));
    ps.setTimestamp(2, Timestamp.valueOf(end));
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }
    }
}
```

This query operates on **local date/time**. If the data stores an absolute instant and must be reported by day in a specific timezone, convert both day boundaries in that timezone into the corresponding instants before querying; do not assume a day has 24 hours in regions observing DST.

## 8. Incrementally Upgrading Legacy Code to JDBC 4.2

You do not have to rewrite the entire application at once. A practical roadmap:

1. **Audit column meanings**: calendar date, clock time, local date-time, or instant; confirm timezone and precision according to the existing schema and conventions.
2. **Migrate domain/DTOs to `java.time`**: keep `LocalDate`, `LocalTime`, `LocalDateTime`, and `Instant` as immutable types; isolate `java.sql.*` conversions inside legacy DAOs.
3. **Migrate query by query** from `setDate`, `setTime`, `setTimestamp` to `setObject`, and from legacy getters to `getObject(column, Class<T>)` if the driver supports JDBC 4.2.
4. **Test existing data**: do not alter timezone interpretation for millions of existing rows merely by changing Java types; column type or UTC convention migrations must be planned separately.
5. **Verify INSERT → SELECT** on the deployed DBMS/driver, especially under differing JVM timezones and with fractional seconds.

| Column | Legacy approach | Modern approach when driver supports it |
|---|---|---|
| Write `DATE` | `ps.setDate(1, Date.valueOf(day))` | `ps.setObject(1, day)` |
| Read `DATE` | `rs.getDate("day").toLocalDate()` (after null check) | `rs.getObject("day", LocalDate.class)` |
| Write `TIME` | `ps.setTime(1, Time.valueOf(clock))` | `ps.setObject(1, clock)` |
| Read `TIME` | `rs.getTime("clock").toLocalTime()` (after null check) | `rs.getObject("clock", LocalTime.class)` |
| Write timezone-less `TIMESTAMP` | `ps.setTimestamp(1, Timestamp.valueOf(local))` | `ps.setObject(1, local)` |
| Read `TIMESTAMP` | `rs.getTimestamp("local").toLocalDateTime()` (after null check) | `rs.getObject("local", LocalDateTime.class)` |

Direct `java.time` example:

```java
// JDBC 4.2+ when supported by the driver:
LocalDate day = LocalDate.of(2026, 11, 17);
LocalTime clock = LocalTime.of(8, 30);
LocalDateTime local = LocalDateTime.of(2026, 11, 17, 9, 15);

ps.setObject(1, day);
ps.setObject(2, clock);
ps.setObject(3, local);

LocalDate dayBack = rs.getObject("service_day", LocalDate.class);
LocalTime clockBack = rs.getObject("opening_time", LocalTime.class);
LocalDateTime localBack =
        rs.getObject("appointment_local", LocalDateTime.class);
```

These lines illustrate binding and reading on a `PreparedStatement`/`ResultSet` already created in context. If a column must store an **instant**, many JDBC 4.2 drivers can map `TIMESTAMP WITH TIME ZONE` with `OffsetDateTime`:

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

OffsetDateTime outgoing = Instant.now().atOffset(ZoneOffset.UTC);
ps.setObject(1, outgoing);

OffsetDateTime incoming =
        rs.getObject("occurred_at", OffsetDateTime.class);
Instant actual = incoming == null ? null : incoming.toInstant();
```

Do not assume `TIMESTAMP WITH TIME ZONE` retains the input *timezone name* or offset; if the system needs to know which timezone an appointment was booked in, store the `ZoneId` (a string such as `Asia/Ho_Chi_Minh`) separately.

## 9. Maintenance Scenario: Appointment Shifts Hours After Moving Servers

Suppose a system stores `2026-11-17 09:15:00` in a timezone-less `TIMESTAMP` column, yet legacy code does:

```java
Timestamp dbValue = rs.getTimestamp("appointment_local");
Instant converted = dbValue.toInstant();
```

On one JVM using `Asia/Ho_Chi_Minh` and another JVM using UTC, interpreting SQL date-time fields through `Timestamp` can produce two different `Instant` values. If the application then converts `Instant` to the user's timezone for display, the appointment shifts.

The fix depends on semantics:

- **"09:15 at the branch"**: keep `LocalDateTime`; store the branch timezone ID if `Instant` must be computed for sending notifications.
- **"When did the transaction occur?"**: use `Instant`; establish the column type, UTC convention or offset-capable SQL type usage, and verify the driver.
- **"Birth date / effective date?"**: use `LocalDate`; do not force it into `Timestamp` or convert through `Instant`.

No fixed timezone addition/subtraction formula works for all three.

## 10. Maintenance Checklist and Practice Exercise

| Question to answer | Why it matters |
|---|---|
| Is the actual column `DATE`, `TIME`, `TIMESTAMP`, `DATETIME`, or a zoned type? | Similar names can carry different semantics. |
| Does the column hold an instant or local time? | Determines whether to call `toInstant()` or `toLocalDateTime()`. |
| Are `Calendar` overloads used? | Conversion timezone can be environment-dependent. |
| Can getters return `null`? | Prevents `NullPointerException` and invalid business sentinels. |
| How many fractional-second digits does the column store? | Prevents losing micro/nanoseconds and false comparison failures. |
| Is `Timestamp` compared against `java.util.Date`? | `equals` between the two classes has inheritance quirks. |
| Was it tested on the exact driver, DB version, and deployment config? | Identical APIs do not guarantee identical mapping behavior. |

Hands-on practice on a test database:

1. Create a table with `birthday DATE`, `opening_time TIME`, and `created_at TIMESTAMP` columns. Write a DAO reading and writing with `setDate/getDate`, `setTime/getTime`, and `setTimestamp/getTimestamp`.
2. Convert the read results to `LocalDate`, `LocalTime`, and `LocalDateTime`, check for `null`, and compare as Java types rather than strings.
3. Write `Timestamp.valueOf("2026-11-17 09:15:30.123456789")`, read it back, and compare `getNanos()`; explain if the DBMS keeps only milliseconds or microseconds.
4. For a column representing instants under a UTC convention, test the `Calendar` UTC overload on both write and read. Run with the JVM in two different timezones to verify the convention.
5. If your driver supports JDBC 4.2, replace each getter/setter pair with `getObject(..., Class<T>)`/`setObject(...)` and verify equivalent results.

**Remember:** `java.sql.Date`, `Time`, and `Timestamp` are JDBC compatibility tools, not ideal domain date-time models. Identify data semantics first, keep conversions in the data access layer, bind parameters with `PreparedStatement`, and prefer immutable `java.time` types whenever possible. Doing so keeps legacy code stable across driver, schema, and Java application upgrades.
