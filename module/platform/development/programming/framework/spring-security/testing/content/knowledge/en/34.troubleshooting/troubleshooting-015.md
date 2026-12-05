# Narrowing Down Failures by Selected Filter Chain, Actual Identity, and Decision Layer

When a Spring Security test returns **401** instead of **200**, or returns **403** even though the user is "logged in," blindly swapping an authority in `@WithMockUser` might make the test green without revealing the root cause. The request may have entered the **wrong `SecurityFilterChain`**, the actual authentication may be **anonymous** or a different principal type than the controller expects, and the denial decision may have originated **in the CSRF filter, `AuthorizationFilter`, method-security proxy, MVC layer, or business service**.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_SECURITY_TESTING** module. The module covers verifying real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications; tools include MockMvc, WebTestClient, `@WithMockUser`, SecurityContext, mocked JWT/OAuth2/OIDC, and allowed or denied cases. This topic establishes a repeatable investigation workflow to **narrow down failures by exact selected filter chain, actual identity, and decision-making layer**.

## 1. Three Diagnostic Axes Not to Collapse Into One

Before changing a test, answer three questions in order:

1. **Which filter chain was selected?** Does the request—with its HTTP method, URL, servlet path, or WebFlux exchange—match the intended chain's `securityMatcher`? Did a higher-priority chain capture the request first?
2. **What is the actual identity?** At the moment of decision, what class is `Authentication`, what is `getName()`, what is `isAuthenticated()`, what type is `principal`, and what strings are in `getAuthorities()`? Was it a verified credential or a pre-attached mock?
3. **Which layer denied it?** An authentication filter, `CsrfFilter`, `AuthorizationFilter`, method-security interceptor, MVC binding, controller, or service?

```mermaid
flowchart TD
    A[Reproduce exact request] --> B[1. Identify selected SecurityFilterChain]
    B --> C{Right chain?}
    C -->|No| D[Check @Order, securityMatcher, path/method]
    C -->|Yes| E[2. Inspect actual Authentication]
    E --> F{Expected principal and authorities?}
    F -->|No| G[Check provider/decoder, context, converter]
    F -->|Yes| H[3. Pinpoint decision point]
    H --> I{Where did error arise?}
    I --> J[CSRF / URL authorization]
    I --> K[Method security]
    I --> L[MVC / Controller / Service]
    J --> M[Verify root cause + side effects]
    K --> M
    L --> M
```

An HTTP status **does not answer all three axes on its own**. For instance:

| Symptom | Two different causes with the same status |
| --- | --- |
| `401` | Wrong password in `BasicAuthenticationFilter`; anonymous request rejected by authentication entry point |
| `403` | Missing `SCOPE_orders.write`; missing CSRF token |
| `403` | `AuthorizationFilter` denies before controller; `@PreAuthorize` denies when controller calls service |
| `200` | Real credentials verified; `@WithMockUser` pre-populated user in context |
| `400` | Passed security yet malformed JSON; custom request-validation filter returned 400 before MVC |
| `409` | Service threw business exception mapped by advice; controller returned 409 directly |

Thus, the diagnostic process must **correlate the request, security context, filter trace, HTTP outcome, and business interactions**, rather than looking solely at `status().isForbidden()`.

## 2. First Axis: How Does FilterChainProxy Select a Chain?

In the Servlet stack, `FilterChainProxy` manages a list of `SecurityFilterChain`s. Each request is matched against chains in order; the **first matching chain** is chosen. Filters and rules from other chains are not combined for that request.

Distinguish precisely:

- **`http.securityMatcher(...)`**: decides whether a **`SecurityFilterChain` applies to the request**.
- **`authorizeHttpRequests(...).requestMatchers(...)`**: decides **authorization rules inside the selected chain**.
- **`@Order`** on `SecurityFilterChain` beans: controls priority when multiple chains exist.
- **`anyRequest()`**: applies only inside the **active chain**, and does not protect anything if no `securityMatcher` matches.

A subtle failure example:

```java
@Bean
@Order(1)
SecurityFilterChain api(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/v1/**") // Applies only to api/v1.
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

If a new endpoint is introduced at `/api/v2/payments`, it falls outside that chain. Without a catch-all chain, Spring Security may **leave that URL unprotected**; with an overly broad fallback chain, it may receive a different rule/entry point than designed. Green tests on `/api/v1/**` do not prove `/api/v2/**` is secure.

**Practical rule:** with multiple chains, usually define an explicit **catch-all fallback chain** policy (e.g., default deny), and write tests for URLs both inside and outside each matcher group.

## 3. Two-Chain Example: API Returns 401, UI Redirects to Login

The same application may need two different HTTP behaviors:

- `/api/**`: HTTP Basic, returning `401` when anonymous; routes gated by scopes.
- `/ui/**`: form login, typically returning `302` redirect to the login page when anonymous.
- Remaining routes denied by a fallback policy rather than permitted automatically.

Illustrative Spring Security Servlet 6.x configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class TriageSecurityChains {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/whoami")
                    .authenticated()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            // Keep CSRF enabled to separate CSRF failures from missing scopes.
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/error").permitAll()
                .requestMatchers("/ui/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

Reading this configuration:

1. `GET /api/orders/42` matches `apiChain` first, so it requires `SCOPE_orders.read`.
2. `POST /api/orders` matches `apiChain` and requires `SCOPE_orders.write`; because CSRF remains enabled, unsafe methods also require a valid CSRF token in tests.
3. `GET /ui/dashboard` does not match `apiChain`, enters the fallback chain, and requires login.
4. `GET /unknown` also enters the fallback chain, yet is blocked by `anyRequest().denyAll()`. It is not open just because it is "outside `/api`."

**Status expectation caveat:** anonymous API calls under HTTP Basic normally get 401; anonymous UI calls under form login normally get a 302 redirect. However, requests blocked by CSRF, custom entry points, or production policies can produce different statuses. This lesson's assertions hold only when this exact sample configuration is loaded.

## 4. Signals Confirming Which Chain a Request Entered

Prefer three types of evidence, ordered from least intrusive to most intrusive:

1. **Read the config and reproduce the exact request**: method, URL, servlet path/context path, forwarded path, HTTP headers, `Accept`, cookies. Never test a different path and extrapolate to the failing path.
2. **Enable logging in the test environment**: watch `FilterChainProxy` handle the request and which filters execute; cross-check order/matchers.
3. **Test chain-characteristic behavior**: an anonymous API call gets a 401 challenge, while an anonymous UI path redirects 302; verify both positive and negative cases.

Example temporary logging in a test profile:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security.web.access=DEBUG
logging.level.org.springframework.security.authorization=TRACE
logging.level.org.springframework.security.web.authentication=DEBUG
```

Logger names and message verbosity vary across Spring Security versions. Correlate logs with the **failing request** rather than assuming a filter name seen during startup logs ran on that request.

**Log safety:** enable debug/trace only in test environments with synthetic data. Never store raw `Authorization` headers, cookies, passwords, client secrets, access/refresh tokens, or sensitive data in CI artifacts. Scrub credentials and personal data before sharing logs in issues.

### Tips for Diagnosing Multiple SecurityFilterChains

| Symptom | Chain hypothesis | Evidence to look for |
| --- | --- | --- |
| API anonymously returns 302 instead of 401 | Form-login chain is selected | `securityMatcher`/`@Order`, log of applied chain |
| New API returns 200 without a token | No matching chain or `permitAll` fallback | Anonymous test and catch-all inspection |
| `/api/orders/42` behaves differently from `/api/orders` | Different method/path matchers | Test both GET/POST and path variables |
| JWT filter exists yet only Basic principals appear | Request hits HTTP Basic chain or test attaches mock user | Authentication type, matchers, and providers |
| `/api/admin` loses permissions after migration | Matcher ordering/chain priority changed | Admin and non-admin test pair on exact URL |
| `/actuator/**` unexpectedly blocked/open | Different management server/chain | Context path, management port, and dedicated matchers |

If no chain matches, that is a **request-protection bug**, not a reason to change test assertions from 401 to 200.

## 5. Second Axis: What Makes Up the "Actual Identity"?

After identifying the chain, inspect the `Authentication` present **at the authorization decision point**, not merely the username declared in test setup.

Properties to inspect:

| Detail | Method / inspection path | Why it matters |
| --- | --- | --- |
| Authentication type | `authentication.getClass()` | Distinguishes username/password, JWT, OAuth2/OIDC |
| Principal name | `authentication.getName()` | Which actor/owner is actually active? |
| Principal type | `authentication.getPrincipal().getClass()` | Does controller expect `UserDetails`, `Jwt`, or `OAuth2User`? |
| Authenticated? | `authentication.isAuthenticated()` | Do not confuse anonymous tokens with valid accounts |
| Authorities | `authentication.getAuthorities()` | Do actual `ROLE_`/`SCOPE_` strings match rules? |
| Details | `authentication.getDetails()` | Request metadata if needed; never use as default authority source |
| JWT claims/issuer/audience | Principal/decoded token (when present) | Did converter and validators build the right identity? |
| OAuth2 registration ID | `OAuth2AuthenticationToken` | Which client/provider logged in? |

**Anonymous caveat:** `AnonymousAuthenticationToken.isAuthenticated()` can return `true` by token construction, yet Spring Security still treats anonymous as **not fully authenticated** through trust resolvers and authorization logic. Therefore, **never** check only `isAuthenticated() == true` and conclude "this is definitely a logged-in user." Check the `Authentication` type and Spring Security rules.

### A Test-Only Diagnostic Endpoint

The example below returns **credential-free** information to help write principal assertions. Never expose such an endpoint publicly in production.

```java
import java.util.List;
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api")
class TriageController {

    private final OrderService orders;

    TriageController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/whoami")
    Map<String, Object> whoami(Authentication authentication) {
        List<String> authorities = authentication.getAuthorities().stream()
            .map(GrantedAuthority::getAuthority)
            .sorted()
            .toList();

        return Map.of(
            "name", authentication.getName(),
            "authenticationType",
                authentication.getClass().getSimpleName(),
            "principalType",
                authentication.getPrincipal().getClass().getSimpleName(),
            "authorities", authorities
        );
    }

    @GetMapping("/orders/{id}")
    OrderView read(@PathVariable String id) {
        return orders.read(id);
    }

    @PostMapping("/orders")
    OrderView create(
            @RequestBody CreateOrderRequest request,
            Authentication authentication) {
        return orders.create(request.sku(), authentication.getName());
    }
}

record CreateOrderRequest(String sku) {}
record OrderView(String id, String owner) {}

interface OrderService {
    OrderView read(String id);
    OrderView create(String sku, String owner);
}
```

This lets you observe the **`Authentication` that reached the controller**, with a caveat: if a filter blocks the request, the controller **never runs**. When 401/403 occurs upstream of the controller, inspect filters/logs/test expectations or place **test-only** instrumentation at the right layer instead of expecting `/api/whoami` to respond.

Never return tokens, full principal objects, session details, or credentials from a diagnostic endpoint. In production, use controlled logs/metrics that never leak security secrets.

## 6. Real Password Fixtures for HTTP Basic

An `@WithMockUser` test does not verify passwords. To distinguish credentials processed by a provider from mocked Authentication, build a test-only `UserDetailsService` and `BCryptPasswordEncoder`.

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.userdetails.*;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

@TestConfiguration(proxyBeanMethods = false)
class TriageTestAccounts {

    @Bean
    PasswordEncoder encoderForTests() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService testUsers(PasswordEncoder encoder) {
        UserDetails reader = User.withUsername("reader")
            .password(encoder.encode("reader-test-password"))
            .authorities("SCOPE_orders.read")
            .build();

        UserDetails writer = User.withUsername("writer")
            .password(encoder.encode("writer-test-password"))
            .authorities("SCOPE_orders.read", "SCOPE_orders.write")
            .build();

        UserDetails guest = User.withUsername("guest")
            .password(encoder.encode("guest-test-password"))
            .authorities("ROLE_GUEST")
            .build();

        return new InMemoryUserDetailsManager(reader, writer, guest);
    }
}
```

In a test context containing only these providers, `httpBasic("reader", "reader-test-password")` sends a Basic header to `BasicAuthenticationFilter`, and username/password are verified via `AuthenticationManager` and `UserDetailsService`. By contrast, `.with(user("reader"))` skips that step and attaches a mock Authentication directly.

**Do not confuse "real HTTP Basic" with "production LDAP/JWT/OIDC."** The in-memory fixture proves Basic + password-encoder handling. If production uses LDAP bind, bearer JWT, or OAuth2/OIDC, write integration tests against providers/decoders matching that technology.

## 7. A MockMvc Test Class Using the Exact Configured Filter Chains

To show how the pieces fit together, create a Spring Boot test context holding only the controller, both security chains, user fixtures, and a mocked `OrderService`.

```java
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.Import;

@SpringBootConfiguration
@EnableAutoConfiguration
@Import({TriageSecurityChains.class, TriageController.class})
class TriageTestApplication {
}
```

And the JUnit 5 class:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(classes = TriageTestApplication.class)
@AutoConfigureMockMvc
@Import(TriageTestAccounts.class)
class FilterChainAndIdentityTest {

    @Autowired MockMvc mvc;

    @MockitoBean OrderService orders;

    @Test
    void apiAnonymousReceivesBasic401() throws Exception {
        mvc.perform(get("/api/whoami"))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(orders);
    }

    @Test
    void uiAnonymousReceivesLoginRedirect() throws Exception {
        mvc.perform(get("/ui/dashboard"))
            .andExpect(status().is3xxRedirection());

        verifyNoInteractions(orders);
    }

    @Test
    void correctBasicCredentialsReachControllerAsReader() throws Exception {
        mvc.perform(get("/api/whoami")
                .with(httpBasic("reader", "reader-test-password")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("reader"))
            .andExpect(jsonPath("$.authenticationType")
                .value("UsernamePasswordAuthenticationToken"))
            .andExpect(jsonPath("$.authorities[0]")
                .value("SCOPE_orders.read"));

        verifyNoInteractions(orders);
    }

    @Test
    void badPasswordIsRejectedBeforeController() throws Exception {
        mvc.perform(get("/api/whoami")
                .with(httpBasic("reader", "wrong-password")))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(orders);
    }

    @Test
    void unknownUserIsRejectedByProvider() throws Exception {
        mvc.perform(get("/api/whoami")
                .with(httpBasic("unknown", "some-password")))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(orders);
    }
}
```

Both the nonexistent-user and wrong-password cases travel through real HTTP Basic, catching user-lookup/password-provider bugs rather than merely validating a mocked Authentication. Neither test requires stubbing `OrderService` because requests must be blocked before reaching the controller.

With Spring Framework **6.2+** (Spring Boot **3.4+**), `@MockitoBean` injects mocks into the test context. On older versions, use the annotation matching that version. Do not assume snippets were executed and passed merely because they appear in this guide; this lesson focuses on diagnostic techniques, so run your real project build/tests in your own test cycle.

**Why compare 401 and 302?** That pair catches requests hitting an unintended entry point. Still, it is **behavioral evidence**, not a replacement for inspecting matchers/chains, because an app could customize entry points to return identical statuses across both chains.

## 8. Distinguishing a Mock Principal from Credential-Checked Authentication

Against the same `/api/whoami` controller, send a **mock user** request to observe the difference in test coverage:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;

@Test
void mockUserSkipsActualPasswordCheck() throws Exception {
    mvc.perform(get("/api/whoami")
            .with(user("ghost")
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.name").value("ghost"));
}
```

Here `ghost` **does not exist** in `InMemoryUserDetailsManager`, yet the request succeeds because the test helper injected the Authentication. The 200 result proves **URL authorization after mock Authentication** works; it does **not** prove the authentication provider accepts `ghost` or any password.

An important counter-test:

```java
mvc.perform(get("/api/whoami")
        .with(httpBasic("ghost", "guess")))
    .andExpect(status().isUnauthorized());
```

Placing `@WithMockUser` at the class level can distort "unauthenticated request" expectations. When diagnosing, prefer configuring principals **per request or per test method**, and keep truly anonymous cases separate.

### What If the Principal Is Jwt or OAuth2User?

| Mechanism or helper | Typical Authentication class | Typical principal |
| --- | --- | --- |
| `user(...)` or `@WithMockUser` | `UsernamePasswordAuthenticationToken` | `UserDetails` |
| HTTP Basic + Dao provider | `UsernamePasswordAuthenticationToken` | `UserDetails` |
| `jwt()` (Servlet), `mockJwt()` (Reactive) | `JwtAuthenticationToken` | `Jwt` |
| `oauth2Login()` / `mockOAuth2Login()` | `OAuth2AuthenticationToken` | `OAuth2User` |
| `oidcLogin()` / `mockOidcLogin()` | `OAuth2AuthenticationToken` | `OidcUser` |

A controller expecting `@AuthenticationPrincipal Jwt` cannot read a `UserDetails` principal. Likewise, a controller expecting `OAuth2User` does not automatically accept a `Jwt` just because both represent "authenticated users."

**Note:** with `@AuthenticationPrincipal`, an incompatible type defaults to `null` or throws `ClassCastException` when `errorOnInvalidType = true`. If the controller dereferences `null`, the test can fail with 500 even though the root cause is mocking the wrong principal type.

## 9. Third Axis: Which Layer Actually Returned 403?

A `403 Forbidden` has at least four branches to distinguish:

| Decision point | Condition | Reached controller? | Did data-writing service run? |
| --- | --- | --- | --- |
| `CsrfFilter` | Missing/invalid CSRF token on unsafe request | **No** | No |
| `AuthorizationFilter` | Authentication lacks URL authority | **No** | No |
| Method security | `@PreAuthorize` denies at proxy | **May have reached controller** | Protected method body does not run |
| Controller/business logic | Returns 403 per custom policy | **Yes** | May have run; must verify |

A test asserting only `403` cannot tell you which branch executed. In Spring Security, configured filter/exception-translation ordering can cause CSRF to reject before HTTP authorization rules evaluate permissions. Therefore, design tests with **inputs isolating each condition**.

### Separating Authority 403 from CSRF 403

The setup above uses default CSRF; add these tests to `FilterChainAndIdentityTest`:

```java
@Test
void readerWithCsrfIsDeniedByAuthorization() throws Exception {
    mvc.perform(post("/api/orders")
            .with(httpBasic("reader", "reader-test-password"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"PEN-1\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(orders);
}

@Test
void writerWithoutCsrfIsDeniedBeforeBusiness() throws Exception {
    mvc.perform(post("/api/orders")
            .with(httpBasic("writer", "writer-test-password"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"PEN-1\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(orders);
}

@Test
void writerWithCsrfPassesSecurityAndCallsBusiness() throws Exception {
    when(orders.create("PEN-1", "writer"))
        .thenReturn(new OrderView("order-1", "writer"));

    mvc.perform(post("/api/orders")
            .with(httpBasic("writer", "writer-test-password"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"PEN-1\"}"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.owner").value("writer"));

    verify(orders, times(1)).create("PEN-1", "writer");
    verifyNoMoreInteractions(orders);
}
```

Because the sample controller returns `OrderView` directly, a successful POST defaults to **200**, not 201. If the API contract requires **201 Created**, the controller must return `ResponseEntity.status(HttpStatus.CREATED)` and tests must match that contract. Never alter expected statuses arbitrarily without aligning the controller.

Conclusions from these three tests:

- **Reader + valid CSRF → 403**: rules out missing CSRF, leaving insufficient authority in the sample config.
- **Writer with scope + no CSRF → 403**: exercises the missing-CSRF branch; cannot be attributed to missing authority.
- **Writer with scope + valid CSRF → 200**: request reaches the controller and collaborator.

To confirm the 403 came from `AuthorizationFilter` rather than a custom filter, inspect TRACE logs or test-only markers on the security chain and verify no earlier filter intercepted the request.

## 10. 400/409 Errors Also Help Pinpoint How Far a Request Traveled

Two key scenarios separate **security denial** from **MVC/business failure**:

1. **400 Bad Request**: malformed JSON after clearing security filters; controller/service body may not have run.
2. **409 Conflict**: the real service was invoked and threw a business exception, which `@RestControllerAdvice` translated into a response.

Define the business exception:

```java
final class OrderConflictException extends RuntimeException {
    OrderConflictException(String message) {
        super(message);
    }
}
```

And the advice:

```java
import java.util.Map;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
class OrderConflictAdvice {

    @ExceptionHandler(OrderConflictException.class)
    ResponseEntity<Map<String, String>> handle(OrderConflictException error) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(Map.of("code", "ORDER_CONFLICT"));
    }
}
```

To run this test in the mini-app above, add `OrderConflictAdvice.class` to `@Import` on `TriageTestApplication`.

```java
@Test
void malformedJsonGets400BeforeOrderService() throws Exception {
    mvc.perform(post("/api/orders")
            .with(httpBasic("writer", "writer-test-password"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{broken"))
        .andExpect(status().isBadRequest());

    verifyNoInteractions(orders);
}

@Test
void businessExceptionGets409AfterServiceCall() throws Exception {
    when(orders.create("PEN-1", "writer"))
        .thenThrow(new OrderConflictException("Already exists"));

    mvc.perform(post("/api/orders")
            .with(httpBasic("writer", "writer-test-password"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"PEN-1\"}"))
        .andExpect(status().isConflict())
        .andExpect(jsonPath("$.code").value("ORDER_CONFLICT"));

    verify(orders, times(1)).create("PEN-1", "writer");
}
```

**Reading the results accurately:** 400 with zero service interactions is a binding/mapping failure before the controller method; 409 with one service interaction is a failure **after entering business logic**. Neither proves authentication/authorization on its own without dedicated 401/403 tests.

Never write a catch-all `@ExceptionHandler(Exception.class)` that silently converts security exceptions into HTTP 200/500. That obscures the origin of access denials.

## 11. Checking Method Security: The Controller May Already Have Been Called

A common pitfall arises when an error comes from a service annotated with `@PreAuthorize`:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class ProtectedOrderWriter {
    private final OrderRepository repository;

    ProtectedOrderWriter(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders.write')")
    public OrderView create(String sku, String actor) {
        return repository.insert(sku, actor);
    }
}

interface OrderRepository {
    OrderView insert(String sku, String owner);
}
```

For the annotation to take effect, enable `@EnableMethodSecurity`, call through a **Spring-managed proxy**, and avoid proxy-bypassing self-invocation. If the HTTP route requires only `authenticated()` while method security checks the write scope, the request **enters the controller and calls the service proxy**, then is rejected before `repository.insert` executes.

Therefore:

- `verifyNoInteractions(controllerMock)` or `verifyNoInteractions(serviceProxy)` is not always the right assertion.
- What must be proven is that the **protected method body / side effect did not run**: e.g., `verifyNoInteractions(repository)`.
- HTTP `403` from method security normally flows through Spring Security exception translation if exceptions propagate back to the filter chain cleanly; a broad `@ControllerAdvice` can alter that outcome.
- If code calls `new ProtectedOrderWriter(...)` or invokes the protected method from another method on the same bean bypassing the proxy, `@PreAuthorize` may **never execute**.

A useful diagnostic check: drop the HTTP write rule in a **controlled test configuration**, keep `@PreAuthorize`, and verify under-privileged callers still never touch the repository. Then restore the HTTP rule so both protection layers remain tested.

In WebFlux, services return `Mono`/`Flux` and method security denies upon publisher subscription; use `StepVerifier` to assert Reactive errors rather than expecting an HTTP status at the service layer.

## 12. 401 and 403 Are Not Simply "Not Logged In" and "Logged In"

Typically:

- **401 Unauthorized**: the request lacks a valid Authentication or credentials were rejected, and the matching entry point picks HTTP 401.
- **403 Forbidden**: the request has a valid Authentication yet lacks permission, or was rejected by another filter like CSRF.

However, critical distinctions include:

1. **HTTP Basic APIs** normally return 401 with `WWW-Authenticate: Basic ...` when authentication is required.
2. **Form-login UIs** normally return a 302 redirect to `/login` when anonymous.
3. **Bearer Resource Servers** normally return 401 with a Bearer challenge for missing/invalid tokens; valid tokens lacking scopes typically yield 403.
4. **CSRF** can return 403 even when the user is unauthenticated; that is not evidence about authorities.
5. **`AnonymousAuthenticationToken`** can have `isAuthenticated() == true` yet does not count as fully logged in.
6. **Custom exception handlers/entry points** can choose other HTTP codes; compare against the app's real contract instead of forcing every endpoint to 401/403.

At a pure service layer without HTTP, exceptions thrown are e.g. `AccessDeniedException` or `AuthenticationException`. HTTP status codes appear only when flowing through the web stack.

## 13. When Real JWT Fails While mockJwt Passes

There are two distinct test paths:

```text
Path A — Mock:
MockMvc.with(jwt()) / WebTestClient.mutateWith(mockJwt())
    -> Pre-built Authentication
    -> AuthorizationFilter / method security / controller

Path B — Real token:
Authorization: Bearer <signed-test-token>
    -> BearerTokenAuthenticationFilter / AuthenticationWebFilter
    -> JwtDecoder / ReactiveJwtDecoder + validators
    -> JwtAuthenticationToken + authorities converter
    -> authorization / controller
```

If **A passes while B returns 401**, narrow down the **decoder/validator** layer rather than loosening authorization rules:

- Do the signature/JWK/key ID (`kid`) match the trusted key?
- Is `alg` allowed by the decoder?
- Is the token expired or `nbf` not yet reached?
- Do `iss` and `aud` satisfy configured policy validators?
- Was the Bearer header formatted properly?
- Was the Resource Server chain selected?

If **B authenticates successfully yet returns 403**, inspect the claims → `GrantedAuthority` converter and `hasAuthority("SCOPE_...")` rules. Never assume having claim `scope=orders.read` guarantees `Authentication` contains `SCOPE_orders.read`: custom converters can map differently.

Illustrative mock comparison:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;

mvc.perform(get("/api/orders/o-1")
        .with(jwt().jwt(token -> token.subject("alice")
                .claim("scope", "orders.read"))
            .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());
```

**Limitation:** this snippet runs only when the test module includes Spring Security OAuth2 JWT test support and the mocked `OrderService` returns matching data; it **skips signature/decoder checks**. For real verification, send a test-key-signed bearer token in the header through a real decoder in the Resource Server chain.

## 14. OAuth2/OIDC: Identifying Principal, Registration, and Decision Layer

With OAuth2 Login, `Authentication` is typically `OAuth2AuthenticationToken` holding an `OAuth2User`. With OIDC Login, the principal is typically `OidcUser` (extending `OAuth2User`). With a JWT Resource Server, `Authentication` is typically `JwtAuthenticationToken` with a `Jwt` principal. These are three distinct models:

| Case | Symptom | What to inspect |
| --- | --- | --- |
| `@AuthenticationPrincipal OAuth2User` is null | Test used `@WithMockUser` or `mockJwt()` | Authentication/principal type |
| `OAuth2User.getName()` wrong | `nameAttributeKey` differs from expectation | `DefaultOAuth2User` attributes and provider mapping |
| Missing OIDC claims | Used `mockOAuth2Login()` instead of `mockOidcLogin()` | `OidcUser`, ID Token fixture |
| Wrong login provider | Wrong `ClientRegistration` or registrationId | `OAuth2AuthenticationToken.getAuthorizedClientRegistrationId()` |
| Infinite 302 login redirect loop | Wrong callback URL, lost session/state | Login chain, redirect URI, cookies/sessions |
| Login works yet downstream API gets 401 | Missing valid authorized client/access token | `OAuth2AuthorizedClientService`/repository and tokens |
| Bob's token wrongly used for Alice | Cache/repository key lacks principal/session | Registration + principal keying, session ownership |

`oauth2Login()`/`oidcLogin()` in MockMvc and `mockOAuth2Login()`/`mockOidcLogin()` in WebTestClient provide **mocked post-login state**. They do not execute Authorization Code flows, token exchanges, ID Token/JWKS validation, or production authorized-client storage.

Therefore, when mock login passes while real login fails, check:

1. Which chain handles `/oauth2/authorization/{registrationId}` and callback `/login/oauth2/code/{registrationId}`?
2. Do client registration, redirect URI, and state/nonce/PKCE match the login session?
3. Are the token endpoint/issuer/JWKS accurate and reachable?
4. After login, are sessions and authorized clients saved/restored properly?
5. How are authorities assigned per principal/provider? Are users A and B conflated?

## 15. Custom Filters: Do Not Turn Service Errors into Authentication Failures

A custom authentication filter can run **before** `ExceptionTranslationFilter`. If the filter throws `AuthenticationException` before `chain.doFilter(...)`, do not assume a downstream translation filter catches it automatically.

Proper pattern when a filter handles invalid credentials itself:

```java
if (credentialInvalid) {
    SecurityContextHolder.clearContext();
    authenticationEntryPoint.commence(request, response,
        new BadCredentialsException("Invalid credential"));
    return; // Stop the request from continuing.
}

chain.doFilter(request, response);
```

Do not write:

```java
try {
    chain.doFilter(request, response);
} catch (Exception error) {
    response.setStatus(401); // Masks controller/database/service errors too.
}
```

The **third diagnostic axis** here is: was the failure decided **before `chain.doFilter`** due to credentials, or did it arise **after `chain.doFilter`** once business logic ran? Without separating these branches, tests draw false conclusions about security.

When testing custom filters, also check whether `FilterChain.doFilter` was invoked and whether services had interactions. A 401 paired with `verifyNoInteractions(service)` is far stronger than checking status alone.

## 16. WebFlux: Same Three Questions, Different Tools and Context

WebFlux does not use `HttpSecurity` and `OncePerRequestFilter` as its core security model. Equivalents are:

| Servlet | Reactive WebFlux | Meaning |
| --- | --- | --- |
| `SecurityFilterChain` | `SecurityWebFilterChain` | Request protection chain |
| `FilterChainProxy` | `WebFilterChainProxy` | Selects chain by matcher/order |
| `HttpSecurity` | `ServerHttpSecurity` | Declares filters/rules |
| `MockMvc` | `WebTestClient` | Sends test requests |
| `SecurityContextHolder` | `ReactiveSecurityContextHolder` | Pipeline security context |
| `jwt()` | `mockJwt()` | Mock JWT principal |
| `user()` | `mockUser()` | Mock user principal |
| `oauth2Login()` | `mockOAuth2Login()` | Mock OAuth2 Login |

The three questions remain unchanged:

1. Which `SecurityWebFilterChain.matches(exchange)` was selected? Did another web filter return early ahead of the security chain?
2. What `Authentication` sits in the **current subscription's** Reactor Context? Was it misplaced via `contextWrite` or lost through an out-of-pipeline `subscribe()`?
3. Did 401/403 come from an authentication WebFilter, CSRF, exchange authorization, or Reactive method security? Did the service cause side effects before failing?

### WebTestClient Using the Right Security Configurer

```java
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

WebTestClient baseClient = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();

WebTestClient alice = baseClient.mutateWith(
    mockUser("alice").authorities(
        new SimpleGrantedAuthority("SCOPE_orders.read")));

WebTestClient bob = baseClient.mutateWith(
    mockUser("bob").roles("VIEWER"));

// For GET /api/orders/{id} requiring SCOPE_orders.read:
alice.get().uri("/api/orders/o-1")
    .exchange()
    .expectStatus().isOk();

bob.get().uri("/api/orders/o-1")
    .exchange()
    .expectStatus().isForbidden();
```

This is an **illustrative example requiring a Reactive test application context** with a matching controller, `SecurityWebFilterChain`, and service data. You cannot run it directly against section 5's Servlet controller alone.

**Specifically:** `baseClient.mutateWith(mockUser(...))` returns a new client instance. If you discard the returned object, requests using `baseClient` remain anonymous. Never assign an ADMIN-privileged client back onto a shared `baseClient` field used by other tests.

### Checking Actual Identity Inside Reactor Context

```java
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Mono<String> currentPrincipalName() {
    return ReactiveSecurityContextHolder.getContext()
        .map(ctx -> ctx.getAuthentication().getName());
}

StepVerifier.create(currentPrincipalName()
        .contextWrite(ReactiveSecurityContextHolder.withAuthentication(
            UsernamePasswordAuthenticationToken.authenticated(
                "alice", null,
                List.of(new SimpleGrantedAuthority("ROLE_USER"))))))
    .expectNext("alice")
    .verifyComplete();
```

This proves the **subscription under test** holds Alice's context; it does not prove HTTP filters or a real JWT decoder authenticated Alice. To test real HTTP credentials on WebFlux, send HTTP Basic/Bearer credentials through `WebTestClient` bound to the right chain/provider; with `bindToServer()`, mock configurers cannot inject a Java `Authentication` object directly into a remote server's context.

## 17. Logs, Instrumentation, and Safe Diagnostic Data

When debugging, capture a dataset **sufficient to reproduce** without leaking secrets:

```text
Test case: reader_POST_without_scope
HTTP: POST /api/orders
Content-Type: application/json
Credential type: Basic (test fixture; do not log password)
CSRF: present / valid
Expected: 403, service calls = 0
Actual: 403, service calls = 0
Chosen chain: /api/**, HTTP Basic
Auth type: UsernamePasswordAuthenticationToken
Principal name: reader
Authorities: [SCOPE_orders.read]
Decision: AuthorizationFilter requires SCOPE_orders.write
```

Similarly with JWTs, record only non-sensitive metadata such as **token type, test key ID, fixture issuer, fixture audience, and scopes**; never output raw bearer tokens. For OIDC, never log ID Tokens or refresh tokens.

When troubleshooting multiple chains becomes difficult, you can add a **test-only marker filter** ahead of a milestone filter to prove a chain processed the request. Ensure the marker:

- Exists only in test/debug config; never exposes security chain structure in production.
- Does not alter `Authentication`/authorities or modify statuses.
- Is placed **before error-returning filters** if you want to mark authentication failures too; a marker after the Basic filter will not run if Basic already returned 401.
- Is not double-registered as both a servlet container filter and a security filter.

In most cases, `FilterChainProxy` logs, an API/UI control pair, and real credential tests suffice without extra instrumentation.

## 18. Triage Table: From Symptom to the Three Root Axes

| Symptom | Selected chain? | Actual identity? | Decision point to inspect |
| --- | --- | --- | --- |
| API unexpectedly returns 302 | Likely hit form-login chain | Anonymous | Entry point |
| API returns 200 without logging in | Wrong chain/catch-all or `permitAll` | Really anonymous? | URL authorization |
| Valid Basic password yet 401 | Is `BasicAuthenticationFilter` present? | Does provider accept credentials? | `AuthenticationManager`/`UserDetailsService` |
| Wrong Basic password still 200 | Accidental mock user? | Pre-injected Authentication | Bypassed credential check |
| `@WithMockUser` green, real Basic 401 | Chain likely fine | Mock vs. real provider differ | Password/encoder/lookup |
| Mock JWT green, real bearer 401 | Resource server chain present? | Decoder/validator failure | Signature, `iss`/`aud`/`exp` |
| Real JWT authenticates yet 403 | Right chain? | Right authorities converter? | `hasAuthority` rule |
| OAuth2 login 302 loop | Which login/callback chain? | Session/authorized client intact? | Login entry point/callback |
| `@AuthenticationPrincipal` null | Was controller called? | Wrong principal type? | Argument resolver/type |
| Editor POST returns 403 | Right chain? | Sufficient authority? | CSRF vs. authorization |
| Controller runs yet service denies | URL rule likely permits | Valid Authentication? | Method security proxy |
| Status 403 yet DB mutated | Did chain block before controller? | Owner check present? | Controller/service side effect |
| Malformed JSON returns 400 | Passed security? | Valid credentials? | MVC binding |
| Business exception returns 401 | Custom filter catches too broadly? | Credentials still valid? | Exception handler/filter error mapping |
| Passes alone, fails in suite | Chain/context reused? | Residual `SecurityContext`/session? | Isolation, mocks, cache |
| Reactive users mixed up | Right `WebFilterChainProxy`? | Right subscription Reactor Context? | `contextWrite`/cache/shared publisher |
| Matcher stops matching after migration | `@Order`/`securityMatcher`/path | Is any user checked? | Fallback/default deny |
| `@PreAuthorize` has no effect | HTTP chain likely fine | Principal with/without permission | Spring proxy/self-invocation |

This table is an **investigation starting point**, not a conclusion formula. Every branch requires a test with controlled inputs and verifiable observations.

## 19. Step-by-Step Project Triage Workflow

A practical runbook when a CI test fails:

### Step 1 — Freeze the Request and Contract

Record test name, HTTP method, path, non-sensitive headers, body fixture, cookie/session metadata only, auth scheme, CSRF presence/absence, and expected response. Re-run the test **in isolation** and across the full suite to detect shared state.

### Step 2 — Prove Which Chain Was Selected

Inspect `@Order`, `securityMatcher`, `requestMatchers`, and fallbacks. Enable `FilterChainProxy` TRACE in tests if needed. If no chain matches, fix protection configuration before proceeding.

### Step 3 — Prove the Actual Identity

For Basic/form, run both right and wrong passwords through the provider. For JWT, separate `jwt()` mocks from real bearer tokens. For OAuth2/OIDC, separate mock logins from real flows. For Reactive, inspect Reactor Context at subscription time.

### Step 4 — Isolate the Decision Point

Use control pairs:

- Same user, **add/remove CSRF** → isolates CSRF.
- Same request, **add/remove authority** → isolates URL/method authorization.
- Same credential, **flip valid/invalid password** → isolates authentication.
- Same scope, **flip Alice/Bob object ownership** → isolates business/data authorization.
- Same route, **valid/malformed JSON** → isolates MVC binding.
- Same service, **success/business exception** → isolates post-controller errors.

### Step 5 — Verify Side Effects and Lock Down Regressions

For requests blocked before the controller, `verifyNoInteractions(service)`. For method security, verify repositories/downstream collaborators inside the method body. For integration tests, inspect DB/queues to prove zero unauthorized writes. Keep both positive and negative tests in CI.

**Stop at the right layer once you have proof** instead of endlessly tweaking security matchers, CSRF config, providers, or error handlers "until 200 appears."

## 20. Mutation Check: Proving Your Triage Suite Catches the Right Bugs

A strong suite must **turn red when the mechanism under test is broken**. On a scratch branch—always reverting after each check:

1. **Change `securityMatcher("/api/**")` to `"/api/v2/**"`**: API/401 and positive authorization cases must catch that requests no longer enter the right chain.
2. **Move the fallback chain to `@Order(0)`**: the API 401 vs. UI 302 pair must catch the changed entry point or wrong policy.
3. **Remove the `SCOPE_orders.write` rule**: reader + CSRF must not silently gain write access. If the 403 test stays green, check whether missing CSRF is masking it.
4. **Omit `csrf()` in the insufficient-authority test**: clarify that CSRF 403 does not prove authorization; restore the control.
5. **Replace `httpBasic(...)` with `user(...)`**: wrong-password tests lose real credential coverage. That is a test-scope regression, not a valid fix.
6. **Break all JWTs with a wrong-key decoder**: `mockJwt` tests may stay green, yet real-bearer tests must turn red.
7. **Remove `@EnableMethodSecurity`**: negative method tests must catch `@PreAuthorize` no longer guarding the method body.
8. **Have the controller call the service before returning 403**: `verifyNoInteractions(service)` or DB side-effect assertions must catch it.
9. **Reuse Alice's client for Bob in WebFlux**: identity assertions must catch the principal leak.
10. **Catch every exception in a filter and return 401**: the business 409 test must fail, revealing the miswired error layer.

Never use mutation tests as an excuse to ship intentionally broken code to production. The goal is verifying **assertion sensitivity**, not adding risk.

## 21. Capstone Lab Exercise

Build a small application containing:

- `GET /api/invoices/{id}` requiring `SCOPE_invoices.read`.
- `POST /api/invoices` requiring `SCOPE_invoices.write`.
- `GET /ui/profile` for users logged in via form login.
- An `InvoiceService` with `@PreAuthorize` protecting invoice status transitions.
- An equivalent endpoint in WebFlux if your module includes Reactive support.

Complete the following cases:

1. Define **two ordered `SecurityFilterChain`s**: an HTTP Basic or Resource Server API chain, and a form-login UI chain. Add a deny fallback.
2. For anonymous callers, assert API returns 401 and UI redirects per contract; explain which chain was chosen.
3. Create Reader/Writer users in a test-only `UserDetailsService`, and send HTTP Basic with valid/invalid passwords. Compare with `user(...)` to prove mocks skip password checks.
4. Return `name`, `authenticationType`, `principalType`, and authorities on a test-only endpoint without leaking secrets. Assert exact principal type and authorities.
5. Reader with valid CSRF token sends POST: 403 due to missing scope; service not called.
6. Writer with scope yet missing CSRF: 403 due to CSRF; service not called.
7. Writer with scope and CSRF: succeeds, service called once, owner taken from `Authentication` rather than client request body.
8. Malformed JSON with authorized/CSRF Writer: 400, service not called.
9. Service throws domain exception: returns 409 via `@RestControllerAdvice`, service called once.
10. With `@PreAuthorize`, verify insufficient permissions never invoke the repository, even though the controller may invoke the service proxy.
11. If using JWT/OIDC, write one **real-credential** test through a test decoder/provider and one mock-principal test; state the scope difference between the two.
12. On WebFlux, use `WebTestClient` with `springSecurity()`, create separate Alice/Bob clients, and use `StepVerifier + ReactiveSecurityContextHolder` to verify each subscription's identity.
13. Enable TRACE logging in a test profile, reproduce one 401 and one 403; record request, chosen chain, identity, decision layer, and side effects without storing tokens/passwords.
14. Intentionally alter chain order or drop a scope rule on a test branch; verify the suite catches it and then revert.

**Completion criteria:** whenever a request unexpectedly returns 401/403/400/409, learners can pinpoint **which chain was selected**, **which `Authentication` was actually present**, and **which layer made the decision**; keep at least one allowed case and one denied case, verify the exact failure source, and prove zero unauthorized side effects.

### References

- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`, multiple `SecurityFilterChain`s, and `ExceptionTranslationFilter`.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `securityMatcher`, `requestMatchers`, and HTTP authorization.
- [Spring Security — Servlet MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): security filters, `@WithMockUser`, `user()`, `httpBasic()`, `csrf()`, and `jwt()`.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, proxies, and `@PreAuthorize`.
- [Spring Security — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html): `WebTestClient`, `springSecurity()`, `mockUser()`, and `mockJwt()`.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): Reactor Context and reactive authorization.
- [Spring Security — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): decoders, JWT validators, and authorities converters.
- [Spring Framework — Exception Handling](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-exceptionhandler.html): MVC exception resolution and `@RestControllerAdvice`.
