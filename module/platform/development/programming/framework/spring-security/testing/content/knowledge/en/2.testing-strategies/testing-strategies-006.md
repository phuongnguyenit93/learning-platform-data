# Separating Authorization Policy Tests from Authentication Mechanism Tests

> **Chapter:** Testing Strategies  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. Content uses `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mock JWT/OAuth2/OIDC.

## 1. Two Distinct Security Questions

When a request arrives at a protected endpoint, the application must answer two questions in logical order:

1. **Authentication:** who does this request represent? Is the identity proof valid?
2. **Authorization:** is the authenticated principal permitted to perform this action on this specific resource?

Example from a reporting application:

- A user submits a valid username/password. The authentication provider verifies credentials and creates an `Authentication` representing user `an`.
- User `an` holds authority `REPORT_READ`. The authorization policy permits `GET /api/reports`.
- User `binh` also logs in successfully, yet holds only `ORDER_READ`. The exact same request is denied due to lacking `REPORT_READ`.
- Someone who sends no credentials has no authenticated principal, so evaluation never reaches “are they allowed to read reports?”.
- Someone who sends a wrong password is not treated as `an`, even though account `an` has permission to read reports.

**Authentication establishes an accepted identity; authorization decides what that identity may do.** The two steps are closely related yet require different test suites.

### Conceptual Decision Flow

```mermaid
flowchart TD
    A["HTTP request"] --> B{"Credentials or context identity present?"}
    B -- "No" --> C["Anonymous / entry point"]
    B -- "Yes" --> D["Authentication mechanism"]
    D --> E{"Credentials valid?"}
    E -- "No" --> F["Authentication failure"]
    E -- "Yes" --> G["Authenticated principal"]
    G --> H["Authorization policy"]
    H --> I{"Sufficient permission for action and resource?"}
    I -- "No" --> J["Access denied"]
    I -- "Yes" --> K["Allow processing"]
```

This diagram is a conceptual model. A public endpoint may let anonymous callers proceed; the CSRF filter or other request-protection filters may reject before authorization rules are evaluated. Therefore, tests must clarify **which mechanism is under test**.

## 2. Distinguishing by Inputs and Evidence

| Criterion | Authentication Testing | Authorization Testing |
|---|---|---|
| Question | Are credentials/identity proof valid? | Is the principal permitted to act? |
| Key inputs | Password, Basic header, session, Bearer token, OAuth2/OIDC response | Accepted `Authentication`, authorities, claims, resource, action, context |
| Components usually kept real | Authentication filter/provider, `PasswordEncoder`, `UserDetailsService`, decoder/validator, or login flow | Request authorization matchers, method-security interceptor, owner/tenant policy |
| What can be mocked | User store DB or external boundary IdP/JWKS when not the target | Principal/`SecurityContext`/already-authenticated JWT to isolate policy |
| Commonly observed outcomes | Authentication success/failure, challenge/redirect, session/token issued or not | `200`/`403`/`404` per policy, data accessed or blocked |
| Suitable helpers | `httpBasic()` sending credentials; real login requests; Bearer header through decoder | `@WithMockUser`, `user()`, `mockUser()`, `jwt()`, `mockJwt()` |
| Cannot prove by itself | An anonymous `401` does not prove the password encoder is right | A mock principal with read permission does not prove passwords/tokens are really verified |

**The same HTTP status can represent different evidence.** A request without credentials and a request with a wrong password both commonly receive `401` in a Basic API. An authenticated request missing an authority commonly receives `403`. Inspect inputs and execution paths rather than classifying tests by status code alone.

### An Authentication Object Is Not a Credential

`Authentication` in Spring Security is an abstraction holding the principal, credentials, authorities, and authentication status. When a test uses `@WithMockUser`, `user()`, or `jwt()`, it supplies a mock authentication to the security context or request. That does not mean the system verified a password or token signature.

Conversely, an HTTP Basic header is merely client-supplied input. It must be parsed by a filter into an authentication token, then verified by a provider. A Bearer JWT must be accepted by the decoder/validators before the resource server constructs an authentication.

## 3. Locking Down the Test Contract for an API

Suppose a Servlet application exposes `GET /api/reports`:

- Only holders of authority `REPORT_READ` may read.
- The application uses HTTP Basic in this example.
- `UserDetailsService` has user `an` with a valid fixture password and authority `REPORT_READ`.
- User `binh` has a valid fixture password yet holds only `ORDER_READ`.
- The API returns `401` for anonymous requests or invalid Basic credentials, `403` for authenticated users lacking permission, and `200` for authorized users.

Matrix:

| ID | Input | Authentication | Authorization | Expected HTTP |
|---|---|---|---|---|
| A01 | No `Authorization` header | Unauthenticated | Not evaluated | `401` |
| A02 | Basic `an` + wrong password | Failed | Not evaluated | `401` |
| A03 | Basic `an` + right password | Succeeded | Has `REPORT_READ` | `200` |
| A04 | Basic `binh` + right password | Succeeded | Missing `REPORT_READ` | `403` |
| A05 | Mock principal `an` + `REPORT_READ` | Mocked success | Allowed | `200` |
| A06 | Mock principal `binh` + `ORDER_READ` | Mocked success | Denied | `403` |

A01–A04 are authentication + authorization cases traveling through the real Basic authentication path. A05–A06 isolate the policy using mock identities. Both can coexist in the test suite without duplicating purpose.

**Key rule:** when testing authorization, set up valid authentication conditions so the test does not stop at an earlier gate. When testing authentication, never pre-populate a mock principal and conclude that passwords or tokens were verified.

## 4. Testing Authentication: Valid and Invalid Credentials

### 4.1. HTTP Basic with MockMvc

`httpBasic(username, password)` in `spring-security-test` attaches a Basic header to the request. When the request passes through a filter chain with HTTP Basic and a real authentication provider, Spring Security processes credentials just like a normal request.

Example application configuration:

```java
@Configuration
@EnableWebSecurity
class ReportSecurityConfig {

    @Bean
    SecurityFilterChain reportChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("REPORT_READ")
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    @Bean
    UserDetailsService users(PasswordEncoder encoder) {
        UserDetails reader = User.withUsername("an")
            .password(encoder.encode("correct-password"))
            .authorities("REPORT_READ")
            .build();

        UserDetails ordinary = User.withUsername("binh")
            .password(encoder.encode("binh-password"))
            .authorities("ORDER_READ")
            .build();

        return new InMemoryUserDetailsManager(reader, ordinary);
    }
}
```

Authentication test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class BasicAuthenticationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousRequestIsChallenged() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void wrongPasswordIsRejected() throws Exception {
        mvc.perform(get("/api/reports")
                .with(httpBasic("an", "wrong-password")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void correctPasswordAuthenticatesReader() throws Exception {
        mvc.perform(get("/api/reports")
                .with(httpBasic("an", "correct-password")))
            .andExpect(status().isOk());
    }
}
```

This code assumes the controller, filter chain, and user store are in the same application context. Imports are omitted; `httpBasic` comes from `SecurityMockMvcRequestPostProcessors`. Do not disable filters with `@AutoConfigureMockMvc(addFilters = false)` when the goal is to test authentication filters.

An in-memory user store can be suitable for testing password authentication without a real DB. In this test, `UserDetailsService` and `PasswordEncoder` execute; only persistence is replaced by a fixture. If the goal is to test JDBC/JPA account lookup, include user-store persistence in the integration scope.

### 4.2. Do Not Use @WithMockUser to Test Passwords

The following tests **authorization**, not authentication:

```java
@Test
@WithMockUser(username = "an", authorities = "REPORT_READ")
void readerCanAccessReport() throws Exception {
    mvc.perform(get("/api/reports"))
        .andExpect(status().isOk());
}
```

Spring Test populates the security context with an already-authenticated principal. No password ever passes through `AuthenticationManager` or `PasswordEncoder.matches`. Therefore, this test cannot catch bugs such as:

- Misconfigured password encoder.
- `UserDetailsService` failing to find the user.
- Authentication provider rejecting valid credentials.
- Authentication filter failing to parse the header properly.

Use it when the target is the `REPORT_READ` rule, and send real credentials when the target is password verification.

### 4.3. Form Login and Account Status

For form login, tests must send requests to the real login-processing URL with the parameters configured by the app, typically `username` and `password`. You can use the `formLogin()` helper to build requests matching Spring Security defaults; if the app customizes the URL or field names, tests must match the real configuration.

Beyond wrong passwords, authentication mechanisms can reject a user because:

- Account is locked (`locked`).
- Account is disabled (`disabled`).
- Account is expired (`account expired`).
- Credentials are expired (`credentials expired`).

If these statuses are part of the product policy, create corresponding user fixtures and send requests through the real provider. Do not mock the provider to return a failure, as that only tests how the app handles a pre-fabricated failure result.

When verifying login errors, avoid leaking whether a username exists. External contracts usually return generic error messages; tests should not require responses to distinguish “username exists but wrong password” from “username does not exist” if that creates user enumeration.

## 5. Testing Authorization: Feeding an Authenticated Principal into Policy

When the goal is “only users with `REPORT_READ` may view”, we do not need to repeat password authentication across every permission combination. Use mock identities to test policy:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportAuthorizationTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(username = "an", authorities = "REPORT_READ")
    void reportReaderIsAllowed() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "binh", authorities = "ORDER_READ")
    void authenticatedUserWithoutReportAuthorityIsForbidden()
            throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isForbidden());
    }
}
```

Here, both tests begin from an established principal. What varies is the authority. The pair shows that the policy distinguishes the required permission.

### Roles and Authorities Must Match Policy

- `@WithMockUser(roles = "ADMIN")` creates authority `ROLE_ADMIN`.
- `@WithMockUser(authorities = "ADMIN")` creates exact authority `ADMIN`.
- `hasRole("ADMIN")` typically checks `ROLE_ADMIN`.
- `hasAuthority("REPORT_READ")` checks exact `REPORT_READ`.

Do not use `roles` to fake an arbitrary authority if code checks a different string. A test might pass due to mismatched mock permissions or fail to exercise the intended rule.

### When to Use the Request Post-Processor user()?

`user("an").authorities(...)` creates an authentication scoped to a single request:

```java
mvc.perform(get("/api/reports")
        .with(user("an")
            .authorities(new SimpleGrantedAuthority("REPORT_READ"))))
    .andExpect(status().isOk());

mvc.perform(get("/api/reports")
        .with(user("binh")
            .authorities(new SimpleGrantedAuthority("ORDER_READ"))))
    .andExpect(status().isForbidden());
```

This approach is convenient when testing multiple principals inside one test method or writing data-driven tests. It is still mock authentication and never calls the authentication provider.

## 6. Checking Permissions on Methods and Resources

Authorization can be enforced across multiple layers:

| Layer | Example | Required Evidence |
|---|---|---|
| URL/request | `authorizeHttpRequests` | Request matchers for the exact path and HTTP method |
| Method security | `@PreAuthorize`, `@PostAuthorize` | Calling the bean through a Spring proxy/interceptor |
| Resource/business policy | Owner, tenant, object status | Specific resource checked against the authenticated principal |

Example service:

```java
@Service
class InvoiceService {

    @PreAuthorize("hasAuthority('INVOICE_READ')")
    public Invoice read(String id) {
        return repository.findById(id).orElseThrow();
    }
}
```

If a test intends to prove `@PreAuthorize`, do not call `new InvoiceService(...)` and do not mock `InvoiceService`. Load method security and invoke the Spring-managed bean; the repository can be mocked. Use a principal lacking permission to confirm the access-denied exception is thrown before the repository is called.

With owner/tenant controls, roles may be identical while resources differ:

- `an` and `binh` both hold `ORDER_READ`.
- Order `42` belongs to `an`; order `43` belongs to `binh`.
- `binh` reading order `43` is allowed; reading order `42` is denied by policy.

This is **object-level authorization**, not authentication. Use `@WithMockUser` or `user()` to set the principal, while keeping the policy and the real owner/tenant lookup under test.

## 7. JWT: Separating Token Verification from Scope-Based Authorization

With an OAuth2 Resource Server, a Bearer JWT goes through at least two stages:

1. **Authentication:** token has valid structure/signature, is unexpired, and satisfies validators (issuer, audience if configured). The decoder produces a `JwtAuthenticationToken`.
2. **Authorization:** authorities are mapped from scopes/claims and evaluated by matchers or method security.

Example matrix:

| ID | Bearer Token | Authentication | Authorization | Expected |
|---|---|---|---|---|
| J01 | No token | Unauthenticated | — | `401` |
| J02 | Valid token with `reports.read` | Succeeded | Has scope | `200` |
| J03 | Valid token with only `reports.write` | Succeeded | Missing read scope | `403` |
| J04 | Token with bad signature | Failed | — | `401` |
| J05 | Expired token | Failed | — | `401` |
| J06 | Token with wrong issuer or audience per configured validator | Failed | — | `401` |

### Scope-Based Authorization: Use Mock JWT

Servlet:

```java
mvc.perform(get("/partner/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());

mvc.perform(get("/partner/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.write"))))
    .andExpect(status().isForbidden());
```

Reactive:

```java
client.mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_reports.read")))
    .get().uri("/partner/reports")
    .exchange()
    .expectStatus().isOk();
```

`jwt()` and `mockJwt()` are helpful for testing authorization against pre-built authorities/claims. However, supplying `authorities(...)` directly neither proves that `JwtAuthenticationConverter` maps claims properly nor verifies token signature or expiration.

### JWT Authentication: Use Real Decoder/Validators

To test J04/J05/J06, send an `Authorization: Bearer ...` header through the real resource server and let `JwtDecoder` or `ReactiveJwtDecoder` validate the token. Construct structurally sound tokens tailored to each test:

- Token with an invalid signature while other claims are valid.
- Token with a valid signature yet an expired `exp`.
- Token with a valid signature yet an untrusted `iss`.
- Token with a valid signature/issuer yet an `aud` missing the audience required by the API (if audience validation is configured).

A random string is insufficient to prove “expired tokens are blocked”; it may fail earlier during parsing. Each test should vary one factor from a valid token and include a valid-token control case.

## 8. OAuth2 and OIDC: Mock Login vs. Protocol Testing

`oauth2Login()` and `oidcLogin()` (Servlet), and `mockOAuth2Login()` and `mockOidcLogin()` (Reactive), help create an already-logged-in principal/claims for authorization testing:

- A user with a `groups` claim matching the admin authority gains access.
- A user without that claim is denied.
- If policy uses `preferred_username` or `email` to link an internal account, the mock principal must provide the exact claim/attribute the real code reads.

These helpers do not by themselves prove:

- Redirecting to the right authorization endpoint.
- `state` and `nonce` validation.
- Exchanging an authorization code for tokens.
- ID token signature, issuer, and audience validity.
- Callback handling and session creation across the protocol.

If the goal is the OAuth2/OIDC protocol itself, write integration/E2E tests with client registration and a test IdP with deterministic behavior. You may mock the IdP at the system boundary to avoid external provider dependencies, while keeping the OAuth2 client, callback handler, and validations under test real.

## 9. Sessions, SecurityContext, and Persisted Identity

Authentication does not exist only on the first request. Session-based applications can store the security context so subsequent requests reuse the logged-in identity.

Questions to verify depending on policy:

- Does successful login create the right session/security context?
- Does a subsequent request with that session cookie carry the expected principal/authorities?
- Does logout invalidate the session or clear the security context as configured?
- Does an expired session return subsequent requests to anonymous state?
- Is session fixation protection properly configured, rotating the session ID upon login when policy requires?

`@WithMockUser` does not test session saving or restoration. To test sessions, perform a real login request through MockMvc/HTTP client, carry cookies/sessions across requests, and observe state after logout/expiration. `SecurityContextHolder` accesses the context in Servlet according to configuration; Reactive uses `ReactiveSecurityContextHolder` and the Reactor context. Do not use a ThreadLocal test to conclude context propagates properly in a Reactive pipeline.

## 10. CSRF Is an Independent Request-Protection Layer

CSRF is neither authentication nor business authorization. An authenticated user with the right authority can still be blocked for lacking a CSRF token when using automatically attached credentials such as session cookies.

For `POST /api/reports/export`:

| Principal | Authority | CSRF | Goal | Expected |
|---|---|---|---|---|
| Anonymous | — | Valid or missing | Authentication | `401`/redirect per entry point |
| Valid user | Missing `REPORT_EXPORT` | Valid token | Authorization | `403` |
| Authorized user | `REPORT_EXPORT` | Missing/invalid token | CSRF | `403` |
| Authorized user | `REPORT_EXPORT` | Valid token | Allowed | `2xx` |

When testing authorization on a `POST`, supply valid CSRF so the CSRF filter does not mask the permission result. When testing CSRF, keep authentication and authority valid so the token is the sole differing variable.

Servlet uses `with(csrf())` or `csrf().useInvalidToken()`; Reactive uses `mutateWith(csrf())`. These helpers supply token inputs for the test while the CSRF filter still executes. For stateless Bearer APIs, determine the CSRF policy separately based on the real credential model.

## 11. Classifying Errors and Statuses per Contract

Common statuses in APIs:

| Situation | Common Status | Meaning |
|---|---|---|
| No credentials provided for a protected resource | `401` | Authentication required |
| Wrong/expired/invalid credentials | `401` | Authentication failed |
| Valid authentication, missing authority | `403` | Authorization denied |
| Resource does not exist or intentionally hides access rights | `404` | Per resource policy |
| Authorized request blocked by business state | `409` or custom contract | Not synonymous with missing permission |
| Form login requires sign-in | Often `302` | Redirect to login page |

Never claim `401` and `403` are mandatory codes in every application. Authentication entry points, access denied handlers, form login, API gateways, and resource-hiding policies can change the response. Tests must assert status, headers, and body according to **the application's contract**.

A wrong-password request should never be treated as “authenticated yet lacking permission”. A valid user missing an authority should not be described as “wrong credentials”. Accurate classification keeps logs, metrics, and tests aligned with root causes.

## 12. Organizing the Test Suite Without Repeating Full Authentication

An effective test suite divides responsibilities:

| Test Group | Identity Data | Components Kept Real | Where to Focus Volume |
|---|---|---|---|
| Authentication mechanism | Real credentials or real tokens | Provider/encoder, decoder/validators, login flow | Cover success, failure, and account states |
| Authorization policy | Mock principal/claims | Matchers, method security, resource policy | Many role/authority/owner/tenant combinations |
| HTTP integration | Mock or real credentials depending on target | Filter chain + controller/service integration | Wiring between security and business layers |
| Session/OAuth2/OIDC flow | Cookies/tokens produced by the flow | Login, callback, context persistence, logout | A few key journeys |
| Side-effect protection | Per-case principal | Appropriate service/repository or gateway | Denied write operations |

You do not need to test a wrong password for every authority. Test the authentication provider once across meaningful credential forms and account states; then use mock principals to run the broader authorization matrix. Conversely, never rely solely on mock principals and conclude that password/JWT/OIDC mechanisms work.

### Naming Tests to Express Intent

```text
Authentication:
  basic_wrongPassword_isRejected
  basic_correctPassword_createsAuthenticatedRequest
  jwt_expiredToken_isRejectedByDecoder
  accountDisabled_cannotAuthenticate

Authorization:
  reportReader_canReadReports
  orderReader_cannotReadReports
  owner_canReadOwnOrder
  anotherTenant_cannotReadOrder

Request protection:
  authenticatedPost_withoutCsrf_isRejected
  authorizedPost_withCsrf_isAllowed

Session / protocol:
  logout_invalidatesSession
  oidcCallback_createsExpectedPrincipal
```

Test names should state the layer under test and the input variable. A test named `invalidUserCannotAccess` is too vague: it does not tell whether the user does not exist, the password is wrong, or a valid user lacks permission.

## 13. Common Test Design Mistakes

**Using `@WithMockUser` for authentication.** The annotation provides mock authentication; it does not verify passwords or tokens. Send credentials through the filter/provider or Bearer tokens through a real decoder.

**Using real credentials in every authorization test.** This slows tests down and couples every permission test to the password store. When testing policy alone, construct a mock principal with specific authorities.

**Mocking `AuthenticationManager` or `AuthorizationManager` itself.** If the manager is the target under test, stubbing its return value removes the very logic you want to prove. Mock lower-level dependencies like a user store or external data source when appropriate.

**Testing only anonymous access.** An endpoint might require login yet allow every logged-in user through. Add an authenticated-without-authority case.

**Testing only JWT scopes with `mockJwt`.** That test checks neither signature, issuer, audience, nor expiration. Separate decoder integration tests.

**Using a POST test missing CSRF to prove insufficient permission.** The CSRF filter may reject before authorization runs. Supply a valid token when testing policy.

**Mocking a service annotated with `@PreAuthorize`.** The method-security interceptor does not run on a mock. Call the real Spring-managed bean through its proxy.

**Disabling filters to make tests pass.** When filters are turned off, tests do not prove request security.

**Failing to verify rejected writes.** `403` alone does not prove there were no side effects. For write operations, verify the repository, events, or gateway were untouched.

## 14. Exercise: Testing Authentication and Authorization of a Payment API

The application has two access surfaces:

- Web admin using form login/session.
- Partner API using an OAuth2 Resource Server with JWT.

Policy:

- `GET /admin/payments` requires `PAYMENT_READ`.
- `POST /admin/payments/{id}/refund` requires `PAYMENT_REFUND`, same tenant, and payment in `SETTLED` status; session requests require CSRF.
- `GET /partner/payments` requires a JWT with scope `payments.read`.
- Tokens must have a trusted issuer, matching audience, and not be expired.

Design the test groups:

1. **Authentication:** valid/invalid form login password; locked/disabled user; JWT missing token, bad signature, expired, wrong issuer/audience. State which components must run for real.
2. **Authorization:** authenticated principal with/without `PAYMENT_READ`; authorized user in a different tenant; payment belonging to another tenant. Use mock principals/JWTs when policy is the target.
3. **CSRF:** authorized user missing token; unauthorized user with valid token; authorized user with valid token. State which cases test CSRF and which test authorization.
4. **Method security:** if the refund service has `@PreAuthorize`, design a test calling the real bean and mocking the gateway/repository at the right boundary.
5. **Side effects:** when a refund is denied, verify the payment stays `SETTLED`, no refund record is created, and the gateway receives no command.

For each test, record four items: **what the SUT is**, **how identity/credentials are constructed**, **which components run for real**, and **which assertions prove the outcome**.

**Completion criteria:** You can explain why the same API has tests using `@WithMockUser`, tests using real passwords, tests using `jwt()`, and tests using real Bearer tokens; each proves a different part of the security chain. Once you separate the two questions of authentication and authorization, you will pick the right `spring-security-test` tools and understand the evidentiary limits of each test.
