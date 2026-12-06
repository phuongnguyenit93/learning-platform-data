# Accept-Encoding and Selecting Content Compression

## Lesson Objectives

After this lesson, you will be able to:

1. Explain why HTTP needs **content coding** negotiation when sending the same representation with different compressions.
2. Distinguish `Accept-Encoding` in a request from `Content-Encoding` on the actual representation, as well as distinguish them from `Content-Type` and `Transfer-Encoding`.
3. Read `gzip`, `br`, `deflate`, `zstd`, `identity`, the wildcard `*`, and `q` weights; explain **missing header**, **empty header**, and **`q=0`** cases.
4. Analyze how the server selects compression based on client capabilities, available variants, size, CPU, and application policy.
5. Understand how clients decompress, how caches use `Vary: Accept-Encoding`, the meanings of `Content-Length` and `ETag`, and notable error cases.
6. Practice reading request–response pairs and testing compression options with `curl`.

This article belongs to the **Content Negotiation** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. In the HTTP request–response journey, URI and method identify the interaction with the resource; negotiation headers tell the server which representations the client is ready to receive; response status, headers, and body reveal what the server sent. Here, we focus on **how representation data is encoded/compressed** when client and server communicate.

## 1. Why Compress Responses?

Suppose an API returns a list of 1,000 lessons at `GET /lessons`. The JSON data may contain many repeated strings like the field names `id`, `title`, and `description`. Compressing data can reduce the number of bytes transmitted over the network, especially when responses are large and content has repetitive patterns.

The server has at least two options for the same logical data:

| Variant | Media type | Content coding | Data Transmitted Over Network |
| --- | --- | --- | --- |
| A | `application/json` | Uncompressed (`identity`) | Original JSON bytes |
| B | `application/json` | `gzip` | Gzip-compressed JSON bytes |

Both options carry the **same JSON data after decoding**, yet the transmitted bytes differ. The client must state **what it supports decoding**, and the server must announce **how it encoded the response**.

Compression is not always beneficial:

- Large text content, HTML, JSON, CSS, or JavaScript can often shrink significantly.
- JPEG, PNG, MP4, and much already-compressed data may shrink very little, or even grow when compressed further.
- Very small responses can spend more CPU, compressor initialization, or time than the bytes saved.
- Results depend on data, algorithm, compression level, software, and network conditions; there is no fixed size reduction ratio for every response.

Therefore, servers need a mechanism to **pick an appropriate delivery method** instead of assuming every client can receive every compression format.

## 2. Two Core Headers: `Accept-Encoding` and `Content-Encoding`

### `Accept-Encoding`: Receiver Indicates Capabilities and Preferences

Typically, the client sends this header in the **request**:

```http
GET /lessons HTTP/1.1
Host: learn.example.test
Accept: application/json
Accept-Encoding: br, gzip;q=0.8
```

How to read: the client declares `br` and `gzip` as acceptable content codings; `br` has default weight `q=1`, and `gzip` has `q=0.8`. The client can still accept an uncompressed response under the `identity` rule, unless explicitly excluded.

### `Content-Encoding`: Sender Describes How Data Was Encoded

If the server picks gzip, an illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[body is gzip bytes, not directly readable plain JSON]
```

The client will:

1. Read `Content-Encoding: gzip` to know how to decode.
2. Decompress the received bytes using gzip.
3. Use `Content-Type: application/json` to parse the resulting JSON data.

**`Accept-Encoding` describes what the receiver accepts. `Content-Encoding` describes what the sender actually used.** Do not assume the server compressed just because the client sent `Accept-Encoding: gzip`.

| Field | Meaning | Example |
| --- | --- | --- |
| `Accept-Encoding` | List of content codings accepted by the receiver, optionally with weights | `gzip, br;q=0.8` |
| `Content-Encoding` | One or more content codings applied to the representation | `gzip` |
| `Content-Type` | Media type of the representation data | `application/json` |
| `Content-Length` | Length of the **encoded body as transmitted**, if the field is validly sent | `Content-Length: 3240` |
| `Vary` | Request headers affecting variant selection and cache reuse conditions | `Vary: Accept-Encoding` |

Note: `Content-Encoding` is **representation** metadata and can appear in a **request with a body** if the client sends compressed data to the server. `Accept-Encoding` can also be sent by the server in a `415` error response to advertise which content codings the server accepts for a request body. These are additional uses; this lesson focuses on the common pattern: **request states capability, response announces compression**.

## 3. Common Content Codings

| Token | Meaning | Notes |
| --- | --- | --- |
| `gzip` | Gzip format compression | Widely supported across HTTP clients/servers |
| `br` | Brotli | Often used for web text content; support depends on client and server |
| `deflate` | zlib/deflate-based content coding per HTTP spec | Had historical implementation differences; check libraries |
| `zstd` | Zstandard | Supported in newer implementations; do not assume every system understands it |
| `identity` | No content coding used | Mainly used in `Accept-Encoding` to indicate the uncompressed option |
| `*` | Wildcard for codings not explicitly listed | Only meaningful in negotiation lists, not a compression algorithm name |

Not all of the algorithms above are supported across every browser, proxy, CDN, or HTTP library. Implementations should rely on a tested list suited to the environment.

**`Content-Encoding: gzip` does not change `Content-Type` to "gzip."** For instance, JSON still has `Content-Type: application/json`; after stripping the gzip layer, the body is JSON.

### When Multiple Content Coding Layers Exist

HTTP allows multiple content codings to be declared in **order of application**:

```http
Content-Encoding: gzip, br
```

This is a theoretical example: data was compressed with gzip **first**, then compressed again with Brotli. Upon receipt, the client must **decode in reverse order**: decode Brotli first, then gzip. Stacking multiple compression layers is usually unnecessary for common content; a server should only do so if the client truly supports it and the system has a specific reason.

Do not mix up this list of content codings with the **preference** list of `Accept-Encoding`: in `Content-Encoding`, order is the encoding layer order, not priority order.

## 4. Reading `q` Weights in `Accept-Encoding`

An example:

```http
Accept-Encoding: br;q=1.0, gzip;q=0.8, identity;q=0.3
```

The client indicates:

- `br`: accepted with highest weight (`q=1`).
- `gzip`: accepted at a lower level (`q=0.8`).
- `identity`: uncompressed is still accepted (`q=0.3`).

In HTTP, quality values range from `0` to `1`, with at most **three decimal digits**. An item without `;q=...` has a default weight of `1`.

| Value | Interpretation |
| --- | --- |
| `gzip` | Equivalent to `gzip;q=1` in weight |
| `gzip;q=0.7` | Allows gzip with priority `0.7` |
| `gzip;q=0` | Does not accept gzip |
| `br;q=1, gzip;q=0.5` | Prefers Brotli over gzip if both are available and other factors are equal |
| `gzip;q=1.5` | Invalid `q` value |
| `br;q=0.1234` | Non-standard syntax because it has more than three decimal digits |

**Weight is not probability.** `gzip;q=0.8` does not mean 80% of responses will be gzipped, or that gzip compresses to 80% of original size.

HTTP describes how to determine acceptable codings and relative priorities. The server can still weigh CPU time, body size, data type, application policy, and infrastructure configuration when selecting a coding. An entry with **`q=0`** must be treated as a rejected choice under the header's matching rules.

### Wildcard `*` and Unlisted Codings

```http
Accept-Encoding: gzip;q=1, *;q=0.4
```

The client prefers gzip, and declares weight `0.4` for other content codings not explicitly listed. If the server has another coding the client can actually handle, the wildcard allows choosing it under header semantics; in practice, applications should ensure a decoder is available before advertising an overly broad wildcard.

Another example:

```http
Accept-Encoding: gzip;q=0, *;q=0.5
```

Gzip **is excluded** even though the wildcard allows other codings. The explicitly listed `gzip;q=0` is not overridden by the wildcard.

The wildcard is used to negotiate unlisted codings. **`identity` has special default rules**, so read the next section separately.

## 5. `identity`: The Uncompressed Choice and Special Cases

`identity` represents applying no content coding. An uncompressed response usually **does not send `Content-Encoding`**; there is no need to write `Content-Encoding: identity` to describe plain JSON.

This is the most easily misread part of `Accept-Encoding`.

| Request Header | Rule to Remember |
| --- | --- |
| No `Accept-Encoding` | Under HTTP semantics, **any content coding** is considered acceptable; do not default to "only accepts uncompressed" |
| `Accept-Encoding:` with empty value | Client **does not want content coding** in the response |
| `Accept-Encoding: gzip` | Gzip is accepted; `identity` is normally still accepted |
| `Accept-Encoding: gzip;q=0` | Do not pick gzip; uncompressed representation is still accepted if not explicitly excluded |
| `Accept-Encoding: identity;q=0, gzip;q=1` | Client excludes uncompressed and accepts gzip |
| `Accept-Encoding: *;q=0` | Unlisted codings are excluded; `identity` is also excluded if there is no specific `identity` entry allowing it |
| `Accept-Encoding: *;q=0, identity;q=1` | Uncompressed is accepted; other content codings are excluded unless specifically allowed by another entry |

Under `identity` rules, uncompressed data is accepted by default **unless** explicitly excluded via `identity;q=0`, or via `*;q=0` when no separate `identity` item states another acceptance level.

### Missing Header Is Not the Same as Empty Header

The two requests below carry different meanings:

**Request A: no `Accept-Encoding` header**

```http
GET /lessons HTTP/1.1
Host: learn.example.test
```

The client imposes no content coding restriction via this header.

**Request B: `Accept-Encoding` header with an empty value**

```http
GET /lessons HTTP/1.1
Host: learn.example.test
Accept-Encoding:
```

The client states a desire to receive a body without content coding.

Distinguish between these two situations when building or analyzing requests in tools: some libraries auto-generate `Accept-Encoding`, some commands strip the header completely, and some commands send a genuinely empty field. Do not rely on configuration strings in code; inspect the **actual request**.

### Is Attempting to "Force Compression" Enough?

```http
Accept-Encoding: gzip;q=1, identity;q=0, *;q=0
```

The client only accepts gzip in this example. If the server can gzip-compress, it can return a gzip response; if the server has no acceptable representation, it can respond with `406 Not Acceptable`. However, using `identity;q=0` to force every response to be compressed is usually unnecessary; many applications leave `identity` as a safe fallback when compression has no benefit.

## 6. How Does the Server Select Compression?

There is no single algorithm forcing every server to always pick the coding with the highest `q` in all circumstances. An implementation flow may include:

1. **Identify the resource and representation format**: e.g., `GET /lessons` returns JSON.
2. **Inspect request `Accept-Encoding`** and identify client-accepted codings, `q=0` entries, and `identity`.
3. **Obtain the list of codings the server can perform**: e.g., gzip and Brotli, or only gzip.
4. **Evaluate compression effectiveness**: data type, response size, already-compressed content, CPU, latency, and streaming capability.
5. **Select a compatible representation**, which may be uncompressed if the client accepts it and compression is not worthwhile.
6. **Send metadata matching the body**: `Content-Encoding` if compressed, `Content-Type` for media type, `Vary` when dependent on `Accept-Encoding`, `Content-Length` if known and allowed to be sent.
7. **Verify the result on client and cache**: successful decoding, proper body parsing, no wrong variants served.

Example request:

```http
GET /lessons HTTP/1.1
Host: learn.example.test
Accept: application/json
Accept-Encoding: br;q=1, gzip;q=0.7, identity;q=0.5
```

The server is capable of serving Brotli and gzip. When the JSON content is large, choosing Brotli is reasonable:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding

[Brotli-compressed JSON body]
```

If the JSON is too small and the server judges compression cost exceeds benefit, it can choose **not to compress** since `identity;q=0.5` is still acceptable:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding

{"items":[{"id":1,"title":"HTTP"}]}
```

In this example, `Vary: Accept-Encoding` is still appropriate if the server could return a compressed variant when given a different header value. `Vary` describes the **variant selection criterion**, not proof that the current response is compressed.

### Comparing Implementation Choices

| Content | Compression Usually Makes Sense When | No Compression Usually Makes Sense When |
| --- | --- | --- |
| Large JSON/HTML | Lots of text, many repeated patterns | Little data, very small response |
| Images/video | Uncompressed data and suitable algorithm exist | JPEG/PNG/MP4 are already efficiently compressed |
| Slow network transmission | Byte savings matter | CPU/compression adds more latency than benefit |
| Streaming | Suitable stream compressor available | Low latency needed, frequent flushing adds overhead |
| Secret data | Risks evaluated and safely configured | Risk of leaking information via compressed response size |

A CDN or reverse proxy may perform compression on behalf of the application. In that case, look at the **final response reaching the client**, because intermediaries can add/remove `Content-Encoding`, alter the body, and adjust `Content-Length`, `ETag`, and `Vary`.

## 7. Journey of the Body: Encoding, Transmission, and Decoding

General flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /lessons + Accept-Encoding: gzip
    Note over S: Generate JSON representation
    Note over S: Apply gzip to representation bytes
    S-->>C: 200 + Content-Type: application/json + Content-Encoding: gzip
    Note over C: Decode gzip
    Note over C: Parse JSON after decompression
```

Suppose the original JSON is:

```json
{"id":42,"title":"Hành trình HTTP"}
```

The server applies gzip to **the bytes** of JSON; the result is binary bytes. You cannot use original JSON content as the response body while declaring `Content-Encoding: gzip`: the client will try to decompress it and fail.

Upon receipt, the client may go through two separate steps:

1. **Decode content coding** to obtain representation data (e.g., decode gzip).
2. **Decode media type** to obtain application structure (e.g., parse JSON into an object).

HTTP libraries often decompress automatically and may return the decoded body in the library's API. Therefore, do not decompress a second time if the library already handled it; check the library API and raw-level response when needed.

### Processing Order with Multiple Layers

For example, the server declares:

```http
Content-Type: application/json
Content-Encoding: gzip, br
```

Creation order:

```text
Original JSON -> gzip -> Brotli -> transmitted bytes
```

Receiving order:

```text
Received bytes -> decode Brotli -> decode gzip -> original JSON -> parse
```

Systems should not arbitrarily reorder `Content-Encoding`: metadata accurately reflects the exact encoding order applied.

## 8. Distinguishing `Content-Encoding`, `Transfer-Encoding`, and Header Compression

Look at one HTTP/1.1 example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

[chunks containing gzip-compressed representation bytes]
```

- `Content-Type: application/json`: data **after removing content coding** is JSON.
- `Content-Encoding: gzip`: representation data is gzip-compressed.
- `Transfer-Encoding: chunked` in HTTP/1.1: how the message is **framed and delimited** during transport; does not replace gzip.

An HTTP/1.1 client handles framing per `chunked`, then handles content coding (if not already done by the library). HTTP/2 and HTTP/3 use their own framing mechanisms and do not use HTTP/1.1 `chunked` in the same way. However, `Accept-Encoding` and `Content-Encoding` are still used to negotiate/describe **body** compression in these versions.

Do not confuse this with header compression in HTTP/2 (**HPACK**) and HTTP/3 (**QPACK**). HPACK/QPACK save bytes on **headers**, are not `Content-Encoding` values, and do not replace Brotli/gzip for bodies.

### What Does `Content-Length` Measure?

When a response has a compressed body and a valid `Content-Length`, this value counts the bytes of the **compressed representation data**, not the JSON/HTML byte count after decompression.

Hypothetical example: original JSON is 8,000 bytes, after gzip it is 2,700 bytes. The server can send:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 2700
Vary: Accept-Encoding

[2,700 gzip bytes]
```

Numbers are illustrative; actual size depends on content and compression configuration. When HTTP/1.1 uses `Transfer-Encoding: chunked`, `Content-Length` is not sent simultaneously to define framing. In HTTP/2 and HTTP/3, stream termination follows separate rules.

## 9. `Vary: Accept-Encoding`: Caches Must Recognize Variants

Suppose a cache stored a gzip response for client A:

```http
GET /lessons HTTP/1.1
Host: learn.example.test
Accept-Encoding: gzip
```

Server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Cache-Control: public, max-age=300
Vary: Accept-Encoding

[gzip body]
```

Client B calls the **same URI**, but does not accept gzip:

```http
GET /lessons HTTP/1.1
Host: learn.example.test
Accept-Encoding: identity
```

If the cache ignores `Accept-Encoding`, B could mistakenly receive the gzip body and fail to decode it. `Vary: Accept-Encoding` signals that the cache must examine the request header value when reusing a stored response.

```mermaid
sequenceDiagram
    participant A as Client A
    participant K as Cache
    participant S as Server
    participant B as Client B
    A->>K: GET /lessons; Accept-Encoding: gzip
    K->>S: No matching response yet
    S-->>K: Content-Encoding: gzip; Vary: Accept-Encoding
    K-->>A: Gzip response
    B->>K: GET /lessons; Accept-Encoding: identity
    Note over K: Gzip response does not match Vary
    K->>S: Fetch/receive matching variant
    S-->>K: Uncompressed; Vary: Accept-Encoding
    K-->>B: Uncompressed response
```

**`Vary` does not by itself permit storing responses**: caches also follow `Cache-Control`, status, method, and other HTTP caching rules. When a server selects variants based on `Accept-Encoding`, appropriate `Vary: Accept-Encoding` should be declared on both compressed and uncompressed responses; if one encoding is fixed regardless of headers, carefully consider the client compatibility contract.

### `ETag` of Compressed and Uncompressed Variants

Same logical content, yet original JSON and gzip bytes are **two representations with different bytes**. If the server issues a **strong ETag**, the same strong validator should not be used for two representations having different byte data.

Illustrative example:

```http
# Uncompressed variant
ETag: "lessons-v5-identity"

# Gzip variant
ETag: "lessons-v5-gzip"
```

A **weak validator** can be used in appropriate situations, e.g., `W/"lessons-v5"`, to express weak equivalence. Validator policy must stay consistent with conditional requests, caching, and range requests. `ETag` is not the primary mechanism to choose compression; it supports validating freshness and consistency of cached representations.

## 10. Characteristics of Related Errors

### 10.1. No Delivery Form Accepted by the Client

Suppose the client sends:

```http
GET /lessons HTTP/1.1
Host: learn.example.test
Accept-Encoding: br;q=1, identity;q=0, *;q=0
```

The client only allows Brotli. If the server cannot produce a Brotli response and the uncompressed choice is also excluded, no encoding satisfies these preferences. The server **can return `406 Not Acceptable`** to indicate no suitable response representation exists.

```http
HTTP/1.1 406 Not Acceptable
Content-Type: text/plain; charset=utf-8

No acceptable content coding is available.
```

Note that an example error body can be sent to explain why a representation could not be chosen; the API needs a clear error-handling policy. Not every `Accept-Encoding: br` request leads to `406`: because `identity` remains accepted by default if not excluded, the server can usually send uncompressed data.

### 10.2. Compressed Request Body Unsupported by the Server

`Content-Encoding` also describes the **body the client sends up**:

```http
POST /documents HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Content-Encoding: br
Accept: application/json

[Brotli-compressed JSON]
```

If the server does not support `br` for request bodies, it may return **`415 Unsupported Media Type`**. Status `415` can relate to the **request's media type or content coding**, depending on the cause. If the issue is coding, the server can send `Accept-Encoding` in the `415` response to hint which codings are supported for request bodies:

```http
HTTP/1.1 415 Unsupported Media Type
Accept-Encoding: gzip
Content-Type: text/plain; charset=utf-8

Unsupported request content coding.
```

This is another valid use of `Accept-Encoding`; **do not confuse** it with a response's `Content-Encoding: gzip`. In the illustrative error response, `Accept-Encoding: gzip` is the **request body** capability advertised by the server, while `Content-Type` describes the **error response body**.

### 10.3. Compression Declared Wrongly, Decompression Error

If a response has `Content-Encoding: gzip` yet the body is not valid gzip format, the client may hit decompression errors, fail to read the body, or treat the response as corrupted. This error differs from `406` or `415`: the server may have returned status `200`, yet **data and metadata mismatch**.

When debugging, check whether a CDN/proxy layer recompressed, decompressed and forgot to update headers, or whether byte truncation occurred in transit. Do not fix it by ignoring `Content-Encoding` if the actual data still requires decoding.

## 11. Some Performance and Security Decisions

Compression pays off when it reduces bytes substantially, but **total cost** must be measured:

| Factor | Technical Question |
| --- | --- |
| Size | Is the body large enough for compression to be worthwhile? |
| Data type | Is it already compressed; how repetitive is the text? |
| CPU | Do compression level and concurrent requests raise server load? |
| Latency | How does chunked/partial compression affect time-to-first-byte and streaming? |
| Cache/CDN | Can the CDN store/transform gzip, br, and identity variants consistently? |
| Decoding capability | Which codings do actual clients/proxies support? |
| Security | Is secret data being compressed together with content controlled by an untrusted party? |

Certain attacks based on **compressed response length** can leak information about secrets when secret data is compressed alongside attacker-controllable data. When an application responds with sensitive information, evaluate compression design, data isolation, and caching. This does not mean disabling compression for all data; apply configuration appropriate to the risk model.

In multi-tier applications, know precisely **which tier performs compression**. Compressing at both backend and proxy without coordination can cause double compression, wrong metadata, or wasted CPU.

## 12. Practice Reading Messages and Testing with `curl`

The following commands assume you have a server running at `http://localhost:8080` and endpoint `/lessons`. They are **test templates** and do not assert that an actual endpoint already exists.

### 12.1. Requesting gzip

```bash
curl -i --compressed \
  -H 'Accept-Encoding: gzip' \
  http://localhost:8080/lessons
```

`--compressed` instructs curl to handle content compressed with codings supported by the curl build. With `-H 'Accept-Encoding: gzip'`, the request explicitly states gzip. Depending on build and response, curl may **display the decompressed body** while the `Content-Encoding` header still describes the original content received on the wire.

### 12.2. Requesting Uncompressed

```bash
curl -i \
  -H 'Accept-Encoding: identity' \
  http://localhost:8080/lessons
```

A compliant server will not choose a coding excluded by the client. With `identity`, the expected result is an uncompressed body. Check whether the server respects the preference and whether `Content-Encoding` is absent.

### 12.3. Testing Weights and Wildcards

```bash
curl -i --compressed \
  -H 'Accept-Encoding: gzip;q=0.7, identity;q=0.3' \
  http://localhost:8080/lessons

curl -i \
  -H 'Accept-Encoding: gzip;q=0, *;q=0' \
  http://localhost:8080/lessons
```

The second command checks how the server handles a situation where the client has excluded codings. Behavior may be a negotiation error because `identity` is also excluded, depending on actual variants and policy. Avoid automatically assuming every server returns the same status.

### 12.4. Empty Header and Absent Header

Some versions of curl allow a trailing semicolon on a header name to **send an empty field**, unlike colon syntax used to remove a field:

```bash
# Send Accept-Encoding with an empty value
curl -i -H 'Accept-Encoding;' http://localhost:8080/lessons

# Remove Accept-Encoding header that curl or other configuration might add
curl -i -H 'Accept-Encoding:' http://localhost:8080/lessons
```

To compare accurately, use verbose mode (`-v`) or server logs to confirm which headers were sent. Some clients/intermediaries may normalize or alter headers before the request reaches the application.

### Test Table

| Scenario | Expectation to Observe |
| --- | --- |
| `Accept-Encoding: gzip` | If server picks gzip, `Content-Encoding: gzip` is present and body is decompressible |
| `Accept-Encoding: identity` | No other coding used when unaccepted; body readable without decompression |
| `Accept-Encoding: gzip;q=0` | Server does not pick gzip for that request |
| `Accept-Encoding: br;q=1, gzip;q=0.5` | Server picks among supported and compatible codings, possibly br/gzip/identity |
| Client excludes `identity` and all server codings | Test negotiation failure behavior, possibly `406` |
| Response has `Vary: Accept-Encoding` | Cache does not grab wrong variant when request header differs |
| Response has `Content-Length` | Length matches encoded body bytes on the wire |
| JSON with `Content-Encoding: gzip` | After decompression, JSON parser works properly |

**Debugging tip:** observe actual request, status, `Content-Type`, `Content-Encoding`, `Content-Length`, `Vary`, and body bytes simultaneously. When curl or a library auto-decompresses, clearly distinguish **bytes on the network** from the **processed body shown in the program**.

## 13. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Having `Accept-Encoding: gzip` forces the server to send gzip" | Client states gzip is accepted; `identity` usually remains valid unless excluded |
| "Missing `Accept-Encoding` means only uncompressed is accepted" | Under HTTP semantics, an absent header does not restrict coding |
| "Empty `Accept-Encoding:` is the same as no header" | Empty says client wants no content coding; absent states no restriction |
| "`q=0.5` means the server will pick it 50% of the time" | `q` is a preference weight, not a probability |
| "`gzip;q=0` is still allowed thanks to `*;q=1`" | The explicit entry excludes gzip; wildcard does not override it |
| "`Content-Type: application/json` means the wire body is always plain JSON" | The body may be gzip/br; decompress per `Content-Encoding` first |
| "`Content-Encoding` and `Transfer-Encoding` are the same" | One is representation coding, the other is message framing/transport |
| "HTTP/2/3 does not need content coding" | HTTP/2/3 framing does not replace body compression |
| "Uncompressed responses do not need `Vary`" | If the server picks variants by `Accept-Encoding`, uncompressed responses also need appropriate `Vary` |
| "Having `Vary` makes a response automatically cacheable" | Storability is still governed by `Cache-Control` and caching rules |
| "`Content-Length` of gzip is the decompressed JSON byte count" | It measures the encoded body when validly sent |
| "Turning off all compression is always safest" | Evaluate risk by data type and app design; avoid extreme conclusions |

## 14. Self-Check Questions

1. With `Accept-Encoding: gzip`, can a server return uncompressed data? State the condition.
2. How do `Accept-Encoding` and `Content-Encoding` differ in role?
3. Why is an empty `Accept-Encoding:` not equivalent to omitting the header?
4. Explain `identity` and the scenario `Accept-Encoding: gzip;q=1, identity;q=0, *;q=0`.
5. If a response has `Content-Type: application/json` and `Content-Encoding: gzip`, what must the client do before parsing JSON?
6. Why must a server compressing based on `Accept-Encoding` think about `Vary` on **uncompressed** responses?
7. What two duties do `Transfer-Encoding: chunked` in HTTP/1.1 and `Content-Encoding: gzip` serve?
8. Why might strong `ETag`s need to differ between gzip and identity variants?
9. Which scenario can return `406`? Which status can sending a request body with an unsupported coding return?
10. When a client library automatically decompresses, what operation must be avoided on the already-decoded body?

### Answer Hints

1. Yes, because `identity` is accepted by default unless explicitly excluded; the server also evaluates compression suitability.
2. `Accept-Encoding` is receiver capability and preference; `Content-Encoding` describes the coding actually applied to the representation.
3. An empty header declares not wanting content coding, whereas an absent header places no restriction through that field.
4. `identity` is uncompressed; in the example, the client excludes uncompressed and all codings other than gzip.
5. Decode gzip to obtain JSON bytes, then parse according to media type.
6. Caches must distinguish responses generated from requests with different `Accept-Encoding` values even when the current variant is uncompressed.
7. `chunked` defines HTTP/1.1 message transmission framing; gzip compresses representation bytes.
8. A strong validator must not claim two representation data sets with different bytes are the same strong representation.
9. `406` when no acceptable response encoding exists; `415` can occur when the server does not support the request body's content coding.
10. Avoid decompressing the same body again; check whether the library already processed it and whether metadata still reflects the original bytes.

## Key Takeaways

- **`Accept-Encoding`** tells the server which **content codings** the client can receive and in what priority.
- **`Content-Encoding`** indicates how the **actual body** was encoded; decode it before reading according to `Content-Type`.
- **`identity`** is the uncompressed case; **absent header**, **empty header**, **`q=0`**, and wildcards have distinct semantics.
- **Compression is a system choice** among compatible variants; pre-compressed data, small responses, CPU, and latency can make leaving it uncompressed more reasonable.
- When selection depends on `Accept-Encoding`, **`Vary: Accept-Encoding`** helps caches avoid returning the wrong variant; metadata such as `Content-Length` and `ETag` must also match the actual representation.
- Read **URI/method → request headers → server choice → status/response headers → body → cache** as one unified HTTP request–response journey.
