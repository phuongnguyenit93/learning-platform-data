# Identifying Protected Requests Based on the Actual Configuration

In **Spring Security Testing**, the crucial question before writing a CSRF test is: *given the current URL, HTTP method, login mechanism, and `SecurityFilterChain`, does this request actually require a CSRF token?* You cannot simply see `POST` and conclude the request will be rejected, nor can you see an API using JWT and assume by default that CSRF is disabled.

This lesson guides you on how to read the running security configuration, determine which requests require a token, and verify them with `spring-security-test` in **Servlet (`MockMvc`)** or **Reactive (`WebTestClient`)** applications. The focus is on distinguishing whether CSRF is applied from whether the caller is authenticated and authorized to perform the action.

## 1. What does CSRF protect against?

Cross-Site Request Forgery (CSRF) occurs when an authenticated user's browser automatically sends credentials to a website, while a state-changing request is triggered from an untrusted origin. Session cookies are a common example: an unfamiliar page can cause the browser to send a request to the application, and the browser automatically attaches the matching cookie.

A CSRF token adds a value that an attacker normally cannot validly supply on their own. On the server, Spring Security compares the request's token against the token stored or resolved by `CsrfTokenRepository` or the corresponding mechanism. When a request requires CSRF protection and the token is missing or invalid, the CSRF filter rejects the request before business logic is invoked.

Two distinct questions must be separated:

- **Is a CSRF token required?** Depends on the selected security filter chain and the CSRF rules applied to the request.
- **Is the request allowed to execute?** Also depends on authentication, roles, scopes, authorization rules, input data, and business processing.

`permitAll()` only relaxes **authorization** rules. It does not automatically disable CSRF. Similarly, `@WithMockUser` creates a mock identity for the test but does not automatically supply a CSRF token.

## 2. Process for determining whether a request requires CSRF

Evaluate a request in the following order, using the **actual configuration loaded in the test environment**:

1. **Identify the selected `SecurityFilterChain`.** With Servlet applications having multiple chains, Spring Security selects the first chain whose `securityMatcher` matches the request, typically ordered by `@Order`. Rules in subsequent chains are not additionally applied to a request that already matched an earlier chain.
2. **Check whether CSRF is enabled in that chain.** In a standard Spring Security web application, CSRF is enabled by default. Configuring `csrf(csrf -> csrf.disable())` only disables CSRF for the corresponding chain. If a request does not pass through the CSRF filter, there is no Spring Security token check at this step.
3. **Check the matcher that identifies requests requiring protection.** By default, `GET`, `HEAD`, `TRACE`, and `OPTIONS` methods do not require a CSRF token; other methods, typically `POST`, `PUT`, `PATCH`, and `DELETE`, require a token. This conclusion can be changed using a custom matcher.
4. **Check exceptions by path or matcher.** For example, `ignoringRequestMatchers("/webhooks/**")` in a Servlet configuration excludes matching requests from the CSRF requirement. You must verify the exact method, path, servlet path, and actual matcher type; do not infer from endpoint names.
5. **If CSRF applies, verify the token is sent via the proper mechanism.** The token may come from a form parameter or header; where the token is stored and how it is resolved depends on the `CsrfTokenRepository` and request handler. A missing or invalid token will be rejected.
6. **Evaluate authentication and authorization separately.** A valid CSRF token does not grant access permissions. A request can still return `401`, `302`, `403`, or another status due to security rules unrelated to CSRF.

```mermaid
flowchart TD
    A[Request with specific method and path] --> B[Actual selected security chain]
    B --> C{Is CSRF enabled in the chain?}
    C -- No --> X[No CSRF token required by this chain]
    C -- Yes --> D{Does the CSRF matcher match?}
    D -- No --> X
    D -- Yes --> E{Is token present and valid?}
    E -- No --> F[CSRF rejects request]
    E -- Yes --> G[Continue to remaining security checks and handling]
    X --> G
```

### Default rules by HTTP method

| Method | Default CSRF | Meaning when designing tests |
| --- | --- | --- |
| `GET` | Not required | Used for reading data; verify request works without a token. |
| `HEAD` | Not required | Considered a safe method in the default matcher. |
| `OPTIONS` | Not required | E.g., CORS preflight does not require a token per the default matcher; CORS remains a separate mechanism. |
| `TRACE` | Not required | Excluded in the default matcher, though the server or firewall may block TRACE for other reasons. |
| `POST` | Required | Test missing token, invalid token, and valid token. |
| `PUT` / `PATCH` / `DELETE` | Required | Apply the same principles as POST. |

**Note:** This table describes the *default CSRF matcher*; it does not guarantee the endpoint exists or returns `200`. For example, a `HEAD` request to an endpoint that only supports `POST` may return `405` due to routing, even though it does not need a CSRF token. A `GET` endpoint that modifies data is an HTTP design flaw: not requiring CSRF on GET does not make that state-changing operation safe.

## 3. Reading the configuration and deriving the request matrix

Consider an illustrative Servlet application with these operations:

- `GET /demo/profile`: read profile; requires an authenticated user.
- `POST /demo/profile`: update profile; requires authentication and a CSRF token.
- `POST /demo/public-action`: public endpoint by authorization, yet still requires a CSRF token.
- `POST /demo/webhook`: endpoint receiving callbacks from an external system, exempted from CSRF via explicit configuration.

Security configuration:

```java
@Configuration
@EnableWebSecurity
class DemoSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .csrf(csrf -> csrf
                .ignoringRequestMatchers("/demo/webhook"))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/demo/webhook", "/demo/public-action").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

Minimal controller so the tests below produce deterministic results:

```java
@RestController
@RequestMapping("/demo")
class DemoController {

    @GetMapping("/profile")
    String profile() {
        return "profile";
    }

    @PostMapping("/profile")
    ResponseEntity<Void> saveProfile() {
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/public-action")
    ResponseEntity<Void> publicAction() {
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/webhook")
    ResponseEntity<Void> webhook() {
        return ResponseEntity.noContent().build();
    }
}
```

The code snippets omit `import` statements and assume the classes reside within the component scan scope of the Spring Boot application. When running in a real project, replace paths and status codes with the actual controller behavior.

| Request | Auth per example | CSRF required? | Basis |
| --- | --- | --- | --- |
| `GET /demo/profile` | Yes | No | GET method is excluded by the default matcher. |
| `POST /demo/profile` | Yes | Yes | POST method and not included in exceptions. |
| `POST /demo/public-action` | No | Yes | `permitAll()` does not affect CSRF. |
| `POST /demo/webhook` | No | No | Path is explicitly listed in `ignoringRequestMatchers`. |
| `DELETE /demo/profile` | Yes | Yes | DELETE method requires CSRF, even though the example controller does not declare a DELETE route. |

For the last row, if you want to verify **403 due to CSRF**, you first need a suitable DELETE endpoint. When sending a valid token, the example application would return `405 Method Not Allowed` because there is no DELETE handler; do not mistake that for a CSRF error.

## 4. Verifying with MockMvc and `spring-security-test`

To test the actual Servlet filter chain, use `@SpringBootTest` with `@AutoConfigureMockMvc` or configure `MockMvc` with `springSecurity()`. Avoid `MockMvcBuilders.standaloneSetup(controller)` without applying the filter chain if your goal is to verify CSRF: the request might reach the controller and make a test appear to pass while never actually exercising `CsrfFilter`.

Test dependencies need `spring-security-test` (in Spring Boot this is usually included alongside `spring-boot-starter-test`). Key utilities:

- `@WithMockUser`: simulates an authenticated user, isolating CSRF testing from unauthenticated errors.
- `.with(csrf())`: adds a valid CSRF token to the request.
- `.with(csrf().useInvalidToken())`: adds an invalid token to test the rejection branch.
- `.with(csrf().asHeader())`: sends the token in a header instead of a form parameter.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfProtectionTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser
    void getProfileDoesNotNeedCsrfToken() throws Exception {
        mvc.perform(get("/demo/profile"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser
    void postProfileWithoutTokenIsRejected() throws Exception {
        mvc.perform(post("/demo/profile"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser
    void postProfileWithInvalidTokenIsRejected() throws Exception {
        mvc.perform(post("/demo/profile").with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser
    void postProfileWithValidTokenSucceeds() throws Exception {
        mvc.perform(post("/demo/profile").with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void permitAllEndpointStillRequiresToken() throws Exception {
        mvc.perform(post("/demo/public-action"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/demo/public-action").with(csrf().asHeader()))
            .andExpect(status().isNoContent());
    }

    @Test
    void ignoredWebhookCanPostWithoutToken() throws Exception {
        mvc.perform(post("/demo/webhook"))
            .andExpect(status().isNoContent());
    }
}
```

The key point is **testing control pairs**: with the same method, path, and identity, a request missing a token is rejected while a request with a valid token succeeds. A single `403` assertion is not enough to conclude CSRF is working, because `403` can also come from authorization or other rules. For the public endpoint in the example, the control pair also proves `permitAll()` does not disable CSRF.

If the endpoint returns a status other than `204`, replace `.isNoContent()` with the expected business result; keep the *missing token / valid token* pair. Verify the response body or state changes if you need to prove the handler actually ran, especially when the application has custom exception handlers or filters.

## 5. When the real configuration has multiple chains or custom matchers

Do not infer outcomes from an isolated `csrf()` snippet. First build a classification table by chain:

| Actual configuration | `POST /api/orders` | `POST /app/settings` |
| --- | --- | --- |
| First chain matches `/api/**` and calls `csrf.disable()`; subsequent web chain enables CSRF | No token needed per API chain | Token needed per web chain |
| Single shared chain with default CSRF enabled, no exceptions | Token needed | Token needed |
| Single shared chain with CSRF enabled, `ignoringRequestMatchers("/api/**")` | No token needed if matcher matches | Token needed |

These are **hypothetical configurations for comparison**, not default rules for all APIs. Whether an API uses JWT, OAuth2, or OIDC does not automatically determine the outcome of `CsrfFilter`. How the authentication token is transmitted matters for risk assessment: if the browser automatically sends cookies or credentials, CSRF can still be a threat; if the client explicitly attaches a Bearer token in the `Authorization` header and the server does not rely on automatically sent credentials, the risk model differs. However, **when testing**, the final expectation must still be based on the configured chains and matchers.

Example of another exception in a Servlet chain:

```java
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/external/callback/**"));
```

The exception above does not automatically exempt all `/external/**` paths from CSRF. You need tests for paths inside and outside the exception scope, and should also consider dedicated webhook verification methods (such as signature verification). If `requireCsrfProtectionMatcher(...)` is used, that custom matcher itself decides which requests must carry a token; the default method table may no longer apply.

Pay special attention to configuration or test-environment pitfalls that change real behavior:

- **`securityMatcher` and `@Order`:** an endpoint may be handled by a different chain than expected. Check path matching and chain ordering before suspecting `csrf()`.
- **`csrf.disable()`:** applies only to the configured chain; do not generalize it to every chain.
- **`@WebMvcTest`:** slice tests may load only part of the configuration. If verifying application security policies, explicitly import the relevant chain or use an integration test that loads the real configuration.
- **`@AutoConfigureMockMvc(addFilters = false)`:** disables filter registration in MockMvc, causing tests not to reflect actual CSRF rules.
- **Request path and matchers:** context path, servlet path, API versioning, sub-paths, and custom matchers can cause requests to match a different branch than expected.
- **Method blocked at another layer:** `TRACE` or uncommon methods may be blocked by a firewall/container before reaching the controller; such errors do not prove the CSRF matcher requires a token.

## 6. Reactive equivalent with WebTestClient

WebFlux applications use `SecurityWebFilterChain` and `ServerHttpSecurity` configuration instead of Servlet's `SecurityFilterChain`/`HttpSecurity`. The reasoning remains the same: identify the active chain, CSRF-requiring matchers, exceptions, and tokens. With WebFlux, `SecurityMockServerConfigurers.csrf()` adds a valid CSRF token in `WebTestClient` tests; `mockUser()` simulates an authenticated user.

The example below assumes a **WebFlux** application with a `POST /demo/profile` endpoint returning `204` on success and with CSRF enabled for that endpoint:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class ReactiveCsrfProtectionTest {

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
    void requestWithoutTokenIsRejected() {
        client.mutateWith(mockUser())
            .post().uri("/demo/profile")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void requestWithTokenSucceeds() {
        client.mutateWith(mockUser()).mutateWith(csrf())
            .post().uri("/demo/profile")
            .exchange()
            .expectStatus().isNoContent();
    }
}
```

This is the test setup when `WebTestClient` is bound to the application context. If testing over a real HTTP port with another client, you must follow the token acquisition and submission flow matching the application's CSRF mechanism. Do not mix `MockMvc` post-processors into `WebTestClient` or use Servlet `HttpSecurity` to infer Reactive configuration.

## 7. From mock testing to real HTTP

`.with(csrf())` or `.mutateWith(csrf())` are ideal for verifying **which branches the server enforces and accepts tokens on**. However, they do not by themselves test the full browser flow of obtaining a token, storing cookies/sessions, and sending it back on form submission or API calls.

For end-to-end HTTP tests, also verify:

1. The client obtains the token via the form/endpoint or token-issuing mechanism supported by the application.
2. Cookies, session, and token maintain the proper context between the token-fetching request and the state-changing request.
3. The token is sent using a parameter/header name compatible with `CsrfTokenRepository` and the request handler.
4. Cases with missing token, wrong token, wrong session, and valid token yield the corresponding outcomes.

For example, `CookieCsrfTokenRepository` is commonly paired with the `XSRF-TOKEN` cookie and `X-XSRF-TOKEN` header, whereas the default Servlet mechanism may store the token in the HTTP session. In Spring Security versions that include BREACH-mitigation token handling, the token value rendered/sent to the client also depends on the request handler; do not assume you can copy the cookie value verbatim into the header in **every** configuration.

## 8. Recommended test suite for a data-modifying feature

After reading the actual chain, select at least the applicable cases below:

| Group | Test request | What to prove |
| --- | --- | --- |
| Safe method | `GET` without CSRF token, authenticated if required | Not rejected by the CSRF filter. |
| State-changing method | `POST`/`PUT`/`PATCH`/`DELETE` missing token, authenticated | Rejected when the matcher requires a token. |
| Invalid token | Same request with an invalid token | Rejected despite a valid identity. |
| Valid token | Same request with a valid token | Proceeds to business logic/authorization. |
| `permitAll` endpoint | Public `POST` without a CSRF exception | Still requires a token if the CSRF matcher matches. |
| Intentional exception | `POST` to a CSRF-exempt path | Not blocked by CSRF; other protections remain active. |
| Exception boundary | `POST` to a similar path not matching the exception | Still blocked by CSRF if in a token-requiring chain. |
| Multiple chains | Same method across two URL areas with different policies | Each request follows its selected chain. |

When a `403` test fails, check in order: which chain the request matched, whether the CSRF filter is active, whether the matcher matched, whether the token is valid, and only then authorization. For `401` or login redirects, inspect the identity and entry point configuration. Do not fix tests by blindly adding `csrf()` to all requests: doing so can mask discrepancies between the intended policy and the running policy.

## Key Takeaways

**A request must carry a CSRF token when it passes through a chain with CSRF enabled and matches that chain's protection rule.** HTTP method is a useful starting point, but exceptions, custom matchers, multiple chains, and test configuration determine actual behavior. Good tests always pair **missing token → rejected** with **valid token → proceeds**, keeping identity and payload constant while verifying authentication and authorization separately.
