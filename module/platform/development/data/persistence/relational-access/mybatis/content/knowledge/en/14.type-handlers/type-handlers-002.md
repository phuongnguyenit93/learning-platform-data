# Java and JDBC Types to Reconcile

In MYBATIS, the application proactively writes SQL and declares how parameters and results are mapped to Java objects. A value moving from Java down to the database or in the opposite direction passes through the JDBC driver. Therefore, choosing the right column name is not enough: the Java type, JDBC type, and physical column type must all be able to represent the value and meaning the application needs.

This lesson belongs to the **TypeHandler** chapter and focuses on the type groups to reconcile before writing or choosing a converter. The content connects Mappers, placeholders, `resultMap`, null values, and integration testing; these principles must still be upheld when using `SqlSession` directly or integrating with Spring Boot.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish Java types, `JdbcType`, and database column types.
- Recognize commonly used type pairs and limits that require verification.
- Explain the role of TypeHandler when writing parameters and reading results.
- Handle null without confusing it with 0, false, or a default value.
- Evaluate precision for numbers, temporal values, strings, booleans, and binary data.
- Design write–read-back tests with appropriate boundary values.

## 2. Three Type Layers Must Stay Consistent

Consider a monetary property:

```text
Java:     BigDecimal
JDBC:     DECIMAL or NUMERIC per access contract
Database: DECIMAL(12, 2)
```

The three layers have different roles:

| Layer | Example | What Does It Define? |
| --- | --- | --- |
| Java type | `Long`, `BigDecimal`, `LocalDate` | How the value is represented and processed in the application |
| JDBC type | `BIGINT`, `DECIMAL`, `DATE` | Type contract at the Java–driver boundary |
| DB column type | `BIGINT`, `DECIMAL(12,2)`, vendor-specific types | Domain, precision, scale, and storage method per DBMS |

Type names can look alike, yet that does not mean all column attributes are declared at the JDBC level. For instance, `JdbcType.DECIMAL` does not carry the precision 12 or scale 2 of the schema.

In MyBatis XML, write:

```xml
#{amount,jdbcType=DECIMAL}
```

not:

```xml
#{amount,jdbcType=DECIMAL(12,2)}
```

`jdbcType` uses names from MyBatis's `JdbcType` set. Precision/scale belong to the schema and the application's data rules, not a parameterized JDBC enum name.

## 3. TypeHandler Sits on Both Conversion Directions

```text
Write:
    Java property
        → TypeHandler
        → PreparedStatement / JDBC
        → database column

Read:
    Column in ResultSet
        → JDBC / TypeHandler
        → Java property
```

MyBatis provides TypeHandlers for many common types. With a JavaBean that has clear property types and supported JDBC types, you usually do not need to write a custom handler for every column.

Information that can participate in handler selection/handling includes the Java type, the declared or detected JDBC type, registry configuration, and a handler specified directly on the mapping.

Do not assume that simply because Java allows a cast, MyBatis or the driver will perform it as desired. A conversion can be rejected, lose precision, or change meaning even when the query still runs.

## 4. Reference Table of Common Type Groups

The following table is a design guide, not a guarantee that every DBMS and driver handles conversions identically.

| Java Type | Typical Corresponding JDBC Type Group | Points to Reconcile |
| --- | --- | --- |
| `String` | `VARCHAR`, `CHAR`, text types | Length, Unicode, padding, collation |
| `Integer` / `int` | `INTEGER` | Numeric range, null vs. primitive |
| `Long` / `long` | `BIGINT` | Numeric range, keys exceeding int range |
| `Short` / `short` | `SMALLINT` | Value limits and type conversion |
| `Byte` / `byte` | `TINYINT` when driver/schema match | Signed/unsigned and column semantics per DB |
| `BigDecimal` | `DECIMAL`, `NUMERIC` | Precision, scale, rounding rules |
| `Float`, `Double` | `REAL`, `FLOAT`, `DOUBLE` per supported type system | Approximate numbers, not automatically equivalent to money |
| `Boolean` / `boolean` | `BOOLEAN`, `BIT`, or other representations | True/false rules, null, multi-bit vs. single flag |
| `LocalDate` | `DATE` | Calendar date only, carrying no time or time zone |
| `LocalTime` | `TIME` | Time of day, fractional second precision |
| `LocalDateTime` | `TIMESTAMP` without offset per appropriate contract | Does not by itself represent a global instant |
| `OffsetDateTime` | `TIMESTAMP_WITH_TIMEZONE` or corresponding driver mechanism | JDBC capability and DB offset storage/return semantics |
| `java.sql.Date` | `DATE` | Legacy JDBC type, use only for its intended purpose |
| `java.sql.Time` | `TIME` | Legacy JDBC type for time |
| `java.sql.Timestamp` | `TIMESTAMP` | Fractional seconds and interaction with time conventions |
| `byte[]` | `BINARY`, `VARBINARY`, `BLOB` depending on handler | Size, memory, how the driver reads data |
| Enum | Typically string or number depending on chosen handler | Contract for storing name, code, or ordinal |

`java.util.Date` can also be handled by appropriate date/time handlers, but by itself it does not clearly declare a contract of "calendar date", "local time", or "instant stored under which convention" from the class name alone. For new code, purpose-specific `java.time` types usually express meaning more clearly; actual handler and driver behavior must still be reconciled.

## 5. Integer Types: Watch Value Ranges and Null

### 5.1. BIGINT should not default to Integer on the receiving side

A key with value:

```text
3,000,000,000
```

exceeds the range of `Integer`, whereas `Long` can represent it. A test case using only IDs from 1 to 100 may fail to expose a too-narrow type choice.

If the schema has unsigned integers or numeric types with a larger range than the corresponding Java primitive, examine the full bounds. A column named like `BIGINT` does not guarantee every value permitted by the DB fits in a signed `Long`.

### 5.2. Primitives cannot represent SQL NULL

```java
private int retryCount;
```

has an initial value of 0. If the result can be null, `Integer` can represent that state:

```java
private Integer retryCount;
```

Do not assume a primitive property equal to 0 proves the database actually returned 0. It could also be the initial value or the result of an unpopulated field.

Choosing a wrapper does not replace a `NOT NULL` constraint. A `Long` field can be null in Java even if the schema forbids it; validation must enforce the contract before writing.

## 6. DECIMAL/NUMERIC and BigDecimal

### 6.1. Precision and scale belong to the data contract

With:

```sql
amount DECIMAL(12, 2)
```

the schema specifies at most 12 digits in total, of which 2 digits follow the decimal point. Under this decimal form, the integer part has at most 10 digits.

Values to test:

```text
0.00
1234.56
9999999999.99
10000000000.00  ← exceeds the integer digit count in the example
1.234           ← more fractional digits than expected scale
```

How the DB rounds or rejects an incompatible value also depends on the DBMS and configuration. Do not rely on the driver silently applying the right business rule.

### 6.2. Do not construct BigDecimal from double for exact monetary data

Prepare decimal values from a string or an appropriate decimal source:

```java
BigDecimal amount = new BigDecimal("1234.56");
```

Passing data through `double` can introduce binary representation error before TypeHandler even receives the value. Declaring `jdbcType=DECIMAL` will not recover a value whose meaning was already lost in an earlier step.

### 6.3. Rounding rules must be explicit

If business rules require at most two decimal places and forbid implicit rounding, a validation step could be:

```java
BigDecimal normalized = amount.setScale(
    2,
    java.math.RoundingMode.UNNECESSARY
);

if (normalized.precision() > 12) {
    throw new IllegalArgumentException("Amount exceeds storage range");
}
```

This snippet assumes `amount` is non-null and follows the specific column policy in the example. `UNNECESSARY` requires no rounding to be needed; if the number has fractional digits that cannot be kept exactly at scale 2, the operation throws an error.

If business logic permits rounding, pick the appropriate mode and check the result before writing, rather than letting each driver or statement apply a different behavior.

## 7. Strings: Right Type Alone Is Not Enough for a Text Contract

`String` and `VARCHAR` usually pair well, but you still need to examine:

- How many characters or bytes does the column allow under DB rules?
- Does encoding from application, connection, and database preserve Unicode?
- Does `CHAR` have padding and comparison rules that differ from `VARCHAR` in that environment?
- Does collation distinguish case, accents, and required language rules?
- Are empty string and SQL NULL treated identically across all DBMSs?

A Vietnamese string can be an appropriate test case to detect encoding issues. A string at the exact length limit and one exceeding the limit help test schema/validation rather than using only a few short ASCII characters.

The `NCHAR`, `NVARCHAR`, and `NCLOB` types serve national text purposes under JDBC and the DBMS. Do not turn every column into `NVARCHAR` or pick a handler solely by the name "Unicode" without checking how the DB/driver represents strings.

For large text, consider the handler, data size, and memory. A list DTO should not accidentally load a huge column simply because `SELECT *` was used.

## 8. Booleans and Ways to Store Flags

A flag can be stored as:

```text
BOOLEAN
single bit
0/1 number
Y/N character
ACTIVE/INACTIVE string under another model
```

These representations are not the same contract just because the application wants to use `Boolean`.

With `BOOLEAN` properly supported by the driver, `Boolean` can be used directly. With `Y/N` or custom codes, an explicit mapping/conversion is needed; a custom TypeHandler can be appropriate if the rule is stable and tested.

Distinguish:

```text
true  → true value
false → false value
null  → no value or optional state per model
```

Do not turn `null` into `false` if business logic must preserve an undetermined state. Conversely, if the schema forbids null, choosing a wrapper in Java must still be validated before writing.

A multi-bit `BIT` column is not automatically a boolean flag either. Reconcile both width and how the driver supplies the data.

## 9. Date and Time: Reconcile Semantics, Not Just Class Types

### 9.1. Local dates and times

`LocalDate` represents a calendar date without time or offset. `LocalTime` represents time of day. `LocalDateTime` represents a local date–time and does not itself indicate a time zone.

These types fit when that matches the business meaning, such as an accounting date or a local appointment time that already has its own context.

Do not turn a `LocalDateTime` into a global instant merely by setting `jdbcType=TIMESTAMP`.

### 9.2. Instants and offsets

With `Instant` or `OffsetDateTime`, define the storage/read strategy for instants, the column type, and the specific handler. A physical type name saying "with time zone" across DBs does not automatically guarantee preserving the original offset or zone name in the same way.

Questions to answer:

1. Is it necessary to keep the absolute instant, local time, or also the original zone information?
2. What does the DB column actually store and return?
3. What conversions does the driver perform?
4. Do the connection/session time zone or Java environment participate?
5. Is fractional second precision truncated?

A system can store a normalized instant and store the zone id separately if keeping the business zone is required. TypeHandler must execute the chosen strategy, not invent that policy itself.

### 9.3. Time precision

Java can hold fractional seconds down to a finer resolution than the precision of a specific `TIMESTAMP` column. On write–read-back, nanoseconds may no longer match the exact input value if the column/driver keeps fewer digits.

Choose test fixtures matching supported precision plus cases exceeding precision to confirm policy. A mismatching time comparison is not necessarily a wrong column name; it may be an unaligned precision contract.

## 10. Complete Example: Payment Record with Multiple Type Groups

### 10.1. Schema

The DDL below uses PostgreSQL syntax to illustrate boolean and timestamp with six fractional digits:

```sql
CREATE TABLE payment_record (
    id BIGINT PRIMARY KEY,
    amount DECIMAL(12, 2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    business_date DATE NOT NULL,
    recorded_at TIMESTAMP(6) NOT NULL,
    settled BOOLEAN,
    memo VARCHAR(200)
);
```

`business_date` is the business date. `recorded_at` in the example is a local date–time under the chosen contract, not a complete illustration for a global instant.

### 10.2. JavaBean

```java
package com.example.payment;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;

public class PaymentRecord {
    private Long id;
    private BigDecimal amount;
    private String currency;
    private LocalDate businessDate;
    private LocalDateTime recordedAt;
    private Boolean settled;
    private String memo;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public BigDecimal getAmount() { return amount; }
    public void setAmount(BigDecimal amount) { this.amount = amount; }

    public String getCurrency() { return currency; }
    public void setCurrency(String currency) { this.currency = currency; }

    public LocalDate getBusinessDate() { return businessDate; }
    public void setBusinessDate(LocalDate businessDate) {
        this.businessDate = businessDate;
    }

    public LocalDateTime getRecordedAt() { return recordedAt; }
    public void setRecordedAt(LocalDateTime recordedAt) {
        this.recordedAt = recordedAt;
    }

    public Boolean getSettled() { return settled; }
    public void setSettled(Boolean settled) { this.settled = settled; }

    public String getMemo() { return memo; }
    public void setMemo(String memo) { this.memo = memo; }
}
```

### 10.3. Mapper interface

```java
package com.example.payment;

import org.apache.ibatis.annotations.Param;

public interface PaymentMapper {
    int insert(PaymentRecord record);

    PaymentRecord findById(@Param("id") Long id);
}
```

IDs are supplied by the caller in the example; this lesson does not configure key generation.

### 10.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.payment.PaymentMapper">

    <resultMap id="paymentRecordMap"
               type="com.example.payment.PaymentRecord"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="amount"
                column="amount"
                javaType="java.math.BigDecimal"
                jdbcType="DECIMAL" />
        <result property="currency" column="currency" />
        <result property="businessDate"
                column="business_date"
                javaType="java.time.LocalDate"
                jdbcType="DATE" />
        <result property="recordedAt"
                column="recorded_at"
                javaType="java.time.LocalDateTime"
                jdbcType="TIMESTAMP" />
        <result property="settled"
                column="settled"
                javaType="java.lang.Boolean"
                jdbcType="BOOLEAN" />
        <result property="memo" column="memo" />
    </resultMap>

    <insert id="insert">
        INSERT INTO payment_record (
            id,
            amount,
            currency,
            business_date,
            recorded_at,
            settled,
            memo
        )
        VALUES (
            #{id,jdbcType=BIGINT},
            #{amount,jdbcType=DECIMAL},
            #{currency,jdbcType=VARCHAR},
            #{businessDate,jdbcType=DATE},
            #{recordedAt,jdbcType=TIMESTAMP},
            #{settled,jdbcType=BOOLEAN},
            #{memo,jdbcType=VARCHAR}
        )
    </insert>

    <select id="findById" resultMap="paymentRecordMap">
        SELECT
            id,
            amount,
            currency,
            business_date,
            recorded_at,
            settled,
            memo
        FROM payment_record
        WHERE id = #{id,jdbcType=BIGINT}
    </select>

</mapper>
```

The example declares multiple types for easy comparison. That does not mean every Mapper must spell out both `javaType` and `jdbcType` for every ordinary field. On a concrete JavaBean, many Java types can be inferred from the property.

`javaType`/`jdbcType` in a `resultMap` are mapping metadata, not a SQL CAST and do not change the column's schema.

## 11. Null Values and JDBC Types When Writing

When a value is non-null, the Java object generally provides additional type information. With null, the driver may still need to know the SQL type being set to null.

For example:

```xml
#{memo,jdbcType=VARCHAR}
```

explicitly declares the type of a nullable parameter. When `jdbcType` is absent locally, how MyBatis chooses a type for calling JDBC with null also depends on settings such as `jdbcTypeForNull` and what types the driver accepts.

Do not change `jdbcTypeForNull` globally just to fix a single column without checking other Mappers. Declaring the right nullable type where needed usually keeps issues easier to trace.

Distinguish three cases:

| Generated SQL | Meaning |
| --- | --- |
| Column omitted from INSERT | DB applies the rule for omitted columns, which may include default |
| Column included and bound value is null | Requests writing SQL NULL per contract |
| Dynamic UPDATE omits assignment | Keeps existing value, does not write NULL |

TypeHandler does not choose among these three meanings on its own. Statement structure and the input model decide.

Declaring the right null type also does not bypass a `NOT NULL` constraint. If `amount` is required yet Java passes null, the driver may transmit null validly at a technical level, while the DB must still reject the data per schema.

## 12. Enums, Binary Data, and Vendor-Specific Types

### 12.1. Enums need a stable storage contract

MyBatis has ways of handling enums, including storing the enum name or ordinal depending on the selected handler. A dedicated business code like `P`, `S`, `C` may need a custom handler rather than defaulting to treating the Java name as the DB contract.

Decisions to clarify:

- Does the DB store `PAID`, code `P`, or an ordinal number?
- How does renaming or reordering enum constants affect legacy data?
- Should an unrecognized code raise an error or use a fallback value?
- Is null allowed?

Do not pick ordinal simply because it is a small number easy to store; changing declaration order can alter the meaning of old data if the contract relies on position.

### 12.2. Binary is not text

`byte[]` needs a binary column type or an intentional encoding strategy. Do not arbitrarily convert to `String` using the default charset to store arbitrary data.

For large data, BLOB/stream usage and resource lifecycle must be designed. Mapping to a byte array can load the entire payload into memory; this is part of the query contract, not just the type name.

### 12.3. UUID, JSON, ARRAY, and vendor types

These types require separate reconciliation across Java model, column type, driver, and handler. A JSON column does not automatically mean MyBatis turns any Java `Map` into schema-compliant JSON; a `List` does not automatically become a SQL `ARRAY` just because the column accepts collection data.

If a vendor-specific JDBC value travels as `Object` or a driver-specific class, clarify the conversion before bringing it into the business model.

Do not use `Object` as a way to skip picking a type contract. It can cause errors to surface later in the caller layer when casting.

## 13. Map Results and Driver-Supplied Types

When using:

```java
List<Map<String, Object>> findRows();
```

type `Object` does not promise that a numeric column will always be `Long`, `Integer`, or `BigDecimal` as the caller expects. The returned type also relates to metadata, the driver, and how the statement maps results.

For instance, direct casting:

```java
Long id = (Long) row.get("id");
```

must rely on a verified contract, not just the column name in SQL.

A DTO with `Long id` and `BigDecimal amount` declares expectations more clearly. If using `Map` for flexible data, check types, nullability, and conversion rules at the boundary before business processing.

## 14. Write–Read-Back Testing by Type Group

The snippets below are practical guidelines, assuming schema, Mapper, driver, and test framework are already prepared.

### 14.1. A record with distinguishable values

```java
PaymentRecord input = new PaymentRecord();
input.setId(3_000_000_000L);
input.setAmount(new java.math.BigDecimal("1234.56"));
input.setCurrency("VND");
input.setBusinessDate(java.time.LocalDate.of(2026, 1, 15));
input.setRecordedAt(
    java.time.LocalDateTime.of(2026, 1, 15, 9, 30, 0, 123456000)
);
input.setSettled(Boolean.FALSE);
input.setMemo("Thanh toán tiếng Việt");

assertEquals(1, mapper.insert(input));

PaymentRecord actual = mapper.findById(input.getId());
assertNotNull(actual);
assertEquals(input.getId(), actual.getId());
assertEquals(0, input.getAmount().compareTo(actual.getAmount()));
assertEquals(input.getCurrency(), actual.getCurrency());
assertEquals(input.getBusinessDate(), actual.getBusinessDate());
assertEquals(input.getRecordedAt(), actual.getRecordedAt());
assertEquals(Boolean.FALSE, actual.getSettled());
assertEquals("Thanh toán tiếng Việt", actual.getMemo());
```

An ID exceeding the `Integer` range exposes an overly narrow integer type. A timestamp with six fractional digits matches the sample column. Boolean `false` and a Vietnamese string test cases that simple `true`/ASCII data fails to reveal.

Comparing `BigDecimal` via `compareTo` here verifies numeric value. If scale is also part of the contract, check scale separately; `BigDecimal.equals` also inspects scale and therefore does not have the same meaning as comparing numeric value alone.

To confirm an actual JDBC read step occurred, use an appropriate session/cache lifecycle, such as reading in a verification session after commit, rather than merely looking back at the `input` object still sitting in memory.

### 14.2. Nullable case

Create another record with `settled = null`, `memo = null`, read it back, and verify exact `null` per the model. Also include a `settled = false` case so `null` and `false` are not conflated.

### 14.3. Boundary value matrix

| Group | Cases to Choose per Contract |
| --- | --- |
| Integer | 0, negative if allowed, beyond int range, schema boundaries |
| Decimal | 0, valid fractional part, max precision, exceeding scale/precision |
| String | Unicode, empty if valid, boundary length, exceeding limit |
| Boolean | true, false, null if allowed |
| Date | Month end, leap year, date-only without time |
| Time | Fractional precision, zone/offset conventions if any |
| Binary | Empty, non-text bytes, representative size |
| Enum/code | Every valid code, unrecognized code, null |
| Vendor-specific types | Driver-supported values and invalid cases |

Mocking a Mapper does not test the driver's type conversion or the schema's data retention. Integration tests against a DBMS/driver compatible with the deployment environment are required; a substitute database may accept and return types differently.

## 15. Type Error Diagnosis Workflow

When encountering constraint errors or unexpected read-back values:

1. Identify the Java property, declared type, and actual value, including null.
2. Identify the actual column type, precision/scale, nullability, and constraints.
3. Inspect what `javaType`, `jdbcType`, and `typeHandler` the placeholder or `resultMap` declares.
4. Identify the selected handler and the driver in use.
5. Check whether SQL expressions contain `CAST`, aggregates, `COALESCE`, or arithmetic that changes the result type.
6. Use a small write–read-back case with values that expose the discrepancy.
7. Keep the conversion policy in one place with a clear contract, rather than scattering ad-hoc casts.

Common symptoms:

| Symptom | What to Reconcile |
| --- | --- |
| Small IDs work, large IDs fail | Java integer range and DB type |
| Monetary amount loses fractional accuracy | `double` source, scale, rounding, SQL arithmetic |
| Null causes driver error | Placeholder `jdbcType`, `jdbcTypeForNull`, schema |
| Reading null produces a default state | Primitive, pre-initialized DTO, mapping behavior |
| Time shifted or fractional part lost | Zone/offset semantics, column type, driver, precision |
| String truncated or accents lost | Column length, encoding, connection configuration |
| Enum reads back with wrong meaning | Name/code/ordinal strategy and legacy data |
| Map contains an uncastable value | Actual type returned by driver and caller contract |

Do not fix a data bug by merely changing `jdbcType` until the exception disappears. You must verify whether the converted value still preserves the right range and business meaning.

## 16. Practice Exercises

### Exercise 1: Build a type contract table

Given an invoice table with `id` `BIGINT`, total amount `DECIMAL(14,2)`, issue date `DATE`, nullable notes, and a sent flag. Choose Java types, JDBC groups, and boundary values to test for each column.

### Exercise 2: Decimal and source data

Compare constructing an amount from a decimal string versus going through `double`. Design a scale/rounding rule and test a value with three fractional digits when the column stores only two.

### Exercise 3: Distinguish null

A nullable quantity column and a nullable flag column. Pick appropriate wrapper/primitive types, then write expectations distinguishing `null` from `0` and `false` on read.

### Exercise 4: Temporal semantics

An application needs to store birth date, opening hours, and global payment timestamp. Choose Java models and DB strategies for the three separate needs, indicating where zone/offset info and precision are needed.

### Exercise 5: Special types

A column stores status codes `Y/N` or JSON data. Describe the conversion, null, and invalid-value contract before deciding whether to use a built-in TypeHandler or write a custom handler.

## 17. Key Takeaways

A correct type mapping must align Java, JDBC, and the schema on value range, precision, nullability, and business meaning. Matching type names are only a starting point, not a substitute for checking limits and how the driver handles data.

Use built-in handlers when the contract fits, declare types where clarification is needed, and only add custom conversions when there is a concrete rule. Write–read-back tests with boundary values confirm that data is preserved accurately along the entire path.
