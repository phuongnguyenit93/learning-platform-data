# Sending Real Headers or Cookies When Network HTTP Testing Is Needed

A Spring Security test can return **200 OK** because the test pre-populated a user into `SecurityContext`. That result does not prove a browser or client application sent the right `Authorization` header, that the server received a cookie, or that the HTTP authentication flow actually processed the request.

In the **WebTestClient Setup** chapter of the `SPRING_SECURITY_TESTING` module, this topic addresses cases where you must verify **HTTP requests traveling over the network**: the client sends headers or cookies to a server listening on a real port; Spring Security on the server inspects the request, creates authentication, and decides to allow or deny.

`WebTestClient` supports both portless testing and testing over HTTP. The difference lies in **how the client is bound**:

- `bindToController(...)` and `bindToApplicationContext(...)`: server-side testing in memory, without making a TCP network connection to a running server.
- `bindToServer()`: sends HTTP to a listening server's URL; this can be a Spring Boot application started on a random port in the test or a server in a test environment.

This lesson focuses on choosing the right mechanism to verify headers/cookies, using matching assertions, and avoiding confusing `mockUser()`, `mockJwt()`, or `@WithMockUser` with credentials transmitted over the network.

## 1. Why Observe Real HTTP Requests?

Consider an API `GET /api/me` accessible only to authenticated users. In in-memory WebFlux tests, a call like the following may suffice to test authorization:

~~~java
webTestClient
    .mutateWith(mockUser("alice").roles("USER"))
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk();
~~~

`mockUser("alice")` comes from `spring-security-test`'s `SecurityMockServerConfigurers`. The configurer supplies an identity to the **test security context**, suitable when you only want to see how the endpoint handles a user with role `USER`.

However, it does not prove an HTTP Basic header, Bearer token, or login cookie was in the request. With a real client, that data must be sent over HTTP and parsed by the filter chain.

Example sending a Basic header over the network:

~~~http
GET /api/me HTTP/1.1
Host: localhost:54321
Accept: application/json
Authorization: Basic YWxpY2U6Y29ycmVjdA==
~~~

The header in the example is Base64 of `alice:correct`, not a securely encrypted password. For requests over the Internet, HTTP Basic must be protected by HTTPS. In local tests, we use this header to verify the application's authentication mechanism.

Example sending a server-issued cookie:

~~~http
GET /demo/read-cookie HTTP/1.1
Host: localhost:54321
Cookie: demo-pref=dark
~~~

What needs confirming is not only the final status code, but also that **the server receives the right values** and properly enforces the security constraints on that request.

### Quick comparison of WebTestClient modes

| WebTestClient Setup | Opens HTTP Connection to Real Server? | Can Use `mockUser()` Directly? | Good For Testing |
| --- | --- | --- | --- |
| `bindToController(controller)` | No | Only with appropriate WebFlux Security test setup | Controllers/handlers and responses |
| `bindToApplicationContext(context)` | No | Yes, when Spring Security test is configured for WebFlux | WebFilter chain, authorization, in-memory app logic |
| `bindToServer().baseUrl(...)` | **Yes** | Do not use test configurers as client authentication over the wire | Headers, cookies, redirects, sessions, and HTTP filters on a real server |

**Note:** `bindToApplicationContext(...)` can still execute the application's real Spring Security web filters in memory when configured properly. "Not over the network" does not mean "skipping security"; it simply does not measure transport, host addressing, cookies over HTTP, or how external clients talk to the server.

## 2. Creating a Real Server with SpringBootTest RANDOM_PORT

With Spring Boot, the convenient approach is starting the application on a random port and creating a `WebTestClient` connected to that port.

Gradle example for a **WebFlux** application:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

In a Servlet/Spring MVC application, you can still use `WebTestClient.bindToServer()` to send HTTP to a running server. In that case the application uses `spring-boot-starter-web`, and tests need the WebTestClient library (from Spring WebFlux) on the classpath. You should not convert an entire application to Reactive just to use the HTTP client in tests.

### 2.1. Building a WebTestClient Connected to the Assigned Port

~~~java
import java.time.Duration;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class LiveHttpSecurityTest {

    @LocalServerPort
    int port;

    WebTestClient client;

    @BeforeEach
    void configureClient() {
        client = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .responseTimeout(Duration.ofSeconds(5))
            .build();
    }
}
~~~

In Spring Boot 3.x, `@LocalServerPort` typically resides in `org.springframework.boot.test.web.server`. If your project uses a Spring Boot version with different test packages, use the corresponding annotation. The examples in this lesson are based on Spring Boot 3.x and Spring Security 6.x APIs; class/annotation names in newer Spring Boot generations may require updated imports.

Key things to understand:

- `RANDOM_PORT` starts a real server; Spring Boot allocates an available port, reducing conflicts on developer machines and CI.
- `bindToServer()` creates an **HTTP client** connecting to `localhost:port`. It does not automatically attach mock principals for the server.
- `responseTimeout(...)` bounds the wait time, preventing tests from hanging indefinitely if the server fails to respond.
- `localhost` over HTTP is appropriate for local tests. To test TLS/HTTPS, reverse proxies, or `Secure` cookies, use a corresponding HTTPS environment.

Diagram of the two request styles:

~~~mermaid
flowchart LR
    A["WebTestClient bindToApplicationContext"] --> B["In-memory WebFlux filters"]
    C["WebTestClient bindToServer"] --> D["HTTP via localhost:port"]
    D --> E["Running Spring Boot server"]
    E --> F["Spring Security filter chain"]
    B --> G["Controller"]
    F --> G
~~~

If the goal is network HTTP testing, confirm that **the server is running** and the client is built via `bindToServer()` or an equivalent HTTP client mechanism.

## 3. Sample WebFlux Application for Testing Real Authentication

The following examples use a small Reactive application solely to make the effect of headers and cookies clear. The configuration defines two test users with encoded passwords, enables HTTP Basic and form login, and protects `/api/**` endpoints.

### 3.1. SecurityWebFilterChain and Test Accounts

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class DemoReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/api/admin").hasRole("ADMIN")
                .pathMatchers("/api/**").authenticated()
                .anyExchange().permitAll()
            )
            .httpBasic(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    MapReactiveUserDetailsService testUsers(
            PasswordEncoder encoder) {
        return new MapReactiveUserDetailsService(
            User.withUsername("alice")
                .password(encoder.encode("correct"))
                .roles("USER")
                .build(),
            User.withUsername("admin")
                .password(encoder.encode("admin-secret"))
                .roles("ADMIN")
                .build()
        );
    }
}
~~~

These are local fixture accounts. Never copy example passwords into real systems. `httpBasic()` makes the server process Basic headers in requests; `formLogin()` supports the form-and-session login cases later on. Default CSRF is not disabled.

When both form login and Basic are enabled, an unauthenticated client may receive **401** or **a redirect to the login page** depending on content negotiation, entry points, and configuration. For Basic tests, we send `Accept: application/json` and verify API behavior. If an application splits multiple `SecurityWebFilterChain`s, ensure the test URL matches the chain with Basic authentication.

### 3.2. Controller for Headers and Cookies

~~~java
import java.security.Principal;
import java.util.Map;

import org.springframework.http.ResponseCookie;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.CookieValue;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class HttpRequestDemoController {

    @GetMapping("/api/me")
    Mono<Map<String, String>> me(Mono<Principal> principal) {
        return principal.map(user ->
            Map.of("name", user.getName()));
    }

    @GetMapping("/api/admin")
    Mono<String> admin() {
        return Mono.just("admin-only");
    }

    @GetMapping("/demo/request-id")
    String requestId(@RequestHeader("X-Request-ID")
                     String requestId) {
        return requestId;
    }

    @GetMapping("/demo/issue-cookie")
    String issueCookie(ServerHttpResponse response) {
        response.addCookie(
            ResponseCookie.from("demo-pref", "dark")
                .httpOnly(true)
                .path("/")
                .sameSite("Lax")
                .build()
        );
        return "created";
    }

    @GetMapping("/demo/read-cookie")
    String readCookie(
        @CookieValue(name = "demo-pref", defaultValue = "unset")
        String preference
    ) {
        return preference;
    }

    // Endpoint dedicated to the form login/CSRF test fixture.
    @GetMapping("/csrf")
    Mono<CsrfToken> csrf(ServerWebExchange exchange) {
        return exchange.getAttributeOrDefault(
            CsrfToken.class.getName(),
            Mono.empty()
        );
    }
}
~~~

The `/demo/**` and `/csrf` endpoints are permitted by `anyExchange().permitAll()` so we can observe headers and cookies independently of access permissions. `/api/me` still requires authentication; it will prove whether HTTP Basic or session login is actually accepted by the server.

The `/csrf` endpoint only illustrates retrieving a token from the Reactive security filter chain for **the test suite**. A production application must design CSRF token delivery to fit its UI architecture and security policy, while avoiding leaking tokens via logs or inappropriate caches.

## 4. Sending a Real Basic Authorization Header

Use `HttpHeaders.setBasicAuth(...)` to build a properly structured header instead of manually concatenating Base64 strings:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;

@Test
void correctBasicHeaderAuthenticatesOnLiveServer() {
    client.get()
        .uri("/api/me")
        .accept(MediaType.APPLICATION_JSON)
        .headers(headers ->
            headers.setBasicAuth("alice", "correct"))
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.name").isEqualTo("alice");
}
~~~

The request is sent **over an HTTP socket** to the server at `localhost:port`. The server receives `Authorization: Basic ...`, verifies username/password using `ReactiveUserDetailsService` and `PasswordEncoder`, creates the authentication, and allows the handler to return the username.

Negative tests:

~~~java
@Test
void wrongPasswordIsRejected() {
    client.get()
        .uri("/api/me")
        .accept(MediaType.APPLICATION_JSON)
        .headers(headers ->
            headers.setBasicAuth("alice", "wrong"))
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void authenticatedUserWithoutAdminRoleIsForbidden() {
    client.get()
        .uri("/api/admin")
        .accept(MediaType.APPLICATION_JSON)
        .headers(headers ->
            headers.setBasicAuth("alice", "correct"))
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void correctAdminMayAccessAdminEndpoint() {
    client.get()
        .uri("/api/admin")
        .accept(MediaType.APPLICATION_JSON)
        .headers(headers ->
            headers.setBasicAuth("admin", "admin-secret"))
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("admin-only");
}
~~~

In the example configuration, a wrong password leads to **401 Unauthorized**; an authenticated user without `ROLE_ADMIN` leads to **403 Forbidden**. These are two different branches: authentication and authorization.

**Do not use `mutateWith(mockUser("alice"))` in place of the Basic header** in this test. The goal is proving the server receives and processes credentials from the HTTP protocol. Mock user only pre-populates a principal in the test setup.

### 4.1. Custom Headers, Trace IDs, and Accept Content

For headers unrelated to authentication, use `header(...)` or `headers(...)` to send real requests:

~~~java
@Test
void customHeaderIsVisibleToServer() {
    client.get()
        .uri("/demo/request-id")
        .header("X-Request-ID", "trace-123")
        .accept(MediaType.TEXT_PLAIN)
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("trace-123");
}
~~~

This test measures what the server receives. If a header is stripped or altered by a reverse proxy/API gateway, run the client through that proxy itself rather than connecting `localhost` directly to the Spring Boot server.

You can use `defaultHeader(...)` when a header must be sent on many requests, or `mutate()` to build a client with new default headers. However, for cases comparing requests with and without an authentication header, declaring it explicitly per request is easier to inspect.

### 4.2. When Using Bearer JWT or Opaque Tokens

With a real application configured as a Resource Server, the Bearer header must be sent like an HTTP request:

~~~java
client.get()
    .uri("/api/resource")
    .headers(headers -> headers.setBearerAuth(rawAccessToken))
    .exchange()
    .expectStatus().isOk();
~~~

The precondition is that `/api/resource` is protected by `oauth2ResourceServer().jwt()` or `opaqueToken()` appropriately, and `rawAccessToken` is a token accepted by the test environment. This example **will not run against a Basic-only resource server** without JWT/opaque token configuration.

In WebFlux security tests, `mockJwt()` or `mockOpaqueToken()` can set a principal for in-memory authorization tests. They do not replace sending a Bearer header to the server when you need to verify the real decoder/introspector. An HTTP 200 result from `mockJwt()` does not prove JWT signatures were verified.

## 5. Sending Real Cookies over the Network

Cookies typically involve two stages:

1. The server returns a `Set-Cookie` header in the response.
2. The client sends that value back in the `Cookie` header of a subsequent request.

Example:

~~~http
HTTP/1.1 200 OK
Set-Cookie: demo-pref=dark; Path=/; HttpOnly; SameSite=Lax
~~~

Then the client sends:

~~~http
GET /demo/read-cookie HTTP/1.1
Cookie: demo-pref=dark
~~~

With `WebTestClient` bound to a server, you can read the cookie from the response and pass it into the next request.

### 5.1. Testing a Set-Cookie → Cookie Round Trip

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;

import static org.assertj.core.api.Assertions.assertThat;

@Test
void serverIssuedCookieCanBeSentBackOverHttp() {
    EntityExchangeResult<byte[]> issued = client.get()
        .uri("/demo/issue-cookie")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .returnResult();

    ResponseCookie cookie = issued.getResponseCookies()
        .getFirst("demo-pref");

    assertThat(cookie).isNotNull();
    assertThat(cookie.getValue()).isEqualTo("dark");
    assertThat(cookie.isHttpOnly()).isTrue();

    client.get()
        .uri("/demo/read-cookie")
        .cookie(cookie.getName(), cookie.getValue())
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("dark");
}
~~~

This test verifies **the server issues the cookie** and **the server reads the cookie sent back by the client** over HTTP. Calling `cookie(name, value)` places the cookie on the request; there is no need to format the `Cookie: ...` string manually.

Do not assume `WebTestClient.bindToServer()` automatically behaves like a browser with a full cookie jar across every request. In test code, **pass cookies back explicitly** or configure an HTTP client/cookie management suitable for your goal. Never assume `Set-Cookie` from a prior `exchange()` will be retained and sent on the next call.

### 5.2. Cookies Do Not Equal Authentication

The `demo-pref=dark` cookie in the example only stores a UI preference. It **does not authenticate the user**. Do not write a `/api/me` test with this cookie and conclude the user is logged in.

An application's authentication cookie may be `SESSION` (common with WebFlux/WebSession), `JSESSIONID` (Servlet session), or a custom cookie name. That value must be generated by the server after a valid login flow or by an appropriate integration fixture. A self-assigned cookie like `SESSION=alice` does not prove an authenticated session exists on the server.

If an application uses a cookie to carry a JWT or opaque token, check that the matching cookie-reading mechanism is configured; default resource servers typically look for Bearer tokens in the **Authorization header**, not arbitrary cookies.

## 6. Testing Real Session Login with Form and CSRF

In the sample WebFlux application, `formLogin()` allows users to log in via HTTP POST and stores authentication in a session. The goals in this section are:

1. The client retrieves a valid CSRF token and session cookie from the server.
2. The client sends `POST /login` with username/password, CSRF token, and the cookie of **the same session**.
3. The client uses the post-login session cookie to call `GET /api/me` without sending a Basic header again.

With the default WebFlux configuration using session and CSRF, an endpoint returning `CsrfToken` such as `GET /csrf` in the controller above makes the token observable for tests. Spring Security typically keeps CSRF state in `WebSession`; if the application uses a custom repository, retrieve the token/cookie according to that configuration.

### 6.1. Form Login Test and Passing the Session Cookie

~~~java
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;
import org.springframework.web.reactive.function.BodyInserters;

import static org.assertj.core.api.Assertions.assertThat;

@Test
void formLoginCreatesSessionUsedOnNextHttpRequest() {
    // 1. Fetch CSRF token from the server with the current session.
    EntityExchangeResult<Map> csrfResult = client.get()
        .uri("/csrf")
        .exchange()
        .expectStatus().isOk()
        .expectBody(Map.class)
        .returnResult();

    Map csrf = csrfResult.getResponseBody();
    assertThat(csrf).isNotNull();

    String csrfHeader = (String) csrf.get("headerName");
    String csrfValue = (String) csrf.get("token");
    assertThat(csrfHeader).isNotBlank();
    assertThat(csrfValue).isNotBlank();

    ResponseCookie initialSession =
        csrfResult.getResponseCookies().getFirst("SESSION");
    assertThat(initialSession).isNotNull();

    // 2. Send form and CSRF over HTTP, carrying the same SESSION cookie.
    EntityExchangeResult<byte[]> loginResult = client.post()
        .uri("/login")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .cookie(initialSession.getName(), initialSession.getValue())
        .header(csrfHeader, csrfValue)
        .body(BodyInserters.fromFormData("username", "alice")
            .with("password", "correct"))
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectBody()
        .returnResult();

    // The server may rotate the session ID after login.
    ResponseCookie renewedSession =
        loginResult.getResponseCookies().getFirst("SESSION");

    ResponseCookie activeSession =
        renewedSession != null ? renewedSession : initialSession;

    // 3. Do not use mockUser() or a Basic header on the subsequent request.
    client.get()
        .uri("/api/me")
        .cookie(activeSession.getName(), activeSession.getValue())
        .accept(MediaType.APPLICATION_JSON)
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.name").isEqualTo("alice");
}
~~~

The example targets **WebFlux with the default `SESSION` cookie**. If the application changes the cookie name, use the cookie from that configuration. With Servlet, the common name is `JSESSIONID`, and how CSRF tokens/sessions are supplied may also differ.

**Why must you read the session from the login response?** Session fixation protection policies may rotate the session ID after login. If the server returns a new cookie, the client must use that new value. In tests with session-backed CSRF tokens, the POST request must carry the cookie created when fetching the CSRF token; using session A's token with session B's cookie can trigger 403.

### 6.2. Two Negative Cases to Distinguish

If a CSRF token is missing on `POST /login` while the application keeps CSRF protection enabled, the request may be blocked with **403 Forbidden** before the login filter even checks the password:

~~~java
@Test
void formLoginWithoutCsrfIsForbidden() {
    client.post()
        .uri("/login")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(BodyInserters.fromFormData("username", "alice")
            .with("password", "correct"))
        .exchange()
        .expectStatus().isForbidden();
}
~~~

Conversely, when valid CSRF and session are sent with a wrong password, Spring Security form login usually redirects to the login error page, such as `/login?error`, rather than returning 401. Assert the failure location and confirm that the next request remains unauthenticated; **do not assert 302 alone**, because a successful login can also return a redirect.

If the application intentionally designs a REST login returning JSON/401 or uses a custom login endpoint, verify its real HTTP contract. Avoid changing the filter chain or disabling CSRF just to make a test turn green.

### 6.3. What Do HttpOnly, Secure, and SameSite Cookies Mean?

| Attribute | Common Meaning | How to Verify |
| --- | --- | --- |
| `HttpOnly` | Browser JavaScript cannot read the cookie via `document.cookie` | Inspect `Set-Cookie` and assert the flag in the response |
| `Secure` | Browser only sends the cookie in an appropriate secure context | Check the flag and test with HTTPS/browser if needed |
| `SameSite` | Restricts sending cookies in cross-site scenarios | Check the flag; use browser tests when verifying real behavior |
| `Path`/`Domain` | Restricts which URLs/hosts the cookie applies to | Inspect attributes and test against matching host/path |
| `Max-Age`/`Expires` | Cookie lifetime | Check the value when the server issues the cookie |

When you call `WebTestClient.cookie("name", "value")`, the test client can explicitly send a cookie even when **browser** policies would block it in certain contexts (such as `Secure` over an insecure connection or cross-site `SameSite`). Therefore, server-side HTTP tests confirm the cookie value reaches the server, while testing browser cross-site/TLS policies requires appropriate tools or environments.

Do not print real passwords, access tokens, or session IDs in logs, test screenshots, or assertion failures containing full headers unless strictly necessary.

## 7. Other Header Types to Test over the Network

Beyond `Authorization`, there are cases where sending real HTTP headers catches integration bugs:

| Header | Test Scenario | Note |
| --- | --- | --- |
| `X-Request-ID` | Request ID reaching gateway, logging filter, or controller | Direct server tests do not verify external proxies |
| `Content-Type` | Server parses body in the right format | Send via real HTTP client instead of pre-parsed body objects |
| `Accept` | Selects JSON vs. HTML; affects authentication entry point | Same endpoint may return 401 or redirect |
| `Origin` | CORS preflight or CSRF/origin policy | Must test exact method/headers of real requests |
| `X-CSRF-TOKEN` or custom header | State-changing POST/PUT/PATCH/DELETE | CSRF token must match the repository/session |
| `Authorization: Bearer ...` | JWT/opaque token resource server | Token must be accepted by decoder/introspector |
| `Forwarded`/`X-Forwarded-*` | Verifies client address/scheme behind a reverse proxy | Requires forwarded-header handling config and proxy testing when relevant |

Example testing a request with an `Origin` header:

~~~java
client.options()
    .uri("/api/me")
    .header("Origin", "https://ui.example.test")
    .header("Access-Control-Request-Method", "GET")
    .exchange();
~~~

This is an HTTP-simulated CORS preflight request. The result depends on CORS configuration, the Spring Security filter chain, and actual endpoints; do not assume every application must return the same status or headers. Compare against the application's intended CORS policy before writing assertions.

## 8. Reactive WebTestClient and Servlet MockMvc: Choosing the Tool for the Question

`MockMvc` simulates Servlet requests inside the JVM without opening a network socket. It is especially well suited for testing Servlet filter chains with `spring-security-test` helpers such as `user()`, `httpBasic()`, `jwt()`, or `formLogin()`.

`WebTestClient` has two primary modes of use:

1. **In-memory mock server/WebFlux:** fast, supports `mockUser()`, `mockJwt()`, `mockOAuth2Login()` to test permission logic and WebFilters without opening a port.
2. **Live HTTP server:** connects to `localhost:randomPort` or a test URL, sending `Authorization`, cookies, CSRF, and bodies over the HTTP protocol; tests the running server's responses.

For Servlet applications, a live `WebTestClient.bindToServer()` can still test HTTP requests to embedded Tomcat/Jetty/Undertow. However, WebFlux's mock security configurers do not replace `MockMvc` tools built for Servlet. For Reactive applications, use WebTestClient with `SecurityWebFilterChain` and Reactive test configurers when networking is not needed.

### 8.1. Three tests with the same outcome but different evidence

~~~java
// A: Simulate user in a WebFlux mock-server test.
mockClient
    .mutateWith(mockUser("alice"))
    .get().uri("/api/me")
    .exchange()
    .expectStatus().isOk();

// B: Live server receives a real Authorization header.
liveClient.get().uri("/api/me")
    .headers(h -> h.setBasicAuth("alice", "correct"))
    .exchange()
    .expectStatus().isOk();

// C: Live server receives a session cookie issued by login.
liveClient.get().uri("/api/me")
    .cookie("SESSION", issuedSessionValue)
    .exchange()
    .expectStatus().isOk();
~~~

A is valuable for testing application behavior with a pre-assigned identity. B verifies HTTP Basic authentication. C verifies the server restores a session from a **server-issued** cookie; if you simply invent an `issuedSessionValue`, C has no value in proving login. Three 200 outcomes do not mean the same mechanism was tested.

## 9. Common Mistakes That Make Network Tests Meaningless

### 9.1. Thinking bindToApplicationContext sends HTTP over a real port

`bindToApplicationContext(context)` uses in-memory mock requests/responses. It tests the WebFlux pipeline but does not measure TCP connections, proxies, ports, TLS, or cookie transport. When requirements specify "HTTP over the network", use `bindToServer()` or an equivalent HTTP client.

### 9.2. Using mockUser() or mockJwt() instead of headers

A test receiving `200 OK` with `mockUser("alice")` has not proven username/password or tokens are checked by the server. If the goal is Basic authentication, send a Basic header; if it is a JWT/opaque resource server, send a Bearer token matching the server's policy.

### 9.3. Sending a fake cookie and thinking the server is logged in

`.cookie("SESSION", "alice")` is not a real session. Servers typically store/encode session state via dedicated mechanisms; the cookie only carries a session ID or token. You must extract the cookie from a valid flow's response and send it back, or create a controlled session fixture if the goal is solely authorization.

### 9.4. Ignoring CSRF in form login

When `POST /login` returns 403, the cause may be a missing/invalid CSRF token or wrong session cookie, not necessarily a wrong password. Keep CSRF cases separate from authentication-failure cases.

### 9.5. Assuming WebTestClient retains every cookie automatically

A series of `exchange()` calls does not always behave like a browser cookie jar. If the next request lacks the session cookie, the server may treat it as a new user. Extract `Set-Cookie`, inspect its name/value, and pass it explicitly to `cookie(...)`.

### 9.6. Using localhost to conclude a gateway or HTTPS works

Connecting directly to an embedded server bypasses reverse proxies, TLS terminators, load balancers, WAFs, or SSO gateways in real environments. If those components are the target, point the base URL to a test environment containing them.

### 9.7. Misreading 401, 403, and 302

- **401**: usually unauthenticated or rejected credentials/token at an API entry point.
- **403**: may be authenticated but lacking permissions, or a POST rejected by the CSRF filter.
- **302/303**: may redirect to the login page, login success, or login failure.

Also assert the response body, `Location`, `WWW-Authenticate`, or cookies/sessions depending on the mechanism. HTTP status alone does not always explain the cause.

### 9.8. Forgetting to clean up side effects between tests

Live server tests can write to databases, mutate session state, create cookies, or interfere with each other when run in parallel. Use isolated test fixtures, per-case valid data, and appropriate cleanup. With live HTTP requests, `@Transactional` on a test method does not automatically roll back transactions handled on server threads the way in-transaction controller calls do.

## 10. Suggested Scenario Matrix

| Goal | Client Setup | Test Request | Key Assertion |
| --- | --- | --- | --- |
| Mock role permissions in WebFlux | Mock server + Spring Security test | `mutateWith(mockUser("alice"))` | 200/403 per role |
| Valid Basic credentials | Live `bindToServer()` | `Authorization: Basic ...` | 200, expected principal |
| Wrong Basic password | Live `bindToServer()` | Wrong Basic header | 401 |
| Real Bearer token | Live `bindToServer()` + resource server | Bearer header | 200/401/403 and claims/roles per token |
| Request ID header | Live `bindToServer()` | `X-Request-ID` | Endpoint receives exact value |
| Regular cookie | Live `bindToServer()` | Set-Cookie, then Cookie | Cookie value round-trips |
| Session-based login | Live `bindToServer()` | GET CSRF, POST login, GET protected with session | Login succeeds, next request returns 200 |
| Missing CSRF | Live `bindToServer()` | POST login missing token | 403 if CSRF is enabled |
| Browser `Secure/SameSite` cookie | Browser test with matching origin/scheme | Cross-site/real TLS navigation | Browser sends cookie per policy |
| Proxy/TLS/gateway | Live client to integration environment | Headers/cookies through gateway | Server, gateway, and policy work together |

### Hands-On Exercise

Using the sample WebFlux configuration, complete three test groups:

1. **Headers:** run the server on a random port, use `WebTestClient.bindToServer()` to send valid and invalid Basic headers. Verify 200/401, add a request with valid Basic credentials lacking the role to receive 403. Send `X-Request-ID` and verify the controller receives the same value.
2. **Cookies:** call `/demo/issue-cookie`, read `Set-Cookie`, pass the cookie to `/demo/read-cookie`, and verify the value. Try omitting the cookie on a subsequent request to see the server return the default `unset`.
3. **Session:** fetch the CSRF token and `SESSION` cookie from the server, POST login with valid credentials, pass the new cookie (if issued) to `GET /api/me`. Verify the server returns `alice` even when the subsequent request has no Basic header. Try a request without the cookie to verify no authentication remains from the login session.

**Completion criteria:** You can identify which requests carry **authentication sent over HTTP**, which cookies were **genuinely issued by the server**, which security branch 401/403/redirect statuses reflect, and why a test using only `mockUser()` or `mockJwt()` is insufficient when the requirement is "sending real headers or cookies over the network". This is the key boundary between in-memory authorization testing and HTTP authentication/session integration testing.
