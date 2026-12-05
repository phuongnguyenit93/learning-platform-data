# CORS Must Be Verified Together with the Actual Filter Order

> **Chapter:** CORS and Security Headers  
> **Module:** SPRING_SECURITY_TESTING — verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. Why Filter Order Determines CORS Results

A frontend at `https://app.example.vn` calls an API at `https://api.example.vn`. The browser sends an `OPTIONS` preflight request to ask whether the API permits the origin, method, and intended headers. Preflight requests normally do not carry the actual request's session cookie or bearer token.

If an authentication filter runs before CORS handling and rejects the request because the caller is not logged in, the browser receives `401 Unauthorized` before the API answers the CORS question. Developers often see a CORS message in the Console and try loosening the allowlist, when the real root cause is **the processing order in the filter chain**.

With Spring Security, CORS must be handled before filters that require authentication credentials. When configured properly:

- A valid preflight is handled at the CORS layer and typically terminates there; it does not require authentication and does not reach the business controller.
- An actual request from an allowed origin receives CORS headers and then continues through authentication, authorization, CSRF, and the remaining steps.
- An actual request may return `401` or `403` due to endpoint security, yet still include a valid `Access-Control-Allow-Origin` so the browser can read the error response.

In the **SPRING_SECURITY_TESTING** module, the goal is not merely asserting header values. You must verify that the request traversed **the right `SecurityFilterChain` or `SecurityWebFilterChain`**, that CORS is handled in the proper position, and that custom filters do not inadvertently block preflights.

After this lesson, you will be able to:

1. Describe the order among CORS, authentication, authorization, and CSRF in Servlet/Reactive.
2. Detect bugs caused by custom filters, multiple security chains, or duplicate CORS configurations.
3. Write MockMvc and WebTestClient tests that execute through the application's filter chain.
4. Classify `401`/`403` responses by where they originated instead of concluding every error is caused by CORS.

## 2. Distinguishing the HTTP Processing Layers

In a Servlet application, requests pass through the servlet container first before reaching Spring Security:

~~~text
Client / Browser
      |
      v
Servlet container filters
      |
      v
DelegatingFilterProxy
      |
      v
FilterChainProxy
      |
      +--> Select first SecurityFilterChain matching the request
              |
              +--> Security filters (CORS, CSRF, authentication, ...)
              |
              v
          DispatcherServlet
              |
              v
          Controller
~~~

`DelegatingFilterProxy` forwards the request to Spring Security's bean; `FilterChainProxy` selects the matching security chain. If multiple `SecurityFilterChain` beans exist, only the first chain whose matcher matches is applied to that request.

Inside a `SecurityFilterChain` with CORS integrated, the high-level flow is:

~~~text
CorsFilter
    |
    +-- Valid preflight --> write Access-Control-Allow-* --> terminate
    |
    +-- Invalid origin/method/header --> reject
    |
    +-- Valid actual request --> continue
                                  |
                                  v
                            CSRF filter (if applicable)
                                  |
                                  v
                            Authentication
                                  |
                                  v
                            Authorization
                                  |
                                  v
                            Controller
~~~

The exact order of other filters depends on configuration and Spring Security version; the diagram only highlights the core requirement: **CORS must precede authentication filters that could reject preflight**. Do not treat the diagram as an exhaustive list of every filter or the absolute position of each filter in every application.

In Reactive applications, requests traverse WebFlux's `WebFilter` chain and the reactive security chain. `ServerHttpSecurity.cors(...)` integrates CORS into `SecurityWebFilterChain` at the CORS position before the relevant authentication/authorization steps.

## 3. How Preflight and Actual Requests Affect the Filter Chain

### 3.1. Preflight

For example, the frontend wants to send a JSON POST with a CSRF token:

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example.vn
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-xsrf-token
~~~

The CORS filter checks:

- Is the origin in the allowlist?
- Is the actual request method `POST` permitted?
- Are the header names `content-type` and `x-xsrf-token` permitted?

If valid, the server returns `Access-Control-Allow-*` headers. Preflight is processed without requiring the actual request's session cookie, bearer token, or CSRF token. With `CorsFilter`/`CorsWebFilter`, preflight is handled in the filter and does not proceed to the controller.

### 3.2. Actual request

Only after preflight succeeds does the browser send the actual request:

~~~http
POST /api/orders HTTP/1.1
Origin: https://app.example.vn
Content-Type: application/json
X-XSRF-TOKEN: <csrf-token>
Cookie: SESSION=<session-id>
~~~

If the origin is valid, CORS processes the response headers and lets the request continue through the security filters. At this point:

- Authentication identifies the user from session/JWT or the configured mechanism.
- Authorization checks whether the user has permission to perform the action.
- CSRF verifies the token if the application uses cookies/sessions and requires CSRF protection.
- The controller runs only after all required steps approve.

**A successful preflight does not grant endpoint access.** It only permits the browser to send the actual request under CORS policy.

### 3.3. Why can a 401 still carry CORS headers?

An unauthenticated actual request with a valid origin may return:

~~~http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.vn
Vary: Origin
~~~

This is a good outcome in terms of ordering: CORS recognized the valid origin and let the request proceed; authentication subsequently rejected it for lacking an identity. JavaScript can read the 401 response if the other headers also permit it.

Conversely, if a preflight receives 401 and lacks `Access-Control-Allow-Origin`, check whether an authentication filter or custom filter ran before CORS, or whether the request entered a security chain without CORS configured.

## 4. Integrating CORS into Spring Security Servlet

### 4.1. Standard configuration via CorsConfigurationSource

For a Spring MVC and Spring Security application, declare a `CorsConfigurationSource` and enable `.cors(...)` in the security chain:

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
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.vn"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "Authorization", "X-XSRF-TOKEN"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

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
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

When a matching `CorsConfigurationSource` bean exists, `.cors(Customizer.withDefaults())` lets Spring Security use that CORS configuration. If the application has multiple configuration sources or multiple security chains, specify the corresponding source for each chain to avoid relying on unintended selection.

**Do not use `permitAll()` for OPTIONS as the sole fix for CORS.** An authorization rule can permit OPTIONS at the authorization layer, yet it does not generate `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, or `Access-Control-Allow-Headers`. CORS still needs to be configured and placed in the proper position.

### 4.2. Container CorsFilter vs. CORS in the security chain

Two deployment approaches are common:

1. Integrate CORS within Spring Security using `.cors(...)` and `CorsConfigurationSource`.
2. Register a `CorsFilter` at the servlet container level to run before `DelegatingFilterProxy`.

Both can work if organized deliberately. However, **do not accidentally register the same policy at multiple layers**. For example, declaring `CorsFilter` as a bean can cause Spring Boot to register it automatically as a servlet filter, while `.cors(...)` simultaneously creates a CORS filter inside `SecurityFilterChain`. Requests may then be processed twice, producing duplicate headers or order-dependent results.

If you choose CORS inside the security chain, you normally do not need a second container `CorsFilter`. If you must register a filter at the container level, verify its ordering so it runs before the security proxy and is not duplicated inside the chain.

### 4.3. Custom filters can block preflight

Suppose the application has a filter checking an API key or token before requests reach the controller. If that filter is placed before CORS and demands an authentication header on every request, preflight may be rejected because the browser has not sent the actual request's credentials.

For a filter inside `SecurityFilterChain`, you can place it after CORS when business logic allows:

~~~java
import org.springframework.web.filter.CorsFilter;

// After configuring http.cors(...)
http.addFilterAfter(apiAuditFilter, CorsFilter.class);
~~~

`addFilterAfter` is merely an example of relative positioning. Choose the position based on the filter's actual responsibility; an input-validation, rate-limiting, or IP-blocking filter may have different requirements. If a filter must run before CORS for architectural reasons, it must recognize preflights and not mistakenly require the actual request's credentials.

For servlet filters registered in the container, ordering is controlled by the container/Spring Boot filter registration mechanism, not `addFilterAfter` in `HttpSecurity`.

## 5. Multiple SecurityFilterChains: Verify the Right Chain Is Selected

An application may have multiple `SecurityFilterChain`s, for example:

- `/api/**` is an API authenticated with JWT.
- `/admin/**` is an administration portal using sessions.
- Remaining paths use another policy.

`FilterChainProxy` selects **the first chain matching the request**. If CORS is configured only on the `/api/**` chain, yet a preflight hits the admin chain or fallback chain, the result can be 401/403 without the expected CORS headers.

Example structure:

~~~java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http,
                             CorsConfigurationSource cors) throws Exception {
    return http
        .securityMatcher("/api/**")
        .cors(c -> c.configurationSource(cors))
        .authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
        .build();
}

@Bean
@Order(2)
SecurityFilterChain webChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(a -> a
            .requestMatchers("/admin/**").authenticated()
            .anyRequest().permitAll())
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

The example assumes JWT and form-login beans are already configured for the application. The API chain has its own CORS source; the web chain does not automatically inherit the API's CORS source. If a cross-origin frontend also needs to call `/admin/**`, configure CORS on that chain per its own policy.

When debugging, verify:

1. Which `securityMatcher` do the actual request path and method match?
2. Is an earlier chain matching more broadly and capturing the request?
3. Does the selected chain integrate CORS?
4. Has the CORS source registered a pattern for the right path?
5. Do an actual request and a preflight to the same path actually enter the same intended chain?

**Matcher bugs** are often hard to catch if you only test controllers. An integration test through the security chain provides stronger evidence.

## 6. Integrating CORS in Spring Security Reactive

With WebFlux, configure CORS via `ServerHttpSecurity` and the reactive `CorsConfigurationSource`:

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
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "Authorization", "X-XSRF-TOKEN"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http, CorsConfigurationSource cors) {
        return http
            .cors(c -> c.configurationSource(cors))
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/**").authenticated()
                .anyExchange().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

`ServerHttpSecurity.cors(...)` integrates CORS into the security web filter chain. A valid preflight is handled by CORS before authentication steps. A valid actual request continues through authentication and authorization.

A standalone `CorsWebFilter` can be used, but you must then manage its position in the WebFlux filter chain and avoid configuring another policy in `ServerHttpSecurity` at the same time. Do not register two `CorsWebFilter` instances handling the same request without clear justification and explicit control.

If there are multiple `SecurityWebFilterChain`s, inspect the order and matchers of each chain just as with Servlet. Configuring CORS on one chain does not automatically apply it to others.

## 7. MockMvc: Proving CORS Runs Before Authentication

### 7.1. Creating an unauthenticated preflight

The most important test: a valid preflight **without authentication** must still be processed and return CORS headers. Use `@SpringBootTest` and `@AutoConfigureMockMvc` so requests traverse the application's filters:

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
import static org.springframework.security.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletCorsOrderTests {

    private static final String ORIGIN = "https://app.example.vn";

    @Autowired
    MockMvc mvc;

    @Test
    void preflightDuocXuLyTruocAuthentication() throws Exception {
        mvc.perform(options("/api/orders")
                .header(HttpHeaders.ORIGIN, ORIGIN)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "content-type,x-xsrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_METHODS,
                containsString("POST")))
            .andExpect(header().exists(
                HttpHeaders.ACCESS_CONTROL_ALLOW_HEADERS));
    }
}
~~~

The test does not use `@WithMockUser`, sends no cookie, and sends no bearer token. If preflight only succeeds when `@WithMockUser` is added, check whether the CORS filter runs before authentication and whether a custom filter is blocking requests before CORS.

### 7.2. Unauthenticated actual request still carries CORS headers

~~~java
@Test
void actualRequestChuaDangNhapBi401NhungCorsDaXuLy() throws Exception {
    mvc.perform(get("/api/orders")
            .header(HttpHeaders.ORIGIN, "https://app.example.vn"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
            "https://app.example.vn"));
}
~~~

This test belongs in the same test class or a class with the required imports and beans. The `401` expectation assumes the application uses HTTP Basic or an entry point returning 401; form login may redirect. What must be verified is that the response for a request from an allowed origin still carries CORS headers even when authentication rejects it.

### 7.3. Authenticated actual request traverses the entire chain

~~~java
@Test
@WithMockUser(username = "learner")
void actualRequestDaXacThucDuocXuLy() throws Exception {
    mvc.perform(get("/api/orders")
            .header(HttpHeaders.ORIGIN, "https://app.example.vn"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
            "https://app.example.vn"));
}
~~~

`@WithMockUser` creates a `SecurityContext` for the test. It does not verify network tokens or real session cookies, yet confirms that after the CORS step the request can proceed when the security context is valid.

### 7.4. Do not bypass filters when creating MockMvc

The tests above assume MockMvc is built from the application context and includes the application's filters. If using `MockMvcBuilders.standaloneSetup(...)`, you must explicitly add the required filters or security configuration; otherwise, tests may invoke the controller without running Spring Security.

`@AutoConfigureMockMvc` by default registers servlet filters present in the application context. Do not set `addFilters = false` on tests meant to prove filter ordering. When testing minimal setups, verify the filter chain is attached to MockMvc before drawing conclusions.

## 8. WebTestClient: Proving CORS Order in WebFlux

With WebFlux, test using `@SpringBootTest` and `@AutoConfigureWebTestClient` to call the application through the configured WebTestClient:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCorsOrderTests {

    @Autowired
    WebTestClient client;

    @Test
    void preflightKhongCanAuthentication() {
        client.options().uri("/api/orders")
            .header(HttpHeaders.ORIGIN, "https://app.example.vn")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                "content-type,x-xsrf-token")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://app.example.vn")
            .expectHeader().exists(
                HttpHeaders.ACCESS_CONTROL_ALLOW_METHODS);
    }

    @Test
    void actualRequestChuaDangNhapVanCoCorsHeader() {
        client.get().uri("/api/orders")
            .header(HttpHeaders.ORIGIN, "https://app.example.vn")
            .exchange()
            .expectStatus().isUnauthorized()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://app.example.vn");
    }
}
~~~

The `401` expectation assumes HTTP Basic or an entry point returning 401. If using form login or a custom entry point, adjust the status to match the authentication contract while still asserting CORS headers for the allowed origin.

If constructing WebTestClient manually with `bindToApplicationContext`, apply the corresponding Spring Security Test configurer, such as `SecurityMockServerConfigurers.springSecurity()`. Do not use a client bound only to a controller and infer that the security web filter chain ran.

## 9. Checking Custom Filters and Actual Ordering

### 9.1. Identifying which filter rejected a request

When a preflight returns 401/403, do not rush to edit the allowlist. Pinpoint where the request stopped:

- Did the CORS filter receive the request?
- Did the request match the intended `SecurityFilterChain`/`SecurityWebFilterChain`?
- Is a custom API key/JWT filter running before CORS?
- Is a servlet container filter or gateway rejecting before `DelegatingFilterProxy`?
- Is a second CORS filter overwriting or rejecting the response?

In development/test environments, you can enable detailed Spring Security logging:

~~~properties
logging.level.org.springframework.security=TRACE
~~~

TRACE logs can contain extensive details about the filter chain and security decisions. Enable them only in controlled environments and avoid saving sensitive information into shared logs. Setting debugger breakpoints in custom filters and the CORS processor also helps determine the actual order.

### 9.2. Distinguishing symptoms

| Symptom | Possibilities to check |
| --- | --- |
| Preflight returns 401, no ACAO | Authentication/custom filter ran before CORS; request picked the wrong chain; CORS not integrated |
| Preflight returns 403, no ACAO | CORS rejected origin/method/header; or another filter/gateway rejected before CORS |
| Preflight returns 200, actual request not sent | Allow-Origin/Methods/Headers/Credentials missing or wrong; browser policy |
| Preflight 200, actual returns 401 with ACAO | CORS ran; authentication rejected the actual request |
| Preflight 200, actual returns 403 with ACAO | Check authorization, CSRF, or application logic |
| OPTIONS has permitAll yet lacks ACAO | Authorization opened up without configuring CORS |
| One path has CORS headers, another does not | Paths select different chains or CORS mapping does not match |
| Response has two ACAO headers or combined values | Multiple layers are emitting CORS headers |
| MockMvc test passes yet browser fails | Test bypassed proper filters, cookie/browser policy, proxy, or cache |

Status alone does not identify which filter rejected a request. Inspect response headers, filter chain logs, and request matchers together.

### 9.3. CORS at the gateway vs. CORS in the application

Some architectures place an API gateway/reverse proxy in front of Spring. The gateway may answer preflights itself, inject CORS headers, or reject requests before they reach the application. In this case:

- MockMvc/WebTestClient tests in the application verify Spring's policy.
- Tests through the gateway URL verify end-to-end route behavior.
- Avoid letting both the gateway and the application emit two conflicting sets of `Access-Control-Allow-Origin`.
- If the gateway terminates preflight, `OPTIONS` requests may never reach Spring; do not expect breakpoints in the application to be hit.

Determine **which component owns the CORS policy** in each environment and verify the final response received by the browser.

## 10. Integration Test Table by Filter Order

| Case ID | Request | Identity state | Expectation | Meaning |
| --- | --- | --- | --- | --- |
| ORDER-01 | Preflight valid origin/method/headers | Unauthenticated | 200/204 + matching Allow-* | CORS runs before authentication |
| ORDER-02 | Preflight forbidden origin | Unauthenticated | Rejected, no ACAO | CORS policy denies |
| ORDER-03 | Actual GET valid origin | Unauthenticated | 401 (per entry point) + ACAO | CORS before authentication |
| ORDER-04 | Actual GET valid origin | Authenticated | 200 + ACAO | Request traverses security chain |
| ORDER-05 | Actual GET valid origin | Authenticated, lacks authority | 403 + ACAO | Authorization denies after CORS |
| ORDER-06 | Actual POST valid origin | Authenticated, lacks CSRF | 403 + ACAO (if CSRF caused it) | CSRF still enforced |
| ORDER-07 | Preflight to path on another chain | Unauthenticated | Per corresponding chain's policy | Verifies matcher/chain |
| ORDER-08 | Preflight with custom filter enabled | Unauthenticated | Still handled by CORS | Detects custom filters blocking early |
| ORDER-09 | Response via gateway | Per request | Single, consistent CORS headers | End-to-end verification |

The statuses in the table reflect expectations for the sample configuration; an application may have entry points, exception handlers, or a gateway returning different statuses. Document the system's response contract explicitly.

## 11. Common Configuration Mistakes

**Allowing OPTIONS solely via an authorization rule.** `permitAll()` does not generate CORS headers. You must configure the CORS source and filter ordering.

**Placing a custom authentication filter before CORS.** The filter may demand a token on preflight. Consider moving the filter after CORS or adjusting its logic not to require credentials on preflight.

**Configuring CORS on a chain that is not selected.** `securityMatcher` and `@Order` determine the active chain. Check actual paths and chain ordering.

**Registering CorsFilter twice.** One filter at the container level and another in the security chain can produce duplicate headers or unpredictable behavior. Pick one deliberate integration approach.

**Testing only the controller.** `standaloneSetup` or direct controller invocation tests do not prove CORS/security filters ran. Use integration tests through the application context or attach filters explicitly.

**Assuming 401 is a CORS error.** If a 401 actual response still carries the right ACAO, CORS already permitted the origin; authentication is what rejected it.

**Assuming a successful preflight means the endpoint is secure.** Actual requests must still pass authentication, authorization, CSRF, and business validation.

## 12. Practice and Completion Criteria

A Spring Security API has frontend `https://app.example.vn`, endpoint `/api/orders`, and a custom filter checking an API key. Perform the following:

1. Configure CORS with `CorsConfigurationSource` and integrate `.cors(...)` into the right security chain.
2. Write a valid preflight test without `@WithMockUser`, cookies, or bearer tokens. Assert status and `Access-Control-Allow-*`.
3. Write preflight tests for a wrong origin and a wrong method/header. Assert rejection and no `Access-Control-Allow-Origin` granted.
4. Write a test for an unauthenticated actual GET with a valid origin. Assert authentication rejects it while the response still contains CORS headers.
5. Write a test for an actual request with a mocked identity to prove the request continues through authorization.
6. Place the API key filter in the right position; re-run preflight to ensure it does not demand the actual request's credentials.
7. If there are multiple security chains, verify the request matchers and CORS policies of each relevant chain.
8. Run the equivalent on WebFlux using `WebTestClient` if the application is Reactive.
9. Check logs/debugger to confirm the selected filter chain and actual execution order.
10. If there is a gateway, check both the application's response and the end-of-route response.

You are done when you have proven that **preflight is handled by CORS before authentication**, actual requests proceed through the security filters in the proper order, and custom filters, multiple chains, or gateways do not distort the outcome.

**Key point to remember:** CORS is part of the HTTP processing chain. An accurate allowlist is still insufficient if an authentication filter blocks preflight before CORS executes. Spring Security testing must pass through the real filter chain to prove both CORS placement and the authentication, authorization, and CSRF outcomes of actual requests.
