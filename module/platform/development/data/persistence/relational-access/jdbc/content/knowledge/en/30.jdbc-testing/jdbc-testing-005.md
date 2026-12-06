# Testing NULL, Unicode, Decimals, and Date/Time in JDBC

In the **JDBC Testing** chapter, a repository cannot be considered correct just because `INSERT` succeeds and `SELECT` returns a row. Data-mapping bugs often hide in cases omitted from simple sample data: a SQL `NULL` column gets treated as `0` in Java, Vietnamese accented text suffers character replacement, monetary amounts lose fractional digits, or a timestamp shifts time zones.

For example, an application writes `new BigDecimal("123.4500")` into a `DECIMAL` column and reads it back via `getDouble()`; comparing via `double` can mask precision loss or scale differences. Another example: an application reads `getInt("score")`, observes `0`, and concludes the user's score is zero when the column was actually `NULL`. Neither bug may throw any `SQLException`.

This lesson builds a **round-trip testing** strategy for four data categories: **NULL, Unicode, exact decimals, and date/time with time zones**. Examples use standard JDBC APIs such as `Connection`, `PreparedStatement`, `ResultSet`, `Types`, `BigDecimal`, and `java.time`; integration tests are illustrated using JUnit 5 and PostgreSQL, with driver/DB differences called out explicitly so you do not mistake one test environment for a universal contract across all databases.

## 1. JDBC Testing Must Cover Both Writing and Reading

A data field travels across multiple layers:

```text
Java value
    |
    v
PreparedStatement.setXxx(...) / setObject(...) / setNull(...)
    |
    v
JDBC Driver  -- type conversion, encoding, wire protocol
    |
    v
SQL Column -- data type, precision/scale, NULL, time zone, collation
    |
    v
ResultSet.getXxx(...) / getObject(...) / wasNull()
    |
    v
Java value after reading
    |
    v
Assertion: exact content, type, precision, semantics?
```

**Round-trip** means deliberately writing a value and querying it back to compare against the expected result. Do not check only whether "a row exists": check the value, `NULL` status, precision, and conversion rules.

| Category | What Must Be Proven | Easily Missed Bugs |
| --- | --- | --- |
| SQL `NULL` | Missing values are distinguished from `0`, `false`, or empty strings | Primitive getters return default values |
| Unicode | Vietnamese text, combining characters, and non-BMP characters round-trip per contract | Broken encoding, truncation, unintended normalization |
| `DECIMAL`/`NUMERIC` | Numeric values preserve defined precision/scale | Using `double`, implicit rounding, misusing `BigDecimal.equals` |
| Date/time | Local wall-clock times and absolute instants map accurately | Applying default time zones, DST shifts, lost nanoseconds |

Before writing tests, define the **expected contract**: must the system preserve Unicode strings code-point-for-code-point, or only after normalization? For money, is scale fixed at 2 or 4? For timestamps, is the value *wall-clock time in a locality* or an *absolute instant on the UTC timeline*? Without these rules, assertions easily misfire or overlook real bugs.

## 2. Separating Unit Tests, Integration Tests, and Portability Tests

Not every bug can be caught with a mocked `ResultSet`:

| Test Layer | Best For Testing | What It Cannot Prove |
| --- | --- | --- |
| Unit tests with fakes/mocks | Java mapping, `null` handling, input validation, getter/setter selection | How the driver encodes values or real DB column types |
| Integration tests on real DB | Read/write, constraints, precision/scale, charset, time zones, SQLState | Portability to other DBs if tested on only one driver |
| Contract/compatibility tests per DB/driver | API contracts across multiple versions and configurations | Does not replace load, concurrency, or security tests |
| End-to-end tests | HTTP → service → JDBC → DB → response | Hard to pinpoint root cause without lower-layer tests |

An in-memory DB can help run fast checks, yet **does not automatically emulate PostgreSQL, MySQL, SQL Server, or Oracle faithfully**. `TIMESTAMP WITH TIME ZONE`, `NUMERIC` rules, Unicode comparisons, and SQLState codes differ. Tests verifying critical type conversions should run against **the exact DB product and driver** used in production; use a dedicated test database or DB container in the pipeline when your environment permits.

Fixture design principles:

- Use **isolated** test data; never read or modify production accounts.
- Write only known values; never depend on the system clock, non-deterministic ordering, or tables mutated by other tests.
- Prefer `rollback()` transactions or dedicated test schemas/databases; watch out for whether DDL commits implicitly in your DB.
- When using a connection pool, make clear who owns transactions and who closes `Connection`; never leave connections or transactions dangling after assertion failures.
- Record DB name, driver, versions, and time zone in test outputs whenever those factors affect outcomes.

## 3. SQL `NULL` Is Not Java's Default Primitive Value

In SQL, `NULL` represents an **unknown or absent value**, not zero, `""`, or `false`. JDBC reference-type getters normally return Java `null` for SQL `NULL`; primitive getters return default Java values, requiring you to call `wasNull()`.

Example reading a nullable column:

```java
int score = rs.getInt("score");
boolean scoreWasNull = rs.wasNull(); // Must be called immediately after that getter.

if (scoreWasNull) {
    System.out.println("No score yet");
} else {
    System.out.println("Score: " + score); // May genuinely be 0.
}
```

**Crucial detail:** `wasNull()` reflects the **most recent getter call on `ResultSet`**. If `getString("name")` runs between `getInt("score")` and `wasNull()`, then `wasNull()` reports on `name`, no longer on `score`.

### Writing Typed `NULL`

```java
String sql = "INSERT INTO probe (id, score, note) VALUES (?, ?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 10L);
    ps.setNull(2, java.sql.Types.INTEGER);
    ps.setNull(3, java.sql.Types.VARCHAR);
    ps.executeUpdate();
}
```

`setNull(index, sqlType)` tells the driver the SQL type of the `NULL` parameter. Some drivers infer the type from `setObject(index, null)`, yet you should not depend on that for hard-to-infer types. For user-defined DB types, the overload `setNull(index, sqlType, typeName)` may be required.

When reading reference types, you can test:

```java
Integer score = rs.getObject("score", Integer.class);
String note = rs.getString("note");

// With a driver supporting target type mapping:
// score == null if column score is SQL NULL.
// note == null if column note is SQL NULL.
```

`getObject(column, Class<T>)` is standard JDBC, though support for specific conversions still depends on the driver. Always test against **the actual driver** before relying on it as your primary mapping path.

### NULL in SQL Predicates

`WHERE score = NULL` and `WHERE score = ?` bound to SQL `NULL` are **not** equivalent to `WHERE score IS NULL`. Under SQL three-valued logic, `= NULL` yields `UNKNOWN` and matches no rows:

```sql
SELECT id FROM probe WHERE score IS NULL; -- Finds SQL NULL values.

-- Do not use to search for NULL:
SELECT id FROM probe WHERE score = NULL;
```

Tests must verify both `NULL` columns **and** columns containing valid defaults such as `0`, `false`, and `""`. Testing only one lets mappers silently conflate them.

## 4. Unicode: Check Actual Content, Not Just Length

Accented Vietnamese text, non-ASCII scripts, and emojis are valid data in many applications. Test inputs should include:

| Test Input | Purpose |
| --- | --- |
| `"Hà Nội – Đà Nẵng"` | Vietnamese accented characters and Unicode en-dash |
| `"Tiếng Việt: ă â ê ô ơ ư đ"` | Broad coverage of Vietnamese diacritics |
| `"🌏"` | Non-BMP character using two UTF-16 `char` units in Java |
| `"é"` and `"e\u0301"` | Precomposed character vs. combining-mark sequence |
| `""` and SQL `NULL` | Distinguishing empty strings from absent values |
| Strings near column length limit | Catching truncation, length errors, and DB sizing rules |

Java `String` uses UTF-16. Consequently, **`String.length()` counts UTF-16 code units**, not necessarily Unicode code points, user-perceived graphemes, or UTF-8 bytes.

```java
import java.nio.charset.StandardCharsets;

String earth = "🌏";
System.out.println(earth.length()); // 2: two UTF-16 code units.
System.out.println(
        earth.codePointCount(0, earth.length())); // 1 code point.
System.out.println(
        earth.getBytes(StandardCharsets.UTF_8).length); // 4 UTF-8 bytes.
```

With combining diacritics, two strings may look nearly identical yet contain different Unicode sequences:

```java
import java.text.Normalizer;

String composed = "é";
String decomposed = "e\u0301"; // e + combining acute accent.

System.out.println(composed.equals(decomposed)); // false
System.out.println(
        Normalizer.normalize(decomposed, Normalizer.Form.NFC)
                .equals(composed)); // true
```

**Define expectations before asserting:**

- If the system preserves **raw Unicode strings**, assert `assertEquals(input, output)` code-point-for-code-point. Never normalize test outputs yourself and hide unintended mutation.
- If business rules intentionally normalize to `NFC`, normalize explicitly at the application boundary and test against that contract.
- Some DB collations treat two strings as equal when comparing or sorting; that does **not** mean the stored bytes or code points match on read-back.
- For `VARCHAR(n)`, the meaning of `n` and reject/truncate behavior differ across DBs. Never substitute `String.length()` for actual database column limits.

For text fields, use `PreparedStatement.setString(...)` and `ResultSet.getString(...)` for moderate sizes. `CLOB`/`NCLOB` or large payloads may require `Reader` and `getCharacterStream(...)`; also verify charsets at file/HTTP boundaries rather than blaming JDBC by default.

## 5. Decimals: `BigDecimal`, Precision, and Scale

For currency, tax rates, and exact quantities, use SQL `DECIMAL(p,s)` or `NUMERIC(p,s)` with Java `BigDecimal` instead of `float`/`double`.

For example, `NUMERIC(18,4)` has a maximum **precision** of 18 digits and a **scale** of 4 digits after the decimal point. For normal positive values, up to 14 digits sit before the decimal point. Rounding and overflow rejection rules vary by DB.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal exact = new BigDecimal("123456789.1200");
BigDecimal fromBinaryFloat = new BigDecimal(0.1);

System.out.println(exact); // 123456789.1200
System.out.println(fromBinaryFloat);
// Not exactly 0.1 because 0.1 cannot be represented exactly as a double.

BigDecimal money = new BigDecimal("15.2300");
BigDecimal fourDigits =
        money.setScale(4, RoundingMode.UNNECESSARY);
```

`new BigDecimal("0.1")` constructs the exact decimal value 0.1. `BigDecimal.valueOf(0.1)` uses `double`'s canonical string representation, which is generally safer than `new BigDecimal(0.1)`, though if a value already passed through `double` arithmetic, precision may already be lost.

### Comparing Properly After Round-Trip

```java
BigDecimal requested = new BigDecimal("15.2300");
BigDecimal actual = rs.getBigDecimal("amount");

if (actual == null) {
    throw new IllegalStateException("amount must not be NULL");
}

// Compare numeric value:
boolean sameValue = requested.compareTo(actual) == 0;

// Also compare scale if the contract mandates exact representation:
boolean sameScale = requested.scale() == actual.scale();
```

`new BigDecimal("1.0")` and `new BigDecimal("1.00")` have `compareTo(...) == 0` yet `equals(...) == false` due to differing scale. For **numeric value** tests, use `compareTo`; when business rules require retaining 4 decimal places, also assert `scale()` per your verified column/driver behavior.

Never call `getDouble("amount")` to verify exact `DECIMAL` values. Converting to binary floating point can alter values; use `getBigDecimal` and control rounding in Java before writing.

### Boundaries to Test

For a `NUMERIC(18,4)` column, test:

1. `0.0000`, negative values, and positive values.
2. `123456789.1200` to check significant digits and scale.
3. Values near the precision/scale boundary, such as `99999999999999.9999` if permitted by the type and DB.
4. Values with **more than four** decimal digits; determine whether the DB rejects or rounds rather than guessing.
5. Values exceeding the integer digits the column allows.
6. SQL `NULL` if nullable, alongside `0.0000`, ensuring the two states never merge.

When testing rejections, never hardcode every DB to return the same SQLState or message. If you want to **reject implicit rounding** at the application layer, verify `setScale(4, RoundingMode.UNNECESSARY)` prior to binding.

## 6. Date and Time: Tests Must Distinguish "Wall-Clock Time" from "Instant"

Java's `java.time` types carry distinct meanings:

| Java Type | Meaning | Common Mapped SQL Type |
| --- | --- | --- |
| `LocalDate` | Calendar date, no time or time zone | `DATE` |
| `LocalTime` | Time of day, no date or time zone | `TIME WITHOUT TIME ZONE` or `TIME` |
| `LocalDateTime` | *Wall-clock* date and time, no time zone/offset | `TIMESTAMP WITHOUT TIME ZONE` |
| `OffsetDateTime` | Date and time with offset, identifying an instant | `TIMESTAMP WITH TIME ZONE` on supporting drivers |
| `Instant` | Absolute point in time since epoch | No universal `getObject(..., Instant.class)` guaranteed by JDBC 4.2 |

For instance, `LocalDateTime` `2026-11-17T09:00:00` **does not pinpoint a unique UTC instant** until paired with a time zone or offset. Conversely, `OffsetDateTime` `2026-11-17T09:00:00+07:00` corresponds to `2026-11-17T02:00:00Z`.

```java
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

LocalDateTime wallClock = LocalDateTime.of(
        2026, 11, 17, 9, 0, 0);
OffsetDateTime timestamp = OffsetDateTime.of(
        2026, 11, 17, 9, 0, 0, 0, ZoneOffset.ofHours(7));

System.out.println(wallClock);       // 2026-11-17T09:00
System.out.println(timestamp.toInstant()); // 2026-11-17T02:00:00Z
```

### Testing `TIMESTAMP` and `TIMESTAMP WITH TIME ZONE`

- For **`TIMESTAMP WITHOUT TIME ZONE`**, test that the read-back `LocalDateTime` matches **date, hour, minute, and second fields** within column precision.
- For **`TIMESTAMP WITH TIME ZONE`**, test the **absolute instant** via `toInstant()` rather than forcing `OffsetDateTime.getOffset()` to match what was written. PostgreSQL `timestamptz`, for example, does not store the original offset; the driver may return a UTC-normalized time.
- Choose explicit sub-second precision. A `TIMESTAMP(6)` column stores microseconds, while Java `LocalDateTime`/`OffsetDateTime` have nanoseconds. Do not assert all 9 nanosecond digits survive on a 6-digit column.
- Never use `LocalDateTime` as an absolute instant merely because the current JVM runs in UTC.

JDBC 4.2 example:

```java
ps.setObject(1, wallClock);
ps.setObject(2, timestamp);

LocalDateTime loadedLocal =
        rs.getObject("event_local", LocalDateTime.class);
OffsetDateTime loadedAbsolute =
        rs.getObject("event_absolute", OffsetDateTime.class);

boolean sameLocalFields = wallClock.equals(loadedLocal);
boolean sameInstant =
        timestamp.toInstant().equals(loadedAbsolute.toInstant());
```

This snippet assumes `ps` and `rs` have matching columns/parameters and the driver supports these mappings. With older drivers, `java.sql.Timestamp` and overloads taking `Calendar` may be needed per DB contract, while explicitly controlling time zones: `Timestamp` relying on default time zones or mismatched `Calendar` instances can alter interpretation.

### Daylight Saving Time and Default Time Zones

In zones with daylight saving time (DST), not every wall-clock hour occurs exactly once. For instance, `America/New_York` skips an hour on spring-forward and repeats an hour on fall-back.

```java
import java.time.LocalDateTime;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime gap = LocalDateTime.of(2026, 3, 8, 2, 30);

int validOffsets = zone.getRules().getValidOffsets(gap).size();
System.out.println(validOffsets); // 0 under DST rules for that date.
```

An application must define how to handle nonexistent or ambiguous local times before converting them to `Instant`. Testing only in a developer's local time zone is not enough; run tests setting JVM and DB session time zones explicitly, including DST edge cases when relevant to your domain.

## 7. Full Integration Example: JUnit 5 + JDBC on PostgreSQL

This pattern uses **real PostgreSQL** in a test environment and creates a **temporary table on the same `Connection`** to avoid polluting shared data. DDL `TIMESTAMP(6)`/`TIMESTAMPTZ(6)` and `CREATE TEMP TABLE ... ON COMMIT DROP` are **PostgreSQL syntax**, not portable SQL across every DB.

Required test dependencies: **JUnit Jupiter (JUnit 5)** and the **PostgreSQL JDBC Driver**. Environment variables `JDBC_TEST_URL`, `JDBC_TEST_USER`, and `JDBC_TEST_PASSWORD` must point to an **isolated test database**, never production. The code uses `DriverManager` to stay self-contained; in a project with a test `DataSource`/pool, replace connection acquisition with `testDataSource.getConnection()` while keeping the same assertions.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Types;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.Objects;
import org.junit.jupiter.api.Test;

class JdbcValueIntegrationTest {

    private static Connection openTestConnection() throws SQLException {
        String url = Objects.requireNonNull(
                System.getenv("JDBC_TEST_URL"), "Missing JDBC_TEST_URL");
        String user = Objects.requireNonNull(
                System.getenv("JDBC_TEST_USER"), "Missing JDBC_TEST_USER");
        String password = Objects.requireNonNull(
                System.getenv("JDBC_TEST_PASSWORD"),
                "Missing JDBC_TEST_PASSWORD");

        if (!url.startsWith("jdbc:postgresql:")) {
            throw new IllegalArgumentException(
                    "This test is strictly for PostgreSQL");
        }
        return DriverManager.getConnection(url, user, password);
    }

    @Test
    void roundTripNullUnicodeDecimalAndTime() throws SQLException {
        String unicode = "Tiếng Việt – Hà Nội 🌏 e\u0301";
        BigDecimal exact = new BigDecimal("123456789.1200");
        LocalDateTime local = LocalDateTime.of(
                2026, 11, 17, 9, 15, 30, 123_456_000);
        OffsetDateTime absolute = OffsetDateTime.of(
                2026, 11, 17, 9, 15, 30, 123_456_000,
                ZoneOffset.ofHours(7));

        try (Connection connection = openTestConnection()) {
            // Reject connections already participating in another transaction.
            assertTrue(connection.getAutoCommit());
            connection.setAutoCommit(false);
            try {
                try (Statement ddl = connection.createStatement()) {
                    ddl.execute("""
                            CREATE TEMP TABLE jdbc_value_probe (
                                id BIGINT PRIMARY KEY,
                                nullable_number INTEGER,
                                nullable_text VARCHAR(100),
                                display_name VARCHAR(200) NOT NULL,
                                amount NUMERIC(18,4) NOT NULL,
                                event_local TIMESTAMP(6) WITHOUT TIME ZONE NOT NULL,
                                event_absolute TIMESTAMP(6) WITH TIME ZONE NOT NULL
                            ) ON COMMIT DROP
                            """);
                }

                String insert = """
                        INSERT INTO jdbc_value_probe (
                            id, nullable_number, nullable_text, display_name,
                            amount, event_local, event_absolute
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """;
                try (PreparedStatement ps =
                        connection.prepareStatement(insert)) {
                    ps.setLong(1, 42L);
                    ps.setNull(2, Types.INTEGER);
                    ps.setNull(3, Types.VARCHAR);
                    ps.setString(4, unicode);
                    ps.setBigDecimal(5, exact);
                    ps.setObject(6, local);
                    ps.setObject(7, absolute);
                    assertEquals(1, ps.executeUpdate());
                }

                try (PreparedStatement ps = connection.prepareStatement(
                        """
                        SELECT id, nullable_number, nullable_text,
                               display_name, amount, event_local,
                               event_absolute
                        FROM jdbc_value_probe
                        WHERE id = ?
                        """)) {
                    ps.setLong(1, 42L);

                    try (ResultSet rs = ps.executeQuery()) {
                        assertTrue(rs.next());
                        assertEquals(42L, rs.getLong("id"));

                        int missingNumber = rs.getInt("nullable_number");
                        assertEquals(0, missingNumber);
                        assertTrue(rs.wasNull()); // Immediately after getInt.

                        assertNull(rs.getString("nullable_text"));
                        assertEquals(unicode, rs.getString("display_name"));

                        BigDecimal actual = rs.getBigDecimal("amount");
                        assertNotNull(actual);
                        assertEquals(0, exact.compareTo(actual));

                        LocalDateTime loadedLocal = rs.getObject(
                                "event_local", LocalDateTime.class);
                        assertEquals(local, loadedLocal);

                        OffsetDateTime loadedAbsolute = rs.getObject(
                                "event_absolute", OffsetDateTime.class);
                        assertNotNull(loadedAbsolute);
                        assertEquals(absolute.toInstant(),
                                loadedAbsolute.toInstant());

                        assertFalse(rs.next());
                    }
                }
            } finally {
                // Clean up test data even when assertions fail.
                // PostgreSQL supports rolling back temporary table DDL here.
                connection.rollback();
            }
        }
    }
}
```

This test intentionally exercises **four data types in one write/read cycle**, though a real suite should also separate edge cases so failures quickly identify which category broke. `TIMESTAMP(6)` uses nanoseconds in multiples of 1,000 rather than assuming the DB preserves precision down to the ninth digit.

**One detail to remember about PostgreSQL:** `TIMESTAMP WITH TIME ZONE` stores an instant, not the original offset. Asserting `toInstant()` is the meaningful check; asserting that the read-back offset always equals `+07:00` violates PostgreSQL's contract.

Because both the table and rows reside in the same transaction, `rollback()` cleans up the test data. On other DBs, DDL may auto-commit or temp tables may have different lifecycles, requiring a different fixture design. Never run this test against production credentials.

## 8. Adding Negative and Edge Cases Missed by Basic Round-Trips

### NULL: Test Both Real Values and Missing Values

A thorough test creates two rows:

- Row A: `score IS NULL`.
- Row B: `score = 0`.

After `SELECT`, assert row A yields `getInt(...) == 0` **and** `wasNull() == true`, whereas row B yields `getInt(...) == 0` **and** `wasNull() == false`. Also test `getObject(..., Integer.class)` if supported by the driver, and test `WHERE score IS NULL` to verify SQL predicates.

For `NOT NULL` columns, pass `setNull(...)` and expect rejection. However, do not treat **every `SQLException`** as proof the constraint worked; classify the cause (SQLState/vendor code) and verify no partial write occurred.

### Unicode: Test Accents, Emoji, and Length Limits

Create separate rows for `"é"` and `"e\u0301"`. When the contract requires preserving raw Unicode, compare read-back values against input via `assertEquals` without normalizing both. When the contract requires NFC, explicitly normalize before `setString` and assert:

```java
import java.text.Normalizer;

String input = "e\u0301";
String normalized = Normalizer.normalize(
        input, Normalizer.Form.NFC);
ps.setString(1, normalized);
```

Do not treat `ORDER BY` or `WHERE name = ?` matching both representations as proof that the DB stored identical character sequences. Collation, case-folding, and normalization are separate mechanisms.

For inputs exceeding column length, verify whether your chosen type/driver **errors, rejects, or truncates**. Avoid asserting that every DB silently truncates or throws identical exceptions.

### Decimal: Test Precision Errors and Rounding Policies

For `NUMERIC(18,4)`, test a value exceeding integer precision in an isolated test. If the DB rejects it, assert no row was committed. Test a value with more than four fractional digits and observe the DB's rounding behavior; if business logic forbids rounding, validate upfront:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal submitted = new BigDecimal("12.34567");

// If at most 4 decimal places are allowed and rounding is forbidden:
try {
    submitted.setScale(4, RoundingMode.UNNECESSARY);
    throw new AssertionError("Should have rejected excess digits");
} catch (ArithmeticException expected) {
    // Expected: rounding would be required to reduce scale to 4.
}
```

In JUnit 5, write this concisely with `assertThrows(ArithmeticException.class, ...)`. Never rely on the DB silently rounding according to business rules unless that behavior has been agreed upon and verified.

### Temporal Types: Precision, Time Zones, and DST

Test separately:

1. `DATE` with `LocalDate`, including valid leap days.
2. `TIME` with `LocalTime`; watch sub-second precision.
3. `TIMESTAMP WITHOUT TIME ZONE` with `LocalDateTime`, keeping wall-clock fields intact.
4. `TIMESTAMP WITH TIME ZONE` with `OffsetDateTime`, checking `Instant`.
5. Two `OffsetDateTime` values with different offsets representing the same `Instant`; if the DB stores absolute instants, verify they query back as the same instant.
6. Values with nanoseconds not divisible by 1,000 on a microsecond-only column: define the rounding or truncation rule and assert per target DB.
7. DST gaps/overlaps in the business time zone; never assume every `LocalDateTime` maps to a unique `Instant`.

If the application uses `java.sql.Timestamp`, `java.sql.Date`, or `Calendar` for legacy APIs, maintain a dedicated compatibility test group. A `Calendar` passed to `setTimestamp(index, timestamp, calendar)` and `getTimestamp(index, calendar)` controls calendar time-zone conversion; verify how the driver/DB maps it. Never mix a JVM-default-timezone getter with a setter using a different `Calendar` time zone and blame the DB.

## 9. When Testing SQL Errors, Watch Transaction and Connection State

In JDBC, `executeUpdate()` throwing `SQLException` does not automatically prove the transaction rolled back. Especially on PostgreSQL, an SQL error inside a transaction puts the transaction into an aborted state until rollback; tests must not continue querying in the same transaction as if nothing happened.

Pattern for verifying errors inside a test-owned transaction:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // 1. Insert valid data.
        // 2. Run operation intentionally violating a constraint.
        // 3. Inspect exception category per DB/driver.
    } finally {
        connection.rollback();
    }
}
```

Here `dataSource` is a preconfigured test connection source. When using a framework transaction manager, let **the transaction owner** decide rollback and connection closing; do not flip `autoCommit` on a connection participating in a framework-managed transaction.

For tests triggering multiple independent errors, use a fresh transaction/connection per case, or savepoints when supported and truly needed. Never hide the primary failure by ignoring `SQLException` from `rollback()`/`close()`; test tooling should surface cleanup errors too.

### Why Avoid Tests That Swallow Any Exception?

```java
// WRONG: test may pass because of lost connection, syntax error, or missing privileges.
try {
    ps.executeUpdate();
} catch (SQLException ignored) {
    // Does not prove the target constraint was enforced.
}
```

Instead, assert **exception type, SQLState/vendor code per DB**, or controlled message patterns, and verify final data state. Never rely on exact English `getMessage()` strings as portable criteria, because messages change across versions and DB locales.

## 10. Test Matrix Across Drivers, DBs, and Configurations

When an application supports multiple database engines, the test matrix should include:

| Test Dimension | Values to Test | Question to Answer |
| --- | --- | --- |
| JDBC driver | Current version and candidate upgrade | Did `getObject`/`setObject` mappings change? |
| Nullable column types | INTEGER, VARCHAR, DECIMAL, TIMESTAMP | Do `getXxx`/`wasNull` distinguish SQL `NULL`? |
| Charset and Unicode | Vietnamese text, emoji, combining marks, empty string | Is any character lost, normalized, or truncated? |
| Precision/scale | `DECIMAL(18,4)` and boundary values | Does rounding, overflow, or scale change occur? |
| Temporal types | `DATE`, `TIME`, `TIMESTAMP`, time-zoned types | Are local vs. absolute semantics preserved? |
| JVM time zone | UTC, `Asia/Ho_Chi_Minh`, DST zones | Is there unintended reliance on default time zone? |
| DB session time zone | UTC and another zone, if supported | Does `TIMESTAMP WITH TIME ZONE` return the same instant? |
| Connection modes | `autoCommit=true/false` and DataSource/pool | Do cleanup and rollback work properly? |
| SQL NULL vs. empty values | `NULL`, `0`, `""` | Does the app conflate any of these states? |

To diagnose test failures, capture minimal environment metadata:

```java
var meta = connection.getMetaData();

System.out.println(meta.getDatabaseProductName());
System.out.println(meta.getDatabaseProductVersion());
System.out.println(meta.getDriverName());
System.out.println(meta.getDriverVersion());
System.out.println(connection.getTransactionIsolation());
```

Never log passwords, real customer payloads, or connection strings containing secrets. If reporting the JVM time zone, read `ZoneId.systemDefault()`; session time zone must be queried via target-DB syntax. **Environment-dependent test outcomes** should be stored alongside versions and settings so they remain reproducible.

## 11. Common Test Design Mistakes

| Mistake | Why It Leads to Wrong Conclusions | Fix |
| --- | --- | --- |
| Testing only ASCII strings | Misses Unicode bugs | Add accented Vietnamese, emoji, combining marks |
| Calling `getInt` without `wasNull` | SQL `NULL` gets treated as 0 | Call `wasNull` immediately after getter |
| Using `getDouble` for money columns | Risks precision loss | Use `BigDecimal` and `compareTo` |
| Asserting `BigDecimal.equals` for numeric equality | Different scale fails even when numerically equal | Compare with `compareTo`; check scale separately if needed |
| Testing timestamps without defining time zones | Differs between developer machine and CI | Use the right temporal type and explicit time zones |
| Asserting read-back offset equals original `timestamptz` offset | DB may store only the instant | Compare `toInstant` |
| Testing nanoseconds on a microsecond-precision column | Fails due to valid storage precision rules | Choose explicit precision or assert per column precision |
| Using in-memory DBs to conclude PostgreSQL/MySQL works | Types, collations, and drivers differ | Run integration tests on the target DB |
| Ignoring exception details in negative tests | Wrong root cause still passes | Check SQLState/vendor code and DB state |
| Using shared fixed rows in parallel tests | Tests interfere with each other | Temp tables, dedicated schemas/IDs, and transactions |
| Checking only `executeUpdate()==1` | Does not verify stored values | `SELECT` back and assert round-trip |
| Running tests as admin instead of runtime role | Hides column/permission errors | Test with production-like privileges |
| Normalizing Unicode outputs in assertions | Can hide unexpected data mutation | Specify NFC or exact code-point contract explicitly |

## 12. Practice: Expanding the Round-Trip Suite

Using the `jdbc_value_probe` table from the integration example:

1. Add two rows for `nullable_number`: one SQL `NULL`, one `0`; assert `getInt` and `wasNull` differ.
2. Write `"é"` and `"e\u0301"` separately. Compare against raw inputs and also test an `NFC` normalization policy if specified by your domain.
3. Test a non-BMP character such as `"🌏"`, inspecting `String.length()`, `codePointCount(...)`, and UTF-8 byte length. Verify lossless round-trip.
4. Write `NUMERIC(18,4)` values `0.0000`, `123456789.1200`, negative values, and near-limit values; verify `BigDecimal.compareTo` and `scale()`.
5. Test numbers with more than four fractional digits; decide whether the app rejects, explicitly rounds, or accepts DB behavior, and test that exact contract.
6. Test `LocalDateTime` with `TIMESTAMP(6)` and `OffsetDateTime` with time-zoned columns; compare wall-clock fields for the former and `Instant` for the latter.
7. Run tests with varying JVM time zones and DB session time zones if your infrastructure allows. Record any unexpected shifts.
8. Trigger a constraint violation inside its own transaction, confirm rollback, and verify no test rows persisted.
9. Re-run on a newer driver version and test unsupported typed `getObject` cases; document verified fallbacks.

**Self-check questions:**

- Why is `rs.getInt("score") == 0` insufficient to prove a score is zero?
- Why does `String.length()` differ from Unicode code point count or UTF-8 byte count?
- Do all DBs always consider `"é"` and `"e\u0301"` equal in `WHERE name = ?`?
- When must you use `BigDecimal.compareTo` instead of `BigDecimal.equals`?
- Why can an `OffsetDateTime` read from `TIMESTAMP WITH TIME ZONE` change offset and still be valid?
- What should you do when the DB only stores microseconds while the Java value carries nanoseconds?
- Why are tests on a different driver/DB than production insufficient to prove mappers run correctly in production?

**Key Takeaway:** Proper JDBC testing must **write, read back, and compare according to each data type's semantics**. For SQL `NULL`, check `wasNull()` or reference getters to avoid conflating with defaults; for Unicode, test Vietnamese text, emojis, and combining marks per your normalization contract; for `DECIMAL`, use `BigDecimal` and control precision/scale; for temporal data, distinguish `LocalDateTime` from `OffsetDateTime` and compare `Instant` when needed. Use isolated fixtures, close resources, and roll back cleanly, while verifying assumptions on **the real DB and driver** rather than relying solely on mocks or trivial sample data.
