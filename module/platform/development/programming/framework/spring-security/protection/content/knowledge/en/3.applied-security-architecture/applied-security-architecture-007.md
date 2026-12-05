# Multiple Security Chains and Principles for Choosing the Right Chain

> **Chapter:** Applied Security Architecture  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser protection with Spring Security: CSRF, CORS, security headers, Content Security Policy (CSP), HSTS, HTTP firewall, and sessions, on both Servlet and Reactive WebFlux.  
> **Focus scenario:** An application simultaneously serves browsers using session cookies, a REST API using Bearer JWTs, and a partner API with its own CORS/authority policies. This lesson guides you through splitting security chains, selecting a chain per request, testing boundaries, and resolving overlapping configurations.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why an application can have **multiple `SecurityFilterChain` beans** on Servlet or **multiple `SecurityWebFilterChain` beans** on WebFlux.
2. Describe the request path through `FilterChainProxy` / `WebFilterChainProxy`, emphasizing the **first matching chain wins** rule.
3. Distinguish matchers that **select a chain** from matchers that **authorize inside a chain** and from security filter ordering.
4. Decide when to split chains due to differing authentication, CSRF, CORS, session, security headers, or entry points, and when simply adding authorization rules in the same chain is enough.
5. Arrange `@Order` logically across specialized chains, broader chains, and fallbacks; anticipate chain shadowing or unmatched request bugs.
6. Configure and test three HTTP zones: Partner API, Standard Bearer API, and browser form login/session on both Servlet and WebFlux.
7. Diagnose symptoms such as 302 instead of 401, unexpected CSRF 403, blocked CORS preflights, missing CSP/HSTS, and sessions appearing in stateless APIs.
8. Build a test matrix covering both allowed and rejected paths, including near-match URLs, OPTIONS, other HTTP methods, and gateway-rewritten URLs.

## 2. What Problem Do Multiple Chains Solve?

A security chain bundles **request-matching applicability** with **the security filters and policies** enabled for those requests. Two request groups can both be protected by Spring Security while needing different policies:

| Zone | Client | Authentication | CSRF | CORS | Session / headers |
|---|---|---|---|---|---|
| `/api/partner/**` | Partner systems or partner frontend | Bearer JWT with partner authority | Can be disabled **if not trusting browser-sent credentials** | Only partner origin allowed | Does not store context in session; API-appropriate security headers |
| `/api/**` | SPA/mobile | Bearer JWT | Can be disabled under the same condition | Only app frontend origin | Stateless API, JSON responses and security headers |
| Remaining URLs (browser) | Direct browser | Form login and session cookie | **Enabled** for unsafe methods | Enabled only if genuinely cross-origin | CSP, HSTS, `Secure`/`HttpOnly`/`SameSite` cookies per topology |

Splitting chains helps when **the filter set and authentication mechanism differ**—for instance, an API using Bearer tokens vs. a browser UI using form login with CSRF and sessions. If two URL groups use the exact same mechanism and differ only in role/scope, a single chain with distinct `requestMatchers`/`pathMatchers` rules is usually simpler.

**Example:** `/api/admin/**` using the same JWT, CORS, and session policy as `/api/**` usually does not warrant a separate chain. Simply place `hasAuthority("SCOPE_admin")` ahead of `anyRequest().authenticated()` in the API chain. Splitting chains merely to swap one role increases configuration effort without adding protection.

## 3. Request Flow: Selecting the Chain Comes First

On Servlet, the primary architectural flow is:

```text
HTTP request
    ↓
Servlet container / Servlet Filters
    ↓
DelegatingFilterProxy → bean springSecurityFilterChain
    ↓
FilterChainProxy
    ├─ HttpFirewall inspects request
    ├─ Evaluates SecurityFilterChain beans by @Order
    └─ Selects the FIRST matching CHAIN
          ↓
      Security filters OF THAT CHAIN
          ↓
      DispatcherServlet / Controller
```

On WebFlux:

```text
HTTP server → WebFlux HttpHandler
    ↓
Global WebFilters
    ↓
WebFilterChainProxy
    ├─ Evaluates SecurityWebFilterChain beans in order
    └─ Selects the FIRST matching CHAIN
          ↓
      Security WebFilters OF THAT CHAIN
          ↓
      DispatcherHandler / RouterFunction handler
```

In WebFlux, the server, proxy, and version-dependent reactive URL/firewall checks can also reject requests before the handler. Both diagrams are high-level architectural models; verify exact filter placement and error-dispatch behavior in your running Spring Security version.

### 3.1. "First Match Wins" — Filters Are Not Combined Across Chains

Suppose three chains are ordered as:

```text
@Order(1) securityMatcher("/api/partner/**")  → Partner API
@Order(2) securityMatcher("/api/**")          → Standard API
@Order(3) no securityMatcher                  → Browser fallback
```

`POST /api/partner/invoices` matches **both** `/api/partner/**` and `/api/**`, yet only the **Partner API chain** executes. Spring Security never merges filters from two chains into a "stronger chain."

`GET /api/catalog/items` does not match Partner API and matches Standard API, so chain 2 is picked. `GET /profile` matches neither API chain and enters the browser fallback.

```mermaid
flowchart TD
    R["HTTP request"] --> P["Security chain proxy"]
    P --> C1{"Path /api/partner/** ?"}
    C1 -- "Yes" --> S1["Select Partner API chain; stop chain evaluation"]
    C1 -- "No" --> C2{"Path /api/** ?"}
    C2 -- "Yes" --> S2["Select Standard API chain; stop chain evaluation"]
    C2 -- "No" --> C3{"Browser fallback?"}
    C3 -- "Yes" --> S3["Select browser chain"]
    C3 -- "No" --> N["No Security chain matched"]
    S1 --> F1["Partner filters + authorization"]
    S2 --> F2["API filters + authorization"]
    S3 --> F3["Browser filters + authorization"]
    F1 --> D["Proceed or return error"]
    F2 --> D
    F3 --> D
```

**Direct impact:** If the Partner API requires a strict scope yet sits behind a broader Standard API chain that intercepts it first, the partner-specific scope requirement may **never execute**.

### 3.2. `@Order` Prioritizes Chains, Not Security Filters

Lower order numbers are evaluated first: `@Order(1)` before `@Order(2)`. Chains lacking explicit priority can end up ordered unexpectedly when new beans are added. With overlapping chains, **assign distinct explicit orders, avoid duplicate order values**, and test chain selection.

Inside each chain, filters like `CorsFilter`, `CsrfFilter`, authentication filters, and `AuthorizationFilter` follow Spring Security's own internal ordering. The order of `.csrf(...).cors(...).authorizeHttpRequests(...)` in the DSL **does not control** runtime filter order.

## 4. Three Commonly Confused Matcher Levels

| Level | Servlet | WebFlux | Actual question |
|---|---|---|---|
| **Chain selection** | `HttpSecurity.securityMatcher(...)` | `ServerHttpSecurity.securityMatcher(...)` | Should this request enter **this entire chain**? |
| **Authorization inside chain** | `authorizeHttpRequests(a -> a.requestMatchers(...))` | `authorizeExchange(a -> a.pathMatchers(...))` | Once inside the chain, who is allowed access? |
| **Requests requiring CSRF** | `CsrfConfigurer` with matchers/exceptions | `ServerHttpSecurity.CsrfSpec` with matchers/exceptions | Must this request carry a CSRF token? |

CORS uses its own policy based on path/origin/method/request headers; CORS matchers **never replace** chain-level or authorization matchers.

A logically flawed configuration:

```java
http.securityMatcher("/api/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/admin/**").hasRole("ADMIN")
        .anyRequest().authenticated());
```

`GET /admin/reports` **never enters this chain**, so the `/admin/**` rule cannot protect that URL. An authorization rule cannot expand the scope of a narrowly matched chain.

### 4.1. `permitAll` Is Still Inside the Security Chain

A `permitAll()` rule grants access at the authorization layer; requests can still be blocked by CORS, CSRF, an authentication filter encountering a malformed token, or the HTTP firewall. Security headers can still be written if a header writer is in the chain.

**Distinguish:**

- `permitAll()`: lets anonymous requests pass authorization while traversing other filters.
- `authenticated()`: requires an authenticated principal without checking a specific authority.
- `hasAuthority(...)` / `hasRole(...)`: requires a specific permission inside the chain.
- `denyAll()`: denies at authorization—useful for strict fallbacks.
- Servlet `web.ignoring()`: skips the Spring Security filter chain for the ignored matcher; chain headers/CSRF/CORS may not apply.
- **No chain matches:** requests can reach handlers unprotected by those chains' security filters; infrastructure or method security may still apply if configured.

Never use `web.ignoring` or remove the fallback just to get past a 403. Find the rejecting filter/policy and adjust its own scope.

### 4.2. Do Not Split Chains When Only a Permission Differs

Suppose `GET /api/catalog/**` is public, `POST /api/orders` needs `SCOPE_orders.write`, and `GET /api/admin/**` needs `SCOPE_admin`—all sharing the same JWT and CORS policy. One API chain suffices:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/api/catalog/**").permitAll()
    .requestMatchers(HttpMethod.POST, "/api/orders")
        .hasAuthority("SCOPE_orders.write")
    .requestMatchers("/api/admin/**")
        .hasAuthority("SCOPE_admin")
    .anyRequest().authenticated())
```

Specific rules precede `anyRequest`. Only create another chain when you genuinely need a different **set of security filters or policy scope**.

## 5. Design Chains with a Protection Matrix Before Coding

For the Partner API + Standard API + browser model, build a table first so every request group has an explicit policy.

| Example request | Chain to select | Authentication/authority | Typical response if credential missing |
|---|---|---|---|
| `GET /api/partner/reports` | Partner API | JWT with `SCOPE_partner.read` | 401 |
| `POST /api/partner/invoices` | Partner API | JWT with `SCOPE_partner.write` | 401 |
| `GET /api/catalog/items` | Standard API | `permitAll()` | Reaches handler if no other filter blocks |
| `GET /api/orders` | Standard API | Valid JWT | 401 |
| `GET /profile` | Browser fallback | Form login/session | Typically 302 to login page |
| `POST /profile` | Browser fallback | Valid session and CSRF token | Likely 403 from CSRF if token missing |
| `GET /admin/reports` | Browser fallback | Session and ADMIN role | Typically 302 or 403 depending on principal |
| `GET /assets/app.css` | Browser fallback | `permitAll()` | Serves asset, still receives security headers per policy |
| `GET /api2/orders` | Browser fallback | Outside `/api/**` | Not misclassified as API; typically redirects to login when anonymous |

For private routes, expectations depend on client type: Bearer APIs typically return **401** when unauthenticated; browser form login typically redirects **302**; authenticated principals lacking permission typically receive **403**. These codes represent typical defaults and can vary when entry points or error handlers are customized.

### 5.1. Design Questions Determining Whether a Separate Chain Is Needed

Before splitting a URL region into a new chain, ask:

1. Does this client group use fundamentally different credentials (browser cookies, Basic, Bearer, mTLS)?
2. Does it need a different CSRF policy due to browser-attached credentials?
3. Does it need a different CORS allowlist or credential mode?
4. Does it need a different entry point (JSON 401 vs. 302 login redirect)?
5. Does it need a different `SessionCreationPolicy`/`ServerSecurityContextRepository` or request cache?
6. Do security headers, CSP, HSTS, or frame policies differ by response type?
7. Is there a **stable, unambiguous URL partition**?

If most answers are the same, fewer chains reduce configuration risk. When security mechanisms genuinely differ, splitting chains makes boundaries clear, testable, and manageable.

## 6. Servlet Configuration: Three `SecurityFilterChain` Beans with Explicit Order

The example below applies to Spring MVC/Servlet with matching DSL APIs (typically Spring Boot 3 / Spring Security 6). All endpoints are illustrative; real controllers, a JWT decoder, and a user store are needed to run.

```java
package example.security;

import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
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
public class MultiChainServletSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain partnerApi(
            HttpSecurity http,
            @Qualifier("partnerCorsSource")
            CorsConfigurationSource partnerCors) throws Exception {

        return http
            .securityMatcher("/api/partner/**")
            .cors(cors -> cors.configurationSource(partnerCors))
            // Appropriate when using Bearer headers only, not accepting browser
            // session cookies as credentials for the Partner API.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/partner/invoices/**")
                    .hasAuthority("SCOPE_partner.write")
                .anyRequest().hasAuthority("SCOPE_partner.read"))
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain standardApi(
            HttpSecurity http,
            @Qualifier("standardApiCorsSource")
            CorsConfigurationSource apiCors) throws Exception {

        return http
            .securityMatcher("/api/**")
            .cors(cors -> cors.configurationSource(apiCors))
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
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
    @Order(3)
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        return http
            // No securityMatcher: fallback for all remaining URLs.
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }

    @Bean("partnerCorsSource")
    CorsConfigurationSource partnerCorsSource() {
        return corsSource("/api/partner/**", "https://partner.example.com");
    }

    @Bean("standardApiCorsSource")
    CorsConfigurationSource standardApiCorsSource() {
        return corsSource("/api/**", "https://client.example.com");
    }

    private CorsConfigurationSource corsSource(
            String path, String allowedOrigin) {

        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(allowedOrigin));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type"));
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration(path, cors);
        return source;
    }
}
```

### 6.1. Why Are There Two `CorsConfigurationSource` Beans?

The Partner API and Standard API have **different origin allowlists**. Simply registering two CORS beans and calling `.cors(Customizer.withDefaults())` without specifying which source to use can leave source selection ambiguous or break auto-configuration expectations. This example injects each `@Qualifier` into its respective chain and passes it explicitly to `configurationSource(...)`.

These CORS sources come from the **Servlet** package: `org.springframework.web.cors.CorsConfigurationSource` and `UrlBasedCorsConfigurationSource`. WebFlux uses a different package.

In real deployments, align CORS across the API gateway, Spring MVC, and Spring Security: if multiple layers emit conflicting `Access-Control-Allow-Origin` headers, browsers will reject the response even when backend authorization succeeded.

### 6.2. Why Doesn't the API Chain Restrict Methods at `securityMatcher`?

Both chain-level matchers accept all of `/api/partner/**` and `/api/**` **regardless of HTTP method**. As a result, `OPTIONS /api/partner/invoices` or `OPTIONS /api/orders` preflights enter the intended API chain where the CORS filter runs early before authentication.

If a chain matched only `POST /api/**`, OPTIONS preflights would drop into the browser fallback, causing browser "CORS errors" or unexpected 302/401/403 responses. Restrict HTTP methods **in authorization rules** when enforcing permissions for specific GET/POST operations.

### 6.3. Why Have a Fallback?

The browser chain omits `securityMatcher`, making it the fallback for every request outside the two API zones. A new URL like `GET /new-feature` never slips outside Spring Security: it requires authentication via `anyRequest().authenticated()`.

A browser fallback fits applications whose non-API surface actually uses form login. For pure API and internal services, a `denyAll()` fallback or an API-style entry point prevents unintended HTML redirects. Match the fallback policy to actual clients and test accordingly.

### 6.4. Safety Conditions for the Sample Configuration

- Both API chains use only Bearer headers without cookie/session credentials; disabling CSRF must match that verified threat model. If an API accepts cookies, browser-cached Basic auth, or other automatic credentials, **re-evaluate and configure CSRF**.
- Bearer authentication requires OAuth2 Resource Server/JWT dependencies and a suitable `JwtDecoder` (e.g., issuer-based). Resource Server does not mint JWTs or decide partner claims for you.
- Claims/scopes must map to the expected `GrantedAuthority` names, such as `SCOPE_partner.read`. If a token is valid yet authority mapping is wrong, requests receive 403 unexpectedly.
- HSTS is recorded by browsers only over valid HTTPS; the sample CSP must be tailored to real scripts/styles/CDNs and tested before production.
- Never attach `formLogin` to the API chains in this example; doing so can cause APIs to return redirects instead of Bearer challenges.

## 7. Reactive WebFlux Configuration: Three `SecurityWebFilterChain` Beans

On WebFlux, `ServerHttpSecurity` builds `SecurityWebFilterChain` instances and `WebFilterChainProxy` selects the first match. Partitioning logic mirrors Servlet, **without Servlet Filters, `RequestMatcher`, or `HttpSession`**.

```java
package example.security;

import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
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
public class MultiChainReactiveSecurity {

    @Bean
    @Order(1)
    SecurityWebFilterChain partnerApi(
            ServerHttpSecurity http,
            @Qualifier("partnerReactiveCors")
            CorsConfigurationSource partnerCors) {

        return http
            .securityMatcher(ServerWebExchangeMatchers
                .pathMatchers("/api/partner/**"))
            .cors(cors -> cors.configurationSource(partnerCors))
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.POST, "/api/partner/invoices/**")
                    .hasAuthority("SCOPE_partner.write")
                .anyExchange().hasAuthority("SCOPE_partner.read"))
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain standardApi(
            ServerHttpSecurity http,
            @Qualifier("standardReactiveCors")
            CorsConfigurationSource apiCors) {

        return http
            .securityMatcher(ServerWebExchangeMatchers
                .pathMatchers("/api/**"))
            .cors(cors -> cors.configurationSource(apiCors))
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
    @Order(3)
    SecurityWebFilterChain browser(ServerHttpSecurity http) {
        return http
            // Fallback for exchanges outside the API.
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }

    @Bean("partnerReactiveCors")
    CorsConfigurationSource partnerReactiveCors() {
        return corsSource("/api/partner/**", "https://partner.example.com");
    }

    @Bean("standardReactiveCors")
    CorsConfigurationSource standardReactiveCors() {
        return corsSource("/api/**", "https://client.example.com");
    }

    private CorsConfigurationSource corsSource(
            String path, String origin) {

        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(origin));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type"));
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration(path, cors);
        return source;
    }
}
```

The `CorsConfigurationSource` / `UrlBasedCorsConfigurationSource` types here belong to **`org.springframework.web.cors.reactive`**. Copying the Servlet import will either fail to compile or fail to wire into the reactive CORS filter.

### 7.1. Comparing Context and Sessions Across Stacks

| Component | Servlet | WebFlux |
|---|---|---|
| Security proxy | `FilterChainProxy` | `WebFilterChainProxy` |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Builder | `HttpSecurity` | `ServerHttpSecurity` |
| Matcher | `RequestMatcher` | `ServerWebExchangeMatcher` |
| Session | `HttpSession` | `WebSession` |
| Security context | `SecurityContextHolder` per Servlet strategy | `ReactiveSecurityContextHolder` via Reactor Context |
| Session policy API | `SessionCreationPolicy.STATELESS` | `NoOpServerSecurityContextRepository` in example |
| Authorization DSL | `authorizeHttpRequests` | `authorizeExchange` |

`NoOpServerSecurityContextRepository` stops Spring Security from reading or writing context through that repository; it **does not guarantee no other component in the app creates a `WebSession`**. Inspect cookies and actual traces if strict statelessness is required.

### 7.2. WebFlux Functional Routers Are Also Protected by Chains

`SecurityWebFilterChain` is chosen using `ServerWebExchange` before WebFlux determines whether an annotated controller or a `RouterFunction` handles the request. Consequently, a new WebFlux route under `/api/**` enters the Standard API chain even when declared functionally; routes outside `/api/**` fall under the browser fallback as modeled.

Never use ThreadLocal `SecurityContextHolder.getContext()` as the default way to read identity inside reactive handlers; use `ReactiveSecurityContextHolder` or a reactive principal so context survives async boundaries.

## 8. Overlaps, Gaps, and Chains That Never Execute

### 8.1. Three Common Ordering Bugs

**Bug A — Putting the fallback first:**

```text
@Order(0) Browser fallback (matches all)
@Order(1) Partner API
@Order(2) Standard API
```

Every request enters the browser chain; neither API chain is ever chosen. Outcomes become 302 login redirects or 403 CSRF errors instead of API Bearer 401.

**Bug B — Putting Standard API ahead of Partner API:**

```text
@Order(1) Standard API: /api/**
@Order(2) Partner API:  /api/partner/**
@Order(3) Browser fallback
```

`/api/partner/**` is intercepted by Standard API first; Partner API's dedicated authority and origin policies **never run**. This is insidious because JWT authentication may still succeed, fooling testers into thinking the policy works.

**Bug C — Forgetting a fallback:**

```text
@Order(1) Partner API:  /api/partner/**
@Order(2) Standard API: /api/**
No other chain
```

`GET /profile` or `POST /admin/settings` matches no security chain; none of the chains' security filters protect them. An HTTP firewall/proxy or method security might still stop them, yet **you should never rely on those to substitute for missing HTTP protection**.

### 8.2. Why Doesn't the "Strongest" Chain Go First?

Priority must follow **matcher specificity and client needs**, not guesses about which chain has more filters. `/api/partner/**` must precede `/api/**` because it is a subset. The browser fallback goes last because it matches most broadly.

If chains have comparable specificity or hard-to-compare matchers, prefer partitioning them into clearly disjoint URL regions, or assign explicit orders and test every overlapping case. Never rely on bean names, method declaration order, or component scan order.

### 8.3. "No Chain Matched" vs. "Matched with `permitAll`"

| Case | App security filters | Authorization | Chain security headers |
|---|---|---|---|
| Matches browser chain, `permitAll` | Browser chain filters execute | Permitted if request reaches authorization | Written per configuration |
| Matches API chain, `authenticated` | API filters execute | Authentication required | Written per configuration |
| Matches no chain | No chain security filters execute | No chain HTTP authorization rule applies | Not written by their header writers |
| Servlet `web.ignoring` | Security filters skipped for ignored matcher | No chain rules apply | Chain header writer does not run |

For public static assets like `/assets/**`, prefer `permitAll` inside an appropriate chain when you want to retain HSTS, CSP, nosniff, and other headers. Never treat `web.ignoring` as a default "optimization" without assessing its security impact.

## 9. HTTP Details That Change Which Chain Is Selected

### 9.1. Path, Method, and OPTIONS Preflight

Chain-level path matchers like `/api/**` should generally omit HTTP method restrictions so `OPTIONS` CORS preflights stay within the same policy zone. An authorization rule `requestMatchers(HttpMethod.POST, "/api/orders")` restricts **POST permissions** inside that chain.

Example:

```http
OPTIONS /api/partner/invoices HTTP/1.1
Origin: https://partner.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

With proper configuration, this enters the Partner API chain, where `CorsFilter` or `CorsWebFilter` validates the preflight against the Partner origin and can respond early without requiring a JWT.

If a client sends `Origin: https://client.example.com` to the Partner API, `Access-Control-Allow-Origin` must not be granted merely because Standard API allows it; **the Standard API chain is not running**.

### 9.2. Context Path, Servlet Path, and Multiple Servlets

On Servlet, a public URL might be:

```text
https://app.example.com/portal/api/orders
                   └─ context path /portal
                                  └─ app path /api/orders
```

Standard matchers operate on application paths—never blindly copy the full public URL including context path into patterns. However, matcher type, servlet mappings, and Spring MVC handler mappings can change behavior.

If an app maps `DispatcherServlet` to `/mvc/*` or hosts multiple servlets, use matchers suited to your servlet path/framework version and test through a real Servlet container. A rule appearing to match `/admin/**` in MVC might miss the real servlet mapping or route.

### 9.3. URL Rewrites Behind a Gateway

Suppose a client requests:

```text
https://edge.example.com/service-a/api/partner/invoices
    ↓ gateway strips prefix /service-a
http://backend:8080/api/partner/invoices
```

Backend security chains evaluate **the path the backend receives**, not the full browser-visible URL. Using `/service-a/api/**` in the backend when the gateway already stripped the prefix drops requests into the fallback. Verify both public and backend URLs alongside trusted forwarded headers.

`Forwarded`/`X-Forwarded-*` headers should be trusted only from explicitly configured trusted proxies. Never let arbitrary clients use self-asserted headers to pick a higher-privilege chain.

### 9.4. Slashes, Encoding, and URL Normalization

These URLs can be treated differently by proxies, servers, firewalls, and matchers:

| Request | What to check |
|---|---|
| `/api/orders` | Enters Standard API chain. |
| `/api/partner/invoices` | Enters Partner API chain ahead of Standard API. |
| `/api2/orders` | Must never match `/api/**` via naive string prefix checks. |
| `/API/orders` | Case sensitivity depends on matcher/router. |
| `/api/orders/` | Trailing slash may differ from exact route. |
| `/api/%2e%2e/admin` | Encoding/traversal must be checked across firewall, gateway, and router. |
| `/api/orders;param=x` | Semicolons/path parameters can affect canonicalization. |
| `/api/orders?tenant=another` | Query parameters are not part of path matchers; tenant access requires business authorization. |

Spring Security Servlet typically relies on `StrictHttpFirewall` to reject abnormal URLs before matchers run. For WebFlux, evaluate the HTTP server, proxy, and version-specific reactive firewall separately. Never relax encoded slashes or path normalization just to "make a matcher match" without checking for bypasses.

### 9.5. ERROR/FORWARD Dispatches and Actuator Management Ports

On Servlet, forward/error dispatches can follow different paths and dispatcher types than the original request. A rule for `/error` applies only if the security proxy intercepts that dispatch; 403s on error pages call for checking filter registrations and exception handling.

Actuator management endpoints can run on a separate application context or port. Do not assume the main app's chains protect every management port. Inspect exposure settings, network boundaries, actual contexts, and corresponding security chains.

## 10. Which Chain Owns CORS, CSRF, Headers, and Sessions?

A primary benefit of multiple chains is separating HTTP policies by **client and credential type**.

### 10.1. CORS: Selected by the Running Chain

CORS preflights must run before authentication because preflights usually lack the session cookie or Bearer token of the main request. In our example, the two API chains use separate `CorsConfigurationSource` beans.

CORS permits an origin/method/header per browser policy; it **does not grant authorization** to call the API. After preflight, the real POST request still requires a JWT and matching scope.

When enabling credentialed CORS for browser sessions, never emit literal `Access-Control-Allow-Origin: *` with credentials. Use an explicit origin allowlist, proper cookie policy, and dedicated CSRF protection.

### 10.2. CSRF: API Chains Differ from Browsers Because of Credential Transport

Browsers automatically attach session cookies, exposing state-changing requests to CSRF. The browser fallback keeps `CsrfFilter` or `CsrfWebFilter` to validate tokens on unsafe methods.

An API receiving strictly client-attached Bearer tokens—without cookies or browser auto-credentials—may omit CSRF under a verified threat model. However, **JSON, REST, WebFlux, or OAuth2 do not inherently grant CSRF immunity**. If an API accepts cookies or browser auto-sent credentials, redesign CSRF policy for that chain.

### 10.3. Security Headers/CSP/HSTS Must Be Verified per Chain

Servlet `HeaderWriterFilter` and WebFlux `HttpHeaderWriterWebFilter` emit security headers when responses traverse an active chain before commit. CSP generally needs explicit policy configuration; HSTS is trusted by browsers only over valid HTTPS.

A JSON API may not need the same HTML CSP as browser documents, yet still benefits from nosniff, cache-control, or HSTS where applicable. If a request is rejected by a gateway, server, or firewall **before** the header writer, Spring Security chain headers may be missing.

### 10.4. Sessions and Entry Points Are Signals of Which Chain Was Chosen

| Situation | Bearer API chain | Browser form-login chain |
|---|---|---|
| Anonymous request to private endpoint | Usually 401 with Bearer challenge | Usually 302 to login |
| Successful authentication | Per-request JWT | Session may persist context across requests |
| POST missing CSRF | Per API policy; e.g., no token required for Bearer-only | Usually 403 |
| 403 response | Likely insufficient authority/scope | Could be CSRF or missing role |
| Session | Stateless within configured Spring Security chain | `WebSession` / `HttpSession` per stack |

`SessionCreationPolicy.STATELESS` on Servlet or `NoOpServerSecurityContextRepository` on WebFlux does not prevent other application components from creating sessions. Investigate unwanted cookies/sessions outside the security chain as well.

## 11. Testing Servlet with MockMvc: Proving the Right Chain Was Selected

Examples use `@SpringBootTest` + `@AutoConfigureMockMvc` and `spring-security-test`. Assume handlers/fixtures exist for:

- `GET /api/catalog/items` returning 200.
- `GET /api/orders` returning 200 with a valid JWT.
- `GET /api/partner/reports` returning 200 with `partner.read`.
- `POST /api/partner/invoices` returning 201 with `partner.write`.
- `POST /profile` returning 204 when logged in with CSRF.
- `GET /assets/app.css` returning 200 if the asset exists.

Assertions expecting 200/201/204 succeed only when controllers/fixtures exist; security authorization tests should not depend on out-of-scope business data.

```java
@SpringBootTest
@AutoConfigureMockMvc
class MultiChainServletTest {

    @Autowired MockMvc mvc;

    @Test
    void anonymousPartnerApiReturns401NotLoginRedirect()
            throws Exception {
        mvc.perform(get("/api/partner/reports"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void partnerRequiresPartnerAuthority() throws Exception {
        mvc.perform(get("/api/partner/reports")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void standardApiAllowsPublicCatalog() throws Exception {
        mvc.perform(get("/api/catalog/items"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void anonymousStandardApiIs401() throws Exception {
        mvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void browserAnonymousGetsLoginRedirect() throws Exception {
        mvc.perform(get("/profile"))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void browserPostMissingCsrfIs403() throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void browserPostWithCsrfReachesController() throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void api2DoesNotAccidentallyMatchApiPrefix() throws Exception {
        mvc.perform(get("/api2/orders"))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void partnerPreflightUsesPartnerCors() throws Exception {
        mvc.perform(options("/api/partner/invoices")
                .header("Origin", "https://partner.example.com")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "authorization,content-type"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://partner.example.com"));
    }

    @Test
    void standardOriginIsNotAllowedForPartnerPreflight()
            throws Exception {
        mvc.perform(options("/api/partner/invoices")
                .header("Origin", "https://client.example.com")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "authorization,content-type"))
            .andExpect(status().isForbidden());
    }
}
```

Static imports:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

Other imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;
```

**Test notes:**

- Spring Security Test's `jwt()` creates a mocked authentication suitable for testing roles/scopes and matchers; **it does not check JWT signature, issuer, audience, or expiry**. Run decoder tests separately.
- The CORS rejection test asserts 403 per Spring CORS's typical default; custom handlers can differ. The invariant to prove is that **untrusted origins receive no permission header**.
- The `/api2/orders` test confirms the browser fallback is selected, even if that route does not exist. When anonymous, authorization/entry point usually runs before 404, though adjust assertions if the entry point is customized.
- If a 200 test lacks a handler fixture, the response may be 404 after security passes; add a stub route rather than weakening authorization just to "get 200."

### 11.1. Testing Chain Priority with Controlled Swaps

On a test branch, swap Partner API's `@Order(1)` with Standard API's `@Order(2)`. Re-run `partnerRequiresPartnerAuthority()` and `partnerPreflightUsesPartnerCors()`.

One or both will fail because Partner API requests are intercepted by Standard API first: partner authority is bypassed or the Origin policy is wrong. Restore proper ordering and keep those tests as regression guards.

**Checking 401 alone is insufficient:** both Partner API and Standard API return 401 to anonymous callers. To prove the right chain ran, test **policy differences** such as partner authority and partner CORS.

## 12. Testing WebFlux with WebTestClient

On WebFlux, bind `WebTestClient` to the application context and apply Spring Security Test:

```java
@SpringBootTest
class MultiChainReactiveTest {

    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void init() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void anonymousPartnerApiReturns401() {
        client.get().uri("/api/partner/reports")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void partnerRejectsJwtWithOnlyOrdersScope() {
        client.mutateWith(mockJwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read")))
            .get().uri("/api/partner/reports")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void standardApiPublicCatalogIsAccessible() {
        client.get().uri("/api/catalog/items")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void apiAnonymousGets401() {
        client.get().uri("/api/orders")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void browserAnonymousGetsLoginRedirect() {
        client.get().uri("/profile")
            .exchange()
            .expectStatus().is3xxRedirection();
    }

    @Test
    void browserPostWithoutCsrfGets403() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .post().uri("/profile")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void partnerPreflightAllowsPartnerOrigin() {
        client.options().uri("/api/partner/invoices")
            .header("Origin", "https://partner.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "authorization,content-type")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "Access-Control-Allow-Origin",
                "https://partner.example.com");
    }

    @Test
    void partnerPreflightRejectsStandardApiOrigin() {
        client.options().uri("/api/partner/invoices")
            .header("Origin", "https://client.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "authorization,content-type")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void nearPrefixUsesBrowserFallback() {
        client.get().uri("/api2/orders")
            .exchange()
            .expectStatus().is3xxRedirection();
    }
}
```

Imports:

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

Requires WebFlux Test, Spring Security Test, `ReactiveJwtDecoder` configuration, and handlers if asserting 200 success. `mockJwt()` mocks security context for authorization and does not verify JWT encryption or signatures.

### 12.1. Two Negative Tests Matter More Than One Positive Test

To prove the Partner API chain is selected, include at least:

1. A valid JWT **missing the partner scope** → 403.
2. A CORS preflight from the **Standard API origin** to the Partner API → rejected.

If both still pass after swapping chain orders, verify whether they actually exercised differentiating policies. Log selected chains or assert a chain-specific header if needed.

### 12.2. Do Not Assert Status Alone

A request can return 403 from CSRF **before** authorization runs. When testing partner write scope on a CSRF-disabled API chain, 403 points more cleanly to authorization; when testing browser POSTs, supply a valid CSRF token before concluding a role is missing.

Use a GET to a role-protected resource, or an unsafe request with a valid CSRF token, to isolate the cause of a 403.

## 13. Impact of Selecting the Wrong Chain on HTTP Protection Layers

| Symptom | Chain likely running instead | Why check it |
|---|---|---|
| API `GET /api/orders` returns 302 login | Browser fallback instead of API | Form login entry point handles anonymous requests |
| API `POST /api/orders` returns 403 CSRF | Browser fallback instead of API | Browser chain enables CSRF |
| Partner JWT lacking scope gets in | Standard API instead of Partner API | Partner authority rule never executed |
| Partner origin rejected by CORS | Standard API instead of Partner API | Different API CORS allowlist |
| Standard origin works on Partner API | Standard API instead of Partner API | May expose unintended origin |
| Browser URL lacks CSP | Missed browser chain or `web.ignoring` | Browser header writer never ran |
| Unwanted session appears on API | Browser chain or another component creates session | Effective session policy differs from assumption |
| API lacks HSTS behind TLS proxy | Wrong scheme or proxy header policy | HSTS applies only over valid HTTPS |
| 400 before authentication | Blocked by HTTP firewall/server/proxy | No chain was necessarily chosen |
| 403 on error page hides root cause | ERROR/FORWARD dispatch and matching | Security policy on dispatch may differ |

One failure often spans layers: e.g., the browser shows "CORS error" while backend logs reveal the actual request got CSRF 403, or a gateway returned a response without CORS headers. Always inspect **preflight** and **main request** separately, and distinguish backend responses from gateway responses.

## 14. Observing Which Chain Is Actually Selected

### 14.1. Controlled Logging

In development environments:

```properties
# Servlet
logging.level.org.springframework.security.web.FilterChainProxy=TRACE

# WebFlux
logging.level.org.springframework.security.web.server=TRACE

# When more context is needed:
logging.level.org.springframework.security=DEBUG
```

Exact logger names and detail vary by version. TRACE is verbose; never leave it on continuously in production or log Bearer tokens, session cookies, CSRF tokens, or sensitive payloads.

On Servlet, enable logs showing constructed filter chains at startup and per-request filtering. On WebFlux, watch security WebFilters and matchers/authorization alongside request/correlation IDs.

**Never infer "properly protected" from a single "Securing request" log line.** Confirm which chain ran, which policies applied, which filter stopped the request, and whether the handler ran.

### 14.2. Diagnostic Order for a 401/302/403 Error

1. **Reconstruct the request:** method, backend URL post-rewrite, Origin, credentials, cookies, CSRF token (redact secrets).
2. **Identify the entry point:** which application context/port received the request, did it enter the security proxy, did the HTTP firewall block it?
3. **Find the first matching chain:** inspect `@Order` and every chain's matcher, including the fallback.
4. **Find the terminating filter:** CORS, CSRF, authentication, authorization, header writer, redirect, or handler.
5. **Inspect chain policies:** Bearer/form, authorities, session policy, CSRF exemptions, CORS source, CSP/HSTS.
6. **Write two tests:** one for a request expected to pass, and one for a request blocked by a **differentiating policy** between chains.

For instance, `GET /api/partner/reports` returning 401 to an anonymous request **does not prove** the Partner API chain ran because Standard API also returns 401. Add tests with a wrong partner scope and a differing CORS origin to verify the exact chain.

## 15. Regression Matrix to Run Before Deployment

| Scenario | Expected chain | Outcome to prove |
|---|---|---|
| `GET /api/partner/reports` anonymous | Partner | 401 |
| `GET /api/partner/reports` JWT lacking `partner.read` | Partner | 403 |
| `GET /api/partner/reports` JWT with `partner.read` | Partner | Handler runs if endpoint exists |
| `POST /api/partner/invoices` JWT with only `partner.read` | Partner | 403 missing `partner.write` |
| `OPTIONS /api/partner/invoices` from Partner origin | Partner | CORS preflight allowed |
| `OPTIONS /api/partner/invoices` from Standard API origin | Partner | Must not return allow-origin for this origin |
| `GET /api/catalog/items` anonymous | Standard API | Public via authorization, still carries headers |
| `GET /api/orders` anonymous | Standard API | 401, no login redirect |
| `POST /api/orders` JWT lacking `orders.write` | Standard API | 403 |
| `OPTIONS /api/orders` from Standard API origin | Standard API | CORS preflight allowed |
| `OPTIONS /api/orders` from Partner origin | Standard API | Rejected by CORS per sample policy |
| `GET /profile` anonymous | Browser fallback | Login redirect |
| `POST /profile` logged in, missing CSRF | Browser fallback | 403 before handler |
| `POST /profile` logged in, valid CSRF | Browser fallback | Handler can execute |
| `GET /admin/reports` role USER | Browser fallback | 403 |
| `GET /assets/app.css` anonymous | Browser fallback | Public asset and security headers per policy |
| `GET /api2/orders` anonymous | Browser fallback | Does not falsely match `/api/**` |
| `GET /new-feature` anonymous | Browser fallback | New route is not unintentionally public |
| Abnormally encoded URL | Proxy/server/firewall + matcher | No policy bypass from normalization differences |
| Request via reverse proxy rewrite | Chain per real backend path | Public URL and backend path verified together |

This is **the expected matrix for the sample configuration**, not a claim that every Spring Security app emits identical statuses. When a handler does not exist, status may be 404 after authorization passes; with custom entry points, codes may differ from 302/401. What matters is **enforcing the right security policy on each request**.

## 16. Operational Mistakes Easy to Overlook

### 16.1. Chains Sharing the Same `@Order`

If two overlapping chains share the same order, never rely on method order in the source file or bean discovery order. Assign distinct explicit orders and test requests in the overlap.

### 16.2. Thinking One `HttpSecurity` Is "Global Shared Config"

Each `http.build()` produces a chain with **its own** filters. When configuring an API chain, never assume `.cors()`, `.headers()`, or `.csrf()` options set on the browser chain also apply to the API chain. Shared policies must be explicitly configured on every applicable chain or extracted into reusable configuration helpers.

The same applies to `ServerHttpSecurity`: each chain configuration must explicitly declare its own policies. Never infer shared filters from source proximity or bean names.

### 16.3. Configuring CORS at Multiple Layers

An API gateway can answer preflights at the edge, Spring Security can handle preflights in the chain, and MVC/WebFlux routers can define CORS policies. Differing allowlists produce duplicate or conflicting headers causing browser rejections. Pick a single CORS owner, test end-to-end, and manage allowed credentials cleanly.

### 16.4. Relaxing CSRF to Fix API Errors Caused by Wrong Matchers

When an API falls into the browser fallback, Bearer POSTs can hit CSRF 403. Disabling CSRF app-wide "makes the error go away" while stripping protection from browser sessions. Fix `@Order`/`securityMatcher` so API calls hit the API chain, and keep CSRF on browser routes.

### 16.5. Adding a Separate Chain for Every Role

Creating a separate chain for each role despite identical authentication/CSRF/CORS spawns dozens of overlapping matchers. Usually one chain with clear authorization rules is far cleaner. Splitting chains is an architectural choice about the **HTTP security pipeline**, not a substitute for an authorization manager.

### 16.6. Custom Filters Registered Twice

A Servlet `Filter` bean can be auto-registered by the container and also added to `SecurityFilterChain` via `addFilterBefore/After`; a WebFlux `WebFilter` can be both a global bean and added to a `SecurityWebFilterChain`. The filter then runs twice, producing confusing logs, headers, or side effects.

Decide explicitly whether a filter is global or chain-scoped and verify execution order. Never re-implement JWT validation or CSRF manually when Spring Security provides built-in support.

## 17. Practice Exercises and Guided Answers

### Exercise 1 — Pick the Chain for Seven Requests

Using the three chains in section 6, given:

1. `GET /api/partner/reports`.
2. `POST /api/partner/invoices`.
3. `GET /api/catalog/items`.
4. `OPTIONS /api/orders` with preflight headers.
5. `POST /profile`.
6. `GET /api2/orders`.
7. `GET /admin/reports`.

**Task:** record the selected chain and key verification layers without guessing missing-credential HTTP codes yet. Hint: the first two enter Partner chain; the next two enter Standard API; the last three enter browser fallback.

### Exercise 2 — Swap Standard and Partner Order

Reorder to `@Order(1) Standard API /api/**` and `@Order(2) Partner API /api/partner/**`. Run partner scope and partner origin tests.

**Question:** Why might the anonymous 401 test still pass even though the system is misconfigured? Because both chains have Bearer entry points returning 401; you must test **policies that differ** between them.

### Exercise 3 — One Chain or Two Chains?

Routes `/api/catalog/**` (public) and `/api/admin/**` (admin scope) both use JWT, the same CORS, and stateless policy. A team proposes a dedicated chain for `/api/admin/**`.

**Task:** compare both designs and decide based on actual pipeline differences. If only authority differs, one API chain with dedicated rules usually suffices; a separate chain makes sense if the admin API truly has different authentication or HTTP protection policies.

### Exercise 4 — Browser 403 Due to Wrong API Matcher

A `POST /api/orders` request with a valid Bearer token gets CSRF 403 after adding a browser fallback. Identify which chain is actually selected; check `@Order` and matchers. Adjust CSRF exemptions only after proving why the API needs a different policy from the browser. Add tests for both API POST and browser POST missing CSRF so fixing one doesn't break the other.

### Exercise 5 — Partner CORS

Construct a preflight:

```http
OPTIONS /api/partner/invoices HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization
```

**Task:** explain why this request must be rejected under the lesson's configuration and why allowing the Standard API origin indicates the wrong chain/policy ran. Compare with a request from `https://partner.example.com`.

### Exercise 6 — WebFlux and Reactive Context

Add a functional route `GET /api/partner/status` in WebFlux, using `ReactiveSecurityContextHolder` to read `Authentication` in the reactive pipeline. Write `mockJwt()` tests for `partner.read` and a token missing `partner.read`; verify the new route enters the Partner chain even though declared with `RouterFunction`.

### Exercise 7 — Combining Reverse Proxy and Management Port

A gateway rewrites public `/service-a/api/orders` to backend `/api/orders`, while Actuator runs on a separate management port. Describe which chain protects the backend route, where Actuator's own policy lives, and why the main app's security config **does not** automatically cover a separate management context.

## 18. Self-Check Questions

**1. Two chains both match a request. Does Spring Security merge filters from both?**  
No. The proxy selects only the first matching chain in configured order.

**2. Why is `@Order(1) /api/**` ahead of `@Order(2) /api/partner/**` dangerous?**  
Because `/api/**` matches partner requests too, shadowing the dedicated Partner chain.

**3. Should you split chains when only roles differ?**  
Usually not if authentication/CSRF/CORS/session/header policies are identical; one chain with authorization matchers suffices.

**4. Does `permitAll()` bypass CSRF, CORS, or the header writer?**  
No. It is an authorization-layer decision inside the chain.

**5. Why can an API return a 302 login redirect instead of 401?**  
The request likely fell into the browser form-login fallback due to wrong matchers or chain order.

**6. Beyond an anonymous 401 test, what must you verify to confirm the Partner chain ran?**  
Test partner scope, partner-specific CORS origin, and a behavior that differs from Standard API.

**7. Does WebFlux use Servlet `SecurityFilterChain` or `HttpSecurity`?**  
No. WebFlux uses `SecurityWebFilterChain`, `ServerHttpSecurity`, and `WebFilterChainProxy`.

**8. Does a fallback chain protect every request in the system, including a separate Actuator port?**  
Not by default; verify application contexts/ports, filter registrations, and the actual path of management endpoints.

## 19. Architectural Takeaways

- **Multiple security chains** model distinct HTTP zones with different authentication, sessions, CSRF, CORS, or entry points.
- **`FilterChainProxy` and `WebFilterChainProxy` select only the first matching chain.** Specialized chains precede general chains; fallbacks go last.
- **`securityMatcher` picks the chain; `requestMatchers`/`pathMatchers` pick authorization rules inside the chain.** Inner rules cannot broaden outer chain matchers.
- **Never assume chains share configuration.** Configure CSRF, CORS sources, JWT, headers, and session policy explicitly per chain.
- **Unmatched requests create HTTP protection gaps.** Proper fallbacks and negative tests prevent gaps when adding new routes.
- **Client and credential scope drives CSRF policy.** Browser sessions need CSRF protection on unsafe methods; Bearer-header-only APIs can adopt a different policy after threat-model verification.
- **Verify chain boundaries using differentiating policies**, not merely shared 401/403 status codes. Test scopes, Origins, redirects, headers, OPTIONS, near-match paths, and gateway-rewritten URLs.
