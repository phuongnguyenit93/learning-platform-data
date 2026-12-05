# Distinguishing Mock Context from Data Persisted Across Multiple Requests

A test using `@WithMockUser(username = "lan")` can read user `lan` and successfully call a protected service. Yet that does not prove the application persisted a login session so a subsequent request continues to recognize `lan`. A mocked identity inside a test and a security context persisted across multiple HTTP requests are two distinct mechanisms.

In the **SPRING_SECURITY_TESTING** module, this lesson belongs to the **Context and Lifecycle** chapter, focusing on the boundary between a test-constructed `SecurityContext`, a context supplied to a single request, and a context persisted by `SecurityContextRepository`/session. Learners will practice with `@WithMockUser`, the `user(...)` request post-processor, `MockMvc`, `formLogin()`, `MockHttpSession`, and HTTP clients connecting to a live server. The final section compares the Servlet session model with `WebSession` in Reactive.

## 1. Three Commonly Confused Kinds of State

A Spring Security application can work with multiple contexts at different scopes:

| State | Created by | Scope | Purpose |
| --- | --- | --- | --- |
| Test security context | `@WithMockUser`, `@WithAnonymousUser`, listener, or test code | Test method and JUnit thread | Simulates principal/authorities for a test case |
| Request security context | Security filter chain while handling a request | A single HTTP request | Supplies authentication to filters, controllers, and authorization |
| Context persisted across requests | `SecurityContextRepository`, usually tied to an HTTP session | Multiple requests from the same client/session | Restores authenticated identity on subsequent requests |

Visualizing this:

~~~text
Test method
  @WithMockUser("lan")
       │
       ▼
TestSecurityContextHolder
       │
       ▼
SecurityContextHolder on the JUnit thread
       │
       ├── MockMvc can be integrated to pass context into simulated requests
       │
       └── Does not automatically write context to a real server's session

HTTP request 1
  Authorization / login credentials / session cookie
       │
       ▼
Security filter chain
       │
       ▼
SecurityContextRepository.loadContext(...)
       │
       ▼
Request's SecurityContextHolder
       │
       ├── authentication succeeds
       │
       └── saves context if required by the auth mechanism/repository
                    │
                    ▼
             Session or repository
                    │
                    ▼
HTTP request 2 sends back session cookie
                    │
                    ▼
SecurityContextRepository loads saved context
~~~

Key takeaway: a context object sitting in test memory does not automatically become persisted client state. For an identity to survive across multiple requests, the application must have a mechanism to save and restore the context, and the client must send the identifier linked to that saved state, typically a session cookie.

## 2. @WithMockUser Only Mocks an Identity for the Test

`@WithMockUser` is an annotation from `spring-security-test`. `WithSecurityContextTestExecutionListener` builds a mock context before the test method runs, puts the authentication into the test's holders, and clears state when the test finishes.

~~~java
@Test
@WithMockUser(username = "lan", roles = "READER")
void testRunsAsLan() {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication.getName()).isEqualTo("lan");
    assertThat(authentication.getAuthorities())
            .extracting("authority")
            .contains("ROLE_READER");
}
~~~

This test is useful for checking method security or business logic depending on the principal. It does not:

- Submit a username/password to a login endpoint.
- Run a provider to check a password.
- Establish a login session like a real user.
- Write `SecurityContext` into `HttpSessionSecurityContextRepository`.
- Issue a `JSESSIONID` cookie and transmit that cookie to the server.
- Prove that the next request will be authenticated without re-supplying an identity.

When the test ends, the listener clears the test context. That keeps tests independent from one another; it also means you cannot rely on an annotation-created identity to simulate a durable login session across test methods.

If you want to test state persisted across multiple requests, execute the real authentication flow in your test: submit a login request or credentials/token per the application's mechanism, keep the session/cookie/token issued by the server, and send subsequent requests with that data.

## 3. The user(...) Request Post-Processor Is Also Per-Request Mocking

With `MockMvc`, `.with(user("lan"))` attaches a mock `Authentication` to a specific request:

~~~java
mockMvc.perform(get("/api/profile")
        .with(user("lan").roles("READER")))
        .andExpect(status().isOk());
~~~

Similarly, `.with(authentication(authentication))` or `.with(testSecurityContext())` can supply a mock context into a `MockMvc` request. These post-processors let you test HTTP-layer authorization without performing a real login.

If a test wants to send another request with a different identity, explicitly attach an identity to that request:

~~~java
mockMvc.perform(get("/api/profile")
        .with(user("lan").roles("READER")))
        .andExpect(status().isOk());

mockMvc.perform(get("/api/admin")
        .with(user("lan").roles("READER")))
        .andExpect(status().isForbidden());

mockMvc.perform(get("/api/admin")
        .with(user("mai").roles("ADMIN")))
        .andExpect(status().isOk());
~~~

This example assumes `/api/profile` permits `ROLE_READER`, `/api/admin` requires `ROLE_ADMIN`, `MockMvc` has security filters integrated, and endpoints return the expected statuses.

Do not interpret `.with(user(...))` as a login event. It creates an authentication for a single simulated request. If your goal is proving that a session is saved and restored, execute a login flow or an authentication mechanism that persists context, and then reuse the session.

## 4. SecurityContextRepository Is Responsible for Saving and Restoring Context

On Servlet, `SecurityContextRepository` is the abstraction Spring Security uses to load and save `SecurityContext`. Common implementations:

| Repository | How it works | Suitable scope |
| --- | --- | --- |
| `HttpSessionSecurityContextRepository` | Saves context in the HTTP session and reloads it on later requests | Stateful applications using sessions/cookies |
| `RequestAttributeSecurityContextRepository` | Stores context in a request attribute for use within the request/dispatch scope | Sharing context within the same request, e.g. dispatch/error |
| `NullSecurityContextRepository` | Does not persist context | Stateless applications or configs needing no persistence |
| `DelegatingSecurityContextRepository` | Combines multiple repositories | Combining request-attribute and session storage per configuration |

In a typical stateful Servlet setup, `HttpSessionSecurityContextRepository` is usually part of context persistence. The client receives a session cookie, sends it back on the next request, and the server uses that session to look up the context.

In stateless applications, the repository may be `NullSecurityContextRepository` or the session creation policy is set to `STATELESS`. In that case, each request must carry its own authentication details, such as a bearer token. Do not expect the server to remember the user from the previous request.

### Role of SecurityContextHolderFilter

Current Spring Security versions use `SecurityContextHolderFilter` in standard configurations to load the context from the repository into `SecurityContextHolder`. This filter follows an explicit-save model: merely setting a context in the holder does not automatically ensure it is persisted for future requests. Built-in Spring Security authentication mechanisms perform the required save upon success; if an application writes a custom filter and sets authentication manually, it must understand the repository and explicitly save the context at the right time when persistence is desired.

Older configurations/versions had `SecurityContextPersistenceFilter`, which auto-saved when the request completed. Do not mix assumptions between the two models. When testing a custom authentication filter, verify which mechanism the filter chain uses and check whether `SecurityContextRepository.saveContext(...)` is actually called.

## 5. Testing Persistence with MockMvc: Log In Really, Then Reuse the Session

This is an essential example for distinguishing a mocked identity from a session created by a login flow.

Assume the application has:

- Form login at `/login`.
- User `lan` with a test-only password.
- `SecurityContextRepository` saving context in the HTTP session.
- `GET /api/profile` requiring authentication.
- `MockMvc` integrated with Spring Security.

The test submits a form login, extracts the session from the successful login request, and reuses that session on the next request:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestBuilders.formLogin;
import static org.springframework.security.test.web.servlet.response
        .SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SessionPersistenceMockMvcTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void successfulLoginIsReusedByNextRequest() throws Exception {
        MvcResult loginResult = mockMvc.perform(
                        formLogin()
                                .user("lan")
                                .password("correct-test-password"))
                .andExpect(authenticated().withUsername("lan"))
                .andReturn();

        MockHttpSession session =
                (MockHttpSession) loginResult.getRequest().getSession(false);

        assertThat(session).isNotNull();

        mockMvc.perform(get("/api/profile").session(session))
                .andExpect(status().isOk())
                .andExpect(authenticated().withUsername("lan"));
    }
}
~~~

`formLogin()` sends a login request through the filter chain. When authentication succeeds with session-based persistence configured, the server saves the context in the session. The test retrieves the `MockHttpSession` from the login request and passes that session to the next request. The second call uses neither `@WithMockUser` nor `.with(user(...))`; the identity is restored from the session created by login.

This snippet assumes the endpoint, form login, and test user are configured in the application. `formLogin()` may need a customized URL or parameter names if the application does not use defaults. When CSRF is enabled, Spring Security Test's builder supports test form-login requests; keep CSRF enabled if your goal is testing the real configuration.

### Adding a Case Without Sending the Session Back

To prove it is the session that preserves the identity, send a new request without the session:

~~~java
mockMvc.perform(get("/api/profile"))
        .andExpect(status().is3xxRedirection());
~~~

With default form login, an anonymous request is typically redirected (`302`) to the login page. If the application uses HTTP Basic or a custom entry point, adjust the assertion to `401`. The purpose of this case is to confirm that an independent request does not automatically inherit authentication from the earlier login request unless the session is sent.

### Testing Logout and Session Invalidation

You can also test logout through the filter chain and verify the next request is no longer authenticated:

~~~java
mockMvc.perform(post("/logout").session(session).with(csrf()))
        .andExpect(status().is3xxRedirection());

mockMvc.perform(get("/api/profile"))
        .andExpect(status().is3xxRedirection());
~~~

This example assumes default logout redirects and invalidates the session. Applications with a custom logout success handler may return another status. Verify the application's actual behavior instead of hard-coding expectations from the example.

## 6. Session Persistence Does Not Mean Holding a Java Object in a Test

`MockHttpSession` is a simulated session inside the `MockMvc` environment. It lets you simulate multiple requests sharing a session within the test process. When targeting a live server, the client must hold the session cookie returned by the server.

On Servlet, the default cookie is usually `JSESSIONID`, though the cookie name can vary by container and configuration. Over real HTTP, the general flow is:

~~~text
POST /login
  Cookie: (none yet)
  Body: username=lan&password=...
       │
       ▼
Server authenticates
       │
       ▼
Server creates/saves session and SecurityContext
       │
       ▼
Response
  Set-Cookie: JSESSIONID=abc...
       │
       ▼
Client stores cookie
       │
       ▼
GET /api/profile
  Cookie: JSESSIONID=abc...
       │
       ▼
Server loads session + SecurityContext
       │
       ▼
Controller receives lan's Authentication
~~~

If the client omits the cookie on the second request, the server has nothing linking it to the created session. The request becomes anonymous or is prompted to re-authenticate.

In integration tests using `WebTestClient.bindToServer()`, you can extract the cookie from the login response and send it back:

~~~java
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;
import org.springframework.web.reactive.function.BodyInserters;

import static org.assertj.core.api.Assertions.assertThat;

EntityExchangeResult<Void> loginResult = client.post()
        .uri("/login")
        .body(BodyInserters.fromFormData("username", "lan")
                .with("password", "correct-test-password"))
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectBody()
        .returnResult();

ResponseCookie sessionCookie =
        loginResult.getResponseCookies().getFirst("JSESSIONID");

assertThat(sessionCookie).isNotNull();

client.get()
        .uri("/api/profile")
        .cookie("JSESSIONID", sessionCookie.getValue())
        .exchange()
        .expectStatus().isOk();
~~~

This illustrates retaining cookies against a running Servlet server; adjust the cookie name, login URL, CSRF token, and redirect expectations to match your application. Some clients have automatic cookie stores, removing the need to extract and attach cookies manually. If the server uses a cookie name other than `JSESSIONID`, use the actual name from the response.

Sessions can be stored in server memory, Redis, or another session store. Observing that a session survives across multiple requests in a test does not mean the session survives server restarts or expiration. That is a separate persistence/expiration concern.

## 7. HTTP Basic and Bearer Tokens Are Usually Per-Request Authentication

Not all authentication mechanisms use sessions.

### HTTP Basic

With a stateless HTTP Basic configuration, every request must resend `Authorization: Basic ...`. The server decodes the credentials and authenticates that request. Do not assume one successful Basic request creates a reusable session.

~~~java
client.get().uri("/api/profile")
        .headers(headers -> headers.setBasicAuth("lan", "password"))
        .exchange()
        .expectStatus().isOk();

client.get().uri("/api/profile")
        .exchange()
        .expectStatus().isUnauthorized();
~~~

The second outcome assumes the application does not persist authentication into a session and the request carries no other credentials. If session persistence is configured, behavior may differ; inspect `SecurityFilterChain`.

### Bearer Token

With a Resource Server, the client sends an access token on each request:

~~~http
Authorization: Bearer eyJ...
~~~

A token may be reused while still valid, yet the server normally verifies the token on every request. There is no need to store a `SecurityContext` in a session when the application is configured statelessly.

In tests, `jwt()` or `mockJwt()` creates a mocked authentication for a specific request. They are useful for testing scope/claim authorization, but do not prove the decoder verifies real token signatures. To test real authentication, send a valid bearer token over HTTP to the server or invoke the decoder with an appropriate token.

### SessionCreationPolicy

Common values in session configuration:

| Policy | General meaning |
| --- | --- |
| `ALWAYS` | Always creates an HTTP session |
| `IF_REQUIRED` | Creates a session when needed; typical for stateful applications |
| `NEVER` | Does not create a session itself, but may use one that already exists |
| `STATELESS` | Neither creates nor uses an HTTP session to store security context for authentication |

If a test expects session persistence while the application is configured as `STATELESS`, the test will fail because no session context exists to reuse. Verify the session policy before writing assertions.

Statelessness can be declared explicitly in Servlet configuration:

~~~java
import org.springframework.security.config.http.SessionCreationPolicy;

http.sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.STATELESS));
~~~

With this configuration, requests must carry credentials/tokens per the application's authentication mechanism. A valid Basic or bearer token request will not cause the server to preserve the identity for subsequent requests via an HTTP session.

## 8. Setting Authentication Manually Does Not Automatically Persist Across Requests

Suppose a custom filter or test code executes:

~~~java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
SecurityContextHolder.setContext(context);
~~~

This snippet only sets the context in the current holder. Under `SecurityContextHolderFilter`'s explicit-save model, it does not automatically persist the context in the repository. When application code performs custom authentication and needs persistence, it must save the context via `SecurityContextRepository` with the corresponding request/response:

~~~java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
SecurityContextHolder.setContext(context);

securityContextRepository.saveContext(context, request, response);
~~~

This outlines a custom authentication flow inside a filter; it must run at the right point in the lifecycle after successful authentication, while also handling session fixation/session strategy, response commitment, and configured cleanup. Never use this pattern to blindly trust a username sent from a request without verifying credentials.

In tests, calling only `TestSecurityContextHolder.setAuthentication(...)` sets up a test context. It does not substitute for saving context into the server's `SecurityContextRepository`. This is a vital distinction between mocking a principal and testing persistence.

## 9. Reactive: WebSessionServerSecurityContextRepository

In WebFlux, Spring Security does not use Servlet's `HttpSessionSecurityContextRepository`. It uses the `ServerSecurityContextRepository` abstraction. For stateful applications, `WebSessionServerSecurityContextRepository` can persist the security context in `WebSession`; the client receives a session cookie (by default usually `SESSION`) and sends it back on the next request.

For stateless Reactive applications, `NoOpServerSecurityContextRepository` can be used so no context is persisted. In that setup, a bearer token or credentials must be sent with every request.

| Model | Common repository | How identity is maintained |
| --- | --- | --- |
| Stateful WebFlux | `WebSessionServerSecurityContextRepository` | Resend cookie linked to `WebSession` |
| Stateless WebFlux | `NoOpServerSecurityContextRepository` | Resend bearer token/credentials on every request |
| Test request via `WebTestClient.mutateWith(mockUser(...))` | Test configurer | Mock identity for the test request; does not prove login/session persistence |

Example supplying a mocked user to a Reactive request:

~~~java
webTestClient.mutateWith(mockUser("lan").roles("READER"))
        .get().uri("/api/profile")
        .exchange()
        .expectStatus().isOk();
~~~

This is a mocked request, not a WebFlux login flow. To test persistence through `WebSession`, submit a login request to the server or an app-bound `WebTestClient`, capture the session cookie, and send it back on the next request. Do not conclude from two requests both using `mutateWith(mockUser(...))` that a session was persisted; each request is merely being given a mock identity.

## 10. Distinguishing Test Types by Goal

| Goal | Tool | Does it verify persistence across requests? |
| --- | --- | --- |
| Method security with a mock user | `@WithMockUser` | No |
| Authorization of one `MockMvc` request | `.with(user(...))` / `testSecurityContext()` | Does not prove it on its own |
| HTTP login and reusing session in `MockMvc` | `formLogin()` + `MockHttpSession` | Yes, within the test session scope |
| HTTP Basic with real credentials | HTTP client sending Basic header | Usually per-request authentication; depends on config |
| Resource Server verifying a bearer token | HTTP client sending token | Token is resent per request; no session needed if stateless |
| Session login on a live server | HTTP client storing and sending cookie | Yes, if the server saves context in session |
| WebFlux mocked request | `WebTestClient.mutateWith(mockUser(...))` | No |
| WebFlux `WebSession` persistence | HTTP login + `SESSION` cookie | Yes, when using a `WebSession` repository |

## 11. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `@WithMockUser` test passes yet second request to live server gets `401` | Test context is not persisted as a session | Perform HTTP login and retain the cookie |
| First request with `.with(user(...))` succeeds, next request is anonymous | Each request received its own mock identity; no login persistence | Reuse the session created by a real login |
| Login succeeds yet the next request is rejected | Session cookie was not resent or session expired | Check `Set-Cookie` and `Cookie` |
| Second `MockMvc` request loses the user | `MockHttpSession` was not passed back | Retrieve session from login result and pass `.session(session)` |
| Manually set context does not survive past the request | `SecurityContextRepository.saveContext(...)` was not called in explicit-save flow | Save context at the right place/time after authentication |
| App uses `STATELESS` yet test expects a session | Config does not store context in HTTP session | Send credentials/token on every request or align test expectations with architecture |
| Next HTTP Basic request loses authentication | Client did not resend Authorization header and app does not save sessions | Send Basic header on every request |
| WebFlux mock user test passes yet session test fails | `mockUser()` supplies user per request, not proving `WebSession` persistence | Log in through WebFlux server and retain session cookie |
| Test suite becomes order-dependent due to leftover test context | Test holder or session fixture cleanup was incomplete | Clear test context, create isolated sessions, avoid static fields |

## 12. Practice Exercise

Create a Servlet application with form login, test user `lan`, and endpoint `GET /api/profile` requiring authentication. Then:

1. Write a `@WithMockUser` test and prove the test thread can read principal `lan`.
2. Send a `GET /api/profile` request with `.with(user("lan"))`; then send a second request without a post-processor and observe why this must not be treated as a login session.
3. Use `formLogin()` with valid username/password, extract `MockHttpSession` from the login result, and pass that session into a second request.
4. Send a second request without the session to prove the server does not automatically recognize the identity from the prior request.
5. Perform logout, then resend the old session and verify the session has been invalidated according to app configuration.
6. Configure a stateless test and verify HTTP Basic or a bearer token must be sent on each request.
7. If using WebFlux, compare `WebTestClient.mutateWith(mockUser(...))` against real login and the `SESSION` cookie of `WebSession`.
8. For a custom authentication filter, verify that setting the context and calling `SecurityContextRepository.saveContext(...)` are two separate steps in the explicit-save flow.

After the exercise, answer three questions: **Was the identity mocked by the test or authenticated by the server? Which repository/session stores the context? What cookie or token does the next request carry so the server can restore the identity?** Answering these three questions clearly lets you distinguish single-request authorization tests from multi-request persisted login state tests.

## References

- [Spring Security — Persisting Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html)
- [Spring Security — SecurityContextRepository API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/context/SecurityContextRepository.html)
- [Spring Security — HttpSessionSecurityContextRepository API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/context/HttpSessionSecurityContextRepository.html)
- [Spring Security — MockMvc Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Reactive SecurityContextRepository](https://docs.spring.io/spring-security/reference/reactive/security-context.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
