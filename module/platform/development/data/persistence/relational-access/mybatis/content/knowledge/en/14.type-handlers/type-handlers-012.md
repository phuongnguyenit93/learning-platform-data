# Testing Read–Write Symmetry and Invalid Data Cases

In MYBATIS, the application proactively writes SQL and declares how parameters and results convert to Java. TypeHandler is part of the data contract: it decides how a Java value is stored and how column data is read back into an object.

A handler that throws no exceptions is not automatically correct. Both write and read directions may share the same wrong rule so a round-trip test still passes; legacy data or data written by another system may be misinterpreted. Therefore, you must test symmetry, independent storage representation, and behavior on invalid data.

This lesson belongs to the **TypeHandler** chapter and focuses on designing those test layers. The content connects Mappers, `resultMap`, JDBC, null handling, handler registration, and `SqlSession`/transaction lifecycles, applying to both direct Java apps and Spring Boot.

## 1. Objectives

After this lesson, you will be able to:

- Define symmetry by business value rather than Java object reference.
- Distinguish round-trip tests from write-format tests and pre-existing read-data tests.
- Test SQL NULL and unrecognized values under explicit policies.
- Use real Mappers to verify configuration and driver alongside unit tests of the handler.
- Prevent caching or fixture creation from masking conversion code not actually running.
- Pick boundary values for numbers, strings, enums, and temporal types per storage contract.

## 2. Symmetry Must Be Defined by the Contract

Let:

```text
encode: Java value → storage representation
decode: storage representation → Java value
```

For a valid Java value `x`, the expectation is typically:

```text
decode(encode(x)) is equivalent to x in the meaning to preserve.
```

"Equivalent" can mean:

| Data Kind | Quantity to Assert |
| --- | --- |
| Fixed-code enum | Same enum constant |
| Value object | Same business value |
| `BigDecimal` | Same numeric value; scale too if part of the contract |
| Instant | Same instant if DB only keeps instant |
| `LocalDate` | Same calendar date |
| Binary data | Same byte content |

It does not require the read-back object to be the exact same Java instance. It is usually constructed anew from the data.

The reverse direction requires its own decision:

```text
must encode(decode(y)) match y verbatim?
```

If the contract permits normalization, output may be a canonical form instead of keeping the original raw text verbatim. If information loss is forbidden, any discrepancy is a bug. Decide this before writing assertions.

## 3. Why Is Round-Trip Alone Not Enough?

Suppose the real contract is:

```text
NORMAL ↔ N
HIGH   ↔ H
```

Yet both directions of the handler were swapped:

```text
Write NORMAL → H.
Read H → NORMAL.
```

A test writing `NORMAL` and reading back still receives `NORMAL`. However, the DB now contains `H`, and another system following the true contract will interpret it as `HIGH`.

Three complementary checks are needed:

| Check | Primary Bug It Catches |
| --- | --- |
| Java → DB → Java | Direction mismatch, JDBC/mapping error |
| Java → expected DB representation | Wrong code written yet masked by matching bug on read |
| Independent DB fixture → Java | Misreading legacy/external-writer data |

Expected storage codes must be written directly from the published contract, not computed via the `encode` method under test.

## 4. Example: Enum with Stable Storage Codes

### 4.1. Java model

```java
package com.example.shipping;

public enum DeliveryPriority {
    NORMAL("N"),
    HIGH("H");

    private final String databaseCode;

    DeliveryPriority(String databaseCode) {
        this.databaseCode = databaseCode;
    }

    public String getDatabaseCode() {
        return databaseCode;
    }

    public static DeliveryPriority fromDatabaseCode(String code) {
        if ("N".equals(code)) {
            return NORMAL;
        }
        if ("H".equals(code)) {
            return HIGH;
        }
        throw new IllegalArgumentException("Unrecognized priority code");
    }
}
```

Illustrative contract:

```text
N and H are accepted strictly in uppercase.
SQL NULL represents no priority selected yet.
Empty string, code X, lowercase, or strings with whitespace are invalid.
Invalid data must raise an error, never convert to NORMAL.
```

Another system might choose to normalize whitespace/case, yet must publish and test that policy. This example intentionally picks strict rules so invalid-data behavior is clearly visible.

### 4.2. Complete handler

```java
package com.example.shipping;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public class DeliveryPriorityTypeHandler
        extends BaseTypeHandler<DeliveryPriority> {

    @Override
    public void setNonNullParameter(
        PreparedStatement statement,
        int index,
        DeliveryPriority parameter,
        JdbcType jdbcType
    ) throws SQLException {
        statement.setString(index, parameter.getDatabaseCode());
    }

    @Override
    public DeliveryPriority getNullableResult(
        ResultSet resultSet,
        String columnName
    ) throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public DeliveryPriority getNullableResult(
        ResultSet resultSet,
        int columnIndex
    ) throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public DeliveryPriority getNullableResult(
        CallableStatement statement,
        int columnIndex
    ) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private DeliveryPriority decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }
        try {
            return DeliveryPriority.fromDatabaseCode(code);
        } catch (IllegalArgumentException exception) {
            throw new SQLException(
                "priority_code data does not conform to contract",
                exception
            );
        }
    }
}
```

All three read paths follow the same rule. The handler keeps no request state or counters in fields; it can be reused by the configuration.

The error message identifies the invalid condition without necessarily logging the raw payload. For types containing sensitive data, message formatting is also part of the design.

## 5. Mapper Used for Integration Testing

### 5.1. Fixture schema

```sql
CREATE TABLE shipping_request (
    id BIGINT PRIMARY KEY,
    priority_code VARCHAR(8)
);
```

The illustrative schema omits `CHECK` to simulate a legacy data source that may contain bad codes. Length 8 allows creating fixtures with whitespace or unrecognized codes without turning every case into a length error before the handler reads it.

In a production schema, if only `N`/`H`/`null` are allowed, use a `CHECK` constraint after data has been inventoried/cleaned:

```sql
CHECK (priority_code IS NULL OR priority_code IN ('N', 'H'))
```

If `CHECK` already blocks an invalid value, that tests schema constraints rather than testing how the handler reacts when reading corrupt data. Never disable constraints in a live system just to write a test; use an appropriate test fixture or unit-test the `decode` path directly.

### 5.2. JavaBean and interface

```java
package com.example.shipping;

public class ShippingRequestRow {
    private Long id;
    private DeliveryPriority priority;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public DeliveryPriority getPriority() { return priority; }
    public void setPriority(DeliveryPriority priority) {
        this.priority = priority;
    }
}
```

```java
package com.example.shipping;

import org.apache.ibatis.annotations.Param;

public interface ShippingMapper {
    int insert(ShippingRequestRow row);

    ShippingRequestRow findById(@Param("id") Long id);
}
```

### 5.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.shipping.ShippingMapper">

    <resultMap id="shippingRequestMap"
               type="com.example.shipping.ShippingRequestRow"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="priority"
                column="priority_code"
                javaType="com.example.shipping.DeliveryPriority"
                jdbcType="VARCHAR"
                typeHandler="com.example.shipping.DeliveryPriorityTypeHandler" />
    </resultMap>

    <insert id="insert">
        INSERT INTO shipping_request (id, priority_code)
        VALUES (
            #{id,jdbcType=BIGINT},
            #{priority,jdbcType=VARCHAR,typeHandler=com.example.shipping.DeliveryPriorityTypeHandler}
        )
    </insert>

    <select id="findById"
            resultMap="shippingRequestMap"
            useCache="false">
        SELECT id, priority_code
        FROM shipping_request
        WHERE id = #{id,jdbcType=BIGINT}
    </select>

</mapper>
```

The handler is specified locally so the test path stays explicit without relying on a type-based registration elsewhere. When the goal is testing the registry, include cases using the application's actual registration path instead of always specifying locally.

`useCache="false"` on the illustrative query avoids second-level cache hits on verification reads. Opening a fresh session for each read step also avoids receiving cached results from a prior session's local cache.

## 6. Preparing an Observable Write–Read Lifecycle

The test snippets below assume JUnit Jupiter, an isolated schema, per-case reset fixtures, and a `sessionFactory` field initialized with the right Mapper/driver.

Helper writing via Mapper and committing:

```java
private void writeAndCommit(Long id, DeliveryPriority priority) {
    ShippingRequestRow row = new ShippingRequestRow();
    row.setId(id);
    row.setPriority(priority);

    try (org.apache.ibatis.session.SqlSession session =
             sessionFactory.openSession(false)) {
        try {
            ShippingMapper mapper = session.getMapper(ShippingMapper.class);
            org.junit.jupiter.api.Assertions.assertEquals(1, mapper.insert(row));
            session.commit();
        } catch (RuntimeException | Error exception) {
            session.rollback();
            throw exception;
        }
    }
}
```

Helper reading in a fresh session:

```java
private ShippingRequestRow readMapped(Long id) {
    try (org.apache.ibatis.session.SqlSession session =
             sessionFactory.openSession()) {
        return session.getMapper(ShippingMapper.class).findById(id);
    }
}
```

IDs are provided by the caller and do not involve key generation. Each test case needs distinct IDs/data or controlled fixture resets to avoid mistaking duplicate-key errors for TypeHandler errors.

In tests using Spring-managed transactions, do not copy manual commit/rollback calls onto Spring-managed `SqlSession`s. Design transaction completion and verification read sessions according to Spring's actual mechanics, especially when test fixtures roll back automatically at test end.

## 7. Checking Raw Representation Independently of the Read Handler

Helper reading the string via direct JDBC on a fresh session's connection:

```java
private String readRawCode(Long id) throws java.sql.SQLException {
    try (org.apache.ibatis.session.SqlSession session =
             sessionFactory.openSession();
         java.sql.PreparedStatement statement = session.getConnection()
             .prepareStatement(
                 "SELECT priority_code FROM shipping_request WHERE id = ?"
             )) {
        statement.setLong(1, id);

        try (java.sql.ResultSet resultSet = statement.executeQuery()) {
            if (!resultSet.next()) {
                throw new AssertionError("Missing fixture row to inspect");
            }
            return resultSet.getString("priority_code");
        }
    }
}
```

This helper does not pass through `DeliveryPriorityTypeHandler` on read. It reveals which string the column actually holds after the write commits.

When the code is SQL NULL, `getString` returns `null`. Missing rows are reported differently from "row exists with null column"; if both returned `null`, a null test could mask a failed insert.

## 8. Parameterized Tests for Valid Codes and Symmetry

The test source states code expectations as literals from the contract:

```java
static java.util.stream.Stream<org.junit.jupiter.params.provider.Arguments>
validPriorities() {
    return java.util.stream.Stream.of(
        org.junit.jupiter.params.provider.Arguments.of(
            100L, DeliveryPriority.NORMAL, "N"
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            101L, DeliveryPriority.HIGH, "H"
        )
    );
}
```

Write–read and format check test:

```java
@org.junit.jupiter.params.ParameterizedTest
@org.junit.jupiter.params.provider.MethodSource("validPriorities")
void writesExpectedCodeAndReadsBack(
    Long id,
    DeliveryPriority input,
    String expectedCode
) throws java.sql.SQLException {
    writeAndCommit(id, input);

    org.junit.jupiter.api.Assertions.assertEquals(
        expectedCode,
        readRawCode(id)
    );

    ShippingRequestRow actual = readMapped(id);
    org.junit.jupiter.api.Assertions.assertNotNull(actual);
    org.junit.jupiter.api.Assertions.assertEquals(input, actual.getPriority());
}
```

Do not compute `expectedCode` using `input.getDatabaseCode()` inside this case if the goal is guarding the published code table. If both the getter and handler were edited wrongly together, an expectation derived from the getter would shift along with the bug.

Do not use `.ordinal()` as the expected code for an example storing `N`/`H`. Those two representations have completely different contracts.

## 9. Reading Fixtures Not Created by the Handler Under Test

Raw data must be inserted to verify the decoder interprets external sources properly.

An illustrative helper writing directly via JDBC inside a self-managed `SqlSession`:

```java
private void insertRawCode(Long id, String code) throws java.sql.SQLException {
    try (org.apache.ibatis.session.SqlSession session =
             sessionFactory.openSession(false)) {
        try (java.sql.PreparedStatement statement = session.getConnection()
                 .prepareStatement(
                     "INSERT INTO shipping_request (id, priority_code) VALUES (?, ?)"
                 )) {
            statement.setLong(1, id);
            if (code == null) {
                statement.setNull(2, java.sql.Types.VARCHAR);
            } else {
                statement.setString(2, code);
            }
            statement.executeUpdate();
            session.commit(true);
        } catch (java.sql.SQLException | RuntimeException exception) {
            session.rollback(true);
            throw exception;
        }
    }
}
```

`commit(true)`/`rollback(true)` in the helper force transaction handling because direct JDBC operations are not necessarily tracked by MyBatis as executor-routed writes. This code is for test-managed sessions, not Spring-managed sessions.

Independent read test:

```java
insertRawCode(200L, "N");
insertRawCode(201L, "H");

assertEquals(DeliveryPriority.NORMAL, readMapped(200L).getPriority());
assertEquals(DeliveryPriority.HIGH, readMapped(201L).getPriority());
```

The `N`/`H` fixtures do not call the `encode` method or Mapper insert under test. Thus, a decoder that swapped `N`/`H` will be caught even if the encoder also swapped them.

## 10. Testing Null as a Distinct Contract Value

With the example's nullable schema:

```java
writeAndCommit(102L, null);

assertNull(readRawCode(102L));

ShippingRequestRow actual = readMapped(102L);
assertNotNull(actual);
assertNull(actual.getPriority());
```

You can add a null fixture via `insertRawCode` to test the read direction independently.

Null must be distinguished from:

```text
Empty string.
Whitespace-only string.
Code N representing NORMAL.
No row matching the queried id.
```

If schema or business rules forbid null, expectations differ: validation or DB constraints must reject it. Do not write a passing null round-trip test for a genuinely `NOT NULL` contract by disabling constraints just to make the test green.

For numeric handlers using `getInt` or `getLong`, also check `wasNull()` so SQL NULL does not become `0`. For `String` in this example, `getString` returns `null` directly, so `decode` can check that value directly.

## 11. Invalid Data Must Produce a Specific Response

Under the chosen contract, codes such as `X`, empty strings, lowercase, and strings with whitespace are rejected on read.

Parameterized test example, assuming fixture id 300 is reset independently before each run:

```java
@org.junit.jupiter.params.ParameterizedTest
@org.junit.jupiter.params.provider.ValueSource(strings = {"X", "", " N ", "n"})
void rejectsUnsupportedDatabaseCodes(String invalidCode)
        throws java.sql.SQLException {
    insertRawCode(300L, invalidCode);

    org.apache.ibatis.exceptions.PersistenceException failure =
        org.junit.jupiter.api.Assertions.assertThrows(
            org.apache.ibatis.exceptions.PersistenceException.class,
            () -> readMapped(300L)
        );

    org.junit.jupiter.api.Assertions.assertTrue(
        hasCause(failure, java.sql.SQLException.class)
    );
}
```

A cause-traversal helper:

```java
private static boolean hasCause(
    Throwable failure,
    Class<? extends Throwable> expectedType
) {
    for (Throwable current = failure;
            current != null;
            current = current.getCause()) {
        if (expectedType.isInstance(current)) {
            return true;
        }
    }
    return false;
}
```

The example uses MyBatis directly through `SqlSessionFactory`, so it expects exceptions matching that layer. With Spring integration performing exception translation, assert the Spring exception family used at the application boundary; do not force every configuration to produce the exact same outermost wrapper.

Merely asserting any `Exception` lets tests pass on connection errors, missing tables, or duplicate fixture keys. Verify the cause and, when needed, stable error info intentionally exposed by the handler.

Do not insist on matching verbatim full driver messages or every wrapper layer, as they can vary across environments without changing the data-handling contract.

## 12. Invalid Java Inputs Differ from Invalid DB Reads

With the enum in the example, any valid `DeliveryPriority` value already belongs to the Java constant set. An API string such as `"RUSH"` does not turn itself into a malformed enum constant to pass into the handler.

Identify which layer is responsible:

| Kind of Invalid Data | Layer Usually Tested |
| --- | --- |
| API string cannot map to enum | Binding/validation at API boundary |
| Value object violates invariant | Constructor/factory or domain validation |
| Value exceeds DB column | Contract validation and schema constraints |
| Legacy/unrecognized code in DB | Decoder/TypeHandler when reading |
| Incompatible parameter type | Mapper signature and mapping config |

Do not try to write a bad-data read test by calling Mapper insert with a valid enum and expecting it to produce a corrupt code. Inject fixtures at the exact layer under test.

Likewise, a handler accepting a valid value object is not responsible for replacing all application validation. Still, it must react cleanly if DB data cannot reconstruct that value object.

## 13. Unit Tests and Integration Tests Have Different Roles

### 13.1. Handler unit tests

You can use mock JDBC to verify:

- Writing `NORMAL` calls the right setter with string `N` and the right parameter index.
- Every read overload returns the same result for `N`/`H`/null.
- Unrecognized codes raise errors per policy.
- No mutable state leaks into subsequent conversions.

When unit-testing null handling on `BaseTypeHandler`, go through the appropriate parameter API such as `setParameter` with the required `JdbcType`. Do not pass `null` directly into `setNonNullParameter` and treat that reaction as MyBatis's null contract.

### 13.2. Integration tests through a real Mapper

Necessary to confirm:

- Placeholders and `resultMap` actually select the handler.
- `JavaType`/`JdbcType` and column types are driver-compatible.
- Null parameters are transmitted properly.
- Strings remain verbatim per contract without column rules like padding changing them unexpectedly.
- Real query results pass through the decoder.
- Transactions and fixtures let you observe state at the right moment.

If the app uses package/annotation/registry registration, include tests exercising that exact configuration path. Specifying the handler locally in every test can hide missing scanner configuration in the app.

Mocking a Mapper to return a canned `ShippingRequestRow` tests none of the JDBC conversion paths.

## 14. Reasons Round-Trip Tests Can Mislead

| Scenario | Problem |
| --- | --- |
| Only comparing input object after insert | The object still holds its data without decoder running |
| Reading cached results | May bypass JDBC/read handler unlike intended test |
| Fixtures generated via encoder itself | Swapped code tables on both sides mask each other |
| Testing only one enum value | Fails to verify all codes and easily swapped pairs |
| Checking only that no exception occurred | Wrong values can still read back without error |
| Comparing Java object references | Does not reflect the value contract |
| Normalizing all invalid data to a default | Tests pass while information is silently lost |
| Catching/accepting any exception | Fixture setup bugs get mistaken for data errors |
| Reading on another connection before commit | Uncommitted rows invisible per transaction isolation |
| Test DB differs from deployment DB | Types, nulls, and driver behavior may differ |

Start from the contract and control the execution path, rather than piling on assertions until tests merely look numerous.

## 15. Extending the Matrix to Other Types

A symmetry test suite must account for both allowed and disallowed information loss:

| Type Group | Valid/Boundary Values | Invalid or Lossy Cases to Test |
| --- | --- | --- |
| `BigDecimal` | `0`, negative if allowed, precision/scale limits | Uncontracted rounding, exceeding column range |
| String | Unicode, boundary length, empty if valid | Truncation, encoding, undeclared normalization |
| Numeric/string-code enum | All published codes, historical fixtures | Unrecognized code, confusing ordinal with stable code |
| Date/time | Leap day, fractional digits at precision, non-UTC offset | Lost precision, wrong instant/local semantics |
| Binary | Empty, non-text bytes | Charset conversion or truncation |
| JSON/value object | Valid structure, optional fields | Unparseable content, incompatible schema |

For `BigDecimal`, `compareTo == 0` checks numeric value; check scale separately when that is part of the contract. For instants, compare same instant if the DB does not keep the original offset. Do not apply the same assertion to every data type.

If the contract intentionally normalizes, write one test confirming the canonical form and another protecting parts that must not be lost. Do not write tests tolerating arbitrary differences just because "the database might change it."

## 16. Handling Bad Legacy Data and Operations

A handler encountering an unrecognized code can fail an entire query if results include that row. Applications must pick a policy based on need:

- Raise an error and flag data needing cleanup.
- Use a well-designed unrecognized-value model that preserves necessary details.
- Use a separate raw-read/inventory flow to assist cleaning legacy data.

Never return `NORMAL` or `null` just so queries keep running if doing so hides errors and alters business decisions.

When cleaning data, inventory raw values and evidence-backed code tables before converting. A handler is never the place to secretly `UPDATE` rows while reading a `ResultSet`.

For sensitive data, logs should identify the failing field/format without leaking raw content. Tests can verify error messages omit sensitive values if the application requires that.

## 17. Workflow for Building a TypeHandler Test Suite

1. Write down the Java ↔ storage representation table and null policy.
2. Identify the quantity to preserve: value, scale, instant, bytes, or code.
3. Write write-side cases and compare raw DB data against independent expectations.
4. Create DB fixtures without going through the encoder to test the read side.
5. Add round-trip checks through real Mappers.
6. Inject out-of-contract values at the right layer and verify concrete responses.
7. Control transactions, session/cache lifecycles, and fixture resets.
8. Verify registration scope does not alter behavior of unrelated properties.

Each step produces distinct evidence. You do not need to turn every tiny rule into one huge fixture, yet you must know which test protects the algorithm, configuration, driver, and legacy data compatibility.

## 18. Practice Exercises

### Exercise 1: catch symmetric errors

Intentionally swap `N`/`H` codes on both write and read in a practice branch. Identify which round-trip test still passes and which raw-representation/independent-fixture tests catch it.

### Exercise 2: null is not a default

Design a nullable numeric or enum handler. Write assertions distinguishing SQL NULL, `0` or the first code, and a missing row in the table.

### Exercise 3: invalid data at the right layer

A production column has a `CHECK` blocking code `X`. Propose how to test the decoder on invalid legacy data without disabling constraints in a running system, while still keeping a separate test for `CHECK`.

### Exercise 4: normalization contract

A handler allows strings with leading/trailing spaces to be normalized. Write the expected encode/decode relationship and test data confirming intentional normalization without altering inner content.

### Exercise 5: driver and verification session

Set up a test writing via Mapper, committing, reading raw data, and reading mapped data in a new session. Explain why reading on another connection before commit or only inspecting the input object does not prove the TypeHandler works in both directions.

## 19. Key Takeaways

TypeHandler testing must confirm both symmetry and the independent storage representation contract. Same-version write–read can mask a wrong code table on both sides.

Use raw fixtures, check actual stored values, verify null, and test responses to invalid data. Control sessions/transactions and go through real Mapper configs so test results reflect the full conversion path you rely on.
