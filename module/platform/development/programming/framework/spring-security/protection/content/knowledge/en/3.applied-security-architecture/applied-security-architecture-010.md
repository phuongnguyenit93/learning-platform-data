# Handling Rejections at the Firewall, CSRF, and Authorization Layers

> **Chapter:** Applied Security Architecture  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defenses in Spring Security from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and sessions. This lesson covers both Servlet/Spring MVC and Reactive WebFlux, combining web attack testing with deployment security-conflict diagnostics.  
> **Core problem:** A request receives `400`, `401`, `403`, or `302`. How do you know whether it was rejected by the **HTTP firewall**, **CSRF**, **authentication**, **authorization**, **CORS**, a **gateway**, or a **handler**? And why can fixing the wrong layer—such as disabling CSRF to work around a matcher bug—leave the application unprotected?

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Describe rejection points along the HTTP path: **server/proxy/firewall → chain selection → CORS → CSRF → authentication → authorization → controller**, recognizing security filters and error handlers in between.
2. Distinguish `RequestRejectedException` from the Servlet firewall, `InvalidCsrfTokenException`/`MissingCsrfTokenException` from CSRF, and `AccessDeniedException`/authentication exceptions from their respective layers.
3. Explain why **a 403 status has multiple possible causes**, and why anonymous users usually see 401/302 while authenticated users lacking permissions usually see 403.
4. Understand the roles of `RequestRejectedHandler`, `AccessDeniedHandler`, `AuthenticationEntryPoint`, and `ExceptionTranslationFilter` on Servlet; identify their WebFlux counterparts without applying Servlet APIs by mistake.
5. Write configurations supporting Bearer JWT APIs and browser sessions/form login, with properly scoped CSRF, security headers, and CORS preflight.
6. Use MockMvc/WebTestClient to craft requests with **one isolated failure cause** rather than generic 403 assertions.
7. Account for HTTP firewall, URL encoding, gateway rewrites, dispatchers, sessions, CSP/HSTS, and committed responses when handling errors.
8. Design an evidence-based diagnostic workflow, safe logging, and regression tests for HTTP protection failures.

## 2. Distinguish "Request Rejected" from "User Lacks Permission"

From the client's view, all of these requests "failed," yet they belong to different categories:

| Scenario | Layer that may end the request | Primary reason |
|---|---|---|
| Path contains characters/encodings rejected by HTTP firewall | Server/proxy/HTTP firewall | Request syntax or canonicalization deemed unsafe |
| `OPTIONS` preflight from disallowed origin | CORS filter | Fails Origin/method/headers policy |
| `POST /profile` has session cookie but no CSRF token | CSRF filter | No proof the state-changing request came from a trusted UI |
| `GET /api/orders` without Bearer token | Authorization/entry point for anonymous | Missing required authentication |
| `GET /api/orders` with invalid Bearer token | Authentication filter | Invalid credentials |
| `GET /admin/reports` by user with role USER | Authorization | Authenticated, yet lacks `ADMIN` role |
| `POST /orders` with right role yet invalid payload | Controller/validation | Passed security, violated input/business rules |
| Non-existent endpoint | Dispatcher/handler mapping | No matching resource/handler |

**Never reason backward from HTTP status alone.** Firewall rejections may map to 400, CSRF usually returns 403, CORS rejections usually return 403, authorization also usually returns 403, and controllers can arbitrarily return 400/403. What matters is **which layer made the decision**.

### 2.1. Three Essential Verification Questions

For any error response, ask first:

1. **Did the request enter a security chain?** If rejected at a proxy, HTTP firewall, or container beforehand, authorization rules and CSRF filters never ran.
2. **If inside a chain, which filter stopped it first?** A request can lack both a CSRF token **and** permissions, yet the CSRF filter returns 403 first; you cannot conclude authorization was evaluated.
3. **Who produced the final response?** `RequestRejectedHandler`, a CSRF access-denied handler, an authentication entry point, an authorization access-denied handler, a gateway, or a controller can return the same status with different headers/bodies.

## 3. Big Picture: Rejection Points Before the Handler

```mermaid
flowchart TD
    R["HTTP request"] --> P["Gateway / HTTP server / global filters"]
    P --> FW{"Valid at HTTP firewall?"}
    FW -- "No" --> FWR["Request rejected: response per handler, typically 400"]
    FW -- "Yes" --> SC{"Matching security chain?"}
    SC -- "No" --> GAP["No chain security filters"]
    SC -- "Yes" --> C{"CORS policy satisfied?"}
    C -- "No" --> CR["CORS rejection / preflight failure"]
    C -- "Yes / not CORS" --> CS{"CSRF token needed and valid?"}
    CS -- "No" --> CSR["CSRF denied, typically 403"]
    CS -- "Yes / not needed" --> AU{"Authentication valid?"}
    AU -- "Bad token" --> AR["Authentication failure, typically 401/custom handler"]
    AU -- "User or anonymous" --> Z{"Authorization permits?"}
    Z -- "No" --> ZR["Entry point or access denied response"]
    Z -- "Yes" --> H["Controller / Resource handler"]
    H --> B["Business response"]
    GAP --> H
```

This is a **diagram of major decision gates**, not a complete filter inventory or a guarantee of absolute order across every version. Security header writers, security context filters, logout, request cache, exception translation, and custom filters sit in between. A gateway or container can reject requests **even before Spring Security's HTTP firewall**; filters outside the proxy can also emit responses.

**CORS note:** The CORS filter does not blindly reject every request lacking an `Origin`; it applies cross-origin policy when cross-origin context exists. A valid preflight can terminate immediately without continuing to CSRF/authentication/authorization.

## 4. Servlet HTTP Firewall: Rejecting Before the Filter Chain

On Servlet, `FilterChainProxy` works with `HttpFirewall` (typically `StrictHttpFirewall` in default configurations) to normalize and validate requests before executing the selected chain's security filters.

The HTTP firewall reduces URL decoding/normalization discrepancies among:

- Reverse proxies or load balancers.
- The Servlet container.
- Spring Security `RequestMatcher` implementations.
- Spring MVC handler mappings.
- Servlet filters and controllers.

If two layers interpret `/api/%2e%2e/admin` or semicolons differently, a request could be authorized as URL A yet routed to resource B. The firewall rejects many unnormalized or unsafe URL patterns **before matchers evaluate them**.

### 4.1. Request Patterns Deserving Special Attention

| Pattern | Risk | What to inspect |
|---|---|---|
| Encoded slash `%2F`, backslash `%5C` | Layers split segments differently | Proxy/container decoding, firewall policy, router |
| Dot segments / encoded dots `%2e` | Path traversal/canonicalization | Raw URI vs. normalized path |
| Semicolon path parameters `;x=y` | Servlet path/matrix parameter discrepancies | Matcher vs. MVC handler interpretation |
| Double slash `//` or unusual delimiters | Inconsistent path matching | Gateway rewrite + firewall |
| Unusual or invalid HTTP methods | Bypassing method matchers/expectations | HTTP parser/firewall policy |
| Invalid headers/Host | Request smuggling or host confusion (layer-dependent) | Gateway/server validation, not just firewall |
| Malicious query-string payloads | Input/business validation still required | Never assume HTTP firewall validates all query values |

This list represents **test categories**, not a promise that default `StrictHttpFirewall` blocks every variant across every version. HTTP servers or gateways may reject or transform raw requests beforehand; test at your real deployment edge.

### 4.2. `RequestRejectedException` and `RequestRejectedHandler`

On Servlet, when `HttpFirewall` rejects a request, processing throws `RequestRejectedException`. `FilterChainProxy` delegates that rejection to a `RequestRejectedHandler` per configuration/version.

The typical result is **HTTP 400**, yet never assume `RequestRejectedException = always 400`: custom handlers and infrastructure can differ, or the container can reject the request before Spring Security sees it. Some configurations log and return a status; others propagate an exception to general error handling.

**Important:** Authorization's `ExceptionTranslationFilter` **is not the primary handler for requests rejected by the firewall before the chain**. Replacing authorization's `AccessDeniedHandler` does not reliably alter firewall rejection responses.

### 4.3. Do Not Loosen `StrictHttpFirewall` to Hide Routing Bugs

When a URL is rejected for a semicolon or encoded slash, ask three questions before changing anything:

1. Does the client genuinely need that URL, or is it double-encoding paths?
2. Are the proxy and Servlet container consistent in decoding and path normalization?
3. Could permitting the new URL cause security matchers and controllers to match differently?

**Never** fix it by turning on `setAllowUrlEncodedSlash(true)` globally, permitting all semicolons, or disabling the firewall. Relax individual rules only when proven necessary, paired with tests covering both valid requests and attack payloads, and verify end-to-end canonicalization.

## 5. The Firewall and Regions Outside Security Chains

A request falls into one of three cases:

- Selected into a `SecurityFilterChain`, passing through the firewall and that chain's security filters.
- Matched by Servlet `web.ignoring()`, skipping **the chain's security filters** for that URL, even though proxy/firewall steps and external Servlet filters may still run.
- Matched by no chain, leaving the request unprotected by chain security filters.

Never treat "`web.ignoring()` skips the HTTP firewall completely" as an absolute truth. In setups routed through `FilterChainProxy`, ignored requests may still pass through proxy handling as an empty filter chain. However, a URL bypassing the security proxy at the infrastructure level or served directly by a CDN never touches Spring Security's application firewall at all.

**Practice:** For public `/login` and `/assets/**`, `permitAll()` inside a chain with security headers is usually superior to bypassing the chain.

## 6. CSRF: Requests Can Get 403 Before Authentication and Authorization

CSRF protects apps that accept **browser auto-attached credentials**, especially session cookies. An attacker page can cause a victim's browser to issue a state-changing request; the fact that CORS stops the attacker from reading the response **does not prevent server-side side effects**.

In a typical browser chain, `CsrfFilter` (Servlet) validates tokens on requests matching its CSRF matcher. GET, HEAD, TRACE, and OPTIONS are treated as safe by default policy, whereas POST/PUT/PATCH/DELETE generally require a token; never build state-changing GET handlers just to skip tokens.

When a token is missing or invalid:

- The Servlet CSRF filter can throw `MissingCsrfTokenException` or `InvalidCsrfTokenException` (both forms of access denial).
- Typically returns **403** via the CSRF filter's access-denied handling.
- The request **never reaches authentication filters, `AuthorizationFilter`, or the controller**.
- Because the CSRF filter handles errors ahead of `ExceptionTranslationFilter` in the chain, never assume every CSRF 403 invokes the `AccessDeniedHandler` configured for authorization.

### 6.1. Timeline for a Browser POST

```mermaid
sequenceDiagram
    actor Browser
    participant Chain as Browser security chain
    participant CSRF as CsrfFilter / CsrfWebFilter
    participant AUTH as Authentication
    participant ACL as Authorization
    participant CTL as Controller
    Browser->>Chain: POST /profile, valid cookie, missing CSRF token
    Chain->>CSRF: Check unsafe method
    CSRF-->>Browser: 403 Forbidden
    Note over AUTH,CTL: Never invoked on CSRF-blocked path
```

**A valid session cookie never replaces a CSRF token.** Likewise, `permitAll("/signup")` at authorization does not remove CSRF requirements for browser POSTs if the CSRF matcher still covers them.

### 6.2. Valid Token When User Is Not Logged In

If a POST has a valid CSRF token while unauthenticated:

1. The CSRF filter lets it continue.
2. Authentication/authorization evaluates access.
3. Browser form login may redirect 302 to the login page; an API entry point may return 401.

During investigation, comparing two requests differing **only in the CSRF token** reveals which layer blocked first—provided session, Origin, method, URL, headers, and payload stay identical.

## 7. Special CSRF Cases: Login, Logout, SPAs, and APIs

### 7.1. Login and Logout Are Also State-Changing Actions

Form login `POST /login` is normally CSRF-protected by default; marking login `permitAll` does not disable `CsrfFilter`. Logout is likewise handled by a dedicated Spring Security filter and respects CSRF method/token requirements when CSRF is active.

If login fails and the browser sees 403, verify the **CSRF token in the POST** before blaming wrong credentials. When the token is valid and credentials are wrong, the form login failure handler normally redirects to `/login?error` instead of returning 403.

### 7.2. Cookie-Authenticated SPAs

When an SPA calls APIs using session cookies, unsafe requests carry CSRF risk. Browsers typically read the CSRF token via an appropriate endpoint/cookie repository and submit it in a header such as `X-CSRF-TOKEN` per the configured handler.

If the SPA sits on another origin, **CORS preflight can block the CSRF header before the real request ever reaches the CSRF filter**. Allow the custom header in CORS policy for the trusted origin while still validating **the CSRF token value** on the actual request.

Never treat a preflight error as an excuse to disable CSRF globally.

### 7.3. Stateless Bearer APIs

An API relying strictly on client-attached `Authorization: Bearer ...` headers—trusting neither session cookies nor other browser-sent credentials—can be configured without CSRF per its threat model. However, **REST, JSON, or WebFlux does not automatically exempt an API from CSRF**. If an endpoint also accepts cookie authentication or browser-cached Basic credentials, reassess CSRF.

A server-to-server webhook verifying its own signature can have a CSRF exemption scoped strictly to its URL path, yet **skipping CSRF does not replace signature, timestamp, or replay verification**.

## 8. Authentication: 401 or Redirect Is Usually Not Authorization 403

Authentication answers "who is making the request, and are their credentials valid?" On Servlet this involves `BearerTokenAuthenticationFilter`, form login filters, or HTTP Basic; on WebFlux it uses `AuthenticationWebFilter` instances for enabled mechanisms.

Two distinct cases:

- **No token sent** to a private API: the authentication filter creates no user; authorization sees anonymous and triggers the entry point. Resource Server APIs typically return 401 with a Bearer challenge.
- **Invalid Bearer token sent**: the authentication filter can return 401 **before authorization runs**—even on a `permitAll()` endpoint.

In browser form login, anonymous access to a private URL typically triggers a 302 redirect to the login page; some configurations return 401 or another status. Never infer missing roles from a 302/401 without checking the chain's entry point.

### 8.1. "Public Endpoint Still Returns 401" Is Valid Behavior

Example:

```http
GET /api/public/catalog HTTP/1.1
Authorization: Bearer not-a-valid-token
```

Even though authorization declares `GET /api/public/**` as `permitAll`, the Resource Server's authentication filter can reject invalid credentials. Public means **credentials are optional**, not that the framework must accept broken credentials.

When testing public endpoints, separate tokenless, bad-token, and valid-token cases. Avoid "fixing" it by stripping authentication filters across the entire API.

## 9. Authorization: Distinguishing Anonymous Users from Authenticated Users Lacking Permission

Authorization evaluates access after earlier security filters. Modern Spring Security typically uses `AuthorizationFilter` on Servlet or `AuthorizationWebFilter` on WebFlux.

Example:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .requestMatchers("/assets/**").permitAll()
    .anyRequest().authenticated())
```

Here:

- Unauthenticated user `GET /admin/reports`: ADMIN rule unsatisfied, triggering the authentication entry point (302 for form login).
- USER role `GET /admin/reports`: authenticated but lacks ADMIN, typically 403.
- ADMIN user `GET /admin/reports`: authorization permits; the controller can still return business errors.
- USER role `POST /admin/settings` missing CSRF: 403 can come **from CSRF before the ADMIN rule is ever checked**.

Thus, when testing admin rules via POST, include a valid CSRF token for that chain before asserting a role-based 403.

### 9.1. `ExceptionTranslationFilter`, `AuthenticationEntryPoint`, and `AccessDeniedHandler`

In a standard Servlet chain, `ExceptionTranslationFilter` sits ahead of `AuthorizationFilter` on the inbound path to convert downstream security exceptions into HTTP responses:

- When authentication is missing and an entry point applies, it invokes `AuthenticationEntryPoint` (Bearer 401, Basic challenge, or form login redirect).
- When an authenticated user is denied access, `AccessDeniedHandler` returns 403 or a custom response.

**Limits:** `ExceptionTranslationFilter` is not a catch-all for the entire request. It does not catch firewall rejections occurring before the security chain, nor CSRF errors handled directly by an earlier filter. Authentication filters can also use their own failure handlers.

On WebFlux, the corresponding components are `ExceptionTranslationWebFilter`, `ServerAuthenticationEntryPoint`, and `ServerAccessDeniedHandler`. Never wire a Servlet `AccessDeniedHandler` directly into a Reactive WebFilter.

## 10. Status Code Comparison: No One-to-One Mapping

| HTTP status / symptom | Common sources | Could be misattributed when |
|---|---|---|
| `400 Bad Request` | HTTP parser/firewall reject, request validation | 400 can also come from a controller, not the firewall |
| `401 Unauthorized` | API authentication/entry point, missing/invalid Bearer | Tokenless public APIs usually don't return 401; custom handlers vary |
| `302 Found` / `303 See Other` | Browser login redirect, auth failure, controller redirect | Redirect doesn't mean missing role; inspect `Location` |
| `403 Forbidden` | CSRF, authorization, CORS preflight rejection, business deny | Does not prove `AuthorizationFilter` ran |
| `404 Not Found` | Missing handler/resource | Security may also intentionally mask resources with 404 |
| `405 Method Not Allowed` | Handler mapping, method policy | A security rule may block before 405 |
| `5xx` | Server/container/filter exception or gateway error | Never assume Spring Security permitted the request |
| Browser reports "CORS error" | Missing/conflicting CORS headers or response blocked elsewhere | Backend may have returned 401/403/500 while browser hid body from JS |

**Rule:** Inspect **status + response headers + selected chain + filter logs + handler invocation**. One status code alone never proves the cause.

## 11. Three Requests Returning 403: Isolate by Changing One Variable

Suppose an app exposes three endpoints:

- `POST /profile`: uses browser session, requires CSRF.
- `GET /admin/reports`: requires role ADMIN.
- `OPTIONS /api/orders`: CORS preflight for Bearer API, trusted origin only.

| Case | Test input | Where 403 should originate under sample config |
|---|---|---|
| A | Logged-in user, `POST /profile` missing CSRF | CSRF filter |
| B | Logged-in USER role, `GET /admin/reports` | Authorization |
| C | Preflight from `https://attacker.example`, disallowed method/header | CORS filter |

Verification steps:

1. A: Add a valid CSRF token while keeping user and request identical. If CSRF stops blocking it, CSRF is isolated; the controller may then return 2xx or another error.
2. B: Use GET to avoid CSRF interference; change role from USER to ADMIN. If the same endpoint passes, the authorization rule is proven active.
3. C: Change only `Origin` to an allowed origin; preflight should receive the matching CORS allow-origin without needing a JWT.

This is **causal isolation testing**, far stronger than three identical `status().isForbidden()` assertions.

## 12. Multiple Security Chains Make Errors Look Like They Came from the Wrong Layer

Consider an application with:

```text
@Order(1)  securityMatcher("/api/**") → Bearer JWT API, API CORS, stateless
@Order(2)  browser fallback          → Form login, session, CSRF
```

`POST /api/orders` should enter the API chain. If the browser fallback comes first:

- API calls can get 403 from `CsrfFilter` even with a valid Bearer token.
- Anonymous API GETs can 302 redirect to login instead of returning Bearer 401.
- API OPTIONS preflights can hit the wrong chain, showing a "CORS error" in the browser.
- APIs can inherit CSP or session behavior meant for browser views.

**Fix:** fix `@Order` and `securityMatcher`—never disable CSRF app-wide to "fix" API POSTs.

### 12.1. Chain Selection Precedes Authorization Rules

`securityMatcher("/api/**")` decides whether a request enters the API chain. A `requestMatchers("/admin/**").hasRole("ADMIN")` rule **inside the API chain** cannot protect `/admin/reports` because `/admin/reports` is outside `/api/**`.

Without a fallback chain, URLs outside the API may skip Spring Security's chain filters even though their handlers exist.

### 12.2. CORS Preflight and HTTP Methods

The API chain should include `OPTIONS /api/**` when clients send preflights instead of restricting the chain-level matcher to `POST`. The CORS filter handles preflights early without requiring authentication, while authorization matchers enforce permissions by real HTTP method (GET/POST/DELETE).

## 13. Servlet Configuration: Protecting Both API and Browser Without Mixing Errors

Spring MVC/Servlet example on a Spring Security branch supporting this DSL; APIs authenticate via Bearer JWT, browsers via form login/session cookies. These two groups have distinct CSRF threat models.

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
public class ServletDenialLayersConfig {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .cors(cors -> cors.configurationSource(apiCors()))
            // Use only when the API does NOT trust cookies/sessions
            // or browser-attached credentials.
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
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; " +
                    "frame-ancestors 'none'")))
            .build();
    }

    @Bean
    CorsConfigurationSource apiCors() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(
            List.of("https://client.example.com"));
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

Explanation by rejection point:

1. `GET /api/orders` without Bearer: API chain, authorization requires `authenticated()`, Resource Server entry point typically returns 401.
2. `GET /api/public/news` without token: API chain, `permitAll` passes; handler determines 200/404.
3. `GET /api/public/news` with bad Bearer token: authentication filter can still return 401 before `permitAll`.
4. `DELETE /api/orders/42` JWT with only read scope: authentication succeeds, authorization lacks `SCOPE_orders.delete`, typically 403.
5. `POST /profile` logged-in user missing CSRF: browser chain, CSRF can return 403 before authorization/handler.
6. `GET /admin/reports` role USER: browser chain, `hasRole("ADMIN")` rejects with 403.
7. `OPTIONS /api/orders` from allowed origin: CORS preflight can complete ahead of Bearer authentication.
8. Unnormalized URL rejected by firewall: may never reach any chain-specific security filter.

**To run:** requires OAuth2 Resource Server/JWT dependencies, a matching `JwtDecoder`/issuer, an authentication provider for form login, and test controllers/handlers. This sample does not create users, JWTs, or business resources; check DSL deprecations when changing Spring Security versions.

### 13.1. Do Not Abuse a Global `@ControllerAdvice` to Handle Every Error

`@ControllerAdvice` normally handles exceptions from MVC controllers/handlers. It **does not cover responses emitted by the firewall or security filters before `DispatcherServlet`**.

To produce a consistent JSON error envelope for APIs, implement handling at **the right layer** (authentication entry point, access-denied handler, CSRF failure handling, gateway/server errors), aligning statuses/headers without hiding root causes in security logs.

### 13.2. Explicit Use of `StrictHttpFirewall`

In a Servlet app managing firewall settings explicitly:

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class ServletFirewallConfig {

    @Bean
    WebSecurityCustomizer firewallCustomizer() {
        return web -> web.httpFirewall(new StrictHttpFirewall());
    }
}
```

This illustrates configuring a strict firewall and normally matches default behavior—it is **not required to declare this bean for Spring Security to have a firewall**. Customizing rejection responses via `RequestRejectedHandler` depends on API/version; when changing rejection handling, use the appropriate integration point rather than trying to catch it in a controller. Relaxing any URL rule requires strong justification and end-to-end tests across firewall, matchers, and router.

## 14. Reactive WebFlux Configuration: Same Goals, Different Components

WebFlux uses `WebFilterChainProxy` and `ServerHttpSecurity`, without `HttpSecurity`, Servlet `RequestMatcher`, or Servlet `HttpServletResponse`. Authentication flows through Reactor Context.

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
public class ReactiveDenialLayersConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain api(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .cors(cors -> cors.configurationSource(apiCors()))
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
    SecurityWebFilterChain browser(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; " +
                    "frame-ancestors 'none'")))
            .build();
    }

    @Bean
    CorsConfigurationSource apiCors() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(
            List.of("https://client.example.com"));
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

Key differences:

- WebFlux `CorsConfigurationSource` is in `org.springframework.web.cors.reactive`; never pass a Servlet source into a reactive CORS filter.
- `CsrfWebFilter` handles tokens from `ServerCsrfTokenRepository` reactively; inspect your version's API for error emission and handlers.
- `AuthorizationWebFilter` and `ExceptionTranslationWebFilter` handle authorization/translation in the reactive pipeline; never use Servlet `AccessDeniedHandler` here.
- `ReactiveSecurityContextHolder` reads authentication from Reactor Context rather than ThreadLocal; never call `.subscribe()` or `.block()` inside custom matchers/filters.
- `NoOpServerSecurityContextRepository` avoids reading/saving API security context via that repository, yet **does not stop other components from creating a `WebSession`**.

### 14.1. Which Layers Handle Firewalls/Rejections in WebFlux?

Reactive WebFlux involves the HTTP server, gateway, routing, validation, and version-specific Spring Security request checks. Never assume **every** URL encoding failure on Reactor Netty or a gateway raises Servlet's `RequestRejectedException`.

When a request is rejected ahead of the WebFlux security chain, authorization's `ServerAccessDeniedHandler` does not automatically handle that error. Identify the layer emitting the response; use your version's official reactive firewall features when available instead of copying Servlet `StrictHttpFirewall` into WebFlux.

### 14.2. Reactive Error Handlers Must Also Act Before Commit

In WebFlux, `ServerHttpResponse` has a commit point; once a filter writes status/body and completes the response, downstream handlers do not execute. If a custom error mapper attempts to alter an already-committed response, headers/status cannot be updated as intended.

When writing a custom `ServerAccessDeniedHandler`, return `Mono<Void>` cleanly within the pipeline without detached subscriptions; write error JSON before commit, keep `Content-Type`/headers accurate, and avoid leaking JWTs or internal rule details.

## 15. Do Not Force One Error Handler Across Every Layer

An API architecture might desire an error body like:

```json
{
  "code": "ACCESS_DENIED",
  "message": "Insufficient permission to perform this operation",
  "requestId": "example-correlation-id"
}
```

This is an **illustrative schema**, not Spring Security's default response. Assign clear ownership per error source:

| Error source | Appropriate handler component | Notes |
|---|---|---|
| Servlet HTTP firewall | `RequestRejectedHandler`/server/proxy | Does not assume a principal or controller ran |
| Rejected CORS preflight | CORS processor/filter | Never return allow-origin to an untrusted origin just to expose a body |
| Servlet CSRF missing/invalid | CSRF filter and its handler | Can occur ahead of authorization/exception translation |
| Unauthenticated API / bad credentials | Authentication filter / `AuthenticationEntryPoint` | Preserve 401 and `WWW-Authenticate` challenge when required |
| Authenticated user lacking permission | Authorization `AccessDeniedHandler` | 403; avoid disclosing sensitive authority names to clients |
| Reactive authorization | `ServerAccessDeniedHandler` | Publisher must complete before response commit |
| Controller validation | `@ControllerAdvice`/handler error mapping | 400/422 per API contract; don't disguise as security denial |
| Gateway/container | Gateway/server error handler | App cannot customize responses for requests that never reach it |

**Never convert every error into HTTP 200 containing `{"success": false}`.** Browsers, caches, metrics, API clients, and security tooling rely on standard HTTP statuses and headers. Return accurate status codes and consistent error bodies across the layers you control.

### 15.1. Response Bodies Must Not Leak Sensitive Details

Clients should never receive:

- The valid server-stored CSRF token value.
- JWT secrets, internal key IDs, or signature verification internals.
- Internal role/permission names of other users.
- Filesystem paths, stack traces, detailed matcher rules, or firewall canonicalization details.
- Account existence information when your threat model forbids user enumeration.

Return concise messages with a safe correlation ID; record diagnostic details server-side under access-controlled logs without storing raw tokens, passwords, or cookies.

## 16. Security Headers, CSP, and HSTS on Rejected Responses

Servlet `HeaderWriterFilter` and WebFlux `HttpHeaderWriterWebFilter` participate in security chains to apply security headers before HTTP response commit.

Behavior varies by where the response originated:

- **CSRF 403:** if the request passed the chain's header writer, the response can carry CSP/nosniff/HSTS per policy and HTTPS.
- **Authorization 403:** similarly, the header writer can apply headers to responses created by the access denied handler.
- **Authentication 401 or 302 redirect:** responses emitted by security filters can still receive security headers.
- **CORS preflight response:** if the header writer ran before the CORS filter, some headers may appear; CORS headers themselves come from CORS policy.
- **Firewall rejection before the chain:** chain header writers **do not run**, so Spring Security CSP/HSTS may be absent.
- **Gateway error before backend:** only headers applied or retained by the gateway/edge appear; the app cannot intervene.

Never use the presence of a header to conclude an authorization rule executed: a proxy can also inject HSTS or nosniff.

### 16.1. CSP Applies to Documents and Does Not Fix Permission Denials

CSP is a browser policy for documents and resources, not an authorization rule. If `/error` or `/login` renders HTML, apply an appropriate CSP to **that document**. Sending CSP inside a JSON 403 does not authorize users or replace CSRF/authentication.

### 16.2. HSTS Works Only Over Valid HTTPS

`Strict-Transport-Security` is honored by browsers only over valid HTTPS; if TLS terminates at a reverse proxy and the backend sees plain HTTP, HSTS may be omitted by the header writer.

Never trust `X-Forwarded-Proto: https` from arbitrary clients; accept forwarded headers strictly from configured trusted proxies. Verify HSTS on **final responses at the public domain**, including error and redirect responses.

### 16.3. Errors After Response Commit

Once a filter or custom handler calls `sendError()`, `sendRedirect()`, flushes the body, or starts streaming so that the response commits, downstream code cannot reliably change status or headers. In WebFlux, `beforeCommit(...)` callbacks work only when registered before commit.

Never try to attach `Access-Control-Allow-Origin`, CSP, or HSTS in a callback after body bytes were sent; configure them at the right filter or edge layer upfront.

## 17. How CORS Masks Underlying HTTP Errors in the Browser

An SPA making cross-origin API calls can show a CORS error even when the backend actually returned 401 or 403. Browsers prevent JavaScript from reading responses lacking proper CORS headers; DevTools, server logs, and HTTP clients reveal the true status.

Distinguish two steps:

**Preflight**

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: DELETE
Access-Control-Request-Headers: authorization,content-type
```

CORS checks Origin, requested method, and headers. Preflights from disallowed origins are rejected **before authentication**, typically without `Access-Control-Allow-Origin`. Preflights must not require JWTs.

**Actual request**

```http
DELETE /api/orders/42 HTTP/1.1
Origin: https://client.example.com
Authorization: Bearer <real-token>
```

After CORS, authentication validates the Bearer token and authorization checks scopes. If CORS passes while the scope is missing, 403 comes from authorization. If the API uses cookies and CSRF is enabled, the actual request must also include a valid CSRF token.

### 17.1. CORS Does Not Replace CSRF

CORS governs cross-origin script access under browser policy; CSRF blocks state-changing requests exploiting browser auto-sent credentials. A simple cross-site HTML form can be submitted by the browser without preflight, and attackers don't need to read the response to cause damage.

Never "fix" CSRF 403 by opening `Access-Control-Allow-Origin: *`, nor fix CORS by turning off CSRF. Identify the exact request and threat model.

## 18. Logging and Monitoring Workflow to Pinpoint the Exact Filter

Log targets: **request ID, received route, selected chain, deciding filter, status, and duration**. Never log secret values.

Enable temporarily in development environments:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security.web.firewall=DEBUG
logging.level.org.springframework.security.web.csrf=DEBUG
logging.level.org.springframework.security.web.access=DEBUG
logging.level.org.springframework.security.web.server=TRACE
```

Logger names and detail vary by version; these levels do not guarantee every filter logs full request context. When suspecting issues at a reverse proxy or WebFlux HTTP server, inspect infrastructure logs too, not just Spring Security logs.

### 18.1. Safe Logging Rules

- Never log `Authorization` values, session cookies, passwords, CSRF tokens, or raw private payloads.
- Log header/token presence or error category without logging secrets.
- Propagate a request/correlation ID across gateway and app to link preflights, actual requests, and error handlers.
- Enable TRACE only during controlled investigations, then lower log levels afterward.
- Never log raw request URLs containing sensitive query parameters in general logs; scrub or mask fields appropriately.
- Enforce proper access controls and retention on logs.

### 18.2. Six Steps to Analyze a 403 Response

1. **Reconstruct the exact request:** method, backend path after gateway rewrite, Origin/preflight headers, credential type, CSRF token presence (no secret values).
2. **Identify the responding layer:** gateway/container/firewall or security chain/handler?
3. **Verify selected chain:** `@Order` and matchers; did an API request fall into the browser fallback?
4. **Identify the first blocking layer:** CORS → CSRF → authentication → authorization along the path; other filters may intervene.
5. **Apply single-variable isolation tests:** add CSRF token, change origin, change role/scope, remove malformed token.
6. **Add negative regression tests:** one test for the rejecting layer and one for the passing path, verifying security headers and entry point.

Without knowing whether the CSRF filter ran, a test asserting only `status().isForbidden()` is weak evidence.

## 19. Testing Servlet with MockMvc: Separating CSRF and Authorization Failures

Assumes section 13 configuration with test controllers:

- `POST /profile` returns 204 when authenticated with valid CSRF.
- `GET /admin/reports` returns 200 with role ADMIN.
- `POST /admin/settings` returns 204 with role ADMIN and valid CSRF.
- `GET /api/public/news` returns 200.
- `GET /api/orders` returns 200 with valid JWT.
- `DELETE /api/orders/42` returns 204 when JWT holds `orders.delete` scope.

These security-focused tests require `spring-security-test`, MVC Test, a JWT decoder bean, and handler fixtures so success assertions reflect real behavior.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ServletDenialLayersTest {

    @Autowired
    MockMvc mvc;

    @Test
    void browserPostMissingCsrfIs403() throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden())
            .andExpect(header().exists("Content-Security-Policy"));
    }

    @Test
    void browserPostWithCsrfReachesHandler() throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void authenticatedUserMissingAdminRoleIs403()
            throws Exception {
        mvc.perform(get("/admin/reports")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void unsafeAdminRequestWithValidCsrfStillNeedsRole()
            throws Exception {
        mvc.perform(post("/admin/settings")
                .with(user("lan").roles("USER"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void apiAnonymousIs401NotBrowserRedirect()
            throws Exception {
        mvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void apiValidJwtWithoutDeleteScopeIs403()
            throws Exception {
        mvc.perform(delete("/api/orders/42")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void apiPublicWithoutTokenCanReachHandler()
            throws Exception {
        mvc.perform(get("/api/public/news"))
            .andExpect(status().isOk());
    }

    @Test
    void corsPreflightDoesNotNeedBearer()
            throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://client.example.com")
                .header("Access-Control-Request-Method", "DELETE")
                .header("Access-Control-Request-Headers",
                    "authorization,content-type"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://client.example.com"));
    }

    @Test
    void untrustedCorsPreflightIsRejected() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://attacker.example")
                .header("Access-Control-Request-Method", "DELETE")
                .header("Access-Control-Request-Headers",
                    "authorization"))
            .andExpect(status().isForbidden());
    }
}
```

Common imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

**Important notes:**

- `with(user(...))` and `with(jwt())` mock authentication contexts and do not test real login or JWT signatures. Authentication-failure tests require a real decoder/token or an intentional test double.
- If handlers for expected 200/204 responses are absent, you may see 404; add fixtures rather than "adjusting" authorization.
- Returning 403 on CORS rejection is Spring CORS's typical behavior; custom processors or gateways may differ. The invariant is refusing untrusted origins.
- Test CSRF using browser POSTs; test missing roles using GET or POST **with a valid CSRF token** so 403 cleanly distinguishes causes.

### 19.1. Testing the Firewall Independently, Without Confusing It with Controller 400

To test `StrictHttpFirewall` in isolation without depending on how MockMvc or containers parse raw URIs:

```java
@Test
void strictFirewallRejectsSemicolonInServletPath() {
    StrictHttpFirewall firewall = new StrictHttpFirewall();

    MockHttpServletRequest request =
        new MockHttpServletRequest("GET",
            "/api/orders;mode=admin");
    request.setServletPath("/api/orders;mode=admin");

    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(request));
}
```

Imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;
import static org.junit.jupiter.api.Assertions.assertThrows;
```

This tests **the firewall's rejection decision on a simulated path**, not what HTTP status `RequestRejectedHandler` returns or how a gateway/container handles raw paths. Live HTTP integration tests must verify 400 responses and headers on the deployed server.

## 20. Testing WebFlux with WebTestClient

On WebFlux, bind `WebTestClient` to the application context and apply `springSecurity()`:

```java
@SpringBootTest
class ReactiveDenialLayersTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void browserPostMissingCsrfIs403() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .post().uri("/profile")
            .exchange()
            .expectStatus().isForbidden()
            .expectHeader().exists("Content-Security-Policy");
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
    void userWithoutAdminRoleGets403OnGet() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .get().uri("/admin/reports")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void userWithoutAdminRoleGets403AfterValidCsrf() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .mutateWith(csrf())
            .post().uri("/admin/settings")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void apiWithoutJwtIs401() {
        client.get().uri("/api/orders")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void apiJwtMissingDeleteScopeIs403() {
        client.mutateWith(mockJwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read")))
            .delete().uri("/api/orders/42")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void allowedPreflightDoesNotNeedJwt() {
        client.options().uri("/api/orders")
            .header("Origin", "https://client.example.com")
            .header("Access-Control-Request-Method", "DELETE")
            .header("Access-Control-Request-Headers",
                "authorization,content-type")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "Access-Control-Allow-Origin",
                "https://client.example.com");
    }

    @Test
    void untrustedPreflightIsRejected() {
        client.options().uri("/api/orders")
            .header("Origin", "https://attacker.example")
            .header("Access-Control-Request-Method", "DELETE")
            .header("Access-Control-Request-Headers",
                "authorization")
            .exchange()
            .expectStatus().isForbidden();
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

Requires WebFlux Test, Spring Security Test, a matching `ReactiveJwtDecoder`, and test handlers. `mockJwt()` only mocks principals/authorities in the security context and **does not** validate signatures, issuer, or expiry. Test raw invalid URLs against a real HTTP server/gateway; context-bound `WebTestClient` does not reproduce every network normalization nuance.

## 21. End-to-End Testing with Gateways and Real Browsers

Filter-only unit tests can miss reverse proxies, TLS, and how browsers mask responses when CORS fails.

### 21.1. Investigative HTTP Commands

Examples against a hypothetical staging host:

```bash
# API anonymous: HTTP 401 or redirect?
curl -i https://app.example.com/api/orders

# Valid preflight:
curl -i -X OPTIONS https://app.example.com/api/orders \
  -H 'Origin: https://client.example.com' \
  -H 'Access-Control-Request-Method: DELETE' \
  -H 'Access-Control-Request-Headers: authorization,content-type'

# Unknown origin preflight:
curl -i -X OPTIONS https://app.example.com/api/orders \
  -H 'Origin: https://attacker.example' \
  -H 'Access-Control-Request-Method: DELETE'

# Private browser URL: inspect redirect Location without following:
curl -i https://app.example.com/admin/reports
```

Never paste real Bearer tokens, session cookies, or CSRF tokens into shared logs or outputs. URLs here are placeholders, not live endpoints.

**Note:** `curl` does not enforce browser CORS policies; it prints response bodies that browser JavaScript on another origin cannot read. Use DevTools Network/Console to inspect browser behavior across both preflight and actual requests.

### 21.2. Why Must Firewalls Be Tested Through Real Servers?

URL encodings can be:

1. Rejected or decoded/rewritten by the gateway.
2. Normalized or blocked by the Servlet container / reactive HTTP parser.
3. Rejected by the Spring Security firewall.
4. Matched to a different path by matchers.
5. Routed to an unintended handler.

Staging HTTP tests must compare the **public raw URL**, the URL received by the backend, rejection logs, and responses from each layer. Never conclude the firewall acted solely because a browser showed 400. Never relax parser/firewall rules to let an unusual path through without comparing matcher and router interpretation.

### 21.3. Headers and TLS on Error Responses

Verify `X-Content-Type-Options`, CSP on HTML error pages, HSTS over HTTPS, origin-specific CORS headers, `WWW-Authenticate` on API 401s, and `Location` on browser redirects.

Distinguish app responses from gateway/CDN responses. If a request is stopped by the firewall or container ahead of the header writer, Spring Security chain headers may be absent. Edge error policies must be reviewed separately.

## 22. Quick Symptom-Based Diagnostic Table

| Symptom | Where to check first | Discriminating test |
|---|---|---|
| URL with special characters returns 400 | Gateway/container/`StrictHttpFirewall` | Compare raw path, firewall unit test, and network integration |
| Logged-in browser POST returns 403 | CSRF token/method/repository | Re-send identical request with a valid token |
| Browser GET admin returns 403 | Role/authority/authorization rule | Use ADMIN principal on the exact same GET |
| Browser POST admin returns 403 despite valid CSRF | Authorization/handler | ADMIN user + valid CSRF, check if handler runs |
| Anonymous private API returns 302 | Request entered browser fallback by mistake | Check `@Order` and `securityMatcher` |
| Anonymous private API returns 401 | Entry point per API policy | Supply valid mock JWT for authz test |
| Public API with bad token returns 401 | Authentication filter | Drop bad token on the exact same endpoint |
| Valid Bearer missing scope returns 403 | Authorization mapping | Mock JWT with vs. without required scope |
| Preflight returns 401 | CORS not running before auth or wrong chain | OPTIONS with allowed origin and no credentials |
| Browser shows CORS error while backend logs 403 | CORS headers absent on actual error response | Compare Network tab, curl, and backend logs |
| CSRF 403 lacks CSP | Header writer skipped or response from another layer | Check chain/filter order and response owner |
| Firewall 400 lacks HSTS | Rejected before app header writer | Check HTTPS edge/proxy policy |
| HTTP error returns 200 | Misconfigured error handler mapping | Check status contract and metrics |
| 403 error hides original 404 | ERROR dispatch/security matcher | Compare original request, dispatch, and controller logs |
| WebFlux principal empty | Reactor Context lost or bypassed auth chain | Check `SecurityWebFilterChain`/matchers and reactive pipeline |
| CSRF fails only after login/logout | Token lifecycle/rotation/repository | Test session/token lifecycle in the browser |

## 23. Practice Exercises

### Exercise A — Identify the Blocking Layer

Given these requests:

```text
1. GET /api/orders, no JWT
2. GET /api/orders, invalid JWT
3. GET /admin/reports, USER role
4. POST /profile, session cookie, missing CSRF
5. OPTIONS /api/orders, disallowed Origin
6. GET /api/orders;mode=debug, strict firewall
```

For each request, record the **chain**, **filter/handler most likely to respond first**, **typical status**, and **how to prove the failure source**. Never write just "401/403/400" without reasoning.

### Exercise B — Prove CSRF Independence from Authorization

Use `POST /admin/settings` requiring role ADMIN and CSRF. Write four tests:

1. USER role, missing CSRF → 403 from CSRF.
2. USER role, valid CSRF → 403 from authorization.
3. ADMIN role, valid CSRF → handler can run.
4. ADMIN role, invalid CSRF → 403 from CSRF.

Provide evidence via filter logs/test instrumentation or single-variable request pairs, not status codes alone.

### Exercise C — Fix a Wrong Chain While Keeping Browser CSRF

Intentionally place the browser fallback ahead of the API chain. Observe `POST /api/orders` getting CSRF 403 or anonymous API GET redirecting to login. Fix `@Order`; verify API Bearer 401/403 works and browser POST without CSRF **still** returns 403.

Explain why disabling CSRF globally hides one symptom while creating a vulnerability.

### Exercise D — Firewall and URL Canonicalization

Use `StrictHttpFirewall` to unit-test a path containing a semicolon. Then send encoded slash/dot variants against a staging server and compare responses across gateway, container, and Spring Security.

Do not relax URL parsing without evaluating matcher-vs.-handler differences. Record which layer generated each response and its actual headers.

### Exercise E — Cookie SPA with CSRF/CORS

An SPA on `https://client.example.com` uses a session cookie to call `POST /profile` on a different-origin API while sending `X-CSRF-TOKEN`. Configure credentialed CORS with an explicit allowlist; preflight needs no session/JWT; the actual request must carry valid cookie and CSRF token. Write tests separating rejected CORS headers from invalid CSRF tokens.

### Exercise F — Layer-Appropriate JSON Error Envelope

Design public error codes leaking no internals for:

- Firewall/request parser rejection.
- Missing/invalid CSRF.
- Anonymous/invalid-token API calls.
- Authenticated user denied.
- Controller validation.

Identify which component owns each response, which statuses/headers must be preserved, and why edge-generated gateway responses cannot be handled by `@ControllerAdvice`.

### Exercise G — Response Headers on Early Rejections

Inspect CSP/nosniff on browser CSRF 403, authorization 403, and HSTS on HTTPS 401, comparing them with a URL rejected by a gateway/firewall before the security chain. Explain why some responses lack Spring Security-written headers and where to add edge error header policies.

### Exercise H — WebFlux Reactive Error Flow

Write two WebTestClient tests for `POST /profile` with/without CSRF, and two for USER/ADMIN roles at `GET /admin/reports`. Observe `ExceptionTranslationWebFilter` and `CsrfWebFilter` in appropriate logs; explain why Servlet's `AccessDeniedHandler` and ThreadLocal security context are not used.

## 24. Self-Check Questions

**1. Does Servlet firewall `RequestRejectedException` necessarily pass through `ExceptionTranslationFilter`?**  
No. The firewall normally acts ahead of chain security filters; rejections follow a separate handling path.

**2. Does 403 prove an authorization rule executed?**  
No. CSRF, CORS, or business handlers can also return 403.

**3. Does a valid session replace a CSRF token?**  
No. Browser POSTs using session cookies still require a CSRF token per matcher.

**4. What should an unauthenticated user accessing a private API typically see?**  
Resource Server APIs usually return 401; browser form login usually redirects 302 via its entry point.

**5. What does an authenticated user lacking required authority normally receive?**  
Usually 403 from authorization, provided no earlier filter rejected the request.

**6. Does `permitAll()` guarantee an invalid Bearer token won't be checked?**  
No. Authentication filters can reject malformed tokens ahead of `permitAll()` authorization.

**7. Can CSRF 403 and authorization 403 be told apart by a single status assertion?**  
No. Vary one factor such as the CSRF token or role/scope and verify the deciding filter/handler.

**8. Why might a browser report a CORS error even when the backend returned 401?**  
Because the response lacked matching CORS headers, preventing browser scripts from reading it; inspect network and backend logs.

**9. Why shouldn't you relax the firewall to accept all encoded slashes?**  
Because proxies, containers, matchers, and routers can interpret paths differently, opening security bypasses.

**10. Does WebFlux use `HttpServletResponse.sendError()` and Servlet `StrictHttpFirewall` for error handling?**  
No. It uses `ServerHttpResponse`/reactive WebFilters and stack/server/version-appropriate request validation/firewall mechanisms.

**11. Do browsers trust HSTS on a 403 response served over plain HTTP?**  
No. Browsers honor HSTS only over valid HTTPS.

**12. When can `@ControllerAdvice` handle error responses?**  
For errors raised inside MVC handlers/controllers in scope; it does not intercept firewall or security filter rejections occurring before the handler.

## 25. Architectural Takeaways

- **HTTP firewall, CSRF, and authorization solve three distinct problems:** request syntax/canonicalization validity, anti-forgery for state-changing requests, and principal access rights.
- **Early rejections determine which layers get to run:** firewall precedes chains, CSRF can precede authentication/authorization, and authentication can reject bad tokens before `permitAll`.
- **400/401/403/302 are not unique fingerprints of a single filter.** Pinpointing causes requires selected chain, request context, filter logs, and single-variable isolation tests.
- **Never "fix" CSRF 403 by disabling CSRF across the browser app.** Check token delivery, repository, HTTP method, CORS, and whether the request hit the wrong chain.
- **Authenticated user authorization 403 differs from anonymous authentication entry points.** Preserve HTTP statuses, challenges, and redirects fitting API vs. browser clients.
- **Servlet and WebFlux have distinct error-handling components.** Never assume Servlet `RequestRejectedHandler`/`AccessDeniedHandler` applies to reactive pipelines.
- **CORS and security headers shape how clients see errors.** Early firewall/gateway responses may lack Spring Security chain headers; verify real HTTPS and edge responses.
- **Test with discriminating cases:** firewall rejections, missing/invalid CSRF, anonymous access, bad tokens, missing scope/role, CORS preflights, and controller validation. Prioritize negative regression tests so fixing one bug never opens another hole.
