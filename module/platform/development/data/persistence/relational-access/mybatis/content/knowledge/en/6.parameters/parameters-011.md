# Handling Null and Driver-Compatible JDBC Types

## 1. Why Must Null Be Designed Explicitly?

In the MYBATIS module, applications write SQL directly while MyBatis binds parameters and maps results back to Java objects. A statement may work fine when a parameter has a value and fail immediately when that same parameter is `null`. The cause can lie in how JDBC accepts data types, SQL semantics, or the business contract—not necessarily a misspelled parameter name.

For example:

```xml
UPDATE customer_profile
SET nickname = #{nickname}
WHERE id = #{id}
```

When `nickname` is a `String`, the handler can invoke the string-oriented JDBC API. When it is `null`, there is no runtime value to infer a type from; the `null`-handling path needs a JDBC type compatible with the driver.

A clearer declaration for a string column is:

```xml
SET nickname = #{nickname,jdbcType=VARCHAR}
```

This specifies the type during binding. It does not decide whether `null` is allowed by business rules, does not turn equality into `IS NULL`, and does not trigger a column's default value.

This lesson belongs to the **Parameters** chapter and focuses on the relationship between Java `null`, SQL `NULL`, `jdbcType`, `jdbcTypeForNull`, `TypeHandler`, and the JDBC driver. The goal is writing consistent parameter contracts rather than fixing `null` errors by altering values or global settings haphazardly.

After this lesson, you will be able to:

- Distinguish a missing value, assigning SQL `NULL`, and omitting a filter condition.
- Declare JDBC types for nullable parameters.
- Explain the role and limits of `jdbcTypeForNull`.
- Recognize binding errors, driver type errors, and data-constraint errors.
- Design tests covering both `null` and non-null inputs on the target driver.

## 2. Three Layers of Meaning to Distinguish

| Layer | What Does `null` Mean? | Question to Answer |
| --- | --- | --- |
| Java | Reference pointing to no object | Is the input optional or invalid? |
| JDBC | `null` value sent to a parameter slot | Which JDBC type code does the driver need for binding? |
| SQL / Business | `NULL` value, omitting a filter, or an update intent | Should we search `NULL`, store `NULL`, or leave existing data untouched? |

A Java `null` variable does not carry all the intents in the bottom row by itself. Application code and SQL must define them.

### 2.1. Null Is Neither an Empty String Nor Zero

Do not turn `null` into `""`, `0`, `false`, or a dummy date just to dodge a JDBC error, unless that is genuinely the designed data convention. Those values carry different meanings and discard information.

In this lesson's PostgreSQL examples, an empty string and SQL `NULL` are two distinct values. Do not generalize empty-string behavior across all database engines; check the semantics of your target database.

### 2.2. Primitives Cannot Represent Null

`int`, `long`, and `boolean` cannot hold Java `null`. If data can be absent, use an appropriate wrapper such as `Integer`, `Long`, or `Boolean`.

For example, `Boolean active` can represent three states: no filter provided, filter `true`, and filter `false`. A primitive `boolean` only has `true`/`false` and cannot represent skipping the filter on its own.

Unboxing a `null` wrapper to a primitive fails in Java before JDBC is even reached. Changing `jdbcType` cannot fix an unboxing error.

## 3. How Does MyBatis Reach setNull?

On the standard JDBC parameter-handling path, the flow works conceptually as follows:

1. MyBatis has the SQL and the invocation's list of parameter mappings.
2. Each mapping specifies the value path, handler, and `jdbcType` if declared.
3. `ParameterHandler` resolves the value from the parameter object or dynamic SQL additional parameters.
4. If the value is `null` and the mapping lacks a `jdbcType`, the `jdbcTypeForNull` setting is used as the fallback type.
5. The `TypeHandler` receives the value and type, then invokes the corresponding JDBC API.

```mermaid
flowchart TD
    A[Parameter value and ParameterMapping] --> B{Is value null?}
    B -->|No| C[TypeHandler handles actual value]
    B -->|Yes| D{Does mapping have jdbcType?}
    D -->|Yes| E[Use declared type]
    D -->|No| F[Use jdbcTypeForNull]
    E --> G[TypeHandler and appropriate JDBC setNull API]
    F --> G
    C --> H[PreparedStatement]
    G --> H
```

In the standard `BaseTypeHandler` mechanism, a `null` value takes the path that calls `PreparedStatement.setNull(index, sqlType)`. A non-null value goes into the handler's `setNonNullParameter(...)`.

At the JDBC level, compare conceptually:

```java
// String value with data.
preparedStatement.setString(1, "An");

// Null value for a string-typed position.
preparedStatement.setNull(1, java.sql.Types.VARCHAR);
```

This illustrates the JDBC API, not code you write manually inside a Mapper. MyBatis and the handler perform binding from metadata.

### Why Do Non-Null Calls Succeed While Null Calls Fail?

When a value is present, the handler can call `setString`, `setBigDecimal`, or a matching setter. When `null`, a generic type code might be rejected by the driver in that context. Both calls take different JDBC branches despite using the same statement.

Never conclude a driver accepts every `null` just because you tested a parameter set filled entirely with non-null values.

## 4. Declaring jdbcType on the Placeholder

```xml
INSERT INTO customer_profile (id, display_name, nickname, birth_date, credit_limit)
VALUES (
  #{id,jdbcType=BIGINT},
  #{displayName,jdbcType=VARCHAR},
  #{nickname,jdbcType=VARCHAR},
  #{birthDate,jdbcType=DATE},
  #{creditLimit,jdbcType=DECIMAL}
)
```

`jdbcType` uses the JDBC type enum names understood by MyBatis. It is not a Java class name or an arbitrary DDL-specific type name.

| Common Java Type | Typical JDBC Type | Notes |
| --- | --- | --- |
| `String` | `VARCHAR` | Choose per column type and driver API |
| `Integer` | `INTEGER` | `null` differs from zero |
| `Long` | `BIGINT` | Must fit column value range |
| `BigDecimal` | `DECIMAL` or `NUMERIC` | Precision/scale belong to data design |
| `Boolean` | `BOOLEAN` or database-supported equivalent | Do not assume all databases store `Boolean` identically |
| `LocalDate` | `DATE` | Requires handler/driver support for date mapping |
| `LocalDateTime` | `TIMESTAMP` | Carries no time-zone metadata |
| `OffsetDateTime` | `TIMESTAMP_WITH_TIMEZONE` when suitably supported | Check column semantics, handler, and driver |
| `byte[]` | `VARBINARY` or `BLOB` per design | Do not treat both binary storage mechanisms as identical on every driver |

This table is a starting reference, not a sufficient rule for all databases. For specialized types like JSON, UUID, arrays, or user-defined types, verify how the driver and `TypeHandler` represent them.

### 4.1. javaType and jdbcType Solve Different Problems

You can also declare the Java type when genuinely needed—for example, when a `Map` input lacks static type metadata:

```xml
#{nickname,javaType=java.lang.String,jdbcType=VARCHAR}
```

`javaType` assists in choosing or describing the Java type. `jdbcType` describes the JDBC type used during binding. Adding only `javaType` does not guarantee satisfying the driver's JDBC type requirement for `null`.

With a JavaBean having typed getters, MyBatis already knows the Java type. Do not clutter every placeholder with redundant attributes just to make XML verbose.

### 4.2. jdbcType Does Not Change DDL or Validation

`jdbcType=VARCHAR` does not make a `NOT NULL` column accept `null`. If `null` is bound cleanly yet the database rejects it for violating a constraint, that is a different class of error from an invalid JDBC type code.

Likewise, `jdbcType=DECIMAL` does not verify non-negative amounts or perform business rounding. The handler and database may convert or fail, but the application still needs an explicit data contract.

### 4.3. String Types and Unicode

Do not assume every `String` must use `NVARCHAR`, or that `VARCHAR` always corrupts Vietnamese diacritics. Text storage depends on database, encoding, column type, and driver.

Choose column types and JDBC types matching your actual platform. Test both accented characters and `null` inputs when verifying a text mapping.

## 5. jdbcTypeForNull: The Global Fallback Type

```xml
<settings>
  <setting name="jdbcTypeForNull" value="OTHER"/>
</settings>
```

`OTHER` is the standard default value in MyBatis for this setting. It corresponds to `java.sql.Types.OTHER`, whose numeric code is `1111`.

The setting is used on the standard path when a value is `null` and the parameter mapping has no specific `jdbcType`. If the placeholder declares `jdbcType=VARCHAR`, the mapping's local type takes precedence for that parameter.

### 5.1. OTHER Is Not a Universal Null Type

Some drivers accept `OTHER` in many scenarios, while other drivers or column types reject it. If an error occurs only on `null` parameters and mentions type code `1111`, check whether the execution path is using `Types.OTHER`.

Do not conclude `OTHER` is always wrong: it also has legitimate uses in database-specific mappings. The question is compatibility with the specific parameter and driver.

### 5.2. Changing It Globally Requires Checking the Entire Configuration

An alternative configuration could be:

```xml
<settings>
  <setting name="jdbcTypeForNull" value="NULL"/>
</settings>
```

This is an option to verify against the target driver, not a universal fix for every application. `NULL` is a generic JDBC type code; it is not a full substitute for knowing whether a column is a string, date, number, or custom type.

Setting it globally to `VARCHAR` might help one string statement while breaking numeric, date, or specialized parameters elsewhere. When a placeholder knows its column and type, declaring it locally expresses the contract more clearly.

| Option | Scope of Impact | When to Use |
| --- | --- | --- |
| `jdbcType` on placeholder | One parameter of one statement | When the required bind type is known |
| `jdbcTypeForNull` | All `null` parameters lacking a specific type in that `Configuration` | When a verified policy exists for that driver/configuration |
| Custom `TypeHandler` | Registered type group or mapping | When standard conversion APIs are insufficient |

The setting belongs to a factory's `Configuration`. With multiple data sources and different drivers, do not assume a change on factory A fits or applies automatically to factory B.

## 6. Three Different Designs for a Null Filter

### 6.1. Null Means Omit the Filter

```xml
<select id="search" resultMap="profileMap">
  SELECT id, display_name, nickname, birth_date, credit_limit
  FROM customer_profile
  <where>
    <if test="nickname != null">
      nickname = #{nickname,jdbcType=VARCHAR}
    </if>
  </where>
</select>
```

This illustrative fragment assumes an appropriate result map exists. Passing a `null` nickname means no nickname condition is applied, not searching for rows with a `NULL` nickname. In real queries, still retain required scope conditions and result limits per application contract.

### 6.2. Null Means Search for Rows with SQL NULL

```xml
<choose>
  <when test="nickname != null">
    WHERE nickname = #{nickname,jdbcType=VARCHAR}
  </when>
  <otherwise>
    WHERE nickname IS NULL
  </otherwise>
</choose>
```

These are two different SQL shapes. The `null` branch contains no `nickname` placeholder, so binding a `null` value does not occur at that slot.

### 6.3. Null Is an Invalid Input

When looking up by a key or required identifier, reject `null` before calling the Mapper. Do not silently drop the ID condition and turn a single-record lookup into a broad query.

All three designs can be right in different APIs. Pick one meaning and reflect it in the contract; do not expect `jdbcType` to decide business intent on its own.

## 7. Complete Example of Nullable Parameters

This example uses PostgreSQL and Java's `java.time` API. To run it in a standalone application, you need MyBatis with matching handlers, a JDBC driver, and an appropriate factory/`DataSource`.

### 7.1. Sample Schema

```sql
CREATE TABLE customer_profile (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL,
    nickname VARCHAR(100),
    birth_date DATE,
    credit_limit NUMERIC(18, 2) CHECK (credit_limit >= 0),
    note VARCHAR(200) DEFAULT 'No note'
);

INSERT INTO customer_profile
    (id, display_name, nickname, birth_date, credit_limit)
VALUES
    (1, 'Nguyễn Minh An', 'An', DATE '2000-05-10', 1000000.00),
    (2, 'Trần Thu Hà', NULL, NULL, NULL);
```

`display_name` is required, whereas `nickname`, `birth_date`, and `credit_limit` are nullable. The `note` column has a default value, used later to distinguish omitting a column from passing `NULL`.

### 7.2. JavaBean

```java
package example.mybatis;

import java.math.BigDecimal;
import java.time.LocalDate;

public class CustomerProfile {
    private Long id;
    private String displayName;
    private String nickname;
    private LocalDate birthDate;
    private BigDecimal creditLimit;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }

    public LocalDate getBirthDate() {
        return birthDate;
    }

    public void setBirthDate(LocalDate birthDate) {
        this.birthDate = birthDate;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    public void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }
}
```

Reference types allow representing missing data. `creditLimit=null` and `creditLimit=BigDecimal.ZERO` are two distinct states.

### 7.3. Mapper Interface

```java
package example.mybatis;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerProfileMapper {
    int insert(CustomerProfile profile);

    CustomerProfile findById(@Param("id") long id);

    List<CustomerProfile> findByNickname(@Param("nickname") String nickname);

    int updateOptionalFields(
            @Param("id") long id,
            @Param("nickname") String nickname,
            @Param("birthDate") LocalDate birthDate,
            @Param("creditLimit") BigDecimal creditLimit);
}
```

The contract of `updateOptionalFields` is **replace all three values**, where `null` means setting SQL `NULL`. This is not a `PATCH` method where `null` means keep unchanged.

The contract of `findByNickname(null)` is finding rows where `nickname` is `NULL`. An API wanting to omit the filter on `null` needs a separate statement or a clearer conditional contract.

### 7.4. Mapper XML

Place the resource at `mapper/CustomerProfileMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.CustomerProfileMapper">
  <resultMap id="profileMap" type="example.mybatis.CustomerProfile">
    <id property="id" column="id"/>
    <result property="displayName" column="display_name"/>
    <result property="nickname" column="nickname"/>
    <result property="birthDate" column="birth_date"/>
    <result property="creditLimit" column="credit_limit"/>
  </resultMap>

  <sql id="profileColumns">
    id, display_name, nickname, birth_date, credit_limit
  </sql>

  <insert id="insert">
    INSERT INTO customer_profile
      (id, display_name, nickname, birth_date, credit_limit)
    VALUES
      (#{id,jdbcType=BIGINT},
       #{displayName,jdbcType=VARCHAR},
       #{nickname,jdbcType=VARCHAR},
       #{birthDate,jdbcType=DATE},
       #{creditLimit,jdbcType=DECIMAL})
  </insert>

  <select id="findById" resultMap="profileMap">
    SELECT <include refid="profileColumns"/>
    FROM customer_profile
    WHERE id = #{id,jdbcType=BIGINT}
  </select>

  <select id="findByNickname" resultMap="profileMap">
    SELECT <include refid="profileColumns"/>
    FROM customer_profile
    <choose>
      <when test="nickname != null">
        WHERE nickname = #{nickname,jdbcType=VARCHAR}
      </when>
      <otherwise>
        WHERE nickname IS NULL
      </otherwise>
    </choose>
    ORDER BY id
  </select>

  <update id="updateOptionalFields">
    UPDATE customer_profile
    SET nickname = #{nickname,jdbcType=VARCHAR},
        birth_date = #{birthDate,jdbcType=DATE},
        credit_limit = #{creditLimit,jdbcType=DECIMAL}
    WHERE id = #{id,jdbcType=BIGINT}
  </update>
</mapper>
```

In a core configuration already containing an environment/`DataSource`, register:

```xml
<mappers>
  <mapper resource="mapper/CustomerProfileMapper.xml"/>
</mappers>
```

Key nullable parameters already specify local types. There is no need to change `jdbcTypeForNull` globally just so this example relies on one shared fallback type for every column.

### 7.5. Inserting with Null and Reading Back

```java
CustomerProfile profile = new CustomerProfile();
profile.setId(1001L);
profile.setDisplayName("Lê Minh Anh");
profile.setNickname(null);
profile.setBirthDate(null);
profile.setCreditLimit(null);

try (org.apache.ibatis.session.SqlSession session = factory.openSession(
        org.apache.ibatis.session.ExecutorType.SIMPLE, false)) {
    try {
        CustomerProfileMapper mapper =
                session.getMapper(CustomerProfileMapper.class);
        int inserted = mapper.insert(profile);
        if (inserted != 1) {
            throw new IllegalStateException("Failed to insert exactly one profile");
        }

        CustomerProfile stored = mapper.findById(1001L);
        if (stored == null || stored.getNickname() != null
                || stored.getBirthDate() != null
                || stored.getCreditLimit() != null) {
            throw new IllegalStateException("Null result does not match contract");
        }

        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

`factory` is a factory constructed by the application. ID `1001` must not already exist during the test. The example reads within the same transaction to inspect written data; when verifying committed data from another connection, add a separate read step with a new session.

The example picks the `SIMPLE` executor so the affected row count is immediately meaningful upon invocation. With `BATCH`, inspect counts at the appropriate flush/commit point.

### 7.6. Clearing Optional Values with Null

```java
int changed = mapper.updateOptionalFields(
        1L,
        null,
        java.time.LocalDate.of(2000, 5, 10),
        null);
```

Per the contract, `nickname` and `credit_limit` are set to `NULL`, while `birth_date` takes the supplied value. If the intent is to change only `nickname` while leaving other fields intact, use a dedicated API or a `PATCH` model rather than passing `null` to mean "unchanged" into this method.

Write calls still require an appropriate transaction boundary. Proper binding does not commit automatically or bypass database constraints.

## 8. Distinguishing Assigning NULL, Leaving Unchanged, and Default Values

### 8.1. Omitting a Column from INSERT Differs from Passing NULL

For the `note` column with a default in the example schema:

```sql
-- Omit note: database can apply the declared default.
INSERT INTO customer_profile (id, display_name)
VALUES (2001, 'Profile A');

-- Explicitly pass SQL NULL: this is a value sent for the column.
INSERT INTO customer_profile (id, display_name, note)
VALUES (2002, 'Profile B', NULL);
```

In this PostgreSQL example, Profile A receives the default, while Profile B gets `note = NULL`. Do not expect `jdbcType=VARCHAR` or `jdbcTypeForNull=NULL` to activate the default instead of sending `NULL`.

Nor is the SQL keyword `DEFAULT` a `String` to pass via `#{note}`. Binding the string `"DEFAULT"` sends string data; using the keyword requires writing the corresponding SQL syntax.

### 8.2. PATCH Needs Presence State

A single nullable field cannot fully express three intents:

| Field Present in Input? | Value | Intent |
| --- | --- | --- |
| No | N/A | Keep existing data |
| Yes | `null` | Assign SQL `NULL` |
| Yes | Non-null | Assign new value |

You can use a DTO with flags such as `nicknameSpecified` and `birthDateSpecified` alongside nullable values. The request-parsing layer must preserve presence information when populating the DTO.

An alternative XML fragment could be:

```xml
<update id="patchOptionalFields">
  UPDATE customer_profile
  <set>
    <if test="patch.nicknameSpecified">
      nickname = #{patch.nickname,jdbcType=VARCHAR},
    </if>
    <if test="patch.birthDateSpecified">
      birth_date = #{patch.birthDate,jdbcType=DATE},
    </if>
  </set>
  WHERE id = #{id,jdbcType=BIGINT}
</update>
```

This snippet assumes a Mapper contract with parameters `id` and `patch` and a DTO with matching getters. Before calling, the service must ensure `patch` exists and at least one update flag is set; otherwise `<set>` produces no usable `SET` clause. The service can reject empty patches or treat them as a no-op per application contract.

Do not use `patch.nickname != null` if the API needs the ability to clear `nickname`. That condition only selects non-null values and loses the intent to assign `NULL`.

### 8.3. COALESCE Is a Semantic Decision

```sql
SET nickname = COALESCE(?, nickname)
```

This means a `null` value retains the old `nickname`. That fits if it is the desired contract, but it can no longer express clearing `nickname` to `NULL`.

Similarly, substituting `NULL` with a dummy string on both sides of a comparison can make two distinct states appear identical. Do not use `COALESCE` just to mask an undecided `null` contract.

## 9. Custom TypeHandlers and Database-Specific Types

### 9.1. Null Does Not Pass Through setNonNullParameter

If a handler extends `BaseTypeHandler`, `setNonNullParameter(...)` only runs for non-null values on the standard path. Adding a `null` check inside that method will not fix the `null` path that the base class already handles beforehand.

If a driver or type requires special handling on `null`, check `jdbcType` metadata and the handler's `null` path in the appropriate API. Do not fix only the non-null conversion branch and assume both cases are covered.

### 9.2. OTHER Does Not Automatically Describe Every Custom Type

Types like UUID, JSON, arrays, or user-defined types may require specialized typed objects, specific JDBC APIs, or application-provided handlers.

Merely specifying `jdbcType=OTHER` does not guarantee all of them are transmitted properly. DDL type, Java type, handler, JDBC type code, and driver behavior must all align.

For a specialized type, define both paths clearly:

- Which API and representation send a populated value.
- Which type or mechanism sends `null` in a way the driver accepts.

Register the handler on the right `Configuration` before use. When multiple factories use different drivers, evaluate suitability per data source rather than treating one handler as a universal global default.

## 10. Reading SQL NULL Back into Java

This lesson focuses on parameters, but the read direction also needs a consistent contract. In JDBC, primitive getters like `getInt` require checking `wasNull()` to distinguish SQL `NULL` from zero:

```java
int raw = resultSet.getInt("optional_count");
Integer value = resultSet.wasNull() ? null : raw;
```

MyBatis's built-in handlers handle reading `null` properly for their respective types. When writing a custom handler, test the read direction alongside the write direction.

Choose wrapper or reference types for nullable properties. Mapping a nullable column into a primitive can hide missing values behind default initial values or cause issues depending on the mapping path; it is not a model that preserves `null` fidelity.

`callSettersOnNulls` controls invoking setters / setting `null` entries when mapping results. It does not control `PreparedStatement.setNull` for input parameters and does not replace `jdbcTypeForNull`.

A query returning zero rows also differs from a row that exists with a `NULL` column. In the example, `findById` may return an object whose `nickname` is `null`; if no matching ID exists, there is no profile to read. Do not conflate those two business meanings.

## 11. Diagnosing Errors at the Right Layer

### 11.1. Start from the Statement and Parameter Position

Record the statement ID, failing parameter index, property path, known Java type, and declared `jdbcType`. Inspect the dynamically generated SQL because placeholder order can shift depending on input.

Do not simply look at the third column in an `INSERT` list and assume it always corresponds to parameter 3 across other statements. One value can be reused multiple times, and dynamic branches can add or remove placeholders.

### 11.2. Distinguish True Null from an Unresolved Value

A key that exists with a `null` value differs from a parameter name that does not exist. For example, XML writing `#{profile.nickname}` when the root object has no `profile` wrapper is a binding error.

Changing `jdbcTypeForNull` will not fix a `@Param` name, a missing getter, or a wrong parameter path. You must resolve the right value before choosing the type used to bind `null`.

### 11.3. Isolation Table

| Symptom | What to Check | Resolution |
| --- | --- | --- |
| Fails only when value is `null` | `jdbcType` on mapping and fallback type | Declare explicit type and verify with driver |
| Error mentions type code `1111` | Is `Types.OTHER` being used? | Compare column type requirements and handler |
| Parameter or getter not found | Input shape, `@Param`, paths | Fix the binding contract |
| `NOT NULL` constraint violated | Is `null` allowed by column and business rules? | Fix validation or data design |
| No results when passing `null` to equality | SQL `NULL` semantics | Use `IS NULL`, omit filter, or reject input |
| Passed `null`, yet old data remains | SQL uses `COALESCE` or omits field on `null` | Review update/`PATCH` contract |
| Expected default, got `NULL` | `INSERT` explicitly sent `NULL` for the column | Omit the column or use SQL `DEFAULT` per design |
| Number/date `null`s fail after setting global `VARCHAR` | Global fallback does not fit every column | Declare types per mapping as needed |
| Custom type works non-null, fails on `null` | Handler only handles non-null path | Inspect `null` branch and driver API separately |
| Reads `NULL` as zero/`false` unexpectedly | Primitive property or read handler | Keep nullable type and handle `wasNull` properly |

Read the full exception cause chain. MyBatis may wrap a JDBC or mapping error in an outer exception; the top-level message alone is rarely enough to pinpoint the root cause.

Do not log credentials or full user profiles just to debug a `null` type error. Statement metadata, parameter names, types, and presence/absence flags are usually enough for initial isolation.

## 12. Configuration in Spring Boot and Multiple Drivers

With a compatible MyBatis starter, the corresponding property can be expressed as:

```properties
mybatis.configuration.jdbc-type-for-null=OTHER
```

That value illustrates the configuration key, not a recommendation that every driver should use `OTHER`. When using `config-location`, place settings in your chosen configuration source and avoid conflicting overlaps with `mybatis.configuration.*`.

Spring managing the `DataSource` and transactions does not remove JDBC parameter-type requirements. Mapper beans still execute through actual handlers and drivers.

With multiple manually configured factories, verify the effective setting on the exact factory:

```java
System.out.println(factory.getConfiguration().getJdbcTypeForNull());
```

This value is only the fallback. To see which type a specific parameter uses, inspect the statement's parameter mapping and corresponding handler.

If your test environment uses a different database or driver than production, `null` succeeding in tests does not prove production accepts the same JDBC type. Run test cases against the target driver for critical data paths.

## 13. Behavior Test Matrix

| Case | What to Verify |
| --- | --- |
| Populated string with Vietnamese diacritics | Written and read intact |
| `null` string in nullable column | Driver accepts it and stores `NULL` |
| Empty string | Behaves according to target database and contract |
| Populated date and `null` date | Handler with `DATE` type handles both paths |
| Populated decimal and `null` decimal | Preserves value, desired scale, and absence info |
| `null` in `NOT NULL` column | Rejected at the right layer, not masked with dummy data |
| `null` filter | Searches `NULL`, omits filter, or raises error per contract |
| `PATCH` missing field vs. `null` field | Preserving and clearing data are clearly distinguished |
| `INSERT` omitting column vs. passing `NULL` | Default value and `NULL` match design |
| Batch with interleaved `null` elements | Flush/commit and every binding succeed |
| Custom type | Handler handles both `null` and non-null on real driver |

For batches, test both cases where the first element is `null` and where the first element is non-null. The goal is verifying handler and statement-preparation paths under real configuration, rather than assuming one successful ordering covers all orderings.

Mocking the Mapper confirms the service passes `null` as intended, but does not prove the JDBC driver accepts the chosen type code. Conversely, a JDBC-only test proving binding works is insufficient to verify a `PATCH` contract or service validation.

## 14. Practice Exercises

1. Apply the example on a test database. Insert a profile where `nickname`, `birth_date`, and `credit_limit` are all `null`, then read it back to confirm all three stay `null`.
2. Run the same statement with non-null values, then change each field to `null` one by one. Explain why both handler/JDBC paths must be tested separately.
3. Compare `findByNickname(null)` with a query designed so `null` omits the filter. Write out both SQL statements and both expected result sets.
4. Contrast an `INSERT` omitting the `note` column with an `INSERT` passing `note = NULL`. Explain why changing `jdbcType` does not change default-value rules.
5. Design a `PATCH` DTO with presence flags and nullable values. Ensure requests with no fields to update are handled before generating an empty `SET`.
6. Pick a nullable parameter without `jdbcType`, check the factory's fallback type, and verify with the target driver. Then declare an appropriate local type and compare behavior.
7. For a custom handler, identify where `null` handling lives and explain why adding an `if (parameter == null)` inside `setNonNullParameter` is not a complete solution.

Your work is solid when you can state the business meaning of `null`, which JDBC type the parameter mapping uses, what bind call the driver receives, and how the data reads back. Those four points keep `null` handling consistent as you move into dynamic SQL, `TypeHandler`s, transactions, and batching.