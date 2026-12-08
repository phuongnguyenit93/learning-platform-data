# HTTP: Requests, Responses, Methods, Status Codes, and Headers

When a browser loads a web page or an application sends data to an API, both sides must agree on how to represent requests and results. **HTTP (Hypertext Transfer Protocol)** is the application-layer protocol defining how a client sends a request and a server returns a response. HTTP specifies message structure, methods, status codes, and header fields so both sides understand which resource is being requested, how data is represented, and what the processing outcome is.

HTTP is used for web pages, APIs, file downloads, distributed services, and many kinds of communication between software components. The protocol has request/response semantics and is fundamentally stateless: each request is interpreted from its own message; if an application needs to maintain a user session, it typically uses cookies, tokens, or an application-layer state mechanism.

This lesson belongs to the **Application Protocols** chapter in the computer science system foundations track. Learners will be able to read an HTTP request/response, choose appropriate methods, interpret status codes, understand common headers, and distinguish how HTTP/1.1, HTTP/2, and HTTP/3 transmit messages.

## 1. Clients, servers, and the request/response lifecycle

In the basic model:

- **Client:** initiates the request, such as a browser, mobile app, or a service calling an API.
- **Server:** receives the request, routes it to a resource or processing logic, and generates a response.
- **Resource:** an entity identified by a URI, typically including scheme, host, port, and path.
- **HTTP message:** a request or response message transmitted between the two sides.

A simple cycle:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP Server
    C->>S: HTTP request
    S->>S: Parse method, target, headers, and body
    S->>S: Authenticate, process logic, and access data
    S-->>C: HTTP response
    C->>C: Read status, headers, and body
~~~

HTTP defines how messages are exchanged. It does not require the server to use any specific programming language, database, or internal architecture. A server may return static content, call another service, or perform multiple processing steps before producing a response.

## 2. Structure of an HTTP request

In HTTP/1.1, a request typically has a textual structure like this:

~~~http
GET /products?id=42 HTTP/1.1
Host: shop.example.com
Accept: application/json
User-Agent: ExampleClient/1.0

~~~

Components:

1. **Request line:** consists of method, request-target, and HTTP version, separated by spaces.
2. **Header fields:** provide information about the request, desired content, authentication, caching, or processing conditions.
3. **Blank line:** terminates the header section.
4. **Message body:** attached payload data if the request carries content.

The request line in the example has:

- Method: GET.
- Request-target: /products?id=42.
- Version: HTTP/1.1.

The Host header identifies the target host in HTTP/1.1, which is especially important when multiple websites share one IP address. The query string id=42 is part of the request-target and is commonly used by applications to select resources or parameters.

Not every request has a body. GET is normally used to retrieve data and has no request content under standard semantics. POST typically sends data for the server to process. Certain other methods may also carry a body according to specification or application agreement.

## 3. Structure of an HTTP response

An HTTP/1.1 response has a status line, header fields, a blank line, and an optional body:

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Content-Type: application/json; charset=utf-8
Content-Length: 27
Cache-Control: no-store

{"id":42,"name":"Keyboard"}
~~~

Components:

- **Status line:** consists of HTTP version, status code, and reason phrase.
- **Response headers:** describe content, caching, server, cookies, or control directives.
- **Blank line:** separates headers from the body.
- **Response body:** returned payload, if the response carries content.

Status code 200 indicates the request was processed successfully. Content-Type describes the media type in the body; Content-Length specifies the byte count of the message content in HTTP/1.1 when this field is used. Cache-Control: no-store instructs caches not to store the response per this directive.

The reason phrase such as OK helps humans read logs more easily. Applications should rely on the status code and defined headers rather than parsing the reason phrase to drive logic, since HTTP/2 and HTTP/3 do not transmit reason phrases like HTTP/1.1.

## 4. Request-target and URI

A request can use different forms of request-target depending on the transaction type:

- **Origin-form:** path and query, e.g., /items/42?view=full. This is the common form when a client connects directly to an origin server.
- **Absolute-form:** full URI, e.g., http://example.com/items. Clients usually use this form when sending requests to an HTTP proxy.
- **Authority-form:** host and port, e.g., example.com:443, used with CONNECT to request establishing a tunnel.
- **Asterisk-form:** an asterisk `*`, commonly used with OPTIONS to query server-wide capabilities.

In HTTP/1.1, Host is a mandatory header for normal requests. In HTTP/2 and HTTP/3, the corresponding information is typically represented by the `:authority` pseudo-header; message framing is no longer a textual request line like HTTP/1.1.

## 5. Common HTTP methods

The method indicates the type of action the client wants to perform on the resource. The method does not dictate the server's internal implementation; the server should follow the standard semantics of the method.

| Method | Common purpose | Can have request body? | Semantic properties |
|---|---|---|---|
| GET | Retrieve a representation of the resource | No generally defined request content semantics | Safe, idempotent |
| HEAD | Retrieve headers similar to GET without response body | No generally defined request content semantics | Safe, idempotent |
| POST | Send data for server processing or trigger an action | Yes | Not inherently idempotent |
| PUT | Create or replace resource state at target URI | Yes | Idempotent |
| PATCH | Apply partial modifications to a resource | Yes | Not inherently idempotent |
| DELETE | Delete or remove association to a resource per server semantics | Possible, though content has no general semantics | Idempotent |
| OPTIONS | Query communication options or supported methods | Usually not needed | Safe, idempotent |
| CONNECT | Establish a tunnel to a destination | Not used as a normal body | Has dedicated semantics |
| TRACE | Diagnose request path through intermediaries | Not needed | Safe, idempotent; often disabled for security |

### Safe and idempotent

These two concepts are critical when designing APIs and retries:

- **Safe method:** the client does not request the server to alter resource state. GET and HEAD are examples. The server may still write logs or update operational metrics; that does not strip the method of safety under HTTP semantics.
- **Idempotent method:** sending the same request one or more times has the same intended effect on resource state as sending it once. PUT and DELETE are standard examples.

Idempotent does not mean every response must be identical. For example, the first DELETE may return 204 and a subsequent one may return 404, yet the final state of the resource remains deleted.

POST is typically not idempotent: sending it twice can create two orders. PATCH is also not inherently idempotent; its behavior depends on the patch format and operation. Clients should not automatically retry a non-idempotent request after a connection drop without a safeguard such as an application-layer idempotency key.

## 6. Examples of method usage in APIs

Suppose an API manages the `/users/42` resource:

~~~http
GET /users/42 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Retrieves user information.

~~~http
POST /users HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"name":"An","email":"an@example.com"}
~~~

Sends data to create a new user; the server may return 201 Created along with a Location header pointing to the newly created resource.

~~~http
PUT /users/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"name":"An Nguyen","email":"an@example.com"}
~~~

Replaces the resource representation at URI `/users/42` according to the API contract.

~~~http
PATCH /users/42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"name":"An Nguyen"}
~~~

Modifies part of the resource according to a patch format supported by the API. PATCH has no single universal body format across all APIs; Content-Type must specify the patch format.

~~~http
DELETE /users/42 HTTP/1.1
Host: api.example.com
~~~

Requests deletion of the resource. The server may return 204 No Content or another response matching the outcome.

These examples are minimal HTTP/1.1 messages. In real applications, requests may require Authorization, cookies, CSRF tokens, conditional headers, or other fields.

## 7. HTTP status code groups

A status code is a three-digit number indicating the outcome of processing a request. The first digit identifies the group:

| Group | Meaning | How to interpret |
|---|---|---|
| 1xx | Informational | The request is continuing or the protocol is switching states |
| 2xx | Successful | The request was received, understood, and successfully processed per the specific code |
| 3xx | Redirection | The client needs or can take further action to complete the request |
| 4xx | Client error | The request has an issue or is not permitted in the current context |
| 5xx | Server error | The server or gateway failed to fulfill an apparently valid request |

Do not look only at the first digit and ignore the specific code. 200, 201, and 204 are all 2xx but carry different meanings; 301, 302, 307, and 308 also differ regarding permanence and preserving the method during redirect.

### Common 1xx and 2xx codes

| Code | Name | Meaning |
|---:|---|---|
| 100 | Continue | The client can proceed with sending the rest of the request |
| 101 | Switching Protocols | The server agrees to switch protocols via the Upgrade mechanism |
| 200 | OK | Request succeeded |
| 201 | Created | One or more resources were created; typically includes Location if applicable |
| 202 | Accepted | Request accepted for processing, though processing may not be complete |
| 204 | No Content | Succeeded but no response content is included |
| 206 | Partial Content | Returns part of a representation, typically due to a range request |

202 does not mean the work has finished; the client may need to check processing status via another resource or mechanism.

### Common 3xx codes

| Code | Name | Meaning |
|---:|---|---|
| 301 | Moved Permanently | Resource has permanently moved to another URI |
| 302 | Found | Resource is temporarily served at another URI |
| 303 | See Other | Client should access the other URI using GET or HEAD |
| 304 | Not Modified | Representation has not changed per cache conditions; reuse cached copy |
| 307 | Temporary Redirect | Temporary redirect while preserving method and body |
| 308 | Permanent Redirect | Permanent redirect while preserving method and body |

Important distinction: 307 and 308 require preserving the method when redirecting; 301/302 have implementation history allowing some clients to change POST into GET. 303 directs the client to fetch the target resource with GET or HEAD. 304 is used in conditional requests and carries no normal response body.

### Common 4xx codes

| Code | Name | Meaning |
|---:|---|---|
| 400 | Bad Request | Malformed syntax or invalid request |
| 401 | Unauthorized | Missing or invalid authentication credentials; typically includes WWW-Authenticate |
| 403 | Forbidden | Server understood the request but refuses to fulfill it |
| 404 | Not Found | Matching representation/resource not found, or server wishes to hide existence |
| 405 | Method Not Allowed | Method not supported for the resource; typically includes Allow |
| 409 | Conflict | Request conflicts with the current state of the resource |
| 410 | Gone | Resource no longer exists and this condition can be considered permanent |
| 412 | Precondition Failed | Condition in request headers was not met |
| 413 | Content Too Large | Request content exceeds the limit accepted by the server |
| 415 | Unsupported Media Type | Request content media type is not supported |
| 422 | Unprocessable Content | Content is understood syntactically but cannot be processed semantically |
| 429 | Too Many Requests | Client sent too many requests in a given timeframe |

401 and 403 are not the same: 401 relates to *authentication*, whereas 403 is a denial of permissions or access policy (*authorization*). In practice, servers may return 404 to avoid disclosing that a protected resource exists when the caller is not allowed to know.

### Common 5xx codes

| Code | Name | Meaning |
|---:|---|---|
| 500 | Internal Server Error | Generic error during server-side processing |
| 501 | Not Implemented | Server does not support the functionality required to fulfill the request |
| 502 | Bad Gateway | Gateway/proxy received an invalid response from upstream |
| 503 | Service Unavailable | Server is temporarily unable to handle the request, e.g., overload or maintenance |
| 504 | Gateway Timeout | Gateway/proxy did not receive a timely response from upstream |

503 may be accompanied by Retry-After to suggest when the client should retry. Retries must still use backoff, attempt limits, and consider operation idempotency.

## 8. What are headers?

A **header field** is a metadata field in an HTTP message. Each field has a name and a value; header names are case-insensitive. Multiple headers can appear in a single message. Some fields allow multiple values, and some have specific combination rules.

In HTTP/1.1, headers are normally represented in text form:

~~~http
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
Accept: application/json
~~~

Headers allow clients and servers to exchange information about content, authentication, caching, conditions, routing, and protocol options without embedding everything inside the body.

### Request headers

| Header | Purpose |
|---|---|
| Host | Target host name in HTTP/1.1 |
| User-Agent | Describes the client or software sending the request |
| Accept | Media types the client can receive |
| Accept-Language | Preferred languages |
| Accept-Encoding | Content encodings the client supports |
| Authorization | Authentication credentials per chosen scheme |
| Cookie | Sends stored cookies for matching origins |
| Content-Type | Data type in the request body |
| Content-Length | Length of message content in bytes when used |
| If-None-Match | Condition based on ETag, commonly for cache validation |
| If-Modified-Since | Condition based on modification timestamp |
| Origin | Origin initiating the request, often tied to browser CORS policies |

### Response headers

| Header | Purpose |
|---|---|
| Date | Timestamp when the response was generated in HTTP-date format |
| Server | Server software information; may be omitted |
| Content-Type | Media type of the response body |
| Content-Length | Length of message content in bytes when used |
| Content-Encoding | Content encoding applied, e.g., gzip or br |
| Cache-Control | Caching and reuse directives |
| ETag | Validator identifying a version of a representation |
| Last-Modified | Most recent modification timestamp |
| Location | Target URI in redirects or location of newly created resource |
| Set-Cookie | Instructs the client to store or update a cookie |
| Vary | Indicates which request headers affect response variants |
| Allow | Methods supported for the resource |
| WWW-Authenticate | Authentication challenge required by the server |
| Retry-After | Suggested wait time before retrying |

Not every header is mandatory. Some headers are meaningful only in specific contexts; for example, Location is important with 3xx or 201, while Allow is useful with 405.

## 9. Content-Type, Content-Encoding, and Content-Length

These three headers are frequently confused:

- **Content-Type** describes the media type of the content, e.g., application/json, text/html, or image/png.
- **Content-Encoding** describes the content encoding applied, e.g., gzip or br. The client must decode before interpreting the content according to Content-Type.
- **Content-Length** represents the length of the message content in bytes in cases where the protocol uses this field.

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 128

...128 bytes of compressed data...
~~~

Content-Length in the example is the byte count of the gzip-encoded content, not the length of the JSON after decompression. This example only illustrates field semantics; an actual body must be valid gzip data.

In HTTP/1.1, message content length can be determined via Content-Length or a framing mechanism such as Transfer-Encoding: chunked. Under message transmission rules, a sender must not send both Content-Length and Transfer-Encoding in the same message. If a receiver receives both, inconsistent interpretation between proxies and servers can create request smuggling vulnerabilities; systems should treat this case as a suspicious message per protocol policy and close the connection when necessary. HTTP/2 and HTTP/3 use their own framing and do not use Transfer-Encoding: chunked.

## 10. HTTP caching and conditional requests

HTTP supports caching to reduce latency, save bandwidth, and lower server load. Caches can reside in browsers, proxies, or CDNs. Cache-Control governs whether responses can be stored and reused.

Common directives:

- **max-age=N:** the response can be considered fresh for N seconds from the appropriate reference time per cache rules.
- **no-store:** caches must not store the response.
- **no-cache:** caches may store the response, but must revalidate before reusing it in applicable contexts.
- **public:** allows shared caches to store the response if other conditions are met.
- **private:** response is intended for a user's private cache and must not be stored by shared caches under this directive.
- **must-revalidate:** once the response expires, caches must revalidate before continuing to use it.

ETag is a validator. A client can send If-None-Match with a previously received ETag:

~~~http
GET /catalog.json HTTP/1.1
Host: shop.example.com
If-None-Match: "catalog-v7"
~~~

If the representation has not changed, the server can return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7"
Cache-Control: max-age=60
~~~

304 does not resend the content; the client uses its existing cached copy and updates cache metadata according to the response. If the content has changed, the server returns 200 with the new representation and new validator.

Last-Modified paired with If-Modified-Since is another cache validation mechanism based on modification time. ETag is often preferable when a validator more accurate than timestamp resolution is needed.

## 11. Cookies and session state

HTTP uses a stateless request/response model, yet many applications need to recognize users across multiple requests. Cookies are a common mechanism for maintaining application-layer state:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session_id=abc123; Secure; HttpOnly; SameSite=Lax; Path=/
~~~

The client stores the cookie per browser rules and can send it back in matching requests:

~~~http
GET /account HTTP/1.1
Host: example.com
Cookie: session_id=abc123
~~~

Important attributes:

- **Secure:** the browser sends the cookie only over secure connections per cookie rules.
- **HttpOnly:** normal JavaScript cannot read the cookie via the `document.cookie` API.
- **SameSite:** controls sending cookies in certain cross-site contexts, helping reduce CSRF risk.
- **Path and Domain:** restrict the URL/host scope to which the cookie is sent per rules.
- **Max-Age or Expires:** specify the client-side expiration of the cookie.

Cookies are only a carrier for state data; the server must securely validate and manage sessions/tokens. Passwords or sensitive secrets should not be placed directly inside unprotected cookies.

## 12. HTTP/1.1, HTTP/2, and HTTP/3

HTTP preserves request/response semantics across modern versions, while differing in how messages are represented and transmitted.

| Version | Primary transport | Notable characteristics |
|---|---|---|
| HTTP/1.1 | Textual messages over TCP | Persistent connections; pipelining is possible, though common implementations avoid it due to HTTP-level head-of-line constraints |
| HTTP/2 | Binary framing over TCP | Multiplexes multiple streams over one connection, compresses headers using HPACK |
| HTTP/3 | HTTP framing over QUIC, typically over UDP | Multiplexes streams at the QUIC layer, uses QPACK for header compression, integrates TLS 1.3 security |

### HTTP/1.1

HTTP/1.1 supports *persistent connections*, allowing multiple requests/responses over a single TCP connection per framing rules. Headers and request lines are represented as text. For concurrent requests, clients typically open multiple connections because pipelining can run into response-ordering issues and HTTP-layer head-of-line blocking.

### HTTP/2

HTTP/2 breaks messages into binary frames and organizes them onto streams. Multiple streams can be multiplexed over the same TCP connection. This reduces the need to open multiple connections and allows requests/responses to progress interleaved.

HTTP/2 uses HPACK for header compression. However, because multiple streams still share one TCP connection, losing a single TCP packet can stall subsequent data on that connection while waiting for retransmission; this is a form of transport-layer head-of-line blocking.

### HTTP/3

HTTP/3 runs on QUIC, a UDP-based transport protocol with integrated TLS 1.3 security. QUIC provides independent streams, so packet loss on one stream does not necessarily block data progress on other streams. HTTP/3 uses QPACK for header compression.

HTTP/3 does not mean applications simply send arbitrary raw UDP datagrams. QUIC provides connections, reliability, congestion control, and streams; HTTP/3 defines how those streams are used for requests/responses.

~~~mermaid
flowchart TB
    APP["HTTP request / response semantics"]
    H1["HTTP/1.1: text message"]
    H2["HTTP/2: binary frames, streams"]
    H3["HTTP/3: HTTP frames over QUIC"]
    TCP["TCP"]
    QUIC["QUIC + TLS 1.3"]
    UDP["UDP"]
    APP --> H1 --> TCP
    APP --> H2 --> TCP
    APP --> H3 --> QUIC --> UDP
~~~

## 13. HTTPS and transport security

**HTTPS** is HTTP transmitted over a channel secured by TLS. TLS provides encryption, data integrity, and server authentication via digital certificates in typical deployments. HTTPS does not change the meaning of GET, POST, or status codes; it protects data in transit between TLS termination points.

Points to remember:

- Clients verify the server certificate and matching domain name.
- Request/response data is protected over the TLS connection.
- Authorization headers and cookies still need to be designed securely at the application layer.
- HTTPS does not inherently protect servers from SQL injection, XSS, authorization flaws, or invalid input.
- If TLS terminates at a reverse proxy/CDN, data may be forwarded on backend hops according to separate configuration; internal hops should also be secured as appropriate.

HTTP/3 uses QUIC, where TLS 1.3 is integrated into QUIC connection establishment. Learners should not assume HTTP/3 is simply HTTP/2 placed on UDP; framing, streams, and connection management differ.

## 14. CORS and browser preflight

**CORS (Cross-Origin Resource Sharing)** is a mechanism browsers use to control whether JavaScript on one origin can access resources on another origin. An origin is defined by scheme, host, and port.

A server can return headers such as:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PUT
Access-Control-Allow-Headers: Content-Type, Authorization
Access-Control-Allow-Credentials: true
~~~

For certain cross-origin requests that are not simple requests, the browser sends a **preflight request** using OPTIONS to ask whether the server allows the intended method and headers. The server returns `Access-Control-Allow-*` headers to declare its policy.

CORS is a policy enforced by browsers governing script access to cross-origin responses. It is not a user authentication mechanism and does not stop non-browser clients from sending requests to the server. APIs still require authentication, authorization, and CSRF protection where appropriate.

## 15. Practicing sending HTTP requests with curl

curl is a useful command-line tool for sending requests and inspecting responses.

### Sending GET and viewing headers

~~~bash
curl -i https://httpbin.org/get
~~~

The `-i` option displays both response headers and body. Results depend on the target service and network connectivity at runtime.

### Sending POST JSON

~~~bash
curl -i https://httpbin.org/post \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"name":"An","active":true}'
~~~

`--data` sends the request body; `Content-Type` describes the body as JSON. curl normally selects POST automatically when `--data` is used, so specifying the method explicitly with `-X` is unnecessary in this example.

### Sending a conditional request

~~~bash
curl -i https://example.com/resource \
  -H 'If-None-Match: "version-7"'
~~~

If the server supports validators and the representation has not changed, `304 Not Modified` may be returned.

### Viewing only status code and timing

~~~bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} total=%{time_total}s\n' \
  https://example.com/
~~~

The output helps observe status and total request time. This is a client-side measurement including components such as name resolution, connection, TLS, and server response time depending on how curl is configured.

## 16. How to read a request/response when debugging an API

When an API returns unexpected results, check in order:

1. **Method and URI:** is the client calling the right endpoint and method?
2. **Host/authority:** did the request reach the right virtual host or target service?
3. **Authentication headers:** are Authorization, Cookie, or tokens sent properly?
4. **Content-Type:** does the server understand the body format?
5. **Body:** is the JSON, form, or binary payload valid and schema-compliant?
6. **Status code:** does the error belong to client, server, redirect, or asynchronous processing?
7. **Response headers:** inspect Location, Allow, Retry-After, Cache-Control, ETag, and Content-Type.
8. **Timing and trace:** separate DNS, connect, TLS, server wait, and body download timings if tools support it.

For example: receiving 405 Method Not Allowed calls for checking `Allow` to see supported methods. Receiving 415 calls for checking the request's `Content-Type`. Receiving 401 prompts checking authentication schemes and `WWW-Authenticate`; receiving 403 points to authorization policies. Receiving 429 or 503 calls for inspecting `Retry-After` and applying backoff retries rather than flooding requests.

## 17. Common misconceptions

1. **Thinking HTTP is only for HTML pages.** HTTP is also widely used for JSON APIs, file transfers, media, and service-to-service communication.
2. **Thinking POST always creates a resource.** POST carries processing semantics defined by the target resource; specific outcomes depend on the API contract.
3. **Thinking PUT and PATCH are identical.** PUT replaces resource state with the sent representation; PATCH applies partial modifications according to a patch format.
4. **Thinking idempotent means identical responses.** It concerns expected effects on state, not requiring every response to be identical.
5. **Thinking 401 and 403 are the same.** 401 relates to authentication; 403 is a denial based on permissions or policy.
6. **Thinking 404 always proves a resource does not exist.** Servers may use 404 to avoid revealing protected resources.
7. **Thinking Content-Type and Content-Encoding are one and the same.** One describes the media type, while the other describes content encoding.
8. **Thinking HTTP/2 and HTTP/3 differ only in syntax.** They use different framing, multiplexing, and transport layers.
9. **Thinking HTTPS automatically protects application logic.** TLS secures transport but does not fix authentication, authorization, or input handling flaws.
10. **Thinking CORS is an API authentication mechanism.** CORS is a browser policy for cross-origin access; servers must still secure endpoints themselves.

## 18. Key takeaways

HTTP follows a request/response model. Requests carry method, target, headers, and optionally a body; responses carry status code, headers, and an optional body. Methods express action semantics: GET retrieves data, POST submits data for processing, PUT replaces, PATCH modifies partially, and DELETE removes resources. Safe and idempotent are two distinct properties to evaluate when retrying.

Status codes indicate outcomes across groups 1xx through 5xx; headers carry metadata about content, authentication, caching, and control. HTTP/1.1 uses textual messages over TCP, HTTP/2 uses binary frames and stream multiplexing over TCP, and HTTP/3 uses QUIC over UDP. HTTPS adds TLS security to transmission. When debugging, read method, URI, status, headers, and body together to pinpoint the layer causing the failure.
