# SqlSource, BoundSql, and SQL After Dynamic Processing

## Lesson Objectives

In MyBatis, the SQL declared in a Mapper is not necessarily the exact SQL that will be sent to JDBC. `<if>` and `<choose>` branches, `<foreach>` loops, expressions, and placeholders must be processed to produce a concrete statement for the current call's parameter set.

This lesson belongs to the **Architecture** chapter of the **MYBATIS** module and focuses on the two components that connect developer-authored SQL with parameter binding and execution: `SqlSource` and `BoundSql`. Understanding them helps you read dynamic SQL, inspect parameter mappings, diagnose Mapper errors, and prepare for `TypeHandler`, caching, batching, transactions, and query optimization.

After this lesson, you can:

- Distinguish declared SQL, SQL-generation source, and SQL processed for a single call.
- Explain the relationship among `MappedStatement`, `SqlSource`, `BoundSql`, and JDBC.
- Read SQL containing `?` markers alongside the `ParameterMapping` list accurately.
- Explain why parameters inside `foreach` may live in additional parameters.
- Predict the output SQL of dynamic branches, including empty lists.
- Inspect SQL via `MappedStatement.getBoundSql(...)` without confusing building SQL with executing SQL.

## 1. Three Forms of SQL to Distinguish

Consider a Mapper XML snippet:

```xml
<select id="findByStatus" resultType="example.CustomerSummary">
    SELECT id, email, status
    FROM customers
    <where>
        <if test="status != null and status != ''">
            status = #{status}
        </if>
    </where>
</select>
```

This snippet carries three layers of meaning:

| Form | Example | What Is It For? |
|---|---|---|
| Declared SQL | XML with `where`, `if`, `#{status}` | Describes how to construct the query |
| Single-call SQL | `SELECT ... FROM customers WHERE status = ?` | Statement text after dynamic processing and placeholder handling |
| SQL with bind data | SQL with `?`, `status` mapping, value `ACTIVE`, handling type | Supplies complete info to prepare and bind JDBC parameters |

With `status = null`, the `if` branch is skipped and `where` does not emit the `WHERE` keyword. With `status = "ACTIVE"`, the branch is included in SQL and MyBatis creates one JDBC parameter position.

You should not call a string like the following the exact representation JDBC always sends:

```sql
SELECT id, email, status FROM customers WHERE status = 'ACTIVE'
```

That may be how a logging tool illustrates values. When using `PreparedStatement`, SQL and bound values are two separate parts in the JDBC API. The driver can implement server communication according to its own protocol; MyBatis does not need to build a single SQL string by quoting and embedding all values.

## 2. Position of SqlSource and BoundSql in the Architecture

### 2.1. MappedStatement Describes a Registered Statement

A statement like `example.CustomerMapper.findByStatus` is stored by MyBatis as a `MappedStatement`. This object holds settings needed for the operation, such as statement identifier, command type, result configuration, execution settings, and `SqlSource`.

`MappedStatement` is associated with the registered statement, whereas `BoundSql` represents the SQL and parameter information of one specific statement-building pass.

```mermaid
flowchart TD
    A[Mapper XML or annotation] --> B[LanguageDriver and configuration process]
    B --> C[MappedStatement]
    C --> D[SqlSource]
    P[Call parameter object] --> E[getBoundSql]
    D --> E
    E --> F[BoundSql]
    F --> G[StatementHandler and ParameterHandler]
    G --> H[JDBC statement and bound values]
    H --> I[Database Management System]
```

The diagram illustrates the main relationships when a statement travels down to JDBC. In practice, the executor and cache also participate; a query served from cache may not need to execute a statement at the database.

### 2.2. SqlSource Answers the Question: Given This Parameter, Which SQL Is Needed?

The core interface of `SqlSource` is very small:

```java
public interface SqlSource {
    BoundSql getBoundSql(Object parameterObject);
}
```

`parameterObject` is the parameter form MyBatis uses internally. It can be a JavaBean, single object, `Map`, or a parameter structure built by MyBatis from the Mapper call.

If a Mapper has multiple parameters named with `@Param`, the internal object typically contains those names. It is not necessarily one of the exact objects passed by the caller.

A practical way to read this:

> `SqlSource` knows how to produce SQL; `BoundSql` holds the produced SQL along with information required for parameter binding.

`SqlSource` does not execute queries, iterate over `ResultSet`, or decide commits. Those tasks belong to other stages.

## 3. Common Forms of SqlSource

The class names below help in reading MyBatis's architecture. They are implementation details to understand by role; business code should not hard-depend on specific concrete class names.

| Component | Typical Role |
|---|---|
| `RawSqlSource` | Prepares SQL and placeholder mappings early for scripts without dynamic parts needing per-call evaluation |
| `DynamicSqlSource` | Evaluates dynamic SQL structures based on the call's parameters to produce `BoundSql` |
| `StaticSqlSource` | Holds processed SQL alongside the parameter mapping list, used to produce `BoundSql` |
| `ProviderSqlSource` | Invokes a SQL provider mechanism to obtain SQL content per provider configuration |

### 3.1. Having `#{...}` Does Not Mean SQL Is Dynamic

```xml
<select id="findById" resultType="example.CustomerSummary">
    SELECT id, email, status
    FROM customers
    WHERE id = #{id}
</select>
```

The value of `id` changes, yet the shape of the SQL statement stays fixed:

```sql
SELECT id, email, status FROM customers WHERE id = ?
```

With the default XML scripting mechanism, such a static script can be handled by `RawSqlSource`, preparing the replacement of `#{id}` with a parameter marker and building the mapping right during the configuration phase. At runtime, the value of `id` is still pulled from the current call's parameter.

The word "static" describes the SQL structure and pre-processing capability; it does not mean bound data is fixed at startup.

### 3.2. Dynamic SQL Changes with Call Context

```xml
<select id="search" resultType="example.CustomerSummary">
    SELECT id, email, status
    FROM customers
    <where>
        <if test="status != null">
            status = #{status}
        </if>
    </where>
</select>
```

In this script, MyBatis must inspect the `status` value to decide whether to include the condition in SQL. `DynamicSqlSource` traverses the tree of SQL nodes against the call context, producing the corresponding SQL and parameter metadata.

Tags such as `if`, `choose`, `foreach`, `trim`, `where`, `set`, or text substitution with `${...}` can require a script to be processed dynamically. Exact `SqlSource` selection also depends on the language driver and configuration in use.

### 3.3. `<sql>` and `<include>` Are Not Inherently Dynamic Conditions

Extracting a SQL snippet into `<sql>` and referencing it via `<include>` mainly helps reuse Mapper content. Doing so by itself does not prove the SQL changes with runtime parameters. You must inspect whether the resolved declaration content contains dynamic logic.

Similarly, when SQL comes from an annotation, do not conclude it is always static SQL. Annotations can use scripts or providers to generate SQL.

## 4. What Does BoundSql Contain?

Important methods on `BoundSql` include:

```java
String getSql();
List<ParameterMapping> getParameterMappings();
Object getParameterObject();
boolean hasAdditionalParameter(String name);
Object getAdditionalParameter(String name);
```

### 4.1. Processed SQL

`getSql()` returns the SQL text after dynamic structures are processed for the call, usually containing `?` markers at `PreparedStatement` value placeholders `#{...}`.

Example:

```sql
SELECT id, email, status
FROM customers
WHERE tenant_id = ? AND status = ?
ORDER BY id ASC
```

This SQL no longer contains `<if>` or `<foreach>` tags, yet still does not embed `tenant_id` and `status` values directly.

### 4.2. ParameterMapping List

Each `ParameterMapping` describes how to retrieve and handle one parameter, for example:

- Property name or path.
- Java type and JDBC type from configuration or inference.
- `TypeHandler` to use.
- Parameter mode in cases involving IN/OUT parameters.

For a regular `SELECT` using only IN parameters, the order of elements in the list matches the order of `?` positions produced by placeholders.

| JDBC Position | Property | Illustrative Value |
|---|---|---|
| 1 | `tenantId` | `7L` |
| 2 | `status` | `"ACTIVE"` |

If a property appears twice in SQL, there are usually two mappings for the two positions, even though both read the same value.

```sql
WHERE created_by = ? OR updated_by = ?
```

These two positions are not collapsed into a single bind merely because both read `userId`.

### 4.3. Root Parameter Object

`getParameterObject()` provides access to the parameter object `BoundSql` holds for that build. However, inspecting only this object does not guarantee finding all values that need binding.

Values produced by dynamic SQL processing can be stored in additional parameters. Hence, a diagnostic tool relying solely on reflection over the input object can falsely report that a parameter does not exist.

### 4.4. Additional parameters

Additional parameters are extra bindings in the dynamic SQL context. They can originate from `bind` variables, `foreach` items, and other contextual values.

Example:

```xml
<bind name="pattern" value="'%' + keyword + '%'"/>
SELECT id, email, status
FROM customers
WHERE email LIKE #{pattern}
```

`keyword` comes from input, while `pattern` is created during script processing. If `keyword = "demo"`, the bound value of `pattern` is `%demo%`.

`BoundSql` needs to hold this extra information so the JDBC binding step finds the right value. `pattern` does not need to be a property of the input JavaBean.

This `LIKE` example only illustrates binding: `%` and `_` in the search input still carry SQL wildcard meaning. If business rules require literal substring matching, design an escaping strategy suitable for the DBMS.

## 5. From Dynamic SQL to Single-Call SQL

Conceptually, the process consists of:

1. Receiving the parameter object prepared by MyBatis for the Mapper.
2. Evaluating expressions and conditional branches in the script.
3. Expanding loops and creating necessary bindings.
4. Generating SQL text, stripping or adding prefixes/suffixes per dynamic tags.
5. Converting `#{...}` placeholders into JDBC positions and creating corresponding mappings.
6. Returning `BoundSql` containing SQL, mappings, parameter object, and additional bindings.

This is a model for understanding inputs and outputs, not a promise that every MyBatis version organizes internal steps into six distinct passes. Mapping creation can happen inline while processing SQL nodes.

### Dynamic Expressions and JDBC Parameters Are Two Different Things

```xml
<if test="status != null">
    AND status = #{status}
</if>
```

- `test` decides whether the SQL fragment exists; the expression is evaluated on the Java side by the scripting mechanism.
- `#{status}` describes the value to be bound into JDBC if the SQL fragment exists.

A value failing the `if` condition can cause both the SQL fragment and its corresponding mapping to disappear from `BoundSql`. MyBatis does not always keep a `?` slot reserved for every branch and bind `null` for skipped branches.

## 6. Complete Example: Searching Customers Within a Tenant

### 6.1. Requirements and Input Contract

Design a query with these rules:

- `tenantId` is required and already access-checked by the application.
- `status = null` or empty string: do not filter by status.
- `ids = null`: do not apply an ID filter.
- `ids` empty: return zero results.
- `ids` non-empty: return only those IDs within the current tenant.
- `sort = "newest"`: order by creation timestamp descending, with ID to break ties.
- All other sort choices: order by ID ascending.

The rule for `ids` must be decided before writing XML. On many screens, an empty list means "no items selected," not "drop the filter and return everything."

### 6.2. Mapper Interface

```java
package example;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    List<CustomerSummary> search(
        @Param("tenantId") Long tenantId,
        @Param("status") String status,
        @Param("ids") List<Long> ids,
        @Param("sort") String sort
    );
}
```

Assume `example.CustomerSummary` is a JavaBean with properties `id`, `email`, and `status` with matching getters/setters. The `customers` table also has `tenant_id` and `created_at` used for filtering and sorting.

### 6.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.CustomerMapper">
    <select id="search" resultType="example.CustomerSummary">
        SELECT id, email, status
        FROM customers
        <where>
            tenant_id = #{tenantId}
            <if test="status != null and status != ''">
                AND status = #{status}
            </if>
            <choose>
                <when test="ids != null and ids.size() > 0">
                    AND id IN
                    <foreach collection="ids" item="id"
                             open="(" separator="," close=")">
                        #{id}
                    </foreach>
                </when>
                <when test="ids != null">
                    AND 1 = 0
                </when>
            </choose>
        </where>
        <choose>
            <when test='sort == "newest"'>
                ORDER BY created_at DESC, id DESC
            </when>
            <otherwise>
                ORDER BY id ASC
            </otherwise>
        </choose>
    </select>
</mapper>
```

Sort column names are hardcoded in allowed branches. Do not use `${sort}` to interpolate user strings directly into SQL.

### 6.4. Case with Status and Two IDs

Input:

```text
 tenantId = 7
 status   = ACTIVE
 ids      = [11, 19]
 sort     = newest
```

The SQL below is reformatted with whitespace for readability:

```sql
SELECT id, email, status
FROM customers
WHERE tenant_id = ?
  AND status = ?
  AND id IN (?, ?)
ORDER BY created_at DESC, id DESC
```

Semantically, the binding info is:

| Position | Value Source | Value |
|---|---|---|
| 1 | `tenantId` | `7L` |
| 2 | `status` | `"ACTIVE"` |
| 3 | First element of `ids` | `11L` |
| 4 | Second element of `ids` | `19L` |

Internal property names for `foreach` elements depend on MyBatis's implementation. When reading `ParameterMapping`, do not require them to always look like `ids[0]` and `ids[1]`, or look only for a variable named `id` on the root object. Use the mapping info and additional parameters provided by `BoundSql`.

### 6.5. Case Without the Two Optional Filters

```text
 tenantId = 7
 status   = null
 ids      = null
 sort     = id
```

SQL:

```sql
SELECT id, email, status
FROM customers
WHERE tenant_id = ?
ORDER BY id ASC
```

Only one parameter mapping remains. The `sort` parameter affects the SQL branch yet has no `?` slot, because its value does not appear as `#{sort}`.

This is a clear example showing that the number of input properties does not equal the number of JDBC parameters.

### 6.6. Case with an Empty ID List

```text
 tenantId = 7
 status   = null
 ids      = []
 sort     = id
```

SQL:

```sql
SELECT id, email, status
FROM customers
WHERE tenant_id = ?
  AND 1 = 0
ORDER BY id ASC
```

The query does not generate `IN ()` and does not accidentally drop the ID condition to return all customers in the tenant. `BoundSql` can still be built validly, yet the branch choice itself is what enforces the business contract.

## 7. Why Does foreach Need Separate Bindings per Element?

In XML, the loop body contains only one placeholder:

```xml
<foreach collection="ids" item="id" open="(" separator="," close=")">
    #{id}
</foreach>
```

With three elements, the output has three positions:

```sql
(?, ?, ?)
```

MyBatis must preserve the relationship:

```text
Position 1 → first element
Position 2 → second element
Position 3 → third element
```

If there were only a single `id` variable overwritten on each iteration, by the end of the process all positions could resolve to the last value. The `foreach` handling mechanism must preserve each value or its corresponding binding for the subsequent parameter-binding step.

Therefore, a logging tool that simply calls `parameterObject.get("id")` for every mapping will misrepresent reality. Diagnostic code must respect how MyBatis resolves parameters, including additional parameters and `TypeHandler`s.

In nested loops or when items are objects with multiple properties, parameter paths should all the more not be interpreted through arbitrary string splitting.

## 8. Distinguishing `#{...}` and `${...}` at the BoundSql Level

### 8.1. Value Placeholder: `#{...}`

```xml
WHERE email = #{email}
```

The result is typically:

```sql
WHERE email = ?
```

`BoundSql` gains one `ParameterMapping` for `email`. The string value is treated as bound data, not as a fragment of SQL syntax.

### 8.2. Text Insertion: `${...}`

```xml
ORDER BY ${sortColumn}
```

If `sortColumn = "created_at"`, the SQL directly contains:

```sql
ORDER BY created_at
```

Inserting `${sortColumn}` does not create a JDBC mapping for that value. The data has already become part of the SQL structure before JDBC executes.

If the input contains dangerous SQL content, MyBatis does not automatically sanitize it into a safe value. For column names or sort directions, use predefined branches as in the earlier example or map against an allowlist of choices.

### 8.3. Do Not Use `#{...}` to Bind Column Names

```xml
ORDER BY #{sortColumn}
```

This creates a value parameter slot, not an instruction to the DBMS to interpret the bound content as a column name. It may be rejected or behave contrary to the intended sorting, depending on the DBMS.

Similarly, do not wrap `#{email}` in quotes yourself. The placeholder must sit in the exact position meant for a parameter; surrounding SQL quotes can turn `?` into a literal character inside a string and break parameter alignment.

## 9. Observing BoundSql Without Executing a Query

Once you have a fully configured `SqlSessionFactory` and the Mapper is registered, `BoundSql` can be constructed directly from `MappedStatement`.

```java
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;

import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;

public class SqlInspector {
    public static void inspect(SqlSessionFactory factory) {
        Configuration configuration = factory.getConfiguration();
        MappedStatement statement = configuration.getMappedStatement(
            "example.CustomerMapper.search"
        );

        Map<String, Object> parameters = new HashMap<>();
        parameters.put("tenantId", 7L);
        parameters.put("status", "ACTIVE");
        parameters.put("ids", Arrays.asList(11L, 19L));
        parameters.put("sort", "newest");

        BoundSql boundSql = statement.getBoundSql(parameters);

        System.out.println(boundSql.getSql());
        int position = 1;
        for (ParameterMapping mapping : boundSql.getParameterMappings()) {
            System.out.printf(
                "%d: property=%s, jdbcType=%s, additional=%s%n",
                position++,
                mapping.getProperty(),
                mapping.getJdbcType(),
                boundSql.hasAdditionalParameter(mapping.getProperty())
            );
        }
    }
}
```

The example prints SQL and parameter metadata without printing sensitive values. `jdbcType` in metadata can be `null` if not declared explicitly; this does not mean MyBatis cannot bind the value. Actual handling also involves Java type, runtime value, and `TypeHandler`.

### 9.1. Why Does the Map in the Example Need Exact @Param Names?

When going through a Mapper proxy, MyBatis prepares the parameter object before invoking the statement. The test snippet above calls `getBoundSql` directly, so it builds a `Map` containing the names referenced by XML: `tenantId`, `status`, `ids`, `sort`.

Passing a bare `List` into `getBoundSql` while XML expects `ids` is not equivalent to a Mapper call with `@Param("ids")`. Wrapper parameter names generated by the proxy do not automatically appear in every low-level call.

### 9.2. What Does the Inspection Snippet Prove?

It lets you observe:

- Whether the statement is registered under the expected identifier.
- Which SQL branch is chosen for a specific parameter set.
- The count and order of parameter mappings.
- Whether additional bindings appear at the needed positions.

It does not yet prove:

- The SQL is valid for the target DBMS's syntax and schema.
- The driver can bind every data type in real situations.
- `resultMap` or `resultType` maps returned data properly.
- Permissions, transactions, caching, and performance meet requirements.

Startup configuration or custom providers may have their own behavior. The point of the example is that calling `getBoundSql` for this Mapper XML builds the statement; by itself it does not execute the `SELECT` against the `customers` table.

## 10. From BoundSql to PreparedStatement

In a normal execution flow using `PreparedStatement`, the following components coordinate:

1. MyBatis obtains `BoundSql` for the statement and parameter set.
2. `StatementHandler` uses the SQL and statement settings to prepare the JDBC operation.
3. `ParameterHandler` resolves the value corresponding to each `ParameterMapping`.
4. The appropriate `TypeHandler` converts/sets the value using the JDBC API.
5. The JDBC driver sends the operation to the DBMS.
6. Results are fed into MyBatis's result-processing step.

Conceptually, when resolving an IN parameter, MyBatis must check additional bindings, the parameter object, and relevant type info. Do not write a simplified version containing only `map.get(property)` and assume it fully models `ParameterHandler`.

### Null Values Require Special Attention

```xml
AND status = #{status, jdbcType=VARCHAR}
```

Declaring `jdbcType` can help determine how to bind when the value is `null`, depending on driver requirements and configuration. Yet it does not change SQL semantics:

```sql
status = NULL
```

does not mean the same thing as `status IS NULL`. To find rows with null status, produce SQL with an appropriate `IS NULL` condition; to omit the filter when input is null, use dynamic branches as in the example.

In other words, `BoundSql` having enough bind information does not mean the query accurately expresses business requirements.

## 11. Errors Easy to Spot via Post-Dynamic SQL

| Symptom | What to Inspect in BoundSql or Input | Fix Direction |
|---|---|---|
| Reports parameter not found | Property in mapping vs. `@Param` names or bean properties | Align parameter contract |
| SQL has `WHERE AND ...` | Actual SQL branches and prefix stripping | Use `where`/`trim` in the right place |
| SQL has `IN ()` or missing expression after `IN` | Handling of null/empty collection | Design explicit branch for empty lists |
| UPDATE has a trailing comma right before `WHERE` | SQL after update branches | Use `set` or `trim`, handle zero-updated-columns case |
| Missing tenant restriction condition | Final SQL when all optional branches are skipped | Place required conditions outside optional branches |
| JDBC parameter count mismatch | Placeholder placed inside string/comment or SQL mutated? | Rewrite placeholder position and sync mappings |
| Slow when ID list is very long | Number of bind positions and SQL shape | Check driver/DBMS limits and query strategy |
| Logs miss values from loops | Were additional parameters ignored? | Use proper parameter resolution mechanism |

Do not count every `?` character in a string to draw an absolute conclusion about JDBC parameter count. `?` can appear in literals, comments, or DBMS-specific syntax. For ordinary queries like the example, cross-check the placeholder positions actually generated and the mapping list.

`where` handles adding the keyword and stripping appropriate `AND`/`OR` prefixes; it does not ensure the query always includes a mandatory filter. `set` handles the update-list structure; it does not invent an updated column if every branch is skipped.

## 12. How Does SQL Shape Relate to Performance, Caching, and Batching?

### 12.1. foreach Length Changes the Statement

```text
ids has 1 element  → IN (?)
ids has 3 elements → IN (?, ?, ?)
ids has 50 elements → 50 bind positions
```

These statements have different SQL text. Statement reuse and query plan reuse depend further on the executor, driver, and DBMS mechanisms. Do not assume the same statement ID always produces the same SQL shape across calls.

Very large lists can also hit parameter-count limits, syntax limits, or planning overhead. Chunking, temporary tables, or other set-passing mechanisms must be chosen based on the DBMS and transaction requirements.

### 12.2. Caching Does Not Look Only at Statement ID

Two calls to the same Mapper with different statuses or ID lists must be distinguished when determining cached results. In MyBatis's caching mechanism, the SQL and relevant parameter values are key components when constructing the cache key, alongside other query and configuration info.

Thus, merely logging `example.CustomerMapper.search` is not enough to explain a cache hit or miss. Nor should you mutate a parameter object arbitrarily after building `BoundSql` and expect all derived structures to stay automatically in sync.

### 12.3. Dynamic SQL Affects Batch Grouping

When updating in batch, objects may pick different SQL branches. For instance, one object updates only email while another updates both email and status. Same Mapper method yet different SQL shapes can reduce the ability to group statements together as desired.

Inspect the actual SQL of each data group rather than looking only at Mapper call counts. Batch details are examined in a dedicated lesson once `BoundSql` is well understood.

## 13. Notes When Writing Plugins That Intercept SQL

`BoundSql` is useful for observing SQL, yet modifying SQL text inside a plugin requires understanding all accompanying metadata.

Suppose a plugin appends a condition:

```sql
AND tenant_id = ?
```

Simply concatenating strings is not enough. The plugin must also supply the corresponding mapping, value, and bind order; while ensuring the condition is inserted in the right place in the statement structure. Inserting after `ORDER BY` or at the wrong subquery level can break the SQL.

Other issues to design for include:

- Timing of intervention relative to cache key creation.
- Preserving additional parameters from dynamic SQL.
- Distinguishing the main query, subqueries, and statement types.
- Syntax differences across DBMSs.
- Not sharing or retaining one call's state for other threads.

For query logic belonging to a specific Mapper, prefer expressing it clearly in XML, annotations, or a provider before reaching for a global SQL-rewriting plugin. A plugin out of sync across SQL, mappings, and cache can create bugs harder to detect than syntax errors.

## 14. Self-Check Exercises

### Exercise 1: Predicting SQL

For the Mapper in section 6, determine the SQL and values in bind order when:

```text
 tenantId = 9
 status   = INACTIVE
 ids      = []
 sort     = newest
```

**Answer hint:** The SQL has `tenant_id = ?`, `status = ?`, `AND 1 = 0`, ordered by `created_at DESC, id DESC`. There are two bound values, `9L` and `"INACTIVE"`; the empty list generates no placeholders.

### Exercise 2: Distinguishing Control Parameters from JDBC Parameters

Why does `sort` appear in the input yet not appear in the list of bound values?

**Answer hint:** `sort` is used in branch-selection expressions. The branches contain hardcoded column names and sort directions, with no `#{sort}`.

### Exercise 3: Reading Bugs in a Custom Logging Tool

A logging tool looks up every value by reading properties from the input JavaBean. After using `bind` or `foreach`, some values are logged as `null`. Can we conclude MyBatis bound null?

**Answer hint:** Not yet. The tool may be ignoring additional parameters or mishandling mapping paths. Cross-check against the actual parameter resolution mechanism.

### Exercise 4: Static SQL vs. Changing Values

The clause `WHERE id = #{id}` has no dynamic tags. Why can the same SQL structure still query different IDs?

**Answer hint:** The SQL structure and mapping can be prepared ahead of time, while the value is read per call and bound into JDBC afterward.

### Exercise 5: Limits of getBoundSql

You call `getBoundSql` successfully and see the SQL and mappings look right. Does this prove the query runs on the target database?

**Answer hint:** Not yet. Integration testing is needed against the target schema, driver, data types, and DBMS; also verify results and transactions where relevant.

When reading a MyBatis query, trace in order: the SQL-generation source, input parameters, SQL after dynamic branches, mapping list, and the source of each bound value. `SqlSource` explains how the statement is built; `BoundSql` lets you observe the product of that build before execution components interact with JDBC.