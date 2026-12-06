# StatementHandler, ParameterHandler, and ResultSetHandler

## 1. Three Responsibilities at the Boundary Between MyBatis and JDBC

In the **MYBATIS** module, developers write SQL explicitly, while MyBatis organizes passing Java parameters down to JDBC and converting results back into objects. This lesson belongs to the **Architecture** chapter and focuses on the three components directly involved in that process:

- **StatementHandler** prepares and coordinates execution of the JDBC statement.
- **ParameterHandler** assigns parameter values to the appropriate statement, usually a `PreparedStatement`.
- **ResultSetHandler** processes JDBC results and maps them according to MyBatis configuration.

These three handlers are extension points as well as useful checkpoints during error diagnosis. Understanding them helps distinguish SQL generation errors, parameter binding errors, database execution errors, and result mapping errors.

They do not replace `Mapper` or `Executor`. Mapper provides the Java API for the application; Executor coordinates execution, transactions, caching, and strategies such as statement reuse or batching. The handlers perform concrete parts of the work closer to JDBC.

After this lesson, you should be able to explain how a Mapper call passes through these three responsibilities, choose the right place to handle errors, and recognize limits when measuring or intervening with interceptors.

## 2. Map of the Typical Execution Flow

The diagram below depicts a query using `PreparedStatement` when actually accessing the database is required:

```mermaid
sequenceDiagram
    participant A as Application / Mapper
    participant E as Executor
    participant S as StatementHandler
    participant P as ParameterHandler
    participant J as JDBC
    participant R as ResultSetHandler

    A->>E: Request execution of mapped statement
    E->>S: Prepare statement if needed
    S->>J: Create PreparedStatement
    E->>S: parameterize(statement)
    S->>P: setParameters(preparedStatement)
    P->>J: Assign values by position
    E->>S: query(statement, resultHandler)
    S->>J: Execute SQL
    S->>R: handleResultSets(statement)
    R->>J: Read ResultSet
    R-->>S: List of mapped results
    S-->>E: Result
    E-->>A: Value for Mapper call
```

The diagram shows a typical flow, not a promise that every Mapper call creates a new statement or always passes through all checkpoints:

- Caching may supply results without running SQL.
- A `REUSE` Executor may reuse an already-prepared statement.
- A `BATCH` Executor may accumulate write operations and execute at flush time.
- A Cursor reads results differently from immediately materializing a complete `List`.
- A stored procedure can return multiple result sets and output parameters.

When reading logs or counting how many times an interceptor was called, interpret the numbers under these conditions.

## 3. Important Input Objects

Before examining each handler, distinguish three kinds of information:

| Object | What Does It Hold or Describe? | Should Not Be Misunderstood As |
| --- | --- | --- |
| `MappedStatement` | A registered operation: SQL source, statement type, parameter/result mappings, and related settings | One concrete execution with all current values |
| `BoundSql` | SQL after dynamic processing for the call, parameter mapping list, and related parameter context | A SQL string with all user values directly concatenated |
| `ParameterMapping` | Metadata for one parameter position: property, type, mode, TypeHandler, and related settings | The actual runtime value to bind |

Mapper XML example:

```xml
<select id="findNames" resultType="string">
    SELECT name
    FROM products
    WHERE category_id = #{categoryId}
    <if test="minPrice != null">
        AND price &gt;= #{minPrice}
    </if>
    ORDER BY id
</select>
```

If `minPrice` has a value, the typical JDBC SQL looks like:

```sql
SELECT name
FROM products
WHERE category_id = ?
  AND price >= ?
ORDER BY id
```

Two parameter mappings correspond to `categoryId` and `minPrice`. Concrete values are assigned afterward through JDBC's binding mechanism. If `minPrice` is `null`, the `<if>` branch is omitted and the SQL has only one parameter position.

Dynamic SQL is resolved to obtain `BoundSql` before the binding step; ParameterHandler does not decide whether to include the price condition.

## 4. StatementHandler — Preparing and Coordinating Statements

### 4.1. Main Responsibilities

`StatementHandler` is the bridge between the Executor's strategy and JDBC operations on statements. Representative methods include:

| Method | Meaning |
| --- | --- |
| `prepare(Connection, Integer)` | Prepares the statement on the connection, considering the passed transaction timeout |
| `parameterize(Statement)` | Executes the parameter-setting step per statement type |
| `query(Statement, ResultHandler)` | Executes a query and processes results via the standard list flow |
| `update(Statement)` | Executes a write operation and handles related aspects such as affected row count |
| `batch(Statement)` | Adds the operation to a batch per the statement type's mechanism |
| `queryCursor(Statement)` | Produces query results as a Cursor |
| `getBoundSql()` | Accesses the SQL and parameter info prepared for the call |

`StatementHandler` normally coordinates the work of ParameterHandler and ResultSetHandler rather than performing all binding and mapping details itself.

### 4.2. Variants by Statement Type

MyBatis dispatches according to `statementType`:

| `statementType` | Typical Specialized Handler | Corresponding JDBC API |
| --- | --- | --- |
| `STATEMENT` | `SimpleStatementHandler` | `Statement` |
| `PREPARED` | `PreparedStatementHandler` | `PreparedStatement` |
| `CALLABLE` | `CallableStatementHandler` | `CallableStatement` |

`RoutingStatementHandler` selects the appropriate component. For ordinary mapped statements, `PREPARED` is the default choice.

`STATEMENT` lacks positional binding like `PreparedStatement`. Switching to `STATEMENT` and putting user data into SQL with `${...}` is not a way to fix parameter errors; it can introduce SQL injection vulnerabilities.

### 4.3. Settings Passed Down to JDBC

Depending on statement type and configuration, the preparation step can involve:

- SQL to be sent to the driver.
- Statement timeout and limits from transaction context.
- Fetch size as a hint/setting for the driver.
- ResultSet type.
- Requesting auto-generated keys on certain write operations.

Do not conclude solely from setting a fetch size that every driver streams data identically. Actual behavior still depends on the driver, connection mode, and database.

### 4.4. Boundary with Executor

StatementHandler does not decide where a business transaction starts or ends. Nor does it replace Executor in choosing caching, session scope, or per-batch commits.

If two Mappers open two separate sessions and commit independently, intervening in StatementHandler will not turn them into an atomic transaction. That issue belongs to session and transaction design.

## 5. ParameterHandler — Putting Java Values into JDBC Positions

### 5.1. Basic Contract

The two core methods of `ParameterHandler` are:

```java
Object getParameterObject();
void setParameters(PreparedStatement statement) throws SQLException;
```

In the default mechanism, the handler uses information from the mapped statement, parameter object, and BoundSql to locate the value for each parameter mapping, and then delegates type conversion to the appropriate TypeHandler.

Conceptual flow:

```text
parameter mappings in order
    → look up value in parameter context
    → determine TypeHandler and related JDBC info
    → setParameter(statement, position, value, jdbcType)
    → JDBC receives value
```

JDBC parameter positions start at `1`. Binding order must follow placeholder order in the final SQL, not field declaration order in a Java class or an arbitrary iteration order of a `Map`.

### 5.2. The Parameter Object Is Not Always a JavaBean

Common cases:

| Mapper Declaration | Context MyBatis Can Use to Look Up Values |
| --- | --- |
| A single simple parameter like `long` | Single value handled by an appropriate TypeHandler |
| A request object | Properties of the object, potentially including nested paths |
| Multiple parameters with `@Param` | Parameter structure containing the declared names |
| Collection used in `foreach` | Collection context and additional parameters created during dynamic SQL processing |
| Value created via `<bind>` | Additional parameter in BoundSql |

In default processing, additional parameters play an important role in resolving values created by dynamic SQL. Therefore, an interceptor inspecting only fields of the parameter object may not see all values that actually need binding.

### 5.3. Example with Multiple Named Parameters

```java
package example.mybatis;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductNameMapper {
    List<String> findNames(
            @Param("categoryId") long categoryId,
            @Param("minPrice") BigDecimal minPrice);
}
```

The Mapper XML from earlier must be placed in namespace `example.mybatis.ProductNameMapper` and registered with MyBatis. Using `@Param` keeps parameter names explicit in SQL and easy to cross-check during diagnostics.

With `categoryId = 7` and `minPrice = 100000`, the binding steps semantically are:

```text
position 1 ← categoryId = 7
position 2 ← minPrice = BigDecimal("100000")
```

This is not constructing a new SQL string containing `7` and `100000`. The driver receives the SQL and parameter values per the JDBC mechanism.

### 5.4. Role of TypeHandler

ParameterHandler finds values and organizes binding; TypeHandler handles concrete conversion between Java and JDBC.

For example:

- `BigDecimal` is passed down to the appropriate numeric type.
- A business enum is converted into a stable storage code if the project has a corresponding handler.
- Temporal values are handled according to Java type, JDBC type, and the chosen data contract.

If an enum must be stored as `N`, `P`, `C`, this conversion normally belongs in a TypeHandler rather than scattering SQL string-rewriting snippets inside StatementHandler.

### 5.5. Null Values and jdbcType

When the value to bind is `null`, JDBC may still require SQL type information. MyBatis has configuration and selection mechanisms for this case, though driver tolerance can vary.

An explicit declaration when needed:

```xml
#{description,jdbcType=VARCHAR}
```

Specifying `jdbcType` must match the column and driver. Do not add an arbitrary type just to make an error message disappear.

### 5.6. Things ParameterHandler Does Not Do

- Does not validate all business rules, such as ensuring prices are non-negative.
- Does not decide which `<if>` branch is generated.
- Does not protect data already interpolated into SQL via `${...}`.
- Does not automatically inject tenant or authorization conditions if the query design omits them.

Prepared statements protect bound parameter values, not arbitrary SQL syntax concatenated by the application.

## 6. ResultSetHandler — Reading Results and Creating Objects

### 6.1. Result-Handling Contract

Representative methods of `ResultSetHandler` include:

```java
<E> List<E> handleResultSets(Statement statement) throws SQLException;
<E> Cursor<E> handleCursorResultSets(Statement statement) throws SQLException;
void handleOutputParameters(CallableStatement statement) throws SQLException;
```

`Cursor` in the example belongs to `org.apache.ibatis.cursor`. The three methods reflect that results are not limited to a list of objects: there are also Cursor reads and stored procedure output parameters.

In the ordinary list flow, the handler obtains the ResultSet from the statement, reads rows, converts types, and builds results according to the mapping configuration.

### 6.2. Explicit Mapping with resultMap

Suppose a Java class has the following structure:

```java
package example.mybatis;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String name;
    private BigDecimal price;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }
}
```

A standalone Mapper XML for this result type:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.ProductViewMapper">
    <resultMap id="productViewMap" type="example.mybatis.ProductView">
        <id property="id" column="product_id"/>
        <result property="name" column="product_name"/>
        <result property="price" column="unit_price"/>
    </resultMap>

    <select id="findByCategory" resultMap="productViewMap">
        SELECT id AS product_id,
               name AS product_name,
               price AS unit_price
        FROM products
        WHERE category_id = #{categoryId}
        ORDER BY id
    </select>
</mapper>
```

Corresponding interface:

```java
package example.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductViewMapper {
    List<ProductView> findByCategory(
            @Param("categoryId") long categoryId);
}
```

ResultSetHandler uses the result map to know column `unit_price` goes into property `price`, while using the appropriate type-conversion mechanism to pull JDBC data into Java.

### 6.3. resultType Still Performs Mapping

When using `resultType`, MyBatis still has to convert data from the ResultSet into Java types and may apply auto-mapping per configuration. Not writing an explicit `resultMap` does not mean ResultSetHandler is skipped.

In JOIN queries, clear aliases prevent confusing columns with the same name. With one-to-one and one-to-many relationships, `association`, `collection`, identity keys, and loading strategies directly impact the outcome.

One SQL row does not always correspond to one root object: multiple rows from a JOIN may be folded into one parent object containing a child collection. Declaring identity columns properly helps MyBatis recognize distinct objects in nested mappings.

### 6.4. ResultSetHandler and ResultHandler Are Different

These two names are easy to confuse:

| Component | Role |
| --- | --- |
| `ResultSetHandler` | Internal component that organizes reading and mapping JDBC results |
| `ResultHandler` | Callback a caller can provide to receive and process each result per the corresponding API |

Having a `ResultHandler` callback does not eliminate the responsibility of converting JDBC rows or row groups into Java results. With nested mappings, understand the limits of per-result handling and data ordering rather than assuming the callback always receives a complete object graph in every configuration.

### 6.5. Cursor and Resource Lifecycle

With a Cursor, results are read incrementally. Mapping cost and data reading do not necessarily finish when the method creating the Cursor returns.

Therefore, an instrument wrapping only `handleResultSets(...)` misses the Cursor branch. Even measuring `handleCursorResultSets(...)` does not mean measuring the entire Cursor iteration process.

The caller must keep the session and resources within a valid scope while consuming the Cursor, then close resources per the usage API. Returning a Cursor out of a function that already closed SqlSession can prevent the caller from reading data.

## 7. Tracing One Call End to End

Consider the call:

```java
List<ProductView> products = mapper.findByCategory(7L);
```

Assuming this is an ordinary query, not served from cache and without plugins altering the flow:

1. Mapper determines the mapped statement matching `findByCategory`.
2. Executor receives the request along with the parameter object.
3. MyBatis obtains BoundSql, containing SQL with `?` and mapping info for `categoryId`.
4. StatementHandler is created per statement type; for `PREPARED`, it prepares `PreparedStatement` when needed.
5. `parameterize(...)` delegates binding to ParameterHandler.
6. ParameterHandler looks up value `7`, picks the corresponding TypeHandler, and sets JDBC position 1.
7. StatementHandler executes the query via the driver.
8. ResultSetHandler reads rows, extracts `product_id`, `product_name`, `unit_price`, and creates `ProductView` instances.
9. Results return to Executor and then to the Mapper call.
10. The session and transaction conclude as managed by the application or integration framework.

If step 6 fails because of a wrong parameter name, tuning slow SQL will not solve the problem. If step 8 fails due to an alias or Java type mismatch, changing the connection pool size will not fix the cause either.

## 8. Variants That Alter the Observed Flow

### 8.1. Cache Hit

The Executor may retrieve results from an eligible local cache or second-level cache. In that case, there is no need to re-run the entire prepare, bind, execute, and ResultSet-reading path for that call.

Consequently, Mapper call counts can exceed ParameterHandler call counts. This is not yet evidence that an interceptor is broken.

Caching can also affect mapping tests: repeating the same query in the same session does not always create a new ResultSet read. When verifying re-executed SQL, control cache and session scopes.

### 8.2. REUSE Executor

An eligible statement can be reused within executor scope. Parameter values for the next call still must be set properly, yet the step of preparing a new statement may not repeat.

Counting `prepare(...)` therefore does not equate to counting every SQL execution.

### 8.3. BATCH Executor

In batching, handlers may bind parameters and append the operation to a batch. Sending the batch for execution and reporting errors may happen at flush or commit time, rather than on the initial Mapper call.

The row count returned at Mapper call time in batch mode must not be interpreted as a normal synchronous update result. To know execution outcomes, check batch results and driver behavior.

Measuring parameter binding or batch queuing alone does not measure the full cost of writing data to the database.

### 8.4. Stored Procedures

With `CALLABLE`, registering OUT/INOUT parameters, reading multiple result sets, and retrieving output values after execution may be required. Registration, binding, execution, and output reading are coordinated across handlers along the callable path.

You cannot deduce all stored procedure behavior from a diagram containing only `PreparedStatement` and a single ResultSet.

### 8.5. Auto-Generated Keys

Keys from an INSERT can be retrieved via JDBC generated keys or a separate key-retrieval strategy, such as an accompanying query. Assigning keys back onto objects should not be oversimplified as "every key is created by the main SELECT's resultMap."

When counting SQL statements or measuring timing, account for key-retrieval operations configured on the statement.

## 9. Choosing the Right Extension Point

Not every need requires an interceptor. Prefer the mechanism with the clearest scope:

| Need | Usually Appropriate Handling Point |
| --- | --- |
| Writing filter conditions or JOINs | SQL in Mapper |
| Choosing conditional branches based on input | Dynamic SQL |
| Converting enums to database codes | TypeHandler |
| Mapping columns and relationships | resultMap, aliases, and result models |
| Defining business transactions | Services and transaction mechanisms |
| Timing a stage close to JDBC | Interceptor at the appropriate handler method |
| Tracking full calls, caching, or batch flushes | Also consider the Executor layer and other observation points |

For instance, if `unit_price` maps incorrectly to `price`, fixing the result map or data type is the direct choice. Writing a plugin to patch objects after every query widens impact and obscures the data contract.

## 10. Example Interceptor Timing Three Stages

MyBatis allows interceptors to intercept certain methods of supported interfaces. The following example only measures:

- Statement preparation.
- Parameter binding.
- ResultSet handling in the standard list flow.

```java
package example.mybatis;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.Statement;
import java.util.Properties;
import java.util.logging.Level;
import java.util.logging.Logger;
import org.apache.ibatis.executor.parameter.ParameterHandler;
import org.apache.ibatis.executor.resultset.ResultSetHandler;
import org.apache.ibatis.executor.statement.StatementHandler;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;

@Intercepts({
    @Signature(
        type = StatementHandler.class,
        method = "prepare",
        args = {Connection.class, Integer.class}),
    @Signature(
        type = ParameterHandler.class,
        method = "setParameters",
        args = {PreparedStatement.class}),
    @Signature(
        type = ResultSetHandler.class,
        method = "handleResultSets",
        args = {Statement.class})
})
public final class SqlStageTimingInterceptor implements Interceptor {
    private static final Logger LOGGER =
            Logger.getLogger(SqlStageTimingInterceptor.class.getName());

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        long startedAt = System.nanoTime();
        try {
            return invocation.proceed();
        } finally {
            long elapsedNanos = System.nanoTime() - startedAt;
            String stage = invocation.getMethod()
                    .getDeclaringClass().getSimpleName()
                    + "." + invocation.getMethod().getName();
            LOGGER.log(Level.FINE, "{0}: {1} ns",
                    new Object[] {stage, elapsedNanos});
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        // This example needs no custom configuration properties.
    }
}
```

It can be registered in the `<plugins>` section of MyBatis configuration, in a valid position according to configuration element order:

```xml
<plugins>
    <plugin interceptor="example.mybatis.SqlStageTimingInterceptor"/>
</plugins>
```

In Spring, use the active integration configuration's interceptor registration mechanism and avoid registering the same plugin twice through multiple paths. The Logger needs an appropriate level enabled to see the example's `FINE` records.

### What the Example Intentionally Demonstrates

The `startedAt` variable is local per invocation. Do not place request start times into fields that multiple threads can overwrite.

`invocation.proceed()` is called exactly once and its result is returned intact to the caller. The plugin records timing in `finally`, including error cases, without swallowing exceptions.

The example does not log parameter values, passwords, or full customer payloads. Timing measurement does not require exposing business data contents.

### What the Measurements Do Not Prove

- `prepare` is not total query duration.
- `setParameters` does not include full SQL execution on the database.
- `handleResultSets` can include waiting for the driver to fetch more rows, type conversion, and object creation; it is not solely field-assignment cost.
- Cursor flows, OUT parameters, and batch flushes are not covered by these three signatures.
- An error occurring before reaching an interception point will not appear as an invocation of that point.

If also timing `StatementHandler.query(...)`, its duration typically includes result handling invoked inside it. Do not mechanically add `query` duration to `handleResultSets` duration, since the two intervals can overlap.

## 11. Limits When Intervening in SQL and Parameters

Modifying SQL inside an interceptor has wide-reaching impact. If you add a `?` placeholder without adding the corresponding parameter mapping and value, the binding step may fail or bind into wrong positions.

Similarly, if a plugin changes SQL conditions too late relative to when the cache key is built, the information used to identify the query may no longer match the actual SQL. Correctness must be evaluated across Executor, cache, BoundSql, and binding—not just a SQL string.

Principles to keep:

1. Do not use naive `String.replace` to inject conditions into every SQL; statements can contain subqueries, aliases, string literals, or database-specific syntax.
2. Do not concatenate user values into SQL to avoid updating parameter mappings.
3. Do not mutate global result maps while multiple queries are running.
4. Do not execute extra SQL commands from an interceptor without considering transactions, recursive plugin invocation, and added overhead.
5. Check interactions among multiple interceptors, especially when one plugin alters SQL or return objects.

Handlers are wrapped by the plugin mechanism at appropriate creation and invocation sites. Do not assume internal or self-invoked methods inside an implementation pass through the proxy. Intercept signatures must match the interface and parameter types, not just the method name.

## 12. Diagnosing by Stage

| Symptom | Stage to Check First | What to Inspect |
| --- | --- | --- |
| Parameter name not found | Parameter context prep or binding | `@Param` names, property paths, names in XML |
| Parameter count mismatch | Final SQL and binding | Dynamic SQL, placeholders, parameter mappings, SQL-modifying plugins |
| Driver rejects type or null | Binding | TypeHandler, `jdbcType`, column type, and driver |
| SQL syntax error | Preparation or execution depending on driver | Final BoundSql, dynamic branches, database syntax |
| Query runs but fields are null | Result mapping | Aliases, resultMap, properties, auto-mapping, actual data |
| Wrong parent object or collection | Nested mapping | Identity keys, JOINs, duplicate column names, association/collection config |
| Very slow reading after SQL starts returning data | Reading and mapping | Row count, column count, driver, nested queries, object creation cost |
| No bind logs on subsequent call | Executor/cache path | Cache hit, execution branch, or plugin registration site |
| Write error only appears on commit | Batch or transaction boundary | Flush, batch results, driver error, database constraints |

The stage where an error is reported is the starting point for investigation, not always the original root cause. SQL corrupted by a plugin may only surface at binding; a result map triggering nested queries may make slowness appear during mapping.

## 13. Relationship to Transactions and Spring Boot

In standalone Java, handlers do their work inside the active SqlSession. The application must still open and close the session and decide commit/rollback appropriately.

When integrating Spring Boot via MyBatis-Spring, sessions and transactions are coordinated by the integration configuration. Handlers still perform execution and mapping, while services should establish transaction boundaries via Spring mechanisms instead of attempting to commit inside an interceptor.

An interceptor can be shared across many sessions and many requests. Therefore:

- Keep plugin configuration stable after initialization.
- Do not store a request's parameter object, statement, or ResultSet in shared fields.
- Do not close statements or ResultSets that the active MyBatis flow still needs.
- If attaching tracing context, manage context lifecycle via the application's appropriate mechanism.

Factories, sessions, and handlers live in different scopes. Knowing handlers operate close to JDBC does not mean they are the right place for business rules or transaction handling.

## 14. Practice to Recognize Responsibilities Accurately

### Practice 1: Dynamic SQL Changes Parameter Count

Call `findNames` twice under cache-controlled conditions:

1. With `categoryId` and without `minPrice`.
2. With both `categoryId` and `minPrice`.

Compare final SQL, placeholder counts, and binding order. The result should explain that dynamic branching modifies BoundSql before ParameterHandler assigns values.

### Practice 2: Intentional Binding Error

In a separate test project, rename a parameter in XML to a non-existent name. Observe the error, then restore the correct name.

Identify that the error belongs to the parameter-name contract, not result maps or returned data. Do not fix it by switching to `${...}`.

### Practice 3: Mapping Error

Change the alias of `unit_price` in the SELECT while keeping the old result map, then re-read data using a fresh database access.

Observe the result or exception under your active configuration. Then fix the alias/result map and check the concrete `price` value. The exercise should confirm the data is right, not just that "the query did not error."

### Practice 4: Comparing Timing Checkpoints

Use a dataset large enough to show differences among prepare, bind, and result processing. Record row counts and run conditions.

Do not add overlapping intervals together and do not rely on a single run for performance conclusions. If comparing a cache hit against a cache miss, note that the two paths may not go through the same handlers.

### Practice 5: Checking Batch or Cursor Branches

Pick an advanced branch:

- With batch, distinguish the moments of calling the Mapper, adding to batch, flushing, and committing.
- With Cursor, distinguish the moment of creating the Cursor from iterating through all results within valid resource scope.

The objective is to demonstrate why an ordinary list-query diagram is insufficient to explain every way MyBatis is used.

## 15. Self-Check Questions

1. Who decides whether an `<if>` branch is generated, and what information does ParameterHandler receive afterward?
2. Why does JavaBean property order not determine binding order?
3. When a TypeHandler converts an enum into a data code, how does that responsibility differ from StatementHandler?
4. Does using `resultType` bypass ResultSetHandler?
5. Why might a Mapper call not produce a prepare or bind event?
6. Why does prepare count not always equal SQL execution count?
7. Does timing `handleResultSets` measure the entire Cursor consumption duration?
8. Why does adding a `?` to SQL inside a plugin require considering both parameter mappings and cache keys?
9. How does ResultHandler differ from ResultSetHandler?
10. Why should business transaction commits not be placed inside a handler-timing interceptor?

The model to keep is: Executor coordinates the execution path; StatementHandler prepares and executes statements; ParameterHandler pushes values into JDBC; ResultSetHandler reads and maps output. Combining this model with SqlSession scope and transactions lets you test, tune, and diagnose MyBatis based on the exact stage having an issue.