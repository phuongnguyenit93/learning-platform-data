# Controlling Plugin Scope and Execution Order

Plugins allow shared processing to be placed into the MyBatis execution path: timing, query tracing, policy checks, or SQL transformation. Yet a plugin that works correctly in isolation can still cause bugs when applied to the wrong mappers, executed twice, or positioned incorrectly relative to another plugin.

In an application using MyBatis to explicitly write SQL and map data to Java objects, three questions must be clearly answered before adding a plugin:

1. Which `SqlSessionFactory` is the plugin installed in, and which methods does it intercept?
2. Among those calls, which statements actually belong to its processing scope?
3. When multiple plugins operate together, which plugin sees the data earlier and which sees it later?

This lesson focuses on controlling those three factors while connecting them to caching, transactions, batching, and Spring Boot integration.

## 1. Distinguishing Four Layers of Scope

You should not use a vague notion of a “global plugin” to describe every situation. There are at least four distinct layers of scope:

| Scope layer | What determines it? | Example |
|---|---|---|
| Factory | Which factory's `Configuration` holds the plugin | Only the business database factory has the tenant-checking plugin |
| Target type and method | `@Intercepts`, `@Signature`, and proxy wrapping mechanism | Intercepts `Executor.update`, does not intercept HTTP requests |
| Business call | Conditions inside `intercept` | Applies only to statements of `OrderMapper` |
| Time and context | Startup configuration, transaction, and invocation data | One SQL execution uses the current tenant, not state from a prior request |

The effective scope is the intersection of these layers. A valid statement ID condition has no effect if the plugin is not registered on the factory serving that mapper. Conversely, registering on the right factory does not mean every statement should be altered.

## 2. MyBatis Exposes Only Specific Interception Points

The main plugin-supported contracts include:

- `Executor`: coordinates queries, updates, and related execution operations.
- `StatementHandler`: prepares, binds, and executes JDBC statements according to handler type.
- `ParameterHandler`: sets parameters onto the JDBC statement.
- `ResultSetHandler`: reads JDBC results and maps them back to Java.

A common query interception declaration:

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
    )
})
```

The signature must match the real method, including parameter count and types. `Executor.query` has multiple overloads; intercepting the four-parameter overload does not automatically intercept every overload.

An internal call from the target object to another method on itself also does not necessarily go back through the outer proxy. Therefore, adding a signature is not proof that the intended execution path is covered.

Mapper interfaces, services, and arbitrary private methods do not become interception points just by being named in an annotation. To intercept the service layer, use a mechanism appropriate for that layer.

## 3. Choosing the Interception Layer by What Needs Control

| Requirement | Appropriate starting point | What to verify |
|---|---|---|
| Apply by mapper/statement ID | `Executor` with `MappedStatement` in arguments | Which overloads and actual call paths go through the plugin? |
| Observe query calls even with cache | `Executor.query` | Do measurements include cache lookup, mapping, and inner plugins? |
| Intervene during JDBC statement preparation | `StatementHandler.prepare` | Do cache hits, statement reuse, and batching skip new prepare calls? |
| Observe parameter binding | `ParameterHandler.setParameters` | Are values sensitive, and does binding equate to execution? |
| Observe result mapping | `ResultSetHandler` | Do lists, cursors, and stored procedure outputs have different paths? |

For example, `StatementHandler.getBoundSql()` gives access to the handler's SQL, yet this public API does not directly expose all `MappedStatement` metadata. If a policy primarily depends on statement ID, choosing `Executor` is usually cleaner than using reflection to inspect internal fields at a lower layer.

A lower interception point is not necessarily more complete. A query served from cache may never create a JDBC statement. A reused statement may execute many times after a single preparation.

## 4. Narrowing Scope Using Statement IDs

`MappedStatement.getId()` typically has the form:

```text
example.mapper.OrderMapper.findById
example.mapper.OrderMapper.insert
example.mapper.OrderAuditMapper.insert
```

There are three common filtering approaches:

| Filtering approach | When suitable | Risk to avoid |
|---|---|---|
| Exact ID list | Policy applies only to a few statements | Forgetting to update when renaming a statement |
| Exact namespace | Shared policy for one mapper | Overly broad prefix matching other mappers |
| Explicit application-managed metadata | Large scope or multiple statement groups | Metadata drifting out of sync with actual mappers |

When filtering by namespace, include the separating dot:

```java
String prefix = "example.mapper.OrderMapper.";
boolean included = mappedStatement.getId().startsWith(prefix);
```

Filtering with `startsWith("example.mapper.Order")` also matches `OrderAuditMapper` or other namespaces sharing a similar prefix. That is a scoping bug, even though the plugin keeps running without throwing exceptions.

You can combine conditions on `SqlCommandType` to handle only `SELECT`, `INSERT`, `UPDATE`, or `DELETE`. Do not deduce command types by inspecting the first word of the SQL string: comments, whitespace, and syntax like CTEs can break that approach.

When out of scope, a plugin normally forwards as-is:

```java
if (!included) {
    return invocation.proceed();
}
```

Skipping the plugin's processing does not mean skipping SQL execution.

## 5. Example: A Timing Plugin Scoped to One Namespace

The plugin below intercepts four-parameter `query` and `update` at the `Executor` layer. It only records statements belonging to the configured namespace while preserving results or exceptions from the inner chain.

```java
package example.mybatis.plugin;

import java.util.Properties;
import java.util.concurrent.TimeUnit;

import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.logging.Log;
import org.apache.ibatis.logging.LogFactory;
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
public final class ScopedTimingPlugin implements Interceptor {
    private static final Log LOG =
        LogFactory.getLog(ScopedTimingPlugin.class);

    // Configured only before the factory begins serving calls.
    private String namespacePrefix = "example.mapper.OrderMapper.";
    private long thresholdNanos = TimeUnit.MILLISECONDS.toNanos(100L);

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        MappedStatement statement =
            (MappedStatement) invocation.getArgs()[0];

        if (!statement.getId().startsWith(namespacePrefix)) {
            return invocation.proceed();
        }

        long startedAt = System.nanoTime();
        boolean completed = false;
        try {
            Object result = invocation.proceed();
            completed = true;
            return result;
        } finally {
            long elapsed = System.nanoTime() - startedAt;
            if (elapsed >= thresholdNanos) {
                LOG.warn(
                    "statement=" + statement.getId()
                    + ", command=" + statement.getSqlCommandType()
                    + ", elapsedMs="
                    + TimeUnit.NANOSECONDS.toMillis(elapsed)
                    + ", completed=" + completed
                );
            }
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        String namespace = properties.getProperty(
            "namespace", "example.mapper.OrderMapper"
        ).trim();
        if (namespace.isEmpty()) {
            throw new IllegalArgumentException("namespace cannot be empty");
        }

        long thresholdMillis = Long.parseLong(
            properties.getProperty("thresholdMillis", "100")
        );
        if (thresholdMillis < 0) {
            throw new IllegalArgumentException(
                "thresholdMillis cannot be negative"
            );
        }

        namespacePrefix = namespace + ".";
        thresholdNanos = TimeUnit.MILLISECONDS.toNanos(thresholdMillis);
    }
}
```

Registering via MyBatis configuration:

```xml
<plugins>
  <plugin interceptor="example.mybatis.plugin.ScopedTimingPlugin">
    <property name="namespace" value="example.mapper.OrderMapper"/>
    <property name="thresholdMillis" value="100"/>
  </plugin>
</plugins>
```

The variables `statement`, `startedAt`, and `completed` belong to each invocation. Do not promote them to plugin fields because a single plugin instance can be used by multiple threads.

`completed=true` only means the inner call returned normally. It does not mean the transaction committed. A service may still roll back after the mapper returns a result.

Similarly, the duration measured here is the time the `Executor` call spends traversing the inner chain; do not label it as pure SQL execution time at the database.

## 6. Plugin Chain Wraps in Registration Order

A simplified model of applying the interceptor chain is:

```java
Object target = originalTarget;
for (Interceptor interceptor : registeredInterceptors) {
    target = interceptor.plugin(target);
}
return target;
```

Suppose A, B, and C all use `Plugin.wrap`, all match the same method, and are registered in order:

```text
A, B, C
```

The resulting object has the shape:

```text
C proxy
  └─ B proxy
       └─ A proxy
            └─ original target
```

Thus, when each plugin calls `proceed()` once:

```text
C: before
B: before
A: before
target: execute
A: after
B: after
C: after
```

**The plugin registered last sits on the outermost layer and executes its before-part first.** As the result returns outward, the after-part of the plugin registered earlier runs first.

This is proxy wrapping order, not a priority mechanism based on class names. If a plugin customizes `plugin` to return a different wrapper, or skips calling `proceed`, that plugin's specific contract must be analyzed further.

## 7. Distinguishing Before, After, and Exception Paths

An interceptor can be viewed as wrapping the inner call:

```java
before();
try {
    Object result = invocation.proceed();
    afterSuccess(result);
    return result;
} finally {
    afterCompletion();
}
```

Different positions carry different semantics:

- `before` runs ahead of the inner chain and can prevent that chain from running if it throws.
- `afterSuccess` runs only when the inner call returns normally.
- `afterCompletion` in `finally` runs when the `try` block exits, including when an exception occurs.

If `before` sits outside the `try` block and throws on its own, the `finally` of that `try` block has not been entered yet. Do not assume every cleanup hook runs regardless of where an error originates.

If A throws an exception before calling `proceed`, the target and any layers inside A are not called. Layers outside A that have already entered their `try` blocks may still run their `finally` blocks as the exception propagates back out.

Logging or cleanup logic in `finally` can also mask the original exception if it throws another exception. For observation plugins, design recording hooks to be concise and have well-defined failure behavior.

## 8. Reading Order Through a Two-Plugin Example

Suppose two plugins both intercept `Executor.update`:

- `PolicyPlugin`: checks whether the statement is allowed to run.
- `TimingPlugin`: measures the duration of the inner chain.

### 8.1. Registering Policy First, Timing Second

```text
Registration list: PolicyPlugin, TimingPlugin

Timing before
  Policy check
    Executor execute
  Policy return
Timing record duration
```

Timing covers the Policy check time as well. When Policy rejects the call with an exception, Timing has already started and may record the duration of the rejected call.

### 8.2. Registering Timing First, Policy Second

```text
Registration list: TimingPlugin, PolicyPlugin

Policy check
  Timing before
    Executor execute
  Timing record duration
Policy return
```

If Policy rejects before `proceed`, Timing is not called. Measurements only reflect calls that passed Policy and exclude the preceding check time.

There is no single right order for every application. You must choose based on the intended meaning of metrics and policies. Names like `TotalTiming` or `AllowedCallTiming` are only meaningful if their actual position in the chain matches their name.

## 9. Order Only Matters for Truly Intersecting Interception Points

Suppose A only intercepts `Executor.query`, while B only intercepts `StatementHandler.prepare`. You cannot mechanically apply “B is registered later so it always runs before A” across the entire SQL flow.

The two plugins wrap two different types of objects. The flow may look like:

```text
A: before Executor.query
  MyBatis decides JDBC execution is needed
    B: before StatementHandler.prepare
    JDBC prepare
    B: after StatementHandler.prepare
  JDBC execute and map results
A: after Executor.query
```

If the cache returns a result immediately at the Executor layer, B might not run. If a statement is reused, a subsequent execution may also omit a corresponding new prepare call.

Therefore, diagram two things separately:

1. The wrapping chain around each object type and each method.
2. The object creation, method invocation, and cache/batch/reuse branches across layers.

Registration order explains the first. It does not replace understanding the second.

## 10. Translating an Ordering Requirement into Registration Constraints

Suppose the requirement is:

```text
Before JDBC is prepared:
1. Apply tenant scope.
2. Apply pagination.
3. Log the final SQL.
```

If all three plugins genuinely intercept the same method and all transform/observe SQL **before** `proceed`, the entry path must be:

```text
Tenant -> Pagination -> FinalSqlLog -> target
```

The corresponding registration list will be:

```text
FinalSqlLog, Pagination, Tenant
```

However, this is only the consequence of the proxy model described above. You must read the concrete contract of each plugin in use: one plugin may act at `Executor.query`, another at `StatementHandler.prepare`; a plugin may generate a separate count query or alter SQL at a different stage.

Do not deduce the right order solely from names like “tenant”, “pagination”, or “log”. Valid ordering must be based on interception points, transformation stages, data consumed by a plugin, and data it produces.

For complex chains, write requirements as explicit relationships:

| Constraint | Reason |
|---|---|
| Tenant SQL must exist before building the relevant cache key | Results across tenants must not share the wrong key |
| Pagination must receive SQL with data policies already applied | Both data and count queries need the same scope |
| Final SQL logger reads after transformations to be observed | Log content must reflect the target SQL |
| Total duration timer wraps the parts meant to be measured | Metric must have stable semantics |

If constraints form a dependency cycle, changing registration order will not fix it. You need to redesign, change interception points, or merge tightly coupled processing.

## 11. Do Not Use Ordering to Mask SQL and Cache Sync Bugs

When a plugin alters SQL, the related data is not just the SQL string:

- Parameter values and placeholder order.
- `ParameterMapping` along with matching TypeHandlers/JDBC types.
- Dynamic SQL additional parameters, such as data from `<foreach>` or `<bind>`.
- `RowBounds` and pagination semantics.
- Cache keys and factors distinguishing results.
- Count results if the plugin issues an additional count query.

A plugin adding a tenant condition after the relevant cache key has already been constructed can create an inconsistency: SQL filters by tenant while the cache key does not properly distinguish tenants. Placing it ahead of a logging plugin does not fix this bug.

Similarly, creating a new `BoundSql` and forgetting additional parameters can break dynamic query binding even when the final SQL looks valid.

The rule is to determine when data is produced and consumed first, then choose plugin placement. Tests must prove SQL, binding, and cache results are all correct together; inspecting SQL logs alone is insufficient.

Do not transform SQL via arbitrary string concatenation or replacement when subqueries, CTEs, UNIONs, comments, literals, and multiple dialects must be supported. Supported SQL scope must be clearly bounded and verified.

## 12. Decision Authority When Skipping, Rejecting, or Retrying

The following three behaviors have different consequences:

| Behavior | Common implementation | Consequence |
|---|---|---|
| Do not apply plugin logic | Call and return `invocation.proceed()` | Call still passes through the rest of the chain |
| Reject execution | Throw exception before `proceed` | Inner chain does not run |
| Return substitute result | Do not call `proceed`, return appropriate result | Inner chain and target are skipped |

An observation plugin normally needs to call `proceed()` exactly once. Forgetting to call it can stop SQL from executing; calling it twice can execute write statements twice.

Do not add retries by generically calling `proceed` again. For write statements, the previous attempt may have reached the database before the failure was observed. Retries also involve idempotency, transaction state, and JDBC error types.

Substitute results must obey the intercepted method's contract. `Executor.update` and `Executor.query` do not share the same return type; returning `null` to “skip” is not a safe general rule.

## 13. Managing Registration with Spring Boot

In a Spring Boot application, plugins may come from beans, XML configuration, manual factory configuration, or extension libraries. There must be one place deciding the final list and order.

Practical guidelines:

1. Identify which mechanism actually adds interceptors to each factory.
2. Avoid having the same plugin added unintentionally through multiple mechanisms.
3. When order carries business meaning, inspect the interceptor list after factory initialization.
4. Keep registration stable before the application serves requests; do not mutate the chain arbitrarily during processing.

Do not assume `@Order` is a MyBatis rule. MyBatis applies the interceptor list it receives. An integration may sort beans before passing that list; whether the annotation takes effect depends on how the integration collects and registers beans.

You can inspect the list via the configuration API:

```java
List<Interceptor> interceptors =
    sqlSessionFactory.getConfiguration().getInterceptors();

for (int index = 0; index < interceptors.size(); index++) {
    Interceptor interceptor = interceptors.get(index);
    System.out.println(
        "registration[" + index + "]="
        + interceptor.getClass().getName()
    );
}
```

This shows registration order. When intercepting the same method under standard wrapping, read from the end of the list to see the order of the interceptors' before-hooks.

If using an `Interceptor` instance created by Spring, configuration fields must be populated by the corresponding initialization mechanism. Do not assume XML properties or custom settings are automatically passed to `setProperties` on a bean created elsewhere.

`System.out` in the example is only for inspection during development. In a real application, use proper startup logging and avoid logging sensitive connection details.

## 14. Multiple SqlSessionFactories: Scope Isolated by Configuration

An application may have:

```text
OrderMapper -> orderSqlSessionFactory -> business database
AuditMapper -> auditSqlSessionFactory -> audit database
```

Plugins in the first factory's `Configuration` do not automatically appear in the second factory. Verify that mappers, session templates, and transaction managers are bound to the right data sources.

Watch out for the opposite direction too: auto-configuration or a shared registration snippet may add the same plugin to both factories even if only one side needs it.

If an interceptor bean is shared between multiple factories, its fields are also shared. Do not store `currentFactory`, `currentTenant`, `currentConnection`, or the current statement in mutable fields and mutate them per request.

When two factories need different plugin settings, instantiate separate configured instances or design suitable immutable settings. Separating factories clarifies scope, but does not by itself eliminate shared mutable state inside the plugin.

## 15. Request and Transaction Contexts Must Have Proper Lifecycles

If a plugin needs tenant or trace context, the context source must have a well-defined lifecycle. Local variables are the right choice for data used within a single invocation.

`ThreadLocal` does not make context automatically correct. Threads can be pooled and reused; mapper calls can nest; asynchronous tasks can switch threads. When using it, the application must design setup, restoration, or clearing in `finally`, and define how context propagates across asynchronous boundaries.

A plugin intercepting `Executor.query` also does not automatically span a cursor's full lifecycle. The cursor-returning method may finish before the application reads all data. Do not clear a resource needed during cursor iteration based solely on when the cursor-creation method returns.

Likewise, an interceptor seeing `Connection` in arguments has no authority to arbitrarily commit, roll back, or close the connection. Resource and transaction ownership remains with the session/transaction mechanism in use, especially when Spring manages transactions.

## 16. Batching and Caching Make Plugin Execution Counts Counterintuitive

### 16.1. Cache Hits

An interceptor outside `Executor.query` may run even though the database receives no new SQL. This is expected behavior when the metric aims to count MyBatis calls.

A plugin at `StatementHandler.prepare` might not run in that same scenario. Thus, invocation counts of the two plugins do not have to match.

### 16.2. Batching

With a batch executor, an `update` call may only append the operation to the pending batch. The duration of that call is not synonymous with database execution time for the whole batch.

Flushing can happen at different points in the session/transaction lifecycle. Even when observing the public flush method with a plugin, check whether actual internal flush paths go through that proxy.

Do not equate “update returned normally” with “writes completed and committed”. When errors only surface at flush or commit, metrics and exception handling must reflect the right phase.

### 16.3. Statement Reuse

A statement can be prepared and then reused. A prepare plugin measures preparation, a bind plugin measures binding, and an execute plugin measures the method it actually intercepts. Labeling all three with the same “SQL execution count” makes metrics hard to interpret.

## 17. Verifying Order with Purposeful Events

Do not look only at bean or XML order. Observe the actual execution path of a known statement using events:

```text
Timing.before: example.mapper.OrderMapper.insert
Policy.before: example.mapper.OrderMapper.insert
Policy.after:  example.mapper.OrderMapper.insert
Timing.after:  example.mapper.OrderMapper.insert
```

To verify wrapping mechanics, you can use two small interceptors both intercepting `Executor.update`, each recording a label before `proceed` and in `finally`. Use different configured labels to distinguish instances if needed.

In concurrent tests, events from multiple requests can interleave. Attach a correlation ID and statement ID; do not assert global order solely from log line positions across multiple threads.

Scenarios to verify include:

| Scenario | Evidence needed |
|---|---|
| Statement in scope | Plugin logic runs once along the designed path |
| Statement out of scope | SQL still runs, plugin-specific logic is skipped |
| Two namespaces sharing a similar prefix | Filter does not spill over to unintended mappers |
| Multiple plugins on same signature | Before/after ordering matches chosen model |
| Outer plugin rejects call | Inner plugins and target do not run |
| SQL throws exception | Exception propagates out, proper cleanup still runs |
| Query with cache hit | Measurement is explained properly despite no JDBC work |
| Dynamic SQL with `foreach`/`bind` | Parameters and additional parameters keep their meaning |
| Batching or statement reuse | Do not equate prepare/update counts with DB execution counts |
| Multiple factories | Mappers are affected only by plugins of their own factory |
| Multiple threads or nested calls | Contexts do not mix or leak into subsequent calls |

For SQL-modifying plugins, compare returned data and database write effects, not just event sequences or logged SQL. For tenant and pagination plugins, test at least two tenants, multiple pages, and queries capable of reusing cache.

## 18. Diagnosing Common Failures

| Symptom | What to inspect |
|---|---|
| Plugin does not run | Does the factory have the plugin, is the signature right, does `plugin` create a wrapper? |
| Only some queries are observed | Different overloads, cache/reuse, or internal calls bypassing proxy? |
| Plugin runs twice | Registered via multiple mechanisms or calling `proceed` twice? |
| Metric excludes policy time | Is Timing sitting inside Policy? |
| Skipping plugin also skips SQL | Did the exclusion branch forget to call and return `proceed`? |
| Fails only when multiple plugins are enabled | Does one plugin mutate data that another assumes intact? |
| Cross-tenant data or wrong page results | Are SQL, parameters, and cache key still consistent after transformation? |
| Intermittent failures under load | Is the plugin keeping per-invocation state in shared fields? |
| Infinite audit recursion | Is the plugin calling a mapper again through the same interceptor chain? |
| Order differs across environments | Does the actual registration list differ due to config or integration? |

An effective investigation method is to pick one statement, confirm the factory, print the registration list once at startup, and then trace events at the exact relevant signatures. Once that path is understood, expand to cache, batching, and other mappers.

## 19. Design Principles for Controllable Plugin Chains

Each plugin should have one clear responsibility, an explainable statement scope, and a stable forwarding contract. Avoid implicit dependencies such as “this plugin only works if that plugin mutated an internal field earlier”.

Document required ordering via concrete behavior: which data must be created first, which plugin must read the final data, what a metric should cover, and where rejection branches are observed. Derive the wrapping chain and registration mechanism from that.

When a requirement only belongs to a few SQL statements, a direct solution in the mapper or service can be easier to verify than a global plugin. When a plugin is genuinely needed, keep scope narrow, configure before serving requests, and verify outcomes across the execution paths the application uses.
