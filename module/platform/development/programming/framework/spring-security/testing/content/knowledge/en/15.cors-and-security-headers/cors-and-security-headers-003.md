# Disallowed Origin, Method, or Header

> **Chapter:** CORS and Security Headers  
> **Module:** SPRING_SECURITY_TESTING — verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. The Problem: Proving the Policy Actually Denies

A development team has a frontend at `https://app.example.vn` and an API at `https://api.example.vn`. The API needs to allow the frontend to read documents and create new ones, while preventing JavaScript on unlisted websites from accessing responses. When configuring CORS, testing **allowed origins** is not enough: you must also test the denied cases.

Three input categories must be tested separately:

1. **Disallowed origin:** an `Origin` value not in the API's allowlist.
2. **Disallowed method:** a preflight carrying an `Access-Control-Request-Method` outside the configured list of methods.
3. **Disallowed header:** a preflight carrying `Access-Control-Request-Headers` with one or more header names not approved by the policy.

For example, `https://app.example.vn` is allowed to call `GET` and `POST` with `Authorization`/`Content-Type`; whereas `https://evil.example.vn`, `DELETE`, and `X-Admin-Override` must all be rejected.

In the **SPRING_SECURITY_TESTING** module, a good CORS test must prove that **the configuration rejects properly** while still distinguishing the CORS layer from authentication, authorization, CSRF, and mocked JWT/OAuth2/OIDC. This lesson guides you through writing negative tests using **MockMvc** for Servlet and **WebTestClient** for Reactive.

After completing it, you will be able to:

- Pinpoint which input causes a CORS request to be rejected.
- Assert both status codes and response headers, avoiding conclusions drawn from `401` or `403` alone.
- Separate CORS configuration failures from authentication, missing authority, or CSRF failures.
- Design a test table with one valid baseline case and independent invalid cases.
- Recognize the limits of CORS: it is enforced primarily by **browsers** and does not replace server-side endpoint protection.

## 2. Baseline Hypothetical Policy for Reference

Every example uses one clearly defined policy:

| Component | Rule |
| --- | --- |
| Applicable path | `/api/**` |
| Allowed origin | `https://app.example.vn` |
| Allowed methods | `GET`, `POST` |
| Allowed request headers | `Authorization`, `Content-Type` |
| Allow credentials in CORS | `true` |
| Preflight max age | 600 seconds |
| Sample endpoints | `GET /api/documents` and `POST /api/documents` |

**Test objective:** when input falls outside the policy above, the server must not emit CORS headers that would lead a browser to treat the request as authorized.

Distinguish an **origin** precisely from a full URL. An origin is `scheme://host[:port]`; path/query do not belong to the origin. With an allowlist containing only `https://app.example.vn`:

| Origin in request | Conclusion | Reason |
| --- | --- | --- |
| `https://app.example.vn` | Allowed by Origin | Exact match to declared origin |
| `http://app.example.vn` | Rejected | Different HTTP/HTTPS scheme |
| `https://app.example.vn:8443` | Rejected | Different port |
| `https://other.example.vn` | Rejected | Different host |
| `https://app.example.vn.evil.test` | Rejected | Domain has a deceptive suffix, not the allowed host |
| `null` | Rejected under sample policy | Opaque origin is not permitted |
| Missing `Origin` header | Not a CORS request | Cannot conclude this is a forbidden origin |

A valid origin only passes the **origin check**. The server still has to evaluate the method and headers depending on the request type. `Host`, `Referer`, or the request path do not substitute for `Origin`.

## 3. Distinguishing the Two Places a Policy Can Reject

### 3.1. Preflight: rejection before the actual request

A preflight is an `OPTIONS` request carrying both `Origin` and `Access-Control-Request-Method`; it may also carry `Access-Control-Request-Headers`:

~~~http
OPTIONS /api/documents HTTP/1.1
Host: api.example.vn
Origin: https://app.example.vn
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

This is a **valid** preflight under the lesson's policy. With an appropriate default Spring configuration, the typical response is:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.vn
Access-Control-Allow-Methods: GET,POST
Access-Control-Allow-Headers: authorization,content-type
Access-Control-Allow-Credentials: true
~~~

If you replace only `Access-Control-Request-Method: POST` with `DELETE`, Spring's default CORS processor typically returns:

~~~http
HTTP/1.1 403 Forbidden

Invalid CORS request
~~~

The rejection response does not grant `Access-Control-Allow-Origin` to the requesting origin. Consequently, the browser will not proceed to send the actual request after a failed preflight. **No bearer token or session cookie is needed on a preflight** to test whether the policy allows it.

Note that `OPTIONS` alone is insufficient: without `Origin` or `Access-Control-Request-Method`, you have not constructed a valid CORS preflight. The test may enter an entirely different processing branch.

### 3.2. Actual request: rejection when there is no preflight or a custom client sends directly

Not every CORS request has a preflight. For instance, a simple `GET` from another origin can be sent immediately by the browser:

~~~http
GET /api/documents HTTP/1.1
Origin: https://evil.example.vn
~~~

With Spring's default CORS filter, a CORS actual request with a disallowed origin typically receives `403` without executing business logic. However, **do not assume every forbidden CORS request never reached the server**: the browser may already have sent a *simple request* before deciding whether to let JavaScript read the response. Side effects of an actual request on the system may already have occurred under other configurations.

This is especially critical for cookie-based requests:

- CORS controls cross-origin access on the browser side; it does not protect endpoints against arbitrary clients.
- **CSRF** checks for state-changing operations remain necessary when the architecture uses cookies/sessions and faces CSRF risk.
- Authentication and authorization must run on the actual request per business requirements; granting CORS access does not mean the user is authorized to access the data.

### 3.3. Decision flow

~~~mermaid
flowchart TD
    A["Request arrives at API"] --> B{"Has Origin?"}
    B -- "No" --> K["Do not apply CORS check"]
    B -- "Yes" --> C{"Origin allowed?"}
    C -- "No" --> X["Reject CORS"]
    C -- "Yes" --> D{"Preflight?"}
    D -- "Yes" --> E{"Request-Method allowed?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Requested headers allowed?"}
    F -- "No" --> X
    F -- "Yes" --> G["Return CORS headers for preflight"]
    D -- "No" --> H{"Actual request method allowed?"}
    H -- "No" --> X
    H -- "Yes" --> I["CORS approved; evaluate authn/authz/CSRF"]
    K --> I
    I --> J["Application HTTP response"]
~~~

The diagram illustrates the typical check flow in a Spring application that integrates CORS with the security filter. With a reverse proxy, gateway, or custom filter, the exact order and status codes may vary.

## 4. Three Categories of Negative Test Cases

### 4.1. Disallowed origin

A good test varies **one factor**: keep `POST` and the headers permitted by policy, changing only the origin.

~~~http
OPTIONS /api/documents HTTP/1.1
Origin: https://evil.example.vn
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

**Expectation when using default Spring CORS:** typically `403 Forbidden`; no `Access-Control-Allow-Origin` granting permission. If the foreign origin still receives `Access-Control-Allow-Origin: https://evil.example.vn`, inspect overly permissive configuration such as an unintended matching pattern list.

Variants to consider: HTTP instead of HTTPS, an unexpected port, a host with a deceptive suffix, and `Origin: null`. Also test the allowed origin so your test suite does not falsely report that *all* origins are blocked.

**Note on wildcards:** `allowedOrigins("*")` cannot be used with `allowCredentials(true)` under Spring CORS; if conditional matching is required, Spring supports `allowedOriginPatterns`. However, a pattern like `https://*.example.vn` can permit unwanted subdomains; prefer an explicit list of origins whenever possible.

### 4.2. Disallowed method

During preflight, **the HTTP method is OPTIONS**, while the actual method resides in `Access-Control-Request-Method`:

~~~http
OPTIONS /api/documents HTTP/1.1
Origin: https://app.example.vn
Access-Control-Request-Method: DELETE
~~~

With `allowedMethods(GET, POST)`, `DELETE` is rejected. Do not mistake an `OPTIONS /api/documents` test returning `200` for proof that `DELETE` is allowed: you must send the proper `Access-Control-Request-Method`.

Include a `Request-Method: POST` control case to prove the configuration actually permits the intended method. If policy varies by path, test the exact path: `/api/public/**` and `/api/admin/**` may allow different methods.

### 4.3. Disallowed header

Suppose the policy only permits header names `Authorization` and `Content-Type`:

~~~http
OPTIONS /api/documents HTTP/1.1
Origin: https://app.example.vn
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,x-admin-override
~~~

`Authorization` is valid, but `X-Admin-Override` is not. **Partial list acceptance must not happen**: the processor must verify that all requested headers are permitted.

Two common mistakes when writing tests:

1. Sending `X-Admin-Override: true` directly on OPTIONS and forgetting `Access-Control-Request-Headers`. You have not accurately simulated the browser asking permission to send that header on the actual request.
2. Checking header names with case-sensitive matching. HTTP header names are case-insensitive, so compare case-insensitively when testing the contents of `Access-Control-Allow-Headers`.

What the browser places in `Access-Control-Request-Headers` is the **name**, not the value. Do not put the literal bearer token here.

## 5. What Can Be Concluded from Results?

| Observation in test | Appropriate conclusion | What is not yet proven |
| --- | --- | --- |
| Preflight `403`, no `Allow-Origin` | Spring CORS rejected the tested request | The exact cause if multiple factors were changed at once |
| Preflight `200` but missing required `Allow-Headers` | Browser permission criteria not met | Cannot treat the actual request as permitted |
| Wrong origin yet response has matching `Allow-Origin` | Policy is likely overly permissive | Does not imply the endpoint lacks authentication |
| Actual GET from valid origin returns `401` | Possibly unauthenticated | Cannot conclude CORS is misconfigured |
| Actual POST from valid origin returns `403` | Could be authorization, CSRF, or CORS | Must test each cause separately |
| Preflight `200`, actual POST `403` | Preflight approved, actual request denied | Not a contradiction: the two steps play different roles |
| `curl` can read body despite wrong Origin | Non-browser HTTP client can read responses its own way | Cross-origin browser JavaScript may still be unable to read the body |

When using **Spring's default CORS handler**, you can assert `403` accurately for negative tests. If the application uses a custom filter, reverse proxy, or different gateway, adjust the expected status to match the system contract; the decisive criterion remains **never granting CORS access outside the policy**.

Do not assert only the status code: in some implementations, HTTP `200` can still be an **invalid preflight for the browser** if required CORS headers are missing. Conversely, checking only for header absence does not prove the rejection came from the policy rather than a test setup that failed to load the filter.

## 6. Sample Servlet Configuration for Verification

This is a Spring Security configuration for a Servlet application, with a single explicit CORS configuration source. It protects `/api/**` and processes preflight before the step that requires authentication.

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
        cors.setAllowedOrigins(List.of("https://app.example.vn"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(
            List.of("Authorization", "Content-Type"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

With `http.cors(...)`, preflight goes through proper CORS handling before authentication filters; it does not have to carry a session or JWT just to query the policy. **`permitAll` on OPTIONS does not automatically generate `Access-Control-Allow-*` headers** and does not replace CORS configuration.

Minimal test controller:

~~~java
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/documents")
class DocumentsController {

    @GetMapping
    Map<String, String> list(Authentication authentication) {
        return Map.of("viewer", authentication.getName());
    }

    @PostMapping
    ResponseEntity<Void> create() {
        return ResponseEntity.status(HttpStatus.CREATED).build();
    }
}
~~~

The configuration keeps Spring Security's default CSRF protection. This lets you verify that an actual POST still needs a CSRF token in this session/CSRF model, even when preflight succeeds.

## 7. MockMvc: Verifying Denied Cases

Add the `spring-security-test` dependency at `test` scope. With `@SpringBootTest` and `@AutoConfigureMockMvc`, tests execute through the **security filter chain**. The example assumes the beans from section 6 belong to the application loaded in the test.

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
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletCorsDeniedTests {

    private static final String ALLOWED = "https://app.example.vn";
    private static final String DENIED = "https://evil.example.vn";

    @Autowired
    MockMvc mvc;

    @Test
    void baselinePreflightHopLe() throws Exception {
        mvc.perform(options("/api/documents")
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
                containsStringIgnoringCase("authorization")));
    }

    @Test
    void tuChoiOriginKhongNamTrongDanhSach() throws Exception {
        mvc.perform(options("/api/documents")
                .header(HttpHeaders.ORIGIN, DENIED)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "authorization,content-type"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void tuChoiSaiScheme() throws Exception {
        mvc.perform(options("/api/documents")
                .header(HttpHeaders.ORIGIN, "http://app.example.vn")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void tuChoiHostCoHauToDanhLua() throws Exception {
        mvc.perform(options("/api/documents")
                .header(HttpHeaders.ORIGIN, "https://app.example.vn.evil.test")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET"))
            .andExpect(status().isForbidden());
    }

    @Test
    void tuChoiOriginNull() throws Exception {
        mvc.perform(options("/api/documents")
                .header(HttpHeaders.ORIGIN, "null")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET"))
            .andExpect(status().isForbidden());
    }

    @Test
    void tuChoiPhuongThucDelete() throws Exception {
        mvc.perform(options("/api/documents")
                .header(HttpHeaders.ORIGIN, ALLOWED)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "DELETE"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void tuChoiHeaderLa() throws Exception {
        mvc.perform(options("/api/documents")
                .header(HttpHeaders.ORIGIN, ALLOWED)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "x-admin-override"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void tuChoiNeuDanhSachCoMotHeaderBiCam() throws Exception {
        mvc.perform(options("/api/documents")
                .header(HttpHeaders.ORIGIN, ALLOWED)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "authorization,x-admin-override"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "learner")
    void requestThatTuOriginBiCamCungBiTuChoi() throws Exception {
        mvc.perform(get("/api/documents")
                .header(HttpHeaders.ORIGIN, DENIED))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    @WithMockUser(username = "learner")
    void requestThatOriginHopLeDuocXuLy() throws Exception {
        mvc.perform(get("/api/documents")
                .header(HttpHeaders.ORIGIN, ALLOWED))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED));
    }

    @Test
    void originHopLeNhungChuaDangNhap() throws Exception {
        mvc.perform(get("/api/documents")
                .header(HttpHeaders.ORIGIN, ALLOWED))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED));
    }

    @Test
    @WithMockUser
    void postThatThieuCsrf() throws Exception {
        mvc.perform(post("/api/documents")
                .header(HttpHeaders.ORIGIN, ALLOWED))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser
    void postThatCoCsrf() throws Exception {
        mvc.perform(post("/api/documents")
                .header(HttpHeaders.ORIGIN, ALLOWED)
                .with(csrf()))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED));
    }
}
~~~

### 7.1. Why Is a Control Test Mandatory?

If both `baselinePreflightHopLe` and the denied tests return `403`, CORS might not be enabled or the policy might not be loaded. A test suite containing only negative tests easily produces **false positives**: the system blocks everything rather than actually discriminating according to the allowlist.

Therefore, there must be at least one valid preflight test that thoroughly verifies:

- Success status.
- Exact `Access-Control-Allow-Origin` match.
- `Access-Control-Allow-Methods` includes the expected method.
- `Access-Control-Allow-Headers` includes the requested header names.

In `requestThatTuOriginBiCamCungBiTuChoi`, `@WithMockUser` intentionally authenticates the actual request beforehand. This prevents `403` from being confused with an unauthenticated user. `originHopLeNhungChuaDangNhap` serves as the opposite control: an allowed origin **does not replace authentication**.

### 7.2. Do Not Put Mock Identities on Preflight

To catch filter ordering bugs, the preflight tests above **do not use `@WithMockUser` and do not send a bearer token**. A valid preflight must still be approved.

`@WithMockUser` populates `SecurityContext` for testing, but does not verify accepting tokens over the network. If the application authenticates via JWT/OAuth2/OIDC, you can use `spring-security-test` helpers like `jwt()`, `oauth2Login()`, and `oidcLogin()` for **actual requests**, while still testing CORS separately. Those helpers mock the security context and do not replace verifying JWT signatures or real login flows.

## 8. WebFlux: Reactive Configuration and WebTestClient Testing

With WebFlux, use the reactive CORS configuration source and integrate it via `ServerHttpSecurity`:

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
        cors.setAllowedOrigins(List.of("https://app.example.vn"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityWebFilterChain webFilterChain(
            ServerHttpSecurity http, CorsConfigurationSource cors) {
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

If the system uses a standalone `CorsWebFilter`, place the filter before the security filters and avoid registering two different policies on the same request. For this test, the example uses Spring Security WebFlux integration as shown above.

With the WebFlux application configuration loaded in the Spring Boot context:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCorsDeniedTests {

    private static final String ALLOWED = "https://app.example.vn";

    @Autowired
    WebTestClient client;

    @Test
    void preflightDuocPhep() {
        client.options().uri("/api/documents")
            .header(HttpHeaders.ORIGIN, ALLOWED)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                "authorization,content-type")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED)
            .expectHeader().exists(
                HttpHeaders.ACCESS_CONTROL_ALLOW_HEADERS);
    }

    @Test
    void originLaBiTuChoi() {
        client.options().uri("/api/documents")
            .header(HttpHeaders.ORIGIN, "https://evil.example.vn")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .exchange()
            .expectStatus().isForbidden()
            .expectHeader().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN);
    }

    @Test
    void methodDeleteBiTuChoi() {
        client.options().uri("/api/documents")
            .header(HttpHeaders.ORIGIN, ALLOWED)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "DELETE")
            .exchange()
            .expectStatus().isForbidden()
            .expectHeader().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN);
    }

    @Test
    void headerLaBiTuChoi() {
        client.options().uri("/api/documents")
            .header(HttpHeaders.ORIGIN, ALLOWED)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                "authorization,x-admin-override")
            .exchange()
            .expectStatus().isForbidden()
            .expectHeader().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN);
    }

    @Test
    void originNullBiTuChoi() {
        client.options().uri("/api/documents")
            .header(HttpHeaders.ORIGIN, "null")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

`WebTestClient` inspects server responses; it **does not act as a browser to block JavaScript itself**. Explicitly verify that `Access-Control-Allow-Origin` is absent when denied and present when allowed.

If you proceed to test actual requests with `mockJwt()` or a mocked WebFlux security context, you must bind the test client to Spring Security in a manner appropriate for the test type. That serves authorization testing and does not change the principle of rejecting Origin/method/header.

## 9. A Robust Test Matrix

A short test table can be used to review the policy's protection coverage:

| Case ID | Origin | Request-Method | Request-Headers | Expectation |
| --- | --- | --- | --- | --- |
| OK-01 | `https://app.example.vn` | `POST` | `authorization,content-type` | Preflight allowed |
| OK-02 | `https://app.example.vn` | `GET` | `authorization` | Preflight allowed |
| DENY-O1 | `https://evil.example.vn` | `POST` | `authorization` | Origin rejected |
| DENY-O2 | `http://app.example.vn` | `GET` | None | Rejected due to scheme |
| DENY-O3 | `https://app.example.vn:8443` | `GET` | None | Rejected due to port |
| DENY-O4 | `null` | `GET` | None | Opaque origin rejected |
| DENY-M1 | `https://app.example.vn` | `DELETE` | None | Method rejected |
| DENY-M2 | `https://app.example.vn` | `PATCH` | `content-type` | Method rejected |
| DENY-H1 | `https://app.example.vn` | `POST` | `x-admin-override` | Header rejected |
| DENY-H2 | `https://app.example.vn` | `POST` | `authorization,x-admin-override` | Rejected when any header is outside allowlist |
| ACT-01 | `https://evil.example.vn` | Actual GET | Not applicable | CORS actual request rejected per Spring default |
| AUTH-01 | `https://app.example.vn` | Actual GET | Not applicable | Unauthenticated request blocked by security |
| CSRF-01 | `https://app.example.vn` | Actual POST | Not applicable | Has identity, lacks CSRF -> may return `403` |

Cases rejected by policy must use **the same path** and vary only the factor under test, avoiding a routing `404` or `405` response that you might mistake for CORS enforcement. For preflight, do not assert that the controller was invoked: Spring typically responds directly in the CORS filter layer.

### 9.1. Things You Should Not Bundle into the Same Test

- **Wrong origin + wrong method + unknown header**: you only learn it was rejected, making it hard to identify which condition took effect.
- **Unauthenticated + forbidden origin**: a `403` status can lead you to misattribute the cause.
- **Missing `Origin`**: this request does not evaluate the origin allowlist, so it cannot serve as a negative CORS test.
- **Missing `Access-Control-Allow-Origin` header**: must be compared against a passing control case to prove the CORS filter actually ran.
- **HTTP OPTIONS without `Access-Control-Request-Method`**: not a true preflight; does not prove the policy blocks POST/DELETE.

## 10. Real-World Cross-Checking with curl and DevTools

In a dev environment, you can use `curl` to craft CORS requests:

~~~bash
# Valid control case
curl -i -X OPTIONS 'http://localhost:8080/api/documents' \
  -H 'Origin: https://app.example.vn' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'

# Forbidden origin
curl -i -X OPTIONS 'http://localhost:8080/api/documents' \
  -H 'Origin: https://evil.example.vn' \
  -H 'Access-Control-Request-Method: POST'

# Forbidden method
curl -i -X OPTIONS 'http://localhost:8080/api/documents' \
  -H 'Origin: https://app.example.vn' \
  -H 'Access-Control-Request-Method: DELETE'

# Forbidden header
curl -i -X OPTIONS 'http://localhost:8080/api/documents' \
  -H 'Origin: https://app.example.vn' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,x-admin-override'
~~~

Compare the status and the `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers` headers. If this path is not yet deployed in dev, swap the URL for the real API while keeping the test idea intact.

**`curl` does not enforce CORS**. Even if the API returns a body to a non-browser HTTP client, that does not prove a cross-origin web page can read the body with JavaScript. To observe browser behavior, use the Network tab: inspect the `OPTIONS` preflight, request and response headers, then check whether the actual request is sent or blocked.

| Symptom | Where to check |
| --- | --- |
| Preflight `401` | Does a security filter require authentication before CORS is processed? |
| Preflight `403` despite valid origin | Do the method, headers, path, or gateway policy allow it? |
| Preflight `200` yet browser still reports error | Is `Allow-Origin`, `Allow-Methods`, `Allow-Headers`, or credentials missing/mismatched? |
| Actual GET `401` despite valid CORS | Check authentication; do not loosen origin policy to fix a login issue |
| Actual POST `403` despite valid preflight | Check CSRF, authority/role, and other rules |
| Unknown origin gets approved | Check `allowedOrigins`, `allowedOriginPatterns`, wildcards, and proxy policies |
| Intermittent CORS responses via cache | Check `Vary: Origin` and preflight-related `Vary` components |

When verifying configuration behind a reverse proxy/CDN, remember that the gateway's CORS policy may differ from Spring's. In an application-context integration test, you verify Spring's decision; to confirm production behavior, cross-check along the real HTTP path.

## 11. Applied Exercise and Completion Criteria

**Scenario:** The team wants only the `https://app.example.vn` frontend to call `GET`/`POST` on `/api/documents`; only `Authorization` and `Content-Type` are headers allowed by policy. The system uses Spring Security to protect documents.

Write or adjust your test suite to meet all of the following criteria:

1. Include a **valid preflight control case** with the proper origin, method, and headers; verify both status and relevant `Access-Control-Allow-*` headers.
2. Include three **independent** denial tests: an unknown origin, the `DELETE` method, and the `X-Admin-Override` header. Each test changes only one condition relative to the valid case.
3. Include a test using a **list of two requested headers**, where only one is allowed; the result must reject the entire preflight.
4. Include a test for an actual request from a wrong origin with a mocked valid identity and a test for an actual request from the right origin while unauthenticated; explain why the results can differ.
5. Include a test confirming that an actual POST still requires CSRF/authorization checks per application configuration, regardless of preflight approval.
6. The suite uses **MockMvc** when running Servlet or **WebTestClient** when running Reactive, and executes through the CORS/security filter chain rather than calling the controller directly.

**Key takeaway:** CORS checks the **calling origin, method, and header names** under a browser-oriented policy. When rejected, preflight is denied permission; however, the server must still protect actual requests with authentication, authorization, CSRF, or whatever measures the architecture requires. Reliable Spring Security testing always separates the conclusion **"origin rejected by CORS"** from **"user lacks permission"**.
