# Preflight Blocked Before CORS Processing

> **Chapter:** Error Diagnostics  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Symptom: OPTIONS Receives 401, 403, or Redirect Before POST Is Ever Sent

An SPA served from `https://app.example.com` sends a profile update request to a Spring Boot API at `https://api.example.com`:

~~~javascript
await fetch("https://api.example.com/api/profile", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({displayName: "Alice"})
});
~~~

Before POST, the browser may automatically send a **CORS preflight**:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Yet the server responds:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Realm"
~~~

Or:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

Or a gateway/WAF blocks `OPTIONS` before the application. Because the browser never receives a valid preflight response, it **never sends the real POST**. The console often displays only a vague CORS error, causing developers to mistakenly tweak POST's CSRF token, roles, or controller.

The core of this lesson is one precise question:

**Where in the HTTP path was the preflight rejected, and did the request even reach the intended CORS processor?**

### Learning Objectives

After this lesson, you will be able to:

1. Identify a CORS preflight and distinguish it from business `OPTIONS` calls.
2. Trace requests from the browser through CDN/WAF/reverse proxy, servlet container/HTTP server, Spring Security, and the CORS processor.
3. Distinguish **blocked before CORS** from **CORS ran and rejected the Origin/method/header**.
4. Diagnose 401 Basic/Bearer, 302 login, 403, 404/405, WAF, HTTP firewall, and security-chain mismatches.
5. Configure CORS in the right place for **Spring Security Servlet** and **Reactive/WebFlux**, while keeping authentication, CSRF, and browser protections intact.
6. Verify with DevTools, curl, MockMvc, WebTestClient, and browser E2E tests.

## 2. What Is a Preflight, and Why Do OPTIONS Requests Usually Carry No Session Cookie?

CORS (*Cross-Origin Resource Sharing*) is the mechanism by which browsers coordinate with servers to decide whether JavaScript from one **origin** may read responses from another origin. An origin is defined by **scheme + host + port**.

Examples:

| Page Source | API Target | Relationship |
|---|---|---|
| `https://app.example.com` | `https://api.example.com` | Cross-origin due to different hostname |
| `https://app.example.com` | `https://app.example.com:8443` | Cross-origin due to different port |
| `https://app.example.com` | `http://app.example.com` | Cross-origin due to different scheme |
| `https://app.example.com` | `https://app.example.com` | Same-origin |

When a browser is about to send certain cross-origin requests outside the CORS-safelisted set, it performs a **preflight** to ask whether the server permits the intended method and request headers.

For instance, a POST with `Content-Type: application/json` and custom header `X-CSRF-TOKEN` normally triggers a preflight; a simple GET without custom headers may have **no preflight**.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Spring API
    B->>A: OPTIONS /api/profile + Origin + ACR-Method + ACR-Headers
    A-->>B: 200/204 + Access-Control-Allow-*
    Note over B: Browser checks CORS policy
    B->>A: POST /api/profile + Cookie/Auth/CSRF if permitted
    A-->>B: 200/204/401/403... + appropriate CORS headers
~~~

**A preflight is not the POST.** It only asks permission before sending the real request; a passing preflight **does not authenticate the user**, grant permission to edit profiles, or validate POST's CSRF token.

### Browser Preflights Are Sent Without Credentials

By specification, browsers send CORS preflights **without cookies or credentials from the actual request**. Therefore, rules like:

~~~text
OPTIONS /api/** must have JSESSIONID
OPTIONS /api/** must have Authorization: Bearer ...
~~~

will easily block the browser before it can ever send the credentialed POST.

**Do not confuse:** the actual POST may carry cookies (if cookie policy and `fetch.credentials` allow) or a Bearer header added by JavaScript; the preflight typically sends only the **intended header names**, not the secrets themselves.

~~~http
Access-Control-Request-Headers: authorization,content-type,x-csrf-token
~~~

This header means the browser is asking "may I send headers with these names?", not that the preflight already carries a Bearer token.

## 3. A Valid Preflight Response Must Answer the Browser's Exact Questions

Illustrative response when the API agrees for a specific caller origin:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET,POST,PUT,OPTIONS
Access-Control-Allow-Headers: content-type,x-csrf-token
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin
Vary: Access-Control-Request-Method
Vary: Access-Control-Request-Headers
~~~

A server may also return HTTP 200 instead of 204. **Status 200/204 alone is not enough:** the browser also verifies the CORS headers and matching origin/method/header values. Conversely, a `401`/`403` or redirect **is not an approved preflight**.

| Header | Role |
|---|---|
| `Access-Control-Allow-Origin` | Which origin is permitted; never use wildcard `*` with credentials |
| `Access-Control-Allow-Methods` | HTTP methods the server allows in the CORS context |
| `Access-Control-Allow-Headers` | Non-safelisted request headers the browser may send |
| `Access-Control-Allow-Credentials` | Allows the browser to expose credentialed responses when policy permits |
| `Access-Control-Max-Age` | Allows the browser to cache preflight results within its own cap |
| `Vary` | Prevents HTTP caches from mixing responses across Origin/method/requested headers |

Note that `Access-Control-Allow-Credentials: true` does not force the browser to send cookies if cookies are blocked by `SameSite`/`Secure`/`Domain`/`Path` or privacy policies.

### Example of CORS **Processed Yet Rejected**

If the browser sends:

~~~http
Origin: https://unknown.example.net
Access-Control-Request-Method: POST
~~~

and the server permits only `https://app.example.com`, a CORS processor may return `403 Invalid CORS request`. **This is a valid CORS rejection** due to a disallowed Origin, different from `OPTIONS` being intercepted by an Authentication filter **before CORS**.

Do not widen the allowlist just because you see 403: verify which Origin, method, or header was invalid.

## 4. Preflight Journey: Rejection Can Happen at Multiple Layers

~~~mermaid
flowchart TD
    A[Browser sends OPTIONS preflight] --> B{DNS/TLS/network/CDN/WAF}
    B -- Blocked --> C[Never reaches Spring API]
    B -- Passed --> D{Reverse proxy / gateway / ingress}
    D -- 301/302/403/404/405 --> E[Pre-backend response]
    D -- Forwarded --> F{HTTP server / servlet container / WebFlux Netty}
    F -- Rejected --> G[HTTP server-level response]
    F -- Passed --> H{Security proxy / HTTP firewall / chain selection}
    H -- Rejected early --> I[Never reaches intended CORS processor]
    H -- Passed --> J{CORS processor of right chain/stack}
    J -- Bad Origin/method/header --> K[CORS rejection]
    J -- Allowed --> L[Valid preflight; no POST controller needed]
    L --> M[Browser may send actual request]
~~~

### Meaningful Diagnostic Ordering

- **No logs in Spring** can point to a gateway, WAF, DNS/TLS, or browser; do not immediately assume Spring CORS is wrong.
- **Spring Security logs exist, but no CORS logs** suggests a security chain, HTTP firewall, or another filter acted earlier; verify logging config first.
- **CORS logs recording rejected origin/method/header** show CORS ran, and the policy disallowed the request.
- **200/204 on OPTIONS yet browser still rejects** usually indicates missing/wrong CORS headers or wrong CORS headers on the actual request's response.

Never infer the cause solely from a status code. A gateway, Spring Security entry point, CORS processor, or custom error handler can all return `403` with completely different meanings.

## 5. Identify Real Preflights Properly; Not Every OPTIONS Is a Preflight

A genuine browser CORS preflight has characteristic headers:

~~~http
OPTIONS /api/items HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: DELETE
Access-Control-Request-Headers: authorization,x-csrf-token
~~~

Under normal conditions, the key signature is **method OPTIONS paired with `Origin` and `Access-Control-Request-Method`**. `Access-Control-Request-Headers` appears only when requesting permission for specific request headers.

A request like:

~~~http
OPTIONS /api/items HTTP/1.1
Host: api.example.com
~~~

without those CORS headers may simply be an OPTIONS request from an HTTP client or system tool, not a browser preflight. When testing, supply **the exact headers a browser sends** so you do not mistake a plain OPTIONS 401 for a CORS preflight failure.

### Do Not Confuse Origin and Referer

`Origin` is the value the CORS processor checks against the allowlist. `Referer` serves a different purpose and must not be used in place of `Origin` in CORS configuration.

### CORS-Safelisted Requests Differ from "Safe Requests"

Terms like "simple request" or CORS-safelisted only mean the request may **skip preflight**; they do not mean the request is CSRF-safe or read-only.

For example, an external HTML form POST with `application/x-www-form-urlencoded` can send a request without preflight, yet **still requires CSRF protection** on the backend when cookie credentials are used. Thus, never rely on preflight as a CSRF defense.

## 6. Common HTTP Status Codes When Preflight Is Blocked Early

| Response to OPTIONS | Common Hypothesis | Distinguishing Evidence |
|---|---|---|
| `401` + `WWW-Authenticate: Basic` | HTTP Basic demanded auth before CORS | Security entry point + chain logs |
| `401` + Bearer challenge | Resource server filter demanded Bearer before CORS | OAuth2 resource server chain/entry point |
| `302` `Location: /login` | Form-login entry point or proxy SSO redirect | Response source + chain/route |
| `403` with `Invalid CORS request` | CORS processor ran and rejected | Check Origin/method/headers |
| `403` with WAF/gateway page | Security layer in front of app | CDN/WAF request ID, missing app logs |
| `403` from authorization | OPTIONS treated as an API call needing permissions | Authorization logs, CORS order |
| `404` | Gateway doesn't route OPTIONS, bad rewrite, controller fallback | Proxy routes, app dispatch trace |
| `405 Method Not Allowed` | Proxy/controller/filter rejects OPTIONS as unexpected | `Allow` header, component producing status |
| `400` + `RequestRejectedException` (Servlet) | HTTP firewall rejected before reaching CORS filter | URI/headers/method, firewall logs |
| `200/204` with no CORS headers | Response returned, yet browser cannot proceed | Check `Access-Control-Allow-*` |
| Network timeout/TLS error | Browser received no preflight response | DNS/TLS/firewall/connectivity |

**302, 401, 403, and 405 are not all "CORS policy errors".** Identify which layer generated the response so you fix the right layer.

## 7. Common Mistake: Security Filters Running Before CORS

Spring Security needs CORS processing to occur **before authentication** for preflight requests. For example, an application configured solely with:

~~~java
http.authorizeHttpRequests(auth -> auth
    .anyRequest().authenticated()
);
http.httpBasic(Customizer.withDefaults());
~~~

Without CORS integrated at the proper position, `OPTIONS /api/items` is treated as a request requiring authentication, and the Basic entry point returns 401 due to missing credentials. The browser aborts at preflight.

### Is Adding permitAll for OPTIONS Enough?

An incomplete fix:

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()
    .anyRequest().authenticated()
);
~~~

Authorization may stop blocking OPTIONS, yet **this does not guarantee the response carries `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`**. The browser still rejects the call without a valid CORS processor.

Conversely, when CORS is handled early and accepts the preflight, the CORS filter typically completes the response directly—no `@RequestMapping(method=OPTIONS)` controller method is needed.

**Proper fix:** configure a valid CORS allowlist and integrate it **in the right order** inside the security chain, rather than merely opening authorization for OPTIONS.

## 8. Pre-CORS Blocking Outside Spring Security

### CDN/WAF Blocking HTTP OPTIONS

An edge security rule allowing only GET/POST, or flagging OPTIONS as anomalous, can return 403 before the request reaches Spring.

**Evidence:** browser Network shows an edge response, WAF has a trace ID, and origin access logs show nothing. Fix the edge route/method policy to match the API surface; do not relax Spring Security authorization when traffic never reached the app.

### Reverse Proxy Mis-Rewriting Paths

~~~text
Browser: OPTIONS /gateway/api/items
Proxy:   /gateway/api/* -> upstream /api/* for GET/POST
         yet OPTIONS omits the same rewrite/route
~~~

OPTIONS may receive 404/405 or hit a gateway login redirect. Fix the proxy so OPTIONS preflights forward to **the exact CORS processor** or are handled by an **equivalent controlled CORS policy** at the edge.

### HTTP → HTTPS Redirects or Trailing-Slash Redirects

Browser sends a preflight to `http://api.example.com/api/items` and gets a redirect. Depending on the browser and flow, preflight redirects can fail or behave unpredictably; never build workflows that rely on preflight redirects.

**How to fix:** ensure the frontend calls **the final HTTPS URL and canonical path from the start**, and align proxy routes; keep HTTPS/HSTS enabled rather than disabling them.

### Servlet Container or HTTP Server Rejecting Before Filters

Request URIs/headers that are too long, malformed, or contain characters rejected by the HTTP parser/firewall may never reach the CORS filter. Updating `allowedOrigins` will not solve this. Trace the actual received request and the parser/firewall layer.

## 9. Spring Security Servlet: Placement of CorsFilter and FilterChainProxy

In the Servlet stack, the typical path is:

~~~text
HTTP request
  -> Reverse proxy / servlet container
  -> Spring Security DelegatingFilterProxy / FilterChainProxy
  -> HttpFirewall checks request per configuration
  -> Select matching SecurityFilterChain (first-match)
  -> CorsFilter integrated by Spring Security in proper order (if enabled)
  -> Authentication, CSRF, authorization filters...
  -> Controller/handler (for actual requests)
~~~

Spring Security integrates CORS via `http.cors(...)` and uses `CorsConfigurationSource` or compatible MVC configuration to enforce policy. When `CorsFilter` handles a valid preflight, it typically **writes the response directly** without proceeding to downstream authentication filters.

**Two easily missed points:**

1. `CorsFilter` inside a security chain **cannot process requests already rejected by a reverse proxy or `HttpFirewall` before the chain runs**.
2. Applications with **multiple `SecurityFilterChain` beans**: preflight routes must enter the chain that actually configures CORS. If a catch-all fallback chain comes earlier or a matcher matches only GET/POST, OPTIONS can land in the wrong chain.

In Servlet, not every `Filter` lives inside the Spring Security chain. A `CorsFilter` registered at the servlet container level ahead of `DelegatingFilterProxy` handles CORS at a different layer; registering both a global filter and `http.cors(...)` without coordinating order and policy can create duplicate or conflicting configuration. Know explicitly **who owns CORS** in your deployment.

## 10. Servlet: Explicit CORS Configuration via CorsConfigurationSource

Example API at `https://api.example.com` allowing only the SPA at `https://app.example.com`. Servlet application using Spring Security 6-style lambda DSL:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class ApiSecurityConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        config.setAllowedHeaders(List.of(
            "Content-Type", "Authorization", "X-CSRF-TOKEN"
        ));
        config.setAllowCredentials(true);
        config.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.cors(Customizer.withDefaults());
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/public/**").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll()
        );
        http.httpBasic(Customizer.withDefaults());
        // Keep CSRF protection to test separately for cookie-authenticated
        // or browser HTTP Basic workflows.
        http.csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

**Explaining key lines:**

- `config.setAllowedOrigins(...)` specifies **exact** origins, including scheme/host and non-default port. Never blindly echo back the request's `Origin` header without validation.
- `setAllowedMethods(...)` must permit the method of the **actual request**. In a preflight with `Access-Control-Request-Method: POST`, the requested method is `POST`; listing `OPTIONS` separately is not required just for the CORS processor to accept preflight, though a gateway might need `OPTIONS` permitted at the HTTP layer.
- `setAllowedHeaders(...)` lists non-safelisted header names the browser intends to send, including `Authorization` if JavaScript sends Bearer/Basic headers, or `X-CSRF-TOKEN` if POST uses CSRF.
- `setAllowCredentials(true)` should be used only when the architecture needs the browser to send/read credentialed cross-origin responses; unnecessary for public APIs.
- `http.cors(...)` integrates CORS with the security chain so preflights run before authentication/authorization.
- `anyRequest().denyAll()` locks down undeclared routes within **this chain**; with multiple chains, evaluate matcher scope separately.

### Do Not Automatically Disable CSRF in APIs

The example above uses Basic and could serve browsers that cache credentials automatically, so **CSRF is kept enabled** to separate CORS errors from CSRF errors. A stateless API using solely Bearer headers explicitly attached by JavaScript, with no cookies or ambient credentials, may adopt a different CSRF policy after a threat-model review. Never toggle CSRF merely because `OPTIONS` returned 401.

### Expected Result

With a valid preflight:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

The Spring CORS processor can return HTTP 200 and matching headers. **The subsequent POST may still return 401/403** if authentication, CSRF token, or permissions are missing; that is a separate verification step.

## 11. Servlet: Configuring Spring MVC CORS While Forgetting Security Integration

A controller or MVC config might declare:

~~~java
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProfileController {

    @CrossOrigin(origins = "https://app.example.com")
    @PostMapping("/api/profile")
    public void updateProfile() {
        // Route illustration only; production needs auth, validation, and CSRF.
    }
}
~~~

**Problem:** `@CrossOrigin` expresses CORS intent at the Spring MVC layer. If Spring Security sits ahead of MVC without CORS integrated, `OPTIONS` can be rejected by auth filters **before MVC ever sees the CORS annotation**.

In apps with Spring MVC and proper CORS configuration, `http.cors(Customizer.withDefaults())` enables Spring Security to pick up MVC metadata and handle preflights early. However, with multiple `CorsConfigurationSource` beans, multiple security chains, or a gateway handling CORS, do not guess which config Spring selects; verify actual routes, CORS headers, and filter order.

### Symptoms of Controller-Only Configuration

~~~text
GET /api/profile from curl succeeds with credentials
OPTIONS /api/profile from browser receives 401 Basic
Actual POST is never sent by browser
~~~

In this case, editing `@PostMapping` or controller permissions misses the root cause. Check whether `CorsFilter` runs before authentication in the chain selected by OPTIONS.

## 12. Servlet Multiple SecurityFilterChains: OPTIONS Can Enter the Wrong Chain

Suppose the app has:

~~~text
API chain: /api/** -> Basic/Bearer, API CORS
Web chain: everything else -> Form login
~~~

A configuration following **correct ordering principles**:

~~~java
import org.springframework.core.annotation.Order;

@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/**");
    http.cors(Customizer.withDefaults());
    http.authorizeHttpRequests(a -> a
        .requestMatchers("/api/public/**").permitAll()
        .anyRequest().authenticated()
    );
    http.httpBasic(Customizer.withDefaults());
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain webFallback(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(a -> a
        .requestMatchers("/login").permitAll()
        .anyRequest().authenticated()
    );
    http.formLogin(Customizer.withDefaults());
    return http.build();
}
~~~

Assumes a `CorsConfigurationSource` for `/api/**` and required beans are registered. `securityMatcher("/api/**")` must cover **both OPTIONS and actual methods** when needed; if a custom matcher matches only `POST /api/**`, `OPTIONS` preflight falls into the fallback chain and gets a 302 redirect to login.

### Trap of an Earlier Catch-All Chain

If the fallback chain omits `securityMatcher` and carries `@Order(1)`, it matches every request before the API chain. `OPTIONS /api/profile` then hits form-login redirect even though the API chain has valid CORS configuration—because the API chain **was never selected**.

Investigate in order:

1. List all created `SecurityFilterChain` beans and their `@Order`.
2. Check each chain's matcher against **OPTIONS**, not just POST.
3. Determine which first-match chain gets selected.
4. Check whether that chain includes `CorsFilter` and a policy for the exact path.
5. Only after preflight succeeds, inspect POST authentication/CSRF.

### Route Missing the CORS Policy Path

A CORS source registered for `/api/**` will not apply to `/gateway/api/**` if the path received by the framework differs. Reverse proxies and servlet context paths shift matcher boundaries. Use **the exact path Spring sees**, not guesses from the browser's address bar.

## 13. HTTP Firewall Rejecting OPTIONS Before CorsFilter

In Servlet, `FilterChainProxy` can use `HttpFirewall` (typically `StrictHttpFirewall`) to validate HTTP request shape before filters in the selected chain run.

Example abnormal request:

~~~http
OPTIONS /api;flag=1/items HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: DELETE
~~~

Depending on configuration/parser, the request can be rejected with `RequestRejectedException` **before `CorsFilter`**. The HTTP status may be 400 or whatever the rejection handler/container returns, not a hard-coded status across all apps.

Verify:

- Does the actual URL contain `;`, backslashes, encoded slashes, or blocked characters?
- Did a reverse proxy normalize/rewrite differently from Spring?
- Did the container reject first, or did `StrictHttpFirewall` reject it?
- Which `RequestRejectedHandler` is handling the exception?

**Do not fix by disabling StrictHttpFirewall globally** or allowing dangerous characters just so OPTIONS runs. Fix client URLs/canonical routes, or route any firewall exception through security review and regression tests.

### Unusual HTTP Methods

A firewall may restrict allowed HTTP methods; standard OPTIONS is normally permitted, though custom allowlists might exclude it. If only GET/POST were allowlisted on a gateway or firewall, OPTIONS never reaches CORS. Check exactly which layer enforces the allowlist, then permit **standard OPTIONS** on the paths requiring CORS.

## 14. CSRF and Preflight: Two Concepts Not to Confuse

Default Spring Security normally **does not require a CSRF token on OPTIONS**, because OPTIONS is treated as safe by the default CSRF request matcher. If OPTIONS returns 403, do not automatically blame a missing CSRF token.

Cases:

| Observation | Accurate Interpretation |
|---|---|
| `OPTIONS` 401 Basic | Authentication likely ran on preflight before CORS |
| `OPTIONS` 302 `/login` | Form-login entry point likely ran before CORS |
| `OPTIONS` 403 "Invalid CORS request" | CORS processor ran and rejected |
| `OPTIONS` 403 from custom CSRF matcher | A custom matcher may have included OPTIONS under CSRF; inspect code |
| `OPTIONS` 200/204, POST 403 | Preflight succeeded; POST failed CSRF, authorization, or another layer |
| Browser never sends POST | No POST CSRF validation exists to diagnose yet |

**Never disable CSRF to make preflight pass.** Fix CORS filtering/ordering and determine which requests genuinely need tokens. After preflight succeeds, POST may still have to send a valid session cookie and CSRF token.

### Do Not Turn Preflight into an Authenticated Request

Never require `Authorization` or session cookies on preflight just to "verify the caller". Browsers generate preflights automatically and typically omit credentials; the server validates allowed Origin/method/headers, while the actual request still passes through authentication, authorization, CSRF, and business checks.

## 15. Reactive/WebFlux: CORS Processor and SecurityWebFilterChain

In the Reactive stack, Spring Security uses `SecurityWebFilterChain` and `WebFilterChainProxy`, not Servlet's `CorsFilter`/`FilterChainProxy`/`HttpServletRequest`.

Conceptual flow:

~~~text
Browser OPTIONS
  -> CDN/WAF/reverse proxy/Netty HTTP server
  -> CORS WebFilter or integrated CORS processing at the right position
  -> Reactive security filters (authentication/authorization)
  -> Handler mapping/WebFlux controller for actual requests
~~~

Exact ordering depends on how `CorsWebFilter` is registered or `ServerHttpSecurity.cors(...)` is configured, framework/server versions, and other `WebFilter` beans. The goal remains the same as Servlet: **valid preflights must be recognized and handled before authentication demands a session/Bearer token**.

### Reactive CORS Configuration Source

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
public class ReactiveCorsConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        config.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"
        ));
        config.setAllowCredentials(true);
        config.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
~~~

### WebFlux Security Chain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.reactive.CorsConfigurationSource;

@Configuration
public class ReactiveApiSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http,
            CorsConfigurationSource source) {
        http.cors(cors -> cors.configurationSource(source));
        http.authorizeExchange(auth -> auth
            .pathMatchers("/api/public/**").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().denyAll()
        );
        http.httpBasic(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

This shows how to declare a **Reactive** CORS source and wire it into the security chain; verify APIs against your Spring Security WebFlux version. If your project registers a standalone `CorsWebFilter`, control ordering/policy source to prevent duplicate or conflicting CORS handling. **Do not use Servlet `UrlBasedCorsConfigurationSource` in place of `org.springframework.web.cors.reactive`.**

### Multiple Reactive Chains

Like Servlet, each `SecurityWebFilterChain` has a matcher and `@Order`. If preflight matches only a fallback chain lacking CORS integration, it may return 302/401. Check which `ServerWebExchangeMatcher` selects **OPTIONS requests**, rather than inferring from POST.

## 16. Global CorsWebFilter vs. Security-Integrated CORS: Pick One Owner

In WebFlux, you can use `CorsWebFilter`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.reactive.CorsWebFilter;
import org.springframework.web.cors.reactive.CorsConfigurationSource;

@Bean
CorsWebFilter corsWebFilter(CorsConfigurationSource source) {
    return new CorsWebFilter(source);
}
~~~

**Do not blindly add this bean to a project already integrating CORS via `ServerHttpSecurity.cors(...)` expecting both to cooperate automatically.** Two CORS processors with differing policies or ordering can emit duplicate headers or contradict each other.

When choosing a structure, verify:

1. Does a global `CorsWebFilter` exist, and does it run **before security filters**?
2. Does the security chain also configure CORS separately?
3. Does Spring WebFlux handler mapping define a different CORS policy?
4. Does a gateway process or overwrite CORS headers?
5. Does the actual response include valid CORS headers after preflight?

Establish **one clear policy owner**, and test both OPTIONS and actual responses on the public path. If multiple layers participate, define an explicit contract rather than relying on unverified ordering.

## 17. Private Network Access Preflights: A Variant to Recognize Accurately

In certain environments/browsers, a request from a public website to a private or local network address may trigger **Private Network Access (PNA)** checks involving preflight and dedicated headers:

~~~http
Access-Control-Request-Private-Network: true
~~~

Some flows may require an appropriate response header per browser/deployment policy, such as `Access-Control-Allow-Private-Network`. **PNA behavior depends on browser version and deployment policy**; do not assume every OPTIONS request carries this header.

When preflights fail **only against LAN/local APIs**, check whether the real request carries the PNA header, inspect the browser console/blocked reasons, HTTPS, and trust boundaries. Never allow arbitrary public websites to invoke private networks just to silence an error.

PNA **does not replace** CORS, CSRF, authentication, or network access controls. If an app accesses internal devices, security review must inspect allowed origins, device identity, and attack surface.

## 18. DevTools: Inspect OPTIONS and the Actual Request Separately

When the frontend reports a CORS error, open **DevTools → Network** and ensure related requests are visible. Some browsers filter, dim, or collapse preflights; check Network filter settings and browser version.

### Locating the Original Preflight

In Network, select the `OPTIONS` request and record:

| Data | Meaning |
|---|---|
| Request URL, method, scheme, host, port | Actual public target and path of OPTIONS |
| `Origin` | Origin of the page that initiated the request |
| `Access-Control-Request-Method` | HTTP method the browser intends to send |
| `Access-Control-Request-Headers` | Non-safelisted headers requested by the browser |
| Status, `Location`, `WWW-Authenticate` | Distinguishes redirects and auth challenges |
| `Access-Control-Allow-*` | Does the response satisfy CORS policy? |
| Response body/server banner/trace ID | Suggests gateway/WAF/Spring as response source |
| Timing, remote address, and redirect chain | Did it reach the right service or HTTP proxy? |

### Locating the Actual Request

Next, check whether **the actual POST/PUT/DELETE appears**. If not, **stop diagnosing POST CSRF**; find why the browser rejected the preflight.

If POST appears, inspect POST's response and token/session/auth separately. A passing preflight does not guarantee JavaScript can read the actual response: the actual response must also carry valid CORS headers, especially with credentials.

### When "Missing OPTIONS" Is Normal

- Same-origin requests require no CORS.
- Cross-origin requests that qualify as simple/safelisted require no preflight.
- The browser cached a valid preflight result under `Access-Control-Max-Age`.
- The request was blocked **before sending** by CSP `connect-src`, mixed content, DNS/TLS, or a browser extension.
- Service workers, DevTools filters, or browser UI settings hid the request.

**Never assume "no OPTIONS means CORS is disabled".** Verify whether the request triggers preflight, what the browser sent, and whether caching applied.

## 19. Curl: Reproducing a Preflight with Exact Headers

The commands below are **examples for lab/staging APIs you control** and are not required to be run in STEP 4.

~~~bash
curl -i -X OPTIONS 'https://api.example.com/api/profile' \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'
~~~

Inspect the response:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET,POST,PUT,DELETE
Access-Control-Allow-Headers: content-type,x-csrf-token
Access-Control-Allow-Credentials: true
~~~

HTTP 200/204 and matching headers prove **the server/edge approved a simulated preflight**. They do not verify whether the browser sent POST or whether POST's cookies/CSRF are valid.

### Do Not Send Cookies or Bearer Tokens to "Make OPTIONS Succeed"

In preflight tests, **do not include**:

~~~http
Cookie: JSESSIONID=...
Authorization: Bearer ...
~~~

Because browser CORS preflights do not carry credentials like actual requests. If OPTIONS only succeeds after manually adding Authorization, the configuration **still fails real browser preflights**.

### Do Not Auto-Follow Redirects

`curl -i -X OPTIONS` reveals `301/302/307/308` redirects at the initial URL. Avoid adding `-L` while pinpointing where blocking occurs, as it hides the initial status/`Location` and redirects the request elsewhere.

### Three Minimum Control Checks

**Valid origin:**

~~~bash
curl -i -X OPTIONS 'https://api.example.com/api/profile' \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'
~~~

**Disallowed origin:**

~~~bash
curl -i -X OPTIONS 'https://api.example.com/api/profile' \
  -H 'Origin: https://untrusted.example.net' \
  -H 'Access-Control-Request-Method: POST'
~~~

**Requesting an unsupported header:**

~~~bash
curl -i -X OPTIONS 'https://api.example.com/api/profile' \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: x-internal-debug-secret'
~~~

When CORS policy is strict, the latter two controls **must not be accepted by the browser**. A server may return 403 or omit allow headers; do not require every CORS implementation to return the same HTTP status for every rejection.

**Limits of curl:** curl does not enforce CORS like a browser. It only sends and prints HTTP; curl receiving 200 does not prove cross-origin JavaScript is permitted by a browser. Confirm browser behavior via DevTools or E2E tests.

## 20. Logs: Proving Whether the CORS Filter Ran

In dev/staging environments compliant with logging policies:

~~~properties
# Spring CORS processing for both Servlet and Reactive packages.
logging.level.org.springframework.web.cors=DEBUG

# Spring Security: locate security chain and auth failures.
logging.level.org.springframework.security=DEBUG

# When investigating Servlet chain ordering, enable TRACE temporarily:
logging.level.org.springframework.security.web.FilterChainProxy=TRACE

# When investigating Reactive security proxy, enable TRACE temporarily:
logging.level.org.springframework.security.web.server.WebFilterChainProxy=TRACE
~~~

Exact log names depend on framework version and configuration. **Absence of a single log line does not prove a filter didn't run**, as log levels might differ. Combine status, HTTP headers, trace IDs, filter configuration, and actual received request paths.

### Evidence Table to Pinpoint the Blocker

| Evidence | What It Supports |
|---|---|
| Edge/WAF logs `OPTIONS ... blocked`; no origin access log | Blocked before Spring |
| Origin access log shows OPTIONS; security entry point returns 401/302 | Authentication ran before preflight was handled properly |
| `RequestRejectedException` or parser rejection | Firewall/container rejected before the chain's CORS filter |
| CORS processor logs "Invalid CORS request" | CORS ran, yet Origin/method/headers were invalid |
| Valid CORS headers on OPTIONS; POST appears | Preflight succeeded; investigate the actual request |
| OPTIONS valid at origin yet 403 via public hostname | Gateway/WAF/proxy/route configuration differs |

**Data to keep:** request ID, timestamp, method/path/Origin, requested method/headers, chain name, response status, and response source.

**Data never to log:** session cookies, JWT/Bearer credentials, CSRF tokens, passwords, sensitive business bodies, or full Authorization headers. For preflights, record only **requested header names**, never actual-request secrets.

## 21. MockMvc: Testing Servlet Preflights Without Authentication

Assume the Spring MVC app has `CorsConfigurationSource` and `SecurityFilterChain` from section 10, plus the `/api/profile` lab route. A test using Spring Security filters:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(options("/api/profile")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header(
            "Access-Control-Request-Headers",
            "content-type,x-csrf-token"
        ))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Access-Control-Allow-Origin", "https://app.example.com"
    ))
    .andExpect(header().string(
        "Access-Control-Allow-Methods", containsString("POST")
    ))
    .andExpect(header().string(
        "Access-Control-Allow-Headers", containsString("x-csrf-token")
    ))
    .andExpect(header().string(
        "Access-Control-Allow-Credentials", "true"
    ));
~~~

This test includes **no `with(user(...))` or Bearer token**. It proves a valid preflight does not need to pass authentication to receive CORS approval.

If the server returns 204 instead of 200 due to a custom filter/gateway, update the status assertion to match your app's agreed behavior; the test above assumes Spring's default `CorsFilter` returns 200.

### Testing a Disallowed Origin

~~~java
mockMvc.perform(options("/api/profile")
        .header("Origin", "https://untrusted.example.net")
        .header("Access-Control-Request-Method", "POST"))
    .andExpect(status().isForbidden());
~~~

With standard Spring `CorsFilter` and the strict allowlist shown, this response is typically 403. What matters **is not expecting every Origin to get 200**, but verifying that bad Origins are rejected **by CORS** rather than confused with an authentication entry point.

### Testing a Disallowed Header

~~~java
mockMvc.perform(options("/api/profile")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers", "x-not-allowed"))
    .andExpect(status().isForbidden());
~~~

If the project uses a custom CORS processor or gateway returning another status, assert the actual contract. Never relax `allowedHeaders("*")` just to make this test green; if a new header is genuinely required, review it and add its exact name to the allowlist.

### Testing an OPTIONS Request Without Preflight Headers

~~~java
mockMvc.perform(options("/api/profile"))
    // Not a browser CORS preflight if Origin/ACR-Method are missing.
    // Status depends on method mappings and application authorization.
    ;
~~~

Never treat this test as representing a preflight. A plain OPTIONS call can be handled differently by authentication rules or MVC routing.

## 22. Testing Actual Requests After Preflight: Passing CORS ≠ Passing API

An API can return:

~~~text
OPTIONS /api/profile → 200 valid CORS headers
POST /api/profile → 403 missing CSRF token
~~~

This is valid behavior for a cookie-authenticated endpoint with CSRF protection. Example MockMvc test using dedicated test helpers:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

mockMvc.perform(post("/api/profile")
        .header("Origin", "https://app.example.com")
        .with(user("alice").roles("USER"))
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/api/profile")
        .header("Origin", "https://app.example.com")
        .with(user("alice").roles("USER"))
        .with(csrf())
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isNoContent());
~~~

This test assumes the lab controller returns 204 on success, the user is authorized for the endpoint, and `spring-security-test` is wired in. It **does not** use a browser to load a real CSRF token or check `SameSite` cookies. Its only goal is separating CORS from POST's CSRF/auth checks.

### Controller Fixture for Tests

~~~java
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
public class ProfileLabController {

    @PostMapping("/api/profile")
    ResponseEntity<Void> update(@RequestBody Map<String, String> body) {
        // Test environment only; performs no real data mutation.
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/api/public/ping")
    Map<String, String> ping() {
        return Map.of("status", "ok");
    }
}
~~~

**Never copy lab routes lacking validation and resource-level authorization directly into production.** CSRF only mitigates cross-site request triggers; it does not check data ownership.

## 23. WebTestClient: Reactive Preflight with Valid and Invalid Origins

With `ReactiveCorsConfig` and `ReactiveApiSecurity` from section 15, when WebTestClient is bound to an app with Spring Security:

~~~java
import static org.hamcrest.Matchers.containsString;

webTestClient.options()
    .uri("/api/profile")
    .header("Origin", "https://app.example.com")
    .header("Access-Control-Request-Method", "POST")
    .header(
        "Access-Control-Request-Headers",
        "content-type,x-csrf-token"
    )
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Access-Control-Allow-Origin", "https://app.example.com"
    )
    .expectHeader().value(
        "Access-Control-Allow-Methods", containsString("POST")
    )
    .expectHeader().value(
        "Access-Control-Allow-Headers", containsString("x-csrf-token")
    );

webTestClient.options()
    .uri("/api/profile")
    .header("Origin", "https://untrusted.example.net")
    .header("Access-Control-Request-Method", "POST")
    .exchange()
    .expectStatus().isForbidden();
~~~

Do not supply a mock user or bearer credentials for preflight. If responses differ, inspect **WebFilterChainProxy, CorsWebFilter/ServerHttpSecurity.cors, reactive CorsConfigurationSource, and source paths**. Seeing a bad Origin rejected is normally the expected outcome.

### Testing Actual POST in WebFlux

~~~java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

webTestClient.mutateWith(mockUser("alice").roles("USER"))
    .post()
    .uri("/api/profile")
    .header("Origin", "https://app.example.com")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{\"displayName\":\"Alice\"}")
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice").roles("USER"))
    .mutateWith(csrf())
    .post()
    .uri("/api/profile")
    .header("Origin", "https://app.example.com")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{\"displayName\":\"Alice\"}")
    .exchange()
    .expectStatus().isNoContent();
~~~

Like Servlet, this requires a matching controller and authorization. **A mock WebTestClient exchange does not traverse a reverse proxy or production Netty HTTP parser**; if preflight only fails on the public path, add HTTP integration/browser tests.

## 24. Playwright: Proving the Browser Can Send Requests After Preflight

MockMvc and WebTestClient verify backend API behavior. However, **the browser enforces CORS**; HTTP 200 in MockMvc does not prove a real browser will accept the response.

Design a lab with:

~~~text
Frontend: https://app.example.test/test-page
API:      https://api.example.test/api/public/ping

API:
  GET /api/public/ping -> 200 JSON {"status":"ok"}
  CORS allowed origin -> https://app.example.test
  Allowed header -> X-CSRF-TOKEN (used solely to trigger preflight in the lab)
~~~

These hostnames are illustrative addresses requiring DNS/hosts entries and HTTPS certificates in your test environment. They are not pre-existing services.

### Real Browser Test via In-Page JavaScript

~~~javascript
import { test, expect } from "@playwright/test";

test("cross-origin request with custom header is approved by CORS",
  async ({ page }) => {
    await page.goto("https://app.example.test/test-page");

    const result = await page.evaluate(async () => {
      const response = await fetch(
        "https://api.example.test/api/public/ping",
        {
          method: "GET",
          headers: {
            // Custom header forces the browser to consider preflight.
            // Value is not a real CSRF token in this public lab route.
            "X-CSRF-TOKEN": "lab-placeholder"
          }
        }
      );

      return {
        status: response.status,
        body: await response.json()
      };
    });

    expect(result.status).toBe(200);
    expect(result.body.status).toBe("ok");
});
~~~

This is a **public GET test** using a custom header solely to force preflight, avoiding confusion with POST authentication or CSRF. In real POST tests, include a valid login session/CSRF token and verify the actual request separately.

### Testing CORS Rejection

A test can open `https://untrusted.example.test/test-page` and call the same API:

~~~javascript
import { test, expect } from "@playwright/test";

test("disallowed origin cannot read API response",
  async ({ page }) => {
    await page.goto("https://untrusted.example.test/test-page");

    const blocked = await page.evaluate(async () => {
      try {
        await fetch("https://api.example.test/api/public/ping", {
          headers: { "X-CSRF-TOKEN": "lab-placeholder" }
        });
        return false;
      } catch {
        // Fetch rejected by browser; do not infer HTTP status from exception.
        return true;
      }
    });

    expect(blocked).toBe(true);
});
~~~

**Limitation of this negative test:** `fetch` throwing an error can also come from DNS, TLS, CSP, or networking. To prove *specifically* that CORS blocked it, inspect the browser Console/Network and backend preflight logs rather than asserting only the exception.

### Should You Assert OPTIONS via Playwright Request Events?

Do not write brittle tests assuming browser automation always emits OPTIONS preflight as a standard request event: preflight caching, browser engines, and instrumentation APIs vary. **Verify `fetch` behavior with Playwright**, and combine with DevTools or proxy/API access logs to confirm actual OPTIONS traffic and HTTP responses.

## 25. Preflight Cache: Why Does the Browser Still Error Right After Fixing CORS?

Browsers can cache valid preflight responses per `Access-Control-Max-Age` within their own limits. Consequently:

~~~text
1st call:
  OPTIONS /api/profile -> 200 + Allow-* + Max-Age
  POST /api/profile -> executes

2nd call:
  Browser may reuse preflight cache
  POST /api/profile -> sent without a new OPTIONS
~~~

When debugging after deployment:

- Not seeing a new OPTIONS **does not prove** CORS isn't running or the browser skipped protection.
- If the actual POST gets 403, it may be CSRF/auth; do not conclude preflight broke.
- Browser preflight caching differs from regular shared HTTP caching; simply setting `Cache-Control: no-store` on an API response does not necessarily clear the preflight cache.
- When changing CORS policy, test with a **fresh browser context** and controlled caching rather than evaluating inside a single long-lived tab.

### Proxy/CDN Caching CORS Headers for the Wrong Origin

If an edge caches a response for `Origin: https://app.example.com` and serves it to `Origin: https://untrusted.example.net`, CORS breaks. Depending on architecture, inspect `Vary: Origin`, `Vary: Access-Control-Request-Method`, and `Vary: Access-Control-Request-Headers` alongside CDN cache rules.

**Never add CORS responses by reflecting every Origin.** Ensure cached variants and allowlists are accurate; for APIs returning user data, caching must also respect authentication and private data.

## 26. SameSite and Cookies: A Passing Preflight Can Still Result in an Anonymous POST

An SPA at `https://app.example.com` calling `https://api.example.com` is **cross-origin** due to hostname differences, yet normally **same-site** under cookie policy when sharing scheme and registrable domain.

With:

~~~javascript
await fetch("https://api.example.com/api/profile", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ displayName: "Alice" })
});
~~~

You might see:

~~~text
OPTIONS -> 200 valid CORS
POST    -> 302 /login or 401
~~~

At this stage, **the bug is no longer preflight**. The browser may be omitting the session cookie to the API because:

- The cookie is host-only on `app.example.com`, not eligible for `api.example.com`.
- The cookie `Path` does not cover `/api/profile`.
- A `Secure` cookie cannot travel over plain HTTP.
- `SameSite` forbids the cookie in a genuinely cross-site context.
- Frontend used `credentials: "same-origin"` for a cross-origin API.
- The session expired or the backend failed to restore it.

**Never fix this by allowing every Origin.** Inspect Request Cookies on **the actual POST**, the cookie store, session logs, and the CSRF token separately.

### Cross-Site Origins When SPA and API Belong to Different Companies

If the frontend is at `https://frontend.partner.test` and the API is at `https://api.example.test`, the request is cross-site. A `SameSite=Lax` cookie normally will not travel on a cross-site fetch even when the CORS allowlist is completely valid; `SameSite=None; Secure` is still subject to third-party cookie policies. That is a **cookie policy** issue, not a failure of an already-approved preflight.

## 27. Scenario A — OPTIONS Blocked by HTTP Basic Before CORS

**Context:** API protected by HTTP Basic; developer only added:

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").authenticated()
    .anyRequest().denyAll()
);
http.httpBasic(Customizer.withDefaults());
~~~

Frontend sends preflight:

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
~~~

Response:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Realm"
~~~

**Investigation:**

1. Confirm that lacking session/Basic auth headers on OPTIONS is normal.
2. Check which `SecurityFilterChain` matches OPTIONS and whether it has `CorsFilter`.
3. Check whether the CORS source defines a policy for that Origin and `/api/orders`.
4. Enable selective logging on `FilterChainProxy`/CORS; locate the entry point firing before CORS.
5. After integrating CORS properly, re-test OPTIONS **without authentication**.

**How to fix:** add a reviewed CORS policy and wire `http.cors(...)` in the right order on the API chain. Do not disable HTTP Basic on actual requests or set POST to `permitAll()`.

**PASS criteria:** valid OPTIONS is approved; unauthenticated POST is still rejected per policy.

## 28. Scenario B — OPTIONS Returns 302 Because It Hits Form-Login Fallback Chain

**Context:**

~~~text
Chain 1: match-all -> form login
Chain 2: /api/** -> API CORS + Bearer
~~~

Because Chain 1 matches every request, `OPTIONS /api/orders` never reaches Chain 2. Spring Security returns:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

**Investigation direction:** list chain beans, `@Order`, and `securityMatcher`; enable `FilterChainProxy` TRACE and send the exact OPTIONS preflight. Do not read `requestMatchers("/api/**")` inside authorization and assume it defines chain scope.

**How to fix:** order the API chain `@Order(1)` ahead of the `@Order(2)` fallback, ensuring `securityMatcher("/api/**")` covers both OPTIONS and actual methods. Regression-test `OPTIONS /api/**`, `POST /api/**`, and `GET /dashboard`.

**PASS criteria:** OPTIONS reaches API CORS and is approved for valid Origins; web routes continue using form login normally.

## 29. Scenario C — 403 from CORS Processor, Not Pre-CORS Blocking

**Context:** security CORS is properly integrated, yet the frontend moved origins from:

~~~text
https://app.example.com
~~~

to:

~~~text
https://staging.app.example.com
~~~

while `allowedOrigins` still lists only the production origin.

Preflight:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://staging.app.example.com
Access-Control-Request-Method: POST
~~~

The Spring CORS processor may return `403 Invalid CORS request`. **This is not an authentication filter blocking early**; the policy is working correctly by rejecting an unapproved origin.

**Investigate in order:**

1. Confirm the page's actual Origin without confusing it with the backend hostname.
2. Verify protocol and port: `http://` differs from `https://`, and port 3000 differs from 443.
3. If the staging origin legitimately needs access, add **that exact origin** per environment/security review.
4. Test that an invalid origin is still rejected.

**Never use `allowedOrigins("*")` or blindly reflect Origin on cookie-authenticated APIs.**

## 30. Scenario D — Gateway Blocks OPTIONS, Spring Never Sees the Request

**Context:** after placing the API behind an API Gateway/WAF, the browser receives 405:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET,POST
~~~

Spring origin access logs show no OPTIONS request at all.

**Diagnostic direction:**

- Check gateway/ingress rules to see whether OPTIONS is routed or only GET/POST.
- Check WAF method allowlists and rules inspecting `Origin`/`Access-Control-Request-Headers`.
- Compare the same request sent **via public hostname** vs. directly to origin in an authorized test network.
- Attach a correlation ID; identify which layer emitted 405.
- If the gateway handles preflights itself, verify the gateway's CORS policy matches the API's policy and actual-response CORS headers.

**How to fix:** ensure preflights are handled at the intended layer under a consistent CORS policy. Do not modify `HttpSecurity` if the request never reached Spring.

## 31. Scenario E — OPTIONS Succeeds, Yet POST Lacks Cookies

**Context:** preflight returns 200 with all right headers, yet the actual POST:

~~~http
POST /api/profile HTTP/1.1
Origin: https://app.example.com
Content-Type: application/json
X-CSRF-TOKEN: ...
~~~

omits `Cookie`, resulting in a 302 login/401 or CSRF 403.

**Cause lies in another layer:** cookie `SameSite`/`Secure`/`Domain`/`Path`, `fetch.credentials`, session timeout, or proxy cookie rewriting.

**Control check:** inspect DevTools Request Cookies on the real POST, not on OPTIONS. Reproduce in a browser context with a valid login and a matching same-origin/same-site test request.

**How to fix:** adjust cookie architecture/credentials to fit trust boundaries while preserving CSRF and CORS. Preflights do not need cookies and must never be forced to carry them.

## 32. Scenario F — Only One Route Fails Due to Path Rewrite or Firewall

**Context:** `OPTIONS /api/items` succeeds, yet `OPTIONS /gateway/api/items` returns 404/400.

Possibilities:

- Proxy rewrites only GET/POST; OPTIONS keeps the prefix.
- CORS source registers only `/api/**` while Spring receives `/gateway/api/**`.
- Security matcher covers actual POST without covering preflight.
- URL contains characters rejected by the HTTP firewall or container before CORS.

**Steps:**

1. Record public URL, upstream URL, servlet context path, or WebFlux exchange path.
2. Compare request method and path at each layer.
3. If the response is 400, look for `RequestRejectedException` or HTTP parsing rejection.
4. If the response is 404, find which router/handler produced 404.
5. Fix canonical paths/rewrites/matchers; test both OPTIONS and actual methods.

**Do not disable the firewall globally**, nor open CORS on all paths just to mask a bad route rewrite.

## 33. Runbook: Locating Where Preflight Was Blocked in Eight Steps

~~~mermaid
flowchart TD
    A[Browser reports cross-origin request error] --> B{Was OPTIONS preflight actually sent?}
    B -- No --> C[Same-origin/simple request/preflight cache/CSP/TLS]
    B -- Yes --> D{Response received from public endpoint?}
    D -- No --> E[DNS, TLS, network, WAF timeout]
    D -- Yes --> F{Did OPTIONS reach Spring origin?}
    F -- No --> G[CDN, WAF, gateway, proxy rewrite or redirect]
    F -- Yes --> H{Did intended CORS processor run?}
    H -- No --> I[Firewall, filter order, security chain, custom filter]
    H -- Yes --> J{Did CORS policy approve?}
    J -- No --> K[Allowed Origin, requested method, requested headers]
    J -- Yes --> L{Did browser send actual request?}
    L -- No --> M[CORS response headers, cache, browser policy/PNA]
    L -- Yes --> N[Authentication, cookies, CSRF, authorization, actual CORS]
    E --> O[HTTP + browser regression tests]
    G --> O
    I --> O
    K --> O
    M --> O
    N --> O
~~~

### Step 1 — Identify the Real Request and Origin

Record calling page URL, API URL, actual method, custom header names, whether `credentials` are used, and the browser error. Compute **origin from scheme/host/port**, not domain alone. The browser may skip preflight for same-origin or CORS-safelisted requests.

### Step 2 — Inspect OPTIONS Before Looking at POST

In DevTools, locate `OPTIONS` carrying `Origin` and `Access-Control-Request-Method`. Check response status, `Location`, `WWW-Authenticate`, CORS headers, and request ID. If no OPTIONS appears, check preflight cache, request type, CSP, mixed content, and browser/network errors.

### Step 3 — Identify Which Layer Generated the Response

Correlate request IDs across CDN/WAF, gateway, reverse proxy, container/Netty, Spring security logs, and controller access logs. Do not edit Spring code if the edge never forwarded the request.

### Step 4 — Verify the HTTP Request Reached the CORS Processor

In Servlet, inspect `FilterChainProxy`, `HttpFirewall`, selected `SecurityFilterChain`, and `CorsFilter`. In WebFlux, inspect `WebFilterChainProxy`, selected `SecurityWebFilterChain`, and `CorsWebFilter` or CORS integration. Avoid placing auth/custom filters ahead of CORS with rules requiring credentials.

### Step 5 — Once CORS Ran, Verify the Exact Policy

Compare exact `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`, path mapping, and `allowCredentials`. If the source disallows a legitimate method/header, update the allowlist per approved functional requirements. **Never use wildcards as a shortcut to skip diagnosis.**

### Step 6 — Verify the Actual Request and Response

Only after OPTIONS succeeds can the browser send POST/PUT/DELETE. Check authentication, session cookie, CSRF token, authorization, and CORS headers on the **actual response**. Failures here are not necessarily related to OPTIONS anymore.

### Step 7 — Compare Origin Against Public Path

Compare the same OPTIONS sent directly to origin (only inside an authorized lab network) vs. the public hostname. If only public fails, check TLS, redirects, path rewrites, WAF/rate limits, and gateway CORS policies. Simulated `curl` requests still need browser tests because curl does not enforce CORS.

### Step 8 — Write Regression Tests and Keep Protections Intact

Test at minimum: valid/invalid Origin, allowed/disallowed method, allowed/disallowed custom header, uncredentialed preflight, unauthenticated actual request, and authenticated actual request + valid CSRF. With multiple chains, test each route group and OPTIONS/POST separately.

## 34. Anti-Patterns: "CORS Fixes" That Introduce Risk or Do Nothing

| Mistake | Why It Is Wrong | Right Direction |
|---|---|---|
| Disabling Spring Security so OPTIONS returns 200 | Removes authentication/authorization/headers for the actual API | Integrate CORS early; keep the security chain |
| `permitAll()` on all OPTIONS and stopping there | Does not emit valid CORS headers | CORS source + processor in proper order |
| Opening `permitAll()` on POST to stop 401 | Drops business access control | Only preflight skips auth; POST must still authenticate |
| Disabling CSRF globally when preflight fails | OPTIONS needs no CSRF by default; POST may need it | Fix CORS; keep CSRF for browser credentials |
| `allowedOrigins("*")` on APIs with session cookies | Invalid for credentialed CORS responses and widens trust | Explicit allowed origins reviewed per environment |
| Reflecting every Origin with `Allow-Credentials: true` | Creates an overly permissive CORS policy | Validate Origin against a strict allowlist |
| `allowedHeaders("*")` because one header failed | Opens broader headers than needed | Add exact legitimate header names; add negative tests |
| Adding `@CrossOrigin` while ignoring security filter order | MVC may never run when auth blocks preflight early | Integrate CORS with Spring Security or filter earlier |
| Using two CORS processors with different policies | Duplicate headers, inconsistent rejections | One explicit CORS policy owner |
| Forcing preflight to carry `JSESSIONID`/`Authorization` | Browser preflights omit actual-request credentials | Process preflight based on Origin/method/headers |
| Adding custom OPTIONS controller handlers on every route | Cannot fix 401/302 caused by filters ahead of controller | Place CORS filter properly |
| Following 302 on OPTIONS and treating it as CORS success | Redirects mask the failure; browsers may reject | Call final canonical HTTPS URL; fix proxy/entry point |
| Disabling HTTP firewall when a URI is rejected | Opens request smuggling/path confusion risks | Fix URL normalization; review narrow exceptions if needed |
| Letting WAF bypass all OPTIONS on every path | Exposes unintended routes/methods outside API surface | Allow valid OPTIONS only to intended API/CORS policies |
| Disabling CSP/HSTS because `fetch` fails | Weakens browser/TLS protections | Distinguish CSP, mixed content, HSTS, and CORS |
| Logging cookies or tokens to debug | Leaks session, CSRF, and auth credentials | Log request IDs, header names, booleans, policy decisions |
| Treating curl 200 as passing browser CORS | Curl does not enforce CORS | Use Playwright/DevTools to prove browser behavior |
| Switching to `SameSite=None` so OPTIONS carries cookies | Does not fix credentialless preflights | Keep cookie policy; fix CORS or actual request |

Every CORS change must be tested **positively and negatively**: valid requests succeed, while disallowed Origins/headers/methods remain rejected. If every origin starts succeeding after a change, the policy may have been opened too wide.

## 35. Comprehensive Practice Lab: Troubleshooting a 401/403/302 Preflight Failure

**Context:** You have a Spring Boot API serving `/api/public/ping` and `/api/profile`, a frontend on another origin, and a staging reverse proxy. Build both Servlet and WebFlux variants using a simulated environment with test accounts, demo data, and controlled HTTPS hostnames.

### Tasks

1. **Servlet baseline:** configure `CorsConfigurationSource` with origin `https://app.example.test`, methods `GET/POST`, and headers `Content-Type`, `X-CSRF-TOKEN`; enable `http.cors(...)` on the API chain.
2. Send a preflight with curl **without Cookie/Authorization**. Verify HTTP success and CORS headers without following redirects.
3. Send a preflight with an Origin outside the allowlist; verify rejection and find the CORS rejection log.
4. Send a preflight with header `X-Not-Allowed`; verify it is rejected. Only add genuinely required headers after a security review.
5. **Reproduce 401:** remove CORS integration while keeping `httpBasic()`. Send OPTIONS and record the entry point; restore CORS in the proper position and verify preflight requires no authentication.
6. **Reproduce 302:** create an API chain and a form-login fallback chain, intentionally putting the catch-all fallback first. Observe OPTIONS hitting the wrong chain, fix `@Order`/`securityMatcher`, and re-test web routes.
7. **Reproduce true CORS 403:** change Origin to an unapproved staging hostname and confirm the CORS processor rejects it; do not confuse with auth.
8. **Reproduce gateway 405:** configure a test gateway not to forward OPTIONS, comparing public vs. origin; fix route/method handling without opening the actual API.
9. **Reproduce firewall 400:** send an unusual URL in the Servlet lab and confirm HTTP parsing/`RequestRejectedException`; use a canonical URL instead of disabling the firewall.
10. **Test real POST:** after OPTIONS succeeds, send POST lacking authentication and lacking a CSRF token; identify status/rejection layer. Send an authenticated + valid-CSRF request and verify the demo controller works.
11. **Reactive:** create `SecurityWebFilterChain` and reactive `CorsConfigurationSource`; write WebTestClient tests for valid/invalid Origin and actual POST.
12. **Browser:** use Playwright to call public ping with a custom header from a valid origin; repeat from an invalid origin, distinguishing CORS violations from DNS/TLS/CSP.
13. **CORS cache:** inspect requests before/after policy changes using a fresh browser context; note that OPTIONS may be absent if cached by the browser.
14. **Cookies:** test `credentials: "same-origin"` and `include` when calling a cross-origin API in the lab; confirm preflight and POST cookies are separate concerns.
15. **Report:** compile a table recording URL/Origin, preflight request headers, HTTP status, response source, selected chain, CORS decision, whether the actual request ran, root cause, and minimal fix.

### Sample Results Table

| Case | OPTIONS | Browser Sends Actual Request? | Conclusion |
|---|---|---|---|
| Valid, early CORS processor | 200/204 + valid Allow-* | Possibly yes | Preflight approved |
| Basic blocks before CORS | 401 + Basic challenge | No | Wrong integration/order |
| Form-login fallback | 302 `/login` | No | Wrong selected chain or entry point |
| Disallowed Origin | 403 CORS rejection | No | Policy rightly rejected |
| WAF/gateway blocks | 403/405 edge | No | Fix edge routing/policy |
| Valid OPTIONS, POST lacks CSRF | OPTIONS 200 | Yes | Investigate CSRF on actual POST |
| Valid OPTIONS, POST lacks cookie | OPTIONS 200 | Yes | Investigate browser cookie/session |
| OPTIONS 200 lacks Allow-Origin | 200 yet wrong headers | No | Not approved by browser |

### Self-Assessment Questions

1. Which headers distinguish a CORS preflight from a plain OPTIONS request?
2. Why should browser preflights never be required to carry Bearer tokens or session cookies?
3. How does `Access-Control-Request-Method: POST` differ from the preflight's own HTTP method?
4. If preflight returns 200 yet omits `Access-Control-Allow-Origin`, will the browser proceed with POST?
5. Why is a 403 `Invalid CORS request` not evidence that authentication ran before CORS?
6. In Spring Security Servlet, what does `http.cors(...)` solve that `permitAll()` on OPTIONS fails to solve?
7. Why might `@CrossOrigin` on a controller fail to help if a security filter rejects early?
8. How does first-match evaluation across multiple `SecurityFilterChain` beans affect OPTIONS?
9. How does a chain matcher matching only POST affect OPTIONS preflights?
10. Can `StrictHttpFirewall` reject a request before `CorsFilter`? What should be fixed?
11. In WebFlux, what are the counterparts to Servlet `CorsFilter` and `SecurityFilterChain`?
12. Why should you not register two CORS processors with differing policies?
13. If the gateway returns 405 for OPTIONS while Spring has no logs, which layer should you investigate?
14. When does CORS preflight caching stop you from seeing a new OPTIONS in Network?
15. How do same-site and same-origin differ when an SPA runs on a different subdomain from the API?
16. Does `fetch(credentials: "include")` automatically let cookies bypass `SameSite`/`Domain`?
17. If OPTIONS succeeds yet POST returns 403, which defense layers must you check?
18. Why does a successful curl OPTIONS check not prove the browser approves CORS?
19. Does CORS `Access-Control-Allow-Credentials` replace authentication or CSRF?
20. When a preflight carries `Access-Control-Request-Private-Network`, what extra checks are needed?
21. Why must you never open wildcard origins on credentialed APIs just to stop errors?
22. Why does a strong CORS test suite need both positive and negative cases?

## 36. Key Takeaways

**"Preflight blocked before CORS processing" means the browser asked permission via OPTIONS, yet the request never reached the intended CORS processor**—whether due to CDN/WAF, reverse proxy, parser/HTTP firewall, misordered security chains, or authentication/authorization filters running ahead of CORS. By contrast, when the CORS processor runs and rejects Origin/method/headers, that is **a different failure** and must never be patched by bypassing auth or opening wildcards.

In Spring Security **Servlet**, inspect `FilterChainProxy`, `HttpFirewall`, selected `SecurityFilterChain`, and `http.cors(...)`/`CorsFilter`. In **Reactive/WebFlux**, inspect `WebFilterChainProxy`, `SecurityWebFilterChain`, and `ServerHttpSecurity.cors(...)`/`CorsWebFilter`. Establish one accountable CORS allowlist, let valid preflights pass **without credentials**, and protect the **actual request** with authentication, authorization, CSRF, and business checks.

When diagnosing, **inspect OPTIONS separately, locate what generated the response, and only then check whether the real POST was sent**. Combine DevTools/Playwright with curl, MockMvc, WebTestClient, and proxy/Spring logs. Never disable CSRF, CORS, HSTS, CSP, the HTTP firewall, or session protection just to force a policy-violating request to succeed. The goal of `SPRING_SECURITY_HTTP_PROTECTION` is fixing the right HTTP/browser layer while keeping all defenses working together.
