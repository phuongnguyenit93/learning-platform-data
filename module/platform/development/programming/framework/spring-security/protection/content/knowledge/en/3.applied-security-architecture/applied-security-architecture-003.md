# FilterChainProxy, WebFilterChainProxy, and Protection Scope

> **Chapter:** Applied Security Architecture  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defenses with Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions, web attack testing, and deployment diagnostics.  
> **Lesson focus:** Determining precisely **which requests Spring Security protects, by which chain, and at which layer** on both Servlet and Reactive WebFlux. This lesson does not treat `@EnableWebSecurity` or `@EnableWebFluxSecurity` annotations as proof that every URL is protected.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish the roles of `FilterChainProxy`, `WebFilterChainProxy`, and the `SecurityFilterChain`/`SecurityWebFilterChain` instances inside them.
2. Trace a request from the HTTP port through Servlet/WebFlux filters, chain-selection matchers, security filters, and authorization to the handler.
3. Explain the differences between **matching a chain**, **`permitAll()`**, **`denyAll()`**, **`authenticated()`**, and **bypassing the security chain**.
4. Predict outcomes when multiple chains match, when no chain matches, when a new route is added, or when a request uses an unexpected method or URL.
5. Design protection scopes for browser sessions and Bearer token APIs while keeping CSRF/CORS/security headers/CSP/HSTS aligned with appropriate authentication policies.
6. Write MockMvc/WebTestClient tests proving both **allowed paths** and **paths that must be rejected**, while recognizing protection boundaries created by proxies, gateways, URL encoding, and dispatchers.

## 2. Protecting a URL Involves Multiple Checkpoints

The question "Is `GET /admin` protected by Spring Security?" must be broken into five questions:

1. Did the request reach the right application and the right filter/web-filter chain?
2. Did the security proxy receive the request, and did the request pass the HTTP firewall?
3. Does a `SecurityFilterChain` or `SecurityWebFilterChain` **match the request**? If multiple match, which one is first?
4. Which security filters **are present in the selected chain**? Are CORS, CSRF, headers, authentication, session, or other mechanisms enabled?
5. Is the authorization rule for that request `permitAll`, `authenticated`, `hasRole`, `denyAll`, or a custom `AuthorizationManager`?

Scope can be expressed as a chain of conditions:

```text
Request arrives at the application
  → Enters Spring Security integration filter
    → Passes HTTP firewall (if applicable)
      → First matching chain is selected
        → Security filters in that chain run
          → Checks for authentication/CSRF/CORS/authorization...
            → Application handler
```

**A `permitAll()` request can still be protected by many other layers.** Conversely, a request completely outside the proxy or matching no security chain will not receive the defenses of those chains, regardless of annotations on the controller. Method security, if enabled, can apply to a downstream method call, but it does not retroactively restore bypassed HTTP protection layers.

### 2.1. What Dimensions Make Up "Scope"?

| Dimension | Example | Common pitfall |
|---|---|---|
| **Application entry point** | Reverse proxy → Servlet container / Reactor Netty | Assuming Spring Security checked a request stopped at a gateway or arriving through a separate management port |
| **Filter registration scope** | URL patterns, dispatcher types on Servlet; `WebFilter` chain on WebFlux | Registering the security proxy on specific mappings while thinking it intercepts every request |
| **Chain matcher scope** | `/api/**`, `/admin/**`, GET/POST methods | Defining only `/api/**` and leaving a new `/internal/**` URL exposed |
| **Per-feature scope** | CSRF only on unsafe methods per matcher; CORS only on matching origin/method | Assuming `permitAll()` automatically disables CSRF or CORS |
| **Authorization scope** | Roles, scopes, HTTP methods, endpoints | Placing an `/admin/**` rule inside a chain that only matches `/api/**` |
| **Browser protection scope** | CSP, HSTS, `SameSite` cookies, TLS | Assuming every response carries CSP/HSTS even when bypassing the header filter or served without HTTPS |

To audit a policy, you must verify the **path**, **HTTP method**, **credential type used by the client**, **Servlet vs. WebFlux stack**, and **infrastructure routing path**.

## 3. Servlet Architecture: Where Does `FilterChainProxy` Sit?

In Spring MVC on the Servlet stack, the Servlet container manages `jakarta.servlet.Filter` instances and target servlets. Spring Security typically hooks into this chain through `DelegatingFilterProxy`, which delegates to the Spring bean named `springSecurityFilterChain` — the `FilterChainProxy` instance.

```mermaid
flowchart TB
    R["HTTP request"] --> N["Reverse proxy / Servlet container"]
    N --> S["Servlet FilterChain"]
    S --> D["DelegatingFilterProxy"]
    D --> P["FilterChainProxy bean: springSecurityFilterChain"]
    P --> F{"Accepted by HttpFirewall?"}
    F -- "No" --> X["Rejected response before controller"]
    F -- "Yes" --> M{"First matching SecurityFilterChain?"}
    M -- "API Chain" --> A["API security filters"]
    M -- "Browser Chain" --> B["Browser security filters"]
    M -- "No chain" --> O["Continues Servlet chain: no security filters selected"]
    A --> O2["Continues if no filter blocks"]
    B --> O2
    O2 --> C["DispatcherServlet / controller"]
    O --> C
```

### 3.1. Components with Distinct Responsibilities

| Component | Primary role | Do not mistake it for |
|---|---|---|
| Servlet container | Receives requests, selects Servlet filters and servlets; manages dispatcher types | Does not generate Spring Security rules for every URL |
| `DelegatingFilterProxy` | Bridges the container with the security bean in the Spring context | Does not hold business authorization rules |
| `FilterChainProxy` | Manages the firewall and selects the first matching security chain | Does not run all matching chains or merge configs |
| `SecurityFilterChain` | Pairs a request-matching condition with a list of security filters | Not a Servlet filter registered directly with the container |
| `HttpSecurity` | DSL/builder that constructs a security chain | Not the runtime request processor itself |
| `AuthorizationFilter` | Applies `AuthorizationManager` to requests reaching authorization | Does not replace CSRF, authentication, or firewall |
| `DispatcherServlet` | Routes Spring MVC controllers/handlers | Not responsible for pre-MVC HTTP security filtering |

With multiple `SecurityFilterChain` beans, `FilterChainProxy` evaluates them in order and **runs only the filters of the first chain where `matches(request)` is true**. If no chain matches, Spring Security will not run application security filters for that request through the proxy, even though the proxy may have run HTTP firewall checks before chain selection.

### 3.2. HTTP Firewall Is Not Authorization

`HttpFirewall`—usually `StrictHttpFirewall` in default Servlet configurations—inspects dangerous or unnormalized request shapes. Rejection can occur **before** the request is checked against chain matchers and before the controller. This reduces discrepancies when layers interpret URLs with complex encodings, delimiters, or invalid characters.

If you encounter a 400 for an unusual URL, do not jump to blaming controller validation. The request may have been rejected by a reverse proxy, the Servlet container, or the Spring Security firewall. At the same time, do not relax the firewall just to work around an API path that is awkward to encode; trace how each layer canonicalizes URLs and affects matchers.

### 3.3. Proxy Registration: An Often-Overlooked Boundary

Spring Boot's Spring Security integration normally registers `DelegatingFilterProxy` automatically. In manually configured Servlet applications, developers must ensure the proxy is actually included in the required Servlet filter chain.

Consider:

- **URL mapping** of Servlet filters and the application; paths outside the mapping never pass through the proxy.
- **Dispatcher types**: `REQUEST`, `ASYNC`, `ERROR`, `FORWARD`, and `INCLUDE` are processed per registration and filter type. Do not assume every dispatch shares the exact policy of the initial request.
- **Order relative to custom Servlet filters**: system filters ahead of the proxy can read/write responses or terminate requests before Spring Security participates.
- **Multiple `DispatcherServlet` instances or separate servlets**: Spring MVC matchers can depend on servlet path; never use raw URL paths alone as proof that every servlet enforces the same policy.
- **Double-registered custom filters**: a Spring `Filter` bean auto-registered by the Servlet container and also added via `http.addFilterBefore/After(...)` can execute twice.

```text
A custom Filter that is a global Spring bean
           + added to SecurityFilterChain
           = potential double registration / double execution
```

When a custom filter should run only inside a security chain, suppress or disable its automatic Servlet registration, using `FilterRegistrationBean` with `setEnabled(false)` where appropriate.

## 4. WebFlux Architecture: How Does `WebFilterChainProxy` Receive Requests?

Spring Security Reactive uses `org.springframework.web.server.WebFilter` and `SecurityWebFilterChain` built by `ServerHttpSecurity`. The coordinating proxy is `WebFilterChainProxy`. It participates in WebFlux's `WebFilter` pipeline without Servlet's `DelegatingFilterProxy`.

```mermaid
flowchart TB
    R["HTTP request"] --> N["Reactor Netty / WebFlux HttpHandler"]
    N --> W["Application WebFilter chain"]
    W --> P["WebFilterChainProxy"]
    P --> M{"First chain with matching matcher?"}
    M -- "API" --> A["API Security WebFilters"]
    M -- "Browser" --> B["Browser Security WebFilters"]
    M -- "No" --> C["WebFilter chain continues outside Spring Security"]
    A --> D["Authentication / CSRF / CORS / authorization..."]
    B --> D
    D --> E{"Does a filter block the request?"}
    E -- "No" --> C
    E -- "Yes" --> X["Response 401, 403, redirect, preflight..."]
    C --> H["DispatcherHandler / functional handler"]
```

This conceptual diagram omits drawing the HTTP firewall separately. The WebFlux server, reverse proxy, and (depending on version/config) reactive exchange firewall can all inspect requests before the handler. Check runtime configuration when determining which layer rejected a URL.

### 4.1. `SecurityWebFilterChain` Is Not a Servlet Filter Chain

| Question | Servlet | WebFlux |
|---|---|---|
| Primary proxy | `FilterChainProxy` | `WebFilterChainProxy` |
| Selected chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Chain-building DSL | `HttpSecurity` | `ServerHttpSecurity` |
| Chain-level matcher | `RequestMatcher` | `ServerWebExchangeMatcher` |
| Authorization DSL | `authorizeHttpRequests` | `authorizeExchange` |
| Request being processed | `HttpServletRequest` | `ServerWebExchange` |
| How filters run | `doFilter(request, response, chain)` | `Mono<Void> filter(exchange, chain)` |
| Context holding authentication | `SecurityContextHolder` typically uses a thread-based strategy | `ReactiveSecurityContextHolder` uses Reactor Context |
| State storage | `HttpSession`, `SecurityContextRepository` | `WebSession`, `ServerSecurityContextRepository` |

A WebFlux application can still run atop a Servlet container via an adapter; even then, WebFlux security code must be written using reactive APIs. Do not mix both configurations just because Tomcat is running; identify the actual web application type and pipeline.

### 4.2. Reactor Context Is WebFlux's Identity Boundary

In a reactive pipeline, threads can switch between processing stages. `Authentication` must be accessed from Reactor Context when needed, for example:

```java
@GetMapping("/me")
Mono<String> currentUser() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName)
        .defaultIfEmpty("anonymous");
}
```

If you read Servlet-style `SecurityContextHolder.getContext()` in WebFlux or call `.subscribe()` on a publisher detached from the request pipeline, the result may lack the right context. Passing a route through a security chain is not enough: custom code must preserve reactive context so downstream access decisions remain valid.

### 4.3. Not Every `WebFilter` Is a Security Filter

Applications can register global `WebFilter` beans for logging, locale checks, or correlation IDs. Those filters execute according to their own registration scope and order; they do not automatically become part of `SecurityWebFilterChain`.

A custom `WebFilter` both declared as a global bean and added via `ServerHttpSecurity.addFilterAt(...)` can execute in two places. When protecting a route, distinguish global filters from security filters confined to the matched chain.

## 5. Two Decisions Always Made in Order

**Decision 1 — Select the chain:** the proxy/chain-level matcher decides which chain handles the request.

**Decision 2 — Evaluate permissions:** authorization rules are read **only inside the selected chain**.

```mermaid
flowchart TD
    R["Request: GET /api/orders"] --> C1{"Chain #1: /api/admin/** ?"}
    C1 -- "No" --> C2{"Chain #2: /api/** ?"}
    C2 -- "Yes" --> S2["Select API chain; STOP checking other chains"]
    C2 -- "No" --> C3{"Chain #3: fallback ?"}
    C3 -- "Yes" --> S3["Select fallback"]
    C3 -- "No" --> NONE["No Spring Security chain protects this request"]
    S2 --> AUTH2{"API authorization + other filters"}
    S3 --> AUTH3{"Fallback authorization + other filters"}
    AUTH2 --> RESULT["Allow or block"]
    AUTH3 --> RESULT
```

### 5.1. Commonly Confused Expressions

| Concept | Actual meaning | Example |
|---|---|---|
| `securityMatcher("/api/**")` on Servlet | The entire chain applies only to requests with matching paths | `/profile` does not enter the API chain |
| `securityMatcher(ServerWebExchangeMatchers.pathMatchers("/api/**"))` on WebFlux | Equivalent at the reactive exchange level | `/api/users` enters the API chain |
| `requestMatchers(...).permitAll()` | Once inside the chain and reaching authorization, this request is permitted | `/api/public/**` is public but still goes through security filters |
| `pathMatchers(...).permitAll()` on WebFlux | Reactive authorization rule inside the chain | Does not determine which chain is selected |
| `authenticated()` | Requires an authenticated user | Does not require a specific authority on its own |
| `hasRole("ADMIN")` / `hasAuthority(...)` | Requires a specific authority per configured authority mapping | Test principals/tokens with the right authorities |
| `denyAll()` | Authorization rule rejecting everyone | Useful for unmapped URLs; does not replace business filters |
| `web.ignoring()` on Servlet | Excludes the specified matcher from the Spring Security filter chain | Loses security headers/CSRF/CORS/... provided by that chain |
| No `SecurityFilterChain` matches | No chain security filters are executed | Can leave URLs outside `/api/**` unprotected |
| No `SecurityWebFilterChain` matches | Same on WebFlux | Can leave new WebFlux routes unprotected |

**Special note:** `permitAll()` is **an authorization-layer decision**, not a pass through every other check. When an invalid Bearer token is present, the authentication filter can reject even a public resource. When a browser POST lacks a CSRF token, the CSRF filter can return 403 even if the URL is `permitAll()`.

### 5.2. "First Match Wins" Easily Creates Shadowing

Consider this ordering:

```text
@Order(1)  securityMatcher("/**")
@Order(2)  securityMatcher("/api/**")
```

The first chain matches every URL, so the API chain below it is never selected. An API expecting Bearer 401 may be redirected to form login 302 or given the wrong CSRF/session policy.

Standard arrangement:

```text
@Order(1)  securityMatcher("/api/admin/**")
@Order(2)  securityMatcher("/api/**")
@Order(3)  fallback: no securityMatcher declared
```

Beyond priority between chains, **rule order inside a chain** must also go from specific to general. For instance, `requestMatchers("/admin/**").hasRole("ADMIN")` must precede `anyRequest().authenticated()`. If reversed, `hasRole` will never be evaluated for requests already matched by the broader rule.

### 5.3. Security Rules Cannot Apply to URLs Outside the Chain

**Logically flawed** example:

```java
http
    .securityMatcher("/api/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/admin/**").hasRole("ADMIN")
        .anyRequest().authenticated());
```

`GET /admin/users` **never enters this chain** because the chain level only accepts `/api/**`. The internal `/admin/**` rule does not expand the chain's scope. If a fallback permits `/admin/users`, the admin policy you thought you configured does not actually protect that route.

## 6. Servlet Example: Two Chains, One Clear Protection Scope

Assume a Spring Boot/Spring MVC application has:

- `/api/**`: API accepting only Bearer JWTs in headers, not using cookies/sessions as credentials.
- `/login`, `/profile`, `/admin/**`: browser UI using form login and sessions.
- `/assets/**`: static resources accessible publicly while still receiving security headers.
- All other URLs: require authentication via the browser fallback chain.

```java
package example.security;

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

@Configuration
@EnableWebSecurity
public class ServletSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .cors(Customizer.withDefaults())
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
        return http
            // No securityMatcher: this chain acts as fallback.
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
}
```

**Prerequisites for running this code:** the application needs Spring Security Web, OAuth2 Resource Server/JWT dependencies, and valid JWT decoder configuration (such as `issuer-uri`). Real controllers/routes must also exist for requests to succeed. The example itself does not provide a JWT issuer, custom form view, or user store. If JWT verification is not configured, integration tests will fail even when chain matchers are right.

**Why is API CSRF disabled?** Under this assumption, the API authenticates using Bearer tokens explicitly attached by the client, not browser-supplied credentials. If an application uses cookie sessions, browser-cached Basic auth, or similar mechanisms for state changes, you must analyze CSRF risk and enable protection appropriately. Do not use the "REST/JSON" label as a blanket excuse to disable CSRF.

**Why is `/assets/**` set to `permitAll`?** Public resources still pass through the browser chain and receive the security headers configured on that chain. If `web.ignoring()` were used instead, those resources would skip Spring Security's filter-level defenses.

### 6.1. Adding Scoped CORS

If a frontend at `https://client.example.com` calls the API from another origin, define an explicit allowlist:

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://client.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
    cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
    cors.setMaxAge(1800L);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
```

Imports for this snippet:

```java
import java.util.List;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
```

Spring Security handles CORS early so preflight requests are not blocked by authentication. `OPTIONS /api/orders` from a valid origin can be answered before reaching the controller. CORS is a browser policy, **not identity verification**; the actual `POST /api/orders` request still requires a Bearer token and authorization.

In applications with multiple `CorsConfigurationSource` beans or CORS at the MVC/gateway layer, ensure configurations are consistent and the intended source is used by the selected chain. If credentials are enabled, never return wildcard `Access-Control-Allow-Origin: *` for credentialed requests; allow only trusted origins with matching settings.

### 6.2. Servlet Scope Diagram After Configuration

```mermaid
flowchart TD
    R["Servlet request"] --> P["FilterChainProxy"]
    P --> Q{"Path /api/** ?"}
    Q -- "Yes" --> A["API chain: Bearer, stateless, CORS; CSRF disabled per threat model"]
    Q -- "No" --> W["Browser fallback: form login, CSRF, CSP, headers"]
    A --> G{"API rule: GET /api/public/**?"}
    G -- "Yes" --> PER["permitAll (other filters still apply)"]
    G -- "No" --> AUT["authenticated"]
    W --> H{"Asset/login, admin, or other route?"}
    H -- "Asset/login" --> PER2["permitAll"]
    H -- "Admin" --> ROL["hasRole ADMIN"]
    H -- "Other" --> AUT2["authenticated"]
```

## 7. WebFlux Example: Same Business Scope, Completely Different API

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`. The version below is **an alternative configuration for a WebFlux application**, not to be copied alongside the Servlet configuration in a normal app.

```java
package example.security;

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

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain apiChain(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .cors(Customizer.withDefaults())
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browserChain(ServerHttpSecurity http) {
        return http
            // No securityMatcher: browser fallback.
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
}
```

Configure reactive CORS using types from `org.springframework.web.cors.reactive`:

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://client.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
    cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
```

Imports:

```java
import java.util.List;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;
```

This example uses the bean source to configure CORS for the API, though when multiple beans exist or CORS spans WebFlux/gateways, specifying the source explicitly via `cors(cors -> cors.configurationSource(corsConfigurationSource()))` in the corresponding chain is safer. Most importantly, verify that preflight requests enter **the right reactive chain**, that the policy covers the actual path, and that behavior is verified with tests.

**Stateless limitation:** `NoOpServerSecurityContextRepository` keeps Spring Security from saving/loading context via `WebSession` in the API chain. It **does not stop** handlers, gateways, or other libraries from creating a `WebSession` or cookie. Inspect `Set-Cookie` headers and actual request traces if strict statelessness is required.

**Shared principles:** The WebFlux proxy also picks only the first matching chain; `permitAll` does not skip security WebFilters; and a fallback prevents new routes from slipping outside Spring Security.

## 8. Mandatory Protection Scope Matrix from an HTTP Perspective

When serving both APIs and browsers, inspect each HTTP route from multiple angles: URL, method, credential, chain, defense layers, and response.

| Request | Expected chain | Layers to verify | Conditional expectation |
|---|---|---|---|
| `GET /api/public/news` no token | API | Firewall, CORS (if Origin present), headers, Bearer filter, `permitAll` | Reaches handler if no other filter blocks |
| `GET /api/orders` no token | API | Bearer entry point + authorization | Typically 401 |
| `GET /api/orders` invalid JWT | API | Token verification before authorization | Typically 401 |
| `GET /api/orders` valid JWT | API | Authentication + authorization | Reaches handler if permitted |
| `POST /api/orders` valid JWT | API | Bearer, CSRF policy per threat model | Not rejected for CSRF if Bearer-only |
| `OPTIONS /api/orders` valid preflight | API | CORS before authentication | Typically responds with preflight success |
| `OPTIONS /api/orders` invalid origin | API | CORS allowlist | Does not return policy allowing unknown origin |
| `GET /login` unauthenticated | Browser | Browser chain, `permitAll` | Displays/routes to login page per config |
| `POST /login` missing CSRF | Browser | Form login CSRF | Typically 403 |
| `POST /profile` cookie present, missing CSRF | Browser | CSRF | Typically 403, handler does not run |
| `GET /admin/reports` with role USER | Browser | `hasRole("ADMIN")` | Typically 403 |
| `GET /assets/app.css` no cookie | Browser | `permitAll` and security headers | Serves asset, still receives headers per policy |
| `GET /new-feature` no cookie | Browser fallback | `authenticated()` | Not accidentally public when adding a new route |
| `GET /error` or error dispatch | Depends on mapping/dispatcher | ERROR path, response commit | Do not infer from original URL; test separately |
| Abnormally encoded URL | Proxy/server/firewall | Canonicalization and matcher | May be rejected before chain/handler |

This table shows **expected outcomes for the illustrative configuration**. If a handler does not exist, the status may be 404; if security config differs, the status may be 302 or 403. Good tests verify both the status and the component that handled the request, not just a single HTTP code.

## 9. URL and HTTP Method Coverage: Designing Without Gaps

### 9.1. Map Your Resource Surface Before Picking Matchers

A scoping checklist usually starts with an **HTTP surface map**:

| Path group | Client | Credential | Authentication | CSRF | CORS | Headers / CSP |
|---|---|---|---|---|---|---|
| `/api/**` | Mobile/SPA | Bearer header | JWT / OAuth2 Resource Server | Per threat model, e.g. disabled if Bearer-only | Allowlist needed origins | API-appropriate headers |
| `/admin/**` | Browser | Session cookie | Form login + role | Enabled for unsafe methods | Usually same-origin | CSP/HSTS and appropriate headers |
| `/profile` | Browser | Session cookie | Authenticated | Enabled for POST/PUT/DELETE | Consider if cross-origin SPA | CSP/HSTS, cookie attributes |
| `/assets/**` | Browser | None needed | `permitAll` | No state-changing requests by design | Resource-dependent | Still receives headers if routed through chain |
| `/actuator/**` | Internal monitor / ops | Design-dependent | Expose only required health; restrict sensitive endpoints | Function-dependent | Usually restricted | Verify management port and policy |
| `/internal/**` | Service-to-service | mTLS/JWT/service credential | Authenticated + service authority | Per auth mechanism | Usually no browser CORS needed | Restrict via network/gateway and app |
| `/login`, `/logout` | Browser | Session | Form authentication | Protect login/logout appropriately | Usually same-origin | Headers/cookie/session |

These rows do not claim every app has these routes; they serve as an inventory template. If Actuator is exposed on a **different management port or application context**, the main app's policy is not necessarily what protects that port. Check Spring Boot Actuator config, proxies, network exposure, and the management context's actual security chain.

### 9.2. Matchers That Are Easy to Misconfigure

**Method scope.** If you write `requestMatchers(HttpMethod.GET, "/api/orders/**").permitAll()`, the rule excludes POST, PUT, and DELETE. That may be intentional; test every method rather than testing GET alone.

**Path scope.** `/api/**` and `/api/v1/**` are distinct prefixes. `/api-v1/orders` does not match `/api/**`. Case sensitivity, trailing slashes, percent-encoding, and context/servlet paths can produce results different from expectations.

**Matcher type.** On Servlet, `requestMatchers(String...)` can select different matcher implementations depending on MVC infrastructure and version; multiple servlets, MVC path matching, and servlet paths complicate matching. In such cases, configure explicit matchers fitting your system and test real requests. On WebFlux, use `ServerWebExchangeMatcher` rather than copying Servlet `RequestMatcher` patterns.

**Nested routes.** A controller with `@RequestMapping("/api")` and `@GetMapping("/orders")` typically becomes `/api/orders`, yet you must also account for context paths, servlet paths, gateway rewrites, and versioning. Test against the exact path **clients actually call**.

**Gateway prefix rewrites.** A gateway may rewrite `/service-a/api/orders` to `/api/orders` before forwarding to the backend. The backend chain evaluates the URL it receives, not the public pre-rewrite URL. Even if the gateway performs authentication, the backend still needs an explicit trust boundary and appropriate authorization.

### 9.3. Inventories Do Not Replace a Fallback

Whenever adding an endpoint, answer:

1. Which security chain covers this endpoint?
2. Does it require anonymous, authenticated, or a specific authority?
3. Does it mutate state or rely on browser-attached credentials?
4. Do the chain's CORS/security headers/session policies fit the client?
5. Which test will fail if someone accidentally changes a matcher or chain order?

A fallback with `anyRequest().authenticated()` keeps newly added routes inside a security chain. For tightly locked-down internal APIs, a `denyAll()` fallback combined with explicit route allowlisting may be appropriate. Both options serve different needs; choose according to product and access requirements rather than forcing one pattern everywhere.

## 10. `permitAll` vs. `web.ignoring`: Consequences for Browser Defenses

Suppose CSS needs to load before a user logs in.

**Protecting public assets (usually appropriate):**

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/assets/**").permitAll()
    .anyRequest().authenticated());
```

Asset requests still pass through the matching chain. Configured headers, the HTTP firewall, and relevant security filters still run.

**Bypassing the security proxy on Servlet:**

```java
@Bean
WebSecurityCustomizer ignoringCustomizer() {
    return web -> web.ignoring().requestMatchers("/assets/**");
}
```

Here, `/assets/**` requests skip the Spring Security chain filters for that matcher; for example, Spring Security's CSP/HSTS/header writers will not be added by the chain. Only do this with a clear reason and an understanding of compensating protections. This snippet requires importing `org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer`.

**WebFlux requires the same behavioral distinction:** a `SecurityWebFilterChain` granting anonymous access via `permitAll()` still applies security filters. If no chain matches or an explicit exclusion is configured, requests do not receive the policies of those security WebFilters. `WebSecurityCustomizer` is a Servlet API and is not used to configure WebFlux exclusions.

### 10.1. To Skip One Feature, Do Not Skip the Entire Chain

Real requirements often look like:

- Skip CSRF only for a signature-verified webhook endpoint that uses no browser credentials.
- Allow anonymous access to the login page while still setting security headers.
- Enable CORS on the API while disallowing cross-origin access to browser pages.
- Apply different CSP policies to different areas of the application.

These call for adjusting **the scope of a single policy/filter** or adding a dedicated chain. Bypassing the entire proxy just to "stop getting 403" can strip authentication, authorization, headers, and the HTTP firewall from the request path. Fix the specific layer causing the rejection and keep negative tests for the remaining layers.

## 11. Scope of CORS, CSRF, CSP, HSTS, and Sessions

### 11.1. CSRF Depends on the Request and How Browsers Send Credentials

CSRF exploits the browser's automatic transmission of credentials (usually session cookies) when a victim is tricked into triggering a state-changing action. In a browser chain, `CsrfFilter` (Servlet) or `CsrfWebFilter` (WebFlux) normally requires a token on unsafe methods.

```http
POST /profile HTTP/1.1
Cookie: JSESSIONID=...
Content-Type: application/x-www-form-urlencoded

displayName=Lan
```

If the configured CSRF token is missing, the POST can fail with 403 **even when the authorization rule is `permitAll`**. This shows the chain enforced another protection layer; you cannot deduce from `403` alone that the user lacked a role.

For an API relying strictly on client-attached Bearer header tokens, CSRF may not be needed on that API chain. If the API also accepts cookies or browser-attached credentials, never assume "stateless JSON = immune to CSRF."

### 11.2. CORS Is a Layer Outside Authorization

A preflight typically looks like:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Preflight requests should not have to log in to retrieve CORS policy; if authentication runs before CORS, browsers can receive 401 even when API authorization is properly configured. Check:

- Did the request enter the API chain or get caught by the browser fallback?
- Are the stack-appropriate CORS filter and `CorsConfigurationSource` active in that chain?
- Are the origin, method, and request headers permitted?
- Is a gateway handling OPTIONS itself or injecting conflicting CORS headers?

CORS allows a browser to issue a cross-origin request per policy; it **does not** prove the business request is authorized. Conversely, a misconfigured `Access-Control-Allow-Origin` does not prevent an API from being called via curl.

### 11.3. Security Headers Only Appear When Responses Pass the Header Writer

Spring Security can write `X-Content-Type-Options`, `X-Frame-Options`, cache control, and HSTS per configuration; CSP generally requires explicit configuration. If a URL is excluded via `web.ignoring` or matches no security chain, you cannot assume the chain's headers are still attached to the response.

A browser page response may require:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

**HSTS is only honored by browsers over valid HTTPS.** If TLS terminates at a reverse proxy, the app must see the true scheme from a **trusted** proxy, or the header must be safely managed at the proxy. Never trust arbitrary `Forwarded`/`X-Forwarded-*` headers sent by external clients. CSP must match real scripts, styles, CDNs, and iframes; rolling out report-only mode first to observe violations before enforcing is a reliable testing practice.

### 11.4. Sessions: Two Chains Have Different Authentication Semantics

Browser form login normally stores `SecurityContext` in `HttpSession` (Servlet) or `WebSession` (WebFlux) so users keep their session. Bearer APIs should verify credentials independently on every request according to the stated threat model.

On Servlet, `SessionCreationPolicy.STATELESS` prevents Spring Security from creating or reading `HttpSession` for `SecurityContext` under that chain's policy. On WebFlux, `NoOpServerSecurityContextRepository` neither loads nor saves context through that repository. **Neither guarantees** that other components in the app or gateway will never create a session.

Inspect cookie `Secure`, `HttpOnly`, `SameSite`, session fixation protection, logout, CSRF token lifecycle, and real post-login requests. An API route accidentally hitting the browser chain can inherit unwanted session semantics even if the controller returns JSON.

## 12. Boundaries Outside the Spring Security HTTP Chain

Spring Security helps harden the application, yet "the request passed through the chain" does not guarantee the entire system is secure:

| Boundary | Questions to ask |
|---|---|
| **Reverse proxy/load balancer** | Are scheme/host/path rewritten? Are origin and forwarded headers validated as coming from a trusted proxy? |
| **API gateway** | Does the gateway bypass OPTIONS or another prefix? Does the backend still enforce JWT/authorization? |
| **Management port/context** | Which application context/chain actually hosts Actuator and health endpoints? |
| **Servlet dispatches** | Do `REQUEST`, `ERROR`, `FORWARD`, and `ASYNC` engage the proxy; could error pages accidentally return 403? |
| **WebFlux error pipeline** | Exception handlers can craft responses differently; were headers written or was the response committed already? |
| **WebSocket/SSE** | Does the HTTP handshake traverse the chain? Do post-connect frames/messages have their own authorization policy? |
| **Background jobs/messaging** | Tasks running outside HTTP requests do not inherit a request's security context by default |
| **Method/domain authorization** | Do HTTP rules cover every service invocation path; is method security enabled and tested as required? |

For example, permitting a WebSocket HTTP handshake anonymously does not authorize individual messages. Likewise, HTTP/browser-oriented CSRF and CORS do not protect message queues or scheduled jobs.

### 12.1. Ambiguous URLs and Canonicalization Scenarios

A path with special encoded characters can be interpreted differently by a proxy, container, and matcher. If the security matcher concludes a URL belongs to `/public/**` while the router decodes it into an `/admin/**` resource, an authorization bypass risk arises.

Essential tests in a realistic deployment environment: encoded paths, trailing slashes, path parameters, delimiters, reverse proxy rewrites, canonicalized path traversal, and uncommon HTTP methods. Do not blindly allow suspicious URLs in the firewall; confirm canonical URL behavior and re-test routing after changes.

## 13. Testing "Scope" on Servlet with MockMvc

The following tests assume the Servlet configuration from section 6, with a demo controller returning:

- `GET /api/public/news` → 200.
- `GET /api/orders` → 200 when authenticated.
- `POST /profile` → 204 after updating.
- `GET /admin/reports` → 200 with role ADMIN.

Uses `spring-security-test`, Spring MVC Test, and the security-configured application context. The test goal is to **prove matcher + filter + authorization behavior**, not to verify JWT signatures.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ServletProtectionScopeTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotReadApiOrders() throws Exception {
        mvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void publicApiIsStillInSecurityChain() throws Exception {
        mvc.perform(get("/api/public/news"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void anonymousCannotReadBrowserProfile() throws Exception {
        mvc.perform(get("/profile"))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void browserPostWithoutCsrfIsRejected() throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void browserPostWithCsrfIsPassedToHandler() throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void ordinaryUserCannotEnterAdmin() throws Exception {
        mvc.perform(get("/admin/reports")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void apiPreflightUsesCorsBeforeAuthentication() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://client.example.com")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers", "authorization"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://client.example.com"));
    }
}
```

Common static imports:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

In addition, import `org.junit.jupiter.api.Test`, `org.springframework.beans.factory.annotation.Autowired`, `org.springframework.boot.test.context.SpringBootTest`, `org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc`, and `org.springframework.test.web.servlet.MockMvc`.

**Note:** real demo controllers and valid JWT decoder configuration are needed for the application context to start. `with(user(...))` mocks Spring Security authentication and does not mean the full browser session/login flow has been tested. To verify JWT signature/issuer/audience, use dedicated integration tests outside this scope.

**A useful regression test:** intentionally flip `@Order` so the fallback precedes the API chain. `anonymousCannotReadApiOrders()` will catch the regression because the request redirects to login (302) instead of returning Bearer 401. This is an effective safeguard against chain misconfiguration.

## 14. Testing WebFlux with WebTestClient

For the WebFlux application configured in section 7, `WebTestClient` binds to the application context with Spring Security Test enabled:

```java
@SpringBootTest
class ReactiveProtectionScopeTest {

    @Autowired
    ApplicationContext applicationContext;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(applicationContext)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void anonymousApiRequestReturns401() {
        client.get().uri("/api/orders")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void publicApiStillReceivesSecurityHeaders() {
        client.get().uri("/api/public/news")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }

    @Test
    void browserPostWithoutCsrfReturns403() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .post().uri("/profile")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void browserPostWithCsrfReachesHandler() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .mutateWith(csrf())
            .post().uri("/profile")
            .exchange()
            .expectStatus().isNoContent();
    }

    @Test
    void ordinaryUserCannotAccessAdmin() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .get().uri("/admin/reports")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void allowedApiPreflightPasses() {
        client.options().uri("/api/orders")
            .header("Origin", "https://client.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers", "authorization")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "Access-Control-Allow-Origin",
                "https://client.example.com");
    }
}
```

Typical imports:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.*;
```

Tests also require controllers/handlers returning the assumed status codes. To test API access with JWTs, add `client.mutateWith(mockJwt()).get().uri("/api/orders")` and assert the handler is reached. `mockJwt()` **does not verify signatures**; JWT decoder integration requires separate testing.

### 14.1. Chain Tests Should Not Assert Status Alone

Two different chains can both return 403. To confirm which chain processed the request:

1. Assert distinctive status/response headers where policies differ (e.g., CSP only on the browser chain).
2. Inspect `FilterChainProxy` or `WebFilterChainProxy` logs and the active authentication entry point.
3. Verify negative cases: anonymous browser receives a redirect when using form login; anonymous API receives 401 on a Bearer Resource Server.
4. Test invalid tokens and missing CSRF tokens **separately**.
5. Test boundary paths such as `/api2/orders`, `/api-public/orders`, trailing slashes, and gateway path rewrites.

If a test only asserts `isForbidden()`, it can pass due to CSRF rejection even if the admin rule never ran. In role-missing tests, use safe methods like GET to decouple authorization from CSRF, or supply a valid CSRF token before testing the role check.

### 14.2. Real HTTP Testing for Headers, Proxies, and Firewalls

Context-bound MockMvc/WebTestClient does not fully replace an HTTP server or browser:

- **HSTS** must be observed over TLS with the scheme accurately forwarded by the reverse proxy.
- **CSP** must be loaded in a browser while watching the console/reports for blocked scripts, styles, or iframes.
- **CORS** must be tested with browser preflights or requests sending full `Origin`, method, and headers.
- **HTTP firewall and URL encoding** must be exercised through the real proxy/container path.
- **Cookie attributes** must be checked by reading `Set-Cookie` from real login/session flows and verifying browser behavior.

HTTP-level tests alongside staging/proxy configurations catch discrepancies invisible to matcher unit tests.

## 15. Diagnosing a URL Receiving the Wrong Policy

Enable controlled logging in development environments:

```properties
# Servlet
logging.level.org.springframework.security.web.FilterChainProxy=TRACE

# WebFlux
logging.level.org.springframework.security.web.server=TRACE

# General config when needed
logging.level.org.springframework.security=DEBUG
```

Logger names and detail levels vary by version; keep scope narrow and turn off TRACE after diagnosing. Avoid logging Bearer tokens, session cookies, CSRF tokens, or sensitive data.

| Symptom | Layer to check first | Investigative action |
|---|---|---|
| `/api/orders` returns 302 to login | Chain matcher / `@Order` | Check whether fallback precedes the API chain |
| `/admin` accessible to regular user | Chain scope and authorization | Check whether `hasRole` is inside the actually selected chain |
| `POST /profile` returns 403 despite login | CSRF or authorization | Supply a valid CSRF token to isolate role errors |
| `GET /assets/app.css` lacks CSP/HSTS | Did it reach the header filter? | Check `web.ignoring`, chain matcher, HTTPS, proxy |
| `OPTIONS /api/orders` returns 401 | CORS filter / API chain | Check which chain handles preflight and whether CORS precedes auth |
| `GET /new-feature` unexpectedly public | No chain matched or overly broad fallback rule | Inventory URLs, add negative tests |
| CORS permits unknown origin | App/gateway CORS policy | Check allowlist, credentials, and multi-layer headers |
| Encoded URL routed differently than matched | Server/proxy/firewall | Compare raw vs. decoded paths and canonicalization |
| Reactive principal empty in handler | Reactor Context / publisher lifecycle | Use `ReactiveSecurityContextHolder` and keep pipeline reactive |
| JWT API emits unwanted session cookie | Wrong chain or another component creating sessions | Check repository policy, middleware, and `Set-Cookie` |
| ERROR request returns 403 | Dispatcher/error pipeline | Inspect security mapping for dispatcher types/error handler |
| Headers still present even outside Spring Security | Added by reverse proxy or web server | Do not rely on a single header alone as proof of chain selection |

### 15.1. Evidence-Based Investigation Workflow

**Step A — Reconstruct the request.** Record the method, post-rewrite URL at the backend, `Origin`, `Content-Type`, credential type, and presence of a CSRF token. Redact secrets.

**Step B — Identify which proxy saw the request.** Servlet: `DelegatingFilterProxy → FilterChainProxy`. WebFlux: `WebFilter chain → WebFilterChainProxy`. If the request stopped at a gateway, fix it at the gateway or HTTP server.

**Step C — Identify the first matching chain.** Inspect `SecurityFilterChain`/`SecurityWebFilterChain` bean order and chain-level matchers instead of inferring from nested authorization rules.

**Step D — Identify the stopping filter.** Combine filter logs with the response code: preflight/CORS, CSRF, authentication entry point, authorization denied, firewall, or handler.

**Step E — Verify both a passing and a failing case.** For instance, API with valid JWT succeeds, API without JWT returns 401, browser POST without CSRF returns 403, and browser with valid CSRF proceeds; this gives multi-dimensional proof of scope.

## 16. Practice Exercises

### Exercise 1 — Find Requests Outside Coverage

Given a configuration with only two chains:

```text
@Order(1) securityMatcher("/api/**")
@Order(2) securityMatcher("/admin/**")
```

The application exposes `GET /public/news`, `GET /admin/users`, `GET /api/orders`, and `POST /profile`.

**Task:** Identify which requests are **not** protected by the security filters of these two chains; propose a fallback to cover the remaining URLs. Answer: `GET /public/news` and `POST /profile` match neither chain if no other chain exists; a fallback with explicit access rules closes the gap. If `/public/news` should be public, use `permitAll` inside the fallback rather than bypassing the proxy entirely.

### Exercise 2 — Distinguish Two Errors Both Returning 403

A browser logged in with role USER sends `POST /admin/settings` without a CSRF token and receives 403. After adding a valid CSRF token, the request still returns 403.

**Task:** Explain both possible paths. Guidance: the first request was likely stopped by CSRF before authorization; the second passed CSRF but lacked the `ADMIN` role. To prove this, issue a read-only GET to an admin resource or a POST with a valid CSRF token, inspect logs, and test role enforcement.

### Exercise 3 — Write a Test Catching Chain Ordering Bugs

Run the suite with the API Bearer chain at `@Order(1)` and the browser fallback at `@Order(2)`. Then change the fallback to `@Order(0)`. Test `GET /api/orders` without a token: observe how it flips from API 401 to a form login redirect (when form login sets up a 302 entry point). Restore the order and keep the 401 test to guard against future regressions.

### Exercise 4 — Compare `permitAll` and `web.ignoring`

For `GET /assets/app.css`, test `permitAll()` inside the chain and `web.ignoring()` on Servlet. Compare headers generated by Spring Security and filter invocation logs. Explain why public resources still benefit from security headers and when ignoring might be justified if another layer handles protection.

### Exercise 5 — Verify CORS and CSP Behind a Gateway

Suppose a gateway rewrites `https://app.example.com/service/api/orders` to `http://backend:8080/api/orders`. Record the path received by the backend, identify which API chain matches, verify same-origin/cross-origin preflights, verify HSTS on the final HTTPS response, and inspect CSP on browser pages. Never assume gateway forwarded headers or policies automatically align with backend policies.

## 17. Self-Check Questions and Takeaways

**Question 1:** Three chains all match `GET /api/orders`. How many chains does `FilterChainProxy` or `WebFilterChainProxy` execute?  
**Answer:** Only the **first matching** chain, in configured order.

**Question 2:** Does `permitAll()` remove CSRF checks and security header writing?  
**Answer:** No. It only permits access at the authorization layer; CSRF and header filters can still apply if present in the chain.

**Question 3:** Does a `hasRole("ADMIN")` rule inside a chain with `securityMatcher("/api/**")` protect `GET /admin/users`?  
**Answer:** No; `/admin/users` never enters a chain matching only `/api/**`.

**Question 4:** Why might a Bearer-token API return a 302 redirect to form login?  
**Answer:** A common cause is the request entering the browser fallback chain due to wrong matchers or chain ordering; verify with logs and the active entry point.

**Question 5:** Why might HSTS be absent in a plain HTTP test even when configured?  
**Answer:** HSTS depends on HTTPS and scheme recognition; check TLS termination, trusted forwarded headers, and effective policy.

**Question 6:** Does WebFlux rely on ThreadLocal `SecurityContextHolder` as the default trusted identity source in reactive pipelines?  
**Answer:** No; use `ReactiveSecurityContextHolder` or a reactive principal backed by Reactor Context.

### Architectural Summary to Remember

- **`FilterChainProxy` (Servlet)** and **`WebFilterChainProxy` (WebFlux)** coordinate security chains on the two stacks.
- **Protection scope = request enters the right proxy + matcher selects the right chain + chain filters/policies apply.** Authorization rules decide only the final gate.
- **Each request executes only the first matching chain.** Place specialized chains before fallbacks, and specific rules before `anyRequest`/`anyExchange`.
- **`permitAll` is not bypassing security**; public assets should still receive appropriate HTTP protection layers.
- **CSRF, CORS, CSP, HSTS, HTTP firewall, and sessions each have distinct scopes.** Test by URL, method, credential, scheme, deployment infrastructure, and Servlet/Reactive stack.
- **Coverage cannot be inferred from a single configuration file.** Test a full path matrix including negative cases to prove new routes, alternate methods, and gateway-rewritten URLs stay inside policy.
