# Expose Headers: Allowing JavaScript to Read Response Headers via CORS

## Learning Objectives

After this lesson, learners can:

1. Explain the role of the **`Access-Control-Expose-Headers` (ACEH)** response header in CORS.
2. Distinguish **CORS-safelisted response headers** readable by JavaScript by default from response headers that must be explicitly exposed.
3. Configure exposure for application headers such as `ETag`, `Content-Disposition`, `X-Request-Id`, `Retry-After`, and pagination headers.
4. Understand the exact semantics of wildcard `*`, especially when the request uses credentials mode `include`.
5. Recognize **forbidden response-header names** such as `Set-Cookie` that JavaScript cannot read via Fetch/XHR, even when explicitly listed for exposure.
6. Distinguish `Access-Control-Expose-Headers` from `Access-Control-Allow-Headers` and verify with the Fetch API and Chrome DevTools.

> **Context:** The Browser Security module analyzes boundaries between the browser, origins, cookies, and web applications. `Access-Control-Expose-Headers` is part of CORS, controlling which response headers are visible to JavaScript from another origin. It complements SOP and CORS; it does not authenticate users, grant API permissions, or make all response headers public.

## 1. Why Can't JavaScript Read Every Response Header?

Suppose a frontend at `https://app.example.test` calls an API at `https://api.example.test`. The API returns:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/json
Content-Length: 42
ETag: "profile-v7"
X-Request-Id: req-8f31
X-RateLimit-Remaining: 87
Content-Disposition: attachment; filename="report.csv"
```

Even when CORS allows the frontend to read the response, JavaScript can still only read **the default CORS-safelisted response headers** plus any headers the server explicitly exposes. Headers such as `ETag`, `X-Request-Id`, `X-RateLimit-Remaining`, and `Content-Disposition` are not in the default safelist.

Therefore, this code:

```js
const response = await fetch("https://api.example.test/profile");

console.log(response.status);                       // Readable if CORS response is valid
console.log(response.headers.get("Content-Type"));  // Safelisted
console.log(response.headers.get("ETag"));          // null if not exposed
console.log(response.headers.get("X-Request-Id"));  // null if not exposed
```

can read status and `Content-Type`, yet receives `null` for `ETag` and `X-Request-Id`, even though DevTools → Network still displays those headers in the response.

**`Access-Control-Expose-Headers`** is the response header that allows a server to specify additional headers to include in the list of headers readable by cross-origin scripts.

## 2. CORS-Safelisted Response Headers

Fetch defines a set of response-header names exposed to scripts by default once the response passes CORS checks. The current set consists of:

| Header | Common Purpose |
| --- | --- |
| `Cache-Control` | Caching directives |
| `Content-Language` | Content language |
| `Content-Length` | Body size in bytes when the header is present |
| `Content-Type` | Media type |
| `Expires` | HTTP cache expiration timestamp |
| `Last-Modified` | Last modification timestamp of the resource |
| `Pragma` | Legacy cache compatibility directive |

You do not need to add these headers to `Access-Control-Expose-Headers` just so `response.headers.get()` can read them. However, the header must actually be present in the response; the safelist does not synthesize values.

### Headers Not in the Safelist

Headers that commonly require explicit exposure:

- `ETag`: the frontend uses the validator for cache control or conditional updates.
- `Content-Disposition`: the frontend needs the filename or disposition handling for downloads.
- `X-Request-Id`/`Traceparent`: the frontend sends correlation IDs to support teams or tracing systems.
- `Retry-After`: the frontend needs to know when to retry after rate limiting or temporary service unavailability.
- `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`: displays quota status if the API uses this convention.
- `Link`: reads pagination links or resource relations if the server uses this header.

Header names are case-insensitive under HTTP rules. For example, `X-Request-Id` and `x-request-id` refer to the same header name; casing in configuration is purely for readability.

## 3. Syntax of `Access-Control-Expose-Headers`

The server returns a comma-separated list of exposed response header names:

```http
Access-Control-Expose-Headers: ETag, Content-Disposition, X-Request-Id
```

After the response passes CORS checks, JavaScript from an allowed origin can read:

```js
const response = await fetch("https://api.example.test/reports/latest");

const etag = response.headers.get("ETag");
const disposition = response.headers.get("Content-Disposition");
const requestId = response.headers.get("X-Request-Id");

console.log({ etag, disposition, requestId });
```

To iterate over all exposed headers along with safelisted ones:

```js
for (const [name, value] of response.headers) {
  console.log(name, value);
}
```

This list contains only headers **permitted to be seen via the Fetch API**. It is not a full dump of every HTTP header in the network response.

### Complete Response Example

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag, X-Request-Id, Content-Disposition
Content-Type: application/json
ETag: "orders-page-4"
X-Request-Id: req-2026-0042
Content-Disposition: attachment; filename="orders.csv"
```

When CORS is valid, the frontend can read `ETag`, `X-Request-Id`, and `Content-Disposition` alongside safelisted headers. If the response fails CORS, ACEH does not unlock response reading for JavaScript either.

## 4. Wildcard `*` and Credentials Mode

In `Access-Control-Expose-Headers`, wildcard `*` has a special meaning **when the request does not use credentials mode `include`**:

```http
Access-Control-Expose-Headers: *
```

When credentials mode is not `include`, `*` can represent all exposable response-header names (excluding forbidden response-header names). When credentials mode is `include`, the wildcard **is no longer a wildcard**; it is interpreted as a literal header name `*`.

This is easy to confuse because wildcards in `Access-Control-Allow-Origin` and wildcards in `Access-Control-Expose-Headers` follow distinct rules:

| Request Credentials Mode | ACEH | Meaning |
| --- | --- | --- |
| Not `include` | `*` | Wildcard: exposes all exposable response-header names |
| `include` | `*` | Literal header name `*`, does not expose all headers |
| Any mode | `ETag, X-Request-Id` | Exposes the listed header names, unless forbidden |

### Case with Credentials

Frontend:

```js
const response = await fetch("https://api.example.test/account", {
  credentials: "include"
});
```

The response must allow a specific origin, credentials, and expose the desired headers:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: ETag, X-Request-Id
```

Do not rely on:

```http
# Does not expose all headers in credentials mode include
Access-Control-Expose-Headers: *
```

When a request uses credentials, **explicitly list each header** to expose. At the same time, whether cookies are actually sent still depends on `SameSite`, `Secure`, domain/path, third-party cookie policies, and browser conditions.

## 5. Forbidden Response-Header Names: Why Can't `Set-Cookie` Be Exposed?

Fetch defines a set of **forbidden response-header names**. JavaScript cannot read these headers via `Response.headers`/`XMLHttpRequest` response header APIs, even if the server lists them in `Access-Control-Expose-Headers`.

The most important examples:

- `Set-Cookie`
- `Set-Cookie2`

A response might contain:

```http
Set-Cookie: session=abc123; Secure; HttpOnly; SameSite=Lax
Access-Control-Expose-Headers: Set-Cookie, Set-Cookie2
```

Yet the following code still cannot read the cookie value:

```js
const response = await fetch("https://api.example.test/login", {
  credentials: "include"
});

console.log(response.headers.get("Set-Cookie")); // null
```

The browser manages cookies from `Set-Cookie` under its cookie policy. This header is forbidden from exposure to JavaScript for security and privacy reasons. `HttpOnly` is a separate cookie attribute preventing scripts from reading cookies via `document.cookie`; it is not the sole reason `Set-Cookie` is filtered from Fetch responses.

**Do not design an API that requires the frontend to read `Set-Cookie`.** If the application needs to know login state, return separate business data, such as `{"authenticated": true}`, in the JSON body after the server processes the cookie. Never echo session secrets/tokens in the response body just to replace `Set-Cookie`.

## 6. Distinguishing ACEH from `Access-Control-Allow-Headers`

The two headers have similar names but control two opposite directions:

| Header | Control Direction | Question |
| --- | --- | --- |
| `Access-Control-Allow-Headers` (ACAH) | **Request headers** | May JavaScript send these non-safelisted request headers? |
| `Access-Control-Expose-Headers` (ACEH) | **Response headers** | May JavaScript read these non-safelisted response headers? |

Example frontend request:

```js
fetch("https://api.example.test/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": "token-value"
  },
  body: JSON.stringify({ itemId: 42 })
});
```

Preflight may ask the server about `content-type` and `x-csrf-token`. The server needs matching ACAH configuration:

```http
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
```

If the POST response returns `X-Request-Id` and the frontend wants to read that value, the server needs ACEH:

```http
Access-Control-Expose-Headers: X-Request-Id
```

One header cannot substitute for the other. Configuring ACAH does not expose response headers; configuring ACEH does not allow sending arbitrary request headers.

### Request/Response Flow

```mermaid
sequenceDiagram
    participant JS as Frontend JavaScript
    participant B as Browser
    participant API as API server
    JS->>B: fetch + X-CSRF-Token
    B->>API: OPTIONS preflight (if needed)
    API-->>B: ACAO + ACAH + ACAM
    B->>API: POST with request headers
    API-->>B: ACAO + ACEH + X-Request-Id
    B-->>JS: Response body + exposed response headers
```

ACEH primarily affects **the actual response received by the script**. Do not use ACEH in place of ACAH configuration on preflight; nor should you add ACEH only to OPTIONS and expect JavaScript to read headers from the POST response.

## 7. Designing Exposed Headers Around API Needs

Do not expose every header merely for debugging convenience. Choose only the headers the frontend actually needs:

| Frontend Need | Header to Expose | Reason |
| --- | --- | --- |
| Cache/version synchronization | `ETag` | Read validator and send `If-None-Match` on subsequent requests where appropriate |
| File download with server filename | `Content-Disposition` | Read filename/disposition metadata |
| Error investigation support | `X-Request-Id` | User provides request ID to support |
| Displaying API quota | `X-RateLimit-Remaining`, `X-RateLimit-Reset` | Frontend adjusts UI or retry schedule |
| Retry handling | `Retry-After` | Know when to retry |
| Pagination | `Link` | Read `next`, `prev` relations if the server uses this format |

### Do Not Expose Sensitive Data

Response headers can contain internal information such as:

- Internal server names, topology, or detailed versions that should not be public.
- Debug stacks, filesystem path info, or internal identifiers.
- Tokens, keys, cookies, or authentication data.

Exposing a header does not mean everyone receives the data: ACAO must still permit the origin, but allowlisted origins can read that header. Therefore, treat ACEH as part of the **API contract** and review contents before exposing them.

**Do not expose `Server`, `Set-Cookie`, or debug headers by default.** For unnecessary headers, it is best not to send them in the response at all rather than relying solely on CORS to hide them.

## 8. Backend Configuration Examples

### Java Spring MVC

With frontends at two trusted origins and an API using session cookies:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class ApiCorsConfiguration {

    @Bean
    WebMvcConfigurer corsConfigurer() {
        return new WebMvcConfigurer() {
            @Override
            public void addCorsMappings(CorsRegistry registry) {
                registry.addMapping("/api/**")
                    .allowedOrigins(
                        "https://app.example.test",
                        "https://admin.example.test"
                    )
                    .allowedMethods("GET", "POST", "PUT")
                    .allowedHeaders("Content-Type", "X-CSRF-Token")
                    .exposedHeaders(
                        "ETag",
                        "Content-Disposition",
                        "X-Request-Id",
                        "Retry-After"
                    )
                    .allowCredentials(true)
                    .maxAge(600);
            }
        };
    }
}
```

`exposedHeaders(...)` configures response headers readable by JavaScript; `allowedHeaders(...)` configures request headers allowed to be sent. If using Spring Security, ensure CORS is properly integrated into the security filter chain and OPTIONS/preflight requests are not blocked before CORS processing. Inspect final responses to ensure middleware/proxies do not strip or overwrite headers.

### Node.js: Allowlist and Exposing Response Headers

```js
import http from "node:http";

const allowedOrigins = new Set([
  "https://app.example.test",
  "https://admin.example.test"
]);

function appendVary(response, names) {
  const current = String(response.getHeader("Vary") || "");
  if (current.trim() === "*") return;

  const values = new Map();
  for (const value of current.split(",").map(item => item.trim()).filter(Boolean)) {
    values.set(value.toLowerCase(), value);
  }
  for (const name of names) values.set(name.toLowerCase(), name);
  response.setHeader("Vary", [...values.values()].join(", "));
}

function applyCors(request, response) {
  const origin = request.headers.origin;
  // ACAO varies by request Origin; caches must distinguish variants.
  appendVary(response, ["Origin"]);
  // Requests without Origin are not CORS requests; handle via normal authz.
  if (origin === undefined) return true;
  if (typeof origin !== "string" || !allowedOrigins.has(origin)) return false;

  response.setHeader("Access-Control-Allow-Origin", origin);
  response.setHeader("Access-Control-Allow-Credentials", "true");
  return true;
}

http.createServer((request, response) => {
  if (!applyCors(request, response)) {
    response.writeHead(403);
    response.end();
    return;
  }

  if (request.method === "OPTIONS") {
    appendVary(response, [
      "Access-Control-Request-Method",
      "Access-Control-Request-Headers"
    ]);
    response.setHeader("Access-Control-Allow-Methods", "GET, POST");
    response.setHeader(
      "Access-Control-Allow-Headers",
      "Content-Type, X-CSRF-Token"
    );
    response.setHeader("Access-Control-Max-Age", "600");
    response.writeHead(204);
    response.end();
    return;
  }

  response.setHeader(
    "Access-Control-Expose-Headers",
    "ETag, Content-Disposition, X-Request-Id, Retry-After"
  );
  response.setHeader("Content-Type", "application/json");
  response.setHeader("ETag", '"orders-v12"');
  response.setHeader("X-Request-Id", "req-2026-0042");
  response.end(JSON.stringify({ items: [] }));
}).listen(8080);
```

This example illustrates selecting an origin and exposing headers for a route; production servers need integration with unified CORS middleware, OPTIONS/preflight handling, authentication, authorization, CSRF, error handling, and merging `Vary` with existing cache headers. Never set ACAO or ACEH arbitrarily from client input.

## 9. Verifying with the Fetch API and Chrome DevTools

### Step 1 — Reading Default Headers

From a frontend allowed by the server's CORS policy:

```js
const response = await fetch("https://api.example.test/profile");

console.log(response.headers.get("Content-Type"));
console.log(response.headers.get("Content-Length"));
console.log(response.headers.get("ETag"));
console.log([...response.headers.entries()]);
```

If `ETag` is not exposed, `get("ETag")` returns `null` and `entries()` omits it, even though Network shows the header.

### Step 2 — Adding ACEH to the API Response

Configure the API to return:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag, X-Request-Id
ETag: "profile-v7"
X-Request-Id: req-8f31
```

Reload the request and run:

```js
console.log(response.headers.get("ETag"));         // "profile-v7"
console.log(response.headers.get("X-Request-Id"));  // "req-8f31"
```

### Step 3 — Testing Wildcard and Credentials

Try two requests:

```js
// Request without credentials mode include:
const publicResponse = await fetch(
  "https://api.example.test/public",
  { credentials: "omit" }
);

// Request with credentials mode include:
const privateResponse = await fetch(
  "https://api.example.test/private",
  { credentials: "include" }
);
```

If the server returns `Access-Control-Expose-Headers: *`, the first request can read exposable response-header names (except forbidden names); the second request **does not** treat `*` as a wildcard. Replace ACEH with an explicit list and re-test.

### Step 4 — Checking `Set-Cookie`

Have the test response send:

```http
Set-Cookie: session=test; Secure; HttpOnly; SameSite=None
Access-Control-Expose-Headers: Set-Cookie, X-Request-Id
```

In Console:

```js
console.log(response.headers.get("Set-Cookie")); // null
console.log(response.headers.get("X-Request-Id")); // Readable if CORS is valid
```

Inspect the cookie under **Application → Cookies** (if the cookie satisfies browser policies). Do not expect `document.cookie` to read an `HttpOnly` cookie.

### Step 5 — Distinguishing DevTools from JavaScript

In **Network → Response Headers**, DevTools can display response headers that are not exposed to JavaScript. In **Console**, `response.headers` is the list filtered according to Fetch/CORS. The two views answer two different questions:

- Network: which response headers did the server send / browser receive?
- Fetch API: which response headers is the page's script allowed to read?

Postman, curl, and server-side HTTP clients do not enforce browser CORS policies. They help inspect what the server sends, but do not prove JavaScript in a browser can read a header.

### Testing Matrix

| Case | ACEH | Expected Result in Fetch |
| --- | --- | --- |
| Safelisted headers only | No ACEH | Reads present safelisted headers |
| `ETag` not exposed | `ETag` absent from ACEH | `headers.get("ETag")` returns `null` |
| `ETag` exposed | `ETag` | Readable if response CORS is valid |
| Wildcard, credentials mode not `include` | `*` | Exposes exposable header names |
| Wildcard, credentials mode `include` | `*` | `*` is a literal name; does not expose all headers |
| Attempting to expose cookie | `Set-Cookie` | Unreadable; it is a forbidden response-header name |
| Invalid CORS | ACEH present but ACAO missing/wrong | Cannot read response; ACEH does not bypass CORS |
| `no-cors` opaque response | ACEH present on server | Script cannot read headers of an opaque response |

## 10. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing ACEH with ACAH | Request headers allowed, yet response headers still unreadable | Use `Access-Control-Expose-Headers` for responses |
| Exposing headers only on OPTIONS | Actual response lacks the needed expose list | Add ACEH to the actual resource response |
| Using `*` with credentials mode `include` | Custom headers are not exposed as expected | List header names explicitly |
| Trying to expose `Set-Cookie` | JavaScript still gets `null` | Let the browser manage cookies; return separate business state if needed |
| Missing valid ACAO | ACEH has no effect because CORS check fails | Check ACAO and ACAC first |
| Exposing unnecessary headers | Expands response data visible to permitted frontends | Expose only the minimal list |
| Relying on DevTools to conclude scripts can read a header | Network showing a header does not mean Fetch API exposes it | Check `response.headers.get()` inside the page |
| Using curl/Postman as proof of CORS | Tools do not enforce CORS like browsers | Test in a real browser |
| Using `no-cors` to dodge errors | Opaque response; body/headers unreadable | Fix server CORS or use an appropriate backend architecture |

## 11. Reinforcement Questions

**Q1.** An API returns `ETag` and `X-Request-Id`, yet the frontend gets `null` from `response.headers.get()` for both. Network still shows them. What could be the cause?

**Answer:** Neither header is in CORS-safelisted response headers. The server must expose them via `Access-Control-Expose-Headers`, and the response must pass CORS checks.

**Q2.** Does `Access-Control-Expose-Headers: *` expose all headers when the frontend calls Fetch with `credentials: "include"`?

**Answer:** No. In credentials mode `include`, `*` is interpreted as a literal header name, not a wildcard. List each header to expose explicitly.

**Q3.** Can `Set-Cookie` be read if `Set-Cookie` is added to ACEH?

**Answer:** No. `Set-Cookie` and `Set-Cookie2` are forbidden response-header names and cannot be exposed via Fetch/XHR.

**Q4.** Does `Access-Control-Allow-Headers: X-Request-Id` allow the frontend to read the `X-Request-Id` response header?

**Answer:** No. ACAH permits sending request headers; ACEH permits reading response headers.

**Q5.** DevTools Network displays `X-Request-Id`, yet JavaScript cannot read it. Do these two results contradict each other?

**Answer:** No. Network shows the response's raw headers; the Fetch API shows the set of headers filtered by the browser under CORS.

## 12. Summary

`Access-Control-Expose-Headers` expands the list of response headers cross-origin JavaScript is permitted to read beyond the CORS-safelisted set. Expose **exactly the headers the frontend needs**, such as `ETag`, `Content-Disposition`, `X-Request-Id`, or `Retry-After`. Wildcard `*` only acts as a wildcard when credentials mode is not `include`; with credentials, list specific names. Forbidden headers such as `Set-Cookie` cannot be exposed via ACEH.

When debugging, compare the **actual response**, ACAO/ACAC, ACEH, and `response.headers` in the browser. Distinguish ACEH from ACAH, and always keep authentication, authorization, cookie policies, and CSRF defenses in their proper backend layers.

## References

1. [Fetch Standard — CORS protocol and credentials](https://fetch.spec.whatwg.org/#http-cors-protocol): CORS response-sharing rules.
2. [Fetch Standard — CORS-safelisted response-header name](https://fetch.spec.whatwg.org/#cors-safelisted-response-header-name): list of response headers exposed by default.
3. [Fetch Standard — CORS-exposed header-name](https://fetch.spec.whatwg.org/#cors-exposed-header-name): handling `Access-Control-Expose-Headers`, wildcards, and credentials.
4. [Fetch Standard — Forbidden response-header name](https://fetch.spec.whatwg.org/#forbidden-response-header-name): headers like `Set-Cookie` that cannot be exposed to scripts.
5. [MDN — Access-Control-Expose-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Expose-Headers): syntax, wildcard, and examples.
6. [MDN — Access-Control-Allow-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Headers): distinguishing permission to send request headers from permission to read response headers.
7. [MDN — Response.headers](https://developer.mozilla.org/en-US/docs/Web/API/Response/headers): API for reading response headers in Fetch.
8. [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): separate roles of CORS and CSRF defense.
