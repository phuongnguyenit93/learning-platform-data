# Sessions, Cookies, CSRF, and How Applications Process Requests

## 1. Why Is This an Integration Test Problem, Not Just Security Config?

Consider a Spring Boot application with a login page, shopping cart, and order-placement API. The browser submits login credentials; the server creates a session and returns an identifying cookie; subsequent requests automatically carry that cookie; Spring Security resolves the user, checks permissions, and on state-changing requests validates a CSRF token before invoking the controller. Only after the service writes to PostgreSQL is the response returned.

A test suite that merely calls `OrderController.create()` directly with a fake `Principal` cannot prove any of that chain works. Conversely, seeing HTTP 200 after login does not prove that requests without a CSRF token are blocked, that session IDs rotate to prevent session fixation, or that User A cannot alter User B's order.

In the **Authentication and Authorization** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we design integration tests verifying real interactions across **APIs, services, databases, messaging, and external dependencies**, using **JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation**. With sessions, cookies, and CSRF, the boundaries to verify span from **HTTP headers and browser behavior** down to the **Spring Security filter chain, session store, controller, transaction, and audit fields**.

A valuable test workflow should prove:

1. Unauthenticated requests without a login session follow the authentication policy.
2. Logged-in users are resolved from a **valid session**, never from a self-declared `userId` header.
3. State-changing operations require a valid CSRF token when using cookie-based authentication.
4. Missing, wrong, stale, or cross-session tokens are rejected; controllers never run and no data is written.
5. After successful login, session fixation protection and cookie policies behave as configured.
6. Logout or session expiration prevents subsequent requests from remaining authenticated.
7. Role-based permissions and **object ownership** are verified independently of CSRF.
8. Final outcomes in PostgreSQL/audit/outbox match the real user and request.

**Core principle:** being **authenticated**, **authorized**, and **CSRF-valid** are three distinct conditions. Passing one never substitutes for the other two.

## 2. Mapping the Path of a Cookie-Bearing Request

Example of a logged-in browser calling `POST /api/orders`:

```mermaid
flowchart TD
    B["Browser\nPOST /api/orders\nCookie + CSRF header"] --> C["Embedded HTTP server\nTomcat/Jetty"]
    C --> F["Spring SecurityFilterChain"]
    F --> S["Read session ID from cookie\nHttpSession/Spring Session"]
    S --> A["Restore SecurityContext\nAuthentication / Principal"]
    A --> X{"Valid CSRF token\nfor unsafe request?"}
    X -->|"No"| D["HTTP 403\nController not called"]
    X -->|"Yes"| Z{"Logged in and\npermitted?"}
    Z -->|"No"| E["Login redirect / 401 / 403\nper entry point and policy"]
    Z -->|"Yes"| K["Controller → Service"]
    K --> P[("PostgreSQL\norders + audit")]
    P --> R["Commit → HTTP response"]
```

This diagram is a **conceptual model**: exact filter ordering, exception handling, security context persistence, and authorization depend on Spring Security version and configuration. In Spring Security, the CSRF filter may reject an unsafe request **before** the app classifies an unauthenticated state; thus an unauthenticated `POST` missing CSRF sometimes returns `403` rather than `401` or a login redirect. Tests must set each precondition cleanly when isolating causes.

### Boundary table

| Boundary | Real component | Required assertion |
|---|---|---|
| Browser/client → HTTP | `Cookie` header, `Path`/`Domain`, `Secure`/`SameSite` | Cookies stored/sent per policy; do not assume every client has a cookie jar |
| HTTP → session store | `JSESSIONID` or `SESSION`, `HttpSession`/Spring Session | Session exists, is unexpired, cannot be swapped |
| Session → `SecurityContext` | Spring Security filter chain | Principal, roles, authenticated state |
| Request → CSRF validation | `CsrfFilter`, token repository, request handler | Unsafe request with valid token passes; missing/bad token blocked |
| Authentication → authorization | URL/method security + ownership rules | User acts only on permitted resources |
| Controller → persistence | Service/transaction/PostgreSQL | Right row/actor persisted post-commit; negative requests create zero side effects |
| Logout/expiry → session | Invalidation, cookie clearing / session TTL | Invalidated session cannot be reused |

Never treat a single HTTP status assertion as sufficient proof across all these boundaries. Scope assertions to the test's goal.

## 3. Sessions Are Server-Side State; Cookies Usually Carry Only an Identifier

### 3.1. What does `HttpSession` represent?

In a traditional Spring MVC Servlet app:

- The session ID is an unpredictable identifier generated by the server/container.
- Browsers typically store this ID in a `JSESSIONID` cookie; with **Spring Session** backed by Redis/JDBC, the cookie may be named `SESSION` or configured otherwise.
- The cookie value is normally an **opaque session identifier**, not the full decoded user profile or permissions.
- On the server, the session stores attributes; Spring Security persists the `SecurityContext` containing `Authentication` according to its configured repository.
- On each cookie-bearing request, the server looks up valid state to restore identity and permissions; tampered cookies or non-existent IDs must never authenticate.

**Do not confuse session cookies with JWTs.** A JWT bearer token can carry self-contained claims verified by signature without requiring server-side `HttpSession`. By contrast, a session-ID cookie looks up server state. A cookie can also transport other token types; **a cookie is a browser transport/storage mechanism**, not a specific authentication scheme.

### 3.2. Cases where a session exists yet the user is not logged in

A `GET /api/csrf` request or opening a login page can create a session to store a CSRF token while the user remains **anonymous**. Therefore:

```text
JSESSIONID cookie present  !=   authenticated user
HttpSession exists         !=   holds role USER
Valid CSRF token           !=   allowed to edit someone else's order
HTTP 200 from GET /csrf    !=   login succeeded
```

Authentication checks must go through Spring Security/policy, never merely checking `HttpSession != null`.

### 3.3. Session lifecycle

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> HasSession: Session created for CSRF/website
    HasSession --> Authenticated: Form login succeeds
    Authenticated --> Authenticated: Request while valid
    Authenticated --> Invalidated: Logout
    Authenticated --> Expired: Idle timeout/server invalidation
    Authenticated --> Replaced: Session rotation/fixation strategy
    Invalidated --> [*]
    Expired --> [*]
    Replaced --> Authenticated: Valid new session
```

In practice, session IDs normally **rotate on login** to prevent session fixation, while exact ID rotation, attribute migration, or new-session creation depend on configuration and servlet container. Tests should know the chosen strategy rather than assuming every app emits the exact same cookie sequence.

## 4. Cookies: Protective Attributes and Easily Missed Bugs

A response may return:

```http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=<opaque>; Path=/; HttpOnly; Secure; SameSite=Lax
```

This is an **illustrative example** over HTTPS. In local non-TLS HTTP tests, browsers usually refuse to send back `Secure` cookies over `http://`. Therefore, cookie tests over non-TLS `RANDOM_PORT` must distinguish **local session round-trip evidence** from **production HTTPS cookie policy evidence**.

| Attribute | Role | Testing note |
|---|---|---|
| `HttpOnly` | Prevents JS from reading cookie via `document.cookie` | Does not stop browsers from auto-sending cookies; does not replace CSRF |
| `Secure` | Cookie sent only over secure connections per browser policy | Local HTTP tests may not reflect HTTPS deployments |
| `SameSite=Lax` | Restricts certain cross-site requests; allows some safe top-level navigations | Does not replace CSRF tokens; depends on site/browser context |
| `SameSite=Strict` | Stronger cross-site restriction | Can affect legitimate login/redirect flows |
| `SameSite=None` | Allows cross-site contexts per policy | Modern browsers typically require `Secure` alongside it |
| `Path` | URL path scope for sending the cookie | `Path` is not an authorization mechanism |
| `Domain` | Host/subdomain scope | Host-only cookies are usually safer when sharing is unneeded |
| `Max-Age`/`Expires` | Client-side cookie lifetime | Not identical to server-side session store TTL |
| `__Host-` prefix | Requires `Secure`, `Path=/`, and no `Domain` in supporting browsers | Effective only when server/proxy configure it properly |
| `__Secure-` prefix | Requires `Secure` cookie | Proves nothing about user rights without server validation |

### 4.1. Illustrative Spring Boot configuration

```yaml
server:
  servlet:
    session:
      timeout: 15m
      cookie:
        http-only: true
        secure: true
        same-site: lax
```

This targets HTTPS environments; projects terminating TLS at a reverse proxy must configure forwarded headers and trust boundaries properly. Never set `secure: false` in production just because local HTTP tests omit TLS.

### 4.2. The cookie jar is HTTP client state

`MockMvc` is not a browser and does not enforce user-agent cookie policies automatically. With `TestRestTemplate`/`RestTemplate`/`java.net.http.HttpClient`, verify whether the client maintains a cookie store or manually extracts `Set-Cookie` and sends `Cookie` within scope. Two requests created by the same test **do not automatically** share a session unless the HTTP client retains cookies.

### 4.3. Session timeout and cookie expiry are two separate clocks

A client may still hold a cookie after the server session TTL expires; the server must treat the request as anonymous/rejected per policy. Conversely, a server session may still be live while the browser discarded the cookie, leaving the browser unable to resume the session. Integration tests should specify which clock they exercise rather than inferring server state from cookie presence.

## 5. Authentication and Authorization: When Do Filters Actually Run?

Spring Security Servlet uses `SecurityFilterChain` and a filter pipeline for authentication, authorization, CSRF, sessions, headers, and exception handling. Form login example:

```text
POST /login (username,password,_csrf)
    |
    +-- CSRF validation
    +-- UsernamePasswordAuthenticationFilter / login processing
    +-- AuthenticationManager + UserDetailsService/PasswordEncoder
    +-- Session fixation protection / SecurityContext save
    +-- Redirect success or failure response

POST /api/orders (Cookie: session, X-CSRF-TOKEN: token)
    |
    +-- Load SecurityContext from session
    +-- CSRF validation
    +-- URL/Method authorization
    +-- Controller/Service/Repository
```

This order is conceptual; do not treat it as an exact filter list across every Spring Security version.

### 5.1. States to keep separate

- **Anonymous:** may possess a session/CSRF token, yet unauthenticated.
- **Authenticated:** identity accepted by the security mechanism.
- **Authorized:** holds required role/scope and rights to the target resource.
- **CSRF-valid:** unsafe request carries a valid token matching the repository/session.
- **Committed:** mutation completed database transaction commit.

A test receiving HTTP 403 on a tokenless `POST` does not prove the user lacked permissions. To test authorization, first establish an authenticated **and** CSRF-valid session, then attempt to access an unpermitted resource.

### 5.2. HTML login vs. API entry points

A form-login website may redirect anonymous users to `/login` (HTTP 302) rather than returning JSON 401. A separate REST API may configure an `AuthenticationEntryPoint` returning 401. Authenticated users lacking permission normally receive 403. Never hardcode "all unauthenticated requests must return 401" when the app uses form login.

### 5.3. Method security is not enabled automatically

Annotations like `@PreAuthorize("hasRole('ADMIN')")` take effect only when method security is enabled (e.g., `@EnableMethodSecurity` in supported Spring Security versions). URL rules like `hasRole('USER')` and domain ownership like `order.ownerId == currentUser` are separate layers. Having role `USER` does not permit reading or editing every user's orders.

## 6. What Is CSRF and Why Must Cookie-Based Logins Care?

**Cross-Site Request Forgery (CSRF)** occurs when a malicious site causes a victim's browser to send a request to an application where the victim is logged in, exploiting the browser's behavior of **automatically attaching authentication cookies** to matching targets. If the server checks only the session cookie without sufficient CSRF defenses, the dangerous request can succeed without the user's intent.

Conceptual example:

```text
Victim is logged into example-bank.test
Browser holds session cookie for example-bank.test
Malicious site tricks browser into sending POST to example-bank.test/transfer
Browser may attach the session cookie per cookie policy
Server must verify an additional signal proving the request is legitimate,
not trusting the cookie alone to authorize a money transfer
```

A CSRF token defends against **cross-site requests lacking a valid token**. It is typically bound to the session/authentication context and delivered through a channel a malicious third-party site cannot easily read due to the Same-Origin Policy.

### 6.1. Safe vs. unsafe methods

By default, Spring Security Servlet CSRF protection skips safe HTTP methods (`GET`, `HEAD`, `OPTIONS`, `TRACE` per the default matcher) and requires tokens on unsafe methods such as `POST`, `PUT`, `PATCH`, and `DELETE`.

Therefore:

- **`GET` must never trigger significant business side effects.** If `GET` deletes data, CSRF filters will not protect that dangerous endpoint automatically.
- Never equate HTTP method with full authorization: `GET` still requires authentication/authorization when reading private resources.
- Login and logout endpoints have dedicated CSRF semantics; do not skip them casually just because "the user isn't logged in yet."

### 6.2. When using bearer authentication

In purely stateless APIs where clients explicitly set `Authorization: Bearer ...` headers (browsers do not attach that header automatically just because a malicious site triggers a request), CSRF risk differs from cookie-based sessions. Disabling CSRF for that specific API segment can be sound when no ambient credentials exist, but evaluate the actual transport: a bearer token **stored in a cookie and auto-sent by the browser** remains vulnerable to CSRF.

**Never conclude:** "REST never needs CSRF" or "JWT makes you immune to CSRF." Always inspect how the browser transmits credentials.

## 7. How Are CSRF Tokens Generated, Stored, and Validated?

A Spring Security Servlet configuration commonly uses a `CsrfTokenRepository`:

| Mechanism | Where is the token? | Use case | Caveats |
|---|---|---|---|
| `HttpSessionCsrfTokenRepository` | Stored in `HttpSession` | Form login / session-based applications | Requires browser/client to preserve session cookie |
| `CookieCsrfTokenRepository` | Stored in a cookie (commonly `XSRF-TOKEN`) | SPAs reading the cookie token and sending a header | Configure version-compatible request handler; never confuse token cookie with auth cookie |
| Custom repository | Redis/other store / custom token policy | Specialized systems | Must prove concurrency, expiry, scope, and rotation |

Spring Security may use **deferred token loading**: the token is actually created/loaded only when accessed. Thus an arbitrary `GET` is not guaranteed to emit `Set-Cookie` or materialize a token. When tests fetch a token, use an endpoint or rendered form that **genuinely accesses the token**.

### 7.1. How are CSRF tokens transmitted?

Form example:

```html
<form action="/api/orders" method="post">
  <input type="hidden" name="_csrf" value="<masked-token>">
  <button type="submit">Create</button>
</form>
```

Ajax/JSON example:

```http
POST /api/orders HTTP/1.1
Cookie: JSESSIONID=<session-id>
X-CSRF-TOKEN: <token-from-current-session>
Content-Type: application/json

{"requestId":"it-123","sku":"SKU-42"}
```

Obtain actual parameter/header names from `CsrfToken.getParameterName()` and `getHeaderName()` or configured policy rather than hardcoding one repository's defaults across every app.

### 7.2. Masked tokens and BREACH in Spring Security 6

In many Spring Security 6 Servlet setups, `XorCsrfTokenRequestAttributeHandler` resolves the request attribute and **masks the CSRF token** when rendered to mitigate BREACH side-channel attacks, whereas `CsrfTokenRequestAttributeHandler` does not apply the same XOR masking. Consequently:

- The token value in forms or request attributes can differ from the raw stored token string.
- Two consecutive renders can yield different masked strings for the same logical token.
- Never assert "token text must stay identical across every GET" when masking is active.
- For SPAs reading a raw `XSRF-TOKEN` cookie to send in a header, configure a `CsrfTokenRequestHandler` compatible with **raw cookie tokens vs. masked request attributes** for your Spring Security version; calling `CookieCsrfTokenRepository.withHttpOnlyFalse()` alone does not always complete SPA setup.
- Never disable CSRF or pin tokens to a fixed literal just to make tests easier to pass.

### 7.3. A CSRF token is not an access-control token

A valid CSRF token never grants resource permissions. For instance, if Browser A holds a valid token for Session A and tries to use Session A to modify B's order, the server must still block it via **ownership/authorization**. Tests must cover both directions.

## 8. Result Matrix: Understanding Check Ordering

Suppose an app uses **form login + `HttpSession` + default CSRF**, and `POST /api/orders` requires role `USER`:

| Session/auth | CSRF token | Resource permission | Likely expected outcome |
|---|---|---|---|
| No session | None | — | **403** may occur at `CsrfFilter` before entry point |
| Anonymous session after fetching token | Valid | — | Login redirect **302** per form-login entry point |
| Authenticated user session | Missing | Yes | **403**, controller never runs |
| Authenticated user session | Wrong / from another session | Yes | **403**, controller never runs |
| Authenticated user session | Valid | Yes | Controller runs; business result 2xx/4xx |
| Authenticated user session | Valid | No | **403**, no unauthorized resource write |
| Invalidated session | Old token | — | Blocked; status depends on CSRF/entry-point policy |
| Separate stateless Bearer API | Per API policy | Per scopes | Do not extrapolate from form-login rules |

To test authentication behavior cleanly, send a **valid CSRF token while unauthenticated**. To test CSRF behavior cleanly, establish an authenticated session and omit the token. To test authorization cleanly, be both authenticated and CSRF-valid and then target an unpermitted resource.

### Assert more than HTTP status

On a blocked unsafe request, assert:

- No new `orders` or `audit` row exists.
- No outbox event or stray Kafka message is emitted.
- Controller/service never executed within test scope (spy/log/probe if needed).
- Session/security context did not become authenticated after a failed login.
- Response/redirect leaks no credentials or tokens.

## 9. Testable Spring Boot Servlet Security Configuration Example

For consistency, assume **Spring Boot 3.x, Spring Security 6.x, Spring MVC/Servlet**. This example uses an in-memory `alice` test user **strictly for illustration**; production requires a real identity store, secure `PasswordEncoder`, and proper policy.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class ExampleSecurityConfiguration {

    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/csrf"
                ).permitAll()
                .requestMatchers(
                    HttpMethod.POST, "/api/orders"
                ).hasRole("USER")
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .sessionManagement(sessions -> sessions
                .sessionFixation(fixation -> fixation
                    .changeSessionId()
                )
            );

        return http.build();
    }

    @Bean
    UserDetailsService usersForExample() {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password("{noop}secret")
                .roles("USER")
                .build(),
            User.withUsername("bob")
                .password("{noop}secret")
                .roles("USER")
                .build()
        );
    }
}
```

**Very important notes:**

- `{noop}secret` is **a test-only password**. Never use plaintext passwords or `NoOpPasswordEncoder` in production.
- This is one illustrative `SecurityFilterChain`. In apps with multiple filter chains, `@Order` and matchers decide which chain handles an endpoint; tests must verify the **effective chain**.
- `formLogin` redirects when unauthenticated; JSON APIs may configure a dedicated entry point returning 401 when required by contract.
- CSRF remains enabled. Never add `csrf.disable()` to "fix" a 403 test.
- Session fixation strategy `changeSessionId` requires Servlet container support and should be tested per policy.
- `anyRequest().permitAll()` keeps this small example concise. Production apps need complete URL authorization, including read permissions.
- When owner-based authorization is required, services/controllers must check it explicitly rather than relying on `USER` role alone.

### 9.1. Endpoint exposing the CSRF token via Spring Security request attribute

```java
import java.security.Principal;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ExampleOrderController {

    @GetMapping("/api/csrf")
    Map<String, String> csrf(
            @RequestAttribute("_csrf") CsrfToken csrfToken) {
        return Map.of(
            "token", csrfToken.getToken(),
            "headerName", csrfToken.getHeaderName()
        );
    }

    @PostMapping("/api/orders")
    ResponseEntity<Map<String, String>> create(
            Principal principal,
            @RequestBody CreateOrderRequest request) {

        // Illustrates security flow only; no database yet.
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(Map.of(
                "requestId", request.requestId(),
                "owner", principal.getName(),
                "status", "created"
            ));
    }

    record CreateOrderRequest(String requestId) {}
}
```

In Spring Security 6, the request attribute token may be a masked version; tests must send back the exact token returned by the endpoint along with the **same cookie jar**. `GET /api/csrf` can create a session/token even for unauthenticated users; block unintended CORS on this endpoint and set proper cache headers. This example is **not** a complete multi-tenant login or production API configuration.

## 10. Filter-Level Testing with MockMvc + Spring Security Test

`MockMvc` dispatches requests through the Servlet pipeline **in the same JVM**, without opening a TCP port. Under `@SpringBootTest` or `@WebMvcTest` with filters enabled, it tests security rules, form login, CSRF, and controller mappings faster than live HTTP tests.

JUnit example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestBuilders.formLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderMockMvcSecurityIT {

    @Autowired MockMvc mvc;

    @Test
    void loginThenCreateOrder_withCsrf_succeeds() throws Exception {
        var loginResult = mvc.perform(
                formLogin()
                    .user("alice")
                    .password("secret")
            )
            .andExpect(status().is3xxRedirection())
            .andReturn();

        MockHttpSession session =
            (MockHttpSession) loginResult
                .getRequest().getSession(false);

        mvc.perform(post("/api/orders")
                .session(session)
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-mvc-001"}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.owner").value("alice"))
            .andExpect(
                jsonPath("$.requestId").value("it-mvc-001")
            );
    }

    @Test
    void missingCsrf_neverReachesController() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-mvc-002"}
                    """))
            .andExpect(status().isForbidden());
    }
}
```

### Interpreting MockMvc evidence accurately

- `formLogin()` and `csrf()` from `spring-security-test` are **test helpers** constructing valid requests in MockMvc. They do not verify that a real browser fetches and preserves tokens properly.
- `@WithMockUser` or `with(user("alice"))` quickly test authorization, yet **do not verify login credentials, `Set-Cookie`, or session fixation**.
- `@AutoConfigureMockMvc(addFilters = false)` strips security filters; when testing security integration, never disable filters to turn tests green.
- A `@WebMvcTest` with mocked services proves nothing about transactions, PostgreSQL, or auditing.
- `MockHttpSession` exercises server-side sessions in-JVM, yet does not enforce browser `Domain`/`Path`/`Secure`/`SameSite` rules like a real user agent.

### Two test groups to keep side by side

1. **MockMvc security/authorization tests:** cover many permission and error branches quickly, focused on filters and controllers.
2. **Live HTTP session/cookie/CSRF tests:** browser-like cookie jar, login redirects, cookie rotation, and token round-trips over sockets.

Do not force every business happy path to log in over the network when testing only repositories, and never rely solely on `@WithMockUser` as proof of a real session flow.

## 11. Testing Through a Real HTTP Server: `CookieManager` + CSRF + Form Login

This pattern highlights the difference between "a request with a mocked principal" and **a request traversing a real HTTP/Servlet session**.

The test uses `java.net.http.HttpClient` with a `CookieManager` rather than guessing cookie names. `HttpClient.Redirect.NEVER` lets us observe the login redirect instead of following it automatically and confusing a 200 login page with API success.

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class LiveSessionCsrfIT {

    @LocalServerPort int port;
    @Autowired ObjectMapper mapper;

    private HttpClient browserLikeClient;
    private URI base;

    @BeforeEach
    void newBrowserSession() {
        CookieManager cookies =
            new CookieManager(null, CookiePolicy.ACCEPT_ALL);

        browserLikeClient = HttpClient.newBuilder()
            .cookieHandler(cookies)
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        base = URI.create("http://localhost:" + port);
    }

    @Test
    void loggedInSession_requiresCsrfOnStateChangingRequest()
            throws Exception {

        String initialToken = getCsrfToken();

        String loginForm =
            "username=alice&password=secret&_csrf="
            + URLEncoder.encode(
                initialToken, StandardCharsets.UTF_8
            );

        HttpResponse<String> login =
            browserLikeClient.send(
                HttpRequest.newBuilder(base.resolve("/login"))
                    .header(
                        "Content-Type",
                        "application/x-www-form-urlencoded"
                    )
                    .POST(HttpRequest.BodyPublishers
                        .ofString(loginForm))
                    .build(),
                HttpResponse.BodyHandlers.ofString()
            );

        // Form-login success redirects in the sample config.
        assertThat(login.statusCode()).isBetween(300, 399);

        // CSRF token may rotate after authentication.
        String currentToken = getCsrfToken();
        String payload = """
            {"requestId":"%s"}
            """.formatted(UUID.randomUUID());

        HttpResponse<String> missingCsrf =
            postOrder(payload, null);

        assertThat(missingCsrf.statusCode())
            .isEqualTo(403);

        HttpResponse<String> valid =
            postOrder(payload, currentToken);

        assertThat(valid.statusCode()).isEqualTo(201);

        JsonNode body = mapper.readTree(valid.body());
        assertThat(body.path("owner").asText())
            .isEqualTo("alice");
        assertThat(body.path("requestId").asText())
            .isNotBlank();
    }

    private String getCsrfToken() throws Exception {
        HttpResponse<String> response =
            browserLikeClient.send(
                HttpRequest.newBuilder(
                    base.resolve("/api/csrf")
                ).GET().build(),
                HttpResponse.BodyHandlers.ofString()
            );

        assertThat(response.statusCode()).isEqualTo(200);
        return mapper.readTree(response.body())
            .path("token").asText();
    }

    private HttpResponse<String> postOrder(
            String payload, String token) throws Exception {
        HttpRequest.Builder request =
            HttpRequest.newBuilder(base.resolve("/api/orders"))
                .header(
                    "Content-Type", "application/json"
                );

        if (token != null) {
            request.header("X-CSRF-TOKEN", token);
        }

        return browserLikeClient.send(
            request.POST(
                HttpRequest.BodyPublishers.ofString(payload)
            ).build(),
            HttpResponse.BodyHandlers.ofString()
        );
    }
}
```

### Prerequisites for this example to run properly

- The app provides the configuration, users, and controller from Section 9.
- Java runtime supports `java.net.http.HttpClient`, Spring Boot runs an embedded Servlet server, and Jackson is available.
- The client preserves the **same cookie store** across GET CSRF → POST login → GET CSRF → POST order.
- Fetching a token before login can create a session; after login Spring Security may clear/rotate the CSRF token, so **fetch the token again**.
- `X-CSRF-TOKEN` matches the default of `HttpSessionCsrfTokenRepository`; customized apps should read `headerName` from the endpoint rather than hardcoding it.
- The demo controller does not use a DB yet, so `201` here proves only **security flow + controller**, not persistence.
- In production HTTPS, `Secure` cookies, proxies, `SameSite`, and browser rules need dedicated suites; Java `HttpClient`'s cookie policy **does not match every browser detail**.

### Why must we also test missing-token requests *after* login?

If you send a tokenless `POST` **before logging in**, `403` may be a CSRF rejection, yet it does not prove the app protects state changes from an already-authenticated user. Logging in first, fetching the fresh token, and testing both missing-token and valid-token requests on that session keeps the proof unambiguous.

## 12. Session Fixation: Changing the ID Without Losing Login

**Session fixation** is an attack where an adversary tricks a victim into logging in with a pre-known session identifier. A standard defense is **rotating the session ID upon successful authentication**.

In Spring Security Servlet, `sessionFixation().changeSessionId()` uses the Servlet container's ID-change mechanism when supported. Tests should observe:

1. Pre-login `GET /api/csrf` creates an anonymous session per configuration.
2. Record the session identifier received by the client (e.g., `JSESSIONID` cookie).
3. `POST` login with valid token and credentials.
4. Observe the post-login cookie/session ID per the app's session-fixation strategy.
5. Call a protected API using the new session; succeed with the current CSRF token.
6. Replay the old ID on a fresh client; it must not be authenticated as the new session.

**Never assert** that the session ID changes with one fixed algorithm or that the cookie is always named `JSESSIONID`: Spring Session or custom cookie serializers may differ. If the framework uses `newSession`, `migrateSession`, or a custom strategy, match assertions to the contract. A new session ID also **does not** mean the CSRF token stays identical; authentication can clear and regenerate the old token.

### Key negative case

An attempt to take a CSRF token from anonymous session A and submit it with authenticated session B must be rejected under session-backed CSRF. To test this, use **two HTTP clients with separate `CookieManager` instances**, never mixing cookie jars, and send A's raw token over B. If both clients accidentally share a cookie store, the negative test loses all meaning.

## 13. Login Failure, Logout, and Session Invalidation

### 13.1. Failed login

With form login, `POST /login` with missing/wrong password typically redirects to `/login?error`. Assertions should verify:

- No authenticated security context exists.
- No `USER`-privileged session is created merely because a `JSESSIONID` was issued.
- After failed login, a protected `POST` carrying valid CSRF is still blocked by the entry point / authorization.
- No "login success" audit entry is recorded on failed authentication.

Never assert only status `302`: both success and failure can redirect; inspect `Location`, session state, or a follow-up protected request.

### 13.2. Logout is an unsafe request

In Spring Security with CSRF enabled, logout is normally handled via `POST /logout` with a valid CSRF token. Calling `GET /logout` may display a confirmation page rather than logging out, depending on version/config.

Example flow:

```text
GET /api/csrf -> obtain token for authenticated session
POST /logout + token + session cookie
-> server invalidates session / clears security context
-> redirect or 204 response per policy
POST /api/orders with old cookie/token
-> must no longer be treated as authenticated
```

If the app configures logout to clear cookies, tests can also assert `Set-Cookie` expiry/`Max-Age` per policy; however, **expiring a browser cookie never substitutes for server-side session invalidation**. A malicious client can keep replaying the old cookie, and the server must still reject it.

### 13.3. Timeouts should not be measured with long sleeps

With a 15-minute session timeout, never put `Thread.sleep(900000)` in JUnit CI. Instead:

- Test idle expiration logic in the session store via TTL or a test clock where supported.
- Use a short timeout in a dedicated test profile or mock session clock if supported by the implementation.
- Assert follow-up request behavior once the server session is directly removed/invalidated in the fixture.
- Keep one small end-to-end expiry test in an appropriate pipeline if required operationally.

Server-side session invalidation (by an admin or expiration) does not immediately erase the browser's cookie, so tests must verify authentication via a follow-up request.

## 14. CSRF and Authorization: Two Independent Negative Suites

Suppose User A owns order `ord-A`, and User B owns `ord-B`.

### CSRF suite

```text
Given: User A is logged in, session cookie A is valid
When: POST /api/orders without CSRF token
Then: HTTP 403, no new order

Given: User A is logged in, session cookie A is valid
When: POST /api/orders with a random token or B's token
Then: HTTP 403, no new order

Given: User A is logged in, session cookie A is valid
When: POST /api/orders with session A's exact token
Then: passes CSRF filter so service runs
```

### Authorization suite

```text
Given: User B is logged in, B's CSRF token is valid
When: PATCH /api/orders/ord-A
Then: HTTP 403 (or 404 hiding existence per contract)
And: ord-A is unchanged, updated_by remains A/prior actor

Given: User B is logged in, B's CSRF token is valid
When: PATCH /api/orders/ord-B
Then: business update succeeds per contract
And: updated_by = B, created_by unchanged
```

**Note:** User B may hold the exact same `USER` role as A. `hasRole("USER")` does not enforce ownership. Enforce domain principal/tenant checks in service/repository queries or method security per design, then assert the real database state.

### Distinguishing 403 vs. 404 for access rights

Some APIs return `404` for resources not owned by the user to avoid disclosing existence. That can be the exact intended contract. Tests must not force every denied case to return `403`; the key invariant is **zero disclosure and zero unauthorized mutation**.

## 15. Testing Parallel Sessions, Multiple Tabs, and Cross-User Isolation

In real browsers, multiple tabs in the **same origin/profile** normally share a cookie jar and therefore share a session. Two separate browser profiles or two distinct HTTP clients represent two independent sessions.

### Critical scenarios

| Scenario | What to verify | Bug exposed |
|---|---|---|
| Two tabs sharing a session | Session shares principal; CSRF tokens are handled properly | Test thinks it uses two independent users while sharing cookies |
| Client A and B with separate `CookieManager`s | Identities, roles, and CSRF tokens never mix | Cookie store leakage across tests |
| User B logs in on the same browser | Session/CSRF rotates per policy | Stale `SecurityContext` stays active |
| Logout on Tab A | Tab B sharing cookie jar cannot stay authenticated once server invalidates session | Logout only clears client cookie |
| Concurrent valid POSTs | CSRF check drops no business updates; transactions stay safe | Session/store or entity races |
| Session fixation attempt | Old ID never becomes the new authenticated session | Unsafe session ID reuse |
| Tenant A/B | Valid CSRF still cannot cross tenants | AuthZ checks only role |

### CSRF token rotation and concurrent requests

If the application rotates tokens after login/logout or specific actions, in-flight requests may carry the previous token. Test this behavior against your contract. Never "fix" it by disabling CSRF for all requests when the frontend handles token refresh improperly. Retry/token-refresh logic must also avoid blindly replaying non-idempotent operations whose prior outcome is unknown.

## 16. Spring Session and External-to-JVM Session Persistence

In a single-node app, `HttpSession` may live in the servlet container's memory. When scaling horizontally or surviving restarts, **Spring Session** with Redis or JDBC is often used.

### Architecture

```mermaid
flowchart LR
    C["Browser\nSESSION cookie"] --> L["Load balancer"]
    L --> A["App node A"]
    L --> B["App node B"]
    A --> S[("Redis/JDBC\nSpring Session")]
    B --> S
    A --> D[("PostgreSQL\nBusiness data")]
    B --> D
```

An integration test running one Spring Boot instance with in-memory sessions **does not prove** Node B can restore a session created by Node A. When the session store is in scope, verify:

- Real store configuration and compatible session serialization.
- `SecurityContext` persistence and loading across corresponding instances.
- Synchronized timeout/TTL/invalidation across clients and nodes.
- Accurate session cookie name, serializer, `Path`, and `Secure` flags.
- Logging out on Node A stops Node B from accepting the invalidated session.
- Never share global test session keys across test methods or jobs.

### Using Testcontainers for the store when needed

Redis testing skeleton:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class RedisBackedSessionIT {

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>("redis:7-alpine")
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void store(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add(
            "spring.data.redis.port",
            () -> redis.getMappedPort(6379)
        );
    }

    // When the app integrates spring-session-data-redis:
    // log in over real HTTP, call APIs from the same cookie jar,
    // verify invalidation and multi-instance behavior per contract.
}
```

This is a **skeleton** requiring `spring-session-data-redis` dependencies, container readiness, and actual session repository wiring. Simply starting a Redis container **does not prove** the app uses Redis instead of in-memory sessions. Verify wiring, persistence/TTL, and optionally a second app instance when cross-node behavior is the goal.

### Do not rely on JUnit rollback to clean Redis sessions

A Redis session store and PostgreSQL business transactions are usually separate resources; JUnit `@Transactional` on JDBC never rolls back Redis keys. Tests must isolate session namespaces/containers and clean up clients/sessions explicitly rather than inferring cleanup from DB rollbacks.

## 17. Authentication Meets Persistence: End-to-End Tests with PostgreSQL

Suppose an app protects `POST /api/orders` with sessions/CSRF, stores orders with `created_by`, and writes an outbox event in the same PostgreSQL transaction. Tests must verify that **security filters block requests before persistence**.

### Test flow

```mermaid
sequenceDiagram
    participant B as HTTP test client + cookie jar
    participant S as Spring Security
    participant O as OrderService
    participant P as PostgreSQL Testcontainers
    B->>S: GET /api/csrf
    S-->>B: CSRF token + session cookie
    B->>S: POST /login credentials + token
    S-->>B: Authenticated session / redirect
    B->>S: GET /api/csrf
    S-->>B: Current token
    B->>S: POST /api/orders (session cookie, no token)
    S-->>B: 403
    B->>P: SELECT count(requestId)
    P-->>B: 0
    B->>S: POST /api/orders (session cookie + token)
    S->>O: Authenticated principal
    O->>P: INSERT order + outbox (transaction)
    P-->>O: COMMIT
    O-->>B: 201 Created
    B->>P: SELECT owner/created_by/outbox
    P-->>B: Correct committed rows
```

### PostgreSQL Testcontainers configuration

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderSecurityPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("authz_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // @Autowired JdbcTemplate jdbc;
    // @LocalServerPort int port;
    // Browser-like HTTP client with its own CookieManager.
    // Test:
    // 1. Log in as alice and fetch current CSRF token.
    // 2. POST invalid/missing CSRF: 403; COUNT orders=0.
    // 3. POST valid: 201; SELECT created_by='alice'.
    // 4. Log in as bob in a separate cookie jar.
    // 5. PATCH alice's order with bob's CSRF: forbidden/not found.
    // 6. Query: order unchanged and audit still accurate.
}
```

This is an **integration skeleton**, not a standalone compilable Java file without imports, controllers/services/repositories/migrations, and user fixtures. Identify the source of truth for identities: in-memory test users cover the security flow, yet **do not** verify loading users from PostgreSQL.

### Three technical constraints

1. A started database container does not mean Flyway/Liquibase migrations finished. Wait for app startup and verify schema/constraints.
2. `@Transactional` on a JUnit test does not roll back rows committed in a separate HTTP server transaction. Use unique `requestId`s and key-scoped cleanup, or disposable DBs/schemas.
3. If a Kafka/outbox relay exists, CSRF-rejected requests must produce zero outbox/events. On positive cases, querying the outbox alone does not prove Kafka delivery or consumer execution; test messaging separately.

## 18. CSRF with SPAs: Cookie Tokens, Request Headers, and CORS

SPAs typically obtain a CSRF token and attach it in `X-XSRF-TOKEN` or a contracted header. One configuration option is:

```java
CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();

// Must configure a csrfTokenRequestHandler compatible with
// your Spring Security version and how the SPA sends raw tokens.
```

**Never assume** `withHttpOnlyFalse()` alone completes SPA protection across all Spring Security 6 configurations. Explicitly determine whether the request handler expects a raw token from a header or a masked token from a form/request attribute, how deferred token loading behaves, and how refresh works after login/logout.

### Why can the CSRF cookie be non-`HttpOnly`?

In the double-submit-cookie pattern for SPAs, JavaScript must read the **CSRF token** cookie to echo it in a custom header. That does **not** mean the auth session cookie `JSESSIONID` should also be `HttpOnly=false`. The two cookies have different purposes and risk profiles:

- **Session cookie:** typically `HttpOnly`, `Secure`, `SameSite` as required.
- **CSRF cookie:** readable by JS in some patterns, requiring proper token binding and request handler setup.

### CSRF does not replace CORS

CORS controls which cross-origin JavaScript requests browsers allow to read responses or send specific headers/methods; it is not a general CSRF defense. A browser can submit a cross-site form `POST` without needing to read the response. Therefore:

- CORS `Access-Control-Allow-Origin` does not replace CSRF tokens.
- Wildcard CORS with credentials is neither valid nor safe for authenticated browser traffic.
- `SameSite` and `Origin`/`Referer` checks can serve as defense-in-depth, not arbitrary replacements for all protections.
- If `GET /api/csrf` can be read cross-origin with credentials due to misconfigured CORS, that is a configuration vulnerability to catch.

### How does XSS affect CSRF?

If an attacker runs arbitrary JavaScript inside a valid origin (XSS), they can issue same-origin requests and access or attach CSRF tokens under the application's design. CSRF defenses do not stop XSS-based attacks. Output encoding, CSP, dependency hygiene, avoiding DOM injection, and related defenses are still essential.

## 19. WebFlux Has Sessions and CSRF, Without the Servlet API

If a module uses **reactive Spring WebFlux**, the Servlet classes above do not carry over directly:

| Spring MVC Servlet | Reactive Spring WebFlux |
|---|---|
| `HttpSession` | `WebSession` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| `CookieCsrfTokenRepository` (Servlet) | `CookieServerCsrfTokenRepository` |
| `MockMvc` | `WebTestClient` + `spring-security-test` |
| `@WithMockUser` in MVC security tests | Corresponding reactive security context/mock support |
| Servlet `SecurityContext` persistence | Reactive `SecurityContext` in Reactor Context and matching repository |

Illustrative WebFlux configuration:

```java
@Bean
SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers("/api/csrf").permitAll()
            .pathMatchers(HttpMethod.POST, "/api/orders")
                .authenticated()
            .anyExchange().permitAll()
        )
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .build();
}
```

WebFlux uses its own reactive CSRF and session mechanisms. Never force `HttpSession`/`MockHttpSession` into reactive controllers, and never call `block()` on the event loop to inspect a session. With `WebTestClient`, distinguish **bind-to-application-context (no TCP)** from **bind-to-server against `RANDOM_PORT` (real TCP)**; each provides different evidence. Reactive R2DBC transaction tests also have different scoping from JUnit JDBC test transactions.

## 20. Common Session/Cookie/CSRF Testing Mistakes

### Mistake 1 — Using `@WithMockUser` and claiming login cookies work

The annotation injects a test security identity without verifying passwords, session cookies, or fixation. **Fix:** add a live HTTP login/cookie test.

### Mistake 2 — Using `@AutoConfigureMockMvc(addFilters=false)` and calling it a security IT

Security filter chains do not execute. **Fix:** keep filters enabled; never bypass the exact filter under verification.

### Mistake 3 — Expecting every unauthenticated POST to return 401

A request missing CSRF may be blocked with 403 before the authentication entry point runs. **Fix:** isolate CSRF vs. auth checks; supply a valid token to an anonymous session when testing authentication.

### Mistake 4 — `TestRestTemplate`/HTTP client does not persist cookies

`GET` token and `POST` login hit two separate sessions. **Fix:** use a `CookieManager`/cookie jar or propagate `Set-Cookie` to `Cookie` safely within host/path scope.

### Mistake 5 — Fetching the CSRF token before login and reusing it afterward

Spring Security can clear/rotate tokens upon authentication. **Fix:** `GET` the fresh token after login on the same session.

### Mistake 6 — Reusing User A's token with Session B

Session-backed CSRF must treat tokens from another session as invalid. **Fix:** use two independent cookie jars in negative tests.

### Mistake 7 — Treating cookie presence as logged in

Anonymous requests can create sessions and cookies too. **Fix:** assert against protected endpoints or the `SecurityContext`.

### Mistake 8 — Disabling CSRF to fix a HTTP 403 test failure

That 403 may prove the filter is working properly. **Fix:** use `csrf()` in MockMvc or a real token/cookie round-trip in live HTTP.

### Mistake 9 — Treating `USER` role as permission to modify anyone's order

URL roles differ from object-level ownership. **Fix:** run negative cross-user/cross-tenant tests and assert the DB is unchanged.

### Mistake 10 — Setting `Secure` cookies over local HTTP and blaming the server

Browsers and HTTP clients enforce `Secure` differently. **Fix:** distinguish local HTTP tests from HTTPS cookie policy tests.

### Mistake 11 — Configuring `SameSite=None` without `Secure`

Modern browsers reject such cookies. **Fix:** test HTTPS and cookie attributes in an appropriate environment.

### Mistake 12 — Overly permissive CORS on the CSRF JSON endpoint

Cross-origin pages could read tokens if misconfigured. **Fix:** verify CORS credentials, allowed origins, and caching policy.

### Mistake 13 — Checking only HTTP 403 without inspecting the DB

A controller/service might run via an unguarded path or wrong filter mapping. **Fix:** assert zero row/outbox/audit side effects.

### Mistake 14 — Sharing users/sessions across parallel tests

Logout, session rotation, or deletes break sibling tests randomly. **Fix:** give each test its own `CookieManager`, user/tenant/test IDs, and clean session-store namespace.

### Mistake 15 — Expecting PostgreSQL rollback to clean Redis sessions

External session stores do not join JDBC transactions. **Fix:** clean up session keys/TTLs/containers per lifecycle.

## 21. Diagnostic Table When a Security Integration Test Fails

| Symptom | Primary hypothesis | Evidence to gather |
|---|---|---|
| POST always 403, GET succeeds | Missing CSRF token, wrong header, different session | Request headers, cookie jar, CSRF repository/handler |
| POST login redirects to `/login?error` | Wrong user/password/encoder | Login response `Location`, authentication event, test user fixture |
| Login 302 succeeds yet API stays anonymous | Cookie not sent back, security context not persisted | `Set-Cookie`/`Cookie` headers, session store, `SecurityContextRepository` |
| Passes MockMvc, fails live HTTP | Mock session bypasses cookie rules, proxy/port/cookie policy | Live request/response, cookie manager, server profile |
| Session ID unchanged after login | Different fixation config/strategy | Before/after cookies, servlet session strategy |
| Session changed yet old token fails | CSRF rotation working as intended | `GET` fresh token post-auth |
| Still able to call API after logout | Session not invalidated, another token still valid, exempt route | Server session state, logout handler, URL matcher |
| User B modifies User A's order | Missing ownership filter/method security | Principal, DB owner, authorization decision |
| CORS fails in browser yet cURL passes | Mismatched cross-origin/credentialed policy | Preflight `OPTIONS`, response CORS headers, `SameSite` |
| Cookie not returned behind HTTPS proxy | `Secure`/`Domain`/`Path`/forwarded scheme | `Set-Cookie`, effective public host/proxy config |
| Suite fails from stale Redis sessions | Session store leakage / unreset TTL | Redis namespace, test IDs, active sessions |
| HTTP 201 yet wrong audit user | Principal not propagated to persistence/async | Authentication principal, audit source, DB row |
| Build green yet security ITs never ran | Test discovery/tag/task skipped | JUnit XML testcase count, Gradle/Maven config |

**Diagnostic order:** first confirm the real request hit the right filter chain; then inspect cookie/session state, CSRF token source, authentication, authorization, controller, and DB outcome. Never raise timeouts or disable security just to silence symptoms.

## 22. Test Isolation, Fixtures, and CI for Session-Based Security

### 22.1. One browser context per test

- Create a fresh `CookieManager` per test method.
- Never share cookie jars or `MockHttpSession` instances across users or parallel tests.
- Use scoped synthetic user IDs or login fixtures in isolated DB schemas.
- Make every order/`requestId` unique; avoid table-wide `SELECT COUNT(*)` if concurrent jobs write rows.
- For Redis/JDBC session stores, use dedicated test containers, schemas, or namespaces with explicit cleanup.
- Never store raw session IDs, auth cookies, or CSRF tokens in CI artifacts.

### 22.2. Watch the right transaction boundary

- User/order fixtures must **commit** before HTTP server threads read them.
- `@Transactional` on JUnit tests never rolls back rows committed by the HTTP server.
- HTTP 403 must result in **zero DB mutations** within the use case.
- Permitted updates must record `created_by`/`updated_by` matching the real principal or actor per audit policy.
- If the service emits outbox/Kafka events, negative tests verify zero events emitted; positive tests do not claim broker delivery solely from DB commits.

### 22.3. Handling sensitive test data safely

- Test passwords are synthetic with test-only encoders/policies; never use production credentials.
- Never print `Cookie`, `Set-Cookie`, CSRF tokens, bearer tokens, or PII-bearing bodies in logs.
- Safe diagnostics include anonymized test principal IDs, response statuses, `requestId`s, session-count/TTL metrics, and error categories.
- For real password hashing, use the app's real password encoder; prevent demo `{noop}` configs from leaking into production profiles.

### 22.4. Running cleanly in CI

- Ensure JUnit/Gradle/Maven actually discover and run security tests rather than reporting an empty green build.
- If required tests were skipped or unexecuted, do not mark the security boundary verified.
- Split a fast MockMvc suite (broad permission/CSRF matrix) from a smaller live HTTP/session/store suite (real cookie transport).
- Pin Spring Boot/Security/Testcontainers versions per project and avoid tests coupled to version-internal details.
- With Redis/PostgreSQL Testcontainers, distinguish Docker/engine readiness and migration errors from security/product defects.

## 23. Practice Exercise: Designing Five Boundary-Accurate Tests

**Context:** An order management app uses form login and exposes `POST /api/orders`, `PATCH /api/orders/{id}`, and `POST /logout`. Users Alice and Bob hold role `USER`. PostgreSQL stores `orders(owner_id, request_id, status, updated_by)`, sessions use cookies, and CSRF is enabled.

### Case A — Real session login over HTTP

**Given:** Client A has a fresh `CookieManager`.

**When:** `GET` token, `POST` login with Alice's credentials and CSRF, then `GET` current token.

**Then:** A protected request with the new cookie and fresh token executes as Alice; never self-declare `userId=alice` to bypass login. Record statuses/redirects, sanitized cookie names/attributes, and the server-observed principal.

### Case B — Missing/wrong CSRF

**Given:** Alice is logged in; order fixture does not yet exist.

**When:** `POST` create order: attempt 1 with no token, attempt 2 with garbage token, attempt 3 with Bob's token alongside Alice's cookie.

**Then:** All are blocked with 403 per CSRF policy; PostgreSQL contains no order/outbox row; Alice remains authenticated on a subsequent request with a valid token.

### Case C — Valid CSRF but missing permissions

**Given:** Bob is authenticated with Bob's valid CSRF token.

**When:** `PATCH` an order owned by Alice.

**Then:** API returns 403 or 404 per contract; Alice's order and audit rows remain unchanged. Proves a valid CSRF token **never grants resource ownership**.

### Case D — Session fixation + logout

**Given:** An anonymous `GET` created Session A.

**When:** Login succeeds, obtain Session B per strategy, and log out with the current token.

**Then:** Old Session A never becomes authenticated; Session B is invalidated after logout; replaying old cookies cannot invoke business actions. Never equate disappearing `Set-Cookie` with server-side invalidation.

### Case E — Multi-node session store

**Given:** Real Spring Session Redis/JDBC and two application instances sharing the configured store.

**When:** Log in on Instance 1, send a follow-up request to Instance 2 with the same cookie, and log out on Instance 2.

**Then:** Instance 1 also rejects the invalidated session. If only one instance runs, explicitly state the test proves single-node session persistence rather than cross-node consistency.

### Team evidence sheet

| Boundary | Input/fixture | Expected & observation method |
|---|---|---|
| HTTP transport | `Set-Cookie` and `Cookie` via client jar | Cookie scope and session reuse work |
| Spring Security | Login, CSRF, URL/method auth | Authenticated principal, 403/redirect accurate |
| CSRF repository | Token from session/cookie | Missing/wrong/cross-session rejected |
| Authorization | Alice/Bob + ownership | Bob cannot modify Alice's order |
| PostgreSQL | Committed fixtures | Zero mutation on 403, right audit actor on success |
| Session store | Redis/JDBC if present | TTL/invalidation and cross-node consistency |
| CI | JUnit report, test profile, run ID | Security ITs genuinely executed, not skipped |

**Completion criteria:** At least one **live HTTP** test maintains a cookie jar and executes `GET` CSRF → `POST` login → `GET` fresh CSRF → `POST` protected API, alongside negative 403 cases and persistence checks when DB is in scope. MockMvc tests add coverage, yet do not replace real cookie flows.

## 24. Pre-Merge Review Checklist

- [ ] Distinguished session, cookie, CSRF token, authentication, and authorization?
- [ ] Test names clearly indicate in-process MockMvc vs. real HTTP server?
- [ ] For form login, verified exact redirect/entry-point behavior rather than assuming 401 everywhere?
- [ ] Security filters actually enabled in tests; no `addFilters=false` masking bugs?
- [ ] When `@WithMockUser` is used, explicitly noted that login/cookies are outside its evidence?
- [ ] Live HTTP clients use separate `CookieManager`/cookie jars per user and test?
- [ ] `GET` token genuinely creates/loads CSRF and `POST` sends it with the same session cookie?
- [ ] Fresh token fetched after login/logout when token rotation is enabled?
- [ ] Missing, wrong, and cross-session tokens rejected with zero DB side effects?
- [ ] Successful authentication is not conflated with resource-owner authorization?
- [ ] User A/B, role/scope, and negative ownership tests included?
- [ ] Session fixation tested against the app's actual strategy?
- [ ] Logout/expiration invalidates the server session, not merely clearing the client cookie?
- [ ] Cookie `HttpOnly`/`Secure`/`SameSite`/`Path`/`Domain` attributes checked, with HTTPS tests where needed?
- [ ] CORS, `SameSite`, CSRF, and XSS treated as distinct security layers?
- [ ] For SPAs, `CookieCsrfTokenRepository`/request handler matches the Spring Security version?
- [ ] When using Spring Session, real Redis/JDBC stores are tested without state leakage?
- [ ] For WebFlux, used `WebSession`/`SecurityWebFilterChain` instead of Servlet APIs?
- [ ] HTTP session security tests use committed PostgreSQL fixtures and explicit cleanup?
- [ ] JUnit transaction rollbacks never mistaken for HTTP server rollbacks?
- [ ] Audit/outbox/Kafka never created for unauthorized or CSRF-invalid requests?
- [ ] Tests run independently and in suites without CI skips or cross-job cookie mixing?
- [ ] CI logs redact session cookies, tokens, passwords, and sensitive data?

## 25. Self-Check Questions

**1. Does a `JSESSIONID` cookie prove a user is logged in?** No. Anonymous requests fetching a CSRF token can also create a session and cookie.

**2. Must a session cookie store roles and profiles inside itself?** Usually no. The session ID is a server-side lookup key; auth policy decides where state resides.

**3. Why do browser-sent session cookies create CSRF risk?** Because cross-site requests can exploit the user's ambient credentials even when the user never initiated the action.

**4. Does `GET` require a CSRF token by default?** Typically no under Spring Security's default matcher; `GET` must keep safe semantics and may still require authentication/authorization.

**5. Must an unauthenticated POST missing CSRF always return 401?** No. `CsrfFilter` can return 403 before the authentication entry point runs.

**6. Does `@WithMockUser` test passwords or login cookies?** No. It only injects a security identity into the test context/request.

**7. Does `MockMvc.with(csrf())` prove the frontend reads cookie/session tokens properly?** No. It is a test helper generating a valid token in a mock request; live HTTP round-trips are needed to test client flows.

**8. Why fetch a fresh CSRF token after successful login?** Because Spring Security may invalidate/rotate the old token when authentication changes.

**9. What does session fixation protection prevent?** It prevents a pre-existing session identifier from being reused as an authenticated session after the victim logs in.

**10. Is clearing the browser cookie enough for logout?** No. Server-side session invalidation/revocation is required per contract, since malicious clients can keep replaying old cookies.

**11. Does an `HttpOnly` cookie prevent CSRF automatically?** No. It blocks JavaScript from reading the cookie, yet the browser still attaches it on matching requests.

**12. Does `SameSite=Lax` replace all CSRF defenses?** No. It restricts certain cross-site requests, yet does not replace token/Origin policies or protect every context.

**13. Is a JWT transmitted in a cookie automatically immune to CSRF?** No. Whenever the browser attaches the cookie automatically, CSRF risk must be evaluated.

**14. Why does Spring Security 6 mask CSRF tokens?** Some request handlers mask tokens to mitigate BREACH side-channel attacks; raw cookie tokens and masked attributes must be configured consistently for SPAs.

**15. Does a valid CSRF token allow Bob to edit Alice's order?** No. Authorization and ownership are independent of CSRF.

**16. Are `HttpSession` and `WebSession` directly interchangeable?** No. They belong to Servlet MVC and reactive WebFlux stacks, respectively.

**17. Does starting a Redis container prove the app uses Spring Session Redis?** No. You must verify effective wiring, session save/load, TTL, and invalidation.

**18. Why doesn't `@Transactional` on JUnit roll back rows committed by a live HTTP API?** Because the server processes requests on a separate thread and transaction; use post-commit fixtures and cleanup.

**19. Is HTTP 403 proof enough that no order was created?** Not if persistence is in scope; query the corresponding DB/outbox/Kafka outcome.

**20. What is the single most important principle of this lesson?** Assert every real boundary—cookies, session store, CSRF filter, principal, permissions, and DB commit—rather than inferring full security from one status code.

**Conclusion:** Sessions, cookies, and CSRF connect the browser to the Spring Security filter chain while serving **distinct responsibilities**. Cookies typically carry session IDs; sessions hold authentication state; CSRF tokens stop unsafe requests from abusing ambient cookies; authorization decides whether a user may act on a resource. A trustworthy integration suite tests login/session rotation/token fetch/submission/logout end-to-end, separates MockMvc from live HTTP, covers negative cases, and observes PostgreSQL/Redis/Kafka when in scope. With JUnit, Spring TestContext, Testcontainers, and isolated fixtures, your tests yield accurate technical evidence and stay reliable in CI.
