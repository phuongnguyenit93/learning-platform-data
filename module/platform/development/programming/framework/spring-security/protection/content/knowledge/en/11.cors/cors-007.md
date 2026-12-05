# CorsConfigurationSource and UrlBasedCorsConfigurationSource

## 1. The problem: selecting the right CORS policy per URL

A Spring Security application serves a REST API at `https://api.example.com`. The main frontend at `https://app.example.com` calls `/api/orders`; the admin interface at `https://admin.example.com` calls `/admin/reports`. Both need to connect from JavaScript in the browser, yet their trust scopes are not identical:

- Business APIs for the main frontend may support `GET` and `POST` with certain request headers.
- Admin APIs should grant CORS permissions only to the admin origin.
- Non-API paths may not need any CORS policy at all.
- `OPTIONS` preflights must be handled properly before authentication mechanisms reject the request for lacking cookies/tokens.

Spring Framework solves the problem of **selecting the right configuration per request** with the `CorsConfigurationSource` interface. A commonly used implementation is `UrlBasedCorsConfigurationSource`, which lets you register `CorsConfiguration` instances by path patterns such as `/api/**`.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, this is an essential configuration layer for coordinating CORS with authentication, authorization, CSRF, security headers, CSP, HSTS, HTTP firewall, and session protection. You need to understand integration in both **Servlet/Spring MVC** and **Reactive/WebFlux**, while distinguishing CORS configuration from actual endpoint security.

### Learning Outcomes

After this lesson, you will be able to:

1. State the exact responsibilities of `CorsConfiguration`, `CorsConfigurationSource`, `UrlBasedCorsConfigurationSource`, and the CORS processing component.
2. Build a URL-based CORS configuration source and enable it via `HttpSecurity` or `ServerHttpSecurity`.
3. Explain the flow of actual requests and `OPTIONS` preflights through the security chain.
4. Avoid confusing the Servlet source and Reactive source that share the same class name.
5. Build a test matrix across origin, URL, method, header, and credentials; diagnose conflicts with gateways, Spring MVC, and multiple security chains.

Hostnames under `example.com` and `example.org` here are illustrative examples, not reachable live APIs.

## 2. Four components with distinct responsibilities

| Component | Layer | Question answered |
| --- | --- | --- |
| `CorsConfiguration` | **Policy data** | Which origins, methods, request headers, response headers, and credentials are allowed? |
| `CorsConfigurationSource` | **Policy selection** | For the current request, which `CorsConfiguration` should be used? |
| `UrlBasedCorsConfigurationSource` | **URL-based policy selection** | Which registered configuration does the request's path match? |
| `CorsFilter` / WebFlux & Spring Security CORS handling | **CORS enforcement** | Does the request/response pass CORS checks, and should a preflight reply or response headers be emitted? |

A very common misconception: `UrlBasedCorsConfigurationSource` is **not where users are authenticated**, nor where the browser enforces the Same-Origin Policy. It primarily maps a request path to a CORS configuration. Matching origin, method, and headers is performed by the CORS processor using that configuration.

Conceptual relationship:

~~~mermaid
flowchart TD
    A["HTTP request to Spring"] --> B["CORS filter / CORS integration"]
    B --> C["CorsConfigurationSource"]
    C --> D["UrlBasedCorsConfigurationSource: find policy by path"]
    D --> E{"Matching CorsConfiguration found?"}
    E -- "Yes" --> F["CORS processor checks Origin, method, headers"]
    E -- "No" --> G["No CORS policy for this path"]
    F --> H{"Valid preflight?"}
    H -- "Yes" --> I["Reply to OPTIONS with CORS headers"]
    H -- "No" --> J["Reject preflight"]
    F --> K["Actual request: handle CORS and forward if valid"]
    K --> L["Authentication / authorization / CSRF / endpoint"]
~~~

This is a logical responsibility diagram; the exact execution path depends on the Servlet/Reactive stack and whether the request is a preflight or an actual request. A request carrying no `Origin` may be a regular HTTP request and need not be processed as a CORS request.

### 2.1. What does `CorsConfiguration` describe?

Example of a policy:

~~~java
import java.util.List;
import org.springframework.web.cors.CorsConfiguration;

CorsConfiguration config = new CorsConfiguration();
config.setAllowedOrigins(List.of("https://app.example.com"));
config.setAllowedMethods(List.of("GET", "POST", "PUT"));
config.setAllowedHeaders(List.of(
    "Authorization", "Content-Type", "X-CSRF-TOKEN"
));
config.setExposedHeaders(List.of("X-Request-Id"));
config.setAllowCredentials(true);
config.setMaxAge(600L);
~~~

Meaning:

- `allowedOrigins` lists the **frontend origins** the browser allows to read cross-origin responses. Values must include scheme and host, plus port if non-default.
- `allowedMethods` lists HTTP methods permitted through the preflight check.
- `allowedHeaders` lists request headers permitted if requested during preflight.
- `exposedHeaders` lets JavaScript read additional **response headers** beyond the default group.
- `allowCredentials(true)` enables the browser to expose responses for requests in credentials mode `include`, when remaining CORS conditions pass.
- `maxAge` is the number of seconds the browser may cache the preflight result, subject to each browser's cap.

These fields are CORS permissions; they **do not** create users, sessions, endpoints, or database access rights.

### 2.2. `CorsConfigurationSource` takes a request, returns a policy

In Servlet, the interface defines a method of the form:

~~~java
CorsConfiguration getCorsConfiguration(
    jakarta.servlet.http.HttpServletRequest request
);
~~~

It returns a matching `CorsConfiguration` or `null` if no policy is found. `null` **does not mean all origins are allowed**. When a preflight arrives at a path with no CORS configuration, the default CORS processor may reject it; for an actual request, the outcome depends on the processing path, yet the browser still cannot read the response without valid CORS headers.

In Reactive, the CORS source uses a different request type:

~~~java
CorsConfiguration getCorsConfiguration(
    org.springframework.web.server.ServerWebExchange exchange
);
~~~

The two APIs cannot be swapped arbitrarily even though they share the name `CorsConfigurationSource`. Exact imports are shown in the Servlet and Reactive sections.

## 3. `UrlBasedCorsConfigurationSource` maps policies by path

When an API has multiple endpoint groups, you do not need to write manual `if/else` checks per URL. You can register path patterns:

~~~java
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

UrlBasedCorsConfigurationSource source =
    new UrlBasedCorsConfigurationSource();

source.registerCorsConfiguration("/api/**", publicFrontendPolicy);
source.registerCorsConfiguration("/admin/**", adminFrontendPolicy);
~~~

Here:

- Requests to `/api/orders` or `/api/profile` receive `publicFrontendPolicy`.
- Requests to `/admin/reports` receive `adminFrontendPolicy`.
- Requests to `/assets/logo.svg` match neither of those two registrations.

The name `publicFrontendPolicy` is merely an illustrative Java variable; whether an API is called public or private, **actual security is still determined by authentication and authorization**.

**Distinguish the two types of patterns:**

| Purpose | Example | What does it match? |
| --- | --- | --- |
| URL registration in `UrlBasedCorsConfigurationSource` | `"/api/**"` | **Request path to the API**, such as `/api/orders` |
| `CorsConfiguration#setAllowedOrigins` | `"https://app.example.com"` | **Origin of the calling page** |
| `CorsConfiguration#setAllowedOriginPatterns` | `"https://*.ui.example.com"` | **Origin of the calling page** using Spring-supported patterns |

Passing `https://app.example.com/dashboard` to `registerCorsConfiguration` is a mistake: the value registered here is the **API path**, not the full frontend URL.

### 3.1. The path must actually match

For example, a configuration registers only:

~~~java
source.registerCorsConfiguration("/api/**", config);
~~~

A preflight to `/api/orders` can find that policy. A preflight to `/admin/reports` or `/health` is not covered by this configuration.

Be mindful when the system has a servlet context path, reverse proxy rewrite, gateway prefix, router, or multiple servlet mappings: the path that the CORS source actually matches against may differ from the URL seen by the frontend. Inspect the path delivered to the application after routing layers instead of guessing from the external URL.

### 3.2. Do not rely on ordering or merging overlapping configurations

Suppose both `"/**"` and `"/admin/**"` are registered. Do not assume the two configurations merge additively or always pick the stricter policy intuitively. How the active configuration is resolved depends on matching semantics and CORS source behavior in your framework version.

For auditability, prefer **non-overlapping path sets**, such as `/api/**` and `/admin/**`, or verify explicitly with tests when overlapping patterns are unavoidable.

## 4. Complete configuration for Servlet / Spring MVC

Here is a practical way to wire CORS policies into Spring Security Servlet. This example creates a configuration source for two URL groups with different CORS permissions:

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
class ServletCorsSecurityConfiguration {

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
        admin.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"
        ));
        admin.setAllowCredentials(true);
        admin.setMaxAge(300L);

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

Key decisions to note:

1. `@Bean CorsConfigurationSource` creates the configuration source for Spring Security to use.
2. `registerCorsConfiguration("/api/**", api)` binds the **API policy** to the corresponding endpoints; `"/admin/**"` receives a separate policy.
3. `http.cors(cors -> cors.configurationSource(...))` explicitly specifies the CORS source used in the **security filter chain**. Explicit wiring is helpful if the application has multiple configuration sources or multiple filter chains.
4. `authorizeHttpRequests` continues checking **endpoint access permissions**. CORS succeeding does not override `authenticated()` or `denyAll()`.
5. Spring Security still needs an authentication mechanism fitting the real system (form login, sessions, OAuth2 resource server, or another approach). The snippet above focuses on CORS and **does not yet implement the full login setup**.
6. Spring Security's CSRF protection must be configured appropriately for the application model. **Do not disable CSRF just to avoid preflight errors** when the API authenticates via session cookies.

If the application has only a single matching `CorsConfigurationSource` bean, you can use `http.cors(Customizer.withDefaults())`. Explicit wiring helps readers know exactly which policy applies, especially in projects with multiple beans or MVC configurations.

### 4.1. Do not combine wildcard origin with credentials

For `fetch(..., { credentials: "include" })` requests, the response cannot use `Access-Control-Allow-Origin: *` to let JavaScript read data.

Wrong:

~~~java
CorsConfiguration config = new CorsConfiguration();
config.setAllowedOrigins(List.of("*"));
config.setAllowCredentials(true);
~~~

This is an invalid combination; Spring may throw an error when applying the policy. In the Servlet example above, `allowedOrigins` is a list of specific origins. `allowedOriginPatterns` can also work with credentials because Spring returns the matched origin, but you must govern the trusted hostname scope carefully, especially when user-managed subdomains exist.

### 4.2. Is `applyPermitDefaultValues()` appropriate?

`CorsConfiguration` offers `applyPermitDefaultValues()` for convenient defaults, which includes a broad origin/header scope for many scenarios. It is not a **secure-by-default policy template for APIs carrying personal data**.

~~~java
CorsConfiguration config = new CorsConfiguration();
config.applyPermitDefaultValues();

// Narrow down to the real system before using for sensitive data.
config.setAllowedOrigins(List.of("https://app.example.com"));
config.setAllowedMethods(List.of("GET", "POST"));
config.setAllowedHeaders(List.of("Content-Type", "Authorization"));
~~~

Understand the exact values set by this method and re-check the policy after overriding them. For production APIs, explicitly declaring each permission as in the main example is usually easier to audit.

## 5. How does a request flow through the CORS source?

Consider a frontend at `https://app.example.com` calling the API to update a profile:

~~~javascript
await fetch("https://api.example.com/api/profile", {
  method: "PUT",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": "<csrf-token>"
  },
  body: JSON.stringify({ displayName: "Lan" })
});
~~~

Because `PUT` and `Content-Type: application/json` do not meet the corresponding CORS-safelisted conditions, the browser needs a preflight:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Logical flow in Spring Security Servlet:

1. Request `OPTIONS /api/profile` reaches the filter chain configured with CORS.
2. The CORS processor asks `CorsConfigurationSource` for the policy matching the request.
3. `UrlBasedCorsConfigurationSource` sees `/api/profile` matches `/api/**` and returns the `api` `CorsConfiguration`.
4. The CORS processor checks whether `Origin` is allowed, `PUT` is in `allowedMethods`, and requested headers are in `allowedHeaders`.
5. If valid, CORS replies to the preflight with permitted headers; the browser can then send the actual `PUT`.
6. Only the **actual PUT** passes through the application's authentication, authorization, and CSRF layers.

Example preflight response:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

On the actual response, the API must continue permitting browser reads under CORS:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Preflights normally **do not carry the actual request's credentials**. If a security filter demands a cookie or bearer token at the OPTIONS step, the browser may never send the main request. That is why CORS must be handled **before** security steps requiring authentication.

### 5.1. The URL-based source only selects a policy; the CORS processor decides acceptance

If a user opens a page at `https://evil.example.org`, the request may still match the `/api/profile` **path** and therefore the source still returns the same `api` configuration. However, `api.allowedOrigins` does not contain `https://evil.example.org`, so the CORS processor rejects the preflight or denies read permission on the response.

This distinction is intentional:

- **Path matching:** selects the rule set to evaluate.
- **Origin/method/header matching:** decides whether the CORS request is permitted under that rule set.

### 5.2. What if a URL has no configuration?

Suppose only `/api/**` and `/admin/**` are registered. A request to `/internal/metrics` receives no policy from that CORS source.

For a preflight hitting a path with no CORS policy, default handling may reject the request. For a regular request, the server may still return an HTTP status/body depending on routing and the security chain, but the browser will not expose the cross-origin response without appropriate CORS headers.

**Do not equate the absence of a CORS configuration with `permitAll()` or `denyAll()` for authorization.** Those are separate security decisions that must be configured independently.

## 6. Reactive / WebFlux: same idea, different request type

In the Reactive stack, Spring uses packages:

- `org.springframework.web.cors.reactive.CorsConfigurationSource`
- `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource`

The CORS source here works with `ServerWebExchange`. Do not mix them up with Servlet's `org.springframework.web.cors.CorsConfigurationSource` and `org.springframework.web.cors.UrlBasedCorsConfigurationSource`.

Configuration example with `ServerHttpSecurity`:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveCorsSecurityConfiguration {

    @Bean
    CorsConfigurationSource reactiveCorsConfigurationSource() {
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
    SecurityWebFilterChain securityWebFilterChain(
        ServerHttpSecurity http,
        CorsConfigurationSource reactiveCorsConfigurationSource
    ) {
        return http
            .cors(cors -> cors.configurationSource(reactiveCorsConfigurationSource))
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/public/**").permitAll()
                .pathMatchers("/api/**", "/admin/**").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

Browser flow and policy semantics are the same as Servlet. The key difference is the request processing model in WebFlux and the reactive CORS source classes.

In Reactive applications, an alternative organization is using `CorsWebFilter` with a reactive CORS source. In that case, you must control **filter ordering** relative to Spring Security and avoid injecting CORS response headers from multiple places simultaneously. Passing it directly via `ServerHttpSecurity.cors(...)` as shown above makes the link between the security chain and policy source explicit.

Session/CSRF on Reactive must be configured using the corresponding reactive security APIs; do not assume servlet session cookie configuration applies automatically.

## 7. One source or multiple sources? Deployment choices

### 7.1. Using one source with multiple paths

When endpoints belong to one application and CORS policies divide cleanly by path, a single `UrlBasedCorsConfigurationSource` is usually easy to inspect:

~~~java
UrlBasedCorsConfigurationSource source =
    new UrlBasedCorsConfigurationSource();

source.registerCorsConfiguration("/api/**", apiCors);
source.registerCorsConfiguration("/admin/**", adminCors);
~~~

Each configuration can select different origins, methods, headers, and credentials settings. Keep path patterns clear, test responses on **each route group**, and consider whether they should be protected by separate security chains.

### 7.2. When there are multiple `SecurityFilterChain` beans

A Servlet application may have multiple `SecurityFilterChain` beans with different `securityMatcher(...)` rules. Each chain can have its own authorization rules and CORS source. Make sure **the chain actually matching the request** has CORS enabled or has an appropriate CORS filter in its pipeline.

Configuration concept example:

~~~java
// Illustrates the idea: each chain binds to the CORS source for its scope.
http.securityMatcher("/api/**")
    .cors(cors -> cors.configurationSource(apiCorsSource));
~~~

The snippet above is only a fragment of a chain configuration; a complete `SecurityFilterChain` bean also requires `build()` and relevant security rules. Do not just register a `CorsConfigurationSource` bean and assume every chain and gateway automatically behaves identically.

If the Spring context contains **multiple `CorsConfigurationSource` beans**, Spring Security will not necessarily pick the right one automatically. In that case, explicitly configuring `cors.configurationSource(...)` on the relevant chain eliminates ambiguity.

### 7.3. When `@CrossOrigin` or `WebMvcConfigurer` is already used

Spring MVC supports declaring CORS on controllers with `@CrossOrigin`, or global MVC configuration via `WebMvcConfigurer#addCorsMappings`:

~~~java
// MVC (Servlet) concept example:
@Override
public void addCorsMappings(CorsRegistry registry) {
    registry.addMapping("/api/**")
        .allowedOrigins("https://app.example.com")
        .allowedMethods("GET", "POST");
}
~~~

Spring Security can integrate with MVC CORS configuration in appropriate setups (for example when MVC is present and no separate CORS source is provided). However, when the system already uses a dedicated `CorsConfigurationSource`, identify which policy source Security is actually executing.

**Do not assume controller-level configuration automatically fixes preflights blocked earlier by authentication filters.** CORS must be processed early enough. Also avoid declaring differing allowlists across MVC, Spring Security, gateways, and reverse proxies, which leads to missing or duplicate `Access-Control-Allow-Origin` headers.

### 7.4. When a dynamic policy is needed

A multi-tenant application may need an origin allowlist dependent on verified tenants. Because `CorsConfigurationSource` is an interface, you can implement a custom source backed by routes or a governed policy registry.

Principles:

- Select policies using trusted application state and identified path/tenant.
- Match the request's origin against a **verified allowlist with a revocation mechanism**.
- Never follow a pattern of "whatever `Origin` arrives, immediately generate a policy permitting it" when the API holds sensitive data.
- Continue enforcing tenant data access via authentication and authorization; a CORS allowlist alone is never enough.

With multiple tenants operating their own hostnames, verifying domain ownership and enforcing tenant authorization matter far more than writing a pattern that opens all of `https://*`.

## 8. Differences between the policy source and endpoint security

Several situations must be understood clearly:

| Situation | Source / CORS handling | Endpoint security handling |
| --- | --- | --- |
| Frontend with valid origin calls `GET /api/products` | Selects `/api/**` policy, grants read access if valid | May allow public access or require login per rules |
| Untrusted frontend calls `GET /api/me` | Does not grant JavaScript read permission | Server must still authenticate and authorize the request |
| Browser asks `OPTIONS /api/orders` | Preflight checks origin/method/headers and replies if valid | Must not demand actual request's cookies/tokens at preflight |
| Regular user executes `PUT /admin/users` | Admin policy may allow admin origin via CORS | Authorization still rejects if the user lacks privileges |
| Actual `POST` lacks CSRF token | CORS may be valid | CSRF protection may return 403 |
| Request without `Origin` header from another backend | Not a normal browser CORS case | AuthN/AuthZ and API controls remain mandatory |

**CORS is not a server firewall and does not replace CSRF.** Certain cross-site requests needing no preflight can still reach the backend; the browser blocking body reads does not prevent state-changing behavior if the API lacks appropriate CSRF protection.

CSP `connect-src` is a separate policy received by the frontend limiting where the frontend may connect. HSTS and TLS protect HTTPS connections; the HTTP firewall handles invalid/dangerous HTTP request forms; these mechanisms complement each other and are never replaced by `UrlBasedCorsConfigurationSource`.

## 9. Testing policy selection by path and origin

### 9.1. Test matrix

With the two-path configuration in the Servlet section:

| Request path | `Origin` | Preflight method | Expected outcome |
| --- | --- | --- | --- |
| `/api/profile` | `https://app.example.com` | `PUT` | Allowed if requested headers are also valid |
| `/api/profile` | `https://admin.example.com` | `PUT` | Rejected: `/api/**` policy does not allow admin origin |
| `/admin/reports` | `https://admin.example.com` | `POST` | Allowed if headers are valid |
| `/admin/reports` | `https://app.example.com` | `POST` | Rejected: `/admin/**` policy does not allow app origin |
| `/admin/reports` | `https://admin.example.com` | `PUT` | Rejected: admin policy does not allow `PUT` |
| `/api/profile` | `https://evil.example.org` | `PUT` | Rejected: origin outside allowlist |
| `/unknown/path` | `https://app.example.com` | `PUT` | No CORS config found in the sample source |
| `/api/profile` | `https://app.example.com` | `PUT` + `x-admin-override` | Rejected: header not permitted |

This table describes **preflight** tests. An actual request that needs no preflight can still be sent to the server before the browser blocks read permission, so not every "rejected" row means the server definitely never received a request.

### 9.2. Testing with curl

**Valid preflight for `/api/**` policy:**

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

**Same path but disallowed origin:**

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://admin.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type"
~~~

**Valid admin origin but disallowed method:**

~~~bash
curl -i -X OPTIONS "https://api.example.com/admin/reports" \
  -H "Origin: https://admin.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type"
~~~

For a successful preflight, inspect `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, and `Access-Control-Allow-Credentials` when credentials are used. The default processor may return HTTP `200` or an equivalent 2xx code; failed preflights in Spring typically return `403 Invalid CORS request`, though custom proxies/filters can produce different statuses.

`curl` only reveals which HTTP headers the server returns. It **does not enforce browser CORS**, so also test from the real frontend origin in DevTools.

### 9.3. Servlet testing example with MockMvc

With a Spring Boot, Spring Security application configured per section 4, test preflight per path:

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
class UrlBasedCorsConfigurationSourceTest {

    @Autowired
    MockMvc mvc;

    @Test
    void matchesApiPathAndAllowedOrigin() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://app.example.com")
                .header("Access-Control-Request-Method", "PUT")
                .header("Access-Control-Request-Headers",
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin", "https://app.example.com"))
            .andExpect(header().string(
                "Access-Control-Allow-Credentials", "true"));
    }

    @Test
    void rejectsAdminOriginOnApiPolicy() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://admin.example.com")
                .header("Access-Control-Request-Method", "PUT"))
            .andExpect(status().isForbidden());
    }

    @Test
    void rejectsPutOnAdminPolicy() throws Exception {
        mvc.perform(options("/admin/reports")
                .header("Origin", "https://admin.example.com")
                .header("Access-Control-Request-Method", "PUT"))
            .andExpect(status().isForbidden());
    }
}
~~~

These example assertions assume Spring Security has loaded the CORS policy as in section 4 and the default processor returns the corresponding statuses. This is a **test template not yet run against a concrete project**. With different filters/gateways, HTTP status expectations may need adjustment; always assert actual CORS permissions rather than relying solely on status codes.

With Reactive, use `WebTestClient` sending `OPTIONS` with the same request headers to verify the real `SecurityWebFilterChain`. Include positive/negative tests for `/api/**`, `/admin/**`, and unregistered paths.

## 10. Common configuration mistakes

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Frontend receives 401 on OPTIONS | CORS does not run before authentication, or matching chain lacks CORS | Inspect `http.cors` / `ServerHttpSecurity.cors` and the active filter chain |
| `OPTIONS /api/orders` returns 404/405 | Gateway/router blocks OPTIONS or wrong path rewrite | Inspect path after rewrite and layer returning the response |
| Only `/api/**` works, `/admin/**` fails | Admin policy not registered or origin missing from admin policy | Compare paths against `registerCorsConfiguration` |
| App works directly, fails behind gateway | CORS headers stripped, duplicated, or gateway applies a different policy | Compare responses at gateway and backend |
| `GET` passes yet JSON `POST` fails | Preflight disallows method/header or is blocked by auth | Inspect `Access-Control-Request-*` and `Access-Control-Allow-*` |
| Cookies not sent despite valid CORS | Fetch defaults to `credentials: "same-origin"` or cookie `SameSite`/`Secure`/Domain/Path | Inspect Network, Cookies tab, and credentials mode |
| Credentialed request reports wildcard error | `allowedOrigins("*")` or proxy returns `Allow-Origin: *` | Select specific origin with `Allow-Credentials: true` when needed |
| Frontend sees CORS error yet API logs 403 | Actual request blocked by authorization/CSRF; error response lacks CORS headers | Inspect error response and security chain |
| MVC config differs from Security config | Multiple CORS sources or improper MVC integration | Identify which CORS source is actually executing |
| Multiple `CorsConfigurationSource` beans | Auto-configuration cannot pick the intended source | Specify `configurationSource(...)` explicitly per chain |
| Fails when frontend changes port | Origin with new port does not match allowlist | Inspect `Origin` header and origin list |
| Intermittent failures behind cache | Response lacks `Vary: Origin` or cache mixes per-user data | Review cache keys, `Vary`, and `Cache-Control` |

### Diagnostic workflow in DevTools

1. Find the API request in Network and verify its actual method, path, and origin.
2. If an `OPTIONS` preflight exists, read `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
3. Compare the path against registered policies in `UrlBasedCorsConfigurationSource`; confirm which security chain handles that request.
4. Check the preflight response: `Allow-Origin`, `Allow-Methods`, `Allow-Headers`, and `Allow-Credentials` if needed.
5. If preflight passes, verify whether the **actual request** is sent and whether its response carries matching CORS headers, including 401/403/500 responses.
6. If the issue involves cookies, separately check Fetch `credentials`, `SameSite`, `Secure`, Domain/Path, and browser policies.
7. If failures occur only behind a proxy/CDN, inspect path rewrites, cache variants, and duplicate injected CORS headers.

Never use `fetch(..., { mode: "no-cors" })` to dodge errors: the response becomes opaque and JavaScript cannot read JSON as intended.

## 11. Design principles in a multi-layer defense system

Before deploying a CORS policy, confirm:

- [ ] Each endpoint group has a clear policy source with separated paths and allowed origins.
- [ ] Path patterns `/api/**`, `/admin/**` are tested against real routes after proxy/rewrites.
- [ ] The source returns an appropriate `CorsConfiguration` for the request and does not inadvertently open all origins.
- [ ] CORS is integrated into the proper Servlet `SecurityFilterChain` or Reactive `SecurityWebFilterChain` so preflights are not blocked by authentication.
- [ ] Origins granted permission to read credentialed responses are governed and trusted; never reflect arbitrary `Origin` headers.
- [ ] With multiple sources/chains, wiring is explicit and verified for which chain processes each request.
- [ ] Conflicting CORS headers are not defined across MVC, Security, and gateways.
- [ ] Tests cover valid preflights, wrong origin, wrong method, wrong header, wrong path, and actual responses.
- [ ] CSRF, authentication, authorization, CSP, HSTS, and session protections are evaluated independently of CORS.

A well-configured `CorsConfigurationSource` lets browsers communicate properly with your API; it never replaces server-side resource security.

## 12. Applied questions

**Scenario 1.** `UrlBasedCorsConfigurationSource` registers `"/api/**"` with `allowedOrigins("https://app.example.com")`. Request `OPTIONS /api/orders` carries `Origin: https://evil.example.org`. Does the source return a policy? Will the browser send the actual request after preflight?

**Answer:** The source can return a policy because the path matches. However, the CORS processor rejects the origin not present in the policy, so the preflight fails and the browser does not send this flow's actual request.

**Scenario 2.** Configuration calls `registerCorsConfiguration("/api/**", policy)`, yet the proxy forwards requests to the backend at `/service/api/orders`. Why might CORS fail?

**Answer:** The path-based policy may not match the path handled by the backend CORS layer. Verify the path after rewrites, servlet context paths, and real routing, then adjust mappings intentionally.

**Scenario 3.** An API has two groups `/api/**` and `/admin/**` with different allowlists. Should two non-overlapping path patterns be registered in the same `UrlBasedCorsConfigurationSource`?

**Answer:** This is a clean way to select configurations by endpoint group when rules have clear boundaries. Test cases where the regular frontend origin mistakenly calls admin paths and vice versa.

**Scenario 4.** The application has multiple `SecurityFilterChain` beans and one `CorsConfigurationSource` bean. Preflights fail only on one route group. What should you inspect?

**Answer:** Identify which chain matches the preflight on the failing routes, whether that chain integrates CORS with the right source, and whether a gateway blocks OPTIONS. Never assume a single bean makes every chain behave identically.

**Scenario 5.** `CorsConfiguration` sets `allowedMethods("DELETE")` and the browser passes preflight. Does that mean users are allowed to delete accounts?

**Answer:** No. CORS only allows the browser to send the request under preflight conditions. Authorization and API rules still determine whether the user is permitted to delete.

**Scenario 6.** The backend has a Servlet `CorsConfigurationSource`, yet the application actually runs on WebFlux. Can the same source type be kept?

**Answer:** No. Reactive uses the `CorsConfigurationSource` and `UrlBasedCorsConfigurationSource` from `org.springframework.web.cors.reactive`, working with `ServerWebExchange`. Use the reactive APIs and integrate them into `ServerHttpSecurity`/WebFlux pipeline.

**Scenario 7.** A controller has `@CrossOrigin`, while Spring Security uses a separate `CorsConfigurationSource`. Responses occasionally carry multiple `Access-Control-Allow-Origin` headers. How should this be resolved?

**Answer:** Audit all layers handling CORS, establish one unified policy, and avoid adding duplicate headers. Test both preflight and actual responses after passing through MVC, Security, and the gateway.

---

**Remember:** `CorsConfiguration` defines **CORS permissions**; `CorsConfigurationSource` selects a policy for a **request**; `UrlBasedCorsConfigurationSource` is the standard way to select policies by **URL path**. The CORS processor actually evaluates origin/method/headers and builds the corresponding response. In Spring Security, bind the source to the right Servlet or Reactive security chain, process preflights before authentication, and continue protecting actual requests with authentication, authorization, CSRF, and other HTTP defense layers.
