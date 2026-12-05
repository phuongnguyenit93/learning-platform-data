# Required Evidence to Avoid Passing Tests Caused by Disabled Security Configuration

> **Chapter:** Testing Strategies  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson uses `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mock JWT/OAuth2/OIDC.

## 1. Passing Tests Do Not Guarantee Security Guards Are Running

A test can receive `200 OK` or `403 Forbidden` as expected and still fail to prove the Spring Security configuration is actually active. Usually, the test accidentally bypasses the very layer under test:

- `@AutoConfigureMockMvc(addFilters = false)` causes requests to skip the Servlet filters registered for `MockMvc`.
- `MockMvcBuilders.standaloneSetup(controller)` stands up an isolated controller without automatically loading the full security filter chain.
- `WebTestClient.bindToController(...)` builds only the handler/controller; without attaching WebFlux security properly, requests may never pass through `SecurityWebFilterChain`.
- A test configuration replaces the security chain with `permitAll()` or mocks the authorization manager to always allow.
- A test profile loads a weaker security configuration than the application configuration under verification.
- `@WithMockUser` creates a mock principal; the test only checks that the controller returns data and lacks anonymous/unauthorized cases to prove the filter chain actually blocks requests.
- `@MockitoBean` replaces a service holding `@PreAuthorize`, or the test calls an object created with `new`, so the method-security proxy never runs.
- The JWT decoder or authentication provider is mocked to return a fixed result, leaving the test unable to check credentials/tokens.

**Trustworthy evidence must show that requests pass through the right security layer and that tests fail if that layer is removed or loosened.**

A security test suite should provide three kinds of evidence:

1. **Configuration-loaded evidence:** the right security chain, matchers, method security, CSRF, and decoder are wired into the context.
2. **Behavioral evidence:** anonymous, unauthorized, and authorized requests receive distinct outcomes per contract.
3. **Anti-bypass evidence:** tests do not disable filters, do not replace the policy under test with mocks or `permitAll()`, and include control cases that fail when configuration breaks.

## 2. Identifying Which Layers Must Run for Real

In Servlet applications, requests typically pass through `FilterChainProxy`, selecting the first matching `SecurityFilterChain` before reaching the controller. In WebFlux, requests pass through `WebFilterChainProxy` and the matching `SecurityWebFilterChain`.

```mermaid
flowchart TD
    A["HTTP request"] --> B["Filter / WebFilter proxy"]
    B --> C{"Which chain matches?"}
    C --> D["Authentication filters"]
    D --> E["Request authorization"]
    E -->|Allowed| F["Controller / Handler"]
    E -->|Denied| X["401 / 403"]
    F --> G["Method security"]
    G -->|Allowed| H["Service / Repository"]
    G -->|Denied| Y["AccessDeniedException"]
```

Choose test doubles by goal:

| Goal | Keep Real | Can Mock |
|---|---|---|
| URL/method authorization | Filter chain, chain matchers, request authorization manager | Downstream service/repository |
| Basic/form-login authentication | Authentication filter, provider, password encoder, user lookup under test | User store via in-memory fixture if DB is out of scope |
| JWT signature/expiry/issuer validation | Bearer filter, decoder, and validators | External-boundary JWKS/IdP if testing a key server is not the goal |
| JWT scope-based authorization | Authorization matchers and scope mapping if testing mapping | Already-authenticated principal/JWT via `jwt()`/`mockJwt()` when testing policy only |
| Method security | Spring-managed service bean and method-security interceptor | Repository/gateway behind the method |
| CSRF | CSRF filter and security chain | Request token via helper to construct valid/missing/invalid cases |
| Owner/tenant policy | Policy logic and trusted owner/tenant lookup | Repository data source when unit-testing policy |
| HTTP response/body | Controller, serializer, and security chain in scope | Service returning fixed data |

There is no requirement that every dependency run for real. What matters is that **the security decision layer the test claims to verify actually runs**.

## 3. Signs That Configuration May Be Disabled

### 3.1. Disabling All Filters in MockMvc

This is a dangerous configuration when the test goal is request security:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = false)
class ReportSecurityTest {
    // Requests bypass the Servlet filters registered for MockMvc.
}
```

If this test gets `200` when calling the controller, it proves neither authentication nor authorization. Never use `addFilters = false` in tests meant to verify the Spring Security filter chain.

Disabling filters can make sense in an MVC test verifying serialization or mappings unrelated to security, provided its naming and scope are explicit so no one misinterprets the result as security coverage.

### 3.2. Building Standalone MockMvc Without Attaching Security

```java
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(new ReportController(reportService))
    .build();
```

This setup fits a narrow controller unit/slice test. It does not automatically prove the application context's Spring Security configuration. If you need to test the filter chain, use `webAppContextSetup` with real filters or `@WebMvcTest`/`@SpringBootTest` with the appropriate security configuration.

When assembling `MockMvc` manually with Spring Security, apply `springSecurity()` with the application's real `FilterChainProxy`:

```java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(context)
    .apply(springSecurity())
    .build();
```

Never build a custom permit-all filter chain and treat it as evidence for the production chain.

### 3.3. WebTestClient Bypassing WebFlux Security

`WebTestClient.bindToController(...)` builds a test client at the controller level. When the target is `SecurityWebFilterChain`, integrate the proper security filter chain or bind to the application context and apply `springSecurity()`.

```java
WebTestClient client =
    WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();
```

This setup assumes the application context loaded the `SecurityWebFilterChain` under test. `springSecurity()` hooks the test client into WebFlux security test support; it does not conjure up the right policy if the chain is missing or replaced with a permit-all configuration.

### 3.4. Test Profile Using a Different Policy from Production

Suppose a test profile defines a chain:

```java
@Bean
@Profile("test")
SecurityFilterChain testChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth.anyRequest().permitAll())
        .build();
}
```

If production enforces `hasAuthority("REPORT_READ")` while the test profile permits all requests, HTTP tests fail to test production policy. Never alter security policies in tests just to simplify setup. Replace external dependencies (database, gateway, IdP) with fixtures/mocks while keeping the security rules under test intact.

If the application defines profile-specific configurations, run tests under profiles and properties representative of critical deployment environments. Separate test, staging, and production-like suites can exist when policies intentionally differ.

### 3.5. Mocking the Decision-Making Component Itself

The following defeat the test's purpose if they appear in a test meant to verify that exact component:

- Mocking `AuthorizationManager` and stubbing it to always allow.
- Mocking `JwtDecoder` to return a fixed `Jwt` in a test meant to prove signature/expiry verification.
- Mocking `AuthenticationProvider` to return authenticated in a test meant to verify passwords.
- Mocking a `@PreAuthorize`-annotated service in a test meant to prove method security.
- Substituting a custom `permitAll()` test chain for the real chain.

Mocking downstream dependencies is sound; mocking the decision mechanism under test is not.

## 4. Behavioral Evidence: Anonymous, Unauthorized, and Authorized Cases

The mere presence of a `SecurityFilterChain` or `SecurityWebFilterChain` bean does not prove the right chain is applied to a URL. Stronger evidence is real requests demonstrating distinct decisions.

Suppose a Servlet API has:

- `GET /public/status` public.
- `GET /api/reports` requiring authority `REPORT_READ`.
- HTTP Basic entry point, returning `401` for anonymous/invalid credentials.
- Authenticated principals lacking permission receive `403`.

Smoke test matrix:

| ID | Request | Principal | Expected |
|---|---|---|---|
| S01 | `GET /public/status` | Anonymous | `200` |
| S02 | `GET /api/reports` | Anonymous | `401` |
| S03 | `GET /api/reports` | User with `ORDER_READ` | `403` |
| S04 | `GET /api/reports` | User with `REPORT_READ` | `200` |
| S05 | `GET /api/reports` | Basic wrong password | `401` |

Why are both S01 and S02 needed? S01 proves public endpoints remain accessible; S02 proves protected routes are not left open. S03 separates authorization from authentication. S04 is the positive control: the system does not block every request. S05 tests credentials when Basic authentication is in scope.

If the configuration changes to `anyRequest().permitAll()`, S02/S03 must fail. If it changes to `anyRequest().denyAll()`, S01/S04 must fail. Positive/negative control pairs detect both overly permissive and overly restrictive misconfigurations.

### A Complete Smoke Test with MockMvc

```java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityChainSmokeTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ReportService reports;

    @Test
    void publicEndpointRemainsPublic() throws Exception {
        mvc.perform(get("/public/status"))
            .andExpect(status().isOk());
    }

    @Test
    void anonymousCannotReadProtectedReport() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                startsWith("Basic")));

        verifyNoInteractions(reports);
    }

    @Test
    @WithMockUser(username = "binh", authorities = "ORDER_READ")
    void authenticatedUserWithoutReportAuthorityIsDenied()
            throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isForbidden());

        verifyNoInteractions(reports);
    }

    @Test
    @WithMockUser(username = "an", authorities = "REPORT_READ")
    void reportReaderCanReachController() throws Exception {
        when(reports.read()).thenReturn("report-acme");

        mvc.perform(get("/api/reports"))
            .andExpect(status().isOk())
            .andExpect(content().string("report-acme"));

        verify(reports).read();
    }
}
```

Imports are omitted; `@MockitoBean` requires a supporting Spring Framework version, or use your project version's corresponding mock-bean annotation.

This example assumes the application context loads the **real security configuration** and `@AutoConfigureMockMvc` keeps filters enabled by default. There is no `addFilters = false` and no `permitAll()` test chain. The service is mocked because the smoke test targets request authorization; the filter chain and controller still run.

If the API uses form login instead of Basic, replace the anonymous assertion with a redirect to the login page per contract; do not expect `WWW-Authenticate: Basic` when the app does not use Basic.

## 5. Verifying the Right Filter Chain Is Selected When Multiple Chains Exist

An application may declare multiple `SecurityFilterChain` beans, for example:

- `/api/partner/**` uses Bearer JWT.
- `/admin/**` uses session/form login.
- Remaining routes use the default web configuration.

`FilterChainProxy` selects **the first chain matching the request** in order. Having multiple chain beans in the context does not guarantee requests hit the intended chain. A broad matcher placed before a specific matcher can prevent downstream chains from ever running.

How to verify:

1. List representative routes for each chain.
2. Send anonymous requests to verify the right entry point/challenge.
3. Send credentials belonging to the corresponding mechanism (Basic, session, Bearer).
4. Send a valid principal missing the authority to verify authorization.
5. Send an authorized principal to confirm the route is not blocked by mistake.
6. Test a route not intended for any specific chain; consider a deny-by-default fallback chain.

Example table:

| Route | Intended Mechanism | Negative Control | Positive Control |
|---|---|---|---|
| `/api/partner/reports` | Bearer JWT | No token / missing `SCOPE_reports.read` | Token with right scope |
| `/admin/reports` | Session/form login | Anonymous / missing `REPORT_READ` | Authorized session user |
| `/api/internal/health` | Per internal policy | Missing internal authority | Permitted service identity |

Never rely solely on bean names or `@Order` in code. Testing behavior across each URL group catches wrong matchers, wrong chain ordering, and wrong entry points.

### Do Not Let Routes Fall Outside All Chains

When using `securityMatcher` to scope a chain, requests matching no chain may receive no protection from it. Consider a fallback chain covering the remainder with deny-by-default, or explicitly prove the route is public per contract.

## 6. Testing Method Security Independently of the URL Filter Chain

Request authorization and method security are two separate layers. A URL might allow any logged-in user into a controller while the service demands a specific authority.

To prove `@PreAuthorize`:

- Enable `@EnableMethodSecurity` in the loaded configuration.
- Inject the Spring-managed service bean.
- Invoke the method through the proxy.
- Do not mock the service under test.
- Include both an authorized and an unauthorized principal.
- Verify downstream dependencies are not called when the interceptor denies.

Example:

```java
@SpringBootTest
class InvoiceMethodSecuritySmokeTest {

    @Autowired
    InvoiceService invoices;

    @MockitoBean
    InvoiceRepository repository;

    @Test
    @WithMockUser(authorities = "ORDER_READ")
    void missingInvoicePermissionIsDeniedBeforeRepositoryRead() {
        assertThatThrownBy(() -> invoices.read("INV-42"))
            .isInstanceOf(AccessDeniedException.class);

        verifyNoInteractions(repository);
    }

    @Test
    @WithMockUser(authorities = "INVOICE_READ")
    void invoiceReaderCanReachRepository() {
        when(repository.load("INV-42"))
            .thenReturn(new Invoice("INV-42"));

        assertThat(invoices.read("INV-42").id())
            .isEqualTo("INV-42");

        verify(repository).load("INV-42");
    }
}
```

This test proves method security only if the real `InvoiceService` is proxied by Spring and `@EnableMethodSecurity` is genuinely loaded. If the test instantiates `new InvoiceService(...)`, triggers self-invocation, or mocks `InvoiceService`, the interceptor may not run.

An auxiliary assertion can check `AopUtils.isAopProxy(invoices)`, though that is only a structural indicator. The core evidence remains the denied-without-authority case and the allowed control case.

## 7. CSRF: Proving the Filter Is Not Disabled

A test suite that always calls `with(csrf())` proves requests with valid tokens succeed, yet fails to prove requests missing tokens are blocked. If CSRF is accidentally disabled in a test profile, tests supplying tokens stay green.

For a session/cookie endpoint `POST /api/orders`:

```java
@Test
@WithMockUser(username = "an", authorities = "ORDER_CREATE")
void postWithoutCsrfIsRejected() throws Exception {
    mvc.perform(post("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"A-1\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(orderService);
}

@Test
@WithMockUser(username = "an", authorities = "ORDER_CREATE")
void postWithCsrfAndPermissionIsAccepted() throws Exception {
    when(orderService.create(any()))
        .thenReturn(new OrderResponse("O-100"));

    mvc.perform(post("/api/orders")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"A-1\"}"))
        .andExpect(status().isCreated());

    verify(orderService).create(any());
}
```

These two tests form a positive/negative control pair for CSRF. If CSRF is disabled, the missing-token test gets a different outcome and fails. When testing a user lacking permission, supply a valid CSRF token in the authorization test so CSRF failure is not mistaken for permission failure.

Reactive equivalent with `WebTestClient`:

```java
client.mutateWith(mockUser("an")
        .authorities(new SimpleGrantedAuthority("ORDER_CREATE")))
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "A-1"))
    .exchange()
    .expectStatus().isForbidden();

client.mutateWith(mockUser("an")
        .authorities(new SimpleGrantedAuthority("ORDER_CREATE")))
    .mutateWith(csrf())
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "A-1"))
    .exchange()
    .expectStatus().isCreated();
```

This example assumes CSRF is enabled in the WebFlux security chain and the controller accepts the payload. For stateless Bearer APIs, CSRF policy may differ; tests must reflect the real authentication design.

## 8. JWT: Distinguishing Mock Authentication from an Active Decoder

`jwt()` in `MockMvc` and `mockJwt()` in `WebTestClient` are great for testing scope-based authorization. However, those helpers build a mock authentication/token; they do not verify signature, issuer, audience, or expiration using a real decoder.

To prove the resource server is actively validating:

| Case | Input | Expected |
|---|---|---|
| J01 | No Bearer token | `401` |
| J02 | Valid token, right scope | `200` |
| J03 | Valid token, missing scope | `403` |
| J04 | Bad-signature token | `401` |
| J05 | Expired token | `401` |
| J06 | Wrong issuer/audience per configured validators | `401` |

J02/J03 may use `jwt()`/`mockJwt()` when authorization is the target. J04–J06 must send tokens through a real `JwtDecoder`/`ReactiveJwtDecoder`. Do not mock the decoder to return a fixed JWT in tests meant to prove token validation.

Example HTTP decoder test:

```java
@Test
void expiredBearerTokenIsRejectedByRealDecoder() throws Exception {
    mvc.perform(get("/partner/reports")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + expiredJwt))
        .andExpect(status().isUnauthorized());

    verifyNoInteractions(partnerReportService);
}
```

`expiredJwt` must be a token with valid formatting and signature for the test keypair yet an expired `exp`. If a random string is used, the test only proves the parser rejects malformed data, not the expiration validator.

To prevent tests from always failing due to a broken decoder, include a control case with a valid token signed by the test key that is allowed access. If multiple resource server chains exist, verify the URL genuinely routes through the chain holding the decoder under test.

## 9. Profiles and Test Configuration Must Preserve the Security Contract

Tests should isolate dependencies without quietly altering the security policy.

### Usually Reasonable Test Substitutions

- Replacing the production DB with a test DB or Testcontainers.
- Using `InMemoryUserDetailsManager` for password fixtures when not testing persistence.
- Mocking payment gateways, email providers, or message brokers.
- Running a test JWKS server supplying test public keys while the real decoder still verifies tokens.
- Using mock principals to test the authorization matrix.

### Changes That Destroy Evidence

- A test profile replacing `hasAuthority("REPORT_READ")` with `authenticated()` or `permitAll()`.
- Disabling CSRF so every POST runs easily.
- Disabling all filters.
- Replacing `AuthorizationManager` or `JwtDecoder` with an always-allow mock.
- Omitting `@EnableMethodSecurity` and testing the service via a manually constructed object.
- Using a standalone controller without security filters while labeling it a security test.

If security configurations differ by profile, verify explicitly which profile is active and why. A test running under a test profile does not automatically prove production configuration; test critical policies under profiles/properties close to deployment. Never put production secrets into tests just to do so.

## 10. Checking for Common Bypass Configurations

| Configuration / Setup | Risk | Required Evidence |
|---|---|---|
| `addFilters = false` | MockMvc skips registered filters | Anonymous request blocked by real filter chain |
| `web.ignoring()` on protected routes | Requests bypass security filters | Use appropriate matchers; test route is not ignored |
| `permitAll()` on a broad matcher | Exposes protected routes | Anonymous and missing-authority tests fail if policy widens |
| Wrong or overly narrow `securityMatcher` | Route misses intended chain | Smoke test per URL group / chain |
| Catch-all chain ordered before specific chain | Specific chain never selected | Separate credential/entry-point tests per route |
| Mock `AuthorizationManager` | Real policy never runs | Use real policy, mock downstream dependencies |
| Mock `JwtDecoder` | Tokens never verified | Valid and invalid tokens pass through real decoder |
| Mock `@PreAuthorize` service | Skips method-security interceptor | Inject real service through proxy |
| `@WithMockUser` for all tests | Real authentication untested | Include real-credential tests when authentication is in scope |
| Only positive tests | Overly permissive rule stays green | Add anonymous/insufficient-authority negative controls |
| Only negative tests | System blocking everything stays green | Add positive control for authorized principal |

`web.ignoring()` differs from `permitAll()`: `permitAll()` lets requests traverse the security chain and can still apply security headers, CSRF, and other filters; `web.ignoring()` skips the filter chain altogether for matching requests. For public endpoints, prefer `permitAll()` if HTTP protections are still wanted.

## 11. Evidence at Controller, Service, and Data Layers

An HTTP test can prove a route is protected yet fail to prove the service protects resources by owner or tenant. Identify where each policy executes:

| Where Policy Lives | Keep Real in Test | Can Mock |
|---|---|---|
| Request matcher | Filter chain and matchers | Downstream service |
| Method security | Service proxy and interceptor | Repository/gateway |
| Owner/tenant in service | Service/policy and principal lookup | Repository returning fixtures in unit tests; test DB when wiring matters |
| State transition | Transition logic and write guard | Downstream gateway/outbox |
| Persistence tenant filter | Repository/query/DB | Unrelated services |

For example, if `@PreAuthorize` blocks before the method body, you can assert the repository was not called. If the service must read the order to check its owner, the repository may be called to read; assert there is no `save`, `delete`, gateway call, or event.

For data-mutating operations, verify state before and after via an integration test. A `403` status is insufficient if the record already changed before the error was returned.

## 12. Checking Whether Tests Are Sensitive to Security Removal

A test suite can contain many assertions yet still miss a bypassed configuration. Evaluate each policy with the question:

> If someone deletes the matcher, disables filters, changes the authority to `authenticated()`, or disables CSRF, which test is guaranteed to turn red?

You can use **mutation testing** or test temporary edits on a local branch to gauge test sensitivity. Do not keep mutations in production code; the goal is to verify tests can catch specific bugs.

For example:

| Hypothetical Mutation | Test That Must Fail |
|---|---|
| `hasAuthority("REPORT_READ")` → `authenticated()` | Authenticated user lacking permission gets `403` |
| `hasAuthority("REPORT_READ")` → `permitAll()` | Anonymous request is denied |
| Remove CSRF protection | POST missing token is denied |
| Remove `@PreAuthorize` | Method-security test missing authority |
| Drop owner check | Non-owner cannot access resource |
| Disable JWT expiry validator | Expired token is rejected |
| Remove security filter registration in MockMvc | Anonymous smoke test no longer receives expected challenge |

If a mutation does not break any test, either the test is not reaching that layer or the test suite lacks a discriminating input. Fix the test design rather than adding unrelated assertions.

## 13. Review Checklist for a Security Test

Before accepting a test, check:

- Does the test clearly state whether it verifies **authentication**, **request authorization**, **method security**, **CSRF**, **JWT validation**, or **resource policy**?
- Is the corresponding security chain/filter loaded and applied to the test client?
- Were `addFilters = false`, a standalone client without security, or a `permitAll()` test chain accidentally used?
- With multiple chains, does the route match the intended chain?
- Is there an anonymous or authenticated-without-permission negative control?
- Is there an authorized positive control?
- Does the mock principal have the right role/authority/scope and principal type?
- When testing authentication, do credentials actually pass through the provider/decoder/login flow?
- When testing method security, is the Spring-managed bean invoked through its proxy?
- When testing CSRF, are both missing/invalid token and valid token cases present?
- When testing JWT signature/expiry/issuer, are the decoder and validators real?
- Do denied requests avoid body leakage and side effects?
- Do test profiles/properties preserve the policy intended for deployment?

Not every individual test must answer every question. Yet the test suite for each security boundary must provide sufficient evidence and never rely on a configuration that disabled that very boundary.

## 14. Exercise: Proving Security Configuration Remains Active in Tests

An application exposes:

- `GET /api/reports` requiring `REPORT_READ`.
- `POST /api/reports/export` requiring `REPORT_EXPORT` and CSRF.
- `GET /partner/reports` using Bearer JWT with scope `reports.read`.
- `InvoiceService.read(id)` protected with `@PreAuthorize("hasAuthority('INVOICE_READ')")`.
- Two `SecurityFilterChain` beans: one for `/partner/**`, one for all remaining routes.

Design a smoke test suite:

1. Anonymous calling `GET /api/reports`: right status/challenge and report service not invoked.
2. Authenticated user missing `REPORT_READ`: `403`, no data in body, service not invoked.
3. User with `REPORT_READ`: `200`, right body, service invoked.
4. POST export missing CSRF: `403`, export service does not run; with CSRF and permission, succeeds.
5. User missing `INVOICE_READ` invoking service through real bean: method security denies before repository.
6. Partner with no token, token missing scope, token with right scope: three distinct outcomes through the partner chain.
7. Expired token: real decoder rejects; do not mock `JwtDecoder`.
8. Try mutations: change matcher to `permitAll()`, disable CSRF, or remove method security; corresponding tests must turn red.

Then review the test setup: confirm there is no `addFilters = false`, no test-only chain permitting all requests, no mocking of the layer under test, and that the active test profile carries a policy equivalent to the environment being protected.

**Completion criteria:** You can produce evidence that the right filter chain, method-security interceptor, CSRF filter, and JWT decoder actually executed; anonymous/unauthorized cases are denied, authorized cases are allowed, and a change disabling security causes tests to fail. Only then does a green result meaningfully prove the application is protected per contract.
