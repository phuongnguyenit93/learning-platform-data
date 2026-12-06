# Expose-Headers for Reading ETag, Location, and Metadata on the Client

> **Module:** `INTEGRATION_API_REST` — **Browser APIs** chapter. This lesson covers designing REST contracts for JavaScript `fetch()` when frontend and API live on **different origins**: using `Access-Control-Expose-Headers` to read `ETag`, `Location`, pagination metadata, rate limits, and tracing; integrating Java/Spring, conditional HTTP checks, security, and practical testing.

## 1. The Problem: DevTools Shows the Header, `fetch()` Returns `null`

An app at `https://app.example.test` creates an order via an API at `https://api.example.test`:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{"productId":"p_17","quantity":2}
~~~

The API responds:

~~~http
HTTP/1.1 201 Created
Access-Control-Allow-Origin: https://app.example.test
Location: /v1/orders/ord_42
ETag: "ord_42-v1"
Content-Type: application/json

{"id":"ord_42","quantity":2,"status":"DRAFT"}
~~~

The frontend reads the JSON body fine, yet:

~~~javascript
const response = await fetch(
  "https://api.example.test/v1/orders",
  { /* method, headers, body, token ... */ }
);
console.log(response.status);                 // 201
console.log(response.headers.get("Location")); // null
console.log(response.headers.get("ETag"));     // null
~~~

**Both headers can still appear in the Network panel and in the actual HTTP response.** JavaScript running on another origin sees only the subset of headers that Fetch/CORS allows it to read. `Access-Control-Allow-Origin` lets the browser share the **response** with the frontend, yet **does not automatically unlock reading every response header**.

The solution is to declare the needed header names explicitly:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag, Location, X-Request-Id
~~~

Then `response.headers.get("ETag")` can return `"ord_42-v1"` and `get("Location")` returns `/v1/orders/ord_42` when those headers are present. **`Expose-Headers` only makes headers visible; it neither generates missing headers nor grants resource access.**

**Objectives:** distinguish CORS-safelisted response headers from headers requiring exposure, understand preflight/credentials, use `ETag`/`If-Match` and `Location` according to HTTP, configure Spring Boot, and write tests proving JavaScript reads metadata safely.

## 2. Three Independent Layers: HTTP, CORS, and JavaScript

~~~mermaid
sequenceDiagram
    participant JS as Browser JS (app.example.test)
    participant B as Fetch/CORS enforcement
    participant API as REST API (api.example.test)
    JS->>B: fetch JSON POST + Authorization
    B->>API: OPTIONS preflight
    API-->>B: Allow-Origin / Methods / Headers
    B->>API: POST /v1/orders
    API-->>B: 201 + Location + ETag + Expose-Headers
    B-->>JS: Response, only permitted headers readable
    JS->>JS: headers.get("ETag"), headers.get("Location")
~~~

Three independent conditions:

1. **The HTTP server actually emits** `ETag`, `Location`, or `Link` in the endpoint's response.
2. **CORS permits reading the response** via `Access-Control-Allow-Origin` (and `Access-Control-Allow-Credentials` when `credentials: "include"`).
3. **Non-default headers** must be listed in `Access-Control-Expose-Headers` for JavaScript to read them via `Headers.get()`.

If condition 2 fails, `fetch` typically fails at the CORS/network level and JavaScript **never receives a normal `Response` to inspect**. If condition 2 passes yet condition 3 is missing, response/status/body are readable while `headers.get("ETag")` returns `null`.

CORS is enforced **by the browser**. Java `HttpClient`, `curl`, or service-to-service clients can read headers directly without `Expose-Headers`. Conversely, `Access-Control-Expose-Headers` **does not protect an API from `curl`**: every request still needs server-side authentication, authorization, and tenant/owner checks.

### 2.1. Response Headers Exposed by Default

For successful CORS responses, Fetch defines a set of **CORS-safelisted response header names**:

| Readable by Default | Example |
|---|---|
| `Cache-Control` | `private, no-cache` |
| `Content-Language` | `vi` |
| `Content-Length` | `431` (when present on the response) |
| `Content-Type` | `application/json` |
| `Expires` | HTTP-date |
| `Last-Modified` | HTTP-date |
| `Pragma` | `no-cache` |

**Not in the default list:** `ETag`, `Location`, `Link`, `Content-Disposition`, `Retry-After`, `WWW-Authenticate`, `X-Request-Id`, and application quota/`RateLimit` headers. To read them from cross-origin JS, expose their exact names **and ensure the header is actually sent**.

Header names are **case-insensitive**: `headers.get("etag")` and `headers.get("ETag")` are equivalent. A `null` return value can mean the header was never sent, was stripped by a proxy, or was hidden by CORS; do not guess from `null` alone.

### 2.2. Headers That Cannot Be Read Simply by Exposing Them

`Set-Cookie` is a **forbidden response-header name** in Fetch: JavaScript cannot read it from `Response.headers`, even if you write `Access-Control-Expose-Headers: Set-Cookie`. Cookies must be managed via the browser's cookie mechanism with appropriate `HttpOnly`, `Secure`, and `SameSite` flags; never switch to returning raw session tokens in custom response headers just so JavaScript can read them.

Similarly, `Access-Control-Expose-Headers` does not reveal `Location` from an **intermediate redirect** when `fetch` follows redirects automatically, nor does it bypass `opaque`/`opaqueredirect` modes. Those cases have separate Fetch rules (section 8).

## 3. Which Headers Should Be Exposed Under a REST Contract?

| Header | Useful to Browser Clients | Safety Conditions |
|---|---|---|
| `ETag` | Revalidation, optimistic concurrency with `If-Match` | Validator of the representation, not a secret ID |
| `Location` | After `201 Created` for resource URI, or `202` for operation monitor | Server-controlled URI; never copy credentials to another destination |
| `Link` | Cursor pagination, `rel="next"`/`rel="prev"` links | URIs contain no tokens; link relations are documented |
| `Retry-After` | Backoff after `429`/`503` or guided polling | Browser/client applies bounded retries |
| `X-Request-Id` / `Trace-Id` | Error reporting, support correlation | Controlled ID; contains no secrets/PII |
| `Content-Disposition` | Suggested download filename | Sanitize filenames; never trust metadata as a filesystem write path |
| `RateLimit-Limit`, `RateLimit-Remaining` | Display quota per app contract | Expose only the caller's own quota; never treat as authorization |

**Expose the minimum necessary.** Metadata can also be sensitive: remaining call counts, operation identifiers, `Link` cursors, or resource versions can disclose internal models. Do not blindly expose every custom header merely because the server emits it.

### 3.1. Example `201 Created`: `Location` and `ETag`

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42
ETag: "ord_42-v1"
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Location, ETag, X-Request-Id
Content-Type: application/json
Cache-Control: private, no-store

{"id":"ord_42","status":"DRAFT","quantity":2}
~~~

`Location` on `201` **identifies the newly created resource URI**, not a redirect instruction like `302`/`303`. `ETag` can identify the newly created representation version; it is **not** an auth token or a key that bypasses permissions.

### 3.2. Example GET and Conditional Update

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Origin: https://app.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "ord_42-v1"
Content-Type: application/json

{"id":"ord_42","status":"DRAFT","deliveryNote":"Deliver in the evening"}
~~~

The client stores **the full ETag value including quotes**; when updating:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "ord_42-v1"

{"deliveryNote":"Deliver after 19:00"}
~~~

If the current representation has changed, the server returns `412 Precondition Failed` without overwriting; if the endpoint requires a precondition and none was sent, it may return `428 Precondition Required`. `If-Match` uses **strong comparison**: weak ETags (`W/"..."`) are unsuitable for proving matches on conditional writes. Nor do ETags replace write permissions or tenant checks in the service.

### 3.3. `Link`, `Retry-After`, and Pagination

~~~http
HTTP/1.1 200 OK
Link: </v1/orders?limit=20&cursor=next_1>; rel="next"
Access-Control-Expose-Headers: Link, ETag
ETag: "orders-page-1"
Content-Type: application/json

{"items":[{"id":"ord_42"}]}
~~~

`response.headers.get("Link")` returns the raw header string; **it does not parse `rel` or cursors automatically**. The client needs a compliant `Link`-header parser or agreed JSON links. Cursors can carry tenant-scoped state and expirations; never embed tokens/secrets in URIs. When an API returns `429` with `Retry-After: 5`, expose that header if the browser app needs to read it to schedule retries.

## 4. How `Expose-Headers` Differs from `Allow-Headers` and Other CORS Headers

| CORS Header | Direction and Role |
|---|---|
| `Access-Control-Allow-Origin` | **Response:** which frontend origin may read the response |
| `Access-Control-Allow-Credentials` | **Response:** whether the browser may share the response when `credentials: "include"` |
| `Access-Control-Allow-Methods` | **Preflight response:** which methods are allowed in the subsequent cross-origin request |
| `Access-Control-Allow-Headers` | **Preflight response:** which request headers the frontend may send, e.g., `If-Match` |
| `Access-Control-Expose-Headers` | **Actual response:** which response headers JavaScript may read, e.g., `ETag` |
| `Access-Control-Max-Age` | **Preflight response:** how long to cache the preflight result within browser limits |
| `Vary: Origin` | **HTTP caching:** distinguishes responses that vary by request `Origin` |

**These are two opposite directions:** to **send** `If-Match`, list it in `Access-Control-Allow-Headers`; to **read** `ETag`, list it in `Access-Control-Expose-Headers`. Putting `ETag` in `Allow-Headers` does nothing for `response.headers.get("ETag")`.

### 4.1. Preflight and Actual Response Example

For a JSON `POST` with `Authorization` sent by the frontend, the browser typically sends a preflight:

~~~http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

The server can reply:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, HEAD, POST, PATCH, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match, If-None-Match
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

After the preflight succeeds, the browser sends the actual `POST` and receives `201` with:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag, Location, Link, X-Request-Id
~~~

**Exposing headers does not wait for a preflight:** a simple `GET` with no custom headers may skip preflight, yet still needs `Access-Control-Expose-Headers` on its response if the frontend wants to read `ETag`. Always place `Expose-Headers` on the **actual response** rather than expecting it to be declared only in preflight.

When the frontend sends `PATCH` with `If-Match` or `If-None-Match`, those headers are not CORS-safelisted request headers either; the browser will preflight unless a valid preflight cache entry applies. The server must permit both `PATCH` and the request headers per the contract.

### 4.2. The Trap of `Access-Control-Expose-Headers: *`

~~~http
Access-Control-Expose-Headers: *
~~~

Under Fetch rules, `*` acts as a wildcard **only for requests without credentials mode `include`**. With `fetch(..., {credentials:"include"})`, it is interpreted as the **literal header name `*`**, rather than exposing all headers.

Therefore, **prefer an explicit list**:

~~~http
Access-Control-Expose-Headers: ETag, Location, Link, Retry-After, X-Request-Id
~~~

A fixed list makes auditing exposed fields straightforward, aligns with OpenAPI, and prevents breakage if the app switches from Bearer-only to session cookies. Even where valid, the wildcard **never** makes `Set-Cookie` readable from JS.

### 4.3. Cookies/Sessions and `credentials: "include"`

For an app using cookies on cross-origin requests, all of the following are needed together:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: ETag, Location
~~~

Browsers use `fetch(url, {credentials:"include"})` to attach eligible cookies. `Access-Control-Allow-Origin: *` **is invalid with credentials mode `include`**. Cross-site cookies may require `SameSite=None; Secure`, yet browser third-party cookie blocking can still prevent cookies from being sent; `Expose-Headers` does not override those rules.

With sessions/cookies, **CSRF protection** is required on state-changing operations even with CORS configured. CORS **is not authentication, authorization, or complete CSRF protection**. Manually attached Bearer tokens trigger preflights due to `Authorization` and require server-side audience/scope checks; never store tokens exposed to XSS in unsafe storage.

## 5. Java/Spring Boot: Configuring CORS in One Trusted Place

Example in Spring Boot 3.x, Spring MVC/Spring Security 6, Java 17: the API at `https://api.example.test` accepts only Bearer tokens from frontend `https://app.example.test`. Choose explicit origins, API-aligned allowed methods/headers, and expose only needed metadata.

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.test"));
        cors.setAllowedMethods(List.of(
            "GET", "HEAD", "POST", "PATCH", "OPTIONS"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "If-Match",
            "If-None-Match", "Idempotency-Key"));
        cors.setExposedHeaders(List.of(
            "ETag", "Location", "Link", "Retry-After",
            "X-Request-Id", "Content-Disposition"));
        cors.setMaxAge(600L);
        // Bearer-only example; allowCredentials is not enabled.

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/v1/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .csrf(csrf -> csrf.disable())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/v1/**").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

**Warning:** CSRF is disabled here solely because the API is assumed **stateless and Bearer-only via `Authorization`**, without browser cookie/session authentication. If the system accepts cookie auth, keep/configure CSRF and `setAllowCredentials(true)` with explicit allowed origins; never copy this snippet blindly. OAuth2 Resource Server also requires issuer/JWK validation and proper audience checks, not `.authenticated()` alone.

Spring Security uses the CORS configuration to handle preflights **before** authentication in the filter chain. Preflights usually carry no Bearer token; if security returns `401` before CORS, the browser reports a CORS error instead of proceeding to the actual request. Never configure wildcard `allowedOrigins` alongside credentials, never echo arbitrary `Origin` headers as an allowlist, and never let a gateway inject conflicting CORS rules alongside Spring.

With Spring WebFlux, configure CORS via `CorsWebFilter`/`WebFluxConfigurer` or the reactive Spring Security integration; do not use servlet MVC `SecurityFilterChain` in a reactive `SecurityWebFilterChain` app. The HTTP header contract remains the same.

### 5.1. Controllers Emit Business Headers; the CORS Layer Exposes Them

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import java.net.URI;
import org.springframework.http.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

record NewOrder(@NotBlank String productId, @Min(1) int quantity) {}
record OrderView(String id, String status, int quantity, long version) {}

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderService orders;
    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping(consumes = "application/json",
                 produces = "application/json")
    @PreAuthorize("hasAuthority('SCOPE_orders.write')")
    ResponseEntity<OrderView> create(@Valid @RequestBody NewOrder input) {
        OrderView created = orders.createAuthorizedForCaller(input);
        return ResponseEntity.created(
                URI.create("/v1/orders/" + created.id()))
            .eTag(etag(created))
            .cacheControl(CacheControl.noStore())
            .body(created);
    }

    @GetMapping(path = "/{id}", produces = "application/json")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    ResponseEntity<OrderView> get(@PathVariable String id) {
        OrderView found = orders.readAuthorizedForCaller(id);
        return ResponseEntity.ok()
            .eTag(etag(found))
            .cacheControl(CacheControl.noStore())
            .body(found);
    }

    private static String etag(OrderView view) {
        return "\"order-" + view.id() + "-v"
            + view.version() + "\"";
    }
}

interface OrderService {
    OrderView createAuthorizedForCaller(NewOrder request);
    OrderView readAuthorizedForCaller(String id);
}
~~~

The controller sets `Location` and `ETag` for the **authorized resource**. The CORS filter adds `Access-Control-Expose-Headers`; the controller does not need to set it per handler method. `OrderService` is an abstraction that must be implemented with principal/tenant verification, quantity validation, and transactions. `@PreAuthorize` requires method security to be enabled and **does not replace object-level authorization**.

This illustrates exposing headers, not a complete `PATCH` implementation: a dedicated endpoint checking `If-Match` with strong ETags and safe database concurrency is required. ETags must also stay consistent with the actual representation returned by the API; avoid generating ETags that ignore content changes when using them for lost-update prevention.

### 5.2. Do Not Forget Error Responses and Intermediary Infrastructure

If clients need to read `Retry-After` on `429`, `X-Request-Id` on `500`, or `WWW-Authenticate` on `401`, error responses also need valid CORS headers and matching `Expose-Headers`. Check errors emitted by **Spring Security filters, reverse proxies, gateways, and CDNs**: responses bypassing the Spring app may lack CORS headers. Never expose sensitive details in `WWW-Authenticate`/metadata; expose only when genuinely needed.

When dynamically choosing among multiple trusted origins, responses need `Vary: Origin` (and preflights need requested method/headers in `Vary` where caching applies). Ensure a CDN does not cache tenant A's response and serve it to tenant B; `Cache-Control` and permission-aware cache keys matter more than `Vary` alone.

## 6. Frontend `fetch()`: Reading `Location`, `ETag`, and Updating Safely

This example uses a Bearer token obtained from a trusted login flow and kept in application memory. Requests use `credentials:"omit"` so browser cookies are not sent, matching the Bearer-only model in section 5:

~~~javascript
const API = new URL("https://api.example.test");

async function createOrder(token, input) {
  const response = await fetch(new URL("/v1/orders", API), {
    method: "POST",
    mode: "cors",
    credentials: "omit",
    redirect: "error",
    headers: {
      "Authorization": "Bearer " + token,
      "Content-Type": "application/json",
      "Accept": "application/json"
    },
    body: JSON.stringify(input)
  });

  if (response.status !== 201) {
    throw new Error("Create failed: HTTP " + response.status);
  }

  const location = response.headers.get("Location");
  const etag = response.headers.get("ETag");
  if (!location || !etag) {
    throw new Error("API contract: missing/unexposed metadata");
  }

  const resource = new URL(location, response.url);
  if (resource.origin !== API.origin) {
    throw new Error("Unexpected Location origin");
  }
  const order = await response.json();
  return {order, resource, etag};
}

async function changeDeliveryNote(token, resource, etag, note) {
  if (resource.origin !== API.origin) {
    throw new Error("Untrusted resource URL");
  }
  if (etag.startsWith("W/")) {
    throw new Error("Strong ETag required for If-Match");
  }
  const response = await fetch(resource, {
    method: "PATCH",
    mode: "cors",
    credentials: "omit",
    redirect: "error",
    headers: {
      "Authorization": "Bearer " + token,
      "Content-Type": "application/merge-patch+json",
      "If-Match": etag
    },
    body: JSON.stringify({deliveryNote: note})
  });
  if (response.status === 412) {
    throw new Error("Order changed; reload and reconcile");
  }
  if (!response.ok) {
    throw new Error("Update failed: HTTP " + response.status);
  }
  return {
    order: await response.json(),
    etag: response.headers.get("ETag")
  };
}
~~~

**Key points:** ETag values may include quotes; never strip quotes and send malformed `If-Match` values. Clients must handle `412` by reloading and resolving conflicts rather than blindly retrying `PATCH` without the precondition. `redirect:"error"` prevents unexpected redirect following during writes, though it does not replace URL validation when the client uses `Location` to issue subsequent requests.

Here, `Location` is resolved relative to `response.url` rather than concatenated manually. If a real API legitimately returns a URI on another origin (such as an upload session or signed download), enforce a **separate policy**: never blindly forward the API's Bearer token or cookies to another origin.

## 7. Conditional Requests, `304`, and Caching: Understanding ETag Limits

`ETag` is an HTTP validator for a representation. Exposing it enables **two distinct feature families** for frontends:

1. **Conditional reads** with `If-None-Match` on `GET`/`HEAD`, avoiding resending unchanged payloads when caching/revalidation applies.
2. **Conditional writes** with `If-Match` on `PUT`/`PATCH`/`DELETE`, preventing lost updates under concurrent edits.

Example conditional read request:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Origin: https://app.example.test
Authorization: Bearer <access-token>
If-None-Match: "ord_42-v1"
~~~

If unchanged, the server may return:

~~~http
HTTP/1.1 304 Not Modified
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "ord_42-v1"
Cache-Control: private, no-cache
~~~

`304` **carries no representation body**. In some browser caching flows, the browser may revalidate with `304` on the wire yet hand `fetch()` a cached response synthesized as status `200`. Thus do not write client logic expecting to observe `304` directly to verify caching; inspect real wire behavior and cache policies. Furthermore, `Cache-Control: no-store` (as in section 5's security example) disables caching, yet `ETag` can still support **optimistic concurrency**.

If the frontend explicitly sends `If-None-Match`/`If-Match`, those request headers must be allowed through CORS preflight. Exposing `ETag` does not automatically authorize sending precondition headers. Both `GET` and `PATCH` must still enforce object-level authorization; a validator is not an authorization capability.

### 7.1. ETags for Personal Data

Avoid embedding `userId`, email, or tokens inside an `ETag`. When representations differ by permissions, never reuse an `ETag` out of scope; shared caches need proper cache keys and `Cache-Control`. `Vary: Origin` only states that CORS responses vary by origin; it **does not** isolate data between two users sharing the same frontend origin.

### 7.2. `HEAD` Is Useful for Metadata

`HEAD /v1/orders/ord_42` can return `ETag`, `Last-Modified`, and relevant headers without a body. Cross-origin, `ETag` still needs exposure. Servers should avoid generating huge `GET` bodies merely for the frontend to inspect one header when a `HEAD` or metadata endpoint suffices.

## 8. Redirect `Location` Is Not `201` `Location`

This is a common client design mistake:

| Outcome | Browser Behavior |
|---|---|
| `201 Created` + `Location` | Resource-creation response; JS reads `Location` **if exposed** |
| `202 Accepted` + `Location` | Can point to an operation-monitor URI; client polls per contract |
| `302 Found` / `303 See Other` / `307` / `308` | **Redirect**; Fetch decides whether to follow per `redirect` mode |
| `fetch(..., {redirect:"follow"})` | Usually receives the **final response**; does not expose intermediate hop `Location`s |
| `fetch(..., {redirect:"manual"})` cross-origin | Can yield `opaqueredirect`: status `0`, unreadable headers |

`Access-Control-Expose-Headers: Location` **does not unlock `Location` from an intermediate redirect** when the browser followed it or produced an `opaqueredirect` filtered response. Never use `redirect:"manual"` as a trick to bypass CORS policies.

If the backend wants the frontend to receive a resource URI, return **`201`/`202` with `Location` on the readable final response**, or a body containing a documented link. For redirects to CDNs/signed URLs, apply separate origin and credential policies; never forward API Bearer tokens automatically to new URIs. Never trust a `Location` URI blindly if a gateway or server could be misconfigured.

## 9. Security and Operations: Exposing Metadata Does Not Open Access

- **Origin allowlist, no blind reflection:** accept only permitted frontends; with credentials mode `include`, use an exact origin and `Access-Control-Allow-Credentials: true`. Never use `*` carelessly to "fix CORS."
- **Server-side authorization:** `GET`/`POST`/`PATCH` must verify principal, scopes, tenant, and object ownership; CORS only governs browser response reading. Prevent BOLA/IDOR even when metadata appears in headers.
- **Protect responses/headers:** never place refresh tokens, passwords, private keys, or long-lived signed URLs in `Location`/`Link`/custom headers. Headers also surface in logs, proxies, and traces.
- **Caching:** private responses should carry appropriate `Cache-Control: private`/`no-store`; proxies/CDNs must avoid cross-tenant cache mixing. Use `Vary: Origin` when CORS responses vary by `Origin`.
- **Preflight is not login:** `OPTIONS` normally carries no Bearer token. Process CORS before auth while allowing only contract methods/headers; actual requests remain authenticated.
- **Errors and rate limits:** on `401`/`403`/`429`/`503`, prevent gateways or exception handlers from dropping CORS headers and turning errors into opaque "CORS errors"; expose `Retry-After`/`X-Request-Id` when safe and useful.
- **Cookies and CSRF:** `Access-Control-Expose-Headers` never unlocks `Set-Cookie`; cross-site session cookies may be blocked by browser policies, and cookie-authenticated mutations still need CSRF protection.
- **Timing metadata:** reading detailed cross-origin Resource Timing involves `Timing-Allow-Origin`, which `Expose-Headers` alone does **not** solve.

Aim for **just enough metadata for the business flow**. Never expose "all headers" or disable CORS when a frontend encounters `null`; fix the right layer and verify in a real browser.

## 10. OpenAPI 3.1: Documenting Headers Clients Depend On

OpenAPI documents response headers under `responses.*.headers`; `Access-Control-Expose-Headers` is a **runtime cross-origin setting** and is not automatically enabled merely by declaring a schema. Example:

~~~yaml
openapi: 3.1.0
info: {title: Orders API, version: 1.0.0}
paths:
  /v1/orders:
    post:
      summary: Create order
      security: [{bearerAuth: []}]
      requestBody:
        required: true
        content:
          application/json:
            schema: {$ref: '#/components/schemas/NewOrder'}
      responses:
        '201':
          description: Created successfully
          headers:
            Location:
              required: true
              schema: {type: string, format: uri-reference}
            ETag:
              description: Strong entity tag of the new representation
              schema: {type: string}
            X-Request-Id:
              schema: {type: string}
        '400': {description: Invalid body}
        '401': {description: Unauthenticated}
        '403': {description: Forbidden}
  /v1/orders/{id}:
    get:
      security: [{bearerAuth: []}]
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string}
      responses:
        '200':
          description: Order
          headers:
            ETag:
              schema: {type: string}
        '304': {description: Unchanged for If-None-Match}
        '404': {description: Not found or not disclosed}
    patch:
      summary: Update order when If-Match is valid
      security: [{bearerAuth: []}]
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string}
        - in: header
          name: If-Match
          required: true
          schema: {type: string}
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema: {type: object}
      responses:
        '200':
          description: Updated successfully
          headers:
            ETag:
              schema: {type: string}
        '412': {description: ETag no longer matches}
        '428': {description: Missing precondition}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
  schemas:
    NewOrder:
      type: object
      required: [productId, quantity]
      properties:
        productId: {type: string}
        quantity: {type: integer, minimum: 1}
~~~

**Keep three places synchronized:** the Spring controller emits `Location`/`ETag`; Spring CORS config exposes them; OpenAPI documents which responses clients can expect them on. If the API emits `Link`/`Retry-After`, declare them on the corresponding responses. Documentation should note supported frontend origins and credential/preflight rules, without treating OpenAPI as a CORS enforcement engine.

## 11. Testing: Server Emission Alone Is Not Enough; Browsers Must Read It

Test at **two layers**:

- **Spring `MockMvc`/integration tests:** verify CORS configuration accepts the right `Origin` and preflight, and that actual responses include `ETag`/`Location` and `Access-Control-Expose-Headers`.
- **Browser E2E:** open a frontend on a different origin, call real `fetch()`, and assert `headers.get(...)`. Pure HTTP tests do not fully simulate browser **filtered response headers**.

### 11.1. Example MockMvc Checks for Preflight and Actual Responses

~~~java
// Inside @SpringBootTest + @AutoConfigureMockMvc;
// static imports from MockMvcRequestBuilders.*, MockMvcResultMatchers.*,
// SecurityMockMvcRequestPostProcessors.jwt, and org.hamcrest.Matchers.containsString.
// Fixture OrderService returns order ord_42 with version 1.

mockMvc.perform(options("/v1/orders")
        .header("Origin", "https://app.example.test")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers",
            "authorization,content-type"))
    .andExpect(status().is2xxSuccessful())
    .andExpect(header().string(
        "Access-Control-Allow-Origin", "https://app.example.test"))
    .andExpect(header().string(
        "Access-Control-Allow-Headers",
        containsString("authorization")));

mockMvc.perform(get("/v1/orders/ord_42")
        .header("Origin", "https://app.example.test")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk())
    .andExpect(header().exists("ETag"))
    .andExpect(header().string(
        "Access-Control-Expose-Headers", containsString("ETag")))
    .andExpect(header().string(
        "Access-Control-Allow-Origin", "https://app.example.test"));
~~~

When testing `POST` `201`, assert `Location`, `ETag`, and that the expose list contains both names. When testing `PATCH` with `If-Match`, assert preflight permits `PATCH` and `If-Match`. If a test slice omits the real `SecurityFilterChain`/CORS source, tests can pass or fail misleadingly relative to production; maintain at least one test with real configuration.

Test **disallowed origins**: send `Origin: https://untrusted.example` and verify no `Access-Control-Allow-Origin` is returned for it; preflight HTTP status depends on runtime and should not be treated as `403` authentication. Test missing/under-scoped Bearer tokens to confirm browsers receive error responses with valid CORS headers without leaking private data.

### 11.2. Verifying Real Header Readability in the Browser

Example check running inside a test page at `https://app.example.test` (test token, no real credentials):

~~~javascript
const r = await fetch("https://api.example.test/v1/orders/ord_42", {
  mode: "cors",
  credentials: "omit",
  headers: {
    "Authorization": "Bearer " + testAccessToken,
    "Accept": "application/json"
  }
});

console.assert(r.type === "cors");
console.assert(r.status === 200);
console.assert(r.headers.get("Content-Type") !== null);
console.assert(r.headers.get("ETag") !== null);
console.assert(r.headers.get("Set-Cookie") === null);
~~~

Run the same test after **removing `ETag` from `Expose-Headers`** (on a mock server response) while still sending the real `ETag`: JS must see `null` for `ETag` even though DevTools Network shows the header present. When removing `Access-Control-Allow-Origin` or using a disallowed origin, `fetch` can **reject** rather than handing JS a `status=403` response. That is a crucial difference between browser testing and inspecting raw HTTP.

### 11.3. Minimum Test Matrix

| Scenario | What to Verify |
|---|---|
| `201` with `Location`/`ETag` properly exposed | Browser reads both |
| `200 GET` with `ETag` omitted from expose | JS gets `null` for `ETag` |
| `200` needing only `Content-Type` | JS reads it without exposing |
| `OPTIONS` with `Authorization`/`Content-Type` | Proper `Allow-Origin`/`Methods`/`Headers` |
| `PATCH` sending `If-Match` | Preflight permits header, `412` when stale |
| Origin outside allowlist | CORS blocks frontend from reading response |
| `credentials:"include"` and `Expose-Headers: *` | Wildcard is not treated as exposing every header |
| `Set-Cookie` present in raw response | `headers.get("Set-Cookie")` remains `null` |
| `429 Retry-After` or `500 X-Request-Id` | Header exposed when response and contract require it |
| `302`/`303` auto-follow | Do not assume intermediate hop `Location` is readable |
| `redirect:"manual"` cross-origin | Cannot bypass `opaqueredirect` |
| Proxy/CDN modifying `Origin`/cache | Metadata or payloads not mixed across callers |

Run critical tests in a **real browser** across at least two distinct origins using Playwright or an equivalent E2E framework. Never use `mode:"no-cors"` to "fix" errors: Fetch yields an **opaque response**, generally blocking status/header/body access needed by APIs.

## 12. Common Troubleshooting

| Symptom | Check in Order |
|---|---|
| Network panel shows `ETag`, JS gets `null` | Does the response have `Access-Control-Expose-Headers: ETag`? Did CORS actually succeed? |
| `fetch()` rejects due to CORS | Is `Origin` allowed? Was there an `OPTIONS` preflight? Are `Authorization`/`If-Match` in `Allow-Headers`? |
| `401` on preflight | Does the CORS filter run before authentication? Preflights normally carry no token |
| `Allow-Headers: ETag` set, yet JS still cannot read it | Confusing **request** headers with **response** headers; needs `Expose-Headers` |
| `Expose-Headers: *` still unreadable | `credentials:"include"` makes `*` a literal name; list explicit header names |
| `POST` `201` reads body, `Location` missing | Did controller/gateway send `Location`? If so, expose it; distinguish from redirects |
| Got `response.type="opaqueredirect"` | Cannot read redirect `Location` via expose; use appropriate protocol/redirect mode |
| `ETag` from cache unexpected | Check `no-store`/`no-cache`, revalidation, and per-user representation differences |
| Error responses report only "CORS error" | Do proxy/Security/exception paths emit CORS headers like success responses? |
| Java `HttpClient` reads `ETag`, browser does not | Browser Fetch/CORS filtering difference, not a missing server header |

When debugging, compare **request `Origin`**, raw response headers, preflight (if any), final response after redirects, and JS `Response.headers`. Never fix hastily with `Access-Control-Allow-Origin: *` or by disabling security.

## 13. Hands-On Exercise: Order Management and Pagination from Frontend

**Context:** frontend `https://portal.example.test` uses a Bearer token to call `https://orders.example.test`. The API has `POST /v1/orders` returning `201` + `Location`/`ETag`, `GET /v1/orders/{id}` returning `200` + `ETag`, `PATCH` using `If-Match`, `GET /v1/orders` returning `Link` for pagination, and `429` with `Retry-After`. The frontend sees these headers in DevTools, yet `headers.get(...)` returns `null`.

**Tasks:**

1. Write a `201` HTTP response with `Access-Control-Allow-Origin` and `Access-Control-Expose-Headers` sufficient to read `Location`/`ETag`, preserving REST-compliant `Content-Type` and `Location`.
2. Write `OPTIONS` preflights for JSON `POST` with `Authorization` and `PATCH` with `If-Match`; explain why `If-Match` belongs in `Allow-Headers` while `ETag` belongs in `Expose-Headers`.
3. Configure Spring MVC `CorsConfigurationSource` solely for `https://portal.example.test`, permitting exact methods/headers and exposing `ETag, Location, Link, Retry-After`.
4. Write `fetch()` to create an order, resolve relative `Location`, store the quoted `ETag`, and `PATCH` with `If-Match`. Handle `412` by reloading data—**without** dropping the precondition.
5. Add paginated `GET` using `Link`; if `Link` contains private cursors, emit them only for authorized callers.
6. Design a browser test verifying headers are readable when exposed, hidden when unexposed, and that `Set-Cookie` is never readable.
7. Extend for session-cookie authentication: describe `credentials:"include"`, `Allow-Credentials`, exact origin, CSRF, and the limit on `Expose-Headers: *`.
8. Write tests for proxy-originated `429`/`500` responses so the frontend still receives needed metadata without leaking sensitive contents.

**Self-check hints:** never use wildcards to bypass permission checks; do not confuse `201` `Location` with `302` redirects; never treat `ETag` as a token; do not test only raw HTTP while ignoring browser-filtered headers.

## 14. Summary

- `Access-Control-Expose-Headers` **lets cross-origin JavaScript read additional response headers** beyond the CORS-safelisted defaults; it neither generates `ETag`/`Location` nor permits sending request headers.
- `Access-Control-Allow-Headers` governs `Authorization`, `If-Match`, and request headers during preflight; `Access-Control-Allow-Origin` and credential policies decide whether the browser lets JS read the response.
- `ETag` supports conditional `GET`/`If-Match`; `Location` on `201`/`202` points to a resource/operation URI, **not an automatic redirect**.
- Use an **origin allowlist** and explicit exposed header names; `*` does not act as a wildcard with `credentials:"include"`, and `Set-Cookie` is always hidden from `Response.headers` by Fetch.
- Align **Spring controllers, CORS/security config, OpenAPI, `MockMvc`, and browser E2E tests**; protect tenants, caches, signed URLs, and error metadata across every layer.

A REST API that serves frontends well needs more than a valid JSON body: it must publish **HTTP metadata in the right place, with proper permissions, readable under Fetch/CORS rules**, and then prove that behavior in a real browser.
