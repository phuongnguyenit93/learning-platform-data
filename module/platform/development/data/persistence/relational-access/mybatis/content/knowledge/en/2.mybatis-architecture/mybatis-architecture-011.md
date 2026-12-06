# Distinguishing Shared Configuration from Per-Session State

## 1. Two Data Groups Coexisting When MyBatis Runs

A Java application using MyBatis needs to hold two very different groups of information:

- **Information describing how to access data:** which Mappers exist, which SQL is registered, how columns are mapped, which TypeHandlers are used, and under which settings executors are created.
- **Information for work currently in progress:** current parameters, open sessions, transactions, local cache, pending batch statements, and results being read.

The first group is typically built at application startup and then shared. The second group arises while processing each unit of work and must terminate according to its corresponding lifecycle.

In the **Architecture** chapter of the **MYBATIS** module, this distinction helps answer a practical question: which components can live in a shared service, and which must be created or obtained separately for a single data access task?

MyBatis lets the application write SQL explicitly and map parameters and results to Java objects consistently. For that mechanism to work reliably when many requests run concurrently, configuration must stay in its proper scope while keeping request-specific state out of shared components.

## 2. Lifecycle Map in an Application

```mermaid
flowchart TD
    A[Application initialization] --> B[Configuration of factory A]
    B --> C[SqlSessionFactory A]
    C --> D[SqlSession for task 1]
    C --> E[SqlSession for task 2]
    D --> F[Executor, local cache, transaction 1]
    E --> G[Executor, local cache, transaction 2]
    D --> H[Parameters and results of call 1]
    E --> I[Parameters and results of call 2]
    B -. shared metadata .-> D
    B -. shared metadata .-> E
```

In typical standalone MyBatis usage:

1. The application builds `Configuration` and `SqlSessionFactory`.
2. Multiple units of work use that same factory to open separate sessions.
3. Sessions look up metadata in the same configuration.
4. Each session holds its own execution state and is closed when work finishes.

"Shared" here usually means **shared within the scope of one factory**. An application can have multiple factories for different databases or Mapper groups. Do not call every configuration a single global variable for the entire process.

## 3. Classification Table of Key Components

| Component or Data | Typical Scope | What to Watch Out For |
| --- | --- | --- |
| `Configuration` | Shared alongside the factory | Finalize configuration before serving concurrent work |
| `SqlSessionFactory` | Shared, long-lived | Creates sessions; does not hold the active business transaction |
| `MappedStatement` | Shared metadata in configuration | Describes the statement, not a place to keep request parameters |
| `ResultMap` | Shared metadata in configuration | Describes mapping, not the result object just read |
| `TypeHandlerRegistry` | Shared in configuration | Registered handlers may be used by multiple sessions |
| Registered Interceptor | Usually reused across many sessions | Do not keep request state in shared mutable fields |
| Standalone `SqlSession` | One unit of work | Do not share concurrently across threads |
| Mapper obtained from `session.getMapper` | Bound to the session that created it | Do not use after the session has closed |
| Session's Executor | Bound to the session in typical usage | Holds local cache and related batch state |
| Local cache | Belongs to executor/session | Scope affected by `localCacheScope` |
| Active transaction | Per unit of work and integration mechanism | Do not store in configuration as a shared transaction |
| Call parameters | One call or current work | Avoid mutating the same parameter object from multiple threads |
| `BoundSql` | Specific preparation/execution context | Dynamic SQL and parameter binding info can differ across calls |
| Cursor and result-reading resources | Within result-processing lifecycle | Requires session and appropriate JDBC resources to stay alive |
| Configured second-level cache | Shared per namespace/related cache | Cached data can outlive a single session's scope |

This table also shows that you cannot divide every object neatly into two boxes, "configuration" and "session." There is per-call state, per-transaction state, per-thread state, and shared cache state. When analyzing bugs, identify each object's true lifecycle.

## 4. What Does Shared Configuration Describe?

### 4.1. Rules Established Upfront

`Configuration` manages settings such as:

- Automatic mapping between column names and property names.
- Default statement timeout.
- Default executor type.
- Local cache scope.
- Loaded Mappers and statements.
- Aliases, TypeHandlers, and extension components.
- Environment, data source, and transaction creation in the standalone MyBatis model.

Java configuration example, with `dataSource` already managed by the application:

```java
Environment environment = new Environment(
    "application",
    new JdbcTransactionFactory(),
    dataSource
);

Configuration configuration = new Configuration(environment);
configuration.setMapUnderscoreToCamelCase(true);
configuration.setDefaultStatementTimeout(5);
configuration.setDefaultExecutorType(ExecutorType.SIMPLE);
configuration.addMapper(ProjectMapper.class);

SqlSessionFactory factory =
    new SqlSessionFactoryBuilder().build(configuration);
```

The MyBatis types in the example belong to `org.apache.ibatis.mapping.Environment`, `org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory`, and `org.apache.ibatis.session.*`.

This is bootstrap work. After the factory is published for use by multiple threads, the application normally keeps the configuration stable.

### 4.2. Being Shared Does Not Mean API Immutability

`Configuration` has setters and registration methods. That allows building or customizing configuration, but does not make arbitrary runtime mutations safe.

Some changes only affect components created later; already-existing components can retain prior choices. For instance, changing `defaultExecutorType` does not convert an already-created executor to another type.

Registries, statements, and mappings also depend on one another. Modifying them while other sessions are performing lookups can create lifecycle desynchronization. Therefore, standard practice is to finish building configuration first, then treat it as stable.

`factory.getConfiguration()` returns the configuration object used by the factory. Do not treat it as a private copy for each request to tweak according to its own needs.

### 4.3. Shared Metadata Differs from Runtime Data

With the statement:

```xml
<select id="findName" resultType="java.lang.String">
  SELECT name
  FROM project
  WHERE tenant_id = #{tenantId}
    AND id = #{projectId}
</select>
```

MyBatis loads the statement description into configuration. When two calls pass `(tenantId=10, projectId=7)` and `(tenantId=20, projectId=7)` respectively, they use the same statement definition yet have distinct parameter contexts.

There is no need to create a new `Configuration` per parameter set. Nor may you mutate a `currentTenantId` field in shared configuration so the statement "knows" the current request.

## 5. What Does Per-Session State Include?

A standalone `SqlSession` is a working object, not an application blueprint. In the standard MyBatis flow, a session associates with:

- The Executor serving the session's operations.
- The transaction and connection acquired per resource management.
- The executor's local cache.
- Retained statements or batch work depending on executor type.
- Open Cursors and execution state requiring closure.

One session can run multiple different Mappers. Mappers obtained from the same session can participate together in that unit of work; they do not automatically create separate transactions just because they have different interfaces.

Example:

```java
try (SqlSession session = factory.openSession(false)) {
    try {
        ProjectMapper projectMapper = session.getMapper(ProjectMapper.class);
        AuditMapper auditMapper = session.getMapper(AuditMapper.class);

        projectMapper.rename(10L, 7L, "New name");
        auditMapper.recordProjectRename(10L, 7L);

        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

`AuditMapper` in the example represents a registered history-recording Mapper. The layer owning the task decides commit/rollback for both operations.

Do not place `session` in a field of a singleton service for multiple requests to share. Even though configuration underneath is shared, the session on top holds state that must remain isolated.

## 6. Three Pairs of Concepts Very Easy to Confuse

### 6.1. MappedStatement and BoundSql

`MappedStatement` describes a registered statement: identifier, command type, SQL source, result mappings, and execution attributes.

`BoundSql` represents SQL after the SQL source is processed for the corresponding context, along with parameter mapping info and necessary additional parameters. With dynamic SQL, two parameter sets can yield different SQL strings or placeholder counts.

```xml
<select id="searchNames" resultType="java.lang.String">
  SELECT name
  FROM project
  WHERE tenant_id = #{tenantId}
  <if test="prefix != null">
    AND name LIKE #{prefix}
  </if>
</select>
```

The statement remains one shared definition. A call without `prefix` and a call with `prefix` must be processed with separate contexts. Do not store a mutated `BoundSql` to reuse arbitrarily across requests.

### 6.2. ResultMap and Result Objects

`ResultMap` describes how to instantiate objects and populate data. A returned `Project` object is the data from an actual read.

These two objects have different lifecycles. Mutating a property of `Project` does not alter `ResultMap`; conversely, editing a mapping declaration does not automatically update objects returned earlier.

Nor should you assert every Mapper call always returns a fresh Java instance: local cache can reuse results within a session, and second-level cache can serve data across sessions depending on cache settings.

### 6.3. Cache Settings and Cache Contents

`localCacheScope=SESSION` is a shared setting in configuration. Local cache entries, however, belong to each executor/session.

Similarly, second-level cache configuration describes how caching operates; cache contents are data state that can change while the application runs.

Therefore, "an object held in `Configuration`" does not mean everything associated with that object is read-only data. Shared caching is an example that requires separate analysis for concurrency, updates, and data freshness.

## 7. Practical Example: Isolating Tenants via Call Parameters

### 7.1. Problem Statement

The application has multiple tenants. Every access must specify the tenant so customers' data does not mix.

Illustrative schema:

```sql
CREATE TABLE project (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    name VARCHAR(200) NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

INSERT INTO project (tenant_id, id, name)
VALUES (10, 7, 'Project of tenant 10'),
       (20, 7, 'Project of tenant 20');
```

The primary key has two columns, so `projectId=7` is insufficient to identify a project without knowing the tenant.

### 7.2. Mapper Receiving Isolated Data via Parameters

To give the earlier Java registration example an explicit SQL source, the Mapper below uses annotations:

```java
package com.example.persistence;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface ProjectMapper {
    @Select("SELECT name FROM project "
        + "WHERE tenant_id = #{tenantId} AND id = #{projectId}")
    String findName(
        @Param("tenantId") long tenantId,
        @Param("projectId") long projectId
    );

    @Update("UPDATE project SET name = #{name} "
        + "WHERE tenant_id = #{tenantId} AND id = #{projectId}")
    int rename(
        @Param("tenantId") long tenantId,
        @Param("projectId") long projectId,
        @Param("name") String name
    );
}
```

This is an annotation-based implementation of the SQL definitions illustrated earlier with XML. When building an application, choose an appropriate registration source; do not register the same statement redundantly via both approaches.

Values use `#{...}` to be bound as JDBC parameters. The tenant parameter must still originate from a verified and authorized context at the application layer; having a SQL condition does not by itself prove the caller is authorized to access that tenant.

### 7.3. Service Sharing Factory While Opening Separate Sessions

```java
package com.example.service;

import java.util.Objects;
import com.example.persistence.ProjectMapper;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ProjectReader {
    private final SqlSessionFactory factory;

    public ProjectReader(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public String findName(long tenantId, long projectId) {
        try (SqlSession session = factory.openSession()) {
            ProjectMapper mapper = session.getMapper(ProjectMapper.class);
            return mapper.findName(tenantId, projectId);
        }
    }
}
```

`ProjectReader` only retains the built factory, so it does not store the current tenant or current session in shared fields. Each call has local variables and its own session.

With sample data:

```java
String first = reader.findName(10L, 7L);
String second = reader.findName(20L, 7L);
```

The results are `Project of tenant 10` and `Project of tenant 20` respectively. Both calls share the Mapper definition while passing the tenant through their respective parameter contexts.

### 7.4. Why Mutating Configuration per Request Is the Wrong Direction

Suppose request-handling code runs:

```java
// Do not use this approach to represent the current tenant.
factory.getConfiguration().getVariables()
    .setProperty("tenantId", Long.toString(tenantId));
```

This pattern has several problems:

- `getVariables()` may not be initialized if not configured accordingly.
- Configuration variables are not a storage slot for request context.
- Changing a property after bootstrap does not mean all already-loaded SQL will be rebuilt for the new tenant.
- Multiple threads concurrently updating one property can cause components to read another request's value.

Even if a property container has method-level synchronization, the sequence "set tenant, then execute SQL" still does not automatically become an atomic unit per request.

In the simple problem above, passing the tenant explicitly expresses scope cleanly and is easy to test. If using a plugin to inject tenant filters automatically in another design, the plugin must still retrieve context safely per execution and never hold the current tenant in a shared mutable field.

## 8. Plugins and TypeHandlers: Shared Instances Processing Separate Data

### 8.1. One Interceptor Can Serve Many Sessions

A plugin registered in configuration can be invoked by multiple threads. An interceptor with fields like the following is a warning sign:

```java
// Inappropriate state pattern for a shared interceptor.
private long currentTenantId;
private Object currentParameter;
```

A possible execution schedule:

| Time | Thread A | Thread B |
| --- | --- | --- |
| 1 | Writes `currentTenantId=10` | |
| 2 | | Writes `currentTenantId=20` |
| 3 | Reads field to prepare SQL and gets `20` | |

Just one request variable inside a shared component is enough to corrupt data, even when each thread opens its own `SqlSession`.

Appropriate design typically includes:

- Keeping stable plugin options in configuration fields.
- Using local variables for per-invocation data.
- Retrieving parameters from the invocation or a context mechanism with well-managed lifecycles.
- If shared metrics such as counters are genuinely needed, using appropriate concurrent structures and not treating counters as request-specific data.

### 8.2. TypeHandler Is Not a Store for Values Being Converted

A custom TypeHandler can be reused to bind parameters and read results across many sessions. The handler should process passed-in values using local variables, not keeping `lastValue`, `lastStatement`, or `lastResultSet` in instance fields for subsequent calls.

Another example is holding a formatter with internal state that is not thread-safe. The fact that MyBatis successfully registered the handler does not make that formatter thread-safe. When choosing supporting helpers, inspect their concurrency contract and lifecycle.

Stable conversion options can be handler state. Current data values must flow through handler method parameters.

## 9. Caching Is Where Another Layer Needs Distinction

### 9.1. Per-Session Local Cache

Two sessions opened from the same factory do not thereby share a local cache:

```java
try (SqlSession first = factory.openSession();
     SqlSession second = factory.openSession()) {
    boolean sameConfiguration =
        first.getConfiguration() == second.getConfiguration();

    System.out.println(sameConfiguration);
}
```

In default MyBatis factory usage, the expression above normally prints `true`. That only reflects shared configuration; it does not prove the two sessions' executors, transactions, or local caches are the same object.

Within one session, repeating the same statement with matching cache-key criteria can return results from local cache. Keeping a session open too long widens data reuse beyond expectations and prolongs retention of other state.

### 9.2. Second-Level Cache Can Cross Session Boundaries

When a Mapper has a configured second-level cache, results can be shared per the cache mechanism and related namespace. Publishing or evicting cached data is also tied to MyBatis's transaction lifecycle.

Therefore, avoid both extreme conclusions:

- "Every result object belongs exclusively to one session."
- "Same factory means every session sees the exact same latest data."

Cache configuration, how objects are copied or reused, and statement conditions all influence behavior. When receiving a mutable object from cache, do not assume you can mutate it without affecting other callers unless you understand the cache mode.

### 9.3. clearCache Does Not Change Isolation

`session.clearCache()` clears the session's local cache. It does not clear every cache in the system, does not end the transaction, and does not alter the snapshot applied by the database.

If a transaction uses an isolation level with a stable snapshot, re-querying after clearing cache can still see data per that snapshot. Diagnosing stale data requires examining local cache, second-level cache, and database transaction isolation separately.

## 10. Transactions, Batching, and Connections Are Working State

### 10.1. Transactions Do Not Live in Configuration as a Shared Task

Configuration can hold `TransactionFactory` and `DataSource`, yet active transactions belong to task scope and integration style. Two sessions sharing a data source does not mean their operations commit or roll back together.

Nor is a pooled data source a single connection. Physical connections can be returned to the pool and reused by another session. Therefore, define the logical scope of sessions/transactions rather than taking physical connection reuse as evidence that two tasks share state.

### 10.2. Pending Batches Belong to the Execution Executor

`defaultExecutorType=BATCH` is a configuration choice. Update commands queued and awaiting execution are state of the executor serving the active task.

Do not share one batch session across independent import jobs. If you do, one job may flush, commit, or roll back statements just added by another job.

`flushStatements()` pushes pending commands down to JDBC; it does not mean commit. When splitting an import file across multiple sessions or multiple commits, explicitly define atomicity and recovery for each chunk.

### 10.3. Cursors Are Not Shared Resources Like Mapper Definitions

Query definitions can be shared, whereas a cursor actively reading results is bound to execution resources. Do not retain a cursor in a singleton for other requests to keep reading, and do not return a cursor outside the scope where the session has already closed.

Similarly, an active `ResultSet` or `PreparedStatement` must not be stored in `Configuration`, plugins, or handlers for later requests to reuse manually.

## 11. With Spring: Distinguishing Shared Proxies from Actual Sessions

In MyBatis–Spring, services typically inject framework-created Mappers. These Mappers operate via `SqlSessionTemplate`, rather than being pinned to a single standalone session manually opened once at startup.

`SqlSessionTemplate` is designed for safe shared use and coordinates session access per Spring integration. It differs from a stateful `DefaultSqlSession` opened manually by the application.

| Component | Safe to Inject and Share Normally? | Reason |
| --- | --- | --- |
| `SqlSessionFactory` | Yes | Factory creates sessions per configuration |
| `SqlSessionTemplate` | Yes | Integration class coordinating session access |
| Mapper managed by MyBatis–Spring | Yes | Uses the integration layer's session mechanism |
| Manually opened standalone `SqlSession` kept in a field | No | Holds working state and is unsafe for concurrent access |
| Mapper obtained once from a manually opened standalone session | No | Remains bound to that standalone session |

Within an appropriate Spring transaction scope, Mapper calls can use the session bound to that corresponding transaction. For this to work properly, configure matching factory, data source, and transaction manager beans.

Do not manually invoke commit, rollback, or close on `SqlSessionTemplate`. When the framework owns session/transaction lifecycles, the application expresses business boundaries via the framework's transaction mechanism.

Work dispatched to another thread does not automatically inherit the active transaction simply by reusing the same injected Mapper. Transaction scope for asynchronous work must be established according to the actual integration approach.

## 12. ThreadLocal Does Not Solve Lifecycles Automatically

Placing a session or tenant into a `ThreadLocal` binds data to a thread, yet does not automatically bind it properly to a request, a transaction, or an asynchronous task.

In applications using thread pools, one thread can serve multiple requests sequentially. If context is not cleaned up, a later request can pick up the previous request's data. When work hops threads, context may also be missing on the new execution thread.

If a design uses thread-bound context, clearly establish:

1. Who creates and sets the context.
2. Who consumes it and over what duration.
3. Who cleans it up in `finally`, including on error paths.
4. How nested or asynchronous tasks are handled.

In standalone MyBatis, passing parameters explicitly and managing sessions in a clear scope is usually easier to verify than inventing an implicit mechanism. In Spring environments, prefer integrated lifecycle mechanisms instead of holding a standalone session in a custom ThreadLocal uncoordinated with the transaction manager.

## 13. Diagnostic Workflow When State Mixing Is Suspected

### Step 1: Identify Which Object Holds the Value

Locate where the current tenant, user ID, parameters, temporary results, or session are stored. Distinguish local variables, instance fields, static fields, and thread-local context.

### Step 2: Identify Who Shares That Object

An interceptor registered once can receive invocations from many sessions. A singleton service can serve many requests. A parameter object can also be shared by application code, even though MyBatis does not require it.

### Step 3: Identify the Desired Lifecycle of the Value

The current tenant belongs to the call; default timeout belongs to configuration; pending batch commands belong to the executor; a total-query counter belongs to shared metrics. Each category needs a different storage scope.

### Step 4: Inspect Caching and Transactions Separately

If stale values appear, check whether real SQL was sent, which cache the query hit, and what the current isolation level is. Do not assume every stale read comes from a misconfigured registry.

### Step 5: Verify Resource Termination

Confirm manually opened sessions are always closed, cursors are consumed within valid scopes, and exceptions never bypass rollback or context cleanup.

When logging, include task identifiers, statement IDs, or needed lifecycle metadata. Do not dump full connection configs, tokens, or sensitive inputs just to distinguish two sessions.

## 14. Valuable Checks for Scope Design

The scenarios below guide integration testing rather than merely verifying whether a setter was called:

| Scenario | What to Observe |
| --- | --- |
| Two concurrent requests for two tenants with the same project ID | Each request receives only its corresponding tenant's data |
| Two sessions from the same factory | Can share configuration without mixing transactions and local caches |
| One session updates and then rolls back | A fresh session reading data does not see uncommitted changes |
| Plugin running concurrently | One invocation's data is not overwritten by another invocation |
| TypeHandler converting multiple values in parallel | Conversion outcome does not depend on previously processed values |
| Cursor iterated inside and outside resource scope | Design keeps resources alive while reading is needed |
| Request fails mid-way | No leaked session, connection, or tenant context for subsequent tasks |

When using concurrent tests to catch tenant-mixing bugs, ensure the two tasks actually overlap in execution time. Calling two Mapper methods sequentially cannot expose a race condition between threads.

An identity check on `Configuration` is also insufficient to prove concurrency safety. It only confirms configuration sharing; whether plugins, handlers, and application code respect scopes must be examined separately.

## 15. Reinforcement Exercises

### Exercise 1: Classifying State

Classify the items: default timeout, transfer amount, registered TypeHandler, pending batch commands, Mapper definition, and an actively iterating cursor.

**Hint:** timeout, TypeHandler registration, and Mapper definition belong to shared configuration. Transfer amount belongs to the call/business operation; pending batches belong to the executor; cursor belongs to result reading with live resources.

### Exercise 2: Finding Bugs in a Singleton Service

A service has two fields `SqlSession session` and `long tenantId`. Each request assigns the new tenant and then invokes a Mapper from that session. Point out two independent bug groups.

**Hint:** the standalone session is shared across multiple tasks; the current tenant is also overwritten across requests. Fixing only one of the two fields does not resolve the full issue.

### Exercise 3: Explaining Cache Results

Two calls in the same session return the exact same Java object. Can we conclude `ResultMap` is caching the request's object?

**Hint:** no. `ResultMap` is mapping metadata; local cache can retain and return results. Distinguish mapping definitions from where actual results are cached.

### Exercise 4: Evaluating a Runtime Mutation

One request needs a longer timeout, so it calls `factory.getConfiguration().setDefaultStatementTimeout(60)` and intends to set it back to `5` afterward. Does this design keep the timeout isolated per request?

**Hint:** no. The request is mutating shared configuration, potentially affecting components being created or reading configuration concurrently. Express differences at a scope explicitly supported by MyBatis or the integration layer, such as setting timeout on the appropriate statement, instead of using setter pairs to simulate per-request context.

## 16. Principles to Uphold

Finalize configuration and registries before serving concurrent work. Share the factory within its designed scope while keeping standalone sessions short-lived and bound to a unit of work.

Pass parameters per call; keep plugins and TypeHandlers free of temporary request data in shared fields. Establish clearly who owns commit, rollback, cursors, and closing resources.

When encountering mixed data or stale data, check configuration metadata, session state, call state, shared caches, and database isolation separately. Understanding each object's true lifecycle is the foundation for implementing Mappers, dynamic SQL, caching, batching, and Spring Boot integration consistently.