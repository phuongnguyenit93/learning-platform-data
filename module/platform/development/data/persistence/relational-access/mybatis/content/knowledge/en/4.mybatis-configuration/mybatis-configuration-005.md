# DataSource UNPOOLED, POOLED, JNDI, and External Connection Sources

## 1. Where Does DataSource Sit in MyBatis?

In the **MYBATIS** module, Java applications write SQL explicitly and use Mappers, SqlSession, resultMap, dynamic SQL, or TypeHandlers to execute and map data. Before an SQL statement reaches the database, MyBatis must obtain a JDBC connection. `DataSource` is the entry point providing that connection.

This lesson belongs to the **Configuration** chapter and focuses on four ways of supplying a connection source:

- `UNPOOLED`: creates connections without using a MyBatis pool.
- `POOLED`: uses MyBatis's built-in connection pool.
- `JNDI`: looks up a DataSource already registered by the runtime environment.
- External DataSource passed into MyBatis, such as a pool managed by the application or Spring.

This choice affects connection acquisition latency, resource limits, behavior under rising load, connection release, and shutdown responsibilities. It must also coordinate properly with transactions, batching, testing, and operations.

After this lesson, you should be able to identify **who creates the DataSource, who borrows connections, who manages transactions, and who closes resources** under each option.

## 2. Distinguishing DataSource, Connection, SqlSession, and Transactions

```mermaid
flowchart TD
    A[Application calls Mapper] --> B[SqlSession and Executor]
    B --> C[Transaction management mechanism]
    C --> D[DataSource]
    D --> E[JDBC Connection]
    E --> F[Database]
```

| Component | Primary Responsibility |
| --- | --- |
| DataSource | Supplies connections according to its implementation |
| Connection | Executes JDBC operations over a supplied connection |
| SqlSession | Coordinates execution of MyBatis operations within a unit of work |
| Transaction manager / transaction mechanism | Coordinates commit, rollback, and transaction lifecycle |
| Connection pool | Holds, lends, reclaims, and manages a set of connections for reuse |

A DataSource may or may not be pooled. JNDI is a mechanism for looking up objects by name, not the name of a pooling algorithm. A MyBatis factory can use a DataSource it was configured to create or an existing DataSource supplied from outside.

Calling `openSession()` should also not be interpreted as guaranteeing immediate creation of a new physical connection. Depending on the execution path and integration mechanism, a connection may only be acquired when work actually needs database access.

## 3. Configuring DataSource in a MyBatis Environment

In MyBatis core configuration, DataSource resides inside an Environment alongside a transaction manager:

```xml
<environments default="learning">
    <environment id="learning">
        <transactionManager type="JDBC"/>
        <dataSource type="UNPOOLED">
            <property name="driver" value="${db.driver}"/>
            <property name="url" value="${db.url}"/>
            <property name="username" value="${db.username}"/>
            <property name="password" value="${db.password}"/>
        </dataSource>
    </environment>
</environments>
```

The snippet above is part of a valid `<configuration>` document. `${db...}` values must be supplied via an appropriate properties mechanism at initialization. Never put real passwords into the codebase just to complete a configuration.

The two lines have independent roles:

```text
transactionManager → how transactions are coordinated
DataSource         → how connections are provided
```

Using a pool does not determine commit/rollback boundaries. Using a container-provided DataSource also does not prove a distributed transaction is configured properly.

For the verification query examples in this lesson, PostgreSQL is assumed as the database. For another DBMS, choose the corresponding driver, URL, and probe query.

## 4. UNPOOLED — Connections Not Held in a MyBatis Pool

### 4.1. How It Works

With `UNPOOLED`, MyBatis uses a DataSource without a mechanism to retain a set of connections for reuse across tasks. When a new connection is needed in normal usage, the DataSource creates one via the JDBC driver; closing the connection does not return it to a MyBatis pool.

```text
Task A → acquire connection → use → close
Task B → acquire connection → use → close
```

Within the same session/transaction that has acquired a connection, multiple SQL statements can still share that connection. `UNPOOLED` does not mean every SQL statement in the same transaction necessarily opens a separate physical connection.

### 4.2. Sample Configuration

```xml
<dataSource type="UNPOOLED">
    <property name="driver" value="org.postgresql.Driver"/>
    <property name="url" value="${db.url}"/>
    <property name="username" value="${db.username}"/>
    <property name="password" value="${db.password}"/>
</dataSource>
```

The JDBC driver must be on the runtime classpath. Changing `type` does not download drivers or create databases.

### 4.3. Understandable Use Cases

UNPOOLED is convenient for short learning programs, CLI tools running few operations, or experiments avoiding pool lifecycle complexity. Evaluate connection-establishment overhead before using it under heavy load.

Each connection creation may involve network setup, authentication, and database session initialization. With many short, repeated tasks, this cost can account for a significant share of processing time.

UNPOOLED also lacks a pool's connection-limiting queue. An application opening many concurrent connections can still hit database connection limits. Without a pool, load throttling must be addressed at the relevant layers.

## 5. POOLED — MyBatis's Built-In Pool

### 5.1. Borrowing and Returning Mechanism

With `POOLED`, the DataSource maintains connections for reuse. Tasks borrow a logical connection, execute SQL, and return it according to the pool's mechanism.

```mermaid
flowchart LR
    A[Task A] --> P[Pool]
    B[Task B] --> P
    C[Task C] --> P
    P --> D[Physical connection 1]
    P --> E[Physical connection 2]
    P --> F[Additional physical connections within limit]
```

When the caller closes a borrowed connection, the pool can reclaim the physical connection rather than closing it immediately. A physical connection can still be discarded if it becomes invalid, when pool state changes, or when the pool is shut down.

Having a pool does not remove the requirement to close SqlSessions. Unreleased sessions can keep connections in a borrowed state, forcing other tasks to wait.

### 5.2. Sample Configuration for Lab Exercises

```xml
<dataSource type="POOLED">
    <property name="driver" value="org.postgresql.Driver"/>
    <property name="url" value="${db.url}"/>
    <property name="username" value="${db.username}"/>
    <property name="password" value="${db.password}"/>

    <property name="poolMaximumActiveConnections" value="5"/>
    <property name="poolMaximumIdleConnections" value="2"/>
    <property name="poolMaximumCheckoutTime" value="20000"/>
    <property name="poolTimeToWait" value="20000"/>
    <property name="poolPingEnabled" value="false"/>
</dataSource>
```

These numbers form an illustrative configuration for experimentation, not recommended production values. Tune according to load, instance count, connection hold duration, and database limits.

### 5.3. Meaning of Properties

| Property | Usage Meaning |
| --- | --- |
| `poolMaximumActiveConnections` | Limit on connections actively lent out by the pool |
| `poolMaximumIdleConnections` | Limit on idle connections retained for reuse |
| `poolMaximumCheckoutTime` | Checkout duration threshold related to the pool's handling of connections held too long |
| `poolTimeToWait` | Pool wait interval on the connection-acquisition wait path, in milliseconds |
| `poolPingEnabled` | Enables connection validation via ping under the pool's mechanism |
| `poolPingQuery` | SQL used for ping when that mechanism is active |
| `poolPingConnectionsNotUsedFor` | Unused-duration threshold triggering ping checks, in milliseconds |

Do not equate `poolTimeToWait` with a guarantee that the entire application call will definitely fail after that exact duration. Also do not treat `poolMaximumCheckoutTime` as an SQL statement timeout or business transaction deadline. Read and verify the exact behavior of the pool in use when designing time limits.

### 5.4. Connection Pinging

For PostgreSQL, an illustrative snippet when ping is enabled:

```xml
<property name="poolPingEnabled" value="true"/>
<property name="poolPingQuery" value="SELECT 1"/>
<property name="poolPingConnectionsNotUsedFor" value="60000"/>
```

The ping query must be valid for the DBMS and account permissions. Connection validation has overhead; do not assume pinging as often as possible is always better.

Pinging also does not prove a business query will succeed. Even after a valid check, the connection or database can still fail at the next execution step.

### 5.5. When Connections Are Held Too Long

A long transaction can hold a connection throughout its work. If a service calls slow network APIs or waits for user interaction within that scope, the pool can be exhausted even when individual SQL queries run fast.

Shorten transaction scopes according to consistency requirements, audit exception branches, and ensure resources are closed. Increasing connection count only helps when connection capacity is the true bottleneck—it does not fix leaks or slow queries.

## 6. JNDI — Acquiring an Environment-Registered DataSource

### 6.1. JNDI Solves Connection Source Discovery

In some container or application server environments, a DataSource is created and registered under a JNDI name. MyBatis looks up that name instead of constructing a DataSource from driver, URL, and password in its own configuration.

```text
Container creates and manages DataSource
    → registers JNDI name
        → MyBatis lookup
            → uses existing DataSource
```

The looked-up DataSource may itself be a container-managed pool. `type="JNDI"` does not create a new pool and says nothing about that pool's size.

### 6.2. Configuration Example

```xml
<environments default="container">
    <environment id="container">
        <transactionManager type="JDBC"/>
        <dataSource type="JNDI">
            <property name="data_source"
                      value="java:comp/env/jdbc/LearningDB"/>
        </dataSource>
    </environment>
</environments>
```

`java:comp/env/jdbc/LearningDB` is an example; the deployment environment must actually register the corresponding resource. MyBatis's JNDI DataSourceFactory property is named `data_source`; do not arbitrarily rename it to `name` or `url`.

Depending on the naming context, configuration may require `initial_context` or JNDI environment properties. Values must follow the container's contract; do not copy names from another machine assuming they exist.

### 6.3. Why Does the Example Use the JDBC Transaction Manager?

Container-supplied DataSources do not automatically mean all operations participate in JTA or distributed transactions. The example above illustrates a case where the application still manages local JDBC transactions over the looked-up connection source.

If the environment genuinely manages transactions externally, configure the corresponding transaction mechanism. In MyBatis core, `MANAGED` is an option for externally managed transaction scenarios; commit/rollback decisions no longer work like the direct JDBC example.

A setting that may appear when the container contract requires MyBatis not to close connections:

```xml
<transactionManager type="MANAGED">
    <property name="closeConnection" value="false"/>
</transactionManager>
```

Use that setting only when you know which party will release the connection. Do not use `closeConnection=false` as a general "optimization," because it can break resource-release responsibility in other models.

### 6.4. Why Lookup Fails When Running Java Main

A plain Java program typically lacks an application server's naming context and JNDI DataSource. A lookup failure there does not prove PostgreSQL is down; the resource may simply not be registered in the current environment.

When moving from a container to a test harness, provide an appropriate naming environment or select another way to supply the DataSource for the test.

## 7. External DataSource — Reusing an Existing Connection Source

### 7.1. When to Use This Approach

An application may already have a DataSource created by bootstrap code, a DI container, or a framework. Instead of creating another pool inside MyBatis, pass that object directly into configuration.

The key benefit is a single configuration source and a clear lifecycle owner. The pool can be monitored, configured, and closed through the application's shared mechanism.

External pools have different property names and contracts. Do not pass MyBatis's `poolMaximumActiveConnections` to another pool expecting the same effect.

### 7.2. Java Example Depending Only on the DataSource Interface

The snippet below assumes the caller already created an appropriate PostgreSQL DataSource. It does not create or close the caller's pool:

```java
package example.mybatis;

import javax.sql.DataSource;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class ExternalDataSourceMyBatis {
    public interface ProbeMapper {
        @Select("SELECT 1")
        int selectOne();
    }

    private ExternalDataSourceMyBatis() {
    }

    public static SqlSessionFactory create(DataSource dataSource) {
        if (dataSource == null) {
            throw new IllegalArgumentException("DataSource must not be null");
        }
        Environment environment = new Environment(
                "external", new JdbcTransactionFactory(), dataSource);
        Configuration configuration = new Configuration(environment);
        configuration.addMapper(ProbeMapper.class);
        return new SqlSessionFactoryBuilder().build(configuration);
    }
}
```

Using the factory in plain Java:

```java
SqlSessionFactory factory = ExternalDataSourceMyBatis.create(dataSource);
try (SqlSession session = factory.openSession()) {
    int value = session.getMapper(
            ExternalDataSourceMyBatis.ProbeMapper.class).selectOne();
    if (value != 1) {
        throw new IllegalStateException("Probe check result mismatch");
    }
}
```

`SqlSessionFactory` and `SqlSession` here belong to package `org.apache.ibatis.session`. The example uses `JdbcTransactionFactory` for plain Java; do not use this exact configuration to override Spring-managed transactions.

If the caller passes the same DataSource to two factories, the two factories do not create two separate pools. They share the passed connection source; total actual resources depend on that DataSource and any other sources existing in the application.

### 7.3. Do Not Wrap One Pool Inside Another Pool

A hard-to-manage design is creating a pooled DataSource and then layering another pool on top of it. The two layers can have different queues, validation checks, and lifecycles, complicating resource monitoring and error handling.

MyBatis needs a suitable DataSource, not an extra pool at every layer. When an environment-managed pool already exists, prioritize reusing that object properly.

## 8. DataSource in Spring Boot and MyBatis-Spring

In a Spring application, the DataSource is typically managed as a bean. MyBatis-Spring uses that DataSource to coordinate sessions with the Spring transaction context.

`SqlSessionFactoryBean` is the integration component that builds the factory. A manual configuration example can pass the DataSource as follows:

```java
@Bean
public SqlSessionFactory sqlSessionFactory(DataSource dataSource)
        throws Exception {
    SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
    factoryBean.setDataSource(dataSource);
    return factoryBean.getObject();
}
```

Types belong to `org.springframework.context.annotation.Bean`, `javax.sql.DataSource`, `org.apache.ibatis.session.SqlSessionFactory`, and `org.mybatis.spring.SqlSessionFactoryBean`.

This only illustrates passing the connection source, not the entire application configuration: Mapper XML, Mapper scanning, and other components still need project-specific setup. If auto-configuration already creates the right factory, do not add a manual bean just to duplicate the work.

### Points to Keep Right

- The DataSource used by MyBatis must align with the corresponding transaction manager.
- Let MyBatis-Spring perform integrated transaction management; do not manually insert session commit/rollback calls in services as in plain Java.
- Do not expect `<environments>` in core XML to override a DataSource configured via the integration mechanism.
- With multiple DataSources, the links between each Mapper group, factory, and transaction manager must be explicit.
- When using a JNDI DataSource looked up by Spring, MyBatis can still just receive an external DataSource bean; there is no need to re-lookup via JNDI in MyBatis XML.

When using Spring JDBC transactions, the transaction manager and factory configuration must use the matching connection source so operations actually participate in the same transaction. Two objects created with the same URL are not enough to guarantee they share a transaction context.

## 9. Auto-Commit and Isolation Are Not Pool-Only Features

The DataSource or driver may supply default connection state. When MyBatis or a framework opens a transaction, it can configure auto-commit and isolation according to how it is invoked.

Plain Java example:

```java
try (SqlSession session = sessionFactory.openSession(false)) {
    // Perform write operations for the same unit of work.
    // Commit when all succeed, roll back along the error path.
}
```

`false` requests non-auto-commit mode for the session along that usage path. Opening the session like this alone does not make write operations succeed; the caller must still perform full transaction handling.

Questions to answer:

1. Who decides auto-commit in the current flow?
2. Who calls commit/rollback or coordinates the external transaction?
3. When a connection returns to the pool, what state is restored per the pool/framework contract?
4. If business code changes schema, read-only mode, or isolation, how is that change managed and restored?

Never leave per-request state on a connection reused by another request. Exact state-reset behavior must be verified against the pool and integration mechanism in use.

## 10. Resource Ownership and Closing

| Model | Who Creates the Connection Source? | What Must Tasks Typically Release? | Who Handles Shutdown? |
| --- | --- | --- | --- |
| UNPOOLED in MyBatis core | MyBatis configuration | Sessions/connections per the JDBC mechanism in use | Application component owning related resources |
| POOLED in MyBatis core | MyBatis configuration | Return connections by ending session scope properly | Component owning the pool |
| Container JNDI | Container or naming environment | Per configured transaction and allocation mechanism | Container / connection source owner |
| External pool created by Java bootstrap | Bootstrap code | Work sessions; do not close the whole pool after each call | Pool lifecycle-management code |
| DataSource bean in Spring | Spring config or integrated source | Spring session/transaction mechanism | Bean lifecycle or external owner |

`DataSource` is a connection-supplying interface; it does not guarantee every implementation exposes the same pool-closing method. Do not arbitrarily call a `close()` method on any DataSource via random casting.

With MyBatis's built-in `org.apache.ibatis.datasource.pooled.PooledDataSource`, `forceCloseAll()` closes connections managed by the pool. That is a lifecycle operation for the pool owner—never call it after each query, as it can disrupt concurrent work using the pool.

`SqlSessionFactory` is not a closable resource like SqlSession via a standard `close()` contract. The application must properly manage underlying resources it created, especially when re-initializing in tests or shutting down the process.

Do not close a shared JNDI DataSource if the container owns it. Also avoid having two components each assume the other will close an application-created pool.

## 11. Verifying the Connection Source by Level

### Level 1: Configuration and Dependencies

Verify:

- The driver is on the runtime classpath if the environment requires the application to supply it.
- URL, account, and password source come from the right environment.
- The right environment is selected.
- For JNDI, the lookup name exists and returns an appropriate DataSource object.
- For an external source, the factory receives the expected bean/object.

### Level 2: Borrow, Use, and Return One Connection

A minimal JDBC check with PostgreSQL:

```java
try (java.sql.Connection connection = dataSource.getConnection();
     java.sql.PreparedStatement statement =
             connection.prepareStatement("SELECT 1");
     java.sql.ResultSet result = statement.executeQuery()) {
    if (!result.next() || result.getInt(1) != 1) {
        throw new IllegalStateException("JDBC check failed");
    }
}
```

This step verifies the DataSource → JDBC → database path for that run. It does not check Mapper XML or MyBatis resultMaps.

### Level 3: Querying via MyBatis

Use a minimal Mapper such as `ProbeMapper` from earlier, opening and closing sessions properly. Check concrete results rather than merely confirming no exception was thrown.

### Level 4: Errors and Transactions

In a test environment, run a multi-step write operation, intentionally fail one step, and verify rollback using a new session. This checks coordination between the connection source and transaction mechanism.

### Level 5: Concurrent Load and Recovery

Measure while multiple tasks borrow connections concurrently. Test cases where idle connections are closed by the network or database, and observe how subsequent tasks are handled.

A single successful `SELECT 1` at startup does not prove the pool will work properly after long idle periods or during peak load.

## 12. Reading Timeouts Correctly

| Time Limit | What It Primarily Controls |
| --- | --- |
| Connection wait | Task waiting for a connection source to have an available connection |
| Connection establishment | Creating a new physical connection |
| Statement execution | Time a JDBC statement is allowed to run per supported mechanism |
| Lock wait | Time waiting on lock resources inside the database |
| Transaction | Time scope of the transaction unit |
| Request | Total duration of the request at the application layer |

Property names, units, and guarantees depend on the providing component. Do not copy a pool millisecond value into a seconds-based property without converting.

A request can time out while the database is still executing if cancellation and timeouts across layers are not coordinated. Observe both application and database state, not just the error returned to the client.

## 13. Sizing and Observing a Pool

When choosing connection limits, consider at minimum:

- Total connection limit of the database.
- Number of application instances and pools per instance.
- Connections reserved for operations tools, migrations, and other applications.
- Average and tail duration each task holds a connection.
- Concurrent load, worker thread limits, and wait behavior when the pool is exhausted.

For example, three instances, each with a pool capped at 10 connections, may require up to 30 connections total for that pool group—plus other connection consumers. If multiple factories share one pool, do not multiply the limit just because there are multiple factories.

Monitor signals if the pool exposes them:

| Signal | Initial Interpretation |
| --- | --- |
| Active connections frequently hit the limit | High demand, long holds, or leaks to investigate |
| Waiting task count rises | Connection source cannot keep up or queries/transactions are prolonged |
| Connection borrow time rises | Bottleneck may precede SQL execution |
| High connection creation/destruction | Inspect environment timeouts, validation, and lifecycle config |
| Many connections idle for long periods | May be over-provisioned, though check actual load cycles |

Caching can reduce some SQL executions, but does not fix a write path holding transactions too long. Batching can reduce command-sending overhead, while also holding connections and locks longer if batch boundaries are unsuitable. Measure across the entire unit of work.

## 14. Comparison Table for Decision-Making

| Option | DataSource Creator | Connection Reuse | Illustrative Use Case | Things to Verify |
| --- | --- | --- | --- | --- |
| UNPOOLED | MyBatis core | No MyBatis pool | Single-query learning program | Connection-open cost and concurrency limits |
| POOLED | MyBatis core | Built-in pool | Learning borrow/return mechanics and pool tuning | Limits, validation, pool lifecycle |
| JNDI | Environment resource registry | Per looked-up DataSource | App running in container with shared resources | JNDI name, ownership, transactions |
| External | Bootstrap/framework/container | Per supplied implementation | App already has a managed DataSource | No duplicate pool, matching transaction manager |

There is no right choice based solely on lines of configuration. The choice must match the project's deployment model and operational capabilities.

## 15. Common Errors and Triage

| Symptom | Question to Check First |
| --- | --- |
| Driver not found | Do runtime classpath and classloader contain the right driver? |
| JNDI lookup fails | Does the resource name exist in the current naming context? |
| Program is slow before SQL appears | Waiting for a connection or waiting to open a new connection? |
| Pool exhausted after repeated calls | Are sessions closed on every error branch? |
| SQL is fast yet active count stays high | Are transactions holding connections during non-DB work? |
| Pool settings seem to have no effect | Do properties belong to the actual implementation and DataSource in use? |
| Rollback does not cover multiple Mappers | Do they share the same transaction context and matching connection source? |
| Background resources remain on shutdown | Has the pool creator configured resource cleanup? |
| Every call creates more connections | Is the factory/DataSource being recreated per request? |

Do not treat every issue by increasing pool size or enabling auto-commit. Increasing the pool can shift pressure onto the database; enabling auto-commit can break atomicity of multi-step operations.

## 16. Practice Exercises

### Exercise 1: Comparing UNPOOLED and POOLED

Run the same short workload under both configurations in a test environment. Each task opens and closes its own session, while the factory is created once per test configuration.

Observe connection-acquisition time, query time, and signs of reuse at the connection source. Do not infer physical connection identity solely from Java proxy object identity, because a pool can create a new wrapper per borrow.

### Exercise 2: Holding Connections Intentionally

In a lab with a small pool limit, have several tasks hold connections for a controlled duration while another task requests a connection. Observe queueing or pool behavior.

After the experiment, ensure all resources are released. Never run this experiment against a pool serving real users.

### Exercise 3: Using an External DataSource

Create a DataSource using your project's mechanism and pass it into MyBatis Java configuration. Verify the factory references that exact source and that closing a session does not close the entire shared source.

Document which component is responsible for closing the pool when the program stops.

### Exercise 4: Describing the JNDI Model

If you have a container providing JNDI, verify the lookup name and run a probe query. Without such an environment, describe the configuration the container must provide rather than inventing a JNDI name in XML and treating it as existing.

In both cases, state the connection source and transaction mechanism separately.

## 17. Self-Check Questions

1. Why does UNPOOLED not mean every SQL statement in the same transaction uses a separate connection?
2. When calling `close()` on a pooled connection, what differs from closing an unpooled connection?
3. Why should `poolTimeToWait` not be treated as the timeout for an entire request?
4. How does JNDI lookup differ from creating a pool?
5. When can a DataSource from JNDI still pair with local JDBC transactions?
6. Why is having the same URL insufficient to prove two Mappers participate in the same Spring transaction?
7. Who is permitted to close a pool owned by the container?
8. Do multiple factories sharing one DataSource automatically create multiple pools?
9. Why does one successful ping not guarantee the next business query will succeed?
10. When a pool is exhausted, what should you inspect before raising connection limits?

A sound configuration foundation means knowing the actual connection source, borrow/return scope, and resource ownership. From there, decisions around transactions, batching, caching, and MyBatis performance can be tested and operated consistently.