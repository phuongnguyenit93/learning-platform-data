# Internal Parameters and the Source Object _parameter

## 1. Objectives and Scope

In the **Parameters** chapter of the **MYBATIS** module, `_parameter` helps answer an essential question when writing dynamic SQL: what is the actual root input object that the statement sees?

A method accepting exactly one Java argument does not necessarily provide that argument itself as the root. When adding `@Param`, passing a collection, or using multiple arguments, MyBatis may build a structure holding parameter names. Without recognizing this shape, `NULL` checks and property paths easily go wrong.

This lesson focuses on the standard MyBatis 3 dynamic SQL context, where tags such as `if`, `choose`, `bind`, and `foreach` are evaluated. Understanding the source object supports the module's goal: writing SQL deliberately while mapping Java parameters and results consistently, before expanding to `TypeHandler`s, transactions, caching, batching, and Spring Boot integration.

After this lesson, you will be able to:

- Describe `_parameter` for scalars, DTOs, `Map`s, and named parameters.
- Distinguish `NULL` of the root object from `NULL` of a value inside it.
- Use `_parameter` intentionally in dynamic expressions and `bind`.
- Identify the distinct roles of `_databaseId`, `bind` variables, and `foreach` variables.
- Avoid using internal names as business parameter names.

## 2. What Does the Dynamic SQL Context Contain?

Before executing a dynamic statement, MyBatis evaluates expressions to decide which SQL fragments appear and which values need to be bound.

You can visualize it as:

```text
Mapper method arguments
    -> Parameter resolution and naming
    -> Source parameter object
    -> Dynamic SQL context
         _parameter
         _databaseId
         parameter access names
         variables created by bind
         loop variables of foreach
    -> Final SQL and parameter mappings
    -> JDBC bind and execution
```

This is a conceptual model. These values are not fields added to your application's DTOs.

For example, a `UserSearch` DTO does not need to declare a Java property named `_parameter`. MyBatis exposes that reference inside the dynamic SQL evaluation context.

In XML, attributes such as `test` and `value` on the relevant tags are typically interpreted via OGNL. They are not raw SQL strings sent directly to the database.

## 3. _parameter Is the Statement's Source Object

`_parameter` references the root parameter object supplied to the dynamic context after the corresponding input-processing step.

"Root" here means the root received by the MyBatis statement, not necessarily the first variable in the caller's Java code.

| Signature / Input | Typical Root Shape | Illustrative Path in Dynamic Context |
| --- | --- | --- |
| Single direct scalar, no `@Param` | The scalar itself | `_parameter` |
| Single direct DTO, no `@Param` | The DTO itself | `_parameter.status` |
| Single direct `Map`, no `@Param` | The passed `Map` | `_parameter.status` via `Map` key |
| Single scalar with `@Param("status")` | Named parameter structure | `_parameter.status` |
| Single DTO with `@Param("query")` | Structure containing `query` entry | `_parameter.query.status` |
| Multiple arguments with `@Param` | Structure containing matching names | `_parameter.tenantId`, `_parameter.status` |
| Single collection or array | May be wrapped per MyBatis collection rules | Supported collection name or `@Param` name |

This table describes typical Mapper calls. When calling `SqlSession` directly, the root object also depends on the exact object passed to that call and the corresponding API's collection-wrapping behavior.

Do not assume `_parameter` is a DTO or a `Map` based solely on the number of arguments.

## 4. Single Scalar Without @Param

### 4.1. Mapper

```java
package example.persistence;

import java.util.List;

public interface UserMapper {
    List<UserRow> findByStatus(String status);
}
```

In this case, a direct `String` value is the parameter source. In the dynamic SQL context, `_parameter` may be `"ACTIVE"`, `"LOCKED"`, or `null` depending on the call.

### 4.2. Using bind to Normalize Once

```xml
<select id="findByStatus" resultMap="userRowMap">
    <bind name="normalizedStatus"
          value="_parameter == null ? null : _parameter.trim()" />

    SELECT id, display_name, email
    FROM app_user
    WHERE
    <choose>
        <when test="normalizedStatus != null
                    and normalizedStatus.length() &gt; 0">
            status = #{normalizedStatus, jdbcType=VARCHAR}
        </when>
        <otherwise>
            1 = 0
        </otherwise>
    </choose>
    ORDER BY id
</select>
```

This snippet assumes the statement sits in the appropriate namespace and `userRowMap` is already defined. `bind` creates the name `normalizedStatus` in the dynamic context; it does not add a property to `String`.

The example policy is explicit:

- Non-blank input: trim leading/trailing whitespace and filter by status.
- `null` or whitespace-only input: return no records.

The `1 = 0` branch is not a MyBatis requirement. It reflects an intentional decision in this example so an empty input does not accidentally turn into a full-table query. The application could also reject such input right in the service layer.

### 4.3. Do Not Interpret _parameter as a Column Name

The expression `_parameter.trim()` runs in Java while generating dynamic SQL. The database does not receive a column named `_parameter` and does not need a SQL `trim` function for this step.

By contrast, `status = #{normalizedStatus}` creates a placeholder to bind the normalized value. MyBatis does not splice that value directly into the SQL text.

## 5. Single Direct DTO: Java Variable Name Creates No Wrapper

Consider the request class:

```java
package example.persistence;

public class UserSearch {
    private Long tenantId;
    private String status;
    private String keyword;

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public String getKeyword() {
        return keyword;
    }

    public void setKeyword(String keyword) {
        this.keyword = keyword;
    }
}
```

Mapper receiving an unannotated DTO:

```java
List<UserRow> search(UserSearch query);
```

The root object is `UserSearch`. In the dynamic context, you can write:

```xml
<if test="_parameter != null and _parameter.status != null">
    AND status = #{status}
</if>
```

A common shorthand is accessing the `status` property directly when the root is that DTO. `_parameter` is helpful when you want to make clear you are referring to the entire root object.

Do not write `_parameter.query.status` just because the Java variable is named `query`. Without `@Param("query")` or an actual wrapping object, that variable name does not become a property of the DTO.

This is the difference between **a variable name in a Java signature** and **the object shape that SQL receives**.

## 6. Adding @Param Changes the Root Shape

### 6.1. Named Scalar

```java
List<UserRow> findByStatus(@Param("status") String status);
```

Now MyBatis holds a structure containing the parameter named `status`. In the dynamic context:

```xml
<if test="status != null">
    AND status = #{status}
</if>
```

or referencing explicitly via the source object:

```xml
<if test="_parameter.status != null">
    AND status = #{status}
</if>
```

Note carefully: when calling `findByStatus(null)`, the parameter-holder structure itself can still exist. Therefore:

```xml
<if test="_parameter != null">
```

is not enough to conclude that `status` inside it is non-null.

Check the actual business value:

```xml
<if test="status != null and status.length() &gt; 0">
```

### 6.2. Named DTO

Changing the signature to:

```java
List<UserRow> search(@Param("query") UserSearch query);
```

puts the entry `query` in the root. The appropriate paths are:

```text
query.tenantId
query.status
query.keyword

or explicitly in dynamic expressions:
_parameter.query.tenantId
_parameter.query.status
_parameter.query.keyword
```

The value `query` can still be `null` even though the root is non-null. Check `query != null` before navigating deeper if the contract permits `null`.

### 6.3. Comparison Table to Remember

| Signature | `_parameter` in Dynamic Context | Primary Value Check |
| --- | --- | --- |
| `find(String status)` | Direct `String` | `_parameter != null` |
| `find(@Param("status") String status)` | Structure containing `status` | `status != null` |
| `search(UserSearch query)` | Direct DTO | `_parameter != null`, then check properties |
| `search(@Param("query") UserSearch query)` | Structure containing `query` | `query != null`, then check properties |

Whenever adding or removing `@Param`, review all related `test`, `bind`, `foreach` expressions, and placeholders. The Java signature still has one argument, yet the path contract has changed.

## 7. Complete Example with a Named DTO

This example only searches data within a specified tenant. `tenantId` must come from an application-authenticated context; having a SQL condition does not itself prove the caller is allowed to choose an arbitrary tenant.

### 7.1. Result Object

```java
package example.persistence;

public class UserRow {
    private Long id;
    private String displayName;
    private String email;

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

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

### 7.2. Interface

```java
package example.persistence;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface TenantUserMapper {
    List<UserRow> search(@Param("query") UserSearch query);
}
```

### 7.3. XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.TenantUserMapper">
    <resultMap id="userRowMap"
               type="example.persistence.UserRow"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="displayName" column="display_name" />
        <result property="email" column="email" />
    </resultMap>

    <select id="search" resultMap="userRowMap">
        SELECT id, display_name, email
        FROM app_user
        WHERE
        <choose>
            <when test="query != null and query.tenantId != null">
                tenant_id = #{query.tenantId, jdbcType=BIGINT}

                <if test="_parameter.query.status != null
                          and _parameter.query.status.length() &gt; 0">
                    AND status = #{query.status, jdbcType=VARCHAR}
                </if>

                <if test="query.keyword != null
                          and query.keyword.trim().length() &gt; 0">
                    <bind name="namePattern"
                          value="'%' + _parameter.query.keyword.trim() + '%'" />
                    AND display_name LIKE #{namePattern, jdbcType=VARCHAR}
                </if>
            </when>
            <otherwise>
                1 = 0
            </otherwise>
        </choose>
        ORDER BY id
    </select>
</mapper>
```

The table needs columns `id`, `display_name`, `email`, `tenant_id`, and `status`; the Mapper/XML must be loaded into the factory with an appropriate `DataSource` and JDBC driver.

The example uses both `query.status` and `_parameter.query.status` to show two ways of accessing the same source in this dynamic context. In project code, pick one consistent style rather than mixing forms arbitrarily.

The main branch checks `query` before entering deeper expressions. If `query` or `tenantId` is missing, the SQL returns empty per the chosen policy rather than dropping the tenant condition.

`namePattern` is constructed from `keyword` and passed to `#{...}`. Any `%` or `_` characters originally inside `keyword` retain their `LIKE` wildcard semantics; binding the parameter does not automatically turn them into literal search characters. If literal matching is required, implement a `LIKE` escaping strategy compatible with your database engine.

## 8. Multiple Arguments: The Root Is a Structure Holding the Parameters

For example:

```java
List<UserRow> findByTenantAndStatus(
    @Param("tenantId") Long tenantId,
    @Param("status") String status
);
```

In the dynamic context, the values are accessible by name:

```text
_parameter.tenantId
_parameter.status

tenantId
status
```

An appropriate expression:

```xml
<if test="status != null">
    AND status = #{status}
</if>
```

Do not use `_parameter != null` to verify that both arguments have values. The container structure exists even when one or more values inside it are `null`.

MyBatis may also generate generic names such as `param1` and `param2` per its resolution rules. Without `@Param`, the availability of actual parameter names depends on configuration and compiler metadata.

Use explicit business names for multiple arguments. Do not rely on the first parameter in a given signature version being `param1` if the operation will be refactored frequently.

`RowBounds` and `ResultHandler` are handled specially by MyBatis; do not simply count all Java arguments as SQL data values of the same kind.

## 9. Collections, foreach, and the Source Object

### 9.1. A Collection Can Be Wrapped

In standard MyBatis 3 usage, a single collection or array may be wrapped into a structure with conventional names such as `collection`, `list`, or `array`, depending on the input type. Additional names may also depend on parameter metadata and settings.

Therefore, avoid always writing `_parameter.size()` assuming the root is definitely the raw `List` passed from Java.

For a readable contract, name the collection:

```java
List<UserRow> findByIds(
    @Param("tenantId") Long tenantId,
    @Param("ids") List<Long> ids
);
```

### 9.2. Accessing the Collection via the Source Object

Illustrative dynamic SQL inside a statement with proper result mapping:

```xml
SELECT id, display_name, email
FROM app_user
WHERE tenant_id = #{tenantId, jdbcType=BIGINT}
<choose>
    <when test="ids != null and ids.size() &gt; 0">
        AND id IN
        <foreach collection="_parameter.ids"
                 item="itemId"
                 open="(" separator="," close=")">
            #{itemId, jdbcType=BIGINT}
        </foreach>
    </when>
    <otherwise>
        AND 1 = 0
    </otherwise>
</choose>
```

You can write `collection="ids"` when `@Param` is used. The `_parameter.ids` version highlights that the `List` sits inside the named source object.

Inside the loop:

- `ids` is the input collection.
- `itemId` is the current element.
- `_parameter` still refers to the statement's source object; it is not replaced by each element.

Do not use `itemId` outside the loop scope as a general variable with a guaranteed value. MyBatis may generate internal names and mappings to manage each element, but applications should not rely on those implementation-specific names.

The empty-list branch in this example deliberately returns no data. Simply omitting the `IN` clause when the list is empty creates a different contract: returning every user in the tenant. Choose the intended meaning before writing dynamic conditions.

## 10. bind Creates an Additional Parameter, Does Not Mutate the DTO

For example:

```xml
<bind name="normalizedKeyword"
      value="query.keyword == null ? null : query.keyword.trim()" />
```

The new value can be used in subsequent expressions or placeholders. However:

- The `query.keyword` property is not mutated.
- The Java DTO gains no `normalizedKeyword` field.
- The `bind` variable does not become shared data across Mapper calls.
- You must ensure `query` is non-null before evaluating that expression.

Name `bind` variables so they do not collide with existing business parameters. If the same name is redefined in multiple places, resolution can become confusing between input values and dynamic SQL variables.

Values created while building SQL may be placed by MyBatis into the additional-parameters structure associated with `BoundSql`. That explains why `#{namePattern}` in the example binds cleanly even though the Mapper has no argument named `namePattern`.

You do not need to write this derived value back onto the DTO just so JDBC can read it.

## 11. _databaseId Is the Database-Type Context

Besides `_parameter`, MyBatis exposes `_databaseId` in the dynamic SQL context. This value corresponds to the database ID in `Configuration`, typically determined via `databaseIdProvider` when configured.

Example declaring a provider in the appropriate section of MyBatis configuration:

```xml
<databaseIdProvider type="DB_VENDOR">
    <property name="PostgreSQL" value="postgresql" />
    <property name="Oracle" value="oracle" />
</databaseIdProvider>
```

When the product name reported by the driver matches this configuration, an expression like:

```text
_databaseId == 'postgresql'
```

can select vendor-specific SQL fragments. If no `databaseId` has been configured, do not assume this variable always holds a desired string; it may be `null`.

Distinguish these roles:

| Name | Role |
| --- | --- |
| `_parameter` | Parameter source for the statement invocation |
| `_databaseId` | Database ID configured on `Configuration` |
| Environment ID such as `dev`/`test` | Selects the `DataSource` and transaction setup when building the factory |
| `tenantId` | Business data for the query |

Do not use `_databaseId` as `tenantId` or a deployment environment name. Both `dev` and `production` running PostgreSQL may share the same `databaseId` while having different data and connection settings.

This mechanism helps author SQL dialects; it does not automatically translate syntax, data types, or semantics across database engines.

## 12. Do Not Use Internal Names as Business Contracts

Avoid naming `@Param`, `Map` keys, or `bind` variables `_parameter` or `_databaseId`. They already have reserved roles in the dynamic context.

Likewise, `_parameter`, `bind` variables, and `foreach` variables are not properties that the application should add to every DTO just to match SQL.

A clean naming convention could be:

```text
Business arguments: tenantId, query, status, ids
bind variables: normalizedStatus, namePattern
foreach variables: itemId, item
MyBatis context: _parameter, _databaseId
```

If the input is a `Map` from a source whose key names you do not control, convert it into a request structure with an explicit contract before passing it to the Mapper. An unconstrained `Map` easily introduces colliding names and obscures data paths.

## 13. Dynamic SQL Scope and Limits of _parameter

### 13.1. Not Every Statement Needs Internal References

For a DTO with an `id` property, ordinary static SQL can simply write:

```xml
WHERE id = #{id}
```

There is no need to rewrite it as `#{_parameter.id}` just to look more explicit. `_parameter` is a dynamic-context name; do not treat it as an actual property guaranteed to exist on the input object of every statement.

In statements that do not go through the same dynamic context, placeholder and additional-parameter resolution can behave differently. A safe convention is to use business parameter paths inside `#{...}`, and use `_parameter` when you need to explicitly reference the source inside dynamic expressions.

### 13.2. Does Not Replace Statement IDs or TypeHandlers

Knowing the source object does not help MyBatis find an unregistered statement. Namespace and ID must still match the Mapper method.

After extracting the right value, a `TypeHandler` must still convert the Java type to JDBC. `_parameter` does not turn a complex DTO into a scalar value bindable to a single column.

### 13.3. Does Not Change SQL NULL Semantics Automatically

Dynamic expressions can decide whether to include or omit a clause. Yet if the resulting SQL still emits:

```xml
email = #{query.email, jdbcType=VARCHAR}
```

with a `null` value, equality does not automatically become `IS NULL`. Null handling must be designed in both OGNL conditions and the resulting SQL.

This snippet illustrates a DTO with an `email` property; the `UserSearch` in the main example did not declare that property.

### 13.4. Does Not Replace Binding with String Substitution

Even when `_parameter` exposes root data, do not use `${...}` to splice arbitrary values into SQL instead of `#{...}`. Accessing a value and safely binding a value are two separate steps.

Normalizing or computing a value via `bind` also does not permit input data to become a table name, column name, or arbitrary SQL fragment.

## 14. Direct SqlSession Calls and Spring Integration

If calling:

```java
session.selectList(statementId, search);
```

you must know whether `search` is actually a DTO, a `Map`, or another input shape. `@Param` on a Mapper method does not apply to a direct call by `statementId`, because the call never passes through that Mapper method's invocation proxy.

A statement written for `@Param("query")` expects a structure containing `query`; calling it directly with the bare DTO must be aligned with the contract rather than assuming it has the same wrapper as a Mapper call.

In MyBatis-Spring or Spring Boot, the Mapper proxy still performs parameter resolution before dynamic SQL is evaluated. Spring's session/transaction management does not turn `_parameter` into the HTTP request or inject user info into the parameter source.

Data such as `tenantId` must be passed via an explicit contract or a dedicated integration mechanism. Do not infer business data sources from the fact that the session runs inside a Spring transaction.

## 15. Diagnostics and Verification

| Symptom | What to Check |
| --- | --- |
| `_parameter != null`, yet reading `query` fails | Root is the holder structure while `query` inside is `null` |
| `_parameter.status` fails after adding `@Param("query")` | New path must go through `query` |
| `_parameter.query.status` fails with a direct DTO | Assumed a wrapper that does not exist |
| `foreach` cannot find collection | `@Param` name, collection wrapping rules, and actual path |
| `bind` variable missing from DTO yet SQL works | It is a context/additional variable, not a DTO property |
| `_databaseId` is `null` | `DatabaseId` was not configured as expected |
| `null` makes query return too many rows | Dynamic branch omitted an important filter condition |
| Name is right, yet JDBC reports type error | Java/JDBC types and `TypeHandler`, after source resolution |

When verifying in a project, choose test pairs that expose differences:

1. Direct scalar with a non-null value and with `null`.
2. Named `@Param` scalar whose inner value is `null`.
3. Direct DTO vs. the same DTO wrapped with `@Param("query")`.
4. DTO with `keyword` `null`, empty, whitespace-only, and containing wildcards.
5. `null`, empty, and multi-element collections.
6. Missing `tenantId` does not drop the tenant partition filter under the chosen policy.

Compare the final SQL, bind order/values, and returned rows. Mocking the Mapper does not prove OGNL sees the right source object.

The examples and verification cases are guidelines for applying in a project, not confirmation that they have been executed in the current environment.

## 16. Self-Check

1. Is `_parameter` always the first argument passed by the caller?
2. For `search(UserSearch query)` without `@Param`, does the variable name `query` automatically create a `query` property in the source?
3. Why is `_parameter != null` insufficient to check that a `@Param` argument's value is non-null?
4. Inside `foreach`, does `_parameter` automatically change to the current element?
5. Does `bind` creating `namePattern` modify `keyword` on the DTO?
6. Is `_databaseId` the `dev`/`test` environment ID?
7. Should you rewrite every placeholder as `#{_parameter...}`?

**Suggested Answers:**

1. No. It is the source object after the corresponding input-processing step; it can be a scalar, DTO, `Map`, or a structure holding multiple named parameters.
2. No. The direct DTO remains the root; access the DTO's actual properties.
3. The named-parameter holder can exist even when the entry inside it is `null`.
4. No. The `item` variable represents the element; the statement's source retains its own role.
5. No. It creates a value in the dynamic context without adding or mutating DTO properties automatically.
6. No. `databaseId` refers to the database type/identifier in configuration, whereas the environment ID selects the connection/transaction setup via its own mechanism.
7. No. Use business parameter paths appropriately; `_parameter` is especially useful when explicitly referencing the source in dynamic SQL.

When a parameter expression is confusing, sketch **the root object, any outer wrapper names, and the target property**. Pinpointing that exact shape helps you write accurate dynamic SQL conditions while keeping JDBC binding, result mapping, and transaction management clearly separated.