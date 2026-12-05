# Test Thread Context Does Not Automatically Travel Over HTTP to a Running Server

A test may use `@WithMockUser(username = "lan")` and successfully read user `lan` from `SecurityContextHolder`. Yet when that test sends an HTTP request to the application running on a real port, the controller can still receive an anonymous request or return `401 Unauthorized`. This is not a random fluke: a context attached to the test runner thread does not automatically become HTTP request data.

In the **SPRING_SECURITY_TESTING** module, this lesson belongs to the **Context and Lifecycle** chapter, explaining the boundary between the test thread's context and the server request's context. This distinction is critical when moving from `MockMvc` to integration tests with `@SpringBootTest(webEnvironment = RANDOM_PORT)`, `TestRestTemplate`, or `WebTestClient.bindToServer()`. Learners need to know how to send credentials, bearer tokens, cookies, or sessions over real HTTP to verify authentication, authorization, and HTTP protection in Servlet/Reactive applications.

## 1. SecurityContextHolder Is In-Process State, Not an HTTP Header

In Servlet applications, `SecurityContextHolder` defaults to the `MODE_THREADLOCAL` strategy. The context is stored bound to the currently executing thread. When a test uses `@WithMockUser`, the Spring Security Test listener creates an authentication and sets the context on the thread executing the test method.

~~~text
JUnit runner thread
  @WithMockUser("lan")
       │
       ▼
  TestSecurityContextHolder
       │
       └── SecurityContextHolder (ThreadLocal of the test thread)
                 │
                 └── test reads Authentication "lan"

HTTP request sent over socket
       │
       ├── URL
       ├── HTTP method
       ├── headers
       ├── cookies
       └── body
             │
             ▼
       Server receives request
             │
             ▼
       Server request-handling thread
             │
             └── Request's own SecurityContextHolder
~~~

HTTP only transmits data contained in the request: method, URL, headers, cookies, and body. `SecurityContextHolder` is not automatically serialized into the request, does not automatically add an `Authorization` header, and does not send `JSESSIONID` to the server.

Even when the test and server run in the same JVM, a request over a network port crosses the HTTP boundary and is handled by the server under its own request lifecycle. The server thread does not automatically read the JUnit thread's ThreadLocal. Therefore:

- `@WithMockUser` proves the test thread has a mocked authentication.
- `SecurityContextHolder.getContext()` in the test does not prove the server received that user.
- For the server to authenticate a request, the test must send data understood by the server's authentication mechanism.
- To reuse a login session, the client must retain and resend the corresponding cookie/session.

## 2. Distinguishing MockMvc from a Live Server

Both `MockMvc` and an HTTP client can send requests in tests, but they travel through different execution paths.

| Aspect | `MockMvc` | HTTP client to a live server |
| --- | --- | --- |
| TCP/HTTP server listening on a port | Not required | Yes |
| How requests are invoked | Dispatches simulated request to Spring MVC inside the test process | Sends HTTP over a socket to the server address/port |
| Processing thread | Usually runs within MockMvc execution of the test | Server-side request-handling thread/container |
| Context from `@WithMockUser` | Can be supplied to the request via Spring Security Test integration | Does not automatically travel over the network |
| How identity is supplied | `user(...)`, `authentication(...)`, `testSecurityContext()`, or integrated test annotations | Authorization header, cookie/session, certificate, or real credentials |
| What is verified | Filter chain and authorization inside the MVC test context | Server behavior when receiving real HTTP requests |

With `MockMvc`, `springSecurity()` integrates the required filters and test post-processors. `@WithMockUser` can supply authentication to simulated requests because Spring Security Test explicitly bridges the test context into the request.

With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, Spring Boot starts a server on a real port. An HTTP client connecting to that port does not automatically receive an identity from `@WithMockUser`. Authentication details must be sent over HTTP.

Diagram:

~~~text
MockMvc test
  @WithMockUser("lan")
       │
       ▼
  TestContext / TestSecurityContextHolder
       │
       ▼
  MockMvc + springSecurity()
       │
       ▼
  SecurityFilterChain in MVC test
       │
       ▼
  Controller

RANDOM_PORT test
  @WithMockUser("lan") ──► sets context on test thread only
       │
       ▼
  WebTestClient / TestRestTemplate / HttpClient
       │  sends HTTP headers/cookies/body
       ▼
  Socket / embedded server
       │
       ▼
  Server's SecurityFilterChain
       │
       ▼
  Controller
~~~

Do not treat `RANDOM_PORT` as "MockMvc running on another port". It is a different integration testing path: the request genuinely goes through the HTTP server and carries only the identity transmitted by the protocol.

## 3. Example: @WithMockUser Does Not Authenticate Requests to RANDOM_PORT

Assume the application has a `GET /api/profile` endpoint requiring a logged-in user and configured with HTTP Basic. Suppose we write the following test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RealHttpDoesNotInheritTestContextTest {

    @LocalServerPort
    int port;

    @Test
    @WithMockUser(username = "lan", roles = "READER")
    void testThreadHasUserButServerRequestIsAnonymous() {
        // Can read "lan" on the test thread.
        assertThat(SecurityContextHolder.getContext()
                .getAuthentication().getName()).isEqualTo("lan");

        WebTestClient client = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .build();

        // No Authorization header or cookie is sent.
        client.get().uri("/api/profile")
                .exchange()
                .expectStatus().isUnauthorized();
    }
}
~~~

This example assumes the server enables an HTTP Basic entry point, the endpoint requires authentication, and no other login mechanism automatically creates a session. `WebTestClient.bindToServer()` builds a client that connects over HTTP to the server listening on the assigned port. Because the request carries no credentials, the server treats it as an unauthenticated request, even though the test thread holds `lan`.

Additional imports needed in the example are `SecurityContextHolder` and `WithMockUser`. Here `@WithMockUser` only satisfies the assertion on the test thread; it does not replace the authentication credentials the HTTP client must send.

If the endpoint uses form login, a custom entry point, or redirects, the status for an anonymous request may be `302` instead of `401`. Expectations must match the application's actual `SecurityFilterChain` configuration.

## 4. Sending Credentials via HTTP Basic

With HTTP Basic, the client sends an `Authorization: Basic ...` header. The test must supply a username/password that the server's `AuthenticationManager` or `UserDetailsService` actually accepts.

Example with `WebTestClient` connecting to a live server:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class HttpBasicLiveServerTest {

    @LocalServerPort
    int port;

    @Test
    void sendsBasicCredentialsToServer() {
        WebTestClient client = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .build();

        client.get()
                .uri("/api/profile")
                .headers(headers -> headers.setBasicAuth(
                        "lan", "correct-test-password"))
                .exchange()
                .expectStatus().isOk();
    }
}
~~~

This example assumes user `lan` exists in the application's authentication configuration and the test password is valid. The Basic header is just the transport for credentials; the server still verifies them via its provider/authentication manager. Sending an incorrect password typically yields `401` under HTTP Basic.

You can also write a negative case:

~~~java
client.get()
        .uri("/api/profile")
        .headers(headers -> headers.setBasicAuth("lan", "wrong-password"))
        .exchange()
        .expectStatus().isUnauthorized();
~~~

This is a real HTTP authentication test: it verifies that credentials are sent to the server and the server processes the authentication outcome. `@WithMockUser` plays no part in this password verification.

Never place real production passwords in test source code. Use fixture accounts, test profiles, or test-only secrets.

## 5. Sending a Bearer Token to a Resource Server

For an OAuth2 Resource Server using JWT, the HTTP request must carry the header:

~~~http
Authorization: Bearer <access-token>
~~~

When testing against a live server, send an access token that the server's decoder configuration can verify. Such tokens are usually signed with a test key trusted by the application configuration, or issued by an authorization server configured for integration tests.

~~~java
client.get()
        .uri("/api/reports")
        .headers(headers -> headers.setBearerAuth(validSignedAccessToken))
        .exchange()
        .expectStatus().isOk();
~~~

`validSignedAccessToken` is a test token generated and signed according to the server's decoder/issuer/audience settings. The snippet above only demonstrates sending the token over HTTP; it does not generate a valid token itself.

A test with an invalid signature or expired token can expect `401`. A validly signed token lacking the required scope/authority can receive `403`. Distinguish the two scenarios:

| Token/request | Token authentication | Authorization | Typical outcome |
| --- | --- | --- | --- |
| No bearer token | No credential | Cannot satisfy login requirement | `401` or entry point redirect |
| Invalid signature / wrong issuer / expired token | Fails | Does not reach normal permission check | `401` |
| Valid token, missing scope | Succeeds | Missing authority | `403` |
| Valid token, sufficient scope | Succeeds | Permitted | `200` or endpoint's success status |

With `MockMvc`, the `jwt()` request post-processor creates a mocked JWT authentication for testing authorization. It does not prove the decoder verified a signature. To test the decoder, issuer, audience, expiration, and signature, send the token over HTTP to the server or invoke the decoder component with an appropriate real token.

## 6. Sessions and Cookies Must Also Travel Over HTTP

Not every application uses HTTP Basic or bearer tokens. With form login or session-based authentication, the server typically creates a session upon successful login and returns a cookie (usually `JSESSIONID`). The client must retain that cookie and send it back on subsequent requests.

General flow:

~~~text
Client sends POST /login with credentials (+ CSRF token if enabled)
       │
       ▼
Server authenticates credentials
       │
       ├─ failure ─► 401/302 per configuration
       │
       └─ success
              │
              ▼
       Creates/updates session and stores SecurityContext
              │
              ▼
       Response: Set-Cookie: JSESSIONID=...
              │
              ▼
Client stores cookie
              │
              ▼
Next request sends Cookie: JSESSIONID=...
              │
              ▼
Server loads SecurityContext from session/repository
~~~

In live HTTP tests, use a client with a cookie store or extract the cookie from the response and send it back. You cannot simply call `SecurityContextHolder.setContext(...)` on the test thread and expect the server to have a matching session.

If the application enables CSRF, login requests or state-changing requests may require a valid CSRF token. Do not disable CSRF just to make a login test pass; if your goal is testing the real form login flow, obtain the token via the application's mechanism and send it with the request.

`MockMvc` can use session/request post-processors to simulate session state inside MVC tests. Even so, that test differs from verifying that cookies are issued, transmitted, and consumed across a real HTTP server.

## 7. WebTestClient Example Sending Real HTTP to a Server

Distinguish two usage modes of `WebTestClient`:

- `bindToApplicationContext(...)` or `bindToController(...)`: binds tests to the in-process application context/controller without necessarily opening a real HTTP port.
- `bindToServer().baseUrl(...)`: connects as an HTTP client to a running server, usable with either Servlet or Reactive servers.

The example below uses `RANDOM_PORT` and `bindToServer()`:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class LiveHttpSecurityTest {

    @LocalServerPort
    int port;

    WebTestClient client;

    @BeforeEach
    void createHttpClient() {
        client = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .build();
    }

    @Test
    void noCredentialIsRejected() {
        client.get()
                .uri("/api/reports")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void validBasicCredentialIsAccepted() {
        client.get()
                .uri("/api/reports")
                .headers(headers -> headers.setBasicAuth(
                        "lan", "correct-test-password"))
                .exchange()
                .expectStatus().isOk();
    }
}
~~~

This example requires the `/api/reports` endpoint, HTTP Basic, and the test user/password configured in the application. `@LocalServerPort` injects the random port the server started on. The client is created in `@BeforeEach` so each test gets a client with an explicit base URL.

The same approach works for testing a WebFlux application; `WebTestClient.bindToServer()` does not turn the request into an in-process test context. The request is genuinely sent to the server and must carry the appropriate credentials, token, or cookie.

If you use `TestRestTemplate` in Spring Boot Servlet tests, the same principle holds: use `withBasicAuth("lan", "password")` or send the corresponding headers/cookies so the server receives authentication details. There is no API that turns `@WithMockUser` into HTTP Basic credentials automatically.

## 8. TestSecurityContextHolder Is Not an HTTP Transport Either

`TestSecurityContextHolder` stores a dedicated context for tests and synchronizes with `SecurityContextHolder` on the test thread. In `MockMvc`, the `testSecurityContext()` request post-processor can read this context and attach it to a simulated request.

~~~java
mockMvc.perform(get("/api/profile")
        .with(testSecurityContext()))
        .andExpect(status().isOk());
~~~

This behavior comes from Spring Security Test's integration with `MockMvc`, not from an HTTP client serializing a `SecurityContext` object over the network.

There is no standard header like `X-Security-Context` that Spring Security automatically parses to restore an entire context. If you invent a custom header carrying JSON with a username/role, the server must never trust that data unless the application implements an explicit, secure verification mechanism. Never create an endpoint or filter that accepts an arbitrary client-supplied principal as a substitute for authentication.

The server must verify credentials or tokens using its trusted mechanisms, then construct the authentication and place it into the request context. This is a core security boundary: **the client sends authentication proof; the server decides identity and permissions**.

## 9. Distinguishing Test Context, Request Context, and Session Context

These three kinds of state have distinct lifecycles and propagation mechanisms:

| State type | Created by | Scope | How it is reused |
| --- | --- | --- | --- |
| Test context | `@WithMockUser`, listener, or test code | Test method / JUnit thread | Managed by listener; `MockMvc` can receive it via test post-processor |
| Request context | Security filter chain while handling a request | One HTTP request on the server | Loaded and cleared per request by filters/repositories |
| Session context | Session/repository persistence mechanism if enabled by the app | Multiple requests tied to the same session | Client resends the matching session cookie or session identifier |

A user can appear in all three states, yet that does not mean they synchronize automatically. For instance, `@WithMockUser` creates a test context for `lan`; `MockMvc` can pass `lan` into a simulated request; the server's session may still not be created or saved. Conversely, a client authenticating with HTTP Basic can be verified by the server on every request without any session.

With `SecurityContextRepository`, how context is persisted depends on configuration. `HttpSessionSecurityContextRepository` can store it in the HTTP session; request-attribute or stateless repositories have different lifecycles. When testing a live server, determine whether the application is session-based or stateless so you send the right data.

## 10. Test Scenarios Worth Having

For a protected endpoint, separate the testing goals:

| Goal | Suitable test approach | Evidence |
| --- | --- | --- |
| Service receives principal to check business logic | Unit test or Spring test with `@WithMockUser` | Principal/authorities on the test context |
| Method security allows/denies based on authority | `@WithMockUser` + invoking protected method | Return value or `AccessDeniedException` |
| HTTP authorization in Servlet filter chain | `MockMvc` integrated with `springSecurity()` | Status/body/headers of the simulated request |
| Live HTTP server accepts Basic credentials | `RANDOM_PORT` + HTTP client sending Basic header | Server response for valid/invalid credentials |
| Resource Server verifies a real JWT | `RANDOM_PORT` + bearer token signed per config | Valid token accepted; invalid token rejected |
| Session is created and reused | HTTP login, retain cookie, send next request | Cookie/session and authenticated state across requests |
| Live WebFlux server receives user/token | `RANDOM_PORT` + `WebTestClient.bindToServer()` | HTTP response from Reactive server |
| Test only needs mock claims to test authorization | `jwt()` or `mockJwt()` in appropriate tests | Authorization based on mocked claims/authorities |

Do not cram every goal into a single test. A test using `@WithMockUser` verifies method security very well, yet proves nothing about password checking or JWT signature validation. A live HTTP test verifies credentials crossing the server boundary, without needing to repeat every service-level unit test.

## 11. Common Errors and Diagnostics

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Test thread sees `lan` but server returns `401` | `@WithMockUser` does not cross sockets | Send Basic header, bearer token, or session cookie |
| `MockMvc` test passes while `RANDOM_PORT` fails | `MockMvc` uses test post-processors; live server requires HTTP credentials | Write dedicated tests for the real HTTP path |
| HTTP Basic always returns `401` | Username/password does not match `UserDetailsService`/`AuthenticationManager` or filter is not enabled | Check test user and `SecurityFilterChain` |
| Mock JWT succeeds while real bearer token fails | Mock bypasses decoder/signature validation | Use a token signed with a test key/issuer trusted by the decoder |
| Login succeeds but next request loses the user | Client fails to store/resend session cookie, or server does not persist context | Check `Set-Cookie`, cookie store, and `SecurityContextRepository` |
| `POST` returns `403` despite valid credentials | Missing CSRF token | Send CSRF token properly or verify stateless configuration |
| `WebTestClient` cannot open connection | Server is not running or wrong port/base URL | Use `RANDOM_PORT` and `@LocalServerPort` |
| `@WithMockUser` makes test pass even though server has no such user configured | Mock user does not require a real account | Use live HTTP with credentials of a configured user |
| Server runs in the same JVM yet still does not see test context | Thread and HTTP boundaries are independent | Transmit identity over the protocol, not via ThreadLocal |

## 12. Practice Exercise

Create a Servlet application with `GET /api/profile` requiring authentication and `GET /api/admin` requiring `ROLE_ADMIN`. Configure HTTP Basic for integration tests, then:

1. Write a `@WithMockUser` test and prove the test thread can read the principal.
2. Start the server with `@SpringBootTest(webEnvironment = RANDOM_PORT)`, send a request with no headers, and verify the server rejects it.
3. Send HTTP Basic with valid and invalid passwords; compare the responses.
4. Send Basic credentials for a user with `ROLE_READER` to `/api/admin` and verify authorization rejects it.
5. Send credentials for a user with `ROLE_ADMIN` and verify the endpoint permits access.
6. If the application uses a Resource Server, generate a test JWT signed by a key trusted by the decoder, send it via the bearer header, and add invalid-signature/expired-token cases.
7. If the application uses sessions, perform a login, keep the returned cookie, and send a second request with that cookie.
8. Compare the same authorization case between `MockMvc` and a client hitting `RANDOM_PORT`; explain how identity data is supplied in each case.

After completing the exercise, answer for yourself: **Is the identity living in the test thread, the MockMvc request, or the server's HTTP request? What authentication proof did the client send? Which mechanism did the server use to verify it?** Distinguishing these three boundaries keeps you from confusing a mocked test context with a real logged-in session.

## References

- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — MockMvc Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html)
- [Spring Security — Persisting Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html)
- [Spring Security — HTTP Basic Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/basic.html)
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html)
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
