# Do Not Update Expected Results Just to Mask an Unintended Policy Change

After upgrading Spring Boot or Spring Security, a test that previously expected `403 Forbidden` can suddenly receive `200 OK`. Someone may immediately change `andExpect(status().isForbidden())` to `andExpect(status().isOk())` so the CI pipeline turns green again. Yet for software handling private data, editing the expected outcome that way can **turn an authorization bug into officially accepted behavior**.

The opposite scenario is equally dangerous: a test that previously let a valid user read a resource now returns `401` or `403`; the team updates the assertion to match the new response without investigating why. The result is an unintentionally locked-out feature, or a security layer shifted so much that tests no longer pass through real authentication.

This lesson belongs to the **Migration and Upgrades** chapter of the **SPRING_SECURITY_TESTING** module. The module focuses on verifying authentication, authorization, and real HTTP protection with `spring-security-test` on Servlet and Reactive apps. Learners use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, simulated JWT/OAuth2/OIDC, and allow/deny cases. This lesson centers on **preserving the meaning of security tests when frameworks change**, distinguishing regressions from approved policy changes, and never using expected-result edits to hide a vulnerability.

> **Foundational rule:** A security test is a *verified contract*, not a mirror of current behavior. When actual diverges from expected after an upgrade, establish the **intended contract** using independent evidence, then fix configuration, code, or tests accordingly. Never treat the current response as truth merely because it made CI red.

## 1. Distinguishing observed behavior from approved policy

In ordinary testing, we have:

```text
Input → Application under test → Actual result
                                   |
                                compare
                                   |
                            Expected result
```

For security, **the expected result must come from an agreed-upon policy**: who may do what, on which resource, under what authentication and context conditions.

Examples:

| Scenario | Agreed-upon policy | Expected |
|---|---|---|
| Uncredentialed call to private API | Authentication required | `401` |
| Valid JWT lacking `reports.read` | Cannot read reports | `403` |
| Valid JWT with scope, but Alice requests Bob's report | Cannot bypass ownership | `403` or `404` per contract |
| Valid JWT, matching scope and owner | Allowed to read report | `200` with right content |
| JWT with bad signature/issuer/audience | Reject token | `401` |
| Valid user sends write operation missing CSRF in cookie/session app | Block request lacking CSRF | Typically `403` |
| Admin operates on data outside allowed tenant | Cannot cross tenant boundary | Deny per contract |

Status is only part of the outcome. For denied requests, also verify **no data leakage and no unauthorized side effects**. For allowed requests, verify the exact identity and resource so an endpoint never returns `200` containing someone else's data.

### 1.1. A failing test can be a good signal

When a framework change shifts an unauthorized access test from `403` to `200`, the red test is doing its job as an alarm. Changing the expectation to `200` silences that alarm. Ask:

1. Was there an approved policy change permitting that behavior?
2. Does the endpoint still traverse the right `SecurityFilterChain`/`SecurityWebFilterChain`?
3. Are JWT authorities mapped properly?
4. Do matchers still match the URL, HTTP method, and dispatcher type?
5. Is method-level authorization still active?
6. Is the test bypassing filters via a different client setup?
7. Does the `200` response truly come from the protected resource or a mock endpoint?

Without an explicit policy decision, **keep the existing security assertion** and investigate.

### 1.2. "Framework changed defaults" does not mean "product is allowed to change policy"

Spring Security may change DSL APIs, `SecurityContext` persistence, matcher selection, or default-configured components across generations. A technical change does not automatically grant new business permissions to users. During migration, the project's duty is **re-expressing the same policy** in the new configuration, or documenting an intentional policy change.

## 2. Three cases when expected and actual diverge

```mermaid
flowchart TD
    A["Security test red after upgrade"] --> B{"Was policy change approved?"}
    B -->|No| C["Keep old expectation"]
    C --> D["Investigate chain, matcher, auth, context"]
    D --> E["Fix broken implementation/config/test harness"]
    E --> F["Rerun positive + negative controls"]
    B -->|Yes| G["Review policy change, risk, migration notes"]
    G --> H["Update implementation, tests, and docs together"]
    H --> F
    B -->|Unclear| I["Do not edit expected unilaterally"]
    I --> J["Escalate to owner decision; keep regression failing"]
    J --> B
```

**Case A — Unintended regression:** An unauthorized user suddenly gets `200`. Fix code/configuration to restore the contract. Do not change expectations.

**Case B — Policy intentionally changed:** For instance, product shifts from "owner-only read" to "owner or auditor may read," with risk assessment and approval. Update implementation, tests, documentation, and migration notes **as an explicit policy change**.

**Case C — Test was wrong beforehand:** An old test may have expected the wrong thing or relied on non-contract implementation details. Updating expectations is allowed after evidence and review, yet **never** cite "framework upgrade" to skip proving why.

### 2.1. An expectation change needs an independent source

Valid sources include:

- Approved authorization/tenant rules.
- Product requirements or security acceptance criteria.
- Client-agreed API contracts.
- Architecture decision records (ADRs) documenting risk and rollback plans.
- Pre-upgrade test history and endpoint behavior used as supporting evidence.
- Reviews from the feature owner and security owner.

Never use "the actual status the framework currently returns" alone as justification to change expectations.

## 3. Anti-pattern: editing assertions to match the response

**Before upgrade:**

```java
@Test
void aliceCannotReadBobsReport() throws Exception {
    mvc.perform(get("/api/reports/{id}", bobReportId)
            .with(jwt()
                .jwt(j -> j.subject("alice"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_reports.read"))))
        .andExpect(status().isForbidden());
}
```

**After upgrade, the test receives `200` — wrong "fix":**

```java
// ANTI-PATTERN: merely changing expected result to match broken behavior.
mvc.perform(get("/api/reports/{id}", bobReportId)
        .with(jwt()
            .jwt(j -> j.subject("alice"))
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

This test passes, yet Bob's report ownership has been broken. A reviewer glancing at a single-line `isForbidden()` → `isOk()` diff might miss that it **expanded access permissions**.

**Proper handling:**

1. Keep the negative Alice/Bob test.
2. Check that the positive control where Bob reads his own report still returns `200`.
3. Record actual response, principal, authorities, and selected filter chain, **without logging raw tokens**.
4. Locate where ownership is checked: service, method security, repository query, or HTTP authorization.
5. Fix the bypassed ownership check.
6. Add an assertion that the response body never contains Bob's data when denied.
7. Run tests across both Servlet and Reactive when the product supports both stacks.
8. Update expectations only when backed by an approved policy decision.

### 3.1. Reverse counter-example

If a valid test previously returned `200` and now returns `403`, do not rush to change it to `isForbidden()` to "accept stricter security." Check whether a POST lacks a CSRF token, a JWT converter dropped a scope, a matcher grew too broad, context failed to persist, or a new chain blocked it wrongly. **Over-denial is also a functional regression.**

## 4. Build a "security contract" before upgrading

Before changing dependencies or frameworks, lock down an expectation matrix with explicit owners. Suppose a reporting app uses an OAuth2 Resource Server requiring `SCOPE_reports.read`:

| ID | Principal | Credential | Resource | Other condition | Expected |
|---|---|---|---|---|---|
| P01 | Alice | Valid JWT, read scope | Alice's report | Matching owner | `200` |
| P02 | Alice | Valid JWT, read scope | Bob's report | Wrong owner | `403` |
| P03 | Alice | Valid JWT, no read scope | Alice's report | Missing authority | `403` |
| P04 | Anonymous | No token | Alice's report | Unauthenticated | `401` |
| P05 | Alice | Bad-signature JWT | Alice's report | Invalid token | `401` |
| P06 | Alice | Wrong-audience JWT | Alice's report | Token not meant for API | `401` |
| P07 | Alice | Expired JWT | Alice's report | Expired | `401` |
| P08 | Bob | Valid JWT, read scope | Bob's report | Matching owner | `200` |
| P09 | Alice | Valid JWT, approve scope | Bob's POST approve | Wrong owner | Denied, DB unchanged |
| P10 | Alice | Valid JWT, approve scope | Alice's POST approve | Matching owner | Succeeds, right event |
| P11 | Alice | Valid login session | POST requiring CSRF | Missing CSRF | `403` |
| P12 | Alice | Valid login session | POST with valid CSRF | Sufficient permission | Succeeds |
| P13 | Tenant A | Valid JWT | Tenant B data | Wrong tenant | No cross-tenant access |
| P14 | Alice | Valid JWT | Undeclared endpoint | Fallback matcher | Denied, not open-by-default |

Do not force these hypothetical statuses onto every product; they are an **illustrative contract**. For example, `403` vs `404` when unauthorized to view an object must follow your resource-hiding policy. Cases must be recorded before migration, not rewritten after seeing actual outputs.

### 4.1. Positive controls are mandatory

If you only test `403`, a security chain blocking **every** request also turns the suite green. Therefore every denial group needs a positive control on the same URL/conditions where valid access succeeds.

Examples:
- Alice reading Bob gets `403`, and Bob reading Bob gets `200`.
- Missing scope gets `403`, and having scope gets `200`.
- Bad-signature JWT gets `401`, and properly signed JWT gets `200`.
- Missing CSRF gets `403`, and valid CSRF with the same principal/URL succeeds.
- Tenant A cannot read Tenant B, yet reads Tenant A resources.

This pairing identifies **which mechanism is actually under test**, not just a coincidental status code.

## 5. Safe behavioral snapshots before migration

A helpful baseline approach includes:

1. Writing security tests with **policy-expressing names**: `aliceCannotReadBobsReport`, not `shouldReturn403`.
2. Recording tested framework/dependency versions, baseline commit, and test matrix.
3. Running the suite against isolated test environments and databases.
4. Recording only **diagnostic metadata**: route template, method, status, outcome, request ID, Authentication type, and authority count where needed.
5. Recording policy owners, test scope, and approved exceptions.
6. Saving test reports as artifacts only when they contain no access tokens, cookies, passwords, or raw authorization codes.
7. Running identical inputs on the upgrade branch for comparison.

Never store real JWTs, session cookies, or PII-bearing request bodies in "golden output" snapshots. In particular, never invoke `MockMvcResultHandlers.print()` indiscriminately on requests carrying Bearer tokens just to capture a baseline.

### 5.1. A test snapshot is not policy by itself

A snapshot can capture buggy behavior from an older release. It is merely **historical evidence**, whereas policy is the approved rule. When snapshot and policy conflict, investigate both—never claim snapshots are always right or current expectations are always right.

## 6. A Servlet app illustrating permission boundaries

Suppose a stateless API accepts Bearer JWTs, enforcing read scope at the HTTP layer and ownership at the service layer.

```java
@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http)
            throws Exception {

        return http
            .securityMatcher("/api/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }
}
```

Key imports:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
```

This example protects **only** a stateless Bearer API; because it does not rely on browser-sent cookies, CSRF is disabled **for this chain** in the illustrative design. Never copy `.csrf(disable)` blindly into cookie/session web apps. In a real system, URLs outside `/api/**` also need an **intentional fallback chain**; never treat URLs unmatched by this chain as protected.

### 6.1. Object-level authorization lives in the service

```java
@Service
class ReportService {

    private final ReportRepository reports;

    ReportService(ReportRepository reports) {
        this.reports = reports;
    }

    @Transactional(readOnly = true)
    ReportView read(UUID id, String principalSubject) {
        ReportEntity entity = reports.findById(id)
            .orElseThrow(() ->
                new ResponseStatusException(
                    HttpStatus.NOT_FOUND));

        if (!entity.getOwnerSubject()
                .equals(principalSubject)) {
            throw new AccessDeniedException(
                "Report is not owned by principal");
        }

        return new ReportView(
            entity.getId(),
            entity.getTitle(),
            entity.getContent());
    }
}
```

Controller:

```java
@RestController
@RequestMapping("/api/reports")
class ReportController {

    private final ReportService service;

    ReportController(ReportService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    ReportView one(
            @PathVariable UUID id,
            Authentication authentication) {

        return service.read(
            id, authentication.getName());
    }
}
```

`ReportRepository`, `ReportEntity`, and `ReportView` are assumed domain components that must be defined to run the example. Read `authentication.getName()` from the authenticated object; never trust a client-supplied `X-User` header.

**A fragile point during upgrades:** The HTTP layer checks only `SCOPE_reports.read`. If refactoring drops the owner check in `ReportService` or replaces `findByOwner...` with `findById`, any user with read scope can read all reports. Status tests must measure **object permissions**, not merely `hasAuthority` in the filter.

### 6.2. Be careful with error messages

The `AccessDeniedException` message in the example is illustrative, not content meant to be returned verbatim to clients. Error handlers must ensure messages and responses never leak Bob's name, ID, or sensitive metadata. For APIs returning `404` to hide resource existence, apply that policy consistently and test the exact response.

## 7. MockMvc tests as a living security contract

Assume the Spring Boot test loads `SecurityFilterChain`, controller, service, and a test database. Use `jwt()` to isolate authorization/ownership from token signing.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportsSecurityRegressionIT {

    @Autowired
    MockMvc mvc;

    @Autowired
    ReportRepository reports;

    UUID aliceReportId;
    UUID bobReportId;

    @BeforeEach
    void seed() {
        // Real repository/fixture must be isolated per test.
        aliceReportId = reports.save(
            ReportEntity.ownedBy("alice",
                "Alice note", "ALICE_PRIVATE_MARKER"))
            .getId();

        bobReportId = reports.save(
            ReportEntity.ownedBy("bob",
                "Bob note", "BOB_PRIVATE_MARKER"))
            .getId();
    }

    // Test methods below.
}
```

On shared databases in parallel suites, use isolated schemas/containers/namespaces rather than indiscriminate `deleteAll()`. In HTTP integration tests verifying commits, avoid `@Transactional` on the test class where the test thread's open transaction can mask real behavior.

### 7.1. Positive control: Alice can read Alice's report

```java
@Test
void aliceMayReadHerOwnReport() throws Exception {
    mvc.perform(get(
            "/api/reports/{id}", aliceReportId)
            .with(jwt()
                .jwt(j -> j.subject("alice"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_reports.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id")
            .value(aliceReportId.toString()))
        .andExpect(jsonPath("$.content")
            .value("ALICE_PRIVATE_MARKER"));
}
```

This test verifies the real endpoint receives Alice's identity from Spring Security Test, validates scope, and ensures content did not come from another report.

### 7.2. Negative control: Alice cannot read Bob's report

```java
@Test
void aliceCannotReadBobsReport()
        throws Exception {

    mvc.perform(get(
            "/api/reports/{id}", bobReportId)
            .with(jwt()
                .jwt(j -> j.subject("alice"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_reports.read"))))
        .andExpect(status().isForbidden())
        .andExpect(content().string(
            not(containsString(
                "BOB_PRIVATE_MARKER"))));
}
```

Body assertion imports:

```java
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.not;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.content;
```

If this test flips from `403` to `200` during an upgrade, **do not edit the expected status**. Investigate the owner check, filter mapping, controller mapping, or how the principal reaches the service. If product policy returns `404`, expectations should already agree; never flip `403` ↔ `404` arbitrarily to match actuals.

### 7.3. Authenticated but missing authority

```java
@Test
void tokenWithoutReadScopeIsForbidden()
        throws Exception {

    mvc.perform(get(
            "/api/reports/{id}", aliceReportId)
            .with(jwt()
                .jwt(j -> j.subject("alice"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_reports.export"))))
        .andExpect(status().isForbidden());
}
```

### 7.4. Unauthenticated request

```java
@Test
void anonymousCannotReadReports()
        throws Exception {

    mvc.perform(get(
            "/api/reports/{id}", aliceReportId))
        .andExpect(status().isUnauthorized());
}
```

In the Bearer-only API from section 6, GET has no CSRF and no session login; `401` is the right expectation. In apps with custom entry points, it may be a redirect or custom response per contract. What matters is that **private content cannot be read**.

### 7.5. Bob can read Bob's report

```java
@Test
void bobMayReadBobsReport() throws Exception {
    mvc.perform(get(
            "/api/reports/{id}", bobReportId)
            .with(jwt()
                .jwt(j -> j.subject("bob"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_reports.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.content")
            .value("BOB_PRIVATE_MARKER"));
}
```

Bob's positive test is an essential control for the negative Alice/Bob test. If both return `403`, a matcher configuration is probably blocking everything rather than object ownership working properly.

### 7.6. Imports and test harness

```java
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;
```

These tests use **simulated JWT authentication**. They verify authorization and server-side logic, not JWT decoders, issuer/audience checks, or production signatures. To ensure upgrades do not weaken token validation, add real-signature checks in another test layer.

## 8. Do not conflate 401, 403, and 404

A status shift can originate from a bug in a different layer rather than an intended permission change.

| Actual post-upgrade | Prior expected | What to check before editing tests |
|---|---|---|
| `200` | `403` | Policy widened, matcher missed, method security off, owner check dropped |
| `403` | `200` | Scope mapping changed, CSRF, overly broad chain, wrong user/tenant |
| `401` | `200` | Missing SecurityContext, wrong JWT decoder/issuer/audience, session not persisted |
| `403` | `401` | CSRF ran before auth, custom entry point, test injected fake authentication |
| `401` | `403` | Authentication failed before reaching authorization, expired/wrong-issuer JWT |
| `404` | `403` | Was an existence-hiding policy approved, or did the route disappear? |
| `302` | `401` | Form login/redirect handling an API meant for Bearer |
| `500` | `403` | Filter/method/service error turned into an unmapped exception |

**Do not treat all status changes as equally severe.** `403 → 200` on private resources usually carries severe security risk. `403 → 404` may be an intentional resource-hiding policy, yet still requires review. `200 → 403` breaks valid users' access. Every case needs a root cause.

### 8.1. CSRF is a frequently misunderstood source of `403`

Suppose an app uses sessions/cookies and has a POST endpoint. A test without a CSRF token getting `403` may be hitting the **CSRF filter**, not a missing role:

```java
mvc.perform(post("/api/orders/{id}/approve", id)
        .with(user("alice").roles("APPROVER")))
    .andExpect(status().isForbidden());
```

If the test's goal is authorization, supply valid CSRF where required:

```java
mvc.perform(post("/api/orders/{id}/approve", id)
        .with(user("alice").roles("VIEWER"))
        .with(csrf()))
    .andExpect(status().isForbidden());
```

Then include a positive control with `APPROVER` and valid CSRF succeeding. Add a **separate** missing-CSRF test to prove that protective barrier still exists.

Never disable `.csrf()` to flip a test from `403` to `200` if the app uses cookies/sessions and policy requires CSRF. Doing so can open a real vulnerability just to pass a test.

## 9. Checking matchers after changing Security DSL

Spring Security generations may use different DSLs. Older configs used `antMatchers(...)`/`mvcMatchers(...)`, whereas modern configs typically use `authorizeHttpRequests` and `requestMatchers(...)`. Syntax conversion must **preserve the exact set of protected requests**.

A semantically unsafe pattern:

```java
// Bug example: requires authentication only, forgets scope.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/reports/**")
        .authenticated()
    .anyRequest().permitAll());
```

This snippet lets any authenticated user read all reports if the service omits owner checks, and permits all remaining URLs. Instead of "fixing" failing deny tests with new expectations, restore the policy:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(
        HttpMethod.GET, "/api/reports/**")
        .hasAuthority("SCOPE_reports.read")
    .anyRequest().denyAll());
```

**Pay attention to the project's real pattern matchers:**

- Servlet `requestMatchers` may pick matchers based on MVC context and present libraries; do not assume all deployments behave alike.
- WebFlux uses `authorizeExchange`/`pathMatchers`; do not apply Servlet configs to Reactor requests.
- Servlet paths, context paths, trailing slashes, encoded URLs, methods, and dispatcher types can all affect matching.
- `securityMatcher(...)` on a chain decides **whether the chain applies at all**, unlike `requestMatchers(...)` inside authorization rules.
- Matchers that are too broad or too narrow both create regressions.
- Every URL outside a chain needs an explicit fallback chain/policy. `anyRequest().denyAll()` **inside one chain** does not protect requests outside that chain.

### 9.1. Verify the right chain when multiple SecurityFilterChains exist

```java
@Bean
@Order(1)
SecurityFilterChain api(HttpSecurity http)
        throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()))
        .build();
}

@Bean
@Order(2)
SecurityFilterChain fallback(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll())
        .build();
}
```

This is a **skeleton illustrating chain ordering**, omitting scope and owner checks and thus **not to be used verbatim** as the report policy from earlier sections. The point: `@Order(1)` and `securityMatcher("/api/**")` choose the active chain; the fallback handles only requests missed by earlier chains.

A migration can route endpoints to the wrong chain, turning an authentication entry point into a login redirect or loosening policy. Test boundary URLs: `/api/reports/x`, URLs outside `/api`, other HTTP methods, and related sub-paths.

### 9.2. `web.ignoring()` and `permitAll()` are not equivalent

Completely bypassing the Spring Security filter chain via ignore rules skips security headers, `SecurityContext` handling, and other filters. `permitAll()` still traverses the chain, merely waiving authorization on that matcher.

If a migration replaces `permitAll` with ignoring to make failing deny tests "stop failing," carefully evaluate its impact on filter chains and headers. For static assets, ignoring may be valid per design, but never move sensitive business endpoints to ignore.

## 10. Method security can silently disappear

An application may have:

```java
@Service
class ApprovalService {

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.approve')")
    public void approve(UUID id) {
        // Execute business action.
    }
}
```

If a migration forgets to enable method security config, the annotation may not be enforced as intended. In modern Spring Security, typical configuration is:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

Check:

- `@EnableMethodSecurity` is loaded in the active context.
- The method resides on a Spring bean and is invoked through its proxy when proxying is required.
- Do not self-invoke an annotated method assuming the proxy intercepts it.
- Expressions use `hasRole`/`hasAuthority` matching naming conventions.
- Direct service entry points are protected, not just HTTP controllers.
- Reactive method security uses the matching config and publisher-based context rather than inferring from ThreadLocal `SecurityContextHolder`.

A `403` HTTP test checks only one specific endpoint; if the service is also called from scheduled jobs, message listeners, or another controller, add boundary tests there to ensure method security holds.

### 10.1. Do not weaken annotations to match green tests

If a service previously required `SCOPE_orders.approve` and a `USER`-role test fails post-migration, never rewrite `@PreAuthorize` to `isAuthenticated()` just to make a positive test pass. Identify the authority converter, identity source, and approved policy.

## 11. JWT scope/role converters are a common point of policy drift

In Spring Security Resource Server, the default converter maps the scope claim into authorities with a `SCOPE_` prefix. Yet apps may customize it to read roles/permissions from other claims.

Example test with mocked authorities:

```java
mvc.perform(get("/api/reports/{id}", id)
        .with(jwt()
            .jwt(j -> j.claim(
                "scope", "reports.read"))
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

This test **injects the authority directly**, so it does not prove the production converter reads `"scope"` properly. If migration breaks the converter, this test stays green.

To verify the converter:

1. Write a dedicated unit test for the real `Converter<Jwt, ...>` given raw claims.
2. Or send a real signed JWT over HTTP, keeping the production `JwtDecoder`/`ReactiveJwtDecoder`, validators, and converter active.
3. Assert tokens with the right scope pass and wrong scope fail.
4. Assert expired, wrong-issuer, wrong-audience, or bad-signature JWTs return `401`.
5. Verify string/list claim formats and `SCOPE_` or `ROLE_` prefixes match policy.
6. Never manually set `.authorities(...)` in a test claiming to verify production claim mapping.

### 11.1. `roles("ADMIN")` and `authorities("SCOPE_...")` are not interchangeable

With `@WithMockUser(roles = "ADMIN")`, Spring Security normally produces `ROLE_ADMIN`. That is not equivalent to `SCOPE_reports.approve`.

```java
@WithMockUser(roles = "ADMIN")
// Normally supplies ROLE_ADMIN, not SCOPE_reports.approve.
```

If an endpoint requires a scope, tests must supply the exact authority or use a policy-matched JWT:

```java
@WithMockUser(
    authorities = "SCOPE_reports.read")
// Supplies the authority directly for the test.
```

This annotation helps unit/HTTP authorization tests with a simulated identity; it **does not** verify JWT parsing, signatures, issuer/audience, or real OAuth2/OIDC logins.

### 11.2. Never fall back broadly when a converter drops scopes

A dangerous edit:

```java
// Before: only tokens with read scope are allowed.
.hasAuthority("SCOPE_reports.read")

// After: allow all valid tokens because missing-scope tests turned red.
.authenticated()
```

That edit changes policy from "authorized to read reports" to "any account can read." Fix the converter or broken fixture/logic rather than lowering security requirements.

## 12. SecurityContext persistence and sessions after upgrade

In Servlet, `SecurityContextHolder` defaults to ThreadLocal. Repository management and context saving can differ across Spring Security generations. Under `SecurityContextHolderFilter`, persisting authentication across requests may require an **explicit save** to `SecurityContextRepository`.

A frequent regression:

1. Login POST returns success.
2. Next request with the same session gets `401`/login redirect.
3. A test updates the second request's expected result to "unauthenticated" to match actuals.

That is not automatically a new policy. Authentication may simply have been placed in the first request's holder without being saved to the repository properly.

A stateful flow test needs:

- Real login or scope-appropriate login fixture.
- Preserved cookie/session from the first response.
- Second request **without re-attaching `@WithMockUser`/`.with(user())`**.
- Verification that the server restores the saved principal.
- After logout, a third request is no longer authorized.
- Session fixation protection and CSRF checks per contract where applicable.

**Distinction:** `SecurityContextHolder.clearContext()` clears the current ThreadLocal context; it **does not automatically destroy a saved session** or revoke a JWT access token. Tests must inspect follow-up request behavior to verify real persistence.

### 12.1. Even a stateless API needs zero-leakage controls

In a Bearer-only API:

```text
Request 1: valid Bearer JWT for Alice → 200
Request 2: no Bearer → 401
Request 3: valid Bearer JWT for Bob → Bob's data
```

If Request 2 still sees Alice, or Request 3 returns Alice's data, that is a severe context-lifecycle or shared-cache bug. Never update Request 2's expectation to `200` claiming "the client reused the same connection."

## 13. Test harnesses can mask policy changes

Not every red or green test reflects production. During migration, test setups are sometimes altered alongside production code:

| Change in tests | Risk |
|---|---|
| Switching `@SpringBootTest` to `@WebMvcTest` without importing security config | Production chain no longer loads |
| Using `MockMvcBuilders.standaloneSetup(...)` | May bypass Spring Security filters |
| Adding `.with(user("admin"))` to every request | "Anonymous" cases are no longer anonymous |
| Adding class-level `@WithMockUser` | Every test gets a default authentication |
| Using `mockJwt()` in signature tests | Decoder/validators never execute |
| Mocking `JwtDecoder`/`ReactiveJwtDecoder` | Does not prove real token validation |
| Dropping `springSecurity()` when binding WebTestClient manually | Security test integration missing |
| `@MockBean`/`@MockitoBean` on a service containing owner policy | Object-level authorization goes untested |
| Adding `.csrf().disable()` in test config | Can hide CSRF regressions |
| Pointing test URL to a `permitAll` endpoint | Test no longer covers the protected route |
| Changing `@WithMockUser(roles = ...)` | Test authorities diverge from production policy |
| Changing report/fixture so Alice owns it instead of Bob | Privilege-escalation case becomes a valid case |

Review **test harness diffs** as rigorously as security code diffs. A refactor that makes tests shorter can strip out the entire filter chain.

### 13.1. Policy tests must ensure real filters are running

With Spring MVC:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ProtectedApiIT {
    @Autowired MockMvc mvc;
}
```

Spring Boot normally wires MockMvc with the application context and filters; still verify the active web application type, security chain, and test configuration. When building MockMvc manually:

```java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(context)
    .apply(springSecurity())
    .build();
```

`springSecurity()` is the configurer from `SecurityMockMvcConfigurers`. `anonymousCannotReadReports()` is an **important canary**: if missing tokens return `200`, inspect the chain and test harness immediately.

Never stop at a single anonymous canary: a route can require authentication while dropping scopes, so keep insufficient-authority and wrong-owner tests too.

## 14. Upgrading Reactive apps: WebTestClient must traverse the right chain

WebFlux uses `SecurityWebFilterChain`, `ServerHttpSecurity`, and Reactor Context. Never port Servlet configuration assuming `MockMvc` covers WebFlux.

Corresponding Reactive policy example:

```java
@Bean
SecurityWebFilterChain reactiveApi(
        ServerHttpSecurity http) {

    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers(
                HttpMethod.GET,
                "/api/reports/**")
                .hasAuthority("SCOPE_reports.read")
            .anyExchange().denyAll())
        .httpBasic(
            ServerHttpSecurity.HttpBasicSpec::disable)
        .formLogin(
            ServerHttpSecurity.FormLoginSpec::disable)
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()))
        .build();
}
```

This snippet is a read-scope skeleton without owner checks or other chains; real apps must preserve full resource policies and CSRF/session contracts.

### 14.1. WebTestClient with simulated principals

In a test bound to a Spring WebFlux application context with Spring Security Test support:

```java
client.mutateWith(mockJwt()
        .jwt(j -> j.subject("alice"))
        .authorities(
            new SimpleGrantedAuthority(
                "SCOPE_reports.read")))
    .get()
    .uri("/api/reports/{id}", aliceReportId)
    .exchange()
    .expectStatus().isOk();
```

Wrong-owner control:

```java
client.mutateWith(mockJwt()
        .jwt(j -> j.subject("alice"))
        .authorities(
            new SimpleGrantedAuthority(
                "SCOPE_reports.read")))
    .get()
    .uri("/api/reports/{id}", bobReportId)
    .exchange()
    .expectStatus().isForbidden();
```

When building the client manually:

```java
WebTestClient client =
    WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();
```

Static imports:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;
```

A client bound directly to an **independent HTTP server** cannot turn `mockJwt()` into server authentication over the network. When testing real decoders/validators, use `WebTestClient.bindToServer()` sending real signed Bearer JWTs.

### 14.2. Reactor Context differs from the test thread's SecurityContextHolder

A Reactive service must read identity via `ReactiveSecurityContextHolder` or framework-injected principals rather than relying on the JUnit thread's ThreadLocal `SecurityContextHolder`.

```java
Mono<String> subject =
    ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName);
```

In a unit test:

```java
Mono<String> asAlice = subject.contextWrite(
    ReactiveSecurityContextHolder
        .withAuthentication(alice));

StepVerifier.create(asAlice)
    .expectNext("alice")
    .expectComplete()
    .verify(Duration.ofSeconds(2));
```

If a migration changes threading/schedulers and a test loses the principal, fix Reactor Context propagation and test setup—**never** update expected identity from Alice to anonymous just to pass.

## 15. Testing real JWTs: separating security regressions from mock behavior

`jwt()`/`mockJwt()` suites verify authorization quickly. Yet when upgrading OAuth2 Resource Server components, maintain at least one **HTTP integration** group using real signed JWTs and production decoders/validators.

Skeleton example:

```java
@SpringBootTest(
    webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class BearerPolicyRealHttpIT {

    @LocalServerPort
    int port;

    WebTestClient client;

    @BeforeEach
    void bind() {
        client = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .responseTimeout(Duration.ofSeconds(3))
            .build();
    }

    @Test
    void validSignedJwtCanReadOwnedReport() {
        String token = testTokens.signedAccessToken(
            "alice", "reports.read");

        client.get()
            .uri("/api/reports/{id}", aliceReportId)
            .headers(h -> h.setBearerAuth(token))
            .exchange()
            .expectStatus().isOk();
    }
}
```

`testTokens` and fixture IDs are assumed helpers. Tests need a JWT signed by a test private key, the corresponding public key in a test JWKS, valid issuer/audience/timestamps, and the real converter. For apps using opaque tokens, use an introspection test server instead of a JWT decoder.

### 15.1. Validator matrix to preserve after migration

| Token | Failing condition | Expectation |
|---|---|---|
| Absent | Missing Bearer | `401` |
| Malformed | Unparseable JWT | `401` |
| JWT signed by unknown key | Bad signature | `401` |
| Properly signed JWT, different issuer | Wrong `iss` | `401` |
| Properly signed JWT, different audience | Wrong `aud` per policy | `401` |
| Properly signed JWT, expired | Expired `exp` | `401` |
| Properly signed JWT, future `nbf` | Not yet valid | `401` |
| Valid JWT missing scope | Insufficient permission | `403` |
| Valid JWT with scope, wrong owner | Not owner | `403/404` |
| Valid JWT with scope and owner | All checks pass | `200` |

**How to test one validator:** keep all other conditions valid and intentionally break only one. A token with both a bad signature and an expired timestamp returning `401` does not prove the timestamp validator is still active.

### 15.2. Never disable validators to fix tests

Removing audience or issuer checks just so stale test fixtures pass again can expose the API to tokens issued for other services. Update fixtures to match policy, or fix misconfigured validators **according to the approved contract**—never widen the trust boundary for migration convenience.

## 16. Verify side effects, not just HTTP statuses

Suppose `POST /api/orders/{id}/approve` returns `403` for Alice when the order belongs to Bob. A status assertion alone does not prove the DB stayed untouched if the write executed before authorization.

A stronger test:

```java
@Test
void deniedApprovalDoesNotWriteOrPublish()
        throws Exception {

    String cid = "deny-" + UUID.randomUUID();

    OrderStatus before = orders
        .findById(bobOrderId)
        .orElseThrow()
        .getStatus();

    mvc.perform(post(
            "/api/orders/{id}/approve", bobOrderId)
            .with(jwt()
                .jwt(j -> j.subject("alice"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_orders.approve")))
            .header("X-Correlation-ID", cid))
        .andExpect(status().isForbidden());

    assertThat(orders.findById(bobOrderId)
        .orElseThrow().getStatus())
        .isEqualTo(before);

    assertThat(outbox.findByCorrelationId(cid))
        .isEmpty();
}
```

Here `orders`, `outbox`, and the endpoint are exercise assumptions. Ensure CSRF config for the test API is handled properly so `403` genuinely comes from the owner policy rather than missing CSRF.

If business commands enqueue asynchronously, a DB query **immediately after the response** might miss delayed side effects. Add enqueue/spy checks, test-controlled gates, or bounded observation per contract; distinguish denial audits (permitted) from business events like `ORDER_APPROVED` (forbidden).

### 16.1. "Updating expectations" can hide data bugs even on minor status shifts

Suppose a newly approved policy changes `403` to `404` to avoid leaking resource existence. If a test updates only the status without preserving body/DB assertions, the implementation might return `404` **after successfully writing an event**. An approved policy change must update **all postconditions**, not just one status line.

## 17. When policy genuinely changes: how to update expectations properly

Updating expectations is right **when requirements intentionally change**, but must be done openly and systematically.

Example new decision: the `AUDITOR` group can view reports within their assigned tenant without modifying them. Process:

1. Document old policy: owner may read; non-owner denied.
2. Document new policy: owner **or** same-tenant auditor may read.
3. Define tenant boundaries, permission duration, audit requirements, and viewable fields.
4. Obtain review/approval from product and security owners.
5. Update authorization policy in the application strictly within scope.
6. **Keep old tests** for unauthorized actors; **add** tests for valid auditors.
7. Add tests confirming out-of-tenant auditors remain denied.
8. Add tests confirming read-only auditors cannot edit or delete.
9. Update API/security contracts and migration notes.
10. Roll out behind a feature flag or rollback plan when risk is significant.
11. Verify monitoring/audits in staging/canary post-deploy.

### 17.1. A before/after table is clearer than bulk status edits

| Principal | Resource | Before | Approved after |
|---|---|---|---|
| Owner Alice | Alice's report | `200` | `200` |
| Bob (neither owner nor auditor) | Alice's report | `403` | `403` |
| Tenant A auditor | Alice's report in tenant A | `403` | `200` |
| Tenant B auditor | Alice's report in tenant A | `403` | `403` |
| Tenant A auditor | Edit Alice's report | `403` | `403` |
| Anonymous | Alice's report | `401` | `401` |

A clean policy change has sharp boundaries. If post-migration code simply swaps `.hasAuthority(...)` for `.authenticated()`, every logged-in user gains access, going far beyond the approved auditor policy.

## 18. Diagnostic workflow for failing tests before editing assertions

A workflow for upgrade pull requests:

```mermaid
flowchart TD
    F["Red security test"] --> S["Reproduce on upgrade branch"]
    S --> B["Compare baseline policy and positive control"]
    B --> K{"Where is the delta?"}
    K --> M["Matcher/filter chain"]
    K --> A["Authentication/decoder/authorities"]
    K --> O["Object-level/method security"]
    K --> T["Test harness/fixture"]
    K --> C["CSRF/session/context"]
    M --> R["Fix code/config per policy"]
    A --> R
    O --> R
    T --> R
    C --> R
    R --> P["Rerun positive + negative matrix"]
    P --> G["Review and CI security gate"]
```

### Step 1 — Classify the actual request

Record method, **route template**, status, principal type, controlled authority names (if non-sensitive), and request/correlation ID. Never dump raw Bearer tokens, cookies, client secrets, or full JWT claims into CI logs.

### Step 2 — Compare against the owner-backed baseline

Ask which policy the current expectation expresses: scope, role, owner, tenant, CSRF, or token validation? If a test name is vague (`test403`), clarify its intent—**do not** change expectations first.

### Step 3 — Pinpoint the state transition

- `401`: failed before trustworthy authentication existed?
- `403`: authorization decision or CSRF?
- `200`: did filters and owner checks run?
- `404`: intentional object-hiding or unmapped URL?
- `302`: login entry point instead of Bearer response?
- `500`: exception translation/transaction/handler failure?

### Step 4 — Use single-variable control tests

Hit the same route changing **one factor**: token with/without scope, right/wrong owner, with/without CSRF, right/wrong issuer. Avoid tokens failing multiple checks simultaneously, which hides which check reacted.

### Step 5 — Fix at the right layer

- Wrong matcher → fix chain/rule mapping.
- Wrong converter → fix raw-claims-to-authorities mapping.
- Missing method security → enable proper config/proxy/call path.
- Test harness bypassing security → attach real filters.
- Broken fixture → fix fixture to match policy.
- Intentional policy change → update contract/tests/code via review.

### Step 6 — Run full regression

Run positive/negative tests and verify DB/event postconditions. If the product supports both Servlet and Reactive, test both stacks on their respective endpoints. Never draw conclusions from a single `status()` check.

## 19. Ways to "make CI green" that must be rejected

| Practice | Why dangerous | Replacement |
|---|---|---|
| Changing `403` to `200` to match actual | Legitimizes widened access | Investigate policy and filters |
| Changing `200` to `403` to match actual | Legitimizes blocking valid users | Check scopes, CSRF, matchers |
| Deleting negative tests | Loses regression guard | Fix root cause, keep tests |
| Indefinite `@Disabled` | Hides failures from CI | File blocker with clear owner/expiry if unavoidable |
| Using `permitAll()` on protected endpoints | Drops authorization | Fix specific rules |
| `anyRequest().permitAll()` | Uncontrolled attack surface | `denyAll` fallback per policy |
| Mocking decoders in all tests | Skips signature/issuer/audience | Maintain a real-token suite |
| Using admin principal for all fixtures | Fails to catch missing permissions | Use least-privilege actors |
| Removing `@EnableMethodSecurity` to pass tests | Bypasses method guards | Fix proxy/config |
| Disabling CSRF indiscriminately | Can open CSRF vulnerabilities | Send proper CSRF tokens per stack |
| Using `web.ignoring()` on business APIs | Bypasses filters | Use chains and rules |
| Replacing owner checks with `authenticated()` | Opens object access | Preserve object-level policy |
| Asserting HTTP status only | Ignores side effects | Verify DB/outbox/events |
| Regenerating snapshots and committing | Normalizes broken output | Human diff review and policy intent |
| Ignoring failures due to "framework upgrade" | Skips critical regressions | Triage by risk severity |

Quarantining an environment-flaky test is occasionally necessary, yet **never** quarantine a test flagging an authorization flaw without explicit risk controls. A failing security test is a signal to investigate, not merely "CI noise."

## 20. CI gates for policy changes

A migration pipeline should include these checks:

1. **Compile/config migration:** test context starts with the right `SecurityFilterChain`.
2. **Unit policy tests:** decision rules for roles/scopes/owner/tenant.
3. **MockMvc/WebTestClient authorization tests:** positive and negative matrix.
4. **Real token integration:** real signature/issuer/audience/expiry/converter checks.
5. **Data side-effect tests:** denied requests never write unauthorized state/commands/events.
6. **Session/CSRF tests:** if the product uses cookies/logins.
7. **Reactive context tests:** if WebFlux/async propagation is present.
8. **Diff review:** every change to `401/403/404/200` assertions, matchers, or permissions requires explanation.
9. **Release/canary verification:** verify approved behavior in staging before production.

### 20.1. Strict review for "security-sensitive diffs"

In pull requests, flag these areas for qualified reviewers:

```text
SecurityFilterChain / SecurityWebFilterChain
requestMatchers / securityMatcher / pathMatchers
authorizeHttpRequests / authorizeExchange
@PreAuthorize / @PostAuthorize / @EnableMethodSecurity
JwtDecoder / ReactiveJwtDecoder / validators
JwtAuthenticationConverter / authorities mapping
CsrfFilter / CSRF config
SecurityContextRepository / session policy
AuthenticationEntryPoint / AccessDeniedHandler
OAuth2 Login / OIDC Client Registration
expected: 401 / 403 / 404 / 200 / 302
fixtures: principal, roles, authorities, tenant, owner
```

This list guides **review**; it is not an instruction to modify all of these components during an upgrade. Smaller change scopes make root causes easier to isolate.

### 20.2. Template for documenting a valid expectation change

```text
Policy change ID: SEC-CHANGE-...
Owner: endpoint owning team and security reviewer
Endpoint / method: GET /api/reports/{id}
Old policy: owner only
New policy: owner or auditor in the same tenant
Risk: risk of cross-tenant report disclosure
Approved: date, approver, justification
Code change: rule and object-level policy
Test change: add same-tenant auditor 200,
             keep cross-tenant 403,
             keep anonymous 401,
             keep missing-scope 403
Data checks: no body leakage from another tenant
Rollback: how to disable the new permission if an incident occurs
```

That is the responsible way to update expectations: **grounded in an approved policy change**, backed by evidence that remaining boundaries stay closed.

## 21. Cross-checking across authentication types

Upgrades can impact multiple mechanisms with distinct test paths.

### 21.1. Servlet sessions and @WithMockUser

`@WithMockUser` fits when services/policies only need a synthetic `Authentication`. Yet it does not prove password encoders, login flows, or session persistence. When testing login, run the real flow and check the next request without injecting mock authentication.

### 21.2. JWT Resource Server

`jwt()` in MockMvc and `mockJwt()` in WebTestClient construct synthetic tokens/authentications. Use them for fast rule/owner checks; keep real signed Bearer tests to verify decoders and validators.

### 21.3. OAuth2 Client and OIDC Login

`oauth2Login()` or `oidcLogin()` simulate an already-logged-in principal. If migration alters `redirect_uri`, `state`, PKCE, token exchange, or OIDC nonce validation, you cannot simply update `oidcLogin()` expectations because that test never runs the real login flow. Use a test/sandbox IdP and independent HTTP/session/callback assertions.

### 21.4. Opaque tokens

If the app uses introspection, updating an `active=false` token's expectation to `200` opens a severe hole. Keep `OpaqueTokenIntrospector`/Reactive equivalents and introspection response tests rather than forcing opaque strings through a JWT decoder.

## 22. Checking redirects, CSRF, and sessions during upgrades

A migration does not only alter statuses. It can change:

- Login redirects shifting an API from `401` to `302` toward form login.
- `SameSite`, `Secure`, and `HttpOnly` attributes on session cookies.
- Session creation/rotation timing after login.
- CSRF token repositories and how tokens are submitted in tests.
- Logout handlers, invalidation, and session persistence.
- Authorization Code/OIDC callback matchers.
- Security headers such as `X-Content-Type-Options`, CSP (if configured), and cache headers.

Never change `expectStatus().isUnauthorized()` to `is3xxRedirection()` on a Bearer API merely because the new response redirects after an upgrade. First confirm whether that endpoint is a machine-to-machine API or a browser web page per policy.

A session test needs at least **two requests**: after successful login, the second request carries only the session cookie; after logout, a third request must require re-authentication. Using `@WithMockUser` on the second request hides failed context persistence.

## 23. Minimum regression matrix for migrations

| ID | Category | Input | Contract expectation |
|---|---|---|---|
| M01 | Authentication | Anonymous hits private API | `401`/approved entry point |
| M02 | Authentication | Bad-signature token | Denied, zero side effects |
| M03 | Authentication | Wrong-issuer token | Denied |
| M04 | Authentication | Wrong-audience token | Denied |
| M05 | Authentication | Expired token | Denied |
| M06 | Authorization | Authenticated missing scope | `403`, no read/write |
| M07 | Authorization | Valid scope and owner | `200`, right body |
| M08 | Authorization | Valid scope, wrong owner | `403/404`, no data leaked |
| M09 | Authorization | Valid scope, wrong tenant | Denied, zero side effects |
| M10 | Authorization | Real ADMIN role user | Per policy, not automatic universal access |
| M11 | Method security | Service call lacking permission | Denied |
| M12 | Matcher | Unknown URL / undeclared HTTP method | Denied via fallback |
| M13 | CSRF | Session POST missing CSRF | `403` when policy enabled |
| M14 | CSRF | Session POST with valid CSRF and permission | Allowed |
| M15 | Session | Login then follow-up request in same session | Identity preserved properly |
| M16 | Session | Logout then follow-up request | Old session rejected |
| M17 | Reactive | Mock JWT WebTestClient with valid scope | Succeeds |
| M18 | Reactive | Mock JWT missing scope | Denied |
| M19 | Reactive | Reactor publisher switches scheduler | Does not lose identity |
| M20 | Side effects | Denied write request | DB/outbox unchanged |
| M21 | Side effects | Valid write request | DB/outbox records right actor |
| M22 | OIDC | Mock principal | Tests business policy, not confused with real flow |
| M23 | OAuth2/OIDC E2E | Callback with bad state/code/nonce | Does not create valid session |
| M24 | CI | Negative test expectation changed | Requires policy review |
| M25 | Concurrency | Alice/Bob concurrent requests | No `SecurityContext` mixing |
| M26 | Audit | Access denied | Proper audit emitted, no tokens logged |

A suite need not run every slow E2E test on every commit, yet **every major privilege-escalation path needs an automated guard**, plus a CI/staging lane exercising real tokens, flows, and databases.

## 24. Practice: spotting "edit tests to turn CI green" in code reviews

### Scenario A — `403 → 200` with the same principal

Diff:

```diff
- .andExpect(status().isForbidden());
+ .andExpect(status().isOk());
```

No requirement changed; the endpoint is still Bob's report and the caller is Alice.

**Answer:** Reject this diff by itself. Require reproduction against the baseline policy, inspect ownership and security chains, add a test asserting Bob's content is not leaked, and fix the implementation where access widened.

### Scenario B — `200 → 403` after CSRF config migration

A valid user's POST test previously passed `.with(csrf())`, which was deleted during refactoring and started returning `403`. The author proposes updating expected status to `403`.

**Answer:** Check the CSRF policy; if requirements still allow valid users to perform the action with a CSRF token, restore `.with(csrf())` and keep the positive test. The **missing-CSRF** check belongs in its own negative test.

### Scenario C — Mock JWT stays green while real token returns `401`

A `mockJwt()` test with sufficient scope gets `200`, yet real JWTs signed by the test IdP are rejected post-upgrade.

**Answer:** Do not delete the integration test. Check the JWKS URI, key/algorithm, issuer/audience, clock/expiry, decoder, and converter. Mock tests prove authorization only once authentication succeeds.

### Scenario D — Switching from `@WithMockUser` to `.with(jwt())`

An endpoint migrates to a JWT Resource Server; tests using role `USER` lose access because the endpoint policy requires `SCOPE_reports.read`.

**Answer:** Update fixtures to **simulate the exact identity and authorities specified by policy**, while keeping negative tests intact. Never weaken the policy to `authenticated()` just because roles and scopes differ in representation.

### Scenario E — SecurityMatcher no longer matches

A chain is scoped with `securityMatcher("/api/internal/**")`, while the actual endpoint is `/internal/api/reports`. Anonymous tests suddenly return `200` because no fallback chain covers it.

**Answer:** Fix the matcher/fallback chain and test the real route. Do not change the expected status to `200`.

### Scenario F — Changing `403` to `404` to hide resources

Product/security owners approved hiding the existence of out-of-tenant reports.

**Answer:** Updating expected status is allowed **if** you keep/add assertions proving the body leaks no info, the DB stays unchanged, the true owner still gets `200`, and policy review is documented. Do not change only the status and declare it secure.

### Scenario G — `@EnableMethodSecurity` dropped from config

A service using `@PreAuthorize` is invoked by two HTTP endpoints. Post-migration, one endpoint lacking an HTTP guard returns `200` to an unauthorized user.

**Answer:** Restore method security properly, verify proxying, and test both entry points. Do not change the weak endpoint's expectation to `200`.

### Scenario H — Test marked `@Disabled` because CI is red

`aliceCannotReadBobsReport` is disabled with reason "security framework upgrade; investigate later."

**Answer:** This is a high-priority regression guard that must not be dropped from CI indefinitely. Require an owner blocker and risk tracking; prioritize restoring protection before merge/deploy.

## 25. Comprehensive hands-on exercise

**Context:** A Spring Boot application exposes a REST API for reports using a JWT Resource Server. Branch A is the pre-upgrade version; branch B uses the upgraded framework.

### Part A — Freeze the contract before upgrading

1. Seed two reports: `aliceReport` and `bobReport`, with matching owners/tenants.
2. Write positive tests: Alice reads Alice's report, Bob reads Bob's report.
3. Write negative tests: Alice reads Bob's report, missing scope, unauthenticated.
4. Write real JWT tests for invalid signature, wrong issuer, wrong audience, and expired token.
5. Add a denied write case asserting DB/outbox remain unchanged.
6. Run the suite on branch A, recording the baseline and policy owners.

### Part B — Upgrade and triage

1. Upgrade dependencies/configuration on branch B per plan.
2. Run the suite **without editing expectations**.
3. For every failure, log route, expected, actual, and policy ID.
4. Inspect `SecurityFilterChain`, matchers, `JwtDecoder`, authorities converter, method security, CSRF, and sessions.
5. Determine whether each failure is an implementation bug or a test-harness bug.
6. Fix issues and rerun positive/negative pairs together.
7. Never use `.permitAll()` or `.authenticated()` to replace an existing scope/owner rule without an approved decision.

### Part C — Real policy change

1. Document a decision allowing same-tenant auditors to read reports.
2. Grant only the minimal needed permission, never opening access to all users.
3. Add tests: same-tenant auditor `200`, cross-tenant auditor `403/404`, read-only auditor cannot write.
4. Record review and migration notes.
5. Rerun the regression matrix to confirm regular users remain restricted.

### Part D — Verify deployment safety

1. Run HTTP integration with real signed JWTs against staging/test runtime.
2. Confirm unauthorized responses leave DB/outbox unchanged.
3. Verify diagnostic logs contain no Bearer tokens, cookies, or passwords.
4. Maintain a rollback plan if post-deploy permission leaks appear.
5. Document clearly which parts ran with mocks vs real authentication.

### Self-assessment questions

**1.** A `403` test suddenly returns `200`: should you change the expectation right away? **No.** Verify policy and inspect matchers, filters, and owner checks first.

**2.** Why is a `403` test alone insufficient? Because an endpoint blocking all requests also passes it; you need a `200` valid-access control.

**3.** Does `mockJwt()` with the right authority prove the production converter still works post-upgrade? **No.** Test the converter/raw JWT or real signed Bearer tokens.

**4.** Is changing `403` to `404` always a bug? **No.** It may be an approved existence-hiding policy, provided it is reviewed and security postconditions hold.

**5.** Missing CSRF causes a POST test to return `403`: should you disable CSRF so authorization tests pass? **Not by default.** Authorization tests should supply valid CSRF tokens when required by policy; CSRF belongs in its own test.

**6.** `SecurityContextHolder` has authentication on the JUnit thread: will a WebFlux request necessarily use that identity? **No.** Reactive security context attaches to subscribers; use WebTestClient/Reactor Context properly.

**7.** A denied request returns `403` yet the outbox writes `ORDER_APPROVED`: is a green status test enough? **No.** That is an unauthorized side effect requiring state/event assertions.

**8.** Minimum conditions for changing expectations when policy genuinely changes? Policy owner/approval, clear permission boundaries, aligned code/test/doc updates, and intact negative guard tests.

## 26. Pull request checklist for migration reviews

- [ ] Test names express policy rather than merely HTTP statuses.
- [ ] Baseline captured before upgrading.
- [ ] Every change to `401/403/404/200/302` expectations has an owner and justification.
- [ ] Positive and negative controls exist for every policy.
- [ ] No matcher widened without review.
- [ ] Security filter chains and fallback chains verified on real URLs/methods.
- [ ] Method security and owner policies are neither dropped nor bypassed.
- [ ] `ROLE_` and `SCOPE_` prefixes distinguished accurately.
- [ ] Mock-principal tests are not mislabeled as E2E JWT/OIDC verification.
- [ ] Signature/issuer/audience/expiry/opaque introspection have integration tests.
- [ ] Session persistence verified across follow-up requests.
- [ ] CSRF tested independently for cookie/session endpoints.
- [ ] WebFlux uses `SecurityWebFilterChain` and Reactor Context properly.
- [ ] No `permitAll`, `web.ignoring`, or `@Disabled` added to hide failures.
- [ ] Denied cases verify no body leakage and zero business side effects.
- [ ] Test harness diffs reviewed with the same rigor as security config diffs.
- [ ] No raw tokens, cookies, or client secrets logged in debug/CI reports.
- [ ] CI gates run pre-merge; rollback plan exists if policy shifts.
- [ ] If policy changed intentionally, new tests explicitly enforce remaining boundaries.
- [ ] PR summary clearly separates **policy changes** from **framework migration**.

## 27. Reference documentation

- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Security Filter Chain](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — SecurityContextRepository](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html)
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — OAuth2 Resource Server JWT (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security — WebFlux Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html)
- [Spring Security — WebFlux Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html)
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

**Conclusion:** Upgrading a framework is a technical change; changing who may access a resource is a **policy decision**. Never let a failing test after an upgrade automatically become an excuse to update `expected` to match `actual`. Preserve the security contract, trace root causes across matchers, filters, converters, method security, sessions/CSRF, and test harnesses, and re-verify allowed cases, denied cases, and data postconditions. When a policy genuinely must change, that change must have an accountable owner, risk review, and explicit tests—never hidden inside a single `isForbidden()` changed to `isOk()`.
