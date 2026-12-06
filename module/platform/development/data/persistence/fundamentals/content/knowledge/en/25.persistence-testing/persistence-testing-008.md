# Testing Type Mapping, Nulls, Exact Numerics, and Temporal Data

A Java application receives a payment of `125000.10 VND`, writes it to PostgreSQL, and reads it back for reconciliation. The service unit test uses a fake repository, asserts the returned amount equals the input, and **PASSES**. Yet the real JDBC implementation converts to `double` before writing to `NUMERIC(18,2)`, reads a nullable transaction fee via `ResultSet.getInt()`, and maps payment timestamps through `LocalDateTime`. In production, some transactions round inaccurately, `NULL` is interpreted as `0`, and timestamps shift when deployed in a different timezone.

Those three bugs do not necessarily reside in business logic: they arise at the **data mapping boundary** between Java domain types, JDBC/JPA/ORM, and storage types. Persistence tests must pass through the **real driver and database** to observe storage behavior, schema constraints, type conversions, and round-trips. Mock repositories are valuable for unit testing use cases, yet cannot prove the database stored what the application intended.

This lesson belongs to the **Persistence Testing** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners will build testing strategies for data type mapping, `NULL` handling, exact decimals, and dates/timezones; design boundary, migration, and regression tests for Java apps; while maintaining guarantees for transactions, durability, concurrency, and data correctness.

**Goal:** the **write → commit → read back via real adapter/driver** cycle must honor a clearly defined data contract: right types, right values, right `NULL` semantics, right precision, and right instants. If information cannot be faithfully represented in the chosen column, tests must expose the discrepancy or verify intentional error handling.

## 1. How Data Mapping Tests Differ from Business Logic Tests

Consider `OrderService` calling `PaymentRepository.save()`:

~~~mermaid
flowchart LR
    A[Java Domain: Money, Order, Instant] --> B[Repository / Mapper]
    B --> C[JDBC / JPA / ORM]
    C --> D[(Database schema)]
    D --> C
    C --> B
    B --> E[Java Domain read back]
~~~

There are at least four contract layers:

| Layer | Example Question | Appropriate Test Approach |
| --- | --- | --- |
| **Domain validation** | Reject negative amounts or wrong currency? | Java unit test |
| **Mapper/adapter** | Which SQL parameters do Java `null`, `BigDecimal`, `Instant` become? | Integration test via JDBC/JPA |
| **Schema/engine** | How does `NUMERIC(18,2)` round; does `NOT NULL` reject? | Test against production DB family |
| **Round-trip and transaction** | After commit, does a new connection read the original value and meaning? | Integration/contract test with DB |

A unit test with a fake repository can verify the service called `save(payment)` with `BigDecimal("125000.10")`. Yet fakes typically retain objects in RAM, whereas the database can:

- Normalize decimal scale, truncate/round timestamp microseconds, or apply timezones on cast.
- Reject overflows, `NULL`, duplicate keys, or check constraints.
- Return values in a different type than the Java domain expects.
- Generate IDs, default values, triggers, or generated columns.
- Reveal data only after commit, depending on transaction isolation.

**Never use mocks as proof** for behaviors governed by the database and driver.

## 2. Defining the Data Contract Before Writing Tests

Suppose a payment system has the domain model:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.UUID;

public record PaymentEntry(
        UUID externalId,
        long tenantId,
        BigDecimal amount,
        BigDecimal fee,            // Nullable when fee is not yet calculated.
        Integer installmentCount,  // Nullable, distinct from 0.
        LocalDate settlementDate,  // Business calendar date, not an instant.
        Instant submittedAt,       // Absolute point in time.
        LocalDateTime localCutoff, // Local wall time, requires zone convention.
        String memo                // Nullable or empty.
) {}
~~~

Before mapping, specify a **contract**:

| Field | Meaning | Java Type | Expected SQL Type | Invariant |
| --- | --- | --- | --- | --- |
| `externalId` | Immutable request ID | `UUID` | `UUID NOT NULL UNIQUE` | No duplicates |
| `tenantId` | Ownership scope | `long` | `BIGINT NOT NULL` | Positive, sourced from trusted principal |
| `amount` | Exact monetary amount | `BigDecimal` | `NUMERIC(18,2) NOT NULL` | Non-negative; 2 decimal places |
| `fee` | Fee possibly uncalculated | Nullable `BigDecimal` | `NUMERIC(18,4) NULL` | NULL differs from 0 |
| `installmentCount` | Term count, allowed unknown | Nullable `Integer` | `INTEGER NULL` | NULL differs from 0 |
| `settlementDate` | Business calendar day | `LocalDate` | `DATE` | Never implicitly attach timezone |
| `submittedAt` | Submission timestamp | `Instant` | `TIMESTAMPTZ` | Same instant after round-trip |
| `localCutoff` | Civil local cutoff time | `LocalDateTime` | `TIMESTAMP WITHOUT TIME ZONE` | Insufficient alone to infer UTC |
| `memo` | Optional note | Nullable `String` | `TEXT` | Distinguish NULL vs. empty string when needed |

This is a **design option** for testing, not a mandatory default across every framework. For example, fee could be a `Money` object carrying amount and currency; settlement date in reality needs business calendars, holidays, and managed timezones.

### An important question: must data match bit-for-bit?

Not every field requires bitwise equality:

- `BigDecimal("1.0")` and `BigDecimal("1.00")` share the same **numeric value** with different scales; a `NUMERIC(18,2)` column normally returns scale 2.
- PostgreSQL timestamps typically store microsecond precision; Java `Instant` holds nanosecond precision. Passing nanoseconds that are not multiples of microseconds requires defining rounding/truncation rules before testing.
- `TIMESTAMPTZ` preserves the absolute instant without storing the original offset/zone. Therefore, do not assert “original offset unchanged” when the DB does not store it.

Tests must verify the **semantic contract**, rather than blindly applying `equals()` to every type.

## 3. Sample Schema for Running Integration Tests

PostgreSQL example:

~~~sql
CREATE TABLE payment_entries (
    id                 BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_id        UUID NOT NULL UNIQUE,
    tenant_id          BIGINT NOT NULL CHECK (tenant_id > 0),
    amount             NUMERIC(18, 2) NOT NULL CHECK (amount >= 0),
    fee                NUMERIC(18, 4),
    installment_count  INTEGER,
    settlement_date    DATE,
    submitted_at       TIMESTAMPTZ NOT NULL,
    local_cutoff       TIMESTAMP WITHOUT TIME ZONE,
    memo               TEXT,
    CHECK (
        installment_count IS NULL
        OR installment_count BETWEEN 1 AND 120
    )
);
~~~

In PostgreSQL:

- `NUMERIC(18,2)` allows **18 total digits, including 2 fractional digits**, after the engine applies scale rules. Out-of-range values fail.
- `NUMERIC(18,4)` keeps 4 decimal places, suitable for certain rates/fees yet does not carry currency itself.
- `NULL` differs from `0`. `CHECK` normally passes expressions evaluating to *unknown*, so mandatory rules need an explicit `NOT NULL`.
- `DATE` stores calendar dates; `TIMESTAMP WITHOUT TIME ZONE` stores date-time values without zone; `TIMESTAMPTZ` stores an instant under PostgreSQL semantics and formats display according to session time zone.
- Good schema constraints block certain invalid values, yet cannot enforce every domain rule such as currency or tenant permissions.

In real environments, schemas must be created via **versioned migrations** like Flyway/Liquibase or an equivalent pipeline. Test DDL must not diverge into a mock copy of production; contract tests should run against **the migrated schema** the real app uses.

## 4. Test Matrix: Normal, Boundary, Failure, and Recovery Values

A test using only one “clean” record often misses mapping bugs:

| Group | Typical Inputs | What to Verify |
| --- | --- | --- |
| Integers | `0`, `1`, `Integer.MAX_VALUE`, NULL | No silent overflow; NULL does not turn into 0 |
| Decimals | `0.00`, `1.20`, `-0.01`, max precision | Value, sign, scale, constraints, and rounding |
| Decimal exceeding schema scale | `1.234` into scale 2 column | Pre-write rejection or intentional rounding rule |
| Java `null` | Fee, count, note, optional date | Real `NULL` persisted and read back as `null` |
| Strings | `""`, spaces, Unicode, long strings | Distinguish empty/NULL; encoding intact |
| Dates | Month-end, leap year, `2024-02-29` | Exact calendar day round-trip |
| Instants | Around UTC midnight, offset `+07:00` | Instant preserved within schema precision |
| Local times | DST gap/overlap, varying zones | Do not infer instant if zone is unknown |
| Database defaults | Omitted column vs. passing NULL | Understand exact difference |
| Transactions | Commit, rollback, mid-flight failure | DB state verified from a fresh connection |
| Schema constraints | `NOT NULL`, `CHECK`, `UNIQUE` | Proper SQL error type, not swallowed by mapper |

Place **expected outcomes** directly in test fixtures rather than computing expected values via the same mapping helper under test. If `toDatabase()` is buggy and expected calls the same helper, both agree wrongly and the test still passes.

## 5. SQL NULL Is Not 0, Empty String, or a Default Value

SQL `NULL` represents missing/unknown/not-applicable values, depending on the data contract. It is **not equivalent** to Java primitive defaults, empty strings, `false`, or the Unix epoch.

~~~sql
SELECT
    NULL = NULL    AS equality_result,
    NULL IS NULL   AS is_null_result,
    COALESCE(NULL::INTEGER, 0) AS filled_zero;
~~~

In SQL, `NULL = NULL` evaluates to *unknown*, not `TRUE`. Use `IS NULL` or `IS NOT DISTINCT FROM` when comparisons must treat two NULLs as equivalent.

### Classic bug with `ResultSet.getInt()`

~~~java
int count = rs.getInt("installment_count");
// On SQL NULL, JDBC returns 0 from getInt; must check rs.wasNull().
Integer nullableCount = rs.wasNull() ? null : count;
~~~

`wasNull()` must be called **immediately after the corresponding getter**. Calling `rs.getString("memo")` first and then `wasNull()` inspects the NULL state of the later getter, not `installment_count`.

With JDBC drivers supporting typed retrieval:

~~~java
Integer count = rs.getObject("installment_count", Integer.class);
BigDecimal fee = rs.getBigDecimal("fee");
String memo = rs.getString("memo");
// These reference-type getters return null for SQL NULL.
~~~

Support for `getObject(..., Integer.class)` depends on the JDBC driver and version, so integration tests confirm it. Avoid using `Optional<Integer>` as a JPA entity field assuming every provider supports it; `Optional` fits repository lookup return types instead.

### States easily conflated

| Database | Expected Java Value | Distinct Meaning |
| --- | --- | --- |
| `fee = NULL` | `fee == null` | Fee not yet calculated / N/A |
| `fee = 0.0000` | `BigDecimal.ZERO` with DB scale | Calculated, fee is zero |
| `memo = NULL` | `null` | No note provided |
| `memo = ''` | `""` | String provided, length 0 |
| `installment_count = NULL` | `null` | Unknown |
| `installment_count = 0` | Value 0 — if schema allows | Likely invalid business data |

Turning `NULL` into `0` inside a mapper can mislead business logic—such as treating an **undetermined** fee as “free”. Applying defaults must be an explicit, tested business decision, not a JDBC getter side effect.

## 6. JDBC Tests: Passing Typed NULLs and Reading Back

When binding nullable parameters, use `setNull(index, sqlType)` or typed setters and handle nulls explicitly:

~~~java
import java.math.BigDecimal;
import java.sql.PreparedStatement;
import java.sql.Types;

// ps is a PreparedStatement for INSERT with fee at index 1.
BigDecimal fee = null;
if (fee == null) {
    ps.setNull(1, Types.NUMERIC);
} else {
    ps.setBigDecimal(1, fee);
}
~~~

Never concatenate `"NULL"` directly into SQL strings to produce “a NULL value”; that is a text literal or injection risk, not bound SQL NULL. With `PreparedStatement.setObject(index, null)`, some drivers/statements cannot infer the type when the server requires an explicit type; `setNull` makes the contract explicit.

Tests should compare **both independent states**:

~~~java
assertNull(readBackFeeFor(externalIdWithNull));
assertEquals(0, readBackFeeFor(externalIdWithZero)
        .compareTo(new BigDecimal("0.0000")));
~~~

Beyond checking `getBigDecimal() == null`, confirm the real DB actually holds `IS NULL`:

~~~sql
SELECT
    external_id,
    fee IS NULL AS fee_missing
FROM payment_entries
WHERE external_id = :externalId;
~~~

This catches mappers substituting `null` with `BigDecimal.ZERO` or vice versa. If a legacy database has a default for `fee`, tests must also distinguish **omitting the column on INSERT** (applying default) from **INSERTing NULL explicitly** (normally not triggering defaults the same way).

## 7. SQL Three-Valued Logic and `CHECK` Must Be Tested

SQL has three logical truth values: `TRUE`, `FALSE`, and `UNKNOWN`. A constraint:

~~~sql
CHECK (installment_count > 0)
~~~

**does not forbid NULL** if the column remains nullable, because comparisons with NULL yield unknown and `CHECK` does not reject unknown. If a count is mandatory:

~~~sql
installment_count INTEGER NOT NULL
    CHECK (installment_count BETWEEN 1 AND 120)
~~~

If “unknown installment count” is allowed, nullable is more accurate — provided Java preserves the unknown state.

Tests should verify all three paths:

1. `NULL` persists if the contract permits it.
2. `0` is rejected by `CHECK` if invalid.
3. `12` is accepted and read back accurately.

Also test query filters:

~~~sql
-- Wrong if trying to find all NULL values.
SELECT id FROM payment_entries WHERE fee = NULL;

-- Right when searching for NULL values.
SELECT id FROM payment_entries WHERE fee IS NULL;
~~~

A repository query using `= NULL` returns empty in production while a Java fake using `Objects.equals` returns rows, creating the illusion that all tests are fine.

## 8. Money and Exact Numbers: `BigDecimal` Instead of `double`

Monetary amounts, tax rates, and numbers requiring decimal precision should never pass through `float`/`double` without an explicit error-tolerance decision.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal correct = new BigDecimal("0.10")
        .add(new BigDecimal("0.20"));
BigDecimal risky = new BigDecimal(0.1);
BigDecimal fromText = new BigDecimal("0.1");

assertEquals(0, correct.compareTo(new BigDecimal("0.30")));
assertNotEquals(fromText, risky); // binary 0.1 is imprecise.
~~~

`new BigDecimal(0.1)` constructs the **exact decimal representation of the rounded binary double 0.1**, not the desired decimal 0.1. `BigDecimal.valueOf(double)` uses the double's canonical string form, yet if the input already went through inaccurate binary arithmetic, it cannot recover the original accounting meaning.

### Choosing scale rules at the boundary

For example, currency amounts with two decimal places:

~~~java
static BigDecimal requireExactScale2(BigDecimal amount) {
    if (amount == null || amount.signum() < 0) {
        throw new IllegalArgumentException("Invalid amount");
    }
    try {
        return amount.setScale(2, RoundingMode.UNNECESSARY);
    } catch (ArithmeticException cannotRepresent) {
        throw new IllegalArgumentException(
                "Amount cannot be represented exactly at scale 2",
                cannotRepresent);
    }
}
~~~

`RoundingMode.UNNECESSARY` rejects `1.235` when scale 2 is required, rather than silently rounding. If a tax rule permits rounding (e.g. `HALF_EVEN` or `HALF_UP`), apply it **at the defined business boundary** and test halfway ties, negatives, and signs. Never let the driver/DB round differently from Java in secret.

In PostgreSQL, `NUMERIC(p,s)` declarations can **round** inputs to the column's scale before checking ranges; value comparisons may miss this if tests only use neat numbers. Never assume every DB rejects `1.235` on `NUMERIC(18,2)` — an integration test reveals actual engine behavior.

## 9. Precision, Scale, Rounding, and Overflow

**Precision** is the total count of significant digits; **scale** is the number of fractional digits per declaration and representation. With `NUMERIC(18,2)`, values have at most 16 integer digits after applying the column's scale.

| Expected Input | What to Test | Notable Outcome |
| --- | --- | --- |
| `0.00` | Zero at scale 2 | Does not become NULL |
| `125000.10` | Normal value | Reads back 125000.10 |
| `1.2` | Different scale from client | DB may return scale 2 (`1.20`) |
| `1.234` | Exceeds scale 2 | Java may reject; DB may round per rules |
| `9999999999999999.99` | Max boundary with 16 integer digits | Confirm no overflow |
| `10000000000000000.00` | Exceeds column precision | Database typically rejects overflow |
| `-0.01` | Negative sign | `CHECK (amount >= 0)` rejects |
| `9999999999999999.999` | Rounds over range | Can overflow after rounding |

### Using `compareTo` or `equals`?

~~~java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

assertEquals(0, a.compareTo(b));  // Same numeric value.
assertNotEquals(a, b);            // Different scale.
assertEquals(1, a.scale());
assertEquals(2, b.scale());
~~~

If the contract cares only about **monetary value**, `compareTo() == 0` is usually appropriate. If DTOs/serialization or business rules require standard scale, assert **scale too** after normalization. Calling `stripTrailingZeros()` before every comparison can mask scale bugs the app needs to catch.

### Remember intermediate product sizes

`amount × exchangeRate` or `unitPrice × quantity` can produce more digits than the column width. Test multiplications at boundary values, rounding rules, and clamping/validation before persistence. `BigDecimal` does not automatically prevent values exceeding schema limits.

## 10. Mapping Integers, Booleans, Enums, and UUIDs

Not every type mismatch involves decimals. Repositories also need tests for:

| Type Pair | Risk | Needed Tests |
| --- | --- | --- |
| Java `long` ↔ SQL `BIGINT` | Overflow when cast to `int` or passed via JSON numbers | Valid min/max, out-of-range values |
| Nullable Java `Integer` ↔ SQL `INTEGER` | `getInt()` turns NULL into 0 | NULL and 0 independently |
| Java `boolean`/`Boolean` ↔ SQL `BOOLEAN` | NULL turned into false | true, false, null |
| Java `UUID` ↔ PostgreSQL `UUID` | Invalid string conversion or lossy `CHAR` storage | UUID round-trip, malformed input |
| Java enum ↔ SQL `VARCHAR`/custom enum | Renaming enum breaks reading legacy rows | Old/new/unknown values |
| Java `String` ↔ SQL `VARCHAR(n)` | Length overflow, Unicode/truncation | Boundary lengths, Vietnamese, supplementary chars |

For example, avoid persisting enums by `ordinal()` without a clear versioning contract: inserting a constant mid-list shifts older ordinals to different meanings.

~~~java
public enum PaymentStatus {
    PENDING, SETTLED, FAILED
}

// Illustrative stable name-based mapping:
String dbValue = PaymentStatus.SETTLED.name();
PaymentStatus parsed = PaymentStatus.valueOf(dbValue);
~~~

Even when storing names, renaming enums requires migrations or separate stable codes; tests must cover un-migrated historical data. JSON/BSON, array, UUID, and enum types have driver-specific behaviors across databases; never infer from one JDBC implementation that all behave alike.

## 11. Calendar Dates and Absolute Instants Are Distinct Concepts

Java's `java.time` provides types with distinct meanings:

| Java Type | Meaning | Mapping Often Considered |
| --- | --- | --- |
| `LocalDate` | Calendar date, no time/zone | SQL `DATE` |
| `LocalTime` | Time of day, no date/zone | SQL `TIME WITHOUT TIME ZONE` |
| `LocalDateTime` | Local date-time, no instant specified | SQL `TIMESTAMP WITHOUT TIME ZONE` |
| `Instant` | A point on the UTC timeline | Usually mapped via `TIMESTAMPTZ`/`OffsetDateTime` |
| `OffsetDateTime` | Date-time with a fixed offset | JDBC 4.2; commonly used for `TIMESTAMP WITH TIME ZONE` |
| `ZonedDateTime` | Date-time with ZoneId and history/DST rules | Often requires storing zone ID separately to reconstruct |
| `Duration` | Elapsed time in seconds/nanos | Not directly equivalent to calendar days or wall clocks |

For instance, settlement date `2026-11-22` does not mean `2026-11-22T00:00:00Z`. If business days are defined in `Asia/Ho_Chi_Minh`, local start-of-day corresponds to a UTC instant on **the previous calendar day**; automatically converting a `LocalDate` into UTC can shift dates in reports.

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;

LocalDate settlementDate = LocalDate.of(2026, 11, 22);
LocalDateTime localCutoff =
        LocalDateTime.of(2026, 11, 22, 17, 30);
Instant submittedAt = Instant.parse("2026-11-22T08:15:00Z");
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant startOfBusinessDay =
        settlementDate.atStartOfDay(businessZone).toInstant();
~~~

In mappings, every conversion needs explicit **zone and business-calendar policies**. Never rely on the host's `ZoneId.systemDefault()` as an invariant business source, since timezones across laptops, CI containers, and production can differ.

## 12. How `TIMESTAMPTZ` Differs from `TIMESTAMP WITHOUT TIME ZONE`

In PostgreSQL, the name `TIMESTAMP WITH TIME ZONE` or `TIMESTAMPTZ` easily misleads beginners into thinking the column preserves **the sender's timezone name**. In reality, this type represents an **absolute instant**; the engine normalizes the timestamp and formats display per session timezone on query. The original `+07:00` offset or `Asia/Ho_Chi_Minh` zone ID is not stored as a separate field.

~~~sql
-- Both representations denote the exact same instant:
SELECT
    TIMESTAMPTZ '2026-11-22 15:15:00+07' =
    TIMESTAMPTZ '2026-11-22 08:15:00+00'
        AS same_instant;

-- Never pass a zone-less string assuming it means UTC.
~~~

`TIMESTAMP WITHOUT TIME ZONE` stores only calendar/clock fields like `2026-11-22 15:15:00`. If you store a value originating in another timezone, the database **does not know** which zone it came from and cannot deduce a unique instant.

| Requirement | Suggested SQL Type | Suggested Java Type | Key Test |
| --- | --- | --- | --- |
| Request arrival timestamp | `TIMESTAMPTZ` | `Instant`/`OffsetDateTime` | Two different offsets representing the same instant |
| Local opening hours | `TIME` or `TIMESTAMP` plus separate zone ID | `LocalTime`/`LocalDateTime` + `ZoneId` | DST and zone rules |
| Birth date / accounting date | `DATE` | `LocalDate` | No date shift across timezone changes |
| Regional appointment | Local date-time + zone ID, optionally resolved instant | `ZonedDateTime` or dedicated domain type | Gaps/overlaps and zone rule changes |
| Elapsed time / TTL | Duration/deadline via instant/monotonic clock for metrics | `Duration`, `Instant` | Never mix wall clocks with elapsed time |

Example with two offsets:

~~~java
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

OffsetDateTime vietnam =
        OffsetDateTime.parse("2026-11-22T15:15:00+07:00");
OffsetDateTime utc =
        OffsetDateTime.parse("2026-11-22T08:15:00Z");

assertEquals(vietnam.toInstant(), utc.toInstant());
assertNotEquals(vietnam.getOffset(), utc.getOffset());
~~~

When testing `TIMESTAMPTZ`, compare `toInstant()` rather than asserting the driver-returned object's offset **must match** the original offset. With PostgreSQL JDBC, you can read via `getObject(column, OffsetDateTime.class)` on compatible driver versions; often the returned object carries UTC offset. Never treat that offset as proof of the user's original zone.

## 13. Temporal Precision: Java Nanoseconds vs. DB Microseconds

Java `Instant` and `LocalDateTime` store nanosecond precision, whereas PostgreSQL timestamps typically store **microsecond** resolution. For example:

~~~text
Java Instant:    2026-11-22T08:15:00.123456789Z
PostgreSQL:      microsecond-level precision
Read-back:       may be 2026-11-22T08:15:00.123457Z
                 depending on engine/driver rounding.
~~~

Consequently, `assertEquals(inputInstant, readBackInstant)` can legitimately fail when the input has sub-microsecond nanoseconds unrepresentable in the column. Pick one of two contracts:

1. **Normalize before persisting** to microseconds with an explicit rule, then test **exact** round-trip of the normalized value.
2. **Allow documented resolution tolerance** and assert within bounds, without masking multi-hour shifts behind overly wide tolerances.

Example input already aligned to microseconds:

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant input =
        Instant.parse("2026-11-22T08:15:00.123456Z");
assertEquals(input, input.truncatedTo(ChronoUnit.MICROS));
~~~

If using option 1, standardize **truncate vs. round**, and apply it before hashing payloads/idempotency or writing history. Do not truncate timestamps down to seconds just to make tests pass if business logic needs higher resolution.

### Warning about default timezones

With `java.sql.Timestamp`, `Calendar`, `java.util.Date`, or legacy types, JDBC/ORM overloads may apply JVM/session timezones according to specific rules. `java.time` APIs via JDBC 4.2 express intent more clearly, yet still require testing against the **specific driver**, `hibernate.jdbc.time_zone` if using Hibernate, DB session timezone, and actual column type. Do not set one UTC config and assume all date/time fields become instants; `LocalDate` and `LocalDateTime` retain their distinct semantics.

## 14. Testing Daylight Saving Time, Calendars, and Non-Existent Hours

In some timezones, local clocks **skip forward an hour** in spring (*DST gap*) and **repeat an hour** in autumn (*DST overlap*). A `LocalDateTime` may not exist or may map to two distinct instants.

Example in 2026 for `America/New_York`:

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("America/New_York");

LocalDateTime missing =
        LocalDateTime.of(2026, 3, 8, 2, 30);
LocalDateTime repeated =
        LocalDateTime.of(2026, 11, 1, 1, 30);

assertTrue(zone.getRules()
        .getValidOffsets(missing).isEmpty());
assertEquals(2, zone.getRules()
        .getValidOffsets(repeated).size());
~~~

A `TIMESTAMP WITHOUT TIME ZONE` column stores both values as syntactically valid local date-times, yet lacks **enough information** to determine the instant for a New York appointment. When Java uses `atZone(zone)` to resolve gaps/overlaps, it applies adjustment/offset defaults that you must understand and test; never assume it throws automatically on non-existent times.

If business logic needs an exact point in time, store:

- The user-entered local date-time.
- The IANA Zone ID such as `America/New_York`.
- The policy for choosing offsets on overlaps and handling gaps.
- The resolved instant, when precise scheduling execution is needed.

Also test: leap day `2024-02-29`, month-end dates, UTC/local New Year boundaries, due-date arithmetic, long-term calendars, banking calendars, and zones without DST. **Never assume every day has exactly 24 hours** in all timezones.

## 15. A JUnit 5 + Testcontainers + PostgreSQL Integration Test

A real test starts PostgreSQL in a test environment, applies controlled schemas, writes via JDBC, and reads back with a separate connection. Example using **JUnit Jupiter**, **Testcontainers**, and the **PostgreSQL JDBC Driver**.

Libraries must be present on the test runtime (e.g. `org.junit.jupiter`, `org.testcontainers:junit-jupiter`, `org.testcontainers:postgresql`, `org.postgresql:postgresql` at project-managed versions). Exact dependency coordinates vary across Testcontainers versions, so follow your project's BOM/version catalog and compatibility docs. Testcontainers requires a working container runtime locally/in CI.

**Self-contained illustrative example, creating no production data:**

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Types;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.util.UUID;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PaymentMappingIT {
    @Container
    static final PostgreSQLContainer<?> db =
            new PostgreSQLContainer<>("postgres:16-alpine");

    private static Connection connect() throws SQLException {
        return DriverManager.getConnection(
                db.getJdbcUrl(), db.getUsername(), db.getPassword());
    }

    @BeforeAll
    static void createSchema() throws SQLException {
        try (Connection c = connect();
             Statement s = c.createStatement()) {
            s.execute("""
                CREATE TABLE payment_entries (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    external_id UUID NOT NULL UNIQUE,
                    tenant_id BIGINT NOT NULL CHECK (tenant_id > 0),
                    amount NUMERIC(18,2) NOT NULL CHECK (amount >= 0),
                    fee NUMERIC(18,4),
                    installment_count INTEGER,
                    settlement_date DATE,
                    submitted_at TIMESTAMPTZ NOT NULL,
                    local_cutoff TIMESTAMP WITHOUT TIME ZONE,
                    memo TEXT,
                    CHECK (installment_count IS NULL OR
                           installment_count BETWEEN 1 AND 120)
                )
                """);
        }
    }

    @Test
    void roundTripPreservesNullDecimalAndInstant() throws SQLException {
        UUID id = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000.10");
        LocalDate day = LocalDate.of(2026, 11, 22);
        LocalDateTime cutoff =
                LocalDateTime.of(2026, 11, 22, 17, 30);
        OffsetDateTime submitted = OffsetDateTime.parse(
                "2026-11-22T15:15:00.123456+07:00");

        // INSERT autocommits; a fresh connection verifies committed data.
        try (Connection c = connect();
             PreparedStatement ps = c.prepareStatement("""
                INSERT INTO payment_entries (
                    external_id, tenant_id, amount, fee,
                    installment_count, settlement_date,
                    submitted_at, local_cutoff, memo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """)) {
            ps.setObject(1, id);
            ps.setLong(2, 501L);
            ps.setBigDecimal(3, amount);
            ps.setNull(4, Types.NUMERIC);
            ps.setNull(5, Types.INTEGER);
            ps.setObject(6, day);
            ps.setObject(7, submitted);
            ps.setObject(8, cutoff);
            ps.setString(9, ""); // Empty string differs from NULL.
            assertEquals(1, ps.executeUpdate());
        }

        try (Connection c = connect();
             PreparedStatement ps = c.prepareStatement("""
                SELECT amount, fee, installment_count,
                       settlement_date, submitted_at,
                       local_cutoff, memo
                FROM payment_entries
                WHERE external_id = ? AND tenant_id = ?
                """)) {
            ps.setObject(1, id);
            ps.setLong(2, 501L);
            try (ResultSet rs = ps.executeQuery()) {
                assertTrue(rs.next());
                assertEquals(0,
                        rs.getBigDecimal("amount").compareTo(amount));
                assertEquals(2, rs.getBigDecimal("amount").scale());
                assertNull(rs.getBigDecimal("fee"));

                // getInt returns 0 for SQL NULL; check wasNull immediately.
                assertEquals(0, rs.getInt("installment_count"));
                assertTrue(rs.wasNull());

                assertEquals(day,
                        rs.getObject("settlement_date", LocalDate.class));
                assertEquals(submitted.toInstant(),
                        rs.getObject("submitted_at",
                                OffsetDateTime.class).toInstant());
                assertEquals(cutoff,
                        rs.getObject("local_cutoff",
                                LocalDateTime.class));
                assertEquals("", rs.getString("memo"));
                assertFalse(rs.next());
            }
        }
    }
}
~~~

**Why does this test catch bugs that mocks miss?**

- Writes via PostgreSQL JDBC into real `NUMERIC`/`TIMESTAMPTZ` columns, not just holding Java objects in RAM.
- Verifies `NULL` independently of zero.
- Verifies `BigDecimal` scale and value.
- Input timestamp carries `+07:00` offset, yet comparison uses **Instant** rather than offset.
- `LocalDate` and `LocalDateTime` are compared per their type semantics.
- Empty string returns `""`, not `NULL`.
- Uses two connections: data is read via a fresh connection after the autocommitted INSERT.

**Limitations:** this is an illustrative test, not a full application suite. To test the production adapter, replace direct INSERT/SELECT calls with real Repository calls and inspect DB state. Schema creation in `@BeforeAll` should be replaced with real migrations. Pick a PostgreSQL image matching production's version; a single test container does not automatically represent production cluster topologies, replication, RLS, or extensions.

## 16. Testing Constraints, Overflow, and Rounding Differences Between Java and DB

A complete suite must verify that **invalid data is rejected** rather than silently lost or distorted:

~~~sql
-- PostgreSQL probe in a TEST environment:
CREATE TEMP TABLE decimal_probe (
    amount NUMERIC(5,2) NOT NULL
);

-- Verify engine rounding at boundaries:
INSERT INTO decimal_probe(amount) VALUES (1.235), (-1.235);
SELECT amount FROM decimal_probe ORDER BY amount;

-- NUMERIC(5,2) allows at most 3 integer digits:
-- The statement below must fail due to out-of-range overflow.
INSERT INTO decimal_probe(amount) VALUES (1000.00);
~~~

In PostgreSQL, `NUMERIC` with positive scale generally rounds ties **away from zero**, differing from `HALF_EVEN` used in some accounting calculations. Therefore, if a business rule mandates `HALF_EVEN`, letting the engine round automatically yields different results. **Normalize/validate in Java before persisting**, then verify the DB does not alter data meaning.

A Java test can proactively reject unsuitable inputs:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

assertThrows(ArithmeticException.class, () ->
        new BigDecimal("1.235")
                .setScale(2, RoundingMode.UNNECESSARY));

assertEquals(new BigDecimal("1.24"),
        new BigDecimal("1.235")
                .setScale(2, RoundingMode.HALF_UP));

assertEquals(new BigDecimal("1.24"),
        new BigDecimal("1.245")
                .setScale(2, RoundingMode.HALF_EVEN));
~~~

Constraint tests also need SQLSTATE/exceptions:

- `23502`: `NOT NULL` violation in PostgreSQL.
- `23505`: unique constraint violation.
- `23514`: check constraint violation.
- `22003`: numeric value out of range when exceeding precision.

**Never assert merely any exception.** Checking SQLSTATE or driver error types (preserving causes) separates invalid data from connection drops. After an SQL error inside a PostgreSQL transaction, the transaction enters an aborted state and must **ROLLBACK** before running other queries; a test must not keep using a failed transaction and mistake subsequent errors for mapping bugs.

### Do not guess behavior of other DBs

MySQL, Oracle, SQL Server, and SQLite can differ from PostgreSQL on decimal types, strict modes, implicit casts, enums, timezones, and constraint errors. Real-backend tests are mandatory whenever those characteristics can affect correctness.

## 17. Testing Across Different Timezones and Avoiding CI Machine Dependency

To detect code accidentally relying on default timezones, do not run tests solely on one laptop. With PostgreSQL, use **two connections with different session timezones**:

~~~sql
-- Connection A:
SET TIME ZONE 'UTC';
SELECT submitted_at FROM payment_entries
WHERE external_id = :id;

-- Connection B:
SET TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT submitted_at FROM payment_entries
WHERE external_id = :id;
~~~

Display text for `TIMESTAMPTZ` may differ, yet **represents the same instant** when read via semantically rich types. Assert:

- `OffsetDateTime.toInstant()` from both connections are equal.
- `LocalDate` for `DATE` remains the exact calendar day.
- `LocalDateTime` for `TIMESTAMP WITHOUT TIME ZONE` keeps the exact date/time fields without shifting to UTC.
- No code calls `ZoneId.systemDefault()` without policy if the domain requires a stable zone.

In Java test suites, configure JVM timezone at **isolated test-process level** instead of calling `TimeZone.setDefault(...)` across parallel tests. Default timezone is global process state; mutating it during concurrent tests causes flakiness and breaks unrelated assertions.

Timezone tests should be **independent of host timezone**, passing explicit `ZoneId` and `OffsetDateTime` in inputs/expectations; only tests explicitly targeting default-timezone behavior should alter environment settings.

## 18. ORM/JPA: `flush` Is Not `commit` and Entity Cache Can Mask Bugs

With JPA/Hibernate, there is an additional persistence context layer. If a test runs:

~~~java
entityManager.persist(payment);
PaymentEntity again = entityManager.find(
        PaymentEntity.class, payment.getId());
assertEquals(payment.getAmount(), again.getAmount());
~~~

it can read back **the exact same managed instance from the first-level cache**, bypassing the database altogether. A green test **does not prove** round-trip mapping.

A better test for that purpose:

~~~java
entityManager.persist(payment);
entityManager.flush();  // Send required SQL to DB.
entityManager.clear();  // Evict old managed entity.

PaymentEntity reloaded = entityManager.find(
        PaymentEntity.class, payment.getId());
assertEquals(0, reloaded.getAmount()
        .compareTo(new BigDecimal("125000.10")));
~~~

Yet `flush()` **is still not commit**. The code above runs inside one transaction, so it does not prove another connection sees the committed value. When the requirement is “durably persisted and readable by subsequent requests”, perform a **real commit**, open a new transaction/persistence context, and verify per database isolation.

### Mapping metadata does not update the schema automatically

For example:

~~~java
@Column(name = "amount", nullable = false,
        precision = 18, scale = 2)
private BigDecimal amount;

@Column(name = "submitted_at", nullable = false)
private Instant submittedAt;
~~~

`@Column(precision=18, scale=2)` describes mapping/DDL metadata, **not a guarantee** that the production schema was migrated. If the real DB still uses `DOUBLE PRECISION` or `NUMERIC(10,0)`, tests running against ORM auto-generated schemas pass while production breaks.

JPA tests should check:

- Real schemas and migrations matching annotations/converters.
- `AttributeConverter`, enums, JSON mappings, booleans/UUIDs, and null handling.
- Flush/clear/reload plus reading in a fresh transaction post-commit.
- Whether defaults/triggers/generated columns mutate values without refreshing the persistence context.
- Read-only vs. write paths, transaction rollbacks, and optimistic locking if used.

One way to verify migrations is configuring tests **not to auto-create schemas from entities**, applying production migrations to the DB container, and running the repository/ORM suite against the migrated schema.

## 19. Mapping Bugs Hidden at Serialization and API Boundaries

Not every bug appears in SQL. Sometimes the database saves properly yet data gets distorted across HTTP/JSON:

~~~text
JSON request -> Java DTO -> Domain -> JDBC -> Database
    Database -> JDBC -> Domain -> JSON response
~~~

Examples:

- Large JSON numbers lose precision in JavaScript clients using `Number` past safe integer bounds; APIs may need to represent IDs/decimals as **strings** per contract.
- Jackson or converters may deserialize monetary numbers through `double` before constructing `BigDecimal`, losing precision.
- Missing JSON field, JSON `null`, and value `0` are three distinct inputs that can mean different things in PATCH.
- API timestamps may parse strings **without offsets**, applying environment-dependent default zones.
- Serialization may change scale from `1.20` to `1.2`, breaking client contracts despite equal numeric value.
- Different Unicode normalization/collation can affect string comparisons, unique keys, or sorting.

Hence add **API contract tests** alongside persistence integration tests:

~~~json
{
  "amount": "125000.10",
  "settlementDate": "2026-11-22",
  "submittedAt": "2026-11-22T08:15:00.123456Z",
  "fee": null
}
~~~

The JSON above is **one contract option**. If an API uses JSON numbers for `amount`, explicitly document client compatibility limits and test precision end-to-end. Never assume JSON decimal text, Java `BigDecimal`, and database money types are automatically equivalent without defining scale and currency rules.

## 20. Migrating Legacy Data: Testing Before and After Type Changes

During schema evolution, stored data may hold older types or semantics:

~~~text
legacy.amount_string = "1,250.50"    (input source format)
new.amount            = NUMERIC(18,2)

legacy.created_at     = zoneless TIMESTAMP
new.created_at        = TIMESTAMPTZ
~~~

You cannot cast `TIMESTAMP` to `TIMESTAMPTZ` without knowing the historical data's timezone meaning. PostgreSQL interprets zoneless timestamps using session timezone during casts, shifting timestamps if the session zone is wrong.

A migration requires:

1. **Analyze legacy data:** are there NULLs, malformed strings, out-of-precision numbers, ambiguous date-times?
2. **Define conversion rules:** decimal separators, rounding modes, historical timezones, invalid input handling.
3. **Add compatible new columns:** allow new writers to write properly without forcing old readers to break immediately.
4. **Controlled backfill:** batched, idempotent, CAS/versioned to avoid overwriting concurrent writers.
5. **Test both states:** pre-migration and post-migration data, including intentionally malformed values.
6. **Reconcile:** total amounts, record counts, NULL ratios, distribution by day/tenant, and mismatches.
7. **Tighten constraints after validation:** add stronger `NOT NULL`/`CHECK` only once writers and legacy rows satisfy them.

### Migration tests must include historical data fixtures

If tests only create new records from Java post-migration, they miss legacy rows like `" 1250,5 "`, `"NaN"`, offset-less timestamps, or epoch-stored birthdates. Build a **pre-migration** fixture, apply migrations, and verify records either convert accurately or get flagged for remediation — never assign arbitrary defaults just to make every row pass.

Watch out: aligning column types is insufficient if **data meaning** changed. A `NULL` that meant “fee not yet calculated” must never be blindly turned into “0 currency units” merely to satisfy a new `NOT NULL`.

## 21. Testing Transactions, Concurrency, and Post-Commit Visibility

A mapping test can accidentally inspect data only inside an uncommitted transaction. To prove the real persistence path:

~~~mermaid
sequenceDiagram
    participant W as Writer connection
    participant DB as Database
    participant R as Reader connection
    W->>DB: BEGIN; INSERT payment
    W->>DB: COMMIT
    DB-->>W: Commit acknowledged
    R->>DB: SELECT payment
    DB-->>R: Committed data per isolation
~~~

With PostgreSQL, a test can:

- Open transaction A, write amount and nullable fields.
- Before commit, verify queries on connection B under appropriate isolation **do not dirty-read uncommitted writes**.
- Commit A and verify B in a **fresh read transaction** sees the data.
- Try rolling back A and verify no committed record exists.
- Test two concurrent writers updating fields requiring CAS/versioning to avoid lost updates.
- Test one writer writing `NULL` or invalid values while another transaction reads, ensuring mappings and constraints hold.

Never use random `sleep` calls to trigger races. For concurrency tests, use two independent connections/transactions, `CountDownLatch` or barriers to coordinate ordering, timeouts to avoid hangs, and safe cleanup.

**One limit to remember:** a “read-after-commit” test on primary does not prove a read replica is always fresh. If the app uses replicas, caches, CDC, or search indexes, add dedicated consistency/replication-lag tests and document which read path serves business decisions.

## 22. Organizing the Test Suite in CI and Avoiding Flaky Tests

A persistence testing pipeline can be layered:

| Layer | Target | When to Run |
| --- | --- | --- |
| Pure domain/converter unit tests | Validation, decimal rounding, timezone rules | Every commit |
| JDBC/JPA integration tests on real DB | SQL types, NULL, constraints, drivers, ORM mappings | Every PR or nightly per cost |
| Migration compatibility tests | Schema and historical data post-migration | When migrations/schemas change |
| Repository contract tests | Uniform read/write semantics across adapters and supported backends | When changing adapters/drivers |
| Concurrency/fault-injection tests | Commit/rollback, CAS, duplicates, timeouts | Key PRs and scheduled runs |
| API end-to-end tests | JSON request/response, auth, tenant scope, timezones | Release gates and critical flows |

Principles for reliable tests:

1. **Matching database family and version:** never swap H2/SQLite for PostgreSQL on PostgreSQL-specific `NUMERIC`, `TIMESTAMPTZ`, JSONB, RLS, or SQLSTATE behavior.
2. **Real schema:** run migrations rather than auto-creating a schema different from production.
3. **Isolated test data:** generate unique IDs, separate schemas/databases, or clean up; never depend on test ordering.
4. **Deterministic clocks/timezones:** inject clocks in domain, use explicit offsets/instants; run JVM-timezone-mutating tests in isolated processes.
5. **Explicit transactions:** commit when testing commits; verify rollbacks from a separate connection.
6. **Never swallow errors:** never map SQL exceptions to `Optional.empty()` causing tests to mistake failures for “no data”.
7. **No production dependencies:** use dedicated test containers and secrets; never point JDBC URLs to production.
8. **Collect failure evidence:** SQLSTATE, column types, driver/DB versions, expected/actual (masking sensitive values), never logging passwords or PII.

With Postgres Testcontainers, match CI's PostgreSQL major version to production, run migrations and fixtures, and use **the application's actual DataSource/Repository code** where possible. Never hardcode legacy driver quirks and upgrade without a regression suite.

## 23. Capstone Exercise: Money and Date Bugs in Production

A Java system receives a request:

~~~json
{
  "externalId": "85f8cae5-9ea0-4ae2-899f-80483c87b1b0",
  "amount": "1.235",
  "fee": null,
  "installmentCount": null,
  "settlementDate": "2026-11-22",
  "submittedAt": "2026-11-22T15:15:00.123456+07:00",
  "localCutoff": "2026-11-22T17:30:00"
}
~~~

Database columns: `amount NUMERIC(18,2) NOT NULL`, `fee NUMERIC(18,4) NULL`, `installment_count INTEGER NULL`, `settlement_date DATE`, `submitted_at TIMESTAMPTZ`, `local_cutoff TIMESTAMP WITHOUT TIME ZONE`. Legacy code does:

~~~java
double amount = Double.parseDouble(request.amount());
ps.setDouble(1, amount);

int fee = rs.getInt("installment_count");
Instant when = rs.getTimestamp("submitted_at")
        .toLocalDateTime()
        .atZone(ZoneId.systemDefault())
        .toInstant();
~~~

**Questions:**

1. Why is `double` unsafe for storing decimal money amounts?
2. Does `"1.235"` satisfy a scale-2 monetary contract? If not, handle upfront or rely on DB rounding?
3. When `installment_count` is SQL `NULL`, what does `getInt()` return and what must be checked?
4. Why can `Timestamp → LocalDateTime → systemDefault()` produce the wrong instant?
5. For `submittedAt` with offset `+07:00`, what should be asserted after a `TIMESTAMPTZ` round-trip?
6. Can an instant be deduced from `localCutoff=2026-11-22T17:30:00` without knowing the timezone?
7. If a JPA test only calls `persist()` then `find()` in the same persistence context, has it verified a real round-trip?
8. Propose tests for `NULL`/zero, `NUMERIC` overflow, microsecond timestamps, session timezones, and rollback.

### Solution hints

- (1) Binary floating point cannot represent all decimal fractions exactly; parse `BigDecimal` from controlled strings.
- (2) If the contract mandates exact scale 2, use `setScale(2, UNNECESSARY)` to reject or apply a business-approved rounding mode; never depend silently on the engine.
- (3) `getInt()` returns `0` for `NULL`; call `wasNull()` immediately after the getter or use typed `getObject()` with wrapper types.
- (4) `LocalDateTime` strips instant semantics; `systemDefault()` varies across laptops and CI/production. Read `OffsetDateTime` and call `toInstant()`.
- (5) Compare instants, not original offsets. The input has exact 6 fractional digits matching PostgreSQL microseconds.
- (6) No. A zone ID and DST/invalid-hour rules are needed to resolve a schedule into an instant.
- (7) No. Must flush/clear then reload, and test commit in a fresh transaction when proving durability.
- (8) Write integration tests with a real DB, separate inputs per case, checking SQLSTATEs and committed data—not mocks alone.

## 24. Checklist Before Declaring Persistence Mapping Correct

1. **Schema:** SQL types, precision/scale, nullability, defaults, constraints, and indexes match the domain contract.
2. **Java types:** use `BigDecimal` for exact decimals, wrappers for nullables, `java.time` matching semantics.
3. **Nulls:** distinguish `NULL`, zero, false, empty strings, missing fields; check `wasNull()` or typed getters.
4. **Decimals:** test normal values, min/max, overflow, scale, rounding, and arithmetic ordering.
5. **Date/time:** separate DATE, zoneless TIMESTAMP, and TIMESTAMPTZ; never assume original offsets are stored if the DB drops them.
6. **Resolution:** define nanosecond/microsecond/second handling and test per rounding or normalization rules.
7. **Timezones:** test UTC and at least one other timezone, midnight boundaries, and DST gaps/overlaps where relevant.
8. **Driver/ORM:** verify driver versions, JDBC typed getters/setters, JPA converters, persistence contexts, and caches.
9. **Round-trip:** write, commit, read back from a fresh connection/transaction; never compare RAM objects alone.
10. **Errors:** assert NOT NULL/CHECK/UNIQUE/overflow with right SQLSTATEs and post-failure rollback.
11. **Migrations:** test historical data and migrated schemas, not only newly created records.
12. **API boundary:** JSON/serialization preserves precision, timezones, and null state.
13. **Concurrency:** mappings remain valid under two-transaction reads/writes and optimistic locking.
14. **Security:** tests use runtime roles, tenant scopes, and isolated test DBs; never log credentials/PII.
15. **CI:** repeatable, stable, data-isolated, matching backend versions, independent of runner host timezone.

**Conclusion:** Persistence mapping is a **semantic** contract, not merely syntax translation between Java and SQL. For durable and accurate data, test that **null differs from zero**, **exact decimals differ from floating point**, **Instants differ from local date-times**, and **round-trips through a real database differ from in-memory fake repositories**. Combining domain, JDBC/JPA, schema/migration, commit, and API contract tests catches monetary, temporal, and missing-data bugs before they reach operations.
