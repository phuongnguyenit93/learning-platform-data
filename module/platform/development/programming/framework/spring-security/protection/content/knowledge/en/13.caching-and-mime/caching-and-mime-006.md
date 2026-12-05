# Caching at Browser, Reverse Proxy, and CDN

## 1. Context: One HTTP Response Traverses Multiple Cache Layers

Suppose Alice logs into a Spring Security application, accesses `GET /api/me`, and receives her profile. Moments later, Bob logs in on another device and calls that exact same URL. At the application layer, `SecurityFilterChain` or `SecurityWebFilterChain` may authenticate each request and return the right data per identity. However, if a **shared cache** at a reverse proxy or CDN previously stored Alice's response by URL and replays it to Bob, Bob's request might **never reach Spring Security**. As a result, private data is exposed even though the authorization rules in the controller appear correct.

At the same time, a public file `/assets/app.74ea2d.js` can be safely replayed to thousands of users because its content does not depend on the caller. Caching at the browser, reverse proxy, and CDN then reduces latency, network load, and how often the application must serve the same file.

This lesson belongs to the **Caching and MIME** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. Its scope is designing and operating Spring Security's HTTP and browser defense layers, from CSRF, CORS, security headers, CSP, and HSTS to firewalls and sessions. This lesson focuses on **differences between private caches and shared caches**, how cache keys are formed, how caching interacts with authentication/authorization on **Servlet and Reactive**, how to test misconfigured caching scenarios, and how to diagnose conflicts across origin, reverse proxy, CDN, and browser.

After this lesson, you will be able to:

- Trace a request's path across browser cache, CDN, reverse proxy, and Spring Security; explain why a **cache hit** can bypass the origin completely.
- Distinguish private HTTP caches, shared HTTP caches, application caches, service workers, and UI memory state.
- Read and choose `Cache-Control`, `Vary`, `ETag`, `Age`, `Via`, and diagnostic headers according to data scope.
- Recognize risks of cross-user cache mixing, cache poisoning, cache deception, and under-specified cache keys.
- Set cache policies for Servlet and Reactive, aligning policies between the application and gateway/CDN.
- Build tests with two accounts and logout/permission-change scenarios while also verifying valid public caching.

## 2. Architecture: Browser, CDN, Reverse Proxy, and Origin

A common request flow:

```mermaid
flowchart LR
    B["Browser<br/>private HTTP cache"] --> C["CDN / Edge<br/>shared cache"]
    C --> R["Reverse proxy / Gateway<br/>shared cache if enabled"]
    R --> S["Spring Security<br/>Servlet or WebFlux"]
    S --> D[("Data / service")]
    S --> R
    R --> C
    C --> B
```

Not every application has all four tiers. Some systems place a CDN ahead of a load balancer before the reverse proxy; some do not cache at the reverse proxy. What matters is identifying **which points are allowed to store and replay HTTP responses**.

| Layer | Who benefits from the stored copy? | Commonly observed indicators | Notable risks |
| --- | --- | --- | --- |
| **Browser/private HTTP cache** | One browser environment or user agent; exact scope depends on browser/profile | DevTools: `from memory cache`, `from disk cache`, `304`, transfer size | Data persists on shared devices after logout/account switching |
| **CDN/edge shared cache** | Many users at one or more edge PoPs | `Age`, `X-Cache`, `CF-Cache-Status`, or vendor-specific headers | Wrong cache key, caching personalized responses, replaying bodies across accounts |
| **Reverse proxy shared cache** | Many clients passing through the same proxy/gateway | `HIT/MISS` logs, `Age`, `Via`, or custom headers | Caching dynamic paths via path rules, ignoring `Cookie`/`Authorization`, overriding origin policy |
| **Spring origin** | Processes real requests and decides responses | Access logs, Spring Security logs, direct origin responses | Controller sets wrong `Cache-Control` or returns content before checking permissions |
| **In-application cache** | Data stored by app in Redis/Caffeine/Spring Cache... | Application hit/miss metrics and logs | Cache key lacks tenant/user; HTTP `Cache-Control` does not govern it directly |

**Do not confuse:** `localStorage`, JavaScript memory, back/forward cache (bfcache), service worker `CacheStorage`, and HTTP caches are distinct mechanisms. `Cache-Control: no-store` governs compliant HTTP caches, yet **does not automatically wipe** UI memory, entries explicitly stored by a service worker, or the server-side session.

### 2.1. A Cache Hit Can Shortcut Past Spring Security

Normal flow when `GET /api/me` is not shared-cached:

```mermaid
sequenceDiagram
    participant A as Alice
    participant C as CDN / Reverse proxy
    participant S as Spring Security
    A->>C: GET /api/me, Alice's session
    C->>S: Forward request
    S->>S: Authenticate and authorize
    S-->>C: 200 + Alice's data + Cache-Control: no-store
    C-->>A: Alice's data (not stored)
    participant B as Bob
    B->>C: GET /api/me, Bob's session
    C->>S: Forward request
    S->>S: Authenticate and authorize
    S-->>C: 200 + Bob's data + no-store
    C-->>B: Bob's data
```

**Misconfigured** flow:

```mermaid
sequenceDiagram
    participant A as Alice
    participant C as CDN caching by URL
    participant S as Spring Security
    participant B as Bob
    A->>C: GET /api/me, Alice's session
    C->>S: Cache MISS
    S-->>C: 200 + Alice's profile
    C-->>A: Alice's profile
    Note over C: Wrong: forces caching this response by URL
    B->>C: GET /api/me, Bob's session
    C-->>B: Cache HIT - Alice's profile
    Note over S: Never receives Bob's request
```

This is a **failure pattern to prevent**, not the default behavior of every CDN. Under HTTP standards, multiple conditions govern storability and reuse; many CDN providers also default conservatively for responses involving cookies or Authorization. Failures usually arise when **forced-cache rules**, incomplete cache keys, or ignored origin headers are introduced.

## 3. How Does a Shared Cache Differ from a Private Cache?

### 3.1. Private Cache in the Browser

The browser cache avoids re-downloading responses for the same user/browser. It can store public CSS, JS, and images; in certain cases it may store personalized data if the response permits it.

For example:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "theme-revision-42"
Content-Type: application/json

{"theme":"dark"}
```

`private` prevents shared caches from storing the response, while the browser may store it; `no-cache` requires **revalidating with the origin before reuse**. In an authenticated app, the origin must verify the caller before returning `304 Not Modified`, because `304` allows the browser to reuse the stored body.

For billing documents or sensitive content, use a stricter policy:

```http
Cache-Control: no-store
```

Some browsers have their own bfcache mechanism for instant back navigation, and SPAs can retain state after API calls. Therefore, test logout, Back/Forward, account switching, and client-side cleanup of sensitive data; never assume one header guarantees data vanishes from the device.

### 3.2. Reverse Proxies and CDNs Are Shared Caches

A reverse proxy may sit directly in front of the application (Nginx, Varnish, or another gateway). A CDN distributes content across edge locations close to users. **Both are shared caches** whenever stored entries serve multiple clients.

For example, `GET /assets/main.83b1f4.js` with policy:

```http
Cache-Control: public, max-age=31536000, immutable
```

This is an appropriate case: any user may receive the exact same JavaScript bundle. If a fresh copy is already stored, the edge can serve it immediately without contacting the origin.

Conversely, `GET /api/account/me` returns session-bound data, so **a shared cache must never serve one body across different identities**. Use `Cache-Control: no-store` at the origin and configure edge/proxy bypass where needed.

### 3.3. Policy Discrepancies Across Layers

Some infrastructure includes edge TTLs, browser TTLs, response header overrides, or special handling for responses with cookies. Clearly distinguish:

- **HTTP policy emitted by origin:** e.g., `Cache-Control: no-store`.
- **Storage rules in reverse proxy/CDN:** decide which routes are cacheable, what the cache key is, and whether origin headers are honored.
- **Headers delivered to the browser:** may be preserved, modified, or augmented by the proxy.
- **Actual browser behavior:** depends on final headers, local storage, and conditional requests.

Seeing `Cache-Control: no-store` at the **origin** is not enough if the edge forces caching and rewrites headers. Conversely, seeing `public` on a CDN asset does not mean the whole system makes data public; evaluate **exact URLs and payloads**.

## 4. Cache Keys: Why Can the Same URL Be Dangerous?

A **cache key** is the set of inputs a cache uses to select a matching stored entry for a request. The primary key usually involves the method, target URI, and implementation-dependent attributes; variant selection via `Vary` also plays a role. CDNs and reverse proxies may expose different key configuration options.

Consider two requests:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: SESSION=alice-session
```

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: SESSION=bob-session
```

If an edge rule forces caching with a key containing only `GET + host + /api/me`, the two requests can be treated as identical even though **the response body depends on the cookie**. In practice, it is simpler and safer for private data **not to use shared caching** rather than trying to cram every session into the cache key.

### 4.1. Factors to Verify

| Request component | Consequence if ignored or mishandled by cache |
| --- | --- |
| Scheme and host | Serving content across wrong hostnames, tenants, or environments |
| Path and URL normalization rules | Mixing different resources; enabling web cache deception |
| Query string | Mixing search/filter results when query parameters govern the body |
| `Accept-Encoding` | Serving wrong compression format; requires proper variant/`Vary` handling |
| `Accept-Language` | Serving wrong language when body actually depends on this header |
| `Origin` on dynamic CORS responses | Returning wrong `Access-Control-Allow-Origin` without proper variant handling |
| `Authorization`/`Cookie` | Data leak when caller-dependent responses are shared-cached |
| Custom headers carrying tenant or version | Wrong content if edge ignores attributes determining representation |

**Safety rule:** If content requires authentication, authorization, or depends on tenant/user, restrict or disable shared caching on that route. Including `Authorization`/cookies in the cache key is a complex approach with high risk of mistakes, high key cardinality, and difficult invalidation; do not treat it as a default choice.

### 4.2. `Vary` Selects Variants, Not Authorization

Response:

```http
Vary: Accept-Language
Cache-Control: public, max-age=300
```

instructs supporting caches to distinguish stored entries by `Accept-Language`. This is appropriate for multilingual public pages.

`Vary: Cookie` or `Vary: Authorization` **does not make an API with private data safe for shared caching**. They do not verify caller permissions and cannot fix proxies that ignore `Vary` or edge rules that override policies. For sensitive content, prefer `no-store`.

### 4.3. Cookies and `Set-Cookie` Are Not a Cache Policy

Do not claim "having `Cookie`/`Set-Cookie` means HTTP standards automatically forbid shared caches from storing it." They are **not** directives equivalent to `private` or `no-store`. A CDN may opt not to cache by default, but forced-cache rules or misconfigured headers can alter that behavior.

Requests containing `Authorization` face special restrictions under RFC 9111: shared caches normally cannot reuse responses without explicit standard-permitted response directives such as `public`, `s-maxage`, or `must-revalidate`. Likewise, do not treat a bearer token as an absolute barrier if the origin or edge emits inappropriate policies.

## 5. Choosing `Cache-Control` by Data and Cache Layer

| Response type | Recommended `Cache-Control` | Browser/private cache | Reverse proxy/CDN |
| --- | --- | --- | --- |
| Profiles, orders, balances, invoices, account APIs | `no-store` | Do not store via compliant HTTP cache | Do not store; configure bypass if needed |
| Post-login personal HTML pages | `no-store` | Do not store body via compliant HTTP cache | Do not store |
| Low-sensitivity personal UI preferences | `private, no-cache` | May store but must revalidate before use | Must not store |
| Low-sensitivity personal data tolerating brief staleness | `private, max-age=60` *(example)* | May retain and use while fresh | Must not store |
| Public JS/CSS/fonts with hash in URL | `public, max-age=31536000, immutable` | Long-term cache | Long-term cache if infrastructure allows |
| Fixed-URL public logo or documentation | `public, max-age=300` *(example)* | May use for 5 minutes | May cache for 5 minutes |
| Frequently updated public SPA HTML entry point | `no-cache` or short TTL | May store, must revalidate if `no-cache` | May store, revalidate per policy |
| Public catalog API independent of user | `public, max-age=300` *(example)* | May cache | May cache per exact URL/variant |

TTLs are **examples** and must match update frequency, staleness risk, and product requirements.

**Key distinctions:**

- `no-store` forbids HTTP caches from storing the response; appropriate for confidential data.
- `private` forbids only shared caches from storing; browsers may still store.
- `no-cache` **does not forbid storing**, but enforces successful revalidation before reusing a stored copy.
- `max-age` is freshness lifetime; it does not replace access control.
- `public` permits shared caching under HTTP rules; never use for responses containing single-user or single-tenant data.
- `s-maxage` applies to shared caches; never use it to "protect" authenticated APIs.
- `stale-while-revalidate` or `stale-if-error` allow serving stale copies under certain conditions; use only when staleness is acceptable, and **avoid for content requiring immediate permission revocation**.

Do not create conflicting policies like `public, max-age=3600` on an authenticated profile response. When server-side data caching is needed to reduce database queries, design **application cache keys scoped by tenant/user alongside authorization checks**; that layer is independent of HTTP caching.

## 6. Browser Cache, Conditional GET, and `304 Not Modified`

When a browser holds a stored copy that must be revalidated, it can send a conditional request:

```http
GET /public/help.html HTTP/1.1
If-None-Match: "help-r6"
```

If the server determines the current representation still matches the stored copy, it can return:

```http
HTTP/1.1 304 Not Modified
ETag: "help-r6"
Cache-Control: no-cache
```

`304` carries no body; compliant caches can reuse the body from the prior response. For public resources, this saves bandwidth.

### 6.1. For Personalized Responses

If an endpoint returns `private, no-cache`, the browser **may keep a private body** and revalidate with `ETag`. However, returning `304` is valid only after the server has:

1. Authenticated the caller.
2. Verified permissions for the current resource/tenant.
3. Resolved the representation that **this specific caller** is allowed to view.
4. Checked the validator corresponding to that representation; returning `304` only if HTTP conditions are truly satisfied.

Once a session is revoked, never return `304` just because the ETag matches. Appropriate responses include `401`, `403`, or a login redirect depending on the authentication mechanism.

For sensitive data using `no-store`, maintaining a cache revalidation flow for stored copies is generally unnecessary since the goal is keeping bodies out of HTTP caches.

### 6.2. Diagnostic Headers: `Age`, `Via`, and `X-Cache`

| Header / indicator | Correct interpretation |
| --- | --- |
| `Age: 120` | Estimated age of the cached response in seconds, per HTTP rules |
| `Via` | May list intermediaries that processed/forwarded the message; not all infrastructure exposes full details |
| `X-Cache: HIT` | Non-standard header providers may emit to indicate a cache hit |
| `CF-Cache-Status` or vendor-specific headers | Cache status defined by a specific platform |
| Browser DevTools: `from memory cache`/`from disk cache` | Browser is likely serving from its own private cache |
| HTTP `304` | Successful validator revalidation; **does not prove a CDN cached it** |

`Age` or `X-Cache` assist investigation, yet do not replace checking **identity-accurate bodies and final policy headers**. A public cache hit on `/assets/*` is normal; a shared cache hit on `/api/me` requires immediate investigation.

## 7. Spring Security's Default Mechanism

When default security headers are enabled, Spring Security emits:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
```

This is the anti-cache set for sensitive responses. Spring Security allows the application **to set `Cache-Control` itself for public assets**; once the response already carries an application policy, the corresponding security header writer does not necessarily add the default set. In Servlet, `CacheControlHeadersWriter` skips defaults when `Cache-Control`, `Pragma`, `Expires`, or status `304` is already present. In WebFlux, verify final response behavior for the exact library version in use.

**There is no need to disable all security headers** just to cache JS, CSS, or images. Headers such as HSTS, CSP, and `X-Content-Type-Options: nosniff` still serve their own protective purposes. CORS does not stop a shared cache from serving the wrong body, CSRF does not replace a cache policy, and MIME sniffing protection does not replace setting `Cache-Control`.

### 7.1. Division of Responsibilities Across Layers

- **Spring Security / application:** authenticate/authorize; emit `Cache-Control` matching sensitivity; ensure sensitive errors/redirects are not unintentionally cached.
- **Reverse proxy:** preserve response headers accurately; restrict shared caching to explicitly identified public URLs; avoid cache keys that mix users.
- **CDN:** enforce edge rules compatible with origin; never force TTLs on sensitive APIs; handle query strings and variants properly; support invalidation when needed.
- **Browser/front-end:** obey response policies; on logout clear local state, tokens, and any sensitive service worker cache entries if misused; never keep data longer than security policy permits.
- **Verification suite:** distinguish Spring unit tests from end-to-end tests traversing all proxies/CDNs.

## 8. Spring MVC (Servlet) Configuration

Example application where `/assets/**` holds public JS/CSS, `/public/**` holds fixed-URL public content, and `/api/me` holds private data. This is an illustrative template; adjust rules to match your product's real authentication model.

### 8.1. Keeping Spring Security Headers and Access Control

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/assets/**", "/public/**").permitAll()
            .requestMatchers("/api/me").authenticated()
            .anyRequest().authenticated());

        // Do not disable default security headers.
        return http.build();
    }
}
```

For `GET /api/me`, the application can also explicitly set `no-store` so the policy does not depend on whether the default header writer runs.

### 8.2. Servlet Controller Returning User Data

```java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class MeServletController {

    @GetMapping("/api/me")
    ResponseEntity<Map<String, String>> me(Authentication authentication) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", authentication.getName()));
    }
}
```

This snippet uses `authentication.getName()` for illustration. Real applications need a service/DTO fetching permitted data, verifying resource ownership, and avoiding returning unnecessary sensitive fields.

### 8.3. MVC Resource Handler Caching Only Public Content

```java
import java.time.Duration;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class StaticMvcConfig implements WebMvcConfigurer {

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
            .addResourceLocations("classpath:/static/assets/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofDays(365)).cachePublic());

        registry.addResourceHandler("/public/**")
            .addResourceLocations("classpath:/static/public/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofMinutes(5)).cachePublic());
    }
}
```

Use long TTLs only with **content-hashed URLs**, changing the URL whenever bytes change. `CacheControl.maxAge(...).cachePublic()` in the example does not automatically add `immutable`; if that directive is needed, configure the appropriate mechanism for your framework/edge version and verify actual headers. Never use a public resource handler to serve customer documents.

In Spring Boot MVC, implementing `WebMvcConfigurer` is normally sufficient for customizing resource handlers; avoid adding `@EnableWebMvc` when you only want to add policies, as it can alter auto-configuration.

## 9. Spring WebFlux (Reactive) Configuration

WebFlux shares the same HTTP cache rules, using `SecurityWebFilterChain` and resource config under `org.springframework.web.reactive.config`.

### 9.1. SecurityWebFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain filterChain(ServerHttpSecurity http) {
        return http.authorizeExchange(auth -> auth
                .pathMatchers("/assets/**", "/public/**").permitAll()
                .pathMatchers("/api/me").authenticated()
                .anyExchange().authenticated())
            .build();
    }
}
```

### 9.2. WebFlux Resource Handler

```java
import java.time.Duration;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.web.reactive.config.ResourceHandlerRegistry;
import org.springframework.web.reactive.config.WebFluxConfigurer;

@Configuration
class StaticWebFluxConfig implements WebFluxConfigurer {

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
            .addResourceLocations("classpath:/static/assets/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofDays(365)).cachePublic());

        registry.addResourceHandler("/public/**")
            .addResourceLocations("classpath:/static/public/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofMinutes(5)).cachePublic());
    }
}
```

### 9.3. `no-store` Response in Reactive

```java
import java.security.Principal;
import java.util.Map;
import reactor.core.publisher.Mono;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class MeReactiveController {

    @GetMapping("/api/me")
    Mono<ResponseEntity<Map<String, String>>> me(Mono<Principal> principal) {
        return principal.map(p -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", p.getName())));
    }
}
```

This is an **alternative** to Servlet in Section 8; do not register both controllers on the same route within one app. For functional endpoints, return `ServerResponse` with the matching headers. With `ServerHttpResponse`, headers must be set before the response commits. The asynchronous nature of `Mono`/`Flux` does not alter `Cache-Control` semantics.

## 10. Configuring Shared Caches at Reverse Proxy and CDN

There is no single cache configuration that fits every vendor. Express policies by **path and sensitivity**, then translate them into specific Nginx, gateway, or CDN configuration.

**Policy pseudocode** example, not vendor-specific syntax:

```text
ROUTE /assets/*:
    cache_class = SHARED_ALLOWED
    require_public_response = true
    use_origin_cache_control = true
    cache_key = host + full_path + relevant_query_and_variants

ROUTE /public/*:
    cache_class = SHARED_ALLOWED
    use_origin_cache_control = true
    cache_key = host + full_path + relevant_query_and_variants

ROUTE /api/me, /api/account/*, /dashboard, /auth/*:
    cache_class = BYPASS
    store_response = false
    forward_authentication_context = true

DEFAULT:
    cache_class = BYPASS
    # Expand shared caching only when each route is confirmed public
```

An "allowlist of public URLs" strategy limits the chance of a CDN accidentally caching an authenticated API. These paths are only examples; SPA fallbacks, dynamic resource paths, tenants/subdomains, and URL normalization rules in real infrastructure must all be audited.

### 10.1. Checklist of Edge Properties to Verify

1. **Cache rules:** does it force-cache every GET/extension? Could it accidentally include `/account/avatar.css`, `/profile`, or private JSON?
2. **Origin headers:** does the edge honor `no-store`/`private`, or is it overriding them to `public`?
3. **Cache key:** are host, path, query, `Accept-Encoding`, language, and public variants separated accurately? Could tenants mix if host is omitted?
4. **Cookie/Authorization:** are account-bound requests bypassed? Are auth headers forwarded to Spring when needed?
5. **Errors/redirects:** does the edge cache `302` login redirects, `401`, `403`, or `404`? Some caches store errors for a duration, producing hard-to-reproduce bugs.
6. **TTL and stale:** do edge rules allow serving stale on origin errors? Allow only for public content that tolerates staleness.
7. **Purge/invalidation:** when fixing rules, are potentially affected stored entries invalidated? Changing policy does not automatically delete every old cached entry immediately.

### 10.2. Conceptual Example with Nginx

Nginx can cache upstream responses via `proxy_cache`. To avoid pasting out-of-context config, the snippet below shows only **routing intent**, not a complete config file:

```nginx
# Assume proxy_cache_path, upstream, and server are already declared.

location /assets/ {
    proxy_pass http://spring_origin;
    proxy_cache public_assets;
    # Honor Cache-Control emitted by origin.
    # Only genuinely public asset paths enter here.
}

location /api/ {
    proxy_pass http://spring_origin;
    proxy_cache off;
    # Forward authentication context per application configuration.
}
```

`proxy_cache off` prevents Nginx from using a cache zone for that location; configuration must still consider any upstream/front proxies. If `/dashboard` is outside `/api/`, it needs its own bypass rule. Never copy a `proxy_cache` rule onto `location /` without confirming every GET is public.

With managed CDNs, concepts like cache rules, bypass rules, cache keys, and edge TTLs apply. Always read the actual configuration, because **a CDN can apply caching rules differently from Nginx and from standard HTTP policies when operators explicitly override them**.

## 11. Two Vulnerability Patterns and One Common Operational Pitfall

### 11.1. Cross-User Caching: Replaying Bodies Across Accounts

Condition: endpoint `GET /api/me` varies by cookie, yet a shared cache is keyed only by URL.

Impact: User B can receive User A's data without B's request ever hitting the origin. The fix is `no-store`, bypassing shared caches, enforcing authorization at the origin when real requests arrive, and testing **multiple identities on the same URL**.

### 11.2. Web Cache Deception

Some systems have dynamic routes that the application resolves as personal resources, while a CDN treats URLs **that look like static files** as cacheable. Example (illustrating the risk, router-dependent):

```text
/account/profile.css
```

If the origin still renders Alice's HTML profile for this URL while the CDN force-caches it because of `.css`, the private body can be stored as a public asset. You must:

- Ensure routers never return sensitive HTML for disallowed URL variants.
- Never rely solely on file extensions to decide shared caching; use an allowlist of routes that truly serve static assets.
- Return `no-store` for private responses even if unusual suffixes or queries are appended to the URL.
- Test path variants only in authorized environments, never against external systems without permission.

### 11.3. Cache Poisoning and Variant Mismatch

**Cache poisoning** occurs when a request with caller-controlled attributes influences the response, and that response is stored and served to others under an insufficiently specific cache key. For example: public HTML changes content based on a header the proxy omits from its cache key or `Vary`.

Prevention involves identifying every request component affecting the representation, validating inputs, setting appropriate `Vary` for public content, synchronizing cache keys with the origin, and never caching identity-dependent responses. Never use `Vary` as a way to "justify" shared-caching per-user profiles.

### 11.4. Negative Caching and Lingering Stale Entries

A CDN may retain `404` or error responses according to its rules. Deploying HTML before assets can cause `404` responses for missing assets to be cached; even after uploading the files, users still see errors until cache expiration or purge.

Similarly, after fixing a private response that was once publicly cached, changing `Cache-Control` at the origin alone is not enough to assume every old copy is gone. Verify purge/invalidation rules and effectiveness across edge PoPs.

## 12. Layer-by-Layer HTTP Testing

### 12.1. Comparing Origin and Edge

Test **actual GET requests**, not just `HEAD` (handlers or proxies may treat the two methods differently). For public resources:

```bash
curl -sS -D - -o /dev/null \
  'https://app.example.com/assets/app.74ea2d.js'
```

Expectation: `Cache-Control` has `public` and a long TTL (if configured like the example), accurate `Content-Type` (JavaScript typically `text/javascript`), `X-Content-Type-Options: nosniff` when Spring Security headers apply, and edge headers reflecting policy-compliant caching.

For private APIs:

```bash
curl -sS -i \
  -H 'Authorization: Bearer <test-token-of-alice>' \
  'https://app.example.com/api/me'
```

Expectation: response contains `Cache-Control: no-store`; body belongs to Alice. Use test tokens and avoid putting real cookies/bearer tokens in reports and logs.

To compare origin directly with edge, use an **authorized origin endpoint with proper Host/TLS routing** in a test environment; do not skip HTTPS or certificate validation just to simplify tests. Compare `Cache-Control`, `Age`, `Vary`, status, and body. Some CDNs emit `X-Cache` or `CF-Cache-Status` depending on their configuration.

### 12.2. Two-Account Testing Must Traverse the Real Cache Path

| Step | Request | Expectation |
| --- | --- | --- |
| 1 | Alice `GET /api/me` via CDN | `200`, Alice's data, `no-store` |
| 2 | Alice requests same URL again | Accurate Alice data; no unauthorized shared reuse |
| 3 | Bob `GET /api/me` **same URL** via CDN | Only Bob's data, zero Alice data |
| 4 | Bob sends Alice's `If-None-Match` (if endpoint uses validators) | Never returns `304`/Alice's body when validator does not apply to Bob's representation |
| 5 | Alice logs out and retries with invalidated session | Unauthenticated response (`401`, login redirect, etc.) per config; never replays old data |
| 6 | Unauthenticated user calls old URL | Neither Alice's nor Bob's body returned |
| 7 | Two users fetch public asset at same URL | Shared cache permitted to serve identical bytes; HIT observable if supported |

Inspect the body **together with identity**, rather than checking only `status=200` or the `Cache-Control` header. Ensure test accounts have distinct data so cross-user mixing is obvious.

### 12.3. Do Not Let DevTools Settings Mislead Conclusions

In Chrome/Edge Developer Tools > Network, **Disable cache** alters browser HTTP cache usage while DevTools is open. Test both enabled and disabled states as needed, as well as hard reload, normal reload, Back/Forward, and service workers. A `304` may be normal revalidation rather than data loss or a vulnerability.

If the app is an SPA/PWA, clear in-memory state, client query caches, and `CacheStorage` when switching accounts. HTTP `no-store` does not automatically purge storage layers explicitly created by JavaScript.

## 13. Automating Tests in Spring MVC and WebFlux

The tests below verify **headers and behavior at the application origin**. They must be complemented by tests through the CDN/reverse proxy, because in-process tests do not simulate an upstream shared cache.

### 13.1. Servlet with MockMvc

Spring Boot Test example with `spring-security-test` and `MockMvc` enabled alongside Spring Security filters:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ServletCachePolicyTest {

    @Autowired MockMvc mvc;

    @Test
    void personalResponseMustNotBeStored() throws Exception {
        mvc.perform(get("/api/me").with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL, containsString("no-store")))
            .andExpect(jsonPath("$.user").value("alice"));
    }

    @Test
    void accountResponseBelongsToCurrentUser() throws Exception {
        mvc.perform(get("/api/me").with(user("bob")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.user").value("bob"));
    }
}
```

This test targets the Servlet example with the `/api/me` controller in Section 8. If your real app uses bearer tokens, form login, sessions, or custom security configuration, use the matching test setup.

### 13.2. WebFlux with WebTestClient

With `WebTestClient` bound to `ApplicationContext` and `springSecurity()` from `spring-security-test`:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
class ReactiveCachePolicyTest {

    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient().build();
    }

    @Test
    void personalResponseMustNotBeStored() {
        client.mutateWith(mockUser("alice"))
            .get().uri("/api/me")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueMatches(
                "Cache-Control", ".*no-store.*")
            .expectBody().jsonPath("$.user").isEqualTo("alice");
    }
}
```

This test confirms the policy in the WebFlux app and Alice's payload. To prove **there is no cross-user leak through the CDN**, execute the multi-session scenario across the network path traversing the shared cache in Section 12.2.

### 13.3. Testing Public Resources

Snippet example with MockMvc and a properly packaged `/assets/app.74ea2d.js` fixture:

```java
mvc.perform(get("/assets/app.74ea2d.js"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        HttpHeaders.CACHE_CONTROL, containsString("public")))
    .andExpect(header().string(
        HttpHeaders.CACHE_CONTROL, containsString("max-age=31536000")));
```

If testing `nosniff`, ensure the response passes through the Spring Security filter chain and carries `X-Content-Type-Options: nosniff`. This unit test does not verify cache HITs at proxies or CDNs.

## 14. Diagnostic Workflow When Caching Conflicts with Security

When an endpoint returns wrong data or assets fail to cache, investigate in order:

1. **Classify the response:** public or personalized? Does it depend on session, tenant, cookie, `Authorization`, or another header?
2. **Observe Spring origin:** status, response body, `Cache-Control`, `Vary`, `ETag`, `Last-Modified`, and applied security rules.
3. **Observe reverse proxy/CDN:** normalized URL, cache key, TTL/bypass rules, final headers, `Age`, and HIT/MISS status if available.
4. **Observe browser:** conditional requests, `304`, memory/disk cache, bfcache, service worker, and SPA state.
5. **Reproduce with two accounts:** same URL, distinct test data; test after logout and permission changes.
6. **Remediate and re-verify:** fix the policy at the misbehaving layer, purge potentially tainted cached entries if needed, and re-run the scenario over the exact domain/infrastructure that failed.

| Symptom | Primary suspect | Resolution |
| --- | --- | --- |
| Bob sees Alice's JSON | Shared cache collided on key or force-cached personal endpoint | `no-store` + bypass + inspect cache key + purge old entries |
| Origin returns `no-store` yet edge returns `public` | CDN/gateway overrides headers | Fix edge rules; compare response after each tier |
| Browser still shows private screen after logout | SPA state, bfcache, service worker, or old cache | Invalidate session, clear state, test Back/Forward and private pages |
| JS re-downloads every time | Asset receiving default anti-cache header set | Set dedicated policy for hashed public assets; keep default security headers for APIs |
| Old JS does not update after deploy | Unchanged URL with overly long TTL | Rename by content hash, update HTML/manifest, and manage old assets |
| New HTML yet assets return `404` persistently | HTML deployed before assets or CDN cached error | Upload assets first; adjust negative caching/purge |
| Same resource serves wrong language | Broken cache key or `Vary: Accept-Language` | Align variant handling between origin and edge |
| `304` returned even though user lost permission | Origin/edge revalidated before checking permissions | Enforce authorization before validators; use `no-store` for sensitive content |
| Large `Age` despite small `max-age` header | Edge TTL override, stale policy, or header from another layer | Inspect edge config and logs; never infer from a single header |
| Proxy caches `302`/`404` unintentionally | Overbroad status/negative-cache rule | Scope caching by route, status, sensitivity, and TTL |

**Distinguishing root causes:** Seeing `X-Cache: HIT` on public JS is not a bug; seeing HIT on a personal profile requires immediate verification. No single HTTP header alone proves the entire system obeys caching policy.

## 15. Comprehensive Hands-on Exercise

An order management system has four routes:

- `GET /api/orders/me`: per-user order history.
- `GET /dashboard`: post-login HTML page.
- `GET /assets/app.89a07c.js`: public bundle with a hashed filename.
- `GET /public/shipping-rules.json`: public shipping rules updated at an existing URL.

Spring Security currently sends its default header set. A CDN is experimentally configured to cache **every GET returning status 200** for ten minutes keyed by `Host + Path`, ignoring query strings and cookies.

**Tasks:**

1. Identify the two endpoints at risk of data leakage and explain why a cache hit can bypass Spring Security.
2. Assign `Cache-Control` for all four routes; determine which routes allow shared caching and why.
3. Propose CDN rules based on a public-resource allowlist, proper handling of `Cookie`/`Authorization`, query strings, and `Vary`.
4. Write a test simulating Alice and Bob calling the **same URL** through the CDN; specify observed bodies, headers, and statuses.
5. Log Alice out and press Back/Forward: identify non-HTTP-cache mechanisms that must also be checked.
6. If `shipping-rules.json` is updated at a fixed URL, explain how `max-age=300` differs from `no-cache`.
7. If the CDN caches a `404` for an undeployed bundle, propose the proper release order and how to handle the cached error.

**Solution guide:**

- `/api/orders/me` and `/dashboard` carry user-specific data, so use `no-store`; edge **bypasses and does not store**.
- `/assets/app.89a07c.js` is public and can use `public, max-age=31536000, immutable` if URLs genuinely change when bytes change and deployment guarantees the asset exists.
- `/public/shipping-rules.json` can use `public, max-age=300` if up to ~5 minutes of staleness is acceptable, or `public, no-cache` to cache the body while requiring revalidation on every reuse.
- Fix the "cache all GETs" rule by allowlisting only public assets/data; handle queries and variants accurately; never put private APIs in a shared cache.
- Test Alice/Bob and logout against the real domain; inspect origin, CDN, and browser. Clear SPA/service worker state and manage sessions server-side.
- Deploy assets before HTML references them, retain old versions appropriately, and check/purge negative caches if triggered.

## References

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): private/shared caches, cache keys, freshness, `Vary`, `Authorization`, conditional responses, and storage rules.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): `304 Not Modified`, validators, and HTTP representations.
- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): default anti-cache headers and application control over policies.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): Servlet security headers configuration.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): WebFlux security headers configuration.
- [Spring Framework — MVC Static Resources](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-config/static-resources.html): `ResourceHandlerRegistry`, versioning, and `CacheControl`.
- [Spring Framework — WebFlux Static Resources](https://docs.spring.io/spring-framework/reference/web/webflux/config.html): static resources in WebFlux.
- [MDN — HTTP Caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching): browser caches, shared caches, `no-store`, `private`, and revalidation.
- [OWASP — Web Cache Deception](https://owasp.org/www-community/attacks/Web_Cache_Deception): risk of dynamic URLs being cached as static content.
