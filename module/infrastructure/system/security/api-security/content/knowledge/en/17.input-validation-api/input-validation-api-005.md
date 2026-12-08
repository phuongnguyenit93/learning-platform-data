# Validating headers, content types, and encodings

## 1. Why validate headers, content types, and encodings?

An HTTP request entering an API consists of more than just a body. Before the application reads JSON or invokes business services, it receives headers, HTTP framing metadata, media types, content codings, and raw bytes to decode. If the gateway, proxy, web server, and application interpret a request differently, attackers can exploit that inconsistency to bypass security controls.

Validation at this layer verifies whether the request conforms to the protocol, matches expected formats, and stays within the API's supported limits. Common flaws include:

- Missing, duplicated, oversized headers, headers with invalid characters, or conflicting values.
- Clients sending a `Content-Type` unsupported by the endpoint while the server still attempts to parse the body.
- Requests declaring one charset while the body is encoded in another charset.
- Unsupported `Content-Encoding` or compressed payloads expanding into massive data.
- Proxies and backends disagreeing on `Content-Length` or `Transfer-Encoding`.
- Unicode data having multiple representations, causing inconsistent validation, authorization, signatures, and storage.
- Caller-supplied identity, tenant, or IP headers trusted by the application as verified data.

Within **SECURITY_API_SECURITY**, validating headers, content types, and encodings is part of per-endpoint validation. HTTPS protects data in transit but does not guarantee a request is structurally valid or conforms to the contract. Authentication verifies the caller, yet it does not make arbitrary headers trustworthy.

After this lesson, learners will be able to:

1. Identify which headers are required, allowed, repeatable, and bounded.
2. Validate `Content-Type`, `Accept`, and `Content-Encoding` against the endpoint contract.
3. Distinguish HTTP message framing from content coding.
4. Handle UTF-8, Unicode, percent-encoding, and canonicalization consistently.
5. Reduce risks of request smuggling, parser differentials, and decompression bombs.
6. Design validation, error responses, and negative tests for abnormal header/body cases.

## 2. Distinguishing data layers of an HTTP request

A request has multiple layers, each governed by its own rules:

| Component | Role | Example |
|---|---|---|
| Request line or pseudo-headers | Specifies method, target, and protocol/version | `POST /v1/orders` |
| Header fields | Metadata and request controls | `Authorization`, `Content-Type` |
| Message framing | Defines message/body boundaries in the protocol | `Content-Length`, `Transfer-Encoding` |
| Content coding | Transforms body representation for transport | `Content-Encoding: gzip` |
| Media type | Describes content format after decoding content coding | `application/json` |
| Character encoding | Maps bytes to characters in certain text formats | `UTF-8` |
| Application schema | Data structure and field rules | JSON Schema/DTO |

Avoid confusing these:

- `Content-Type` specifies what format the body belongs to.
- `Content-Encoding` specifies which content coding encoded/compressed the body.
- `Transfer-Encoding` in HTTP/1.1 relates to how messages are framed/transferred between hops.
- Charset specifies how bytes are decoded into characters in certain media types.
- Schema defines data structure after the parser has read the right format.

Example:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 128

<compressed bytes>
```

In this example, the body is gzip-compressed; after decompression, the content is JSON. `Content-Length` in HTTP/1.1 describes the message content length under that request's framing rules, not the number of JSON characters after decompression.

Do not attempt to process the body with a JSON parser before resolving framing, content coding, and media type. Each step must have bounds and a single consistent interpretation across layers.

## 3. Defining header contracts per endpoint

Headers can be required, optional, proxy-added, or meaningful only to certain operations. The API must define them clearly rather than accepting arbitrary values and letting individual controllers guess.

### 3.1. Header classification

| Group | Examples | Handling |
|---|---|---|
| Authentication | `Authorization`, `X-API-Key` | Verify via security mechanism; never log values |
| Content metadata | `Content-Type`, `Content-Encoding` | Validate against supported media types/codings |
| Negotiation | `Accept`, `Accept-Encoding` | Select an appropriate response representation |
| Conditional requests | `If-Match`, `If-None-Match` | Parse per HTTP and endpoint semantics |
| Idempotency | `Idempotency-Key` | Validate format, length, scope, and retention |
| Correlation/tracing | `traceparent`, request ID | Parse per standard; bound length; never use as identity |
| Proxy/network | `Forwarded`, `X-Forwarded-For` | Trust only from configured proxies |
| Application-specific | `X-Client-Version` | Define format, length, and meaning |
| Hop-by-hop | `Connection`, `Transfer-Encoding` | Let HTTP stack/proxy handle per protocol; never forward arbitrarily |

### 3.2. Required and optional headers

Each endpoint should specify which headers are required. For example:

- JSON-accepting endpoints require `Content-Type: application/json`.
- Upload endpoints require a supported multipart media type.
- Write endpoints may require `Idempotency-Key`.
- Endpoints with optimistic locking may require `If-Match`.
- Authenticated endpoints require the appropriate credential scheme.

If a required header is missing, the server returns an error per contract. Do not guess content type from the body or filename extension when the API mandates a specific format.

### 3.3. Intentional allowlisting

It is not strictly necessary to reject every unknown header because proxies, tracing, or client libraries may add valid metadata. However, endpoints must allowlist headers that affect security and business logic.

You should:

- Read only headers the endpoint actually uses.
- Explicitly define which internal headers the gateway adds.
- Strip identity headers sent by public clients before building a trusted context.
- Reject or ignore invalid application-specific headers per published policy.
- Prevent an unknown header from inadvertently controlling roles, tenants, routing, feature flags, or debug modes.

An `X-User-Id` header is not proof of identity. If the system uses internal headers to propagate identity, the gateway must authenticate the source, strip caller-sent values, and overwrite them with information derived from the verified token/session. Backends may trust that header only across a protected trust boundary.

## 4. Validating header syntax, count, and size

Headers are untrusted input. Before using them, enforce limits at ingress and in the application.

Limits commonly required:

- Total header size for a request.
- Number of header fields.
- Maximum length of each field name and value.
- Dedicated length limits for `Authorization`, cookies, and application-specific headers.
- Occurrence count of a header.
- Size of request target, path, and query string.
- Trailer size if trailers are permitted by protocol and infrastructure.

Thresholds must align across gateway, web server, framework, and business needs. If ingress allows 64 KB while the backend only handles 16 KB, requests may be rejected at different layers or create parser differentials. Align limits and test along the full path.

### 4.1. Header names and header values

HTTP header names are case-insensitive. Therefore, `Content-Type`, `content-type`, and `CONTENT-TYPE` must be treated as the exact same field name.

Do not use case-sensitive string comparisons that create different policies for the same header. Normalize names per HTTP stack rules or use the framework's standard header APIs.

Header values have their own syntax. Do not split blindly on commas or semicolons when header grammar may contain quoted strings or complex structures. Use parsers appropriate to each standard header.

### 4.2. Repeated headers and conflicting values

Some headers allow multiple field lines or value lists; others cannot be merged arbitrarily. For example, `Set-Cookie` cannot be parsed like a normal comma-separated list. Sensitive headers such as `Content-Length`, `Host`, `Authorization`, or internal identity headers require clear policies if repeated.

Do not assume the framework always returns the first or last value in a way every proxy agrees on. Define:

- Which headers allow repetition.
- Which headers may be combined per grammar.
- Which headers must appear exactly once.
- Behavior on duplicate or conflicting values.
- Behavior when proxy and backend interpret differently.

For critical headers with conflicting values, the safe choice is usually to reject the request at the HTTP edge and ensure downstream layers behave identically.

### 4.3. Control characters and CRLF

Do not accept `CR` (`\r`), `LF` (`\n`), `NUL`, or disallowed control characters in header values. If header data is interpolated into responses, logs, or downstream protocols without control, attackers can trigger header injection or log injection.

HTTP field values follow a specific grammar; do not arbitrarily trim or fix invalid characters and continue processing. Rejecting invalid input prevents two layers from interpreting the same string differently.

### 4.4. Do not re-parse raw headers when the framework already parsed them

Applications should use the framework's HTTP APIs to read parsed headers. Never grab raw socket bytes and write an ad-hoc header parser inside a controller. Hand-rolled parsers easily get whitespace, quoted values, duplicate fields, line endings, and protocol versions wrong.

At the edge, keep web servers/proxies updated and configured consistently. In the application, process only headers provided by the HTTP stack and validate their semantics per endpoint.

## 5. Request smuggling and framing inconsistencies

HTTP request smuggling can occur when two components along the request path interpret message boundaries differently. Attackers exploit disagreements between a frontend proxy/load balancer and a backend so part of one payload is interpreted as a separate request.

### 5.1. Content-Length and Transfer-Encoding

In HTTP/1.1, `Content-Length` can specify the message body length. `Transfer-Encoding: chunked` is an alternative framing mechanism. If a request contains both or conflicting values, the proxy and backend may choose different interpretations.

Do not implement custom `Content-Length` vs. `Transfer-Encoding` precedence logic in the application. HTTP parsers and proxies must comply with RFC 9112 and follow a uniform deployment policy. Requests with ambiguous or malformed framing must be rejected, connections handled safely, and never forwarded as ordinary requests.

Principles:

- Prevent frontend and backend from disagreeing on framing.
- Reject requests with duplicate or conflicting `Content-Length` per parser policy.
- Handle `Transfer-Encoding` per grammar and permit only supported codings.
- Never forward raw hop-by-hop headers to the next hop.
- Never allow application code to modify framing headers after the HTTP server has parsed them.
- Keep proxies, load balancers, and frameworks patched against known request smuggling variants.

### 5.2. Transfer-Encoding is not Content-Encoding

These two fields have similar names yet serve different purposes:

- `Transfer-Encoding` controls how the message is framed or transformed during transfer in HTTP/1.1.
- `Content-Encoding` describes the coding applied to the representation body, such as `gzip`.

`Transfer-Encoding: chunked` does not mean the body is gzip or JSON. `Content-Encoding: gzip` does not define HTTP message boundaries.

Do not use one validator for both. Framing belongs to the HTTP stack/proxy; content coding belongs to the application or middleware representation pipeline.

### 5.3. HTTP/2 and HTTP/3

HTTP/2 and HTTP/3 use different framing from HTTP/1.1. Header blocks include pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path`; HTTP/1.1 rules must not be applied mechanically.

Let the HTTP stack handle pseudo-headers and protocol constraints. For example, `Host` and `:authority` must be handled consistently per protocol translation rules; do not allow proxy and backend to route to two different authorities. Reject connection-specific headers prohibited by HTTP/2. When a gateway downgrades HTTP/2 to HTTP/1.1, verify the translation cannot introduce framing ambiguity.

## 6. Validating Content-Type

`Content-Type` describes the media type of the request body representation. The server uses it to select the parser and validation pipeline.

Examples:

- `application/json`
- `application/problem+json`
- `application/xml`
- `multipart/form-data; boundary=...`
- `application/octet-stream`
- `text/csv; charset=utf-8`

### 6.1. Comparing media types properly

A media type consists of type and subtype; type/subtype names are case-insensitive. Parameters have their own grammar and may contain quoted values. Do not compare the entire header with a simple string `equals` when the endpoint permits valid parameters.

For instance, `application/json; charset=utf-8` and `application/json` may be treated as the same JSON media type if the contract permits that parameter. However, the server must not ignore unsupported parameters or accept every media type merely because the string starts with `application/json`.

Parse into a structured media type using a standard library, then check:

1. Are type/subtype in the endpoint's allowlist?
2. Are parameters valid and supported?
3. Is `boundary` present and valid if multipart?
4. Is `charset` allowed by the media type and contract?
5. Does the body actually parse under the declared media type?

### 6.2. Do not trust filename extensions or self-declared content

A filename `report.json` does not prove the content is JSON. A header `Content-Type: application/pdf` does not prove the bytes are a valid PDF.

For uploads, check multiple layers:

- Is the declared media type allowed?
- Do file signatures/magic bytes match?
- Can a specialized parser safely read the file?
- Are size, page count, entry count, archive depth, and processing time bounded?
- Is the file quarantined before scanning or processing?

Magic bytes are only one signal, not complete proof. Files can contain polyglot payloads or spoofed types. Never rely on a single MIME check to allow potentially dangerous files.

### 6.3. Missing Content-Type

For endpoints with a body, explicitly specify whether a missing `Content-Type` is accepted. If an endpoint expects JSON, it is usually best to reject missing headers instead of guessing the body is JSON.

Some requests without bodies or using protocol-defined defaults may omit `Content-Type`. Policy must distinguish endpoints with required bodies, optional bodies, and bodyless requests.

### 6.4. Unsupported media types

If an endpoint does not support the submitted media type, return `415 Unsupported Media Type`. The response should indicate accepted formats at an appropriate level without leaking internal parsers or stack traces.

Do not try to parse XML as JSON or JSON as plain text just to "rescue" a request. Fallback parsers expand the attack surface and can create differing interpretations across components.

## 7. Distinguishing Content-Type, Accept, and Content-Encoding

These headers are frequently confused:

| Header | Direction and meaning | Example |
|---|---|---|
| `Content-Type` | Media type of the request or response body | `application/json` |
| `Accept` | Media type the client wants in the response | `application/json`, `application/problem+json` |
| `Content-Encoding` | Coding applied to the body representation | `gzip` |
| `Accept-Encoding` | Content codings the client can receive in the response | `gzip`, `br` |

### 7.1. Accept does not define the request body

A client sending `Accept: application/json` means the client prefers or accepts JSON in the response. It does not mean the request body is JSON. `Content-Type` describes the request body.

If the server cannot produce a representation matching `Accept`, it may return `406 Not Acceptable` per negotiation policy. If the request body uses an unsupported media type, the response is typically `415 Unsupported Media Type`.

### 7.2. Content negotiation must follow rules

When an endpoint supports multiple response media types, the server must process `Accept` and quality values (`q`) per grammar. Do not split the header by commas and pick the first item without handling wildcards, quality weights, and parameters.

If an API only supports JSON, explicitly document that responses are always JSON and define the policy for incompatible `Accept` headers. Whichever approach is chosen, behavior must be consistent across gateway and application.

### 7.3. Do not confuse Accept-Encoding with request Content-Encoding

`Accept-Encoding: gzip` generally indicates the client can receive gzip-compressed responses. `Content-Encoding: gzip` indicates the current request body is gzip-compressed. An endpoint may support response compression without supporting compressed request bodies.

Enable request decompression only when needed and with limits in place. Do not automatically decompress every coding a library or server happens to support.

## 8. Validating Content-Encoding and preventing decompression bombs

Content coding can save bandwidth, yet it also increases CPU and memory cost. A small compressed payload can decompress into huge data.

### 8.1. Allowlist codings

Endpoints should clearly specify supported codings, such as disallowing request compression or allowing only `gzip`. If another coding is received, reject per policy, typically with `415 Unsupported Media Type`.

Do not enable multiple compression algorithms merely because the framework supports them. Every additional decoder adds a complex input-processing surface to patch and test.

### 8.2. Bound both compressed and decompressed sizes

Set at least:

- Limit on incoming bytes before decompression.
- Limit on bytes after decompression.
- Limit on expansion ratio where appropriate.
- Limits on CPU time and read timeout.
- Limit on coding layers and decompression passes.
- Limit on decompression task concurrency.

Do not check only `Content-Length`, as requests may use streaming or other framing. Byte counters must track actual bytes flowing through the pipeline.

### 8.3. Streaming decompression

Avoid reading the entire compressed body into memory and decompressing into an unbounded byte array. Use a streaming parser and enforce an output byte limit. Once the threshold is exceeded, stop processing, close streams properly, and return an appropriate error.

Verify how the decoder handles trailing data, concatenated members, or malformed streams. Behavior must be consistent so one layer never ignores trailing bytes that another layer interprets.

### 8.4. Multi-layer compression

Do not allow arbitrary nested coding chains such as multiple layers of gzip/deflate if the API does not require them. If multiple codings are supported, specify decoding order and cap layer depth. Otherwise, reject requests whose coding list is outside the allowlist.

## 9. Charsets, UTF-8, and JSON

### 9.1. JSON uses UTF-8

JSON exchanged between systems under RFC 8259 must be UTF-8 encoded. For JSON over the network, sending a `charset` parameter is unnecessary; servers should process UTF-8 consistently.

If a client sends `Content-Type: application/json; charset=...` with a charset other than UTF-8, the endpoint may reject it per contract rather than silently decoding with an arbitrary charset. Never use the platform default charset, because results can differ between development machines and production.

### 9.2. Strict byte decoding

Do not use decoders that replace invalid bytes with replacement characters and continue processing sensitive data. For example, a UTF-8 decoder can be configured to report errors on invalid byte sequences.

For JSON data, the parser must receive strings decoded strictly under the allowed encoding. Malformed UTF-8 should be rejected with a client error rather than silently altering content.

### 9.3. BOM and byte order marks

A UTF-8 BOM is unnecessary in networked JSON. Define whether parsers accept a BOM and ensure every layer behaves identically. If the gateway strips the BOM while the backend keeps it, signatures, logging, or validation may observe different data.

An explicit policy can reject BOMs in JSON requests or accept them consistently with tested parsers; never let layers handle them inconsistently.

### 9.4. Charsets for other media types

Not all text media types follow the same rules. Some media types use a `charset` parameter; others define their own default encoding. Consult the contract and specification for each supported media type rather than applying a single blanket charset rule to every body.

If an API needs only JSON, restricting media types also reduces the number of parsers and encoding paths that must be hardened.

## 10. Unicode and canonicalization

Unicode allows the same visible content to be represented by different code point sequences. For example, a character can be encoded as a precomposed code point or a base character followed by combining marks.

This can affect:

- Comparing usernames or resource names.
- Allowlist/blocklist checks.
- Search and uniqueness constraints.
- Digital signatures or HMACs over content.
- File paths and object keys.
- Logging, auditing, and spoofing detection.

### 10.1. Normalize according to purpose

If business logic needs to compare user text strings for equivalence, Unicode normalization (often NFC) may be considered at a defined boundary. However, do not automatically normalize all data.

Do not arbitrarily normalize:

- API keys, tokens, or secrets.
- Signatures and signed payloads.
- Opaque identifiers issued by external systems.
- Byte sequences that protocols require preserving verbatim.
- Passwords, unless the authentication protocol and policy explicitly specify it.

The rule is to align where canonicalization occurs and where signatures are verified. If the signer signs raw bytes while the verifier normalizes before checking, verification no longer checks the same data.

### 10.2. Avoid double decoding

A URL-encoded value can be decoded multiple times across proxies, routers, and applications. For example, `%252e%252e` becomes `%2e%2e` after one decode, and `..` after another.

Clearly assign which layer decodes paths/queries. Do not re-decode values already parsed by the framework. Test double percent-encoding, encoded slashes, encoded NULs, and separators to prevent validation bypass or path traversal.

### 10.3. Identifiers should have clear grammars

For internal IDs, transaction codes, or slugs, define alphabet, length, and canonical rules. For example, parse UUIDs into UUID types rather than just checking strings that "look like UUIDs." For identifiers not requiring Unicode, ASCII allowlists typically reduce ambiguity.

For free-form display names, allow Unicode while bounding code point/byte lengths, handling control characters, and applying a consistent normalization policy. Do not rely on simple regexes to enforce complete Unicode security.

### 10.4. Confusables and bidirectional controls

Some Unicode characters resemble Latin letters or alter display order using bidirectional control characters. This can cause confusion in account names, domains, logs, and admin screens.

For sensitive identifiers, consider restricting accepted scripts or using an appropriate identifier profile. For free-form display text, Unicode may be preserved while escaping/controlling display in logs and admin UIs. Do not silently strip characters if doing so alters business meaning.

## 11. Validating security- and business-critical headers

### 11.1. Authorization

- Accept only published authentication schemes.
- Parse tokens per appropriate grammar.
- Reject multiple conflicting `Authorization` headers.
- Never log bearer tokens or API keys.
- Verify signatures, issuer, audience, expiration, and scopes in the authentication layer.
- Never trust a token merely because the header is present.

If the API supports multiple credential mechanisms, specify how to handle requests sending both `Authorization` and `X-API-Key`. Never let the gateway pick one credential while the backend picks the other.

### 11.2. Host and authority

`Host` in HTTP/1.1 and `:authority` in HTTP/2/3 affect routing and virtual hosting. Never use caller-supplied values to construct absolute URLs, password reset links, or redirects without checking against a host allowlist.

Configure a trusted host list at ingress/application. If a proxy translates protocols, ensure authority is handled consistently. Host header injection can affect caches, link generation, and internal routing.

### 11.3. Origin and Referer

`Origin` and `Referer` can support CORS/CSRF policies or auditing, but they are not proof of authentication. Never allow a request solely because `Origin` matches a trusted domain when the token/session is invalid.

CORS is a browser mechanism controlling whether JavaScript can read responses; it does not replace authorization and does not stop non-browser clients from calling the API.

### 11.4. Forwarded and X-Forwarded-*

Trust forwarding headers only from proxies included in the trust configuration. Never let public callers supply `X-Forwarded-Host`, `X-Forwarded-Proto`, or `X-Forwarded-For` that the application then uses to generate links, detect HTTPS, or make access decisions.

Proxies must strip caller-sent values and regenerate headers from observed connection metadata. The application must know precisely which proxies are trusted to provide this metadata.

### 11.5. Idempotency-Key and trace headers

`Idempotency-Key` should have a bounded length and alphabet, be scoped to the exact principal/tenant and operation, and have an appropriate retention window. Never use arbitrary keys as file paths or filenames.

`traceparent` and request IDs must be parsed per grammar, bounded in length, and never used as authorization identity. Caller-supplied trace context can aid correlation but is not proof of a trusted caller.

## 12. Multipart and file uploads

`multipart/form-data` uses boundaries to separate parts. Parsers must handle boundaries per grammar and enforce resource limits.

Recommended limits:

- Total request size.
- Maximum number of parts.
- Maximum size of each part.
- Header length within each part.
- Field name and filename sizes.
- Concurrent upload count.
- Upload and processing timeouts.
- Decompressed size if the file is an archive.

### 12.1. Filenames are untrusted data

Never use a client-supplied filename directly as a storage path. Filenames can contain path separators, unusual Unicode, control characters, or colliding names. Generate random internal storage names, store the original filename as sanitized metadata, and escape it when displayed.

Do not rely on filename extensions to choose parsers. Combine declared media type, file signatures, actual parsing, and file-type-appropriate scanning.

### 12.2. Nested archives and file bombs

If ZIP or other archive formats are allowed, limit:

- Total decompressed size.
- Entry count.
- Directory depth.
- Compression ratio.
- Per-entry size.
- Path traversal in entry names.
- Extraction and scanning timeouts.

Extract into an isolated directory, normalize paths, and verify destinations stay inside the permitted zone. Never allow archives to write outside the working directory via `../`, absolute paths, or symlinks.

### 12.3. File storage and asynchronous processing

Newly uploaded files should remain in quarantine/pending state until validation and scanning finish. Do not expose files via predictable URLs. Signed URLs need short lifetimes, object scoping, and appropriate permissions.

When handing a file off to worker processing, messages must reference internal object IDs and verified metadata; never place credentials on queues.

## 13. Mapping validation errors to HTTP status codes

Error responses must be stable and never reveal parser internals, stack traces, or sensitive content.

| Scenario | Common status | Notes |
|---|---|---|
| Malformed header or missing required field | `400 Bad Request` | Identify field/code safely |
| Header or request body exceeds limit | `431 Request Header Fields Too Large` or `413 Content Too Large` | Pick based on which part exceeded its limit |
| Unsupported media type | `415 Unsupported Media Type` | May describe accepted media types |
| Unsupported content coding | `415 Unsupported Media Type` | Do not attempt arbitrary decoders |
| Malformed byte sequence/JSON | `400 Bad Request` | Do not return stack traces |
| Syntactically valid request violating business rules | `422 Unprocessable Content` or `400` per contract | Keep semantics consistent |
| `Accept` has no matching representation | `406 Not Acceptable` | Applies content negotiation |
| Request exceeds rate limit | `429 Too Many Requests` | May include `Retry-After` |

Do not use one single status code for every error. Clients need to distinguish malformed format, unsupported media type, oversized payload, and rate limiting so they can respond properly.

### 13.1. Error body

A stable error structure can be used, for example:

```json
{
  "type": "about:blank",
  "title": "Unsupported Media Type",
  "status": 415,
  "code": "UNSUPPORTED_CONTENT_TYPE",
  "detail": "This endpoint accepts application/json.",
  "traceId": "trc-91a2"
}
```

Do not include raw headers, tokens, cookies, bodies, or exception messages in `detail`. For request smuggling or proxy-level framing errors, closing the connection before the application constructs an error body may be necessary to avoid continuing to process an ambiguous message.

## 14. Validation examples in Java and Spring

### 14.1. Media type allowlisting

Conceptual Spring example:

```java
@PostMapping(
    path = "/v1/orders",
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaType.APPLICATION_JSON_VALUE
)
public OrderResponse createOrder(
        @Valid @RequestBody CreateOrderRequest request
) {
    return orderService.create(request);
}
```

Declaring `consumes` helps Spring match handlers by media type. However, verify how your exact framework version handles missing `Content-Type`, media types with parameters, duplicate headers, and parser errors. Gateway and web server configurations must also enforce corresponding limits.

### 14.2. Strict JSON charset checking

For JSON, mandate UTF-8 in the contract and use parsers/decoders that fail on invalid byte sequences. Do not pick up the platform default charset or transcode across arbitrary charsets to force a request to parse.

Pseudo-code:

```java
CharsetDecoder decoder = StandardCharsets.UTF_8
        .newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

String json = decoder.decode(ByteBuffer.wrap(bodyBytes)).toString();
```

This snippet illustrates only the decoding step. In real applications, read bodies via streaming with byte limits, let the HTTP framework manage lifecycles, and avoid holding huge bodies in memory. The JSON parser must then enforce depth, element count, and string size limits.

### 14.3. Do not read forwarding headers blindly

Avoid writing:

```java
String clientIp = request.getHeader("X-Forwarded-For").split(",")[0];
```

This trusts a caller-spoofable header without verifying the proxy chain. Use the ingress/framework's trusted proxy configuration or a resolver that knows precisely which proxies are trusted and how to normalize the chain.

### 14.4. Enforcing limits at multiple layers

For example, a system can configure:

- Gateway: total headers, request target, body size, and timeouts.
- HTTP server: header count/size, request line, and framing limits.
- Middleware: content coding, media type, and identity header checks.
- Controller/parser: schema, JSON depth, and field limits.
- File service: multipart, file signatures, archive expansion, and scanning.
- Business service: tenant, object authorization, and business state checks.

Do not place all responsibility in the controller, as a request can consume resources or be parsed unsafely before the controller is ever reached.

## 15. Testing headers, content types, and encodings

Tests must cover valid requests, malformed inputs, parser differentials, and resource limits.

### 15.1. Header syntax and cardinality

- Missing required header.
- Unknown or endpoint-unsupported header.
- Header names in varied upper/lower case.
- Repeated header with identical values.
- Repeated header with conflicting values.
- Header value containing `CR`, `LF`, `NUL`, or control characters.
- Oversized total headers.
- Too many header fields.
- Oversized `Cookie` or `Authorization` headers.
- Headers with quoted parameters or comma lists parsed per grammar.

### 15.2. Content-Type and negotiation

- Valid `Content-Type`.
- Missing `Content-Type` on body-required endpoints.
- Wrong or unsupported media type.
- Media type with valid parameters.
- Unsupported charset.
- Multipart missing or invalid boundary.
- Incompatible `Accept` for response.
- `Accept` with wildcards and quality values.
- `Content-Type` declaring JSON when body is not JSON.
- File extension and MIME header mismatching file signature.

### 15.3. Content-Encoding and resource limits

- Supported coding and valid decompressed body.
- Unsupported coding.
- Truncated gzip stream or invalid checksum.
- Compressed body exceeding limit.
- Decompressed body exceeding limit.
- Abnormal expansion ratio.
- Multi-layer nested codings.
- Slow or CPU-intensive decompression.
- Interrupted streaming mid-transfer.
- Decoder errors not causing the application to continue parsing partial data.

### 15.4. Encoding and Unicode

- Valid UTF-8.
- Malformed UTF-8 or incomplete byte sequences.
- BOM handling per policy.
- Combining Unicode characters and NFC/NFD forms.
- Control characters and bidirectional controls.
- Double percent-encoding.
- Encoded slashes, NULs, and path separators.
- Confusable characters in identifiers.
- Signature verification against raw bytes, without out-of-protocol normalization.

### 15.5. Protocol differentials and request smuggling

Framing tests must run in controlled test environments across the real ingress/proxy/backend path:

- Duplicate or conflicting `Content-Length`.
- `Content-Length` combined with `Transfer-Encoding`.
- Malformed chunked bodies.
- Abnormal header whitespace/line endings.
- Invalid HTTP/2 pseudo-headers.
- Mismatched `Host` and `:authority`.
- Proxy downgrading HTTP/2 to HTTP/1.1.
- Keep-alive connection state after framing errors.

The objective is confirming all layers reject or normalize requests under the same rules. Do not test only the controller directly, because parser bugs often occur upstream of the application.

### 15.6. Testing against data leakage

- Tokens and API keys never appear in access logs.
- Sensitive headers never appear in exceptions or traces.
- Error bodies do not contain raw requests.
- Filenames are never used directly as paths.
- Rejected requests produce no business side effects.
- Oversized bodies or decompression bombs do not exhaust memory/CPU.

## 16. Logging, monitoring, and operations

Monitoring validation helps detect attacks and client misconfigurations. However, logs must avoid storing credentials and sensitive data.

Useful metrics:

- Rejected request count by error code and endpoint.
- Rate of malformed or critical duplicate headers.
- Count of requests with unsupported media types/codings.
- Compressed and decompressed byte volumes.
- Decompression ratios and decompression durations.
- UTF-8/JSON parser error counts.
- Rates of `400`, `413`, `415`, `431`, and `406`.
- Gateway/proxy framing error counts.
- Rejected uploads by file type and reason.
- p95/p99 parse, decode, and validate latencies.

### 16.1. Do not log raw headers or sensitive bodies

Never log full `Authorization`, `Cookie`, `X-API-Key`, session tokens, or request bodies with personal data. When investigation is needed, log header name, validation result, endpoint, trace ID, and a masked or pseudonymized identifier.

For IP addresses, follow retention and privacy policies. For metrics, avoid high-cardinality labels like user IDs, key IDs, or tenant IDs that can explode metric series.

### 16.2. Distinguishing client errors from infrastructure issues

A spike in `415`s may come from a client release sending the wrong `Content-Type`. A spike in `431`s may come from bloated cookies/sessions. A spike in malformed framing may indicate proxy misconfiguration or request smuggling probes.

Dashboards should correlate status codes, endpoints, client versions, gateway instances, and deployment timestamps. Alerts should distinguish errors spread across many clients from errors concentrated on one integration or one proxy.

### 16.3. Managing parser and gateway changes

Upgrading frameworks, proxies, compression libraries, or JSON parsers can change behavior on malformed inputs. Before rollout:

- Run contract and negative tests.
- Compare behavior between gateway and backend.
- Verify header/body limits remain compatible.
- Monitor logs and metrics after deployment.
- Keep the ability to roll back or disable unnecessary codings if issues emerge.

## 17. Common design mistakes

1. **Trusting every caller-sent header.** Identity or proxy headers can be spoofed.
2. **Comparing `Content-Type` with plain strings.** Parameters, casing, and grammar can be mishandled.
3. **Guessing media types from body or filename.** Fallback parsers widen the attack surface.
4. **Confusing `Accept` with `Content-Type`.** Server parses the wrong request format or returns unsuitable representations.
5. **Confusing `Transfer-Encoding` with `Content-Encoding`.** Framing and compression get handled at the wrong layer.
6. **Not bounding header size/count.** Attackers can exhaust memory and CPU before business logic runs.
7. **Accepting conflicting duplicate headers.** Proxy and backend may select different values.
8. **Writing custom HTTP parsers.** Grammar and normalization discrepancies create vulnerabilities.
9. **Not aligning proxy and backend.** Creates request smuggling risk.
10. **Unbounded decompression.** Small payloads can expand into huge data.
11. **Using platform default charsets.** Outcomes depend on the runtime environment.
12. **Replacing bad UTF-8 bytes with replacement characters.** Validation and signatures may see altered content.
13. **Decoding URLs multiple times.** Can bypass path validation or enable traversal.
14. **Normalizing every string.** Tokens, signatures, and opaque identifiers can be corrupted.
15. **Trusting MIME headers or filename extensions.** Actual file contents may be a different format.
16. **Using filenames directly as paths.** Risks path traversal and overwrites.
17. **Logging entire headers/bodies.** Credentials and sensitive data can leak.
18. **Testing only controllers.** Misses parser flaws in gateways, proxies, or HTTP servers.

## 18. Design and implementation checklist

Before releasing an endpoint, confirm:

- [ ] Contract specifies required, optional, repeatable, and internal headers.
- [ ] Limits exist for total header size, field count, and value length.
- [ ] Header names are handled case-insensitively per HTTP.
- [ ] Critical headers have explicit policies for repetition or conflicts.
- [ ] `CR`/`LF`, `NUL`, and invalid control characters are rejected.
- [ ] Proxies only pass verified forwarding headers.
- [ ] `Host`/`:authority` and routing are handled consistently.
- [ ] Gateway and backend have compatible framing behavior.
- [ ] Ambiguous or malformed request framing is rejected.
- [ ] `Content-Type` is parsed and checked against the endpoint allowlist.
- [ ] `Accept` is handled separately for response negotiation.
- [ ] `Content-Encoding` allows only supported codings.
- [ ] Limits cover compressed/decompressed bytes, ratios, CPU, and time.
- [ ] JSON is UTF-8 decoded under an explicit policy.
- [ ] Malformed encoding byte sequences are rejected, never silently replaced.
- [ ] Unicode normalization occurs only at defined boundaries.
- [ ] URLs are not decoded multiple times.
- [ ] Multipart boundaries, part counts, file sizes, and archive expansions are bounded.
- [ ] Filenames are never used directly as storage paths.
- [ ] Statuses `400`, `413`, `415`, `431`, `406`, and `429` are used consistently.
- [ ] Negative tests cover the full gateway/proxy/application path.
- [ ] Logs exclude tokens, API keys, cookies, or sensitive raw bodies.
- [ ] Metrics and alerts track malformed headers, parser errors, and decompression behavior.

## 19. Conclusion

Validating headers, content types, and encodings ensures the API interprets requests consistently before running business logic. Headers must be checked for syntax, count, size, repetition, and trust source. `Content-Type` must be parsed against endpoint-allowed media types; `Accept` and `Content-Encoding` must be handled in their respective roles. HTTP framing must be handled consistently by standard parsers/proxies to reduce request smuggling risk.

For text bodies, UTF-8 and Unicode require clear policies on decoding, malformed input, BOMs, normalization, and percent-encoding. For compressed or multipart payloads, bound both input bytes and downstream decompression/processing costs. Never rely on MIME headers or filenames to conclude content is safe.

A reliable pipeline sets limits across the gateway, HTTP server, and application; returns errors with stable semantics; tests both malformed inputs and parser differentials; and logs outcomes without exposing credentials. When executed consistently, protocol-layer validation reduces risk before data ever reaches authorization and business logic.
