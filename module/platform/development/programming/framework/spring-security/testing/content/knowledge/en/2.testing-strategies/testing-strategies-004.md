# Unauthenticated, Authorized, Forbidden, and Invalid Credential Cases

> **Chapter:** Testing Strategies  
> **Scope:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson uses `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and JWT/OAuth2/OIDC mocking mechanisms to clearly distinguish **allowed**, **denied**, and **authentication failed**.

## 1. The Four Fundamental Cases and What Each Proves

When testing an endpoint protected by Spring Security, having a single test where an administrator gets HTTP 200 is not enough. We need to know how the system responds to at least four states:

1. **Unauthenticated (anonymous / unauthenticated):** no authentication information is present on the request.
2. **Authenticated and authorized:** valid identity holding the permissions required by the policy.
3. **Authenticated but forbidden:** valid identity lacking the required authority, role, scope, or resource-level permission.
4. **Invalid credentials:** client *attempts* to authenticate, but the proof is invalid and must not become an authenticated identity.

These four cases are not interchangeable. In the illustrative API using HTTP Basic and REST error conventions, typical outcomes are:

| Case | Identity Verified? | Authorized? | Example HTTP Outcome | What It Proves |
|---|---|---|---|---|
| A — Unauthenticated | No | Not yet evaluated | `401 Unauthorized` | Resource requires authentication |
| B — Authorized | Yes | Yes | `200 OK` | Rule allows a valid subject |
| C — Forbidden | Yes | No | `403 Forbidden` | Rule actually blocks missing permissions |
| D — Invalid credentials | **Authentication failed** | Not yet evaluated | `401 Unauthorized` | Authentication mechanism rejects invalid proof |

These are **expectations of the example API configuration**, not immutable status rules: a form-login app may return `302` redirecting to the login page; accessing another owner's resource sometimes intentionally returns `404`; policies may specify other rules. Document the expected behavior clearly before writing assertions.

### Distinguishing “No Credentials” from “Invalid Credentials”

Cases A and D may both return `401`, yet their evidentiary scopes differ:

- In **A**, the client sends no Authorization header, session, or matching token at all. The system must deny access to the protected resource.
- In **D**, the client sends a wrong password, bad Bearer token, or other invalid authentication proof. The authentication filter/provider/decoder must inspect and reject that proof.

A request **without credentials** does not prove that password checking or JWT signature verification works. Conversely, a test **using `@WithMockUser`** does not prove that wrong passwords are rejected, because the annotation pre-populates a mock `Authentication`.

### Decision Flowchart

```mermaid
flowchart TD
    R["Request arrives at protected endpoint"] --> C{"Credential present?"}
    C -- "No" --> U["Unauthenticated: challenge / redirect"]
    C -- "Yes" --> V{"Credential verification succeeds?"}
    V -- "No" --> I["Authentication failed: reject"]
    V -- "Yes" --> P{"Authorized by policy?"}
    P -- "No" --> F["Authenticated, lacking permission: deny"]
    P -- "Yes" --> A["Allow through"]
```

This diagram shows the conceptual decision flow. In a real system, a `POST` missing CSRF may be blocked by the CSRF filter before permission checks; a `permitAll()` endpoint may require no credentials. Therefore, isolate each condition when designing test cases.

## 2. Defining an Endpoint's Contract Before Picking Helpers

Suppose a reporting application using Spring Security has:

- `GET /public/status`: accessible to everyone.
- `GET /api/reports`: readable only by principals with authority `REPORT_READ`.
- `POST /api/reports/export`: users with `REPORT_EXPORT` can export reports; the web branch uses session/cookie and requires a CSRF token.
- `GET /partner/reports`: accessible only with a valid Bearer JWT having scope `reports.read`.

In this lesson, we use `GET /api/reports` as our primary endpoint, because `GET` is not blocked by the CSRF filter under standard configurations. The example API uses **HTTP Basic**, a `SecurityFilterChain` enforcing `hasAuthority("REPORT_READ")`, and an authentication entry point returning `401` on missing or invalid credentials.

Two sample users:

| Principal | Sample Password | Authorities | Purpose |
|---|---|---|---|
| `an` | `correct-password` | `REPORT_READ` | Testing authorized access |
| `binh` | `binh-password` | `ORDER_READ` | Testing insufficient permission |

Passwords are solely for local test fixtures; never place real accounts or production secrets into test code.

A testable contract:

> A `GET /api/reports` request without an authenticated identity must receive an authentication challenge; a valid identity lacking `REPORT_READ` must be denied; a valid identity with `REPORT_READ` may read the report; any wrong password must never produce a valid identity, even if that username holds `REPORT_READ`.

From this contract we derive four core tests, plus a fifth test with **correct** credentials as a control for the wrong-password case. If you only test a wrong password without testing a right password, a broken configuration that locks out all users could produce misleading green/red test results.

## 3. Full Specification for the Four Cases

| ID | Request | Identity Setup | Expected | Additional Evidence |
|---|---|---|---|---|
| `R01` | `GET /api/reports` | No session, no Authorization header | `401` | No report content received |
| `R02` | `GET /api/reports` | `an` authenticated with `REPORT_READ` | `200` | Body is the permitted report |
| `R03` | `GET /api/reports` | `binh` authenticated, only has `ORDER_READ` | `403` | No report content received |
| `R04` | `GET /api/reports` | Basic header with `an` + wrong password | `401` | No report content received |
| `R05` | `GET /api/reports` | Basic header with `an` + correct password | `200` | Basic header decoder and authentication provider accept |

**R02** and **R03** test authorization rules. You can use `@WithMockUser`, `user()`, or the Reactive helper `mockUser()` to supply a mock principal and focus on permissions. **R04** and **R05** test the authentication process, so real credentials must be sent through the active authentication filter/provider. Do not use `@WithMockUser` to build R04/R05.

A quality test catches hypothetical regressions:

- If `hasAuthority("REPORT_READ")` is accidentally changed to `authenticated()`, **R03 must fail**.
- If it is accidentally changed to `permitAll()`, **R01 and R03 must fail**.
- If the authentication provider accepts any password, **R04 must fail**.
- If valid credentials are rejected due to misconfiguration, **R05 must fail**.
- If the controller returns wrong data despite status `200`, the content assertion in **R02/R05 must fail**.

## 4. Illustrative Servlet Configuration to Clarify Behavior

The following code demonstrates how HTTP Basic and the `REPORT_READ` rule are configured. It is a learning example for a Spring Boot Servlet application with an MVC controller:

```java
@Configuration
@EnableWebSecurity
class ReportSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/public/status").permitAll()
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
    UserDetailsService userDetailsService(PasswordEncoder encoder) {
        UserDetails reader = User.withUsername("an")
            .password(encoder.encode("correct-password"))
            .authorities("REPORT_READ")
            .build();

        UserDetails ordinaryUser = User.withUsername("binh")
            .password(encoder.encode("binh-password"))
            .authorities("ORDER_READ")
            .build();

        return new InMemoryUserDetailsManager(reader, ordinaryUser);
    }
}

@RestController
class ReportController {

    @GetMapping("/api/reports")
    String reports() {
        return "sales-report";
    }

    @GetMapping("/public/status")
    String status() {
        return "OK";
    }
}
```

This configuration:

- Requires `REPORT_READ` for `GET /api/reports`.
- Enables HTTP Basic so requests can send username/password via `Authorization: Basic ...`.
- Uses a real `UserDetailsService` and `PasswordEncoder` in the context to verify right/wrong passwords.
- Denies undeclared endpoints via `anyRequest().denyAll()`.

With HTTP Basic, credentials are sent in the header of **every request**. Example code must run over HTTPS if deployed beyond local environments, because Base64 encoding in a Basic header is not secure encryption.

**Note:** `httpBasic()` creates an authentication entry point that can return `401` and a `WWW-Authenticate` header. An application enabling form login or multiple filter chains may behave differently. If tests specifically expect `401`, verify which entry point applies to the endpoint.

## 5. Servlet Tests with MockMvc: Mock Authorization and Real Credentials

With `@SpringBootTest` and `@AutoConfigureMockMvc`, requests pass through the application context and the application's security filters (provided filters are not disabled). Example:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportAccessSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void r01_anonymousIsChallenged() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isUnauthorized())
            .andExpect(content().string(""));
    }

    @Test
    @WithMockUser(username = "an", authorities = "REPORT_READ")
    void r02_authenticatedAndAuthorizedCanRead() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isOk())
            .andExpect(content().string("sales-report"));
    }

    @Test
    @WithMockUser(username = "binh", authorities = "ORDER_READ")
    void r03_authenticatedWithoutPermissionIsForbidden() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isForbidden())
            .andExpect(content().string(""));
    }

    @Test
    void r04_wrongPasswordDoesNotAuthenticate() throws Exception {
        mvc.perform(get("/api/reports")
                .with(httpBasic("an", "wrong-password")))
            .andExpect(status().isUnauthorized())
            .andExpect(content().string(""));
    }

    @Test
    void r05_correctPasswordAuthenticatesAndAllowsAccess()
            throws Exception {
        mvc.perform(get("/api/reports")
                .with(httpBasic("an", "correct-password")))
            .andExpect(status().isOk())
            .andExpect(content().string("sales-report"));
    }
}
```

The test uses JUnit Jupiter, Spring Boot Test, and `spring-security-test`; `import` statements are omitted for readability. Typical static imports include:

- `MockMvcRequestBuilders.get` and `MockMvcResultMatchers.status`/`content`.
- `SecurityMockMvcRequestPostProcessors.httpBasic`.
- `WithMockUser` from `org.springframework.security.test.context.support`.

In real tests, if the application has custom error pages or custom `401`/`403` bodies, do not mechanically hardcode `content().string("")`. Assert what matters more: **no sensitive data is included**, no report is leaked, and the response matches the contract. The `WWW-Authenticate` header can be asserted in Basic cases if required by the API.

### Why Do R02/R03 Use @WithMockUser While R04/R05 Use httpBasic?

`@WithMockUser` populates a mock `SecurityContext` before running the test. Authentication is already treated as valid; from there, the test goes straight to authorization rules. It needs no dependency on a password encoder or user account database.

`httpBasic("an", "wrong-password")`, by contrast, simply attaches an HTTP Basic header to the request. Spring Security must parse the header, look up user `an`, compare the password via the encoder/provider, and decide. This is the proper way to test invalid credentials at the authentication layer.

If R04 also had `@WithMockUser` on the method or class, the mock security context could interfere with the execution path and render conclusions about wrong passwords unreliable. Keep real authentication tests independent of mock authentication.

### Using Request-Scoped user() for Data-Driven Tests

A variant of R02/R03 uses `user()` to vary authorities per request:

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

`user()` builds a principal on the test side; it **does not check passwords** and does not prove the user exists in `UserDetailsService`. Its advantage is allowing multiple different identities within a single test or `@ParameterizedTest`.

## 6. Control Pair: Testing Forbidden Users Instead of Only Anonymous Users

An easily overlooked situation: both of these requests are denied, but for two different reasons:

```text
Request 1:
  GET /api/reports
  Authorization: [none]
  -> 401 (authentication required)

Request 2:
  GET /api/reports
  Authentication: binh
  Authorities: [ORDER_READ]
  -> 403 (authenticated, but missing REPORT_READ)
```

If you only have Request 1, the system could still let **every logged-in user** read reports. The insufficient-permission case is the proof that the `REPORT_READ` policy is truly enforced.

Testing insufficient permission should use a valid identity with specific authorities that **do not include** the required authority. For example:

- `roles = "USER"` creates `ROLE_USER`; it is not equivalent to `REPORT_READ`.
- `authorities = "REPORT_READ"` grants the exact authority string checked by `hasAuthority("REPORT_READ")`.
- `roles = "ADMIN"` typically creates `ROLE_ADMIN`; it can read reports only if the policy grants admins read access or a specific rule recognizes the admin role. Never assume every admin passes every rule.

**Common mistake:** using bare `@WithMockUser` as an insufficient-permission test. Its defaults are typically username `user` and role `USER`, which becomes unclear if the system changes rules or grants default permissions. Explicitly declaring `authorities = "ORDER_READ"` or the exact missing permission you intend to test makes the test far clearer to evaluate.

## 7. How Should Invalid Credential Cases Be Tested?

Invalid credentials take many forms depending on the login mechanism. Not every error case can be tested with the same helper.

| Mechanism | Invalid Input to Craft | Appropriate Verification Path | What Not to Confuse |
|---|---|---|---|
| HTTP Basic | Non-existent username; wrong password | Send Basic header via `httpBasic()` or real HTTP client | Do not use `@WithMockUser` to simulate a wrong password |
| Form login | Wrong username/password; wrong form parameter | Send `POST` to the real login-processing URL with valid CSRF | Do not call `formLogin()` and casually assume login failed |
| Session | Expired session, invalidated session | Use a real session/cookie that has been invalidated | Do not use a mock user to prove session expiration |
| JWT Bearer | Bad signature, expired, wrong issuer/audience per validator | Send `Authorization: Bearer ...` to a real decoder | `jwt()`/`mockJwt()` mock authentication without verifying signatures |
| OAuth2/OIDC | Invalid state/code/token, issuer/nonce per flow | Integration/E2E through login flow with test client and provider | `oauth2Login()`/`oidcLogin()` simulate an already logged-in identity |
| Locked/disabled account | Valid credentials, but account is barred from login | Real authentication provider/user details | A mock user does not prove account status checks |

### Wrong Password Is Not Insufficient Authority

Suppose `an` holds `REPORT_READ`, yet the client sends a wrong password. The system must not return `200` based on `an`'s read authority, because Spring has no proof the client is actually `an`. The right outcome in the Basic example config is `401`.

After authenticating successfully as `binh`, the client has a real identity, yet holds only `ORDER_READ`. When calling an API requiring `REPORT_READ`, the system returns `403`. These are two sequential layers of checks: **verify identity first, check permissions second**.

In distributed systems, authentication sometimes happens at the API gateway while authorization happens in a downstream service. Tests must identify where credentials are verified, where gateway-verified headers are trusted, and never assume everything runs inside one filter chain.

## 8. WebFlux: The Same Four Cases on Reactive WebTestClient

In Reactive applications, Spring Security uses `SecurityWebFilterChain` and the Reactor security context. A similar resource can be configured:

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveReportSecurityConfig {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("REPORT_READ")
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    MapReactiveUserDetailsService reactiveUsers(PasswordEncoder encoder) {
        UserDetails reader = User.withUsername("an")
            .password(encoder.encode("correct-password"))
            .authorities("REPORT_READ")
            .build();

        UserDetails ordinary = User.withUsername("binh")
            .password(encoder.encode("binh-password"))
            .authorities("ORDER_READ")
            .build();

        return new MapReactiveUserDetailsService(reader, ordinary);
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }
}
```

Suppose the WebFlux app has a `GET /api/reports` handler returning `Mono.just("sales-report")`. A test binding `WebTestClient` to the context can verify each scenario:

```java
@SpringBootTest(properties = "spring.main.web-application-type=reactive")
class ReactiveReportAccessTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void r01_anonymousIsChallenged() {
        client.get().uri("/api/reports")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void r02_authorizedUserCanRead() {
        client.mutateWith(mockUser("an")
                .authorities(
                    new SimpleGrantedAuthority("REPORT_READ")))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("sales-report");
    }

    @Test
    void r03_userWithoutPermissionIsForbidden() {
        client.mutateWith(mockUser("binh")
                .authorities(
                    new SimpleGrantedAuthority("ORDER_READ")))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void r04_wrongBasicPasswordIsRejected() {
        client.get().uri("/api/reports")
            .headers(h -> h.setBasicAuth("an", "wrong-password"))
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void r05_correctBasicPasswordIsAccepted() {
        client.get().uri("/api/reports")
            .headers(h -> h.setBasicAuth("an", "correct-password"))
            .exchange()
            .expectStatus().isOk();
    }
}
```

In this code:

- `springSecurity()` is the `SecurityMockServerConfigurers` API in `spring-security-test` for server-side `WebTestClient`.
- `mockUser()` comes from `SecurityMockServerRequestPostProcessors`, supplying a mock principal for R02/R03.
- `headers(h -> h.setBasicAuth(...))` adds a real HTTP Basic header. With a client bound to the application context and security config loaded properly, R04/R05 go through Basic authentication and `ReactiveUserDetailsService`.
- `WebTestClient` in this example is **bound to an in-process context**, not sending TCP/HTTP to a live server. To verify over the network, use `bindToServer()` or a client auto-configured for a running server and send real credentials.

Do not use `@WithMockUser` for R04/R05, since the goal is credential verification. For Reactive code reading the security context inside a `Mono`/`Flux` chain, remember identity lives in the Reactor context; setting a ThreadLocal `SecurityContextHolder` directly does not fully represent that mechanism.

## 9. JWT: Anonymous, Right Scope, Missing Scope, and Invalid Token

For Bearer JWT APIs, all four cases also exist, though “authorized” is typically **an authority mapped from a scope/claim**.

Suppose `GET /partner/reports` only accepts a valid access token with scope `reports.read`. Contract table:

| ID | Input | Expected Decision | What Is Tested |
|---|---|---|---|
| `J01` | No Bearer token | `401` | API requires authentication |
| `J02` | Valid JWT with scope `reports.read` | `200` | Permitted by scope |
| `J03` | Valid JWT with only `reports.write` | `403` | Missing read permission |
| `J04` | JWT with invalid signature | `401` | Signature validation |
| `J05` | Expired JWT | `401` | Expiration validation |
| `J06` | JWT with wrong issuer/audience relative to configured validator | `401` | Configured issuer/audience check |

### Testing Scope with Mock JWT: Right for J02/J03

Servlet with `MockMvc`:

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

Reactive with `WebTestClient` bound to the application context:

```java
client.mutateWith(mockJwt()
        .authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")))
    .get().uri("/partner/reports")
    .exchange()
    .expectStatus().isOk();
```

In typical resource server configurations, scope `reports.read` maps to authority `SCOPE_reports.read`; this may differ if the app uses a custom converter. The `jwt().authorities(...)` or `mockJwt().authorities(...)` helper assigns authorities directly, so it also **does not test the converter** that maps claims to authorities.

### Testing Invalid Tokens: Must Go Through a Real JwtDecoder

J04/J05/J06 are fundamentally different. Calling `with(jwt())` or `mockJwt()` supplies a mock authentication and never asks a decoder to verify signature, `exp`, `iss`, or `aud`.

To test invalid JWTs:

1. Set up a resource server with a `JwtDecoder`/`ReactiveJwtDecoder` and appropriate validators. If checking audience, configure an audience validator explicitly; do not assume every default validator checks audience.
2. Mint a bad-signature token, expired token, or wrong-issuer/audience token (changing only one factor per test relative to a valid token).
3. Send the **`Authorization` header** to the API, e.g. via `MockMvc`:

```java
mvc.perform(get("/partner/reports")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + invalidJwt))
    .andExpect(status().isUnauthorized());
```

4. Add a valid-token control case to avoid false confidence if the system rejects all tokens.
5. Verify protected data is not leaked and no side effects occur.

The `invalidJwt` variable in the example must hold a token crafted specifically for the test condition, not an arbitrary string if you intend to prove specifically that “an **expired** token is rejected”. Garbage strings may fail parsing before `exp` is ever checked.

Beyond JWT, `oauth2Login()` and `oidcLogin()` (Servlet) or `mockOAuth2Login()` and `mockOidcLogin()` (Reactive) are great for testing authorization based on an **already authenticated** principal and claims. They are not tools to prove full login redirects/callbacks, authorization code exchange, OIDC nonce/issuer validation, or identity provider errors; those require integration tests of the actual authentication flow.

## 10. Write Operations: CSRF Can Distort Conclusions About Insufficient Permission

On `GET /api/reports`, we can usually observe `401`/`403` cleanly in isolation. On `POST`, `PUT`, `PATCH`, and `DELETE` for a **session/cookie branch with CSRF protection**, tests must also control the CSRF token.

Consider `POST /api/reports/export` requiring authority `REPORT_EXPORT` and CSRF:

| Identity | Permission | CSRF | Test Goal | Example Expectation |
|---|---|---|---|---|
| Logged in | Has `REPORT_EXPORT` | Missing | Prove CSRF protection | `403` |
| Logged in | Lacks `REPORT_EXPORT` | Valid | Prove authorization | `403` |
| Logged in | Has `REPORT_EXPORT` | Valid | Prove allowed branch | `2xx` per contract |
| Not logged in | — | Valid | Prove authentication requirement | `401`/redirect per entry point |

If you write an insufficient-permission test **without supplying CSRF**, the `403` response may come from the CSRF filter before Spring Security checks authorities. The test would stay green even if the `REPORT_EXPORT` rule were deleted.

Servlet:

```java
mvc.perform(post("/api/reports/export")
        .with(user("binh").authorities(
            new SimpleGrantedAuthority("ORDER_READ")))
        .with(csrf()))
    .andExpect(status().isForbidden());

mvc.perform(post("/api/reports/export")
        .with(user("an").authorities(
            new SimpleGrantedAuthority("REPORT_EXPORT")))
        .with(csrf()))
    .andExpect(status().is2xxSuccessful());
```

Reactive:

```java
client.mutateWith(mockUser("binh")
        .authorities(new SimpleGrantedAuthority("ORDER_READ")))
    .mutateWith(csrf())
    .post().uri("/api/reports/export")
    .exchange()
    .expectStatus().isForbidden();
```

These examples depend on the endpoint and configuration actually having the rule and export handler. `csrf()` in Servlet is `SecurityMockMvcRequestPostProcessors.csrf()`; in Reactive it is `SecurityMockServerRequestPostProcessors.csrf()`. Do not mix helpers between stacks.

If an API uses only Bearer tokens and does not rely on automatically attached credentials like cookies/sessions, the CSRF policy may differ. Inspect each branch's authentication model and real configuration before defining the matrix.

## 11. What Outcomes Should Be Verified Beyond Status?

Getting the right status is important, yet insufficient to conclude the system is secure.

| Case Group | Minimum Assertions | Higher-Confidence Assertions |
|---|---|---|
| Anonymous | HTTP challenge/redirect per contract | No confidential content; response is not mistaken for a public page |
| Authorized | `2xx` and correct body | Data belongs to the right principal/tenant; no unauthorized data leaked |
| Forbidden | `403`/`404` per contract | Body does not leak the resource; service neither reads nor writes beyond permission |
| Invalid credentials | Authentication fails and response rejects | No authenticated session created; no token issued; no data leaked |
| Denied write operation | Rejection response | Repository unchanged; no events emitted or sensitive side tasks invoked |

For example, a denied `DELETE /api/orders/42` must leave the order intact in the DB. A denied `POST /api/payments/refund` must not create a refund transaction before discovering the user lacks permission. These checks usually fit integration tests with a repository/fixture and pair well with policy unit tests.

Some systems hide resource existence using `404` instead of `403`. Tests must follow the design decision: resource inaccessible, no data leaked, no state written. Do not insist every “insufficient permission” request must return `403`.

### Authentication Can Succeed While Resource-Level Authorization Fails

Even in R02 where `REPORT_READ` is allowed, a report might belong to another tenant and be forbidden. Then an ownership/tenant matrix must be added:

- Same authority, **matching tenant** → may return `200`.
- Same authority, **wrong tenant** → must be denied per policy.
- Client spoofs query/path/claim to point to another tenant → still must not bypass authorization.

You must use two resources with different owners to genuinely detect IDOR/BOLA bugs; merely changing usernames while accessing a single shared/public resource does not prove object-level control.

## 12. Choosing Test Layers So Each Case Produces the Right Evidence

| Claim to Test | Suitable Test Layer | Why |
|---|---|---|
| Role/authority rules or owner/tenant permissions in a function | Unit test | Fast, isolates conditional logic |
| Anonymous, authorized, forbidden at HTTP matchers | Web slice or integration with security filter chain | Observes `401`/`403`/`200` |
| Right/wrong HTTP Basic password via authentication provider | Integration with real provider/user store/encoder | `@WithMockUser` does not verify passwords |
| Valid/missing JWT scope | Web slice or integration with `jwt()`/`mockJwt()` | Isolates authorization under mock scopes |
| Bad-signature/expired/wrong-issuer/audience JWT | Integration through real decoder/validator | Catches token verification bugs |
| Login redirect, OIDC callback, cookie/session, or logout | HTTP integration / E2E | Catches real flow, cookie, and browser state bugs |
| Denied operation does not mutate DB | Integration with appropriate storage/fixtures | Confirms no side effects occurred |

`@WebMvcTest` and `@WebFluxTest` are web slice types. Required security configurations must actually be included in the test slice; if a mocked service holds a method-security rule, the slice test does not prove that service rule. `@SpringBootTest` loads a broader context, yet is **not automatically E2E**; when using `MockMvc` or `WebTestClient.bindToApplicationContext(...)`, requests remain in-process.

Conversely, `@SpringBootTest(webEnvironment = RANDOM_PORT)` with an HTTP client sending real credentials proves more layers. Yet “requests over the network” still do not automatically verify a full OAuth2/OIDC journey if the identity provider was mocked out.

## 13. Data-Driven Pattern for the Four Cases as Endpoints Grow

When many APIs share similar policies, express **test cases** as clearly named data. Not all cases run the same way: anonymous/authorized/forbidden can use a mock security context, while invalid credentials must go through the real authentication mechanism.

An input table:

| ID | Endpoint | Principal / Credentials | Granted Permissions | Expected |
|---|---|---|---|---|
| `T01` | `GET /api/reports` | Anonymous | — | `401` |
| `T02` | `GET /api/reports` | Mock principal `an` | `REPORT_READ` | `200` |
| `T03` | `GET /api/reports` | Mock principal `binh` | `ORDER_READ` | `403` |
| `T04` | `GET /api/reports` | Basic `an` + wrong password | Not authenticated | `401` |
| `T05` | `GET /api/reports` | Basic `an` + correct password | Provider grants `REPORT_READ` | `200` |
| `T06` | `GET /public/status` | Anonymous | — | `200` |

Use `@ParameterizedTest` for the mock-principal group:

```java
static Stream<Arguments> authorizationCases() {
    return Stream.of(
        Arguments.of("T02", "an", "REPORT_READ", 200),
        Arguments.of("T03", "binh", "ORDER_READ", 403)
    );
}

@ParameterizedTest(name = "{0}: {1} -> {3}")
@MethodSource("authorizationCases")
void shouldApplyReportAuthorities(
        String id, String userName, String authority,
        int expectedStatus) throws Exception {

    mvc.perform(get("/api/reports")
            .with(user(userName).authorities(
                new SimpleGrantedAuthority(authority))))
        .andExpect(status().is(expectedStatus));
}
```

Keep invalid-credential tests separate using `httpBasic()` / HTTP headers. Incorrectly folding them into `@WithMockUser(username = "an")` while trying to “simulate a wrong password” records an intent in test data that the execution method cannot prove.

Case names should reflect the decision:

```text
anonymous_isChallenged
reportReader_isAllowed
authenticatedWithoutReadPermission_isForbidden
wrongPassword_isRejected
correctPassword_isAccepted
expiredJwt_isRejectedByDecoder
```

### Checking Control Pairs That Vary Exactly One Variable

To know why a test fails, each comparison pair should change only one factor:

- R02 and R03: authenticated identity, same endpoint; differs in **authority**.
- R04 and R05: same username and endpoint; differs in **password**.
- J02 and J03: mock JWT; differs in **scope/authority**.
- J04 and a valid JWT with identical claims: differs in **signature**.
- An authorized write operation: one request with valid CSRF, one missing CSRF.

If you simultaneously change principal, tenant, HTTP method, CSRF, and password, a `403` status no longer indicates which policy blocked the request.

## 14. Mistakes That Make Tests Look Right While Evidence Is Wrong

| Mistake | Consequence | Fix |
|---|---|---|
| Using `@WithMockUser` to test wrong passwords | No password verification step runs | Send passwords via real Basic/form login |
| Writing tests only with an authorized user | Rule could relax to `authenticated()` and still pass | Add authenticated-without-permission case |
| Skipping anonymous test | Endpoint might accidentally be `permitAll()` | Add a no-credentials case |
| Treating `401` and `403` as identical | Blurs authentication vs. authorization | Explicitly record input, policy, and HTTP status |
| Using `jwt()` to test expired/signed JWTs | Decoder does not run signature/expiry verification | Send a real Bearer token through the decoder |
| Testing forbidden POST without supplying CSRF | Blocked by CSRF before reaching authorization rules | Supply valid CSRF for permission tests |
| Putting `@WithMockUser` at class level, then testing invalid Basic | Mock context may mask real authentication path | Separate real-credential tests from mock auth |
| Disabling filters with `addFilters = false` | Tests bypass the HTTP security barrier | Keep filter chain enabled in security tests |
| Testing wrong authority/role mapping | `ADMIN` differs from `ROLE_ADMIN`; scopes have prefixes | Use the exact string checked by the real policy |
| Asserting only HTTP status | Misses data leaks or side effects | Inspect body, DB, and events when needed |
| Treating a `@SpringBootTest` request as E2E | Does not prove real IdP/network/cookie flow | Choose HTTP/E2E tests appropriate to the goal |
| Sending invalid credentials on a request with an active session | System may authenticate via session | Use a fresh/independent session or invalidate prior session |

A test is trustworthy evidence when readers know **which step was mocked**, **which step actually ran**, and **which assertion fails for a specific bug**.

## 15. Practice Exercise: Build All Four Cases for Two Endpoints

Suppose a document management system has:

- `GET /api/documents/42`: only users with `DOCUMENT_READ` belonging to the document's tenant may view.
- `POST /api/documents/42/publish`: only users with `DOCUMENT_PUBLISH`, same tenant, and document in `DRAFT` status may publish; web sessions require CSRF.
- User `mai` has `DOCUMENT_READ` in tenant `alpha`; user `nam` has only `DOCUMENT_EDIT` in `alpha`; user `lan` has `DOCUMENT_READ` in tenant `beta`.
- Partner branch `GET /partner/documents` requires a JWT with `SCOPE_documents.read`.

**Task 1 — Matrix:** write the unauthenticated, authorized, forbidden, and invalid-credential cases for `GET /api/documents/42`. State the expected status and an assertion ensuring no document content is leaked. If the app uses form login, adjust the anonymous expectation to match the chosen entry point.

**Task 2 — Data-level authorization:** add two cases with the same `DOCUMENT_READ` authority but different tenants. Explain why having general read permission is not enough to access another tenant's document.

**Task 3 — CSRF:** for `POST /api/documents/42/publish`, create a pair of authorized requests with and without CSRF; add a case lacking `DOCUMENT_PUBLISH` but with valid CSRF. For denied cases, verify the document remains in `DRAFT` status.

**Task 4 — Real credentials:** send invalid and valid HTTP Basic passwords through the authentication provider, or real form login if the app uses form login. Explain why `@WithMockUser` cannot replace this part.

**Task 5 — JWT:** write a right/missing scope pair using `jwt()` or `mockJwt()` and an expired Bearer token test through a real decoder. Distinguish the conclusions of the two test types.

**Completion criteria:** Looking at each case, you can immediately state whether the subject is authenticated, what permissions they hold, which security component processes the request, why the outcome is allowed/`401`/`403` (or redirect per contract), and whether the test proves what it intends to prove.

Only a test suite containing **anonymous, authorized, forbidden, and invalid credentials** reveals the difference between protecting an endpoint, enforcing permissions, and rejecting invalid login proof. In Spring Security Testing, that distinction determines when to use `@WithMockUser`/`mockUser()` and when to push real credentials through the authentication filter.
