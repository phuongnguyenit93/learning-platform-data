# Comprehensive Exercise: From Security Policy to Automated Evidence with Explicit Boundaries

## 1. Problem Statement: Proving Policies, Not Just Making Tests Pass

A development team is building an internal report-management API. Reports belong to individual users; some operations require an editor role, while others are restricted to auditors. The API exposes both public endpoints and endpoints requiring authentication. Before releasing, the team must deliver automated test evidence.

The requirement sounds simple: "Write Spring Security tests ensuring nobody can view or publish another user's report." However, a single `GET /api/reports/r-alice` returning HTTP 200 with `@WithMockUser` **does not prove** all security boundaries: ownership checks, CSRF, password verification, or JWT signatures could be missing, or unauthenticated requests might slip in through a broken matcher.

This capstone exercise belongs to the **Integrated Practice** chapter of the **SPRING_SECURITY_TESTING** module. The module scope covers verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive stacks with MockMvc, WebTestClient, `@WithMockUser`, SecurityContext, mock JWT/OAuth2/OIDC helpers, and allow/deny scenarios. This lesson focuses on building a traceable chain from **requirements → policies → tests → evidence → conclusion boundaries**.

Expected deliverables for this exercise:

1. A security requirements table with clear IDs and explicit assumptions.
2. A sample Servlet application with `SecurityFilterChain`, `@PreAuthorize`, principals, and ownership data.
3. MockMvc tests covering anonymous, valid role, wrong role, valid/wrong owner, CSRF, and HTTP Basic.
4. A JWT or OAuth2/OIDC test variant explicitly separating mocked parts from real-component integration tests.
5. A WebFlux/WebTestClient variant verifying the same mindset on Reactor.
6. A traceability table linking each requirement to its proving tests, coverage level, and remaining gaps.
7. A safe CI plan with isolated data and verifiable completion criteria.

> Guiding principle: **"Verified" may be written only when a test genuinely traverses the target component with assertions distinguishing right from wrong.** Unsupported claims must be marked "not verified", never extrapolated from HTTP 200.

## 2. Step 1 — Lock Scope and Assumptions Before Coding

Our sample app is called **Reports Workshop**. For the first iteration, choose **Servlet/MVC + HTTP Basic + session-neutral request fixtures** to see authentication, authorization, and CSRF clearly. Afterward, port the same requirements to a JWT resource server and a separate Reactive application.

### 2.1. Permitted Assumptions

- Java 17+, Spring Boot 3.x, Spring Security 6.x, JUnit Jupiter, and `spring-security-test`. Boot 4.x examples must adjust test dependencies/imports to match that version.
- Test data contains only two reports: `r-alice` owned by `alice`, `r-bob` owned by `bob`.
- Roles: `READER` reads their own reports; `EDITOR` reads and publishes their own reports; `AUDITOR` views admin audit logs.
- `/public/ping` is public; relevant `/api/**` URLs carry explicit policies rather than defaulting to open.
- Publish POSTs require a valid CSRF token in a **Servlet app using credentials a browser might send automatically**; we keep CSRF enabled here.
- HTTP Basic uses test-only usernames/passwords. `{noop}ci-only` is illustrative only and must **never** be used in production.
- The API returns 403 when an authenticated request has the wrong role or wrong owner. Real products may choose 404 to hide resource existence; update the contract and assertions accordingly if so.

### 2.2. Out of Scope for the Initial Sample App

To keep the exercise isolated, the first Servlet version **calls no real IdP, has no JWT decoder, touches no database, and launches no browser**. Those boundaries are addressed in extended exercises and later integration sections. Never claim to have tested them merely because MockMvc returned 200.

## 3. Step 2 — Express Security Policies as a Decision Table

Each row should list a **Requirement ID**, actor, resource, condition, and expected outcome. This table drives test design rather than retroactively summarizing test runs.

| ID | Request | Principal / Condition | Expected Result |
| --- | --- | --- | --- |
| SEC-01 | `GET /public/ping` | Anonymous | 200, body `pong` |
| SEC-02 | `GET /api/reports/r-alice` | No credentials | 401 per HTTP Basic entry point |
| SEC-03 | `GET /api/reports/r-alice` | Alice with `ROLE_READER` | 200; owner = Alice |
| SEC-04 | `GET /api/reports/r-alice` | Bob with `ROLE_READER` | 403; no Alice data returned |
| SEC-05 | `GET /api/reports/r-alice` | Alice with only `ROLE_GUEST` | 403 |
| SEC-06 | `POST /api/reports/r-alice/publish` | Alice with `ROLE_EDITOR`, missing CSRF | 403 |
| SEC-07 | Same POST | Alice with `ROLE_EDITOR` and valid CSRF | 200; body `published:r-alice` |
| SEC-08 | Same POST | Bob with `ROLE_EDITOR` and valid CSRF | 403 due to wrong owner |
| SEC-09 | `GET /api/admin/audit` | User without `ROLE_AUDITOR` | 403 |
| SEC-10 | `GET /api/admin/audit` | User with `ROLE_AUDITOR` | 200, body `audit-ready` |
| SEC-11 | `GET /api/reports/r-alice` | Basic Alice with right password | 200, via real authentication filter |
| SEC-12 | Same GET | Basic Alice with wrong password | 401 |

### 3.1. Brief Threat Model Explaining Why Negative Cases Exist

```mermaid
flowchart LR
    U["Untrusted caller"] --> R["HTTP request"]
    R --> A["Authentication: Basic / JWT / OIDC"]
    A --> H["HTTP authorization: role + path"]
    H --> M["Method security: owner/tenant"]
    M --> D["Report data"]
    X["Browser POST"] --> C["CSRF verification"]
    C --> H
    F["Mock user/JWT in test"] -. "Supplies post-auth identity only" .-> H
```

Key risks:

1. **Anonymous bypass:** a new endpoint is omitted from security matchers.
2. **Role bypass:** a `READER` invokes an `EDITOR` action or regular users view audit logs.
3. **IDOR/BOLA:** Bob swaps path IDs to read/publish Alice's report while logged in.
4. **CSRF:** a browser automatically attaches cookies/credentials to a state-changing request lacking an anti-CSRF token.
5. **Broken authentication:** Basic passwords, Bearer JWTs, or OAuth2 callbacks succeed with invalid credentials.
6. **State leakage:** Alice's fixture/session/cookie from an earlier test leaks into Bob's test.

Only risks 1–4 are fully tested directly by the initial Servlet model. Risk 5 requires dedicated authentication tests; risk 6 requires isolation tests and negative controls. This breakdown governs the conclusion boundaries at the end of the lesson.

## 4. Step 3 — Choosing Test Layers per Requirement

| Layer | How Invoked | What Actually Runs | What Is Mocked / Skipped |
| --- | --- | --- | --- |
| Policy unit test | Call `ReportPolicy` directly | Owner/tenant logic | HTTP filters, `SecurityContext`, and authentication |
| Method-security test | Spring-managed bean + `@WithMockUser` | `@PreAuthorize` via proxy, role/owner policy | Login, token/credential verification |
| MockMvc security test | `@SpringBootTest` + `@AutoConfigureMockMvc` + `with(user())` | Servlet security filters, CSRF, path/role, method security | Password verification of mock user |
| Basic integration test | MockMvc + `httpBasic(...)` | Basic auth filter, `UserDetailsService`/password encoder, authorization | Real TCP/TLS/browser |
| JWT resource server test | Bearer header compact JWT + real `JwtDecoder` | Signature, token validators, converter, authorization | Production issuer, remote JWKS if unconfigured |
| WebFlux security test | WebTestClient + `springSecurity()` | Security WebFilters, Reactive authorization | Credential verification when using `mockUser()`/`mockJwt()` |
| Live HTTP/E2E | Random-port server + HTTP client/browser | Embedded server, HTTP/cookies/redirects as configured | Production IdP/infrastructure if still stubbed |

**Strategy:** write many fast role/owner tests, targeted real authentication-protocol tests, and browser/remote flows matching real features. Not every unit test needs to boot a server.

## 5. Step 4 — Dependencies and Organizing Sample Code

With Gradle on Spring Boot 3.x:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Minimal classes for the Servlet scenario:

```text
src/test/java/.../workshop/
  SecurityWorkshopApp.java      // Spring Boot test application and beans
  ReportPolicy.java             // Ownership rule
  ReportsService.java           // @PreAuthorize, business logic
  ReportsController.java        // HTTP routes
  ReportsHttpSecurityIT.java    // MockMvc: role/owner/CSRF
  ReportsBasicLoginIT.java      // Basic: real passwords of test users
  ReportsMethodSecurityIT.java  // Bean/proxy: method security
```

This is a **suggested layout for the exercise**, not files to create outside this document. When implementing in a real repository, maintain consistent packages, plugins, and versions. In the snippets below, each section represents separate classes—do not paste everything into a single Java file.

## 6. Step 5 — Writing Ownership Rules and a Method-Secured Service

### 6.1. HTTP-Independent Policy

```java
import java.util.Map;
import java.util.Objects;
import org.springframework.security.core.Authentication;

final class ReportPolicy {
    private final Map<String, String> owners = Map.of(
        "r-alice", "alice",
        "r-bob", "bob");

    public boolean isOwner(String reportId, Authentication authentication) {
        return authentication != null
            && Objects.equals(owners.get(reportId),
                              authentication.getName());
    }

    String ownerOf(String reportId) {
        return owners.get(reportId);
    }
}
```

This uses **in-memory test data** with no database calls or real users. Checking ownership via `authentication.getName()` fits scenarios where username is a stable ID; OIDC products often need keys such as `issuer + subject` or mapped domain IDs. Never use unverified display names or emails as production authorization keys.

### 6.2. Service Guarded at the Business Boundary

```java
import java.util.Map;
import org.springframework.security.access.prepost.PreAuthorize;

class ReportsService {
    private final ReportPolicy policy;

    ReportsService(ReportPolicy policy) {
        this.policy = policy;
    }

    @PreAuthorize("@reportPolicy.isOwner(#p0, authentication)")
    public Map<String, String> read(String id) {
        return Map.of(
            "id", id,
            "owner", policy.ownerOf(id));
    }

    @PreAuthorize("@reportPolicy.isOwner(#p0, authentication)")
    public String publish(String id) {
        return "published:" + id;
    }
}
```

`#p0` references the first method parameter in Spring method security SpEL. This avoids depending on whether the Java compiler preserves parameter names with `-parameters`.

**Why two layers?** HTTP policy governs `READER`/`EDITOR` roles; method policy governs **access to a specific record**. Holding `ROLE_READER` should not allow reading everyone's reports just because the caller signed in.

`@PreAuthorize` applies only when Spring method-security infrastructure is active and calls go through the Spring-managed proxy. `new ReportsService(policy).read(...)` is not equivalent to calling an injected secured bean.

## 7. Step 6 — Creating the Controller and Servlet SecurityFilterChain

### 7.1. Controller for Actual Endpoints

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class ReportsController {
    private final ReportsService service;

    ReportsController(ReportsService service) {
        this.service = service;
    }

    @GetMapping("/public/ping")
    public String ping() {
        return "pong";
    }

    @GetMapping("/api/reports/{id}")
    public Map<String, String> report(@PathVariable String id) {
        return service.read(id);
    }

    @PostMapping("/api/reports/{id}/publish")
    public String publish(@PathVariable String id) {
        return service.publish(id);
    }

    @GetMapping("/api/admin/audit")
    public String audit() {
        return "audit-ready";
    }
}
```

### 7.2. Minimal Test Application with Complete Security

```java
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation
    .method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@SpringBootConfiguration
@EnableAutoConfiguration
@EnableMethodSecurity
class SecurityWorkshopApp {

    @Bean
    SecurityFilterChain httpSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/ping").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/reports/*")
                    .hasAnyRole("READER", "EDITOR")
                .requestMatchers(HttpMethod.POST,
                    "/api/reports/*/publish")
                    .hasRole("EDITOR")
                .requestMatchers("/api/admin/audit")
                    .hasRole("AUDITOR")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            // Keep default CSRF active; do not disable it in this lesson.
            .build();
    }

    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password("{noop}ci-only")
                .roles("READER", "EDITOR")
                .build(),
            User.withUsername("bob")
                .password("{noop}ci-only")
                .roles("READER")
                .build(),
            User.withUsername("auditor")
                .password("{noop}ci-only")
                .roles("AUDITOR")
                .build());
    }

    @Bean("reportPolicy")
    ReportPolicy reportPolicy() {
        return new ReportPolicy();
    }

    @Bean
    ReportsService reportsService(ReportPolicy policy) {
        return new ReportsService(policy);
    }

    @Bean
    ReportsController reportsController(ReportsService service) {
        return new ReportsController(service);
    }
}
```

Beans are declared explicitly so the exercise avoids scanning an unrelated main application. `@EnableMethodSecurity` activates `@PreAuthorize`; `httpBasic` sets an entry point returning 401 for protected endpoints; default CSRF guards POSTs.

**Security note:** `{noop}ci-only` is strictly a **test-environment shortcut**; never use NoOp password encoding in production. This sample configuration can still create HTTP sessions under Spring Security defaults, so do not call it "strictly stateless". When switching to a pure Bearer resource server, revisit `SessionCreationPolicy` and the CSRF threat model.

## 8. Step 7 — MockMvc Suite: Positive, Negative, and Owner Checks

Use `@SpringBootTest` to load HTTP security, method security, and controllers together. `@AutoConfigureMockMvc` injects a `MockMvc` wired with the application context's Servlet filters.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
    .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest(classes = SecurityWorkshopApp.class)
@AutoConfigureMockMvc
class ReportsHttpSecurityIT {

    @Autowired MockMvc mvc;

    @Test
    void sec01PublicEndpointAllowsAnonymous() throws Exception {
        mvc.perform(get("/public/ping"))
            .andExpect(status().isOk())
            .andExpect(content().string("pong"));
    }

    @Test
    void sec02ProtectedEndpointRejectsAnonymous()
            throws Exception {
        mvc.perform(get("/api/reports/r-alice"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void sec03ReaderMayReadOwnReport() throws Exception {
        mvc.perform(get("/api/reports/r-alice")
                .with(user("alice").roles("READER")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("r-alice"))
            .andExpect(jsonPath("$.owner").value("alice"));
    }

    @Test
    void sec04ReaderCannotReadOtherUsersReport()
            throws Exception {
        mvc.perform(get("/api/reports/r-alice")
                .with(user("bob").roles("READER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void sec05GuestCannotReadEvenOwnReport()
            throws Exception {
        mvc.perform(get("/api/reports/r-alice")
                .with(user("alice").roles("GUEST")))
            .andExpect(status().isForbidden());
    }

    @Test
    void sec06EditorWithoutCsrfCannotPublish()
            throws Exception {
        mvc.perform(post("/api/reports/r-alice/publish")
                .with(user("alice").roles("EDITOR")))
            .andExpect(status().isForbidden());
    }

    @Test
    void sec07EditorWithCsrfMayPublishOwnReport()
            throws Exception {
        mvc.perform(post("/api/reports/r-alice/publish")
                .with(user("alice").roles("EDITOR"))
                .with(csrf()))
            .andExpect(status().isOk())
            .andExpect(content().string("published:r-alice"));
    }

    @Test
    void sec08EditorCannotPublishAnotherUsersReport()
            throws Exception {
        mvc.perform(post("/api/reports/r-alice/publish")
                .with(user("bob").roles("EDITOR"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void sec09ReaderCannotAccessAudit() throws Exception {
        mvc.perform(get("/api/admin/audit")
                .with(user("alice").roles("READER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void sec10AuditorCanAccessAudit() throws Exception {
        mvc.perform(get("/api/admin/audit")
                .with(user("auditor").roles("AUDITOR")))
            .andExpect(status().isOk())
            .andExpect(content().string("audit-ready"));
    }
}
```

### 8.1. Why Not Assert Status Alone?

In SEC-03, asserting `$.owner = alice` guarantees the request reached the right data and fixture identity. Checking only `status().isOk()` would let an endpoint returning Bob's data with HTTP 200 pass undetected.

In SEC-04/SEC-08, non-owners must be denied **even when holding the right role**. Testing only guest 403 could let a developer forget the ownership check while every role test passes.

In SEC-06 and SEC-07, keeping the same principal and route isolates the effect of the CSRF token. If CSRF is accidentally disabled, SEC-06 catches it. Still, `with(csrf())` only injects a token into a **mock request**; it does not prove real browser cookie/header flows.

### 8.2. What These MockMvc Tests Do Not Prove

`with(user(...))` mocks `Authentication`; the methods in `ReportsHttpSecurityIT` **do not verify passwords**. Nor do they open TCP ports, run TLS, or verify JWTs/OIDC. Write the claim accurately: "Verified HTTP role, owner, and CSRF behavior under MockMvc fixtures", never "All login mechanisms are proven secure".

## 9. Step 8 — Using @WithMockUser and Proving Method Security Is Active

Some rules live at the method layer and need direct tests to catch proxy/interceptor bugs. Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.*;

@SpringBootTest(classes = SecurityWorkshopApp.class)
class ReportsMethodSecurityIT {

    @Autowired ReportsService service;

    @Test
    @WithMockUser(username = "alice", roles = "READER")
    void ownResourceIsAllowedAtServiceBoundary() {
        assertThat(service.read("r-alice"))
            .containsEntry("owner", "alice");
    }

    @Test
    @WithMockUser(username = "bob", roles = "READER")
    void otherUsersResourceIsDeniedAtServiceBoundary() {
        assertThatThrownBy(() -> service.read("r-alice"))
            .isInstanceOf(AccessDeniedException.class);
    }
}
```

`@WithMockUser` populates the test `SecurityContext` via `WithSecurityContextTestExecutionListener` inside Spring TestContext. `@EnableMethodSecurity` must be active and `service` must be a Spring-managed bean/proxy. Instantiating `new ReportsService(...)` directly skips `@PreAuthorize` proxy enforcement.

**Never claim a method test produces HTTP 403.** It observes `AccessDeniedException` from the service. HTTP 403 is produced only when that exception is handled inside the HTTP/security pipeline.

### 9.1. Policy Unit Test Independent of the Spring Context

You can test `ReportPolicy.isOwner(...)` directly with Alice/Bob `UsernamePasswordAuthenticationToken` instances. That verifies ownership comparison logic rapidly, **yet does not** prove `@PreAuthorize` invokes the policy. Unit tests and method tests provide complementary evidence.

## 10. Step 9 — Separating Real Password Authentication from Mock Users

SEC-11/SEC-12 must genuinely traverse the HTTP Basic authentication filter and test `UserDetailsService`; `httpBasic(...)` builds an `Authorization` header, unlike `with(user(...))`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
    .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest(classes = SecurityWorkshopApp.class)
@AutoConfigureMockMvc
class ReportsBasicLoginIT {

    @Autowired MockMvc mvc;

    @Test
    void sec11ValidTestPasswordIsAccepted() throws Exception {
        mvc.perform(get("/api/reports/r-alice")
                .with(httpBasic("alice", "ci-only")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.owner").value("alice"));
    }

    @Test
    void sec12WrongPasswordIsRejected() throws Exception {
        mvc.perform(get("/api/reports/r-alice")
                .with(httpBasic("alice", "wrong-password")))
            .andExpect(status().isUnauthorized());
    }
}
```

These two cases **verify HTTP Basic, password matching against the test user store, and Spring Security filters**. They still do not test production LDAP/IdPs or live TLS. If production does not use Basic, do not treat Basic tests as proof for form login/OIDC; test the real production protocol with a local IdP or test credentials.

## 11. Step 10 — Investigating 401, 403, and CSRF with Control Cases

A single HTTP status can stem from multiple causes. Maintain a diagnostic matrix to avoid fixing the wrong layer.

| Symptom | Mechanism in Scenario | Control Check to Distinguish |
| --- | --- | --- |
| Anonymous GET 401 | Basic authentication entry point | Send valid Basic credentials to same path for 200 |
| Signed-in user GET 403 | Missing HTTP role or method owner check denied | Vary **one** factor: role or owner |
| Editor POST 403 missing token | CSRF filter blocked before business logic | Send same principal, path, and body with `with(csrf())` |
| Editor POST 403 despite CSRF | Likely wrong owner or wrong role | Compare with same principal having right owner or role |
| GET 302 | Form-login entry point active in another config | Assert `Location` and target; never lump with Basic 401 |
| HTTP 200 on supposedly protected endpoint | Missing security matcher or disabled filters | Test anonymous on real URI; inspect chain |
| HTTP 404 | Unmapped URI or resource-hiding policy | Never treat a bare 404 as proof of access denied |

### 11.1. A CSRF Helper Test Is Not a Browser Test

`with(csrf())` injects a valid token for a mock request, useful for verifying security filters. To verify `CookieCsrfTokenRepository` or `HttpSessionCsrfTokenRepository` end-to-end, write a flow extracting the token from a response/cookie/session and posting it back, testing missing/invalid tokens against the app's real repository.

Never disable `csrf` just to make SEC-07 pass if the real app uses browser-auto-sent sessions/cookies. For REST resource servers accepting only Bearer headers, CSRF policy can differ, provided the threat model is explicit and test contexts are separated.

## 12. Step 11 — Testing Sessions, Cookies, and Request Isolation

Tests can pass falsely if Alice's session persists into Bob's client or a static fixture. This differs from `SecurityContextHolder` leaks on a test thread.

### 12.1. Per-Request Identity

With `with(user(...))`, each request specifies its own principal. This works well for role/owner checks since no real session needs to be created:

```java
mvc.perform(get("/api/reports/r-alice")
        .with(user("alice").roles("READER")))
    .andExpect(status().isOk());

mvc.perform(get("/api/reports/r-alice")
        .with(user("bob").roles("READER")))
    .andExpect(status().isForbidden());
```

For real login/session tests, run **login → capture session/cookie → send request → logout** inside a single `@Test`. Never store case A's `MockHttpSession` or `JSESSIONID` in a static field for reuse in case B. When security config uses `SessionCreationPolicy.STATELESS`, do not force session fixtures into tests.

### 12.2. Confirming No User Leaks from Prior Tests

With `@WithMockUser`, the listener manages test context lifecycle. Whenever calling `SecurityContextHolder.setContext(...)` or `TestSecurityContextHolder.setContext(...)` manually, clean up in `finally`/teardown. Clearing the test thread's context **does not** automatically invalidate server-side sessions or clear pooled worker threads.

An independent negative control should send a fresh anonymous request and verify the entry point, passing both when run alone and when run right after admin tests.

## 13. Step 12 — JWT Resource Server: Two Tests, Two Conclusions

Convert the app into a JWT resource server in a **separately configured test context** rather than tacking `JwtDecoder` and `oauth2ResourceServer()` onto the Servlet Basic/CSRF suite and assuming identical behavior.

### 13.1. Authorization with Mock JWTs

With a `SecurityFilterChain` configured as an OAuth2 resource server requiring `SCOPE_reports.read`:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;

mvc.perform(get("/api/reports/r-alice")
        .with(jwt()
            .jwt(token -> token.subject("alice")
                .claim("tenant_id", "tenant-a"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

Conditions for this snippet to be meaningful: matching route, resource-server security chain, controller, principal mapping, and owner checks must be wired. `jwt()` fabricates an `Authentication`, and `.authorities(...)` supplies `GrantedAuthority` directly from the fixture. It tests post-authentication scope/owner rules, **not signatures, issuers, audiences, timestamps, or production claim converters**.

### 13.2. Real Signed Tokens and Real Decoder

To prove the resource server validates tokens:

1. Generate a dedicated test RSA key pair—**never use production signing keys**.
2. Use `NimbusJwtEncoder` to sign a compact JWT with `sub`, `iss`, `aud`, `exp`, `scope`, and `jti`.
3. Wire the public key into `NimbusJwtDecoder` in the **test `ApplicationContext`**.
4. Configure issuer/timestamp validators plus an audience validator if the API checks `aud`.
5. Send the **raw header** `Authorization: Bearer <compact-jwt>` via MockMvc or a live HTTP client.
6. Assert valid authorized tokens return 200, wrong-key/issuer/expired tokens return 401, and valid tokens lacking scope return 403.

Example real request:

```java
String compactJwt = testJwtIssuer.issueSigned(
    "alice", "reports.read", "reports-api");

mvc.perform(get("/api/reports/r-alice")
        .header(HttpHeaders.AUTHORIZATION,
            "Bearer " + compactJwt))
    .andExpect(status().isOk());
```

`testJwtIssuer` is a **fixture learners build** using test signing keys and `JwtEncoder`—not a built-in Spring Security API. Here, never call `with(jwt())` or mock `JwtDecoder`, as both bypass the verification algorithm under test.

**Evidence limit:** a local public-key decoder proves JWS/validators run inside the test app, not JWKS discovery, remote key rotation, or a production IdP. If production uses `issuer-uri`/`jwk-set-uri`, add integration tests against a JWKS HTTP stub.

### 13.3. Do Not Mix Basic and JWT Security Policies

The HTTP Basic scenario in section 7 uses `ROLE_READER`/`ROLE_EDITOR`; JWT resource servers typically map scopes to `SCOPE_*`. When switching apps, explicitly update policies rather than swapping only request post-processors. An authorization failure caused by **different authority naming** does not mean the decoder is broken.

## 14. Step 13 — OAuth2/OIDC: Separating Post-Login from Authorization-Code Flow

If an app switches from Basic to OAuth2/OIDC login, MockMvc can test post-login controllers:

```java
mvc.perform(get("/profile")
        .with(oidcLogin().idToken(token ->
            token.claim("sub", "alice-subject")
                .claim("preferred_username", "alice"))))
    .andExpect(status().isOk());
```

This requires a `/profile` route and matching app config; it **mocks a logged-in `OidcUser`** without executing redirects, `state`, authorization codes, token endpoints, or ID Token signatures.

To prove the OIDC protocol, run scenarios against a test IdP/stub:

| Step | Protocol Assertion |
| --- | --- |
| Start login | 3xx with `Location` pointing to the registration's authorization endpoint |
| Authorization request | Random `state`, redirect URI, and `nonce` where applicable; PKCE per config |
| Valid callback | `code` + matching session/repository `state` accepted |
| Forged callback | Wrong/missing `state` or invalid code rejected |
| Token exchange | Client uses test credentials calling local token endpoint stub |
| ID Token | Valid signature/issuer/audience/expiry/nonce; invalid cases rejected |
| UserInfo if used | UserInfo `sub` matches ID Token; domain principal mapping works |
| Post-login/logout session | Cookie/session matches user; post-logout access denied |

Never use production accounts, OAuth2 client secrets, or refresh tokens in CI. If a project needs only a Bearer resource server with no browser login, OIDC login tests are unnecessary—mark them "not applicable".

## 15. Step 14 — WebFlux/WebTestClient: Port the Mindset, Never Copy Servlet APIs

In WebFlux, filters are `WebFilter` instances and the chain is `SecurityWebFilterChain`. Authentication travels through the **Reactor Context**, not Servlet's ThreadLocal `SecurityContextHolder`.

### 15.1. Independent Reactive Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive
    .EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveWorkshopSecurity {

    @Bean
    SecurityWebFilterChain reactiveChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/whoami").hasRole("READER")
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

WebFlux controller returning the principal name:

```java
import java.security.Principal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReactiveWhoAmIController {
    @GetMapping("/api/whoami")
    Mono<String> whoAmI(Mono<Principal> principal) {
        return principal.map(Principal::getName);
    }
}
```

These two classes belong in a **separate Reactive application context** with Spring WebFlux infrastructure. Never load Servlet `HttpSecurity`/`SecurityFilterChain` from section 7 alongside them assuming WebFlux runs servlet filters.

### 15.2. Testing with WebTestClient and springSecurity()

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

WebTestClient base = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();

base.mutateWith(mockUser("alice").roles("READER"))
    .get().uri("/api/whoami")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("alice");

base.mutateWith(mockUser("bob").roles("GUEST"))
    .get().uri("/api/whoami")
    .exchange()
    .expectStatus().isForbidden();

base.get().uri("/api/whoami")
    .exchange()
    .expectStatus().isUnauthorized();
```

`base` must be bound to an application context loading `ReactiveWorkshopSecurity` and the controller above. With a form-login entry point instead of HTTP Basic, anonymous may receive a redirect rather than 401. Start every request from the unmutated base client; **never reuse an Alice-mutated client for Bob**.

`mockUser()` and `mockJwt()` are fixtures. To test Reactive JWT signatures, use real `ReactiveJwtDecoder` with raw Bearer JWTs; to test Reactive methods directly, use `StepVerifier` with `ReactorContextTestExecutionListener` or `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))`.

## 16. Step 15 — Negative Verification via Intentional Misconfiguration

A trustworthy test suite must **catch regressions**, not just confirm the current config. Test this on a scratch branch or via mutation testing:

| Intentional Misconfiguration | Which Test Must Fail? | Why |
| --- | --- | --- |
| Change `/api/reports/*` to `permitAll()` | SEC-02, SEC-05, and negative cases | Roles/anonymous are no longer blocked |
| Remove `@EnableMethodSecurity` | SEC-04, SEC-08, or method negative tests | Owner checks skipped |
| Return `true` always from `ReportPolicy.isOwner` | SEC-04, SEC-08 | Bob reads/publishes Alice's report |
| Drop `hasRole("EDITOR")` on POST | Reader POST with CSRF (added control) | `READER` can publish wrongly |
| Disable CSRF without threat-model change | SEC-06 | Tokenless POST is no longer blocked |
| Drop or accidentally swap entry point | SEC-02 | Anonymous HTTP contract changes |
| Decoder drops issuer validator | JWT wrong-issuer test | Wrong-issuer token accepted |
| Drop audience validator | JWT wrong-audience test | Wrong-audience token accepted |
| Share session between Alice and Bob | Cross-user session regression | Wrong principal returned |
| Switch WebTestClient to security-less `bindToController` | Reactive negative tests | WebFilters no longer proven |

**Never keep broken changes in main source.** The experiment's goal is confirming tests catch the fault, then reverting and re-running the entire suite. If a critical change **causes zero failures**, log it as a **coverage gap** and add tests before declaring the requirement verified.

### 16.1. Adding a Control for "Reader with CSRF Still Cannot Publish"

```java
@Test
void readerWithValidCsrfStillCannotPublish() throws Exception {
    mvc.perform(post("/api/reports/r-alice/publish")
            .with(user("alice").roles("READER"))
            .with(csrf()))
        .andExpect(status().isForbidden());
}
```

This isolates authorization from CSRF: the token is valid yet the role remains insufficient. Include it in the production suite if SEC-07 is a critical boundary.

## 17. Step 16 — Building a Requirement-to-Evidence Traceability Table

Test reports should never read merely "12/12 passed". Link each requirement to its identity setup, test layer, and conclusion boundaries.

| Requirement | Test / Suite | Direct Evidence | Limitations |
| --- | --- | --- | --- |
| SEC-01 | `sec01PublicEndpointAllowsAnonymous` | 200 + `pong` | Unrelated to login |
| SEC-02 | `sec02ProtectedEndpointRejectsAnonymous` | Anonymous GET returns 401 | Per test HTTP Basic config |
| SEC-03 | `sec03ReaderMayReadOwnReport` | 200 + owner Alice | Authentication mocked |
| SEC-04 | `sec04ReaderCannotReadOtherUsersReport` | Bob has role yet gets 403 | DB owner mapping not tested |
| SEC-05 | `sec05GuestCannotReadEvenOwnReport` | Guest 403 | Role naming per test config |
| SEC-06 | `sec06EditorWithoutCsrfCannotPublish` | Tokenless POST returns 403 | Browser cookie flow not tested |
| SEC-07 | `sec07EditorWithCsrfMayPublishOwnReport` | POST with CSRF 200 + body | Persisted publish event not tested |
| SEC-08 | `sec08EditorCannotPublishAnotherUsersReport` | Bob with role + token gets 403 | Distributed tenant DB not tested |
| SEC-09 | `sec09ReaderCannotAccessAudit` | Reader 403 | Audit log storage not tested |
| SEC-10 | `sec10AuditorCanAccessAudit` | Auditor 200 + body | Mock principal |
| SEC-11 | `sec11ValidTestPasswordIsAccepted` | Test Basic credentials → 200 | Production IdP/LDAP not tested |
| SEC-12 | `sec12WrongPasswordIsRejected` | Wrong Basic → 401 | Test user store only |

### 17.1. Classifying Requirement Statuses

There are more than two states (PASS/FAIL). Clear reports distinguish:

- **VERIFIED:** appropriate tests actually executed with assertions and passed.
- **PARTIALLY_VERIFIED:** evidence exists for one branch, while protocol/storage/transport remains untested.
- **NOT_VERIFIED:** no test exists or it has not executed.
- **NOT_APPLICABLE:** feature/protocol is not implemented, with explicit rationale.
- **BLOCKED:** could not run due to environment or dependency issues; never mark PASS.

For example, `SEC-11` may be **VERIFIED within the scope of the Basic test user store**, while "verifying users via production IdP" stays **NOT_VERIFIED or NOT_APPLICABLE**, depending on what the real system uses.

## 18. Step 17 — Writing an Evidence Record with Explicit Boundaries

Review template for a single test:

```text
Requirement: SEC-04 / Prevent cross-user report reads
Threat: IDOR/BOLA via changing reportId in URL
Entry point: MockMvc GET /api/reports/r-alice
Fixture: with(user("bob").roles("READER"))
Real components: SecurityFilterChain, method-security proxy,
                 ReportPolicy, ReportsController
Assertions: HTTP 403; Alice's data body not returned
Result: PASS/FAIL per actual CI run
Claim supported: Authenticated Bob who does not own r-alice
                 is denied in this test setup
Not demonstrated: JWT/OIDC signatures, DB row-level access,
                  reverse proxy, live TCP/TLS, cross-service access
Follow-up: JWT decoder integration; persistence authorization test
```

**Never write "PASS" without running the tests.** In this document, code snippets represent **exercise plans and examples**, not real Gradle/JUnit execution results. Learners fill in PASS only after the runner completes and produces test reports.

Analogous template for `jwt()`:

```text
Claim: Scope authorization verified with mock JwtAuthenticationToken
Mocked: JWT decoding, signature, issuer, audience, expiry,
        and authority converter when authorities are overridden
Executed: request authorization / method security per test context
Missing proof: raw compact JWT traversing real JwtDecoder
Next test: valid JWT = 200, wrong signature/issuer = 401,
           valid JWT without scope = 403
```

### 18.1. Why "Automated" Does Not Mean "Complete"

JUnit can execute hundreds of tests automatically, yet each test checks only its own assertions. `@WithMockUser` tests can verify ownership thoroughly while skipping passwords; real signed JWT tests verify signatures while still missing CSRF/cookies/tenancy. **Always publish the scope of each piece of evidence** rather than extrapolating across untested boundaries.

## 19. Step 18 — Setting Up CI Without Calling Production

The suite should run on runners possessing zero production accounts or keys:

- MockMvc/`@WithMockUser` requires no IdP.
- HTTP Basic tests use `InMemoryUserDetailsManager` with synthetic test users/passwords.
- JWT tests sign with test RSA key pairs, and test decoders trust only the matching public key.
- OAuth2/OIDC protocol tests use local authorization server/JWKS/UserInfo stubs and test client credentials.
- Databases, Redis, OAuth2 authorized client stores, sessions, and cookie jars are isolated and cleaned up per test.
- PR runners receive no production secrets or cloud production access, and egress to production should be blocked by infrastructure **outside PR code**.
- Never write `Authorization`, `Cookie`, refresh tokens, client secrets, or private keys to logs or artifacts.

Example test-only workflow:

```yaml
name: Spring Security workshop

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  tests:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    env:
      SPRING_PROFILES_ACTIVE: ci
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Run security tests
        run: ./gradlew --no-daemon test
```

This is an **illustrative workflow skeleton**; it does not create a network sandbox or enforce egress blocking by itself. For high supply-chain assurance, pin actions to reviewed commit SHAs, harden runners, and avoid exposing deploy/production secrets to untrusted PR code.

### 19.1. What Should CI Output Attach?

1. JUnit XML/HTML reports (or equivalent dashboard) showing executed test counts.
2. List of requirements, linked test groups, and configuration version.
3. Any skipped, flaky, or quarantined tests—never folded into PASS.
4. Environment metadata: Servlet/Reactive stack, Spring Boot/Security versions, tested authentication types.
5. Known gaps: remote JWKS, OIDC callbacks, browser sessions/cookies, real TLS/IdP, persisted ownership store.
6. Links to tested code/rule changes and approving reviewers.

A "green build" missing these details is insufficient to prove all security policies were verified.

## 20. Step 19 — Resolving Failures and False Positives at the Right Layer

| Issue | Likely Cause | Resolution |
| --- | --- | --- |
| `@WithMockUser` sees no user | Missing Spring TestContext/listener or wrong setup lifecycle | Check `WithSecurityContextTestExecutionListener`, `@SpringBootTest` |
| MockMvc returns 200 even for anonymous | Filter chain bypassed, wrong `permitAll`, or wrong matcher | Keep `@AutoConfigureMockMvc` with filters; add negative GET |
| Owner policy fails to run | Missing `@EnableMethodSecurity` or raw service call | Inject Spring bean; Bob reading Alice must return 403 |
| Valid role yet 403 | `ROLE_*`/`SCOPE_*` mismatches policy or missing CSRF | Inspect authorities, HTTP method, and CSRF |
| POST with CSRF still 403 | Wrong owner/role, different route, or different token repo | Vary **one** condition at a time |
| Mock JWT still returns 200 when expired | `jwt()` bypasses decoder | Send raw signed Bearer token to real decoder |
| Basic test returns 401 with right password | User store/password encoder/chain not loaded | Check test credentials and Basic config |
| WebTestClient anonymous GET returns 200 | `springSecurity()` not applied or route `permitAll` | Bind application context + negative test |
| Fails only when running full suite | Static session/client, TestContext cache, thread-local leak | Per-test fixtures, cleanup, randomize order |
| HTTP status differs between MockMvc and live | Redirects/CSRF/sessions/real servlet container | Document exact test type and configuration |
| CI fails when production IdP loses connectivity | Tests not isolated from external dependencies | Use mocks/stubs or dedicated integration environments |

### 20.1. A Valuable Debugging Principle

**Change only one condition per control test.** For example:

- Same Alice/owner, toggle CSRF missing vs. present → isolates CSRF.
- Same request/CSRF, swap `EDITOR` to `READER` → isolates role.
- Same role, swap Alice to Bob → isolates owner.
- Same compact JWT and claims, swap signing key → isolates signature.
- Same token/signature, swap `iss` → isolates issuer validation.

Changing role, path, session, and token simultaneously obscures status changes and weakens evidence.

## 21. Step 20 — Limitations That Must Be Stated Even When All Tests Pass

A complete test suite built around this lesson must still state its boundaries:

**1. Mock Authentication:** `@WithMockUser`, `with(user())`, `jwt()`, and `mockJwt()` perform no credential verification.

**2. Real Data Authorization:** `ReportPolicy` uses an in-memory `Map`, not testing database row-level security, caching, or production multi-tenant stores.

**3. Browser/CSRF:** `with(csrf())` does not prove browsers receive/return token cookies properly, enforce `SameSite`/`Secure`/`HttpOnly`, or maintain session fixation protection.

**4. OIDC/OAuth2 Protocols:** mock logins do not test `state`, PKCE, `nonce`, token endpoints, ID Token signatures, or UserInfo.

**5. JWT/JWKS:** local-key decoder tests do not test JWKS fetching/caching/rotation or production trusted issuer configuration.

**6. Reactive vs. Servlet:** MockMvc tests do not prove `SecurityWebFilterChain`; WebTestClient tests do not prove Servlet filter behavior.

**7. Operations:** MockMvc opens no real socket, so it does not test TLS, reverse proxies, CDNs, browser cookie quirks, or production infrastructure.

**8. Test coverage:** even with 100% coverage for SEC-01 through SEC-12, endpoints or features outside the policy table remain uncovered. Add requirements before declaring "the system is secure".

Stating limitations does not diminish evidence—it tells readers precisely where follow-up testing belongs.

## 22. Extension Exercises by Learner Track

### Exercise A — Real Database in the Test Environment

Replace the `Map` with a repository querying by report ID/owner using Testcontainers or a CI-dedicated database. Add Alice/Bob cross-owner tests on persisted records, missing-record tests, and transaction/caching checks. Ensure rollback/cleanup covers cross-thread requests where needed; never assume `@Transactional` on the test thread clears Redis or external services.

### Exercise B — OAuth2 Resource Server with Real JWTs

Build a dedicated Spring Boot resource-server context with `NimbusJwtEncoder` + `NimbusJwtDecoder` trusting a test key. Add a 200/401/403 matrix and an explicit audience validator. Record evidence for signature/issuer/expiry while noting remote JWKS is untested. Add a JWKS HTTP stub when testing `kid` and key rotation.

### Exercise C — OAuth2/OIDC Login via IdP Stub

Test redirects, `state`, `nonce`, PKCE (where applicable), token exchange, UserInfo, and sessions. Contrast with post-login-only `oidcLogin()`. Isolate every principal, session cookie, and OAuth2 authorized client per test.

### Exercise D — Full Reactive WebFlux Methods

Write a `Mono<Report>` service guarded by `@EnableReactiveMethodSecurity` and `@PreAuthorize`. Use `@WithMockUser` + `ReactorContextTestExecutionListener` with `StepVerifier` for authorized/unauthorized users, and `WebTestClient` for HTTP 401/403. Never cache user-dependent publishers at application scope.

### Exercise E — Browser Login/Session/Cookies

Add form login or OIDC login per product design. Issue an initial request to capture session/cookies and CSRF token, complete login, call protected endpoints, logout, and replay old cookies. Assert redirects, `Set-Cookie`, and cookie flags per policy. Run all session-dependent steps inside **one** self-contained test.

### Exercise F — Mutation Testing

Temporarily remove the ownership check or CSRF, run the suite, and record which tests fail. If none fail, update the traceability matrix and add negative tests. Revert to clean code before merging.

## 23. Grading Rubric and Completion Criteria

| Criterion | Suggested Weight | Required Evidence |
| --- | ---: | --- |
| Policy and threat model | 15% | SEC-01..SEC-12 table, assumptions, and boundaries |
| Servlet authn/authz | 25% | MockMvc 200/401/403, valid roles and ownership |
| CSRF and negative controls | 15% | POST without/with token; role/owner control pairs |
| Method security + proxy | 10% | `@PreAuthorize` active through Spring bean; wrong owner blocked |
| Mock vs. protocol distinction | 10% | Accurate log of mocked parts vs. needed real tests |
| Reactive or JWT/OIDC extension | 10% | WebTestClient or signed JWT/IdP stub tests per choice |
| Traceability, limits, and CI | 15% | Requirement→test→evidence→known limitations; isolated CI tests |

### 23.1. Minimum Criteria to Pass

- Includes **at least one** anonymous 200 endpoint and one protected endpoint rejecting anonymous callers.
- Includes both **allowed** and **denied** role tests rather than happy paths alone.
- Includes a **same role, different owner** denial proving ownership enforcement.
- Includes a **missing-CSRF** blocked POST and a **valid-CSRF** allowed POST in the matching Servlet scenario.
- Includes non-mock password or token authentication tests **if** claiming credential verification was tested.
- Documents the boundary between mocked `spring-security-test` steps and real-component protocol tests.
- Provides a traceability table mapping requirements to tests and actual run results—never mark PASS from unexecuted examples.
- Tests pass independently in isolation and across the full suite, using zero production secrets, accounts, or services.

**Incomplete** if the suite has only 200 tests without negative controls, or claims "JWT/OIDC verified" when tests used only `jwt()`/`oidcLogin()`.

## 24. Summary: Turning Policies into Auditable Evidence

The entire exercise follows a repeatable pipeline:

```mermaid
flowchart LR
    A["Requirements + threat model"] --> B["Policy table SEC-*"]
    B --> C["SecurityFilterChain + Method security"]
    C --> D["MockMvc/WebTestClient + protocol tests"]
    D --> E["Positive + negative assertions"]
    E --> F["JUnit/CI evidence"]
    F --> G["Traceability + known limitations"]
    G -. "Coverage gap" .-> B
```

The difference between "having tests" and "having trustworthy evidence" lies in **conclusion boundaries**. A MockMvc request with a mock user proves owner-based authorization thoroughly without pretending to verify passwords. A real JWT decoder test proves signatures without pretending to cover browser OIDC flows. When every requirement pairs positive evidence, negative controls, and explicit limitations, a team can decide accurately what is ready to ship and what still needs testing.

## 25. References

- [Spring Security — Servlet Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): test infrastructure and security verification modes.
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): `springSecurity()` and wiring MockMvc to the filter chain.
- [Spring Security — MockMvc Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html): `with(user(...))`, `@WithMockUser`, and SecurityContext.
- [Spring Security — MockMvc CSRF](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): testing CSRF tokens on Servlet.
- [Spring Security — MockMvc HTTP Basic](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/http-basic.html): building Basic credential requests for filter authentication.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, and proxies.
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser` and test listeners.
- [Spring Security — Testing OAuth2 (Servlet)](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `jwt()`, `oauth2Login()`, `oidcLogin()`, and fixture limits.
- [Spring Security — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): `JwtDecoder`, signatures, issuer/expiry, and authority conversion.
- [Spring Security — OAuth2 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): authorization-code protocol, callbacks, and OIDC integration.
- [Spring Security — Testing WebFlux Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `WebTestClient`, `springSecurity()`.
- [Spring Security — Reactive Method Security Testing](https://docs.spring.io/spring-security/reference/reactive/test/method.html): Reactor Context, `@WithMockUser`, `StepVerifier`.
- [Spring Security — Testing Reactive OAuth2](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()` and mock OAuth2/OIDC.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): Spring Boot Test, MockMvc, application contexts, and test slices.
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html): lifecycle, listeners, and context reuse.
- [OWASP — API Security Top 10 / Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): testing object ownership/IDOR.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier` for Reactive publishers.
