# Ensuring the Security Filter Chain Actually Participates in Tests

> **Chapter:** Servlet Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser protection with Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions, along with Servlet and Reactive configurations, attack-scenario testing, and diagnosing security conflicts.  
> **Lesson Focus:** A `MockMvc` test returning 200 or 403 **does not by itself prove Spring Security filtered the request**. Learn how to prove the filter proxy is attached, requests enter the right `SecurityFilterChain`, and the intended protection layers—such as CSRF, authentication, authorization, CORS, and headers—produced the expected effect.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why having `spring-security-test` on the classpath is **not enough** to guarantee `MockMvc` runs the Spring Security filter chain.
2. Distinguish three conditions: **the filter is integrated into MockMvc**, **the request matches a security chain**, and **the target filter being tested actually executes**.
3. Properly configure `@SpringBootTest` + `@AutoConfigureMockMvc` or `MockMvcBuilders.webAppContextSetup(context).apply(springSecurity())`.
4. Recognize `@AutoConfigureMockMvc(addFilters = false)`, `standaloneSetup(...)`, `@WebMvcTest` missing security config, `web.ignoring()` configuration, and missing fallback chains as sources of false-positive tests.
5. Design **security canary tests**: anonymous requests must be blocked, browser POSTs without CSRF must be rejected, and public resources passing through the chain still receive `X-Content-Type-Options`.
6. Distinguish 401, 302, and 403 from the right filters vs. 403 from a controller; use positive/negative pairs to isolate the blocking cause.
7. Verify chain selection by `@Order` and `securityMatcher` when an application serves both Bearer JWT APIs and browser form-login/session routes.
8. Use `FilterChainProxy` to verify configuration presence while understanding that **the bean existing does not prove MockMvc invoked it**.
9. Write tests for CORS preflight, CSRF, JWT, roles/scopes, and security headers, verifying whether the controller executes or not when blocked.
10. Understand MockMvc's limitations regarding Servlet container filter registrations, HTTP firewall/path normalization, ERROR/FORWARD/ASYNC, HTTPS/HSTS, and proxies.
11. Diagnose and fix broken tests **without** disabling CSRF/authorization or opening up `permitAll()` overly broadly just to "make them green".

## 2. A Green Test Can Prove the Wrong Thing

Consider the controller:

```java
@RestController
class ProfileController {

    @GetMapping("/account")
    ResponseEntity<String> account() {
        return ResponseEntity.ok("private account");
    }
}
```

If MockMvc is built **without Spring Security filters**:

```java
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(new ProfileController())
    .build();

mvc.perform(get("/account"))
    .andExpect(status().isOk());
```

The test passes because the controller returns 200. Yet in production, `/account` requires authentication and anonymous users must be redirected to login or receive 401.

Here are two distinct statements:

- "Controller `GET /account` can return 200 when invoked" — the standalone test just proved this.
- "Anonymous users cannot view `GET /account` in the real application" — the standalone test **did not verify this**.

If a test suite calls a private endpoint, sees 200, and concludes "security works", that is **false confidence**; there is no evidence `FilterChainProxy` was ever invoked.

### 2.1. Signs of a Valuable HTTP Security Test

Alongside positive tests (authenticated 200), you need **negative tests** (anonymous 302/401). Browser unsafe methods need additional CSRF negative tests; HTML responses need header checks from the chain. When both positive and negative tests behave correctly, the evidence is far stronger than a single successful response.

You must also ensure handler fixtures exist: if an endpoint does not exist, 404 may appear even if the security chain is completely bypassed. If a private endpoint returns 403 from a custom `@ControllerAdvice`, status 403 does not confirm `AuthorizationFilter` blocked it.

## 3. Three Gates to Prove — Never Conflate Them

```mermaid
flowchart TD
    T["JUnit → MockMvc.perform(request)"] --> G1{"Gate 1: Is Spring Security filter proxy attached to MockMvc?"}
    G1 -- "No" --> N1["Goes straight to registered MVC filters/handlers"]
    G1 -- "Yes" --> FP["DelegatingFilterProxy / FilterChainProxy"]
    FP --> FW{"Does HttpFirewall accept the request?"}
    FW -- "No" --> REJ["Rejected before chain security filters"]
    FW -- "Yes" --> G2{"Gate 2: Does a first SecurityFilterChain matcher match?"}
    G2 -- "No" --> N2["No chain security filters applied"]
    G2 -- "Yes" --> FILTERS["Selected chain's security filters"]
    FILTERS --> G3{"Gate 3: Does the target filter receive and process the request?"}
    G3 -- "No" --> OTHER["May be stopped by an earlier filter / policy inapplicable"]
    G3 -- "Yes" --> PROOF["Observe CSRF / CORS / auth / headers / authorization"]
    PROOF --> MVC["If allowed: DispatcherServlet and controller"]
    N1 --> MVC
    N2 --> MVC
```

**Gate 1 — Filter integration:** Does `MockMvc` use the Spring Security `FilterChainProxy`/corresponding filter mapping? `spring-security-test` only supplies helpers; it does not automatically attach filters to every builder.

**Gate 2 — Security chain selection:** When the proxy is called, `FilterChainProxy` picks the first chain whose `securityMatcher` matches. If no chain matches, the request can reach MVC without undergoing any chain's security filters. `anyRequest().denyAll()` in one chain **does not protect URLs outside that chain**.

**Gate 3 — Filter behavior:** A chain may run, yet CORS preflight stops the request before CSRF/auth; missing CSRF can return 403 before `AuthorizationFilter`; an invalid Bearer token may be rejected by authentication before `permitAll()`. Thus, to prove a role rule, construct a request whose CSRF/authentication is already valid.

### 3.1. Conditions and Evidence Table

| What You Want to Prove | Strong Evidence | Insufficient Evidence |
|---|---|---|
| MockMvc attaches security proxy | `springSecurity()`/Boot addFilters setup + negative request blocked by expected security mechanism | Only having `spring-security-test` dependency |
| Private URL enters the right chain | Anonymous API 401 Bearer, browser anonymous 302 login, authenticated request in proper scope | `SecurityFilterChain` bean exists in context |
| CSRF filter works | Same browser POST: missing/invalid token 403, valid token reaches handler | Arbitrary POST returning 403 |
| HTTP authorization works | Missing role/scope 403 when token/CSRF valid; right role/scope allowed | Only testing anonymous 401 |
| Security header writer participates | Public `permitAll` page still carries chain nosniff/CSP | CDN adds headers outside the app |
| CORS policy participates | OPTIONS preflight allowlist, unknown origin blocked | Browser reports "CORS error" without backend evidence |
| Session authentication is valid | Real login, session persists, logout revokes access | `@WithMockUser` injected |
| Object ownership is enforced | Alice with valid scope still cannot read Bob's order | Valid JWT with `orders.read` |

## 4. Real Servlet Flow and How MockMvc Participates

In a Servlet application, `DelegatingFilterProxy` is registered by the Servlet container and delegates to the `springSecurityFilterChain` bean, usually a `FilterChainProxy`. The proxy selects a `SecurityFilterChain` and runs its internal filters before the request reaches `DispatcherServlet`.

In MockMvc, there is no network HTTP listener; it simulates requests, and **only runs filters integrated into the builder/test context**.

```mermaid
flowchart LR
    A["Real HTTP"] --> C["Servlet container filter mapping"]
    C --> S["DelegatingFilterProxy / springSecurityFilterChain"]
    S --> H["DispatcherServlet / controller"]
    T["MockMvc"] --> M["MockMvc filter registrations / springSecurity()"]
    M --> S
```

Comparison:

- Production containers use filter registrations and `DispatcherType` mappings managed by the server/Boot.
- MockMvc uses test builder registrations, `@AutoConfigureMockMvc`, and `springSecurity()`.
- A mock request can test filter logic, but **cannot replace registration tests on a real embedded Servlet container**, especially for ERROR, FORWARD, and ASYNC dispatches.

### 4.1. Two Contexts for the Name "Security Filter Chain"

- **`FilterChainProxy`** is a single filter representing Spring Security at the Servlet boundary.
- **`SecurityFilterChain`** is a set of security filters selected for a specific request, with its own matcher.

Finding a `SecurityFilterChain` or `FilterChainProxy` bean in the application context only proves **the definition exists**. You must prove MockMvc actually invoked the filter and the URL selected the right chain.

## 5. Preparing a Test Application with Two Security Chains

To avoid ambiguous tests, let us use a fixture with two distinct HTTP zones:

| Path | Client Type | Policy |
|---|---|---|
| `GET /api/public/catalog` | Public API | Anonymous allowed, still passes through API chain |
| `GET /api/orders/42` | Bearer API | Valid JWT with `SCOPE_orders.read` |
| `POST /api/orders` | Bearer API | Valid JWT with `SCOPE_orders.write` |
| `GET /account` | Browser | Must log in via session/form login |
| `POST /account/profile` | Browser | Authenticated + valid CSRF |
| `GET /admin/reports` | Browser | ADMIN role |
| `GET /login` | Browser public | Anonymous allowed, with security headers |
| `GET /assets/app.css` | Static | Public via browser chain, not ignored |

Requirements across the two boundaries:

1. The API genuinely authenticates using a client-supplied Bearer header, without browser cookie authentication. When the threat model holds, the API may omit CSRF.
2. The browser uses session cookies, must retain CSRF for unsafe requests, and supports frontend/login/logout flows.

Test examples use Spring Security Servlet with common Spring Security 6+/Spring Boot 3+ DSL; in real projects, verify against your exact versions, dependencies, and API deprecations.

## 6. Dependencies: Spring Security Test and MVC Test Must Share the Stack Version

Gradle Kotlin DSL example:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}

tasks.test {
    useJUnitPlatform()
}
```

Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}

test {
    useJUnitPlatform()
}
```

If using Maven (with Spring Boot dependency management):

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Do not pin `spring-security-test` to a different version from `spring-security-web/config` at runtime. If an app does not need OAuth2 Resource Server, do not add the JWT dependency just to run examples; swap in a matching form/HTTP Basic chain instead.

**Note:** Having the dependency on the test classpath **does not automatically wire filters into MockMvc**; that is handled by the setups in the following sections.

## 7. SecurityFilterChain Configuration for the Fixture

Two explicit chains help verify the right entry point and catch wrong chain selection:

```java
package example.security;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebSecurity
public class ServletChainCoverageConfig {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .cors(cors -> cors.configurationSource(apiCors()))
            // Only when the API does not accept browser-attached
            // credentials like session cookies/Basic.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        return http
            // No securityMatcher: fallback.
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**")
                    .permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; " +
                    "frame-ancestors 'none'")))
            .build();
    }

    @Bean
    CorsConfigurationSource apiCors() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(
            List.of("https://client.example.com"));
        policy.setAllowedMethods(
            List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        policy.setAllowedHeaders(
            List.of("Authorization", "Content-Type"));
        policy.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", policy);
        return source;
    }
}
```

### 7.1. Required Beans/Fixtures at Runtime

- `JwtDecoder` or issuer configuration so the Resource Server chain can build; mock `jwt()` **does not automatically create a decoder bean at context startup**.
- User store/provider for form login if testing real login; with `with(user())` testing authorization alone, a mock principal works.
- Controllers/handlers returning 200/201/204 for paths needing positive tests.
- Data fixtures if testing ownership/method security.
- `spring-security-test` with MockMvc test support.

### 7.2. What Does the Configuration Above Tell Us?

`/api/**` enters the `@Order(1)` chain with CORS and Resource Server. The `@Order(2)` browser fallback receives all remaining URLs. `permitAll()` on public paths only skips the authorization requirement, not Spring Security headers.

An API GET without JWT usually yields 401; an anonymous private browser GET usually yields 302 login. **If the API returns 302**, the selected chain/entry point is likely wrong. **If a browser POST without CSRF returns 200**, CSRF may be disabled, the chain is not running, or the endpoint matched the wrong chain.

## 8. Approach 1: @SpringBootTest and @AutoConfigureMockMvc

This setup is usually best for testing Spring MVC integration with the application context's security config:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityFilterCoverageTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousPrivateApiMustBeDenied() throws Exception {
        mvc.perform(get("/api/orders/42"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().exists("WWW-Authenticate"));
    }

    @Test
    void anonymousBrowserMustRedirectToLogin()
            throws Exception {
        mvc.perform(get("/account"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrlPattern("**/login"));
    }
}
```

Imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

In Spring Boot versions supporting `@AutoConfigureMockMvc`, the `addFilters` attribute defaults to `true`: Servlet filters in the context (including Spring Security) are added to MockMvc. Still, you must verify which security config actually loaded, which chain matches, and whether custom test configs altered security beans.

### 8.1. Major Pitfall: `addFilters = false`

```java
@AutoConfigureMockMvc(addFilters = false)
```

This **does not attach Servlet filters from the application context** to MockMvc under Boot auto-config. If `/account` controller returns 200 without method security, an anonymous test can "succeed" while HTTP authorization was never tested at all.

Never rely solely on the `@SpringBootTest` annotation to conclude filters are running: check `addFilters`, test customizers, and filter registrations.

### 8.2. A Meaningful Negative Control

In a **separate test class using its own context** (not in the main security test suite), probe the same endpoint with `addFilters = false` to observe that it reaches the controller.

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = false)
class ControllerOnlyProbe {

    @Autowired MockMvc mvc;

    @Test
    void controllerCanBeReachedWithoutSecurityFilters()
            throws Exception {
        mvc.perform(get("/account"))
            .andExpect(status().isOk());
    }
}
```

Expecting 200 is only valid for an `/account` fixture without method-level protection or custom interceptors. This is a **counter-experiment** for learners; do not keep `ControllerOnlyProbe` as a test certifying production security.

**Reading the results properly:** If both tests return 200 for anonymous, investigate why the security chain is missing/not running/not matching. If both return 403 because the controller has method-level security, you still have not proven HTTP filters run; test CSRF/headers/chain-specific entry points.

## 9. Approach 2: Manually Building MockMvc and Applying springSecurity()

When building MockMvc from a Spring `WebApplicationContext`, use `SecurityMockMvcConfigurers.springSecurity()`:

```java
@SpringBootTest
class ExplicitSpringSecurityMockMvcTest {

    @Autowired
    WebApplicationContext context;

    MockMvc mvc;

    @BeforeEach
    void setUp() {
        mvc = MockMvcBuilders
            .webAppContextSetup(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void securityChainIsInvoked() throws Exception {
        mvc.perform(get("/account"))
            .andExpect(status().is3xxRedirection());
    }
}
```

Imports:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

`springSecurity()` integrates the Spring Security filter chain bean and test-security-context support into the builder. It is completely different from merely having `spring-security-test` on the classpath.

### 9.1. Do Not Attach `FilterChainProxy` Twice

Do not manually call `.addFilters(springSecurityFilterChain)` again if `springSecurity()` already attached the chain. Likewise, when MockMvc is Boot auto-configured with filters, do not blindly call `apply(springSecurity())` on top. Duplicate registration can cause CSRF/authentication/headers to run twice and become hard to debug.

### 9.2. Use `@BeforeEach` or a Field Initializer?

The builder depends on the injected `WebApplicationContext`. Build MockMvc in `@BeforeEach` or a setup method after dependency injection; avoid initializing it in a field initializer before the context exists.

## 10. Approach 3: @WebMvcTest Must Include the Right Security Config

`@WebMvcTest` only loads the MVC slice. It may apply security auto-configuration, but **does not automatically load every custom `SecurityFilterChain`, `JwtDecoder`, `AuthenticationProvider`, or service/method security** in the application.

A skeleton:

```java
@WebMvcTest(OrderController.class)
@Import({
    ServletChainCoverageConfig.class,
    OrderSecuritySliceTest.SliceFixtures.class
})
class OrderSecuritySliceTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousPrivateApiStillNeedsBearer()
            throws Exception {
        mvc.perform(get("/api/orders/42"))
            .andExpect(status().isUnauthorized());
    }

    @TestConfiguration
    static class SliceFixtures {

        @Bean
        JwtDecoder jwtDecoder() {
            // Test-only decoder so the config can build;
            // not used to certify JWT signatures.
            return token -> {
                throw new BadJwtException(
                    "Decoder integration not covered");
            };
        }
    }
}
```

Example imports:

```java
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.JwtDecoder;
```

**You must supply `OrderController`'s controller dependencies**, such as a mock service bean using the annotation/API compatible with your Boot version (`@MockBean` in older branches, `@MockitoBean` in newer branches), or a test configuration. Without them, the slice will fail to start.

### 10.1. Warning About Default Chains "Fooling" Tests

If you do not import the security config under test, a Spring Boot slice may use **a default security setup** that differs from production. Anonymous returning 401/302 does not prove the production `/api/**` JWT chain or CSRF config ran.

Always ask:

1. Which security config/chain is actually in the context?
2. Are `JwtDecoder` and the required custom matchers/filters present?
3. Does `@AutoConfigureMockMvc(addFilters = false)` disable filters?
4. Is the test verifying HTTP filter rules or MVC input/service mocking?
5. If the full app has multiple chains, does the slice preserve chain order and fallback?

### 10.2. Do Not Use a Mocked-Service Slice to Prove IDOR Protection

A `@WebMvcTest` whose mocked service returns stubbed orders can verify HTTP roles/scopes, but does not verify the service/repository filters by owner/tenant. To prove object-level authorization, use a service test/full application context with test data for two users and two records.

## 11. Standalone MockMvc: Distinguishing Controller Tests from Security Tests

`standaloneSetup(...)` suits small MVC controller tests:

```java
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(new AccountController())
    .build();
```

However, it **does not automatically create the Spring Security filter chain, JwtDecoder, method security, or full application context**.

You can integrate an explicitly supplied filter chain depending on version:

```java
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(controller)
    .apply(springSecurity(filterChainProxy))
    .build();
```

Still, you need a properly built `FilterChainProxy`, authentication dependencies, Servlet context, and compatible setup. For **Spring Security + Spring MVC integration tests**, `webAppContextSetup(context).apply(springSecurity())` or Boot auto-config is typically far less error-prone.

### 11.1. When Is Intentionally Disabling Filters Appropriate?

Disabling filters is acceptable when the goal is **solely testing controller mapping/validation/serialization**, and the test class is clearly named/described as "controller-only". Never report "HTTP security verified" or use such tests in place of negative security tests.

## 12. Inspecting the FilterChainProxy Bean Without Confusing It with "Executed"

A supplemental check in a full Spring application context:

```java
@SpringBootTest
class FilterChainDefinitionTest {

    @Autowired
    ApplicationContext context;

    @Test
    void springSecurityProxyBeanAndChainsExist() {
        FilterChainProxy proxy = context.getBean(
            "springSecurityFilterChain",
            FilterChainProxy.class);

        assertNotNull(proxy);
        assertFalse(proxy.getFilterChains().isEmpty());
    }
}
```

Imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.web.FilterChainProxy;
import static org.junit.jupiter.api.Assertions.*;
```

Passing proves the context contains the proxy and at least one **defined** `SecurityFilterChain`. It does not prove:

- The MockMvc builder registered this filter proxy.
- Request `/api/orders/42` matches the API chain.
- CSRF/authentication/authorization/header writer processed the request.
- The real Servlet container maps ERROR/FORWARD/ASYNC.

Therefore, combine bean/config checks with the **behavioral canaries** in later sections. Never write `assertNotNull(proxy)` and assume full HTTP protection is verified.

### 12.1. Inspecting Chain Definitions for Diagnostics

`proxy.getFilterChains()` returns chain configurations to inspect count/chain types and can print `toString()` to test logs when needed. However, do not hardcode assertions on exact filter counts/classes across Spring Security versions: filter order, class names, and defaults can change.

To verify **runtime chain selection**, use requests with distinct outcomes between API and browser (401 Bearer vs. 302 login), combined with TRACE filter-chain logs or controlled test-only instrumentation. Do not infer order from Java file declaration sequence; `@Order` and first-match decide.

## 13. Building Three "Canary Tests" to Confirm the Chain Is Active

A canary test is a small probe with clear expected behavior that fails quickly if security is bypassed.

### 13.1. Canary A — Anonymous Private API Cannot Succeed

```java
@Test
void anonymousApiCannotBypassResourceServer()
        throws Exception {
    mvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().exists("WWW-Authenticate"));
}
```

With the config in Section 7, an anonymous API call must return a 401 Bearer challenge. If `/api/orders/42` returns 200, check filter registration, chain matcher, and controller. If 302, the browser fallback may have matched the request. If 404, the handler may be missing or no chain ran; **you cannot conclude whether filters ran from 404 alone**.

### 13.2. Canary B — Browser POST Missing CSRF Is Rejected

```java
@Test
void missingCsrfStopsAuthenticatedBrowserPost()
        throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Alice\"}"))
        .andExpect(status().isForbidden());
}
```

This test detects a browser chain missing CSRF **if the handler/payload are valid and the test context actually attaches security**. To make it stricter, add a valid CSRF positive test:

```java
@Test
void validCsrfAllowsBrowserPostToReachHandler()
        throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Alice\"}"))
        .andExpect(status().isNoContent());
}
```

With the same user/URL/payload and only changing the CSRF token, the pair confirms the tokenless request was truly blocked by CSRF rather than an input/controller error.

### 13.3. Canary C — Public Path Is Still Protected by the Header Writer

```java
@Test
void publicLoginRetainsSecurityHeaders() throws Exception {
    mvc.perform(get("/login"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().exists(
            "Content-Security-Policy"));
}
```

Requires `/login` to actually be served by the framework/fixture and CSP as configured in the sample. `permitAll()` in authorization does not strip filters/header writers.

**Canary limitation:** Headers might come from another filter or custom controller, and a request passing through a chain does not guarantee every filter inside ran completely. Combine several characteristic probes and config/logs rather than relying on a single header assertion.

### 13.4. A Good Test Pattern Is a Trio, Not a Single Status

A minimal set:

1. Anonymous API → 401 Bearer.
2. Unsafe browser POST without token → 403; with valid token reaches handler.
3. Public browser document → 200 with security headers.

These cases test **distinct mechanisms** and give strong signals when filters are disabled, routed to the wrong chain, or missing headers. For resource-level assurance, add negative cases for roles, scopes, and ownership.
## 14. Contrasting 403s: CSRF and Authorization Are Not the Same

For a browser POST `/admin/settings` requiring role ADMIN and CSRF, two tests both returning 403 can still be testing **two different failures**:

| Request | CSRF | Role | Typical Rejecting Layer |
|---|---|---|---|
| `POST /admin/settings` | Missing | ADMIN | `CsrfFilter` |
| `POST /admin/settings` | Valid | USER | HTTP authorization |
| `POST /admin/settings` | Valid | ADMIN | Controller allowed to handle |
| `POST /admin/settings` | Invalid | ADMIN | `CsrfFilter` |

Example:

```java
@Test
void userRoleCannotUpdateAdminSettingsEvenWithCsrf()
        throws Exception {
    mvc.perform(post("/admin/settings")
            .with(user("alice").roles("USER"))
            .with(csrf()))
        .andExpect(status().isForbidden());
}

@Test
void adminWithoutCsrfIsAlsoForbiddenButForAnotherReason()
        throws Exception {
    mvc.perform(post("/admin/settings")
            .with(user("root").roles("ADMIN")))
        .andExpect(status().isForbidden());
}

@Test
void adminWithCsrfCanReachAdminHandler() throws Exception {
    mvc.perform(post("/admin/settings")
            .with(user("root").roles("ADMIN"))
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

All three tests need a `POST /admin/settings` controller fixture that actually returns 204 when permitted; without the fixture, 404 can mask results. You can add a mock service to verify that when CSRF/authorization rejects, **there is no business side effect**.

### 14.1. Easy Mistake Leading to Wrong Conclusions

If you only have:

```java
mvc.perform(post("/admin/settings")
        .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());
```

then 403 will still occur **even if the ADMIN rule is deleted**, because the request is still missing a CSRF token. A negative test must keep all other preconditions valid to isolate the policy under test.

### 14.2. `permitAll()` Does Not Bypass Other Security Filters

Adding `.requestMatchers("/admin/settings").permitAll()` in HTTP authorization may still leave a POST without CSRF returning 403, not 200. That does not prove `permitAll` is safe; it only shows CSRF blocked first. To test a role rule, supply valid CSRF and an authenticated user lacking the role.

### 14.3. Verifying the Handler Never Receives Blocked Requests

If `AdminController` calls `AdminService.updateSettings()`, after a CSRF 403 or role 403 request, you can assert:

```java
verifyNoInteractions(adminService);
```

**Only meaningful** when `adminService` is a real mock bean injected into the controller in the test context, interaction history is reset, and the controller invokes the service in the positive case. You cannot assert against an unused mock service and treat it as proof security blocked the call.

## 15. A Mock Principal Does Not Mean the Authentication Filter Verified Credentials

`spring-security-test` helpers are great for testing authorization **once a principal exists**, but should not be used to prove real login/JWT decoders.

| Helper | What It Does | What It Does Not Test |
|---|---|---|
| `@WithMockUser` | Sets test `SecurityContext` with mock principal/roles/authorities | `PasswordEncoder`, login POST, JWT signature |
| `with(user("alice"))` | Attaches mock username/password-style `Authentication` to request | HTTP Basic or form login credential exchange |
| `with(jwt())` | Attaches mock `JwtAuthenticationToken` with optional claims/authorities | Decoding, signature, issuer, expiry, audience |
| `with(authentication(...))` | Attaches custom `Authentication` object to test request | Whether auth provider actually produces that object |
| `with(httpBasic(...))` | Sends HTTP Basic header for filter processing if chain enables Basic | Authentication when the chain **does not** enable Basic |
| Real Bearer Authorization header | Triggers Bearer filter and `JwtDecoder` when configured | Correctness of production IdP if decoder is only a test double |

### 15.1. Testing JWT Scope Properly with Mocks

```java
@Test
void validMockJwtWithReadScopeCanReachHandler()
        throws Exception {
    mvc.perform(get("/api/orders/42")
            .with(jwt()
                .jwt(builder -> builder.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isOk());
}

@Test
void mockJwtWithoutReadScopeGets403() throws Exception {
    mvc.perform(get("/api/orders/42")
            .with(jwt()
                .jwt(builder -> builder.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.write"))))
        .andExpect(status().isForbidden());
}
```

This tests that the authorization chain honors `JwtAuthenticationToken`; it **does not** prove a client-sent JWT string has a valid signature. To assert status 200, the controller/service fixture must allow Alice to read order 42.

### 15.2. Testing Malformed Bearer Tokens Through the Real Filter

```java
@Test
void invalidBearerHeaderIsUnauthorized() throws Exception {
    mvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer not-a-valid-jwt"))
        .andExpect(status().isUnauthorized());
}
```

This request **does not** use `with(jwt())`. `BearerTokenAuthenticationFilter` and the `JwtDecoder` in the test context get to process the token. If `JwtDecoder` is a reject-all mock, the test proves the filter calls the decoder, **not production signature verification**; use controlled signing keys/JWKS/real decoder for that.

### 15.3. Public API with a Bad Bearer Token

```java
@Test
void anonymousCanReadPublicCatalog() throws Exception {
    mvc.perform(get("/api/public/catalog"))
        .andExpect(status().isOk());
}

@Test
void invalidBearerCanBeRejectedEvenForPublicCatalog()
        throws Exception {
    mvc.perform(get("/api/public/catalog")
            .header("Authorization", "Bearer invalid"))
        .andExpect(status().isUnauthorized());
}
```

Reason: the authentication filter can process credentials **before** `permitAll()` authorization. A public URL does not require a token; it does not require the framework to accept an invalid token.

### 15.4. `@WithMockUser` and HTTP Basic

`@WithMockUser`/`with(user())` supplies a principal without testing `UsernamePasswordAuthenticationFilter` or `BasicAuthenticationFilter`. To test HTTP Basic passwords, enable `httpBasic` in a dedicated chain or matching current config, then send `with(httpBasic("alice","secret"))`.

The lesson's two-chain example **does not enable Basic**, so do not attach an `httpBasic()` helper to the JWT API and assume the system validates passwords. Every test must match the authentication mechanism actually in use.

## 16. Wrong Chain Selection: API Bearer 401 Turns into Browser Login 302

Sample application:

```text
@Order(1)  /api/**  → JWT Resource Server; CORS API; stateless
@Order(2)  fallback → form login; session; CSRF
```

`FilterChainProxy` selects the **first matching chain**. What happens if the order is reversed, or the API chain matcher only matches `POST` while clients send `OPTIONS`/`GET`?

- Anonymous `GET /api/orders/42` may receive a 302 to login instead of 401 Bearer.
- `POST /api/orders` with a JWT may get 403 from the browser chain's `CsrfFilter`.
- CORS preflight may be blocked by the form-login entry point, breaking browser calls.
- The API may pick up unwanted session behavior.

### 16.1. Chain Selection Canaries

```java
@Test
void anonymousApiUsesBearerEntryPoint() throws Exception {
    mvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().exists("WWW-Authenticate"));
}

@Test
void anonymousBrowserUsesFormLoginEntryPoint()
        throws Exception {
    mvc.perform(get("/account"))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrlPattern("**/login"));
}
```

Running both tests in the same app context verifies two distinct policy zones; asserting only `status().is4xxClientError()` is too weak, failing to distinguish 401 Bearer from 403 caused by another rule.

### 16.2. Near-Prefix URLs Must Not Enter the API Chain by Mistake

Test boundary paths:

```text
/api/orders/42   → API chain
/api2/orders/42  → DO NOT treat as /api/**
/api-public/foo  → DO NOT treat as /api/**
/account         → browser fallback
```

Do not write a custom matcher using `request.getRequestURI().startsWith("/api")` assuming it equals segment-aware `/api/**`. Path normalization, context paths, servlet paths, and proxy rewrites must be evaluated against real request/handler mappings.

### 16.3. Missing Fallback Chain Is a Config Gap Tests Might Miss

If you only declare `securityMatcher("/api/**")` with no other chain, `/account` may be completely unprotected by Spring Security even if the controller exists. `anyRequest().denyAll()` inside the API chain does not apply to `/account`.

Therefore write **negative tests outside the API scope**, not just API tests. If the app has public areas outside the API, explicitly define a default/fallback policy instead of letting requests fall outside security.

### 16.4. `@Order` on `SecurityFilterChain` Is Not Servlet Filter Order

`@Order(1)` on `SecurityFilterChain` governs **chain selection** order. The ordering of CORS, CSRF, authentication, and authorization inside a chain is governed by Spring Security's filter infrastructure. A test checking only `@Order` does not verify every filter ran.

## 17. CORS Preflight: Proving One Filter Can Terminate Early

Preflight is a separate HTTP OPTIONS request, typically without the actual request's Bearer token:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

### 17.1. Allowed Origin, Without JWT

```java
@Test
void trustedPreflightDoesNotRequireBearer()
        throws Exception {
    mvc.perform(options("/api/orders")
            .header("Origin", "https://client.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "authorization,content-type"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Access-Control-Allow-Origin",
            "https://client.example.com"));
}
```

If preflight returns 401/302, check the CORS source, API chain matcher, filter order, and whether another filter intercepts OPTIONS. Never fix it by excluding OPTIONS from the entire security chain, as that can skip the CORS filter and necessary security headers.

### 17.2. Untrusted Origins Must Be Rejected

```java
@Test
void unknownPreflightOriginIsRejected() throws Exception {
    mvc.perform(options("/api/orders")
            .header("Origin", "https://attacker.example")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "authorization"))
        .andExpect(status().isForbidden())
        .andExpect(header().doesNotExist(
            "Access-Control-Allow-Origin"));
}
```

Spring CORS typically returns 403; with a custom CORS processor/gateway, status may differ. The invariant: an origin outside the allowlist **must not be permitted to read responses under CORS policy**. Do not enable wildcard credentials to "fix" failing preflights.

### 17.3. Actual Request Must Still Pass Authentication/Authorization

```java
@Test
void acceptedOriginDoesNotGrantWriteScope()
        throws Exception {
    mvc.perform(post("/api/orders")
            .header("Origin", "https://client.example.com")
            .with(jwt().authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_orders.read")))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"book\"}"))
        .andExpect(status().isForbidden());
}
```

A successful preflight does not prove Spring Security permits the actual POST. CORS is a browser origin policy, not a replacement for authentication, authorization, or session-cookie CSRF.

### 17.4. When the Gateway Handles Preflight

If a gateway answers preflight before requests reach the backend, MockMvc **does not see the gateway path**. MockMvc can test backend CORS when the backend owns the policy, but only HTTP/browser E2E through the gateway verifies final preflight/actual responses. Avoid conflicting CORS configs across gateway and app.

## 18. Security Headers: Proving Public Requests Still Traverse the Chain

Headers provide another channel to observe `HeaderWriterFilter` inside the security chain.

### 18.1. `permitAll()` Still Receives nosniff/CSP

```java
@Test
void publicLoginGetsCspAndNosniff() throws Exception {
    mvc.perform(get("/login"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().string(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; " +
            "object-src 'none'; base-uri 'self'; " +
            "frame-ancestors 'none'"));
}
```

This matches the CSP in Section 7 and the login page fixture. If using a custom login page or different policy, update assertions per the real contract; do not weaken the policy just to pass tests.

### 18.2. HSTS and MockMvc Secure Requests

```java
@Test
void hstsWriterCanRunForHttpsMockRequest()
        throws Exception {
    mvc.perform(get("/login").secure(true))
        .andExpect(status().isOk())
        .andExpect(header().exists(
            "Strict-Transport-Security"));
}

@Test
void hstsIsNormallyNotWrittenForInsecureMock()
        throws Exception {
    mvc.perform(get("/login").secure(false))
        .andExpect(status().isOk())
        .andExpect(header().doesNotExist(
            "Strict-Transport-Security"));
}
```

Spring Security's HSTS writer defaults to writing only on secure requests per policy. `.secure(true)` only simulates `HttpServletRequest.isSecure()` and **does not prove TLS termination, trusted `X-Forwarded-Proto`, or browser HSTS enforcement**.

### 18.3. Headers on CSRF/Authorization Errors

```java
@Test
void csrf403RetainsConfiguredBrowserCsp()
        throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER")))
        .andExpect(status().isForbidden())
        .andExpect(header().exists("Content-Security-Policy"));
}
```

If a 403 is produced by the filter chain after the header writer, CSP may appear. However, responses generated by the firewall, Servlet container, or gateway **before Spring Security** may lack the header writer even with the same status code. Do not rely on a header alone to deduce exactly which filter rejected the request.

### 18.4. Cache Policy for Public Static Assets and Private HTML

Private HTML/user API data needs proper cache-control to prevent shared caches from storing sensitive information. Content-hashed static assets can use long-term caching with their own policy. A `GET /assets/app.css` allowed via `permitAll` in the browser chain does not need the same caching as private `/account`.

Do not disable the security header writer globally just to enable long-term caching for CSS. Design policies per resource, then verify final responses through the CDN.

## 19. `web.ignoring()` and "No Matching Chain" Are Two Coverage Issues

A public URL can be handled in several ways:

1. **`permitAll()`**: the request enters the chain, remaining filters still apply, only HTTP authorization permits it.
2. **`web.ignoring()`** (Servlet): skips the chain's security filters for the matching pattern. Depending on how `FilterChainProxy` structures ignored chains and the firewall, some proxy-level handling may still exist; **do not assume an ignored path gets full chain headers/CSRF/authentication**.
3. **No matching chain**: no chain's Spring Security HTTP filters protect that request.

### 19.1. Asserting Status 200 on Static Assets Is Insufficient

```java
@Test
void publicAssetShouldStillReceiveNosniff()
        throws Exception {
    mvc.perform(get("/assets/app.css"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"));
}
```

Requires the `/assets/app.css` fixture file and corresponding resource handler, or a public test controller fixture. If assets are served directly by a CDN, backend MockMvc tests do not reflect CDN behavior; verify edge responses separately.

If an ignored static URL still returns nosniff due to **another global Servlet filter**, do not infer that Spring Security's `HeaderWriterFilter` ran. Use chain logs/introspection alongside negative controls to identify the header's origin.

### 19.2. Why Test Near-Prefix URLs?

`/assets/**` must not expose `/assets-secret/**` or `/assets2/**` simply because a custom matcher uses `startsWith("/assets")`. Write boundary tests with similar URLs, especially when proxy rewrites or context paths alter backend paths.

### 19.3. Are Any Other APIs Completely Outside Spring Security?

An app with only an `/api/**` chain may leave `/admin/**`, `/actuator/**`, `/error`, static resources, or callback endpoints exposed. Enumerate URL groups and write anonymous tests per real policy to catch missing fallback gaps. Do not assume Actuator management runs on the same port/application context; check your actual topology.

## 20. Verifying Controllers Are Not Invoked When Filters Reject

**Status codes are necessary signals, but side effects strengthen the evidence.**

Suppose an order creation controller calls `OrderService.create(...)`. For an anonymous `POST /api/orders`, HTTP security must reject **before the service creates an order**:

```java
@Test
void anonymousCannotCreateOrderOrCallService()
        throws Exception {
    mvc.perform(post("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"book\"}"))
        .andExpect(status().isUnauthorized());

    verifyNoInteractions(orderService);
}
```

Assumptions:

- `orderService` is a Mockito mock actually injected into the controller.
- The test resets interaction history before each invocation, with no leaked interactions from other tests.
- The order creation handler invokes the service when the request is valid.
- The API chain properly matches `/api/**` and configures Resource Server and CSRF exemption per the threat model.

In another test, send `with(jwt())` with write scope and a valid body, then verify the service was called. The positive/negative pair proves the filter blocked before business execution rather than the controller returning 401 itself.

### 20.1. Verifying Side Effects Against a Real Repository

If the service is mocked, the test only knows **the controller did not call the mock service**, not that database mutations cannot happen via another code path. For critical operations, add transaction/repository/DB fixture integration tests comparing data state before and after denied requests.

### 20.2. Test-Only Instrumentation When You Must Prove a Specific Filter Ran

When you need to know which filter was invoked, you can add **a recording filter inside the security chain** in test-only security config, taking care not to register it as a global Filter bean and also add it to the Spring Security chain (which runs it twice). Use controlled filter ordering, naming, and scope for your version; assert only on meaningful signals rather than brittle exact invocation counts across ERROR/ASYNC dispatches.

First preference remains behavioral tests and `FilterChainProxy` TRACE logs; use instrumentation only when results are ambiguous.

## 21. Sessions and Form Login: Never Treat Mock Users as Password-Flow Evidence

The browser chain uses form login/session. Helpers like `@WithMockUser` or `with(user())` set an authenticated principal on the request to test authorization, but **cannot test**:

- `UsernamePasswordAuthenticationFilter` handling login POST.
- `PasswordEncoder`/`AuthenticationProvider`.
- Session fixation protection and session persistence.
- Cookie `Secure`/`HttpOnly`/`SameSite` in a browser.
- Logout invalidation.

If the goal is **testing the filter chain during login**, submit real username/password in the request:

```java
@Test
void formLoginThenPrivateRequestUsesSession()
        throws Exception {
    MvcResult login = mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "correct-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) login.getRequest().getSession(false);

    assertNotNull(session);

    mvc.perform(get("/account").session(session))
        .andExpect(status().isOk());
}
```

Requires an appropriate `UserDetailsService`/test user, password encoder, and session-based login config. Failed logins **can also redirect**, so check `Location`/authenticated session and a follow-up private request rather than 302 alone.

Logout:

```java
mvc.perform(post("/logout")
        .session(session)
        .with(csrf()))
    .andExpect(status().is3xxRedirection());
```

Afterward, verify the principal is no longer authenticated on a new request, or that the session is invalidated per policy. Once `MockHttpSession` is invalidated, do not inadvertently reuse it; follow a matching test flow.

### 21.1. Stateless Bearer APIs Still Need Session Observation

`SessionCreationPolicy.STATELESS` means the Spring Security API chain does not use sessions to store/restore `SecurityContext` under that policy. It **does not forbid** controllers or other Servlet components from creating an `HttpSession`. If an API truly must never emit session cookies, test `Set-Cookie` headers and session behavior on a real HTTP server.
## 22. Testing Servlet ERROR/FORWARD/ASYNC and HTTP Firewall at the Right Level

MockMvc can simulate `DispatcherType`, but **does not** fully replicate container Servlet filter registrations. This is where tests often "pass" in MockMvc yet lack protection in production.

### 22.1. Servlet ERROR Dispatch Can Select a Different Chain

For example, `GET /api/missing` enters the API chain, then the Servlet container dispatches ERROR to `/error`. When the proxy is mapped for ERROR, `/error` may hit the browser fallback, turning an API 404 into a 302 login redirect.

With `MockMvc.perform(get("/api/missing"))` alone, some MVC error-handling paths return 404 directly **without triggering a Servlet ERROR dispatch** like a real container. To verify ERROR filter registration and final responses, use `@SpringBootTest(webEnvironment=RANDOM_PORT)` or a staging real Servlet HTTP server.

### 22.2. FORWARD Can Bypass Target Authorization

If a public controller returns `forward:/admin/reports` and filter registration omits FORWARD, the target handler may not be re-checked by the HTTP security chain. If authorization uses a blanket `dispatcherTypeMatchers(FORWARD).permitAll()`, the target may be allowed even though it requires ADMIN.

Test on a container with FORWARD filter mapping; assert anonymous **never receives admin content**. A mock request calling `request.setDispatcherType(DispatcherType.FORWARD)` only checks MockMvc authorization behavior, not that the container invokes filters in the FORWARD phase.

### 22.3. Async MVC Introduces an Extra Processing Phase

With a `Callable` controller:

```java
@RestController
class SlowController {

    @GetMapping("/reports/slow")
    Callable<ResponseEntity<String>> report() {
        return () -> ResponseEntity.ok("ready");
    }
}
```

MockMvc test:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void asyncReportCompletes() throws Exception {
    MvcResult start = mvc.perform(get("/reports/slow"))
        .andExpect(request().asyncStarted())
        .andReturn();

    mvc.perform(asyncDispatch(start))
        .andExpect(status().isOk())
        .andExpect(content().string("ready"))
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"));
}
```

Imports:

```java
import java.util.concurrent.Callable;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.servlet.MvcResult;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.request;
```

Spring Security integrates with MVC-managed `Callable` via mechanisms such as `WebAsyncManagerIntegrationFilter`, but context does not automatically propagate to arbitrary custom executors, `CompletableFuture`, or `DeferredResult` producers. When spawning custom threads, consider `DelegatingSecurityContextExecutor` and test context cleanup.

MockMvc's `asyncDispatch(...)` does not prove Servlet container filter registration for `DispatcherType.ASYNC`. If the app async-dispatches to another protected target, add negative integration tests on a real HTTP server rather than blanket-permitting all ASYNC requests to avoid 401s.

### 22.4. HTTP Firewall and URL Encoding: Test Where Raw URLs Arrive

Unit test:

```java
@Test
void strictFirewallRejectsSemicolonServletPath() {
    StrictHttpFirewall firewall = new StrictHttpFirewall();

    MockHttpServletRequest request =
        new MockHttpServletRequest(
            "GET", "/api/orders;role=admin");
    request.setServletPath("/api/orders;role=admin");

    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(request));
}
```

Imports from `org.springframework.security.web.firewall` and `org.springframework.mock.web.MockHttpServletRequest`, and JUnit `assertThrows`.

This test only proves the firewall rejects a **mock path**. Raw percent-encoding, HTTP parsers, reverse proxy rewrites, and Servlet container normalization can alter requests **before** Spring Security. To test path traversal, encoded slashes, and double-decoding behavior, add tests via a real HTTP server/staging.

## 23. Intentionally Testing for "Missing Filters" Using Mutation/Failure Tests

A strong security test suite must **fail when a protection layer is removed**. You can review mutation hypotheses without ever shipping weak configs to production.

| Hypothetical Faulty Change | Tests That Must Fail | Why |
|---|---|---|
| MockMvc drops filters | Anonymous API 401, browser 302, CSRF negative/header canaries | Security effects disappear |
| API `securityMatcher` mistakenly changed to `/v2/api/**` | API anonymous JWT entry-point test | Requests fall into fallback |
| Browser fallback ordered before API chain | API 401 turns into browser 302 | First-match wrong chain |
| Browser `csrf().disable()` | Browser POST without token must 403 | CSRF filter protection lost |
| `/admin/**` changed from `hasRole("ADMIN")` to `permitAll()` | USER + valid CSRF or GET admin must 403 | Role boundary opened |
| `/api/orders/**` drops read-scope rule | JWT missing read scope 403 test | API authorization relaxed |
| `/assets/**` added to `web.ignoring()` | Public asset security-header canary | `HeaderWriterFilter` bypassed |
| `headers().contentSecurityPolicy(...)` removed | CSP assertion on `/login` | Browser document protection lost |
| CORS allowOrigins changed to any origin | Unknown Origin preflight negative | Origin allowlist lost |
| Service drops owner predicate | Alice reads Bob's order negative | IDOR/BOLA |
| Gateway trusts client `X-User-Id` | Spoofed header integration negative | Trust boundary broken |
| Session logout fails to invalidate | Post-logout request still authorized | Broken session lifecycle |

This is a **test design checklist**, not guidance to remove protections in real environments. If you run mutation experiments, do so only in an isolated test branch and revert immediately; never publish a weakened production config. A mutation that causes **no** test to fail signals a coverage gap to close.

### 23.1. Header-Only Checks Also Have Limits

If Spring Security filters are off but a controller manually adds `X-Content-Type-Options`, a header canary will still pass. Therefore include API anonymous 401, browser CSRF 403/valid positive, and chain-selection tests. When needed, use TRACE or test-only instrumentation to confirm which proxy/filter actually executed.

### 23.2. `@WithMockUser` Can Mask Authentication Bugs

If every test uses `@WithMockUser`, the API will lack "no credentials" or "bad token" cases. The suite could pass even with a broken authentication entry point or decoder. You must include requests **without mock principals**, and requests with real credentials when testing authentication filters.

## 24. Sample Test Suite: Minimal, Yet Proves Multiple Boundaries

The following suite uses the lesson's fixture app and Section 7 config; controllers for `GET /api/public/catalog`, `GET /api/orders/42`, `POST /account/profile`, `GET /account`, login page, and valid test data must exist.

```java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityChainContractTest {

    @Autowired
    MockMvc mvc;

    @Test
    void apiAnonymousGets401() throws Exception {
        mvc.perform(get("/api/orders/42"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().exists("WWW-Authenticate"));
    }

    @Test
    void browserAnonymousRedirectsToLogin() throws Exception {
        mvc.perform(get("/account"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrlPattern("**/login"));
    }

    @Test
    void browserPostWithoutCsrfGets403() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void browserPostWithCsrfCanReachHandler() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void jwtWithoutReadScopeGets403() throws Exception {
        mvc.perform(get("/api/orders/42")
                .with(jwt()
                    .jwt(j -> j.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.write"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void publicLoginHasNosniffAndCsp() throws Exception {
        mvc.perform(get("/login"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"))
            .andExpect(header().exists(
                "Content-Security-Policy"));
    }

    @Test
    void corsPreflightAllowedWithoutJwt() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://client.example.com")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "authorization,content-type"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://client.example.com"));
    }

    @Test
    void unknownCorsOriginIsRejected() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://attacker.example")
                .header("Access-Control-Request-Method", "POST"))
            .andExpect(status().isForbidden());
    }
}
```

Typical imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

### 24.1. Conditions for Assertions to Accurately Reflect Security

- `@AutoConfigureMockMvc` is adding filters, not disabled by `addFilters=false`.
- The test application context loads `ServletChainCoverageConfig` or the exact security config under test.
- `JwtDecoder` is configured so the Resource Server chain can build, even when most tests use `with(jwt())`.
- `/login` returns 200 and header policy as in the example.
- `POST /account/profile` returns 204 when authenticated/CSRF pass.
- CORS source matches methods, origins, and requested headers.
- If Method Security or object-level authorization is active, test fixtures satisfy permissions for positive cases.
- Examples may require adjustments for Spring Boot/Security versions and application customizations.

A 404/405/400 test failure due to a missing controller/payload must never be "fixed" by loosening security rules. Build proper fixtures before evaluating security.

### 24.2. Expanding the Suite Based on Threat Model

Add: malformed Bearer 401 via decoder, JWT with valid scope returning 200, missing ADMIN role returning 403, login/logout sessions, public static assets with headers, IDOR/tenant checks, invalid CSRF tokens, disallowed CORS methods/headers, near-prefix URLs, HTTP firewall malformed paths, and final HTTPS HSTS.

## 25. Diagnostic Workflow When "Security Tests Pass Yet the App Is Still Vulnerable"

### 25.1. Symptom Table

| Symptom | Hypothesis | Verification |
|---|---|---|
| Private anonymous returns 200 | Filters unattached or no chain matches | `@AutoConfigureMockMvc` / `springSecurity()` / fallback |
| `FilterChainProxy` bean exists yet test does not block | Builder omits filters | Behavioral canary + builder setup |
| Anonymous API returns 302 login | Browser chain catches API | `@Order`, `securityMatcher("/api/**")` |
| JWT API POST fails with CSRF 403 | API entered browser chain or session threat model differs | Chain selection and CSRF config |
| Browser POST without CSRF returns 200 | CSRF disabled/chain not running | Test missing/invalid/valid tokens |
| USER role admin 403 even after rule removed | CSRF blocks first | GET or POST with `with(csrf())` |
| `@WithMockUser` test passes yet malformed JWT accepted | Tests bypass decoder | Bearer header + real decoder |
| `@WebMvcTest` anonymous returns 401 yet production API returns 302 | Slice uses default chain | Import real security config, compare contexts |
| `/api2/**` also enters API chain | Custom `startsWith` matcher incorrect | Near-prefix tests |
| Public static returns 200 without nosniff | Ignoring/no chain/header writer absent | `permitAll` vs. `web.ignoring`, header assertions |
| CORS OPTIONS returns 401 | CORS filter/source not handled before auth | OPTIONS Origin + requested headers |
| Browser reports CORS error despite backend 403 | Final response lacks CORS allow-origin | Browser Network/edge logs |
| HSTS present in MockMvc but missing in production | Different TLS proxy/header rewrite | Public HTTPS response |
| Login POST returns 302 yet unauthenticated | Failure redirect is also 302 | Session and redirect `Location` |
| MockMvc firewall returns 400 yet gateway accepts URL variant | Different normalization at edge/container | Real raw HTTP request |
| Service returns another user's order | Missing object-level authorization | Two-user/two-resource negative tests |

### 25.2. Enabling Controlled Spring Security Diagnostics

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security.web.access=DEBUG
logging.level.org.springframework.security.web.csrf=DEBUG
logging.level.org.springframework.security.web.authentication=DEBUG
logging.level.org.springframework.test.web.servlet=DEBUG
```

Logger names and message formats vary by Spring Security/Boot version; logs are not guaranteed to display every matcher/filter invocation automatically. For a failing test request, observe:

1. Did the test builder attach the Spring Security proxy?
2. Are the request method/path/dispatch/Origin/Authorization/CSRF accurate?
3. Which chain does the proxy select first?
4. Which filter terminates the request, and who owns the response?
5. Was the controller invoked, and were there DB/service side effects?
6. Do status + headers + body match the client contract?

Never log raw JWTs, session cookies, passwords, CSRF tokens, or private payloads. Only enable TRACE in appropriate environments and lower it after investigation.

### 25.3. Interpreting Status Codes in Context

- 401 usually relates to API Bearer authentication/entry point, though a controller can also return a custom 401.
- 302 usually relates to form login redirects, though controllers can perform other redirects.
- 403 can come from CSRF, CORS, authorization, method security, or a business handler.
- 400 can come from HTTP parser/firewall or validation.
- 404 can mean the handler does not exist, not necessarily a security rejection.

**Never use a bare status code to prove chain involvement**; check characteristic response headers, chain logs, control conditions, and side effects.

## 26. When Must You Test Against a Real Servlet Container and Browser?

MockMvc simulates requests/responses and does not execute the full network stack. The following must be verified at another layer:

- Servlet filter mappings by `DispatcherType.REQUEST/ERROR/FORWARD/ASYNC`, including nested error dispatches.
- HTTP parser/raw URL encoding, semicolons, double slashes, and path canonicalization across gateway/container/security.
- TLS termination, `Forwarded`/`X-Forwarded-Proto` trust boundaries, HTTPS redirects.
- HSTS on public HTTPS origins and browser cache semantics.
- Browser CSP enforcement, credentialed CORS, preflight + actual requests, and cookie `SameSite`.
- Session fixation, `Secure`/`HttpOnly` cookies, distributed session storage.
- Gateway identity header sanitization, network policies preventing backend bypass.
- JWT signing keys/JWKS/issuer/audience/expiry and external IdP integration.
- Cache hits/misses, CDN header rewrites, private response leakage.

### 26.1. Embedded Servlet Server Integration

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RealServletContainerTest {
    // Use TestRestTemplate or an appropriate HTTP client to send
    // HTTP requests through a real embedded Servlet container.
}
```

Random-port tests verify container/network boundaries better than MockMvc; if there is a reverse proxy/CDN, still test via the **public/staging ingress**. Never assume that because the embedded container responds correctly, the proxy is sanitizing forwarded headers.

### 26.2. Illustrative HTTP Commands

```bash
# Anonymous API: verify 401 Bearer vs. 302 form login.
curl -i https://app.example.com/api/orders/42

# Preflight: send Origin + requested method/headers, without JWT.
curl -i -X OPTIONS https://app.example.com/api/orders \
  -H 'Origin: https://client.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'

# Login HTML over HTTPS: verify HSTS/CSP on final response.
curl -sS -D - -o /dev/null https://app.example.com/login
```

URLs are illustrative only. Never put real credentials into shared logs or output. `curl` does not enforce browser CORS/CSP policies; use DevTools/browser E2E when browser behavior is the target.

## 27. Practice Exercises

### Exercise A — Counter-Experiment by Disabling Filters in a Separate Test

Build two test classes for the same `GET /account` controller: one using default Boot MockMvc, one using `@AutoConfigureMockMvc(addFilters=false)`. Compare anonymous results and explain why the second class **does not** prove HTTP authorization.

### Exercise B — Three Gates: Registration, Selection, Execution

For `GET /api/orders/42`, record evidence for: MockMvc attaching the proxy, the request selecting the API chain, and authorization requiring read scope. Use anonymous, JWT missing scope, and JWT with scope; do not rely on `FilterChainProxy` bean existence as sole evidence.

### Exercise C — CSRF Filter Canary Pair

With the same user/payload on `POST /account/profile`, create missing CSRF, valid CSRF, and invalid CSRF tests. Verify service mutation only occurs with a valid token. Intentionally pass valid CSRF when testing roles on an admin POST.

### Exercise D — Fix Wrong Chain Without Disabling Browser CSRF

Intentionally swap API/browser chain order in a test branch and observe API 302/403; fix `@Order`/matcher and verify anonymous API returns 401 while browser POST without CSRF **still** returns 403.

### Exercise E — Slice Using Wrong Default Chain

Create a `@WebMvcTest` without importing production security config and inspect responses; then import the real config/`JwtDecoder`/test beans, comparing API JWT vs. browser login policies. Explain why an arbitrary 401/302 is not proof of the right chain.

### Exercise F — Public Static Through the Chain

Make `/assets/app.css` public via `permitAll()` and assert nosniff. Compare results if the static path is placed in `web.ignoring()` on a test branch; show why status 200 can remain while security headers disappear.

### Exercise G — Verify No Side Effects

An anonymous `POST /api/orders` returns 401; the controller calls mock `OrderService` when valid. Assert the service is not invoked on the denied request and is invoked in the positive case with write-scope JWT.

### Exercise H — CORS Preflight

Test allowlisted Origin/POST/Authorization headers → preflight OK, unknown Origin → blocked; actual POST with JWT missing write scope still returns 403. Explain CORS placement before auth.

### Exercise I — Mock JWT vs. Decoder

Write a `with(jwt())` test to verify `SCOPE_orders.read`, then test an HTTP header containing a malformed JWT to trigger the decoder. Never mark "signature tested" if only mocking `JwtAuthenticationToken`.

### Exercise J — HSTS/CSP and Proxy

Test public `/login` receiving CSP/nosniff; use `secure(true)` to test the HSTS writer. Then hit public HTTPS staging and compare headers; if different, determine who owns the header at the edge.

### Exercise K — Real ERROR/FORWARD/ASYNC Registration

Trigger an error dispatch to `/error`, a forward to a protected admin handler, and a `Callable` async endpoint. Run preliminary MockMvc tests, then verify filter registrations and absence of bypasses/wrong redirects on the second dispatch in a real Servlet HTTP server.

### Exercise L — Mutation Checklist

Tabulate faulty changes (disabling filters, dropping read scope, disabling CSRF, missing fallback, dropping headers) and which tests must fail. Ensure every critical protection layer mutation has at least one negative regression test.

## 28. Self-Check Questions

**1. Having the `spring-security-test` dependency means every `MockMvc` automatically runs Spring Security filters?**  
No. It requires integration via Boot auto-config or `springSecurity()` in the appropriate builder.

**2. Does `FilterChainProxy` bean existence prove `MockMvc.perform(...)` invokes it?**  
No. The bean/config can exist while the builder omits registering the filter.

**3. Is `@AutoConfigureMockMvc(addFilters=false)` suitable for HTTP security integration tests?**  
No. It excludes Servlet filters from MockMvc under Boot auto-configuration.

**4. If anonymous `/api/orders/42` returns 302 instead of 401, what should you check?**  
Chain matcher/order and entry point; the API request may be caught by the browser fallback.

**5. Does a browser POST without CSRF returning 403 prove the role rule executed?**  
No. CSRF can return 403 before `AuthorizationFilter`.

**6. Does `with(jwt())` verify a real JWT signature?**  
No. It creates a mock principal/authorities; send a Bearer header with a real decoder to test signature/issuer/audience.

**7. Does a public `permitAll()` URL still receive security headers?**  
Yes, if it still passes through a security chain containing header writers; unlike `web.ignoring()`.

**8. Does a `@WebMvcTest` without importing custom security config preserve production policy automatically?**  
Not guaranteed; the slice may load a default/partial config differing from production.

**9. Does a preflight OPTIONS from an allowed origin need a Bearer token?**  
Normally no. The CORS filter handles preflight early; the actual request requires authentication/authorization.

**10. Does a `Content-Security-Policy` response header prove authorization works?**  
No. It only shows the header was written by some component; test chain, authz, and service separately.

**11. Does `MockMvc.asyncDispatch(...)` prove the Servlet container registers security filters for ASYNC?**  
No. Real Servlet server integration is required.

**12. Why test `/account` outside `/api/**` when all API tests pass?**  
Because an API-only security chain does not protect URLs outside its matcher if no fallback chain exists.

**13. When must you test ownership with service/repository fixtures?**  
Whenever resource-level authorization/tenant isolation applies; a JWT with the right scope does not prevent IDOR.

**14. Why is a single MockMvc 200 insufficient as security evidence?**  
Because the test may hit the controller directly, lack security filters, miss a matching chain, or skip domain checks.

## 29. Architectural Takeaways

- **Three gates need independent evidence:** Spring Security proxy is attached to MockMvc, the request selects a `SecurityFilterChain`, and the filter/policy under test actually executes.
- **Dependency does not equal filter integration.** Use `@SpringBootTest + @AutoConfigureMockMvc` with filters, or `webAppContextSetup(context).apply(springSecurity())`; beware `addFilters=false` and `standaloneSetup`.
- **An existing `FilterChainProxy` bean does not prove requests traversed it.** Pair setup/introspection with negative behavioral canaries, chain logs, and side-effect assertions.
- **Create diverse canaries:** anonymous API 401 Bearer, anonymous browser 302 login, browser POST missing CSRF 403 vs. valid token reaching handler, public page still carrying CSP/nosniff.
- **Separate 403s by cause.** When testing roles on unsafe methods, supply valid CSRF; when testing scopes, use the right JWT principal type/authorities; when testing signatures, send real credentials through filters.
- **`permitAll()` differs from ignoring or no matching chain.** Public resources still need security headers; test paths outside the API chain and near-prefix boundaries.
- **CORS preflight can terminate requests before authentication**; it does not grant business authorization to the actual POST and does not replace browser session CSRF.
- **MockMvc does not fully test TLS/proxies/browsers/container dispatches.** Add real server/ingress tests for HTTP parsers, encoded paths, ERROR/FORWARD/ASYNC, HSTS/CSP, cookies, and trusted forwarding.
- **Strong security tests must fail when protections are removed.** Maintain a clear positive/negative regression matrix across roles, scopes, CSRF, CORS, headers, sessions, and object ownership rather than asserting a single "green" status.
