# Comparing Spring Session Versions with Boot, Security, Data Redis, and JDBC Drivers

## Lesson Objectives

Spring Session is part of the Spring ecosystem. When using Spring Session in a Spring Boot application, components such as Spring Framework, Spring Security, Spring Data Redis, Redis client libraries, and JDBC drivers must be compatible with one another. A dependency can compile on its own and still fail at runtime if it pulls in a different API, namespace, or underlying library version than the rest of the application.

The safest approach for a Spring Boot application is to let the Spring Boot BOM manage the versions that Boot has tested together. When not using Boot, you need to actively coordinate the BOMs for Spring Session, Spring Framework, Spring Security, and Spring Data. Redis or JDBC drivers introduce additional constraints with the Redis server, database management system, Java runtime, and connection protocol.

After this lesson, you will be able to:

- Read version trains and understand why version numbers across Spring projects do not necessarily match.
- Compare Spring Boot, Spring Framework, Spring Security, Spring Session, and Spring Data Redis versions.
- Choose the right Redis or JDBC module for Spring Session.
- Distinguish between Spring Session modules, Boot starters, Spring Data modules, and connection drivers.
- Understand the role of the Spring Boot BOM, Spring Session BOM, and Spring Data BOM.
- Inspect the actual resolved versions in a Maven or Gradle dependency graph.
- Choose a JDBC driver based on the database server, JDK, and JDBC requirements.
- Identify conflicts caused by forced versions, transitive dependencies, or mixing javax/jakarta.
- Plan an upgrade that tests repositories, schemas, serialization, SecurityContext, and multiple instances.
- Verify configuration after an upgrade using integration tests and runtime checks.

## 1. Why Compare the Entire Dependency Group?

Spring Session does not operate independently. It replaces or provides an implementation for the application's session API, and then uses a repository to persist session state.

With Servlet and Redis, the main layers typically include:

- Spring Boot: auto-configuration, dependency management, and application configuration.
- Spring Framework: Servlet integration, Web MVC, transactions, and core APIs.
- Spring Security: saving and restoring the SecurityContext, authentication, logout, and session fixation protection.
- Spring Session: SessionRepository, filters, session events, and specific repository modules.
- Spring Data Redis: Redis operations, serialization, connection abstraction, and repository support.
- Redis client: Lettuce or Jedis for opening connections to the Redis server.
- Spring Session JDBC: JDBC repository for HttpSession.
- JDBC driver: PostgreSQL, MySQL, SQL Server, Oracle, or another database vendor.
- Connection pool and Spring JDBC: managing DataSource, connections, and SQL operations.

High-level dependency diagram:

~~~mermaid
flowchart TD
    B[Spring Boot BOM] --> F[Spring Framework]
    B --> S[Spring Security]
    B --> SS[Spring Session]
    B --> SD[Spring Data]
    B --> D[Database / Redis drivers]
    SS --> SR[Redis or JDBC repository]
    SR --> SD
    SD --> RC[Lettuce or Jedis]
    SR --> J[Spring JDBC / JdbcTemplate]
    J --> P[HikariCP / DataSource]
    P --> JD[PostgreSQL / MySQL / SQL Server driver]
    S --> SC[SecurityContext in session]
    SS --> SC
~~~

When one module is upgraded, dependent modules may need to be upgraded along with it. For example, a new Spring Session version may require a new Spring Framework API; a new Spring Data Redis version may require a new Spring Framework generation; a new Spring Security version may change configuration APIs or SecurityContext persistence behavior.

Therefore, do not only ask "Does Spring Session run on the current Java version?". You must inspect the entire dependency graph and the actual storage components.

## 2. Distinguishing Versions Across Spring Projects

Projects in the Spring ecosystem are released independently. Version numbers on the same compatibility row do not necessarily match.

For example:

- Spring Boot 3.5.x manages Spring Framework 6.2.x.
- Spring Security 6.5.x can be paired with Spring Session 3.5.x.
- Spring Data Redis 3.5.x belongs to the corresponding Spring Data generation.
- Spring Session 3.5.x may have a different patch version than Spring Boot 3.5.x.

Do not assume that Spring Boot 3.5.16 must go with Spring Session 3.5.16 or Spring Data Redis 3.5.16. The Boot BOM determines the specific versions managed by that release.

### Major Generations to Recognize

| Application Generation | Spring Framework | Spring Security | Spring Session | Notes |
|---|---|---|---|---|
| Boot 2.x | 5.x | 5.x | 2.x | Legacy ecosystem, many javax APIs |
| Boot 3.x | 6.x | 6.x | 3.x | Java 17 baseline; migrated to Jakarta |
| Boot 4.x | 7.x | 7.x | 4.x | Newer Framework and Security generation |

This table shows major generations, not a compatibility matrix replacing the BOM. Patch and minor versions must be taken from the specific Spring Boot release or the chosen BOMs.

### Important Baseline Milestones

Spring Session 3.0 requires Java 17 and Spring Framework 6.0 as its baseline. This is a major change compared to the Spring Session 2.x generation. Spring Boot 3 also moved to the Jakarta EE namespace, so applications upgrading from Boot 2 must audit Servlet imports, filters, listeners, and third-party libraries.

Spring Boot 4.x belongs to the Spring Framework 7 and Spring Security 7 generation. Do not mix Spring Session 4.x into a Boot 3 application just because both can be downloaded from Maven Central. You must verify the dependency baseline and corresponding APIs.

## 3. Reading a Version Matrix Managed by Spring Boot

The following table provides examples of stable versions listed in Spring Boot's managed dependency documentation at the time of writing on 26/11/2026. These numbers show what the Boot BOM manages in each release; they are not rules for manually mixing versions.

| Spring Boot | Spring Framework | Spring Security | Spring Data Redis | Spring Session |
|---|---:|---:|---:|---:|
| 3.4.13 | 6.2.15 | 6.4.13 | 3.4.13 | 3.4.7 |
| 3.5.16 | 6.2.19 | 6.5.11 | 3.5.13 | 3.5.7 |
| 4.0.10 | 7.0.11 | 7.0.9 | 4.0.9 | 4.0.6 |
| 4.1.3 | 7.0.11 | 7.1.3 | 4.1.3 | 4.1.2 |
| 4.2.0 | 7.1.0 | 7.2.0 | 4.2.0 | 4.2.0 |

How to read it:

- The Boot 3.5.16 row shows that this Boot release manages Spring Framework 6.2.19, Spring Security 6.5.11, Spring Data Redis 3.5.13, and Spring Session 3.5.7.
- The Boot 4.0.10 row uses Spring Session 4.0.6 together with Spring Framework 7.0.11 and Security 7.0.9.
- It is normal for Spring Data Redis and Spring Session to have different patch versions.
- When upgrading a Boot patch or minor version, re-read the new BOM instead of keeping numbers from the old release.

A common mistake is upgrading only `spring-session-core` while leaving `spring-session-data-redis` or `spring-session-jdbc` on another version. Spring Session modules from the same release train should be managed together. The Boot BOM or Spring Session BOM helps prevent this.

## 4. The Spring Boot BOM as the Starting Point for Dependency Management

Spring Boot provides dependency management through:

- Parent POM `spring-boot-starter-parent`.
- BOM `spring-boot-dependencies` when the project does not use the Boot parent.
- The Gradle plugin and dependency management or the corresponding Gradle platform.

The BOM records the versions selected for a Boot release. When a dependency is managed by the BOM, you normally do not declare an individual version on each dependency.

### Maven Using the Spring Boot Parent

Example of a Servlet application using Spring Session Redis:

~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.16</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-data-redis</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>
</dependencies>
~~~

This example uses Spring Boot 3.5.16. The versions of Spring Session, Spring Security, Spring Data Redis, Lettuce, and Spring Framework are managed by Boot's dependency management. There is no need to specify a version for each managed artifact.

With Spring Boot 4.x, Boot provides dedicated session starters. For example, Redis:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-session-data-redis</artifactId>
</dependency>
~~~

With JDBC:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-session-jdbc</artifactId>
</dependency>
~~~

Starter names differ across Boot generations. Do not copy a Boot 4 starter name into a Boot 3 project if that artifact does not exist in the corresponding release.

### Maven Without the Boot Parent

If the project requires its own parent POM, you can import the Boot BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.5.16</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Then declare dependencies without specifying a version if the Boot BOM already manages that artifact.

### Gradle

With Gradle, a Spring Boot project typically uses the Boot plugin and its corresponding dependency management mechanism. You can declare dependencies without specifying versions:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.session:spring-session-data-redis")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
}
~~~

If the project uses a Gradle platform directly, import the BOM that matches the project's dependency management approach. Avoid applying multiple conflicting platforms or constraints simultaneously without understanding precedence.

## 5. Spring Session Modules and Boot Starters Are Not the Same Concept

Spring Session provides modules by repository:

| Module | Role |
|---|---|
| spring-session-core | Core session APIs and components |
| spring-session-data-redis | Redis-backed session repository |
| spring-session-jdbc | JDBC-backed session repository |
| spring-session-data-mongodb | MongoDB-backed session repository |
| spring-session-hazelcast | Hazelcast-backed session repository |

A Spring Boot starter is an integration package at the Boot layer. It brings the required dependencies onto the classpath and enables auto-configuration.

For example:

- Boot 3.x typically uses the `spring-session-data-redis` or `spring-session-jdbc` module.
- Boot 4.x provides the `spring-boot-starter-session-data-redis` and `spring-boot-starter-session-jdbc` starters.
- The Spring Data Redis starter provides Redis connection infrastructure such as `RedisConnectionFactory` and the client.
- The Spring JDBC starter provides `DataSource`, connection pooling, and JDBC infrastructure.

Do not add multiple session repository modules at the same time unless you intend to explicitly select the store. If both Redis and JDBC are on the classpath, check how Boot selects the repository and configure `StoreType` according to your version. Do not let the application pick a store based on default ordering unknown to the deployment team.

## 6. Aligning Spring Security with Spring Session

Spring Session can store the `SecurityContext` in the session. Spring Security handles authentication, authorization, session fixation protection, and logout; Spring Session provides the session repository that Security uses.

Points to verify:

- Spring Security and Spring Session belong to generations compatible with the Spring Framework version in use.
- Do not mix Spring Security 7.x with Spring Framework 6.x simply by forcing versions.
- Check configuration APIs such as `SecurityFilterChain`, `SessionManagementConfigurer`, and logout when upgrading major versions.
- Check `SecurityContext` serialization/deserialization when using Redis or JDBC.
- Check session fixation protection and Session ID rotation.
- Check concurrent session control, principal indexing, and session events if the application uses them.
- Verify that logout invalidates the session in the repository and revokes state across other instances.

### Example Security Dependency

In a Boot application, use the corresponding starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
~~~

Do not separately declare `spring-security-core`, `spring-security-web`, and `spring-security-config` with different versions if Boot already manages them. If you need to upgrade Security independently from Boot, consult the official compatibility matrix and test the full stack; that is an intentional change, not a quick fix for an API error.

### Verifying SecurityContext After an Upgrade

A minimal test suite:

1. Log in and verify that the session cookie is issued.
2. Send a subsequent request with that cookie.
3. Verify that the principal and authorities are restored.
4. Rotate the Session ID after authentication according to policy.
5. Verify that the old ID is no longer accepted.
6. Log out and verify that the session is invalidated.
7. Send the old cookie to another instance and verify it is no longer authenticated.
8. If using concurrent session control, test maximum sessions and the registry.
9. If using remember-me or OAuth2 login, test the corresponding flows.

Do not conclude compatibility just because the application starts up successfully. Failures can occur during `SecurityContext` serialization, principal restoration, or logout.

## 7. Aligning Spring Data Redis and the Redis Client

Spring Session Redis is built on Spring Data Redis. Spring Data Redis provides Redis operation APIs and connection management; the actual client is usually Lettuce or Jedis.

Dependency chain:

~~~text
Spring Session Data Redis
        |
Spring Data Redis
        |
RedisConnectionFactory
        |
Lettuce or Jedis
        |
Redis Server
~~~

Components to verify:

- Spring Session Data Redis is on the same release train as Spring Session core.
- Spring Data Redis belongs to a generation compatible with Spring Framework.
- The Redis client is supported by Spring Data Redis.
- The client version is managed by the Boot BOM or verified against the Spring Data Redis documentation.
- The Redis server supports the commands, expiration, notifications, and features used by the repository.
- TLS, authentication, cluster mode, and connection pooling are compatible with the production environment.

### Lettuce and Jedis

Lettuce and Jedis are Redis clients, not Spring Session repositories. If the application uses Lettuce, the dependency graph must include a Lettuce version compatible with Spring Data Redis and the Java runtime. If switching to Jedis, verify that the Spring Data Redis version supports that client and configure the corresponding connection factory.

Do not add Lettuce or Jedis with an arbitrary version just to fix a connection error. First check which version the Boot BOM manages.

### The Redis Server Has Its Own Matrix

Spring Data Redis and the Redis server are two separate sides. You must verify:

- Supported Redis server versions.
- Commands used by the Spring Session repository.
- Any limitations or differences in Redis Cluster compared to standalone.
- Whether the ACL user has sufficient permissions on the required key prefixes and channels.
- Whether keyspace notifications are enabled if the application needs session events.
- Whether Redis persistence, replication, and failover meet session durability requirements.

A newer Redis driver does not automatically make an older Redis server support new commands. Conversely, a newer Redis server does not guarantee that an older client understands every new behavior.

## 8. JDBC Drivers Are a Separate Compatibility Axis

Spring Session JDBC uses Spring JDBC/`JdbcOperations` and a `DataSource`. The JDBC driver is provided by the database vendor. The driver must be compatible with the database server, Java runtime, JDBC API, TLS, and the features used by the application.

There is no rule that Spring Session 3.5 must use PostgreSQL driver 3.5 or MySQL driver 3.5. Driver versions follow the database management system and vendor, not Spring Session's version number.

### Layers to Compare

| Component | What to Verify |
|---|---|
| Spring Session JDBC | Repository API, SQL queries, and schema |
| Spring Framework / Spring JDBC | JdbcOperations, transactions, and DataSource integration |
| Spring Boot JDBC | Auto-configuration and dependency management |
| Connection pool | Java baseline, driver integration, timeouts, and validation |
| JDBC driver | JDK, JDBC specification, database server version, and TLS |
| Database server | SQL dialect, BLOB/BINARY types, indexes, transactions, and isolation |
| Spring Session schema | Table names, columns, indexes, foreign keys, and vendor-specific scripts |

### Examples of Drivers Managed by the Boot BOM

Boot's managed dependency tables may include drivers such as:

- PostgreSQL JDBC driver: artifact `org.postgresql:postgresql`.
- MySQL Connector/J: artifact `com.mysql:mysql-connector-j`.
- Microsoft SQL Server JDBC: artifact `com.microsoft.sqlserver:mssql-jdbc`.
- Oracle JDBC: artifact `com.oracle.database.jdbc:ojdbc11` or an artifact matching the JDK.
- H2: commonly used for testing or development environments.

For example, in the Boot 3.5.16 BOM, the PostgreSQL driver is managed at version 42.7.11 and MySQL Connector/J at 9.7.0. In the Boot 4.2.0 BOM, the corresponding entries are managed at 42.7.14 and 26.10.0. These are the versions managed by those specific BOMs at the time of lookup, not a recommendation to upgrade drivers independently for every database server.

Before choosing a driver, check the vendor's support matrix for:

- The Java version in use.
- The database server version.
- The JDBC API level.
- TLS protocols and certificates.
- Authentication plugins.
- Failover, connection timeout, and pooling behavior.

Do not use a driver just because it compiles. A server-incompatible driver may only fail when opening connections, running specific queries, or handling transactions.

## 9. Choosing the Right JDBC Module and Driver

With Servlet and JDBC, the dependency structure typically looks like:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

This example uses PostgreSQL and assumes the Boot BOM manages Spring Session, Spring JDBC, the connection pool, and the PostgreSQL driver. With Boot 4.x, you can use the corresponding session JDBC starter instead of declaring the module directly.

Do not add an R2DBC driver to a JDBC configuration just because the project uses WebFlux in another part. JDBC drivers and R2DBC drivers implement two different connection APIs.

### The Schema Must Match the Database Vendor

Spring Session JDBC provides SQL schema scripts per database vendor. Do not use a PostgreSQL script for MySQL or SQL Server just because the columns look similar.

Verify:

- The schema script comes from the exact Spring Session version in use.
- Suitable BLOB/BINARY data types or attribute storage types.
- Indexes on `SESSION_ID`, `EXPIRY_TIME`, and `PRINCIPAL_NAME` according to the corresponding schema.
- Configured table names and schema/database.
- Runtime permissions allowing `SELECT`/`INSERT`/`UPDATE`/`DELETE`.
- Migration tools do not accidentally re-run initialization scripts on existing data.

When upgrading Spring Session or changing database vendors, compare the current schema against the new script. Do not assume a new driver updates the schema automatically.

## 10. Using the Spring Session BOM When Not Using Spring Boot

A plain Spring Framework application can still use Spring Session, but it must explicitly manage the versions of multiple modules.

Spring Session provides a Maven BOM to manage modules from the same release. Spring Data provides the Spring Data BOM to coordinate modules such as Spring Data Redis. Spring Security has its own BOM; Spring Framework also has its own dependency management.

Principles:

1. Choose an appropriate Spring Framework generation.
2. Choose a Spring Session generation compatible with that Framework.
3. Choose an appropriate Spring Security generation if storing `SecurityContext`.
4. Choose a Spring Data release train compatible with Framework and the required Spring Data Redis version.
5. Choose a Redis client or JDBC driver matching the actual system.
6. Read the release notes and migration guides for each major version.
7. Run integration tests with the final dependency graph.

Do not import a BOM just because it has the highest version number. The BOM must belong to the same generation as the modules in the application.

### Why Not Mix BOMs Arbitrarily?

A project might import the Spring Framework BOM, Spring Security BOM, Spring Session BOM, and Spring Data BOM. If those BOMs belong to incompatible generations, Maven may still resolve the dependencies while failing at runtime with `NoSuchMethodError`, `ClassNotFoundException`, or auto-configuration errors.

Choose BOM versions confirmed compatible in the project documentation. If you must override a dependency, document the reason, inspect the dependency tree, and add corresponding tests.

## 11. Avoid Manual Version Overrides

A dependency may declare an explicit version even when the Boot BOM already manages it. In that case, the version declared on the dependency or in the project's `dependencyManagement` can override the value Boot selected.

Risky example:

~~~xml
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-data-redis</artifactId>
    <version>4.2.0</version>
</dependency>
~~~

If the project is still on Boot 3.5.x, forcing Spring Session 4.2.0 can pull in APIs requiring Spring Framework 7 while the application is running Framework 6.2. Successful dependency resolution does not prove stack compatibility.

Similarly, forcing `spring-data-redis` 4.x in a Framework 6.x application can cause binary compatibility errors.

Only override when:

- Official guidance exists for that version pair.
- There is a specific security fix or bug fix requirement.
- Related dependencies have been verified.
- Integration tests prove the repository works.
- There is a plan to revert to the BOM if issues arise.

Do not use force resolution or blanket exclusions to hide conflicts that are not yet understood.

## 12. Major Changes When Upgrading from Boot 2 to Boot 3

Upgrading from Spring Boot 2.x to 3.x is a platform change, not just an upgrade from Spring Session 2.x to 3.x.

Areas to audit:

- Java 17 or higher.
- Spring Framework 6.
- Spring Security 6.
- Spring Session 3.
- Jakarta EE namespace replacing many `javax` APIs.
- Servlet imports, listeners, filters, and container compatibility.
- Third-party libraries still using `javax.servlet`.
- Serialization of session attributes.
- `SecurityContext` serialization and principal classes.
- JDBC schema and database driver.
- Redis client, serializer, and key namespace.
- Configuration properties that changed or were removed.

Example Servlet imports:

~~~java
import jakarta.servlet.http.HttpSession;
import jakarta.servlet.http.HttpServletRequest;
~~~

Applications that still import `javax.servlet` in code or integrated libraries may be incompatible with Boot 3's Jakarta container.

Do not resolve this by mixing both `javax.servlet-api` and `jakarta.servlet-api` onto a single application classpath and hoping the container picks the right one. Upgrade all components to the same platform.

## 13. Changes When Upgrading from Boot 3 to Boot 4

Boot 4 belongs to the Spring Framework 7, Spring Security 7, and Spring Session 4 generation. Beyond version changes, the way Boot organizes starters and modules can also change.

Items to verify:

- Java baseline and build tool per Boot 4 system requirements.
- Spring Framework 7 and deprecated/removed APIs.
- Spring Security 7 migration guide.
- Spring Session 4 migration notes.
- Boot 4 starter names and auto-configuration.
- Spring Data Redis 4.x and the corresponding Redis client.
- JDBC driver supporting the Java version and database server.
- Test framework, Testcontainers, and build plugins.
- Security, session cookie, and session timeout configuration.
- Native image or AOT if used by the application.

For example, Boot 4 provides session starters named `spring-boot-starter-session-data-redis` and `spring-boot-starter-session-jdbc`. Boot 3 applications typically declare the Spring Session module directly. Use dependency coordinates matching the Boot release you are running.

Do not take configuration from a Boot 4 document and apply it directly to a Boot 3 project without checking artifacts and property metadata.

## 14. Inspecting the Dependency Graph with Maven

The dependency graph is the actual evidence of resolved versions, rather than just looking at `pom.xml`.

### View the Dependency Tree

~~~bash
mvn dependency:tree
~~~

Filter important groups:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.session,org.springframework.security,org.springframework.data,org.springframework,io.lettuce,redis.clients,org.postgresql,com.mysql
~~~

Look for:

- Whether multiple versions of `spring-session-core` exist.
- Whether `spring-session-data-redis` and `spring-session-core` are from the same release.
- Whether Spring Data Redis belongs to the right generation.
- Whether multiple minor generations of Spring Framework are pulled in simultaneously.
- Whether Spring Security matches the version train managed by the Boot BOM.
- Whether Lettuce/Jedis versions have been overridden.
- Whether the JDBC driver matches the vendor and appears in only one version.

### View the Effective POM

~~~bash
mvn help:effective-pom
~~~

The effective POM shows the final `dependencyManagement` after applying parent, BOMs, and overrides. This is the place to inspect when a version differs from the expected value.

### Finding Transitive Dependencies

If a third-party library pulls in an older Spring Session or Spring Data version, the dependency tree shows the path. Exclude a dependency only after understanding which APIs that library needs and whether a suitable replacement exists.

Do not exclude `spring-session-core` or `spring-data-redis` just to shrink the dependency list; repository modules may depend on them directly.

## 15. Inspecting the Dependency Graph with Gradle

With Gradle, run:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Inspect a specific dependency:

~~~bash
./gradlew dependencyInsight --dependency spring-session-core --configuration runtimeClasspath
~~~

You can inspect individually:

- `spring-session-data-redis`
- `spring-session-jdbc`
- `spring-security-core`
- `spring-data-redis`
- `spring-framework`
- `lettuce-core` or `jedis`
- PostgreSQL/MySQL JDBC driver

Gradle chooses versions based on constraints, platforms, resolution strategies, and dependency metadata. If the result does not match the Boot BOM, inspect the imported platforms and constraints added by other plugins.

Do not use `resolutionStrategy.force` across the entire `org.springframework` group without understanding why versions differ. Forcing can make the dependency graph look uniform while leaving runtime APIs incompatible.

## 16. Verifying Drivers and Databases After an Upgrade

For JDBC, the dependency tree only shows which driver was resolved; it does not prove the driver is compatible with the database server.

A verification workflow:

1. Record the production Java runtime.
2. Record the database vendor and server version.
3. Read the vendor's driver compatibility matrix.
4. Check the driver version managed by the Boot BOM.
5. Verify TLS and authentication plugins.
6. Connect using the exact driver in a test environment.
7. Run schema migrations.
8. Create, read, update, expire, and delete sessions.
9. Run multiple requests and multiple instances.
10. Verify connection pooling, timeouts, and failover.

### Distinguishing Driver Errors from Schema Errors

| Symptom | Likely Cause to Check |
|---|---|
| No suitable driver | Missing driver or wrong JDBC URL |
| UnsupportedClassVersionError | Driver/library requires newer Java than runtime |
| Connection refused | Endpoint, port, or network |
| Authentication plugin error | Driver does not support the server's authentication mechanism |
| SQL syntax error | Schema script/query does not match database vendor/version |
| Table not found | Migration has not run or wrong schema/search path |
| Column/type error | Old schema incompatible with new repository |
| TLS handshake failure | Driver, truststore, certificate, or TLS policy |
| Connection pool timeout | Pool size, connection leak, or overloaded database |

Do not change the Spring Session version to fix a JDBC driver error if the root cause is the driver or database configuration.

## 17. Verifying the Redis Client and Redis Server After an Upgrade

For Redis, distinguish between:

- Spring Session Redis repository.
- Spring Data Redis.
- Lettuce or Jedis.
- Redis server or Redis-compatible service.

Verification workflow:

1. Identify the resolved Redis client.
2. Check whether the client version is in the Boot BOM.
3. Verify the Redis server version and standalone/cluster mode.
4. Verify TLS and authentication.
5. Verify ACL commands/keys/channels.
6. Verify the session namespace.
7. Verify serializer compatibility with existing data.
8. Create, read, update, and delete sessions.
9. Verify TTL and expiration.
10. Verify session events if used by the application.
11. Verify failover and multiple instances.

### Verifying the Serializer Is Mandatory

A dependency graph can be completely correct yet old sessions still fail to deserialize after an upgrade.

Audit:

- Whether JDK serialization has changed class names or `serialVersionUID`.
- Whether the Jackson serializer changed type metadata.
- Whether `SecurityContext` or `Authentication` classes changed packages or APIs.
- Whether session attributes contain objects provided by third-party libraries.
- Whether old and new instances can read each other's data during a rolling deployment.

Do not wipe all production sessions to resolve a serialization error before assessing the impact of widespread logouts. If migration or invalidation is needed, plan it according to user impact.

## 18. Verifying Auto-Configuration and Repository Setup

Spring Boot can auto-configure Spring Session when a repository module is on the classpath. When multiple implementations are present, store selection can depend on configuration and the precedence order of the Boot release.

Verify:

- Whether Servlet or WebFlux is used.
- Whether the selected store is Redis or JDBC.
- Whether `@EnableRedisHttpSession` or `@EnableJdbcHttpSession` is explicitly declared.
- Whether a custom `SessionRepository` or `SessionRepositoryFilter` bean exists.
- Whether multiple session configurations are enabled at once.
- Cookie resolver, namespace, timeout, and flush mode settings.
- Whether multiple `DataSource` or `RedisConnectionFactory` beans exist.

If you use annotations for manual configuration, Boot auto-configuration may back off. Do not simultaneously rely on auto-configuration and register another repository without inspecting the actual beans.

### Runtime Verification

You can enable the condition evaluation report or Actuator `conditions` in an appropriate environment to see which auto-configurations matched. Do not expose internal diagnostic endpoints to the Internet.

Inspect the actual beans and startup logs to confirm that the repository, filter, and connection factory match the intended store.

## 19. Safe Upgrades When Multiple Instances Share a Session Store

During a rolling deployment, old and new nodes may access the same Redis or JDBC tables concurrently. Both application versions must understand the same data structure during the transition period.

Risks:

- A new node writes a session attribute that an old node cannot deserialize.
- The serializer changes between the two versions.
- A newer Spring Session changes how keys or expiration metadata are updated.
- The JDBC schema is altered while old nodes are still running.
- Spring Security changes `SecurityContext` serialization.
- One node uses a different namespace or cookie name than the remaining nodes.

### Expand-Contract Process

1. Read the migration guides for Boot, Security, Session, and Data.
2. Identify schema, serializer, and storage layout changes.
3. If a new schema is required, add backward-compatible structures first.
4. Deploy code capable of reading both old and new data during the transition period.
5. Run a canary on a subset of instances.
6. Verify login, subsequent requests, logout, and session expiration.
7. Upgrade the remaining instances.
8. Remove old structures only after no nodes are running the old version.
9. Have a rollback plan if new sessions cannot be read by the old application.

Do not run destructive schema migrations while old instances are still running. With Redis, do not abruptly change namespaces or serializers without a data migration strategy or forcing users to re-authenticate.

### Testing Sessions Between Two Versions

A useful test:

1. Version A creates a session and stores representative attributes.
2. Version B loads that session.
3. Version B updates attributes.
4. Version A reloads the session if rolling deployment requires it.
5. Verify that data is read according to the compatibility policy.
6. Repeat with `SecurityContext` and logout.

If data compatibility between the two versions cannot be maintained, choose a controlled rollout strategy such as draining all old nodes or accepting session invalidation with user notice.

## 20. Layered Upgrade Plan

Do not upgrade every dependency at once without knowing which change caused a failure.

A plan can be divided into:

| Phase | Actions | Required Evidence |
|---|---|---|
| 1. Baseline | Record Java, Boot, Framework, Security, Session, Data Redis, client, and JDBC driver | Current dependency tree |
| 2. Compatibility | Read BOMs, system requirements, and migration guides | Target version list |
| 3. Build | Update Boot/BOM and modules of the matching generation | Successful build resolution |
| 4. Storage | Verify Redis/JDBC, serializer, schema, and driver | Repository integration tests |
| 5. Security | Verify SecurityContext, login, fixation, logout, and concurrent sessions | Security integration tests |
| 6. Cluster | Verify multiple instances and shared data | Multi-node tests |
| 7. Canary | Deploy a portion of workload and observe | Metrics, logs, and session success rate |
| 8. Rollout | Upgrade all nodes and clean up old configuration | Health and smoke tests |
| 9. Closeout | Remove workarounds, version overrides, and temporary migrations | Clean dependency graph |

If upgrading a Boot major version, read the Boot migration guide first. If upgrading Spring Security or Spring Session independently, read that project's migration guide and verify compatibility with the Boot BOM.

## 21. Common Mistakes When Comparing Versions

**Assuming every Spring module must share the same version number.**  
No. Spring Framework, Spring Security, Spring Data, and Spring Session release on separate release trains. Use the BOM to get compatible versions.

**Upgrading only `spring-session-core`.**  
The Redis/JDBC module may remain on an old version. Keep Spring Session modules on the same release train.

**Using Spring Session 4.x with Boot 3.x without checking the baseline.**  
Boot 3 uses the Spring Framework 6 generation; Spring Session 4 belongs to the Framework 7 generation. Choose a managed, supported version pair.

**Forcing a newer Spring Data Redis to get new features.**  
This can pull in requirements for a newer Spring Framework. Check the Spring Data release train and the Boot BOM.

**Assuming Spring Security is a dependency of every Spring Session application.**  
Spring Session can be used without Spring Security. If storing `SecurityContext`, align Security and run integration tests.

**Treating the JDBC driver as a Spring module.**  
The driver is a vendor library. It must be compatible with the database server, JDK, JDBC API, and TLS.

**Using an R2DBC driver for Spring Session JDBC.**  
The JDBC repository uses a JDBC `DataSource` and JDBC driver. R2DBC drivers are a different API.

**Running only compile/unit tests after an upgrade.**  
They do not catch Redis serialization issues, JDBC schema mismatches, `SecurityContext` errors, or cross-instance session issues. Integration tests against real repositories are required.

**Failing to inspect transitive dependencies.**  
Another starter may pull in a different Spring Data or Spring Security version than intended by the BOM. Use the dependency tree.

**Changing the schema while old nodes are still running.**  
Old nodes may fail to read the new schema. Use backward-compatible migrations and phased rollouts.

**Using snapshot or milestone documentation as production versions.**  
Choose stable releases unless there is a clear experimental reason and controlled process.

## 22. Pre-Merge Comparison Checklist

### Spring Platform

- Boot version and Java version are supported.
- Spring Framework belongs to a compatible generation.
- Spring Security belongs to the appropriate release train.
- Spring Session core and repository modules are on the same release train.
- Spring Data Redis is compatible with Framework and Boot.
- No unexplained version overrides exist.

### Redis

- Session module/starter matches the Boot generation.
- Lettuce/Jedis is managed and supported.
- Redis server version and topology have been verified.
- Namespace and serializer are compatible with existing data.
- ACL, TLS, timeouts, and expiration have been tested.
- Multiple instances successfully read/write the same session.

### JDBC

- Spring Session JDBC is on the right release train.
- Spring JDBC and `DataSource` are properly configured.
- Driver matches the vendor, server, JDK, and JDBC level.
- Schema script matches the database vendor.
- Migration has been reviewed and has a rollback plan.
- Connection pool, transactions, and cleanup have been tested.

### Security and Runtime

- `SecurityContext` is saved and restored.
- Session fixation protection works.
- Logout invalidates the session.
- Session timeout and expiration are accurate.
- Cookie/session ID does not change unexpectedly.
- No remaining serialization errors.
- Two-instance and rolling deployment tests pass.
- Dependency graph has no conflicting Spring generations.

## 23. Self-Check

1. Why does the Spring Session version not necessarily equal the Spring Boot version?
2. What does the Spring Boot BOM manage?
3. How do the roles of the Spring Session BOM and Spring Data BOM differ?
4. Which Spring Framework generations correspond to Spring Session 3.x and 4.x?
5. Why should you not use Spring Session 4.x in Boot 3 without verifying compatibility?
6. How does a Spring Session module differ from a Boot starter?
7. When using Redis, which dependencies must be checked besides Spring Session?
8. What roles do Lettuce and Jedis play?
9. How does Redis server compatibility differ from Redis client compatibility?
10. Is the JDBC driver on the same version train as Spring Session?
11. Why must you check the database server version and JDK when selecting a JDBC driver?
12. Which components does Spring Session JDBC require to run?
13. Why must the schema script match the database vendor?
14. What issues does Maven `dependency:tree` help uncover?
15. What is Gradle `dependencyInsight` used for?
16. Why can manual version overrides cause `NoSuchMethodError`?
17. What must be checked when upgrading Boot 2 to Boot 3?
18. Why must `SecurityContext` be tested after an upgrade?
19. In what ways can rolling deployments cause session errors?
20. When should expand-contract be used instead of modifying the schema directly?

### Suggested Answers

1. Spring projects release independently, each with its own version numbering and patch cadence.
2. Dependency versions selected and tested together by Boot for a release, including Framework, Security, Session, Data, drivers, and many other libraries.
3. The Spring Session BOM manages Session modules; the Spring Data BOM manages Data modules such as Redis/JDBC.
4. Spring Session 3.x goes with Framework 6.x; Spring Session 4.x belongs to the Framework 7.x generation.
5. Because Boot 3 is based on Framework 6, while Session 4 belongs to the Framework 7 generation; dependencies may resolve yet be incompatible at runtime.
6. The module contains the implementation/session repository; the Boot starter integrates that module with auto-configuration and required dependencies.
7. Spring Data Redis, the Redis client, the Redis server, the Boot BOM, and the serializer.
8. They are client libraries that let the application connect to Redis through Spring Data Redis.
9. The client must be compatible with APIs/commands; the server must support the commands, protocol, and features used by the repository.
10. No. The driver follows the database vendor, JDK, JDBC API, and server compatibility.
11. A driver may require a newer JDK, newer authentication/TLS, or lack support for an older server version.
12. Spring Session JDBC, Spring JDBC/JdbcTemplate, a DataSource/connection pool, and a JDBC driver.
13. Data types, binary columns, indexes, and SQL dialects differ across database vendors.
14. Actual resolved versions, transitive dependencies, conflicts, and the dependency path pulling in a library.
15. To see why a specific version was selected in the Gradle graph and which constraints influenced it.
16. APIs between generations can differ; code compiles or runs against older classes where a newer method does not exist.
17. Java 17, Framework 6, Security 6, Session 3, Jakarta namespace, Servlet imports, schema, and serialization.
18. Authentication may succeed, but the context fails to serialize or restore on subsequent requests.
19. Different serializers, schema changes, `SecurityContext` incompatibility, or differing namespaces or TTLs.
20. When old and new nodes share access to the session store and a compatible schema must be maintained during the transition.

## Conclusion

Comparing Spring Session versions requires looking at the entire dependency stack. The Spring Boot BOM is the best starting point for Boot applications because it manages Spring Framework, Spring Security, Spring Session, Spring Data Redis, and many drivers for a given release. When not using Boot, you must coordinate the Spring Session BOM, Spring Data BOM, Spring Framework, and Spring Security across compatible generations.

Spring Session 3.x belongs to the Spring Framework 6 and Spring Security 6 generation; Spring Session 4.x belongs to the Framework 7 and Security 7 generation. Spring Data Redis and Spring Session can have different patch versions even within the same Boot BOM. The Redis client must be compatible with Spring Data Redis and the Redis server; the JDBC driver must be compatible with the database vendor, server version, Java runtime, and JDBC API, and does not need to share a version number with Spring Session.

After changing dependencies, inspect the dependency tree, verify the schema and serializer, and run integration tests against real Redis/JDBC. For multi-instance systems, test `SecurityContext`, login, logout, expiration, and rolling deployment before rolling out. A resolving dependency graph only proves artifacts can be downloaded; runtime testing proves the versions actually work together properly.

## Official Documentation for Reference

- [Spring Boot managed dependency coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Spring Boot 3.5 managed dependency coordinates](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html)
- [Spring Boot 4.0 managed dependency coordinates](https://docs.spring.io/spring-boot/4.0/appendix/dependency-versions/coordinates.html)
- [Spring Boot 4.1 managed dependency coordinates](https://docs.spring.io/spring-boot/4.1/appendix/dependency-versions/coordinates.html)
- [Spring Boot Spring Session configuration](https://docs.spring.io/spring-boot/reference/web/spring-session.html)
- [Spring Data Redis dependency management](https://docs.spring.io/spring-data/redis/reference/data-commons/dependencies.html)
- [Spring Session upgrading guide](https://docs.spring.io/spring-session/reference/upgrading.html)
- [Spring Session modules and BOM](https://docs.spring.io/spring-session/reference/)
- [Spring Security migration guides](https://docs.spring.io/spring-security/reference/migration/index.html)
- [Spring Boot SQL database support](https://docs.spring.io/spring-boot/reference/data/sql.html)
