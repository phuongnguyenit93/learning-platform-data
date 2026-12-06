# Naming Parameters with @Param in Annotation-Based Mappers

In MyBatis, `@Select`, `@Update`, `@Insert`, or `@Delete` annotations define the statement to run. The `@Param` annotation on a method parameter defines the name the statement uses to look up the input value. These two annotation groups handle different tasks, yet together they form the contract between Java and SQL.

For example, `@Param("tenantId") long organizationId` lets SQL use `#{tenantId}` even though the Java variable is named `organizationId`. The name inside `@Param` is part of the mapping contract, not just a comment to make code easier to read.

This lesson covers clear naming, referencing objects and lists, and common errors that arise when changing Mapper signatures. Examples use SQL written directly inside annotations to keep parameter mapping consistent in Java code.

## 1. Foundational Example: Multiple Explicitly Named Parameters

Suppose the application has an `app_user` table with columns `id`, `tenant_id`, `email`, and `status`. A tenant is an isolated data partition in the application. The query below retrieves user IDs belonging to the right tenant and status:

```java
package com.example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select({
        "SELECT id",
        "FROM app_user",
        "WHERE tenant_id = #{tenantId}",
        "  AND status = #{status}",
        "ORDER BY id"
    })
    List<Long> findIdsByStatus(
            @Param("tenantId") long tenantId,
            @Param("status") String status);
}
```

Call:

```java
List<Long> ids = userMapper.findIdsByStatus(10L, "ACTIVE");
```

You can picture MyBatis receiving a parameter namespace like this:

```text
"tenantId" -> 10L
"status"   -> "ACTIVE"
```

This is a conceptual model to explain lookup, not a requirement for the application to construct a `Map` manually. The mapper proxy builds the appropriate parameter structure before executing the statement.

Path of each value:

```text
First argument  -> @Param("tenantId") -> #{tenantId} -> first ?
Second argument -> @Param("status")   -> #{status}   -> second ?
```

The prepared SQL has the form:

```sql
SELECT id
FROM app_user
WHERE tenant_id = ?
  AND status = ?
ORDER BY id
```

`@Param` creates the lookup name; `#{...}` requests binding the value. The database receives values through prepared statement parameters, not the literal string `#{tenantId}` to resolve on its own.

MyBatis provides `@Param` in the `org.apache.ibatis.annotations` package. Do not confuse it with identically named annotations from other libraries, such as Spring Data. A wrong import may still compile if that library is on the classpath, yet it will not establish the parameter-naming contract MyBatis expects. See [MyBatis Mapper Annotations documentation](https://mybatis.org/mybatis-3/java-api.html#mapper-annotations).

## 2. Annotation Names Are Independent of Java Variable Names

These two signatures share the same naming contract with SQL:

```java
List<Long> findIdsByStatus(
        @Param("tenantId") long tenantId,
        @Param("status") String status);
```

```java
List<Long> findIdsByStatus(
        @Param("tenantId") long organizationId,
        @Param("status") String accountState);
```

If the statement still uses `#{tenantId}` and `#{status}`, renaming the Java variables does not alter the declared binding names. Conversely, changing `@Param("state")` while leaving `#{status}` in the SQL is an out-of-sync change.

Choose names based on business meaning:

| Uninformative Name | Clearer Name |
|---|---|
| `a`, `b` | `tenantId`, `userId` |
| `value` | `newEmail` |
| `list` | `userIds` |
| `obj` | `filter`, `command` |
| `v1`, `v2` | `expectedVersion`, `newStatus` |

Useful practical conventions:

- Use unique names within the same method.
- Use readable Java names, typically camelCase.
- Name all data parameters when a method takes multiple parameters.
- Avoid using `param1`, `param2` as business names because they easily collide with auto-generated aliases.
- When renaming a `@Param`, search all expressions using that name in the corresponding statement.

Do not use `@Param("user.id")` to express a nested property. Name the root `@Param("user")`, then access the property with `#{user.id}`.

Parameter names are case-sensitive. `tenantId`, `tenantID`, and `TenantId` should not be treated as equivalent spellings. The `mapUnderscoreToCamelCase` setting applies to result mapping and does not automatically fix input parameter naming mismatches.

## 3. Without @Param, What Does MyBatis Rely On?

For multiple parameters, MyBatis provides positional aliases such as `param1` and `param2`. Actual Java names also depend on configuration and compiler metadata. Therefore, never assume "source-code variable names always work in SQL".

An example that introduces implicit dependency:

```java
@Select({
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{tenantId} AND status = #{status}"
})
List<Long> findIdsByStatus(long tenantId, String status);
```

To use declared signature names without `@Param`, the project must preserve parameter names in bytecode using the `-parameters` compiler flag and enable `useActualParamName`. That setting defaults to `true`, but the setting alone cannot supply metadata omitted during compilation. See [useActualParamName configuration](https://mybatis.org/mybatis-3/configuration.html#settings).

A statement using `#{param1}` and `#{param2}` can work:

```java
@Select({
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{param1} AND status = #{param2}"
})
List<Long> findIdsByStatus(long tenantId, String status);
```

However, swapping the order of two parameters changes the meaning of positional aliases. When parameters share the same type, such as two `long` values, the compiler cannot catch swapped roles. Business names via `@Param` make the SQL easier to audit.

Even when `@Param` is present, MyBatis may still provide `paramN` aliases additionally. Stick consistently to the declared names within a statement and avoid mixing `#{tenantId}` with `#{param2}` in the same method.

`RowBounds` and `ResultHandler` are special MyBatis parameters, not ordinary data parameters bound into SQL. If `limit` or `offset` is needed directly inside the SQL, declare separate data parameters with clear names; do not expect `@Param` to turn `RowBounds` into a SQL value.

## 4. A Single Parameter Can Still Use @Param

Example taking only one identifier:

```java
@Select("SELECT email FROM app_user WHERE id = #{userId}")
String findEmail(@Param("userId") long id);
```

The name `userId` is an explicit choice. If `tenantId` is added later, the old parameter contract remains easy to identify and update.

A single scalar parameter without `@Param` can work with placeholders via MyBatis's single-type handling. That does not prove arbitrary names will keep working once a second parameter is added or the input is wrapped into a named object.

More importantly, for an object parameter, adding `@Param` changes the property access path.

### 4.1. Object without a root name

Suppose `UserFilter` has getters `getStatus()` and `getMinimumId()`:

```java
@Select({
    "SELECT id FROM app_user",
    "WHERE status = #{status}",
    "  AND id >= #{minimumId}",
    "ORDER BY id"
})
List<Long> findIds(UserFilter filter);
```

With a single POJO without `@Param`, the statement accesses properties of the object directly, such as `#{status}`. You do not prepend `filter` just because the Java variable happens to be named `filter`.

### 4.2. Object with a root name

```java
@Select({
    "SELECT id FROM app_user",
    "WHERE status = #{filter.status}",
    "  AND id >= #{filter.minimumId}",
    "ORDER BY id"
})
List<Long> findIds(@Param("filter") UserFilter filter);
```

Now the object sits under the name `filter`; the statement uses `filter.status` and `filter.minimumId`. That is why you should never mechanically add or remove `@Param` without checking the associated SQL.

You can summarize it with a table:

| Input Signature | Path in Statement |
|---|---|
| `find(UserFilter filter)` | `#{status}` |
| `find(@Param("filter") UserFilter filter)` | `#{filter.status}` |
| `find(@Param("tenantId") long id, @Param("filter") UserFilter filter)` | `#{tenantId}`, `#{filter.status}` |
| `find(Map<String, Object> values)` with key `status` | `#{status}` |
| `find(@Param("values") Map<String, Object> values)` | `#{values.status}` |

A typed DTO class usually helps IDEs and readers understand the contract better than `Map<String, Object>`. Even so, property names inside SQL strings still need verification at runtime.

How single direct parameters and named wrapped parameters work is shown in [MyBatis ParamNameResolver source](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/reflection/ParamNameResolver.html).

## 5. Combining Named Objects with Dynamic SQL in Annotations

Here is a minimal `UserFilter` used for the example:

```java
package com.example.users;

public final class UserFilter {
    private final String status;
    private final Long minimumId;

    public UserFilter(String status, Long minimumId) {
        this.status = status;
        this.minimumId = minimumId;
    }

    public String getStatus() { return status; }
    public Long getMinimumId() { return minimumId; }
}
```

Mapper:

```java
@Select({
    "<script>",
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{tenantId}",
    "<if test='filter != null and filter.status != null'>",
    "  AND status = #{filter.status}",
    "</if>",
    "<if test='filter != null and filter.minimumId != null'>",
    "  AND id &gt;= #{filter.minimumId}",
    "</if>",
    "ORDER BY id",
    "</script>"
})
List<Long> searchIds(
        @Param("tenantId") long tenantId,
        @Param("filter") UserFilter filter);
```

In this example, there are two places referencing the name:

- `test='filter != null ...'` evaluates the dynamic SQL expression.
- `#{filter.status}` binds the value when the SQL branch is included in the statement.

Both must align with `@Param("filter")`. Changing it to `@Param("criteria")` requires updating both the `test` expressions and the placeholders.

The `<script>` tag enables dynamic SQL tags inside annotations. Because the content is parsed as XML, the example writes the comparison operator as `&gt;=`; characters such as `<` and `&` must also follow XML rules when they appear in the corresponding content. See [MyBatis script documentation](https://mybatis.org/mybatis-3/dynamic-sql.html#script).

If `filter` is `null`, this query keeps the tenant condition and skips both optional filters. That is a business decision in this example, not a default meaning that `@Param` assigns to `null`.

## 6. Naming Lists for Use with foreach

When accepting a list, give it a name describing the element type rather than relying on implicit names:

```java
@Select({
    "<script>",
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{tenantId}",
    "  AND id IN",
    "<foreach collection='userIds' item='userId'",
    "         open='(' separator=',' close=')'>",
    "  #{userId}",
    "</foreach>",
    "ORDER BY id",
    "</script>"
})
List<Long> findExistingIds(
        @Param("tenantId") long tenantId,
        @Param("userIds") List<Long> userIds);
```

There are three names with distinct roles:

| Name | Where Declared | Role |
|---|---|---|
| `tenantId` | `@Param("tenantId")` | Method-level data value |
| `userIds` | `@Param("userIds")` | Input collection for `foreach` |
| `userId` | `item='userId'` | Local loop variable representing the current element |

`collection='userIds'` does not use `#{userIds}` syntax. The `collection` attribute expects an expression pointing to the collection; the placeholder inside the loop body binds each element.

This example requires `userIds` to be non-null, non-empty, and contain valid identifiers. The application layer can return an empty result immediately if the list is empty, or reject the input per contract. It should not produce incomplete SQL like `AND id IN` with no list.

If only a single `List` is passed without `@Param`, MyBatis provides convenience names like `list` and `collection`; for arrays there is `array`. Once `@Param("userIds")` is specified, use `userIds` itself and do not assume the alias `list` is still present. Collection and array wrapping rules are in [ParamNameResolver](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/reflection/ParamNameResolver.html).

Explicit naming also makes adding `tenantId` or a second filter less dependent on single-collection special cases.

## 7. Updating with Multiple Parameters and Explicit Null Handling

The same naming rules apply to `@Update`, not only `@Select`:

```java
import org.apache.ibatis.annotations.Update;

@Update({
    "UPDATE app_user",
    "SET email = #{newEmail,jdbcType=VARCHAR}",
    "WHERE tenant_id = #{tenantId}",
    "  AND id = #{userId}"
})
int changeEmail(
        @Param("tenantId") long tenantId,
        @Param("userId") long userId,
        @Param("newEmail") String newEmail);
```

This example assumes the `email` column allows `NULL`, and `newEmail = null` means intentionally clearing the email. `jdbcType=VARCHAR` specifies the JDBC type when binding a null value. If business rules forbid clearing the email, reject the input before calling the Mapper.

`@Param` does not perform the following:

- It does not validate whether an email string is well-formed.
- It does not convert null values to empty strings.
- It does not open or commit transactions.
- It does not automatically add access-control conditions.
- It does not determine how result columns map back to Java objects.

The returned `int` in normal update execution is the number of affected rows. Interpreting `0` as "not found", "unauthorized", or another business outcome must be designed separately. If the application uses batching, how update counts are retrieved and checked must match the batch flush mechanism.

## 8. @Param Does Not Turn Table or Column Names into Value Parameters

The following example does not produce dynamic column sorting as many expect:

```java
@Select("SELECT id FROM app_user ORDER BY #{sortColumn}")
List<Long> findSortedIds(@Param("sortColumn") String sortColumn);
```

`#{sortColumn}` is a bound value. Depending on the database, the statement may be rejected or fail to sort by the passed identifier. Prepared statements do not use value placeholders to substitute column names or SQL keywords.

Switching to `${sortColumn}` switches to direct string interpolation. Having `@Param` does not sanitize or constrain that string's contents. For a small set of sort options, write fixed branches:

```java
@Select({
    "<script>",
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{tenantId}",
    "<choose>",
    "  <when test='sortBy == &quot;email&quot;'>ORDER BY email, id</when>",
    "  <otherwise>ORDER BY id</otherwise>",
    "</choose>",
    "</script>"
})
List<Long> findSortedIds(
        @Param("tenantId") long tenantId,
        @Param("sortBy") String sortBy);
```

Here the `ORDER BY` fragments are defined in source code. `sortBy` merely selects among existing fragments rather than becoming an arbitrary SQL snippet. This is the difference between naming an input and deciding how much control the input has over query structure.

## 9. Diagnosing BindingException via the Naming Contract

A common error looks like:

```text
Parameter 'status' not found.
Available parameters are [tenantId, state, param1, param2]
```

The order or set of displayed names can vary by method and configuration. The message above indicates that the statement looked for `status`, while the available namespace contains `state`.

Out-of-sync example:

```java
@Select({
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{tenantId} AND status = #{status}"
})
List<Long> findIdsByStatus(
        @Param("tenantId") long tenantId,
        @Param("state") String status);
```

The fix is to pick one contract and align both sides—for example, keeping `@Param("status")` with `#{status}`. Renaming the Java variable `status` to `state` while keeping the old annotation does not fix this error.

A practical diagnostic sequence:

1. Confirm the import is `org.apache.ibatis.annotations.Param`.
2. List the root names from `@Param` annotations on the method being called.
3. Compare them against root names in `#{...}`, `test`, `collection`, and `bind` if present.
4. For nested paths, inspect the getters or keys of the inner object.
5. Check whether a recent change added or removed `@Param` on a POJO or collection parameter.
6. Run the exact method through a real Mapper to observe binding errors and generated SQL.

Distinguish two error categories:

| Symptom | What to Inspect |
|---|---|
| Root parameter not found, such as `filter` | `@Param` name, multi-parameter namespace, missing or extra prefix |
| Has `filter`, cannot read `minimumId` | DTO property, getter, Map key, inner object |
| Cannot find `userIds` in `foreach` | Collection name and Mapper signature |
| SQL missing `IN (...)` clause | Empty list, dynamic SQL, and input policy |
| No error thrown, wrong data filtered | Passed values, SQL conditions, swapped parameter roles |

Not every parameter error is a naming error. If the name is right but the value has an incompatible type, check `TypeHandler`, JDBC type, and schema instead of continuing to change `@Param`.

## 10. Verifying What the Compiler Cannot See

Annotations hold SQL strings, so the Java compiler cannot fully cross-check `@Param("status")` against `#{status}`. A test that only mocks the Mapper will not verify this step.

With illustrative data:

| id | tenant_id | status |
|---|---|---|
| 1 | 10 | ACTIVE |
| 2 | 10 | DISABLED |
| 3 | 20 | ACTIVE |

Verification cases should include:

- `findIdsByStatus(10, "ACTIVE")` returns only ID `1`.
- Swapping argument order at call sites cannot accidentally filter the wrong tenant if types allow confusion; test data should include multiple tenants to catch missing or wrong conditions.
- Renaming a Java variable while keeping `@Param` unchanged does not alter binding behavior.
- `searchIds(10, null)` adheres to the defined optional-filter policy.
- `searchIds(10, filter)` uses the `filter` prefix and DTO properties properly.
- `findExistingIds` with a multi-element list binds each ID; an empty list is handled upfront or via the designed SQL policy.
- `changeEmail` handles null per contract and does not affect users in other tenants.

These tests should run against a real MyBatis-registered Mapper and a database compatible with the SQL used. Do not write tests solely to assert via reflection that an annotation exists when the behavior you need to protect is query execution.

Names declared with `@Param` bridge the Java signature and expressions inside the statement. Keeping root names clear, synchronizing property paths, and verifying via real queries keeps annotation-based Mappers easy to evolve while maintaining a consistent parameter-mapping contract.