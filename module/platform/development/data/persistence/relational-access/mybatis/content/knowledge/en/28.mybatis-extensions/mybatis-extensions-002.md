# Writing a Plugin with Interceptor

MyBatis lets an application explicitly write SQL and control parameter and result mapping. When you need to observe or add a shared behavior across many statements, duplicating code in each mapper becomes hard to maintain. The plugin mechanism solves that need by intercepting selected internal MyBatis calls through `Interceptor`.

In the **MyBatis Extensions** chapter of **MYBATIS**, this lesson builds a plugin that measures call duration at the `Executor` layer, registers it in XML configuration or Spring Boot, and then analyzes limitations with caching, batching, and multiple plugins operating together. The example leaves SQL, parameters, and results unchanged to focus on how to write an interceptor that adheres to the contract.

## 1. Where Do Plugins Sit in the Execution Flow?

A mapper call typically passes through the following layers:

```mermaid
flowchart LR
    A[Mapper or SqlSession] --> B[Executor]
    B --> C[StatementHandler]
    C --> D[ParameterHandler]
    C --> E[JDBC and database]
    E --> F[ResultSetHandler]
    F --> B
```

The diagram illustrates the roles of the components, not an exhaustive list of every execution branch. For example, on a cache hit, `Executor` may return a result without creating and executing a new JDBC statement.

MyBatis provides four main groups of extension points for plugins:

| Intercepted interface | Behavior scope | Example requirements |
|---|---|---|
| `Executor` | Executing queries, updates, coordinating cache and transactions | Measuring statement call duration, collecting metrics per mapper |
| `StatementHandler` | Preparing and executing JDBC statements | Observing prepare, query, or update steps at the statement layer |
| `ParameterHandler` | Binding parameters to `PreparedStatement` | Tracking parameter binding in a specialized integration |
| `ResultSetHandler` | Processing JDBC result sets and mapping results | Observing mapping cost or handling low-level results |

A plugin is not an arbitrary interceptor for any Java class. It does not automatically intercept controllers, services, or arbitrary methods on mapper interfaces. `@Signature` must point to the exact method of an interface that MyBatis actually passes through the plugin mechanism.

A `TypeHandler` remains more appropriate if the requirement is only converting a Java type to JDBC and back. A `resultMap` remains more appropriate if the requirement is only describing result mapping. Only use a plugin when the behavior genuinely needs to affect the shared execution flow.

## 2. Three Parts of an Interceptor

A typical plugin consists of:

1. `@Intercepts` and `@Signature` annotations describing the methods to intercept.
2. `intercept(Invocation invocation)` performing the additional behavior.
3. Registering the interceptor instance into the `Configuration` used by `SqlSessionFactory`.

Minimal structure:

```java
@Intercepts({
    @Signature(
        type = Executor.class,
        method = "update",
        args = {MappedStatement.class, Object.class}
    )
})
public final class ExampleInterceptor implements Interceptor {

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        // Behavior before the original call.
        Object result = invocation.proceed();
        // Behavior after the original call succeeds.
        return result;
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }
}
```

The corresponding imports belong to these packages:

```java
import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;
```

In MyBatis versions that provide a default implementation for `plugin`, overriding this method may be unnecessary. Declaring it explicitly in this lesson makes the object-wrapping step with `Plugin.wrap` clear.

### `@Signature` Must Match Both Method and Argument Types

A method name alone is not enough to identify an overload. For example, `Executor.query` has a four-argument overload and a six-argument overload. To intercept the four-argument call, the signature must match exactly:

```java
@Signature(
    type = Executor.class,
    method = "query",
    args = {
        MappedStatement.class,
        Object.class,
        RowBounds.class,
        ResultHandler.class
    }
)
```

Here, `RowBounds` and `ResultHandler` belong to `org.apache.ibatis.session`.

Use the interface types declared in the method; do not replace `Object.class` with an application-specific DTO class. The signature reflects the internal `Executor.query` method, not the business method on the mapper.

### What Information Does `Invocation` Contain?

| Member | Meaning |
|---|---|
| `invocation.getTarget()` | The next object in the invocation chain |
| `invocation.getMethod()` | The method being intercepted |
| `invocation.getArgs()` | The argument array of the current call |
| `invocation.proceed()` | Continues the call to the next wrapper or target object |

`getTarget()` may be a proxy from another plugin. Do not cast it to a concrete implementation just because the current environment happens to use that implementation.

## 3. Writing an Executor Timing Plugin

We want to record slow calls by statement ID, covering normal queries as well as insert, update, and delete commands going through `Executor.update`.

The following plugin has these characteristics:

- Forwards execution exactly once using `invocation.proceed()`.
- Returns the exact result provided by MyBatis.
- Measures elapsed time using `System.nanoTime()`.
- Records both successful calls and calls that throw errors.
- Does not log parameter values or returned data.

```java
package example.mybatis.plugin;

import java.util.Properties;
import java.util.concurrent.TimeUnit;
import java.util.logging.Level;
import java.util.logging.Logger;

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
public final class SlowStatementInterceptor implements Interceptor {

    private static final Logger LOGGER =
            Logger.getLogger(SlowStatementInterceptor.class.getName());

    // Configured once before SqlSessionFactory serves calls.
    private long thresholdMs = 100L;

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        MappedStatement statement =
                (MappedStatement) invocation.getArgs()[0];

        long startedAt = System.nanoTime();
        boolean completed = false;

        try {
            Object result = invocation.proceed();
            completed = true;
            return result;
        } finally {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedAt);

            if (elapsedMs >= thresholdMs) {
                LOGGER.log(
                        Level.WARNING,
                        "MyBatis call: statement={0}, method={1}, "
                                + "durationMs={2}, completed={3}",
                        new Object[] {
                            statement.getId(),
                            invocation.getMethod().getName(),
                            elapsedMs,
                            completed
                        });
            }
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        String configured = properties.getProperty("thresholdMs", "100");
        long parsed;

        try {
            parsed = Long.parseLong(configured.trim());
        } catch (NumberFormatException exception) {
            throw new IllegalArgumentException(
                    "thresholdMs must be a non-negative integer", exception);
        }

        if (parsed < 0) {
            throw new IllegalArgumentException(
                    "thresholdMs must be non-negative");
        }

        this.thresholdMs = parsed;
    }
}
```

`MappedStatement.getId()` usually looks like `example.persistence.UserMapper.findById`, which is enough to correlate the metric with the mapper statement. Logging only the ID avoids having to place the full SQL and parameters into the log of a basic observation plugin.

`completed=true` means the intercepted method returned normally. It does not mean the transaction has committed. For an update statement, commit may occur later; the transaction can still be rolled back by other logic.

### Why Place Timing Measurement in `finally`?

If you only measure after `proceed()`, a failed call will skip the recording block. `finally` ensures the measurement is still performed when lower layers throw an exception.

The plugin does not convert errors into fake results, swallow errors, or retry automatically. When adding logging or metric emission that could throw exceptions, ensure errors from the observation system do not mask the original cause. Do not perform synchronous network I/O on every SQL call just to emit a timing metric.

### Why `nanoTime` Instead of Wall-Clock Time?

The goal is to measure a duration. `System.nanoTime()` is suited for measuring elapsed time within the same JVM and is unaffected by system clock adjustments. The absolute value of `nanoTime()` is not a timestamp to store as date/time.

## 4. Registering the Plugin via XML Configuration

If the application uses `mybatis-config.xml`, add the plugin under `<plugins>`:

```xml
<plugins>
    <plugin interceptor="example.mybatis.plugin.SlowStatementInterceptor">
        <property name="thresholdMs" value="200"/>
    </plugin>
</plugins>
```

This is a fragment inside `<configuration>`. When placing it into the full file, position `<plugins>` in the element order required by MyBatis configuration, before `<environments>` and `<mappers>` if those sections are present.

With this registration method, MyBatis instantiates the interceptor and passes the XML properties via `setProperties`. Therefore, the value `200` becomes the 200 ms threshold before calls are processed.

Items to verify:

- Is the interceptor class name accurate and on the classpath?
- Is `SqlSessionFactory` reading this exact configuration file?
- Is a different factory being used for the mapper you want to observe?
- Was the plugin accidentally registered again through another mechanism?

An `@Intercepts` annotation alone does not register a plugin into any `SqlSessionFactory`.

## 5. Registering in Spring Boot

With MyBatis Spring Boot Starter using auto-configuration, you can provide an `Interceptor` bean:

```java
package example.config;

import java.util.Properties;

import example.mybatis.plugin.SlowStatementInterceptor;
import org.apache.ibatis.plugin.Interceptor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MyBatisPluginConfiguration {

    @Bean
    public Interceptor slowStatementInterceptor() {
        SlowStatementInterceptor interceptor =
                new SlowStatementInterceptor();

        Properties properties = new Properties();
        properties.setProperty("thresholdMs", "200");
        interceptor.setProperties(properties);

        return interceptor;
    }
}
```

The starter collects interceptor beans to configure the factory it creates automatically. In the example, `setProperties` is called explicitly: an ordinary Spring bean does not automatically receive XML plugin `<property>` elements if the application does not use that XML mechanism.

If the application declares `SqlSessionFactoryBean` itself, configures multiple datasources, or replaces auto-configuration, you must attach the plugin to the right factory. For a manually configured factory, the API typically used is:

```java
factoryBean.setPlugins(slowStatementInterceptor);
```

Do not register the same plugin via XML, via a bean, and then manually attach it to the same factory. When a behavior is applied twice, logs may duplicate, measurements may nest, or SQL may be transformed multiple times if the plugin modifies SQL.

With multiple datasources, identify which `SqlSessionFactory` a mapper is bound to before concluding that the interceptor is not running.

## 6. Understanding What Is Actually Being Measured

The duration in the example is the execution time of the intercepted `Executor` method. It may include work across several underlying layers and is not synonymous with pure database SQL execution time.

| Scenario | Meaning of measurement |
|---|---|
| Query actually hitting the database | May include statement preparation, binding, JDBC, reading, and result mapping |
| Cache hit at the Executor layer | May return quickly without creating a new JDBC statement |
| Normal update | Measures the update call; does not confirm transaction commit |
| `ExecutorType.BATCH` | Update call may only queue the command into the batch; actual execution still depends on flush |
| Cursor query | Example does not register `queryCursor`, so it does not cover that call path |

With batching, do not interpret the return value of `Executor.update` as the number of immediately updated rows. A batch executor may return an internal marker value; actual update counts are collected when the batch is flushed.

If the goal is to measure batch flush cost, design an additional signature for the corresponding method and clearly distinguish that metric from the update metric. If the goal is to measure JDBC statement preparation time, you can intercept `StatementHandler.prepare(Connection, Integer)`, though that measurement only reflects the prepare step.

If you want to measure the full cursor consumption process, measuring only the cursor creation method is insufficient. Row reading may occur after that method has already returned.

## 7. Overloads and Proxy Limitations

### 7.1 Four-Argument vs. Six-Argument `query`

The example registers the four-argument overload, matching a normal query call path from `SqlSession` down to `Executor`. Another plugin or a custom integration might call the six-argument overload with a prepared `CacheKey` and `BoundSql`.

The six-argument signature looks like this:

```java
@Signature(
    type = Executor.class,
    method = "query",
    args = {
        MappedStatement.class,
        Object.class,
        RowBounds.class,
        ResultHandler.class,
        CacheKey.class,
        BoundSql.class
    }
)
```

`CacheKey` belongs to `org.apache.ibatis.cache`; `BoundSql` belongs to `org.apache.ibatis.mapping`.

Do not infer that registering both overloads guarantees two log entries for every query. That depends on whether the call path passes through the proxy. Conversely, do not treat the four-argument signature as absolute coverage for every integration.

### 7.2 Self-Invocation Does Not Automatically Pass Back Through the Proxy

The plugin mechanism uses a proxy at the object boundary. If an implementation calls another method on itself, that internal call does not automatically pass through the outer proxy.

Conceptual example:

```text
Caller -> proxy.query(4 args) -> target.query(4 args)
                                       |
                                       +-> this.query(6 args)
```

The `this.query(...)` branch does not automatically become a proxied call. Understanding this limitation explains why a valid signature might still not produce logs on the observed call path.

Do not re-invoke `Executor.query` through an arbitrary proxy just to “catch all” overloads. Doing so can cause recursion, double counting, or altered execution behavior.

## 8. Multiple Plugins and Execution Order

Suppose two plugins A and B both wrap the same target, and MyBatis registers them in order A then B. Under standard `Plugin.wrap`, B becomes the outer wrapper:

```text
On call:   B before -> A before -> target
On return: target -> A after -> B after
```

Therefore, the duration measured by B may include A's overhead. If A transforms SQL, B may observe different state depending on where it reads the information and when `proceed()` is called.

This rule only applies when both actually wrap the same target and intercept the relevant method. Two plugins acting on different interfaces are also affected by internal call paths between layers.

When integrating pagination plugins, tenant plugins, observation plugins, or third-party library plugins, determine:

1. Which interfaces and overloads do they intercept?
2. Do they alter SQL, parameters, cache keys, or results?
3. Do they forward once, skip, or make additional calls?
4. What is the actual order inside `Configuration`?

In Spring Boot, do not rely on the source-file order of `@Bean` methods to deduce the final order. Inspect the bean ordering mechanism and the actual interceptor list of the factory the application creates.

## 9. Shared State and Concurrency Safety

A single interceptor instance in `Configuration` can be used concurrently by many sessions and threads. Therefore, per-invocation data must be kept in local variables.

Incorrect example:

```java
private long startedAt;
private Object currentParameter;

public Object intercept(Invocation invocation) throws Throwable {
    startedAt = System.nanoTime();
    currentParameter = invocation.getArgs()[1];
    return invocation.proceed();
}
```

Two threads can overwrite each other's start time and parameters. Besides incorrect measurements, keeping parameter objects in fields can also prolong object lifetimes unnecessarily.

The example in this lesson only keeps the `thresholdMs` configuration in a field and configures it before serving queries. If runtime reconfiguration is needed, you must design a thread-safe publication mechanism rather than calling setters arbitrarily.

If using `ThreadLocal` for query context, always clean it up in `finally`. For a simple timing plugin, local variables are sufficient and `ThreadLocal` is unnecessary.

## 10. Testing the Plugin Through a Proxy

Testing `intercept(...)` directly can check part of the logic, but it does not prove `@Signature` and `Plugin.wrap` work together properly. A small test should create a real proxy for a mock target, invoke the intercepted method, and verify that results or exceptions are preserved.

JUnit 5 and Mockito example:

```java
package example.mybatis.plugin;

import java.sql.SQLException;

import org.apache.ibatis.builder.StaticSqlSource;
import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.SqlCommandType;
import org.apache.ibatis.session.Configuration;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class SlowStatementInterceptorTest {

    @Test
    void preservesResultAndCallsTargetOnce() throws SQLException {
        Executor target = mock(Executor.class);
        MappedStatement statement = updateStatement();
        when(target.update(statement, null)).thenReturn(3);

        SlowStatementInterceptor interceptor =
                new SlowStatementInterceptor();
        Executor proxy = (Executor) interceptor.plugin(target);

        assertEquals(3, proxy.update(statement, null));
        verify(target, times(1)).update(statement, null);
    }

    @Test
    void preservesOriginalFailure() throws SQLException {
        Executor target = mock(Executor.class);
        MappedStatement statement = updateStatement();
        SQLException original = new SQLException("database unavailable");
        when(target.update(statement, null)).thenThrow(original);

        SlowStatementInterceptor interceptor =
                new SlowStatementInterceptor();
        Executor proxy = (Executor) interceptor.plugin(target);

        SQLException actual = assertThrows(
                SQLException.class,
                () -> proxy.update(statement, null));

        assertSame(original, actual);
        verify(target, times(1)).update(statement, null);
    }

    private static MappedStatement updateStatement() {
        Configuration configuration = new Configuration();
        StaticSqlSource sqlSource = new StaticSqlSource(
                configuration,
                "UPDATE app_user SET status = 'ACTIVE' WHERE id = 1");

        return new MappedStatement.Builder(
                configuration,
                "example.persistence.UserMapper.activate",
                sqlSource,
                SqlCommandType.UPDATE)
                .build();
    }
}
```

These tests do not connect to a database. They verify the proxy wrapper behavior for an `Executor.update` method: forwarding once, returning the exact result, and not replacing the original exception.

You must add integration tests in the application to confirm things a mock target cannot prove:

- Is the plugin registered in the right `SqlSessionFactory`?
- Do real queries pass through the registered signature?
- Are cache hits or batching interpreted accurately in the metrics?
- Do other plugins alter the order or call path?

For performance measurements, avoid tests that assert an SQL call must be slower than a tiny number of milliseconds. Such results easily depend on machine load and do not directly verify the interceptor contract.

## 11. When a Plugin Intends to Modify SQL

Measuring duration only reads metadata. Modifying SQL is far more complex because the final SQL must stay consistent with parameter binding information, caching, and the execution mechanism.

Involved components include:

- The actual SQL string inside `BoundSql`.
- The `ParameterMapping` list and placeholder order.
- The parameter object and additional parameters, such as variables generated by `foreach`.
- `MappedStatement` and result or command-type information when replaced.
- The cache key if the modification alters the queried dataset.

Simply appending `AND tenant_id = ?` to SQL without adding the corresponding binding mechanism can cause parameter count mismatches. Changing SQL while keeping a cache key that does not reflect the new condition can cause the cache to return data incompatible with the transformed query.

Do not treat `MappedStatement` and shared configuration as temporary per-request SQL storage. These objects can be used concurrently by multiple threads. If a task requires replacing metadata, you must design replacement objects with the right scope and preserve necessary properties.

In addition, `BoundSql` does not provide a public SQL setter for string modification to be treated as a trivial default operation. Techniques relying on reflection or internal structures must be evaluated against the MyBatis version and other plugins.

For ordinary dynamic SQL needs, prefer built-in XML capabilities, annotation providers, or an appropriate SQL generation mechanism. A plugin should only take on shared transformation once the interception point and invariants to preserve have been clearly identified.

## 12. Diagnosing When a Plugin Does Not Run or Runs Incorrectly

| Symptom | Cause to inspect | Verification direction |
|---|---|---|
| No logs | Not registered, wrong factory, or threshold not met | Inspect factory interceptors, temporarily set threshold to 0 in tests |
| Queries run but expected logs are missing | Wrong overload or different path such as cursor | Match declared signature against actual call path |
| Duplicate logs | Registered twice or multiple wrappers intercepting the same call | Check XML, beans, and manual factory configuration |
| Metric does not match database time | Measuring Executor, caching, or mapping overhead | Document metric scope clearly, compare against JDBC timing when needed |
| Batch update is fast but flush is slow | Measuring batch queuing step | Also observe flush step and batch results |
| Errors after adding plugin | Invalid signature, casting target, or returning wrong result | Reduce plugin to simple pass-through returning original result |
| Cross-request data interference | Storing per-call state in fields or uncleaned ThreadLocal | Use local variables, verify state lifecycle |

Do not catch all exceptions and return `null` to make a plugin “stable”. A mapper may expect a list, an integer, or a specific object; returning the wrong type or value only shifts the failure to a harder-to-diagnose location.

When designing an interceptor, determine upfront **which methods are intercepted, which calls actually traverse the proxy, and which behaviors must be preserved**. For the observation plugin in this lesson, the most important contract is forwarding once, preserving results and exceptions, and interpreting measurements accurately for the observed layer.
