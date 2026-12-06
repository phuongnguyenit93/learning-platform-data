# Vary: Origin and Preventing Incorrect Caching of CORS Policies

## 1. The Problem: One REST API Serving Multiple Origins

A system has a REST API at `https://api.example.test` and two browser applications:

- `https://shop.example.test`: storefront app.
- `https://admin.example.test`: administration app.

Both are permitted to call the API. The API uses an allowlist and returns `Access-Control-Allow-Origin` (ACAO) set to the accepted origin. Consider two requests to the same URL `GET /api/catalog`:

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://shop.example.test
Content-Type: application/json
Cache-Control: public, max-age=60

{"items":[{"id":"sku-1","name":"Java Book"}]}
~~~

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.test
Origin: https://admin.example.test

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://admin.example.test
Content-Type: application/json
Cache-Control: public, max-age=60

{"items":[{"id":"sku-1","name":"Java Book"}]}
~~~

Even though the JSON body is identical, **the ACAO header depends on the request's `Origin`**. A CDN or shared cache storing the first response solely by the path `/api/catalog` may mistakenly return `Access-Control-Allow-Origin: https://shop.example.test` to a request from the admin app. The admin browser compares ACAO against `Origin: https://admin.example.test`, sees a mismatch, and blocks JavaScript from reading the response. In practice, this manifests as an *intermittent CORS error*, depending on which request warmed the cache.

**How to express this requirement to HTTP caches:** Whenever the server produces response variants based on the request `Origin` header, it must send **`Vary: Origin`** and ensure the CDN/reverse proxy actually partitions its cache by `Origin`, or avoid caching that response in a shared cache.

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://shop.example.test
Vary: Origin
Cache-Control: public, max-age=60
Content-Type: application/json

{"items":[{"id":"sku-1","name":"Java Book"}]}
~~~

This lesson focuses on **CORS policies and caching** in REST API design: the semantics of `Vary`, preflight flows, browser/CDN cache layers, Java/Spring Security configuration, HTTP testing, and associated security risks. This knowledge applies directly when implementing pagination, `ETag`/caching, API gateways, and web authentication/authorization.

## 2. What Does CORS Actually Control?

**Cross-Origin Resource Sharing (CORS)** is the HTTP mechanism browsers use to decide whether JavaScript from one **origin** may read responses from another origin. An origin comprises **scheme + host + port**; `https://shop.example.test` differs from `http://shop.example.test`, `https://shop.example.test:8443`, and `https://admin.example.test`.

For example, a page at `https://shop.example.test` calls:

~~~javascript
const response = await fetch("https://api.example.test/api/catalog");
if (!response.ok) throw new Error("API failed");
const catalog = await response.json();
console.log(catalog.items);
~~~

The browser sends `Origin: https://shop.example.test` on a cross-origin `fetch`. After receiving the response, the browser compares the running script's origin with the CORS policy returned by the server. Missing an appropriate ACAO can cause `fetch` to fail from JavaScript's perspective even when the server actually received the request and returned HTTP `200`. DevTools may show response/error details different from what JS code is permitted to read.

**CORS is not a server-side authentication or authorization mechanism:**

- A client such as `curl`, a Java backend, or a custom HTTP client can send any `Origin` header it likes; CORS does not stop non-browser clients from calling endpoints.
- The server must still verify access tokens, scopes, tenant/owner, and per-resource permissions.
- CORS does not replace CSRF protection, `SameSite` cookies, rate limiting, or XSS prevention.
- "Origin is allowed to call the API" means only that JavaScript from that origin may read the response if all other Fetch checks pass; it does **not** mean every user on that origin is authorized to access the data.

### 2.1. Key CORS Headers

| Header | Sender | Meaning |
|---|---|---|
| `Origin` | Browser | The origin that initiated the request; input for server allowlist evaluation |
| `Access-Control-Allow-Origin` | Server | One specific origin, or `*` when permitted |
| `Access-Control-Allow-Credentials` | Server | Value `true` allowing the browser to expose responses under credentials mode `include` when other conditions pass |
| `Access-Control-Allow-Methods` | Server, in preflight | Methods allowed for that preflight |
| `Access-Control-Allow-Headers` | Server, in preflight | Request header names allowed |
| `Access-Control-Max-Age` | Server, in preflight | Duration the browser may cache the preflight result, subject to browser limits |
| `Access-Control-Expose-Headers` | Server | Additional response headers JavaScript may read, e.g., `ETag` |
| `Access-Control-Request-Method` | Browser, in preflight | Method the actual request intends to send |
| `Access-Control-Request-Headers` | Browser, in preflight | List of non-CORS-safelisted header names intended to be sent |
| `Vary` | Server | Informs HTTP caches which request headers influenced representation/response selection |

Important rule: `Access-Control-Allow-Origin` **does not accept a comma-separated list of origins**. To allow two specific origins, the server picks the **single** value matching the current `Origin` and typically emits `Vary: Origin`. Never produce `Access-Control-Allow-Origin: https://shop.example.test, https://admin.example.test`.

## 3. How Does `Vary: Origin` Work?

Under HTTP semantics, the `Vary` header declares which **request** fields influenced selecting or generating the response. A cache storing a response with `Vary: Origin` must compare the `Origin` value of the original request against that of a new request before reusing the cached entry. Put simply:

~~~text
Effective cache lookup key (conceptual model):
  method + URL + response-selection dimensions listed in Vary

When response has Vary: Origin:
  GET /api/catalog + Origin=https://shop.example.test
  differs from
  GET /api/catalog + Origin=https://admin.example.test
  differs from
  GET /api/catalog + no Origin header
~~~

This is an explanatory model, not the exact key format of every proxy/CDN. HTTP caches also obey `Cache-Control`, `Authorization`, freshness, and product-specific rules. `Vary: Origin` does not mandate caching; it specifies **how to match requests when a response is cached**.

### 3.1. Response Without `Vary: Origin`: Cache Serves the Wrong Variant

~~~mermaid
sequenceDiagram
    participant A as Browser Shop
    participant E as CDN/cache
    participant S as REST API
    A->>E: GET /api/catalog, Origin=shop
    E->>S: Cache MISS, Origin=shop
    S-->>E: 200, ACAO=shop, missing Vary
    E-->>A: 200, ACAO=shop
    participant B as Browser Admin
    B->>E: GET /api/catalog, Origin=admin
    Note over E: Cache HIT by URL, ignoring Origin
    E-->>B: 200, ACAO=shop
    Note over B: CORS check fails, JS cannot read
~~~

This scenario typically causes **availability/functional failures**. Returning Shop's ACAO to Admin **does not automatically grant read access** to Admin: browsers still require ACAO to match the current origin (or a valid wildcard with appropriate credentials mode). Data-disclosure risks arise when combined with other flaws, such as broken allowlist policies, proxies rewriting headers arbitrarily, caches mixing user-private responses, or confidential payloads marked `public`.

### 3.2. Response With `Vary: Origin`: Cache Separates Variants

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://shop.example.test
Vary: Origin
Cache-Control: public, max-age=60
~~~

Then:

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.test
Origin: https://admin.example.test

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://admin.example.test
Vary: Origin
Cache-Control: public, max-age=60
~~~

The two responses are treated as two variants for the same URL. When a Shop request returns within the freshness lifetime, the cache can serve the Shop variant; likewise Admin receives the Admin variant. If a new request arrives with `Origin: https://attacker.example` outside the allowlist, the cache must not reuse the Shop or Admin variant under the same key.

### 3.3. When Is `Vary: Origin` Needed or Not Needed?

| Server Configuration | Does ACAO Depend on Origin? | Caching Policy |
|---|---|---|
| Public API always returning `Access-Control-Allow-Origin: *`, no credentials | No | `Vary: Origin` not needed **for CORS alone**; still evaluate other `Vary` headers if representations change |
| API always returning one fixed origin in ACAO, identical across responses | No | No `Vary: Origin` needed if truly no variance by `Origin` |
| API with multi-origin allowlist reflecting the permitted origin | Yes | **`Vary: Origin`**; verify CDN honors it |
| API emitting ACAO only for allowlisted origins, omitting it otherwise | Yes | `Vary: Origin` **even on rejected/no-origin responses** by design, if those responses can be cached |
| API serving user/tenant-specific content plus ACAO | Potentially | Needs both `Vary: Origin` and **private-data cache protection** (`private`/`no-store`, or dedicated cache keys/policies), not `Vary` alone |

If the server always sets `Cache-Control: no-store` and caches obey it, responses are not stored, so serving a wrong cached variant does not occur. Even so, `Vary` accurately describes that the policy header depends on `Origin` and helps if caching is enabled later. Keep in mind misconfigured edge caches can ignore HTTP headers.

### 3.4. Preserving Existing `Vary` Values

If the API already uses gzip/encoding or negotiation, it may return:

~~~http
Vary: Accept-Encoding, Accept-Language, Origin
~~~

**Do not overwrite** `Vary: Accept-Encoding` with just `Vary: Origin`, as that drops a representation distinction. Multiple `Vary` header fields are valid in HTTP syntax, though proxies should merge/append them consistently for readability and processing. Header names are case-insensitive. `Vary: Origin` refers to the **request header**, not the response's `Access-Control-Allow-Origin`.

## 4. CORS Actual Requests, Preflight, and Distinct Caches

### 4.1. Requests That Do Not Require Preflight

A simple `GET` with no non-safelisted request headers and meeting other conditions may skip preflight:

~~~http
GET /api/catalog HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://shop.example.test
Vary: Origin
Content-Type: application/json
Cache-Control: public, max-age=60

{"items":[]}
~~~

The browser decides whether JavaScript reads the response from ACAO and credentials mode. For shared public bodies, shared caches can store them per policy. For account/tenant-specific responses, handle caching carefully as in section 6.

### 4.2. Requests That Require Preflight

Suppose JavaScript plans to call `GET /api/orders` with an `Authorization` header. The browser typically sends an `OPTIONS` preflight announcing the intended method and header names:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

If the server allows this request, the preflight response may be:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
Content-Length: 0
~~~

The browser checks the preflight before sending the actual `GET` carrying the access token:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Authorization: Bearer example-access-token

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://shop.example.test
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"orders":[{"id":"ord-101"}]}
~~~

Because `OPTIONS` responses depend on **`Origin`**, **`Access-Control-Request-Method`**, and **`Access-Control-Request-Headers`**, any HTTP/edge cache handling this response type must factor in all three dimensions. For instance, two requests to `OPTIONS /api/orders`—one asking `GET + authorization` and another asking `DELETE + x-admin-key`—must receive independent policy decisions; never reuse the first preflight response to approve the second.

**Two cache types that must not be conflated:**

1. **Browser CORS-preflight cache**: a specialized cache governed by Fetch; `Access-Control-Max-Age: 600` guides how long preflight results may be reused (subject to browser caps). It is distinct from the standard HTTP cache and does not store `GET` payloads.
2. **HTTP cache/CDN**: operates under HTTP response caching semantics. `Vary` governs matching stored variants. `OPTIONS` responses **are not cacheable in standard HTTP caches under standard semantics**; if a CDN/edge enables custom `OPTIONS` caching, it must isolate keys and policies across all three request headers or avoid caching `OPTIONS` altogether.

`Access-Control-Max-Age` does **not** let a CDN cache JSON for 600 seconds, and `Cache-Control: public, max-age=600` on `GET` does **not** tell the browser to skip preflight. Those are separate decisions.

### 4.3. Never Use Preflight as API Access Control

Preflights may be handled before authentication by a CORS filter so the browser knows whether the request may proceed. A preflight does not mean any token was verified, and you should not expect the actual request's token to decide a tokenless preflight. The actual request must still pass through Spring Security Resource Server and the authorization layer, whether or not the browser sent `OPTIONS` beforehand.

Non-browser clients can call `POST`/`PATCH` directly without any preflight. The API must still verify scopes/roles/ownership, CSRF when using cookies, body validation, idempotency, and business constraints.

## 5. Which Cache Key Is Sufficient?

### 5.1. Caching CORS Variants

For a public endpoint returning the same body to everyone with a dynamic ACAO, suppose the server permits Shop and Admin:

| Request | Variant to Consider | Expected Result |
|---|---|---|
| `GET /api/catalog`, `Origin: shop` | `URL + Origin=shop` | ACAO equals Shop |
| `GET /api/catalog`, `Origin: admin` | `URL + Origin=admin` | ACAO equals Admin |
| `GET /api/catalog`, disallowed Origin | `URL + Origin=other` | Must not emit ACAO for invalid origin; may return `403` per CORS processor |
| `GET /api/catalog`, no Origin | `URL + Origin=absent` | Must not automatically match Shop/Admin variant |

This table is a conceptual cache-key model; real proxies can compute keys from URL, headers, host, encoding, and other policies. If a CDN is configured with a **custom cache key** that ignores `Vary`, adding headers alone fixes nothing. Configure the CDN to forward `Origin`, key caches by normalized `Origin`, or disable caching on affected routes. Never synthesize ACAO at the edge from an arbitrary request `Origin`: reflect an origin **only after allowlist validation**.

### 5.2. Caching User- or Tenant-Specific Content

**`Vary: Origin` does not protect content that depends on `Authorization` or `Cookie`.** Two users accessing from `https://shop.example.test` share the **same `Origin`**, yet must never receive each other's order data.

Example private data response:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://shop.example.test
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"orders":[{"id":"ord-alice-101"}]}
~~~

Use `Cache-Control: no-store` for sensitive data to prevent any HTTP caching; `private` stops shared caches from storing yet still permits browser caching without `no-store`. Even though HTTP defines special rules for responses to requests carrying `Authorization`, never assume every custom CDN, gateway, or code cache implements them faithfully. **Never mark personal responses `public`** without explicit cache partitioning and content protection.

If application/Redis caching of authorized data is truly necessary, cache keys and authorization checks must include tenant, actor or permission slice, query parameters, policy version, and invalidation on membership changes. Such keys belong to **business-level caching**, distinct from HTTP `Vary: Origin`. Avoid putting raw access tokens into cache keys or logs.

### 5.3. ETag, 304, and Variants

When endpoints use `ETag`/`If-None-Match`, keep `Vary` consistent across `200 OK` and `304 Not Modified` responses in cache policies. An intermediary must not drop `Vary` and merge `Origin` variants during revalidation. For personal data, `ETag` must reflect the user/tenant-specific representation, and authorization checks must still run before returning `304`.

### 5.4. CORS and CDN: Choosing a Strategy

Three sensible strategies exist, depending on the endpoint:

- **No shared caching:** account APIs, personal info, tenant data. Enable `no-store` while returning accurate CORS headers.
- **Public caching partitioned by Origin:** public responses with identical bodies whose ACAO comes from an allowlist. Emit `Vary: Origin` and configure the CDN to honor/key by `Origin`.
- **Edge-applied CORS headers:** the edge caches one origin-independent public body, then validates `Origin` against an allowlist and attaches a valid ACAO on **each response**. This reduces cache variants, but requires strict design, testing, and monitoring so arbitrary `Origin`s are never reflected. If the edge relies on dynamic upstream headers, avoid two CORS layers emitting duplicate or conflicting ACAO values.

Never claim "setting `Vary: Origin` is complete security." It solves **one cache-variation dimension**.

## 6. Designing Safe Allowlists and Credentials

### 6.1. Exact Origins and `*`

Permit `https://shop.example.test` and `https://admin.example.test` via exact matching. Never match with `endsWith("example.test")`, which admits spoofed domains like `notexample.test`, and never use `contains("trusted")`. For multiple subdomains, use tightly scoped patterns while accounting for subdomain control and subdomain-takeover risks. Scheme and port must match accurately.

The special origin `null` can come from sandboxes, `file:`, or opaque-origin contexts. Do not allow `Origin: null` by default, as it can open unexpected access paths. Never return `Access-Control-Allow-Origin: <arbitrary Origin>` for every request, especially with cookies.

`Access-Control-Allow-Origin: *` fits **public resources that do not use credentials** and need no origin restriction. For requests with credentials mode `include`, browsers reject `*` for ACAO; the server must return one explicit origin and `Access-Control-Allow-Credentials: true` for the client to read the response. ACAO can never be a multi-origin list.

### 6.2. Credentialed Requests Are Not Automatically Safe Because of CORS

If the frontend calls:

~~~javascript
const response = await fetch("https://api.example.test/api/me", {
  credentials: "include"
});
~~~

cookies are sent only when browser/cookie policies permit (`SameSite`, `Secure`, domain, third-party cookie restrictions). The server needs an **exact origin** in ACAO, `Access-Control-Allow-Credentials: true`, and `Vary: Origin` when using a dynamic allowlist.

CORS governs **JavaScript's ability to read responses**; state-changing requests can still reach the server depending on request type and browser context. For cookie sessions, use appropriate CSRF tokens/defenses, `SameSite`, and `Origin`/`Referer` checks on sensitive operations per design. `Access-Control-Allow-Credentials: true` does not replace CSRF protection. On bearer APIs, access tokens still require verification; an `orders.read` permission does not replace object/tenant authorization.

### 6.3. Headers Readable by JavaScript

If the frontend needs to read `ETag` or `X-Request-Id` from a cross-origin response, configure:

~~~http
Access-Control-Expose-Headers: ETag, X-Request-Id
~~~

This differs from `Access-Control-Allow-Headers`: **`Expose-Headers`** names response headers JavaScript wants to read, whereas **`Allow-Headers`** names request headers the browser wants to send. `Authorization` typically belongs in preflight `Access-Control-Allow-Headers` when the frontend sends bearer tokens.

## 7. Implementation in Java/Spring Boot

Example using Java 17+, Spring Boot 3.x, Spring Security 6.x. The REST API accepts Bearer access tokens in headers for private endpoints, while `/api/catalog` is a cacheable public endpoint. Typical dependencies: `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-test`, `spring-security-test`.

### 7.1. CORS Should Run Before Authentication

Spring Security must evaluate preflights before filters requiring an access token, because preflights are not authenticated actual requests. Use `CorsConfigurationSource` and `http.cors(...)`:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ApiSecurity {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://shop.example.test",
            "https://admin.example.test"
        ));
        cors.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-Request-Id"
        ));
        cors.setExposedHeaders(List.of("ETag", "X-Request-Id"));

        // Example uses bearer tokens and no cross-origin cookies.
        cors.setAllowCredentials(false);
        cors.setMaxAge(600L);  // Browser preflight cache, in seconds.

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .cors(Customizer.withDefaults())
            // Suitable only for stateless APIs relying on Bearer headers,
            // NOT using browser cookies as authentication credentials.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s ->
                s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/catalog").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders", "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

A real JWT Resource Server configuration also needs the API's trusted issuer and audience:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.test
~~~

Spring Resource Server with an issuer validates baseline JWT claims as configured; **add an audience validator** requiring tokens targeted at this API (e.g., `aud=shop-api`). Reject OIDC ID tokens whose `aud` targets a web client. Standalone validator example:

~~~java
OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
    jwt.getAudience() != null && jwt.getAudience().contains("shop-api")
        ? OAuth2TokenValidatorResult.success()
        : OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Wrong audience", null));
~~~

Combine this validator with `JwtValidators.createDefaultWithIssuer(...)` on your `JwtDecoder` so default validators are preserved. The security sample above focuses on CORS/caching and does not imply Spring automatically enforces tenant/ownership solely from scopes.

**CORS in Spring:** When configuring `CorsConfiguration` through Spring's CORS infrastructure, its default processor normally appends `Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers` to processed responses. Always **inspect real responses both from the app and behind the CDN/proxy**, since gateways, custom filters, or caches can overwrite or strip headers. Never add a custom filter that unconditionally reflects `Origin` or overwrites existing `Vary` headers.

### 7.2. Cacheable Public Endpoints

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CatalogController {
    @GetMapping("/api/catalog")
    ResponseEntity<Map<String, Object>> catalog() {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.maxAge(
                java.time.Duration.ofSeconds(60)).cachePublic())
            .body(Map.of("items", List.of(
                Map.of("id", "sku-1", "name", "Java Book")
            )));
    }
}
~~~

The catalog body is **public and does not vary by user, cookie, tenant, or token** in this example. Because ACAO varies by allowed `Origin`, the response must include `Vary: Origin` if cached in a shared cache. If the body also varies by `Accept-Language`, `Accept-Encoding`, version, or filters, cache policies and `Vary`/keys must include all relevant dimensions.

### 7.3. Private Endpoints: Valid CORS Without Shared Caching

An orders API returning data based on an access token and actual permissions should configure:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {
    @GetMapping("/api/orders")
    ResponseEntity<String> myOrders() {
        // Illustrates cache headers; data must be fetched using verified
        // principal, tenant, and object-level authorization.
        String authorizedJson = "{\"orders\":[]}";
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(authorizedJson);
    }
}
~~~

This controller code illustrates only cache headers; **it does not represent complete business logic**. Real endpoints must verify principal, tenant, and owner/role before querying. For private data, prefer `no-store` where appropriate rather than public caching, even when `Vary: Origin` is present.

### 7.4. When Using Cross-Origin Cookies

If the app requires session cookies and cross-origin `credentials: "include"`, set `cors.setAllowCredentials(true)` **only** with a trusted explicit origin list; never use `allowedOrigins("*")`. Also replace the stateless/no-CSRF setup above with proper session policies, `SameSite`/`Secure` cookies, and CSRF protection. Credentialed cross-origin configs **must never be combined verbatim** with a `csrf.disable()` meant for stateless bearer APIs.

Test both actual responses and preflights in credentialed mode, since returning a valid ACAO without `Access-Control-Allow-Credentials: true` still causes the browser to block JavaScript access when credentials mode is `include`.

## 8. HTTP Debugging with curl and DevTools

To observe responses behind the server and edge, use `curl` with a simulated `Origin`. `curl` does not enforce CORS like a browser, so results **verify headers only**, not that JavaScript can definitely read the response.

~~~bash
curl -i 'https://api.example.test/api/catalog' \
  -H 'Origin: https://shop.example.test'

curl -i 'https://api.example.test/api/catalog' \
  -H 'Origin: https://admin.example.test'

curl -i 'https://api.example.test/api/catalog' \
  -H 'Origin: https://unknown.example.test'
~~~

Expected: the two allowlisted origins receive ACAO matching their respective origins; the non-allowlisted origin is rejected or receives no ACAO (depending on the CORS processor) and **never** receives an unauthorized `Access-Control-Allow-Origin: *`. On cacheable responses, inspect `Vary: Origin`. Use DevTools Network/Headers to compare `Origin`, ACAO, `Vary`, `Cache-Control`, and CDN `Age`/cache-status headers.

Test preflight:

~~~bash
curl -i -X OPTIONS 'https://api.example.test/api/orders' \
  -H 'Origin: https://shop.example.test' \
  -H 'Access-Control-Request-Method: GET' \
  -H 'Access-Control-Request-Headers: authorization'
~~~

Test disallowed methods or headers:

~~~bash
curl -i -X OPTIONS 'https://api.example.test/api/orders' \
  -H 'Origin: https://shop.example.test' \
  -H 'Access-Control-Request-Method: DELETE' \
  -H 'Access-Control-Request-Headers: x-admin-secret'
~~~

The second request must not be granted preflight approval under the sample configuration. Spring returning `403` for invalid preflights is processor behavior; check your actual HTTP contract against your framework configuration and version.

**Workflow for diagnosing intermittent failures:**

1. Check each request with/without `Origin`, allowed origins, `credentials` mode, and preflight validity.
2. Compare responses **directly from the origin server** with responses **through the CDN**; inspect ACAO, `Vary`, `Age`, cache hit/miss, and edge rule names.
3. Repeat in **Shop → Admin** and then **Admin → Shop** order, warming and purging caches in a test environment. Order-dependent failures point to caches mixing `Origin` variants.
4. For `OPTIONS`, compare `Access-Control-Request-Method` and `Access-Control-Request-Headers`; distinguish browser preflight caching from proxy caching.
5. For user data, verify dedicated cache policies so responses are never shared-cached even when CORS headers are valid.

Never disable CORS or open allowlist `*` as a "quick fix"; doing so introduces other risks and hides caching bugs.

## 9. Automated Testing in Spring MVC/Security

### 9.1. Verifying Two Allowed Origins and Vary

Use `spring-boot-starter-test` and `spring-security-test`. Integration example for section 7's configuration:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CorsCachePolicyTest {
    @Autowired MockMvc mvc;

    static final String SHOP = "https://shop.example.test";
    static final String ADMIN = "https://admin.example.test";

    @Test
    void eachAllowedOriginGetsItsOwnCorsVariant() throws Exception {
        for (String origin : new String[] { SHOP, ADMIN }) {
            mvc.perform(get("/api/catalog")
                    .header("Origin", origin))
                .andExpect(status().isOk())
                .andExpect(header().string(
                    "Access-Control-Allow-Origin", origin))
                .andExpect(result -> assertThat(String.join(
                    ",", result.getResponse().getHeaders("Vary")))
                    .contains("Origin"));
        }
    }

    @Test
    void noOriginDoesNotGetAnArbitraryAllowedOrigin() throws Exception {
        mvc.perform(get("/api/catalog"))
            .andExpect(status().isOk())
            .andExpect(header().doesNotExist("Access-Control-Allow-Origin"));
    }

    @Test
    void unknownOriginIsNotAllowed() throws Exception {
        mvc.perform(get("/api/catalog")
                .header("Origin", "https://unknown.example.test"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist("Access-Control-Allow-Origin"));
    }

    @Test
    void validPreflightHasAllVariationHeaders() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", SHOP)
                .header("Access-Control-Request-Method", "GET")
                .header("Access-Control-Request-Headers", "authorization"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin", SHOP))
            .andExpect(header().string(
                "Access-Control-Allow-Methods", containsString("GET")))
            .andExpect(header().string(
                "Access-Control-Allow-Headers", containsString("authorization")))
            .andExpect(result -> {
                String vary = String.join(
                    ",", result.getResponse().getHeaders("Vary"));
                assertThat(vary).contains(
                    "Origin",
                    "Access-Control-Request-Method",
                    "Access-Control-Request-Headers");
            });
    }

    @Test
    void forbiddenPreflightHeaderIsRejected() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", SHOP)
                .header("Access-Control-Request-Method", "GET")
                .header("Access-Control-Request-Headers", "x-admin-secret"))
            .andExpect(status().isForbidden());
    }
}
~~~

These tests verify responses at the **Spring app** layer; they do not prove the CDN honors `Vary`. If an environment emits multiple `Vary` headers or a gateway merges values, join/split and normalize fields in assertions instead of relying on one exact string. `MockMvc` also does not simulate full Fetch logic, browser preflight caching, or CDN HTTP caching; corresponding end-to-end integration tests are needed.

### 9.2. Testing Caching with Two Origins in Reversed Order

In staging with a real CDN or proxy cache:

1. Purge/create an isolated test cache namespace.
2. Call public `GET` with `Origin: shop` to populate the cache; call the same URL with `Origin: admin`; confirm the second ACAO is Admin.
3. Repeat in **Admin → Shop** order; confirm the second ACAO is Shop.
4. Call the same URL without `Origin` and with a disallowed `Origin`; neither should receive an improper ACAO.
5. Call each origin again to confirm cache hits still carry the right ACAO; check `Age` or cache-status if supported by the CDN.
6. Vary method and requested headers in `OPTIONS` if the edge uses custom preflight caching; prove an approved preflight does not authorize another combination.
7. On private endpoints, log in as different users from the same `Origin`; ensure no private data/`ETag`/response is reused across principals.

Example matrix:

| Route | Origin | Request | Expected |
|---|---|---|---|
| `GET /api/catalog` | Shop | Actual `GET` | ACAO Shop, `Vary: Origin`, public body |
| `GET /api/catalog` | Admin | Actual `GET` | ACAO Admin, `Vary: Origin`, public body |
| `GET /api/catalog` | Forbidden origin | Actual `GET` | No permissive ACAO; rejected per processor |
| `GET /api/catalog` | No `Origin` | Actual `GET` | Never accidentally reflects Shop/Admin |
| `OPTIONS /api/orders` | Shop | `GET` + `authorization` | Valid preflight with three-dimensional `Vary` |
| `OPTIONS /api/orders` | Shop | `DELETE` + `x-admin-secret` | Not accepted under policy |
| `GET /api/orders` | Shop, user A | With access token A | User A's payload, not shared-cached |
| `GET /api/orders` | Shop, user B | With access token B | User B's payload, never receives A's body |
| `GET /api/catalog` | Shop after Admin | Cache HIT | ACAO Shop remains accurate |
| `GET /api/catalog` | Admin after Shop | Cache HIT | ACAO Admin remains accurate |

### 9.3. Negative Security Testing

Add tests blocking `Origin: https://shop.example.test.attacker.test`, `http://shop.example.test`, unexpected ports, and `Origin: null` if not allowlisted. Verify the CORS filter runs before authentication so valid preflights do not fail with `401` due to a missing bearer token. Verify private actual `GET`s still require valid access tokens, scopes, and resource permissions; with an invalid token, the server returns `401`/`403` even when CORS passes. If using cookie sessions with `credentials: include`, verify CSRF on `POST`/`PATCH` and real cookie flags.

Another critical test: endpoints whose middleware adds `Vary: Accept-Encoding` or `Vary: Accept-Language` must preserve `Origin`; the edge must not overwrite `Vary` during compression or content transformation. On `304 Not Modified`, verify `Vary` remains consistent.

## 10. Practice Scenarios

### Exercise 1: Explaining an Order-Dependent Cache Bug

A CDN caches `GET /api/catalog` by URL for 10 minutes. When Shop calls first, Admin hits a CORS error; when Admin calls first, Shop hits a CORS error. The server correctly reflects origins from an allowlist.

Task: draw a sequence diagram explaining the cause, propose `Vary: Origin` and corresponding CDN changes, and explain how to verify using both cache-warming orders. Explain why this typically causes functional errors without automatically letting unauthorized origins read responses.

**Acceptance criteria:** pinpoint the incorrectly cached response header; verify CDN `Origin` forwarding and matching rather than checking only server source code.

### Exercise 2: Classifying Three Cache Types

A developer sets these headers:

~~~http
Access-Control-Max-Age: 3600
Cache-Control: public, max-age=60
Vary: Origin
~~~

Task: explain which cache each of `3600` and `60` seconds governs, under what conditions the browser can skip preflight, and under what conditions the CDN can cache `GET`; if `GET` contains user data, how must the cache policy change?

**Acceptance criteria:** do not confuse browser preflight caching with HTTP/CDN caching; never treat `Vary: Origin` as isolation between user A and user B.

### Exercise 3: Fixing a Broken Spring Configuration

Broken config:

~~~java
cors.setAllowedOrigins(List.of("*"));
cors.setAllowCredentials(true);
cors.setAllowedMethods(List.of("GET", "POST"));
cors.setAllowedHeaders(List.of("*"));
~~~

Task: fix it with an allowlist for Shop/Admin origins, handle bearer `Authorization` preflights, wire `http.cors(...)`, explain credentialed mode, and avoid disabling CSRF if the API uses cookie sessions. Add a test for spoofed origin `shop.example.test.attacker.test`.

**Acceptance criteria:** no wildcard ACAO with credentials mode `include`; valid preflights handled before authentication while actual requests remain protected.

### Exercise 4: Preflight Variant Leakage

An edge cache caches `OPTIONS` by URL. Client A's preflight `GET + authorization` succeeds; client B's preflight `DELETE + x-admin-secret` receives the same cached response. Identify the dimensions that must be separated, the corresponding `Vary` headers, and why **not caching `OPTIONS` at the edge** may be best.

**Acceptance criteria:** distinguish `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`; never equate an approved preflight to business-operation authorization.

### Exercise 5: Caching Tenant Data

Two users on the same Shop origin hold valid tokens for tenants A and B. A Redis cache stores `GET /api/orders?page=1` solely by URL, while the REST layer emits `Vary: Origin`.

Task: analyze why data still leaks; propose `no-store` for HTTP responses and design a safe business cache if needed (tenant, principal/role, filters, invalidation, per-record permissions). Write tests calling as A and then B from the same `Origin`.

**Acceptance criteria:** prevent reuse of private bodies; never confuse CORS with authorization or data caching.

## 11. Deployment Checklist and Authoritative References

Before enabling a CDN for a REST API with dynamic CORS, answer:

- Does the origin allowlist match exact scheme, host, and port? Are `Origin: null` and spoofed origins rejected per policy?
- Is the returned ACAO exactly **one** permitted origin, or `*` only for genuinely public, non-credentialed resources?
- When responses vary by `Origin`, is `Vary: Origin` present on all cacheable variants, including `304`/no-`Origin`/denied-`Origin` as appropriate?
- For preflights, are `Access-Control-Request-Method` and `Access-Control-Request-Headers` accounted for, and does the edge avoid unsafe `OPTIONS` caching?
- Does the CDN forward `Origin` and honor `Vary`, or has a custom cache key/edge rule been tested?
- Is `Cache-Control` appropriate for public/private bodies without relying on `Vary: Origin` to separate users/tenants?
- Does Spring Security process CORS before auth, while actual requests still enforce access tokens, scopes, CSRF (if cookie-based), and per-resource permissions?
- Are pre-existing `Vary` fields such as `Accept-Encoding` preserved, and do `200`/`304` share consistent policies?
- Does your test suite run Shop → Admin and Admin → Shop through a **real proxy**, plus an invalid origin?

References:

- **RFC 9110 — HTTP Semantics, Vary:** https://www.rfc-editor.org/rfc/rfc9110 (section 12.5.5).
- **RFC 9111 — HTTP Caching:** https://www.rfc-editor.org/rfc/rfc9111
- **WHATWG Fetch — CORS protocol and CORS-preflight cache:** https://fetch.spec.whatwg.org/
- **MDN — Vary HTTP header:** https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary
- **MDN — CORS:** https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS
- **Spring Security — CORS:** https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html
- **Spring Framework — CORS:** https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html

**Remember:** `Vary: Origin` informs caches that **CORS responses vary by request `Origin`**; CORS itself decides whether the browser lets JS read a response; HTTP/CDN caching decides whether a response can be reused; and authentication/authorization decide whether the caller has access to the resource. All four layers must be designed and tested together for a REST API to be both correct and secure.
