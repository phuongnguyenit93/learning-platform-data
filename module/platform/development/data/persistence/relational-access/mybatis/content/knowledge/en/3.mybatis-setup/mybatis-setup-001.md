# Choosing Compatible MyBatis, JDBC Driver, and Connection Libraries

## Lesson Objectives

To use MyBatis, simply adding one dependency to a project is not enough. The application also needs a JDBC driver matching the database management system, a source of connections, and, if Spring is used, an integration layer compatible with the running platform.

This lesson belongs to the **Setup** chapter of the **MYBATIS** module. Selecting the right set of libraries establishes the foundation for actively writing SQL, binding parameters, mapping results, managing transactions, and continuing with Mappers, `SqlSession`, `resultMap`, dynamic SQL, `TypeHandler`, caching, batching, and Spring Boot.

After this lesson, you will be able to:

- Distinguish between MyBatis core, JDBC drivers, connection pools, and Spring integration libraries.
- Build a compatibility table based on the actual runtime JDK, framework, and database server version.
- Choose dependencies using two approaches: plain Java or Spring Boot.
- Identify the dependency scopes required at compile time and runtime.
- Verify connectivity layer by layer instead of guessing and swapping library versions.

## 1. Each Library Solves a Distinct Job

```mermaid
flowchart TD
    A[Java Application and Mappers] --> B[MyBatis core]
    S[MyBatis Spring Integration if used] --> B
    B --> C[DataSource / Connection pool]
    C --> D[JDBC driver]
    D --> E[Database server]
```

In the JDBC flow, MyBatis obtains a `Connection` from the data source, then prepares and executes statements. The connection pool manages allocation and reuse of connections. The driver handles communication with the database management system.

| Component | Role | Does it replace the other components? |
|---|---|---|
| MyBatis core | Mappers, dynamic SQL, parameter/result mapping, sessions, and execution mechanisms | Does not bundle drivers for every DBMS |
| JDBC driver | Implements JDBC for a specific DBMS or supported product family | Does not automatically provide MyBatis Mappers and mapping rules |
| Connection pool | Manages connections, limits connection counts, and reuses resources | Does not replace the driver's protocol |
| MyBatis–Spring | Coordinates MyBatis with Spring resource lifecycles and transactions | Is not a DBMS or a driver |
| MyBatis Spring Boot Starter | Packages integration and auto-configuration tailored to Spring Boot | Does not guarantee compatibility with every major Boot version |
| DBMS | Storage, SQL execution, constraints, and transactions | Does not determine Java library versions for the application |

In application server environments, a `DataSource` may be provided by the infrastructure rather than created by the application itself. In that case, you need to understand who manages the pool and transactions before adding another pool.

## 2. Compatibility Is a Chain of Conditions

A suitable set of dependencies must satisfy multiple conditions simultaneously:

```text
Application runtime JDK
    ↕
MyBatis + dependent libraries
    ↕
Spring / Spring Boot / integration layer if any
    ↕
Connection pool + JDBC driver
    ↕
Server version + TLS + authentication + required JDBC features
```

You cannot infer the entire chain solely from "the project compiles." A driver might be present at compile time but missing from the runtime package; or it might run on the current JDK yet fail to support the authentication configuration of the target server.

### 2.1. Compile JDK and Runtime JDK May Differ

At minimum, record:

- The JDK used to compile.
- The target Java level of the application code.
- The JDK that actually launches the application in the IDE, container, or server.
- The minimum Java level required by each library and its transitive dependencies.

For example, configuring the compiler to emit Java 17 bytecode does not make a library compiled for Java 21 run on Java 17. The compiler does not automatically recompile all dependent JARs down to a lower version.

Some common class file versions:

| Java Version | Class file major version |
|---|---|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |

If you encounter `UnsupportedClassVersionError`, check both the runtime JDK and the library named in the error. Raising only the project's compiler configuration may not resolve the root cause.

### 2.2. Driver Support for the Server

Driver and server do not necessarily share the same version numbers. Check the driver's own support documentation against:

- Server product and version.
- Supported JDKs.
- Authentication methods.
- TLS, certificate, and hostname requirements.
- Data types and JDBC features to be used.

Two DBMSs having similar SQL syntax does not mean they can share the same driver. Likewise, a service described as protocol-compatible must be verified with the exact driver and features the application uses.

### 2.3. Startup Compatibility Is Not Enough

Connecting and running `SELECT 1` only verifies a very small part. A MyBatis application may also need:

- Auto-generated keys after `INSERT`.
- Binding `null` values with the appropriate JDBC type.
- Date/time types, time zones, and decimal precision.
- Batch execution and how update counts are returned.
- Commit, rollback, isolation levels, and timeouts.
- Specialized data types requiring a `TypeHandler`.

The library stack must be verified against the features actually used, not just a connection that opens successfully.

## 3. What Information Do You Start With?

Before choosing version numbers, build an input table:

| Information | Example Note | Impact on Choice |
|---|---|---|
| Application type | Plain Java or Spring Boot | Whether a starter and integrated transaction manager are needed |
| Runtime JDK | A Java version standardized by the organization | Constrains the minimum Java level of libraries |
| Framework platform | Specific Spring/Boot version if applicable | Determines compatible MyBatis–Spring/starter lines |
| DBMS | PostgreSQL, MySQL, or another product | Selects the right driver and JDBC URL |
| Server version | Actual version of the target environment | Cross-checks the driver's support range |
| Connection infrastructure | In-app pool or server-provided DataSource | Avoids creating unnecessary connection sources |
| Security mechanisms | TLS, certificates, authentication method | Chooses driver and connection settings that meet requirements |
| Data features | Batch, generated keys, specialized types | Guides the necessary integration tests |

In a project already using Spring Boot, the platform version is usually the starting point. In a plain Java application, you can start from the runtime JDK and DBMS, then pick compatible MyBatis, driver, and pool versions.

Do not pick individual JARs independently using a "highest version number" rule and try to assemble them afterward.

## 4. Choosing MyBatis Core

Maven dependency for MyBatis core:

```xml
<dependency>
    <groupId>org.mybatis</groupId>
    <artifactId>mybatis</artifactId>
    <version>${mybatis.version}</version>
</dependency>
```

`${mybatis.version}` is a Maven property that must be declared with the chosen version. Version placeholders in this lesson are configuration templates to be filled in, not a project ready to run before selecting versions.

When selecting a MyBatis version:

1. Check the minimum Java level and compatibility changes in the release.
2. If using Spring, choose within the range supported by the integration library.
3. Review bug fixes related to Mappers, dynamic SQL, caching, batching, or your application's data types.
4. Pin a specific version so builds are reproducible.
5. Check the version actually resolved in the dependency graph.

MyBatis does not generate a full ORM model to replace SQL design. Picking the right core version does not automatically translate SQL written for one DBMS into every other DBMS.

### Do Not Manually Add Two MyBatis Versions to the Classpath

Adding a JAR to the IDE's library folder while Maven manages another version makes runtime behavior hard to reproduce. In a standard application, there should be a single effective MyBatis version clearly determined by the build system and packaging method.

If another library pulls in MyBatis transitively, inspect the dependency path before overriding or excluding it. Excluding it merely to shorten the dependency tree can remove a component that the integration needs.

## 5. Choosing the Right JDBC Driver

### 5.1. Coordinates and URL Must Belong to the Same DBMS

Some common driver coordinates and URL examples:

| DBMS | Maven Coordinates | JDBC URL Pattern | Common Driver Class |
|---|---|---|---|
| PostgreSQL | `org.postgresql:postgresql` | `jdbc:postgresql://host:5432/app` | `org.postgresql.Driver` |
| MySQL | `com.mysql:mysql-connector-j` | `jdbc:mysql://host:3306/app` | `com.mysql.cj.jdbc.Driver` |
| MariaDB | `org.mariadb.jdbc:mariadb-java-client` | `jdbc:mariadb://host:3306/app` | `org.mariadb.jdbc.Driver` |

This table identifies products and basic URL forms; it does not replace each driver version's support matrix. Actual ports and database names may differ from the examples.

For Oracle, SQL Server, or other products, select the exact artifact and driver variant matching your JDK, distribution method, and server version.

### 5.2. Automatic Driver Registration and driverClassName

Modern drivers support JDBC registration via the service provider mechanism. In many setups, having the driver on the runtime classpath with a valid JDBC URL is sufficient; calling `Class.forName(...)` manually is not always necessary.

A pool or framework can also infer the driver from the URL. Only declare `driverClassName` when the integration or driver requires it, or when you need to make the choice explicit. Specifying the class name does not compensate for a missing JAR.

If you write `org.postgresql.Driver` while the runtime package only contains MySQL Connector/J, the application still does not have a valid connection setup.

### 5.3. Driver Dependency Scope

If application code only uses `java.sql`, `javax.sql`, and URL-based configuration, the driver can usually be placed in `runtime` scope in a self-contained application:

```xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>${postgresql.version}</version>
    <scope>runtime</scope>
</dependency>
```

If source code directly imports a vendor-specific driver class, that dependency is also needed at compile time. If a container provides the driver, the scope and packaging must follow the container's deployment contract; do not mechanically apply the standalone runtime pattern.

Having the driver in tests does not guarantee the production artifact has the driver. A dependency only in `test` scope will not satisfy the runtime of a normal application.

### 5.4. JDBC URLs Should Not Become a Hiding Place for All Settings

URL options are typically driver-specific. Do not copy MySQL options to PostgreSQL or vice versa. An unsupported option may be ignored or cause an error depending on the implementation.

For TLS, understand how the driver verifies certificates and hostnames. Certificate errors should be resolved through the trust chain and connection configuration, not by disabling verification by default for every environment.

Usernames and passwords should be supplied via the environment's configuration mechanism; avoid putting passwords in source code or logging the raw URL if the URL contains credentials.

## 6. Choosing a DataSource and Connection Pool

`DataSource` is the interface that supplies connections. It does not automatically imply a pool: some implementations create new connections, some use a pool, and some are data sources managed by infrastructure.

### 6.1. MyBatis Can Work with Multiple Connection Sources

In plain MyBatis, you can configure built-in data sources such as `UNPOOLED`, `POOLED`, or use a data source provided by the environment. For specific operational needs, the application can use an external pool such as HikariCP and pass that `DataSource` to MyBatis.

The choice should be based on:

- Concurrent request volume and connection usage patterns.
- Connection limits of the database server.
- Needs for timeouts, monitoring, and detecting long-held resources.
- Who is responsible for initializing and closing the pool.
- How the transaction manager obtains connections.

A larger pool does not automatically make the system faster. If every instance increases its pool size, total connections can exceed server capacity.

### 6.2. Choosing a Pool Version by JDK and Platform

Commonly used HikariCP artifact:

```xml
<dependency>
    <groupId>com.zaxxer</groupId>
    <artifactId>HikariCP</artifactId>
    <version>${hikaricp.version}</version>
</dependency>
```

Do not assume every HikariCP line shares the same minimum Java requirement. Cross-check the release line with the project's runtime JDK. When using Spring Boot, prefer the platform-managed version if it meets your requirements.

### 6.3. Avoid Nested Pools

If you have created a `HikariDataSource`, pass that exact object to MyBatis. Do not wrap it in another pool or let two configuration parts simultaneously create two separate data sources for the same purpose.

Similarly, if Spring Boot has already created a `DataSource`, a MyBatis config file with an `<environment>` section that creates another data source can cause operations to go through unintended connections.

The consequences can include increased connection counts, different schemas, or Mappers failing to participate in the transactions managed by the application.

## 7. Two Common Ways to Assemble Dependencies

### 7.1. Approach A: Plain Java

For a plain Java application, a minimal stack using HikariCP includes MyBatis core, the pool, and a driver:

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

This is only the dependency section in the POM and does not include the full build, logging, or packaging configuration. The three version properties must be filled from a set verified for compatibility.

In this approach, the application owns creating the `DataSource`, creating the `SqlSessionFactory`, opening/closing sessions, and coordinating transactions. You do not need to add Spring just to use MyBatis core.

### 7.2. Approach B: Spring Boot

For an application already using Spring Boot, you typically choose a MyBatis starter compatible with the running Boot line:

```xml
<dependency>
    <groupId>org.mybatis.spring.boot</groupId>
    <artifactId>mybatis-spring-boot-starter</artifactId>
    <version>${mybatis-spring-boot.version}</version>
</dependency>

<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

This example assumes the project already uses a Spring Boot parent or BOM that manages the PostgreSQL driver version. Without that version management, you must declare the driver version explicitly. You cannot omit versions on every dependency just because a project has Spring Boot in its name.

The MyBatis starter version must be chosen according to the starter's support range. Do not assume the Boot BOM manages the version of every third-party starter.

The starter brings in the integration layer and required dependencies according to its version. Before directly adding MyBatis core, MyBatis–Spring, Spring JDBC, or HikariCP with a different version, inspect the effective dependency graph. Individual overrides can break the library set the starter and platform expect to coordinate.

### 7.3. Do Not Compare Artifact Names Alone

Spring compatibility also depends on APIs, minimum Java level, and changes across framework lines. A starter might download without issue yet fail to start on a different major Boot version.

Check the support matrix of MyBatis Spring Boot Starter, MyBatis–Spring, and the Spring Boot release documentation instead of assuming major version numbers must match.

Migrating many Java EE APIs to Jakarta in some platforms does not mean changing `javax.sql.DataSource` to `jakarta.sql.DataSource`. `java.sql` and `javax.sql` remain JDBC APIs belonging to Java SE.

## 8. Connection Configuration Pattern in Spring Boot

Example properties for PostgreSQL:

```properties
spring.datasource.url=${DB_URL}
spring.datasource.username=${DB_USERNAME}
spring.datasource.password=${DB_PASSWORD}
```

The environment might provide:

```text
DB_URL=jdbc:postgresql://localhost:5432/mybatis_lab
DB_USERNAME=mybatis_app
DB_PASSWORD=<value provided by environment>
```

These values only illustrate the configuration format. The database, account, and access permissions must be created appropriately in the test environment; do not treat example account names as already existing.

If Boot selects HikariCP as the pool, Hikari-specific properties must reside in the proper configuration namespace of the integration. If using another pool or an application-declared `DataSource`, the property binding mechanism may differ.

Do not put passwords into Mapper XML files. Mappers describe SQL operations and mappings, whereas connection configuration belongs to the data source and deployment environment.

## 9. Example Library Stack Verification in Plain Java

The example below uses PostgreSQL, HikariCP, and MyBatis core. It checks the JDBC connection first, then a minimal Mapper. All dependencies must be chosen compatibly and present on the classpath before running the example.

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

public class MyBatisConnectionCheck {
    public interface ProbeMapper {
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

    public static void main(String[] args) throws Exception {
        HikariConfig poolConfig = new HikariConfig();
        poolConfig.setJdbcUrl(requiredEnv("DB_URL"));
        poolConfig.setUsername(requiredEnv("DB_USERNAME"));
        poolConfig.setPassword(requiredEnv("DB_PASSWORD"));
        poolConfig.setMaximumPoolSize(2);

        try (HikariDataSource dataSource = new HikariDataSource(poolConfig)) {
            try (Connection connection = dataSource.getConnection()) {
                DatabaseMetaData metadata = connection.getMetaData();
                System.out.println("DB product: "
                    + metadata.getDatabaseProductName());
                System.out.println("DB version: "
                    + metadata.getDatabaseProductVersion());
                System.out.println("Driver: " + metadata.getDriverName());
                System.out.println("Driver version: "
                    + metadata.getDriverVersion());
            }

            Environment environment = new Environment(
                "connection-check",
                new JdbcTransactionFactory(),
                dataSource
            );
            Configuration configuration = new Configuration(environment);
            configuration.addMapper(ProbeMapper.class);

            SqlSessionFactory factory = new SqlSessionFactoryBuilder()
                .build(configuration);

            try (SqlSession session = factory.openSession()) {
                Integer result = session.getMapper(ProbeMapper.class).ping();
                if (!Objects.equals(result, 1)) {
                    throw new IllegalStateException("Unexpected verification result");
                }
                System.out.println("MyBatis Mapper: PASS");
            }
        }
    }
}
```

`SELECT 1` here fits the PostgreSQL choice in this example. When switching DBMSs, use a check query supported by that DBMS.

### How to Read the Results

1. If creating the pool or obtaining a connection fails, do not analyze `resultMap` yet; check the driver, URL, network, TLS, and credentials first.
2. If JDBC connects successfully but the Mapper fails, check MyBatis configuration, Mapper registration, statements, and library conflicts.
3. If the Mapper returns `1`, a basic query flow through the library stack is confirmed.
4. Only after that should you test real business SQL and mappings.

The example closes the connection after the JDBC check, closes the session after the query, and closes the pool at the end of the program. In a server application, the pool usually lives for the application's lifetime; do not create a new pool per request or per Mapper call.

The program only reads data and does not demonstrate committing writes. To verify transactions, run a separate write/rollback test on test data.

## 10. Check Resolved Dependencies, Not Just Declaration Files

A POM may look right while transitive dependencies, dependency management, or profiles change the effective versions.

In a Maven project, the following commands are tools for learners to inspect their configuration:

```text
mvn dependency:tree
mvn help:effective-pom
```

When reading the output, pay attention to:

- The MyBatis core version actually selected.
- The MyBatis–Spring and starter versions, if any.
- Which driver is on the runtime classpath.
- Which pool is brought in and which pool is actually instantiated.
- Dependencies replaced by conflict resolution rules.
- Version overrides in parent POMs, BOMs, or profiles.

Do not resolve every conflict with `exclusion`. First verify whether the excluded library is still required by another component. If an override is unavoidable, verify the post-override set with appropriate tests.

### Deployment Artifacts Must Also Be Checked

Running inside an IDE does not prove the JAR, WAR, or container image contains all required libraries. Inspect the packaging format and actual launch command.

Common cases include a driver present only in test scope, a dependency marked `provided` that the infrastructure does not supply, or packaging rules omitting dependent JARs.

## 11. Diagnosing Errors by Layer

| Error or Symptom | Potential Cause to Check | First Step |
|---|---|---|
| `UnsupportedClassVersionError` | Library requires a newer Java version than runtime | Compare runtime JDK and dependency baseline |
| `ClassNotFoundException` with driver name | Missing driver, wrong class name, or wrong dependency scope | Check runtime classpath and artifact coordinates |
| `No suitable driver` | Driver missing, not loaded, or does not accept the URL | Match driver against the JDBC URL prefix |
| `NoSuchMethodError` | APIs across JARs do not match versions | Inspect dependency tree and overrides |
| `AbstractMethodError` | Implementation component mismatches the API in use | Check version set and actual JAR source |
| Connection refused or connection timeout | Wrong host/port, server not ready, network, or access policy | Verify endpoint and network path |
| Authentication error | Wrong credentials or unsuitable authentication method | Check account, server, and driver support |
| TLS certificate error | Trust chain, hostname, or TLS mode mismatch | Check certificates and driver configuration |
| Timeout waiting for connection | Pool exhausted, transactions holding connections long, or slow server | Inspect active connections, hold times, and waiting queries |
| JDBC works but MyBatis reports binding error | Wrong Mapper, namespace, parameters, or statement | Check MyBatis config instead of randomly swapping drivers |

Exact messages depend on the driver and framework. Read the exception's cause chain; the outer wrapper may only say a connection could not be obtained, while the deeper cause is authentication or TLS.

A timeout error alone is not enough to conclude the pool is too small. Increasing the pool before identifying the cause can increase load on an already congested database.

## 12. Process for Selecting and Verifying the Library Stack

### Step 1: Fix Environmental Constraints

Record the runtime JDK, application type, Spring platform if any, DBMS, and server version. Determine whether the environment provides the `DataSource` or the application creates it.

### Step 2: Choose One Integration Path

- Plain Java: MyBatis core, driver, and suitable data source.
- Spring Boot: compatible starter, driver, and DataSource mechanism managed by Boot configuration.
- Infrastructure-managed: follow the infrastructure's DataSource and transaction contract.

### Step 3: Cross-Check Support Matrices

Verify JDK requirements and support ranges for MyBatis, driver, pool, and integration layer. For the driver, also verify server, TLS, and authentication support.

Confirm this information from the official documentation of the versions you intend to use. Do not rely on old tutorials as sole proof of compatibility for a different version set.

### Step 4: Pin and Resolve Dependencies

Fill in versions or use established dependency management. Check effective versions and compile/runtime scopes, including transitive dependencies.

### Step 5: Verify from Connection to Mapper

Obtain a connection, read metadata in a test environment, run a simple Mapper, then run representative business queries. Record the exact versions tested.

### Step 6: Check Critical Features

| Feature Needed | What Should Be Confirmed |
|---|---|
| Generated keys | ID is returned with the right type and assigned to the right property |
| Nullable fields | Null values are bound/read properly without being misinterpreted as wrong defaults |
| Time types | Time zone, precision, and instant semantics match the contract |
| Transactions | Multiple changes commit together or roll back together as designed |
| Batch | Update counts, per-step errors, and driver behavior fit expectations |
| Specialized types | `TypeHandler` converts accurately without data loss |
| Packaging | Actual runtime has driver, pool, and configuration |

### Step 7: Record the Verified Version Set

You can use a tracking table:

| Component | Chosen Version | Compatibility Basis | Verification Evidence |
|---|---|---|---|
| Runtime JDK | Fill version | Deployment platform | Running process check |
| Spring Boot if any | Fill version | Platform constraints | Startup and integration checks |
| MyBatis/starter | Fill version | Release line support docs | Mappers and transactions |
| JDBC driver | Fill version | JDK, server, TLS, and auth | Metadata and JDBC operations |
| Connection pool | Fill version | JDK and management platform | Connection acquisition/release |
| Database server | Fill version | Target environment | Queries and business tests |

This table gives a baseline comparison for the next upgrade. It also separates "chosen" from "tested in the application's environment."

## 13. Choices That Commonly Cause Errors

**Adding multiple drivers to try your luck.** If the application uses one DBMS, pick the corresponding driver. If it genuinely uses multiple data sources, configure distinct URLs and DataSources for each.

**Swapping MyBatis core alone in a starter project.** A newer core version can alter the dependency set tested by the integration. Check support ranges and run tests before keeping an override.

**Reusing a pool built for a different JDK.** Identical artifact names do not prove all versions run on the same JDK.

**Assuming JDBC makes SQL DBMS-independent.** JDBC standardizes the Java interface; SQL dialects, generated keys, and data types still differ.

**Creating sessions manually outside Spring's management.** This can route operations through different resources or transactions than the rest of the application. Establish a clear owner for sessions and transactions.

**Treating a missing logging binding warning as a driver error.** Logging configuration is a separate part of the runtime. Read the specific connection or classpath failure instead of lumping all startup messages into one issue.

**Upgrading all libraries at once and testing with a single query.** When multiple components must be upgraded, record before/after version sets and test change-sensitive features, especially transactions and data types.

## 14. Self-Check

1. Why is `org.mybatis:mybatis` alone not enough to connect to PostgreSQL?
2. Can an application running on Java 17 use a library compiled specifically for Java 21 just by setting compiler release to 17?
3. Is a driver placed in `test` scope sufficient for a normal production artifact?
4. Why should you not manually add a different HikariCP version to every Spring Boot project?
5. If JDBC connects successfully but the Mapper reports a missing statement, which layer should you inspect first?
6. Does running `SELECT 1` successfully prove generated keys and rollback work correctly?
7. Why does `javax.sql.DataSource` remain a valid name in applications using Jakarta-based platforms?

### Answer Key

1. MyBatis needs a connection source and a driver that understands the PostgreSQL protocol. Core does not bundle every driver.
2. No. Dependency bytecode level is not downgraded by the application code's compiler configuration.
3. No. The driver must be available at runtime or supplied by the infrastructure per the deployment contract.
4. The platform may already manage a compatible dependency set; overrides require justification and test evidence.
5. Check Mapper registration, namespace, statement ID, and MyBatis configuration resources first.
6. Not yet. Separate integration tests are needed for writes, key retrieval, and transaction boundaries.
7. Because `javax.sql` is a JDBC API belonging to Java SE; not every package prefixed with `javax` moved to `jakarta`.

A well-grounded library stack must align with the runtime JDK, framework, driver, connection source, and target server. Once that stack is pinned and representative operations are verified, learning Mappers, dynamic SQL, mapping, and query optimization rests on a stable foundation.