# Distinguishing Load-Time Mapper Substitution from Runtime Binding

In MyBatis, a mapper can contain `${...}`, `#{...}`, `<include>` properties, and variables created by `<bind>`. These constructs can look like ways of "passing parameters," but they operate at different times and have different responsibilities.

A property used to select an alias inside a fragment is not a JDBC parameter. Conversely, an ID or status from a request should not be substituted directly into the SQL structure merely because it is a string.

In the **Reusable SQL** chapter of the **MYBATIS** module, distinguishing these phases helps design fragments with clear contracts, pass Java values consistently, and avoid confusing SQL configuration with per-call Mapper data.

## 1. Three phases to distinguish

You can picture a statement passing through three phases:

```text
Mapper XML and configuration properties
                |
                v
Load, resolve includes, build statement
                |
                v
Parameters of the current Mapper call
                |
                v
Build dynamic SQL if if, choose, foreach, bind... are present
                |
                v
Prepare JDBC statement and bind values
                |
                v
Execute on the database
```

| Phase | What is processed | Examples |
| --- | --- | --- |
| Load and build Mapper | Configuration, fragments, include properties | Fixed alias `o`, configured schema, fragment refid. |
| Build SQL for a specific call | Java parameters and dynamic SQL expressions | Whether a filter is added, number of elements in IN, search pattern. |
| JDBC bind and execution | Values corresponding to each placeholder | ID, tenant ID, status, timestamp. |

The phases are related but not interchangeable.

In particular, do not equate "runtime" with "only substituting values anymore." MyBatis can still produce different SQL structures per call via dynamic SQL. What must be distinguished is mapper-controlled structure versus values bound via JDBC.

## 2. Substitution at Mapper load time: choosing static structure

Suppose a fragment uses an alias supplied by the `<include>` caller:

```xml
<sql id="orderColumns">
    ${tableAlias}.id AS order_id,
    ${tableAlias}.status AS order_status
</sql>
```

Statement using it:

```xml
<select id="findByStatus"
        resultMap="orderRowResult">
    SELECT
        <include refid="orderColumns">
            <property name="tableAlias" value="o"/>
        </include>
    FROM orders o
    WHERE o.tenant_id = #{tenantId}
      AND o.status = #{status}
</select>
```

During include resolution, the property `tableAlias=o` is used to replace `${tableAlias}` in the fragment.

The projection becomes:

```sql
o.id AS order_id,
o.status AS order_status
```

The alias `o` originates from application-controlled XML. It is not taken from a request, does not create a placeholder, and is not bound with `PreparedStatement.setString()`.

After the statement has been built with that alias, passing an additional `tableAlias` value in a runtime parameter Map does not automatically change the already-substituted `o` into another alias.

### Not a Java call to the fragment

A property in `<include>` is not like an argument to a method:

```java
orderColumns("o");
```

This is a misleading mental model. `<include>` participates in composing mapper structure; it does not perform a function call on every query.

Nor does the fragment become a separate statement executed by the database.

## 3. Binding at execution time: passing data values

The interface corresponding to the statement above:

```java
public interface OrderMapper {
    List<OrderRow> findByStatus(
        @Param("tenantId") long tenantId,
        @Param("status") String status
    );
}
```

Call:

```java
List<OrderRow> orders =
    mapper.findByStatus(7L, "DRAFT");
```

The SQL has the form:

```sql
SELECT
    o.id AS order_id,
    o.status AS order_status
FROM orders o
WHERE o.tenant_id = ?
  AND o.status = ?
```

The values of the two placeholders are `7L` and `"DRAFT"`, respectively.

MyBatis uses parameter mappings and the appropriate `TypeHandler` to assign values via JDBC. Conceptually, it performs operations equivalent to:

```java
preparedStatement.setLong(1, 7L);
preparedStatement.setString(2, "DRAFT");
```

This Java snippet illustrates the mechanism, not calls the application writes directly when using a Mapper.

The next call:

```java
mapper.findByStatus(9L, "CONFIRMED");
```

still uses alias `o`, but has different tenant and status values.

### A placeholder is not escaped string concatenation

Do not think of `#{status}` as a string-building operation:

```text
"... status = '" + escapedStatus + "'"
```

The placeholder and the bound value are two separate parts of the JDBC mechanism. A string containing quotes or words like `OR` is still transmitted as data rather than becoming a new operator in the SQL statement.

The fact that logs may display SQL with values does not change this mechanism. A formatted log string is not evidence that the driver assembled the data via text concatenation.

## 4. Complete example involving both phases

```xml
<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderRowResult"
               type="com.example.order.OrderRow">
        <id property="id" column="order_id"/>
        <result property="status" column="order_status"/>
    </resultMap>

    <sql id="orderColumns">
        ${tableAlias}.id AS order_id,
        ${tableAlias}.status AS order_status
    </sql>

    <select id="findByStatus"
            resultMap="orderRowResult">
        SELECT
            <include refid="orderColumns">
                <property name="tableAlias" value="o"/>
            </include>
        FROM orders o
        WHERE o.tenant_id = #{tenantId}
          AND o.status = #{status}
        ORDER BY o.id
    </select>

</mapper>
```

`OrderRow` is a JavaBean with properties `id` and `status`.

Classification of names in the mapper:

| Name or syntax | Source | Role |
| --- | --- | --- |
| `orderColumns` | Fragment ID in mapper | Identifies the SQL segment to compose. |
| `tableAlias` | Include property | Substitutes text in the fragment when resolving include. |
| `o` | Fixed XML value | Table alias in SQL structure. |
| `tenantId` | Named Mapper parameter | Runtime value bound via JDBC. |
| `status` | Named Mapper parameter | Runtime value bound via JDBC. |
| `orderRowResult` | ResultMap in configuration | Maps result columns to Java properties. |

This is a statement whose structure is prepared from the mapper and whose values vary per call.

## 5. Do not conclude that every ${...} runs at load time

The same `${...}` syntax can appear in different contexts.

### 5.1. Configuration properties resolved when reading the mapper

For example, the MyBatis configuration has a property:

```xml
<properties>
    <property name="appSchema" value="learning"/>
</properties>
```

A mapper can use:

```xml
SELECT id, status
FROM ${appSchema}.orders
WHERE id = #{id}
```

When the configuration property is applied, the schema name becomes part of the structure:

```sql
FROM learning.orders
```

This is application-controlled configuration. The `id` parameter remains a per-execution value.

### 5.2. Local include properties used when composing fragments

For example, `${tableAlias}` receiving the value `o` from `<property>` inside an include belongs to this group.

### 5.3. Text substitution when building runtime SQL

If `${...}` remains in the SQL body and is processed as part of dynamic SQL, it can read a value from the runtime context and insert it directly as text.

For example:

```xml
<select id="findWithUnsafeSort"
        resultType="com.example.order.OrderRow">
    SELECT id, status
    FROM orders
    ORDER BY ${sortBy}
</select>
```

If `sortBy` was not replaced by configuration and is taken from the call's parameter, that is runtime text substitution, not value binding.

Therefore, the rule "dollar sign is at startup, hash is at runtime" is not true in all cases. You must check:

1. Where is the expression located?
2. Which variable source is provided?
3. Was it already resolved in an earlier phase?
4. If it remains, which mechanism processes it?

Untrusted data should never be inserted directly into the SQL structure at any phase.

## 6. #{...} may be parsed early, but values are still bound later

For a static statement, MyBatis can prepare the SQL structure and parameter metadata when building the statement. For dynamic SQL, that processing also depends on the SQL generated for the specific call.

The invariant to remember is: **specific request data values are not locked into the mapper just because placeholders have been parsed**.

```xml
WHERE id = #{id}
```

can yield known SQL and metadata:

```text
SQL: WHERE id = ?
Parameter to read: id
```

Values such as `100L` or `200L` are retrieved for each respective execution.

Hence, distinguish between:

- Parsing parameter declarations.
- Determining SQL and parameter mappings.
- Assigning actual values to the JDBC statement.

Calling all three "variable substitution" obscures the vital boundary between structure and data.

## 7. Include properties do not become runtime parameters

Suppose the caller has:

```xml
<include refid="orderColumns">
    <property name="tableAlias" value="o"/>
</include>
```

That does not mean the runtime context has a Java parameter named `tableAlias` with value `"o"`.

If you also write:

```xml
WHERE some_value = #{tableAlias}
```

do not expect this placeholder to receive the include property. It requires a value from the runtime parameter mechanism or appropriate runtime context.

Similarly:

```xml
<property name="tenantId" value="7"/>
```

is not a way to declare the `tenantId` value for `#{tenantId}`.

Include properties serve property substitution during the composition phase. `#{...}` serves data mapping at execution time.

To avoid confusion, you can name the two groups according to their meaning:

```text
Structure: tableAlias, columnPrefix, schemaName
Data: tenantId, orderId, status, createdBefore
```

Naming alone does not guarantee safety, but it helps readers identify the fragment's contract.

## 8. Do not pass an alias from a request by switching to #{...}

A JDBC placeholder cannot play the role of a SQL identifier:

```xml
SELECT #{columnName}
FROM orders
```

This does not mean "read the column whose name equals the value of `columnName`." A placeholder represents a value; depending on position and database, it can become a constant in the result or cause a syntax error.

Similarly:

```xml
ORDER BY #{sortColumn}
```

is not a way to dynamically choose a sort column by name.

If the structure needs to vary based on a runtime choice, let the mapper select among controlled SQL pieces:

```xml
ORDER BY
<choose>
    <when test='sortBy == "status"'>
        o.status, o.id
    </when>
    <when test='sortBy == "createdAt"'>
        o.created_at, o.id
    </when>
    <otherwise>
        o.id
    </otherwise>
</choose>
```

The example assumes the Mapper supplies parameter `@Param("sortBy") String sortBy`.

This is intentional runtime SQL structure variation. The selection data only determines the branch; the column names in each branch are controlled by the application.

There is no need to inject a client-supplied column name directly with `${sortBy}`.

## 9. Dynamic SQL and bind still operate after include resolution

A fragment can contain:

```xml
<sql id="optionalStatusPredicate">
    <if test="status != null">
        AND o.status = #{status}
    </if>
</sql>
```

Caller:

```xml
SELECT o.id, o.status
FROM orders o
<where>
    o.tenant_id = #{tenantId}
    <include refid="optionalStatusPredicate"/>
</where>
```

Include brings the `<if>` structure into the statement. It does not decide once at load time whether `status` is `null`.

Each time dynamic SQL is built with specific parameters:

- If status is present, the predicate is added.
- If status is absent, the predicate is omitted.
- The tenant condition remains.

A fragment can also contain `<bind>`:

```xml
<bind name="statusPattern"
      value="status == null ? null : '%' + status + '%'"/>
```

This is a variable computed in the runtime dynamic SQL context. It differs from an include property:

| Mechanism | Where does it read data from? | What is it used for? |
| --- | --- | --- |
| Configuration property | Application configuration | Replace mapper configuration components. |
| Include property | Include body and corresponding property context | Specialize a fragment during composition. |
| `@Param` parameter | Current Java call | Supply data for expressions and placeholders. |
| `<bind>` | OGNL expression on runtime context | Prepare values for subsequent use in dynamic SQL. |

A value created with `<bind>` should still be passed via `#{...}` when it acts as data.

## 10. Error example: assuming a property comes from a Java parameter

Suppose there is a fragment:

```xml
<sql id="columns">
    ${alias}.id,
    ${alias}.status
</sql>
```

The caller tries to do:

```xml
<include refid="columns">
    <property name="alias" value="${requestedAlias}"/>
</include>
```

and expects `requestedAlias` to be read from the Mapper call's parameter.

This is not a clear runtime parameter-passing contract. The property is processed during the mapper composition phase. If the variable is not provided in the appropriate property context, do not assume it will always fail immediately or automatically become a properly typed JDBC parameter.

An unresolved placeholder may also persist into a later processing phase and lead to unintended text substitution. That makes the configuration even harder to reason about.

The fix depends on intent:

- If the alias is fixed structure, pass a fixed XML value such as `o`.
- If a few SQL variants are needed, define branches or statements with explicit structure.
- If it is a data value, keep the structure fixed and pass it with `#{...}`.

Do not use the same name to represent both a structural property and request data.

## 11. Changing configuration is not the same as changing parameters

Suppose a statement has been built with:

```text
appSchema = learning
tableAlias = o
```

Later, a Mapper call receives a Map:

```java
Map<String, Object> parameters = new HashMap<>();
parameters.put("appSchema", "archive");
parameters.put("tableAlias", "x");
parameters.put("id", 100L);
```

These matching names do not retroactively modify text segments already substituted at load time. The statement can still reference `learning.orders` and alias `o`.

To change configuration structure that has already been applied, use a configuration or statement loading/rebuilding mechanism appropriate to the application lifecycle. Do not merely swap the parameter Map and expect the mapper to recompose itself.

Nor should you directly mutate a configuration shared across requests to pick a schema per request. A requirement such as schema-based multi-tenancy needs proper connection management or routing design, with controlled scope and data sources.

Fragment reuse helps manage XML source. It does not turn every configuration structure into a dynamic parameter.

## 12. Verifying each phase

### Checking configuration and statements

Confirm:

- The mapper containing the fragment is loaded.
- Refid and namespace are correct.
- Required structural properties have appropriate values.
- Aliases and table names after composition are valid.
- No unintended unresolved structural placeholders remain.

Reference errors may surface during configuration loading or statement completion; do not treat the fact that the application just started as sole proof that every statement has been thoroughly checked.

### Checking SQL across two parameter sets

You can inspect `BoundSql` without executing JDBC:

```java
Configuration configuration =
    sqlSessionFactory.getConfiguration();

MappedStatement statement = configuration.getMappedStatement(
    "com.example.order.OrderMapper.findByStatus"
);

Map<String, Object> first = new HashMap<>();
first.put("tenantId", 7L);
first.put("status", "DRAFT");

Map<String, Object> second = new HashMap<>();
second.put("tenantId", 9L);
second.put("status", "CONFIRMED");

BoundSql firstSql = statement.getBoundSql(first);
BoundSql secondSql = statement.getBoundSql(second);
```

For the statement in the complete example, the SQL structure for both parameter sets should be identical: the same alias `o`, the same two placeholders. The data parameters differ.

If the statement has `<if>` or `<foreach>`, the SQL shape can differ based on input. That is dynamic SQL behavior, not a sign that configuration properties were rebound.

`getBoundSql()` builds or provides the SQL along with parameter metadata; it has not yet called `PreparedStatement.setXxx()` or executed the query. To confirm bind types and data results, test with JDBC and a real database.

### Checking data with special characters

With a String value containing quotes, SQL that binds the value must preserve the statement structure. The value must not introduce a new operator, comment, or clause into the SQL.

At the same time, check the meaning of the data for the operator in use. For example, binding a `LIKE` pattern does not automatically strip the wildcard meaning of `%` and `_`.

## 13. Diagnosing by symptom

| Symptom | Phase to check first |
| --- | --- |
| Fragment not found | Mapper loading, namespace, and refid. |
| Alias remains the old value despite changing parameter Map | Property was substituted when building the statement. |
| Structural placeholder not substituted | Property source and where it is applied. |
| Parameter not found for `#{...}` | `@Param` name, JavaBean, or runtime variable in context. |
| SQL directly contains content from request | Look for runtime text substitution with `${...}`. |
| `ORDER BY #{column}` does not sort by desired column | Confusing a value with a SQL identifier. |
| Placeholder count changes with list size | Check `foreach` and runtime dynamic SQL. |
| `bind` name does not receive include property | Confusing two contexts with different lifecycles. |
| SQL structure is right but binding uses wrong type | Check parameter metadata, JDBC type, and TypeHandler. |

An effective way to read a mapper is to ask three questions in order: which part is decided from configuration, which part is decided by dynamic SQL for the current call, and which values are sent via JDBC.

When keeping those boundaries clear, fragments can reuse SQL structure without obscuring data sources. Aliases and schemas are managed as controlled structure; IDs, statuses, and business values are passed as data parameters; and dynamic SQL choices are expressed directly through observable, testable mapper branches.
