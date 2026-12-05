# RequestMatcher and ServerWebExchangeMatcher by Application Model

> **Chapter:** Applied Security Architecture  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection in Spring Security on both Servlet and Reactive WebFlux.  
> **Focus:** Using matchers to cleanly partition **which requests belong to which security chain** and **which security rules apply**, while avoiding protection gaps when systems combine browser sessions, Bearer token APIs, multiple servlets, WebFlux functional endpoints, or reverse proxies.

## 1. What Will You Achieve?

After this lesson, you will be able to:

1. Explain the contracts of Servlet `RequestMatcher` and WebFlux `ServerWebExchangeMatcher`, including inputs and match results.
2. Distinguish **chain-selection matchers** from **authorization matchers**, **CSRF matchers**, **CORS handling**, and **handler/router matchers**.
3. Design specialized chains and fallbacks for cookie-based browser login, Bearer-only APIs, internal services, and WebFlux APIs.
4. Determine how URL paths, HTTP methods, context paths, servlet paths, trailing slashes, encoding, gateway rewrites, and `OPTIONS` preflights affect matcher outcomes.
5. Know when `MvcRequestMatcher` / Spring MVC-aware matchers are needed, when to use explicit path matchers, and how to avoid mismatches with the router.
6. Configure Spring MVC/Servlet with `HttpSecurity` and WebFlux with `ServerHttpSecurity` using chain-appropriate CSRF/CORS/headers/session policies.
7. Write positive and negative tests for chain boundaries, including near-match paths and unauthenticated requests.
8. Diagnose requests hitting the wrong chain, returning `302` instead of `401`, returning unexpected `403`, or slipping outside Spring Security's scope.

## 2. Which Question Does a Matcher Answer?

A matcher is **a predicate determining whether an HTTP request belongs to a given group**.

| Stack | Interface | Input | Output |
|---|---|---|---|
| **Servlet** | `org.springframework.security.web.util.matcher.RequestMatcher` | `HttpServletRequest` | `boolean matches(HttpServletRequest)` |
| **WebFlux** | `org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher` | `ServerWebExchange` | `Mono<MatchResult> matches(ServerWebExchange)` |

A `RequestMatcher` can inspect the path, HTTP method, servlet path, or other request properties. A `ServerWebExchangeMatcher` performs the equivalent work reactively, returning an asynchronous result and optionally exposing path-extracted variables in `MatchResult`.

**A matcher does not inherently authenticate or authorize.** It merely identifies where a rule or chain applies; the attached policy decides whether to allow, deny, or run a filter.

For example, these two statements are completely different:

- "This request **belongs to the API chain** because its path matches `/api/**`."
- "Inside the API chain, `GET /api/catalog/**` **is publicly allowed by authorization**."

A request can enter the API chain and still be blocked by CSRF/CORS/authentication/authorization. Conversely, if it **enters no security chain at all**, no chain security filters have a chance to protect it.

### 2.1. Four Places Where Matchers Commonly Appear

| Location | Servlet | WebFlux | Meaning |
|---|---|---|---|
| **Select security chain** | `http.securityMatcher(...)` | `http.securityMatcher(...)` | Determines whether the **entire chain** applies to the request. |
| **Authorization** | `authorizeHttpRequests(...requestMatchers(...))` | `authorizeExchange(...pathMatchers(...) / matchers(...))` | Evaluates access rules inside the selected chain. |
| **CSRF** | `csrf(...requireCsrfProtectionMatcher(...) / ignoringRequestMatchers(...))` | `csrf(...requireCsrfProtectionMatcher(...) / ... version-dependent API)` | Selects requests requiring a CSRF token; **separate** from authorization. |
| **Router/handler** | Spring MVC handler mapping | WebFlux annotated controller / functional router | Selects the business handler; may use matching rules subtly different from security matchers. |

CORS also has its own path-based scope and `Origin`/method/header policies; it can terminate preflight requests **before** authentication or authorization runs. Do not confuse chain-level matchers with CORS policy.

## 3. Two Levels of Request Selection: Order Is Part of Security Policy

In Servlet, `FilterChainProxy` evaluates `SecurityFilterChain` beans in order and picks the **first matching chain**. In WebFlux, `WebFilterChainProxy` does the same for `SecurityWebFilterChain`.

Once a chain is selected, **only that chain's security filters** execute. If multiple chains match, Spring Security never merges their configurations.

```mermaid
flowchart TD
    R["HTTP request"] --> P["FilterChainProxy / WebFilterChainProxy"]
    P --> C1{"Chain 1: /api/admin/** ?"}
    C1 -- "Yes" --> S1["Select Admin API chain"]
    C1 -- "No" --> C2{"Chain 2: /api/** ?"}
    C2 -- "Yes" --> S2["Select API chain"]
    C2 -- "No" --> C3{"Chain 3: fallback ?"}
    C3 -- "Yes" --> S3["Select Browser / fallback chain"]
    C3 -- "No" --> NONE["No matching security chain"]
    S1 --> A1["Evaluate chain 1 CORS / CSRF / authentication / authorization"]
    S2 --> A2["Evaluate chain 2 policy"]
    S3 --> A3["Evaluate chain 3 policy"]
    A1 --> D["Proceed or return error"]
    A2 --> D
    A3 --> D
```

Crucial statement: **`@Order` orders chains relative to each other; it does not alter filter order inside a chain.** Filter order is determined by Spring Security and configured extensions.

### 3.1. Example: General Chain Shadowing Specialized Chain

```text
@Order(1)  securityMatcher("/**")       → Browser chain
@Order(2)  securityMatcher("/api/**")   → Bearer API chain
```

`GET /api/orders` matches both; the Browser chain at the top wins. The outcome may be a login redirect (302) instead of the API Bearer entry point (401), or `POST /api/orders` blocked by Browser CSRF.

A better ordering:

```text
@Order(1)  securityMatcher("/api/**")   → Bearer API chain
@Order(2)  fallback (match every request) → Browser chain
```

**Never just flip `@Order` to fix one URL** and neglect near-match URLs or the rest of the application's HTTP surface. Write tests covering both specialized chains and the fallback.

### 3.2. Authorization Rules Are Ordered Too

Inside a chain, `authorizeHttpRequests` / `authorizeExchange` matchers are evaluated in declared order. Specific rules must precede general rules:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .requestMatchers("/assets/**").permitAll()
    .anyRequest().authenticated())
```

If `anyRequest().authenticated()` comes first, the admin rule after it never decides requests already caught by the catch-all rule. Both **chain selection** and **rule selection** require dedicated tests.

### 3.3. `permitAll`, `denyAll`, and "Ignoring" Are Three Different Things

- `permitAll()`: authorization allows the request if it reaches that rule; other filters such as HTTP firewall, CSRF, CORS, and security header writers can still run.
- `denyAll()`: authorization denies the request at that rule; earlier filters can still run.
- Servlet `web.ignoring()` or a request matching no security chain: Spring Security chain filters are skipped, including the corresponding header writer.
- In WebFlux, if no `SecurityWebFilterChain` matches, the request continues without the security WebFilters of those chains.

**Do not use `permitAll` as a trick to "turn off Spring Security"; do not use `web.ignoring` to resolve CSRF or CORS errors.** For public assets that still need security headers, `permitAll` is usually the right choice.

## 4. Application Model Determines How Matchers Are Partitioned

Before writing code, map out HTTP resource groups, clients, and credential types:

| Model | Typical requests | Credential | Appropriate chain partitioning | CSRF / CORS / headers |
|---|---|---|---|---|
| **Traditional MVC** | `/login`, `/profile`, `/admin/**` | Form login + session cookie | Browser chain + fallback | Keep CSRF on unsafe methods; CSP/HSTS and cookie attributes; CORS only when needed |
| **Bearer-only REST API** | `/api/**` | Bearer JWT header | Dedicated API chain ahead of browser | Required CORS allowlist; CSRF may be disabled **if not trusting browser-sent credentials**; API-appropriate headers |
| **Cookie-authenticated SPA** | `/api/**` and `/ui/**` | Browser auto-sent cookie | Shared or dedicated chain with CSRF | CSRF still required for unsafe methods; credentialed CORS for exact origins; `SameSite`/`Secure` |
| **Internal API** | `/internal/**` | mTLS/service JWT per system | Separate chain or prefix-scoped authorization | Enforce at network/gateway and app; restrict origins if needed; never assume "internal = safe" |
| **Webhook** | `POST /webhooks/**` | Provider signature | Dedicated path + method matcher, signature verification | CSRF exemption **strictly scoped** when no browser credentials are used; verify signatures/replay |
| **Multi-tenant** | `/tenants/{id}/**` | Authentication + tenant membership | Matcher identifies resource zone; business authorization checks membership | Never trust tenant ID from URL/headers without verifying against principal |
| **WebFlux functional API** | `/api/v2/**` | JWT or cookie per design | `ServerWebExchangeMatcher` and reactive fallback | Security matchers must cover both annotated controllers and `RouterFunction` routes |
| **Management/Actuator** | `/actuator/**` or separate port | Ops credentials/network policy | Identify **actual application context/port**, then choose chain | Do not assume main app chain protects a separate management context |

**No single matcher fits every architecture.** Separate chains make sense when **filter policies differ** (e.g., Bearer API without session cookies vs. browser needing CSRF). If two URL groups differ only in authority while sharing CSRF/session/CORS/headers, one chain with distinct `requestMatchers`/`pathMatchers` rules often suffices.

## 5. Servlet: Reading `RequestMatcher` and Paths Correctly

`RequestMatcher.matches(HttpServletRequest request)` can inspect path or method. Yet the path seen by a matcher does not necessarily match the raw URL typed into the browser.

Suppose the browser calls:

```http
GET /portal/api/orders?sort=desc HTTP/1.1
Host: app.example.com
```

If the web application is deployed under **context path `/portal`**, many Spring Security path matchers inspect the **application-internal path** such as `/api/orders`. A `securityMatcher("/api/**")` rule is typically written relative to the app path, **without** manually prepending `/portal`. However, always check the matcher type, Servlet configuration, and version.

### 5.1. Servlet Path Components

| Property | Example with context `/portal` and servlet mapping `/mvc/*` | Role |
|---|---|---|
| `request.getRequestURI()` | `/portal/mvc/admin/users` | Full URI including context path; error-prone with manual `startsWith`. |
| `request.getContextPath()` | `/portal` | Application deployment prefix in container. |
| `request.getServletPath()` | `/mvc` (depends on mapping/dispatch) | Servlet mapping segment; matchers must account for it in multi-servlet apps. |
| `request.getPathInfo()` | `/admin/users` (depends on mapping) | Path portion beyond servlet path; may be null. |
| `request.getQueryString()` | `sort=desc` | Query parameters; **not part of path matchers by default**. |

Never write:

```java
// Unsafe matching idea example:
request.getRequestURI().startsWith("/api")
```

It breaks under a context path and falsely matches `/api2` or `/api-admin`. Use framework matchers designed for Servlet/MVC and test boundary paths.

### 5.2. Picking Matchers Aligned with MVC Routing

When using Spring MVC, URLs are routed by `HandlerMapping` and MVC pattern rules. Some Spring Security matchers integrate with MVC's path interpretation; others apply standalone pattern matching. What matters is that **security matchers and MVC routing agree on which resource a request reaches**.

For example, when a project uses `MvcRequestMatcher` (an API present in applicable Spring Security lines), you can supply `HandlerMappingIntrospector` and declare a servlet path:

```java
@Bean
@Order(1)
SecurityFilterChain mvcAdminChain(
        HttpSecurity http,
        HandlerMappingIntrospector introspector) throws Exception {

    MvcRequestMatcher.Builder mvc =
        new MvcRequestMatcher.Builder(introspector)
            .servletPath("/mvc");

    return http
        .securityMatcher(mvc.pattern("/admin/**"))
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasRole("ADMIN"))
        .build();
}
```

**Context for this example:** `DispatcherServlet` is mapped at `/mvc`, and the app has a fallback chain protecting everything else. `MvcRequestMatcher` and its builder API may not be recommended or identical across every Spring Security version; on versions using `PathPatternRequestMatcher`, use its matching builder/`servletPath` and test against real Servlet mappings. The core lesson is **never ignore `servletPath` in multi-servlet applications**.

Imports when using `MvcRequestMatcher`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.web.servlet.handler.HandlerMappingIntrospector;
import org.springframework.security.web.servlet.util.matcher.MvcRequestMatcher;
```

Do not overwrite the API/browser configuration below with this snippet; it is a standalone illustration for multi-servlet setups.

### 5.3. Do Not Treat `AntPathRequestMatcher` as Future-Proof

Different Spring Security versions reference `AntPathRequestMatcher`, `MvcRequestMatcher`, or `PathPatternRequestMatcher`. Support/deprecation status and default matching engines evolve across framework releases. When maintaining a project:

1. Check your actual Spring Security/MVC version and available matcher APIs.
2. Pick path matching consistent with your application's handler mapping.
3. Avoid hand-slicing or decoding URIs with string operations without understanding proxy, container, and URL normalization.
4. Add integration tests for boundary paths, special paths, and protected HTTP methods.

**Durable rule:** use DSL `securityMatcher`/`requestMatchers` for standard cases, and implement custom matchers only when business conditions truly demand them and tests verify them.

## 6. Servlet Sample: Bearer API and Browser Session

Assume a Spring MVC application with these URL groups:

- `GET /api/catalog/**`: public read.
- `GET /api/orders/**`: requires authenticated JWT.
- `POST /api/orders`: requires JWT with scope `orders.write`.
- `/profile` and `/admin/**`: browser session/form login; unsafe methods require CSRF token.
- `/assets/**` and `/login`: public yet still traverse the browser security chain.
- Non-API URLs: browser fallback requiring authentication.

Illustrative Spring Security configuration on Servlet:

```java
package example.security;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebSecurity
public class ServletMatcherSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            // CHAIN-LEVEL MATCHER: covers GET/POST/OPTIONS of /api/**.
            .securityMatcher("/api/**")
            .cors(cors -> cors.configurationSource(apiCors()))
            // Safe only when the API trusts only Bearer headers,
            // not cookies/browser-attached credentials.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                // AUTHORIZATION-LEVEL MATCHERS:
                .requestMatchers(HttpMethod.GET, "/api/catalog/**")
                    .permitAll()
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        return http
            // No securityMatcher declared: fallback for all other URLs.
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }

    @Bean
    CorsConfigurationSource apiCors() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://client.example.com"));
        cors.setAllowedMethods(
            List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(
            List.of("Authorization", "Content-Type"));
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

To run, the project needs OAuth2 Resource Server/JWT dependencies and a suitable JWT decoder (such as `issuer-uri` configuration). The browser chain needs a user store or authentication provider, and business endpoints must exist. This sample illustrates matchers and policies only; it does not provision users, tokens, or controllers.

### 6.1. Why Does the Chain Matcher Use `/api/**` Instead of Only `POST /api/**`?

If the API chain matched only POST while a browser frontend sends an `OPTIONS /api/orders` preflight, that OPTIONS request could fall into the browser fallback and return 302/401/403 due to the wrong entry point or CORS policy.

Here, **all HTTP methods on `/api/**`** enter the same API chain; inner rules then restrict methods and authorities. `CorsFilter` handles valid preflights before authentication filters run.

**Not every OPTIONS is a preflight:** only OPTIONS requests carrying the required `Origin` and `Access-Control-Request-Method` headers qualify as CORS preflights. Plain OPTIONS requests remain subject to configured authorization rules.

### 6.2. A Public GET Matcher Does Not Disable Authentication Filters

`GET /api/catalog/items` without a token reaches the handler via `permitAll()`. However, if a client sends a malformed Bearer token, the Resource Server authentication filter can return **401** before the public rule is evaluated.

Similarly, `POST /profile` in the browser chain missing CSRF can return **403** even with a valid session. `permitAll()` and authorization matchers do not replace other defense layers.

### 6.3. Method-Specific Matchers Can Leave Alternate Paths to the Same Action

Suppose an order-creation endpoint is configured as:

```java
.requestMatchers(HttpMethod.POST, "/api/orders")
    .hasAuthority("SCOPE_orders.write")
.anyRequest().authenticated()
```

If a handler later accepts `PUT /api/orders` or `PATCH /api/orders` with the same state-changing effect, those new methods require only `authenticated()` and **do not require `orders.write`** under the rules above. That is a policy gap even though the API chain still covers the request.

Inventory all HTTP methods actually accepted by handlers, add matching rules, or structure authorization around resource/method groups. Never guess dangerous methods from endpoint names alone.

## 7. WebFlux: `ServerWebExchangeMatcher` and Reactive Paths

In WebFlux, the security proxy is `WebFilterChainProxy` and chain-level matchers accept `ServerWebExchange`. Component types differ from Servlet:

| Responsibility | Servlet | WebFlux |
|---|---|---|
| Chain matcher | `RequestMatcher` | `ServerWebExchangeMatcher` |
| Selected chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Builder API | `HttpSecurity` | `ServerHttpSecurity` |
| Matcher DSL | `requestMatchers(...)` | `pathMatchers(...)`, `matchers(...)` |
| Security context | `SecurityContextHolder` (typically thread-bound) | `ReactiveSecurityContextHolder` (Reactor Context) |
| HTTP request | `HttpServletRequest` | `ServerWebExchange.getRequest()` |
| Match method | `boolean matches(...)` | `Mono<MatchResult> matches(...)` |

**Reactive matchers must be non-blocking**, returning publishers per contract and avoiding `.block()` or detached `.subscribe()`. Matchers execute on virtually every request; querying databases or networks to pick a chain introduces latency and weakens security boundaries. For tenant/resource permissions, enforce authentication and authorization in the proper layers rather than querying untrusted data inside matchers.

### 7.1. WebFlux Path Matchers

Using `ServerWebExchangeMatchers` factories:

```java
ServerWebExchangeMatcher apiMatcher =
    ServerWebExchangeMatchers.pathMatchers("/api/**");

ServerWebExchangeMatcher publicCatalogGet =
    ServerWebExchangeMatchers.pathMatchers(
        HttpMethod.GET, "/api/catalog/**");
```

The first matcher checks path; the second checks both `GET` method and path. The result is a `Mono<MatchResult>`, which can carry extracted path variables if supported by the matcher.

WebFlux's authorization DSL offers convenient shorthand:

```java
.authorizeExchange(auth -> auth
    .pathMatchers(HttpMethod.GET, "/api/catalog/**")
        .permitAll()
    .pathMatchers("/api/admin/**")
        .hasRole("ADMIN")
    .anyExchange().authenticated())
```

Distinguish the `pathMatchers(...)` method inside the authorization DSL from `ServerWebExchangeMatchers.pathMatchers(...)`, which constructs a matcher object to pass into `securityMatcher(...)`.

### 7.2. Annotated Controllers and Functional Routers

WebFlux supports both:

```java
@RestController
@RequestMapping("/api")
class OrdersController {
    @GetMapping("/orders")
    Mono<String> orders() { return Mono.just("orders"); }
}
```

and functional routing:

```java
@Bean
RouterFunction<ServerResponse> ordersRoute() {
    return route()
        .GET("/api/orders", request ->
            ServerResponse.ok().bodyValue("orders"))
        .build();
}
```

**Both can live inside the same `SecurityWebFilterChain`** when the chain-level matcher matches the path. The security chain is chosen **before** WebFlux resolves the handler; it does not care whether a route comes from an annotated controller or a `RouterFunction`. Whenever adding a new functional route, update your security inventory just as you would for a controller.

Typical imports for both examples:

```java
import reactor.core.publisher.Mono;
import org.springframework.context.annotation.Bean;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.reactive.function.server.RouterFunction;
import org.springframework.web.reactive.function.server.ServerResponse;
import static org.springframework.web.reactive.function.server.RouterFunctions.route;
```

## 8. Equivalent WebFlux API/Browser Configuration

Reactive configuration uses `ServerHttpSecurity` and `SecurityWebFilterChain`. Never copy Servlet `RequestMatcher`, `HttpSecurity`, `CorsConfigurationSource`, or `SecurityContextRepository` into WebFlux classes.

```java
package example.security;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
public class ReactiveMatcherSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain api(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .cors(cors -> cors.configurationSource(apiCors()))
            // API uses Bearer headers only, does not rely on cookies.
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/catalog/**")
                    .permitAll()
                .pathMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browser(ServerHttpSecurity http) {
        return http
            // Fallback: any exchange not entering the API chain.
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }

    @Bean
    CorsConfigurationSource apiCors() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://client.example.com"));
        cors.setAllowedMethods(
            List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(
            List.of("Authorization", "Content-Type"));
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

This snippet requires WebFlux Security and OAuth2 Resource Server/JWT dependencies, plus `ReactiveJwtDecoder` or `issuer-uri` config. Browser form login requires an authentication provider and project-specific handlers/views.

### 8.1. A Simple Custom WebFlux Matcher

When combining method + path logic beyond built-in DSL shorthands, you can implement `ServerWebExchangeMatcher`:

```java
final class OrderWriteMatcher implements ServerWebExchangeMatcher {
    private final ServerWebExchangeMatcher path =
        ServerWebExchangeMatchers.pathMatchers("/api/orders/**");

    @Override
    public Mono<MatchResult> matches(ServerWebExchange exchange) {
        if (!HttpMethod.POST.equals(exchange.getRequest().getMethod())) {
            return MatchResult.notMatch();
        }
        return path.matches(exchange);
    }
}
```

Imports:

```java
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;
```

**This only demonstrates the contract**—not advice to write custom matchers for conditions already covered by `pathMatchers(HttpMethod.POST, ...)`. Evaluated inputs must be stable and independent of untrusted sources.

A custom matcher inspecting only HTTP method/path **does not authorize access to business resources**. If `/api/orders/42` belongs to another user, service/domain authorization must still verify ownership; path matching alone never stops IDOR.

## 9. CORS Preflight: Same Path, Different Method

CORS is a very practical matcher checkpoint because browsers routinely send `OPTIONS` **before** the main request.

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

If an API chain matches only POST, such as:

```text
securityMatcher(method=POST, path=/api/**)
```

an OPTIONS preflight **does not match** the API chain. It can drop into the browser fallback and get redirected to login, hit mismatched CSRF/authorization rules, or miss CORS headers.

Clean separation:

- Chain matcher uses `/api/**` **without restricting methods** so the CORS filter sees preflights.
- The CORS filter validates `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers` against the allowlist.
- Authorization uses path + HTTP method matchers for actual requests, e.g., `POST /api/orders` requires write scope.
- Avoid unconditionally setting `permitAll()` on all OPTIONS requests to "fix CORS"—it can mask broken CORS configs and expose non-preflight OPTIONS requests unintentionally.

### 9.1. CORS Matchers Do Not Replace Authorization

A CORS-approved preflight shows only that the origin/method/headers satisfy the browser cross-origin policy. It **does not authenticate** the subsequent request, grant scopes/roles, or replace CSRF tokens for cookie-based browsers.

For cookie-based SPAs, verify credentialed CORS and CSRF separately:

| Model | CSRF on unsafe methods | CORS requirements |
|---|---|---|
| Explicitly attached header Bearer token, no browser cookie auth | May be exempted per verified threat model | Origin/method/headers allowlist when called from browsers |
| Cookie-authenticated SPA/browser | Typically requires CSRF | Explicit trusted origin allowlist, credentialed response, custom CSRF header allowed |
| Same-origin forms | Typically requires CSRF | Cross-origin config unnecessary if clients are truly same-origin |
| HMAC-signed webhook without browser credentials | Can exempt only the webhook path | Generally no CORS needed for server-to-server; verify signatures/replay |

Never disable CSRF by default simply because an endpoint is labeled "REST/JSON."

## 10. CSRF Matchers: A Different Scope from Authorization Matchers

The CSRF filter uses its own matcher to decide which requests need a token. By default in common configurations, safe methods like GET, HEAD, TRACE, and OPTIONS need no CSRF token, while POST/PUT/PATCH/DELETE normally do.

For a strictly server-to-server webhook with independent signature verification, Servlet can scope an exception:

```java
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/webhooks/provider/**"));
```

**Minimum conditions:** the webhook endpoint does not authenticate via browser-attached cookies; real webhook signature verification and replay/timestamp checks exist; and `/webhooks/provider/**` contains only those webhook endpoints. Exempting CSRF skips only the **CSRF token**, not signature validation.

Keep default CSRF enabled on the fallback chain to protect browser endpoints. Never write:

```java
// DO NOT use this to "fix" 403:
http.csrf(AbstractHttpConfigurer::disable);
```

for the entire session-cookie application just because of one webhook or Bearer API.

**On WebFlux**, `CsrfWebFilter`/`ServerCsrfTokenRepository` provide equivalent protection, though matcher configuration methods and APIs vary by version. When customizing, use stack-appropriate `ServerWebExchangeMatcher` instances and test both browser cookie POSTs and webhooks/APIs. Never pass a Servlet `RequestMatcher` into a Reactive CSRF builder.

## 11. Matcher Scope with Multiple Servlets and Reverse Proxies

### 11.1. Multiple `DispatcherServlet` Instances or Multiple Servlets in One App

A Servlet application may host a Spring MVC `DispatcherServlet` at `/mvc/*`, a legacy servlet at `/legacy/*`, and an upload servlet elsewhere. If security relies on patterns assumed to cover every MVC route while using the wrong matcher or servlet path, requests can enter the wrong chain or fail to match.

A clear design document records:

```text
Public URL:      https://app.example.com/portal/mvc/admin/users
Context path:    /portal
Servlet mapping: /mvc/*
MVC route:       /admin/users
Security goal:   role ADMIN
```

Then choose matchers aware of `servletPath`, configure a fallback for remaining servlets, and verify with HTTP tests through the actual container. Never assume MVC handler matching governs security for a completely separate servlet.

### 11.2. Gateway Rewrites and Path Prefixes

Suppose a gateway receives:

```text
Client:   https://app.example.com/service-a/api/orders
Gateway:  strips prefix /service-a
Backend:  http://service-a:8080/api/orders
```

Backend security matchers evaluate **the request the backend actually receives**. Configuring `securityMatcher("/service-a/api/**")` on the backend above would prevent the API chain from ever matching. Conversely, a new gateway route might forward another public URL to the same backend endpoint.

Test **both sides** whenever path rewriting is present:

1. Public URLs route properly through the gateway.
2. Post-rewrite backend URLs match the intended chain.
3. `Forwarded` / `X-Forwarded-*` headers are trusted only from configured trusted proxies.
4. The gateway does not accidentally create an alternate path to the backend bypassing authentication/authorization.
5. HSTS, CSP, and CORS are inspected on the final response at the public origin, not just on the backend.

### 11.3. Context Path, Base Path, and Servlet Path Are Not Synonyms

- Servlet `server.servlet.context-path` (in Spring Boot) changes the HTTP deployment prefix of the app.
- WebFlux has its own base-path/prefix mechanisms depending on configuration.
- Individual `DispatcherServlet` servlet paths can differ from the context path.
- Gateway rewrites happen **before** the backend and affect both Servlet and WebFlux matchers.

Never copy a frontend prefix into `requestMatchers("/...")` without checking which path segment your matcher evaluates. Verify with real requests and chain-selection logs.

## 12. Tricky Cases: Trailing Slash, Encoding, HEAD, and Error Dispatches

### 12.1. Requests Closely Resembling Public Paths

| Request | Matching risk to verify |
|---|---|
| `/api/catalog` and `/api/catalog/` | Exact route and trailing-slash rules can differ; never assume the framework always treats them as identical. |
| `/api/catalog/items` | Must match `/api/catalog/**` under the active matcher engine. |
| `/api2/catalog/items` | Must never falsely match `/api/**` due to naive string prefix checks. |
| `/API/catalog/items` | Case sensitivity varies across matchers/routers; define a consistent policy. |
| `/api/catalog%2Fadmin` | Proxies/containers/firewalls may block or decode differently; requires integration testing. |
| `/api/%2e%2e/admin` | Path traversal/canonicalization must be checked at server/proxy/firewall and authorization. |
| `/api/orders;param=x` | Path parameters/semicolons can affect routing; never relax the firewall carelessly. |
| `/api/orders?tenant=another` | Query strings are not part of path matchers by default; tenant access requires business authorization. |

Proper path matchers **do not replace the HTTP firewall**. On Servlet, default `StrictHttpFirewall` blocks many unnormalized URLs. On Reactive, evaluate the HTTP server, reverse proxy, and reactive firewall capabilities of your deployed version separately.

**Never relax encoded-slash, semicolon, or path-normalization settings just to make a broken URL pass** without tracing every layer and checking for security matcher bypasses.

### 12.2. GET and HEAD Are Not Always Treated Identically in Security Rules

A Spring MVC GET handler can serve HEAD via framework support. Yet a rule `requestMatchers(HttpMethod.GET, "/reports/**")` checking GET **does not automatically** cover HEAD.

If `HEAD /reports/private` can leak metadata about the same resource, define an explicit HEAD policy or use a path rule protecting both methods. This is why negative tests must cover HTTP methods as well as URLs.

Likewise, avoid relying on a POST-only matcher if future handlers might accept PUT/PATCH/DELETE.

### 12.3. Servlet Dispatcher Types and Error Pages

When a request is forwarded or error-dispatched, Servlet filter registration and matching conditions can differ from the initial `REQUEST`. In Servlet applications, check:

- Which dispatcher types is the security filter proxy registered for?
- Do `ERROR` or `FORWARD` dispatches pass through the security chain?
- Could error-page authorization cause a 403 loop or mask the original error with 403?
- If error dispatches are permitted, is the policy for the original business request preserved?

Dispatcher-type matchers exist to craft rules where needed, yet **rules only apply if that dispatch actually traverses the security proxy**. Test on the real container/framework instead of assuming every dispatch behaves identically.

### 12.4. Method Security and Business Authorization Remain Essential

`/orders/{id}` is only a resource pattern. A matcher can require `authenticated()`, yet it does not know who owns order ID 42. Preventing user A from accessing user B's `/orders/42` requires resource-owner/tenant authorization in the service or method layer.

Enabling method security where appropriate adds an extra defense layer, but **never fixes mismatched HTTP chains** or missing CSRF/CORS/security headers.

## 13. Custom Matchers: When Needed and When to Avoid

**Write a custom matcher only when the condition identifying a request group truly cannot be expressed with built-in path/method/dispatcher matchers.** Examples include admin endpoints under a distinct servlet path or a gateway-normalized API version header/route.

### 13.1. Concise Servlet Custom Matcher

```java
final class PostOrderMatcher implements RequestMatcher {
    private final RequestMatcher path =
        new AntPathRequestMatcher("/api/orders/**");

    @Override
    public boolean matches(HttpServletRequest request) {
        return "POST".equals(request.getMethod()) &&
            path.matches(request);
    }
}
```

Imports: `jakarta.servlet.http.HttpServletRequest`, `org.springframework.security.web.util.matcher.RequestMatcher`, and `org.springframework.security.web.util.matcher.AntPathRequestMatcher`.

This illustrates the `RequestMatcher` contract conceptually. `AntPathRequestMatcher` belongs to older APIs and may be deprecated or discouraged in newer Spring Security branches; in production code, choose the official matcher for your version. For simple method/path conditions like this, DSL `requestMatchers(HttpMethod.POST, "/api/orders/**")` is cleaner and easier to maintain.

### 13.2. Avoid Matchers Based on Untrusted Request Data

Dangerous design example:

```java
// Never use a self-asserted header to pick a privileged chain:
if ("internal".equals(request.getHeader("X-Trusted-Client"))) {
    return true;
}
```

External clients can forge that header freely. Similarly, `Host`, `X-Forwarded-Host`, `X-Tenant-Id`, or query parameters do not prove a trusted origin. If architecture requires host/tenant partitioning, combine trusted proxy/host validation with proper authentication and authorization.

Matchers should be **pure, fast, and free of side effects**. Never call databases or remote networks per HTTP request just to select an authentication chain. That belongs in authentication/authorization services.

### 13.3. Combine Matchers Clearly; Avoid Ambiguous Negations

When combining paths and methods, prefer built-in APIs. On Servlet, composite matchers such as `AndRequestMatcher`, `OrRequestMatcher`, and `NegatedRequestMatcher` are available depending on version. WebFlux offers corresponding `ServerWebExchangeMatcher` combinators.

However, **never select a chain via an overly broad negation**:

```text
API chain = NOT path "/assets/**"
```

Such logic accidentally captures browser logins, internal routes, or future endpoints. Give specialized groups explicit positive matchers and let a clear fallback handle the rest.

## 14. Testing Servlet Chain Matchers with MockMvc

A matcher test should **fail if a route enters the wrong chain**. Verify HTTP status alongside entry points, headers, and boundary paths.

These examples assume the configuration from section 6 and handlers returning:

- `GET /api/catalog/items` → 200.
- `GET /api/orders` → 200 when authenticated.
- `POST /api/orders` → 201 with matching scope.
- `GET /profile` → 200 when authenticated.
- `GET /admin/reports` → 200 with role ADMIN.
- `GET /assets/app.css` → 200 if asset exists.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ServletMatcherScopeTest {

    @Autowired
    MockMvc mvc;

    @Test
    void apiPrivateIsBearer401NotBrowserRedirect()
            throws Exception {
        mvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void browserPrivateRedirectsAnonymousToLogin()
            throws Exception {
        mvc.perform(get("/profile"))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void publicCatalogStillRunsSecurityHeaders()
            throws Exception {
        mvc.perform(get("/api/catalog/items"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void browserPostWithoutCsrfIsRejected()
            throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminNeedsAdminRole()
            throws Exception {
        mvc.perform(get("/admin/reports")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void postOrderWithReadScopeIsForbidden()
            throws Exception {
        mvc.perform(post("/api/orders")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void preflightIsSeenByApiCorsWithoutBearer()
            throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://client.example.com")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                        "authorization,content-type"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://client.example.com"));
    }

    @Test
    void api2IsNotMistakenForApiPrefix()
            throws Exception {
        mvc.perform(get("/api2/orders"))
            .andExpect(status().is3xxRedirection());
    }
}
```

Common static imports:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

Also import `org.junit.jupiter.api.Test`, `org.springframework.beans.factory.annotation.Autowired`, `org.springframework.boot.test.context.SpringBootTest`, `org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc`, `org.springframework.test.web.servlet.MockMvc`, and `org.springframework.security.core.authority.SimpleGrantedAuthority`.

**Prerequisites:** Requires `spring-security-test`, MVC Test, a suitable JWT decoder bean, and handlers if asserting 200/201. The `/api2/orders` test here illustrates **browser fallback entry point behavior** even if the route doesn't exist; security authorization normally rejects anonymous requests before 404, though verify against runtime behavior. If your app intentionally allows anonymous access on the fallback or uses a custom error handler, adjust expectations.

`with(jwt())` tests mock the JWT security context to test **matchers + authorization**; they do not verify JWT signatures, issuer/audience, or expiration. Pair with real-decoder integration tests to verify the authentication layer.

### 14.1. Mutation Testing to Catch "Shadowed Chains"

Temporarily set the Browser chain to `@Order(0)` ahead of the API chain and re-run `apiPrivateIsBearer401NotBrowserRedirect()`. If the app redirects to login, the test caught the chain-priority bug. Restore proper ordering and keep the test as a regression guard.

### 14.2. Testing Similar URLs and Methods

Add tests for `HEAD /api/orders`, `PUT /api/orders`, `/api/catalog`, `/api/catalog/`, `/API/orders`, and servlet-mapped paths if applicable. Exact behavior depends on handlers and matcher version; what you must prove is that **no request accidentally receives a weaker policy than intended**.

Do not treat MockMvc tests for encoded slashes or path traversal as "proof of safety": URL parsing/normalization must be verified against the real HTTP server and reverse proxy.

## 15. Testing ServerWebExchangeMatcher with WebTestClient

On WebFlux, bind `WebTestClient` to the Spring application context and apply Spring Security Test. Examples assume handlers corresponding to section 8 exist.

```java
@SpringBootTest
class ReactiveMatcherScopeTest {

    @Autowired
    ApplicationContext applicationContext;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
            .bindToApplicationContext(applicationContext)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void privateApiIs401WithoutJwt() {
        client.get().uri("/api/orders")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void browserFallbackRedirectsAnonymous() {
        client.get().uri("/profile")
            .exchange()
            .expectStatus().is3xxRedirection();
    }

    @Test
    void publicCatalogKeepsSecurityHeaders() {
        client.get().uri("/api/catalog/items")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }

    @Test
    void apiJwtWithWrongScopeIsForbiddenForPost() {
        client.mutateWith(mockJwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read")))
            .post().uri("/api/orders")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void browserPostNeedsCsrf() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .post().uri("/profile")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void allowedPreflightDoesNotNeedBearer() {
        client.options().uri("/api/orders")
            .header("Origin", "https://client.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                    "authorization,content-type")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "Access-Control-Allow-Origin",
                "https://client.example.com");
    }

    @Test
    void otherPrefixFallsIntoBrowserFallback() {
        client.get().uri("/api2/orders")
            .exchange()
            .expectStatus().is3xxRedirection();
    }
}
```

Suggested imports:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.*;
```

Tests require WebFlux Test, Spring Security Test, a suitable `ReactiveJwtDecoder`, and handlers returning 200. `mockJwt()` tests authorization in the test context, not JWT signatures. To unit-test matching logic quickly in isolation, you can test `ServerWebExchangeMatcher.matches(exchange)` directly with a mock exchange, yet integration tests remain essential to prove the proxy selects the right chain.

### 15.1. Matcher Unit Tests Do Not Replace HTTP Testing

A unit test can prove `pathMatchers("/api/**")` matches a sample path. It does not prove:

- The gateway rewrote the path correctly.
- The container/server handles percent-encoding and trailing slashes consistently.
- `@Order` puts the right chain first.
- OPTIONS preflight is handled by CORS before authentication.
- Error and forward dispatches follow the intended policy.
- CSP/HSTS/cookies reach browsers properly over real HTTPS.

Combine chain tests with HTTP tests through your deployment infrastructure whenever HTTP boundaries matter.

## 16. Test Matrix by Application Model

A strong suite includes both **positive** and **negative cases**, covering paths that must enter one chain and paths that must never slip into another.

| Request | Expected chain/rule | Signals to verify |
|---|---|---|
| `GET /api/catalog/items` anonymous | API / `permitAll` | Handler may return 200; API security headers present |
| `GET /api/orders` anonymous | API / `authenticated` | 401, no redirect to login page |
| `GET /api/orders` invalid Bearer | API / auth failure | 401 before handler |
| `POST /api/orders` JWT with read scope only | API / `SCOPE_orders.write` | 403 after authentication |
| `POST /api/orders` JWT with write scope | API / permitted | Handler runs (if payload valid) |
| `OPTIONS /api/orders` preflight from allowed origin | API / CORS | CORS response; no JWT required |
| `OPTIONS /api/orders` from unknown origin | API / CORS rejection | No allow-origin for untrusted origin |
| `GET /profile` anonymous | Browser fallback / `authenticated` | Typically 302 redirect to login |
| `POST /profile` with session, missing CSRF | Browser fallback / CSRF | 403 before handler |
| `POST /profile` valid session + CSRF | Browser fallback | Authorization/handler determines response |
| `GET /admin/reports` role USER | Browser fallback / `hasRole ADMIN` | 403, not merely "logged in" |
| `GET /assets/app.css` anonymous | Browser fallback / `permitAll` | Public asset still traverses header writer |
| `GET /api2/orders` anonymous | Browser fallback | Does not accidentally match `/api/**` |
| `HEAD /api/orders` anonymous | API | Does not receive weaker rules than GET |
| `GET /new-feature` anonymous | Browser fallback | New route is not unintentionally public |
| Unusual encoded URL / different rewrite | Proxy/container/firewall + chain | Verify canonicalization and actual chain |
| `GET /actuator/env` | Real management context/chain | Sensitive endpoint not exposed via wrong context |

The 401/302/403 codes reflect typical defaults and can vary when apps customize entry points or exception handlers. The core expectation is that **policies apply in the right scope**; assert status codes matching your specific configuration.

## 17. Diagnosing Requests Selecting the Wrong Matcher

When failures occur, start from **what request the server actually received** and **which chain was selected** before modifying authentication rules.

| Symptom | Likely hypothesis | How to check |
|---|---|---|
| API returns 302 login instead of 401 | Browser fallback precedes API or API path missed | Read `@Order`, `securityMatcher`, backend URL, and chain logs |
| API returns unexpected 403 CSRF | API request entered browser chain or API kept CSRF enabled | Confirm chain/method/token and threat model |
| API preflight OPTIONS returns 401 | API chain matched only POST/GET; CORS not early enough | Check chain-level method matcher and CORS source |
| Admin rule has no effect | Rule lives inside a chain that never matches admin paths | Compare chain-level matcher with `requestMatchers("/admin/**")` |
| `/api2/**` gets `/api/**` treatment | Custom prefix matcher used `startsWith("/api")` | Use framework path matchers and boundary tests |
| `/assets/**` lacks CSP/HSTS | Excluded via `web.ignoring` or unmatched | Switch to `permitAll` if headers are needed |
| New route accidentally public | Missing fallback or overly broad `anyRequest().permitAll()` | Inventory HTTP routes and add negative tests |
| Breaks only when deployed under `/portal` | Context path or servlet path miscalculated | Confirm matcher type and actual path from container |
| Breaks only after gateway rewrite | Backend receives different URL from client | Trace public path → backend path; check trusted forwarded headers |
| Breaks only with trailing slash/special encoding | URL normalization mismatch across proxy, matcher, router | Test live through gateway/container and firewall |
| WebFlux custom matcher times out | Blocking reactive matcher or broken subscription | Return non-blocking `Mono<MatchResult>` with no manual subscribe |
| User A views User B's resource | Matcher guards path only, lacks ownership authorization | Add service/method-level resource authorization |
| Actuator endpoint exposed externally | Management context/port differs from chain assumption | Verify port, context path, exposure, and active policy |
| ERROR page 403 hides original failure | Dispatcher/error handler matches differently than original request | Inspect dispatcher types/filters and error mapping |

### 17.1. Enabling Controlled Investigation Logs

```properties
# Servlet security proxy
logging.level.org.springframework.security.web.FilterChainProxy=TRACE

# WebFlux security
logging.level.org.springframework.security.web.server=TRACE

# When extra signal is needed, enable short-term:
logging.level.org.springframework.security=DEBUG
```

Log contents and detail vary by version. Enable only in controlled diagnostic environments and never log Bearer tokens, cookies, CSRF tokens, or sensitive data. Correlate request IDs across gateway and backend to compare public URLs, backend URLs, and selected chains.

### 17.2. Five-Step Troubleshooting Routine

1. **Reconstruct the exact request.** Record method, post-rewrite path, context/servlet path, Origin, relevant headers, and credential type.
2. **Identify the first matching chain.** Check `@Order`, `securityMatcher`, fallback, and security proxy logs.
3. **Inspect rules inside that chain.** Check specific methods/paths, rule order, `anyRequest`/`anyExchange`, roles, and authorities.
4. **Separate other filters from matchers.** 403 may come from CSRF; 401 from an invalid token; 400 from firewall; CORS errors from preflight missing the right filter.
5. **Add regression tests.** Cover at least one request entering the intended chain, one near-match not slipping into the wrong chain, and one request properly rejected by permissions.

**Never fix issues by disabling CSRF app-wide, bypassing the security chain, or setting `permitAll` on everything**: those mask symptoms and widen access unintentionally.

## 18. Practice Exercises

### Exercise 1 — Partition API and Browser

An application exposes `/api/orders`, `/api/catalog/items`, `/profile`, `/admin/reports`, and `/assets/app.css`. Design chain-level matchers and authorization rules such that:

- Private APIs require Bearer tokens; public catalog allows anonymous access.
- Browser profile requires login and CSRF on unsafe methods.
- Admin requires role ADMIN.
- Public assets still receive security headers.
- Adding `/new-feature` does not accidentally expose it publicly.

Guidance: put API chain `/api/**` before the fallback; place specific rules ahead of `anyRequest()`; use `permitAll` for `/assets/**`; test both API 401 and browser 302.

### Exercise 2 — Catch a Method and Preflight Matcher Bug

A developer configures an API chain matching only `POST /api/**` and leaves everything else to the browser fallback. An SPA sends an OPTIONS preflight followed by a Bearer POST.

**Task:** Explain why the browser reports a CORS error even when the POST's JWT is valid. Fix the chain scope so OPTIONS enters the API chain, then write tests for allowed and disallowed preflight origins.

### Exercise 3 — Context Path and Multiple Servlets

An app runs at `/portal`, MVC Servlet maps to `/mvc/*`, and the admin handler is `/admin/users`. Write down the exact client URI, context path, servlet path, and handler path. Pick a matcher aligned with your framework version and run tests for `GET /portal/mvc/admin/users` as a regular user and as an admin.

**Task:** prove a regular user is denied and requests to another servlet do not accidentally inherit or bypass the admin policy.

### Exercise 4 — Gateway Rewrite

Public URL `/service-a/api/orders` is rewritten by a gateway to backend `/api/orders`. Someone configures the backend chain with `/service-a/api/**`.

**Task:** Identify which chain gets selected and why that fails. Fix the backend matcher based on the path it actually receives; test the public URL through the gateway along with backend JWT/authorization.

### Exercise 5 — WebFlux Functional Route

Create a `RouterFunction` for `GET /api/metrics` requiring authority `SCOPE_metrics.read`. Write the matching `SecurityWebFilterChain` and test:

- No JWT → 401.
- JWT with only `SCOPE_orders.read` → 403.
- JWT with `SCOPE_metrics.read` → route handler runs.

Test both annotated controller routes and functional routes to ensure security covers both handler styles.

### Exercise 6 — Scoped CSRF Exception

Create `POST /webhooks/provider/events` authenticated by a provider signature. Design a CSRF matcher exempting **only that webhook** while still requiring CSRF on `POST /profile`. Write tests for missing/valid webhook signatures and browser POSTs missing CSRF.

Explain why skipping CSRF does not replace signature verification, and why you should not open a `/webhooks/**` exemption if that namespace contains other endpoints using session cookies.

### Exercise 7 — URL Boundary Tests

Write table-driven tests for `/api/orders`, `/api2/orders`, `/API/orders`, `/api/orders/`, `HEAD /api/orders`, `OPTIONS /api/orders`, and at least one encoded path accepted or rejected by the real server. For each request, record **expected chain**, **expected authorization**, and **actual response**.

## 19. Self-Check Questions

**Question 1.** Are `securityMatcher("/api/**")` and `requestMatchers("/api/**").permitAll()` the same?  
**Answer:** No. The first limits **which chain** applies to a request; the second decides **authorization for requests already inside the chain**.

**Question 2.** If two chains match a request, are their security filters merged?  
**Answer:** No. The proxy selects only the **first matching chain** in configured order.

**Question 3.** Does a `hasRole("ADMIN")` rule inside a chain matching only `/api/**` protect `/admin/users`?  
**Answer:** No. `/admin/users` never enters that chain unless a chain-level matcher includes it.

**Question 4.** Why can an OPTIONS preflight return 302 even when the real POST is a Bearer API?  
**Answer:** The chain-level matcher covered only POST or missed the path, dropping OPTIONS into the browser fallback and its form-login entry point.

**Question 5.** Should `/api2/orders` match `/api/**`?  
**Answer:** No under standard path partitioning; use proper framework path matchers and boundary tests rather than raw prefix checks.

**Question 6.** Why can a public URL return 401 when a client sends an invalid Bearer token?  
**Answer:** The authentication filter can reject the invalid token before authorization reaches `permitAll()`.

**Question 7.** Does WebFlux use Servlet `RequestMatcher` inside `ServerHttpSecurity`?  
**Answer:** No. Use `ServerWebExchangeMatcher`/`ServerWebExchangeMatchers` and reactive matcher APIs.

**Question 8.** Does matching `/orders/{id}` solve resource ownership?  
**Answer:** No. Check ownership/tenant and business authorization against the authenticated principal.

## 20. Architectural Takeaways

- **Servlet `RequestMatcher` and Reactive `ServerWebExchangeMatcher` are distinct contracts.** Choose the right one for your stack; never mix them directly.
- **Chain-level matchers select the first matching `SecurityFilterChain`/`SecurityWebFilterChain`.** Authorization matchers decide rules only within the selected chain.
- **Client and credential models determine chain boundaries.** Cookie-authenticated browsers require CSRF; Bearer-only APIs may use different policies; WebFlux requires Reactor Context.
- **Paths and methods are more than the raw URL in the address bar.** Context paths, servlet mappings, gateway rewrites, CORS preflights, trailing slashes, and URL encoding all affect matching.
- **`permitAll()` preserves defensive filters.** Skipping chains or leaving requests unmatched strips authentication, headers, CSRF, and other layers.
- **A right matcher alone is not sufficient security.** Role/scope authorization, ownership/tenant checks, CSRF, CORS, headers, HSTS, firewall, and sessions must each be verified at their boundaries.
- **Always write positive and negative chain tests**, especially API 401 vs. browser 302, OPTIONS preflight, near-match paths, alternate HTTP methods, and post-rewrite URLs.
