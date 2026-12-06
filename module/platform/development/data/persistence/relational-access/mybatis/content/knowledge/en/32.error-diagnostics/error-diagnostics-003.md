# Parameter not found Error and @Param Naming

In MyBatis, an SQL statement can be syntactically valid yet a mapper call still fails because the parameter name in SQL does not match the parameter object MyBatis constructs. The error typically appears as:

```text
org.apache.ibatis.binding.BindingException:
Parameter 'id' not found. Available parameters are [userId, param1]
```

This message indicates MyBatis is looking for the key `id`, whereas the current call provides different keys. The order of names in the list may vary; what matters is the missing name and the set of available names.

This lesson in the **Error Diagnostics** chapter of **MYBATIS** focuses on consistent parameter naming across mapper methods, XML or annotation SQL, and dynamic SQL expressions. The goal is to fix the parameter-passing contract properly while avoiding quick workarounds that cause errors to resurface after method signature or Java compilation changes.

## 1. Reproducing the error from a minimal example

Suppose the mapper method is declared as:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    User findById(@Param("userId") Long userId);
}
```

In XML, the SQL uses a different name:

```xml
<mapper namespace="example.persistence.UserMapper">
    <select id="findById" resultType="example.domain.User">
        SELECT id, display_name
        FROM app_user
        WHERE id = #{id}
    </select>
</mapper>
```

When called:

```java
User user = userMapper.findById(42L);
```

MyBatis knows the value `42L` under the name `userId` as specified by `@Param("userId")`. For this mapper call, it also has the generic name `param1`. The XML requests `id`, so value lookup fails.

The direct fix is to align the names:

```xml
WHERE id = #{userId}
```

Alternatively, change the annotation to `@Param("id")` if that is the mapper's chosen convention. You do not need to rename the SQL column: the column name `id` and the parameter name `userId` belong to opposite sides.

```text
Database column name        id
Java variable name          userId
Name exposed to MyBatis     userId, specified by @Param("userId")
Lookup expression           #{userId}
```

## 2. What does MyBatis see when a mapper is called?

When using a mapper proxy, MyBatis processes Java arguments before building and executing the SQL statement. The object passed into the SQL engine is not always a map containing Java variable names.

```mermaid
flowchart LR
    A[Mapper method arguments] --> B[Resolve parameter names]
    B --> C[Single object or parameter map]
    C --> D[Evaluate dynamic SQL]
    D --> E[Extract values for placeholders]
    E --> F[Bind to JDBC and execute SQL]
```

For parameter-naming errors, what matters is identifying the shape of the object at step C. `parameterType` in XML does not add missing keys and does not replace the role of `@Param`.

Common cases:

| Mapper signature | Typical SQL access | Key point to remember |
|---|---|---|
| `find(Filter filter)` | `#{status}`, `#{ownerId}` | For a single POJO without `@Param`, the POJO's properties sit at the root |
| `find(@Param("filter") Filter filter)` | `#{filter.status}` | With `@Param`, access must go through the declared name |
| `find(@Param("status") String s, @Param("ownerId") Long o)` | `#{status}`, `#{ownerId}` | The annotation name determines the name used in SQL |
| `find(Map<String, Object> params)` | `#{status}` if the map has key `status` | Keys are determined by what the caller puts in the map |
| `find(@Param("params") Map<String, Object> params)` | `#{params.status}` | The map is placed under the key `params` |
| `find(@Param("ids") List<Long> ids)` | `collection="ids"` in `foreach` | Use explicit names instead of relying on default names |

`RowBounds` and `ResultHandler` are special argument types that mapper parameter resolution does not place into the ordinary SQL parameter set. Do not count them as query criteria when reasoning about parameter counts or positions.

### 2.1 A single POJO without @Param: accessing properties at the root

```java
public final class UserFilter {
    private String status;
    private Long ownerId;

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public Long getOwnerId() {
        return ownerId;
    }

    public void setOwnerId(Long ownerId) {
        this.ownerId = ownerId;
    }
}
```

Mapper accepting a single business object:

```java
List<User> findUsers(UserFilter filter);
```

SQL accesses properties directly:

```xml
<select id="findUsers" resultType="example.domain.User">
    SELECT id, display_name
    FROM app_user
    <where>
        <if test="status != null">
            status = #{status}
        </if>
        <if test="ownerId != null">
            AND owner_id = #{ownerId}
        </if>
    </where>
</select>
```

Do not prepend `filter.` simply because the Java parameter variable is named `filter`. In this case, the root object itself is `UserFilter`, not a map containing a `filter` key.

If an expression requests a property that does not exist on the POJO, the error may be a getter or reflection error rather than the exact `Parameter not found` string. Distinguish an invalid path shape from a missing key in a parameter map.

### 2.2 Adding @Param changes the access path

Change the method to:

```java
List<User> findUsers(@Param("filter") UserFilter filter);
```

Then the SQL must change accordingly:

```xml
<select id="findUsers" resultType="example.domain.User">
    SELECT id, display_name
    FROM app_user
    <where>
        <if test="filter != null and filter.status != null">
            status = #{filter.status}
        </if>
        <if test="filter != null and filter.ownerId != null">
            AND owner_id = #{filter.ownerId}
        </if>
    </where>
</select>
```

Adding only the annotation while keeping `#{status}` and `test="status != null"` changes the mapper's parameter contract while leaving the SQL on the old contract.

The condition `filter != null` handles the case where the passed-in object is `null`. It does not fix a misspelled root name, such as using `criteria` when the annotation declares `filter`.

### 2.3 A single scalar value can mislead learners

With a single simple argument handled by a `TypeHandler`, such as `Long`, a placeholder can be bound directly from the argument value itself. Consequently, some single-parameter mappers without `@Param` still run even though the name inside `#{...}` does not correspond to any real Java property.

Do not conclude from this that any placeholder name is valid in any method. When a second argument or `@Param` is added, MyBatis may switch to a parameter map and require specific key names. This is why a previously working query can start throwing errors after expanding a method signature.

For a single parameter with clear business meaning, you can standardize immediately:

```java
User findById(@Param("userId") Long userId);
```

```xml
WHERE id = #{userId}
```

## 3. Multiple parameters: Java names are not guaranteed to be MyBatis names

Consider the method:

```java
List<User> findUsers(String status, Long ownerId);
```

Without annotations, the names MyBatis can use depend on the `useActualParamName` setting and parameter metadata in bytecode. `useActualParamName` is enabled by default in modern MyBatis versions, but obtaining actual Java parameter names via reflection requires code to be compiled with the `-parameters` option.

In environments that do not preserve that metadata, names supplied by reflection typically look like `arg0`, `arg1`. When `useActualParamName` is disabled, MyBatis uses index-based names such as `0`, `1`. For multi-parameter maps, generic names `param1`, `param2` are also commonly included.

Therefore, an error may show:

```text
Parameter 'status' not found.
Available parameters are [arg1, arg0, param1, param2]
```

The available list is the evidence from the current execution. Do not guess names based on IDE settings or the fact that the source code still says `status`.

An explicit, controllable declaration:

```java
List<User> findUsers(
        @Param("status") String status,
        @Param("ownerId") Long ownerId);
```

```xml
<select id="findUsers" resultType="example.domain.User">
    SELECT id, display_name
    FROM app_user
    WHERE status = #{status}
      AND owner_id = #{ownerId}
</select>
```

The Java variable name can be renamed to `requestedStatus`, yet if the annotation remains `@Param("status")`, the name used in SQL stays `status`.

### Why not switch quickly to param1, param2?

Generic names help read error messages and understand the mechanism, but they tie query semantics to argument position. Swapping two arguments of the same type can cause the SQL to receive the wrong values without raising any parameter-name error.

For example, `param1` and `param2` do not indicate which value is `tenantId` and which is `ownerId`. Using `@Param("tenantId")` and `@Param("ownerId")` expresses the contract right on the mapper.

`@Param` names within one method must also be distinct. If two arguments use the same name, the parameter map may overwrite values instead of producing an immediately noticeable error. Avoid business names colliding with generic names like `param1`, `param2` to keep the contract readable and predictable.

## 4. Parameter name errors in dynamic SQL

Not only `#{...}` uses parameter names. Expressions in `if`, `when`, `bind`, and `foreach` must also see the same parameter structure.

### 4.1 Fixing the placeholder but forgetting the if condition

Mapper:

```java
List<User> search(@Param("keyword") String keyword);
```

Incorrect XML:

```xml
<if test="name != null and name != ''">
    AND display_name = #{keyword}
</if>
```

`#{keyword}` is right, yet `name` in `test` is still wrong. The error can occur as soon as MyBatis evaluates the expression to build SQL, before binding placeholders to JDBC.

Consistent XML:

```xml
<if test="keyword != null and keyword != ''">
    AND display_name = #{keyword}
</if>
```

When renaming a parameter, inspect the entire statement, including SQL fragments pulled in via `include`. An old name inside a fragment can still cause the new call to fail.

### 4.2 Confusing collection name with foreach item

Mapper:

```java
List<User> findByIds(@Param("ids") List<Long> ids);
```

Correct XML:

```xml
<select id="findByIds" resultType="example.domain.User">
    SELECT id, display_name
    FROM app_user
    WHERE id IN
    <foreach collection="ids"
             item="userId"
             open="("
             separator=","
             close=")">
        #{userId}
    </foreach>
</select>
```

The two names have distinct roles:

- `ids` is the collection name passed via `@Param`.
- `userId` is the loop variable representing a single element.

Do not change `collection="ids"` to `collection="userId"`. Inside the loop, bind the element with `#{userId}`, not the entire list with `#{ids}`.

When elements are objects, paths start from `item`:

```xml
<foreach collection="users" item="user" separator=",">
    (#{user.id}, #{user.displayName})
</foreach>
```

Handling an empty list is a separate requirement. Decide whether the mapper returns empty, omits the condition, or rejects before calling SQL; fixing parameter names does not solve an `IN` clause with zero elements.

### 4.3 When do list, collection, or array names exist?

For a single collection argument without `@Param`, MyBatis wraps it to provide convenient names:

- A `Collection` gets the name `collection`.
- If it is a `List`, it also gets the name `list`.
- An array gets the name `array`.

In versions with corresponding support and when actual names are available, the wrapper may also include the actual parameter name. Do not assume Java variable names are always present simply because one current environment works.

When `@Param("ids")` is declared, use `ids`. Do not expect convenience names like `list` or `collection` to be added automatically for every method with a collection, especially methods with multiple arguments or annotations.

Recommended application code example:

```java
List<User> findByIdsAndStatus(
        @Param("ids") List<Long> ids,
        @Param("status") String status);
```

```xml
WHERE status = #{status}
  AND id IN
<foreach collection="ids" item="id" open="(" separator="," close=")">
    #{id}
</foreach>
```

## 5. Maps, nested objects, and null values

### 5.1 A Map without @Param

```java
List<User> findByMap(Map<String, Object> params);
```

Caller code:

```java
Map<String, Object> params = new HashMap<>();
params.put("status", "ACTIVE");
params.put("ownerId", 7L);

List<User> users = mapper.findByMap(params);
```

XML uses keys `status` and `ownerId` at the root:

```xml
WHERE status = #{status}
  AND owner_id = #{ownerId}
```

The Java variable name `params` does not automatically create a `params` wrapper layer. If the mapper changes to `@Param("params") Map<String, Object> params`, XML must use `#{params.status}` and `#{params.ownerId}`.

Also distinguish an ordinary application map from the mapper's internal parameter map. With an ordinary map, an absent key may resolve to `null` rather than always raising `BindingException`. Thus, "no exception" must not be used to conclude all key names are correct.

### 5.2 Name exists but value is null

```java
mapper.findUsers(null, 7L);
```

If the signature has `@Param("status")` and `@Param("ownerId")`, the key `status` still exists even when its value is `null`. The issue may shift to SQL logic or how JDBC handles `null`, rather than a missing `status` name.

Conversely, using `#{state}` when only `status` is declared is a naming error even when `status` is non-null.

Do not add `jdbcType` to fix a naming error:

```xml
<!-- Still wrong if the mapper never provides the name state -->
#{state, jdbcType=VARCHAR}
```

`jdbcType` describes how to bind a value, whereas the name before the comma specifies where to fetch the value.

### 5.3 Nested paths must match at every level

With:

```java
List<User> find(@Param("filter") UserFilter filter);
```

`#{filter.ownerId}` requires both the key `filter` and the property `ownerId`. Writing `filter` correctly while misspelling `ownerID` still leaves a property error. Java names are case-sensitive.

`mapUnderscoreToCamelCase` serves column-to-property mapping on the result side; it does not turn `#{owner_id}` into `#{ownerId}` and does not fix input parameter paths automatically.

## 6. Distinguishing mapper proxy calls from direct SqlSession calls

Annotations on mapper methods are used when calling through a mapper proxy:

```java
UserMapper mapper = sqlSession.getMapper(UserMapper.class);
User user = mapper.findById(42L);
```

When calling a statement directly:

```java
User user = sqlSession.selectOne(
        "example.persistence.UserMapper.findById",
        parameterObject);
```

`parameterObject` is determined by the caller. MyBatis does not look up annotations on a Java method solely because the statement string matches that method's name.

To let SQL use `#{userId}` while keeping a clear contract, pass a map:

```java
Map<String, Object> parameters = new HashMap<>();
parameters.put("userId", 42L);

User user = sqlSession.selectOne(
        "example.persistence.UserMapper.findById",
        parameters);
```

When diagnosing, check the actual call path. Reading the right mapper interface while overlooking a code branch calling `SqlSession` directly can lead to false conclusions about which names the SQL receives.

## 7. An immediately actionable diagnostic workflow

### Step 1: Read the root cause

In a Spring Boot application, the exception may be wrapped inside an integration exception. Locate `BindingException` and the message containing `Parameter '...' not found` in the cause chain.

Record three facts:

1. Which statement or mapper method was running.
2. Which name MyBatis reported as missing.
3. The `Available parameters` list, if present.

Do not begin by changing `resultMap`, transactions, or connection pool settings when current evidence points to input parameter names.

### Step 2: Compare signature and call style

Check whether the mapper accepts a single POJO, multiple arguments, a map, or a collection. Identify every `@Param`, including cases where only one of several arguments is annotated.

The annotation must be:

```java
import org.apache.ibatis.annotations.Param;
```

Same-named annotations from other libraries do not substitute for `org.apache.ibatis.annotations.Param` in MyBatis's naming mechanism. HTTP parameter binding annotations on controllers also do not automatically create names for mappers.

### Step 3: Check every place the name is used

Search for the missing name across the statement and related fragments:

```text
#{...}
${...}
<if test="...">
<when test="...">
<foreach collection="...">
<bind name="..." value="...">
```

With `<bind>`, distinguish `name` (the newly created variable) from `value` (the expression reading existing parameters). For instance, an expression creating a variable from `filter.keyword` still requires `filter` to be valid before the new variable can be used.

Check annotation SQL and provider-generated SQL as well if the mapper uses those declaration styles.

### Step 4: Choose a consistent contract

For multiple arguments with distinct meanings, declare `@Param` explicitly on each SQL argument. For a single POJO, pick either root-level property access or a wrapper name such as `filter`, then update SQL consistently with that choice.

If the project intentionally relies on Java parameter names instead of annotations, verify the MyBatis settings and compilation configuration of the actual artifact. Working in an IDE does not prove the deployed artifact retains the same metadata.

### Step 5: Re-execute through a real mapper

Call the exact mapper method with the same input shape that triggered the error. A mocked test returning canned data does not run parameter resolution and will not detect this mismatch.

If the error occurs only when a filter is present, test both with and without the filter value. Dynamic SQL may reference a wrong name only when a particular branch is enabled.

## 8. Small regression test in Spring Boot

The example below tests a two-parameter contract directly. It assumes the project already has MyBatis test setup with `mybatis-spring-boot-starter-test` and an H2 test database.

The mapper uses annotation SQL so the example does not depend on an extra XML file:

```java
package example.persistence;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

@Mapper
public interface UserCountMapper {

    @Select("SELECT COUNT(*) FROM app_user "
            + "WHERE status = #{status} AND id >= #{minId}")
    long countByStatus(
            @Param("status") String status,
            @Param("minId") long minId);
}
```

JUnit 5 test placed in the application root package or a package scanned for mappers by the test configuration:

```java
package example.persistence;

import org.junit.jupiter.api.Test;
import org.mybatis.spring.boot.test.autoconfigure.MybatisTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.jdbc.Sql;

import static org.junit.jupiter.api.Assertions.assertEquals;

@MybatisTest
@Sql(statements = {
        "CREATE TABLE app_user (id BIGINT PRIMARY KEY, status VARCHAR(20))",
        "INSERT INTO app_user (id, status) VALUES (1, 'ACTIVE')",
        "INSERT INTO app_user (id, status) VALUES (2, 'ACTIVE')",
        "INSERT INTO app_user (id, status) VALUES (3, 'LOCKED')"
})
class UserCountMapperTest {

    @Autowired
    private UserCountMapper mapper;

    @Test
    void bindsBothNamedParameters() {
        assertEquals(1L, mapper.countByStatus("ACTIVE", 2L));
        assertEquals(1L, mapper.countByStatus("LOCKED", 2L));
        assertEquals(0L, mapper.countByStatus("ACTIVE", 10L));
    }
}
```

This example assumes a clean test database without an existing `app_user` table. In projects with migrations or shared schemas, prepare data using the existing mechanism rather than recreating tables.

The test values are chosen to verify that both `status` and `minId` actually affect the result. The test passes through the mapper proxy, name resolution, SQL generation, and JDBC binding, thereby testing what a mocked mapper skips.

When fixing an XML statement, the test should call the exact mapper backed by that XML. Do not replace the statement with `@Select` just to make the test easy to run, as that leaves the misnamed XML unexecuted.

## 9. Fixes that easily lead in the wrong direction

| Fix | Why it does not solve the real problem | Appropriate handling |
|---|---|---|
| Switching `#{userId}` to `${userId}` | Still requires the right name, while switching to direct string substitution | Keep `#{...}` binding and align the name |
| Adding `parameterType="map"` | Does not automatically create a map or missing keys for the mapper call | Fix the signature, annotation, or passed object |
| Adding `jdbcType` | Does not create the missing parameter name | Fix the name first; handle bind types when a type error arises |
| Enabling `mapUnderscoreToCamelCase` | Does not rewrite input key names | Use the exact Java property path |
| Replacing everything with `param1`, `param2` | Ties parameter meaning to argument order | Assign domain names with `@Param` |
| Fixing only `#{...}` | Old names may remain in dynamic SQL or fragments | Check all expressions in the statement |
| Catching the exception and returning an empty list | Disguises a mapper contract bug as a business result | Fix the mapper and add a test through a real mapper |
| Trying to clear caches | Does not alter the names supplied by the mapper call | Inspect the parameter structure and root cause |

For data values, `#{...}` remains the choice so MyBatis binds them via prepared statements. `${...}` should only be used for controlled, specifically designed SQL structural insertion; it is not a fix for name-resolution errors.

## 10. Self-check on reading parameter contracts

With mapper:

```java
List<User> search(
        @Param("criteria") UserFilter filter,
        @Param("limit") int limit);
```

Determine the right way to write it before reading the explanation:

```xml
<if test="criteria != null and criteria.status != null">
    AND status = #{criteria.status}
</if>
LIMIT #{limit}
```

The name `criteria` comes from the annotation; the Java variable name `filter` is not the public parameter name in SQL. `status` is a property inside the object placed under `criteria`. `limit` is another key in the parameter map.

If you change the signature to a single parameter `search(UserFilter filter)` and remove all annotations, the normal path reverts to `#{status}`. Therefore, changing a mapper signature should always be reviewed alongside the related SQL.

When encountering `Parameter not found`, start with a concrete question: **which path is the statement asking for, and what parameter structure does the current call actually provide?** Answering both sides tells you whether to fix the annotation name, XML path, map key, or `SqlSession` call.