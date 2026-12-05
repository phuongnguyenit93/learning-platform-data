# 403 Caused by CSRF Misunderstood as an Authorization Error

> **Chapter:** Troubleshooting  
> **Module:** `SPRING_SECURITY_TESTING`  
> **Goal:** Accurately diagnose when a request receives `403 Forbidden` due to CSRF rather than missing roles/scopes or method security. Learners use `spring-security-test`, `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC principals to design **controlled** allow/deny cases, inspect the security filter chain, and confirm zero side effects when a request is blocked.

## 1. A Single 403 Status Can Hide Two Very Different Causes

Suppose an internal API accepts `POST /api/documents/doc-7/approve`, requiring a logged-in user with `ROLE_APPROVER`. A test is written:

```java
@Test
@WithMockUser(roles = "VIEWER")
void viewerCannotApprove() throws Exception {
    mvc.perform(post("/api/documents/doc-7/approve"))
        .andExpect(status().isForbidden());
}
```

The test passes. The team concludes the `hasRole("APPROVER")` rule works. However, if the application has CSRF enabled, Spring Security may reject the POST **before checking roles** because the request lacks a CSRF token. Even if someone accidentally changed the rule to `permitAll()`, this test would still likely return `403`.

This is a form of **false confidence**: the HTTP status assertion passes, yet the causal inference is wrong. A meaningful security regression test must distinguish:

- **CSRF:** A state-changing request fails the Cross-Site Request Forgery protection policy.
- **Authorization:** An authenticated user lacks permission for the resource/action.
- **Authentication:** The request lacks a valid identity; depending on the entry point, this may return `401`, `302`, or another response.

All three control layers can apply to a single request. A `403` outcome does not tell you on its own which layer rejected it.

### 1.1. Distinguishing Cases by Varying One Variable at a Time

| Identity | Permission for POST | CSRF token | Sample outcome | Inferable cause |
| --- | --- | --- | --- | --- |
| Authenticated Alice | Has `ROLE_APPROVER` | Missing | `403` | CSRF, because permission is sufficient |
| Authenticated Bob | Only `ROLE_VIEWER` | Valid | `403` | Authorization, because CSRF is satisfied |
| Authenticated Alice | Has `ROLE_APPROVER` | Valid | `204` | Happy path passing through both layers |
| Anonymous | None | Valid | `401` or redirect | Authentication/entry point, per configuration |
| Anonymous | None | Missing | Often `403` if CSRF runs first | **Do not conclude** this is a role error |

These statuses assume the example keeps CSRF and HTTP Basic enabled while disabling form login. When an application uses `oauth2Login()` or a custom entry point, an anonymous request with valid CSRF may redirect to login instead of returning `401`. To analyze the root cause, inspect the real configuration and hold non-target variables constant.

## 2. Where Is CSRF Checked?

In Spring Security Servlet, the components typically involved are `CsrfFilter`, `CsrfTokenRepository`, and token-handling mechanics configured in `HttpSecurity`. On WebFlux, the equivalents are `CsrfWebFilter`, `ServerCsrfTokenRepository`, and `ServerHttpSecurity`.

Under the default CSRF matcher, HTTP methods considered safe such as `GET`, `HEAD`, `OPTIONS`, and `TRACE` normally **do not require a CSRF token**; `POST`, `PUT`, `PATCH`, and `DELETE` normally require one. This is not an immutable rule: an application may customize matchers or exempt specific paths.

### 2.1. Request Flow Model

```mermaid
flowchart TD
    A["POST /api/documents/doc-7/approve"] --> B["Real security filter/WebFilter chain"]
    B --> C{"Is request within<br/>CSRF protection scope?"}
    C -->|Yes| D{"Valid CSRF token<br/>for request and repository?"}
    D -->|No| E["403 — CSRF rejected<br/>controller never runs"]
    C -->|No| F["Subsequent security steps"]
    D -->|Yes| F
    F --> G{"Valid Authentication present?"}
    G -->|No| H["401 or login redirect<br/>per entry point"]
    G -->|Yes| I{"Sufficient role/scope?<br/>method security allows?"}
    I -->|No| J["403 — Authorization denied"]
    I -->|Yes| K["Controller / service / side effect"]
    K --> L["204 / 2xx per contract"]
```

This diagram illustrates a typical diagnostic flow. Other filters may reject earlier or later depending on the security chain and application setup. A custom `AccessDeniedHandler` can also return an identical body for both `403` types, so **you cannot distinguish them solely by status code or JSON error message**.

### 2.2. A CSRF Token Is Neither a Credential Nor an Authority

A CSRF token protects against browsers automatically attaching ambient credentials, such as session cookies, when tricked by another site into performing an action. It **does not authenticate** the user and **does not grant permissions**:

```text
Authentication:  Who is sending the request?
Authorization:   Does that person have permission to approve documents?
CSRF protection: Does the state-changing request satisfy CSRF conditions?
```

A user authenticated via `@WithMockUser`, `oauth2Login()`, or `mockOidcLogin()` can have the right role and still fail a POST for lacking CSRF. Conversely, sending a valid CSRF token does not turn an anonymous request into an authenticated one.

## 3. Workflow to Diagnose 403 Before Changing Code

When a POST/DELETE receives `403`, ask these questions in order:

1. **Which request?** Confirm the HTTP method, path, content type, selected security chain, and whether the app runs on Servlet or WebFlux.
2. **Does CSRF apply?** Check `csrf(...)`, request matchers, ignore matchers, and credential mechanisms. Do not guess from the endpoint name.
3. **Does the request carry a token?** If so, is it sent in the exact header/parameter expected by the repository and handler?
4. **Does the token belong to the right session/cookie/repository?** An arbitrary string you wrote is not a valid token. Session changes can invalidate an older token.
5. **Is the principal authenticated?** Check for `Authentication` in `SecurityContext`/Reactor Context, its exact type, and its authorities.
6. **Which authorization rules run?** Check `requestMatchers(...)`, `hasRole/hasAuthority`, `@PreAuthorize`, and owner/tenant policies.
7. **Does a passing path exist?** The exact same request with the right role and valid CSRF must reach the controller; if it still returns `403`, you haven't found the root cause yet.
8. **Are there side effects?** When a request is blocked, data-writing business logic or outbound calls must not execute.

### 3.1. Quick Decision Flow

```mermaid
flowchart TD
    A["A POST returns 403"] --> B["Keep authorized identity;<br/>add valid CSRF"]
    B --> C{"Does it clear 403?"}
    C -->|Yes| D["Missing/invalid CSRF is the primary cause"]
    C -->|No| E["Check chain, authority,<br/>repository/handler, method security"]
    D --> F["Keep valid CSRF;<br/>switch identity to under-privileged"]
    F --> G{"403 and zero side effects?"}
    G -->|Yes| H["Authorization is verified separately"]
    G -->|No| I["Review authorization policy"]
    E --> J["Log/debug filter chain;<br/>build an allowed control case"]
```

**Do not "fix" `403` by immediately disabling CSRF.** First determine whether the test lacks required setup or the application's real CSRF configuration has a bug.

## 4. Building a Servlet Example with Independent CSRF and Authorization

To keep every assertion meaningful, the example keeps real security active and only mocks the data-writing dependency.

### 4.1. SecurityFilterChain Configuration

```java
@Configuration
@EnableWebSecurity
class DocumentSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/documents/**")
                .authenticated()
                .requestMatchers(
                    HttpMethod.POST, "/api/documents/*/approve")
                .hasRole("APPROVER")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(AbstractHttpConfigurer::disable)
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

In this example, `hasRole("APPROVER")` checks `ROLE_APPROVER` with the default role prefix; `csrf(Customizer.withDefaults())` keeps CSRF enabled. Form login is disabled so anonymous API requests hit the HTTP Basic entry point and cleanly return `401`. Do not blindly copy this config into an OIDC/session app or stateless JWT app; section 9 explains the distinction.

### 4.2. Controller and Writer Interface

```java
public interface ApprovalWriter {
    void approve(String documentId);
}

@RestController
@RequestMapping("/api/documents")
class DocumentController {
    private final ApprovalWriter writer;

    DocumentController(ApprovalWriter writer) {
        this.writer = writer;
    }

    @GetMapping("/{id}")
    Map<String, String> get(@PathVariable String id) {
        return Map.of("id", id);
    }

    @PostMapping("/{id}/approve")
    ResponseEntity<Void> approve(@PathVariable String id) {
        writer.approve(id);
        return ResponseEntity.noContent().build();
    }
}
```

The success path returns `204 No Content` and calls `ApprovalWriter.approve(...)` once. Blocked tests should add `verifyNoInteractions(writer)` to prove the controller caused no side effects.

### 4.3. Loading the Real Filter Chain into MockMvc

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class DocumentCsrfDiagnosticsIT {

    @Autowired MockMvc mvc;

    @MockitoBean ApprovalWriter writer;

    // The @Test methods below belong inside this class.
}
```

`@MockitoBean` is available in Spring Framework 6.2+; older Spring Boot projects may use `@MockBean` accordingly. This example assumes Spring Boot loads `DocumentSecurityConfig`, `DocumentController`, and required dependencies. If building `MockMvc` manually with `webAppContextSetup`, apply `SecurityMockMvcConfigurers.springSecurity()`; using `standaloneSetup` without adding the filter chain is not a test of the application's CSRF protection.

Common imports used in the following test methods:

```java
import org.springframework.security.test.context.support.WithMockUser;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.mockito.Mockito.*;
```

## 5. Test Suite Distinguishing CSRF 403 from Authorization 403

### 5.1. Right Role, Missing CSRF → 403 Due to CSRF

```java
@Test
@WithMockUser(username = "alice", roles = "APPROVER")
void approverWithoutCsrfIsForbidden() throws Exception {
    mvc.perform(post("/api/documents/doc-7/approve"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(writer);
}
```

Because Alice has `ROLE_APPROVER`, a `403` in this setup is evidence of another barrier — here, CSRF. To be certain, pair it with section 5.3 using the same Alice with a valid token.

### 5.2. Wrong Role, Valid CSRF → 403 Due to Authorization

```java
@Test
@WithMockUser(username = "bob", roles = "VIEWER")
void viewerWithValidCsrfIsForbidden() throws Exception {
    mvc.perform(post("/api/documents/doc-7/approve")
            .with(csrf()))
        .andExpect(status().isForbidden());

    verifyNoInteractions(writer);
}
```

`with(csrf())` supplies a valid CSRF token on the MockMvc request. Having ruled out a missing token, `403` now verifies the `hasRole("APPROVER")` rule, provided the test runs against the configured chain and controller.

**Counterexample:** If you remove `with(csrf())` from this test, even if someone changes the rule to `permitAll()`, a CSRF `403` would keep the test green. That is the exact diagnostic mistake this lesson aims to prevent.

### 5.3. Right Role and Valid CSRF → 204

```java
@Test
@WithMockUser(username = "alice", roles = "APPROVER")
void approverWithValidCsrfCanApprove() throws Exception {
    mvc.perform(post("/api/documents/doc-7/approve")
            .with(csrf()))
        .andExpect(status().isNoContent());

    verify(writer).approve("doc-7");
}
```

The **passing** case is a mandatory control. If you only have `403` tests, a system blocking all requests would still satisfy the suite. With the happy path, we know both CSRF and authorization let the request reach business logic.

### 5.4. Invalid Token and Missing Token Are Not Permission Variants

```java
@Test
@WithMockUser(username = "alice", roles = "APPROVER")
void invalidCsrfTokenIsForbidden() throws Exception {
    mvc.perform(post("/api/documents/doc-7/approve")
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());

    verifyNoInteractions(writer);
}
```

`csrf().useInvalidToken()` is a Spring Security Test utility for MockMvc. Missing and invalid tokens both typically result in `403` via CSRF protection, yet they are two distinct branches to distinguish when testing real requests, headers, and sessions. If the app uses a custom `CsrfTokenRepository` or `CsrfTokenRequestHandler`, verify that interaction too.

### 5.5. Anonymous with Valid CSRF: Testing Authentication Separately

```java
@Test
void anonymousWithValidCsrfStillCannotApprove() throws Exception {
    mvc.perform(post("/api/documents/doc-7/approve")
            .with(csrf()))
        .andExpect(status().isUnauthorized());

    verifyNoInteractions(writer);
}
```

With HTTP Basic enabled and form login disabled, an unauthenticated request carrying valid CSRF reaches the entry point and receives `401` per the example config. In a session/OAuth2 login app, the result may be a `302` redirect. Do not use an anonymous POST without CSRF to infer that authentication policy works: the request may be stopped by CSRF first.

### 5.6. GET Requires Authorization, Not CSRF by Default

```java
@Test
@WithMockUser(username = "alice", roles = "VIEWER")
void authenticatedGetDoesNotNeedCsrfByDefault()
        throws Exception {
    mvc.perform(get("/api/documents/doc-7"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value("doc-7"));
}

@Test
void anonymousGetStillRequiresAuthentication()
        throws Exception {
    mvc.perform(get("/api/documents/doc-7"))
        .andExpect(status().isUnauthorized());
}
```

Note: `GET` not requiring a token under the default CSRF matcher **does not mean** `GET` is automatically permitted. HTTP authorization is an independent condition.

## 6. Identifying the Cause of 403 by Evidence, Not Guesswork

In real cases, a failure may stem from configurations unlike the example: multiple chains, custom authorization managers, custom CSRF repositories, extra filters, or method security. Combine the following pieces of evidence:

| Evidence | What it tells you | Limitations |
| --- | --- | --- |
| Switching the same user from POST without token to POST with `csrf()` | If the result changes to 2xx, CSRF is a strong cause | Still depends on data setup and active chain |
| Keeping valid CSRF, switching from APPROVER to VIEWER | Separates authorization from CSRF | Must ensure the request actually hits the role rule |
| `verifyNoInteractions(writer)` | No side effect on the observed dependency | Does not cover other unmocked side effects |
| Spring Security DEBUG/TRACE logs | Shows which filter/authorization decision ran | Log names and messages vary across versions |
| Inspecting the selected `SecurityFilterChain` | Confirms active matchers and rules | Reading beans alone does not replace HTTP behavior tests |
| Inspecting `CsrfTokenRepository` and session | Confirms token is stored/read in the right context | Test helpers may bypass cookie/browser lifecycles |
| Inspecting `Authentication` and authorities | Confirms actual principal and permissions used | Mocked principals do not prove real providers/decoders |

### 6.1. Enabling Scoped Diagnostic Logs in Tests

```yaml
logging:
  level:
    org.springframework.security: DEBUG
```

In a controlled investigation environment, you can temporarily raise specific packages to TRACE for matcher/filter details. Focus on whether the request passes through `CsrfFilter`/`CsrfWebFilter`, the authorization filter, or exception translation. Do not write assertions depending on exact DEBUG log text: log formatting changes between versions.

**Protect logs:** Never log raw CSRF token values, session cookies, Bearer tokens, API keys, passwords, refresh tokens, or ID Tokens. When recording evidence, log the HTTP method, sanitized path, filter name, status, correlation ID, and rule name; never collect real credentials into CI artifacts.

### 6.2. Do Not Read Status Codes from a Custom AccessDeniedHandler Mechanically

An application might register an `AccessDeniedHandler` returning the same JSON:

```json
{"code":"ACCESS_DENIED","message":"Forbidden"}
```

...for both a missing CSRF token and a missing permission. When such a handler is active, the JSON body cannot distinguish the cause. Keep controlled tests, inspect the internal exception/classification in tests, or add controlled internal logging/metrics (without leaking sensitive details to clients).

## 7. Why Does with(csrf()) Make Tests Green While Browsers Still Get 403?

MockMvc's `with(csrf())` and WebTestClient's `mutateWith(csrf())` **create valid CSRF conditions inside the test environment**. They do not simulate the full browser lifecycle of fetching a token, preserving a session, and sending the token back via cookie/header/form.

A session-cookie product may have a GET endpoint issuing tokens, a CSRF cookie, JavaScript attaching a CSRF header, or a hidden form field. If the browser omits the header, sends a stale token from a prior session, or drops the session cookie, real POSTs are still rejected even though helper tests pass.

### 7.1. CSRF Token Lifecycle Across Real Requests

```mermaid
sequenceDiagram
    participant B as Browser/Test HTTP client
    participant S as Spring Security
    participant R as CSRF repository/session
    B->>S: GET page or token-issuing endpoint
    S->>R: Generate / load token for session
    R-->>S: CSRF token
    S-->>B: Expose token + matching session/cookie
    B->>S: POST with cookie/session and token in header/parameter
    S->>R: Load expected token
    R-->>S: Token stored for session
    S->>S: Compare submitted token and expected token
    alt Valid token
      S-->>B: Continue to authentication/authorization/handler
    else Missing or mismatched
      S-->>B: 403 Forbidden
    end
```

Details of this model vary by repository and handler:

- Servlet typically defaults to `HttpSessionCsrfTokenRepository`, but can switch to `CookieCsrfTokenRepository` or a custom repository.
- WebFlux has a repository for `WebSession` and can also use a cookie-based repository by design.
- Modern Spring Security uses deferred CSRF tokens and token masking to mitigate BREACH; do not assume the raw token in a cookie always matches the value rendered to the UI verbatim across all configurations.
- SPAs may require explicit configuration for exposing tokens and having clients send them accordingly. Check the contract of the **exact version and handler you use** rather than copying snippets blindly from another version.

### 7.2. Multi-Request Test Scenario

```text
1. Initialize a dedicated HTTP client/session for the test.
2. GET the endpoint or page the real app uses to issue a CSRF token to clients.
3. Preserve the server-issued cookie/session; extract the token from the source
   the UI is allowed to use (form, endpoint, or cookie per policy).
4. POST with the same session and the token in the specified header/parameter.
5. Assert success when the user is authorized.
6. POST with the same session but missing or altered token → 403.
7. Switch session or log out and replay the old token → verify behavior
   against the configured repository/session policy.
```

For real cookie/session tests, use `MockMvc` carrying sessions/cookies across requests or an HTTP client against a local server; **do not use `csrf()` to replace steps 2–4** when testing the frontend/backend token round trip. The token and session are paired values; keeping only the token while dropping the session will still fail the request.

### 7.3. CookieCsrfTokenRepository: Token Source and Cookie Readability

Some SPAs use `CookieCsrfTokenRepository.withHttpOnlyFalse()` so JavaScript can read the CSRF cookie; this is an architecture-specific choice, not a mandatory setting. The cookie used to exchange the CSRF token is separate from the login session cookie; allowing JavaScript to read the CSRF cookie must never expose the session cookie or access tokens.

With handlers that mask tokens, cookie values and submitted headers may need specific handling per the configured contract. If helper tests are green while real browsers get `403`, inspect the **header name, cookie path/domain, SameSite, session, token request handler, and frontend code**.

## 8. OAuth2/OIDC Login: Mocking the Principal Does Not Supply CSRF

After OAuth2 or OIDC login, web apps typically track the user via a session/cookie. `oauth2Login()`/`oidcLogin()` (Servlet) and `mockOAuth2Login()`/`mockOidcLogin()` (WebFlux) create an **authenticated principal** for controller tests, yet still do not automatically supply a CSRF token for POST requests.

Servlet:

```java
@Test
void oidcUserStillNeedsCsrfForProtectedPost()
        throws Exception {
    mvc.perform(post("/portal/settings")
            .with(oidcLogin().authorities(
                new SimpleGrantedAuthority("ROLE_MEMBER"))))
        .andExpect(status().isForbidden());
}

@Test
void oidcUserWithCsrfReachesAuthorization()
        throws Exception {
    mvc.perform(post("/portal/settings")
            .with(oidcLogin().authorities(
                new SimpleGrantedAuthority("ROLE_MEMBER")))
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

These snippets are **conditional patterns**, assuming `/portal/settings` exists, requires `ROLE_MEMBER`, has CSRF enabled, and returns `204`. Without those conditions, do not hardcode `204` as an expectation. The first case isolates having an identity while missing CSRF.

Equivalently in WebFlux:

```java
client.mutateWith(
        SecurityMockServerConfigurers.mockOidcLogin()
            .authorities(new SimpleGrantedAuthority("ROLE_MEMBER")))
    .mutateWith(SecurityMockServerConfigurers.csrf())
    .post()
    .uri("/portal/settings")
    .exchange()
    .expectStatus().isNoContent();
```

This is likewise an illustrative fragment requiring the corresponding controller, WebFilter chain, and fixture.

**Three concepts not to conflate:** the application's CSRF token protects state-changing requests; OAuth2 `state` binds the authorization response to the login request; OIDC `nonce` binds the ID Token to the flow. `csrf()` does not test `state`, PKCE, `nonce`, or ID Token signatures. To verify OAuth2 callbacks, write integration tests with a mock IdP/JWKS and real sessions.

## 9. Does a Bearer JWT API Need CSRF?

The answer depends on **how credentials are transmitted and the active security chain**. An API that only accepts Bearer tokens in the `Authorization` header—not relying on browser-attached cookies/sessions—has a different CSRF threat model than a session-cookie web app. In such systems, policy may disable CSRF for that specific stateless API region.

However, these scenarios are not equivalent:

| Design | CSRF assessment |
| --- | --- |
| Resource server accepts only tokens from an explicit `Authorization: Bearer ...` header | May not need CSRF under a non-ambient-credential model, after architectural review |
| API accepts both JWT Bearer headers and session/cookie login | Sessions/cookies still create CSRF surface; do not disable CSRF just because JWT is supported |
| JWT is stored in a cookie automatically sent by the browser | Must still consider CSRF just like cookie-based authentication |
| API is on another origin using CORS | CORS does not replace CSRF protection; evaluate the credential model and policy separately |

If a test uses `mockJwt()` or `jwt()` to attach Authentication, POSTs can still be blocked by CSRF while CSRF is enabled. JWT test helpers **do not change CSRF matchers**.

### 9.1. Do Not Disable CSRF Application-Wide Just to Pass a Resource Server Test

An illustrative configuration for a **Bearer-only API region** on Servlet:

```java
@Bean
@Order(1)
SecurityFilterChain statelessApi(HttpSecurity http)
        throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()))
        .sessionManagement(sm -> sm.sessionCreationPolicy(
            SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable)
        .build();
}
```

This is **only one chain for an API region analyzed as Bearer-only**. A real configuration still needs scope-based authorization, JWT decoders/validators, and separate chains protecting all other regions. If the system has a session-based UI, keep CSRF enabled there, including login/logout routes per policy. Do not let a broad stateless chain swallow cookie-based web endpoints.

**Migration failure signature:** POST tests using `@WithMockUser` always return `403`; someone adds `csrf().disable()` application-wide; tests suddenly return `200`, but the web session loses CSRF protection. The right fix is separating policies per chain/region and verifying both with matching positive/negative tests.

### 9.2. Distinguishing 401 from Bearer Validation vs. 403 from Roles

On a real resource server:

- Missing Bearer token, invalid signature, expired token, or invalid issuer typically produces `401` via the Bearer authentication entry point.
- Valid token lacking a required scope/authority produces `403`.
- Valid token with sufficient permissions on a POST lacking CSRF in a CSRF-enabled chain produces `403` **due to CSRF**, not JWT.

`jwt()`/`mockJwt()` do not invoke the decoder. When the goal is real JWT verification, send a Bearer token signed with a test key against a real JWKS/decoder/validator; do not use test helpers and claim signatures were verified.

## 10. Reactive WebFlux: 403 from CsrfWebFilter Is Equally Easy to Misread

In WebFlux, CSRF runs inside `SecurityWebFilterChain` and authentication/authorization typically flows through **Reactor Context**, not Servlet ThreadLocals. Therefore, do not copy MockMvc tests or `SecurityContextHolder.getContext()` directly to WebTestClient expecting identical behavior.

### 10.1. Example WebFlux Configuration

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveDocumentSecurity {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/api/documents/**")
                    .authenticated()
                .pathMatchers(
                    HttpMethod.POST, "/api/documents/*/approve")
                    .hasRole("APPROVER")
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

This example keeps the same policy semantics as the Servlet version: GET requires authentication; POST approve requires `ROLE_APPROVER` **and** CSRF. The Spring Boot app must genuinely run WebFlux (not accidentally boot MVC due to having both web starters).

### 10.2. Reactive Controller and Writer

```java
public interface ReactiveApprovalWriter {
    Mono<Void> approve(String documentId);
}

@RestController
@RequestMapping("/api/documents")
class ReactiveDocumentController {
    private final ReactiveApprovalWriter writer;

    ReactiveDocumentController(ReactiveApprovalWriter writer) {
        this.writer = writer;
    }

    @GetMapping("/{id}")
    Mono<Map<String, String>> get(@PathVariable String id) {
        return Mono.just(Map.of("id", id));
    }

    @PostMapping("/{id}/approve")
    Mono<ResponseEntity<Void>> approve(@PathVariable String id) {
        return writer.approve(id)
            .thenReturn(ResponseEntity.noContent().build());
    }
}
```

### 10.3. WebTestClient Must Apply Security Filters

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveCsrfDiagnosticsIT {

    @Autowired ApplicationContext applicationContext;
    @MockitoBean ReactiveApprovalWriter writer;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
            .bindToApplicationContext(applicationContext)
            .apply(SecurityMockServerConfigurers.springSecurity())
            .configureClient()
            .build();
    }
}
```

The tests in the next section belong inside this class. `springSecurity()` here is the Reactive WebTestClient test configurer, not `SecurityMockMvcConfigurers.springSecurity()`. `@MockitoBean` has the same Spring Framework version requirement as in the Servlet example.

### 10.4. Control Tests with mockUser() and csrf()

**Right role, missing CSRF:**

```java
@Test
void reactiveApproverWithoutCsrfIsForbidden() {
    client.mutateWith(
            SecurityMockServerConfigurers.mockUser("alice")
                .roles("APPROVER"))
        .post()
        .uri("/api/documents/doc-7/approve")
        .exchange()
        .expectStatus().isForbidden();

    verifyNoInteractions(writer);
}
```

**Wrong role, valid CSRF:**

```java
@Test
void reactiveViewerWithCsrfIsForbidden() {
    client.mutateWith(
            SecurityMockServerConfigurers.mockUser("bob")
                .roles("VIEWER"))
        .mutateWith(SecurityMockServerConfigurers.csrf())
        .post()
        .uri("/api/documents/doc-7/approve")
        .exchange()
        .expectStatus().isForbidden();

    verifyNoInteractions(writer);
}
```

**Right role and CSRF:**

```java
@Test
void reactiveApproverWithCsrfCanApprove() {
    when(writer.approve("doc-7"))
        .thenReturn(Mono.empty());

    client.mutateWith(
            SecurityMockServerConfigurers.mockUser("alice")
                .roles("APPROVER"))
        .mutateWith(SecurityMockServerConfigurers.csrf())
        .post()
        .uri("/api/documents/doc-7/approve")
        .exchange()
        .expectStatus().isNoContent();

    verify(writer).approve("doc-7");
}
```

**Anonymous with CSRF:** With the example's HTTP Basic configuration, an unauthenticated request carrying valid CSRF is rejected by authentication:

```java
@Test
void reactiveAnonymousWithCsrfIsUnauthorized() {
    client.mutateWith(SecurityMockServerConfigurers.csrf())
        .post()
        .uri("/api/documents/doc-7/approve")
        .exchange()
        .expectStatus().isUnauthorized();

    verifyNoInteractions(writer);
}
```

Mutators are test tools for setting identity/tokens on **requests from a context-bound client**. When using `WebTestClient.bindToServer()` against a real server over the network, `mockUser()` or JUnit `@WithMockUser` do not transmit Authentication over TCP; real HTTP tests must send protocol-valid credentials, sessions, or tokens.

### 10.5. Testing Reactive Method Security Separately from CSRF

If a service uses `@PreAuthorize("hasRole('APPROVER')")` and `@EnableReactiveMethodSecurity`, a test invoking the service with `StepVerifier` directly observes `AccessDeniedException`:

```java
@Test
@WithMockUser(roles = "VIEWER")
void methodSecurityRejectsViewer() {
    StepVerifier.create(approvalService.approve("doc-7"))
        .expectError(AccessDeniedException.class)
        .verify();

    verifyNoInteractions(approvalRepository);
}
```

This is a **separate test setup**: `approvalService` must be a real Spring bean carrying the annotation and `approvalRepository` a mocked dependency. It issues no HTTP request, so it **does not test CSRF**. Never see a `403` from WebTestClient and conclude `@PreAuthorize` worked if `CsrfWebFilter` rejected the request before the service was ever called.

## 11. Tricky Cases Where 403 Persists After Adding csrf()

`with(csrf())` or `mutateWith(csrf())` satisfies only **one condition**. If adding the helper still yields `403`, do not assume the helper is broken. Check:

| Symptom | Possible cause | Diagnostic action |
| --- | --- | --- |
| Valid CSRF yet `403` | Missing role/scope | Keep CSRF, switch to an authorized user; check rules |
| Valid CSRF yet `403` | `@PreAuthorize`, custom authorization manager, or owner/tenant policy denies | Test method security separately and assert data |
| Helper has no effect on outcome | Test client not wired with the right security chain | Check MockMvc/WebTestClient setup and matchers |
| Browser sends token yet still `403` | Wrong header/parameter name, session, or repository | Inspect token issuance path, cookies, and submitted value |
| Fails only after login/logout | CSRF token/session rotated or cleared | Check session lifecycle and token re-issuance |
| Fails only on `PATCH/DELETE` | Frontend does not attach CSRF on newer methods | Check default matcher and HTTP client |
| Form POST succeeds, JSON POST gets `403` | JS omits CSRF header or proxy strips header | Compare real requests, not just bodies |
| `/v2/**` API region behaves differently from `/v1/**` | Multiple chains / different CSRF matchers | Check `securityMatcher`, `@Order`, fallback chains |
| Reactivity causes flaky failures | Wrong Spring TestContext/Reactor Context or out-of-pipeline subscription | Use `springSecurity()` and `StepVerifier` at the right layer |
| PUT test returns `403` without calling controller | CSRF rejects before body parsing | Supply valid CSRF first, then test validation/business logic |

### 11.1. Custom CSRF Matchers and Ignored Paths

Applications can customize protected paths, e.g., exempting an HMAC-signed webhook from CSRF while keeping CSRF on a session-based UI. In such cases:

- CSRF-required paths: test authorized/missing token → 403 and both valid → success.
- CSRF-exempt paths: tests must prove the **compensating control**—such as HMAC, mTLS, or Bearer-only—is actually enforced, not merely that POST works without a token.
- Boundary paths: test `/api/**`, `/portal/**`, HTTP methods, trailing-slash paths, or context paths per policy.

Do not add broad ignore matchers just to "fix" a single failing request; exemptions are security architecture decisions requiring dedicated regression tests.

### 11.2. Multipart, Form Login, and Logout

Form login and logout normally use POST and require CSRF when CSRF is enabled. A login test sending only username/password without a token can receive `403` **before the password is even checked**. Do not conclude `AuthenticationManager` rejected the account.

In MockMvc, configure form login properly and you can use:

```java
mvc.perform(post("/login")
        .with(csrf())
        .param("username", "alice")
        .param("password", "test-password"))
    .andExpect(status().is3xxRedirection());
```

This example assumes standard form login, a user store, and a valid success handler. After login, verify the session and a follow-up request if the goal is proving login; a `302` redirect alone is not enough. Similarly for `POST /logout`, when CSRF applies, test both the token and post-logout session state.

For multipart uploads, verify how the token is sent in the form/header and the ordering of security vs. multipart processing in your app; a test using only `with(csrf())` may miss issues browsers hit under real multipart configuration.

### 11.3. CORS Preflight and CSRF Serve Different Purposes

CORS preflight `OPTIONS` requests are normally not required by the default CSRF matcher to carry a token. If preflight is rejected, inspect CORS/security filter ordering and authentication policy rather than reflexively blaming CSRF. An accepted preflight also **does not mean** the subsequent real POST skips CSRF.

CORS governs cross-origin resource access under browser policy; it does not replace CSRF protection for ambient credentials. Always test both preflight and real mutating requests when serving web browsers.

## 12. Mutation Check to Prove the Suite Catches the Right Bugs

A helpful mental check is imagining someone making an unintended change to a security rule:

| Hypothetical bad change | Which test must turn red? | Why |
| --- | --- | --- |
| `hasRole("APPROVER")` changed to `permitAll()` | Viewer **with valid CSRF** | Authorization no longer blocks |
| CSRF disabled on session-based region | Approver **without CSRF** | Request is no longer blocked by CSRF |
| Filter chain not applied to MockMvc | Anonymous and missing-permission/token cases | Behavior no longer follows policy |
| Controller calls writer before error handling | Blocked cases with `verifyNoInteractions(writer)` | Catches unintended side effects |
| Resource Server stops checking scopes | Authenticated JWT lacking scope | Scope-less POST/GET could slip through |
| Session/token repository fails to store token | Multi-request fetch-token then POST flow | Real request fails CSRF validation |

You do not need a mutation-testing framework to apply this principle. When reviewing each assertion, ask: **If the exact barrier I intend to test disappeared, would this test fail?** If the answer is "maybe not because CSRF would still block it," that test needs a valid CSRF control.

### 12.1. Avoid Suites That Always Expect 403

A suite with five `expectStatus().isForbidden()` tests can stay green if the app rejects everything. To catch regressions, include at minimum:

1. Authorized user, missing token → `403`.
2. Valid token, under-privileged user → `403`.
3. Authorized user + valid token → `2xx` and exact side effect.
4. Anonymous with valid token → `401/302` per entry point.
5. For read APIs, an authenticated GET succeeds without a token under the default matcher.

Each case varies only one condition and carries a name stating **which security layer is verified**.

## 13. Practical Quick-Diagnostic Table

| Reported issue | Do not immediately conclude | Check next |
| --- | --- | --- |
| "ADMIN user POST still gets 403" | Wrong ADMIN role | Check CSRF token, chain, session, then role |
| "Viewer test got 403 so permissions work" | Authorization is proven | Add `csrf()` to viewer and add passing approver test |
| "Anonymous POST returns 403 instead of 401" | Wrong entry point | Supply valid CSRF to isolate authentication |
| "GET 200, POST 403 for same user" | Wrong read/write roles | Check CSRF matcher first, then HTTP method rule |
| "Added csrf() and still 403" | Helper doesn't work | Check authorities, method security, owner/tenant, chain |
| "Browser fails, MockMvc passes" | Browser is broken | Inspect session/cookie/token/header lifecycle and SPA handler |
| "OAuth2 login succeeds, saving data gets 403" | IdP omitted scope | Check session POST CSRF and application roles separately |
| "Resource server mockJwt POST gets 403" | Wrong JWT claim | Check whether CSRF is enabled on the API chain |
| "PATCH fails while GET works" | Backend lacks PATCH support | Check CSRF first, then handler mapping/body validation |
| "After upgrade all POSTs get 403" | Just disable CSRF | Check repository/handler, token exposure, matchers, and policy changes |
| "WebFlux test with @WithMockUser gets 403" | Broken Reactor Context | Add `csrf()` first, then diagnose context/method security |

## 14. Controlled Lab Exercise

Build two small apps: Servlet/MVC with MockMvc and WebFlux with WebTestClient. Each exposes `POST /api/documents/{id}/approve` requiring `ROLE_APPROVER`, CSRF enabled, and an observable `ApprovalWriter` dependency.

### 14.1. Servlet Requirements

1. Create a real Spring Security filter chain with CSRF enabled.
2. Run a test with `@WithMockUser(roles = "APPROVER")` without `csrf()`, expecting `403` and zero writer calls.
3. Add `with(csrf())` for the same user, expecting `204` and one writer call.
4. Switch to `ROLE_VIEWER` while keeping valid CSRF, expecting `403` and zero writer calls.
5. Try `csrf().useInvalidToken()` with APPROVER, expecting `403`.
6. Test anonymous with valid CSRF, verifying `401` or redirect per entry point.
7. Separately test GET with an authenticated user needing no CSRF, while anonymous is still blocked.

### 14.2. Reactive Requirements

1. Use `SecurityWebFilterChain` and `WebTestClient.bindToApplicationContext(...).apply(springSecurity())`.
2. Use `mockUser("alice").roles("APPROVER")` and `mockUser("bob").roles("VIEWER")`.
3. Compare POST without `mutateWith(csrf())` against POST with that mutator.
4. Verify no side effects on blocked branches; on success, `Mono<Void>` completes and the writer is called.
5. If the service has `@PreAuthorize`, use `StepVerifier` separately to verify method security.
6. Replace `mockUser` with `mockOidcLogin()` and explain why a logged-in principal still does not satisfy CSRF automatically.

### 14.3. Browser/Session Diagnostic Requirement

Maintain one real session across at least two HTTP requests: a request fetching the CSRF token and a POST reusing that session with the right token. Then test missing token, altered token, and a different session. Record the exact header/parameter, repository, cookie, and status without putting token values or session IDs into reports.

### 14.4. "Anti-False-Green" Experiment

After writing the suite, simulate two changes **on a test branch**:

- Remove the `hasRole("APPROVER")` rule. The VIEWER case with valid CSRF must fail.
- Disable CSRF on the session region. The APPROVER case without CSRF must fail.

If either variant leaves all tests green, the suite has not properly separated `403` causes. Revert the config after the experiment.

## 15. Pre-Fix Root Cause Checklist

```text
[ ] Identified actual HTTP method and path
[ ] Know which SecurityFilterChain/SecurityWebFilterChain handles the request
[ ] Know whether the CSRF matcher applies to this request
[ ] Checked missing/invalid/valid CSRF tokens against repository and session
[ ] Preserved authorized identity when testing missing CSRF
[ ] Supplied valid CSRF when testing missing role/scope
[ ] Included a 2xx success path for authorized identity + valid CSRF
[ ] Tested anonymous with valid CSRF separately per entry point
[ ] Included no-side-effect assertions on denied cases
[ ] Inspected custom AccessDeniedHandler and logs when needed
[ ] MockMvc/WebTestClient actually uses the expected filter chain
[ ] Distinguished session/cookie web apps from Bearer-only APIs
[ ] Did not confuse OAuth2 state/OIDC nonce with application CSRF tokens
[ ] Verified browser token round trip if the issue only happens outside tests
[ ] Did not disable CSRF globally just to make one test pass
```

**Remember:** `403 Forbidden` is only an **outcome**, not a diagnosis. When CSRF is enabled, a POST can be rejected before authorization is evaluated. To prove **CSRF works**, use an authorized user with a missing/invalid token; to prove **authorization works**, use valid CSRF with a missing role/scope; to prove the app does not block everything indiscriminately, include an **authorized + valid CSRF** path reaching business logic. Pairing these controls with real filter chains and side-effect assertions reliably prevents mistaking a CSRF 403 for an authorization failure.
