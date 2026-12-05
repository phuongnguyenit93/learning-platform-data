# Order of CORS, CSRF, Authentication, and Authorization Layers

> **Chapter:** Applied Security Architecture  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser defenses in Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and sessions, on both Servlet and Reactive WebFlux.  
> **Direct objective:** Explaining **which layer sees a request first, which layer can terminate a request, and why changing order causes security flaws or integration failures**. Examples use a browser model logging in with session cookies and a REST API accepting Bearer JWTs—two authentication models requiring separate risk assessments.

## 1. Learning Outcomes

Upon completing this lesson, you will be able to:

1. Describe the relative order **CORS → CSRF → authentication → authorization** in a typical HTTP security chain and explain the components that sit before or between them.
2. State accurately why **CORS preflight** is typically resolved before requiring authentication, whereas a **POST using a session cookie** still requires a CSRF token even when the user is logged in.
3. Distinguish **CORS rejection**, **CSRF 403**, **authentication 401/302 redirect**, and **authorization 403** using processing traces.
4. Read filter ordering in both Spring MVC/Servlet (`FilterChainProxy`) and WebFlux (`WebFilterChainProxy`) without applying the wrong stack's API.
5. Configure two separate security chains for Bearer APIs and browser sessions; control matchers, CORS policy, CSRF policy, and access rules.
6. Write MockMvc and WebTestClient tests for preflight, form POST, malformed tokens, anonymous access, insufficient authority, and public endpoints.
7. Recognize exceptions to the general ordering: HTTP firewall, global Servlet/WebFilters, gateways, logout, security headers, custom filters, and error response mechanisms.

## 2. "Order" Is the Order of What?

In a web application, there are **at least three distinct orders**:

| Order | Determined by | Effect |
|---|---|---|
| **Filter order outside Spring Security** | Servlet container or WebFlux `WebFilter` chain, gateway/proxy | Determines whether a request reaches the security proxy, is blocked before the proxy, or runs twice |
| **Order of security chains** | `FilterChainProxy`/`WebFilterChainProxy` with matchers and `@Order` | Selects the **first matching chain** among configured chains |
| **Order of filters within the selected chain** | Spring Security filter ordering, enabled/disabled features, and custom filters | Determines where CORS, CSRF, authentication, authorization, headers, etc. run |

Do not confuse them: `@Order(1)` on a `SecurityFilterChain` bean **does not place `CsrfFilter` ahead of `CorsFilter`**. It only prioritizes that chain when the proxy evaluates chains. Similarly, the order of `.csrf(...).cors(...).authorizeHttpRequests(...)` calls in the DSL **is not the filter execution order**; the framework arranges filters according to its internal ordering table.

A systematic view:

```mermaid
flowchart TD
    R["Request from browser / API client"] --> H["Gateway, server, filters outside Spring Security"]
    H --> P["FilterChainProxy / WebFilterChainProxy"]
    P --> F{"Firewall and request validation"}
    F -- "Rejected" --> E["Error response before chain"]
    F -- "Passed" --> M{"First matching security chain?"}
    M -- "No chain" --> U["No application security filters"]
    M -- "Chain found" --> C["CorsFilter / CorsWebFilter"]
    C --> C2{"Preflight allowed?"}
    C2 -- "Valid preflight" --> C3["CORS response; no auth required"]
    C2 -- "CORS rejected" --> C4["CORS error response"]
    C2 -- "Request continues" --> S["CsrfFilter / CsrfWebFilter"]
    S --> A["Authentication filters"]
    A --> Z["AuthorizationFilter / AuthorizationWebFilter"]
    Z --> D["DispatcherServlet / WebFlux handler"]
    U --> D
```

This diagram shows only the **main decision gates**. Security header filters, context filters, request caches, logout, session, and other filters normally sit in between; some security filters can run before CORS. If CORS is not configured inside the security chain, the request may receive CORS from another layer or receive no CORS policy at all.

### 2.1. Relative Order vs. Absolute Order

Saying "CORS runs before authentication" is a **configuration rule for handling preflight properly**. It does not assert that CORS is the very first filter for an HTTP request:

- A reverse proxy or HTTP server can reject a URL before any Spring filter.
- Servlet `DelegatingFilterProxy`, the HTTP firewall, or `HttpHeaderWriterWebFilter` may execute before the layers under discussion.
- A custom Servlet `Filter` or WebFlux `WebFilter` registered outside Spring Security can run before the security proxy.
- The CSRF filter can block a request before authentication/authorization filters are invoked.
- Logout, OAuth2 redirect, or form login filters can complete responses on their own before authorization.
- Specific configurations and filter lists vary across Spring Security versions.

This lesson therefore uses diagrams to **predict interception points** and logs/tests to **verify actual order**.

## 3. Servlet Processing Pipeline: CORS, CSRF, Authentication, Authorization

In Spring MVC running on the Servlet stack, requests pass through `DelegatingFilterProxy` and then `FilterChainProxy`. The proxy applies the HTTP firewall, selects the first matching chain, and then executes the security filters in that chain.

An illustrative chain (showing only relevant points):

```text
Servlet container / external filters
  ↓
DelegatingFilterProxy
  ↓
FilterChainProxy
  ├─ HttpFirewall inspects request
  └─ Select first matching SecurityFilterChain
      ↓
      SecurityContextHolderFilter, HeaderWriterFilter, ...
      ↓
      CorsFilter                           [CORS]
      ↓
      CsrfFilter                           [CSRF]
      ↓
      LogoutFilter / authentication filters
      (UsernamePasswordAuthenticationFilter,
       BearerTokenAuthenticationFilter,
       BasicAuthenticationFilter, ...)
                                           [AUTHENTICATION]
      ↓
      RequestCacheAwareFilter / AnonymousAuthenticationFilter / ...
      ↓
      ExceptionTranslationFilter
      ↓
      AuthorizationFilter                 [AUTHORIZATION]
      ↓
      DispatcherServlet / Controller
```

**This is not a complete dump of a chain.** Which filters are present depends on form login, HTTP Basic, OAuth2 Resource Server, logout, and the framework version. Older documentation references `SecurityContextPersistenceFilter` and `FilterSecurityInterceptor`, whereas modern Spring Security configurations typically use `SecurityContextHolderFilter` and `AuthorizationFilter`. The actual list can be inspected via debug logs and your application's security configuration.

### 3.1. Why Is CORS Placed Before Credential Gates?

Browser preflights normally send `OPTIONS` with `Origin` and `Access-Control-Request-Method`, **without sending the login cookie or Bearer token of the main request**. If authentication/authorization forces preflights to supply credentials, browsers will never be able to send the real request even for legitimate clients.

When `http.cors(...)` is properly integrated, `CorsFilter` handles preflights early: it checks origin, method, and request headers; valid preflights receive a CORS response without proceeding to authentication/authorization.

However, **not every OPTIONS request is a preflight**. A preflight is an OPTIONS request carrying the required headers such as `Origin` and `Access-Control-Request-Method`. Plain OPTIONS requests can still be subject to the application's authentication/authorization.

### 3.2. Why Is Checking CSRF Before Authentication Sensible?

For browsers using session cookies, an invalid POST does not need to incur the cost of or enter deep authentication flows before determining it lacks a CSRF token. By default, `CsrfFilter` typically requires a token for **unsafe** methods (methods other than GET, HEAD, TRACE, OPTIONS) per its matcher.

Consequence: `POST /profile` with an active login session yet **missing a CSRF token** still fails with 403. If the request has a valid token while the user is not logged in, it moves forward to encounter authentication/authorization and is typically redirected to the login page (302) in form-based web apps.

Do not confuse "authentication must run first because we need to know the user" with the default filter mechanics. CSRF protects state-changing endpoints before the controller processes the request.

### 3.3. Authentication Precedes Authorization

Authentication identifies who the client is and whether credentials are valid. For example:

- The form login filter handles `POST /login`, validates username/password per configured mechanism, and can create/save a session.
- The Bearer filter validates a JWT or opaque token; the token may succeed or be rejected immediately.
- The Basic authentication filter reads the `Authorization` header and verifies credentials.
- Anonymous authentication handles cases where no authenticated user is present.

Authorization then evaluates rules such as `authenticated()`, `hasRole("ADMIN")`, `hasAuthority("SCOPE_orders.read")`, or `permitAll()`.

**Precise statement:** If credentials are present yet **invalid**, an authentication filter can return 401 before the request reaches `permitAll()`. If no credentials are sent and the endpoint is `permitAll()`, the request can still reach the handler. Never collapse both cases into "public endpoints always return 200."

### 3.4. Where Does `ExceptionTranslationFilter` Sit?

`ExceptionTranslationFilter` normally sits ahead of `AuthorizationFilter` in the Servlet security chain invocation order, wrapping downstream filters and translating eligible `AuthenticationException`/`AccessDeniedException` instances into authentication entry point or access denied responses.

However, it **does not automatically catch errors thrown by filters ahead of it**. For example, CSRF failures can be handled directly by `CsrfFilter` via its own `AccessDeniedHandler`; authentication filters can use their own failure handlers or entry points.

Therefore, receiving HTTP 403 is insufficient to conclude `AuthorizationFilter` ran.

## 4. WebFlux Processing Pipeline: Same Goals, Different Reactive Filters

WebFlux uses `SecurityWebFilterChain` built by `ServerHttpSecurity`, and `WebFilterChainProxy` instead of Servlet components. Filters are `WebFilter` implementations accepting `ServerWebExchange` and returning `Mono<Void>`.

From a policy-ordering perspective, the corresponding stages are:

```text
HTTP server / WebFlux WebFilters
  ↓
WebFilterChainProxy
  ├─ Exchange firewall / URL validation (if applicable)
  └─ Select first matching SecurityWebFilterChain
      ↓
      HttpHeaderWriterWebFilter / ...
      ↓
      CorsWebFilter                        [CORS]
      ↓
      CsrfWebFilter                        [CSRF]
      ↓
      ReactorContextWebFilter / ...
      ↓
      AuthenticationWebFilter
      (Form, Basic, Bearer as configured)  [AUTHENTICATION]
      ↓
      AnonymousAuthenticationWebFilter / ...
      ↓
      ExceptionTranslationWebFilter
      ↓
      AuthorizationWebFilter              [AUTHORIZATION]
      ↓
      DispatcherHandler / functional handler
```

WebFlux internal filter ordering is defined by the framework via `SecurityWebFiltersOrder` positions such as `CORS`, `CSRF`, `AUTHENTICATION`, and `AUTHORIZATION`. The exact list and filters mapped to each slot depend on configuration/version. Do not copy the Servlet filter list verbatim onto WebFlux.

### 4.1. Reactive Context Is Not Pinned to a Thread

WebFlux authentication propagates through Reactor Context. When handlers/services need the current user, use `ReactiveSecurityContextHolder` or WebFlux's principal resolution:

```java
@GetMapping("/whoami")
Mono<String> whoami() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName)
        .defaultIfEmpty("anonymous");
}
```

Main imports are `reactor.core.publisher.Mono`, `org.springframework.security.core.Authentication`, `org.springframework.security.core.context.SecurityContext`, and `ReactiveSecurityContextHolder`.

If you read from Servlet ThreadLocal `SecurityContextHolder.getContext()`, or manually `.subscribe()` to a pipeline detached from the request, the user may be lost or wrong. The authentication → authorization order in WebFlux is only meaningful when context flows cleanly downstream.

### 4.2. A WebFilter Can Stop the Asynchronous Flow

A WebFlux filter returns `chain.filter(exchange)` to forward processing; if it omits calling the chain and completes the response, downstream handlers do not run. The `Mono` describes work that executes upon subscription. Consequently, logs recorded during publisher assembly can differ from logs when the publisher actually executes.

For a valid preflight, `CorsWebFilter` can complete the response early. For an invalid CSRF token, `CsrfWebFilter` can complete a Forbidden response. For missing authority, `AuthorizationWebFilter` emits an authorization error for the security chain's exception handler to process per configuration.

## 5. Five Typical HTTP Journeys

To read ordering accurately, analyze requests by **method, Origin, credential, CSRF token, and authority**—never by URL alone.

### 5.1. Journey A: CORS Preflight for an API

A browser wants to call `POST /api/orders` with `Authorization: Bearer ...` from `https://client.example.com`. Before the actual request, the browser may send:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

With an API chain and CORS policy permitting the corresponding origin/method/headers:

```mermaid
sequenceDiagram
    actor Browser
    participant Proxy as Security chain proxy
    participant CORS as CorsFilter / CorsWebFilter
    participant CSRF as CsrfFilter / CsrfWebFilter
    participant Auth as Authentication
    participant ACL as Authorization
    Browser->>Proxy: OPTIONS + Origin + preflight headers
    Proxy->>CORS: API chain matched
    CORS-->>Browser: 200 and Access-Control-Allow-*
    Note over CSRF,ACL: Downstream steps do not need to run for valid preflight
```

Returned headers may include `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, and `Access-Control-Max-Age`. A 200 outcome only means **permitted by CORS**; it does not authenticate the user or grant business permissions.

If a global filter or gateway demands authentication before CORS, the request may return 401 while the browser displays a "CORS error." Inspect which layer actually produced the error.

### 5.2. Journey B: Actual API Request with Bearer JWT

After preflight, the browser sends:

```http
POST /api/orders HTTP/1.1
Origin: https://client.example.com
Content-Type: application/json
Authorization: Bearer eyJ...

{"productId":42,"quantity":1}
```

Assuming the API chain relies **exclusively** on the header Bearer token with no cookies/sessions or auto-attached credentials:

1. CORS verifies `Origin` on the actual request and adds CORS headers per policy.
2. CSRF on the **API chain** can be disabled once that threat model is verified; if not disabled, POST generally requires a CSRF token.
3. Bearer authentication validates the token; missing/invalid tokens return 401 when the API requires auth.
4. Authorization checks user/scope/authority; a valid token lacking permission usually returns 403.
5. Only requests passing all steps reach the order creation handler.

**Do not conclude "JSON POST needs no CSRF."** If the API accepts session cookies, browser-cached Basic auth, or similar auto-sent credentials, it can still be vulnerable to CSRF.

### 5.3. Journey C: Browser POST Missing CSRF Despite Login

```http
POST /profile HTTP/1.1
Cookie: JSESSIONID=...
Content-Type: application/x-www-form-urlencoded

displayName=Lan
```

In a browser chain with default CSRF enabled:

```mermaid
sequenceDiagram
    actor Browser
    participant CORS as CORS / origin policy (if any)
    participant CSRF as CsrfFilter / CsrfWebFilter
    participant Auth as Authentication filters
    participant ACL as Authorization filter
    participant Handler as POST /profile
    Browser->>CORS: POST /profile + session cookie
    CORS->>CSRF: Request continues
    alt Missing/invalid CSRF token
        CSRF-->>Browser: 403
        Note over Auth,Handler: Authentication and handler do not process this request
    else Valid CSRF
        CSRF->>Auth: Forward
        Auth->>ACL: Valid context/principal
        ACL->>Handler: If authorized
        Handler-->>Browser: Business response
    end
```

A valid session cookie **never replaces a CSRF token**. If CSRF is valid but the session has expired, the request normally hits the entry point and redirects to login in a form-based app.

### 5.4. Journey D: Anonymous Call to an Auth-Protected URL

```http
GET /api/orders HTTP/1.1
Host: api.example.com
```

GET generally does not require CSRF under default policies. CORS takes no special action without `Origin`. Authentication filters find no credentials, and `authenticated()` rejects the request; the Bearer API entry point usually returns **401**.

If a similar request is `GET /profile` on a browser form-login chain, the entry point typically returns a **302** redirect to the login page. Both are "unauthenticated," yet the response differs because each chain selects a different entry point.

### 5.5. Journey E: Authenticated but Lacking Authority

A valid JWT containing `SCOPE_orders.read` calls:

```http
DELETE /api/orders/42 HTTP/1.1
Authorization: Bearer <valid-jwt>
```

If the rule requires `SCOPE_orders.delete`, authentication succeeds while authorization denies the request, typically returning **403**. For browsers, a USER role calling `GET /admin/reports` requiring ADMIN also typically returns 403.

However, if DELETE sits on a CSRF-enabled chain without a token, the request can be stopped by CSRF **before** authorization checks scopes. To test missing authority cleanly, satisfy or isolate CSRF according to the chain's threat model.

## 6. Quick Comparison Table of Decision Layers

| Layer | Question answered | Primary inputs | Possible outcomes |
|---|---|---|---|
| HTTP firewall/server | Is the URL/method shape minimally valid and safe? | Encoded URL, path characters, method | 400 or rejected response per handler |
| CORS | May another origin send/read the request per browser policy? | `Origin`, preflight method/headers, allowlist | Preflight response, CORS rejection (typically 403) |
| CSRF | Does a state-changing request carry a valid anti-forgery token? | HTTP method, request matcher, CSRF token/repository | 403 if missing/invalid per policy |
| Authentication | Who is calling; are credentials valid? | Session, form, Basic, Bearer JWT... | 401, 302, login response, authentication |
| Authorization | Is the current identity permitted for this request? | Authentication, scopes/roles, path/method | Proceed or 403; anonymous may trigger entry point |
| Handler | Is the business operation valid? | Input and business rules | 2xx, 4xx, 5xx per application logic |

**A single status code does not uniquely identify the layer that produced the response.** For example, 403 can come from CSRF or authorization; 401 can come from a malformed token in authentication or anonymous access to a protected resource; 400 can come from the container, firewall, or validation.

## 7. Servlet Configuration: Two Chains Make Order Meaningful

Illustrative Spring MVC application:

- **API:** `/api/**` requires Bearer JWT on private routes; `GET /api/public/**` is public; CORS permits only trusted origins; does not rely on session cookies.
- **Browser:** remaining URLs use form login and sessions; CSRF enabled; `/login` and `/assets/**` public; `/admin/**` requires role ADMIN.
- **Both:** let the framework order filters properly; verify headers and proxy/TLS upon deployment.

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
public class ServletHttpProtectionConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(
            HttpSecurity http,
            CorsConfigurationSource apiCors) throws Exception {
        return http
            .securityMatcher("/api/**")
            .cors(cors -> cors.configurationSource(apiCors))
            // Disable only when the API genuinely does not use credentials
            // automatically sent by the browser.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .requestMatchers(HttpMethod.DELETE, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.delete")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browserChain(HttpSecurity http)
            throws Exception {
        return http
            // No securityMatcher: fallback for remaining URLs.
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; " +
                        "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }

    @Bean
    CorsConfigurationSource apiCors() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://client.example.com"));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type"));
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

### 7.1. Explaining What Affects Ordering

**Chain ordering:** `@Order(1)` selects the API chain for `/api/**` before the browser fallback. If the fallback came first, preflights and private API calls could hit form login or mismatched CSRF policies, causing unexpected 302/403 responses.

**Filter ordering:** Regardless of the order you call `.cors()`, `.csrf()`, and `.authorizeHttpRequests()` in the DSL, the framework places security filters according to its internal ordering. Use extension points like `addFilterBefore`/`addFilterAfter` with clear justification when adding custom filters; do not rearrange built-in defense filters without understanding the consequences.

**API CSRF:** Disable only after verifying the API does not trust browser-attached credentials. The browser chain keeps default CSRF active so login/profile POSTs require tokens. If building a session-cookie-authenticated SPA, design CORS and CSRF for SPA requests rather than copying the stateless API example.

**Headers:** Spring Security includes version-dependent default security headers; CSP here is explicitly configured for browsers. When TLS terminates at a proxy, HSTS must reflect real HTTPS and trusted forwarded headers.

**Example prerequisites:** Requires Spring Security, OAuth2 Resource Server/JWT dependencies, `JwtDecoder` configuration (e.g., `issuer-uri`), plus user stores and business handlers. The example does not auto-provision those beans and does not by itself prove production safety.

### 7.2. Public Endpoints Still Pass Through Authentication Filters

When `GET /api/public/news` carries no token: `permitAll` permits it unless another filter blocks it.

When the same URL carries `Authorization: Bearer not-a-token`: the Bearer authentication filter can reject the request immediately with 401. Public is an **authorization** property; it does not instruct authentication filters to ignore malformed credentials.

### 7.3. Why Not Use `web.ignoring` Instead of `permitAll`?

If Servlet `web.ignoring().requestMatchers("/assets/**")` is used, assets bypass the security filter chain, losing header writers and HTTP protection measures inside the chain.

For public assets, `permitAll` inside the browser chain is usually preferable: anonymous access is allowed while remaining defensive filters still execute.

## 8. Equivalent WebFlux Configuration with `ServerHttpSecurity`

WebFlux does not use `HttpSecurity`, Servlet `SecurityFilterChain`, or Servlet `CorsConfigurationSource`. Its reactive counterpart:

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
public class ReactiveHttpProtectionConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain apiChain(
            ServerHttpSecurity http,
            CorsConfigurationSource apiCors) {
        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .cors(cors -> cors.configurationSource(apiCors))
            // API scope uses Bearer only, no browser cookies.
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .pathMatchers(HttpMethod.DELETE, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.delete")
                .anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browserChain(ServerHttpSecurity http) {
        return http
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
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type"));
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

Key checks:

- `CorsConfigurationSource`/`UrlBasedCorsConfigurationSource` in the WebFlux example belong to **`org.springframework.web.cors.reactive`**, distinct from the Servlet package.
- `@Order` prioritizes **`SecurityWebFilterChain`** beans; `SecurityWebFiltersOrder` governs **`WebFilter` order inside a chain**.
- `NoOpServerSecurityContextRepository` avoids reading/saving authentication via the API's session repository; it does not prevent non-security components from creating a `WebSession`.
- For browser form login, context can be saved/restored via `WebSessionServerSecurityContextRepository` and accessed through Reactor Context. Never rely on ThreadLocal `SecurityContextHolder` as the primary identity source in reactive code.
- Requires OAuth2 Resource Server dependencies and appropriate `ReactiveJwtDecoder` configuration. `mockJwt()` tests verify authorization, **not token signatures**.

### 8.1. Different Filter Names, Same Goals

| Responsibility | Servlet | WebFlux |
|---|---|---|
| Chain selection | `FilterChainProxy` + `RequestMatcher` | `WebFilterChainProxy` + `ServerWebExchangeMatcher` |
| CORS | `CorsFilter` | `CorsWebFilter` |
| CSRF | `CsrfFilter` | `CsrfWebFilter` |
| Authentication | `UsernamePasswordAuthenticationFilter`, `BearerTokenAuthenticationFilter`... | `AuthenticationWebFilter` per enabled mechanism |
| Context | `SecurityContextHolder` / `SecurityContextRepository` | `ReactiveSecurityContextHolder` / `ServerSecurityContextRepository` |
| Exception translation | `ExceptionTranslationFilter` | `ExceptionTranslationWebFilter` |
| Authorization | `AuthorizationFilter` | `AuthorizationWebFilter` |
| Security headers | `HeaderWriterFilter` | `HttpHeaderWriterWebFilter` |
| HTTP handler | `DispatcherServlet` | `DispatcherHandler` / functional handler |

Do not construct filter lists manually from table rows. Exact ordering is governed by Spring Security and application configuration; use the table to identify the **right role** when reading logs.

## 9. CORS Does Not Replace CSRF: Threat Model Analysis

A common misconception: "Because CORS is enabled, attackers from other origins cannot perform CSRF." That conclusion is false.

**CORS** primarily controls whether JavaScript on one origin can execute/read cross-origin requests under browser policy. **CSRF** prevents another origin from tricking a browser into performing state-changing actions using automatically attached credentials. Certain cross-site requests such as simple form submissions can be sent **without a preflight**; the browser may prevent scripts from reading the response, yet the server-side mutation can still occur if CSRF protection is missing.

Example:

1. A user logs into `https://bank.example` and retains a session cookie.
2. Another site submits a form POST to `https://bank.example/transfer`.
3. If the browser attaches the cookie under current policy and the server checks only "is logged in," the action can execute even though the attacker's page cannot read the response.
4. Only a valid CSRF token or properly designed equivalent allows the server to distinguish requests initiated by its trusted UI.

Cookie attributes like `SameSite`, `Secure`, and `HttpOnly` help mitigate certain vectors but do not automatically replace CSRF tokens in every scenario.

### 9.1. Consequences of Credentialed CORS Configurations

For cross-origin browser requests using session cookies:

- Specify explicit trusted origins in the allowlist.
- If browsers send credentials, return matching credentialed CORS headers—never wildcard `Access-Control-Allow-Origin: *` on credentialed requests.
- CSRF tokens remain required for unsafe methods per policy; clients need a secure way to obtain and submit tokens.
- `SameSite=None` cookies normally require `Secure` in modern browsers; relaxing `SameSite` for cross-site flows makes CSRF enforcement even more critical.
- CORS preflights normally carry no credentials and must be handled before authentication.

Accordingly, design security chains based on **credential type**, not labels like "REST," "SPA," "JSON," or "microservice."

## 10. How Spring Security Delivers CSRF Tokens to Forms and SPAs

### 10.1. Server-Rendered Forms

Browser form POSTs must include the server-issued token:

```html
<form action="/profile" method="post">
  <input name="displayName" value="Lan">
  <input type="hidden" name="_csrf" value="TOKEN_FROM_SERVER">
  <button type="submit">Save</button>
</form>
```

This shows only the structure—**never hard-code tokens**. Field/header names and token sources must match the configured `CsrfTokenRepository` or `ServerCsrfTokenRepository`. View templates must render the live token bound to the request/exchange.

In WebFlux, the token is typically exposed as a reactive publisher and may be lazily loaded/generated (deferred). If the view/handler does not subscribe to or render the token properly, subsequent POST requests can fail with 403 even when logged in.

### 10.2. SPAs Using Headers

An SPA can retrieve the token from an appropriate endpoint/cookie and send:

```http
POST /profile HTTP/1.1
Content-Type: application/json
X-CSRF-TOKEN: <issued-token>

{"displayName":"Lan"}
```

If an API allows cross-origin requests carrying a custom CSRF header, preflights may include `Access-Control-Request-Headers: x-csrf-token,content-type`. CORS must permit that header, while the CSRF filter still **validates the token value** on the actual request.

Common bug: the CORS allowlist permits only `Authorization` and `Content-Type`, yet the SPA sends `X-CSRF-TOKEN`. The browser blocks the preflight, so the CSRF filter **never even gets a chance** to inspect the token. Distinguish "header disallowed by CORS" from "invalid CSRF token."

When storing a CSRF token in a cookie for an SPA, account for cookie scope, XSS, `SameSite`, `HttpOnly`, deferred tokens, BREACH protection, and token refresh on login/logout per your Spring Security version.

## 11. Chain Selection Also Determines Effective CORS/CSRF Order

Suppose two chains exist:

```text
@Order(1)  API:      securityMatcher("/api/**")
@Order(2)  Browser:  fallback
```

`OPTIONS /api/orders` enters the API chain and is handled early by CORS. If order is inverted so the fallback comes first:

```text
@Order(0)  Browser:  fallback
@Order(1)  API:      securityMatcher("/api/**")
```

The API chain becomes shadowed, and preflight requests may hit browser policy instead of API CORS. Browser POSTs or API calls may also hit mismatched CSRF assumptions.

Failure modes:

| Misconfiguration | Symptom | Cause |
|---|---|---|
| Fallback chain ahead of API | API returns 302 to login | Browser chain selected ahead of Bearer API |
| API chain matches only POST, omitting OPTIONS | Preflight returns 401/302/403 | OPTIONS does not match API chain and falls into another chain |
| CORS configured only on browser chain | API preflight fails | CORS filter/source absent from the selected API chain |
| Disabling CSRF app-wide to fix API | Browser POST without token succeeds | Session-cookie defense disabled outside intended scope |
| `anyRequest().permitAll()` placed too early | Private routes exposed publicly | Broad rule shadows specific rules in the same chain |
| Public URL placed in `web.ignoring` | Response lacks Spring Security headers | Request bypasses the entire security chain for that URL |

The remedy is to **control both orders**: (1) select the right chain, and (2) let filters inside the right chain execute in their framework-designed slots.

## 12. Custom Filters: Where to Insert Without Breaking Order

Spring Security allows inserting custom filters, though filter ordering should not be treated as a cure-all.

### 12.1. Servlet Custom Filter

Example timing filter placed before authorization:

```java
http.addFilterBefore(
    new RequestAuditFilter(),
    AuthorizationFilter.class);
```

This observability filter **sees only requests that reach the position just before authorization**. Requests stopped earlier by `CorsFilter` or `CsrfFilter` never reach this audit filter. To observe every request including preflight, place timing logic in an appropriate Servlet filter before the Spring Security proxy or at the gateway layer, while managing registration order.

Never build a "custom CSRF filter" after authorization and assume the request is protected up front: handlers or earlier filters may already have acted unexpectedly.

### 12.2. WebFlux Custom Filter

`ServerHttpSecurity.addFilterAt(...)` inserts a `WebFilter` at a slot defined by `SecurityWebFiltersOrder`:

```java
http.addFilterAt(
    new RequestAuditWebFilter(),
    SecurityWebFiltersOrder.AUTHORIZATION);
```

This snippet illustrates the API only, assuming you implemented `RequestAuditWebFilter`; it does not replace default authorization. The `AUTHORIZATION` slot can fit certain observability hooks, yet it misses requests blocked by CSRF/CORS. Define your observability scope before picking an order.

If a `WebFilter` is both a global Spring bean and added to a security chain, it can execute twice. Servlet custom filters face the same issue when auto-registered by the container and added to `HttpSecurity`. Fix registration scope rather than adding brittle deduplication flags.

## 13. Testing Servlet with MockMvc

Test examples for the configuration in section 7. Assume the app defines handlers:

- `GET /api/public/news` returns 200.
- `GET /api/orders` returns 200 when permitted.
- `POST /profile` returns 204 for valid input.
- `GET /admin/reports` returns 200 when user has role ADMIN.

You can define a demo controller in a test app to satisfy these expectations; the tests below illustrate the security paths.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ServletOrderProtectionTest {

    @Autowired
    MockMvc mvc;

    @Test
    void preflightMustPassCorsWithoutBearer() throws Exception {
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
    void browserPostWithoutCsrfMustFailBeforeController()
            throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void browserPostWithCsrfCanReachController()
            throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void anonymousApiRequestGetsBearer401() throws Exception {
        mvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void insufficientRoleGets403AfterAuthentication()
            throws Exception {
        mvc.perform(get("/admin/reports")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void publicApiStillGetsSecurityHeaders() throws Exception {
        mvc.perform(get("/api/public/news"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }
}
```

Common imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

Prerequisites: `spring-security-test`, MVC Test, valid Resource Server/JWT decoder configuration, and demo endpoints. `with(user(...))` populates a test user in `SecurityContext` and does not exercise password checks or session fixation. To test real JWTs, add integration tests with a decoder/signature verification.

### 13.1. Testing CORS and CSRF Separately

Preflight tests should cover both **allowed** and **rejected** cases:

```java
@Test
void untrustedPreflightMustBeRejected() throws Exception {
    mvc.perform(options("/api/orders")
            .header("Origin", "https://attacker.example")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers", "authorization"))
        .andExpect(status().isForbidden());
}
```

With the sample CORS configuration, Spring's CORS filter usually returns 403 for disallowed preflights; other frameworks or custom handlers may yield a different status. What is mandatory is that **no header allowing the untrusted origin is returned**.

For CSRF, tests must target a browser endpoint on a CSRF-enabled chain. Testing `POST /api/orders` without CSRF proves nothing about CSRF if the API chain intentionally disabled CSRF per its threat model.

### 13.2. Testing a Bearer Token Lacking Authority

With `spring-security-test`, you can mock JWT authentication to isolate authorization rules:

```java
@Test
void deleteRequiresDeleteScope() throws Exception {
    mvc.perform(delete("/api/orders/42")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isForbidden());
}
```

Also import `org.springframework.security.core.authority.SimpleGrantedAuthority`. The `DELETE /api/orders/**` rule requires `SCOPE_orders.delete`. This test mocks the JWT and **does not validate signature/issuer/audience**. A separate test using a real decoder is needed to verify invalid tokens fail at authentication.

## 14. Testing WebFlux with WebTestClient

WebFlux tests use `WebTestClient` and `SecurityMockServerConfigurers.springSecurity()`. The examples assume the same endpoint contract as section 13.

```java
@SpringBootTest
class ReactiveOrderProtectionTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void init() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void preflightIsHandledBeforeAuthentication() {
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
    void browserPostWithoutCsrfIsForbidden() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .post().uri("/profile")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void browserPostWithCsrfCanComplete() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .mutateWith(csrf())
            .post().uri("/profile")
            .exchange()
            .expectStatus().isNoContent();
    }

    @Test
    void apiWithoutBearerReturns401() {
        client.get().uri("/api/orders")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void apiWithMockJwtCanReachHandler() {
        client.mutateWith(mockJwt())
            .get().uri("/api/orders")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void browserUserCannotReadAdminWithoutRole() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .get().uri("/admin/reports")
            .exchange()
            .expectStatus().isForbidden();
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

Requires demo handlers, WebFlux Test, `spring-security-test`, and a matching JWT decoder bean so the context boots. `mockJwt()` tests authorization inside the security chain, not token signatures.

### 14.1. Testing a Missing Role Without Tripping Over CSRF

Test missing-role enforcement using GET or an unsafe request **carrying a valid CSRF token**; otherwise 403 may stem from CSRF before reaching authorization. For `DELETE /api/orders/**` in a CSRF-disabled API chain, test scopes with `mockJwt()` supplying authorities lacking `SCOPE_orders.delete`.

### 14.2. Browser and Proxy Testing

Context-bound MockMvc/WebTestClient does not completely replace real browsers or servers:

- **CORS:** run cross-origin requests from a browser and inspect the Network tab for both preflights and simple form POSTs.
- **HSTS:** browsers honor `Strict-Transport-Security` only over valid HTTPS; reverse proxy/TLS schemes change behavior.
- **CSP:** inspect the browser console and policy reports to spot blocked scripts, styles, or iframes.
- **HTTP firewall:** test requests encoded differently across gateways and containers.
- **Cookies/sessions:** inspect `Set-Cookie`, `SameSite`, `Secure`, and real logout flows.

If the browser reports a "CORS error" while backend logs show `CsrfFilter` returned 403, inspect both CORS response headers and the CSRF token; browser error text alone is not definitive proof of which layer failed.

## 15. Symptom and Diagnostic Matrix

| Symptom | Where to check first | Evidence to gather |
|---|---|---|
| OPTIONS preflight returns 401 | Does CORS run before authentication? | API matcher, CORS source, global filters, and gateway |
| OPTIONS preflight returns 302 | Caught by browser fallback chain? | `@Order` and `securityMatcher` |
| OPTIONS preflight returns 403 | CORS origin/method/header rejected? | CORS allowlist and response; distinguish 403 from other layers |
| Browser POST returns 403 despite valid login | Is CSRF token/repository right? | Was token sent? Did CSRF filter block before authorization? |
| Browser POST with valid CSRF still returns 403 | Authorization or handler? | Principal/roles and evaluated rules |
| API returns 401 despite `permitAll` route | Client sent invalid Bearer token | Authentication failure logs |
| API valid Bearer yet 403 | Missing authority/scope | Claims → authorities mapping and method/path rules |
| Private browser GET returns 302 | Anonymous prompted to log in | Form login entry point |
| Static asset lacks CSP/HSTS | Excluded from security chain? | `web.ignoring`, headers, HTTPS/proxy |
| API unexpectedly demands CSRF | Request hit browser chain or API kept CSRF on | Selected chain and config |
| Custom filter executes twice | Registered in multiple scopes | Servlet `Filter` bean + `addFilterBefore` or global `WebFilter` + `addFilterAt` |
| Duplicate/conflicting CORS headers | Gateway, MVC/WebFlux, and Spring Security all configured | Final response and origin matching at each layer |
| Unusual URL returns 400 before controller | Firewall/server/proxy | Rejection logs, raw path, canonicalization |
| HSTS missing when TLS is at proxy | Backend perceives request as HTTP | Trusted forwarded headers and TLS termination |
| Reactive user is null in handler | Reactor Context lost or read from ThreadLocal | `ReactiveSecurityContextHolder` inside the same pipeline |

### 15.1. How to Enable Scoped Logging

In development environments:

```properties
# Servlet
logging.level.org.springframework.security.web.FilterChainProxy=TRACE

# WebFlux
logging.level.org.springframework.security.web.server=TRACE

# Enable broadly only when needed
logging.level.org.springframework.security=DEBUG
```

Exact logger names depend on version and filters; logs reveal invoked filters and whether requests are secured. Never leave TRACE enabled long-term in production or log credentials/tokens/cookies. Attach a request ID to correlate HTTP gateway, server, and security logs.

### 15.2. Five-Question Investigation Routine

1. **What is the actual request?** Method, post-rewrite URL reaching the backend, Origin/preflight headers, cookies, Authorization, CSRF token (redact secrets).
2. **Which chain did the request enter?** Read chain-level matchers and `@Order`, not just authorization rules.
3. **Which layer could stop the request first?** Proxy/firewall → CORS → CSRF → authentication → authorization is the main spine; other filters may sit in between.
4. **Where was the response generated?** CORS rejection, CSRF access denied, authentication entry point, authorization denied, gateway, or controller.
5. **Which test reproduces and which isolates the cause?** E.g., credential-free preflight, browser POST with/without CSRF, API token missing/invalid/valid, user missing role.

A single `expectStatus().isForbidden()` test does not prove authorization works: CSRF may have blocked it earlier. Design **layer-isolated** tests.

## 16. Security Headers, CSP, HSTS, and Firewall in the Ordering Picture

These four layers are part of the module, though they should not be forced mechanically into a rigid "four-step" diagram.

**Security headers:** Servlet `HeaderWriterFilter` and WebFlux `HttpHeaderWriterWebFilter` write `X-Content-Type-Options`, cache-control, frame protection, HSTS, and other policies per configuration. They have dedicated slots, often ahead of many authentication/authorization filters so even error responses receive appropriate headers. Proxies may still add or alter headers downstream.

**CSP:** `Content-Security-Policy` is a browser-enforced policy header; Spring Security **does not auto-generate a complete CSP for every application**. Tailor policies to real assets and test with report-only before enforcing.

**HSTS:** `Strict-Transport-Security` instructs browsers to use HTTPS on subsequent requests, taking effect only when received over valid HTTPS. If a backend behind a reverse proxy receives plain HTTP without trusted HTTPS scheme awareness, the header may not appear as expected.

**HTTP firewall:** Servlet `StrictHttpFirewall` and corresponding reactive/server/proxy checks inspect path/method/encoding before routing to handlers. The HTTP firewall can reject requests **before CORS**, making the statement "CORS is always first" false. Never relax URL parsing just to dodge 400s; confirm consistent canonicalization across proxy, matchers, and routers.

**Sessions:** Browser form login uses `HttpSession` on Servlet or `WebSession` on WebFlux; stateless Bearer APIs should not rely on cookie authentication. Security context storage, logout, session fixation, and CSRF token lifecycles affect subsequent requests without altering the rule that preflight must be handled before authentication.

## 17. Self-Practice Exercises and Guided Solutions

### Exercise A — Identify the First Intercepting Layer

Using the configuration in section 7, predict order and outcomes:

| Request | Likely first intercepting/passing layer | Guidance |
|---|---|---|
| `OPTIONS /api/orders` preflight from allowed origin | CORS | Returns preflight response without requiring JWT |
| `OPTIONS /api/orders` preflight from unknown origin | CORS | Rejected per allowlist |
| `POST /profile` with session but missing CSRF | CSRF | 403 before handler |
| `POST /profile` valid CSRF but anonymous | Authentication/authorization entry point | Typically redirects to form login |
| `GET /api/orders` without Bearer | Authorization/entry point | Typically 401 |
| `GET /api/public/news` with malformed Bearer token | Authentication filter | May return 401 before `permitAll` |
| `DELETE /api/orders/42` valid Bearer lacking scope | Authorization | Typically 403 |
| `GET /admin/reports` user lacking ADMIN | Authorization | Typically 403 |
| URL with dangerous encoded characters | Server/proxy/firewall | May be rejected before CORS |

### Exercise B — Pinpoint Errors Behind HTTP Statuses

You see the browser report a CORS error when calling `POST /profile` with a cookie. Test these independent hypotheses:

1. Preflight was rejected by CORS because `X-CSRF-TOKEN` is missing from the allowlist.
2. Preflight succeeded, yet the real request lacked a CSRF token and got 403.
3. The cookie was withheld by `SameSite`/credential mode, causing a redirect to login.
4. A gateway returned a response without `Access-Control-Allow-Origin` even though the backend configured it.

**Task:** Record preflight and actual request as two separate entries in the Network tab, comparing statuses, response headers, credentials present, and security logs. Never fix it by disabling CSRF globally or enabling wildcard origins.

### Exercise C — Flip Chain Ordering

Change the browser fallback to `@Order(0)`. Predict two requests:

- `OPTIONS /api/orders` preflight.
- `GET /api/orders` without a token.

Run tests and explain why the API chain was not selected. Restore API chain priority and keep regression tests for preflight and API 401.

### Exercise D — Verify CSRF Independently of Authorization

Write two tests for `POST /admin/settings` as a USER role user:

- Missing CSRF token → likely 403 at CSRF.
- Valid CSRF token → likely 403 at authorization due to missing ADMIN.

Use logs/filter observations to distinguish them. Then test an ADMIN user with a valid CSRF token and confirm the request reaches the handler. Never claim a role rule is tested simply because the first case returned 403.

### Exercise E — Compare Servlet and WebFlux

Map `CorsFilter ↔ CorsWebFilter`, `CsrfFilter ↔ CsrfWebFilter`, and `AuthorizationFilter ↔ AuthorizationWebFilter`. Port a browser form POST scenario to WebFlux and verify token loading through a reactive repository and Reactor Context. Explain why Servlet's `SecurityContextHolder` is not a safe default way to read authentication in reactive code.

## 18. Key Principles to Remember

- **There are three levels of ordering:** filters outside the security proxy, security chain selection order, and filter order **inside a chain**. `@Order` on a chain does not alter `SecurityWebFiltersOrder` or Servlet filter order.
- **CORS must handle preflight before authentication**; a valid preflight does not prove the user is authorized for the resource.
- **CSRF protects state-changing browser requests even when the user is logged in.** CORS does not replace CSRF; `permitAll` does not bypass CSRF either.
- **Authentication verifies identity; authorization decides access.** Missing credentials on a protected API typically return 401; browser form login may redirect 302; authenticated users lacking authority typically receive 403.
- **Select the right security chain before reasoning about filter order.** An API chain with Bearer/CORS/stateless and a browser chain with form login/session/CSRF serve different threat models.
- **Security headers, CSP, HSTS, sessions, and the HTTP firewall have distinct positions and scopes**; do not infer outcomes from a simplified four-step diagram.
- **Correct ordering must be proven through layer-isolated tests**, especially preflight, missing/valid CSRF, missing/invalid/valid JWT, insufficient roles, reverse proxies, and real HTTPS.
