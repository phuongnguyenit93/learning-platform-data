# Dependencies for Servlet, WebFlux, Redis, JDBC, and Testing

## Lesson Objectives

Spring Session decouples the session management API from the underlying data store. To integrate it into a Spring application, you must choose the right libraries for your request processing model, add the driver or client for the data store, configure connectivity, and prepare appropriate testing dependencies.

After this lesson, you will be able to:

- Distinguish dependencies for Servlet and WebFlux applications.
- Choose Spring Session Redis or Spring Session JDBC based on architecture and infrastructure.
- Identify the roles of the Spring Boot starter, Spring Session module, and database driver.
- Configure dependencies using Gradle or Maven while maintaining compatible versions.
- Set up a session testing environment with MockMvc, WebTestClient, H2, and Redis.
- Recognize errors caused by choosing the wrong module, missing drivers, overlapping repository configurations, or differences between test and production environments.

## 1. Map of Required Components

A Spring Session application typically involves multiple dependency layers. There is no single library that simultaneously provides the web runtime, connects to the data store, and replaces all application configuration.

| Component | Responsibility |
|---|---|
| Web starter | Provides the foundation for receiving and handling HTTP requests |
| Spring Session module | Integrates the session API with a specific repository |
| Data starter | Provides Spring Data, connection factories, and clients for the data store |
| Redis or database server | Stores the actual session data |
| Database driver | Allows JDBC to connect to the database management system |
| Test starter | Provides JUnit, Spring Test, assertions, and mocking utilities |
| Test repository/server | Helps verify actual session storage behavior |

For example, a Servlet application using Redis typically needs the Servlet web stack, Spring Session Redis, and Spring Data Redis. A Servlet application using JDBC needs the Servlet web stack, Spring Session JDBC, Spring JDBC, and a database driver. A WebFlux application needs the reactive web stack and a repository with a corresponding reactive API.

Distinguish between a **starter** and a **Spring Session module**:

- A Spring Boot starter bundles commonly used dependencies and enables auto-configuration to detect infrastructure.
- A Spring Session module provides session integration for a specific repository type.
- Redis or PostgreSQL is a storage service running outside the application; Java dependencies do not automatically start a data server in production.

## 2. Choose the Right Web Stack: Servlet or WebFlux

Spring MVC and Spring WebFlux have different request processing models. Your choice of web dependency affects the session API and which repositories can be used.

### Servlet Applications

Standard Spring MVC applications run on a Servlet container such as Tomcat, Jetty, or Undertow. The application works with:

- `HttpServletRequest`
- `HttpServletResponse`
- `HttpSession`
- Filters in the Servlet filter chain

With Spring Boot, the common web dependency is:

~~~gradle
implementation("org.springframework.boot:spring-boot-starter-web")
~~~

Spring Session integrates into the Servlet filter chain to replace the container's default session resolution and storage mechanism. Controllers can still use `HttpSession`, while the repository is backed by Redis or JDBC.

The two common Spring Session modules for Servlet applications are:

- `spring-session-data-redis`
- `spring-session-jdbc`

Choose one repository that fits your application's architecture and infrastructure. Do not add both modules just to keep multiple options available; if multiple repositories are needed, you must explicitly configure which repository is used and how data is routed.

### WebFlux Applications

Spring WebFlux supports reactive processing. The session API in WebFlux is `WebSession`, accessed via `ServerWebExchange` or the corresponding framework mechanism. The application does not work with `HttpSession` the way Servlet applications do.

Common web dependency:

~~~gradle
implementation("org.springframework.boot:spring-boot-starter-webflux")
~~~

WebFlux requires a `ReactiveSessionRepository`. Spring Session Redis provides reactive Redis integration, so the Redis module can be used in both Servlet and reactive applications, though the configuration and session API differ.

For example, in WebFlux:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveSessionController {

    @GetMapping("/visit")
    public Mono<String> visit(WebSession session) {
        Integer count = session.getAttribute("count");
        int next = (count == null) ? 1 : count + 1;

        session.getAttributes().put("count", next);
        return Mono.just("Visit: " + next);
    }
}
~~~

In this example, attributes are manipulated through `WebSession`. You cannot replace `WebSession` with `HttpSession` and expect a reactive application to adapt automatically.

Traditional Spring Session JDBC provides a repository based on blocking JDBC and the synchronous Servlet API. You should not pick that JDBC module directly as a reactive repository for WebFlux. If a WebFlux application needs centralized session storage, choose a repository with a supported reactive API—commonly Redis in standard Spring Session setups.

### Do Not Mix Both Web Stacks Arbitrarily

Avoid adding both `spring-boot-starter-web` and `spring-boot-starter-webflux` just to support both session styles. Spring Boot follows specific rules to determine the application type, and having both stacks present can cause the runtime to behave differently from what you expect.

If a system genuinely has two applications with different processing models, separate them into two applications or two processes with distinct configurations. Each application should use the appropriate session API and repository.

## 3. Dependencies for Spring Session with Redis

Redis is a key-value store well suited for storing time-bound session data. Redis supports key-level TTL, allowing session data to expire automatically according to repository policy.

In a Spring Boot Servlet application, the commonly used dependency group is:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
~~~

Role of each dependency:

- `spring-boot-starter-web`: provides Spring MVC and the Servlet runtime.
- `spring-boot-starter-data-redis`: provides Spring Data Redis, connection configuration, and the Redis client supported by Spring Boot.
- `spring-session-data-redis`: provides the Redis-backed Spring Session repository.

If the application already includes the web starter or Redis starter, there is no need to declare duplicates. Inspect the dependency tree when a starter is already brought in via another module.

### Redis Connection Configuration

Example with Redis running on a development machine:

~~~properties
spring.data.redis.host=localhost
spring.data.redis.port=6379
spring.session.timeout=30m
~~~

In production environments, host, port, password, TLS, and connection parameters must come from deployment configuration or a secret manager. Never commit real passwords to the repository.

`spring.session.timeout` expresses the session inactivity timeout in Spring Boot configuration. The Redis repository manages session data with the corresponding expiration time. Check the configuration and Spring Boot/Spring Session versions to confirm which properties are supported in your project.

### Servlet Configuration Without Auto-Configuration

In a manually configured Spring application, you can enable Redis integration for Servlet using:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class SessionConfig {
}
~~~

This configuration registers Spring Session for Servlet and requires a `RedisConnectionFactory` in the application context. Spring Boot can provide that factory when the Redis starter and connection properties are configured.

In Spring Boot, if auto-configuration already registers the repository, do not mechanically add manual activation annotations. Choose one explicit configuration mechanism to avoid creating competing filters or repositories.

### Reactive WebFlux Configuration with Redis

With WebFlux, the Redis and Spring Session Redis dependencies can still be used, but the integration is reactive. Manual configuration uses the annotation dedicated to `WebSession`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
public class ReactiveSessionConfig {
}
~~~

Do not use `@EnableRedisHttpSession` for a WebFlux application. That annotation is for Servlet `HttpSession`. Likewise, do not use `@EnableRedisWebSession` in an MVC application simply because the Redis dependency is present.

## 4. Dependencies for Spring Session with JDBC

JDBC is suitable when an organization already operates a relational database and wants to store sessions within the same data infrastructure tier. Spring Session JDBC provides a repository that stores session data in tables managed by Spring Session.

In a Spring Boot Servlet application, the typical dependencies are:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.session:spring-session-jdbc")

    runtimeOnly("org.postgresql:postgresql")
}
~~~

Roles:

- `spring-boot-starter-web`: provides the Servlet runtime.
- `spring-boot-starter-jdbc`: provides Spring JDBC, connection pooling, and `DataSource` auto-configuration.
- `spring-session-jdbc`: provides the JDBC-backed session repository.
- PostgreSQL driver: allows JDBC to communicate with PostgreSQL. Replace this driver with the one for the database system your application actually uses.

If the project uses MySQL, MariaDB, SQL Server, or Oracle, select the right JDBC driver and configure the corresponding URL. Do not add multiple drivers if the application connects to only one database management system.

### DataSource and Schema Configuration

Example configuration with PostgreSQL:

~~~properties
spring.datasource.url=jdbc:postgresql://localhost:5432/app
spring.datasource.username=${DB_USERNAME}
spring.datasource.password=${DB_PASSWORD}

spring.session.jdbc.initialize-schema=always
spring.session.timeout=30m
~~~

In real configuration files, replace the two placeholder values with environment variables or your system's secret management mechanism. Never store real passwords in source control.

Spring Session JDBC requires a schema matching the library version. In development or test environments, you can let Spring Boot initialize the schema automatically via configuration. In production, manage the schema through migration tools and your organization's database deployment workflow.

Do not create tables manually with arbitrary column names. Use the schema script provided by the exact Spring Session version and check for schema changes when upgrading the library.

### Servlet Configuration Without Auto-Configuration

With manual configuration, you can enable JDBC sessions using:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession
public class SessionConfig {
}
~~~

This configuration requires an injectable `DataSource`. When using Spring Boot with the appropriate dependencies, Boot typically auto-configures a `DataSource` from `spring.datasource.*` properties.

As with Redis, do not manually enable `@EnableJdbcHttpSession` if auto-configuration already sets up the same repository. Confirm that there is only one authoritative session configuration in the application context.

## 5. Use Spring Boot Dependency Management to Keep Versions Compatible

Spring Session depends on Spring Framework, Spring Data, and other foundational libraries. Choosing versions independently for each dependency can create runtime conflicts.

For Spring Boot projects, use the Spring Boot parent/BOM or the dependency management plugin to manage versions. You can then declare dependencies without specifying individual versions if the BOM manages those artifacts.

Gradle example with the Spring Boot plugin and dependency management configured:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
~~~

If the project does not use Spring Boot, manage Spring Session versions using the Spring Session BOM and ensure that Spring Framework and Spring Data Redis/JDBC versions are mutually compatible.

Avoid:

- Specifying an arbitrarily newer Spring Session version relative to the Spring Boot version in use.
- Forcing a Spring Data Redis version different from the one managed by the BOM without justification.
- Mixing legacy `javax.servlet` dependencies into a modern Spring application that uses `jakarta.servlet`.
- Copying configuration from a different Spring Boot version without checking for renamed or removed properties.

### Maven Example

With Maven, if the project uses the Spring Boot parent or imports the Spring Boot BOM, dependencies can be declared similarly:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-data-redis</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

To switch to JDBC, replace the Redis starter and Spring Session Redis module with the JDBC starter, Spring Session JDBC, and the appropriate database driver. Do not include both groups by default.

## 6. Dependencies for Testing

Session testing requires multiple levels. Unit tests verify attribute update logic; web tests verify cookies and requests; integration tests verify real repositories, serialization, TTL, and multi-instance behavior.

Common test dependencies:

~~~gradle
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.session:spring-session-test")
}
~~~

`spring-boot-starter-test` provides JUnit Jupiter, Spring Test, Mockito, and common assertion libraries. `spring-session-test` adds utilities for testing Spring Session according to the library version. Check the documentation for the version you use to choose the right helper APIs; do not assume a specific helper exists in every version.

### Testing JDBC with H2

For JDBC repository tests, H2 can be used as a lightweight database:

~~~gradle
dependencies {
    testRuntimeOnly("com.h2database:h2")
}
~~~

Test configuration can use an H2 URL and instruct Spring Session to initialize the schema:

~~~properties
spring.datasource.url=jdbc:h2:mem:session_test;DB_CLOSE_DELAY=-1
spring.datasource.driver-class-name=org.h2.Driver
spring.datasource.username=sa
spring.datasource.password=

spring.session.jdbc.initialize-schema=always
spring.session.timeout=5m
~~~

H2 is useful for fast tests, but it does not completely replace PostgreSQL, MySQL, or your production DBMS. Differences in SQL dialect, data types, transactions, isolation, and indexes can prevent H2 tests from catching certain production bugs.

For systems heavily dependent on real database characteristics, also run integration tests against the exact database system using Testcontainers or an equivalent test environment.

### Testing Redis with Testcontainers or a Redis Test Server

Do not rely solely on mocking `RedisTemplate` when the goal is to verify that Spring Session writes and reads sessions properly. Mocks do not faithfully simulate:

- Serialization and deserialization of session data.
- Actual key TTLs.
- The Redis connection factory.
- Repository behavior across multiple requests.
- Namespaces and data sharing across instances.

You can use Testcontainers to run an isolated Redis instance during integration tests. Each test suite should use its own namespace or keyspace to prevent data from one test from affecting another. When testing TTL, choose a short enough duration without depending overly on millisecond-exact scheduling.

## 7. Testing Web Sessions via Cookies

An important test case is verifying that a session persists across multiple HTTP requests.

With Servlet and MockMvc, the typical flow is:

1. Send the first request to an endpoint that creates or updates a session.
2. Extract the session cookie from the response.
3. Send that cookie in the next request.
4. Read the session attribute and verify the value was restored.
5. Verify the response after the session expires or is invalidated.

Test skeleton example:

~~~java
MvcResult first = mockMvc.perform(post("/cart/items")
        .param("productId", "BOOK-01")
        .param("quantity", "1"))
    .andExpect(status().isOk())
    .andReturn();

Cookie sessionCookie = first.getResponse().getCookie("SESSION");

mockMvc.perform(get("/cart")
        .cookie(sessionCookie))
    .andExpect(status().isOk());
~~~

The cookie name `SESSION` in this example is illustrative. The actual name depends on the `CookieSerializer` or session configuration of the application. If a different default name is used, extract the exact cookie from the response rather than hardcoding an incompatible name.

With WebFlux, you can use `WebTestClient` to send requests and pass cookies back across exchanges. The essential principle remains keeping the same session cookie and verifying data across a new request.

MockMvc and WebTestClient are very useful for testing the web layer. However, if tests only use an in-memory mock session, they do not verify that data is serialized and stored via Redis/JDBC. Combine web tests with repository integration tests.

## 8. Testing Multiple Instances Sharing a Repository

A key goal of Spring Session is enabling multiple instances to access the same session data.

You can model the scenario:

~~~text
                  Browser
               Cookie: SESSION
                      |
                Load Balancer
                 /         \
             App A         App B
                \           /
                 \         /
                Redis or JDBC
                Shared Session
~~~

An integration test can perform the following:

1. Start the shared Redis or JDBC repository.
2. Start two application contexts or two server instances with compatible configurations.
3. Send a session-creating request to App A.
4. Extract the session cookie from the response.
5. Send the next request with that cookie to App B.
6. Verify that App B reads the attribute saved by App A.
7. Update data on App B and read it back via App A.

When running this test, use the same Redis namespace or the same session schema/tables that both instances are configured to share. Also verify that the two instances are not accidentally sharing local in-memory state without hitting the repository.

Multi-instance testing helps detect issues such as:

- One instance using a different Redis namespace.
- One instance having an incompatible serializer.
- Different cookie names, paths, or domains.
- One instance using a different repository.
- An application version unable to deserialize data written by the other instance.

## 9. Separate Dependencies by Environment

Not every dependency needs to be present in production.

| Dependency | Production compile/runtime | Test |
|---|---|---|
| Web starter | Yes | Can be shared from main runtime |
| Spring Session Redis/JDBC | Yes, per chosen repository | Yes |
| Redis starter or JDBC starter | Yes, per data store | Yes |
| Production JDBC driver | Runtime | Can use a separate test driver |
| H2 | Not needed if production does not use H2 | Test runtime |
| Spring Boot test starter | No | Test |
| Spring Session test | No | Test |
| Testcontainers | No | Test |

With Gradle, use `implementation` for dependencies needed in application code, `runtimeOnly` for drivers needed only at runtime, and `testImplementation` or `testRuntimeOnly` for test-only libraries.

With Maven, use `test` scope for test libraries. Drivers can use `runtime` scope if source code does not directly import driver classes.

Do not include Testcontainers, H2, or test tools in production artifacts if the application does not need them at runtime.

## 10. Sample Configurations by Choice

### Servlet + Redis

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.session:spring-session-test")
}
~~~

~~~properties
spring.data.redis.host=localhost
spring.data.redis.port=6379
spring.session.timeout=30m
~~~

### Servlet + JDBC

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.session:spring-session-jdbc")

    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testRuntimeOnly("com.h2database:h2")
}
~~~

~~~properties
spring.datasource.url=jdbc:postgresql://localhost:5432/app
spring.datasource.username=${DB_USERNAME}
spring.datasource.password=${DB_PASSWORD}
spring.session.jdbc.initialize-schema=always
spring.session.timeout=30m
~~~

In production, the schema should be managed through the system's migration workflow. `initialize-schema=always` is useful for some development or test environments, but should not be enabled indiscriminately in production.

### WebFlux + Redis

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.session:spring-session-test")
}
~~~

~~~properties
spring.data.redis.host=localhost
spring.data.redis.port=6379
spring.session.timeout=30m
~~~

WebFlux configuration must use reactive session integration. If configuring manually, use `@EnableRedisWebSession` and the `WebSession` API. Do not use Servlet configuration `@EnableRedisHttpSession` in the WebFlux example.

## 11. Common Dependency and Configuration Mistakes

**Adding only `spring-session-data-redis` without a Redis connection factory.**  
The Spring Session module provides the repository, but the application still needs a Redis client and connection factory. With Spring Boot, the Redis starter typically provides this auto-configuration.

**Adding the Redis starter while forgetting the Spring Session Redis module.**  
The Redis starter only provides Redis access capabilities. It does not automatically replace `HttpSession` with Spring Session Redis.

**Using `spring-session-jdbc` without a DataSource or JDBC driver.**  
The JDBC repository requires a database connection. Check the URL, credentials, driver, and connection pool.

**Using `HttpSession` in a WebFlux controller.**  
WebFlux uses `WebSession`. Use the API matching your web stack.

**Using Servlet annotations for a reactive application.**  
`@EnableRedisHttpSession` is for Servlet. WebFlux uses `@EnableRedisWebSession` when manual configuration is needed.

**Enabling auto-configuration and manual annotations simultaneously.**  
This can create unwanted duplicate session beans or filters. Choose one configuration approach and inspect the application context.

**Running tests only with mocks.**  
Mocks can verify Java logic but do not verify TTL, serialization, schemas, or session sharing across multiple instances. Integration tests against a real repository are required.

**Spring Session version incompatible with Spring Boot.**  
Use Spring Boot dependency management or the Spring Session BOM, and inspect the dependency tree if you encounter `NoSuchMethodError`, `ClassNotFoundException`, or bean initialization errors.

**Enabling automatic JDBC schema creation in production without migration control.**  
Automatic schema initialization may not align with data governance workflows. Manage the schema by version and migration process.

## 12. Project Dependency Selection Workflow

You can make decisions in the following order:

1. Determine whether the application uses Servlet or WebFlux.
2. Determine the session store: Redis or JDBC.
3. Choose the corresponding Spring Session module.
4. Add the starter or library to access the data store.
5. Add a driver if the JDBC repository targets a specific database system.
6. Use Spring Boot dependency management to align versions.
7. Add the test starter and Spring Session test utilities if needed.
8. Choose H2 for fast JDBC tests or Testcontainers to test against the real database system.
9. Write tests that preserve cookies across multiple requests.
10. Write integration tests verifying that sessions can be shared between two instances.

## 13. Self-Check

1. How do Spring Session Redis and the Spring Boot Redis starter differ in responsibility?
2. Why do Servlet applications use `HttpSession`, whereas WebFlux uses `WebSession`?
3. Which dependencies are typically needed for a Servlet application storing sessions via JDBC?
4. Why is traditional Spring Session JDBC not a direct reactive repository choice for WebFlux?
5. When should a JDBC driver be declared with `runtimeOnly`?
6. Why should you use the Spring Boot BOM or Spring Session BOM?
7. Can H2 completely replace the production database in all integration tests?
8. Why must you retain the same session cookie when testing across multiple requests?
9. What does Testcontainers help verify that mocking Redis cannot fully verify?
10. When should you test two instances sharing a repository?

### Answer Hints

1. The Redis starter provides Spring Data Redis and Redis connectivity; Spring Session Redis integrates a Redis-backed session repository.
2. Servlet and WebFlux have different request-handling models, so their session APIs and integration mechanisms differ.
3. Typically the Servlet web starter, `spring-boot-starter-jdbc`, `spring-session-jdbc`, and a database driver.
4. The traditional JDBC repository uses synchronous APIs and Servlet sessions; WebFlux requires a `ReactiveSessionRepository`.
5. When source code does not need to import driver classes, yet the application needs the driver at runtime to establish JDBC connections.
6. The BOM keeps Spring Boot, Spring Framework, Spring Data, and Spring Session versions compatible.
7. No. H2 does not fully represent the SQL dialect, isolation, transactions, and behavior of a production database.
8. The cookie carries the Session ID; if it is not sent back, the next request may create a different session.
9. Testcontainers allows testing against real Redis, including connections, serialization, TTL, and repository behavior.
10. Whenever you need to verify that requests hitting another instance still restore the correct session from the shared data store.

## Conclusion

Choosing Spring Session dependencies starts with the web stack. Servlet applications typically use `HttpSession` and can choose Spring Session Redis or JDBC. WebFlux uses `WebSession` and requires a reactive repository, commonly Spring Session Redis.

The Spring Session module is responsible for integrating sessions with the repository; the Spring Boot data starter provides connection infrastructure; the driver enables JDBC communication with the database; the test starter and real test environments verify storage behavior. When versions are managed via the BOM, dependencies are separated by environment, and cookies are tested across multiple requests, session configuration becomes much easier to maintain in multi-instance deployments.
