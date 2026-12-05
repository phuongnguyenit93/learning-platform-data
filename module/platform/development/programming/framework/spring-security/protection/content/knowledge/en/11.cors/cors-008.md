# CorsFilter and Integrating Spring MVC Configuration

## 1. Why must CorsFilter and Spring MVC work together?

A Spring Boot application uses Spring MVC to expose a REST API at `https://api.example.com` and Spring Security for authentication and authorization. A frontend at `https://app.example.com` runs:

~~~javascript
await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": "<csrf-token>"
  },
  body: JSON.stringify({ productId: 42 })
});
~~~

The browser usually sends an **OPTIONS preflight** before `POST` because `Content-Type: application/json` is not CORS-safelisted and `X-CSRF-TOKEN` is a custom header. The preflight does not carry the actual request's session cookie. If Spring Security demands authentication before CORS is handled, the preflight can receive 401 or 403 and the browser will not send `POST`.

The design question arises: **Who defines the CORS rules, and which layer applies them before authentication?**

Spring provides two related levels of mechanisms:

- **Spring MVC** allows declaring CORS at the controller level or application-wide via `@CrossOrigin` and `WebMvcConfigurer#addCorsMappings`.
- **CorsFilter** handles CORS at the Servlet Filter layer using a `CorsConfigurationSource` to supply the policy for each request. Spring Security also integrates CORS inside the security filter chain via `HttpSecurity.cors(...)`.

This lesson falls under **SPRING_SECURITY_HTTP_PROTECTION**, where CORS works alongside CSRF, security headers, CSP, HSTS, HTTP firewall, sessions, and authorization. The focus is on **Servlet and Spring MVC**, while contrasting the equivalent approach on **Reactive/WebFlux**.

### Learning Objectives

After reading, you will be able to:

1. Describe the roles of `CorsFilter`, `CorsConfigurationSource`, `CorsConfiguration`, and the CORS processor.
2. Distinguish declaring CORS in Spring MVC from handling CORS in a Servlet Filter.
3. Configure `http.cors(Customizer.withDefaults())` so Spring Security uses MVC's policy when eligible.
4. Know when to supply a dedicated `CorsConfigurationSource` and when a standalone `CorsFilter` should be registered.
5. Explain bugs caused by filter ordering, multiple `SecurityFilterChain` beans, and MVC plus gateway both configuring CORS.
6. Test preflight, actual responses, cookies, read permissions, and conflicts with authentication/CSRF.

## 2. Two processing layers and the preflight flow

In a Servlet application, a request passes through the **Servlet Filter chain** before reaching `DispatcherServlet` and Spring MVC controllers. Spring Security integrates via a filter chain; authentication/authorization filters can reject a request before any controller is invoked.

If `@CrossOrigin` is declared only on a controller without proper CORS integration ordering in Security, MVC configuration may **fail to save a preflight** that was already blocked prior to `DispatcherServlet`.

~~~mermaid
flowchart TD
    A["Browser sends OPTIONS preflight"] --> B["Servlet filter chain"]
    B --> C["CORS integrated before authentication"]
    C --> D["Read policy: CorsConfigurationSource or MVC"]
    D --> E{"Origin/method/headers valid?"}
    E -- "No" --> F["Reject preflight"]
    E -- "Yes" --> G["Return CORS response, end preflight"]
    G --> H["Browser sends actual request"]
    H --> I["CORS handles actual request"]
    I --> J["Spring Security checks auth, permissions, CSRF"]
    J --> K["DispatcherServlet / Controller"]
~~~

This is the **intended logical order** for CORS requests in Spring Security; an application may also include proxies, firewalls, custom filters, or multiple security chains.

Two distinct cases:

- **Preflight:** the browser sends `OPTIONS` with `Origin`, `Access-Control-Request-Method`, and possibly `Access-Control-Request-Headers`. When CORS succeeds, the CORS handler can respond immediately without reaching the controller and without requiring a login session.
- **Actual request:** processed by CORS to attach headers and satisfy read permissions; business handling must still pass authentication, authorization, CSRF, and application rules.

CORS is a browser mechanism controlling **cross-origin response read permissions**. Certain actual requests still reach the server even if the browser blocks reading the response. Therefore, CORS is not a firewall for all HTTP clients and cannot replace CSRF.

## 3. What does CorsFilter actually do?

The `org.springframework.web.filter.CorsFilter` class is a Spring Web Servlet Filter. It uses:

- `CorsConfigurationSource` to **obtain the CORS policy** for a request.
- `CorsProcessor` to **validate the request**, apply CORS response headers, and decide whether to continue the filter chain.

Related classes:

| Component | Responsibility | Example |
| --- | --- | --- |
| `CorsConfiguration` | Describes allowed origins, methods, headers, credentials, and cache duration | Allow `https://app.example.com` to use `POST` |
| `CorsConfigurationSource` | Returns a `CorsConfiguration` for a request | Select policy by URL |
| `UrlBasedCorsConfigurationSource` | Path-based source implementation | `/api/**`, `/admin/**` |
| `CorsProcessor` | Compares `Origin`, method, and request headers; writes CORS response headers | `DefaultCorsProcessor` |
| `CorsFilter` | Applies the processor inside the Servlet Filter chain | Handles `OPTIONS` before controller |
| `HttpSecurity.cors(...)` | Integrates CORS handling into Spring Security | Ensures preflight runs early enough |

### 3.1. Preflight is not an ordinary HTTP OPTIONS

A valid CORS preflight requires specific request headers, for example:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type, x-csrf-token
~~~

The server may respond:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

The CORS handler replies to a valid preflight and does not forward it to regular business processing. If the origin, method, or headers are disallowed, preflight may return `403 Invalid CORS request` with the default processor; proxies or custom filters can alter the response.

An `OPTIONS` request **without** `Origin` and `Access-Control-Request-Method` is not necessarily a CORS preflight. Ordinary OPTIONS endpoints may be handled by other HTTP mechanisms.

### 3.2. How does the actual request proceed?

After preflight, the browser sends the actual `POST`:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: SESSION=<session-id-if-allowed>
Content-Type: application/json
X-CSRF-TOKEN: <csrf-token>

{"productId":42}
~~~

For an actual request with valid CORS permissions, `CorsFilter`/CORS integration adds the corresponding headers and lets the request continue to subsequent stages. Spring Security may still return `401`, `403`, or another status for missing login, insufficient permissions, invalid CSRF token, or endpoint errors.

If the actual response includes valid CORS headers, JavaScript can read status 401/403 and handle it. If error responses lack CORS headers, the frontend may only observe a CORS error even when the root cause is authentication/CSRF.

## 4. Configuring CORS directly in Spring MVC

Spring MVC can store CORS policies at the **handler** level or in **global** configuration. This feels natural when an API already uses `@RestController` and `@RequestMapping`.

### 4.1. Global configuration via WebMvcConfigurer

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class MvcCorsConfiguration implements WebMvcConfigurer {

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("https://app.example.com")
            .allowedMethods("GET", "POST", "PUT")
            .allowedHeaders(
                "Authorization",
                "Content-Type",
                "X-CSRF-TOKEN"
            )
            .exposedHeaders("X-Request-Id")
            .allowCredentials(true)
            .maxAge(600);

        registry.addMapping("/admin/**")
            .allowedOrigins("https://admin.example.com")
            .allowedMethods("GET", "POST")
            .allowedHeaders("Authorization", "Content-Type")
            .allowCredentials(true);
    }
}
~~~

Looking at this configuration:

- `addMapping("/api/**")` selects the **API path**, not the frontend origin.
- `allowedOrigins` lists source origins permitted by the browser to read responses.
- `allowedMethods` and `allowedHeaders` declare preflight permissions.
- `exposedHeaders` specifies custom response headers JavaScript is allowed to read.
- `allowCredentials(true)` enables returning `Access-Control-Allow-Credentials: true` when applicable, requiring specific origins or safe patterns.
- `maxAge(600)` allows caching preflight results within browser limits.

This is a **CORS policy**; it says nothing about which user may `PUT`, who can log in, or which `SameSite` attribute cookies carry. Those decisions belong to Spring Security and the session/cookie mechanisms.

### 4.2. Local configuration via @CrossOrigin

On a specific controller:

~~~java
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/catalog")
@CrossOrigin(
    origins = "https://app.example.com",
    methods = {org.springframework.web.bind.annotation.RequestMethod.GET}
)
class CatalogController {

    @GetMapping
    String catalog() {
        return "public-catalog";
    }
}
~~~

`@CrossOrigin` can be placed at the class or method level. When both global MVC CORS and `@CrossOrigin` apply to a handler, configurations can **combine** according to Spring MVC rules: list attributes may be merged, while certain single-value attributes take precedence locally.

For example, do not assume adding `@CrossOrigin(origins = "https://admin.example.com")` on a method always **narrows** the origins allowed by global `/api/**`. Test the effective origin set; combining list configurations can make the allowed origin set **broader than expected**.

### 4.3. MVC is not the sole source of security decisions

A controller with `@CrossOrigin` does not create sessions or let clients bypass CSRF. Similarly, enabling MVC CORS in `WebMvcConfigurer` does not guarantee preflights reach MVC if security filters block them beforehand.

To integrate properly with Spring Security Servlet, perform the step in the next section.

## 5. Integrating Spring MVC CORS into Spring Security

When an application uses Spring MVC and policies are declared via `WebMvcConfigurer` or `@CrossOrigin`, provided Spring Security **is not supplied a separate `CorsConfigurationSource`**, Spring Security can use MVC's CORS configuration.

Typical Security configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers("/api/**", "/admin/**").authenticated()
                .anyRequest().denyAll())
            .build();
    }
}
~~~

Here `http.cors(Customizer.withDefaults())` **enables CORS integration in Spring Security**. When Spring MVC is present and no standalone `CorsConfigurationSource` is supplied, Spring Security can use the CORS policies known to MVC to check preflights early.

That is why the `WebMvcConfigurer` configuration from section 4 can be reused without registering an extra `@Bean CorsFilter`.

> **There is no need to add a standalone Servlet `CorsFilter` when Spring Security's CORS integration already handles the same policy in the proper order.** Registering an extra filter can cause CORS to be processed at multiple layers for the same request, making troubleshooting difficult when policies differ.

Logical steps:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant SC as Spring Security CORS integration
    participant MVC as Spring MVC CORS configuration
    participant A as Authentication / CSRF
    participant C as Controller

    B->>SC: OPTIONS /api/orders
    SC->>MVC: Get CorsConfiguration by handler/path
    MVC-->>SC: Allowed origins/methods/headers
    SC-->>B: Valid preflight response
    B->>SC: Actual POST /api/orders
    SC->>MVC: Get matching CORS configuration
    MVC-->>SC: CorsConfiguration
    SC->>A: Forward actual request
    A->>C: Only if auth/CSRF/permissions succeed
    C-->>B: Actual response with CORS headers
~~~

The diagram depicts the general coordination, not necessarily every exact internal method call across all Spring versions.

### 5.1. When Spring Security cannot automatically find a suitable MVC source

If the application does not use Spring MVC, defines multiple `CorsConfigurationSource` beans, or configures multiple security chains, do not assume `http.cors(withDefaults())` always picks the intended source.

When you need to specify the policy explicitly, use:

~~~java
http.cors(cors -> cors.configurationSource(myCorsConfigurationSource));
~~~

Explicit configuration helps readers and testers know exactly which `CorsConfigurationSource` is bound to the chain.

### 5.2. Do not confuse permitAll on OPTIONS with CORS

Some try fixing a 401 preflight error with:

~~~java
.requestMatchers(org.springframework.http.HttpMethod.OPTIONS, "/**")
.permitAll()
~~~

This only tells authorization that OPTIONS requests are allowed through; it does **not** generate `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, or `Access-Control-Allow-Headers`. The browser still rejects responses missing CORS permissions.

The proper solution is configuring CORS into the pipeline so preflights are handled using the intended `Origin`, method, and headers; authentication/authorization continues protecting actual requests.

## 6. Configuring a dedicated CORS source when not using MVC as the primary source

A system may need a centralized CORS source independent of controller annotations, such as having multiple API paths or multiple security chains with explicit requirements. In that case, use `UrlBasedCorsConfigurationSource` and pass it to `HttpSecurity`.

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ExplicitCorsSecurityConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration api = new CorsConfiguration();
        api.setAllowedOrigins(List.of("https://app.example.com"));
        api.setAllowedMethods(List.of("GET", "POST", "PUT"));
        api.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"
        ));
        api.setExposedHeaders(List.of("X-Request-Id"));
        api.setAllowCredentials(true);
        api.setMaxAge(600L);

        CorsConfiguration admin = new CorsConfiguration();
        admin.setAllowedOrigins(List.of("https://admin.example.com"));
        admin.setAllowedMethods(List.of("GET", "POST"));
        admin.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        admin.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", api);
        source.registerCorsConfiguration("/admin/**", admin);
        return source;
    }

    @Bean
    SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        CorsConfigurationSource corsConfigurationSource
    ) throws Exception {
        return http
            .cors(cors -> cors.configurationSource(corsConfigurationSource))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers("/api/**", "/admin/**").authenticated()
                .anyRequest().denyAll())
            .build();
    }
}
~~~

In this configuration, the **explicit source** is the CORS source wired into Spring Security. Do not add a global MVC configuration with a conflicting policy unless you fully understand how they interact, as teams can mistakenly think both "co-decide" allowed origins.

Principles:

- `registerCorsConfiguration("/api/**", api)` matches **API URL paths**.
- `api.setAllowedOrigins(...)` matches **frontend origins**.
- `http.cors(...)` integrates CORS handling into the security chain.
- `CorsConfigurationSource` **does not perform authentication**; actual requests still go through Security rules.
- Different origin policies for `/api/**` and `/admin/**` must be tested separately.

### 6.1. Why is a `CorsFilter` bean not always needed?

If Spring Security has already attached CORS handling to the security chain via `http.cors(...)` and `CorsConfigurationSource`, declaring an additional `@Bean CorsFilter` can cause a filter to be registered independently by the servlet container or picked up by Security configuration mechanisms, making the flow harder to trace.

Never create two handlers for the same paths without clearly defining **ordering and policy source**. In a standard system, choose one consistent integration approach:

- **MVC CORS + `http.cors(...)`** when policies are managed in MVC.
- **Explicit `CorsConfigurationSource` + `http.cors(...)`** when you want policies managed in Security.
- **Standalone Servlet `CorsFilter` registration** when there is a specific requirement to handle CORS at an application-wide filter outside the options above and filter ordering is controlled.

## 7. When should a standalone Servlet CorsFilter be registered?

A standalone `CorsFilter` is useful when an application needs CORS **before all Servlet processing logic** or does not use MVC configuration as its policy source. In Spring Boot, if you take this route, you must understand Servlet filter registration order relative to Spring Security and other filters.

Example illustrating **an alternative option** to `http.cors(...)` integration (do not apply the same CORS policy in both places simultaneously):

~~~java
import java.util.List;

import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.filter.CorsFilter;

@Configuration
class EarlyCorsFilterConfiguration {

    @Bean
    FilterRegistrationBean<CorsFilter> corsFilterRegistration() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type"
        ));

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);

        FilterRegistrationBean<CorsFilter> registration =
            new FilterRegistrationBean<>(new CorsFilter(source));
        registration.setOrder(Ordered.HIGHEST_PRECEDENCE);
        return registration;
    }
}
~~~

This code illustrates registering a Servlet Filter ahead of filters with numerically higher order values. Verify actual ordering inside your application, where Spring Security configuration may have its own registration order and external proxies/filters may exist. Never copy `Ordered.HIGHEST_PRECEDENCE` blindly across filters, as it can alter interactions with other components.

**Do not register a standalone CORS filter just to work around an error without identifying which layer is currently handling CORS.** If the security chain already uses `http.cors(...)` and MVC also enables CORS, consolidate rather than stacking another layer.

In addition, this snippet does not configure cookie-session credentials. If requests require `credentials: "include"`, use specific origins and `cors.setAllowCredentials(true)`, along with proper cookie, session, and CSRF policies.

## 8. Conflicts between Spring MVC and Spring Security

### 8.1. A controller has @CrossOrigin yet preflight still returns 401

Scenario:

~~~java
@RestController
@RequestMapping("/api/orders")
@CrossOrigin(origins = "https://app.example.com")
class OrderController {
    // ...
}
~~~

An `OPTIONS` request with a valid `Origin` receives `401 Unauthorized` before reaching the controller. The likely cause to investigate is that a Security filter required authentication before CORS ran. This happens even though the annotation on the controller looks right.

Solution: enable `http.cors(Customizer.withDefaults())` so Spring Security uses the MVC configuration when eligible, or specify a matching `CorsConfigurationSource`. Then verify `OPTIONS` receives CORS headers before authentication while the actual request remains protected.

### 8.2. Global MVC CORS exists yet the security chain uses a different source

If an explicit `CorsConfigurationSource` bean exists, Spring Security's CORS handler may use that bean instead of the MVC policy. When the configurations differ, the frontend may receive responses contrary to what the author of `WebMvcConfigurer` expected.

To diagnose:

1. Identify which security chain handles the request.
2. Check whether that chain uses `http.cors(...)` defaults or an explicit `configurationSource(...)`.
3. Check whether a `CorsFilter` bean or standalone CORS servlet filter is registered.
4. Inspect MVC `@CrossOrigin` / `addCorsMappings` and check whether a gateway injects extra headers.
5. Inspect the **final actual response** in the browser.

### 8.3. Global policy and @CrossOrigin combine unexpectedly

When global MVC allows `https://app.example.com` and a controller annotation allows `https://preview.example.com`, list merging can open the preview origin as well. If preview hosts untrusted code while the API returns session data, this is a significant change to response read permissions.

Write tests for both allowed and disallowed origins, especially when using `allowCredentials(true)`. Never rely on an assumption that "a method annotation always overrides global" when assessing trust scope.

### 8.4. Multiple SecurityFilterChain beans

An application may use separate chains for `/api/**` and `/admin/**`:

~~~java
@Bean
@org.springframework.core.annotation.Order(1)
SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/admin/**")
        .cors(cors -> cors.configurationSource(adminCorsSource()))
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .build();
}
~~~

This snippet illustrates the idea; a real application also needs the source, other chains, and authentication. Crucial point: **the `SecurityFilterChain` matching the request must have appropriate CORS integration**. Another chain enabling `cors()` does not guarantee the chain receiving admin OPTIONS applies that policy.

If multiple `CorsConfigurationSource` beans exist, explicit configuration per chain reduces ambiguity. Never assume Spring picks the right source based solely on bean names.

### 8.5. Gateways, proxies, CDNs, and duplicate headers

A proxy may answer OPTIONS itself or append `Access-Control-Allow-Origin` to responses. If both Spring Security and the gateway handle CORS with differing policies, the browser may see:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Origin: https://admin.example.com
~~~

Or values concatenated into a list. That is not a valid `Access-Control-Allow-Origin` response for granting multiple origins. Clearly designate which layer owns CORS and verify the final external output.

Likewise, a gateway might rewrite `/backend/api/orders` to `/api/orders` or vice versa. `CorsConfigurationSource` matches the path the application actually receives, so check routing after rewrites.

## 9. Comparison with Reactive / Spring WebFlux

`org.springframework.web.filter.CorsFilter` is a **Servlet Filter**. Do not use this filter directly inside WebFlux's `SecurityWebFilterChain`.

On the Reactive side, the equivalents are:

- `org.springframework.web.cors.reactive.CorsWebFilter`.
- `org.springframework.web.cors.reactive.CorsConfigurationSource`.
- `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource`.
- CORS configuration on WebFlux handlers, such as `WebFluxConfigurer#addCorsMappings`.
- Integration via `ServerHttpSecurity.cors(...)` in Spring Security WebFlux.

Example focusing on integrating CORS directly inside the Reactive security chain:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveCorsSecurityConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"
        ));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);

        return http
            .cors(spec -> spec.configurationSource(source))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .build();
    }
}
~~~

If using a standalone `CorsWebFilter`, ensure proper ordering relative to reactive security and prevent other CORS components from also modifying response headers. WebFlux also has `@CrossOrigin`, but the backing source/filter types are reactive.

In both stacks, preflights typically lack the actual request's authentication info. CORS must be processed before authentication steps that block OPTIONS; actual requests continue through authentication, authorization, and CSRF as needed.

## 10. Servlet integration testing with MockMvc

With a Spring Boot application using `WebMvcConfigurer` from section 4 and `http.cors(...)` from section 5, an integration test verifies that CORS runs before authentication.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class MvcCorsAndSecurityIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void preflightSucceedsWithoutSessionCookie() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://app.example.com")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin", "https://app.example.com"))
            .andExpect(header().string(
                "Access-Control-Allow-Credentials", "true"));
    }

    @Test
    void preflightRejectsUntrustedOrigin() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://evil.example.org")
                .header("Access-Control-Request-Method", "POST"))
            .andExpect(status().isForbidden());
    }

    @Test
    void apiOriginCannotUseAdminPolicy() throws Exception {
        mvc.perform(options("/admin/reports")
                .header("Origin", "https://app.example.com")
                .header("Access-Control-Request-Method", "POST"))
            .andExpect(status().isForbidden());
    }
}
~~~

This is an example test **not yet run against a concrete Spring project**. It assumes the necessary test dependencies, Spring Security/MVC configuration, matching routes, and default CORS processor behavior. If a disallowed request exhibits a different status due to custom filters/gateways, adjust assertions to verify the real security outcome.

In production implementations, add tests for **actual responses** on matching endpoints: a 401/403 caused by authentication or CSRF must still include CORS headers if the frontend needs to read the status. Separately verify that the request is actually denied authorization even when its origin is granted CORS.

In WebFlux, use `WebTestClient` to send OPTIONS with the same headers and assert the `SecurityWebFilterChain` response.

## 11. Diagnosing in DevTools and curl

### 11.1. Testing preflight with curl

Using the example hostnames, simulate a preflight:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

If configured properly, the response typically includes the appropriate `Access-Control-Allow-Origin`, `Allow-Methods`, `Allow-Headers`, and `Allow-Credentials`.

Test an unfamiliar origin:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://evil.example.org" \
  -H "Access-Control-Request-Method: POST"
~~~

Then test a valid origin with a disallowed method:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: DELETE"
~~~

`curl` reveals the HTTP response but **does not enforce CORS/SOP like a browser**. Therefore, always verify with `fetch` from the exact frontend origin. On older PowerShell, use `curl.exe` to avoid the `Invoke-WebRequest` alias for `curl`.

### 11.2. Diagnostic matrix

| Symptom | Cause to verify | Inspection step |
| --- | --- | --- |
| `OPTIONS` returns 401 before controller | CORS does not run before authentication | Check `http.cors(...)` and the chain matching the request |
| `OPTIONS` returns 403 despite valid origin | Method/header disallowed, path mismatch, or another policy | Compare preflight request and CORS response |
| `@CrossOrigin` exists yet browser still reports CORS | Security blocks before MVC or MVC policy is not integrated | Inspect Security CORS integration and filter ordering |
| Changing MVC `addCorsMappings` has no effect | Security uses a separate `CorsConfigurationSource` | Check active beans/sources/chains |
| Response has two `Allow-Origin` values | Multiple filters, MVC, or gateway all inject it | Compare responses at each layer |
| Only admin routes fail | `/admin/**` policy does not match or origin is disallowed | Inspect path and admin-specific policy |
| Only JSON POST fails, GET works | Preflight lacks `Allow-Headers` or `Allow-Methods` | Inspect OPTIONS request/response |
| Actual PUT/POST gets 403 | Invalid CSRF token, missing permissions, or authentication | Inspect server logs and actual response |
| Cookies not sent | Fetch credentials mode, SameSite/Secure/Domain/Path, or cookie policy | Inspect Request Headers and Cookies tab |
| Spring works yet proxy fails | Proxy blocks OPTIONS, rewrites path, or alters CORS headers | Compare before and after the gateway |
| Intermittent CORS failures | Cache lacks `Vary: Origin`, preflight cache, differing backend policies | Inspect cache, responses, and instance configs |

### 11.3. Practical observation workflow

1. Open DevTools → Network, locate the relevant OPTIONS and actual requests.
2. Record the frontend origin, backend path, HTTP method, and request headers.
3. Inspect `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers` on the preflight.
4. Compare CORS response headers against the MVC policy or `CorsConfigurationSource` actually used by the security chain.
5. Check whether the actual request is sent; if so, inspect authentication, CSRF, and its response headers.
6. Inspect the gateway layer, filter registrations, and duplicate header injection.
7. If using cookies, verify `credentials` and cookie policies separately; do not look solely at `Access-Control-Allow-Credentials`.

Never use `fetch(..., { mode: "no-cors" })` to bypass errors; an opaque response does not let JavaScript read JSON as required by the application.

## 12. HTTP protection does not stop at CorsFilter

CORS is one part of multiple defense layers:

| Layer | Role |
| --- | --- |
| CorsFilter / MVC CORS | Evaluates browser permissions to read cross-origin responses and preflights |
| Authentication | Verifies who the user/client is |
| Authorization | Checks permission to access endpoints, operations, and data |
| CSRF protection | Blocks unintended state-changing actions in CSRF-vulnerable authentication models |
| Session/cookie security | Governs sessions, `HttpOnly`/`Secure`/`SameSite` cookies, and session lifecycle |
| CSP | Restricts resource sources and where scripts may connect, such as `connect-src` |
| HSTS/TLS | Protects HTTPS transport and reduces downgrade risk |
| HTTP firewall | Handles malformed/dangerous HTTP request forms before authorization |

For instance, a `POST` request may not require a preflight when using a safelisted form content type, even when sent cross-site. JavaScript on an unfamiliar site being unable to read the response **does not stop the backend from executing the change**. Cookie-authenticated applications still require proper CSRF protection design.

An overly broad CORS allowlist combined with `allowCredentials(true)` can allow JavaScript from untrusted sites to read a logged-in user's data when cookies are sent. Therefore, never enable `Access-Control-Allow-Origin: *` or reflect every `Origin` as a "quick fix" for frontend errors.

## 13. Deployment checklist

- [ ] Clearly choose **MVC CORS + Security integration** or **explicit CORS source + Security integration**; know exactly which filter handles it.
- [ ] Register a standalone `CorsFilter` only when there is a clear need and filter ordering is controlled.
- [ ] Confirm every relevant `SecurityFilterChain` has the appropriate CORS policy; do not assume chains share configuration automatically.
- [ ] Do not confuse `/api/**` path patterns with frontend origin patterns.
- [ ] Maintain an explicit allowlist of origins, methods, and request headers actually needed; evaluate credentials per application model.
- [ ] Valid `OPTIONS` preflights pass before authentication and receive proper CORS headers.
- [ ] Actual requests still undergo authentication, authorization, CSRF, and session checks.
- [ ] Test the effect of `@CrossOrigin` combined with global MVC config, especially when origin lists merge.
- [ ] Ensure no duplicate or conflicting CORS response headers exist across MVC, Security, and gateways.
- [ ] Include tests for valid origins, untrusted origins, disallowed methods, disallowed headers, wrong paths, and actual error responses.
- [ ] Verify cookie policies and frontend `credentials` separately when using sessions.
- [ ] With WebFlux, use the appropriate reactive components; never use Servlet `CorsFilter` inside a reactive security chain.

## 14. Self-check questions

**Scenario 1.** A controller has `@CrossOrigin(origins = "https://app.example.com")`, yet `OPTIONS /api/orders` gets 401 before reaching the controller. Is the annotation syntax wrong?

**Answer:** Not necessarily. A common cause is Security enforcing authentication before preflight. Enable `http.cors(...)` and integrate MVC's policy or a dedicated source so OPTIONS is handled before authentication.

**Scenario 2.** The project uses Spring MVC `WebMvcConfigurer#addCorsMappings`. If Spring Security configures `http.cors(Customizer.withDefaults())` with no separate `CorsConfigurationSource`, can Spring Security use the MVC policy?

**Answer:** Yes, when Spring MVC is present and the integration conditions are met. Confirm via OPTIONS tests from both permitted frontends and unfamiliar origins.

**Scenario 3.** The team adds `@Bean CorsFilter` while the security chain already enables `http.cors(...)`, and afterward sees conflicting CORS headers. How to fix?

**Answer:** Audit all places handling CORS, pick one clear integration style with a consistent policy, remove redundant registrations, and verify filter ordering. Merely tweaking headers in a controller rarely solves the root cause.

**Scenario 4.** `@CrossOrigin` on a method adds a preview origin while global MVC already allows the production app. Does that guarantee narrowing CORS permissions down to preview only?

**Answer:** No. Local and global configurations can combine; list attributes may merge. Test the effective allowlist per endpoint.

**Scenario 5.** A preflight is permitted, yet the actual `POST` returns 403 due to an invalid CSRF token. Will adjusting `allowedMethods` fix the error?

**Answer:** No. Preflight already succeeded. CSRF is a separate check on the actual request, requiring sending a valid token and configuring CSRF to match the login session model.

**Scenario 6.** There are two `SecurityFilterChain` beans for `/api/**` and `/admin/**`. CORS works for API, yet admin OPTIONS returns 401. What should you inspect?

**Answer:** Check which chain receives admin OPTIONS, whether that chain enables CORS and binds the right source, and check routing/proxies. Enabling CORS on the API chain does not automatically enable it on the admin chain.

**Scenario 7.** Migrating to WebFlux while continuing to instantiate `org.springframework.web.filter.CorsFilter` as in Servlet. Is this appropriate?

**Answer:** No. WebFlux uses `CorsWebFilter`, reactive CORS sources, or `ServerHttpSecurity.cors(...)`; you must use classes from the Reactive stack.

**Scenario 8.** An API has `CorsFilter` yet performs no permission checks in controllers. Can the API be considered protected against forged clients?

**Answer:** No. CORS restricts browsers from sharing responses with JavaScript on other origins. Non-browser clients can still send direct HTTP requests, so the server must always enforce authentication, authorization, and data access controls.

---

**Remember:** `CorsFilter` handles CORS inside the **Servlet Filter chain**, whereas `@CrossOrigin` and `WebMvcConfigurer` are ways Spring MVC **declares policies**. `HttpSecurity.cors(...)` lets Spring Security handle preflights early, either integrating MVC policies or using an explicit `CorsConfigurationSource`. Choose one consistent configuration style, control filter ordering, and continue enforcing authentication, authorization, CSRF, and session protections on actual requests; on Reactive, use WebFlux CORS components.
