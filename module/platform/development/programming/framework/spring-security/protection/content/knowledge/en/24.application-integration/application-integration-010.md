# Coordinating Headers Between the Main Application and Management Endpoints

## 1. The Problem: One Service, Multiple Security Response Profiles

A Spring Boot application exposes user-facing APIs at `/api/**`, a business admin UI at `/admin/**`, and Spring Boot Actuator at `/actuator/**`. The team configures `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, HSTS, and CSP for the web application. When Actuator is moved onto a dedicated management port, some management responses no longer carry the same header set as the main application.

Possible causes include a **different security chain**, a **separate management web context**, **headers overridden by a controller or Actuator**, or a **proxy adding, stripping, or overwriting headers**. Never resolve this by excluding `/actuator/**` from Spring Security just to make health checks succeed; bypassing the filter chain can prevent both authentication and header writers from running.

This lesson belongs to the **Application Integration** chapter in the **SPRING_SECURITY_HTTP_PROTECTION** module. The module covers HTTP and browser defense layers—CSRF, CORS, security headers, CSP, HSTS, firewalling, and sessions—across both Servlet and Reactive stacks. This topic focuses on **coordinating response headers between the main application and management endpoints**, while preserving authorization boundaries and network topology.

### Learning Outcomes

1. Distinguish **business admin UIs** (`/admin/**`) from **Actuator/operations endpoints** (`/actuator/**`).
2. Understand how headers are generated across Spring Security, controllers, HTTP servers, and proxies/CDNs, and where overrides occur.
3. Separate Actuator **exposure**, authentication, authorization, header policies, and network isolation.
4. Configure multiple ordered `SecurityFilterChain` or `SecurityWebFilterChain` beans with deny-by-default fallbacks.
5. Apply `Cache-Control`, `nosniff`, CSP, HSTS, and frame protections tailored to content type and hostname.
6. Verify same-port and split-port management setups, including separate HTTP contexts.
7. Coordinate CORS, CSRF, cookies/sessions, and authentication across management operations.
8. Test 200/401/403/404/5xx responses with `MockMvc`, `WebTestClient`, `curl`, and a reverse proxy.
9. Establish rollout and rollback checklists that avoid exposing environment details, metrics, logs, or heap dumps.

## 2. Three Surfaces Requiring Explicit Policies

| Surface | Example URL | Intended Caller | Core Protections |
| --- | --- | --- | --- |
| User API | `/api/me`, `/api/orders` | End users / clients | Authn, object/tenant authz, credential-matched CSRF, `no-store` |
| Business admin UI | `/admin/dashboard` | `ROLE_APP_ADMIN` | Role/step-up auth, `no-store`, HTML CSP, clickjacking defense |
| Operational Actuator | `/actuator/health`, `/actuator/prometheus` | SRE, scrapers, OPS | Minimal exposure, OPS auth/mTLS, network boundary, no data leaks |

**`/admin/**` is not automatically Actuator.** `ROLE_APP_ADMIN` does not implicitly grant permission to read `/actuator/env` or alter logging levels. `ROLE_OPS` does not implicitly grant permission to lock business user accounts.

For every route, ask four separate questions: **is the endpoint exposed over HTTP; is the caller authorized; which headers appear on the response; and which port, host, or proxy did the request arrive through?** An `X-Frame-Options` header is never a substitute for authorization.

### 2.1. Health Endpoints Can Allow Anonymous Access While Keeping Security Headers

`permitAll()` is an authorization decision **inside** the security chain, so Spring Security's header writers still run. By contrast, Servlet `web.ignoring()` bypasses the filter chain; applying it to health omits security headers and filter instrumentation.

If `/actuator/health` reports `DOWN`, HTTP `503` is expected behavior; never alter a health indicator just to force a `200` in header tests.

## 3. Response Header Generation Flow

```mermaid
flowchart LR
    C["Browser / Scraper"] --> E["CDN / WAF / Reverse proxy"]
    E --> S["Spring HTTP server"]
    S --> P["Spring Security chain"]
    P --> R["App controller / Actuator"]
    R --> H["Response headers + body"]
    H --> E
    E --> C
    P -. "HSTS, CSP, no-store, nosniff..." .-> H
    R -. "Custom Content-Type and caching" .-> H
    E -. "TLS, edge errors, header rewrite" .-> C
```

An edge-generated `502`, a firewall/parser `400`, or a separate management web context might **never traverse the main app's security chain**. Always verify headers at the **client-facing edge**, not solely by asserting bean configuration.

### 3.1. Avoid Competing Owners for the Same Security Policy

| Header | Typical Rightful Owner | Notes |
| --- | --- | --- |
| HSTS | HTTPS TLS edge **or** Spring | Scoped by hostname, not path; avoid duplicate/conflicting policies |
| HTML CSP | Application owning the HTML/templates | Do not set site-wide `default-src 'none'` at the proxy if admin UI needs JS |
| Private `Cache-Control` | Controller/Spring Security + CDN bypass | Spring may preserve controller-specified headers |
| `nosniff` | Spring/edge baseline | Verify actual `Content-Type` |
| CORS | Layer aware of routes and origins | Never enable management CORS simply because app CORS is enabled |
| `Set-Cookie` | Session/authn layer | `Secure`/`HttpOnly`/`SameSite`; never rely on ports to isolate cookies |
| `WWW-Authenticate` | Authentication entry point | Do not suppress valid `401` challenges at the proxy |

## 4. Header Policy Matrix by Resource Type

| Header | Private API | Admin HTML | Actuator JSON/Metrics |
| --- | --- | --- | --- |
| `Cache-Control: no-store` | Mandatory per threat model | Mandatory for sensitive pages | Freshness / no shared caching |
| `X-Content-Type-Options: nosniff` | Recommended | Recommended | Recommended |
| `X-Frame-Options: DENY` | Keep default | Clickjacking protection | Keep default |
| `Content-Security-Policy` | Does not replace API auth | Tailored for HTML/scripts | Does not block authorized API callers from reading data |
| `Strict-Transport-Security` | Per public HTTPS host | Same host policy | Only when HTTP clients use trusted HTTPS |
| `Referrer-Policy` | Per browser threat model | Usually helpful | Secondary to auth and network isolation |
| `Access-Control-Allow-Origin` | Trusted frontend origin when needed | Per UX requirements | Disabled by default; enable only for approved browser ops UI |
| `Set-Cookie` | If session-based | Admin session cookie if used | Avoid sharing business browser sessions |
| `Content-Type` | Proper JSON media type | `text/html` | Actuator JSON / Prometheus text / binary per endpoint |

### 4.1. CSP Is Not Authorization

CSP governs **browser document rendering behavior**—it never stops `curl` or any HTTP caller from reading JSON once HTTP authorization succeeds. `X-Frame-Options` and `frame-ancestors` defend the admin UI against unauthorized framing; they likewise never replace `ROLE_APP_ADMIN`.

## 5. Spring Security Defaults: Know Their Boundaries

In Spring Security 6.5, a response traversing a security chain with default header writers typically receives:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 0
```

HSTS is added on HTTPS requests:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Spring Security **does not emit a default CSP** because it cannot infer which script and asset origins an application legitimately requires. Never inspect that header list and assume proxy-generated `4xx`/`5xx` responses or a separate management port will emit the exact same headers.

`X-XSS-Protection: 0` does not mean the app lacks XSS protection; it disables legacy browser XSS auditor heuristics. CSP, contextual output encoding, and input validation provide the actual XSS defenses.

### 5.1. Controller-Specified Cache Headers

Spring Security preserves `Cache-Control` headers explicitly set by a controller or resource handler. That helps fingerprinted static assets, yet is dangerous if `/api/me` or `/actuator/env` sets `public, max-age=3600`. Inspect the **final response** through ingress/CDN.

Never disable `headers().cacheControl(...)` globally just to cache CSS/JS files. Set cache rules per resource instead of stripping the security baseline everywhere.

## 6. Actuator Exposure, Security, and Network Isolation Are Three Independent Layers

Spring Boot 3.5 exposes only `health` over HTTP by default. If your service includes `spring-boot-starter-actuator` and requires internal metrics scraping:

```properties
# Expose only the exact endpoint IDs needed.
management.endpoints.web.exposure.include=health,info,prometheus
management.endpoint.health.show-details=never
management.endpoint.health.show-components=never
```

`prometheus` exists only when the corresponding metrics registry dependency is present. Never set `management.endpoints.web.exposure.include=*` just because `/actuator/prometheus` is not responding; doing so can expose `env`, `beans`, `configprops`, `mappings`, `httpexchanges`, `heapdump`, or mutating `loggers`/`shutdown` endpoints if enabled.

### 6.1. Spring Security Auto-Configuration Can Back Off

When no custom security chain exists, Boot auto-configures basic protection for non-health Actuator endpoints. As soon as your application defines its own `SecurityFilterChain` or `SecurityWebFilterChain`, you take responsibility for **both Actuator and main app policies**. A single chain matching `EndpointRequest.toAnyEndpoint()` does not protect non-Actuator paths.

### 6.2. Why `no-store` Still Matters on Actuator

Health checks require fresh data for probes, while metrics, configuration, logs, and operational payloads must stay out of shared caches. `no-store` is a helpful baseline, yet never enough on its own: minimal exposure, OPS/machine auth, network isolation, rate limiting, and auditing form the foundation.

## 7. Same-Port vs. Split-Port Management

### 7.1. Same Port

```text
Public/Private ingress -> server.port=8080
    /public/**  /api/**  /admin/**  /actuator/**
```

Within a single web security context, chain order and matchers govern header policies. Define distinct ordered chains covering Actuator and the main app, plus a deny-by-default fallback.

### 7.2. Dedicated Management Port

```text
Public gateway  -> server.port=8080           -> main application
Private network -> management.server.port=9090 -> management context
```

Depending on configuration, Spring Boot may stand up a separate management HTTP listener and web context. **Never assume every header or filter on the main chain automatically applies on port 9090.** Test every port and context individually across `200`, `401`/`403`, and `5xx`.

A separate management port **is not a cookie boundary**. Browser cookies are scoped by hostname/domain, path, and cookie attributes—**never by TCP port**. Isolate with distinct hostnames, networks, and auth mechanisms rather than relying on `8080` vs. `9090` to keep session cookies separate.

## 8. Servlet: Two `SecurityFilterChain` Beans for Actuator and Main App

Example using Spring Boot 3.5 + Spring Security Servlet:

```java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletMainAndManagementSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorChain(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(EndpointRequest.to("health"))
                    .permitAll()
                .anyRequest().hasRole("OPS"))
            .httpBasic(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'none'; object-src 'none'; " +
                        "frame-ancestors 'none'")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain mainChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .requestMatchers("/admin/**").hasRole("APP_ADMIN")
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; " +
                        "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }
}
```

**Assumptions:** both chains run in the same security context/port, and `OPS` / `APP_ADMIN` roles plus test fixtures exist. HTTP Basic is illustrative only; production systems commonly use OIDC, mTLS, bearer tokens, or sessions. CSRF remains enabled in this example.

`EndpointRequest.toAnyEndpoint()` adapts automatically when the Actuator base path changes, making it safer than hardcoding `/actuator/**`. Still, it neither exposes endpoints on its own nor determines which callers are authorized.

### 8.1. Why Emit Two Different CSPs?

Actuator primarily serves JSON and plain text, so `default-src 'none'` acts as a restrictive baseline if a browser ever renders an error or response, without replacing auth. Admin HTML requires legitimate script/style sources; tune the main chain's CSP against the actual UI rather than applying Actuator's locked-down policy across all HTML.

## 9. Reactive: Matching `SecurityWebFilterChain` Configuration

WebFlux uses `ServerHttpSecurity` and reactive `EndpointRequest`—never Servlet imports:

```java
import org.springframework.boot.actuate.autoconfigure.security.reactive.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveMainAndManagementSecurity {

    @Bean
    @Order(1)
    SecurityWebFilterChain actuatorChain(ServerHttpSecurity http) {
        return http
            .securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeExchange(auth -> auth
                .matchers(EndpointRequest.to("health"))
                    .permitAll()
                .anyExchange().hasRole("OPS"))
            .httpBasic(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'none'; object-src 'none'; " +
                        "frame-ancestors 'none'")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain mainChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/admin/**").hasRole("APP_ADMIN")
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; " +
                        "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }
}
```

With multiple chains, the **first matching chain** dictates which filters and header writers execute. `anyExchange().denyAll()` only governs requests entering that selected chain; if misconfigured matchers let a request miss every chain, it will not magically hit `denyAll()`.

When using a split management port, contexts and chains can diverge—verify the live management listener. Never register both Servlet and Reactive configs in one application just "to cover both."

## 10. Actuator Endpoints Carry Different Risk Profiles

| Endpoint | Why Sensitive? | Preferred Policy |
| --- | --- | --- |
| `health` | Can reveal dependency statuses/details | Permit aggregate status on approved networks; hide details |
| `info` | Reveals version/build/commit info | Restrict to OPS or expose minimal public metadata |
| `prometheus` | Internal traffic and business metrics | Scraper auth, network isolation, `no-store` |
| `metrics` | Metric names and values | OPS only, rate limited |
| `env`/`configprops` | Configuration values, secret exposure risk | Never expose publicly |
| `beans`/`mappings` | Application wiring, routes, filters | Strictly privileged access |
| `httpexchanges` | HTTP request/response traces | OPS only, scrub headers and tokens |
| `loggers` | Modifies runtime log levels | Strict write auth, audit trail, credential-matched CSRF |
| `shutdown` | Halts the service | Disabled and unexposed by default |
| `heapdump`/`threaddump` | Sensitive memory/thread contents | Never public, highest privilege |

Adding `nosniff` does not make a public `heapdump` safe. Prevent exposure first, backed by network isolation and strict authorization.

## 11. Sample Split-Port Management Configuration in Spring Boot

```properties
# Main application.
server.port=8080

# Dedicated management listener.
management.server.port=9090
management.server.address=127.0.0.1
management.endpoints.web.base-path=/actuator

management.endpoints.web.exposure.include=health,info,prometheus
management.endpoint.health.show-details=never
management.endpoint.health.show-components=never
```

Binding `management.server.address=127.0.0.1` only works if the scraper or sidecar runs on the same host or network namespace. If Prometheus runs in another pod, bind an internal interface secured by **NetworkPolicy, firewalls, and mTLS** rather than opening the port publicly.

Spring Boot supports `management.server.ssl.*` on separate management ports. Transport encryption alone is not caller authentication; combine internal HTTP security with trusted network boundaries or service-mesh mTLS as required.

### 11.1. Always Verify Both Contexts

- Does `server.port` properly protect `/api/**` and `/admin/**`?
- Does `management.server.port` enforce OPS authorization and headers?
- Is `/actuator/env` unexposed or blocked?
- Does management `health` return `503` accurately when `DOWN`?
- Could ingress accidentally publish port `9090` or route `/actuator/**` to the Internet?
- Do error responses from both listeners emit `no-store`/`nosniff` without leaking internals?

## 12. Liveness and Readiness Probes When Management Uses a Separate Port

A liveness probe on management port `9090` can still return `OK` even if the main web server on `8080` stops accepting traffic. Spring Boot 3.5 supports adding probe paths onto the main port:

```properties
management.endpoint.health.probes.enabled=true
management.endpoint.health.probes.add-additional-paths=true
```

When enabled, `/livez` and `/readyz` are typically exposed on the main port. **These paths do not match `/actuator/**` via plain string patterns**, so inspect the main port's security matchers and response headers.

Spring Boot provides `EndpointRequest.toAdditionalPaths(...)` for additional probe paths; never permit `/**` just so Kubernetes probes stop returning `403`. Liveness probes should avoid depending on external dependencies that cause cascading restarts, while readiness follows your traffic-serving policy.

## 13. Cache Headers: Keep `no-store` Without Breaking Static Assets

`Cache-Control: no-store` is normally required for:

- `/api/me`, `/admin/dashboard`, and HTML carrying private data.
- Token/CSRF endpoints, CSV admin exports, and internal audit APIs.
- Management metrics, env, logs, and freshness-sensitive health endpoints.

Content-hashed static assets such as `/assets/app.a1b2c3.js` carry no user-specific data and change URLs per version, so long-lived caching works safely. Controllers and resource handlers can emit explicit `Cache-Control` headers that Spring Security preserves; test each response category.

**Never** configure `headers(cache -> cache.disable())` globally across all chains just "for static caching," as that drops the baseline on private APIs and Actuator. Also note that adding `no-store` at the origin will not purge previously cached copies at a CDN—bypass and purge shared caches too.

## 14. HSTS Applies per Hostname, Not per Endpoint Path

Browsers only accept `Strict-Transport-Security` over valid HTTPS connections. An HTTPS response from `app.example.test/admin` establishes HSTS for the entire `app.example.test` hostname, not just `/admin`. If management lives on `ops.example.test`, evaluate that host separately along with any parent `includeSubDomains` impact.

Designate **one HSTS owner**: either Spring Security (receiving accurate external scheme via trusted proxy headers) or the TLS edge. Never emit competing HSTS headers in both Spring and NGINX.

When TLS terminates at NGINX and forwards plain HTTP upstream, Spring will not detect external HTTPS unless forwarded headers are properly configured. Never trust client-supplied `X-Forwarded-Proto: https` from the Internet; the proxy must strip and overwrite untrusted forwarding headers.

Do not enable `preload` or `includeSubDomains` until every ops or legacy subdomain supports HTTPS. Likewise, emitting HSTS over plain HTTP on an internal management listener offers zero browser protection.

## 15. CSP and Framing Policies: Admin HTML vs. Actuator JSON

### 15.1. Admin HTML Needs a Working CSP

Example admin HTML policy for same-origin scripts and styles:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Frame-Options: DENY
```

This is an **illustrative baseline**. If an SPA uses WebSockets, CDN fonts, or nonce/hash-protected inline scripts, extend `connect-src`, `font-src`, or `script-src` narrowly for real assets. Start in `Content-Security-Policy-Report-Only` mode and inspect violation reports before enforcing so you do not break the admin UI.

### 15.2. CSP on Actuator JSON Grants No Data Protection Against API Callers

`Content-Security-Policy: default-src 'none'` serves as a conservative baseline on management responses, yet **never prevents HTTP callers** from reading JSON or metrics text. Enforce minimal exposure, authentication, network rules, and tenant authorization if endpoints expose multi-tenant data.

`X-Frame-Options: DENY` and `frame-ancestors 'none'` prevent clickjacking on browser-rendered HTML. If Actuator exposes custom HTML UIs, apply an HTML-appropriate policy instead of assuming "Actuator is JSON-only."

### 15.3. Duplicate CSP Headers Can Break Pages

If Spring emits `script-src 'self'` while a proxy adds `default-src 'none'`, browsers enforce **the intersection of both headers**, blocking legitimate scripts. Never treat "two valid headers" as extra security. Assign a single owner for HTML CSP, inspect final headers on public HTTPS, and eliminate unintended duplicates.

## 16. MIME Types, `nosniff`, and File Downloads

`X-Content-Type-Options: nosniff` does not substitute for setting an accurate `Content-Type`. Different endpoints require distinct media types:

| Endpoint | Typical Response | Additional Checks |
| --- | --- | --- |
| `/api/users/me` | `application/json` | Prevent cache leaks / JSONP risks |
| `/admin/dashboard` | `text/html` | CSP, `no-store`, frame protections |
| `/actuator/health` | Actuator JSON media type | Avoid error renderers rewriting to `text/html` |
| `/actuator/prometheus` | Prometheus exposition text | Confirm scraper accepts media type/encoding |
| `/admin/export.csv` | `text/csv` | `Content-Disposition`, `no-store`, auth |
| `/actuator/heapdump` (if enabled) | Binary download | Highest privilege, `no-store`, never public |

`Content-Disposition: attachment` fits file downloads like CSV exports or dumps, yet should not be added globally to Actuator JSON or Prometheus scrapes, which monitoring clients parse inline. Validate and sanitize filenames to prevent header/response splitting.

## 17. Separate Main API CORS from Management CORS

Spring Boot Actuator supports CORS configuration when explicitly enabled, keeping cross-origin access disabled by default. Configure it **only when an approved cross-origin browser ops console requires it**:

```properties
management.endpoints.web.cors.allowed-origins=https://ops-ui.example.test
management.endpoints.web.cors.allowed-methods=GET
management.endpoints.web.cors.allowed-headers=Authorization
```

Without a cross-origin browser client, leave management CORS disabled. Prometheus, sidecars, and `curl` do not use CORS—they rely on authentication and network connectivity.

**CORS is not authentication.** A CORS allowlist never blocks non-browser HTTP clients. Likewise, a frontend origin authorized for `https://app.example.test/api/**` must not automatically gain CORS access to `/actuator/**`.

### 17.1. CORS Preflight and Caching

When a browser ops UI genuinely uses cross-origin Actuator calls:

- Verify `OPTIONS` preflight succeeds for approved origins and fails for others.
- Never pair `Access-Control-Allow-Origin: *` with credentials.
- Emit `Vary: Origin` and ensure CDN cache keys account for `Origin`.
- Ensure a passing preflight still results in `401`/`403` when the actual `GET` lacks `ROLE_OPS`.
- Never use `permitAll()` on endpoints just to let preflights pass; integrate CORS at the proper filter order.

## 18. CSRF on Mutating Management Operations

Most Actuator endpoints are read-only, yet enabled operations such as modifying log levels (`loggers`) or triggering `shutdown` accept `POST`/`PUT`/`DELETE`. Spring Security enforces CSRF protection on unsafe methods by default.

| Model | CSRF Decision |
| --- | --- |
| Cookie/session-backed admin HTML | Keep CSRF enforced on all state-changing methods |
| Machine-to-machine OPS via mTLS or bearer header (no ambient browser cookies) | Narrow CSRF exemption on the OPS chain only after security review |
| Actuator exposing only GET `health`/`info`/`prometheus` | Keep defaults; no need to relax unsafe operations |
| Intentionally exposed `loggers`/`shutdown` | Strong auth, audit logging, network isolation, and client-matched CSRF checks |

Never call `csrf.disable()` globally to silence a `403` on `/actuator/loggers`. First diagnose whether the `403` stems from **missing CSRF token**, **missing `ROLE_OPS`**, or a **proxy rule**. Even when CSRF passes, enforce strict authorization and auditing.

## 19. Reverse Proxies, Duplicate Headers, and Early Error Responses

Clients receive the final response across a multi-hop chain:

```text
App/Actuator -> container -> internal proxy -> TLS edge/CDN -> client
```

The TLS edge can inject HSTS, strip CSP, rewrite `Cache-Control`, or return `502` before Spring ever sees the request. Verify **who owns every header** on the wire-level edge response.

### 19.1. Illustrative NGINX Configuration for an HTTPS Edge

```nginx
# Staging example: TLS edge owns HSTS.
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /path/to/staging-fullchain.pem;
    ssl_certificate_key /path/to/staging-private-key.pem;

    # Emit HSTS over HTTPS, including edge-generated error responses.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;

        # Avoid duplicating HSTS if the origin already emits one.
        proxy_hide_header Strict-Transport-Security;
    }
}
```

This is not a complete production TLS configuration—it omits TLS version/cipher hardening, certificate renewal, default catch-all virtual hosts, ACLs/mTLS, rate limits, timeouts, and forwarded-header trust boundaries. **Never expose management port `9090` through the public edge** without an explicit requirement and review.

### 19.2. NGINX `add_header` Inheritance

Using `add_header ... always` covers many error statuses (`4xx`/`5xx`), yet **any nested `location` block declaring its own `add_header` overrides inherited parent headers**. Test `200`, `302`, `401`, `403`, `404`, and `502` live rather than assuming from config files that edge errors include HSTS.

Never apply a global `Content-Security-Policy: default-src 'none'` across every path if admin HTML runs on the same host. Scope CSP to content type, and reconcile edge baseline frame headers with application policies to prevent duplicates or conflicts.

### 19.3. Watch CDN `Cache-Control` Overrides

Even when the origin emits `Cache-Control: no-store`, misconfigured CDN rules can still cache responses. Test private endpoints with User A and User B and verify `Vary` behavior. If a cache leak occurs, fixing origin headers alone will not clear already-cached objects—purge the CDN cache cleanly.

## 20. HTTP Status and Headers Do Not Always Share the Same Source

| HTTP Status | Possible Originating Layer | What to Check |
| --- | --- | --- |
| `200` health | Actuator | Minimal status payload; expected baseline headers |
| `503` health `DOWN` | Actuator | Headers and `no-store` intact; no internals leaked |
| `401` | Authentication entry point | Valid `WWW-Authenticate` or login redirect; no leaked tokens |
| `403` | Authorization / CSRF / WAF | Identify rejecting layer; no data leak |
| `404` | Unexposed endpoint, bad path, or edge | Never expose endpoints just to clear a 404 |
| `400` | HTTP firewall / request parser | Selected security chain headers might not run |
| `502`/`503` | Edge / upstream failure | Spring might not have received the request |
| `302` | Login or HTTPS redirect | Accurate `Location` host/scheme; never cache improperly |

A response missing CSP or HSTS **does not automatically mean Spring's security chain failed** if an upstream proxy rejected the request early. Equally, "it was an edge `502`" never excuses skipping baseline edge header, cache, and TLS checks.

## 21. Servlet: Testing Both Actuator and Admin with `MockMvc`

Assuming `ServletMainAndManagementSecurity` from Section 8, Actuator exposing `health,info`, and `GET /public/ping` existing, add `spring-security-test`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {
    "management.endpoints.web.exposure.include=health,info"
})
@AutoConfigureMockMvc
class ServletHeadersIntegrationTest {

    @Autowired MockMvc mvc;

    @Test
    void healthIsPublicButStillHasSecurityHeaders() throws Exception {
        mvc.perform(get("/actuator/health"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"))
            .andExpect(header().string(
                "Cache-Control", containsString("no-store")))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("frame-ancestors 'none'")));
    }

    @Test
    void ordinaryUserCannotReadActuatorInfo() throws Exception {
        mvc.perform(get("/actuator/info")
                .with(user("regular").roles("USER")))
            .andExpect(status().isForbidden())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void opsCanReadActuatorInfo() throws Exception {
        mvc.perform(get("/actuator/info")
                .with(user("operator").roles("OPS")))
            .andExpect(status().isOk());
    }

    @Test
    void opsIsNotAutomaticallyBusinessAdmin() throws Exception {
        mvc.perform(get("/admin/dashboard")
                .with(user("operator").roles("OPS")))
            .andExpect(status().isForbidden());
    }
}
```

**Conditions:** assumes health status is `UP` (returns `503` when `DOWN`), and `@AutoConfigureMockMvc` wires Spring Security filters. This exercises mock HTTP only—it does not verify separate management ports, TLS, or CDNs. `@WithMockUser` and `user(...)` supply synthetic test identities for authorization checks and never substitute for real production login verification.

### 21.1. When Actuator Does Not Expose `env`

With `management.endpoints.web.exposure.include=health,info`, `/actuator/env` must not return environment properties. Depending on matchers, fallback rules, and error mappings, the exact status may be `401`, `403`, or `404`. The security invariant is **no environment data exposed**, not necessarily an exact `404` across every configuration.

### 21.2. Do Not Assert Edge-Owned HSTS in Plain `MockMvc`

HSTS applies only to HTTPS responses. While `MockMvc` can mock `secure(true)`, it performs no TLS handshake, and if the TLS edge owns HSTS, `MockMvc` will not observe that header. Verify HSTS against public HTTPS staging.

## 22. WebFlux: Testing with `WebTestClient`

Testing `ReactiveMainAndManagementSecurity` from Section 9:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@SpringBootTest(properties = {
    "spring.main.web-application-type=reactive",
    "management.endpoints.web.exposure.include=health,info"
})
@AutoConfigureWebTestClient
class ReactiveHeadersIntegrationTest {

    @Autowired WebTestClient client;

    @Test
    void healthIsPublicWithNosniff() {
        client.get().uri("/actuator/health")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff")
            .expectHeader().valueMatches(
                "Cache-Control", ".*no-store.*");
    }

    @Test
    void regularUserCannotReadInfo() {
        client.mutateWith(mockUser("regular").roles("USER"))
            .get().uri("/actuator/info")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void opsCanReadInfoWithActuatorCsp() {
        client.mutateWith(mockUser("operator").roles("OPS"))
            .get().uri("/actuator/info")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueMatches(
                "Content-Security-Policy",
                ".*frame-ancestors 'none'.*");
    }
}
```

**Note:** `@AutoConfigureWebTestClient` binds to a mock WebFlux context rather than a real HTTP server. To test management port `9090` or Netty HTTP parsing, use `@SpringBootTest(RANDOM_PORT)` with `WebTestClient.bindToServer()` or run against an environment exposing the management port.

### 22.1. Test Actuator Links and Custom Base Paths

`EndpointRequest.toAnyEndpoint()` covers Actuator endpoint mappings including the links endpoint per its Javadoc. Whenever changing `management.endpoints.web.base-path=/manage`, test real URLs and chain matching rather than assuming Actuator always lives under `/actuator/**`.

## 23. Testing Against a Real HTTP Server, Dual Ports, and a TLS Proxy

For staging running main on `8080` and management on `9090`:

```bash
# Public main API.
curl --silent --show-error \
  --dump-header - --output /dev/null \
  'http://127.0.0.1:8080/public/ping'

# Management health: inspect both status and headers.
curl --silent --show-error \
  --dump-header - --output /dev/null \
  'http://127.0.0.1:9090/actuator/health'

# Management info: caller lacking OPS must be denied.
curl --silent --show-error \
  --dump-header - --output /dev/null \
  'http://127.0.0.1:9090/actuator/info'

# Public HTTPS admin: check certificate, Location, HSTS, and CSP.
curl --silent --show-error \
  --dump-header - --output /dev/null \
  'https://app.example.test/admin/dashboard'
```

These commands send no real credentials. When testing operator auth, use test identities with safe secret injection, never printing `Authorization`, cookies, or CSRF tokens into console or CI logs. Never pass `--insecure` to mask certificate failures.

### 23.1. Comparing Header Inventories Across Hops

| Check | Main Origin | Management Origin | TLS Edge |
| --- | --- | --- | --- |
| Target TCP port | 8080 | 9090 | 443 or ingress port |
| `X-Content-Type-Options` | Main chain policy | Management chain/context policy | Unmodified? |
| `Cache-Control` | Private `no-store` | Operational `no-store` | Shared-cache bypassed? |
| `Content-Security-Policy` | Admin HTML policy | JSON/ops policy if applied | Any conflicting duplicates added? |
| HSTS | Absent if origin is HTTP | Absent if management is HTTP | Present and exact on public HTTPS |
| CORS | Frontend allowlist | OPS UI allowlist or off | No wildcard auth |
| Auth | `APP_ADMIN` / user | `OPS` / machine | No bypass or misforwarded identity |
| Errors | `401`/`403`/`404` | `401`/`403`/`503` | `502`/`503` keep baseline headers |

### 23.2. Test from an Untrusted Network

From a client outside the management network, attempt to reach port `9090`. It must be blocked at the network layer or strictly denied by auth policy, depending on architecture. Simply picking "a port other than `8080`" does not close access from the Internet.

### 23.3. Test Kubernetes Probes on the Main Port

When `management.endpoint.health.probes.add-additional-paths=true` is enabled, test `/livez` and `/readyz` on port `8080`. If a fallback `denyAll` returns `403`, permit only the additional health paths after review—**never** expose `/**` or `/actuator/**` publicly.

## 24. Troubleshooting Header Conflicts

| Symptom | Possible Cause | Investigation Path |
| --- | --- | --- |
| Main API sends `nosniff`, Actuator does not | Separate chain/context or edge stripping | Verify active chain, port, and final headers |
| Actuator health `200` lacks cache headers | `ignoring` bypass or controller/proxy override | Trace response origin |
| Actuator `info` returns `200` anonymously | Overbroad `permitAll` or Boot auto-config backoff | Inspect custom chains and `EndpointRequest` |
| Admin HTML fails to load JS | Overly strict `default-src 'none'` CSP | Check browser console and duplicate policies |
| HTTPS `502` lacks HSTS | Edge-generated error skipped Spring | Inspect NGINX `add_header ... always` inheritance |
| Duplicate HSTS with differing `max-age` | Edge and Spring both emit HSTS | Remove one owner and verify final headers |
| HTTP management emits HSTS | Header emitted over plain HTTP transport | Browsers ignore HSTS over HTTP |
| `403` on Actuator `PUT`/`POST` | CSRF rejection or missing `ROLE_OPS` | Distinguish security exception cause |
| `/livez` returns `403` | Additional probe path omitted from main chain | Match `EndpointRequest` additional paths |
| Metrics cached by CDN | Missing `no-store` or CDN bypass rule | Fix CDN cache rules/headers and purge |
| Business admin reads Actuator info | Merged roles or exposed management route | Separate `OPS` and `APP_ADMIN`, exposure, and ACLs |
| `Set-Cookie` leaks to management port | Same-host cookies ignore TCP ports | Separate hostnames, auth mechanisms, or cookie scope |
| CORS failure in browser ops UI | CORS disabled, preflight auth failure, or edge stripping | Test `OPTIONS` with `Origin` and follow-up request |
| `404` on `env` after hardening | Endpoint unexposed | Expected behavior; never expose it to "fix" 404 |
| Management health `OK` while main app fails | Separate web context/port | Verify probes on the main port |

## 25. Regression Test Matrix

| ID | Request / Scenario | Security Expectation |
| --- | --- | --- |
| R01 | `GET` main public endpoint | Expected response, baseline headers present |
| R02 | `GET` main private anonymous | `401` or login redirect, no data leaked |
| R03 | `GET` private authorized user | `no-store` and tenant authorization enforced |
| R04 | `GET` admin HTML without `APP_ADMIN` | `401`/`403`, no private HTML leaked |
| R05 | `GET` admin HTML with `APP_ADMIN` | Expected CSP, frame protection, `no-store` |
| R06 | `OPS`-only user calls business admin | `OPS` does not imply `APP_ADMIN` |
| R07 | Anonymous `health` | Minimal aggregate status on permitted networks |
| R08 | `health` while `DOWN` | `503` valid, no internal details leaked |
| R09 | Anonymous `info` | Blocked per policy |
| R10 | `OPS` calls `info` | Succeeds with expected headers |
| R11 | `APP_ADMIN` calls Actuator without `OPS` | `APP_ADMIN` does not imply `OPS` |
| R12 | Unexposed `env`/`heapdump` | Zero data leaked |
| R13 | Authorized Prometheus scraper | Identity, network isolation, `no-store` verified |
| R14 | Unenabled Actuator write operations | Action rejected |
| R15 | Cookie-based Actuator write missing CSRF | Blocked by CSRF per policy |
| R16 | Main/management on same port | Correct matcher order and fallback chain |
| R17 | Main/management on split ports | Each listener enforces its policy |
| R18 | Management port probed from external network | Never reachable beyond intended network |
| R19 | `/livez`, `/readyz` on main port | Probes permitted narrowly without exposing APIs |
| R20 | HTTPS app | Single HSTS owner, valid TLS |
| R21 | Plain HTTP to edge | Intentionally redirected or rejected |
| R22 | Admin HTML CSP | Not broken by unintended edge `default-src 'none'` |
| R23 | JSON/metrics `Content-Type` | Accurate media type plus `nosniff` |
| R24 | `401`/`403` responses | No leaked tokens/PII; appropriate headers |
| R25 | Edge `502` | Baseline edge error headers without needing Spring chain |
| R26 | Frontend CORS | Does not expose management CORS |
| R27 | OPS browser CORS | Approved origins/methods only; still authenticated |
| R28 | Cookie on shared hostname across ports | Ports never relied upon for isolation |
| R29 | CDN with User A / User B | Zero shared caching of private payloads |
| R30 | Boot/Security/NGINX upgrade | All invariants remain true |

Asserting "status is not 200" alone is insufficient: also verify **sensitive handlers did not execute** and credentials or private data were neither reflected nor cached.

## 26. Deployment, Canary, and Rollback

1. Inventory web contexts, exposed Actuator IDs, ops/admin roles, public domains, TLS termination points, and header owners.
2. Pin Boot/Security versions and verify Servlet vs. Reactive runtime.
3. Enforce minimal exposure, network ACLs, OPS authentication, and `denyAll` fallback.
4. Tailor CSP for admin HTML (starting in Report-Only) rather than forcing one rigid CSP across JSON endpoints.
5. Designate a single HSTS owner and ensure `no-store`/`nosniff` on security-chain responses.
6. Run `MockMvc`/`WebTestClient` tests, then test live main/management HTTP ports and edge HTTPS.
7. Verify `200`/`401`/`403`/`404`/`503`/`502`, TLS, caching, cookies, CORS, CSP, and `no-store`.
8. Canary deploy and monitor CSP violations, probe failures, authn/authz errors, unexpected cache hits, and duplicate headers.
9. Fix errors at the **right layer**—matchers, management context, proxy headers, CSP, CORS, or session policy—never globally disabling security filters.
10. Clean up temporary relaxations while preserving audit logs and negative regression tests.

Halt rollout immediately if management data becomes anonymously reachable, one user receives another user's cached response, or a non-`OPS` caller triggers a mutating management operation.

## 27. Hands-On Exercise

A Spring Boot 3.5 service exposes `/api/**` and `/admin/**`, with Actuator moved onto port `9090`. `/admin/dashboard` serves HTML with JavaScript. Prometheus scrapes metrics over a private network. NGINX terminates TLS, adds HSTS, and applies `Content-Security-Policy: default-src 'none'` globally. After deployment, the admin UI renders blank, management health lacks `nosniff`, metrics get cached, and a business admin reads Actuator `info`.

### Tasks

1. Contrast business admin vs. Actuator management and diagram header flows per port.
2. Configure exposure strictly to `health,info,prometheus` alongside network and OPS auth controls.
3. Implement two Servlet security chains using `EndpointRequest` and a deny-by-default main chain.
4. Implement the WebFlux equivalent using the proper reactive packages.
5. Explain how `permitAll()` on `health` differs from `web.ignoring()`.
6. Designate the HSTS owner and refine the global CSP so admin HTML receives a working policy.
7. Enforce `no-store` on private, admin, and metrics responses while permitting caching on immutable hashed static assets.
8. Verify `Content-Type`/`nosniff` and iframe clickjacking protections.
9. Separate app CORS from Actuator CORS; test `OPTIONS` and `Origin` handling.
10. Distinguish CSRF `403` from authorization `403` on mutating Actuator calls.
11. Write `MockMvc` tests for health headers, `OPS` `info` access, ordinary user denial, and denying `OPS` on business admin.
12. Write matching `WebTestClient` tests.
13. Test the main port, management port, and HTTPS edge using `curl`.
14. When additional probe paths are enabled, verify `/livez` and `/readyz` on the main listener.
15. Distinguish edge `502` responses from Spring errors and inspect NGINX `add_header ... always`.
16. Verify session cookies are not port-scoped.
17. Build a regression matrix, monitoring alerts, and rollback plan.

### Guided Solution Hints

- Exposure is distinct from authorization; combine network isolation, `ROLE_OPS`, and response header policies.
- Each security chain owns its own header writers; port `9090` may run a separate management web context.
- HSTS applies by hostname/HTTPS with a single owner and no duplicates.
- Admin HTML needs an app-compatible CSP; Actuator JSON CSP never substitutes for authn/authz.
- Keep `no-store` on private data and metrics; allow caching explicitly for fingerprinted static assets.
- When `/livez` runs on the main port, explicitly verify main-chain matchers.
- Never disable CSRF globally to clear a single `403`.
- Headers on NGINX `502` responses must be guaranteed at the edge because Spring never handles the request.

## 28. Acceptance Checklist

- [ ] Inventoried main APIs, business admin UI, and all Actuator/custom management endpoints.
- [ ] Verified Boot/Security versions and Servlet vs. WebFlux runtime.
- [ ] Management exposure minimized to actual requirements; `*` avoided.
- [ ] `OPS` and `APP_ADMIN` roles strictly separated without unintended overlap.
- [ ] `EndpointRequest` chain and deny-by-default main fallback configured.
- [ ] Health endpoint not excluded via `ignoring` if security headers are required.
- [ ] Split-port setup tested against the actual management context and listener.
- [ ] Management port verified unreachable outside authorized networks.
- [ ] Health details restricted to authorized callers; `503` reflects `DOWN` state cleanly.
- [ ] Main `/livez` and `/readyz` probes tested if enabled.
- [ ] `no-store` applied to private/admin/operational data with CDN shared-cache bypass.
- [ ] Immutable hashed static assets given dedicated cache policies without disabling the global baseline.
- [ ] `X-Content-Type-Options` and `Content-Type` validated across JSON, HTML, metrics, and downloads.
- [ ] Admin HTML protected with tailored CSP and anti-framing headers.
- [ ] No conflicting duplicate CSP injected by the edge.
- [ ] Single explicit HSTS owner verified over trusted HTTPS.
- [ ] `Forwarded` and `Host` headers controlled by proxy; spoofed client headers rejected.
- [ ] App CORS and Actuator CORS handled independently without credentialed wildcards.
- [ ] Cookie-based unsafe requests protected by CSRF.
- [ ] Cookies configured with `Secure`/`HttpOnly`/`SameSite`; ports never used as an isolation boundary.
- [ ] Verified via `MockMvc` or `WebTestClient` matching the runtime stack.
- [ ] Tested against real HTTP server, management port, and public HTTPS reverse proxy.
- [ ] Security headers inspected across `401`, `403`, `404`, `503`, `502`, and error responses.
- [ ] Logs and metrics scrubbed of session cookies, bearer tokens, CSRF tokens, and PII.
- [ ] Canary rollout, exposure/cache-leak alerting, and rollback plan ready.

## References

- [Spring Boot 3.5 — Actuator Endpoints, Exposure, and Security](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): defaults, `EndpointRequest`, CORS, CSRF, and health probes.
- [Spring Boot 3.5 — Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html): management port, address, base path, and SSL.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): Actuator, endpoint CORS/exposure, and health settings.
- [Spring Boot 3.5 — Servlet `EndpointRequest` Javadoc](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/autoconfigure/security/servlet/EndpointRequest.html): Servlet endpoint matching.
- [Spring Boot 3.5 — Reactive `EndpointRequest` Javadoc](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/autoconfigure/security/reactive/EndpointRequest.html): Reactive matching and additional paths.
- [Spring Security 6.5 — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/headers.html): caching, `nosniff`, HSTS, frame protection, and CSP.
- [Spring Security 6.5 — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/headers.html): WebFlux header equivalents.
- [Spring Security — Servlet HTTP Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): security chains, request matching, and deny-by-default.
- [Spring Security — Reactive HTTP Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): exchange matching and reactive authorization.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): session/browser unsafe methods.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): WebFlux CSRF.
- [Spring Framework — `MockMvc`](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html): Servlet MVC integration tests.
- [Spring Framework — `WebTestClient`](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): Reactive client and integration testing.
- [NGINX — `ngx_http_headers_module`](https://nginx.org/en/docs/http/ngx_http_headers_module.html): `add_header`, `always`, and inheritance.
- [NGINX — `ngx_http_proxy_module`](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, `proxy_set_header`, and `proxy_hide_header`.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797.html): HSTS hostname semantics.
- [MDN — `Content-Security-Policy`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy): multiple policies, `frame-ancestors`, and browser enforcement.
- [MDN — `Cache-Control`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Cache-Control): `no-store` and caching semantics.
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html): header purpose and deployment.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authentication, exposure, and authorization.
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): CSP implementation patterns.
