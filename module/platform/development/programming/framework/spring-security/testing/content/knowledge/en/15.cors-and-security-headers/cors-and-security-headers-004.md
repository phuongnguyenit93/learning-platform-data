# Access-Control-Allow-Origin and Response Headers to Verify

> **Chapter:** CORS and Security Headers  
> **Module:** SPRING_SECURITY_TESTING — verifying authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. Why Must We Verify Response Headers?

A frontend running at `https://portal.example.vn` needs to call an API at `https://api.example.vn`. These two addresses have different **origins** because they have different hosts. In an HTTP testing tool, you might see `200 OK` and valid JSON; yet the browser can still block JavaScript from reading the response if the API does not emit the appropriate CORS headers.

Conversely, a valid CORS response does not prove the request was **authenticated** or **authorized**. Spring Security tests must evaluate separately:

- **CORS:** Are the origin, method, and requested header names permitted by policy? Does the response carry the headers needed for browser approval?
- **HTTP security:** Does the actual request have a valid identity, appropriate authority/role, and CSRF token (if needed)?
- **Other security headers:** Does the response include headers such as `X-Content-Type-Options`, `Content-Security-Policy`, and `Strict-Transport-Security` per separate requirements?

This lesson focuses on **`Access-Control-Allow-Origin` and related response headers**. You will configure Spring Security, use **MockMvc** or **WebTestClient** to verify which headers are granted, their values, when they are granted, and when they must be denied; then combine `@WithMockUser` or mocked JWT/OAuth2/OIDC contexts to test the actual API.

### Expected outcomes

After this lesson, you will be able to:

1. Accurately match `Access-Control-Allow-Origin` against the request's `Origin`.
2. Distinguish headers to check on **OPTIONS preflight** vs. on **actual requests**.
3. Verify credentials policy, allowed methods/headers lists, preflight caching, response headers exposed to JavaScript, and `Vary`.
4. Write tests that cover both **allowed** and **denied** cases and avoid confusing CORS errors with authentication, authorization, or CSRF errors.

## 2. Identifying Context from the Request

An origin consists of the tuple **scheme + host + port**. Path and query do not belong to the origin.

Frontend and API example:

~~~text
Frontend: https://portal.example.vn/dashboard
Origin:   https://portal.example.vn

API:      https://api.example.vn/api/reports
Origin:   https://api.example.vn
~~~

When the frontend calls the API, the browser typically adds:

~~~http
Origin: https://portal.example.vn
~~~

If the request does not satisfy *CORS-safelisted* criteria (for example, it includes `Authorization` or `Content-Type: application/json`), the browser may send a **preflight** first:

~~~http
OPTIONS /api/reports HTTP/1.1
Host: api.example.vn
Origin: https://portal.example.vn
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

Such a preflight asks: "Is a page at this origin allowed to send **POST** with those two header names?" The value of `Access-Control-Request-Headers` is **header names**, not the bearer token or JSON body.

Meanwhile, the actual request is the real request to the endpoint:

~~~http
GET /api/reports HTTP/1.1
Host: api.example.vn
Origin: https://portal.example.vn
Authorization: Bearer <access-token>
~~~

**An actual request may not be sent after a failed preflight.** For requests that do not require a preflight, the browser may send the actual request first and only afterward decide not to let JavaScript read the response. Therefore, CORS does not replace authentication, authorization, and CSRF.

## 3. Reference Table of CORS Response Headers

This is the core reference table when testing Spring Security:

| Response header | Where it matters | How to verify |
| --- | --- | --- |
| `Access-Control-Allow-Origin` | Preflight and actual response | Equals the permitted origin, or `*` in valid wildcard cases; must not be granted to forbidden origins |
| `Access-Control-Allow-Credentials` | Preflight and actual response | When the client uses credentials in the corresponding mode, requires `true` and an explicit origin |
| `Access-Control-Allow-Methods` | Especially preflight | Must contain the method from the request's `Access-Control-Request-Method` |
| `Access-Control-Allow-Headers` | Especially preflight | Must satisfy the header names in `Access-Control-Request-Headers` |
| `Access-Control-Max-Age` | Preflight | Number of seconds the browser may cache the preflight result; not the JSON API's TTL |
| `Access-Control-Expose-Headers` | Actual response | List of non-safelisted response headers that JavaScript is allowed to read |
| `Vary` | HTTP caching mechanism | Must reflect the request headers that vary the CORS response, typically `Origin`, plus `Access-Control-Request-Method`/`Access-Control-Request-Headers` for preflight |

Several headers have similar names but **opposite directions**:

| Request header | Response header | Purpose |
| --- | --- | --- |
| `Origin` | `Access-Control-Allow-Origin` | Browser states source; server decides which source is allowed |
| `Access-Control-Request-Method` | `Access-Control-Allow-Methods` | Client asks about actual method; server announces allowed methods |
| `Access-Control-Request-Headers` | `Access-Control-Allow-Headers` | Client asks about outgoing header names; server announces allowed headers |
| No mandatory counterpart request header | `Access-Control-Expose-Headers` | Server announces which **response** headers JavaScript may read |

**Testing rule:** a `200` response missing `Access-Control-Allow-Origin` may still be unusable from cross-origin JavaScript. Thus, comparing status codes alone is insufficient.

## 4. Access-Control-Allow-Origin: Which Value Is Correct?

Suppose the API only allows `https://portal.example.vn`.

### 4.1. Valid origin: must match exactly

Request:

~~~http
GET /api/reports HTTP/1.1
Origin: https://portal.example.vn
~~~

Expected response when the endpoint succeeds:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://portal.example.vn
Vary: Origin
Content-Type: application/json
~~~

When configuring an explicit origin allowlist, tests should assert **the exact origin string**, not merely that the header exists. `https://portal.example.vn` differs from `http://portal.example.vn` and `https://portal.example.vn:8443`.

### 4.2. Invalid origin: must not grant permission

For a request from `https://unknown.example.vn`, the server must not return `Access-Control-Allow-Origin: https://unknown.example.vn` if the policy forbids that origin.

In Spring's default CORS configuration, a preflight or actual CORS request with an invalid origin is typically rejected with `403 Forbidden` and **no `Access-Control-Allow-Origin`**. If the API has a custom gateway/filter, the status code may differ; the essential requirement is not emitting a header that approves the forbidden origin.

Do not confuse a **missing `Origin`** with a forbidden origin. A request without `Origin` is typically not treated as a CORS request; it can pass authentication and reach the controller without needing `Access-Control-Allow-Origin`.

### 4.3. Wildcard and credentials

If an API publicly allows content from **any** origin and the request does not use a credentials mode requiring corresponding authorization, the server may return:

~~~http
Access-Control-Allow-Origin: *
~~~

When the frontend uses cookies or `fetch(..., { credentials: "include" })`, the browser **does not accept `Access-Control-Allow-Origin: *`** to share the response. The server must return the specific allowed origin and, if needed, `Access-Control-Allow-Credentials: true`. In Spring, do not combine `allowedOrigins("*")` with `allowCredentials(true)`.

`Access-Control-Allow-Origin` is also not a comma-separated list of multiple origins. The server must select one permitted origin (or a valid wildcard); with multiple origins in the allowlist, the response typically varies by the request's `Origin`.

Invalid example when the client sends credentials:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Valid example in the sample policy:

~~~http
Access-Control-Allow-Origin: https://portal.example.vn
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Even with this CORS header, sending cookies still depends on the cookie's `SameSite`/`Secure` policy and frontend settings. Allowing credentials via CORS **does not mean the user is authenticated**.

## 5. Verifying Preflight and Actual Request Responses Separately

### 5.1. Preflight: must satisfy method and requested headers

Sample API policy:

- Allowed origin: `https://portal.example.vn`.
- Allowed methods: `GET`, `POST`.
- Allowed request headers: `Authorization`, `Content-Type`.
- Credentials via CORS: allowed.
- Preflight cache duration: 1,800 seconds.

A valid preflight:

~~~http
OPTIONS /api/reports HTTP/1.1
Origin: https://portal.example.vn
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

Typical response from Spring's default CORS processor:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://portal.example.vn
Access-Control-Allow-Methods: GET,POST
Access-Control-Allow-Headers: authorization,content-type
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 1800
Vary: Origin
Vary: Access-Control-Request-Method
Vary: Access-Control-Request-Headers
~~~

Verify:

1. `Allow-Origin` equals the exact valid `Origin` sent.
2. `Allow-Methods` includes `POST`, **not just OPTIONS**.
3. `Allow-Headers` satisfies **both** `authorization` and `content-type`.
4. `Allow-Credentials` equals `true` if required by policy.
5. `Max-Age` matches the configured value in integration tests.
6. `Vary` reflects the inputs used to make the preflight decision.

HTTP header names are case-insensitive. When checking the `Access-Control-Allow-Headers` list, match header names case-insensitively and do not depend on a single casing convention.

Preflight may return `200` or `204` depending on the implementation. In the code snippets below using default Spring CORS, expecting `200` applies to the example's specific configuration.

### 5.2. Actual request: focus on Origin, Credentials, and Expose

Valid actual GET:

~~~http
GET /api/reports HTTP/1.1
Origin: https://portal.example.vn
~~~

The response may look like:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://portal.example.vn
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: X-Request-ID,X-Total-Count
X-Request-ID: req-demo-42
X-Total-Count: 1
Content-Type: application/json
~~~

On the actual response, check `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, and `Access-Control-Expose-Headers` if the frontend needs to read headers outside the safelisted set.

**`Access-Control-Allow-Methods`/`Access-Control-Allow-Headers` are not required on the actual response.** Those headers primarily answer the preflight. Similarly, `Access-Control-Max-Age` is the cache lifetime for the **preflight**, not the cache lifetime of GET/POST API resources.

### 5.3. When is Access-Control-Expose-Headers needed?

Browsers allow JavaScript to read a set of safelisted response headers, such as `Content-Type` and `Cache-Control`. If the UI wants to read `X-Request-ID` to display a support code, or `X-Total-Count` for pagination, the API should emit:

~~~http
Access-Control-Expose-Headers: X-Request-ID,X-Total-Count
~~~

JavaScript can then use it:

~~~javascript
const response = await fetch("https://api.example.vn/api/reports", {
  credentials: "include"
});

console.log(response.headers.get("X-Request-ID"));
console.log(response.headers.get("X-Total-Count"));
~~~

The two directives are **different**:

- `Access-Control-Allow-Headers` answers **which request headers the client may send**; used in preflight checks.
- `Access-Control-Expose-Headers` answers **which additional response headers the client may read**; needed on the actual response.

`Access-Control-Expose-Headers` does not make `Set-Cookie` readable by JavaScript; `Set-Cookie` is a *forbidden response-header name*. For credentialed requests, do not rely on the wildcard `*` for exposed headers; list the specific header names to expose.

## 6. Role of Vary and Max-Age in Testing

### 6.1. Vary prevents caches from serving the wrong response

When CORS responds differently by origin, an HTTP cache must know the response depends on the `Origin` header. For preflight, the requested method and headers can also vary the response.

~~~http
Vary: Origin
Vary: Access-Control-Request-Method
Vary: Access-Control-Request-Headers
~~~

A server may emit multiple `Vary` lines or combine them into a single comma-separated line. In tests, read **all values** and match against the list of names rather than forcing the server to format line breaks in one specific way.

Important note: `Vary` belongs to general HTTP caching. If there is a CDN/reverse proxy or a separate CORS header layer, check the system's final HTTP response in addition to in-application test results.

### 6.2. Max-Age differs from Cache-Control

`Access-Control-Max-Age: 1800` tells the browser the preflight result may be retained for a period of time; the browser may cap the effective duration and proactively send another preflight. It does not replace `Cache-Control` for the API content, grants no access permissions, and does not guarantee future actual requests will succeed.

Thus, a test can verify the `Max-Age` value in a preflight response; however, standard HTTP tests cannot prove the exact preflight caching behavior of every individual browser.

## 7. Servlet Spring Security Configuration for Testing

Example Spring MVC + Spring Security setup declaring a single CORS configuration source for `/api/**`. The classes in the Servlet section and the Reactive section are **two separate application variants**—do not declare both simultaneously in the same application.

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        cors.setAllowedOrigins(List.of("https://portal.example.vn"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setExposedHeaders(List.of("X-Request-ID", "X-Total-Count"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

`http.cors(Customizer.withDefaults())` allows Spring Security to handle CORS **before** authentication checks that require credentials. Normal preflights do not carry the actual request's session or bearer token, so they should not be forced to log in just to query policy.

Minimal controller to produce response headers for comparison:

~~~java
import java.util.Map;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/reports")
class ReportsController {

    @GetMapping
    ResponseEntity<Map<String, String>> list(Authentication auth) {
        return ResponseEntity.ok()
            .header("X-Request-ID", "req-demo-42")
            .header("X-Total-Count", "1")
            .body(Map.of("viewer", auth.getName()));
    }

    @PostMapping
    ResponseEntity<Void> create() {
        return ResponseEntity.noContent().build();
    }
}
~~~

CSRF remains enabled by default in this configuration. When testing actual POSTs with session-style security, CSRF must still be satisfied regardless of whether preflight was approved.

## 8. MockMvc: Verifying Allowed Headers, Denials, and Security Error Responses

Use `spring-security-test` at test scope, `@SpringBootTest`, and `@AutoConfigureMockMvc` to test through the Servlet application's security filter chain.

~~~java
import java.util.Locale;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.containsStringIgnoringCase;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletCorsHeaderTests {

    private static final String ALLOWED = "https://portal.example.vn";
    private static final String DENIED = "https://other.example.vn";

    @Autowired MockMvc mvc;

    @Test
    void preflightCoDuCacHeaderDuocPhep() throws Exception {
        mvc.perform(options("/api/reports")
                .header(HttpHeaders.ORIGIN, ALLOWED)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "authorization,content-type"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_METHODS,
                containsString("POST")))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_HEADERS,
                allOf(
                    containsStringIgnoringCase("authorization"),
                    containsStringIgnoringCase("content-type"))))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true"))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_MAX_AGE, "1800"))
            .andExpect(result -> {
                String vary = String.join(",",
                    result.getResponse().getHeaders(HttpHeaders.VARY))
                    .toLowerCase(Locale.ROOT);
                assertThat(vary).contains(
                    "origin",
                    "access-control-request-method",
                    "access-control-request-headers");
            });
    }

    @Test
    @WithMockUser(username = "learner")
    void actualGetCoAllowOriginVaExposeHeaders() throws Exception {
        mvc.perform(get("/api/reports")
                .header(HttpHeaders.ORIGIN, ALLOWED))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true"))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_EXPOSE_HEADERS,
                allOf(
                    containsStringIgnoringCase("x-request-id"),
                    containsStringIgnoringCase("x-total-count"))))
            .andExpect(header().string("X-Request-ID", "req-demo-42"))
            .andExpect(header().string("X-Total-Count", "1"));
    }

    @Test
    void preflightOriginBiCamKhongDuocCapAllowOrigin()
            throws Exception {
        mvc.perform(options("/api/reports")
                .header(HttpHeaders.ORIGIN, DENIED)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void preflightMethodKhongDuocPhep() throws Exception {
        mvc.perform(options("/api/reports")
                .header(HttpHeaders.ORIGIN, ALLOWED)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "DELETE"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void preflightHeaderKhongDuocPhep() throws Exception {
        mvc.perform(options("/api/reports")
                .header(HttpHeaders.ORIGIN, ALLOWED)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "authorization,x-admin-override"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void originHopLeVanCanXacThuc() throws Exception {
        mvc.perform(get("/api/reports")
                .header(HttpHeaders.ORIGIN, ALLOWED))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED));
    }

    @Test
    @WithMockUser
    void khongCoOriginKhongBatBuocAllowOrigin() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isOk())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }
}
~~~

### Why Is Every Assertion Meaningful?

- `preflightCoDuCacHeaderDuocPhep` checks **origin**, **method**, **requested headers**, **credentials**, **max-age**, and the relevant **Vary** components. With only `status().isOk()`, you have not proven the browser will accept it.
- `actualGetCoAllowOriginVaExposeHeaders` confirms the server **actually returns** `X-Request-ID` and **permits JavaScript to read** that header via `Access-Control-Expose-Headers`. A header present in the HTTP response is not necessarily readable from cross-origin JavaScript.
- The rejection tests use Spring's default CORS handler, so they expect `403` and an absent `Allow-Origin`. No mock identity is needed for preflight.
- `originHopLeVanCanXacThuc` proves a `401` response can carry valid CORS headers. This is an **authentication failure on the actual request**, not evidence of CORS rejection.
- `khongCoOriginKhongBatBuocAllowOrigin` confirms requests outside a CORS context do not need to emit `Allow-Origin`.

`@WithMockUser` creates a fake identity in the test's `SecurityContext`; it does not send a real token over the network. In JWT/OAuth2/OIDC applications, you can use `jwt()`, `oauth2Login()`, or `oidcLogin()` on actual requests depending on the authentication mechanism. These helpers test behavior after a mocked security context is established, without verifying JWT signatures or real login flows.

## 9. Reactive: CORS Configuration and Testing with WebTestClient

For **Spring WebFlux** applications, use the reactive CORS configuration source and `SecurityWebFilterChain`. The example below replaces the Servlet configuration in section 7.

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://portal.example.vn"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setExposedHeaders(List.of("X-Request-ID", "X-Total-Count"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http,
                                    CorsConfigurationSource cors) {
        return http
            .cors(spec -> spec.configurationSource(cors))
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/**").authenticated()
                .anyExchange().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

Sample WebFlux controller with the same response headers:

~~~java
import java.security.Principal;
import java.util.Map;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReactiveReportsController {

    @GetMapping("/api/reports")
    Mono<ResponseEntity<Map<String, String>>> reports(
            Principal principal) {
        return Mono.just(ResponseEntity.ok()
            .header("X-Request-ID", "req-demo-42")
            .header("X-Total-Count", "1")
            .body(Map.of("viewer", principal.getName())));
    }
}
~~~

This is a class for a standalone WebFlux application; in a real application, use existing endpoints instead of duplicating controllers with Servlet.

The following tests use `WebTestClient` bound to the application context and integrated with Spring Security Test to simulate users for actual requests:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class ReactiveCorsHeaderTests {

    private static final String ALLOWED = "https://portal.example.vn";

    @Autowired ApplicationContext context;

    WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void preflightCoAllowOriginVaAllowMethods() {
        client().options().uri("/api/reports")
            .header(HttpHeaders.ORIGIN, ALLOWED)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                "authorization")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED)
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true")
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_MAX_AGE, "1800")
            .expectHeader().exists(
                HttpHeaders.ACCESS_CONTROL_ALLOW_METHODS)
            .expectHeader().exists(
                HttpHeaders.ACCESS_CONTROL_ALLOW_HEADERS);
    }

    @Test
    void actualResponseCoExposeHeaders() {
        client().mutateWith(mockUser("learner"))
            .get().uri("/api/reports")
            .header(HttpHeaders.ORIGIN, ALLOWED)
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED)
            .expectHeader().valueMatches(
                HttpHeaders.ACCESS_CONTROL_EXPOSE_HEADERS,
                "(?i).*x-request-id.*x-total-count.*")
            .expectHeader().valueEquals(
                "X-Request-ID", "req-demo-42");
    }

    @Test
    void originBiCamKhongDuocCapAllowOrigin() {
        client().options().uri("/api/reports")
            .header(HttpHeaders.ORIGIN, "https://other.example.vn")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
            .exchange()
            .expectStatus().isForbidden()
            .expectHeader().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN);
    }

    @Test
    void headerLaKhongDuocCapQuyen() {
        client().options().uri("/api/reports")
            .header(HttpHeaders.ORIGIN, ALLOWED)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                "authorization,x-admin-override")
            .exchange()
            .expectStatus().isForbidden()
            .expectHeader().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN);
    }

    @Test
    void chuaDangNhapVanCoCorsHeaderChoOriginHopLe() {
        client().get().uri("/api/reports")
            .header(HttpHeaders.ORIGIN, ALLOWED)
            .exchange()
            .expectStatus().isUnauthorized()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED);
    }
}
~~~

`WebTestClient` only checks HTTP responses; it does not act as a browser's CORS enforcement mechanism. Even when a `200` test passes, you must still assert the response headers as shown above.

## 10. Checking Commonly Misunderstood Cases

| Case | Observation | How to conclude |
| --- | --- | --- |
| `200` without `Allow-Origin` | HTTP server may process the request; cross-origin JavaScript may be blocked from reading | Tests must assert headers |
| `Allow-Origin: *` alongside `Allow-Credentials: true` | Response has headers but is invalid for credentialed CORS | Do not treat as approved |
| `Allow-Origin` differs from the sent origin | Wrong permission decision | Match exact value |
| Preflight `200` but missing `Allow-Headers: authorization` | Browser may refuse to send the actual request needing Authorization | Cross-check requested headers |
| Actual GET has `X-Request-ID` without expose header | DevTools shows the header, cross-origin JavaScript may not be able to read it | Check `Access-Control-Expose-Headers` |
| Preflight returns `Max-Age` while actual GET does not | Normal | `Max-Age` serves preflight |
| `401` response with valid `Allow-Origin` | CORS allows the origin; request is unauthenticated | Check authentication separately |
| `403` response with valid `Allow-Origin` | Could be authorization or CSRF | Do not conclude CORS rejected it just from status |
| Disallowed origin yet response echoes `Allow-Origin` | CORS risk of being overly permissive | Check allowlist, origin patterns, gateway |
| API supports multiple frontends but `Vary: Origin` is wrong | Intermediate cache may serve mismatched headers | Inspect HTTP responses through CDN/proxy |

### 10.1. Difference Between Request Headers and Response Headers

- `Access-Control-Allow-Headers` **does not mean** the application sent those response headers.
- `Access-Control-Expose-Headers` **does not mean** the frontend may send those request headers.
- `Access-Control-Allow-Origin` **does not mean** the frontend is authenticated.
- `Access-Control-Max-Age` **does not mean** business responses are cached.
- `Vary` **does not mean** the CORS result is automatically valid: it is a signal for caches.

### 10.2. Rejected HTTP Responses: Classify the Root Cause Properly

Example for an API with `POST /api/reports`:

~~~text
Valid preflight + actual POST missing CSRF:
  OPTIONS /api/reports -> 200 + CORS headers
  POST /api/reports    -> 403 + may still include valid CORS headers

Preflight with forbidden Origin:
  OPTIONS /api/reports -> typically 403 + no Allow-Origin granted
  Browser does not send actual POST after failed preflight
~~~

When using `@WithMockUser` or `mockJwt()`, apply mock identities only to verify authorization for actual requests. Do not send mock JWTs on preflight; preflight is normally handled before the authentication layer.

## 11. Diagnosing with HTTP and DevTools

Use `curl` to send a preflight request like a browser:

~~~bash
curl -i -X OPTIONS 'http://localhost:8080/api/reports' \
  -H 'Origin: https://portal.example.vn' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
~~~

Inspect the response headers: `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, `Access-Control-Allow-Credentials`, `Access-Control-Max-Age`, and `Vary`.

To observe an actual GET with a valid account in an environment with HTTP Basic, use environment-specific test credentials:

~~~bash
curl -i 'http://localhost:8080/api/reports' \
  -H 'Origin: https://portal.example.vn' \
  -u 'demo-user:demo-password'
~~~

Note that the example above only illustrates syntax; real accounts must be created in the dev environment. Never put production credentials in shell commands, logs, or documentation.

Then use the browser's Network tab to confirm:

1. Did the browser send a preflight; if so, what values did `Access-Control-Request-Method` and `Access-Control-Request-Headers` carry?
2. Does `Access-Control-Allow-Origin` match Origin; with cookies, is `Allow-Credentials` correct?
3. After a valid preflight, does the actual request appear; what is its actual status?
4. Is there a response header JavaScript needs to read that is missing from `Access-Control-Expose-Headers`?
5. Is a CDN/reverse proxy modifying or emitting CORS headers differently from Spring; is `Vary` on the final response appropriate?

**`curl` and HTTP test clients do not enforce CORS policy the way a browser does.** They help verify server responses; DevTools and browser testing add evidence of actual JavaScript behavior.

## 12. Practice Matrix and Completion Criteria

Practice exercise policy: only `https://portal.example.vn` may call `GET`/`POST` on `/api/**` with `Authorization` and `Content-Type`; credentials are allowed; frontend needs to read `X-Request-ID` and `X-Total-Count`; `Max-Age` is 1,800 seconds.

| Case ID | HTTP input | Key assertion |
| --- | --- | --- |
| P-OK | Valid preflight for JSON POST + Authorization | Origin matches; Methods contains POST; Headers contains both names; Credentials true; Max-Age 1800 |
| P-ORIGIN | Preflight from `https://other.example.vn` | No `Allow-Origin` granted for unknown origin; rejected per policy |
| P-METHOD | Preflight `Request-Method: DELETE` | No permission granted for forbidden method |
| P-HEADER | Preflight `Request-Headers: x-admin-override` | No permission granted for forbidden header |
| A-OK | Authenticated actual GET, valid Origin | Exact `Allow-Origin`; response has `X-Request-ID`; `Expose-Headers` contains this header name |
| A-NO-ORIGIN | Authenticated actual GET, missing `Origin` | `Allow-Origin` not required |
| A-UNAUTH | Unauthenticated actual GET, valid Origin | Separate authentication error; valid CORS headers may still be present |
| A-CSRF | Authenticated actual POST missing CSRF in a CSRF-requiring config | Actual request rejected even though corresponding preflight may succeed |
| VARY | Preflight from allowed origin | `Vary` values reflect request headers influencing policy |
| EXPOSE | Actual GET returning custom headers | `Access-Control-Expose-Headers` lets JavaScript read required headers |

Try **intentionally removing** `cors.setExposedHeaders(...)` in configuration and re-running the actual GET test. Tests asserting status and `Allow-Origin` can still pass, while the test asserting `Expose-Headers` must fail. This demonstrates why relying on status alone is insufficient.

Next, try replacing `allowedOrigins` with another origin and running the P-OK/P-ORIGIN tests. A solid test suite detects both *wrongly allowing* and *wrongly denying*.

**Completion criteria:** you prove that `Access-Control-Allow-Origin` matches the permitted origin exactly, preflight headers match requested methods/headers, credentials/expose/max-age/vary are verified in their proper roles, and authentication/authorization/CSRF cases are tested independently. This lays the foundation for expanding HTTP security test suites across both Servlet and Reactive using `SecurityContext`, `@WithMockUser`, and mocked JWT/OAuth2/OIDC.
