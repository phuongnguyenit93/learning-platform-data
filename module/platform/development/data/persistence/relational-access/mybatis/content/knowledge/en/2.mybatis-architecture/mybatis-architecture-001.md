# Role of Configuration in Runtime Settings

## 1. Where Does Configuration Sit in the MyBatis Architecture?

When a Java application calls a Mapper method, MyBatis needs to know the corresponding SQL, how to pass parameters to JDBC, how to construct objects from a `ResultSet`, the transaction mechanism, and the caching rules. This information is gathered in the `org.apache.ibatis.session.Configuration` object.

In the **Architecture** chapter of the **MYBATIS** module, `Configuration` can be understood as the central store of settings and metadata that MyBatis uses during execution. It allows the application to write SQL explicitly while consistently applying mapping rules, type handling, and execution component creation.

`Configuration` is not a database connection, not a transaction session, and not a place to store parameters specific to each individual call. A configuration is typically built at application startup and then shared by multiple sessions throughout the lifecycle of the `SqlSessionFactory`.

```mermaid
flowchart TD
    A[XML, Java, and integration settings] --> B[Configuration]
    B --> C[SqlSessionFactory]
    C --> D[SqlSession for a unit of work]
    D --> E[Mapper proxy]
    E --> F[Look up MappedStatement]
    F --> G[Executor and JDBC handlers]
    G --> H[Database]
    B -. provides settings and registries .-> F
    B -. creates or configures components .-> G
```

The diagram illustrates usage relationships; it does not mean that each time a `SqlSession` is opened, the entire `Configuration` is copied. In typical usage, sessions from the same factory reference the same configuration.

## 2. Distinguishing Similarly Named Objects

| Component | Main Responsibility | Typical Lifecycle |
| --- | --- | --- |
| `mybatis-config.xml` file | A configuration declaration source | Read when building the factory |
| `Configuration` | Holds settings, registries, and loaded metadata | Bound to the factory, usually exists alongside the application |
| `SqlSessionFactoryBuilder` | Reads input and builds the factory | Used during the initialization phase |
| `SqlSessionFactory` | Opens sessions based on the built configuration | Shared, usually one instance per data access configuration |
| `SqlSession` | Executes data operations within a session | Short-lived; not shared concurrently across threads |
| `MappedStatement` | Describes a registered MyBatis statement | Resides in the configuration and is reused |
| `BoundSql` | SQL and parameter binding metadata for a single execution preparation | Bound to a specific execution context |

A key point to keep clear: `MappedStatement` describes the statement, while parameter values and results of a request are not written into it as shared state. For dynamic SQL, `MappedStatement` can hold a `SqlSource` to produce different `BoundSql` instances based on the parameters of each call.

## 3. What Does Configuration Contain?

### 3.1. Behavior-Controlling Settings

Settings determine many default behaviors of MyBatis, for example:

- `mapUnderscoreToCamelCase`: supports automatic mapping of column names such as `display_name` to the `displayName` property.
- `defaultStatementTimeout`: sets the default timeout for JDBC statements, in seconds.
- `defaultFetchSize`: provides a fetch size hint to the driver.
- `defaultExecutorType`: selects the default executor type such as `SIMPLE`, `REUSE`, or `BATCH`.
- `localCacheScope`: determines the session local cache scope, typically `SESSION` or `STATEMENT`.
- `cacheEnabled`: enables or disables the use of configured second-level caching.

These settings have their own scopes and application conditions. For example, `cacheEnabled=true` does not automatically create a second-level cache for every Mapper; a namespace still needs an appropriate cache or cache-reference declaration. `defaultFetchSize` is a hint for the driver, not a guarantee that only that exact number of rows is held in memory at a time.

Default values do not always win either. A specific declaration on a statement can override the default for that statement; when opening a session, the application can also specify an executor type instead of `defaultExecutorType`.

### 3.2. SQL and Mapping Metadata

`Configuration` manages structures read from Mapper XML or annotations:

| Data | Meaning |
| --- | --- |
| `MappedStatement` | An identified statement, including command type, SQL source, parameter/result configuration, and execution attributes |
| `ResultMap` | Rules for mapping results to objects, including explicit mappings and complex result structures |
| SQL fragment | Reusable `<sql>` fragments via `<include>` when building statements |
| Cache and cache references | Shared cache metadata per namespace when declared |

These structures prevent MyBatis from having to re-read Mapper XML files for every call. However, "Mapper loaded" does not mean every dynamic SQL string is fixed at startup: `<if>`, `<choose>`, or `<foreach>` branches can still be evaluated according to runtime input.

### 3.3. Extension Registries

A registry is a place to register and look up components by type or identifier. Important registries include:

- **MapperRegistry**: manages registered Mapper interfaces and supports creating proxies for the current session.
- **TypeAliasRegistry**: maps shorthand names in declarations to Java classes.
- **TypeHandlerRegistry**: selects the handler that converts between Java and JDBC types when setting parameters or reading results.

For example, declaring the alias `Account` makes XML shorter. An alias does not by itself decide which property a data row must map to. That responsibility belongs to `resultMap`, auto-mapping, and the result-handling mechanism.

Similarly, registering a Mapper only handles interface recognition and proxy creation. A Mapper method still needs a valid statement from XML, annotations, or a corresponding SQL provider mechanism.

### 3.4. Environment and Supporting Components

In standalone MyBatis integration, `Configuration` holds the selected `Environment`. `Environment` combines a `DataSource` and a `TransactionFactory`, along with an environment identifier.

Other configurable components include:

- `ObjectFactory` to create result objects.
- `ObjectWrapperFactory` and `ReflectorFactory` to support property access and reflection.
- An interceptor chain to add behavior at extension points supported by MyBatis.
- `LanguageDriver` to handle how SQL is represented and built.
- `databaseId` to support selecting statements per database management system when appropriately configured.

`Configuration` gathers these components for the execution pipeline to use. It does not replace the responsibilities of a connection pool, JDBC driver, or external transaction manager.

## 4. From Declaration to Usable Configuration

A typical initialization flow with XML consists of the following steps:

1. The application reads `mybatis-config.xml` and may additionally pass `Properties`.
2. The configuration builder parses settings, environments, aliases, TypeHandlers, plugins, and Mappers.
3. Mappers are loaded; statements and mappings are registered into `Configuration`.
4. MyBatis builds `SqlSessionFactory` from that configuration.
5. The application uses the factory to open sessions when data access work occurs.

Some references in Mappers may need to be resolved after related components are loaded. Therefore, finishing reading an XML segment alone should not be treated as proof that every Mapper method is ready for execution. Nor should it be inferred that a successfully built factory means the SQL has been test-run against the database: MyBatis does not automatically execute all business statements during initialization.

### XML Configuration Example

The following example assumes the classes `com.example.persistence.AccountMapper` and `com.example.domain.Account` already exist. Connection details are passed from the runtime environment; real passwords are not written into the lesson.

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <properties>
    <property name="jdbc.driver" value="org.postgresql.Driver"/>
  </properties>

  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
    <setting name="defaultStatementTimeout" value="5"/>
    <setting name="localCacheScope" value="SESSION"/>
  </settings>

  <typeAliases>
    <typeAlias alias="Account" type="com.example.domain.Account"/>
  </typeAliases>

  <environments default="development">
    <environment id="development">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="${jdbc.driver}"/>
        <property name="url" value="${jdbc.url}"/>
        <property name="username" value="${jdbc.username}"/>
        <property name="password" value="${jdbc.password}"/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/AccountMapper.xml"/>
  </mappers>
</configuration>
```

The order of element groups in the configuration XML matters; for example, placing `settings` before `typeAliases` and `mappers` after `environments`. Positions should not be rearranged arbitrarily based on formatting preference.

The initialization code below is a Java method body; environment variables should be thoroughly validated in the application's startup code:

```java
Properties variables = new Properties();
variables.setProperty("jdbc.url", System.getenv("APP_JDBC_URL"));
variables.setProperty("jdbc.username", System.getenv("APP_JDBC_USERNAME"));
variables.setProperty("jdbc.password", System.getenv("APP_JDBC_PASSWORD"));

SqlSessionFactory factory;
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    factory = new SqlSessionFactoryBuilder()
        .build(reader, "development", variables);
}

Configuration configuration = factory.getConfiguration();
```

The MyBatis classes in the snippet belong to `org.apache.ibatis.io.Resources` and `org.apache.ibatis.session.*`; `Reader` belongs to `java.io`, and `Properties` belongs to `java.util`.

If a property with the same name appears in multiple sources of the `<properties>` mechanism, values declared directly inside `<properties>` are read first, `resource` or `url` sources are applied next, and `Properties` passed to the builder are applied last. This rule explains how environment-specific values are overridden during configuration building; it does not mean modifying an environment variable after startup automatically updates a running factory.

## 5. How Does Configuration Participate in a Mapper Call?

Suppose the application has a table:

```sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);
```

The Java object used in the example is a JavaBean with a no-arg constructor, getters, and setters for two properties:

```java
package com.example.domain;

public class Account {
    private Long id;
    private String displayName;

    public Account() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

Mapper interface:

```java
package com.example.persistence;

import com.example.domain.Account;
import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    Account findById(@Param("id") long id);
}
```

Corresponding `mapper/AccountMapper.xml` file:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.AccountMapper">
  <resultMap id="accountResult" type="Account">
    <id property="id" column="id"/>
    <result property="displayName" column="display_name"/>
  </resultMap>

  <select id="findById"
          resultMap="accountResult"
          timeout="3">
    SELECT id, display_name
    FROM account
    WHERE id = #{id}
  </select>
</mapper>
```

Here an explicit `resultMap` is used to clearly show mapping metadata. The rule `display_name → displayName` in the example does not depend on `mapUnderscoreToCamelCase`, because an explicit `<result>` declaration is present.

When application code calls:

```java
try (SqlSession session = factory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    Account account = mapper.findById(42L);
    System.out.println(account == null ? "Not found" : account.getDisplayName());
}
```

MyBatis processes this along these main steps:

1. `SqlSession` uses the registry in configuration to obtain a Mapper proxy for the registered interface.
2. The `findById` call is associated with the statement having the full identifier `com.example.persistence.AccountMapper.findById`.
3. The statement provides the SQL source and `resultMap`; the call's parameter is used to build `BoundSql` and parameter binding information.
4. The Executor and handlers coordinate with JDBC to prepare, bind parameters, execute, and read results.
5. Appropriate `TypeHandler`s assist in converting JDBC data; `ResultMap` guides populating values into `Account`.

In this statement, `timeout="3"` is a statement-specific setting and overrides the default `5` seconds. Whether the query is actually canceled in practice still depends on the capabilities of the JDBC driver and database system; statement timeout is not equivalent to an absolute deadline for the entire HTTP request.

The `#{id}` syntax creates a parameter binding placeholder. It differs from `${...}` in the earlier XML configuration: there `${jdbc.url}` is a variable used when reading configuration. Do not use `${...}` string substitution in SQL to inject arbitrary user input values.

## 6. Configuration Creates and Connects Execution Components

`Configuration` is not just a collection of key–value pairs. It also provides factory methods for internal components based on the settings it holds, such as `newExecutor`, `newStatementHandler`, `newParameterHandler`, and `newResultSetHandler`.

| Component | Runtime Responsibility |
| --- | --- |
| `Executor` | Coordinates queries, updates, and execution-related tasks, caching, and batching |
| `StatementHandler` | Prepares and operates the JDBC statement |
| `ParameterHandler` | Binds parameter values to the JDBC statement |
| `ResultSetHandler` | Reads JDBC results and produces Java results |

In the default flow, the executor type setting determines choosing `SIMPLE`, `REUSE`, or `BATCH`. Additional layers such as caching mechanisms and plugins can participate according to configuration. Interceptors are applied at extension points supported by MyBatis, not arbitrarily intercepting any Java call in the application.

For example, choosing the `BATCH` executor changes how update operations are grouped and when they are sent down to JDBC. It does not automatically turn every query into a bulk SQL statement, nor does it establish business commit boundaries on its own. Using batch properly still requires understanding session lifecycle, flushing, and transactions.

You should not call the handler factory methods mentioned above directly in ordinary business code. Knowing they exist helps explain why a change in `Configuration`, such as adding a plugin before building the factory, can affect execution components created later.

## 7. State That Does Not Belong to Configuration

### 7.1. Connections and Transactions of Individual Sessions

`Environment` provides a way to obtain connections and create transaction objects, but that does not mean all sessions share one connection or one open transaction.

In standalone MyBatis usage:

```java
try (SqlSession session = factory.openSession(false)) {
    // Perform write operations through Mappers of this session.
    // If the unit of work succeeds:
    session.commit();
}
```

`false` indicates that auto-commit is not enabled for the session opened this way. When actual write operations occur, the application must control commit/rollback per unit of work. A flag in `Configuration` cannot replace the decision of "which operations must succeed together."

When integrating with Spring, Spring's transaction manager and `@Transactional` scope govern transactions according to the integration configuration. Do not mechanically bring standalone MyBatis manual session opening and committing into a Spring service.

### 7.2. Local Cache and Second-Level Cache

`localCacheScope` lives in `Configuration`, while local cache data belongs to the session's executor. Thus, two `SqlSession`s can share a configuration without sharing a local cache as if they were the same session.

A second-level cache configured per namespace can be used by multiple sessions according to MyBatis's mechanism. Do not interpret `cacheEnabled=true` as "every result is always fresh" or "every query is cached." Cacheability also depends on Mapper declarations, statement attributes, transactions, and cache mechanism conditions.

### 7.3. Parameters, Dynamic SQL, and Request Results

Values such as `id=42`, a list of search criteria, or a returned `Account` object belong to a specific call. Do not store them in a shared interceptor or a component residing in configuration as unprotected mutable fields.

A plugin can be used by multiple sessions. If a plugin stores `currentUserId` in an instance variable for use in one request, another request may overwrite that value. Extension design must respect the scope and concurrency of shared objects.

## 8. Java Initialization Without XML Configuration

`Configuration` can be created in Java and passed into the builder. The example below assumes `dataSource` has already been created by the application and has a managed lifecycle:

```java
import javax.sql.DataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class MyBatisFactoryProvider {
    private MyBatisFactoryProvider() {
    }

    public static SqlSessionFactory create(DataSource dataSource) {
        Environment environment = new Environment(
            "application",
            new JdbcTransactionFactory(),
            dataSource
        );

        Configuration configuration = new Configuration(environment);
        configuration.setMapUnderscoreToCamelCase(true);
        configuration.setDefaultStatementTimeout(5);
        configuration.setDefaultExecutorType(ExecutorType.SIMPLE);
        configuration.addMapper(HealthMapper.class);

        return new SqlSessionFactoryBuilder().build(configuration);
    }
}
```

To keep the SQL source self-explanatory in the example, `HealthMapper` uses an annotation and resides in the same package as the class above:

```java
import org.apache.ibatis.annotations.Select;

public interface HealthMapper {
    @Select("SELECT 1")
    int ping();
}
```

`SELECT 1` suits PostgreSQL in the context of the example; if using another DBMS, choose an appropriate connection-check SQL.

For Mappers using XML instead of annotations, ensure the corresponding XML resource is loaded according to the chosen registration method. Do not assume arbitrary XML paths on the classpath are automatically discovered just because `addMapper` was called.

Building via Java and building via XML both lead to the same runtime configuration model. Choosing between them mainly concerns how declarations are organized and provided, and does not create two different MyBatis engines.

## 9. Sharing Configuration While Avoiding Arbitrary Runtime Mutation

Setter APIs and registration methods make `Configuration` technically mutable. However, standard practice is to finalize configuration during bootstrap and then use it stably when serving requests.

There is no guarantee that changing a setting on a configuration object being used by multiple threads will synchronously update all already-created components. For example:

- An already-created executor does not automatically turn from `SIMPLE` into `BATCH` because the default value was changed.
- Loaded statements, mappings, and cache references depend on one another; changing one part can leave inconsistent structures.
- Adding or modifying registries while other threads are performing lookups can cause lifecycle and concurrency risks.
- Editing an XML file on disk does not automatically trigger the factory to reload the resource.

`factory.getConfiguration()` returns the configuration the factory is using, not an isolated copy for experimenting with setters.

If large-scale configuration changes are needed, a more controllable approach is usually to build a complete new factory, verify it, and switch usage according to the application's lifecycle design. When also replacing the `DataSource`, active sessions and old connection resources must be managed as well. That is a separate operational process; `Configuration` does not provide a built-in complete hot-reload mechanism.

With multiple databases or multiple independent setting groups, an application may have multiple factories. Ensure Mappers, data sources, and transaction managers are wired properly for each group to avoid running statements against the wrong target.

## 10. Relationship to Spring Boot Integration

In a Spring Boot application using MyBatis integration, the framework typically participates in building `SqlSessionFactory`, loading Mappers, and applying application configurations. The MyBatis `Configuration` object still exists underneath the integration layer and still performs the role described.

Input sources can be envisioned as application properties, configuration XML if used, and configuration customization code. Specific property names, extension points, and application order depend on the integration version in use; do not infer precedence from standalone MyBatis's `<properties>` rules.

When encountering a property that has no effect, determine:

1. Which factory is actually injected by Spring into the data access component.
2. Whether the final setting is present in that factory's `Configuration`.
3. Whether the statement has a specific setting overriding the default.
4. Whether the observed behavior depends on the driver, transaction manager, or session cache.

Inspecting the actual configuration in use helps avoid editing one configuration bean while the Mapper belongs to a different factory.

## 11. Observing and Inspecting the Built Configuration

Certain conditions can be checked after initialization, before receiving traffic. The example below uses the XML factory configuration with `AccountMapper` from earlier:

```java
Configuration configuration = factory.getConfiguration();
String statementId =
    "com.example.persistence.AccountMapper.findById";

if (!configuration.hasMapper(AccountMapper.class)) {
    throw new IllegalStateException("AccountMapper is not registered yet");
}

if (!configuration.hasStatement(statementId)) {
    throw new IllegalStateException("Missing statement: " + statementId);
}

if (!configuration.isMapUnderscoreToCamelCase()) {
    throw new IllegalStateException("Missing expected column-name mapping setting");
}

Integer timeout = configuration
    .getMappedStatement(statementId)
    .getTimeout();

System.out.println("Statement timeout: " + timeout);
```

With the sample XML, the statement timeout is `3`. This check confirms registration metadata and configuration values, not that the SQL runs properly against the real schema. Some statement lookup operations can also trigger finishing pending definitions, so Mapper loading errors may surface at this point.

Integration checks should include real data and queries when wanting to prove:

- Table names, column names, and SQL syntax are compatible with the database.
- Parameters are bound properly and results are mapped properly.
- Custom TypeHandlers handle both regular values and `NULL` as required.
- Commit, rollback, cache, and batch behave as expected in a real lifecycle.

When writing diagnostic logs, output only necessary values such as statement name, executor type, or timeout. Do not dump all configuration variables if they may contain passwords or sensitive connection details.

## 12. Common Misconceptions

| Statement | Correct Understanding |
| --- | --- |
| "Every request must create a Configuration." | Typically one configuration is built for a factory and reused; each unit of work uses an appropriate session. |
| "Editing XML makes subsequent requests use the new SQL immediately." | A running factory keeps the loaded configuration; there is no automatic reload mechanism in the standard model. |
| "Enabling camel case fixes every mapping error." | This setting assists auto-mapping; column names, Java types, resultMaps, and result structures still must be verified. |
| "Registering a Mapper interface means every method has SQL." | Each method needs a corresponding statement from a valid SQL source. |
| "Configuration is shared, so SqlSession can be shared too." | A session holds execution state and must not be shared concurrently across threads. |
| "Enabling cache means queries always use second-level cache." | Second-level cache requires declaration and also depends on execution conditions of the statement, session, and transaction. |
| "Default timeout guarantees a request finishes in that exact number of seconds." | This is a JDBC-level statement setting; total request time includes many other components. |
| "Changing defaultExecutorType changes every open session." | Executor type is chosen when creating execution components; already-created objects do not change type automatically. |

## 13. Reinforcement Exercises

### Exercise 1: Classifying State Scope

Classify the following items into shared configuration or session/call state: `ResultMap`, the value `id=42`, `TypeHandlerRegistry`, local cache, `Environment`, the newly read `Account` object.

**Answer hint:** `ResultMap`, `TypeHandlerRegistry`, and `Environment` belong to shared configuration. The `id` value, local cache, and `Account` result belong to the corresponding call or session. A custom TypeHandler must also be designed for reuse, not keeping request data in instance variables.

### Exercise 2: Explaining Timeout

Global configuration sets `defaultStatementTimeout=5`, while the `findById` statement sets `timeout=3`. Explain which value is used and why this does not guarantee an HTTP request always finishes within three seconds.

**Answer hint:** The statement has its own timeout of three seconds. A request may also spend time waiting for a connection, pre/post-SQL processing, or calling other systems; actual query cancellation effectiveness also depends on the JDBC layer and the database.

### Exercise 3: Diagnosing a Missing Mapper

The factory built successfully, but calling a Mapper method reports that the statement was not found. Check in order: the factory in use, whether the interface is registered, whether XML was loaded, whether the namespace matches the interface's fully qualified name, and whether `id` matches the method name.

The goal is to properly connect the Java call to the metadata in `Configuration`, rather than randomly adding unrelated settings.

## 14. Key Takeaways

`Configuration` is MyBatis's runtime configuration hub: it holds settings, Mappers, statements, mappings, registries, and extension components. `SqlSessionFactory` uses this configuration to open sessions; within a session, execution components continue to rely on configuration to handle SQL and results.

A stable configuration allows application-authored SQL to execute with consistent mapping and type-handling rules. Standard usage is to configure thoroughly at startup, share the factory, manage sessions per unit of work, and separately verify behaviors that require a real database.