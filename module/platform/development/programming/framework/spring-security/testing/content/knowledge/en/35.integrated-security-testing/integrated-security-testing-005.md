# Building a Complete CSRF Test Suite: Valid, Missing, and Invalid Tokens

A state-changing endpoint can be properly guarded with `authenticated()` or `hasAuthority(...)` and still remain vulnerable to **Cross-Site Request Forgery (CSRF)** when a browser automatically attaches credentials (such as a session cookie). An attacker does not necessarily need to know the password or cookie: in certain contexts, they only need to trick a logged-in user's browser into sending a state-changing request to the application. If the server relies solely on cookies to identify the sender and lacks suitable anti-CSRF protection, that request can execute unintended actions.

In the **Integrated Practice** chapter of the **SPRING_SECURITY_TESTING** module, this lesson guides you through building a test suite covering **all three states: valid CSRF token, missing token, and invalid token**. We test both **Servlet + MockMvc** and **Reactive + WebTestClient**, verify allow/deny branches, `SecurityContext`, `@WithMockUser`, and mock JWT/OAuth2/OIDC helpers where appropriate. The goal is not merely a test returning 403, but proof that **an authorized request with a valid token executes exactly once, while requests with missing or invalid tokens never reach business logic**.

The examples use Java 17+, Spring Security 6.x in modern DSL style, Spring Security Test, and JUnit Jupiter. Sample application classes and beans are shown so learners see how to assemble a fixture. Certain mock-bean test annotations depend on the Spring Boot/Spring Framework version; alternatives are noted accordingly. There is no need to disable security or hit a real IdP to test CSRF behavior in isolation.

## 1. CSRF Is a Distinct Check from Authentication and Authorization

Suppose an application has a money-transfer form or payment API:

```text
POST /api/payments
Cookie: JSESSIONID=<session-id>
Content-Type: application/json

{"recipient":"vendor-01","amountCents":129900}
```

Browsers may automatically attach authentication cookies based on cookie policy and request context. Spring Security needs to determine:

1. **Authentication:** which user does the request represent?
2. **Authorization:** does the user hold the authority to create a payment?
3. **CSRF:** does the state-changing request provide anti-forgery proof per the configured mechanism?
4. **Business validation:** are the payload and transaction state valid?

```mermaid
flowchart TD
    A["POST /api/payments"] --> B{"CSRF protection applies?"}
    B -->|"Yes"| C{"CSRF token matches expected token?"}
    C -->|"Missing / invalid"| D["403 Forbidden (default fixture)"]
    C -->|"Valid"| E["Authentication + authorization"]
    B -->|"No"| E
    E -->|"Unauthenticated"| F["401 or login redirect"]
    E -->|"Insufficient authority"| G["403 Forbidden"]
    E -->|"Authorized"| H["Controller / service persists data"]
```

This is a **conceptual diagram**: the actual order of filters, exception handlers, and status codes depends on the stack and configuration. For tests meant to diagnose **CSRF**, supply an **authenticated, fully authorized** `Authentication`. When both token and credentials are missing, the response may be 403 from CSRF instead of 401 from authentication; status alone cannot uniquely pinpoint the cause.

### A CSRF Token Is Not an Access Token

| Component | Answers the Question | Can Be Tested With |
|---|---|---|
| Session cookie | Which browser session does this request belong to? | HTTP session/WebSession tests |
| `Authentication`/authorities | Who is the user and what can they do? | `user()`, `mockUser()`, `jwt()`, `mockJwt()` |
| CSRF token | Does the write request carry a valid token per the CSRF repository/handler? | Servlet `csrf()` or Reactive `csrf()` |
| OAuth2 `state` | Does the login callback match the initial authorization request? | OAuth2 redirect/callback integration |
| OIDC `nonce` | Is the ID token bound to the expected authentication request? | OIDC login/ID token validation |
| Bearer JWT | Is the API access token valid? | Decoder/JWKS/HTTP Bearer tests |

Do not use `@WithMockUser`, `mockJwt()`, or `oidcLogin()` as proof that CSRF was tested. They only supply a mock identity; **CSRF is an independent requirement**. Conversely, a valid CSRF token grants no extra privileges to a user lacking authority.

## 2. Which HTTP Methods Does Spring Security Protect by Default?

Under Spring Security's standard CSRF policy, methods deemed **safe** do not require a CSRF token, whereas unsafe methods do. Without a custom request matcher, the usual convention is:

| HTTP Method | Default CSRF Protection | Notes |
|---|---|---|
| `GET` | Not required | Must not cause business state side effects |
| `HEAD` | Not required | Same safety semantics as GET |
| `OPTIONS` | Not required | CORS preflight is a common case |
| `TRACE` | Not required | Many systems disable TRACE for other reasons |
| `POST` | Required | Create/update data |
| `PUT` | Required | Overwrite/update |
| `PATCH` | Required | Partial modification |
| `DELETE` | Required | Delete data |

If a system configures `requireCsrfProtectionMatcher(...)`, ignores paths, or calls `csrf().disable()` by deliberate policy, test expectations must reflect that design. Do not write a test expecting 403 on an endpoint intentionally exempted from CSRF protection and blame the framework.

**Design constraint:** GET/HEAD must never trigger significant state changes. CSRF protection skips safe methods on that premise; an endpoint like `GET /delete-account` that actually deletes an account is an API design flaw, not something to patch by attaching a hidden token to a GET request.

## 3. Minimum Matrix: Valid, Missing, and Invalid Tokens

Before writing code, hold **the same principal, same authority, and same payload** fixed, varying only the CSRF condition:

| Case | User/Authority | CSRF | HTTP Expected | Business Logic Called? |
|---|---|---|---|---|
| V1 — Valid | Alice, `PAYMENTS_WRITE` | Present, matches repository/handler | 2xx per endpoint | **Exactly 1 time** |
| V2 — Missing | Alice, `PAYMENTS_WRITE` | No accepted header/parameter | 403 | **0 times** |
| V3 — Invalid | Alice, `PAYMENTS_WRITE` | Present but mismatched | 403 | **0 times** |
| A1 — Anonymous | None | Valid token present | 401/302 per entry point | 0 times |
| A2 — Insufficient role | Bob, `PAYMENTS_READ` | Valid token present | 403 | 0 times |
| S1 — Safe method | User allowed by GET rule | Absent | Per GET authorization | No data written |

The 403 codes in V2/V3 reflect the default Spring Security CSRF configuration used in the examples below. If an application defines a custom `AccessDeniedHandler`, the response body, content type, or status may be formatted differently; assert against your application's contract.

Crucially: **V2 and V3 are two distinct branches**. An implementation might reject missing headers while accidentally accepting any arbitrary string (or vice versa); testing only one is insufficient.

### Why Assert the Service Invocation Count?

Suppose the final response is 403, yet the code already persisted the payment before throwing an error. An assertion checking only `status().isForbidden()` would **pass falsely**. Add `verifyNoInteractions(paymentService)` or assert record counts/side effects did not increase. For V1, verify the service received the expected principal and payload **once**.

## 4. Servlet: Protecting the Endpoint with SecurityFilterChain

Consider a sample REST endpoint. To keep responses independent of a business database, the controller delegates to a service interface mocked in tests:

```java
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

record PaymentCommand(String recipient, long amountCents) {}

interface PaymentService {
    void submit(String username, PaymentCommand command);
}

@RestController
class PaymentController {
    private final PaymentService service;

    PaymentController(PaymentService service) {
        this.service = service;
    }

    @PostMapping("/api/payments")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void create(
            @RequestBody PaymentCommand command,
            Authentication authentication) {
        service.submit(authentication.getName(), command);
    }
}
```

Example **Servlet** security configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.configuration
        .EnableWebSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class PaymentServletSecurity {

    @Bean
    SecurityFilterChain paymentChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/payments")
                    .hasAuthority("PAYMENTS_WRITE")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

`csrf(Customizer.withDefaults())` explicitly expresses the intent to keep CSRF enabled. In an uncustomized application, CSRF is usually enabled by default; writing it explicitly in the fixture keeps readers from relying on assumptions. `PAYMENTS_WRITE` is an exact `GrantedAuthority`, not the role `ROLE_PAYMENTS_WRITE`.

> **Test boundary:** This configuration illustrates an API using sessions/browsers or auto-sent credentials, where CSRF protects state-changing requests. For an API accepting only Bearer tokens in the `Authorization` header with no browser-attached credentials, the threat model differs; do not blindly copy this policy or disable CSRF without evaluating the real attack surface.

## 5. MockMvc: The Complete Trio of Tests

In Servlet tests, the CSRF helper comes from the **exact package**:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
```

The test slice below assumes Spring Boot tests have `spring-security-test`, Mockito, JUnit Jupiter, and the application classes from section 4:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import org.springframework.test.web.servlet.request.MockMvcRequestBuilders;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@WebMvcTest(controllers = PaymentController.class)
@Import(PaymentServletSecurity.class)
class PaymentCsrfMvcTest {

    @Autowired MockMvc mvc;

    @MockitoBean PaymentService service;

    private static final String JSON =
        "{\"recipient\":\"vendor-01\",\"amountCents\":129900}";

    private static RequestPostProcessor operator() {
        return user("alice").authorities(
            new SimpleGrantedAuthority("PAYMENTS_WRITE"));
    }

    @Test
    void validCsrfTokenAllowsExactlyOnePayment() throws Exception {
        mvc.perform(post("/api/payments")
                .with(operator())
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(JSON))
            .andExpect(status().isNoContent());

        verify(service).submit(
            eq("alice"), any(PaymentCommand.class));
    }

    @Test
    void missingCsrfTokenRejectsWithoutPayment() throws Exception {
        mvc.perform(post("/api/payments")
                .with(operator())
                .contentType(MediaType.APPLICATION_JSON)
                .content(JSON))
            .andExpect(status().isForbidden());

        verifyNoInteractions(service);
    }

    @Test
    void invalidCsrfTokenRejectsWithoutPayment() throws Exception {
        mvc.perform(post("/api/payments")
                .with(operator())
                .with(csrf().useInvalidToken())
                .contentType(MediaType.APPLICATION_JSON)
                .content(JSON))
            .andExpect(status().isForbidden());

        verifyNoInteractions(service);
    }
}
```

`@MockitoBean` belongs to Spring Framework versions supporting bean-override annotations (e.g., Spring Framework 6.2+ / compatible Spring Boot). Older Spring Boot projects can use Spring Boot's `@MockBean` instead. Import the matching class for your project, e.g., `org.springframework.test.context.bean.override.mockito.MockitoBean`. Do not declare both on the same bean "just in case".

**How the tests work:**

- `.with(operator())` attaches an authenticated principal with `PAYMENTS_WRITE` to the request.
- `.with(csrf())` uses the Servlet CSRF request post-processor to supply a token accepted by the test infrastructure.
- Omitting `csrf()` tests the **missing token** branch.
- `.with(csrf().useInvalidToken())` submits an intentionally invalid token for the **invalid token** branch.
- `verifyNoInteractions(service)` confirms the controller/service was not invoked when the CSRF filter blocked the request.

This verifies **CSRF validation inside the security filter chain**, not proof that a real browser stores and sends cookies per policy. The helpers synthesize a valid token at the test layer; testing real-world sessions/cookies requires an HTTP round trip covered in later sections.

### Do Not "Fix" Token Failures by Disabling CSRF

The following makes both denial cases meaningless:

```java
// Do not use as a quick test fix:
http.csrf(csrf -> csrf.disable());
```

If a group of endpoints is genuinely exempted from CSRF, document the threat model and write matching tests. Never disable CSRF application-wide simply because a test lacked a token, especially when browsers send session cookies automatically.

## 6. Understanding Servlet Helpers: Parameter vs. Header

With `SecurityMockMvcRequestPostProcessors.csrf()`:

```java
// Valid token as a request parameter (depending on repository/handler).
mvc.perform(post("/api/payments")
        .with(operator())
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content(JSON))
    .andExpect(status().isNoContent());

// Valid token as the HTTP header expected by the CSRF repository.
mvc.perform(post("/api/payments")
        .with(operator())
        .with(csrf().asHeader())
        .contentType(MediaType.APPLICATION_JSON)
        .content(JSON))
    .andExpect(status().isNoContent());

// Intentionally invalid token: must still be rejected.
mvc.perform(post("/api/payments")
        .with(operator())
        .with(csrf().asHeader().useInvalidToken())
        .contentType(MediaType.APPLICATION_JSON)
        .content(JSON))
    .andExpect(status().isForbidden());
```

Combining `asHeader()` and `useInvalidToken()` is part of the Servlet test post-processor API. The exact header and parameter names depend on the application's `CsrfTokenRepository`. Spring Security typically supports `_csrf` as a request parameter and `X-CSRF-TOKEN` as a header for the default repository; `CookieCsrfTokenRepository` or custom handlers may use `X-XSRF-TOKEN`.

**Never add both** a valid token from `csrf()` and a "wrong" header expecting the wrong header to win. When a request supplies **two token locations**, the handler may prioritize one over the other; tests must account for the configured token resolution order. To test an invalid token, ensure the request has **only the single token source under test** or use the helper's `useInvalidToken()` API.

## 7. Adding Negative Cases: Role and Anonymous

Once the CSRF trio passes, add cases isolating **authorization** and **authentication**. Both cases include a **valid CSRF token** so the request passes the CSRF filter first:

```java
@Test
void authenticatedWithoutWriteAuthorityIsForbidden()
        throws Exception {
    mvc.perform(post("/api/payments")
            .with(user("bob").authorities(
                new SimpleGrantedAuthority("PAYMENTS_READ")))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content(JSON))
        .andExpect(status().isForbidden());

    verifyNoInteractions(service);
}

@Test
void anonymousWithValidCsrfIsNotAuthenticated()
        throws Exception {
    mvc.perform(post("/api/payments")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content(JSON))
        .andExpect(status().isUnauthorized());

    verifyNoInteractions(service);
}
```

These methods are **added to `PaymentCsrfMvcTest`**. Because the fixture enables `httpBasic()`, anonymous with valid CSRF typically returns `401 Unauthorized`. If an app uses form/OIDC login, anonymous may get a 302 redirect. Do not write an anonymous test **without CSRF** and assert 401 unconditionally: the CSRF filter may reject it with 403 before the authentication entry point runs.

Thus, the same HTTP 403 status can stem from **two independent causes**:

- Valid `PAYMENTS_WRITE` but missing/invalid CSRF token ⇒ **CSRF rejection**.
- Valid CSRF token but only `PAYMENTS_READ` ⇒ **authorization rejection**.

Keeping all other conditions constant helps distinguish the two causes and prevents misdirected policy edits.

## 8. Verifying Payloads and Preventing Side Effects

When a controller uses `@RequestBody`, sending a valid JSON body provides two benefits:

1. The valid-token case will not fail with 400 from JSON binding or validation, avoiding confusion with CSRF errors.
2. The missing/invalid token cases pass through the same business input and prove **CSRF blocks before the controller calls the service**.

With a mocked service, you can assert the captured payload:

```java
ArgumentCaptor<PaymentCommand> command =
        ArgumentCaptor.forClass(PaymentCommand.class);

verify(service).submit(eq("alice"), command.capture());
assertThat(command.getValue().recipient())
        .isEqualTo("vendor-01");
assertThat(command.getValue().amountCents())
        .isEqualTo(129_900L);
```

This assertion augments/replaces the check in the valid case, not a second test running on a mock with prior unreset interactions. If the real service writes to a database or emits events, verify records/messages change once in the valid case and **remain unchanged** in denied cases.

**Avoid shared mutable state in CI:** Mockito mock beans may be cached by Spring TestContext alongside the `ApplicationContext`. If multiple parallel tests reset, stub, or verify the same singleton mock, results can interfere. Isolate test contexts/fixtures or run classes sharing a mock sequentially; avoid mutating global mocks across executions.

## 9. Reactive: CSRF Filter in SecurityWebFilterChain

In WebFlux, Spring Security uses `ServerHttpSecurity` and `SecurityWebFilterChain`, **not** Servlet `HttpSecurity` or `CsrfFilter`. An equivalent configuration to section 4:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive
        .EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class PaymentReactiveSecurity {

    @Bean
    SecurityWebFilterChain paymentChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.POST, "/api/payments")
                    .hasAuthority("PAYMENTS_WRITE")
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

At the Reactive layer, business services return publishers. Keep the entire pipeline in one chain so completion signals, errors, and context propagate properly:

```java
import org.springframework.http.HttpStatus;
import org.springframework.security.core.context
        .ReactiveSecurityContextHolder;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

interface ReactivePaymentService {
    Mono<Void> submit(String username, PaymentCommand command);
}

@RestController
class ReactivePaymentController {
    private final ReactivePaymentService service;

    ReactivePaymentController(ReactivePaymentService service) {
        this.service = service;
    }

    @PostMapping("/api/payments")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    Mono<Void> create(@RequestBody Mono<PaymentCommand> body) {
        return ReactiveSecurityContextHolder.getContext()
            .map(context -> context.getAuthentication().getName())
            .flatMap(username ->
                body.flatMap(command ->
                    service.submit(username, command)));
    }
}
```

`PaymentCommand` is the record defined in section 4; the Servlet and Reactive samples represent **two independent test application configurations**, not both controllers sharing the same path inside one context. The reactive controller neither calls `subscribe()` nor `block()`; WebFlux subscribes to `Mono<Void>`, and `ReactiveSecurityContextHolder` reads `Authentication` from the request's Reactor Context.

## 10. WebTestClient: The Valid/Missing/Invalid Trio

The Reactive `csrf()` helper comes from **`SecurityMockServerConfigurers`**, not `SecurityMockMvcRequestPostProcessors`:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
```

In a WebFlux test slice with `SecurityWebFilterChain`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@WebFluxTest(controllers = ReactivePaymentController.class)
@Import(PaymentReactiveSecurity.class)
class PaymentCsrfWebFluxTest {

    @Autowired WebTestClient client;

    @MockitoBean ReactivePaymentService service;

    private static final String JSON =
        "{\"recipient\":\"vendor-01\",\"amountCents\":129900}";

    private WebTestClient operatorClient() {
        return client.mutateWith(
            mockUser("alice").authorities(
                new SimpleGrantedAuthority("PAYMENTS_WRITE")));
    }

    @Test
    void validCsrfAllowsReactiveRequest() {
        when(service.submit(
                eq("alice"), any(PaymentCommand.class)))
            .thenReturn(Mono.empty());

        operatorClient()
            .mutateWith(csrf())
            .post().uri("/api/payments")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(JSON)
            .exchange()
            .expectStatus().isNoContent();

        verify(service).submit(
            eq("alice"), any(PaymentCommand.class));
    }

    @Test
    void missingCsrfIsForbidden() {
        operatorClient()
            .post().uri("/api/payments")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(JSON)
            .exchange()
            .expectStatus().isForbidden();

        verifyNoInteractions(service);
    }

    @Test
    void invalidCsrfIsForbidden() {
        operatorClient()
            .post().uri("/api/payments")
            .header("X-CSRF-TOKEN", "definitely-not-valid")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(JSON)
            .exchange()
            .expectStatus().isForbidden();

        verifyNoInteractions(service);
    }
}
```

Just like Servlet, `@MockitoBean` requires Spring Framework bean-override support; older Spring Boot projects can use `@MockBean` with the matching imports. Avoid sharing a mock service across test classes running concurrently.

**Why does the invalid test omit `mutateWith(csrf())`?** In the default fixture, `csrf()` populates a valid token for the exchange. Calling the helper while also attaching an intentionally wrong header can place multiple token forms on the request, causing the handler to pick an unexpected source. Here we send only an invalid CSRF header and let the WebFlux CSRF filter/repository enforce the expected token.

With a customized WebFlux CSRF repository/handler, the accepted header **may not be `X-CSRF-TOKEN`**. Adjust the header name to match the configuration and make sure the handler actually reads the tested invalid token. To prove that a token *mismatches a session-issued token*, add the session-bound tests in section 13.

### Adding Authentication and Authority Conditions

```java
@Test
void validCsrfButWrongAuthorityIsForbidden() {
    client.mutateWith(
            mockUser("bob").authorities(
                new SimpleGrantedAuthority("PAYMENTS_READ")))
        .mutateWith(csrf())
        .post().uri("/api/payments")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(JSON)
        .exchange()
        .expectStatus().isForbidden();

    verifyNoInteractions(service);
}

@Test
void validCsrfWithoutAuthenticationIsUnauthorized() {
    client.mutateWith(csrf())
        .post().uri("/api/payments")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(JSON)
        .exchange()
        .expectStatus().isUnauthorized();

    verifyNoInteractions(service);
}
```

Place these two methods in the Reactive test class above. With `httpBasic()` in the fixture, anonymous with a valid CSRF token typically returns 401. If Spring Security configures form login, OAuth2/OIDC login, or a custom entry point, it may return a 302 redirect or another error response. Either way, the request **must not trigger a payment**.

## 11. Comparing Helpers Across Both Stacks

| Test Aspect | Servlet / MockMvc | Reactive / WebTestClient |
|---|---|---|
| Attach mock user | `.with(user("alice"))` | `.mutateWith(mockUser("alice"))` |
| Attach valid CSRF token | `.with(csrf())` | `.mutateWith(csrf())` |
| Invalid CSRF token | `.with(csrf().useInvalidToken())` | Send invalid token per repository/handler; do not assume Servlet API exists |
| Send token as header | `.with(csrf().asHeader())` | Configure exchange/helper or send header per policy |
| Security configuration | `HttpSecurity` / `SecurityFilterChain` | `ServerHttpSecurity` / `SecurityWebFilterChain` |
| Session | `MockHttpSession` | `WebSession`/cookie exchange |
| Principal in code | `SecurityContextHolder`/request Authentication | `ReactiveSecurityContextHolder`/Reactor Context |
| Assert HTTP response | `.andExpect(status()...)` | `.expectStatus()...` |

The two `csrf()` methods share a name yet **belong to different packages and return different types**. Do not import `SecurityMockMvcRequestPostProcessors.csrf` and try passing it to `WebTestClient.mutateWith(...)`. Likewise, do not use `.with(mockUser())` in Servlet tests.

When building clients manually, integrate security properly:

```java
// Servlet:
MockMvc mvc = MockMvcBuilders.webAppContextSetup(webContext)
    .apply(springSecurity())
    .build();

// Reactive:
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

`springSecurity()` on these two lines are static methods from **two distinct test packages**. When using `@AutoConfigureMockMvc` or Spring Boot's auto-configured `WebTestClient`, manual setup is usually unnecessary. A client bound straight to a controller without security filters **cannot prove CSRF was enforced**.

## 12. Do Not Confuse CSRF Tokens with Body Validation or Authentication Failures

When investigating a failure, check in order:

| HTTP Result | Possible Cause | How to Isolate Cause |
|---|---|---|
| 204 | Request passed policy and service succeeded | Verify service called with expected payload |
| 403 | Missing or invalid CSRF | Supply valid authentication/authority and vary only the token |
| 403 | Insufficient authority | Attach valid CSRF and vary only the authority |
| 401 / 302 | Unauthenticated | Attach valid CSRF and send anonymous request |
| 400 | JSON binding/validation failed | Compare valid JSON payload with valid CSRF |
| 404 | Wrong path or handler | Verify route; avoid blaming CSRF rejection |
| 405 | HTTP method not mapped | Verify `@PostMapping` and request method |
| 500 | Service or exception handler error | Inspect stack trace; do not assume CSRF |

Many tests fail unexpectedly because of:

```java
// Insufficient: missing both authentication and CSRF at the same time.
mvc.perform(post("/api/payments")
    .contentType(MediaType.APPLICATION_JSON)
    .content(JSON))
    .andExpect(status().isUnauthorized());
```

If the CSRF filter blocks before authentication runs, this request can return 403; therefore, **anonymous** tests must carry a valid CSRF token when isolating authentication failures. Conversely, **missing-CSRF** tests must carry an authorized principal to isolate the token issue.

In browser environments, 403 responses can also come from custom CORS/CSRF rules or gateways. Tests should execute the real `SecurityFilterChain`/`WebFilterChain` and observe side effects to confirm the cause.

## 13. Next Step: Testing Real Tokens Issued and Bound to a Session

`.with(csrf())` and `.mutateWith(csrf())` are great for verifying authorization and the CSRF filter, yet they do not prove **a browser can fetch a token, retain the cookie/session, and submit the token back properly**.

For an application using `HttpSessionCsrfTokenRepository` (Servlet) or `WebSessionServerCsrfTokenRepository` (WebFlux) under a session-based policy, a realistic test simulates:

1. The browser sends a `GET` to a form or valid endpoint so the app can generate and issue a CSRF token.
2. The test retains the session cookie/HTTP session **together with the issued token**.
3. The test sends a `POST` with that same session and token ⇒ allowed if authentication/authority are valid.
4. The test sends a `POST` with that same session but **missing token** ⇒ denied.
5. The test sends a `POST` with that same session and a **different token** ⇒ denied.
6. The test sends **session A's** token with **session B's** cookie ⇒ denied.

```mermaid
sequenceDiagram
    actor Browser
    participant App as Spring Security
    Browser->>App: GET /payment-form
    App-->>Browser: Form with CSRF token + Set-Cookie session
    Browser->>App: POST /api/payments + cookie A + token A
    App-->>Browser: 204, business logic runs
    Browser->>App: POST /api/payments + cookie A (missing token)
    App-->>Browser: 403, no data written
    Browser->>App: POST /api/payments + cookie A + wrong token
    App-->>Browser: 403, no data written
    Browser->>App: POST /api/payments + cookie B + token A
    App-->>Browser: 403, no data written
```

**Precondition:** the test application must expose a form-rendering route or a valid token-issuing endpoint. In Spring Security 6, CSRF tokens may be **deferred/lazy loaded** and **masked** to mitigate BREACH. Any arbitrary GET returning 200 **does not guarantee** a session was created or the token was materialized. The rendering layer or test endpoint must **deliberately access the CSRF token value**.

### CSRF Endpoint Only for Fixtures / Trusted UI

In a test Servlet application, a small endpoint can return the token created by the security filter:

```java
import java.util.Map;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfFixtureController {

    @GetMapping("/csrf")
    Map<String, String> current(
            @RequestAttribute("_csrf") CsrfToken token) {
        return Map.of(
            "headerName", token.getHeaderName(),
            "parameterName", token.getParameterName(),
            "token", token.getToken());
    }
}
```

For this endpoint to work, the test security configuration must allow `GET /csrf` with appropriate authentication, e.g., declared before `anyRequest().denyAll()`:

```java
.requestMatchers(HttpMethod.GET, "/csrf")
    .authenticated()
```

This is an **illustrative fixture**, not a requirement to expose a token-issuing endpoint to arbitrary clients in production. If the application renders hidden CSRF fields in Thymeleaf/JSP or provides tokens to an SPA, test that exact mechanism. Any token-providing endpoint must respect same-origin/CORS policies and never be publicly cached; CSRF tokens are not public data for arbitrary websites to read.

### MockMvc Using a Repository-Generated Token

With `/csrf` and `PaymentController` above, a test can read the JSON token under the same session:

```java
@Test
void tokenFromSameSessionIsAccepted() throws Exception {
    MvcResult issued = mvc.perform(get("/csrf")
            .with(operator()))
        .andExpect(status().isOk())
        .andReturn();

    JsonNode json = objectMapper.readTree(
        issued.getResponse().getContentAsString());
    String token = json.path("token").asText();
    String headerName = json.path("headerName").asText();
    MockHttpSession session =
        (MockHttpSession) issued.getRequest().getSession(false);

    assertThat(session).isNotNull();
    assertThat(token).isNotBlank();

    mvc.perform(post("/api/payments")
            .session(session)
            .with(operator())
            .header(headerName, token)
            .contentType(MediaType.APPLICATION_JSON)
            .content(JSON))
        .andExpect(status().isNoContent());

    verify(service).submit(
        eq("alice"), any(PaymentCommand.class));
}
```

This method is **added to an integration fixture** containing `CsrfFixtureController`, an injected `ObjectMapper objectMapper`, and configuration permitting `GET /csrf`. Additional imports include `com.fasterxml.jackson.databind.JsonNode`, `MockHttpSession`, and `MvcResult`. To run it, the test slice must include the fixture controller or use `@SpringBootTest` with the matching configuration.

Unlike `.with(csrf())`, the token is **extracted from an earlier request's response** and re-sent in a later request under the **same session**. If the CSRF token is masked per request, send the exact emitted value via the configured header/parameter and request handler; never pull raw tokens from the repository and substitute them arbitrarily.

### Testing a Token from Another Session

After establishing two independent sessions, intentionally combine **token from A** with **cookie/session B** and assert 403 with no side effects. Create each session through the same token-issuing flow rather than constructing an empty `MockHttpSession` with a random header; that way you genuinely test a **mismatch between two legitimately issued tokens**.

Note that Spring Security Test's `csrf()` can synthesize a valid token for the request and defeat cross-session mismatch detection. In tests sending session A's token to session B, use the **actual token read from the issuing step** and never call `.with(csrf())` on the intentionally forged request.

## 14. CookieCsrfTokenRepository and SPA Applications

An SPA typically obtains its CSRF token from HTML bootstrap, a token endpoint, or an application-issued cookie. Spring Security offers `CookieCsrfTokenRepository` on Servlet and an equivalent cookie repository mechanism on Reactive to support reading the token from a cookie and returning it in an HTTP header.

Example browser flow:

```text
Response from application:
  Set-Cookie: XSRF-TOKEN=<test-token>; Path=/; Secure; SameSite=Lax

Same-origin JavaScript reads the token per application policy
and sends it on state-changing requests:
  X-XSRF-TOKEN: <token value formatted as accepted by the handler>

The browser also attaches cookies permitted by policy.
```

This is a **conceptual model**: cookie name, header name, `HttpOnly`, `SameSite`, token encoding/masking, and request handler **must match the deployment configuration**. Never write JavaScript assuming a raw cookie token always equals an XOR-masked request attribute token.

### CSRF Cookie Differs from Session Cookie

| Cookie | Purpose | Attributes to Watch |
|---|---|---|
| `JSESSIONID`/`SESSION` | Identifies the session, may bind Authentication | Typically `HttpOnly; Secure`, tight host/path scope |
| `XSRF-TOKEN` | Delivers CSRF token to client per config | Some SPAs read it via JavaScript, so `HttpOnly` may differ |

**Never remove `HttpOnly` from the session cookie just because the SPA needs to read the CSRF token**. Also never allow untrusted-origin JavaScript to read CSRF tokens through a CORS misconfiguration.

In Spring Security 6, **deferred CSRF tokens** and **BREACH protection** may apply XOR/masking to values embedded in HTML. If an SPA reads a **raw CSRF token from a cookie** and sends it in a header, the handler must be intentionally configured to support that resolution mode. Never disable CSRF protection or replace cookie/session tokens with fixed strings just because a Spring Security upgrade triggered 403s.

### Required SPA Test Cases

| Case | Cookie/Session | CSRF Header | Expected |
|---|---|---|---|
| Proper client init | Server-issued cookie | Valid format, matching token | 2xx if authorized |
| Missing header | Valid cookie | Absent | 403 |
| Invalid header | Valid cookie | Wrong token | 403 |
| Missing cookie (if repository relies on cookie) | No token/session per policy | Header from old session | Denied |
| Fresh login | Session/token may rotate | Old header/token | Denied if repository/strategy invalidated old token |
| Valid token, missing role | Authenticated session | Valid header | 403 from authorization |
| Cross-origin | Browser enforces SameSite/CORS | Malicious script cannot read header freely | No unauthorized action or data leak |

An HTTP client test that manually attaches cookies and headers can pass checks that a **real browser would block due to SameSite, Secure, Path, or Domain**. Therefore, real SPA/browser apps also need cookie-policy and origin testing beyond MockMvc/WebTestClient.

## 15. Token Rotation After Login/Logout and Session Fixation

Some Spring Security configurations **clear or rotate CSRF tokens** upon successful authentication or logout to limit token reuse. Session IDs may also change for session fixation protection. Do not write tests assuming the exact same token/session persists forever if deployment policy rotates them.

A useful regression flow:

1. Start an unauthenticated session and obtain token A from a form/CSRF endpoint.
2. Perform a real login through the filter and observe the new session cookie (if rotated by policy).
3. Fetch token B from a post-login request using the mechanism provided by the real application.
4. Send POST with token B and the current session ⇒ allowed if authorized.
5. Send old token A ⇒ must be rejected **if the application's rotation/invalidation strategy invalidates token A**.
6. Logout; attempt POST or data access with pre-logout cookies/tokens ⇒ must not be treated as a valid authenticated session.

In modern Spring Security, CSRF tokens may be cleared upon authentication or logout according to configured strategies/handlers, and new tokens may only be issued **when the client accesses them** due to deferred loading. Consequently, after login, an SPA may need to **refresh its token** before the next write request.

Do not misattribute a 403 caused by a stale post-login token to "user lacks permission". Fetch the new token, keep the same `Authentication`/authority, and re-verify. Do not use `@WithMockUser` to claim rotation works: the annotation does not run the full login lifecycle or session fixation behavior.

## 16. Bearer JWT, OAuth2/OIDC, and Choosing a CSRF Policy

In the SPRING_SECURITY_TESTING module, learners also use `jwt()`, `mockJwt()`, `oauth2Login()`, and `mockOidcLogin()`. These helpers **do not automatically decide** whether an endpoint requires CSRF.

| Application Type | Auto-Sent Browser Credentials? | How to Evaluate CSRF |
|---|---|---|
| MVC form login + session cookie | Yes | CSRF protection is usually critical |
| WebFlux browser login + WebSession cookie | Yes | Test unsafe methods |
| Browser OIDC Login + session | Yes on post-login app requests | Do not disable CSRF simply for using OIDC |
| API accepting Bearer token explicitly set in `Authorization` | Usually not auto-sent | May use a different CSRF policy if no auto-sent cookies/Basic auth are accepted |
| JWT stored in an auto-sent cookie | Yes | CSRF risk remains even though the token is a JWT |
| HTTP Basic with browser-cached credentials | May be auto-sent | Evaluate CSRF rather than assuming "Basic is stateless so safe" |
| Mixed cookie session and Bearer API | At least one auto-sent path | Verify matchers/entry points and protect the cookie path properly |

For a **stateless Bearer-only API** with a documented threat model, a team may intentionally exempt certain endpoints from CSRF. In that case, **do not** force missing-token tests to expect 403 when the configuration deliberately omits CSRF; instead, test that the exemption is scoped **strictly** and that cookie credentials cannot accidentally bypass CSRF.

Example of an app mixing UI sessions and API tokens:

```text
POST /web/profile       -> cookie session, CSRF required
POST /api/public-events -> Bearer-only policy, separate CSRF decision
POST /admin/settings    -> role + session + CSRF required
```

Global `csrf().disable()` is not recommended when an app serves both browser login pages and Bearer APIs. When splitting into multiple security filter chains, test **every chain and endpoint matcher**: requests must never fall into a broad "Bearer-only" chain that bypasses CSRF for cookie-authenticated routes.

### Where Are JWT/OIDC Helpers Useful?

```java
// Servlet: test authorization with a mock JWT principal.
mockMvc.perform(post("/api/payments")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("PAYMENTS_WRITE")))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content(JSON))
    .andExpect(status().isNoContent());
```

If the `SecurityFilterChain` in tests requires only `PAYMENTS_WRITE` and keeps CSRF enabled, this mock JWT helper can verify **authorization + CSRF**. However, it **does not verify JWT/JWKS signatures**. For browser OAuth2/OIDC login, `oidcLogin()`/`mockOidcLogin()` mocks a post-login principal without exercising redirects, token endpoints, session cookies, or real CSRF token issuance.

## 17. Testing Behavior Over HTTP/Browser Instead of Helpers Alone

In a real browser-session application, an end-to-end test can be split into two stages:

**Token-issuing stage:** the browser visits a same-origin form page, receives a session cookie and a CSRF token delivered via a hidden field, valid JSON response, or cookie per configuration.

**Request-submission stage:** the browser sends a POST with body and the **matching session cookie**; the test suite issues three distinct requests:

```text
Case 1 — valid:
  Cookie: <session A cookie>
  X-CSRF-TOKEN: <valid token issued for session A>
  Expected: 2xx if authenticated and authorized

Case 2 — missing:
  Cookie: <session A cookie>
  No CSRF request header/parameter
  Expected: 403, no side effects

Case 3 — invalid:
  Cookie: <session A cookie>
  X-CSRF-TOKEN: definitely-invalid
  Expected: 403, no side effects
```

Header names in this example assume the CSRF repository/handler accepts `X-CSRF-TOKEN`. For SPAs using `X-XSRF-TOKEN`, substitute the configured name. Never commit real session IDs or CSRF tokens to source code or print them in CI logs.

When using a non-browser HTTP client, **do not assume it enforces SameSite**. It may attach cookies on cross-site POSTs where a real browser would withhold them. Add browser automation when testing cookie behavior across OAuth2/OIDC redirects or cross-origin form POSTs.

### Minimum Information to Record Per Request

| Field | Safe to Log? | Purpose |
|---|---|---|
| HTTP method/path | Yes, if free of sensitive data | Identify applied rule |
| Security chain/CSRF matcher | Can label in test reports | Know whether CSRF applies |
| Authentication present/absent | Log boolean state, not credentials | Isolate authentication failures |
| Tested authority | Can log mock authority name | Isolate authorization failures |
| Token present/missing, valid/invalid | Log status only, never raw value | Isolate CSRF failures |
| Session ID, CSRF token, OAuth2 code | **Never** log verbatim | Prevent session data leaks |
| HTTP status and service call count | Yes | Prove behavior and side effects |

When investigating why a POST was marked invalid, check **whether the cookie/session matched, which request issued the token, and which header name is accepted** instead of dumping full `Cookie` headers and tokens to the console.

## 18. CSRF, CORS, and SameSite: Three Distinct Layers

Cross-site browser errors are often lumped together as "CSRF errors", yet at least three mechanisms must be distinguished:

| Mechanism | Protects / Governs What? | What Tests Need |
|---|---|---|
| CSRF token validation | Does an unsafe request carry proof matching the token repository? | Valid/missing/invalid trio, side effects |
| CORS | May scripts on another origin read/send cross-origin requests per browser policy? | Preflight, allowed/denied origins, credentials |
| SameSite cookie | Does the browser attach cookies based on site and navigation/request context? | Browser GET/POST tests, cookie attributes |

**CORS is not a replacement for CSRF**. A cross-site HTML form POST can still trigger side effects even if foreign-origin JavaScript cannot read the response, because the browser already sent the request. Conversely, a blocked CORS preflight can fail **before the endpoint receives the POST** and does not prove the CSRF filter works.

**SameSite does not completely replace CSRF tokens** for every threat model. Site and origin are distinct concepts; browsers may still send cookies in certain permitted contexts even for unintended actions. When protecting browser-session applications, evaluate layered defenses.

### Preflight OPTIONS Is Not a "POST Missing CSRF"

Browsers may send:

```http
OPTIONS /api/payments HTTP/1.1
Origin: https://frontend.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Under the default CSRF matcher, `OPTIONS` is safe and normally needs no CSRF token. If the server fails at this step, inspect CORS configuration and filter ordering rather than trying to inject `csrf()` onto OPTIONS. Once preflight succeeds, the **subsequent real POST** must still pass CSRF validation if required by the endpoint.

## 19. Non-Flaky Parallel Test Strategies

Because CSRF often involves sessions and token repositories, parallel tests share state hazards more readily than stateless controller tests. In CI:

- Create a **fresh session per case**, or reuse one controlled session **within the same case** when testing replay/mismatch.
- Never share `MockHttpSession`, `WebSession` cookie jars, or CSRF token values via `static` fields across tests.
- Never mutate a singleton CSRF repository or handler while other tests are running.
- When using `@MockitoBean`/`@MockBean`, avoid having two parallel tests stub/reset the same mock bean in a cached `ApplicationContext`; isolate contexts or run mock-sharing classes sequentially.
- For database integration tests, clean up only records owned by the current case; never `deleteAll()` while sibling cases run.
- For browser E2E, each test profile/user needs isolated cookie storage; never assume a login from one test carries over to the next.
- When using `RANDOM_PORT`, read the assigned port from Spring Boot; never hardcode fixed ports across parallel forks or CI jobs.

A missing/invalid token test returning 403 **is insufficient** if the service never ran only because a record was missing from the database or another test logged the user out. Verify both the valid-token control case and domain data to preserve test validity.

### Running a Matrix Rather Than a Single Happy Path

Scenarios to include in a test suite:

| Group | Case | Verify |
|---|---|---|
| Core CSRF | Valid POST | 2xx + service called exactly once |
| Core CSRF | POST missing token | 403 + service called 0 times |
| Core CSRF | POST invalid token | 403 + service called 0 times |
| CSRF transport | Token as parameter | Accepted if policy allows |
| CSRF transport | Token as header | Accepted if policy allows |
| CSRF session | Session A token + session B | Denied |
| HTTP methods | GET without CSRF | Not rejected by CSRF; auth still enforced |
| HTTP methods | PUT/PATCH/DELETE without CSRF | Denied if under same matcher |
| Authentication | Anonymous + valid CSRF | 401 or redirect per entry point |
| Authorization | Missing authority + valid CSRF | 403, no side effects |
| SPA/browser | Raw cookie token and handler config | Accepts only properly formatted token per config |
| Lifecycle | Post-login/logout | Old token/session handled per strategy |
| Scope | Intentionally CSRF-exempt endpoint | Not blocked by CSRF, yet auth enforced |
| Security policy | Invalid JSON body + valid CSRF | Binding/validation error, not confused with CSRF |

Not every application needs every row in one test class. Select the rows matching your project's **actual** request matchers, CSRF repository, and login mechanisms.

## 20. Debugging Checklist When Requests Still Return 403

When a test supplies a CSRF token and still gets 403, check in order:

1. **Did security filters actually run?** MockMvc needs the Spring Security filter chain; WebTestClient needs `SecurityWebFilterChain` and the matching configurer.
2. **Does the endpoint require CSRF?** Check unsafe method, request matchers/ignore rules, and active filter chain.
3. **Was Authentication supplied?** Is the principal the right type and marked authenticated on the request?
4. **Is the authority exact?** `PAYMENTS_WRITE` differs from `ROLE_PAYMENTS_WRITE` and `SCOPE_payments.write`.
5. **Where is the token placed?** Do header/parameter names match the repository and handler?
6. **Which session owns the token?** Is the request using the same cookie/session that issued the token?
7. **Raw or masked token?** In Spring Security 6, verify the CSRF request handler/BREACH policy; do not mix raw cookie values with masked fields arbitrarily.
8. **Was the token rotated/cleared?** After login/logout, do you need to fetch a fresh token?
9. **Are both valid and invalid tokens present?** If a test sends both, the handler may read the unintended source.
10. **Did CSRF actually produce the 403?** Role/access-denied handlers, authentication, validation, or reverse proxies can also return errors.
11. **Did the service execute?** Do not let status-only assertions hide side effects or routing mismatches.
12. **Does it fail only in the full suite?** Check shared session/mock/cache/DB state before increasing timeouts.

### Diagnostic Reference Table

| Symptom | Initial Diagnosis | Minimal Repro Check |
|---|---|---|
| Missing token accepted | CSRF disabled, overly broad ignore matcher, or test bypasses filters | Send POST without helper + check chain config |
| Invalid token accepted | Handler reads valid token from a second source or broken custom repository | Send only one invalid token and check source resolution |
| Valid token still gets 403 | Missing role, session mismatch, or masking/handler mismatch | Keep full authority, use real token from same session |
| GET without token gets 403 | Authorization/route/custom matcher, not default CSRF | Attach full auth and inspect matcher |
| Anonymous POST without token returns 403 instead of 401 | CSRF blocked before authentication | Retry anonymous POST with valid CSRF |
| POST without token returns 302 | Entry point/form flow ran first or CSRF matcher skipped it | Check filter order, config, and `Location` |
| First SPA POST after login gets 403 | Old token cleared/deferred; cookie/token not refreshed | Fetch CSRF token after login and retry |
| WebFlux `csrf().useInvalidToken()` fails to compile | Applying Servlet API to Reactive | Send invalid token per WebFlux config instead of copying post-processor |
| Token from test A makes test B pass | Shared session/cookie or mock config leak | Create two independent sessions and test cross-session mismatch |

## 21. Integrated Hands-On Exercise

Build a payment transfer API across both **Servlet** and **Reactive** test implementations. Endpoint `POST /api/payments` requires `PAYMENTS_WRITE`, accepts JSON `PaymentCommand(recipient, amountCents)`, returns 204 on success, and invokes `PaymentService.submit(...)` exactly once. Keep CSRF enabled in the security chain for these tests.

Steps:

1. **Write the Servlet security config** using `HttpSecurity`, `SecurityFilterChain`, `hasAuthority("PAYMENTS_WRITE")`, and explicit CSRF enabled.
2. **Write three MockMvc tests** with identical payload and authorized principal Alice: `csrf()` ⇒ 204, missing token ⇒ 403, `csrf().useInvalidToken()` ⇒ 403. Assert service invocation counts 1/0/0.
3. **Add header cases:** valid `csrf().asHeader()` and invalid `csrf().asHeader().useInvalidToken()`. Never mix another valid token into the invalid request.
4. **Authentication control:** anonymous with valid CSRF must be rejected per entry point (401 or redirect); document the cause.
5. **Authorization control:** Bob with `PAYMENTS_READ` and valid CSRF must receive 403; service called 0 times.
6. **Write the Reactive security config** using `ServerHttpSecurity`/`SecurityWebFilterChain` with the same rule.
7. **Write three WebTestClient tests:** valid `mutateWith(csrf())`, missing without helper, and invalid header token per handler. Verify `ReactivePaymentService` does not run in denied branches.
8. **Session-bound token verification:** add a fixture form/endpoint issuing tokens, retain the cookie/session, POST valid; try token A inside session B to confirm rejection.
9. **Test token lifecycle:** perform real login and logout through the appropriate filters; determine when old tokens are cleared and when new tokens must be fetched.
10. **Test SPA cookie policy:** if using `CookieCsrfTokenRepository`, verify `X-XSRF-TOKEN` and raw/masked token handling per handler.
11. **Test safe method:** GET without a token must still pass CSRF (while respecting its own authentication/authorization rules).
12. **Run the full suite in CI:** ensure each test isolates sessions/mocks/fixtures, logs no tokens or session IDs, and never resets shared beans while parallel classes run.

### Self-Check Questions

**Q1.** Why might a POST missing both CSRF token and authentication return 403 instead of 401?

**Answer:** CSRF protection can reject unsafe requests before the authentication entry point runs. To verify anonymous 401/redirect, supply a valid CSRF token so the authentication condition is isolated.

**Q2.** Why are both missing-token and invalid-token tests needed?

**Answer:** They test two distinct validation branches. An implementation might accidentally accept arbitrary strings while blocking missing values, or vice versa. The suite must catch both bugs.

**Q3.** When `mockMvc.perform(...).with(csrf())` returns 204, does that prove a real browser sends cookies according to SameSite?

**Answer:** No. The helper prepares a valid token for the test exchange; browser cookie policies, session persistence, and UI/API token delivery require separate integration or browser tests.

**Q4.** Must a Bearer JWT API enable CSRF for every request by default?

**Answer:** The decision depends on the threat model, specifically whether browsers attach credentials automatically. Manually attached Authorization Bearer headers differ from auto-sent session cookies; however, if JWTs are stored in cookies, CSRF risk still applies.

**Q5.** If a test with a valid token still returns 403, should you call `csrf().disable()`?

**Answer:** No. Check the security chain, authorities, session, header name, repository, raw/masked request handler, and token rotation first. Disabling CSRF to fix a test can strip protection from the application.

**Completion criteria:** You have a **valid/missing/invalid** suite on both Servlet and Reactive stacks with an authorized principal and fixed payload; the valid case executes exactly one business action, while the other two execute **zero** actions and are rejected per policy. Tests also isolate authentication/authorization failures, respect the limits of `spring-security-test` helpers, and verify real sessions/cookies/tokens at the integration layer when browser protection is required.
