# Testing Headers on Success, Redirect, and Error Responses

## 1. Why Testing Only HTTP 200 Is Not Enough

In the **HTTP Header Architecture** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module, browser-protection policies are delivered inside **HTTP response headers**. Spring Security combines security headers with independent mechanisms such as CSRF, CORS, Content Security Policy (CSP), HTTP Strict Transport Security (HSTS), the HTTP firewall, authentication, and session protection.

A basic test often calls `GET /health`, sees `200 OK` with `X-Content-Type-Options: nosniff`, and concludes "every response is safe." That conclusion is incomplete. Real users and browsers also receive:

- **2xx**: HTML pages, JSON APIs, file downloads, `201 Created`, `204 No Content`.
- **3xx**: login redirects, URL redirects, HTTP→HTTPS redirects, `304 Not Modified`.
- **4xx**: `401 Unauthorized`, `403 Forbidden` from CSRF or authorization, `404 Not Found`, `429 Too Many Requests`.
- **5xx**: application `500 Internal Server Error`, proxy-generated `502 Bad Gateway` or `503 Service Unavailable`.

A `302` response can carry an HTML body or navigation info, a `500` error page can display server-generated content, and a `401`/`403` response may need to prevent caching sensitive data. **Nothing guarantees they are produced by the same layer** or traverse the same security filter chain.

Example redirect sequence:

```http
HTTP/1.1 302 Found
Location: /login
X-Content-Type-Options: nosniff
Cache-Control: no-store
```

Then the browser sends a **new** request to `/login`:

```http
HTTP/1.1 200 OK
Content-Type: text/html
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; object-src 'none'
```

These are **two separate responses**. Having CSP on the second response does not prove the first response also had CSP, and vice versa.

### Learning Objectives

After this lesson, you will be able to:

1. Design a **test matrix for HTTP response headers by status, route, and response-producing layer**.
2. Use **MockMvc** to verify headers on Servlet `200`, `302`, `401`, `403`, and `500` responses.
3. Use **WebTestClient** to test the corresponding cases on Reactive/WebFlux.
4. Distinguish errors produced by Spring Security, controllers, the HTTP server/container, the firewall, and gateways/CDNs.
5. Verify HSTS under HTTPS conditions, consistent CSP/`X-Frame-Options`, proper caching, and avoid misinterpreting CORS preflights.
6. Inspect live responses using `curl` and DevTools Network/Console, spotting headers added, dropped, or duplicated across proxies.

## 2. Mental Model: Which Layer Handles the Request?

On Servlet, `FilterChainProxy` selects a `SecurityFilterChain`. If the request traverses a chain containing `HeaderWriterFilter`, configured `HeaderWriter`s get to write headers before response commit. On Reactive, `WebFilterChainProxy` selects a `SecurityWebFilterChain`; `HttpHeaderWriterWebFilter` coordinates `ServerHttpHeadersWriter`s.

However, not every response comes back from a Spring MVC/WebFlux controller.

```mermaid
flowchart TD
    A[Client request] --> B{Handled by CDN / gateway?}
    B -->|Cache hit or edge error| E[Response generated at edge]
    B -->|Forwarded to backend| C{Does request enter security chain?}
    C -->|Yes| D[Spring Security filters / web filters]
    C -->|Rejected very early| F[Container / firewall / HTTP server error]
    D --> G{Outcome}
    G --> H[2xx from handler]
    G --> I[3xx redirect]
    G --> J[401 / 403 from auth or CSRF]
    G --> K[4xx / 5xx handled by app]
    H --> L[Backend response + headers]
    I --> L
    J --> L
    K --> L
    F --> M[Error response per error-producing layer]
    L --> N[Proxy / CDN may add, edit, or strip headers]
    M --> N
    E --> O[Headers received by final client]
    N --> O
```

This diagram illustrates **origin and protection opportunities**, not absolute filter invocation order. Some errors are handled via error dispatches or exception handlers, and some failures happen **before a valid HTTP response even exists** (such as a failed TLS handshake). Tests therefore should not force an "identical absolute header set" for every case without considering which layer produced the response.

### 2.1. Three Complementary Testing Layers

| Layer | Tooling | What it can prove | Limitations |
| --- | --- | --- | --- |
| **Writer/filter configuration** | Unit tests for writers, matchers | Writer emits desired value for a mock request. | Does not prove real requests hit the right chain. |
| **Integrated application** | MockMvc or WebTestClient | Status and headers from security chain + handler in test context. | Does not test real TLS, reverse proxies, or CDNs. |
| **Public HTTP and browser** | `curl`, DevTools, browser testing | Final headers client receives, differences across redirects, edge, and some CSP/HSTS/CORS behavior. | Does not immediately identify which backend class wrote the header. |

A strong test strategy uses all three layers when a system involves reverse proxies, HTTPS, or multiple security chains.

## 3. Selecting Headers to Test by Response Type

Not all headers carry the same meaning across every status. `Content-Security-Policy` for scripts/iframes matters primarily on **HTML documents rendered by browsers**. `Strict-Transport-Security` applies to an HTTPS host, not just one HTML page. `Cache-Control` must be evaluated by data sensitivity and how responses are stored.

| Header / group | What to check? | Common confusion |
| --- | --- | --- |
| `X-Content-Type-Options` | `nosniff` present on protected responses; accurate MIME for JS/CSS. | `nosniff` does not fix a wrong `Content-Type` sent by the server. |
| `X-Frame-Options` | `DENY` or `SAMEORIGIN` per policy; no conflicting duplicates. | May still be restricted by CSP `frame-ancestors`. |
| CSP | Approved directives on **actual HTML documents**; no conflicting duplicate policies. | Report-Only CSP does not enforce; multiple enforcing CSPs can stack. |
| HSTS | One appropriate policy over **valid HTTPS**; right `max-age` and subdomains. | Absence on HTTP localhost is not necessarily a bug. |
| `Cache-Control` / `Pragma` / `Expires` | `no-store` for sensitive data; reasonable caching for public assets. | `204` or redirects may also need explicit policies. |
| `Referrer-Policy` | Limits source URL leakage per design. | Does not replace removing tokens from URLs. |
| `Permissions-Policy` | On documents needing camera/microphone/geolocation restrictions. | Header on a JSON API does not govern an already-loaded SPA document. |
| `Access-Control-Allow-*` | Proper origin, methods, credentials, and preflight. | A CORS error does not mean CSP is missing. |
| `Set-Cookie` | Session/CSRF cookies have right `Secure`, `HttpOnly`, `SameSite`, Domain/Path. | **Multiple** valid `Set-Cookie` headers can exist; never deduplicate blindly. |
| `Location` | Redirects to expected scheme and host; no open redirect. | `302` and the target URL are two separate responses. |
| `WWW-Authenticate` | Proper challenge if `401` comes from HTTP Basic/Bearer. | `403` generally does not carry the same meaning as `401`. |

### 3.1. Defaults Vary by Version

In many Spring Security 6.x releases with default headers enabled, you commonly see:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

This is a **conditional reference baseline**: HSTS is normally emitted when Spring Security recognizes the request as HTTPS/secure. Some versions also emit `X-XSS-Protection: 0`; that header is historical. CSP is **not** enabled by default with a universal allowlist suited to every app.

To write accurate assertions, verify the Spring Security version loaded at runtime and your approved policy—**never hardcode an assumed list for all versions and chains**.

## 4. Matrix of Status Codes and Response Sources

| Group | Concrete scenario | Typical producer | What to watch when testing |
| --- | --- | --- | --- |
| `200 OK` | HTML, JSON, static assets | Controller/resource server | Security chain, CSP on HTML, MIME, and caching. |
| `201 Created` | POST creating a resource | Handler/API | `Location` if present, caching/auth; CSRF with session cookies. |
| `204 No Content` | DELETE/OPTIONS or bodyless endpoint | Handler/CORS | Headers can be present despite an empty body. |
| `206 Partial Content` | Range request file download | HTTP server/resource handler/CDN | `Content-Range`, caching, security policy on partial responses. |
| `301/302/303` | URL move, login redirect | Controller/security/gateway | `Location`, headers on the redirect itself, and target host. |
| `307/308` | Method-preserving redirect per HTTP semantics | Gateway/controller | Avoid redirecting sensitive POSTs to untrusted hosts. |
| `304 Not Modified` | Conditional GET | Resource handler/proxy/cache | No body; metadata may differ from `200`; test cache behavior. |
| `401 Unauthorized` | Unauthenticated | Authentication entry point | `WWW-Authenticate` if appropriate, headers, and caching. |
| `403 Forbidden` | CSRF or authorization | Security filters/handler | Distinguish CSRF token failures from permissions and CORS. |
| `404 Not Found` | No handler for URL | Framework/container/gateway | May be a custom error page or different mapping/dispatch. |
| `429 Too Many Requests` | App/edge rate limiter | Application/gateway | `Retry-After` if present; avoid caching personal data. |
| `500 Internal Server Error` | Exception or app-returned status | Handler/error handling | Distinguish **explicit 500 return** from **unhandled exception**. |
| `502/503` | Upstream failure, maintenance | Proxy/CDN/HTTP server | May never pass through backend Spring Security. |

Inspect **policy scope** instead of forcing every response to look identical. For example, `304` is not a normal response with a body; `204` does not need `Content-Type: text/html`. Conversely, an HTML error page rendered in a browser still warrants CSP checks if required by your architecture.

## 5. Servlet: Building a Sample Environment with Controlled Statuses

The goal here is a complete example able to test multiple statuses **without intentionally crashing the server**. The illustrative code targets Spring Security 6.x / Spring Boot 3.x with Jakarta Servlet. Test annotation/package names may vary in newer releases; verify against actual dependencies.

### 5.1. Security Chain Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class ServletStatusSecurityConfig {

    @Bean
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/demo/**").permitAll()
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "object-src 'none'; " +
                    "frame-ancestors 'none'")));

        // Do not disable CSRF so tests can verify POSTs missing tokens.
        return http.build();
    }
}
```

Key points:

- `/demo/**` is `permitAll` so login is not required, **yet it still passes through the security chain** and receives headers from matching writers.
- `/private` requires authentication; with HTTP Basic enabled, unauthenticated requests typically receive `401` with the appropriate challenge.
- CSRF remains enabled by default for unsafe requests per configuration; a POST missing a CSRF token can be rejected with `403`.
- The CSP here is an **illustrative policy**, not automatically suited for SPAs using CDNs/inline scripts or cross-origin APIs.

This configuration is for a learning environment. If your application already has a production chain, **do not add a new overlapping chain** just to test headers: place assertions into tests for the existing chain.

### 5.2. Controller Explicitly Producing 200, 302, and 500

```java
import java.net.URI;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ServletStatusDemoController {

    @GetMapping("/demo/ok")
    ResponseEntity<String> ok() {
        return ResponseEntity.ok("ok");
    }

    @GetMapping("/demo/redirect")
    ResponseEntity<Void> redirect() {
        return ResponseEntity.status(HttpStatus.FOUND)
            .location(URI.create("/demo/ok"))
            .build();
    }

    @GetMapping("/demo/error")
    ResponseEntity<String> controlledError() {
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body("synthetic test error");
    }
}
```

**Distinguish carefully:** `/demo/error` explicitly returns status `500`; it **does not fully simulate unhandled exceptions**, default Servlet container error pages, or gateway `502` responses. This lets you test header behavior on **controller-generated responses** before expanding to other error paths.

Diagram of test paths:

```mermaid
sequenceDiagram
    participant T as MockMvc
    participant S as Spring Security chain
    participant H as Demo controller
    T->>S: GET /demo/ok
    S->>H: permitAll
    H-->>S: 200 OK
    S-->>T: 200 + security headers
    T->>S: GET /demo/redirect
    S->>H: permitAll
    H-->>S: 302 + Location
    S-->>T: 302 + security headers
    T->>S: GET /private (no auth)
    S-->>T: 401 + auth challenge + headers
    T->>S: POST /demo/ok (missing CSRF)
    S-->>T: 403 + security headers
    T->>S: GET /demo/error
    S->>H: permitAll
    H-->>S: Intentional 500
    S-->>T: 500 + security headers
```

Exact execution and headers on error paths still depend on version/filter chain; this matrix represents **expectations to verify in the configured sample environment**, not a guarantee for every failing server.

## 6. Servlet: MockMvc Testing by Status Group

### 6.1. Success 200 and HTTPS/HSTS

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletResponseHeaderMatrixTest {

    @Autowired
    MockMvc mvc;

    @Test
    void successResponseHasBaselineAndCsp() throws Exception {
        mvc.perform(get("/demo/ok").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Content-Type-Options", "nosniff"))
            .andExpect(header().string("X-Frame-Options", "DENY"))
            .andExpect(header().string("Content-Security-Policy",
                containsString("frame-ancestors 'none'")))
            .andExpect(header().string("Cache-Control",
                containsString("no-store")))
            .andExpect(header().string("Strict-Transport-Security",
                containsString("max-age=")));
    }
}
```

`secure(true)` makes `MockHttpServletRequest` appear secure. It helps test Spring Security's HSTS writer condition; it **does not verify certificates, TLS handshakes, trusted forwarded headers, or real gateways**.

### 6.2. Redirect 302 Must Be Tested Separately

Add a test method to the same class:

```java
@Test
void redirectHasItsOwnHeaders() throws Exception {
    mvc.perform(get("/demo/redirect").secure(true))
        .andExpect(status().isFound())
        .andExpect(header().string("Location", "/demo/ok"))
        .andExpect(header().string("X-Content-Type-Options", "nosniff"))
        .andExpect(header().string("Content-Security-Policy",
            containsString("frame-ancestors 'none'")));
}
```

In MockMvc, the test inspects the controller-generated `302` **without automatically following redirects**. This is helpful: inspecting only the final `200` after redirecting would miss headers on the `302` itself.

`Location` is a functional navigation header. Checking it catches redirects to HTTP when HTTPS is required or to untrusted hosts (open redirect), whereas `X-Content-Type-Options`/CSP **do not automatically** prevent wrong-host redirects. Protect redirect construction logic separately.

### 6.3. Unauthorized 401 from the Authentication Entry Point

In the sample environment, `GET /private` without credentials:

```java
@Test
void unauthorizedResponseStillHasSecurityHeaders() throws Exception {
    mvc.perform(get("/private").secure(true))
        .andExpect(status().isUnauthorized())
        .andExpect(header().exists("WWW-Authenticate"))
        .andExpect(header().string("X-Content-Type-Options", "nosniff"))
        .andExpect(header().string("Content-Security-Policy",
            containsString("frame-ancestors 'none'")));
}
```

With HTTP Basic, `401` usually includes `WWW-Authenticate`. In apps using form login, unauthenticated requests may get a `302` to the login page instead of `401`. With Bearer tokens, the challenge differs too. **Tests must match your app's entry point**, rather than forcing every security config to return the same status.

### 6.4. Forbidden 403 from CSRF Differs from Authorization 403

Because `/demo/**` permits access while CSRF stays enabled, a POST missing a token can be rejected before reaching a controller:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Test
void missingCsrfTokenReturns403WithHeaders() throws Exception {
    mvc.perform(post("/demo/ok").secure(true))
        .andExpect(status().isForbidden())
        .andExpect(header().string("X-Content-Type-Options", "nosniff"))
        .andExpect(header().string("Content-Security-Policy",
            containsString("frame-ancestors 'none'")));
}
```

Even though the controller only defines `GET /demo/ok`, here `CsrfFilter` has a chance to reject the POST **before MVC returns `405 Method Not Allowed`**. If CSRF is disabled, session cookies are unused, or CSRF matchers differ, results can vary; check your actual configuration.

To test **authorization 403**, you need a route with an authorization rule and an authenticated user lacking that role/permission. Never run a POST missing a CSRF token and conclude authorization works properly.

### 6.5. Controller-Generated Status 500

```java
@Test
void controllerGenerated500HasSecurityHeaders() throws Exception {
    mvc.perform(get("/demo/error").secure(true))
        .andExpect(status().isInternalServerError())
        .andExpect(header().string("X-Content-Type-Options", "nosniff"))
        .andExpect(header().string("Content-Security-Policy",
            containsString("frame-ancestors 'none'")));
}
```

This test verifies an **application-built `500` response**. Do not assume every unhandled exception, container error page, or gateway `502` emits identical headers.

### 6.6. Plain HTTP Does Not Emit HSTS by Default

```java
@Test
void ordinaryHttpRequestDoesNotReceiveHstsByDefault() throws Exception {
    mvc.perform(get("/demo/ok").secure(false))
        .andExpect(status().isOk())
        .andExpect(header().doesNotExist("Strict-Transport-Security"))
        .andExpect(header().string("X-Content-Type-Options", "nosniff"));
}
```

This test assumes the default HSTS writer has not been customized to emit on insecure requests. `Strict-Transport-Security` is only meaningful when remembered by browsers over **trusted HTTPS**. If the public gateway emits HSTS, mock/internal HTTP backends may omit it while public HTTPS responses remain correct.

### 6.7. Writing a Helper to Avoid Inconsistent Assertions

Across many URLs and statuses, you can create a helper checking headers **required on every security-chain response**:

```java
import org.springframework.test.web.servlet.ResultActions;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.hamcrest.Matchers.containsString;

// Helper inside the test class; do not apply mechanically to edge responses.
private void expectCoreHeaders(ResultActions actions) throws Exception {
    actions
        .andExpect(header().string("X-Content-Type-Options", "nosniff"))
        .andExpect(header().string("Content-Security-Policy",
            containsString("frame-ancestors 'none'")));
}
```

Include in the helper only policies **genuinely required across all selected routes**. HTML document CSP does not necessarily match JSON API CSP, and public asset caching differs from account responses. Overly broad helpers can force the app into a wrong policy.

## 7. Reactive/WebFlux: Building the Same Matrix with ServerHttpSecurity

WebFlux uses `ServerHttpSecurity`, `SecurityWebFilterChain`, and `HttpHeaderWriterWebFilter`, not Servlet's `HeaderWriterFilter`. The Spring Security 6.x Reactive example below matches the Servlet configuration in intent:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveStatusSecurityConfig {

    @Bean
    SecurityWebFilterChain reactiveChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/demo/**").permitAll()
                .anyExchange().authenticated())
            .httpBasic(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "object-src 'none'; " +
                    "frame-ancestors 'none'")))
            .build();
    }
}
```

In an app with multiple `SecurityWebFilterChain`s, extend only the chain managing the routes under test—never create a new overlapping chain to "force" headers.

### 7.1. Reactive Controller with 200, 302, and 500

```java
import java.net.URI;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReactiveStatusDemoController {

    @GetMapping("/demo/ok")
    Mono<ResponseEntity<String>> ok() {
        return Mono.just(ResponseEntity.ok("ok"));
    }

    @GetMapping("/demo/redirect")
    Mono<ResponseEntity<Void>> redirect() {
        return Mono.just(ResponseEntity.status(HttpStatus.FOUND)
            .location(URI.create("/demo/ok"))
            .build());
    }

    @GetMapping("/demo/error")
    Mono<ResponseEntity<String>> controlledError() {
        return Mono.just(ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body("synthetic test error"));
    }
}
```

This is likewise an **intentional 500**, not simulating all behaviors of exception handlers, WebFlux error handlers, Netty's HTTP parser, or gateways.

### 7.2. WebTestClient: 200 and 302

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveResponseHeaderMatrixTest {

    @Autowired
    WebTestClient client;

    @Test
    void successHasBaselineAndCsp() {
        client.get().uri("/demo/ok").exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals("X-Content-Type-Options", "nosniff")
            .expectHeader().valueMatches(
                "Content-Security-Policy", ".*frame-ancestors 'none'.*");
    }

    @Test
    void redirectHasItsOwnHeaders() {
        client.get().uri("/demo/redirect").exchange()
            .expectStatus().isEqualTo(302)
            .expectHeader().valueEquals("Location", "/demo/ok")
            .expectHeader().valueEquals("X-Content-Type-Options", "nosniff");
    }
}
```

`WebTestClient` in this example does not follow redirects automatically; the `302` response is verified directly. To inspect the target page, send a second request to `/demo/ok`.

### 7.3. WebTestClient: 401, 403, and 500

Add these test methods to the same class:

```java
@Test
void unauthorizedStillHasHeaders() {
    client.get().uri("/private").exchange()
        .expectStatus().isUnauthorized()
        .expectHeader().exists("WWW-Authenticate")
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff");
}

@Test
void missingCsrfTokenReturns403() {
    client.post().uri("/demo/ok").exchange()
        .expectStatus().isForbidden()
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff");
}

@Test
void controlled500StillHasHeaders() {
    client.get().uri("/demo/error").exchange()
        .expectStatus().is5xxServerError()
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff");
}
```

These tests assume default CSRF is enabled, HTTP Basic is the authentication entry point, and security headers are not disabled. If your app uses bearer tokens, form login, custom CSRF config, or different handlers, adjust expected statuses/headers to match the real contract.

**Limitation:** the tests only prove the WebFlux test context receives these headers. They do not simulate full TLS and HTTP reverse proxies. To verify HSTS, use a request properly recognized as HTTPS or test live public HTTPS.

### 7.4. Response Commit and Streaming

In Reactive, `ServerHttpResponse.beforeCommit(...)` lets you register tasks to run before commit; Spring Security manages `ServerHttpHeadersWriter`s on this lifecycle. A custom writer modifying headers inside `doFinally(...)` or calling `subscribe()` manually can run too late.

Especially with SSE, the body can keep streaming for minutes or hours. **Headers must be emitted before the first event**, as you cannot wait for the reactive stream to finish before setting CSP or HSTS. Test streaming at integration/on-wire layers if your app exposes such endpoints.

## 8. Controller-Returned 500 Differs from Unhandled Exceptions

This is an important distinction when reading test results.

### 8.1. 500 from a Controller

```java
@GetMapping("/demo/error")
ResponseEntity<String> controlledError() {
    return ResponseEntity.status(500).body("synthetic error");
}
```

This response follows normal controller processing and lets the security chain add configured headers.

### 8.2. Exception Before Response Commit

```java
@GetMapping("/demo/throws")
String throwsException() {
    throw new IllegalStateException("synthetic failure");
}
```

This example is **for test environments only**. Final behavior depends on `@ControllerAdvice`, `HandlerExceptionResolver`, Spring Boot `/error` mapping, Servlet error dispatch, or WebFlux error handling. Never assume automatically that it carries the same headers as a controller-returned `500`.

To test real error pages, configure an exception handler and test along the application's actual error path. On Servlet, `MockMvc` may throw the exception directly in certain test setups rather than returning a wrapped `500`; **that is a characteristic to distinguish**, not a reason to weaken assertions by ignoring exceptions.

### 8.3. Exception After Response Commit

A streaming handler already sent status `200` and the first chunk, then an error occurs. At that point, the server **cannot change the already-sent status to `500`**. Depending on protocol/container, the connection may close or the stream may terminate abnormally.

Therefore, "post-commit error" tests must observe the **already-sent** status/headers, connection state, and logging—rather than expecting a new JSON error body with status `500`.

### 8.4. Early Rejection by Container/Firewall/Proxy

Cases that do not necessarily pass through Spring Security header writers:

- Malformed HTTP request line or headers rejected by the HTTP server.
- Requests rejected by the HTTP firewall before normal filter chain processing.
- Container request header/body size limits.
- `502/503` generated by an ingress or CDN when upstream is unavailable.
- Failed TLS handshakes, where no valid HTTP response exists yet.

A valid `GET /demo/ok` having CSP while a malformed request returning `400` lacks CSP **does not prove Spring Security writers are broken**. Identify the response-producing layer, its error policy, and feasible controls.

## 9. Redirects: Check Both the 3xx Response and the Target URL

### 9.1. Do Not Check Only the Final Response

```mermaid
sequenceDiagram
    participant B as Browser / curl
    participant G as Gateway
    participant S as Spring Security
    B->>G: GET /account (HTTPS)
    G->>S: Request /account
    S-->>G: 302 Location /login + headers
    G-->>B: 302 (may add HSTS)
    B->>G: GET /login (new request)
    G->>S: Request /login
    S-->>G: 200 HTML + CSP/headers
    G-->>B: 200
```

If `curl` automatically follows redirects with `-L`, the output can contain **multiple status and header blocks**. Separate each block when evaluating policies.

### 9.2. Redirect Types to Test

| Type | What to check |
| --- | --- |
| `301/308` HTTP→HTTPS | Host, scheme, canonical URL, HSTS on HTTPS response. |
| `302` login | Target URL, headers on both 302 response and login page, cookies/sessions. |
| `303` after POST | Accurate `Location`; browser uses GET for redirect per 303 semantics. |
| `307/308` | Client preserves method on redirect; avoid redirecting sensitive requests to untrusted hosts. |
| Redirect to external-domain IdP | Internal response policies **do not guarantee** headers from the IdP; test the real flow. |
| Redirect loop | Check reverse proxy scheme, forwarded headers, and authentication config. |

`Content-Security-Policy` is not the sole defense against open redirects; the server must construct `Location` from allowed targets. Similarly, HSTS is only an additional layer on top of proper HTTPS/TLS.

## 10. 401, 403, and CORS Preflight: Do Not Misdiagnose Mechanisms

### 10.1. 401 vs. 403

- **401 Unauthorized**: request has not met authentication requirements; with HTTP Basic/Bearer, usually includes an appropriate `WWW-Authenticate` header.
- **403 Forbidden**: server understands the request yet refuses it, e.g., due to missing permissions or invalid CSRF token.

A `403` carrying full CSP, HSTS, and `nosniff` can still be the **exact right result** from `CsrfFilter`/`CsrfWebFilter`. Never use a missing CSRF token to evaluate authorization, and never disable CSRF just to make a POST test return 200.

### 10.2. CORS Preflight Is a Separate Request

A browser may send:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://portal.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

The preflight response must be handled by a CORS policy matching the origin/method/request headers/credentials. If `OPTIONS` gets a `401` from the authentication layer before CORS runs, the browser may report a CORS error even though the response carries `X-Content-Type-Options`.

Separate tests for:

1. `OPTIONS` preflight for an allowed origin.
2. `OPTIONS` preflight for a disallowed origin.
3. Actual `POST` with appropriate CSRF/session/authorization.
4. `401`/`403` error responses with or without `Access-Control-Allow-*` per expected policy.

Never write a static writer `Access-Control-Allow-Origin: *` for credentialed apps; wildcards with credentialed CORS are rejected by browsers.

## 11. HTTP 204, 304, and Caching: Edge Cases Worth Testing

### 11.1. 204 No Content

`204` has no response body. Still, the server can emit meaningful response headers. A test asserting `Content-Type: application/json` across all `2xx` responses can fail on `204`. When choosing assertions, consider which headers truly apply to the status and resource.

### 11.2. 304 Not Modified

`304` results from a conditional request, typically involving `ETag` or `Last-Modified` and caching. It has no body like `200`; the HTTP server or CDN may handle it specially. Never assume `304` must carry **the exact byte-for-byte header set of `200`**.

Test `ETag`, `Cache-Control`, and required metadata headers per your chosen caching policy; verify browsers/CDNs update cached representations properly. For public assets, long-term caching can fit. For personal HTML, avoid unsafe shared caching even though `304` carries less metadata.

### 11.3. HEAD

`HEAD` usually returns only status and headers without a body, yet in real apps controllers/routers/proxies may handle it differently from `GET`. Do not use `curl -I` alone to assert headers on `GET`; test both when method-specific logic exists.

## 12. HSTS and HTTPS: Test Where the Browser Actually Receives It

A common topology:

```text
Browser --HTTPS--> Reverse proxy / CDN --Internal HTTP--> Spring backend
```

If the backend sees plain HTTP, the HSTS writer may omit HSTS while the HTTPS proxy emits `Strict-Transport-Security` on public responses. Conversely, if the backend receives a forwarded scheme from a trusted proxy and emits HSTS, ensure **there are no two conflicting HSTS policies** on public responses.

| Check point | HSTS outcome to understand |
| --- | --- |
| MockMvc `secure(true)` | Tests Spring Security logic with a simulated secure request. |
| MockMvc `secure(false)` | Usually no default HSTS. |
| WebTestClient mock HTTP | Does not simulate public TLS; HSTS may be absent. |
| Internal HTTP backend | Not guaranteed to emit HSTS. |
| Public HTTPS with valid certificate | Most important place to verify HSTS received by browsers. |
| Public HTTP redirecting to HTTPS | HSTS on HTTP is ignored by browsers; inspect the subsequent HTTPS response. |

When checking HSTS, do not check only the header name; verify `max-age`, `includeSubDomains`/`preload` if present, and **HTTPS readiness of all involved hosts/subdomains**. Avoid enabling preload just to raise a scanner score.

## 13. Practicing with an HTTP Client: Reading Each Response

### 13.1. Reading Status and Headers of a Request

```bash
# Replace the example host with your environment.
curl -sS -D - -o /dev/null https://app.example.test/demo/ok
curl -sS -D - -o /dev/null https://app.example.test/demo/redirect
curl -sS -D - -o /dev/null https://app.example.test/demo/error
```

On Windows PowerShell, invoke `curl.exe` and use `-o NUL` instead of `/dev/null`. If a route requires login, use an **authorized test account**; never put real cookies/tokens into shared commands.

### 13.2. Redirects: Do Not Hide the 302 Response

Without `-L`, `curl` observes the `302` and `Location` directly. With `-L`, `curl` follows redirects and prints multiple response header blocks:

```bash
# Inspect the 302 response alone:
curl -sS -D - -o /dev/null https://app.example.test/demo/redirect

# View all header blocks along the redirect chain:
curl -sS -L -D - -o /dev/null https://app.example.test/demo/redirect
```

When analyzing `-L` output, split blocks by status line; do not mix `302` headers with the target `200`. Never auto-follow redirects to untrusted hosts with sensitive credentials in ad-hoc tests.

### 13.3. Tracing Hop by Hop

```bash
# Public response via HTTPS edge:
curl -sS -D - -o /dev/null https://app.example.test/demo/ok

# Use only when permitted and backend listens directly:
curl -sS -D - -o /dev/null http://127.0.0.1:8080/demo/ok
```

Compare using the same route/backend mapping, method, status, and timestamp. HSTS can differ by scheme; a CDN may return a cache hit, `404`, or `503` without reaching the backend.

### 13.4. CORS Preflight

In a test environment without sensitive data, a preflight can be simulated with:

```bash
curl -sS -D - -o /dev/null -X OPTIONS \
  -H 'Origin: https://portal.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type' \
  https://app.example.test/api/orders
```

This sample uses POSIX shell syntax; on PowerShell, adjust line continuations, quoting, and the null device path. The response is only valid if `https://portal.example.test` is permitted by policy; never "fix" results by reflecting arbitrary origins.

### 13.5. Browser DevTools: Network vs. Console

- **Network → Response Headers:** headers received by the browser, statuses, redirect chains, cache hits/misses, and cookie metadata.
- **Console:** CSP, iframe, MIME sniffing, or CORS errors enforced/blocked by the browser.
- **Application → Cookies:** whether session/CSRF cookies are actually stored with the expected attributes.

For CSP, merely seeing `Content-Security-Policy` in Network is not enough: test both allowed and disallowed script/iframe origins. For CORS errors, check both the `OPTIONS` preflight and the actual request. For redirects, inspect every network entry.

## 14. Avoiding Duplicate Headers and Conflicting Policies Across Statuses

A proxy or controller can add a header sharing the same name as Spring Security's. Tests should check **final values and policy count** where security-relevant.

| Scenario | What to avoid | How to verify |
| --- | --- | --- |
| CSP from backend and CDN | Two conflicting enforcing policies; a looser policy does not cancel a stricter one. | Read **all** CSPs and test in a browser. |
| XFO `DENY` from gateway, `SAMEORIGIN` from Spring | Iframes blocked or inconsistent behavior. | Trace XFO emitters and align `frame-ancestors`. |
| HSTS from proxy and backend | Two differing `max-age`/subdomain values. | Public HTTPS carries only the approved policy; do not rely on "last line wins." |
| CORS emitted by two layers | Multiple `Access-Control-Allow-Origin` headers or wildcard with credentials. | Test preflight and responses with a concrete Origin. |
| Controller `public` cache, proxy `no-store` | Conflicting caching intents. | Evaluate per data classification and actual cache layers. |
| Multiple `Set-Cookie` fields | Proxy merging/dropping valid cookies. | Inspect **each** Set-Cookie field; multiple cookies may be right. |
| Overwritten `Vary` | Losing `Origin` or `Accept-Encoding` in cache key. | Verify dimensions along which responses vary by request. |

In MockMvc, use `MockHttpServletResponse.getHeaders(name)` to inspect multiple values with the same name. In WebTestClient, `getResponseHeaders().get(name)` returns the list of received values. However, HTTP can represent multi-value fields in multiple ways; to verify a live proxy, inspect raw responses and header-specific semantics.

## 15. Organizing Tests by Risk and Ownership

### 15.1. Pre-Deployment Preparation Table

| Decision | Example |
| --- | --- |
| URL/response group | HTML `/app/**`, API `/api/**`, assets `/static/**` |
| Stack | Servlet or Reactive/WebFlux |
| Security chain | HTML, API, or public chain |
| CSP owner | Spring Security/backend |
| HSTS owner | HTTPS gateway or scheme-aware backend |
| CORS owner | Backend CORS processor for `/api/**` |
| Error pages | App `500`, container `400`, gateway `502/503` |
| Caching | Private HTML `no-store`, fingerprinted public assets |
| Evidence | CI tests + public responses + browser behavior |

### 15.2. Testing on Every Change

Example when changing CSP in Spring Security:

1. Test `200` on target HTML.
2. Test `302` when unauthenticated.
3. Test `401`/`403` per actual entry point/CSRF setup.
4. Test both intentional `500` and separate exception-handler paths.
5. Test that ingress/CDN does not add a conflicting CSP policy.
6. Test in a browser to verify pages work and out-of-allowlist origins are blocked.
7. Verify `X-Content-Type-Options`, HSTS, caching, and other headers were not dropped accidentally.

Example when changing gateway HSTS:

1. Test public HTTPS success and redirect responses.
2. Test gateway-generated error responses (including `502/503` in a simulated environment).
3. Test that no conflicting HSTS arrives from upstream.
4. Verify subdomain HTTPS readiness, certificates, and rollout plan.
5. Never use missing HSTS on localhost HTTP as the sole reason to force-override policies.

### 15.3. What Not to Do

- Do not disable `http.headers(...)` or `serverHttpSecurity.headers(...)` globally just to "fix" one redirect or iframe.
- Do not intentionally cause production outages, flood malicious traffic, or break TLS to test headers.
- Do not treat a controller-returned `500` as representative of all exception handlers, containers, and proxies.
- Do not substitute `HEAD` for every `GET` when server paths differ.
- Do not use `curl -k` as proof that browsers accept HSTS.
- Do not write real session tokens/cookies into logs, screenshots, or test articles.
- Do not assume every header can/should appear on `204` or `304` identically to `200`.

## 16. Practice Scenarios

**Exercise A — Login redirect:** `GET /account` returns `302 Location: /login`, then `/login` returns `200`. A QA tests only the final response and claims CSP is fine. Point out what is missing: testing the **`302` itself**, HTTPS HSTS, and the login host/chain.

**Exercise B — Basic 401:** An unauthenticated API returns `401` with `WWW-Authenticate` and `nosniff`. Does `401` prove CSRF protection works? No; authentication and CSRF are distinct mechanisms requiring appropriate tests.

**Exercise C — CSRF 403:** A POST missing a CSRF token gets `403` yet still carries CSP. Explain why this can be proper behavior from both `CsrfFilter` and `HeaderWriterFilter` rather than a conflict.

**Exercise D — Intentional 500 vs. real exception:** A controller uses `ResponseEntity.status(500)`; header tests pass. Later an unhandled exception produces an error page lacking CSP. Inspect exception handlers, error dispatches, and the response-emitting layer rather than inferring from the first test.

**Exercise E — 503 at the gateway:** The Spring Security backend has CSP, yet upstream downtime causes the gateway to emit `503` without HSTS. Identify where the policy must be configured if public HTTPS error pages must also carry HSTS.

**Exercise F — HSTS behind a reverse proxy:** HTTP WebTestClient lacks HSTS, while the public HTTPS URL has it. Is concluding "the HSTS writer is broken" reasonable? No; check which scheme the backend detects and who owns HSTS.

**Exercise G — CSP on redirect and HTML:** `302` carries CSP A, while `200` HTML carries CSP B. Does CSP A carry over to apply to response B's document? No. Each HTTP response has its own header set; browsers apply policies to their corresponding resource/document per HTTP semantics.

**Exercise H — 304 cache:** A public asset has an `ETag` and returns `304` on conditional GET. Why can you not demand the exact same headers/body as `200`? Because `304` has no body and participates in cache revalidation with its own semantics.

**Exercise I — CORS preflight:** `OPTIONS` returns `401` with `X-Frame-Options: DENY`, and the frontend reports a CORS error. Why cannot security headers fix this? Because the CORS processor/preflight and authentication ordering must be checked separately.

**Exercise J — Duplicate headers across proxy:** Backend sets `X-Frame-Options: SAMEORIGIN`, gateway sets `DENY`. MockMvc passes, yet the browser fails to embed the iframe. Next step: inspect raw public responses and gateway config, and check CSP `frame-ancestors`.

## 17. Summary Checklist

1. **Test by status and response-emitting layer**, not stopping at `200 OK`.
2. **Inspect redirect responses separately** from target URLs, verifying `Location` and their headers.
3. **Distinguish `401`, CSRF `403`, and authorization `403`**; never edit headers to mask another filter's failure.
4. **Separate controller `500`s, unhandled exceptions, and proxy `502/503`s**.
5. **Test HSTS over valid HTTPS**, never concluding solely from mocked HTTP requests.
6. **Keep CSP, XFO, CORS, and caching consistent**, avoiding conflicting headers between backend and edge.
7. **Use MockMvc for Servlet and WebTestClient for Reactive**, plus live public HTTP/browser tests whenever proxies or CDNs exist.
8. **Preserve other defaults** when customizing one header: `nosniff`, frame protection, caching, and conditional HSTS.
9. **For `204`, `304`, `HEAD`, and streaming**, base assertions on actual HTTP semantics.
10. **Document ownership and run regression tests in CI** to catch missing or altered headers after upgrading Spring Security, containers, or ingress.

### References

- [Spring Security Reference — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security Reference — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Reference — CSRF Protection (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — CSRF Protection (Reactive)](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Framework Reference — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [Spring Framework Reference — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
- [MDN — HTTP Response Status Codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status)
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy)
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security)
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control)
