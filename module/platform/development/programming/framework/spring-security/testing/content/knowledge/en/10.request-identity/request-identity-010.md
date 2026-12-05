# Current Request Identity Differs from a Saved Login Session

A request can carry an identity attached specifically for a test, yet that does not mean the user has logged in or that a login session has been saved for the next request. This is a critical distinction when testing Spring Security: `.with(user(...))`, `.with(authentication(...))`, or `.with(securityContext(...))` prepares security state for a single `MockMvc` request; a stateful login session relies on saving and restoring `SecurityContext`, typically via an HTTP session.

This lesson belongs to the **Request Identity** chapter of the `SPRING_SECURITY_TESTING` module, where learners verify real authentication, authorization, and HTTP protection using `spring-security-test` in Servlet and Reactive applications. The content focuses on distinguishing request identity from session-bound identity, performing a real login in tests, resending `MockHttpSession`, testing logout, understanding session policies, and comparing with stateless APIs using bearer tokens.

## 1. Request Identity and Login Session Are Two Different Scopes

When Spring Security processes an HTTP request, application code typically reads `Authentication` from the current `SecurityContext`. However, that context can come from several sources:

- A Spring Security Test request post-processor attaches a mocked identity directly to the request.
- An HTTP authentication mechanism such as HTTP Basic or a Bearer token creates an authentication during request processing.
- `SecurityContextRepository` loads a saved context from a session or another store.
- A test annotation such as `@WithMockUser` configures context for a test method/class.

A **saved login session** is state that can be restored on a subsequent request according to the application's mechanism. In a stateful Servlet application, `HttpSessionSecurityContextRepository` typically stores the `SecurityContext` in an `HttpSession`. The browser sends a session cookie (commonly `JSESSIONID`) on the next request; the server uses that session to restore the context.

| Aspect | Request-specific identity | Identity from a saved session |
| --- | --- | --- |
| Source | `.with(user(...))`, `authentication(...)`, `securityContext(...)`, token/header | `SecurityContextRepository` loads context from session or store |
| Scope | The single request being built/tested | Multiple requests bound to the same session per configuration |
| Requires real login? | No, usually post-authentication mocking | Yes, if the goal is proving the login flow created a session |
| What must `MockMvc` do? | Attach post-processor to `perform(...)` | Extract and resend `MockHttpSession` on the next request |
| What it verifies | Authorization with a prepared principal/authorities | Login, saving context, restoring context, logout, and session policy |

A request returning `200` when using `.with(user("alice"))` only shows that the endpoint accepts the identity the test attached to that request. It does not prove Alice logged in, a session was created, or the next request will automatically recognize Alice.

## 2. Request Post-Processors Do Not Automatically Create Login Sessions

Example:

```java
mockMvc.perform(get("/api/me")
        .with(user("alice").roles("USER")))
    .andExpect(status().isOk());

// The next request does not automatically inherit user("alice").
mockMvc.perform(get("/api/me"))
    .andExpect(status().isUnauthorized()); // E.g. an API using HTTP Basic
```

The first request receives its own identity via `user("alice")`. This post-processor does not perform login and does not ask `UserDetailsService` to validate a password. Nor does it create a browser session that can be automatically reused by the second request.

The exact outcome of the unauthenticated request depends on the entry point. With HTTP Basic, unauthenticated requests typically receive `401`; with form login, they are typically redirected `302` to the login page. The takeaway is that **the second request does not automatically carry Alice's identity merely because the previous request used `user("alice")`**.

Similarly, the approaches below only prepare test data:

```java
mockMvc.perform(get("/api/me")
        .with(authentication(auth)));

mockMvc.perform(get("/api/me")
        .with(securityContext(context)));
```

They let you test authorization and controllers with a prepared authentication/context. To prove state persists across requests, test the actual session/repository mechanism.

## 3. `SecurityContextRepository` and HTTP Sessions

`SecurityContextRepository` is Spring Security's abstraction for loading and saving `SecurityContext` across requests. In stateful Servlet applications, the common implementation is `HttpSessionSecurityContextRepository`, which stores the context in the HTTP session.

The stateful flow can be illustrated as follows:

```mermaid
sequenceDiagram
    participant C as Client / MockMvc
    participant F as Security Filter Chain
    participant R as SecurityContextRepository
    participant S as HttpSession
    C->>F: POST /login + username/password
    F->>R: Create/save SecurityContext after authentication
    R->>S: Store context in session
    F-->>C: Response + session cookie
    C->>F: GET /api/me + same session
    F->>R: Load context from session
    R->>S: Read SecurityContext
    R-->>F: Saved Authentication
    F-->>C: 200 /api/me
```

In a stateful application using form login, a successful authentication filter and the configured context-saving mechanism persist the login state. Subsequent requests must send back the corresponding session. In a browser, the session cookie handles this; in `MockMvc`, you must explicitly resend `MockHttpSession`.

**Note on versions and configuration:** modern Spring Security may use `SecurityContextHolderFilter` with explicit context saving enabled. Standard configured authentication mechanisms handle saving the context per repository configuration. If you write a custom authentication filter and only call `SecurityContextHolder.setContext(...)`, do not assume the context was saved into the session; integrate `SecurityContextRepository` and save the context explicitly according to the active mode.

## 4. Example Stateful Configuration with Form Login

Suppose an application has two endpoints:

- `GET /api/me` requires an authenticated user.
- `GET /api/admin` allows only the `ADMIN` role.

We configure form login and an in-memory test user:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class StatefulSecurityConfiguration {

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(PasswordEncoder encoder) {
        UserDetails alice = User.withUsername("alice")
                .password(encoder.encode("correct-password"))
                .roles("USER")
                .build();

        return new InMemoryUserDetailsManager(alice);
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/me").authenticated()
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

Sample controller:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class StatefulController {

    @GetMapping("/api/me")
    String me(Authentication authentication) {
        return authentication.getName();
    }

    @GetMapping("/api/admin")
    String admin() {
        return "admin";
    }
}
```

Here Alice is created with the `USER` role, so she can access `/api/me` but cannot access `/api/admin`. The password is encoded with the configured `PasswordEncoder`; the login test sends the raw password `correct-password` so the authentication filter performs real matching.

The default form login configuration handles `POST /login` with `username` and `password` parameters. CSRF remains enabled by default, so login requests in tests require a valid CSRF token.

## 5. Logging In for Real and Resending the Same MockHttpSession

This is the key experiment proving that a session persisted the context. First, submit credentials through the login filter. After authentication succeeds, extract the session from the result's request and attach it to subsequent requests:

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class SavedLoginSessionTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void successfulLoginIsAvailableOnNextRequestWithSameSession()
            throws Exception {

        MvcResult loginResult = mockMvc.perform(post("/login")
                .param("username", "alice")
                .param("password", "correct-password")
                .with(csrf()))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        MockHttpSession session =
                (MockHttpSession) loginResult.getRequest().getSession(false);

        assertNotNull(session, "Login must create or retain a session");

        mockMvc.perform(get("/api/me").session(session))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));

        mockMvc.perform(get("/api/admin").session(session))
            .andExpect(status().isForbidden());
    }
}
```

The test above proves three things:

1. Credentials passed through `UsernamePasswordAuthenticationFilter` and were processed by `AuthenticationManager`.
2. The successful login request has a session containing security state saved per configuration.
3. A subsequent request sending the same `MockHttpSession` restores Alice's identity; authorization proceeds with role `USER`, so the admin endpoint returns `403`.

`status().is3xxRedirection()` matches form login's default success handler, which normally redirects to the default target URL. If the application uses a custom success handler or URL, adjust the assertion to match the actual response contract.

**Do not extract the session from login and forget `.session(session)`.** `MockMvc` is not a browser that automatically maintains a cookie jar across requests. Reattaching the session simulates the client sending the session cookie on the next request.

## 6. What Happens If the Session Is Not Resent?

A separate test can confirm that `MockMvc` does not automatically reuse a session created in another request:

```java
@Test
void requestWithoutSavedSessionHasNoLoginIdentity() throws Exception {
    mockMvc.perform(get("/api/me"))
        .andExpect(status().is3xxRedirection()); // Form login entry point
}
```

In this test there is no `@WithMockUser`, no `.with(user(...))`, and no `.session(session)`. Because the application uses form login, the anonymous request is redirected to the login page. For an API configured with HTTP Basic, the typical expectation is `401`.

This differs from a real browser that still sends the `JSESSIONID` cookie. In a stateful application, if the client sends a valid cookie for an active session, the server can reload the context and recognize the user. In tests, you must model that explicitly with `.session(session)` or an appropriate cookie setup.

## 7. Session Policy Shapes How Identity Is Restored

`SessionCreationPolicy` controls how Spring Security creates and uses HTTP sessions:

| Policy | Meaning | Impact on identity |
| --- | --- | --- |
| `IF_REQUIRED` | Creates a session when required | Suits stateful apps; context can be stored in the session |
| `ALWAYS` | Always creates a session | A session is created even if not yet needed |
| `NEVER` | Never creates a session, but can use an existing one | Can restore context from a client-supplied session |
| `STATELESS` | Neither creates nor uses a session to store security context | Every request must carry credentials/tokens per the authentication mechanism |

Traditional form-login applications typically use the default policy suited for creating sessions when needed. Stateless APIs typically configure `SessionCreationPolicy.STATELESS`.

Example stateless configuration:

```java
http
    .sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
    .oauth2ResourceServer(oauth2 -> oauth2
        .jwt(Customizer.withDefaults()));
```

With this configuration, do not write tests expecting a single Bearer token authentication to create a session and keep the next request logged in. Each request must supply a bearer token per policy. In MVC tests, `.with(jwt())` prepares JWT authentication for a single request; to test the real decoder/validator, send a bearer token through the filter chain under an appropriate test configuration.

## 8. Distinguishing Request Post-Processor, Session, and Bearer Token

The three approaches below can produce the same principal inside a controller, yet verify different behaviors:

| Testing approach | Example | What it verifies |
| --- | --- | --- |
| Direct identity injection | `get("/api/me").with(user("alice"))` | Authorization with a prepared test identity |
| Restoring from session | `get("/api/me").session(session)` | Repository/session loading context saved from a prior login |
| Per-request bearer authentication | `Authorization: Bearer ...` header or `with(jwt())` | Bearer authentication path; `jwt()` typically only simulates post-authentication state |

Do not use `.with(user("alice"))` as a substitute for a session test when the goal is verifying that login saved the context. Conversely, do not spin up a full login/session flow for every simple controller test if you only need to test authorization with a specific principal.

A practical testing strategy usually has two layers:

- **Focused authorization tests:** use `user(...)`, `authentication(...)`, or `jwt()` to quickly verify permitted/denied rules.
- **Authentication and session/token integration tests:** submit credentials or bearer tokens through the real authentication path, then verify the context, session, and subsequent requests.

## 9. Logout Must Invalidate the Saved Login Session

Logging out is different from sending an anonymous request. In an application using default form login and logout, `POST /logout` may require a CSRF token. When logout succeeds, Spring Security clears the context and typically invalidates the session per logout configuration.

Example integration-level test:

```java
@Test
void logoutInvalidatesSavedLogin() throws Exception {
    MvcResult loginResult = mockMvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "correct-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session =
            (MockHttpSession) loginResult.getRequest().getSession(false);
    assertNotNull(session);

    mockMvc.perform(get("/api/me").session(session))
        .andExpect(status().isOk());

    mockMvc.perform(post("/logout")
            .session(session)
            .with(csrf()))
        .andExpect(status().is3xxRedirection());

    // Client does not resend a session that was logged out/invalidated.
    mockMvc.perform(get("/api/me"))
        .andExpect(status().is3xxRedirection());
}
```

The final redirect expectation matches the form login entry point. If the application returns JSON or another status, update assertions to match the logout/entry point handler. Never reuse an invalidated session on a later request; in a browser, the session cookie no longer represents a valid login session.

A good logout test demonstrates:
- Before logout, the session restores the authentication.
- Logout executes with a valid CSRF token when CSRF is enabled.
- Subsequent requests no longer restore a logged-in identity from the old session.

If the application has custom logout handlers, token revocation, or single sign-out, test those effects separately as well.

## 10. Session Fixation and Session Lifecycle

When a user logs in, Spring Security can apply session fixation protection to change the session ID or create a new session so an attacker cannot reuse a pre-authentication session ID. Therefore, tests should focus on **the context being saved and restored** rather than relying on a specific session ID staying identical before/after login.

In MockMvc, a session is represented by `MockHttpSession`. It simulates the server-side session in tests, not a full browser cookie jar. When an application changes the session ID, exact behavior also depends on the mock Servlet container and configured session fixation strategy. If business requirements call for testing session fixation policies, write tests focused on session migration/ID per the supported API and environment—do not infer it from `.with(user(...))` succeeding.

Also note that sessions can expire, be invalidated, or be cleared by logout. A stale session object is no longer proof that a user is logged in. Tests must explicitly establish the session state for each request.

## 11. `SecurityContextHolderFilter` and Explicit Context Saving

In modern Spring Security versions, context loading can use `SecurityContextHolderFilter`. Under explicit saving mode, the filter loads context from the repository without automatically saving every change in `SecurityContextHolder` at the end of the request. Built-in authentication mechanisms integrate with the repository to save the context after successful authentication.

This matters when an application writes a custom filter or manual login code. Code that only calls:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
SecurityContextHolder.setContext(context);
```

only sets the current context for the active request thread. To persist the identity for the next request, custom authentication code must save the context via the matching `SecurityContextRepository` per the configured saving mode. Conceptual example:

```java
securityContextRepository.saveContext(context, request, response);
```

This is a conceptual call; in a real filter, inject the configured repository and invoke save at the right point after successful authentication. Do not add manual save calls mechanically if the application's standard authentication filter already handles it.

## 12. Checking Causes of 401, 403, and 302

Status codes are helpful signals, but must be read alongside identity state:

| Scenario | Example configuration | Typical response | Cause |
| --- | --- | --- | --- |
| Request without session calling an endpoint requiring login | Form login | `302` | Entry point redirects to login page |
| Request without session calling an endpoint requiring login | HTTP Basic | `401` | Entry point challenges for credentials |
| Session holding `USER` calling an `ADMIN` endpoint | Role authorization | `403` | Authenticated but missing permission |
| Session holding valid user calling an authenticated endpoint | Stateful session | `200` | Repository restores context |
| Admin POST missing CSRF | CSRF enabled | `403` | CSRF filter rejects |
| Logged-out user calling private endpoint again | Form login | `302` | Context is no longer restored |

When seeing `403`, do not immediately assume a missing role. The request may have been blocked by the CSRF filter before authorization, or rejected by the controller for tenant/ownership reasons. Supply a valid CSRF token when testing permissions on POST/PUT/PATCH/DELETE and write dedicated tests for CSRF.

## 13. Common Mistakes When Testing Login Sessions

### Using only `.with(user(...))` and concluding the session was saved

The post-processor creates a test identity only for the current request. To prove session persistence, log in through the real mechanism, extract the session, and resend it on the next request.

### Forgetting `.session(session)`

`MockMvc` does not retain session cookies automatically like a browser. Subsequent requests must attach the session obtained from the login result. Otherwise, the request is typically treated as an unauthenticated visitor.

### Assuming every application is stateful

An API may configure `SessionCreationPolicy.STATELESS`. In that case, tests must send credentials/tokens on every request or use the corresponding post-processor to test post-authentication authorization; do not expect context to be saved in a session.

### Setting `SecurityContextHolder` manually without saving to the repository

Under explicit save mode, placing a context into the holder does not automatically persist it for the next request. Custom authentication flows must integrate with the repository per configuration.

### Reusing a logged-out session

After logout, the session may be invalidated and its context cleared. Do not reuse an old session object as if it were still a valid session.

### Confusing session context with test annotation context

`@WithMockUser` configures context for the test lifecycle; it does not prove a session was created by form login. When the goal is session persistence, write a dedicated login/session test without a default user annotation.

## 14. Servlet and Reactive Boundary

This lesson uses `MockHttpSession` and `SecurityContextRepository` in the Servlet stack. In WebFlux, context travels through the Reactor Context and does not rely on `HttpSession` in the same way as Servlet applications. `WebTestClient` uses `SecurityMockServerConfigurers` such as `mockUser()` or `mockJwt()` to prepare test identities for Reactive requests.

Example Reactive request with a mocked user:

```java
WebTestClient securedClient = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();

securedClient
    .mutateWith(SecurityMockServerConfigurers.mockUser("alice")
            .roles("USER"))
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk();
```

This example tests a Reactive request with a mocked principal. To verify WebFlux sessions/cookies or context storage mechanisms, use the corresponding Reactive configuration and repository; do not port Servlet's `MockHttpSession` concept directly to WebFlux. For stateless JWT APIs, test bearer authentication on each request.

## 15. Exercise: Proving Request Identity Differs from Session Identity

Using the stateful application from the example, perform the following:

1. Call `GET /api/me` with `.with(user("alice").roles("USER"))` and receive `200`.
2. Call `GET /api/me` again with no post-processor and no session; verify the response matches the form login entry point.
3. Submit `POST /login` with valid username/password and a CSRF token; extract `MockHttpSession` from the result.
4. Send `GET /api/me` with `.session(session)`; confirm the server restores Alice's identity.
5. Send `GET /api/admin` with the same session; confirm Alice lacks the ADMIN role and receives `403`.
6. Log out with the session and a valid CSRF token; confirm subsequent requests are no longer authenticated.
7. Switch configuration to `SessionCreationPolicy.STATELESS` and explain why a session-persistence test no longer fits.
8. Compare session tests with tests using `.with(jwt())`; state which test verifies the real decoder/token and which only mocks authentication.

When inspecting results, always identify **whether the request sent a session**, **whether the session held a saved context**, **which repository loaded the context**, **which identity took effect**, and **which authorization policy applied**. Only when these factors are tested separately does a test prove the difference between current request identity and a saved login session.
