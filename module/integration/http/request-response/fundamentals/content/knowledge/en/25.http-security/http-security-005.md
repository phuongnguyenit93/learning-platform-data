# Input Size Limits and Message Syntax Validation

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **HTTP message syntax** from **HTTP semantics** and application-defined **payload structure**.
2. Set separate limits for **request target/URI**, start-line, header count and size, body, decompressed content, multipart parts, JSON nesting depth, and data reception duration.
3. Explain **message framing** in HTTP/1.1: `Content-Length`, `Transfer-Encoding: chunked`, CRLF header termination, and the difference between payload bytes and Java string length.
4. Identify how inconsistent parsers between proxies and origins can lead to **HTTP request smuggling/desynchronization**; adopt policies rejecting ambiguous messages at the boundary.
5. Distinguish HTTP/1.1 from HTTP/2/HTTP/3 regarding headers, pseudo-headers, framing, flow control, and prohibited connection-specific fields.
6. Choose meaningful status codes: `400`, `408`, `413`, `414`, `415`, `422`, `431`, along with `411`, `417`, and `429`.
7. Combine checks for **`Content-Type`**, **`Content-Encoding`**, charsets, JSON schemas, multipart metadata, and URL percent encoding without confusing them with size limits.
8. Design resource-exhaustion limits: concurrency, slow clients, backpressure, upload quotas, temporary disk limits, and decompression expansion bounds.
9. Use Java examples and reverse proxy configurations to enforce checks consistently across **multiple layers**, without writing a raw-byte HTTP parser from scratch.
10. Build a test matrix covering valid requests, over-limit requests, framing errors, truncated payloads, parser differentials, and post-error retry scenarios.

This lesson belongs to the **HTTP Security** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module explains the HTTP request–response journey via URLs, methods, status codes, headers, bodies, protocol versions, and connections; practicing caching, redirects, content negotiation, and transport errors so client–server communication remains semantically accurate. This lesson focuses on **accepting, parsing, and bounding an HTTP message right at the trust boundary**.

> **Core Principle:** Every network input is untrusted until **syntax, length, boundary framing, encoding, and the application contract** are validated. Each limit should have clear units, be applied at the right layer, and be monitored; **never rely solely on a client-declared header**.

---

## 1. Why Are Size and Syntax Security Issues?

A simple API:

```http
POST /assignments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 29

{"title":"Bài tập tuần một"}
```

looks like it merely needs JSON deserialization and resource creation. Yet a server can encounter:

- Megabyte-long request targets.
- Tens of thousands of HTTP headers.
- Headers with control characters or invalid syntax.
- Bodies exceeding memory limits.
- Bodies whose declared `Content-Length` disagrees with actual content.
- Layers interpreting `Content-Length` and `Transfer-Encoding` differently.
- JSON nested thousands of levels deep.
- Huge JSON strings or numbers with millions of digits.
- File uploads containing thousands of multipart parts.
- Small compressed payloads expanding enormously.
- Clients trickling bytes ultra-slowly, tying up connections/workers.
- Syntactically valid bodies containing business-invalid data.

If a server reads the entire request into RAM before checking, it has **already consumed resources before rejecting**.

### Three Protection Goals

1. **Availability:** A single request must not consume unbounded CPU, memory, disk, threads, or connections.
2. **Interpretation integrity:** Proxies, gateways, and origins must agree on **where an HTTP request begins and ends**.
3. **Business correctness:** Applications process only data matching schema, encoding, authorization, and bounds.

## 2. Multi-Layer Model of a Message

```mermaid
flowchart TD
    A[Socket / TLS / QUIC] --> B[HTTP framing and parser]
    B --> C[HTTP method, URI, headers]
    C --> D[Body bytes and content coding]
    D --> E[Media-type parser: JSON / form / multipart]
    E --> F[Schema and application rules]
    F --> G[Authorization and business operation]
    B --> X[Framing and connection limits]
    C --> Y[URI / header / method limits]
    D --> Z[Encoded / decoded byte limits]
    E --> W[Depth / fields / files limits]
    F --> V[Value range / quota limits]
```

Validation at one layer **does not automatically substitute** for another layer.

For example:

- `Content-Length: 100` does not prove the body is valid JSON.
- Valid JSON does not prove the caller is authorized to create an order.
- Valid HTTPS does not prove headers/body are benign.
- `Content-Type: application/json` does not guarantee the body is actually JSON.
- A 1 MiB body limit does not stop a 5 MiB URI if no URI limit exists.

## 3. What Categories of Size Must Be Distinguished?

| Scope | Suggested Unit | Enforcement Example |
| --- | --- | --- |
| Request line / request target | Bytes/octets | Path/query max N bytes |
| Single header field | Bytes after representation/parsing as appropriate | Reject overly long values |
| Total header section | Bytes after header decompression when applicable | Prevent many fields exhausting RAM |
| Number of header fields | Count | Block thousands of tiny fields |
| Body on the wire | Bytes | Prevent unbounded uploads |
| Decompressed body | Bytes | Defend against gzip expansion |
| Decompression ratio | Ratio | Reduce compressed bomb risk |
| JSON depth | Nesting level | Limit nested arrays/objects |
| Property/array element count | Count | Avoid oversized collections |
| Single JSON string length | Characters or bytes, explicitly stated | Prevent giant strings |
| Multipart parts | Part count | Avoid thousands of metadata entries |
| File upload | Bytes/file, file count | Bound file size and file count |
| Header/body read time | Duration | Defend against slow clients |
| In-flight requests | Request/connection count | Admission/concurrency control |
| Total data per user/tenant | Quota over time | Prevent splitting to bypass per-request limits |

**All thresholds in this lesson are design examples**, not universal HTTP standard constants.

## 4. Per-Endpoint Size Policy Model

Do not pick one global `MAX_BODY_SIZE` to serve both login and video upload.

Illustrative example:

| Route | Method | Received Body Limit | Decompressed Limit | Additional Limits |
| --- | --- | ---: | ---: | --- |
| `/login` | POST | 16 KiB | 16 KiB | JSON depth ≤ 8 |
| `/profiles/me` | PATCH | 64 KiB | 64 KiB | Field count ≤ 40 |
| `/assignments` | POST | 256 KiB | 256 KiB | JSON depth ≤ 32 |
| `/attachments` | POST | 10 MiB | Per file contract | ≤ 5 files, ≤ 20 parts |
| `/health` | GET | No body accepted per contract | — | Few headers |
| `/search` | GET | No body accepted per contract | — | Bounded query params |

Values are illustrative only. In real design, base them on largest valid payloads, client needs, formats, overhead, bottlenecks, and threat models.

### Multi-Layer Defense

- **Edge:** reject oversized requests before wasting downstream capacity.
- **Gateway:** restrict per route/tenant, normalize routing.
- **Application:** enforce actual limits before parsers, schemas, and business logic.
- **Storage:** quotas, file limits, retention.
- **Observability:** avoid logging payloads or unbounded cardinality.

Layers may use different thresholds, provided they **do not conflict in a way that creates bypasses**.

## 5. HTTP/1.1 Syntax: Start-Line, Header Section, Body

An HTTP/1.1 request conceptually has the form:

```text
request-line CRLF
*(header-field CRLF)
CRLF
optional message body
```

Example:

```http
GET /lessons/42?lang=vi HTTP/1.1
Host: api.example.test
Accept: application/json

```

Lines in code blocks are rendered visually; on the HTTP/1.1 wire, the standard line terminator is the two-byte **CRLF** (`\r\n`).

### The Request Line Consists Of

```text
method SP request-target SP HTTP-version CRLF
```

Example:

```text
GET /lessons/42 HTTP/1.1
```

At the parser layer, delimiters must be determined precisely. **Never use `String.split(" ")` on raw TCP bytes** to parse HTTP in production.

### What Are a Standard Parser's Responsibilities?

- Read the start-line and headers per valid syntax/version.
- Determine message framing.
- Manage connection persistence.
- Prevent two concatenated requests from being misinterpreted.
- Enforce byte/time/resource limits.
- Hand parsed data to the application via the server API.

Applications **should not reimplement HTTP/1.1 parsers** using regexes or ad-hoc string manipulation.

## 6. Request Target Limits and `414 URI Too Long`

A request target can carry an extraordinarily long path and query:

```http
GET /search?q=...very-long-query... HTTP/1.1
Host: api.example.test

```

The appropriate status when the server rejects an overly long request target is:

```http
HTTP/1.1 414 URI Too Long
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"URI Too Long","status":414}
```

### Risks of Long URIs

- Exhausting buffers/heap at the gateway.
- Oversized log storage and tracing attributes.
- Unbounded cache key lengths.
- CPU-heavy regex or route matching.
- Large query parameter counts and slow parsing risk.
- URLs containing PII/secrets being replicated into logs.

### Distinguishing Statuses

- **`414`:** request target/URI too long.
- **`431`:** header fields too large.
- **`413`:** request content/body too large.
- **`400`:** syntactically invalid message.

Do not return `413` for everything "too long"; distinguish them for diagnostics and policy tuning.

## 7. Percent Encoding in Path/Query

A URL can contain percent-encoded bytes:

```text
/files/report%20november.pdf
/search?q=a%2Bb
```

When parsing, distinguish:

- The **encoded** value on the request target.
- The **decoded** value per URI rules.
- Unicode characters after charset decoding when applicable.
- The canonical form used for routing/authorization/cache keys.

### Cases Worth Testing

| Input | Risk |
| --- | --- |
| Malformed percent triplets | Different parsers may handle differently |
| Encoded slash `%2F` | Proxy/backend may segment paths differently |
| Encoded dot segments | Path normalization/traversal |
| Double encoding | Layer A decodes once, Layer B decodes again |
| Null/control characters | Parser/header/log bugs |
| Excessive query parameters | CPU/memory, hash/map collisions |
| Duplicate keys | Parsers pick first/last/all differently |
| Equivalent Unicode forms | Cache keys, authorization, uniqueness diverge |

### Useful Rule

**Do not decode arbitrarily multiple times.** Choose one canonicalization point, validate inputs after normalization, and ensure routing, authorization, caching, and application logic see the exact same resource identity.

### Incorrect Example

```text
Gateway authorizes once-decoded path.
Application decodes a second time and processes a different path.
```

Even with valid HTTP framing, **URI parser differentials** can still create security vulnerabilities.

## 8. Header Names Must Have Valid Syntax

HTTP header field names follow strict token syntax constraints. Arbitrary names containing spaces, embedded colons, or control characters cannot be accepted as valid field names.

Formally valid examples:

```http
Content-Type: application/json
X-Request-ID: req-123
```

Invalid examples:

```text
Bad Header: value
Foo:Bar: value     # improper parsing if treating the whole prefix as a name
```

### Why Does This Matter?

If a proxy and origin disagree on field name/value boundaries, they may reach different decisions:

- Gateway allows, backend interprets it as another header.
- A security header gets overwritten.
- Request routing changes meaning.
- HTTP message framing becomes inconsistent.

### Do Not Parse Headers from Raw Text Yourself

Use a maintained HTTP server stack with strict policy enforcement. Applications can inspect **field values and counts** after the parser validates syntax, without replacing the HTTP parser's grammar validation.

## 9. Header Values and Control Characters

Header values follow byte/character rules for the active HTTP version. Misplaced bytes like CR or LF can mislead parsers or loggers about field boundaries.

Input containing newlines:

```text
X-Display-Name: Alice\r\nInjected-Header: unexpected
```

must not be accepted as harmless data in an API generating headers.

### Consequences of Header Injection / Response Splitting

- Creating unintended headers.
- Altering response caching/cookies.
- Modifying `Location`.
- Corrupting log structure.
- Causing discrepancies between proxy and origin.

### Defenses

- Use library APIs to build headers; never concatenate raw HTTP strings.
- Validate input data against schema before emitting as response headers.
- Reject invalid CR/LF/control chars.
- Never copy untrusted `User-Agent`/`Referer` into output headers.
- Do not let one system "repair" malformed headers and forward them to another system that interprets them differently.

## 10. `obs-fold`: Legacy Header Line Folding

Certain historical HTTP syntax allowed header folding onto continuation lines starting with space/tab. In modern HTTP, this is **obsolete** and poses parser differential risks.

Legacy form not to emit:

```text
X-Example: value-one
 value-two
```

### Risks

- Proxy A unfolds into one value.
- Server B treats it as a new header or error.
- Security filter inspects only the first line.
- Request/header boundaries are parsed differently.

A modern sender **must not generate `obs-fold`** in normal fields. Recipients must handle per protocol rules; for requests, **rejection is a clear defensive option**, consistent across hops.

## 11. Limiting a Single Header and the Total Header Section

A request may carry one huge header:

```http
Cookie: session=<very-long-value>
```

or thousands of small headers:

```text
X-A: 1
X-B: 1
X-C: 1
...
```

Therefore **at least two limits** are needed:

1. Size of **a single field or line**, depending on parser/protocol.
2. Size of **the total header section**.

Adding a **header count** limit is also useful because many tiny fields incur per-entry processing overhead.

### Example Values

```text
maxHeaderFieldBytes = 8 KiB
maxHeaderSectionBytes = 32 KiB
maxHeaderCount = 100
```

These are policy examples, not mandated by HTTP standards.

### After Header Compression

In HTTP/2 or HTTP/3, header blocks can be compressed with HPACK/QPACK; **small wire size does not mean a small decoded header section**. Apply appropriate limits to the decoded representation.

## 12. `431 Request Header Fields Too Large`

When header fields exceed server capacity/policy, the server can return:

```http
HTTP/1.1 431 Request Header Fields Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Request headers exceed the allowed limit","status":431}
```

### Real-World Causes

- Uncontrolled browser cookie growth.
- Oversized JWT/session metadata in headers.
- Excessive tracing baggage entries.
- Custom headers carrying JSON blobs.
- Auth proxies appending too many headers.
- Clients sending excessive header fields.

### Should You Echo the Offending Name/Value?

You can state the **error category**; never echo raw `Cookie`/`Authorization`/baggage into responses or logs.

### Distinguishing `400` and `431`

- Malformed header syntax: `400` may be appropriate.
- Oversized headers: `431` clearly communicates the issue if the stack can still send a proper response.
- If a parser rejects before the application layer, the gateway may choose the response or close the connection per implementation; applications do not always control the error body.

## 13. `Content-Length`: Length in Bytes, Not Characters

In HTTP/1.1, `Content-Length` specifies the number of **octets** in the content body per framing semantics when validly used.

Example:

```http
POST /notes HTTP/1.1
Host: api.example.test
Content-Type: text/plain; charset=utf-8
Content-Length: 5

hello
```

Here 5 ASCII bytes correspond to 5 characters.

However, Vietnamese encoded in UTF-8 includes multi-byte characters. For example, `"ắ"` is **1 Unicode code point**, yet encodes to multiple octets in UTF-8. Computing `Content-Length` from Java's `String.length()` would be wrong.

### Rule

```java
byte[] body = text.getBytes(StandardCharsets.UTF_8);
int contentLength = body.length;
```

Java `String.length()` counts UTF-16 code units, **not HTTP body byte size**.

### Let the HTTP Client Manage the Header

With Java `HttpClient` and modern HTTP libraries, let `BodyPublisher`/the HTTP stack manage framing/`Content-Length` when possible. Manually overriding it can make servers under-read, over-read, or reject the request.

## 14. Invalid, Duplicate, or Conflicting `Content-Length`

A message might contain:

```text
Content-Length: abc
Content-Length: -1
Content-Length: 1.5
Content-Length: 99999999999999999999999999999
```

These are not valid non-negative decimal integers to be "guessed" arbitrarily.

### Duplicate Cases

```text
Content-Length: 10
Content-Length: 10
```

or a comma-separated list of identical values have specific handling rules in HTTP/1.1. Implementations may reject or normalize **consistent valid values** in specific cases.

However:

```text
Content-Length: 10
Content-Length: 12
```

is conflicting framing—never pick "whichever value you prefer" and proceed normally.

### Defensive Policy

- Never generate duplicate `Content-Length` in clients/proxies.
- Reject ambiguous/conflicting framing at the edge.
- Normalize once per protocol if the implementation chooses to support identical duplicates.
- Do not let proxies and origins follow different rules.
- Never forward raw malformed headers through a layer that "half-fixed" them.
- Track actual received bytes; never blindly trust a client-declared number.

## 15. `Transfer-Encoding: chunked` in HTTP/1.1

HTTP/1.1 provides the `chunked` transfer coding to stream content in chunks without knowing total length upfront.

Illustrative representation:

```http
POST /events HTTP/1.1
Host: api.example.test
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
0

```

In the actual byte stream, each chunk has a hexadecimal size, CRLF, chunk bytes, and CRLF; terminated by a zero-size chunk and any applicable trailers.

### Do Not Misunderstand Chunk Size

`5` above means **5 bytes** for that chunk. It is **not** `Content-Length: 5` for the entire request if the message has multiple chunks.

### Bounding Chunked Bodies

You cannot rely solely on comparing `Content-Length`, because the request lacks that header. The server must **count total decoded/received bytes** and abort when exceeding policy thresholds.

### Trailers

Chunked encoding permits trailer fields per HTTP rules. Parsers must validate trailers, field size/count, and prevent trailers from bypassing security policies or overriding critical boundary fields.

## 16. When `Transfer-Encoding` and `Content-Length` Appear Together

An HTTP/1.1 request having both:

```text
Transfer-Encoding: chunked
Content-Length: 123
```

is a **dangerous ambiguity** across multiple HTTP recipients.

Under HTTP/1.1 rules, transfer coding takes precedence in determining message body length; yet sending both can signal an intentional attempt at request smuggling. In particular, **never forward a request retaining both conflicting indicators**.

### Practical Policy at Security Boundaries

**Rejecting requests containing both `Transfer-Encoding` and `Content-Length`** is a strict and easily auditable defensive policy.

### Never Design This

```text
Gateway trusts Content-Length.
Origin trusts Transfer-Encoding.
```

If two components determine **different end-of-request boundaries**, an attacker can cause trailing bytes to be interpreted as the next request.

### What Else Is Needed Beyond This Rule?

- Up-to-date, standards-compliant HTTP parsers.
- Checks for duplicate/invalid framing.
- Valid proxy normalization avoiding parser differentials.
- Never reusing connections whose framing cannot be safely determined.
- Fault-injection tests across hops.

## 17. What Is HTTP Request Smuggling / Desynchronization?

This is a risk class where **a byte stream or sequence of requests is parsed differently by different HTTP components**, causing bytes to bleed across unintended request boundaries.

Conceptual model:

```mermaid
sequenceDiagram
    participant C as Untrusted Client
    participant G as Gateway
    participant O as Origin
    C->>G: HTTP bytes with ambiguous framing
    Note over G: Parser G picks boundary A
    G->>O: Forwards bytes
    Note over O: Parser O picks boundary B
    Note over G,O: A != B => connection desync
    O-->>G: Mismatched responses to requests
```

### Potential Consequences

- Attaching one user's request to another's.
- Bypassing filters reliant on routes/headers.
- Causing response mix-ups or cache poisoning.
- Creating unexpected requests at the backend.
- Information leakage when message boundaries collide.

### Prevention by Design

1. Reject ambiguous framing.
2. Never pass raw malformed HTTP through proxies.
3. Normalize and reconstruct message framing when forwarding.
4. Keep parsers/proxies/servers patched.
5. Test behavioral differences across HTTP/1.1, HTTP/2 downgrades, and gateways.
6. Close or avoid reusing connections with indeterminate framing state.
7. Emit telemetry by **error category**, without dumping secret requests.

This lesson focuses on **detection and defense**, not crafting exploitation payloads.

## 18. HTTP/1.1 Persistent Connections Make Framing Errors Worse

When multiple requests share a single TCP connection:

```text
[Request A bytes][Request B bytes][Request C bytes]
```

the server and proxy must agree on where **A ends** before B begins.

If A has an incorrect length or inconsistent framing:

- Leading bytes of B can be swallowed into A's body.
- Trailing bytes of A can be parsed as the start of B.
- Request-to-response mapping can desynchronize.

### Do Not Blindly Continue Reading After a Framing Error

If the parser cannot determine the request boundary:

- Reject the message per protocol.
- Avoid reusing the connection for subsequent requests once byte-stream state is uncertain.
- Do not try to "skip a few bytes" and continue, which can spread corruption.
- Follow protocol-appropriate stream/connection closure behavior.

**This is an HTTP framing issue**, unfixable by JSON schema checks alone.

## 19. Truncated Chunked Bodies or Invalid Chunk Sizes

A client may disconnect before sending all declared chunks or body bytes.

### Cases

- Malformed hex chunk size.
- Chunk longer than bytes actually received.
- Missing required CRLF.
- Missing terminating zero-size chunk.
- Malformed trailers.
- Premature connection close.
- Mid-body timeout.

### How to Handle

- Do not treat an incomplete body as a successful request.
- Do not trigger business side effects before required conditions are satisfied, unless streaming workflows have explicit transaction/recovery semantics.
- Clean up temporary buffers/files appropriately.
- Log error code and bytes received per policy, without dumping payloads.
- Distinguish network timeouts from application validation errors.

### With Streaming Uploads

A system can process chunks incrementally to save RAM. On failure, mark the upload **INCOMPLETE/ABORTED** and delete or reconcile written parts, never publishing an incomplete file.

## 20. How Does `Expect: 100-continue` Help?

A client can send headers first:

```http
POST /attachments HTTP/1.1
Host: api.example.test
Expect: 100-continue
Content-Length: 5000000
Content-Type: application/octet-stream

```

After inspecting headers, the server can decide to:

- Let body transmission proceed via a `100 Continue` informational response.
- Reject early based on auth, media type, or declared size.

Rejection response example:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Connection: close

{"title":"Upload limit exceeded","status":413}
```

### Avoid Misunderstandings

- `100 Continue` **does not prove** the body is valid or will be accepted.
- Not all clients wait; some send the body after a timeout or immediately per their own rules.
- If declared `Content-Length` is small while the actual stream exceeds limits, you must still count bytes.
- Proxies/gateways may have their own behaviors.
- Pre-body rejection saves resources, yet **does not replace streaming limits**.

### `417 Expectation Failed`

If the server cannot satisfy a received expectation per HTTP semantics, `417` may apply. Do not use `417` as the default status for every oversized body; `413` is clearer for content limits.

## 21. `413 Content Too Large` and Body Limits

When content exceeds limits:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Request content exceeds allowed size","status":413}
```

`413` was historically named **Payload Too Large** in some software/docs. The current HTTP semantics name is **Content Too Large**.

### Server May Know Early or While Reading

- **Known early:** valid `Content-Length` exceeds limit.
- **Known later:** chunked, HTTP/2/3 streaming, undeclared length, or actual size differing from expectation.
- **After decompression:** encoded content may be small while expanded output exceeds limits.

### Connection Impact

If unread body bytes remain, keeping the connection alive or returning a response requires special handling so framing isn't corrupted. The HTTP server stack/proxy should handle draining/closing properly. Do not simply return `413` from the application assuming the connection remains safe to reuse.

### When Does `Retry-After` Make Sense?

A server might return `Retry-After` with `413` if the condition is temporary. However, if the API has a **fixed size limit**, clients must not infinitely resend **the same oversized body**.

## 22. `411 Length Required` Is Not a Universal Rule

Status `411 Length Required` can occur when a server refuses a request because its contract requires a defined content length.

However:

- HTTP/1.1 supports valid transfer codings and chunked framing.
- HTTP/2/3 use stream-based framing mechanisms.
- An HTTP request lacking `Content-Length` **is not automatically malformed** in every context.
- Gateways and origins need clear contracts on which endpoints require upfront length.

### Avoid Mistakes

Do not force every HTTP request—including bodyless GETs—to carry `Content-Length` and label others as attacks. **HTTP standards distinguish length-determination methods from server-specific requirements.**

## 23. HTTP/2: Does Not Use Chunked Encoding Like HTTP/1.1

HTTP/2 represents requests as **frames/streams**, with HEADERS and DATA frames. There is no HTTP/1.1 chunked transfer coding for HTTP/2 bodies.

### Points to Verify

- Pseudo-headers start with `:`, e.g., `:method`, `:scheme`, `:authority`, `:path`.
- Pseudo-headers must follow protocol ordering/occurrence rules.
- Field names must be lowercase in HTTP/2.
- Connection-specific HTTP/1.1 header fields must not be arbitrarily transmitted.
- `Transfer-Encoding` is invalid as used in HTTP/1.1.
- The `TE` field in HTTP/2 has a very restricted scope, notably the value `trailers`.
- If `content-length` is present, its value must match actual content length per protocol rules.
- Ending a DATA stream does not mean the body is application-valid.

### Design Bug

```text
Receive HTTP/2
  -> skip validating pseudo-headers
  -> concatenate into raw HTTP/1.1 string with invalid headers
  -> origin interprets differently
```

This is an **HTTP/2 → HTTP/1.1 translation** risk. Proxies must construct valid, consistent HTTP/1.1 requests, never copying pseudo-headers as raw text.

## 24. HTTP/3 and QPACK: Limits Still Apply After Decoding

HTTP/3 runs on QUIC with appropriate framing/streams and QPACK header compression. The principles remain:

- Validate pseudo-headers and prohibited fields per HTTP/3.
- Limit header count and total decoded size.
- Limit received body bytes, even as DATA arrives over streams.
- Enforce flow control/admission controls at both transport and application layers.
- Never use HTTP/1.1 `Transfer-Encoding: chunked` inside HTTP/3 messages.
- Ensure protocol-compliant translation to HTTP/1.1 origins.
- Reject malformed messages instead of translating them into arbitrary representations.

### Compression Does Not Replace Sizing

A small QPACK header block on the wire can expand into a huge representation upon decoding or incur heavy processing costs. Configure memory/time limits, not just packet limits.

## 25. Checking `Content-Type` and Media Types

A request:

```http
POST /assignments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"title":"Assignment"}
```

The server should define **accepted media types** per endpoint.

### Examples

| Input | Issue | Potentially Appropriate Response |
| --- | --- | --- |
| `Content-Type: application/json`, valid JSON body | Valid if schema passes | 2xx per contract |
| `Content-Type: text/plain` on JSON-only endpoint | Unsupported media type | `415` |
| `Content-Type: application/json`, malformed JSON syntax | Unparseable payload | `400` |
| Syntactically valid JSON, missing required field | Schema/semantic invalid | `422` or `400` per contract |
| Compressed body with unsupported content coding | Cannot decode per policy | `415` may apply |
| No Content-Type yet has body to parse | Depends on endpoint contract | `415`/`400` or other rule |

### Do Not Trust the Header Alone

`Content-Type` is a client-declared label. The server must still actually parse and validate. Avoid trusting file extensions or MIME strings to permit arbitrary payloads.

## 26. `Content-Encoding` Differs from `Transfer-Encoding`

Two headers serving different functions:

| Header | Function |
| --- | --- |
| `Content-Type` | Representation media type (`application/json`, `image/png`...) |
| `Content-Encoding` | Content coding of the representation, e.g., `gzip` |
| `Transfer-Encoding` | HTTP/1.1 transfer/framing mechanism, e.g., `chunked` |
| `Accept-Encoding` | Client states preferred content codings for the **response** |

A request may be:

```http
POST /import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 512

...512 bytes of gzip content...
```

Here:

- `Content-Length` is the byte count of the **content-encoded** body in this HTTP message.
- The application must decode gzip before parsing JSON.
- The decompressed body can be much larger than 512 bytes.
- Never use `Accept-Encoding` as proof the server accepts a request coding; request content coding follows its own contract.

## 27. Compressed Bombs: Limits Before and After Decompression

Suppose a client sends:

```text
Compressed request body:     100 KiB
After decompression:         200 MiB
Parser materialization:      can be even larger
```

If the server only limits **compressed size**, a tiny wire request can exhaust massive memory/CPU upon decompression.

### Multiple Points Require Control

1. Maximum compressed bytes.
2. Maximum decompressed bytes.
3. Maximum expansion ratio per policy if appropriate.
4. Maximum decompression CPU/time.
5. Maximum JSON nesting/string/number/collection sizes after decompression.
6. Concurrency limiter for decompression tasks.
7. Storage/temp quotas.
8. Abort/cleanup when limits are exceeded.

### Do Not Rely on Ratio Alone

A 1 MiB → 2 MiB payload has a small ratio yet still overwhelms a 16 KiB login endpoint. A 1-byte → 50 KiB payload has a huge ratio yet small total size. Thus **absolute limits** remain the baseline; ratios are secondary.

### Avoid Parsing Everything Before Checking

```text
readAllBytes()
decompressAll()
deserializeAll()
if (size > limit) reject
```

is an anti-pattern, because resources are already exhausted before deciding.

## 28. Syntactically Valid JSON Is Not Necessarily Valid or Safe

Valid JSON can still apply heavy resource pressure:

```json
{
  "items": [
    {"name":"one"},
    {"name":"two"}
  ]
}
```

When an attacker scales element count, field count, strings, and depth massively, a parser can:

- Exhaust stack/memory.
- Allocate millions of objects.
- Burn CPU during validation/conversion.
- Trigger arithmetic overflow or gigantic `BigDecimal` allocations.
- Cause high-cardinality metrics/logs.
- Produce business-invalid data.

### Useful JSON Limits

```text
maxBodyBytes = 256 KiB
maxNestingDepth = 32
maxStringChars = 16 KiB
maxNumberChars = 128
maxItems = 1000
maxFieldsPerObject = 100
maxUniqueFields = per schema
```

Depending on the library, "string length" may measure UTF-16 code units, Unicode code points, or bytes. **Document units per implementation.**

## 29. Duplicate JSON Object Keys and Data Types

Example:

```json
{"role":"viewer","role":"admin"}
```

Some parsers take the first value, some take the last, or keep both. If a gateway inspects `viewer` while the app consumes `admin`, authorization can fail.

### Defenses

- Choose parsers/libraries with explicit duplicate-key policies.
- For sensitive inputs, consider rejecting duplicate keys.
- Validate schemas and data types.
- Never parse JSON with `split`/regex.
- Avoid carelessly converting numbers → floating point, losing precision on financial data.
- Prevent unknown fields from enabling unexpected mass assignment.
- Ensure gateway/application share a canonical representation after validation where needed.

### JSON Syntax Errors vs. Domain Errors

```text
{"quantity": }                -> syntax error
{"quantity": -1}              -> valid syntax, may violate business rules
{"quantity": "ten"}           -> valid syntax, wrong type
```

Error types can map to `400`/`422` per API contract; you do not have to force one status for every case.

## 30. JSON Unicode, UTF-8, and Control Characters

JSON over HTTP typically uses UTF-8 per media type/standard rules. Issues to check:

- Invalid UTF-8 byte sequences.
- Strings with invalid Unicode escapes.
- Improperly escaped control characters.
- Unicode normalization on usernames/resource IDs.
- Truncation mid-multibyte character.
- Visually identical strings with differing code points.

### Do Not Decode Using the Machine's Default Charset

```java
new String(bytes)
```

can depend on the default charset across different runtimes/configurations. For UTF-8 contract JSON, use a standards-compliant JSON parser or explicit charset when handling text.

### Distinguish

- **HTTP framing bytes:** determines how many octets of body were received.
- **Character decoding:** interprets octets into characters.
- **JSON parsing:** validates structure.
- **Business validation:** validates acceptable values.

Do not merge these steps or assume one check covers all.

## 31. Form URL-Encoded Payloads and Parameter Counts

A form request:

```http
POST /preferences HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded

theme=dark&lang=vi
```

Similar risks apply:

- Too many parameters.
- Repeated keys.
- Very long names/values.
- Invalid percent encoding.
- Inconsistent charsets.
- Parser discrepancies over `+` vs. spaces.
- Nested parameter conventions (`a[b]`) causing large structure allocations.
- Prototype pollution or mass assignment in unmanaged frameworks.

### Example Policy

```text
maxFormBytes = 64 KiB
maxParameters = 100
maxParameterNameLength = 128 chars
maxParameterValueLength = 4096 chars
duplicateKeyPolicy = REJECT_WHEN_NOT_ALLOWED
```

Do not rely solely on body-size limits: 100,000 tiny parameters can still overwhelm parsers.

## 32. Multipart/form-data and Part Counts

A file upload looks like:

```http
POST /attachments HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=EXAMPLE

--EXAMPLE
Content-Disposition: form-data; name="file"; filename="lesson.pdf"
Content-Type: application/pdf

...content...
--EXAMPLE--
```

### Separate Limits Needed

- Total body bytes.
- Part count.
- File part count.
- Per-file size.
- Per-part header size.
- Filename length.
- Total metadata bytes.
- Total temp disk bytes.
- File types/extensions/content sniffing per policy.
- Upload duration.
- Concurrent uploads per user/tenant.
- Total storage quota.

### Do Not Trust `filename`

Filenames are client-supplied input. They can contain paths, separators, or control characters. Never concatenate `filename` directly onto filesystem paths when saving files.

### Cleanup

When a request is truncated or exceeds limits:

- Close streams.
- Delete/reject temporary files per policy.
- Never publish incomplete resources.
- Record failed upload status.
- Do not infinitely retry failed uploads via retry middleware.

## 33. Streaming Uploads and Memory Usage

**Streaming** avoids holding entire uploads in RAM.

A pipeline:

```text
InputStream from HTTP parser
  -> bounded reader / bytes counter
  -> file type/content checks
  -> temporary storage with quota
  -> finalize atomically
```

### Why Is a Total Bytes Limit Still Needed?

Streaming only changes **how resources are consumed over time**; it does not make unbounded data safe. A client can stream terabytes unless the server bounds total bytes.

### Why Is a Temp Disk Quota Needed?

If 100 clients each upload 100 MiB, temporary data can reach ~10 GiB before finalization. Per-request limits do not protect aggregate capacity.

### Minimum Design

- Per-file/per-request limit.
- Per-user/tenant quota.
- Concurrent upload limit.
- Total temp storage budget.
- Cancellation/timeout.
- Atomic commit and cleanup.
- Scanning/quarantine if applicable.
- Idempotency or upload session ID for resumable uploads.

## 34. Slowloris and Slow Body: Time Is Also a Limit

A client can send:

```text
Header byte 1...
(waits a very long time)
Header byte 2...
(waits a very long time)
...
```

holding connections/workers without completing the HTTP message.

### Types of Limits

| Mechanism | Purpose |
| --- | --- |
| Header read timeout | Don't wait forever for headers |
| Body read timeout | Don't wait infinitely for body |
| Overall request deadline | Bound total request duration |
| Minimum effective data rate | Mitigate ultra-slow trickling clients |
| Idle timeout | Close inactive connections |
| Max concurrent connections | Prevent socket exhaustion |
| Max in-flight requests | Prevent worker exhaustion |
| Bounded buffering | Prevent memory exhaustion |
| Rate limiting / admission | Throttle request volume by source |

### Do Not Over-Tighten

Clients on slow mobile networks or uploading large files need different deadlines than 4 KiB JSON calls. Tune timeouts per endpoint, body size, and valid SLAs; avoid arbitrary thresholds that reject legitimate users.

## 35. Backpressure, Flow Control, and Queues

HTTP/2/3 have flow-control mechanisms at transport/stream layers; applications must still manage **consumption capacity**.

If downstream is slow:

- Do not read and buffer bodies unboundedly.
- Apply backpressure when supported by the framework.
- Bound concurrent streams/requests to capacity.
- Use bounded queues.
- Fail fast when over capacity.
- Cancel streaming sources after deadlines when appropriate.
- Never auto-retry requests causing overload.

### Concurrency × Size

If max body is 10 MiB and 500 concurrent requests are each buffered in full:

```text
500 × 10 MiB = 5000 MiB ≈ 4.88 GiB
```

Per-request limits alone do not control aggregate memory. Combine **streaming, concurrency limits, global budgets, and temp disk quotas**.

## 36. Status Codes for Input Validation

| Status | When to Use | Example |
| --- | --- | --- |
| `400 Bad Request` | Malformed message/request syntax or unparseable input | Malformed JSON, bad framing |
| `408 Request Timeout` | Server didn't receive complete request in time | Header/body too slow |
| `411 Length Required` | Server requires upfront length per contract and rejects missing length | Endpoint/server demands known length upfront |
| `413 Content Too Large` | Request content exceeds allowed size | 20 MiB upload, 10 MiB limit |
| `414 URI Too Long` | Request target/URI too long | Extremely long query |
| `415 Unsupported Media Type` | Unsupported media type or content coding | Sending XML to JSON-only endpoint |
| `417 Expectation Failed` | Cannot meet valid received expectation | Unsupported `Expect` header |
| `422 Unprocessable Content` | Valid syntax/media type, yet semantically unprocessable | Business field violates contract |
| `429 Too Many Requests` | Rate limiting/quota | Too many calls in a window |
| `431 Request Header Fields Too Large` | Header fields too large | 100 KiB cookie |
| `405 Method Not Allowed` | Known method unsupported on resource | PUT to GET-only route |
| `501 Not Implemented` | Server does not support requested functionality/method semantically | Unsupported method on server |

### Concise Error Example Without Leaking Input

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Content Too Large","status":413}
```

Never reflect raw URLs, tokens, bodies, or malformed framing headers in responses.

## 37. When the Parser Rejects Before the Application

An HTTP server stack can detect start-line, header, or framing errors **before invoking controllers/handlers**.

### Consequences

- Not every error passes through application `@ControllerAdvice` or exception mappers.
- Response codes/bodies may be generated by the reverse proxy/container.
- Severe errors may simply close the connection or reset the stream.
- Timing of the error determines whether a valid HTTP response can even be emitted.
- Inspect logs and metrics at edge/server containers as well.

### Mistake

```text
Controller has @RequestBody validation
=> already blocked every malformed HTTP request.
```

Controllers see requests **only after the HTTP parser accepts enough of the message**. Therefore limits must also live at connectors/reverse proxies, not just inside application code.

## 38. Choosing Limit Boundaries System-Wide

An illustrative policy:

```text
Edge:
  request-line/target limit
  header limit
  body bytes limit
  header/body timeouts
  connection/concurrency limits

Gateway:
  route-specific max body
  content coding restrictions
  auth/rate limits
  safe forwarding/normalization

Application:
  streaming max bytes
  JSON/multipart parser constraints
  schema/business validation
  per-tenant quotas

Storage:
  temp disk quotas
  max objects / retention
  atomic finalize / cleanup
```

### What If Layer Limits Differ?

Say edge allows 2 MiB and application allows 10 MiB: the app could handle 10 MiB directly, yet clients through the edge cannot. That may be an API contract bug or an intentional policy.

### Questions to Clarify

- Which entry points are public?
- Are there gateway bypass paths?
- Who owns emitting errors?
- Which limits are hard limits?
- Do specific endpoints need distinct sizes?
- Are parser versions consistent?
- Is HTTP/2 → HTTP/1.1 downgrade tested?

## 39. NGINX: Illustrative Reverse Proxy Configuration

NGINX example for an HTTPS API (not tested directly for production):

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /secure/certs/api-fullchain.pem;
    ssl_certificate_key /secure/keys/api-private-key.pem;

    # Limit request content/body at the edge.
    client_max_body_size 1m;

    # Limit header buffers; does not uniformly bound
    # all HTTP/2/3 headers the same way across all versions.
    large_client_header_buffers 4 8k;

    client_header_timeout 10s;
    client_body_timeout 15s;

    location /api/ {
        # Buffering incurs temp memory/disk cost;
        # requires appropriate quotas and storage config.
        proxy_request_buffering on;
        proxy_pass http://127.0.0.1:8080;
    }
}
```

### Careful Explanation

- `client_max_body_size` rejects large bodies at the proxy layer.
- `large_client_header_buffers` affects request-line/header reception in certain contexts; exact details depend on version/protocol.
- `client_header_timeout`/`client_body_timeout` have specific NGINX semantics; **they are not an overall deadline for the entire request**.
- `proxy_request_buffering on` buffers bodies before forwarding; account for temp disk and latency.
- `proxy_pass http://127.0.0.1:8080` illustrates loopback only; real networks require evaluating TLS/mTLS per threat model.
- Check documentation for your exact NGINX version and other deployment settings.

**Do not treat these few directives as complete protection against all HTTP request smuggling.** Keep NGINX and origin parsers updated, check protocol translation, and run end-to-end tests.

## 40. Java `HttpServer`: Bounded Body Reading Before Processing

Java 11+ example using `com.sun.net.httpserver.HttpServer`, **purely to illustrate a local endpoint**. This is not a full production HTTP server stack. Demonstrates:

- 64 KiB body limit.
- Checking `Content-Type` per endpoint.
- Early rejection if valid `Content-Length` exceeds limit.
- For unknown-length streams, counting actual bytes and aborting if exceeded.
- Avoiding `readAllBytes()` before checking.
- Never dumping bodies, queries, or tokens to logs.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Locale;

public final class BoundedJsonEndpoint {
    private static final int MAX_BYTES = 64 * 1024;

    static byte[] readBounded(InputStream stream, int limit)
            throws IOException, BodyTooLarge {
        ByteArrayOutputStream result =
            new ByteArrayOutputStream(Math.min(limit, 8192));
        byte[] buffer = new byte[8192];
        int total = 0;

        while (true) {
            // Read at most 1 byte past the limit;
            // detect overflow without buffering the entire body.
            int remainingWithSentinel = limit - total + 1;
            int n = stream.read(
                buffer, 0,
                Math.min(buffer.length, remainingWithSentinel));
            if (n == -1) break;
            if (n == 0) continue;

            total += n;
            if (total > limit) throw new BodyTooLarge();
            result.write(buffer, 0, n);
        }
        return result.toByteArray();
    }

    static class BodyTooLarge extends Exception {}

    static void send(HttpExchange exchange, int status, String json)
            throws IOException {
        byte[] payload = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
            "Content-Type", "application/problem+json; charset=utf-8");
        exchange.getResponseHeaders().set(
            "Cache-Control", "no-store");
        exchange.sendResponseHeaders(status, payload.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(payload);
        }
    }

    static void handle(HttpExchange exchange) throws IOException {
        int status = 400;
        String response = "{\"title\":\"Bad Request\",\"status\":400}";

        try {
            if (!"POST".equals(exchange.getRequestMethod())) {
                status = 405;
                exchange.getResponseHeaders()
                    .set("Allow", "POST");
                response = "{\"title\":\"Method Not Allowed\","
                    + "\"status\":405}";
                return;
            }

            String contentType = exchange.getRequestHeaders()
                .getFirst("Content-Type");
            // Simple example: bare JSON or
            // application/json; charset=utf-8 only.
            String normalized = contentType == null ? ""
                : contentType.toLowerCase(Locale.ROOT)
                    .replace(" ", "");
            if (!normalized.equals("application/json")
                    && !normalized.equals(
                        "application/json;charset=utf-8")) {
                status = 415;
                response = "{\"title\":\"Unsupported Media Type\","
                    + "\"status\":415}";
                return;
            }

            List<String> lengths = exchange.getRequestHeaders()
                .get("Content-Length");
            if (lengths != null && lengths.size() == 1) {
                try {
                    long length = Long.parseLong(lengths.get(0));
                    if (length < 0) {
                        status = 400;
                        return;
                    }
                    if (length > MAX_BYTES) {
                        status = 413;
                        response = "{\"title\":\"Content Too Large\","
                            + "\"status\":413}";
                        return;
                    }
                } catch (NumberFormatException ex) {
                    status = 400;
                    return;
                }
            }

            byte[] raw = readBounded(
                exchange.getRequestBody(), MAX_BYTES);

            // JSON parser + schema validation must follow next.
            // Java SE provides no built-in general JSON parser.
            // Never treat "raw.length <= MAX_BYTES"
            // as proof the JSON is valid or authorized.
            if (raw.length == 0) {
                status = 400;
                response = "{\"title\":\"Empty JSON body\","
                    + "\"status\":400}";
                return;
            }

            status = 202;
            response = "{\"status\":202,\"title\":\"Accepted for"
                + " demo validation\"}";
        } catch (BodyTooLarge ex) {
            status = 413;
            response = "{\"title\":\"Content Too Large\","
                + "\"status\":413}";
        } finally {
            // On early rejection, unread bytes may remain on the wire.
            // Demo closes exchange; production HTTP stacks must
            // handle draining/closing/stream resets per protocol.
            try {
                send(exchange, status, response);
            } finally {
                exchange.close();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0);
        server.createContext("/assignments", BoundedJsonEndpoint::handle);
        server.start();

        System.out.println("Local HTTP test endpoint on 127.0.0.1:8080");
    }
}
```

### Why Isn't This a Production Server?

1. `HttpServer` suits examples, not a hardened/observable production HTTP connector.
2. Code **does not** parse JSON or validate schemas: `202` here **only means the demo received bytes within limit**, not that a business operation succeeded.
3. `Content-Type` checking is intentionally simplified; production media-type parsers must handle parameters/quoted values properly.
4. The underlying HTTP parser owns framing and rejects malformed start-lines/headers; handlers don't see every raw framing error.
5. Body limits don't cover compressed decoding, JSON depth, total concurrency, or per-tenant quotas.
6. Rejecting early without consuming the full body requires the HTTP server implementation to manage connections properly so subsequent streams don't break.
7. Lacks authentication/authorization, TLS, and storage; **never expose this endpoint to the Internet**.
8. `202` merely illustrates flow; never use it to report a real job queued unless durably persisted.
9. Checking `Content-Length` in the app is a secondary check, **not a replacement** for server HTTP parser validation.
10. Test with chunked encoding and multiple requests per connection to verify server stack behavior.

## 41. Improving the Java Example: Accept JSON Only via a Bounded JSON Parser

In real applications, after reading bounded bytes, use a maintained JSON parser configured with structural limits.

### Conceptual Example with Jackson 2.15+ (External to Java SE)

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class BoundedJsonParser {
    private static final JsonFactory FACTORY =
        JsonFactory.builder()
            .streamReadConstraints(
                StreamReadConstraints.builder()
                    .maxNestingDepth(32)
                    .maxStringLength(16384)
                    .maxNumberLength(128)
                    .build())
            .build();

    private static final ObjectMapper MAPPER =
        new ObjectMapper(FACTORY);

    public static JsonNode parse(byte[] bytes) throws Exception {
        // bytes must already be bounded by max body bytes
        // prior to calling this method.
        return MAPPER.readTree(bytes);
    }
}
```

### Schema Validation Is Still Required

```text
document must be a JSON object
title: required string, 1..200 characters
courseId: required opaque identifier
items: array, maximum 100
unknown fields: reject unless explicitly allowed
duplicate keys: reject by configured policy
```

The Jackson snippet is **API illustration**; availability, duplicate-key behavior, and structural constraints depend on library version/configuration. Do not expect max depth/string/number to limit **array item counts or field counts** automatically; enforce those via schema/streaming.

### Do Not Re-Parse Bytes Multiple Times

If gateway and app use different parsers, strive to maintain **one canonical parse and validation** for business logic, avoiding reinterpreting raw payloads under conflicting rules.

## 42. Java Client: `BodyPublisher` and Actual Byte Size

Java `HttpClient` can send:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class SizedClientRequest {
    public static void main(String[] args) throws Exception {
        String json = "{\"title\":\"Lesson\"}";
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);

        if (bytes.length > 64 * 1024) {
            throw new IllegalArgumentException("Body too large");
        }

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.test/assignments"))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofByteArray(bytes))
            .build();

        HttpClient client = HttpClient.newHttpClient();

        // Demo builds request only; makes no network call.
        System.out.println("Prepared " + request.method()
            + " with " + bytes.length + " body bytes");
    }
}
```

### Notes

- Avoids using `String.length()` as the body byte count.
- `BodyPublishers.ofByteArray` holds a fixed copy in RAM; fine for small payloads, unsuitable for large uploads.
- Stream/file publishers must be bounded by actual file size/content reading.
- Client-side limits improve UX and save traffic, **never replacing server-side enforcement**.
- Bodies may differ across attempts if stream sources are non-replayable; retries require reviewing idempotency and streaming semantics.

## 43. Compressed Body Errors: Order of Checks Matters

A logical processing order:

```text
1. Parse valid HTTP message/framing.
2. Limit encoded content bytes.
3. Select content coding supported by endpoint.
4. Stream-decode with output byte limit.
5. Verify media type / charset.
6. Parse representation with depth/string/field/count limits.
7. Validate schema and business constraints.
8. Ensure authorization/quota checked at the right time.
9. Commit only after all safety conditions pass.
```

### Why Might Authorization Need to Happen Earlier Than Parsing?

In some workflows, right after safely parsing headers/cookies, the server can authenticate and reject unauthorized clients **before reading/uploading huge bodies**. Never trigger business side effects before inputs are complete and validated, unless a streaming workflow has explicit transactions.

### Do Not Blindly Decompress "Everything"

If an endpoint does not support gzip request content, return the proper error instead of guessing formats. Content codings may be declared in `Content-Encoding`; servers must apply consistent policy.

## 44. Criteria for Choosing Appropriate Limits

A design approach:

1. Measure valid request sizes across real routes and clients.
2. Pick acceptance thresholds with **reasonable headroom**.
3. Evaluate memory/CPU/disk/concurrency capacity across hops.
4. Set hard limits preventing unbounded allocation.
5. Set parser-specific limits matching data schemas.
6. Estimate worst-case concurrency/fan-out and response/error overhead.
7. Define consistent statuses and error bodies.
8. Test legitimate edge cases: Unicode, slow uploads, gzip, mobile.
9. Run load/fault-injection tests in authorized environments.
10. Monitor rejected request counts and UX/security impact.

### Do Not Grab "One Popular Number" for All Routes

A short email and a 1 GiB video have different semantics. Large uploads may need a **resumable upload protocol** or dedicated object-storage workflow, not raising the global gateway max body size.

## 45. Observability Without Replicating Malicious Data

When a request is rejected, record minimally:

| Telemetry Field | Reason |
| --- | --- |
| Route template | Know which endpoint failed |
| Protocol version | Distinguish HTTP/1.1 vs. HTTP/2/3 |
| Error category | `URI_TOO_LONG`, `HEADER_TOO_LARGE`... |
| HTTP status / stream reset | Observe parser decision |
| Size bucket | Avoid logging raw body/headers |
| Stage | Edge, gateway, app, parser |
| Safe request/trace ID | Correlation |
| Authenticated client tenant/class | Abuse analysis if authorized |
| Duration bucket | Spot slow clients |
| Bytes received before reject | Verify enforcement |
| Connection closure reason | Audit parser desync handling |

### Do Not Log Raw Requests

A malformed request may contain:

- Tokens and cookies.
- Control characters for log injection.
- URL queries with PII.
- Huge header values.
- Binary data.

Log **error codes and normalized sizes/metadata** instead of dumping raw bytes.

### Suggested Metrics

```text
http_rejected_requests_total{reason,route,protocol}
http_request_body_bytes_bucket{route}
http_header_limit_exceeded_total{route}
http_parser_framing_error_total{edge}
http_slow_body_timeout_total{route}
http_decompression_limit_exceeded_total{route}
http_upload_temp_disk_bytes
http_inflight_requests
```

Never use raw URLs/queries/user IDs as arbitrary metric labels due to cardinality and privacy risks.

## 46. Practicing with `curl`: Over-Threshold Request Bodies

Use only the test endpoint `http://127.0.0.1:8080/assignments` or an authorized environment.

### 46.1. Small Size-Valid Body

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  --data '{"title":"Demo"}' \
  http://127.0.0.1:8080/assignments
```

With the demo Java server from Section 40, this may return `202` since it only validates bytes and media type, **without parsing JSON or committing data**.

### 46.2. Wrong Content-Type

```bash
curl -i \
  -X POST \
  -H 'Content-Type: text/plain' \
  --data 'not JSON' \
  http://127.0.0.1:8080/assignments
```

Demo is expected to return `415`.

### 46.3. File Larger Than 64 KiB

Create a test file using an appropriate tool on your test machine, then:

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  --data-binary @oversized-test.json \
  http://127.0.0.1:8080/assignments
```

The demo endpoint is expected to reject with `413` if content exceeds 64 KiB. Never pass real customer data.

### 46.4. Do Not Manually Set Conflicting `Content-Length`

Do not use `curl -H 'Content-Length: ...'` to craft mismatched framing lengths against unauthorized systems. Test deep framing using **controlled fixtures/test harnesses** in owned environments with parser-aware tooling, never sending ambiguous bytes to production.

### 46.5. Distinguish TCP/TLS Errors from HTTP Responses

If a connection closes prior to a response or is rejected by the gateway parser, curl may print a **network error** instead of `400`/`413`. Record that as a distinct observation; never assume the handler ran.

## 47. Fault Injection: Testing Consistent Parser Security

A test matrix can probe every boundary:

### Scenario A — Ambiguous Framing in HTTP/1.1

- Send a malformed fixture through a test gateway.
- Gateway must reject or handle consistently per protocol, **never forwarding ambiguous messages**.
- Origin never sees an unexpected "second request."
- Connections are not reused when framing state is uncertain.
- Raw fixtures are not written to logs.

### Scenario B — Undeclared-Length Body Streams

- Use chunked or streaming per applicable protocol.
- Body exceeds limit as byte count grows.
- Do not rely solely on `Content-Length`.
- Ensure proper `413` or stream/connection termination and full cleanup.

### Scenario C — Header Compression and Translation

- HTTP/2/3 header section with large decoded size.
- Proxy rejects per post-decode budget.
- Do not use compressed wire bytes as the sole limit.
- Translation to HTTP/1.1 origin never creates prohibited/duplicate framing.

### Scenario D — Compressed Body with High Expansion

- Small compressed bytes, decompressed bytes exceed limit.
- Pipeline aborts early without materializing full output.
- No unvalidated data committed.

### Scenario E — Slow Uploads

- Multiple connections trickling bytes slowly in test environment.
- Server enforces timeouts/concurrency limits.
- A group of slow clients cannot starve all workers.
- Legitimate uploads within SLA still succeed.

**Never run fault injection against systems you are not authorized to test.**

## 48. 45-Case Test Matrix

| Case | Input or Configuration | Expected Result |
| --- | --- | --- |
| T1 | Normal GET | Parser accepts valid method/path |
| T2 | Request target exceeds limit | `414` or equivalent parser rejection |
| T3 | Invalid URI percent encoding | Rejected or handled per consistent policy |
| T4 | Encoded slash in protected route | Proxy/origin share identical interpretation |
| T5 | Duplicate query keys | Explicit policy, no parser differential |
| T6 | Malformed header name syntax | Rejected prior to handler |
| T7 | Header value with invalid CRLF | Rejected, no header injection |
| T8 | Obsolete line folding in request | Rejected/handled per protocol consistently |
| T9 | Single oversized header | `431` or appropriate parser rejection |
| T10 | Many tiny headers exceeding total | Rejected on budget overflow |
| T11 | Header count exceeds limit | Rejected |
| T12 | Valid `Content-Length` for UTF-8 | Reads exact octets |
| T13 | Negative `Content-Length` | Rejected |
| T14 | Non-numeric `Content-Length` | Rejected |
| T15 | Huge `Content-Length` integer overflow | Safely rejected |
| T16 | Multiple differing `Content-Length` values | Rejected as ambiguous framing |
| T17 | Both `Transfer-Encoding` and `Content-Length` | Rejected at security boundary |
| T18 | Valid chunked body | Total decoded transfer bytes counted |
| T19 | Invalid chunk size | Parser rejects |
| T20 | Incomplete chunked body | Content never committed as complete |
| T21 | `Content-Length` smaller than actual bytes | Trailing bytes never mistaken for valid request |
| T22 | `Content-Length` larger than actual bytes | Timeout/error; never committed |
| T23 | `Expect: 100-continue` with oversized declaration | Early rejection possible |
| T24 | Content body exceeds limit | `413` or proper stream termination |
| T25 | Chunked body exceeds limit | Enforced against actual bytes |
| T26 | HTTP/2 with `Transfer-Encoding` | Prohibited field rejected |
| T27 | Invalid HTTP/2 pseudo-header | Malformed message rejected |
| T28 | HTTP/2 uppercase field name | Rejected per protocol |
| T29 | HTTP/2 content-length mismatch | Malformed message rejected |
| T30 | HTTP/3 large QPACK decoded headers | Bounded after decoding |
| T31 | Malformed JSON | `400` |
| T32 | Syntactically valid JSON failing schema | `400`/`422` per contract |
| T33 | Excessive JSON depth | Bounded parser rejects |
| T34 | Oversized JSON string/number | Bounded parser rejects |
| T35 | Duplicate JSON keys | Policy prevents semantic ambiguity |
| T36 | Small gzip expanding past threshold | Blocked at uncompressed limit |
| T37 | Unsupported `Content-Encoding` | `415` or contract error |
| T38 | Unsupported `Content-Type` | `415` |
| T39 | Too many multipart parts | Rejected and cleaned up |
| T40 | File too large or too many files | Rejected and temp files cleaned up |
| T41 | Slow header/body | Timeouts/resource limits protect server |
| T42 | Many concurrent uploads | Admission/quotas prevent overload |
| T43 | Malformed body rejected before controller | Gateway/container emits telemetry |
| T44 | Handler rejects before reading full body | Unsafe connection not reused |
| T45 | Error request contains `Authorization`/PII | Logs/errors leak no raw values |

### Descriptive Assertions

```text
rejectsAmbiguousHttp11Framing()
neverForwardsConflictingLengthAndTransferCoding()
countsActualReceivedBodyBytes()
rejectsOversizedDecodedContent()
enforcesHeaderCountAndDecodedSectionSize()
rejectsMalformedHeaderControlCharacters()
doesNotCommitTruncatedUploads()
limitsJsonDepthStringsFieldsAndElements()
doesNotLogRawMalformedRequests()
doesNotReuseDesynchronizedConnections()
returnsConsistentErrorsAcrossGatewayAndOrigin()
```

These are **suggested test descriptions**, not a pre-built library API.

## 49. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Setting a `Content-Length` limit is enough." | Chunked/streaming may omit length; must count bytes |
| "`Content-Length` counts Java characters." | Counts content octets/bytes |
| "A small body means a small request." | URIs/headers can be massive |
| "A 1 MiB body limit stops all DoS." | Still have concurrency, depth, headers, CPU, time |
| "HTTP/2 also uses chunked like HTTP/1.1." | HTTP/2/3 use dedicated DATA frames/streams |
| "Small compressed headers decompress small." | HPACK/QPACK have expansion and CPU costs |
| "On differing Content-Lengths, just pick the first." | Conflicting framing must be rejected |
| "TE and CL together cause no trouble." | Parser differential/smuggling risk |
| "Gateway and origin can parse differently if both return 200." | Must agree on framing/identity |
| "Parser errors can be ignored and the connection reused." | Risks desynchronization |
| "Headers with CRLF are normal values." | Can cause injection/response splitting |
| "Parseable JSON means the app is safe." | Still need schema, auth, size, depth, business rules |
| "Valid JSON never has duplicate keys." | Syntax allows duplicates; parser semantics vary |
| "Only limiting compressed bytes is sufficient." | Decompressed output can be huge |
| "Streaming uploads need no limits." | Still consume disk/network/time |
| "Multipart filenames are trusted paths." | Client input; sanitize/generate server IDs |
| "HSTS/HTTPS blocks malformed payloads." | TLS protects transport, not HTTP validation |
| "`100 Continue` means the server accepted the file." | Only signals permission to keep sending body |
| "`413` is used for all size errors." | `400`/`414`/`415`/`431` have distinct meanings |
| "`422` means invalid JSON syntax." | `422` usually means syntactically understood yet semantically unprocessable |
| "`429` means request too large." | `429` is rate limiting |
| "Controller validation catches all HTTP errors." | Parsers can reject prior to handlers |
| "Loggers should print raw requests on parser errors." | Raw bytes may hold credentials/control chars |
| "Proxy header limits prevent JSON parser OOM." | Limits are needed at every layer |
| "Retrying after 413 shrinks the body." | Oversized bodies require fixing the request, not blind retries |
| "Regex-patching raw HTTP is faster than updating the server." | Custom raw HTTP parsing is high-risk |
| "A status code can always be returned on socket errors." | Connections/streams may simply close/reset |
| "One global limit fits every API." | File upload routes differ from tiny JSON routes |
| "Per-request limits alone suffice." | Total load = concurrency × per-request cost |
| "Request smuggling only happens with bad URLs." | Core flaw is message framing/parser differential |

## 50. Self-Check Questions and Exercises

**Question 1.** Why don't body limits replace request-target and header limits?

**Question 2.** Is `Content-Length` measured in bytes or Java characters?

**Question 3.** Why should `String.length()` not be used to compute UTF-8 `Content-Length`?

**Question 4.** Name three body/framing forms to handle when receiving HTTP/1.1.

**Question 5.** A request has both `Content-Length` and `Transfer-Encoding: chunked`. Why is it risky?

**Question 6.** How does request smuggling differ from a JSON validation error?

**Question 7.** Why must differing duplicate `Content-Length` values be rejected?

**Question 8.** Which data regions do `414`, `431`, and `413` target?

**Question 9.** How do `400` and `422` generally distinguish syntax from semantics?

**Question 10.** Besides MIME type, what else can `415` apply to?

**Question 11.** How do you limit the body of a chunked request lacking `Content-Length`?

**Question 12.** Does `Expect: 100-continue` guarantee the server accepted the entire upload?

**Question 13.** Does HTTP/2 use `Transfer-Encoding: chunked` like HTTP/1.1?

**Question 14.** Why is limiting compressed header bytes insufficient for HTTP/2/3?

**Question 15.** Why must HTTP/2 → HTTP/1.1 gateways/parsers exercise caution?

**Question 16.** An 80 KiB gzip body decompresses to 200 MiB: at which layers should the server impose limits?

**Question 17.** What data patterns in syntactically valid JSON can cause DoS?

**Question 18.** Why can duplicate JSON keys cause validation bypass between two parsers?

**Question 19.** Explain why UTF-8 decoding must happen after HTTP framing bytes.

**Question 20.** For multipart uploads, list at least six limits to enforce.

**Question 21.** Do streaming uploads eliminate the need for temp disk quotas and concurrency limits?

**Question 22.** How does Slowloris exhaust resources?

**Question 23.** If a client closes the connection halfway through a body, what should the server do with temporary data?

**Question 24.** If an API receives `Content-Type: text/plain` for a JSON-only endpoint, which response is usually right?

**Question 25.** If a server cannot safely determine message framing, should it reuse the connection?

**Question 26.** Why can't application handlers catch all malformed start-lines/headers?

**Question 27.** When logging rejected requests, which fields should be recorded while avoiding raw payloads?

**Question 28.** Edge limits bodies to 1 MiB while app allows 10 MiB: what happens to clients going through the edge?

**Question 29.** Should a `413` error against a fixed limit be immediately retried with the same body?

**Question 30.** Name five defensive layers so a single large request cannot exhaust a public JSON API's resources.

### Suggested Answers

1. URIs/headers can be huge even with a 0-byte body; they stress different parser resources.
2. **Octets/bytes**, not character counts.
3. Java `String.length()` counts UTF-16 code units, differing from UTF-8 byte counts.
4. Bodies determined by `Content-Length`, `chunked` transfer coding, and connection/message framing rules; requires knowing complete body state.
5. Different hops may parse length differently, causing request desynchronization; defensive policy rejects it.
6. Request smuggling occurs at HTTP message boundaries across parsers; JSON validation checks representation content after framing.
7. Because there is no consistent body length; never pick first/last arbitrarily.
8. `414` URI/request target; `431` headers; `413` content/body.
9. `400` typically for unparseable syntax; `422` when syntax/media type are understood yet content cannot be processed per contract.
10. Unsupported content codings such as gzip at the endpoint.
11. Count actual streamed bytes and abort on threshold overflow.
12. No; the server only permits sending the body and can still reject afterward.
13. No; HTTP/2 uses DATA frames and stream framing.
14. Because HPACK/QPACK can expand into much larger decompressed header sections.
15. Easy to introduce parser differentials if pseudo-headers/framing are translated improperly.
16. Limit compressed bytes, decompressed bytes, CPU/time, parser depth/collections, and concurrency.
17. Deeply nested objects/arrays, giant strings, excessive fields/elements, huge numbers.
18. Gateway may take the first value while the app takes the last, creating divergent meanings.
19. The HTTP parser must determine exact byte boundaries before interpreting charsets and text.
20. Total bytes, per-file bytes, part count, file count, header length, filename length, temp storage quota, timeouts.
21. No; streaming still consumes disk/CPU/connections and can run indefinitely without limits.
22. Holds connections open by trickling headers/bodies very slowly, tying up workers/sockets.
23. Mark incomplete, clean up/roll back or reconcile per upload contract; never commit partial resources.
24. `415 Unsupported Media Type`.
25. No; reject and close the stream or connection per protocol.
26. HTTP parsers/gateways reject before handing requests to the application.
27. Route template, error category/status, stage, size bucket, timing, safe request ID; never log tokens/bodies.
28. Clients through the edge can send ≤ 1 MiB, even though direct access to the app supports 10 MiB.
29. No; shrink the body or change workflow rather than retrying blindly.
30. For example: edge header/URI limits; streaming body byte limit; JSON depth/string/count limits; concurrency/timeouts; tenant quotas; log redaction.

## Key Takeaways

- **Input limits must be multi-dimensional:** URIs, headers, bodies, encoded/decoded bytes, JSON structure, multipart parts, time, and concurrency.
- **HTTP/1.1 framing is a security boundary.** `Content-Length` counts bytes; chunked uses its own transfer coding; never let hops interpret request boundaries differently.
- **Reject ambiguous framing** such as conflicting `Content-Length` values or `Transfer-Encoding` paired with `Content-Length` per defensive policy. Keep HTTP parsers/proxies updated and avoid raw forwarding.
- **HTTP/2/3 do not use HTTP/1.1 chunked framing**; validate pseudo-headers, prohibited fields, stream/data lengths, and header sections after HPACK/QPACK decompression.
- **`400` is request syntax error, `413` content too large, `414` URI too long, `431` headers too large, `415` unsupported media type/content coding**; pick codes matching the true cause.
- **Never trust `Content-Type` or `Content-Length` blindly**; measure actual bytes, parse the real format, and validate schemas.
- **`Content-Encoding` introduces two size layers**: compressed data and decompressed data. Bound both along with CPU/time.
- **Streaming does not replace hard limits**: uploads still need disk quotas, counts, concurrency caps, deadlines, and cleanup.
- **`100 Continue` is not a promise to accept the whole body**; the server can reject later even if headers initially looked acceptable.
- **Place limits across edge, gateway, parser, application, and storage**, and test consistency when translating HTTP/1.1 ↔ HTTP/2/3.
- **Never log raw malformed requests**; record normalized metadata only to prevent secret/PII exposure or log injection.
- **Never infinitely retry `413`/`414`/`431` requests** when payload sizes still exceed fixed limits.

When designing an HTTP endpoint, ask in sequence: **"Does the parser know for certain where the message ends? Are byte/time/concurrency limits enforced before large allocations? Are format and encoding properly checked? Are extreme payload structures blocked? Do proxy and application share the same interpretation?"** A system is only secure when every one of these questions has an implemented and tested answer.
