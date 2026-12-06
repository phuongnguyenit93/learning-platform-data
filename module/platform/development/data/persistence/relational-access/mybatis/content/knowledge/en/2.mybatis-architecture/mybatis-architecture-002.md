# SqlSessionFactoryBuilder and the Initialization Process

## 1. Position in the MyBatis Architecture

In the MYBATIS module, the goal is to write SQL explicitly in a Java application while still mapping parameters and results to objects consistently. Before calling a Mapper or executing a SQL statement, the application needs to prepare a configuration describing how to connect to the database, how to map data types, and where statements live. `SqlSessionFactoryBuilder` is the usual entry point for turning that configuration into a `SqlSessionFactory`.

This lesson belongs to the **Architecture** chapter, focusing on the initialization process: from configuration resources to a factory ready to open sessions. Topics such as `resultMap`, dynamic SQL, `TypeHandler`, transactions, caching, and batching all rely on the configuration formed during this stage; the lesson explains their role in bootstrap without implementing every mechanism in full.

After this lesson, you should be able to:

- Distinguish the responsibilities and lifecycles of the builder, configuration, factory, and session.
- Initialize MyBatis in a standalone Java application using XML or Java.
- Explain how an environment is selected and how properties are overridden.
- Recognize why successfully creating a factory does not prove queries execute successfully.
- Structure bootstrap to avoid creating multiple connection pools or sharing sessions across threads.

## 2. Four Objects to Distinguish

| Object | Main Responsibility | Recommended Lifecycle |
| --- | --- | --- |
| `SqlSessionFactoryBuilder` | Reads input, builds configuration, and creates the factory | Local variable during bootstrap |
| `Configuration` | Holds settings, environment, registries, and metadata of Mappers, statements, and mappings | Bound to the factory; finalize configuration before serving queries |
| `SqlSessionFactory` | Opens `SqlSession` instances according to the prepared configuration | Long-lived, typically for the lifetime of the application or a data configuration |
| `SqlSession` | Provides SQL operations, Mappers, and commit/rollback boundaries in standalone Java | Short-lived, scoped to one unit of work; always closed when done |

`SqlSessionFactoryBuilder` is not an object for querying. Nor is it a connection pool. In standard usage, the builder returns a `DefaultSqlSessionFactory` carrying a `Configuration`; the environment in the configuration references a `DataSource` and a `TransactionFactory`.

`SqlSessionFactory` is designed to be shared across multiple threads. Conversely, a `DefaultSqlSession` is not safe for concurrent use by multiple threads. A Mapper proxy obtained from a regular session is tied to that session, so it must not be retained for use after the session has closed.

There is no requirement to keep the builder as a singleton. The builder can be called when another factory needs to be built, but one must not infer that calling `build(...)` multiple times returns the same factory. Each bootstrap may create an additional configuration and separate connection source.

```mermaid
flowchart TD
    A[mybatis-config.xml or Java Configuration] --> B[SqlSessionFactoryBuilder]
    B --> C[SqlSessionFactory]
    C --> D[SqlSession for unit of work A]
    C --> E[SqlSession for unit of work B]
    D --> F[Mapper proxy and SQL operations]
    E --> G[Mapper proxy and SQL operations]
```

The diagram shows usage flow; it does not mean the builder holds and manages all opened sessions. After `build(...)` finishes, the application typically only needs to keep the factory.

## 3. Common build Invocations

Important overloads can be understood in the following groups:

```java
SqlSessionFactory build(InputStream inputStream);
SqlSessionFactory build(InputStream inputStream, String environment);
SqlSessionFactory build(InputStream inputStream, Properties properties);
SqlSessionFactory build(InputStream inputStream,
                        String environment,
                        Properties properties);

SqlSessionFactory build(Reader reader);
SqlSessionFactory build(Reader reader, String environment);
SqlSessionFactory build(Reader reader, Properties properties);
SqlSessionFactory build(Reader reader,
                        String environment,
                        Properties properties);

SqlSessionFactory build(Configuration configuration);
```

This is a list of signatures for API recognition, not a complete Java class for direct compilation.

- `InputStream` and `Reader`: input is an XML configuration document.
- `environment`: ID of the environment to select inside `<environments>`, not a schema or database name.
- `properties`: external values used to substitute placeholders such as `${db.url}` when reading configuration.
- `Configuration`: configuration already created by the application in Java; this overload does not read XML automatically.

With XML, passing `null` in the environment position tells the parser to use the default environment in the XML. Passing a specific environment name means selecting by that ID; there is no automatic fallback to the default environment if the passed name is wrong.

## 4. A Complete Standalone Java Bootstrap Example

Suppose the classpath contains the following three resources. This is an illustrative structure for a learning application, not a requirement to create extra files in this lesson.

```text
src/main/resources/
├── mybatis-config.xml
├── db.properties
└── mapper/
    └── ProductMapper.xml
```

The Java classes belong to package `example.mybatis`. The example uses PostgreSQL; the application needs the MyBatis library and PostgreSQL JDBC driver on the classpath. Replace connection parameters with values from the actual environment.

### 4.1. mybatis-config.xml Configuration

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <properties resource="db.properties"/>

  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
  </settings>

  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="org.postgresql.Driver"/>
        <property name="url" value="${db.url}"/>
        <property name="username" value="${db.username}"/>
        <property name="password" value="${db.password}"/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/ProductMapper.xml"/>
  </mappers>
</configuration>
```

`mapUnderscoreToCamelCase` enables automatic mapping of `unit_price` to the `unitPrice` property. This is a mapping policy configured once, not automatic SQL generated by the builder.

The order of top-level elements in the XML must follow the MyBatis configuration structure. For instance, placing `<mappers>` before `<environments>` can cause the document to be rejected during parsing. Do not arbitrarily reorder elements just because they share the same indentation level.

### 4.2. properties Values

```properties
db.url=jdbc:postgresql://localhost:5432/shop
db.username=shop_app
db.password=replace_with_local_password
```

The password above is only a placeholder in the example. In a real application, obtain credentials from the system's appropriate configuration mechanism. `SqlSessionFactoryBuilder` does not automatically look up secrets or read operating system environment variables on its own.

### 4.3. Result Object and Mapper

```java
package example.mybatis;

import java.math.BigDecimal;

public class Product {
    private Long id;
    private String name;
    private BigDecimal unitPrice;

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

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);
}
```

### 4.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.ProductMapper">
  <select id="findById" resultType="example.mybatis.Product">
    SELECT id, name, unit_price
    FROM product
    WHERE id = #{id}
  </select>
</mapper>
```

The namespace combined with the statement ID forms the identifier `example.mybatis.ProductMapper.findById`. The Mapper interface and XML must agree on the fully qualified interface name, method name, and parameter name.

`#{id}` is a parameter bound when executing the statement. It differs from `${db.url}` in the configuration: `${db.url}` is substituted when reading configuration, whereas the `id` value appears on each Mapper call. Do not use `${...}` string substitution to concatenate user input directly into SQL.

### 4.5. Creating the Factory and Opening a Session

```java
package example.mybatis;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MyBatisBootstrap {
    private MyBatisBootstrap() {
    }

    public static SqlSessionFactory createFactory(Properties overrides)
            throws IOException {
        try (InputStream input = Resources.getResourceAsStream(
                "mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder()
                    .build(input, "local", overrides);
        }
    }

    public static void main(String[] args) throws IOException {
        Properties overrides = new Properties();
        overrides.setProperty(
                "db.url", "jdbc:postgresql://localhost:5432/shop");

        SqlSessionFactory factory = createFactory(overrides);

        try (SqlSession session = factory.openSession()) {
            ProductMapper mapper = session.getMapper(ProductMapper.class);
            Product product = mapper.findById(10L);

            if (product == null) {
                System.out.println("Product not found");
            } else {
                System.out.println(product.getName());
            }
        }
    }
}
```

The application calls `createFactory(...)` once during startup and passes the factory to classes that need data access. Do not place this call inside individual repository methods.

`Resources.getResourceAsStream(...)` reads a resource on the classpath. The string `"mybatis-config.xml"` is not interpreted as a path relative to the shell's current working directory.

The XML overloads of the builder close the reader or stream when `build(...)` finishes, even if parsing fails. Using `try-with-resources` in the example still makes resource ownership clear at the point of opening. Do not plan to reuse a stream passed into the builder for another task.

The example only executes a `SELECT`. For data-modifying operations in a standalone Java session with auto-commit disabled, the application needs to decide commit or rollback explicitly. Creating the factory does not substitute for transaction management of each unit of work.

## 5. Internal Processing Flow When Building from XML

A simplified model of the XML processing branch is:

```text
SqlSessionFactoryBuilder.build(input, environment, properties)
  → creates XMLConfigBuilder
  → XMLConfigBuilder.parse()
      → reads and merges properties
      → reads settings and configuration components
      → selects environment
      → creates TransactionFactory and DataSource for the selected environment
      → reads databaseIdProvider if configured
      → loads Mappers and mapping/statement metadata
      → returns Configuration
  → build(configuration)
  → creates DefaultSqlSessionFactory(configuration)
```

The flow above omits some internal details to clarify responsibilities. `XMLConfigBuilder` performs configuration parsing; `SqlSessionFactoryBuilder` coordinates the input and creates the factory from that result. Do not equate the two classes just because both have `Builder` in their names.

### 5.1. Creating the Configuration Parser

The builder passes the stream or reader, requested environment, and external properties into `XMLConfigBuilder`. The parser creates and populates a new `Configuration` for this read.

An `XMLConfigBuilder` is only parsed once. That rule does not mean the application's `SqlSessionFactoryBuilder` variable can only be called once in the entire lifetime of the JVM: each XML build can create a new parser. Even so, architecturally an application should still bootstrap the factory according to the lifecycle of the data source.

### 5.2. Reading properties and settings

Configuration placeholders must be resolved before they are used to create dependent components. For example, `${db.url}` must have a value when the parser builds the `DataSource`.

Settings determine policies such as column-name mapping, cache behavior, and default executor. The parser validates setting names; mistyping a property name is not a way to create a custom setting.

### 5.3. Registering Extension Components

The configuration can register type aliases, `TypeHandler`s, plugins, and factories for creating or reflecting on objects. These registries must be ready when Mapper metadata is parsed.

For example, a `TypeHandler` helps determine how to convert between a Java type and a JDBC type. The builder does not guess every business data type on its own; it prepares the mechanism so the execution layer can later use registered handlers.

### 5.4. Selecting the environment and Building the Connection Source

An environment includes the information needed for the data source and transaction management. The parser only selects the appropriate environment for the configuration being built.

`<transactionManager type="JDBC"/>` indicates using JDBC transactions in the standalone Java example. `<dataSource type="POOLED">` indicates MyBatis's pooled connection source. These two components are configured at bootstrap, whereas actual connections and transactions belong to the subsequent execution path.

### 5.5. Loading Mappers and Statements

When reading Mapper XML, MyBatis records the namespace, cache if present, result maps, reusable SQL fragments, and statements. Information about each statement is represented via `MappedStatement` along with related structures such as `SqlSource`.

With dynamic SQL, bootstrap prepares the SQL representation structure. The concrete SQL string and parameter values are determined from input at execution time; the builder does not pre-run every `<if>` branch for every possible dataset.

Mutually referencing mappings may need to be finalized after related resources are read. Therefore, not every reference error is guaranteed to surface immediately on the `build(...)` call; some errors may appear when metadata is accessed or the statement is used.

### 5.6. Returning the Factory

After obtaining `Configuration`, the builder creates the factory. The factory provides `openSession(...)`; it does not hold a pre-opened shared session for all requests to access concurrently.

The configuration can be retrieved with `factory.getConfiguration()` to inspect Mapper or statement registrations. Although the API allows accessing the configuration object, the published configuration should be treated as stable: finish registrations before multiple threads begin opening sessions, and avoid modifying registries while serving traffic.

## 6. Environment Selection Rules

Suppose the environments section is expanded as follows:

```xml
<environments default="local">
  <environment id="local">
    <transactionManager type="JDBC"/>
    <dataSource type="UNPOOLED">
      <property name="driver" value="org.postgresql.Driver"/>
      <property name="url" value="${local.url}"/>
      <property name="username" value="${db.username}"/>
      <property name="password" value="${db.password}"/>
    </dataSource>
  </environment>
  <environment id="test">
    <transactionManager type="JDBC"/>
    <dataSource type="UNPOOLED">
      <property name="driver" value="org.postgresql.Driver"/>
      <property name="url" value="${test.url}"/>
      <property name="username" value="${db.username}"/>
      <property name="password" value="${db.password}"/>
    </dataSource>
  </environment>
</environments>
```

This snippet replaces the `<environments>` section of the example and requires corresponding properties to be used.

| Call | Requested Environment |
| --- | --- |
| `build(input)` | `local`, taken from `default` |
| `build(input, "test")` | `test` |
| `build(input, null, properties)` | `local`, while also receiving external properties |
| `build(input, "production")` | Looks for `production`; does not fall back to `local` |

If a non-existent ID is requested, do not assume with certainty that the builder will throw an error right at environment selection. The configuration may end up without a usable `Environment`, and the error may only appear when opening a session is needed. In a standalone Java application requiring a DataSource, validate the bootstrap result:

```java
if (factory.getConfiguration().getEnvironment() == null) {
    throw new IllegalStateException(
            "No matching environment for MyBatis configuration");
}
```

This check only confirms an environment exists, not that connections work. When needing to clearly distinguish environments, the application can additionally compare `getEnvironment().getId()` with the requested ID.

A factory is built from one selected environment. Calling `openSession()` does not mean MyBatis rotates across the environments in the XML. If an application truly needs two databases with two independent configurations, it can manage two factories and route calls to the corresponding factory.

## 7. Properties Precedence Order

When the same key is provided from multiple sources, the later-applied source overrides the earlier one:

1. Child `<property>` elements declared directly inside `<properties>`.
2. Values from `resource` or `url` of `<properties>`.
3. The `Properties` object passed into `build(...)`.

Example:

```xml
<properties resource="db.properties">
  <property name="db.username" value="inline_user"/>
</properties>
```

```properties
# In db.properties
db.username=file_user
```

```java
Properties overrides = new Properties();
overrides.setProperty("db.username", "runtime_user");
```

The resulting value used is `runtime_user` if that object is passed into build. If that value is not passed, `file_user` overrides `inline_user`.

`resource` and `url` are two ways to specify a properties source; do not configure both simultaneously on the same `<properties>` element.

Builder properties are a bootstrap-time configuration mechanism. Modifying the external `Properties` object after the factory has been created is not a guaranteed mechanism to change a running DataSource. Switching configurations requires explicit lifecycle design and resource management.

## 8. Direct Initialization Using Configuration

The application can provide a `Configuration` object instead of an overall configuration XML. The example below uses Mapper annotations so it does not depend on Mapper XML in this variant.

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface AnnotatedProductMapper {
    @Select("SELECT id, name, unit_price FROM product WHERE id = #{id}")
    Product findById(@Param("id") long id);
}
```

```java
package example.mybatis;

import javax.sql.DataSource;
import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.TransactionFactory;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class JavaConfigBootstrap {
    private JavaConfigBootstrap() {
    }

    public static SqlSessionFactory createFactory(
            String url, String username, String password) {
        DataSource dataSource = new PooledDataSource(
                "org.postgresql.Driver", url, username, password);
        TransactionFactory transactions = new JdbcTransactionFactory();
        Environment environment = new Environment(
                "local", transactions, dataSource);

        Configuration configuration = new Configuration(environment);
        configuration.setMapUnderscoreToCamelCase(true);
        configuration.addMapper(AnnotatedProductMapper.class);

        return new SqlSessionFactoryBuilder().build(configuration);
    }
}
```

The `build(Configuration)` overload uses the provided configuration. It does not automatically load `mybatis-config.xml`, does not apply omitted XML defaults, and does not automatically scan all Mappers in the project. The application is responsible for registering the needed components.

The standard factory holds a reference to this configuration; `build(configuration)` should not be understood as creating an independent copy and freezing the configuration. If the same `Configuration` is used to create multiple factories, those factories may reference that very same configuration object.

The Java approach is convenient when the application already has a `DataSource` managed elsewhere. In that case, pass that DataSource into the environment instead of accidentally creating an extra pool. Whichever side creates or owns the DataSource must define responsibility for closing it when the application stops.

## 9. A Successful Build Is Not Enough to Confirm the Database Works

Distinguish three levels of verification:

| Level | What Was Just Confirmed | What Is Not Yet Fully Confirmed |
| --- | --- | --- |
| Factory creation succeeds | Input was processed sufficiently to return a factory | JDBC connectivity, SQL permissions, schema, and all actual statements |
| Obtaining a connection succeeds | Driver, address, and credentials are sufficient to connect at that moment | Permissions on each table, correctness of all SQL and mappings |
| Executing a representative query succeeds | Path of that specific query, including SQL and result mapping | All other queries, dynamic SQL branches, or transaction scenarios |

With the example's typical DataSource and without components requiring early metadata, creating the factory usually does not open a physical connection yet. Even `openSession()` may only create the session and transaction objects, while the connection is acquired when SQL execution is actually needed.

However, one cannot claim that bootstrap **always** never touches the database. For example, a configured `databaseIdProvider` may need to retrieve metadata from a connection to identify the DBMS; a DataSource or custom component may also initialize connections early.

Therefore, both of the following statements lack necessary qualification:

- "If the factory builds, the password is definitely correct."
- "Every connection error can only happen on the first query."

If the application needs to verify database readiness before receiving traffic, design an appropriate connection check or representative query. Distinguish this check from simply parsing XML.

## 10. Common Errors and How to Isolate Them

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| `mybatis-config.xml` not found | Resource missing from classpath or wrong path | Check resource path in the application package |
| Configuration parse error | Malformed XML, wrong element order, or invalid setting | Read the root cause and reported configuration location |
| Cannot create type alias or handler | Wrong class name, missing dependency, class fails instantiation requirements | Check the configured class and classpath |
| Mapper resource not found | Wrong `<mapper resource>` path or file not packaged | Verify resource name, including case sensitivity |
| Mapper not registered | Interface exists in source but is not registered | Register via XML, annotation/package scan, or Java according to the configuration in use |
| `Invalid bound statement` | Interface and statement mismatch, or XML was not loaded | Check namespace, method ID, and Mapper resource |
| Duplicate statement or duplicate registration | Multiple sources declare the same statement identifier | Identify declaration sources for each statement |
| Opening session fails due to missing environment | Non-existent ID chosen or environment not attached in standalone Java | Check the factory's environment after bootstrap |
| Driver, authentication, or connection error | JDBC driver, URL, credentials, or database not ready | Inspect at the moment a real connection is acquired |
| SQL syntax error or missing table | SQL is only validated by the database at execution time, or schema differs from expected | Execute a representative query against the right database/schema |

When XML build fails, MyBatis usually wraps the cause in a persistence-layer exception. Reading only the outermost message such as "Error building SqlSession" may not be enough. Inspect the `cause` chain, the resource being parsed, and the related statement identifier if present.

Do not handle parse errors by catching every exception and returning `null`. That loses context and defers the failure until request handling. If MyBatis is a required dependency of the application, let startup fail with a sufficiently clear message.

## 11. Lifecycle and Error-Prone Choices

### 11.1. Creating the Factory per Request

```java
// Bootstrap should not be placed here.
public Product loadProduct(long id) throws Exception {
    SqlSessionFactory factory = MyBatisBootstrap.createFactory(
            new Properties());
    try (SqlSession session = factory.openSession()) {
        return session.getMapper(ProductMapper.class).findById(id);
    }
}
```

Each call can re-parse configuration, re-register Mappers, and create a new DataSource. If the configuration uses a pool, this also risks creating multiple pools with uncontrolled lifecycles.

Initialize the factory once and pass it into the repository:

```java
package example.mybatis;

import java.util.Objects;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ProductRepository {
    private final SqlSessionFactory factory;

    public ProductRepository(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public Product findById(long id) {
        try (SqlSession session = factory.openSession()) {
            return session.getMapper(ProductMapper.class).findById(id);
        }
    }
}
```

### 11.2. Using a Single Session as a Singleton

Holding a `SqlSession` in a shared field for all requests mixes transaction scopes, executor state, and local cache across unrelated tasks. The proper organization in standalone Java is to share the factory, open a session for each unit of work, and close it within that scope.

A unit of work can include multiple repository calls that need the same transaction. In that case, design the service layer so they receive the same session or the same transaction mechanism; do not mechanically apply "every method always opens its own session" if that breaks atomicity requirements.

### 11.3. Treating the Factory as a Resource with a Generic close

The `SqlSessionFactory` interface does not provide a generic `close()` method like `SqlSession`. Closing a session returns the connection according to the DataSource mechanism, but does not mean closing the entire pool.

If the application creates a `PooledDataSource` itself, shutdown lifecycle must handle the pool via its corresponding API, such as `forceCloseAll()` on this DataSource type. If the pool is owned by a framework or container, let the owner manage its lifecycle instead of closing it on every query.

### 11.4. Modifying Configuration After Serving Traffic

Modifying the Mapper registry, interceptors, or settings while requests are running easily causes components to see inconsistent configuration. Bootstrap should complete before publishing the factory to business-processing threads. If dynamic configuration changes are needed, a separate replacement and resource-reclamation mechanism must be designed; the builder does not provide a built-in safe hot-reload workflow.

## 12. Relationship to Spring Boot

In a Spring Boot application integrating MyBatis, the integration mechanism typically builds and registers `SqlSessionFactory` in the container. MyBatis-Spring has `SqlSessionFactoryBean` to create a factory from a DataSource and Spring-managed configuration.

Distinguish:

- `SqlSessionFactoryBuilder`: bootstrap API belonging to MyBatis core.
- `SqlSessionFactoryBean`: Spring integration component for producing a `SqlSessionFactory`.
- `SqlSessionTemplate`: session-access component managed by MyBatis-Spring, designed to be safely shared and to coordinate with Spring transactions.

Therefore, the rule "do not share `DefaultSqlSession` across multiple threads" must not be extrapolated into "every object exposing the session API must be manually created per request." In Spring, the application typically injects Mappers and lets the framework coordinate sessions with the active transaction.

Do not copy the standalone Java example verbatim into a Spring service and build extra factories inside each method. That can create data access paths outside the configuration and transactions managed by the container. Understanding the builder explains initialization underneath, while the application must follow the lifecycle of the chosen integration mechanism.

## 13. Self-Check Questions

### Question 1: Why should the builder be a local variable while the factory is long-lived?

The builder is only needed during the stage of creating the configuration and factory. The factory holds the configuration to serve many session openings; recreating it repeatedly incurs bootstrap cost and can multiply the number of pools.

### Question 2: If an XML file has two environments, does the factory use both at the same time?

No. A build selects one environment by the passed ID or the default ID. If two independent configurations are needed, design two factories or a separately managed routing mechanism.

### Question 3: If the password is wrong yet build succeeds, does that mean MyBatis ignored the configuration?

Not necessarily. If bootstrap does not yet need a connection, the authentication error has not had a chance to occur. A connection check or representative query verifies that part.

### Question 4: Do properties passed to the builder substitute for Mapper parameters?

No. Properties serve configuration substitution during initialization. Mapper parameters are passed per call and bound into SQL at execution time.

### Question 5: Does simply calling build(configuration) automatically discover Mapper XML files in the project?

No. This overload uses the provided object; registering Mappers and required resources is the responsibility of building the configuration beforehand.

### Question 6: Can a Mapper be returned outside the session's try-with-resources block?

This should not be done with a Mapper proxy obtained from a standalone Java session. The proxy is bound to that session; once the session closes, the proxy no longer has a valid execution scope for further work.

## 14. Practice Exercises

Perform in a separate test application, with a prepared database and schema:

1. Apply the XML example, create the `product` table with columns `id`, `name`, `unit_price`, insert a record, and call `findById`.
2. Inspect `factory.getConfiguration().getEnvironment().getId()` after bootstrap to confirm the selected environment.
3. Set `db.username` in all three properties sources; observe the final configuration value with a local check without logging passwords.
4. Intentionally rename the Mapper resource to observe the resource-loading error. Then restore it and rename the statement ID to compare when the binding error surfaces.
5. Try invalid credentials and note whether the error appears at build, connection acquisition, or query execution in your actual configuration. Explain based on whether any component requests a connection early.
6. Switch to Java `Configuration` and Mapper annotations; keep the same query behavior while clearly identifying where the DataSource is created and where it is closed.

The outcome should explain two boundaries: bootstrap prepares configuration so the factory can open sessions, while SQL execution and transactions happen within the scope of session usage. Clearly distinguishing these two boundaries forms the foundation for learning executors, caching, batching, and transaction integration consistently.