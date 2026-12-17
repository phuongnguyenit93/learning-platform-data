# Distinguishing Browser CORS from Server-Side Java HTTP Calls

## 1. Context and Learning Objectives

This lesson belongs to the **Contracts and Data** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on building reliable HTTP clients for service integrations: choosing URIs, methods, headers, and bodies; handling responses; authentication; timeouts, retries, and connection pooling; observability; and testing abnormal network conditions.

A very common scenario:

- A React frontend runs at `https://app.example.com`.
- A Partner API runs at `https://api.partner.example`.
- A Java backend Order Service runs on a server and uses Spring `RestClient` or `WebClient` to call that exact API.
- In the browser, `fetch` fails with *blocked by CORS policy*; yet the Java backend, `curl`, and Postman succeed with HTTP 200.

There is **no contradiction** here. CORS (*Cross-Origin Resource Sharing*) is a mechanism **enforced by browsers** to decide whether a script from one origin may read a response from another origin. CORS is not a firewall inside TCP, TLS, or HTTP servers designed to "block the whole Internet from calling an API", and server-side Java HTTP clients have no browser *same-origin policy*.

After this lesson, you will be able to:

1. Distinguish origin, same-origin, same-site, and cross-origin requests.
2. Read and explain CORS headers and `OPTIONS` preflight exchanges.
3. Explain why browser `fetch` is blocked while Java `HttpClient`, `RestClient`, and `WebClient` succeed.
4. Design proper CORS configurations for Spring MVC, Spring Security, and Spring WebFlux.
5. Combine CORS with credentials, cookies, OAuth Bearer tokens, and CSRF without conflating security mechanisms.
6. Distinguish HTTP 401/403/404/500 errors, timeouts/DNS/TLS failures, and browser-reported CORS errors.
7. Choose an appropriate frontend → BFF/backend → Partner API architecture without turning proxies into security bypasses.
8. Test using real browsers, `curl`, MockMvc/WebTestClient, and integration servers to prove exact origin/method/header scopes.

**Scope:** Modern browsers following the Fetch/CORS model, Java 17+, Spring Framework 6.x, and Spring Boot 3.x. Spring code details must align with your project's pinned dependencies; CORS behavior is also shaped by gateways/CDNs/reverse proxies and browser cookie policies. Examples use illustrative domains rather than real systems.

## 2. What Is an Origin?

An **origin** is fundamentally defined by the tuple:

```text
(scheme, hostname, effective port)
```

For example, if the current page is `https://app.example.com:443`:

| Target URL called | Same-origin? | Reason |
|---|---|---|
| `https://app.example.com/api/orders` | Yes | Same scheme, host, effective port |
| `https://app.example.com:443/api/orders` | Yes | Port 443 is default for HTTPS |
| `https://app.example.com:8443/api/orders` | No | Different port |
| `http://app.example.com/api/orders` | No | Different scheme (and default port) |
| `https://api.example.com/orders` | No | Different hostname |
| `https://partner.example.org/orders` | No | Different hostname/domain |
| `https://app.example.com/other/path` | Yes | Different path does not create a new origin |

CORS does not check only top-level domains. `app.example.com` and `api.example.com` are **two different origins** even though they may share a registrable site. That is why cookie `SameSite` rules and CORS policies are not identical.

### 2.1. The same-origin policy is a browser boundary

A script running on `https://app.example.com` is not allowed by default to read arbitrary data from `https://api.partner.example` via `fetch`. If allowed freely, a malicious site could read contents from other websites where the user is logged in.

CORS allows **a resource server to explicitly tell the browser** which script origins may share its responses. The browser checks this policy and decides whether to let JavaScript read the response.

**Not every cross-origin request is blocked from being sent.** Many cross-origin requests—such as link navigations, form submissions, and certain resource loads—have long been permitted by browsers under different rules. CORS primarily governs **cross-origin response access via Fetch/CORS-governed APIs**; preflight can also check before dispatching certain requests.

### 2.2. The `Origin` header is not credentials

A browser CORS request typically includes:

```http
Origin: https://app.example.com
```

This header identifies the script/request origin according to the browser. It **does not prove the user is logged in**, does not validate access tokens, and does not authorize reading tenant data.

Java, `curl`, or custom clients can set any `Origin` header. Servers must never treat `Origin: https://trusted.example` as authentication. CORS is only a browser-side control; resource servers must still verify Authorization/cookies, scopes, permissions, and tenants.

### 2.3. Browser console and Network tab show two different things

A browser console may report "blocked by CORS policy" even though the server already received and processed the request. Reason: **JavaScript was blocked from reading the response**, not necessarily that the request was never sent.

By contrast, a rejected preflight can stop the browser from sending the **actual request** afterward. When debugging, inspect whether the browser sent `OPTIONS`, the actual `POST`/`GET`, or both—rather than reading only the console error line.

## 3. Non-Preflighted CORS Flow: Request Sent, Response Blocked

Suppose `https://app.example.com` runs:

```javascript
const response = await fetch("https://api.partner.example/public/status");
const data = await response.json();
console.log(data);
```

When a request qualifies as a *CORS-safelisted request*, the browser usually **skips preflight**; it sends the actual request with `Origin` and then checks the response.

```mermaid
sequenceDiagram
    participant JS as Script at app.example.com
    participant B as Browser CORS enforcement
    participant API as api.partner.example
    JS->>B: fetch GET /public/status
    B->>API: GET /public/status + Origin
    API-->>B: 200 OK, JSON body
    alt Response has ACAO allowing app.example.com
        B-->>JS: Response readable
    else Response lacks or mismatches ACAO
        B-->>JS: CORS failure (body unreadable)
    end
```

Permitted response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin

{"status":"UP"}
```

Disallowed response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"UP"}
```

In the second case, the server still returned HTTP 200 over the network, yet JavaScript `fetch` rejects with a Fetch/CORS network error (such as `TypeError: Failed to fetch`), blocking code from accessing the JSON body.

**Never infer "the API returned 200 so the browser must be able to read it".** HTTP success and CORS approval are two independent conditions.

### 3.1. "Simple request" is a misleading nickname

The informal term *simple request* corresponds to requests avoiding preflight because their method, headers, and content type satisfy safelist conditions. Common examples:

- Methods `GET`, `HEAD`, or `POST`.
- No custom non-safelisted request headers.
- For `POST`, a safelisted `Content-Type` such as `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain` (subject to additional rules).
- Safelisted header values must also meet Fetch constraints.

**A JSON POST with `Content-Type: application/json` usually triggers a preflight.** Sending `Authorization` (Bearer token) or custom `X-Tenant-ID` headers also triggers preflight.

Skipping preflight **does not imply automatic permission to read the response**. The browser still verifies `Access-Control-Allow-Origin` on the actual response.

## 4. `OPTIONS` Preflight: The Browser Asks Before Sending the Actual Request

An SPA wants to execute:

```javascript
const response = await fetch("https://api.partner.example/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer example-access-token",
    "X-Request-Id": "req-123"
  },
  body: JSON.stringify({sku: "ABC", quantity: 1})
});
```

`POST` alone is not the trigger, yet `application/json`, `Authorization`, and `X-Request-Id` trigger preflight. The browser sends an `OPTIONS` request first, declaring the intended method and header names:

```http
OPTIONS /orders HTTP/1.1
Host: api.partner.example
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type,x-request-id
```

The server may reply:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-Id
Access-Control-Max-Age: 600
Vary: Origin
Vary: Access-Control-Request-Method
Vary: Access-Control-Request-Headers
```

Once the browser confirms the preflight response satisfies the request, it sends the actual POST. If preflight is rejected or lacks required headers, the actual POST **is not sent**.

```mermaid
sequenceDiagram
    participant JS as JavaScript
    participant B as Browser
    participant API as Partner API
    JS->>B: fetch POST JSON + Authorization
    B->>API: OPTIONS + Origin + Access-Control-Request-*
    alt Preflight valid
        API-->>B: 204 + ACAO + ACAM + ACAH
        B->>API: POST + Authorization + JSON body
        API-->>B: HTTP response + CORS headers
        B-->>JS: Allows reading response if actual response is valid
    else Preflight invalid
        API-->>B: 401/403/404 or missing CORS headers
        B-->>JS: CORS failure; actual POST not sent
    end
```

### 4.1. Preflight is not a business request

`OPTIONS` asks the browser for CORS permission; it carries no JSON body from the actual POST and is not an order-creation request. During standard preflight, browsers **do not attach cookies or authorization credentials** like the actual request, so an authentication filter demanding a Bearer token on `OPTIONS` rejects with 401 before CORS policy is even evaluated.

The right setup places CORS handling **ahead of security rules demanding authenticated identity for the actual request**. Allow only unauthenticated CORS preflight—not the actual POST—to pass authentication checks. The actual endpoint must still verify tokens, scopes, and tenant access.

### 4.2. Preflight caching is not data caching

`Access-Control-Max-Age` lets browsers cache **preflight check results** within user-agent caps. It is not a TTL for JSON responses or access tokens, does not guarantee browsers cache for the exact declared seconds, and user agents enforce their own caps and cache-key dimensions (origin, target, method, headers).

Requests may still trigger preflights despite `Max-Age` due to browser cache misses, credential modes, new request headers, distinct URLs, network partitioning, browser policies, or expiration. Optimizing preflights comes after correctness and security are established.

### 4.3. Error responses still need CORS headers

If preflight succeeds and the actual POST is rejected for an expired token (401) or missing permission (403), the browser **still needs CORS headers on that actual response** for JavaScript to read the error status and body:

```http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/problem+json

{"type":"about:blank","title":"Unauthorized","status":401}
```

If a gateway or security filter attaches CORS headers only to 2xx responses, the frontend sees a CORS failure instead of the real 401. When debugging, trace error paths across load balancers, reverse proxies, security filters, controller advice, and CDNs.

## 5. Key CORS Headers

| Header | Appears in | Role |
|---|---|---|
| `Origin` | Browser request | Origin where the request originated |
| `Access-Control-Request-Method` | Preflight request | Intended actual HTTP method |
| `Access-Control-Request-Headers` | Preflight request | Intended non-safelisted request header names |
| `Access-Control-Allow-Origin` | Preflight and actual response | Origin permitted by server for scripts to read responses |
| `Access-Control-Allow-Methods` | Preflight response | Methods permitted in CORS preflight |
| `Access-Control-Allow-Headers` | Preflight response | Request header names permitted |
| `Access-Control-Allow-Credentials` | Response during credentialed CORS | Indicates browser may expose response when credentials mode requires it and other conditions hold |
| `Access-Control-Expose-Headers` | Actual response | Additional response headers JS is allowed to read |
| `Access-Control-Max-Age` | Preflight response | Caches preflight permission within browser limits |
| `Vary: Origin` | Responses via caches/proxies | Prevents serving cached CORS variants to the wrong origin |

### 5.1. Wildcard vs. explicit `Allow-Origin`

```http
Access-Control-Allow-Origin: *
```

Suitable for **public resources not using credentials** that permit broad cross-origin access.

```http
Access-Control-Allow-Origin: https://app.example.com
```

Specifies an explicit accepted origin. With credentials (cookies or Fetch credential modes), browsers reject `Access-Control-Allow-Origin: *` for exposing responses. For credentialed CORS, the server must return an explicitly allowlisted origin alongside `Access-Control-Allow-Credentials: true` as appropriate.

**Never generate `Access-Control-Allow-Origin` by echoing an arbitrary `Origin` unvalidated.** "Reflecting every origin" alongside credentials allows arbitrary websites to read user session data when cookies attach and browser policies permit.

### 5.2. `Allow-Headers` and `Expose-Headers` point in opposite directions

`Access-Control-Allow-Headers` specifies which **request headers** the browser may send in the actual cross-origin request after preflight.

`Access-Control-Expose-Headers` specifies which **response headers** JS may read beyond the default CORS-safelisted response headers.

Suppose the backend returns:

```http
HTTP/1.1 201 Created
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Expose-Headers: Location, X-Request-Id
Location: /orders/ord-123
X-Request-Id: req-123
```

Frontend can read:

```javascript
const response = await fetch(url, options);
const location = response.headers.get("Location");
const requestId = response.headers.get("X-Request-Id");
```

Without `Expose-Headers`, the browser may still expose the body and status while hiding non-safelisted headers from JS. `Expose-Headers` **does not** substitute for `Allow-Headers`.

### 5.3. CORS headers differ from general security headers

CORS does not replace:

- `Authorization` or cookie session authentication.
- `Content-Security-Policy`, `X-Content-Type-Options`, and other security headers.
- `Cross-Origin-Resource-Policy`, `Cross-Origin-Embedder-Policy`, or isolation headers with distinct semantics.
- CSRF protections on cookie-authenticated requests.
- Tenant authorization, quotas, rate limits, and SSRF defenses.

Keep each control distinct in API design; never lump non-equivalent mechanisms together under "cross-origin security".

## 6. Credentials, Cookies, `Authorization`, and CSRF

### 6.1. How does Fetch `credentials` mode affect things?

By default, `fetch` uses `credentials: "same-origin"`; browsers generally do not send cross-origin cookies on a cross-origin `fetch` unless the right credential mode is selected.

When an API uses cookie sessions and the frontend needs cross-origin cookies:

```javascript
const response = await fetch(
  "https://api.example.com/account/profile",
  {
    method: "GET",
    credentials: "include"
  }
);
```

To expose the response to JS, the CORS response must meet credentialed requirements, typically including:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

**Cookies remain governed by their own cookie rules.** `credentials:"include"` does not force browsers to send every cookie: `Domain`, `Path`, `Secure`, `SameSite`, partitioned/third-party cookie restrictions, tracking prevention, and user settings can block them. A same-site cross-origin request and a cross-site request behave differently under cookie policies even though both require CORS.

### 6.2. Bearer tokens do not turn CORS into OAuth

When the frontend explicitly attaches:

```http
Authorization: Bearer <access-token>
```

`Authorization` is not a CORS-safelisted request header, so the browser preflights and `Access-Control-Allow-Headers` must allow `Authorization`.

However:

- CORS does not verify tokens.
- CORS does not guarantee the access token carries the right issuer, audience, or scope.
- The server must still return 401/403 per token/permission policies.
- Never place confidential OAuth client secrets or refresh tokens in the frontend simply to avoid building a backend.
- Storing/accessing tokens inside browser scripts carries its own XSS/storage threat model that CORS alone cannot fix.

### 6.3. CORS is not CSRF protection

**CSRF** occurs when a browser attaches ambient credentials like session cookies to a request triggered by an untrusted origin, and the server accepts the mutation because credentials came along automatically.

A cross-origin request not requiring preflight may **already execute and cause side effects** even if the response omits `Access-Control-Allow-Origin`, because CORS blocks only reading the response. Therefore:

- CORS does not replace CSRF tokens, Origin/Referer checks, or `SameSite` controls per application architecture.
- Set `SameSite`, `Secure`, and `HttpOnly` properly on cookies while still evaluating CSRF across your architecture.
- For session-cookie POST/PUT/PATCH/DELETE endpoints, keep Spring Security CSRF policy active; never disable CSRF just because CORS is configured.
- With Bearer tokens explicitly attached by JavaScript without ambient browser credentials, the CSRF risk model differs from cookie sessions; still guard against XSS, token leakage, and authorization flaws.

### 6.4. `Access-Control-Allow-Origin: null` is risky when misunderstood

Contexts like sandboxed documents or `file:` URLs serialize their origin as `null`. Broadly allowing `Origin: null` lets untrusted contexts read data. Never treat the string `null` as a harmless origin.

## 7. Server-Side Java Is Not Blocked by Browser CORS

Now look at the same API `https://api.partner.example/orders`.

```mermaid
flowchart TD
    B[Browser at app.example.com] -->|cross-origin fetch| F[Browser Fetch / CORS policy]
    F -->|Preflight or actual HTTP| API[Partner API]
    API -->|ACAO / ACAC / headers| F
    F -->|Allow or block script reading response| B

    J[Java Order Service] -->|RestClient / WebClient / HttpClient| API
    API -->|HTTP response| J
```

For server-side Java:

1. Java builds the request with target URL, method, headers, and credentials.
2. The HTTP client sends the request over DNS/TCP/TLS (and connection pool/proxy if configured).
3. The server returns status, headers, body, or a transport error.
4. Java handles status, body, timeouts, errors, and retries per application code.

**No browser same-origin policy automatically stops Java from reading an HTTP response merely because the host differs from the frontend's origin.** Java HTTP clients do not auto-send CORS `OPTIONS` preflights before GET/POST and do not require `Access-Control-Allow-Origin` to read response bodies.

This is the **central distinction** of this lesson.

### 7.1. Same request in browser vs. Java

Browser:

```javascript
const response = await fetch(
  "https://api.partner.example/orders/ord-42",
  {
    headers: {
      Authorization: "Bearer example-access-token"
    }
  }
);
const order = await response.json();
```

This request triggers preflight due to `Authorization` and fails in the browser if Partner API does not allow `https://app.example.com`.

Java `RestClient`:

```java
import org.springframework.web.client.RestClient;

RestClient partnerClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

OrderDto order = partnerClient.get()
        .uri("/orders/{id}", "ord-42")
        .headers(headers -> headers.setBearerAuth(
                tokenProvider.tokenFor("partner-orders-api")))
        .retrieve()
        .body(OrderDto.class);
```

Here `OrderDto` and `tokenProvider` are application abstractions. Java performs no CORS checks; if the API returns 401/403 or malformed JSON, Spring handles it via HTTP/error policies. Configure TLS trust, timeouts, connection pooling, token audience/scope, and log redaction before production.

### 7.2. JDK `HttpClient` behaves identically

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient httpClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
                "https://api.partner.example/orders/ord-42"))
        .timeout(Duration.ofSeconds(8))
        .header("Authorization",
                "Bearer " + tokenProvider.tokenFor("partner-orders-api"))
        .GET()
        .build();

HttpResponse<String> response = httpClient.send(
        request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new IllegalStateException(
            "Partner HTTP status: " + response.statusCode());
}
```

No `Origin` header is required and no `OPTIONS` request runs automatically. Even if you manually add an `Origin` header in Java, it is just an HTTP header; Java **does not become a browser and does not enforce CORS**.

### 7.3. `WebClient`, Feign, Apache HttpClient, and OkHttp are not browsers either

Server-side Spring `WebClient`, Spring Cloud OpenFeign, Apache HttpClient, and OkHttp are HTTP clients. They vary in streaming, pooling, proxy, TLS, redirect, and error-handling details, yet **none follow browser cross-origin response-reading restrictions by default**.

An API can emit `Access-Control-Allow-Origin` for browsers while Java ignores it. Conversely, an API with zero CORS headers remains a completely valid server-to-server target as long as Java requests are properly authenticated and authorized.

### 7.4. `curl`/Postman success does not prove CORS works

`curl` and Postman can send an `Origin` header and print response headers, yet **do not block reading the body under browser CORS rules**.

Use `curl` to **inspect which headers the server returns**, never as the final test confirming browsers allow scripts to read responses. Only real browsers enforce Fetch/CORS rules, credential modes, and cookie policies.

## 8. Architecture: Frontend → Backend → Partner API

When a Partner API does not support CORS for the frontend or requires backend-only credentials, a common architecture is **Backend for Frontend (BFF)**:

```mermaid
sequenceDiagram
    participant UI as Browser / UI
    participant BFF as Java BFF at app.example.com
    participant P as Partner API
    UI->>BFF: GET /api/orders/42 (same origin)
    BFF->>BFF: Authenticate user + tenant + policy
    BFF->>P: GET /orders/42 + service/authorized token
    P-->>BFF: 200 JSON
    BFF->>BFF: Validate schema, filter fields, audit
    BFF-->>UI: 200 JSON per frontend contract
```

The frontend calls the **same-origin** route `https://app.example.com/api/orders/42` when the BFF is reverse-proxied under the same origin; then the browser needs no cross-origin CORS for that frontend → BFF hop. The BFF calls Partner API via a Java HTTP client and **faces no browser CORS restrictions**.

However, the BFF must:

- Authenticate and authorize user, tenant, and action—never blindly forward requests.
- Keep client secrets and service tokens on the backend with the right audience and scope.
- Allowlist target hosts strictly; never turn the BFF into an open proxy/SSRF vector.
- Never forward all browser cookies, `Authorization`, or `Origin` to partners unless contracted.
- Enforce response size caps, timeouts, retries, error mapping, and PII controls.
- Never treat Partner API 200 as sufficient: validate JSON contracts and business state.
- Maintain CSRF protection when browsers authenticate to the BFF via cookie sessions.
- Apply rate limits, quotas, and request tracing to prevent backend proxy abuse.

**A BFF is never allowed to "skip security".** It moves cross-origin responsibility from the browser to a controllable same-origin interface; the backend remains responsible for protecting credentials, access, and data.

### 8.1. What if the SPA and API are managed by the same team?

If the SPA sits at `https://app.example.com` and the API at `https://api.example.com`, you can configure controlled CORS on the API. You are **not forced** to introduce a BFF solely to solve CORS.

Choose the architecture based on:

- Authentication model: cookie sessions, user-delegated tokens, or confidential service credentials.
- Need to hide client secrets and normalize partner contracts.
- CSRF/XSS threat models.
- Latency, caching, observability, rate limiting, and governance.
- Control over the target API's CORS configuration.
- Operational complexity of running a BFF.

If the target API is owned by a third party that does not allow your browser origin, **you cannot fix CORS in frontend JavaScript**. Either ask the partner to allowlist your origin or build a properly authorized and protected backend integration.


## 9. Configuring CORS with Spring MVC and Spring Security

A REST API serving a browser frontend typically returns CORS headers based on an **origin allowlist**, path, method, and request header set. Configuration can live in Spring MVC, Spring Security, or an API gateway—establish clearly **which single layer owns the policy** so two layers do not emit conflicting headers.

### 9.1. Servlet API example with Bearer JWT and explicit frontend origins

Illustrative configuration for a stateless API accepting only Bearer JWTs and not using browser session cookies for authentication:

```java
package com.example.integration.cors;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration(proxyBeanMethods = false)
public class ApiCorsSecurityConfig {

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        cors.setAllowedOrigins(List.of(
                "https://app.example.com",
                "https://admin.example.com"
        ));
        cors.setAllowedMethods(List.of(
                "GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"
        ));
        cors.setAllowedHeaders(List.of(
                "Authorization", "Content-Type", "X-Request-Id"
        ));
        cors.setExposedHeaders(List.of(
                "Location", "X-Request-Id"
        ));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        return http
                .cors(Customizer.withDefaults())
                // ONLY reasonable when the API is completely stateless,
                // authenticates via Bearer header, and never relies on cookies.
                .csrf(AbstractHttpConfigurer::disable)
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET,
                                "/api/public/**").permitAll()
                        .requestMatchers("/api/**").authenticated()
                        .anyRequest().permitAll())
                .oauth2ResourceServer(resource -> resource
                        .jwt(Customizer.withDefaults()))
                .build();
    }
}
```

**Essential prerequisites to understand this example:**

- `https://app.example.com` and `https://admin.example.com` are origins **trusted to read responses under browser policy**—not a replacement for authentication.
- Spring Security's `cors` integration handles preflight early in the filter chain instead of requiring a Bearer token on ordinary `OPTIONS` requests.
- CSRF is disabled above **solely because the API relies exclusively on client-attached Bearer tokens**, not cookies or browser-ambient credentials. If the API uses session cookies, keep/configure CSRF protection; never copy `csrf(disable)` blindly into cookie-based applications.
- A JWT resource server still needs issuer/JWK/audience validation and policy checks; this is not a complete OAuth setup.
- Allowed methods should match real requirements; never enable `DELETE` or `PATCH` merely on speculation.
- Enable `setAllowCredentials(true)` only when credentialed cross-origin requests are required, not unconditionally for every API. If endpoints are public and credential-free, consider omitting it.
- Service tokens used by the backend to call Partner APIs are not browser secrets.
- `/api/**` scopes the policy; if errors occur on other routes or gateway routes, inspect whichever layer actually serves the error.

### 9.2. Why not simply `permitAll` on `OPTIONS`?

A common quick hack:

```java
// Permitting OPTIONS alone does not emit CORS headers.
requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()
```

This can stop an auth filter from returning 401 on preflight, yet **does not emit** `Access-Control-Allow-Origin`, `Allow-Methods`, or `Allow-Headers`. Preflight still fails if CORS policy is missing or misconfigured. Conversely, broadly permitting `OPTIONS` everywhere can bypass rules on unrelated routes.

Use a properly ordered CORS processor/filter. Valid preflights are answered ahead of actual-request authentication; an invalid preflight never grants access to the actual endpoint.

### 9.3. Controller-level vs. centralized CORS configuration

For small controllers, Spring MVC supports `@CrossOrigin`:

```java
@RestController
@RequestMapping("/api/catalog")
@CrossOrigin(origins = "https://app.example.com")
public class CatalogController {

    @GetMapping("/{id}")
    public CatalogItem get(@PathVariable String id) {
        return catalogService.getById(id);
    }
}
```

Here `CatalogItem` and `catalogService` are application abstractions. `@CrossOrigin` fits a narrow route, whereas centralized configuration is much easier to audit across multiple services, clients, tenants, and security filters.

**Never mix multiple origin configs** across controllers, MVC global config, Security, and gateways without understanding how they combine. One route can end up emitting duplicate headers or mismatched policies between preflight and actual responses. With Spring Security, ensure the security chain uses the intended CORS configuration.

### 9.4. Never pair wildcard origins with credentials

This configuration is unsafe/invalid:

```java
// DO NOT do this for credentialed CORS.
cors.setAllowedOrigins(List.of("*"));
cors.setAllowCredentials(true);
```

Spring rejects combining wildcard `allowedOrigins = "*"` with `allowCredentials = true` because browsers forbid exposing credentialed responses with `Access-Control-Allow-Origin: *`.

When pattern matching multiple origins is required, Spring provides `allowedOriginPatterns` for certain cases; yet **broad patterns do not make origins trustworthy**. For instance, `https://*.example.com` can match user- or partner-controlled subdomains. Use patterns only when subdomain lists and ownership are tightly governed and exfiltration/CSRF risks are analyzed.

### 9.5. CORS does not govern tenant authorization

A single origin can serve multiple users and tenants. Allowing `https://app.example.com` to read responses does not mean Alice may view Tenant B's data. The application must still verify:

- Valid token/session.
- Proper audience, scope, and role.
- User membership in the requested tenant.
- Resource ownership by that tenant.
- No cross-user/tenant leakage from caches or token stores.
- Error bodies never accidentally leak another tenant's PII.

CORS is a **browser delivery policy**, not a domain authorization policy.

## 10. Configuring CORS in Spring WebFlux

WebFlux uses a reactive server stack; never drop Servlet `SecurityFilterChain` beans into a reactive app. Reactive Spring Security uses `SecurityWebFilterChain` and `ServerHttpSecurity`.

Reactive JWT API example with CORS integrated into Spring Security:

```java
package com.example.integration.cors;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration(proxyBeanMethods = false)
public class ReactiveApiCorsConfig {

    @Bean
    CorsConfigurationSource corsSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of(
                "GET", "POST", "OPTIONS"));
        config.setAllowedHeaders(List.of(
                "Authorization", "Content-Type", "X-Request-Id"));
        config.setExposedHeaders(List.of("X-Request-Id"));
        config.setAllowCredentials(true);
        config.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }

    @Bean
    SecurityWebFilterChain apiSecurity(
            ServerHttpSecurity http,
            CorsConfigurationSource corsSource) {

        return http
                .cors(cors -> cors.configurationSource(corsSource))
                // Again, valid ONLY for fully stateless Bearer APIs.
                .csrf(ServerHttpSecurity.CsrfSpec::disable)
                .authorizeExchange(auth -> auth
                        .pathMatchers("/api/**").authenticated()
                        .anyExchange().permitAll())
                .oauth2ResourceServer(resource -> resource
                        .jwt(Customizer.withDefaults()))
                .build();
    }
}
```

Key WebFlux notes:

- Import `CorsConfigurationSource` and `UrlBasedCorsConfigurationSource` from `org.springframework.web.cors.reactive`.
- Avoid running both a separate `CorsWebFilter` and Security CORS on the same routes unless you have verified how the two filters interact.
- The CORS processor handles preflight; security still authorizes the **actual request**.
- Reactive security authentication binds to the Reactor subscription context. Never read current user/tenant from a mutable singleton or assume `ThreadLocal` survives across `publishOn`.
- If a WebFlux API uses cookie-based sessions, retain CSRF protection and configure cookies/credentials properly; never copy stateless JWT config without reviewing the threat model.
- When reactive error handlers return 401/403/500, verify CORS headers are not dropped by an outer layer generating responses outside your configured pipeline.

### 10.1. `WebClient` is an HTTP client, not WebFlux CORS enforcement

The name `WebClient` is often confused with "web/browser client". `WebClient` is Spring's HTTP client API, running **server-side**. When a Java backend calls a Partner API via `WebClient`, there is no browser script origin to enforce CORS; `WebClient` never sends automatic preflights and never checks `ACAO`. CORS configuration on `ServerHttpSecurity` governs **incoming HTTP requests from browsers to the WebFlux server**, not outbound `WebClient` calls.

## 11. Reverse Proxies, Gateways, and CDNs: A Response Crosses Multiple Layers

A real production path may look like:

```mermaid
flowchart LR
    UI[Browser SPA] --> CDN[CDN / WAF]
    CDN --> GW[API Gateway]
    GW --> SPRING[Spring API]
    SPRING --> P[Partner API via Java client]
```

CORS can live at the gateway or Spring server. Define one clear policy across the entire **browser → API** path:

- If the gateway handles CORS preflight, it must approve the right origins, methods, headers, and route mappings.
- Actual responses (2xx/4xx/5xx)—whether produced by Spring, the gateway, or CDN—need matching CORS headers for allowed origins.
- Never let both gateway and app emit two different `Access-Control-Allow-Origin` headers or comma-separated origins; browsers expect a single valid match.
- When `ACAO` varies by `Origin`, caches/proxies must honor `Vary: Origin` properly rather than serving one origin's headers/responses to another origin.
- If preflight responses vary by requested method/headers, proxy caching must key those dimensions per contract.
- Avoid caching private responses containing `Authorization` or cookies across users/tenants; CORS never makes shared caching safe.
- If a gateway blocks `OPTIONS` with 401/404 or redirects before Spring is invoked, editing Spring controllers alone will not fix it.

### 11.1. One allowed origin does not mean "every subdomain"

Allowing `https://app.example.com` does not allow `https://admin.example.com` unless explicitly listed. A different port is also a different origin. If staging runs at `https://staging-app.example.com`, add it only in staging config—never configure production APIs to serve credentialed data to staging origins.

**Never allowlist `localhost` in production out of habit.** Development origins like `http://localhost:5173` belong in local environments, while production must enforce environment-specific allowlists. Allowing `localhost` against production data introduces risk depending on your authentication model and access controls.

### 11.2. `Vary: Origin` is essential for cache correctness

If a server responds to Origin A with:

```http
Access-Control-Allow-Origin: https://app-a.example.com
Vary: Origin
```

yet a proxy cache ignores `Vary` and serves that cached response to Origin B, Origin B hits a CORS error or mismatched delivery under other cache rules. `Vary` also does not substitute for per-user private data controls: `Vary: Origin` distinguishes origins, **not individual users within an origin**. Authenticated responses require dedicated cache policies and partition keys.

## 12. Debugging CORS at the Exact Failing Layer

When the frontend reports "CORS error", never slap `Access-Control-Allow-Origin: *` onto the server immediately. First trace **how far the request traveled and which layer emitted the response**.

### 12.1. Diagnostic workflow in browser DevTools

1. Open the Network tab, preserve/show failed requests, and find both the actual request and any `OPTIONS` preflight.
2. Inspect the final URL, scheme, host, port, and page origin.
3. If `OPTIONS` ran, inspect `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
4. Check `OPTIONS` status and response headers (`ACAO`, `ACAM`, `ACAH`); watch for 301/302 redirects or 401/403/404/5xx.
5. If preflight passed and the actual request ran, check the actual response status, `ACAO`, `ACAC`, and exposed headers.
6. Verify `fetch(credentials)` and cookie attributes when using sessions; cookies may be suppressed even when CORS headers are valid.
7. If CORS headers vanish only on 401/500, inspect gateway, security filter, and error-handling paths.
8. If no request left the browser, check Content Security Policy `connect-src`, mixed content, malformed URLs, ad/content blockers, or browser network restrictions—not every `Failed to fetch` is CORS.
9. Test the identical request via Java/`curl` to confirm reachability and inspect headers, keeping in mind neither enforces browser CORS.
10. Re-test in a real browser from the real origin; never stop after `OPTIONS` returns 204 if the actual response still lacks `ACAO`.

### 12.2. Symptom-and-cause table

| Symptom | Common cause | Action |
|---|---|---|
| Browser JSON POST missing; `OPTIONS` returns 401 | Security filter requires auth before CORS | Run CORS ahead of auth/preflight checks |
| `OPTIONS` returns 404 | Gateway/route fails to handle preflight | Inspect routing, `CorsFilter`, or gateway |
| `OPTIONS` returns 200 without `Allow-Headers: Authorization` | Header allowlist incomplete | Add the contract-permitted header |
| GET 200 in Network tab yet JS blocked | Actual response missing or mismatched `ACAO` | Emit matching `ACAO` for valid origin |
| Browser reports wildcard disallowed with credentials | `ACAO = *` with `credentials: include` | Explicit origin + `ACAC: true`; audit cookie security |
| Browser cannot read `Location`/`X-Request-Id` | Missing `Expose-Headers` | Add `Access-Control-Expose-Headers` |
| Login/session fails despite valid `ACAO` | Cookie `SameSite`/`Domain`/`Secure`/third-party rules | Inspect `Set-Cookie`, credentials mode, and CSRF |
| GET works, 401 surfaces as CORS error | Error response lacks `ACAO` | Add CORS headers on security/gateway error paths |
| Fails only in production | Differing origin, port, proxy, or CDN cache | Compare environment configs and `Vary` |
| Java `RestClient` gets 403 | Token, scope, ACL, or server policy | Never "enable CORS in Java"; fix authn/authz |
| Java `RestClient` hits connect timeout | DNS, TLS, network, pool, or timeout | Investigate transport/dependency, not browser CORS |
| Postman succeeds, browser fails | Postman does not enforce CORS | Inspect preflight and actual response in browser |

### 12.3. Broken "fixes" to avoid

- Setting `mode: "no-cors"` on `fetch` to read JSON: produces an *opaque response* hiding body, status, and headers; **never** a way to read cross-origin data.
- Adding `Access-Control-Allow-Origin` to **JavaScript request headers**: browsers check **server/gateway response headers**, not client-sent values.
- Spoofing `Origin` from JavaScript: browsers control this header; never a valid workaround.
- Disabling browser web security or installing CORS-bypass extensions: masks local issues without fixing production contracts and introduces security risk.
- Routing through an uncontrolled public CORS proxy: leaks tokens, cookies, and personal data while introducing SSRF and caching hazards.
- Combining `*` with `credentials: true`: rejected by browsers for credentialed CORS.
- Embedding confidential OAuth client tokens in an SPA: breaks authentication architecture merely to dodge CORS.

## 13. Checking CORS Responses with `curl`: Helpful, Not Sufficient

`curl` can simulate an HTTP preflight to inspect returned server headers:

```bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: authorization,content-type"
```

Verify the response carries headers matching your policy:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Allow-Credentials: true
```

Next test a disallowed origin:

```bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://evil.example" \
  -H "Access-Control-Request-Method: POST"
```

Exact status depends on Spring/gateway: the server may return 403 or omit `ACAO` approving the invalid origin. Assert that **no policy permits scripts from `evil.example` to read responses**.

With `curl`, even if `ACAO` is absent, `curl` still prints the response body because it does not enforce browser same-origin rules. **`curl` never concludes browser CORS verification.**

### 13.1. Testing the actual request after preflight

Passing preflight does not guarantee the actual response is right. Send a request with `Origin` (using synthetic/test credentials, never production tokens in shell history):

```bash
curl -i "https://api.example.com/api/orders/42" \
  -H "Origin: https://app.example.com"
```

If the endpoint requires auth, it may return HTTP 401; verify `ACAO` is still present. This tests "can the browser read the status/error per policy?", not "does API GET succeed without a token?".

## 14. Testing Spring MVC CORS and Security Filters

Tests must cover both **preflight** and **actual responses**. In a Spring Boot MVC app configured with Security and a JWT resource server, `MockMvc` running the filter chain proves valid preflights do not get blocked with 401.

```java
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
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiCorsContractTest {

    @Autowired MockMvc mvc;

    @Test
    void allowedPreflightIsHandledBeforeAuthentication()
            throws Exception {

        mvc.perform(options("/api/orders")
                        .header(HttpHeaders.ORIGIN,
                                "https://app.example.com")
                        .header(
                                HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
                                "POST")
                        .header(
                                HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                                "authorization,content-type"))
                .andExpect(status().isOk())
                .andExpect(header().string(
                        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                        "https://app.example.com"));
    }

    @Test
    void actualUnauthorizedResponseStillIncludesCorsHeaders()
            throws Exception {

        mvc.perform(get("/api/orders/42")
                        .header(HttpHeaders.ORIGIN,
                                "https://app.example.com"))
                .andExpect(status().isUnauthorized())
                .andExpect(header().string(
                        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                        "https://app.example.com"));
    }

    @Test
    void untrustedOriginIsNotApproved() throws Exception {

        mvc.perform(options("/api/orders")
                        .header(HttpHeaders.ORIGIN,
                                "https://evil.example")
                        .header(
                                HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
                                "POST"))
                .andExpect(header().doesNotExist(
                        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }
}
```

**Test preconditions:** The app must wire the Security filter chain from the example, apply the same CORS policy to the route, and avoid custom error handlers stripping headers. Spring MVC preflights often return 200 whereas gateways may return 204—do not hardcode gateway integration tests to 200 when contracts require only 2xx success and proper CORS headers.

For disallowed origins, Spring may return 403; the test above avoids assuming a fixed status and asserts only **origin not approved**. Production suites can additionally assert the exact contracted status.

### 14.1. Testing WebFlux

In WebFlux, bind `WebTestClient` to the reactive application/security chain, send preflight `OPTIONS` with matching headers, and assert `ACAO`/`ACAM`/`ACAH`. Also test unauthenticated GET and 401 responses carrying `ACAO` for allowlisted origins.

```java
webTestClient.options()
        .uri("/api/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers",
                "authorization,content-type")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
                "Access-Control-Allow-Origin",
                "https://app.example.com");
```

This lives inside a test class with an injected/bound `WebTestClient`; run against the real security chain rather than bypassing security filters.

### 14.2. CORS integration test matrix

| Scenario | Expected |
|---|---|
| Same-origin GET | No cross-origin CORS approval required |
| Cross-origin GET from allowlist | Valid `ACAO`; JS reads body |
| Cross-origin GET from unknown origin | No CORS approval |
| JSON POST + `Authorization` | Preflight verifies POST/headers; actual request runs only if approved |
| `OPTIONS` without auth token | Valid preflight is not blocked as a business request |
| Actual POST without token | HTTP 401; JS can still read error if `ACAO` matches |
| User has token lacking scope | HTTP 403/`insufficient_scope`; CORS does not grant permission |
| Frontend sends `credentials: include` | Explicit origin + `ACAC`; cookie policy still applies |
| Wildcard `ACAO` + `credentials: include` | Browser refuses to expose response |
| Browser reads `Location` header | Requires `Expose-Headers` when non-safelisted |
| Missing `Vary: Origin` on dynamic `ACAO` | Verify CDN/proxy cache semantics |
| Preflight cache expires | Browser may issue `OPTIONS` again |
| Cross-host API redirect | Verify browser flow, `Authorization` forwarding, and CORS per hop |
| Spring app returns 500 via error handler | Actual response retains CORS headers if policy allows |
| Java `RestClient` calls API lacking `ACAO` | Processes HTTP response normally |
| Java `RestClient` sends bad token | Receives 401/403; not a CORS failure |
| Browser CSP blocks `connect-src` | Cannot be fixed by `ACAO` on target server |
| Browser blocks mixed content | Cannot be fixed by wildcard `ACAO`; use HTTPS |
| `Origin: null` | Never allow by default for credentialed resources |
| Error emitted before gateway | Proxy layer must still apply policy for browser entrypoints |

## 15. Testing Java Clients and Browser Clients Separately

A straightforward test can intentionally return HTTP 200 **with zero CORS headers**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 13

{"value":123}
```

Test both sides:

**Java side:** local mock server omits `ACAO`. `RestClient.get().retrieve().body(String.class)` still returns `{"value":123}`. If the mock server returns 503 or resets the connection, Java surfaces HTTP/transport errors per client API, never CORS.

**Browser side:** a test page on another origin calls the endpoint via `fetch`. The browser sends the actual GET yet blocks JS from reading the response due to missing `ACAO`. Once `ACAO` is added for that origin, JS reads the JSON. Adding a custom `Authorization` header additionally requires preflight configuration per contract.

This verification prevents developers from trying to add CORS settings to an **outbound Java client** when the actual issue lies in browser → API.

### 15.1. CORS tests do not replace HTTP client tests

Once browsers can read responses, the integration layer still needs its own tests:

- JSON field naming, missing/null, and unknown fields.
- 401 token refresh, 403 permissions, and audience isolation.
- 429/503 backoff and `Retry-After`.
- Connect/response timeouts, DNS/TLS failures.
- Connection pool acquire timeouts, response body release, and cancellation.
- Idempotency on POST/PUT/PATCH retries.
- Cross-tenant token and cache separation.

`Access-Control-Allow-Origin` guarantees none of these.

## 16. Real-World Scenarios Easily Misunderstood

### 16.1. Browser calling Partner API directly with a client secret

**Never** embed a confidential OAuth client secret in frontend code to call a Partner API and turn on CORS. Enabling CORS does not protect secrets shipped to browsers. Use a BFF/service backend, or an appropriate public-client OAuth flow (such as Authorization Code + PKCE) when supported by the provider per threat model.

### 16.2. Java backend receives `Origin` yet calls upstream

A server receives `Origin` on a user request and calls upstream via `RestClient`. **Never unconditionally forward `Origin`** upstream and assume authorization was propagated. Inbound `Origin` never replaces verified `subject`, `tenant`, `scope`, or JWT claims.

For tracing/correlation, forward `traceparent`/correlation IDs per policy while protecting PII; never forward all browser headers blindly.

### 16.3. API allows only `app.example.com`, yet Postman still reaches it

This is expected: the API tells browsers to let only `app.example.com` scripts read responses via CORS, while Postman can still issue HTTP requests and read responses directly. To restrict who can call an API, enforce authentication, authorization, firewalls/mTLS, rate limiting, and server-side data checks. **Never treat CORS as an IP allowlist or backend access-control list.**

### 16.4. POST mutates state even though the browser reports a CORS error

If a POST skips preflight or succeeds after preflight, the API can execute side effects and return a response missing `ACAO`. The frontend sees an error and might retry, **creating duplicate orders**.

Therefore:

- Determine whether the actual POST reached the server.
- Use idempotency keys or operation IDs for resource creation and payments.
- Never retry POSTs simply because the browser threw `Failed to fetch`.
- Query operation status via a dedicated endpoint when outcomes are unknown.
- Attach CORS headers on both success and error responses.

### 16.5. BFF is same-site yet cross-origin

An SPA at `https://app.example.com` and a BFF at `https://bff.example.com` are **different origins**. Even if same-site under cookie rules, browser `fetch` still requires CORS when scripts call the BFF directly. To make them same-origin, reverse-proxy the BFF under `https://app.example.com/api/**` or configure an explicit CORS allowlist on the BFF.

### 16.6. WebSockets and SSE

Server-Sent Events via `EventSource` or streaming `fetch` follow corresponding CORS and credential rules; test exact origins, headers, and response streams. WebSocket handshake security performs **dedicated `Origin` validation** per protocol/app stack rather than standard CORS preflights. WebSocket servers must validate `Origin` and authenticate/authorize connections rather than assuming Java WebSocket clients represent browsers.

### 16.7. Private network requests and additional browser policies

In some browsers and environments, pages on public origins calling private or local network addresses encounter extra checks or evolving browser restrictions. Never assume `Access-Control-Allow-Origin` suffices to expose internal IPs to browsers. Verify browser versions, secure contexts, request types, and egress/network policies; **never stand up an open proxy** to bypass network boundaries.

## 17. Hands-On Lab: Separating CORS from HTTP Clients and Business Authorization

**Context:** An ordering system has three components:

- SPA at `https://shop.example.com`.
- Java Order API at `https://api.example.com` using Spring Boot + JWT.
- Partner Inventory API at `https://partner.example.net`, which does not enable CORS for the SPA and accepts only service tokens from Order API.

The SPA must GET products, POST orders, and read `Location`/`X-Request-Id` from responses. Partner API cannot be called directly by browsers.

**Tasks:**

1. Diagram browser → Order API → Partner API, noting the origin at each hop. Identify which hop enforces browser CORS.
2. Configure an allowlist for `https://shop.example.com` on Order API, permitting only needed methods/headers and exposing `Location` and `X-Request-Id`.
3. Ensure `OPTIONS` preflight is not blocked by authentication while actual POSTs still verify JWT, scope, and tenant.
4. Decide whether `Access-Control-Allow-Credentials` is needed based on `fetch` credentials/cookies rather than enabling by habit.
5. If using cookie sessions, add CSRF protection per contract; if using client-attached Bearer tokens only, document why the threat model differs.
6. Have the SPA call Order API directly; Order API calls Partner API via `RestClient` or `WebClient` with a properly audience-scoped service token.
7. Demonstrate Partner API **needs no** `Access-Control-Allow-Origin` for Java Order API—instead requiring TLS, auth, scopes, and timeouts.
8. Use the Network tab to compare a simple GET without custom headers against a JSON+Authorization POST; capture `OPTIONS` and actual requests.
9. Use `curl` to verify preflight headers, then verify in a real browser that scripts can read the response.
10. Test 401/403/500 error paths: CORS headers remain intact, and wrong users/tenants cannot read data.
11. Test a disallowed origin; the browser blocks reading the response, yet the backend never relies on CORS for authorization.
12. Simulate a POST that persisted an order while returning a response without `ACAO`; verify the UI avoids duplicate order retries on unknown outcomes.
13. Measure Java→Partner latency and connection reuse; confirm zero automatic `OPTIONS` calls from the Java client.
14. Verify CORS behavior across reverse proxies/CDNs, especially `Vary: Origin` and zero duplicate `ACAO` headers.

**Acceptance criteria:** Browsers read responses only for approved origins; valid preflights are not rejected with 401 before CORS; actual APIs enforce authentication, authorization, and CSRF per architecture; Java HTTP clients never enable CORS to call partners; secrets stay out of frontends; network, HTTP, and CORS failures are cleanly distinguished.

## 18. Common Mistakes

- **"CORS is an HTTP server feature blocking clients from other domains."** False: browsers enforce cross-origin response reading; non-browser clients face no such limit.
- **"Java RestClient returned 403 because CORS isn't enabled."** 403 reflects server security/business policy; Java never enforces CORS.
- **"If CORS failed, the request never reached the server."** False when the actual request executed and the browser only blocked JS from reading the response.
- **"`OPTIONS` is a business request and must carry a Bearer token."** Preflights omit actual-request auth credentials; CORS must run before token authentication.
- **"Adding `permitAll` on `OPTIONS` fixes CORS."** Insufficient without proper `ACAO`/`ACAM`/`ACAH` headers.
- **"`Access-Control-Allow-Headers` lists response headers JS can read."** False; those are request headers. Use `Expose-Headers` for response headers.
- **"Having `ACAO` on preflight means the actual response is readable."** False: the actual response must also satisfy CORS checks.
- **"`ACAO:*` with `ACAC:true` allows all credentials."** Browsers reject wildcard origins on credentialed responses.
- **"Echoing `Origin` from requests into `ACAO` is safe."** Validate against an allowlist, especially with credentials.
- **"`Origin` proves the user is logged in."** It is not a credential and is trivially spoofed by non-browser clients.
- **"CORS replaces JWT, ACLs, and tenant authorization."** No; APIs must still verify identity, permissions, and ownership.
- **"CORS replaces CSRF tokens."** No; cross-origin form/simple requests can trigger side effects even when reading responses is blocked.
- **"`credentials:include` forces browsers to send cookies."** Cookie policies can still suppress them.
- **"Setting `mode:no-cors` lets JS read cross-origin JSON."** Returns an opaque response without readable body or status.
- **"Adding `ACAO` to JavaScript request headers fixes the response."** Browsers check response headers from servers/gateways.
- **"Postman/`curl` working proves browser CORS is fixed."** Neither client enforces browser CORS.
- **"Enable CORS in `WebClient` to call a partner API."** Server-side `WebClient` needs no browser CORS permission.
- **"SPA and BFF on the same site share the same origin."** Differing host, port, or scheme creates a different origin.
- **"Gateway returning 200 on `OPTIONS` means we're done."** Verify actual responses, errors, cache variants, and credentials.
- **"A CORS failure after POST means the server didn't create the order."** Side effects may have happened; use idempotency/reconciliation.
- **"Opening CORS to all subdomains is harmless."** Untrusted subdomains can exfiltrate data if credentials and allowlists are overly broad.

## 19. Summary and Self-Check Questions

**Takeaway:** CORS belongs to the **browser security model**. Browsers inspect the script's origin alongside preflight and response headers to decide whether JavaScript may read cross-origin resources. A failed preflight can prevent the actual request, yet an actual request that was sent can still cause side effects even when the browser blocks reading the response. CORS **never** replaces JWTs, cookie security, CSRF protection, tenant authorization, or network ACLs.

JDK `HttpClient`, Spring `RestClient`, Spring `WebClient`, Feign, and server-side HTTP clients speak standard HTTP, **unaffected by browser same-origin policies**. Java 401/403/DNS/TLS/timeout errors cannot be fixed by adding CORS headers. When a frontend needs a partner API lacking CORS support, use a protected BFF/backend or work with the provider to allowlist permitted origins per contract.

**Self-check questions:**

1. What components define an origin? Why are `https://app.example.com` and `https://api.example.com` different origins despite being same-site?
2. Can a browser send a GET yet block JavaScript from reading the 200 response? Why?
3. When does a browser send an `OPTIONS` preflight? Why do `Authorization` and `Content-Type: application/json` usually trigger it?
4. Why can a 401 on preflight stop the actual POST? Does permitting `OPTIONS` automatically emit `ACAO`/`ACAH`?
5. How do `Access-Control-Allow-Headers` and `Access-Control-Expose-Headers` differ?
6. Why cannot `Access-Control-Allow-Origin: *` expose credentialed responses?
7. Does `credentials:include` guarantee cookies are sent? Which policies still govern them?
8. Why does CORS not replace CSRF protection when an API uses cookie sessions?
9. A Java `RestClient` calls a Partner API lacking `ACAO` cleanly, yet browser `fetch` fails—what explains this?
10. The browser reports a CORS error after a POST creating an order. Should you retry the POST unconditionally?
11. Why can `curl` with an `Origin` header not prove by itself that a browser will allow reading the response?
12. If a gateway returns 401/500 without `ACAO` while 200 includes `ACAO`, what will the frontend observe?
13. In an SPA → BFF → Partner architecture, which hop is subject to browser CORS and which is not?
14. Why can `Origin` never serve as authentication or tenant authorization?
15. When a CDN caches responses with `ACAO` per request `Origin`, what problem does `Vary: Origin` solve, and is it sufficient to protect per-user private data?
