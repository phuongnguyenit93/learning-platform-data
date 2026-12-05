# Verifying the Security WebFilter Is Actually in the Request Processing Path

In the **WebTestClient Setup** chapter of the **SPRING_SECURITY_TESTING** module, a fundamental requirement is proving that every test request actually passes through the **Spring Security WebFilter chain**. If you use `WebTestClient` without placing security filters in the processing path, the controller can still return `200 OK` even when the endpoint should only allow authorized users. In that case the test turns green, **yet does not verify authentication, authorization, or HTTP protection**.

This module focuses on using `spring-security-test` to verify **Servlet applications with MockMvc** and **Reactive applications with WebTestClient**, from `@WithMockUser` and `SecurityContext` to mock JWT/OAuth2/OIDC, including both allowed and denied cases. This lesson dives into setting up WebTestClient on **WebFlux**, choosing the right binding mode, using `springSecurity()`, and designing negative cases to detect when security filters did not run. The content assumes Spring Security 6 and Spring Boot 3 for illustration; check your actual version's API before applying to a project.

## 1. Why Is Having a `SecurityWebFilterChain` Still Not Enough?

In a WebFlux application, `SecurityWebFilterChain` describes request security rules, while Spring Security uses **`WebFilterChainProxy`** to pick the matching chain and insert security `WebFilter`s into the processing pipeline. Filters can authenticate HTTP Basic, Bearer JWT, or OAuth2/OIDC Login; load/store the security context; check CSRF; or decide whether a request is authorized to access a resource.

```mermaid
flowchart LR
    C[WebTestClient] --> E[ServerWebExchange]
    E --> W[Application WebFilter chain]
    W --> P{Spring Security WebFilterChainProxy attached?}
    P -- Yes --> S[Select matching SecurityWebFilterChain]
    S --> A[Authentication and authorization]
    A --> H[Handler / Controller]
    P -- No --> H
```

In a real HTTP environment, Spring WebFlux integrates registered `WebFilter`s into the web handler. In tests, there are several ways to create `WebTestClient`; each has a different scope. **The presence of a `SecurityWebFilterChain` bean in the context does not automatically prove the client is testing requests through that chain.** A client bound directly to a controller, a slice test without security config loaded, or an improperly constructed `WebTestClient` can bypass the real filters.

A misleading example:

```java
webTestClient.get()
    .uri("/api/admin/report")
    .exchange()
    .expectStatus().isOk();
```

This test only tells you the HTTP handler returned 200 under the current client configuration. If the route is supposed to require `ROLE_ADMIN`, **200 for an anonymous user is a sign that security was bypassed or misconfigured**. You must combine an anonymous-rejected case, an insufficient-privilege-rejected case, and an authorized-user-allowed case.

## 2. Three Ways to Create `WebTestClient` and Their Security Scope

| Setup Method | What Gets Tested | How Spring Security Integrates | Best Suited For |
| --- | --- | --- | --- |
| `WebTestClient.bindToController(controller)` | Controller, handler, and manually attached components | Does not automatically build all application context security filters | Simple HTTP logic tests; insufficient for security integration |
| `WebTestClient.bindToApplicationContext(context)` | WebFlux handlers from the Spring application context | Use `.apply(springSecurity())` to integrate Spring Security Test when manually creating the client | Testing the filter chain in tests without opening an HTTP port |
| `WebTestClient.bindToServer().baseUrl(...)` | Real server receiving requests over TCP/HTTP | The server must run with real security configuration; client just sends HTTP | Testing network integration, sessions, cookies, redirects, headers |

`bindToController` can be extended with manually configured filters, but if the goal is **verifying the application's real `SecurityWebFilterChain`**, prefer binding to a context with security config loaded or binding to a real server. Avoid testing a bare controller and implicitly treating the result as proof that WebFilters ran.

**Especially when binding to a real server:** `mockUser()` or `@WithMockUser` in the test process does not automatically log in an HTTP request on a server running in its own processing pipeline. To test an authenticated principal over the network, use dedicated test-environment accounts/credentials or tokens generated with test keys and sent via real headers/cookies.

## 3. Minimal Example with a `SecurityWebFilterChain` to Protect

Suppose the application has three endpoints: `/api/public` for everyone, `/api/account` for authenticated users, and `/api/admin/report` for `ROLE_ADMIN`. A simple WebFlux controller:

```java
@RestController
class SampleController {

    @GetMapping("/api/public")
    Mono<String> publicMessage() {
        return Mono.just("public-data");
    }

    @GetMapping("/api/account")
    Mono<String> account(Mono<Principal> principal) {
        return principal.map(Principal::getName);
    }

    @GetMapping("/api/admin/report")
    Mono<String> report() {
        return Mono.just("admin-report");
    }

    @GetMapping("/api/internal")
    Mono<String> internal() {
        return Mono.just("must-be-blocked");
    }
}
```

Next, define the policy using the WebFlux security DSL:

```java
@Configuration
@EnableWebFluxSecurity
class SampleSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers(HttpMethod.GET, "/api/public").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/account").authenticated()
                .pathMatchers(HttpMethod.GET, "/api/admin/report")
                    .hasRole("ADMIN")
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

`hasRole("ADMIN")` requires authority `ROLE_ADMIN`. In this example, `httpBasic()` defines the challenge mechanism for anonymous requests, so anonymous calls to a protected endpoint typically receive **401 Unauthorized**; authenticated principals with insufficient permissions typically receive **403 Forbidden**. Applications using form login may return `302` to the login page; do not impose the HTTP Basic matrix on every application.

`anyExchange().denyAll()` closes off undeclared paths. It also creates a very clear missing-filter detection case: even though `/api/internal` exists and returns data if the controller is called directly, through the right chain the request must be blocked.

### How to Read the Differences Between Outcomes

| Request | When Chain Is Active | If Calling Controller Directly |
| --- | --- | --- |
| Anonymous `GET /api/public` | 200 | 200 |
| Anonymous `GET /api/admin/report` | 401 with HTTP Basic | May be 200 — bug undetected without a negative test |
| `ROLE_USER` accessing `/api/admin/report` | 403 | May be 200 |
| `ROLE_ADMIN` accessing `/api/admin/report` | 200 | 200 — this case alone does not prove filters ran |
| Any user `GET /api/internal` | Denied by `denyAll()` | May be 200 |

Key takeaway: **a single 200 with an authorized user is insufficient as security proof**, because the controller can still return 200 when every security filter disappears. You must also include requests that the chain is required to block.

## 4. Using `bindToApplicationContext(...).apply(springSecurity())`

When manually creating `WebTestClient` for WebFlux tests without running an HTTP server, obtain **the exact application context containing the security config** and apply `springSecurity()`:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@Autowired
ApplicationContext applicationContext;

WebTestClient webTestClient;

@BeforeEach
void setup() {
    webTestClient = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(springSecurity())
        .configureClient()
        .build();
}
```

`springSecurity()` is a configurer from `spring-security-test` that integrates security filters and user/JWT/OAuth2 mocking utilities into the test pipeline. For the test to be meaningful, `applicationContext` must contain the appropriately scoped `SecurityWebFilterChain`. For example, a context with only controllers and no loaded security will not test the application's policy.

**Do not treat `.apply(springSecurity())` as sole proof.** Verify HTTP behavior with rejection cases; if the wrong context is loaded, `securityMatcher` fails to match the URL, or rules are too broad, the test may still fail to verify the intended policy.

### When Using `@WebFluxTest`

`@WebFluxTest` is a slice test focused on controllers/WebFlux. To test a specific policy, import the `SecurityWebFilterChain` configuration under test and ensure corresponding dependencies are supplied:

```java
@WebFluxTest(controllers = SampleController.class)
@Import(SampleSecurityConfig.class)
class SampleSecurityWebFluxTest {

    @Autowired
    WebTestClient client;

    @Test
    void anonymousCannotViewAdminReport() {
        client.get()
            .uri("/api/admin/report")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

With Spring Boot, `@WebFluxTest` normally configures `WebTestClient` from the test slice; verify the filter chain was loaded via a negative test as shown above. If you **manually build** the client from the context instead of using the injected one, apply `springSecurity()` per the pattern. Depending on the security config, the slice may need extra beans such as `ReactiveUserDetailsService`, `ReactiveJwtDecoder`, `ReactiveOpaqueTokenIntrospector`, `ReactiveClientRegistrationRepository`, or security service dependencies; supply corresponding fixtures/test beans rather than removing rules just to make the context start.

## 5. Test Matrix Proving WebFilters Are Actually Effective

With the sample configuration using HTTP Basic and the endpoints above, you can use `SecurityMockServerConfigurers.mockUser()` to create a test principal **for a single request**:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void publicRouteAllowsAnonymous() {
    client.get().uri("/api/public")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("public-data");
}

@Test
void anonymousMustBeRejectedBySecurityFilter() {
    client.get().uri("/api/admin/report")
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void authenticatedUserWithWrongRoleMustBeRejected() {
    client.mutateWith(mockUser("fixture-reader").roles("USER"))
        .get().uri("/api/admin/report")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void authenticatedAdminCanAccess() {
    client.mutateWith(mockUser("fixture-admin").roles("ADMIN"))
        .get().uri("/api/admin/report")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("admin-report");
}

@Test
void unmatchedRouteIsDeniedEvenForAdmin() {
    client.mutateWith(mockUser("fixture-admin").roles("ADMIN"))
        .get().uri("/api/internal")
        .exchange()
        .expectStatus().isForbidden();
}
```

These methods belong in a test class with a properly configured `WebTestClient client`, and require the standard static import for `mockUser`. `mockUser(...)` creates a principal with authorities in the tested request's security context; it does not check real passwords. In terms of evidence, **anonymous 401 + wrong role 403 + right role 200 + `denyAll` route blocked** is far stronger than a standalone 200 test.

If a request returns 404 instead of 401/403, check router/handler mappings, matchers, and which filter chain was selected. If it always returns 200 despite insufficient permissions, check whether the client is bound directly to the controller, loaded the wrong `ApplicationContext`, or bypassed authentication/authorization filters.

### Testing `SecurityContext` in a Reactive Pipeline

Application code may need to read identity from `ReactiveSecurityContextHolder`:

```java
@GetMapping("/api/security-name")
Mono<String> currentName() {
    return ReactiveSecurityContextHolder.getContext()
        .map(context -> context.getAuthentication().getName());
}
```

If `/api/security-name` is declared as `.authenticated()` in config, a test can call it with `mockUser("fixture-reader")` and assert body `fixture-reader`. This proves the context reaches the handler. However, **merely seeing the principal is not enough** to prove protection rules ran: you still need negative tests that the security filter is forced to block. On WebFlux, do not read a thread-local `SecurityContextHolder` from outside the request and draw conclusions about the reactive pipeline's security state.

## 6. Distinguishing `mockUser`, `@WithMockUser`, and Real HTTP Credentials

`@WithMockUser` is a Spring Security Test annotation that can be placed on a test method/class to provide a mock security context; `mockUser()` attaches an identity to `WebTestClient` per request. Both approaches are suitable when testing authorization with an authenticated user.

Example using the annotation in a WebFlux test with Spring Security Test and listener/test context configured:

```java
@Test
@WithMockUser(username = "fixture-admin", roles = "ADMIN")
void annotatedAdminCanReadReport() {
    client.get().uri("/api/admin/report")
        .exchange()
        .expectStatus().isOk();
}
```

`@WithMockUser` does not send `Authorization: Basic ...` and does not check `PasswordEncoder`, user stores, or HTTP login credentials. For a real Basic authentication test, create a `ReactiveUserDetailsService` containing **test-only accounts**, then send the Basic header and verify invalid usernames/passwords are rejected. For a JWT/OAuth2 resource server, supply token or decoder fixtures matching your test goal.

For `WebTestClient.bindToServer()` connecting to a real server, the `@WithMockUser` annotation on the test thread does not automatically propagate across the socket to the server. In that case:

```java
WebTestClient httpClient = WebTestClient
    .bindToServer()
    .baseUrl("http://127.0.0.1:" + port)
    .build();

httpClient.get()
    .uri("/api/admin/report")
    .exchange()
    .expectStatus().isUnauthorized();

// Use only a dedicated test-profile account with ROLE_ADMIN:
httpClient.get()
    .uri("/api/admin/report")
    .headers(h -> h.setBasicAuth(
        "fixture-admin", "fixture-password-only"))
    .exchange()
    .expectStatus().isOk();
```

Assume the server has started on `port`, is configured with HTTP Basic, and has a test user with a consistent password encoder and role `ADMIN`. These are **real HTTP requests**, so both test cases traverse the server's real WebFilters. Never copy staging/production credentials into tests.

## 7. Security WebFilters and Custom WebFilters

The term **WebFilter** in requirements can refer either to application-authored filters or to Spring Security's filters. Distinguish them clearly:

- `org.springframework.web.server.WebFilter` is the WebFlux filter interface. Applications can declare custom `WebFilter`s to add correlation IDs, safe logging, header checks, etc. These filters may sit outside Spring Security's internal chains.
- `SecurityWebFilterChain` is the set of security rules/filters applied by `WebFilterChainProxy` when a request matches the chain. Multiple `SecurityWebFilterChain` beans can exist with different matchers and `@Order` values.
- Seeing a custom `WebFilter` bean run successfully does not prove the **Spring Security authorization filter** also ran. Conversely, passing security tests does not automatically prove every custom `WebFilter` is registered.

If the application has a mandatory custom `WebFilter`, separately verify evidence of its execution, such as a response header/correlation ID produced by the filter or an observable service test. Still include 401/403/2xx cases to prove the **security policy** itself is enforced.

With multiple chains, chain selection order is critical. A broad `permitAll()` chain placed before `/api/admin/**` can prevent the specific policy from ever applying. Test requests matching **each path matcher group** and verify the expected rules. Do not merely check that a `SecurityWebFilterChain` bean exists or that `.apply(springSecurity())` was called.

## 8. Testing JWT, OAuth2/OIDC, and CSRF Within Proper Boundaries

Utilities in `spring-security-test` help set up identities matching each mechanism, but **all require a valid filter processing path** for HTTP endpoint permission tests to be meaningful:

| Mechanism | WebTestClient Test Helper | What It Verifies | What It Does Not Prove |
| --- | --- | --- | --- |
| Username/role | `mockUser()` or `@WithMockUser` | `hasRole`, `hasAuthority`, principal, and URL protection | Password encoder, real HTTP Basic authentication |
| Bearer JWT resource server | `mockJwt()` | Permissions from JWT principal/authorities attached in test | Signature, `iss`, `aud`, `exp`, `nbf` of a JWT through a real decoder |
| Opaque bearer token | `mockOpaqueToken()` | Permissions and principal after simulated successful introspection | Real HTTP introspection, timeouts, `active:false` |
| OAuth2 Login | `mockOAuth2Login()` | Logged-in OAuth2 principal state | Authorization Code callback and token exchange |
| OIDC Login | `mockOidcLogin()` | `OidcUser` claims, mock ID token/UserInfo, and post-login authorization | `state`, `nonce`, signature, and issuer of a real ID token |

For example, with a resource server security config having an endpoint requiring `SCOPE_reports.read`, a suitable permission test is:

```java
client.mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_reports.read")))
    .get().uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

`mockJwt()` comes from `SecurityMockServerConfigurers` and typically requires a matching resource-server security chain so assertions reflect the API policy. To test an expired/invalid-signature JWT, replace `mockJwt()` with a Bearer token signed by a test key and let a real `ReactiveJwtDecoder` run. Real OAuth2/OIDC Login tests require appropriate provider stubs, sessions, callbacks, and validators.

### CSRF is another security filter that must be tested

For POST/PUT/PATCH/DELETE endpoints running under CSRF protection, an authenticated user **can still receive 403** if a CSRF token is missing. Using `mockUser()` alone does not guarantee POST is allowed:

```java
// Suppose POST /api/admin/approve has the ROLE_ADMIN rule and CSRF enabled.
client.mutateWith(mockUser("fixture-admin").roles("ADMIN"))
    .post().uri("/api/admin/approve")
    .exchange()
    .expectStatus().isForbidden();

client.mutateWith(mockUser("fixture-admin").roles("ADMIN"))
    .mutateWith(csrf())
    .post().uri("/api/admin/approve")
    .exchange()
    .expectStatus().isOk();
```

`csrf()` is a WebTestClient test configurer from `SecurityMockServerConfigurers`, used when the endpoint and policy are configured accordingly. There must be a corresponding POST controller and a rule permitting `ROLE_ADMIN` for the 200 case to be meaningful. If the API is completely stateless and uses a different CSRF configuration, expectations may change. Do not disable CSRF simply to make a test pass.

## 9. Signs That Security WebFilters Are Bypassed or Misconfigured

| Symptom in Test | Possible Cause | How to Verify / Fix |
| --- | --- | --- |
| Anonymous call to admin endpoint returns 200 | Client binds controller directly or lacks security filters | Bind to application context with chain, apply `springSecurity()`, rerun negative tests |
| User with only `ROLE_USER` can view admin | Matcher differs from actual path or a `permitAll()` rule shadows it | Check `pathMatchers`, chain order, and test 403 |
| Every request returns 401, even with `mockUser()` | Mock principal does not enter reactive context, or chain/config is wrong | Check test configurer, security context, and exact role in request |
| Every request returns 403, even for admin | `denyAll`, missing CSRF, wrong role/authority, or wrong matcher | Test GET first, separate CSRF from authorization, check `ROLE_ADMIN` |
| Request returns 404 | Missing handler, wrong URI, or slice missing controller | Verify handler mapping and URL; only then evaluate security |
| `@WebFluxTest` cannot create context | Missing bean dependency for security config, JWT decoder, OAuth2 client | Supply contract-matching test beans rather than dropping security config |
| `bindToServer` test ignores `@WithMockUser` | Annotation only affects test-side context | Send HTTP Basic/Bearer fixtures or test within application context |
| Mock JWT succeeds with an expired token | `mockJwt()` bypasses decoder/time validator | Use a test-signed bearer JWT and real decoder for expiration validation cases |
| Endpoint returns 200 when wrong chain applies | Multiple `SecurityWebFilterChain`s with wrong `@Order`/matcher | Test each path and 401/403/2xx behavior with real filters |

In Reactive, context follows the **Reactor subscription**, not simply threads. If a service relies on `ReactiveSecurityContextHolder`, ensure code does not split the pipeline in a way that drops context; if scheduling or asynchronous processing is present, write tests through real requests to verify the principal still exists where used. Do not read a `SecurityContextHolder` from the test thread alone to conclude WebFlux security works.

## 10. Designing Verification Strong Enough for CI

To confirm WebFilters actually participate in processing, tests need both **allowed behavior** and **denied behavior**. A minimal workflow:

1. Load the real `SecurityWebFilterChain` in the test context; when manually binding via `bindToApplicationContext`, call `.apply(springSecurity())`.
2. Send an anonymous request to an endpoint requiring login; assert it receives the contract's challenge/rejection (401 for HTTP Basic/Bearer, or redirect per login flow).
3. Use an authenticated principal lacking permissions; assert 403 or the configured rejection code.
4. Use an authorized principal; assert 2xx **and expected business body**, avoiding status-only tests.
5. Add a route under `denyAll()` or a specific matcher; verify even privileged users are blocked if the rule defines it.
6. If CSRF is active, add a POST pair without and with a CSRF token.
7. If there are multiple chains or a custom `WebFilter`, write dedicated cases for each matcher and evidence that the filter actually executed.
8. Re-run in CI with simulated security data without relying on deployment-environment credentials/tokens. Inspect logs on failure without printing access tokens, passwords, or cookies.

### Practice Exercise: Spotting a False Green Test

Create `SampleController` and `SampleSecurityConfig` as in section 3. Intentionally write the first test using:

```java
WebTestClient unsafeClient = WebTestClient
    .bindToController(new SampleController())
    .build();

unsafeClient.get().uri("/api/admin/report")
    .exchange()
    .expectStatus().isOk();
```

A 200 result in this case **only proves the controller works**; it does not prove the policy requiring `ADMIN`. Next, switch to a client bound to the properly configured application context, apply Spring Security Test, and run anonymous GET `/api/admin/report` expecting 401, `ROLE_USER` expecting 403, and `ROLE_ADMIN` expecting 200. Add `/api/internal` blocked by `denyAll()` to ensure not just one rule happens to work by chance.

Learners meet the objective when they can explain why two clients produce different outcomes on **the same URI**, and demonstrate that results from the security-integrated client accurately reflect the application's HTTP policy.

## Key Takeaways

**`WebTestClient` is merely the request-sending tool; whether security `WebFilter`s run depends on how the client is constructed and what application it tests.** For WebFlux tests based on the application context, use `springSecurity()` and load the real `SecurityWebFilterChain`; for a real HTTP server, ensure the server runs the security configuration under test. A single 200 request is not enough: **anonymous denied, insufficient-role denied, sufficient-role allowed** is the real evidence that HTTP protection participated in the processing path. Utilities such as `mockUser()`, `mockJwt()`, `mockOpaqueToken()`, and `mockOidcLogin()` help test post-authentication state; when you want to test the authentication process itself, send real requests/tokens through the corresponding components in an isolated test environment.
