# Testing Form Login, Session Retention, Logout, and Re-Access

> **Chapter:** Integrated Practice  
> **Module:** `SPRING_SECURITY_TESTING`  
> **Goal:** Use `spring-security-test` to verify a realistic multi-request user journey: **unauthenticated → submit form login → retain session → access protected resource → logout → call protected resource with old session and get denied**. The practice uses `MockMvc` for Servlet, contrasts it with `WebTestClient` on WebFlux, and distinguishes attaching `@WithMockUser` or mock JWT/OAuth2/OIDC principals from verifying real login, session, CSRF, and logout behavior.

## 1. Why Is a Multi-Request Scenario Necessary?

A standalone test like `mvc.perform(get("/account").with(user("alice"))).andExpect(status().isOk())` only proves the endpoint accepts a pre-built `Authentication`. It **does not prove** that Alice entered the right password, that Spring Security stored the identity in the session, that the next request reuses that session, or that logout invalidates the session.

Testing form login must examine a **stateful sequence** rather than isolated requests. Re-attaching the same test principal on a post-logout request would hide the exact thing under test: the previous authentication should be gone.

| Step | Request | Server-Side Identity | Expected Outcome in Example |
| --- | --- | --- | --- |
| T0 | `GET /account`, no login session | Anonymous | Redirect to `/login` |
| T1 | `POST /login` with valid credentials and CSRF | Authenticated, stored in session | Redirect to target page |
| T2 | `GET /account` using post-login session | Alice, `ROLE_MEMBER` | `200 OK`, returns Alice's info |
| T3 | `POST /logout` using same session and valid CSRF | Logout handler clears context, invalidates session | Redirect to `/login?logout` |
| T4 | `GET /account` with no valid session | Anonymous | Redirect to `/login`, no Alice data |
| T5 | Replay old session cookie/ID over real HTTP | Alice is not restored | Prompted to log in again |

**T4 and T5 differ:** a request without a session verifies anonymous protection; replaying the **logged-out session cookie** directly checks whether the old session is still accepted. In `MockMvc`, you can assert `MockHttpSession` is invalidated and then send a fresh request without a session. To verify real cookie IDs through a servlet container, add an HTTP test running against a real server.

### 1.1. Invariants to Protect

- Wrong passwords or missing CSRF must never produce an **authenticated** session.
- Form login succeeds only when credentials pass the fixture's real authentication provider/password encoder.
- After login, the next request reusing that session sees the right user and roles.
- Another user or an anonymous request must never inherit Alice's permissions.
- Logout must clear the security context and invalidate the session as configured.
- After logout, protected resources must stop returning data under the old session.
- Protected business logic must never execute on denied requests; session IDs, passwords, and CSRF tokens must not leak into logs or test reports.

```mermaid
sequenceDiagram
    participant B as Browser or HTTP test client
    participant F as Spring Security Filter Chain
    participant P as Authentication Provider
    participant S as HttpSession / WebSession
    participant R as /account
    B->>F: GET /account (anonymous)
    F-->>B: 302 /login
    B->>F: POST /login + credentials + CSRF
    F->>P: Authenticate username/password
    P-->>F: Authentication(alice, ROLE_MEMBER)
    F->>S: Store SecurityContext
    F-->>B: 302 + session cookie
    B->>F: GET /account + session cookie
    F->>S: Read SecurityContext
    F->>R: Allow alice's request
    R-->>B: 200 + alice's data
    B->>F: POST /logout + session + CSRF
    F->>S: Clear context, invalidate session
    F-->>B: 302 /login?logout
    B->>F: GET /account + old cookie
    F-->>B: 302 /login, alice is gone
```

This diagram shows the contract for **session-backed form login**. Status codes and redirects can vary when an application configures custom success/failure handlers, API entry points, or different login/logout paths. Do not use this flow to infer that a Bearer JWT-only API needs sessions or HTML redirects.

## 2. Establishing the Test Boundaries

Form login is a real Servlet/Reactive authentication mechanism; `spring-security-test` helpers operate at different levels of fidelity.

| Tool | Runs real login/password check? | Retains session across requests? | Used to Verify |
| --- | --- | --- | --- |
| `@WithMockUser` | No | Does not test session lifecycle | Authorization of an existing principal |
| MockMvc `with(user("alice"))` | No | Provides no login evidence | Authorization on a single request |
| MockMvc `formLogin()` | Sends simulated form login request into security filters | Must explicitly pass session to subsequent requests | Credentials, login processing; helper may supply CSRF |
| MockMvc `POST /login` with form fields + `csrf()` | Yes, when real provider/filter is active | Must retain `MockHttpSession` | Form login contract, CSRF, and redirect |
| WebTestClient `mockUser()` | No | Does not prove login cookie/session | Reactive single-request authorization |
| WebTestClient `POST /login` with form body | Yes, when real WebFilter/manager is active | Must retain `SESSION` cookie/WebSession | Reactive form login lifecycle |
| HTTP client against real server port | Yes | Manages cookie jar or `Cookie` header | Real cookie/session ID and post-logout replay behavior |

In this lesson, **do not use `@WithMockUser` in requests verifying login → session → logout**. Only use the CSRF helper where needed to pass the CSRF filter; in a separate test, verify the full round trip of fetching and submitting the token like a real browser.

## 3. Servlet Fixture: SecurityFilterChain and Real User Store

The examples assume Java 17+, Spring Boot 3.x, and Spring Security 6.x. Place the sample classes in a package loadable by Spring Boot tests, or adapt beans and class names to your application. This is a **fixture application**, not advice to alter production configuration.

### 3.1. Dependencies for Servlet Tests

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

JWT/OAuth2/OIDC dependencies are unnecessary for basic form login. When an application has multiple mechanisms, verify the right `SecurityFilterChain` is matched. Use the `spring-security-test` version managed by Spring Boot; do not mix helpers from a different version than the Security runtime.

### 3.2. Enabling Form Login, Logout, and CSRF

```java
@Configuration
@EnableWebSecurity
class FormSessionSecurity {

    @Bean
    SecurityFilterChain security(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/csrf").permitAll()
                .requestMatchers(
                    HttpMethod.GET, "/account").hasRole("MEMBER")
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(
            PasswordEncoder encoder) {
        UserDetails alice = User.withUsername("alice")
            .password(encoder.encode("test-password"))
            .roles("MEMBER")
            .build();
        return new InMemoryUserDetailsManager(alice);
    }
}
```

In this configuration:

- `GET /account` requires `ROLE_MEMBER`. Unauthenticated users are redirected to form login by the entry point.
- `POST /login` is handled by the form-login filter with username/password, requiring no custom controller.
- `POST /logout` is handled by the logout filter; with CSRF enabled, this is the proper method to perform logout.
- `GET /csrf` is a **practice-only endpoint** to illustrate fetching a real token; do not expose a public CSRF-issuing endpoint in production without evaluating your application's security policy.
- Test passwords are encoded with real BCrypt; a mocked `UserDetailsService` returning a pre-authenticated `Authentication` would erase password-validation evidence.

Note on filter ordering: form login and logout filters are registered by Spring Security before authorization evaluates `anyRequest().denyAll()` for regular requests. With custom configurations, use `formLogin(form -> form.permitAll())` and specific login endpoint policies if needed. Do not accidentally create a second chain for `/login` that alters the contract.

### 3.3. Controller Exposing Principal and CSRF Token

```java
@RestController
class AccountController {

    @GetMapping("/account")
    Map<String, String> account(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }

    // Test-only endpoint to exercise a token round trip.
    @GetMapping("/csrf")
    Map<String, String> csrf(HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());
        if (token == null) {
            throw new IllegalStateException(
                "CSRF filter was not applied");
        }
        return Map.of(
            "parameterName", token.getParameterName(),
            "headerName", token.getHeaderName(),
            "token", token.getToken());
    }
}
```

Reading `getToken()` triggers resolution of deferred tokens. On Spring Security versions using the Xor CSRF request handler, the exposed value may be masked for BREACH protection; always **submit back the exact value exposed by the application** via the matching parameter/header rather than comparing against the raw repository value.

### 3.4. Test Configuration Loading the Fixture

```java
@SpringBootConfiguration
@EnableAutoConfiguration
@Import({FormSessionSecurity.class, AccountController.class})
class FormSessionTestApplication {}
```

This bootstrap is **specifically for the fixture application**. In a real project that already has `@SpringBootApplication`, `@SpringBootTest` alone is typically enough without creating a second bootstrap. The goal is to run real security beans, filters, and controllers rather than calling controller methods directly.

## 4. MockMvc: Login, Session Retention, Logout, and Re-Access

### 4.1. Setting Up the Test Class

```java
@SpringBootTest(
    classes = FormSessionTestApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc(addFilters = true)
class FormSessionLifecycleMvcIT {

    @Autowired MockMvc mvc;

    // Test methods below live in this class.
}
```

`@AutoConfigureMockMvc(addFilters = true)` keeps Spring Security filters on requests. If constructing MockMvc manually from `WebApplicationContext`, use:

```java
MockMvc securedMvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(SecurityMockMvcConfigurers.springSecurity())
    .build();
```

Never use `standaloneSetup(controller)` and conclude form login/logout is secure: that mode can bypass the security filters you need to test.

### 4.2. A Single Test Proving the Exact Sequence

```java
@Test
void loginRetainSessionLogoutThenDenyAccess() throws Exception {
    // Step 0: Unauthenticated, resource is protected.
    mvc.perform(get("/account"))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrlPattern("**/login"));

    // Step 1: Form login sends real credentials through the filter.
    MvcResult login = mvc.perform(post("/login")
            .with(csrf())
            .param("username", "alice")
            .param("password", "test-password"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session = (MockHttpSession)
        login.getRequest().getSession(false);
    assertNotNull(session);
    assertFalse(session.isInvalid());

    // Step 2: Subsequent request keeps the same authenticated HttpSession.
    mvc.perform(get("/account").session(session))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("alice"));

    // Step 3: Logout via valid POST, not GET logout.
    mvc.perform(post("/logout")
            .session(session)
            .with(csrf()))
        .andExpect(status().is3xxRedirection());

    // Logout invalidates the HttpSession by default.
    assertTrue(session.isInvalid());

    // Step 4: Without a valid session, /account cannot be read.
    mvc.perform(get("/account"))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrlPattern("**/login"));
}
```

These assertions form a causal chain:

1. **Anonymous cannot read data:** if the filter chain is missing, Step 0 will no longer redirect.
2. **Real login:** POST goes through the form-login authentication filter, user store, and fixture encoder without injecting a mock principal.
3. **Retaining the right session:** `.session(session)` on the post-login GET causes the security context to be reloaded from the session.
4. **Logout:** POST goes through the logout filter and invalidates the session, not just a dummy redirect.
5. **Access revoked:** a post-logout request without a valid session returns to the unauthenticated state.

This is the centerpiece test of the lesson. It cannot be replaced by four independent JUnit methods sharing a test instance: JUnit does not guarantee test order and shared state contaminates tests.

### 4.3. Understanding MockHttpSession Limitations

`MockMvc` runs in a mock servlet environment, not a TCP server with a real cookie jar and session ID transport. A `MockHttpSession` carries state across requests **only if you explicitly pass it with `.session(session)`**. Once invalidated, re-passing that exact Java object should not be treated as an authentic simulation of a browser sending an old cookie; many mock request operations behave differently from a real container on an invalidated object.

Therefore:

- `assertTrue(session.isInvalid())` verifies logout invalidation within MockMvc.
- A sessionless GET after logout verifies the resource remains protected for anonymous callers.
- **A live HTTP server test replaying the old cookie** is what verifies the servlet container rejects an invalidated session ID; see section 8.

Never manually create a new session and copy the `SPRING_SECURITY_CONTEXT` attribute from a previous session; that injects identity outside the authentication flow and defeats the test.

## 5. Testing Negative Form Login Scenarios

### 5.1. Wrong Password Must Not Create an Authenticated User

```java
@Test
void incorrectPasswordMustNotAuthenticate() throws Exception {
    mvc.perform(post("/login")
            .with(csrf())
            .param("username", "alice")
            .param("password", "wrong-password"))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrlPattern("**/login?error"));

    mvc.perform(get("/account"))
        .andExpect(status().is3xxRedirection());
}
```

Redirecting to `/login?error` is the default form login contract in the fixture. Applications with custom failure handlers or API responses may return another status; the **essential check** is that no authentication was created. If a failure handler creates a session solely to store error/redirect attributes, the mere existence of a session **does not mean** the user is authenticated.

For stricter verification, capture any session created after failed login, send `GET /account` with that exact session, and assert login is still required. Do not send only a fresh sessionless GET as above and assume you tested the failed-login session state.

### 5.2. Login POST Without CSRF Is Blocked Before Password Check

```java
@Test
void loginPostWithoutCsrfIsForbidden() throws Exception {
    mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "test-password"))
        .andExpect(status().isForbidden());
}
```

This case proves the CSRF barrier on login requests, not whether the password is valid or invalid. Conversely, when testing credential failures, **supply valid CSRF** as in section 5.1 so CSRF does not mask authentication errors.

Tests written using Spring Security Test's `formLogin()` can shorten setup, though you must know whether the helper in your version automatically adds a CSRF token. When the goal is to inspect form submission structure, an explicit POST makes the method, URL, fields, and CSRF clearer to reviewers.

### 5.3. GET /logout Must Not Be Used to Assert Logout

When CSRF is enabled, Spring Security normally processes logout **via POST**; `GET /logout` may render a confirmation page instead of destroying the session immediately. Thus:

```java
mvc.perform(get("/logout").session(session));
```

...is insufficient to prove Alice logged out. Tests must use POST with CSRF per the contract, then verify session invalidation and post-logout resource denial. If an application intentionally enables GET logout, that is a security decision requiring separate review rather than a safe default.

### 5.4. Logout Without CSRF Must Not Drop a Valid Session

```java
@Test
void logoutWithoutCsrfDoesNotSilentlyLogOut()
        throws Exception {
    MvcResult login = mvc.perform(post("/login")
            .with(csrf())
            .param("username", "alice")
            .param("password", "test-password"))
        .andExpect(status().is3xxRedirection())
        .andReturn();
    MockHttpSession session = (MockHttpSession)
        login.getRequest().getSession(false);
    assertNotNull(session);

    mvc.perform(post("/logout").session(session))
        .andExpect(status().isForbidden());

    assertFalse(session.isInvalid());

    mvc.perform(get("/account").session(session))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("alice"));
}
```

This test catches a specific regression: if someone accidentally disables CSRF, a tokenless POST logout could actually destroy the session and make the test fail. **Do not misinterpret the `403` on a tokenless POST as an authorization error**; with a valid user/session, it is CSRF protection.

## 6. CSRF Round Trip: Fetching a Token from the Server and Submitting It

`with(csrf())` builds a valid request in MockMvc, yet does not prove a frontend can obtain a CSRF token from the server and send it back properly. When verifying browser-like form login, add a test going through the fixture's `GET /csrf` endpoint.

### 6.1. Reading the Token and Retaining the Pre-Login Session

```java
@Test
void csrfFromServerCanBeSubmittedWithSameSession()
        throws Exception {
    MvcResult issued = mvc.perform(get("/csrf"))
        .andExpect(status().isOk())
        .andReturn();

    MockHttpSession beforeLogin = (MockHttpSession)
        issued.getRequest().getSession(false);
    assertNotNull(beforeLogin);

    String csrfParam =
        JsonPath.read(issued.getResponse().getContentAsString(),
            "$.parameterName");
    String issuedToken =
        JsonPath.read(issued.getResponse().getContentAsString(),
            "$.token");

    MvcResult login = mvc.perform(post("/login")
            .session(beforeLogin)
            .param("username", "alice")
            .param("password", "test-password")
            .param(csrfParam, issuedToken))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession authenticated = (MockHttpSession)
        login.getRequest().getSession(false);
    assertNotNull(authenticated);

    mvc.perform(get("/account").session(authenticated))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("alice"));
}
```

`JsonPath` here is `com.jayway.jsonpath.JsonPath`, typically included in Spring Boot test dependencies. This test **does not use `with(csrf())` on the login request**: the token comes from an earlier GET and is submitted back with the same session.

Additional scenarios worth testing:

| Scenario | Outcome |
| --- | --- |
| Token from GET with matching session | Login processed if credentials are valid |
| Token altered by one character | `403`, no authentication created |
| Valid credentials without token | `403` if CSRF matcher applies |
| Token from session A sent in session B | Rejected per repository/session policy |
| Re-fetch CSRF after login/session rotation | New token works on logout |
| Expired session followed by old token | Does not restore authenticated session |

Spring Security may **clear or rotate the CSRF token upon authentication or logout**. Therefore, never reuse a pre-login token for all subsequent POSTs. Fetch the token bound to the current session and configured repository/handler.

### 6.2. Fetching a Fresh Token After Login, Then POSTing Logout

The snippet below continues from the test in section 6.1, reusing the `authenticated` variable:

```java
MvcResult csrfAfterLogin = mvc.perform(
        get("/csrf").session(authenticated))
    .andExpect(status().isOk())
    .andReturn();

String currentCsrf = JsonPath.read(
    csrfAfterLogin.getResponse().getContentAsString(),
    "$.token");
String parameter = JsonPath.read(
    csrfAfterLogin.getResponse().getContentAsString(),
    "$.parameterName");

mvc.perform(post("/logout")
        .session(authenticated)
        .param(parameter, currentCsrf))
    .andExpect(status().is3xxRedirection());

assertTrue(authenticated.isInvalid());
```

With `HttpSessionCsrfTokenRepository` and the default request handler, this checks repository/session/token handling across multiple requests instead of always relying on synthetic helpers. If the app uses `CookieCsrfTokenRepository` or an SPA CSRF header, preserve the exact configured cookie and header rather than forcing form parameters.

### 6.3. CSRF Tokens, OAuth2 State, and OIDC Nonce Serve Different Purposes

Form login uses CSRF tokens to prevent forged state-changing requests. In OAuth2/OIDC Login, additional protocol values exist: authorization request `state`, PKCE code verifier/challenge, and OIDC `nonce`. These values are not interchangeable.

`oauth2Login()` and `oidcLogin()` test controllers post-principal and **do not** prove redirect/callback/ID Token validation. To test real session-backed OAuth2/OIDC login, use a local IdP/JWKS stub and execute the authorization-code callback with valid `state`; still test CSRF on state-changing POSTs after login if session cookies are used.

## 7. Session Fixation: Checking the Session Before and After Login

A critical aspect of form login is **session fixation protection**. When an unauthenticated user holds session A, modern Servlet defaults typically change the session ID after successful authentication. The goal is to prevent a pre-login session ID from remaining valid as the key to an authenticated session.

A verification flow can:

1. Send GET `/csrf` to establish a pre-login session.
2. Record `String oldId = session.getId()`.
3. POST `/login` with that session and valid CSRF.
4. Retrieve the post-login session and compare `getId()` with `oldId` according to the **configured** session fixation strategy.
5. Use the post-login session to GET the resource, then logout and assert invalidation.

With Servlet containers supporting `changeSessionId()`, a `MockHttpSession` may be the same Java object while **its ID has changed**. Save the old ID string **before** authentication:

```java
String oldId = beforeLogin.getId();

MvcResult login = mvc.perform(post("/login")
        .session(beforeLogin)
        .param("username", "alice")
        .param("password", "test-password")
        .param(csrfParam, issuedToken))
    .andExpect(status().is3xxRedirection())
    .andReturn();

MockHttpSession current = (MockHttpSession)
    login.getRequest().getSession(false);
assertNotNull(current);
assertNotEquals(oldId, current.getId());
```

Asserting the ID changed holds only when the app has enabled the corresponding session fixation strategy. With `newSession` or a custom session repository, match your tests to the specific contract; if a project intentionally disables fixation protection, evaluate that risk rather than silently deleting tests.

Observing a changed session ID after login **is not enough** to prove the container rejects the old cookie ID over the network. That requires an HTTP-level test; also verify the client receives the new cookie and sends it on subsequent requests.

## 8. Testing Old Session Cookie Replay on a Real Server

With `@SpringBootTest(webEnvironment = RANDOM_PORT)` or an equivalent HTTP test environment, use Java `HttpClient`/`RestClient`, `WebTestClient.bindToServer()`, or an HTTP client with a cookie jar. This layer is needed when testing **cookies and session IDs traveling over TCP like a browser**.

### 8.1. Required HTTP Sequence

```text
1. GET /csrf or GET /login:
   - retain Set-Cookie: JSESSIONID=...
   - extract CSRF token from response per UI contract.

2. POST /login:
   - send Cookie: JSESSIONID=... from step 1
   - send Content-Type: application/x-www-form-urlencoded
   - send username, password, and CSRF token
   - disable automatic redirect following when checking Location/Set-Cookie
   - store the POST-login session cookie, since the session ID may have rotated.

3. GET /account:
   - send post-login session cookie
   - expect 200 + user alice.

4. GET current CSRF token, POST /logout:
   - use the active logged-in session cookie
   - send CSRF token per configured header/parameter
   - verify redirect and any Set-Cookie invalidation.

5. GET /account with the pre-logout cookie ID:
   - expect re-authentication prompt.
   - must not see alice's content.

6. GET /account with the pre-login cookie:
   - must likewise not restore an authenticated session.
```

**Do not claim that a `Set-Cookie` header on logout alone is sufficient.** A session may be invalidated in the server store while a stale cookie ID still exists in a client until cleared/replaced. The security contract is that requests carrying the old ID **cannot access protected resources**.

### 8.2. Java HttpClient Skeleton for Old Cookie Verification

```java
HttpClient http = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

// serverBaseUrl points to the test app's @LocalServerPort.
// oldSessionCookie was captured from Set-Cookie before logout.
HttpRequest afterLogout = HttpRequest.newBuilder()
    .uri(URI.create(serverBaseUrl + "/account"))
    .header("Cookie", oldSessionCookie)
    .GET()
    .build();

HttpResponse<String> response =
    http.send(afterLogout, HttpResponse.BodyHandlers.ofString());

assertEquals(302, response.statusCode());
assertTrue(response.headers()
    .firstValue("Location").orElse("")
    .contains("/login"));
```

This is the **final verification snippet** in the HTTP sequence above, not a standalone runnable test. Bootstrapping the server, capturing the right cookie, completing login/logout, and disabling automatic redirects must happen beforehand. If the app uses an API entry point returning `401` instead of a form-login redirect, update the assertions to match the endpoint contract.

Parse cookies carefully: `Set-Cookie` carries attributes (Path/HttpOnly/SameSite/Expires), while the `Cookie` request header must contain only the `name=value` pair, never the full `Set-Cookie` attribute string. Never log real session IDs in CI logs or reports.

## 9. WebFlux: Retaining WebSession with WebTestClient

WebFlux also supports form login and logout, but uses `SecurityWebFilterChain`, `WebSession`, and the Reactor Context instead of the Servlet `HttpSession`/ThreadLocal model. Do not try to pass `MockHttpSession` to `WebTestClient`.

### 9.1. Reactive Security Fixture

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveFormSessionSecurity {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(
                    HttpMethod.GET, "/account").hasRole("MEMBER")
                .anyExchange().denyAll())
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    MapReactiveUserDetailsService reactiveUsers(
            PasswordEncoder encoder) {
        UserDetails alice = User.withUsername("alice")
            .password(encoder.encode("test-password"))
            .roles("MEMBER")
            .build();
        return new MapReactiveUserDetailsService(alice);
    }
}
```

Reactive controller:

```java
@RestController
class ReactiveAccountController {

    @GetMapping("/account")
    Mono<Map<String, String>> account(Mono<Principal> principal) {
        return principal.map(p ->
            Map.of("username", p.getName()));
    }
}
```

This handles the principal using Reactor-friendly WebFlux argument binding instead of accessing ThreadLocal `SecurityContextHolder` inside the controller. If the controller needs authorities or claims, retrieve the Authentication/principal reactively or use `ReactiveSecurityContextHolder` in the pipeline.

### 9.2. WebTestClient Bound to Application Context

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK,
    properties = "spring.main.web-application-type=reactive")
class FormSessionLifecycleReactiveIT {

    @Autowired ApplicationContext applicationContext;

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

The test assumes the Reactive configuration and controller from section 9.1 are loaded in the Spring context. When a project has both Servlet and Reactive starters, check the resolved web application type and active security chain; `MockMvc` does not exercise WebFlux's `SecurityWebFilterChain`.

### 9.3. Form Login and Retaining the SESSION Cookie

```java
@Test
void reactiveLoginSessionLogoutThenDeny() {
    client.get()
        .uri("/account")
        .exchange()
        .expectStatus().is3xxRedirection();

    EntityExchangeResult<byte[]> login = client
        .mutateWith(SecurityMockServerConfigurers.csrf())
        .post()
        .uri("/login")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(BodyInserters.fromFormData(
            "username", "alice")
            .with("password", "test-password"))
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectBody()
        .returnResult();

    ResponseCookie cookie =
        login.getResponseCookies().getFirst("SESSION");
    assertNotNull(cookie);
    String sessionId = cookie.getValue();

    client.get()
        .uri("/account")
        .cookie("SESSION", sessionId)
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.username").isEqualTo("alice");

    client.mutateWith(SecurityMockServerConfigurers.csrf())
        .post()
        .uri("/logout")
        .cookie("SESSION", sessionId)
        .exchange()
        .expectStatus().is3xxRedirection();

    client.get()
        .uri("/account")
        .cookie("SESSION", sessionId)
        .exchange()
        .expectStatus().is3xxRedirection();
}
```

By default in WebFlux, `WebSession` is identified by the cookie named `SESSION`; this name can change with a custom `WebSessionIdResolver`. Unlike MockMvc, the client must forward the cookie across requests via `.cookie(...)` (or an appropriate cookie jar). `mutateWith(csrf())` is a test helper when bound to an application context; it does not prove the full lifecycle of extracting a token from a real response.

**Limitation of this snippet:** Requires a WebFlux application with the exact form login/logout filters and session persistence of the fixture; review the cookie name if the resolver is customized. To test browser-like CSRF round trips, expose and fetch the CSRF token via GET from the WebFlux server and POST with the same session/token rather than relying solely on the mutator.

### 9.4. Fetching a Real Reactive CSRF Token Instead of Always Using the Mutator

WebFlux can expose the CSRF token in an exchange attribute as a publisher. A **fixture-only** endpoint can do:

```java
@GetMapping("/csrf")
Mono<Map<String, String>> csrf(ServerWebExchange exchange) {
    Mono<CsrfToken> token =
        exchange.getAttribute(CsrfToken.class.getName());
    if (token == null) {
        return Mono.error(new IllegalStateException(
            "Missing CsrfWebFilter attribute"));
    }
    return token.map(value -> Map.of(
        "token", value.getToken(),
        "headerName", value.getHeaderName(),
        "parameterName", value.getParameterName()));
}
```

To use this endpoint, permit `GET /csrf` in the fixture's security configuration. The test then retains the session cookie/token and sends the right header/parameter in the POST. When using a custom CSRF request handler/repository, assert the **version-accurate** contract; never assume raw tokens, masked tokens, and cookie values are identical.

## 10. Distinguishing Login, Session, CSRF, and Authorization Failures with Control Cases

| Symptom | Possible Cause | Control Test to Distinguish |
| --- | --- | --- |
| POST /login returns `403` | Missing/invalid CSRF | Add valid token while keeping credentials unchanged |
| POST /login redirects to `/login?error` | Wrong password, provider failure, disabled user | Keep valid CSRF; inspect user store/encoder |
| POST /login succeeds but GET /account redirects | Session/cookie not passed, wrong session repository, different chain | Pass `.session(session)` or real cookie from login response |
| GET /account returns `403` after login | Authenticated but missing `ROLE_MEMBER` | Inspect authorities and `hasRole`/`hasAuthority` |
| Logout returns `403` | Missing/invalid CSRF token | Fetch valid token for the active logged-in session |
| Logout redirects yet GET /account still returns 200 | Session/context not cleared; test injected user | Remove `@WithMockUser` on post-logout request; verify invalidation |
| New request gives 302 yet old cookie still works | Session ID replay not tested | HTTP test sending old cookie after logout |
| Test passes with `with(user("alice"))` | Principal mocked, no real login | Run POST login/password and session-backed GET |
| Fails only across multiple nodes | Sticky session/Redis/cookie domain mismatch | Integration test session repository and real LB/proxy |
| Reactive test passes yet production drops login | Cookie/WebSession not preserved across exchanges | Send `SESSION` cookie and verify session store |
| Old CSRF fails after login | CSRF authentication strategy rotated/cleared token | Fetch fresh CSRF for the post-login session |
| GET /logout returns 200 yet user stays logged in | Confirmation page, logout not processed | Send POST /logout with CSRF |

### 10.1. HTTP Status Is Not Enough; Check Data and Side Effects

If a protected endpoint is a POST, add a verification that the guarded service did not run:

```java
@Test
void anonymousCannotUpdateAccount() throws Exception {
    mvc.perform(post("/account/settings")
            .with(csrf()))
        .andExpect(status().is3xxRedirection());

    verifyNoInteractions(settingsWriter);
}
```

This example is a **test snippet**: it requires an `/account/settings` endpoint, a policy requiring login, and a mocked `settingsWriter`. Supplying valid CSRF intentionally ensures the anonymous request is blocked **for lacking authentication** rather than blocked early by CSRF. On `GET /account`, verify Alice's data is not returned once the session is invalidated.

### 10.2. Do Not Share Mutable SecurityContext Across Tests

Some tests fail because code calls `SecurityContextHolder.setContext(...)` manually without cleanup; JUnit reuses the thread and the stale principal persists. When using `@WithMockUser`, let the Spring Security Test listener manage the lifecycle; when populating the context manually, clear it in `try/finally`. In WebFlux, Reactor Context is tied to each subscription; never share a static `Authentication` across requests or expect Servlet ThreadLocals to propagate automatically across schedulers.

If logout works yet a subsequent test still sees Alice, check for test state contamination before concluding the production session repository is broken.

## 11. Session Fixation, Concurrency, and Advanced Scenarios

A thorough suite should add the following scenarios based on product scope:

1. **Session fixation:** login rotates the session ID per strategy; the pre-login ID grants no access post-login.
2. **Two accounts:** Alice and Bob hold separate sessions; requests with Alice's cookie never return Bob.
3. **Session expiration:** an expired session cannot be revived simply because the client replays an old cookie.
4. **Concurrent sessions:** if session limits exist, a new login affects older sessions according to testable policy.
5. **Remember-me:** after logout, confirm remember-me cookies are revoked/cleared per config rather than only invalidating `HttpSession`.
6. **OAuth2 authorized clients:** if login is tied to an OAuth2 client, user authorized-client/token cleanup on logout may need explicit verification.
7. **Custom logout:** verify logout handler success/failure behavior; never leave the session active on exception.
8. **Distributed session store:** Redis/JDBC sessions, cookie path/domain, proxy headers, and load balancers can alter cross-node behavior.
9. **Logout CSRF:** if CSRF is disabled for stateless APIs while session UI still uses cookies, POST logout belongs to the right chain and remains CSRF-protected.
10. **Audit:** login/logout events record the right principal and event without logging passwords, session IDs, or CSRF tokens.

### 11.1. Why Not Replace Session Tests with Mock JWTs?

A JWT Resource Server typically authenticates **each request from a Bearer token** without necessarily creating a login session. `jwt()`/`mockJwt()` tests prove authorization when a request carries a mock JWT principal; they do not prove `POST /login` saves `SecurityContext` or `POST /logout` invalidates an issued JWT.

Stateless JWTs require explicit revocation/denylist or expiration policies if logout must invalidate a token before expiry. Never treat invalidating an `HttpSession` as automatic revocation of a Bearer JWT. Similarly, `oidcLogin()`/`mockOidcLogin()` sets an authenticated OIDC principal without simulating token exchange/callbacks or global browser session logout.

## 12. Complete Hands-On Exercise

Build the same problem across both stacks:

- **Servlet:** `SecurityFilterChain` + formLogin/logout + CSRF + `InMemoryUserDetailsManager` + `MockMvc`.
- **Reactive:** `SecurityWebFilterChain` + formLogin/logout + CSRF + `MapReactiveUserDetailsService` + `WebTestClient`.
- Include at least two accounts: Alice with `ROLE_MEMBER` and Bob with lower privileges; never share a session between them.
- The `GET /account` resource returns only the username of the currently logged-in session, never tokens or session IDs.

Execute in order:

1. **Anonymous:** GET the resource before login → redirects to login, returns no data.
2. **Failed login:** POST form with wrong password and valid CSRF → authentication failure; GET with the same session (if any) remains denied.
3. **Login missing CSRF:** POST form with right password and no token → rejected before authentication.
4. **Successful login:** POST form with valid credentials and CSRF → redirect; capture the post-login session.
5. **Session continuity:** GET the resource with that same session/cookie → 200, username Alice.
6. **Post-login CSRF:** fetch the current token, POST logout without token → 403, user still allowed; POST with token → logout succeeds.
7. **Session invalidation:** with MockMvc assert the session is invalidated; with WebTestClient send the old `SESSION` cookie and verify login is required again.
8. **Real replay:** over a random-port server, resend the logged-out session cookie → cannot access the resource.
9. **Session fixation:** compare session IDs before/after login per policy, without confusing the session object with its ID.
10. **Cross-user:** Alice and Bob hold distinct sessions; no principal or permission leaks between the two request sequences.
11. **Boundary notes:** explain why `@WithMockUser` does not replace real form login, why the `csrf()` helper does not replace a browser round trip, and why OIDC/JWT logout is a separate problem.

### 12.1. Evaluation Criteria

| Criterion | Minimum Evidence |
| --- | --- |
| Authentication | POST /login hits real test provider/encoder; wrong password is denied |
| CSRF | Missing token is blocked; valid token allows login/logout to proceed |
| Session | Post-login GET /account uses the **session/cookie issued by login** |
| Principal | Body returns the actual logged-in user, not an identity from `@WithMockUser` |
| Logout | POST /logout includes CSRF, session is invalidated, not just a redirect check |
| Post-logout | Anonymous is denied; logged-out cookie is rejected by the server |
| Isolation | Alice/Bob never share sessions; previous user does not leak into next request |
| HTTP contract | Statuses/redirects match configuration rather than hardcoding wrong expectations for custom apps |
| Test fidelity | Distinguishes MockMvc session objects, WebSession cookies, and real HTTP containers |
| Safety | Never logs credentials, tokens, or session IDs; no side effects on denial |

## 13. Pre-Completion Review Checklist

```text
[ ] SecurityFilterChain or SecurityWebFilterChain is genuinely loaded
[ ] Form login is not bypassed with @WithMockUser/user()/mockUser()
[ ] Login request sends proper username/password parameters and CSRF
[ ] Wrong-password test includes valid CSRF so CSRF does not mask the error
[ ] Post-login session/cookie is captured accurately
[ ] Post-login GET resource reuses the exact same session/cookie
[ ] Response reflects the right principal and leaks no other user's data
[ ] Logout uses POST and CSRF per policy
[ ] Logout without CSRF does not silently drop the session
[ ] Post-logout session is invalidated or store clears state properly
[ ] Unauthenticated GET resource is denied or redirected
[ ] HTTP test replaying old cookie cannot access the resource
[ ] Session fixation considered if the app uses session ID migration
[ ] Negative, positive, and no-side-effect cases included where appropriate
[ ] Session/test state and Reactor Context do not leak across cases
[ ] CSRF token, OAuth2 state, and OIDC nonce are not conflated
[ ] Mock principal helpers are not used to claim JWT/OIDC protocols are tested
```

**Remember:** The strongest evidence of working form login is not a `302` after POST, but **an authenticated session actually working on the next request and then ceasing to work after logout**. On Servlet, explicitly carry `MockHttpSession` when using MockMvc; on Reactive, carry the `WebSession` cookie when using WebTestClient; and when you must prove old cookies cannot be reused, run an HTTP test against a live server. Keep authentication, CSRF, session lifecycle, and authorization separated so every assertion proves the exact security mechanism under test.
