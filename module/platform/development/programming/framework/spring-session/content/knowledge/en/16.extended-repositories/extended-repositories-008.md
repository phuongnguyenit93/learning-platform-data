# Auto-configuration changes across Spring Boot lines

## Lesson objectives

Spring Boot auto-configures Spring Session based on dependencies on the classpath, application type, registered beans, and configuration properties. When upgrading across Spring Boot lines, auto-configuration behavior can change as Spring Framework, Spring Session, the Servlet API, property names, and version management evolve.

For the Spring Session module, upgrading requires ensuring the repository is still detected properly, Session IDs continue passing under the existing contract, session data remains readable, and instances running concurrently during rollout do not conflict.

After this lesson, you will be able to:

- Explain the input conditions that influence Spring Boot auto-configuration.
- Distinguish Boot auto-created configuration from manual annotation configuration.
- Identify notable changes between Spring Boot 2.x and 3.x.
- Update dependencies, Java, Servlet API, and configuration properties when upgrading.
- Explicitly select a repository when multiple implementations appear on the classpath.
- Verify beans, filters, and auto-configuration conditions after switching Boot lines.
- Plan upgrades while protecting active sessions in Redis or JDBC.

## 1. What does Spring Session auto-configuration depend on?

Spring Boot auto-configuration is a set of conditional configurations. Boot inspects the classpath, application type, existing beans, and properties to decide which beans to register.

For Spring Session, the primary factors include:

| Factor | Impact |
|---|---|
| Web application type | Determines whether the app uses Servlet or reactive WebFlux |
| Spring Session dependency | Supplies the corresponding integration and repository |
| Data starter/client | Supplies connections to Redis, JDBC, or another data store |
| Repository bean | Can cause default auto-configuration to back off |
| `spring.session.*` properties | Selects store type, timeout, namespace, flush/save mode, or schema |
| Data connection properties | Supplies Redis connections or JDBC DataSource |
| Manual configuration annotations | Can register the repository/filter explicitly |

For example, a Servlet application with Spring Session Redis, Spring Data Redis, and a Redis connection factory can be configured by Boot to use the Redis repository. A Servlet application with Spring Session JDBC and a DataSource can use the JDBC repository.

Dependencies only supply the required classes. For auto-configuration to instantiate a repository, the application still needs a valid connection factory or DataSource.

### Auto-configuration is not random guesswork

Boot relies on deterministic conditions. If you add multiple repository implementations to the classpath, or manually register corresponding beans, the resulting selection may differ from expectations.

When upgrading, verify:

- The actual dependency tree.
- The web application type detected by Boot.
- The repository bean created.
- The session filter registered.
- The resolver and cookie/header configuration in use.
- Which properties bound cleanly and which are no longer recognized.

Never rely solely on the application starting successfully to conclude sessions are using the right repository.

## 2. Distinguishing auto-configuration from manual configuration

There are two common ways to organize setup.

**Configuration managed by Spring Boot**

The application declares required dependencies and supplies properties. Boot detects matching modules, creates the repository, connection factory or DataSource when eligible, and registers web integration.

Example dependencies for Servlet + Redis:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
~~~

With the Spring Boot plugin and dependency management configured, you do not need to specify separate versions for BOM-managed artifacts.

**Manual configuration**

The application can use annotations like @@EnableRedisHttpSession@@ or @@EnableJdbcHttpSession@@ to enable the corresponding Servlet repository. This is useful when fine-grained configuration control is required or when Boot auto-configuration is not used.

Example:

~~~java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class SessionConfiguration {
}
~~~

Avoid simultaneously enabling a repository manually and expecting Boot to auto-select a different repository. Configurations can create duplicate beans or filters, or cause auto-configuration to back off because a bean already exists.

Choose one primary configuration source. If using Boot, prefer documented properties and bean extension points. Use manual annotations only for concrete reasons and after verifying that version's back-off conditions.

### Distinguishing Servlet and WebFlux

Servlet uses @@HttpSession@@ and a filter chain. WebFlux uses @@WebSession@@ and a reactive session repository. You cannot use a Servlet annotation to enable reactive sessions.

Example manual Redis configuration for Servlet:

~~~java
@EnableRedisHttpSession
~~~

Example manual Redis configuration for WebFlux:

~~~java
@EnableRedisWebSession
~~~

The annotation names illustrate the API difference. Choose the one matching your application type; never put both in the same application just to avoid deciding on the web stack.

## 3. Notable changes between Spring Boot 2.x and 3.x

Spring Boot 3 represents a major platform shift. Applications must upgrade Java and migrate from the Java EE namespace to the Jakarta EE namespace. Spring Session and Spring Framework also advance corresponding major versions.

| Area | Boot 2.x line | Boot 3.x line |
|---|---|---|
| Java baseline | Depends on Boot 2 version; later releases support Java 8+ | Java 17 or higher |
| Spring Framework | 5.x | 6.x |
| Spring Session | Corresponding 2.x line | Corresponding 3.x line |
| Servlet API | javax.servlet.* | jakarta.servlet.* |
| Servlet container | javax-compatible containers, e.g., Tomcat 9 | Jakarta containers, e.g., Tomcat 10.1 |
| Redis connection properties | Commonly used spring.redis.* | Uses spring.data.redis.* |
| Dependency versions | Should follow the Boot 2.x BOM in use | Should follow the Boot 3.x BOM in use |

This table shows the directional changes between generations and does not replace a specific release's compatibility matrix. Verify Java, Spring Session, Spring Data, and container requirements for the exact minor/patch version chosen by your project.

### Migrating javax to jakarta

In Servlet applications, code imports must change from:

~~~java
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpSession;
~~~

to:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
~~~

Spring Session 3.x runs on Jakarta Servlet. An older dependency still pulling javax.servlet onto the classpath can trigger compile errors, type mismatches, or startup conflicts.

Do not mechanically replace every occurrence of javax with jakarta across the entire repository. Only Jakarta EE APIs changed namespaces; Spring library packages such as org.springframework.session.* keep their own namespaces.

### Upgrading the container

Spring Boot 3 uses containers supporting Jakarta Servlet. For instance, Tomcat 10.1 belongs to the Jakarta generation, whereas Tomcat 9 belongs to the javax Servlet generation. When deploying a WAR to an external application server, confirm the server is compatible with the new Boot version and Servlet API.

If the container is incompatible, the Spring Session filter may fail to register properly or the application may fail to start even though Spring Session dependencies were upgraded.

## 4. Dependency management and Spring Session compatibility

Spring Boot manages versions of many libraries through a BOM. Spring Session, Spring Data, Spring Framework, and related libraries must form a compatible version set.

With Gradle, let the Spring Boot plugin and dependency management govern versions:

~~~gradle
plugins {
    id("org.springframework.boot") version "3.x.y"
    id("io.spring.dependency-management") version "1.x.y"
    java
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
~~~

Versions 3.x.y and 1.x.y are merely placeholders. Use the actual release versions selected by your project; do not copy placeholders into build files.

With Maven, use the Spring Boot parent or import the BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.x.y</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

When the BOM manages Spring Session, do not force a different version merely to grab a new feature. If you must upgrade Spring Session beyond Boot's managed version, check the Spring Framework and Spring Data compatibility matrix and test the entire repository.

### Avoiding mixed major versions

Error-prone combinations:

- Spring Boot 3 paired with Spring Session 2.x.
- Spring Boot 2 paired with Jakarta Servlet dependencies meant only for Spring Framework 6.
- Spring Data Redis pinned to a version diverging from the BOM.
- Multiple versions of the same artifact present in the dependency graph.
- Internal libraries still compiled against javax.servlet while the application moves to jakarta.servlet.

Inspect the full dependency tree rather than looking only at directly declared dependencies. A starter can pull legacy transitive dependencies onto the classpath.

## 5. Redis properties changing across Boot lines

A common configuration change when upgrading from Boot 2 to Boot 3 is the prefix for Redis connection properties.

Example in many Boot 2.x applications:

~~~properties
spring.redis.host=localhost
spring.redis.port=6379
spring.redis.password=REDIS_PASSWORD
~~~

In Boot 3.x:

~~~properties
spring.data.redis.host=localhost
spring.data.redis.port=6379
spring.data.redis.password=REDIS_PASSWORD
~~~

If you leave the old properties unchanged after upgrading Boot, the application may fail to bind host/port/password as intended, falling back to defaults or failing to connect.

Locate and update every configuration source:

- application.properties.
- application.yml.
- Profiles such as application-prod.yml.
- Environment variables.
- Config servers or secret managers.
- Helm charts, Kubernetes manifests, and deployment pipeline variables.

Do not edit only local files and assume production is updated. Properties can be overridden by environment or external configuration.

### Session properties and Redis connection properties are separate groups

Example:

~~~properties
spring.session.redis.namespace=shop:session
spring.session.redis.flush-mode=on-save
spring.session.timeout=30m
~~~

These properties configure Spring Session. Meanwhile, spring.data.redis.* configures Spring Data Redis connections in Boot 3.

Changing the connection prefix does not require changing the session namespace. However, check session metadata and supported properties in your exact version.

## 6. JDBC properties and schema configuration

Applications using JDBC require a DataSource and the Spring Session JDBC repository.

Example dependencies:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.session:spring-session-jdbc")
    runtimeOnly("org.postgresql:postgresql")
}
~~~

Some common Spring Session JDBC properties:

~~~properties
spring.session.jdbc.initialize-schema=never
spring.session.jdbc.table-name=SPRING_SESSION
spring.session.timeout=30m
~~~

Verify supported properties for your Boot/Spring Session line. initialize-schema controls how the schema is initialized by the built-in mechanism; production should typically manage schemas via Flyway or Liquibase and set the appropriate initialization policy.

When upgrading Boot, avoid changing schema, table name, database engine, and serializer simultaneously without a migration plan. Changing multiple layers at once makes root-cause diagnosis difficult if sessions become unreadable.

### DataSource and repository

Boot needs a valid DataSource. If the application has multiple DataSources, specify which DataSource the Spring Session repository should use. Do not assume the Primary bean is always the intended database if configurations vary across profiles.

If manually configuring the JDBC repository, ensure the schema and transaction manager align. Avoid adding @EnableJdbcHttpSession when auto-configuration already registers the repository.

## 7. Choosing a store when multiple repositories are on the classpath

An application may pull in multiple Spring Session modules directly or transitively—for example, having both Spring Session Redis and Spring Session JDBC on the classpath.

When multiple implementations appear, never rely on classpath ordering to choose the store. Explicitly declare the desired repository using a property supported by your Boot version or explicit configuration.

Across many Spring Boot lines, the spring.session.store-type property selects the store type such as Redis or JDBC. Valid values and auto-detection behavior depend on the version. Check configuration metadata and docs for your exact release before using it.

Illustrative example:

~~~properties
spring.session.store-type=redis
~~~

Or:

~~~properties
spring.session.store-type=jdbc
~~~

Do not include both modules in production unnecessarily. Keeping the classpath minimal makes auto-configuration far more predictable.

### When to specify store-type explicitly?

- Multiple Spring Session repository modules exist on the classpath.
- A dependency is pulled in transitively by another starter.
- Dev/test/prod environments share similar dependencies but target different stores.
- You want to prevent auto-detection from picking an unintended implementation.

If your version does not support this property or uses a different configuration, use documented public extension points. Do not rely on Boot's internal auto-configuration class names, as their names and conditions can change across releases.

## 8. Do not confuse timeout and cookie properties

During upgrades, check expiration values and how they bind.

spring.session.timeout typically represents session idle duration. If unset, Boot may fall back to Servlet session configuration according to that version's rules.

Do not confuse:

| Property or concept | Scope |
|---|---|
| spring.session.timeout | Session lifetime managed by Spring Session |
| server.servlet.session.timeout | Servlet container session timeout; fallback relationship must be checked per Boot version |
| Redis key TTL | Physical lifetime of the session key |
| JDBC expiration time | Expiration timestamp stored in the session row |
| Cookie Max-Age | Duration the browser retains the cookie |

Changing Boot versions can cause properties to stop binding due to renames or prefix changes. Never let a property change silently alter your timeout policy by accident.

Test session expiration against the actual repository, not just by verifying property binding.

## 9. Spring Boot Properties Migrator

When moving between Boot lines that rename properties, spring-boot-properties-migrator can assist during the upgrade phase.

Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-properties-migrator</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

Gradle:

~~~gradle
runtimeOnly("org.springframework.boot:spring-boot-properties-migrator")
~~~

This tool can detect certain renamed or unsupported properties and log warnings during application startup. Use the version managed by Boot's BOM.

Workflow:

1. Temporarily add the migrator during the Boot upgrade.
2. Start the application in a development or test environment.
3. Read property warnings and update configurations to the new names.
4. Re-run tests with the corresponding profiles.
5. Remove the migrator from production dependencies once migration finishes.

The migrator does not replace reading migration guides, checking external configurations, or testing repository behavior. It does not guarantee every configuration change is flagged.

## 10. Verifying auto-configuration after upgrading

After updating dependencies and properties, verify that Boot created the right beans.

### Enabling the condition evaluation report

You can start the application in debug mode to inspect the auto-configuration condition report:

~~~bash
java -jar app.jar --debug
~~~

The report helps identify which configurations matched or backed off due to missing classes, missing properties, or existing beans.

Do not treat internal auto-configuration class names as long-term contracts. Read the report to understand conditions, then verify actual beans and runtime behavior.

### Checking Actuator conditions

If the application uses Spring Boot Actuator, the conditions endpoint helps inspect auto-configuration evaluation results. Because this endpoint can expose internal configuration details, enable it only in protected operational environments and never expose it publicly.

### Verifying beans and filters

In integration tests, verify:

- Exactly one expected SessionRepository is used.
- SessionRepositoryFilter is present in Servlet applications.
- The desired resolver (e.g., cookie or header) is active.
- The Redis repository has a working connection factory.
- The JDBC repository uses the intended DataSource and schema.
- No duplicate repository beans or double-registered session filters exist.

An application that starts cleanly can still use the wrong repository if both Redis and JDBC are on the classpath.

## 11. Servlet API changes and application code

When migrating from Boot 2 to Boot 3, audit all code using the Servlet API:

- Update javax.servlet.* imports to jakarta.servlet.*.
- Filters, listeners, servlets, and custom wrappers must compile against the Jakarta API.
- Third-party dependencies must have Jakarta-compatible versions.
- Deployment containers must support Jakarta Servlet.
- Tests using MockMvc and Spring Test must align with the new Spring Boot version.

Example legacy filter:

~~~java
import javax.servlet.Filter;
import javax.servlet.ServletException;
import javax.servlet.http.HttpServletRequest;
~~~

After upgrading:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
~~~

Packages outside Jakarta EE do not follow this rule. For example, org.springframework.session.web.http still belongs to Spring Session.

If an older library only supports javax, upgrade that library or replace it with a compatible alternative. Never put both API namespaces on the classpath simultaneously to mask compile errors; doing so makes runtime behavior unpredictable.

## 12. Upgrading Redis or JDBC repositories step by step

Avoid changing Boot major version, repository, serializer, schema, and cookie contract all at once unless necessary.

A controllable sequence:

1. Record the current dependency tree and active configuration.
2. Select target Java and Spring Boot versions.
3. Upgrade Spring Session via the corresponding BOM.
4. Migrate javax.servlet imports to jakarta.servlet if upgrading to Boot 3.
5. Update connection prefixes and renamed session properties.
6. Verify the repository bean and filter are created properly.
7. Preserve the cookie/header contract if changing protocols is not a goal.
8. Verify serializers and readability of existing stored sessions.
9. Run integration tests against live Redis or a real database.
10. Roll out via canary or rolling deployment with a rollback plan.

### Redis

When upgrading Boot/Spring Session, verify:

- Connection property prefixes.
- Compatible Redis client and server versions.
- Session namespace.
- Serializer and type metadata.
- Flush/save modes.
- Keyspace notifications if expiration events are needed.
- Whether old and new instances can read data written by each other.

Do not change the namespace to work around an auto-configuration error without a data migration plan. A new namespace prevents the application from finding existing sessions.

### JDBC

Verify:

- JDBC driver and version.
- DataSource, pool, and transaction configuration.
- Schema scripts and migrations.
- Table names if customized.
- Binary column types for attributes.
- Serializers/converters and DTO classes.
- Readability of sessions written by the prior version.

Never let automatic schema initialization drop or recreate tables in production. Migrations must follow your database change management process.

## 13. Testing compatibility across Boot lines

An upgrade test suite should span multiple levels.

| Test type | What to verify |
|---|---|
| Context startup test | Application context boots and injects the right repository bean |
| Configuration binding test | Old/new properties bind according to the release |
| Servlet integration test | Filter, resolver, and HttpSession operate correctly |
| Redis integration test | Creating, reading, updating, and expiring sessions on Redis |
| JDBC integration test | Creating, reading, saving, and deleting sessions with real schema and driver |
| Serialization compatibility test | New instances read data written by the prior version |
| Multi-instance test | Two instances share the repository and compatible resolvers |
| Rolling deployment test | Old and new instances operate concurrently during transition |

### Example context test

Use @@SpringBootTest@@ to boot the application context and verify the injected repository. Do not just check that a bean exists; confirm it is the intended implementation.

Skeleton example:

~~~java
@SpringBootTest
class SessionRepositoryConfigurationTest {

    @Autowired
    SessionRepository<?> sessionRepository;

    @Test
    void shouldCreateSessionRepository() {
        assertThat(sessionRepository).isNotNull();
    }
}
~~~

This is an illustrative skeleton. Actual assertions should verify the specific implementation or behavior expected for your configuration rather than blindly casting if tests run under multiple profiles.

### Testing property migration

For each profile:

- Boot the context with the updated configuration.
- Verify the actual Redis host/port or JDBC URL used.
- Verify timeout and namespace.
- Check logs for absence of deprecated property warnings.
- Verify external configurations and environment variables are updated.

Do not rely solely on tests loading application-test.properties if production uses a Config Server or distinct environment variables. Validate equivalent configuration sources.

## 14. Rolling deployments and active sessions

During rolling deployments, old and new instances run side by side. This creates a requirement: both must understand session data written by the other, at least during the transition window.

Compatibility touchpoints:

- Session ID format and cookie/header names.
- Repository namespace or database schema.
- Serializers and DTO classes.
- Attribute save and flush behavior.
- Timeout and expiration handling.
- Spring Session major version and storage APIs.

### Risks of changing formats

If new instances change serializers or DTOs, old instances may fail to deserialize new data. If the namespace changes, the two versions see disjoint sets of sessions. If the cookie name changes, clients send old cookies that new instances ignore.

Mitigation strategies:

- Maintain read/write compatibility throughout the rolling window.
- Perform controlled data migrations.
- Drain old instances before switching to writing a new format.
- Accept forced re-logins if product policy allows and user communication is planned.
- Keep a rollback path capable of reading data written by the newer version.

Never simply roll back the binary if the newer version already wrote data unreadable by the older version. Rollbacks must account for schema, serializers, and session state.

## 15. Common errors when upgrading Spring Boot

**Application fails to connect to Redis after upgrading Boot.**  
Check spring.redis.* vs. spring.data.redis.* prefixes, profiles, environment variables, secrets, and the Redis connection factory.

**Compilation fails because javax.servlet does not exist.**  
Switch Servlet imports to jakarta.servlet and upgrade third-party dependencies to Jakarta-compatible releases.

**Multiple SessionRepositories or filters exist.**  
Check @Enable... annotations, auto-configuration, custom beans, and duplicate module dependencies.

**JDBC repository is chosen when Redis was intended.**  
Inspect the classpath, spring.session.store-type if supported by the release, and auto-configuration conditions.

**Existing sessions fail to deserialize.**  
Check Spring Session version, serializer, DTO classes, serialVersionUID, and cross-instance compatibility.

**Existing cookies are rejected.**  
Check resolver, cookie name/path/domain, Secure, SameSite, and proxy settings.

**Application starts but sessions are not shared across instances.**  
Check Redis endpoints, JDBC database, namespace, schema, serializer, and repository implementation.

**JDBC schema is incompatible after upgrading.**  
Compare schema scripts and migration guides for the new version; test changes against a test database before production.

**Legacy properties remain in Config Server.**  
Update external configuration, environment variables, and deployment manifests—not just files in the repository.

## 16. Practical upgrade workflow

A checklist for a Spring Boot upgrade pull request:

1. Identify current and target Boot versions.
2. Confirm compatible Java runtime and Servlet container.
3. Update parent/BOM or Gradle plugins.
4. Remove manually pinned Spring Session versions if managed by the BOM.
5. Upgrade to the matching Spring Session major version.
6. Migrate javax.servlet to jakarta.servlet if upgrading to Boot 3.
7. Update Redis property prefixes and renamed properties.
8. Verify spring.session.store-type or explicit repository configuration.
9. Inspect the auto-configuration report and repository beans.
10. Test cookie/header resolvers, timeouts, save/flush modes, and lifecycle events.
11. Test serialization against existing sessions.
12. Run integration tests against real Redis or a real database.
13. Rehearse rolling deployment and rollback in staging.
14. Monitor session errors, deserialization failures, connections, and re-login rates post-release.

Every step should produce CI or release-checklist evidence. Never treat a green build alone as proof that session data is compatible.

## 17. Self-check

1. Which factors does Spring Boot rely on to decide Spring Session auto-configuration?
2. Why should you avoid using auto-configuration and manual repository annotations together without checking?
3. What notable platform changes occur when moving from Boot 2 to Boot 3?
4. How do Redis connection property prefixes commonly change?
5. Why should Spring Session and Spring Data follow Boot's BOM?
6. When both Redis and JDBC modules are on the classpath, what must you inspect?
7. How does spring.session.timeout differ from Redis TTL and cookie Max-Age?
8. How does Spring Boot Properties Migrator help during upgrades?
9. Why must you verify the repository bean and filter after the application starts?
10. Which session aspects must remain compatible during rolling deployments?
11. Why should you avoid changing serializers and namespaces at the same time as a major Boot upgrade without a migration plan?
12. What must be tested before deploying a new Boot version to production?

### Suggested answers

1. Classpath, application type, existing beans, properties, and auto-configuration conditions.
2. It can create duplicate configurations or filters, or cause Boot to back off from the intended repository.
3. Java 17, Spring Framework 6, Spring Session 3, and migrating from javax.servlet to jakarta.servlet.
4. Many applications move from spring.redis.* in Boot 2 to spring.data.redis.* in Boot 3.
5. The BOM keeps Spring Framework, Spring Data, and Spring Session versions compatible.
6. The dependency tree, store-type if supported by the release, repository beans, and auto-configuration conditions.
7. Timeout is the logical session policy, Redis TTL is the physical key expiration, and cookie Max-Age is the client-side cookie lifetime.
8. It flags certain renamed or unsupported properties during application startup.
9. Because the application might boot successfully yet use the wrong repository or misregister the filter.
10. Session ID contract, repository/schema, namespace, serializers, DTOs, timeouts, and persistence behavior.
11. Because old and new instances may fail to read each other's data, causing session loss or deserialization errors.
12. Context startup, property binding, repository integration, cookies, TTL, serialization, multi-instance behavior, rolling deployment, and rollback.

## Conclusion

Spring Boot auto-configures Spring Session based on dependencies, application type, beans, and properties. When migrating across Boot lines, simultaneously review Spring Session, Spring Framework, Java, Servlet API, Redis/JDBC properties, and the selected repository. In particular, moving from Boot 2 to Boot 3 typically brings the javax.servlet to jakarta.servlet transition and Redis connection property prefix changes.

Let the BOM manage versions, keep a single clear repository configuration mechanism, verify beans and filters after startup, and test against a real data store. During rolling deployments, instances must read session data written by one another; serializers, DTOs, namespaces, schemas, and the Session ID contract require an explicit compatibility plan. Auto-configuration only registers beans—final correctness must be confirmed through integration tests and operational checks.
