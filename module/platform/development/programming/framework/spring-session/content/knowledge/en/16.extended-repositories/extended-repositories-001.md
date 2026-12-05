# Distinguishing core modules, bundled integrations, and third-party maintained extensions

Spring Session provides a session management model independent of any specific application server. Applications work through APIs such as `HttpSession` and `SessionRepository`, while the session storage implementation can use Redis, JDBC, or another data store. The ecosystem is divided into multiple artifacts and integration layers: the core module defines the shared contracts and mechanisms; bundled integrations connect those contracts to data stores supported by the project; third-party extensions add adapters or features maintained by other groups.

Properly distinguishing between these three groups helps you choose appropriate dependencies, understand who is responsible for bug fixes, evaluate compatibility during upgrades, and avoid treating a community adapter as a feature guaranteed by Spring Session. Artifact names, supported data stores, and maintenance levels can change across releases; always verify them against the exact version your project plans to deploy.

## 1. Architectural overview

Spring Session separates the session consumption API from the storage layer. Controllers typically continue using `HttpSession`; the Servlet integration filter connects requests to the repository; the repository stores and loads sessions from the data store.

```mermaid
flowchart TD
    APP[Controller / Service] --> API[Servlet HttpSession API]
    API --> FILTER[SessionRepositoryFilter]
    FILTER --> CORE[Spring Session Core]
    CORE --> CONTRACT[Session / SessionRepository contracts]
    CONTRACT --> REDIS[Redis integration]
    CONTRACT --> JDBC[JDBC integration]
    CONTRACT --> EXT[Third-party / custom adapter]
    REDIS --> R[(Redis)]
    JDBC --> DB[(Relational database)]
    EXT --> OTHER[(Other data store)]
```

The three component groups have distinct responsibilities:

1. **Core module:** provides abstractions, session APIs, common integration mechanisms, and the contracts that repositories must adhere to.
2. **Project-bundled integrations:** implement the core contracts for a specific storage technology or platform, released within the Spring Session ecosystem.
3. **Third-party extensions:** adapters, starters, or features developed and maintained by another organization or community.

An application can use the core module together with a storage integration. A third-party extension should only be added when there is a clear need and after evaluating its quality, compatibility, and operational risks.

## 2. Core module: shared contracts and behavior

The central artifact of Spring Session is `spring-session-core`. It is the common foundation that storage integrations rely on. The core module defines abstractions and components that do not depend on a specific database.

Key components typically include:

- `Session`: represents a session, including its ID, creation time, last accessed time, max inactive interval, and attributes.
- `SessionRepository<S extends Session>`: the contract for creating, finding, saving, and deleting sessions.
- `FindByIndexNameSessionRepository`: extends the contract to look up sessions by an index, commonly using the principal name.
- `MapSession`: a basic session implementation used by some repositories and testing scenarios.
- `SessionRepositoryFilter`: bridges the repository with the Servlet API so that the application uses `HttpSession`.
- Abstractions for session ID resolvers, lifecycle events, and web integration support.

The core module does not dictate that every session must reside in Redis or JDBC. It defines how the different components communicate. As a result, controllers do not need to know whether sessions are stored in Redis, SQL tables, or another data store.

### Repository contract

A repository implementing `SessionRepository` must fulfill the core operations:

| Method | Responsibility |
|---|---|
| `createSession()` | Creates a new session with an ID and initial timeout |
| `save(session)` | Persists session state and attributes according to the implementation contract |
| `findById(id)` | Finds a session by ID; returns `null` if no valid session exists |
| `deleteById(id)` | Deletes the session by ID |

An adapter that merely implements the method signatures without properly handling timeouts, attribute updates, session deletion, and consistency is not yet a safe repository. When writing a custom implementation, you must consider both session semantics and how the filter invokes the repository throughout the request lifecycle.

### The core module does not replace a storage integration

Adding only `spring-session-core` is usually not enough to connect an application to Redis or JDBC. You must add the artifact providing the corresponding repository and configure a connection factory. The core module provides the shared contracts and mechanisms; the integration module knows how to read and write data in the specific store.

## 3. Spring Session bundled integrations

Bundled integrations are developed to connect Spring Session with a specific storage technology. They are typically released as separate artifacts so users only pull in the dependencies they need.

Two common integrations within this module's scope are:

| Artifact | Role | Typical storage components |
|---|---|---|
| `spring-session-data-redis` | Repository and configuration for Redis integration | Spring Data Redis, `RedisConnectionFactory` |
| `spring-session-jdbc` | Repository and configuration for JDBC integration | JDBC `DataSource` and relational schema |

Integration artifacts build on the core API and provide implementations suited to their respective technologies. For example, the Redis integration provides a Redis repository; the JDBC integration provides a repository that reads and writes Spring Session tables. Exact implementation names and configuration details may vary by version.

"Bundled" should not be assumed to mean every storage technology is available in every version. The official module list, support level, and maintenance status should be confirmed from the documentation and release notes of the version in use.

### Redis integration

When using Redis, the `spring-session-data-redis` dependency provides the repository that stores sessions in Redis. The application needs a `RedisConnectionFactory`, typically supplied by Spring Data Redis or Spring Boot.

With traditional Spring configuration, Redis sessions can be enabled via `@EnableRedisHttpSession`. With Spring Boot, auto-configuration can configure the repository once the dependency and appropriate Redis connection properties are present.

```xml
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-data-redis</artifactId>
</dependency>
```

Minimal Boot configuration example:

```yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379
  session:
    timeout: 30m
    redis:
      namespace: portal:sessions
```

This is an illustrative example; connection prefixes and configuration properties depend on the Spring Boot version. The Redis integration is responsible for translating sessions into Redis storage structures, handling TTLs, and supporting the repository features provided by that version. The application must still manage connection security, capacity, eviction, backup/failover, and serialization.

### JDBC integration

When using a relational database, the `spring-session-jdbc` dependency provides the JDBC repository. The application needs a `DataSource` and a compatible schema containing the Spring Session tables. Spring Boot can assist with schema initialization in learning environments; shared environments should manage the schema using a migration tool.

```xml
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-jdbc</artifactId>
</dependency>
```

With traditional Servlet configuration, `@EnableJdbcHttpSession` enables the JDBC repository. With Boot, the corresponding configuration can be placed in `application.yml`:

```yaml
spring:
  session:
    jdbc:
      initialize-schema: never
      table-name: SPRING_SESSION
    timeout: 30m
```

In this example, the schema is already managed externally via Flyway or Liquibase, so Boot does not run the initialization script itself. The JDBC integration relies on database transactions, indexes, and an appropriate schema; you need to monitor read/write load, expired session cleanup queries, and the connection pool.

## 4. Official integrations and Spring Boot auto-configuration

Spring Session and Spring Boot are projects with separate boundaries of responsibility. Spring Session provides the session API and repositories; Spring Boot provides auto-configuration, externalized configuration, and application integration.

Key points to distinguish:

- `spring-session-core`, `spring-session-data-redis`, and `spring-session-jdbc` are artifacts belonging to the Spring Session ecosystem.
- Spring Boot can automatically configure the required beans when it detects the matching dependencies and properties.
- Auto-configuration does not turn every third-party repository into an integration guaranteed by Spring Session.
- A starter or configuration module published by a third party has its own lifecycle and compatibility policy, even if it uses Spring Boot.

When using Boot, let Spring Boot's dependency management govern compatible versions of Spring Framework, Spring Data, and Spring Session. Avoid upgrading a single Spring Session artifact independently without checking the release train, as doing so can cause binary compatibility errors or missing APIs expected by the integration module.

If deep customization is needed, first check which beans auto-configuration creates and under what conditions that configuration activates. Only replace the necessary beans; do not add extra annotations or register duplicate filters if Boot has already created the session infrastructure.

## 5. Extensions maintained by other groups

Third-party extensions can provide a repository for a data store without an official integration in the current Spring Session version, or add platform-specific features. These extensions can be very useful, but they do not automatically carry the same level of testing, support, and release cadence as official modules.

Examples of extensions you may encounter:

- An adapter for another database or key-value store.
- A starter that helps auto-configure a custom repository.
- A bridge integrating sessions with a cloud platform or session management service.
- An extension providing custom data encryption/decryption or metadata handling.
- An internal repository maintained by an organization for specialized infrastructure.

These examples describe categories of solutions, not confirmation that any specific artifact is officially supported by Spring Session. Before choosing one, clearly identify the source code owner, release policy, and security vulnerability handling channel.

### Who is responsible when a bug occurs?

For core modules or official integrations, you can consult the issue tracker, release notes, and support policy of the corresponding project. For third-party extensions, the extension's maintainers are responsible for issuing fixes and confirming compatibility. The Spring Session core team is not necessarily obligated to fix bugs in an extension's codebase.

Even if an extension is written by a large company, you still need to verify whether that artifact falls under the project's official support scope. A package name starting with `org.springframework` or seeing the dependency in an online example is not enough to prove support status.

## 6. How to identify which group a dependency belongs to

Do not classify a dependency solely by its artifact name. Check multiple sources:

1. **Group ID and artifact ID:** indicate the dependency coordinates, but do not by themselves prove support level.
2. **Source repository:** check the organization owning the source code, the maintainer group, and the module's location in the repository.
3. **Official documentation:** confirm whether the artifact is listed in the Spring Session documentation for the version you are using.
4. **Release notes:** check which release train the module is published with and whether compatibility notes exist.
5. **Issue tracker:** identify where bugs are reported and how the development team handles issues.
6. **Release schedule:** see whether the extension releases updates compatible with new Spring Framework/Boot versions.
7. **Dependency tree:** identify actual transitive versions and avoid conflicts with official modules.

Examples of classification:

| Signal | Initial assessment | What to verify |
|---|---|---|
| Artifact belongs to the Spring Session organization and is listed in release documentation | Likely an official module | Version, support scope, and repository maintainers |
| Artifact uses `org.springframework.session` but is absent from version documentation | Insufficient evidence | Source repository and release history |
| Artifact published by a vendor to connect to its proprietary data store | Extension/vendor integration | SLA, security, compatibility matrix, and long-term support |
| Adapter written by an internal team | Custom extension | Owner, review process, tests, and maintenance plan |

## 7. Version compatibility and dependency management

Spring Session depends on APIs from Spring Framework, Spring Data, and sometimes Spring Security. A repository extension may compile against an older version yet be incompatible when upgrading Spring Session or Spring Boot.

When adding an extension, check:

- The Spring Session versions the extension declares support for.
- The corresponding Spring Boot and Spring Framework versions.
- The Spring Data Redis/JDBC or database client versions required by the extension.
- The Java baseline and Servlet/Jakarta namespace used by the artifact.
- Whether it uses internal APIs or classes not marked as public extension points.
- Whether it pulls in transitive versions that conflict with the application's BOM.

Do not override dependencies just to make the build pass without understanding the changed APIs. A clean dependency tree at compile time does not prove the repository behaves correctly when creating, loading, updating, and deleting sessions.

With Maven, you can inspect the dependency tree to detect unexpectedly pulled-in versions:

```bash
mvn dependency:tree
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

When you need to see why a version was selected:

```bash
./gradlew dependencyInsight --dependency spring-session-core --configuration runtimeClasspath
```

These commands only help inspect the classpath; integration tests against the actual data store are still required.

## 8. Criteria for evaluating third-party extensions

Before bringing an extension into your system, evaluate at least the following aspects:

| Criterion | Questions to answer |
|---|---|
| Ownership | Which organization or group is responsible? Are maintainers actively engaged? |
| Project activity | How recent is the latest release, and what is the state of issues/PRs and responsiveness? |
| Compatibility | Is there a compatibility matrix for Spring Session, Boot, Framework, Java, and the database? |
| Quality | Are there unit tests, integration tests, multi-instance tests, and network failure tests? |
| Security | Is there a vulnerability disclosure process, dependency update cadence, and safe deserialization handling? |
| Operations | Are there guidelines for TTL, cleanup, backup, failover, migration, and observability? |
| Performance | Are benchmarks or load limits documented? |
| License | Is the license compatible with your organization's usage policies? |
| Exit strategy | Can you switch to another repository without major business code changes? |

A less widely used extension is not necessarily the wrong choice, but the organization must understand the long-term cost of ownership. If external maintainers disappear, the project team may have to fork it, patch security issues, and maintain its own compatibility matrix.

## 9. When should you write a custom repository?

Spring Session provides the `SessionRepository` extension point to integrate a custom data store. However, writing your own repository is not just mapping `save()` to an insert statement. The implementation must properly handle the session lifecycle and the guarantees the application expects.

Before writing one yourself, determine:

- Does the data store support efficient lookups by session ID?
- Is there a TTL/expiration mechanism or cleanup job?
- Is consistency guaranteed when multiple requests update the same session?
- In what format are attributes serialized, and how are schema upgrades handled?
- Is `save` idempotent, and how are retries handled?
- Is `FindByIndexNameSessionRepository` needed for lookups by principal?
- How is publishing session creation/deletion/expiration events implemented?
- How do you ensure the filter does not rewrite an invalidated session?
- How are connection errors, timeouts, failover, and unreadable data handled?

If a principal index is required, the implementation can extend `FindByIndexNameSessionRepository`. If only session CRUD by ID is needed, `SessionRepository` may suffice. Do not declare support for an index interface if the implementation does not accurately maintain the index.

### Sketch of an adapter

The following example illustrates the shape of a custom adapter, not a complete repository:

```java
import org.springframework.session.Session;
import org.springframework.session.SessionRepository;

public class CustomSessionRepository<S extends Session>
        implements SessionRepository<S> {

    @Override
    public S createSession() {
        // Create a session with a secure ID and default timeout.
        throw new UnsupportedOperationException("Implement with the chosen store");
    }

    @Override
    public void save(S session) {
        // Serialize and store metadata/attributes in a consistent operation.
        throw new UnsupportedOperationException("Implement with the chosen store");
    }

    @Override
    public S findById(String id) {
        // Load the session if still valid; return null if nonexistent/expired.
        throw new UnsupportedOperationException("Implement with the chosen store");
    }

    @Override
    public void deleteById(String id) {
        // Delete the session and related auxiliary data.
        throw new UnsupportedOperationException("Implement with the chosen store");
    }
}
```

The `UnsupportedOperationException` statements are merely placeholders for parts that must be implemented; never deploy this example as-is into a running application. A complete adapter requires contract tests, concurrency tests, and verification of timeouts, serialization, invalidation, principal indexing (if present), and behavior during data store outages.

## 10. Keeping business code independent of the repository

An important goal of Spring Session is keeping controllers and services independent of the underlying storage technology. For example, a controller only uses `HttpSession`:

```java
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class WorkflowController {

    @PostMapping("/workflow/next")
    String next(HttpSession session) {
        Integer step = (Integer) session.getAttribute("workflow.step");
        int nextStep = step == null ? 1 : step + 1;
        session.setAttribute("workflow.step", nextStep);
        return "Current step: " + nextStep;
    }
}
```

When switching from Redis to JDBC, the controller does not need to know that the repository changed. Changes are concentrated in dependencies, connection configuration, schema, and operations. However, not all differences disappear: timeouts, serialization, indexing, concurrency, performance, and data store semantics still require testing.

Avoid having business services directly access Redis keys or session SQL tables. Doing so locks business code to the implementation and makes changing repositories much harder.

## 11. Maintenance and operational responsibilities

A module's support level shapes how operations are organized:

- **Core module:** track Spring Session releases, API changes, security advisories, and Spring Framework/Boot compatibility.
- **Bundled integrations:** in addition to core, track client and server versions of the data store, schemas, TTLs, serialization, indexing, cleanup, and failover.
- **Third-party extensions:** track both Spring Session releases and the extension's own release schedule; monitor the maintainer's issue tracker, security responses, and compatibility matrix.
- **Internal adapters:** assign clear ownership, code reviews, contract tests, operational runbooks, and backup maintainers in case the original author leaves the team.

In all cases, the application should monitor session read/write errors, repository latency, timeouts, session sizes, active session counts, and serialization errors. With multiple instances, verify that all instances use the same data store and compatible configurations.

## 12. Testing an integration or extension

An extension may compile yet still fail to satisfy proper session semantics. Your test suite should exercise the Spring Session API and real request paths:

1. Create a new session and verify the ID is unpredictable and unique.
2. Save multiple attributes and reload the session in a subsequent request.
3. Update and remove attributes and confirm changes are persisted accurately.
4. Verify timeout, expiration, and cleanup.
5. Call `invalidate()` and confirm the session cannot be restored.
6. Send the same session across two instances to verify the shared repository.
7. Send two concurrent requests updating the same session and evaluate the conflict policy.
8. Simulate data store timeouts, connection loss, and restarts.
9. Test serialization across old and new application versions.
10. If a principal index exists, test lookup, principal changes, and index removal.
11. If events are supported, verify behavior when subscribers are offline and handle duplicates.

You should maintain a shared contract test suite for every repository implementation. When replacing a Redis integration with JDBC or a third-party adapter, run the same test suite again to catch semantic differences before deployment.

## 13. Process for choosing a module for an application

You can make decisions in the following order:

1. Determine whether the application needs Servlet `HttpSession`, reactive sessions, or another mechanism. Choose the right integration model.
2. Identify a data store that meets requirements for cross-instance sharing, latency, durability, TTL, and operational capability.
3. Check whether Spring Session has an official integration for that store in the target version.
4. If available, use the corresponding artifact and a version managed compatibly with Spring Boot/Framework.
5. If unavailable, look for a third-party extension and evaluate maintainers, security, compatibility, tests, and support cost.
6. Only write a custom repository when requirements are specialized and the organization has the capacity to maintain it.
7. Keep business code dependent on the shared session API, not internal data store keys.
8. Test lifecycle, concurrency, expiration, failover, and rolling deployments in a production-like topology.

## 14. Quick decision table

| Need | Typical reasonable choice | Responsibilities to monitor |
|---|---|---|
| Use the shared session API | `spring-session-core` with an appropriate integration | Shared API and semantics |
| Store sessions in Redis | `spring-session-data-redis` | Redis, TTL, serialization, notifications, and failover |
| Store sessions in SQL | `spring-session-jdbc` | Schema, migrations, indexes, transactions, and cleanup |
| Use a store without an official integration | Third-party extension or internal adapter | Maintainers, compatibility, security, and contract tests |
| Switch data stores later | Keep controllers/services on Spring Session abstractions | Avoid direct dependency on internal keys/schemas |

## 15. Design principles

- Use the core module as the shared contract and select the integration artifact based on the actual storage store.
- Do not confuse separate artifacts with features automatically included in core.
- Verify which modules are listed and maintained in the official documentation for the exact release.
- Do not assume a third-party extension is guaranteed by Spring Session just because it uses Spring APIs.
- Evaluate maintainers, release cadence, compatibility matrix, security, license, and replaceability before adopting an extension in production.
- Manage dependency versions via a compatible BOM/release train; inspect the dependency tree when conflicts arise.
- If writing a custom repository, fully adhere to `SessionRepository` semantics and test lifecycle, concurrency, expiration, and serialization.
- Keep business code using `HttpSession` or shared APIs; avoid depending directly on Redis keys or session tables.
- Monitor repository latency, serialization errors, timeouts, session counts, and storage health in operations.

Spring Session is designed so application code is not tied to a single server or a specific session store. The core module provides the abstractions; bundled integrations implement those abstractions for project-supported data stores; third-party extensions broaden the reach but carry their own maintenance responsibilities. Clearly distinguishing these three groups, verifying compatibility, and testing against the same repository contract will help applications choose the right solution while preserving the ability to change session infrastructure in the future.
