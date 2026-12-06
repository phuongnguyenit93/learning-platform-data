# Declaring `@Intercepts` and `@Signature`

When writing a plugin for MyBatis, implementing `Interceptor` only provides the processing logic. MyBatis also needs to know **which method, on which interface, and with which parameter list** the plugin wants to intercept. The two annotations `@Intercepts` and `@Signature` describe that exact interception point.

In a Java application explicitly writing SQL with MyBatis, misdeclaring a single parameter type can prevent the plugin from initializing; choosing the right method at the wrong layer can cause collected data not to reflect what needs to be observed. Therefore, learning these two annotations must go hand in hand with method matching mechanics, proxy boundaries, and verifying an actual call path.

## 1. Learning Objectives

After this lesson, you will be able to:

- Write one or more `@Signature` annotations inside `@Intercepts`.
- Choose the appropriate interface and overload for your interception goal.
- Distinguish declaring an interception point from registering a plugin in MyBatis.
- Explain why a valid signature might still not be invoked in a specific flow.
- Diagnose errors involving method names, parameter types, overloads, and internal calls.

This lesson focuses on the interception declaration contract. Examples use timing measurement to keep the execution flow clear; they do not modify SQL, alter parameters, or add security mechanisms inside the interceptor.

## 2. A Minimal Declaration

Suppose we need to track write operations executed by `Executor`:

```java
@Intercepts({
    @Signature(
        type = Executor.class,
        method = "update",
        args = {MappedStatement.class, Object.class}
    )
})
public class WriteTimingInterceptor implements Interceptor {
    // Implementation will be added below.
}
```

Read this declaration as:

> Intercept calls to `Executor.update(MappedStatement, Object)` when that call passes through the proxy created by the plugin.

At the `Executor` layer, the name `update` is the entry point for `INSERT`, `UPDATE`, and `DELETE` mapper statements alike. It does not mean only SQL starting with the `UPDATE` keyword.

`@Intercepts` is placed on the **class implementing `Interceptor`**. Inside it is an array of `@Signature` annotations. Each `@Signature` describes one distinct method signature.

```text
@Intercepts
    ├── @Signature: Executor.update(MappedStatement, Object)
    └── @Signature: Executor.query(MappedStatement, Object, RowBounds, ResultHandler)
```

Do not place `@Intercepts` on a mapper interface or on individual mapper methods expecting the plugin to activate automatically. Mappers declare business operations; plugin signatures in this lesson target the infrastructure interfaces supported by MyBatis.

## 3. Meaning of the Three Attributes in `@Signature`

| Attribute | Meaning | Example |
|---|---|---|
| `type` | Interface containing the method to intercept | `Executor.class` |
| `method` | Java method name on that interface | `"query"` |
| `args` | Declared parameter types, in exact order | `{MappedStatement.class, Object.class, RowBounds.class, ResultHandler.class}` |

You can think of MyBatis using this information to look up the equivalent method:

```java
Executor.class.getMethod(
    "query",
    MappedStatement.class,
    Object.class,
    RowBounds.class,
    ResultHandler.class
);
```

This is a lookup by **declared signature**, not an inference filter based on the runtime object being passed in.

### 3.1. `type` Is an Infrastructure Interface

Correct example for an executor-layer plugin:

```java
@Signature(
    type = Executor.class,
    method = "update",
    args = {MappedStatement.class, Object.class}
)
```

Do not replace `Executor.class` with `UserMapper.class` just because the SQL originates from `UserMapper`. Do not choose `SimpleExecutor.class` to express that the application uses the SIMPLE executor type. The standard plugin mechanism wraps supported interfaces; choosing a concrete implementation class is not the right way to declare this extension point.

### 3.2. `method` Is the Case-Sensitive Java Name

```java
method = "update" // Exact name of Executor.update(...).
```

Names like `"UPDATE"`, `"insertUser"`, or `"selectById"` do not denote that same method. To restrict to a specific mapper statement, intercept the proper infrastructure method and then inspect `MappedStatement.getId()` inside the handler logic.

### 3.3. `args` Must Match Declared Types

In the method:

```java
int update(MappedStatement ms, Object parameter);
```

the second parameter is declared as `Object`. Even if at runtime the mapper passes `User`, `Long`, `Map`, or `null`, the signature remains:

```java
args = {MappedStatement.class, Object.class}
```

The following declaration does not mean “intercept only when parameter is User”:

```java
args = {MappedStatement.class, User.class}
```

It asks to find a method `update(MappedStatement, User)`. The `Executor` interface has no such overload, so the declaration is invalid.

Order must also match. `{Object.class, MappedStatement.class}` is an entirely different signature.

### 3.4. Return Types Are Not Declared

`@Signature` has no attribute describing the return type. The information used to select the method is the interface, name, and parameter type list. Generics also do not appear in class literals: use `ResultHandler.class`; there is no `ResultHandler<User>.class` syntax.

Exceptions declared to be thrown by the method are not part of `args`.

## 4. Four Interfaces Commonly Used as Interception Points

Standard MyBatis plugins intercept the following four interfaces on objects that MyBatis passes through the plugin chain:

| Interface | Role | Example methods |
|---|---|---|
| `Executor` | Coordinates mapped statement execution, caching, batching, and transaction lifecycle at the executor layer | `update`, `query`, `commit`, `flushStatements` |
| `StatementHandler` | Prepares and executes JDBC statements | `prepare`, `parameterize`, `query`, `update` |
| `ParameterHandler` | Binds parameters into the JDBC statement | `setParameters` |
| `ResultSetHandler` | Reads JDBC results and maps them back to objects | `handleResultSets` |

The list in the table is illustrative, not an exhaustive list of every method on each interface. Cross-check signatures against the API of the MyBatis version your project uses before adding other interception points.

### Example: Statement Preparation

```java
@Signature(
    type = StatementHandler.class,
    method = "prepare",
    args = {Connection.class, Integer.class}
)
```

This signature corresponds to `prepare(Connection, Integer)`; the second parameter is the wrapper type `Integer`, not `int`.

### Example: Parameter Binding

```java
@Signature(
    type = ParameterHandler.class,
    method = "setParameters",
    args = {PreparedStatement.class}
)
```

### Example: Reading Result Sets

```java
@Signature(
    type = ResultSetHandler.class,
    method = "handleResultSets",
    args = {Statement.class}
)
```

Even though the runtime object may be a `PreparedStatement`, this signature uses `Statement.class` because that is the declared parameter type of this method.

### Example: Distinguishing Primitive and Wrapper Types

```java
@Signature(
    type = Executor.class,
    method = "commit",
    args = {boolean.class}
)
```

`boolean.class` and `Boolean.class` are two distinct `Class` objects. Method lookup via reflection does not apply autoboxing to treat these two signatures as equivalent.

Related imports in the above examples include:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.Statement;

import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.executor.parameter.ParameterHandler;
import org.apache.ibatis.executor.resultset.ResultSetHandler;
import org.apache.ibatis.executor.statement.StatementHandler;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Signature;
```

## 5. One `@Intercepts` Can Contain Multiple Signatures

A single interceptor class can observe multiple methods:

```java
@Intercepts({
    @Signature(
        type = Executor.class,
        method = "update",
        args = {MappedStatement.class, Object.class}
    ),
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
})
public class StatementTimingInterceptor implements Interceptor {
    // One intercept(...) method handles both signatures.
}
```

The elements in the array are the accepted interception points. They do not describe a mandatory sequence moving from `update` to `query`, nor do they dictate plugin execution order.

Do not repeat `@Intercepts` on the same class. Group interception points into the array of a single annotation. Plugin order is a matter of the interceptor registration chain, independent of the order of `@Signature` entries inside one class.

## 6. Overloads of `Executor.query` Are Two Separate Signatures

A common source of confusion is that `Executor.query` has the following overloads:

```java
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
```

The four-parameter signature does not automatically match the six-parameter signature. If the goal is to accept both when called through the proxy, declare them separately:

```java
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
})
```

Additional types are imported as follows:

```java
import org.apache.ibatis.cache.CacheKey;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.session.ResultHandler;
import org.apache.ibatis.session.RowBounds;
```

However, **declaring both does not guarantee each data read will trigger the interceptor twice**. An internal call from one overload to another may occur on the target object itself or on an internal delegate without going through the plugin's proxy. In that case, the internal call's signature never gets checked by that proxy.

Conversely, if an actual flow passes through multiple wrapped points, measuring at multiple points can produce nested durations. Therefore, observed invocation counts must be confirmed with a concrete test flow; do not deduce counts from the number of annotations.

Cursor-returning queries also have their own call path. A signature targeting the method named `query` does not automatically cover other query-like methods.

## 7. From Annotation to the `intercept` Call

The general flow of a plugin can be pictured as:

```text
MyBatis creates Executor/Handler object
        |
        v
Applies registered interceptors
        |
        v
interceptor.plugin(target)
        |
        v
Plugin.wrap(target, interceptor)
        |
        +-- No matching interface --> Keep target as-is
        |
        +-- Matching interface -----> Create proxy
                                           |
                                           v
                                  A method is called
                                           |
                         +-----------------+-----------------+
                         |                                   |
                 Matches @Signature                 Does not match
                         |                                   |
                         v                                   v
                 intercept(invocation)              Forward to target
```

In the standard mechanism, MyBatis reads `@Intercepts`, looks up the methods in `@Signature`, and uses that method set to decide when to invoke the interceptor.

Three conditions must all hold:

1. The interceptor is registered into the exact `Configuration` or `SqlSessionFactory` executing the mapper.
2. The target object is passed through the MyBatis plugin mechanism, and `plugin(target)` actually creates the appropriate wrapper.
3. The method called through the proxy matches a declared signature.

Annotations do not auto-register beans, do not scan mappers, and do not turn arbitrary Java calls across the application into interception points.

If you override `plugin` yourself and return `target` without wrapping, the following example disables that class's interception effect:

```java
@Override
public Object plugin(Object target) {
    return target;
}
```

For the explicit implementation in this lesson, use:

```java
@Override
public Object plugin(Object target) {
    return Plugin.wrap(target, this);
}
```

Nor should you assume a subclass automatically inherits its superclass's metadata. `@Intercepts` is not marked `@Inherited`; if designing interceptor inheritance, the actual instantiated interceptor class must carry declarations suitable for how MyBatis reads annotations.

## 8. Complete Example: Measuring Write and Standard Query Operations

The following example targets `Executor.update` and the four-parameter `query` overload. This is an intentional choice to observe a common entry point for regular mappers, not a claim that the plugin covers every query style or every internal call path.

```java
package com.example.mybatis;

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
        method = "update",
        args = {MappedStatement.class, Object.class}
    ),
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
})
public final class StatementTimingInterceptor implements Interceptor {

    private static final Logger LOG =
        Logger.getLogger(StatementTimingInterceptor.class.getName());

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        MappedStatement ms =
            (MappedStatement) invocation.getArgs()[0];

        long startedAt = System.nanoTime();
        boolean success = false;

        try {
            Object result = invocation.proceed();
            success = true;
            return result;
        } finally {
            long elapsedMicros = TimeUnit.NANOSECONDS.toMicros(
                System.nanoTime() - startedAt
            );

            LOG.log(
                Level.FINE,
                "statement={0}, method={1}, elapsedMicros={2}, success={3}",
                new Object[] {
                    ms.getId(),
                    invocation.getMethod().getName(),
                    elapsedMicros,
                    success
                }
            );
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        // This example does not use configuration properties.
    }
}
```

Key points to note:

- Both signatures have `MappedStatement` at the first position, so casting `getArgs()[0]` fits the current signature set. If `commit(boolean)` is added later, branch before casting.
- `invocation.proceed()` continues the processing chain. The example calls it once and returns its result.
- The `finally` block records both the success path and the exception-throwing path. The example does not turn exceptions into normal results.
- `System.nanoTime()` is used to calculate an elapsed duration, not a wall-clock timestamp.
- `Level.FINE` must be enabled in logging configuration to see log records.
- The plugin only stores a shared logger; per-call data lives in local variables. Do not store `MappedStatement`, business parameters, or timing state of one call in shared fields.

The `elapsedMicros` record at the `Executor` layer is the time spent passing through that entry point. It may include cache handling and result mapping, or be very short when data is served from cache. With batching, `update` duration is also not synonymous with the time JDBC takes to finish the whole batch. Do not label this metric “database SQL execution time” unless measuring at the proper layer and stage.

## 9. Registering the Plugin Is a Separate Step

In MyBatis XML configuration, register using the fully qualified class name:

```xml
<plugins>
    <plugin interceptor="com.example.mybatis.StatementTimingInterceptor"/>
</plugins>
```

Place this element in a valid position inside your project's `mybatis-config.xml` structure. Having only the annotation in source code without registration leaves MyBatis with no interceptor to apply.

With Java configuration, you can add the interceptor before creating sessions and execution objects:

```java
Configuration configuration = new Configuration();
configuration.addInterceptor(new StatementTimingInterceptor());

// Continue configuring environments, mappers, and building SqlSessionFactory.
```

In a Spring Boot project using the MyBatis starter and appropriate auto-configuration, the usual approach is to declare an `Interceptor` bean so the starter attaches it to `SqlSessionFactory`. If the application builds factories manually or has multiple factories, verify that the interceptor is actually present in the configuration of the factory serving the mapper under test.

Choose one consistent registration path for the same plugin. Registering again via both XML and another configuration mechanism can place multiple instances in the chain and cause unexpected duplicate logging.

## 10. Checking Annotations with Reflection

You can quickly verify signatures in a unit test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.lang.reflect.Method;

import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Signature;
import org.junit.jupiter.api.Test;

class InterceptorSignatureTest {

    @Test
    void allDeclaredMethodsMustExist() throws Exception {
        Intercepts intercepts = StatementTimingInterceptor.class
            .getAnnotation(Intercepts.class);

        assertNotNull(intercepts);
        assertEquals(2, intercepts.value().length);

        for (Signature signature : intercepts.value()) {
            Method method = signature.type().getMethod(
                signature.method(),
                signature.args()
            );
            assertNotNull(method);
        }
    }
}
```

This check catches wrong names, wrong types, or wrong parameter counts against the API on the classpath. It **does not prove** that the plugin is registered, that interfaces are wrapped properly, or that actual calls traverse the proxy. Those require execution-flow tests.

## 11. Verifying with a Simple Mapper

With a test database, you can use two operations:

```java
public interface UserMapper {
    int updateDisplayName(
        @Param("id") long id,
        @Param("name") String name
    );

    User findById(@Param("id") long id);
}
```

In this example, assume `updateDisplayName` maps to an `UPDATE` SQL statement, while `findById` maps to a normal `SELECT`.

Verification steps:

1. Create a `SqlSessionFactory` with the interceptor registered.
2. Open a session, execute `updateDisplayName` once and `findById` once.
3. Observe `MappedStatement.getId()`, method name, and argument count when passing through the interceptor.
4. Confirm the mapper still returns the right results and the test's commit or rollback mechanism still works.
5. If you want to test the JDBC access path rather than cache, use a new session or explicitly control cache state in the test.

With a simple configuration and the mapper above, you expect to observe one `update` call and one four-parameter `query` call. This is the expectation for the chosen flow, not a universal counting rule for nested queries, cursors, or other plugins generating extra calls.

When automating tests, use an interceptor that records events into a test-scoped collector and assert the required attributes. Avoid depending on log formatting or shared counters across multiple tests running in parallel.

A useful verification matrix:

| Scenario | What to confirm |
|---|---|
| Successful data write | `update` call observed, result unchanged |
| Read via standard mapper | Expected `query` overload observed |
| SQL causes an error | Error still reaches caller, timing block still finishes |
| Re-reading when cache may hold data | Do not equate intercept count with JDBC query count |
| Plugin not registered | No events from interceptor |
| Wrong `args` in annotation | Method lookup error detected when wrapping target or initializing the relevant flow |

## 12. Common Declaration Mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Method not found on interface | Wrong name, parameter count, or type in `args` | Match against exact method declaration of API on classpath |
| Annotation present but no logs | Plugin not registered, wrong factory, or log level not enabled | Check actual configuration and logging setup |
| Four-arg `query` works, six-arg not logged | Only one overload traverses the proxy in that flow | Trace actual call path; do not assume internal calls pass through wrapper |
| Plugin misses cursors | Only declared `query` method | Also select the right method and signature for cursor if that is the goal |
| No effect after overriding `plugin` | Returning `target` instead of creating wrapper | Use `Plugin.wrap(target, this)` for standard mechanism |
| Unusual increase in measurement counts | Duplicate registration or observing multiple points in same flow | Check interceptor chain and relationship between measurement points |
| Parameter cast failure | Multiple signatures have different `args` layouts | Branch on method and signature before reading arguments |
| Declared on superclass but subclass reports missing annotation | `@Intercepts` is not inherited automatically | Declare on the concrete interceptor class actually instantiated |

Invalid signature errors are usually detected when MyBatis builds a wrapper for a target object; depending on when the application creates executors or handlers, it may surface at startup or upon executing the first related operation. Do not use “the application started up” as proof that all signatures are valid.

## 13. Choosing Interception Points by What You Need to Know

Before writing annotations, state your objective in one concrete sentence:

- “I want to know which mapper statement was called and the time spent through the executor layer”: start with `Executor`.
- “I want to observe when the JDBC statement is prepared”: look at `StatementHandler.prepare`.
- “I want to observe the parameter binding step”: look at `ParameterHandler.setParameters`.
- “I want to observe the result set mapping phase”: look at `ResultSetHandler.handleResultSets`.

Then write out the full signature, check the exact API, and confirm the call path with a small scenario. Picking an existing method only solves syntax; picking a layer meaningful to the goal solves design.

Do not add every signature just to “be sure to catch it”. Each interception point expands processing scope, argument shapes, and duplicate-measurement risk. An understandable plugin has a small signature set, a clear purpose, and fitting test evidence.

## 14. Self-Check Questions

**Why cannot `User.class` replace `Object.class` in the signature for `Executor.update`?**

Because the annotation describes the method's declared parameter types, whereas `User` can only be the runtime type of the passed value. Plugins do not use the runtime type of business parameters to select overloads.

**Does declaring both `query` overloads guarantee two events for every SELECT statement?**

No. Only calls passing through the proxy and matching a signature are intercepted. Internal calls or calls on delegates may bypass that proxy.

**Why might a plugin with a valid `@Intercepts` still not run?**

It may not be registered on the right factory, `plugin` may not wrap the target, the flow may be calling another method, or calls may not go through the proxy. If checking via logs, you must also confirm the log level is enabled.

**Is `@Signature(type = StatementHandler.class, method = "prepare", args = {Connection.class, int.class})` equivalent to the `Integer.class` version?**

No. Reflection distinguishes primitive types and wrapper types; use the exact type of the method in the API version being used.

**If I only want to trace `UserMapper.findById`, can I put that name into `method`?**

No. Still choose the infrastructure method such as `Executor.query`, and then use `MappedStatement.getId()` to filter the statement you want to observe.

A solid way to read any declaration is: `@Intercepts` groups the chosen points, each `@Signature` identifies an exact method, while the proxy and registration path determine whether real calls pass through those points.
