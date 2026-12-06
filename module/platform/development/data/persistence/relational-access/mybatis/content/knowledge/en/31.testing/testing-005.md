# Testing Nulls, Enums, Exact Numbers, and Date/Time Data

A Mapper can read basic IDs and strings properly while still losing the distinction of null, mis-mapping enum codes, rounding monetary values, or shifting instants when timezones change. These bugs usually sit at the boundary between Java types, `ParameterMapping`, `TypeHandler`, the JDBC driver, and database column types.

Tests should define the data contract first, then verify both writes and reads against an appropriate database. A single round-trip test is not always enough: two symmetrically wrong conversions can still produce the original Java value while storing an invalid database representation.

## 1. Define data types and expected semantics

Example using PostgreSQL with a test table:

```sql
CREATE TABLE type_sample (
    id BIGINT PRIMARY KEY,
    optional_count INTEGER,
    memo TEXT,
    status_code VARCHAR(16),
    amount NUMERIC(19, 4) NOT NULL,
    business_date DATE NOT NULL,
    local_created_at TIMESTAMP(6) WITHOUT TIME ZONE NOT NULL,
    occurred_at TIMESTAMP(6) WITH TIME ZONE NOT NULL
);
```

Java contract:

| Property | Java type | Contract to prove |
|---|---|---|
| `optionalCount` | `Integer` | SQL NULL is distinct from 0 |
| `memo` | `String` | SQL NULL is distinct from empty string per chosen model |
| `status` | `PaymentStatus` | Stable business code, null has clear meaning |
| `amount` | `BigDecimal` | Exact value, scale up to 4 per contract |
| `businessDate` | `LocalDate` | Calendar date, never shifts by timezone |
| `localCreatedAt` | `LocalDateTime` | Local date-time, does not implicitly represent an instant |
| `occurredAt` | `OffsetDateTime` | Represents an instant; check by instant if that is the intended meaning |

The sample table intentionally allows null on the enum to test that path. If business rules require a mandatory status, the real schema needs a matching constraint and tests must verify null is rejected at the right boundary.

Specific types and syntax depend on the database. A substitute engine may not share the same types, precision, or driver return types.

## 2. Mappers and mappings should be sufficiently explicit

Assume `TypeSample` is a JavaBean with the properties in the table above plus `id`, with matching getters and setters:

```java
public interface TypeSampleMapper {
    int insert(@Param("sample") TypeSample sample);

    TypeSample findById(@Param("id") long id);
}
```

The XML namespace must be the actual fully qualified interface name. Example:

```xml
<mapper namespace="com.example.testing.TypeSampleMapper">
  <resultMap id="sample" type="com.example.testing.TypeSample">
    <id property="id" column="id"/>
    <result property="optionalCount" column="optional_count"/>
    <result property="memo" column="memo"/>
    <result property="status" column="status_code"
            typeHandler="com.example.testing.PaymentStatusTypeHandler"/>
    <result property="amount" column="amount"/>
    <result property="businessDate" column="business_date"/>
    <result property="localCreatedAt" column="local_created_at"/>
    <result property="occurredAt" column="occurred_at"/>
  </resultMap>

  <insert id="insert">
    INSERT INTO type_sample (
      id, optional_count, memo, status_code, amount,
      business_date, local_created_at, occurred_at
    ) VALUES (
      #{sample.id},
      #{sample.optionalCount, jdbcType=INTEGER},
      #{sample.memo, jdbcType=VARCHAR},
      #{sample.status, jdbcType=VARCHAR,
        typeHandler=com.example.testing.PaymentStatusTypeHandler},
      #{sample.amount, jdbcType=NUMERIC},
      #{sample.businessDate, jdbcType=DATE},
      #{sample.localCreatedAt, jdbcType=TIMESTAMP},
      #{sample.occurredAt, jdbcType=TIMESTAMP_WITH_TIMEZONE}
    )
  </insert>

  <select id="findById" resultMap="sample">
    SELECT id, optional_count, memo, status_code, amount,
           business_date, local_created_at, occurred_at
    FROM type_sample
    WHERE id = #{id}
  </select>
</mapper>
```

The example assumes a MyBatis version and JDBC driver that support the Java time types used. Do not add a custom handler just because date/time types are present; first determine built-in handlers and actual driver behavior.

The tests below are scenario templates for an integration fixture that loads the real mapper, runs the schema, and isolates data across tests. `validSample(id)` represents a helper creating a valid row with all required fields; each test overrides the values being verified.

## 3. Null: verify preservation of meaning, not just absence of exceptions

### 3.1. Write path

```java
@Test
void writesSqlNullInsteadOfAJavaDefaultValue() {
    TypeSample input = validSample(42L);
    input.setOptionalCount(null);
    input.setMemo(null);
    input.setStatus(null);

    mapper.insert(input);

    assertEquals(
        Integer.valueOf(1),
        jdbc.queryForObject(
            "SELECT COUNT(*) FROM type_sample "
                + "WHERE id = ? "
                + "AND optional_count IS NULL "
                + "AND memo IS NULL "
                + "AND status_code IS NULL",
            Integer.class,
            42L
        )
    );
}
```

Inspecting stored state via JDBC proves the value is genuinely SQL NULL rather than only checking a returned Java object.

### 3.2. Read path

Prepare a row containing nulls via SQL fixture or JDBC, then read through the mapper and assert:

```java
assertNull(actual.getOptionalCount());
assertNull(actual.getMemo());
assertNull(actual.getStatus());
```

Also write separate tests for `optionalCount = 0` and `memo = ""`. If both null and 0 become 0 in Java, data has lost part of its meaning.

For nullable columns, `Integer` is usually preferable to `int` when the application needs to preserve that distinction. A primitive cannot represent null. Configuration settings around null setters do not give a primitive the ability to hold null either.

### 3.3. JDBC type when binding null

A null value has no runtime class for the driver to infer in the same way as a non-null value. MyBatis has rules and `jdbcTypeForNull` configuration, yet driver acceptance can vary.

When the column and context are known, declaring `jdbcType` explicitly on nullable parameters makes the contract clearer. Run tests on the target driver to catch bugs a lightweight database might not reproduce.

### 3.4. Null in conditions other than standard equality

A clause:

```sql
WHERE memo = ?
```

with a null parameter is not equivalent to `memo IS NULL` under standard SQL semantics.

Define clearly what the API wants:

- Null means do not filter by memo.
- Null means find rows whose memo is SQL NULL.
- Null is invalid input.

If a method is defined as exact-match on memo where null means `IS NULL`, branch the SQL accordingly. Do not overload a single null value to mean both "no filter provided" and "filter for null values" without an explicit discriminator.

### 3.5. Column nulls vs. no matching row

Tests should select a non-null ID to distinguish an existing row with null properties from a query returning no rows. If every column of a result row is null, how MyBatis constructs the object can depend on configuration and mapping style.

Similarly, aggregates like `SUM` over an empty set can return null; they do not automatically equal 0. If using `COALESCE`, test that exact contract.

## 4. Enums: test stored codes and behavior on unknown codes

Suppose the business codes to store are `P`, `S`, `C`:

```java
public enum PaymentStatus {
    PENDING("P"),
    SETTLED("S"),
    CANCELLED("C");

    private final String code;

    PaymentStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }

    public static PaymentStatus fromCode(String code) {
        for (PaymentStatus value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        throw new IllegalArgumentException("Unsupported payment status code");
    }
}
```

Do not assume standard enum handlers know about a `code` property. Mapping enums by name vs. by ordinal are also two distinct choices; custom business codes must be configured explicitly.

An illustrative handler:

```java
package com.example.testing;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public class PaymentStatusTypeHandler
        extends BaseTypeHandler<PaymentStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            PaymentStatus value,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, value.getCode());
    }

    @Override
    public PaymentStatus getNullableResult(
            ResultSet resultSet,
            String columnName) throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public PaymentStatus getNullableResult(
            ResultSet resultSet,
            int columnIndex) throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public PaymentStatus getNullableResult(
            CallableStatement statement,
            int columnIndex) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private PaymentStatus decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }
        try {
            return PaymentStatus.fromCode(code);
        } catch (IllegalArgumentException error) {
            throw new SQLException(
                "Unsupported payment status code",
                "22000",
                error
            );
        }
    }
}
```

The XML specifies the handler explicitly in both directions. If using package scanning or default handlers instead of explicit references, tests must prove the registration actually takes effect.

### Essential enum matrix

| Scenario | What must be proved |
|---|---|
| Write each enum value | Database stores exact `P`, `S`, `C`, not unexpected names or ordinals |
| Read each valid code seeded via JDBC | Java receives the matching enum |
| Null if column allows | Java receives null, does not default to a valid status |
| Unknown code | Fails or returns UNKNOWN per chosen policy |
| Empty string or different case | Handled per contract, not silently normalized |

Write and read tests should have independent checks. If you only write PENDING with a handler and read it back with the same handler, an incorrect storage convention can be masked by the inverse conversion.

Do not use ordinals just to save a mapping: reordering enum constants can change the meaning of stored data. If the system intentionally uses ordinals, guard that contract and verify upgrade compatibility.

If the schema has a CHECK constraint or database enum type preventing unknown codes from being inserted, test the constraint rejection at the database layer and test the handler's unknown-code path in an appropriate fixture. Never disable production constraints just to force an unknown-code read test through.

## 5. Exact numbers: BigDecimal and NUMERIC need a scale contract

### 5.1. Construct test data properly

Use:

```java
new BigDecimal("0.1")
```

instead of constructing from `double` when the goal is an exact decimal value. If the input already carries binary floating-point error, the test may be verifying a different value than intended.

With `NUMERIC(19, 4)`, test:

- 0 and negative values if business rules allow them.
- Fractional values not exactly representable in binary floating point.
- Values near precision limits.
- Values with exactly 4 fractional digits.
- Values with more than 4 fractional digits.
- Values exceeding integer-digit capacity.

Useful test values:

```text
0.0000
0.1000
-12.3456
123456789012345.6789
999999999999999.9999
```

The last value has 15 integer digits and 4 fractional digits, fitting the example's limit. `1000000000000000.0000` exceeds the integer digits allowed for that type.

### 5.2. equals and compareTo test two different things

```java
new BigDecimal("10.20").equals(new BigDecimal("10.2000"))
```

returns false because the scales differ. If the contract cares only about numeric value:

```java
assertEquals(0, expected.compareTo(actual));
```

If the storage or API contract also requires a specific scale, assert scale separately:

```java
assertEquals(4, actual.scale());
```

Do not replace every comparison with `compareTo` and ignore scale when scale itself is part of a currency or formatting convention.

### 5.3. Extra fractional digits: reject or round?

In PostgreSQL, writing into a NUMERIC column with declared scale can round the value to that scale. Do not assume the database always throws an error when input has more fractional digits.

If the application requires no precision loss, you can validate before calling the mapper:

```java
BigDecimal normalized = value.setScale(4, RoundingMode.UNNECESSARY);
```

A value like `1.23456` will not pass silently under this rule. However, that is a Java-layer check; another call site reaching the mapper directly can still trigger database rounding.

If business logic permits rounding, pick an explicit rounding mode and test midpoint, negative, and positive values. Do not let the driver or database accidentally become the place deciding unstated financial rules.

### 5.4. Verify stored representation independently

After inserting via the mapper, read `amount` directly as a JDBC `BigDecimal` and compare against expectations. Then test the reverse direction: seed numbers via JDBC and read through the mapper.

A broken path like converting `BigDecimal` through `double` may only appear on large values or many digits. Fixtures using only `1.00` and `2.00` easily miss this bug.

## 6. Dates and times: define semantics before choosing assertions

### LocalDate

`LocalDate` describes a calendar date. Useful tests include leap days, month ends, and year boundaries. Do not turn a business date into midnight UTC if the contract does not ask for an instant.

### LocalDateTime

`LocalDateTime` carries no timezone or offset. It fits a local wall-clock timestamp when business logic truly wants to preserve those exact date/time fields.

Do not test it by converting via the default timezone and treating an instant as the original meaning. Two test runs in two different timezones could end up asking different questions.

### Instant or OffsetDateTime

If data represents an event occurring at a point in time, preserve the instant. Example:

```text
2026-11-28T10:00:00+07:00
2026-11-28T03:00:00Z
```

are the same instant.

With PostgreSQL `TIMESTAMP WITH TIME ZONE`, do not assume the original offset or zone name is stored verbatim as an attribute. If you need to know the user originally selected `Asia/Ho_Chi_Minh` or another zone, you may need a separate column by design.

If the contract only preserves the instant, compare:

```java
assertEquals(expected.toInstant(), actual.toInstant());
```

rather than requiring `OffsetDateTime.equals(...)` when the returned offset may have been normalized.

## 7. Sub-second precision is part of the contract

Java time types can represent nanoseconds. The example table uses precision 6, meaning microsecond precision. Drivers or databases may round or truncate higher-precision values.

To verify a contract preserving up to microseconds, normalize inputs according to a chosen rule:

```java
LocalDateTime local = LocalDateTime
    .parse("2026-11-28T23:59:59.123456")
    .truncatedTo(ChronoUnit.MICROS);

OffsetDateTime instantValue = OffsetDateTime
    .parse("2026-11-28T10:00:00.123456+07:00")
    .truncatedTo(ChronoUnit.MICROS);
```

After a round-trip, check `LocalDateTime` by calendar/time fields and `OffsetDateTime` by its instant.

Add separate tests passing `...123456789` if the application allows nanoseconds. Expectations must reflect the system's rounding or truncation policy, not a wide tolerance that lets any discrepancy pass.

Values near second, day, or year boundaries are especially useful because rounding can roll over the whole date/time, not just the trailing digits.

## 8. Test multiple timezones and non-unique local times

A test running only when JVM and database both use UTC can miss a layer depending on the default timezone.

Test configurations relevant to the contract, such as UTC and a non-zero offset zone. With PostgreSQL, you can control the session timezone inside a test transaction:

```sql
SET LOCAL TIME ZONE 'UTC';
```

or a supported zone like `Asia/Ho_Chi_Minh`. Ensure this statement executes on the exact connection the mapper uses in that scenario.

`SET LOCAL` is transaction-scoped in PostgreSQL; do not arbitrarily change session state and return a connection with altered configuration to the pool.

Avoid mutating the JVM-wide default timezone in parallel tests without isolation and restoration. That can introduce order-dependent failures.

If the application combines a `LocalDateTime` with a `ZoneId` into an instant, test DST transitions:

- Non-existent local times.
- Ambiguous local times mapping to two offsets.

Policy may be to reject, require an offset, or follow a documented rule. Do not let a default conversion decide unexpectedly. Tests should rely on timezone rules supported by the environment and defined business expectations.

## 9. A combined round-trip test does not replace boundary tests

```java
@Test
void preservesTheDeclaredDataContract() {
    TypeSample input = validSample(42L);
    input.setOptionalCount(null);
    input.setMemo("");
    input.setStatus(PaymentStatus.SETTLED);
    input.setAmount(new BigDecimal("123456789012345.6789"));
    input.setBusinessDate(LocalDate.of(2024, 2, 29));
    input.setLocalCreatedAt(
        LocalDateTime.parse("2026-11-28T23:59:59.123456")
    );
    input.setOccurredAt(
        OffsetDateTime.parse("2026-11-28T10:00:00.123456+07:00")
    );

    mapper.insert(input);
    TypeSample actual = mapper.findById(42L);

    assertNotNull(actual);
    assertNull(actual.getOptionalCount());
    assertEquals("", actual.getMemo());
    assertEquals(PaymentStatus.SETTLED, actual.getStatus());
    assertEquals(0, input.getAmount().compareTo(actual.getAmount()));
    assertEquals(4, actual.getAmount().scale());
    assertEquals(input.getBusinessDate(), actual.getBusinessDate());
    assertEquals(input.getLocalCreatedAt(), actual.getLocalCreatedAt());
    assertEquals(
        input.getOccurredAt().toInstant(),
        actual.getOccurredAt().toInstant()
    );

    assertEquals(
        "S",
        jdbc.queryForObject(
            "SELECT status_code FROM type_sample WHERE id = ?",
            String.class,
            42L
        )
    );
}
```

This test runs on PostgreSQL under the stated type contract; it is not an assertion with identical expectations across arbitrary databases. Nor does it replace separate tests for unknown codes, overflow, disallowed nulls, or session timezones.

When modifying fixture data via JDBC after a mapper read, mind MyBatis's local cache. Updates outside MyBatis do not automatically clear cached session results. Prepare data before the first read, open a new session, or manage cache explicitly so the test genuinely exercises the handler under test.

## 10. Risk-based test matrix

| Group | Values or scenarios | Expected evidence |
|---|---|---|
| Null | SQL NULL, 0, empty string, missing row | Cases distinguished per contract |
| Disallowed null | NOT NULL column or validation | Error raised at chosen boundary |
| Enum | All valid codes, null, unknown code | Properly converted and unknown code never maps to valid state |
| Decimal | 0.1, negative, large values, precision limits | No unintended floating-point conversion |
| Decimal scale | Fewer, exact, more digits than allowed | Padded, rejected, or rounded per policy |
| Date | Leap day, month end, year boundary | Calendar date preserved accurately |
| Local datetime | Fractional seconds, near day boundary | Fields preserved at defined precision |
| Instant | Two offsets for the same instant | Same instant preserved |
| Timezone | Different JVM/session zones, DST where applicable | No hidden reliance on out-of-contract settings |
| Database/driver | Supported vendor and version | Catches real JDBC and data-type differences |

You do not need the Cartesian product of every value and every configuration. Pick combinations likely to catch real bugs and add cases when contracts or known defects warrant them.

## 11. Split unit tests and integration tests

Unit tests for a `TypeHandler` can check that the right JDBC setters/getters are called or how unknown enum codes are handled. They are useful for custom decoding logic.

Integration tests prove the handler is registered and selected by MyBatis, the driver passes the right types, and the database stores data as expected. A passing handler unit test does not catch XML referencing a different handler by mistake.

Substitute databases may not reproduce precision, enums, timezones, or driver null handling like the target database. Contracts relying on those traits need testing on a matching engine.

Do not compare dates/times via formatted strings when the contract uses temporal types, unless string formatting itself is under test. Formatting, locale, and timezone can cause assertions to measure something other than JDBC mapping.

## 12. Completion checklist for a data-type change

When adding or changing a mapped type, answer:

1. Is null allowed, and how does it differ from default values?
2. What is the canonical stored representation?
3. How are unknown enum codes handled when multiple application versions coexist?
4. Which layer owns precision and scale rules?
5. Does temporal data represent a calendar date, local wall-clock time, or an instant?
6. Which timezone, offset, and precision must be preserved?
7. Have tests verified both stored database representation and Java values on the right driver/database?

These answers turn a test from "writes and reads without error" into proof of a data contract. With MyBatis, SQL, `resultMap`, `TypeHandler`, JDBC, and schema must all preserve that meaning in both directions.