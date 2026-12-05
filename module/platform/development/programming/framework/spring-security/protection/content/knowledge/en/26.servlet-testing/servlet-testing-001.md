# Integrating spring-security-test with MockMvc

> **Chapter:** Servlet Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser protection with Spring Security, from CSRF, CORS, security headers, CSP, HSTS, and HTTP firewall to sessions; learners configure Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.  
> **Focus:** Write **HTTP security tests on Servlet** using Spring MVC `MockMvc` combined with `spring-security-test`, accurately observing the security chain, authentication, authorization, CSRF, CORS, and response headers. WebFlux is contrasted to avoid misapplying APIs between the two stacks.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain the distinct responsibilities of `spring-security-test`, Spring MVC Test, `MockMvc`, and the Spring Security filter chain.
2. Declare dependencies in the proper test scope and enable MockMvc using `@SpringBootTest` + `@AutoConfigureMockMvc` or `MockMvcBuilders.webAppContextSetup(...).apply(springSecurity())`.
3. Distinguish `@WithMockUser`, `@WithAnonymousUser`, and `@WithUserDetails` from request post-processors `user()`, `authentication()`, `jwt()`, `httpBasic()`, and `csrf()`.
4. Distinguish **mocking principals/authorities** for authorization testing from **sending real credentials through authentication filters** to test JWT signatures, passwords, issuers, audiences, or sessions.
5. Build an anonymous/authenticated/role/scope/CSRF matrix and verify 401, 403, 302 login redirect, or 200 statuses for the right reasons.
6. Test CORS preflight OPTIONS, Origin, Access-Control-Request-Headers, and actual requests within the same security chain.
7. Verify `X-Content-Type-Options`, CSP, cache-control, and HSTS response headers with simulated HTTPS requests; understand limitations regarding real proxies/TLS.
8. Combine HTTP authorization with method security and object-level authorization to detect unauthorized access to another user's resources (IDOR/BOLA).
9. Use `@WebMvcTest`, `@Import`, or `MockMvcBuilders.standaloneSetup(...)` intentionally, avoiding "green" tests that only pass because security filters are not running.
10. Design tests for async, error dispatch, sessions, and the HTTP firewall, knowing when to move to real Servlet container tests.
11. Diagnose failing tests without disabling CSRF/security or adding overly broad `permitAll()` rules just to get the expected status.

## 2. What Does `MockMvc` Test and What Does It Not Test?

`MockMvc` creates **in-JVM simulated** Servlet requests/responses, routing requests through the Spring MVC `DispatcherServlet` and the Servlet filters integrated into the test setup. It can verify security chain behavior without opening an HTTP port.

`spring-security-test` provides testing extensions: Spring Security setup for MockMvc, annotations for creating a security context, request post-processors for principals/CSRF/JWT, and result matchers for observing authentication.

```mermaid
flowchart TD
    T["JUnit 5 test"] --> M["MockMvc.perform(...)"]
    M --> S{"Does MockMvc attach Spring Security filters?"}
    S -- "Yes" --> P["FilterChainProxy / SecurityFilterChain"]
    P --> C["CORS, CSRF, authentication, headers, authorization"]
    C --> D["DispatcherServlet + Controller"]
    D --> A["Service / Method Security / Repository fixture"]
    S -- "No" --> N["DispatcherServlet directly"]
    N --> D
    A --> R["MockHttpServletResponse"]
    R --> X["andExpect(status, headers, authentication, body, redirect)"]
```

A test annotated with `@WithMockUser` that **does not attach security filters** can still invoke controllers/Method Security successfully, but it cannot verify `CsrfFilter`, `CorsFilter`, `HeaderWriterFilter`, or HTTP chain authentication entry points. Therefore, you must verify **filter coverage** before trusting the results.

### 2.1. Distinguishing Test Scopes

| Type | What It Can Verify | What It Does Not Prove |
|---|---|---|
| MockMvc with Spring Security filter chain | Request chain matching, CORS/CSRF, auth/authz, status/headers, MVC handler | Real TLS, reverse proxy, raw HTTP byte parser, browser enforcement |
| `with(jwt())` or `@WithMockUser` | Role/scope/method security/IDOR after the principal is created | JWT signature, issuer/audience, password, real login flow |
| `with(httpBasic(...))` / real Authorization header | Configured authentication filter and provider/test decoder | Production IdP or network gateway |
| `MockMvcBuilders.standaloneSetup(...)` without security | MVC binding, handler logic, simple validation | Security chain; 200 responses may be security-broken |
| HTTP integration on a real server | Servlet container, filter registration, URL normalization, real cookies/redirects | Does not always include CDN/browser policy automatically if the edge is bypassed |
| Browser + gateway end-to-end | CORS/CSP/browser enforcement, final HTTPS/HSTS/cookie/redirect behavior | Does not necessarily isolate the cause to a specific security filter |

**Rule:** You need both **HTTP filtering** tests and **service/resource-level authorization** tests; merely confirming an endpoint returns 401 when anonymous is not enough to prevent IDOR.

## 3. Setting Up Dependencies: Test Libraries Must Be in Test Scope

A Servlet Spring Boot application typically needs Spring MVC, Spring Security, OAuth2 Resource Server (if using Bearer JWT), Spring Boot Test, and Spring Security Test.

Gradle Kotlin DSL example (artifacts/versions managed by the Spring Boot BOM or project dependency management):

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

Corresponding Gradle Groovy:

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

Minimal Maven dependency specifically for Spring Security Test (in a project already using Spring Boot dependency management):

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

**Do not manually pin a mismatched version** between `spring-security-test` and the Spring Security runtime. Use the version managed by the BOM/stack, and verify APIs against the specific Spring Security version running. Code examples in this lesson use common Spring Security 6+ and Spring Boot 3+ conventions; some packages, deprecations, or annotations may differ in newer branches.

### 3.1. Check the Stack: This Is Servlet, Not Reactive

`spring-boot-starter-web` uses Spring MVC and the Servlet stack. If your actual project is WebFlux (`spring-boot-starter-webflux` with a reactive application type), use `WebTestClient` and `springSecurity()` for reactive tests; do not copy Servlet `SecurityFilterChain`/`HttpSecurity` verbatim into `SecurityWebFilterChain`/`ServerHttpSecurity`.

In this lesson, all `MockMvc` examples are for **Servlet**. WebFlux is only mentioned at the end for scope comparison.

## 4. Three Ways to Create MockMvc and Security Integration Levels

### 4.1. Using Spring Boot Auto-Configuration — Usually the Most Convenient Way

```java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityHttpIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotReadPrivateApi() throws Exception {
        mvc.perform(get("/api/orders/42"))
            .andExpect(status().isUnauthorized());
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
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

In Spring Boot versions supporting `@AutoConfigureMockMvc` with the API above, auto-configuration usually registers application context filters into MockMvc; `addFilters` defaults to `true`. Verify that the real Spring Security chain is present in the context and not disabled by test overrides.

**Extremely easy mistake to overlook:**

```java
@AutoConfigureMockMvc(addFilters = false)
```

This removes Servlet filter registration from Boot's MockMvc setup. If a test returns 200 for a private route, that may only prove you **are not running Spring Security filters**, not that authentication/authorization is correct. Only use this when testing a controller in isolation, and **do not** claim the test is an HTTP security integration test.

### 4.2. Using `webAppContextSetup(...).apply(springSecurity())`

When building MockMvc manually, add the `spring-security-test` configurer:

```java
@SpringBootTest
class ManualMockMvcSecurityTest {

    @Autowired
    WebApplicationContext context;

    MockMvc mvc;

    @BeforeEach
    void setup() {
        mvc = MockMvcBuilders
            .webAppContextSetup(context)
            .apply(springSecurity())
            .build();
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
```

MockMvc's `springSecurity()` configurer attaches the Spring Security `FilterChainProxy` (the `springSecurityFilterChain` bean) and appropriate test context components, ensuring `@WithMockUser`/`user()` work consistently across requests.

Do not manually add the filter chain a second time if the setup already attaches it. Duplicate filter registration can cause CSRF/headers/authentication to run twice or produce hard-to-explain results.

### 4.3. Using `@WebMvcTest` for Slice Tests

```java
@WebMvcTest(OrderController.class)
@Import(ServletSecurityConfig.class)
class OrderControllerSliceTest {

    @Autowired
    MockMvc mvc;

    // Define mock services and JwtDecoder test bean
    // when the slice's security config requires them.
}
```

`@WebMvcTest` only loads the MVC slice, not all production beans. Security filters/auto-configuration may be pulled into the slice, but **controller dependencies, SecurityFilterChain, AuthenticationProvider, JwtDecoder, and method security beans** must be supplied properly for the scope under test.

Different Boot versions have different test bean mocking mechanisms (such as `@MockBean` in older branches, `@MockitoBean` in newer branches). Do not copy annotation names without checking your project's Boot/Test framework version. Use `@Import` or explicit test configuration to avoid the slice falling back to a **default security chain** that differs from production.

**Recommendation:** Use `@WebMvcTest` for input validation, MVC mapping, and narrow-scope filter policies; use `@SpringBootTest` + `@AutoConfigureMockMvc` to verify coordination between HTTP security and method security/services. If you need to verify TLS/gateway behavior, add integration tests through a real HTTP server.

## 5. Running Example Problem: Two Chains and Three Endpoint Groups

Let us use a hypothetical Spring MVC application:

| URL | Client | Security Policy |
|---|---|---|
| `GET /api/catalog/items` | Public API | Anonymous allowed; security headers still present |
| `GET /api/orders/{id}` | Bearer API | JWT with `SCOPE_orders.read` and order belongs to principal |
| `POST /api/orders` | Bearer API | JWT with `SCOPE_orders.write` |
| `DELETE /api/orders/{id}` | Bearer API | JWT with `SCOPE_orders.delete` |
| `GET /account` | Browser | Session/form login |
| `POST /account/profile` | Browser | Session and valid CSRF token |
| `GET /admin/reports` | Browser | ADMIN role |
| `GET /login`, `GET /assets/app.css` | Browser public | `permitAll()` in browser chain, with headers |

The API chain uses OAuth2 Resource Server and Bearer headers; the browser chain uses form login/session. CSRF can be disabled specifically for the API **only when** the API does not trust browser auto-credentials; the browser chain keeps CSRF enabled for state-changing operations.

```mermaid
flowchart TD
    Q["MockMvc request"] --> P["FilterChainProxy"]
    P --> M{"Path /api/**?"}
    M -- "Yes" --> API["Bearer API chain: CORS, JWT, API authz"]
    M -- "No" --> WEB["Browser fallback: form login, CSRF, headers"]
    API --> END["Controller / Service"]
    WEB --> END
    END --> ASSERT["Verify status + headers + body + handler outcome"]
```

**Note:** Testing roles/scopes with a mock principal isolates authorization; testing Bearer signatures requires a separate test with a real token/real decoder.

## 6. Servlet Security Configuration for the Test Fixture

Example with two explicit chains, emphasizing different CORS/CSRF/header policies:

```java
package example.security;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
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
@EnableMethodSecurity
public class ServletSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .cors(cors -> cors.configurationSource(apiCors()))
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/catalog/**")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .requestMatchers(HttpMethod.DELETE, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.delete")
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
                .requestMatchers("/login", "/assets/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }

    @Bean
    CorsConfigurationSource apiCors() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://client.example.com"));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type"));
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

### 6.1. Minimum Prerequisites to Run the Sample

- Appropriate Maven/Gradle dependencies, JUnit Jupiter, and Spring Security Test.
- Spring MVC controllers/test handlers for endpoints expected to return 200/201/204.
- `JwtDecoder` or issuer configuration so the Resource Server chain can initialize; the `jwt()` test helper **does not automatically create a decoder bean** when the application requires that bean to start up.
- User store/provider for browser form login if testing login with real username/password.
- Service/database fixtures or an isolated fake repository to test ownership.
- Ensure the bean/matcher/security config in the test **is actually the configuration you want to test**. If the application has multiple `SecurityFilterChain` beans, priority order determines which chain receives a request.

### 6.2. Do Not Modify Production Config Just to Make Tests Pass Easily

If `POST /account/profile` lacks CSRF and returns 403, that may be the **correct** behavior. Use `with(csrf())` to test a valid authenticated browser request; do not disable CSRF globally or add `permitAll("/account/**")` to make tests pass.

Similarly, do not put a "trust every token" `JwtDecoder` into production. If using a decoder test double, restrict it strictly to a test profile/context and maintain an integration test with a real JWT decoder.

## 7. Three Test Identity Types to Distinguish

### 7.1. `@WithMockUser` — Sets a User for the Entire Test Method

```java
@Test
@WithMockUser(username = "alice", roles = {"USER"})
void accountPageLoadsForLoggedInUser() throws Exception {
    mvc.perform(get("/account"))
        .andExpect(status().isOk());
}
```

`@WithMockUser` creates a `SecurityContext` with a mock authentication (typically `UsernamePasswordAuthenticationToken`) for the test. `roles = {"ADMIN"}` creates the authority `ROLE_ADMIN` by convention; it does not automatically create `SCOPE_orders.read`.

If you need a string-based OAuth2 scope authority:

```java
@Test
@WithMockUser(
    username = "alice",
    authorities = {"SCOPE_orders.read"})
void serviceMethodMayObserveScope() {
    // Useful for authorization tests that rely on authorities.
}
```

However, a controller with `@AuthenticationPrincipal Jwt` requires a `Jwt` principal — `@WithMockUser` **does not turn the principal into a `Jwt`**. For Resource Server JWT endpoints, prefer `with(jwt())` when testing authorization.

### 7.2. `@WithAnonymousUser` — Explicitly Tests Anonymous Access

```java
@Test
@WithAnonymousUser
void anonymousAccountIsRedirected() throws Exception {
    mvc.perform(get("/account"))
        .andExpect(status().is3xxRedirection());
}
```

Useful if a test class or base class defaults to `@WithMockUser`; this annotation makes it explicit that the test case is anonymous.

### 7.3. `@WithUserDetails` — Loads a User from UserDetailsService

```java
@Test
@WithUserDetails(value = "alice")
void userFromConfiguredStoreCanAccessAccount()
        throws Exception {
    mvc.perform(get("/account"))
        .andExpect(status().isOk());
}
```

`@WithUserDetails` looks up the user via `UserDetailsService` in the test context, helping verify the principal and roles/authorities declared in the store. **It does not submit a password to the form-login authentication filter** and does not test real credential exchange.

If the project has multiple `UserDetailsService` beans, specify the bean according to your version's annotation API. For users that only exist after `@BeforeEach`, understand when the test listener creates the security context; do not assume the listener always runs after data setup.

### 7.4. Test Security Context and Request Authorization Are Two Different Concepts

`@WithMockUser` gives the test method a principal in the security context; it does not guarantee that MockMvc has attached the filter chain. When a security chain supports multiple authentication mechanisms, how the principal is initialized also affects the `Authentication`/principal type the controller sees.

If you want to test real form-login cookies/sessions or JWT token parsing, **do not** use mock annotations as proof of production authentication.

## 8. Request Post-Processors: Per-Request Principals

`spring-security-test` provides helpers (requires static import from the Servlet package):

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
```

### 8.1. `user()` — An Authenticated Request with UsernamePasswordAuthenticationToken

```java
mvc.perform(get("/account")
        .with(user("alice").roles("USER")))
    .andExpect(status().isOk());

mvc.perform(get("/admin/reports")
        .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());
```

`user("alice").roles("USER")` creates `ROLE_USER`. If a rule uses `hasAuthority("SCOPE_orders.read")`, do not substitute role USER for scope read; configure the exact authority:

```java
.with(user("alice").authorities(
    new SimpleGrantedAuthority("SCOPE_orders.read")))
```

This is still a mock `UsernamePasswordAuthenticationToken`, not a JWT. When an endpoint/controller genuinely requires a `Jwt` principal, use `jwt()`.

### 8.2. `authentication()` — Supplies a Custom Authentication

```java
Authentication principal =
    UsernamePasswordAuthenticationToken.authenticated(
        "alice", "N/A",
        List.of(new SimpleGrantedAuthority("ROLE_USER")));

mvc.perform(get("/account")
        .with(authentication(principal)))
    .andExpect(status().isOk());
```

Useful when testing a custom `Authentication`/authority mapping. Requires Spring Security filter/context integration so the mock request principal is used consistently.

### 8.3. `anonymous()` — Resets the Principal for a Specific Request

```java
mvc.perform(get("/account").with(anonymous()))
    .andExpect(status().is3xxRedirection());
```

If tests share a security context setup, this helper lets you designate a request as anonymous. However, avoid depending on state from previous tests: each test should be independent and not unintentionally share session/context state.

### 8.4. `httpBasic()` — Sends a Real Basic Authorization Header

```java
mvc.perform(get("/basic/secure")
        .with(httpBasic("alice", "wrong-password")))
    .andExpect(status().isUnauthorized());
```

`httpBasic(...)` creates a Basic header; if the security chain enables HTTP Basic and has a corresponding authentication provider, the request goes through the test configuration's real authentication process. Unlike `with(user())`, it **does not directly create an authenticated principal**.

The test snippet above is only meaningful if `/basic/secure` belongs to a chain with `httpBasic` enabled and invalid credentials are actually rejected by the provider. **The two-chain example in Section 6 does not enable Basic**; do not copy a Basic test there and treat a 401 as proof of password validation.

## 9. CSRF in MockMvc: Must Test Both Valid and Invalid Cases

CSRF protection is a Servlet security filter that typically blocks unsafe methods relying on browser auto-credentials. `CsrfFilter` can return 403 **before authorization**, so a test asserting only 403 cannot tell whether the rejection came from CSRF or a missing role.

### 9.1. Browser POST Missing Token — Must Be Rejected

```java
@Test
void sessionPostWithoutCsrfIsForbidden() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Alice\"}"))
        .andExpect(status().isForbidden());
}
```

This request has a mock user but lacks a CSRF token. With the browser chain enabling CSRF by default, 403 is expected; the controller should not be executed.

### 9.2. Browser POST with Token — Proceeds to Authorization

```java
@Test
void sessionPostWithCsrfReachesController() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Alice\"}"))
        .andExpect(status().isNoContent());
}
```

`with(csrf())` generates a test token matching the request/repository setup. It verifies CSRF filter acceptance, but **does not test the real token issuance lifecycle to the browser**, cookie settings, or whether the frontend extracts/sends the token properly.

The 204 test assumes a fixture controller returns 204 for a valid JSON body. If no controller exists, the request may return 404 even after passing CSRF; create a fixture instead of relaxing the security policy.

### 9.3. Invalid Token — Must Definitely Be Rejected

```java
@Test
void invalidCsrfTokenIsForbidden() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

Combine missing, valid, and invalid token cases to catch accidental `csrf().disable()` on the browser chain.

### 9.4. Token in Header Instead of Request Parameter

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .with(csrf().asHeader()))
    .andExpect(status().isNoContent());
```

Useful when an SPA frontend sends the CSRF token in a header; however, a cross-origin SPA's CORS allowlist must also allow the CSRF header during preflight. `csrf().asHeader()` does not test browser CORS logic or how the token is issued.

### 9.5. Why Must a Missing-Role Test Provide Valid CSRF?

For example, testing `POST /admin/settings` as a user with role USER:

```java
mvc.perform(post("/admin/settings")
        .with(user("alice").roles("USER"))
        .with(csrf()))
    .andExpect(status().isForbidden());
```

Without `with(csrf())`, the 403 might just be a CSRF failure, and the test would still pass **even if the authorization rule for USER were misconfigured**. A good security test must isolate the condition under test.

### 9.6. Stateless Bearer API Does Not Automatically Mean CSRF-Exempt

In the sample configuration, the API chain disables CSRF because the threat model assumes only Authorization Bearer headers are used and browser auto-sent credentials are not accepted. Therefore:

```java
mvc.perform(post("/api/orders")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.write")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"item\":\"book\"}"))
    .andExpect(status().isCreated());
```

can pass without `with(csrf())` if the controller returns 201. **That tests this specific API policy**, not proof that every REST/JSON API can disable CSRF. If an API accepts cookies or Basic credentials auto-sent by browsers, you must re-evaluate.

## 10. JWT and `jwt()`: Verifies Scopes Properly, Not Signatures

For Servlet OAuth2 Resource Server, the `jwt()` helper creates a `JwtAuthenticationToken` placed into the test request's security context. This is convenient for testing authority rules and controllers receiving a `Jwt` principal, but it **does not decode or verify a JWT string received from a client**.

### 10.1. Testing Read Scope

```java
@Test
void jwtWithReadScopeCanReadOwnedOrder() throws Exception {
    mvc.perform(get("/api/orders/order-a")
            .with(jwt()
                .jwt(builder -> builder.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isOk());
}
```

Requires an `order-a` fixture belonging to Alice and a proper controller/service ownership check.

### 10.2. Testing JWT Missing Authority

```java
@Test
void jwtWithoutReadScopeIsForbidden() throws Exception {
    mvc.perform(get("/api/orders/order-a")
            .with(jwt()
                .jwt(builder -> builder.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.write"))))
        .andExpect(status().isForbidden());
}
```

Here the test has an authenticated JWT principal, but only with write authority; the GET rule requires `SCOPE_orders.read`. Expect 403 before the service allows reading.

### 10.3. JWT Missing Token: Testing the Chain's Real Entry Point

```java
@Test
void anonymousApiGetsBearerChallenge() throws Exception {
    mvc.perform(get("/api/orders/order-a"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().exists("WWW-Authenticate"));
}
```

This test differs from `jwt()`: there is no mock principal, so the request enters the API chain and is handled by authorization/entry point. If you receive a 302 login redirect, the browser fallback may have matched the request before the API chain due to wrong `@Order`/matcher.

### 10.4. JWT "Invalid Signature" Must Send Token via Authorization Header

Do not use:

```java
// WRONG goal: jwt() does NOT verify the signature.
.with(jwt().jwt(builder -> builder.tokenValue("invalid")))
```

to claim that an invalid signature is rejected. The helper creates an authenticated JWT in the test context; `tokenValue` is mock metadata.

To test token verification, send:

```java
@Test
void malformedBearerHeaderIsRejected() throws Exception {
    mvc.perform(get("/api/orders/order-a")
            .header("Authorization", "Bearer not-a-valid-jwt"))
        .andExpect(status().isUnauthorized());
}
```

This test requires a real `JwtDecoder` or a test double that intentionally rejects tokens, with the OAuth2 Resource Server filter enabled and without `with(jwt())`. To test signature/issuer/audience/expiry, integrate real decoder/key material and token fixtures per your threat model; an always-accepting mock `JwtDecoder` makes the 401 test meaningless.

### 10.5. Public Endpoints Can Still Reject Malformed Tokens

```java
mvc.perform(get("/api/catalog/items"))
    .andExpect(status().isOk());

mvc.perform(get("/api/catalog/items")
        .header("Authorization", "Bearer invalid"))
    .andExpect(status().isUnauthorized());
```

In a standard Resource Server chain, the authentication filter may validate a sent Bearer token **before** `permitAll()` authorization. Thus "public" does not mean "skip credential verification when the client actively sends a token".

## 11. Authorization Matrix: Do Not Only Test Anonymous Access

A thorough test suite should include both allowed requests and requests rejected under **specific conditions**.

| Request | Principal | Expected per Sample | Layer Under Test |
|---|---|---|---|
| `GET /api/catalog/items` | Anonymous | 200 if handler exists | Public HTTP authorization + headers |
| `GET /api/orders/order-a` | Anonymous | 401 Bearer | API chain/entry point |
| `GET /api/orders/order-a` | JWT Alice, no read scope | 403 | HTTP scope authorization |
| `GET /api/orders/order-a` | JWT Alice, read scope | 200 | HTTP + ownership |
| `GET /api/orders/order-b` | JWT Alice, read scope | 404/403 per contract | Service/domain ownership |
| `POST /api/orders` | JWT Alice, write scope | 201 if handler succeeds | API permission, no browser CSRF |
| `DELETE /api/orders/order-a` | JWT Alice, no delete scope | 403 | HTTP method/path/scope |
| `GET /account` | Anonymous | 302 login | Browser form entry point |
| `GET /account` | User Alice | 200 | Browser authentication |
| `POST /account/profile` | Alice, missing CSRF | 403 | Browser CSRF |
| `POST /account/profile` | Alice, valid CSRF | 204 | CSRF pass + controller |
| `GET /admin/reports` | Alice USER | 403 | Browser role authorization |
| `GET /admin/reports` | Alice ADMIN | 200 if handler exists | Browser role + handler |
| `GET /assets/app.css` | Anonymous | 200 + nosniff if fixture exists | Public static through chain |

This is the **expected matrix for the lesson's configuration**, not a guarantee that every application returns these exact statuses. Entry points, exception handlers, controller fixtures, CORS, and custom filters can alter results. Most importantly, tests must clearly pinpoint **which security layer is being observed**.

### 11.1. A 403 Status Can Be "Right Result, Wrong Reason"

If a test sends an admin POST without a CSRF token, the 403 might come from CSRF rather than roles. If an admin GET uses a mock JWT in a form-login browser chain, the authentication type may not match production. Eliminate confounding factors before concluding a rule works as intended.

### 11.2. Do Not Test Functionality Against Non-Existent Routes and Expect 200

A public GET with `permitAll` can still return 404 when the resource/controller has not been declared. That does not prove security blocked it; to assert 200, create a handler or static fixture.

### 11.3. Negative Tests Have High Security Value

Testing only Alice's JWT with scope reading Alice's order will not catch a missing ownership check. Test Alice reading Bob's order, tokens with wrong scopes, wrong HTTP methods, and similar URL prefixes. Add cross-tenant boundaries if data is multi-tenant.

## 12. Browser Session, Form Login, and Logout in MockMvc

### 12.1. `@WithMockUser` Is Not Form Login

`@WithMockUser` or `with(user())` creates a test principal to skip credential submission, which is very convenient for authorization/CSRF. But they **do not** verify:

- `PasswordEncoder` or `AuthenticationProvider`.
- Whether form login POST `/login` accepts the correct password.
- Session fixation protection or session migration.
- Cookie `Secure`/`HttpOnly`/`SameSite` over real HTTP.
- Post-login redirects, saved requests, or logout invalidation end-to-end.

To test those, you need a real form POST request, an appropriate authentication provider, and sometimes HTTP container/browser integration.

### 12.2. Form Login with Real POST and CSRF in MockMvc

For example, when the app uses default form-login and `UserDetailsService` has user `alice` with a matching encoded password:

```java
@Test
void realFormLoginCreatesAuthenticatedSession()
        throws Exception {
    MvcResult result = mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "correct-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session = (MockHttpSession)
        result.getRequest().getSession(false);

    assertNotNull(session);
}
```

Imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;
import static org.junit.jupiter.api.Assertions.assertNotNull;
```

This tests **when the real test user store contains that user/password** and session-based security context persistence is enabled. If the app uses a custom `loginProcessingUrl`, success handler, or different security context repository, adjust the endpoint/assertions; a 302 can also come from a failure handler, so verify `Location`/authentication outcome per contract.

### 12.3. Using the Session for Subsequent Requests

```java
mvc.perform(get("/account").session(session))
    .andExpect(status().isOk());
```

Here `session` is the `MockHttpSession` obtained from the successful login step. When testing a login→private-request flow, ensure sessions are not shared across different tests; each test should create its own session or have an explicit lifecycle.

### 12.4. Logout Requires Testing State Change

With form login/session, logout typically requires POST and CSRF when CSRF is enabled:

```java
mvc.perform(post("/logout")
        .session(session)
        .with(csrf()))
    .andExpect(status().is3xxRedirection());
```

Depending on the logout success handler and how `SecurityContext` is stored, verify that the session is invalidated or a subsequent private request is no longer authenticated. A single redirect alone does not prove the session was invalidated if other credentials remain.

### 12.5. `@WithUserDetails` Does Not Test Passwords

Many people use `@WithUserDetails("alice")` and then claim form login works. In reality, the annotation loads the principal into the test `SecurityContext` and does not send `username/password` through the filter. To test real login, use a form POST, not mock authentication.

## 13. CORS Preflight and Actual Requests: Test Both

Browsers may preflight an API request carrying an Authorization header:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

The API CORS filter must process OPTIONS early enough not to require Bearer/CSRF on preflight. With the configuration in Section 6:

```java
@Test
void allowedPreflightCanSucceedWithoutBearer()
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

If preflight returns 401/302, check chain selection and CORS filter/source. **Do not** fix it by excluding all OPTIONS requests from the Spring Security chain, as that may bypass the CORS filter itself.

### 13.1. Unknown Origins Must Be Rejected

```java
@Test
void untrustedPreflightIsNotAllowed()
        throws Exception {
    mvc.perform(options("/api/orders")
            .header("Origin", "https://untrusted.example")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "authorization"))
        .andExpect(status().isForbidden());
}
```

Status 403 is the typical Spring CORS behavior with the sample source; if you swap the CORS processor/gateway, the status may differ. The **security invariant** is that an untrusted origin must not be granted `Access-Control-Allow-Origin` per policy.

### 13.2. Preflight OK Does Not Mean POST Is Allowed

```java
mvc.perform(post("/api/orders")
        .header("Origin", "https://client.example.com")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"item\":\"book\"}"))
    .andExpect(status().isForbidden());
```

The earlier preflight may return OK, yet the actual POST still requires `SCOPE_orders.write`. CORS is a browser origin policy, not authentication/authorization.

### 13.3. Cookie/Credentials CORS Differs from the Sample Bearer API

If a cross-origin API uses session cookies, CORS needs an origin allowlist and proper credentials mode (never wildcard `*` with credentials). Unsafe requests **still** need CSRF per the threat model. MockMvc only checks backend response headers and does not run a browser CORS engine; browser tests are needed to verify cookie `SameSite`, credentials mode, and real preflight/actual behavior.
## 14. Testing Security Headers: A 200 Response Is Not Enough

Spring Security Servlet typically uses `HeaderWriterFilter` to add security headers before the response commits. `X-Content-Type-Options` and cache-related headers usually have sensible defaults, CSP is an application policy you must actively design, and HSTS ties into the HTTPS scheme and header writer configuration.

### 14.1. Public Login Pages Still Need CSP/nosniff

```java
@Test
void publicLoginStillHasBrowserSecurityHeaders()
        throws Exception {
    mvc.perform(get("/login"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().string(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; " +
            "base-uri 'self'; frame-ancestors 'none'"));
}
```

This expectation assumes `GET /login` returns a 200 response (either Spring Security's generated login page or a fixture) and the CSP from Section 6. `permitAll()` does not strip security headers. If static/login URLs are in `web.ignoring()` or do not match the chain, that chain's header writer will not run for those URLs.

### 14.2. Comparing Secure and Insecure Requests

```java
@Test
void secureRequestCanReceiveHsts() throws Exception {
    mvc.perform(get("/login").secure(true))
        .andExpect(status().isOk())
        .andExpect(header().exists(
            "Strict-Transport-Security"));
}

@Test
void insecureMockRequestNormallyDoesNotHaveHsts()
        throws Exception {
    mvc.perform(get("/login").secure(false))
        .andExpect(status().isOk())
        .andExpect(header().doesNotExist(
            "Strict-Transport-Security"));
}
```

`.secure(true)` only toggles the secure flag on `MockHttpServletRequest`; it **does not** create real HTTPS, verify TLS termination, forwarded headers, or browser HSTS caching. An edge proxy might add HSTS itself even when MockMvc HTTP does not. Verify the final response from the public HTTPS host.

### 14.3. Headers on CSRF 403 and Private Responses

```java
@Test
void csrfDeniedResponseCanKeepConfiguredCsp()
        throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER")))
        .andExpect(status().isForbidden())
        .andExpect(header().exists(
            "Content-Security-Policy"));
}

@Test
void privateAccountResponseHasCachePolicy()
        throws Exception {
    mvc.perform(get("/account")
            .with(user("alice").roles("USER")))
        .andExpect(status().isOk())
        .andExpect(header().exists("Cache-Control"));
}
```

Header presence alone does not prove the protective value is appropriate. Private HTML usually needs a conservative cache policy, whereas content-hashed CSS/JS can use long-term caching. Do not disable cache-control app-wide just to cache static assets longer; differentiate policies by resource.

If a 400/403 response is produced by a gateway/container/firewall **before the security header writer**, the chain's headers may be absent. An HTML document's CSP governs subresources, whereas CSP on a JSON 403 is neither authorization nor a substitute for CSRF.

## 15. Object Authorization: Test IDOR/BOLA Even When HTTP Scope Is Correct

A JWT with `SCOPE_orders.read` allows calling the `GET /api/orders/**` group, but does not automatically grant Alice permission to read Bob's order. Ownership must be checked in the service and repository.

Illustrative controller:

```java
@RestController
class OrderController {

    private final OwnedOrderService service;

    OrderController(OwnedOrderService service) {
        this.service = service;
    }

    @GetMapping("/api/orders/{orderId}")
    OrderDto read(
            @PathVariable String orderId,
            Authentication authentication) {

        return service.readOwned(orderId,
            authentication.getName());
    }
}
```

Service restricting principal and query:

```java
@Service
class OwnedOrderService {

    private final OrderRepository repository;

    OwnedOrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.read') " +
        "and authentication.name == #subject")
    OrderDto readOwned(
            String orderId,
            @P("subject") String subject) {
        return repository
            .findByIdAndOwnerSubject(orderId, subject)
            .map(OrderDto::from)
            .orElseThrow(() ->
                new ResponseStatusException(
                    HttpStatus.NOT_FOUND));
    }
}
```

`OrderRepository`, `OrderRecord`, and `OrderDto` are domain fixtures to implement; method security must be enabled and calls must pass through the Spring-managed proxy. Internal `this.readOwned(...)` calls may bypass the interceptor; the query owner predicate remains an essential data protection layer.

### 15.1. Mandatory Positive and Negative Cases

```java
@Test
void aliceCanReadHerOwnOrder() throws Exception {
    mvc.perform(get("/api/orders/order-a")
            .with(jwt().jwt(j -> j.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value("order-a"));
}

@Test
void aliceCannotReadBobsOrder() throws Exception {
    mvc.perform(get("/api/orders/order-b")
            .with(jwt().jwt(j -> j.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isNotFound());
}
```

Expecting 404 is this example's contract when the service searches for orders **scoped to the user**; other APIs may use 403. Never return Bob's fields to Alice. Test data must define `order-a` belonging to Alice and `order-b` belonging to Bob.

### 15.2. Spoofed Headers Cannot Replace the Authenticated Principal

```java
@Test
void forgedUserHeaderDoesNotChangePrincipal()
        throws Exception {
    mvc.perform(get("/api/orders/order-b")
            .header("X-User-Id", "bob")
            .with(jwt().jwt(j -> j.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isNotFound());
}
```

This test proves the controller/service does not trust a client-supplied header. However, it **does not verify whether the gateway sanitizes `X-User-Id` or whether the backend can be reached directly**; separate ingress tests are needed for the trust boundary.

## 16. `@WebMvcTest`: Slice Tests Must Intentionally Select Security Config

Slice tests suit controller mapping, input validation, and HTTP authorization, but only load the MVC layer. They do not guarantee importing all application services, method security, or databases.

Skeleton:

```java
@WebMvcTest(OrderController.class)
@Import({
    ServletSecurityConfig.class,
    OrderControllerSliceTest.SliceBeans.class
})
class OrderControllerSliceTest {

    @Autowired MockMvc mvc;
    @Autowired OwnedOrderService service;

    @Test
    void missingScopeIs403BeforeService() throws Exception {
        mvc.perform(get("/api/orders/order-a")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_orders.write"))))
            .andExpect(status().isForbidden());

        verifyNoInteractions(service);
    }

    @TestConfiguration
    static class SliceBeans {
        @Bean
        OwnedOrderService orderService() {
            return Mockito.mock(OwnedOrderService.class);
        }

        @Bean
        JwtDecoder jwtDecoder() {
            // Test fixture only, do not use in production.
            return token -> {
                throw new BadJwtException(
                    "JWT verification not exercised in this slice");
            };
        }
    }
}
```

Suggested imports:

```java
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.mockito.Mockito;
import static org.mockito.Mockito.verifyNoInteractions;
```

**Intentional limitation:** mocking the service makes `verifyNoInteractions` useful to prove the HTTP rule rejects **before the controller**. But this test **does not prove the owner query or method security in the real service**. Across different Spring Boot/Spring Framework versions, test bean mocking may use `@MockBean` or `@MockitoBean`; here a test bean factory illustrates how dependencies are supplied.

The slice must have the right security config and `JwtDecoder` for the context to start; if you do not import production config, Boot may apply a different default chain and make assertions misleading.

## 17. `standaloneSetup(...)`: Only Tests the Controller Unless Security Is Attached

A standalone `MockMvc`:

```java
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(new SimpleController())
    .build();
```

does not create a `WebApplicationContext`, security beans, or `FilterChainProxy` like a full context. A private route returning 200 in this setup may only prove that **the controller returns 200 without passing through Spring Security**.

You can explicitly attach a properly constructed `FilterChainProxy` to the standalone builder:

```java
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(controller)
    .apply(springSecurity(filterChainProxy))
    .build();
```

However, ensuring the filter chain, authentication components, security context repository, and Method Security are compatible with the test setup is non-trivial. When the goal is integrating Servlet security with MVC, prefer `webAppContextSetup(context).apply(springSecurity())` or `@AutoConfigureMockMvc`.

### 17.1. Do Not Attach Duplicate Filters

If Boot already auto-registers filters into MockMvc, do not add another `FilterChainProxy` to the same builder just "to be sure". Double invocation can cause duplicate logs, repeated CSRF processing, header/session side effects, and hard-to-diagnose errors.

## 18. Custom Principals and `@WithSecurityContext`

For tenant-aware principals or specialized authorities, you can create a custom test annotation via `@WithSecurityContext`. Example in test sources:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@WithSecurityContext(factory = WithTenantUserFactory.class)
@interface WithTenantUser {
    String username() default "alice";
    String tenant() default "tenant-a";
}

record TenantPrincipal(String username, String tenant)
        implements java.security.Principal {
    @Override
    public String getName() {
        return username;
    }
}

public class WithTenantUserFactory
        implements WithSecurityContextFactory<WithTenantUser> {

    @Override
    public SecurityContext createSecurityContext(
            WithTenantUser user) {

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();

        var authorities = List.of(
            new SimpleGrantedAuthority("ROLE_USER"));

        var principal = new TenantPrincipal(
            user.username(), user.tenant());

        context.setAuthentication(
            UsernamePasswordAuthenticationToken.authenticated(
                principal, "N/A", authorities));
        return context;
    }
}
```

Imports:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;
import java.util.List;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContext;
import org.springframework.security.test.context.support.WithSecurityContextFactory;
```

Usage:

```java
@Test
@WithTenantUser(username = "alice", tenant = "tenant-a")
void tenantMethodAuthorizationUsesTrustedPrincipal() {
    // Invoke Spring-managed service or security-integrated MockMvc.
}
```

This is a **mock principal** and does not verify JWT signatures or production tenant membership. If a controller requires a `Jwt` principal, `with(jwt())` matches the authentication type more closely than a factory creating `UsernamePasswordAuthenticationToken`.

**Java code note:** Extract `WithTenantUserFactory` into a public top-level class in `WithTenantUserFactory.java`, or adjust visibility/nesting appropriately; the snippet above illustrates the related types, and multiple public top-level types should not reside in a single file. The factory must be instantiable by Spring Security Test and have an appropriate constructor.
## 19. Session and SecurityContext Persistence in MockMvc

MockMvc provides `MockHttpSession` to test multiple requests sharing the same session, which is useful for browser form login. Do not use `@WithMockUser` to claim you tested passwords, cookies, or session fixation: it creates a principal in the test context and **does not** pass through the real login filter.

### 19.1. Login Then Access a Private Page

```java
MvcResult login = mvc.perform(post("/login")
        .param("username", "alice")
        .param("password", "correct-password")
        .with(csrf()))
    .andExpect(status().is3xxRedirection())
    .andReturn();

MockHttpSession authenticatedSession =
    (MockHttpSession) login.getRequest().getSession(false);
assertNotNull(authenticatedSession);

mvc.perform(get("/account")
        .session(authenticatedSession))
    .andExpect(status().isOk());
```

The test requires a proper `UserDetailsService`, `PasswordEncoder`, user/password fixtures, and form-login configuration. **A 302 does not automatically mean login succeeded**: a failure handler can also redirect. Check `Location`, security context, and access in the subsequent request.

If the application uses session fixation protection, the session ID may change after login; always retrieve the session from the post-login request/response rather than assuming the initial session remains valid.

### 19.2. Logout Is More Than a Redirect

```java
mvc.perform(post("/logout")
        .session(authenticatedSession)
        .with(csrf()))
    .andExpect(status().is3xxRedirection());
```

Afterward, verify session invalidation or that a new request is no longer authenticated. Once `MockHttpSession` is invalidated, do not reuse it arbitrarily; simulate a fresh request with cookies/session matching real behavior.

### 19.3. MockMvc Has Limitations with Cookies and Stateless APIs

MockMvc can check `Set-Cookie` and session state at a mock level, but browser cookie `Secure`/`HttpOnly`/`SameSite`, TLS termination, distributed session stores, and timeout timing require real HTTP/browser integration. For a `SessionCreationPolicy.STATELESS` API, Spring Security does not use `HttpSession` to load/store `SecurityContext` under that policy; controllers or other components might still create a session. If strict statelessness is required, inspect cookies and session traces end-to-end.

## 20. Servlet Async: `asyncDispatch(...)` and Context

Spring MVC supports `Callable`/`DeferredResult`/Servlet async. A sample controller:

```java
@RestController
class AsyncReportController {
    @GetMapping("/reports/slow")
    Callable<ResponseEntity<String>> slow() {
        return () -> ResponseEntity.ok("ready");
    }
}
```

Test:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void authenticatedAsyncResponseCompletes()
        throws Exception {
    MvcResult started = mvc.perform(get("/reports/slow"))
        .andExpect(request().asyncStarted())
        .andReturn();

    mvc.perform(asyncDispatch(started))
        .andExpect(status().isOk())
        .andExpect(content().string("ready"))
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"));
}
```

Related imports:

```java
import java.util.concurrent.Callable;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.servlet.MvcResult;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.request;
```

Spring Security integrates `SecurityContext` propagation to MVC-managed `Callable` via components like `WebAsyncManagerIntegrationFilter`. However, it does not automatically guarantee context propagation to arbitrary `CompletableFuture`, thread pools, or application `DeferredResult` producers; use `DelegatingSecurityContextExecutor` when needed and verify cleanup.

**Limitation:** MockMvc's `asyncDispatch(...)` does not verify exact Servlet container filter registration for `ASYNC`, `ERROR`, and `FORWARD`. If an async dispatch changes the target to `/admin/**`, verify authorization with a real Servlet container test rather than blanket-permitting all ASYNC requests.

## 21. HTTP Firewall, Path Encoding, and `web.ignoring`

The HTTP firewall sits at the boundary between Servlet request parsing and the security filters inside `FilterChainProxy`. You can test `StrictHttpFirewall` decisions in isolation:

```java
@Test
void strictFirewallRejectsSemicolonPath() {
    StrictHttpFirewall firewall = new StrictHttpFirewall();
    MockHttpServletRequest request =
        new MockHttpServletRequest(
            "GET", "/api/orders;role=admin");

    request.setServletPath("/api/orders;role=admin");

    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(request));
}
```

Imports: `MockHttpServletRequest` from `org.springframework.mock.web`; `StrictHttpFirewall` and `RequestRejectedException` from `org.springframework.security.web.firewall`; `assertThrows` from JUnit.

This test checks the firewall with a **mock path** and does not simulate full raw percent-encoding, double decoding, gateway rewrites, and Servlet container normalization. HTTP server/staging tests are needed to ensure encoded slashes, semicolons, double slashes, and path traversal are not interpreted differently across layers.

### 21.1. `permitAll()` Differs from Bypassing the Security Chain

If `GET /assets/app.css` uses `permitAll("/assets/**")` in the browser chain, header writers can still emit nosniff/HSTS/CSP per policy. If you use `web.ignoring("/assets/**")`, the security filters in the chain do not run; headers added by a CDN/proxy might still appear, but they do not prove Spring Security's header writer ran.

Therefore, asserting **200** on a static asset is not enough. Check filter coverage, headers, and request path boundaries (`/assets/**` must not match `/assets2/**`).

### 21.2. ERROR and FORWARD Dispatches Can Switch Chains

An API 404 may be dispatched by the Servlet container to `/error`, causing the browser fallback chain to catch the request and return a 302 login redirect. A FORWARD from a public URL to `/admin/**` must not bypass target authorization. MockMvc can simulate dispatcher types, but only tests on a real container verify Servlet security filter registration in those phases.

## 22. Test Failure Troubleshooting Table

| Symptom | Primary Suspect | Distinguishing Check |
|---|---|---|
| Anonymous private API returns 200 | MockMvc does not attach Spring Security filters | Check `@AutoConfigureMockMvc(addFilters)` or `springSecurity()` |
| `@WithMockUser` present but controller sees null JWT | Mock principal is not a `Jwt` | Use `with(jwt())` |
| JWT signature test passes with `jwt()` | Helper bypasses decoder | Send Bearer header with real decoder |
| Browser POST returns 403 | Missing/invalid CSRF | Compare `with(csrf())` vs. invalid token |
| USER role POST returns 403 even with broken role rule | CSRF blocks before authorization | Supply valid CSRF before testing role |
| JWT API POST fails with CSRF 403 | API path may be caught by browser fallback | Check `@Order`/`securityMatcher` |
| Anonymous API gets 302 login | Browser entry point mistakenly handles API | Check chain selection |
| CORS preflight OPTIONS returns 401 | Wrong CORS source/order/chain | OPTIONS with Origin and requested headers |
| Preflight 200 but browser still reports CORS error | Actual response/credentials mode/gateway differs | DevTools and gateway logs |
| Login POST returns 302 but session is unauthenticated | Failure redirect or different session policy | Check `Location` and post-login session |
| HSTS missing in MockMvc | Request not secure or different writer policy | Test `secure(true)` and real HTTPS |
| CSP missing on HTML | Header writer didn't run or CSP not enabled | Check chain and document response |
| `@WebMvcTest` fails to load | Missing service/JwtDecoder beans | Check slice imports and beans |
| Standalone MockMvc returns 200 for admin | No filter chain attached | Use full context with security |
| User A can read order B | Service lacks owner/tenant check | Cross-user negative test |
| Final async response returns 302/401 | Context propagation or redispatch matcher | MockMvc async + server integration |
| MockMvc passes but gateway URL fails | URL normalization/forwarded headers differ | Real HTTP request through ingress |

### 22.1. Controlled Logging

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security.web.csrf=DEBUG
logging.level.org.springframework.security.web.access=DEBUG
logging.level.org.springframework.security.web.authentication=DEBUG
logging.level.org.springframework.test.web.servlet=DEBUG
```

Do not log raw JWTs, cookies, CSRF tokens, passwords, or sensitive user data; logger names/detail levels vary by Spring Security version. TRACE should only be enabled briefly in appropriate environments.

### 22.2. Six Steps to Isolate Issues

1. Does MockMvc have security filters attached?
2. What path/method/Origin/credentials/CSRF does the request actually carry?
3. Which chain is selected by `@Order`/matcher?
4. Which filter stops the request: CORS, CSRF, authentication, authorization, or firewall?
5. Do the handler/service/test fixtures exist and properly enforce business owner checks?
6. Do the status/headers/side effects prove **the exact policy under test**; are supplemental server/gateway/browser tests needed?

## 23. Designing a Low-False-Positive Test Suite

Each test should target **one primary policy** while keeping other preconditions valid. For instance, to test a missing role on a browser POST, send valid CSRF; to test ownership, use a JWT with sufficient scope; to test an invalid JWT, **do not** use `with(jwt())`.

Name tests after the request/principal/outcome, such as `aliceCannotReadBobsOrder` or `untrustedOriginIsRejected`, rather than just `testSecurity()`.

| Scope | Positive Test | Negative Test |
|---|---|---|
| Authentication | Valid credentials through auth filter | Missing/bad JWT/password |
| HTTP authorization | Valid scope/role | Missing scope/role, wrong method/path |
| Object authorization | User reads owned resource | User reads another user's/tenant's resource |
| CSRF browser | Valid token | Missing/invalid token |
| CORS | Allowlisted Origin/method/header | Unknown Origin/method/header |
| Headers | Nosniff/CSP/HSTS per policy | Missing header due to wrong chain/edge |
| Browser session | Login + private request | Logout + lost access |
| Chain selection | API 401, browser 302 properly | API redirected by browser chain |
| Static/fallback | Public asset has headers | Private/near-prefix not public |
| Async/dispatch | Async succeeds | Lost context, FORWARD/ERROR bypass |
| Proxy trust | Trusted identity and scheme | Spoofed headers/direct backend |

Keep data fixtures and mock resets independent across tests. If mocking the service, do not claim the test verifies the SQL owner predicate. If expected status is 200 but no controller/static file exists, 404 is not a Spring Security failure. Avoid overusing `@DirtiesContext` when resetting data/mocks suffices.

**Evidence matters more than status codes:** a CSRF 403 must not mutate data, a scope 403 must not invoke the use case, an owner denial must not leak another user's fields, an unknown CORS origin must not receive allow-origin, and logout must drop authentication on subsequent requests.

## 24. When Must You Leave MockMvc for HTTP/Browser Integration?

MockMvc alone cannot adequately verify the following:

- Raw URL encoding, HTTP parsers, reverse proxy rewrites, and Servlet container routing.
- `ERROR`/`FORWARD`/`ASYNC` filter dispatcher registrations.
- TLS termination, trusted forwarded headers, host/scheme redirects.
- Cookie `Secure`/`HttpOnly`/`SameSite`, multi-node session stores, production session fixation.
- HSTS over public HTTPS origins and browser-enforced CSP/CORS.
- CDN cache hit/miss, private data cache policies, edge-generated error headers.
- JWT issuer/audience/expiry/signature with real keys/JWKS or controlled signing fixtures.
- Network policies preventing direct backend access bypassing the gateway.

HTTP integration can use:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ServletHttpIntegrationTest {
    // TestRestTemplate or corresponding HTTP client
    // sending requests through a real embedded Servlet container.
}
```

If you need to test the gateway/CDN, send requests to the public staging URL, not just the random-port backend.

```bash
# Omit -L; inspect the initial status/redirect:
curl -i https://app.example.com/api/orders/42

# Preflight without Bearer:
curl -i -X OPTIONS https://app.example.com/api/orders \
  -H 'Origin: https://client.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'

# HTTPS CSP/HSTS response:
curl -sS -D - -o /dev/null https://app.example.com/login
```

URLs are illustrative only. Do not put real tokens/cookies/passwords into logs or public output. Curl does not execute browser CORS/CSP policies; complement with DevTools or browser E2E tests.

## 25. Practice Exercises

### Exercise A — Tests With and Without Filters

Create `@SpringBootTest + @AutoConfigureMockMvc` for a private `GET /account`. In a separate test context try `addFilters=false`, and explain why the controller returning 200 does not prove authorization.

### Exercise B — Comparing Principal Types

Test `@WithMockUser`, `with(user())`, and `@WithUserDetails` on a browser endpoint and `with(jwt())` on a Resource Server endpoint. Record the `Authentication` type, principal, and authorities.

### Exercise C — The CSRF Trio

Keep user/payload identical: POST missing CSRF, with valid CSRF, and with invalid CSRF. Verify only the valid request reaches the handler.

### Exercise D — Missing Role vs. Missing CSRF

For `POST /admin/settings` requiring ADMIN and CSRF: USER + valid CSRF must return 403 role; ADMIN + missing CSRF must return 403 CSRF; ADMIN + valid CSRF may enter the handler.

### Exercise E — Mock JWT and Real Decoder

Test anonymous 401, missing scope 403, and sufficient scope proceeding using `jwt()`. Then send an invalid JWT string in the Authorization header to a real decoder/configured test decoder to verify signature rejection.

### Exercise F — Preflight and Actual POST

Allowlisted Origin OPTIONS succeeds; unknown Origin is blocked. POST from an allowlisted Origin lacking write scope still returns 403.

### Exercise G — CSP/HSTS/Static

Verify public `/login` has CSP/nosniff, private account has cache headers, and `secure(true)` has HSTS. Cross-check against a public HTTPS staging response.

### Exercise H — IDOR

Alice and Bob have distinct orders. Alice has read scope but must not read Bob's order. Intentionally remove the owner predicate in a test branch to prove the negative test catches the bug.

### Exercise I — Slice vs. Full Context

Compare a `@WebMvcTest` using a mocked service against `@SpringBootTest` with service/repository fixtures. Point out which test proves HTTP scope and which proves real ownership.

### Exercise J — Form Login/Session/Logout

POST login with valid CSRF, use the session to access a private resource, POST logout with CSRF, and verify access is revoked. Compare against `@WithMockUser`.

### Exercise K — Async and Dispatcher Registration

Test a `Callable` with `asyncStarted()`/`asyncDispatch()`; use an embedded Servlet container to verify `ERROR`/`FORWARD`/`ASYNC` filter registration.

### Exercise L — Regression Matrix

Every policy must have at least one positive and one negative test. Include cases where an API is caught by browser fallback redirect and where an identity header is spoofed.

## 26. Self-Check Questions

**1. Does the `spring-security-test` dependency automatically ensure every MockMvc runs the security filter chain?**  
No; it requires filter auto-configuration or `.apply(springSecurity())` as appropriate.

**2. Is `@AutoConfigureMockMvc(addFilters=false)` suitable for testing HTTP authorization?**  
No. It omits Servlet filters from the MockMvc setup.

**3. What authority does `@WithMockUser(roles="ADMIN")` generate?**  
Typically `ROLE_ADMIN`, not `SCOPE_admin`.

**4. Does `jwt()` verify a real JWT signature?**  
No, it constructs a mock authentication.

**5. Does `permitAll()` guarantee a malformed Bearer token will not be checked?**  
No. The authentication filter may reject it before authorization runs.

**6. Why does a USER-role POST without CSRF not prove the role rule works?**  
Because the CSRF filter can return 403 before authorization.

**7. Must a preflight OPTIONS request include a Bearer token?**  
Normally no; the CORS filter should handle it before auth.

**8. Does `secure(true)` prove production HTTPS is configured properly?**  
No, it only simulates the secure flag.

**9. Does a slice test with a mocked service test the real ownership query?**  
No. It requires service/repository integration fixtures.

**10. Does `@WithUserDetails` send username/password through the login filter?**  
No, it only loads the principal into the test context.

**11. What does `webAppContextSetup(...).apply(springSecurity())` solve?**  
It integrates the security chain/test support into a MockMvc manually built from `WebApplicationContext`.

**12. Does a MockMvc encoded path test replace real gateway/container testing?**  
No, path normalization can differ across layers.

**13. Can Servlet `MockMvc` be used to test a WebFlux `SecurityWebFilterChain`?**  
No. WebFlux uses `WebTestClient` and reactive security test support.

## 27. Architectural Takeaways

- **Spring Security Test provides test helpers; MockMvc must actually attach the security filter chain** to test Servlet HTTP protection.
- **Mocking principals differs from testing real credentials.** `@WithMockUser`, `user()`, and `jwt()` are useful for authorization but do not replace password/JWT decoder integration.
- **Test CSRF with three cases—missing, invalid, and valid;** always provide valid CSRF when testing roles on unsafe browser methods.
- **JWT APIs and browser form logins have different entry points:** 401 Bearer challenge vs. 302 redirect; the same 403 status can come from CSRF, CORS, scope, or ownership.
- **CORS preflight does not authorize actual POST requests**, and CORS does not replace CSRF.
- **CSP/nosniff/HSTS/cache must be tested per response type**; MockMvc's secure flag does not replace edge/browser HTTPS checks.
- **A JWT with the right scope can still suffer from IDOR** if the service fails to check owner/tenant; negative cross-user tests are mandatory.
- **Slice, full-context, standalone, and real HTTP tests have different scopes.** Never call a test "security integration" if filters are not running.
- **MockMvc does not fully test proxies, TLS, browsers, Servlet dispatcher mappings, or raw HTTP URL normalization**; add infrastructure tests at high-risk boundaries.
- **A strong test suite maintains a clear positive + negative matrix**, avoiding bare status assertions that fail to verify which policy blocked the request.
