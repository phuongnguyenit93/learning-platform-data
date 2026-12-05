# Origin Requests and Allowed Origin Policy

> **Chapter:** CORS and Security Headers  
> **Module:** SPRING_SECURITY_TESTING — verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. Why Must We Test Origin?

Suppose the frontend runs at `https://portal.example.vn` and the API runs at `https://api.example.vn`. These two addresses have different **origins** even though they belong to the same organization. The browser only allows JavaScript on the frontend to read the response from the API when the API's **Cross-Origin Resource Sharing (CORS)** policy permits it.

An API may validate JWTs correctly and check roles properly, yet still be unusable from the frontend because `Access-Control-Allow-Origin` is missing. Conversely, an API returning valid CORS headers does not mean the caller is authenticated or authorized to access the data. Therefore, Spring Security tests must examine **both the HTTP result and the CORS headers**, while keeping them separate from authentication, authorization, and CSRF.

After this lesson, you will be able to:

- Identify the origin of a request and distinguish a regular CORS request from an `OPTIONS` preflight.
- Design an allowed origins list by path, method, and header, including the case where cookies are sent.
- Use **MockMvc** and **WebTestClient** to verify allowed origins, denied origins, denied methods/headers, and requests without an `Origin`.
- Interpret test results accurately when browsers, reverse proxies, and Spring Security participate in the same processing flow.

## 2. What Is an Origin?

An origin is defined by the tuple **scheme + host + port**. Path, query string, and fragment are not part of the origin.

| Page URL | Compared to `https://portal.example.vn` | Explanation |
| --- | --- | --- |
| `https://portal.example.vn/profile` | Same origin | A different path does not change the origin |
| `https://portal.example.vn:443` | Same origin | 443 is the default port for HTTPS |
| `http://portal.example.vn` | Different origin | Different scheme |
| `https://api.example.vn` | Different origin | Different host |
| `https://portal.example.vn:8443` | Different origin | Different port |

The browser typically sends the `Origin: https://portal.example.vn` header automatically when calling a cross-origin resource. This is the **origin of the page making the request**, not the API server address, nor `Host` or `Referer`.

Key points to remember:

- A URL with a path such as `https://portal.example.vn/dashboard` is **not** an origin value to declare in an allowlist.
- `Origin` may be absent in direct calls, internal jobs, or certain browser conditions. A missing `Origin` is not automatically a CORS attack.
- The value `Origin: null` can appear from an *opaque origin* (for example, certain sandboxed contexts). Do not arbitrarily add `null` to the allowlist.
- Clients like `curl` can set `Origin` themselves. **CORS is not a caller authentication mechanism**: the server must still verify the session, JWT, and permissions for the resource.

## 3. Two CORS Flows to Distinguish

### 3.1. Actual request

A `GET` call that qualifies as a *simple request* can be sent directly by the browser, accompanied by `Origin`:

~~~http
GET /api/profile HTTP/1.1
Host: api.example.vn
Origin: https://portal.example.vn
~~~

If allowed, the response may contain:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://portal.example.vn
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
~~~

The browser relies on these headers to decide whether to expose the response content to JavaScript. `MockMvc` and `WebTestClient` **do not enforce browser policies**; therefore, you must verify the headers explicitly.

### 3.2. Preflight `OPTIONS`

For a request with characteristics that require pre-checking (such as `Authorization` or `Content-Type: application/json`, or the `DELETE` method), the browser usually sends a preflight request:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api.example.vn
Origin: https://portal.example.vn
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

A typical approval response:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://portal.example.vn
Access-Control-Allow-Methods: GET,POST
Access-Control-Allow-Headers: authorization
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 1800
~~~

The `Access-Control-Request-Method` header specifies **the method of the actual request**; `Access-Control-Request-Headers` specifies **the names of the headers** the actual request intends to send, without containing the bearer token value. A preflight request normally does not carry the authentication credentials of the actual request, so it must be handled before login filters that require credentials.

**An arbitrary `OPTIONS` request is not necessarily a preflight.** To simulate a preflight, it must include `Origin` and an appropriate `Access-Control-Request-Method`.

~~~mermaid
flowchart TD
    A["Web page calls cross-origin API"] --> B{"Preflight needed?"}
    B -- "Yes" --> C["OPTIONS + Origin + Request-Method/Headers"]
    C --> D{"CORS policy allows?"}
    D -- "No" --> E["Spring denies, typically HTTP 403"]
    D -- "Yes" --> F["Return Access-Control-Allow-*"]
    F --> G["Browser sends actual request"]
    B -- "No" --> G
    G --> H["Authentication, authorization, CSRF, and API handling"]
    H --> I["Response + CORS headers"]
    I --> J{"Browser allows JavaScript to read?"}
~~~

### 3.3. Meaning of the headers

| Header | Direction | Meaning in testing |
| --- | --- | --- |
| `Origin` | Request | Origin of the page sending the request |
| `Access-Control-Request-Method` | Preflight request | Method the client intends to call |
| `Access-Control-Request-Headers` | Preflight request | Header names the client intends to send |
| `Access-Control-Allow-Origin` | Response | Allowed origin; must match the expected origin |
| `Access-Control-Allow-Methods` | Preflight response | Allowed methods |
| `Access-Control-Allow-Headers` | Preflight response | Allowed request headers |
| `Access-Control-Allow-Credentials` | Response | Allows the browser to expose the response to JavaScript code when using the appropriate credentials mode |
| `Access-Control-Max-Age` | Preflight response | Duration the browser can cache the preflight result |
| `Vary: Origin` | Response | Helps caches distinguish responses by origin |

`Access-Control-Allow-Credentials: true` is commonly needed when the frontend uses `fetch(..., { credentials: "include" })` with cross-origin cookies. It **does not replace** `SameSite`/`Secure` cookie policies, authentication, or CSRF.

## 4. Designing the Allowed Origin Policy

Example in this lesson:

- Valid frontend: `https://portal.example.vn`.
- Protected API: `/api/**`.
- Allowed methods: `GET` and `POST`.
- Allowed request headers: `Authorization` and `Content-Type`.
- Allow credentials at the CORS level: `true`, because the example may use cookies.
- Disallow `https://other.example.vn`, `http://portal.example.vn`, and `DELETE`.

**The more specific the policy, the more meaningful the test.** When `allowCredentials(true)` is enabled, do not use `allowedOrigins("*")`: a wildcard cannot be combined with a credentialed response under CORS rules. Spring supports `allowedOriginPatterns` when pattern matching is genuinely needed and can echo a specific origin, but overly broad patterns can easily allow unintended origins. With a known set of frontends, prefer listing explicit origins.

Allowing an origin only applies to cross-origin resource reading behavior in the browser. It **does not protect the API against custom-written clients** and does not replace authorization checks on each endpoint.

## 5. Servlet Configuration: Spring MVC + Spring Security

The example below uses the `GET /api/profile` API. In a real application, replace it with an existing endpoint while keeping the configuration concept intact.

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
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        return http
            // Handle CORS before authentication steps.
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
        cors.setAllowCredentials(true);
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

You can use a minimal controller to verify the actual request:

~~~java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {
    @GetMapping("/api/profile")
    Map<String, String> profile(Authentication authentication) {
        return Map.of("user", authentication.getName());
    }
}
~~~

Notes:

1. `http.cors(...)` places CORS handling in the appropriate filter chain position so preflight requests are not blocked early by authentication. Allowing all `OPTIONS` requests with `permitAll` **does not automatically generate** the proper CORS headers.
2. The `CorsConfigurationSource` configuration must match the paths being tested. APIs outside `/api/**` do not automatically use this policy.
3. The example keeps CSRF at Spring Security's default setting. Preflight is handled separately; when testing an actual `POST` request with a session/cookie, you must supply a valid CSRF token if the endpoint requires it.
4. In an application that already configures CORS in Spring MVC, avoid registering two overlapping policies that are hard to predict. Identify which configuration source Spring Security actually uses.

## 6. Testing Servlet with MockMvc

Add the **`spring-security-test`** dependency at `test` scope alongside the Spring Boot Test libraries. `@SpringBootTest` and `@AutoConfigureMockMvc` below load the application's real filter chain; the examples assume the configuration and controller from section 5 are already in place.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.containsStringIgnoringCase;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletCorsTests {

    private static final String ALLOWED = "https://portal.example.vn";
    private static final String DENIED = "https://other.example.vn";

    @Autowired
    MockMvc mvc;

    @Test
    void preflightTuOriginDuocPhep() throws Exception {
        mvc.perform(options("/api/profile")
                .header(HttpHeaders.ORIGIN, ALLOWED)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS, "authorization"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_METHODS, containsString("GET")))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_HEADERS,
                containsStringIgnoringCase("authorization")))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true"));
    }

    @Test
    void preflightTuOriginKhongDuocPhep() throws Exception {
        mvc.perform(options("/api/profile")
                .header(HttpHeaders.ORIGIN, DENIED)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void preflightPhuongThucKhongDuocPhep() throws Exception {
        mvc.perform(options("/api/profile")
                .header(HttpHeaders.ORIGIN, ALLOWED)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "DELETE"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "learner")
    void yeuCauThatDuocPhepVaDaDangNhap() throws Exception {
        mvc.perform(get("/api/profile")
                .header(HttpHeaders.ORIGIN, ALLOWED))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED));
    }

    @Test
    void originHopLeKhongDongNghiaDaDangNhap() throws Exception {
        mvc.perform(get("/api/profile")
                .header(HttpHeaders.ORIGIN, ALLOWED))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED));
    }

    @Test
    @WithMockUser
    void khongCoOriginThiKhongCanHeaderCors() throws Exception {
        mvc.perform(get("/api/profile"))
            .andExpect(status().isOk())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }
}
~~~

**Why are both `preflightTuOriginDuocPhep` and `yeuCauThatDuocPhepVaDaDangNhap` tests needed?** The preflight test checks whether the browser **is allowed to send** the subsequent request; the actual GET test checks the headers of the **API response** once the security filters and controller have run. Testing only one of the two makes it easy to miss defects.

Expecting `403` for a rejected preflight is the typical behavior of Spring's default CORS processor. If the application has a gateway, exception handler, or custom CORS filter, the status may differ; you must still assert that **no `Access-Control-Allow-Origin` is emitted for a forbidden origin**. For the `401` test, the example uses HTTP Basic; a different authentication mechanism may change the response code.

## 7. Testing Reactive with WebTestClient

WebFlux applications use `CorsWebFilter` and `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource`. This is an **alternative to Servlet** when the application runs reactively, not a configuration to enable alongside Servlet in the same application.

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsWebFilter;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveCorsConfig {

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE)
    CorsWebFilter corsWebFilter() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://portal.example.vn"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return new CorsWebFilter(source);
    }
}
~~~

Run `CorsWebFilter` before the security filters so preflight requests are handled without requiring a token. The WebFlux security chain must still enforce access control on actual requests, for example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/**").authenticated()
                .anyExchange().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

With Spring Boot Test for a WebFlux application:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCorsTests {

    @Autowired
    WebTestClient client;

    @Test
    void preflightOriginHopLe() {
        client.options().uri("/api/profile")
            .header(HttpHeaders.ORIGIN, "https://portal.example.vn")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS, "authorization")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://portal.example.vn")
            .expectHeader().exists(
                HttpHeaders.ACCESS_CONTROL_ALLOW_HEADERS);
    }

    @Test
    void preflightOriginBiCam() {
        client.options().uri("/api/profile")
            .header(HttpHeaders.ORIGIN, "https://other.example.vn")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
            .exchange()
            .expectStatus().isForbidden()
            .expectHeader().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN);
    }

    @Test
    void preflightHeaderBiCam() {
        client.options().uri("/api/profile")
            .header(HttpHeaders.ORIGIN, "https://portal.example.vn")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS, "x-admin-override")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

These tests only require the WebFlux application context and the CORS filter to be loaded. If you write tests for **authenticated actual requests**, you can use `SecurityMockServerConfigurers.springSecurity()` to bind `WebTestClient` to the security chain and then `mutateWith(mockJwt())` when testing a JWT resource server. `mockJwt()` creates a mock authentication context and does not test token signature verification. In Servlet applications, `@WithMockUser` or `get(...).with(jwt())` likewise only handles the identity/authority part in tests and does not alter CORS decisions.

## 8. Minimum Test Case Matrix

| Case | Key input | Outcome to verify |
| --- | --- | --- |
| Valid preflight | Valid `Origin`, `Request-Method: GET` | Succeeds; `Allow-Origin` matches; method allowed |
| Unknown origin | Origin outside allowlist | Preflight rejected; no `Allow-Origin` granted |
| Wrong scheme | `http://portal.example.vn` instead of HTTPS | Rejected per allowlist |
| Wrong port | `https://portal.example.vn:8443` | Rejected per allowlist |
| Disallowed method | Preflight `Request-Method: DELETE` | Rejected |
| Disallowed header | Preflight `Request-Headers: x-admin-override` | Rejected |
| Valid actual request | GET, valid origin, authorized user | Endpoint returns expected result; response has `Allow-Origin` |
| Unauthenticated | GET, valid origin, no identity | Blocked by security; CORS result still evaluated separately |
| Missing Origin | Authenticated GET without `Origin` | Endpoint works per HTTP security; `Allow-Origin` not required |
| Actual `POST` | Valid origin + cookie/session | Also verify CSRF, authorization, and cookies; passing preflight alone is not enough |

You can add a case for an **actual request from a forbidden origin** to verify that the application does not leak `Access-Control-Allow-Origin` for that source. In many default Spring configurations, an invalid CORS actual request also returns `403`; responses through a gateway or custom CORS handler may differ.

## 9. Diagnosing Failures with Real HTTP

Use `curl` to simulate a preflight request and inspect the server-side cause:

~~~bash
curl -i -X OPTIONS 'https://api.example.vn/api/profile' \
  -H 'Origin: https://portal.example.vn' \
  -H 'Access-Control-Request-Method: GET' \
  -H 'Access-Control-Request-Headers: authorization'
~~~

Retry with `Origin: https://other.example.vn` or `Access-Control-Request-Method: DELETE`. Observe the status, `Access-Control-Allow-Origin`, `Allow-Methods`, and `Allow-Headers`.

**Caution:** `curl` does not block response bodies due to CORS policy the way a browser does. Being able to read the body with `curl` does not mean JavaScript on a cross-origin page can read it too.

When a test fails, check in order:

1. **Actual origin:** Do scheme, host, and port match the allowlist? Is a reverse proxy forwarding scheme/host in a way that changes the expected configuration?
2. **Path:** Does `/api/profile` match the `/api/**` pattern? Is a gateway rewriting the path before it reaches the application?
3. **Preflight:** Does the request include both `Origin` and `Access-Control-Request-Method`? Are the method and headers permitted?
4. **Filter order:** A `401` response on preflight can indicate that Security required authentication before CORS ran; check the registration of `http.cors(...)` or `CorsWebFilter`.
5. **Actual request:** A `200` preflight followed by a `403` `POST` may be caused by CSRF or authorization, not necessarily CORS.
6. **Cache/CDN:** Responses that depend on `Origin` need an appropriate `Vary` policy; misconfigured caching can serve headers intended for a different frontend.
7. **Credentials:** When sending cookies cross-origin, frontend configuration, `Access-Control-Allow-Credentials`, explicit origins, and cookie policies must all align.

CORS is distinct from **security response headers** such as `Content-Security-Policy`, `X-Content-Type-Options`, or `Referrer-Policy`. They address different risks; a CORS test does not confirm that those security headers are configured properly.

## 10. Practice Completion Criteria

You have properly verified the allowed origin policy when your test suite simultaneously proves that:

- Preflight from `https://portal.example.vn` with `GET` and `Authorization` returns the corresponding CORS headers.
- Preflight from an origin outside the allowlist, with method `DELETE`, or with an unapproved header is rejected.
- Actual API requests from a valid origin include valid CORS headers, yet **still remain subject to** authentication, authorization, and CSRF as normal.
- The tests run through the **real filter chain** of Servlet (MockMvc) or Reactive (WebTestClient), rather than invoking the controller directly and inferring the security layer's behavior.

This provides the foundation for extending tests in subsequent lessons: combining `@WithMockUser`, mocked JWT/OAuth2/OIDC with `401`/`403` expectations and other HTTP security headers, while always keeping conclusions about **CORS** separate from conclusions about **access control**.
