# jdbcType Errors When Passing Null

A mapper can run normally when receiving strings or numbers, yet fail immediately when the same parameter receives `null`. In many cases, the SQL is valid and the column also permits `NULL`; the issue is that the JDBC driver rejects the SQL type MyBatis uses when binding a null value.

The message usually takes the form:

```text
Error setting null for parameter #1 with JdbcType OTHER.
Try setting a different JdbcType for this parameter
or a different jdbcTypeForNull configuration property.
```

The deeper cause may contain a JDBC driver-specific message about an unsupported column or parameter type. Read the entire cause chain to distinguish binding errors from data-constraint errors.

This lesson in the **Error Diagnostics** chapter of **MYBATIS** focuses on how MyBatis maps a Java `null` value to a JDBC operation, how to declare `jdbcType` on placeholders, and how to use the `jdbcTypeForNull` setting intentionally.

## 1. Why does null need type information?

For a non-null value, a `TypeHandler` can invoke a strongly typed JDBC method:

```java
preparedStatement.setString(1, "New note");
preparedStatement.setLong(2, 42L);
```

When the parameter is `null`, there is no actual Java instance representing a string, number, or timestamp. JDBC provides:

```java
preparedStatement.setNull(parameterIndex, sqlType);
```

Here `sqlType` is a code from `java.sql.Types`, such as:

```java
Types.VARCHAR
Types.BIGINT
Types.TIMESTAMP
Types.NULL
Types.OTHER
```

A driver may need this information to represent and transmit the parameter properly to the database. Support for a generic null type is not identical across all drivers.

In MyBatis, `JdbcType.VARCHAR` corresponds to the JDBC code `Types.VARCHAR`. This is not the string literal `"VARCHAR"` written into the column, but metadata used when binding the parameter.

## 2. Which jdbcType does MyBatis choose when a value is null?

In MyBatis's standard parameter-binding path, you can picture the flow as follows:

```mermaid
flowchart TD
    A[Get parameter value] --> B{Is value null?}
    B -->|No| C[TypeHandler binds non-null value]
    B -->|Yes| D{Does placeholder declare jdbcType?}
    D -->|Yes| E[Use placeholder jdbcType]
    D -->|No| F[Use jdbcTypeForNull setting]
    E --> G[TypeHandler handles null]
    F --> G
    G --> H[JDBC driver receives setNull with matching type code]
```

For handlers extending `BaseTypeHandler`, the null branch normally calls `PreparedStatement.setNull`. A custom handler may handle things differently if it implements the `TypeHandler` contract directly.

MyBatis's default `jdbcTypeForNull` setting is `OTHER`. Some drivers accept it for the scenario in use; others reject it. Therefore:

- Not every null parameter causes an error.
- A column allowing `NULL` does not mean every null-binding approach is accepted by the driver.
- A mapper running on H2 does not prove that null binding works with the deployment environment's driver.

The type name in the message, such as `JdbcType OTHER`, identifies which metadata MyBatis chose at binding time.

## 3. Reproducing with a note update operation

Mapper:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;

public interface UserProfileMapper {
    int updateNote(
            @Param("userId") Long userId,
            @Param("note") String note);
}
```

Initial SQL:

```xml
<mapper namespace="example.persistence.UserProfileMapper">
    <update id="updateNote">
        UPDATE user_profile
        SET note = #{note}
        WHERE user_id = #{userId}
    </update>
</mapper>
```

Call with a value:

```java
mapper.updateNote(42L, "Prefer morning contact");
```

Call intending to clear the note content:

```java
mapper.updateNote(42L, null);
```

If the placeholder does not declare `jdbcType`, MyBatis uses `jdbcTypeForNull` for the null `note` value. When the driver rejects that fallback type, the error happens at the bind step.

Explicit declaration, assuming `note` is a text column matching `VARCHAR`:

```xml
<update id="updateNote">
    UPDATE user_profile
    SET note = #{note,jdbcType=VARCHAR}
    WHERE user_id = #{userId,jdbcType=BIGINT}
</update>
```

Now, when `note` is null, the type requested at the placeholder is `VARCHAR` instead of the `OTHER` fallback.

`userId` in the example is declared with a numeric type matching the column. Still, the ID is a mandatory predicate for the update and should be validated as non-null at the application layer. Being able to bind null does not make a missing identifier predicate valid in business terms.

### With SQL in annotations

The same principle applies to annotation SQL:

```java
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface UserProfileMapper {

    @Update("UPDATE user_profile "
            + "SET note = #{note,jdbcType=VARCHAR} "
            + "WHERE user_id = #{userId,jdbcType=BIGINT}")
    int updateNote(
            @Param("userId") Long userId,
            @Param("note") String note);
}
```

Do not switch `#{...}` to `${...}` to handle null. `${...}` is SQL string substitution, not typed value binding through prepared statements.

## 4. javaType, jdbcType, and TypeHandler play different roles

Three concepts are often mixed up:

| Component | Role | Example |
|---|---|---|
| `javaType` | Describes the Java type used in mapping and handler selection | `java.lang.String`, `java.math.BigDecimal` |
| `jdbcType` | Describes the JDBC type of the parameter | `VARCHAR`, `DECIMAL`, `TIMESTAMP` |
| `typeHandler` | Performs conversion and calls corresponding JDBC APIs | `StringTypeHandler`, custom handler for a domain type |

A POJO property declared as `String` does not mean its placeholder declared `jdbcType=VARCHAR`. MyBatis can still pick `StringTypeHandler`, yet when the value is null and `jdbcType` is omitted, the bind branch can still use the configured fallback type.

Consequently, adding `parameterType` alone does not guarantee fixing this error:

```xml
<update id="updateProfile" parameterType="example.domain.UserProfile">
    UPDATE user_profile
    SET note = #{note}
    WHERE user_id = #{userId}
</update>
```

`parameterType` describes the parameter object; it does not declare the SQL type for each nullable column.

For a map holding values whose types are unclear, you can declare both Java and JDBC types when needed:

```xml
#{amount,javaType=java.math.BigDecimal,jdbcType=DECIMAL}
```

Do not add `javaType` to every placeholder out of habit. Add it only when type resolution actually needs that hint; what decides the null type in this example remains `jdbcType=DECIMAL`.

## 5. Choosing jdbcType based on schema and driver

Some common correspondences:

| Java data | Commonly appropriate JDBC type | Notes |
|---|---|---|
| `String` | `VARCHAR` | Unicode text, CLOB, or vendor-specific types may require other choices |
| `Long` | `BIGINT` | Match the column's actual numeric type |
| `Integer` | `INTEGER` | Do not use simply because current values are small if the column contract differs |
| `BigDecimal` | `DECIMAL` or `NUMERIC` | Match the schema and active handler |
| `LocalDate` | `DATE` | Requires a MyBatis version and driver supporting the corresponding date type |
| `LocalDateTime` | `TIMESTAMP` | Does not by itself capture every timezone policy |
| `byte[]` | `VARBINARY` or matching binary type | BLOB and binary types may need dedicated handling |

This table is a starting point, not a one-to-one inference from Java classes. The same `String` might represent `VARCHAR`, `CHAR`, JSON, or a database-defined type. JDBC type and handler must match the specific schema and driver.

Nor does `jdbcType` declare string length, precision, scale, or `NOT NULL` constraints in place of DDL. Binding the right type does not guarantee every value satisfies column constraints.

## 6. When to change jdbcTypeForNull?

If the application has a global null-binding policy verified with the driver, you can configure the fallback instead of leaving the default `OTHER`.

In `mybatis-config.xml`:

```xml
<settings>
    <setting name="jdbcTypeForNull" value="NULL"/>
</settings>
```

In MyBatis Spring Boot Starter configuration:

```yaml
mybatis:
  configuration:
    jdbc-type-for-null: 'NULL'
```

`'NULL'` is quoted so YAML treats it as an enum-name string instead of interpreting it as a YAML null value for the config property itself.

Both examples express the same intent: when a parameter value is null and the placeholder specifies no type, use `JdbcType.NULL` as the fallback.

### Global configuration does not completely replace local declarations

Distinguish:

```xml
#{note,jdbcType=VARCHAR}
```

and:

```xml
#{note}
```

The first placeholder already has an explicit type, so it does not take the null type from `jdbcTypeForNull`. The second depends on the fallback when the value is null.

No single fallback value is guaranteed to work across every database, driver, and column type. Before changing `OTHER` to `NULL`, test with the null parameter types the application actually sends.

Setting the global fallback to `VARCHAR` to fix a note column can feed incompatible metadata to numeric, date, or special-type parameters. When only a few columns have specific requirements, declaring `jdbcType` on those placeholders expresses the contract more accurately.

With multiple `SqlSessionFactory` instances, verify the configuration is applied to the mapper's exact factory. Valid YAML configuration ignored by a manually configured factory will not change runtime behavior.

## 7. Distinguishing null-binding errors from other errors

### 7.1 Column forbids NULL

Example:

```xml
INSERT INTO user_profile (user_id, note)
VALUES (#{userId,jdbcType=BIGINT}, #{note,jdbcType=VARCHAR})
```

If `note` has a `NOT NULL` constraint, the driver may bind null successfully yet the database rejects execution.

This is a data-contract or constraint error, not missing JDBC metadata. Adding `jdbcType` cannot turn `NULL` into a value satisfying `NOT NULL`.

Decide based on business requirements: require input, set an appropriate default, or update the schema if data rules changed.

### 7.2 Equality comparison with NULL does not match NULL rows

SQL:

```xml
WHERE note = #{note,jdbcType=VARCHAR}
```

When `note` is null, binding the right type still does not turn `note = NULL` into a check for "column is null". SQL uses three-valued logic, and the right check is `IS NULL`.

If the API needs both semantics explicitly:

```xml
<choose>
    <when test="note != null">
        note = #{note,jdbcType=VARCHAR}
    </when>
    <otherwise>
        note IS NULL
    </otherwise>
</choose>
```

This example assumes null means finding rows where `note IS NULL`. If null means skipping the filter, dynamic SQL must reflect that different policy. Determine the intended semantics before changing the predicate.

### 7.3 Wrong parameter name

A mapper having `@Param("note")` while SQL uses `#{remark}` can raise a parameter-not-found error. That is a naming bug, not a driver rejecting a null type.

With an ordinary map, a missing key may evaluate to null. In that case, a bind error can be a downstream symptom of mispreparing the input map. Check both key names and key presence rather than fixing the JDBC type while ignoring where the null came from.

### 7.4 Java primitives cannot represent null

A `long` property has no null state like `Long`. If the application needs to represent missing data or a nullable column, pick a Java type matching the data contract.

Errors raised when assigning null to a primitive or when a mapper tries to return null for a primitive return type belong to a different error category. `jdbcTypeForNull` does not change Java type representability.

### 7.5 Empty strings and null may not be equivalent

Replacing null with `""` just to avoid an error can alter business data. Moreover, how databases treat empty strings depends on the engine and column type.

Do not use a blanket value substitution to work around a metadata problem if null is a valid data state that must be preserved.

## 8. Null in partial update operations

A common design bug tied to null binding is overloading null with two meanings:

1. Do not update this field.
2. Update this field to SQL `NULL`.

Example:

```xml
<if test="note != null">
    note = #{note,jdbcType=VARCHAR},
</if>
```

When `note` is null, this branch is skipped. It avoids binding null, yet simultaneously makes the API unable to clear a note. That is not a proper fix if users need to set notes back to null.

A partial-update model can track separately whether the field was provided:

```java
public final class ProfilePatch {
    private boolean notePresent;
    private String note;

    public boolean isNotePresent() {
        return notePresent;
    }

    public void setNotePresent(boolean notePresent) {
        this.notePresent = notePresent;
    }

    public String getNote() {
        return note;
    }

    public void setNote(String note) {
        this.note = note;
    }
}
```

If the patch is named `patch` via `@Param`, the update condition can be:

```xml
<if test="patch.notePresent">
    note = #{patch.note,jdbcType=VARCHAR},
</if>
```

- `notePresent=false`: do not update the field.
- `notePresent=true`, non-null `note`: set the new value.
- `notePresent=true`, `note=null`: set the column to SQL `NULL`.

This is a fragment for a dynamic update statement. When combined inside `<set>`, the application layer must ensure at least one field is selected for update to avoid producing an update with no assignments.

For a dedicated operation like `updateNote(userId, note)`, calling the method itself already conveys update intent. Binding null `note` directly with the right type is simpler there than a general patch model.

## 9. Null in inserts and database default values

These two operations do not mean the same thing:

```sql
INSERT INTO user_profile (user_id, note)
VALUES (?, NULL);
```

```sql
INSERT INTO user_profile (user_id)
VALUES (?);
```

In the first case, the application supplies SQL `NULL` for `note`. In the second case, the column is absent from the insert list; the database can apply the schema-defined default.

If the rule is "omit note to use the default", binding null unconditionally does not ask the database to apply the default. Design the insert SQL and input contract around that meaning.

Conversely, if you intentionally need to store null, omitting the column to dodge a JDBC error can cause the database to populate an unwanted default value.

## 10. Custom TypeHandlers must pay attention to the null branch

A handler extending `BaseTypeHandler<T>` normally implements:

```java
@Override
public void setNonNullParameter(
        PreparedStatement statement,
        int index,
        DomainValue value,
        JdbcType jdbcType) throws SQLException {
    // Convert non-null DomainValue to a JDBC value.
}
```

The method name already expresses its scope: it handles non-null values. If an error occurs on `BaseTypeHandler`'s null branch, adding logic inside `setNonNullParameter` will never run when the argument is null.

First declare `jdbcType` or configure the fallback properly. If a specialized database type truly requires custom null-binding behavior, design the handler to match the driver contract and test that exact case directly. Do not replace every bind call with `setObject(index, null)` assuming every driver infers the right type.

For `OUT` or `INOUT` stored-procedure parameters, `jdbcType` also registers the output parameter type. That is a different requirement from binding a null `IN` parameter in this lesson; do not assume a global fallback replaces all stored-procedure type declarations.

## 11. Diagnostic workflow from the error message

### Step 1: Identify which stage failed

Look for details like `setting parameters`, `Error setting null`, `JdbcType OTHER`, and the inner JDBC exception. Distinguish it from database `NOT NULL` constraint errors, parameter naming errors, or result mapping errors.

### Step 2: Locate the placeholder by actual SQL order

`parameter #1` typically refers to the JDBC bind position in the generated SQL, not the first argument of the mapper method. Dynamic SQL and `foreach` can make placeholder order differ from what the Java signature suggests.

Example:

```xml
UPDATE user_profile
SET note = #{note,jdbcType=VARCHAR}
WHERE user_id = #{userId,jdbcType=BIGINT}
```

Here position 1 is `note`, even though the Java method takes `userId` first.

### Step 3: Check mapping and column type

Inspect the property being bound, whether its value is actually null, any `jdbcType` declared on the placeholder, and the column type in the schema.

In a debugger or diagnostic test code, `BoundSql.getParameterMappings()` shows the mapping order. However, a `ParameterMapping` with `jdbcType=null` does not mean the driver receives a null type code: `DefaultParameterHandler` still applies the configured fallback when binding a null value.

### Step 4: Choose the scope of the fix

If a specific parameter has a clear type contract, declare `jdbcType` on the placeholder. If a global policy is needed and verified against the driver, consider `jdbcTypeForNull`.

Do not change the application-wide fallback based on a single column without knowing how it affects other types.

### Step 5: Re-test both null and non-null

Ensure the operation still writes values properly when non-null, stores SQL `NULL` when intended, and preserves business policies. If a field is mandatory, verify missing input is rejected at the right layer rather than merely pushing the failure down to JDBC.

## 12. Testing which JDBC type is passed when binding null

A database-free test can verify which type code MyBatis passes to `setNull`. The example below uses JUnit 5 and Mockito, exercising the real `DefaultParameterHandler` rather than calling `PreparedStatement.setNull` manually in test code.

```java
package example.persistence;

import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

import org.apache.ibatis.builder.StaticSqlSource;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.mapping.SqlCommandType;
import org.apache.ibatis.scripting.defaults.DefaultParameterHandler;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.type.JdbcType;
import org.junit.jupiter.api.Test;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class NullParameterBindingTest {

    @Test
    void explicitJdbcTypeOverridesFallback() throws SQLException {
        Configuration configuration = new Configuration();
        configuration.setJdbcTypeForNull(JdbcType.OTHER);
        PreparedStatement jdbcStatement = mock(PreparedStatement.class);

        createHandler(configuration, JdbcType.VARCHAR)
                .setParameters(jdbcStatement);

        verify(jdbcStatement).setNull(1, Types.VARCHAR);
    }

    @Test
    void missingJdbcTypeUsesConfiguredFallback() throws SQLException {
        Configuration configuration = new Configuration();
        configuration.setJdbcTypeForNull(JdbcType.NULL);
        PreparedStatement jdbcStatement = mock(PreparedStatement.class);

        createHandler(configuration, null)
                .setParameters(jdbcStatement);

        verify(jdbcStatement).setNull(1, Types.NULL);
    }

    private static DefaultParameterHandler createHandler(
            Configuration configuration,
            JdbcType declaredType) {
        ParameterMapping mapping = new ParameterMapping.Builder(
                configuration, "note", String.class)
                .jdbcType(declaredType)
                .build();

        StaticSqlSource sqlSource = new StaticSqlSource(
                configuration,
                "UPDATE user_profile SET note = ? WHERE user_id = 42",
                Collections.singletonList(mapping));

        MappedStatement mappedStatement = new MappedStatement.Builder(
                configuration,
                "example.persistence.UserProfileMapper.updateNote",
                sqlSource,
                SqlCommandType.UPDATE)
                .build();

        Map<String, Object> parameters = new HashMap<>();
        parameters.put("note", null);

        return new DefaultParameterHandler(
                mappedStatement,
                parameters,
                mappedStatement.getBoundSql(parameters));
    }
}
```

The first test proves an explicit placeholder type overrides the fallback. The second proves the configured fallback is used when the mapping lacks `jdbcType` and the value is null.

These tests do not prove the target driver accepts `Types.NULL` or `Types.VARCHAR` for a given column. Integration tests against the real database and driver are needed, invoking the mapper backed by real XML or annotations and reading the row back to confirm SQL `NULL` was stored.

In integration tests, cover at least one non-null write, one clearing write to null, and one case where a mandatory column rejects null per rules. Do not use success on an emulated database to conclude every specialized production database type is compatible.

## 13. Fixes to avoid

| Approach | Why it is wrong | Appropriate handling |
|---|---|---|
| Replacing null with empty string everywhere | Alters business data meaning | Keep null if valid and bind with right type |
| Switching `#{...}` to `${...}` | Drops typed binding for raw string insertion | Keep placeholders and declare `jdbcType` |
| Adding only `parameterType` | Does not declare JDBC types for null values | Put `jdbcType` on required parameters |
| Adding `jdbcType` while ignoring wrong map keys | Null value may stem from bad input preparation | Check key names and parameter presence |
| Skipping update branch on null | Can lose the ability to clear values | Separate "do not update" from "set to null" |
| Setting fallback to `VARCHAR` app-wide | May mismatch numeric, date, or custom columns | Choose fix scope per schema and driver |
| Assuming right bind bypasses `NOT NULL` | Database still enforces data constraints | Fix input contract or schema per business rules |

When diagnosing null errors, separate three questions: **is the null value intended by business rules, which JDBC type is used during binding, and does the column accept that value?** Answering each accurately guides you to fix input validation, `jdbcType`, fallback configuration, or SQL without unintended data mutations.