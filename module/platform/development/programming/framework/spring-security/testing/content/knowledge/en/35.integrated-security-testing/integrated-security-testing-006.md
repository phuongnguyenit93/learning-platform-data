# Testing CORS Preflight Together with Application Security Headers

In the **Integrated Practice** chapter of the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and real HTTP protection using `spring-security-test` on **Servlet** and **Reactive** applications. `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mock JWT/OAuth2/OIDC helpers build **allowed** and **denied** request cases. This lesson combines two topics often tested in isolation: **CORS preflight** when browsers call cross-origin APIs and **security response headers** added by Spring Security.

An API might return `200 OK` for an authorized GET request yet fail in a browser because preflight returns `401`. Conversely, an API might return `200` on preflight with the right `Access-Control-Allow-Origin` yet **accidentally let anonymous callers read data**, or omit `Content-Security-Policy`, `X-Content-Type-Options`, and HSTS on HTTPS responses. Therefore, a test suite must verify **all three parts**:

1. Is the browser allowed to send the **cross-origin request** per the CORS policy?
2. When the actual request reaches the server, does Spring Security enforce **authentication and authorization** properly?
3. Do responses carry the **security headers** appropriate for the environment and content type?

The goal is to verify the HTTP contract, not merely get an OPTIONS request to return `200`. Main examples use Spring MVC Servlet and `MockMvc` with a real `SecurityFilterChain`; the end covers a `WebTestClient` variant for WebFlux.

## 1. Distinguishing CORS, Authentication, Authorization, and Security Headers

| Mechanism | Answers the Question | Example | Cannot Replace |
|---|---|---|---|
| **CORS** | Which browser origin is allowed to read a cross-origin API response? | `Access-Control-Allow-Origin` | Authentication, authorization |
| **Preflight** | Can the browser send the intended cross-origin method/headers? | `OPTIONS` with `Origin` and `Access-Control-Request-Method` | The actual GET/POST request |
| **Authentication** | Which user/application do the actual request's credentials belong to? | HTTP Basic, Bearer JWT, session | CORS |
| **Authorization** | Is that principal allowed to view or modify the resource? | `hasRole`, `hasAuthority`, tenant policy | Preflight |
| **Security response headers** | What protections must the browser apply to the content/connection? | CSP, HSTS, `X-Frame-Options`, `nosniff` | Server-side data access control |

**CORS is neither a firewall nor an API permission mechanism.** Browsers enforce CORS when deciding whether JavaScript may read a cross-origin response; HTTP clients, backend scripts, or `curl` can still send HTTP requests. Always verify `401`/`403` on the actual request independently of preflight acceptance.

**Security headers are not CORS either.** `Strict-Transport-Security` instructs browsers to prefer HTTPS per HSTS policy; `Content-Security-Policy` restricts where resources can load/execute in a browser context; `X-Content-Type-Options: nosniff` curbs unwanted MIME sniffing. They do not decide which user holds `ROLE_READER`.

## 2. When Do Browsers Trigger a Preflight Request?

A cross-origin request that does not qualify as a simple request under Fetch/CORS rules may require an **OPTIONS preflight** before the actual request. For example, JavaScript from `https://portal.example.test` wants to call `https://api.example.test` with `Authorization` and `X-Request-Id` headers:

```http
OPTIONS /api/reports/42 HTTP/1.1
Origin: https://portal.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: Authorization,X-Request-Id
```

If permitted, the server may reply:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Methods: GET,POST
Access-Control-Allow-Headers: Authorization,X-Request-Id
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 3600
Vary: Origin
```

This is an **illustrative response**; filters/frameworks may vary header-list formatting and order, and return additional `Vary` fields. Tests should assert meaningful values without depending on whitespace or list ordering unless required by contract.

Only after preflight succeeds does the browser send the actual request:

```http
GET /api/reports/42 HTTP/1.1
Origin: https://portal.example.test
Authorization: Basic <test-credential>
```

**Key point:** browser-generated preflights typically **carry no authentication cookies/sessions or Bearer tokens from the actual request**. If a security filter demands login before handling preflight, it may return `401`, stopping the browser from ever sending the subsequent GET/POST even when real credentials are valid.

An `OPTIONS` request **without** `Origin` or `Access-Control-Request-Method` is not a full CORS preflight. Do not expect `200` for every arbitrary `OPTIONS` request just because CORS is enabled.

## 3. Proper Processing Flow: CORS Before Authentication

In Spring Security Servlet, `http.cors(...)` integrates CORS processing into the security filter chain at the proper position relative to authentication. Valid preflights are handled by the CORS processor **before** rules requiring a logged-in user reject the request.

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as CORS processor
    participant S as Spring Security
    participant H as Controller
    B->>C: OPTIONS + Origin + Requested Method/Headers
    alt Origin, method, and headers are allowed
        C-->>B: 200 + Access-Control-Allow-*
    else Preflight is denied
        C-->>B: 403 (e.g., per configuration)
    end
    Note over B,C: Preflight requires no user login
    B->>C: Actual GET/POST + Origin + credentials
    C->>S: Check CORS origin
    alt Unauthenticated or missing permission
        S-->>B: 401 or 403
    else Authorized
        S->>H: Run handler
        H-->>B: 200/201 with security headers
    end
```

The diagram intentionally omits intermediate filters. On actual requests, `CorsFilter` or built-in CORS support **does not bypass authorization**. Even when the server emits `Access-Control-Allow-Origin`, it can still return `401` or `403`.

For preflights, the CORS processor typically responds immediately **without reaching the controller or downstream header writers**. Consequently, do not mechanically apply every `Content-Security-Policy`, `X-Frame-Options`, or HSTS assertion from GET responses onto OPTIONS responses. Verify **CORS headers on preflight** and **security headers on actual responses** according to their respective targets.

## 4. Designing a Clear Policy for the Example

The sample application exposes:

- `GET /api/public`: public endpoint.
- `GET /api/reports/{id}`: requires authentication and `ROLE_READER` or `ROLE_EDITOR`.
- `POST /api/reports`: requires `ROLE_EDITOR` and valid CSRF in this Servlet configuration.
- `OPTIONS` preflight: allowed origin **`https://portal.example.test`**, methods `GET` and `POST`, request headers `Authorization`, `Content-Type`, and `X-Request-Id`.
- Origins, methods, or request headers outside the allowlist must be rejected by the CORS processor.

Expected security headers:

| Header | Applied in Example | Notes |
| --- | --- | --- |
| `X-Content-Type-Options` | `nosniff` | Usually enabled by default in Spring Security |
| `X-Frame-Options` | `DENY` | Usually enabled by default; pair carefully with CSP `frame-ancestors` |
| `Cache-Control` | Cache-restricting directives | Check policy for sensitive data; apps may override |
| `Content-Security-Policy` | `default-src 'self'; object-src 'none'; frame-ancestors 'none'` | **Must be configured**; never assume Spring Security emits CSP automatically |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | **Explicitly configured** |
| `Strict-Transport-Security` | Present on **HTTPS** responses | Simulated in `MockMvc` via `secure(true)`; not expected on plain HTTP |
| `Permissions-Policy` | Optional in example | Must be explicitly configured if tested |

The CSP policy here is an educational fixture for a simple API; applications with frontend scripts, inline content, CDNs, iframes, WebSockets, or OAuth2 callbacks must design a CSP matching their threat model. Never copy an arbitrary CSP to production simply because a sample test passes.

## 5. Configuring Spring Security Servlet and CorsConfigurationSource

The examples use Spring Boot 3.x / Spring Security 6.x, Java 17+, Spring MVC, JUnit Jupiter, and `spring-security-test`. Typical Gradle Groovy dependencies:

```gradle
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-web"
    implementation "org.springframework.boot:spring-boot-starter-security"
    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.security:spring-security-test"
}
```

In tests, declare a `CorsConfigurationSource` with an explicit allowlist and enable CORS processing with `http.cors(Customizer.withDefaults())`. The beans below are defined as a **nested static class in the test class** in the next section to avoid unintended component scanning of another application.

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebSecurity
static class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/public").permitAll()
                    .requestMatchers(
                            HttpMethod.GET, "/api/reports/**")
                        .hasAnyRole("READER", "EDITOR")
                    .requestMatchers(
                            HttpMethod.POST, "/api/reports")
                        .hasRole("EDITOR")
                    .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults())
                .formLogin(AbstractHttpConfigurer::disable)
                .headers(headers -> headers
                    .contentSecurityPolicy(csp -> csp
                        .policyDirectives(
                            "default-src 'self'; object-src 'none'; "
                            + "frame-ancestors 'none'"))
                    .referrerPolicy(referrer -> referrer.policy(
                        ReferrerPolicyHeaderWriter.ReferrerPolicy
                            .STRICT_ORIGIN_WHEN_CROSS_ORIGIN)))
                // Keep CSRF enabled: real POSTs still require CSRF when testing roles.
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of(
                "https://portal.example.test"));
        config.setAllowedMethods(List.of("GET", "POST"));
        config.setAllowedHeaders(List.of(
                "Authorization", "Content-Type", "X-Request-Id"));
        config.setAllowCredentials(true);
        config.setMaxAge(3600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }

    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
            User.withUsername("reader")
                .password("{noop}pw").roles("READER").build(),
            User.withUsername("editor")
                .password("{noop}pw").roles("EDITOR").build(),
            User.withUsername("guest")
                .password("{noop}pw").roles("GUEST").build());
    }
}
```

Use `{noop}` passwords only for sample users in test environments. Production applications require proper user stores, password encoders, OAuth2/OIDC/JWT, or real authentication providers.

**Why are both pieces required?** The `CorsConfigurationSource` bean supplies the allowlist, while `http.cors(...)` wires CORS processing into the right spot in Spring Security Servlet. Defining the configuration bean without hooking CORS into the filter chain can still leave preflights blocked by authentication. Do not register an extra `CorsFilter` outside the chain without verifying ordering and avoiding duplicate registration.

## 6. Real Controller and Minimal Test Context

To verify both preflight and security headers, avoid `MockMvcBuilders.standaloneSetup(controller)` without security filter integration. The test example uses `@SpringBootTest` with `@AutoConfigureMockMvc` so requests traverse `springSecurityFilterChain`.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootTest(classes = CorsAndHeadersIT.TestApplication.class)
@AutoConfigureMockMvc
class CorsAndHeadersIT {

    static final String ALLOWED_ORIGIN =
            "https://portal.example.test";
    static final String BLOCKED_ORIGIN =
            "https://attacker.example.test";

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import({SecurityConfig.class, ApiController.class})
    static class TestApplication {}

    @Autowired
    MockMvc mvc;

    @RestController
    static class ApiController {

        @GetMapping("/api/public")
        String publicInfo() {
            return "public";
        }

        @GetMapping("/api/reports/{id}")
        String report(@PathVariable("id") long id) {
            return "report:" + id;
        }

        @PostMapping("/api/reports")
        ResponseEntity<String> create() {
            return ResponseEntity.status(HttpStatus.CREATED)
                    .body("created");
        }
    }

    // Include SecurityConfig from section 5 and the @Test methods from sections 7–10
    // in this same class.
}
```

**Code organization:** `SecurityConfig` in section 5 is a `static` class nested inside `CorsAndHeadersIT`. The tests in the following sections also reside in that class; topic-grouped `import` blocks should go at the top of the same Java file. In a real application, import your project's **production** security configuration when verifying there is no drift between test and deployment configs.

This example hardcodes `Origin` in the test fixture. No DNS, browser, or external service is called; this is an **HTTP integration test inside the Servlet application context**, not an end-to-end network test across CDNs, reverse proxies, or browsers.

## 7. Testing Valid Preflight: OPTIONS Without Login

Static imports for the tests below:

```java
import static org.hamcrest.Matchers.containsString;
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MvcResult;
```

**Most critical case:** send a preflight for a protected endpoint **without HTTP Basic**, where the origin, requested method, and headers are on the allowlist:

```java
@Test
void preflightHopLe_khongCanAuthorizationHeader()
        throws Exception {
    mvc.perform(options("/api/reports/42")
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "Authorization,X-Request-Id"))
        .andExpect(status().isOk())
        .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                ALLOWED_ORIGIN))
        .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS,
                "true"))
        .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_METHODS,
                containsString("GET")))
        .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_HEADERS,
                containsString("Authorization")))
        .andExpect(header().exists(
                HttpHeaders.ACCESS_CONTROL_MAX_AGE));
}
```

This test is especially valuable because `GET /api/reports/42` requires `ROLE_READER` or `ROLE_EDITOR`, yet the `OPTIONS` preflight is accepted by the CORS processor **before** the controller and GET authorization rules run. If configuration accidentally enforces authentication before CORS, this test would return `401`.

### Testing Preflight for POST

```java
@Test
void preflightPost_duocChapNhanDuPostThatCanCsrf()
        throws Exception {
    mvc.perform(options("/api/reports")
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "Content-Type,Authorization"))
        .andExpect(status().isOk())
        .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                ALLOWED_ORIGIN))
        .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_METHODS,
                containsString("POST")));
}
```

**A passing POST preflight does not mean the actual POST skips CSRF.** `OPTIONS` checks whether the browser may issue the POST; the subsequent write operation must still pass authentication, authorization, and CSRF per application policy.

## 8. Testing Preflight Rejections by Origin, Method, and Request Headers

Asserting only happy-path cases makes it easy for CORS policies to widen unintentionally. Include at least three independent negative cases:

```java
@Test
void preflightOriginKhongChoPhep_tra403()
        throws Exception {
    mvc.perform(options("/api/reports/42")
            .header(HttpHeaders.ORIGIN, BLOCKED_ORIGIN)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET"))
        .andExpect(status().isForbidden())
        .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
}

@Test
void preflightDeleteKhongDuocAllowlist_tra403()
        throws Exception {
    mvc.perform(options("/api/reports/42")
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "DELETE"))
        .andExpect(status().isForbidden());
}

@Test
void preflightHeaderLaKhongDuocChoPhep_tra403()
        throws Exception {
    mvc.perform(options("/api/reports/42")
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "X-Admin-Override"))
        .andExpect(status().isForbidden());
}
```

In this lesson's Spring CORS processor setup, invalid preflights return `403 Forbidden`. That is the expectation **for this sample configuration**, not a universal requirement that every gateway or proxy return `403`. A reverse proxy may return a different code or handle CORS before Spring; when testing over a real network, verify which layer generates the response.

A different port, `http` scheme instead of `https`, or different subdomain constitutes a **different origin**. With `setAllowedOrigins(List.of("https://portal.example.test"))`, neither `https://evil.portal.example.test` nor `http://portal.example.test` is valid.

## 9. Testing Actual Requests: Passing CORS Still Does Not Bypass Authorization

Once preflight succeeds, the browser sends the actual request. We must prove `SecurityFilterChain` still enforces role policies on GET:

```java
@Test
void requestThatChuaDangNhap_tra401DuOriginDuocPhep()
        throws Exception {
    mvc.perform(get("/api/reports/42")
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                ALLOWED_ORIGIN));
}

@Test
void requestThatGuestThieuRole_tra403()
        throws Exception {
    mvc.perform(get("/api/reports/42")
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN)
            .with(httpBasic("guest", "pw")))
        .andExpect(status().isForbidden())
        .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                ALLOWED_ORIGIN));
}

@Test
void requestThatReaderDuRole_tra200VaBodyDung()
        throws Exception {
    mvc.perform(get("/api/reports/42")
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN)
            .with(httpBasic("reader", "pw")))
        .andExpect(status().isOk())
        .andExpect(content().string("report:42"))
        .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                ALLOWED_ORIGIN));
}
```

The CORS layer may attach `Access-Control-Allow-Origin` even on `401` or `403` responses for a **valid origin** because origin checks happen before authentication. That **grants no permission** to read data: the body remains an error and the server never leaks protected resources to unauthorized callers.

When `Origin` is omitted, the request has **no cross-origin CORS context**. Authorized users still succeed, while `Access-Control-Allow-Origin` is normally absent:

```java
@Test
void sameOriginKhongCanAccessControlAllowOrigin()
        throws Exception {
    mvc.perform(get("/api/reports/42")
            .with(httpBasic("reader", "pw")))
        .andExpect(status().isOk())
        .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
}
```

If a test request sends a disallowed origin, the CORS processor may block it **before** authentication or the controller runs. Never use the outcome of a CORS-rejected request to conclude that role or tenant policies work. To test roles, use an allowed origin or omit `Origin`.

## 10. Actual POST: Separating CORS, CSRF, and Insufficient Role

For `POST /api/reports`, at least three layers apply:

1. Origin/headers allowed by CORS.
2. Spring Security requires `ROLE_EDITOR`.
3. Valid CSRF per the example's Servlet policy.

Test the branches independently:

```java
@Test
void editorThieuCsrf_tra403DuOriginHopLe()
        throws Exception {
    mvc.perform(post("/api/reports")
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN)
            .with(httpBasic("editor", "pw")))
        .andExpect(status().isForbidden())
        .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                ALLOWED_ORIGIN));
}

@Test
void readerCoCsrfNhungThieuRole_tra403()
        throws Exception {
    mvc.perform(post("/api/reports")
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN)
            .with(httpBasic("reader", "pw"))
            .with(csrf()))
        .andExpect(status().isForbidden());
}

@Test
void editorCoCsrfVaDuRole_tra201()
        throws Exception {
    mvc.perform(post("/api/reports")
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN)
            .with(httpBasic("editor", "pw"))
            .with(csrf()))
        .andExpect(status().isCreated())
        .andExpect(content().string("created"))
        .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                ALLOWED_ORIGIN));
}
```

Because the sample controller does not read a request body, the `POST` tests omit JSON payloads. In real apps, requests with `Content-Type: application/json` and an `Authorization` header commonly trigger preflight; cover the exact combination browsers send. Providing `csrf()` in a role test **does not mean a real browser receives a CSRF token**: fetching, storing, and submitting tokens via cookies/headers still requires dedicated integration or browser tests when using session authentication.

**When using stateless Bearer JWT**, the CSRF policy may differ from cookie/session systems. Never copy `csrf(AbstractHttpConfigurer::disable)` just to make a POST test green; evaluate the threat model and credential transport mechanism first, then choose matching tests.

## 11. Security Headers on GET Responses: Defaults vs. Explicit Configuration

A successful GET response should be verified in a dedicated test alongside CORS assertions. In our sample configuration:

```java
@Test
void getResponseCoSecurityHeadersDaCauHinh()
        throws Exception {
    mvc.perform(get("/api/reports/42")
            .with(httpBasic("reader", "pw")))
        .andExpect(status().isOk())
        .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"))
        .andExpect(header().string(
                "X-Frame-Options", "DENY"))
        .andExpect(header().string(
                "Cache-Control", containsString("no-store")))
        .andExpect(header().string(
                "Content-Security-Policy",
                "default-src 'self'; object-src 'none'; "
                    + "frame-ancestors 'none'"))
        .andExpect(header().string(
                "Referrer-Policy",
                "strict-origin-when-cross-origin"));
}
```

Explanation of each header:

- `X-Content-Type-Options: nosniff` prevents browsers from performing unwanted MIME sniffing.
- `X-Frame-Options: DENY` defends against framing in browsers honoring the header; CSP `frame-ancestors 'none'` also restricts framing. Do not assume one completely replaces the other across all browsers.
- `Cache-Control` restricts caching by default in Spring Security; however, endpoints configuring explicit cache policies can alter this value. For personal data, never drop `no-store` without risk analysis.
- `Content-Security-Policy` **is not emitted automatically by Spring Security by default**; the test above passes because we explicitly configured `.contentSecurityPolicy(...)`.
- `Referrer-Policy` was also explicitly configured in this example. Do not assume it is present by default in every application.

For JSON or plain-text API responses, CSP mainly applies in **browser contexts that might render content**; it does not replace input validation or safe frontend encoding. For apps serving HTML, CDNs, or third-party scripts, design and test CSP against real requirements.

### Do Not Mechanically Assert "Every Security Header on Every Response"

Preflight responses typically terminate at the CORS processor. `401`, `403`, login redirects, static resources, or error handlers may traverse different pipelines than `200` responses. Select **representative paths** and distinguish which headers belong to each path's contract. If the product requires headers on error responses as well, write explicit assertions for error branches instead of extrapolating from the happy path.

## 12. HSTS: Testing HTTP and HTTPS Separately

`Strict-Transport-Security` applies to **HTTPS**. By default, Spring Security normally writes HSTS only when `HttpServletRequest.isSecure()` returns true. A default `MockMvc` test uses a non-secure request and will not verify production HTTPS HSTS behavior.

```java
@Test
void httpsResponseCoHsts()
        throws Exception {
    mvc.perform(get("/api/reports/42")
            .secure(true)
            .with(httpBasic("reader", "pw")))
        .andExpect(status().isOk())
        .andExpect(header().exists("Strict-Transport-Security"))
        .andExpect(header().string(
            "Strict-Transport-Security", containsString("max-age=")));
}

@Test
void httpResponseKhongBatBuocCoHsts()
        throws Exception {
    mvc.perform(get("/api/reports/42")
            .secure(false)
            .with(httpBasic("reader", "pw")))
        .andExpect(status().isOk())
        .andExpect(header().doesNotExist(
                "Strict-Transport-Security"));
}
```

With the sample default configuration, HSTS appears on simulated HTTPS requests and is absent on plain HTTP requests. If an application customizes `HstsHeaderWriter` or emits headers at a reverse proxy, tests and expectations must reflect the layer actually writing the header.

In production behind a load balancer or TLS terminator, whether the application treats a request as HTTPS depends on forwarded-header handling and proxy trust configuration. Never trust arbitrary client-sent `X-Forwarded-Proto` headers; accept proxy headers only within a secured infrastructure boundary.

**HSTS does not fix an unauthenticated HTTP endpoint returning 200.** It governs browser scheme upgrades, while authorization still requires role/tenant/token enforcement.

## 13. CORS Credentials, Wildcards, Vary, and Caching

In our example, `setAllowCredentials(true)` indicates the server permits browsers to send credentials when browser policy and client settings align. In that case, the server must return a **specific** allowed origin rather than combining `Access-Control-Allow-Origin: *` with `Access-Control-Allow-Credentials: true`.

```java
// Example selecting a specific origin:
config.setAllowedOrigins(List.of(
        "https://portal.example.test"));
config.setAllowCredentials(true);

// Do not use with allowCredentials=true:
// config.setAllowedOrigins(List.of("*"));
```

In Spring `CorsConfiguration`, combining the literal wildcard `*` with `allowCredentials=true` is invalid and can fail configuration or processing. If matching dynamic origin sets is truly needed, `allowedOriginPatterns` behaves differently, yet still requires a tight allowlist and verification of the echoed origin; never open a catch-all pattern just to get local frontend experiments working.

### Vary Helps Caches Distinguish Responses by Origin

When a server returns varying CORS policies depending on `Origin` or requested methods/headers, `Vary` keeps intermediate caches from serving origin A's response to origin B:

```java
@Test
void preflightResponseCoVaryHopLy() throws Exception {
    MvcResult result = mvc.perform(options("/api/reports/42")
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET"))
        .andExpect(status().isOk())
        .andReturn();

    assertThat(result.getResponse().getHeaders(HttpHeaders.VARY))
        .contains("Origin");
}
```

The Spring CORS processor may write multiple `Vary` values such as `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`. Do not depend on header string ordering unless required by contract. `Vary` does not replace `Cache-Control: no-store` for responses containing sensitive data.

### Allowed Headers Differ from Exposed Headers

| Configuration | Direction | Example |
|---|---|---|
| `setAllowedHeaders(...)` | Which **request headers** browsers may send in cross-origin requests | `Authorization`, `Content-Type`, `X-Request-Id` |
| `setExposedHeaders(...)` | Which extra **response headers** browser JavaScript may read beyond the default safelist | `X-Request-Id`, `X-Export-Status` |

If the frontend needs to read custom response headers, add `config.setExposedHeaders(List.of("X-Request-Id"))` and assert `Access-Control-Expose-Headers`. Do not confuse preflight's `Access-Control-Allow-Headers` with the response's `Access-Control-Expose-Headers`.

## 14. Common False-Positive Traps

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Preflight returns `401` | CORS runs after authentication, or CORS config is missing | Send OPTIONS with valid `Origin`/`Access-Control-Request-Method` and no credentials |
| Preflight returns `403` | Origin/method/header outside allowlist | Check exact scheme, host, port, requested method/headers |
| Cross-origin GET returns `200` in MockMvc yet browser blocks CORS | Asserted HTTP status only, skipped `Access-Control-Allow-Origin` | Assert CORS headers on actual response |
| Anonymous GET returns `200` | Overly broad `permitAll`, leaky matcher, or disabled filters | Test `401`/`403` with real security chain |
| POST with valid role returns `403` | Missing CSRF or missing role | Add `csrf()` in role test; test missing CSRF separately |
| Security headers absent on OPTIONS response | Preflight answered early by CORS processor | Check security headers on actual GET/POST responses |
| CSP missing | Spring Security does not generate CSP by default | Add explicit CSP config and assert |
| HSTS missing in MockMvc | Default request is non-secure HTTP | Use `.secure(true)` to verify HTTPS policy |
| HSTS missing behind TLS terminator | Proxy/forwarded headers misconfigured | Check trust boundary and real HTTPS setup |
| `Access-Control-Allow-Origin: *` with credentials | Overly broad or invalid origin config | Use specific origin allowlist when credentials enabled |
| CORS request from bad origin returns `403` | Blocked by CORS before auth | Do not claim role/tenant policy was tested |
| Security headers test passes even with bypassed filter chain | Headers injected by proxy or another Servlet filter | Verify `401`/`403` and header writer placement |

### Frequent Configuration Mistakes

**Allowing all OPTIONS with `permitAll` while forgetting the CORS processor.** The OPTIONS request may clear authorization, yet the response lacks `Access-Control-Allow-Origin`/`Allow-Methods`, so the browser still blocks it. `permitAll` does not emit CORS headers.

**Testing `@WithMockUser` and concluding Basic/Bearer authentication works.** The annotation supplies a pre-built mock principal without checking passwords or decoders. Use real credentials in trust-boundary tests.

**Using `@AutoConfigureMockMvc(addFilters = false)` for HTTP security tests.** Controllers can return `200` without ever entering security filters, invalidating both CORS and header writer checks.

**Confusing browser-enforced CORS blocking with server authentication denial.** A browser may forbid JavaScript from reading a response due to CORS even though the server returned `200`; conversely, the server may return `401` alongside valid CORS headers. Inspect both network status and response headers.

**Assuming preflight must carry a CSRF token.** Preflight is an `OPTIONS` check for cross-origin permissions, not a state-changing write; never attach `csrf()` to preflight to mask filter ordering bugs.

**Checking HSTS on plain HTTP and treating absence as a bug.** By design, HSTS is normally emitted over HTTPS only. Test with a secure request or real TLS.

## 15. Equivalent Testing on WebFlux with WebTestClient

WebFlux uses `SecurityWebFilterChain`, `ServerHttpSecurity`, `ReactiveSecurityContextHolder`, and `WebFilter` instead of Servlet's `FilterChainProxy`. In Reactive apps, CORS must still be ordered properly ahead of authentication; preflight tests still **require no credentials**, without using `MockMvc`.

**WebFlux-specific** configuration example (do not mix Servlet `UrlBasedCorsConfigurationSource` with Reactive types):

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
class ReactiveCorsSecurity {

    @Bean
    CorsConfigurationSource reactiveCorsSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of(
                "https://portal.example.test"));
        config.setAllowedMethods(List.of("GET", "POST"));
        config.setAllowedHeaders(List.of(
                "Authorization", "Content-Type"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }

    @Bean
    SecurityWebFilterChain reactiveChain(ServerHttpSecurity http,
            CorsConfigurationSource reactiveCorsSource) {
        return http
            .cors(cors -> cors.configurationSource(
                    reactiveCorsSource))
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/public").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasRole("READER")
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Example test using `WebTestClient` wired with WebFlux security from the application context:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();

client.options().uri("/api/reports/42")
    .header(HttpHeaders.ORIGIN, "https://portal.example.test")
    .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
        "https://portal.example.test");

client.get().uri("/api/reports/42")
    .header(HttpHeaders.ORIGIN, "https://portal.example.test")
    .exchange()
    .expectStatus().isUnauthorized();

client.mutateWith(mockUser("reader").roles("READER"))
    .get().uri("/api/reports/42")
    .header(HttpHeaders.ORIGIN, "https://portal.example.test")
    .exchange()
    .expectStatus().isOk();
```

This snippet is a **Reactive test skeleton** assuming `context` includes a `/api/reports/42` controller and `ReactiveCorsSecurity`. `mockUser()` injects `Authentication` into the test context without verifying HTTP Basic credentials; when testing `bindToServer()` over a real network, send Basic/Bearer headers and never treat `mockUser()` as a credential sent to a remote server.

Security headers in WebFlux must also be verified on real responses under the Reactive DSL; do not copy Servlet `HttpSecurity.headers(...)` verbatim into `ServerHttpSecurity` without checking the API.

## 16. JWT/OAuth2/OIDC and Systems Behind a Reverse Proxy

In practice, cross-origin frontends typically send Bearer tokens rather than HTTP Basic. Preflight then requests `Access-Control-Request-Headers: Authorization`, while the actual request carries `Authorization: Bearer ...`. Separate tests by **trust boundary**:

| Test Group | What to Use? | What It Proves |
|---|---|---|
| CORS preflight | `OPTIONS`, `Origin`, `Access-Control-Request-*`, no credentials | Browser is permitted to send requests per CORS policy |
| Authorization with mock JWT | MockMvc `jwt()` or WebTestClient `mockJwt()` | Rules against mocked claims/scopes/roles |
| Real Bearer JWT | `Authorization: Bearer <signed-test-token>` and test decoder | Filter/decoder validates credentials, then authorization enforces rules |
| OIDC Login | Test IdP / authorization server simulating protocol flow | Redirect, callback, state/nonce, ID token validation within scope |
| Headers across proxy/CDN | HTTP client/browser against controlled staging endpoint | Proxy preserves/adds/overrides CORS, CSP, HSTS per contract |

`mockOidcLogin()`, `mockOAuth2Login()`, `mockOpaqueToken()`, and `jwt()` are valuable for policy tests; they do not prove real tokens are decoded, introspected, or exchanged properly over the protocol. A passing CORS preflight does not replace those checks.

Specifically, when `Content-Security-Policy` or HSTS is injected by an API gateway/CDN rather than Spring Security, `MockMvc` inside the app context **cannot observe proxy-added headers**. Keep a live HTTP/TLS smoke test to verify configuration behind the reverse proxy. Conversely, if Spring Security sets headers yet a proxy overwrites them, a passing `MockMvc` test does not guarantee the browser receives the right headers.

## 17. Recommended CI Test Matrix

| Case ID | Request | Expected | What Is Proven |
|---|---|---|---|
| C01 | OPTIONS, valid origin, GET + Authorization | `200`, Allow-Origin/Methods/Headers | Preflight requires no authentication |
| C02 | OPTIONS, valid origin, POST | `200` | Preflight not blocked by POST/CSRF rules |
| C03 | OPTIONS, disallowed origin | `403` | Origin allowlist |
| C04 | OPTIONS, disallowed DELETE method | `403` | Method allowlist |
| C05 | OPTIONS, disallowed request header | `403` | Request header allowlist |
| A01 | Actual GET, valid origin, anonymous | `401`, valid CORS header | CORS does not bypass authentication |
| A02 | Actual GET, guest lacking role | `403` | CORS does not bypass authorization |
| A03 | Actual GET, reader with role | `200`, expected body | Handler and role work |
| A04 | GET without Origin, reader | `200`, Allow-Origin absent | CORS headers not emitted unconditionally |
| A05 | POST editor missing CSRF | `403` | CSRF remains enforced |
| A06 | POST reader with CSRF | `403` | Missing role still blocked |
| A07 | POST editor with CSRF | `201` | Role + CSRF satisfied |
| H01 | Valid GET over HTTP | nosniff, frame, CSP, Referrer-Policy, cache | Application security headers |
| H02 | Valid GET over HTTPS | HSTS present | Transport header applied on HTTPS |
| H03 | HTTP GET | HSTS not required | No false failure on non-secure request |
| H04 | Valid OPTIONS | `Vary: Origin` present | Caches distinguish responses by origin |

CI should run fast `MockMvc`/`WebTestClient` tests with the real filter chain on every pull request. Add a small set of smoke tests through proxies/browsers or real token servers for boundaries **not present** in the application context. Avoid multiplying hundreds of endpoints into thousands of cases if many routes share the exact same policy; select representatives per matcher, method, origin, and trust boundary.

## 18. Practice Checklist

- Explicitly define allowed origins, HTTP methods, and request headers; never copy broad development wildcards.
- Construct preflight accurately as **`OPTIONS` + `Origin` + `Access-Control-Request-Method`**, without attaching fake credentials just to pass.
- Wire `http.cors(...)` or Reactive CORS in the right order relative to authentication and authorization.
- Include valid preflight tests returning CORS headers, and negative preflight tests rejected for disallowed origin/method/headers.
- Include actual request tests: `401` anonymous, `403` insufficient permission, and `200` authorized with an allowed origin.
- If cross-origin credentials are enabled, align `Access-Control-Allow-Credentials` with specific `Access-Control-Allow-Origin` entries; avoid invalid wildcards.
- For write requests, separate CSRF errors from CORS and insufficient-role errors.
- Assert security headers on **actual responses**: nosniff, frame options, cache, and CSP/Referrer-Policy where configured.
- Test HSTS on HTTPS/`secure(true)`; do not blindly demand it on plain HTTP.
- Never conflate `setAllowedHeaders` with `setExposedHeaders`, or `Vary` with protecting sensitive data from caching.
- Ensure `MockMvc`/`WebTestClient` runs the real security filter chain; never use standalone clients without security integration to claim security coverage.
- Clarify which headers are produced by Spring Security versus proxies/CDNs; include a network smoke test if production relies on proxies.
- For JWT/OAuth2/OIDC, keep CORS tests separate from tests verifying real tokens and login protocols.

**Conclusion:** a CORS and security-header test suite succeeds when **valid preflights are not forced to log in**, **out-of-policy preflights are denied**, and **actual requests still enforce authentication, authorization, and CSRF**. Alongside that, responses must carry the security headers designed for their environment — notably distinguishing explicitly configured CSP from default headers, and HTTPS HSTS from plain HTTP. Combining these checks in `spring-security-test` catches both cross-origin communication errors and security regressions that a standalone `200 OK` assertion would never reveal.
