# Building SqlSessionFactory from XML or Java Configuration

## Lesson Objectives

`SqlSessionFactory` is the starting point for opening a `SqlSession` in an application using MyBatis directly. For queries to run properly, the factory must be built from a coherent configuration: connection source, transaction mechanism, Mappers, mappings, and execution options.

In the **Setup** chapter of the **MYBATIS** module, this lesson covers two ways to create the factory: reading XML and constructing a `Configuration` object in Java. Both serve the goal of actively writing SQL, binding parameters, and mapping results consistently to Java objects. This also forms the base for expanding to `resultMap`, dynamic SQL, `TypeHandler`, caching, batching, testing, and Spring Boot integration.

After this lesson, you will be able to:

- Explain the relationship among `SqlSessionFactoryBuilder`, `Configuration`, `Environment`, `SqlSessionFactory`, and `SqlSession`.
- Build a factory from an XML resource on the classpath.
- Pass properties and explicitly select an environment at startup.
- Construct an equivalent Java configuration and register Mappers.
- Properly manage the lifecycles of the factory, sessions, and connection pool.
- Incrementally verify configuration, connectivity, SQL registration, and data mapping errors.

## 1. The Big Picture of MyBatis Initialization

```mermaid
flowchart TD
    A[XML and properties] --> B[SqlSessionFactoryBuilder]
    C[Configuration built in Java] --> B
    B --> D[SqlSessionFactory]
    D --> E[SqlSession per unit of work]
    E --> F[Mapper]
    F --> G[SQL via JDBC]
    H[Environment: DataSource and TransactionFactory] --> C
```

XML is parsed to build internal configuration; Java configuration is supplied directly. Both paths ultimately yield a factory capable of opening sessions from the prepared configuration.

| Component | Role | Typical Lifecycle |
| --- | --- | --- |
| `SqlSessionFactoryBuilder` | Reads or accepts config and builds the factory | Short-lived, during bootstrap |
| `Configuration` | Holds settings, Mappers, mapped statements, type handlers, and environment | Prepared before the app begins using the factory |
| `Environment` | Associates an environment ID with a `DataSource` and `TransactionFactory` | Same context as factory configuration |
| `SqlSessionFactory` | Creates sessions from the built configuration | Shared across the application and matching data source scope |
| `SqlSession` | Performs data operations and manages work context | Short-lived, per unit of work or transaction |

The factory is normally created once for a configuration context and reused. Regular sessions must not be stored in a shared variable for all requests or shared arbitrarily across threads.

Building the factory successfully does not prove the DB is reachable. Some data sources only acquire connections when the application opens or uses a session to run SQL. Hence a dedicated connectivity and live query check is needed.

## 2. Running Example and Prerequisites

The example uses MyBatis directly over JDBC, without Spring. To keep the focus on bootstrap, we use in-memory H2 and a simple annotation-based Mapper. XML here refers to the **MyBatis configuration file**; SQL does not have to reside in XML.

Required on the classpath:

- MyBatis with the `org.apache.ibatis.*` packages.
- H2 JDBC driver with the `org.h2.Driver` class.
- A JDK compatible with the library versions chosen by your project.

In a real project, declare and pin dependency versions via your project's build configuration. If using MySQL, PostgreSQL, or another DB, change the driver, JDBC URL, and dialect-dependent SQL—do not just rename the environment.

Illustrative resource layout:

```text
src/main/java/
  example/catalog/Product.java
  example/catalog/ProductMapper.java
  example/catalog/MyBatisBootstrap.java
  example/catalog/Demo.java

src/main/resources/
  mybatis-config.xml
```

The resource name `mybatis-config.xml` is looked up on the classpath after packaging. It is not an absolute path to the source folder on a developer's machine.

### 2.1. Result Object

```java
package example.catalog;

import java.math.BigDecimal;

public class Product {
    private Long id;
    private String name;
    private BigDecimal unitPrice;

    public Product() {
    }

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

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
```

### 2.2. Shared Mapper for Both Initialization Approaches

```java
package example.catalog;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {
    @Select("SELECT id, name, unit_price FROM product WHERE id = #{id}")
    Product findById(@Param("id") long id);
}
```

`#{id}` is a bound value parameter, not direct string concatenation into SQL. The `unit_price` column will map to the `unitPrice` property thanks to the setting enabled in both configurations below.

Without that setting, you can use column aliases or explicit mapping declarations. This lesson intentionally keeps the same setting across both bootstrap paths for easy comparison.

## 3. First Approach: Building the Factory from XML

### 3.1. The mybatis-config.xml File

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
    PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <settings>
        <setting name="mapUnderscoreToCamelCase" value="true" />
    </settings>

    <environments default="local">
        <environment id="local">
            <transactionManager type="JDBC" />
            <dataSource type="POOLED">
                <property name="driver" value="${db.driver}" />
                <property name="url" value="${db.url}" />
                <property name="username" value="${db.username}" />
                <property name="password" value="${db.password}" />
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper class="example.catalog.ProductMapper" />
    </mappers>
</configuration>
```

Key details to note:

- `<settings>` contains MyBatis options, not JDBC driver properties.
- `default="local"` chooses the default environment when the build call does not specify another.
- `<transactionManager type="JDBC">` selects the JDBC transaction mechanism for this direct MyBatis example.
- `<dataSource type="POOLED">` uses MyBatis's built-in pool.
- `${db.url}` and similar expressions are substituted with configuration variables during bootstrap.
- `<mapper class="...">` registers the example's annotated interface.

Configuration elements must follow the order prescribed by the MyBatis XML format. This example places `settings` before `environments` and `mappers` after `environments`. If adding `properties`, `typeAliases`, `typeHandlers`, or `plugins`, place them in their valid positions rather than appending them arbitrarily at the end of the XML.

`${...}` expressions in **bootstrap configuration** must not be confused with dynamic SQL string interpolation from user input. Inside Mapper SQL statements, choosing between `#{...}` and `${...}` directly affects how data is passed and SQL injection risk.

### 3.2. Reading XML and Passing Properties

Core initialization call:

```java
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder()
        .build(reader, "local", properties);
}
```

The relevant imports are `java.io.Reader`, `org.apache.ibatis.io.Resources`, and types under `org.apache.ibatis.session`.

`Reader` is only needed while reading configuration, so it can be closed once building finishes. The factory persists and can be reused; it does not need the reader kept open for each query.

Do not create one reader and pass it across multiple build calls, because the stream has already been consumed. If you genuinely need to build another factory from the same resource, open a new reader and carefully consider the lifecycle of the additional data source created.

### 3.3. Choosing a build Overload

| Illustrative Call Form | Meaning |
| --- | --- |
| `build(reader)` | Uses XML config and default environment |
| `build(reader, "local")` | Selects environment explicitly by ID |
| `build(reader, properties)` | Passes config variables, uses default environment |
| `build(reader, "local", properties)` | Selects environment and passes config variables |
| `build(configuration)` | Uses a `Configuration` object constructed in Java |

The builder also has overloads accepting `InputStream`. Choose the form matching your resource source while managing stream or reader lifecycles cleanly.

The environment passed in must match a declared ID. Passing `"production"` does not cause MyBatis to synthesize a production environment from `"local"`. For a factory opening JDBC sessions, a valid environment containing a suitable data source and transaction mechanism is required.

## 4. Properties: Where Do Values Come From?

### 4.1. Value Set for In-Memory H2

This is a practice configuration, not a production DB account:

```java
Properties properties = new Properties();
properties.setProperty("db.driver", "org.h2.Driver");
properties.setProperty(
    "db.url", "jdbc:h2:mem:mybatis_setup;DB_CLOSE_DELAY=-1"
);
properties.setProperty("db.username", "sa");
properties.setProperty("db.password", "");
```

`DB_CLOSE_DELAY=-1` tells H2 to keep the in-memory DB alive when the last connection closes, within the corresponding JVM scope. This helps when an example has separate table-creation and query steps using different connections.

A DB client running in another JVM will not automatically see the same in-memory H2 DB simply by typing this same URL. In this lesson, schema initialization and querying run inside the same program.

### 4.2. Combining with the properties Element in XML

Default values can be declared directly or via a configuration resource:

```xml
<properties resource="database.properties">
    <property name="db.username" value="local_user" />
</properties>
```

This is an illustrative variant and does not need to be added to the main XML to run the example. If used, `<properties>` comes before `<settings>`, and the referenced resource must exist on the classpath.

When combining property sources, MyBatis's precedence order is:

1. Values declared in the body of `<properties>` are read first.
2. Values loaded from `resource` or `url` override matching keys.
3. Values passed directly to the build method override earlier sources.

Do not configure both `resource` and `url` in the same properties element. For required keys like URL and driver, validate inputs and fail early rather than waiting for the driver to hit a bad URL.

MyBatis does not automatically turn every OS environment variable into `${...}` variables. To use `DB_URL`, the application must read that variable and put it into `Properties`, or use the configuration mechanism of the framework managing the application.

Example principle for passing an environment variable:

```java
String dbUrl = System.getenv("DB_URL");
if (dbUrl == null || dbUrl.trim().isEmpty()) {
    throw new IllegalStateException("Missing DB_URL");
}
properties.setProperty("db.url", dbUrl);
```

Do not print entire properties containing passwords to logs for inspection. You can log the environment ID and resource name while masking sensitive connection configuration values.

## 5. Second Approach: Building Configuration in Java

XML elements map to Java objects:

```text
POOLED dataSource       → PooledDataSource
JDBC transactionManager → JdbcTransactionFactory
local environment       → Environment
settings                → setters on Configuration
mappers                 → addMapper or appropriate registration mechanism
```

The class below provides both construction paths for comparison. In any single run, choose one path as the primary configuration source:

```java
package example.catalog;

import java.io.IOException;
import java.io.Reader;
import java.util.Properties;
import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class MyBatisBootstrap {
    private MyBatisBootstrap() {
    }

    public static Properties localProperties() {
        Properties properties = new Properties();
        properties.setProperty("db.driver", "org.h2.Driver");
        properties.setProperty(
            "db.url", "jdbc:h2:mem:mybatis_setup;DB_CLOSE_DELAY=-1"
        );
        properties.setProperty("db.username", "sa");
        properties.setProperty("db.password", "");
        return properties;
    }

    public static SqlSessionFactory fromXml(Properties properties)
            throws IOException {
        try (Reader reader = Resources.getResourceAsReader(
                "mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder()
                .build(reader, "local", properties);
        }
    }

    public static SqlSessionFactory fromJava(Properties properties) {
        PooledDataSource dataSource = new PooledDataSource(
            required(properties, "db.driver"),
            required(properties, "db.url"),
            required(properties, "db.username"),
            required(properties, "db.password")
        );

        Environment environment = new Environment.Builder("local")
            .transactionFactory(new JdbcTransactionFactory())
            .dataSource(dataSource)
            .build();

        Configuration configuration = new Configuration(environment);
        configuration.setMapUnderscoreToCamelCase(true);
        configuration.addMapper(ProductMapper.class);

        return new SqlSessionFactoryBuilder().build(configuration);
    }

    private static String required(Properties properties, String key) {
        String value = properties.getProperty(key);
        if (value == null) {
            throw new IllegalArgumentException("Missing property: " + key);
        }
        return value;
    }
}
```

The `required` helper in this example only checks that the key exists, allowing the empty password of the practice H2 DB. In a real application, also validate format and rules per key. Do not apply a blanket "every value must be non-empty" rule if valid systems permit some empty fields.

### 5.1. Order of Building Java Configuration

A clean, controllable order is:

1. Prepare and validate input configuration.
2. Create or receive a `DataSource` with a clear lifecycle.
3. Create an appropriate `TransactionFactory`.
4. Attach both to an `Environment`.
5. Create `Configuration`, configure settings, and add required extensions.
6. Register Mappers and mapped statement sources.
7. Build the factory, verify data access, and expose the factory to the application.

`build(configuration)` does not automatically search for `mybatis-config.xml` to merge settings. The `Configuration` passed in must contain everything the application needs.

Nor is the factory a completely isolated immutable snapshot detached from the original configuration. Finish configuring before serving requests, then treat the published configuration as stable. Avoid mutating Mappers or settings concurrently with active queries.

### 5.2. Accepting an Existing DataSource

Using `PooledDataSource` is not mandatory. If the application already manages a suitable data source, pass it as a parameter:

```java
public static SqlSessionFactory fromDataSource(DataSource dataSource) {
    Environment environment = new Environment.Builder("application")
        .transactionFactory(new JdbcTransactionFactory())
        .dataSource(dataSource)
        .build();

    Configuration configuration = new Configuration(environment);
    configuration.setMapUnderscoreToCamelCase(true);
    configuration.addMapper(ProductMapper.class);
    return new SqlSessionFactoryBuilder().build(configuration);
}
```

This snippet uses `javax.sql.DataSource` and the same MyBatis imports as the bootstrap class. It still illustrates **direct MyBatis with JDBC transactions**, not Spring transaction configuration.

When a data source is passed from another component, clarify who owns and closes it. Do not wrap an already-pooled data source in another pool, and do not close a shared data source after every query.

## 6. Registering Mappers: Interface and SQL Must Match

The main example uses SQL annotations, so both approaches register the same interface:

```xml
<mapper class="example.catalog.ProductMapper" />
```

```java
configuration.addMapper(ProductMapper.class);
```

If moving SQL into Mapper XML, you can use resource registration:

```xml
<mappers>
    <mapper resource="example/catalog/ProductMapper.xml" />
</mappers>
```

In that case, the resource must have a namespace matching the interface's fully qualified name, and statement IDs must match the corresponding methods. SQL and mappings in Mapper XML must be declared completely; registering an empty interface does not auto-generate CRUD.

In Java configuration, `addMapper` also supports finding a colocated Mapper XML matching the interface name on the classpath, such as `example/catalog/ProductMapper.xml`. If the XML lives elsewhere, load it via an appropriate registration mechanism; `addMapper(...)` alone does not scan arbitrary directories.

Do not declare the same statement using both annotations and XML with the same identifier expecting one to override the other cleanly. Choose one clear home for each mapped statement.

| Mismatch | Possible Consequence |
| --- | --- |
| Interface not registered | Cannot obtain Mapper from configuration |
| Interface present but missing mapped statement | Proxy obtained, yet calling method reports statement not found |
| Wrong XML namespace | SQL ID does not match expected Mapper contract |
| XML not packaged on classpath | Bootstrap or Mapper call fails depending on loading style |
| Duplicate SQL ID declared | Mapped statement configuration error |

## 7. Running a Query to Verify Bootstrap

The demo class below selects the XML approach. You can swap one line to select the Java approach while keeping the Mapper and query step identical.

The table-creation part is solely for the practice in-memory H2 DB. Run it once on a fresh DB; it is not a migration mechanism or production schema initialization strategy.

```java
package example.catalog;

import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Properties;
import javax.sql.DataSource;
import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class Demo {
    public static void main(String[] args) throws Exception {
        Properties properties = MyBatisBootstrap.localProperties();
        SqlSessionFactory factory = MyBatisBootstrap.fromXml(properties);
        // Alternative option:
        // SqlSessionFactory factory = MyBatisBootstrap.fromJava(properties);

        try {
            initializeDatabase(factory);
            readProduct(factory);
        } finally {
            closeOwnedPool(factory);
        }
    }

    private static void initializeDatabase(SqlSessionFactory factory)
            throws SQLException {
        DataSource dataSource = factory.getConfiguration()
            .getEnvironment().getDataSource();

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try (Statement statement = connection.createStatement()) {
                statement.executeUpdate(
                    "CREATE TABLE product ("
                    + "id BIGINT PRIMARY KEY, "
                    + "name VARCHAR(200) NOT NULL, "
                    + "unit_price DECIMAL(12, 2) NOT NULL)"
                );
                statement.executeUpdate(
                    "INSERT INTO product (id, name, unit_price) "
                    + "VALUES (101, 'Ban phim', 500000.00)"
                );
                connection.commit();
            } catch (SQLException ex) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
                throw ex;
            }
        }
    }

    private static void readProduct(SqlSessionFactory factory) {
        try (SqlSession session = factory.openSession()) {
            ProductMapper mapper = session.getMapper(ProductMapper.class);
            Product product = mapper.findById(101L);

            if (product == null || product.getUnitPrice() == null) {
                throw new IllegalStateException(
                    "Could not fetch product or price mapping failed"
                );
            }
            System.out.println(product.getName());
            System.out.println(product.getUnitPrice());
        }
    }

    private static void closeOwnedPool(SqlSessionFactory factory) {
        DataSource dataSource = factory.getConfiguration()
            .getEnvironment().getDataSource();
        if (dataSource instanceof PooledDataSource) {
            ((PooledDataSource) dataSource).forceCloseAll();
        }
    }
}
```

The fixed SQL statements in the setup step contain no user input. For dynamic input values, use bound parameters rather than string concatenation.

DDL has DB-specific transaction behavior; do not assume the rollback block in bootstrap can undo every schema change. In this example, an initialization failure halts the program; a fresh run should start with a fresh practice DB rather than relying on schema rollback.

Expected read output is the product name and price `500000.00`. The price is loaded into `BigDecimal`; `unitPrice` having a non-null value confirms the name-mapping setting took effect for this query.

Both bootstrap paths are equivalent for the components configured in this lesson. This does not mean every setting in an arbitrary XML automatically appears in a Java config; declare each component actually needed.

## 8. Lifecycle, Transactions, and Closing Resources

### 8.1. Reuse the Factory, Open Short-Lived Sessions

A common organization pattern:

```text
Application startup
    → Read configuration
    → Create DataSource and SqlSessionFactory

Each unit of work
    → Open SqlSession
    → Obtain Mapper
    → Perform operations
    → Commit or rollback if performing transactional writes
    → Close SqlSession

Application shutdown
    → Close application-owned data source resources
```

Building a factory on every request incurs configuration parsing cost and can spawn extra pools, making resource lifecycles hard to control.

### 8.2. Closing a Session Does Not Mean Committing

The read-only query in the demo uses `try-with-resources` to close the session. When adding write operations in direct MyBatis, choose the transaction mode explicitly:

```java
try (SqlSession session = factory.openSession(false)) {
    try {
        // Call Mapper methods with write operations here.
        session.commit();
    } catch (RuntimeException ex) {
        session.rollback();
        throw ex;
    }
}
```

`openSession(false)` disables auto-commit. `openSession(true)` enables auto-commit and carries different semantics for an update sequence that must succeed or fail together.

Do not treat `close()` as a commit request. Likewise, flushing a batch does not commit a transaction. The transaction and batching lessons explore these boundaries further.

### 8.3. Factory Does Not Own Every Pool Closing Mechanism

The `SqlSessionFactory` interface does not provide a standard `close()` method to replace closing all of an application's data sources.

In the demo, the program creates the built-in pool itself, so it explicitly calls `forceCloseAll()` on exit. For other data sources, use the data source's own close API and lifecycle. When a container or Spring owns the data source, let that management layer close it.

Close the pool only when no work remains that needs it. Never close the pool inside the `finally` block of every query method.

## 9. Environment and Multiple Data Sources

A single XML can declare multiple environments, yet one build call selects one environment for the created factory.

Conceptual example:

```java
SqlSessionFactory reportingFactory;
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    reportingFactory = new SqlSessionFactoryBuilder()
        .build(reader, "reporting", reportingProperties);
}
```

This snippet is valid only if the XML actually defines a `reporting` environment. Do not apply it verbatim to the main example XML, which only defines `local`.

If an application needs two independent data sources, it typically needs matching factories/configuration contexts and clear selection of Mappers/sessions. Two factories do not automatically form a shared atomic transaction across two DBs.

Nor is an environment ID a complete secret manager, profile system, or routing layer. It identifies the data source and transaction configuration group selected by MyBatis during bootstrap.

## 10. Choosing XML or Java?

| Criterion | XML Configuration | Java Configuration |
| --- | --- | --- |
| Representation | Declarative configuration resource | Java objects and methods |
| Data source | Declared or looked up per config mechanism | Can pass an existing `DataSource` directly |
| Config variables | Properties and placeholders | Read, validate, and pass values in code |
| Refactoring class names | Class name strings in XML must be updated carefully | Type references checked by compiler |
| Detectable errors | XML, resource, class name, statement errors | Java type errors and startup config errors |
| SQL Mappers | Can use XML or annotations | Can also use XML or annotations |

Choose according to how the application is managed and team conventions. What matters is keeping a single primary configuration source that is easy to trace and checking intentional differences.

If XML already declares Mappers and settings, do not add a separate Java path with different values and lose track of which factory is in use. Bugs like "setting enabled yet has no effect" usually call for checking the actual active factory, not just inspecting a config file sitting in source.

When integrating Spring Boot, the workflow typically uses auto-configuration or `SqlSessionFactoryBean` instead of manually calling the builder in services. How `DataSource`, transaction factory, and session management are wired should then follow Spring integration mechanisms rather than copying manual `JDBC` setup verbatim and assuming it behaves identically.

## 11. Step-by-Step Error Diagnosis

| Symptom | Where to Check First |
| --- | --- |
| Cannot read `mybatis-config.xml` | Resource name, classpath location, and packaging output |
| XML parse error | Syntax, element ordering, attributes, and setting names |
| Driver class not found | Is the JDBC driver on the runtime classpath? |
| Invalid URL or credentials | Final resolved property values, target DB, and connection info |
| Mismatched environment | Does the ID passed to `build` match a declared ID? |
| Cannot get Mapper | Is the interface registered on the right factory? |
| Calling Mapper throws statement not found | Are annotations or Mapper XML loaded, and do namespace and ID match? |
| `unitPrice` is `null` | Column name, mapping setting, alias, or actual `resultMap` |
| Runs in IDE, missing Mapper XML outside | Are resources included in the artifact and runtime classpath? |
| Data changes not persisted | Auto-commit, commit, rollback, and transaction boundaries |

An effective verification sequence is: read config, build factory, obtain connection, run minimal SQL, then verify mapped data. Avoid lumping all failures into "MyBatis isn't working."

In tests, prioritize meaningful behaviors: query returns expected data, missing record returns expected state, snake_case columns map properly, and write transactions roll back on failure. Asserting the factory is non-null alone does not cover these behaviors.

## 12. Self-Check Exercises

### Exercise 1 — Switching Between Both Bootstrap Approaches

Run the example with XML, then pick `fromJava` in an independent run against a fresh practice DB. Explain why the same Mapper still runs and list every component that must match.

**Answer guide:** `DataSource`, transaction factory, environment, mapping setting, and Mapper registration are provided in both approaches. An annotation-based Mapper does not depend on whether global configuration is written in XML or Java.

### Exercise 2 — Intentional Mapping Bug

Disable `mapUnderscoreToCamelCase` in one bootstrap path while keeping the query and JavaBean unchanged. Observe `unitPrice`, then fix it with an alias or explicit mapping declaration.

**Pass criterion:** being able to explain that a working connection and non-empty SQL result do not guarantee all Java properties were populated correctly.

### Exercise 3 — Identifying Effective Properties

Suppose the `<properties>` body declares user A, the properties resource declares user B, and the build parameter declares user C. Which value takes effect for the same key?

**Answer guide:** C has the highest precedence. If that key is omitted from the build parameter, B overrides A. Inspect the resolved configuration source after merging, while keeping passwords out of logs.

### Exercise 4 — Evaluating Resource Lifecycles

A service creates a new factory on every call, stores a session in a `static` field, and never closes the pool. Identify three problems and propose a better structure.

**Answer guide:** move bootstrap to the application lifecycle and reuse the factory; open and close sessions per unit of work; identify the data source owner and close the pool on application shutdown. Regular sessions must not be shared across threads via static fields.

## 13. Key Takeaways

XML configuration and Java `Configuration` are two ways to feed information into the same `SqlSessionFactory` build mechanism. A complete setup must connect the data source, transactions, Mappers, and mappings while keeping resource lifecycles clear.

Build the factory at startup, verify with a real query, use short-lived sessions per unit of work, and let the component owning the data source handle closing it. Once these fundamentals are clear, you can expand configuration to dynamic SQL, `resultMap`, `TypeHandler`, caching, and batching while always knowing which factory governs data access behavior.