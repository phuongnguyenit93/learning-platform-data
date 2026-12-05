# Coordinating Application Policy with CDNs, Proxies, and Gateways

In the **Operations and Monitoring** chapter of **SPRING_SECURITY_HTTP_PROTECTION**, this lesson focuses on a frequent cause of post-deployment security incidents: **each HTTP processing layer interprets or enforces policy differently**. A Spring Security app may already have CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection properly configured; yet a CDN, reverse proxy, load balancer, or API gateway can still rewrite URLs, cache responses, inject headers, or block requests before the application sees them.

The goal is not cramming every rule into one layer, but defining **who owns each policy, where trust boundaries lie, what metadata must pass through intact, and how to verify the final response at the browser**. These principles apply to both Spring MVC/Servlet and Spring WebFlux/Reactive applications, even though configuration APIs and infrastructure behavior differ.

After completing this lesson, you will be able to:

1. Build an ownership matrix across CDN, proxy, gateway, and Spring Security for TLS, forwarding, CORS, CSP, HSTS, caching, cookies, CSRF, and rate limiting.
2. Explain the impact of `Forwarded`/`X-Forwarded-*` on HTTPS detection, redirects, cookies, and security decisions, and establish a trusted-proxy boundary.
3. Prevent shared-cache data leaks, blocked CORS preflights, overwritten security headers, and inconsistent path interpretation across layers.
4. Test the full browser-to-origin path and design logs/metrics to diagnose failures at the exact originating layer.

## 1. Which Layers Does a Request Traverse?

Consider an admin portal at `https://app.example.com` whose frontend calls an API at `https://api.example.com`. A typical path looks like:

```mermaid
flowchart LR
    B["Browser"] --> C["CDN / Edge WAF"]
    C --> P["Reverse proxy / Load balancer"]
    P --> G["API Gateway"]
    G --> S["Spring Security (Servlet / Reactive)"]
    S --> A["Controller / Handler / Service"]
    A --> S
    S --> G
    G --> P
    P --> C
    C --> B
```

This is an illustrative topology; not every system has all four intermediary tiers. A CDN may respond directly from cache or WAF; a gateway may enforce authentication and return `401` before reaching Spring Security; a proxy may alter scheme or host; the browser observes only the **final response after every hop**.

Example initial login request:

```http
GET /login HTTP/2
Host: app.example.com
```

Yet Spring Boot behind a proxy may receive:

```http
GET /login HTTP/1.1
Host: app-internal:8080
X-Forwarded-Host: app.example.com
X-Forwarded-Proto: https
```

If the application **ignores** this proxy-verified metadata, it may generate redirects to `http://app-internal:8080/login`, fail to recognize HTTPS, or misconfigure cookie attributes. If the application **trusts client-supplied headers**, attackers can spoof host, scheme, or IP address. Both sides must be configured in sync.

## 2. Ownership Matrix: Every Policy Has One Primary Owner

| Policy | Suggested Primary Owner | Role of Remaining Layers |
|---|---|---|
| TLS, HTTPS redirects, certificates | Edge/proxy receiving public connections | App receives true external scheme and protects links/redirects; internal hops use TLS/mTLS if threat model requires. |
| HSTS | One owner managing public HTTPS responses (usually edge) | Spring Security emits HSTS only if delegated; both reconcile a single consistent policy. |
| CORS | One owner per API/path (Spring or gateway) | Other layers forward preflight, preserve `Origin` and `Vary`, and never inject duplicate `Access-Control-Allow-Origin`. |
| CSRF | Application managing sessions and state mutations | Gateway/proxy forwards cookies, request method, and token headers/bodies intact; never disable backend checks due to edge rules. |
| Authorization/method security | Spring Security alongside business services | Gateway may pre-authenticate yet never replaces fine-grained authorization on private resources. |
| CSP, framing policy, security headers | App owning HTML UI; edge owns explicitly delegated headers | Never inject or overwrite unconditionally; preserve dynamic CSP nonces and reconcile duplicates. |
| Caching authenticated data | App classifies data and emits `Cache-Control`; CDN enforces bypass | CDN excludes private paths, cookies, and `Authorization`; test public responses for unintended caching. |
| Sessions/cookies and logout | Backend/IdP owning authentication | Edge preserves `Set-Cookie`, `Cookie`, `SameSite`, `Secure`, `Domain`, `Path`; never caches login/logout responses. |
| URL/method checks and WAF | Edge filters early; Spring `HttpFirewall` guards filter-chain entry | Both agree on path decoding/normalization and HTTP methods; final permissions remain enforced in-app. |
| Rate limiting/DDoS protection | Edge/gateway for broad traffic; app for business limits | Trust client IPs only from verified proxy hops; track `429` and blocks per layer. |
| Trace IDs, logs, alerts | Shared operational convention | Each layer propagates the same correlation ID and adds `decision_source`; never log tokens, cookies, or sensitive data. |

**Operational principle:** the policy owner maintains source configuration, tests, and rollbacks. Another layer may add defense-in-depth controls, provided it proves it does not alter the original decision semantics.

## 3. Trust Boundary for `Forwarded` and `X-Forwarded-*`

### 3.1. Which Headers Matter?

| Header | Information Carried | Misconfiguration Consequences |
|---|---|---|
| `Forwarded` (RFC 7239) | `for`, `proto`, `host` in standard syntax | Scheme/host/client spoofing if client-supplied values are trusted. |
| `X-Forwarded-Proto` | Public scheme, e.g., `https` | HTTP redirects, missing HSTS, or wrong cookie attributes. |
| `X-Forwarded-Host` / `X-Forwarded-Port` | Client-facing host and port | Broken absolute URLs, password-reset links, or OAuth redirect URIs. |
| `X-Forwarded-For` | Client IP and traversed proxy chain | Rate limits, audits, and IP allowlists bypassed if a spoofed IP is picked. |
| `X-Forwarded-Prefix` | Path prefix when gateway mounts app under `/portal` | Links, redirects, or cookie paths mismatch public URLs. |

`Forwarded` and `X-Forwarded-*` are **declarative request headers** carrying no built-in signature or proof of origin. Any user can send:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example
X-Forwarded-For: 127.0.0.1
```

If a backend is exposed directly to the internet, or a proxy passes arbitrary client headers through and the backend reads the first value, every scheme, host, or IP-based control can be tricked.

A **trust-boundary contract** should include:

1. Block direct internet access to the origin; permit connections only from known proxies/gateways.
2. At the first **trusted** boundary, strip or overwrite client-supplied forwarding headers; with chained proxies, define explicitly which proxy appends what.
3. Derive client IP cleanly from trusted proxy hops; never blindly pick the leftmost IP in `X-Forwarded-For`.
4. Enable Spring forwarded-header processing only after ingress paths into the app are restricted and normalized.
5. Restrict public `Host` values to an allowlist; never use arbitrary `X-Forwarded-Host` values to construct sensitive links.

### 3.2. Version-Dependent Spring Boot Configuration

In **Spring Boot 3.x**, once infrastructure guarantees trustworthy forwarded headers, enable Spring Framework's handler:

```properties
# Spring Boot 3.x
server.forward-headers-strategy=framework
```

With this setting, Spring Framework uses `ForwardedHeaderFilter` on Servlet or `ForwardedHeaderTransformer` on Reactive. Alternatively, `native` lets the container/web server handle it when fully supported.

In **Spring Boot 4.x**, the property key changed:

```properties
# Spring Boot 4.x
server.request.header.forwarded.strategy=framework
```

Boot 4.x also provides `web-server` where supported by the web server. **Never copy Boot 3.x property keys into Boot 4.x without verifying the version.** Regardless of choice, never manually register a duplicate filter alongside Boot's auto-configured mechanism, or forwarded headers get processed twice.

For example, in **Spring MVC/Servlet** behind a TLS-terminating reverse proxy: `request.getScheme()`, `request.isSecure()`, redirect URLs, and Spring Security `HeaderWriter`s must observe the public `https` scheme once handled properly. In **Spring WebFlux**, verify analogously via `ServerWebExchange.getRequest().getURI()` and request metadata after `ForwardedHeaderTransformer` runs.

> **Note:** Setting `server.forward-headers-strategy=framework` or its Boot 4 equivalent **does not turn an untrusted proxy into a safe one**. Stripping/overwriting spoofed headers must be enforced at ingress and network access controls.

### 3.3. Single-Tier Public Edge Proxy Example

The NGINX snippet below illustrates only a proxy **receiving HTTPS connections directly from clients**, not sitting behind another CDN:

```nginx
location / {
    proxy_pass http://spring_internal;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-Port $server_port;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header Forwarded "";
}
```

Here `$remote_addr` is the peer IP connecting to the proxy; overwriting `X-Forwarded-For` prevents trusting client-injected values. When a **CDN sits in front of NGINX**, `$remote_addr` becomes the CDN's IP. In that topology, configure NGINX to extract the client IP from **trusted CDN IP ranges** and the appropriate header before forwarding; do not copy the snippet above assuming it always yields the real client IP. These directives also do not replace TLS, upstream, timeout, or network-limit configs needed in production.

## 4. HSTS, HTTPS, and Cookies When TLS Terminates at a Proxy

### 4.1. HSTS Takes Effect in the Browser

Example HSTS policy:

```http
Strict-Transport-Security: max-age=31536000
```

Browsers remember HSTS only from **valid HTTPS responses**; sending it over HTTP does not make HTTP secure. If the edge already manages HSTS for the public hostname, the app may not need to emit it again. If Spring Security emits HSTS, the proxy must pass responses through and Spring must detect HTTPS accurately, because Spring Security's default HSTS writer emits the header only on requests considered secure.

Never add `includeSubDomains` or `preload` reflexively just to "turn security up to max". First verify all covered subdomains serve valid HTTPS, share operational control, and have a long-term transition plan. Avoid conflicting HSTS policies emitted simultaneously by CDN and application.

### 4.2. Verifying Cookies After Passing Every Layer

A session-based app typically responds with:

```http
Set-Cookie: JSESSIONID=...; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Cookie values are illustrative only — never write real session IDs into logs or docs. When verifying:

- `Secure`: authentication cookies travel only over HTTPS; cookie generation must reflect the public connection.
- `HttpOnly`: page scripts cannot read the auth cookie, though this does not replace CSRF protection.
- `SameSite`: choice must match login flows, callbacks, cross-site POSTs, and product needs; `SameSite=None` requires `Secure` in modern browsers.
- `Domain`/`Path`: restricts where browsers send cookies. A proxy rewriting a `/portal` prefix to `/` can break scope if cookie paths aren't designed around public URLs.
- `__Host-`-prefixed cookies require `Secure`, `Path=/`, and **no `Domain`**; you cannot "fix" them by arbitrarily adding `Domain`.

Never configure edge rules that strip `Set-Cookie` on login/logout responses. Also never assume `Set-Cookie` alone guarantees cache bypass: CDN rules can override provider defaults.

### 4.3. CSRF, Callbacks, and Logout Must Follow Consistent Policy

CDNs/proxies must forward HTTP methods, cookies, and headers such as `X-CSRF-TOKEN` or `X-XSRF-TOKEN` intact when used. State-changing POSTs remain protected by Spring Security CSRF in cookie/session architectures. Never `permitAll` `POST /logout` or disable CSRF simply to get past a WAF rule.

For OAuth2/OIDC logins, public redirect URIs and scheme/host behind the proxy must match Identity Provider settings. Callbacks use `state`/`nonce` and cookies with matching `SameSite` policies. On login loops, inspect cookie retention, `X-Forwarded-Proto`, redirect URIs, and path rewrites before changing authentication code.

## 5. Coordinating CORS Across Browser, Gateway, and Spring Security

### 5.1. CORS Is Not a Backend Authorization Mechanism

A frontend at `https://app.example.com` calling `https://api.example.com` is **cross-origin**. Browsers may send a preflight ahead of the actual request:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

A valid response when the origin is permitted:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: content-type,x-csrf-token
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Preflights typically **carry no login cookie**; if the gateway or Spring tries to authenticate them like regular data requests, the browser gets `401`/`403` before ever sending POST. Spring Security integrates CORS before authentication specifically to handle this.

When credentials (cookies, `Authorization`, or client certs) are used, responses must never pair `Access-Control-Allow-Origin: *` with `Access-Control-Allow-Credentials: true`. Allow only explicit origins; when reflecting an approved dynamic origin, emit `Vary: Origin`. If preflights are cached at a CDN, cache keys must also incorporate **requested method** and **requested headers** whenever policies vary by them.

**CORS does not replace authentication, authorization, or CSRF.** `Origin` is not proof of user identity; non-browser HTTP clients ignore browser CORS constraints completely.

### 5.2. Choose One Layer to Own CORS Responses

Two common patterns:

1. **Spring Security owns CORS:** gateway forwards `OPTIONS` and required headers; Spring validates origin/method/headers; proxies never inject conflicting `Access-Control-Allow-*` headers.
2. **Gateway owns CORS:** gateway checks the allowlist and answers preflights at the edge; Spring still authenticates and authorizes **actual requests**. Ensure gateway rules cover every path/method/tenant accurately and backend does not emit a second CORS header set.

Mixing both — e.g., `add_header Access-Control-Allow-Origin *` on a proxy while the app returns a specific origin — causes browsers to see **two `Access-Control-Allow-Origin` values** and reject the response.

### 5.3. CORS Example in Spring Security Servlet

If Spring owns the policy for `/api/**`, a Java DSL setup alongside existing authentication might look like:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ApiCorsSecurityConfig {

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated());

        // Keep authentication and CSRF mechanisms appropriate for the real application.
        return http.build();
    }
}
```

With the `CorsConfigurationSource` above, Spring handles preflights at the exact point supported by Spring Security. In apps with multiple `SecurityFilterChain`s, bind CORS sources explicitly per chain or via `cors.configurationSource(...)`; never assume Spring auto-picks cleanly among multiple beans.

### 5.4. Reactive/WebFlux Equivalent

In WebFlux, `ServerHttpSecurity` uses Reactive APIs distinct from Servlet; condensed example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

class ReactiveCorsSecurityConfig {

    @Bean
    CorsConfigurationSource reactiveCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.addAllowedOrigin("https://app.example.com");
        cors.addAllowedMethod("GET");
        cors.addAllowedMethod("POST");
        cors.addAllowedHeader("Content-Type");
        cors.addAllowedHeader("X-CSRF-TOKEN");
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
        ServerHttpSecurity http, CorsConfigurationSource reactiveCorsSource) {

        return http
            .cors(cors -> cors.configurationSource(reactiveCorsSource))
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/actuator/health").permitAll()
                .anyExchange().authenticated())
            .build();
    }
}
```

This illustrates only the **CORS integration point**; add authentication, session, and CSRF per your architecture. If the gateway handles preflights, the app need not duplicate CORS headers, yet you must still prove real requests pass through the protected filter chain.

## 6. CDN Caching and User Data

**Data leakage via shared caches** is a severe defect in CDN-backed systems. Example:

1. Alice logs in and calls `GET /api/me`.
2. The origin returns Alice's personal data.
3. A `cache everything` rule or incomplete cache key makes the CDN store that response under `/api/me`.
4. Bob requests the same URL and receives Alice's copy from the edge without any request ever reaching Spring Security.

Here `@PreAuthorize`, `SecurityFilterChain`, and app-side session validation **never get a chance to run** on a cache hit. Protect both origin cache headers and edge cache rules.

### 6.1. Classifying Responses Before Setting TTLs

| Response Type | Suggested Header | CDN Handling |
|---|---|---|
| HTML/JSON with authenticated data, account pages, `/api/me` | `Cache-Control: no-store` | Bypass; zero shared-cache hits for private content. |
| Login, logout, OAuth2 callbacks, token refresh, CSRF-token responses | `Cache-Control: no-store` | Never cache; preserve full cookies and redirects. |
| Content-hashed static assets (`app.8bc123.js`) | `Cache-Control: public, max-age=31536000, immutable` when filenames change per build | Long cache allowed; purge/roll out by version. |
| SPA HTML shell | Typically `no-cache` or short TTL matching deploy mechanics | Avoid long caching that leaves users holding HTML referencing deleted assets. |
| Truly public APIs independent of cookies/`Authorization` | Cache per designed TTL and cache key | Audit `Vary`, queries, methods, hosts, and any tenant-specific data. |

Distinguish directives carefully:

- `no-store`: instructs caches **never to store** the response (suited for sensitive data).
- `private`: permits only **private caches** to store; unsuitable if policy forbids disk caching in browsers.
- `no-cache`: **may still store** the response, requiring revalidation before reuse.
- `public`/`s-maxage`: permits shared caches to store content that must not be shared; enable only after confirming data is public.

Spring Security writes anti-cache headers by default for app responses, yet whenever the app emits custom `Cache-Control` or a gateway/CDN overrides it, verify the final result. **Never rely on headers alone** if a CDN rule forces caching regardless of origin directives. Also never assume `Authorization` requests or `Set-Cookie` responses cause every CDN to auto-bypass: behavior depends on vendor config.

### 6.2. `Vary` and Cache Keys Must Align

When `Access-Control-Allow-Origin` varies by `Origin`:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

This tells caches that a response for `Origin: https://app.example.com` may differ from another origin's. For preflights varying by method and headers, use:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Some CDNs have **custom cache keys or limited `Vary` support**. Configure actual cache keys appropriately rather than assuming `Vary` alone keeps things safe. For authenticated data, prefer bypassing shared caches altogether over attempting to partition caches by `Cookie` or `Authorization` unless tightly designed and reviewed.

### 6.3. Special Response Groups

- **CSP with per-request nonces:** never cache nonce-bearing HTML in a way that serves one user's nonce to others; verify cache policies and nonce generation.
- **`Set-Cookie` on cacheable responses:** check explicitly whether the CDN caches bodies, strips headers, or replays `Set-Cookie`; avoid session leaks or shared sessions.
- **`Clear-Site-Data` after logout:** never let a CDN cache or replay a response carrying storage-clearing headers, or unrelated users' storage could be wiped.
- **Error responses `401`/`403`/`429`:** define explicit TTLs and cache keys; never shared-cache responses carrying user-specific details.

## 7. Security Headers: Standardize What the Browser Sees

### 7.1. Never Check Only at the Origin

Suppose the app emits:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
```

A CDN might strip CSP, change `frame-ancestors`, or append a second CSP. With **multiple CSP headers**, browsers enforce all policies concurrently; an extra stricter policy can break legitimate scripts, styles, or iframes. Never assume the last policy "overwrites" earlier ones like an ordinary config variable.

Pick one place to emit **CSP for dynamic HTML**, since the app knows the required scripts, nonces, hashes, and frame integrations. The edge may manage system-wide static headers under a clear contract. `X-Frame-Options` must align with `frame-ancestors`: for example, `DENY` blocks legacy embedding even when CSP specifically allows it, causing cross-browser discrepancies.

### 7.2. Distinguishing Headers by Resource Type

| Header | Typical Placement | CDN/Gateway Considerations |
|---|---|---|
| `Strict-Transport-Security` | Layer emitting public HTTPS responses | Ensure no conflicting values between edge and app; evaluate subdomains. |
| `Content-Security-Policy` | Web app serving HTML | Account for nonces/hashes, iframes, CDN domains; avoid accidental second tightening policy. |
| `X-Content-Type-Options` | App or edge | `nosniff` needs accurate `Content-Type`, especially for JS/CSS. |
| `X-Frame-Options` / CSP `frame-ancestors` | App owning embedding policy | Never open to all domains; verify compatibility logic. |
| `Referrer-Policy` | App or edge | Align with navigation requirements and URL sensitivity. |
| `Cross-Origin-Opener-Policy`, `Cross-Origin-Embedder-Policy`, `Cross-Origin-Resource-Policy` | App understanding resource relationships | Can affect popups, iframes, OAuth, and CDN assets; test full flows. |
| `Permissions-Policy` | App/web platform | Verify camera, microphone, geolocation, and iframe permissions are intentional. |

**Proper verification:** compare origin headers (tested on the internal network) against headers **on public URLs** after CDN and gateway traversal. Headers observed by the browser are what govern browser-side policies.

## 8. WAF, Gateway Routing, and `StrictHttpFirewall`

### 8.1. Inconsistent URL Decoding and Normalization

A URL can mutate across layers:

```text
/api/admin%2Fusers
/api//admin/users
/api/admin;flag=1/users
/api/%2e%2e/admin
```

A CDN might decode `%2F`, a proxy might collapse `//`, a gateway might rewrite prefixes, and the Spring Servlet container might derive a `servletPath` differing from what the WAF inspected. Whenever the **authorization layer** and **request-handling layer** see different paths, path-based rule bypasses arise.

Spring Security Servlet uses `HttpFirewall` to inspect requests entering `FilterChainProxy`. `StrictHttpFirewall` rejects anomalous URLs by default, such as encoded slashes, semicolons, or unnormalized paths. When encountering `RequestRejectedException`, inspect the raw request and every rewrite before loosening the firewall. Never enable `setAllowUrlEncodedSlash(true)` or semicolons just to "stop 400s" without proving every layer interprets URLs identically.

**Implementation principles:**

- Define one canonical public path and exact backend rewrite; in trace logs, record both **public** and **post-rewrite** paths in a safe format.
- Never let the edge match `/admin` with a different expression than Spring's matcher.
- Check incoming HTTP methods: WAF, gateway, and `StrictHttpFirewall` must agree on required `GET/POST/PATCH/DELETE/OPTIONS`.
- If a route needs special features like matrix variables or encoded paths, redesign the API to eliminate ambiguity before considering firewall customization.
- Keep service/method-level authorization active for sensitive resources even when the gateway pre-authenticates.

### 8.2. Rate Limiting and Real Client IPs

The edge may rate-limit by IP, the gateway by API key, and the app by account or business operation. These are **three distinct keys** and are not mutually exclusive.

For instance, if Spring reads spoofed `X-Forwarded-For` values for rate limiting, attackers can rotate the header to evade limits. Use client IPs only after trusted proxies normalize them and direct origin access is blocked at the network level. In logs, record each layer's block decision alongside response status (typically `429`) and request ID; never assume every `403` came from Spring Security.

### 8.3. Protocols Using HTTP Upgrades

For **WebSocket/STOMP**, the gateway must support `Upgrade` and forward handshake headers/cookies; WebSocket `Origin` policies and STOMP authentication require separate verification rather than treating browser CORS as sufficient protection. For SSE/streaming, proxy timeouts and response buffering can disrupt long-lived connections and session state. Test these specialized flows over the real public path.

## 9. Login Sessions in Multi-Instance Architectures

Even when all headers are right, load balancers shifting requests across nodes can still break flows:

```mermaid
flowchart TB
    B["Browser + JSESSIONID"] --> L["Gateway / Load balancer"]
    L --> A["Spring instance A"]
    L --> C["Spring instance B"]
    A <--> D["Shared session store (if used)"]
    C <--> D
```

If HTTP sessions live **in-memory per instance**, the next request landing on another node loses the session. Use sticky sessions where appropriate, or Spring Session with a shared session store when failover and horizontal scaling are needed. Session design must align with revocation/logout, login session ID rotation, and cookie policies on public hostnames.

With stateless JWTs, node hops depend less on session stores, yet you must still manage access tokens, refresh tokens, TTLs, and revocation. Gateway JWT signature verification does not replace service-level data authorization. Never let shared caches store one account's response simply because the endpoint uses Bearer tokens.

For CSRF tokens, ensure tokens stay bound to their corresponding session or cookie and pass intact through proxies; dropped `X-CSRF-TOKEN` headers or clients getting a token from node A and posting to node B produce hard-to-diagnose `403`s.

## 10. Layer-by-Layer Observability and Diagnostics

### 10.1. Core Fields Needed in Logs

Every layer should propagate a unified identifier such as `traceparent` (W3C Trace Context) or a controlled internal request ID, recording:

| Data Group | Examples | Purpose |
|---|---|---|
| Request | timestamp, method, public host, public path, normalized/rewritten route | Confirm requests hit intended routes. |
| Layer decision | `layer=edge`, `layer=gateway`, `layer=app` and `decision=allow/deny/cache` | Know which layer actually emitted the response. |
| Outcome | status, latency, upstream status, cache status, retry count | Separate WAF `403`, auth `401`, CSRF `403`, and upstream `502`. |
| Policy headers | policy version/ID, **normalized** CORS origin, CSP report ID, cache policy ID | Catch policy version changes causing regressions. |
| Safe auth metadata | auth scheme, authenticated yes/no, bounded/hashed principal ID if needed | Tie failures to sessions without leaking secrets. |
| Correlation | trace ID, edge request ID, gateway request ID, app request ID | Trace across distributed tiers. |

Never log raw `Authorization`, `Cookie`, `Set-Cookie`, CSRF tokens, raw session IDs, access tokens, refresh tokens, or sensitive payloads. When investigating CORS, log controlled hosts/origins and strip unneeded queries/userinfo.

Useful metrics include: preflight pass/fail rates by origin and method; `401/403/429` by layer; `RequestRejectedException` by reason category; cache HITs on dynamic bypass paths; HTTPS redirect loops; login success rates; CSRF errors; CSP reports; and responses missing HSTS on policy-covered hostnames.

### 10.2. Quick Diagnostics Table

| Symptom | First Suspect | How to Verify |
|---|---|---|
| Browser reports CORS, `OPTIONS` returns `401/403` | Gateway requires auth before preflight or Spring CORS misplaced | Compare `OPTIONS` responses at edge and app; check `Access-Control-Request-*`. |
| Browser reports "multiple values" for CORS | Both proxy and Spring add `Access-Control-Allow-Origin` | Inspect full actual response headers to find the duplicate injector. |
| Login redirects to HTTP or internal host | Wrong `X-Forwarded-Proto/Host`, Boot forwarding disabled | Check `Location`, scheme/host inside Spring, and ingress records. |
| Login loop, disappearing sessions | Cookie `Secure`/`SameSite`/`Domain`/`Path`, stripped by proxy, wrong node | Check browser cookies and session store/load balancer. |
| User B sees User A's data | CDN caching personal data | Inspect `Age`, `Via`, `X-Cache` or vendor cache headers; audit cache keys and bypass rules. |
| CSP works at origin yet fails on public URL | Edge overwrites/adds CSP, or nonce cached | Compare origin vs edge CSP and inspect nonce/response caching. |
| Valid request gets `400` before controller | WAF, gateway rewrite, or `StrictHttpFirewall` | Trace to the last layer receiving the request; compare raw vs rewritten paths. |
| `403` occurs only after adding a proxy | CSRF token/cookie/header stripped, or origin/host changed | Compare incoming headers and Spring CSRF state; never disable CSRF. |
| HSTS missing only in production | Wrong TLS termination/forwarded config, or edge strips header | Check public HTTPS responses and backend secure state. |
| `429` hits multiple users behind one IP | Gateway sees CDN IP instead of client IP | Audit trusted proxy chain and rate-limit key. |

### 10.3. Avoid Guessing from Status Codes Alone

The same `403` can come from a WAF, gateway auth, Spring Security authorization, the CSRF filter, or a customized firewall handler. `401` can come from an IdP or backend; `502` can mean the proxy failed to reach upstream. Combine **request IDs, per-layer logs, response headers, and real path tracing** before touching Spring code on a `403`.

## 11. Cross-Layer and Post-Deployment Smoke Testing

### 11.1. Check Public URLs First

Run these commands in a test environment substituting real hostnames for example domains. `curl` reveals headers/redirects; browser-enforced behaviors like CSP, HSTS, and CORS still require real browser testing.

```bash
# Inspect headers of a public page through CDN/proxy/gateway
curl -sS -D - -o /dev/null https://app.example.com/login

# Inspect a redirect without auto-following to see the target scheme/host
curl -sS -D - -o /dev/null --max-redirs 0 https://app.example.com/protected

# Simulate CORS preflight
curl -sS -i -X OPTIONS https://api.example.com/api/orders \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'
```

Verify `Strict-Transport-Security`, `Content-Security-Policy`, `X-Content-Type-Options`, `Cache-Control`, `Location`, `Access-Control-Allow-Origin`, and `Vary`. For `HEAD`, note that some apps/edges handle it differently from `GET`; the commands above use `GET` while discarding the body to observe real responses.

### 11.2. Testing CORS with a Disallowed Origin

```bash
curl -sS -i -X OPTIONS https://api.example.com/api/orders \
  -H 'Origin: https://evil.example' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'
```

Expectation: **no CORS policy permits `https://evil.example` to read the API**. The status code may be `403`, `200`, or `204` depending on the system — what matters is that browsers never receive headers authorizing the unapproved origin. Meanwhile, actual requests to authenticated endpoints must still verify credentials and permissions server-side.

### 11.3. Two-User Cache Testing

In an isolated test environment:

1. Create accounts A and B with distinct `/api/me` records using two separate browser profiles or sessions.
2. `GET` A's private data and record the response and edge cache status.
3. Request the exact same URL with B's session; B must receive only B's data and never A's — repeat once caches are warm.
4. Confirm personal endpoints return `Cache-Control: no-store` on public URLs and CDN rules actually bypass.
5. Verify outcomes both with and without `Authorization`/cookies, as well as `401/403` responses.

Never put real tokens into shell history or CI logs. Use test environments and synthetic data.

### 11.4. Pre-Traffic-Shift Verification Matrix

| Scenario | Observable Expectation |
|---|---|
| HTTP to HTTPS | Redirect never targets an internal host, never loops, and creates no mixed content. |
| Public HTTPS HSTS | One consistent policy across protected hostnames; `includeSubDomains` explicitly approved. |
| `POST /logout` with valid CSRF | Session invalidated, cookies/redirects valid, response uncached. |
| `POST /logout` missing CSRF | Rejected per policy; gateway never bypasses validation. |
| Preflights from allowed and disallowed origins | Only approved origins receive matching CORS headers; zero duplicate headers. |
| Anomalously encoded paths | WAF/gateway/firewall act consistently; zero permission bypasses. |
| Personal records vs static assets | Private content bypasses cache; hashed assets cache per TTL. |
| OAuth2 redirects/callbacks | External URLs, cookies, `state`/`nonce`, and sessions work cleanly through proxies. |
| Multiple instances | Sessions or tokens work across load balancing; logout invalidates required sessions. |
| Reactive/WebSocket/SSE | Headers, origins, timeouts, and upgrades/streaming work through proxies when used. |

## 12. Operational Policy Change and Rollback Workflow

A CDN or gateway edit can impact the entire application without releasing a Spring artifact. Manage **policies as part of system configuration**:

1. **State the goal clearly:** e.g., adding CDN caching for static assets, permitting a new SPA origin, or tuning HSTS. Identify affected endpoints and hostnames.
2. **Update the ownership matrix:** policy owner, config storage location, deployment revision, test suite, and rollback owner.
3. **Test on the real path:** hit public URLs through TLS/CDN/gateway; never rely solely on `MockMvc`/`WebTestClient` unit tests since they exclude external infrastructure.
4. **Roll out in stages:** per hostname or traffic slice where supported; watch `403/429`, preflights, cache hits, CSP reports, and login success.
5. **Roll back at the right layer:** if an edge `Access-Control-Allow-Origin` rule caused duplicates, roll back the edge rule rather than disabling CORS or CSRF in Spring. For browser-cached HSTS, rolling back the header does not immediately clear browser memory; plan transitions around `max-age`.
6. **Archive evidence:** scrubbed sample requests/responses, trace IDs, policy versions, and two-user test results.

Never equate `Cache-Control: no-store` in source code with a guarantee that the CDN won't cache: observe **actual behavior** on public URLs. Likewise, never treat a `200` on preflight as proof that actual requests passed authorization properly.

## 13. Comprehensive Case Study Exercise

**Context:** A team deploys Spring Boot behind a CDN and gateway. Frontend is at `https://portal.example.com`, API at `https://api.example.com`; Spring Security protects the API with session cookies and CSRF. After enabling HTML caching, route rewrites, and moving TLS termination to the gateway, five issues appear simultaneously:

- During login, browsers sometimes redirect to `http://api-internal:8080`.
- Preflight for `POST /api/orders` returns `401`.
- Two test users occasionally receive identical bodies from `GET /api/me`.
- Browsers report two `Access-Control-Allow-Origin` values.
- `GET /api/admin%2Fusers` is blocked with `400` even though normal requests work.

**Task:** Identify which layer to inspect first, what evidence to collect, and the proposed fix for each symptom.

**Analysis hints:**

| Symptom | Where to Investigate | Remediation Direction |
|---|---|---|
| Redirect to HTTP and internal host | Forwarded headers, trusted ingress, Boot 3/4 config | Forward accurate external scheme/host and configure Spring to trust verified headers. |
| Preflight `401` | Gateway auth policy and Spring CORS handling | Allow valid preflights before authentication while keeping actual requests authenticated. |
| Two users share `/api/me` | CDN cache policy, cache keys, response headers | Bypass shared caches for private data and enforce `Cache-Control: no-store`. |
| Duplicate `Access-Control-Allow-Origin` | Gateway/edge rules and Spring CORS filter | Designate one CORS owner and remove duplicate injection. |
| Encoded slash returns `400` | WAF/proxy/gateway path rewrites, `StrictHttpFirewall` | Locate rejecting layer and reconcile paths; keep blocking ambiguous URLs unless clearly required by business contract. |

The expected deliverable is an **actionable decision table**: each defect has a policy owner, a public-path test, and an observable rollback criterion.

## References

- [Spring Security — CORS for Servlet](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html) and [CORS for Reactive](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): preflight placement.
- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): `Cache-Control`, HSTS, and browser defense headers.
- [Spring Security — HttpFirewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html): default behavior and path rules.
- [Spring Boot 3.5 — Running Behind a Front-end Proxy Server](https://docs.spring.io/spring-boot/3.5/how-to/webserver.html): `server.forward-headers-strategy`.
- [Spring Boot 4.x — Running Behind a Front-end Proxy Server](https://docs.spring.io/spring-boot/how-to/webserver.html): `server.request.header.forwarded.strategy`.
- [Spring Framework — Forwarded Header Filter](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html): trust boundaries and forwarded headers in Servlet.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS), [Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control), [X-Forwarded-For](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Forwarded-For): syntax and shared cache/proxy risks.
- [Cloudflare — Cache responses](https://developers.cloudflare.com/cache/concepts/cache-responses/): examples of how CDN rules alter caching, `BYPASS`, and `Age`.
