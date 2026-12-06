# MappedStatement and Statement Execution Metadata

## 1. Role in the MyBatis Architecture

In the MYBATIS module, developers write SQL explicitly and declare how parameters and results map to Java objects. When an application invokes a Mapper method, MyBatis needs to know more than just the SQL text: whether it is a query or an update, how parameters are bound, which mapping the result uses, whether caching is used, and whether auto-generated keys are retrieved.

`MappedStatement` is the object that aggregates metadata for a registered statement. It connects Mapper configuration at initialization time with execution components at runtime. This is a key point in the **Architecture** chapter because the executor, dynamic SQL, `TypeHandler`, result mapping, caching, and batching all use information originating from this object.

After this lesson, you can:

- Determine a statement ID from the namespace and statement name.
- Distinguish `MappedStatement`, `SqlSource`, `BoundSql`, and JDBC statement.
- Read metadata that affects execution, caching, and auto-generated keys.
- Trace a Mapper call from configuration lookup to JDBC and result mapping.
- Inspect dynamic SQL without executing a query, while understanding the limits of doing so.

## 2. What Is a MappedStatement?

With the declaration:

```xml
<mapper namespace="example.mybatis.OrderMapper">
  <select id="findById" resultType="example.mybatis.OrderRow">
    SELECT id, customer_id, status, total_amount
    FROM purchase_order
    WHERE id = #{id}
  </select>
</mapper>
```

MyBatis registers a statement with ID:

```text
example.mybatis.OrderMapper.findById
```

The full identifier usually has the form `<namespace>.<statement-id>`. When XML is used alongside a Mapper interface, the namespace is normally the interface's fully qualified name and the ID corresponds to the method name. Parameter types of the Java signature do not become part of the ID. Therefore, do not design overloaded Mapper methods differing only in parameters expecting XML to distinguish them by Java overload rules.

Within a single `Configuration`, one full ID must identify a single unique declaration. Two different namespaces can both have `findById`, but two declarations sharing the same namespace and ID will conflict.

`MappedStatement` is not a connection, JDBC `PreparedStatement`, query result, or transaction. It is metadata whose lifecycle is bound to configuration, typically reused across many calls and many sessions. In standard usage, the application does not create a new instance of this object per request.

## 3. Distinguishing Four Components

| Component | Represents | When Usually Formed |
| --- | --- | --- |
| `MappedStatement` | ID, command type, SQL source, mappings, cache, and execution options | When loading and registering Mappers |
| `SqlSource` | How to produce SQL along with parameter descriptors from input | Attached to statement when parsing configuration |
| `BoundSql` | SQL for a specific call, parameter mappings, and parameter context | When SQL must be resolved for an input |
| JDBC statement | Resource executing SQL on a connection | When the execution path needs to talk to the database |

```mermaid
flowchart TD
    A[Mapper XML or annotation] --> B[MappedStatement in Configuration]
    B --> C[SqlSource]
    C --> D[BoundSql per call parameters]
    B --> E[Executor and handlers]
    D --> E
    E --> F[JDBC statement on connection]
    F --> G[Database]
    G --> H[Map results or affected row count]
```

The diagram shows the path when accessing the database is needed. If cache provides a suitable result, the query can finish before the step of creating a JDBC statement.

### One Statement, Multiple SQL Shapes

```xml
<select id="findByStatus" resultType="example.mybatis.OrderRow">
  SELECT id, customer_id, status, total_amount
  FROM purchase_order
  <where>
    <if test="status != null">
      status = #{status}
    </if>
  </where>
</select>
```

When `status` is `null`, the SQL has no status condition. When `status` is `PAID`, the SQL adds `WHERE status = ?`. Two calls use the same statement metadata yet produce different SQL and parameter mappings.

Hence, using only statement ID to build a custom query result cache is insufficient: the same ID can have different inputs, SQL, pagination, and results.

## 4. Important Metadata

### 4.1. Identifier and Source

| Representative API | Meaning |
| --- | --- |
| `getId()` | Full identifier of the statement |
| `getResource()` | Declaration source information for error tracing |
| `getConfiguration()` | Configuration owning the statement |
| `getDatabaseId()` | Database variant label if present; may be `null` |
| `getSqlSource()` | SQL generation source for the statement |

`databaseId` serves to select statement variants when the configuration has a mechanism to identify the DBMS. It does not pick a different connection on each call and does not replace DataSource.

`resource` is not necessarily an OS filesystem path. For classpath resources or annotations, source info has a corresponding representation.

### 4.2. Command Type and JDBC Options

| Attribute | Examples | Effect |
| --- | --- | --- |
| `SqlCommandType` | `SELECT`, `INSERT`, `UPDATE`, `DELETE` | Describes the registered command type |
| `StatementType` | `PREPARED`, `STATEMENT`, `CALLABLE` | Selects the JDBC statement type |
| `ResultSetType` | `FORWARD_ONLY`, `SCROLL_INSENSITIVE` | Requests result set scroll behavior when supported |
| `timeout` | Seconds | Statement timeout, also subject to JDBC and transaction |
| `fetchSize` | Suggested row count | Hint to the driver for fetching rows; does not cap total rows |

`PREPARED` is the common choice for SQL with `#{...}`. `STATEMENT` does not provide `PreparedStatement` parameter binding; do not switch to it to dodge parameter mapping errors. `CALLABLE` is used for execution via `CallableStatement`, usually involving database stored procedures or functions.

`fetchSize="100"` does not mean returning at most 100 rows. Result limits must be expressed in SQL or an appropriate pagination mechanism. Drivers may require additional conditions to support incremental row fetching.

An unset timeout may inherit a value from global defaults. When reading `getTimeout()`, accept `null`; do not automatically treat it as an error. Transaction timeout can also affect the limit enforced at the JDBC layer.

### 4.3. Parameters and Result Mapping

| Representative API | Meaning |
| --- | --- |
| `getParameterMap()` | Statement-level parameter metadata |
| `getResultMaps()` | List of result mapping metadata |
| `getBoundSql(parameterObject)` | Obtains SQL representation and parameter mappings for input |

In modern Mappers, `#{...}`, `parameterType` when needed, and `@Param` on interfaces are commonly used. The legacy `<parameterMap>` XML element is unnecessary; that declaration style is obsolete.

With dynamic SQL, the list of parameters to bind for a run resides in `BoundSql.getParameterMappings()`. Do not deduce all runtime parameters solely from `getParameterMap()`.

On the output side, `resultType` lets MyBatis form mapping metadata conveniently. Explicit `resultMap` is useful when column names differ from properties, when identity keys exist, with nested relationships, or for type-conversion rules. One statement can contain multiple result maps; do not assume there is always exactly one mapping.

### 4.4. Caching and Auto-Generated Keys

| Representative API | Meaning |
| --- | --- |
| `getCache()` | Namespace cache attached to the statement if present |
| `isUseCache()` | Whether second-level cache is allowed on the applicable path |
| `isFlushCacheRequired()` | Whether cache flushing is required per executor mechanism |
| `isResultOrdered()` | Information for handling nested results assuming appropriate ordering |
| `getKeyGenerator()` | Key handling strategy, such as JDBC generated keys or `selectKey` |
| `getKeyProperties()` / `getKeyColumns()` | Java properties receiving keys and related key columns |

`useCache="true"` does not automatically create a second-level cache if the namespace has no cache or appropriate cache reference. `resultOrdered="true"` also does not add `ORDER BY` to SQL; the application must ensure data is grouped and ordered to match nested mapping assumptions.

## 5. Creating and Looking Up MappedStatement

### From XML or Annotations

When parsing `<select>`, `<insert>`, `<update>`, and `<delete>` elements, MyBatis constructs the SQL source and related metadata and registers them in `Configuration`. Internal builders coordinate resolving result map references, caches, and other components before the metadata is fully usable.

Annotations such as `@Select` also result in statement registration. The declaration style differs, yet the execution path still requires statement metadata.

Some references depending on other resources may need to be finalized after those resources are read. Do not assume every reference error surfaces right at the first element during parsing.

### When Calling a Mapper

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderRow findById(@Param("id") long id);
}
```

When calling `mapper.findById(42L)`, the Mapper proxy identifies the corresponding statement, normalizes parameters, and enters the session API. In this direct example, the ID is `example.mybatis.OrderMapper.findById`.

If the statement is not registered, a binding error can occur even though the interface compiled. Having XML in source does not guarantee the resource was loaded into the active factory.

The session can also be called by ID:

```java
OrderRow order = session.selectOne(
        "example.mybatis.OrderMapper.findById",
        java.util.Collections.singletonMap("id", 42L));
```

This shows the statement is selected by ID and accepts a parameter object. Mapper interfaces are usually more convenient in business code because they avoid scattering ID strings and manual casts.

## 6. Example: Finding Orders with Dynamic SQL

The example uses PostgreSQL and `LIMIT` syntax. When switching DBMS, adjust pagination to match the corresponding syntax. Executing the query requires MyBatis, a JDBC driver, DataSource, and data table; the metadata inspection part below only requires MyBatis and the related classes and resources.

### 6.1. Data Table

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL
);

INSERT INTO purchase_order (id, customer_id, status, total_amount)
VALUES
    (101, 7, 'PAID', 250000.00),
    (102, 7, 'NEW', 120000.00),
    (103, 9, 'PAID', 350000.00);
```

### 6.2. Result Object

```java
package example.mybatis;

import java.math.BigDecimal;

public class OrderRow {
    private Long orderId;
    private Long customerId;
    private String status;
    private BigDecimal totalAmount;

    public Long getOrderId() {
        return orderId;
    }

    public void setOrderId(Long orderId) {
        this.orderId = orderId;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

### 6.3. Mapper Interface

```java
package example.mybatis;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderSearchMapper {
    List<OrderRow> findByCriteria(
            @Param("customerId") Long customerId,
            @Param("statuses") List<String> statuses,
            @Param("minTotal") BigDecimal minTotal,
            @Param("limit") int limit);
}
```

`@Param` provides stable names for XML, independent of whether the compiler retains Java parameter names. The service layer must ensure `limit` is positive and within allowed business bounds.

### 6.4. Mapper XML

Place the resource at `mapper/OrderSearchMapper.xml` on the classpath:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.OrderSearchMapper">
  <resultMap id="orderRowMap" type="example.mybatis.OrderRow">
    <id property="orderId" column="id"/>
    <result property="customerId" column="customer_id"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
  </resultMap>

  <select id="findByCriteria"
          resultMap="orderRowMap"
          statementType="PREPARED"
          timeout="5"
          fetchSize="100"
          useCache="false">
    SELECT id, customer_id, status, total_amount
    FROM purchase_order
    <where>
      <if test="customerId != null">
        AND customer_id = #{customerId,jdbcType=BIGINT}
      </if>
      <if test="statuses != null and statuses.size() > 0">
        AND status IN
        <foreach collection="statuses" item="state"
                 open="(" separator="," close=")">
          #{state,jdbcType=VARCHAR}
        </foreach>
      </if>
      <if test="minTotal != null">
        AND total_amount &gt;= #{minTotal,jdbcType=DECIMAL}
      </if>
    </where>
    ORDER BY id
    LIMIT #{limit,jdbcType=INTEGER}
  </select>
</mapper>
```

`MappedStatement` holds the ID, `SELECT` type, dynamic SQL source, `orderRowMap` mapping, timeout, fetch size, and the choice not to use second-level cache.

In this design, `statuses` being `null` or empty means **do not filter by status**. If business rules state an empty list must return zero rows, change the SQL branch or handle it beforehand in the service layer. Do not leave the meaning of an empty list as an unintended side effect.

`useCache="false"` does not disable session local cache, does not replace closing the session, and does not manage transactions for the application.

### 6.5. Loading the Mapper to Inspect Metadata

The following class loads only the example's Mapper. The configuration does not yet have an `Environment` and DataSource, so it is only used for observing metadata; it cannot open a session to query the database yet.

```java
package example.mybatis;

import java.io.IOException;
import java.io.InputStream;
import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.Configuration;

public final class MapperMetadataLoader {
    private MapperMetadataLoader() {
    }

    public static Configuration load() throws IOException {
        Configuration configuration = new Configuration();
        String resource = "mapper/OrderSearchMapper.xml";

        try (InputStream input = Resources.getResourceAsStream(resource)) {
            XMLMapperBuilder parser = new XMLMapperBuilder(
                    input,
                    configuration,
                    resource,
                    configuration.getSqlFragments());
            parser.parse();
        }

        return configuration;
    }
}
```

`XMLMapperBuilder` belongs to the metadata-building API layer. Calling it directly here serves architecture learning. In ordinary applications, load Mappers via MyBatis configuration or the chosen integration mechanism.

### 6.6. Reading MappedStatement and BoundSql

```java
package example.mybatis;

import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.session.Configuration;

public final class StatementInspector {
    private StatementInspector() {
    }

    public static void main(String[] args) throws Exception {
        Configuration configuration = MapperMetadataLoader.load();
        String statementId =
                "example.mybatis.OrderSearchMapper.findByCriteria";

        if (!configuration.hasStatement(statementId)) {
            throw new IllegalStateException(
                    "Statement not registered: " + statementId);
        }

        MappedStatement statement =
                configuration.getMappedStatement(statementId);

        Map<String, Object> parameters = new HashMap<>();
        parameters.put("customerId", 7L);
        parameters.put("statuses", Arrays.asList("NEW", "PAID"));
        parameters.put("minTotal", null);
        parameters.put("limit", 20);

        BoundSql boundSql = statement.getBoundSql(parameters);

        System.out.println("ID: " + statement.getId());
        System.out.println("Source: " + statement.getResource());
        System.out.println("Command type: " + statement.getSqlCommandType());
        System.out.println("JDBC statement: " + statement.getStatementType());
        System.out.println("Timeout: " + statement.getTimeout());
        System.out.println("Fetch size: " + statement.getFetchSize());
        System.out.println("Second-level cache: " + statement.isUseCache());
        System.out.println("SQL: " + boundSql.getSql());

        int position = 1;
        for (ParameterMapping mapping : boundSql.getParameterMappings()) {
            System.out.println(
                    "Parameter " + position++
                    + ": property=" + mapping.getProperty()
                    + ", jdbcType=" + mapping.getJdbcType());
        }
    }
}
```

The Map has keys matching the `@Param` names used by XML. When calling a real Mapper, MyBatis normalizes method parameters automatically, possibly including generic names. When inspecting directly as in the example, supplying the names XML references is sufficient; do not pass loose arguments and expect `getBoundSql(...)` to infer the name `statuses`.

Logically, the resulting SQL is:

```sql
SELECT id, customer_id, status, total_amount
FROM purchase_order
WHERE customer_id = ?
  AND status IN (?, ?)
ORDER BY id
LIMIT ?
```

Actual whitespace and line breaks may differ. The bound value order is `7L`, `NEW`, `PAID`, `20`. The `minTotal` condition does not appear because its value is `null`.

Changing `minTotal` to a `BigDecimal` adds a condition and one parameter mapping. Changing the element count of `statuses` changes the number of placeholders in `IN`. Thus, do not retain a single `BoundSql` to reuse across all inputs of a dynamic statement.

## 7. Understanding BoundSql and Parameters Properly

### 7.1. SQL and Values Are Handled Separately

`BoundSql.getSql()` provides the SQL after dynamic branches are resolved, usually containing `?` placeholders for JDBC. `getParameterMappings()` describes the order and handling of parameters.

With `#{...}` and `PREPARED`, MyBatis uses parameter mappings and `TypeHandler`s to place values into the corresponding JDBC positions. There is no need to pre-build a SQL string with all values interpolated as literals.

Counting `?` characters via string operations is not a general way to verify parameters: SQL may contain that character inside literals or dialect-specific syntax. To understand MyBatis binding, prioritize parameter metadata and statement context.

`${...}` performs string substitution, which is not equivalent to `#{...}`. Do not use string substitution to inject user input directly into SQL. For column names or sort orders that cannot be passed as JDBC values, select from an application-controlled allowlist rather than accepting arbitrary strings.

### 7.2. Additional parameters

`BoundSql` has an additional parameters area used for data generated during dynamic SQL, such as `<foreach>` or `<bind>`. The property name of a loop item may be represented using an internal name; do not treat a specific internal naming format as a contract for business code.

When inspecting values, do not only look for getters on the root parameter object and conclude internal names are missing. `ParameterHandler` also handles additional parameters, single parameters with matching type handlers, and properties in objects or maps.

Example of probing a parameter mapping in a loop:

```java
String property = mapping.getProperty();
if (boundSql.hasAdditionalParameter(property)) {
    Object value = boundSql.getAdditionalParameter(property);
    // Only use for controlled diagnostics.
}
```

This is only the branch checking an additional parameter, not the full parameter value resolution algorithm replacing `DefaultParameterHandler`.

### 7.3. Static SQL and Dynamic SQL

For static SQL sources, the SQL structure and parameter mappings can be prepared upfront. For dynamic SQL, they are determined from each call's input. Both still go through the `SqlSource` and `BoundSql` roles.

Do not treat every SQL containing `#{...}` as dynamic SQL. A fixed SQL statement with parameter placeholders can still be prepared along the static SQL source path; changing values does not mean the SQL structure changes.

Do not hard-couple business code to concrete `SqlSource` implementation class names. A custom language driver can use a different representation while still satisfying the corresponding SQL source interface.

### 7.4. Limits of Metadata Inspection

Building `BoundSql` successfully only indicates MyBatis could process the structure and expressions with the tested input. It does not confirm:

- The database accepts the SQL syntax.
- Tables, columns, and permissions exist.
- The driver supports timeout, fetch size, and generated keys as desired.
- Actual data rows map properly.
- Every other dynamic SQL branch is valid.

For ordinary SQL Mappers, creating `BoundSql` does not need a connection. However, there is no guarantee every extension is side-effect-free: custom language drivers or expressions may carry application-defined behavior.

## 8. From Metadata to JDBC Execution

Consider an ordinary query path where a result is not retrieved from cache:

1. The Mapper proxy determines the statement ID and normalizes parameters.
2. `SqlSession` looks up `MappedStatement` in `Configuration`.
3. Executor retrieves `BoundSql`, builds the cache key, and decides the execution path.
4. When the database is needed, MyBatis creates a `StatementHandler` matching `StatementType`.
5. The handler prepares the JDBC statement on the connection and applies related options.
6. `ParameterHandler` coordinates with `TypeHandler` to bind parameters.
7. JDBC executes; `ResultSetHandler` processes query results per result maps.
8. Executor returns results to the session and then to the Mapper method per the appropriate return type.

This is a simplified model. Plugins can intercept at extension points, and executors can reuse or batch statements. `MappedStatement` provides metadata; it does not directly own every connection and result across calls.

### Relationship to Batching

The `SIMPLE`, `REUSE`, or `BATCH` mode is usually selected in configuration or when opening a session, not solely from a single statement's metadata.

With batch, updates may be buffered and only executed in full upon flush or commit per executor mechanism. Do not treat each update Mapper call as proof the database has immediately executed or that generated keys are immediately ready.

The batch executor also considers the specific statement and SQL when grouping. Same ID yet dynamic SQL with different shapes is not guaranteed to be grouped into the same JDBC batch.

## 9. MappedStatement and Caching

### 9.1. Two Cache Scopes

Local cache belongs to the regular executor/session. Second-level cache is bound to a namespace or a cache referenced by a namespace and requires appropriate configuration.

With common XML declarations:

| Statement Type | Default `useCache` | Default `flushCache` |
| --- | --- | --- |
| `<select>` | `true` | `false` |
| `<insert>`, `<update>`, `<delete>` | `false` | `true` |

Attributes can be overridden, though the execution path must be understood. Enabling `useCache` on an update does not turn an update into a cached query like `SELECT`.

`useCache="false"` mainly controls using the second-level cache for eligible queries. Local cache is also affected by session scope, `localCacheScope`, updates, commit, rollback, closing the session, and related flush options.

### 9.2. Cache Keys Have Multiple Components

In the standard executor, a query's cache key is built from factors such as:

- Statement ID.
- Concrete SQL from `BoundSql`.
- Input values related to parameters.
- `RowBounds` offset and limit if used.
- Environment ID when configuration has an environment.

Two calls to the same Mapper for different customers do not inherently share a cache entry. With dynamic SQL, different SQL structures also produce different keys.

Second-level cache and invalidation also follow transactions. `flushCache` does not guarantee processes outside the JVM have cleared every data copy the instant a Mapper method is called. If other applications also modify data, consistency must be evaluated at system scope.

## 10. Auto-Generated Key Metadata

An insert can be declared as follows:

```xml
<insert id="insertOrder"
        parameterType="example.mybatis.OrderRow"
        useGeneratedKeys="true"
        keyProperty="orderId"
        keyColumn="id">
  INSERT INTO purchase_order (customer_id, status, total_amount)
  VALUES (#{customerId}, #{status}, #{totalAmount})
</insert>
```

This is a standalone illustrative snippet. To run against the earlier table, `id` must be switched to a key-generation mechanism such as PostgreSQL identity. The initial `BIGINT PRIMARY KEY` declaration does not auto-generate values.

Metadata indicates this is an `INSERT`, using the generated-keys retrieval strategy and writing the key into `orderId`, with the related column `id`. `MappedStatement` holds the strategy and target destination, not pre-holding keys for each insert call.

If the parameter object is wrapped under `@Param("order")`, the key-receiving path may need to be `order.orderId`; SQL must also reference that wrapped structure. Do not copy `keyProperty` from an unwrapped single-object example onto every multi-parameter method.

Besides JDBC generated keys, there is `selectKey`. The strategy in metadata reflects the configuration choice; actual capability still depends on SQL, driver, and database.

## 11. Diagnostics Based on Metadata

### 11.1. Statement Not Found

Check according to the relationship chain:

```text
Factory/session in use
  → Actual Configuration
  → Mapper registered
  → Namespace and statement ID
  → Does MappedStatement exist?
```

```java
String id = "example.mybatis.OrderSearchMapper.findByCriteria";
boolean registered = factory.getConfiguration().hasStatement(id);
```

If multiple factories exist, verify the exact factory that the Mapper uses. A statement existing in factory A does not guarantee it exists in factory B.

### 11.2. Statement Exists, but SQL or Parameters Are Wrong

Generate `BoundSql` with representative input and inspect dynamic branches, `@Param` names, empty lists, order of parameter mappings, and SQL syntax after assembly.

If metadata is registered properly yet input has the wrong shape, the bug is not in looking up the statement. Conversely, SQL running in a console does not prove the Mapper passes the right values and type handlers.

### 11.3. Incorrect Result Mapping

Read `getResultMaps()` and corresponding declarations to check:

- Do returned columns match `column` in the result map?
- Do Java properties have the exact names and types?
- Are aliases missing or duplicated in joins?
- Do nested relationships have appropriate identity keys?
- Does the type handler match the actual data?

Do not infer mapping correctness solely from the number of result maps. One result map can contain nested relationships; one statement can also process multiple result sets when configured accordingly.

### 11.4. Diagnostic Logging

Statement ID, resource, command type, parameterized SQL, and parameter mapping names usually help isolate issues. Log parameter values only with appropriate controls because they may contain personal or confidential data.

Do not replace every `?` with stringified values and treat that as an exact JDBC representation. Quoting, type conversion, timestamps, binary data, and escaping depend on type handlers, drivers, and databases.

## 12. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| A Mapper method always has one fixed SQL string | Dynamic SQL builds `BoundSql` per input |
| Metadata is created fresh when opening a session | `MappedStatement` is usually reused from `Configuration` |
| Every object with "statement" in its name is a JDBC statement | `MappedStatement` is metadata; JDBC statement is an execution resource |
| `SqlSource` returns a string with all values interpolated | The SQL source builds `BoundSql`; values are normally bound separately |
| `fetchSize` is a result limit | It is a driver hint, not a replacement for `LIMIT` |
| `useCache=false` disables all caching | Local cache and second-level cache have distinct mechanisms |
| Having the statement means the SQL is definitely valid | Must be verified against the actual database and data |
| Mutating metadata between requests is a normal way to change SQL | Use parameters and dynamic SQL for business variations |

Although typically used as stable metadata, do not assume the entire object graph is deeply immutable. Statements reference configuration, caches, and stateful components. Finalize configuration before publishing for shared use, and do not place request-specific data into metadata.

## 13. Relation to Spring Boot and Subsequent Topics

In Spring Boot integrating MyBatis, Mappers are typically injected into services and sessions are coordinated by MyBatis-Spring. Statements still belong to the corresponding factory's `Configuration`; Spring bean names do not replace namespaces and statement IDs.

With multiple factories, binding a Mapper to the right factory is critical. Binding errors can stem from XML being loaded into a different configuration. When using Spring transactions, let the integration mechanism manage sessions and transactions per the active configuration.

Connection points across the module:

- **Mapper/SqlSession:** selects statement and passes input to executor.
- **Dynamic SQL:** `SqlSource` builds `BoundSql` per input.
- **TypeHandler:** converts between Java and JDBC values per metadata.
- **resultMap:** maps result rows to objects.
- **Transactions/caching:** manages usage scope, invalidation, and publishing cached data.
- **Batching:** groups execution per executor with concrete statement and SQL.
- **Testing/tuning:** inspects metadata, then verifies queries and execution plans on the database.

No statement option automatically replaces SQL tuning, index selection, or execution plan analysis. Metadata helps MyBatis execute consistently; efficiency still depends on SQL, data, and the database.

## 14. Self-Check Exercises

### Exercise 1: One ID, Two Inputs

For the order search example, use `statuses = ["PAID"]` and `["NEW", "PAID"]` in turn. Inspect the SQL and parameter mappings for each input.

Explain why `MappedStatement` stays the same while SQL and parameter count can differ.

### Exercise 2: Binding Order

Keeping the status list, set `minTotal` to `null` and `200000.00` in turn. Determine the JDBC position of `limit` in each case.

Explain why binding positions come from the call's SQL and parameter mappings, not the declaration order of Java method parameters.

### Exercise 3: Binding vs. Parameters

In a separate test application, change the namespace and check `hasStatement(...)` with the expected ID. Restore the namespace, then rename one key in the input map.

Distinguish a missing-statement error from an error where the statement exists yet a needed parameter cannot be resolved.

### Exercise 4: Metadata vs. Database

Successfully build `BoundSql`, then use a non-existent column name in a test copy. Explain why metadata inspection can succeed while JDBC execution fails.

### Exercise 5: Cache Scope

Explain why `useCache="false"` is not enough to guarantee two calls in the same session always send two queries to the database. Relate this to local cache and its clearing conditions.

When tracing a Mapper call, identify the selected statement, the SQL generated for the input, and the metadata controlling execution and result mapping. Those three pieces of information distinguish registration errors, parameter errors, JDBC errors, and mapping errors before diving deep into each mechanism.