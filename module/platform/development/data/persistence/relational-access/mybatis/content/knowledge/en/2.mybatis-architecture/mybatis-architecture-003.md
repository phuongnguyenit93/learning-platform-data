# SqlSessionFactory and Usage Scope

## 1. Position of SqlSessionFactory in the MyBatis Architecture

In the **MYBATIS** module, a Java application writes SQL explicitly and uses MyBatis to map parameters and results consistently. For Mappers, `resultMap`, dynamic SQL, TypeHandlers, transactions, caching, or batching to operate under the same configuration, the application needs a stable instantiation point. `SqlSessionFactory` fulfills that role: creating `SqlSession` instances based on the built MyBatis configuration.

This lesson belongs to the **Architecture** chapter and focuses on the questions: when to create the factory, where to keep it, whether it can be shared, and how using it differs from using a working session.

An initial way to picture it:

> The factory is where sessions are created according to a set of configurations; a session is where the application performs data access work within a specific scope.

A factory is not an open JDBC connection, not a transaction, and not a place holding data specific to each request.

After this lesson, you should be able to do three things:

- Choose the right lifecycle for `SqlSessionFactoryBuilder`, `SqlSessionFactory`, `SqlSession`, and Mappers.
- Create and use a factory in standalone Java without leaking sessions or sharing sessions across threads.
- Recognize the lifecycle management taken over by MyBatis-Spring when integrating with Spring Boot.

## 2. Initialization and Execution Chain

```mermaid
flowchart TD
    A[MyBatis configuration and connection properties] --> B[SqlSessionFactoryBuilder]
    B --> C[Long-lived SqlSessionFactory]
    C --> D[SqlSession for one unit of work]
    D --> E[Mapper obtained from the session]
    E --> F[Mapped statement and parameters]
    F --> G[JDBC and database]
    G --> H[Map results back to Java]
    H --> E
```

This chain has two phases to distinguish.

**Initialization phase:** the application reads configuration, processes Mappers, and creates structures needed for execution. The factory is built in this phase and retained for long-term use.

**Work-processing phase:** the application opens a session, retrieves Mappers, invokes methods, decides to commit or rollback if managing transactions directly, and then closes the session.

There is no need to rebuild the factory to run another query. The same factory can create many independent sessions serving multiple tasks or multiple threads.

## 3. Distinguishing the Scope of Four Objects

| Object | Role | Usually Appropriate Scope | Usage Rule |
| --- | --- | --- | --- |
| `SqlSessionFactoryBuilder` | Builds the factory from configuration | One-time initialization | No need to keep after use |
| `SqlSessionFactory` | Creates sessions according to configuration | Application lifecycle or corresponding configuration | Share the initialized factory; keep configuration stable |
| Direct `SqlSession` | Executes work, coordinates executor and transaction | One short unit of work | Do not share across threads; always close |
| Mapper obtained from direct `SqlSession` | Proxy calling statements through the session | Does not exceed session lifecycle | Do not retain after the session closes |

### SqlSessionFactoryBuilder Is Not a Business Component

The builder serves factory construction. Keeping the builder inside every service or invoking it before every query mixes initialization with business processing.

### The Factory Usually Lives Long, the Session Usually Lives Short

An application can keep one factory for the entire runtime if there is only one data access configuration. Each time a unit of work needs to be performed, the application obtains a new session from the factory.

A unit of work can consist of one read query or multiple write operations in the same transaction. There is no mandatory rule that one session always corresponds to exactly one SQL statement.

### Mappers Must Be Distinguished by How They Are Obtained

A Mapper obtained via `session.getMapper(...)` is bound to that session. A Mapper injected via MyBatis-Spring normally goes through Spring's session management mechanism; do not mechanically apply the direct-Mapper retention rule to this integration case.

## 4. What Does the Factory Hold?

From a usage perspective, the factory associates with a `Configuration` object containing information such as:

- Mapped statements corresponding to SQL operations.
- Result maps and type-mapping metadata.
- Registered type aliases, TypeHandlers, and plugins.
- Settings for executors, mapping, and caching.
- The active environment, including the DataSource and corresponding transaction management mechanism.

A factory is built for one selected environment. Having multiple `<environment>` elements in XML does not make every `openSession()` call pick an arbitrary database.

The factory does not hold the logged-in user's email, current search filters, or the amount of an order being created. Those values belong to the Mapper call's parameters or business context, not shared configuration.

### Configuration Should Remain Stable After Initialization

The fact that a factory can be shared does not mean every object reachable via configuration is automatically safe under concurrent modification. Do not add Mappers, swap Environments, or replace TypeHandlers while threads are executing normal queries.

Plugins, TypeHandlers, and custom components can be used simultaneously by multiple sessions. They must be designed appropriately, avoiding storing per-request mutable state in shared fields.

The `getConfiguration()` method is useful for inspection or integration, but it should not be turned into a settings board that individual requests edit at will.

## 5. Why Not Create a Factory for Every Query?

Building a factory can involve reading resources, parsing XML, registering statements, mappings, and extension components. This is reusable initialization work.

If a factory is built for every query:

1. Initialization cost is repeated.
2. Configurations and cache components may be recreated unnecessarily.
3. When each build also creates a separate pooled DataSource, the number of pools and connection resources can grow unexpectedly.
4. Closing resources at the end of the lifecycle becomes difficult to control.
5. Requests may use different configurations if configuration resources change between builds.

Distinguish two situations: building an additional factory referencing the same DataSource does not necessarily create another pool; building an additional configuration with its own pooled DataSource creates a corresponding extra pool. In either situation, initializing a factory per query is still usually the wrong scope.

A suitable model for standalone Java:

```text
Application startup
  └─ create DataSource/configuration and SqlSessionFactory once
      ├─ task A → open session A → execute → close session A
      ├─ task B → open session B → execute → close session B
      └─ task C → open session C → execute → close session C
Application shutdown
  └─ close resources owned by the application
```

## 6. Initialization Example in Standalone Java

The example uses a simple table:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(200) NOT NULL
);
```

Assume the project already has the MyBatis library, an appropriate JDBC driver, and resources on the classpath. There is no need to change the project's library version just to apply the lifecycle principles in this example.

### 6.1. MyBatis Configuration

Resource `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <environments default="learning">
        <environment id="learning">
            <transactionManager type="JDBC"/>
            <dataSource type="POOLED">
                <property name="driver" value="${db.driver}"/>
                <property name="url" value="${db.url}"/>
                <property name="username" value="${db.username}"/>
                <property name="password" value="${db.password}"/>
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper class="example.mybatis.CustomerMapper"/>
    </mappers>
</configuration>
```

The `${db...}` entries in the example are configuration placeholders resolved from initialization properties. They differ from putting `${...}` into SQL to substitute user input text directly.

Connection values must be supplied per environment. Do not hardcode real passwords in source code just to make the example run faster. The `POOLED` type here helps illustrate the relationship with DataSource; when using a pool provided by a framework or environment, pool configuration and ownership differ.

### 6.2. Minimal Mapper

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface CustomerMapper {
    @Select("SELECT name FROM customers WHERE id = #{id}")
    String findNameById(@Param("id") long id);

    @Update("UPDATE customers SET email = #{email} WHERE id = #{id}")
    int updateEmail(@Param("id") long id,
                    @Param("email") String email);
}
```

The `#{...}` entries in SQL are bound parameters. A Mapper declared in XML instead of annotations still follows the same factory and session lifecycle principles.

### 6.3. Factory-Building Method at Startup

```java
package example.mybatis;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MyBatisBootstrap {
    private MyBatisBootstrap() {
    }

    public static SqlSessionFactory create(Properties dbProperties) {
        try (InputStream input =
                 Resources.getResourceAsStream("mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder()
                    .build(input, "learning", dbProperties);
        } catch (IOException exception) {
            throw new IllegalStateException(
                    "Unable to read MyBatis configuration", exception);
        }
    }
}
```

`dbProperties` must contain appropriate `db.driver`, `db.url`, `db.username`, and `db.password` keys. The function above only closes the resource stream used to read the configuration; it does not open a business session to keep around.

The application's startup class calls `create(...)` once and passes the factory to services that need it. The `create(...)` method itself does not enforce a singleton: if you call it per request, you are still building multiple factories.

Mapper or configuration parsing errors usually appear when building the factory. However, building the factory successfully does not always prove the database is ready: depending on the DataSource and initialization style, a connection may only be acquired when executing the first task. Checking connectivity is a separate intentional step.

## 7. Using the Factory to Open a Session for Reading Data

```java
package example.mybatis;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class CustomerReader {
    private final SqlSessionFactory sessionFactory;

    public CustomerReader(SqlSessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public String findName(long customerId) {
        try (SqlSession session = sessionFactory.openSession()) {
            CustomerMapper mapper =
                    session.getMapper(CustomerMapper.class);
            return mapper.findNameById(customerId);
        }
    }
}
```

The important point lies in where the variables live:

- `sessionFactory` is a field reused across calls.
- `session` is a local variable of the unit of work.
- `mapper` is obtained and used while the session is open.
- `try-with-resources` guarantees the session is closed when the block ends, even if an exception occurs.

Do not store `session` in a shared service field. Nor return the Mapper directly to the caller for use after the `try` block has ended.

The example returns a `String` that has been completely read. When using a Cursor or lazy-loading mechanism, the data may still depend on open resources; usage scope must be designed separately. Do not open a session inside a method and then return a Cursor to the caller after closing that session.

## 8. Session Scope and Transaction Boundaries

`openSession()` disables auto-commit by default. With direct MyBatis usage, the application needs to manage commit and rollback appropriately for write operations.

Email update service example:

```java
package example.mybatis;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class CustomerWriter {
    private final SqlSessionFactory sessionFactory;

    public CustomerWriter(SqlSessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public void changeEmail(long customerId, String newEmail) {
        if (newEmail == null || newEmail.trim().isEmpty()) {
            throw new IllegalArgumentException("Email must not be blank");
        }

        try (SqlSession session = sessionFactory.openSession(false)) {
            try {
                CustomerMapper mapper =
                        session.getMapper(CustomerMapper.class);
                int affectedRows = mapper.updateEmail(customerId, newEmail);
                if (affectedRows == 0) {
                    throw new IllegalStateException(
                            "No rows were updated");
                }
                session.commit();
            } catch (RuntimeException exception) {
                session.rollback();
                throw exception;
            }
        }
    }
}
```

The example only illustrates lifecycle control. How the driver computes affected row counts, including when the new value equals the old value, must be checked against the database and driver configuration. Do not interpret `0` as an overly specific business conclusion without verifying that contract.

### Multiple Mappers in One Unit of Work

If business logic needs to update a customer and record an audit event in the same database, two Mappers can be obtained from the same session and committed after both operations succeed.

```text
One SqlSession
  ├─ CustomerMapper.updateEmail(...)
  ├─ AuditMapper.insertEvent(...)
  └─ commit if both succeed; rollback on failure
```

If each method opens its own session and commits separately, they do not naturally become an atomic transaction simply because they use the same factory.

Nor should a session be kept open throughout the entire time a user fills out a form. An overly long-lived session and transaction can prolong resource holding, increase wait times, and make observed data less predictable.

## 9. Factory, Session, Connection, and Pool Are Four Distinct Concepts

| Concept | Question It Answers |
| --- | --- |
| `SqlSessionFactory` | Which configuration is used to create sessions? |
| `SqlSession` | In which session is the current work executed? |
| JDBC Connection | Through which connection are statements sent to the database? |
| Connection pool | How are connections allocated and reused? |

Calling `openSession()` should not be understood as definitely creating a new physical connection immediately. Acquiring a connection can take place when the session needs to access the database; if there is a pool, a connection may be borrowed from the pool.

When closing a session in a standard JDBC configuration, transaction and connection resources are handled according to the configured management mechanism. With a pool, closing the borrowed connection object usually returns the connection to the pool rather than immediately closing the physical connection. In an externally managed transaction environment, actual closing responsibility must follow the integration mechanism.

Therefore:

- Do not use the number of factories to deduce the number of active connections.
- Do not use the number of created sessions to assert the number of open physical connections.
- Do not solve a session leak by increasing pool size before finding where resources fail to close.
- Do not hold multiple sessions actively accessing the database when only one sequential unit of work is needed.

## 10. Sharing a Factory Across Multiple Threads

A factory is designed to be shared after proper initialization and safe publication to consuming components. A service with a `final SqlSessionFactory` field that opens a local session in each call is an easy model to reason about.

```text
                    SqlSessionFactory
                     /      |      \
                session A session B session C
                   |        |        |
                thread A  thread B  thread C
```

A session holds work-bound state: executor, local cache, transaction, and related resources. Sharing one session across threads can cause operations to interfere with the same state or one thread to close resources while another thread is still using them.

Structure to avoid:

```java
// Wrong scope in a shared service.
private final SqlSession sharedSession;
private final CustomerMapper sharedMapper;
```

Adding `synchronized` around each method does not turn this design into a good transaction model. It can force all requests to wait on each other while the session still lives too long and transaction boundaries still do not align clearly with business operations.

In asynchronous processing, a task on a new thread needs its own appropriate session/transaction context. Do not pass an in-use `SqlSession` to another task and assume the transaction automatically follows to the new thread.

## 11. Does an Application Need Exactly One Factory?

A useful rule is **one long-lived factory per data access configuration that needs separation**, not "the entire system is forced to have only one factory."

### One Database, One Configuration

A single factory shared among Mappers is usually sufficient. Creating one factory per table or per Mapper fragments configuration without providing any meaningful business boundary.

### Multiple Databases

If an application accesses two databases with different DataSources, Mappers, or configurations, two factories may be needed. Mapper registration and factory selection must be explicit.

```text
Sales service     → sales factory     → sales DataSource
Reporting service → reporting factory → reporting DataSource
```

Two factories do not automatically coordinate into a distributed transaction. If a business operation writes to both databases, a separate consistency mechanism must be designed according to system requirements.

### Development, Testing, and Production Environments

These are usually different application runs with different environment configurations. There is no need to keep all three factories inside a single process just because the XML describes three environments.

### Multi-Tenant Systems

Do not automatically create a new factory or pool for every tenant request. A DataSource routing strategy or multiple managed factories can be used depending on the required degree of isolation. Resource limits, tenant selection, and data isolation must be controlled.

If multiple factories reference the same DataSource, ownership and closing of the DataSource must be defined jointly. Do not let one component close the pool while another component is still using it.

## 12. Executor, Local Cache, and Factory Scope

A factory can create sessions with an executor type chosen via API or configuration:

| Executor | Main Meaning |
| --- | --- |
| `SIMPLE` | Executes simply, without applying `REUSE`'s statement reuse strategy |
| `REUSE` | Reuses statements within the appropriate executor scope |
| `BATCH` | Accumulates operations to execute in batch when flush time arrives |

This is a choice bound to the session/executor; you do not necessarily have to build a new factory just to run a batch task.

Example of opening a batch session in standalone Java:

```java
try (SqlSession session =
         sessionFactory.openSession(ExecutorType.BATCH, false)) {
    // Obtain Mapper from this session and perform batch write operations.
    // Can flush per batch size; flush is not commit.
    session.commit();
}
```

The snippet only illustrates how to select the executor; a complete data import task still needs error handling, batch limits, and retry rules. `SqlSession` and `ExecutorType` belong to the `org.apache.ibatis.session` package.

The local cache is bound to the session, not an automatic business cache shared across all sessions created by the factory. The second-level cache, when enabled and configured, is bound to the namespace and associated cache mechanism, which also does not mean every queried object in the system is shared arbitrarily.

Keeping a session open too long to "take advantage of cache" increases reliance on session state and can make data reads hard to reason about. Choose the lifecycle based on the unit of work and evaluate caching against concrete consistency requirements.

## 13. When Using MyBatis-Spring or Spring Boot

In a Spring application, `SqlSessionFactory` is typically registered as a bean and reused over the ApplicationContext lifecycle. MyBatis-Spring provides `SqlSessionFactoryBean` to create the factory; this is a Spring integration component, not the same class as `SqlSessionFactoryBuilder` in MyBatis core.

When using Spring Boot's appropriate auto-configuration, many registration steps can be handled from project configuration. Identify the actual beans clearly, especially when there are multiple DataSources or multiple factories.

Typical flow:

```mermaid
flowchart LR
    A[Spring Service] --> B[Injected Mapper]
    B --> C[SqlSessionTemplate]
    C --> D[Session per transaction context]
    D --> E[Corresponding SqlSessionFactory]
    D --> F[DataSource and Spring transaction]
```

The diagram shows coordination relationships; `SqlSessionTemplate` uses the factory to obtain a session and integrates that session with the appropriate transaction context.

### What Changes Compared to Standalone Java

- An injected Mapper can be kept in a shared service because the integration mechanism routes calls through the session-management layer.
- `SqlSessionTemplate` is designed for safe shared usage in the integration environment; it differs from a direct SqlSession held in a field.
- Within a properly configured Spring transaction, the appropriate session is bound to the transaction context and released according to that mechanism.
- The service uses Spring's transaction boundaries; it does not manually commit, rollback, or close the managed session as in standalone Java examples.

Illustrative service example:

```java
@Service
public class CustomerService {
    private final CustomerMapper customerMapper;

    public CustomerService(CustomerMapper customerMapper) {
        this.customerMapper = customerMapper;
    }

    @Transactional
    public void changeEmail(long id, String email) {
        customerMapper.updateEmail(id, email);
        // Operations required to share the transaction go inside this boundary.
    }
}
```

`@Service` belongs to Spring stereotypes and `@Transactional` belongs to Spring's transaction management package. The example assumes the Mapper, DataSource, and transaction manager are wired properly.

Having the annotation alone is not enough to prove a call runs in a transaction. Check how calls go through the proxy mechanism, the chosen transaction manager, and rollback rules. Calling a Mapper outside a Spring transaction also does not automatically group multiple separate calls into an atomic unit.

When there are multiple factories, ensure each Mapper uses the right factory and the `@Transactional` boundary uses the right related transaction manager. Semantically similar bean names do not automatically create the right wiring.

## 14. Closing Resources When the Application Shuts Down

`SqlSessionFactory` does not provide a `close()` contract analogous to `SqlSession` in regular usage APIs. That does not mean ignoring closing pooled DataSources or application-created resources.

Identify who owns the resource:

| Resource | Typical Processing Time | Responsible Party |
| --- | --- | --- |
| Stream/Reader reading configuration | Immediately after building the factory | Bootstrap code |
| Direct SqlSession | End of unit of work | Code that opened the session |
| Session managed by MyBatis-Spring | According to integration context | Configured integration mechanism |
| Application-created DataSource/pool | When stopping the application | Component owning the pool |
| Container-provided DataSource | According to container lifecycle | Container or corresponding management configuration |

How a pool is closed depends on the DataSource type. Do not cast every DataSource to a single implementation just to call that implementation's close method. In Spring, leverage bean lifecycle management and verify which bean actually owns the pool.

In test environments or when application reloading exists, repeatedly building and discarding factories while forgetting to close accompanying pools can cause resource leaks even if every individual session was closed.

## 15. Diagnosing Bugs by Checking Scope

| Symptom | Question to Check |
| --- | --- |
| Repeated slow initialization on requests | Is the factory being rebuilt inside a service or controller? |
| Pool or connection count rises abnormally | Does each factory build create a new DataSource? |
| Error using session after close | Did a Mapper or Cursor outlive the session scope? |
| Different behavior when thread count increases | Is a direct SqlSession or request state in a plugin being shared? |
| Two write operations do not rollback together | Do they share a session/transaction or open separate sessions? |
| Mapper runs against an unexpected database | Which factory is the Mapper registered with? |
| Factory builds successfully but first query fails | Have database connectivity and access permissions been verified? |
| Pool exhaustion even though individual SQL runs fast | Are there unclosed sessions or transactions holding connections too long? |

When optimizing or investigating, record factory build counts, session open/close counts via appropriate mechanisms, and pool health. Do not log sensitive connection info just to tell two factories apart; controlled configuration names or DataSource names can be used.

A common mistake is seeing connection exhaustion and turning `SqlSession` into a singleton to reduce session count. That gets resource scope wrong. Look for unreleased sessions, overly long transactions, or load exceeding pool capacity.

## 16. Practice Exercises to Verify Usage Scope

### Exercise 1: One Factory, Many Units of Work

1. Build the factory at startup of the test program.
2. Call the customer-name lookup function multiple times; open and close a session each time.
3. Verify the factory remains the same object, while a session is created per call.
4. Check that no forgotten sessions remain after work finishes.

The goal is to see clearly the ability to reuse the factory without reusing direct sessions.

### Exercise 2: Testing Failure Between Two Write Operations

1. Open a session with auto-commit disabled.
2. Perform a valid update.
3. Intentionally perform a constraint-violating operation in the same session.
4. Rollback and close the session.
5. Use a new session to read the final state.

The expected result is that the first operation is not persisted after rollback. Using a new session to verify helps avoid misreading results due to state held in the old session.

### Exercise 3: Two Threads Sharing a Factory

1. Give two tasks the same factory.
2. Each task opens and closes its own local session.
3. Use independent test data to focus on observing resource lifecycles.
4. Verify that one task closing its session does not cause the other task to lose its session.

Do not use this exercise to conclude all concurrent updates are business-correct. Data contention, locking, and isolation are other factors that need separate testing.

### Exercise 4: Switching to Spring

1. Register or use integration configuration that creates the factory and Mapper.
2. Inject the Mapper into a service instead of managing sessions manually.
3. Place the transaction at the business boundary and trigger a mid-way failure.
4. Verify the right DataSource, factory, and transaction manager are used.

Completion evidence is correct data and resource behavior, not merely that the application starts up.

## 17. Principles to Remember

- Build the factory during initialization and reuse it over the lifecycle of its corresponding configuration.
- Share a stably initialized factory; do not share direct `SqlSession` instances across threads.
- Open a session for a unit of work, obtain Mappers within the session, and close resources in the proper scope.
- Same factory does not mean same session, same connection, or same transaction.
- Do not create a new factory just because you change a Mapper method, add a query, or need batching for one task.
- With Spring, use the integration's session and transaction management mechanisms; distinguish injected Mappers from Mappers obtained from direct sessions.
- Clearly establish ownership of DataSources and resources when the application stops or test environments are recreated.

Grasping these scopes properly lays the groundwork for subsequent MyBatis topics: result mapping, dynamic SQL, TypeHandlers, transactions, caching, batching, and testing. When a data access error occurs, asking "which object is living in which scope?" often helps isolate the cause before changing SQL or configuration.