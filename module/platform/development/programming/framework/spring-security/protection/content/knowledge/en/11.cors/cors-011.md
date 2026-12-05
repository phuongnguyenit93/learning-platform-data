# Multiple CORS Configuration Sources and Per-Security-Chain Configuration

## 1. The problem: one application, multiple CORS policies

Suppose a system at `https://api.example.com` serves two frontend applications:

- `https://app.example.com` manages orders via `/api/**` endpoints.
- `https://admin.example.com` administers users via `/admin/**` endpoints.

The two frontends have different trust levels and HTTP needs. The main application typically requires `GET`, `POST`, `PUT`, and the `X-CSRF-TOKEN` header; the admin interface only needs `GET` and `POST`. You should not grant the regular app frontend CORS permission to read responses from the administrative area.

In Spring Security, two mechanisms must work together:

1. **`CorsConfigurationSource`:** finds the `CorsConfiguration` applicable to a request.
2. **Security chain:** decides which set of security filters executes for the request, where CORS can be integrated via `HttpSecurity.cors(...)` or `ServerHttpSecurity.cors(...)`.

In particular, when an application defines **multiple `CorsConfigurationSource` beans**, Spring Security cannot automatically tell which source to pick for auto-configuration. The clean solution is to **bind an explicit CORS source per security chain**.

This lesson belongs to the `SPRING_SECURITY_HTTP_PROTECTION` module: beyond CORS, the application still needs authentication, authorization, CSRF, security headers, CSP, HSTS, HTTP firewall, and session protection. These are complementary defense layers and cannot replace one another.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `CorsConfiguration`, `CorsConfigurationSource`, and `SecurityFilterChain` / `SecurityWebFilterChain`.
2. Understand why multiple coexisting sources create ambiguity for automatic CORS configuration.
3. Attach an explicit source per chain on Servlet and Reactive.
4. Design matchers so that `OPTIONS` preflights and related actual requests receive proper CORS handling.
5. Check for CORS permission leakage between `/api/**` and `/admin/**`, especially when credentials are used.
6. Diagnose conflicts with Spring MVC/WebFlux, multiple filters, gateways, fallback security chains, and caching.
7. Write integration tests for both allowed and rejected origins, and confirm actual requests still go through server-side security.

The `example.com` and `example.org` hostnames are illustrative examples only.

## 2. Two configuration axes: path routing and cross-origin permissions

Separate two questions:

**Question A — which security chain handles the request?**

One `SecurityFilterChain` may handle only `/api/**`, while another handles `/admin/**`. In Spring Security Servlet, `FilterChainProxy` selects the **first matching chain** based on matchers and order. In WebFlux, chain selection likewise depends on matchers and the order of `SecurityWebFilterChain` beans.

**Question B — which origins does that chain allow via CORS?**

`CorsConfigurationSource` returns a CORS policy for the request by path or custom logic. The CORS processor then validates origin, method, and request headers.

| Component | What does it match? | Example | Role |
| --- | --- | --- | --- |
| `securityMatcher(...)` on Servlet | Incoming request to the chain | `"/api/**"` | Selects the security filter chain |
| `securityMatcher(...)` on WebFlux | Incoming `ServerWebExchange` to the chain | Matcher `"/admin/**"` | Selects the reactive security chain |
| `UrlBasedCorsConfigurationSource` | Path where policy applies | `"/api/**"` | Selects `CorsConfiguration` |
| `allowedOrigins` | Origin of the calling page | `"https://app.example.com"` | Grants CORS permission to a specific frontend |
| `allowedMethods` | Method queried by preflight | `"POST", "PUT"` | Allows CORS method |
| `allowedHeaders` | Queried request header names | `"Authorization", "Content-Type"` | Allows CORS request headers |

**Do not confuse them:** `securityMatcher("/api/**")` and `registerCorsConfiguration("/api/**", policy)` share the same path pattern yet have two separate responsibilities. The matcher picks the chain; the source picks the CORS policy. They must align consistently.

### 2.1. A source does not alter endpoint permissions

For example, `/admin/users` has a CORS policy for `https://admin.example.com`. That **does not grant every user on the admin frontend permission to delete users**. The server must still enforce authentication, authorization, and CSRF. Conversely, a non-browser HTTP client can still send requests even if its origin is not granted CORS read permission for JavaScript.

### 2.2. Overall relationship

~~~mermaid
flowchart TD
    A["Request to /api/** or /admin/**"] --> B["Select first matching security chain"]
    B --> C{"Which chain?"}
    C -- "/api/**" --> D["API chain: API CORS source"]
    C -- "/admin/**" --> E["Admin chain: Admin CORS source"]
    C -- "No match" --> F["Fallback chain"]
    D --> G["CORS processor checks Origin/Method/Headers"]
    E --> G
    G --> H{"Is it a valid preflight?"}
    H -- "Yes" --> I["Reply to OPTIONS, no session auth required"]
    H -- "No or actual request" --> J["Continue/process per request type"]
    J --> K["Authentication + authorization + CSRF when applicable"]
    F --> L["Fallback protection policy"]
~~~

In practice, invalid preflights are rejected rather than forwarded through authentication to be accepted; the diagram summarizes the main branches only. For cross-origin actual requests, CORS headers must appear on responses if the browser should be allowed to read them, including 401/403 error statuses.

## 3. When is one CorsConfigurationSource enough?

If the application has only one security chain or wants a single source managing multiple path groups, a single `UrlBasedCorsConfigurationSource` can already suffice:

~~~java
CorsConfiguration api = new CorsConfiguration();
api.setAllowedOrigins(List.of("https://app.example.com"));
api.setAllowedMethods(List.of("GET", "POST", "PUT"));

CorsConfiguration admin = new CorsConfiguration();
admin.setAllowedOrigins(List.of("https://admin.example.com"));
admin.setAllowedMethods(List.of("GET", "POST"));

UrlBasedCorsConfigurationSource source =
    new UrlBasedCorsConfigurationSource();
source.registerCorsConfiguration("/api/**", api);
source.registerCorsConfiguration("/admin/**", admin);
~~~

It selects policies by path. With a security chain where CORS is enabled, policy selection works without splitting into two beans.

**So when are multiple sources needed?**

- API and admin have **separate security chains**, each owning its own security configuration.
- One CORS source depends on a dynamic registry/tenant, while another is static configuration for admin.
- Independent deployment modules each contribute a `CorsConfigurationSource` bean to the Spring context.
- You want clear ownership and isolated testing of each chain's configuration source.

You do not need more sources to be "more secure." Splitting sources helps only when **selection and scope are clearly governed**.

## 4. Multiple CorsConfigurationSource beans and auto-configuration ambiguity

Spring Security can integrate CORS automatically in certain setups when it detects a single suitable configuration source. However, when **multiple `CorsConfigurationSource` beans** exist, picking one source automatically becomes ambiguous; Spring Security will not guess the right policy for every chain on its own.

Example:

~~~java
@Bean("apiCorsSource")
CorsConfigurationSource apiCorsSource() {
    // ...
}

@Bean("adminCorsSource")
CorsConfigurationSource adminCorsSource() {
    // ...
}
~~~

If the chains only configure:

~~~java
http.cors(Customizer.withDefaults());
~~~

you must not assume Spring Security will automatically pick `apiCorsSource` for API and `adminCorsSource` for admin. You must **attach the source explicitly**:

~~~java
http.cors(cors -> cors.configurationSource(apiCorsSource));
~~~

and on the other chain:

~~~java
http.cors(cors -> cors.configurationSource(adminCorsSource));
~~~

Similarly for Reactive:

~~~java
http.cors(cors -> cors.configurationSource(apiReactiveCorsSource));
~~~

Merely giving beans descriptive names does not replace explicit wiring. In Spring Boot configurations, if a bean factory method accepts the interface type when **two beans share that type**, use `@Qualifier` to avoid ambiguous dependency injection.

### 4.1. Do not treat @Primary as the solution for all chains

`@Primary` can resolve dependency injection ambiguity at certain injection points, but **it does not express the policy "API chain uses API source, admin chain uses admin source."** If all chains accidentally receive the same default source, one group's origins or paths may be handled incorrectly by another group.

With multiple chains, explicit configuration on each chain is both easier to read and easier to test than relying on bean precedence.

### 4.2. CORS sources beyond beans

CORS can also be declared at:

- Spring MVC: `WebMvcConfigurer#addCorsMappings`, `@CrossOrigin`.
- Spring WebFlux: `WebFluxConfigurer#addCorsMappings`, `@CrossOrigin`.
- Standalone Servlet `CorsFilter` or Reactive `CorsWebFilter`.
- Reverse proxies, CDNs, or API gateways.

These components can introduce extra CORS processing layers. Once you have chosen **explicit CORS sources per security chain**, know which policy runs at each layer to avoid overlap.

## 5. Complete configuration on Servlet: two sources, two SecurityFilterChains

The example below uses Spring Security `SecurityFilterChain` configuration, cleanly separating API and admin.

Intended policy:

| URL group | Allowed frontend origin | CORS methods | Credentials |
| --- | --- | --- | --- |
| `/api/**` | `https://app.example.com` | `GET`, `POST`, `PUT` | Yes |
| `/admin/**` | `https://admin.example.com` | `GET`, `POST` | Yes |
| Remaining URLs | No CORS policy from these two sources | No dedicated permission granted | Do not infer access rights |

~~~java
import java.util.List;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class MultiChainServletCorsConfiguration {

    @Bean("apiCorsSource")
    CorsConfigurationSource apiCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Authorization",
            "Content-Type",
            "X-CSRF-TOKEN"
        ));
        cors.setExposedHeaders(List.of("X-Request-Id"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean("adminCorsSource")
    CorsConfigurationSource adminCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://admin.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of(
            "Authorization",
            "Content-Type"
        ));
        cors.setAllowCredentials(true);
        cors.setMaxAge(300L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/admin/**", cors);
        return source;
    }

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(
        HttpSecurity http,
        @Qualifier("apiCorsSource") CorsConfigurationSource apiCors
    ) throws Exception {
        return http
            .securityMatcher("/api/**")
            .cors(cors -> cors.configurationSource(apiCors))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .anyRequest().authenticated())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain adminChain(
        HttpSecurity http,
        @Qualifier("adminCorsSource") CorsConfigurationSource adminCors
    ) throws Exception {
        return http
            .securityMatcher("/admin/**")
            .cors(cors -> cors.configurationSource(adminCors))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
~~~

**Annotations:**

1. Two distinct `CorsConfigurationSource` beans are clearly named.
2. `@Qualifier` guarantees each chain receives the **right bean**.
3. `@Order(1)` and `@Order(2)` define chain evaluation priority. The `/api/**` and `/admin/**` matchers do not overlap, making outcomes predictable.
4. `securityMatcher(...)` selects the scope of **requests entering the chain**. `registerCorsConfiguration(...)` selects the **path-based policy** inside the corresponding source.
5. `cors(cors -> cors.configurationSource(...))` attaches the CORS source explicitly to the chain, without relying on auto-selection between the two beans.
6. `fallbackChain` denies remaining URLs per the example's default authorization rather than leaving an uncovered zone. If the app needs accessible login pages, assets, or health endpoints, design explicit rules accordingly.
7. `authenticated()` does not yet specify a concrete login mechanism. Production configuration requires authentication, granular authorization, CSRF, and session security matching the real model.

**Never disable CSRF just to handle OPTIONS.** Spring Security CORS integration must handle preflights ahead of authentication filters, yet actual `POST`/`PUT` calls using session cookies must still satisfy CSRF protection per design.

### 5.1. Why not just declare two @Beans and use withDefaults?

Two beans of the same type give no hint about which chain should receive which bean. Explicit `configurationSource(...)` in both chains removes that ambiguity. Reading the code, operators can trace directly from chain to source to allowed origins/headers.

### 5.2. Does the fallback chain need CORS configuration?

That depends on the API scope. In this example, the fallback chain grants no new CORS policy; cross-origin requests outside the API/admin paths are not proactively opened for reading through these sources.

If other endpoints must be called from a frontend, declare an intentional policy and chain. Never enable a broad wildcard origin on fallback just to "catch all preflights."

### 5.3. When sharing one source across multiple chains

If both chains want to share a single source that already registers `/api/**` and `/admin/**`, you can pass the same source to both. What matters is that **the chain receiving `OPTIONS` has CORS enabled**, not the bean count. However, two separate sources can make ownership boundaries and testing clearer when API and admin are maintained by different teams.

## 6. Chain selection: ordering, matchers, and the actual OPTIONS request

This is the most common pitfall when splitting security chains.

The browser wants to call:

~~~http
PUT /api/profile HTTP/1.1
Origin: https://app.example.com
Content-Type: application/json
X-CSRF-TOKEN: <csrf-token>
~~~

It may ask first via:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

**The security chain is selected by the incoming request's actual HTTP method — namely `OPTIONS`**, not by the "requested" method inside `Access-Control-Request-Method` if a chain matches on method.

Wrong matcher example for preflight flows:

~~~java
// Matches PUT only; will not automatically receive OPTIONS preflight asking for PUT permission.
http.securityMatcher(request ->
    "PUT".equals(request.getMethod())
        && request.getServletPath().startsWith("/api/")
);
~~~

If only this chain enables `cors(...)`, preflight `OPTIONS /api/profile` falls through to another chain or fallback. The browser may receive 401/403 instead of a valid CORS response.

**Better design:** matching by path `/api/**` is broad enough for both `OPTIONS` preflights and actual `PUT` calls to enter the API chain, then use `authorizeHttpRequests` to enforce method/route authorization where needed.

### 6.1. Order decides when matchers overlap

Suppose:

- Chain A: `securityMatcher("/**")`, `@Order(1)`.
- Chain B: `securityMatcher("/admin/**")`, `@Order(2)`.

Chain A matches before Chain B for almost every request, meaning the admin policy may **never be used**.

Never assume Spring Security automatically picks the "more specific" matcher. With multiple chains, order and matchers decide the result. The safe approach is placing specific chains first and the fallback last:

~~~text
@Order(1): /api/**
@Order(2): /admin/**
@Order(3): fallback (all remaining requests)
~~~

If an admin chain needs higher priority than an API chain due to overlapping patterns, analyze and test precedence rules for each real path.

### 6.2. CORS sources must match paths after gateway rewrites

The frontend may call `https://api.example.com/service/api/profile`, while the gateway forwards `/api/profile` to Spring. If `securityMatcher` and `UrlBasedCorsConfigurationSource` expect different paths than what the application actually receives, the source may return `null` or the chain may miss.

Diagnosis must start from the **actual path seen by Spring after proxy/gateway rewrites**, not guessed from the public URL.

### 6.3. Avoid assuming 403 is always authorization

The CORS processor can reject a preflight with `403 Invalid CORS request` if origin, method, headers, or URL policy fail. Conversely, an actual request can return 403 due to CSRF or missing permissions. Distinguish them by HTTP method and request/response headers, not by status code alone.

## 7. Preflight and actual request flows across two chains

### 7.1. App frontend calls its own API

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

The API chain is selected via `/api/**`. The API source permits `https://app.example.com` to use `POST` and both headers. The response can be:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN
Access-Control-Allow-Credentials: true
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

The browser can then send the actual `POST`. The server must still authenticate the session/token and verify CSRF.

### 7.2. App frontend attempts to read admin API

~~~http
OPTIONS /admin/users HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
~~~

This request enters the **admin chain** due to path `/admin/users`, even though the origin is the regular app frontend. The admin source permits only `https://admin.example.com`, so the preflight is rejected. The browser does not send this flow's actual `POST`.

**Yet this is not authorization:** `curl` or a non-browser HTTP client can still call `/admin/users`, and the server must enforce admin privileges on real requests. CORS only restricts JavaScript from reading cross-origin responses and certain preflighted requests.

### 7.3. Admin frontend calls its own API

~~~http
OPTIONS /admin/users HTTP/1.1
Origin: https://admin.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
~~~

The admin source allows this origin and method. Preflight can succeed, yet the actual `POST /admin/users` must still authenticate and authorize the user-creation action.

### 7.4. Admin frontend mistakenly calls regular API

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://admin.example.com
Access-Control-Request-Method: PUT
~~~

The request enters the API chain; the API source does not permit `https://admin.example.com`. Therefore, it is rejected by the **API policy**, even though the admin page is an allowed origin in the admin policy.

Never treat an origin allowed in one chain as "allowed across the entire application."

## 8. Credentials and trust boundaries between chains

When an API uses cookies/sessions and the frontend calls:

~~~javascript
fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

The browser requires the actual CORS response to specify an **explicit** origin matching the request, along with `Access-Control-Allow-Credentials: true`. Never use:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

trying to grant access under credentials mode `include`.

In a multi-source setup, ask yourself:

- Does the API source accidentally permit the admin or preview origin?
- Does the admin source accidentally permit regular user frontend origins?
- Is there a `https://*.example.com` pattern covering subdomains controlled by users/partners?
- Does a gateway or standalone filter reflect every `Origin`, bypassing per-chain allowlists?
- Do 401/403/500 responses from each chain carry consistent CORS headers when the frontend needs to read statuses?

Cookies are sent according to Fetch credentials mode and cookie rules (`SameSite`, `Secure`, Domain/Path, browser policy), not attached by the CORS source itself. Two cross-origin frontends may still be **same-site**; a dangerous subdomain can receive cookies on same-site requests if allowed by the browser. Hence, never open wildcard origin patterns carelessly with `allowCredentials(true)`.

### 8.1. Do not confuse per-chain sources with tenant access control

If `/api/tenants/{id}/orders` shares one chain and one origin, CORS does not check whether the user has rights to that tenant ID. That remains the server's authentication/authorization responsibility. Never use `Origin` as proof of a verified tenant or user.

## 9. Complete configuration on Reactive / Spring WebFlux

WebFlux uses `SecurityWebFilterChain`, `ServerHttpSecurity`, and CORS sources from the `org.springframework.web.cors.reactive` package. Never import Servlet's `CorsConfigurationSource` by mistake.

Example with two Reactive sources/chains using the same `/api/**` and `/admin/**` boundaries:

~~~java
import java.util.List;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class MultiChainReactiveCorsConfiguration {

    @Bean("apiReactiveCorsSource")
    CorsConfigurationSource apiReactiveCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"
        ));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean("adminReactiveCorsSource")
    CorsConfigurationSource adminReactiveCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://admin.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(300L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/admin/**", cors);
        return source;
    }

    @Bean
    @Order(1)
    SecurityWebFilterChain apiWebChain(
        ServerHttpSecurity http,
        @Qualifier("apiReactiveCorsSource") CorsConfigurationSource source
    ) {
        return http
            .securityMatcher(ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .cors(cors -> cors.configurationSource(source))
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/public/**").permitAll()
                .anyExchange().authenticated())
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain adminWebChain(
        ServerHttpSecurity http,
        @Qualifier("adminReactiveCorsSource") CorsConfigurationSource source
    ) {
        return http
            .securityMatcher(ServerWebExchangeMatchers.pathMatchers("/admin/**"))
            .cors(cors -> cors.configurationSource(source))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .build();
    }

    @Bean
    @Order(3)
    SecurityWebFilterChain fallbackWebChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().denyAll())
            .build();
    }
}
~~~

Similarities with Servlet:

- Each chain **explicitly** binds the right `CorsConfigurationSource` via `configurationSource(...)`.
- Path-based matchers keep `OPTIONS` preflights and actual requests within the same chain's scope.
- `@Order` prioritizes specific chains before the fallback.
- `allowCredentials(true)` applies only with specific trusted origins.
- CORS does not replace user checks or CSRF on actual requests.

Differences:

- WebFlux uses `ServerWebExchange`, `SecurityWebFilterChain`, and `ServerWebExchangeMatchers`.
- The CORS source is `org.springframework.web.cors.reactive.CorsConfigurationSource`.
- If using a standalone `CorsWebFilter` outside the security chain, control WebFilter ordering and avoid handling CORS in multiple places simultaneously.

**Practical note:** these snippets are complete examples of **binding CORS sources per chain**, not complete login/session/token configurations. Add authentication, session cookies, and CSRF appropriate to your project, then test end-to-end.

## 10. Integration with Spring MVC, WebFlux handlers, and other CORS layers

An application may already declare CORS on a controller:

~~~java
@CrossOrigin(origins = "https://app.example.com")
@GetMapping("/api/products")
public List<Product> products() {
    // ...
}
~~~

or globally in MVC:

~~~java
@Override
public void addCorsMappings(CorsRegistry registry) {
    registry.addMapping("/api/**")
        .allowedOrigins("https://app.example.com");
}
~~~

Spring Security can integrate CORS with MVC when configured appropriately, particularly when no separate `CorsConfigurationSource` is supplied. However, once Security chains attach explicit sources, do not assume MVC annotations/global config remain the sole policy governing requests.

WebFlux has an analogous mechanism via `WebFluxConfigurer` and `@CrossOrigin`; when using explicit Reactive CORS sources on chains, coordinate how they interact.

### 10.1. Overlap does not make CORS "stricter"

Suppose the admin security chain allows only `https://admin.example.com`, yet a gateway reflects every `Origin` or a shared `CorsFilter` uses a wildcard. Depending on order, responses may carry duplicate headers, wrong-policy headers, or mislead operators about the real trust boundary.

Therefore, clarify:

1. Which layer is the **authoritative CORS policy source** for each URL group?
2. Does the gateway handle preflights itself or forward them to Spring?
3. Which filter/handler attaches response headers?
4. Do these policies share the same allowlist and credentials handling?
5. When a request hits an unexpected chain, what is the final response in the browser?

Not every setup with two handlers **always** emits duplicate headers — one handler may skip if the header is already set — yet overlapping designs make ordering and CORS permissions hard to audit. One clear, tested path is always better.

### 10.2. Can multiple sources be used in one chain?

A chain is typically configured with one CORS source passed into the DSL. If you need multiple policies by URL, that source can be a `UrlBasedCorsConfigurationSource` with multiple path registrations, or a custom `CorsConfigurationSource` with clear selection logic.

**Never** assume declaring multiple beans makes CORS automatically merge them into a combined list. If coordination logic is needed, design it explicitly, control precedence, and test when paths/policies overlap.

## 11. Servlet testing: which chain actually handles preflight?

A good policy must prove at least four things:

- The app origin is allowed to call `/api/**`.
- The admin origin is allowed to call `/admin/**`.
- The app origin is **not** granted CORS access to `/admin/**`.
- The admin origin is **not** granted CORS access to `/api/**`.

### 11.1. Test matrix

With the Servlet configuration from section 5:

| Path | Origin | Actual method queried | Expected outcome |
| --- | --- | --- | --- |
| `/api/orders` | `https://app.example.com` | `POST` | Valid preflight if headers match |
| `/api/profile` | `https://app.example.com` | `PUT` | Valid preflight if headers match |
| `/api/orders` | `https://admin.example.com` | `POST` | Origin rejected by API source |
| `/admin/users` | `https://admin.example.com` | `POST` | Valid preflight if headers match |
| `/admin/users` | `https://app.example.com` | `POST` | Origin rejected by Admin source |
| `/admin/users` | `https://admin.example.com` | `PUT` | Method rejected; Admin disallows PUT |
| `/api/orders` | `https://app.example.com` | `DELETE` | Method rejected; API disallows DELETE |
| `/api/orders` | `https://app.example.com` | `POST` and `x-admin-override` | Header not in allowlist rejected |
| `/other/path` | `https://app.example.com` | `POST` | Outside declared CORS sources |

The "rejected" rows describe **preflights**. For requests not needing a preflight, the browser may already send the actual request before blocking JavaScript from reading the response; CORS is not a mechanism that blocks every connection to the server.

### 11.2. MockMvc tests

With Spring Boot, Spring Security, and the two sources/chains from section 5, an illustrative integration suite:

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
class MultiChainServletCorsTest {

    @Autowired
    MockMvc mvc;

    @Test
    void apiChainAllowsAppOrigin() throws Exception {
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
    void adminChainAllowsAdminOrigin() throws Exception {
        mvc.perform(options("/admin/users")
                .header("Origin", "https://admin.example.com")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers", "content-type"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin", "https://admin.example.com"));
    }

    @Test
    void apiChainRejectsAdminOrigin() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://admin.example.com")
                .header("Access-Control-Request-Method", "POST"))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminChainRejectsAppOrigin() throws Exception {
        mvc.perform(options("/admin/users")
                .header("Origin", "https://app.example.com")
                .header("Access-Control-Request-Method", "POST"))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminChainRejectsPutMethod() throws Exception {
        mvc.perform(options("/admin/users")
                .header("Origin", "https://admin.example.com")
                .header("Access-Control-Request-Method", "PUT"))
            .andExpect(status().isForbidden());
    }
}
~~~

These tests assume Spring's default CORS processor handles preflights (200 on success, typically 403 when invalid). This is an **unexecuted example on a hypothetical project**; if gateways/custom filters alter statuses, update expectations while still asserting that the browser is not granted CORS permissions on rejected cases.

**Add actual-request tests:** after a successful preflight, an actual `POST /admin/users` without admin privileges must still be rejected by authentication/authorization. Passing preflight alone **does not prove the endpoint is protected**.

### 11.3. Testing a chain matcher that previously matched POST only

An important regression test when security matchers previously matched on method:

~~~java
@Test
void preflightForPostStillEntersApiCorsChain() throws Exception {
    mvc.perform(options("/api/orders")
            .header("Origin", "https://app.example.com")
            .header("Access-Control-Request-Method", "POST"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Access-Control-Allow-Origin", "https://app.example.com"));
}
~~~

If the matcher only matches HTTP POST, this test catches `OPTIONS` falling into the wrong chain. Using `securityMatcher("/api/**")` lets preflights be processed in the right chain without arbitrary authentication exemptions.

## 12. Reactive testing with WebTestClient

With the WebFlux configuration from section 9, the corresponding test utility is `WebTestClient`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.http.HttpHeaders.*;

@SpringBootTest
@AutoConfigureWebTestClient
class MultiChainReactiveCorsTest {

    @Autowired
    WebTestClient client;

    @Test
    void appOriginPassesApiPreflight() {
        client.options()
            .uri("/api/orders")
            .header(ORIGIN, "https://app.example.com")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .header(ACCESS_CONTROL_REQUEST_HEADERS,
                "content-type,x-csrf-token")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                ACCESS_CONTROL_ALLOW_ORIGIN, "https://app.example.com");
    }

    @Test
    void adminOriginPassesAdminPreflight() {
        client.options()
            .uri("/admin/users")
            .header(ORIGIN, "https://admin.example.com")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                ACCESS_CONTROL_ALLOW_ORIGIN, "https://admin.example.com");
    }

    @Test
    void appOriginCannotReadAdminPreflight() {
        client.options()
            .uri("/admin/users")
            .header(ORIGIN, "https://app.example.com")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void adminOriginCannotReadApiPreflight() {
        client.options()
            .uri("/api/orders")
            .header(ORIGIN, "https://admin.example.com")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

This is also an **unexecuted illustrative test suite**. `WebTestClient` checks HTTP responses in the Reactive application but does not enforce full browser SOP/CORS, third-party cookie restrictions, or preflight caching. End-to-end testing needs a real browser at the exact origin and the actual gateway path.

## 13. Debugging with curl and DevTools

### 13.1. Checking API preflight

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Expected: the API source permits origin `https://app.example.com` and supports the corresponding headers/method.

### 13.2. Testing another chain's origin

~~~bash
curl -i -X OPTIONS "https://api.example.com/admin/users" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST"
~~~

The request enters the **admin chain** by path, yet the app origin is not in the Admin source. Confirm the response does not grant CORS permission to the app origin.

### 13.3. Testing the valid admin origin

~~~bash
curl -i -X OPTIONS "https://api.example.com/admin/users" \
  -H "Origin: https://admin.example.com" \
  -H "Access-Control-Request-Method: POST"
~~~

If it succeeds, inspect the actual `Access-Control-Allow-Origin` and `Access-Control-Allow-Methods`.

`curl` only simulates HTTP; it has no browser SOP/CORS and can set arbitrary `Origin` values. Thus `curl` seeing a response never means JavaScript from an arbitrary origin can read the body.

### 13.4. DevTools workflow

1. Open Network on the real frontend; find the `OPTIONS` preflight and matching actual request.
2. Identify URL path, `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
3. Check the **selected chain**: matcher and `@Order` applying to the actual `OPTIONS` request.
4. Inspect the source used by the chain via `cors.configurationSource(...)`; check path registrations and allowlists.
5. Check the preflight response. HTTP 200 is **not enough** if matching CORS headers are missing.
6. If preflight passes, inspect the actual request and 401/403/500 responses; verify authentication, authorization, and CSRF remain active.
7. If cookies are missing, investigate Fetch `credentials` along with `SameSite`, `Secure`, Domain/Path, and browser policies.
8. If errors appear only behind a gateway/CDN, compare responses before and after the proxy, especially `OPTIONS` routing and duplicate headers.

## 14. Typical bugs with multiple sources and chains

| Symptom | Cause to check | Action |
| --- | --- | --- |
| Adding a second CORS bean breaks preflights | Spring Security does not auto-pick one `CorsConfigurationSource` among multiple beans | Specify `configurationSource(...)` per chain |
| Only API works, admin OPTIONS returns 401 | Admin chain lacks CORS or is blocked by another filter | Check admin chain matcher and CORS DSL |
| Admin request receives API policy | Overlapping `@Order`/matcher; fallback comes first; wrong source wired | Test chain selection and `@Qualifier` |
| OPTIONS asking for PUT hits fallback | API chain matcher matches HTTP PUT only | Match chain by path so it covers OPTIONS too |
| OPTIONS 200 yet browser reports error | Missing `Access-Control-Allow-Origin`/Methods/Headers or credentials | Compare preflight response with request |
| Preflight 403 `Invalid CORS request` | Origin/method/header/path mismatch | Inspect the actual chain's `CorsConfiguration` |
| Preflight succeeds, actual PUT returns 403 | CSRF or authorization failure on actual request | Check session/token, CSRF, endpoint permissions |
| Response has multiple `Access-Control-Allow-Origin` headers | Gateway/filter/MVC/Security all process CORS | Unify the CORS source for final responses |
| App origin reads admin data in browser | Admin source too broad or gateway reflects Origin | Tighten allowlist, inspect credentials and returned data |
| Requests outside `/api/**`/`/admin/**` get unexpected CORS | Global MVC/WebFlux policy or wildcard fallback filter exists | Inventory every place emitting CORS headers |
| Local dev breaks suddenly after port change | Port is part of origin, missing from allowlist | Declare exact dev origin; never open production wildcards |
| Request reaches backend with different path than public URL | Gateway path rewrite breaks matcher/source alignment | Check received internal URL and route mappings |
| Intermittent issues through cache | Missing `Vary: Origin`, cache mixes origin/user, inconsistent instances | Inspect cache keys, response headers, and deployments |
| Cookies not sent despite valid CORS | Fetch defaults to `same-origin` or cookie policy blocks | Inspect browser Cookies and credentials mode |

### 14.1. A rule for reading failures

**Separate two failures:**

- **CORS/preflight failure:** the browser does not send the actual request after a blocked preflight; inspect policy/chain/filter/gateway.
- **Actual request rejected by Security:** the browser already sent the actual request, yet it lacked authentication/authorization/CSRF. If the actual response's CORS headers are valid, JavaScript can read HTTP 401/403.

CORS sources and security chains must cooperate, yet CORS should never be used to "patch" a real authorization flaw.

## 15. Multi-source configuration checklist

- [ ] Clear justification exists for multiple `CorsConfigurationSource` beans; if one URL-based source suffices, avoid unnecessary complexity.
- [ ] Each source has a clear name and explicit path/origin/method/header scope.
- [ ] Each relevant chain binds its source via `cors(cors -> cors.configurationSource(...))` instead of relying on auto-selection among multiple beans.
- [ ] When injecting by interface type, `@Qualifier` specifies the exact bean to prevent mixing up sources.
- [ ] `@Order` precedence is verified; specific matchers come before fallback.
- [ ] `OPTIONS` preflights route to a chain with CORS handled early enough, never missed by method-only matchers.
- [ ] App origin is not granted CORS permissions on admin, and vice versa, unless intentionally designed.
- [ ] Requests outside API scope do not accidentally inherit a wildcard global CORS policy.
- [ ] Personal data and session cookies are never exposed broadly via `allowedOriginPatterns("*")`.
- [ ] MVC/WebFlux handler CORS, standalone filters, and gateways do not conflict with per-chain sources.
- [ ] Actual requests still enforce authentication, authorization, CSRF, and session protection.
- [ ] Positive/negative preflight and actual response tests exist, including 401/403, cookies, and DevTools checks.
- [ ] Proxy path rewrites, `Vary: Origin` caching, and all production instances are verified.

## 16. Applied questions with answers

**Scenario A.** The app defines `apiCorsSource` and `adminCorsSource`, both `CorsConfigurationSource` beans. Both `SecurityFilterChain` beans only call `http.cors(Customizer.withDefaults())`. What can happen?

**Answer:** Spring Security has no unambiguous automatic way to pick the right source for each chain. Explicitly wire `configurationSource(apiCors)` and `configurationSource(adminCors)`, then test.

**Scenario B.** A fallback chain `securityMatcher("/**")` has `@Order(1)`; the admin chain has `@Order(2)`. Why does the admin source never take effect?

**Answer:** Fallback matches the request first, so the admin chain is never selected. Give specific chains higher priority (lower order numbers) and put fallback last.

**Scenario C.** A chain matches only HTTP `POST`, yet the frontend sends a JSON `POST` needing a preflight. Where does the preflight go?

**Answer:** The preflight is HTTP `OPTIONS`, so it does not match a `POST`-only matcher. Ensure `OPTIONS` and actual requests both get CORS handling in the right scope, usually via path-based matchers.

**Scenario D.** Frontend `https://admin.example.com` calls `/api/orders`. Because it is allowed in the admin source, is it granted CORS on the API path?

**Answer:** No. `/api/orders` enters the API chain and API source; it must match the API policy. Admin path CORS permissions are not inherited.

**Scenario E.** The API source allows `POST`, yet an actual `POST` lacks a CSRF token and gets 403. Should `POST` be added to `allowedMethods` again?

**Answer:** No. CORS already permitted the preflight; the failure is CSRF or authorization on the actual request.

**Scenario F.** The Spring Security admin chain rejects the app origin, yet the gateway returns `Access-Control-Allow-Origin` echoing every incoming `Origin`. Is this safe?

**Answer:** No. CORS policies overlap and can unintentionally alter response read permissions; establish one consistent final policy and never reflect arbitrary origins, especially with credentials.

**Scenario G.** With WebFlux, can Servlet's `org.springframework.web.cors.UrlBasedCorsConfigurationSource` be used for `ServerHttpSecurity.cors(...)`?

**Answer:** No. WebFlux uses CORS sources from `org.springframework.web.cors.reactive` operating on `ServerWebExchange`.

**Scenario H.** Two chains with separate CORS configurations pass in MockMvc, yet through a CDN some responses return different headers. Where should investigation start?

**Answer:** Compare HTTP requests/responses directly at the backend vs. through the CDN, especially `OPTIONS`, path rewrites, cache keys, `Vary: Origin`, and CORS headers injected by the gateway. In-app unit/integration tests do not simulate external layers.

---

**Remember:** **The security chain selects which filters handle a request; `CorsConfigurationSource` selects which CORS policy applies to that request.** When multiple sources exist, bind sources **explicitly per Servlet `SecurityFilterChain` or Reactive `SecurityWebFilterChain`**, and govern `@Order`, matchers, and `OPTIONS` preflight requests. Test not only permitted frontends but also cross-access between API groups. CORS lets browsers read responses; authentication, authorization, CSRF, and session protection remain independent server-side security responsibilities.
