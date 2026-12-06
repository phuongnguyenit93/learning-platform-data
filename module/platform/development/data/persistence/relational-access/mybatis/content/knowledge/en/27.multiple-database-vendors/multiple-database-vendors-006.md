# Differences in Boolean, Date/Time, and Exact Numeric Types

The same Java property does not guarantee the same representation and semantics across all database engines. Booleans can be stored as logical types, bits, numbers, or characters; a column named `DATE` can differ in whether it carries time; exact numeric types can differ in precision/scale limits and out-of-range handling.

With MyBatis, design from business meaning down to Java types, SQL types, and JDBC/TypeHandler behavior. Simply making an INSERT run is not enough: verify whether reading the value back preserves nullability, instant in time, precision, and comparison rules.

## 1. Four Layers Must Share One Contract

```mermaid
flowchart LR
    D[Business Data Meaning] --> J[Java Type]
    J --> H[MyBatis TypeHandler and JDBC]
    H --> S[SQL Type and Constraints]
    S --> R[Read-back and Semantic Verification]
```

For example, an `enabled` field needs answers to:

- Does it only have true/false, or also an unknown state?
- Does the DB column use boolean, numeric 0/1, or characters Y/N?
- Are null values preserved or converted to false?
- If stored data contains 2 or another character, how is it handled?

A temporal field must clarify whether it is a calendar date, local time, or an absolute point in time. A numeric field must specify digit counts, decimal places, and rounding rules. Those decisions should not be implicitly delegated to the driver.

## 2. Booleans Have No Single Universal SQL Representation

| Database Engine or Schema Style | Common Representations to Check |
|---|---|
| PostgreSQL | `boolean` type |
| MySQL | Boolean declarations relate to small integer types; metadata and how Java sees values also depend on driver/settings |
| SQL Server | `bit` type |
| Oracle and multi-version compatible schemas | May use 0/1 numbers or characters; native SQL boolean support depends on supported versions |
| Legacy or multi-vendor schemas | `NUMBER(1)`, `SMALLINT`, `CHAR(1)` with custom conventions |

Do not decide based solely on seeing the name `BOOLEAN` in a migration file from another vendor. Inspect the actual type, constraints, and metadata returned by JDBC.

A numeric-backed schema should have explicit data rules, such as 0 and 1 only, nullable or not. Without constraints, other values can appear and get converted by the driver in ways the application did not intend.

## 3. Primitive boolean vs. Nullable Boolean

Java offers two distinct choices:

```java
private boolean enabled;
```

```java
private Boolean enabled;
```

If a nullable column means "unknown" or "not provided," using `boolean` loses the ability to express that state. Nor should a JDBC read turn null into false without checking.

JDBC methods like `getBoolean()` or `getInt()` must be paired with `wasNull()` when distinguishing null from default values. A custom TypeHandler that skips this step turns three-state data into two-state data.

If the business domain truly has only two states, design the schema with `NOT NULL` and an appropriate default instead of letting nulls exist and silently turning them into false in every layer.

## 4. TypeHandler for 0/1 Numeric Booleans

The example below is strictly for numeric columns following a 0/1 convention. It is not a universal handler to replace every Boolean across all vendors.

```java
package com.example.types;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public class NumericBooleanTypeHandler extends BaseTypeHandler<Boolean> {
    @Override
    public void setNonNullParameter(PreparedStatement ps, int index,
                                   Boolean value, JdbcType jdbcType)
            throws SQLException {
        ps.setInt(index, value ? 1 : 0);
    }

    @Override
    public Boolean getNullableResult(ResultSet rs, String column)
            throws SQLException {
        int value = rs.getInt(column);
        return decode(value, rs.wasNull());
    }

    @Override
    public Boolean getNullableResult(ResultSet rs, int column)
            throws SQLException {
        int value = rs.getInt(column);
        return decode(value, rs.wasNull());
    }

    @Override
    public Boolean getNullableResult(CallableStatement cs, int column)
            throws SQLException {
        int value = cs.getInt(column);
        return decode(value, cs.wasNull());
    }

    private Boolean decode(int value, boolean wasNull) throws SQLException {
        if (wasNull) {
            return null;
        }
        if (value == 0) {
            return false;
        }
        if (value == 1) {
            return true;
        }
        throw new SQLException("Invalid numeric boolean value: " + value);
    }
}
```

Use it explicitly in the mapper targeting the numeric schema:

```xml
<resultMap id="numericFlagMap" type="com.example.model.FlagRow">
    <result property="enabled"
            column="enabled"
            jdbcType="NUMERIC"
            typeHandler="com.example.types.NumericBooleanTypeHandler"/>
</resultMap>
```

When writing:

```xml
UPDATE feature_flag
SET enabled = #{enabled,
                javaType=java.lang.Boolean,
                jdbcType=NUMERIC,
                typeHandler=com.example.types.NumericBooleanTypeHandler}
WHERE id = #{id}
```

`jdbcType` must match the target schema/driver, especially when binding null. For an INTEGER column or another type, use the corresponding verified declaration.

Do not register a numeric handler globally for all `Boolean`s if a factory also has native boolean columns or Y/N columns. Scoping it at the mapping/schema level avoids unintended behavior changes.

## 5. Boolean in SQL Also Differs Across Vendors

SQL such as:

```sql
WHERE enabled = TRUE
```

is not automatically equivalent on every schema storing `enabled` as 1 or `'Y'`.

You can use a Boolean parameter and an appropriate mapping so the driver binds the value, yet SQL syntax and column types must still be compatible. For larger differences, separate statements or dialect branches clearly; do not replace every literal with request-interpolated strings.

Keep the same semantics for defaults, nulls, and filter conditions. For instance, whether "not enabled" includes null is a business decision; `enabled = false` and `enabled IS NULL OR enabled = false` do not yield the same result set.

## 6. Calendar Date, Local Time, and Absolute Instant

| Business Meaning | Typically Suitable Java Type | What Not to Assume |
|---|---|---|
| Birth date, effective date | `LocalDate` | Do not add time/timezone just to store it as a timestamp |
| Time of day | `LocalTime` | SQL types with the same name always share exact time-of-day semantics |
| Local date-time without timezone | `LocalDateTime` | Cannot infer a single unique absolute instant on its own |
| Instant an event occurred | `Instant`, or appropriate offset mapping | Do not rely on the machine's default timezone to recover meaning |
| Date-time with offset | `OffsetDateTime` | An offset is not a timezone region name with historical/DST rules |
| Future appointment in a region | Local data plus `ZoneId` per contract | A single current offset does not store full region rules |

Choose the type before choosing a TypeHandler. A handler cannot recover timezone information already stripped by the schema.

## 7. DATE and TIMESTAMP Names Must Be Read Per DB

Some important differences:

- `DATE` in many engines represents a date without time; Oracle's `DATE` can also contain a time component down to seconds.
- `TIMESTAMP` without timezone and local datetime types do not inherently express an instant.
- Timestamp types with timezone/offset do not necessarily retain the original region name or offset verbatim.
- MySQL has semantic differences between datetime and timestamp types and interactions with connection session timezone.
- SQL Server has different date-time types varying in precision and offset retention.
- Oracle has timestamp variants with time zone or local time zone whose conversion mechanics must be understood properly.

For example, PostgreSQL `timestamp with time zone` represents an instant; do not use it as a store for the exact region label or offset the user entered. If that information has separate business meaning, store it separately.

Do not pick a Java type just because an SQL type name resembles a familiar English word. Check the engine's own semantics and how the driver converts values.

## 8. Establish Timezone Rules at a Clear Boundary

A contract might be:

```text
Event timestamps are stored and compared as instants
Display values are converted using the user's timezone
If the original region name is needed, store ZoneId separately
```

Then every layer must agree on:

- Do the column type and JDBC mapping preserve the instant?
- How does the DB session timezone affect reads, writes, and display?
- Can the JDK or container have a different default timezone from development?
- Do input values carry an offset or only local date-time?

Do not use `ZoneId.systemDefault()` in critical conversions unless you want results to depend on the host machine. A `LocalDateTime` needs a region or offset per contract to become an instant, and in DST regions it can encounter nonexistent or ambiguous (twice-occurring) hours.

MyBatis includes TypeHandlers for many `java.time` types, yet support still depends on the JDBC driver and column type. Do not infer that every combination of `Instant`, `OffsetDateTime`, and timestamp types behaves identically across all vendors.

## 9. Temporal Precision Affects Testing and Comparison

Java can hold finer resolution than the SQL column or driver supports. When writing a value with nanoseconds, the DB may round or truncate to the column's precision.

Therefore, round-trip tests must specify:

```text
Precision allowed by schema
Acceptable rounding/truncation rule
Java type after reading
Comparison criteria: by instant or also local time/offset
```

Do not assert nanosecond preservation if the schema contract only keeps lower precision. Conversely, do not ignore fractional parts across all tests just to mask precision the business actually needs.

Two `OffsetDateTime` instances with different offsets can represent the same instant. Comparing full object equality vs. comparing `toInstant()` are two different requirements; choose the criterion matching data meaning.

## 10. Use BigDecimal for Exact Decimal Numbers

For quantities needing exact decimal representation, use `BigDecimal` and SQL types like `DECIMAL`/`NUMERIC` per the target schema.

```java
java.math.BigDecimal amount = new java.math.BigDecimal("1234.50");
```

Do not construct from a `double` literal if you want to preserve the original decimal representation:

```java
// May carry binary floating-point representation error from double.
new java.math.BigDecimal(0.1);
```

Using BigDecimal does not automatically make all calculations right. You must define intermediate precision, storage scale, rounding steps, and handling of non-terminating division per the business contract.

`float`/`double` have their own purposes, but should not be used simply because an SQL column is loosely described as a "number" in an under-designed DTO.

## 11. DECIMAL Precision and Scale Are Not Identical Everywhere

Example:

```sql
amount DECIMAL(19, 2)
```

The model means at most 19 total digits, of which 2 are fractional digits. The integer part must fit within the remaining capacity under that type's rules.

Databases differ in limits and behavior when:

- Declaring NUMERIC/NUMBER without explicit precision/scale.
- Writing values with too many fractional digits.
- Writing values exceeding the integer part's range.
- Computing DECIMAL expressions with differing intermediate precision/scale.

Do not assume an unbounded numeric declaration on vendor A is equivalent to a default `DECIMAL` on vendor B. Specify schemas explicitly per requirements and test boundary values.

## 12. Validate or Round Before Saving per Policy

If the contract permits only two decimal places and forbids implicit rounding:

```java
java.math.BigDecimal normalized = amount.setScale(
    2, java.math.RoundingMode.UNNECESSARY
);
```

A value requiring numerical change to reach scale 2 will fail the check. If business rules allow rounding, pick an agreed `RoundingMode` instead of letting each layer or DB apply its own.

Scale also affects `equals`:

```java
var a = new java.math.BigDecimal("1.0");
var b = new java.math.BigDecimal("1.00");

boolean sameRepresentation = a.equals(b);    // false
boolean sameNumericValue = a.compareTo(b) == 0; // true
```

In read-back tests, use the right criterion: compare numeric value if scale is not part of the contract, or check scale too if it carries meaning and must be preserved.

Do not ignore all scale differences by default. That difference may indicate a schema or calculation mismatch against requirements.

## 13. Declaring JDBC Type Does Not Create Business Rules

Mapper:

```xml
<insert id="insertAmount">
    INSERT INTO amount_record (id, amount)
    VALUES (#{id}, #{amount,jdbcType=DECIMAL})
</insert>
```

`jdbcType=DECIMAL` conveys the JDBC type, especially useful when binding null as required by the driver. It does not:

- Create a DECIMAL column in the database.
- Guarantee a scale of 2.
- Enforce total digit count per schema.
- Replace application rounding rules.

If JDBC type is omitted when binding null, default configuration may not suit some drivers. Check nullable columns per vendor rather than changing `jdbcTypeForNull` globally without evaluating other mappings.

A TypeHandler can transform formats, but should not hide lossy rounding or turn null into 0 when the contract does not ask for it.

## 14. Split Mappings by Schema When Necessary

You can keep a shared business DTO while using different mappings across vendors, such as native Boolean in one DB and 0/1 numeric in another.

Options include:

- Vendor-configured statements or result maps.
- Explicit `typeHandler` on columns/parameters needing conversion.
- Separate factories with appropriate handler registries if the application accesses multiple differing schemas simultaneously.

`_databaseId` can help choose SQL syntax, but it does not automatically turn every column type and metadata into an equivalent model. If a factory has an inappropriate global handler registry, even a vendor-matched SQL branch can read wrong data.

Do not mutate the TypeHandler registry or database ID on a shared factory per request. Shared configuration must remain stable for that access path.

## 15. Multi-Engine Round-Trip Test Matrix

A round-trip test should write data, finish the transaction, and read via a fresh session with cache control. Reading back only from local cache may bypass actual JDBC/DB conversion.

| Group | Values / Scenarios to Test |
|---|---|
| Boolean | true, false, null if allowed, encoded data outside valid set |
| Date | Month-end dates, leap years, no unintended date shifts due to timezone |
| Instant | Same instant under differing session timezones |
| Local date-time | No automatic timezone attachment/shift unless contract requires |
| DST regions | Skipped or repeated hours if business accepts regional wall times |
| Temporal precision | Fractional parts at the schema's precision boundary |
| Exact numbers | 0, negatives if allowed, near-boundary large values, excess fractional digits, null |
| Numeric comparison | Distinguish numeric equality from scale equality |
| Migration | Each vendor's schema enforces the same invariants and accepted value set |

Run against the DB/driver versions supported by the project. An embedded database or dialect emulation mode does not prove all type conversions match the target engine.

Also test SQL filtering, sorting, and aggregation on the column itself, not just INSERT then SELECT. Two mappings reading values identically do not guarantee comparisons, timezone conversions, or numeric expressions in the DB share the same semantics.

## 16. Design Principles

For booleans, keep the value set and nullability clear. For date/time, determine whether data is a date, local time, or instant before picking a column. For exact numbers, specify precision, scale, and rounding, then use BigDecimal with an appropriate schema.

MyBatis provides binding and mapping paths, while cross-vendor equivalence must be designed and verified. Clear data contracts combined with round-trip tests that actually traverse the DB prevent bugs that surface only when changing drivers, timezones, or database engines.
