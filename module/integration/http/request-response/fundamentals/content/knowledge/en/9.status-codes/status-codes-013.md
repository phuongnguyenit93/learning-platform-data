# 500, 501, 502, 503, and 504: Server, Intermediary, and Upstream Errors

In the HTTP request–response journey, a request may be properly constructed by the client, target the right URL, use the right method, and carry a valid body, yet the server still **fails to complete it**. Such cases are generally described by class **`5xx Server Error`**. The five key codes to distinguish are **`500 Internal Server Error`**, **`501 Not Implemented`**, **`502 Bad Gateway`**, **`503 Service Unavailable`**, and **`504 Gateway Timeout`**.

All five belong to `5xx`, yet they **do not say the same thing**. `500` is a generic server processing failure where no more specific description fits. `501` states the server lacks the functionality required. `502` and `504` typically involve a **gateway/proxy communicating with an upstream**: one received an invalid response, while the other did not receive a timely response. `503` conveys that the service is **temporarily unable to handle requests**, typically due to overload or maintenance.

This lesson sits in the **Status Codes** chapter of the **HTTP request–response fundamentals** module. To diagnose accurately, examine the full journey from **URL, HTTP method, status code, headers, body, protocol version, and connection** through intermediary layers and downstream dependencies. Most importantly, separate **an HTTP response with status `5xx`** from **DNS, TLS, TCP, or timeout errors where the client never received a response**.

> **Remember:** `500`: *server hit an internal error*. `501`: *server lacks required functionality*. `502`: *gateway received an invalid upstream response*. `503`: *service unavailable, typically temporary*. `504`: *gateway did not receive a timely upstream response*.

## 1. Comparison Table of the Five `5xx` Codes

| Code | Standard Name | Semantic Core | Component Typically Emitting | What Client Should Do First |
|---|---|---|---|---|
| **`500`** | Internal Server Error | Server encountered an unexpected condition preventing completion | Application or server processing layer | Log error; retry only with strict control when justified |
| **`501`** | Not Implemented | Server lacks functionality required to fulfill request | Origin server, sometimes intermediary | Check method/feature support; do not retry unchanged endlessly |
| **`502`** | Bad Gateway | Gateway/proxy received an **invalid response** from upstream while trying to fulfill request | Gateway, reverse proxy, load balancer | Check upstream, connectivity, and safe retries |
| **`503`** | Service Unavailable | Server **currently unable to handle** request, typically temporary overload/maintenance | Origin or gateway | Read `Retry-After`, shed load, wait with bounds |
| **`504`** | Gateway Timeout | Gateway/proxy **did not receive a timely response** from a required upstream | Gateway, reverse proxy, load balancer | Inspect per-hop timeouts; do not assume business work cancelled |

These codes only tell you **the reason reported by the component that emitted the status**. They do not prove whether the request reached the database, whether side effects occurred, that a retry will succeed, or which microservice broke without logs/traces.

### How Many Layers Can One Request Traverse?

```text
Browser / mobile / Java client
          |
          v
      CDN / WAF
          |
          v
  API Gateway / Reverse Proxy
          |
          v
       API server
          |
     +----+----+
     |         |
     v         v
  Database   Payment / Search / External API
```

A `5xx` response can originate at **any eligible HTTP tier** in the chain. If the gateway receives a valid `500` from the API server, it can **forward that `500`** to the client. Conversely, if the gateway gets no valid response from the API, it can generate `502` or `504` itself. Always ask: **"Which component generated this status code?"**

## 2. Recognizing an Actual HTTP Response

Suppose a client requests a list of reports:

```http
GET /api/reports HTTP/1.1
Host: api.example.test
Accept: application/json

```

The server can respond:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "detail": "Unable to process the request at this time."
}
```

`HTTP/1.1 500 Internal Server Error` is the HTTP/1.1 **status line**. In this illustrative example, the response uses `Connection: close`, so the body is delimited by closing the connection; real servers usually emit `Content-Length` or another valid framing. `Content-Type: application/problem+json` declares body format, while `Cache-Control: no-store` states the no-storage policy.

In **HTTP/2** and **HTTP/3**, there is no plain-text `HTTP/1.1 500 ...` status line on the wire. The code travels in the **`:status`** pseudo-header:

```text
:status: 500
content-type: application/problem+json
cache-control: no-store
```

HTTP/2/3 examples here only illustrate header values; actual framing uses frames/streams. **Never copy HTTP/1.1's `Connection: close` into HTTP/2/3**, as connection-specific headers are prohibited in those versions.

### Errors Without an HTTP Status

If the TLS handshake fails before sending the request, or the client times out before reading response headers, tools report a **network exception**. That case is **not automatically `500`, `502`, or `504`**. Only record a status code when a component actually generates an HTTP response and the client/observer receives it.

## 3. `500 Internal Server Error`: Unexpected Condition During Processing

Under RFC 9110, `500` indicates the server encountered **an unexpected condition that prevented it from fulfilling the request**. This is the catch-all choice when the server knows the request arrived yet no more specific `5xx` code accurately describes the situation.

Common application-level causes:

- Unhandled exception in a controller, middleware, or business logic.
- Bug putting the program into an invalid state.
- Internal failure while building a response or serializing data.
- Downstream dependency integration failure mapped by the app as a generic internal error.
- Missing or inconsistent runtime configuration breaking an existing feature.

This list provides **implementation examples**, not guarantees implied by `500`. **`500` does not mean the server "crashed"**, does not guarantee the database failed, and does not itself identify a specific stack trace.

### Example: Report Handler Throws an Exception

```http
POST /api/reports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/problem+json

{"from":"2026-11-01","to":"2026-11-28"}
```

The application hits an unexpected error and returns:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "detail": "The request could not be completed at this time.",
  "requestId": "req-7b2c"
}
```

`requestId` is an **API-chosen extension field**, not required by HTTP or RFC 9457. It lets support and operations correlate internal logs **without exposing stack traces, SQL, file paths, credentials, or sensitive info** to the client.

### When Should `500` Not Be Used?

| Problematic Request / Component | Better-Fitting Code |
|---|---|
| Request JSON has invalid syntax | `400 Bad Request` may fit |
| Client lacks valid credentials | `401 Unauthorized` with `WWW-Authenticate` |
| Client lacks permission | `403 Forbidden` |
| Resource not found | `404 Not Found` |
| Request body too large | `413 Content Too Large` |
| Request media type unsupported | `415 Unsupported Media Type` |
| Server intentionally refusing temporarily due to maintenance/overload | `503 Service Unavailable` |
| Gateway did not get a timely upstream reply | `504 Gateway Timeout` |

Do not use `500` as a "catch-all bucket" for every error just because the app skipped classification branches. In API design, accurate statuses tell clients whether to fix the request, re-authenticate, wait, or escalate an incident.

### `500` May Occur After Side Effects Already Ran

Suppose an order-creation handler executes:

```text
POST /orders
  1. Write order to database successfully
  2. Send confirmation email
  3. Serialize JSON response
  4. Step 3 throws exception -> returns 500
```

**A client receiving `500` cannot conclude the order was not created.** Especially with `POST`, retrying immediately risks creating duplicate records. The API contract should offer an **idempotency key**, transaction ID, or status lookup endpoint when needed.

## 4. `501 Not Implemented`: Required Functionality Unsupported

`501` means the server **does not support the functionality required to fulfill the request**. RFC 9110 highlights a prime case: the server **does not recognize the HTTP method** in the request and cannot support it for any resource.

### Example: HTTP Method Unsupported by the Server

```http
CUSTOMSYNC /api/documents/42 HTTP/1.1
Host: api.example.test

```

If the server does not recognize `CUSTOMSYNC` as a supported method, it can return:

```http
HTTP/1.1 501 Not Implemented
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{"title":"Method not implemented","status":501}
```

`CUSTOMSYNC` is a fictional method used only for illustration, **not a standard HTTP method**. In practice, a server may reject a request differently if method syntax or framing is invalid; the `501` scenario here assumes a syntactically valid method token whose functionality the server lacks.

### `501` vs. `405 Method Not Allowed`

This is an easy pair to confuse:

| Case | Typically Suitable Code | Why? |
|---|---|---|
| Server knows `PATCH`, yet `/api/reports/42` only permits `GET` | **`405 Method Not Allowed`** | Method is known, yet **unsupported by the target resource** |
| Server does not know/implement `CUSTOMSYNC` at all | **`501 Not Implemented`** | Server lacks the **required capability** |
| Server supports `GET`, yet the `GET` handler has a bug | **`500 Internal Server Error`** | Feature exists, yet processing threw an unexpected error |
| Server supports the method yet is temporarily down for maintenance | **`503 Service Unavailable`** | Unavailability is normally temporary |

With `405`, the origin server **must** send an **`Allow`** header listing methods currently supported by the target resource:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Length: 0

```

`501` **has no mandatory `Allow` requirement like `405`**. Do not swap `501` for `405` just because both relate to methods.

### Does `501` Mean "Business Feature Not Yet Coded"?

Not automatically. An API that has not built "export to Excel" yet might return `404` if the route doesn't exist, `405` if the method isn't supported on the resource, or a contract-defined business response. `501` specifically conveys **the server lacks functionality needed to fulfill the request**, especially HTTP-level capabilities; sprinkling it as a placeholder for every `TODO` in code without checking semantics causes confusion.

### Caching Aspect of `501`

Among the `5xx` codes covered here, **`501 Not Implemented` is cacheable under heuristic freshness** when HTTP caching rules allow. This reflects that an unimplemented server capability normally does not change minute to minute, yet **it does not mean every `501` is guaranteed to be cached**. If a feature or method support is about to roll out, configure `Cache-Control` appropriately so caches do not retain the error too long.

## 5. `502 Bad Gateway`: Gateway Received Invalid Upstream Response

`502` describes a server **acting as a gateway or proxy** that, while attempting to fulfill the request, **received an invalid response from an inbound/upstream server** it accessed.

In architecture:

```text
Client --> Reverse Proxy --> Application Server
               |
               +-- Received invalid upstream response
               |
               +--> Generates HTTP 502 for client
```

The **reverse proxy/gateway** itself emits `502` to the client; it does not mean the upstream application ever sent status `502`.

### Example: Corrupted Response from Upstream

Client:

```http
GET /api/catalog HTTP/1.1
Host: api.example.test

```

The gateway forwards the request to `catalog-service`. Upstream returns malformed framing/headers, or drops the connection while the gateway is reading a valid HTTP response. The gateway can return:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/bad-gateway",
  "title": "Bad Gateway",
  "status": 502,
  "detail": "Unable to receive a valid response from the upstream service."
}
```

Implementation causes can include: upstream resetting the connection, protocol mismatch between proxy and backend, malformed HTTP response, upstream process crashing mid-response, or TLS failures talking to upstream. **Not every connection error is mapped to `502` by every gateway**; exact mapping depends on proxy software, handshake state, and error policy.

### If Upstream Returns a Valid `500`, Is That `502`?

**Not automatically.** Suppose upstream sends a complete HTTP response:

```http
HTTP/1.1 500 Internal Server Error
Content-Length: 0

```

The gateway **received a valid HTTP response**, albeit an error status. It can forward `500` directly to the client instead of rewriting it to `502`. Some proxies have custom policies to intercept or rewrite error responses, yet that is a **deployment choice**, not required semantics of `502`.

### `502` Does Not Confirm Whether Upstream Received the Full Request

The gateway might have delivered the complete request to upstream, or hit a connection failure midway. `502` offers no guarantee regarding what business work upstream ran. For `POST` creating payments or orders, clients need outcome verification before retrying.

## 6. `503 Service Unavailable`: Service Temporarily Unable to Handle Requests

`503` indicates the server is currently **unable to handle the request due to temporary overload or scheduled maintenance**, which is likely to be alleviated after some delay. Examples:

- System is deploying or undergoing maintenance and temporarily paused processing.
- Task queues or connection pools are saturated.
- Service is under heavy load and performing *load shedding* instead of accepting more work.
- A critical dependency is down, leading the API to declare itself temporarily unable to serve.
- Gateway has no healthy backend instances available to route to under operational policy.

`503` does not pinpoint **the exact root cause**, nor does it guarantee recovery by a strict deadline.

### Example: Maintenance with `Retry-After`

```http
GET /api/reports HTTP/1.1
Host: api.example.test
Accept: application/json

```

Server:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/maintenance",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "Service is undergoing maintenance, please try again later."
}
```

`Retry-After: 120` advises the client to **wait 120 seconds** before retrying. This header is **optional** on `503` responses and does not guarantee success after that time.

### Two Forms of `Retry-After`

**Non-negative integer seconds:**

```http
Retry-After: 60
```

**HTTP-date timestamp:**

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Retry-After: Sun, 29 Nov 2026 09:05:00 GMT
```

The second example advises waiting until **09:05 GMT**, about 5 minutes from the illustrative `Date`. Clients should account for clock skew, transit delay, and wait caps rather than assuming perfect clock sync.

### `503` vs. `429 Too Many Requests`

| Scenario | Clearer Code | Reason |
|---|---|---|
| One token exceeded 100 req/min quota | **`429 Too Many Requests`** | Exceeded request limit enforced on that subject |
| Server globally overloaded and shedding new requests | **`503 Service Unavailable`** | Service lacks capacity to serve right now |
| System-wide 10-minute maintenance window | **`503 Service Unavailable`** | Unavailable due to maintenance |
| Client uploaded an oversized body | **`413 Content Too Large`** | Request size limit, not maintenance |

`429` and `503` **can both include `Retry-After`**, yet differ in trigger conditions. When a system returns `503` due to overload, firing more concurrent retries usually makes things worse.

### Does `503` Mean the Service Is "Dead"?

Not necessarily. A running, healthy server can **deliberately** return `503` to shed load or drain traffic. A healthy gateway can also emit `503` when no eligible upstream exists. Seeing `503` does not prove the process emitting the status has crashed.

## 7. `504 Gateway Timeout`: Gateway Timed Out Waiting on Upstream

`504 Gateway Timeout` occurs when a server **acting as a gateway or proxy**, while attempting to fulfill a request, **did not receive a timely response** from an upstream server it needed to access.

### Example: API Gateway Times Out Waiting

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as Report Service
    C->>G: GET /api/reports/large
    G->>A: GET /reports/large
    Note over A: Running query or waiting on downstream
    Note over G: Upstream response timeout expired
    G-->>C: 504 Gateway Timeout
    Note over A: Upstream work may still be running
```

Suppose the gateway is configured to wait at most 10 seconds for upstream, yet the report service fails to reply in time. The gateway can return:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/gateway-timeout",
  "title": "Gateway Timeout",
  "status": 504,
  "detail": "Upstream dependency did not respond in time."
}
```

**10 seconds is just an example assumption.** HTTP defines no fixed timeout value for `504`. Gateways can set distinct deadlines per route, connection, headers, body, or upstream.

### `504` Does Not Mean Upstream "Did Nothing"

With a transaction request:

```text
Client              Gateway                Order Service
  | POST /orders        |                          |
  |-------------------->| POST /orders             |
  |                     |------------------------->|
  |                     |                          | Saved order successfully
  |                     |                          | Has not sent response yet
  |<----- 504 ----------| wait deadline expired    |
```

A client receiving `504` is in an **uncertain state regarding whether the operation ran**. Resending `POST` unconditionally risks creating **two orders**. You need an idempotency key, lookup endpoint, request ID, or transaction reconciliation mechanism per API contract.

### `504` vs. `408 Request Timeout`

- **`408 Request Timeout`:** Server **did not receive a complete request** within the time it was willing to wait.
- **`504 Gateway Timeout`:** Gateway/proxy **did not receive a timely upstream response** to finish the request.

In short: `408` involves **client → server**, whereas `504` involves **gateway → upstream** during processing. Never pick `408` merely because users complain "the API responds slowly."

## 8. `502` or `504`: Invalid Response vs. Response Timeout

This is the most frequently confused pair in microservice architectures.

| What Did the Gateway Observe? | Code to Consider | Example |
|---|---|---|
| Received an **invalid** upstream response | **`502 Bad Gateway`** | Upstream sent malformed status line/headers |
| Upstream closed/reset connection before a valid response | **`502`** may be used | Upstream connection ended abnormally |
| Waited for upstream and **timed out before getting needed response** | **`504 Gateway Timeout`** | Upstream took too long to process |
| Upstream returned a **valid `500`** | Often forwarded as **`500`** | Exception in application handler |
| Gateway has no healthy instance, proactively shedding load | **`503`** may fit | No backend available |
| Proxy lacks required functionality/method support | **`501`** may fit | Required capability unimplemented |

**There is no single mandatory mapping table across all reverse proxy products.** One proxy might return `502` on upstream connect failures while another returns `503` when no backend is up, depending on configuration and policy. Read **logs at the tier that emitted the response** instead of guessing root cause from the status code alone.

### Investigation Order When Seeing `502` or `504`

1. Identify **which gateway/proxy** generated the status.
2. Identify which upstream target was selected and whether a connection succeeded.
3. Check **internal DNS, upstream TLS, HTTP protocol/framing**.
4. Check timing for **connect**, **send request**, **wait for first byte**, and **read response**.
5. Cross-reference upstream logs/traces: did the request arrive, and how far did processing get?
6. Check whether gateway-level retries caused side-effecting requests to execute multiple times.

If upstream finishes after the gateway already emitted `504`, applications need ways to reconcile outcomes and stop unnecessary retries, rather than blindly cranking up timeouts at every hop.

## 9. One Request Chain, Multiple Possible Statuses

Suppose a client calls `GET /api/checkout/summary`, the gateway forwards to checkout service, and checkout calls pricing service.

```mermaid
flowchart LR
    C[HTTP Client] --> G[API Gateway]
    G --> A[Checkout Service]
    A --> P[Pricing Service]
    P --> D[Pricing Database]
```

Possible outcomes:

| Specific Path | Status Client May See | Explanation |
|---|---|---|
| Checkout service catches unexpected exception, returns valid `500` | **`500`** | Gateway may forward status |
| Gateway receives malformed response from checkout service | **`502`** | Gateway has no valid upstream response |
| Gateway gets no response from checkout service before deadline | **`504`** | Timeout on gateway → checkout hop |
| Checkout service is alive yet temporarily rejects due to overload | **`503`** | Self-reports service unavailable |
| Checkout service lacks a required HTTP capability | **`501`** if applicable | Missing required capability |

A **slow pricing database** does not automatically yield `504` for the client. Checkout service might catch it and emit `500` or `503`, or the gateway might time out first and emit `504`. **The externally visible status depends on which tier decided the response and its error-handling policy.**

### What Information Should Traces Capture?

```text
requestId=req-7b2c
client_method=GET
client_path=/api/checkout/summary
gateway_status=504
upstream_service=checkout
upstream_connect_ms=8
upstream_wait_ms=10000
upstream_status=unknown
```

This is an **illustrative log schema**, not a standard header/format. `upstream_status=unknown` states the gateway **received no valid status**, not that checkout service failed to execute. In production, use correlation IDs and distributed tracing; log only necessary fields, avoiding tokens, cookies, and sensitive payloads.

## 10. Error Responses: Body, `Retry-After`, and Security

`5xx` responses may carry HTML, JSON, Problem Details, plain text, or an empty body. **There is no rule that every `5xx` must return JSON.**

### Using Problem Details Consistently

RFC 9457 defines media type **`application/problem+json`**:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/temporary-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "The system is temporarily unable to process requests.",
  "requestId": "req-7b2c"
}
```

`type`, `title`, `status`, and `detail` belong to the Problem Details format. `requestId` is an **API-specific extension**, helpful for log correlation; it is not mandatory in RFC 9457.

### Never Expose Internal Error Details Externally

Do not return details such as:

- Stack traces, internal Java class names, or server/source file paths.
- Raw SQL queries, database connection strings, or internal hostnames/IPs.
- API keys, access tokens, refresh tokens, cookies, or secrets.
- Other users' transaction data or info aiding system enumeration.

Clients only need a **concise message, error category, retryability, request ID, and valid guidance**. Investigation details belong in access-controlled logging/tracing.

### Which Codes Include `Retry-After`?

`Retry-After` is specified in HTTP Semantics, notably common on **`503 Service Unavailable`**; it can also appear with **`429 Too Many Requests`** and certain other responses per policy/protocol.

**`500`, `501`, `502`, and `504` do not carry `Retry-After` by default.** If an implementation adds it, clients should interpret it per contract and validate it rather than assuming every `5xx` error calls for a fixed wait.

### `HEAD` Still Has No Body

When a client sends `HEAD`, the response **has no body**, even for `500` or `503`:

```http
HEAD /api/health HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Cache-Control: no-store

```

Clients must rely on status and headers, never trying to parse JSON from a `HEAD` response.

## 11. Retrying `5xx` and Idempotency Concerns

A retry is a **new request**, not a continuation of the previous response. Retries can ride out transient blips, yet they also increase load and can cause unintended side effects.

### Retry Guidance Table

| Code | Retry Immediately? | Reason |
|---|---|---|
| **`500`** | **Not by default** | May be a persistent bug; request may already have caused side effects |
| **`501`** | **Usually no** with unchanged request | Feature unsupported; waiting a few seconds won't fix missing code |
| **`502`** | **May** retry with bounds | Could be a transient upstream glitch; still evaluate idempotency |
| **`503`** | **May**, honoring `Retry-After` if present | Service temporarily unavailable; must reduce load |
| **`504`** | **May** for safe requests | Gateway timed out; upstream may already have executed work |

HTTP defines:

- **Safe methods** such as `GET`, `HEAD`: intended for information retrieval, requesting no state changes on the client's intent.
- **Idempotent methods** such as `GET`, `HEAD`, `PUT`, `DELETE`: multiple identical requests have an **intended effect** equivalent to one.
- **`POST` is not idempotent by default**; `PATCH` is also not idempotent by default.

Idempotent **does not mean** identical responses across retries, nor does it justify infinite retries regardless of overload.

### Why Is `504` After `POST` Particularly Dangerous?

```text
POST /orders -> Order Service writes successfully -> hasn't returned response yet
                |
                +--> Gateway wait expires -> emits 504

Client resends POST /orders:
                |
                +--> May create a duplicate second order if API lacks deduplication
```

If the system supports an **idempotency key** at the API layer, the client can send the same key for the same logical operation so the server detects duplicates. Example:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-submit-7b2c

{"productId":42,"quantity":1}
```

`Idempotency-Key` here is an **illustrative API contract**: the server must define scope, retention duration, payload binding, and replay behavior. Adding the header client-side alone **does not guarantee idempotency** unless the backend implements it properly.

### Safer Retry Policy

1. **Cap attempt counts** and total deadline.
2. **Use exponential backoff and jitter** so crowds of clients do not synchronize retries.
3. **Respect valid `Retry-After` values**, never retrying sooner due to small jitter.
4. **Only auto-retry eligible methods**; for writes, require deduplication or outcome verification.
5. **Do not retry `501` like a transient network blip** when the server lacks the feature.
6. **Coordinate retries across tiers**: client, gateway, and service must not each multiply retries exponentially.
7. **Stop under sustained overload**; consider circuit breakers, queues, reduced concurrency, and graceful degradation.

### Illustrative Backoff

```text
Retry 1: ~1 second
Retry 2: ~2 seconds
Retry 3: ~4 seconds
Retry 4: ~8 seconds
Per-attempt cap e.g. 30 seconds, with jitter and hard deadline cutoff.
```

This is **not a formula mandated by RFCs**. Parameters depend on latency budgets, server cost, SLAs, and official API guidance.

## 12. Caching and `5xx`: Never Assume All or Nothing

In HTTP Caching, **not all `5xx` responses share identical storage rules**.

| Code | Cacheable by Default Heuristic Freshness? | Notes |
|---|---|---|
| **`500`** | Not in default heuristic list | May be stored in certain cases if explicit freshness and cache rules allow |
| **`501`** | **May** be cached heuristically | Watch out right after deploying new features |
| **`502`** | Not in default heuristic list | Avoid accidentally caching gateway failures long-term |
| **`503`** | Not in default heuristic list | Useful with `Retry-After`, though `Retry-After` is **not** `Cache-Control` |
| **`504`** | Not in default heuristic list | Do not mistake an old timeout for current upstream health |

**Cacheability still depends on many factors**, including method, headers, `Authorization`, shared/private cache policies, `Cache-Control`, and RFC 9111. "Not heuristically cacheable by default" **does not mean every form of storage is strictly prohibited**. For instance, a response with explicit freshness info may follow different storage rules if not restricted.

### Why Can `501` Catch Teams Off Guard?

Suppose an app initially lacks a method and returns `501`. Later a new version ships support, yet a cache still holds a heuristically fresh `501` response: clients may continue seeing errors even after the origin added support. When planning feature rollouts or route changes, configure freshness and invalidation carefully.

### `Cache-Control: no-store` on Error Responses

Many APIs emit:

```http
Cache-Control: no-store
```

... to instruct caches not to store these error responses, especially if they carry sensitive info, internal request IDs, or fast-changing state. `no-cache` **differs from `no-store`**: `no-cache` allows storage yet requires revalidation before reuse. `private` restricts shared caches, unlike a full storage ban.

### `stale-if-error` Is a Separate Mechanism

A cache may be permitted to serve a **stale representation** under applicable rules when revalidation/fetching errors out—for example via **`stale-if-error`** when supported and valid. That lets a static page keep showing cached content while the origin returns `500` or `503`. However:

- Not every resource or cache permits serving stale entries.
- Never serve expired data for financial or security-sensitive flows unless the contract permits it.
- A client receiving stale content **might not see the `5xx`** the origin emitted; trace cache vs. origin separately.

## 13. HTTP/1.1, HTTP/2, HTTP/3, and Transport Errors

The semantics of `500`–`504` match across HTTP versions, though framing and connection handling differ.

| Protocol | How Status Appears | Errors That Are Not HTTP Statuses |
|---|---|---|
| **HTTP/1.1** | Status line `HTTP/1.1 502 Bad Gateway` | TCP reset, connection closed before status line, TLS error |
| **HTTP/2** | `:status` pseudo-header, e.g., `502` | Stream reset, GOAWAY, framing/connection error |
| **HTTP/3** | `:status` pseudo-header, e.g., `504` | QUIC stream reset, connection error, TLS/QUIC handshake failure |

**Not every transport error turns into an HTTP `5xx`**. An HTTP client can only read `response.status` if it received valid response headers with a status in that context.

### Separating Deadlines

```text
Client request deadline: 8 seconds
Gateway upstream timeout: 5 seconds
Application handler timeout: 3 seconds
Database query timeout: 2 seconds
```

These are **illustrative figures**, not universal defaults. Depending on ordering and error handling:

- Database timeout may be caught by the app and returned as `500` or `503`.
- Application handler may emit an error response before the gateway times out.
- Gateway hitting its 5-second upstream limit may emit `504`.
- Client hitting its 8-second limit before receiving a response may observe only a **client timeout**, with no HTTP status.

Systems should design **tiered timeout budgets** across hops, avoiding conflicting configs or leaving backends grinding endlessly after gateways gave up.

### Separating Final Status from Redirect Chains

If a client auto-follows redirects, the initial URL might return `301` or `307`, while the destination URL returns `503`. Application code may only observe a **final status of `503`**, so inspect the *redirect chain* to see which target failed. Auto-following redirects on `POST` also demands careful method and body controls.

## 14. Inspecting with `curl` and Developer Tools

`example.test` URLs below are **illustrative only**, not live endpoints. Replace them with authorized test endpoints. Never try to overload or crash services you do not manage.

```bash
# View status line, response headers, and body.
curl -i https://api.example.test/api/reports

# View detailed connection and HTTP exchange info.
curl -v https://api.example.test/api/reports

# Print final status, connect time, and total time.
curl -sS -o /dev/null \
  -w 'HTTP=%{http_code} connect=%{time_connect}s total=%{time_total}s\n' \
  https://api.example.test/api/reports

# Client enforces an 8-second total deadline; on expiry,
# this may be a curl error without an HTTP response.
curl --max-time 8 -i https://api.example.test/api/reports

# Inspect headers only with HEAD; downloads no response body.
curl -I https://api.example.test/api/reports
```

**Important `curl` nuance:** By default `curl` can exit with a success exit code even when the server returns HTTP `500` or `503`, as long as the HTTP exchange completed. `curl --fail` makes `curl` exit non-zero on `4xx`/`5xx`, which is a **tool exit-code policy**, not the server changing status. Track **HTTP status** and **transport errors** separately.

### Guide to Reading the Network Tab

| Observation | What to Clarify |
|---|---|
| **Request URL / Method** | What is the final URL after redirects? `GET` or `POST`? |
| **HTTP status** | `500`, `501`, `502`, `503`, `504`, or no status? |
| **Response headers** | Are `Retry-After`, `Cache-Control`, `Via`/proxy metadata, or request ID present? |
| **Timing** | Slow during connect, sending request, waiting for first byte, or reading body? |
| **Response body** | Problem Details JSON, proxy HTML page, or empty content? |
| **Initiator / Redirects** | Which request fired first, and were there auto-retries/redirects? |
| **Cache / Service worker** | Was a body served from cache rather than origin? |
| **CORS** | Is JavaScript allowed to read the response and headers? |

`Via` or proxy-added headers can aid investigation, yet they **are not infallible proof of the entire path**: implementations can add, strip, or rewrite metadata. Combine Network tab, gateway logs, and distributed tracing to pinpoint the failing tier.

### Gateway Errors Can Differ from Application Logs

If a proxy returns `504` before upstream finishes, application logs will show no HTTP `504`; the app did not generate that status. Similarly, a gateway can generate `502` on malformed upstream replies. Rely on **request ID**, timestamps, upstream address, connection results, and per-hop timeouts.

## 15. JavaScript Fetch: Handling `5xx` Responses vs. Network Errors

Browser `fetch()` **does not reject its Promise just because the server returns `500`, `502`, `503`, or `504`**. Once a readable HTTP response arrives, code checks `response.status`/`response.ok`; Promises typically reject on network errors, CORS, aborts, or conditions blocking response access.

### Example: Safely Reading Status and Error Body

```js
async function getReport(reportId) {
  let response;

  try {
    response = await fetch('/api/reports/' + encodeURIComponent(reportId), {
      method: 'GET',
      headers: { Accept: 'application/json, application/problem+json' }
    });
  } catch (error) {
    // No Response accessible to JavaScript.
    return { kind: 'network_or_policy_error', message: String(error) };
  }

  if (response.ok) {
    return { kind: 'success', data: await response.json() };
  }

  let detail = null;
  const type = response.headers.get('Content-Type') || '';
  if (type.includes('json')) {
    const raw = await response.text();
    if (raw) {
      try {
        detail = JSON.parse(raw);
      } catch {
        detail = { title: 'Error response did not contain valid JSON' };
      }
    }
  }

  switch (response.status) {
    case 500:
      return { kind: 'internal_error', detail };
    case 501:
      return { kind: 'not_implemented', detail };
    case 502:
      return { kind: 'bad_gateway', detail };
    case 503:
      return {
        kind: 'service_unavailable',
        retryAfter: response.headers.get('Retry-After'),
        detail
      };
    case 504:
      return { kind: 'gateway_timeout', detail };
    default:
      return { kind: 'http_error', status: response.status, detail };
  }
}
```

This is a **classification** example, without implementing retries or parsing all success payload types. If `response.ok` is true yet the response is `204 No Content`, calling `response.json()` fails because there is no body; real APIs must obey the status/content-type contract. When an error body is HTML or empty, this snippet avoids forcing JSON parsing.

### Bounded Retry Only for `GET`

The next example applies strictly to **`GET`**, which is a safe retrieval method under HTTP semantics:

```js
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

function retryAfterMs(value, dateHeader) {
  if (!value) return null;
  const trimmed = value.trim();
  if (/^\d+$/.test(trimmed)) {
    const seconds = Number(trimmed);
    return Number.isFinite(seconds) ? seconds * 1000 : null;
  }

  const targetMs = Date.parse(trimmed);
  if (!Number.isFinite(targetMs)) return null;
  const serverNowMs = dateHeader ? Date.parse(dateHeader) : Date.now();
  if (!Number.isFinite(serverNowMs)) return null;
  return Math.max(0, targetMs - serverNowMs);
}

async function getWithLimitedRetry(url) {
  const maxAttempts = 4;

  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    const response = await fetch(url, { method: 'GET' });
    if (response.ok) return response;

    // 501 and 500 are not automatically retried under this example policy.
    const transient = [502, 503, 504].includes(response.status);
    if (!transient || attempt === maxAttempts - 1) {
      throw new Error('HTTP ' + response.status);
    }

    const retryAfter = response.status === 503
      ? retryAfterMs(
          response.headers.get('Retry-After'),
          response.headers.get('Date'))
      : null;

    const exponential = Math.min(30000, 1000 * (2 ** attempt));
    const backoff = Math.floor(Math.random() * exponential);
    const delayMs = retryAfter === null
      ? backoff
      : Math.max(retryAfter, backoff);

    if (delayMs > 120000) {
      throw new Error('Retry-After exceeds application wait limit');
    }
    await sleep(delayMs);
  }
}
```

**Limitations:** This is pedagogical code lacking a total deadline, `AbortSignal`, shared cross-worker queue, network-error handling inside the loop, or full `Age`/clock-skew adjustments for date-form `Retry-After`. Do not copy-paste verbatim as a production HTTP client. When receiving `503` with a valid `Retry-After`, avoid retrying sooner than advised. Multi-worker systems should coordinate aggregate retries.

### CORS Can Hide `5xx` Responses

On cross-origin calls, browsers can block apps from reading a response if the server/gateway **omits proper CORS headers**, even when upstream generated `503`. Thus, a `fetch()` error does not prove the backend sent no status. If JavaScript needs `Retry-After` on cross-origin responses, the server may need:

```http
Access-Control-Expose-Headers: Retry-After
```

Also, **CORS preflight `OPTIONS`** can fail before the main request goes out. Identify exactly which request received the status and which tier handled CORS.

## 16. Java `HttpClient`: Status vs. Connection Exceptions

In Java 11+, `java.net.http.HttpClient` supports request timeouts and reading status codes. This snippet separates **`5xx` responses** from **Java client-observed timeouts**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public class ServerErrorExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/reports"))
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        try {
            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            switch (response.statusCode()) {
                case 500:
                    System.out.println("Server internal error");
                    break;
                case 501:
                    System.out.println("Server lacks functionality");
                    break;
                case 502:
                    System.out.println("Gateway received invalid upstream response");
                    break;
                case 503:
                    String wait = response.headers()
                        .firstValue("Retry-After").orElse("(none)");
                    System.out.println("Service temporarily unavailable; Retry-After: " + wait);
                    break;
                case 504:
                    System.out.println("Gateway timed out waiting on upstream");
                    break;
                default:
                    System.out.println("HTTP status: " + response.statusCode());
            }
        } catch (HttpTimeoutException ex) {
            // Client-side timeout, not automatically HTTP 504.
            System.out.println("Java client timeout, no HTTP status to read");
        }
    }
}
```

This snippet omits handling every `IOException`, TLS error, or interrupted request; real apps must branch cleanly across exceptions. **`HttpTimeoutException` is not HTTP `504`**. `504` only exists if a gateway/proxy emitted an HTTP response and the client received it.

## 17. Operational Observability: Logs, Metrics, and Tracing

When an API's `5xx` rate spikes, classify failures accurately instead of lumping them all under "server down."

### Useful Metrics

| Metric | What It Helps Diagnose |
|---|---|
| `http_server_requests_total{status="500"}` | Internal errors at the responding component |
| `http_server_requests_total{status="501"}` | Unsupported methods/capabilities |
| `http_gateway_requests_total{status="502"}` | Gateway hitting abnormal upstream responses/connections |
| `http_server_requests_total{status="503"}` | Unavailability, overload, maintenance |
| `http_gateway_requests_total{status="504"}` | Gateway timing out on upstream |
| `upstream_request_duration` | Latency between gateway and upstream |
| `client_timeout_total` | Client hitting its own deadline, including without HTTP status |
| `retry_attempts_total` | Whether retries are amplifying traffic or duplicating requests |

Metric names are **illustrative suggestions**, not mandatory standards. Avoid high-cardinality labels like raw URLs containing random IDs; normalize routes, bound log volume, and scrub credentials/PII.

### Checklist for Tracing a `504`

1. Grab the client request ID (if any) and timestamp.
2. Find the **gateway log** emitting `504`; identify upstream target and timeout stage.
3. Find the corresponding **application log/trace** to see if the request arrived.
4. Check database/external API latency, thread pools, and connection pools.
5. Verify whether gateway or client retries ran and risked duplicate side effects.
6. Compare per-hop timeout budgets and tune with evidence.

### Checklist for Tracing a `502`

1. Inspect upstream DNS, health checks, TLS, connectivity, and protocol mismatches.
2. Check if upstream sent malformed responses, reset/closed connections, or crashed mid-response.
3. Check whether the gateway logged "bad header," "upstream reset," "protocol error," or similar signals.
4. If upstream sent a valid `500`, check if the proxy has a policy to **intercept/rewrite status**.
5. Check recent deployments/config changes near the incident, without concluding from status alone.

### Checklist for Tracing `503` and `500`

- `503`: Check CPU/memory load, queues, saturation, healthy instance count, maintenance windows, autoscaling, throttling, and `Retry-After`.
- `500`: Check exception counts, handlers, code paths, dependency failures, correlation IDs, and error budgets; confirm server-side fault and respond safely to clients.

If the entire system is overloaded, **cutting retries and shedding load** matters more than raising timeouts; longer waits keep resources pinned even longer.

## 18. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "`500` means the server completely crashed." | The server may still be up; one request hit an unexpected condition. |
| "`500` guarantees `POST` did not write data." | Side effects may already have run before the error response was generated. |
| "`501` is transient, so just retry after 1 second." | Usually missing functionality; identical retries won't work until implementation changes. |
| "`501` and `405` are the same." | `405`: method known yet unsupported by the resource (**`Allow` required**); `501`: server lacks required functionality. |
| "`502` means the application server sent HTTP `502`." | The gateway itself may emit `502` upon receiving an invalid upstream response. |
| "If upstream sends `500`, the proxy must convert it to `502`." | `500` is a valid HTTP response; gateways can forward it verbatim. |
| "`502` and `504` both mean slow upstream." | `502` highlights **invalid response**; `504` highlights **response not received in time**. |
| "`503` means the system is under attack." | Could be maintenance, overload, or deliberate load shedding; does not identify a specific cause. |
| "`503` and `429` are synonymous." | `429` is exceeding request rate limits; `503` is service temporarily unavailable. |
| "Every `503` always carries `Retry-After`." | Useful header, yet **not mandatory** on every `503`. |
| "`Retry-After: 120` means 120 ms." | It means **120 seconds**. |
| "`504` guarantees the backend did not execute the operation." | The backend may have completed work yet failed to return a response to the gateway in time. |
| "A `fetch` timeout is HTTP `504`." | Client-side timeouts may receive no HTTP response at all. |
| "Every `5xx` can be auto-retried." | Must consider cause, method, idempotency, quota, and retry budget. |
| "`501` cannot be cached because it is `5xx`." | `501` can be cached heuristically when HTTP rules allow. |
| "No `5xx` is ever cacheable." | Cacheability depends on status, explicit freshness, and applicable rules. |
| "A CORS error means the server sent no response." | Browsers can block app access to an existing `5xx` response. |
| "Just raising gateway timeout fixes `504`." | Inspect upstream latency, capacity, and side effects; longer timeouts can worsen load. |
| "`Connection: close` belongs on all HTTP/2/3 error responses." | Connection-specific headers are not used like HTTP/1.1 in HTTP/2/3. |

## 19. Self-Check Scenarios and Answers

**Scenario 1 — Handler exception.** Valid `GET` request, Java handler throws an unhandled exception. API returns a generic error. Which code fits?

**Answer:** **`500 Internal Server Error`**, when the server hits an unexpected condition and has no more specific code.

**Scenario 2 — HTTP method unknown to server.** Client sends a syntactically valid method token that the server neither recognizes nor supports for any resource. Pick `501` or `405`?

**Answer:** **`501 Not Implemented`**. `405` is for methods recognized by the server yet unsupported on the target resource; `405` requires `Allow`.

**Scenario 3 — Read-only resource.** Server knows `PATCH` and supports it on other resources, yet `PATCH /api/reports/42` is unsupported on this resource. Pick `501` or `405`?

**Answer:** **`405 Method Not Allowed`**, with `Allow` listing currently supported methods.

**Scenario 4 — Malformed upstream response.** Gateway connects to upstream, yet upstream sends an invalid HTTP response. Which code can the gateway emit?

**Answer:** **`502 Bad Gateway`**, because the issue is an invalid upstream response.

**Scenario 5 — Upstream sends valid HTTP `500`.** Gateway receives a valid response carrying status `500`. Must the gateway rewrite it to `502`?

**Answer:** **No.** The gateway can forward `500`. Masking/replacing errors is an implementation choice, not a requirement of `502`.

**Scenario 6 — Under maintenance.** API server receives a request yet is paused for a planned 5-minute maintenance window. Which code?

**Answer:** **`503 Service Unavailable`**, optionally with `Retry-After` in seconds or HTTP-date.

**Scenario 7 — Token quota exhausted.** Client sends 1,000 requests in 10 seconds, exceeding a 100 req/min/token quota. Is `503` or `429` clearer?

**Answer:** **`429 Too Many Requests`**, because the caller exceeded its subject quota, not necessarily that the entire service is unavailable.

**Scenario 8 — Gateway waiting for response.** Gateway received the full request, forwarded it upstream, and exceeded its wait limit. `408` or `504`?

**Answer:** **`504 Gateway Timeout`**. `408` involves the server not receiving a complete request on time.

**Scenario 9 — Client self-timeout.** `fetch()` is aborted by `AbortController` after 8 seconds before response headers arrive. Can a report log "HTTP `504`"?

**Answer:** **No.** That is a client-side timeout/abort, likely with no HTTP status.

**Scenario 10 — `POST` creates order and gateway returns `504`.** Client gets `504` after `POST /orders`. Should it immediately resend the same body?

**Answer:** **Not by default.** Upstream may already have created the order. Use an idempotency key or outcome lookup per contract.

**Scenario 11 — `Retry-After`.** Server returns `503` with `Retry-After: 90`. What does this mean?

**Answer:** Suggests **waiting 90 seconds** before retrying; does not guarantee the next attempt succeeds.

**Scenario 12 — Stale cached `501`.** Server just deployed support for a method, yet a client still gets `501`. What is a caching hypothesis?

**Answer:** `501` can be heuristically cached when conditions allow; check freshness/invalidation and actual origin responses.

**Scenario 13 — Browser shows only CORS error.** Gateway actually returned `503`, yet JavaScript cannot read the response due to missing CORS headers. Will `fetch()` necessarily expose `response.status === 503`?

**Answer:** **No.** Browsers can block app access to the status; inspect Network tab and response headers.

**Scenario 14 — Slow database.** Application's database query times out, and the app emits a valid HTTP `500` to the gateway; which code does the client see if the gateway simply forwards?

**Answer:** **`500`**. A slow DB does not automatically become `504` unless the gateway itself timed out waiting on upstream and emitted `504`.

**Scenario 15 — Every tier retries.** Browser retries 3 times, gateway retries each request 3 times, service retries DB 3 times. Why is this dangerous?

**Answer:** Call counts **multiply across tiers**, amplifying load and risking duplicate side effects. Enforce retry budgets and architectural coordination.

## 20. Debugging Checklist for `500`–`504`

When encountering a status in this range, proceed in order:

1. **Verify an actual HTTP response arrived.** If only a TCP/TLS/DNS/timeout exception occurred, do not label it `5xx`.
2. **Read method and URL.** Is it a `GET` read or side-effecting `POST`/`PATCH`? Were there prior redirects?
3. **Classify the code accurately.** `500` internal, `501` missing capability, `502` invalid upstream response, `503` unavailable, `504` gateway timeout.
4. **Identify which component emitted the status.** Origin, API gateway, reverse proxy, CDN, or another intermediary?
5. **Read response headers.** `Retry-After` on `503`, `Cache-Control`, content type, request ID, and trace metadata.
6. **Read error body in its right format.** Never assume JSON; avoid leaking stack traces or sensitive data.
7. **Correlate per-hop logs/traces and timings.** Upstream connect, first-byte latency, timeouts, queues, databases, and external APIs.
8. **Pick retries by method and idempotency.** Never blindly retry `POST` when outcomes are unclear; cap attempts/deadlines/backoff.
9. **Check caching and CORS.** A cached response or browser policy can mask origin status; `501` can also cache heuristically.
10. **Fix root causes rather than blindly bumping timeouts.** For `502` inspect protocol/connections; for `503` check capacity; for `504` check upstream latency; for `500` fix code paths; for `501` check required capabilities.

**Conclusion:** Even though they all sit in **`5xx`**, `500`, `501`, `502`, `503`, and `504` point to **distinct tiers and failure modes**. Knowing who generated the response, how far the request progressed, and whether side effects may have run is the foundation for safe client retries, accurate server statuses, and fast incident response.

### References

- [RFC 9110 — `500 Internal Server Error`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.1): unexpected condition encountered by server while processing request.
- [RFC 9110 — `501 Not Implemented`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.2): server lacks required functionality, including unrecognized methods.
- [RFC 9110 — `502 Bad Gateway`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.3): gateway/proxy received an invalid upstream response.
- [RFC 9110 — `503 Service Unavailable`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4): service temporarily unavailable and `Retry-After`.
- [RFC 9110 — `504 Gateway Timeout`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.5): gateway/proxy did not receive a timely upstream response.
- [RFC 9110 — `405 Method Not Allowed`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.6), [`408 Request Timeout`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.9), and [Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): cases to distinguish and retry considerations.
- [RFC 6585 — `429 Too Many Requests`](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): difference between rate limiting and overload unavailability.
- [RFC 9110 — `Retry-After`](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): wait duration in seconds or HTTP-date.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): heuristic freshness, response cacheability, and reuse rules.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): `application/problem+json` error structure.
