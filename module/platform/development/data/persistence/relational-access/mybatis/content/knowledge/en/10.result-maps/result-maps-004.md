# Customizing `TypeHandler` for Individual Result Fields

An application may use the same Java type while storing data under different conventions. For example, a legacy column might store status as `A`, `S`, `C`, whereas a newer column stores `ACTIVE`, `SUSPENDED`, `CLOSED`. If both map to the same enum, registering one global conversion rule may work for one column while breaking the other.

MyBatis allows declaring `typeHandler` directly on individual mapping elements inside a `resultMap`. That way, you remain in control of writing SQL while binding the conversion rule specifically to the field that needs it.

This lesson belongs to the **resultMap** chapter of the **MYBATIS** module. We will build a handler for legacy status codes, apply it locally to one property, handle `NULL`, distinguish read configuration from write configuration, and verify everything through a real Mapper.

## 1. How do `resultMap` and `TypeHandler` divide the work?

A simple mapping:

```xml
<result column="legacy_state_code"
        property="legacyState"
        typeHandler="com.example.account.LegacyAccountStateTypeHandler"/>
```

has two parts of responsibility:

- `column` and `property` specify where data moves from and to.
- `typeHandler` specifies how to read the JDBC value and convert it into a Java value.

Conceptual processing flow:

```text
ResultSet column legacy_state_code
                    |
                    v
LegacyAccountStateTypeHandler
                    |
                    | "A" -> AccountState.ACTIVE
                    v
AccountSnapshot.legacyState property
```

The handler does not replace finding the right column. If SQL does not return the `legacy_state_code` label, a properly configured handler will not conjure up the missing value.

Nor does a handler assemble multi-column or multi-row relationships. If you need to compose an object from separate columns or load a relationship, consider `association`, `collection`, constructor mapping, or an appropriate projection.

## 2. When should you configure per field?

Local configuration is useful when a conversion rule applies only to a specific column or group of columns with a particular meaning.

| Situation | Reason for using a local handler |
| --- | --- |
| Enum stored as legacy codes in one column, enum names in another | Same Java type but different storage formats |
| Boolean stored as `Y`/`N` in one table | Avoid altering all Booleans across the application |
| A numeric column with custom units | Need unit conversion specifically on that field |
| A column holding a structured JSON document | Convert from a JDBC value to a specific Java type |
| A text field with a special formatting rule | Should not apply the rule to every String |

If a rule is genuinely a module-wide standard for a Java type, global registration may fit. Do not use global registration merely to avoid typing one `typeHandler` attribute in XML.

The question to answer is: **does this rule belong to the Java type everywhere, or to the storage format of a specific field?**

## 3. Example: two status columns using the same enum

### 3.1. Domain enum

```java
package com.example.account;

public enum AccountState {
    ACTIVE,
    SUSPENDED,
    CLOSED
}
```

The enum represents the state on the Java side. In this example, it does not embed the `A`, `S`, `C` code convention; the legacy storage convention lives in the corresponding handler.

### 3.2. Schema and data

```sql
CREATE TABLE account_snapshot (
    id BIGINT PRIMARY KEY,
    legacy_state_code VARCHAR(1) NULL,
    current_state_name VARCHAR(20) NOT NULL
);

INSERT INTO account_snapshot (
    id, legacy_state_code, current_state_name
)
VALUES (101, 'A', 'ACTIVE');

INSERT INTO account_snapshot (
    id, legacy_state_code, current_state_name
)
VALUES (102, 'S', 'SUSPENDED');

INSERT INTO account_snapshot (
    id, legacy_state_code, current_state_name
)
VALUES (103, NULL, 'CLOSED');
```

The two columns have two different contracts:

```text
legacy_state_code: A / S / C / NULL
current_state_name: ACTIVE / SUSPENDED / CLOSED
```

Do not apply a single string-reading rule to both without distinguishing their formats.

### 3.3. Result object

```java
package com.example.account;

public class AccountSnapshot {
    private Long id;
    private AccountState legacyState;
    private AccountState currentState;

    public AccountSnapshot() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public AccountState getLegacyState() {
        return legacyState;
    }

    public void setLegacyState(AccountState legacyState) {
        this.legacyState = legacyState;
    }

    public AccountState getCurrentState() {
        return currentState;
    }

    public void setCurrentState(AccountState currentState) {
        this.currentState = currentState;
    }
}
```

Both properties have type `AccountState`. The difference lies not in the Java class name, but in how each column is read.

## 4. Writing a handler with `BaseTypeHandler`

A typical handler needs to define how to bind a non-null parameter and three ways to read a nullable result:

```java
package com.example.account;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public final class LegacyAccountStateTypeHandler
        extends BaseTypeHandler<AccountState> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            AccountState parameter,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, encode(parameter));
    }

    @Override
    public AccountState getNullableResult(
            ResultSet resultSet,
            String columnName) throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public AccountState getNullableResult(
            ResultSet resultSet,
            int columnIndex) throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public AccountState getNullableResult(
            CallableStatement statement,
            int columnIndex) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private static String encode(AccountState state) {
        return switch (state) {
            case ACTIVE -> "A";
            case SUSPENDED -> "S";
            case CLOSED -> "C";
        };
    }

    private static AccountState decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }

        return switch (code) {
            case "A" -> AccountState.ACTIVE;
            case "S" -> AccountState.SUSPENDED;
            case "C" -> AccountState.CLOSED;
            default -> throw new SQLException(
                "Invalid account state code: " + code
            );
        };
    }
}
```

The example uses Java switch expressions. If your Java version does not support this syntax, write an equivalent switch statement or conditional branches.

### Why implement all three read methods?

| Method | Usage context |
| --- | --- |
| `getNullableResult(ResultSet, String)` | Reading from ResultSet by column name/label |
| `getNullableResult(ResultSet, int)` | Reading from ResultSet by column index |
| `getNullableResult(CallableStatement, int)` | Reading positional output from a stored procedure call |

Do not leave an overload returning `null` temporarily just because the current example only reads by name. The handler may be reused along another execution path, turning the missing implementation into a subtle data bug.

The handler receives `columnName` or `columnIndex` from MyBatis. It does not hard-code `legacy_state_code` inside the read methods, allowing it to be used on other columns or aliases sharing the same legacy code contract.

## 5. Applying the handler to a single field in `resultMap`

Mapper:

```java
package com.example.account;

import org.apache.ibatis.annotations.Param;

public interface AccountSnapshotMapper {
    AccountSnapshot findById(@Param("id") Long id);
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.AccountSnapshotMapper">
    <resultMap id="accountSnapshotResult"
               type="com.example.account.AccountSnapshot"
               autoMapping="false">
        <id column="id" property="id"/>

        <result column="legacy_state_code"
                property="legacyState"
                javaType="com.example.account.AccountState"
                jdbcType="VARCHAR"
                typeHandler="com.example.account.LegacyAccountStateTypeHandler"/>

        <result column="current_state_name"
                property="currentState"
                javaType="com.example.account.AccountState"
                jdbcType="VARCHAR"
                typeHandler="org.apache.ibatis.type.EnumTypeHandler"/>
    </resultMap>

    <select id="findById"
            resultMap="accountSnapshotResult">
        SELECT id, legacy_state_code, current_state_name
        FROM account_snapshot
        WHERE id = #{id}
    </select>
</mapper>
```

The two mappings are intentionally declared differently:

- `legacyState` uses the legacy code handler, reading `A` as `ACTIVE`.
- `currentState` uses `EnumTypeHandler`, reading enum name strings such as `ACTIVE`.

In this example, declaring both explicitly makes the contract visible without forcing the reader to infer the default handler. In a project using an appropriate default enum handler, the enum-name field may not need the full `typeHandler` attribute repeated.

### Role of each attribute

| Attribute | Meaning |
| --- | --- |
| `column` | Column label to read from the SQL result |
| `property` | Java property to receive the value |
| `javaType` | Target Java type of the mapping |
| `jdbcType` | JDBC type associated with the mapping when explicit specification is needed |
| `typeHandler` | Converter class chosen specifically for this mapping |

Declaring `jdbcType="VARCHAR"` does not create the `A -> ACTIVE` rule. That rule lives in the handler.

When the property type is clearly inferred from the JavaBean, attributes such as `javaType` may be omitted. In this example with two representations of the same enum, writing it explicitly helps the reader verify the contract.

## 6. Local usage does not require global registration

With a fully qualified class name in `typeHandler`, MyBatis can instantiate the handler for that mapping as long as the class is on the classpath and has an appropriate constructor.

The example handler has a default no-argument constructor and does not need `@MappedTypes` or `@MappedJdbcTypes` annotations to be referenced directly as shown above.

You do not need to simultaneously register it as a global rule for `AccountState` just for XML to resolve the full class name.

In particular, if you use package scanning for TypeHandlers or add registrations under `<typeHandlers>`, you may widen its scope of effect. A handler whose `AccountState` type is inferred from generics or annotations can become a default candidate elsewhere.

Scope comparison:

| Configuration method | Intended scope |
| --- | --- |
| `typeHandler` on a `<result>` | Specified for a single result field |
| `typeHandler` on a write placeholder | Specified for a single write parameter |
| Registration in registry or package scan | Can participate in handler selection across many statements |

Before choosing broad registration, check other columns using the same Java type. In this example, a global rule that only understands `A`, `S`, `C` would fail to read the enum-name column under that same rule.

## 7. Handling `NULL` and invalid codes

### 7.1. `NULL` needs its own policy

The example handler returns `null` if JDBC reads a `null` string:

```java
if (code == null) {
    return null;
}
```

It does not treat `NULL` as `ACTIVE` or substitute the first enum constant.

With a fresh JavaBean whose `legacyState` defaults to `null`, nullable data preserves its meaning. Whether the setter is called with null also depends on `callSettersOnNulls`; the handler does not replace MyBatis's value-assignment settings.

Avoid initializing `legacyState = ACTIVE` and assuming SQL `NULL` will always overwrite it. If null must override an initializer, inspect the null-assignment configuration and test the actual behavior.

### 7.2. The handler detects null according to the JDBC read method

With `getString`, SQL `NULL` is represented by Java `null`, so the branch above suffices for this example's read path.

If another handler uses `getInt`, `getLong`, or `getBoolean`, it must check `wasNull()` at the right time to distinguish SQL `NULL` from `0` or `false`.

Do not rely on an assumption that `BaseTypeHandler` automatically handles the entire `wasNull` policy for every `getNullableResult` method you write. Nullable-reading logic must be implemented properly inside the handler.

### 7.3. Unknown codes should be surfaced or explicitly modeled

The example throws `SQLException` for code `X`. Going through MyBatis or an integration layer, the exception may be wrapped according to the corresponding error-handling mechanism.

The goal is to expose out-of-contract data rather than silently converting it into a valid state.

If business logic needs to tolerate unknown codes, model that policy explicitly—for example, an `UNKNOWN` enum value or a type retaining the raw code. Do not return `null` for all conversion errors and make them indistinguishable from genuinely absent data.

### 7.4. Empty strings, whitespace, and lowercase

The example handler accepts only exact `A`, `S`, `C`. An empty string, `a`, or ` A ` are all invalid under that contract.

If a legacy database genuinely permits whitespace or case-insensitivity, normalize intentionally. Do not add `trim` or case conversion out of habit to mask bad data without confirming its semantics.

## 8. Read configuration does not configure writes

The `typeHandler` attribute on `<result>` applies to result mapping. It does not automatically attach that handler to placeholders in `INSERT` or `UPDATE` statements.

If you need to write legacy codes back, add a method such as:

```java
int insert(@Param("snapshot") AccountSnapshot snapshot);
```

and configure the corresponding parameters:

```xml
<insert id="insert">
    INSERT INTO account_snapshot (
        id, legacy_state_code, current_state_name
    )
    VALUES (
        #{snapshot.id},
        #{snapshot.legacyState,javaType=com.example.account.AccountState,jdbcType=VARCHAR,typeHandler=com.example.account.LegacyAccountStateTypeHandler},
        #{snapshot.currentState,javaType=com.example.account.AccountState,jdbcType=VARCHAR,typeHandler=org.apache.ibatis.type.EnumTypeHandler}
    )
</insert>
```

The example does not use generated keys; the ID is passed in to keep focus on state conversion.

The handler's `setNonNullParameter` handles non-null values only. When the parameter is null, the general mechanism of `BaseTypeHandler` and parameter JDBC type metadata participate in binding null. Specifying `jdbcType=VARCHAR` at the placeholder clearly describes the type when writing null.

Distinguish the two verification checks:

```text
Read:  "A" from database -> AccountState.ACTIVE
Write: AccountState.ACTIVE -> "A" in database column
```

A test that only writes and reads back can miss an encode/decode pair that is symmetrically wrong. Prepare independent fixture data and inspect the actual stored value when proving storage format.

## 9. Using annotations instead of XML

An equivalent local configuration can be placed inside `@Results`:

```java
package com.example.account;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.type.EnumTypeHandler;
import org.apache.ibatis.type.JdbcType;

public interface AccountSnapshotMapper {
    @Select("""
        SELECT id, legacy_state_code, current_state_name
        FROM account_snapshot
        WHERE id = #{id}
        """)
    @Results(id = "accountSnapshotResult", value = {
        @Result(column = "id", property = "id", id = true),
        @Result(
            column = "legacy_state_code",
            property = "legacyState",
            javaType = AccountState.class,
            jdbcType = JdbcType.VARCHAR,
            typeHandler = LegacyAccountStateTypeHandler.class
        ),
        @Result(
            column = "current_state_name",
            property = "currentState",
            javaType = AccountState.class,
            jdbcType = JdbcType.VARCHAR,
            typeHandler = EnumTypeHandler.class
        )
    })
    AccountSnapshot findById(@Param("id") Long id);
}
```

This is an alternative declaration, not something to register in parallel with XML defining the same statement. Text blocks require a Java version supporting that syntax.

Whether using annotations or XML, the key point remains that the handler is attached to the field requiring conversion rather than implicitly chosen for every field of that type.

## 10. Reusing a handler without widening scope incorrectly

A handler can be reused on other fields if they share the same storage contract:

```xml
<result column="previous_state_code"
        property="previousState"
        typeHandler="com.example.account.LegacyAccountStateTypeHandler"/>
```

This snippet assumes the column and property exist and share the exact `A`, `S`, `C` code semantics.

Do not reuse a handler merely because two columns are both `VARCHAR`. A column where `A` means `APPROVED` cannot silently share the `A -> ACTIVE` rule.

Handler names should reflect the conversion contract; avoid overly broad names like `StringHandler` for a rule specific to legacy account state codes.

Handlers should also avoid holding per-row mutable state in instance fields. Handler instances may be reused across multiple calls or threads. A stateless implementation like the example is much safer.

Do not assume `@Autowired` will work just because the handler class resides in a Spring Boot project. How MyBatis instantiates and registers handlers must match the actual integration setup. For simple conversions, handlers with no external service dependencies keep configuration clearer.

## 11. Boundaries of TypeHandler responsibility

A per-field handler should focus on converting **one JDBC value** into **one Java value** according to a defined contract.

Things better left elsewhere:

| Need | More appropriate place |
| --- | --- |
| Fetching extra data from other tables | SQL join, nested query, or intentional data-access layer |
| Assembling multiple columns into a relational structure | `resultMap`, constructor, `association`, or projection |
| Checking caller permissions | Business/security layer |
| Sending notifications or writing business logs per row | Explicitly designed business workflow |
| Determining defaults based on current user | Business policy, not hidden implicitly inside a shared handler |

Do not issue extra database queries inside a handler to decode each code if that triggers a query per row. That can introduce an N+1 problem and tie reading a single column to unintended resources and transactions.

For JSON, use a proper format parser and define a clear target type instead of manual string splitting. For monetary amounts or units of measurement, unit-conversion and rounding rules must be treated as data contracts, not casual type casts.

## 12. Testing the handler with a real Mapper

### 12.1. Success and `NULL` cases

With the base fixture, JUnit assertions can look like:

```java
AccountSnapshot active = mapper.findById(101L);
assertNotNull(active);
assertEquals(AccountState.ACTIVE, active.getLegacyState());
assertEquals(AccountState.ACTIVE, active.getCurrentState());

AccountSnapshot suspended = mapper.findById(102L);
assertNotNull(suspended);
assertEquals(AccountState.SUSPENDED, suspended.getLegacyState());
assertEquals(AccountState.SUSPENDED, suspended.getCurrentState());

AccountSnapshot withoutLegacyState = mapper.findById(103L);
assertNotNull(withoutLegacyState);
assertNull(withoutLegacyState.getLegacyState());
assertEquals(AccountState.CLOSED, withoutLegacyState.getCurrentState());
```

This requires a real Mapper, DataSource, fixture, and configured `SqlSession` lifecycle or Spring context.

In particular, having two columns use `AccountState` in different formats is an essential test case. It confirms the legacy code handler was not accidentally applied to the enum-name column.

### 12.2. Invalid code case

Create a separate test record with:

```sql
legacy_state_code = 'X'
```

and verify that reading fails according to the contract. When asserting the exception, account for the error wrapping of plain MyBatis or the integration layer in use; do not just guess an outermost exception class.

Include empty string, lowercase, or whitespace cases if production data could contain them and the handling policy has been defined.

### 12.3. Write cases

If the application writes via the handler, verify:

- `ACTIVE` is stored as `A` in the legacy code column.
- `CLOSED` is stored as `C`.
- Null is bound properly according to the JDBC type and schema permissions.
- The enum-name column still stores `ACTIVE`, `SUSPENDED`, `CLOSED` under its own contract.

Inspect database values via an independent query when proving the stored format rather than only reading back through the same handler.

### 12.4. Appropriate test levels

Unit testing conversion logic in isolation is useful for valid and invalid inputs. Mapper integration tests prove the column names, `resultMap`, actual selected handler, and JDBC behavior.

Mocking a Mapper only returns a pre-built object; it does not prove `typeHandler` in XML was declared correctly.

## 13. Common errors

| Symptom | Cause to check |
| --- | --- |
| Enum cannot read code `A` | Field is using the enum-name handler or local handler is not attached |
| Column storing `ACTIVE` suddenly fails to read after adding handler | Legacy handler was registered too broadly or applied to the wrong field |
| Field stays `null` despite right handler | SQL missing column, wrong alias, mismatched `column`, or data is actually null |
| One overload works, another always returns null | Missing implementation in one of the three read methods |
| Unknown codes disappear silently | Handler swallows errors or returns null for invalid data |
| Reads right but writes wrong format | Result configuration does not automatically configure write placeholders |
| Numeric null turns into zero | Primitive JDBC handler fails to check `wasNull()` properly |
| Fails only under concurrency | Handler holds mutable state across reads |
| Spring does not inject dependencies into handler | Handler instantiation does not use a Spring-managed instance as assumed |

When diagnosing, identify the statement and `resultMap` actually executed. Having a handler class on the classpath does not mean every field needing it is configured correctly.

Caching does not fix a bad conversion. If a wrongly mapped result has been cached, fixing the handler also requires deploying and refreshing read paths according to the configuration lifecycle.

## 14. Practice exercises

1. Create the enum, POJO, schema, and data as shown in the example.
2. Write `LegacyAccountStateTypeHandler` with all three read methods.
3. Attach the handler specifically to `legacyState` in `resultMap`, keeping the enum-name column on its own rule.
4. Read all three records and verify both legacy codes and enum names become the expected Java enums.
5. Add a case with code `X`, and define and test a clear error policy.
6. If writing data is needed, configure the handler on the placeholder and inspect the actual code stored in the column.
7. Check package scan or registry configuration to ensure the scope of application matches intent.

You have completed the exercise when you can explain why two properties of the same Java type may need two different handlers, and why a local read configuration does not automatically become a write rule or a global rule.

## 15. Key takeaways

- `typeHandler` on a `resultMap` field lets you choose a conversion rule locally.
- `column`/`property` determine source and target; the handler determines value conversion.
- Having the same Java type does not mean every column uses the same storage format.
- Implement all read methods properly, preserve `NULL`, and handle invalid data intentionally.
- Referencing a handler directly does not require registering it as a global default.
- Result-read configuration and write-parameter configuration are two separate places to check.
- Handlers should be stateless, focused on data conversion, and verified through a real Mapper.
