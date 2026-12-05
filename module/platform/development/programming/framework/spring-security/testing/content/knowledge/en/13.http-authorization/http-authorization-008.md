# Multiple SecurityFilterChains and Chain Selection with securityMatcher

## 1. Why Does an Application Need Multiple Filter Chains?

An application may serve multiple request groups with different authentication and protection requirements:

- APIs for mobile apps or service-to-service calls use Bearer JWTs, are stateless, and do not use sessions.
- A Web UI uses session cookies and form login.
- Operational endpoints such as health/info have their own access policy.

Combining all of them into a single `SecurityFilterChain` makes configuration error-prone: API calls might accidentally receive web login redirects; web pages might get stateless policies; and CSRF, CORS, sessions, and entry points may not suit every request group.

Spring Security allows declaring multiple `SecurityFilterChain` beans. Each request selects **the first chain whose matcher matches** according to chain order. Inside the selected chain, authorization matchers are evaluated in order to decide whether the request is allowed.

In the **SPRING_SECURITY_TESTING** module, learners use `spring-security-test`, `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC principals to verify authentication, authorization, and HTTP protections. This lesson helps you design, select, and test multiple chains without confusing the two matcher levels.

After this lesson, you will be able to:

- Distinguish `securityMatcher` from `requestMatchers`/`pathMatchers`.
- Understand the role of `@Order` and the first-matching-chain principle.
- Separate a Bearer-token API and a session/form-login web UI into distinct chains.
- Design a final chain to protect requests outside specialized areas.
- Verify sessions, CSRF, CORS, authentication entry points, and fallbacks per chain.
- Write tests proving requests enter the right chain and unexpected requests remain protected.

## 2. Two Selection Levels: Chain First, Authorization Second

There are two separate questions:

| Level | API | Role | Result |
| --- | --- | --- | --- |
| Select filter chain | `HttpSecurity.securityMatcher(...)` or `ServerHttpSecurity.securityMatcher(...)` | Selects the filter/security configuration handling the request | One `SecurityFilterChain` or `SecurityWebFilterChain` |
| Select authorization rule | `authorizeHttpRequests(...).requestMatchers(...)` or `authorizeExchange(...).pathMatchers(...)` | Selects the permission policy inside the chosen chain | `permitAll`, `authenticated`, `hasRole`, `denyAll`, etc. |

Example:

```java
http
    .securityMatcher("/api/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers(HttpMethod.GET, "/api/orders/**")
            .hasAuthority("SCOPE_orders.read")
        .requestMatchers("/api/admin/**")
            .hasRole("ADMIN")
        .anyRequest().denyAll());
```

`securityMatcher("/api/**")` limits the chain to requests in the API area. The two `requestMatchers` rules inside only take effect **after the request has entered this chain**.

If a `/web/profile` request does not match `securityMatcher("/api/**")`, the `requestMatchers` rules inside the API chain are never evaluated. The request continues to be tested against subsequent chains in order.

## 3. FilterChainProxy Selects the First Matching Chain

Spring Security registers a `FilterChainProxy` as the entry point for filter chains. Conceptually, chain selection works as follows:

```mermaid
flowchart TD
    A[HTTP request] --> B{Chain @Order 1 matcher matches?}
    B -- Yes --> C[Select chain 1]
    B -- No --> D{Chain @Order 2 matcher matches?}
    D -- Yes --> E[Select chain 2]
    D -- No --> F{Next chain matches?}
    F -- Yes --> G[Select first matching chain]
    F -- No --> H[No chain handles the request]
    C --> I[Run filters of selected chain]
    E --> I
    G --> I
    I --> J[Authorization rules inside chain]
```

**Only the first matching chain is used for that request.** Subsequent chains do not continue running to add filters or permissions. Therefore, chain ordering differs from rule ordering inside `authorizeHttpRequests`.

### Role of `@Order`

`@Order` or corresponding bean ordering determines which chain is evaluated first. Lower order values take precedence. For example:

```java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    // ...
}

@Bean
@Order(2)
SecurityFilterChain webChain(HttpSecurity http) throws Exception {
    // ...
}
```

The API chain is evaluated before the web chain. If you place a catch-all chain with a default matcher covering all requests at `@Order(1)`, specialized chains at higher order numbers may never be selected.

## 4. Designing an API Chain and a Web Chain

Suppose an application has two areas:

| Area | Authentication | Session | CSRF | Anonymous |
| --- | --- | --- | --- | --- |
| `/api/**` | OAuth2 Resource Server JWT | Stateless | May be disabled if using Bearer tokens only, without cookies | Returns 401 via Bearer entry point |
| `/web/**` | Form login | Session | Enabled for state-changing requests | Redirects to login page |

An illustrative Servlet configuration:

```java
@Configuration
class MultiChainSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        return http
            // Include the default form-login page and processing endpoint.
            .securityMatcher("/web/**", "/login")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/web/assets/**").permitAll()
                .requestMatchers("/web/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

This is an example of **security partitioning**, not a complete configuration for every application. You still need the corresponding controllers/login page and required `JwtDecoder` beans. `fallbackChain` declares no `securityMatcher`, so it catches remaining requests not handled by earlier chains and denies them by default.

### Why Can the API Chain Disable CSRF?

The example assumes the API authenticates exclusively via Bearer tokens in the `Authorization` header and does not rely on cookies automatically sent by browsers. In that model, CSRF protection can be disabled for the API chain.

If an API uses cookies/sessions, or some endpoints accept browser-sent credentials automatically, never copy a CSRF-disabled configuration mechanically. Keep CSRF enabled properly, test valid/missing/invalid tokens, and isolate that policy from role/scope tests.

### The Login Endpoint Must Also Belong to the Web Chain

Default form login uses `/login` for the login page and credential POST processing. Therefore, the web chain's matcher must cover both `/web/**` and `/login`. The example above uses the `securityMatcher(String...)` overload to include both areas; `requestMatchers("/login").permitAll()` allows access to the login page.

## 5. The Final Chain and the Risk of No Matching Chain

`anyRequest().denyAll()` is only a fallback **within the selected chain**. It is not a global fallback across the entire application.

Example with only two chains:

```java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    return http.securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
        .httpBasic(Customizer.withDefaults())
        .build();
}

@Bean
@Order(2)
SecurityFilterChain webChain(HttpSecurity http) throws Exception {
    return http.securityMatcher("/web/**")
        .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

A request to `/internal/health` matches neither chain. When no `SecurityFilterChain` matches, `FilterChainProxy` does not pull `anyRequest()` from the API or web chain to apply. The request can proceed without passing through the security filters provided by those chains.

Therefore, applications with multiple chains should normally declare a final chain catching the remainder with an explicit policy:

```java
@Bean
@Order(99)
SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll())
        .build();
}
```

Do not place a catch-all fallback chain at an order before specialized chains. If the fallback has a default matcher covering every request and runs first, it shadows the API/Web chains.

Some applications intentionally omit a fallback chain because another filter chain exists at the container/gateway or certain request areas must be bypassed. In that case, document the boundary explicitly and test requests outside the matchers; never assume that matching no chain means being protected.

## 6. Multiple Chains with Overlapping Paths but Different Authentication

Multiple chains can be partitioned by path, or by other request conditions such as servlet path or custom matchers. Be careful: if two chains have overlapping matchers, the earlier-ordered chain receives the request, even if the later chain has a better-suited authentication configuration.

Example:

```java
@Bean
@Order(1)
SecurityFilterChain adminApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/admin/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasRole("ADMIN"))
        .httpBasic(Customizer.withDefaults())
        .build();
}

@Bean
@Order(2)
SecurityFilterChain generalApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasAuthority("SCOPE_api.read"))
        .oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()))
        .build();
}
```

`/api/admin/**` matches both matchers, but the admin chain comes first and is selected. An admin request carrying a Bearer token without HTTP Basic credentials may fail to authenticate as expected because the first chain uses Basic. If the admin API should also use JWT, configure the appropriate authentication directly in the admin chain or design matchers so the two areas do not overlap unintentionally.

Never look only at authorization rules to conclude whether a request uses JWT or Basic. **Authentication filters live inside the selected chain**, so chain selection determines the authentication mechanism as well.

## 7. Testing Chain Selection with MockMvc

To prove which chain was selected, test behaviors characteristic of each chain. In the example with a Bearer Resource Server API and form-login web UI:

- Anonymous hitting `/api/orders` receives `401` with a Bearer challenge.
- Anonymous hitting `/web/profile` redirects to `/web/login`.
- A caller with `SCOPE_orders.read` can access the API.
- A logged-in user can access the web profile.
- Requests outside both areas are rejected by the fallback chain.

Fixture controller:

```java
@RestController
class MultiChainController {
    @GetMapping("/api/orders")
    String apiOrders() { return "api-orders"; }

    @GetMapping("/api/public/status")
    String apiStatus() { return "api-ok"; }

    @GetMapping("/web/profile")
    String webProfile() { return "web-profile"; }

    @GetMapping("/web/admin/audit")
    String webAudit() { return "web-audit"; }
}
```

Tests:

```java
@SpringBootTest
@AutoConfigureMockMvc
class MultiChainSelectionTest {
    @Autowired MockMvc mvc;

    @Test
    void apiUsesBearerEntryPoint() throws Exception {
        mvc.perform(get("/api/orders"))
           .andExpect(status().isUnauthorized())
           .andExpect(header().string(
               HttpHeaders.WWW_AUTHENTICATE,
               org.hamcrest.Matchers.startsWith("Bearer")));
    }

    @Test
    void webUsesFormLoginEntryPoint() throws Exception {
        mvc.perform(get("/web/profile"))
           .andExpect(status().is3xxRedirection())
           .andExpect(redirectedUrl("/login"));
    }

    @Test
    @WithMockUser
    void authenticatedPrincipalCanEnterWebProfile() throws Exception {
        mvc.perform(get("/web/profile"))
           .andExpect(status().isOk())
           .andExpect(content().string("web-profile"));
    }

    @Test
    @WithMockUser(authorities = "SCOPE_orders.read")
    void readerCanEnterApiChain() throws Exception {
        mvc.perform(get("/api/orders"))
           .andExpect(status().isOk())
           .andExpect(content().string("api-orders"));
    }

    @Test
    @WithMockUser
    void unmatchedRequestIsDeniedByFallbackChain() throws Exception {
        mvc.perform(get("/internal/health"))
           .andExpect(status().isForbidden());
    }
}
```

The test example assumes the context includes a `JwtDecoder` to initialize the Resource Server. `@WithMockUser` creates an Authentication for authorization tests; it does not send a Bearer token and does not test the JWT decoder. The anonymous API test proves the Bearer entry point is active; when real token verification must be tested, add integration tests sending `Authorization: Bearer` through a real decoder.

### Testing the Web Chain's Admin Role

```java
@Test
@WithMockUser(roles = "USER")
void ordinaryUserCannotEnterWebAdmin() throws Exception {
    mvc.perform(get("/web/admin/audit"))
       .andExpect(status().isForbidden());
}

@Test
@WithMockUser(roles = "ADMIN")
void adminCanEnterWebAdmin() throws Exception {
    mvc.perform(get("/web/admin/audit"))
       .andExpect(status().isOk());
}
```

These tests verify authorization inside the web chain. If chain ordering is wrong and the API chain has a broader matcher, chain-specific behaviors (entry points, headers, session handling) help detect requests entering the wrong chain.

## 8. Testing Session, CSRF, and Statelessness per Chain

API chains and web chains typically have different session configurations:

| Property | Bearer API | Form-login Web |
| --- | --- | --- |
| Session creation | `STATELESS` | Default `IF_REQUIRED` is usually appropriate |
| Authentication | Bearer JWT | Session SecurityContext after login |
| CSRF | May be disabled when not using cookies | Normally enabled |
| Anonymous | Bearer 401 | Login redirect |
| Logout/session | API uses no session | Supports logout and invalidation |

To test web sessions, you can use MockMvc's `formLogin()`:

```java
@Test
void loginCreatesAuthenticatedSession() throws Exception {
    MvcResult result = mvc.perform(formLogin("/web/login")
            .user("alice")
            .password("password"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) result.getRequest().getSession(false);

    mvc.perform(get("/web/profile").session(session))
       .andExpect(status().isOk());
}
```

This snippet assumes the test context has user `alice` with password `password` in an authentication provider and form login succeeds. This is a session-authentication test; unlike `@WithMockUser`, it runs through the form-login filter. Never use this example password in real environments.

In a web chain with CSRF enabled, session-backed POST/PATCH/DELETE requests must include a token:

```java
@Test
@WithMockUser(roles = "ADMIN")
void webPostNeedsCsrf() throws Exception {
    mvc.perform(post("/web/admin/jobs"))
       .andExpect(status().isForbidden());

    mvc.perform(post("/web/admin/jobs").with(csrf()))
       .andExpect(status().isCreated());
}
```

If the stateless API chain disables CSRF and relies solely on Bearer headers, API POST tests should not encounter CSRF failures. Write tests matching the selected chain—never apply web CSRF expectations to a Bearer API or vice versa.

## 9. Multiple SecurityFilterChains in WebFlux

WebFlux uses `SecurityWebFilterChain` and `ServerHttpSecurity`. The selection principle remains the same: the first chain whose `securityMatcher` matches the request is chosen.

Example:

```java
@Configuration
class ReactiveMultiChainConfig {
    @Bean
    @Order(1)
    SecurityWebFilterChain apiChain(ServerHttpSecurity http) {
        return http
            .securityMatcher(new PathPatternParserServerWebExchangeMatcher(
                "/api/**"))
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain webChain(ServerHttpSecurity http) {
        return http
            .securityMatcher(new OrServerWebExchangeMatcher(
                new PathPatternParserServerWebExchangeMatcher("/web/**"),
                new PathPatternParserServerWebExchangeMatcher("/login")))
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/web/assets/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(3)
    SecurityWebFilterChain fallbackChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth.anyExchange().denyAll())
            .build();
    }
}
```

WebFlux-specific matchers use `ServerWebExchangeMatcher`; for example, `PathPatternParserServerWebExchangeMatcher` evaluates paths using Reactive semantics. Do not use `HttpServletRequest`, `MvcRequestMatcher`, or `SecurityFilterChain` in a WebFlux application.

### Testing with WebTestClient

Assuming the Reactive controller provides matching routes:

```java
@WebFluxTest(ReactiveMultiChainController.class)
@Import(ReactiveMultiChainConfig.class)
class ReactiveMultiChainSelectionTest {
    @Autowired WebTestClient client;

    @Test
    void anonymousApiRequestGetsUnauthorized() {
        client.get().uri("/api/orders/42")
              .exchange()
              .expectStatus().isUnauthorized();
    }

    @Test
    void apiReaderCanReadOrders() {
        client.mutateWith(mockJwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")))
              .get().uri("/api/orders/42")
              .exchange()
              .expectStatus().isOk();
    }

    @Test
    void anonymousWebRequestRedirectsToLogin() {
        client.get().uri("/web/profile")
              .exchange()
              .expectStatus().is3xxRedirection();
    }

    @Test
    void unmatchedRequestIsDenied() {
        client.mutateWith(mockUser("alice"))
              .get().uri("/internal/health")
              .exchange()
              .expectStatus().isForbidden();
    }
}
```

In WebFlux, `mockJwt` belongs to `SecurityMockServerConfigurers`. If the Resource Server requires a decoder to build the context, provide a decoder bean in the test slice; `mockJwt()` only mocks the principal for authorization. Verify specific redirect locations if using a custom login page, and ensure `WebTestClient` is wired to the application and `SecurityWebFilterChain`.

## 10. Common Mistakes with Multiple Chains

| Mistake | Consequence | How to detect |
| --- | --- | --- |
| Broad chain placed before API chain | API requests enter the web chain | Test API entry point/`WWW-Authenticate` or session behavior |
| API chain missing `securityMatcher` | API chain may also capture web requests | Inspect matcher scope and test web URLs |
| Missing fallback chain | Requests outside all matchers may bypass Spring Security chains altogether | Send unknown requests and inspect `FilterChainProxy`/responses |
| Fallback chain placed first | Shadows all specialized chains | Check `@Order` and default matchers |
| Confusing `securityMatcher` with `requestMatchers` | Rules inside a chain never run because requests never enter the chain | Test both chain selection and authorization |
| Disabling CSRF on the web chain | Session/cookie requests are exposed to CSRF | Test POST with missing/invalid token |
| Enabling login redirect for the API | API clients get HTML redirects instead of proper HTTP errors | Check entry point and Bearer challenge |
| Using `@WithMockUser` to conclude the JWT decoder works | Skips signature/issuer/audience verification | Add real Bearer-token tests |
| MockMvc/WebTestClient not wired with security | Tests go straight to controllers | Integrate security filters and test anonymous cases |

### Review Checklist

- Does each chain have an explicit `securityMatcher` or clearly understood default scope?
- Do `@Order` values avoid unintended overlap among chains?
- Is there a final chain protecting remaining requests?
- Does each area use the right authentication mechanism?
- Are CSRF, CORS, sessions, and exception handling configured independently per area's needs?
- Are authorization matchers inside each chain ordered properly?
- Do tests prove the API uses the Bearer entry point, web uses the login entry point, and unknown requests hit the fallback?
- Are authorization tests separated from real decoder/token tests?

## 11. Practice: Separate API and Web UI into Distinct Chains

An e-commerce application has three areas:

| Area | Requirements |
| --- | --- |
| `/api/**` | Bearer JWT, stateless; `GET /api/orders/**` needs `SCOPE_orders.read`; other requests are denied |
| `/web/**` | Form login, session; `/web/login` and assets are public; `/web/admin/**` needs `ROLE_ADMIN`; the rest require login |
| Remainder | Anything outside the two areas is denied |

Complete these tasks:

1. Create three `SecurityFilterChain` beans ordered API, Web, fallback.
2. Declare `securityMatcher` for API and Web; let fallback catch the remainder.
3. Verify stateless API, Bearer entry point, and scope permissions; verify Web form login, session, CSRF, and admin role.
4. Write MockMvc tests for anonymous API, API reader, anonymous Web, Web user, Web admin, and requests outside both areas.
5. Write an equivalent configuration with `SecurityWebFilterChain` if the app uses WebFlux; test `mockJwt`/`mockUser` with `WebTestClient`.
6. Try placing a broad chain first in an experimental branch; verify that chain-selection tests catch requests entering the wrong chain.

**Completion criteria:** every request enters the right first-matching chain; the chain's authentication mechanism and filters match the request area; authorization rules inside the chain take effect; requests outside specialized areas remain protected; and test cases clearly distinguish chain-selection errors, authorization errors, and authentication errors.
