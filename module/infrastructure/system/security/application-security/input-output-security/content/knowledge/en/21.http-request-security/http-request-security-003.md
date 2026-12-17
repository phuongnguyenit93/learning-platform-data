# Content-Length, Transfer Encoding, and Request Smuggling

## Objectives and Scope

An HTTP request does not consist solely of a method, path, and headers; the server must also determine the exact byte where the body ends so it knows where the next request begins on the same connection. In HTTP/1.1, `Content-Length` and `Transfer-Encoding` are the two mechanisms directly responsible for determining message body boundaries. If a reverse proxy, load balancer, WAF, and backend interpret them differently, a single byte stream can be split into different requests at different layers. This boundary discrepancy is called HTTP request smuggling or request desynchronization.

Request smuggling can cause another user's request to be spliced in, bypass certain proxy-layer controls, poison caches, misroute requests, or cause responses on a shared connection to be paired with the wrong request. The risk is especially notable when architectures chain multiple proxies, downgrade HTTP/2 to HTTP/1.1, or reuse upstream connections.

This lesson belongs to the **HTTP request security** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain covers designing controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, and JSON contexts. Within this scope, it is necessary to understand HTTP framing, handle `Content-Length` and `Transfer-Encoding` consistently, and configure proxy/backend layers so no two components can interpret the same request differently.

Core principles:

- Every HTTP request must have exactly one body boundary interpretation across its entire path.
- Never send both `Content-Length` and `Transfer-Encoding`; at receiving boundaries, reject ambiguous or invalid requests.
- Proxies and backends must use compatible parsers, versions, configurations, and normalization rules.
- When framing fails, close the connection per protocol rules; never reuse a connection with uncertain parser state.
- Test across the real gateway → proxy → backend chain, not just against a standalone application.

## 1. What Is HTTP Message Framing?

Message framing is how HTTP determines where headers end, how long the body is, and where the next request or response starts. In HTTP/1.1, requests are often transmitted sequentially over a single TCP connection; one connection can serve multiple sequential or pipelined requests. Therefore, all parties must agree on each message's boundaries.

An HTTP/1.1 request has the general structure:

```text
Request line
Header fields
CRLF
Message body (optional)
```

In HTTP/1.1, `Content-Length` and `Transfer-Encoding` serve distinct roles:

| Header | Role | Usage Example |
| --- | --- | --- |
| `Content-Length` | Declares message body length in octets (bytes) | Body with a known length upfront. |
| `Transfer-Encoding` | Declares transfer coding applied to the message in HTTP/1.1 | `chunked` allows streaming the body in chunks when total length is unknown upfront. |
| `Content-Encoding` | Describes representation encoding, e.g., gzip or br | JSON payload compressed prior to transmission. |
| `TE` | Request field advertising transfer codings the client accepts; in HTTP/2 only `trailers` is allowed | Not a mechanism for declaring request body framing. |

Do not confuse `Transfer-Encoding` with `Content-Encoding`. Transfer coding belongs to HTTP/1.1 message transmission and framing; content coding describes how the representation is encoded or compressed. A body can be gzip-compressed and then transmitted using chunked encoding; each header describes a different layer.

### 1.1. Content-Length Is Measured in Bytes, Not Characters

`Content-Length` specifies the number of octets in the message body. For UTF-8 text, the byte count can exceed the visible character count. For example, a single Vietnamese character can occupy multiple bytes. If an application computes length by character count while sending a UTF-8 body, the header will not match the actual body.

When constructing requests, let the HTTP client/library compute the length after serializing and encoding the body. Never compute `Content-Length` from string length in a programming language unless the string has already been converted to a byte array in its final encoding.

### 1.2. Header and Body Boundaries

HTTP/1.1 uses an empty CRLF line to terminate the header section. The parser then determines the body via framing rules. If parser A terminates the body earlier than parser B, remaining bytes may be treated as a new request by A while B still considers them part of the current body.

This is the foundational condition for request desynchronization: the same byte stream where two parsers disagree on where one message ends.

## 2. Content-Length

`Content-Length` declares the message body length in bytes. If a request carries a body of known length, the client typically sends a single valid value:

```http
POST /api/profile HTTP/1.1
Host: app.example
Content-Type: application/json
Content-Length: 18

{"active":true}
```

The number in the example merely illustrates header placement; in real implementations, the client library must calculate the exact byte length of the actual body. If the body does not match the declared length, the server may stall waiting for more data or misread subsequent bytes.

### 2.1. Value Processing Rules

`Content-Length` must be a valid, non-negative length expressed in decimal digits and within parser/application limits. Reject cases such as:

- Values that are not valid decimal integers.
- Negative values, overflows, or values exceeding the endpoint's body limit.
- Multiple conflicting `Content-Length` values.
- Comma-separated value lists containing malformed elements.
- Headers with whitespace or abnormal syntax that cause layers to parse differently.

RFC 9112 permits recipients to handle certain cases of identical duplicate `Content-Length` values by normalizing them to a single value; recipients may also reject them. In multi-proxy/backend systems, the safest and most auditable policy is typically to reject duplicate `Content-Length` headers at the edge to eliminate parser discrepancies.

If the header contains multiple differing values or invalid values, message framing cannot be determined safely. The server must treat this as an unrecoverable error, return an appropriate error response, and close the connection.

### 2.2. Do Not Trust Manually Set Content-Length from Applications

Clients or middleware might modify the body after headers were set. If the body is subsequently serialized, compressed, or transcoded, an earlier `Content-Length` becomes inaccurate. Let the HTTP stack own framing calculation; avoid manually mutating framing headers after the client constructs the request.

On the server, never use a client-supplied field in JSON or query parameters as the actual body length. Only the HTTP parser determines framing. The application must still enforce its own size limits, because a validly framed body can still be too large.

## 3. Transfer-Encoding and Chunked

HTTP/1.1 supports the `chunked` transfer coding, enabling a body to be sent in chunks without knowing the total byte count upfront. Each chunk carries its own size; the message terminates with a final zero-length chunk per chunked encoding syntax.

Conceptual example:

```text
HTTP/1.1 request headers
Transfer-Encoding: chunked

chunk size
chunk data
chunk size
chunk data
terminal chunk
optional trailers
```

The parser must decode chunked framing strictly according to syntax, including chunk sizes, CRLFs, the terminal chunk, and trailers. Never write a custom chunked parser using substring matching or regex splitting.

### 3.1. Transfer-Encoding Rules

In HTTP/1.1, when a request has `Transfer-Encoding` and the final coding is `chunked`, body length is determined by decoding chunked framing. If a request includes `Transfer-Encoding` where the final coding is not `chunked`, the server cannot determine request boundaries normally; RFC 9112 requires the server to return `400 Bad Request` and close the connection.

`chunked` must appear as the final coding in the transfer coding list to delimit the end of the message. Servers or proxies that do not support a requested transfer coding must handle it per specification and support policy; never silently skip an unsupported coding and continue parsing as if the body were unchanged.

### 3.2. Content-Length Alongside Transfer-Encoding

A sender must not include both `Content-Length` and `Transfer-Encoding` in the same message. Under RFC 9112, if a recipient receives both, `Transfer-Encoding` overrides `Content-Length` when determining framing; however, their simultaneous presence indicates a message potentially involved in request smuggling. Recipients should treat it as an error and close the connection after sending the response. Intermediaries may strip `Content-Length` before forwarding in certain specification-compliant cases, but defensive systems should reject ambiguous requests at the boundary rather than guessing sender intent.

Never rely on the assumption that every proxy selects the same header. That exact discrepancy creates desynchronization risk.

### 3.3. Trailers

Chunked transfer coding may include trailer fields after the terminal chunk. Trailers are not initial headers and may only be used for protocol-permitted fields. Do not place framing, routing, authentication, or authorization data into trailers if upstream/downstream layers do not handle them identically.

Parsers must validate trailers against an allowlist and enforce count and size limits; never merge trailers arbitrarily into regular headers.

## 4. How Request Smuggling Occurs

Request smuggling happens when two HTTP parsers along the same transmission path determine different request boundaries. A classic case involves a reverse proxy or load balancer sitting in front of a backend:

```text
Client
  │
  ▼
Front-end proxy / WAF
  │  parser A determines body boundary
  ▼
Backend server
     parser B determines a different body boundary
```

If the front-end thinks the first request has ended while the backend believes the body is still continuing—or vice versa—leftover bytes can be interpreted as the next request at one layer. When connections are reused, data from a subsequent request can be spliced into an earlier request.

### 4.1. What Are CL.TE and TE.CL?

These labels describe which parser prioritizes which mechanism; they are not new header types:

| Label | Interpretation Discrepancy | Potential Consequence |
| --- | --- | --- |
| CL.TE | Front-end uses `Content-Length`, backend uses `Transfer-Encoding` | The two layers choose different body termination points. |
| TE.CL | Front-end uses `Transfer-Encoding`, backend uses `Content-Length` | One layer treats leftover data as a new request while the other has not finished reading the body. |
| TE.TE | Both layers support `Transfer-Encoding` but handle syntax, codings, or malformed headers differently | One layer recognizes the coding while the other ignores or normalizes it differently. |

Risk does not require a completely broken parser. One parser might reject an unusual header while another attempts recovery; or a proxy might strip, merge, or rewrite headers into a form the backend interprets differently.

### 4.2. Why Connection Reuse Amplifies Impact

HTTP/1.1 typically uses persistent connections to amortize TCP/TLS setup costs. If parser state becomes desynchronized, subsequent requests on the same connection can be merged with a previous body or response. This can result in:

- A request reaching the backend that the front-end never recognized as a separate request.
- A later user's request being interpreted inside the earlier user's context.
- Responses arriving out of order or being paired with the wrong pending request.
- Caches or proxies storing a response under a URL/key that does not match what generated it.

Connection reuse is not inherently flawed; it becomes dangerous when a message with uncertain framing is permitted to continue over that connection.

### 4.3. Security Impact

Depending on the architecture, request smuggling can enable:

- Bypassing certain WAF or routing rules at the front-end.
- Cache poisoning by causing the cache and backend to disagree on which request produced a response.
- Crossing authentication or authorization boundaries when layers bind different request identities.
- Interfering with other users' requests on shared upstream connections.
- Causing response queue desynchronization, intermittent errors, timeouts, or content leakage.
- Reaching internal endpoints via requests interpreted differently by the backend than the front-end.

Not every system with a proxy is exploitable in every way. Risk depends on topology, connection pooling, caching, how the proxy reconstructs requests, and exact parser behaviors.

## 5. HTTP/2 and Translation to HTTP/1.1

HTTP/2 uses frames and stream IDs to delimit messages rather than concatenating requests in a raw byte stream like HTTP/1.1. Bodies travel inside `DATA` frames and end when the stream closes. This eliminates certain HTTP/1.1 framing ambiguities on pure HTTP/2 hops, but does not eliminate risk when a gateway translates between versions.

### 5.1. Relevant Rules in HTTP/2

- HTTP/2 does not use `Transfer-Encoding: chunked`; the `Transfer-Encoding` header is forbidden in HTTP/2.
- The `TE` header is only permitted with the value `trailers` per HTTP/2 rules.
- If `Content-Length` is present, its value must match the total octets of content in `DATA` frames; mismatches render the message invalid.
- HTTP/2 uses frame/stream framing; never carry over HTTP/1.1 chunked interpretation into HTTP/2.

### 5.2. Downgrade Risks

An edge server may accept HTTP/2 from clients and convert requests to HTTP/1.1 for the backend. The edge must reconstruct valid HTTP/1.1 framing. If it forwards headers or bodies inconsistently, the backend may receive a different message than the one the edge validated.

Mistakes to avoid:

- Forwarding invalid `Transfer-Encoding` to an HTTP/1.1 backend.
- Retaining a `Content-Length` that no longer matches the body after the edge decodes, filters, or transforms content.
- Reusing hop-by-hop or connection-specific headers from HTTP/2.
- Interpreting `TE` as `Transfer-Encoding`.
- Allowing one layer to measure body length by frames while a downstream layer uses an old header.

The gateway must terminate HTTP/2 parsing, verify the stream/body, and serialize a fresh HTTP/1.1 request with a single, accurate framing mechanism. Never copy the entire header set verbatim from HTTP/2 to HTTP/1.1.

## 6. Malformed Headers and Parser Differentials

Request smuggling is not limited to the two framing headers. Parser disagreements can also stem from header syntax and normalization:

- Duplicate headers or header names with differing casing.
- Whitespace before the `:` colon or non-standard whitespace around values.
- Obsolete line folding (`obs-fold`) or abnormally wrapped header lines.
- Multiple `Transfer-Encoding` fields or coding lists in varying orders.
- Malformed chunk sizes, chunk extensions, or trailers.
- Oversized headers, excessive field counts, or values exceeding limits.
- Control characters, invalid CR/LF, or non-ASCII bytes interpreted differently.

HTTP field names are case-insensitive, but parsers must follow strict grammar. RFC 9112 requires servers to reject requests with whitespace between a field name and its colon. For `obs-fold` in requests, recipients should reject or handle per standard rules before forwarding; a consistent, fail-closed policy is easier to audit.

Never normalize headers by stripping whitespace, unfolding lines, or removing characters arbitrarily at one layer if a downstream layer receives a different raw version. Normalization must occur at a single clear owner, forwarding only a canonical representation.

## 7. Prevention at Reverse Proxy and Backend

Effective prevention requires every hop to share the same interpretation, or an authoritative hop to completely normalize messages before forwarding. Key controls:

### 7.1. Reject Ambiguous Framing at the Edge

- Reject requests containing both `Content-Length` and `Transfer-Encoding` per edge policy.
- Reject duplicate `Content-Length` headers, even when values match, if the system adopts a strict policy to eliminate parser ambiguity.
- Reject malformed, negative, overflowing, or over-limit `Content-Length` values.
- Reject invalid `Transfer-Encoding`, unsupported codings, or `chunked` not appearing last.
- Reject malformed chunk framing, invalid trailers, and abnormal header syntax.
- Do not attempt to patch up an ambiguous request and forward it unless you can prove every downstream layer will interpret the exact same message.

### 7.2. Normalize and Reconstruct the Request

The proxy should parse the request completely, enforce policy, and emit a new request using a single framing method. When forwarding:

- Strip hop-by-hop and connection-specific headers per HTTP rules.
- Never forward two conflicting framing sources simultaneously.
- When using `Content-Length`, calculate it from the exact final body bytes sent upstream.
- When using `chunked`, generate valid chunked framing and drop any stale length header.
- Do not forward client-controlled headers that the proxy and backend interpret differently if those headers affect routing or identity.
- Ensure the body is not modified after framing is computed.

Do not simply delete `Content-Length` or `Transfer-Encoding` with a WAF regex. Use a standard HTTP parser/serializer and verify that the forwarded request has a single unambiguous boundary.

### 7.3. Synchronize Configuration Across Layers

- Run patched versions of proxies, gateways, WAFs, and servers; track vendor security advisories.
- Configure all layers with aligned policies for duplicate headers, chunked encoding, body sizes, whitespace, and malformed requests.
- Avoid exposing a backend directly to the Internet if it is only safe behind a controlling proxy.
- When running multiple backend types or protocols, test every path and every connection pool.
- Limit connection pooling across trust boundaries; close upstream connections on any framing error or uncertain state.

### 7.4. Close Connections on Invalid Framing

When a server receives a request with invalid framing, do not continue reading the next request on the same connection as if the parser could resynchronize. Return an appropriate error and close the connection so leftover bytes cannot be parsed as a new request.

Proxies must also discard an upstream connection if either the outgoing request or incoming response encounters a framing error. Never return that connection to the pool. Reusing a desynchronized connection can corrupt other clients' requests.

## 8. Content-Length, Transfer Coding, and Resource Limits

Correct framing does not replace resource limits. A validly framed request can still exhaust resources:

- Enforce maximum body size at the CDN/WAF, reverse proxy, and application; limits must be compatible.
- Enforce read timeouts, idle timeouts, and minimum body receive rates to defeat slow requests.
- Bound header count, total header size, and trailer count.
- Cap chunk size and total body size after decoding transfer codings.
- When `Content-Encoding: gzip` or `br` is used, bound both compressed wire size and decompressed size.
- Use streaming and backpressure rather than unbounded buffering.
- Bound in-flight requests, connections, and queues according to backend capacity.

`Content-Length` is framing metadata, not a security quota. Never pre-allocate a huge buffer solely because a client declared a large number; validate limits first, read bounded chunks, and stream the body when appropriate.

## 9. Logging and Monitoring Desynchronization

Request smuggling can produce hard-to-reproduce symptoms: wrong responses for requests, unexplained timeouts, backend requests missing from edge logs, or abnormal connection closures. Collect logs and metrics across layers while avoiding sensitive raw payloads.

Monitor:

- Rejection rates due to `Content-Length`, `Transfer-Encoding`, duplicate headers, or malformed chunks.
- HTTP `400`, `408`, `413`, `421`, `431`, `502`/`503`, and connection resets/early closes per hop.
- Upstream connections evicted from pools after parse errors.
- Request count discrepancies between edge and backend.
- Anomalous request latency, response correlation mismatches, and queue waits.
- HTTP version on client-facing vs. backend-facing hops; count of downgraded requests.
- Received body size, decompressed body size, and read/parse durations.

Propagate a request ID across hops and log parser decisions as metadata: framing mode, body byte count, header error codes, and upstream connection IDs per policy. Never log full authorization headers, cookies, JSON bodies, or personal data.

Do not use client-controlled headers as arbitrary metric labels, as cardinality can grow unboundedly. Record error categories using a bounded enum and store sensitive diagnostic details in access-controlled logs.

## 10. Safe Testing in Staging Environments

Request smuggling tests must be executed only against authorized and isolated systems, because abnormal framing tests can desynchronize connection state or affect subsequent requests. Never run tests against production or third-party services without approval and impact controls.

### 10.1. Testing Parsers and Configuration

- Verify edge and backend run patched versions with identical framing rules.
- Test valid `Content-Length`-only requests.
- Test valid `Transfer-Encoding: chunked`-only requests.
- Verify duplicate/conflicting `Content-Length` headers are rejected per policy.
- Verify requests containing both `Content-Length` and `Transfer-Encoding` are rejected at the edge.
- Verify unsupported transfer codings, invalid coding order, and malformed chunk framing are rejected.
- Verify header whitespace/`obs-fold` and duplicate headers are handled consistently.
- Verify UTF-8 bodies and compressed bodies preserve accurate framing after all transformations.

### 10.2. Multi-Hop End-to-End Verification

In a staging environment matching production topology:

1. Send test requests through the edge proxy/WAF to a canary backend holding no real data.
2. Record the number of requests received at the edge, parsed at the backend, and body byte counts at each hop.
3. Attach a unique request ID per request and verify response correlation.
4. After a rejected test, verify the connection is closed or evicted from the pool per policy.
5. Send a subsequent valid request on a new connection and confirm no residual data remains.
6. Repeat across both direct HTTP/1.1 paths and HTTP/2 downgrade paths.

Do not rely solely on response status codes. A test may return a normal status at the edge while leaving the backend connection desynchronized. Verify request counts, upstream connection lifecycles, and response mapping.

### 10.3. Differential Testing and Fuzzing

Use parser differential test suites or fuzzers designed for HTTP framing to detect discrepancies between proxy and backend versions. Run in a dedicated test environment, rate-limited, targeting a canary endpoint with no real accounts or data, and resetting connections/pools between cases.

Prefer test corpora maintained by vendors or internal security teams. When a discrepancy is found, save a minimal reproduction case in the isolated environment, identify which parser violates the contract, and fix the configuration or upgrade. Never turn test payloads into production data or guides for attacking external services.

## 11. Common Implementation Mistakes

| Mistake | Impact | Remediation |
| --- | --- | --- |
| Proxy uses `Content-Length`, backend uses `Transfer-Encoding` | Two layers may terminate the request at different bytes. | Normalize framing at the edge and align parsers. |
| Accepting both `Content-Length` and `Transfer-Encoding` | Introduces ambiguity for intermediate layers. | Reject requests containing both under a strict policy. |
| Allowing inconsistent duplicate `Content-Length` | Proxy and backend may pick different values. | Reject duplicate/conflicting lengths at the edge. |
| Ignoring unsupported `Transfer-Encoding` | Downstream layers may still process that coding. | Reject unsupported codings; do not forward ambiguously. |
| Modifying headers via regex or string manipulation | Can produce a request different from what the parser validated. | Use standard HTTP parsers and serializers. |
| Computing `Content-Length` by character count | UTF-8 bodies can have more bytes than characters. | Compute from final serialized bytes. |
| Reusing a connection after a framing error | Leftover bytes can corrupt the next request. | Return error and close/evict connection from pool. |
| Downgrading HTTP/2 while preserving framing headers | HTTP/1.1 backend may receive broken framing. | Parse HTTP/2 and serialize a fresh HTTP/1.1 request with single framing. |
| Testing only the backend or only the proxy | Misses parser differentials between hops. | Run end-to-end tests across the full chain. |
| Relying solely on WAF signatures | WAFs cannot resolve all parser and connection-state mismatches. | Patch parsers, normalize framing, and close broken connections. |
| Missing body/chunk/timeout limits | Validly framed requests can still cause DoS. | Enforce resource limits, streaming, and backpressure. |
| Logging full requests for debugging | Can expose tokens, cookies, PII, or sensitive payloads. | Log controlled metadata, request IDs, and error codes. |

## 12. Review Checklist

- [ ] Mapped the full HTTP path: CDN, WAF, load balancer, reverse proxy, service mesh, and backend.
- [ ] Every hop runs a patched HTTP parser with compatible framing configuration.
- [ ] HTTP/1.1 requests cannot carry both `Content-Length` and `Transfer-Encoding`.
- [ ] Duplicate/conflicting `Content-Length` is rejected or normalized consistently per standard; edge policy is documented.
- [ ] `Transfer-Encoding` is parsed strictly; `chunked` must be final and unsupported codings are rejected.
- [ ] Invalid lengths, overflows, malformed chunk syntax, abnormal trailers, and malformed headers are rejected.
- [ ] Whitespace before colon, `obs-fold`, and duplicate headers are handled consistently.
- [ ] `Content-Length` is computed from final body octets, not character counts.
- [ ] Proxy reconstructs upstream requests with a single framing mode and strips hop-by-hop headers properly.
- [ ] HTTP/2 contains no `Transfer-Encoding`; `TE` is handled per HTTP/2 rules.
- [ ] HTTP/2 downgrade produces a fresh HTTP/1.1 request with accurate body length or chunked framing.
- [ ] On framing errors, an appropriate response is sent and the connection is closed/evicted from the pool.
- [ ] Body, header, trailer, chunk, timeout, decompressed size, concurrency, and queue limits are enforced.
- [ ] Request IDs and metrics compare edge vs. backend without logging secrets or raw bodies.
- [ ] Staging tests cover CL-only, chunked-only, ambiguity, malformed framing, parser differentials, and connection reuse.
- [ ] Tests verify response correlation, backend request counts, and connection lifecycles, not just status codes.

## Conclusion

`Content-Length` defines body boundaries by byte count; `Transfer-Encoding: chunked` defines boundaries via HTTP/1.1 chunk structure. Request smuggling arises when a proxy and backend disagree on framing, typically due to differing treatment of these two mechanisms or malformed headers. Reject ambiguous requests, parse and re-serialize requests at an authoritative boundary, align parsers across hops, handle HTTP/2 downgrades properly, and close connections on framing errors. Combining body/time/concurrency limits, request-ID telemetry, and end-to-end staging tests prevents desynchronization from spilling over into other requests.
