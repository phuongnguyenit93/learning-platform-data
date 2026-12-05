# Choosing Compatible JDK, Spring Boot, Spring Session, and Repository Library Versions

Spring Session enables Spring applications to manage sessions independently of a single application server. In a multi-instance environment, instances can share sessions through a data store such as Redis or JDBC. For a stable deployment, you need to select a compatible set of versions across the JDK, Spring Boot, Spring Session, data store connection libraries, drivers, and the application runtime platform.

You should not pick each library independently by its latest version number. Spring Boot manages a set of versions that have been tested together through dependency management. Use the Spring Boot version as your anchor, adopt the Spring Framework, Spring Data, and Spring Session versions managed by Boot's BOM, and then verify the JDK, data store, and driver versions against the documentation for that specific release line.

## Objectives

After this lesson, you will be able to:

- Choose a JDK based on Spring Boot requirements and your build, testing, and production environments.
- Choose a Spring Session release line compatible with your Spring Boot version and Servlet platform.
- Select the right Spring Session module for Redis or JDBC along with the corresponding connection libraries.
- Use the Spring Boot BOM to avoid library version conflicts.
- Inspect the dependency tree, schemas, serializers, and upgrade compatibility.

## 1. Identify the Application Platform Before Choosing Versions

First, determine which execution model the application uses. This lesson focuses on Servlet applications using `HttpSession`, typically deployed with Spring MVC and a Servlet container such as Tomcat or Jetty. Spring Session also supports WebFlux, but WebFlux uses `WebSession` and corresponding reactive integrations; you cannot copy a Servlet configuration verbatim and apply it to a reactive application.

Record the following details:

| Component | Questions to Answer |
|---|---|
| JDK | Which JDKs are available in CI, development, and production? Can they be upgraded in sync? |
| Spring Boot | Which Boot release line does the application use? Is an upgrade needed for features, security, or support lifecycle? |
| Web stack | Does the application use Spring MVC/Servlet or WebFlux? Does it use an embedded server or deploy to an external container? |
| Session repository | Does the application need to store sessions in Redis or JDBC? Is session sharing required across multiple instances? |
| Infrastructure | What are the current versions of Redis, the database, drivers, proxies, and the deployment platform? |
| Lifecycle | Can the system upgrade the JDK, database schema, and Redis service together in one release, or must it transition in phases? |

These details determine the viable set of versions. For example, if the application must run on an older JDK due to server constraints, you cannot choose a Spring Boot release line that requires a newer JDK. If the system uses the `javax.servlet` Servlet API, you cannot arbitrarily put a library compatible only with the Jakarta `jakarta.servlet` ecosystem onto the same classpath.

## 2. Choose the JDK According to Spring Boot Requirements

Spring Boot publishes the minimum Java version and supported JDK range for each release line. Read the System Requirements section of the exact Boot version you plan to use before adding libraries. Do not infer JDK requirements solely from the Spring Framework version or from a single team member's development machine.

Several key transition milestones:

| Platform Line | Key Characteristics to Note |
|---|---|
| Spring Boot 2.x | Older lines can run on Java 8 or higher depending on the release. Check the exact patch release and bundled libraries. |
| Spring Boot 3.x | Requires Java 17 or higher. The platform moves to Spring Framework 6 and Jakarta EE; Servlet APIs use the `jakarta.*` namespace. |
| Newer Spring Boot lines | Check the JDK, Spring Framework, Servlet container, and dependency BOM requirements in the documentation for that specific line. Do not infer compatibility from the major version number alone. |

Once a JDK is chosen, ensure the same Java level is used consistently across all environments:

- Developer machines and IDEs.
- CI builds and unit/integration test execution.
- Container image packaging tools.
- The JVM running the application in staging and production.

An application may compile successfully on a newer JDK yet fail to run on an older JVM if the bytecode or libraries require newer APIs. Explicitly configure the toolchain or compiler release in your build to avoid relying on the default JDK installed on the machine.

Maven example setting the Java version via the `java.version` property:

~~~xml
<properties>
    <java.version>17</java.version>
</properties>
~~~

The value `17` is only an example for an application on a Spring Boot line that requires Java 17. Replace it with the version matching your chosen Boot line and runtime policy. Do not bump `java.version` while forgetting to upgrade the JDK in CI and production images.

With Gradle, you can declare a Java toolchain:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

The toolchain helps the build select the right JDK for Java tasks. The machine running the application still needs a compatible runtime. Verify `java -version` in the deployment environment as well, not only the build configuration.

## 3. Choose Spring Session According to the Spring Boot Line

Spring Boot manages the versions of Spring Framework, Spring Data, and many other Spring projects through its dependency management. Spring Session must be compatible with these foundations, so you should use the Spring Session version specified by the Spring Boot BOM.

Common guiding rules:

| Platform | Typical Corresponding Spring Session Line | Servlet Namespace |
|---|---|---|
| Spring Boot 2.x / Spring Framework 5.x | Spring Session 2.x | `javax.servlet.*` |
| Spring Boot 3.x / Spring Framework 6.x | Spring Session 3.x | `jakarta.servlet.*` |
| Newer Spring Boot lines | The Spring Session line managed by the corresponding BOM | Verify against the Servlet/Jakarta platform of that Boot line |

The table above helps identify compatible lines, and does not replace the official matrix for individual patch releases. An application may suffer compile-time or runtime errors if you mix Spring Session 3 with a Boot 2 platform, or mix `javax` Servlet libraries with a container that only provides `jakarta`.

The shift from `javax.*` to `jakarta.*` is a major breaking change when upgrading from Boot 2 to Boot 3. You need to inspect:

- Servlet imports in your source code and internal libraries.
- Servlet container, filter, and listener versions.
- Security, logging, tracing, and other integration libraries.
- XML configurations, descriptors, and custom filters if the project uses them.
- Internal dependencies that bundle `javax.servlet` or `jakarta.servlet` APIs.

Do not resolve namespace errors by adding both Servlet APIs to the classpath. That might allow the project to compile, but it will not make the two ecosystems compatible with each other.

If the application is running stably on Boot 2, create a dedicated upgrade plan to move to Boot 3 or a newer line. Read the migration guide, update namespaces, and test the entire web stack before pushing changes to production. Do not simply change the Spring Session version and expect other libraries to adapt automatically.

## 4. Choose the Spring Session Module by Repository

Spring Session separates integrations by storage backend type. Only add the module corresponding to the repository your application intends to use.

| Purpose | Primary Dependency | Typical Companion Connection Library |
|---|---|---|
| Store sessions in Redis | `org.springframework.session:spring-session-data-redis` | `org.springframework.boot:spring-boot-starter-data-redis` |
| Store sessions in JDBC | `org.springframework.session:spring-session-jdbc` | `org.springframework.boot:spring-boot-starter-jdbc` and the database JDBC driver |
| Use Servlet MVC | `org.springframework.boot:spring-boot-starter-web` | Servlet container provided by the starter or deployment environment |

`spring-session-data-redis` provides Spring Session's Redis repository integration. The Data Redis starter provides Spring Data Redis configuration and Redis access libraries. `spring-session-jdbc` provides the JDBC repository; the JDBC starter and driver provide connectivity to the database management system.

Do not add both Redis and JDBC just to "keep options open." When multiple repositories are on the classpath, you must explicitly configure which repository serves as the actual session store. If the application needs to switch storage backends, treat it as a planned architectural change covering active session data, TTL, logout, compatibility, and rollback.

For Redis, check the following factors:

- Whether the Redis server or managed Redis service version is compatible with the chosen client library.
- Whether Spring Data Redis and Lettuce/Jedis managed by the BOM are compatible.
- Whether TLS, authentication, ACLs, timeouts, connection pools, and network policies fit the environment.
- Whether the serializer configuration is consistent across all instances.
- Whether TTL, namespace, and keyspace notifications match the application's operational model.

For JDBC, check:

- Whether the database version and JDBC driver are supported together.
- Whether the Spring Session schema matches the actual database management system.
- Permissions to create, read, update, and delete the required tables.
- Column sizes, binary/LOB types, transactions, and connection pool limits.
- Schema migration strategy and expired session cleanup.

Do not choose a driver version based solely on the database version listed on the server. Read the compatibility matrix for the driver, JDK, and database, and use the version managed by the BOM if it satisfies operational requirements.

## 5. Use the Spring Boot BOM to Align Versions

A BOM (Bill of Materials) is a list of dependency versions managed together. When using Spring Boot, the BOM prevents you from manually setting Spring Framework, Spring Data, Spring Session, and related library versions that were not tested as a single coherent set.

Best practices:

1. Choose a Spring Boot patch release that fits your JDK requirements and support policy.
2. Use the Spring Boot parent or import the `spring-boot-dependencies` BOM.
3. Declare Spring Session and Spring Data dependencies without specifying versions when the BOM already manages them.
4. Only override a dependency when there is a specific technical reason, compatibility has been verified, and tests confirm it.
5. Inspect the dependency tree after making changes to detect multiple versions appearing simultaneously.

### 5.1. Maven with the Spring Boot Parent

The following example illustrates a Servlet application using Redis. Replace `SELECTED_BOOT_VERSION` with the Spring Boot patch release verified for your project. Do not leave the placeholder string intact when building.

~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>SELECTED_BOOT_VERSION</version>
    <relativePath/>
</parent>

<properties>
    <java.version>17</java.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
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

The Maven parent provides dependency management. Therefore, the example does not declare explicit versions for Spring Session and Spring Data Redis. If you manually add versions to individual dependencies, the project may inadvertently bypass the versions tested by Boot.

For a JDBC repository, replace the Redis dependencies with the JDBC group:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>

    <!-- Example using PostgreSQL; choose the driver matching your actual database. -->
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

If the project does not inherit from `spring-boot-starter-parent`, you can import `spring-boot-dependencies` inside `dependencyManagement`. Make sure the imported BOM matches the Spring Boot plugin/runtime version used by the application.

### 5.2. Gradle Using a Platform BOM

With Gradle, you can import the BOM using `platform` so dependencies do not need to declare individual versions:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version 'SELECTED_BOOT_VERSION'
}

dependencies {
    implementation platform(
        'org.springframework.boot:spring-boot-dependencies:SELECTED_BOOT_VERSION'
    )

    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.session:spring-session-data-redis'
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'
}
~~~

Replace the placeholder with the same chosen Boot version. For a JDBC repository, use `spring-session-jdbc`, `spring-boot-starter-jdbc`, and the corresponding driver. In projects already using Spring's dependency management plugin, follow one consistent BOM import approach instead of declaring duplicate BOMs unnecessarily.

### 5.3. When Not Using Spring Boot

If a Spring Framework application does not use Boot, the development team must manually manage the versions of Spring Framework, Spring Session, Spring Data, the Redis client, or the JDBC driver. You can use the Spring Session BOM and the BOMs of related projects, but you must verify the compatibility matrix across them. This setup carries higher version-management responsibility; do not copy a version list from another Boot project without verifying it.

## 6. Distinguish Library Versions from Storage Service Versions

The version of `spring-session-data-redis` is not the Redis server version. Similarly, the `spring-session-jdbc` version does not dictate the version of PostgreSQL, MySQL, Oracle, or another database.

There are at least four version layers to verify:

1. The Spring Session integration library.
2. Spring Data Redis or Spring JDBC along with the client/driver.
3. The Redis service or database management system.
4. The JDK and application runtime environment.

For example, upgrading Spring Boot may cause the BOM to upgrade Spring Data Redis and the Redis client. Even if the Redis server remains unchanged, you must test connectivity, authentication, TLS, serializers, and timeout behavior. With JDBC, upgrading the driver can alter default TLS behavior, data type handling, connection properties, or transaction behavior.

For JDBC, Spring Session requires a schema tailored to the database. Schema scripts can vary by vendor. Use the exact script or a migration adapted for your actual database management system; inspect the `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` tables, column types, and indexes before startup.

In production, you should manage the schema with a migration tool such as Flyway or Liquibase rather than letting multiple instances run schema changes concurrently at startup. The runtime account typically only needs data manipulation privileges; the migration account can be granted separate DDL privileges.

For Redis, the data format written by the serializer is also part of compatibility. If you change the serializer or the class types stored in the session, data written by the older version may not be readable by the newer version. You need a transition strategy or must wait for old sessions to expire via TTL before dropping support for reading the legacy format.

## 7. Inspect the Dependency Tree and Resolved Versions

After declaring dependencies, do not look only at `pom.xml` or `build.gradle`. Check the actual resolved versions, because transitive dependencies can pull in a version different from what you expect.

With Maven:

~~~bash
mvn dependency:tree
mvn help:effective-pom
~~~

With Gradle:

~~~bash
./gradlew dependencies
./gradlew dependencyInsight --dependency spring-session
./gradlew dependencyInsight --dependency spring-data-redis
~~~

Look for warning signs:

- Are multiple versions of `spring-session-core` or Spring Session modules appearing together?
- Are Spring Framework and Spring Data within the lines managed by the Boot BOM?
- Are both `javax` and `jakarta` Servlet APIs present due to an older transitive dependency?
- Is the Redis client or JDBC driver being overridden by another dependency?
- Is any library pulling an older Spring version onto the classpath?

When a conflict is found, trace back the dependency that introduced that version. Prefer upgrading the originating library to a compatible version. Only use exclusions or forced versions when you clearly understand the impact and have tests proving it; forcing a version onto the classpath does not make incompatible APIs compatible.

You can check the JDK and build tools using:

~~~bash
java -version
mvn -version
./gradlew --version
~~~

These commands confirm the environment running the build. In CI and production containers, perform similar checks to prevent situations where a developer's local machine uses a newer JDK while the pipeline or runtime uses a different JDK.

## 8. Test the Chosen Version Set

A successful build is only the first step. A dependency set is truly suitable only when the application can start up, store sessions, read sessions back, and share sessions across instances.

For Redis:

1. Start a Redis instance of the exact version or service equivalent to the deployment environment.
2. Verify connectivity, TLS, authentication, and access permissions.
3. Create a session via one request, then read it back on the next request.
4. Use a second instance to read the same session to confirm the repository is shared.
5. Test TTL, logout, session deletion, and behavior when Redis is temporarily unavailable.
6. Test the serializer with the actual attribute types used by the application.

For JDBC:

1. Start the database at the target version and apply the chosen schema.
2. Verify the driver, URL, TLS, credentials, and connection pool.
3. Create a session, read it back, and verify that attribute rows are written properly.
4. Use another instance to read the same session ID.
5. Test transactions, timeouts, connection errors, and expired session cleanup.
6. Test schema migrations when upgrading the application.

In addition to repository testing, run integration tests with Spring Security if the application protects logins. Verify login, session fixation protection, logout, and behavior when a session expires. When running multiple instances, test concurrent requests to catch data overwrites or lost updates.

## 9. Upgrade Versions in a Controlled Manner

Avoid upgrading the JDK, Spring Boot, Spring Session, Redis client, and database schema all at once unless you have broad regression test coverage. When something breaks, changing too many layers makes root-cause analysis difficult.

A practical upgrade workflow:

1. Select the target Boot patch release and read the release notes, system requirements, and migration guide.
2. Confirm that the JDK, Servlet container, Redis/database, and drivers meet the requirements.
3. Update the Boot parent or BOM; remove individually pinned Spring Session/Spring Data versions if no longer needed.
4. Address API changes, especially the `javax.*` to `jakarta.*` transition when crossing the Boot 2 to Boot 3 boundary.
5. Inspect the dependency tree and resolve conflicts.
6. Run unit tests, integration tests against a real repository, and multi-instance tests.
7. Deploy to staging and observe serializer errors, connection errors, latency, and session counts.
8. Plan rollback considering the schema and session format written by the new version.

Some changes cannot be rolled back simply by redeploying the old binary. For example, if the new version writes payloads using a serializer that the old version cannot read, or a migration drops an old column, reverting to the previous version can break sessions. Keep backward-compatible reading during the transition window or intentionally allow old sessions to expire according to a business plan.

## 10. Common Version Selection Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Choosing the latest Spring Session while keeping an older Spring Boot | Incompatible class, method, or API errors | Use the version managed by Boot's BOM; only upgrade independently with a clear compatibility matrix |
| Running Boot 3 on a JDK lower than required | Build or application fails to start | Upgrade the JDK in CI and production, and explicitly set the toolchain/compiler release |
| Mixing `javax.servlet` with `jakarta.servlet` | Filters, listeners, or Servlet classes are not recognized | Align the entire web stack with the Boot release line |
| Using the Redis module without Redis connection libraries | Missing client or required auto-configuration | Add the Spring Boot Data Redis starter and inspect the dependency tree |
| Using Spring Session JDBC without a driver or schema | Unable to create or access the repository | Add the appropriate driver, apply the database-specific schema, and verify permissions |
| Overriding a Spring dependency with a custom version | Hard-to-trace runtime errors | Remove the override or verify compatibility, pin versions only with justification and tests |
| Upgrading the serializer without considering active sessions | New instances cannot read old sessions | Design a transition, backward-compatible reading, or wait for TTL expiration before removing the old format |
| Testing on only a single instance | Misses session-sharing and cross-node compatibility bugs | Run integration tests with at least two instances sharing the same repository |

## 11. Checklist Before Locking Versions

- [ ] Selected the Spring Boot line and patch release based on product requirements and support policy.
- [ ] JDK meets Boot requirements and matches CI/runtime environments.
- [ ] Determined whether the application uses Servlet `HttpSession` or reactive `WebSession`.
- [ ] Spring Session is on a compatible release line and managed by the appropriate BOM.
- [ ] Only the needed repository module is added: Redis or JDBC.
- [ ] Redis client or JDBC driver is compatible with the JDK and storage service.
- [ ] Servlet container, Spring Security, and web libraries share the same `javax` or `jakarta` namespace.
- [ ] Dependency tree has no unexpected conflicting Spring versions.
- [ ] JDBC schema or Redis serializer has been verified with the application version.
- [ ] Tested session creation, reading, updating, expiration, and deletion across multiple instances.
- [ ] Have a plan for upgrades, rollback, and handling sessions written by older versions.

Choosing versions for Spring Session is a platform-wide compatibility problem. Anchor your dependency set to the Spring Boot BOM, confirm the JDK and Servlet namespace, choose the Redis or JDBC module according to your actual repository, and verify the storage service, driver, schema, serializer, and multi-instance behavior. This approach gives your application a consistent set of versions and reduces risk during upgrades.
