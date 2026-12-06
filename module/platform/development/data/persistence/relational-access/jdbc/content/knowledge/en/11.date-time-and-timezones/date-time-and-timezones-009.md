# Checking Fractional-Second Precision and Rounding Data Loss

> **Chapter:** Date, Time, and Timezones  
> **Context:** Java applications using **JDBC** to write and read timestamps from a relational database via `DataSource`, `PreparedStatement`, and `ResultSet`.

An event is created at `2026-06-01 12:34:56.123456789`, yet after saving and reading back it becomes `2026-06-01 12:34:56.123`. Did JDBC lose data? Why does the value sometimes increase to `.124`, or even roll over into the next second? The answer depends on the column type's **fractional-second precision**, **rounding or truncation** rules, and how the JDBC driver converts data.

This lesson guides you through detecting discrepancies via a **round-trip** test: construct a value in Java → bind parameter → write to database → read via `ResultSet` → compare strictly against the input value. The primary hands-on examples use **MySQL 8.0+** with `DATETIME(3)` and `DATETIME(6)`. Type names, precision ranges, and rounding behavior in other DBMSs must be verified separately.

## 1. Understanding Fractional-Second Precision

The fractional-second component consists of the digits after the decimal point of the seconds field. For example:

```text
2026-06-01 12:34:56.123456789
                    └─────────┘ 9 fractional-second digits
                     123 456 789
                      ms  µs  ns
```

Here `ms` is milliseconds (10⁻³ seconds), `µs` is microseconds (10⁻⁶ seconds), and `ns` is nanoseconds (10⁻⁹ seconds). For SQL types supporting a `(p)` parameter, `p` typically indicates the **maximum number of fractional-second digits** stored by the column; you must read the specific DBMS documentation to know its limits and how excess digits are handled.

| Precision | Resolution step | Example of the same second | Notes |
|---|---:|---|---|
| `p = 0` | 1 second | `12:34:56` | No fractional seconds stored. |
| `p = 3` | 1 ms | `12:34:56.123` | Commonly used for logs or business operations not needing sub-millisecond resolution. |
| `p = 6` | 1 µs | `12:34:56.123456` | Maximum level for many date-time types in MySQL/PostgreSQL. |
| `p = 9` | 1 ns | `12:34:56.123456789` | Representable by Java `LocalDateTime`/`Instant`; not all DBMSs store all digits. |

Do not confuse **declared fractional-second precision** with **actual clock resolution**. A `LocalDateTime` can hold nine nanosecond digits, yet `Clock.systemUTC()` or the OS clock does not guarantee events are measured down to single nanoseconds. Likewise, a driver returning `Timestamp.getNanos()` does not prove the database stored all nine digits.

### Truncation and Rounding Are Two Different Transformations

Suppose you store into a column with only **three fractional-second digits**:

| Source value | Truncated to ms | Rounded to ms (common rule) |
|---|---|---|
| `12:34:56.123499` | `12:34:56.123` | `12:34:56.123` |
| `12:34:56.123500` | `12:34:56.123` | `12:34:56.124` |
| `12:34:56.999500` | `12:34:56.999` | `12:34:57.000` |

- **Truncate:** drops digits beyond the target precision without carrying into the retained digit.
- **Round:** selects the nearest representable value; exact midpoints follow the DBMS's rounding rule. Rounding can carry over into the next second, minute, or day.
- **Irreversible data loss:** once `.123` or `.124` is stored, you cannot reliably recover whether the source was `.123499`, `.123500`, or another value. Reading it back as nine digits with trailing zeros does not restore lost digits.

Evaluating discrepancies must consider both **value and semantics**: rounding can produce a stored timestamp later than actual occurrence, while truncation can cause distinct events to collapse onto the same stored timestamp.

## 2. Layers That Can Alter Fractional Seconds

A typical path looks like this:

```mermaid
flowchart LR
    A[Java: LocalDateTime / Instant] --> B[PreparedStatement]
    B --> C[JDBC Driver]
    C --> D[SQL Column: precision p]
    D --> E[JDBC Driver]
    E --> F[ResultSet: read value]
    F --> G{Compare with input}
```

| Layer | What to check | Common mistake |
|---|---|---|
| Java data source | `getNano()`, API/clock-generated values, conversions prior to binding | Assuming `LocalDateTime` always carries physical 1 ns accuracy. |
| JDBC API | `setObject(...)`, `setTimestamp(...)`, driver version, SQL type parameter | Assuming JDBC guarantees keeping nine digits when the column supports only six. |
| SQL column | Column type, `(p)` parameter, rounding/truncation mode | Overlooking that default `DATETIME` stores no fractional seconds in some DBMSs. |
| Querying and reading | `getObject(..., LocalDateTime.class)`, `getTimestamp()`, formatting calls | Comparing formatted strings instead of actual temporal values. |
| Timezone conversion | Zoned vs. timezone-less types, connection and SQL session config | Confusing multi-hour shifts with microsecond discrepancies. |

**Separate the two classes of bugs:** *fractional-second* discrepancies lose or adjust digits after the decimal point; *timezone* discrepancies map an instant to a different local time or store the wrong instant. Both can appear in the same round-trip, yet their causes and diagnostics differ.

## 3. SQL Experiment: `DATETIME(3)` vs. `DATETIME(6)`

MySQL supports `DATETIME(fsp)`, `TIMESTAMP(fsp)`, and `TIME(fsp)` with `fsp` from **0 to 6**. In MySQL 8.0, when a value has more fractional digits than the target column, the typical behavior is **rounding**; the `TIME_TRUNCATE_FRACTIONAL` SQL mode requests **truncation** instead of rounding. Therefore, always record the `sql_mode` of the **exact connection used for testing**, rather than assuming whatever default a guide mentions.

### 3.1. Check the Environment

```sql
SELECT VERSION() AS mysql_version,
       @@SESSION.sql_mode AS session_sql_mode,
       @@SESSION.time_zone AS session_time_zone;
```

The examples below assume **`TIME_TRUNCATE_FRACTIONAL` is not in `@@SESSION.sql_mode`**, meaning microsecond-to-millisecond conversion uses the default rounding rule. If this mode is enabled, keep your settings intact and compare against the *Truncated* column in section 1's table, or run the experiment in an appropriately configured test session. Do not alter a running application environment's settings just to match example output.

### 3.2. Create the Test Table and Write Boundary Values

```sql
CREATE TABLE fractional_second_probe (
    id BIGINT PRIMARY KEY,
    occurred_ms DATETIME(3) NOT NULL,
    occurred_us DATETIME(6) NOT NULL
);

-- Run once on an empty test table.
INSERT INTO fractional_second_probe (id, occurred_ms, occurred_us) VALUES
    (1, '2026-06-01 12:34:56.123499', '2026-06-01 12:34:56.123499'),
    (2, '2026-06-01 12:34:56.123500', '2026-06-01 12:34:56.123500'),
    (3, '2026-06-01 12:34:56.999500', '2026-06-01 12:34:56.999500');
```

`DATETIME(6)` preserves all six input digits because each sample has six digits. `DATETIME(3)` keeps three digits after rounding. The third value is chosen to catch **rollover into the next second**, a case that easily breaks string comparisons and range query boundaries.

### 3.3. Read Results with Fixed Digit Count

```sql
SELECT id,
       DATE_FORMAT(occurred_ms, '%Y-%m-%d %H:%i:%s.%f') AS ms_text,
       DATE_FORMAT(occurred_us, '%Y-%m-%d %H:%i:%s.%f') AS us_text
FROM fractional_second_probe
ORDER BY id;
```

When SQL mode uses rounding, the expected result is:

| `id` | `ms_text` (`DATETIME(3)`) | `us_text` (`DATETIME(6)`) |
|---:|---|---|
| 1 | `2026-06-01 12:34:56.123000` | `2026-06-01 12:34:56.123499` |
| 2 | `2026-06-01 12:34:56.124000` | `2026-06-01 12:34:56.123500` |
| 3 | `2026-06-01 12:34:57.000000` | `2026-06-01 12:34:56.999500` |

`DATE_FORMAT(..., '%f')` outputs six fractional-second digits in MySQL. The trailing `000` in `ms_text` is purely **display padding**; it does not mean `DATETIME(3)` stored six digits.

If `id = 2` yields `.123000` instead of `.124000`, or `id = 3` yields `.999000` instead of rolling over to the next second, inspect the SQL mode before blaming the query or driver. Running direct `INSERT` statements as above involves no JDBC driver conversion, so this experiment isolates the behavior of the database itself.

## 4. Round-Trip Verification via JDBC 4.2+

JDBC 4.2 supports `java.time` types. For timezone-less MySQL `DATETIME` columns, `LocalDateTime` is the clean choice to **isolate fractional-second precision testing**. The example uses `setObject()` and `getObject(..., LocalDateTime.class)`; actual mapping capability must be confirmed with your deployed JDBC driver version.

Assume `DataSource dataSource` points to MySQL 8.0+ and `fractional_second_probe` is **empty**. The Java code below builds three samples, sends each value to both columns, and verifies every row:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDateTime;
import java.time.temporal.ChronoUnit;
import java.util.LinkedHashMap;
import java.util.Map;
import javax.sql.DataSource;

public final class FractionalSecondRoundTrip {
    private FractionalSecondRoundTrip() {}

    public static void verify(DataSource dataSource) throws SQLException {
        // Source values have six fractional digits, fitting DATETIME(6).
        Map<Long, LocalDateTime> samples = new LinkedHashMap<>();
        samples.put(1L, LocalDateTime.parse("2026-06-01T12:34:56.123499"));
        samples.put(2L, LocalDateTime.parse("2026-06-01T12:34:56.123500"));
        samples.put(3L, LocalDateTime.parse("2026-06-01T12:34:56.999500"));

        String insertSql = """
            INSERT INTO fractional_second_probe
                (id, occurred_ms, occurred_us)
            VALUES (?, ?, ?)
            """;
        String selectSql = """
            SELECT id, occurred_ms, occurred_us
            FROM fractional_second_probe
            ORDER BY id
            """;

        try (Connection connection = dataSource.getConnection()) {
            // Write and read on the same connection to preserve session settings.
            try (PreparedStatement statement =
                     connection.prepareStatement(insertSql)) {
                for (var entry : samples.entrySet()) {
                    statement.setLong(1, entry.getKey());
                    statement.setObject(2, entry.getValue());
                    statement.setObject(3, entry.getValue());
                    statement.addBatch();
                }
                statement.executeBatch();
            }

            try (PreparedStatement statement =
                     connection.prepareStatement(selectSql);
                 ResultSet rs = statement.executeQuery()) {
                int count = 0;
                while (rs.next()) {
                    long id = rs.getLong("id");
                    LocalDateTime original = samples.get(id);
                    if (original == null) {
                        throw new IllegalStateException("Unexpected row: " + id);
                    }

                    LocalDateTime storedMs =
                        rs.getObject("occurred_ms", LocalDateTime.class);
                    LocalDateTime storedUs =
                        rs.getObject("occurred_us", LocalDateTime.class);

                    // Expectation when MySQL uses default rounding mode.
                    LocalDateTime expectedMs = original
                        .plusNanos(500_000)
                        .truncatedTo(ChronoUnit.MILLIS);

                    if (!expectedMs.equals(storedMs)) {
                        throw new IllegalStateException(
                            "id=" + id + " ms: expected=" + expectedMs
                            + ", actual=" + storedMs);
                    }
                    if (!original.equals(storedUs)) {
                        throw new IllegalStateException(
                            "id=" + id + " us: expected=" + original
                            + ", actual=" + storedUs);
                    }

                    System.out.printf("id=%d, source=%s, ms=%s, us=%s%n",
                        id, original, storedMs, storedUs);
                    count++;
                }
                if (count != samples.size()) {
                    throw new IllegalStateException(
                        "Expected " + samples.size() + " rows, found " + count);
                }
            }
        }
    }
}
```

**Test prerequisites:** the table must be empty before running to avoid primary-key collisions or reading leftover rows; the MySQL session is in rounding mode without `TIME_TRUNCATE_FRACTIONAL`; the driver supports `LocalDateTime` per JDBC 4.2. If running tests in a shared environment, use dedicated tables/key prefixes and isolate each test run's data.

`plusNanos(500_000).truncatedTo(MILLIS)` demonstrates calculating **expected millisecond rounding** in this example with non-negative fractional seconds. More important than the specific formula is **keeping an independent copy of the source value**, comparing against the retrieved value, and verifying rollover into the next second. To test truncation mode, replace the expectation with `original.truncatedTo(ChronoUnit.MILLIS)`.

### Inspecting Nanosecond Precision Carried by Java

```java
LocalDateTime javaValue =
    LocalDateTime.parse("2026-06-01T12:34:56.123456789");

System.out.println(javaValue.getNano());  // 123456789
System.out.println(javaValue.truncatedTo(ChronoUnit.MICROS));
// 2026-06-01T12:34:56.123456
```

The Java value carries **nine digits**, while MySQL's `DATETIME(6)` stores at most **six digits**. Given `.123456789`, rounding to microseconds produces `.123457`, whereas truncating produces `.123456`. However, in a real JDBC round-trip, **the driver may transform fractional seconds before the DBMS sees them**, so do not assert which outcome happens without testing your exact driver version and connection settings. Use the direct SQL test from section 3 as a baseline, then repeat via `setObject()` to pinpoint which layer altered the data.

If you need to inspect fractional seconds read via legacy JDBC APIs, `java.sql.Timestamp#getNanos()` returns nanoseconds within the current second. Its range is `0` to `999_999_999`, yet trailing zeros after a millisecond/microsecond value **do not prove** higher storage precision.

## 5. Quantifying Discrepancies and Diagnosing Bugs

Compare two values with `.equals()` to see if the round-trip preserved them identically. When measuring the magnitude of difference, compare within a single defined timezone context. For a pair of `LocalDateTime` values sharing the **same local-time convention**, you can compute the nanosecond delta:

```java
import java.time.Duration;
import java.time.LocalDateTime;

LocalDateTime input = LocalDateTime.parse("2026-06-01T12:34:56.123500");
LocalDateTime saved = LocalDateTime.parse("2026-06-01T12:34:56.124");

long deltaNanos = Duration.between(input, saved).toNanos();
System.out.println(deltaNanos); // 500000: stored value is 0.5 ms later
```

Do not use `toMillis()` as your sole check when hunting **micro/nanosecond** bugs: that conversion loses sub-millisecond differences. Over very large intervals, `Duration.toNanos()` can overflow `long`; this exercise measures only short discrepancies.

A thorough test suite should cover at least these cases:

| Group | Suggested input | Bug it catches |
|---|---|---|
| Exact fit | `.123000` into `DATETIME(3)` | Shifting timestamps even when precision matches. |
| Just below threshold | `.123499` into `DATETIME(3)` | Rounding up prematurely. |
| Right at threshold | `.123500` into `DATETIME(3)` | Confusing rounding with truncation. |
| Second rollover | `.999500` into `DATETIME(3)` | Failing to carry into second/minute/day. |
| Full microseconds | `.123456` into `DATETIME(6)` | Driver/ORM or Java conversion dropping microseconds. |
| With nanoseconds | `.123456789` into `DATETIME(6)` | Expecting nine digits in a six-digit column. |
| Day boundary | `23:59:59.999500` into `DATETIME(3)` | Event rolling into the next calendar day upon rounding. |

When values mismatch, isolate the **exact first point** where data changes: inspect `LocalDateTime#getNano()` before binding, check a direct SQL literal via a DB client, test `PreparedStatement` with the same value, inspect stored SQL output, and then compare `ResultSet`. This sequence separates loss at the source, driver, database, or formatting step.

## 6. Consequences for Queries and Data Design

Losing a few fractional digits affects far more than timestamp display:

**1. Equality comparisons and exact lookups.**

```sql
-- occurred_ms in MySQL stores three fractional-second digits.
SELECT id
FROM fractional_second_probe
WHERE occurred_ms = '2026-06-01 12:34:56.123500';
```

The result depends on how the database converts the right-hand literal, the SQL mode, and temporal comparison rules. If an application stored `.123500` as `.124` and later queries for the original source value with `=`, rows can easily be missed or behave unexpectedly. A safe rule is **aligning parameter and column precision**, or designing explicit range queries.

**2. Uniqueness and event identity.** Two events microseconds apart can end up with the same `occurred_ms` after saving to `DATETIME(3)`. Using a timestamp as a unique key or deduplication mechanism increases collision risk. Use a dedicated identifier key (`BIGINT`/UUID) to distinguish events instead of assuming timestamps have sufficient resolution.

**3. Sorting and pagination.** After precision reduction, multiple rows share the same timestamp. `ORDER BY occurred_ms` does not define a deterministic order among ties; add a unique tie-breaker key:

```sql
SELECT id, occurred_ms
FROM fractional_second_probe
ORDER BY occurred_ms, id;
```

For keyset pagination or incremental sync, account for **both the timestamp and the tie-breaker key**. Using `WHERE occurred_ms > ?` alone skips unprocessed rows sharing the same timestamp; `>=` alone reads duplicates. With primary key `id` and ordering `ORDER BY occurred_ms, id`, the next-page filter is:

```sql
SELECT id, occurred_ms
FROM fractional_second_probe
WHERE occurred_ms > ?
   OR (occurred_ms = ? AND id > ?)
ORDER BY occurred_ms, id
LIMIT 100;
```

Bind the **last timestamp of the previous page** to the first two `?` placeholders, and the last `id` to the third `?`. This handles rows with duplicate timestamps cleanly, provided data and ordering are not mutated in ways that violate pagination assumptions.

**4. Versioning and concurrency.** Using a low-precision timestamp as the sole marker for updates easily misses updates occurring within the same millisecond. For reliable optimistic locking, prefer an incrementing numeric version column rather than relying solely on `updated_at`.

**5. Time intervals and business logic.** Rounding discrepancies can push an event onto the next day, across an SLA threshold, or across a billing window boundary. For ranges, prefer half-open `[start, end)` intervals and explicitly specify the precision of `start`/`end`. Do not manually add or subtract one millisecond to craft an inclusive end boundary when columns can store microseconds.

## 7. Separating Fractional-Second Checks from Timezone Conversions

MySQL `DATETIME` represents **calendar date-time** and carries no offset/timezone. MySQL `TIMESTAMP` converts between the session timezone and internal storage. Java `LocalDateTime` also holds no offset, while `Instant` is a point on the UTC timeline. Therefore:

- Pure **fractional-second** tests should start with `LocalDateTime` ↔ `DATETIME(p)` and preserve the same data type throughout the round-trip.
- **Absolute instant** tests can use `Instant` with a UTC convention and appropriate column/driver types, then evaluate both timezone conversion and precision.
- When reading `TIMESTAMP` or `TIMESTAMP WITH TIME ZONE` via JDBC, inspect the DBMS's specific semantics and driver config. Never assume identical behavior solely from similar type names.

For instance, `2026-06-01T12:34:56.123456789Z` and `2026-06-01T19:34:56.123456789+07:00` denote the exact same `Instant`, even though the hour looks different. A check that compares unnormalized display strings can trigger false timezone errors or mask real fractional-second bugs.

## 8. Cross-DBMS Comparison

The sample SQL targets MySQL specifically. When migrating a JDBC application to another database, **storage capability and conversion rules** must be verified independently:

| DBMS | Typical type / precision | What to verify |
|---|---|---|
| **MySQL 8.0+** | `DATETIME(fsp)`, `TIMESTAMP(fsp)` with `fsp = 0..6` | Default may round when reducing `fsp`; `TIME_TRUNCATE_FRACTIONAL` SQL mode switches to truncation. |
| **PostgreSQL** | `timestamp(p)`, `timestamptz(p)`, typically `p = 0..6` | Rounds to declared precision; `timestamp` differs semantically from `timestamptz`; check driver separately. |
| **SQL Server** | `datetime2(p)` with `p = 0..7` | Maximum resolution 100 ns; legacy `datetime` has different resolution and is not interchangeable with `datetime2(p)`. |

Do not treat `(3)` notation as a uniform contract across all DBMSs: verify `p` limits, internal representation, rounding policy, driver, timezone, and query predicate interactions. When switching DBMSs, re-run the boundary test suite and round-trip checks instead of merely renaming SQL types.

## 9. Workflow for Applying This in JDBC Applications

1. **Lock down data requirements:** does the event need second, millisecond, microsecond, or nanosecond precision? Must the source value stay intact for reconciliation, auditing, or replay? If the source truly carries nanoseconds while the DBMS stores microseconds, decide how to handle loss or add supplementary storage.
2. **Declare types and precision explicitly:** such as `DATETIME(3)` or `DATETIME(6)`, rather than relying on DBMS defaults. Align precision across schema, JDBC parameters, and API contracts.
3. **Capture source values before testing:** record input `getNano()` or `Instant` before conversions; keep expected values independent of `ResultSet`.
4. **Test directly in SQL:** run below-threshold, on-threshold, and second/day-rollover samples to observe database and SQL mode behavior.
5. **Run JDBC round-trips:** test both `setObject()` and the project's actual APIs, verifying with `getObject(...)` or `getTimestamp().getNanos()` on the deployed driver version.
6. **Assess downstream impact:** check equality lookups, pagination, incremental sync, uniqueness, versioning, and range queries. Add tie-breaker keys to distinguish rows sharing timestamps if needed.
7. **Keep integration-level regression tests:** test against a real DBMS with the real schema, driver, SQL mode, and timezone config. Mocking `ResultSet` cannot reproduce database rounding rules.

### Practice Exercise

Using `fractional_second_probe` on a test database:

1. Record `@@SESSION.sql_mode` and explain why you must know this mode before predicting outcomes.
2. Write the three boundary values `.123499`, `.123500`, and `.999500` into `DATETIME(3)` and `DATETIME(6)`; compare before/after values and point out the second-rollover case.
3. Run the JDBC 4.2 test from section 4; compare input and output `LocalDateTime#getNano()` and identify how many significant digits remain.
4. Also test `.123456789` via `setObject()` into `DATETIME(6)`. Compare the outcome with inserting a matching SQL literal to isolate the driver's role.
5. Insert two distinct events that collapse into the same millisecond after storage. Write a stable pagination query using `ORDER BY occurred_ms, id` and explain why `ORDER BY occurred_ms` alone is insufficient.

**Completion criteria:** learners can distinguish representational precision from measurement clock precision; recognize rounding, truncation, and second rollover; build a JDBC round-trip test to detect fractional-second loss; and evaluate data risks when choosing precision for temporal columns.
