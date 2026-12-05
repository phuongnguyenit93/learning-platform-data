# Separating Fast Tests from Infrastructure-Dependent Integration Tests

A reliable Spring Security test suite must give developers rapid feedback when an authentication or authorization rule breaks, while still catching failures when the application connects to a database, LDAP server, OAuth2 provider, or external services. If every test spins up containers and waits on the network, pull-request feedback becomes slow and flaky. If you only run `@WithMockUser` and mock JWTs, the pipeline can stay green even though the real decoder, LDAP bind, or authorized client store is broken.

The solution is to **separate fast tests from infrastructure-dependent integration tests**, without letting that turn into **skipping integration tests**. Each group must have clear goals, execution environments, data requirements, trigger mechanisms, and mandatory merge/release criteria.

This lesson belongs to the **Test Suites and CI** chapter of the **SPRING_SECURITY_TESTING** module. The module focuses on verifying authentication, authorization, and real HTTP protection with `spring-security-test` on Servlet and Reactive applications, using MockMvc, WebTestClient, `@WithMockUser`, SecurityContext, simulated JWT/OAuth2/OIDC, and allow/deny cases. This lesson guides you through organizing those tests into **speed tiers**, configuring **JUnit 5 + Gradle**, operating **CI with two job groups**, protecting data isolation, and preventing critical tests from being silently skipped without the team knowing.

## 1. Partition by dependency boundary, not just annotation names

"Unit test", "slice test", and "integration test" describe test scope. "Fast" versus "infrastructure-dependent" classifies **runtime cost and execution dependencies**. The two classifications are related, yet do not completely overlap.

| Group | Spring Security examples | Runtime dependencies | Primary goal |
| --- | --- | --- | --- |
| **Fast — pure logic** | Testing JWT claims → authorities converter, role-mapping policy, decision functions | JUnit/Mockito, no network | Instant feedback on small logic |
| **Fast — MVC slice** | `@WebMvcTest` + MockMvc + `user()`, `jwt()`, `csrf()` | Small Spring MVC context, mock services | HTTP 200/401/403 and controller binding |
| **Fast — Reactive slice** | `@WebFluxTest` + WebTestClient + `mockUser()`, `mockJwt()` | Mock WebFlux context | Filter chain, Reactive principal, and authorization |
| **Fast — method security** | `@PreAuthorize` with Spring proxy, `StepVerifier`, and fake collaborators | Minimal Spring test context | Block business calls lacking authority |
| **Integration — JDBC/DB** | `@SpringBootTest` + PostgreSQL Testcontainers | Docker/container, migrations, DB | Access rules alongside real persisted data |
| **Integration — LDAP** | Embedded LDAP or test server, bind/search, group mapping | LDAP server, LDIF, socket/port | Real password authentication and group lookup |
| **Integration — OAuth2/OIDC/JWT** | Local HTTP mock identity provider, real JWKS/decoder, token endpoint | HTTP server, key pairs, protocol state | Verify real tokens/issuers/flows |
| **Integration — system** | App + database + queue + external sandbox | Multiple services, resource limits, network | Catch coordination and system config errors |

**Do not apply a blanket rule that "`@SpringBootTest` is always slow and `@WebMvcTest` is always fast".** An integration test using in-JVM H2 can be relatively fast; an MVC slice with a listener calling an external service can be slow and unstable. Evaluate **what resources must start, actual I/O, and the verification goal**.

A simple organization for the module is:

- **Fast suite:** requires no Docker, external LDAP, broker, cloud account, or network; verifies logic and web/method policies against simulated fixtures.
- **Infra suite:** may require Docker, an LDAP server, a test provider, a database, or external connections; provisions and cleans up its own resources.
- **External/staging suite (if present):** tests integrated systems outside the CI sandbox; runs under controlled policies and dedicated credentials, never replacing the two suites above.

## 2. Which security goals are guaranteed at each tier?

Consider an endpoint `POST /api/reports` requiring `SCOPE_reports.write` that must persist the report with the proper owner.

```mermaid
flowchart TD
    A[Code change] --> B[Fast tests]
    B --> C[MockMvc / WebTestClient / StepVerifier]
    C --> D{Role, CSRF, principal rules valid?}
    D -- No --> E[Fail fast]
    D -- Yes --> F[Infra tests]
    F --> G[DB, LDAP, JWT decoder, test OAuth2 provider]
    G --> H{Bind/token/storage/flow valid?}
    H -- No --> I[Fail integration gate]
    H -- Yes --> J[Ready for subsequent review steps]
```

| Requirement | Can the fast suite prove it? | What the infra suite must add when required |
| --- | --- | --- |
| Unauthorized user is blocked | Yes: `user()`, `mockJwt()`, `@WithMockUser` | Verify authorities are built properly from real credentials |
| Anonymous is rejected | Yes: no Authentication, assert 401/redirect | Verify real entry point and reverse proxy if applicable |
| POST has proper CSRF | Yes: `csrf()` or `mockCsrf()` per stack | Verify cookie/session/browser flow if needed |
| Principal and owner do not mix Alice/Bob | Yes: two mock principals and body assertions | Verify persistence/session/cache across real multi-request flows |
| JWT signature/issuer/audience/expiration checked | **No** when using `jwt()`/`mockJwt()` alone | Yes: token signed with test key and real decoder |
| LDAP password bind works | **No** with `@WithMockUser` | Yes: test LDAP server, user search, and bind |
| OAuth2 authorization code or OIDC callback works | **No** with `oauth2Login()`/`mockOidcLogin()` | Yes: test provider and matching HTTP flow |
| Database schema, migrations, and transactions compatible | No if repository is mocked | Yes: test database and persisted records |
| Tokens/authorized clients isolated | In-memory repository logic tests | Real service/store tests when JDBC/cache/session is used |

The most important point is **never extrapolating simulated-test results as proof for real mechanisms bypassed by the mock**.

## 3. Naming conventions, tags, and test placement

Each test type does not have to live in a separate source set. For an initial rollout, you can use JUnit 5 `@Tag` and readable naming conventions:

```text
src/test/java/.../
  ReportControllerSecurityTest.java      # fast: MVC slice
  ReportPermissionMappingTest.java       # fast: converter/logic
  ReactiveReportMethodTest.java          # fast: method security
  ReportPostgresIT.java                  # @Tag("infra")
  LdapAuthenticationIT.java              # @Tag("infra")
  JwtDecoderIntegrationIT.java           # @Tag("infra")
```

Suggested conventions:

- All tests run **by default** in the `test` task, **except** tests annotated with `@Tag("infra")`.
- Tests requiring Docker/LDAP/HTTP servers/external data carry `@Tag("infra")` at the **class level** so no method is overlooked.
- The `IT` suffix communicates intent to readers, yet **a suffix alone is insufficient** if Gradle filters by tag.
- Tests requiring a live staging system can get a separate tag such as `external`, with an explicit task/job and operating policy; never silently mix them into fast.

Example:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("infra")
class LdapAuthenticationIT {

    @Test
    void wrongPasswordIsRejectedByLdapServer() {
        // Test starts a test LDAP server or connects to the test fixture.
    }
}
```

**Review rule:** whenever a new test uses Docker, LDAP, a broker, or network APIs, the author must state which CI job runs it. A `@Tag("infra")` included by no task leaves the test sitting in the repo **never executing**.

## 4. Sample secured application for building the fast suite

We use a Servlet HTTP API with two endpoints:

- `GET /api/identity`: allows any authenticated user, returning the principal name.
- `POST /api/reports`: requires `SCOPE_reports.write`, valid CSRF, and calls the service to create a report.

This small model covers **200, 201, 401, 403, and "do not invoke business logic when denied"**.

### Controller and service contract

```java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record CreateReportRequest(String title) {}
record ReportReceipt(String id) {}

interface ReportService {
    ReportReceipt create(String title, String owner);
}

@RestController
@RequestMapping("/api")
class ReportController {
    private final ReportService reports;

    ReportController(ReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/identity")
    Map<String, String> identity(Authentication auth) {
        return Map.of("name", auth.getName());
    }

    @PostMapping("/reports")
    ResponseEntity<ReportReceipt> create(
            @RequestBody CreateReportRequest input,
            Authentication auth) {
        ReportReceipt receipt = reports.create(
            input.title(), auth.getName());
        return ResponseEntity.status(HttpStatus.CREATED).body(receipt);
    }
}
```

### Test SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ReportSecurityConfig {

    @Bean
    SecurityFilterChain reportSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/reports")
                    .hasAuthority("SCOPE_reports.write")
                .requestMatchers(HttpMethod.GET, "/api/identity")
                    .authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            // Keep CSRF enabled by default in the MVC example.
            .build();
    }
}
```

With the HTTP Basic entry point, anonymous GET typically receives **401**. A POST with an `Authentication` lacking the authority yet carrying valid CSRF receives **403** from authorization. If POST lacks CSRF, the request can also receive **403** from a different mechanism — so tests must separate the causes.

In a real project, the fast suite should use the HTTP policy declared for the application rather than inventing a permissive test config that lets tests pass while production config remains untested. If a separate test configuration is used, add an integration tier that verifies the real security config.

## 5. Fast MockMvc: full allow and deny coverage

A `@WebMvcTest` slice for the controller, importing the relevant `SecurityFilterChain` and mocking `ReportService`, needs no DB, LDAP, OAuth2 provider, or external HTTP server.

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@Tag("fast")
@WebMvcTest(ReportController.class)
@Import(ReportSecurityConfig.class)
class ReportControllerSecurityTest {

    @Autowired MockMvc mvc;
    @MockitoBean ReportService reports;

    @Test
    void anonymousRequestGets401() throws Exception {
        mvc.perform(get("/api/identity"))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(reports);
    }

    @Test
    void aliceAndBobUseTheirOwnIdentity() throws Exception {
        mvc.perform(get("/api/identity").with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("alice"));

        mvc.perform(get("/api/identity").with(user("bob")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("bob"));

        verifyNoInteractions(reports);
    }

    @Test
    void missingWriteAuthorityGets403WithoutBusinessCall()
            throws Exception {
        mvc.perform(post("/api/reports")
                .with(user("viewer").roles("VIEWER"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"Q1\"}"))
            .andExpect(status().isForbidden());

        verifyNoInteractions(reports);
    }

    @Test
    void writerCanCreateReport() throws Exception {
        when(reports.create("Q1", "writer"))
            .thenReturn(new ReportReceipt("report-101"));

        mvc.perform(post("/api/reports")
                .with(user("writer").authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.write")))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"Q1\"}"))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").value("report-101"));

        verify(reports, times(1)).create("Q1", "writer");
        verifyNoMoreInteractions(reports);
    }

    @Test
    void writerWithoutCsrfGets403() throws Exception {
        mvc.perform(post("/api/reports")
                .with(user("writer").authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.write")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"Q1\"}"))
            .andExpect(status().isForbidden());

        verifyNoInteractions(reports);
    }
}
```

This sample uses `@MockitoBean` from Spring Framework 6.2+ / Spring Boot 3.4+. On older versions, choose the compatible mock-bean annotation. Spring Boot/Spring Security components use the versions managed by the project.

**Why classify as fast?** Requests run via MockMvc with the MVC context and proper filter chain, while the service is mocked; no database/container starts and no LDAP calls happen. The test still verifies **real Spring Security HTTP authorization** at the MockMvc layer, not just a plain Java function.

**Limitation:** `user("alice")` is attached to the request by a test helper; it does not verify passwords, JWT signatures, LDAP binds, or OAuth2 login flows. Those verifications belong in the infrastructure suite when the application uses them.

## 6. Fast tests must also verify "business logic was not invoked"

Seeing `403` alone does not prove the request caused no side effects. A developer might accidentally call the service and then return `ResponseEntity.status(403)`.

Hence an important denial case needs **two assertion layers**:

```java
mvc.perform(post("/api/reports")
        .with(user("viewer").roles("VIEWER"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"title\":\"Q1\"}"))
    .andExpect(status().isForbidden());

verifyNoInteractions(reports);
```

In the fast suite, the mocked service is a clean observation boundary. In integration tests with real services, verify **database/queue state is unchanged**, or that repositories/downstream publishers are not called when denied.

Also distinguish **403 from missing authority** from **403 from missing CSRF**: always include `csrf()` when the goal is testing missing roles/scopes, and write a separate missing-CSRF test. Otherwise, the 403 test could stay green even if the authorization rule is removed.

## 7. Fast Reactive tests: WebTestClient and StepVerifier

WebFlux applications have their own stack: `SecurityWebFilterChain`, `ServerHttpSecurity`, `WebTestClient`, and the Reactive context. Never bring `HttpSecurity`/Servlet MockMvc into a Reactive application.

A fast HTTP suite can use:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

WebTestClient baseClient = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();

WebTestClient aliceClient =
    baseClient.mutateWith(mockUser("alice").roles("READER"));

WebTestClient bobClient =
    baseClient.mutateWith(mockUser("bob").roles("VIEWER"));

// Assuming GET /api/private requires ROLE_READER:
aliceClient.get().uri("/api/private")
    .exchange()
    .expectStatus().isOk();

bobClient.get().uri("/api/private")
    .exchange()
    .expectStatus().isForbidden();

baseClient.get().uri("/api/private")
    .exchange()
    .expectStatus().isUnauthorized();
```

This example assumes `applicationContext` has a controller and a `SecurityWebFilterChain` using an HTTP Basic entry point; the anonymous status code depends on the specific config. Derived clients from `mutateWith` do not mutate `baseClient`.

At the method-security layer, test the publisher directly with `StepVerifier`:

```java
import static org.springframework.security.core.context
    .ReactiveSecurityContextHolder.withAuthentication;

Authentication reader =
    UsernamePasswordAuthenticationToken.authenticated(
        "alice", null,
        List.of(new SimpleGrantedAuthority("SCOPE_reports.read")));

StepVerifier.create(
        securedReportService.read("r-1")
            .contextWrite(withAuthentication(reader)))
    .expectNext("report:r-1")
    .verifyComplete();
```

This snippet requires a Spring bean `securedReportService` proxied by `@EnableReactiveMethodSecurity` and fake collaborators returning expected values. Insufficient-authority cases should assert `AccessDeniedException` and zero business interactions. At the `StepVerifier` level, you verify **publisher signals**, not HTTP 401/403.

**Fast does not mean low-value:** it catches broken rules, wrong principals, wrong authorities, or misplaced Reactor Context immediately while editing code, without container dependencies.

## 8. Fast tests for JWT/OAuth2/OIDC and explicit limitations

In a **separate Resource Server** test (assuming the app has `GET /api/reports` requiring `SCOPE_reports.read`; this endpoint is not part of the illustrative controller in section 4), you can use:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;

mvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

In Servlet MockMvc, `jwt()` constructs a test authentication/claims object; it **does not send a signed JWT over HTTP** for a decoder to verify the signature. In WebFlux, the counterpart is `mockJwt()`.

Similarly:

- `oauth2Login()` (Servlet MockMvc) and `mockOAuth2Login()` (WebFlux) simulate a user who has **already** logged in via OAuth2.
- `oidcLogin()` and `mockOidcLogin()` simulate an OIDC principal/token claims.
- `@WithMockUser` simulates a conventionally authenticated user; it performs no LDAP/DB password authentication.

These tests belong in **fast** when the goal is business rules/authorization with a pre-built principal. However, when the goal is **signature/JWKS/issuer/audience/expiration**, **authorization code/PKCE/state**, or **LDAP password bind**, you must have integration tests running the real mechanism against test credentials/keys/providers.

A pipeline that only runs mocks and reports "OAuth2 end-to-end PASSED" overstates the verified scope.

## 9. Identifying "infrastructure-dependent" with clear criteria

Ask these questions when classifying a test:

1. Does the test require a Docker daemon or container image?
2. Does the test open an LDAP/HTTP/WireMock/simulated Keycloak server socket?
3. Does the test connect to PostgreSQL, Redis, Kafka, a broker, or a shared filesystem?
4. Does the test require health-check/migration wait times or complex seed data?
5. Does the test need a sandbox account, secret, or network outside the runner?
6. Can the test run offline with just JVM/JUnit/Mockito/a simple Spring Test context?

If a test has a **real dependency** on one or more infrastructure components with their own lifecycle, classify it under `infra` with corresponding provisioning/cleanup.

**An integration test is not necessarily an external-system test.** In-JVM embedded LDAP, in-memory H2, and a local fake identity provider are still integration tests with connections or state; they may run quite quickly. Final classification rests on **security value, stability, and measured startup cost**, not merely the word "embedded".

## 10. Infrastructure example: Spring Boot + PostgreSQL Testcontainers

Suppose the production app persists real reports to PostgreSQL. An integration test must prove that an allowed HTTP request writes the right owner, rather than returning a response from a mocked `ReportService`.

Additional dependencies (Gradle Kotlin DSL):

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.postgresql:postgresql")
}
```

With Spring Boot 3.1+, `@ServiceConnection` automatically provides connection details from Testcontainers. Skeleton test:

```java
import java.util.UUID;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Tag("infra")
@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class ReportPostgresIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired MockMvc mvc;
    @Autowired ReportRepository repository;

    @Test
    void writerCreatesRowWithCorrectOwner() throws Exception {
        String title = "ci-" + UUID.randomUUID();

        mvc.perform(post("/api/reports")
                .with(user("writer").authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.write")))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"" + title + "\"}"))
            .andExpect(status().isCreated());

        assertThat(repository.findByTitle(title))
            .isPresent()
            .get()
            .extracting(ReportEntity::getOwner)
            .isEqualTo("writer");
    }
}
```

This is a **skeleton** for an app that already has the entity, repository `ReportRepository.findByTitle(...)`, `ReportEntity.getOwner()`, real service implementation, and matching migration/schema. Those types must be defined in the real codebase; do not paste the example into a project without a repository and treat it as immediately runnable.

The goal illustrated by the skeleton: **the request is permitted by security and real data is persisted with the right owner**. However, `.with(user("writer"))` is still mock Authentication. Thus this tests **persistence + web authorization** with real PostgreSQL, **not** JWT signatures or LDAP binds. To test the real authentication mechanism, add the matching credential tests.

### Notes on container management

- `@Container` on a static field typically starts the container once per test class and stops it when the class finishes.
- Tests should use data with unique IDs; never depend on rows left over from another test.
- Never reuse a cached Spring `ApplicationContext` whose `DataSource` points to a **stopped** container. If multiple classes share a context/container, design a matching shared lifecycle or separate contexts cleanly.
- Docker unavailability **must produce a clear failure signal** if this is a mandatory gate. Avoid configurations that silently skip tests when Docker is absent.
- Never store production PostgreSQL credentials in tests. Containers must use dedicated databases and dummy data.

## 11. Infrastructure testing with LDAP, JWT, and OAuth2 providers

Not every integration test needs PostgreSQL. For example:

| Mechanism | Test infrastructure | Assertions impossible with a mock principal alone |
| --- | --- | --- |
| **LDAP** | UnboundID in-memory server or LDAP container with dedicated LDIF | Right password binds; wrong password → 401; editors group → `ROLE_EDITORS`; missing role → 403 |
| **JWT Resource Server** | RSA/EC test keys, real decoder/JWKS, or simulated HTTP issuer | Tampered signature, invalid issuer/audience, or expired token rejected before controller |
| **OAuth2 Client** | Provider stub with authorize/token endpoints | Authorization Code/PKCE/state, token exchange, right client registration |
| **OIDC Login** | Test OIDC provider with discovery/JWKS/ID Token | `iss`, `aud`, `nonce`, ID Token, and UserInfo processed through real flow |
| **Authorized-client persistence** | Real JDBC/session/cache repository | Alice's tokens/refresh tokens never leak to Bob; proper key deletion/refresh |
| **Database authorization** | PostgreSQL/Testcontainers and tenant-scoped rows | User A cannot read/write tenant B rows through real service/repository |

An HTTP LDAP test must send credentials:

```java
mvc.perform(get("/api/me")
        .with(httpBasic("alice", "alice-test-password")))
    .andExpect(status().isOk());

mvc.perform(get("/api/me")
        .with(httpBasic("alice", "wrong-password")))
    .andExpect(status().isUnauthorized());
```

With a real `LdapAuthenticationProvider` configured against the test server, `httpBasic(...)` sends credentials to the authentication filter for processing. This differs completely from `.with(user("alice"))`, which pre-populates `Authentication` on the request and skips LDAP.

For JWT, when the target is the real decoder, send `Authorization: Bearer <test-signed-token>` over HTTP (using test-owned keys/issuer) rather than substituting `jwt()` or `mockJwt()`. Tests also need **invalid signature**, **expiry**, **wrong issuer/audience**, and **rejected scope** cases depending on the system contract.

## 12. Splitting JUnit 5 tags with Gradle tasks

There are two primary approaches:

1. Keep `src/test/java`, annotate `@Tag("infra")`, and declare **two Gradle Test tasks**.
2. Create a separate `src/integrationTest/java` source set (or JVM Test Suite plugin) when dependencies/classpaths, lifecycles, or test counts differ substantially.

To start simple, use **approach 1**. In `build.gradle.kts` (Kotlin DSL), add this configuration to a project already using Java/Spring Boot plugins and JUnit Platform:

```kotlin
import org.gradle.api.tasks.testing.Test

// Default test task: runs all JUnit Jupiter tests not tagged "infra".
tasks.named<Test>("test") {
    useJUnitPlatform {
        excludeTags("infra")
    }
}

// Same test source set, running only tests with @Tag("infra").
val infraTest by tasks.registering(Test::class) {
    description = "Run security integration tests requiring infrastructure"
    group = "verification"

    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    useJUnitPlatform {
        includeTags("infra")
    }
    shouldRunAfter(tasks.named("test"))
}
```

Usage:

```bash
# Linux/macOS:
./gradlew test
./gradlew infraTest
./gradlew test infraTest

# Windows PowerShell/cmd:
gradlew.bat test
gradlew.bat infraTest
```

**How the tasks select tests:**

- Tests with no tag or tagged `fast` run in the `test` task.
- Classes with `@Tag("infra")` do not run in `test`; they run in `infraTest`.
- A class accidentally tagged both `fast` and `infra` is still excluded from `test` by `excludeTags("infra")`.
- `shouldRunAfter` **creates no task dependency**: invoking `infraTest` alone runs only infra. This is intentional so both groups can run independently.
- `infraTest` reuses the output/classpath of the `test` source set. It is not a separate source set.

**Do not treat `@Tag("infra")` as automatically enforced by CI.** If the pipeline only calls `./gradlew test`, infra tests **will not run**. CI must have a job invoking `infraTest`; when critical security features depend on it, that job must be a required pre-merge check.

## 13. Gradle/JUnit mistakes that make tests vanish from pipelines

| Mistake | Consequence | How to detect |
| --- | --- | --- |
| Adding `@Tag("infra")` without CI calling `infraTest` | Tests never execute | Inspect CI jobs and test reports |
| Naming class `*IT` without a tag | `test` may accidentally run infra | Review rule + tag or separate source set |
| Filtering fast via `includeTags("fast")` and forgetting to tag new tests | New tests are silently skipped | Run all tests by default **except infra** |
| Infra task configured with wrong classpath | Tests not discovered or missing libraries | Configure `testClassesDirs`/`classpath` from source set |
| Docker missing, tests configured to auto-skip | CI job stays green even though integration never ran | Disallow silent skips; require environment readiness |
| Task runs with zero discovered tests | Risk of false green | Check reports/counts and at least one sentinel test |
| Tests marked `@Disabled` with no deadline | Security coverage erodes | Review skipped/disabled lists in CI |
| Retrying tests until green without tracking initial failures | Masks flakiness/data races | Retain first-failure logs, triage, and fix root cause |

**A useful manual check:** create an intentionally failing infra case on a scratch branch; running `./gradlew test` must remain unaffected, while `./gradlew infraTest` must fail. Revert the test after verifying. This confirms tag filtering actually works.

If using a separate source set, use the Test Suite/Gradle plugin matching your Gradle version; do not mix Maven Failsafe/Surefire examples with Gradle and assume identical class-name selection.

## 14. CI pipeline with two quality gates

An ideal pipeline executes:

1. **Fast job** on every pull request: compiles and runs fast tests, reporting authorization bugs early.
2. **Infra job** after the fast job succeeds: starts Docker/mock services and runs infrastructure-dependent tests.
3. **Merge policy** allowing merges only when **all mandatory checks succeed**.
4. **Reports**: always archive JUnit XML, test reports, or helpful artifacts when tests fail.

Illustrative GitHub Actions template:

```yaml
name: Security test suites

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  fast:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - uses: gradle/actions/setup-gradle@v4
      - name: Fast security tests
        run: ./gradlew --no-daemon test
      - name: Store fast test results
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: fast-test-results
          path: |
            build/test-results/test
            build/reports/tests/test
          if-no-files-found: warn

  infra:
    needs: fast
    runs-on: ubuntu-latest
    timeout-minutes: 35
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - uses: gradle/actions/setup-gradle@v4
      - name: Check Docker availability
        run: docker info
      - name: Infrastructure security tests
        run: ./gradlew --no-daemon infraTest
      - name: Store infrastructure test results
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: infra-test-results
          path: |
            build/test-results/infraTest
            build/reports/tests/infraTest
          if-no-files-found: warn
```

This is a **reference** configuration for a Gradle Kotlin DSL repository with the two test tasks from the previous section; report paths must be adjusted for multi-module builds. GitHub-hosted Linux runners normally include Docker yet still check `docker info`; on self-hosted runners, provisioning Docker/services and secure permissions is a separate setup step.

**Why use `needs: fast`?** More expensive infrastructure tests start only after the fast suite passes. If optimizing total wall-clock time over compute cost, both jobs can run in parallel provided they share no state. Decide based on actual metrics.

Important: mark **both checks** as required in branch protection/rulesets if feature safety depends on both. A nightly job cannot replace a pre-merge gate if today's code change could break production authentication.

## 15. Never use production secrets to run infrastructure tests

For Testcontainers, embedded LDAP, or simulated OIDC providers, provision short-lived **fixture secrets**, test keys, and dummy data. Never use production tokens or accounts.

Rules to enforce:

- Testcontainers use isolated databases, never accidentally connecting to company databases.
- LDAP servers bind only on loopback or private test networks; use dummy DNs and dummy passwords.
- JWT tests use freshly generated test private keys or test key pairs, never logging private keys.
- OAuth2/OIDC stubs serve tests only, never accepting real user redirects/credentials.
- Never print Authorization headers, cookies, refresh tokens, passwords, or client secrets in logs/artifacts.
- For pull requests from forks, never expose sensitive secrets to untrusted code; avoid granting write permissions or release tokens to jobs running pull-request code.
- Never use `pull_request_target` to run untrusted code with privileged tokens.
- If testing against an external sandbox is unavoidable, create a least-privilege account with rotation/cleanup; isolate that job from untrusted PR flows.

A **self-contained infra suite** is usually superior to tests depending on shared staging, as it avoids waiting on environments or uncontrolled data states.

## 16. Controlling data isolation across two test suites

Moving a test to `infraTest` does not automatically make it independent. A PostgreSQL test leaving rows behind, an OAuth2 test leaving an authorized client, or an LDAP test mutating group memberships can still make the next test order-dependent.

| State type | Required isolation boundary |
| --- | --- |
| Servlet SecurityContext | Per-method `@WithMockUser` or request post-processor; clear context if set manually |
| Reactor Context | Per-subscription `contextWrite(withAuthentication(...))` |
| HTTP session | Separate sessions/cookies for Alice and Bob; no shared static session |
| Mockito stubbing | Mocks managed by Spring Test/MockitoExtension, reset properly |
| PostgreSQL | Separate database/schema or unique fixture IDs; clean up only test-owned rows |
| LDAP | Server fixture, immutable LDIF, or scoped DN reset/snapshot/cleanup |
| OAuth2 authorized client | Separate by `registrationId + principalName`, clean up each record |
| Redis/cache | Test-prefixed keys or isolated database/instance |
| Kafka/queue | Isolated topic/consumer group, track messages and clean up resources |
| Clock/token expiration | Fixed `Clock` wherever possible; avoid relying on `Thread.sleep` |

**Never wipe the entire shared database/cache** while tests run in parallel. Instead, give each test its own schema/namespace or clean up only records owned by that test. `@Transactional` on a test rolls back work in the same transaction, yet does not automatically roll back HTTP requests executing in separate transactions or external side effects like message queues.

Tests verifying principal/tenant isolation should create Alice/Bob fixtures with distinct keys; tests asserting `403` and `verifyNoInteractions(service)` can pair with assertions that the repository gained no new rows.

## 17. Security checks in CI: never test only happy paths

Minimum cases that should always live in **fast**:

| Behavior | Expectation |
| --- | --- |
| Anonymous hits protected endpoint | 401 or configured redirect |
| Authenticated lacking authority | 403 |
| Sufficient authority lacking CSRF on form/cookie API | 403 |
| Sufficient authority and valid CSRF | 2xx, accurate response |
| Alice/Bob call same endpoint | Principal/tenant properly isolated |
| Denied request | Business collaborator never invoked |

In **infra**, add cases that mocks cannot verify:

| Behavior | Expectation |
| --- | --- |
| JWT with tampered signature | Decoder rejects before business code |
| Expired JWT, wrong issuer/audience | 401/matching exception per entry point |
| Wrong LDAP password | Bind fails, no valid Authentication |
| Non-matching LDAP group | Authentication succeeds, missing authority → 403 |
| Database migrations | Schema reaches target version, queries/transactions work |
| OIDC callback with invalid nonce/issuer | Flow rejected, no logged-in session created |

Exact 401/403/redirect results depend on production configuration; what matters is that tests identify **the origin of denial** and prove sensitive data or actions do not slip through.

## 18. Test reporting, execution time, and flakiness rates

After splitting the suites, measure both **speed** and **reliability**, not just test counts:

- **Fast suite duration:** expected to stay short so developers run it often; set SLOs matching actual module size.
- **Infrastructure suite duration:** measure container/migration startup time plus test execution; optimize resource reuse prudently.
- **Flaky rate:** rate of tests failing then passing without code changes; hunt down races, timeouts, shared state, or environment contention.
- **Skipped/disabled tests:** critical JWT/LDAP/OIDC tests especially must never silently vanish.
- **Coverage by boundary:** each critical endpoint and authentication mechanism has allow, deny, and missing-credential cases.
- **First-failure artifacts:** logs, JUnit XML, screenshots/reports if any; redact secrets before uploading.

Retries are not a long-term fix. An infra test failing intermittently due to port collisions, stale LDAP data, or nondeterministic JWT expiration must be fixed at the root cause. If forced to quarantine a test, document the owner, reason, deadline, and impact on merge gates; never leave an important authorization test disabled indefinitely.

## 19. Anti-patterns that make layered testing backfire

### Moving every `@SpringBootTest` to infra

A `@SpringBootTest` using only in-memory fakes and a small context can still be fast. Measure before moving it. Conversely, a `@WebMvcTest` reaching a remote service (due to accidental component scanning or a missing mock) does not deserve to stay in fast.

### Using MockMvc `user()` to "prove real LDAP/JWT"

`user()`, `jwt()`, and `@WithMockUser` inject simulated `Authentication`; they check authorization after identity already exists. To claim "JWT signature verified" or "LDAP bind passed", a request carrying credentials/tokens must traverse the real provider/decoder.

### Running infra only nightly when it is a mandatory gate

Nightly runs are great for long tests, yet a dangerous authorization bug must be blocked **before merge** if the project relies on that integration layer. You can run a critical infra subset on PRs and the full suite on a schedule; document explicit risk acceptance for anything deferred from the merge gate.

### Auto-skipping when Docker is unavailable

Using "skip when Docker is missing" in CI leaves pipelines green even though DB connectivity was never verified. For a required integration job, an unready environment is an **infrastructure failure to surface**, not a PASSED test.

### Sharing databases, caches, and HTTP sessions

If Bob's test only passes after Alice's, or a cache-reading test picks up a token from a prior test, moving it to `infraTest` will not fix it. Use per-test-ID fixtures, cleanup, and isolated contexts/sessions.

### Merging Gradle `test` and `infraTest` without separate reports

When the same test source set runs via two different tasks, per-task reports reveal whether logic or infrastructure broke. Outputting only a single combined status without test counts/artifacts makes silent filtering drops hard to spot.

### Lowering assertion standards to make tests fast

Never strip out `verifyNoInteractions`, 401/403 cases, or distinct-account tests to shave seconds. The fast suite is built to **catch security bugs early**, not merely collect happy-path checks.

## 20. Step-by-step adoption plan in a project

If a project currently has a single `test` task mixing all test types, transition in order:

1. **Inventory real dependencies** across test classes: Mockito-only, MockMvc slice, Reactive slice, PostgreSQL, LDAP, OIDC stub, broker.
2. **Mark `@Tag("infra")`** on classes requiring infrastructure. Keep remaining tests running by default in `test`.
3. **Create the Gradle `infraTest` task** with a JUnit Platform tag filter; verify both tasks actually discover and run their intended groups.
4. **Separate fixtures and data:** use dummy credentials, random ports, isolated databases, and isolated session/tenant/authorized-client keys.
5. **Run the fast suite** locally and on every PR; fix failures early.
6. **Add the infra job** on CI runners equipped with Docker and required test servers; retain logs/results on failure.
7. **Set merge gates** on mandatory groups to protect production authentication and authorization behavior.
8. **Measure duration/flakiness**; optimize or relocate cases based on real measurements.
9. **Verify security coverage:** ensure 401/403, allow, CSRF, user isolation, and real token/password/provider tests exist at the right tiers.
10. **Do not confuse finishing the task split with finishing testing:** both groups must maintain strong assertions and run regularly.

## 21. Capstone exercise: building a two-suite CI pipeline for Spring Security

Assume an application has:

- `GET /api/reports/{id}` requiring `SCOPE_reports.read`.
- `POST /api/reports` requiring `SCOPE_reports.write` and writing to PostgreSQL.
- Users logging in via LDAP or OIDC; the API also accepts Bearer JWTs.

Complete the following steps:

1. Create fast `@WebMvcTest` cases: anonymous 401, viewer lacking authority 403, writer allowed 2xx; for POST with CSRF enabled, separate missing CSRF from missing authority.
2. Use `verifyNoInteractions(reportService)` to prove denied requests never invoke business logic.
3. Create `@WebFluxTest` if Reactive endpoints exist: use `WebTestClient.mutateWith(mockJwt())` or `mockUser()` matching security config; check 200/401/403 without an external server.
4. Create a `@Tag("infra")` test with PostgreSQL Testcontainers and real repository/service: allowed requests must persist the right owner/tenant; unauthorized requests create no row.
5. For the real authentication mechanism in use, add at least one integration test: LDAP bind with wrong password returns 401 **or** JWT with bad signature/issuer is rejected by the decoder. Do not use `@WithMockUser` as evidence for this step.
6. Add an isolation test for Alice/Bob, two sessions/tenants, or two OAuth2 authorized clients; do not share data from prior tests.
7. Configure Gradle `test` to exclude `infra` and `infraTest` to include only `infra`; run each task individually and together.
8. In CI, run both jobs and archive reports. Temporarily make one infra test fail intentionally to confirm the infra job blocks merge; then revert.
9. Re-run the suite in different test orders, watching timings and flakiness; fix fixed ports, shared DBs, or leftover caches.
10. Document in the team README: commands for fast/local runs, prerequisites for infra runs, tag conventions, where to inspect reports, and merge requirements.

**Completion criteria:** Tests are classified by dependency boundary; two Gradle tasks select the right cases; CI runs both fast and infra under appropriate gates; mocks are never used to claim real token/LDAP/provider verification; every critical security rule has allow/deny branches and checks zero unauthorized side effects; and test infrastructure uses isolated data/resources with no production credentials.

### References

- [Spring Security — Servlet Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): MockMvc, request postprocessors, security testing.
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): WebTestClient, mock JWT/OAuth2/OIDC, method security.
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): configuring Test tasks and JUnit Platform.
- [JUnit 5 — Tagging and Filtering](https://docs.junit.org/current/user-guide/#writing-tests-tagging-and-filtering): `@Tag` and include/exclude tags.
- [Testcontainers — Java](https://java.testcontainers.org/): PostgreSQL container, JUnit Jupiter lifecycle, and connections.
- [Spring Boot — Testcontainers Support](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` and test database integration.
- [GitHub Actions — Workflow Syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions): jobs, dependencies, runners, artifact steps, and permissions.
