# Interception Points: Executor, StatementHandler, ParameterHandler, and ResultSetHandler

MyBatis lets Java applications explicitly write SQL and map data through Mappers, `SqlSession`, `resultMap`, and `TypeHandler`. When shared behavior such as timing, query tracing, or controlling a JDBC processing step is needed, MyBatis provides a plugin mechanism built on `Interceptor`.

A plugin does not sit on every line of execution. It wraps selected method calls across four interfaces: `Executor`, `StatementHandler`, `ParameterHandler`, and `ResultSetHandler`. Choosing the right interface determines what the plugin can observe, the overhead it introduces, and which guarantees must be preserved.

This lesson focuses on these four interception points in MyBatis 3, how to declare method signatures, limits imposed by proxies and caching, and how to pick the right extension point.

## 1. Viewing a Query Through Its Layers

Consider the following Mapper call:

```java
List<OrderSummary> findByCustomerId(@Param("customerId") long customerId);
```

```xml
<select id="findByCustomerId" resultType="com.example.OrderSummary">
  SELECT id, total_amount, created_at
  FROM orders
  WHERE customer_id = #{customerId}
  ORDER BY created_at DESC, id DESC
</select>
```

For a query that needs to access the database, the processing flow can be visualized as follows:

```mermaid
sequenceDiagram
    participant M as Mapper / SqlSession
    participant E as Executor
    participant S as StatementHandler
    participant P as ParameterHandler
    participant DB as JDBC / Database
    participant R as ResultSetHandler
    M->>E: query(mappedStatement, parameter, ...)
    E->>E: Handle cache and choose execution strategy
    E->>S: prepare(connection, timeout) when a new Statement is needed
    S->>DB: Create Statement / PreparedStatement
    E->>S: parameterize(statement)
    S->>P: setParameters(preparedStatement)
    P->>DB: Bind values into ? placeholders
    E->>S: query(statement, resultHandler)
    S->>DB: Execute SQL
    S->>R: handleResultSets(statement)
    R->>DB: Read ResultSet
    R-->>S: Mapped results
    S-->>E: Query results
    E-->>M: Results
```

This is a conceptual diagram, not a promise that every Mapper call executes every step. A cache hit may end at `Executor`; a reused statement may skip `prepare`; batching may only queue commands without executing at the database yet. Cursors also read results differently from eagerly loaded lists.

| Interception point | Primary question it answers | Data available through the interface |
|---|---|---|
| `Executor` | Which operation is MyBatis performing? | `MappedStatement`, parameter object, `RowBounds`, `ResultHandler`; some overloads include `CacheKey` and `BoundSql` |
| `StatementHandler` | How will the JDBC statement be prepared and executed? | `BoundSql`, the statement, and arguments of the invoked method |
| `ParameterHandler` | How are Java values attached to JDBC? | Parameter object and `PreparedStatement` when calling `setParameters` |
| `ResultSetHandler` | How are JDBC results converted back to Java? | `Statement` or `CallableStatement` depending on the method; returned result after mapping |

Data in this table does not always reside in `invocation.getArgs()`. For example, `StatementHandler.getBoundSql()` is an interface method, while `ParameterHandler.setParameters(...)` only receives `PreparedStatement`.

## 2. Plugins Work via Proxies and Exact Signatures

An interceptor implements the following interface:

```java
public interface Interceptor {
    Object intercept(Invocation invocation) throws Throwable;
    // MyBatis 3 includes helper methods for plugin wrapping and properties.
}
```

Interception metadata is declared using `@Intercepts` and `@Signature`:

```java
@Intercepts({
    @Signature(
        type = ParameterHandler.class,
        method = "setParameters",
        args = {PreparedStatement.class}
    )
})
```

`type`, method name, and parameter type list must match the method on the MyBatis interface exactly. `Integer.class` differs from `int.class`; `PreparedStatement.class` differs from `Statement.class`; the four-argument overload differs from the six-argument overload.

MyBatis applies the plugin chain when creating execution-supporting objects. `Plugin.wrap(target, interceptor)` uses a proxy to route matching calls into `intercept(...)`. Inside the interceptor:

- `invocation.getTarget()` is the object wrapped by the current proxy; that object may itself be another proxy.
- `invocation.getMethod()` describes the method being invoked.
- `invocation.getArgs()` contains the arguments of that specific method; methods without parameters may not have a useful argument array.
- `invocation.proceed()` continues the call chain and returns the result of the underlying method.

A typical observation interceptor calls `proceed()` exactly once and returns the original result. Calling it twice can re-execute a write statement; skipping this call can drop the operation. Only actively replace results or block execution when that is the explicit contract designed for the plugin.

### Important Limitation: Only Calls Passing Through the Proxy Are Intercepted

An object calling another method directly on itself does not automatically route around through the proxy. Therefore, declaring interception on an overload does not mean the plugin will observe every time that overload runs internally inside the object.

Similarly, `Executor` calling an internal method or a JDBC object does not turn that method into an extension point. `Connection`, `PreparedStatement`, and `ResultSet` do not automatically become targets of the MyBatis plugin mechanism merely because they appear during execution.

## 3. Executor: Observing Operations and Coordinating Execution

`Executor` is the right point when behavior needs to be tied to a mapped statement, such as `com.example.OrderMapper.findByCustomerId`.

Commonly encountered signatures:

```java
int update(MappedStatement ms, Object parameter);

<E> List<E> query(
    MappedStatement ms,
    Object parameter,
    RowBounds rowBounds,
    ResultHandler resultHandler
);

<E> List<E> query(
    MappedStatement ms,
    Object parameter,
    RowBounds rowBounds,
    ResultHandler resultHandler,
    CacheKey cacheKey,
    BoundSql boundSql
);

<E> Cursor<E> queryCursor(
    MappedStatement ms,
    Object parameter,
    RowBounds rowBounds
);

List<BatchResult> flushStatements();
```

The signatures in this lesson are key examples, not a full list of every method on each interface. When implementing, inspect the interfaces in the exact MyBatis dependency version your project uses.

### 3.1. Why Does `update` Also Apply to INSERT and DELETE?

At the `Executor` layer, the `update(...)` method serves data-writing mapped statements, including `INSERT`, `UPDATE`, and `DELETE`. To classify them, use `MappedStatement.getSqlCommandType()`; do not guess from Mapper method names or SQL string prefixes.

`MappedStatement.getId()` provides a stable identifier for metrics and logs. This identifier is usually more useful than raw SQL text, since dynamic SQL has many variations and can cause metric label cardinality to explode.

### 3.2. The Two `query` Overloads Are Not Interchangeable

The standard call path from `SqlSession` uses the four-parameter `query(...)`. During processing, the executor may build `BoundSql`, compute `CacheKey`, and invoke the six-parameter overload via a self-call.

When internal calls bypass the proxy, a plugin intercepting only the six-parameter overload can miss queries originating from Mappers. Conversely, registering both overloads does not guarantee a single event per query under every plugin configuration. Another plugin might deliberately forward to an overload through the proxy.

Therefore:

1. Register the signature matching the entry path you need to track.
2. Test the real call path with the installed version and plugins.
3. If you need to count one logical operation once, define a correlation or call-depth mechanism; do not assume interceptor invocation count always equals Mapper call count.

### 3.3. Implications When Caching Is Active

An `Executor.query(...)` plugin can observe queries served from local cache or second-level cache when the incoming call goes through the proxy. However, `StatementHandler`, `ParameterHandler`, and `ResultSetHandler` are only created or invoked when execution actually reaches those respective steps.

Consequently, a metric at `Executor` typically measures time spent serving the operation at the MyBatis layer, including cache handling, JDBC access, and result mapping when present. It does not by itself prove that SQL was sent to the database.

### 3.4. Batching Changes How Results Should Be Interpreted

With `ExecutorType.BATCH`, `update(...)` may only append a command to the batch. The return value at this step should not be interpreted as the actual updated row count. Batch execution results appear upon flush; JDBC errors may also only arise at flush or commit.

A plugin measuring batch writes needs to distinguish:

- Queuing time.
- Flush time.
- `BatchResult` outcomes after flush.
- Transaction commit or rollback boundaries.

Intercepting `update(...)` and immediately logging “successfully saved N rows” can produce misleading reports.

## 4. StatementHandler: Working with SQL and Physical Statements

`StatementHandler` orchestrates preparing statements, binding parameters, and executing via JDBC. Representative signatures include:

```java
Statement prepare(Connection connection, Integer transactionTimeout);
void parameterize(Statement statement);
void batch(Statement statement);
int update(Statement statement);
<E> List<E> query(Statement statement, ResultHandler resultHandler);
<E> Cursor<E> queryCursor(Statement statement);
BoundSql getBoundSql();
```

### 4.1. `prepare` Observes Statement Creation Time

`prepare(...)` runs when a new statement needs to be prepared. It fits tracking preparation time or checking a statement-related condition. It is not a reliable counter for SQL execution counts, because an executor can reuse statements.

The second argument is `Integer` and represents the transaction timeout passed into preparation. If a plugin adjusts timeout on a JDBC statement, it must respect statement configuration and remaining transaction time. Increasing timeout arbitrarily can break transaction-management expectations.

### 4.2. `query` and `update` Wrap Execution and Result Processing

Intercepting `StatementHandler.query(...)` is closer to JDBC work than intercepting `Executor.query(...)`. Even so, its duration typically includes both JDBC execution and reading/mapping results before returning. Avoid labeling this metric “pure database time”.

If you need to isolate JDBC timing independently of MyBatis, instrumentation at the `DataSource` or driver layer may be more suitable. Even when measuring at JDBC, clearly interpret network wait time and when the driver actually fetches data.

### 4.3. `BoundSql` Is SQL After Dynamic SQL Construction

You can obtain `BoundSql` through the interface:

```java
StatementHandler handler = (StatementHandler) invocation.getTarget();
BoundSql boundSql = handler.getBoundSql();
String sql = boundSql.getSql();
List<ParameterMapping> mappings = boundSql.getParameterMappings();
```

`BoundSql.getSql()` typically contains `?` placeholders for bound parameters. It is not a value-substituted SQL string ready to re-run verbatim. Parameters from `${...}` are interpolated directly during SQL construction, so logging `BoundSql` verbatim can still expose sensitive data or secrets.

`ParameterMapping` describes the order and binding rules of parameters. `BoundSql` also holds additional parameters, such as variables generated by `<foreach>` or `<bind>`. Copying `BoundSql` while forgetting these easily causes dynamic queries to fail.

### 4.4. Risks of Modifying SQL Too Late

By the time `StatementHandler.prepare(...)` is called, the executor may already have computed `CacheKey` from SQL, parameters, and other components. If a plugin modifies SQL here while the old cache key remains in use, two queries with different meanings can be treated as identical.

For example, SQL has a `tenant_id` condition added at statement preparation, yet the cache key does not distinguish tenants. A cached result could be reused before the statement-preparation plugin even runs. This is a severe bug if data is partitioned by tenant or access rights.

The design rule is that any data changing query meaning must be reflected consistently before or during cache identity determination. Disabling second-level cache does not automatically solve local cache. For clear business conditions, expressing the condition in Mapper SQL and parameters from the start is usually easier to verify.

If an SQL-transforming plugin is unavoidable, design SQL, `ParameterMapping`, additional parameters, `CacheKey`, pagination, and every cache-hit path together. Successfully editing the SQL string is not enough to conclude the plugin is correct.

## 5. ParameterHandler: The JDBC Parameter Binding Boundary

`ParameterHandler` has two fundamental methods:

```java
Object getParameterObject();
void setParameters(PreparedStatement preparedStatement);
```

In `DefaultParameterHandler`, parameter binding relies on `ParameterMapping`, the parameter object, additional parameters, and corresponding `TypeHandler`s. `CallableStatement` is a subtype of `PreparedStatement`, though OUT parameters follow separate handling rules.

### 5.1. Suitable for Observing a Binding Pass

Intercepting `setParameters(...)` lets you know when MyBatis is binding parameters for a statement and lets you measure binding time. It does not by itself provide a list of all resolved values solely from the method argument, since that argument is the JDBC statement.

`getParameterObject()` also does not always return a business POJO. It can be:

- A single value such as `Long`.
- A DTO.
- A parameter map created by `@Param`.
- A structure containing lists, collections, or multiple parameters.

Blindly reading a property like `parameterObject.customerId` in a shared plugin will fail across many Mapper shapes. Observing values requires complete parameter resolution design and masking rules; never use string concatenation to fabricate an imaginary value-substituted SQL string.

### 5.2. When to Use `TypeHandler`?

If the requirement is converting one kind of value between Java and JDBC, such as business enums, JSON, or custom identifiers, `TypeHandler` is usually the more direct extension point. `ParameterHandler` handles the entire binding pass of a statement; `TypeHandler` handles the read or write convention of a single value.

| Requirement | Usually suitable extension point |
|---|---|
| Measuring full binding pass duration | `ParameterHandler.setParameters` plugin |
| Converting a Java enum into a column code | `TypeHandler` |
| Reading JSON from a column into a Java type | `TypeHandler` with mapping config |
| Adding tenant data filter condition | SQL and parameter design; if using a plugin, must also handle caching |
| Validating business data constraints | Business layer or validation before Mapper |

A plugin modifying parameters at binding time can also skew cache identity if the executed value differs from the value used to compute the cache key. Transforming or encrypting data is more than calling a different JDBC setter; you must define data conventions, queryability, and how the cache sees that value.

## 6. ResultSetHandler: From JDBC to Java Objects

Key signatures:

```java
<E> List<E> handleResultSets(Statement statement);
<E> Cursor<E> handleCursorResultSets(Statement statement);
void handleOutputParameters(CallableStatement callableStatement);
```

`ResultSetHandler` handles reading results according to `resultMap`, auto-mapping, constructor mapping, associations, collections, and associated `TypeHandler`s.

### 6.1. Acting After `proceed` on Mapped Results

For standard list-returning queries, an interceptor can call `proceed()` and then inspect mapped results. Measuring time at `handleResultSets(...)` focuses closer on reading and mapping than at `Executor`, though it may still include driver fetch round-trips, nested queries, and other mapping-triggered work.

Avoid mutating result objects just for presentation, such as formatting monetary amounts into currency-prefixed strings. Doing so makes return types and cache behavior unpredictable. Keep data conventions in Mappers and convert to presentation DTOs at the appropriate layer.

### 6.2. `ResultHandler` Changes How Results Are Collected

If the caller provides a `ResultHandler`, objects may be handed to the callback during reading. The list size returned by `handleResultSets(...)` does not necessarily reflect the number of objects processed via the callback.

Therefore, do not use `((List<?>) result).size()` as the universal counter for all queries. Clarify whether the metric you want is JDBC rows, parent objects after `resultMap` merging, callback invocations, or elements returned to the Mapper. Those counts can differ.

### 6.3. Cursors Read Data Lazily

`handleCursorResultSets(...)` returns a `Cursor`, while reading and mapping can continue as the caller iterates the cursor. Cursor creation time is not total result consumption time.

A plugin must not drain the cursor just to count or log rows, as that breaks streaming behavior and can consume data before the caller sees it. If full lifecycle tracking is required, design a cursor wrapper that preserves iteration, resource closing, and error handling contracts.

### 6.4. Stored Procedures and OUT Parameters

`handleOutputParameters(CallableStatement)` processes stored procedure output parameters according to parameter mapping configuration. Intercepting only `handleResultSets(...)` will not adequately cover results returned through OUT parameters.

When a procedure produces both result sets and OUT parameters, clarify which data to observe and at what point. Do not assume a stored procedure call yields only a single result list.

## 7. Example Timing Plugin at `Executor`

The following example targets Java 17+ and uses `System.Logger` to avoid adding an external logging dependency. It tracks standard queries and write operations at the `Executor` entry point without logging SQL content or parameter values.

```java
package com.example.mybatis;

import java.util.Properties;

import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;
import org.apache.ibatis.session.ResultHandler;
import org.apache.ibatis.session.RowBounds;

@Intercepts({
    @Signature(
        type = Executor.class,
        method = "query",
        args = {
            MappedStatement.class,
            Object.class,
            RowBounds.class,
            ResultHandler.class
        }
    ),
    @Signature(
        type = Executor.class,
        method = "update",
        args = {MappedStatement.class, Object.class}
    )
})
public final class ExecutorTimingInterceptor implements Interceptor {
    private static final System.Logger LOGGER =
        System.getLogger(ExecutorTimingInterceptor.class.getName());

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        MappedStatement ms = (MappedStatement) invocation.getArgs()[0];
        String operation = invocation.getMethod().getName();
        long startedAt = System.nanoTime();
        boolean succeeded = false;

        try {
            Object result = invocation.proceed();
            succeeded = true;
            return result;
        } finally {
            double elapsedMs =
                (System.nanoTime() - startedAt) / 1_000_000.0;

            // Do not let observation errors replace SQL results or errors.
            try {
                LOGGER.log(
                    System.Logger.Level.DEBUG,
                    "mapper=" + ms.getId()
                        + ", operation=" + operation
                        + ", command=" + ms.getSqlCommandType()
                        + ", succeeded=" + succeeded
                        + ", elapsedMs=" + elapsedMs
                );
            } catch (RuntimeException loggingFailure) {
                // Production applications need a dedicated logging-failure monitoring policy.
            }
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        // This example does not use external configuration.
    }
}
```

Registration in plain MyBatis configuration:

```xml
<configuration>
  <plugins>
    <plugin interceptor="com.example.mybatis.ExecutorTimingInterceptor"/>
  </plugins>
</configuration>
```

With a Spring Boot integration supporting collection of `Interceptor` beans, you can declare the corresponding bean in application configuration. When manually constructing multiple `SqlSessionFactory` instances, verify the interceptor is attached to the right factory. Avoid unintentionally registering the same logical instance via both XML and Java configuration, as that can create two proxy layers and two log entries per call.

Intentional limitations of this example:

- Intercepts only the four-parameter `query` overload and `update`; does not claim to cover cursors, flushes, commits, or every overload.
- `succeeded=true` means the intercepted call returned normally. It does not prove the transaction committed; with batching, SQL may not have executed yet.
- Duration includes MyBatis-layer work inside the call, which may involve cache hits, reading, and result mapping.
- Measuring does not change SQL, parameters, result types, or the number of `proceed()` calls.

## 8. Plugin Ordering and Shared State

Suppose MyBatis applies plugin A and then plugin B to the same target:

```text
B(A(target))
```

When a call is intercepted by both plugins, the sequence is:

```text
B before → A before → target → A after → B after
```

The plugin applied later normally sits outside the earlier one. Thus, the duration measured by B may include A's work; data B observes before `proceed()` may differ from what A observes after a plugin transforms parameters.

When using Spring Boot or an integration framework, verify the actual order in which interceptors are added to `Configuration`, not merely the source order of classes.

An interceptor is typically shared across many sessions and threads. Do not store `MappedStatement`, current request parameters, start timestamps, or the current tenant in mutable fields of the interceptor. Use local variables per invocation; shared configuration should be immutable or properly synchronized. If using `ThreadLocal`, always clean it up in `finally` and carefully evaluate context propagation across threads or asynchronous tasks.

## 9. Choosing an Interception Point by Requirement

| Requirement | Starting point | What to verify |
|---|---|---|
| Measuring duration of a list-returning Mapper call | `Executor.query` | Cache hits, nested queries, overloads, transactions |
| Tracking INSERT/UPDATE/DELETE | `Executor.update` | Command type and batch executor |
| Tracking JDBC statement preparation | `StatementHandler.prepare` | Reused statements may skip this step |
| Observing SQL built from dynamic XML | `StatementHandler.getBoundSql` in an appropriate hook | Do not treat SQL containing `?` as value-substituted SQL |
| Measuring parameter binding pass | `ParameterHandler.setParameters` | Multi-shaped parameters and sensitive data |
| Tracking list reading and mapping | `ResultSetHandler.handleResultSets` | `ResultHandler`, multi-row `resultMap` merging, nested queries |
| Tracking streaming queries | `queryCursor` paths and cursor lifecycle | Creation time differs from full consumption time |
| Tracking OUT parameters | `ResultSetHandler.handleOutputParameters` | `CallableStatement` setup and parameter mapping |
| Converting a single column's type | `TypeHandler` | Both write and read conventions |

A behavior may require multiple interception points, yet metrics from multiple layers should not be summed directly into a total duration. Measurement intervals typically overlap; summing them directly double-counts.

## 10. Scenarios to Verify Before Production Use

A plugin that works on a simple SELECT can still fail along other paths. Your verification suite should stem from the plugin's contract:

1. **Cache:** Run the same query within a session, across sessions with second-level cache, and after changing data or context that alters results. Verify both results and hook invocation counts.
2. **Dynamic SQL:** Test `<if>`, `<foreach>`, `<bind>`, empty collections, and null parameters if the plugin touches SQL or binding.
3. **Executor types:** Test SIMPLE, REUSE, or BATCH matching application settings; distinguish batch queuing from flush.
4. **Result shapes:** Test lists, DTOs merged from multiple rows, `ResultHandler`, cursors, and stored procedures if covered by the plugin's scope.
5. **Errors and transactions:** Test JDBC errors, type conversion errors, rollbacks, and logging failures. An observation plugin must never auto-commit, auto-rollback, or mask root errors.
6. **Multiple plugins:** Check invocation counts and ordering when combined with pagination, tracing, or SQL transformation.
7. **Concurrency:** Verify concurrent calls across threads do not mix parameters, tenants, or timing measurements.

If the goal is observation, an essential criterion is that business results and transaction behavior maintain the exact contract when the plugin is enabled. If the goal is query transformation, the contract must specify the exact change and the caching, parameter, and pagination paths it must keep consistent.

## 11. Core Principles to Keep

`Executor` sees operations at the MyBatis layer; `StatementHandler` sees JDBC preparation and execution; `ParameterHandler` handles binding passes; `ResultSetHandler` handles results and mapping. No single point inherently covers caching, batching, cursors, and every result type.

Choose interception points by the data and timing actually needed, declare accurate method signatures, preserve the `proceed()` contract, and verify call paths through the proxy. When changing SQL or parameters, always examine cache identity and binding together; when timing, name metrics accurately for the work inside the measured interval.
