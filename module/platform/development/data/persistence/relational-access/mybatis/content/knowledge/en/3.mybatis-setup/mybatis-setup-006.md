# Initializing DataSource and a Standalone Environment

## Lesson Objectives

In a standalone Java application, there is no Spring Boot automatically creating a data source or transaction manager for you. The application must initialize a `DataSource`, attach it to a MyBatis environment, build a `SqlSessionFactory`, and manage the sessions opened during processing.

This lesson belongs to the **Setup** chapter of the **MYBATIS** module. It is the preparatory step for actively writing SQL and consistently mapping parameters and results before delving into Mappers, `resultMap`, dynamic SQL, `TypeHandler`, transactions, caching, batching, and Spring Boot integration.

After this lesson, you will be able to:

- Distinguish between `DataSource`, connection pool, `Environment`, and `SqlSessionFactory`.
- Initialize a plain MyBatis environment using Java or XML configuration.
- Supply connection details from outside the source code.
- Properly manage the lifecycles of the pool, connections, sessions, and transactions.
- Verify connectivity layer by layer and identify where to troubleshoot when initialization fails.

## 1. What Does "Standalone Environment" Mean?

In this lesson, a standalone environment is a Java program that initializes MyBatis and connection resources on its own, without relying on resource management from Spring or an application server.

Examples include a command-line application, a scheduled data-processing job, or a small service with its own startup mechanism. Standalone does not mean the database must run on the same machine, nor does it require using an embedded database.

Main components:

```mermaid
flowchart TD
    A[Config from deployment environment] --> B[DataSource / Connection pool]
    J[JDBC driver] --> B
    B --> E[Environment]
    T[TransactionFactory] --> E
    E --> C[MyBatis Configuration]
    M[Mappers and mapping settings] --> C
    C --> F[SqlSessionFactory]
    F --> S[SqlSession for unit of work]
    S --> Q[Mappers and SQL]
    Q --> D[Database Management System]
```

`Environment` binds a `DataSource` with a `TransactionFactory` and an environment identifier. It is not the OS environment variable set and does not automatically manage the entire application lifecycle.

## 2. DataSource Is Not Synonymous with a Connection

`javax.sql.DataSource` is the interface that provides a `java.sql.Connection`:

```java
Connection connection = dataSource.getConnection();
```

A `DataSource` may create a new connection each time, manage a pool, or represent a data source provided by infrastructure.

| Component | Responsibility | Typical Lifecycle in a Standalone App |
|---|---|---|
| JDBC driver | Communicates with the DBMS via JDBC | Present on runtime classpath |
| Pooled `DataSource` | Allocates, reclaims, and reuses connections | Lives for the application's lifetime |
| `Connection` | JDBC resource for one work/transaction unit | Borrowed and returned per unit of work |
| `Environment` | Associates data source with MyBatis transaction mechanism | Configured when building the factory |
| `SqlSessionFactory` | Creates sessions using the prepared configuration | Typically shared long-term |
| `SqlSession` | Executes MyBatis operations within a work context | Short-lived, with clear open and close points |
| Mapper obtained from session | Interface for invoking statements through that session | Used within that session's lifecycle |

In a pool, calling `Connection.close()` on a wrapped connection usually returns the connection to the pool. Closing the pool itself is what releases the underlying connection resources managed by the pool.

Do not create a pool for every Mapper call. Doing so turns a resource with high initialization cost into a disposable object, increases connection counts, and makes transactions hard to control.

## 3. Preparing Inputs for the Example

The main example chooses:

- PostgreSQL as the DBMS.
- PostgreSQL JDBC driver on the runtime classpath.
- HikariCP as the pool.
- MyBatis core with Java configuration.
- `JdbcTransactionFactory` for local transactions coordinated by the application.

Choose library versions compatible with your JDK and target server. Maven dependency template:

```xml
<dependencies>
    <dependency>
        <groupId>org.mybatis</groupId>
        <artifactId>mybatis</artifactId>
        <version>${mybatis.version}</version>
    </dependency>
    <dependency>
        <groupId>com.zaxxer</groupId>
        <artifactId>HikariCP</artifactId>
        <version>${hikaricp.version}</version>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>${postgresql.version}</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

The three version properties must be declared in the POM after selecting a compatible set. This is a dependency template, not the complete build and packaging configuration of a project.

Connection details are supplied from the runtime environment:

```text
DB_URL=jdbc:postgresql://localhost:5432/mybatis_lab
DB_USERNAME=mybatis_app
DB_PASSWORD=<password supplied by environment>
```

The database and account must exist with appropriate permissions before running the program. The driver does not automatically create a database simply because the URL names it.

Do not put passwords in Mapper XML or print raw configurations containing credentials to logs. If the URL contains sensitive parameters, mask those parameters when logging as well.

## 4. Initializing in Java: From DataSource to Mapper

### 4.1. Self-Contained Example for Connectivity Verification

The program below runs only `SELECT 1`, requiring no business table creation:

```java
package example;

import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.util.Objects;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public class StandaloneMyBatisApp {
    public interface ConnectivityMapper {
        @Select("SELECT 1")
        Integer ping();
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }

    private static HikariDataSource createDataSource() {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(requiredEnv("DB_URL"));
        config.setUsername(requiredEnv("DB_USERNAME"));
        config.setPassword(requiredEnv("DB_PASSWORD"));
        config.setMaximumPoolSize(4);
        config.setConnectionTimeout(10_000);
        config.setPoolName("mybatis-standalone");
        return new HikariDataSource(config);
    }

    private static SqlSessionFactory createSessionFactory(
            HikariDataSource dataSource) {
        Environment environment = new Environment(
            "local",
            new JdbcTransactionFactory(),
            dataSource
        );

        Configuration configuration = new Configuration(environment);
        configuration.addMapper(ConnectivityMapper.class);

        return new SqlSessionFactoryBuilder().build(configuration);
    }

    public static void main(String[] args) throws Exception {
        try (HikariDataSource dataSource = createDataSource()) {
            try (Connection connection = dataSource.getConnection()) {
                DatabaseMetaData metadata = connection.getMetaData();
                System.out.println("Database: "
                    + metadata.getDatabaseProductName());
                System.out.println("Driver: " + metadata.getDriverName());
            }

            SqlSessionFactory factory = createSessionFactory(dataSource);

            try (SqlSession session = factory.openSession()) {
                ConnectivityMapper mapper = session.getMapper(
                    ConnectivityMapper.class
                );
                Integer result = mapper.ping();
                if (!Objects.equals(result, 1)) {
                    throw new IllegalStateException("Unexpected verification result");
                }
                System.out.println("MyBatis connection check: PASS");
            }
        }
    }
}
```

`SELECT 1` fits PostgreSQL in this example. When choosing another DBMS, both the probe query and URL must match that DBMS.

### 4.2. Explaining the Initialization Points

**`HikariConfig`** holds connection details and pool settings. A pool size of 4 and timeout of 10 seconds are illustrative values for a small program, not default settings to apply across every system.

**`HikariDataSource`** is the source of connections. The driver is typically resolved from the URL and JDBC registration mechanism when the right driver is on the classpath. You do not always need to call `Class.forName(...)` or specify the driver class name manually.

**`Environment("local", ...)`** names the environment `local` and pairs the data source with `JdbcTransactionFactory`. The name `local` does not change the host or credentials; those values come from the `DataSource` passed in.

**`Configuration`** holds MyBatis settings and Mapper registrations. Without registering the Mapper appropriately, having a valid `DataSource` alone is not enough for `getMapper(...)` to work.

**`SqlSessionFactoryBuilder`** builds the factory. Once built, the application retains the factory to open sessions; there is no need to retain the builder per request.

### 4.3. Why Verify JDBC Before the Mapper?

Obtaining a connection and reading metadata separates basic connectivity errors from MyBatis errors:

```text
Cannot obtain connection
    → driver / URL / network / authentication / TLS / pool

Connection obtained, but Mapper fails
    → Mapper registration / statement / SQL / MyBatis config
```

The connection from the probe step is returned to the pool before opening the session. When executing the query, the session uses the configured connection source; this does not force the session to reuse the exact same connection object from the earlier check.

Building `SqlSessionFactory` successfully also does not always prove queries can run. When connections are acquired depends on the data source and usage, so an actual verification operation is needed.

## 5. How Environment and TransactionFactory Coordinate

A MyBatis `Environment` comprises three core components:

```text
id
transactionFactory
dataSource
```

In a standalone application using local JDBC transactions, `JdbcTransactionFactory` is the natural choice. It provides the mechanism for MyBatis to coordinate commit, rollback, and connections according to JDBC transaction management.

The application still decides when a unit of work succeeds or fails. `TransactionFactory` cannot know the rule "creating a customer and writing an audit log must succeed together" if the application splits them across two independent sessions.

### Distinguishing JDBC and MANAGED

| Option | Usage Meaning |
|---|---|
| `JDBC` / `JdbcTransactionFactory` | MyBatis directly coordinates JDBC commit and rollback as requested by the application |
| `MANAGED` / `ManagedTransactionFactory` | Delegates transaction completion to an external management environment |

Do not pick `MANAGED` merely wanting MyBatis to "manage everything automatically." In a standalone Java program without an external transaction manager, that choice can leave the application without an entity completing transactions as intended.

When using `MANAGED`, connection closing ownership must also be configured per the environment. This is an infrastructure integration scenario, not a drop-in replacement for the local JDBC example.

## 6. A Write Transaction in a Standalone Environment

### 6.1. Preparing the Test Table

With PostgreSQL, create the table in the learning database:

```sql
CREATE TABLE demo_customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);
```

The example uses a caller-supplied ID to focus on transactions. It does not demonstrate auto-generated key strategies.

Mapper:

```java
package example;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    @Insert("INSERT INTO demo_customer (id, email) VALUES (#{id}, #{email})")
    int insert(@Param("id") long id, @Param("email") String email);
}
```

Register the Mapper when building configuration, before building the factory:

```java
configuration.addMapper(CustomerMapper.class);
```

### 6.2. Service Owns the Transaction Boundary

```java
package example;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class CustomerService {
    private final SqlSessionFactory factory;

    public CustomerService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void create(long id, String email) {
        if (email == null || email.trim().isEmpty()) {
            throw new IllegalArgumentException("Email must not be empty");
        }

        try (SqlSession session = factory.openSession(false)) {
            try {
                CustomerMapper mapper = session.getMapper(CustomerMapper.class);
                int affected = mapper.insert(id, email.trim());
                if (affected != 1) {
                    throw new IllegalStateException("Unexpected affected row count");
                }
                session.commit();
            } catch (RuntimeException ex) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackEx) {
                    ex.addSuppressed(rollbackEx);
                }
                throw ex;
            }
        }
    }
}
```

`openSession(false)` requests a session without auto-commit. On the example's JDBC path, the application calls `commit()` when all work succeeds, or `rollback()` when an error occurs.

If two operations must be atomic together, obtain their Mappers from this same session and execute them before committing. Two calls inside the same service method that each open their own session do not share a transaction.

### 6.3. Closing a Session Does Not Replace Commit Design

`try-with-resources` ensures the session closes even on error. However, leaving the `try` block must not be treated as an implicit commit signal.

In the example, commit and rollback are explicit so the reader knows where the unit of work finishes. Closing a session also cleans up resources based on session and transaction state; it is not a business rule replacing a success/failure decision.

If a network failure occurs during commit, calling rollback afterward does not guarantee the server did not commit. Operations requiring retries must have request identification or proper idempotent handling.

### 6.4. Transactions Do Not Span Arbitrary External Resources

A local JDBC transaction manages operations actually using that transaction's connection. It does not automatically roll back an email already sent or an HTTP call already processed by another service.

Similarly, opening two sessions from two factories pointing to two databases does not create a shared transaction. Those scenarios require dedicated coordination design.

## 7. Alternative: Configuring DataSource via XML

If you prefer declaring the data source inside the MyBatis config file, you can use the built-in `POOLED` data source for practice. This is an alternative to creating HikariCP in Section 4; do not create both pools for the same connection path.

### 7.1. mybatis-config.xml File

Assume the file is placed at `src/main/resources/mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <environments default="local">
        <environment id="local">
            <transactionManager type="JDBC"/>
            <dataSource type="POOLED">
                <property name="driver" value="org.postgresql.Driver"/>
                <property name="url" value="${db.url}"/>
                <property name="username" value="${db.username}"/>
                <property name="password" value="${db.password}"/>
                <property name="poolMaximumActiveConnections" value="4"/>
            </dataSource>
        </environment>
    </environments>
    <mappers>
        <mapper class="example.CustomerMapper"/>
    </mappers>
</configuration>
```

Here the Mapper uses annotations as in Section 6, so it is registered by `class`. If switching to Mapper XML, register the resource or use the matching registration mechanism while ensuring namespace and statement IDs match the interface.

The `${db.url}` placeholders in this config file are property substitutions evaluated when reading the configuration. They are not examples of interpolating user input into Mapper SQL via `${...}`.

### 7.2. Passing Properties When Building the Factory

```java
import java.io.Reader;
import java.util.Properties;

import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

Properties properties = new Properties();
properties.setProperty("db.url", requiredEnv("DB_URL"));
properties.setProperty("db.username", requiredEnv("DB_USERNAME"));
properties.setProperty("db.password", requiredEnv("DB_PASSWORD"));

SqlSessionFactory factory;
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    factory = new SqlSessionFactoryBuilder()
        .build(reader, "local", properties);
}
```

This snippet reuses the `requiredEnv` helper shown in Section 4. The `Reader` can be closed once the factory is built; the reader is not used to run subsequent queries.

The resource name is a classpath path, not an arbitrary path relative to the current working directory. Ensure the build system packages the resource file into the final artifact.

OS environment variables do not automatically become `db.url`, `db.username`, `db.password` properties. The Java snippet explicitly maps from `DB_*` variables into these properties.

### 7.3. Closing the POOLED Pool on Shutdown

`SqlSessionFactory` does not provide a universal pool-closing method for every `DataSource` type. For the XML example specifically using MyBatis's `PooledDataSource`, you can release pooled connections when the application exits:

```java
import org.apache.ibatis.datasource.pooled.PooledDataSource;

PooledDataSource pool = (PooledDataSource) factory.getConfiguration()
    .getEnvironment()
    .getDataSource();

try {
    CustomerService service = new CustomerService(factory);
    service.create(1001L, "demo@example.test");
} finally {
    pool.forceCloseAll();
}
```

This service call commits a record if successful. Re-running with the same ID can violate the primary key; use appropriate test data and do not run against a live business data source just to test configuration.

The cast is only valid because the example knows the data source is MyBatis's `POOLED` implementation. With HikariCP, close `HikariDataSource`; with an infrastructure-owned data source, follow the lifecycle defined by the infrastructure.

## 8. Selecting Environments and Separating Deployment Config

In XML, `default="local"` specifies the default environment when no other choice is passed. The `"local"` argument in the build call in Section 7 explicitly selects the environment with that ID.

A file can declare multiple `environment` elements, but a single `SqlSessionFactory` is built for the chosen environment. It does not automatically switch environments per Mapper or per request.

| Situation | Appropriate Organization |
|---|---|
| Same app structure, different hosts between local and test | Supply different connection property sets at startup |
| Multiple environment configs needed in XML | Use clear IDs and pass the exact ID when building |
| One process needs two independent data sources | Create separate data sources and factories with separate transaction boundaries |
| Need to switch connections per request by tenant | Requires explicit resource routing design; multiple XML environments do not solve this automatically |

Do not store multiple environment passwords inside a commonly packaged XML file. Separate secrets from source code and control how the process receives configuration.

When a required setting is missing, fail clearly at startup. A silent default pointing to another database can make the application connect successfully yet write to the wrong place.

## 9. Lifecycle Management and Execution Flow

### 9.1. Startup Order

```text
1. Read and validate configuration.
2. Initialize DataSource.
3. Build Environment and Configuration.
4. Register Mappers and mappings.
5. Build SqlSessionFactory.
6. Verify connectivity and a representative query.
7. Begin accepting work.
```

If a later step fails, resources created earlier still need closing. The HikariCP example in Section 4 places factory construction inside the data source's `try-with-resources` block to handle this case.

### 9.2. Within Each Unit of Work

```text
Open session
    → obtain Mapper
    → run related operations
    → commit or rollback based on outcome
    → close session
```

`SqlSessionFactory` is typically shared across threads once configuration is complete. A regular `SqlSession` is not an object to share arbitrarily across threads.

Do not store a Mapper obtained from a soon-to-be-closed session in a global variable for later work. That Mapper is tied to the session that issued it. When moving to Spring integration, Mapper lifecycles are managed differently; do not mix the two models.

### 9.3. Application Shutdown Order

```text
Stop accepting new work
    → wait for or finish in-flight work per policy
    → close any application-owned sessions
    → close application-created DataSource/pool
```

Closing the pool while requests are still using connections can cause in-flight operations to fail. In short CLI programs, nested `try` blocks usually suffice to express this order. In long-running services, hook closing into the application's shutdown mechanism.

Do not assume every `DataSource` has a `close()` method. The `DataSource` interface does not define a standard close method; how resources are released depends on the implementation and ownership.

## 10. What Pool and Timeout Settings Mean

Timeout settings at different layers are not synonymous:

| Setting Type | Primary Scope |
|---|---|
| Pool connection acquisition timeout | Waiting for the pool to supply an available connection |
| Driver connection establishment timeout | Driver's process of connecting to the server |
| Driver read/socket timeout | Network communication per driver capabilities and config |
| Statement timeout | Statement execution duration per JDBC/driver/DBMS support |
| Server-side transaction or lock limit | DBMS execution rules |

In the example, HikariCP's `setConnectionTimeout(10_000)` does not mean every SQL statement cancels after 10 seconds. To control query duration, configure at the appropriate layer and verify actual behavior.

Pool sizing must account for total instances and server limits:

```text
Maximum connections expected across instances
    ≈ instance count × maximumPoolSize per instance
```

This is only an estimate for equivalent pools; also add other pools, admin tools, and background jobs. Pool exhaustion can also result from unclosed sessions or transactions waiting on locks for a long time, not necessarily from a pool that is too small.

## 11. Diagnosing Startup and Connection Errors

| Symptom | What to Check First |
|---|---|
| Missing `DB_*` variables | How the process receives config in IDE, terminal, or deployment environment |
| Driver not found | Runtime dependency, class name if explicitly configured, and deployment package |
| `No suitable driver` | Whether JDBC URL matches driver and whether driver is loaded |
| Connection refused | Host, port, server, and network path |
| Auth or TLS error | Account, permissions, auth method, certificates, and driver settings |
| No environment selected | ID passed to build, IDs in XML, and `default` value |
| Config resource not found | File on classpath and resource packaging |
| Mapper not known | Mapper registration in Configuration or XML |
| Statement not found | Namespace, method, and matching SQL config |
| Timeout acquiring connection | Active pool usage, connection hold times, unclosed sessions, waiting queries |
| Data written but invisible in another session | Commit, active database/schema, and transaction read visibility |

Read the deep cause in the exception chain. An outer error saying "cannot open session" may stem from the driver, authentication, or data source config; not necessarily from the session API itself.

If JDBC connects successfully yet business SQL fails, also check the current schema, table permissions, SQL syntax, and bound data. Do not swap batches of dependencies when the evidence points to a specific configuration error.

## 12. Verifying the Environment Before Deploying Business Logic

A useful check suite spans several levels:

1. **Configuration:** missing required values must be caught clearly; never silently point to another database.
2. **JDBC:** acquire a connection, read the right product and required metadata.
3. **Mapper:** run a representative query and simple result mapping.
4. **Transactions:** a successful test write commits; a failed unit of work leaves no unintended changes.
5. **Resources:** sessions close after use; the pool does not keep holding resources after application exit.
6. **Deployment:** final artifact contains the required driver, libraries, and configuration resources.

To test rollback, use dedicated test data and read back with a fresh session after the write session rolls back and closes. Do not use a read inside the same session as sole proof of committed data, because the session can see uncommitted changes from its own transaction.

MyBatis caches can also affect how data is observed in complex tests. Know where a read is served from rather than inferring solely from the returned value.

Connectivity checks do not replace testing `resultMap`, dynamic SQL, batching, or business data types. Those features need dedicated cases once initialization foundations are stable.

## 13. Self-Check

1. Why shouldn't you create a new `HikariDataSource` inside every DAO method?
2. Does an `Environment` with ID `production` automatically switch the JDBC URL to a production server?
3. In a standalone app, why shouldn't you pick `MANAGED` just to avoid writing commit and rollback?
4. Does closing a `SqlSession` mean closing the entire pool?
5. Why shouldn't a Mapper obtained from an old session be kept for use after the session closes?
6. Is a pool's `connectionTimeout` the execution timeout for every SQL statement?
7. When verifying rollback, why must you read back with a fresh session?

### Answer Key

1. A pool should be reused across the application lifecycle; creating it repeatedly increases overhead and makes connection management hard.
2. No. The ID only selects a configuration block; the actual endpoint comes from the DataSource and its properties.
3. `MANAGED` delegates transaction completion to an external environment; a standalone program must have an actual entity managing transactions.
4. No. A session releases resources for a unit of work; the pool has its own lifecycle and close method.
5. In plain MyBatis, the Mapper is tied to the session that issued it.
6. No. It primarily limits waiting to borrow a connection from the pool, which differs from statement and network timeouts.
7. A fresh session verifies data state outside the ended transaction and avoids relying on state from the prior write session.

A properly working standalone MyBatis environment requires a clear connection source, an appropriate transaction mechanism, and explicit resource ownership. Keeping the pool and factory at the application lifecycle, keeping sessions scoped to units of work, and verifying layer by layer will make the upcoming SQL, mapping, and optimization sections much easier to implement.