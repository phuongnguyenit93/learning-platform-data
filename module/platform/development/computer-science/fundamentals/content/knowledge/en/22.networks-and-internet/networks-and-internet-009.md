# HTTP, Requests, Responses, and Protocol Statelessness

When opening a website, a user might see only a **Sign In** button, a course list, or search results. Underneath that interface, the browser and server exchange many **HTTP requests** and **HTTP responses**. Each request specifies a method, target resource, metadata headers, and optionally an uploaded payload; each response carries a status code, metadata, and an optional body.

A key property of HTTP is **protocol-level statelessness**: semantically, the server is not required to remember earlier requests just to interpret each new incoming request. Even so, web applications still support logins, shopping carts, learning progress, and personalized dashboards using **cookies, tokens, session stores, databases, and application-layer state**. Thus, **stateless HTTP never means web applications cannot maintain state**.

This lesson sits in the **Networks and the Internet** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, building computer science foundations across computational thinking, data representation, logic, algorithms, data structures, and complexity while linking concepts to networks, operating systems, databases, and production services.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Describe the role of **HTTP** in web architecture and distinguish it from **TCP, QUIC, TLS, DNS, and IP**.
2. Dissect the main parts of an **HTTP request** and **HTTP response**.
3. Read a text-based HTTP/1.1 message and recognize how HTTP/2 and HTTP/3 differ on the wire.
4. Explain **URL, origin, host, path, query, and fragment**, and how they relate to the HTTP request target.
5. Choose **GET, HEAD, POST, PUT, PATCH, DELETE, and OPTIONS** accurately by semantics.
6. Distinguish **safe**, **idempotent**, and **cacheable** methods, plus how they govern retries.
7. Interpret status-code classes **1xx–5xx** and standard API status codes.
8. Identify key headers such as **`Content-Type`, `Accept`, `Authorization`, `Host`, `Cache-Control`, `ETag`, `Cookie`, and `Set-Cookie`**.
9. Distinguish **message body**, representation, media type, and content encoding.
10. Explain HTTP **statelessness** without confusing it with reused TCP connections.
11. Contrast **session cookies**, server-side sessions, bearer tokens, and their security boundaries.
12. Analyze HTTP caching, conditional requests, `ETag`, and **`304 Not Modified`** responses.
13. Understand practical differences between HTTP/1.1, HTTP/2, and HTTP/3.
14. Explain HTTPS, TLS, proxies/CDNs, and trust boundaries.
15. Build and call a sample HTTP API using standard-library Python.
16. Handle JSON, byte-accurate lengths, input validation errors, and appropriate status codes.
17. Spot risks such as **CSRF, CORS confusion, token leaks, sensitive logs, and duplicate retries**.
18. Reason about timeouts, latency, idempotency keys, and backpressure.
19. Choose API design strategies that aid testability, scalability, and observability.
20. Solve exercises covering message parsing, endpoint design, and real-world incidents.

## 2. What Is HTTP?

**Hypertext Transfer Protocol (HTTP)** is an application-layer protocol for exchanging messages with **request–response** semantics. It powers websites, APIs, file downloads, and web services across the Internet.

Typical flow:

1. **Client** constructs a request.
2. Request travels to a system capable of serving the target resource.
3. **Server** returns a response containing a status code and relevant metadata/body.
4. Client processes the response to render UI or trigger subsequent calls.

~~~mermaid
sequenceDiagram
    participant C as Browser / API client
    participant S as HTTP server
    C->>S: GET /courses HTTP/1.1
    S-->>C: 200 OK + course list data
    C->>S: GET /courses/42 HTTP/1.1
    S-->>C: 200 OK + course details
~~~

This depicts **application-level exchange**—not a guarantee every request hits one single origin box directly. CDNs, reverse proxies, load balancers, and caches often sit in between.

### 2.1. What Does HTTP Carry?

HTTP moves **structured messages** carrying header metadata plus optional payload content—HTML, JSON, images, PDFs, raw binary bytes, or other media types.

### 2.2. HTTP Is Not a Programming Language

HTTP defines message structure and method/status semantics. Servers can be written in Python, Java, Go, Rust, JavaScript, or any language speaking HTTP.

### 2.3. HTTP Is Not Synonymous with REST

HTTP transports RESTful APIs, RPC, GraphQL, file transfers, and more. **REST is an architectural style**, not another name for HTTP.

## 3. Where Does HTTP Sit in the Network Stack?

Simplified stack view:

~~~text
Application:     HTTP / API / HTML / JSON
Security layer:  TLS (typically with HTTPS)
Transport:       TCP (common for HTTP/1.1, HTTP/2)
                 QUIC over UDP (HTTP/3)
Network:         IP and routing mechanisms
Link:            Ethernet, Wi-Fi, etc.
~~~

### 3.1. TCP Is Not HTTP

TCP delivers a **reliable, ordered byte stream** at the transport layer. TCP has no idea that `GET /courses` asks for a course list—that meaning belongs purely to HTTP.

### 3.2. What Is HTTPS?

**HTTPS** runs HTTP protected by **TLS** over an appropriate transport. TLS authenticates endpoints via certificate chains/trust stores and protects confidentiality and integrity on the covered connection.

HTTPS **never validates whether a JSON payload is business-valid**, nor does it stop an authorized reverse proxy or server from reading decrypted requests.

### 3.3. HTTP/3 Uses QUIC

HTTP/3 runs atop **QUIC**, a transport built over UDP integrating TLS 1.3 security, multiplexed streams, and loss recovery. Never state that **every HTTP version runs over TCP**.

### 3.4. What Role Does DNS Play?

DNS maps domain names to network addresses. HTTP itself is not DNS, and not every HTTP request triggers a fresh DNS lookup—browsers/OSes reuse DNS caches, direct IPs, proxies, and service records.

## 4. The Request–Response Model

A typical HTTP request contains:

- **Method:** what the client asks to do semantically.
- **Request target:** which resource path and query.
- **Protocol version:** HTTP/1.1, HTTP/2, HTTP/3, etc.
- **Header fields:** metadata about request, media type, auth, caching, etc.
- **Content/body:** optional payload (such as JSON for a creation call).

A typical HTTP response contains:

- **Status code:** outcome per HTTP semantics.
- **Header fields:** content type, cache rules, cookies, etc.
- **Content/body:** optional payload allowed by method and status rules.

~~~mermaid
flowchart LR
    C["Client"] -->|"Method + target + fields + content"| S["Server"]
    S -->|"Status + fields + content"| C
~~~

### 4.1. Do Requests Always Carry a Body?

No. `GET` normally carries no request body in standard usage. `POST`, `PUT`, and `PATCH` commonly carry bodies whose meaning depends on the method and endpoint.

### 4.2. Do Responses Always Carry a Body?

No. **`204 No Content`**, **`304 Not Modified`**, replies to `HEAD`, and similar responses omit message bodies per spec. Never assume every `2xx` status comes with a JSON body.

### 4.3. Headers Are Metadata, Not Arbitrary Payload

Headers carry protocol metadata while bodies carry application data. Stuffing secrets into custom headers never encrypts them or hides them from proxy logs.

## 5. A Text-Based HTTP/1.1 Request

Example client request for a course list:

~~~http
GET /api/courses?page=2&limit=10 HTTP/1.1
Host: learning.example
Accept: application/json
User-Agent: StudyClient/1.0

~~~

Line breakdown:

| Part | Value in Example | Meaning |
| --- | --- | --- |
| Method | `GET` | Fetch current representation of resource |
| Request target | `/api/courses?page=2&limit=10` | Path and query parameters |
| Version | `HTTP/1.1` | HTTP/1.1 message syntax |
| `Host` | `learning.example` | Target host/authority info |
| `Accept` | `application/json` | Client prefers/accepts JSON |
| `User-Agent` | `StudyClient/1.0` | Client identifier metadata |
| Blank line | Separates headers from body | Request body here is empty |

**Note:** Displayed line breaks are for readability. On the wire, HTTP/1.1 specifies **`CRLF` (`\r\n`)** line endings—never treat code blocks as exact byte dumps.

### 5.1. Why Is `Host` Crucial?

One IP address often hosts many domain names. HTTP/1.1's `Host` header tells the server/reverse proxy which requested hostname/authority to route to.

In HTTP/2 and HTTP/3, authority travels in the **`:authority`** pseudo-header rather than a raw HTTP/1.1 `Host:` text line.

### 5.2. Is Query String a Form Body?

No. The query string is part of the URI/request target. Servers parse `page=2&limit=10` per API spec. Even `POST` endpoints can read parameters from the query, body, or both.

## 6. A Text-Based HTTP/1.1 Response

Simple response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5
Cache-Control: no-store

Hello
~~~

Breakdown:

- **`HTTP/1.1 200 OK`:** HTTP/1.1 status line, code `200`.
- **`Content-Type`:** media type and charset of the payload.
- **`Content-Length: 5`:** payload is 5 ASCII bytes.
- **`Cache-Control: no-store`:** instructs caches not to store this response.
- **`Hello`:** response body.

### 6.1. Reason Phrases Do Not Govern Meaning

In HTTP/1.1, `OK` after `200` is a human-readable reason phrase. Clients inspect **numeric code `200`**, not English wording. HTTP/2 and HTTP/3 omit reason phrases completely.

### 6.2. `Content-Length` Is Not Always Present

Boundary framing varies by version and transfer mode: HTTP/1.1 uses `Content-Length`, `Transfer-Encoding: chunked`, or bodyless status rules; HTTP/2 and HTTP/3 use binary frames.

### 6.3. Are Header Names Case-Sensitive?

**Header field names are case-insensitive** per HTTP specs. **Header values**, however, often carry case-sensitive parts (tokens, ETags, parameters)—never blindly lowercase arbitrary values.

## 7. URL, URI, Origin, and Authority

Examine the URL:

~~~text
https://learning.example:8443/api/courses/42?lang=vi&view=compact#reviews
~~~

Parts:

| Component | Value | Role |
| --- | --- | --- |
| Scheme | `https` | Protocol scheme |
| Host | `learning.example` | Target hostname |
| Port | `8443` | Explicit service port |
| Path | `/api/courses/42` | Resource path |
| Query | `lang=vi&view=compact` | Query parameters for server |
| Fragment | `reviews` | Client-side document anchor/state |

### 7.1. Are Fragments Sent in HTTP Request Targets?

**Fragments after `#` are never transmitted in standard HTTP request targets.** Browsers and client apps interpret them locally.

### 7.2. What Is an Origin?

On the web, an **origin** is the tuple **(scheme, host, port)**. For example:

- `https://learning.example`
- `https://learning.example:8443`

are **two distinct origins** because their ports differ.

### 7.3. Knowing a URL Path Does Not Grant Permission

Knowing `/api/users/42` does not mean a client is authorized to read user 42's data. Servers must enforce identity and authorization checks on every protected request.

### 7.4. URLs Are Untrusted Input

Clients can tamper with paths and queries freely: huge strings, bad encodings, duplicate keys, negatives, or special characters. Servers must always parse and validate strictly.

## 8. HTTP Methods: Semantics Matter More Than Names

Common methods:

| Method | Core Semantics | API Example |
| --- | --- | --- |
| **`GET`** | Retrieve current representation of resource | `GET /courses/42` |
| **`HEAD`** | Retrieve metadata like `GET` without response body | `HEAD /courses/42` |
| **`POST`** | Ask target resource to process payload per endpoint semantics | `POST /enrollments` |
| **`PUT`** | Create or replace resource state with sent representation | `PUT /preferences/42` |
| **`PATCH`** | Apply partial modification using a patch format | `PATCH /profiles/42` |
| **`DELETE`** | Remove/unlink target resource state per server rules | `DELETE /sessions/current` |
| **`OPTIONS`** | Query supported communication options/capabilities | `OPTIONS /api/courses` |

### 8.1. Never Use `GET` for Intentional State Mutations

`GET` is **safe**: clients do not request or accept responsibility for meaningful state changes. Servers may log or cache `GET`, yet must never design `GET /charge-card` so visiting a link bills someone.

### 8.2. `POST` Is Not Exclusively "Create"

`POST` creates resources, triggers workflows, runs complex searches, or executes actions—defined per API resource contract.

### 8.3. `PUT` Is Not `PATCH`

`PUT` supplies a full replacement state for the target resource. `PATCH` supplies a **set of changes** (such as JSON Merge Patch or JSON Patch, each with exact rules).

### 8.4. `DELETE` Need Not Physically Wipe Database Rows

Servers may soft-delete, unlink, or archive per retention policy as long as API contracts remain clear—never assume `DELETE` instantly scrubs backups.

## 9. Safe, Idempotent, and Cacheable Are Three Distinct Properties

| Property | Meaning | Key Question |
| --- | --- | --- |
| **Safe** | Semantically read-only; requests no meaningful state change | Will calling this trigger a business mutation? |
| **Idempotent** | Repeating identical requests produces the same intended server state as one call | Does retrying cause extra unintended changes? |
| **Cacheable** | Response may be stored and reused per protocol/policy | Can caches answer without hitting origin? |

### 9.1. Standard Methods Matrix

| Method | Safe | Idempotent by Method Semantics | Notes |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Cacheable when permitted |
| `HEAD` | Yes | Yes | Interacts with metadata/caches |
| `OPTIONS` | Yes | Yes | Capability discovery |
| `PUT` | No | Yes | Sends full desired target state |
| `DELETE` | No | Yes | Status code may vary across repeats |
| `POST` | No | Not guaranteed in general | Can be made idempotent per API design |
| `PATCH` | No | Not guaranteed in general | Specific patches may be idempotent |

**Idempotent does not mean identical responses every time.** A first `DELETE` may return `204`, a second `404`, yet the resource state stays deleted cleanly.

### 9.2. Do Logs and Metrics Break Idempotency?

Routine logging or metrics bumps on repeated `GET`/`PUT` calls do not violate HTTP safety/idempotency—those properties describe the **intended semantic effect**, not every log byte on disk.

### 9.3. Cacheability Depends on More Than Method

`GET` is commonly cacheable per headers; even `POST` allows caching under narrow spec rules, though **general APIs should never cache `POST` by default**. Status codes, `Cache-Control`, auth headers, and `Vary` all govern caching.

## 10. `GET` and `HEAD` in Practice

Requesting a lesson page:

~~~http
GET /lessons/42 HTTP/1.1
Host: learning.example
Accept: text/html

~~~

Server response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: public, max-age=60

<html><body>Lesson 42</body></html>
~~~

### 10.1. `HEAD` Queries Metadata Only

~~~http
HEAD /lessons/42 HTTP/1.1
Host: learning.example

~~~

A `HEAD` response **omits the body**, returning headers matching an equivalent `GET` where applicable.

### 10.2. When Is `HEAD` Useful?

- Checking resource existence or freshness.
- Inspecting `Content-Type`, `ETag`, `Content-Length`, or modification time.
- Skipping large downloads until needed.

### 10.3. Do Not Assume `HEAD` Costs Zero Server Work

Computing headers like `ETag` or querying auth/DB can still consume server CPU—`HEAD` saves **network body bytes**, not necessarily server compute.

## 11. `POST`, `PUT`, and `PATCH`: Choosing by Contract

### 11.1. `POST` Creating an Enrollment

~~~http
POST /api/enrollments HTTP/1.1
Host: learning.example
Content-Type: application/json
Accept: application/json

{"courseId":42}
~~~

This is a **structural example** (real HTTP/1.1 includes `Content-Length` or chunked framing when sending a body).

Server response:

~~~http
HTTP/1.1 201 Created
Location: /api/enrollments/981
Content-Type: application/json

{"id":981,"courseId":42,"status":"active"}
~~~

### 11.2. `PUT` Setting Full Desired State

~~~http
PUT /api/users/42/preferences HTTP/1.1
Host: learning.example
Content-Type: application/json

{"language":"vi","theme":"dark"}
~~~

If defined as the complete preferences state, repeating this request overwrites identically rather than creating duplicate preference objects.

### 11.3. `PATCH` Applying Partial Modifications

~~~http
PATCH /api/users/42/preferences HTTP/1.1
Host: learning.example
Content-Type: application/merge-patch+json

{"theme":"light"}
~~~

This uses **JSON Merge Patch**—not every `PATCH` endpoint interprets JSON identically.

### 11.4. Check Patch Idempotency Carefully

Setting `theme = "light"` is idempotent; applying `score += 10` is **not** idempotent. Inspect **payload semantics and API specs**, not just the method name `PATCH`.

## 12. HTTP Status Code Classes

Three-digit codes grouped by leading digit:

| Class | General Meaning | Examples |
| --- | --- | --- |
| **`1xx`** | Informational interim response | `100 Continue` |
| **`2xx`** | Request succeeded per semantics | `200 OK`, `201 Created`, `204 No Content` |
| **`3xx`** | Redirection or cache validation | `301`, `302`, `304`, `307`, `308` |
| **`4xx`** | Client-side request error | `400`, `401`, `403`, `404`, `409`, `429` |
| **`5xx`** | Server or upstream failure | `500`, `502`, `503`, `504` |

### 12.1. Status Codes Alone Are Not Full Domain Semantics

Returning HTTP `200` with `{"success":false}` confuses HTTP intermediaries and clients. Use accurate HTTP status codes paired with structured, non-leaking error bodies.

### 12.2. Same Error, Multiple Valid Status Choices

APIs differ on `400` vs. `422` for validation failures. What matters most is **consistency, documentation, and preserving HTTP class semantics**.

## 13. `2xx` Codes and Bodyless Responses

| Code | Practical Meaning |
| --- | --- |
| **`200 OK`** | Succeeded, normally carrying a representation/result |
| **`201 Created`** | One or more new resources created |
| **`202 Accepted`** | Accepted for processing; **not yet finished** |
| **`204 No Content`** | Succeeded with zero response body |
| **`206 Partial Content`** | Returns requested byte range of representation |

### 13.1. `201` and `Location`

When creating an enrollment, return **`201 Created`** with a `Location` header pointing to the newly created resource URI.

### 13.2. `202` for Asynchronous Jobs

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/jobs/job-123

{"jobId":"job-123","state":"queued"}
~~~

`202` means **queued for work**, not graded or emailed yet—clients need a status URL or webhook per contract.

### 13.3. Never Return a JSON Body on `204`

`204 No Content` carries no body by spec; clients must not try parsing JSON from `204` responses.

### 13.4. `206` for Partial Content

Range requests fetch slices of large resources, receiving `206` plus `Content-Range`. Multi-range and resume contracts require careful server support.

## 14. `3xx` Codes, Redirects, and Cache Validation

| Code | Key Point |
| --- | --- |
| **`301 Moved Permanently`** | Permanent redirect (legacy UAs may flip POST->GET) |
| **`302 Found`** | Temporary redirect (legacy UAs may flip POST->GET) |
| **`303 See Other`** | Redirects client to another URI, normally via `GET` |
| **`304 Not Modified`** | Cached copy remains valid; **carries no body** |
| **`307 Temporary Redirect`** | Temporary redirect **preserving original method** |
| **`308 Permanent Redirect`** | Permanent redirect **preserving original method** |

### 14.1. Why `307`/`308` Matter

Flipping `POST` into `GET` unintentionally breaks API mutations. `307` and `308` explicitly preserve the HTTP method across redirects.

### 14.2. Redirects Carry Security Risks

Clients carrying `Authorization` headers, cookies, or sensitive bodies must **strip/restrict credentials** when redirected across origins.

### 14.3. `304` Is Not an Error

`304` tells caches to reuse stored representations after **`If-None-Match`** or **`If-Modified-Since`** validation—not a server crash.

## 15. `4xx` Codes for APIs

| Code | Typical Scenario |
| --- | --- |
| **`400 Bad Request`** | Malformed syntax or invalid request input |
| **`401 Unauthorized`** | Missing or invalid authentication credentials |
| **`403 Forbidden`** | Authenticated or not, caller lacks permission |
| **`404 Not Found`** | Missing resource (or hidden intentionally for privacy) |
| **`405 Method Not Allowed`** | Resource exists, HTTP method unsupported there |
| **`409 Conflict`** | State conflict (e.g., already enrolled, duplicate state) |
| **`412 Precondition Failed`** | Client precondition (like `If-Match`) failed |
| **`413 Content Too Large`** | Request body exceeds server limit |
| **`415 Unsupported Media Type`** | Request `Content-Type` unsupported |
| **`422 Unprocessable Content`** | Valid JSON/syntax, failed semantic/domain validation |
| **`429 Too Many Requests`** | Client exceeded rate limits |

### 15.1. `401` and `403` Are Distinct

Missing/invalid credentials trigger `401` (*unauthenticated*); valid identity lacking authorization triggers `403` (*forbidden*).

### 15.2. `405` Should Include `Allow`

`405` responses list supported methods in the `Allow` header per spec.

### 15.3. `409` vs. `412`

- **`409`:** domain/state conflict detected server-side (e.g., seat full).
- **`412`:** explicit HTTP conditional header (`If-Match`) evaluated false.

### 15.4. `429` and Backpressure

`429` enforces rate limits/admission control, though clients must actually honor `Retry-After` and back off rather than hammering endlessly.

## 16. `5xx` Codes and Proxy Paths

| Code | Typical Meaning |
| --- | --- |
| **`500 Internal Server Error`** | Unexpected failure preventing completion |
| **`501 Not Implemented`** | Server lacks functionality needed for request |
| **`502 Bad Gateway`** | Proxy/gateway got an invalid response from upstream |
| **`503 Service Unavailable`** | Temporarily overloaded or under maintenance |
| **`504 Gateway Timeout`** | Proxy/gateway timed out waiting on upstream |

### 16.1. `502` and `504` Commonly Come From Reverse Proxies

Typical path:

~~~text
Client -> CDN -> Load balancer -> API server -> Database
~~~

When the API server stalls, the load balancer emits `504`—never blame the browser merely upon seeing `504`.

### 16.2. Never Leak Stack Traces in `500` Replies

Return a generic error plus a **`request_id`** correlation key to clients, keeping full stack traces in access-controlled server logs.

### 16.3. Retrying `5xx` Requires Care

While `5xx` errors can be transient, **retrying non-idempotent `POST` writes** risks duplicating side effects if the upstream already committed before the timeout.

## 17. Header Fields: Metadata and Contracts

| Header | Purpose |
| --- | --- |
| **`Host`** | Request authority in HTTP/1.1 |
| **`Accept`** | Response media types client accepts |
| **`Content-Type`** | Media type of attached body |
| **`Content-Length`** | Byte length for message framing |
| **`Accept-Encoding`** | Content encodings client can decode (`gzip`, `br`) |
| **`Content-Encoding`** | Encoding applied to payload |
| **`Authorization`** | Authentication credentials per scheme |
| **`WWW-Authenticate`** | Server auth challenge on `401` |
| **`Cookie`** | Client sends stored matching cookies |
| **`Set-Cookie`** | Server asks client to store/update cookies |
| **`Cache-Control`** | Caching directives |
| **`ETag`** | Representation version validator |
| **`If-None-Match`** | Conditional fetch unless ETag matches |
| **`If-Match`** | Conditional mutation only if ETag matches |
| **`Location`** | Target URI for redirect or `201 Created` |
| **`Origin`** | Requesting web origin in browser calls |
| **`Access-Control-Allow-Origin`** | CORS policy response header |

### 17.1. Multi-Value and Non-Foldable Headers

Not every repeated header safely merges with commas—notably **`Set-Cookie`**. Always use standard HTTP libraries rather than naive header splitting.

### 17.2. Do Not Confuse Header Names with Values

Header names are case-insensitive; values like `Bearer abc...` or `ETag` tokens obey their own exact syntax rules.

## 18. `Content-Type`, `Accept`, and Content Negotiation

`Content-Type` describes the body you *send*. `Accept` states what media types you *want back*.

Example:

~~~http
POST /api/reviews HTTP/1.1
Host: learning.example
Content-Type: application/json
Accept: application/json

{"lessonId":42,"rating":5}
~~~

### 18.1. JSON Is Bytes on the Wire, Not Python Objects

Clients serialize objects to UTF-8 JSON bytes; servers parse and strictly validate **types, ranges, array sizes, nesting depth, and authorization**.

### 18.2. Common Media Types

- **`text/html`**: HTML documents.
- **`text/plain; charset=utf-8`**: plain UTF-8 text.
- **`application/json`**: JSON data.
- **`application/octet-stream`**: arbitrary binary bytes.
- **`application/pdf`**: PDF documents.
- **`multipart/form-data`**: multi-part form/file uploads.

### 18.3. `415` and `406`

- **`415 Unsupported Media Type`:** server rejects the request's `Content-Type`.
- **`406 Not Acceptable`:** server cannot produce any format matching `Accept`.

### 18.4. Charsets

Always align UTF-8 encoding/decoding at the byte level for text/JSON formats.

## 19. Message Body, `Content-Length`, and Framing

Because HTTP rides over byte streams, peers must agree on message boundaries.

### 19.1. HTTP/1.1 and `Content-Length`

~~~http
POST /api/numbers HTTP/1.1
Host: learning.example
Content-Type: application/json
Content-Length: 13

{"a":1,"b":2}
~~~

`{"a":1,"b":2}` is 13 ASCII bytes, so `Content-Length: 13`. For multi-byte UTF-8 payloads, **never pass character count (`len(text)`) as `Content-Length`**—always pass encoded **byte length**.

### 19.2. Chunked Transfer Coding

HTTP/1.1 supports `Transfer-Encoding: chunked` when total byte length isn't known upfront. HTTP/2 and HTTP/3 replace chunked encoding with native **binary frame lengths**.

### 19.3. Why Framing Is a Security Boundary

When a proxy and origin disagree on `Content-Length` vs. `Transfer-Encoding`, attackers exploit **HTTP request smuggling**. Always run vetted HTTP parsers rather than hand-rolled HTTP/1.1 parsers.

### 19.4. Never Blindly Trust `Content-Length`

`Content-Length` comes from untrusted peers—enforce max size limits, timeouts, and incomplete-body checks.

## 20. `Content-Encoding` vs. `Transfer-Encoding`

| Header | Meaning |
| --- | --- |
| **`Content-Encoding: gzip`** | Representation payload itself is gzip-compressed |
| **`Accept-Encoding: gzip, br`** | Client advertises supported decoders |
| **`Transfer-Encoding: chunked`** | HTTP/1.1 hop-by-hop wire framing |
| **`Content-Type: application/json`** | Underlying media type after decoding `Content-Encoding` |

### 20.1. Benefits of Compression

Compressing HTML/JSON saves bandwidth at the cost of CPU/RAM compression work.

### 20.2. Risks of Compressed Payloads

Tiny compressed bodies can expand enormously (**decompression bombs**). Bound both compressed wire bytes and **decompressed output bytes**.

### 20.3. Compression Is Not Encryption

Gzip/Brotli shrink bytes—they provide zero secrecy or authenticity. TLS secures transport.

## 21. Protocol Statelessness of HTTP

**Stateless** at protocol level means each HTTP request contains everything needed for the server to interpret it in resource context without requiring HTTP itself to preserve conversational session state between requests.

Example:

~~~text
Request 1: GET /api/courses/42
Response 1: 200 + data

Request 2: GET /api/courses/42
Response 2: 200 + data
~~~

Interpreting Request 2 does not require HTTP to recall Request 1.

### 21.1. Stateless Does Not Mean "The Server Stores Nothing"

Servers still maintain:
- Course databases.
- Session stores.
- Caches.
- User accounts.
- Logs and metrics.
- Rate-limit counters.
- Async job state.

The key distinction is that **the HTTP protocol itself imposes no mandatory client conversation memory** between requests.

### 21.2. Stateless Does Not Mean Requests Are Independent of Shared State

Two concurrent requests mutate the same DB tables—always enforce **database transactions and concurrency controls**.

### 21.3. Stateless Does Not Mean Connectionless

Reusing one persistent HTTP/1.1 TCP socket, HTTP/2 stream multiplexer, or QUIC connection **does not contradict HTTP request statelessness**.

## 22. Cookies: Carrying State Across Requests

A server sets a cookie via `Set-Cookie`:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session_id=opaque_value; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"authenticated":true}
~~~

On matching future requests, the browser sends:

~~~http
GET /api/me HTTP/1.1
Host: learning.example
Cookie: session_id=opaque_value

~~~

### 22.1. Where Are Cookies Stored?

Stored client-side in the browser's cookie jar and attached per policy—**HTTP stays stateless**, while the app looks up the cookie's session ID on the server.

### 22.2. Cookies Are Not Always Session IDs

Cookies can store UI preferences too, though **clients can read or tamper with cookies** unless opaque/signed/encrypted—never trust raw unauthenticated cookie claims.

### 22.3. Key Cookie Attributes

- **`Secure`:** transmit only over encrypted transport (HTTPS).
- **`HttpOnly`:** blocks ordinary JavaScript `document.cookie` reads (helps curb cookie theft via XSS, without curing XSS).
- **`SameSite`:** controls cross-site cookie attachment (`Lax`/`Strict`/`None`); reduces but does not fully replace CSRF defenses.
- **`Path`/`Domain`:** scopes attachment; **never an authorization control**.
- **`Max-Age`/`Expires`:** sets lifetime.

### 22.4. Critical Warning

**`HttpOnly` does not stop browsers from automatically sending cookies** in cross-site requests—so `HttpOnly` alone never prevents CSRF.

## 23. Server-Side Sessions: Still Stateless at the HTTP Layer

Classic session flow:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as API server
    participant D as Session store / DB
    B->>A: POST /login + credentials
    A->>D: Create session record
    D-->>A: session_id
    A-->>B: Set-Cookie: session_id=...
    B->>A: GET /me + Cookie
    A->>D: Look up session & check expiry/permissions
    D-->>A: user_id, session state
    A-->>B: 200 + authorized profile
~~~

### 23.1. Where Does Statelessness Sit?

Every request carries an explicit `session_id` inside `Cookie`; the server fetches app state by ID rather than relying on protocol memory inside HTTP.

### 23.2. Advantages

- Central instant session revocation (logout everywhere).
- Managed session policies and TTLs.
- Cookie holds only an opaque random token, leaking no user profile.

### 23.3. Trade-Offs

- Session store availability and latency matter on every request.
- Requires cleanup, rotation (prevent session fixation), and multi-node sharing.

### 23.4. Never Put Session IDs in URLs

URL query parameters leak into browser history, `Referer` headers, server access logs, and shared links.

## 24. Bearer Tokens and API Authentication

Clients send tokens in `Authorization`:

~~~http
GET /api/me HTTP/1.1
Host: learning.example
Authorization: Bearer opaque_or_signed_token

~~~

Servers verify signatures or DB lookups, expiry, audience (`aud`), issuer (`iss`), scopes, and revocation status.

### 24.1. Tokens Do Not Make APIs Automatically Safe

A **bearer token** grants access to anyone holding it—protect against leaks in URLs, logs, analytics, or insecure browser storage.

### 24.2. Not All Tokens Are JWTs

Many systems use opaque database tokens. **Signed JWTs are readable plaintext Base64Url by default** (signing provides integrity, not encryption), and servers must strictly verify algorithms, keys, and claims.

### 24.3. Tokens Need Not Be Purely Stateless

Checking revocation lists or live user permissions still hits server state. "Stateless token" is an **auth architecture choice**, not an HTTP mandate.

### 24.4. Authentication vs. Authorization

- **Authentication:** who is making this call?
- **Authorization:** is this caller allowed to perform this action on this resource?

A valid token **never grants permission to read another user's private records**.

## 25. Cookie Sessions vs. Bearer Tokens

| Aspect | Cookie Session ID | `Authorization: Bearer` Token |
| --- | --- | --- |
| Who attaches it | Browser sends automatically per rules | Client app sets header explicitly |
| Server lookup | Usually queries session store | Signature check locally or store lookup |
| Core risks | Session hijacking, CSRF | Token theft, log leaks, over-broad scopes |
| Expiration | Cookie expiry + store TTL | Token `exp` + revocation policy |
| Revocation | Straightforward server deletion | Depends on token type & revocation store |
| Client storage | Browser cookie jar | App-managed memory/storage |
| Hardening | `Secure`, `HttpOnly`, `SameSite`, CSRF tokens | TLS, tight scopes/audience, rotation |

### 25.1. No Universal Winner

Securely configured `HttpOnly` cookies work great for browser web apps; bearer tokens suit mobile clients and service-to-service APIs.

### 25.2. Enforce Authorization on Every Backend Request

Hiding a UI button does zero security—backends must validate identity and object permissions on every protected request.

### 25.3. Never Trust Client-Supplied `user_id` Without Verification

If a client requests `/users/123`, verify that the authenticated caller owns `123` or holds admin rights.

## 26. HTTP Caching: Cutting Latency and Origin Load

Responses can be cached in browsers, proxies, or CDNs:

~~~mermaid
flowchart LR
    B["Browser"] --> BC["Browser cache"]
    BC --> C["CDN / shared cache"]
    C --> O["Origin server"]
    O --> DB["Database"]
~~~

### 26.1. Benefits of Caching

- Lower user-perceived network latency.
- Lower origin bandwidth.
- Lower database and API CPU load.
- Higher peak request capacity.

### 26.2. A Cache Is Not Your Source of Truth

Cached entries go stale and evict—never store unpersisted authoritative business records solely inside caches.

### 26.3. Stateless Requests Still Support Caches

HTTP statelessness governs protocol request semantics; intermediate proxies and browsers still cache eligible representations cleanly.

### 26.4. Not Every Response Should Be Cached

Rules depend on method, status, `Cache-Control`, authorization headers, and cache keys—private user data must never bleed across shared CDN caches.

## 27. `Cache-Control` and Storage Scope

| Directive | Practical Meaning |
| --- | --- |
| **`no-store`** | Do not store request or response in any cache |
| **`no-cache`** | May store, yet **must revalidate** with origin before reuse |
| **`private`** | Private client cache only; never store in shared CDN/proxy |
| **`public`** | Eligible for shared caches where applicable |
| **`max-age=N`** | Freshness lifetime in seconds |
| **`s-maxage=N`** | Shared-cache freshness override in seconds |
| **`must-revalidate`** | Once stale, must revalidate rather than serving stale |
| **`immutable`** | Advises clients content at this URL will not change while fresh |

### 27.1. `no-cache` Is Not `no-store`

`no-cache` allows storing copies while forcing origin revalidation; `no-store` prohibits caching altogether—crucial for sensitive payloads.

### 27.2. Content-Hashed Static Assets

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=31536000, immutable
Content-Type: application/javascript

/* Hypothetical asset content */
~~~

When filenames embed a content hash (`app.a1b2c3.js`), long `max-age` + `immutable` works cleanly because updates publish under new URLs.

### 27.3. Personalized Responses

Use `Cache-Control: private` or `no-store` for private user data. Remember `private` still caches in the browser on shared computers, and `no-store` never replaces proper server auth.

### 27.4. Match Cache Lifetimes to Business Needs

Public course catalogs tolerate minutes of caching; payment statuses and permissions demand strict freshness or `no-store`.

## 28. `ETag` and Conditional `GET`

An **`ETag`** validates whether a cached copy still matches the server's current state.

Initial fetch:

~~~http
GET /api/courses/42 HTTP/1.1
Host: learning.example

~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "course42-v7"
Cache-Control: private, max-age=0

{"id":42,"title":"Computer Science"}
~~~

Later revalidation:

~~~http
GET /api/courses/42 HTTP/1.1
Host: learning.example
If-None-Match: "course42-v7"

~~~

If unchanged, server returns:

~~~http
HTTP/1.1 304 Not Modified
ETag: "course42-v7"
Cache-Control: private, max-age=0

~~~

### 28.1. Why Does `304` Omit the Body?

The client already holds the matching representation locally and updates its metadata headers—saving payload bandwidth.

### 28.2. `ETag` Need Not Be a Content Hash

It is an opaque server-chosen validator (version, hash, timestamp tag)—clients treat it strictly opaquely.

### 28.3. Strong vs. Weak `ETag`

Strong ETags guarantee byte-for-byte equivalence; weak ETags prefixed with `W/` indicate semantic equivalence and cannot satisfy strong byte-range/update preconditions.

### 28.4. Freshness vs. Validation

- **Freshness (`max-age`):** reuse cached response without contacting origin.
- **Validation (`ETag` + `If-None-Match`):** ask origin whether stored copy is still current.

## 29. `If-Match` and Optimistic Concurrency Control

`If-Match` prevents lost updates during concurrent edits:

1. Client A reads profile `v7`.
2. Client B reads profile `v7`.
3. Client B writes update -> becomes `v8`.
4. Client A sends `PUT` with `If-Match: "profile-v7"`.

### 29.1. Conditional Update

~~~http
PUT /api/profiles/42 HTTP/1.1
Host: learning.example
Content-Type: application/json
If-Match: "profile-v7"

{"displayName":"Lan"}
~~~

Server detects current version is `v8` and rejects with:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json

{"error":"resource_changed"}
~~~

### 29.2. Why Enforce This Atomically on the Server?

Frontend checks race easily—enforce the version check **atomically inside the database transaction**.

### 29.3. Align Validators Carefully

Keep `ETag` generation and `If-Match` validation synchronized cleanly across representations and DB columns.

### 29.4. `412` vs. `409`

Use `412` when an HTTP precondition header (`If-Match`) fails; use `409` for domain conflicts without precondition headers.

## 30. Content Negotiation and `Vary`

One URL can return localized representations:

~~~http
GET /api/courses/42 HTTP/1.1
Host: learning.example
Accept-Language: vi

~~~

vs.

~~~http
GET /api/courses/42 HTTP/1.1
Host: learning.example
Accept-Language: en

~~~

### 30.1. URL-Only Cache Poisoning Risk

If a shared cache ignores `Accept-Language`, English callers receive cached Vietnamese responses.

### 30.2. The `Vary` Header

~~~http
Vary: Accept-Language
~~~

instructs caches to key entries by `Accept-Language` alongside the URL.

### 30.3. Keep Variants Deliberate

Either include variant headers in `Vary` or keep variants explicit in query parameters/paths—ensure cache keys capture everything affecting output.

### 30.4. Watch `Vary: Origin`

APIs reflecting dynamic `Access-Control-Allow-Origin` values must return `Vary: Origin` so CDNs do not cache one origin's CORS headers for another.

## 31. Same-Origin Policy and CORS

Browsers enforce the **Same-Origin Policy (SOP)** restricting scripts on one origin from reading responses from another origin.

**Cross-Origin Resource Sharing (CORS)** uses HTTP headers so servers can explicitly grant cross-origin browser access.

For instance, script at `https://app.example` calling `https://api.example` crosses origins.

### 31.1. CORS Response

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example
Vary: Origin
Content-Type: application/json

{"items":[]}
~~~

### 31.2. Preflight Requests

For non-simple cross-origin methods/headers, browsers send an `OPTIONS` preflight first:

~~~http
OPTIONS /api/courses/42 HTTP/1.1
Host: api.example
Origin: https://app.example
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type

~~~

The server responds with `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, etc.

### 31.3. CORS Is Not Backend Authorization

Non-browser clients (`curl`, scripts, servers) ignore browser CORS rules completely. **Always enforce authentication and authorization server-side.**

### 31.4. Credentials and Wildcard `*`

When `Access-Control-Allow-Credentials: true` is used, browsers disallow `Access-Control-Allow-Origin: *`—specify exact validated origins.

### 31.5. CORS Does Not Replace CSRF Defense

CORS controls whether JS can *read* responses—not whether a cross-site request *executes* side effects.

## 32. CSRF: Why Automatic Cookies Carry Risk

**Cross-Site Request Forgery (CSRF)** abuses browsers automatically attaching ambient cookies to cross-site requests:

~~~http
POST /api/change-email HTTP/1.1
Host: learning.example
Cookie: session_id=...

{"newEmail":"..."}
~~~

### 32.1. Risk Scenario

A logged-in user visits a malicious page that triggers a cross-site form/request to `learning.example`; the browser attaches `session_id` automatically unless restricted, executing unintended mutations.

### 32.2. Defenses

- Unpredictable per-session/request **CSRF tokens**.
- **`SameSite=Lax`/`Strict`** cookie attributes.
- Checking **`Origin`/`Referer`** headers appropriately.
- Re-authentication for high-impact actions.
- Never mutating state on safe `GET` requests.

### 32.3. CORS Does Not Stop CSRF Side Effects

Even if CORS blocks JavaScript from reading the reply, a state-changing `POST` may already have executed on the server.

### 32.4. Never Put CSRF Tokens in URLs

Query parameters leak into logs, history, and referrers—send CSRF tokens in custom headers or request bodies.

## 33. XSS, Cookie Attributes, and Sensitive Data

**Cross-Site Scripting (XSS)** lets attacker-controlled script execute inside your origin, acting directly as the user.

### 33.1. `HttpOnly` Helps Yet Does Not Cure XSS

`HttpOnly` prevents `document.cookie` theft, yet injected JS inside the origin can still invoke authenticated `fetch()` calls with ambient cookies attached.

### 33.2. XSS Defenses

- Context-aware HTML/attribute/JS output escaping.
- Strict HTML sanitization when user HTML is permitted.
- Never concatenate untrusted strings into HTML/scripts.
- Strict **Content Security Policy (CSP)** as defense-in-depth.
- Keep sensitive bearer tokens away from XSS-exposed storage where possible.
- Enforce server-side authorization everywhere.

### 33.3. Scrub Sensitive Headers from Logs

Never log raw `Authorization` headers, cookies, passwords, OTPs, or reset tokens.

### 33.4. HTTPS Does Not Stop XSS

TLS secures transit—malicious JS running inside the browser origin runs *after* TLS decryption.

## 34. HTTPS, TLS, and Trust Boundaries

When connecting to `https://learning.example`, TLS wraps transport before HTTP bytes flow.

### 34.1. What TLS Protects

- **Confidentiality** on the TLS-covered leg.
- **Integrity** against tampering in transit.
- **Server authentication** via valid certificates and hostname checks.

### 34.2. TLS Termination at Reverse Proxies

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS"| LB["Reverse proxy / LB"]
    LB -->|"HTTP or internal TLS"| S["Application server"]
    S --> DB["Database"]
~~~

If TLS terminates at the load balancer, traffic between proxy and app server may run plaintext unless internal TLS/mTLS is enabled—never assume "HTTPS means encrypted everywhere internally."

### 34.3. Trusting Proxy Headers Safely

Headers like `X-Forwarded-For` or `Forwarded` can be spoofed by external clients unless stripped/rewritten by **explicitly trusted proxies**.

### 34.4. Certificates Are Not Object Authorization

TLS identifies the server—user permissions still live in application authorization logic.

## 35. HTTP/1.1 and Persistent Connections

HTTP/1.1 defaults to **persistent connections** reusing one TCP socket across sequential requests:

~~~text
Open TCP/TLS connection
  -> GET /courses
  <- 200
  -> GET /courses/42
  <- 200
Connection kept alive or closed per policy
~~~

### 35.1. Why Reuse Connections?

Saves TCP handshake and TLS negotiation round-trips per request.

### 35.2. Persistence Does Not Mean Sessionful HTTP

Two requests sharing one TCP socket remain **semantically independent HTTP messages**—never assume "same socket = same authenticated user."

### 35.3. Pipelining Limits

HTTP/1.1 pipelining forced strict FIFO response ordering, causing app-layer HOL blocking and middlebox bugs—largely replaced by HTTP/2 multiplexing.

### 35.4. Keep-Alive vs. Session Cookies

TCP/HTTP `Keep-Alive` governs **socket connection lifetime**; cookies govern **user application sessions**.

## 36. HTTP/2: Binary Framing and Multiplexing

HTTP/2 preserves HTTP methods, statuses, and headers while redesigning wire framing:

- **Binary frames** instead of HTTP/1.1 plaintext lines.
- Independent logical **streams** over one connection.
- **Multiplexing** interleaved request/response progress cleanly.
- **HPACK** header compression.
- Stream and connection flow control.

### 36.1. Pseudo-Headers

HTTP/2 replaces the start line with pseudo-headers:

~~~text
:method: GET
:scheme: https
:authority: learning.example
:path: /api/courses
~~~

and `:status: 200` on responses (illustrative notation, not raw HPACK wire bytes).

### 36.2. Multiplexing Still Shares One TCP Stream

Over TCP, a single lost packet stalls *every* multiplexed HTTP/2 stream waiting on TCP retransmission (**transport HOL blocking**).

### 36.3. HTTP/2 Does Not Give Servers Infinite CPU

Still enforce max concurrent streams, memory caps, payload limits, and backend DB concurrency limits.

### 36.4. Never Parse Raw HTTP/2 With HTTP/1.1 Text Parsers

Always use maintained protocol libraries supporting HTTP/2 framing and HPACK.

## 37. HTTP/3: QUIC and Independent Streams

HTTP/3 carries HTTP semantics over **QUIC**, typically atop UDP, with its own transport and security mechanisms.

### 37.1. Key Characteristics

- QUIC integrates security mechanisms based on TLS 1.3.
- Multiple streams live within a QUIC connection.
- Includes loss recovery and flow control mechanisms.
- HTTP/3 uses **QPACK** for header compression.
- Can reduce **TCP-level cross-stream head-of-line blocking** compared to HTTP/2 over TCP in many scenarios.

### 37.2. HTTP/3 Is Not Immune to Congestion

Packet loss still requires recovery, bandwidth remains finite, and CPU and servers still have limits. A stream missing data may still wait for its own data.

### 37.3. Do Not Equate QUIC With "Unreliable UDP"

Raw UDP does not provide reliability mechanisms like TCP; QUIC builds reliable transport and stream management features on top of UDP.

### 37.4. Never Promise HTTP/3 Is Always Faster

Results depend on network path, RTT, packet loss, hardware, proxies, reused connections, and implementation. Always measure in the real environment.

## 38. Range Requests and Partial Downloads

Clients request byte slices via `Range`:

~~~http
GET /files/video.mp4 HTTP/1.1
Host: learning.example
Range: bytes=0-1023

~~~

Response:

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-1023/5000000
Content-Type: video/mp4
Content-Length: 1024

...1024 bytes of the file...
~~~

(`...1024 bytes of the file...` is a placeholder description, not literal payload bytes.)

### 38.1. Common Uses

- Resuming interrupted downloads.
- Video seeking/scrubbing.
- Chunked large-file reads.

### 38.2. `416 Range Not Satisfiable`

Invalid or out-of-bounds byte ranges trigger `416` with valid `Content-Range` metadata.

### 38.3. Resource Updates During Resumes

If a file changes mid-download, resuming by byte offset corrupts data—use **`If-Range`** with `ETag` to verify version consistency.

### 38.4. Range Support Does Not Bypass Authorization

Permitting a 1024-byte preview never implies permission to fetch the full file—enforce auth per request.

## 39. Designing Ergonomic Error Responses

Return accurate status codes alongside consistent structured JSON errors:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Invalid input","status":400,"detail":"limit must be between 1 and 100"}
~~~

### 39.1. Problem Details (`application/problem+json`)

Standardized RFC media type for machine-readable API error details.

### 39.2. Use Stable Error Codes

Clients shouldn't string-match prose error sentences—expose stable machine codes or `type` URIs.

### 39.3. Hide Sensitive Internals

Keep stack traces, SQL strings, DB URIs, and credentials strictly out of HTTP error bodies.

### 39.4. `request_id`

Include a correlation `request_id` in logs and responses for support/tracing (not an auth token).

### 39.5. Expect Gateway Error Pages

Reverse proxies may return HTML `502`/`504` pages when origin is down—clients must check `status` and `Content-Type` before parsing JSON.

## 40. Sample Python HTTP Server: Requests, Responses, and JSON

This standard-library `http.server` demo illustrates:
- `GET /health` returning JSON.
- `POST /sum` adding two JSON integers.
- 4096-byte max request body cap.
- Accurate `Content-Type` and `Content-Length`.
- Proper error status codes.
- Zero session/business state stored between calls.

Targets **Python 3.10+** locally, bound strictly to `127.0.0.1` with `Connection: close` to keep the example compact.

~~~python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 4096

class DemoHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def respond(self, status, payload):
        raw = json.dumps(
            payload, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(raw)
        self.close_connection = True

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, {"status": "ok"})
        else:
            self.respond(404, {"error": "not_found"})

    def do_POST(self):
        if self.path != "/sum":
            self.respond(404, {"error": "not_found"})
            return

        media_type = self.headers.get("Content-Type", "")
        if media_type.split(";", 1)[0].strip().lower() != "application/json":
            self.respond(415, {"error": "unsupported_media_type"})
            return

        length_text = self.headers.get("Content-Length")
        if length_text is None:
            self.respond(411, {"error": "length_required"})
            return

        try:
            length = int(length_text)
        except ValueError:
            self.respond(400, {"error": "invalid_content_length"})
            return

        if length < 0:
            self.respond(400, {"error": "invalid_content_length"})
            return
        if length > MAX_BODY:
            self.respond(413, {"error": "body_too_large"})
            return

        raw = self.rfile.read(length)
        if len(raw) != length:
            self.respond(400, {"error": "incomplete_body"})
            return

        try:
            def reject_constant(value):
                raise ValueError("Non-standard JSON constant")

            data = json.loads(raw.decode("utf-8"), parse_constant=reject_constant)
        except (UnicodeDecodeError, ValueError):
            self.respond(400, {"error": "invalid_json"})
            return

        if not isinstance(data, dict):
            self.respond(422, {"error": "expected_object"})
            return

        a = data.get("a")
        b = data.get("b")
        if (
            type(a) is not int
            or type(b) is not int
            or abs(a) > 1_000_000
            or abs(b) > 1_000_000
        ):
            self.respond(422, {"error": "a_and_b_must_be_small_integers"})
            return

        self.respond(200, {"sum": a + b})

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8000), DemoHandler)
    print("Listening on http://127.0.0.1:8000")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
~~~

### 40.1. Why Does This Illustrate Statelessness?

`POST /sum` depends solely on `a` and `b` inside the current request—zero shared counters, login sessions, or conversational state.

### 40.2. Why Use `len(raw)` Instead of `len(text)`?

`Content-Length` counts UTF-8 **bytes**, not Python Unicode code points.

### 40.3. Why Enforce Body Size Limits?

Caps prevent unbounded RAM/CPU exhaustion from huge payloads.

### 40.4. Why Check `type(a) is int`?

In Python, `bool` subclasses `int` (`isinstance(True, int)` is `True`). Checking `type(a) is not int` rejects JSON booleans cleanly.

### 40.5. Note on `ThreadingHTTPServer`

Each request runs on a worker thread; shared mutable state would require locks/synchronization. Keeping handlers stateless avoids shared-state bugs here.

### 40.6. Security and Protocol Limits of `http.server`

**Never use this demo HTTP server in production.** It lacks TLS, authentication, timeouts, connection/thread caps, reverse proxying, request smuggling hardening, and slowloris defenses. Use maintained ASGI/WSGI servers behind hardened reverse proxies in production.

## 41. Calling the Sample API with a Python Client

With Section 40's server running locally:

~~~python
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8000"

def call(request):
    try:
        with urlopen(request, timeout=3) as response:
            content_type = response.headers.get("Content-Type", "")
            raw = response.read()
            print("HTTP status:", response.status)
            print("Content-Type:", content_type)
            print("Body:", raw.decode("utf-8"))
    except HTTPError as error:
        print("HTTP error status:", error.code)
        print("Body:", error.read().decode("utf-8", errors="replace"))
    except URLError as error:
        print("Network error:", error.reason)

call(Request(BASE + "/health", method="GET"))

payload = json.dumps({"a": 3, "b": 5}).encode("utf-8")
call(Request(
    BASE + "/sum",
    data=payload,
    headers={
        "Content-Type": "application/json",
        "Accept": "application/json",
    },
    method="POST",
))
~~~

### 41.1. Expected Output

~~~text
HTTP status: 200
Content-Type: application/json; charset=utf-8
Body: {"status":"ok"}

HTTP status: 200
Content-Type: application/json; charset=utf-8
Body: {"sum":8}
~~~

### 41.2. `HTTPError` vs. `URLError`

- **`HTTPError`** means the server responded cleanly with a `4xx`/`5xx` HTTP status and body.
- **`URLError`** signals transport/network failure (refused, DNS failure, timeout).

Never equate **HTTP 404** with **TCP connection refused**.

### 41.3. Validate `Content-Type` in Real Clients

Always check HTTP status, `Content-Type`, and max response size before parsing JSON, while handling timeouts, redirects, and TLS properly.

### 41.4. Never Blindly Retry `POST`

Retrying stateless `POST /sum` is harmless; retrying `POST /payments` without an idempotency key risks double charges.

## 42. Inspecting HTTP with `curl`

Calling the local server:

~~~bash
curl -i http://127.0.0.1:8000/health
~~~

(`-i` prints response headers ahead of the body.)

Sending JSON:

~~~bash
curl -i -X POST http://127.0.0.1:8000/sum \
  -H 'Content-Type: application/json' \
  -d '{"a":10,"b":20}'
~~~

Type-error example:

~~~bash
curl -i -X POST http://127.0.0.1:8000/sum \
  -H 'Content-Type: application/json' \
  -d '{"a":true,"b":20}'
~~~

Returns **`422`** per our validation logic.

### 42.1. What to Inspect

Verify status code, `Content-Type`, `Content-Length`, `Cache-Control`, and response body schema.

### 42.2. Local Unencrypted HTTP

Plain `http://127.0.0.1` is solely for local demos—always use HTTPS across untrusted networks.

### 42.3. Never Copy Demo Flags Directly to Production

Production commands must manage TLS, auth, logging hygiene, and avoid putting bearer tokens in shared shell histories.

## 43. Lifecycle of a Real-World HTTP Request

User loading an app dashboard:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant D as DNS / resolver
    participant P as CDN / reverse proxy
    participant A as API server
    participant DB as Database
    B->>D: Resolve domain name (if uncached)
    D-->>B: IP address result
    B->>P: HTTPS GET /dashboard
    P->>A: Forward request on cache miss
    A->>A: Authenticate & authorize
    A->>DB: Query user learning data
    DB-->>A: Authoritative result
    A-->>P: 200 + JSON/HTML
    P-->>B: HTTP response
~~~

### 43.1. Latency Contributors

DNS misses, TCP/TLS setup, proxy/worker queues, token validation, DB queries, JSON/HTML serialization, and wire transfer.

### 43.2. Status Codes Can Originate at Multiple Tiers

A `503` may come from an overloaded reverse proxy rather than your API handler code.

### 43.3. Statelessness Aids Horizontal Scaling—With Caveats

Stateless HTTP lets load balancers distribute requests across arbitrary API workers, while **shared session stores, databases, rate limiters, and cache invalidation** still require coordinated scaling.

## 44. Timeouts, Retries, and Idempotency in APIs

A client sends a `POST` order request and disconnects before receiving a reply. Three possibilities exist:
1. Server never received it.
2. Server is still processing it.
3. Server already committed to DB, yet the response dropped.

### 44.1. Timeouts Never Prove Failure

A **timeout only proves the client missed a timely reply**—never that the server rolled back or skipped execution.

### 44.2. Retrying `GET`

`GET` is safe/idempotent, making retries generally safe—though unbounded retry storms still overload recovering servers.

### 44.3. Side-Effecting `POST` Requests

Require an **`Idempotency-Key`** so servers recognize retries as the **exact same logical operation**:

~~~http
POST /api/orders HTTP/1.1
Host: learning.example
Idempotency-Key: order-req-7c2
Content-Type: application/json

{"courseId":42}
~~~

`Idempotency-Key` works only when the **server stores and enforces** key + payload scope + expiry + stored outcome atomically in the DB.

### 44.4. Backoff and Jitter

Robust retry policies enforce:
- Max retry count.
- Overall request deadline.
- Exponential backoff with random jitter.
- Retrying only transient errors.
- Honoring `Retry-After`.
- Idempotency keys for state mutations.

### 44.5. Retries Do Not Replace Database Transactions

DB transactions protect authoritative storage consistency; idempotency prevents **duplicate business execution** across client retries.

## 45. Pagination, Filtering, and Resource Caps

Collection endpoints support bounded pages:

~~~http
GET /api/courses?page=2&limit=20 HTTP/1.1
Host: learning.example
Accept: application/json

~~~

### 45.1. Why Cap Result Sizes?

Returning 10 million rows at once exhausts DB I/O, server RAM, and network bandwidth.

### 45.2. Always Validate Server-Side

- Bound `page` ranges.
- Enforce defaults and hard max caps on `limit`.
- Allowlist valid `sort` columns.
- Parameterize SQL filters strictly (never concatenate raw strings).
- Back queries with appropriate database indexes.

### 45.3. Cursor Pagination

For large or rapidly changing feeds, **cursor-based pagination** avoids deep-`OFFSET` performance cliffs and skipped/duplicated items, requiring deterministic ordering and opaque/signed cursors.

### 45.4. UI Dropdowns Are Not Security

Clients edit `?limit=1000000` trivially—enforce limits strictly on the server.

## 46. Observing and Debugging HTTP Services

| Metric | Question Answered |
| --- | --- |
| **Request rate** | Requests/sec hitting each tier? |
| **Status distribution** | Breakdown of `2xx`, `4xx`, `5xx`? |
| **P50/P95/P99 latency** | Are tail delays climbing? |
| **Ingress queue time** | Waiting before workers start? |
| **DB query time** | Is the database bottlenecking? |
| **Connection pool wait** | Starving for DB/upstream connections? |
| **Response size** | Oversized payloads? |
| **Cache hit ratio** | Share answered by caches? |
| **Timeout/retry rate** | Retry storms or downstream stalls? |
| **In-flight requests** | Approaching concurrency caps? |
| **TLS/transport errors** | Where do connections fail? |

### 46.1. `request_id` and Distributed Tracing

Propagate a `request_id` / trace context across proxies, APIs, and logs to tie timelines together cleanly.

### 46.2. Keep Secrets Out of Logs

Scrub bearer tokens, cookies, passwords, and PII from debug logs.

### 46.3. Never Trust Client Metrics Alone

A client seeing `504` doesn't reveal whether the backend finished committing 200 ms after the proxy timed out—correlate server logs and DB state by `request_id`.

### 46.4. Compare Apples to Apples

Warm vs. cold caches, connection reuse, HTTP version, TLS, and concurrent load shift latencies—keep benchmark conditions consistent.

## 47. HTTP API Security Checklist

1. **HTTPS/TLS** across untrusted networks.
2. Clear **authentication** on protected endpoints.
3. Object-level **authorization** on every resource/action.
4. Strict **input validation** on paths, queries, headers, and bodies.
5. Hard **body size and timeout limits**.
6. **Rate limiting and backpressure**.
7. Proper **cookie flags** (`Secure`, `HttpOnly`, `SameSite`).
8. **CSRF defenses** wherever cookies carry ambient auth.
9. Accurate **CORS** rules (never mistaking CORS for server auth).
10. Contextual **output escaping and CSP** against XSS.
11. **Zero secrets in logs/URLs**.
12. **Safe redirects** stripping credentials cross-origin.
13. Careful **`Cache-Control`** avoiding shared-cache leaks of private data.
14. **Idempotency keys and ACID transactions** on mutations.
15. **Patched HTTP parsers/proxies** guarding against request smuggling.

### 47.1. HTTP `200` Does Not Prove Security

An API can return `200 OK` with unauthorized records if object checks are missing.

### 47.2. AuthN Is Not Object AuthZ

User A holding a valid login token must still get `403`/`404` when requesting `/api/users/B/results`.

### 47.3. "Internal Only" APIs Still Need Controls

Compromised workers or misrouted calls traverse internal networks—enforce service auth, validation, and resource limits internally too.

## 48. Case Study: Learning Platform HTTP Design

Requirements: login, public course catalog, enrolled lessons, enrollments, assignment grading, PDF certificates.

| Task | Example Method & Path | Key Design Notes |
| --- | --- | --- |
| Sign in | `POST /api/login` | Auth, `Secure`/`HttpOnly`/`SameSite` cookie or token |
| Course catalog | `GET /api/courses?page=1&limit=20` | Pagination, bounded public caching |
| View lesson | `GET /api/lessons/42` | Enrollment authZ check, `ETag`, `private` cache |
| Enroll | `POST /api/enrollments` | DB transaction, unique constraint, `Idempotency-Key` |
| My enrollments | `GET /api/me/enrollments` | Auth + `private`/`no-store` |
| Submit code | `POST /api/submissions` | Size/type caps, durable storage |
| Grading status | `GET /api/jobs/123` | Paired with `202 Accepted`, bounded polling |
| Save settings | `PUT /api/me/preferences` | `If-Match`/version against lost updates |
| Logout | `DELETE /api/sessions/current` | Revoke server session cleanly |
| Certificate | `GET /api/certificates/55.pdf` | AuthZ check, `Content-Type`, optional `Range` |

### 48.1. Logged-In Flows Keep HTTP Stateless

Browser sends `Cookie` automatically; server validates session per request—state lives in the application/DB, not inside HTTP itself.

### 48.2. Public vs. Private Caching

Public catalogs scale nicely in CDN caches; private lessons and grades require `private`/`no-store` plus strict authorization checks.

### 48.3. Enrollments: `POST` + Transactions + Idempotency

Guard against lost replies using DB unique constraints, transactions, and idempotency keys.

### 48.4. Async Grading

Return `202 Accepted` with `Location: /api/jobs/123`, queuing work cleanly with bounded backlogs—never assume `202` means grading finished.

### 48.5. Private Certificates

Never rely on "unguessable URLs" alone—enforce authZ, proper `Cache-Control`, and optional `Range` support.

### 48.6. Horizontal Scaling

Stateless HTTP workers scale behind load balancers easily while sharing consistent session stores, DBs, and caches.

## 49. Common Misconceptions

| Misconception | Why It Is Wrong | Accurate Understanding |
| --- | --- | --- |
| "HTTP = TCP" | HTTP is application semantics | Runs on TCP or QUIC/UDP |
| "HTTP always sends plain text lines" | HTTP/2/3 use binary framing | Wire encoding depends on version |
| "HTTPS hides payload from the server" | TLS secures transit leg | Server decrypts and processes requests |
| "Stateless means no database" | Protocol statelessness allows app storage | Apps store DB/session state explicitly |
| "Cookies make HTTP stateful" | Cookies are per-request headers | App builds sessions atop stateless HTTP |
| "Same TCP socket = same user" | Connection ≠ app session | Authenticate per protected request |
| "Use `GET` to delete accounts" | `GET` is safe/read-only | Use `POST`/`DELETE` for mutations |
| "`POST` always creates resources" | `POST` runs arbitrary processing | Defined by resource contract |
| "`PUT` and `PATCH` are identical" | Full replacement vs. partial delta | Check representation vs. patch semantics |
| "Idempotent means identical HTTP status" | State matches; status may differ | Repeat `DELETE` can return `204` then `404` |
| "`401` means forbidden despite auth" | `401` signals missing/bad auth | `403` means forbidden |
| "`204` carries a JSON body" | `204` has zero body | Never parse JSON from `204` |
| "`304` is an error" | Conditional cache hit | Reuse cached copy |
| "`no-cache` forbids saving copies" | Forces revalidation first | Use `no-store` to prohibit storage |
| "`ETag` is always a file hash" | Opaque server validator | Never assume internal ETag syntax |
| "CORS replaces backend auth" | Browser read-access policy only | Non-browser clients ignore CORS |
| "`HttpOnly` stops CSRF" | Browser still attaches cookies cross-site | Use CSRF tokens + `SameSite` |
| "Valid token = access any record" | AuthN ≠ AuthZ | Check object ownership per request |
| "HTTP/2 multiplexing never stalls" | Shares one TCP stream | Packet loss blocks streams on TCP |
| "HTTP/3 is always faster" | Path, loss, CPU, stack dependent | Benchmark real workloads |
| "Timeout means DB didn't commit" | Reply may drop post-commit | Enforce idempotency & status checks |
| "Adding `Content-Length` secures framing" | Smuggling/timeouts require hardened parsers | Use vetted HTTP frameworks/proxies |
| "`200` proves data is valid & safe" | Status alone checks nothing | Validate schemas and permissions |

## 50. Practice Exercises

### Exercise 1 — Protocol Layers

What roles do HTTP, TCP, TLS, DNS, and IP each serve? How does HTTP/3 differ in transport from HTTP/1.1?

### Exercise 2 — Reading a Request

Given:

~~~http
GET /api/courses?page=3&limit=5 HTTP/1.1
Host: learning.example
Accept: application/json

~~~

Identify method, target, `Host`, desired response format, and two query parameters.

### Exercise 3 — Reading a Response

Given:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Hello
~~~

What does the status code mean, and why is `Content-Length` 5?

### Exercise 4 — Fragments

A browser opens `https://learning.example/lessons/42#quiz`. Is **`#quiz`** sent in the HTTP request target?

### Exercise 5 — Safe vs. Idempotent

Explain why `GET` is safe and `PUT` is idempotent semantically, and why the two properties differ.

### Exercise 6 — Double `DELETE`

Client sends `DELETE /api/sessions/7` twice: first returns `204`, second returns `404`. Does that violate idempotency?

### Exercise 7 — `201` vs. `202`

Which status fits a newly created enrollment with an ID? Which fits a grading job queued for background execution?

### Exercise 8 — `401`, `403`, and `404`

Pick standard API codes for: missing token; valid token lacking permission; non-existent resource.

### Exercise 9 — `Content-Type` and `Accept`

Client sends JSON and only accepts PDF back. What do `Content-Type` and `Accept` specify? What status fits if the server rejects JSON requests?

### Exercise 10 — UTF-8 and `Content-Length`

A response body holds two non-ASCII Unicode characters encoding to 3 UTF-8 bytes each. What is `Content-Length`?

### Exercise 11 — Stateless Yet Logged In

Explain how websites preserve user logins with cookies while HTTP remains stateless.

### Exercise 12 — Cookie Security

State the purpose of `Secure`, `HttpOnly`, and `SameSite`. Why does `HttpOnly` not block CSRF on its own?

### Exercise 13 — `Cache-Control`

Distinguish `no-cache`, `no-store`, and `private`. Which policies suit personal exam scores and why?

### Exercise 14 — Conditional `GET`

Client caches `ETag: "v5"` and sends `If-None-Match: "v5"`. If unchanged, which status returns and where does the client read the content?

### Exercise 15 — Lost Updates and `If-Match`

Two users edit profile `v1`. B saves `v2` first; A sends `PUT` with `If-Match: "v1"`. How should the server respond?

### Exercise 16 — CORS

Script at `https://app.example` calls `https://api.example`. Why is this cross-origin? Can setting `Access-Control-Allow-Origin` replace backend authorization?

### Exercise 17 — HTTP/2 and HTTP/3

Name two features of HTTP/2 and the core transport difference in HTTP/3.

### Exercise 18 — Retrying `POST`

Client `POST`s an order, server commits, reply drops, and client retries. What is the risk and required safeguard?

### Exercise 19 — Hardening the Sample Server

In Section 40's Python server, why cap body size, count `Content-Length` in bytes, and reject booleans for integer inputs? Name two missing production controls.

### Exercise 20 — Designing a Learning Platform API

Design methods/statuses, caching, auth, and deduplication for: public course list, personal grades, paid enrollment, and background grading jobs.

## 51. Suggested Solutions

**Exercise 1.** HTTP handles app semantics; TCP gives reliable ordered byte streams; TLS encrypts/authenticates links; DNS maps domain names to IPs; IP handles addressing/routing. HTTP/1.1 runs on TCP; HTTP/3 runs on QUIC over UDP.

**Exercise 2.** Method `GET`; target `/api/courses?page=3&limit=5`; `Host: learning.example`; `Accept: application/json`; query params `page=3` and `limit=5`.

**Exercise 3.** `200 OK` means request succeeded. `Hello` is 5 ASCII characters = 5 bytes.

**Exercise 4.** No—fragments are handled locally on the client and omitted from HTTP request targets.

**Exercise 5.** `GET` requests no meaningful state mutation (`safe`); `PUT` writes full target state so repeats leave identical final state (`idempotent`), yet mutates state (`not safe`).

**Exercise 6.** No violation—the session stays deleted afterward regardless of differing status codes (`204` vs. `404`).

**Exercise 7.** Created enrollment: `201 Created` + `Location`. Queued background job: `202 Accepted` + status URI.

**Exercise 8.** Missing/bad token: `401`; insufficient permission: `403`; missing resource: `404` (also used to hide existence).

**Exercise 9.** `Content-Type: application/json` describes sent body; `Accept: application/pdf` requests PDF response. Rejecting unsupported request media type returns `415 Unsupported Media Type`.

**Exercise 10.** Two 3-byte UTF-8 chars -> **`6` bytes** (`Content-Length: 6`).

**Exercise 11.** Server issues opaque `Set-Cookie: session_id=...`; browser sends `Cookie` on subsequent requests; server resolves app session from store without HTTP protocol memory.

**Exercise 12.** `Secure` restricts to HTTPS; `HttpOnly` blocks JS reads; `SameSite` curbs cross-site attachment. Browsers still attach `HttpOnly` cookies on cross-site requests, so CSRF tokens/checks remain needed.

**Exercise 13.** `no-cache` caches only with mandatory revalidation; `no-store` forbids caching; `private` forbids shared CDN caches. Personal scores require authZ plus `private` or `no-store` to prevent shared-cache leaks.

**Exercise 14.** `304 Not Modified` with empty body; client reuses its locally cached representation.

**Exercise 15.** Evaluate `If-Match` atomically in DB transaction, reject stale `"v1"` with **`412 Precondition Failed`**, preserving `v2`.

**Exercise 16.** Hosts differ -> distinct origins. CORS only gates browser script access; backends must always enforce authentication and authorization directly.

**Exercise 17.** HTTP/2 adds binary framing, stream multiplexing, and HPACK. HTTP/3 runs on QUIC (UDP) with independent streams and QPACK instead of a single TCP stream.

**Exercise 18.** Risk: double orders/charges. Add DB transactions, unique constraints, server-enforced **`Idempotency-Key`**, and status endpoints.

**Exercise 19.** Size caps prevent OOM; `Content-Length` counts UTF-8 bytes; rejecting `bool` prevents `True` passing `isinstance(..., int)`. Missing for production: HTTPS/auth, total timeouts, connection/rate limits, hardened ASGI/reverse proxy, audit logging.

**Exercise 20.** Public list: `GET` `200`, bounded cache, pagination. Personal grades: `GET` `200`/`403`/`404`, auth + `private`/`no-store`. Paid enrollment: `POST`, transaction + unique constraints + `Idempotency-Key`, `201`. Grading jobs: `POST` -> `202` + `Location`, polled via `GET /api/jobs/{id}` with rate/queue limits.

## 52. Self-Assessment Checklist

### Protocol & Messages
- [ ] Distinguish HTTP, TCP, QUIC, TLS, IP, and DNS?
- [ ] Read HTTP/1.1 method, target, headers, and body?
- [ ] Know HTTP/2/3 use binary framing rather than HTTP/1.1 start lines?
- [ ] Separate URL path/query from client-only `#fragment`?
- [ ] Count `Content-Length` in bytes, not characters?

### API Semantics
- [ ] Pick `GET`/`HEAD`/`POST`/`PUT`/`PATCH`/`DELETE`/`OPTIONS` cleanly?
- [ ] Distinguish safe, idempotent, and cacheable?
- [ ] Differentiate `200`/`201`/`202`/`204`/`206`/`304`?
- [ ] Apply `400`/`401`/`403`/`404`/`405`/`409`/`412`/`415`/`422`/`429` cleanly?
- [ ] Never equate timeout with "server didn't commit"?
- [ ] Enforce idempotency on retryable writes?

### Statelessness & Auth
- [ ] Explain HTTP statelessness without claiming "no DB"?
- [ ] Separate connection reuse from app sessions?
- [ ] Understand `Set-Cookie`/`Cookie` and session stores?
- [ ] Distinguish bearer tokens/JWTs from session cookies?
- [ ] Enforce object-level authorization per request?

### Caching & Security
- [ ] Differentiate `no-store`/`no-cache`/`private`/`public`/`max-age`?
- [ ] Use `ETag`, `If-None-Match`, and `If-Match`?
- [ ] Add `Vary` whenever headers alter representations?
- [ ] Separate CORS from backend authorization and CSRF?
- [ ] Apply `Secure`/`HttpOnly`/`SameSite`, output escaping, and CSP?
- [ ] Keep `Authorization`, cookies, and tokens out of logs and URLs?
- [ ] Guard framing, body caps, timeouts, and quotas?

### Production Systems
- [ ] Understand reverse proxies, CDNs, load balancers, and TLS termination?
- [ ] Know HTTP/2 multiplexing doesn't multiply server CPU?
- [ ] Know HTTP/3 runs on QUIC with real network bounds?
- [ ] Enforce pagination caps, payload caps, and concurrency bounds?
- [ ] Monitor status codes, latency percentiles, queues, cache hit ratio, and retries?
- [ ] Test validation, network drops, and retry edges?

## 53. Summary

**HTTP** structures request–response application messaging: requests declare **method, target, headers, and optional content**, while responses declare **status, headers, and optional content**. Mastering this contract underpins API design, debugging, and understanding browsers, proxies, and backends.

**HTTP methods** carry strict guarantees: `GET` is safe; `PUT`/`DELETE` are idempotent; `POST`/`PATCH` require explicit API retry contracts. **Status codes** separate success, redirects, client mistakes, and server failures, while **`Content-Type`, `Accept`, `Content-Length`, `Cache-Control`, and `ETag`** govern interpretation, framing, and caching.

**Stateless HTTP does not mean stateless applications.** Cookies, session stores, bearer tokens, databases, and caches carry identity, progress, carts, and transactions cleanly—while persistent TCP/QUIC sockets never create mandatory HTTP sessions. Keep **protocol semantics** cleanly separated from **application state and auth**.

As systems scale across HTTP/1.1, HTTP/2, HTTP/3, HTTPS/TLS, reverse proxies, caching, CORS, CSRF, timeouts, retries, and transactions, remember: `200` does not prove authorization; `202` does not mean finished; and timeouts do not undo DB commits.

Always ask: **"What action is requested, on which resource, how are bytes framed and validated, which status returns, where does state live, and what happens under retries or caches?"** Clear answers produce clear, reliable, scalable HTTP APIs.
