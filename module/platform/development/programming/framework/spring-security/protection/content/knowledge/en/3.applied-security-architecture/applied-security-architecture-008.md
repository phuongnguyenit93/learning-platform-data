# Difference Between Permitting Access and Bypassing the Security Chain

> **Chapter:** Applied Security Architecture  
> **Module scope:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser defenses with Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection; applied across Servlet and Reactive WebFlux, including testing and deployment conflict diagnostics.  
> **Core scenario:** A login page, CSS file, or public API does not require logging in. Should you configure `permitAll()` or exclude the request from Spring Security? Both can make the resource reachable, yet they **differ dramatically in protection layers, inspection timing, and response behavior**.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish **"permitted by authorization"** from **"not traversing security filters"** on both Servlet and WebFlux.
2. Explain `permitAll()` in `authorizeHttpRequests`/`authorizeExchange`, Servlet `web.ignoring()`, and the case where **no security chain matches**.
3. Describe the effects on HTTP firewall, CORS, CSRF, authentication filters, authorization, headers/CSP/HSTS, sessions, and logging when changing protection scope.
4. Recognize why a `permitAll()` endpoint can still be rejected by a malformed token, missing CSRF, CORS policy, or the firewall.
5. Design public resources safely—login, CSS/JS, health/readiness, public GET APIs, OPTIONS preflights, and webhooks—without widening security exceptions unintentionally.
6. Configure `HttpSecurity`/`SecurityFilterChain` and `ServerHttpSecurity`/`SecurityWebFilterChain`, including fallbacks for URLs outside API zones.
7. Write MockMvc/WebTestClient tests proving which filters and headers actually participate, including on error responses.
8. Diagnose issues such as "401/403 even with `permitAll`," "public asset missing CSP/HSTS," and "new route outside the security chain."

## 2. Three Cases That Must Be Kept Distinct

| Mechanism | Meaning | Does the request run security filters in a chain? |
|---|---|---|
| **`permitAll()`** in authorization rules | At the authorization step, no specific authority is required to proceed. | **Yes**, if the request matched a security chain and the relevant filters are enabled. |
| **Servlet `web.ignoring()`** | Specifies matchers for which Spring Security skips the security chain's filters. | **Does not** run security filters inside the chain for ignored matchers. |
| **No chain matches** | The proxy finds no applicable `SecurityFilterChain`/`SecurityWebFilterChain`. | **Does not** run a selected chain's security filters, because no chain was selected. |

Some setups also feature a **chain with an empty filter list**; in terms of filter effect, it likewise omits the HTTP defenses of a regular security chain. However, configuration and HTTP firewall positioning outside security filters can differ from having no match or an unregistered proxy. Never collapse all three cases into "Spring Security is completely off."

**Default rule in web apps:** When a resource needs **anonymous access**, prefer letting it **traverse a security chain with `permitAll()`** instead of stripping all security filters. Bypass the chain only with a clear architectural rationale and verified compensating protections.

### 2.1. A "Public" Request Still Needs Defense

For example, `GET /assets/app.js` needs no user login, yet browsers load it into pages and may require:

- `X-Content-Type-Options: nosniff` to mitigate MIME sniffing.
- Appropriate `Content-Security-Policy` on the **HTML document** embedding the asset (and policy-appropriate headers on the asset response itself where applicable).
- `Strict-Transport-Security` when browsers receive the response over valid HTTPS, if the domain uses HSTS.
- CORS if the asset is loaded cross-origin and the server intentionally permits it.
- HTTP firewall/URL validation to reject abnormally encoded paths.
- Proper cache policies distinguishing public assets from private data.
- Logging, tracing, rate limiting, and infrastructure protections across the deployed scope.

`permitAll()` does not render those protections redundant. "No authentication required" is **not** "no HTTP protection needed."

## 3. Where Does a Request Go on Servlet?

Spring Security Servlet normally integrates through `DelegatingFilterProxy`, forwarding to `FilterChainProxy`. The proxy uses request matching to select the first matching security chain.

```mermaid
flowchart TD
    R["HTTP request"] --> H["Servlet container and external filters"]
    H --> P["DelegatingFilterProxy → FilterChainProxy"]
    P --> F{"HTTP firewall / request validation"}
    F -- "Rejected" --> Z["Rejected response"]
    F -- "Passed" --> M{"Ignored or matching chain?"}
    M -- "Ignoring" --> IG["Skips chain security filters"]
    M -- "No matching chain" --> NM["No chain filters to apply"]
    M -- "Matching chain" --> SC["SecurityFilterChain selected"]
    SC --> CF["CORS, CSRF, authentication, headers, ..."]
    CF --> AU{"AuthorizationFilter"}
    AU -- "permitAll()" --> A["Forwards to handler if earlier filters allow"]
    AU -- "Denied" --> B["403 / entry point / configured response"]
    IG --> D["Servlet / DispatcherServlet"]
    NM --> D
    A --> D
```

This diagram is a conceptual model. The Servlet container, reverse proxy, and HTTP firewall can reject requests before security filters; **Servlet `web.ignoring()` does not necessarily mean a request avoids all `FilterChainProxy`/HTTP firewall checks**, as it can be modeled as an empty chain inside the proxy. Exact behavior depends on integration and version.

### 3.1. `permitAll()` Inside a Chain

Example:

```java
@Bean
SecurityFilterChain browser(HttpSecurity http) throws Exception {
    return http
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
```

For `GET /assets/app.css`, the request enters the browser chain. If filters ahead of authorization do not block it, `permitAll()` lets it continue to the CSS handler. `HeaderWriterFilter` remains in the chain and writes security headers per policy.

For `POST /login`, the login URL is allowed by authorization, yet **browser CSRF protection still applies per configuration**. The login form must receive and submit a valid CSRF token for token-requiring requests. Do not use `permitAll()` to bypass CSRF.

### 3.2. `web.ignoring()` on Servlet

An alternative configuration:

```java
@Bean
WebSecurityCustomizer webSecurityCustomizer() {
    return web -> web.ignoring()
        .requestMatchers("/assets/**");
}
```

Imports:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
```

For URLs matching the ignore matcher, security filters such as `HeaderWriterFilter`, `CsrfFilter`, authentication filters, and `AuthorizationFilter` **do not run in a security chain** for that request.

Do not infer that every infrastructure layer is disabled: reverse proxies, the Servlet container, global non-Spring-Security Servlet filters, and parts of the proxy/firewall can still engage. However, **protections provided by the chain's security filters are no longer guaranteed**.

**Practical consequence:** Using `web.ignoring()` on static files "for performance" is rarely necessary just to let anonymous users fetch assets. `permitAll()` retains header writing and other filters while avoiding requiring an authenticated user at authorization.

### 3.3. No Chain Matches

Suppose an application defines only:

```java
@Bean
SecurityFilterChain api(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

A `GET /profile` request **does not match `/api/**`**. If no other chain or compensating protection exists, Spring Security's chain filters do not apply to this URL. The handler can serve the resource without HTTP authentication, headers, or CSRF.

**Key takeaway:** Once an application defines its own security chain bean, never assume Spring Boot still creates an automatic fallback for all other URLs. Check the actual chain beans built in the application context.

## 4. WebFlux: Different API, Same Security Boundaries

WebFlux uses `WebFilterChainProxy` to coordinate `SecurityWebFilterChain` beans. Filters inside a chain are `WebFilter` implementations operating on `ServerWebExchange` and returning `Mono<Void>`. Configuration uses `ServerHttpSecurity`, not Servlet's `WebSecurityCustomizer`.

| Task | Servlet | Reactive WebFlux |
|---|---|---|
| Select security chain | `FilterChainProxy` | `WebFilterChainProxy` |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Builder | `HttpSecurity` | `ServerHttpSecurity` |
| Authorization DSL | `authorizeHttpRequests` | `authorizeExchange` |
| Allow anonymous | `requestMatchers(...).permitAll()` | `pathMatchers(...).permitAll()` |
| Skip security filters | `web.ignoring()` or no matching chain | No matching chain, or corresponding exclusion config |
| Security headers | `HeaderWriterFilter` | `HttpHeaderWriterWebFilter` |
| CSRF | `CsrfFilter` | `CsrfWebFilter` |
| CORS | `CorsFilter` | `CorsWebFilter` |
| Session | `HttpSession` | `WebSession` |
| Security context | `SecurityContextHolder` per Servlet strategy | `ReactiveSecurityContextHolder` via Reactor Context |

Example WebFlux browser chain:

```java
@Bean
SecurityWebFilterChain browser(ServerHttpSecurity http) {
    return http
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
```

For `GET /assets/app.css`, the request enters the chain; `permitAll()` requires no principal, while `HttpHeaderWriterWebFilter` and other configured WebFilters still execute.

If a WebFlux app defines only an `/api/**` chain without a fallback, non-API URLs receive none of that chain's security WebFilters. **Do not try to use Servlet `WebSecurityCustomizer` on `ServerHttpSecurity`**; configure reactive matchers and chains properly.

## 5. Distinguishing Control Layers: What Still Runs with `permitAll`?

A Spring Security configuration has multiple layers, not just authorization.

| Layer | With `permitAll()` in chain | When bypassing chain security filters |
|---|---|---|
| **HTTP firewall** | Proxy/firewall can inspect before chain selection | Still depends on whether request traverses the proxy and config; **not skipped by default** |
| **Security headers** | Header writer in chain can write per policy | Chain header writer does not run |
| **CORS filter** | Can still inspect Origin and answer preflight/rejections early | Chain CORS filter does not run; another CORS layer may act if configured |
| **CSRF filter** | On unsafe methods, can still demand a token | Chain CSRF filter does not run |
| **Authentication filter** | If credentials are sent, filter can validate them; malformed Bearer may be rejected | Chain authentication filter does not run |
| **Authorization filter** | `permitAll()` permits at the authorization step | Chain authorization filter does not run |
| **Session/security context filters** | Remain in chain if configured; session read/write depends on filter and policy | Those filters do not run; other handlers might still use sessions |
| **Spring Security exception handling** | Translates auth/authz errors into appropriate responses | Chain entry point / access denied handler does not apply |
| **Custom filter added to chain** | Still runs at its filter slot | Does not run if request is outside the chain |
| **Logging/tracing outside Spring Security** | Depends on global filters/loggers | Can still run; does not automatically vanish |

Do not infer from the table that every chain contains all filters. `httpBasic()`, `formLogin()`, OAuth2 Resource Server, CSRF, CORS, and headers are toggled by configuration. "`permitAll` keeps filters" means **filters already in the chain remain on the request path**, not that it activates unconfigured features.

### 5.1. Does `permitAll()` Create a Session on Its Own?

No. `permitAll()` is an authorization rule, not an instruction to create an `HttpSession` or `WebSession`. In modern Spring Security versions, `permitAll` authorization may avoid accessing `Authentication` altogether to make its decision, reducing session lookups for the security context.

However, other filters, handlers, or framework components can still create sessions/cookies for their own purposes. **Never argue "it uses `permitAll`, so a session is definitely created,"** nor "it bypasses the chain, so no session can exist."

### 5.2. `permitAll()` Does Not Mean "Unauthenticated Always Returns HTTP 200"

Returning 200 requires a matching controller/handler and business success. A public URL can return:

- **200** when the handler returns content successfully.
- **404** when no handler/resource exists, even though authorization permitted it.
- **400** from request validation, firewall, or container.
- **403** from CSRF, CORS, or business rules.
- **401** from an authentication filter rejecting an invalid token.
- **302** from a filter/handler intentionally redirecting.
- **5xx** from application or infrastructure failures.

Never use a 200 status alone to prove which chain was selected. Inspect **security headers, filter logs, response origin, and negative tests**.

## 6. Most Confusing Case: Public API Still Returning 401

Suppose an API chain permits public catalog reads:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/api/catalog/**")
        .permitAll()
    .anyRequest().authenticated())
.oauth2ResourceServer(oauth2 -> oauth2
    .jwt(Customizer.withDefaults()))
```

Two requests:

```http
GET /api/catalog/items HTTP/1.1
Host: api.example.com
```

and:

```http
GET /api/catalog/items HTTP/1.1
Host: api.example.com
Authorization: Bearer invalid-token
```

The first request carries no credentials; public authorization lets it reach the handler.

The second request carries an invalid Bearer token; `BearerTokenAuthenticationFilter` (Servlet) or its reactive Bearer counterpart (WebFlux) can reject it **before authorization evaluates `permitAll()`**.

This does not contradict `permitAll`: **being allowed without authentication** differs from **skipping validation of credentials that the client chose to send**.

### 6.1. How to Handle This Properly

- If the endpoint is genuinely public, clients do not need to attach tokens.
- If an app intentionally wants to skip Bearer authentication for a specific URL group, that is an **architectural decision** about authentication filters/chains, not merely `permitAll`. Evaluate the impact on headers, firewall, CORS, sessions, and responses.
- Never silently accept a malformed Bearer token by disabling authentication across the entire API.
- Test both **public requests without a token** and **public requests with a bad token** according to your intended policy.

## 7. CSRF: Why Doesn't `permitAll` Let Public POSTs Through?

In browsers using session cookies, attackers can exploit automatic cookie attachment when triggering state-changing requests. `CsrfFilter` (Servlet) or `CsrfWebFilter` (WebFlux) protects unsafe methods according to its matcher.

For instance, a signup endpoint accepts `POST /signup` **without requiring login**. Even when marked `permitAll()`, CSRF still demands a token if the browser chain has CSRF enabled. With form login, `POST /login` also normally requires a token per policy.

```mermaid
sequenceDiagram
    actor Browser
    participant Chain as Browser SecurityFilterChain
    participant Csrf as CsrfFilter / CsrfWebFilter
    participant Auth as Authentication/Authorization
    participant Handler as POST /signup
    Browser->>Chain: POST /signup without CSRF token
    Chain->>Csrf: Request enters chain
    Csrf-->>Browser: 403
    Note over Auth,Handler: Never reaches permitAll or handler
```

**Do not fix this wrongly by bypassing the entire chain for `POST /signup`.** When a CSRF exception is truly needed for a specific server-to-server endpoint, scope the exception strictly to that endpoint and pair it with proper authentication (such as webhook signatures). For browser forms, generate and submit a valid CSRF token.

### 7.1. Token Inside Forms

```html
<form method="post" action="/signup">
  <input type="email" name="email">
  <input type="hidden" name="_csrf" value="SERVER_ISSUED_TOKEN">
  <button type="submit">Sign up</button>
</form>
```

Token values must come from Spring Security's repository/request token—**never hard-coded**. In WebFlux, the CSRF token may be exposed via a reactive publisher and must be subscribed/rendered according to the view/handler lifecycle.

### 7.2. A Stateless Bearer API May Skip CSRF, Not Because of `permitAll`

A REST API authenticating strictly via client-attached Bearer tokens in the `Authorization` header—without trusting cookies or browser auto-credentials—may disable CSRF under a verified threat model.

The reason is **how credentials are transported**, not because the endpoint is `permitAll` or returns JSON.

If an API also accepts session cookies, browser-cached Basic auth, or other auto-sent credentials for state changes, CSRF protection may still be mandatory.

## 8. CORS: Preflight Needs the Filter, Not Security Bypass

Browsers typically send an OPTIONS preflight before a cross-origin request carrying an `Authorization` header:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Preflights normally **omit the Bearer token or cookie of the main request**. When a CORS filter is properly configured and runs early in the API chain, it answers the preflight without requiring authentication.

Never solve a 401 preflight by putting all OPTIONS requests in `web.ignoring()`, as that removes the **very CORS filter** the browser relies on and drops other HTTP defenses. Setting `permitAll()` on all OPTIONS also does not replace declaring allowed origins, methods, and headers.

### 8.1. CORS and Authorization Are Separate Questions

- **CORS:** Is this browser origin allowed to execute/read cross-origin requests per the allowlist?
- **CSRF:** Does a state-changing request carry valid anti-forgery proof when browsers attach credentials automatically?
- **Authentication:** Who is calling, and are their credentials valid?
- **Authorization:** Does that principal have permission to perform the action?

An allowed preflight **grants no business permissions**. The subsequent real POST still needs a JWT and appropriate scope/role. Furthermore, a simple form POST can perform CSRF without triggering preflight; CORS never replaces CSRF.

### 8.2. Consequence of Bypassing the Chain

If Servlet uses `web.ignoring().requestMatchers("/api/**")` to let preflights pass, Spring Security's CORS filter in the API chain does not run for the entire prefix. The browser sees responses lacking `Access-Control-Allow-Origin` and still blocks the request—and real requests lose chain authentication and authorization too.

In WebFlux, if no `SecurityWebFilterChain` matches `/api/**`, the chain's `CorsWebFilter` never executes. A separate global WebFlux CORS filter or gateway might still respond if configured, but never assume it does by default.

## 9. Security Headers, CSP, HSTS: The First Things Lost When Bypassing

The security header writer is `HeaderWriterFilter` on Servlet and `HttpHeaderWriterWebFilter` on WebFlux. These writers set headers **before the HTTP response commits** whenever a request passes through a chain containing them.

Example protected HTML response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

When `GET /login` uses `permitAll`, the response still receives security headers from the browser chain. If the login URL is placed in `web.ignoring` or falls outside any chain, the chain's header writers do not run.

**Note:** Not every Spring Security configuration sets CSP by default; CSP requires an explicit application policy. Browsers record HSTS only over valid HTTPS responses, not merely because a mock request has `secure=true` in a unit test.

### 9.1. Which Document Enforces CSP?

Browsers apply CSP primarily from the **HTML document** receiving the header. If a public CSS/JS file is ignored while the **main HTML document** carries an appropriate CSP, the document's CSP still restricts which assets may load. Therefore, avoid claiming "ignoring CSS disables CSP for the whole page."

What is accurate is: **ignored responses do not receive headers from Spring Security's header writer**. Real impact depends on the resource type, embedding document, browser, and headers added by CDNs/proxies.

For `/login` or `/error` pages returning HTML, losing CSP on the document itself can be far more serious than missing CSP on a JSON API response. Always inspect the **final response**, not just configuration code.

### 9.2. HSTS Is Affected at Two Different Layers

- **Chain scope:** URLs that skip the header writer may not receive HSTS from Spring Security.
- **Transport:** Browsers accept HSTS only over trusted HTTPS. TLS termination at a reverse proxy can cause the backend to perceive requests as HTTP; handle trusted forwarded schemes or configure HSTS at the edge.

If a reverse proxy injects HSTS on every HTTPS response, an app-ignored URL **may still carry HSTS at the edge**. Never cite the presence of HSTS alone as proof that the Spring Security chain executed.

### 9.3. HTTP Error Responses and Headers

With `permitAll` inside a chain, responses such as CSRF 403 or malformed-token 401 can still receive security headers if the header writer ran before commit. Responses generated by a gateway/container/firewall **before the chain** may lack application headers.

Therefore test 200, 302, 401, 403, 404, OPTIONS, and live HTTPS responses—never test only the happy path.

## 10. Complete Servlet Example: Bearer API and Public Browser Pages

Scenario: a single Spring MVC app serves a JWT API under `/api/**` and form-login/session browser pages elsewhere. The public API `GET /api/catalog/**` needs no credentials; public browser routes `/login`, `/assets/**`, and `/help` need security headers.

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
public class ServletPublicAccessSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .cors(cors -> cors.configurationSource(apiCors()))
            // Appropriate only when the API does not use browser auto-sent credentials.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/catalog/**")
                    .permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .headers(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        return http
            // Fallback: includes public browser URLs.
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**", "/help")
                    .permitAll()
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

**Observable properties:**

1. `GET /api/catalog/items` enters the API chain and is public at authorization. Default API chain security headers can still be written.
2. `GET /help` enters the browser fallback with `permitAll`; HTML CSP is applied as the response traverses the chain.
3. `POST /profile` while logged in without a CSRF token typically returns 403.
4. `GET /api/orders` without a token enters the API chain and typically receives Bearer 401, **not** a login redirect.
5. `GET /admin/reports` with role USER typically returns 403.
6. `GET /new-page`, even as a newly added route, enters the browser fallback and requires authentication instead of sitting outside Spring Security.

**Prerequisites:** Requires Spring Security, OAuth2 Resource Server/JWT dependencies, JWT decoder/issuer configuration, and matching user stores/handlers. The sample does not generate JWTs, user databases, or controllers.

### 10.1. A Seemingly Harmless Configuration Bug That Is Unsafe

If you add this snippet to the Servlet app above:

```java
@Bean
WebSecurityCustomizer ignoreStatic() {
    return web -> web.ignoring()
        .requestMatchers("/assets/**", "/help");
}
```

Requests to `/assets/**` and `/help` now **skip Spring Security chain filters**, even though the browser chain lists `permitAll()` and CSP. A `permitAll()` rule **cannot pull an ignored request back into the chain**.

Verify with `MockMvc` in an isolated test configuration or via live responses; if a CDN or global filter adds headers separately, do not judge chain coverage from a single layer's headers. Pick **one** strategy per route and test intentionally.

### 10.2. Does a Public Endpoint Need CSRF If It Only Uses GET?

GET, HEAD, TRACE, and OPTIONS are treated as safe by default CSRF matchers; public GETs do not require a CSRF token under standard policies. However, servers **must never use GET for state changes** just to avoid CSRF. A public POST through the browser chain can still require CSRF even without authentication.

## 11. WebFlux Example: `permitAll` Keeps WebFilters in the Chain

Equivalent configuration on the reactive stack:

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
public class ReactivePublicAccessSecurity {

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
                .pathMatchers(HttpMethod.GET, "/api/catalog/**")
                    .permitAll()
                .anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .headers(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browser(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**", "/help")
                    .permitAll()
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

Differences from Servlet:

- WebFlux `CorsConfigurationSource` and `UrlBasedCorsConfigurationSource` live in `org.springframework.web.cors.reactive`, not the Servlet package.
- `ServerHttpSecurity` builds `SecurityWebFilterChain` instances containing reactive WebFilters; `WebFilterChainProxy` evaluates matchers per exchange.
- `NoOpServerSecurityContextRepository` stops Spring Security from reading/saving context via `WebSession` in the API chain; it **does not** bar every other component from using `WebSession`.
- Authentication/Authorization run inside Reactor Context; reactive handlers should use `ReactiveSecurityContextHolder`/reactive principals rather than Servlet's ThreadLocal.
- Never apply Servlet's `WebSecurityCustomizer` to "ignore WebFlux"; for public routes, use `permitAll` in the right chain and retain a fallback.

### 11.1. When No WebFlux Chain Matches

If only an API chain is declared:

```java
.securityMatcher(
    ServerWebExchangeMatchers.pathMatchers("/api/**"))
```

with **no fallback chain**, `GET /help` flows through the WebFlux pipeline outside the API chain's security WebFilters. Global WebFilters or gateways might still execute, yet the Spring Security API chain provides no CSP/CSRF/authentication for that URL.

Add a browser fallback or a restrictive fallback as needed—do not attempt to fix it with `anyExchange().permitAll()` inside an **API chain that doesn't match `/help`**.

## 12. Testing Servlet with MockMvc: Proving Filters Still Run

A quality test does more than assert `200`. Assert Spring Security-added headers, unauthenticated paths, CSRF, and authorization rules.

Assume the Servlet app uses the configuration from section 10 with fixtures:

| Endpoint | Expected handler response |
|---|---|
| `GET /help` | 200 + HTML |
| `GET /assets/app.css` | 200 + CSS |
| `GET /api/catalog/items` | 200 + JSON |
| `POST /profile` | 204 when logged in with valid CSRF |
| `GET /admin/reports` | 200 with role ADMIN |

Demo routes can be defined in the test app. Sample tests:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ServletPermitAllVsIgnoreTest {

    @Autowired
    MockMvc mvc;

    @Test
    void publicHtmlGetsCspFromBrowserChain()
            throws Exception {
        mvc.perform(get("/help"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Content-Security-Policy",
                "default-src 'self'; object-src 'none'; " +
                "base-uri 'self'; frame-ancestors 'none'"));
    }

    @Test
    void publicCssStillGetsSecurityHeaders()
            throws Exception {
        mvc.perform(get("/assets/app.css"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void anonymousApiCatalogIsPublicButStillProtected()
            throws Exception {
        mvc.perform(get("/api/catalog/items"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void browserPostWithoutCsrfCanFailDespitePermitAll()
            throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void browserPostWithCsrfCanReachHandler()
            throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void privateApiWithoutTokenIs401()
            throws Exception {
        mvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void loggedInUserWithoutAdminRoleIsForbidden()
            throws Exception {
        mvc.perform(get("/admin/reports")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void csrf403StillHasBrowserCsp()
            throws Exception {
        mvc.perform(post("/profile")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden())
            .andExpect(header().exists("Content-Security-Policy"));
    }
}
```

Key static imports:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

Plus `org.junit.jupiter.api.Test`, `org.springframework.beans.factory.annotation.Autowired`, `org.springframework.boot.test.context.SpringBootTest`, `org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc`, and `org.springframework.test.web.servlet.MockMvc`.

**Prerequisites:** `spring-security-test`, Spring MVC Test, demo handlers, and a compatible JWT decoder must exist for the context to boot and 200 tests to pass. `with(user(...))` mocks authentication; it does not test real login, session cookies, or session fixation.

### 12.1. Testing the Difference When `web.ignoring` Is Configured

In a **separate** test context with `WebSecurityCustomizer` ignoring `/assets/**`, inspect the actual response:

```java
@Test
void ignoredAssetHasNoSpringSecurityNosniffInIsolatedSetup()
        throws Exception {
    mvc.perform(get("/assets/app.css"))
        .andExpect(status().isOk())
        .andExpect(header().doesNotExist("X-Content-Type-Options"));
}
```

**Do not run this test inside the `permitAll` config above**: it assumes `web.ignoring("/assets/**")` is active in isolation and no other filter/proxy/server emits `nosniff`. If another server layer writes that header, inspect logs/filter registrations to prove **Spring Security's header writer did not run** rather than insisting the header must be absent in every environment.

A test **comparing both configs** must use the exact same controller and request, varying only `permitAll` vs. ignore. The expected difference is **filter coverage**, not necessarily HTTP status.

### 12.2. Testing a Public API with an Invalid Token

Against a real Resource Server, send `GET /api/catalog/items` with `Authorization: Bearer invalid-token` and a JWT decoder configured to reject it. Expect 401 from the authentication filter.

Never use `with(jwt())` for bad-token tests: that helper supplies a mock authentication without verifying JWT signatures. Use a proper decoder test/integration setup to verify authentication failure.

## 13. Testing WebFlux with WebTestClient

On WebFlux, bind `WebTestClient` to the application context and apply `springSecurity()` from Spring Security Test.

```java
@SpringBootTest
class ReactivePermitAllVsNoChainTest {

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
    void publicBrowserHtmlStillHasCsp() {
        client.get().uri("/help")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "Content-Security-Policy",
                "default-src 'self'; object-src 'none'; " +
                "base-uri 'self'; frame-ancestors 'none'");
    }

    @Test
    void publicApiCatalogStillHasNosniff() {
        client.get().uri("/api/catalog/items")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }

    @Test
    void csrfStillAppliesOnBrowserPost() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .post().uri("/profile")
            .exchange()
            .expectStatus().isForbidden()
            .expectHeader().exists("Content-Security-Policy");
    }

    @Test
    void addingCsrfTokenAllowsBrowserPostToProceed() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .mutateWith(csrf())
            .post().uri("/profile")
            .exchange()
            .expectStatus().isNoContent();
    }

    @Test
    void apiPrivateWithoutJwtReturns401() {
        client.get().uri("/api/orders")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void browserPrivateRedirectsAnonymous() {
        client.get().uri("/profile")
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
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.*;
```

Requires WebFlux Test, Spring Security Test, demo handlers, and a matching `ReactiveJwtDecoder` bean. `mockUser()` supplies a test principal only and does not verify real session cookies.

### 13.1. Testing "No Matching Chain" on WebFlux

In another test application context having only the `/api/**` security chain and **no fallback**, define a `GET /help` handler returning 200. In an environment without another global writer, assert the response lacks the browser chain's CSP (since no browser chain exists).

This is a **coverage** test; if a gateway/server/global WebFilter adds CSP, the header may still show up. What you need to prove is that *no chain security WebFilter applied*, not assume every security layer vanished.

### 13.2. Seeing 403 Does Not Automatically Identify the Cause

`POST /profile` returning 403 can come from CSRF, a missing role, or business handler logic. To prove CSRF caused it, compare requests with and without `csrf()` under the same authentication context.

Similarly, to test admin authorization, use a GET request unaffected by CSRF, or supply a valid CSRF token before checking the role rule. Identical status codes do not imply identical failing filters.

## 14. Common Public Resources and Appropriate Policies

| Resource | Suggested authorization | Bypass entire chain? | Reason |
|---|---|---|---|
| **`/login` page (HTML)** | `permitAll` | Usually **no** | Login page needs CSP, frame protection, HSTS, CSRF on form POST |
| **`/assets/**` CSS/JS/fonts** | `permitAll` | Usually no | Retains security headers; configure separate static caching policy |
| **`/help` page** | `permitAll` | Usually no | HTML content still needs browser protections |
| **`GET /api/catalog/**`** | `permitAll` in API chain | Usually no | Retains CORS/headers and authentication checks if tokens are sent |
| **`GET /actuator/health`** | Policy-dependent; minimal health may be public | Only when context/port is explicitly verified | Avoid exposing sensitive Actuator endpoints; management context may be separate |
| **CORS preflight OPTIONS** | Let CORS filter handle early; no Bearer on preflight | **Not by default** | Bypassing can remove the CORS filter itself |
| **Server-to-server webhook** | Explicit signature auth and authorization | Not merely to skip CSRF | Scope CSRF exemption tightly to webhook; still verify signatures/replay |
| **Error `/error`** | Explicit policy per dispatcher/error handler | Not by default | HTML error pages may need headers; avoid overly strict rules hiding root errors |
| **Public upload** | Rules per business and threat model | Exercise caution | Validate file size/type, CSRF if cookies used, rate limits, antivirus where needed |

These guidelines are architectural hints, not claims that "every public endpoint is safe." Analyze credential types, state mutations, and which HTTP layer actually serves each resource.

### 14.1. Static Assets and Caching

Security headers and caching policies do not always mean "forbid caching every CSS/JS file." Spring Security's default cache-control helps prevent sensitive data leaks, while content-hashed static assets can benefit from long-term caching when appropriate.

Set explicit caching rules on asset handlers/CDNs and verify private HTML pages are never cached by mistake. **Never bypass the security chain just to enable caching**; tune caching headers per resource type instead.

### 14.2. Health Endpoints and Management Contexts

`/actuator/health` may be public for readiness/liveness probes, whereas `/actuator/env` and admin endpoints can be sensitive. If Actuator runs on a separate management port or application context, the main app's security chain **does not necessarily protect that port**.

Verify actual ports, contexts, matchers, network exposure, and endpoint authorization. Never apply `web.ignoring("/actuator/**")` across the board just to make health checks pass.

## 15. Fallback Chains and Unprotected URL Regions

A dangerous mistake is defining specialized API chains while forgetting a fallback.

```mermaid
flowchart TD
    R["GET /new-page"] --> P["FilterChainProxy / WebFilterChainProxy"]
    P --> M{"Only /api/** chain exists?"}
    M -- "No match" --> U["No chain security filters"]
    P --> F{"Browser/restrictive fallback exists?"}
    F -- "Yes" --> S["Select fallback"]
    S --> AU["Authentication / Authorization / CSRF / chain headers"]
    U --> H["Handler receives request unless other defenses block"]
    AU --> H
```

Adopt an explicit fallback strategy:

- **Browser + API apps:** browser fallback requiring `anyRequest().authenticated()`, explicitly opening public URLs with `permitAll()`.
- **API-only services:** fallback using `denyAll()` or an API-appropriate error response rather than defaulting to HTML login redirects.
- **Multiple application contexts/ports:** evaluate security for every entry point individually; never assume one fallback covers all ports.

Example blocking Servlet fallback for API-only services:

```java
@Bean
@Order(99)
SecurityFilterChain denyUnmatchedPaths(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll())
        .build();
}
```

This snippet **does not replace filters or CSRF/CORS/session policies needed by other chains**. With CSRF enabled on a `denyAll` fallback, unsafe requests may hit CSRF 403 before the deny rule; tests should confirm the route never reaches a handler rather than relying on the specific 403 reason. Tailor fallbacks to the real system—do not paste this into a browser app if login/assets must work.

## 16. When Can Bypassing a Chain Be an Intentional Choice?

Bypassing a chain is not always wrong. It can appear in architectures where **another layer clearly owns** isolated resources—such as static assets served entirely by a CDN or reverse proxy without hitting the application. Even then, **app-level `web.ignoring` is usually unnecessary** because those requests never reach the backend.

If you still plan an app-level exclusion, answer:

1. Can this resource contain HTML, JavaScript, user data, or trigger state changes?
2. Where will mandatory headers be written: security chain, global Servlet filter/`WebFilter`, reverse proxy, or CDN?
3. Does a browser need CORS to read this resource, and which layer handles preflight?
4. Do any requests send cookies or authentication headers to this URL?
5. Is the excluded path too broad, potentially capturing new routes or future sensitive endpoints?
6. Are HTTP firewall, URL normalization, logging, and metrics preserved along the real path?
7. Do tests prove final responses and negative cases behind the gateway and HTTPS?

**If you cannot confidently confirm these, `permitAll` inside a properly configured chain is usually safer and easier to operate.**

## 17. Symptoms and Layer-by-Layer Diagnostics

| Symptom | Hypothesis | Verification |
|---|---|---|
| `/login` is public yet POST returns 403 | CSRF requires a token, not authorization | Check CSRF repository, form token, and method |
| `/api/catalog` is public yet returns 401 when token sent | Malformed Bearer token rejected by authentication filter | Compare tokenless request vs. invalid-token request |
| Asset returns 200 yet lacks CSP/nosniff | `web.ignoring`, unmatched chain, or proxy overwrite | Inspect selected filter chain and backend/edge headers |
| Asset returns 404 yet carries security headers | `permitAll` succeeded; handler found no resource | Fix mapping/file; never change authorization to "fix 404" |
| OPTIONS preflight returns 401 | CORS filter didn't run early or wrong chain | Check CORS source, API matcher, Origin/method/headers |
| Browser CSRF 403 vanishes after ignoring URL | Security chain bypassed, not properly secured | Restore chain and fix token/exemption accurately |
| API returns 302 login redirect | Browser fallback caught request ahead of API chain | Check `@Order` and `securityMatcher("/api/**")` |
| Public API lacks HSTS on HTTPS | Chain bypassed, wrong proxy scheme, or edge rewrite | Test live HTTPS, trusted forwarded headers, and policy |
| `/new-page` unexpectedly accessible anonymously | Missing fallback or overly broad public rule | Inventory routes and add negative tests |
| WebFlux `ReactiveSecurityContextHolder` empty | Handler bypassed auth chain or context lost | Check matchers, publisher context, and subscriptions |
| Gateway 403 response lacks CSP | Gateway responded before Spring Security | Inspect gateway/backend access logs; configure edge |
| Headers remain even on ignored URL | Proxy/global filter added headers independently | Identify header owner; never infer chain from one header |

### 17.1. Tracing the Security Chain

In a controlled development environment:

```properties
# Servlet
logging.level.org.springframework.security.web.FilterChainProxy=TRACE

# WebFlux
logging.level.org.springframework.security.web.server=TRACE

# Enable broadly only when truly needed:
logging.level.org.springframework.security=DEBUG
```

Exact logger names and verbosity vary by version. Do not leave TRACE enabled long-term in production, and avoid logging Bearer tokens, session cookies, and CSRF tokens. Correlate request IDs across gateway, backend, and handler to see **which layer emitted the response**.

### 17.2. Diagnostic Question Sequence

1. With which exact path, method, Origin, and credentials did the request reach the backend?
2. Did `FilterChainProxy`/`WebFilterChainProxy` receive it, or did a gateway/server block it first?
3. Was the request **ignored**, **unmatched by any chain**, or routed into a specific chain?
4. If routed into a chain, which filter produced the response: CORS, CSRF, authentication, authorization, or controller?
5. Which layer wrote headers/CSP/HSTS, and did they survive reverse proxies and TLS?
6. Which negative test would fail if someone accidentally removed the security chain for that route?

**Never "fix" errors by turning everything into `permitAll`**, nor by using `web.ignoring` to silence 403s. Preserve security boundaries and fix the exact layer causing the issue.

## 18. Practice Exercises

### Exercise 1 — Three Paths, One URL

For `GET /help`, test three configurations in separate test contexts:

1. Browser security chain matches the URL and uses `permitAll()`.
2. Servlet `web.ignoring("/help")`.
3. No security chain matches `/help`.

**Task:** Compare handler output, `X-Content-Type-Options`, CSP, and security filter logs. Explain why all three can return 200 while having different coverage. Never use CDN-injected headers as proof of chain execution.

### Exercise 2 — Public Login Does Not Mean Skipping CSRF

Configure session-based form login. `GET /login` uses `permitAll` and carries CSP; `POST /login` without a CSRF token returns 403. Supply the server-issued CSRF token in the form and verify login works. Explain why putting `/login` in `web.ignoring` to make POST "work" is unsafe.

### Exercise 3 — Public API Meets Invalid Bearer Token

Create `GET /api/catalog/items` with `permitAll` in a Resource Server API chain. Send requests with no token and with a malformed Bearer token. Predict typical 200/401 outcomes and inspect authentication logs. If you wanted different behavior, propose a specific authentication design adjustment rather than excluding the whole security chain.

### Exercise 4 — CORS Preflight and Ignoring OPTIONS

A browser sends OPTIONS `/api/orders` from an allowed origin requesting the `Authorization` header. Try removing all OPTIONS from the security chain. Check whether Spring Security still writes CORS headers. Restore the chain and configure the CORS source properly so preflight executes before auth.

### Exercise 5 — Headers on Error Responses

Send `POST /profile` as an authenticated user without CSRF; assert 403 and CSP from the browser chain. Then send an abnormal URL rejected by the server/firewall/gateway; compare headers. Identify the layer creating each response and explain why one response can skip the header writer.

### Exercise 6 — WebFlux and No-Match

Configure only an `/api/**` reactive chain, add a functional route `GET /help`, and check coverage. Add a WebFlux fallback with `pathMatchers("/help").permitAll()` and `anyExchange().authenticated()`, confirming CSP appears and new routes outside `/help` are not public.

### Exercise 7 — Audit a Real Application

Build a table covering `/login`, `/assets/**`, `/api/public/**`, `/api/private/**`, `/actuator/health`, `/actuator/env`, `/error`, and newly added routes:

| Column | Question |
|---|---|
| Client | Browser, mobile, service-to-service, or monitoring? |
| Credential | Auto-sent cookie, explicit Bearer, Basic, mTLS, or none? |
| Chain | Which chain matches the URL, and at what `@Order`? |
| Authorization | `permitAll`, `authenticated`, role/scope, or `denyAll`? |
| HTTP protection | CSRF, CORS, headers, CSP/HSTS, session/cookie, firewall |
| Tests | Positive cases, negative cases, preflights, and final responses |

From this table, identify every URL covered by `web.ignoring` or matching no chain, and justify why it is allowed or replace it with `permitAll`/a fallback.

## 19. Self-Check Questions

**1. Does `permitAll()` stop authentication filters from running?**  
No. It permits at authorization; authentication filters present in the chain can still inspect credentials.

**2. Can a public endpoint return 401 when a client sends an invalid token?**  
Yes. An authentication filter can reject the invalid token before `permitAll()` authorization runs.

**3. Does `permitAll()` disable CSRF on POSTs?**  
No. CSRF is a separate filter that can reject requests before authorization.

**4. What does Servlet `web.ignoring()` do?**  
Excludes matching requests from the Spring Security chain's security filters; it does not guarantee bypassing gateways, containers, or every firewall check.

**5. Does bypassing a chain remove HSTS added by a reverse proxy?**  
Not necessarily. It removes HSTS from the chain's header writer; the edge/proxy may still emit its own header.

**6. How do you preserve security headers on public static assets?**  
Typically use `requestMatchers("/assets/**").permitAll()` inside a chain with a header writer instead of ignoring them completely.

**7. Does WebFlux have Servlet's `WebSecurityCustomizer` to ignore resources?**  
No—do not apply that Servlet API to WebFlux; configure reactive `SecurityWebFilterChain`/matchers for your intended scope.

**8. Does `anyRequest().permitAll()` inside an API chain with `securityMatcher("/api/**")` make `/help` public?**  
No. `/help` never enters the API chain, so authorization rules inside that chain do not apply to it.

**9. Why isn't a 200 test enough to prove `permitAll` differs from ignoring?**  
Because both can let the handler return 200; you must check filter coverage, headers, CSRF/CORS, and negative cases.

**10. When can an unmatched request still be rejected?**  
When a reverse proxy, HTTP server, firewall, global filter, business handler, or method security blocks it. None of those substitutes for verifying your HTTP security chain covers the route properly.

## 20. Architectural Takeaways

- **`permitAll()` = permitted at authorization**, not disabling filters already configured in the chain.
- **`web.ignoring()` (Servlet) or no matching chain = chain security filters are not applied** to that request; evaluate the impact on headers, CSRF, CORS, authentication, and observability.
- **Public resources still need HTTP protection.** Login pages, assets, help pages, public JSON, health checks, and preflights have distinct threat models; never bypass security by default just because login isn't required.
- **CORS, CSRF, CSP, HSTS, sessions, and the HTTP firewall belong to separate layers**; one layer can reject a request even when authorization is `permitAll`.
- **Servlet and Reactive WebFlux use different APIs**, yet share the core principles: pick the right chain, retain required filters/WebFilters, and maintain a fallback so new URLs aren't left exposed.
- **Test both passing and rejected requests**: 200 headers, CSRF 403, API 401, CORS OPTIONS, browser 302, HTTPS/HSTS, and gateway responses.
- **When errors occur, never "fix" them by removing the security chain.** Trace which layer saw the request, which security filter emitted the response, and which policy needs precise adjustment.
