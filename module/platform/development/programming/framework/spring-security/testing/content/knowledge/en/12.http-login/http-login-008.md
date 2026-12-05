# Request Cache and Returning to the Original Resource by Configuration

## 1. The Problem: After Login, Users Should Reach Where They Wanted to Go

Suppose an unauthenticated user visits `GET /reports/42?view=compact` directly. The application requires authentication before displaying the report. If after a successful login the user were always sent to `/dashboard`, they would have to find their original path again. **Request cache** solves this by saving the request before redirecting to the login page, then using the saved information to redirect back to that resource.

In the **SPRING_SECURITY_TESTING** module, the goal does not stop at configuring redirects. We must **verify actual HTTP behavior**: status codes, the `Location` header, sessions/cookies, `SecurityContext`, user permissions, and differences between Servlet and Reactive. The primary tools are `spring-security-test` combined with `MockMvc`, `WebTestClient`, and mocked authentication builders.

After this lesson, you will be able to:

- Explain why an original request is saved, retrieved, or ignored under different configurations.
- Configure saving appropriate HTML navigations while avoiding saving API requests and state-changing operations.
- Write tests for the sequence **unauthenticated → login page → successful login → original resource**.
- Distinguish **302 login redirect**, **401 unauthenticated**, and **403 insufficient permissions**.
- Use `@WithMockUser`, `SecurityContext`, `jwt()`, `oauth2Login()`, and `oidcLogin()` for their intended purposes, without confusing mocked authentication with the real login process.

### 1.1. Typical HTTP Flow

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant S as Spring Security
    participant C as RequestCache
    participant L as Form login
    B->>S: GET /reports/42?view=compact
    S->>C: Save matching request
    S-->>B: 302 Location: /login
    B->>S: GET /login
    S-->>B: 200 Login page
    B->>L: POST /login + credentials + CSRF
    L->>C: Look up saved request
    L-->>B: 302 Location: /reports/42?view=compact
    B->>S: GET /reports/42?view=compact
    S-->>B: 200 if authenticated and authorized
```

In practice, `Location` may be an absolute URL and may include auxiliary parameters for the restoration mechanism of the Spring Security version in use. Tests should verify **the path, preserved query parameters, and final behavior**, rather than locking down every formatting detail of the redirect URL.

Note: the post-login redirect triggers **a new HTTP request** from the browser. Request cache does not mean Spring Security automatically replays an arbitrary POST request or fully restores a request body.

## 2. Components and Responsibility Boundaries

| Component | Servlet | Reactive/WebFlux | Role |
|---|---|---|---|
| Where requests are held | `RequestCache`, typically `HttpSessionRequestCache` | `ServerRequestCache`, typically `WebSessionServerRequestCache` | Save and retrieve pre-authentication access requests |
| Session state | `HttpSession` | `WebSession` | Bind the saved request to the same browser session |
| Access interception | `ExceptionTranslationFilter` with `AuthenticationEntryPoint` / `AccessDeniedHandler` | Authentication/authorization handlers and entry points in WebFlux Security | Decide whether to redirect to login or return an error |
| Post-login | Typically `SavedRequestAwareAuthenticationSuccessHandler` | Redirecting success handler that can use `ServerRequestCache` | Pick the saved address or the default address |
| Restore on next request | `RequestCacheAwareFilter` working with `RequestCache` | Request cache mechanism in the `SecurityWebFilterChain` | Match and consume the saved request per implementation |
| Testing tool | `MockMvc` + `spring-security-test` | `WebTestClient` + `spring-security-test` | Simulate and observe HTTP exchanges |

Distinguish two easily confused outcomes:

- **Unauthenticated** accessing an HTML page requiring login: the **form login** entry point typically responds **302 to `/login`** and may save the request.
- **Authenticated but lacking permission**: typically receives **403 Forbidden**; the request does not initiate a new login and does not need to be cached.
- For a **REST API** using bearer tokens or HTTP authentication, clients usually expect **401 Unauthorized** when unauthenticated and **403 Forbidden** when authenticated without permission; redirecting to an HTML login page is generally inappropriate.

Priority after a successful login depends on the success handler. With standard `SavedRequestAwareAuthenticationSuccessHandler` behavior: a saved request takes precedence; if no matching request exists, it navigates to the default URL. A custom `AuthenticationSuccessHandler` or an "always use default URL" setting can change this rule.

## 3. Servlet Configuration: Remember Only Permitted HTML Navigations

The following example uses `SecurityFilterChain`, default form login, and `HttpSessionRequestCache`. We save only **GET requests to report pages whose `Accept` header contains `text/html`**. This is intentional by the application: APIs, POSTs, and non-HTML navigations are excluded from redirect memory.

```java
@Configuration
@EnableWebSecurity
public class ServletSecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        HttpSessionRequestCache requestCache = new HttpSessionRequestCache();

        requestCache.setRequestMatcher(request ->
            "GET".equalsIgnoreCase(request.getMethod())
                && request.getRequestURI().startsWith("/reports/")
                && request.getHeader("Accept") != null
                && request.getHeader("Accept").contains("text/html")
        );

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/css/**").permitAll()
                .requestMatchers("/reports/**").hasRole("REPORT_VIEWER")
                .anyRequest().authenticated()
            )
            .formLogin(form -> form
                // false: use cached path if present; /dashboard is fallback.
                .defaultSuccessUrl("/dashboard", false)
            )
            .requestCache(cache -> cache.requestCache(requestCache))
            .build();
    }

    // Accounts are for illustration/testing only, do not use {noop} passwords in production.
    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password("{noop}secret")
                .roles("REPORT_VIEWER")
                .build(),
            User.withUsername("bob")
                .password("{noop}secret")
                .roles("USER")
                .build()
        );
    }
}
```

The types imported in the example belong to `org.springframework.security.config.annotation.web.builders.HttpSecurity`, `org.springframework.security.config.annotation.web.configuration.EnableWebSecurity`, `org.springframework.security.web.SecurityFilterChain`, `org.springframework.security.web.savedrequest.HttpSessionRequestCache`, `org.springframework.security.core.userdetails.*`, and `org.springframework.context.annotation.*`.

The example assumes the application has a `GET /reports/{id}` endpoint returning content when the user has `ROLE_REPORT_VIEWER`. Default `formLogin()` supplies the login page and handles POST `/login`; **there is no need to write a form-login controller** in this scenario. If using `loginPage("/login")` for a custom page, the application must actually serve that page.

### 3.1. Why Are Request Saving Conditions Necessary?

`HttpSessionRequestCache` ties the saved request to `HttpSession`. Caching only HTML navigation GETs offers three benefits: reducing data stored in session, avoiding attempts to replay state-mutating commands, and separating browser login behavior from APIs. The matcher in the example is simplified for learning; production systems should also consider context path, standard HTTP `Accept` parsing, and eligible path lists.

Examples with the configuration above:

| Initial Request from Unauthenticated User | Cached? | Expected Outcome |
|---|---|---|
| `GET /reports/42`, `Accept: text/html` | Yes | 302 to login; successful login returns to `/reports/42` |
| `GET /reports/42?view=compact`, `Accept: text/html` | Yes | Path and query string of initial navigation are preserved |
| `GET /reports/42`, `Accept: application/json` | No | No saved request recorded; HTTP entry point still determined by security config |
| `POST /reports/42` | No | Does not replay POST after authentication |
| `GET /admin` | Not by this matcher | After login uses fallback destination if no other saved request exists |

Crucial point: **not caching** does not mean **returning 401**. These are two independent decisions: *whether the request cache saves it* and *how the authentication entry point responds*. An API sharing the same form-login filter chain may still receive 302 if no API-specific entry point has been configured.

### 3.2. When Does the Default URL Win?

```java
// If no request is saved: go to /dashboard.
.formLogin(form -> form.defaultSuccessUrl("/dashboard", false))

// If always wanting /dashboard: ignore saved request priority.
.formLogin(form -> form.defaultSuccessUrl("/dashboard", true))

// If intentionally saving no requests in Servlet:
.requestCache(cache -> cache.requestCache(new NullRequestCache()))
```

These lines are **mutually exclusive configuration alternatives**, not three `formLogin`/`requestCache` calls combined into one example. `NullRequestCache` resides in `org.springframework.security.web.savedrequest`.

If a custom success handler is set, check whether that handler itself uses `RequestCache`. Configuring the cache alone will not guarantee returning to the original address when a custom handler decides the destination URL itself.

## 4. End-to-End Testing of the Servlet Flow with MockMvc

Add the test library matching the Spring Security version your project uses:

```kotlin
// build.gradle.kts
dependencies {
    testImplementation("org.springframework.security:spring-security-test")
}
```

With Maven, declare the same artifact in `test` scope; Spring Boot dependency management usually aligns versions. When using `MockMvc`, you need to run the **real security filter chain**. `@SpringBootTest` with `@AutoConfigureMockMvc` is one way; if using `MockMvcBuilders.standaloneSetup(...)`, you must actively attach Spring Security via the appropriate test configurer.

### 4.1. Test: Blocked Request Is Returned To After Login

```java
@SpringBootTest
@AutoConfigureMockMvc
class RequestCacheMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void redirectsToOriginalReportAfterSuccessfulLogin() throws Exception {
        // 1. Send HTML request into filter chain in anonymous state.
        MvcResult blocked = mvc.perform(
                get("/reports/42").accept(MediaType.TEXT_HTML))
            .andExpect(status().is3xxRedirection())
            .andExpect(header().string("Location", containsString("/login")))
            .andReturn();

        // 2. Saved request must be tied to the browser's exact session.
        MockHttpSession session =
            (MockHttpSession) blocked.getRequest().getSession(false);
        assertThat(session).isNotNull();
        assertThat(session.getAttribute("SPRING_SECURITY_SAVED_REQUEST"))
            .isInstanceOf(SavedRequest.class);

        // 3. Send POST /login reusing session and valid CSRF.
        MvcResult loggedIn = mvc.perform(
                post("/login")
                    .session(session)
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "secret"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        // 4. Redirect target is original report, not /dashboard.
        String location = loggedIn.getResponse().getHeader("Location");
        assertThat(location).isNotNull();
        assertThat(URI.create(location).getPath()).isEqualTo("/reports/42");
    }

    @Test
    @WithMockUser(roles = "REPORT_VIEWER")
    void allowsAuthorizedUser() throws Exception {
        mvc.perform(get("/reports/42").accept(MediaType.TEXT_HTML))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(roles = "USER")
    void refusesAuthenticatedUserWithoutRequiredRole() throws Exception {
        mvc.perform(get("/reports/42").accept(MediaType.TEXT_HTML))
            .andExpect(status().isForbidden());
    }
}
```

Typical imports for the test: `MockMvc`, `MvcResult`, `MockHttpSession`, `SavedRequest`, `URI`, `MediaType`, `@SpringBootTest`, `@AutoConfigureMockMvc`, `@WithMockUser`, `@Autowired`, `@Test`; with static imports from `MockMvcRequestBuilders.get/post`, `MockMvcResultMatchers.status/header`, `SecurityMockMvcRequestPostProcessors.csrf`, `org.hamcrest.Matchers.containsString`, and `org.assertj.core.api.Assertions.assertThat`.

**Conditions for the test to run properly:** the application must actually expose `GET /reports/42`, have `alice` and `bob` in the sample configuration, and have no extra filters or handlers altering the outcome. If a project uses a different login URL, form field names, security chain, or CSRF repository, adjust them to match the application while keeping the core verification steps.

Notable points in the test:

1. The first step must send an **anonymous** request, because `@WithMockUser` would pre-authenticate and skip the request-saving branch.
2. The `MockHttpSession` from the first request must be passed into the login POST. Creating a new session means the handler usually cannot find the original request.
3. The login POST is protected by **CSRF** by default; use `.with(csrf())` so a 403 CSRF failure is not mistaken for an authentication failure.
4. Checking `URI.getPath()` makes the test resilient to both `Location: /reports/42` and `Location: http://localhost/reports/42`. Add a query-preservation case when the application needs query string verification.
5. `200 OK` on revisiting the resource is a useful extra verification, provided the endpoint exists. **A 302 at the login step alone does not prove the subsequent GET is authorized**.

### 4.2. Variants Worth Testing

- **Go straight to `/login` then log in:** no new saved request; success handler routes user to `/dashboard`.
- **Wrong password:** form login returns to error page/target without creating an authenticated user; must not claim it returned to the resource.
- **Request with query string:** try `GET /reports/42?view=compact` and verify both path and query upon redirect.
- **Non-matching Accept header:** matcher does not save; post-login follows fallback if no other saved request exists.
- **Lost session cookie:** attempt login in a fresh session to prove loss of original request restoration.
- **Authenticated but lacking permission:** assert 403, do not expect another login cycle.
- **CSRF protection:** deliberately omit `csrf()` on login POST to verify 403 behavior when CSRF is enabled.

Keep sessions isolated across tests so old saved requests do not leak into subsequent results. Tests using `@WithMockUser` should verify authorization separately; login flow tests must use real form login without attaching mock authentication before the first request.

## 5. Reactive/WebFlux: Same Goal, Different API and State

Reactive applications do not use `HttpServletRequest` and `HttpSessionRequestCache`. They use `ServerWebExchange`, `WebSession`, and `ServerRequestCache`. Equivalent configuration:

```java
@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/login").permitAll()
                .pathMatchers("/reports/**").hasRole("REPORT_VIEWER")
                .anyExchange().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .requestCache(cache ->
                cache.requestCache(new WebSessionServerRequestCache()))
            .build();
    }

    @Bean
    MapReactiveUserDetailsService reactiveUsers() {
        return new MapReactiveUserDetailsService(
            User.withUsername("alice")
                .password("{noop}secret")
                .roles("REPORT_VIEWER")
                .build()
        );
    }
}
```

Characteristic classes reside in `org.springframework.security.config.web.server.ServerHttpSecurity`, `org.springframework.security.web.server.SecurityWebFilterChain`, `org.springframework.security.web.server.savedrequest.WebSessionServerRequestCache`, `org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity`, and `org.springframework.security.core.userdetails.MapReactiveUserDetailsService`. This configuration relies on form login and sessions; pure bearer-token clients require a different entry point and request cache design.

### 5.1. Verification with WebTestClient

With `@SpringBootTest(webEnvironment = MOCK)` and `@AutoConfigureWebTestClient` in a WebFlux app, you can verify redirects and then reuse the `SESSION` cookie to submit the login form. The test sample below assumes the default session cookie name; if the application changes the cookie name, use the configured one.

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureWebTestClient
class RequestCacheWebFluxTest {

    @Autowired
    WebTestClient client;

    @Test
    void redirectsToOriginalReportAfterReactiveLogin() {
        EntityExchangeResult<Void> blocked = client.get()
            .uri("/reports/42")
            .accept(MediaType.TEXT_HTML)
            .exchange()
            .expectStatus().is3xxRedirection()
            .expectHeader().valueMatches("Location", ".*[/]login.*")
            .returnResult(Void.class);

        ResponseCookie cookie =
            blocked.getResponseCookies().getFirst("SESSION");
        assertThat(cookie).isNotNull();

        EntityExchangeResult<Void> loggedIn = client.mutateWith(csrf())
            .post()
            .uri("/login")
            .cookie("SESSION", cookie.getValue())
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .body(BodyInserters.fromFormData("username", "alice")
                .with("password", "secret"))
            .exchange()
            .expectStatus().is3xxRedirection()
            .returnResult(Void.class);

        URI redirect = loggedIn.getResponseHeaders().getLocation();
        assertThat(redirect).isNotNull();
        assertThat(redirect.getPath()).isEqualTo("/reports/42");
    }

    @Test
    void permitsCorrectRole() {
        client.mutateWith(mockUser("alice").roles("REPORT_VIEWER"))
            .get().uri("/reports/42")
            .exchange().expectStatus().isOk();
    }

    @Test
    void deniesInsufficientRole() {
        client.mutateWith(mockUser("bob").roles("USER"))
            .get().uri("/reports/42")
            .exchange().expectStatus().isForbidden();
    }
}
```

Here, `csrf()` and `mockUser(...)` are static helpers from `SecurityMockServerConfigurers`; `ResponseCookie` is in `org.springframework.http`, `BodyInserters` is in `org.springframework.web.reactive.function`, and `EntityExchangeResult`/`WebTestClient` are in `org.springframework.test.web.reactive.server`. The test setup must have proper `springSecurity()` integration; when constructing the client manually, typically use `WebTestClient.bindToApplicationContext(context).apply(springSecurity()).build()`.

**Distinguishing test modes:** `WebTestClient`'s `mockUser` and `csrf` operate on the mock server exchange, so they suit tests bound directly to the application context. When sending real HTTP over `RANDOM_PORT`, mock authentication post-processors cannot be expected to propagate to the server; real login or protocol-appropriate tokens/credentials are needed.

You can verify even more thoroughly by using the post-login cookie to GET the redirected URL and expecting `200`; if the application rotates the session ID upon login, use the new session cookie if issued in the response. That is why checking **cookies per response** is necessary instead of assuming all requests use one fixed session ID.

### 5.2. Servlet and Reactive Helpers Are Not Interchangeable

| Goal | Servlet / MockMvc | Reactive / WebTestClient |
|---|---|---|
| Mock a user | `@WithMockUser`, `with(user(...))` | `mutateWith(mockUser(...))` |
| Attach specific authentication | `with(authentication(...))` or `with(securityContext(...))` | `mutateWith(mockAuthentication(...))` |
| CSRF on form submission | `with(csrf())` | `mutateWith(csrf())` |
| Save original request | `HttpSessionRequestCache` | `WebSessionServerRequestCache` |
| Client running login flow | Retain `MockHttpSession` | Retain `SESSION` cookie / `WebSession` |

## 6. Verifying Authorization with Mocked JWT, OAuth2, and OIDC

`@WithMockUser` creates an authentication in the test context. It is useful when the question is **"is this permission allowed or denied?"**, but does not verify that a browser went through a login form, that a JWT has a valid signature, or that the application completed an authorization code flow with an OAuth2/OIDC provider.

In an application using Spring Security Resource Server with the rule `hasAuthority("SCOPE_reports:read")`, you can write tests:

```java
// Assume /api/reports/** requires SCOPE_reports:read.
@Test
void permitsJwtWithRequiredScope() throws Exception {
    mvc.perform(get("/api/reports/42").with(
            jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports:read"))))
        .andExpect(status().isOk());
}

@Test
void deniesJwtWithoutRequiredScope() throws Exception {
    mvc.perform(get("/api/reports/42").with(jwt()))
        .andExpect(status().isForbidden());
}
```

Both tests require matching endpoints, authorization configuration, and a resource-server chain. `jwt()` builds a `JwtAuthenticationToken` to pass through authorization; **it does not verify signature, token expiration, issuer, audience, or JWK endpoints**. To verify those properties, add integration tests at the decoder boundary and with real HTTP bearer authentication.

For applications using OAuth2 Login or OpenID Connect, `spring-security-test` supports:

```java
// Test resource requiring OAuth2 Authentication after login.
mvc.perform(get("/account").with(oauth2Login()))
    .andExpect(status().isOk());

// Test resource depending on OIDC principal/claim.
mvc.perform(get("/account").with(oidcLogin()))
    .andExpect(status().isOk());
```

`oauth2Login()` and `oidcLogin()` simulate a logged-in user under those respective authentication types; they **do not** verify redirects to the authorization server, callbacks, authorization code exchange, or returning to a saved request after OAuth2/OIDC login. To test the real redirect loop, construct the request/session/cookie flow with a mock authorization server or a controlled integration environment.

When a custom `Authentication` is needed instead of `@WithMockUser`, you can build a dedicated `SecurityContext` for a request:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(new UsernamePasswordAuthenticationToken(
    "alice",
    "N/A",
    List.of(new SimpleGrantedAuthority("ROLE_REPORT_VIEWER"))
));

mvc.perform(get("/reports/42").with(securityContext(context)))
    .andExpect(status().isOk());
```

This makes the exact authorities entering the filter chain explicit while avoiding manual manipulation of the global `SecurityContextHolder` across tests. For both form login and OAuth2/OIDC, keep **post-login redirect tests** separate from **authenticated authorization tests** so each result proves only what it truly observes.

## 7. APIs Should Not Use the Default Browser Request Cache

Suppose an application has two endpoint groups: `/reports/**` are HTML pages needing form login, and `/api/**` are APIs using bearer JWTs. If both use the form-login entry point, API clients may receive 302 to `/login` instead of 401. For APIs, a sound configuration typically uses a separate security chain, an appropriate authentication entry point, stateless sessions, and `NullRequestCache`:

```java
@Bean
@Order(1)
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/reports/**")
                .hasAuthority("SCOPE_reports:read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
        .sessionManagement(session ->
            session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .requestCache(cache -> cache.requestCache(new NullRequestCache()))
        .csrf(AbstractHttpConfigurer::disable)
        .build();
}

@Bean
@Order(2)
SecurityFilterChain browserSecurity(HttpSecurity http) throws Exception {
    // Browser form login + HttpSessionRequestCache config from section 3.
    // Both chains must be defined as independent beans.
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/reports/**").hasRole("REPORT_VIEWER")
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults())
        .build();
}
```

This is a **two-chain split pattern** to illustrate the principle, not a drop-in replacement for section 3's configuration. In real use, attach the chosen `HttpSessionRequestCache` to the second browser chain, preserve chain ordering, and configure an appropriate `JwtDecoder`. The `/api/**` and `/reports/**` rules must match actual endpoints; CSRF should be disabled intentionally only for stateless APIs that do not authenticate via cookies.

Corresponding assertions:

| Context | Expected HTTP Result |
|---|---|
| Anonymous calls `GET /api/reports/42` | 401, does not redirect to `/login` |
| Valid JWT missing `SCOPE_reports:read` | 403 |
| JWT with `SCOPE_reports:read` | 200 if endpoint succeeds |
| Anonymous opens `GET /reports/42` in browser | 302 to login, with request cache if matcher permits |
| Browser logs in validly with sufficient role | 302 to saved resource, then 200 |

Thus, `jwt()` tests are a fast step to verify authorities → authorization mapping; tests with real bearer tokens are a separate step to verify the decoder and HTTP 401/403 responses.

## 8. Common Errors and Root Cause Identification

| Symptom | Cause to Inspect | How to Verify/Fix |
|---|---|---|
| Always returns to `/dashboard` after login | No saved request; lost session; matcher rejected request; config forces default URL | Check first request, session/cookie, and `defaultSuccessUrl(..., true/false)` |
| Anonymous hitting report gets 401 instead of 302 | Chain or entry point is API/Bearer/Basic | Check `securityMatcher`, filter chain order, and entry point |
| Anonymous calling API gets HTML login | API fell through to browser chain | Separate matchers/entry points and use `NullRequestCache` for API |
| POST `/login` returns 403 | Missing or invalid CSRF token | Use `with(csrf())` / `mutateWith(csrf())` and check CSRF repository |
| Still gets 403 on report after login | Authentication exists but lacks `ROLE_REPORT_VIEWER` | Check role/authority, `ROLE_` prefix, and `hasRole`/`hasAuthority` rules |
| Request cache "not working" with `@WithMockUser` | Test pre-created authentication before GET | Separately test anonymous → real login sequence |
| Redirect has right path but wrong query | Matcher, URL encoding, proxy/context path, or custom success handler | Compare `Location` as a `URI`, checking both path and query |
| Reactive login drops original destination | `SESSION` cookie not forwarded across requests, WebSession changed | Read and resend matching cookie; observe response after each step |

When troubleshooting, enable Spring Security logging at DEBUG/TRACE **in a controlled test environment**. On Servlet, inspect `org.springframework.security.web.savedrequest` components and authentication handlers; on Reactive, inspect `org.springframework.security.web.server.savedrequest` and authentication/authorization web filters. Trace **initial request → login Location → session/cookie → login POST → post-login Location → target GET → final status** step by step. Never write passwords, bearer tokens, or session secrets into test reports or logs.

## 9. Safety Notes When Customizing Return Behavior

Request cache primarily serves **safe user navigation within a session**. Principles to uphold:

1. **Limit saved requests:** prefer valid HTML navigation GETs; do not treat request cache as a replay mechanism for data-writing transactions.
2. **Preserve permission boundaries:** returning to the original URL does not imply permission to access it; the server must still authenticate and check authorization on the final request.
3. **Protect session and CSRF:** use proper cookie flags (`HttpOnly`, `Secure`, `SameSite` per deployment model), maintain session fixation protection, and verify CSRF on form POSTs.
4. **Control redirect URLs:** if reading `targetUrl`/`returnTo` from queries or headers yourself, validate internal URLs/allowlists to prevent open redirects. Reverse proxy settings and trusted forwarded headers also affect generated absolute URLs.
5. **Separate browser and API:** stateless JWT bearer APIs typically do not need to save requests in sessions; prefer 401/403 and return appropriate responses for clients.

## 10. Complete Practice Scenario

To confirm the feature after integrating it into a project, build a test suite covering these branches:

1. **Happy path:** anonymous opens `/reports/42?view=compact` with `Accept: text/html` → 302 login → login POST with CSRF and same session → 302 back to exact path/query → target GET succeeds with 200.
2. **No saved request:** open `/login` directly → valid login → fallback destination `/dashboard`.
3. **Insufficient permission:** log in with account having only `ROLE_USER` → access `/reports/42` → 403.
4. **Ineligible request for saving:** open page with `Accept: application/json` or send POST → not cached; confirm post-login does not replay POST.
5. **API token:** anonymous `/api/reports/42` → 401; JWT missing scope → 403; JWT with scope → 200.
6. **Servlet/Reactive comparison:** run the same scenario on `MockMvc` and `WebTestClient`, preserving session/cookie per stack.

**Conclusion criteria:** Mark the "return to original resource" flow as PASS only when tests prove all three: **the request was saved in the right session**, **successful login produces the matching redirect**, and **the final request is actually processed according to permissions**. A single `302` assertion or a request annotated with `@WithMockUser` is not sufficient to prove this entire behavior.
