# 404 Not Found, 405 Method Not Allowed, and 410 Gone

In HTTP request–response, the three error codes **`404 Not Found`**, **`405 Method Not Allowed`**, and **`410 Gone`** are easily confused because all three can appear when a client "cannot use the URL it called." However, they explain **three different problems**:

- **`404 Not Found`:** The server cannot find a current representation for the target resource, **or does not wish to disclose whether the resource exists**.
- **`405 Method Not Allowed`:** The server recognizes the HTTP method, yet **that method is not supported by the target resource**; the response **must include the `Allow` header**.
- **`410 Gone`:** The target resource is **no longer available**, and the server **knows this condition is likely to be permanent**.

This is an in-depth lesson in the **Status Codes** chapter of the HTTP request–response fundamentals module. To select the right code, examine the full **URL, method, request headers, response headers, body, HTTP version, and connection state**. Notably, these codes influence client behavior, REST API design, access security, and caching policies.

> **Quick distinguishing questions:** "Resource not found / not disclosed?" → consider **`404`**. "Valid URL, yet **method unsupported**?" → consider **`405`**. "Known that the resource **was permanently removed**?" → consider **`410`**.

## 1. Reading the Three Codes Correctly Within `4xx`

| Code | Name | What Is the Server Saying? | What Must **Not** Be Assumed |
|---|---|---|---|
| **`404`** | Not Found | No current representation found or server declines to disclose it | Do not conclude the resource **never existed** or **will never return** |
| **`405`** | Method Not Allowed | The request's method is unsupported for the target resource | Do not conclude the caller has permission or that the resource is readable |
| **`410`** | Gone | The resource is no longer available and the condition is **likely permanent** | Do not treat it as an absolute guarantee that the resource **can never be restored** under any circumstance |

These three codes are **HTTP response statuses**, not JavaScript/Java exception names. HTTP/1.1 example:

```http
GET /api/articles/999 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Article not found","status":404}
```

In HTTP/1.1, `HTTP/1.1 404 Not Found` is the **status line**; what follows the blank line is the response body if the server sends one. In HTTP/2 and HTTP/3, the code travels in the **`:status`** pseudo-header with value `404`, `405`, or `410` instead of a text status line. **Semantics do not change** across protocol versions.

Do not look only at the status number. A `GET` request to `/api/articles/42` might return `200`, while `PATCH` to that same URL returns `405`. An old URI that returned `200` yesterday might return `410` today after being retired.

## 2. `404 Not Found`: Current Representation Not Found

Under RFC 9110, `404` indicates that the origin server **did not find a current representation for the target resource** **or** **is not willing to disclose that one exists**. `404` **does not say whether this condition is temporary or permanent**; when the server knows the resource is gone and likely permanently so, `410` is usually clearer.

### Example 1 — Nonexistent Resource ID

Client:

```http
GET /api/articles/999 HTTP/1.1
Host: api.example.test
Accept: application/json

```

The server does not find article ID `999`:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/article-not-found",
  "title": "Article not found",
  "status": 404,
  "detail": "Requested article was not found."
}
```

The client should verify the **URI, ID, API version, environment, and permissions**; do not retry the exact same request endlessly just because `404` arrived. The `/api/articles` endpoint can exist normally even if article `999` does not.

### Example 2 — Wrong Path or API Version

```http
GET /api/v9/customers HTTP/1.1
Host: api.example.test

```

If the API has no `/api/v9/customers` route, the server can return `404`. However, if the route **does exist and simply does not support `GET`**, `405` may be more accurate. A path looking "almost right" does not determine the code on its own; you must know how the server resolves the target resource.

### Example 3 — Server Deliberately Concealing a Resource

Suppose `GET /api/tenants/alpha/documents/42` is a private document of organization Alpha. A client in organization Beta sends a request with valid credentials but no view permission. By policy, the server may return:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Not Found","status":404}
```

This is **not necessarily an assertion that the document does not exist**. RFC 9110 allows an origin server wishing to hide the current existence of a forbidden resource to return `404` instead of `403 Forbidden`. This helps prevent outsiders from using status differences to enumerate document IDs.

However, **`404` is not an authorization control**: the server must still enforce permissions server-side and never return sensitive data to unauthorized callers. Other signals such as response timing, error bodies, payload sizes, and secondary endpoints can also leak existence if designed inconsistently.

### `404` Does Not Mean an Empty Query List

Two requests:

```http
GET /api/articles?tag=unknown HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
GET /api/articles/999 HTTP/1.1
Host: api.example.test
Accept: application/json

```

The first request asks for a **list of articles matching a condition**, so a common response is **`200 OK` with body `[]`**: query succeeded, zero matches. The second asks for **a specific resource** that was not found, so `404` usually fits. Do not return `404` for every zero-item list query unless the API contract explicitly specifies that convention.

### When Should `404` Not Be Returned?

- The server is **under maintenance or temporarily overloaded** and knows the cause is service unavailability: `503 Service Unavailable` usually describes it better.
- The client lacks valid **authentication credentials**: `401 Unauthorized` with a `WWW-Authenticate` challenge may fit, unless a special resource-hiding policy applies.
- The URL/resource is recognized, yet the HTTP **method is unsupported**: consider `405 Method Not Allowed`.
- The server knows the resource **was permanently removed**: consider `410 Gone`.
- The server wants to **send the client to a new address**: use redirects `301`, `302`, `303`, `307`, or `308` rather than merely returning `404`.

## 3. `405 Method Not Allowed`: Wrong Method for the Target Resource

`405` indicates the origin server **knows the sent HTTP method**, yet the target resource **does not support that method**. The focus is **method + target resource**, not body syntax errors or plain access permissions.

### Example: Resource Supports Read and Replace, Not `PATCH`

Suppose `/api/articles/42` allows `GET`, `HEAD`, and `PUT`, yet does not implement partial updates via `PATCH`.

Client sends:

```http
PATCH /api/articles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json

{"title":"Change title"}
```

Server can return:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PUT
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Method Not Allowed",
  "status": 405,
  "detail": "This resource does not support PATCH."
}
```

**`Allow` is mandatory:** when generating `405`, the origin server **MUST** generate an `Allow` header listing the methods **currently supported by the target resource**. In the example, `GET, HEAD, PUT` is just the assumed list supported by this endpoint; never arbitrarily add `DELETE` or `OPTIONS` if the system does not support them on that resource.

### Distinguishing `Allow` from `Access-Control-Allow-Methods`

| Header | Context Where It Appears | Meaning |
|---|---|---|
| **`Allow`** | Specifically required in `405`; may also appear on other responses | List of HTTP methods **currently supported by the target resource** |
| **`Access-Control-Allow-Methods`** | **CORS preflight** response when CORS applies | Methods the browser is permitted to send **in the declared CORS context** |
| **`Access-Control-Allow-Headers`** | CORS preflight response | Request headers allowed in the CORS context |

`Allow` does not itself grant permissions to callers; `Access-Control-Allow-Methods` also **does not replace server-side authorization**. In an admin API, `DELETE` appearing in `Allow` does not mean a read-only account may execute `DELETE`. If a method is supported yet the caller lacks permission, `403` (or `404` to conceal) fits better than `405`.

### `405` vs. `501 Not Implemented`

```text
Resource /api/articles/42:
  GET         -> supported
  PUT         -> supported
  PATCH       -> server understands method, yet this resource does not support it -> 405

An HTTP method the server does not recognize / lacks required implementation for:
  WEIRD_METHOD -> server does not support this method at implementation level -> 501
```

**`405`:** The method is recognized by the origin server yet **unsupported by the target resource**.  
**`501 Not Implemented`:** The server does not support the functionality required to fulfill the request, such as when it **does not recognize** the HTTP method and cannot support it for any resource.

Do not use `501` every time `PATCH` is disallowed on a specific route if the server already knows `PATCH` and supports it on other routes.

### A Resource's Supported Methods Can Change

The `Allow` header describes the **current set of supported methods**, which can change with configuration and resource state. For example, a locked record may disallow replacement while an open one permits `PUT`. If the true problem is a **current state conflict** rather than an unsupported method, `409 Conflict` may describe it more clearly, depending on API semantics.

Never use `405` as a vague stand-in for **every permission error** or **every business state**. Pick the status based on the refusal reason determined by the server.

## 4. `410 Gone`: Resource No Longer Available and Likely Permanent

`410` indicates that the target resource is **no longer available at the origin server** and that this condition is **likely to be permanent**. If the server does not know or lacks a mechanism to confirm permanence, `404` is usually more appropriate.

### Example: Old Documentation Permanently Withdrawn

Suppose `/docs/api-v0` used to host docs for a retired API version, and administrators **intentionally retired the docs** with no equivalent replacement URL.

Client:

```http
GET /docs/api-v0 HTTP/1.1
Host: docs.example.test
Accept: text/html

```

Server:

```http
HTTP/1.1 410 Gone
Content-Type: text/html; charset=utf-8
Cache-Control: public, max-age=3600

<!doctype html>
<html lang="en">
  <body>
    <h1>This documentation is no longer available</h1>
    <p>API version v0 has been retired.</p>
    <a href="/docs">View current documentation index</a>
  </body>
</html>
```

A `410` response may contain an **explanatory body** pointing to current documentation, yet **it does not perform an HTTP redirect**. HTML links in the body are merely guidance for human readers; clients follow HTTP redirects automatically only on appropriate `3xx` statuses with `Location`, not on `410`.

### Does `410` Mean "Never Recoverable"?

Not an absolute guarantee. HTTP describes it as **likely to be permanent**, without guaranteeing the URI can never be reused. However, because clients and caches can treat it as a long-term removal notice, **only return `410` when the server has reliable knowledge** that the resource was retired by policy.

An application may store a **tombstone** — a record noting that a resource previously existed and was deleted or retired. A tombstone is an application implementation concept, **not a mandatory HTTP requirement**.

### Example Tombstone in an API

```http
GET /api/reports/old-77 HTTP/1.1
Host: api.example.test
Accept: application/problem+json

```

```http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/report-retired",
  "title": "Report no longer available",
  "status": 410,
  "detail": "This report has been retired and is no longer available."
}
```

The `type` and `detail` fields follow the illustrative API contract, not mandatory `410` fields. If the fact that "a report used to exist" is sensitive, **check permissions before exposing `410`**; otherwise, attackers could exploit `404`/`410` differences to probe resource history.

### `410` vs. `404` and `503`

- **`404`:** Current representation not found or unwilling to disclose; **makes no claim about how long the condition lasts**.
- **`410`:** Server knows the resource is **no longer available and likely permanently retired**.
- **`503 Service Unavailable`:** Service cannot currently handle the request due to overload, maintenance, or another temporary condition; **not an announcement that the resource was retired**.

Do not use `410` simply because the system hit a database blip for a few minutes or is rolling out a deployment.

## 5. Decision Table: `404`, `405`, `410`, and Nearby Codes

| Scenario | Code to Consider | Reason |
|---|---|---|
| `GET /articles/999`, no article with that ID | **`404 Not Found`** | No current representation found |
| `PATCH /articles/42`, route has resource yet does not support `PATCH` | **`405 Method Not Allowed`** | Method not supported by target resource; **send `Allow`** |
| `GET /articles/old-77`, known to be permanently retired | **`410 Gone`** | Resource unavailable and condition likely permanent |
| `GET /articles/42`, unauthorized user and server wants to conceal resource | **`404`** may be used | Avoid disclosing existence of the resource |
| `DELETE /articles/42`, method supported yet user lacks permission | **`403 Forbidden`** or `404` per policy | This is **authorization**, not merely an unsupported method |
| `GET /old-guide`, doc permanently moved to a new URL | **`301` or `308`** if permanent move | There is a new address to direct the client to |
| Request uses a method unrecognized/unsupported at server implementation level | **`501 Not Implemented`** | Distinct from a known method unsupported on one route |
| Endpoint exists yet JSON body has broken syntax | **`400 Bad Request`** | Malformed request, not a missing resource |
| Endpoint has resource yet cannot satisfy `Accept` per policy | **`406 Not Acceptable`** may fit | Response representation negotiation error |
| Endpoint supports method yet body has unsupported media type | **`415 Unsupported Media Type`** | Inbound content format error |
| Endpoint recognizes resource yet conflicts with current state | **`409 Conflict`** may fit | Reflects data/state conflict |

### Conceptual Selection Flowchart

```mermaid
flowchart TD
    A[Receive HTTP request] --> B{Can/may server disclose resource?}
    B -->|Unwilling to disclose| C[404 Not Found per policy]
    B -->|Yes| D{Current representation found?}
    D -->|No| E{Known to be permanently retired?}
    E -->|Yes| F[410 Gone]
    E -->|No| C
    D -->|Yes| G{Is method supported for this resource?}
    G -->|No| H[405 + Allow]
    G -->|Yes| I[Evaluate auth, permissions, preconditions, and content]
```

This diagram merely helps **distinguish semantics**, without prescribing that servers must evaluate authorization, existence, and methods in this exact order. A gateway can reject early, or an API can check permissions before confirming resource existence to reduce information leakage.

## 6. Analyzing by HTTP Method: One URI, Multiple Outcomes

Suppose an article-management app exposes URI `/api/articles/42`:

| Request | System State | Illustrative Outcome |
|---|---|---|
| `GET /api/articles/42` | Article exists and client can view it | **`200 OK`** with JSON |
| `HEAD /api/articles/42` | Metadata retrieval supported; no body sent | **`200 OK`** with headers, **no body** |
| `PATCH /api/articles/42` | Resource does not support `PATCH` | **`405 Method Not Allowed`** with `Allow` |
| `PUT /api/articles/42` | Method supported, client authorized, update succeeds | **`200`** or **`204`** depending on body |
| `DELETE /api/articles/42` | Deletion succeeds, no response body needed | **`204 No Content`** |
| `GET /api/articles/42` after deletion | Resource gone and server does not know/confirm permanence | **`404 Not Found`** |
| `GET /api/articles/42` after deletion | Server knows resource was permanently deleted and may disclose it | **`410 Gone`** may fit |

### Successful `DELETE` First, `GET` `404`/`410` Later

In an API, the following sequence can be completely valid:

```http
DELETE /api/articles/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>

```

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Afterward:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>

```

```http
HTTP/1.1 410 Gone
Cache-Control: no-store
Content-Length: 0

```

The `204` response says **deletion finished and sends no body**; the subsequent `GET`'s `410` says **the resource is permanently no longer available**. If the server does not keep tombstones, it can return `404`. Both choices should be clearly stated in the API contract.

### Repeated `DELETE` and Idempotency

HTTP `DELETE` is **idempotent** regarding its intended effect when applying the same request multiple times. That does **not** mean responses to consecutive `DELETE` calls must have the **same status code**:

```text
Call 1: DELETE /api/articles/42  → 204 No Content
Call 2: DELETE /api/articles/42  → 404 Not Found or 410 Gone
```

Because the end state remains "the resource is gone," the intended state effect is equivalent even though the status codes differ. An API can also choose to return `204` on repeated deletions per its contract if appropriate. Never use a `404` on a repeated `DELETE` to conclude the first call failed.

### `HEAD` with Error Codes

`HEAD` requires a response with **no body**, even when status is `200`, `404`, `405`, or `410`. Example:

```http
HEAD /api/articles/999 HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 404 Not Found
Cache-Control: no-store

```

The client checks status/headers without parsing a JSON body on `HEAD`. This is a rule of the method, not because `404` always lacks a body: **`GET` receiving `404` can have an explanatory body**.

## 7. `405`, `OPTIONS`, and CORS Preflight: Avoiding Confusion Between Policy Layers

Web applications commonly hit errors when browsers send a **CORS preflight**:

```http
OPTIONS /api/articles/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type, authorization

```

Preflight asks the server **whether the browser may send a cross-origin request with that method/headers**. If the server returns `405` to `OPTIONS` or omits proper CORS headers, the browser can **block the main request**. JavaScript will typically see only a CORS error rather than a `Response` carrying the status of the unsent `PATCH` request.

Do not confuse:

- **`405 Method Not Allowed`**: The actual HTTP method is unsupported by the target resource. `Allow` lists supported methods.
- **CORS preflight failure**: The browser is disallowed from proceeding with the cross-origin request per CORS policy; possibly because the server lacks `Access-Control-Allow-Origin` or `Access-Control-Allow-Methods`, not necessarily because the app lacks `PATCH`.
- **`403 Forbidden`**: Server understands the request yet refuses due to permissions/policy, which can happen even when the method appears in `Allow`.

**CORS does not grant business permissions.** A server can allow browsers to send `DELETE` from an origin via `Access-Control-Allow-Methods` while still authenticating and authorizing the actual `DELETE` request.

### Does `Allow` Replace API Documentation?

No. `Allow` informs the client which methods the target resource supports; the client still needs to know **request body/media type, required permissions, business preconditions, and response schemas**. Seeing `Allow: GET, HEAD, PUT` in `405` does not mean `PUT` will succeed for every user and payload.

## 8. `404` and `410` vs. Redirects: Deleted or Moved?

A resource missing from an old URI may have been **retired** or **moved to a new URI**. Those two situations convey different messages to clients:

| What Does the Server Know? | Response to Consider |
|---|---|
| Not found at this URL, duration unknown | **`404 Not Found`** |
| Retired and unavailable long-term | **`410 Gone`** |
| Has a permanent new address for the same resource | **`301 Moved Permanently`** or **`308 Permanent Redirect`**, depending on method-preservation needs |
| Has a temporary new address | **`302 Found`** or **`307 Temporary Redirect`**, depending on method-preservation needs |
| Server wants to direct the client to another result resource to view | **`303 See Other`** in appropriate contexts |

Suppose an old guide `/guides/http-v1` moved to `/guides/http`:

```http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
Content-Length: 0

```

The server **does not need to return `410`** if a sensible replacement resource exists and it wants clients directed there. Conversely, avoid redirecting everything to the homepage merely to dodge `404`/`410` when no equivalent replacement exists; doing so confuses clients about whether the original resource actually exists.

### `Location` Is Not the Only Signal to Check

`Location` typically accompanies `3xx` redirects, though it also appears on `201 Created` to point to a new resource. **`404` and `410` can include helpful links inside their body**, yet clients will not automatically navigate just because a URL appears in the body.

If a server emits **`410` with `Location`**, do not assume HTTP clients will automatically redirect: `410` carries no auto-redirect semantics. To move clients to another URI, pick an appropriate `3xx` code.

## 9. Caching: Why `404`, `405`, and `410` Can Be Remembered

An important practical point: **`404`, `405`, and `410` all belong to the set of codes cacheable via HTTP *heuristic freshness*** when the method, caching rules, and applicable directives permit. That means a "not found" or "not allowed" response **can reside in a cache**, even if you never explicitly configured `max-age`.

Do not assume that **no `4xx` response is ever cached**. Nor should you assume **every `404`/`405`/`410` response is always stored**: storage and reuse still depend on request method, headers, authentication, intermediary caches, and deployment policy.

### Example: Newly Created Resource Yet Client Still Sees Stale `404`

Suppose at 10:00 a client sends:

```http
GET /api/articles/999 HTTP/1.1
Host: api.example.test

```

The server returns `404`. Then at 10:01, another process **creates article ID 999**. If the `404` response was cached and remains fresh per policy, the client may keep receiving "Not Found" **from cache** without reaching the origin.

System-level solutions: emit suitable caching headers, ensure write operations invalidate related caches per rules, proactively revalidate, or avoid caching volatile state responses. Never treat a cached `404` as proof that the database currently lacks the resource.

### Configuration Guidance by Purpose

| Response Type | Cache Directive to Consider | Reason |
|---|---|---|
| `404` for personal resources or IDs that might be created soon | `Cache-Control: no-store` or short explicit freshness | Reduces risk of stale errors or information leaks |
| `405` on APIs whose supported methods change frequently | `Cache-Control: no-store` or controlled freshness | Prevents serving outdated `Allow` lists |
| `410` for public docs permanently retired | `Cache-Control: public, max-age=...` when suitable | Reduces repeat traffic to retired URIs |
| Permission/token-dependent responses | Evaluate `private`, `no-store`, and shared-cache rules for `Authorization` | Prevents serving one user's response to another |

`Cache-Control: no-cache` **is not the same as** `no-store`: `no-cache` allows storage yet requires validation before reuse, whereas `no-store` restricts storage per HTTP rules. `private` blocks shared caches from storing the response while permitting private caches. Always account for data sensitivity and application policy.

### Role of `Vary` and Content Negotiation

If a `404` or `410` error body supports multiple languages, the server can send:

```http
HTTP/1.1 404 Not Found
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language
Cache-Control: public, max-age=60

<h1>Không tìm thấy nội dung</h1>
```

`Vary` helps caches distinguish representations by request headers such as `Accept-Language`. It **does not replace** authorization, nor does it make an error response containing sensitive data safe for shared caches.

## 10. Bodies and Problem Details: Clear Errors Without Data Leaks

`404`, `405`, and `410` **can carry explanatory response bodies**. An API can use **RFC 9457 Problem Details**, media type **`application/problem+json`**, to provide a stable error shape for clients.

### `404` Example with Problem Details

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/resource-not-found",
  "title": "Resource not found",
  "status": 404,
  "detail": "Resource not found at the requested URI."
}
```

### `405` Example with `Allow` and Problem Details

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/method-not-allowed",
  "title": "Method Not Allowed",
  "status": 405,
  "detail": "This resource only supports GET and HEAD."
}
```

### `410` Example with Problem Details

```http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/resource-retired",
  "title": "Resource retired",
  "status": 410,
  "detail": "This resource has been permanently retired."
}
```

`type`, `title`, `status`, and `detail` illustrate the Problem Details layout. Example `type` URIs are illustrative, not live endpoints. **Not every API is required to use this format**; what matters is a consistent client–server contract.

### How Much Should Error Bodies Say?

- For non-sensitive `404`: may describe the resource kind and suggest checking path/ID.
- For `405`: state the unsupported method; **`Allow` remains mandatory** even when methods are also listed in the body.
- For `410`: may explain retirement reason, sunset date, or replacement docs **if safe to disclose**.
- For private resources: avoid leaking owner IDs, resource states, or internal paths via bodies, headers, or timing.

Never return **`200 OK`** with body `{"error":"not found"}` when the request actually failed: HTTP clients, caches, and monitoring treat `200` as success. The true status code must live on the **HTTP response**, not solely inside JSON.

## 11. Observing `404`/`405`/`410` Across Multi-Tier Systems

A real request may traverse **browser → CDN → reverse proxy → API gateway → application → database**. Each tier can affect the response:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / CDN
    participant A as API
    C->>G: PATCH /api/articles/42
    G->>A: Forward request
    A-->>G: 405 Method Not Allowed + Allow
    G-->>C: 405 Method Not Allowed + Allow
    Note over C,G: If proxy emits an error itself, the request may not reach the API
```

Cases to distinguish:

1. **Reverse proxy lacks a route** for the URL: it may immediately return `404`, even if the backend app exposes that endpoint when called directly.
2. **API gateway matches the route yet blocks the method**: it may return `405`, and must obey the `Allow` rule if emitting `405`.
3. **Application knows the resource was retired**: it may return `410`, while an upstream cache/CDN might still hold another status.
4. **Resource exists yet caller lacks permission**: security middleware may deliberately return `404` before routing/handlers disclose more information.

If different tiers emit the same code with different bodies, inspect **correlation IDs/request IDs**, response headers, access logs, and routing rules. `404` is not automatically a database miss; `405` does not automatically come from an application controller.

### URL, Method, and Connection Must Be Read Correctly

In HTTP/1.1:

```http
PATCH /api/articles/42 HTTP/1.1
Host: api.example.test

```

`PATCH` is the method, `/api/articles/42` is the request target, and `Host` helps identify the origin. In HTTP/2/3, those live in `:method`, `:scheme`, `:authority`, and `:path` pseudo-headers; status lives in `:status`. Wire framing differs, yet distinguishing `404`, `405`, and `410` still rests on HTTP Semantics.

If a request hits DNS, TLS, timeout, or stream/connection resets **before receiving a response**, there may be **no HTTP status code at all**. Never label those failures `404`, `405`, or `410`. If a client auto-follows redirects, the final status can be one of these three even if the initial URL returned `301`/`302`; inspect the entire request chain.

## 12. JavaScript Client: Separating the Three Cases Before Reading Body

In browsers, `fetch()` normally **does not reject its Promise just because the server returns HTTP `4xx` or `5xx`**. Clients must check `response.status` or `response.ok`.

```js
async function getArticle(articleId) {
  const path = '/api/articles/' + encodeURIComponent(articleId);

  let response;
  try {
    response = await fetch(path, {
      method: 'GET',
      headers: { Accept: 'application/problem+json, application/json' },
      cache: 'no-store'
    });
  } catch (error) {
    // May be a network, TLS, CORS, or aborted-request error.
    throw new Error('Did not receive an HTTP response: ' + error.message);
  }

  if (response.status === 404) {
    return { kind: 'not_found_or_hidden' };
  }

  if (response.status === 405) {
    // Rare on standard GET if endpoint supports reading.
    // Read Allow if browser grants access to that header.
    const allowedMethods = response.headers.get('Allow');
    return { kind: 'method_not_allowed', allowedMethods };
  }

  if (response.status === 410) {
    return { kind: 'gone' };
  }

  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }

  const type = response.headers.get('Content-Type') || '';
  if (!type.includes('application/json')) {
    throw new Error('Successful response lacks expected JSON');
  }

  return { kind: 'success', article: await response.json() };
}
```

Key notes on this snippet:

- `404` can mean the resource was **not found or concealed**, so `not_found_or_hidden` avoids over-assuming.
- `405` indicates the current method is unsupported. **Never automatically switch `POST` to `GET`** just because `Allow` lists `GET`: the two methods have completely different semantics.
- `410` states the resource is permanently unavailable per the server; the app can hide old links, display a deprecation notice, or look up replacements via a separate contract.
- For **cross-origin responses**, JavaScript may need the server to set **`Access-Control-Expose-Headers: Allow`** to read `Allow`; browsers expose only a restricted set of headers by default.
- The snippet deliberately avoids calling `response.json()` unconditionally on errors because `404`, `405`, and `410` bodies **may be empty or non-JSON**.

### Cannot Infer Status from a Rejected `fetch()`

A rejected Promise may reflect network/CORS issues and does not prove the server returned `404`. If a valid HTTP response arrived yet CORS blocks JavaScript from reading it, the Network tab may show the wire status while code only sees an access error. Keep **actual HTTP status**, **effective response**, and **transport/browser policy errors** distinct.

## 13. Java `HttpClient` Example: Status and `Allow`

With Java 11+ `java.net.http.HttpClient`, you can accurately inspect `405` and read supported methods:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class MethodStatusExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/articles/42"))
            .header("Content-Type", "application/merge-patch+json")
            .method("PATCH", HttpRequest.BodyPublishers.ofString(
                "{\"title\":\"Change title\"}"))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        switch (response.statusCode()) {
            case 404:
                System.out.println("Not found or concealed");
                break;
            case 405:
                System.out.println("Method not supported");
                System.out.println("Allow: "
                    + response.headers().firstValue("Allow").orElse(""));
                break;
            case 410:
                System.out.println("Resource permanently retired");
                break;
            default:
                System.out.println("HTTP " + response.statusCode());
        }
    }
}
```

This example only **reads the status** without switching methods to retry. When using `HttpClient` in production, configure **timeouts, credentials, redirect policies, and sensitive-data protections**. If a request throws `IOException`/timeout before receiving an `HttpResponse`, that is not a readable `404`/`405`/`410` response like in this sample.

## 14. Practice with `curl` and Developer Tools

`example.test` URLs are **illustrative addresses** only. Use permitted test endpoints; exact responses depend on routes, permissions, and server configuration.

```bash
# Check a nonexistent article.
curl -i -H 'Accept: application/problem+json' \
  https://api.example.test/api/articles/999

# Try a method the resource may not support.
# Check both status 405 and the Allow header, if present.
curl -i -X PATCH \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"title":"Change title"}' \
  https://api.example.test/api/articles/42

# Check whether an old doc is retired or redirected.
curl -i https://docs.example.test/docs/api-v0

# View full request/response details and connection path.
curl -v https://api.example.test/api/articles/999

# View only response headers using HEAD: no body.
curl -I https://api.example.test/api/articles/999
```

Regarding `curl`:

- `-i` prints the status line, response headers, and body.
- `-v` prints fuller send/receive details; **avoid exposing credentials and cookies in shared logs**.
- `-I` sends `HEAD`, not `GET`: a `404` status on `HEAD` is valid yet carries no body.
- If using `-L`/`--location` to auto-follow redirects, the final status you see may be `404` or `410` from the **target URL**, not the original URL. To understand the full history, inspect the **entire redirect chain**.

In **Developer Tools → Network**, check:

| Observation | What to Verify |
|---|---|
| **Request URL** | Is there a wrong base path, API prefix, version, ID, slash, or encoding? |
| **Request Method** | Does the URL support the current method? |
| **Status** | `404`, `405`, or `410`? Were there prior redirects? |
| **Response Headers** | Does `405` include `Allow`? Are `Cache-Control` and `Vary` present? |
| **Response Body** | Is the error structured? Does it leak sensitive data? |
| **Cache/Service Worker** | Was the status served from cache, CDN, or a service worker rather than origin? |
| **CORS/Connection** | Was it blocked at preflight, TLS, or a proxy before reaching the application? |

### Special Case: SPA Fallback Returning `200` for Wrong API URLs

Some web servers configure a **Single Page Application (SPA) fallback** that serves `index.html` for any unmatched path. If this rule accidentally covers `/api/...`, a request like `GET /api/articles/999` might receive:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html><html><body><div id="app"></div></body></html>
```

An API client expecting JSON will throw a parse error, even though the HTTP status is `200`. This is a **routing/content-type bug**, not proof that article `999` exists. When building systems, **isolate API routes from SPA fallbacks** so APIs return semantically accurate error codes.

## 15. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "`404` always means the resource never existed." | `404` does not state permanence/history; servers can also **conceal** resources. |
| "`404` means all future attempts will fail." | Resources may be created or restored; `404` makes no permanent promise. |
| "An empty `GET /items?tag=x` list must return `404`." | **`200 OK` with `[]`** is usually better if the endpoint/query works. |
| "`405` means any forbidden request." | `405` says the **method is unsupported by the resource**; missing permission is usually `403`. |
| "`405` doesn't need `Allow` if the body lists methods." | `405` from an origin server **must include the `Allow` header**. |
| "Seeing `Allow: DELETE` means this user has permission to delete." | `Allow` says the method is **supported by the resource**, not authorized for the caller. |
| "`405` and `501` are identical." | `405` is a recognized method inapplicable to the resource; `501` means the server lacks required functionality. |
| "`410` is a temporary server error." | `410` states the resource is unavailable and the state is **likely permanent**. |
| "`410` strictly guarantees the resource can never return." | The spec only says **likely permanent**, not an absolute eternal guarantee. |
| "`410` automatically redirects to the new URL." | `410` is **not a redirect**; to move URIs, use an appropriate `3xx` code. |
| "A second `DELETE` returning `404` means DELETE is not idempotent." | Idempotency examines **intended effect**, not whether repeated responses return identical statuses. |
| "`404`, `405`, and `410` are never cached because they are `4xx`." | These three codes **can be cached heuristically** when caching conditions permit. |
| "If `fetch()` rejects, the server must have returned `404`." | DNS/TLS/CORS failures can prevent **receiving a readable HTTP response**. |
| "Just hiding a UI button stops anyone from calling a forbidden URL." | Authorization must be **enforced server-side for every request**. |

## 16. Practice Scenarios

**Scenario 1 — Missing record.** `GET /api/products/123456` is validly routed, yet the database has no such product. Pick `404`, `405`, or `410`?

**Explanation:** Usually **`404 Not Found`**. There is insufficient evidence that the product was permanently retired; method `GET` is not the problem.

**Scenario 2 — Wrong method.** Endpoint `/api/products/42` supports `GET` and `HEAD` yet not `PUT`. The client sends `PUT`. Which code fits, and omitting which header would be non-compliant?

**Explanation:** **`405 Method Not Allowed`** with **`Allow: GET, HEAD`**. Omitting `Allow` in an origin-generated `405` violates a mandatory requirement.

**Scenario 3 — Retired document.** A documentation URL used to work, and admins know it was permanently retired with no replacement. Pick `404` or `410`?

**Explanation:** **`410 Gone`** clearly communicates the likely permanent state. `404` avoids confirming whether the resource ever existed.

**Scenario 4 — Relocated URL.** `GET /docs/old` permanently moved to `/docs/new`. The server wants clients to visit the new address. Choose `410` or `301`/`308`?

**Explanation:** A **permanent redirect `301` or `308`** fits better when a replacement URI exists. When method/body must be preserved, `308` gives the stricter guarantee.

**Scenario 5 — Cross-tenant user.** A Beta user requests Alpha's private doc. The server wants to avoid disclosing whether the doc exists. Can `404` be used even though the doc exists?

**Explanation:** **Yes.** HTTP permits concealing forbidden resources with `404`. Yet the server must still enforce permissions and prevent leaks via body, headers, or other endpoints.

**Scenario 6 — Second `DELETE`.** The first `DELETE /items/42` returns `204`. The second identical request returns `404`. Does that violate idempotency?

**Explanation:** **No.** The resulting state remains that the resource is gone. Idempotency does not require identical status codes across retries.

**Scenario 7 — Cache returning stale error.** Client previously received `404` for ID `700`, and later resource `700` was created. Why might the client still see `404`?

**Explanation:** The `404` response may have been **cached** and remain within its freshness lifetime. Check `Cache-Control`, caches/CDNs, and invalidation/revalidation mechanisms.

**Scenario 8 — CORS preflight.** Browser sends `OPTIONS` before `PATCH` and gets `405`. Will JavaScript definitely receive `response.status === 405` for the `PATCH` request?

**Explanation:** **No.** Preflight failure can prevent the browser from **sending `PATCH` at all**. JavaScript may see only a CORS error. Identify which request actually received `405`.

**Scenario 9 — Server does not recognize method.** Client sends a method the server does not recognize and the server lacks the required functionality. Pick `405` or `501`?

**Explanation:** **`501 Not Implemented`** generally fits methods unrecognized/unsupported functionally; `405` is for known methods unsupported on the target resource.

**Scenario 10 — Conditional GET on a retired resource.** Client previously cached a page and sends `If-None-Match`. Server knows the page is permanently retired. Should it always return `304 Not Modified`?

**Explanation:** **No.** `304` validates a still-eligible representation under conditions; if the resource was retired and has no current representation to reuse, `410` can be the right response. Do not use `304` to mask resource retirement.

**Scenario 11 — `405` with invalid JSON.** Client sends `PATCH` to a resource not supporting `PATCH`, along with malformed JSON. Server returns `405`. Does that prove the JSON is valid?

**Explanation:** **No.** The server can reject by method before parsing the body. The status reflects the reason the request was rejected under the server's pipeline.

**Scenario 12 — HTTP/2 stream reset.** Client sends `GET`, and the connection resets before response headers arrive. Can we conclude `404`?

**Explanation:** **No.** No HTTP status may have been received; investigate stream/connection failures, proxies, and whether the request was processed.

## 17. Checklist for Debugging `404`, `405`, `410`

When seeing one of these three codes, trace from **request → resource → response → cache/transport**:

1. **Right URL?** Check scheme/host, base path, API version, ID, path parameters, query, and redirect chain.
2. **Right method?** Read `GET`/`POST`/`PUT`/`PATCH`/`DELETE`/`HEAD`/`OPTIONS`; do not guess from the URL.
3. **If `405`, is `Allow` present?** Does the current list match the resource and server configuration?
4. **If `404`, could it be hiding a resource?** Check authentication/authorization policies, tenant, and ownership; do not prove nonexistence from the error body alone.
5. **If `410`, does the server truly know permanence?** If it is a temporary outage, pick a fitting code; if moved, consider a redirect.
6. **Is a cache involved?** Check `Cache-Control`, `Vary`, browser/CDN caches, and stale stored responses.
7. **Which tier emitted the response?** Application, reverse proxy, CDN, service worker, or gateway?
8. **Are body/metadata helpful?** Check Problem Details and headers without exposing sensitive data.
9. **Was a real HTTP response received?** Separate HTTP status from DNS, TLS, TCP, or CORS errors.
10. **What should the client do next?** For `404`, fix URI/permissions or wait for creation per contract; for `405`, use a valid method; for `410`, drop the old URL or look up a replacement via clear policy.

**Conclusion:** `404` says **no current representation found/disclosed**; `405` says **HTTP method unsupported on target resource** and **must include `Allow`**; `410` says **resource unavailable, likely permanently**. Understanding these three statuses keeps client–server behavior consistent, prevents wrong permission guesses, avoids futile retries, and informs sound caching/redirect design.

### References

- [RFC 9110 — `404 Not Found`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.5): no current representation found or unwilling to disclose existence; makes no temporary/permanent claim.
- [RFC 9110 — `405 Method Not Allowed`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.6) and [`Allow`](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.1): method unsupported on target resource and mandatory `Allow` header.
- [RFC 9110 — `410 Gone`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.11): resource unavailable and condition likely permanent.
- [RFC 9110 — `403 Forbidden`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.4), [`501 Not Implemented`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.2), and [HTTP Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9): semantics to distinguish.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): storage, reuse, freshness, and cache validation for responses, including HTTP errors.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): structured error format `application/problem+json`.
