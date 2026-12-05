# Listing Security Policies and Behaviors to Preserve During Version Upgrades

> **Chapter:** Migration and Upgrades  
> **Module:** `SPRING_SECURITY_TESTING`  
> **Learning goal:** Build a **testable security policy inventory** before upgrading Spring Security, Spring Boot, or migrating from Servlet to Reactive. Learners know how to select `spring-security-test`, `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, JWT/OAuth2/OIDC test helpers, and HTTP test fixtures to prove that allowed, denied, expired, and error cases remain accurate after the upgrade.

## 1. A version upgrade is a potential behavioral change, not just fixing code to compile

A Spring Security upgrade can compile cleanly yet still alter critical behavior:

- A path that previously required permissions now matches a different `requestMatcher`.
- A `SecurityFilterChain` is selected before the chain originally intended to protect the endpoint.
- An unauthenticated request switches from `401` to `302`, or vice versa, due to `AuthenticationEntryPoint`.
- A POST receives `403` because of CSRF, leading the team to believe role checks are working.
- `@PreAuthorize` no longer runs because method security configuration or Spring proxies are not loaded.
- A JWT passes signature verification, but the converter produces different authorities; issuer, audience, or clock skew no longer behave as expected.
- OAuth2/OIDC login, callback, session, and refresh tokens behave differently when dependencies or configurations change.
- In WebFlux, the principal is no longer read from the expected Reactor Context at subscription time.

**The goal of the inventory step is not "nothing is allowed to change."** The goal is to separate **behaviors to preserve** from **approved intentional changes**, expressed as concrete test contracts. If an old configuration was insecure and the upgrade fixes a vulnerability, record it as an intended change—do not preserve the vulnerability just to keep old tests green.

### 1.1. A policy has two layers of evidence

| Evidence layer | Question to answer | Example |
| --- | --- | --- |
| **Configuration** | Which beans/matchers/filters/converters are registered? | A `SecurityFilterChain` protecting `/api/**` and a `JwtDecoder` exist |
| **Observed behavior** | Given a specific request and identity, what is the actual outcome? | A token missing scope gets `403`; a token with sufficient scope and matching owner gets `200` |

Checking merely for the existence of an annotation or bean is not enough. During upgrades, **output behavior, side effects, and security state** are the contracts that must be frozen with regression tests.

```mermaid
flowchart TD
    A["Current version<br/>running platform and policies"] --> B["Inventory: HTTP, identity, method, data, protocol"]
    B --> C["Define security invariants<br/>and intentional changes"]
    C --> D["Baseline tests on old version"]
    D --> E["Controlled upgrade of<br/>dependencies/configuration"]
    E --> F["Run the same contract test suite<br/>on new version"]
    F --> G{"Result differences?"}
    G -->|No| H["Selected contracts preserved"]
    G -->|Yes| I{"Change approved?"}
    I -->|Yes| J["Update contract, evidence, and changelog"]
    I -->|No| K["Fix regression or defer upgrade"]
```

## 2. Start with a policy catalog, not a deprecated API list

A list of renamed APIs helps the application compile; a **policy** list keeps the application secure. Build an inventory table before touching the framework.

| ID | Policy group to inventory | Security question to preserve |
| --- | --- | --- |
| POL-01 | HTTP scope | Which URLs, methods, host/port, and dispatcher types belong to which chain? |
| POL-02 | Multiple filter chain precedence | Which chain wins when multiple matchers could match? |
| POL-03 | Anonymous and entry point | Do unauthenticated requests receive `401`, login redirect, or another response? |
| POL-04 | URL-based authorization | Which roles, authorities, scopes, and rule ordering allow or deny access? |
| POL-05 | Method security | Are `@PreAuthorize`, `@PostAuthorize`, or custom managers actually enforced? |
| POL-06 | Authority conventions | Are `ROLE_`/`SCOPE_` prefixes, case sensitivity, and permission mappings consistent? |
| POL-07 | HTTP Basic/form login | How do password verifiers, sessions, and failure/success handlers behave? |
| POL-08 | JWT validation | How are signature, JWKS/`kid`, `iss`, `aud`, `exp`, `nbf`, and clock skew validated? |
| POL-09 | Opaque token | How are introspection `active`, credentials, caching, and endpoint errors handled? |
| POL-10 | OAuth2/OIDC login | Are authorization redirect, `state`, PKCE, ID Token/`nonce`, and user mapping correct? |
| POL-11 | OAuth2 outbound client | Are grant, refresh, authorized-client storage, and failure handlers still correct? |
| POL-12 | CSRF | Which requests require a token, which repository is used, and how are missing/invalid tokens handled? |
| POL-13 | CORS | Are preflight, allowed origins/headers/methods, and credentials policies still accurate? |
| POL-14 | Session, remember-me, logout | Are cookies, fixation, expiry, revocation, and logout responses still accurate? |
| POL-15 | Security response headers | HSTS, CSP, frame options, cache control, etc., according to actual configuration |
| POL-16 | Error handling | Distinguishing unauthenticated, forbidden, downstream failures, and response bodies |
| POL-17 | Owner/tenant/data isolation | No access to another user's/tenant's data even if IDs are guessed |
| POL-18 | Asynchronous execution | No `SecurityContext` leakage across thread pool tasks or Reactor subscriptions |
| POL-19 | Test environment | Mock principal or real authentication? Are fixtures/sessions/token caches isolated? |
| POL-20 | Operations | Logs/audits, 401/403/5xx metrics, alerts, and rollback when regressions appear |

A system without an OAuth2 client or session cookies can mark that group as **not applicable** with a reason, rather than silently leaving it blank. If the system uses a specialized policy (mTLS, API key, HMAC, SAML2, WebAuthn, multi-tenant gateway), add the corresponding row and test at the exact boundary.

### 2.1. Each item must identify an owner and criticality

To prevent the inventory from becoming a mere list of feature names, each policy should include:

- **Stable ID** and URL/method/flow scope.
- **Technical owner** and business/security approver where applicable.
- **Risk if changed:** data disclosure, privilege escalation, authentication bypass, inability to log in, token outage.
- **Identity source:** user store, session, JWT, OIDC, service account, mTLS, etc.
- **Preserved invariant:** behavior description written in an assertable form.
- **Fixture and test type:** mock user, test-key-signed token, IdP stub, real repository, WebTestClient, etc.
- **Allowed and denied outcomes**, along with post-request data state.
- **Status:** baseline verified, untested, intentional change, regression, not applicable.

Example of an inventory item in structured text format:

```yaml
id: POL-04
name: Read_only_report_by_scope
owner: API_Team
scope:
  method: GET
  path: /api/reports/{id}
identity_source: Bearer_JWT
expected:
  anonymous: 401
  authenticated_without_scope: 403
  correct_scope_and_owner: 200
  correct_scope_wrong_owner: 404
required_authority: SCOPE_reports:read
data_invariant: Do_not_return_data_of_another_user_or_tenant
evidence:
  authorization: MockMvc_JWT_helper
  jwt_validation: HTTP_Bearer_with_test_JWKS
  data_isolation: Repository_integration_test
change_class: preserve
```

This is an **illustrative template inside the lesson**, not a Spring Security configuration or module metadata file. The values `401/403/404` are assumptions for the example application; if a real API has a different entry point or resource-hiding policy, record the actual existing contract.

## 3. Establish a baseline before upgrading

A baseline is not just "the current test suite is green." It must be a **record of the old system's behavior** using controlled data. Before modifying configuration:

1. Record the actual Java, Spring Boot, Spring Security, `spring-security-test`, and Servlet/WebFlux runtime versions.
2. List every `SecurityFilterChain` or `SecurityWebFilterChain` along with its matchers, `@Order`, and authentication mechanisms.
3. List controller paths/methods, method security annotations, and data policies.
4. Document how JWT claims/OIDC attributes map to principal/authorities.
5. Document the exact state of CSRF, CORS, session, logout, headers, and error handlers.
6. Capture output behavior with tests containing at least one **allow** path and one **deny** path for each critical policy.
7. Classify legacy insecure behaviors so you can decide to fix them **intentionally**, rather than freezing them in place.

An inventory does not require turning on every log in production. You can use configuration, the test application context, HTTP fixtures, and maintained API documentation. Do not put passwords, raw JWTs, session cookies, or real client secrets into snapshots and CI artifacts.

### 3.1. Choosing the right fields in the HTTP baseline

| Request type | What to record |
| --- | --- |
| Anonymous GET to protected API | HTTP status; `WWW-Authenticate` or `Location`; error body; service not invoked |
| Authorized user GET | Status, body, owner/tenant, and dependency call count |
| Unauthorized user GET | Status `403` or hiding policy; no data leakage |
| POST/PUT/DELETE | CSRF, write permission, side effects, response/cookie |
| Successful/failed login | Redirect, session/cookie, principal, audit, rate/lock policy if any |
| Missing/invalid Bearer JWT | Decoder/validator, 401 vs 403, error header |
| OAuth2 callback | `state`, PKCE/nonce, session, authorization code token exchange |
| Logout | HTTP result, session or authorized-client removal/revocation per contract |
| Cross-tenant access | Entity must not be returned even if a valid resource ID is known |
| Exception/timeout | Must not accidentally grant access or return data when a dependency fails |

**Do not indiscriminately snapshot entire responses.** Tokens, session IDs, trace IDs, or timestamps change on every run; instead of fragile byte-for-byte string comparisons, assert meaningful security properties and normalize unstable fields. Avoid storing sensitive data in snapshots.

## 4. Upgrade areas that easily alter behavior

The examples below illustrate common major upgrade shifts; they are not an exhaustive list for every version. Always cross-check the migration guides and dependencies of your **actual source and target versions**.

### 4.1. Security configuration and request matchers

In modern Spring Security branches, `SecurityFilterChain` bean-based configuration and the Lambda DSL replace older patterns such as `WebSecurityConfigurerAdapter`. Calls like `antMatchers(...)` in legacy code often need to move to the appropriate matcher API. The big issue is not just the API name: **does the new matcher actually select the same set of requests?**

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(
                HttpMethod.GET, "/api/reports/**")
                .hasAuthority("SCOPE_reports:read")
            .requestMatchers(
                HttpMethod.POST, "/api/reports/**")
                .hasAuthority("SCOPE_reports:write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()))
        .build();
}
```

This snippet illustrates the Spring Security 6-style DSL. It is **not the entire protection for the application**: only requests matching `/api/**` enter this chain, and without another chain covering the rest, other paths are not automatically protected. When using multiple chains, prove that the entire HTTP surface has appropriate rules.

To preserve behavior, compare:

| Matcher characteristic | Regression to test |
| --- | --- |
| Method `GET` vs `POST` | POST is not accidentally allowed by a read-only rule |
| Path variable, trailing slash | `/api/reports/7`, `/api/reports/7/` per contract |
| Case, special characters, and URL encoding | No bypass due to normalization/decoding differences |
| Servlet path, context path, and MVC handler mapping | Matcher aligns with real endpoints, not just theoretical URL strings |
| `anyRequest()` and rule order | Undeclared requests are handled according to policy |
| Multiple `SecurityFilterChain`s and `@Order` | Broad rules do not intercept requests ahead of sensitive rules |
| Dispatcher types (ASYNC/ERROR/FORWARD) | Permissions are not bypassed or misapplied during async or error dispatches |

Do not conclude from a test returning `200` for `/api/reports/7` that all paths are secure. Bypass cases typically emerge at **matcher boundaries**, not on the happy path.

### 4.2. Servlet API and test infrastructure

When migrating major Spring Boot/Spring Framework ecosystems to newer Java and Jakarta baselines, code using `javax.servlet.*` namespaces may need to move to `jakarta.servlet.*`. That is API compatibility work, but at the same time verify:

- Custom filters are still registered in the right order and only once.
- Security configuration does not mistakenly register Servlet beans in a WebFlux application.
- `MockMvc` actually applies Spring Security filters.
- `RequestMatcher`, servlet path, and MVC handler mapping work correctly.
- Tests have not silently degraded from integration tests into standalone controller tests that bypass filters.

A post-upgrade case returning `200` when it previously returned `401` may indicate the filter chain is not wired into MockMvc, not necessarily that production intentionally switched to allowing anonymous access.

### 4.3. Method security and proxy boundaries

In modern imperative configuration, `@EnableMethodSecurity` typically replaces legacy `@EnableGlobalMethodSecurity`. In Reactive, use `@EnableReactiveMethodSecurity`—it is not merely an annotation rename:

```java
@Configuration
@EnableMethodSecurity
class ServiceSecurityConfiguration {
}

// Used in the corresponding WebFlux Reactive configuration:
@Configuration
@EnableReactiveMethodSecurity
class ReactiveServiceSecurityConfiguration {
}
```

These two classes are **illustrative options for different environments**, not advice to enable both in every application. When testing, invoke the Spring-injected service rather than calling `new Service(...)`; self-invocation can bypass the proxy. Test `@PreAuthorize`, `@PostAuthorize`, expression beans, role prefixes, owner/tenant checks, and policies relying on method security.

In Reactive, methods returning `Mono/Flux` must be **subscribed** to observe the result or error. A test that simply invokes the method and discards the publisher does not prove the interceptor ran.

### 4.4. Synchronized dependencies

`spring-security-test` must be compatible with the Spring Security runtime and Spring Test; use Spring Boot dependency management/BOM where appropriate. Avoid upgrading the runtime while keeping an old test-helper version that causes strange test failures while production behaves differently.

Do not guess versions from annotation names: inspect the dependency graph and the OAuth2 client/resource server, WebFlux/Servlet, Spring Test, and JUnit modules actually resolved. These checks belong to **environment verification**, separate from the behavioral contract established earlier.

## 5. Design regression tests across three assurance levels

A common mistake is writing tests only with `@WithMockUser` or `jwt()` and claiming "the upgrade did not change authentication." Helpers that pre-populate authentication state are useful, but they **intentionally bypass the actual authentication process**.

| Level | What runs for real? | What is simulated? | What can be concluded |
| --- | --- | --- | --- |
| **A — Authorization with an existing identity** | Filter chain/authorization/controller or method interceptor | `@WithMockUser`, `jwt()`, `mockJwt()`, `oauth2Login()`, etc. | Routes/roles/scopes process a granted Authentication correctly |
| **B — Authentication component** | Password encoder/provider, JWT converter/decoder, OIDC mapper, or opaque introspector | Test data, test-key-signed tokens, IdP stub | Components transform credentials/claims into the right identity |
| **C — HTTP/protocol integration** | HTTP filters, redirect/session, Bearer processing, token endpoint/client exchange | Local mock IdP/JWKS/resource endpoint | End-to-end protocol and integration behavior under controlled conditions |

A single policy may require all three levels. For instance, testing `jwt().authorities(...)` verifies permissions once a JWT is present, but **does not** test signature, issuer, audience, expiry, or the JWT-to-authority converter. When a migration touches decoders/converters, include tests using the real decoder/converter.

### 5.1. Spring Security Test helper selection matrix

| Behavior to preserve | Servlet / MockMvc | Reactive / WebTestClient | Supplement when real verification is needed |
| --- | --- | --- | --- |
| Authenticated user | `user()`, `@WithMockUser` | `mockUser()`, `@WithMockUser` with Reactor Context | HTTP Basic/form login |
| JWT principal and authority | `jwt()` | `mockJwt()` | Real signed Bearer JWT + decoder/validator |
| Introspected opaque token | `opaqueToken()` | `mockOpaqueToken()` | Introspection endpoint/test client |
| OAuth2 login principal | `oauth2Login()` | `mockOAuth2Login()` | Authorization redirect/callback, token endpoint |
| OIDC principal | `oidcLogin()` | `mockOidcLogin()` | Real signed ID Token/JWKS/nonce/UserInfo |
| OAuth2 authorized client | `oauth2Client()` | Equivalent helper if supported by version | Real authorized-client manager/provider |
| CSRF | `csrf()` | `SecurityMockServerConfigurers.csrf()` | Cookie/session/header token round trip |
| Method authorization | `@WithMockUser` + real bean | `@WithMockUser` + `StepVerifier` | Real proxy/Reactor Context checks |

Helpers may have different overloads across versions. Choosing the right helper reduces test setup, but does not replace component/protocol testing where the policy demands it.

## 6. Example: preserving a JWT policy on Servlet with MockMvc

Suppose an application has endpoint `GET /api/reports/{id}` requiring `SCOPE_reports:read` and returning only reports owned by the user. This is an **example contract**, not a rule inferred automatically from endpoint names.

### 6.1. Controller and test data

```java
public record ReportView(String id, String ownerId, String title) {}

public interface ReportStore {
    Optional<ReportView> findVisible(String id, String ownerId);
}

@RestController
@RequestMapping("/api/reports")
class ReportsController {
    private final ReportStore store;

    ReportsController(ReportStore store) {
        this.store = store;
    }

    @GetMapping("/{id}")
    ResponseEntity<ReportView> get(
            @PathVariable String id, Authentication auth) {
        return store.findVisible(id, auth.getName())
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

In this example, the service contract `findVisible(id, ownerId)` must filter data by owner, and `Authentication.getName()` must actually map to the right owner ID. If production also has tenants, add a tenant condition. Testing the controller with a mock store verifies the passed arguments; real repository queries require independent tests.

### 6.2. Preserved Spring Security chain

Assume `apiSecurity` in section 4.1 is the active bean. GET test requests do not require CSRF under default matchers. In the test application context, configure a valid `JwtDecoder` or provide a suitable test decoder so the context starts; the requests using `jwt()` below **do not test the decoder**.

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class ReportsSecurityContractIT {
    @Autowired MockMvc mvc;
    @MockitoBean ReportStore store;

    @Test
    void anonymousIsRejected() throws Exception {
        mvc.perform(get("/api/reports/r-7"))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(store);
    }

    @Test
    void authenticatedWithoutScopeIsForbidden() throws Exception {
        mvc.perform(get("/api/reports/r-7")
                .with(jwt()
                    .jwt(token -> token.subject("alice"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_profile"))))
            .andExpect(status().isForbidden());

        verifyNoInteractions(store);
    }

    @Test
    void correctScopeAndOwnerCanRead() throws Exception {
        ReportView expected =
            new ReportView("r-7", "alice", "Quarterly report");
        when(store.findVisible("r-7", "alice"))
            .thenReturn(Optional.of(expected));

        mvc.perform(get("/api/reports/r-7")
                .with(jwt()
                    .jwt(token -> token.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_reports:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.ownerId").value("alice"))
            .andExpect(jsonPath("$.id").value("r-7"));

        verify(store).findVisible("r-7", "alice");
    }

    @Test
    void correctScopeCannotReadAnotherOwnerRecord()
            throws Exception {
        when(store.findVisible("r-bob", "alice"))
            .thenReturn(Optional.empty());

        mvc.perform(get("/api/reports/r-bob")
                .with(jwt()
                    .jwt(token -> token.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_reports:read"))))
            .andExpect(status().isNotFound());

        verify(store).findVisible("r-bob", "alice");
    }
}
```

`@MockitoBean` is available in Spring Framework 6.2+; projects on older versions can use `@MockBean` accordingly. The sample code assumes the application loads the controller and chain above. For Bearer-only APIs without form login, anonymous requests usually receive `401`. If the system uses a different entry point or chain, adjust assertions to match the approved baseline.

Each test has a distinct purpose: `401` when unauthenticated, `403` when authenticated without scope, `200` with sufficient scope and matching owner, `404` when owner mismatches. These four cases catch far more regressions than a single test that always uses ADMIN and only asserts 200.

**Important limitation:** `jwt().authorities(...)` injects authorities directly into the authentication; it does not verify the JWT converter, signature, or claim validation. Add Level B/C tests whenever the upgrade affects JWT handling.

## 7. JWT/OIDC/OAuth2: freeze identity rules, not just 200/403 outcomes

### 7.1. JWT: what to preserve

| Contract | Positive test | Negative test |
| --- | --- | --- |
| Signature/JWKS/`kid` | Token signed with valid test key | Wrong key, invalid signature, `kid` not found |
| Issuer | Exact `iss` per configuration | Different issuer is rejected |
| Audience | `aud` contains valid API audience | Wrong audience rejected **if validator requires it** |
| Time | Valid `nbf/exp` and clock skew | Expired/not-yet-valid token is rejected |
| Scope mapping | `scope` or `scp` produces right `SCOPE_...` | Missing/malformed scope does not auto-grant permission |
| Tenant and owner | Verified claim/membership matches data | Cross-tenant access returns no data |
| Error semantics | Valid token lacking permission → `403` | Unauthenticated token → `401` |

Do not assume every validator (especially audience) is auto-configured by Spring Boot to match product intent; tests must exercise the **actual configured validator**. For real-signed tokens, use a dedicated test key/JWKS, never a production private key. Also test key rotation and caching when the system depends on JWKS rotation.

```java
// Test converter in isolation; does not check JWS signature:
Jwt jwt = Jwt.withTokenValue("unsigned-test-fixture")
    .header("alg", "RS256")
    .subject("alice")
    .claim("scope", "reports:read")
    .build();

Collection<GrantedAuthority> permissions =
    jwtGrantedAuthoritiesConverter.convert(jwt);

assertTrue(permissions.stream()
    .map(GrantedAuthority::getAuthority)
    .anyMatch("SCOPE_reports:read"::equals));
```

`jwtGrantedAuthoritiesConverter` in the example must be the converter used by the application or the component being migrated, not a newly constructed default converter that production never calls. A green converter-level test **still does not replace** testing a Bearer token through the decoder.

### 7.2. OAuth2/OIDC Login: preventing upgrades from corrupting identity

Common invariants to include in the inventory:

- Authorization redirect carries the right registration, redirect URI, `state`, and PKCE when applicable.
- Callback rejects missing/mismatched `state`; session and authorization request are properly bound.
- OIDC ID Token is verified for issuer/audience/time and `nonce` when applicable.
- UserInfo/ID Token claims map to the right principal; account mapping uses a stable identifier (typically `issuer + subject`).
- Internal permissions come from a trusted source; roles are never elevated from an unverified claim.
- Locked users, missing memberships, tenant mismatches, or revoked permissions must be denied per policy.
- Post-login session, logout, cookies, and redirects must not leak tokens.

`oauth2Login()`, `oidcLogin()`, `mockOAuth2Login()`, and `mockOidcLogin()` help test controllers **once a principal exists**. To prove callback and ID Token validation, stand up a local mock IdP/JWKS and run the real HTTP flow in an integration test. Do not use principal helpers to conclude that `state`/`nonce`/signatures were checked.

### 7.3. OAuth2 outbound client: expired tokens and failure handling

If the application calls other APIs via `OAuth2AuthorizedClientManager` or `ReactiveOAuth2AuthorizedClientManager`, add these contracts:

| State | What to preserve |
| --- | --- |
| Valid access token | Reuse token according to authorized-client store and clock skew |
| Expired `client_credentials` | Acquire new token using the right grant; do not assume a refresh token exists |
| Authorization code with refresh token | Refresh with the right grant and persist rotated tokens when issued |
| Token endpoint returns `invalid_client`/`invalid_grant` | Do not call resource API with expired token; execute intended failure/eviction handling |
| Resource server returns `401 invalid_token` | Bounded evict/retry policy, no infinite loops |
| Resource server returns `403 insufficient_scope` | Do not treat refresh as a self-elevation mechanism |
| Two principals/registrations | Do not accidentally reuse another user's authorized client |

In these tests, keep the real manager/provider and mock the token endpoint/resource endpoint over local HTTP. Verify grant type, client authentication, Bearer header, call counts, and authorized-client service state before and after. `oauth2Client()` only prepares an existing client state; it does not verify token exchange itself.

## 8. CSRF, CORS, session, and logout: easily masked regressions

### 8.1. CSRF: test independently of authorization

A POST by an authenticated user with sufficient roles can still be rejected for missing CSRF in a session-cookie web app. Three independent cases are needed:

| Role | CSRF token | Outcome if CSRF is enabled | Meaning |
| --- | --- | --- | --- |
| Sufficient | Missing/invalid | `403` | CSRF filter is blocking |
| Insufficient | Valid | `403` | Authorization rule is blocking |
| Sufficient | Valid | `2xx` | Happy path passes both barriers |

MockMvc:

```java
// Servlet test fragment, assuming endpoint POST /portal/approvals/a-7
// requires ROLE_APPROVER and the application keeps CSRF enabled.
mvc.perform(post("/portal/approvals/a-7")
        .with(user("alice").roles("APPROVER")))
    .andExpect(status().isForbidden());

mvc.perform(post("/portal/approvals/a-7")
        .with(user("alice").roles("VIEWER"))
        .with(csrf()))
    .andExpect(status().isForbidden());
```

The success path test must add `with(csrf())`, mock the appropriate service, and assert status and side effects. In WebFlux, use `client.mutateWith(SecurityMockServerConfigurers.csrf())`. If the system has **Bearer-header-only** APIs with CSRF disabled by policy, do not force session CSRF tests onto that chain; inventory the matcher and whether credentials are automatically sent by browsers.

If a migration accidentally disables CSRF across the entire application, the "missing role still returns 403" test can remain green. Therefore **a test with sufficient role but missing CSRF is essential** to catch this exact regression.

### 8.2. CORS and preflight

CORS preflight is typically an `OPTIONS` request with `Origin` and `Access-Control-Request-Method`. When changing filter ordering or security config:

- Allowed origins/methods/headers must receive the proper CORS response.
- Untrusted origins must not receive unintended allow policies.
- Credentialed CORS must not use uncontrolled wildcards.
- Preflight must not require a session/JWT like a business request when configuration allows it.
- Actual requests must still pass authentication/authorization, even when preflight is accepted.

Do not merely assert `OPTIONS 200`. Check `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, allowed methods/headers, and the effect of combining browser credentials per contract.

### 8.3. Session, cookie, and logout

Verify invariants related to web sessions:

- `HttpOnly`, `Secure`, `SameSite` cookies and domain/path match design and real HTTPS environments.
- Session ID changes on login if required by the session fixation protection policy.
- A logged-out or timed-out user can no longer reuse the old session to access protected data.
- Concurrent sessions or remember-me are handled per defined policy.
- Logout clears or invalidates state appropriately; OAuth2 authorized clients also follow their own policy if used.
- `401/302`/cookie/`Location`/cache headers on expired sessions match the contract.

Principal-mocking helpers like `@WithMockUser` or `oauth2Login()` do not prove the full session cookie flow. For those properties, run an HTTP request sequence that stores and resends cookies/sessions, or an appropriate browser-level integration test.

### 8.4. HTTP security headers

When changing filter chains, verify headers committed by the product (e.g., CSP, HSTS, `X-Content-Type-Options`, frame-ancestors or frame options). Headers can depend on HTTPS, response path, and custom configuration. Do not assume Spring Security always enables every header at your desired strictness; preserve **the application's approved values**.

## 9. Reactive migration: same policy, different context and test infrastructure

Migrating from Servlet to WebFlux or upgrading the Reactive stack requires checking two layers:

1. `SecurityWebFilterChain` and request authorization equivalent to the HTTP policy.
2. `ReactiveSecurityContextHolder` along with per-subscription method security, without implicitly relying on Servlet ThreadLocal.

### 9.1. Configuring WebTestClient with real security infrastructure

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReportsReactiveContractIT {
    @Autowired ApplicationContext applicationContext;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
            .bindToApplicationContext(applicationContext)
            .apply(SecurityMockServerConfigurers.springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void userWithScopeCanRead() {
        client.mutateWith(
                SecurityMockServerConfigurers.mockJwt()
                    .jwt(token -> token.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_reports:read")))
            .get()
            .uri("/api/reports/r-7")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void missingScopeIsForbidden() {
        client.mutateWith(
                SecurityMockServerConfigurers.mockJwt()
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_profile")))
            .get()
            .uri("/api/reports/r-7")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

This example assumes a real WebFlux handler and service, a repository fixture returning data for `r-7` in the allowed case, and a correspondingly configured `SecurityWebFilterChain`. Do not infer WebFlux test behavior from `MockMvc` because `SecurityFilterChain` and `SecurityWebFilterChain` use different infrastructure. `mockJwt()` tests authorization with a simulated token; it does not test JWT signature/decoder.

### 9.2. Reactive method security with StepVerifier

```java
@Configuration
@EnableReactiveMethodSecurity
class ReactiveMethods {
}

@Service
class ExportService {
    @PreAuthorize("hasAuthority('SCOPE_exports:run')")
    public Mono<String> export() {
        return Mono.just("exported");
    }
}
```

Test through Spring TestContext:

```java
@SpringBootTest
class ExportSecurityContractIT {
    @Autowired ExportService exportService;

    @Test
    @WithMockUser(authorities = "SCOPE_exports:run")
    void allowed() {
        StepVerifier.create(exportService.export())
            .expectNext("exported")
            .verifyComplete();
    }

    @Test
    @WithMockUser(roles = "VIEWER")
    void forbidden() {
        StepVerifier.create(exportService.export())
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
```

`@WithMockUser` in Reactive tests requires Spring Security Test/Reactor Context integration from Spring TestContext. The service bean must be Spring-managed for the interceptor to execute. An unsubscribed publisher does not provide sufficient evidence of the permission outcome. If tests call through HTTP, also use WebTestClient to check how exceptions are translated into responses.

### 9.3. Context propagation and asynchronous execution

Verify that reused worker threads do not carry Alice's `SecurityContextHolder` to Bob in Servlet/`@Async`, and that multiple Reactor subscriptions running on the same scheduler do not share principals. Do not use `MODE_INHERITABLETHREADLOCAL` as a blanket fix for thread pools; use task-level `DelegatingSecurityContext...` wrappers where appropriate.

Regressions should test Alice → Bob → anonymous in a deterministic sequence, verifying no cross-tenant permissions or data leak. In Reactive, attach context per subscription using `ReactiveSecurityContextHolder.withAuthentication(...)` when testing pipeline logic, rather than spawning a detached `subscribe()` and relying on ThreadLocal.

## 10. Preserving data policies: a controller 200 is not enough

A security policy can keep the same HTTP status while losing data constraints. For example, `/api/reports/r-7` may still return 200 for Alice after an upgrade, yet the repository query dropped the tenant filter and also returns Bob's report.

When inventorying POL-17, include **adversarial** fixtures:

```text
tenant-a:
  alice -> report-a1 (allowed)
  bob   -> report-a2 (same tenant, wrong owner)

tenant-b:
  alice -> report-b1 (same username, wrong tenant)
  carol -> report-b2 (different tenant, wrong owner)
```

Verify at two boundaries:

- Controller/service: does it pass the right subject/local user ID, tenant, and resource ID to the repository? Use mocks with exact argument matchers.
- Persistence: does the real query filter by tenant/owner/soft delete/membership? Seed the database and assert out-of-scope records are never returned.

Do not mock the entire repository with `when(findById(any())).thenReturn(otherTenantRecord)` and call that an isolation test. If the product uses row-level security, connection-pool tenant variables, or database policies, write integration tests compatible with the active engine/connection lifecycle.

## 11. Negative test cases you cannot skip in a migration

| Surface | Positive case | Negative case that catches regressions |
| --- | --- | --- |
| HTTP authorization | User with right role/scope hits valid path | Anonymous, missing scope, different HTTP method, boundary paths |
| Method security | Service bean with valid permission | Missing permission, self-invocation/proxy bypass, data ownership |
| CSRF | Session POST with sufficient role + token | Session POST with sufficient role but missing/invalid token |
| JWT | Validly signed token with right scope | Invalid signature/issuer/audience/time, missing scope |
| Opaque token | Introspection active=true | active=false, introspection timeout or error |
| OAuth2 login | Callback with valid state/session | Wrong state, missing code, login error, disabled account |
| OIDC | Valid ID Token claims | Wrong nonce/issuer/audience/signature |
| OAuth2 outbound | Acquire token and resource 200 | Token endpoint 400/401/503; resource 401/403 |
| CORS | Allowed origin and valid preflight | Untrusted origin or disallowed method |
| Session | Log in then access resource | Logged-out/expired session cannot be reused |
| Multi-chain | Each area selects right chain | Broad rule accidentally allows sensitive area |
| Data isolation | Matching tenant and owner | Wrong tenant, wrong owner, guessable ID, soft-deleted |
| Async/Reactive | User A sees A's data | B/anonymous reuses worker without inheriting A's identity |
| Error handling | Errors classified without leaking secrets | Exception/timeout does not bypass authorization |

For write requests, beyond response status, verify **zero side effects** when blocked: no write repository calls, no emitted events, no outbound commands. A `403` returned after a dangerous action has already executed is not a valid security contract.

### 11.1. Why simply comparing total pass/fail counts is insufficient

Test A before an upgrade might return `403` because of CSRF; after the upgrade it also returns `403`, but because of a missing role. The green test count is unchanged, yet CSRF protection has been disabled. Likewise, an expired token returning `401` in both versions could happen because the decoder broke for **all** tokens.

Therefore tests need **controls**: the same endpoint with valid permissions/valid CSRF must succeed; a case missing a single condition must be rejected for that specific condition. That is why the regression suite needs positive/negative pairs and reason verification where needed.

## 12. Managing intentional changes and upgrade evidence

Not every difference is a bug. For example, a team might intentionally move anonymous APIs from `302` to `401`, switch `ROLE_ADMIN` to `SCOPE_reports:write`, or tighten CSRF/session rules.

Record each change in a table:

| ID | Old behavior | Desired new behavior | Reason | Evidence |
| --- | --- | --- | --- | --- |
| CHG-01 | Anonymous API redirects to login | API returns `401` with Bearer challenge | New JSON client contract | Anonymous 401 test, web login still redirects |
| CHG-02 | `ROLE_ADMIN` reads all tenants | Only assigned tenant | Fix data isolation bug | Repository + HTTP cross-tenant tests |
| CHG-03 | Session POST lacks CSRF check | Requires valid CSRF | Strengthen browser protection | Missing/valid CSRF tests |

An approved change should update expected results with a documented reason. An unapproved difference must be investigated—never blindly change assertions to make tests green.

### 12.1. Running the same contract tests before and after

1. **Current version:** run the contract test suite, recording statuses, notable headers/cookies/redirects, side effects, and fixtures.
2. **Freeze test data:** use controlled IDs, roles, keys, clocks, and a local mock IdP.
3. **Upgrade dependencies/configuration in a branch:** avoid changing business logic simultaneously unless necessary.
4. **New version:** rerun the same contract tests; compare differences by policy ID, not merely by exception class name.
5. **Analyze differences:** classify as `APPROVED_CHANGE`, `REGRESSION`, or `FLAKY_TEST`; investigate root causes.
6. **Add tests for new APIs:** when migration swaps mechanisms, verify coverage has not dropped or omitted a filter.
7. **Pre-release verification:** run integration and smoke tests across the required deployment topology (proxy, TLS, IdP stub, cookies).
8. **Canary/rollback:** monitor login success rate, anomalous 401/403s, token failures, and audits; roll back if defined thresholds are breached.

Do not treat "JWT helper tests are green" as sufficient release criteria if the change touches decoders; do not treat green MockMvc contracts as proof for Reactive WebFilters after an architecture switch.

### 12.2. Version contract tests should not depend on internal details

Certain exception stack traces, implementation class names, log lines, or non-contract header ordering can change between versions. Regressions should assert:

- Public HTTP responses and meaningful security fields/headers.
- Access allow/deny decisions.
- Principal/authorities per contract.
- Zero side effects when denied.
- Post-request session/authorized client/DB state.
- When required: protocol requests to token endpoint/JWKS/IdP stub.

Only assert an implementation class name if it is genuinely part of the module's contract under test. A test failing because an internal exception was renamed is not necessarily a security regression; conversely, an auth-flow change that drops audience validation is a regression even if the exception type stays the same.

## 13. Sample inventory handoff table for the upgrade team

A summary table for code review can look like this:

| Policy | Preserve or change? | Pre-upgrade tests | Post-upgrade tests | Approver |
| --- | --- | --- | --- | --- |
| POL-01/02 — Chain/matcher | Preserve | Path boundary + method matrix PASS | PASS / Regression | Security owner |
| POL-03/04 — 401/403/role | Preserve | Anonymous/role/scope tests PASS | PASS / Regression | API owner |
| POL-05 — Method security | Preserve | `@PreAuthorize` + no-side-effect PASS | PASS / Regression | Service owner |
| POL-08 — JWT decoder | Preserve | Signed JWT/JWKS PASS | PASS / Regression | Identity owner |
| POL-10 — OIDC login | Preserve | State/nonce/callback PASS | PASS / Regression | Identity owner |
| POL-11 — OAuth2 client | Preserve | Token reuse/refresh/errors PASS | PASS / Regression | Integration owner |
| POL-12 — CSRF | Preserve / Approved change | Valid/missing token matrix PASS | PASS / Regression | Web owner |
| POL-17 — Tenant isolation | Preserve / Tighten | DB/query negative tests PASS | PASS / Regression | Data owner |
| POL-18 — Async/Reactive | Preserve | Alice/Bob/anonymous PASS | PASS / Regression | Runtime owner |

Do not mark PASS before actually running and verifying in the corresponding environment. This table is a **handoff template**, not a claim that any specific project has tested or approved any policy.

## 14. Common mistakes when building an inventory and upgrading

| Symptom | Typical mistake | Remediation |
| --- | --- | --- |
| Tests compile, sensitive URL returns 200 | Matcher or chain does not cover the URL | Check `securityMatcher`, `requestMatchers`, `@Order`, fallback chain |
| All anonymous requests switch from 401 to 302 | Different entry point/chain selected | Compare API vs browser login baseline |
| Unauthorized POST returns 403, so policy looks intact | CSRF blocked it first | Add valid CSRF when testing roles, and test missing CSRF separately |
| JWT tests pass, yet forged signatures are accepted | Only `jwt()`/`mockJwt()` used | Test real signed Bearer tokens + decoder/validator |
| Switching `hasRole` to `hasAuthority` breaks permissions | Mismatched `ROLE_`/`SCOPE_` prefix | Check actual authority mapping |
| `@PreAuthorize` does not run | Missing method security or mocked bean | Test real Spring bean through proxy |
| Cross-tenant data still returns 200 | Tested only one owner or mocked query too broadly | Seed adversarial data, test real repository |
| OIDC principal is right, yet callback fails | `oidcLogin()` helper skips the protocol | Mock IdP HTTP flow with state/nonce/ID Token |
| Repeated token issuance after upgrade | Authorized client store/principal/clock skew changed | Test manager/provider and token request counts |
| WebFlux test reads wrong user | Used Servlet ThreadLocal inside pipeline | Use Reactor Context, StepVerifier, WebTestClient |
| Real server test ignores `@WithMockUser` | Identity annotations do not cross TCP | Send real credentials/cookies/Bearer tokens |
| Test/runtime version mismatch | Unsynchronized dependency overrides | Manage versions via Boot BOM or controlled dependency graph |
| Expectations updated so all tests pass | Regressions treated as normal changes | Require approval for every security behavior change |
| Flaky CI tests | Depends on wall-clock time, fixed ports, shared JWKS/cache | Pin fixtures, isolate state, use local endpoints |

## 15. Hands-on exercise: preserving policies across a Spring Security upgrade

Create a sample application containing:

- A JWT API `GET /api/reports/{id}` requiring `SCOPE_reports:read` with owner/tenant checks.
- A web UI using session login where `POST /portal/approvals/{id}` requires `ROLE_APPROVER` and CSRF.
- An export service using `@PreAuthorize`, with a `Mono/Flux` variant if the app uses WebFlux.
- A `client_credentials` OAuth2 client calling a local resource API, backed by an authorized-client store.

Proceed in sequence:

1. List applicable policies from POL-01 to POL-20; add owners, invariants, and test evidence.
2. On the old version, write MockMvc tests `401/403/200/404` for the JWT API; assert tenant/owner and no-side-effect.
3. Add real signed JWT/JWKS tests to verify signature, issuer, audience, and expiry; do not use `jwt()` in place of the decoder.
4. For the web session, test POST with sufficient role missing CSRF → 403; missing role with CSRF → 403; both valid → success.
5. For method security, test the real Spring service bean with and without authority; ensure the denied branch never calls the write repository.
6. For the OAuth2 client, mock the token endpoint/resource API over local HTTP; test valid token, expired token, `invalid_client`, and downstream `401/403`.
7. If upgrading WebFlux, write WebTestClient + `springSecurity()` and StepVerifier for Reactive Method Security, comparing outcomes by contract rather than copying Servlet code.
8. Run the same contract test suite after upgrading, record changed policies, and classify as approved change/regression.
9. Seed Alice/Bob in two tenants, run cross-permission tests, and verify no identity leakage across reused workers.
10. Write a handoff report: source/target versions, proven policies, uncovered gaps, intentional changes, and rollback criteria.

**Success criteria:** No critical policy is proven solely by compiling tests or a single 200 happy path. Negative cases distinguish the exact failure cause; real components requiring verification are not mocked away; post-upgrade differences have documented reasons and approvers.

## 16. Final checklist before accepting the new version

```text
[ ] Policy catalog has owners, scope, and expected behavior
[ ] All URL areas have matching chains and matchers, with boundary path tests
[ ] Anonymous/insufficient permissions return proper statuses and headers
[ ] Allow and deny tests exist for roles, scopes, owners, and tenants
[ ] Method security executes through real Spring beans
[ ] JWT decoder/validator tested with signed test tokens where applicable
[ ] OAuth2/OIDC callback, state/nonce, and mapping tested where applicable
[ ] OAuth2 client grant, refresh, expiry, and errors have HTTP contract tests
[ ] CSRF, CORS, session, logout, and headers verified per policy
[ ] WebFlux/async does not leak SecurityContext across subscriptions/tasks
[ ] Zero side effects when authentication/authorization fails
[ ] Isolated fixtures, no production secrets/tokens in test artifacts
[ ] All behavior changes approved, test expectations updated with justification
[ ] Baseline and post-upgrade reports comparable by policy ID
[ ] Smoke tests and rollback plan fit for the target release environment
```

**Remember:** A security-successful Spring Security upgrade is not judged solely by a green build. Before upgrading, **list the policies to preserve as testable contracts**, from routes/roles to JWT/OIDC, CSRF, sessions, data isolation, and Reactive context. After upgrading, rerun the same **allowed, denied, and error** cases, distinguishing where `spring-security-test` helpers merely pre-set a principal from where real filters/decoders/protocols have been verified. Accept differences only when they represent documented and approved intentional security changes.
