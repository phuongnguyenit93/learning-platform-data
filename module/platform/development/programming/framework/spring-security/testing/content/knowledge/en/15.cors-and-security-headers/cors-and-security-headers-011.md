# Verifying Headers Across Success, Error, and Redirect Responses

> **Chapter:** CORS and Security Headers  
> **Module:** SPRING_SECURITY_TESTING — verifying authentication, authorization, and real HTTP protection using spring-security-test on Servlet and Reactive applications.

## 1. Why Must We Check Multiple Response Types?

An API may return `200 OK` with all required security headers, yet omit headers on `401 Unauthorized`, `403 Forbidden`, or `302 Found` responses. Users encounter login errors, authorization denials, or redirects to a login page; those responses also need protection and must follow CORS policy when requests originate from a cross-origin frontend.

Testing a single successful endpoint does not prove every response path is right. A response can be produced by:

- A controller returning success data.
- An authentication entry point returning 401 or redirecting to a login page.
- An access denied handler returning 403.
- A CSRF filter rejecting a request.
- A controller or exception handler producing a 4xx/5xx error response.
- The framework/container handling an error after the request leaves the controller.
- A reverse proxy, API gateway, or CDN returning a response before the request reaches Spring.

Each path can pass through different components. Therefore, tests must verify **actual headers on each response type**, not merely inspect DSL configuration.

In the **SPRING_SECURITY_TESTING** module, you will use MockMvc for Servlet and WebTestClient for Reactive to check CORS headers, security headers, Location, Cache-Control, and business headers by status code. Browser E2E tests add evidence for redirect chains and browser policy enforcement.

After this lesson, you will be able to:

1. Build a response matrix across 2xx, 3xx, 4xx, and 5xx.
2. Verify headers on success, authentication failure, missing authority, CSRF denial, and application error responses.
3. Verify redirect responses include Location and required protective headers.
4. Distinguish permitted CORS responses from responses for disallowed origins.
5. Detect headers lost or overwritten by exception handlers, error dispatches, security chains, or proxies.

## 2. Viewing Responses by Where They Originate

A request enters the application and can terminate at several layers:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Servlet / WebFlux filters"]
    B --> C{"Security decision"}
    C -->|Valid CORS preflight| D["CORS response"]
    C -->|Unauthenticated| E["Authentication entry point"]
    C -->|Insufficient authority / CSRF| F["Access denied handler"]
    C -->|Allowed| G["Controller"]
    G -->|Success| H["2xx response"]
    G -->|Redirect| I["3xx + Location"]
    G -->|Handled error| J["Exception handler"]
    J --> K["4xx / 5xx response"]
    E --> L["Security header writers"]
    F --> L
    H --> L
    I --> L
    K --> L
    D --> M["HTTP response"]
    L --> M
~~~

The diagram is conceptual; exact filter positions and response commitment depend on configuration and version. What matters is that headers may be added at the security layer, controller, or proxy. Tests must traverse the exact layer owning the policy.

### 2.1. 2xx success responses

Example actual GET from an allowed frontend:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.vn
Vary: Origin
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; object-src 'none'
Cache-Control: no-store
Content-Type: application/json
~~~

Verify:

- Does the CORS origin match the request origin?
- Do security headers such as nosniff/CSP match policy?
- Does the cache policy fit the data sensitivity?
- Are business headers needed by the frontend present and exposed if JavaScript must read them over CORS?

### 2.2. 3xx redirect responses

Example endpoint redirecting to a login page:

~~~http
HTTP/1.1 302 Found
Location: /login
Access-Control-Allow-Origin: https://app.example.vn
Vary: Origin
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; object-src 'none'
~~~

A redirect is an actual HTTP response. Server tests should verify status, Location, and protective/CORS headers per policy. Browsers may follow the redirect; in that case, verify both the target response and the CORS rules governing the redirect chain.

Do not assume every redirect shares the same policy. Redirects may originate from an authentication entry point, a controller, a proxy, or HTTP-to-HTTPS middleware. Each place may have different header configuration.

### 2.3. 4xx error responses

Examples:

- `401`: missing valid identity or invalid credentials.
- `403`: authenticated but lacking authority, or request rejected by CSRF protection.
- `404`: resource not found; response may be produced by MVC or an error handler.
- `400`: invalid or unparseable request.

For an allowed origin, an actual request's error response may still need `Access-Control-Allow-Origin` so the frontend can read the error status/body. Successful CORS does not turn a business error into success; it only permits the browser to share the response with JavaScript.

Example:

~~~http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.vn
Vary: Origin
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'
Content-Type: application/problem+json
~~~

If the origin is disallowed, Spring's CORS processor normally rejects it and does not emit ACAO for that origin. Do not expect all CORS headers to appear on tests using a forbidden origin.

### 2.4. 5xx error responses

Application errors may be handled in an MVC/WebFlux exception resolver, controller advice, error controller, or proxy layer. If the response still passes through the security filter chain, security header writers usually get a chance to write headers. If the error is generated outside the chain or by a proxy, Spring's policy does not apply automatically.

Example error response that may be required:

~~~http
HTTP/1.1 500 Internal Server Error
Access-Control-Allow-Origin: https://app.example.vn
Vary: Origin
X-Content-Type-Options: nosniff
Content-Type: application/problem+json
Cache-Control: no-store
~~~

Never return stack traces, database details, tokens, or internal data in error bodies. Header tests should accompany checks that error payloads do not leak information.

## 3. Building a Header Matrix by Status

Not every header must appear on every response. Define the policy by content type and status.

| Header | 2xx | 3xx | 4xx | 5xx | Conditions/notes |
| --- | --- | --- | --- | --- | --- |
| `X-Content-Type-Options` | Usually present | Usually present | Should be present | Should be present | Baseline protective header |
| `Content-Security-Policy` | HTML pages and routes needing policy | Per target/response | May be needed on error pages | May be needed on error pages | JSON APIs may not need HTML-style CSP |
| `X-Frame-Options` | Non-embeddable pages | Per page | HTML error pages if needed | HTML error pages if needed | Coordinate with frame-ancestors |
| `Strict-Transport-Security` | Present on HTTPS | Present on HTTPS | Present on HTTPS | Present on HTTPS | Only when request is considered secure |
| `Cache-Control` | Per data | Per redirect | Per error content | Typically do not cache sensitive errors | Do not apply one value to every asset |
| `Access-Control-Allow-Origin` | For valid CORS origins | For matching CORS responses | For actual requests from valid origins | For actual requests from valid origins | Never emit for forbidden origins |
| `Access-Control-Allow-Credentials` | Under credentialed policy | Under credentialed policy | Under credentialed policy | Under credentialed policy | Requires explicit ACAO, never wildcard |
| `Vary: Origin` | When response depends on Origin | When response depends on Origin | When response depends on Origin | When response depends on Origin | Check cache/proxy if responses vary by origin |
| `Location` | Rarely used | On redirects | Rarely used | Rarely used | Value must point to the right target per contract |

This table is a starting point. Adjust it to your response types, architecture, and approved policy. For instance, HSTS depends on secure requests, while CSP matters primarily for browser documents like HTML.

## 4. Distinguishing Security, CORS, and Business Headers

When an assertion fails, identify which layer the header belongs to:

- **Security headers:** CSP, X-Content-Type-Options, X-Frame-Options, HSTS, Referrer-Policy.
- **CORS headers:** ACAO, ACAC, Allow-Methods, Allow-Headers, Expose-Headers, Max-Age, Vary.
- **HTTP semantics:** Location, Content-Type, Cache-Control, Retry-After.
- **Application headers:** X-Request-ID, correlation ID, rate-limit metadata.

An endpoint may return valid X-Content-Type-Options yet lack ACAO; that is a CORS issue. Or a response may have valid ACAO yet lack CSP; that is a security-header issue. Do not lump assertions into a single opaque check that is hard to diagnose.

### 4.1. Headers on authentication error responses

When an unauthenticated request arrives from a valid origin, the server may return 401. If CORS already processed the origin before authentication, the 401 response still carries the matching ACAO. The frontend can read the 401 and handle session expiration.

If the entry point redirects to login instead of returning 401, the response is 302; verify Location and headers. That is an application API/UI design decision, not something CORS decides on its own.

### 4.2. Headers on access-denied responses

An authenticated user lacking authority may receive 403. CORS headers can still appear if the origin is allowed. Security headers such as nosniff and CSP should also remain on the response.

Do not write tests asserting only status 403. Verify that the response does not leak authority details or stack traces, while baseline headers are still applied.

### 4.3. CSRF 403 differs from authorization 403

Two cases share the same status code for different reasons:

- Authorization 403: the identity lacks permission to access.
- CSRF 403: a state-changing request is missing or sent an invalid token.

Write separate tests for each cause. When verifying headers, both responses must be checked against policy. Never disable CSRF to make CORS or response-header tests pass.

## 5. Sample Configuration in Spring Security Servlet

Example configuring CORS and security headers within the same SecurityFilterChain. The sample policy permits only a specific frontend to call the API:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletSecurityConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.vn"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "Authorization", "X-XSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .headers(headers -> headers
                .contentTypeOptions(Customizer.withDefaults())
                .frameOptions(frame -> frame.deny())
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; frame-ancestors 'none'")))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/private/**").authenticated()
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

This configuration demonstrates:

- CORS integrated into the security chain.
- An explicit origin permitted with credentials.
- Security headers configured in the same chain.
- Private API requiring authentication; admin requiring a role.
- HTTP Basic entry point typically returning 401 when credentials are missing.

In a real application, endpoints and authentication mechanisms may differ. If there are multiple SecurityFilterChains, configure headers/CORS on every chain that requires them.

## 6. MockMvc: Checking 2xx, 3xx, 4xx, and 5xx Responses

### 6.1. Checking success responses

Use MockMvc through the application context so requests traverse the Spring Security filter chain:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletResponseHeaderTests {

    @Autowired
    MockMvc mvc;

    private static final String ORIGIN = "https://app.example.vn";

    @Test
    void successResponseCoCorsVaSecurityHeaders() throws Exception {
        mvc.perform(get("/api/public/report")
                .header(HttpHeaders.ORIGIN, ORIGIN))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("object-src 'none'")));
    }
}
~~~

The endpoint in the example must exist and return 200. Replace it with your project's real endpoint; assertions must reflect the configured policy.

### 6.2. 401 responses still carry CORS and security headers

~~~java
@Test
void unauthenticatedResponseRetainsHeaders() throws Exception {
    mvc.perform(get("/api/private/profile")
            .header(HttpHeaders.ORIGIN, ORIGIN))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN))
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().exists("Content-Security-Policy"));
}
~~~

The 401 expectation assumes HTTP Basic or an entry point returning 401. If the application uses form login, assert the redirect instead of forcing status 401.

### 6.3. 403 responses from authorization

~~~java
@Test
@WithMockUser(username = "reader", authorities = "report:read")
void forbiddenResponseRetainsHeaders() throws Exception {
    mvc.perform(get("/api/admin/reports")
            .header(HttpHeaders.ORIGIN, ORIGIN))
        .andExpect(status().isForbidden())
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN))
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"));
}
~~~

The test assumes the admin endpoint requires a role/authority higher than the mocked user's authority. `@WithMockUser` establishes a SecurityContext for testing; do not use it to claim real cookies or bearer tokens were sent.

### 6.4. 403 responses from CSRF

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Test
@WithMockUser
void postThieuCsrfBiTuChoiNhungVanCoHeader() throws Exception {
    mvc.perform(post("/api/private/update")
            .header(HttpHeaders.ORIGIN, ORIGIN))
        .andExpect(status().isForbidden())
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN))
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"));
}

@Test
@WithMockUser
void postCoCsrfTokenDuocChapNhan() throws Exception {
    mvc.perform(post("/api/private/update")
            .with(csrf())
            .header(HttpHeaders.ORIGIN, ORIGIN))
        .andExpect(status().isOk())
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN));
}
~~~

These two tests require a CSRF-protected POST endpoint accessible to the test user. If the project uses a custom CSRF token repository, use the corresponding token-supply mechanism. Do not confuse this test with an authorization 403.

### 6.5. 302 responses with Location and headers

A controller can intentionally trigger a redirect:

~~~java
import java.net.URI;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class RedirectController {

    @GetMapping("/api/continue")
    ResponseEntity<Void> continueToLogin() {
        return ResponseEntity.status(HttpStatus.FOUND)
            .location(URI.create("/login"))
            .build();
    }
}
~~~

Testing the initial response:

~~~java
@Test
void redirectResponseRetainsCorsAndSecurityHeaders() throws Exception {
    mvc.perform(get("/api/continue")
            .header(HttpHeaders.ORIGIN, ORIGIN))
        .andExpect(status().isFound())
        .andExpect(header().string("Location", "/login"))
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN))
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"));
}
~~~

MockMvc does not follow redirects automatically like a browser. This test only verifies the first 302 response. If you need to confirm the target page also has CSP/security headers, send a separate request to `/login` and assert that response.

### 6.6. 500 responses produced by the application

You can use a test endpoint returning 500 or the application's exception handler. Illustrative endpoint:

~~~java
@GetMapping("/api/failure")
ResponseEntity<String> failure() {
    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
        .body("Request could not be completed");
}
~~~

Assertions:

~~~java
@Test
void serverErrorResponseRetainsHeaders() throws Exception {
    mvc.perform(get("/api/failure")
            .header(HttpHeaders.ORIGIN, ORIGIN))
        .andExpect(status().isInternalServerError())
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN))
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().exists("Content-Security-Policy"));
}
~~~

If the application uses `@ControllerAdvice` or an error controller, verify the response generated by that handler itself. A response emitted by a proxy or container outside the security chain may lack Spring's headers; in that case, verify at the layer that owns the response.

## 7. WebTestClient: Checking Responses in Reactive Applications

With WebFlux, use WebTestClient bound to the application context/security chain. Example basic assertions:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveResponseHeaderTests {

    @Autowired
    WebTestClient client;

    private static final String ORIGIN = "https://app.example.vn";

    @Test
    void successResponseHasHeaders() {
        client.get().uri("/api/public/report")
            .header(HttpHeaders.ORIGIN, ORIGIN)
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN)
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }

    @Test
    void unauthenticatedResponseHasHeaders() {
        client.get().uri("/api/private/profile")
            .header(HttpHeaders.ORIGIN, ORIGIN)
            .exchange()
            .expectStatus().isUnauthorized()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN)
            .expectHeader().exists("Content-Security-Policy");
    }

    @Test
    void forbiddenResponseHasHeaders() {
        client.mutateWith(mockUser("reader"))
            .get().uri("/api/admin/reports")
            .header(HttpHeaders.ORIGIN, ORIGIN)
            .exchange()
            .expectStatus().isForbidden()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN)
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }
}
~~~

The 401 expectation depends on the authentication entry point. If configured to return a redirect, change the status per the application contract and assert Location. Reactive tests require corresponding endpoints and CORS/security header policies in SecurityWebFilterChain.

### 7.1. Checking redirects and server errors in WebFlux

A Reactive controller can return a redirect:

~~~java
@GetMapping("/api/continue")
Mono<ResponseEntity<Void>> continueToLogin() {
    return Mono.just(ResponseEntity.status(HttpStatus.FOUND)
        .location(URI.create("/login"))
        .build());
}
~~~

Test:

~~~java
@Test
void redirectResponseHasLocationAndSecurityHeaders() {
    client.get().uri("/api/continue")
        .header(HttpHeaders.ORIGIN, ORIGIN)
        .exchange()
        .expectStatus().isFound()
        .expectHeader().valueEquals("Location", "/login")
        .expectHeader().valueEquals("X-Content-Type-Options", "nosniff")
        .expectHeader().valueEquals(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN);
}
~~~

500 error response:

~~~java
@GetMapping("/api/failure")
Mono<ResponseEntity<String>> failure() {
    return Mono.just(ResponseEntity
        .status(HttpStatus.INTERNAL_SERVER_ERROR)
        .body("Request could not be completed"));
}
~~~

~~~java
@Test
void serverErrorRetainsHeaders() {
    client.get().uri("/api/failure")
        .header(HttpHeaders.ORIGIN, ORIGIN)
        .exchange()
        .expectStatus().is5xxServerError()
        .expectHeader().valueEquals(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN)
        .expectHeader().valueEquals(
            "X-Content-Type-Options", "nosniff");
}
~~~

This is a 500 response produced inside the handler. If testing an unhandled exception, configure WebFlux error handling and verify the actual response; do not assume every exception maps to the same status/body.

## 8. Redirects: Checking Both Initial Response and Final Target

Redirects may come from:

- An authentication entry point sending the user to a login page.
- A controller navigating to another page after completing an operation.
- An HTTP-to-HTTPS redirect at a proxy or web server.
- URL canonicalization or route migration.

For every redirect, check:

1. Does the status match 301, 302, 303, 307, or 308 per contract?
2. Does the Location header have the right path/host/scheme?
3. Are baseline security headers present on the redirect response?
4. If the request is a CORS request from an allowed origin, does the response carry the matching ACAO?
5. Does the target response carry the right security headers and CORS policy?
6. Does the redirect change origin, and can the browser follow the redirect under the current request mode?

Not all redirects are equivalent. 301/302/303 may change how method/body are handled under client rules; 307/308 preserve the method. For state-changing requests, choose the right status so a POST is not accidentally re-sent in an unintended manner.

MockMvc/WebTestClient verify individual server responses. Browser E2E is needed to confirm Fetch/navigation follows the redirect chain, especially when the redirect target has a different origin or a separate CORS policy.

## 9. CORS on Error and Redirect Responses

CORS must be evaluated on actual responses, not just preflights.

### 9.1. Valid origin, actual response is 401/403

If the origin is allowed, the CORS filter can write ACAO before authentication/authorization rejects the request. That lets the frontend read the error status and handle expired sessions or missing permissions.

Tests should verify status and ACAO together:

~~~java
mvc.perform(get("/api/private/profile")
        .header(HttpHeaders.ORIGIN, ORIGIN))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN));
~~~

### 9.2. Forbidden origin

For an origin outside the allowlist, do not expect the server to emit ACAO for that origin. Invalid preflights are typically rejected by the CORS processor before the controller. For actual requests, server behavior depends on where CORS is enforced; if Spring's CorsFilter is configured and receives the request, it normally rejects invalid origins.

Do not write tests assuming requests from forbidden origins never reach the server in every architecture. Browsers may send simple requests before blocking JavaScript from reading the response; gateways or server filters may also handle requests under their own policies. Check logs/responses at the right layer.

### 9.3. Vary and caching on responses that vary by Origin

If response ACAO changes based on the request Origin, caches must know the response depends on Origin. Check `Vary: Origin` on responses with dynamic CORS policies, including error and redirect responses if they also vary by Origin.

A 401 response may be cached differently from a 200 response; do not use an arbitrary cache policy. Private content usually requires no-store or an explicitly designed policy. Inspect cache headers on end-of-route responses through proxies/CDNs.

## 10. Error Responses Can Bypass the Security Filter Chain

MockMvc/WebTestClient through the application context verify responses within the application's processing path. However, some errors can be produced by components outside the chain:

- Reverse proxy rejecting a request due to size limits or rate limiting.
- Gateway unable to find an upstream.
- TLS handshake failing before the HTTP request reaches Spring.
- Servlet container emitting an error before DispatcherServlet or after the application committed the response.
- CDN returning a custom error page.

In these cases, Spring Security cannot guarantee its header writers run. Identify which component owns the response and configure headers at the proxy/gateway if needed.

For MVC exception handlers, test responses via real requests and confirm the handler is invoked. For container error dispatches, check filter registration and dispatcher types per application configuration. Never assume one exception handler covers every error across every layer.

## 11. Consolidated Test Matrix

| ID | Response type | Condition | Minimum assertions |
| --- | --- | --- | --- |
| RESP-01 | 200 | Valid origin | ACAO, nosniff, CSP/cache per policy |
| RESP-02 | 204 | Bodyless actual request | Security/CORS headers per policy |
| RESP-03 | 301/302 | Controller redirect | Status, Location, ACAO, and security headers |
| RESP-04 | 401 | Unauthenticated | Entry point status/Location, ACAO if valid origin, baseline headers |
| RESP-05 | 403 authorization | Authenticated, lacks authority | ACAO and security headers |
| RESP-06 | 403 CSRF | Missing CSRF token | ACAO and security headers; cause classified separately |
| RESP-07 | 404 | Route not found | Headers on error response per policy |
| RESP-08 | 500 | Error exception/handler | Security/CORS headers and body leaks no internal details |
| RESP-09 | CORS denied | Disallowed origin | No ACAO for forbidden origin |
| RESP-10 | Redirect chain | Same/different-origin target | Headers on every response and browser behavior |
| RESP-11 | HTTPS response | Secure request | HSTS with proper max-age |
| RESP-12 | Gateway error | Proxy generates response | Headers configured at gateway/proxy layer |

Not every endpoint needs identical headers. Document the expected policy per response type and test representative routes for each security chain.

## 12. Diagnosing Assertion Failures

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| 200 has headers, 401 lacks them | Entry point or filter produces response on another path | Check filter order, exception handling, and chain |
| Authorization 403 has headers, CSRF 403 lacks them | CSRF response takes another branch or header writer skipped | Test CSRF filter and response commit separately |
| Redirect lacks ACAO | CORS not applied to path or redirect produced by proxy | Check request Origin, chain, and Location |
| Redirect has headers yet target lacks them | Target has different policy or belongs to another chain | Send a separate request to Location |
| 500 lacks security headers | Error handler/container/proxy creates response outside chain | Identify response-owning layer and configure there |
| Duplicate ACAO or CSP | Both app and proxy write headers | Inspect end-of-route response |
| Header has wrong value on one path | Different chain matchers or header writers | Verify first chain matching the request |
| HSTS missing on HTTPS redirect | Request not treated as secure | Check TLS termination and forwarded scheme |
| Wrong cache header on 401/500 | Policy configured only on success controllers | Move policy to the appropriate response layer and test error paths |

When debugging, record status, Location, response headers, body, and the component that generated the response separately. Never infer root cause from status code alone.

## 13. Practice Exercise and Completion Criteria

An application has frontend `https://app.example.vn`, public/private APIs, admin pages, and redirect endpoints. The team requires:

- Valid origins can read API responses.
- Invalid origins are not granted ACAO.
- Baseline security headers appear on both success and error responses.
- 401/403 responses use a consistent error body format without leaking internal details.
- Redirects carry the right Location and matching response headers.
- Sensitive responses have an appropriate Cache-Control header.
- HSTS appears only when the request is considered HTTPS.

Perform the following:

1. Create a policy table for 2xx, 3xx, 4xx, and 5xx listing which headers apply.
2. Write MockMvc tests for success, 401, authorization 403, CSRF 403, redirect, and 500.
3. Write WebTestClient equivalents if the application uses WebFlux.
4. Include a valid Origin on actual requests and assert ACAO on error responses.
5. Add forbidden-origin tests and verify ACAO is not granted.
6. Check Location and send a separate request to the redirect target to verify headers on both ends.
7. Verify HSTS on secure requests and do not demand HSTS on plain HTTP.
8. If a gateway/proxy generates errors or redirects, verify end-of-route responses.
9. Use browser E2E for redirect chains and actual CORS behavior.

**Completion criteria:** the test suite distinguishes success, error, and redirect responses; verifies headers against policy on every response type; separates 401/403 causes properly; tests redirect targets; and catches responses created outside the Spring Security filter chain.

**Key point to remember:** right headers on 200 do not guarantee right headers on 401, 403, 302, or 500. Verify responses by where they originate, execute tests through the real security filter chain, and complement them with browser/gateway tests for response paths beyond the scope of HTTP test clients.
