# Testing Default Changes in SecurityContext Persistence, CSRF, or Sessions

When upgrading Spring Security, a test suite that only checks `GET /api/me` under `@WithMockUser("alice")` can still pass even when **the application's login flow no longer persists identity to the next request**. Similarly, a `POST` returning `403` might stem from changed CSRF token handling rather than an authorization rule. If tests do not recreate cookies, sessions, and sequential steps, such default changes easily slip into production.

In the **Migration and Upgrades** chapter of the **SPRING_SECURITY_TESTING** module, this lesson focuses on **regression testing when defaults for `SecurityContext` persistence, CSRF, or sessions change**. We use `spring-security-test` with `MockMvc` for Servlet apps and `WebTestClient` for Reactive apps; comparing `@WithMockUser`, `user()`, `mockJwt()`, and simulated OAuth2/OIDC with real authentication requests. The goal is verifying what is allowed, denied, and **preserved across multiple requests**.

The examples target Spring Security 6.x/7.x with modern Java configuration. **Do not assume every change below is brand new in a single 7.x release**: explicit saving and key CSRF changes notably appeared when moving from 5.x/5.8 to 6.x. A 6.x → 7.x upgrade still requires measuring defaults, custom configuration, and actual behavior for your exact version.

## 1. Shifting mindset: from single-request tests to behavior over time

There are at least three independent questions:

1. **Authentication:** Does the current request carry a valid `Authentication`?
2. **Saving and restoring context:** Does a subsequent request, with the same session/cookie but without resending credentials, recover the right `Authentication`?
3. **CSRF and session policy:** Must state-changing HTTP methods carry an appropriate token; how are tokens and sessions updated after login/logout?

Single-request test example:

~~~java
@Test
@WithMockUser(username = "alice")
void oneRequestIsAuthenticated() throws Exception {
    mvc.perform(get("/api/me"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.user").value("alice"));
}
~~~

This test proves the endpoint accepts **a simulated identity supplied in the test**; it does not prove login filters, session storage, `SecurityContextRepository`, or real cookies. During upgrades, add **request A → request B** scenarios rather than repeating `@WithMockUser` on both steps.

### Three kinds of evidence to distinguish

| Evidence | Technique | What you can conclude | What you cannot conclude |
| --- | --- | --- | --- |
| Per-request simulated identity | `@WithMockUser`, `MockMvc.with(user(...))`, `WebTestClient.mutateWith(mockUser(...))` | Authorization rules handle principal/authorities properly | Real login or persisted session |
| Real HTTP authentication | Form login, Basic/Bearer headers through filters/providers | Current authentication mechanism executes | Automatic persistence without sending a follow-up request |
| Multi-request sequence sharing a session | Log in then GET/POST/logout **without re-injecting Authentication** | Persistence, CSRF, and session lifecycle per config | Does not automatically verify external IdP/JWT signatures if those remain mocked |

~~~mermaid
flowchart TD
    A["Login request"] --> B["AuthenticationManager / AuthenticationFilter"]
    B --> C["SecurityContext on current request"]
    C --> D{"Saved to SecurityContextRepository?"}
    D -->|Yes| E["HttpSession or configured store"]
    D -->|No| F["Context scoped only to request"]
    E --> G["Next request: same cookie/session"]
    F --> G
    G --> H{"Repository restores Authentication?"}
    H -->|Yes| I["Authorization using logged-in principal"]
    H -->|No| J["Unauthenticated: 401 or redirect"]
    I --> K{"POST/PUT/DELETE has valid CSRF?"}
    K -->|Yes| L["Process request if authorized"]
    K -->|No| M["403 due to CSRF"]
~~~

## 2. SecurityContextHolderFilter and explicit save: the key shift from 5 to 6

In the Servlet model:

| Era / Configuration | Component | Core mechanism |
| --- | --- | --- |
| Spring Security 5, legacy persistence | `SecurityContextPersistenceFilter` | Reads context and automatically saves context on request completion/commit |
| Spring Security 6, new default config | `SecurityContextHolderFilter` | Reads context into holder; custom code creating/changing Authentication must **save explicitly** to persist across requests |
| Standard Spring Security auth filters | E.g., form login filter | Built-in mechanisms manage persistence per filter configuration |
| Custom login filter/controller | Calls `SecurityContextHolder.setContext(...)` | **Must consider `SecurityContextRepository.saveContext(...)`** |

This change does not mean "Spring Security 6/7 stopped saving form logins." Built-in authentication mechanisms still manage their own persistence paths. The typical issue arises when an application **logs users in manually or sets Authentication directly** while relying on the old filter's auto-save behavior.

With `requireExplicitSave = true`, `SecurityContextHolderFilter` loads context at request start and clears it afterward, without automatically writing back to the repository. For the next request to see the identity, save it before the response commits:

~~~java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
SecurityContextHolder.setContext(context);
securityContextRepository.saveContext(context, request, response);
~~~

**Distinguish the two calls:** `SecurityContextHolder.setContext(context)` lets code handling the **current request** see the `Authentication`; `SecurityContextRepository.saveContext(context, request, response)` determines whether the repository persists it for the **next request** to read. Omitting the save produces a classic bug: login returns `200/204`, yet the follow-up request gets `401` or redirects back to login.

### Do not confuse the holder with the repository

- `SecurityContextHolder` is the API for accessing the `SecurityContext` on the current execution flow (Servlet typically uses ThreadLocal).
- `SecurityContextRepository` is the abstraction that saves/loads `SecurityContext` across requests and dispatches.
- `HttpSessionSecurityContextRepository` stores it in `HttpSession`.
- `RequestAttributeSecurityContextRepository` preserves context across dispatches of **the same request**, such as error dispatches, and **does not** create a durable login session.
- `DelegatingSecurityContextRepository` can combine request attributes and HTTP sessions; this is a common default repository in modern Spring Security Servlet.
- `NullSecurityContextRepository` does not persist context across requests, fitting stateless designs.

Calling `saveContext` on a **non-persisting** repository (such as `NullSecurityContextRepository`) does not create a login session. Tests must verify the **actual repository and session policy**, not merely that a save method was invoked.

## 3. A small Servlet app to reproduce the post-upgrade bug

For a clear experiment, build a demo API with two manual login endpoints:

- `POST /demo/login`: authenticates via `AuthenticationManager`, sets, and **saves** the `SecurityContext`.
- `POST /demo/login-unsaved`: authenticates then only sets the context, **intentionally omitting save**, to reproduce the migration bug. This endpoint is **strictly a test fixture**, never for production.
- `GET /api/me`: returns the current user if the request is authenticated.

The examples assume Spring Boot Servlet, `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-test`, and `spring-security-test`. Define a `SecurityContextRepository` shared between the filter and controller:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.security.web.context.SecurityContextRepository;

@Configuration
@EnableWebSecurity
class MigrationSecurityConfig {

    @Bean
    SecurityContextRepository securityContextRepository() {
        return new HttpSessionSecurityContextRepository();
    }

    @Bean
    SecurityFilterChain filterChain(
            HttpSecurity http, SecurityContextRepository repository)
            throws Exception {
        return http
            .securityContext(ctx -> ctx
                .requireExplicitSave(true)
                .securityContextRepository(repository))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/demo/login",
                    "/demo/login-unsaved").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(AbstractHttpConfigurer::disable)
            .build();
    }

    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password("{noop}secret")
                .roles("USER")
                .build());
    }
}
~~~

`{noop}` is solely for test passwords. Never use plaintext passwords in real systems. This configuration leaves CSRF **enabled by default**, so `POST` requests in tests need a valid `csrf()`. We intentionally select `HttpSessionSecurityContextRepository` to highlight session persistence; production apps may use another repository.

To let the custom controller invoke Spring's configured authentication manager, expose the bean:

~~~java
@Bean
AuthenticationManager authenticationManager(
        AuthenticationConfiguration configuration) throws Exception {
    return configuration.getAuthenticationManager();
}
~~~

Additional imports include `org.springframework.security.authentication.AuthenticationManager` and `org.springframework.security.config.annotation.authentication.configuration.AuthenticationConfiguration`. This example assumes no other conflicting `AuthenticationManager` bean exists; when a project configures custom providers/managers, inject the exact manager used by `SecurityFilterChain`.

The controller builds `Authentication` from **real fixture credentials**, rather than constructing an already-authenticated token directly:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.security.Principal;
import org.springframework.http.ResponseEntity;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ManualLoginController {
    private final AuthenticationManager manager;
    private final SecurityContextRepository repository;

    ManualLoginController(
            AuthenticationManager manager,
            SecurityContextRepository repository) {
        this.manager = manager;
        this.repository = repository;
    }

    @PostMapping("/demo/login")
    ResponseEntity<Void> login(
            @RequestParam String username,
            @RequestParam String password,
            HttpServletRequest request,
            HttpServletResponse response) {
        authenticate(username, password, request, response, true);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/demo/login-unsaved")
    ResponseEntity<Void> loginWithoutPersistence(
            @RequestParam String username,
            @RequestParam String password,
            HttpServletRequest request,
            HttpServletResponse response) {
        authenticate(username, password, request, response, false);
        return ResponseEntity.noContent().build();
    }

    private void authenticate(
            String username, String password,
            HttpServletRequest request, HttpServletResponse response,
            boolean persist) {
        Authentication result = manager.authenticate(
            UsernamePasswordAuthenticationToken.unauthenticated(
                username, password));

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(result);
        SecurityContextHolder.setContext(context);
        if (persist) {
            repository.saveContext(context, request, response);
        }
    }

    @GetMapping("/api/me")
    ResponseEntity<String> me(Principal principal) {
        return ResponseEntity.ok(principal.getName());
    }
}
~~~

**Intentional scope limits of the demo:** a real custom login must also handle `SessionAuthenticationStrategy` (session fixation/concurrency), logout, failure handlers, and HTTP session lifecycle—not just `AuthenticationManager` + save. `/demo/login-unsaved` demonstrates a bug for tests to catch, **not a recommended production setup**. When an app only needs standard form login, prefer Spring Security's built-in mechanism instead of writing custom login endpoints.

## 4. MockMvc: verifying Authentication survives into the next request

The most important test for `requireExplicitSave` executes **two distinct requests sharing a session**, and **does not use `@WithMockUser` or `.with(user(...))` on the second request**. Using `MockHttpSession` avoids relying on browser cookie copying:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class ExplicitSaveRegressionTest {

    @Autowired MockMvc mvc;

    @Test
    void savedContextSurvivesIntoTheNextRequest() throws Exception {
        MockHttpSession session = new MockHttpSession();

        mvc.perform(post("/demo/login")
                .session(session)
                .with(csrf())
                .param("username", "alice")
                .param("password", "secret"))
            .andExpect(status().isNoContent());

        // Do not resend username/password and do not use @WithMockUser.
        mvc.perform(get("/api/me").session(session))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    @Test
    void settingContextWithoutSavingDoesNotPersistLogin()
            throws Exception {
        MockHttpSession session = new MockHttpSession();

        mvc.perform(post("/demo/login-unsaved")
                .session(session)
                .with(csrf())
                .param("username", "alice")
                .param("password", "secret"))
            .andExpect(status().isNoContent());

        mvc.perform(get("/api/me").session(session))
            .andExpect(status().isUnauthorized());
    }
}
~~~

With the sample config enabling only HTTP Basic, an unauthenticated request receives `401`; with browser form login, the response is typically a `302` redirect to the login page. Write expected statuses according to your project's **entry point**.

Two intentionally designed outcomes:

- **Positive:** `saveContext(...)` stores `Authentication` in the repository, so the next request sees Alice.
- **Negative:** `setContext(...)` affects only the current request; the repository has nothing saved, so the next request lacks identity despite sharing `MockHttpSession`.

Assert repository or session contents when investigating:

~~~java
Object stored = session.getAttribute(
    HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY);
assertThat(stored).isInstanceOf(SecurityContext.class);
~~~

This assertion is **specific to the `HttpSessionSecurityContextRepository` fixture** chosen in section 3. Do not copy it blindly if the application uses `DelegatingSecurityContextRepository`, Spring Session, a Redis/custom repository, or a stateless design; in those cases, what matters is whether the next request holds the right permissions per policy.

### A simulated-user test cannot catch missing persistence

~~~java
@Test
@WithMockUser(username = "alice")
void misleadingSingleRequestTest() throws Exception {
    mvc.perform(get("/api/me"))
        .andExpect(status().isOk());
}
~~~

This test is **not wrong** when the goal is verifying authorization for an authenticated principal. However, if used as the sole regression test for a session-persistence migration, it cannot detect a login path that forgot to call `saveContext`. Tests using `authentication(...)` or `securityContext(...)` likewise do not prove persistence unless you send a follow-up request against the real repository/session.

## 5. Standard form login: session persistence and session fixation are separate problems

`UsernamePasswordAuthenticationFilter` and Spring Security's built-in mechanisms handle authentication success and persistence according to the framework. Do not claim "upgrading to Spring Security 6 stops form login from saving sessions by default." Instead, test **the actual login path your project uses**.

A simple browser-oriented `SecurityFilterChain`:

~~~java
@Bean
SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/**").authenticated()
            .anyRequest().permitAll())
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

This is an **alternative configuration to the Basic demo in section 3**, meant for its own test context—do not register two un-scoped chains without `securityMatcher(...)` hoping Spring guesses right. Provide a test user store with Alice/secret as in section 3.

Testing browser login with the filter-created session:

~~~java
@Test
void formLoginPersistsAuthenticationInBrowserSession()
        throws Exception {
    MvcResult login = mvc.perform(post("/login")
            .with(csrf())
            .param("username", "alice")
            .param("password", "secret"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) login.getRequest().getSession(false);
    assertThat(session).isNotNull();

    mvc.perform(get("/api/me").session(session))
        .andExpect(status().isOk())
        .andExpect(content().string("alice"));
}
~~~

Additional imports include `MvcResult`, `MockHttpSession`, and AssertJ's `assertThat`. The test checks **post-form-login persistence** using mock requests/responses sharing a session. Never attach `.with(user("alice"))` to `GET /api/me`, because that bypasses reading identity from the session.

**Session fixation** is an independent concern: upon successful login, Spring Security rotates the session ID or applies the strategy compatible with the Servlet container. If a project creates a session prior to login, test that the **post-authentication session ID** differs from the pre-login session ID according to the configured strategy, while preserving required attributes. A test that never initializes a session before login cannot prove session fixation protection.

**Logout** must also be tested using the same browser session and a post-logout request, not merely by asserting `POST /logout` returns a redirect. In session-based apps, logout typically clears `Authentication` and invalidates the session; with OAuth2/OIDC/SAML, logout behavior at the IdP/broker has its own contract.

## 6. CSRF: deferred token loading and BREACH protection changes

CSRF protects requests where browsers automatically attach credentials such as session cookies. In modern Servlet Spring Security, `CsrfFilter` is enabled by default and requires tokens for **unsafe** HTTP methods, typically `POST`, `PUT`, `PATCH`, and `DELETE`. Safe methods `GET`, `HEAD`, `OPTIONS`, and `TRACE` normally do not require a CSRF token, and **must never be used to perform state-changing mutations**.

When migrating Spring Security 5.x/5.8 → 6.x, two notable changes are:

1. **Deferred CSRF token:** tokens are loaded or generated only when actually needed, so a GET that never touches the token may no longer trigger the same repository/session operations as older versions.
2. **BREACH protection:** `XorCsrfTokenRequestAttributeHandler` masks the exposed token value with per-request randomness, unlike earlier behavior returning the raw token in responses.

| Scenario | Post-upgrade behavior to test |
| --- | --- |
| Regular GET that does not render a form | May avoid loading/calling token repository due to deferred loading |
| GET of a page with a hidden `_csrf` form field | Token is resolved during rendering so the browser can submit it |
| POST without token | Rejected `403` when CSRF applies |
| POST with valid token | Passes CSRF and proceeds to authentication and authorization |
| POST with wrong/stale token | Rejected `403` |
| SPA reading raw token from cookie | May require a request handler supporting raw cookie tokens and BREACH properly |
| Successful login/logout | Prior CSRF token may be cleared/rotated; client must obtain a fresh token |

Do not conflate two distinct concepts:

- `CsrfTokenRepository` decides **where the token is stored**: session, cookie, or another store.
- `CsrfTokenRequestHandler` decides **how the token is exposed as a request attribute and read from the client** (including XOR/BREACH handling).

Switching to `CookieCsrfTokenRepository` alone does not make an SPA's raw token match what `XorCsrfTokenRequestAttributeHandler` expects. This causes `403` errors after migration even when the `X-XSRF-TOKEN` header name is right.

### Do not use session creation as proof that CSRF is active

With deferred tokens, a GET request that does not touch the token may not create a session just to store CSRF. Yet the absence of session creation does **not** prove CSRF is disabled. Conversely, a POST with a token may create a session depending on the repository. Test **allow/deny behavior** first, and treat session creation as a separate assertion.

## 7. MockMvc: positive/negative CSRF tests and distinguishing from authorization

In the demo app, add a write endpoint:

~~~java
@RestController
class NoteController {

    @PostMapping("/api/notes")
    ResponseEntity<String> create() {
        return ResponseEntity.ok("created");
    }
}
~~~

Because `MigrationSecurityConfig` in section 3 requires authentication for `/api/**` and keeps CSRF enabled, tests must separate **Authentication** from **CSRF**:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@Test
void authenticatedPostWithoutCsrfIsForbidden() throws Exception {
    mvc.perform(post("/api/notes")
            .with(user("alice").roles("USER")))
        .andExpect(status().isForbidden());
}

@Test
void authenticatedPostWithValidCsrfSucceeds() throws Exception {
    mvc.perform(post("/api/notes")
            .with(user("alice").roles("USER"))
            .with(csrf()))
        .andExpect(status().isOk())
        .andExpect(content().string("created"));
}

@Test
void authenticatedPostWithInvalidCsrfIsForbidden()
        throws Exception {
    mvc.perform(post("/api/notes")
            .with(user("alice").roles("USER"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
~~~

Place these three cases in a `@SpringBootTest`/`@AutoConfigureMockMvc` class with `MockMvc mvc` and the controller. They test the **CSRF filter**, not Alice's password. `user("alice")` supplies a simulated Authentication so authentication errors do not mask CSRF behavior.

When testing **authorization** on a POST endpoint, always supply a valid CSRF token before asserting `403` for missing roles/ownership:

~~~java
mvc.perform(post("/api/admin/action")
        .with(user("alice").roles("USER"))
        .with(csrf()))
    .andExpect(status().isForbidden());
~~~

This example requires a corresponding admin endpoint and rule in the application under test; if the URL does not exist, the status may come from another route/filter. Also include a positive control for an admin user to prove the rule works accurately. Never write a negative test missing CSRF and name it "user lacks permission."

## 8. SPA CSRF: raw cookies and XOR-masked tokens are not the same

A Single-Page Application typically reads a token from the `XSRF-TOKEN` cookie and sends it back in the `X-XSRF-TOKEN` header. In a configuration using `CookieCsrfTokenRepository`:

~~~java
http.csrf(csrf -> csrf
    .csrfTokenRepository(
        CookieCsrfTokenRepository.withHttpOnlyFalse()));
~~~

`withHttpOnlyFalse()` lets JavaScript read the cookie; **use it only when JS genuinely needs to read the token**, because the `HttpOnly` flag is removed. When JS does not need to read the cookie, prefer `HttpOnly` cookies. Beyond CSRF, systems still need XSS defenses and cookie/session hardening.

When using the default handler with BREACH protection, the `_csrf` request attribute may hold an **XOR-masked value** (changing per request), while the cookie stores the **raw token**. If the client reads the raw value from the cookie and sends it unmasked in the header while the handler expects a masked token, the request can receive `403`. Therefore, **merely switching the repository to cookies** does not solve every SPA scenario after an upgrade.

Depending on the Spring Security version supporting the SPA DSL, you may use the dedicated configuration:

~~~java
// Spring Security 7.2+: use the dedicated DSL when supported by your version.
http.csrf(csrf -> csrf.spa());
~~~

Do not copy `spa()` into every Spring Security 6.x project assuming the API exists. On versions without this DSL, consult `SpaCsrfTokenRequestHandler` or custom handler setup in the **exact version's documentation**; typical implementations accept raw tokens in headers while still XOR-protecting tokens rendered into HTML and re-issuing cookies when needed.

### Testing must cover the moment right after login/logout

Spring Security can clear old CSRF tokens upon authentication success and logout success. With deferred loading, a new CSRF cookie may not be emitted immediately unless something forces token resolution on the response. An SPA that keeps sending the pre-login token after login may receive `403`.

An SPA test suite should simulate:

1. Client fetches initial CSRF token/cookie before login (via the app's bootstrap endpoint).
2. Submits login with a valid token and required cookies.
3. Confirms post-login principal/session and obtains the **new CSRF token** per application design.
4. Sends `POST`/`PUT` with the new token, expecting success when authorized.
5. Sends the old token or no token, expecting rejection if required by policy.
6. Logs out successfully and verifies neither the old session nor the old token can act as the logged-in user.

`MockMvc.with(csrf())` is great for fast rule tests, but **does not prove the frontend actually reads the cookie and sends the right raw header after login**. To verify the real cookie/header round trip, use requests with a cookie jar or HTTP/browser integration tests; passing `csrf()` on every step can inadvertently hide client bugs.

## 9. SessionCreationPolicy: ALWAYS, IF_REQUIRED, NEVER, STATELESS

Changing session configuration can affect identity persistence, request caching, CSRF tokens, session fixation, and logout. Servlet `SessionCreationPolicy` values have distinct contracts:

| Policy | Does Spring Security create a session? | Uses an existing session for SecurityContext? | Typical use case |
| --- | --- | --- | --- |
| `ALWAYS` | Proactively creates one | Yes | Apps requiring a session upfront |
| `IF_REQUIRED` | When needed | Yes | Standard web app/session login |
| `NEVER` | Does not proactively create one for SecurityContext | May use an already-existing session | Control creation while still accepting existing sessions |
| `STATELESS` | Does not create a session for SecurityContext | **Does NOT** read SecurityContext from sessions | Stateless APIs authenticating every request |

**Do not equate `NEVER` with `STATELESS`.** With `NEVER`, an existing session can still be reused; moreover, other components such as request cache or application code can still create a session. With `STATELESS`, Spring Security does not use HTTP sessions to restore `SecurityContext`, yet **you cannot assume no component anywhere in the app creates a session**.

Example of a stateless API:

~~~java
@Bean
@Order(1)
SecurityFilterChain statelessApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/stateless/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .httpBasic(Customizer.withDefaults())
        .formLogin(AbstractHttpConfigurer::disable)
        .build();
}
~~~

Additional imports needed: `org.springframework.core.annotation.Order` and `org.springframework.security.config.http.SessionCreationPolicy`. This example shows a chain **matching only `/api/stateless/**`**. When an application has multiple chains, add another chain protecting remaining URLs and remember that **the first matching chain** wins. Never declare multiple overlapping `anyRequest()` chains assuming Spring merges policies.

The example above **does not disable CSRF globally**. Safe GETs need no token. An API that accepts only Bearer tokens in the `Authorization` header without relying on browser-sent cookies can often disable CSRF within a well-defined scope; however, if browsers automatically send credentials (including cached HTTP Basic), evaluate CSRF risk rather than assuming "stateless means CSRF is unnecessary."

### Stateless tests must not rely on a pre-populated session

In a test context containing `statelessApi` and a `GET /api/stateless/me` controller:

~~~java
@Test
void statelessApiIgnoresPreviouslySavedSessionContext()
        throws Exception {
    SecurityContext fakeSessionContext =
        SecurityContextHolder.createEmptyContext();
    fakeSessionContext.setAuthentication(
        UsernamePasswordAuthenticationToken.authenticated(
            "alice", "N/A",
            List.of(new SimpleGrantedAuthority("ROLE_USER"))));

    MockHttpSession previousSession = new MockHttpSession();
    previousSession.setAttribute(
        HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY,
        fakeSessionContext);

    mvc.perform(get("/api/stateless/me").session(previousSession))
        .andExpect(status().isUnauthorized());
}
~~~

With `SessionCreationPolicy.STATELESS` and Basic authentication, **omitting the Authorization header** means the request never pulls identity from `HttpSession`, even when the session contains `SPRING_SECURITY_CONTEXT`. Add a positive control:

~~~java
mvc.perform(get("/api/stateless/me")
        .with(httpBasic("alice", "secret")))
    .andExpect(status().isOk());
~~~

These examples require a `/api/stateless/me` controller returning data when authenticated, a matching user store, and the static import `SecurityMockMvcRequestPostProcessors.httpBasic`. If the app has a custom filter/proxy setting Authentication outside this chain, also verify that filter does not accidentally restore a session; the stateless policy only governs Spring Security's configured chain behavior.

### Request cache can create misleading impressions about sessions

Before login, a browser attempting to reach a protected resource may be recorded by `RequestCache` to redirect back after signing in. `HttpSessionRequestCache` can trigger a session even when the user **has not logged in**. Thus seeing a `JSESSIONID` cookie does not prove "the user's `SecurityContext` was saved"; it may simply store the target URL or CSRF token.

If an application needs a stateless API, inspect request caching too:

~~~java
http.requestCache(cache ->
    cache.requestCache(new NullRequestCache()));
~~~

In modern stateless configurations, Spring Security provides defaults for request cache and repositories. Do not add `NullRequestCache` to every config just to pass a test; verify **no post-login redirect feature** relies on saved requests. A browser app with form login has different needs from a stateless REST API.

## 10. Post-upgrade session management: authentication mechanisms take responsibility

In Spring Security 5, `SessionManagementFilter` was traditionally included by default to detect new Authentications and invoke `SessionAuthenticationStrategy`. In Spring Security 6, `SessionManagementFilter` **is not added by default**; each authentication mechanism must handle session-authentication steps explicitly.

This can affect:

- **Session fixation protection:** rotating the session ID after login.
- **Concurrent sessions:** limiting active sessions per account.
- **Session authentication failure:** requiring an appropriate handler if the session strategy rejects creating a session.
- **Invalid/expired sessions:** detection/redirect mechanisms depending on configuration.
- **Custom authentication filters:** cannot rely on a default session-management filter running "behind them" to handle it.

A custom login controller like section 3 should consider invoking `SessionAuthenticationStrategy.onAuthentication(authentication, request, response)` or equivalent framework integration **before saving the context** and only upon success. Do not wire a half-baked strategy that ignores session concurrency/fixation; configuration must stay consistent with the actual authentication mechanism.

If upgrading from legacy DSL calls like `sessionManagement().sessionAuthenticationStrategy(...)` or custom filters depending on `SessionManagementFilter`, consult the migration guide for that release; in modern 6.x setups, some legacy session-strategy DSL options are deprecated or removed. Avoid keeping both old and new filters in the same chain "for compatibility": `SecurityContextHolderFilter` replaces `SecurityContextPersistenceFilter`, rather than running as parallel read/write layers by default.

### Session regression matrix

| Scenario | Input | What to verify |
| --- | --- | --- |
| Valid login | Correct username/password | Session/cookie and follow-up request authentication work |
| Invalid login | Wrong password | No authenticated session created |
| Session fixation | Pre-login session ID exists | ID/attributes handled per chosen strategy |
| User logs out | Logged-in session/cookie | Follow-up requests no longer hold old permissions |
| Session timeout | Expired cookie | API returns `401` or browser redirects, never reuses old context |
| Concurrent sessions | Login from two browsers | Session limit enforced if configured by policy |
| `NEVER` | Pre-existing vs absent session | Distinguishes reusing vs creating new |
| `STATELESS` | Session carrying old `SecurityContext` | Does not restore Authentication from session |
| Error dispatch | Authentication during error request | Dispatch and cleanup follow repository contract |
| Saved request | Anonymous hits protected URL | Proper redirect/saved request after successful login |

Each test must **avoid re-injecting authentication into the second request**. Otherwise, a logout or session-timeout test might still return `200` from mocked data rather than restored session state.

## 11. Reactive WebFlux: do not copy the Servlet model directly

In WebFlux, `ReactiveSecurityContextHolder` places security info into the **Reactor Context**, while `ServerSecurityContextRepository` saves/loads identity across requests. Common counterparts:

| Servlet stack | Reactive stack | Purpose |
| --- | --- | --- |
| `SecurityContextHolder` with typical ThreadLocal | `ReactiveSecurityContextHolder` with Reactor Context | Per-request execution context |
| `HttpSessionSecurityContextRepository` | `WebSessionServerSecurityContextRepository` | Persists authentication in session |
| `NullSecurityContextRepository` | `NoOpServerSecurityContextRepository` | Does not persist context across sessions |
| `CsrfFilter`, `CsrfTokenRequestHandler` | `CsrfWebFilter`, `ServerCsrfTokenRequestHandler` | CSRF for unsafe requests |
| `MockMvc` | `WebTestClient` | Stack-specific HTTP test client |

Do not treat Servlet's `SessionCreationPolicy.STATELESS` as directly equivalent in WebFlux. Reactive uses its own repositories and authentication filters, and `WebSession` is not `HttpSession`.

For custom Reactive authentication requiring persistence:

~~~java
Mono<Void> persistReactiveAuthentication(
        ServerWebExchange exchange,
        Authentication authentication,
        ServerSecurityContextRepository repository) {

    SecurityContext context = new SecurityContextImpl(authentication);
    return repository.save(exchange, context);
}
~~~

Imports include `org.springframework.web.server.ServerWebExchange`, `org.springframework.security.core.Authentication`, `org.springframework.security.core.context.SecurityContext`, `org.springframework.security.core.context.SecurityContextImpl`, `org.springframework.security.web.server.context.ServerSecurityContextRepository`, and `reactor.core.publisher.Mono`.

**Important:** `save(...)` returns `Mono<Void>`, so it must **be composed into the reactive chain** and subscribed by the framework at the proper boundary. Never call `repository.save(...).subscribe()` and immediately return a response as fire-and-forget; the response can complete before the context is saved.

Conceptual control flow:

~~~java
return authenticationService.authenticate(credentials)
    .flatMap(auth ->
        persistReactiveAuthentication(exchange, auth, repository))
    .thenReturn(ResponseEntity.noContent().build());
~~~

This is a control-flow sketch; `authenticationService` and `credentials` belong to your application domain. When using built-in Reactive form login or bearer authentication, prefer standard framework filters over rewriting them. If custom authentication must propagate context to downstream operators **within the same subscription**, apply `ReactiveSecurityContextHolder.withAuthentication(...)` at the right operator; cross-request persistence remains the separate responsibility of `ServerSecurityContextRepository`.

### WebTestClient: negative and positive CSRF

For a WebFlux app with a `POST /api/reactive/notes` endpoint requiring authentication and CSRF:

~~~java
@Test
void reactivePostWithoutCsrfIsDenied() {
    webTestClient.mutateWith(mockUser("alice"))
        .post().uri("/api/reactive/notes")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactivePostWithCsrfPassesTheCsrfFilter() {
    webTestClient.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/api/reactive/notes")
        .exchange()
        .expectStatus().isOk();
}
~~~

Here `mockUser` and `csrf` are static imports from `SecurityMockServerConfigurers`; `webTestClient` has Spring Security test support applied. The Reactive controller may return `Mono<String>` with `"created"` and allow authenticated POSTs. Use this test to verify the CSRF filter; if code only tests a WebFlux controller **without `SecurityWebFilterChain` wired**, never conclude CSRF is enforced.

Reactive `XorServerCsrfTokenRequestAttributeHandler` is a BREACH-related default change from Spring Security 5.8 to 6.0. If an SPA uses `CookieServerCsrfTokenRepository` and `X-XSRF-TOKEN`, test raw/masked token handling using the **Reactive configuration**, rather than reusing Servlet `CsrfTokenRequestHandler` directly.

### Testing Reactive persistence differs from mutateWith(mockUser())

`webTestClient.mutateWith(mockUser("alice"))` pre-populates Authentication for the current request; it **does not** prove `WebSession` retains identity after login. A persistence test must log in through the real filter/controller, capture the `WebSession` cookie, send a second request **without `mockUser()`**, and verify principal/authorities.

Likewise, `mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()` are great for authorization tests, yet do not test JWT decoders, OIDC callbacks, or real Reactive sessions. When upgrading authentication providers or session repositories, keep a dedicated integration suite.

## 12. JWT/OAuth2/OIDC/SAML: do not infer session policy from the mechanism's name

When replacing browser login with OAuth2/OIDC or JWT APIs, false assumptions are easy:

- "Uses OAuth2" does not mean completely stateless. A browser-based **OAuth2 Login/OIDC Login client** often uses sessions/cookies to remember `Authentication` after callback.
- "Uses Bearer JWT" does not mean CSRF can always be disabled. Check how browsers supply credentials and which endpoints still rely on cookies.
- "`mockJwt()` test passes" does not prove `JwtDecoder`, issuer, audience, signatures, or expiration are verified.
- "`@WithMockUser` is present" does not prove form login/OIDC/SAML callbacks created sessions properly.
- "A session cookie exists" does not prove the session holds a `SecurityContext`; the cookie could belong to request cache or a CSRF repository.

| Mechanism | Fast authorization test | Required upgrade tests |
| --- | --- | --- |
| Servlet form login | `@WithMockUser`, `user()` | POST login + CSRF, session persistence, fixation, logout, follow-up request |
| HTTP Basic | `user()` for role checks | Real Basic header, wrong password, per-request enforcement |
| JWT Resource Server | `jwt()`, `mockJwt()` | Real Bearer header, decoder, invalid signature, issuer/audience/expiry, stateless context |
| Opaque token | `opaqueToken()`, `mockOpaqueToken()` | Real/mock HTTP introspection at transport boundary, revoked tokens |
| OAuth2/OIDC Login | `oauth2Login()`, `oidcLogin()` and Reactive counterparts | Redirect/state/nonce/PKCE flow, callback, and browser session |
| SAML2 Servlet SP | `authentication(customSamlAuthentication)` | ACS callback, signed response, relying party, and post-login session/cookie |

Some token providers/IdPs issue no session for a Resource Server, yet the same app may host web endpoints, actuator, or form login on another chain. **Multiple `SecurityFilterChain`s can have different CSRF/session policies.** Tests must match the specific URL, HTTP method, and chain rather than generalizing from a single app-wide annotation or config.

## 13. Building a regression suite comparable before and after upgrade

Before changing dependencies, lock down key behaviors. After upgrading, rerun the exact same tests against the new version and document intentional deltas.

| Category | Test | Must hold before/after |
| --- | --- | --- |
| Authentication | Login with valid credentials | Succeeds per contract |
| Authentication | Login with wrong credentials | Does not save an authenticated session |
| Persistence | Login → GET in same session without resending auth | Valid user stays recognized |
| Persistence | `setContext` only without save in explicit-save config | Follow-up request is not treated as logged in |
| CSRF | Authenticated POST missing CSRF | `403` when CSRF is required |
| CSRF | Authenticated POST with valid CSRF | Passes filter, proceeds to authorization |
| CSRF | Authenticated POST with invalid CSRF | `403` |
| CSRF SPA | Raw token cookie/header, token after login/logout | Client receives and uses refreshed token properly |
| Session | Logout → request using old cookie | No longer holds previous permissions |
| Session | Pre-login session → login | Session fixation strategy executes properly |
| Session | Session timeout/concurrency | Timeout/concurrency limits obey policy |
| Stateless | Request carrying old `SecurityContext` in HttpSession | Does not restore auth from session |
| Stateless | Request with valid Basic/Bearer credentials | Authenticated per request |
| Authorization | Matching owner/role | Appropriate `200`/`204` |
| Authorization | Wrong owner/role with valid CSRF | `403` from authorization |
| Servlet/Reactive | Same policy on both web stacks | Each stack uses its own filters and repositories |
| Protocol integration | Real JWT/OIDC/SAML responses | Validation works without being hidden by test mocks |

**Keep tests across three tiers:**

1. **Fast policy tests:** `@WithMockUser`, `MockMvc.with(user(...))`, `WebTestClient.mutateWith(mockUser(...))`, and mockJwt/OAuth2/OIDC to verify 200/403 permission rules.
2. **Filter/repository tests:** real HTTP auth, cookies/sessions, CSRF, `SecurityContextRepository` or `ServerSecurityContextRepository` to verify 401/302/403 and persistence.
3. **Protocol/E2E tests:** real IdP, decoders, introspection, redirects/callbacks, transport, and session cookies to verify trust boundaries outside the app.

If all tests stay in Tier 1, an upgrade that breaks persistence can slip through undetected. If all tests are browser E2E, the suite becomes slow and hard to diagnose. Layering keeps feedback fast while preserving valid evidence.

## 14. Post-upgrade troubleshooting guide

| Symptom | First suspect | Valuable verification |
| --- | --- | --- |
| Login returns `204/302` yet next request is `401` | Custom auth missing `saveContext`; wrong/non-persisting repository | Two requests in same session without mocking Authentication twice |
| Current request sees user, next request loses user | Only called `SecurityContextHolder.setContext`, not saved | Inspect actual `SecurityContextRepository` and session |
| POST used to succeed, now `403` despite valid role | Missing CSRF or raw/masked token mismatch | POST + `csrf()`, test real cookie/header |
| GET no longer creates `JSESSIONID` as before | Deferred CSRF token or changed cache/session behavior | Check whether GET actually requires a token |
| POST right after login gets `403`, though pre-login POST had a token | CSRF token cleared/rotated after authentication | Fetch new token post-login, test old vs new token |
| Logout reports success yet old cookie still accesses API | Session not invalidated / context clear not saved | Send post-logout request without injecting auth |
| `SessionCreationPolicy.NEVER` still sees a session | Request cache, CSRF repo, or other code creating session | Identify who calls `getSession()` and why |
| Stateless endpoint still passes via old session | Wrong chain, repository, or custom filter | Test session with old context and no Authorization header |
| Basic succeeds with `200`, omitting header returns `401` | Potentially completely normal for stateless Basic | Do not demand persistence if policy re-authenticates every request |
| `@WithMockUser` passes, real login fails | Mock identity bypasses provider/login/session | Real POST login + follow-up request |
| Reactive test sees `null` in `SecurityContextHolder` | Reading ThreadLocal instead of Reactor Context | Use `ReactiveSecurityContextHolder` inside publisher |
| Upgrade enables SAML/OIDC login yet session vanishes | Callback, state/relying party, repository, or cookie policy | Test callback + cookie jar; do not mock identity on next request |
| `403` test always passes even after removing roles | CSRF blocked before authorization | Attach valid CSRF and include a positive control |

### Inspecting logs to see which filter denied access

Enable diagnostic logging strictly in test environments:

~~~properties
logging.level.org.springframework.security=DEBUG
~~~

In some versions/frameworks, configure more specific loggers to observe the filter chain, authentication entry point, and access denied handler. Never leave full security TRACE enabled long-term in production or log Authorization headers, session IDs, or real access/refresh tokens in CI logs. A `401` or `403` status is merely an **outcome**, not proof of which filter/manager caused it; logs, positive controls, and mock verification help distinguish causes.

## 15. An auditable upgrade plan

### Phase A: lock down current behavior

Record the application's **Spring Framework, Spring Security, Spring Boot, Java, and Servlet/WebFlux stack versions**. Inventory every place that creates Authentication or mutates context manually, including custom filters, login endpoints, gateway pre-auth, remember-me, custom session repositories, OAuth2/OIDC callbacks, and logout logic.

Establish a baseline suite covering:

- Successful and failed login.
- Two requests sharing a session after login without re-mocking auth.
- POST with missing/invalid/valid CSRF.
- Logout, session timeout, and session fixation if the app uses sessions.
- Stateless requests with/without credentials and carrying an old session.
- Positive and negative owner/role/tenant checks.

### Phase B: change configuration for the exact root cause

When moving from auto-save to explicit-save, audit every call to `SecurityContextHolder.setContext(...)` and determine whether it needs cross-request persistence or only current-request scope. Add `saveContext(...)` only where needed and with the right repository; stateless mechanisms must not force session creation.

If CSRF behavior changed, inspect `CsrfTokenRepository`, `CsrfTokenRequestHandler`, and the client's cookie/header contract. Never fix `403` with app-wide `csrf().disable()` while still using cookie sessions. If browser and stateless API routes need different CSRF policies, split filter chains by path and test independently.

If session management behavior changed, check `SessionAuthenticationStrategy` in custom logins/filters, session ID rotation timing, request caching, concurrent sessions, and logout. Do not mechanically re-add `SessionManagementFilter` to mask symptoms when the authentication mechanism itself should be updated.

### Phase C: compare post-upgrade outcomes

Run the same regression suite and classify differences:

| Difference type | Action |
| --- | --- |
| Response API changed while policy stayed intact | Adjust assertions to the new contract **only after verifying** the change is intentional |
| Identity fails to persist across requests | Fix explicit save/repository; never add `@WithMockUser` to the second request |
| POST blocked by CSRF | Update token issuance/retrieval/resolution; keep CSRF checks active |
| New session has different ID/cookie | Verify session fixation/cookie policy and client handling |
| Request hits wrong chain | Check `securityMatcher`, `@Order`, profiles, and chain matching |
| Mock tests pass while protocol fails | Add or fix integration tests against real providers/decoders |
| Config only compiles on old version | Follow the target version's migration guide rather than pinning permanent workarounds |

**Never bulk-update expected `403`s to `200` or delete negative tests** just to turn the build green. A default change can silently weaken CSRF/session protection; CI must flag real regressions rather than accepting them quietly.

## 16. Hands-on exercises

1. **Explicit save:** use `ManualLoginController`. Write two tests sharing a `MockHttpSession`: `/demo/login` makes the follow-up request recognize Alice, while `/demo/login-unsaved` causes the follow-up request to get `401`.
2. **Do not confuse one request with two requests:** write a `@WithMockUser("alice")` test for `GET /api/me`. Explain why it still passes when custom login omits `saveContext(...)`.
3. **Three CSRF branches:** call `POST /api/notes` with `user("alice")` and test missing token, valid token, and invalid token. Expect `403`/`200`/`403`.
4. **Protecting authorization behind CSRF:** create an ADMIN-only POST endpoint. Attach `csrf()` in both the USER `403` test and ADMIN success test. Remove the token to observe how an insufficient-role test can pass for the wrong reason.
5. **Post-login SPA flow:** fetch the raw CSRF cookie, log in, and verify the new token. Send both old and new tokens, observing behavior per configured request handler; do not bypass with `csrf()` on every step when testing the frontend-cookie contract.
6. **NEVER vs STATELESS:** set up two chains/test contexts. Send a request with an old session holding a `SecurityContext`; verify whether policy actually uses that session.
7. **Request cache:** request a protected URL before logging in. Verify whether a pre-login session comes from `SavedRequest`/`CsrfTokenRepository` rather than assuming auth was persisted.
8. **Form login:** send POST `/login` with CSRF and valid credentials, extract `MockHttpSession` from the result, then GET `/api/me` without re-injecting authentication.
9. **Logout:** using the same logged-in session, POST logout with CSRF and access the protected resource again. Verify the old session no longer grants previous permissions.
10. **Session fixation:** start with an unauthenticated session, log in, and verify ID rotation per strategy alongside preserved session attributes.
11. **Reactive CSRF:** add a WebFlux POST endpoint; use `WebTestClient.mutateWith(mockUser("alice"))` with and without `csrf()`. Distinguish Reactor Context from `SecurityContextHolder`.
12. **Reactive persistence:** use `WebSessionServerSecurityContextRepository` in a custom flow, compose `save(exchange, context)`, and test the second request using cookies without re-attaching `mockUser()`.
13. **JWT Resource Server:** use `mockJwt()` to check authorization; then send real signed JWTs through the decoder to verify signature/issuer/expiration `401` errors are not masked by mocks.
14. **Multiple filter chains:** create a browser chain with sessions/CSRF and a stateless API chain; test URLs routing into each chain per `securityMatcher`/`@Order`.
15. **Version comparison:** run the suite on pre-upgrade and post-upgrade branches, build a diff table of `SecurityContext` persistence, CSRF token loading/headers, sessions, and logout. Adjust policies/tests solely from observed evidence and release notes.

## 17. Checklist before marking an upgrade safe

| Item | Verification question |
| --- | --- |
| Custom login | Is `saveContext` called whenever auth must persist? |
| Repository | Do the chain and login code share the right `SecurityContextRepository`? |
| Two requests | Does the post-login request use **the same cookie/session** without re-mocking a user? |
| Authentication failure | Do wrong passwords/tokens avoid creating an authenticated session? |
| CSRF | Are missing, valid, and invalid tokens tested for unsafe methods? |
| SPA | Are raw/masked tokens, cookies/headers, and post-login/logout refresh tested? |
| Session policy | Are `ALWAYS`, `IF_REQUIRED`, `NEVER`, and `STATELESS` understood and applied to the right URLs? |
| Session fixation | Does custom login invoke the session authentication strategy in the right place? |
| Logout/expiry | Does the old session lose permissions as required? |
| Request cache | Is a cookie/session created for saved requests rather than auth? |
| Authorization | Are both positive `200` and negative `403` tests run **with valid CSRF**? |
| Servlet/Reactive | Does each stack use its proper context repository, CSRF filter, and test client? |
| IdP/JWT | Are mock tests clearly separated from real protocol tests? |
| CI | Do critical tests run on PRs rather than only in scheduled suites? |

### Expected outcomes

After this lesson, learners must be able to explain why **placing `Authentication` into `SecurityContextHolder` does not persist login to the next request**, when to call `SecurityContextRepository.saveContext(...)`, and why multi-request tests sharing a session are essential. Learners must also recognize deferred CSRF token/BREACH changes, distinguish `NEVER` from `STATELESS`, understand post-login/logout token/session lifecycles, and apply `MockMvc` or `WebTestClient` properly. Most importantly, an upgrade test suite does not merely assert `200`/`401`/`403`—it identifies **which security layer produced that outcome** and the boundaries of simulated authentication.

### References

- [Spring Security — Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Persisting Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html)
- [Spring Security — CSRF for Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Servlet Testing with CSRF](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html)
- [Spring Security — CSRF for WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — WebTestClient CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html)
- [Spring Security — Servlet Authentication and Session Migrations](https://docs.spring.io/spring-security/reference/migration/servlet/session-management.html)
- [Spring Security — Servlet Exploit Protection Migrations](https://docs.spring.io/spring-security/reference/migration/servlet/exploits.html)
