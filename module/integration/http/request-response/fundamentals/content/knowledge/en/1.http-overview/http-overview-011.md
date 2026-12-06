# Terminology Groups and Foundational Learning Sequence

## 1. Why Do We Need a Terminology Map Before Learning HTTP?

When starting out with client–server integration, learners quickly run into a flood of terms appearing at once: URL, URI, method, endpoint, resource, representation, status code, header, body, cache, ETag, TLS, HTTP/2, proxy, timeout, retry, REST, and API. If studied in random order, you may know individual definitions yet still fail to answer the critical question: **how does a user action turn into an HTTP request, reach the server, and return as a result?**

This document is a map for the **Big Picture** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module's scope is understanding the full HTTP request–response journey through **URL, method, status code, headers, body, protocol versions, and connections**, while reading messages and analyzing **caching, redirects, content negotiation, and transport errors** so client and server communicate with accurate semantics.

In this lesson, terms are organized into **cause-and-effect groups**, rather than a plain dictionary list. At the end are a **step-by-step learning path**, an end-to-end example, self-check exercises, and a checklist to use when reading an HTTP trace for the first time.

> Most important learning rule: **read an actual request–response pair before optimizing, caching, or implementing retries**. You must understand what the server is being asked to do and what the status means before deciding whether a request is safe to resend or store in a cache.

## 2. Diagram of the Terminology Groups

```mermaid
flowchart TD
    U["User / system need"] --> C["Group A: client, server, API, resource"]
    C --> I["Group B: URI, URL, endpoint, path, query"]
    I --> Q["Group C: request, method, headers, body"]
    Q --> N["Group D: DNS, HTTPS/TLS, TCP/QUIC, HTTP/1.1–3"]
    N --> S["Server / proxy / gateway processes"]
    S --> R["Group E: response, status, headers, representation"]
    R --> X["Group F: cache, validators, content negotiation, redirect"]
    X --> A["Application interprets result"]
    A --> F["Group G: timeout, retry, idempotency, observability"]
```

Each group answers one question:

| Group | Central question | Sample terms |
|---|---|---|
| **A — Roles and objects** | Who calls whom, and what interface is provided? | Client, server, API, resource, representation |
| **B — Target identification** | Where is the request sent? | URI, URL, origin, scheme, host, port, path, query, endpoint |
| **C — Request message** | What do we want to do and what info is sent? | Request, method, request target, headers, body, media type |
| **D — Transport path** | How do bytes travel across the network? | DNS, TCP, TLS, HTTPS, HTTP/1.1, HTTP/2, HTTP/3, QUIC |
| **E — Outcome** | What did the server reply? | Response, status code, response headers, representation |
| **F — Conditions and intermediaries** | Why can the same URL return different data or skip origin? | Cache, ETag, `Vary`, content negotiation, redirect, proxy |
| **G — Failures and operations** | What if it is slow, fails, or is resent? | Timeout, retry, idempotency, rate limit, trace, request ID |

You do not need to memorize every specification detail on the first pass. The goal is **recognizing the right layer**: for instance, a timeout with no HTTP response is a different issue from a server returning HTTP `504 Gateway Timeout`; REST is an architectural style rather than the name of an HTTP version.

## 3. Group A — Client, Server, API, Resource, and Representation

### Client and Server Are Roles Per Call

- **Client:** the party initiating an HTTP request. It can be a browser, mobile app, `curl` command, or a Java service calling another API.
- **Server:** the party receiving the request and returning an HTTP response. It can be an API server, reverse proxy, gateway, or CDN serving from cache.
- **API (Application Programming Interface):** a contract enabling software components to interact. **Web APIs** commonly use HTTP; library APIs like `java.util.List` do not need HTTP.
- **Endpoint:** the address/entry point of an operation under an API contract. An endpoint is typically described by **method + path + associated conditions**, not just a bare URL.

For example, the Order API service is the **server** when receiving `POST /orders` from a browser, yet becomes a **client** when sending `GET /inventory/P-42` to the Inventory API. Each hop has its own request and response.

### Resource vs. Representation

- **Resource:** an identifiable object or concept, such as product `P-42`, order `O-501`, a product collection, or a report-export job.
- **Representation:** information transferred to express a resource's state at a given point in time. It can be JSON, HTML, an image, CSV, PDF, or an event stream.

A product is not "literally JSON". A server can return JSON to an app and HTML to a browser; both are **representations** of one resource if the contract designs it that way.

| Common phrase | Accurate reading |
|---|---|
| "Call the API" | One component uses a published interface/contract |
| "Client calls server" | Roles during **one specific request**, not a permanent label for a machine type |
| "Product resource" | The business object to identify or operate on |
| "Product JSON" | One representation of the resource, per API schema |
| "Get-product endpoint" | Typically `GET` to a URI/path defined by the API |
| "REST API" | An API designed per the constraints of the REST architectural style; not synonymous with "any HTTP API returning JSON" |

**Check-in milestone:** given a product URL, answer "what is the resource?", "who acts as client/server?", and "is the JSON body the resource itself?".

## 4. Group B — URI/URL, Scheme, Origin, Path, and Query

Consider the hypothetical documentation address:

```text
https://api.shop.example:443/v1/products/P-42?currency=VND&include=stock#specs
```

| Component | Value | Purpose |
|---|---|---|
| **Scheme** | `https` | Indicates access over protected HTTP |
| **Host** | `api.shop.example` | Server hostname for routing/connecting |
| **Port** | `443` | Default HTTPS port; can be omitted from URL |
| **Authority** | `api.shop.example:443` | Authority portion of the URL in the example |
| **Path** | `/v1/products/P-42` | Target identifier per API model |
| **Query** | `currency=VND&include=stock` | Parameters per endpoint contract |
| **Fragment** | `specs` | Client-side reference; **not sent in the HTTP request** |

**URI** is the general concept of identifying a resource. **URL** is typically the kind of URI indicating how to access the resource via scheme/authority/path. In web communication, `https://...` addresses are commonly called URLs.

**Origin** in web contexts is typically the tuple **scheme + host + port**. The two URLs `https://shop.example` and `https://api.shop.example` are **different origins** despite sharing the same root domain; this is a key point when learning CORS. Path and query do not change the origin.

### Request Target vs. Full URL

In HTTP/1.1 sent to an origin server, a request typically starts with:

```http
GET /v1/products/P-42?currency=VND&include=stock HTTP/1.1
Host: api.shop.example

```

The first line contains **method + request target + HTTP version**; the host sits in the `Host` header. The client uses the full URL to determine scheme, host, and connection, while the *origin-form* request line sends **path + query**, without any fragment. When going through a forward proxy or using `CONNECT`, the target form may differ; HTTP/2–3 use corresponding pseudo-headers.

### Practical Rules for URIs

1. Use **path** to identify specific resources, e.g., `/v1/products/P-42`; **query** is typically used for filtering, pagination, and representation selection. These are **API conventions**, not rigid HTTP laws.
2. Never put passwords or access tokens in path/query; URLs can show up in logs, browser history, or shared links.
3. Encode dynamic values **per URI component**. Characters `?`, `#`, `/`, and `&` carry structural meaning, so do not blindly concatenate user input into URLs.
4. Distinguish absolute URIs `https://api.shop.example/v1/orders/O-501` from relative URIs `/v1/orders/O-501`; the `Location` header can use a relative URI, resolved against the request URI.

**Check-in milestone:** given a full URL, break out scheme, host, port, path, and query, and point out which part will not appear in the HTTP request.

## 5. Group C — HTTP Request Structure

A request requires three groups of information:

| Component | Role | Example |
|---|---|---|
| **Control information** | Method, request target, and version in HTTP/1.1 representation | `POST /v1/orders HTTP/1.1` |
| **Header fields** | Metadata and conditions: host, format, credentials, cache, tracing... | `Content-Type: application/json` |
| **Content/body** | Message data when needed | Order-creation JSON |

Example:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-intent-501

{"sku":"P-42","quantity":2}
```

Read in order:

1. `POST`: client wants the server to **process** the payload at the target resource; in the example contract, that means creating an order.
2. `/v1/orders`: collection/endpoint receiving the request.
3. `Authorization`: credentials if required by the API; the server must authenticate and authorize **per request**, not merely trust a token's presence.
4. `Content-Type`: the body **being sent** is described as JSON.
5. `Accept`: client wants to **receive a JSON response**.
6. `Idempotency-Key`: a convention of the **hypothetical API**, effective only if the server implements deduplication.
7. Blank line separates headers from body; JSON holds the order data.

The HTTP/1.1 snippets in this lesson are **abbreviated** to study semantics. On the real wire, message framing such as `Content-Length` or another valid framing method must be followed; HTTP/1.1 lines use CRLF. HTTP/2 and HTTP/3 transmit binary frames rather than literal text request lines.

### Method Is Intent Type, Not Path Name

| Method | Fundamental HTTP semantics | Safe? | Idempotent? |
|---|---|---|---|
| `GET` | Retrieve a representation of a resource | Yes | Yes |
| `HEAD` | Receive metadata like `GET` without response body | Yes | Yes |
| `POST` | Submit data for target resource to process; often creates new resource per API | No | Not by default |
| `PUT` | Create or replace target resource state per submitted representation | No | Yes |
| `PATCH` | Apply partial modification per API patch format | No | Not by default |
| `DELETE` | Request removal of resource association/state | No | Yes |
| `OPTIONS` | Query supported communication options | Yes | Yes |

*Safe* means the client does not intend to request a business state change; logging and metrics may still occur. *Idempotent* means the **intended** effect of sending the same request multiple times is equivalent to sending it once; it does **not** require identical status or body every time.

For example, `DELETE /v1/products/P-42` may return `204` the first time and `404` the next time when the resource is gone. That does not contradict idempotent semantics.

**Check-in milestone:** read a request and point out the method, target, which header describes the outgoing body, which header describes the desired response, and whether the request has a body.

## 6. Group D — Connections, HTTPS, and Protocol Versions

Before receiving a response, a request may go through these steps:

```mermaid
flowchart TD
    U["Client has HTTPS URL"] --> D["DNS lookup if needed"]
    D --> C{"Choose or reuse connection"}
    C --> T["TCP + TLS for HTTP/1.1/2"]
    C --> Q["QUIC/TLS 1.3 for HTTP/3"]
    T --> P["Proxy / gateway / origin"]
    Q --> P
    P --> R["HTTP response"]
```

This is a logical diagram: DNS may be cached; a connection may already exist; the request may pass through a CDN or reverse proxy; each hop may use a different HTTP version.

### Connection Vocabulary

| Term | Meaning to remember |
|---|---|
| **DNS** | Helps resolve hostnames to addresses for connecting when needed; not an HTTP method. |
| **TCP** | Transport protocol providing a reliable byte stream, commonly used for HTTP/1.1 and HTTP/2. |
| **TLS** | Channel security: encryption, integrity, and endpoint authentication per configuration/certificates. |
| **HTTPS** | HTTP exchanged over a channel protected by TLS/QUIC; methods/statuses/headers keep HTTP semantics. |
| **QUIC** | Transport protocol over UDP with built-in TLS 1.3 and multiple streams; used for HTTP/3. |
| **Connection reuse** | Reusing connections to reduce setup overhead; does **not** mean two requests are one business transaction. |
| **Multiplexing** | Carrying multiple HTTP streams concurrently over one connection, prominent in HTTP/2 and HTTP/3. |
| **Gateway/reverse proxy** | Component receiving requests and processing/forwarding to upstream; may also return errors or cached data. |

### Comparing HTTP/1.1, HTTP/2, and HTTP/3

| Version | Message transmission | Pitfall to avoid |
|---|---|---|
| **HTTP/1.1** | Text representation over TCP; HTTPS normally adds TLS; supports persistent and reused connections. | One request does not equal one TCP connection. |
| **HTTP/2** | Binary frames, header compression, and multiple streams on one TCP connection. | No text status line on the wire even though status codes still exist. |
| **HTTP/3** | Frames and streams over QUIC on UDP, built-in TLS 1.3. | Not a new API protocol; preserves method, header, and status semantics. |

**HTTPS differs from HTTP/2/3:** HTTPS refers to securing the connection; HTTP/1.1, 2, and 3 are versions of HTTP representation/transport. You can run HTTP/2 over HTTPS; HTTP/3 uses QUIC with built-in TLS.

HTTP has *stateless* semantics: it does not maintain a mandatory user business session across requests. Yet applications can still maintain sessions with cookies/tokens, and TCP/TLS/QUIC still have connection state. These are **different kinds of state**.

**Check-in milestone:** explain why Java `HttpClient.sendAsync()` does not mean HTTP/2, and why one HTTP/2 connection can carry multiple independent request–responses.

## 7. Group E — Response Structure and How to Read Statuses

Illustrative response for an order-creation request:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/O-501
Cache-Control: no-store

{"id":"O-501","status":"pending_payment","total":240000,"currency":"VND"}
```

**Reading from the outside in:**

1. **HTTP status:** `201 Created` reports the server created a resource under HTTP semantics.
2. **Headers:** `Content-Type` describes the body as JSON; `Location` points to the newly created resource URI; `Cache-Control: no-store` instructs caches not to store.
3. **Body:** `id`, `total`, `status` are business data per API schema.

**`201 Created` does not mean paid.** The `pending_payment` state is the **order's** status still awaiting payment. Similarly, `202 Accepted` only indicates the request was accepted for processing, not that the job finished.

### Five Status Code Groups

| Group | General meaning | Codes to remember |
|---|---|---|
| **1xx — Informational** | Provisional info during exchange | `100 Continue`, `103 Early Hints` |
| **2xx — Successful** | Request processed successfully per HTTP | `200 OK`, `201 Created`, `202 Accepted`, `204 No Content` |
| **3xx — Redirection** | Redirection or cache condition handling | `301`, `302`, `303`, `304`, `307`, `308` |
| **4xx — Client Error** | Issue with client request/conditions | `400`, `401`, `403`, `404`, `405`, `409`, `412`, `415`, `422`, `429` |
| **5xx — Server Error** | Server or intermediary failed to process | `500`, `502`, `503`, `504` |

### Most Frequently Confused Statuses

| Pair or group | Decisive difference |
|---|---|
| `200 OK` / `201 Created` / `202 Accepted` | Processed successfully, created resource, or **merely accepted** work. |
| `200 OK` / `204 No Content` | Both successful, yet `204` **has no response body**. |
| `301/302` / `307/308` | Method-changing behavior on redirect can differ; `307/308` **preserve method and body**. |
| `304 Not Modified` / `307 Temporary Redirect` | `304` validates cache and **is not a URL redirect**; `307` is a temporary redirect. |
| `401 Unauthorized` / `403 Forbidden` | Missing/invalid credentials vs. authenticated identity denied permission. |
| `400 Bad Request` / `415 Unsupported Media Type` / `422 Unprocessable Content` | Bad request; unsupported body media type; syntactically valid content that cannot be processed per API rules. |
| `409 Conflict` / `412 Precondition Failed` | Conflicts with resource state; request precondition like `If-Match` failed. |
| `500 Internal Server Error` / `502 Bad Gateway` / `503 Service Unavailable` / `504 Gateway Timeout` | Internal error; gateway got invalid upstream response; service unavailable; gateway waited too long for upstream. |

**Check-in milestone:** for `201`, `202`, `204`, and `304`, you must be able to state whether a body exists and what was confirmed. Do not guess business meaning from HTTP status alone.

## 8. Group F — Headers, Media Types, and Content Negotiation

Headers are **semantic metadata**, not arbitrary text lines. In HTTP, **header names are case-insensitive**; `Content-Type` and `content-type` are semantically the same field name. Values must follow the field's own syntax rules.

| Header | Commonly seen in | Key point |
|---|---|---|
| `Host` / `:authority` | Request | Host/authority per HTTP version. |
| `Authorization` | Request | Credentials; server must still check permissions. |
| `Cookie` / `Set-Cookie` | Request / response | Browser and application mechanism to maintain sessions. |
| `Content-Type` | Request or response with body | Media type of the **body being sent**. |
| `Accept` | Request | Media type of the **desired response**. |
| `Accept-Language` / `Content-Language` | Request / response | Preferred language / representation language. |
| `Accept-Encoding` / `Content-Encoding` | Request / response | Acceptable / applied content codings, e.g., `gzip`. |
| `Cache-Control`, `ETag`, `If-None-Match` | Response, conditional request | Caching and revalidating stored representations. |
| `Location` | Response | Redirect URI or newly created resource URI, depending on status. |
| `Retry-After` | Response | Suggested retry time for applicable cases. |
| `traceparent` / custom request ID | At appropriate hops | Supports correlating logs and tracing. |

**Content negotiation** is the process where the client states which representations are acceptable and the server selects based on capability/policy. Example:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br

```

The response may use `Content-Type: application/json`, `Content-Language: vi`, and `Content-Encoding: gzip`. When a body is gzip-compressed, actual bytes on the wire **are no longer readable JSON text** until properly decompressed.

If the server selects variants by `Accept-Language` or `Accept`, `Vary` tells caches which request headers influence the choice. If the client cannot accept the response media type, `406 Not Acceptable` may result; if the request body uses an unsupported media type, `415 Unsupported Media Type` may be returned.

**Check-in milestone:** clearly distinguish `Content-Type` from `Accept`; distinguish "body format" from "body compression" and "body language".

## 9. Group F — Caching, Validators, and Conditional Requests

**Caching** allows reusing representations under HTTP rules, reducing requests to origin and wait times. A response may include:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "product-p42-v7"

{"id":"P-42","price":120000,"available":3}
```

| Term | Meaning |
|---|---|
| **Freshness** | Within the allowed window, a cache can reuse a representation without contacting origin per rules. |
| **`max-age=30`** | Directive on how long the response is considered fresh under applicable cache rules. |
| **`private`** | Private caches may store; shared caches must not store that response. |
| **`public`** | Allows shared caches to store if other conditions are met. |
| **`no-store`** | Instructs caches not to store request/response. |
| **`no-cache`** | **Does not forbid storing**; requires revalidation before using the stored copy. |
| **ETag** | Validator for a selected representation, used to check changes. |
| **Conditional request** | A request carrying conditions like `If-None-Match` or `If-Match`. |

### Cache Revalidation Example

A client/cache holds a representation with ETag `"product-p42-v7"` and wants to check it:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
If-None-Match: "product-p42-v7"

```

If the selected representation still matches the validator, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "product-p42-v7"
Cache-Control: private, max-age=30

```

**`304` has no response body**; the cache reuses the previous body and updates appropriate metadata. If the representation changed, the server may return `200 OK` with a new copy.

### Validators Also Help Prevent Overwrites

On update operations, clients can use `If-Match: "product-p42-v7"` with `PUT/PATCH` when supported by the contract. If the resource was already modified and the condition fails, the server may return `412 Precondition Failed`. This prevents *lost updates*; it differs from reusing a body on `GET` with `If-None-Match`.

**Caching does not reserve inventory.** `GET` returning `available: 3` is only data at the time the representation was built; order-creation `POST` must verify current stock. Never turn a cached response into a business commitment.

**Check-in milestone:** explain why `304` has no body and why `no-cache` differs from `no-store`.

## 10. Group F — Redirects and the True Path of a Call

A **Redirect** is a response directing the client to make a request to another URI. Example:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.shop.example/v2/products/P-42

```

Core codes:

| Status | Redirect type | Method/body when following |
|---|---|---|
| `301 Moved Permanently` | Permanent move | Some historical clients may change `POST` to `GET` |
| `302 Found` | Temporary move | Some historical clients may change `POST` to `GET` |
| `303 See Other` | View another result resource | Usually uses `GET` (or `HEAD` when appropriate) |
| `307 Temporary Redirect` | Temporary move | **Preserves method and body** |
| `308 Permanent Redirect` | Permanent move | **Preserves method and body** |
| `304 Not Modified` | Cache validation | **Does not** require switching URLs |

One application-level call can result in multiple HTTP requests due to automatic redirects. Proxies, CDNs, or gateways may also handle requests before origin. When following redirects, never forward sensitive tokens/cookies to an untrusted new origin.

**Check-in milestone:** when seeing `Location`, always inspect the **accompanying status**, rather than assuming every `Location` means redirect; `Location` on `201 Created` typically identifies the newly created resource.

## 11. Group G — Timeouts, Transport Errors, Retries, and Idempotency

One of the highest-value distinctions when reading logs is: **did the client receive an HTTP response or not?**

| Scenario | HTTP status present? | Interpretation |
|---|---|---|
| Server returns `404` | Yes | Target not found per server policy. |
| Server returns `409` | Yes | Business/resource state conflict per contract. |
| Gateway returns `504` | Yes | Gateway waited too long for upstream; upstream outcome may still be unclear. |
| DNS fails to resolve | Usually no | Error before any HTTP response exists. |
| Invalid TLS certificate | Usually no | Security/connection error; not status `401`. |
| TCP/QUIC connection dropped | Possibly no | Uncertain how much the server received/processed. |
| Client times out before response | Possibly no | Cannot conclude for sure the request did not run. |

### Retries Must Consider Method and Business Effect

Suppose a client sends:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Idempotency-Key: checkout-P42-501

{"sku":"P-42","quantity":2}
```

The server **recorded the order**, yet the `201 Created` response was lost in transit. The client sees only a timeout. Resending `POST` when the server lacks deduplication could **create two orders**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Order API
    C->>S: POST /v1/orders + Idempotency-Key
    Note over S: Recorded order O-501 successfully
    S--xC: 201 Created lost
    Note over C: Timeout, state unclear
    C->>S: Query result by correlation ID if API supports it
    S-->>C: Confirm O-501 was created
```

An **Idempotency key** is an API-designed mechanism; it only takes effect when the server stores/matches the key and payload within an appropriate scope/expiration. Never rely on a client adding an arbitrary header as a guarantee against duplicates. Resending a `GET` is usually semantically safer; `PUT` and `DELETE` are idempotent at the method level, yet still require checking data correctness and business conditions.

**Retry/backoff/jitter:** when retries are allowed, cap attempts, increase delays gradually when appropriate, and add jitter to prevent load spikes. When the server returns `429` or `503` with `Retry-After`, respect that guidance.

**Check-in milestone:** after a `POST` timeout, answer "unknown" rather than claiming "order not created"; propose a status lookup or server-backed deduplication per contract.

## 12. Group G — Layer-by-Layer Observation and Debugging

Observability tools do not replace HTTP semantics, yet help verify what actually happened:

| Tool/keyword | What is visible | Limitation |
|---|---|---|
| **Browser Developer Tools → Network** | Request URL, method, status, headers, body, timing, cache/redirect | Cannot directly see internal server processing. |
| **`curl -i`** | Response status, headers, and body | Does not explain all server business steps. |
| **`curl -v`** | Connection details, TLS, request/response headers per support level | Output may contain tokens/cookies; redact before sharing. |
| **Application logs** | Business processing, exceptions, validation, DB/downstream calls | Must be configured not to leak secrets. |
| **Trace/request ID** | Links hops across gateway, services, workers | Requires propagating context properly across async/threads/other systems. |
| **Metrics** | Latency, throughput, error rate, saturation | Must be broken down by endpoint and error type. |

When a request takes a long time, do not immediately blame server-side Java code. Latency can come from DNS, connection setup, TLS, gateway queues, upstreams, databases, body reading, cache revalidation, or intermediate redirects.

**Check-in milestone:** from a "failed to load product" bug, isolate whether it occurred in the UI layer, bad request, HTTP error status, malformed body schema, or absence of an HTTP response.

## 13. Foundational Learning Path by Dependency Order

Learning HTTP is more effective when moving from **one explainable call** to **mechanisms that build upon that call**. The following path is a suggested order, without requiring each step to take a fixed duration.

| Step | Topic to study | Prerequisite from prior step | Self-check deliverable |
|---|---|---|---|
| **1. See the client–server picture** | Client, server, API, resource/representation | None | Draw client → server → client and state who sends the request. |
| **2. Parse URL/URI** | Scheme, host, port, path, query, fragment, endpoint | Understand resource | Break down a URL and write a valid request target. |
| **3. Read requests** | Method, headers, body, `Content-Type`, `Accept` | URL/endpoint | Annotate a `GET` and a `POST`. |
| **4. Read responses** | Status codes, headers, body, schema | Request | Distinguish `200/201/202/204/304/4xx/5xx`. |
| **5. Connect the journey** | DNS, HTTPS, TLS, proxy, connections, HTTP versions | Read full request–response | Separate HTTP protocol from transport. |
| **6. Understand representations and negotiation** | JSON, HTML, media types, language, encoding, `Vary` | Headers/body | Explain how one URI can have multiple variants. |
| **7. Understand caching and conditions** | `Cache-Control`, `ETag`, `If-None-Match`, `304` | GET + response | Separate a fresh response from a body reused from cache. |
| **8. Understand redirects** | `Location`, `301/302/303/307/308` | Status + URI | Follow a redirect chain without leaking credentials. |
| **9. Error handling and retries** | Timeouts, `429/503/504`, idempotency, backoff | Method + status + connections | Know when to retry and when to query status. |
| **10. Integration practice** | `curl`, DevTools, Java HttpClient, tracing | All steps | Analyze a complete trace and explain every client decision. |

In step 5, you do not need to learn the entire HTTP/2 frame layout right away; just understand why HTTP/2 supports multiplexing while method/status keep the same semantics. In step 9, never learn retries merely by writing a `for` loop; know the **business effect of the method** first.

### Why Does This Order Matter?

- Without understanding `Content-Type` and `Accept`, `406/415` errors are easily misdiagnosed.
- Without understanding `GET` and representations, `ETag/304` can be confused with a redirect or an empty JSON response.
- Without understanding `POST` and `201/202`, a timeout can lead to duplicate-creating retries.
- Without understanding URLs/origins, HTTP calls through proxies and CORS become hard to debug.
- Without understanding status vs. network errors, `504` and "client timeout" get lumped into one category.

## 14. End-to-End Practice on a Single Use Case

We use an imaginary example: a customer opens product `P-42` and orders two units. The `api.shop.example` domain **is for documentation**, not a live API server.

### Step A — Read Product

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "product-p42-v7"

{"id":"P-42","price":120000,"currency":"VND","available":3}
```

**Questions to answer:** which resource is being read? How do path and query differ? What does `Content-Type` say? Does `available: 3` guarantee reserving three units?

### Step B — Place Order

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-P42-501

{"sku":"P-42","quantity":2}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/O-501
Cache-Control: no-store

{"id":"O-501","status":"pending_payment","total":240000,"currency":"VND"}
```

**Questions to answer:** is this one request or two compared to step A? What does `201` confirm? What is `Location` used for? Why is `pending_payment` not payment success?

### Step C — Revalidate Cache

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "product-p42-v7"

```

If the response is `304 Not Modified`, **no new body exists in this response**; the cache uses the representation from step A. If the product changed, the server may return `200` with new JSON and a new ETag.

### Step D — Simulate a Failure to Think Through Handling

Suppose the `POST` call in step B **reached the server and created the order**, yet the response was lost. The client times out. Learners should propose **looking up order status by correlation ID or retrying with true server-side idempotency** rather than resending `POST` with a new key.

### Step E — Inferring from Status Without Over-Assuming

Other outcomes from the same system:

| Received | What is known | What must not be concluded |
|---|---|---|
| `404` on product GET | Target not found per API policy | The system lost network connectivity |
| `409` on order POST | Business/current-state conflict | Request did not reach the server |
| `202` on report job POST | Request accepted for processing | Report finished exporting |
| `304` on GET with ETag | Validator matches and cache can be reused | Server moved the URI |
| `504` from gateway | Gateway returned HTTP status after waiting too long on upstream | Upstream definitely did not write data |
| TLS error, no HTTP status | No HTTP response received | Status is `500` or `401` |

## 15. `curl` Practice: Reading Messages from Outside In

The commands below **are not expected to work against `.example` domains**; replace with an authorized test API when practicing.

**Read response headers and body:**

```bash
curl -i 'https://api.shop.example/v1/products/P-42?currency=VND' \
  -H 'Accept: application/json'
```

**Observe connection/TLS and request/response:**

```bash
curl -v 'https://api.shop.example/v1/products/P-42'
```

**Send JSON to create an order:**

```bash
curl -i 'https://api.shop.example/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: checkout-demo-501' \
  --data '{"sku":"P-42","quantity":2}'
```

The `--data` option makes `curl` default to `POST`. Before running against an environment with live data, understand order-creation impact, authentication, and deduplication policy.

**Read a conditional request:**

```bash
curl -i 'https://api.shop.example/v1/products/P-42?currency=VND' \
  -H 'If-None-Match: "product-p42-v7"'
```

**Read redirects:** omit `-L` initially to observe `3xx` status and `Location`. When needing to follow redirects, `-L` can cause `curl` to send additional requests; control credentials and method, especially with `POST`.

In `curl -v`, output may contain Authorization/Cookie. **Do not share raw logs containing tokens or personal data.** When a tool reports a code like `000` because no HTTP response was received, that is **not an HTTP status code**.

## 16. Java Practice: Check Status Before Reading Data

With Java 11 or newer, `java.net.http.HttpClient` helps learn the concepts from a concrete call:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpBasicsRoadmap {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.shop.example/v1/products/P-42?currency=VND"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Status = " + response.statusCode());
        System.out.println("Version = " + response.version());
        System.out.println("Content-Type = " +
            response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("ETag = " +
            response.headers().firstValue("ETag").orElse("(none)"));

        if (response.statusCode() == 200) {
            System.out.println("Body = " + response.body());
        } else if (response.statusCode() == 304) {
            System.out.println("304 has no body; cached representation needed");
        } else {
            System.out.println("Read status and API error contract");
        }
    }
}
```

**Two different kinds of failures:**

- If the server returns `404/503`, Java `HttpClient` normally still returns an `HttpResponse` with the HTTP code for the program to inspect.
- If DNS/TLS/connection fails, `send()` may throw an exception before a response exists; in that case, never assign a synthetic `statusCode=500`.

The illustrative code omits real tokens, full exception handling, or JSON schema parsing/validation. Production applications need authorization, safe logging, appropriate timeouts/retries, and body validation before use.

### Does Switching to Async Change HTTP Meaning?

No. Java `client.sendAsync(...)` returns a `CompletableFuture` so the client does not have to immediately block the calling thread; HTTP method/status/headers remain identical. An API can also return `202 Accepted` to indicate **background business processing**. Those are two different kinds of "async": how the client waits versus how the server completes business work.

## 17. Roadmap for Reading a Failed Request

When an integration does not work, use this diagnostic flow:

```mermaid
flowchart TD
    A["Action does not produce expected outcome"] --> B{"Was a request created?"}
    B -- "No" --> C["Check UI event, client logic, cache/service worker"]
    B -- "Yes" --> D{"Is there an HTTP response/status?"}
    D -- "No" --> E["Check DNS, TLS, connection, timeout, CORS/response reading"]
    D -- "Yes" --> F{"Which group does status belong to?"}
    F -- "2xx" --> G["Check Content-Type, body, schema, and business state"]
    F -- "3xx" --> H["Check Location, redirect, or ETag/cache 304"]
    F -- "4xx" --> I["Check request, permissions, format, preconditions, rate limit"]
    F -- "5xx" --> J["Check gateway/upstream, logs, retry policy"]
    E --> K["Evaluate whether side effect may already have happened before retrying POST"]
```

The diagram is a guiding tool. In browsers, CORS errors can prevent JavaScript from reading a response even when the request reached the server; inspect both the Network panel and server logs to conclude.

**If status is `2xx` yet the UI still fails**, check JSON schema, whether the body is empty, parse exceptions, access permissions, and business state. **If `POST` times out**, query status rather than resending by default.

## 18. Table of Easily Confused Term Pairs

| Term pair | Boundary to remember |
|---|---|
| **HTTP / HTTPS** | HTTPS uses HTTP semantics while protecting data on the connection with TLS/QUIC. |
| **HTTP / REST** | HTTP is a protocol; REST is an architectural style, not mandating JSON. |
| **API / endpoint** | API is the interface contract; endpoint is a specific entry point of an operation/resource. |
| **Resource / representation** | Resource is the identified object; representation is content describing its state. |
| **URI / URL** | URI identifies; URL typically specifies how to access the resource. |
| **URL / method** | URL identifies destination; method describes operation intent. |
| **Path / query / fragment** | Path and query help select target/variant per contract; fragment is not sent in the HTTP request. |
| **Request header / response header** | Headers carry semantics within **the message containing them**, e.g., request and response `Content-Type` differ. |
| **`Content-Type` / `Accept`** | Type of **body being sent** vs. type of **response desired**. |
| **HTTP status / business status** | `201` is an HTTP status; `pending_payment` is an order status. |
| **`201` / `202`** | Resource created vs. request merely accepted for processing. |
| **`204` / `304`** | Bodyless success vs. cache validator matched with no body. |
| **`401` / `403`** | Missing/invalid credentials vs. permission denied. |
| **`404` / DNS error** | `404` is an HTTP response; DNS errors usually occur before any response. |
| **`504` / client timeout** | `504` is a status returned by a gateway; client timeout may have no status. |
| **`no-cache` / `no-store`** | May be stored yet must revalidate vs. instruction not to store. |
| **`304` / `307`** | Cache revalidation vs. temporary redirect. |
| **Stateless HTTP / application session** | HTTP does not maintain a mandatory session automatically; apps can still use cookies/tokens and session stores. |
| **Connection reuse / same business session** | Reusing a socket does not give requests the same permissions or transaction. |
| **Async client / async job** | Non-blocking thread while waiting vs. server processing background work. |
| **Idempotent / exactly once** | Repeats have equivalent intended effect vs. guaranteeing single execution at every layer. |

## 19. Self-Check Exercises in Learning Order

### Part A — Identification

1. In `GET /v1/products/P-42 HTTP/1.1`, which part is the method and which part is the target?
2. With `https://api.shop.example/v1/products/P-42?currency=VND#details`, does the server receive the fragment `#details`?
3. Can a product return JSON and HTML from the same URI? In that case, must they be two resources?
4. Server returns `Content-Type: application/json`, and client sent `Accept: application/json`. Do these two headers express the same data direction or different ones?

### Part B — Reading Results

5. Server returns `201 Created` with `{"status":"pending_payment"}`. Has the order been paid?
6. Client receives `304 Not Modified`. Is there a new JSON body to parse?
7. Server returns `202 Accepted` with `jobId`. Has the job finished or is it unknown?
8. What must be remembered about how redirect `307` differs from `303` when the original request was `POST`?

### Part C — Operations

9. Client times out sending `POST` and receives no HTTP status. Can you know for sure the order was not created?
10. Why does using `sendAsync()` not mean the call is running over HTTP/2?
11. Browser and API have different origins; browser sends `OPTIONS` before `POST`. Did the client create two orders?
12. Cache received `max-age=30` and `ETag`. Why might displayed stock data still differ from state at order-placement time?

### Answer Hints

1. `GET` is the method; `/v1/products/P-42` is the target; `HTTP/1.1` is the version represented in the request line.
2. No. Fragments do not travel in HTTP requests.
3. There can be two representations for **one resource** if the server supports it and the contract defines it so.
4. Different: `Accept` is the desired response type; response `Content-Type` describes the body the server returned.
5. Cannot say it is paid. `201` confirms the order resource was created; `pending_payment` is still awaiting payment.
6. No. `304` carries no body; use the cached representation.
7. Final outcome unknown; `202` only confirms acceptance for processing.
8. `307` preserves method/body when following; `303` typically leads to a `GET` request fetching another resource.
9. No. The server may have created the order while the response was lost; query status / deduplicate.
10. `sendAsync()` is a client-side async API; HTTP version is selected at the protocol/connection layer.
11. No. `OPTIONS` may be a CORS preflight; it is not a `POST` order-creation command.
12. Cache reflects a stored representation, not an inventory lock; the server must re-verify when processing `POST`.

## 20. Checklist to Assess Mastery of HTTP Foundations

Check off each capability once you can explain it using **an actual message**, not just by reciting definitions:

- [ ] Correctly identify who is client and who is server **for each hop**, including gateways and microservice calls.
- [ ] Distinguish API, endpoint, resource, representation, HTTP, HTTPS, and REST.
- [ ] Break down a URL into scheme, host, port, path, query, and fragment; know fragments are not sent.
- [ ] Read an HTTP/1.1 request line, method, target, headers, blank line, and body.
- [ ] Explain `GET/HEAD/POST/PUT/PATCH/DELETE`, safe, and idempotent.
- [ ] Read `1xx–5xx` statuses, especially `200/201/202/204/304/401/403/404/409/429/502/503/504`.
- [ ] Distinguish `Content-Type`, `Accept`, content encoding, language, and `Vary`.
- [ ] Explain `Cache-Control`, `ETag`, `If-None-Match`, and how bodies are reused on `304`.
- [ ] Follow `301/302/303/307/308` redirects and control credential forwarding.
- [ ] Distinguish HTTP/1.1, HTTP/2, HTTP/3, HTTPS/TLS, and connection reuse.
- [ ] Distinguish HTTP statuses from transport errors **with no response**.
- [ ] Know why `POST` timeouts create ambiguous outcomes and when an idempotency key is needed.
- [ ] Use `curl`/DevTools/Java HttpClient to read a request–response pair and trace the processing path.
- [ ] Choose between standard Q&A or `202` + job/polling when tasks take long.

**Key takeaway:** learn HTTP by following the **message journey**, from "who calls which resource?" → "what method/headers/body are in the request?" → "which connections and servers does it cross?" → "what status/headers/representation are in the response?" → "how do caching, redirects, content negotiation, and network errors affect it?" Each terminology group is one part of the same picture. Once you can accurately read each request–response turn and clearly separate protocol semantics from business state, you have the foundation to design, integrate, and debug client–server systems safely.
