# Configuring Environments and Selecting the Active Environment

## 1. Objectives and Scope

In the **Configuration** chapter of the **MYBATIS** module, `environments` defines the connection and transaction management context used by a `SqlSessionFactory`. As a result, the same set of Mappers can work with different data sources at application startup, provided schemas and SQL are compatible.

MyBatis helps you write SQL explicitly and map parameters and results to Java objects. However, valid SQL can still run against the wrong database if the wrong environment is selected. Therefore, you need to understand environment selection before diving into SqlSession, resultMap, dynamic SQL, TypeHandler, cache, batching, and query testing.

After this lesson, you will be able to:

- Read the structure of `environments`, `environment`, `transactionManager`, and `dataSource`.
- Distinguish the default environment from an explicitly selected environment when building a factory.
- Explain why one factory has only one active configured environment.
- Organize properties and verify the selected configuration.
- Avoid confusing environment IDs with database names, database vendors, or Spring profiles.
- Apply the boundary between plain MyBatis and MyBatis-Spring/Spring Boot properly.

The XML and Java examples in this lesson describe MyBatis 3 configuration. They require the corresponding dependencies, JDBC driver, and resources before execution.

## 2. An Environment Is a Configuration Bundle, Not an SQL Query

An environment consists of these core parts:

```text
Environment
    ├── id
    ├── TransactionFactory
    └── DataSource
```

| Component | Role |
| --- | --- |
| `id` | Identifies the environment for selection when building configuration |
| `transactionManager` | Selects how transactions are created and coordinated in plain MyBatis |
| `dataSource` | Supplies JDBC connections to the target database |

Example:

```xml
<environments default="dev">
    <environment id="dev">
        <transactionManager type="JDBC" />
        <dataSource type="UNPOOLED">
            <property name="driver" value="org.h2.Driver" />
            <property name="url"
                      value="jdbc:h2:mem:mybatis_dev;DB_CLOSE_DELAY=-1" />
            <property name="username" value="sa" />
            <property name="password" value="" />
        </dataSource>
    </environment>
</environments>
```

The XML snippet declares an in-memory H2 database for a local example. It does not create tables, load sample data, or register Mappers. Those require separate steps or configuration.

`id="dev"` is a name chosen by the configurator. MyBatis does not automatically attach semantics like "safe to wipe data" or "test data only" to that name.

## 3. XML Structure and Element Order

In MyBatis XML configuration, top-level elements must follow the supported configuration order. For the components used in this lesson, the order is:

```text
properties
    -> environments
    -> mappers
```

If you add `settings`, `typeAliases`, `typeHandlers`, or other components, they must also be placed in their proper positions within the configuration structure, not inserted arbitrarily after `mappers`.

A minimal complete configuration for two environments:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <properties resource="database.properties" />

    <environments default="dev">
        <environment id="dev">
            <transactionManager type="JDBC" />
            <dataSource type="UNPOOLED">
                <property name="driver" value="${dev.jdbc.driver}" />
                <property name="url" value="${dev.jdbc.url}" />
                <property name="username" value="${dev.jdbc.username}" />
                <property name="password" value="${dev.jdbc.password}" />
            </dataSource>
        </environment>

        <environment id="test">
            <transactionManager type="JDBC" />
            <dataSource type="UNPOOLED">
                <property name="driver" value="${test.jdbc.driver}" />
                <property name="url" value="${test.jdbc.url}" />
                <property name="username" value="${test.jdbc.username}" />
                <property name="password" value="${test.jdbc.password}" />
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper class="example.persistence.UserMapper" />
    </mappers>
</configuration>
```

Corresponding `database.properties` resource:

```properties
dev.jdbc.driver=org.h2.Driver
dev.jdbc.url=jdbc:h2:mem:mybatis_dev;DB_CLOSE_DELAY=-1
dev.jdbc.username=sa
dev.jdbc.password=

test.jdbc.driver=org.h2.Driver
test.jdbc.url=jdbc:h2:mem:mybatis_test;DB_CLOSE_DELAY=-1
test.jdbc.username=sa
test.jdbc.password=
```

The resource names here are examples for a project applying this lesson. `mybatis-config.xml` and `database.properties` must be packaged on the classpath, and `example.persistence.UserMapper` must be an actual interface registered appropriately.

The two URLs differ only in the in-memory database name. That difference is what separates `dev` and `test` data within the same H2 runtime context. Changing only the environment ID while keeping the same URL does not isolate data.

## 4. Environment Selection Rules

### 4.1. No ID Passed: Uses XML Default

```java
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder().build(reader);
}
```

With the XML above, the factory is built with environment `dev` because of `<environments default="dev">`.

`default` is a mechanism for selecting a configuration when no environment is specified via the API. It is not a connection priority order or a failover list if a database goes down.

If connecting to `dev` fails, MyBatis does not automatically fail over to `test` just because the XML also defines that environment.

### 4.2. Passing an ID: Selects a Specific Environment

```java
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder()
        .build(reader, "test");
}
```

Here the requested environment is `test`, even though `default` in XML remains `dev`.

IDs must match exactly. Do not expect `TEST`, `test `, or `testing` to normalize automatically to `test`.

### 4.3. Common Build Overloads

| Call with Reader | Requested Environment | Additional Properties |
| --- | --- | --- |
| `build(reader)` | Default in XML | None passed via API |
| `build(reader, "test")` | `test` | None passed via API |
| `build(reader, properties)` | Default in XML | Yes |
| `build(reader, "test", properties)` | `test` | Yes |

`properties` is a `java.util.Properties` object, not another environment. These overloads select two independent things: which environment is used and which placeholder values are supplied.

### 4.4. Do Not Rely on a Successful Build Alone to Conclude the ID Is Valid

If the requested ID matches no declared environment, do not assume every initialization path will detect it immediately in the same way. With standard configuration parsing, you can end up with a `Configuration` having no selected environment and only encounter an error on a subsequent usage step.

Applications should verify early that an environment actually exists and matches the requested ID, rather than waiting until the first SQL query.

## 5. Bootstrap Example with Selection Validation

The following class accepts only the two environments declared in the example and requires explicit selection:

```java
package example.config;

import java.io.IOException;
import java.io.Reader;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Properties;
import java.util.Set;

import org.apache.ibatis.io.Resources;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MyBatisFactories {
    private static final Set<String> ALLOWED_ENVIRONMENTS =
        new HashSet<>(Arrays.asList("dev", "test"));

    private MyBatisFactories() {
    }

    public static SqlSessionFactory build(
            String environmentId,
            Properties overrides) throws IOException {
        if (!ALLOWED_ENVIRONMENTS.contains(environmentId)) {
            throw new IllegalArgumentException("Unsupported environment");
        }

        SqlSessionFactory factory;
        try (Reader reader = Resources.getResourceAsReader(
                "mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder().build(
                reader, environmentId, overrides
            );
        }

        Environment selected = factory.getConfiguration().getEnvironment();
        if (selected == null || !environmentId.equals(selected.getId())) {
            throw new IllegalStateException("Failed to select requested environment");
        }

        return factory;
    }
}
```

Example invocation:

```java
Properties overrides = new Properties();
overrides.setProperty(
    "test.jdbc.url",
    "jdbc:h2:mem:mybatis_test_case_01;DB_CLOSE_DELAY=-1"
);

SqlSessionFactory testFactory = MyBatisFactories.build("test", overrides);
```

This is a validation convention of the sample application, not a rule requiring every project to name its environments `dev` and `test`.

The Reader is closed after the factory is created. The factory continues to live and can be used to open many sessions. There is no need to keep the XML resource open for the lifetime of the application.

This check only confirms configuration selection. It does not prove the JDBC driver can connect, the account has permissions, or the schema is ready.

## 6. Properties and Precedence Order

A placeholder such as `${test.jdbc.url}` receives its value from the properties MyBatis aggregates while reading configuration.

Standard precedence order, from lowest to highest:

1. Values declared directly inside `<properties>`.
2. Values from the `resource` or `url` specified on that element.
3. `Properties` values passed directly into the `build` method.

Example:

```xml
<properties resource="database.properties">
    <property name="test.jdbc.url"
              value="jdbc:h2:mem:fallback_test;DB_CLOSE_DELAY=-1" />
</properties>
```

If `database.properties` also defines `test.jdbc.url`, the value from the resource replaces the inline value. If Java code further passes `test.jdbc.url` via `overrides`, the API-passed value takes higher precedence.

What to distinguish:

```text
Selecting environment "test"
    -> Selects the <environment id="test"> block.

Overriding "test.jdbc.url"
    -> Changes the connection target referenced by that block.
```

You can select the right ID `test` yet accidentally override the URL to point at a database used by another environment. Therefore, checking the ID is only one verification layer, not complete proof of the data target.

Moreover, keys like `dev.jdbc.url` are merely property naming conventions. They do not carry authorization semantics or bind automatically to an environment named `dev`.

### 6.1. `${...}` Here Differs from SQL Parameters

In configuration, `${test.jdbc.url}` is a placeholder used to produce configuration values.

In a Mapper, `#{id}` is for SQL parameter binding; `${...}` in SQL is direct text substitution with its own consequences. Do not misapply configuration placeholder rules to concatenate user values into SQL.

### 6.2. Properties Do Not Automatically Read All OS Environment Variables

A key `${DB_PASSWORD}` in XML does not automatically get a value simply because the machine running the app has an OS environment variable of the same name, unless a mechanism feeds that value into the configuration's properties set.

The application can read deployment configuration sources and build a `Properties` object to pass into the builder, or let an integration framework handle it. Know which mechanism actually supplies the value; do not rely solely on the placeholder name.

When verifying configuration, inspect the environment ID, configuration source name, and non-sensitive target attributes approved for operations. Never print full `Properties` or JDBC URLs containing credentials just to prove environment selection.

## 7. Transaction Manager in an Environment

In plain MyBatis, the two common built-in configuration types are `JDBC` and `MANAGED`.

### 7.1. JDBC

```xml
<transactionManager type="JDBC" />
```

This type uses JDBC's transaction mechanism to coordinate commit, rollback, and connection resources according to the corresponding lifecycle.

Example write operation:

```java
try (SqlSession session = testFactory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    mapper.updateName(1L, "Test Name");
    session.commit();
}
```

The example assumes `UserMapper.updateName` is defined. Using the JDBC transaction manager does not mean every session auto-commits; standard `openSession()` does not enable auto-commit.

### 7.2. MANAGED

```xml
<transactionManager type="MANAGED" />
```

This type is intended for contexts where transactions are managed externally. Do not choose it just because the name suggests MyBatis will "manage better automatically." It does not supply a transaction coordinator for a standalone application.

Connection closing behavior must also align with the external manager and relevant configuration properties. Without an external transaction infrastructure, switching from JDBC to MANAGED can break the application's commit/rollback expectations.

In particular, `MANAGED` in XML is not how you replace MyBatis-Spring's transaction configuration. Spring integration has its own mechanism covered later.

## 8. DataSource in an Environment

Three common configuration types in MyBatis XML:

| Type | General Meaning | Things to Understand |
| --- | --- | --- |
| `UNPOOLED` | Does not use a MyBatis pool for allocated connections | Simple for examples; sessions/connections must still be closed properly |
| `POOLED` | Uses the connection pool provided by MyBatis | Must configure and monitor pool limits under actual load |
| `JNDI` | Looks up a DataSource from an external naming environment | Suitable only when the corresponding JNDI infrastructure exists |

This lesson uses `UNPOOLED` so environment selection involves fewer moving parts. That is not a conclusion that every deployed application should use the same DataSource type.

If using an external pool or framework-managed DataSource, configure MyBatis using the appropriate API or integration mechanism. You do not need to create an extra MyBatis pool inside just to have an environment.

Regardless of type, these points remain important:

- The URL must point to the desired database and schema.
- The driver must be on the runtime classpath.
- The account must have appropriate permissions for the work.
- Sessions must be closed or properly managed by the framework.
- The schema must be prepared through a separate process.

## 9. One Factory Selects One Environment

Multiple environments in XML represent multiple initialization options. They do not turn a single factory into an automatic router across all databases.

```text
mybatis-config.xml
    ├── environment dev
    └── environment test

build(..., "dev")
    -> Factory A -> Environment dev -> DataSource dev

build(..., "test")
    -> Factory B -> Environment test -> DataSource test
```

### 9.1. Do Not Swap the Environment of a Factory Serving Requests

Do not mutate the `Configuration` of an active factory to "switch to test" for a single call. Sessions, caches, transactions, and related resource references are not designed as arbitrary per-request switches.

If the application genuinely needs multiple data sources concurrently, create factories or routing mechanisms with clear responsibilities. Mappers and transactions must be bound to their corresponding data sources.

### 9.2. Two Factories Do Not Form One Shared Transaction

A transaction opened via Factory A and a transaction opened via Factory B do not automatically form an atomic unit. If commit on A succeeds and the operation on B fails, closing session B does not undo what was already committed on A.

Multi-resource transaction requirements need a dedicated design. Do not infer that capability from XML containing multiple `<environment>` blocks.

### 9.3. Factory Caches Must Use an Appropriate Key

If an application has a helper building a factory and caches the result in a single static field, the first call with `dev` can cause subsequent requests for `test` to keep receiving the `dev` factory if the cache code is written incorrectly.

Determine factories by configuration context right at startup. When managing multiple factories, cache keys/identifiers must accurately reflect the data source and any necessary configuration differences.

## 10. Verifying from Configuration Down to the Actual Database

You can verify across three layers:

### Layer 1: Was the Right Environment Selected?

```java
Environment environment = factory.getConfiguration().getEnvironment();
if (environment == null) {
    throw new IllegalStateException("No environment selected");
}

String environmentId = environment.getId();
```

Compare the ID against what the application requested. This is an in-memory configuration check and does not open a connection.

### Layer 2: Can the DataSource Provide a Connection?

```java
try (Connection connection = environment.getDataSource().getConnection()) {
    String databaseProduct = connection.getMetaData().getDatabaseProductName();
    if (databaseProduct == null || databaseProduct.isEmpty()) {
        throw new IllegalStateException("Could not read database metadata");
    }
}
```

This snippet needs `java.sql.Connection` imported and JDBC exceptions handled per application contract. The product name helps identify the DBMS type; it is not enough to distinguish two different databases both running H2 or both running PostgreSQL.

### Layer 3: Are the Schema and Data Correct?

In a test project, you can use an environment marker table, predetermined seed data, or a schema verification check following project conventions.

For example, after initializing the `test` database, a Mapper counting sample rows should return the expected count. If the `dev` database intentionally holds a different dataset, this check helps detect cases where two environments accidentally point to the same URL.

A successful connection does not prove tables exist. MyBatis does not automatically run migrations just because an environment has been selected.

## 11. Moving from Examples to a Deployment Database

If adding a `production` environment, different drivers, URLs, and credential mechanisms may be needed. An illustrative snippet placed inside `<environments>`:

```xml
<environment id="production">
    <transactionManager type="JDBC" />
    <dataSource type="UNPOOLED">
        <property name="driver" value="org.postgresql.Driver" />
        <property name="url" value="${production.jdbc.url}" />
        <property name="username" value="${production.jdbc.username}" />
        <property name="password" value="${production.jdbc.password}" />
    </dataSource>
</environment>
```

This is an example of structure and placeholders, not a complete production configuration. Supply the driver and actual values via deployment configuration sources, and choose a DataSource/pool suited to system requirements.

Adding an XML block does not automatically guarantee:

- H2 SQL is compatible with PostgreSQL.
- The schema has been created or upgraded.
- Active TypeHandlers match the column types and driver.
- Connection limits, timeouts, and query load have been tuned.
- Caching or batching behaves appropriately for the new environment.

If using a bootstrap class with an allowlist of accepted IDs like earlier, you must also update the application's selection contract when adding an environment. Updating XML while forgetting the Java check can prevent the new environment from being selected.

## 12. Environment, databaseId, and Spring Profile Are Different Concepts

| Concept | What Does It Distinguish? | Example |
| --- | --- | --- |
| Environment ID | Connection/transaction bundle selected for a factory | `dev`, `test`, `production` |
| Database or schema name | Actual data target | `mybatis_test`, schema `PUBLIC` |
| Database vendor/databaseId | SQL variant by DBMS when the corresponding mechanism is configured | PostgreSQL, Oracle |
| Spring profile | Configuration group or beans in a Spring application | `local`, `integration` |

The same environment ID can point to different databases if properties change. Two environment IDs can also accidentally point to the same database.

The `databaseIdProvider` mechanism supports selecting statement variants based on DBMS characteristics. It is not an environment-selection mechanism and does not automatically translate arbitrary SQL between database engines.

Similarly, naming an environment ID `test` does not automatically activate the Spring profile `test`, and activating a Spring profile does not automatically select `<environment id="test">` across all integration setups.

## 13. When Using MyBatis-Spring or Spring Boot

In standard configuration via MyBatis-Spring's `SqlSessionFactoryBean`, DataSource and transactions are coordinated through Spring. The integration component constructs the appropriate environment from that configuration; the `<environments>` section in MyBatis XML is not what determines the DataSource target as in the plain MyBatis examples above.

Therefore, if using Spring Boot:

- Identify which DataSource bean is used to build the SqlSessionFactory.
- Identify which profile or configuration source supplies that bean's properties.
- When there are multiple factories, identify which factory scans and owns each Mapper.
- Identify which transaction manager manages the same resource used by the Mapper.

Do not merely change `default="test"` in XML and conclude the Spring application has switched databases. Also do not spin up a parallel plain factory to try to "force" an environment without checking the integration configuration.

For Mappers managed by MyBatis-Spring, commit/rollback and session lifecycle follow the integration mechanism, usually aligned with service-layer transaction boundaries. Do not mechanically apply plain session-management patterns to framework-coordinated beans.

## 14. Diagnosing Common Errors

| Symptom | Possibilities to Examine | Investigation Direction |
| --- | --- | --- |
| Changed default but still using old environment | Java code passes an explicit ID or an old factory is reused | Check `build` overloads and factory lifecycle |
| Environment in Configuration is null | ID mismatch or missing environment selection config | Check requested ID and XML blocks |
| Selected test but seeing dev data | Two blocks share the same URL or properties were overridden | Compare effective connection values |
| Driver or URL error | Missing driver or placeholder not supplied properly | Check runtime classpath and properties set |
| Connected but table missing | Empty database, wrong schema, or uninitialized | Check actual target and migration/schema |
| XML element ordering error | Top-level component placed in wrong position | Check configuration structure |
| Spring does not switch DataSource after editing environments | Actual DataSource is managed by Spring | Check beans, profiles, and integration factory |
| Wrote via two factories but only one rolled back | Two independent transactions | Review multi-resource transaction design |
| Environment ID is right but database is still wrong | ID is only a configuration label | Inspect DataSource and actual database identifiers |

When investigating, follow this sequence: **who creates the factory, which ID is requested, which properties take effect, which DataSource is created, and which database is actually accessed**.

## 15. Self-Check

1. Given `<environments default="dev">`, which environment does `build(reader, "test")` select?
2. Do two environments with different IDs but the same JDBC URL isolate data?
3. How does the precedence of properties passed to the builder compare to a resource file?
4. Why does a successfully built factory not prove the schema is ready?
5. Should you mutate the environment of an active factory to route individual requests?
6. Is an environment ID the same as the `databaseId` used to select SQL variants?
7. In a MyBatis-Spring application, why might editing `default` in XML not change the actual DataSource?

**Suggested Answers:**

1. Selects `test`; the explicitly passed ID overrides the default selection.
2. Not automatically. The data target depends on the actual URL and connection properties.
3. Values passed via the API have higher precedence than values from resources and values declared directly inside `<properties>`.
4. Building primarily constructs configuration; connectivity, permissions, and schema initialization must be verified separately.
5. No. Design factories or routing mechanisms with clear scope, resources, and transactions.
6. No. Environment selects the connection/transaction bundle; `databaseId` supports vendor-based statement selection.
7. The integration component obtains the DataSource and transaction mechanism from Spring configuration instead of using plain MyBatis bootstrap's environments selection.

A controllable environment configuration must clearly answer three things: **which configuration bundle the factory chooses, where that bundle gets its values, and which database those values lead to**. Clarifying these three points ensures the Mappers and SQL queries above it operate in the expected data context.