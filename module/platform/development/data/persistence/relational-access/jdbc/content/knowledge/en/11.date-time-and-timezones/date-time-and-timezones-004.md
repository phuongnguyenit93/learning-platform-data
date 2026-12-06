# Using OffsetTime and OffsetDateTime When Supported by the Driver

In Java applications accessing relational databases via **JDBC**, date-time data can represent **the instant an event occurred**, **a time of day**, or **an appointment in a geographical timezone**. Choosing the wrong data type can lose offset information, shift hours on read-back, or cause bugs when moving between development environments and servers.

This lesson belongs to the **Date, Time, and Timezones** chapter of JDBC and focuses on two `java.time` types:

- `OffsetDateTime`: date, time, and **offset from UTC** (for example `2026-11-17T10:00:00+07:00`).
- `OffsetTime`: time of day and **offset from UTC**, **without a date** (for example `17:30:00+07:00`).

Since **JDBC 4.2**, the API supports working with `java.time` via `PreparedStatement.setObject(...)` and `ResultSet.getObject(..., Class<T>)`. The two corresponding SQL types are `TIMESTAMP WITH TIME ZONE` and `TIME WITH TIME ZONE`. However, **the driver and database management system (DBMS) must genuinely support** both the SQL types and the Java conversions; a newer JDBC specification version does not magically give a DBMS missing data types.

## 1. Choosing the Right Time Model

| Meaning to store | Appropriate Java type | Suggested SQL type if supported |
| --- | --- | --- |
| Date and time with offset, representing an actual instant | `OffsetDateTime` | `TIMESTAMP WITH TIME ZONE` |
| Time of day with fixed offset, date not yet specified | `OffsetTime` | `TIME WITH TIME ZONE` |
| Local date and time without offset or zone | `LocalDateTime` | `TIMESTAMP` or `TIMESTAMP WITHOUT TIME ZONE` |
| Local time without offset | `LocalTime` | `TIME` or `TIME WITHOUT TIME ZONE` |
| An absolute instant for comparison, sorting, duration calculation | `Instant` | Requires system storage/mapping convention; no universal `Instant` → SQL mapping guaranteed across all drivers |
| Schedule following geographical rules, e.g., 09:00 daily in Berlin | `LocalTime` combined with `ZoneId` (and concrete date when computing instants) | Usually stores local time and timezone ID in two columns |

**An offset is not synonymous with a geographical timezone.** `+07:00` is a fixed offset from UTC; `Asia/Ho_Chi_Minh` is a `ZoneId` carrying regional time rules. `Europe/Berlin` can correspond to `+01:00` or `+02:00` depending on the time of year. Thus, `OffsetDateTime` tells you an instant and the recorded offset, but **does not itself contain seasonal transition rules**; `OffsetTime` lacks even the date.

### Two Representations of the Same Instant

```java
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

OffsetDateTime inPlusSeven =
        OffsetDateTime.parse("2026-11-17T10:00:00+07:00");
OffsetDateTime inMinusFive =
        inPlusSeven.withOffsetSameInstant(ZoneOffset.ofHours(-5));

System.out.println(inPlusSeven);          // 2026-11-17T10:00+07:00
System.out.println(inMinusFive);          // 2026-11-16T22:00-05:00
System.out.println(inPlusSeven.isEqual(inMinusFive)); // true
System.out.println(inPlusSeven.equals(inMinusFive));  // false
System.out.println(inPlusSeven.toInstant());          // 2026-11-17T03:00:00Z
```

`isEqual` compares the **actual instant**, whereas `equals` compares both the date-time fields and the offset representation. When checking data retrieved from a database, if the requirement is **unchanged instant**, compare `toInstant()`; if the requirement is **preserving the originally entered offset**, verify the offset separately and check whether the DBMS retains it.

### OffsetTime Does Not Form a Complete Instant

```java
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.OffsetTime;

OffsetTime cutoff = OffsetTime.parse("17:30:00+07:00");

// Only when combined with a date does the value identify an instant.
OffsetDateTime onDate = cutoff.atDate(LocalDate.of(2026, 11, 17));
System.out.println(onDate.toInstant()); // 2026-11-17T10:30:00Z
```

You cannot call `toInstant()` directly on `OffsetTime` because it has no date. For a recurring schedule like "09:00 daily in Berlin time," storing only `09:00+01:00` will be wrong during the period when Berlin uses `+02:00`; store `LocalTime` and `Europe/Berlin`, then compute the offset for the **actual date**.

## 2. The Two SQL Types and Support Limitations

JDBC 4.2 defines the following data type codes:

| Java | Standard SQL | JDBC Constant |
| --- | --- | --- |
| `OffsetTime` | `TIME WITH TIME ZONE` | `java.sql.Types.TIME_WITH_TIMEZONE`; `JDBCType.TIME_WITH_TIMEZONE` |
| `OffsetDateTime` | `TIMESTAMP WITH TIME ZONE` | `java.sql.Types.TIMESTAMP_WITH_TIMEZONE`; `JDBCType.TIMESTAMP_WITH_TIMEZONE` |

Not every database implements these two SQL types. Furthermore, storage and retrieval behavior can vary:

- A DBMS may **normalize timestamps to another offset** (often UTC) while keeping the actual instant unchanged; reading back as `OffsetDateTime` may yield a different offset than originally written.
- Fractional-second precision depends on the column type and DBMS—for instance, storing microseconds while the Java object has nanoseconds.
- Handling of `TIME WITH TIME ZONE`, especially time comparison semantics without a date, can be DBMS-dependent; do not assume every driver supports `OffsetTime`.
- Some DBMSs use distinct SQL type names or syntax. A column named `TIMESTAMP` does not imply it has the same semantics as `TIMESTAMP WITH TIME ZONE`.

For example, PostgreSQL uses `timestamptz` for `TIMESTAMP WITH TIME ZONE` and normalizes values to an instant without keeping the input offset as a separate attribute. Other DBMSs may have different semantics. Therefore, verify the specific **DBMS + driver + column type** combination rather than inferring from JDBC method names alone.

An illustrative schema using standard SQL syntax is:

```sql
CREATE TABLE schedule_samples (
    id BIGINT PRIMARY KEY,
    planned_at TIMESTAMP WITH TIME ZONE NOT NULL,
    daily_cutoff TIME WITH TIME ZONE NOT NULL
);
```

**Prerequisite:** The DBMS in use must accept both types above. On a database that does not support `TIME WITH TIME ZONE`, you cannot use this exact schema merely by upgrading the driver; you must adapt the column design to fit business needs.

## 3. Writing Data with PreparedStatement.setObject

With JDBC 4.2 and a driver supporting type mapping, you can pass `OffsetDateTime` and `OffsetTime` directly as SQL parameters without converting them to manually formatted strings:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.time.OffsetTime;
import java.util.Objects;
import javax.sql.DataSource;

public final class ScheduleRepository {
    private final DataSource dataSource;

    public ScheduleRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void insert(long id, OffsetDateTime plannedAt, OffsetTime cutoff)
            throws SQLException {
        Objects.requireNonNull(plannedAt, "plannedAt");
        Objects.requireNonNull(cutoff, "cutoff");

        String sql = "INSERT INTO schedule_samples "
                + "(id, planned_at, daily_cutoff) VALUES (?, ?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            statement.setObject(2, plannedAt);
            statement.setObject(3, cutoff);
            statement.executeUpdate();
        }
    }
}
```

Calling `setObject` with `java.time` objects lets the driver map them to the appropriate SQL type. This uses **parameterized SQL**, avoiding string concatenation of temporal values into SQL, reducing syntax/escaping errors, and preventing SQL injection from concatenated input. `try-with-resources` ensures `PreparedStatement` and `Connection` are closed; with a connection pool, calling `close()` on the connection typically returns it to the pool.

With some drivers, you can explicitly pass the target SQL type:

```java
import java.sql.JDBCType;

statement.setObject(2, plannedAt, JDBCType.TIMESTAMP_WITH_TIMEZONE);
statement.setObject(3, cutoff, JDBCType.TIME_WITH_TIMEZONE);
```

This is a **drop-in replacement** for the corresponding `setObject` calls inside the `insert` method, not a standalone program. The `SQLType` overload was introduced in JDBC 4.2, yet drivers may not fully support it; **specifying a target type does not solve a DBMS lacking that SQL type**.

Do not automatically switch to `setTimestamp(...)` or `setTime(...)` as a "quick fix," because `java.sql.Timestamp` and `java.sql.Time` do not carry the original offset like `OffsetDateTime` and `OffsetTime` do. Conversions involving JVM timezone, DB session, or `Calendar` must follow explicit conventions when using legacy APIs.

## 4. Reading Data with ResultSet.getObject

Use the `Class<T>` overload to request results in the desired Java type:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.time.OffsetTime;
import javax.sql.DataSource;

public final class ScheduleReader {
    public static void printOne(DataSource dataSource, long id)
            throws SQLException {
        String sql = "SELECT planned_at, daily_cutoff "
                + "FROM schedule_samples WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    throw new SQLException("Schedule not found for id = " + id);
                }

                OffsetDateTime planned =
                        result.getObject("planned_at", OffsetDateTime.class);
                OffsetTime cutoff =
                        result.getObject("daily_cutoff", OffsetTime.class);

                System.out.println("UTC instant: " + planned.toInstant());
                System.out.println("Cutoff time: " + cutoff);
            }
        }
    }
}
```

If columns can be `NULL`, `getObject("...", OffsetDateTime.class)` or `getObject("...", OffsetTime.class)` can return `null`; check before calling `toInstant()` or processing further. The illustrative schema uses `NOT NULL`, so the example above omits this branch.

Do not rely on `ResultSet.getString(...)` and parsing the string with a guessed format: database date-time text formats vary by DBMS, session, and driver. When typed `getObject` is not supported, choose a compatibility approach verified for the system in use.

## 5. Verifying Driver Support Before Deployment

You need to verify **three independent layers**:

1. **Column type:** the DBMS accepts `TIME WITH TIME ZONE` and/or `TIMESTAMP WITH TIME ZONE` per the deployed schema.
2. **Writing:** the driver converts `OffsetTime`/`OffsetDateTime` values from `PreparedStatement.setObject` into the correct column type.
3. **Reading:** the driver supports `ResultSet.getObject(column, OffsetTime.class)`/`OffsetDateTime.class` without distorting the semantics you need to preserve.

You can inspect the type metadata advertised by the driver:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.Types;
import javax.sql.DataSource;

try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData meta = connection.getMetaData();
    try (ResultSet types = meta.getTypeInfo()) {
        while (types.next()) {
            int sqlType = types.getInt("DATA_TYPE");
            if (sqlType == Types.TIME_WITH_TIMEZONE
                    || sqlType == Types.TIMESTAMP_WITH_TIMEZONE) {
                System.out.printf("%s: SQL type %d%n",
                        types.getString("TYPE_NAME"), sqlType);
            }
        }
    }
}
```

**Note:** `DatabaseMetaData.getTypeInfo()` results are only an **indication** of types advertised by the driver; they do not prove that `setObject`/`getObject` supports every Java class or preserves offsets as desired. A definitive conclusion requires **testing write → read** on the exact driver and DBMS versions your project will deploy.

### Meaningful Round-Trip Testing

Suppose a record was written using the example in section 3. Inside the `ResultSet` reading block after `result.next()` returns `true`, you can verify:

```java
import java.time.OffsetDateTime;

OffsetDateTime input =
        OffsetDateTime.parse("2026-11-17T10:00:00+07:00");
OffsetDateTime output =
        result.getObject("planned_at", OffsetDateTime.class);

// Often the most important invariant for event timestamps:
if (!input.toInstant().equals(output.toInstant())) {
    throw new IllegalStateException("Stored instant was altered");
}

// Require this check only if business rules must retain the input offset:
boolean originalOffsetPreserved =
        input.getOffset().equals(output.getOffset());
```

This is a **snippet placed inside the result-reading block**, where `result` is a `ResultSet` positioned on a data row. When testing, use values with precision matching the column type; also test fractional seconds if the application requires nanoseconds or microseconds.

At a minimum, test the following cases:

| Test data | Purpose |
| --- | --- |
| `2026-11-17T10:00:00+07:00` | Basic write/read path. |
| `2026-11-16T22:00:00-05:00` | Same instant as the row above but different offset; detects offset normalization. |
| `2026-11-17T00:15:00+14:00` | Date changes when converted to UTC. |
| `2026-11-17T10:00:00.123456+07:00` | Verifies fractional-second precision. |
| `17:30:00+07:00` in a `TIME WITH TIME ZONE` column | Verifies the driver reads/writes `OffsetTime` and preserves time/offset meaning. |

Cases representing the same instant with different offsets should be written as **two separate rows** or tested independently against one column; you should not require the DBMS to return both original offsets verbatim unless supported. In particular, for `TIME WITH TIME ZONE`, do not compare two values to infer **absolute instant** ordering without a date.

## 6. When to Use OffsetDateTime, When to Avoid OffsetTime?

### Use OffsetDateTime for Definite Instants

Suitable when an API supplies a timestamp with an offset, such as "transaction received at `2026-11-17T10:00:00+07:00`." After storing it in `TIMESTAMP WITH TIME ZONE`, usually use `toInstant()` for instant comparisons and duration calculations; rely on the stored offset only if your DBMS specification guarantees it is preserved.

When displaying to users in a geographical region, convert the instant to a `ZoneId` at the presentation step:

```java
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

OffsetDateTime stored =
        OffsetDateTime.parse("2026-11-17T10:00:00+07:00");
ZonedDateTime berlin =
        stored.atZoneSameInstant(ZoneId.of("Europe/Berlin"));

System.out.println(berlin); // 2026-11-17T04:00+01:00[Europe/Berlin]
```

`atZoneSameInstant` preserves the instant; Java applies Berlin's timezone rules on the given date. Avoid taking a fixed `+01:00` offset and applying it year-round if the business rule follows Berlin local time.

### Use OffsetTime Only When You Truly Need Time of Day with a Fixed Offset

`OffsetTime` is useful for schedules tied to a fixed UTC offset, such as "processing window in `+07:00`." It is **unsuitable for representing occurred instants** because it lacks a date, and generally **unsuitable for geographical timezone schedules that observe seasonal clock changes**.

For a recurring schedule "09:00 Berlin time on every business day," a safer model is:

```java
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

LocalTime localTime = LocalTime.of(9, 0);
ZoneId zone = ZoneId.of("Europe/Berlin");

ZonedDateTime summer = localTime.atDate(LocalDate.of(2026, 7, 1))
        .atZone(zone); // 2026-07-01T09:00+02:00[Europe/Berlin]
ZonedDateTime winter = localTime.atDate(LocalDate.of(2026, 12, 1))
        .atZone(zone); // 2026-12-01T09:00+01:00[Europe/Berlin]
```

Store `LocalTime` (for example in a `TIME` column) and `ZoneId.getId()` (for example in a `VARCHAR` column). When scheduling on a concrete date, apply zone rules to build `ZonedDateTime`; during seasonal transitions, you must also have a policy for repeated or nonexistent local times.

## 7. If the Driver or DBMS Does Not Support Them

Do not default to `TIMESTAMP WITHOUT TIME ZONE` for directly storing `OffsetDateTime`, because that column **carries no offset information** and driver conversions can depend on configuration. Alternatives must stem from the **business data you genuinely need to preserve**:

| Requirement | Storage approach to consider | What must be specified |
| --- | --- | --- |
| Need only absolute instants | Store Unix seconds (and nanoseconds if needed) in numeric columns; or store UTC timestamps under an explicit app/DB contract. | Precision, numeric bounds, UTC convention, read/write logic, and test scope. |
| Need both instant and user-submitted offset | Store the absolute instant **alongside a separate offset column** (e.g., total offset seconds). | Reconstructing the representation; do not confuse offsets with geographical zones. |
| Need time of day and fixed offset | Store `LocalTime` + separate offset seconds. | Do not treat it as an instant without a date. |
| Need local schedule following regional rules | Store local date/time alongside a `ZoneId` such as `Asia/Ho_Chi_Minh` or `Europe/Berlin`. | Policy when DST causes nonexistent or repeated times. |

Example reconstructing `OffsetTime` from `TIME` and `INTEGER` columns when the driver supports `LocalTime`:

```java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalTime;
import java.time.OffsetTime;
import java.time.ZoneOffset;

// Inside a block processing a ResultSet row:
LocalTime local = rs.getObject("local_time", LocalTime.class);
int offsetSeconds = rs.getInt("offset_seconds");
if (rs.wasNull()) {
    throw new SQLException("Missing offset_seconds");
}
OffsetTime cutoff = OffsetTime.of(
        local, ZoneOffset.ofTotalSeconds(offsetSeconds));
```

This snippet assumes `rs` is a `ResultSet` positioned on a row and `local_time` is not `NULL`. When writing, you can bind `cutoff.toLocalTime()` and `cutoff.getOffset().getTotalSeconds()` to two `PreparedStatement` parameters. This is an intentional alternative schema design, **not how JDBC automatically maps a `TIME WITH TIME ZONE` column**.

## 8. Common Errors and How to Diagnose Them

| Symptom | Cause to investigate | Resolution |
| --- | --- | --- |
| DBMS reports syntax error creating `TIME WITH TIME ZONE` | DBMS does not support the SQL type or uses different syntax. | Check DBMS docs and adjust schema to actual capabilities. |
| `SQLException` or `SQLFeatureNotSupportedException` on `setObject`/`getObject` | Driver or Java class/SQL type combination is unsupported. | Check driver/version, column type, and run round-trip tests; use an intentional alternative mapping if needed. |
| Reading `OffsetDateTime` back returns `Z`/`+00:00` | DBMS/driver normalizes offsets. | Compare `toInstant()`; store the original offset separately if business rules need it. |
| Times differ between developer machine and server | Conversion path relies on JVM/session default zone or uses offset-less APIs. | Prefer typed `java.time`; establish a clear timezone contract and test across configurations. |
| Loss of fractional-second digits | SQL type precision is lower than the Java value. | Choose appropriate precision, define rounding/truncation rules, and test. |
| "09:00 Berlin" schedule shifts by one hour after seasonal change | Stored only a fixed offset without `ZoneId`. | Store `LocalTime + ZoneId` and resolve per concrete date. |
| Assuming changing `OffsetDateTime` to another offset changes the instant | Confused local representation with the instant. | Use `withOffsetSameInstant` or `atZoneSameInstant` when keeping the same instant. |

When debugging, record the **actual column type, driver version, input Java type, `toInstant()` value, and returned offset**. Do not compare only formatted display strings: two different strings can still represent the same instant.

## 9. Self-Check Exercise

You are implementing a scheduling API and encounter three scenarios:

1. A one-off meeting takes place at `2026-11-17T10:00:00+07:00`. The DBMS supports `TIMESTAMP WITH TIME ZONE`, yet reading it back yields `2026-11-17T03:00:00Z`. Is the data corrupted? Which method should be used to check?
2. The system must run a job at "09:00 AM every day in Berlin." Should you store `OffsetTime.parse("09:00:00+01:00")` and reuse it all year? What information should be stored?
3. The driver throws `SQLFeatureNotSupportedException` when calling `getObject("daily_cutoff", OffsetTime.class)`. Does having a column named `TIME WITH TIME ZONE` suffice to conclude the program must work? How will you verify and choose an alternative?

**Suggested answers:** (1) The two values differ only in offset representation, while representing the same instant; use `toInstant()` to verify. (2) No: Berlin's offset changes seasonally; store `LocalTime` along with `ZoneId("Europe/Berlin")`, and resolve concrete dates and DST policies when scheduling. (3) No: DBMS support and driver support are two separate conditions; check versions, run write/read tests, or adopt an alternative schema storing local time + offset if business requirements allow.

**Key takeaway:** `OffsetDateTime` pairs well with `TIMESTAMP WITH TIME ZONE` when supported by the driver and when the application cares about absolute instants; `OffsetTime` only makes sense when you need time of day with an offset and the DBMS/driver supports `TIME WITH TIME ZONE`. Neither **replaces `ZoneId`** for schedules governed by geographical timezone rules. Always verify round-trip behavior on your target deployment environment and clarify whether you need to preserve **instants, offsets, or local times** before choosing a storage type.
