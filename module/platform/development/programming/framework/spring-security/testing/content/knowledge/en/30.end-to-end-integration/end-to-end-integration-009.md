# Keeping a Representative Test Set to Verify Wiring Across Unit-Tested Layers

In the **End-to-End Integration** chapter of the **SPRING_SECURITY_TESTING** module, we verify real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC help exercise permitted or rejected access cases. However, **a passing unit test suite is not enough to prove those components are wired together properly when handling an HTTP request**.

For example: unit tests for `TenantGuard` confirm Alice cannot access tenant B; unit tests for `ReportService` confirm the method returns the right report; controller tests with a mocked service return `200`. All three can PASS while the real application still has bugs: missing `@EnableMethodSecurity`, calling a service bypassing the Spring proxy, picking the wrong `SecurityFilterChain`, a broken role converter, or a repository query missing a tenant filter. An integration test running from **HTTP → authentication → authorization → controller → service → database → response** catches those wiring failures.

This lesson does not recommend duplicating hundreds of unit tests into hundreds of end-to-end tests. We maintain **a small, intentional representative set for each critical boundary**, while clearly identifying their verification level: vertical integration test inside one app, real HTTP server test, or end-to-end across external services.

## 1. "Representative" Means Choosing Integration Risks, Not Picking Randomly

Imagine a multi-tenant reporting API:

```mermaid
flowchart LR
    A["HTTP client"] --> B["SecurityFilterChain"]
    B --> C["Authentication"]
    C --> D["Controller"]
    D --> E["Method security"]
    E --> F["ReportService"]
    F --> G["TenantGuard"]
    F --> H["ReportRepository"]
    G --> I["Database"]
    H --> I
    I --> J["HTTP response"]
```

Each box may already have its own unit tests. Integration tests answer different questions:

- Do real requests traverse the right security filter chain and authentication entry point?
- Is `Authentication` propagated to `@PreAuthorize` rules on the real Spring proxy?
- Are permissions evaluated with **the right principal, right tenant, and right resource ID**?
- Does the repository read/write real data, rather than a mock returning "pretty" fixtures?
- Does a rejected request leave behind any database side effects?
- Does the HTTP response return the right status/body, including `401`, `403`, and `404` branches?

A strong representative test crosses **at least one boundary not already proven by unit tests**. For instance, using `@WithMockUser` to test a policy service can be helpful, yet it does not prove HTTP Basic verified passwords; using `.with(jwt())` does not prove the JWT decoder checked signatures.

## 2. Test Layering and the Actual Boundary Verified

| Test layer | Real components | Mocked components | Bugs it can catch |
| --- | --- | --- | --- |
| Authorization/service unit test | Single class or function | Mock/stub dependencies | Conditional operators, role/scope logic, tenant rules, exception logic |
| MVC slice test (`@WebMvcTest`) | Controller, MVC, and slice-loaded filters | Service/repository usually mocked | URL mappings, serialization, certain HTTP security rules |
| **Vertical integration test** | `SecurityFilterChain`, controller, method security, service, repository, test DB | May stub only IdP/external services | Wiring, proxies, real permissions, data isolation, HTTP 200/401/403/404 |
| HTTP server integration test | Real server on random port, filter chain, and DB | May use test IdP/fake HTTP servers | Sessions/cookies, networking, serialization, client-vs-server thread behavior |
| Full end-to-end test | App + IdP/authorization server + external APIs + required infra | Minimal, depending on goal | Real redirects/login, token exchange, cross-system trust boundaries |

**Terminology:** `MockMvc` with `@SpringBootTest` and a real test database exercises the application pipeline **from incoming request down to persistence**, without opening a network port or calling a real IdP. In this lesson, we call that a **vertical integration test**, rather than equating it with full E2E across every external service.

Division of labor:

1. Unit tests cover **many input combinations and edge cases**: all claim variations, permissions, roles, tenants, and exceptions.
2. Integration tests keep **a small set of representative paths** proving the layers connect properly.
3. Full E2E is added only for trust boundaries that cannot be proven lower down: real OIDC login, introspection protocols, gateways, callbacks, or partner integrations.

## 3. Selecting a Minimum Set of Cases by Security Decision

Suppose the API has these rules:

- `GET /public/ping` is public.
- `GET /api/tenants/{tenantId}/reports/{id}` requires authentication, role `REPORT_READER`, and user membership in the requested tenant.
- `POST /api/tenants/{tenantId}/reports` applies the same policy, plus CSRF requirements per the illustrative Servlet configuration.
- Only reports belonging to the matching tenant may be read; nonexistent records return `404`.

Selected representative set:

| Case | Caller / data | Expected | Boundary verified |
| --- | --- | --- | --- |
| R1 — Public | No credentials, calling `/public/ping` | `200` | `permitAll` matcher and MVC handler |
| R2 — Anonymous | No credentials, calling protected resource | `401` | HTTP authentication entry point blocks before service |
| R3 — Authenticated, missing role | `guest` with `ROLE_GUEST` | `403` | Method security runs for real, not bypassed |
| R4 — Valid role, wrong tenant | `alice` has role but requests tenant B | `403` | Principal passed into DB-backed `TenantGuard` |
| R5 — Valid | `alice` reads tenant A report | `200` and right JSON | HTTP → security → service → repository → DB |
| R6 — Missing record | `alice` reads nonexistent ID in tenant A | `404` | Repository and exception mapping |
| R7 — Unauthorized write | `alice` creates record in tenant B, valid CSRF | `403` and zero rows inserted | Authorization blocks **before side effects** |
| R8 — Valid write | `alice` creates record in tenant A, valid CSRF | `201` and row exists | Security + business logic + DB write + response |
| R9 — ID owned by another tenant | `alice` requests tenant A with report ID from tenant B | `404`, no data leakage | Repository filters by both tenant and ID |

There is no need to multiply R4 across dozens of tenant values if `TenantGuard` already has thorough unit tests. At the integration layer, R4 simply confirms **method security actually invokes the guard with the right inputs**. This reduces duplication while retaining the power to catch wiring defects.

## 4. Preparing a Sample App Spanning Multiple Layers

The following example uses Spring Boot 3.x, Spring Security 6.x, Java 17+, JUnit 5, `spring-security-test`, Spring MVC, and JDBC. HTTP Basic is chosen to exercise a **real authentication filter** without standing up an IdP for a lesson focused on representative case selection. Afterward, we compare with JWT/OAuth2 and WebFlux.

Illustrative dependencies (Gradle Groovy, versions managed by Spring Boot BOM):

```gradle
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-web"
    implementation "org.springframework.boot:spring-boot-starter-security"
    implementation "org.springframework.boot:spring-boot-starter-jdbc"

    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.security:spring-security-test"
    testRuntimeOnly "com.h2database:h2"
}
```

Classes in sections 4–7 assume the same `example.securitytesting` package and can be placed in corresponding Java files. Tests use an in-memory H2 database **exclusively for testing**; never touch a production database. Data setup and cleanup live directly inside the test class so no extra scripts/files are needed to follow the example.

### 4.1. Data records and real repository

```java
package example.securitytesting;

public record ReportView(long id, String tenantId, String title) {}

public record NewReport(long id, String title) {}
```

These two records are DTO types; in a real Java project, place each public top-level record in its own matching Java file or organize them per project conventions.

The repository uses `JdbcTemplate` and filters by **both `id` and `tenant_id`** to prevent cross-tenant report reads:

```java
package example.securitytesting;

import java.util.Optional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class ReportRepository {

    private final JdbcTemplate jdbc;

    ReportRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    Optional<ReportView> find(long id, String tenantId) {
        return jdbc.query(
                "SELECT id, tenant_id, title FROM report_record "
                    + "WHERE id = ? AND tenant_id = ?",
                (rs, row) -> new ReportView(
                        rs.getLong("id"),
                        rs.getString("tenant_id"),
                        rs.getString("title")),
                id, tenantId).stream().findFirst();
    }

    void insert(long id, String tenantId, String title) {
        jdbc.update(
                "INSERT INTO report_record (id, tenant_id, title) "
                    + "VALUES (?, ?, ?)",
                id, tenantId, title);
    }
}
```

Having the repository filter by tenant enforces protection at the data layer, complementing method security. Never verify only the URL and then execute `SELECT ... WHERE id = ?` ignoring the tenant.

### 4.2. Guard reading real membership from the database

```java
package example.securitytesting;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component("tenantGuard")
class TenantGuard {

    private final JdbcTemplate jdbc;

    TenantGuard(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public boolean isMember(String username, String tenantId) {
        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM tenant_membership "
                    + "WHERE username = ? AND tenant_id = ?",
                Integer.class, username, tenantId);
        return count != null && count > 0;
    }
}
```

In a real product, membership may bind to an immutable `userId` instead of username, with active flags and time-based validity. What matters in tests is that **the guard uses the authenticated identity**, not a client-sent `X-User` header.

### 4.3. Real service with method security

```java
package example.securitytesting;

import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
class ReportService {

    private final ReportRepository reports;

    ReportService(ReportRepository reports) {
        this.reports = reports;
    }

    @PreAuthorize(
        "hasAuthority('ROLE_REPORT_READER') and "
        + "@tenantGuard.isMember(authentication.name, #tenantId)")
    public ReportView read(
            @P("tenantId") String tenantId, long reportId) {
        return reports.find(reportId, tenantId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "Report not found"));
    }

    @PreAuthorize(
        "hasAuthority('ROLE_REPORT_READER') and "
        + "@tenantGuard.isMember(authentication.name, #tenantId)")
    public ReportView create(
            @P("tenantId") String tenantId, NewReport request) {
        reports.insert(request.id(), tenantId, request.title());
        return new ReportView(
                request.id(), tenantId, request.title());
    }
}
```

Here `@P("tenantId")` stabilizes the expression parameter name even if the compiler omits parameter-name metadata. `@PreAuthorize` takes effect only if method security is enabled and the method is called **through the Spring bean proxy**. That is precisely the boundary a unit test invoking `new ReportService(...)` struggles to prove.

### 4.4. Controller and real security filter chain

```java
package example.securitytesting;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {

    private final ReportService reports;

    ReportController(ReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/public/ping")
    String ping() {
        return "pong";
    }

    @GetMapping("/api/tenants/{tenantId}/reports/{id}")
    ReportView find(
            @PathVariable("tenantId") String tenantId,
            @PathVariable("id") long id) {
        return reports.read(tenantId, id);
    }

    @PostMapping("/api/tenants/{tenantId}/reports")
    ResponseEntity<ReportView> create(
            @PathVariable("tenantId") String tenantId,
            @RequestBody NewReport request) {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(reports.create(tenantId, request));
    }
}
```

```java
package example.securitytesting;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class ApiSecurity {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/public/ping").permitAll()
                        .requestMatchers("/api/**").authenticated()
                        .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
                User.withUsername("alice")
                        .password("{noop}pw")
                        .roles("REPORT_READER").build(),
                User.withUsername("bob")
                        .password("{noop}pw")
                        .roles("REPORT_READER").build(),
                User.withUsername("guest")
                        .password("{noop}pw")
                        .roles("GUEST").build());
    }
}
```

Security wiring is designed in **two layers**:

- The filter chain requires valid authentication for `/api/**`, so unauthenticated requests stop at HTTP `401`.
- Method security requires both `ROLE_REPORT_READER` **and** tenant membership; logged-in users lacking permission are blocked with `403`.

For write requests, Spring Security Servlet enables CSRF by default; thus POST tests must include `csrf()` when testing role/tenant rules rather than deliberately testing missing CSRF. `{noop}` passwords and sample users are strictly for test environments—never use them in production.

## 5. An Integration Test That Genuinely Traverses All Layers

This test runs **real Spring Security, controller, service, and `JdbcTemplate`**, using in-memory H2 instead of a production database. Never mock `ReportService` or `TenantGuard`: we want to catch cases where the guard is not wired into method security.

```java
package example.securitytesting;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(
    classes = ReportFlowIT.TestApp.class,
    properties = "spring.datasource.generate-unique-name=true")
@AutoConfigureMockMvc
class ReportFlowIT {

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import({
        ApiSecurity.class,
        TenantGuard.class,
        ReportRepository.class,
        ReportService.class,
        ReportController.class
    })
    static class TestApp {}

    @Autowired
    MockMvc mvc;

    @Autowired
    JdbcTemplate jdbc;

    @BeforeEach
    void seed() {
        jdbc.execute(
            "CREATE TABLE IF NOT EXISTS tenant_membership ("
                + "username VARCHAR(80) NOT NULL, "
                + "tenant_id VARCHAR(80) NOT NULL, "
                + "PRIMARY KEY (username, tenant_id))");
        jdbc.execute(
            "CREATE TABLE IF NOT EXISTS report_record ("
                + "id BIGINT PRIMARY KEY, "
                + "tenant_id VARCHAR(80) NOT NULL, "
                + "title VARCHAR(200) NOT NULL)");

        jdbc.update("DELETE FROM report_record");
        jdbc.update("DELETE FROM tenant_membership");
        jdbc.update(
                "INSERT INTO tenant_membership(username, tenant_id) "
                    + "VALUES (?, ?)",
                "alice", "tenant-a");
        jdbc.update(
                "INSERT INTO tenant_membership(username, tenant_id) "
                    + "VALUES (?, ?)",
                "bob", "tenant-b");
        jdbc.update(
                "INSERT INTO report_record(id, tenant_id, title) "
                    + "VALUES (?, ?, ?)",
                101L, "tenant-a", "A report");
        jdbc.update(
                "INSERT INTO report_record(id, tenant_id, title) "
                    + "VALUES (?, ?, ?)",
                202L, "tenant-b", "B report");
    }

    @AfterEach
    void clean() {
        jdbc.update("DELETE FROM report_record");
        jdbc.update("DELETE FROM tenant_membership");
    }

    @Test
    void r1_publicRoute_choAnonymous() throws Exception {
        mvc.perform(get("/public/ping"))
            .andExpect(status().isOk())
            .andExpect(content().string("pong"));
    }

    @Test
    void r2_chuaDangNhap_tra401() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/reports/101"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void r3_daDangNhapNhungThieuRole_tra403() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/reports/101")
                .with(httpBasic("guest", "pw")))
            .andExpect(status().isForbidden());
    }

    @Test
    void r4_duRoleNhungSaiTenant_tra403() throws Exception {
        mvc.perform(get("/api/tenants/tenant-b/reports/202")
                .with(httpBasic("alice", "pw")))
            .andExpect(status().isForbidden());
    }

    @Test
    void r5_dungRoleDungTenant_tra200VaJson() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/reports/101")
                .with(httpBasic("alice", "pw")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(101))
            .andExpect(jsonPath("$.tenantId").value("tenant-a"))
            .andExpect(jsonPath("$.title").value("A report"));
    }

    @Test
    void r6_coQuyenNhungKhongCoBanGhi_tra404()
            throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/reports/999")
                .with(httpBasic("alice", "pw")))
            .andExpect(status().isNotFound());
    }

    @Test
    void r7_ghiSaiTenant_tra403VaKhongPhatSinhDuLieu()
            throws Exception {
        int before = countReport(303);

        mvc.perform(post("/api/tenants/tenant-b/reports")
                .with(httpBasic("alice", "pw"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"id\":303,\"title\":\"Forbidden\"}"))
            .andExpect(status().isForbidden());

        assertEquals(before, countReport(303));
    }

    @Test
    void r8_ghiHopLe_tra201VaLuuDuLieu()
            throws Exception {
        mvc.perform(post("/api/tenants/tenant-a/reports")
                .with(httpBasic("alice", "pw"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"id\":304,\"title\":\"New report\"}"))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").value(304))
            .andExpect(jsonPath("$.tenantId").value("tenant-a"));

        assertEquals(1, countReport(304));
    }

    @Test
    void r9_dungTenantNhungIdThuocTenantKhac_tra404()
            throws Exception {
        // Alice belongs to tenant-a, but report 202 belongs to tenant-b.
        // Method security allows tenant-a through; the repository must filter by tenant.
        mvc.perform(get("/api/tenants/tenant-a/reports/202")
                .with(httpBasic("alice", "pw")))
            .andExpect(status().isNotFound());
    }

    private int countReport(long id) {
        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM report_record WHERE id = ?",
                Integer.class, id);
        return count == null ? 0 : count;
    }
}
```

**Limitations of this example:** the H2 data uses fixed IDs, suitable when methods run sequentially inside an isolated test context. If running multiple tests/classes concurrently against the same database, use namespaces or isolated transactions/cleanup so tests never delete each other's fixtures. `spring.datasource.generate-unique-name=true` gives each context a unique embedded database name; it does not replace data isolation **between methods sharing a context**.

APIs like `MockMvcRequestBuilders.get/post`, `SecurityMockMvcRequestPostProcessors.httpBasic/csrf`, and `jsonPath` come from Spring Test/Spring Security Test. `@AutoConfigureMockMvc` integrates security filters by default in a matching Spring Boot context. Because the test keeps the real controller/service/guard without mocks, it can catch `@PreAuthorize` proxy bugs, bean naming mistakes, JDBC mapping issues, and `404` error translation paths.

## 6. Why Are Just These Nine Cases So Valuable?

These tests intentionally inspect **integration cut points**, rather than repeating all unit tests:

1. **R1–R2** prove public and protected routes are matched accurately. If the filter chain is missing, R2 exposes the gap.
2. **R3** shows `@EnableMethodSecurity` and the Spring proxy are genuinely engaged. If the filter chain only checks `authenticated()`, `guest` still enters the service; R3 catches it.
3. **R4** connects `authentication.name` to `TenantGuard` and membership data. A typo in bean name `tenantGuard`, SpEL `#tenantId`, or principal mapping fails the test.
4. **R5** proves the happy path runs from HTTP through the repository and returns accurate tenant JSON.
5. **R6** distinguishes an authorized user missing data from an authorization failure, preventing every error from collapsing into `403`.
6. **R7** proves a cross-tenant request inserts zero rows even with valid CSRF. This is an **invariant** check, stronger than asserting `403` alone.
7. **R8** proves the write method is wired properly, the transaction/database persists the row, and the response returns `201`.
8. **R9** verifies the repository still filters by tenant **after method security allows access**. Querying solely by ID could leak tenant B's data via a tenant-A URL.

If `ReportService` already has unit tests covering ten tenant edge cases, there is no need to add ten matching integration tests. Add another integration test only when a case traverses **a different integration mechanism**: method security, token converter, custom filter, different transaction, external API, or different exception handler.

### A useful mental mutation check

To evaluate your test suite's strength, imagine these bugs:

| Injected bug | Which test should turn red? |
| --- | --- |
| Remove `@EnableMethodSecurity` | R3, R4, R7 may let unauthorized requests through |
| Remove `.httpBasic(...)` or filter chain not applied | R2, R5, or credential-based cases |
| Replace `authentication.name` with a hardcoded username | R4 or other multi-principal tests |
| Repository drops `tenant_id` filter | R9 catches it even though `TenantGuard` passed tenant A |
| Controller calls wrong service or wrong ID | R5 or R6 |
| DB write executes before tenant check | R7 |
| Forget CSRF in POST test | R8 returns `403` even though permission logic works |

You do not need to actually modify production code to test these mutations in STEP 4. This is a test-design discipline: every test case should have a **specific regression class** it guards against.

## 7. Mock Credentials or Testing Real Authentication Mechanisms?

In `SPRING_SECURITY_TESTING`, there are multiple ways to establish identity; do not conflate their goals:

| Test approach | Runs real auth filter? | Best suited for what goal? |
| --- | --- | --- |
| `.with(user("alice"))` or `@WithMockUser` | Typically injects mock authentication into the test | Role rules, method security, principal → service mapping |
| `.with(jwt())` | Builds a mock `JwtAuthenticationToken`, skips JWT decoder | JWT claims, pre-granted scopes/authorities, tenant rules |
| `.with(opaqueToken())` | Builds a mock opaque principal, skips introspection | Authorization decisions given preset attributes/authorities |
| `.with(httpBasic("alice","pw"))` | Sends HTTP Basic header for filter to check against test `UserDetailsService` | Basic auth wiring, valid/invalid credentials, and permissions |
| Sending signed Bearer JWT via `Authorization` | Runs resource server decoder if configured | Signature, issuer/audience/exp, claim mapping, HTTP auth |
| OIDC login with fake IdP | Runs client login flow depending on integration depth | Redirects, state/nonce, code exchange, ID token validation |

This lesson's example uses real HTTP Basic to avoid external network dependencies while proving an authentication cut point. For production APIs using Bearer JWTs, include **at least one** integration test sending a test-key-signed token to the real `JwtDecoder`/resource server chain, rather than treating `.with(jwt())` as equivalent.

There is no need to test every JWT claim combination with signed tokens if validator and converter unit tests already cover them. One **valid JWT permitted** case, one **invalid signature/issuer/token returning 401** case, and one **valid token lacking authority returning 403** case usually form a solid starter set at the Bearer decoder → authorization boundary. Add cases matching actual risk policies, such as specific tenants or audiences.

## 8. Which Mocks to Keep and Which Mocks to Avoid?

An integration test does not always need to run every external system:

- **Keep real** `SecurityFilterChain`, controllers, method security, services, and repositories when the goal is verifying wiring between those layers.
- **Mock/stub at the external application boundary**, such as partner HTTP APIs, email senders, billing systems, or IdPs. Use an HTTP mock server instead of mocking the entire service if you need to verify outbound requests.
- For authorization-server scenarios, run a local IdP/test introspection endpoint or wire an appropriate decoder/introspector to test trust boundaries; never use production tokens.
- For data layers, use H2 or a matching database container. If production relies on PostgreSQL-specific SQL, row-level security, or transaction behaviors differing from H2, a small integration set backed by **PostgreSQL Testcontainers** is far more valuable than replacing everything with H2.

**Anti-pattern:** putting `@MockBean`/`@MockitoBean` on `ReportService` or `TenantGuard` in this example and claiming "tested end-to-end tenant security." Doing so prevents the test from knowing whether the guard was called properly, whether SpEL passed the right username, or whether the database enforced tenant scoping.

**Opposite anti-pattern:** spinning up every production dependency for every small test. When testing a single `hasRole` rule, MockMvc/WebTestClient with a mock principal and mocked service can suffice. Pay the integration cost only when verifying an additional risky boundary.

## 9. Isolating Data and Avoiding Flaky Tests

The representative test set must be **repeatable**, especially across full suites and CI runs:

```mermaid
flowchart LR
    A["Seed test fixtures"] --> B["Real HTTP request through app"]
    B --> C["Assert status + body"]
    C --> D["Assert DB / side effects"]
    D --> E["Clean up owned data only"]
```

In the example, `@BeforeEach` resets both tables in the **test database** and seeds memberships/records; `@AfterEach` cleans up again. Methods have zero execution-order dependencies.

Things to watch out for:

- `@Transactional` on a test does not guarantee rolling back work executed in another transaction, especially with `@SpringBootTest(webEnvironment = RANDOM_PORT)`, background executors, or `REQUIRES_NEW`.
- `@DirtiesContext` evicts the Spring context cache; it **does not automatically delete** rows already committed in external databases, Redis, or message brokers.
- Never run `DELETE FROM` on a table shared concurrently across test workers. Use separate schemas/databases, test-run IDs in fixtures, or non-parallel scheduling.
- Provide CSRF on POSTs when testing permission rules; omitting `csrf()` can return `403` before method security is ever reached.
- Never reuse a previous user's `MockHttpSession` or `SecurityContext` in an anonymous test.
- If a test emits messages or calls partner APIs, assert zero side effects on `403`, in addition to checking the database.

Do not use `Thread.sleep(...)` to wait for processing. For `Callable`, `DeferredResult`, or Reactive pipelines, use async test utilities/`StepVerifier` for deterministic synchronization.

## 10. When to Expand to a Real HTTP Server

`MockMvc` does not open a network port, so it does not verify container, proxy, cookie, or TLS properties. Another thin test layer can look like:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReportNetworkIT {
    // Use TestRestTemplate, RestClient, or a test HTTP client.
    // Read the random port; send HTTP Basic/Bearer over the real network.
    // Seed and clean up data per the SERVER's transaction; do not
    // assume a client-side test transaction rolls back server writes.
}
```

Keep very few network-level smoke tests: end-to-end token/cookie verification, redirects/callbacks, reverse proxy headers, security headers, or real servlet container behavior. You do not need to duplicate all of R1–R9 over the network if the network boundary adds no corresponding risk.

In multi-service systems, clarify what "end-to-end" includes: gateway, identity provider, API backend, database, broker, or third parties. Documentation and test names should accurately describe the real scope, avoiding claims that a `MockMvc` test proved interoperability across all production systems.

## 11. Reactive Variant: Same Strategy, Different Infrastructure

WebFlux applications use `WebTestClient`, `SecurityWebFilterChain`, and `ReactiveSecurityContextHolder`. The representative set still includes anonymous `401`, authenticated missing-authority `403`, authorized `200`, and data/side-effect checks—but **never use `MockMvc`** to test Reactor contexts.

Example checking HTTP rules with `WebTestClient` wired with WebFlux security:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();

client.get().uri("/api/reports")
    .exchange()
    .expectStatus().isUnauthorized();

client.mutateWith(mockUser("guest").roles("GUEST"))
    .get().uri("/api/reports")
    .exchange().expectStatus().isForbidden();

client.mutateWith(mockUser("alice").roles("REPORT_READER"))
    .get().uri("/api/reports")
    .exchange().expectStatus().isOk();
```

This is an **illustrative snippet**, requiring a WebFlux context with `/api/reports` and matching rules. `mockUser()` tests authorization with a mock principal; to verify HTTP Basic/Bearer authentication in Reactive, send headers to `SecurityWebFilterChain` backed by the test's real `ReactiveAuthenticationManager`/decoder.

If the repository uses R2DBC, reactive transactions and Reactor Context must be tested within that stack. JPA-style `@Transactional` does not automatically cover reactive transactions; data tests should use `R2dbcEntityTemplate`/reactive repositories, `StepVerifier`, and proper seed/cleanup strategies. Never treat a `WebTestClient` test with a mocked service as proof that an R2DBC query filtered by tenant accurately.

## 12. When Should You Add More Integration Tests?

Add a test only if a **new integration path or trust boundary** introduces failure risk:

| Change in the system | Test to add |
| --- | --- |
| Added a dedicated `SecurityFilterChain` for `/admin/**` | One permitted and one rejected test on the new chain; verify matcher/priority |
| Added a custom JWT decoder/claim converter | One real Bearer token test proving the converter is wired and fails closed |
| Added owner/tenant method security | One cross-tenant/owner test from HTTP to data and one valid test |
| Added writes, events, or messages on request success | One permitted and one rejected test proving zero side effects |
| Added OAuth2/OIDC login or introspection | One test checking critical protocol/issuer/subject against a test IdP |
| Added permission or session caching | One expiry/revocation or principal-switching test verifying state isolation |
| Added a backend database with distinct behavior | One DB integration test with the matching engine |
| Added a WebFlux chain/Reactive principal | One WebTestClient test traversing reactive security and the data layer |

If only the role-comparison logic inside `TenantGuard` changed, update unit tests first; there is no need to add ten new integration tests.

### Criteria for trimming duplicate cases

A test case can be removed from the integration layer when:

- It traverses **the exact same filter/service/repository path** as another case, varying only a value already thoroughly unit-tested.
- It adds zero new coverage of trust boundaries, authorization decisions, or side effects.
- It fails frequently due to data/network setup without helping pinpoint bugs any better.
- It pulls in heavy production dependencies when a smaller test already proves the exact same contract.

Conversely, never drop negative `401/403` cases simply because the `200` happy path passed. Negative cases are precisely what catch relaxed security settings or bypassed method security.

## 13. Misconceptions That Lead to "False-Green Integration"

**"Guard unit tests passed, so HTTP is definitely protected."** Not necessarily: the service might be called bypassing its proxy, `@EnableMethodSecurity` might be missing, or the controller might call a different method. Keep an HTTP insufficient-privilege test to prove wiring.

**"Using `@WebMvcTest` with `@MockitoBean ReportService` is end-to-end."** It never reaches the service or database. Call it an MVC slice test and add a vertical test when real data needs verification.

**"`.with(jwt())` tested real tokens."** It injects mock authentication for tests. When the goal is decoder/issuer/audience/signature checks, send a signed Bearer JWT in the request backed by a real decoder and test keys.

**"`403` alone proves there are no permission bugs."** You must verify the rejected request **did not mutate data or emit events**. If the `403` came from CSRF rather than tenant policy, status alone can hide defects.

**"Adding more integration tests is always safer."** Too many duplicate cases make suites slow, flaky, and hard to diagnose. Pick tests by new boundaries rather than combining every input.

**"`@DirtiesContext` wipes all data clean."** The context rebuilds, yet rows/queues/caches outside the context can still remain. Clean up via the system that owns the state.

**"HTTP 404 means authorization works."** A 404 can come from an unmatched handler, a missing record, or an API intentionally hiding unauthorized resources. Tests must know the expected cause and check bodies/DB where needed.

**"An H2 test reflects every production DB behavior."** PostgreSQL SQL, transaction isolation, row-level security, and constraints can differ. When those features form a security boundary, keep a small set running on the matching database engine.

**"MockMvc means the external server was tested."** MockMvc opens no network ports. For TLS, proxies, cookies, multi-app redirects, or callbacks, dedicated network/system tests are required.

## 14. Checklist for Designing a Representative Test Set

- Listed the boundaries to prove: **HTTP authentication → authorization → controller → service → repository/data**.
- Know which layers are unit-tested and avoid repeating every input combination in integration tests.
- Included at least one **unauthenticated** case, one **authenticated lacking authority** case, and one **authorized** case for critical policies.
- For tenant/owner-scoped resources, included a **valid role but wrong tenant/owner** case reaching the real policy.
- For write requests, included a rejected case asserting zero side effects; supply CSRF when isolating authorization errors.
- Included a valid case verifying JSON/body and accurate persisted reads/writes.
- Tests do not mock the very layer they claim to verify: never mock the guard when proving method security calls the guard.
- Fixture data can reset cleanly without leaking across methods/classes or CI workers; never use production credentials.
- Know clearly whether you are running an **MVC slice**, **vertical integration**, **HTTP server integration**, or **full E2E**.
- If the app uses Bearer JWT/OAuth2/OIDC, keep at least one test on the real authentication trust boundary matching system risk.
- For WebFlux, use `WebTestClient` and real reactive security/repositories when proving Reactive wiring.
- Add new tests only when **new integration risk** arises, never turning the integration suite into an expensive duplicate of the unit suite.

**Conclusion:** A small, intentional set of integration tests proves that unit-tested parts **genuinely connect properly inside an application running with Spring Security**. The set's value lies not in raw test count, but in catching authentication bypasses, missing method-security proxies, cross-tenant leaks, persistence bugs, and side effects occurring before authorization. Keep the representative set stable, escalating to HTTP server or full E2E tests only when a new boundary needs verification.
