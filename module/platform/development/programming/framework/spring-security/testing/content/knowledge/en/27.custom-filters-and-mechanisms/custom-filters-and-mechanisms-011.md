# Testing security chain ordering with @Order and matchers

A Spring Security application may require multiple **security filter chains**: `/api/admin/**` requires administrative roles, the rest of `/api/**` requires API roles, and `/health/**` serves health checks without login. When multiple `SecurityFilterChain` beans exist, `@Order` ordering and `securityMatcher(...)` conditions decide **which chain is selected** for each HTTP request. Misordering can let a broad chain "swallow" requests meant for a specific chain, causing wrong permissions, improper denials, or bypassed authentication mechanisms.

This lesson belongs to the **Custom Filters and Mechanisms** chapter of the `SPRING_SECURITY_TESTING` module. You verify authentication, authorization, and HTTP protection using `spring-security-test`, primarily via `MockMvc` on Servlet; it also contrasts `WebTestClient` and `SecurityWebFilterChain` on Reactive. The focus is **testing chain selection**, not merely observing endpoints returning 200/403: tests must catch flipped `@Order`, overly broad matchers, missing fallback chains, and custom filters placed in the wrong chain.

## 1. Chain selection rule: first matching chain wins

In Servlet applications, `DelegatingFilterProxy` routes requests to the `springSecurityFilterChain` bean, usually a `FilterChainProxy` managing a list of `SecurityFilterChain` beans. The proxy evaluates chains in registered order. **The first chain whose `RequestMatcher` matches the request is selected**; Spring Security does not merge filters from other chains and does not try subsequent chains if the selected chain denies access.

```mermaid
flowchart TD
    A["GET /api/admin/summary"] --> B["FilterChainProxy iterates in order"]
    B --> C{"@Order(1): /api/admin/** matches?"}
    C -- Yes --> D["Select ADMIN chain"]
    D --> E{"ROLE_ADMIN?"}
    E -- Yes --> F["Allow controller call"]
    E -- No --> G["403 or entry point if unauthenticated"]
    C -- No --> H{"@Order(2): /api/** matches?"}
    H -- Yes --> I["Select API chain"]
    H -- No --> J["@Order(3): fallback chain"]
    I --> K["Apply API policy"]
    J --> L["Apply fallback policy"]
```

If `@Order(1)` matches yet the user lacks the role, the outcome is a denial in the **ADMIN chain**, not falling through to `@Order(2)` to try API permissions. That is behavior regression tests must protect.

### Three components with distinct roles

| Component | Question it answers | Example |
|---|---|---|
| `@Order(1)` on `SecurityFilterChain` bean | **Which chain is evaluated first?** | ADMIN comes before API. |
| `http.securityMatcher("/api/admin/**")` | **Does this entire chain apply to the request?** | Only requests in the admin area. |
| `authorizeHttpRequests().requestMatchers(...)` | **Inside the selected chain, which rule applies?** | Reports require a dedicated role. |
| `anyRequest()` inside authorization | What is the catch-all rule **within the current chain**? | Remaining URLs allowed or denied. |
| No `securityMatcher(...)` configured | Which URLs does the default chain match? | Usually all requests; can shadow later chains. |

In typical configurations, `@Order(1)` is evaluated before `@Order(2)`. `@Order` cannot rescue a specialized chain if a catch-all chain ahead of it already matched first.

## 2. A path set to observe ordering

Consider these areas:

| HTTP request | Expected chain | Policy |
|---|---|---|
| `GET /api/admin/summary` | ADMIN, `@Order(1)` | `ROLE_ADMIN`. |
| `GET /api/orders` | API, `@Order(2)` | `ROLE_API`. |
| `GET /api/adminish` | API, `@Order(2)` | Not under `/api/admin/**`. |
| `GET /health/ping` | FALLBACK, `@Order(3)` | Anonymous allowed. |
| `GET /unknown` | FALLBACK, `@Order(3)` | May be HTTP 404 from MVC, not a security error. |

The two matchers `/api/admin/**` and `/api/**` **overlap**. Request `/api/admin/summary` matches both path-wise; ordering must ensure ADMIN is evaluated first. Boundary paths such as `/api/admin`, `/api/admin/`, or paths with a context path / servlet path must be tested using real matchers for your Spring version rather than guessed via string prefixes.

Use `GET` for ordering checks to avoid HTTP 403 from missing CSRF tokens on write methods. If adding `POST`, control CSRF independently from authorization.

## 3. Three Servlet SecurityFilterChains with @Order

The example uses Java 17+, Spring Boot 3.x / Spring Security 6.x with `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-test`, and `spring-security-test`.

To observe **which chain is selected** in tests, create a filter setting an `X-Test-Selected-Chain` header. This is strictly a **test/example mechanism**; never emit headers revealing internal security structure in production.

```java
import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.filter.OncePerRequestFilter;

final class TestChainMarkerFilter extends OncePerRequestFilter {
    private final String chainName;

    TestChainMarkerFilter(String chainName) {
        this.chainName = chainName;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain
    ) throws ServletException, IOException {
        response.setHeader("X-Test-Selected-Chain", chainName);
        filterChain.doFilter(request, response);
    }
}
```

Instantiate this filter **directly inside the security chain**, never annotating it `@Component`/`@Bean` where the Servlet container registers it globally. If a filter sits both inside a Spring Security chain and as a container filter, it may execute twice or on URLs outside the chain under test.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.intercept.AuthorizationFilter;

@Configuration
@EnableWebSecurity
class OrderedSecurityChains {

    @Bean
    @Order(1)
    SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/api/admin/**")
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().hasRole("ADMIN"))
                .addFilterBefore(new TestChainMarkerFilter("ADMIN"),
                        AuthorizationFilter.class)
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/api/**")
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().hasRole("API"))
                .addFilterBefore(new TestChainMarkerFilter("API"),
                        AuthorizationFilter.class)
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().permitAll())
                .addFilterBefore(new TestChainMarkerFilter("FALLBACK"),
                        AuthorizationFilter.class)
                .build();
    }
}
```

This is a **learning configuration**: `permitAll()` fallback and diagnostic headers are chosen to make chain selection visible. In production, fallbacks typically enforce stricter rules such as `denyAll()`, `authenticated()`, or permitting only specific public endpoints.

Key points to read accurately:

- `@Order(1)` and `@Order(2)` govern the evaluation order of the two overlapping matchers; `@Order(3)` has no `securityMatcher`, so it acts as fallback.
- `hasRole("ADMIN")` requires authority `ROLE_ADMIN`; `hasRole("API")` requires `ROLE_API`. `hasAuthority(...)` compares the exact string directly.
- `httpBasic(...)` enables the Basic entry point for ADMIN/API; unauthenticated requests to protected zones typically receive 401.
- The marker sits before `AuthorizationFilter` so it observes both 200 and authorization 403 outcomes. If a filter earlier than the marker rejects (such as CSRF), the header may not appear.
- Each chain has its own filter list. Adding the marker to ADMIN does not make that marker run in API or FALLBACK.

### Pitfall when omitting securityMatcher

```java
@Bean
@Order(1)
SecurityFilterChain wrongAdminChain(HttpSecurity http) throws Exception {
    return http
            // WRONG: missing .securityMatcher("/api/admin/**")
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/admin/**").hasRole("ADMIN")
                    .anyRequest().permitAll())
            .build();
}
```

Here `requestMatchers(...)` only evaluates rules **inside the selected chain**; it does not narrow the chain's own scope. When the first chain omits `securityMatcher`, it typically matches every request, starving the later API chain. `anyRequest().permitAll()` can even let `/api/orders` pass without `ROLE_API`.

## 4. Controller and business service to verify requests passed security

Create endpoints backed by a service to confirm **business logic never runs on denial**, instead of checking HTTP status alone:

```java
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

interface RouteService {
    String adminSummary();
    String orders();
}

@Service
class DefaultRouteService implements RouteService {
    public String adminSummary() {
        return "admin-summary";
    }

    public String orders() {
        return "orders";
    }
}

@RestController
class RouteController {
    private final RouteService routes;

    RouteController(RouteService routes) {
        this.routes = routes;
    }

    @GetMapping("/api/admin/summary")
    String adminSummary() {
        return routes.adminSummary();
    }

    @GetMapping("/api/orders")
    String orders() {
        return routes.orders();
    }

    @GetMapping("/api/adminish")
    String adminish() {
        return "belongs-to-api";
    }

    @GetMapping("/health/ping")
    String health() {
        return "healthy";
    }
}
```

Because permissions are enforced at the **HTTP `SecurityFilterChain`**, tests can replace `RouteService` with a Mockito mock to verify whether the controller invoked it. If permissions live on `@PreAuthorize` on the service itself, keep the service as a **real Spring bean** so the method-security interceptor runs, and mock only downstream dependencies.

## 5. MockMvc: verifying both chain selection and authorization outcomes

In Spring Boot tests with real security chains, use `@SpringBootTest` + `@AutoConfigureMockMvc`. Spring Boot attaches Spring Security filters to MockMvc in standard test configurations. If constructing `MockMvcBuilders.webAppContextSetup(context)` manually, apply `SecurityMockMvcConfigurers.springSecurity()` and never register filters twice.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SecurityChainOrderTest {
    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    RouteService routes;

    @Test
    void adminRequest_usesAdminChain_andAllowsAdmin() throws Exception {
        when(routes.adminSummary()).thenReturn("admin-summary");

        mockMvc.perform(get("/api/admin/summary")
                        .with(user("alice").roles("ADMIN")))
                .andExpect(status().isOk())
                .andExpect(header().string(
                        "X-Test-Selected-Chain", "ADMIN"))
                .andExpect(content().string("admin-summary"));

        verify(routes).adminSummary();
    }

    @Test
    void adminRequest_doesNotFallThroughToApiChain()
            throws Exception {
        mockMvc.perform(get("/api/admin/summary")
                        .with(user("api-user").roles("API")))
                .andExpect(status().isForbidden())
                .andExpect(header().string(
                        "X-Test-Selected-Chain", "ADMIN"));

        verifyNoInteractions(routes);
    }

    @Test
    void apiRequest_usesApiChain() throws Exception {
        when(routes.orders()).thenReturn("orders");

        mockMvc.perform(get("/api/orders")
                        .with(user("api-user").roles("API")))
                .andExpect(status().isOk())
                .andExpect(header().string(
                        "X-Test-Selected-Chain", "API"))
                .andExpect(content().string("orders"));

        verify(routes).orders();
    }

    @Test
    void adminRoleAlone_doesNotGrantApiRole() throws Exception {
        mockMvc.perform(get("/api/orders")
                        .with(user("admin").roles("ADMIN")))
                .andExpect(status().isForbidden())
                .andExpect(header().string(
                        "X-Test-Selected-Chain", "API"));

        verifyNoInteractions(routes);
    }

    @Test
    void similarPrefix_doesNotMatchAdminChain() throws Exception {
        mockMvc.perform(get("/api/adminish")
                        .with(user("api-user").roles("API")))
                .andExpect(status().isOk())
                .andExpect(header().string(
                        "X-Test-Selected-Chain", "API"))
                .andExpect(content().string("belongs-to-api"));

        verifyNoInteractions(routes);
    }

    @Test
    void healthRequest_usesFallbackWithoutLogin() throws Exception {
        mockMvc.perform(get("/health/ping"))
                .andExpect(status().isOk())
                .andExpect(header().string(
                        "X-Test-Selected-Chain", "FALLBACK"))
                .andExpect(content().string("healthy"));

        verifyNoInteractions(routes);
    }

    @Test
    void anonymousAdminRequest_isNotAuthenticated() throws Exception {
        mockMvc.perform(get("/api/admin/summary"))
                .andExpect(status().isUnauthorized())
                .andExpect(header().string(
                        "X-Test-Selected-Chain", "ADMIN"));

        verifyNoInteractions(routes);
    }
}
```

`@MockitoBean` belongs to Spring Framework 6.2+ / Spring Boot 3.4+; on older versions, substitute the compatible mock-bean mechanism. The example expects `OrderedSecurityChains` and `RouteController` in the test application context. If the application already defines production security chains, test the real set of beans rather than importing extra overlapping chains just to make tests pass.

**Why are dual assertions stronger than status checks alone?**

- `ROLE_ADMIN` to `/api/admin/summary` receives **200 + ADMIN**, and the service is invoked.
- `ROLE_API` to the same URL receives **403 + ADMIN**: **still selects ADMIN**, without falling back to API merely because the user has an API role.
- `ROLE_API` to `/api/orders` receives **200 + API**: proves the API chain governs its zone.
- `ROLE_ADMIN` to `/api/orders` receives **403 + API**: the admin role does not imply the API role.
- `/api/adminish` belongs to the API chain, guarding against overly broad matchers like `/api/admin*` catching adjacent URLs.
- Anonymous `/health/ping` receives **200 + FALLBACK**, proving the fallback chain and public policy.

Merely asserting `status().isForbidden()` for an API user hitting an admin URL is not enough: a deny-everything configuration would also pass that test. You need **positive tests, negative tests, and evidence of which chain was selected**.

## 6. Testing flipped @Order: broad chain swallowing narrow chain

A seemingly tiny change:

```java
// WRONG: broad chain comes before narrow chain.
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    return http.securityMatcher("/api/**")
            .authorizeHttpRequests(auth ->
                    auth.anyRequest().hasRole("API"))
            .httpBasic(Customizer.withDefaults())
            .build();
}

@Bean
@Order(2)
SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
    return http.securityMatcher("/api/admin/**")
            .authorizeHttpRequests(auth ->
                    auth.anyRequest().hasRole("ADMIN"))
            .httpBasic(Customizer.withDefaults())
            .build();
}
```

When flipped like this:

1. `GET /api/admin/summary` matches `/api/**` first; the API chain is selected.
2. A user with only `ROLE_ADMIN` may receive 403 despite being authorized.
3. A user with only `ROLE_API` may receive 200 inside the admin area: a severe authorization vulnerability if services have no secondary check.
4. Later chains **are never tried** once the first chain matches.

The test suite in Section 5 catches both **denying a valid admin user** and **allowing an API user into the admin zone**. You can temporarily flip `@Order` in a scratch edit to confirm the regression tests fail, then restore proper configuration; never keep intentionally broken config in production.

### Do not infer the chain from role or status

If two chains both use `hasRole("ADMIN")`, a test checking only 200 cannot tell which chain was selected. To observe ordering, use a **test-only** marker, an instrumented filter, distinct entry points per chain, or inspect `FilterChainProxy`. The signal must actually be emitted by the **executed chain**, not merely the test name.

## 7. Inspecting FilterChainProxy and custom filter placement

The `springSecurityFilterChain` bean in standard Spring Security Servlet setups is `FilterChainProxy`. It exposes `getFilterChains()` to inspect registered chains. This aids troubleshooting when multiple `SecurityFilterChain` beans come from application code and libraries.

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.security.web.FilterChainProxy;
import org.springframework.security.web.SecurityFilterChain;

@Autowired
@Qualifier("springSecurityFilterChain")
FilterChainProxy securityProxy;

@Test
void securityProxyContainsExpectedChains() {
    java.util.List<SecurityFilterChain> chains =
            securityProxy.getFilterChains();

    assertThat(chains).hasSizeGreaterThanOrEqualTo(3);
    // Also verify relative order and actual matchers.
    // The HTTP tests in Section 5 provide complementary proof of chain selection.
}
```

This snippet assumes the bean has type `FilterChainProxy` as in standard Servlet Spring Security apps and `assertThat` is AssertJ. An app may have extra chains from additional configuration; do not hardcode an assertion like "exactly three chains" and treat that alone as proof of ordering. Compare **relative order and match conditions** of key chains.

When testing matchers directly, build a `MockHttpServletRequest` with method, path, servlet path/context path, and attributes matching the real environment. Never construct a stripped request lacking metadata and assume its behavior matches `DispatcherServlet`/`MockMvc`, especially with MVC matchers.

| What to prove | Strong evidence | Common pitfall |
|---|---|---|
| ADMIN evaluated before API | Request matching both, ADMIN marker, and expected HTTP outcome | Checking only 403 does not show which chain blocked. |
| Custom filter lives only in ADMIN | Observe dedicated filter/marker entering and leaving ADMIN zone | Registering the same filter as a global Servlet filter runs it on all URLs. |
| Filter sits at right position **inside the chain** | Check before/after relative to target filters plus HTTP tests | Chain `@Order` **does not** replace `addFilterBefore/After`. |
| Fallback handles non-API URLs | Anonymous requests through fallback and public endpoints | Missing fallback can leave requests outside any security chain. |
| Rejection happens before business logic | `verifyNoInteractions(service)` or unchanged data | Another filter may cause side effects before authorization; verify filter order. |

For example, with a filter reading `X-Tenant-ID`, test both a request in the tenant-requiring chain and a request outside that chain. If placed at the Servlet container level or wired into the wrong chain, it may enforce tenant rules on `/health/ping` or accidentally skip tenant checks on `/api/admin/**`.

## 8. URL/method rules inside a chain do not change chain selection

Example of an ADMIN chain with two policies:

```java
@Bean
@Order(1)
SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
    return http
            .securityMatcher("/api/admin/**")
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/admin/reports/**")
                        .hasRole("AUDITOR")
                    .anyRequest().hasRole("ADMIN"))
            .build();
}
```

There are **two separate steps**:

1. `securityMatcher("/api/admin/**")` decides whether the ADMIN chain participates at all.
2. Once the chain is selected, `requestMatchers("/api/admin/reports/**")` picks `ROLE_AUDITOR` within the chain; remaining admin requests use `ROLE_ADMIN`.

Authorization rules never transfer a request to another chain. `anyRequest().permitAll()` inside a chain also does not create a "try the next chain" fallback.

If matchers distinguish HTTP methods, test `GET` and `POST` separately. Method conditions in authorization rules do **not automatically** narrow the chain's security matcher, whereas `POST` typically encounters `CsrfFilter` as well. A `POST` test lacking CSRF can receive 403 **before** reaching `AuthorizationFilter`: add `.with(csrf())` to isolate authorization causes when testing permissions.

## 9. Testing real authentication instead of only mock users

`.with(user("alice").roles("ADMIN"))` from `spring-security-test` places a mocked `Authentication` into the `MockMvc` request's `SecurityContext`. This tests **chain selection and authorization after an identity exists**, yet **does not** prove HTTP Basic passwords are verified or a JWT has a valid signature.

To test `httpBasic()` in the selected chain:

1. Configure `UserDetailsService`/`AuthenticationProvider` with a **test-only** user and password.
2. Send `.with(httpBasic("alice", "test-password"))` instead of pre-setting `Authentication` via `user()`.
3. With valid credentials, assert HTTP 200 on the matching URL; with bad credentials, assert 401 and verify the service did not run.
4. If applicable, inspect the `WWW-Authenticate` header and chain-configured entry point.

Example request:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;

mockMvc.perform(get("/api/admin/summary")
                .with(httpBasic("alice", "test-password")))
        .andExpect(status().isOk())
        .andExpect(header().string(
                "X-Test-Selected-Chain", "ADMIN"));
```

This **can PASS only when the context has a real provider authenticating `alice` with that password**. Never copy it into a test missing a provider and treat 401 as an `@Order` error. For JWT/OAuth2, mock the decoder to test wiring and post-decode permissions, or send real signed bearer tokens with local JWKS when verifying signatures/claims. `.with(jwt())` mocks the authentication result and does not prove the production decoder works.

## 10. Without a fallback: URLs may sit outside all Spring Security chains

Suppose an app declares only `/api/admin/**` and `/api/**` chains with no default chain. When `GET /billing/export` matches neither chain, `FilterChainProxy` applies none of those chains' security filters to that URL. The request can continue to controllers or other filters; if an endpoint exists, **never assume it is protected by Spring Security**.

This differs from a fallback chain:

```java
@Bean
@Order(3)
SecurityFilterChain fallback(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(auth -> auth
                    .anyRequest().denyAll())
            .build();
}
```

A `denyAll()` fallback is still selected and rejects the request. The exact status may vary depending on entry points and current `Authentication`; tests should prove the controller does not execute rather than relying on a single hardcoded status without considering config.

A non-existent endpoint may return 404 and lull test authors into thinking the system is safe. When an endpoint is added later, the matcher gap is exposed. Therefore, include regression tests for important "out-of-scope" URLs or an explicit fallback policy.

## 11. Reactive: same principles using SecurityWebFilterChain

In WebFlux, ordering likewise picks the **first matching chain**, though filter and matcher types differ from Servlet:

| Servlet | Reactive WebFlux |
|---|---|
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpSecurity` | `ServerHttpSecurity` |
| `RequestMatcher` | `ServerWebExchangeMatcher` |
| `securityMatcher("/api/**")` | `securityMatcher(ServerWebExchangeMatchers.pathMatchers("/api/**"))` |
| `MockMvc` with `user()/csrf()` | `WebTestClient` with `mockUser()/csrf()` in Reactive |
| `FilterChainProxy` and Servlet filters | `WebFilterChainProxy` and Reactive WebFilters |

Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Configuration
@EnableWebFluxSecurity
class OrderedReactiveSecurityChains {

    @Bean
    @Order(1)
    SecurityWebFilterChain admin(ServerHttpSecurity http) {
        return http
                .securityMatcher(ServerWebExchangeMatchers
                        .pathMatchers("/api/admin/**"))
                .authorizeExchange(auth -> auth
                        .anyExchange().hasRole("ADMIN"))
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain api(ServerHttpSecurity http) {
        return http
                .securityMatcher(ServerWebExchangeMatchers
                        .pathMatchers("/api/**"))
                .authorizeExchange(auth -> auth
                        .anyExchange().hasRole("API"))
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    @Order(3)
    SecurityWebFilterChain fallback(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .anyExchange().permitAll())
                .build();
    }
}
```

In-process `WebTestClient` must be bound to the WebFlux `ApplicationContext` with Reactive `springSecurity()` applied:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

webTestClient = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();

webTestClient
        .mutateWith(mockUser("alice").roles("ADMIN"))
        .get()
        .uri("/api/admin/summary")
        .exchange()
        .expectStatus().isOk();

webTestClient
        .mutateWith(mockUser("bob").roles("API"))
        .get()
        .uri("/api/admin/summary")
        .exchange()
        .expectStatus().isForbidden();
```

The example assumes a **WebFlux** controller for `/api/admin/summary` and a Spring context containing `OrderedReactiveSecurityChains`. Never use Servlet's `TestChainMarkerFilter` in WebFlux; if you need a Reactive marker, add a test-only `WebFilter` to each `SecurityWebFilterChain`. When `WebTestClient` connects via `bindToServer()` to a separate HTTP server, test-process `mockUser()` does not attach Authentication on the server; send real credentials or tokens.

## 12. Regression matrix for @Order and matchers

| Scenario | Request + user | Expected chain | Outcome |
|---|---|---|---|
| A | `/api/admin/summary` + ADMIN | ADMIN | 200, service runs. |
| B | `/api/admin/summary` + API | ADMIN | 403, service does not run. |
| C | `/api/admin/summary` + anonymous | ADMIN | 401 with example's Basic entry point. |
| D | `/api/orders` + API | API | 200, service runs. |
| E | `/api/orders` + ADMIN-only | API | 403, does not automatically gain API role. |
| F | `/api/adminish` + API | API | 200, avoids overly broad admin matcher. |
| G | `/health/ping` + anonymous | FALLBACK | 200 if fallback permits. |
| H | `/unknown` + anonymous | FALLBACK | May be 404 from missing handler, yet chain still selected. |
| I | Swap API/Admin order | API selected first | Tests A/B catch altered permissions. |
| J | Omit `securityMatcher` on first chain | First chain shadows everything | Tests D/G catch wrong policy or chain. |
| K | POST in admin area, CSRF enabled | ADMIN | Supply valid CSRF in permission tests to avoid confusing 403s. |
| L | URL outside all matchers with no fallback | No chain | Must catch risk of URL sitting outside Spring Security. |

For main branches, keep both **positive and negative tests**. Add tests for HTTP methods, query parameters, trailing slashes, URL encoding, context paths, or servlet paths when the app has special routing rules; use the real environment's matchers instead of guessing path parsing.

## 13. Security chain verification checklist

- [ ] `SecurityFilterChain`/`SecurityWebFilterChain` beans with overlapping matchers have explicit `@Order`, narrow before broad.
- [ ] Distinguish `securityMatcher` selecting **the entire chain** from `requestMatchers` or `pathMatchers` checking **permissions within a chain**.
- [ ] Include requests matching multiple matchers to prove **first-match-wins** even when the first chain denies.
- [ ] Include 200, 401/redirect, and 403 per real entry points; never test only 403.
- [ ] Observe the selected chain using test-only markers, instrumentation, or equivalent grounded evidence.
- [ ] Custom filters run only in their intended chain, without unintended global Servlet container registration.
- [ ] Either an explicit fallback exists, or risks for URLs outside all chains are actively verified.
- [ ] For POST/PUT/DELETE, control CSRF separately so CSRF 403s are not mistaken for authorization 403s.
- [ ] `user()`/`mockUser()` only verify post-authentication permissions; real Basic/JWT/OIDC checks must traverse their corresponding authentication mechanisms.
- [ ] Servlet tests use `MockMvc` and Servlet post-processors; WebFlux tests use `WebTestClient` and `SecurityMockServerConfigurers`.
- [ ] Denied tests ensure business logic does not run; allowed tests ensure controllers/services actually complete.

**Conclusion:** `@Order` determines **chain evaluation order**, `securityMatcher` determines **whether a chain participates**, and `requestMatchers` inside authorization determine **permissions after a chain is selected**. Putting a broad chain before a narrow chain can completely alter protection. Reliable tests must prove **right chain, right permissions, right filters, and right business execution**, not merely confirm an HTTP status code.
