# Vary, Preflight Caching, and CDN Responses

## 1. The problem: CORS works on dev machine yet fails behind a CDN

A Spring Security application serves an API at `https://api.example.com`, with two trusted frontends:

- `https://app.example.com`: user application.
- `https://admin.example.com`: administration application.

The API uses a CORS allowlist and can accept session cookies when a frontend uses `credentials: "include"`. Locally, both frontends call the API successfully. After placing a CDN in front of the API, the team observes puzzling symptoms:

- Frontend A succeeds, while Frontend B calls the same endpoint and the browser reports an `Access-Control-Allow-Origin` mismatch.
- `OPTIONS` preflights are sometimes accepted and sometimes rejected even after the application updated `allowedMethods` or `allowedHeaders`.
- After deploying a new policy, some browsers keep using old preflight permissions for a period of time.
- Personalized responses or admin data risk being cached by the CDN per URL without distinguishing sessions/users.
- Responses from the gateway/CDN drop `Vary` or inject a different CORS header than the backend.

To solve this, understand **three separate decision layers**:

1. **CORS policy:** is the browser allowed to read cross-origin responses and send actual requests after preflight?
2. **Browser's dedicated preflight cache:** how long are `OPTIONS` permission results stored?
3. **HTTP caches in browser, proxy, and CDN:** which HTTP responses may be reused for subsequent requests?

This lesson belongs to the **CORS** chapter of `SPRING_SECURITY_HTTP_PROTECTION`. Cache design affects not only CORS but also authentication, authorization, CSRF, session cookies, security headers, CSP, HSTS, and the HTTP firewall. Examples cover both **Servlet/Spring MVC** and **Reactive/WebFlux**.

### Objectives

After this lesson, you will be able to:

1. Explain the meaning of `Vary: Origin` and `Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers`.
2. Distinguish `Access-Control-Max-Age` from `Cache-Control`, `Age`, `ETag`, and the CDN's main cache.
3. Explain why a CDN must separate CORS variants by origin without mixing private data across users.
4. Design cache policies for public APIs vs. APIs using cookies/`Authorization`.
5. Configure CORS in Spring Security Servlet and Reactive, and test preflight and actual responses through gateways.
6. Diagnose per-origin cache bugs, stale preflights, duplicate headers, CDN caching of `OPTIONS`, and 401/403 responses.

Domain names `example.com` and `example.org` below are illustrative examples only.

## 2. Three cache types that must not be equated

| Mechanism | What does it store? | Primary control signal | Consequence |
| --- | --- | --- | --- |
| **Browser CORS-preflight cache** | Permission result for a preflighted CORS request combination | `Access-Control-Max-Age`; browser internal caps | Browser may skip `OPTIONS` when continuing to send matching requests |
| **Browser HTTP cache** | HTTP responses or their cacheable representations | `Cache-Control`, `ETag`, `Last-Modified`, `Vary` | Browser may reuse or revalidate `GET` responses |
| **CDN/reverse proxy HTTP cache** | Responses emitted by origin servers, keyed by cache key and edge policy | HTTP cache directives and CDN rules | Edge may reply before the request reaches Spring |

**The preflight cache is a separate cache, not the browser's general HTTP cache.** Do not treat `Cache-Control: no-store` on a business response as a command guaranteed to clear previously cached browser preflight permissions.

In particular, `Access-Control-Max-Age` is **not** an instruction telling a CDN to cache `OPTIONS` for 600 seconds. CDNs have their own HTTP/edge caching rules and many platforms do not cache `OPTIONS` by default.

### 2.1. Flow with two cache layers

~~~mermaid
sequenceDiagram
    participant JS as JavaScript at app.example.com
    participant BR as Browser
    participant CDN as CDN / Reverse proxy
    participant API as Spring Security API
    JS->>BR: fetch PUT JSON + X-CSRF-TOKEN
    BR->>BR: Check CORS-preflight cache
    alt No valid cached preflight result
        BR->>CDN: OPTIONS + Origin + Request-Method + Request-Headers
        CDN->>API: Forward OPTIONS if gateway does not handle it independently
        API-->>CDN: CORS preflight response + Max-Age
        CDN-->>BR: Return response
        BR->>BR: Validate CORS, cache preflight result if eligible
    else Preflight cache still valid
        BR->>BR: No need to send new OPTIONS
    end
    BR->>CDN: Actual PUT with Origin and credentials if allowed
    CDN->>API: Forward protected operation
    API-->>CDN: Actual response
    CDN-->>BR: Response with appropriate CORS headers
    BR-->>JS: Allow reading response when actual CORS is valid
~~~

The diagram assumes the CDN **does not independently cache or answer** `OPTIONS` and does not cache sensitive `PUT` operations. If the edge actively handles preflights, it must enforce a CORS policy consistent with the backend rather than simply returning 200.

## 3. What does `Vary` do in HTTP caching?

The `Vary` header tells HTTP caches that selecting a stored representation may depend on the **values of the listed request headers**.

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Cache-Control: public, max-age=60

{"items":[{"id":1,"name":"Book"}]}
~~~

Here the response carries `Access-Control-Allow-Origin` tailored for `https://app.example.com`. If the CDN caches this response, `Vary: Origin` instructs the cache to distinguish requests carrying:

~~~http
Origin: https://app.example.com
~~~

from:

~~~http
Origin: https://admin.example.com
~~~

**Core effect:** prevents serving a representation cached for one origin back to a request with a different `Origin` when the cache honors `Vary` semantics.

### 3.1. `Vary: Origin` is not a CORS allowlist

Compare:

| Header | Responsibility |
| --- | --- |
| `Access-Control-Allow-Origin` | Grants browser read access for a specific origin or `*` when valid |
| `Access-Control-Allow-Credentials` | Permits exposing responses in credentials mode when applicable |
| `Vary: Origin` | Tells caches to key responses by the `Origin` request header |
| `Cache-Control` | Directs whether HTTP caches may store and reuse the response |

`Vary` **does not** turn a disallowed origin into an allowed one. Conversely, if the server omits a valid `Access-Control-Allow-Origin`, `Vary: Origin` by itself will not let the browser read the data.

A non-browser client can send any `Origin`. That header proves nothing about identity; authentication and authorization remain mandatory.

### 3.2. When is `Vary: Origin` especially important?

When the backend chooses `Access-Control-Allow-Origin` from an **allowlist** based on request `Origin`:

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
~~~

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Cache-Control: public, max-age=120
~~~

Next, a request arrives from another allowed origin:

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.com
Origin: https://admin.example.com
~~~

The CORS-correct response for the second request must have `Access-Control-Allow-Origin: https://admin.example.com`; the cache must not replay the response tailored for `app.example.com` as if it suited `admin.example.com`.

If a completely public API consistently returns `Access-Control-Allow-Origin: *` for every request **without varying by Origin**, separating variants by Origin might not be needed for CORS. However, wildcards **cannot be used** for browsers to read responses under `credentials: "include"`, and whether data is truly "public" must be evaluated independently.

### 3.3. `Vary` can also contain multiple fields

A response may carry:

~~~http
Vary: Origin, Accept-Encoding
~~~

If compression middleware already added `Vary: Accept-Encoding`, the CORS layer must **preserve** that value. Never overwrite it to `Vary: Origin` alone, or caches could serve the wrong compressed representation.

Multiple `Vary` values may appear on separate header lines and be interpreted by HTTP clients/caches as a combined list; what matters is that the **final response after the gateway** retains all relevant fields.

Avoid forcing `Vary: *` "to avoid analyzing": that value carries very different cache semantics, typically preventing caches from reusing stored responses for subsequent requests. It is no substitute for properly separating public and private APIs.

### 3.4. What about a response without `Origin`?

Browsers do not always send `Origin` on every request. HTTP caches must also distinguish the absence of `Origin` from its presence whenever the response differs based on that header.

For APIs with dynamically computed CORS, test both requests **with** and **without** `Origin`. Never assume a response lacking `Origin` always carries the same policy or header set.

## 4. Why might preflights need Vary on three request headers?

A preflight is an `OPTIONS` request carrying information about the **upcoming actual request**:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Sample response:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

The three headers listed in `Vary` are the inputs that can influence the **CORS decision on the preflight**:

1. `Origin`: which page is calling?
2. `Access-Control-Request-Method`: which method does the actual request want to use?
3. `Access-Control-Request-Headers`: which header names does the actual request want to send?

If an HTTP intermediary tries to cache `OPTIONS` by URL without distinguishing these inputs, it could reuse a reply for a `GET` query on a `DELETE` query, or Origin A's reply for Origin B.

This is why Spring's CORS processor typically sets `Vary` for the relevant CORS headers. **However, do not rely on `Vary` as an implicit license to cache `OPTIONS` at a CDN**: it is better to explicitly control whether the edge caches preflights at all.

### 4.1. Vary cannot rescue an overly broad policy

Wrong example:

~~~http
Access-Control-Allow-Origin: https://untrusted.example.org
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

If the API already granted CORS permission to an untrusted origin, `Vary: Origin` only helps caches separate variants; it **does not revoke the read permission** just granted.

Likewise, the server must never reflect every `Origin` value from clients:

~~~java
// Anti-pattern: do not do this for an API with personal data.
String origin = request.getHeader("Origin");
response.setHeader("Access-Control-Allow-Origin", origin);
response.setHeader("Access-Control-Allow-Credentials", "true");
~~~

An attacker-controlled site can become an allowed origin reading cookie-authenticated responses. Use a concrete allowlist and constrain subdomain pattern scopes.

## 5. Browser preflight cache: Access-Control-Max-Age

After a successful preflight, the response can include:

~~~http
Access-Control-Max-Age: 600
~~~

The unit is **seconds**. In this example, the server lets the browser cache the preflight result for up to 600 seconds, **yet browsers may enforce lower caps** or adjust per their own policies. Never promise that every browser holds it for exactly 600 seconds.

In Spring:

~~~java
CorsConfiguration cors = new CorsConfiguration();
cors.setMaxAge(600L);
~~~

Or with global MVC/WebFlux configuration:

~~~java
registry.addMapping("/api/**")
    .allowedOrigins("https://app.example.com")
    .allowedMethods("GET", "POST", "PUT")
    .maxAge(600);
~~~

`maxAge` affects the preflight cache, not the TTL for a `GET /api/me` JSON response. `Cache-Control: max-age=600` on an actual response is a different mechanism.

### 5.1. When can the browser skip OPTIONS?

After a successful preflight, the browser can reuse the stored result for requests matching factors such as origin, URL, method, request header set, and credentials/network partition context per implementation rules.

In practice, never assume a simple `URL-only` cache key. The browser must ensure the cached permission **applies** to the actual request about to be sent. Sharing the same URL is not enough for differing methods/headers to pass.

Example:

~~~text
Call 1: Origin A -> PUT /api/profile, headers Content-Type + X-CSRF-TOKEN
        Browser sends OPTIONS and caches the result if allowed.

Call 2: Origin A -> PUT /api/profile, same conditions
        Browser may skip sending OPTIONS again during cache window.

Call 3: Origin A -> DELETE /api/profile
        Must have permission for DELETE; cannot be inferred from PUT having been allowed.

Call 4: Origin B -> PUT /api/profile
        Origin A's CORS permission does not grant access to Origin B.
~~~

### 5.2. Changing policy does not immediately purge caches in every browser

Suppose the API previously allowed `PUT`, and now removes `PUT` from `allowedMethods`. A browser holding a previously valid preflight result may **not immediately dispatch a fresh OPTIONS**.

This **does not mean** the server must accept `PUT`. Authorization, method mapping, CSRF, and business rules on the **actual request** must still enforce the new policy. CORS preflight is a browser permission check, never the sole layer for revoking operational rights.

When emergency revocation is required, updating server authentication/authorization and protecting endpoints is decisive. Lowering `maxAge` going forward does not guarantee purging previously cached results.

### 5.3. What maxAge value should be used?

There is no single right value for every system. Consider:

| Context | How to think about preflight TTL |
| --- | --- |
| CORS policy changing often during development | Use a short TTL to observe updated config easily |
| Stable production with high preflight volume | Moderate TTL can cut `OPTIONS` traffic after thorough testing |
| Sensitive APIs or fast-changing tenant policies | Balance traffic reduction against propagation lag when CORS changes |
| Need immediate endpoint permission revocation | Change server auth/authorization; never rely on TTL expiration |

**Never disable authentication, CSRF, or open wildcards to reduce `OPTIONS` volume.** Optimize preflight TTL without weakening CORS checks.

### 5.4. Does `Cache-Control: no-store` clear the preflight cache?

Do not treat the two mechanisms as one. HTTP response caches and the CORS-preflight cache have separate semantics. To control how long preflight results remain valid, use `Access-Control-Max-Age` and evaluate browser behavior.

Conversely, `Access-Control-Max-Age: 600` **does not authorize** a shared HTTP cache to store user data and reuse it for 600 seconds. Real data caching must be governed by `Cache-Control` and CDN policy.

## 6. What does a CDN cache responses by?

A CDN may use a **cache key** built from URL, query string, select request headers, and configured variants. Things to verify:

- Does the CDN honor `Vary: Origin`, or cache by URL/path only?
- Does it forward the browser's `Origin` header to Spring?
- Does it forward `Access-Control-Request-Method` and `Access-Control-Request-Headers` on `OPTIONS`?
- Does the CDN cache 200, 204, 301, 401, 403, or even error responses under custom rules?
- Does it separate requests carrying `Cookie`/`Authorization` from anonymous requests?
- Does it accidentally cache `Set-Cookie` or personalized response bodies?
- Does the CDN add/modify/strip `Access-Control-Allow-Origin` or `Vary` on the way back to the browser?
- Does cache-key normalization (stripping query params, changing scheme/host, rewriting paths) collapse distinct variants?

**Not every CDN honors `Vary` identically under every configuration.** Some platforms require explicit cache-key or `Origin`-forwarding settings. Check vendor documentation and test empirically with requests carrying differing `Origin` headers.

### 6.1. A common failure scenario

Suppose a CDN caches `/api/catalog` by URL while ignoring request `Origin`. First call:

~~~http
GET /api/catalog HTTP/1.1
Origin: https://app.example.com
~~~

The edge stores:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Cache-Control: public, max-age=300
~~~

Next, the admin page calls the same URL:

~~~http
GET /api/catalog HTTP/1.1
Origin: https://admin.example.com
~~~

If the edge serves the cached copy built for app:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
~~~

The browser at `https://admin.example.com` sees an ACAO mismatch and blocks JavaScript from reading the response. **This is usually an availability/CORS functionality failure**, not automatically a data leak from app to admin: when origins mismatch, the browser denies body reads.

Data leaks occur when a system **caches sensitive content in the wrong scope**, or when the CORS policy itself grants read access to an untrusted origin. These two risks are distinct and must be mitigated separately.

### 6.2. Public responses with varying origins

If an API returns identical content for every user yet allows only a specific set of frontends to read it, the edge needs two separate things:

1. Reuse the public body efficiently.
2. Return **CORS response headers matching the current request's origin**.

This can be done with a cache key including `Origin`, or via an edge mechanism that normalizes/attaches CORS headers **after validating `Origin` against a safe allowlist**. Never simply reflect every `Origin` just to keep cache hit ratios high.

Each approach must be tested with valid Origin A, valid Origin B, an untrusted origin, and a request lacking `Origin`.

### 6.3. OPTIONS and CDNs

`Access-Control-Max-Age` controls the browser's preflight cache; it does not automatically make `OPTIONS` safe to cache at a CDN. In many deployments, **forwarding/bypassing `OPTIONS`** to the trusted CORS handler is the lower-risk choice.

If you genuinely want the edge to reply to or cache preflights itself:

- Maintain an explicit edge CORS policy or thoroughly tested caching mechanism.
- Separate `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers` per specification semantics.
- Never serve Origin A's permission reply to Origin B.
- Synchronize policy rollout/revocation with the backend.
- Never let edge authentication demand actual-request credentials on preflights.
- Never confuse CDN cache TTL with browser `Access-Control-Max-Age`.

Caching `OPTIONS` at the edge is a separate architectural choice, **not a mandatory optimization** for Spring Security.

## 7. A more serious problem: cross-user caching

Consider the endpoint:

~~~http
GET /api/me HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: SESSION=<user-A-session>
~~~

The server returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin

{"userId":"A","email":"a@example.com"}
~~~

If the CDN is configured to cache `/api/me` by URL without isolating personalized responses, User B's request could be served User A's body.

**`Vary: Origin` does not prevent this bug**, because User A and User B can both come from the **exact same origin** `https://app.example.com`. CORS still passes, and User B's JavaScript could read User A's data.

### 7.1. Setting cache policies for private data

For resources containing profiles, account details, or sensitive data:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
~~~

`Cache-Control: no-store` instructs HTTP caches not to store the response for reuse. `Cache-Control: private` is another option in some situations to permit private browser caching while **forbidding shared caches** from storing the response; suitability depends on the data type.

For sensitive APIs, `no-store` is usually clear and easy to verify. Confirm the CDN **has no override rule** forcing caching regardless of origin server directives.

Do not assume `Vary: Cookie` is always sufficient: cookies can have many values, cache keys become complex, and risks arise if the CDN ignores or strips it. For authenticated responses, **bypassing shared caches** is usually simpler and safer unless you have a carefully engineered caching architecture.

### 7.2. Authorization header and shared caches

Requests containing `Authorization` follow distinct HTTP caching rules; shared caches must not arbitrarily reuse responses for other requests unless permitted by HTTP caching semantics and directives. Still, custom CDN rules can break safe defaults.

Never rely blindly on "the CDN will automatically know this is a private endpoint." Inspect edge rules and final responses:

- Does any rule cache all `GET /api/**`?
- Are `Authorization` and `Cookie` forwarded to the backend when needed?
- Does the CDN ignore `Cache-Control: private/no-store`?
- Are responses containing `Set-Cookie`, tokens, or personal info ever cached?
- Are authentication error responses accidentally cached and shared?

### 7.3. Risk with Set-Cookie

`Set-Cookie` is a response header JavaScript Fetch cannot read directly, even if `Access-Control-Expose-Headers` lists it. Nevertheless, browsers can still process the cookie if the request and cookie policies allow.

A CDN improperly storing and replaying responses containing session cookies or `Set-Cookie` can cause severe session bugs. For login/session-issuing responses, shared caching should generally be disabled and CDN mechanisms checked so `Set-Cookie` is never cached or replayed to other users.

## 8. CORS and cache configuration for Spring Security Servlet

Spring MVC + Spring Security example using a two-frontend allowlist and `maxAge` for preflights. Private APIs set their own cache policy on the controller.

### 8.1. CorsConfigurationSource + SecurityFilterChain

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletCorsSecurityConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://app.example.com",
            "https://admin.example.com"
        ));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"
        ));
        cors.setExposedHeaders(List.of("X-Request-Id"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L); // Browser preflight cache (seconds).

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        CorsConfigurationSource corsConfigurationSource
    ) throws Exception {
        return http
            .cors(cors -> cors.configurationSource(corsConfigurationSource))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .build();
    }
}
~~~

**How to read:**

- `CorsConfigurationSource` defines the CORS policy for `/api/**` requests.
- `allowedOrigins` contains two trusted origins; not a wildcard.
- `setAllowCredentials(true)` enables browsers to read responses with `credentials: "include"` when other CORS conditions pass.
- `setMaxAge(600L)` sets the suggested **preflight TTL**; it does not ask CDNs to cache bodies.
- `http.cors(...)` handles preflights early enough before authentication demands cookies/tokens.
- `authenticated()` protects actual APIs. This example does not define complete login/session/CSRF token flows yet; add those per application design.

Spring's CORS processor typically manages appropriate `Vary` response headers. **Never inject a lone `Vary: Origin` by overwriting all other Vary values.** Measure the final response after Security, MVC, gateway, and CDN.

### 8.2. Private endpoint with Cache-Control no-store

~~~java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
class AccountController {

    @GetMapping("/me")
    ResponseEntity<Map<String, String>> me() {
        // Assumes account has been authenticated via Security.
        // In a real project, body should come from the authenticated principal.
        Map<String, String> body = Map.of(
            "displayName", "Lan"
        );

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

`CacheControl.noStore()` sets a cache directive on the endpoint's **actual response**; it alters neither CORS policy nor preflight max age. The demo value "Lan" only illustrates response structure; never hardcode real user data.

Beyond controllers, Spring Security also provides default cache-related response headers in many setups. Even so, do not assume every endpoint/gateway/CDN preserves those exact headers, especially when the app sets headers manually or uses custom middleware. Inspecting the final HTTP response is mandatory.

### 8.3. Public endpoints can cache differently

A public, anonymous endpoint carrying no per-user data, such as `GET /api/public/catalog`, can use:

~~~http
Cache-Control: public, max-age=60, s-maxage=300
Vary: Origin, Accept-Encoding
~~~

Here `max-age` governs general HTTP cache freshness and `s-maxage` targets shared caches. This example is **appropriate only if the body is genuinely public**, independent of session or user.

If the server picks different `Access-Control-Allow-Origin` values by `Origin`, the CDN must still preserve the right CORS variant even though the public body is identical.

## 9. Reactive / WebFlux configuration

In WebFlux, the concepts remain unchanged, while `CorsConfigurationSource` and `UrlBasedCorsConfigurationSource` come from the reactive package and Security uses `ServerHttpSecurity`.

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveCorsSecurityConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://app.example.com",
            "https://admin.example.com"
        ));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"
        ));
        cors.setExposedHeaders(List.of("X-Request-Id"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);

        return http
            .cors(spec -> spec.configurationSource(source))
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/public/**").permitAll()
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

A reactive handler can choose its own cache policy:

~~~java
import java.util.Map;
import reactor.core.publisher.Mono;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
class ReactiveAccountController {

    @GetMapping("/me")
    Mono<ResponseEntity<Map<String, String>>> me() {
        // Illustrates response only; obtain real principal in a real application.
        return Mono.just(ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("displayName", "Lan")));
    }
}
~~~

`CacheControl.noStore()` applies to HTTP response caching. CORS preflights remain governed by `CorsConfiguration`/`Access-Control-Max-Age` and browser rules.

If using a standalone `CorsWebFilter`, ensure it runs early enough relative to Spring Security WebFilters and does not produce overlapping CORS headers with `ServerHttpSecurity.cors(...)`. Never use Servlet `CorsFilter` for WebFlux.

## 10. CDN design: avoid using one cache policy for all APIs

A CDN policy should categorize routes clearly instead of assuming all of `/api/**` is cacheable.

| Resource category | Suggested cache policy | Related CORS | Key control |
| --- | --- | --- | --- |
| Public, versioned static assets | Long cache per asset version | `*` usable if truly public, no credentials mode `include` | Contains zero user data |
| Public GET catalog | `public`/controlled TTL possible | `Vary: Origin` if ACAO varies by origin | CDN separates or emits CORS headers per allowlist |
| `GET /api/me` | `no-store`/bypass shared cache | Specific origin + credentials if needed | Never serve User A's data to User B |
| Personalized `GET /api/admin/reports` | Bypass shared cache | Explicit admin origin allowlist | Authentication, authorization, data permissions |
| Login, token refresh, session responses | Never shared-cache | CORS policy per trusted frontend | Never store/replay `Set-Cookie` or tokens |
| State-changing POST/PUT/PATCH/DELETE | Do not cache responses across users absent special design | Preflight can use Max-Age | Authentication, authorization, CSRF |
| OPTIONS preflight | Typically forward/bypass edge cache or handle specially | Origin + Request-Method + Request-Headers | Synchronize policy and browser TTL |
| 401/403 error responses on private APIs | Generally do not shared-cache | Valid CORS headers so frontend reads status | Avoid serving wrong error/session info across users |

**Operational rule:** when unsure whether a response depends on the user, never set `Cache-Control: public` just to boost cache hit rates.

### 10.1. Policy-based edge configuration pseudocode

This is a **logical description, not configuration syntax for any specific CDN**:

~~~text
if path starts with "/api/me"
   or path starts with "/api/admin/"
   or request has session cookie
   or request has Authorization:
    bypass shared cache
    forward request to origin
    preserve Cache-Control / CORS response headers
else if method == OPTIONS:
    forward to the trusted CORS policy handler
    do not synthesize a generic 200
else if method == GET and path starts with "/api/public/":
    cache only when response is explicitly public
    respect Vary: Origin and other Vary fields
    do not cache Set-Cookie or personalized body
else:
    follow a documented safe cache policy
~~~

Conditions must be translated into exact rules for your real CDN. Rule ordering and how CDNs interpret `Vary`, `Cookie`, and `Authorization` vary; this is not a configuration to copy-paste directly into production.

### 10.2. CDN attaching ACAO at the edge: safety conditions

Some architectures prefer caching a single public body and choosing CORS headers at the edge per request `Origin`. This works safely only when the edge enforces a **governed allowlist**, validates scheme/host/port accurately, never reflects arbitrary origins, and applies consistent policies to error responses.

Never use:

~~~text
Access-Control-Allow-Origin = incoming Origin   # No allowlist check
Access-Control-Allow-Credentials = true
~~~

for session-backed APIs. When credentials are needed, browsers disallow `ACAO: *`; yet returning a specific origin is still unsafe if that origin is untrusted.

### 10.3. Other headers that must not be lost accidentally

When a gateway adjusts CORS headers, it must still preserve:

- `Vary: Accept-Encoding` or other request headers affecting representations.
- `Cache-Control` appropriate to data sensitivity.
- `ETag`/`Last-Modified` when the application uses HTTP revalidation for public resources.
- `Content-Security-Policy`, `Strict-Transport-Security`, and related security headers emitted at appropriate layers.
- CORS headers on **401/403/500 responses** if the frontend is allowed to read errors.

Adding `Vary: Origin` must never accidentally drop existing `Vary` fields added for compression, localization, or content negotiation.

## 11. Manual testing: two origins, two caching scenarios

### 11.1. Testing actual GET from two origins

Replace illustrative hostnames with an existing test endpoint.

~~~bash
curl -i "https://api.example.com/api/public/catalog" \
  -H "Origin: https://app.example.com"
~~~

~~~bash
curl -i "https://api.example.com/api/public/catalog" \
  -H "Origin: https://admin.example.com"
~~~

Expectations when both origins are permitted:

- Each response carries `Access-Control-Allow-Origin` matching the **sent Origin**.
- `Vary` includes `Origin` if ACAO is chosen dynamically per request.
- The CDN does not replay app's ACAO to admin.
- When `Cache-Control: public` is present, the body is genuinely public and holds no session data.

Test an origin outside the allowlist:

~~~bash
curl -i "https://api.example.com/api/public/catalog" \
  -H "Origin: https://evil.example.org"
~~~

No ACAO should be granted to an untrusted origin. Check the final response from the CDN, **not only the direct backend response**.

### 11.2. Testing preflights with different methods and headers

Valid PUT preflight with `X-CSRF-TOKEN`:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Disallowed DELETE preflight:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: DELETE"
~~~

Preflight from a disallowed origin:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://evil.example.org" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type"
~~~

Expected: valid PUT gets a complete CORS response; DELETE and unfamiliar origins are denied preflight permission. **Never** let a CDN cache a 200 OPTIONS response by URL only and unconditionally reuse it for DELETE or unfamiliar origins.

### 11.3. Reading Age and CDN cache indicators

Some CDNs emit headers such as:

~~~http
Age: 42
X-Cache: HIT
~~~

`Age` carries standard HTTP semantics for how long a response has sat in cache; `X-Cache` varies across vendors. Many CDNs use different header names or hide cache hit status.

Evaluate simultaneously: status, sent `Origin`, `Access-Control-Allow-Origin`, `Vary`, `Cache-Control`, `Age`, vendor-specific cache headers, and response body. **`Age` alone never proves a response was cached safely across users/origins.**

### 11.4. Do not use curl as a browser substitute

`curl` can set `Origin` arbitrarily and does not enforce SOP/CORS like a browser. Furthermore, it does not operate Fetch's CORS-preflight cache, so repeated `OPTIONS` calls in curl cannot fully simulate browser caching.

Use curl to inspect HTTP responses, then verify in DevTools on real frontends at their exact origins, including cookie policies and `credentials` mode.

## 12. Testing Spring Security Servlet: Vary and preflight

With Spring Boot + Spring Security + the `CorsConfigurationSource` configuration from section 8, you can assert valid cookie-less preflights and confirm `Vary` contains the required keys.

~~~java
import java.util.List;
import java.util.Locale;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CorsVaryAndPreflightTest {

    @Autowired
    MockMvc mvc;

    @Test
    void allowedPreflightHasVaryAndMaxAge() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://app.example.com")
                .header("Access-Control-Request-Method", "PUT")
                .header("Access-Control-Request-Headers",
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin", "https://app.example.com"))
            .andExpect(header().string(
                "Access-Control-Max-Age", "600"))
            .andExpect(result -> {
                List<String> varyHeaders =
                    result.getResponse().getHeaders("Vary");
                String vary = String.join(",", varyHeaders)
                    .toLowerCase(Locale.ROOT);

                assertTrue(vary.contains("origin"));
                assertTrue(vary.contains("access-control-request-method"));
                assertTrue(vary.contains("access-control-request-headers"));
            });
    }

    @Test
    void secondAllowedOriginGetsItsOwnAcao() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://admin.example.com")
                .header("Access-Control-Request-Method", "PUT"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin", "https://admin.example.com"));
    }

    @Test
    void unknownOriginIsNotGrantedPreflight() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://evil.example.org")
                .header("Access-Control-Request-Method", "PUT"))
            .andExpect(status().isForbidden());
    }
}
~~~

This is illustrative test code **not yet run against a concrete project**; it assumes Spring's default CORS processor and matching configuration. Framework-level tests can verify the app's `Vary` output, yet **cannot prove the CDN honors Vary or avoids cross-user data caching**.

To test private responses, add a `GET /api/me` test with an authenticated principal asserting `Cache-Control: no-store` and confirming the body excludes other users' data. When Spring Security or the application sets cache-header defaults, verify the final output in tests rather than inferring from a single controller.

## 13. Reactive testing: WebTestClient

Example using section 9's `SecurityWebFilterChain`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.http.HttpHeaders.*;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCorsVaryTest {

    @Autowired
    WebTestClient client;

    @Test
    void preflightHasExpectedCORSHeaders() {
        client.options()
            .uri("/api/profile")
            .header(ORIGIN, "https://app.example.com")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "PUT")
            .header(ACCESS_CONTROL_REQUEST_HEADERS,
                "content-type,x-csrf-token")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                ACCESS_CONTROL_ALLOW_ORIGIN, "https://app.example.com")
            .expectHeader().valueEquals(
                ACCESS_CONTROL_MAX_AGE, "600")
            .expectHeader().exists(VARY);
    }

    @Test
    void foreignOriginCannotPassPreflight() {
        client.options()
            .uri("/api/profile")
            .header(ORIGIN, "https://evil.example.org")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "PUT")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

The goal is verifying preflight headers and presence of `Vary`. To assert **every individual field in Vary**, read the response header values in the test according to your framework version, normalize case, and verify `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.

Like `MockMvc`, `WebTestClient` simulates neither browser preflight caches, CDN cache keys, nor cookie tracking restrictions. Test through the HTTP gateway and browser as well.

## 14. Diagnosing Vary, Max-Age, and CDN issues

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| App A works, App B gets ACAO mismatch | CDN cached an ACAO variant for Origin A and served it to B | Check `Vary: Origin`, cache key, and Origin forwarding |
| Response has `Vary: Origin` yet edge still returns wrong variant | CDN ignores or overrides Vary settings | Test direct vs. edge; inspect vendor-specific cache key rules |
| Changed `allowedMethods` yet browser still sends no new OPTIONS | Browser still holds cached preflight | Check `Access-Control-Max-Age`, try fresh profile/context, wait out TTL; keep server authorization |
| `Access-Control-Max-Age: 600` yet OPTIONS appears every time | Browser cap/cache miss, differing origin/method/headers, network partition, or policy | Compare request details; never treat 600 as a guarantee |
| GET OPTIONS passes yet DELETE OPTIONS also gets old reply | Edge mis-cached preflight by URL-only | Forward OPTIONS or include all preflight inputs in cache key |
| `GET /api/me` returns another user's data | Shared cache stored personalized response | Stop shared caching, use `no-store`, and audit CDN |
| Public GET cached separately across too many origins | Vary Origin multiplies variants | Consider safe edge CORS headers via allowlist, never arbitrary reflection |
| Response lost `Vary: Accept-Encoding` | Middleware/gateway overwrote Vary | Merge rather than replacing the entire header |
| Browser reports CORS yet backend logs 401 | Actual error response lacks CORS headers, or edge cached wrong status | Check actual response and CORS policy on errors |
| Credentialed request receives public cached response | CDN ignores auth/cookies in cache logic | Partition API; bypass cache when session/`Authorization` present |
| CDN caches or replays Set-Cookie | Overly broad edge rule or improper forwarding | Never shared-cache login/session responses; audit Set-Cookie |
| Some origins receive no CORS headers | Edge strips Origin before reaching backend | Inspect header forwarding and origin-facing requests |
| Browser sees two ACAO headers | Both Spring and CDN inject CORS | Pick one authoritative CORS layer and remove duplicates |
| Fails only right after deploying new CORS policy | Stale cache variants/preflights or unsynchronized backends | Check TTL, purge CDN if needed, check rollout and instance consistency |
| OPTIONS gets 401/403 at gateway | Authentication/routing runs before CORS | Adjust gateway to handle or forward preflights properly |
| Cache hit yet stale data | HTTP cache TTL, `Age`, revalidation, and invalidation | Separate HTTP TTL tuning from preflight Max-Age |

### 14.1. DevTools workflow

1. Open the exact frontend origin, locate the failing request, and check whether `OPTIONS` appears.
2. If `OPTIONS` exists, inspect `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers` on the preflight.
3. Inspect `Access-Control-Allow-*`, `Access-Control-Max-Age`, and `Vary` on the preflight response.
4. If `OPTIONS` does not appear, determine whether the actual request is safelisted or the preflight was cached.
5. If the actual response is blocked, check ACAO on the **final response**, not just directly from Spring.
6. Compare two allowed origins calling the same URL; check responses/caching before and after the CDN.
7. Check `Cache-Control`, `Age`, CDN cache status, and whether the response varies by `Cookie`/`Authorization`.
8. For session-backed endpoints, check browser Cookies and confirm the CDN never stores personalized bodies.
9. When suspecting stale policy, distinguish **browser preflight cache** from **CDN HTTP cache** before purging or changing config.

Never "fix" with `mode: "no-cors"`: opaque responses prevent JavaScript from reading JSON. Never use wildcard origin with `Access-Control-Allow-Credentials: true` for `credentials: "include"` requests.

## 15. Pre-production deployment checklist

- [ ] API groups are classified into public/cacheable vs. private/session-dependent.
- [ ] CORS permits the **exact set of origins**; never reflect arbitrary `Origin` or use broad wildcard patterns with credentials.
- [ ] `Vary: Origin` is included in responses when ACAO is computed from `Origin` and the response may be HTTP-cached.
- [ ] Preflight responses varying by method/headers carry appropriate `Vary` for `Access-Control-Request-Method` and `Access-Control-Request-Headers` where needed.
- [ ] CDN support for `Vary`, `Origin` forwarding, and cache keys has been tested empirically.
- [ ] `Access-Control-Max-Age` is chosen intentionally, understanding browsers may cap and cache until expiration.
- [ ] `Access-Control-Max-Age` is never used to control HTTP cache TTL of business responses.
- [ ] `OPTIONS` at the CDN is forwarded/bypassed or handled via an explicit policy; never cached unconditionally by URL only.
- [ ] `/api/me`, admin, login/session, and personalized responses are never reused across users via shared caches.
- [ ] Responses using cookies/tokens carry proper cache directives, and the CDN does not override them to public.
- [ ] `Vary: Accept-Encoding` and other `Vary` fields are preserved when adding CORS.
- [ ] Security CORS integration for Servlet/Reactive runs before authentication on preflights; actual requests still pass authorization, CSRF, and sessions.
- [ ] 401/403/500 error responses carry valid CORS headers if the frontend is allowed to read them.
- [ ] Tests cover origins A/B/untrusted, different preflight methods/headers, direct backend, and via CDN.
- [ ] A CDN invalidation/purge plan exists for public content alongside an emergency policy-change procedure **not relying solely on preflight TTL**.

## 16. Applied questions with answers

**Scenario A.** API returns `Access-Control-Allow-Origin: https://app.example.com` when `Origin` is app and ACAO equal to admin when `Origin` is admin. The CDN can cache GET responses. Why is `Vary: Origin` needed?

**Answer:** Because response headers differ by request `Origin`. Caches must distinguish variants; serving app's ACAO to admin causes the admin browser to block reading the response even though the admin origin is valid.

**Scenario B.** Server returns `Access-Control-Max-Age: 600`. Does that mean the CDN is allowed to cache `GET /api/me` for 600 seconds?

**Answer:** No. CORS Max-Age is the TTL for the **browser's preflight cache**, not the HTTP cache TTL of actual responses. Private APIs need dedicated `Cache-Control` and CDN policies.

**Scenario C.** The CDN stores User A's `GET /api/me` response and serves it to User B on the same frontend origin. Does `Vary: Origin` prevent this leak?

**Answer:** No. Both users share the same `Origin`, so `Vary: Origin` does not separate sessions. Prevent shared caching of personalized responses, use `Cache-Control: no-store`, and audit CDN configuration.

**Scenario D.** `Access-Control-Max-Age` was lowered from 600 to 0, yet a browser just cached the preflight earlier. Is the old cache guaranteed to vanish immediately?

**Answer:** No. New policies do not retroactively purge preflight results already stored in every browser. The server must protect actual requests via auth/authorization/CSRF when immediate operational revocation is needed.

**Scenario E.** The CDN caches `OPTIONS` by URL only. A `PUT` query from Origin A succeeds, and later a `DELETE` query from Origin B receives the same cached response. What is wrong?

**Answer:** The cache key/preflight policy ignores the inputs governing permission: `Origin`, requested method, and requested headers. Forward `OPTIONS` or implement dedicated edge CORS caching with full partitioning and testing.

**Scenario F.** Spring returns `Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers`, yet the gateway overwrites it to `Vary: Accept-Encoding`. Consequence?

**Answer:** Caches lose the signal needed to separate variants by `Origin`/preflight inputs. The gateway must preserve and merge relevant `Vary` fields rather than wiping existing values.

**Scenario G.** A public API returns `Access-Control-Allow-Origin: *` for all origins, uses no `include` credentials mode, and serves genuinely public content. Is `Vary: Origin` always required?

**Answer:** Not necessarily, because ACAO does not vary with `Origin`. Even so, other caching factors may still require `Vary`; confirm the body is truly public and independent of users/cookies.

**Scenario H.** CORS works when calling the backend directly, yet through the CDN the API's 401 response lacks ACAO and the frontend sees only a CORS error. What should be checked?

**Answer:** Check whether the gateway/CDN returns 401 before Spring, caches error responses, or strips CORS headers; verify CORS on actual error responses and unify where CORS is handled.

---

**Remember:** `Vary` helps **HTTP caches** distinguish responses by request headers such as `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`. `Access-Control-Max-Age` governs the **browser's dedicated CORS-preflight cache**, not CDN caching of JSON or session data. A CDN can cause cross-origin ACAO mismatches or, worse, data leaks if it mis-caches personalized responses. Govern cache keys, `Cache-Control`, credentials, allowlists, and filter ordering across **Servlet and Reactive**, and test the final response through the CDN rather than inside Spring alone.
