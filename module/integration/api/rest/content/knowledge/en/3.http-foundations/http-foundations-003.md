# HTTP Semantics Independent of HTTP/1.1, HTTP/2, and HTTP/3

A request to read a book with `GET` remains a request to read a book when the connection moves from HTTP/1.1 to HTTP/2 or HTTP/3. The meaning of the operation does not change simply because headers are encoded differently, messages are multiplexed over one connection, or transport shifts from TCP to QUIC.

In the **HTTP Foundations** chapter of the **INTEGRATION_API_REST** module, this lesson separates the **application contract** from **on-the-wire message representation and transport**. This distinction helps you design REST APIs, read logs, configure proxies, and test with Java/Spring or equivalent technologies without tying business rules to a specific HTTP version.

After this lesson, you should be able to:

- Distinguish HTTP semantics from the syntax, framing, and transport of each version.
- Recognize the same request/response when represented in HTTP/1.1, HTTP/2, or HTTP/3.
- Explain why changing the HTTP version does not make an operation idempotent, fix authorization flaws, or guarantee exactly-once processing.
- Design contract tests and infrastructure tests at the appropriate boundaries.

## 1. Two Different Layers of Decisions

### 1.1. Semantics Answers "What Does the Message Mean?"

HTTP semantics cover the meanings of methods, status codes, control fields, representations, and request preconditions. This shared foundation is specified in [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html).

Examples:

- `GET /books/b_42` requests a representation of the target resource.
- `201 Created` expresses that a resource was created, not merely that "the server received some bytes."
- `Content-Type: application/json` specifies the type of content being sent.
- `If-None-Match` sets a precondition related to an ETag, not a parameter specific to HTTP/2.
- `Authorization` carries credentials under a chosen scheme; the server still has to enforce business permissions.

Those meanings do not come from having the text `HTTP/1.1` at the top of a message.

### 1.2. Transport and Packaging Answer "How Does the Message Travel Over the Network?"

Syntax, framing, and transport determine how information is encoded, how content boundaries are marked, how streams are organized, and how connections are used.

| Question | Which Layer Does It Belong To? |
|---|---|
| Use `GET` or `POST` to express the request? | HTTP semantics and contract |
| Return `404` or `403` under access policy? | Application contract and HTTP semantics |
| Which currency unit is used for an amount in JSON? | Business data contract |
| Are headers presented as text lines or encoded in frames? | Per-version message representation |
| How are multiple requests multiplexed on a connection? | Stream and connection mechanism |
| Is data carried over TCP or QUIC? | Transport |

Do not put decisions such as "clients using HTTP/3 can skip authorization checks" or "order creation returns `200` on HTTP/2 and `201` on HTTP/1.1" into an API merely because the transport version differs.

### 1.3. Semantic Independence Does Not Mean Every Detail Is Identical

HTTP/2 and HTTP/3 have their own message representation and connection management rules. Certain version-specific mechanisms, such as HTTP/1.1 connection-control headers, must not be copied verbatim into other versions.

Therefore, you must preserve the **meaning of a valid message** when mapping between versions while following each version's encoding and transport rules. You cannot take an arbitrary HTTP/1.1 byte stream and send it verbatim as an HTTP/2 request.

## 2. Starting from a Common Message Model

At the application level, a request and response can be viewed in terms of their components:

```text
Request:
    method
    target URI
    information and control fields
    content, if present

Response:
    status code
    information and control fields
    content, if permitted and provided
```

This model intentionally leaves out request lines, stream IDs, or QUIC packets. Those are details of how the model is transmitted.

Suppose a public book catalog has the resource:

```text
https://api.library.example/books/b_42
```

The contract allows reading JSON, returns `200` when present, includes an ETag, and allows caching for 60 seconds. The illustrative representation is:

```json
{"id":"b_42","title":"HTTP Basics"}
```

This JSON string is 35 bytes in UTF-8, excluding any trailing newline added after it. The framing examples below use this exact payload to avoid confusing character counts with byte counts. With accented Vietnamese book titles, those two numbers can differ.

Dynamic values such as `Date`, response timing, or an updated ETag can vary across calls. "Same semantics" does not require every response across all calls to be byte-for-byte identical.

## 3. A Walkthrough in HTTP/1.1

### 3.1. Request and Response Expressed as Text Lines

The HTTPS request is represented at the HTTP layer as:

```http
GET /books/b_42 HTTP/1.1
Host: api.library.example
Accept: application/json

```

In this direct request form, the first line carries the method and request target; `Host` identifies the authority. The `https` scheme is tied to the URI and connection used, rather than appearing in this path-form request target.

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 35
Cache-Control: public, max-age=60
ETag: "book-b_42-v3"

{"id":"b_42","title":"HTTP Basics"}
```

This is a human-readable presentation of an HTTP/1.1 message. During actual transmission, control lines use protocol-defined line endings; Markdown line breaks are not an exact byte capture sent over a socket.

`200` is the status code with protocol meaning. Clients should not use the reason phrase `OK` to drive business logic, nor rely on header ordering or header-name casing to recognize results.

### 3.2. Body Boundaries Are Not Business Semantics

HTTP/1.1 must determine where the body ends. The example uses `Content-Length: 35`. In other valid cases, HTTP/1.1 may use chunked encoding or closing the connection to determine message length; these cannot be applied arbitrarily in violation of message-type rules.

The syntax and framing rules for this version are defined in [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html).

A body split across multiple chunks can still carry the exact same JSON. A chunk is not a JSON array element, a business record, or a transaction boundary. The application processes the content according to its format after the HTTP layer handles framing properly.

Likewise, you cannot assume each socket read yields exactly one complete request or one full body. Socket read boundaries do not replace an HTTP message parser.

## 4. The Same Walkthrough in HTTP/2 and HTTP/3

### 4.1. Control Data Is Expressed Differently

Once decoded, the HTTP/2 request can be viewed as the following list:

```text
:method: GET
:scheme: https
:authority: api.library.example
:path: /books/b_42
accept: application/json
```

This is a **logical view after decoding**, not a textual request to send verbatim. Pseudo-headers starting with `:` carry control data that HTTP/1.1 normally expresses in the request line and related components.

| Information | HTTP/1.1 in Example | HTTP/2 and HTTP/3 in Example |
|---|---|---|
| Method | `GET` in request line | `:method: GET` |
| Scheme | URI and HTTPS connection context | `:scheme: https` |
| Authority | `Host: api.library.example` | `:authority: api.library.example` |
| Path and query | Request target | `:path` |
| Status code | Status line containing `200` | `:status: 200` |

This table describes the ordinary request in the example and does not cover special cases like `CONNECT`. Pseudo-headers are not ordinary application headers and are not JSON fields. They have version-specific placement and usage rules.

### 4.2. Headers and Content Travel Inside Frame Structures

The decoded response fields are:

```text
:status: 200
content-type: application/json
content-length: 35
cache-control: public, max-age=60
etag: "book-b_42-v3"
```

After reassembling the content, the payload remains:

```json
{"id":"b_42","title":"HTTP Basics"}
```

HTTP/2 and HTTP/3 both encode headers and carry content in frames, though the two versions do not share the same wire frame format. A tool displaying fields as text lines does not turn the wire transmission back into HTTP/1.1 syntax.

In HTTP/2, an exchange can be pictured inside a stream containing header frames and the necessary data frames. HTTP/3 maps the exchange onto a QUIC stream with its own framing. These descriptions are schematic; do not assume a header section always fits into one frame or that a body always sits inside a single DATA frame.

Mapping details are specified in [RFC 9113, Section 8](https://www.rfc-editor.org/rfc/rfc9113.html#section-8) and [RFC 9114, Section 4](https://www.rfc-editor.org/rfc/rfc9114.html#section-4).

### 4.3. Changing Format Does Not Change the Contract

In all three versions:

- The target resource remains book `b_42` at the stated URI.
- The method remains `GET`, and the outcome remains `200`.
- The media type remains JSON, and the business data has the same meaning.
- Cache policy and ETag must still be interpreted according to the HTTP contract.

Neither HTTP/2 nor HTTP/3 turns an invalid-schema JSON response into a valid one, nor do they allow returning a body on a status where content is forbidden simply because DATA frames exist.

## 5. Where Do the Three Versions Differ?

### 5.1. Connection and Data Organization

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Message representation | Start line, field lines, and body per framing rules | Binary frames and HTTP/2 streams | HTTP/3 frames over QUIC streams |
| Common transport | TCP | TCP | QUIC, using UDP |
| Multiple exchanges per connection | Connection reuse supported; no HTTP/2-style stream multiplexing | Concurrent streams over one connection | Concurrent streams provided by QUIC |
| Header compression | Does not use HPACK/QPACK of later versions | HPACK | QPACK |
| Core control data | Request line, status line, and related fields | Pseudo-headers such as `:method`, `:status` | Corresponding pseudo-headers in HTTP/3 mapping |
| Body framing | Such as known length or chunked, per message type | DATA frames and appropriate stream termination | DATA frames and appropriate QUIC stream termination |

In HTTP/1.1, a connection can handle multiple requests sequentially over time. Pipelining exists, yet responses on the connection still have to preserve order; do not equate "connection reuse" with "multiplexing independent streams."

HTTP/2 and HTTP/3 allow concurrent exchanges to progress on multiple streams. That does not merge two business operations into one transaction, nor does it guarantee a request clicked later by a user will finish after an earlier one.

Header compression is distinct from content compression. HPACK/QPACK does not mean JSON bodies are automatically gzipped. If content is encoded with `Content-Encoding`, that is a separate decision requiring appropriate negotiation and handling.

### 5.2. Packet Loss and Head-of-Line Blocking

HTTP/2 has multiple streams, but bytes on the underlying TCP connection are still delivered in order. When a TCP segment goes missing, delivery of subsequent data can stall, affecting exchanges sharing that connection even when they belong to different HTTP/2 streams.

QUIC provides streams with per-stream data delivery, avoiding cross-stream blocking caused by the single-byte-stream ordering requirement of a shared TCP connection. HTTP/3 can still experience delays from packet loss on the affected stream, congestion, resource limits, header-compression dependencies, or server-side business processing.

Therefore, saying "HTTP/3 never suffers blocking" is false. The benefit lies in a specific transport organization mechanism, not the disappearance of all dependencies.

To understand this mapping, see the transport overview in [RFC 9114, Section 1](https://www.rfc-editor.org/rfc/rfc9114.html#section-1). You do not need to put packet-loss recovery strategies into an API's resource creation or retrieval contract.

### 5.3. QUIC Using UDP Does Not Mean HTTP/3 Abandons Reliability

UDP by itself does not provide a reliable byte stream like TCP. QUIC builds the necessary mechanisms—including streams, loss recovery, and transport control—at its own protocol layer. Ordinary HTTP content on a QUIC stream does not become "loss-tolerant" just because the underlying packets are UDP.

Nor does this mean business logic runs exactly once. Reliable data transport and identifying a single order-creation intent are two separate problems.

### 5.4. HTTPS and HTTP Versions Are Related but Distinct Concepts

In common HTTPS deployments:

```text
HTTP/1.1 → TLS → TCP
HTTP/2   → TLS → TCP
HTTP/3   → QUIC with TLS-based security → UDP
```

This diagram separates layers rather than describing wire bytes or the full handshake. HTTP/1.1 and HTTP/2 also have non-TLS uses; for an `https` URI, the security channel must be satisfied properly. HTTP/3 uses security integrated within QUIC, rather than layering a TLS-over-TCP connection onto UDP.

Do not infer that `https://` implies HTTP/2 or HTTP/3. An HTTPS URL can be accessed over HTTP/1.1. Version selection depends on both endpoints' capabilities, negotiation, and network path—not the business endpoint name.

Server support for HTTP/3 also does not guarantee every client can use it. For instance, a network blocking UDP may force a client to fall back to an HTTP version over TCP if its configuration and capabilities allow. When switching to another supported version, the API contract must preserve its meaning.

## 6. Details That Must Not Be Copied Verbatim

### 6.1. Do Not Insert HTTP/1.1 Connection-Control Headers into HTTP/2 or HTTP/3

For example, connection-specific fields such as `Connection`, `Keep-Alive`, `Upgrade`, and `Transfer-Encoding` must not be carried verbatim into HTTP/2 or HTTP/3 messages. Protocol stacks and proxies must convert properly rather than merely changing a version label.

These rules are specified in [RFC 9113, Section 8.2.2](https://www.rfc-editor.org/rfc/rfc9113.html#section-8.2.2) and [RFC 9114, Section 4.2](https://www.rfc-editor.org/rfc/rfc9114.html#section-4.2).

`TE` is distinct from `Transfer-Encoding`: HTTP/2 and HTTP/3 permit an exception for requests using `TE` with the value `trailers`. Do not treat that exception as allowing `Transfer-Encoding: chunked` on HTTP/2 or HTTP/3.

In API code, let the HTTP library or container handle framing appropriately. Do not manually set `Transfer-Encoding: chunked` just to express that a JSON list has many items or that a service processes data incrementally.

### 6.2. Chunked Is Not Required for Streaming

HTTP/1.1 has chunked transfer coding; HTTP/2 and HTTP/3 use their own mechanisms for splitting and terminating data. All three can support incremental sending or receiving of content when implementation components and the application contract allow it.

DATA frame, chunk, or packet boundaries do not equal record boundaries in an application format. If an application needs to process records before receiving the entire body, it must select an appropriate format and delimiting convention, then verify buffering behavior across client, proxy, and server.

Similarly, `Content-Length` is not forbidden just because a connection uses HTTP/2 or HTTP/3. It may appear per applicable rules, though it is no longer the sole way to signal end-of-body on a stream. When sent, its value must be consistent and valid for the message type.

Do not apply a naive rule like "seeing `Content-Length: N` means every response always has N bytes of body." Method and status semantics still apply: `HEAD` responses have no content, and statuses like `204` or `304` follow their own rules. In particular, do not arbitrarily attach `Content-Length` to `204`.

### 6.3. Field Names, Order, and Reason Phrases Are Not Business Keys

HTTP field names have case-insensitive semantics. HTTP/2 and HTTP/3 require field names to be encoded in lowercase; clients should use their library's header APIs instead of comparing raw byte casing shown in logs.

Do not treat a tool displaying `Content-Type` as `content-type` as a missing header. At the same time, do not generalize that all header **values** are case-insensitive; each field has its own rules.

Do not depend on ordinary header order to drive business logic. However, the protocol layer still has structural constraints, such as pseudo-header placement; "the application does not rely on order" does not permit emitting protocol-invalid messages.

HTTP/2 and HTTP/3 lack a status line containing a reason phrase like HTTP/1.1. A tool may synthesize `HTTP/2 200` for human readers; that is not proof such a text line crossed the network. Clients handle codes like `200`, `404`, or `409`, rather than scanning for strings like `OK` or `Not Found`.

## 7. A Single Request Can Traverse Multiple Versions

```mermaid
flowchart LR
    A[Client] -->|HTTP/3| B[CDN or edge proxy]
    B -->|HTTP/2| C[API gateway]
    C -->|HTTP/1.1| D[Java/Spring application]
```

This diagram illustrates one possible configuration, not a claim that every system uses this chain. Each hop has its own connection and negotiated protocol version.

If a client sends `GET /books/b_42`, the gateway does not turn it into a different business operation just because the downstream hop uses HTTP/1.1. Intermediaries must translate messages accurately per version, route to the right resource, and preserve applicable field semantics according to policy.

Practical considerations:

- The upstream host used for connection may differ from the public host; authority and route mapping must be configured intentionally.
- Connection-specific fields must not be forwarded mechanically.
- Authentication credentials and identity are forwarded or exchanged under an explicit trust policy; never allow version translation to accidentally bypass permission checks.
- `Location`, cache policies, and preconditions must remain meaningful to external clients.
- Buffering, size limits, and timeouts at each hop can change observed behavior, especially for large bodies or streaming.

If a CDN serves a result from cache, the origin may never receive a new request. If a gateway generates `504` due to an upstream timeout, that is the gateway's response; do not conclude the controller returned `504` without checking logs.

### 7.1. Application Logs May Only Reflect the Nearest Hop

A client may report HTTP/3 while the application logs HTTP/1.1. Both observations can be true when a proxy in between translates versions.

During investigation, note explicitly which connection you are observing: client–edge or gateway–origin. If you need the version from another hop, use telemetry or metadata under a trusted configuration. Do not trust a client-supplied header solely because its name sounds like proxy-generated metadata.

Protocol version should never be user-supplied input capable of altering permissions or business outcomes.

## 8. Business Guarantees Do Not Come from Transport

### 8.1. Methods Preserve Their Semantic Properties

In a contract-compliant API:

- `GET` remains safe in the sense that the client does not request a business state change. Writing access logs on reads does not turn `GET` into an order-creation operation.
- Idempotency of a method refers to the intended effect of repeating the same request, not whether every response is identical.
- A `DELETE` can return `204` the first time and `404` the next without contradicting the idempotency of the delete effect.
- `POST` does not acquire method-level idempotency guarantees simply by traveling over HTTP/2 or HTTP/3.

Multiplexing can cause multiple requests to arrive concurrently at the processor, making proper consistency constraints in the application even more important. A stream ID is not an order ID, an idempotency key, or proof that a business transaction committed.

### 8.2. Lost Responses Still Leave Outcomes Uncertain

Consider an order-creation scenario:

```text
Client sends POST /orders
Server creates and commits the order
Response fails to reach the client
Client times out
```

This scenario can happen over any of the three versions studied. The client not receiving a response does not mean the server failed to create the order.

If the client sends a fresh creation request to retry, a duplicate order can be created. HTTP/3 does not provide "exactly once" for application transactions merely by running over QUIC; HTTP/2 does not provide it via streams either.

If the business requires safe retries, an explicit mechanism must be designed—such as an idempotency key bound to principal, operation, and payload. Storing the key and result must be consistent with resource creation. Retrying the same intent should not change the key merely because the subsequent connection uses a different HTTP version.

Some protocol signals may give more specific hints about whether a request was processed, and libraries must obey those rules. However, never infer "no business side effect occurred" from a generic timeout or reset.

### 8.3. Transport Errors Differ from HTTP Error Responses

| Client Observation | What Can Be Concluded? | What Cannot Be Concluded Yet? |
|---|---|---|
| Received valid `401` | An HTTP response requesting authentication handling per contract arrived | Cannot conclude the error is caused by HTTP version |
| Received `422` and validation body | The server or responding component rejected the data under that contract | Cannot conclude all protocol settings are correct |
| Handshake failed or connection errored | The exchange failed to complete as expected | Cannot assume there is a `500` status or JSON body to read |
| Response aborted before completion | The client did not receive a complete response | Cannot know the commit status of a write operation |

Stream error codes, connection errors, and HTTP status codes belong to different mechanisms. Do not mistake a protocol error name containing the word "internal" for a controller's `500 Internal Server Error` response.

### 8.4. Caching and Preconditions Keep the Same Purpose

After reading the book with an ETag in the earlier example, the client can revalidate conditionally:

```text
method: GET
target: https://api.library.example/books/b_42
Accept: application/json
If-None-Match: "book-b_42-v3"
```

This describes the request at the semantic level, not the socket syntax of a particular version. If the condition and resource state match, the server may return `304 Not Modified` with no body along with necessary cache metadata. If the representation changed, the result can be `200` with the new representation.

Switching the connection to HTTP/3 does not invalidate ETags nor make caching automatically correct. If the contract chooses `no-store` for order data, that directive must still be respected. If the system negotiates multiple variants, variant differentiation and caching policies must work properly across every supported transport path.

## 9. Applying This in Java/Spring

### 9.1. Placing Rules in the Right Layer

| System Component | Responsibility |
|---|---|
| Business service | Enforce business permissions, resource state, transactions, and deduplication per contract |
| Controller and DTOs | Map method, URI, payload, status, and application headers |
| HTTP server or container | Parse and encode messages per supported protocol |
| Proxy or gateway | Negotiate and forward per hop, TLS, routing, limits, and related policies |
| HTTP client | Use negotiated protocol, read responses, and handle connection errors appropriately |

Do not put version-based branching into service code just to support another version:

```text
if request uses HTTP/3:
    skip idempotency check
    return 200 for all results
else:
    check idempotency
    return status per business rules
```

Instead, a resource creation flow should keep the same checks and outcomes defined by the contract. Adding another transport option belongs to HTTP infrastructure configuration and capabilities, not a reason to alter resource creation rules.

In typical applications, controllers operate on requests already normalized by the framework. They do not decode HPACK/QPACK themselves, reassemble frames, or directly manage QUIC packet recovery. Do not reimplement those layers inside REST controllers.

### 9.2. Edge Support Does Not Equal Origin Support

A system may offer HTTP/3 at the CDN while the Java application behind the proxy only receives HTTP/1.1. That still provides HTTP/3 for the client–edge hop if that hop genuinely negotiates and serves HTTP/3.

Conversely, enabling a setting in the application does not prove external clients actually used that protocol. You must verify client, server, underlying library, TLS/QUIC, proxy, and network-path capabilities in the actual deployment environment.

This lesson does not give a one-size-fits-all snippet to enable HTTP/2 or HTTP/3 across every Spring, container, and vendor version. In production deployments, check the documentation of your actual components and confirm which protocol is selected on each hop.

### 9.3. Do Not Depend on Raw Diagnostic Strings from Libraries

A business test should assert numeric status codes, headers under applicable rules, and parsed data. Do not verify success by checking whether the response starts with the exact string `HTTP/1.1 200 OK`, because another valid transport path may not put that line on the wire.

However, do not ignore meaningful discrepancies: missing security headers, wrong `Location`, missing required JSON fields, or truncated bodies must still be caught. Normalization in assertions should strip irrelevant presentation details without masking contract bugs.

## 10. Testing Shared Semantics and Version-Specific Behavior

### 10.1. Contract Matrix Across Supported Versions

Keep test data and preconditions equivalent, then run key cases across each supported transport path:

| Test Case | Business/HTTP Outcome to Preserve |
|---|---|
| Read existing book | `200`, schema-valid JSON, accurate data and media type |
| Read non-existent book | `404` per contract, never turning into success due to version change |
| Conditional read with unchanged ETag | `304`, no body, appropriate cache metadata |
| Call `HEAD` if supported by API | Returns corresponding metadata without sending response content |
| Create valid resource | `201`, usable URI in `Location`, persisted data |
| Validation failure | Status and error structure match contract, no unintended writes |
| Missing credentials on protected operation | `401` with appropriate challenge |
| Authenticated but unauthorized | `403` or published resource-hiding policy |
| Same creation intent retried over another version | No duplicate if the API commits to a corresponding idempotency mechanism |

Do not require separate creation tests on the three versions to return the exact same `id` or timestamp; they can be three valid new creations. To test retrying the same intent, control the key, payload, and initial state according to the contract.

When comparing results, you can ignore meaningless differences such as header-name casing or JSON object property order. Do not ignore array element order if the contract mandates ordering.

### 10.2. Protocol and Infrastructure Testing

Beyond the application contract, verify things controller unit tests alone cannot prove:

- Which protocol version the client actually negotiated on the target hop; distinguish requesting a version from successfully selecting it.
- That proxies translate authority, paths, valid fields, and bodies accurately across hops.
- That invalid `Connection` or `Transfer-Encoding` fields are not emitted on HTTP/2 and HTTP/3.
- That large bodies, streaming, and header limits work properly without truncation or unwanted buffering.
- That connection errors, resets, and timeouts are recognized properly by the client rather than masked as successful JSON responses.
- That when one version is unavailable, fallback to another version preserves the contract, authentication, and retry policy.

Mock requests or MVC slice tests are valuable for verifying HTTP mapping and business logic, yet they do not open real QUIC connections or prove CDN negotiation. To verify a hop, observe and exercise that actual hop.

### 10.3. Measuring Performance Under Comparable Conditions

Do not conclude HTTP/3 is always faster after a single call. Results depend on network latency, packet loss, connection reuse, header/body sizes, concurrency, and server processing time.

When comparing, record the actual protocol version used, payload, proxy/cache path, connection state, and latency distribution. A request hitting an edge cache cannot serve as proof that one transport is faster than a request hitting the origin database.

Optimization aims to serve the contract more efficiently in real environments. Schema bugs, authorization flaws, or broken deduplication still need fixing in their respective layers even when network latency drops.

## 11. Distinguishing Different Kinds of "Versions"

| Concept | Example | What It Changes |
|---|---|---|
| API version | `/api/v2/books` or chosen versioning scheme | Application contract or capabilities |
| HTTP version | HTTP/1.1, HTTP/2, HTTP/3 | How HTTP messages are expressed, exchanged, and transported |
| TLS version | A TLS version supported by the involved components | Connection security mechanism per standard and configuration |
| Representation/resource version | ETag of a book representation | State or variant used for preconditions and caching |

A client can call API v2 over HTTP/1.1, or call the same API contract over HTTP/2 and HTTP/3. You do not need to change paths to `/http3/books` just to use a different transport.

TLS, HTTP, and QUIC have specific compatibility constraints; being "distinct concepts" does not mean every version combination is valid. The key principle is never to use the name of one kind of version to infer the value or guarantees of another.

## 12. Practice: Analyzing an Incident

A team records the following situation:

> The client tool reports HTTP/3, while application logs report HTTP/1.1. After a timeout on order creation, the client switches connections and retries over HTTP/2. Two orders appear in the system.

Answer these questions:

1. Do the two version observations necessarily contradict each other? Which hops should be drawn?
2. Does the timeout prove the first creation request was not processed?
3. Does switching from HTTP/3 to HTTP/2 represent a new order-creation intent from the user?
4. What information is needed to correlate the two requests and the commit outcomes?
5. What mechanism must be designed to retry the same intent without creating duplicates?
6. Are controller tests sufficient to verify client HTTP/3 behavior?

The investigation approach is to reconstruct the client–proxy–origin chain, confirm the protocol version at each hop, and correlate requests with persisted records. Two orders indicate a need to review how creation intent is identified, retry policies, and deduplication consistency; changing transport alone will not solve that problem.

When designing or troubleshooting an API, always ask two separate questions: **what does the message mean under the contract** and **how was the message encoded, transmitted, and forwarded**. Answering both accurately keeps business behavior stable as infrastructure evolves from HTTP/1.1 to HTTP/2 or HTTP/3.
