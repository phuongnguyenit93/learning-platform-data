# Access-Control-Allow-Origin, Methods, and Headers in REST APIs

An SPA running at `https://app.example.com` calls a REST API at `https://api.example.com` using `fetch()`. Even when both systems belong to the same organization, they have **different origins**, so the browser applies **Cross-Origin Resource Sharing (CORS)** to decide whether JavaScript may read the API's response. The server expresses its CORS policy through response headers, of which the three core headers are `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`.

Within the `INTEGRATION_API_REST` module, this lesson connects HTTP/URI contracts, status codes, testing, and security to how browsers consume Java/Spring APIs. Running example: `orders-api` receives requests from a web app, verifies a Bearer access token, and processes orders. Whether the browser permits reading the response is a **separate decision** from validating JWTs, scopes, and per-order ownership.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Determine whether two URLs share the same origin from **scheme, hostname, and port**, and distinguish an origin from a site.
2. Explain the three response headers ACAO, ACAM, and ACAH, and where they apply across preflight and actual responses.
3. Read an `OPTIONS` preflight containing `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
4. Configure Spring Boot/Spring Security so CORS and JWT run in the right order, while managing credentials, caching, and `Vary`.
5. Test using `curl`, `MockMvc`, and real browsers, and diagnose issues caused by Security, gateways, or CDNs.

## 2. Origin, Same-Origin Policy, and CORS

A URL's origin is the tuple **scheme + hostname + port**. Default ports are `443` for HTTPS and `80` for HTTP. Path, query, and fragment do not create a new origin.

| Current Page | Target URL | Same Origin? | Why |
|---|---|---|---|
| `https://app.example.com` | `https://app.example.com/v1/orders` | Yes | Scheme, host, and port match |
| `https://app.example.com` | `https://api.example.com/v1/orders` | No | Different host |
| `https://app.example.com` | `http://app.example.com/v1/orders` | No | Different scheme; may also be blocked as mixed content |
| `https://app.example.com` | `https://app.example.com:8443/v1/orders` | No | Different port |
| `https://app.example.com/a` | `https://app.example.com/b?x=1` | Yes | Path/query do not determine origin |

**Same-site does not mean same-origin.** `https://app.example.com` and `https://api.example.com` are typically same-site yet cross-origin. `SameSite` cookies and the same-origin policy use distinct criteria.

The same-origin policy restricts JavaScript in one origin from reading resources in another origin. CORS is a server-driven mechanism to **share responses with browsers** from selected origins. When a browser performs a cross-origin `fetch()`, it sends `Origin` under Fetch/CORS rules and checks the response headers. If the server does not allow it, JavaScript cannot read the response, even if the backend received the request and returned `200 OK`.

`curl`, Postman, and Java `HttpClient` **are not subject to browser CORS enforcement**. They can send any `Origin` header they choose. Thus CORS does not prove the caller is the "official" frontend and cannot replace JWT signature validation, scopes, tenant authorization, or CSRF protections.

```mermaid
sequenceDiagram
    autonumber
    participant W as Page app.example.com
    participant B as Browser CORS
    participant A as orders-api
    W->>B: fetch(https://api.example.com/v1/orders)
    B->>A: GET /v1/orders + Origin
    A-->>B: HTTP 200 + CORS headers
    alt Origin allowed
        B-->>W: JavaScript can read response
    else Origin not allowed
        B-->>W: CORS error, response hidden
    end
```

## 3. Meaning of the Three Core Headers

| Response Header | Role | When Used |
|---|---|---|
| `Access-Control-Allow-Origin` (ACAO) | Specifies the origin permitted to read the CORS response | Valid preflight and actual responses to be shared |
| `Access-Control-Allow-Methods` (ACAM) | Indicates HTTP methods the browser is allowed to use after preflight | Preflight response |
| `Access-Control-Allow-Headers` (ACAH) | Indicates non-safelisted **request headers** the browser may send | Preflight response |

### 3.1. Access-Control-Allow-Origin

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin

{"items":[{"id":"ord_42","status":"CONFIRMED"}]}
```

The response lets JavaScript from `https://app.example.com` read the payload, while a page at `https://other.example` cannot read it simply by calling that URL. When the server chooses ACAO based on a request's `Origin` from an allowlist, `Vary: Origin` helps intermediate caches distinguish response variants. If the response already has another `Vary` header, **merge** `Origin` rather than overwriting existing values.

Values to understand:

- `Access-Control-Allow-Origin: https://app.example.com`: permits **one exact origin**, including scheme and non-default port.
- `Access-Control-Allow-Origin: *`: shares the response with any origin when **not using credentials mode `include`**. Best suited for genuinely public resources.
- `Access-Control-Allow-Origin: null`: matches `Origin: null`, which can come from sandboxed documents or opaque origins; should not be granted for sensitive data.
- `Access-Control-Allow-Origin: https://a.example, https://b.example`: **invalid**; CORS does not allow a comma-separated list of origins. The server must check an allowlist and return **one matching origin**.

`Origin` is untrusted input: never echo back arbitrary values alongside credentials. For rejected origins, the server can omit ACAO or return an error response per policy; never accidentally "reflect" an unknown origin.

### 3.2. Access-Control-Allow-Methods

```http
Access-Control-Allow-Methods: GET, POST, PATCH, DELETE
```

This header answers whether the **actual method** in `Access-Control-Request-Method` is permitted by CORS. A preflight uses HTTP `OPTIONS` but may be asking about a `POST`/`PATCH`; hence there is no need to add `OPTIONS` to ACAM solely to approve `POST`. Limit methods to what each endpoint group actually needs.

Do not confuse ACAM with:

- `Allow` in a `405 Method Not Allowed` response: describes HTTP methods the resource supports.
- `hasAuthority("SCOPE_orders:write")`: Spring Security checking whether the caller has business permission.
- Service checks like "only the order owner may edit this order": object-level authorization.

CORS allowing `POST` only allows the browser to send `POST`; the backend can still return `401`, `403`, or validation errors as usual.

### 3.3. Access-Control-Allow-Headers

```http
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match, Idempotency-Key
```

This header permits the **request headers** the browser asked about in `Access-Control-Request-Headers`:

- `Authorization`: JavaScript requests setting a Bearer token usually trigger preflight.
- `Content-Type: application/json`: JSON is not a safelisted MIME type; JSON `POST`s generally preflight even though `POST` itself can be safelisted.
- `If-Match`: conditional updates using `ETag`, commonly paired with `PATCH`.
- `Idempotency-Key`: application header used to recognize resource-creation retries, when the server implements idempotency.

HTTP header names match case-insensitively: a request asking for `authorization,content-type` can be approved with `Authorization, Content-Type`. Browser-managed headers such as `Origin`, `Cookie`, and `Host` are not freely set by JavaScript; do not add them to ACAH as a way to "grant permissions."

**ACAH does not control which response headers JavaScript may read.** When the frontend needs to read `Location`, `ETag`, or custom headers from the response, use `Access-Control-Expose-Headers`. That is a separate header.

## 4. Preflight OPTIONS and the Actual Request

### 4.1. Browser Sends the Preflight

For `POST /v1/orders` with a Bearer JWT and JSON, the browser typically sends:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type,idempotency-key
```

Meaning:

| Request Header | Content |
|---|---|
| `Origin` | Origin of the page making the request |
| `Access-Control-Request-Method` | Method that will be used for the **actual request**: `POST` |
| `Access-Control-Request-Headers` | List of request headers needing approval |

This is only a policy check. The preflight **creates no order and mutates no data**. Typically it carries no user bearer token or cookies; if middleware requires a JWT on every `OPTIONS` before CORS processing, the browser is blocked before it can send the actual request.

### 4.2. Server Approves the Preflight

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match, Idempotency-Key
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

The browser checks origin, method, and each header before sending the actual request. Some frameworks return `200 OK` for a valid preflight instead of `204 No Content`; either can be valid. `Access-Control-Max-Age` (in seconds) instructs the browser to cache preflight approval, though each browser may impose its own cap/caching behavior.

**Preflight cache differs from HTTP response cache**: `Access-Control-Max-Age` does not replace `Cache-Control`, `ETag`, or CDN cache keys. If an intermediate cache stores preflight responses that depend on origin, method, and requested headers, `Vary` must capture all of those dimensions and edge configuration must be consistent.

### 4.3. Actual Request and Actual Response

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Authorization: Bearer eyJ...
Content-Type: application/json
Idempotency-Key: 9060a0ef-...

{"items":[{"sku":"sku_42","quantity":1}]}
```

After the backend verifies the JWT, scopes, input, and business logic, it responds:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Expose-Headers: Location, ETag
Vary: Origin

{"id":"ord_42","status":"PENDING"}
```

**ACAO must still be present on the actual response** for the browser to share its contents with the frontend. `Access-Control-Allow-Methods`/`Access-Control-Allow-Headers` are preflight requirements; adding them only to the `POST` response while forgetting `OPTIONS` will not satisfy preflight checks. If the frontend needs to read `Location`, it must be exposed because `Location` is not a CORS-safelisted response header.

```mermaid
sequenceDiagram
    autonumber
    participant F as Frontend SPA
    participant B as Browser
    participant A as orders-api
    F->>B: fetch JSON POST + Authorization
    B->>A: OPTIONS + Origin + requested method/headers
    A-->>B: 204 + ACAO/ACAM/ACAH/Max-Age
    B->>A: POST /v1/orders + Bearer JWT
    A->>A: Verify JWT, check permissions and data
    A-->>B: 201 + ACAO + Location
    B-->>F: JS reads JSON and Location
```

### 4.4. Non-Preflighted Requests

A `GET` or a `POST` using only safelisted methods, content types, and headers can be sent **directly** by the browser. The browser still checks ACAO on the actual response before letting JavaScript read the body. Because a non-preflighted request can still produce side effects, **CORS is not an anti-CSRF mechanism**.

Not every cross-origin request triggers `OPTIONS`; never force the frontend to "manually send a preflight" or assume missing `OPTIONS` means CORS is disabled.

## 5. Credentials, Wildcards, and Cookies

With JavaScript attaching a Bearer token explicitly:

```js
const response = await fetch("https://api.example.com/v1/orders", {
  method: "GET",
  headers: { "Authorization": "Bearer " + accessToken }
});
```

`Authorization` is not a safelisted request header and thus usually triggers a preflight; it must be approved via ACAH. **`Access-Control-Allow-Credentials: true` is not a "enable JWT" switch**. That header governs sharing responses when requests use Fetch `credentials: "include"` (e.g., sending browser cookies cross-origin).

With cookies/sessions:

```js
const response = await fetch("https://api.example.com/v1/orders", {
  credentials: "include"
});
```

The API needs a specific origin and the credentials header if the browser is to share the response:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

`Access-Control-Allow-Origin: *` cannot be used for requests with credentials mode `include`. Do not "fix" errors by reflecting **every origin** with `Access-Control-Allow-Credentials: true`, as untrusted sites could then read cookie-authenticated data.

If the app uses cookies, you must address **CSRF**, `SameSite`, `Secure`, `HttpOnly`, cookie scoping, and user authorization. Browser third-party cookie policies can block cookies from being sent even when CORS permits them. For credentialed CORS, wildcards in ACAM/ACAH do not act as general wildcards; in particular, `Authorization` must be listed explicitly in ACAH. Prefer explicit method and request-header allowlists.

## 6. CORS, Authentication, and Authorization Are Independent

| Layer | Question | Example |
|---|---|---|
| CORS | Which origin's JavaScript may the browser allow to read the response? | `ACAO: https://app.example.com` |
| Authentication | Which token/session is valid, and what is the identity? | Verify JWT signature, `iss`, `aud`, `exp` |
| Authorization | What is this identity allowed to do with a **specific resource**? | `orders:read` and the order's owner/tenant |

A backend HTTP client can call the API regardless of CORS; a browser on a non-CORS origin can still send certain simple requests, even though it cannot read responses. Never grant permissions by comparing `Origin`: it is not trustworthy proof of identity. On `GET /v1/orders/{id}`, a valid JWT with `orders:read` is still **insufficient** if the order belongs to another tenant (BOLA/IDOR).

### Why Does the Browser Sometimes Report CORS When the API Actually Returned 401?

- **Preflight `OPTIONS` hit `401`/`403`** because it went through an authentication filter before CORS: the browser never sends the actual request.
- **Actual request returned `401`/`403`**, but the error response lacked ACAO for the valid origin: the frontend sees only a `TypeError`/CORS error instead of reading the status and problem JSON.
- **Actual request returned `401`/`403` with valid ACAO**: the frontend sees the real status and can trigger re-authentication or report insufficient permissions.
- **Actual request created a resource, yet the response was blocked by CORS**: the server may have persisted data while the client sees a network-like error. For resource creation, use `Idempotency-Key` and controlled retry logic.

Browser refusal to share a response often does not mean the API refused to execute the request; inspect both the Network tab and server logs to be sure.

## 7. Java/Spring Security: Integrating CORS with Bearer JWT

Example in Spring Boot 3 / Spring Security 6 where the API permits exactly two organizational origins. `orders-api` accepts access tokens via `Authorization`; the frontend uses no cross-origin cookies. The CORS policy allows `GET`/`POST`/`PATCH` and the request headers defined in the order contract.

### 7.1. Centralized CORS Configuration

```java
package com.example.orders.security;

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
public class ApiSecurityConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
                "https://app.example.com",
                "https://admin.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PATCH"));
        cors.setAllowedHeaders(List.of(
                "Authorization", "Content-Type", "If-Match",
                "Idempotency-Key", "X-Request-Id"));
        cors.setExposedHeaders(List.of(
                "Location", "ETag", "X-Request-Id"));
        cors.setAllowCredentials(false); // no cross-origin cookies used
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/v1/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/v1/orders")
                    .hasAuthority("SCOPE_orders:write")
                .requestMatchers(HttpMethod.PATCH, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

Why this configuration makes sense:

1. The `CorsConfigurationSource` bean defines origins/methods/headers. Calling `http.cors(...)` integrates CORS into Spring Security so **preflights are handled before authentication**, preventing tokenless `OPTIONS` requests from being rejected by the JWT filter.
2. `setAllowedOrigins` matches the **full origin** including scheme/host/port. Multiple entries in the list do **not** appear together in ACAO; Spring selects the one matching the request.
3. `setAllowedMethods` and `setAllowedHeaders` govern preflight. The `hasAuthority(...)` rules enforce business authorization once the actual request carries a valid JWT. The service layer must still check each order's owner/tenant.
4. `setExposedHeaders` lets JavaScript read `ETag` and `Location` on actual responses; it does **not** permit sending those headers in requests.
5. `setAllowCredentials(false)` suits manually attached bearer tokens without `credentials: "include"`. If switching to cookies/sessions, evaluate `true` together with exact origins, cookie attributes, CSRF, and session security before changing it.
6. `registerCorsConfiguration("/v1/**", ...)` configures only `/v1/` APIs. Other endpoints, multiple filter chains, or gateways must be checked separately.

The example also requires declaring a trusted JWT issuer:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.com/realms/shop
```

In production, verify issuer/JWK, signature, expiration, and the audience intended for `orders-api`; configuring `issuer-uri` is a starting point and may require a dedicated **audience validator** depending on configuration/version. CORS does not perform these checks on its own.

In cookie-based apps, never casually call `csrf.disable()` to work around CORS errors; cookies can be attached by browsers in certain contexts even when cross-origin JavaScript cannot read the response. A CSRF token or session-appropriate CSRF protection is a separate layer.

### 7.2. Avoiding Overlapping CORS Configurations

Spring allows CORS via `CorsConfigurationSource`, `WebMvcConfigurer#addCorsMappings`, or `@CrossOrigin`. When a `SecurityFilterChain` is present, combining multiple sources follows framework-version rules; having each controller define its own policy makes control difficult. Prefer a centrally managed policy or clearly partitioned API policies, and verify that the **final response after gateway/CDN** contains only valid ACAO values.

Do not add a blanket "permit all `OPTIONS` across the entire API" rule just to mask a broken CORS configuration. Instead, handle **CORS preflights in the right order**. Still, ingress/WAF/proxies must route `OPTIONS` requests to the proper CORS handler or handle CORS consistently at the edge. A gateway returning an early `401` on `OPTIONS` will break the frontend even when Spring's internal configuration is correct.

## 8. JavaScript Fetch, HTTP Statuses, and Response Headers

Example order creation from the frontend:

```js
async function createOrder(accessToken, items) {
  const response = await fetch("https://api.example.com/v1/orders", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + accessToken,
      "Content-Type": "application/json",
      "Idempotency-Key": crypto.randomUUID()
    },
    body: JSON.stringify({ items })
  });

  if (response.status === 401) {
    throw new Error("Token expired or invalid");
  }
  if (response.status === 403) {
    throw new Error("Permission denied");
  }
  if (!response.ok) {
    throw new Error("Order API returned " + response.status);
  }

  const location = response.headers.get("Location");
  const data = await response.json();
  return { data, location };
}
```

`Idempotency-Key` in this example prevents duplicate order creation only if the server actually **stores and enforces** the key per user/tenant, request fingerprint, and time window. For preflight to succeed, it must be included in ACAH as in section 7's Spring configuration. If the frontend adds a new custom header without updating the policy, the browser can block at `OPTIONS` even though the controller still works from Postman.

Example updating a resource with `ETag`:

```http
PATCH /v1/orders/ord_42 HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Authorization: Bearer eyJ...
Content-Type: application/json
If-Match: "order-v7"

{"deliveryNote":"Call on arrival"}
```

`PATCH` is not a safelisted method, and `If-Match`/`Authorization` are request headers needing approval. After preflight, the server still checks permissions and the `If-Match` precondition, potentially returning `412 Precondition Failed` if the version changed. If a `412` response for a valid origin lacks ACAO, the frontend cannot accurately surface the conflict error.

**Do not log sensitive information into logs/browser console when handling CORS errors.** Access tokens must still be protected against XSS and client-side storage pitfalls; valid CORS does not stop malicious scripts running inside an allowlisted origin.

## 9. CORS with HTTP Caches, Gateways, and CDNs

A response that is valid at the backend can become broken at the edge:

- The backend selects ACAO from `Origin`, yet a CDN caches by URL without `Vary: Origin`, serving client A's header to client B.
- A gateway **also** appends ACAO onto a response that already has one from Spring, producing duplicate ACAO headers or a comma-separated list; browsers may reject it.
- Spring is configured properly, yet a proxy blocks `OPTIONS` with `401`/`403` or strips `Access-Control-Request-Headers`.
- `401`/`403`/`500` responses emitted by another layer lack ACAO for an allowed origin, leaving the frontend with only a "CORS error."
- Browser preflight caches remain valid right after an administrator updates the origin list; policy changes may not immediately take effect for browsers holding cached entries.

Whenever ACAO reflects an allowlisted origin, the response needs `Vary: Origin`. If preflight decisions vary by method or requested headers, appropriate `Vary` headers include `Access-Control-Request-Method` and `Access-Control-Request-Headers`. Ensure you do not overwrite `Vary` values set earlier by content negotiation or other layers.

| Cache | Stored Data | Control Mechanism |
|---|---|---|
| Browser preflight cache | CORS approval result for origin/method/headers | `Access-Control-Max-Age`, subject to browser caps |
| HTTP browser/proxy/CDN cache | HTTP resource responses by cache key | `Cache-Control`, `Vary`, `ETag` |
| Token/session | Authentication state per security lifecycle | JWT `exp`, issuer/session policies |

`Access-Control-Max-Age` does not replace `Cache-Control`; nor does a valid ACAO permit publicly caching order data or personal information. Evaluate `Cache-Control: private`/`no-store`, authorization, response variance, and CDN policies separately.

In REST APIs using pagination/`ETag`, test `200`, `201`, `204`, `304`, `400`, `401`, `403`, `404`, `409`, `412`, `422`, `429`, and `500` as applicable to the endpoint; error paths and conditional responses often traverse different filters/proxies. Shareable responses must preserve accurate CORS headers for allowed origins.

## 10. Practical Testing

### 10.1. Testing an Allowed Preflight with curl

```bash
curl -i -X OPTIONS 'https://api.example.com/v1/orders' \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type,idempotency-key'
```

Expected: HTTP `2xx` (typically `200` or `204`); ACAO equals `https://app.example.com`; ACAM includes `POST`; ACAH includes `Authorization`, `Content-Type`, and `Idempotency-Key`; appropriate `Vary`. The `OPTIONS` request **requires no access token**.

### 10.2. Testing Unknown Origins and Unknown Headers

```bash
curl -i -X OPTIONS 'https://api.example.com/v1/orders' \
  -H 'Origin: https://untrusted.example' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'

curl -i -X OPTIONS 'https://api.example.com/v1/orders' \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: x-unsafe-header'
```

Expected: no CORS decision permitting the unknown origin or non-allowlisted header. The server may return `403` or omit ACAO/ACAH depending on the framework; **the browser must refuse to send the actual request after a failed preflight**.

### 10.3. Actual Responses and HTTP Errors

```bash
curl -i 'https://api.example.com/v1/orders/ord_42' \
  -H 'Origin: https://app.example.com' \
  -H 'Authorization: Bearer <valid-access-token>'
```

Check ACAO on the response, and also test with an expired or under-scoped access token to observe `401`/`403`. Using `curl` only inspects headers: `curl` **does not enforce CORS**, so HTTP `200` does not prove a browser will allow reading it.

### 10.4. CORS/HTTP/JWT Test Matrix

| Scenario | Setup | Expected |
|---|---|---|
| `GET` from allowed origin | `Origin: https://app.example.com` | Actual response has ACAO; browser reads JSON |
| JSON `POST` + Bearer | `authorization`, `content-type` in preflight | `OPTIONS` approved; `POST` proceeds and token is checked |
| Origin outside allowlist | `Origin: https://untrusted.example` | Do not reflect ACAO for unknown origin |
| Unapproved method | Preflight `DELETE` when policy allows only `GET`/`POST`/`PATCH` | Browser does not send `DELETE` |
| Unapproved header | `x-unsafe-header` in requested headers | Not accepted by ACAH |
| Cookie/session | `credentials: "include"` | Shared only with exact ACAO + `ACAC: true` and valid cookie policy |
| Wildcard + credentials | ACAO `*` with credentialed request | Browser refuses to share |
| Invalid/insufficient-scope token | Actual request with valid origin | Backend returns `401`/`403`; frontend reads status if ACAO is valid |
| `ETag` and `Location` | Actual response includes `ETag`/`Location` | JS reads them if exposed properly |
| Gateway returns `401` on `OPTIONS` | Preflight hits auth before CORS | Reveals filter/gateway ordering bug |
| CDN serves another origin's ACAO | Cache ignores `Vary` | Test catches wrong ACAO or sensitive response leak |
| Duplicate ACAO headers | Proxy and backend both emit ACAO | Browser may reject; consolidate into one policy |

### 10.5. Spring MockMvc and Real Browsers

An integration test with the Spring context/`MockMvc` catches filter-ordering mistakes:

```java
// Illustrated with @SpringBootTest + @AutoConfigureMockMvc;
// static imports from MockMvcRequestBuilders and MockMvcResultMatchers.
mockMvc.perform(options("/v1/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers",
                "authorization,content-type,idempotency-key"))
    .andExpect(status().isOk())
    .andExpect(header().string(
            "Access-Control-Allow-Origin", "https://app.example.com"));

mockMvc.perform(options("/v1/orders")
        .header("Origin", "https://untrusted.example")
        .header("Access-Control-Request-Method", "POST"))
    .andExpect(header().doesNotExist("Access-Control-Allow-Origin"));
```

If the application specifies `204` instead of `200` for successful preflights, adjust the assertion to match the contract; the crucial outcomes are that origins/methods/headers and actual requests are handled independently. `MockMvc` does not fully simulate a browser's CORS engine. Use Playwright or a test page running on **two distinct origins**, inspect preflights and `fetch()` failures in DevTools, and test credentials mode `include` if the real system uses cookies.

Tests must also pass through a production-like gateway/CDN: testing only the Spring app directly misses duplicate ACAO headers injected by proxies or broken caching.

## 11. Diagnosing CORS Errors

| Symptom | Common Cause | First Checks |
|---|---|---|
| `OPTIONS` returns `401`/`403` | Security/gateway requires token on preflight | Check CORS ordering before JWT auth, ingress/WAF |
| "No Access-Control-Allow-Origin header" | Preflight or actual response lacks ACAO | Check allowlist, error responses, and proxy |
| "Request header field ... is not allowed" | ACAH missing a new request header | Compare `Access-Control-Request-Headers` with allowlist |
| "Method ... is not allowed" | ACAM missing method | Compare `Access-Control-Request-Method` with policy |
| Credentials + wildcard rejected | Using ACAO `*` with `credentials: include` | Exact origin and proper ACAC if cookies are truly used |
| Two ACAO headers or comma-separated values | Multiple layers emitting ACAO | Inspect raw headers across app/proxy/CDN |
| `GET` works, JSON `POST` fails | `GET` may skip preflight; `POST` requires it | Check `OPTIONS`/`Content-Type`/`Authorization` |
| `OPTIONS` passes, `POST` `403` | Backend denies resource/CSRF | Check JWT scopes, tenant, CSRF; preserve ACAO on errors |
| `curl` OK, browser fails | `curl` does not enforce CORS | Reproduce in browser/Playwright |
| Fails only through CDN | `Vary`, cache key, gateway policy | Compare direct vs. edge responses |

Diagnostic order: identify the frontend's actual origin, method, headers, and credentials mode; check whether `OPTIONS` appears; inspect response headers on `OPTIONS` and the actual request; separate JWT/authorization errors from browser read-blocking; then trace policies across Spring → gateway → CDN. Never rush to "fix" issues with wildcard origins or by disabling JWT checks.

## 12. Hands-On Exercises

### Exercise 1 — Write a Preflight for PATCH

The page `https://shop.example.com` wants to send `PATCH /v1/orders/42` with `Authorization`, `Content-Type: application/json`, and `If-Match`. Write a preflight response permitting that exact origin, `GET`/`PATCH` methods, and those three headers; use `Access-Control-Max-Age: 300` and an appropriate `Vary`. Explain why, even after a successful preflight, the backend can still return `403` or `412`.

*Verification hint:* exact origin in ACAO, `PATCH` in ACAM, all three request headers in ACAH. `403` is due to permissions; `412` is due to `ETag`/`If-Match`. Actual error responses still need ACAO for valid origins.

### Exercise 2 — Spot Unsafe Configuration

A cookie-based account API returns:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: *
Access-Control-Allow-Headers: *
```

Analyze at least four flaws, propose a tighter policy for one official frontend, and explain the missing CSRF/cookie requirements.

*Verification hint:* wildcard ACAO cannot be used with credentials `include`; wildcard methods/headers in a credentialed context are not explicit allowlists; origin must be checked accurately; CORS does not replace CSRF; check `SameSite`/`Secure`/`HttpOnly` and caller permissions.

### Exercise 3 — Add Idempotency-Key in a Spring App

The frontend adds `Idempotency-Key` to `POST /v1/orders`. Update `CorsConfigurationSource`, verify the `OPTIONS` response with `MockMvc`, and write a test with an unknown origin. Then implement per-tenant/key idempotency handling in the service; test a browser retry of order creation when the response is lost.

*Acceptance criteria:* `OPTIONS` permits the right methods/headers, unknown origins receive no ACAO, creation never runs during `OPTIONS`, and retries with the same key do not create two orders once the server records the result.

### Exercise 4 — Gateway/CDN Breaking CORS Configuration

The backend returns ACAO from an exact allowlist and `Vary: Origin`. A gateway adds `Access-Control-Allow-Origin: *` to all responses, and the CDN caches `GET /v1/profile` by URL without considering the user. Identify browser errors likely to appear, personal-data caching risks, and a remediation plan.

*Verification hint:* a response must not have duplicate or conflicting ACAO values; designate a single owner for CORS and proper cache keys/`Cache-Control` for authenticated data; test both allowed and unknown origins as well as error statuses.

### Exercise 5 — Distinguish CORS from Authorization

A browser from an allowed origin sends `GET /v1/orders/99` with a valid JWT carrying `orders:read`, yet the order belongs to a different tenant. Design the HTTP response, CORS headers, and tests confirming the order is not leaked. Explain why allowing ACAO does not grant access to the order.

*Acceptance criteria:* check owner/tenant in the service and return `403` or `404` per resource-existence policy; keep ACAO for valid origins so the frontend can read the error code; server-to-server clients cannot bypass authorization even without CORS.

## 13. Production Checklist and References

| Area | Verification Question |
|---|---|
| Origin | Does the allowlist include full scheme + host + port, without blindly reflecting `Origin`/`null`? |
| Preflight | Is `OPTIONS` handled before authentication, with zero side effects? |
| Methods/Headers | Do ACAM/ACAH allow only the HTTP methods and request headers actually needed? |
| Actual | Is ACAO present on shareable success and error responses? Are `Location`/`ETag` exposed if JS must read them? |
| Credentials | Are cookies truly needed? If so, are exact origin + ACAC and CSRF/cookie policies correct? |
| Cache | Are `Vary` and CDN keys accurate? Is personal data excluded from public caching? |
| Security | Are JWT signature/issuer/audience/exp, scopes, and per-order permissions still enforced independently? |
| Testing | Are there tests for `OPTIONS`/actual, unknown origins, disallowed methods/headers, HTTP errors, real browsers, and gateway/CDN? |

Standard references worth reading:

- **Fetch Standard (WHATWG)** — CORS and CORS-preflight algorithms, credentials, wildcards, and caching.
- **MDN Web Docs — Cross-Origin Resource Sharing (CORS)** — HTTP examples and common browser errors.
- **Spring Security Reference — CORS** — integrating CORS handling before the Security filter chain.
- **Spring Framework Reference — CORS** — `CorsConfiguration`, MVC CORS mappings, `@CrossOrigin`.
- **RFC 9110 — HTTP Semantics** and **RFC 9111 — HTTP Caching** — methods, statuses, caching, `Vary`.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage** — Bearer tokens in HTTP; **RFC 9457 — Problem Details for HTTP APIs** — structured error responses.

Key takeaway: **ACAO determines which origin's browser may read the response; ACAM and ACAH determine which methods and headers the browser may send after preflight**. Configuring these three headers properly alongside credentials, `Vary`, and Spring Security filter ordering enables frontends to call REST APIs reliably, while authentication and per-resource authorization always remain the backend's responsibility.
