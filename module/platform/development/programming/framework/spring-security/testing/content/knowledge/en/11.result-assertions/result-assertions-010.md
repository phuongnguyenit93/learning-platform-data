# Verifying Session, Cookie, or Repository State When Needed

## 1. When Should You Check Sessions and Where `Authentication` Is Stored?

A test can confirm the current request is authenticated via `authenticated()`, yet that alone does not prove the user stays logged in on the next request. For example, a login request returns 302 and carries an `Authentication` in its result; if `SecurityContext` is not saved properly, the next request may become anonymous.

Testing sessions and security-context storage verifies stateful behavior:

- After a successful login, a follow-up request using the same session still resolves the expected user.
- After logout, the session or authentication context can no longer grant access.
- The application's authentication cookie is issued with the proper attributes and sent back via the expected mechanism.
- `SecurityContextRepository` saves and loads `SecurityContext` according to the application's policy.
- Stateless APIs do not accidentally depend on an HTTP session to retain `Authentication`.
- In WebFlux, `WebSession` and the Reactive repository preserve context across multiple requests as configured.

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson in the **Result Assertions** chapter extends single-request assertions to **multi-request lifecycles**.

Not every endpoint needs a session. Stateless Bearer-token APIs typically authenticate each request independently; in that case, what needs proving may be that no session is created or used to store `SecurityContext`. Choose checks based on the actual architecture.

## 2. Distinguishing Session, Cookie, and Repository

| Component | Role | Example |
| --- | --- | --- |
| HTTP session | Server-side state tied to a client across multiple requests | `HttpSession`, `MockHttpSession` |
| Cookie | Data the client sends back so the server recognizes the session or authentication info | `JSESSIONID`, application cookie `APP_AUTH` |
| `SecurityContextRepository` | Mechanism to load/save `SecurityContext` across requests | `HttpSessionSecurityContextRepository`, `NullSecurityContextRepository` |
| Spring Session `SessionRepository` | Persists sessions to a backend such as Redis or JDBC | Redis/JDBC repository |

A session cookie usually carries only a session ID. `Authentication` data is stored server-side in the session through `SecurityContextRepository`; you should not assume the entire `Authentication` object is sent to the browser in a cookie.

`SecurityContextRepository` is not the same as Spring Session's `SessionRepository`:

- `SecurityContextRepository` manages the security context lifecycle.
- Spring Session's `SessionRepository` manages session data and the backing store.
- An application can use the default HTTP session without Spring Session, or swap the session backend to Redis/JDBC while keeping the `SecurityContextRepository` logic unchanged.

General flow for a stateful Servlet application:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as Spring Security Filter Chain
    participant R as SecurityContextRepository
    participant S as HttpSession
    participant C as Controller
    B->>F: POST /login with credentials
    F->>R: saveContext(Authentication)
    R->>S: save SecurityContext
    F-->>B: redirect + session cookie
    B->>F: GET /api/me + session cookie
    F->>R: load SecurityContext
    R->>S: read SecurityContext
    R-->>F: saved Authentication
    F->>C: authenticated request
    C-->>B: identity-based response
~~~

In MockMvc, we can test the same session across multiple requests without running a real browser. In WebFlux, the equivalent mechanism uses `WebSession` and the Reactive repository.

## 3. Session Creation Policies in Spring Security

`SessionCreationPolicy` controls how Spring Security uses HTTP sessions:

| Policy | Behavior | Typical Use Case |
| --- | --- | --- |
| `ALWAYS` | Always creates a session | Application explicitly requires a session for every request |
| `IF_REQUIRED` | Creates only when needed | Stateful web applications |
| `NEVER` | Does not create a session itself, but may use an existing one | Another system creates the session and Security reuses it |
| `STATELESS` | Does not create or use an HTTP session to obtain `SecurityContext` | REST APIs authenticating each request independently via tokens |

Stateful configuration:

~~~java
http.sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED));
~~~

Stateless configuration:

~~~java
http.sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.STATELESS));
~~~

`STATELESS` means Spring Security does not use an HTTP session to store/restore `SecurityContext`. It does not prevent every application component from creating a session for another purpose. If you want to verify a request creates no session, ensure controllers, request caches, CSRF repositories, and custom filters do not unexpectedly create one.

- `IF_REQUIRED` does not guarantee every request creates a session.
- `NEVER` can still read an existing session and any `SecurityContext` stored inside it.
- `STATELESS` typically pairs with `NullSecurityContextRepository` and a stateless request cache, though you should check the actual filter chain configuration.
- Spring Security's session policy and the container/Spring Session storage mechanism are two distinct configuration layers.

## 4. Testing Session Persistence Across Two Requests with MockMvc

### 4.1. Setting Up the Form Login Application

Suppose the application has form login and an endpoint reading user info:

~~~java
@Configuration
class WebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http.authorizeHttpRequests(auth -> auth
                    .requestMatchers("/login", "/assets/**").permitAll()
                    .requestMatchers("/api/me").authenticated()
                    .anyRequest().permitAll()
                )
                .formLogin(Customizer.withDefaults())
                .build();
    }

    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
            User.withUsername("mai")
                .password("{noop}secret")
                .roles("USER")
                .build()
        );
    }
}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/api")
class AccountController {

    @GetMapping("/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }
}
~~~

The classes must lie within the application's component scan scope. `{noop}` is only for demo data; real applications need an appropriate `PasswordEncoder`.

MockMvc setup:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class SessionPersistenceTest {

    @Autowired
    MockMvc mockMvc;
}
~~~

`@AutoConfigureMockMvc` integrates the Spring Security filter chain. If you build MockMvc manually with `webAppContextSetup(context)`, apply `springSecurity()`.

### 4.2. Logging In and Sending the Next Request with the Same `MockHttpSession`

`formLogin()` creates a login request matching the configured form login. After a successful login, extract the session from the result request and pass it to the next request:

~~~java
@Test
void authenticatedSessionIsReusedOnNextRequest() throws Exception {
    MvcResult loginResult = mockMvc.perform(
                    formLogin().user("mai").password("secret"))
            .andExpect(status().is3xxRedirection())
            .andExpect(authenticated().withUsername("mai"))
            .andReturn();

    MockHttpSession session =
            (MockHttpSession) loginResult.getRequest().getSession(false);

    assertThat(session).isNotNull();

    mockMvc.perform(get("/api/me").session(session))
           .andExpect(status().isOk())
           .andExpect(authenticated().withUsername("mai"))
           .andExpect(jsonPath("$.username").value("mai"));
}
~~~

This test has two independent requests:

1. The first request sends credentials and establishes the logged-in state.
2. The second request does not resend username/password; it uses the same `MockHttpSession` so Spring Security restores the `Authentication`.

If the second request still resolves username `mai`, that is integration evidence that `SecurityContext` was saved and reloaded through the configured session mechanism. This is stronger than only calling `authenticated()` on the initial login request.

`MockHttpSession` is Spring Test's simulated session object. In MockMvc, pass the session with `.session(session)` to verify session state. You do not need to manually craft a `Cookie: JSESSIONID` header for this case.

### 4.3. Checking That No Session Is Created When Unneeded

~~~java
@Test
void publicRequestDoesNotCreateSession() throws Exception {
    MvcResult result = mockMvc.perform(get("/public"))
            .andExpect(status().isOk())
            .andReturn();

    assertThat(result.getRequest().getSession(false)).isNull();
}
~~~

This test holds only when the entire filter chain and endpoint do not require a session. If CSRF, request cache, or an application component creates a session, the outcome may differ.

## 5. Testing Session Fixation on Login

Session fixation occurs when an attacker knows a victim's session ID beforehand and tries to keep the victim using that same ID after logging in. Spring Security provides session fixation protection; on Servlet 3.1+ containers, the default strategy typically changes the session ID upon successful authentication.

You can verify the ID change when the application uses the `changeSessionId` strategy:

~~~java
@Test
void sessionIdChangesAfterAuthentication() throws Exception {
    MockHttpSession preLoginSession = new MockHttpSession();
    String originalId = preLoginSession.getId();

    MvcResult loginResult = mockMvc.perform(
                    formLogin()
                        .user("mai")
                        .password("secret")
                        .session(preLoginSession))
            .andExpect(status().is3xxRedirection())
            .andExpect(authenticated().withUsername("mai"))
            .andReturn();

    MockHttpSession authenticatedSession =
            (MockHttpSession) loginResult.getRequest().getSession(false);

    assertThat(authenticatedSession).isNotNull();
    assertThat(authenticatedSession.getId()).isNotEqualTo(originalId);
}
~~~

This test assumes the application keeps the pre-login session and uses a session fixation strategy that changes the ID. If the application configures `newSession` or another strategy, verify the corresponding behavior. Do not assert an ID change if the application deliberately disables session fixation protection.

## 6. Testing Logout and Session Termination

Logout must clear `SecurityContext` and perform configured session-termination actions. With default form login, Spring Security typically handles logout via `POST /logout` and requires a CSRF token.

~~~java
@Test
void logoutClearsAuthentication() throws Exception {
    MvcResult loginResult = mockMvc.perform(
                    formLogin().user("mai").password("secret"))
            .andExpect(authenticated().withUsername("mai"))
            .andReturn();

    MockHttpSession session =
            (MockHttpSession) loginResult.getRequest().getSession(false);

    assertThat(session).isNotNull();

    mockMvc.perform(logout().session(session))
           .andExpect(status().is3xxRedirection())
           .andExpect(unauthenticated());
}
~~~

The matcher on the logout result confirms the logout request no longer holds an authenticated `Authentication`. If the application customizes the logout URL, success handler, or JSON response, adjust the status and response assertions to match the actual contract.

To test a request after logout, send a fresh request without reusing the invalidated session state, or use an integration test with a real client cookie jar. Do not rely on an already-invalidated `MockHttpSession` object to simulate every behavior of a real servlet container when a browser resends an old session ID.

Additional logout actions often worth verifying when used by the application:

- Custom authentication cookie: cookie is deleted or expired per contract.
- Remember-me: remember-me cookie is cleared.
- Token revocation: refresh token or server-side token record is revoked.
- Spring Session: session is invalidated or deleted from the repository.
- Custom logout handler: cache, audit, or token store is updated properly.

## 7. Cookies in MockMvc: Distinguishing `JSESSIONID` from Application Cookies

### 7.1. MockMvc Manages Sessions with `MockHttpSession`

In a real Servlet server, browsers send the session ID via a cookie commonly named `JSESSIONID`. However, MockMvc simulates requests/responses in memory rather than running a real browser or servlet container over sockets. Responses do not necessarily emit a `JSESSIONID` cookie identical to deployment environments.

For session persistence tests, using:

~~~java
mockMvc.perform(get("/api/me").session(session))
~~~

is the direct way to reuse the simulated session. Do not manually construct a `JSESSIONID` cookie from a session ID and treat it as an end-to-end container test.

If you need to test a cookie **issued by the application itself** (such as `APP_AUTH`, `refresh_token`, or a remember-me cookie), inspect the response cookie and send that cookie back in the subsequent request.

### 7.2. Checking Application Cookie Attributes

Suppose a login endpoint or custom filter issues an `APP_AUTH` cookie:

~~~java
@Test
void authenticationCookieHasExpectedSecurityAttributes() throws Exception {
    MvcResult result = mockMvc.perform(post("/test/auth-cookie")
                    .with(csrf()))
            .andExpect(status().isOk())
            .andReturn();

    Cookie cookie = result.getResponse().getCookie("APP_AUTH");

    assertThat(cookie).isNotNull();
    assertThat(cookie.isHttpOnly()).isTrue();
    assertThat(cookie.getSecure()).isTrue();
    assertThat(cookie.getPath()).isEqualTo("/");
    assertThat(result.getResponse().getHeader(HttpHeaders.SET_COOKIE))
            .contains("SameSite=Strict");
}
~~~

This example assumes a `/test/auth-cookie` test-fixture endpoint that issues the cookie with those attributes. Real cookies must be configured for HTTPS when `Secure=true`; check `SameSite` via `Set-Cookie` because the Servlet `Cookie` API varies across versions for this attribute.

| Attribute | Meaning |
| --- | --- |
| `HttpOnly` | Client-side JavaScript cannot read the cookie via `document.cookie` |
| `Secure` | Browser only sends the cookie over HTTPS connections |
| `SameSite` | Restricts sending the cookie in cross-site contexts |
| `Path` | Restricts request paths that receive the cookie |
| `Max-Age` / `Expires` | Defines the cookie lifetime |
| `Domain` | Restricts hosts that receive the cookie |

Choose `SameSite=Lax`, `Strict`, or `None` based on your login flow and cross-site integration; `SameSite=None` requires `Secure` under modern browser rules.

### 7.3. Resending the Application Cookie

If the application's authentication filter reads the `APP_AUTH` cookie, retrieve the cookie from the previous response and send it back:

~~~java
@Test
void applicationCookieCanBePresentedOnNextRequest() throws Exception {
    MvcResult issueResult = mockMvc.perform(post("/test/auth-cookie")
                    .with(csrf()))
            .andExpect(status().isOk())
            .andReturn();

    Cookie authCookie = issueResult.getResponse().getCookie("APP_AUTH");
    assertThat(authCookie).isNotNull();

    mockMvc.perform(get("/api/me").cookie(authCookie))
           .andExpect(status().isOk())
           .andExpect(authenticated().withUsername("mai"));
}
~~~

This test works only if the application has a mechanism to read and verify the `APP_AUTH` cookie. Spring Security does not automatically treat arbitrary cookies as `Authentication`. If the cookie contains a JWT, the application's filter/resolver must extract the token, verify it, and create an `Authentication` before authorization runs.

For cookies holding refresh tokens, separately test the refresh endpoint, rotation, expiration, and revocation according to your token design.

## 8. Verifying `SecurityContextRepository` When Needed

### 8.1. What Does the Repository Do?

`SecurityContextRepository` is the abstraction for saving and loading `SecurityContext`:

| Repository | Primary Behavior | When Used |
| --- | --- | --- |
| `HttpSessionSecurityContextRepository` | Stores `SecurityContext` in the HTTP session | Stateful Servlet applications |
| `RequestAttributeSecurityContextRepository` | Stores context in request attributes for dispatches within the same request | Preserving context across error/async dispatches |
| `NullSecurityContextRepository` | Does not save/restore context | Stateless `SecurityContext` |
| `DelegatingSecurityContextRepository` | Combines multiple repositories | Default Servlet config often combines request attributes and HTTP session |

In modern Spring Security versions, `SecurityContextHolderFilter` loads context from the repository; saving the context is performed explicitly by the authentication mechanism or configured component. When building a custom authentication mechanism, ensure it saves the context through the repository according to the proper lifecycle.

### 8.2. Prefer Round-Trip Testing

The most valuable integration check is usually:

1. Send a successful login request.
2. Capture the issued session or cookie.
3. Send a new request carrying that session state.
4. Assert that the username/authorities are restored.

This test proves the repository's public contract: saved context can be loaded on a later request. It does not depend on internal session attribute names or implementation details.

Avoid reading internal attributes such as `SPRING_SECURITY_CONTEXT` directly to prove the application works. Use a follow-up request and result matchers instead.

### 8.3. When You Need to Verify a Custom Repository Was Called

If the application implements a custom `SecurityContextRepository` and you need to confirm it receives save calls, you can use a spy in tests. Suppose the repository is declared as its own bean and wired into the filter chain:

~~~java
@Bean
HttpSessionSecurityContextRepository securityContextRepository() {
    return new HttpSessionSecurityContextRepository();
}

@Bean
SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        HttpSessionSecurityContextRepository repository) throws Exception {

    return http
            .securityContext(context -> context
                    .securityContextRepository(repository))
            .authorizeHttpRequests(auth -> auth
                    .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
}
~~~

With Spring Framework 6.2+ you can use `@MockitoSpyBean`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class RepositoryInteractionTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoSpyBean
    HttpSessionSecurityContextRepository repository;

    @Test
    void successfulLoginSavesAuthenticatedContext() throws Exception {
        mockMvc.perform(formLogin().user("mai").password("secret"))
               .andExpect(status().is3xxRedirection())
               .andExpect(authenticated().withUsername("mai"));

        verify(repository, atLeastOnce()).saveContext(
                argThat(context -> context.getAuthentication() != null),
                any(HttpServletRequest.class),
                any(HttpServletResponse.class));
    }
}
~~~

Mockito/AssertJ and Servlet API imports are omitted. For older Spring Boot versions without `@MockitoSpyBean`, use the corresponding spy-bean mechanism for that version.

A spy confirms `saveContext` was called; it does not prove on its own that data can be restored on subsequent requests. When session persistence is the requirement, prefer the round-trip test in section 4.2. Do not over-verify invocation counts or internal details unless they are part of the custom repository's contract.

### 8.4. Spring Session Repository vs. `SecurityContextRepository`

When using Spring Session to persist sessions to Redis/JDBC, the backend repository manages session records. `SecurityContextRepository` still controls how `SecurityContext` attaches to the session. An integration test can log in, retain the session ID/cookie, and send a follow-up request to prove data is restored through the configured backend.

Do not use unit tests mocking `SessionRepository` to conclude that Redis/JDBC round-trips work. To test the backend, write integration tests against the real repository configuration or an appropriate test container.

## 9. Verifying Stateless Applications Do Not Store `Authentication` in a Session

For a resource server API using JWT and `SessionCreationPolicy.STATELESS`, each request must carry a valid token. Tests can confirm that a request with a mocked JWT is permitted, while a subsequent request without a JWT remains anonymous and no session is used:

~~~java
@Test
void statelessJwtRequestDoesNotCreateOrReuseHttpSession() throws Exception {
    MvcResult authenticatedResult = mockMvc.perform(
                    get("/api/me").with(jwt()))
            .andExpect(status().isOk())
            .andExpect(authenticated())
            .andReturn();

    assertThat(authenticatedResult.getRequest().getSession(false)).isNull();

    mockMvc.perform(get("/api/me"))
           .andExpect(status().isUnauthorized())
           .andExpect(unauthenticated());
}
~~~

This example assumes the resource server is configured with `SessionCreationPolicy.STATELESS`, `/api/me` requires authentication, and request cache/CSRF do not create a session on `GET`. `jwt()` mocks `Authentication` for the first request; it does not verify a real JWT signature. The second test does not reuse `Authentication` and must be denied.

If a stateless request still creates a session, inspect custom filters, request cache, CSRF token repository, or controllers. Do not blame `SecurityContextRepository` for every session creation.

## 10. WebFlux: `WebSession` and Reactive Repositories

Reactive applications use `WebSession` instead of Servlet `HttpSession`. Spring Security Reactive provides the `ServerSecurityContextRepository` abstraction; stateful setups typically use `WebSessionServerSecurityContextRepository`, whereas stateless configurations can use `NoOpServerSecurityContextRepository`.

When WebFlux uses a cookie-based `WebSession` ID resolver, the default cookie is usually named `SESSION`; applications may rename it or use a header resolver. `WebTestClient` should not be assumed to automatically persist cookies across independent exchanges like a browser. To test session continuity, capture the cookie from the login response and resend it in the next request.

~~~java
@Test
void reactiveLoginSessionIsReusedOnNextRequest() {
    EntityExchangeResult<byte[]> loginResult = webTestClient.post()
            .uri("/login")
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .body(BodyInserters.fromFormData("username", "mai")
                    .with("password", "secret"))
            .mutateWith(csrf())
            .exchange()
            .expectStatus().is3xxRedirection()
            .expectBody()
            .returnResult();

    ResponseCookie sessionCookie =
            loginResult.getResponseCookies().getFirst("SESSION");

    assertThat(sessionCookie).isNotNull();

    webTestClient.get()
            .uri("/api/me")
            .cookie("SESSION", sessionCookie.getValue())
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.username").isEqualTo("mai");
}
~~~

This is an example for WebFlux form login; endpoint, credentials, redirect, and cookie name must match the application's configuration. If using `HeaderWebSessionIdResolver` or a custom cookie name, send the corresponding header/cookie.

`mockUser()` on `WebTestClient` creates a test identity for the mutated exchange. Calling `mockUser()` again on the second request only proves both exchanges received a mocked user; it does not prove `WebSession` saved and restored `SecurityContext`. To test persistence, log in through the application's real flow and reuse the session cookie.

For stateless Reactive setups, use `NoOpServerSecurityContextRepository` and send a JWT on each request. `mockJwt()` is useful for testing authorization with a mocked identity, but does not verify token decoders or session storage.

## 11. Matrix for Choosing Assertions by Architecture

| Architecture | State to Verify | Appropriate Testing Approach |
| --- | --- | --- |
| Stateful Servlet form login | `Authentication` persists across requests | `MockHttpSession` from login result, resent via `.session(session)` |
| Servlet logout | Context cleared, session ended per policy | `logout()` and matcher verifying the logout result is no longer authenticated |
| Servlet custom auth cookie | Cookie issued and sent back | `getCookie(...)`, cookie attributes, and `.cookie(cookie)` |
| Stateless Servlet HTTP Basic | Each request authenticates from credentials | Send `httpBasic(...)` on every request; do not assume a session |
| Stateless Servlet JWT | `SecurityContext` not saved in `HttpSession` | `STATELESS`, request without JWT denied, verify no session if required by policy |
| Custom `SecurityContextRepository` | Save/load called and round-trip works | Multi-request integration test; spy when verifying interactions |
| Spring Session Redis/JDBC | Session persists across backend | Integration test with session ID/cookie and real backend |
| Stateful WebFlux form login | `SecurityContext` restored via `WebSession` | Log in, capture `SESSION` cookie, resend in follow-up request |
| Stateless WebFlux JWT | Context not stored in `WebSession` | `NoOpServerSecurityContextRepository`, JWT per request |

Do not add session tests for endpoints that authenticate each request independently when the architecture does not use sessions. In that case, focus tests on token validation, authorization, and lack of session reliance.

## 12. Common Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Login request is authenticated, next request is anonymous | `SecurityContext` not saved, session not resent, or repository not wired into filter chain | Check save/load and pass the same session/cookie |
| MockMvc lacks a `JSESSIONID` cookie | MockMvc does not run a real browser/container | Use `.session(MockHttpSession)` to test session persistence |
| Test uses `@WithMockUser` and concludes session persists | Annotation creates `SecurityContext` for the test rather than running login and saving session | Perform login and send the next request with the session |
| Cookie is present yet subsequent request is anonymous | Filter does not read cookie, token expired/invalid, or cookie sent to wrong path/domain | Check authentication resolver and cookie round-trip |
| Cookie lacks `HttpOnly`/`Secure`/`SameSite` | Cookie serializer or response handler omits attributes | Inspect `Set-Cookie` and cookie-issuing configuration |
| Stateless JWT still creates a session | Another filter/request cache/CSRF/controller creates a session | Audit the entire filter chain and session policy |
| Spy never sees `saveContext` | Wrong bean spied or authentication mechanism uses another repository | Check which bean is wired into `HttpSecurity` |
| Redis session test passes with mock but fails in production | Mock does not test the real backend | Run integration tests with a real repository/backend |
| Second WebFlux request loses login | `WebSession` ID not resent or resolver uses something other than the default cookie | Send the configured session cookie/header |

## 13. Hands-On Exercise

Using a form-login application and a JWT API, complete the following:

1. Log in with MockMvc, obtain the `MockHttpSession`, send a follow-up `/api/me` request with the same session, and assert the username is still `mai`.
2. Configure session fixation protection and verify the session ID changes after a successful login.
3. Call logout with the logged-in session, verify the logout request is no longer authenticated, and check that cookies/sessions are cleared per policy.
4. For an application-issued `APP_AUTH` cookie, verify `HttpOnly`, `Secure`, `SameSite`, `Path`, and cookie round-trip on the next request.
5. Configure a custom `SecurityContextRepository`; verify login calls `saveContext` and a follow-up request restores the expected `Authentication`.
6. Configure `SessionCreationPolicy.STATELESS`; verify a request with a mocked JWT is allowed, a follow-up request without a JWT is rejected, and no HTTP session is relied upon.
7. With WebFlux form login, capture the `SESSION` cookie after login and resend it to verify `WebSession` persistence. Compare that with using `mockUser()` on two independent exchanges.
8. If using Spring Session Redis/JDBC, write an integration test verifying session round-trips through the real backend.

**Completion criteria:** The learner distinguishes session, cookie, and repository; tests `SecurityContext` across multiple requests; knows when to use `MockHttpSession`, cookie round-trips, or repository spies; and does not confuse per-request mocked identities with persisted login sessions.

## Official References

- [Spring Security — SecurityContext Persistence](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html)
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Session Fixation Protection](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html#servlet-session-fixation)
- [Spring Security — Testing Spring MVC Applications](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Testing Form Login](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/form-login.html)
- [Spring Security — Reactive SecurityContext](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)

Examples omit routine imports. Depending on the snippet, you will need `HttpHeaders`, `MediaType`, `Cookie`, `MockHttpSession`, `MvcResult`, `Authentication`, `SecurityContextRepository`, `HttpServletRequest`, `HttpServletResponse`, `ResponseCookie`, `EntityExchangeResult`, `BodyInserters`, as well as MockMvc/SecurityMockMvc, Mockito, and AssertJ static imports.
