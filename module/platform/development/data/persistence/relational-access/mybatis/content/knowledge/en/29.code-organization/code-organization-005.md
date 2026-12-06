# Naming Conventions for Statements, Parameters, and `resultMap`

Names in MyBatis do more than help code readers understand intent. `namespace`, statement `id`, names in `@Param`, paths inside `#{...}`, and `resultMap` are parts of the contract linking Java to SQL. Getting one name wrong can prevent a mapper from finding its statement, reading parameters, or mapping all fields.

A good set of conventions meets two goals: accurately reflecting the query's behavior and ensuring names align across interfaces, XML, logs, and tests. This guide builds a convention suitable for MyBatis projects; illustrative names represent project choices rather than framework-enforced prefixes.

## 1. Map of names to distinguish

| Component | Example | Role |
|---|---|---|
| Mapper interface | `com.example.user.persistence.UserMapper` | Java API for SQL operations |
| XML namespace | `com.example.user.persistence.UserMapper` | Name scope of the mapper |
| Short statement ID | `findSummaryById` | Operation name within the namespace |
| Fully qualified statement ID | `com.example.user.persistence.UserMapper.findSummaryById` | Identifier of the mapped statement in configuration |
| Parameter name | `criteria`, `tenantId`, `user` | Name referenced from SQL |
| Java property | `displayName` | Property on the parameter or result object |
| Column or column label | `display_name`, `user_display_name` | Column name or alias supplied by JDBC |
| Result map ID | `userSummaryMap` | Name of the result mapping rule |
| SQL fragment ID | `userSearchPredicate` | Name of a reusable SQL snippet via `<include>` |

Do not refer to all of these names as "query names." Each category has its own lookup mechanism. For example, `userSummaryMap` is a mapping definition, not a statement that can be invoked to execute SQL.

## 2. `namespace` follows the mapper interface's fully qualified name

Given an interface:

```java
package com.example.user.persistence;

public interface UserMapper {
    UserSummaryRow findSummaryById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

Corresponding XML:

```xml
<mapper namespace="com.example.user.persistence.UserMapper">
    <!-- Mapper statements and resultMaps. -->
</mapper>
```

In typical mapper-interface organization, using the interface's fully qualified name as the namespace allows MyBatis to bind Java methods to statements.

Do not use a resource path or filename as the namespace:

```text
mapper/user/UserMapper.xml          -- Resource path
com.example.user.persistence.UserMapper -- Namespace
```

The two values can be organized closely to ease discovery, but they are not interchangeable. The XML file must also be loaded into the right configuration; a valid namespace does not make an unregistered resource get read automatically.

Practical conventions:

- Every mapper interface has a clear namespace.
- XML uses the exact package and class name, including case sensitivity.
- When changing packages, update the namespace and related fully qualified references.
- If splitting XML across multiple resources, explicitly manage ID ownership and resource loading; never let two files accidentally define the same statement.

## 3. Statement ID matches the mapper method name

A method:

```java
UserSummaryRow findSummaryById(...);
```

pairs with:

```xml
<select id="findSummaryById" resultMap="userSummaryMap">
    ...
</select>
```

The fully qualified identifier is:

```text
com.example.user.persistence.UserMapper.findSummaryById
```

`MappedStatement.getId()` returns the statement identifier, so this name can also appear in logs, metrics, error messages, and tests. Meaningful names support diagnostics far better than IDs like `select1`, `queryData`, or `getListNew`.

Do not append parameter counts or Java type names to IDs just to mimic method signatures. MyBatis does not distinguish mapped statements within the same namespace by parameter type lists as Java overloading does.

### Avoid overloading mapper methods for different SQL statements

Confusing example:

```java
UserSummaryRow findById(long id);
UserSummaryRow findById(String externalId);
```

Both share the name `findById`; you cannot define two different XML statements with the same ID in one namespace and expect MyBatis to pick based on `long` versus `String`.

Name them differently according to meaning:

```java
UserSummaryRow findByInternalId(@Param("id") long id);
UserSummaryRow findByExternalId(@Param("externalId") String externalId);
```

SQL variants keyed by `databaseId` are a separate multi-database configuration mechanism, not a way to provide Java parameter-based overloading.

## 4. Choose verbs and cardinality intentionally

A consistent convention can look like:

| Operation kind | Suggested name | Meaning to keep clear |
|---|---|---|
| Read at most one record | `findById`, `findByEmail` | May not be found |
| Read one projection | `findSummaryById` | Does not return full user data |
| Read multiple records | `findSummaries`, `findByTenantId` | Returns a collection |
| Read one page | `findPage`, or name paired with a page object | Has an explicit pagination contract |
| Count | `countMatching`, `countSummaries` | The dataset being counted must be well-defined |
| Insert one record | `insert` or `insertUser` | Does not imply automatic update fallback |
| Modify a group of fields | `updateProfile`, `changeStatus` | States scope of modification clearly |
| Delete by identifier | `deleteById` | Has a specific target condition |
| Soft delete | `markDeletedById`, `deactivateById` | Avoids misleading readers into assuming physical deletion |

The framework assigns no special semantics to `find` versus `get`. If a project uses `selectById` and `selectPage`, use them consistently. The difference between "return null when not found" and "throw an exception when not found" is typically expressed by the service or return type; naming a method `get` alone does not change MyBatis behavior.

Names like `save` are easily ambiguous when it is unclear whether they insert, update, or upsert. If used, define a strict contract and matching SQL. Do not let a short name mask a high-impact write behavior.

## 5. Parameter names: prefer `@Param` at the mapper boundary

```java
import org.apache.ibatis.annotations.Param;

UserSummaryRow findSummaryById(
    @Param("tenantId") long tenantId,
    @Param("id") long id
);
```

XML:

```xml
WHERE u.tenant_id = #{tenantId}
  AND u.id = #{id}
```

The name in `@Param` is the name used by SQL, not the column name. It should follow `camelCase` and express the value's role.

Do not rely on auto-generated names like `param1`, `param2`, or compilation-dependent names like `arg0`. MyBatis has mechanisms to detect actual parameter names when configured with appropriate bytecode metadata, yet explicit `@Param` keeps the contract independent of compiler flags.

Even with a single parameter, `@Param("id")` makes intent clearer. Do not assume an arbitrary expression that works with a single parameter will keep working unchanged once a second parameter is added to the method.

## 6. Criteria objects should have a stable root name

Example search needing conditions and a pagination window:

```java
List<UserSummaryRow> findSummaries(
    @Param("criteria") UserSearchCriteria criteria,
    @Param("page") PageWindow page
);

long countSummaries(
    @Param("criteria") UserSearchCriteria criteria
);
```

Paths in XML:

```xml
#{criteria.tenantId}
#{criteria.statusCode}
#{page.limit}
#{page.offset}
```

A criteria JavaBean might be:

```java
public final class UserSearchCriteria {
    private final long tenantId;
    private final String statusCode;

    public UserSearchCriteria(long tenantId, String statusCode) {
        this.tenantId = tenantId;
        this.statusCode = statusCode;
    }

    public long getTenantId() {
        return tenantId;
    }

    public String getStatusCode() {
        return statusCode;
    }
}
```

And a page window:

```java
public final class PageWindow {
    private final int limit;
    private final long offset;

    public PageWindow(int limit, long offset) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid limit");
        }
        if (offset < 0) {
            throw new IllegalArgumentException("Invalid offset");
        }
        this.limit = limit;
        this.offset = offset;
    }

    public int getLimit() {
        return limit;
    }

    public long getOffset() {
        return offset;
    }
}
```

Once you pick the `criteria` prefix, use it consistently in every statement accepting that object. Do not have one statement write `#{statusCode}` and another write `#{criteria.statusCode}` while both take the same type in confusingly different ways.

The root name is also part of the contract: renaming `@Param("criteria")` to `@Param("filter")` requires updating the corresponding SQL expressions, `test` attributes, and fragments.

## 7. Names in `#{...}` and `test` must stay consistent

```xml
<if test="criteria.statusCode != null">
    AND u.status_code = #{criteria.statusCode}
</if>
```

OGNL conditions and parameter placeholders point to the same parameter structure. A mismatch on one side can prevent a SQL branch from activating as intended or cause parameter binding to fail.

Inconsistent example:

```xml
<if test="criteria.status != null">
    AND u.status_code = #{criteria.statusCode}
</if>
```

If the object only has property `statusCode`, `status` does not become an alias for it merely because the database column is `status_code`.

Property names must match the Java API readable by MyBatis, not the database's `snake_case` naming. The `mapUnderscoreToCamelCase` setting serves result mapping and does not automatically rewrite parameter expressions into valid property names.

## 8. Collections and `<foreach>` variables have distinct names

```java
List<UserSummaryRow> findByIds(
    @Param("tenantId") long tenantId,
    @Param("ids") List<Long> ids
);
```

```xml
AND u.id IN
<foreach collection="ids"
         item="id"
         index="itemIndex"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

Here:

- `ids` is the collection parameter name.
- `id` is the loop element variable.
- `itemIndex` is the index variable; declare or use it only when needed.

With a list of objects:

```xml
<foreach collection="users" item="user" separator=",">
    (#{user.tenantId}, #{user.displayName}, #{user.email})
</foreach>
```

Avoid reusing the same name for the root object and nested loop variables. Names like `item`, `item2`, or `data` should only be used when the meaning is truly obvious; `user`, `role`, or `orderLine` make queries much easier to read.

If an empty list has no valid meaning, the service or mapper adapter must reject it or return an empty result per contract. Never silently drop the `IN` clause and turn a targeted operation into a full-table query or update.

Do not depend on internal additional-parameter names generated by MyBatis during loop processing. Those are not API names for the application to construct or rely on.

## 9. Name `resultMap` after the result type

Meaningful names:

```text
userSummaryMap
userDetailMap
userWithRolesMap
orderHeaderMap
orderWithLinesMap
```

The name should answer "what type of object and level of detail does this map construct?" Avoid names like `map1`, `defaultMap2`, or `newResultMap`.

The `Map` suffix is just a naming convention for mapping configuration. A `resultMap` named `userSummaryMap` can perfectly well construct a `UserSummaryRow`; it does not mean the Java result is `java.util.Map`.

Example:

```xml
<resultMap id="userSummaryMap"
           type="com.example.user.persistence.UserSummaryRow"
           autoMapping="false">
    <id column="user_id" property="id"/>
    <result column="user_display_name" property="displayName"/>
    <result column="user_email" property="email"/>
    <result column="user_status_code" property="statusCode"/>
</resultMap>
```

The `UserSummaryRow` type in this example needs matching properties with getters/setters or an appropriately configured mapping mechanism. `autoMapping="false"` expresses the choice to use explicit mapping for this map; it is not mandatory for every project.

## 10. Column aliases and Java properties belong to two different namespaces

```sql
SELECT u.id AS user_id,
       u.display_name AS user_display_name,
       u.email AS user_email,
       u.status_code AS user_status_code
FROM app_user u
```

Mapping:

```xml
<result column="user_display_name" property="displayName"/>
```

- `column` points to the column label returned by the query.
- `property` points to the Java property on the result object.

Do not write `column="u.display_name"` merely because the SQL aliases the table as `u`. If the query returns the label `user_display_name`, the mapping must use that label.

In joins, clear aliases are especially important. Two tables both having `id`, `name`, or `status` will create ambiguity if you use `SELECT *` or duplicate labels.

Check how the driver and database handle label casing, especially when using quoted identifiers. Even a consistent convention must be verified against the target DBMS.

## 11. `columnPrefix` helps reuse relationship mappings

Suppose a role has a basic mapping:

```xml
<resultMap id="roleMap"
           type="com.example.user.persistence.RoleRow">
    <id column="id" property="id"/>
    <result column="name" property="name"/>
</resultMap>
```

A user result with a primary role:

```xml
<resultMap id="userWithPrimaryRoleMap"
           type="com.example.user.persistence.UserWithRoleRow">
    <id column="user_id" property="id"/>
    <result column="user_display_name" property="displayName"/>
    <association property="primaryRole"
                 resultMap="roleMap"
                 columnPrefix="role_"/>
</resultMap>
```

The SQL must supply matching labels:

```sql
SELECT u.id AS user_id,
       u.display_name AS user_display_name,
       r.id AS role_id,
       r.name AS role_name
FROM app_user u
LEFT JOIN app_role r ON r.id = u.primary_role_id
```

The child mapping uses `id` and `name`; `columnPrefix="role_"` makes it look up `role_id` and `role_name`. Do not simultaneously change the child mapping to `role_id` while keeping the `role_` prefix, as the looked-up column names will no longer match what you expect.

If a map includes complex associations or collections, its name should reflect that level of detail rather than reusing `userSummaryMap` for a completely different object graph.

## 12. An end-to-end consistent XML example

For `findSummaryById`, `findSummaries`, and `countSummaries`, you can organize them as:

```xml
<mapper namespace="com.example.user.persistence.UserMapper">

    <resultMap id="userSummaryMap"
               type="com.example.user.persistence.UserSummaryRow"
               autoMapping="false">
        <id column="user_id" property="id"/>
        <result column="user_display_name" property="displayName"/>
        <result column="user_email" property="email"/>
        <result column="user_status_code" property="statusCode"/>
    </resultMap>

    <sql id="userSummaryColumns">
        u.id AS user_id,
        u.display_name AS user_display_name,
        u.email AS user_email,
        u.status_code AS user_status_code
    </sql>

    <sql id="userSearchPredicate">
        WHERE u.tenant_id = #{criteria.tenantId}
        <if test="criteria.statusCode != null">
            AND u.status_code = #{criteria.statusCode}
        </if>
    </sql>

    <select id="findSummaryById" resultMap="userSummaryMap">
        SELECT <include refid="userSummaryColumns"/>
        FROM app_user u
        WHERE u.tenant_id = #{tenantId}
          AND u.id = #{id}
    </select>

    <select id="findSummaries" resultMap="userSummaryMap">
        SELECT <include refid="userSummaryColumns"/>
        FROM app_user u
        <include refid="userSearchPredicate"/>
        ORDER BY u.id ASC
        LIMIT #{page.limit} OFFSET #{page.offset}
    </select>

    <select id="countSummaries" resultType="long">
        SELECT COUNT(*)
        FROM app_user u
        <include refid="userSearchPredicate"/>
    </select>

</mapper>
```

The pagination example uses a dialect supporting `LIMIT ... OFFSET ...`; swap the syntax for other databases. Naming conventions do not automatically make SQL dialect-independent.

The names have clear relationships:

- `findSummaries` and `countSummaries` both accept `criteria`.
- `userSearchPredicate` relies on that root name and the same table alias `u`.
- `userSummaryColumns` supplies the exact labels required by `userSummaryMap`.
- `findSummaryById` does not use the search predicate fragment because it has a different parameter contract.

A SQL fragment is SQL text reuse. It does not have an independent parameter list or rewrite aliases for its caller. Fragment names should imply a clear scope, and their assumptions must remain visible.

## 13. `keyProperty` must also follow the parameter's root name

Suppose we insert a user using an object with a mutable `id` property:

```java
int insert(@Param("user") UserInsertRow user);
```

XML:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="user.id"
        keyColumn="id">
    INSERT INTO app_user (
        tenant_id,
        display_name,
        email,
        status_code
    )
    VALUES (
        #{user.tenantId},
        #{user.displayName},
        #{user.email},
        #{user.statusCode}
    )
</insert>
```

Because the object is named `user`, both the placeholders and the path receiving the generated key follow that root:

```text
#{user.email}
keyProperty="user.id"
```

`keyColumn="id"` is the database key column name; `keyProperty="user.id"` is the Java property path receiving the result. The two concepts are not interchangeable. Key retrieval also depends on the database, driver, and insert statement being used.

The `int` return value of a mapper insert indicates the affected row count under the update mechanism, not the new ID. The ID is populated into the object according to generated-key configuration and actual runtime support.

If changing a signature from an unwrapped object to `@Param("user")`, remember to update `keyProperty` alongside parameter expressions. Changing only the interface while leaving old XML behind can cause property reads or writes to hit the wrong path.

## 14. Local references and fully qualified references

Within the same namespace:

```xml
<select id="findSummaryById" resultMap="userSummaryMap">
    ...
</select>
```

When intentionally reusing a map from another namespace, a fully qualified reference avoids ambiguity:

```xml
resultMap="com.example.user.persistence.UserMapper.userSummaryMap"
```

Similarly, `<include refid="...">` references must point to the right fragment and namespace. Never use an XML file path as `refid`.

Do not turn every result map into a cross-feature shared resource just to save a few lines of XML. A change to a shared map can impact many queries; its name and ownership scope must reflect genuinely needed reuse.

When using annotation-based mappers, names declared via `@Results(id = "...")` and referenced via `@ResultMap` must also follow consistent conventions. Avoid defining duplicate mapping configurations via both XML and annotations in the same scope without an explicit design.

## 15. Never use a parameter name to legitimize `${...}`

A safe-looking name like `sortColumn` does not make its value safe SQL:

```xml
ORDER BY ${sortColumn}
```

`${...}` performs direct text interpolation; `#{...}` parameterizes values. A parameter name only looks up data; it does not validate authorization to use a table name, column name, or SQL expression.

If an API offers sort choices, map an allowlist of permitted values to fixed SQL snippets, for example using `<choose>` or selecting appropriate statements. Do not use request input as arbitrary statement names or SQL fragments just because the strings conform to `camelCase`.

Naming conventions are tools for organization and contract checking; they do not replace validation or authorization.

## 16. Testing the Java-to-XML link

Valuable tests include:

1. Loading the real configuration and mapper XML to catch duplicate IDs or invalid references.
2. Calling each mapper method with valid parameter sets.
3. Toggling dynamic SQL branches on and off to catch properties referenced in only one branch.
4. Verifying mappings for aliased columns, especially fields prone to staying `null` when names mismatch.
5. Testing empty, single-element, and multi-element collections per contract.
6. Verifying generated keys are actually populated into the expected property.

Successful application startup does not prove every parameter path is valid. An expression is evaluated only when its corresponding SQL branch is executed.

You can verify statement registration directly through configuration:

```java
String statementId =
    "com.example.user.persistence.UserMapper.findSummaryById";

assertTrue(configuration.hasStatement(statementId));
```

This check confirms the identifier is registered. It does not confirm valid SQL on the database, correct parameter binding, or complete result-map population; those require real integration calls.

## 17. Diagnosing errors by name category

| Symptom | Name category to inspect |
|---|---|
| Bound statement not found | Namespace, statement ID, method name, and loaded resources |
| Parameter not found error | `@Param`, root name, and property path in XML |
| `<if>` branch fails or misbehaves | `test` expression and properties on criteria |
| Result map not found | `resultMap` ID and referenced namespace |
| SQL fragment not found | `refid`, namespace, and resource containing the fragment |
| A result field is always `null` | Column label, alias, property, and mapping configuration |
| Generated key not populated properly | `keyProperty`, parameter prefix, setter, and driver support |
| Join maps wrong objects | Duplicate aliases, `<id>`, `columnPrefix`, and result map scope |

Do not debug by randomly changing `id`, `param1`, and `value` until it runs. First determine the exact object or parameter map the mapper receives, then check each path against the declared contract.

## 18. Safe renaming

When renaming an identifier, check all dependent points:

| Renamed item | Places to review |
|---|---|
| Mapper interface or package | Namespace, scan config, fully qualified references, string statement IDs |
| Mapper method | Statement ID, Java call sites, string-based `SqlSession` calls |
| `@Param` name | `#{...}`, `${...}` if any, `test`, `collection`, `keyProperty`, fragments |
| Criteria property | Every property access path in dynamic SQL |
| Column alias | Result maps and prefixed mappings |
| Result map ID | `resultMap`, `extends`, association, collection, and referencing annotations |
| SQL fragment ID | All `<include refid="...">` references |

Names may also appear in observability or test configurations. When renaming statement IDs, check monitoring tags and error-classification rules if the application relies on them.

Do not append `V2`, `New`, or `Final` suffixes to avoid figuring out where old names are referenced. If two contracts truly must coexist, name them after their behavioral differences; if simply refactoring, update references and remove obsolete configuration.

## 19. A short team convention starter set

You can start with these rules:

- Namespace equals the mapper interface's fully qualified name.
- Each method maps to one statement ID of the same name; do not overload methods to pick different SQL.
- Operation names use `camelCase`, clear verbs, and reflect result or update scope.
- Mapper parameters have explicit `@Param`; search objects use root `criteria` and pagination uses root `page` where appropriate.
- Java properties use `camelCase`; SQL columns and aliases follow the project's database conventions.
- Result maps are named after their result types, such as `userSummaryMap` or `userWithRolesMap`.
- Joins use unambiguous column labels and consistent prefixes.
- Fragments are named after their content while keeping alias and parameter assumptions visible.
- Generated keys use property paths matching parameter wrapping.
- Every rename is tested against real mapper invocations, including affected dynamic SQL branches.

When names reflect a single contract from Java to XML, MyBatis retains the benefit of explicit SQL while drastically reducing wiring bugs that are hard to spot when reading individual files in isolation.