# Scope of Policy Application Across Each Security Chain

> **Chapter:** Configuration and Versions  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Scope:** Designing, implementing, and testing the scope of Spring Security HTTP/browser protections: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions, authentication, and authorization. This lesson covers both **Servlet/Spring MVC** and **Reactive/WebFlux** with multiple security chains.  
> **Version guidance:** Lambda DSL in Spring Security 6.5/7.x; always verify actual versions, how matchers interpret paths, and APIs for the resolved Spring Boot line.

## 1. Why understand the scope of each chain?

A service has an API for SPAs/mobile clients and an admin UI running in a browser:

- `/api/**` uses OAuth2 Resource Server / Bearer JWT; it does not rely on session cookies.
- `/admin/**` uses form login, cookies/sessions, and CSRF tokens.
- `/public/**` is open, yet still needs security headers.
- `/login`, `/logout`, and `/error` serve web flows.

If a developer only creates one chain `securityMatcher("/api/**")` with `anyRequest().authenticated()`, that does **not** mean the whole application requires login. `/admin/**` lies outside that chain; without another matching chain, Spring Security does not protect those requests.

Conversely, an API chain with `csrf.disable()` and an overly broad matcher can swallow browser requests before the browser chain is ever considered. When that happens, not only CSRF, but also CORS, CSP, HSTS, authentication mechanisms, and session behavior are misapplied.

**Principle:** A security chain determines the entire set of filters/web filters run on a request, not merely one group of URL authorization rules. Spring Security selects the **first matching chain**, rather than merging chains together.

### Learning outcomes

1. Clearly distinguish chain matchers from rule matchers.
2. Predict chain selection via `@Order` and handle `/api/**` boundaries.
3. Configure CSRF/CORS/CSP/HSTS/sessions per chain according to threat model.
4. Create a fallback chain and protect login/logout, public assets, and admin endpoints.
5. Write Servlet and Reactive configurations using the right interfaces.
6. Test routing into the intended chain, rejected requests, and protection behavior over HTTPS/proxies.

## 2. Chain selection and authorization rule selection flow

```text
HTTP request /api/admin/report
        |
        v
Container / ingress / URL normalization
        |
        v
FilterChainProxy (Servlet) or WebFilterChainProxy (Reactive)
        |
        +-- @Order(1): API Chain securityMatcher("/api/**") ?
        |      Yes -> run only the API chain's filters
        |             -> API CORS, API CSRF, Bearer JWT, API headers
        |             -> authorize /api/admin/** -> SCOPE_admin
        |
        +-- If no match:
        +-- @Order(2): Browser chain (matches all remaining URLs)
               -> browser CSRF, form login, session, browser headers
               -> authorize /admin/** -> ROLE_ADMIN
               -> public URL -> permitAll
               -> other URLs -> authenticated

If no chain matches: the request is not protected by Spring Security
using the filters of those chains.
```

**Two distinct matching steps:**

| Selection level | Servlet | Reactive | What it decides |
| --- | --- | --- | --- |
| **Select chain** | `HttpSecurity.securityMatcher(...)` | `ServerHttpSecurity.securityMatcher(ServerWebExchangeMatcher)` | Whether this chain's entire security mechanism participates |
| **Select rule within chain** | `authorizeHttpRequests(a -> a.requestMatchers(...))` | `authorizeExchange(a -> a.pathMatchers(...))` | Grant/deny access |
| **Catch-all rule** | `anyRequest()` | `anyExchange()` | Applies only to requests that entered the chain |
| **Chain order** | `@Order` | `@Order` | Which chain is evaluated first |
| **Rule order** | Declaration order | Declaration order | First matching rule decides |

Servlet example:

```java
http
    .securityMatcher("/api/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/api/public/**").permitAll()
        .requestMatchers("/api/admin/**").hasRole("ADMIN")
        .anyRequest().authenticated()
    );
```

`anyRequest().authenticated()` in this snippet applies only to requests that **already matched `/api/**`**. It does not protect `/admin/report` outside `/api/**`.

### What is "first match wins"?

If Chain A has `@Order(1)` and `securityMatcher("/**")`, it captures every request before Chain B at `@Order(2)` even if Chain B has a more specific `/api/**` matcher. Spring Security **does not automatically pick the chain with the most specific pattern**. Narrow chains must be ordered ahead of broad fallback chains.

Rule order inside `authorizeHttpRequests` also matters: `requestMatchers("/**").permitAll()` placed before `requestMatchers("/admin/**").hasRole("ADMIN")` renders the admin rule ineffective.

## 3. Identifying the real scope of each protection layer

| Protection | Where is it typically configured? | Actual scope |
| --- | --- | --- |
| HTTP authorization | `authorizeHttpRequests`/`authorizeExchange` | Rules inside the **selected chain** |
| Form login, HTTP Basic, Resource Server | `formLogin`, `httpBasic`, `oauth2ResourceServer` | Authentication filters inside the chain |
| CSRF | `csrf(...)` and CSRF request matchers | Selected chain, then CSRF method/exception matchers |
| CORS | `cors(...)` with `CorsConfigurationSource` | Selected chain and URL/origin/methods of the CORS source |
| Security headers | `headers(...)` | Responses passing through a chain with header writers |
| CSP | `headers(...contentSecurityPolicy...)` | Responses of the configured chain; not an app-wide default |
| HSTS | Header writer or reverse proxy | Emitted on HTTPS responses; browsers enforce policy by **host** |
| Session/security context | `sessionManagement`, context repository | Chain config + container/web-stack session infrastructure |
| Login/logout URLs | `formLogin`/`logout` filters | Work only if request URLs route into the chain providing those endpoints |
| Strict HTTP firewall | `FilterChainProxy`/`WebFilterChainProxy` | Usually pipeline-level before rules, not URL authorization |
| Servlet `web.ignoring()` | `WebSecurityCustomizer` | Requests bypass Spring Security filters |
| Method security | `@EnableMethodSecurity` and method annotations | Checked at method invocation; does not replace CSRF/headers/chains |
| CDN/ingress/TLS | Deployment infrastructure | Outside the Spring Security filter chain |

Do not call every mechanism "global." A request routed solely into an API chain will **not automatically receive the browser chain's CSP**. Conversely, an HTTP firewall or ingress does not become per-chain merely because it guards URLs.

### `permitAll()` is not `web.ignoring()`

`permitAll()` skips the authorization requirement while keeping requests inside the Spring Security chain so CSRF, CORS, and header writers still run. Servlet's `web.ignoring()` bypasses the entire Security filter chain; if Spring Security wrote `X-Content-Type-Options`, CSP, or HSTS for an asset, those headers disappear. For public assets, prefer `permitAll()` when header-level protection is desired.

## 4. Requirements analysis: Bearer API vs. browser cookies

Before splitting chains, write a security contract table:

| Endpoint group | Auth | Permission | CSRF | CORS | Session/headers |
| --- | --- | --- | --- | --- | --- |
| GET `/api/public/**` | Optional | `permitAll` for GET only | Per API threat model | SPA origin | API response policy |
| `/api/admin/**` | Bearer JWT | `SCOPE_admin` | Not required if **truly Bearer-only** | SPA origin | Stateless |
| Remaining `/api/**` | Bearer JWT | Authenticated | Same as above | SPA origin | Stateless |
| `/public/**` | Anonymous allowed | `permitAll` | POST still needs CSRF if cookie/session | Browser origin | Browser CSP and headers |
| `/admin/**` | Form login | `ROLE_ADMIN` | Enabled | Browser origin | Cookie/session |
| `/login` and `/logout` | Form login/session | Per flow | Enabled for applicable POSTs | Browser origin | Login/logout inside browser chain |
| Remaining URLs | Suitable browser or client | Explicit authenticated/deny | Per fallback | Per fallback | Never escape Security |

**Condition:** Disabling CSRF in the API chain here is only justified when the API **does not rely on credentials automatically attached by browsers** (session cookies or browser-cached HTTP Basic). Never infer from the words REST or JWT that the whole app is exempt from CSRF. If the API still accepts cookies, keep CSRF or separate authentication flows with thorough tests.

## 5. Servlet: creating two `SecurityFilterChain` beans with independent scope

The Spring MVC/Servlet example below defines two chains: a Bearer JWT API with `STATELESS`, and a form-login browser chain with CSRF. Running in production requires `spring-security-oauth2-resource-server`, a properly configured JWT decoder/issuer, controllers, and a user source for form login.

### 5.1. Chain configuration in the Lambda DSL

```java
package com.example.security.servlet;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfigurationSource;

@Configuration
@EnableWebSecurity
public class ServletMultiChainSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain api(
            HttpSecurity http,
            @Qualifier("apiCorsSource") CorsConfigurationSource apiCors)
            throws Exception {

        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.GET, "/api/public/**").permitAll()
                .requestMatchers("/api/admin/**").hasAuthority("SCOPE_admin")
                .anyRequest().authenticated()
            )
            .cors(cors -> cors.configurationSource(apiCors))
            // ONLY for Bearer-only APIs without auth cookies/browser sessions:
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'none'; frame-ancestors 'none'"
                    )
                )
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            );

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(
            HttpSecurity http,
            @Qualifier("browserCorsSource") CorsConfigurationSource browserCors)
            throws Exception {

        http
            // No securityMatcher -> fallback for all remaining URLs
            .authorizeHttpRequests(a -> a
                .requestMatchers("/", "/login", "/error", "/public/**")
                    .permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .cors(cors -> cors.configurationSource(browserCors))
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
                    )
                )
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults());

        return http.build();
    }
}
```

**Six key takeaways:**

1. The API chain matches only `/api/**`; `/admin/**` and `/login` go to the browser fallback.
2. `@Order(1)` runs before `@Order(2)`. The fallback has no narrow matcher.
3. JWT's `SCOPE_admin` differs from browser form's `ROLE_ADMIN`. The two authentication mechanisms do not automatically combine.
4. `csrf.disable()` is scoped to the API chain; the browser chain still requires CSRF tokens on unsafe methods.
5. `SessionCreationPolicy.STATELESS` applies only to the API chain and does not automatically make the whole app stateless.
6. CORS, CSP, login/logout, and sessions are configured separately. The API chain does not inherit the browser CSP.

Never put `csrf.disable()` into the browser chain just to get past a POST 403. Inspect tokens, cookies, login/logout, and the CSRF request handler for your exact version.

### 5.2. Two CORS sources, assigned explicitly per chain

With multiple `CorsConfigurationSource` beans, Spring Security may not know which one to pick. Each chain should receive its source explicitly via `cors.configurationSource(...)`. **Servlet** example:

```java
package com.example.security.servlet;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletCorsSources {

    @Bean("apiCorsSource")
    UrlBasedCorsConfigurationSource apiCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://spa.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setAllowCredentials(false);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean("browserCorsSource")
    UrlBasedCorsConfigurationSource browserCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://web.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(
            List.of("Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN")
        );
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", cors);
        return source;
    }
}
```

Here `UrlBasedCorsConfigurationSource` is from `org.springframework.web.cors`, **not** the reactive package. API preflights accept only `https://spa.example.com`; browser preflights, if any, use `https://web.example.com`. Even though the browser source registers `/**`, it does not bleed into the API chain because the API chain uses its own explicit source.

`allowCredentials(false)` does not break JWTs on non-browser clients; Bearer tokens are still verified by the Resource Server. For browsers sending an `Authorization` header, the origin must be allowed and preflight `Access-Control-Allow-Headers` must permit `Authorization`.

### 5.3. Three-chain scenario: API, dedicated admin, and fallback

If `/admin/**` requires a different authentication entry point or CSP from the rest of the web app, you can add a dedicated chain:

```text
@Order(1)  /api/**       Bearer-only API
@Order(2)  /admin/**     Admin form/session, CSRF, strict CSP
@Order(3)  fallback     Public + remaining web
```

At that point, you must decide **which chain owns the login/logout URLs**. `/login` lies outside `/admin/**`, so a form login filter inside the admin chain will not automatically handle `POST /login`. You can place form login at `/admin/login` and serve the GET login page yourself, or keep login in the fallback with a clearly designed session/authentication setup. Adding another chain should deliver enough **security benefit** to justify the added URL, CORS, CSRF, and session complexity.

## 6. Predicting the matched chain for concrete requests

With the two chains from section 5:

| Request | Chain | Security expectation |
| --- | --- | --- |
| GET `/api/public/ping`, no JWT | API | Public GET allowed; still subject to API CORS/headers |
| POST `/api/public/ping`, no JWT | API | Public GET rule does not apply; auth required by `anyRequest` |
| GET `/api/orders`, no JWT | API | Usually 401 with Bearer entry point |
| GET `/api/admin/report`, missing scope | API | Usually 403 |
| GET `/api/admin/report`, `SCOPE_admin` | API | Passes authorization, depends on handler |
| POST `/api/orders`, valid JWT | API | No CSRF required per threat model; auth/permission still checked |
| GET `/public/help`, logged out | Browser | Public, still receives browser security headers |
| GET `/admin/report`, USER | Browser | 403 due to missing `ROLE_ADMIN` |
| POST `/orders`, logged-in user, missing token | Browser | 403 due to CSRF |
| POST `/orders`, logged-in user, valid token | Browser | Passes CSRF; authorization and handler evaluated next |
| GET `/login` | Browser | Form login endpoint/template |
| POST `/login`, missing token | Browser | Rejected by CSRF |
| POST `/logout`, valid token | Browser | Handled by logout filter |
| GET `/unknown`, logged out | Browser | Does not escape Spring Security |

The final HTTP status may be 200, 201, 204, 302, 401, 403, or 404 depending on endpoints, entry points, and authentication state. **Do not inspect only the HTTP status**; verify the matched chain, permissions, headers, and CSRF separately to understand why a request was allowed or denied.

## 7. Policy scope with `permitAll`, `denyAll`, and fallback chains

### `permitAll` for public assets

`permitAll()` only skips authorization. CSRF continues checking unsafe methods if the chain requires it; default security headers or custom CSP can still be written. Thus public `GET /public/logo.svg` does not mean "bypass all protection."

### `denyAll` in the fallback

An API-only system can set fallback `anyRequest().denyAll()` to reject every route outside known prefixes. When browser form login is present, the fallback must permit exact `/login`, `/error`, and genuinely needed URLs ahead of `denyAll`, or the flow breaks. `denyAll` takes effect **only when a request reaches the fallback chain**.

### HTTP method and ordering

`requestMatchers(HttpMethod.GET, "/api/public/**").permitAll()` opens only GET. A `POST` to the same URL moves on to subsequent rules and remains subject to CSRF or authentication per the chain. Never place `requestMatchers("/**").permitAll()` ahead of admin rules expecting specific rules to win automatically.

### A narrow chain must have a fallback

Having only `securityMatcher("/api/**")` with no other chain can leave `/admin/**`, `/login`, and `/actuator/**` unprotected by Spring Security. When defining custom chains, **do not assume Spring Boot always generates a fallback security chain**. Check both the application context and management context, especially when Actuator runs on a separate port.

## 8. Reactive/WebFlux: equivalent scope, different APIs from Servlet

WebFlux uses `ServerHttpSecurity`, `SecurityWebFilterChain`, and `ServerWebExchangeMatcher`. You can build the same Bearer API + browser fallback pattern, yet **never reuse** Servlet beans.

### 8.1. Two separate `SecurityWebFilterChain` beans

```java
package com.example.security.reactive;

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
import org.springframework.web.cors.reactive.CorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
public class ReactiveMultiChainSecurity {

    @Bean
    @Order(1)
    SecurityWebFilterChain api(
            ServerHttpSecurity http,
            @Qualifier("apiCorsSource") CorsConfigurationSource apiCors) {

        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/api/**")
            )
            .authorizeExchange(a -> a
                .pathMatchers(HttpMethod.GET, "/api/public/**").permitAll()
                .pathMatchers("/api/admin/**").hasAuthority("SCOPE_admin")
                .anyExchange().authenticated()
            )
            .cors(cors -> cors.configurationSource(apiCors))
            .csrf(csrf -> csrf.disable())
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance()
            )
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'none'; frame-ancestors 'none'"
                    )
                )
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            )
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browser(
            ServerHttpSecurity http,
            @Qualifier("browserCorsSource") CorsConfigurationSource browserCors) {

        return http
            .authorizeExchange(a -> a
                .pathMatchers("/", "/login", "/error", "/public/**")
                    .permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .cors(cors -> cors.configurationSource(browserCors))
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
                    )
                )
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

- `ServerWebExchangeMatchers.pathMatchers` selects the **chain**, while `pathMatchers` inside `authorizeExchange` decides **authorization**.
- `NoOpServerSecurityContextRepository` expresses the intent not to store `SecurityContext` in `WebSession` for the Bearer API. It does not prohibit other components from using `WebSession`.
- Reactive form login uses WebFlux's `WebSession` and `ServerSecurityContextRepository`, not `HttpSession`.
- Reactive CSRF uses `CsrfWebFilter` and `ServerCsrfTokenRepository`. For browser sessions, handle token storage/retrieval and version-specific token lifecycles properly.
- `mockJwt()` in tests does not replace wiring a real JWT decoder/issuer in production.

### 8.2. Two separate WebFlux CORS sources

```java
package com.example.security.reactive;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveCorsSources {

    @Bean("apiCorsSource")
    UrlBasedCorsConfigurationSource apiCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://spa.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setAllowCredentials(false);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean("browserCorsSource")
    UrlBasedCorsConfigurationSource browserCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://web.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(
            List.of("Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN")
        );
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", cors);
        return source;
    }
}
```

WebFlux's `UrlBasedCorsConfigurationSource` lives in `org.springframework.web.cors.reactive`; Servlet's lives in `org.springframework.web.cors`. They share a name, not interchangeability. The Servlet and Reactive examples in this lesson **must run in two independent applications**; do not register all beans in one context expecting both stacks to handle requests in parallel.

## 9. CSRF is a request-selection layer *inside a chain*

### 9.1. CSRF and authorization are distinct

An endpoint `POST /public/feedback` serving an unauthenticated form may still require a CSRF token if it lives in a browser chain with CSRF enabled. `permitAll()` does not alter CSRF requirements.

In the Bearer-only API chain, the example uses `csrf(csrf -> csrf.disable())`. If the API still accepts session cookies or browser-auto-sent credentials, that creates a vulnerability; redesign instead of blindly copying the exception. Never conclude "it's a REST API so it doesn't need CSRF."

### 9.2. Three distinct options

**Keep default CSRF on the browser chain:**

```java
http.csrf(Customizer.withDefaults());
```

**Exclude a single Servlet webhook authenticated with an independent signature:**

```java
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/webhooks/signed")
);
```

**Disable on an evaluated Bearer-only chain:**

```java
http
    .securityMatcher("/api/**")
    .csrf(csrf -> csrf.disable());
```

These are **three independent design choices**; do not stack all three sequentially in one chain. Webhooks must verify signatures/HMAC, timestamps, and replay protection; CSRF exemption does not allow arbitrary anonymous execution.

In addition to the chain matcher, there is a **CSRF request matcher**. Under default CSRF, safe HTTP methods like GET, HEAD, OPTIONS, and TRACE do not require tokens; POST/PUT/PATCH/DELETE generally do. A POST from an authenticated user can return 403 due to CSRF rather than roles.

```text
POST /orders
   |
   v
Select Browser chain
   |
   v
Is the CSRF filter installed in the chain?
   |
   v
Does the CSRF request matcher require a token?
   |
   +-- Yes: missing/invalid token -> 403
   |        valid token -> proceed to authentication/authorization
   |
   +-- No: continue to remaining steps
```

Spring Security 6+ uses deferred tokens and BREACH protection, so cookie/session SPAs need the right token-retrieval mechanism, especially after login/logout. Verify CSRF behavior for your exact version and real client rather than assuming `csrf(Customizer.withDefaults())` in source code covers everything.

## 10. Per-chain CORS: account for preflights

### 10.1. Origin and scope matrix

| Request | Chain | Origin | Expected CORS decision |
| --- | --- | --- | --- |
| OPTIONS `/api/orders` | API | `https://spa.example.com` | Evaluated against API allowlist |
| OPTIONS `/api/orders` | API | `https://web.example.com` | Not automatically permitted just because browser chain allows it |
| OPTIONS `/admin/report` | Browser | `https://web.example.com` | Evaluated against browser allowlist |
| OPTIONS `/admin/report` | Browser | `https://spa.example.com` | Does not automatically get credentialed CORS |
| GET `/public/help` without `Origin` | Browser | None | No unconditional `Access-Control-Allow-Origin` needed |

CORS is enforced by browsers; `curl`/mobile clients are not restricted by browser CORS. The server must still authenticate and authorize every sensitive request.

### 10.2. OPTIONS requests easily fall outside the intended chain

Preflights usually lack session cookies:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://spa.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Ensure CORS runs before authentication as appropriate. If a chain matches only method POST (instead of path `/api/**` across all methods), `OPTIONS` preflights can fall through to another chain and miss the API's CORS source.

Do not use `requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()` as a wholesale replacement for CORS configuration. Browsers still require matching allow-origin, allow-methods, allow-headers, and credentials policies.

### 10.3. CORS outside the chain

CORS can also be handled in Spring MVC, WebFlux routers, a global Servlet `CorsFilter`/Reactive `CorsWebFilter`, or a reverse proxy. If multiple layers emit headers, responses may contain duplicate `Access-Control-Allow-Origin` values, mis-cached responses across origins, or conflicting policies. Establish a single authoritative policy source and test over public HTTP.

When CORS responses vary by `Origin`, verify appropriate `Vary` headers so caches do not leak one origin's response to another. `allowCredentials=true` must never be combined with wildcard `*` in `Access-Control-Allow-Origin`.

## 11. Security headers, CSP, and HSTS per chain

### 11.1. CSP and header writers

Spring Security manages default security headers such as cache control, `X-Content-Type-Options: nosniff`, frame options, and HTTPS HSTS (per version/config). **CSP is not added by default by Spring Security**; the application provides its own policy.

| Response | Chain | Example CSP |
| --- | --- | --- |
| GET `/api/public/ping` | API | `default-src 'none'; frame-ancestors 'none'` |
| GET `/api/admin/report` | API | Same API CSP |
| GET `/public/help` | Browser | `default-src 'self'; object-src 'none'; frame-ancestors 'none'` |
| GET `/admin/report` | Browser | Same browser CSP |
| Asset served separately by CDN | Bypasses Spring Security app | Needs policy at CDN/edge if desired |
| Servlet URL in `web.ignoring()` | Bypasses Spring Security | Receives no Spring Security headers |

For CDN-served SPAs, CSP `connect-src` on the **HTML document** response must permit the API origin if the UI calls a cross-origin API. CSP attached to JSON API responses does not replace CSP on HTML pages served by the CDN.

### 11.2. HSTS: configured per chain, remembered per host by browsers

`Strict-Transport-Security` is added to **HTTPS responses** according to protection config. However, once remembered by a browser, HSTS applies at the **hostname level** (and optionally all subdomains), not separately to `/api/**` vs. `/admin/**`.

This creates an operational requirement: if API and browser share a hostname, avoid conflicting `max-age`/`includeSubDomains` settings across chains. You can centralize HSTS at the edge or keep policies consistent across chains; always verify over public HTTPS when TLS terminates at a proxy.

Do not enable `includeSubDomains` or `preload` casually. Missing HSTS on `http://localhost:8080` does not prove public HTTPS production lacks HSTS.

### 11.3. Headers disappearing when no chain matches

Seeing `X-Content-Type-Options` in a response does not prove authorization ran properly, since a proxy can also add headers. Conversely, if a URL lacks an expected CSP, the request may have hit a **different chain**, been excluded via `web.ignoring()`, or been served directly by a CDN. Combine request logs, role tests, and response checks to diagnose.

## 12. Sessions, login/logout, and authentication entry points

### 12.1. Stateful and stateless

In Servlet, an API chain can use `SessionCreationPolicy.STATELESS` so Spring Security does not use `HttpSession` for `SecurityContext`, while the browser chain uses `HttpSession` to retain form login. In Reactive, an API chain can use `NoOpServerSecurityContextRepository`, while the browser chain uses `WebSession`.

Do not assume `STATELESS` forbids all application code from creating sessions/cookies. Session stores, `Secure`/`HttpOnly`/`SameSite` cookies, timeouts, and session fixation also depend on container infrastructure, Spring Session, `WebSession`, and other configurations.

### 12.2. Filter-provided endpoints must belong to the matcher

Suppose a chain matches only `/secured/**` while enabling default form login at `/login`. `POST /login` may never be handled by that filter chain; the URL can 404 or route into another chain without a login filter.

Servlet example keeping the login URL inside the chain:

```java
http
    .securityMatcher("/secured/**")
    .authorizeHttpRequests(a -> a
        .requestMatchers("/secured/login").permitAll()
        .anyRequest().authenticated()
    )
    .formLogin(form -> form
        .loginPage("/secured/login")
        .loginProcessingUrl("/secured/login")
        .permitAll()
    )
    .logout(logout -> logout
        .logoutUrl("/secured/logout")
    );
```

When specifying a custom `loginPage`, the application must serve **GET `/secured/login`** via a controller/template; the form login filter still handles POST at `loginProcessingUrl`. Browser POST login/logout requests need proper CSRF tokens. Never assume filter endpoints are global across all chains.

### 12.3. Different status codes are not necessarily bugs

| Chain type | Unauthenticated request to private URL | Authenticated user lacking permission |
| --- | --- | --- |
| Resource Server Bearer | Usually 401 + Bearer challenge | Usually 403 |
| HTTP Basic | Usually 401 + Basic challenge | Usually 403 |
| Form login | Usually 302 redirect to login page | Usually 403 |

Entry points, exception handlers, and `Accept` headers can produce responses differing from examples. A test asserting "all anonymous requests return 401" will misjudge a properly working browser chain that redirects to login.

## 13. Do not confuse pipeline-wide mechanisms with per-chain config

### HTTP firewall

Servlet's `StrictHttpFirewall` typically screens malformed requests in `FilterChainProxy` before authorization matchers run. Reactive's `StrictServerWebExchangeFirewall` is the separate WebFlux equivalent. When seeing `RequestRejectedException` or a 400 from a malformed path, do not assume a role rule was enforced—the request may have been rejected before authorization.

### Method security

`@PreAuthorize` and method security only check invocations of protected methods; they do not replace CSRF, CORS, headers, sessions, or ensuring every sensitive URL enters the right HTTP chain. Use them as defense in depth, never as an excuse to leave a chain uncovered.

### Management context

Spring Boot Actuator on a dedicated management port can run in a separate application context. A fallback chain on the main application port does not automatically prove the management port is secure. Verify exposure, authentication, and network policy directly on the real management port.

### Path mapping, servlet context, and reverse proxies

Security matchers normally evaluate the URL received by the backend **after** ingress rewrites. If public `/portal/api/orders` is rewritten by a proxy to backend `/api/orders`, chain design must match the path the matcher actually sees. Spring Security 7 Servlet uses `PathPatternRequestMatcher` for string patterns and strips the context path; Security 6.x may choose MVC/Ant matchers depending on configuration. Test both public HTTP and backend integration tests.

URLs to test include `/api`, `/api/`, `/api-v2/orders`, `/admin/report/`, duplicate slashes, encoded slashes, semicolons, path traversal, and `ERROR`/`FORWARD` dispatches where applicable. Never relax the firewall to fix a bypass before knowing how proxy, container, and router interpret paths.

## 14. Testing Servlet: prove the right chain, not just HTTP status

Each test should prove two things:

1. The request enters the **right chain** based on URL and `@Order`.
2. The **right policy for that chain** takes effect: auth, CSRF, CORS, CSP, sessions.

Assume `MockMvc mvc` is wired with Spring Security filter chains and the app has controllers for `GET /api/admin/report`, `GET /admin/report`, `GET /api/public/ping`, `GET /public/help`, `POST /api/orders`, and `POST /orders`, returning HTTP 200 when valid in the test environment.

### 14.1. API and browser authorization differ

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void servletAuthorizationDependsOnSelectedChain() throws Exception {
    mvc.perform(get("/api/admin/report").with(jwt()
            .authorities(new SimpleGrantedAuthority("SCOPE_read"))))
        .andExpect(status().isForbidden());

    mvc.perform(get("/api/admin/report").with(jwt()
            .authorities(new SimpleGrantedAuthority("SCOPE_admin"))))
        .andExpect(status().isOk());

    mvc.perform(get("/admin/report").with(user("viewer").roles("USER")))
        .andExpect(status().isForbidden());

    mvc.perform(get("/admin/report").with(user("admin").roles("ADMIN")))
        .andExpect(status().isOk());

    mvc.perform(get("/api/public/ping"))
        .andExpect(status().isOk());
}
```

`jwt()` from `spring-security-test` creates a JWT context for tests; it does **not** prove the production JWT issuer, signature, audience, expiration, and decoder are correct. Add real JWT integration tests or dedicated decoder tests. If no controller exists, a 404 does not prove authorization works.

### 14.2. CSRF disabled on API chain yet enabled on browser chain

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Test
void servletBrowserRequiresCsrfWhileBearerApiDoesNot() throws Exception {
    // Bearer-only API: request without CSRF token, using a valid mock JWT.
    mvc.perform(post("/api/orders").with(jwt()))
        .andExpect(status().isOk());

    // Browser chain: authenticated user, missing CSRF token.
    mvc.perform(post("/orders").with(user("viewer")))
        .andExpect(status().isForbidden());

    mvc.perform(post("/orders")
            .with(user("viewer"))
            .with(csrf()))
        .andExpect(status().isOk());
}
```

This assumes the endpoint authorizes the fixture user and returns 200 when valid. If it returns 201/204, update the expected status; never disable CSRF just to make a test pass. Add a test with `with(csrf().useInvalidToken())` to confirm invalid tokens remain blocked.

### 14.3. CSP and CORS must distinguish chains

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

@Test
void servletResponseUsesChainSpecificCsp() throws Exception {
    mvc.perform(get("/api/public/ping"))
        .andExpect(header().string("Content-Security-Policy",
            "default-src 'none'; frame-ancestors 'none'"));

    mvc.perform(get("/public/help"))
        .andExpect(header().string("Content-Security-Policy",
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'"));
}

@Test
void servletCorsOriginDoesNotLeakAcrossChains() throws Exception {
    mvc.perform(options("/api/orders")
            .header("Origin", "https://spa.example.com")
            .header("Access-Control-Request-Method", "POST"))
        .andExpect(header().string(
            "Access-Control-Allow-Origin", "https://spa.example.com"));

    mvc.perform(options("/api/orders")
            .header("Origin", "https://web.example.com")
            .header("Access-Control-Request-Method", "POST"))
        .andExpect(header().doesNotExist("Access-Control-Allow-Origin"));
}
```

A CORS-rejected origin may return 403; the critical invariant is **never granting CORS access to a disallowed origin**. Do not force negative tests to assert a single status code when policy/exception handlers may vary. Apply `springSecurity()` when constructing `MockMvc` manually; tests invoking controllers without security filters give misleading results.

### 14.4. `/api` boundaries and matcher versions

At minimum, test:

- `/api`, `/api/`, `/api/orders`.
- `/api-v2/orders`, `/admin/report`, and `/unknown`.
- `/admin/report/`, `/ADMIN/report`.
- GET/POST/OPTIONS on the same path.
- Different public vs. backend paths after proxy rewrites.

Do not assume from `/api/**` that `/api-v2/**` is covered by the API chain. For `/api` and `/api/`, check the exact matcher and controller routing in your resolved version. A 404 because no handler matched does **not** prove the URL passed through the intended security chain.

## 15. Testing Reactive: same contract using `WebTestClient`

With `WebTestClient client` bound to `ApplicationContext` and `springSecurity()` applied, you can verify the same contract:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactiveApiAndBrowserUseDifferentPolicies() {
    client.mutateWith(mockJwt()
            .authorities(new SimpleGrantedAuthority("SCOPE_read")))
        .get().uri("/api/admin/report")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockJwt()
            .authorities(new SimpleGrantedAuthority("SCOPE_admin")))
        .get().uri("/api/admin/report")
        .exchange()
        .expectStatus().isOk();

    client.mutateWith(mockUser("viewer").roles("USER"))
        .get().uri("/admin/report")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockJwt())
        .post().uri("/api/orders")
        .exchange()
        .expectStatus().isOk();

    client.mutateWith(mockUser("viewer").roles("USER"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();

    client.mutateWith(mockUser("viewer").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().isOk();
}
```

This snippet belongs in a test with `client` declared and matching handlers wired. You can build the client as follows:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

`mockJwt()`, `mockUser()`, and `csrf()` operate inside the test context; they do not authenticate against a remote server. In production-like testing, use real tokens issued by a test issuer and test login, cookies, and CORS/HSTS over HTTPS/ingress.

### 15.1. Shared matrix between Servlet and Reactive

| Scenario | Servlet: MockMvc | Reactive: WebTestClient | Contract to prove |
| --- | --- | --- | --- |
| GET public API | `get("/api/public/ping")` | `get().uri(...)` | Anonymous reads allowed |
| GET admin API missing scope | `with(jwt().authorities(...))` | `mutateWith(mockJwt().authorities(...))` | Denied |
| GET browser admin missing role | `with(user(...).roles("USER"))` | `mutateWith(mockUser(...).roles("USER"))` | Denied |
| POST Bearer API without CSRF | `with(jwt())` | `mutateWith(mockJwt())` | Allowed per threat model |
| POST browser missing token | `with(user(...))` | `mutateWith(mockUser(...))` | 403 |
| POST browser with token | `with(csrf())` | `mutateWith(csrf())` | Passes CSRF |
| OPTIONS preflight | `options(...).header(...)` | `options().uri(...).header(...)` | Right CORS source for chain |
| Dual-chain CSP | `header().string(...)` | `expectHeader().valueEquals(...)` | Policy matches response |
| HTTPS HSTS | `secure(true)` and public HTTPS | Secure exchange / public HTTPS | HSTS consistent per host |
| Login/logout | Form filters/session | Reactive web filters/`WebSession` | URL belongs to right chain |

Do not mechanically assert identical status codes if a Bearer API returns 401 while form login redirects with 302. Verify the **security decision** and where the status originates.

## 16. Observing real HTTP through proxy and TLS

### 16.1. CORS preflight

```bash
# Use real staging endpoints you manage; URLs below are examples only.
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://spa.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: authorization,content-type"

curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://web.example.com" \
  -H "Access-Control-Request-Method: POST"
```

The first preflight must follow the API CORS allowlist; the second must not grant access to a wrong origin. With credentialed CORS, check `Access-Control-Allow-Credentials` and disallow `Access-Control-Allow-Origin: *`.

### 16.2. Headers and HTTPS

```bash
curl -i "https://api.example.com/api/public/ping"
curl -i "https://api.example.com/public/help"
```

Inspect `Content-Security-Policy` separately, `X-Content-Type-Options`, and `Strict-Transport-Security`. HSTS must be measured on **public HTTPS**, not solely on backend HTTP. CDNs/proxies can add/remove headers; if frontend HTML is served by a CDN, inspect CSP on the actual CDN/frontend URL.

Never print real session cookies/JWTs into shared reports. Use authorized test accounts/tokens. On PowerShell, call `curl.exe` if `curl` is aliased to `Invoke-WebRequest`.

## 17. Diagnosing errors caused by wrong chain scope

### Issue 1 — `/admin/**` stays accessible even though the API chain has `anyRequest().authenticated()`

**Cause:** the chain matches only `/api/**` with no fallback, or another higher-priority chain matches first with a broad `permitAll`.

**How to investigate:** list chain beans, matchers, and `@Order`; test `/admin/**` with USER and ADMIN; check the fallback covering that URL. Never assume Boot auto-generates a fallback when custom chains exist.

### Issue 2 — Browser POST stops requiring CSRF after adding a Bearer API

**Cause:** the API's `csrf.disable()` was applied to an overly broad chain, or the browser chain also disabled CSRF.

**How to investigate:** confirm `securityMatcher` and the selected chain for the POST, then test missing/invalid/valid tokens. Never disable CSRF app-wide to work around CORS issues.

### Issue 3 — OPTIONS preflight returns 401 even though POST with Bearer JWT works

**Cause:** preflights omit cookies/tokens; CORS source is not handled before authentication, a proxy blocks OPTIONS, or a method-restricted chain matcher excludes OPTIONS.

**How to investigate:** send full `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`; inspect the API CORS source, `@Order`, and ingress.

### Issue 4 — API CSP is right, but HTML pages lack CSP

**Cause:** only the API chain configures CSP, the browser chain omits it, or HTML is served by a CDN outside Spring.

**How to investigate:** inspect each response by real URL, where HTML is served, and CSP `connect-src`. Backend API CORS does not replace frontend CSP.

### Issue 5 — `GET /login` returns 404 after moving form login to the `/admin/**` chain

**Cause:** the default login endpoint lies outside the chain; filters on the admin chain do not handle `/login`.

**How to investigate:** put login URLs inside the matcher or keep form login on the fallback browser chain; if using a custom `loginPage`, serve GET HTML yourself.

### Issue 6 — Bearer API creates sessions, or browser login fails to persist

**Cause:** session/context repositories or entry points are configured on the wrong chain. Browser routes may hit the stateless chain, or the API may accidentally use a session repository.

**How to investigate:** inspect cookies, Servlet `SessionCreationPolicy` or Reactive `ServerSecurityContextRepository`, login/logout, and post-auth requests.

### Issue 7 — HSTS is present on `/admin/**` but missing on `/api/**`

**Cause:** the API chain disabled headers/HSTS, HSTS settings differ, or the backend sees requests as plain HTTP behind a proxy.

**How to investigate:** measure public HTTPS on both URLs, unify HSTS at the host or edge level, and verify trusted forwarded headers.

### Issue 8 — A URL marked `denyAll` still returns 200

**Cause:** requests never enter the chain containing `denyAll`, or a higher-priority chain matched first; or ingress rewrote the path differently from what backend expects.

**How to investigate:** verify chain selection before authorization, inspect public vs. backend URLs, and test slash/encoded variants.

### Issue 9 — Preflight for a browser origin is unexpectedly allowed on the API

**Cause:** another chain's CORS source was applied by mistake; an overly broad global CORS source exists at the proxy/controller; or responses are mis-cached by `Origin`.

**How to investigate:** compare preflights on `/api/**` and `/admin/**`, check header sources and `Vary`; never grant credentialed CORS to off-allowlist origins.

### Issue 10 — Actuator exposes sensitive endpoints when the management port differs from the app port

**Cause:** the management context/port has its own configuration; the application port's fallback chain does not protect all paths.

**How to investigate:** test the real management port directly, endpoint exposure, authentication, and network policies; never infer from security tests on the app port.

## 18. Review checklist when adding or upgrading security chains

1. **Lock versions:** record JDK, Spring Boot, Spring Framework, Spring Security, and the actual selected web stack; inspect the dependency graph rather than guessing from one declared dependency.
2. **Inventory URLs:** API, browser, admin, login/logout, webhooks, actuator, error, public, and static assets.
3. **List all chains:** `@Order`, `securityMatcher`, auth mechanisms, CSRF, CORS sources, CSP/HSTS, and session policies.
4. **Predict chain selection:** for every URL record the first chain that matches; look for unmatched URLs and broad matchers shadowing narrow ones.
5. **Verify authorization:** order rules from specific to general; test authorized, under-privileged, and anonymous users.
6. **Test unsafe HTTP methods:** distinguish missing/invalid CSRF tokens, 403 authorization, OPTIONS preflight, and JWT/cookie transmission.
7. **Check per-chain headers:** CSP, `nosniff`, and HSTS in real responses; if a CDN exists, check where headers originate.
8. **Check login/logout/sessions:** endpoints reside inside chains containing their filters; verify cookie flags, rotation, expiry, and entry points.
9. **Check URL normalization:** context path, servlet path, trailing slashes, encoded slashes, semicolons, and ingress rewrites; never loosen the firewall casually.
10. **Check management context:** if Actuator runs on a separate port, test directly on that port.
11. **Review migration notes:** Spring Security 5.x used `antMatchers`/old adapters, 6.x moved to beans/Lambda DSL and newer matchers, 7.x changed Servlet `PathPattern` matching; re-run regression tests after major upgrades.
12. **Verify over public HTTPS:** CORS, CSP, HSTS, redirects, cookies, and proxies; do not stop at mock tests.

### Sample review manifest

| Property | API chain | Browser chain |
| --- | --- | --- |
| Order | 1 | 2 |
| Chain matcher | `/api/**` | Fallback for all requests |
| Auth | JWT Resource Server | Form login |
| Anonymous/public | GET `/api/public/**` | `/public/**`, login, error |
| Sensitive role/scope | `SCOPE_admin` | `ROLE_ADMIN` |
| CSRF | Conditionally disabled: Bearer-only | Enabled |
| CORS | SPA origin, non-credentialed | Browser origin, credentialed if needed |
| CSP | API response policy | HTML/browser policy |
| HSTS | Consistent per host | Consistent per host |
| Session | Stateless security context | Session/`WebSession` |
| Login/logout | No form endpoints | `/login`, `/logout` |
| Negative tests | JWT missing scope; paths outside API | User missing role, POST missing CSRF |

## 19. Practice exercises

### Exercise 1 — Chain selection

An app has an `@Order(1)` chain matching `/api/**` and an `@Order(2)` fallback chain with no matcher. Determine which chain handles `/api/orders`, `/api/public/ping`, `/admin/report`, `/unknown`, `/login`, and `/api-v2/orders`. Why does `anyRequest().authenticated()` in the API chain fail to protect `/admin/report`?

### Exercise 2 — Fixing overly broad CSRF disablement

A team changed the API chain to `securityMatcher("/**")` while keeping `csrf.disable()`. The `@Order(2)` browser chain still enables CSRF. Explain why the browser chain may never be selected, fix the matcher, and add a test confirming browser POST without a token returns 403.

### Exercise 3 — Two CORS sources

SPA `https://spa.example.com` calls `/api/**` using Bearer JWTs. Admin UI `https://web.example.com` calls `/admin/**` using session cookies. Write two Servlet `CorsConfigurationSource` beans and wire each to its chain; test OPTIONS from allowed and disallowed origins. Repeat for WebFlux using the reactive package.

### Exercise 4 — Login endpoint in the wrong chain

Form login is declared inside a chain matching only `/secured/**`, keeping the default `/login` processing URL. Explain why `POST /login` may fail; configure `/secured/login` with a GET login page and valid CSRF.

### Exercise 5 — Servlet and Reactive sharing a contract

Build two independent apps with a JWT API and browser form login using `MockMvc` and `WebTestClient`. Write regression tests for JWT missing scope, browser missing ADMIN, missing CSRF token, disallowed CORS origin, per-chain CSP, and fallback endpoints.

### Exercise 6 — HSTS, reverse proxy, and Actuator

Public URL `https://example.com/portal/api/orders` is rewritten by ingress to backend `/api/orders`. Actuator runs on a separate management port. Determine the backend security matcher, verify HSTS over public HTTPS, and audit management-port security. Why does the app's fallback chain not automatically prove the Actuator context is safe?

## 20. Pre-merge / pre-deployment checklist

- [ ] Exact ordering and chain matchers are known for all `SecurityFilterChain`/`SecurityWebFilterChain` beans.
- [ ] A fallback chain covers URLs outside special groups, or an explicit deny policy is tested.
- [ ] No high-priority chain with a broad matcher shadows other chains.
- [ ] `securityMatcher` is clearly distinguished from `requestMatchers`/`pathMatchers` and `anyRequest`/`anyExchange`.
- [ ] Public URLs use `permitAll` when CSRF/headers are still needed; `web.ignoring` is never used unintentionally.
- [ ] CSRF is disabled only on evaluated Bearer-only APIs; browser cookie/session flows enforce valid tokens.
- [ ] CORS sources are explicit per chain; OPTIONS preflights from allowed and disallowed origins are tested.
- [ ] CSP/headers appear on the right responses; HSTS is consistent per hostname over public HTTPS.
- [ ] Sessions, login/logout URLs, auth mechanisms, and JWT decoders are tested individually.
- [ ] Tests cover boundary URLs, HTTP methods, dispatcher types, encoded paths, and ingress rewrites.
- [ ] HTTP firewall remains strict and is not relaxed just to work around 400/403 errors.
- [ ] Actuator/management port has dedicated security and exposure policies where applicable.
- [ ] A chain manifest and regression test suite run after every Spring Security/Boot upgrade.

## Official references

1. [Spring Security — Servlet Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html) — multiple chains, `securityMatcher`, fallback, `@Order`, and filter-provided endpoints.
2. [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `SecurityWebFilterChain`, ordering, and chain selection in WebFlux.
3. [Spring Security — Servlet Request Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html) and [Reactive Request Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html) — rule matchers and permission selection.
4. [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html) and [Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html) — preflights and per-chain/per-stack CORS sources.
5. [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) and [Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — CSRF tokens, request matchers, and exceptions.
6. [Spring Security — Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html) and [Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — security headers, CSP/HSTS.
7. [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html) and [Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html) — normalized paths and handling malformed requests.
8. [Spring Security — Servlet MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html), [MockMvc CSRF](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html), and [Reactive WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) — testing with real security filters.

**Self-assessment:** Why does `anyRequest().authenticated()` in a chain matching only `/api/**` fail to protect `/admin/**`? Does `csrf.disable()` on the API chain disable CSRF on the browser chain when matchers are correct? Why is a CORS origin allowed on the browser chain not automatically allowed on the API chain? And why does HSTS, despite per-chain header writers, take effect at the hostname level in browsers?
