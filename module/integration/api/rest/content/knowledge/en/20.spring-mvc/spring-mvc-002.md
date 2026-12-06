# Choosing Compatible Java, Spring Boot, and Libraries

## 1. Choose the Platform Before Writing a REST Controller

A REST API may run fine on a developer machine yet fail in production simply due to incompatible components: the Java compiler targets a newer version than the deployment JVM, Spring Boot and Spring Framework are forced onto two mismatched lines, a library uses the old `javax.servlet` namespace inside a Jakarta app, or the OpenAPI UI does not support the new Spring version.

In the **INTEGRATION_API_REST** module, the goal is to build APIs around resources, URIs, HTTP methods and statuses; then implement pagination, caching, idempotency, OpenAPI, authentication/authorization, error handling, and testing with Java/Spring. **Choosing the right versions** ensures these capabilities work consistently, receive security patches, and have a clear upgrade path.

This lesson focuses on **how to select and verify compatibility**, rather than promoting a single version as the latest for all times. Releases, JDK requirements, and support windows change; before creating a real project, check the official documentation and support matrix for the **exact patch version** selected.

After this lesson, learners can:

1. Distinguish **Java language level, JDK build, JVM runtime, Spring Boot, Spring Framework, Jakarta APIs, Servlet container, and additional libraries**.
2. Build a decision matrix for choosing Java LTS, Spring Boot, and starters suited to REST API needs.
3. Use **dependency management/BOM** to avoid arbitrarily mixing transitive versions.
4. Recognize risks when upgrading Boot major versions, especially migrating from `javax` to `jakarta` and security API changes.
5. Use Java/Spring, HTTP, OpenAPI, tests, and security checks to prove the chosen stack actually works properly.
6. Establish an upgrade checklist covering CVE detection, runtime verification, and rollback readiness.

> **Core principle:** Do not "pick the latest of every JAR" and hope they work together. Choose **one supported platform**, let the platform's BOM manage related libraries, and override only with justification and test evidence.

## 2. Compatibility Map: The Different Layers in a Spring Application

~~~mermaid
flowchart TD
    A[REST contract: URI, HTTP, JSON, security] --> B[Java application and Spring MVC]
    B --> C[Spring Boot: starters, auto-configuration, BOM]
    C --> D[Spring Framework and Spring Security]
    D --> E[Jakarta Servlet / Validation / Persistence APIs]
    E --> F[Servlet container, JSON mapper, ORM, database driver]
    F --> G[JDK to build and JVM to run the application]
    G --> H[OS/container image, CPU architecture, TLS]
~~~

The diagram illustrates **logical** dependency layers; in practice, each library has its own dependency graph and not everything sits on a single straight line. When one layer changes major versions, adjacent layers may need to change alongside it.

| Layer | Concrete Decision | Example Risk |
|---|---|---|
| **JDK / language level** | Java 17, 21, 25 LTS or organization-supported release | Using Java 21 syntax when compiler is configured with release 17 |
| **Runtime JVM** | JDK/JRE image and vendor, plus CPU/OS platform | Building Java 21 classes, deploying to JVM 17 → `UnsupportedClassVersionError` |
| **Spring Boot** | Major/minor/patch line and support lifecycle | Auto-configuration/starters change between major versions |
| **Spring Framework** | Line managed by Boot | Manual override causes `NoSuchMethodError` |
| **Servlet stack** | Spring MVC + supported embedded Tomcat/Jetty | Filter library uses `javax.servlet` on a Jakarta stack |
| **Validation/JPA** | `jakarta.validation`, `jakarta.persistence` and provider | Old annotations ignored or provider API mismatch |
| **Security** | Spring Security + OAuth2 Resource Server if needed | DSL/filter chain differences; token parsed but permissions not checked |
| **OpenAPI** | Docs/UI generator supporting actual Boot/Framework | App starts but `/v3/api-docs` fails at runtime |
| **Driver/migration** | JDBC driver, Flyway/Liquibase matching actual DB | Driver lacks support for new DB or schema migration version |
| **Build/deploy** | Gradle/Maven, plugins, container image, and TLS | Build plugin fails with chosen JDK/Gradle |

**APIs operating at the HTTP layer** depend on more than just the Spring MVC version. The HTTP contract also depends on message converters, JSON mapping, security filters, proxies, and persistence.

### 2.1. Java Source, Bytecode, and JVM Runtime

**Build JDK** compiles and runs tests; **`--release 21`** constrains Java APIs and bytecode to Java 21; **production JVM** must be able to load that bytecode (JVM 17 cannot run Java 21 classes). Even when the JVM loads the classes, you must still verify that libraries, drivers, agents, and Spring Boot support the target Java version.

### 2.2. How to Choose a Java LTS?

Java 17, 21, and 25 are LTS milestones to evaluate against the **support policy at the date of selection**. Check Boot's minimum Java requirement, pick an LTS supported by your vendor/organization, verify libraries/drivers/agents/build tools, and pin the runtime image; CI must test on the **production Java major version**. A newer Java version is not necessarily better if a critical component is not yet compatible.

## 3. Spring Boot, Spring Framework, and Jakarta: Pick One Supported Line

### 3.1. Boot Is More Than a Web Library

Spring Boot provides **starter dependencies**, auto-configuration, dependency management, externalized configuration, embedded servers, Actuator, and test integration. Spring MVC is the part of Spring Framework handling request mapping, binding, validation, exception handling, message conversion, and HTTP responses.

For example:

~~~text
Spring Boot starter web
    -> Spring MVC
    -> Spring Framework core/context/web
    -> JSON serializer
    -> Embedded Servlet container
~~~

**Do not pick Spring Framework 6.x/7.x independently by intuition** when using a Spring Boot release that manages it. Framework, Security, Jackson, servlet engine, and starter versions have compatibility relationships that should remain locked by the Boot BOM.

### 3.2. Major Boundaries to Understand

| Ecosystem | Identification | Impact When Choosing or Upgrading |
|---|---|---|
| **Spring Boot 2.x / Spring Framework 5.x** | Typically tied to older Java EE APIs using `javax.servlet` / `javax.validation` | Do not copy legacy dependencies verbatim into a new Jakarta project |
| **Spring Boot 3.x / Spring Framework 6.x** | Java 17+ baseline; uses Jakarta EE namespaces for migrated APIs | Requires `jakarta.servlet.*`, `jakarta.validation.*`, `jakarta.persistence.*` |
| **Spring Boot 4.x / Spring Framework 7.x** | Next major generation with module/starter/auto-configuration changes | Read the migration guide and compatibility matrix **of the exact version** before adopting |

This table is a **major-trend map**, not a list of current patches or a promise that every library supports every new JVM. When choosing a specific release, verify against its **System Requirements, Dependency Versions, release notes, migration guide, and security support policy**.

### 3.3. The `javax` → `jakarta` Pitfall

In a Spring Boot 3.x/Jakarta application:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.persistence.Entity;
~~~

The corresponding legacy imports:

~~~java
import javax.servlet.http.HttpServletRequest;
import javax.validation.Valid;
import javax.persistence.Entity;
~~~

are not directly compatible with the Jakarta APIs used by modern Spring Framework. **Do not mechanically replace every `javax` string with `jakarta`**: `javax.crypto`, `javax.net`, `javax.sql`, and many Java SE packages keep the `javax` name. Distinguish APIs whose namespace moved under Jakarta EE from Java SE packages.

Risk also hides in **libraries transitively pulling old APIs**, annotations from code-generation plugins, Servlet filters, JPA entity listeners, and third-party converters. When upgrading Boot majors, inspect imports across **both source code and dependencies**.

### 3.4. Lock a Baseline Instead of "Latest Version"

Establish a baseline using **an evidence-backed decision table**: a Boot-supported Java LTS; a Boot minor/patch within its support lifecycle; MVC/Servlet stack; Security/Jakarta/ORM from the BOM; a DB-matched driver; OpenAPI tooling per its compatibility matrix; and pinned wrapper and container images. Record the **evaluation date, owner, approved versions, and review date**; a version supported today may reach end-of-life before the system stops operating.

## 4. Choosing Spring Starters Based on Actual API Needs

| Need | Starter or Component to Consider | Notes |
|---|---|---|
| Synchronous REST API using Servlet | `spring-boot-starter-web` or matching MVC starter for the Boot line | Request mapping, JSON, embedded servlet engine |
| Bean Validation | `spring-boot-starter-validation` | Jakarta Validation for DTOs; still add business invariants |
| Authentication/authorization | `spring-boot-starter-security` | Initializes security chain; must configure actual policy |
| JWT Bearer Resource Server | `spring-boot-starter-oauth2-resource-server` | Verifies token, issuer/audience/scope, and resource permissions |
| Monitoring/health | `spring-boot-starter-actuator` | Restrict actuator endpoints and access |
| JPA/ORM | `spring-boot-starter-data-jpa` | Good for entities/transactions; watch for N+1 |
| JDBC | `spring-boot-starter-jdbc` | Direct SQL, suited for custom queries/transactions |
| Schema migration | Compatible Flyway or Liquibase | Never run ad-hoc schema changes at bootstrap |
| Cache | `spring-boot-starter-cache` + supported provider | Application cache differs from HTTP caching |
| Testing | `spring-boot-starter-test`, `spring-security-test` | JUnit, MockMvc, security tests |
| PostgreSQL | `org.postgresql:postgresql` | Driver must match Java and target DB version |
| OpenAPI docs | `springdoc-openapi` or compatible tool for the major line | Check compatibility with Boot/Spring Framework |

**Starter names and module splits can change across major Boot upgrades**: treat this table as a capability map and consult the starter list for your selected release line rather than copying dependencies verbatim from a tutorial targeting another version.

### 4.1. Spring MVC or WebFlux?

**Spring MVC** fits REST APIs using JDBC/JPA and blocking I/O; **WebFlux** is meant for execution paths designed as non-blocking. Do not switch to reactive merely for high connection counts if you still call JDBC on the event loop. Decide based on workload, drivers, team familiarity, and load tests; MVC can still use HTTP clients to call external services.

### 4.2. Avoid Pulling Both Web Stacks Unintentionally

MVC and WebFlux starters can both appear via transitive dependencies. **Inspect the dependency graph** and choose the server architecture deliberately rather than letting the classpath decide by accident.

### 4.3. Security Is a Business Requirement, Not a "Drop-in" Starter

Adding `spring-boot-starter-security` **does not automatically configure JWT/tenant authorization**. `GET /api/orders/ord-741` must verify the bearer token and permission to read that specific order. The filter chain handles authentication/scopes, while the service/repository enforces resource-level ACLs; never trust a client-supplied `tenantId` or rely on hard-to-guess IDs.

## 5. Dependency Management and BOM: Locking a Tested Library Set

### 5.1. Why Does the BOM Matter?

Suppose a team member adds:

~~~text
spring-boot-starter-web      -> Spring MVC, Jackson, Tomcat...
spring-boot-starter-security -> Spring Security...
spring-boot-starter-data-jpa -> Spring Data, Hibernate, JDBC...
springdoc-openapi            -> Spring MVC introspection...
~~~

Libraries pull in many transitive dependencies. If you manually pin the newest Spring Framework, Security, or Jackson without verification, you can create a graph that **compiles but fails at runtime** with `NoSuchMethodError`, `ClassNotFoundException`, `LinkageError`, or altered serialization behavior.

A **BOM (Bill of Materials)** defines compatible versions for a group of dependencies. Spring Boot provides **`spring-boot-dependencies`**; when dependency management is used properly, most Spring dependencies and common libraries **need no explicit version**. Dependencies outside the BOM still require explicit versions and their own compatibility checks.

### 5.2. Illustrative Gradle Kotlin DSL Example for a Baseline

The snippet below uses **Java 21 and Spring Boot 3.5.0 as a concrete historical example**, **without claiming it is the latest or still supported at deployment time**. Before using in a real project, replace with a **currently supported patch version** verified against your JDK, plugins, and full dependency set.

~~~kotlin
// build.gradle.kts — illustrative version-pinned baseline for study
plugins {
    java
    id("org.springframework.boot") version "3.5.0"
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

dependencies {
    // Native Gradle BOM; no need to force versions on Boot starters.
    implementation(platform(
        org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES
    ))
    testImplementation(platform(
        org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES
    ))

    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}

tasks.withType<Test> {
    useJUnitPlatform()
}
~~~

**Notes:**

- Plugins are pinned; Java Toolchains pick the build/test JDK, but the **production JVM** must also match.
- The BOM manages Spring/Jackson/Hibernate/Security; in Maven, use **`spring-boot-starter-parent`** or import the BOM via `dependencyManagement`.
- Add OpenAPI generators, Flyway, and Testcontainers according to the **compatibility matrix** of your chosen Boot/DB versions; do not copy versions blindly from another tutorial.

For reproducible builds, pin the **Gradle Wrapper, dependency/plugin versions, and JDK/container image**, and use trusted repositories; never use dynamic version ranges in production.

### 5.3. Version Overrides Are an Exceptional Decision

When facing a CVE, **prefer a patched Boot/BOM release**. If an override is unavoidable, verify that the advisory actually applies, record the version/owner/expiry, inspect the dependency graph, and run regression tests; revert to the BOM once an official patch lands. In particular, never upgrade Spring Framework core or a single submodule independently while ignoring Boot/Security compatibility.

### 5.4. Inspecting the Dependency Graph

Example for a Gradle project (commands are for reference, not executed in this lesson):

~~~bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency spring-webmvc \
  --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
~~~

For Maven, equivalent commands include **`mvn dependency:tree`** and **`mvn help:effective-pom`**. Identify the **actually resolved version**, not just the version declared in a direct dependency. Watch for dependency scopes, duplicate libraries, and shaded dependencies bundled inside a vendor JAR.

## 6. Compatibility Checks Before Locking a Platform

A concise, evidence-backed decision table:

| Item | Question to Prove | Source or Test |
|---|---|---|
| Java | Is this JDK within the supported range of the chosen Boot version? | System Requirements, toolchain build, and prod smoke |
| Build | Do Gradle/Maven wrappers run with the chosen JDK and Boot plugin? | Clean CI build on standard image |
| Servlet | Are Web MVC and embedded container on the same Jakarta API line? | Dependency tree, startup + HTTP tests |
| Security | Are Spring Security and OAuth2/JWT aligned with Boot? | Token validation, tenant authz tests |
| Persistence | Do Hibernate/JPA/JDBC driver support the Java and DB server versions? | DB migration + transactional tests |
| OpenAPI | Does `springdoc` or generator support the exact Boot major/Framework? | `/v3/api-docs` + UI + schema contract tests |
| JSON | Does ObjectMapper config handle dates/times/enums/numbers and error DTOs? | Golden JSON/contract tests |
| Ops | Do base OS/arch image, TLS, agents, metrics, and tracing operate? | Staging smoke, profiling, security scans |
| Support | How long will it receive patches? Who owns updates? | Support policy, ADR, and patching plan |

**Compatibility matrices can shift across patch releases.** Official documentation from Spring Boot, Spring Framework, Spring Security, OpenAPI/driver libraries, and JDK vendors is where decisions must be confirmed; do not infer from random blog examples.

### 6.1. The `springdoc` and OpenAPI Pitfall

OpenAPI generation libraries integrate deeply with Spring MVC internals and controller discovery. A `springdoc` line suited for one Spring Boot major **is not necessarily** compatible with the next major. Symptom: the app boots, yet **`/v3/api-docs`** fails with 500 or Swagger UI refuses to open, even though `GET /api/orders` still returns 200.

Selection steps:

- Determine the actual Boot/Spring Framework version from the dependency graph.
- Read the **compatibility matrix of the intended `springdoc` version** or pick a compatible docs tool.
- Pin the exact starter artifact for **Spring MVC**, avoiding accidentally pulling the WebFlux starter.
- Protect documentation endpoints by environment/role; **Swagger UI is not API security**.
- Test OpenAPI generation and validation in CI; an opening UI is not proof of a valid contract.

When upgrading from Boot 3 to Boot 4, **do not just bump the version number** while ignoring Spring Framework, servlet stack, security, JSON, and OpenAPI changes. List all components needing synchronized upgrades and read the migration guide.

### 6.2. When Are Libraries Beyond Starters Needed?

**Add only when there is a real use case:**

- **Resilience/retry:** when calling external services, enforce timeouts, retry budgets, and circuit breakers per contract. Any resilience library must fit Spring/Java; never blindly retry side-effecting POSTs.
- **Rate limiting:** may live at gateway/application; avoid conflicting limiters tracking state independently at every layer.
- **Pagination/serialization:** prefer built-in Spring Data/Spring MVC capabilities; do not pull an entire framework just to serialize a page.
- **API validation:** use Jakarta Bean Validation, complemented by cross-field/business validation in services.
- **Security/tokens:** prefer official Spring Security libraries; avoid writing custom JWT parsers.
- **Tracing/observability:** choose instrumentation aligned with the Boot/Actuator/OpenTelemetry stack.

Evaluate each dependency on **value, complexity, security patching cadence, maintainers, license, compatibility, and replaceability**, not GitHub stars or tutorial popularity.

## 7. Verifying Choices with a REST Endpoint and Spring Security

### 7.1. HTTP Contract Must Stay Stable Across Library Upgrades

An orders API may publish:

~~~http
GET /api/orders/ord-741 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"ord-741","status":"CONFIRMED","totalAmount":350000}
~~~

When upgrading Java/Spring, **this contract must not silently drift** into an XML response, missing `totalAmount`, stringified amounts, a different status code, or bypassed permission checks. Library decisions only hold value when key HTTP behaviors remain intact.

### 7.2. Example Spring MVC Controller

Example using Java records, modern Spring MVC, and Spring Security:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record OrderView(String id, String status, long totalAmount) {}

interface AuthorizedOrders {
    // Query must constrain tenant/owner and business scope.
    OrderView findVisible(String id, String subject, String tenant);
}

@RestController
@RequestMapping("/api/orders")
class OrderReadController {
    private final AuthorizedOrders orders;

    OrderReadController(AuthorizedOrders orders) {
        this.orders = orders;
    }

    @GetMapping(path = "/{id}",
                produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderView> get(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {

        String tenant = jwt.getClaimAsString("tenant_id");
        OrderView view = orders.findVisible(
                id, jwt.getSubject(), tenant);

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(view);
    }
}
~~~

This is an **illustrative fragment**: you must implement `AuthorizedOrders`, handle missing/null tenant claims, security policy, not-found/unauthorized errors, and tests. **Do not take `tenant` from a query string** and trust it. Services must not fetch any order by ID and rely on UI checks for permissions; authorization must be enforced at the service/query layer.

### 7.3. Illustrative Resource Server Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        http
            // Only suitable when the API uses stateless bearer tokens,
            // not cookie/session authentication from a browser.
            .csrf(csrf -> csrf.disable())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> {}));

        return http.build();
    }
}
~~~

Disabling CSRF in this example is **only justified when authenticating via `Authorization` Bearer header without automatic cookies**; do not copy this into a session/cookie web app. The JWT decoder must be configured to verify signature, issuer, expiration, and **audience per API requirements**. `SCOPE_...` authority names depend on the claim/mapper in use; tests must verify the exact mapping rather than guessing.

Example issuer configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test/realms/orders
~~~

**Never embed real private signing keys or access tokens in sample configurations.** The issuer URI is an example; production needs TLS, trust/availability policies, JWT validator config, and a key rotation strategy. Security starters only provide the machinery; resource-level ACLs are defined by business logic.

### 7.4. Difference Between API Compatibility and Library Compatibility

Libraries may upgrade cleanly while the contract still breaks: serializers change date/number/enum formats, validation returns a different status, Security changes scope mapping, or ORM introduces N+1 queries. Therefore, **upgrade testing must include HTTP contract tests**, not just compilation.

## 8. Testing the Selected Stack

### 8.1. Minimum Matrix

| Layer to Test | Verification |
|---|---|
| **JDK / build** | Clean build on pinned toolchain and Gradle/Maven wrapper |
| **Startup** | `ApplicationContext` boots, health reports expected status |
| **HTTP** | Path, method, status, content type, JSON schema, headers |
| **Validation** | Missing fields, negative quantities, malformed JSON, unsupported media type |
| **Authentication** | Missing token, bad signature, expired, wrong issuer/audience |
| **Authorization** | Missing scope, cross-tenant caller, object-level ACL |
| **Persistence** | Transactions/rollbacks, migrations, pagination queries, N+1 |
| **Idempotency** | POST retry after timeout creates no duplicate resource/charge |
| **Caching** | ETag/304, `private`/`no-store`, invalidation if applicable |
| **OpenAPI** | `/v3/api-docs` generates cleanly, schema/lint/diff match runtime |
| **Operational** | Logging leaks no PII, Actuator exposure, metrics, and SLOs |

### 8.2. MockMvc: Checking HTTP and Authorization

Example test fragment with MockMvc, JUnit 5, and Spring Security Test:

~~~java
// Inside a test with mockMvc injected and AuthorizedOrders stubbed.
mockMvc.perform(get("/api/orders/ord-741")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON))
    .andExpect(jsonPath("$.id").value("ord-741"))
    .andExpect(jsonPath("$.totalAmount").value(350000));

mockMvc.perform(get("/api/orders/ord-741")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_other"))))
    .andExpect(status().isForbidden());
~~~

The fragment requires static imports from `MockMvcRequestBuilders`, Spring Security `MockMvc` request post-processors, result matchers, `SimpleGrantedAuthority`, and `MediaType`. Crucially: **test `jwt()` constructs a mock `Authentication`**, so this test proves filter/authority logic, **not that real JWT signatures/issuer/audience are verified**. Add integration tests using an actual or properly wired `JwtDecoder` with invalid tokens; verify tenant A cannot see tenant B's data using DB fixtures.

### 8.3. HTTP Contract Tests Go Beyond Happy Paths

Do not only test successful GETs: after an upgrade, test **POST 201 + Location**, retries with the same `Idempotency-Key`/payload creating no duplicate orders in DB, tokens lacking permissions, wrong content types, body limits, pagination, and error schemas. If a dependency changes a status code or drops a permission check, that is an **API regression** even if the build stays green.

## 9. Upgrading Java/Spring Without Breaking Production

Recommended process:

1. **Inventory:** record JDK, Boot, Gradle/Maven versions, dependency tree, DB driver, OpenAPI generator, runtime image, and agents.
2. **Choose target:** confirm support lifecycle, system requirements, migration guide, CVEs, and release notes for the target version.
3. **Create upgrade branch:** update Boot/BOM first, override only with justification; address Jakarta namespaces, removed APIs, auto-configuration, Security DSL, and starter names.
4. **Clean build/test:** run compilation, lint/contract tests, DB/security integration tests, load tests, and HTTP error scenarios.
5. **Production-like staging:** match Java major, OS/architecture, proxy, TLS, DB, driver, and policies; measure memory, p95/p99, N+1, and connection pools.
6. **Controlled rollout:** canary/rolling deployment, watch 4xx/5xx, latency, GC, DB waits, token failures, OpenAPI docs; keep a rollback plan ready.

**Code rollback does not always equal database rollback.** If a schema migration breaks the older version's ability to run, use an expand–migrate–contract or backward-compatible schema strategy. When upgrading Java/container images, also verify startup time, heap/GC behavior, TLS negotiation, and monitoring agents.

### 9.1. Checklist for Major Migrations

Pay special attention to **`javax` → `jakarta`** imports, Security/role/scope configuration, JSON enum/date/null handling, Hibernate dialect/transactions, OpenAPI tooling, Gradle Wrapper, and **`UnsupportedClassVersionError`/`NoSuchMethodError`** runtime errors.

In production, prefer **upgrading one controllable axis at a time** rather than changing Java major, Spring Boot major, ORM, DB engine, and all HTTP clients simultaneously and making failures hard to isolate.

## 10. Practice Exercises

**Exercise 1 — Choosing a baseline.** A new project uses PostgreSQL, REST MVC, JWT, and OpenAPI; the company supports Java 21, while an APM library has not confirmed Java 25 support. Which Java version do you pick? **Hint:** Java 21 if supported by the chosen Boot line and compatible with the APM/DB driver; do not pick Java 25 merely because it is newer. Record the evidence and review date.

**Exercise 2 — Namespace error.** After migrating from Spring Boot 2 to Boot 3, a controller imports `javax.validation.Valid` and a filter imports `javax.servlet.Filter`. **Answer:** Audit and migrate the corresponding Jakarta EE APIs to `jakarta.validation`/`jakarta.servlet`; upgrade dependent libraries, and do not rename `javax.sql` or `javax.crypto`.

**Exercise 3 — Dependency conflict.** A developer forces a newer `spring-webmvc` than managed by the Boot BOM, after which the app throws `NoSuchMethodError`. **Hint:** Inspect `dependencyInsight`/`dependency:tree`, remove the override or pick a compatible Boot patch, and run integration tests. Do not patch by forcing random extra JARs.

**Exercise 4 — API drift.** After an upgrade, the order creation endpoint shifts from `201 + Location` to `200`, even though the controller still creates the order. **Answer:** Contract regression; inspect controller/advice, restore the HTTP contract, or manage deliberate breaking changes explicitly.

**Exercise 5 — Security test.** MockMvc with `jwt()` and the right scope returns 200. Can you conclude forged tokens will be blocked in production? **Answer:** Not yet; test `jwt()` bypasses token decoding. Test `JwtDecoder`/issuer/audience/signature validation and resource-level tenant authorization.

## 11. Selection Checklist and Conclusion

- [ ] Java LTS is supported by Boot and vendor; build target matches runtime JVM?
- [ ] Spring Boot/Spring Framework/Jakarta are on one compatible line within support lifecycle?
- [ ] MVC/WebFlux chosen by workload and blocking dependencies, not mixed accidentally?
- [ ] Boot BOM used; actual resolved versions verified via dependency graph; all overrides justified?
- [ ] Drivers, migrations, OpenAPI, Security, Test, and observability compatibility verified?
- [ ] JWT validation and tenant/resource permissions tested, not just starter declared?
- [ ] API preserves status/headers/JSON/errors/authorization after upgrade?
- [ ] CI enforces clean builds, dependency/security scans, contract tests, DB tests, and canary/rollback?

**Conclusion:** Pick a **supported platform**, do not assemble the latest individual JARs. Rely on the BOM, understand Spring/Jakarta boundaries, and prove compatibility with builds, HTTP contract/security tests, and staging. An upgrade is complete only when the API still honors its contract and runs reliably.
