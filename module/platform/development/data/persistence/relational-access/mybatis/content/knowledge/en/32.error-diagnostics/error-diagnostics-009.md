# SQL Errors After Merging Dynamic Branches or Include Fragments

A mapper XML file can be valid and the application can start cleanly, yet SQL fails only when a specific combination of inputs triggers `<if>`, `<choose>`, `<foreach>`, or `<include>` fragments. The database receives the final SQL string, not the XML structure the developer reads.

In the **Error Diagnostics** chapter of the **MYBATIS** module, this lesson focuses on finding errors in assembled SQL: dangling conjunctions, extra commas, empty lists, missing spaces, mismatched aliases, and improper placeholders. The goal is to keep Java-authored SQL structurally valid across every supported branch while ensuring parameters and results remain consistently mapped.

## 1. Distinguishing three failure points

| Stage | Primary work | Example errors |
| --- | --- | --- |
| Loading mapper | Parse XML, resolve fragments, build statements | Invalid XML, `refid` not found |
| Generating SQL per input | Evaluate expressions, pick branches, iterate collections | Wrong property, expression error, incompatible collection |
| JDBC and database | Bind parameters and execute final SQL | `WHERE AND`, empty `IN` list, wrong alias, dialect mismatch |

`<include>` is resolved by MyBatis when building the mapper. Dynamic tags inside the included content continue participating in SQL generation from runtime parameters. Thus, a fragment can resolve completely fine yet still generate invalid SQL in a specific branch.

If the error says an SQL fragment was not found or `refid` could not be resolved, prioritize fixing configuration and namespaces. If JDBC reports a syntax error near `AND`, `FROM`, commas, or parentheses, prioritize inspecting the final SQL and the input branch that produced it.

## 2. Start from the actual SQL, not just XML

A mapper that looks reasonable at a glance:

```xml
SELECT id, name
FROM app_user
WHERE
<if test="name != null">
  name = #{name}
</if>
<if test="status != null">
  AND status = #{status}
</if>
```

If `name == null` and `status != null`, SQL can become:

```sql
SELECT id, name
FROM app_user
WHERE AND status = ?
```

If both are null:

```sql
SELECT id, name
FROM app_user
WHERE
```

One valid branch does not prove the whole statement is valid. Record:

- Full statement id and involved mapper.
- SQL after dynamic branches have been merged.
- Triggered branches: conditions present/absent, collections null/empty/populated.
- Parameter mapping order, JDBC type, or Java type if binding is involved.
- Actual database engine and dialect.

Sensitive values do not need to appear verbatim in logs. For SQL structure errors, the query shape and branch states are usually enough.

## 3. Using where or trim to manage condition join points

### 3.1. where handles condition prefixes

```xml
<select id="search" resultType="com.example.user.User">
  SELECT id, name
  FROM app_user
  <where>
    <if test="name != null">
      AND name = #{name}
    </if>
    <if test="status != null">
      AND status = #{status}
    </if>
  </where>
</select>
```

`<where>` inserts the `WHERE` keyword only when content is non-empty and strips leading `AND` or `OR` according to its rules. Branches can all start with `AND`, avoiding having to guess which branch comes first.

That does not verify correctness inside each branch. For example, `AND status =` stays broken; unbalanced parentheses stay broken; a nonexistent alias stays broken.

When no filters are present, the SQL has no `WHERE` clause. That is intentional only when business rules allow fetching all data. If a filter or tenant id is mandatory, enforce the input contract and keep required predicates explicit.

### 3.2. trim when custom control is needed

Common equivalent structure:

```xml
<trim prefix="WHERE" prefixOverrides="AND |OR ">
  <if test="name != null">
    AND name = #{name}
  </if>
  <if test="status != null">
    AND status = #{status}
  </if>
</trim>
```

Spaces inside `prefixOverrides` tokens matter. Keep conventions simple and consistent; do not treat this attribute as an SQL parser capable of fixing arbitrary text combinations.

### 3.3. Parentheses govern both syntax and semantics

Syntactically valid SQL with wrong business semantics is also a branch-merging bug:

```sql
WHERE tenant_id = ? AND status = ? OR email = ?
```

Due to operator precedence, `OR email = ?` can escape the tenant condition. If business rules require scoping both cases to the tenant, group them:

```sql
WHERE tenant_id = ? AND (status = ? OR email = ?)
```

Parentheses should be emitted as a single logical unit. Avoid opening a parenthesis in one `<if>` and closing it in a different `<if>` with a separate condition.

## 4. Commas in UPDATE and INSERT

### 4.1. Dynamic SET uses set

Example prone to trailing commas:

```xml
UPDATE app_user
SET
<if test="name != null">name = #{name},</if>
<if test="status != null">status = #{status},</if>
WHERE id = #{id}
```

Fixed structure:

```xml
<update id="updateUser">
  UPDATE app_user
  <set>
    <if test="name != null">name = #{name},</if>
    <if test="status != null">status = #{status},</if>
  </set>
  WHERE id = #{id}
</update>
```

`<set>` adds `SET` when content exists and removes appropriate trailing commas. Still, if both `name` and `status` are null, no assignments are generated. The statement remains an invalid `UPDATE`.

Choose an explicit contract, such as having the service reject requests with no fields to update. Do not add `id = id` just to mask empty updates unless the business semantics of that no-op write are defined.

`WHERE id = #{id}` in the example is a mandatory predicate, not placed inside an optional branch that could vanish. Fixing commas is not enough if dynamic branches can also drop the `UPDATE`'s scoping predicate.

### 4.2. Column lists and value lists must stay aligned

```xml
<insert id="insertUser">
  INSERT INTO app_user
  <trim prefix="(" suffix=")" suffixOverrides=",">
    id,
    <if test="name != null">name,</if>
    <if test="status != null">status,</if>
  </trim>
  VALUES
  <trim prefix="(" suffix=")" suffixOverrides=",">
    #{id},
    <if test="name != null">#{name},</if>
    <if test="status != null">#{status},</if>
  </trim>
</insert>
```

Both sides use the same order and the same conditions. If one side checks `name != null` while the other checks `name != ''`, column counts and value counts can diverge on empty strings.

Do not check only counts; check positions too. Two lists with matching counts yet different orderings can write into the wrong columns or trigger type-conversion failures.

The example assumes `id` is always supplied. If the database generates `id`, design the `INSERT` and generated-key retrieval appropriately instead of copying this template blindly.

## 5. foreach and empty collections

Error-prone example:

```xml
AND id IN
<foreach collection="ids" item="id" open="(" separator="," close=")">
  #{id}
</foreach>
```

When the collection is empty, zero elements are generated. The `AND id IN` outside remains, creating invalid SQL. Do not assume `open` and `close` turn an empty collection into a valid SQL expression.

Before editing XML, decide what empty input means:

| Business meaning | Possible handling |
| --- | --- |
| No id filter provided | Omit the entire `IN` predicate |
| Requested lookup within an empty set | Emit an always-false predicate or return an empty list in the service |
| Invalid input | Reject in the input validation layer |

If "empty means no results", a clear pattern is:

```xml
<choose>
  <when test="ids != null and ids.size() > 0">
    AND id IN
    <foreach collection="ids" item="id"
             open="(" separator="," close=")">
      #{id}
    </foreach>
  </when>
  <otherwise>
    AND 1 = 0
  </otherwise>
</choose>
```

This example intentionally treats both null and empty as zero results. If null means "do not filter", separate that case rather than using this template verbatim.

`nullable` on `<foreach>` in versions that support it controls handling of null collections. It does not decide the business meaning of an empty collection and does not clean up surrounding SQL like `id IN` outside the loop.

For large lists, parameter count limits and database limits must also be considered. Chunking to respect limits also requires grouping `OR`s with proper parentheses; that goes beyond `foreach` syntax alone.

## 6. include: each fragment needs a clear responsibility

### 6.1. Comma errors at fragment boundaries

Fragment:

```xml
<sql id="userColumns">
  u.id, u.name,
</sql>
```

Usage:

```xml
SELECT <include refid="userColumns"/>
FROM app_user u
```

Result has a comma before `FROM`:

```sql
SELECT u.id, u.name, FROM app_user u
```

Pick one convention: either the fragment yields a complete column list without a trailing comma, or callers take responsibility for joining items with an appropriate trim structure. Do not leave each call site guessing whether a fragment carries a trailing comma.

A simple, reusable fragment:

```xml
<sql id="userColumns">
  u.id, u.name, u.status
</sql>
```

### 6.2. Mismatched aliases

```xml
<sql id="userColumns">
  u.id, u.name
</sql>
```

```xml
SELECT <include refid="userColumns"/>
FROM app_user usr
```

The fragment uses alias `u`, while the `FROM` clause declares `usr`. The include resolves and the SQL looks nearly right, yet the database cannot resolve the alias.

You can standardize on a consistent alias or pass a configuration property to the include:

```xml
<sql id="columnsWithAlias">
  ${alias}.id, ${alias}.name
</sql>

<select id="findAll" resultMap="userResult">
  SELECT
  <include refid="columnsWithAlias">
    <property name="alias" value="u"/>
  </include>
  FROM app_user u
</select>
```

Here `alias` is a fixed configuration value provided by the mapper author during include resolution. Never pass external request data into such text substitution positions.

### 6.3. Condition fragments should not embed WHERE arbitrarily

A fragment carrying `WHERE` placed inside `<where>` can emit two keywords. A fragment carrying `AND` placed straight after `FROM` can omit `WHERE`.

An easy-to-maintain convention:

- Column fragments contain only column expressions.
- Condition fragments contain conditions with `AND`/`OR` following an agreed contract.
- Statements own `SELECT`, `FROM`, `<where>`, `<set>`, and main join points.

Not every project must use the exact same convention, yet every fragment needs an explicit contract. Sharing fragments does not remove the responsibility to verify assembled SQL at every call site.

### 6.4. Namespace of refid

Within the same namespace, you can use a short name:

```xml
<include refid="userColumns"/>
```

When referencing a fragment in another namespace, use the corresponding fully qualified name. If a fragment fails to resolve, fix the `refid` and mapper resource error first; that differs from a fragment merging cleanly yet producing wrong commas in SQL.

## 7. Whitespace, comments, and XML syntax

### 7.1. Do not rely on string concatenation to fix keywords

When fragments merge, keep keyword and expression boundaries clear. Be especially careful with annotation SQL or provider-built strings, where `"FROM app_user" + "WHERE ..."` becomes `FROM app_userWHERE ...` if a space is missing.

MyBatis concatenates SQL content, yet it is not a grammar-repair engine. Inspect the final SQL rather than assuming line breaks in source code imply spaces.

### 7.2. Comments can swallow subsequent SQL

`--` comments run to the end of the line. When configuration or other tools alter whitespace, the SQL can be affected differently from its original formatting. Do not rely on end-of-line comments to separate dynamic fragments; remove unnecessary comments while reproducing and comparing the actual SQL sent.

### 7.3. Less-than operator in XML

XML requires escaping `<` in regular text content:

```xml
<if test="maxId != null">
  AND id &lt; #{maxId}
</if>
```

You can use CDATA for blocks of SQL text when needed, yet placing `<if>` or `<foreach>` inside CDATA turns them into plain text rather than dynamic tags processed as intended.

Distinguish unparseable XML errors from invalid generated SQL. They occur at different stages and require different evidence.

## 8. Placeholders and text substitution are not interchangeable

`#{...}` creates parameter mappings and JDBC placeholders suited for values:

```xml
AND status = #{status}
```

`${...}` interpolates text straight into SQL. Used with arbitrary request input, it can both break syntax and introduce SQL injection.

Common mistakes:

```xml
ORDER BY #{sortColumn}
```

A placeholder is a value, not a way to select an arbitrary column identifier. Depending on the database, this may be rejected or fail to sort by the intended column.

An allowed way to pick a column:

```xml
ORDER BY
<choose>
  <when test="sort == 'NAME'">name</when>
  <when test="sort == 'STATUS'">status</when>
  <otherwise>id</otherwise>
</choose>
```

The columns in the example are fixed mapper text. Sort direction should similarly be selected from fixed branches or mapped enums rather than concatenating strings from requests.

Do not place `#{...}` inside quotes as part of a literal:

```xml
<!-- Do not build search patterns this way. -->
AND name LIKE '%#{keyword}%'
```

Prepare the pattern value in Java and bind it whole:

```java
String pattern = "%" + keyword + "%";
```

```xml
AND name LIKE #{pattern}
```

Pattern construction also needs to account for wildcards and escaping if `%` or `_` must be matched literally. That is separate from ensuring the placeholder sits in the right position.

## 9. Inspecting BoundSql to verify assembled structure

`MappedStatement.getBoundSql(parameterObject)` lets you observe generated SQL and parameter mappings without executing the query. The example below assumes the mapper declares `@Param("filter")`, and the XML references inputs only through `filter`:

```java
UserSearch filter = new UserSearch();
filter.setStatus("ACTIVE");
filter.setIds(List.of(10L, 20L));

Map<String, Object> parameters = new HashMap<>();
parameters.put("filter", filter);

MappedStatement statement = sqlSessionFactory.getConfiguration()
    .getMappedStatement("com.example.user.UserMapper.search");

BoundSql boundSql = statement.getBoundSql(parameters);
System.out.println(boundSql.getSql());

for (ParameterMapping mapping : boundSql.getParameterMappings()) {
    System.out.printf("property=%s, javaType=%s, jdbcType=%s%n",
        mapping.getProperty(),
        mapping.getJavaType(),
        mapping.getJdbcType());
}
```

The types from `org.apache.ibatis.mapping` are `MappedStatement`, `BoundSql`, and `ParameterMapping`; the example also uses `java.util.List`, `Map`, and `HashMap`. `UserSearch` is described in the next example.

You must pass the right parameter shape. For a mapper with `@Param`, passing an arbitrary bean and concluding SQL is broken is wrong; the input structure must match the names the mapper expects.

Parameters generated by `foreach` or `bind` may live in `BoundSql`'s additional parameters, using internal names that do not match input field names directly. When building value-diagnostic tools, account for that mechanism instead of reading properties solely off the root object. Do not rewrite internal parameter names just to "prettify" logs.

`BoundSql` helps inspect dynamic SQL and mapping order. It does not prove SQL matches the dialect, confirm schema existence, or execute the TypeHandler/JDBC steps that occur during binding and result reading.

## 10. Combined example with explicit null and empty contracts

Assumptions:

- `UserSearch` is a JavaBean with `String status`, `List<Long> ids`, and corresponding getters/setters.
- `UserRow` has `Long id`, `String displayName`, `String status`, with compatible instantiation/write paths.
- `filter` must be non-null, validated before calling the mapper.
- `ids == null` means do not filter by id; an empty list means zero results.

Interface:

```java
package com.example.user;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    List<UserRow> search(@Param("filter") UserSearch filter);
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.user.UserMapper">

  <resultMap id="userResult" type="com.example.user.UserRow">
    <id property="id" column="id"/>
    <result property="displayName" column="display_name"/>
    <result property="status" column="status"/>
  </resultMap>

  <sql id="userColumns">
    u.id, u.display_name, u.status
  </sql>

  <select id="search" resultMap="userResult">
    SELECT <include refid="userColumns"/>
    FROM app_user u
    <where>
      <if test="filter.status != null">
        AND u.status = #{filter.status}
      </if>

      <if test="filter.ids != null">
        <choose>
          <when test="filter.ids.size() > 0">
            AND u.id IN
            <foreach collection="filter.ids" item="id"
                     open="(" separator="," close=")">
              #{id}
            </foreach>
          </when>
          <otherwise>
            AND 1 = 0
          </otherwise>
        </choose>
      </if>
    </where>
    ORDER BY u.id
  </select>

</mapper>
```

With `status = "ACTIVE"`, `ids = [10, 20]`, the SQL shape is:

```sql
SELECT u.id, u.display_name, u.status
FROM app_user u
WHERE u.status = ? AND u.id IN (?, ?)
ORDER BY u.id
```

With `status = null`, `ids = []`:

```sql
SELECT u.id, u.display_name, u.status
FROM app_user u
WHERE 1 = 0
ORDER BY u.id
```

With neither filter set under the contract above, SQL retrieves all users ordered by id. Keep that capability only if business rules allow it; pagination and data scoping should be designed additionally for real queries.

## 11. Testing against a branch matrix

You do not need to test every data value to catch structural bugs, yet you must cover every state that changes SQL shape.

| Case | What to confirm |
| --- | --- |
| No optional conditions | No empty `WHERE`; data scope matches contract |
| First condition only | No leftover connecting operators |
| Later condition only | Does not produce `WHERE AND` |
| Multiple conditions | Proper connectors and parentheses |
| Null collection | Behavior matches chosen contract |
| Empty collection | No `IN` missing operands or accidentally widened query |
| Single/multi-element collection | Parentheses, commas, and placeholder counts match |
| UPDATE with no fields | Rejected or handled per explicit contract |
| INSERT with optional columns | Columns and values match in count and order |
| Every include usage | Aliases, commas, and SQL boundaries are valid |

Checking `BoundSql` is useful for structure and parameter mappings. Integration tests against a matching database or dialect must verify syntax, schema, and results. Avoid asserting SQL strings purely by full-whitespace equality, since formatting differences may not affect behavior.

For read queries, prepare data to catch wrong `AND`/`OR` logic, not just exceptions. For `UPDATE`/`DELETE`, verify exact affected row counts and scope inside controlled test transactions.

## 12. Workflow for investigating a new error

1. Read the JDBC cause to find the position or token rejected by the database.
2. Identify the statement id and final SQL for the exact failing run.
3. Record branch states, collection lengths, and involved fragment names.
4. Separate include-loading errors, input-evaluation errors, and SQL-execution errors.
5. Inspect join points: `WHERE`, `AND`/`OR`, commas, parentheses, aliases, and placeholders.
6. Fix the empty-branch or fragment contract rather than inserting characters to patch a single input.
7. Re-verify neighboring branches and run the query on an appropriate database.

Do not swap `#{}` for `${}` to silence a bind error, do not add `WHERE 1 = 1` and drop mandatory predicates, and do not delete a failing filter without checking data scope. Every edit must preserve both syntax and query semantics.

Dynamic SQL bugs are solved sustainably when mappers have explicit contracts for every branch and every fragment. Final SQL, parameter structure, and result data are the three pieces of evidence that must align to confirm a fix is right.