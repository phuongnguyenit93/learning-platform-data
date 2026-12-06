# Observing Actual Encoding, Compression, and Protocol Versions During Diagnostics

An API returns `200 OK` with `Content-Type: application/json`, yet a Java application fails to parse the JSON; cURL prints garbled characters while a browser renders the response normally. The server may have returned **gzip** while a client attempted to decode compressed bytes as UTF-8. Or a proxy may have attached the wrong `Content-Encoding`, the response may have truncated prematurely, the payload may be UTF-16 instead of UTF-8, or the path may speak HTTP/2 to a CDN and HTTP/1.1 to the origin. **Checking only status `200` or enabling HTTP/2 is not enough to locate the failure.**

Example of an HTTP/1.1 response *carrying a compressed representation*:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: private, max-age=30

<GZIP_COMPRESSED_OCTETS_NOT_READABLE_AS_TEXT>
```

Note: the angle-bracketed text is a **placeholder for compressed byte octets**, not a valid gzip body. When an application treats those bytes as plain text, the result looks like garbage. You must **decompress per `Content-Encoding` first, then decode bytes into characters and parse JSON**.

Another scenario:

```text
Client A: HTTP/2 over TLS to CDN.
CDN: HTTP/1.1 to upstream service.
Client B: HTTP/1.1 via another proxy to CDN.

Both clients call the same URL and receive 200 with JSON.
Concluding "the entire system uses HTTP/2" is wrong.
```

To diagnose accurately, ask **how the data was transformed** and **which protocol version was actually negotiated on each connection**.

This lesson **"Observing Actual Encoding, Compression, and Protocol Versions During Diagnostics"** belongs to the **Observability and Diagnostics** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module explains the HTTP request–response journey across **URL, method, status, headers, body, protocol version, and connection**, alongside **caching, redirects, content negotiation, and transport failures**. This lesson focuses on gathering evidence to distinguish character encoding, compression, framing, TLS, and protocol negotiation faults.

All `example.test` hostnames, request IDs, tokens, and logs are hypothetical data. When troubleshooting live systems, never share credentials, cookies, signed URLs, or bodies holding personal data.

> **Core rule:** Record the **actual received HTTP version, `Content-Type`/charset, `Content-Encoding`, `Content-Length`, received byte size, stream completion status, redirect/cache hops, and TLS termination points**. Only then decide whether to decode, decompress, or change configuration. A successful HTTP status never proves the body arrived and decoded cleanly.

## 1. Layers Commonly Confused Under the Label "Encoding"

In HTTP, *encoding* spans multiple non-equivalent operations. In Vietnamese technical speech especially, *"mã hóa"* can refer to both **encoding** and **encryption**, so name each layer precisely during analysis.

| Layer / concept | Question to answer | Examples | Observable signs |
|---|---|---|---|
| **Character encoding** | Which bytes represent which characters? | UTF-8, UTF-16 | `Content-Type`/charset, decoder errors, Unicode replacement character |
| **Content coding** | How was the representation compressed/transformed? | `gzip`, `br`, `zstd`, `identity` | `Content-Encoding`, `Accept-Encoding`, compressed vs decoded size |
| **Transfer framing** | How are HTTP message/body boundaries and streams delimited? | HTTP/1.1 `Content-Length` or chunked; HTTP/2 DATA frames | Framing errors, premature EOF, stream resets, content-length mismatch |
| **Transport encryption** | How is the network connection protected? | TLS for HTTPS, QUIC/TLS 1.3 for HTTP/3 | Certificate chain, SNI, ALPN, TLS handshake state |
| **Header compression** | How are header field sections encoded compactly on the wire? | HPACK (HTTP/2), QPACK (HTTP/3) | Protocol version, decoder/connection errors, header-size limits |
| **URL encoding** | How are URI characters percent-encoded? | `%20`, `%C3%A0` | Raw vs decoded path/query, routing/signature mismatch |
| **Serialization** | Which structured format encodes the data? | JSON, XML, CBOR, protobuf | `Content-Type`, schema/parser errors |

**Never equate:**

- UTF-8 **does not compress** JSON.
- Gzip **does not encrypt** data for security; anyone receiving the bytes who can decompress can read them.
- TLS **does not set `Content-Encoding`** or pick a character set.
- HPACK/QPACK **do not compress JSON response bodies**.
- Base64 **encodes binary as text**; it does not make data secret.
- `Transfer-Encoding: chunked` is not `Content-Encoding: gzip`.
- URL percent-encoding is neither sufficient escaping for every context nor encryption.

### 1.1. Diagram from Application Data to Wire

```mermaid
flowchart TD
    A["Object / Unicode string in application"] --> B["Serialize JSON/XML/..."]
    B --> C["Encode characters to bytes, e.g. UTF-8"]
    C --> D{"Content coding?"}
    D -->|gzip/br/zstd| E["Compress representation bytes"]
    D -->|identity| F["Keep bytes as-is"]
    E --> G["HTTP body/content + framing"]
    F --> G
    G --> H["HTTP/1.1 bytes or H2/H3 frames + header encoding"]
    H --> I["TLS or QUIC/TLS on applicable hop"]
    I --> J["Network connection"]
    J --> K["Client: reverse the applicable steps"]
```

This is a conceptual model. HTTP semantics define **representation data** and **message content**; an intermediary may change content coding or format if the contract permits. A browser or SDK may **auto-decompress** before app code touches the body, so "bytes in client code" are not always the compressed wire bytes.

### 1.2. Precise Naming Leads to the Right Tool

```text
Vietnamese characters turn into �:
    check charset/decoder/whether bytes were truncated.

Body starts with 1F 8B yet JSON parser fails:
    check gzip Content-Encoding/decompression.

HTTP/2 RST_STREAM:
    check stream/protocol, do not change charset randomly.

TLS certificate error:
    check TLS trust/hostname, do not change Accept-Encoding.

Content-Length mismatch:
    check framing/stream completion, not just JSON schema.

HTTP/1.1 even though client "requested h2":
    check ALPN/proxy/connection; do not infer from code config.
```

### 1.3. Two Distinct "Body Sizes" to Separate

An original JSON payload may be 150 KB in UTF-8 and 25 KB after gzip. On receipt:

- **Transferred/encoded bytes:** the compressed representation sent across the hop.
- **Decoded/decompressed bytes:** data after decompression, fed to the JSON parser.
- **Character count:** code points or UTF-16 units depending on runtime, **not equal to** UTF-8 byte count.
- **Protocol overhead:** HTTP headers/frames/TLS are not necessarily counted in body size.

`Content-Length`, when present, states **octets of message content on that HTTP hop**, typically **after content coding**, not character count or decompressed JSON bytes. A client's `size_download` metric depends on tool semantics; always specify whether compressed or decoded bytes are measured.

## 2. Decoding Order for a Response: Follow the Proper Sequence

For gzipped JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

<COMPRESSED_OCTETS>
```

Logical sequence:

1. **Receive a valid HTTP response at framing level:** status, headers, and full body stream/frames per protocol.
2. **Read `Content-Encoding`:** determine whether the representation uses `gzip`, `br`, `zstd`, etc.
3. **Decode content coding:** apply/reverse codings in strict reverse order.
4. **Read `Content-Type`:** identify representation media type, e.g., `application/json`.
5. **Select character encoding** per media type/contract, e.g., interoperable JSON uses UTF-8.
6. **Decode bytes to string/JSON parser input**, catching malformed byte sequences per policy.
7. **Parse JSON/schema**, and only then interpret the business payload.

Never feed raw gzip bytes into a UTF-8 parser, never use `Content-Length` as character length, and never assume `200` guarantees steps 3–7 succeeded.

### 2.1. "What the Header Says" Table

| Field / status | What it describes | What it does NOT tell you |
|---|---|---|
| `Content-Type: application/json` | Media type of the representation | Whether the body is valid JSON or arrived intact |
| `Content-Type: text/plain; charset=utf-8` | Text subtype and declared charset | Proof that the server actually encoded valid UTF-8 |
| `Content-Encoding: gzip` | Representation is content-coded with gzip | Whether TLS is active or JSON schema is valid |
| `Accept-Encoding: gzip, br` | Client accepts the listed codings | Which coding the server actually picked |
| `Content-Length: 2048` | Content length on that hop per HTTP semantics | Whether decompressed JSON is 2048 bytes |
| `Vary: Accept-Encoding` | Response selection depends on this request header | Whether caches isolate users/tenants properly |
| `Transfer-Encoding: chunked` | HTTP/1.1 hop-by-hop framing | Whether the response is gzipped |
| `HTTP/1.1 200 OK` | Final HTTP status at the observed hop | Whether HTTP/2 was used on another hop |
| `:status: 200` | HTTP/2 or HTTP/3 status pseudo-header | That no body-parsing error occurred |
| `Alt-Svc: h3=":443"` | Server advertises an alternative service | That the client actually used HTTP/3 |

### 2.2. Decompression Can Happen at Multiple Layers

```text
Origin:
  Content-Encoding: gzip
  response bytes compressed

CDN:
  may pass gzip through
  or transform/re-encode for other clients per policy

Browser:
  may auto-decompress before JavaScript calls response.text()/json()

Java SDK:
  depending on library and configuration, may or may not auto-decompress
```

Do not assume the client application receives raw gzip bytes solely from the header. Know **where the HTTP stack performs auto-decompression**; decompressing a second time throws errors like "not in gzip format."

### 2.3. An "Empty Body" Is Not Always an Error

`HEAD`, `204 No Content`, and `304 Not Modified` are defined **not to carry response content**. When diagnosing an empty body, check **method and status first** rather than assuming compression wiped the payload:

```http
HEAD /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 8192

```

`Content-Length` on a HEAD response can describe the corresponding GET representation size under HTTP semantics, yet **HEAD transmits zero body bytes**.

## 3. Character Encoding: UTF-8, Charsets, and Corrupted Vietnamese Text

### 3.1. Characters Are Not Octets

UTF-8 encodes Unicode scalar values as variable-length byte sequences. For example:

| String | Approximate visible characters | UTF-8 bytes |
|---|---:|---:|
| `ABC` | 3 | 3 |
| `Xin chào` | 8 | 9 |
| `à` (precomposed U+00E0) | 1 | 2 |
| `🙂` (U+1F642) | 1 | 4 |

*Note:* Unicode normalization can represent the same visual glyph with multiple code points. Java's `String.length()` counts UTF-16 code units, so a surrogate-pair emoji yields **2**, not 1, and differs from `getBytes(UTF_8).length`.

### 3.2. Why Character Count and `Content-Length` Differ

Example payload:

```text
Xin chào
```

The string has 8 typical visible characters yet **9 UTF-8 bytes** because `à` takes 2 bytes.

Java:

```java
import java.nio.charset.StandardCharsets;

String message = "Xin chào";
byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
System.out.println(message.length()); // 8 UTF-16 code units
System.out.println(bytes.length);      // 9 UTF-8 bytes
```

If a server writes `Content-Length: 8` and sends 9 bytes, framing breaks. HTTP frameworks normally compute byte lengths automatically; never use `String.length()` for `Content-Length`.

### 3.3. `Content-Type` and Charset

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Xin chào
```

`charset=utf-8` declares how to decode a text representation. However, the header can **misstate** the actual bytes, or a client bug may decode using another charset.

For `application/json`, modern JSON (RFC 8259) requires UTF-8 for interoperable JSON outside closed ecosystems. Some servers emit `application/json; charset=utf-8` explicitly, yet clients must not rely on arbitrary non-UTF-8 charsets for interoperable JSON over the Internet.

### 3.4. Signs of Mojibake

Vietnamese text turns into:

```text
Expected:  Xin chào
Displayed: Xin chÃ o
```

This often indicates **UTF-8 bytes decoded as Windows-1252/Latin-1**, not a JSON business logic bug. Check:

1. Which bytes were actually emitted at each hop (where observable).
2. `Content-Type` and declared charset.
3. How the SDK/browser auto-decodes text.
4. Repeated re-encoding/serialization in proxies, services, or databases.
5. Whether stored DB data is already corrupted vs. corrupted only at display time.

Never "fix" mojibake by repeatedly encoding and decoding until finding the first broken transformation.

### 3.5. Replacement Characters and Truncated Data

A UTF-8 decoder encountering invalid byte sequences can:

- **Throw/reject** in strict mode.
- **Substitute U+FFFD (�)** in lenient mode.

Causes include wrong encoding or a body truncated **mid-way through a multibyte sequence**. Gather **byte counts, stream completion, decoder policy, and `Content-Length`/`Content-Encoding`** rather than diagnosing from � alone.

### 3.6. BOM and JSON

A UTF-8 BOM is the byte sequence `EF BB BF`. Interoperable JSON generators **must not emit a BOM**; parsers may optionally ignore a BOM for compatibility (RFC 8259). Never switch charsets to UTF-16 merely from seeing a BOM from an untrusted source.

If a legacy system emits UTF-16/UTF-32 JSON when the receiver expects interoperable UTF-8 JSON, that is a **contract mismatch**. Diagnose via `Content-Type`, actual bytes, and parser errors; never hide it behind `Content-Encoding`.

### 3.7. Newlines, Normalization, and Signatures

Variants like `\n` vs CRLF, NFC vs NFD, and JSON/XML escaping alter **byte sequences** even when text looks identical. For HTTP message signatures, HMACs, or signed URLs, bytes must obey the canonicalization/serialization contract; signature failures do not always mean wrong credentials.

Distinguish during investigation:

```text
Logical value: "café"
Encoding: NFC vs decomposed NFD
Serialized JSON: whitespace/key order/escape differences
UTF-8 bytes: potentially different
Signature input: depends on canonicalization contract
```

Never log raw secrets, HMAC keys, or signed URLs; use test vectors and safe digests/fingerprints in a sandbox.

## 4. URL Percent-Encoding Is Neither Charset Nor Content Coding

A URI can carry percent-encoded octets:

```text
https://api.example.test/v1/search?q=Xin%20ch%C3%A0o
```

`%20` represents space; `%C3%A0` is the UTF-8 octets for `à`. An HTTP component parses the request target, percent-decodes, and interprets path/query per URI/framework rules. If layers decode inconsistently, requests hit wrong routes or cache keys.

### 4.1. Three Representations to Track

| Representation | Example | Evidence |
|---|---|---|
| User-entered logical value | `Xin chào` | Normalized per contract, free of secrets |
| Percent-encoded request-target | `?q=Xin%20ch%C3%A0o` | Raw URI shape, parameter names, sandbox encoding samples |
| Post-query-decoding value | `q = "Xin chào"` | Framework parser config, form/charset rules |

**Never** arbitrarily double-decode `%252F` into `/` when router, WAF, and origin disagree. Decoding inconsistencies risk routing bypasses, cache poisoning, and signature mismatches.

### 4.2. Form URL Encoding and Plus Signs

`application/x-www-form-urlencoded` has its own rules: spaces typically encode as `+`, while literal plus signs encode as `%2B`. In generic URI percent-encoding, `+` does not automatically mean space.

Form body example:

```http
POST /v1/search HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded

q=Xin+ch%C3%A0o
```

This request body is parsed per form media-type rules, **not** JSON or gzip. Sending form data to a JSON-only endpoint can yield `415 Unsupported Media Type` per contract.

### 4.3. URL Fragments Are Absent from HTTP Request-Targets

```text
https://app.example.test/callback#state=example
```

Fragments are client-side and **not sent in the HTTP request-target to the server**. Still, JavaScript and browser history can read fragments, so never treat them as secret storage. Never confuse `#fragment` with `?query` in access logs.

### 4.4. Logging URLs Can Leak Credentials

Avoid copying verbatim:

```text
https://api.example.test/files?signature=<SECRET>
https://app.example.test/callback?code=<AUTH_CODE>&state=<STATE>
https://api.example.test/orders?access_token=<TOKEN>
```

When writing incident records, keep only **scheme/host/port, route template, safe query parameter names, and request ID**. A percent-encoded URI can still leak credentials; `%xx` is not redaction.

## 5. Content Negotiation: `Accept-Encoding` and `Content-Encoding`

### 5.1. Who Proposes, Who Decides?

A client typically sends:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip, br

```

`Accept-Encoding` signals which **content codings** the client accepts. The server chooses an appropriate coding:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

<GZIP_COMPRESSED_OCTETS>
```

**Only the response `Content-Encoding` and actual server/SDK behavior tell you which coding was selected.** Never assume `Accept-Encoding: br` guarantees a Brotli body.

### 5.2. Common Content Codings

| Coding | Meaning | Tooling / symptom |
|---|---|---|
| `identity` | No coding transformation | Body is normal representation bytes |
| `gzip` | Gzip format with header/trailer/checksum | Gzip decoder; `1F 8B` is a common magic prefix |
| `br` | Brotli | Brotli decoder; do not assume a universal magic prefix |
| `deflate` | HTTP `deflate` coding per RFC | Matching decoder format; legacy systems may mismatch |
| `zstd` | Zstandard content coding where supported | Verify SDK/proxy/CDN support and decoder version |

Other codings exist; this table is non-exhaustive. Rely on registered tokens and confirmed support **on both sides**.

### 5.3. Quality Values (`q`)

```http
Accept-Encoding: gzip;q=1.0, br;q=0.8, identity;q=0.2
```

`q` values from 0 to 1 express **preference/acceptability**, not compression ratio. `q=0` marks a coding unacceptable under negotiation rules. `*` (wildcard) and `identity` have specific semantics; follow RFC 9110 instead of naive string matching.

Notes:

- Omitting `Accept-Encoding` does not mean "only gzip accepted."
- Servers are not forced to compress every response unnecessarily.
- Testing `Accept-Encoding: identity` in a sandbox helps inspect uncompressed responses, though servers enforce their own negotiation policies.
- If no coding matches and `identity` is rejected per semantics, the server may reply `406 Not Acceptable`.
- Real HTTP libraries/browsers may **inject `Accept-Encoding` automatically** even if app code omits it.

### 5.4. `Accept` and `Accept-Encoding` Are Orthogonal Axes

```http
Accept: application/json
Accept-Encoding: gzip
```

`Accept` negotiates **representation media type** (JSON, XML, etc.). `Accept-Encoding` negotiates **content coding** (gzip, br, etc.). Thus a response can be:

```http
Content-Type: application/json
Content-Encoding: gzip
```

meaning **gzipped JSON**, not "a gzip-media-type file." Conversely, a resource whose payload is literally a gzip archive (`Content-Type: application/gzip`) uses `Content-Type` for the file itself rather than HTTP `Content-Encoding`.

### 5.5. `Content-Encoding` Can Also Appear on Requests

A client may send a gzipped request body:

```http
POST /v1/import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip

<COMPRESSED_JSON_REQUEST_BODY>
```

The server must decode request content coding if supported by contract before parsing JSON. If the endpoint rejects that coding, it can return `415 Unsupported Media Type` per HTTP semantics.

**Never** assume a server automatically gunzips requests solely from `Content-Type: application/json`.

### 5.6. Layered Codings

```http
Content-Encoding: gzip, br
```

Means the representation was coded **in the listed order** (gzip first, then br), so decoding reverses it: **decode br first, then gzip**. While syntactically valid, **stacking compression is discouraged** for normal responses due to complexity, overhead, and bugs.

Middleware/SDKs lacking support for a coding in the list must fail clearly rather than feeding raw bytes into a JSON parser.

### 5.7. Gzip Offers Zero Confidentiality

```text
Original JSON: {"user":"alice","balance":...}
Content-Encoding: gzip
Transport: HTTP plaintext
```

Gzip shrinks the body **without hiding contents from network eavesdroppers**. Use HTTPS/TLS with strict certificate/hostname checks—and remember TLS still does not protect secrets in logs where TLS terminates.

### 5.8. Compression, Secrets, and Side Channels

When secret values and attacker-controlled input share a compressed response in certain contexts, response-length shifts can leak secrets via **compression side channels** (e.g., BREACH-class risks). Not every gzipped JSON API is exploitable, yet threat-model responses mixing CSRF tokens/secrets with reflected attacker input.

Mitigations include **disabling compression on secret-bearing responses**, separating attacker reflections from secrets, token randomization/masking, and app-level protections—never disable TLS just to "measure accurately."

### 5.9. Tiny Responses Are Often Left Uncompressed

A 150-byte response may grow or waste CPU if compressed. Servers/CDNs apply size thresholds, media-type allowlists, or skip already-compressed binary formats. Recording:

```text
request.Accept-Encoding: gzip, br
response.Content-Encoding: absent
response.Content-Type: application/json
```

is **not automatically a bug**. It merely shows no content coding was applied to that response; compare against matching resource/status/hop configurations.

## 6. Investigating Gzip, Brotli, and Post-Decompression Errors

### 6.1. Compression Symptom → Hypothesis → Evidence Matrix

| Symptom | Suspect layer | Distinguishing evidence |
|---|---|---|
| Body starts `1F 8B`, JSON parser fails | Raw gzip passed straight to parser | `Content-Encoding`, sandbox prefix bytes, SDK decompression config |
| `Content-Encoding: gzip`, decoder says invalid header | Wrong header, double-decode, or corrupted body | Encoded size, first bytes/magic in sandbox, proxy transforms |
| Gzip checksum/CRC error | Corrupted/truncated representation, bad upstream encode | Stream completion, compressed bytes, gzip trailer/CRC, upstream logs |
| Browser reads JSON, Java client fails | Different auto-decompression or `Accept-Encoding` | Actual request/response headers and SDK behavior |
| Only `br` fails | Brotli support, gateway transform, cache variant | `Accept-Encoding br`, `Content-Encoding br`, CDN variant, decoder support |
| `zstd` returned to unsupported client | Negotiation/server config mismatch | Actual `Accept-Encoding`, SDK decoder capabilities, response headers |
| Gzipped size larger than identity | Tiny/incompressible payload, threshold settings | Encoded bytes, decoded bytes, compression config |
| `200` headers then EOF inside gzip body | Transport/stream truncation | Bytes received, `Content-Length`, resets/closes, upstream flush |
| Pre-compressed asset compressed again | Double compression | `Content-Encoding` chain, per-layer bytes, intermediary pipeline |
| Same URL, cache serves wrong coding to client | Cache selection/`Vary` | Cache key, `Vary`, request `Accept-Encoding`, hit/miss, response coding |

### 6.2. Gzip Has Metadata, Yet Do Not Rely Solely on Magic Bytes

Gzip typically starts with `1F 8B`; decoders also validate headers, compressed blocks, and trailers/CRCs. Checking only the first two bytes **proves neither** stream validity nor that HTTP semantics require decompression without matching headers/contract.

Normal payloads can occasionally start with uncommon bytes; magic-byte checks **support hypotheses** rather than replacing `Content-Encoding` and real decoders.

### 6.3. Double Compression and Double Decompression

Scenario:

```text
Origin: gzip(JSON), Content-Encoding: gzip
Gateway: gzips again without updating Content-Encoding
Client: gunzips one layer, leaving gzip bytes -> JSON parser fails
```

Or:

```text
HTTP library: auto-decompresses gzip
App code: wraps responseBytes in GZIPInputStream again
=> "Not in GZIP format"
```

**Evidence:** raw wire representation where permitted, app-visible body size/prefix, per-hop `Content-Encoding`, gateway compression config, and SDK auto-decompression settings. Never reorder decoders blindly without knowing which layer owns which bytes.

### 6.4. Decompression Bombs and Size Limits

A tiny compressed payload can expand to gigabytes. Both servers receiving compressed requests and clients reading compressed responses should:

- Cap **compressed bytes** and **decoded bytes** per policy.
- Enforce time, CPU, and memory budgets.
- Limit expansion ratios/nesting where needed without relying solely on ratio checks.
- Cap JSON depth and field counts.
- Abort/clean up streams cleanly upon exceeding limits.
- Never dump bodies on decoder errors.

A small `Content-Length` **never guarantees a small decoded body**. Streaming/chunked messages may lack `Content-Length` altogether; count actual bytes at every stage.

### 6.5. Partial Responses Are Not Pure Gzip Errors

```text
Status 200
Content-Encoding gzip
Encoded bytes expected 30 KiB
Client receives 9 KiB then HTTP/2 RST_STREAM
Decoder reports premature end of stream
```

The decoder error is a **client-side symptom**; root cause lies in the HTTP/2 stream reset, gateway timeout, or origin publisher—not gzip selection. Always pair **decoder exceptions with response completion state**.

### 6.6. MIME Types and File Extensions Are Inconclusive

A downloaded `.json.gz` file might have:

- `Content-Type: application/gzip` and **no** `Content-Encoding`: the gzip bytes are the file itself.
- Or `Content-Type: application/json`, `Content-Encoding: gzip`: a JSON representation coded for transport that the HTTP stack may auto-decompress.

Clarify whether you intend to save raw wire bytes or decoded JSON; never pick `.gz` filenames from a single header and wonder why tools fail to open them.

## 7. `Content-Length`, `Transfer-Encoding`, and Body Framing: Compression Does Not Define Message Boundaries

### 7.1. `Content-Length` Counts Bytes, Not Characters

HTTP/1.1 example with a 13-byte ASCII body:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 13

Hello, world!
```

UTF-8 `Xin chào` is **9 bytes**, not `String.length() = 8`. When gzipped, `Content-Length` (when sent and valid) must match the **gzipped content length on that HTTP hop**.

Depending on HTTP version and framing, `Content-Length` may be omitted; absence alone does not indicate an error.

### 7.2. Content Coding, Framing, and Transport Are Three Distinct Layers

```text
JSON object
    -> UTF-8 representation bytes
    -> gzip content coding (if chosen)
    -> HTTP/1.1 message body framed by length/chunked/close
       or HTTP/2 DATA frames + stream completion
       or HTTP/3 DATA frames + QUIC stream completion
    -> TLS/QUIC protection per connection
```

When an intermediary transforms representation data (e.g., decompressing and re-encoding), it must update **framing/content metadata**—never preserve an old `Content-Length` after byte length changed.

### 7.3. HTTP/1.1: `Content-Length`, Chunked, Close-Delimited

A response may use:

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
0

```

This is a **textual illustration**; real wire framing requires exact CRLFs per chunk grammar. Chunk size `5` is the hex byte count of `hello`, and `0` ends the chunked body. **`chunked` is HTTP/1.1 transfer coding**, not response compression.

Responses can also be close-delimited under HTTP semantics; on abrupt disconnects, clients struggle to tell "complete body" from "truncated" when relying solely on connection close. Explicit `Content-Length` or chunked framing clarifies end-of-message boundaries.

### 7.4. Conflicting Framing Is a Serious Incident

**Invalid / never construct:**

```http
POST /v1/import HTTP/1.1
Host: api.example.test
Content-Length: 14
Transfer-Encoding: chunked

<AMBIGUOUS_BODY>
```

HTTP parsers and proxies must strictly follow framing rules. Discrepancies between frontend and backend interpretation of `Content-Length` vs `Transfer-Encoding` enable **HTTP request smuggling**. Never "fix" issues by having clients send both.

When logs report "malformed framing":

- Collect parser rejection codes, header names, and bounded lengths.
- Check exact HTTP version and ingress-to-upstream translations.
- Check for proxy re-framing or HTTP/2 → HTTP/1.1 downgrades.
- Never share raw requests containing credentials.

### 7.5. HTTP/2 and HTTP/3 Do Not Use Chunked Framing

HTTP/2 uses frames/streams; HTTP/3 runs over QUIC with HTTP/3 frames. Neither uses **`Transfer-Encoding: chunked` for framing**; connection-specific HTTP/1.1 headers must not be forwarded verbatim.

HTTP/2 streams terminate via `END_STREAM`; HTTP/3 uses stream completion. When `Content-Length` is declared, **it must still match the actual message content bytes received** per protocol rules. A stream reset can truncate bytes even after `:status: 200` arrived.

### 7.6. "Status 200 Then Missing `}` in JSON" Does Not Prove a Broken Serializer

```text
Client receives:
  HTTP status=200
  Content-Type=application/json
  Content-Length=40000
  received_encoded_bytes=10500
  stream_reset=true

JSON parse:
  unexpected end of input
```

The parser failure is a **consequence of an incomplete body**, not proof the app serialized JSON without a closing `}`. Gather origin flush logs, gateway byte counters, reset timing, content coding, and which hop closed the stream.

### 7.7. `206 Partial Content` and Byte Ranges

```http
GET /v1/files/manual.pdf HTTP/1.1
Host: files.example.test
Range: bytes=0-999
Accept-Encoding: identity

```

Example response:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Range: bytes 0-999/5000
Content-Length: 1000

<FIRST_1000_OCTETS_OF_THE_SELECTED_REPRESENTATION>
```

The real body must contain **exactly 1,000 bytes**; the placeholder is not real payload. Ranges apply to **selected representation data**. If content-coded, byte ranges index the **encoded representation**, not decoded bytes. For reliable range/resume behavior, APIs often prefer `identity` per contract.

### 7.8. `416 Range Not Satisfiable` Has Nothing to Do with JWTs

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */5000
Content-Length: 0

```

This tells the client its range does not fit the current representation length. Evidence: `Range`/`If-Range`, ETag, total length, content coding, and cache variants. Refreshing a Bearer token will not make an out-of-bounds range valid.

### 7.9. `204`, `304`, and `HEAD` Still Carry Metadata

| Scenario | Has response content? | What to observe |
|---|---|---|
| HEAD | No | Representation metadata, including `Content-Type`/`Length` if valid |
| `204 No Content` | No | Status, action/resource headers; never parse JSON body |
| `304 Not Modified` | No | Validators, cache metadata, matching stored representation |

No content **does not mean no headers**. Nor does every `200` carry JSON; `Content-Length` may be 0 or another media type may be used.

### 7.10. Notes on Checksums and Integrity

Gzip checksums only detect accidental corruption within the gzip stream—**they provide neither cryptographic integrity nor authentication**. TLS protects individual transport hops; if an intermediary terminates TLS and alters the body, client protection covers only up to that intermediary. End-to-end payload authenticity requires application-level signatures or digests per contract.

## 8. Observing Real HTTP Versions: Do Not Trust Client Config Labels

### 8.1. One URL Can Traverse Multiple Versions

```mermaid
flowchart LR
    A["Browser"] -- "HTTP/3 over QUIC" --> B["CDN edge"]
    B -- "HTTP/2 over TLS" --> C["Gateway"]
    C -- "HTTP/1.1 over TLS" --> D["Origin"]
    E["Java 11 client"] -- "HTTP/2 over TLS or HTTP/1.1 fallback" --> B
```

This **hypothetical topology** highlights that each connection/hop negotiates its own version. Browser `HTTP/3` **does not prove** the origin speaks HTTP/3. Likewise, origin logs showing `HTTP/1.1` do not contradict a CDN serving browsers over HTTP/2 or HTTP/3.

### 8.2. Observable Differences Table

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Typical HTTPS transport | TCP + TLS | TCP + TLS | QUIC + TLS 1.3 |
| Start line format | `GET /path HTTP/1.1`, `HTTP/1.1 200 OK` | No textual start line | No textual start line |
| Request target | Path/`Host` and request-target forms | Pseudo-headers `:method`, `:scheme`, `:authority`, `:path` | Same pseudo-headers |
| Status | Status line + optional reason phrase | `:status: 200` | `:status: 200` |
| Headers | Textual field lines | HPACK-compressed field section | QPACK-compressed field section |
| Message body | HTTP/1.1 framing | DATA frames/streams | HTTP/3 DATA frames/QUIC streams |
| Connection concurrency | Multiple connections; limited pipelining | Multiplexed streams | Multiplexed QUIC streams |
| Reset/close | TCP close/reset | `RST_STREAM`/`GOAWAY` | HTTP/3 stream/QUIC errors |
| `Content-Encoding` | `gzip`/`br`/... per HTTP semantics | Same semantics | Same semantics |
| Character encoding | Per representation/media type | Unchanged | Unchanged |

**HTTP/2 and HTTP/3 do not change JSON charsets, enable Brotli automatically, or alter status codes.** They change **wire representation, framing, multiplexing, negotiation, and connection behavior**.

### 8.3. HTTPS HTTP/1.1 and HTTP/2 via ALPN

During the TLS handshake, ALPN (*Application-Layer Protocol Negotiation*) negotiates:

```text
Client offers: h2, http/1.1
Server selects: h2
Result on that TLS connection: HTTP/2
```

Or:

```text
Client offers: h2, http/1.1
Server selects: http/1.1
Result: HTTP/1.1
```

Therefore Java's `HttpClient.Version.HTTP_2` is a preference/intent, **not proof the request actually used HTTP/2**. Check `HttpResponse.version()` or stack protocol telemetry.

### 8.4. HTTP/3 Differs from TLS ALPN Over TCP

HTTP/3 runs on **QUIC**, integrates TLS 1.3 into its handshake, and negotiates ALPN `h3`. Discovery relies on `Alt-Svc`, HTTPS DNS records, or client config. **Seeing an advertisement does not mean the current connection switched to HTTP/3.**

Example:

```http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"; ma=86400
Content-Type: text/plain

Hello
```

This response is **still HTTP/1.1** on the observed hop; it merely advertises an alternative service. Future requests may try HTTP/3 if network and policy allow. Measure **actual protocol per request**, not `Alt-Svc` alone.

### 8.5. HTTP/1.1 Upgrade and `h2c`

Some setups support cleartext HTTP/2 (`h2c`) in specialized environments using connection prefaces/upgrades. On public HTTPS, HTTP/2 is chosen via TLS ALPN.

**Never treat the absence of `101 Switching Protocols` as an HTTP/2-over-HTTPS error**: TLS ALPN `h2` needs no 101 Upgrade like WebSockets. `101` serves other protocol upgrades with their own semantics.

### 8.6. Reason Phrases Are Absent on HTTP/2 and HTTP/3 Wires

HTTP/1.1:

```http
HTTP/1.1 404 Not Found
Content-Length: 0

```

HTTP/2 or HTTP/3 (logical view, not raw bytes):

```text
:status: 404
```

Any "Not Found" shown in logs/SDKs is **supplied locally for readability**, not transmitted on HTTP/2/3 wires. The numeric **status code** is authoritative.

### 8.7. Header Names and Pseudo-Headers

HTTP/2/3 require lowercase header field names and define pseudo-headers. Logical dump:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/orders/812
accept: application/json
accept-encoding: gzip, br
```

On the wire, HTTP/2 uses HPACK and HTTP/3 uses QPACK. Do not search packet captures for literal text `GET /v1/orders/812 HTTP/2` and conclude the method is missing; protocol parsers/decoders reconstruct logical fields after decoding frames.

### 8.8. HPACK and QPACK Are Not Body Gzip

| Term | Applies to | Diagnostic link |
|---|---|---|
| HPACK | HTTP/2 header field sections | Header compression/decoder state, field sizes, stream errors |
| QPACK | HTTP/3 header field sections | Header encoding across QUIC streams, blocked streams/error semantics |
| `gzip`/`br`/`zstd` | Representation data/body | `Content-Encoding`, `Accept-Encoding`, compressed/decoded bytes |
| TLS 1.3/QUIC protection | Transport | Certificates/handshakes/connection security |

`Content-Encoding: gzip` does not toggle HPACK/QPACK; HTTP/2 uses HPACK for headers even when the body is `identity`. Never try to fix an `HPACK decoding error` by disabling JSON gzip.

### 8.9. Proxy Version Can Differ from Upstream

```text
Browser -> HTTPS h2 -> CDN
CDN     -> HTTPS h1 -> gateway
Gateway -> HTTP h2  -> internal service (trusted private network)
```

Origin logging HTTP/1.1 can be **completely accurate at the origin's hop** without contradicting DevTools showing `h2`. To explain the difference, collect:

- Client negotiated protocol/ALPN.
- CDN listener protocol.
- CDN-to-upstream protocol config and observed version.
- Gateway-to-origin protocol.
- Where TLS termination, SNI, and `Host`/authority are handled.
- Request ID/trace correlation across hops with differing versions.

Never use `X-Forwarded-Proto` to infer HTTP version: it typically describes **URI scheme (`http`/`https`)**, not HTTP/1.1 vs HTTP/2/3.

### 8.10. Downgrade and Fallback Risks

A client requesting HTTP/2 may get HTTP/1.1 due to valid server, proxy, or ALPN fallback—**not automatically an attack**. Still, if callers rely on h2 multiplexing or gRPC semantics, fallback can break contracts.

Evidence: ALPN selection, proxy path, actual `response.version()`, server/gateway config, recent deploys, exceptions. Never disable TLS or bypass proxy policies to "force h2."

### 8.11. HTTP/2 Stream Reset Is Not `500`

```text
Protocol: h2
Response headers: :status 200
DATA received: 1200 bytes
RST_STREAM received before END_STREAM
JSON parser: unexpected end
```

This is a **stream completion failure after status 200**. Another request might reset before final headers, yielding **no HTTP status**. Record both `headers_received` and `body_completed`; logging only `200` hides post-header failures.

### 8.12. HTTP/3 QUIC Transport Failure Is Not `503`

```text
QUIC handshake failed
No HTTP/3 :status observed
```

Never record `503 Service Unavailable` in an incident when no HTTP response existed. If `:status: 503` arrived, that is a genuine **HTTP response** over HTTP/3. Keep protocol transport and HTTP status distinct.

## 9. TLS, Proxies, and CDNs: Where Is the Version Observed?

### 9.1. "HTTPS Is Enabled" Does Not Describe the Entire Path

```text
Browser -- TLS (ALPN h2) --> CDN
CDN     -- TLS (ALPN http/1.1) --> Gateway
Gateway -- mTLS (ALPN h2) --> Backend
Backend -- TCP/TLS/DB protocol --> Database
```

Browser observations cover only **browser–CDN**. When a CDN terminates TLS, HTTP messages can be decrypted, inspected, or re-compressed before crossing a **separate TLS connection** (and possibly a different HTTP version) to the gateway.

Never call the whole path "end-to-end HTTP/2" just from seeing ALPN `h2` in a browser. Knowing which hop uses h1/h2/h3 requires telemetry/config from **each hop's endpoints**.

### 9.2. Separate SNI, `Host`/`:authority`, and Certificates

| Value | Layer | What to compare |
|---|---|---|
| URI host | Target request origin | `https://api.example.test` |
| TLS SNI | TLS handshake | Virtual host/certificate selected by server |
| Certificate SAN and chain | TLS identity | Hostname validation and trust |
| HTTP/1.1 `Host` | HTTP request routing | Endpoint virtual host |
| HTTP/2/3 `:authority` | HTTP request routing | Authority in header block |
| Selected ALPN | Application protocol on connection | `h2`, `http/1.1`, `h3` per transport |

A gateway can pick a valid certificate yet route wrong if `Host`/`:authority` diverges, or route right yet fail certificate validation before HTTP. **Never assume "TLS succeeded so origin routing must be right."**

### 9.3. Forward Proxy `CONNECT` Is a Separate HTTP Exchange

A client behind a forward proxy sends:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

```

Proxy replies:

```http
HTTP/1.1 200 Connection Established

```

The client then negotiates TLS inside the tunnel to the origin (absent TLS interception). **`CONNECT`'s HTTP/1.1 does not mean the origin GET used HTTP/1.1**: inner TLS can negotiate `h2` with the origin.

If the proxy returns:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

```

that is **proxy authentication**, not an origin Bearer challenge. Never send origin tokens in `Proxy-Authorization` or log proxy passwords.

### 9.4. Proxies Can Transform `Accept-Encoding`

A reverse proxy/CDN may:

- Pass through `Accept-Encoding` and `Content-Encoding`.
- Compress responses at the edge.
- Decompress upstream responses and re-compress differently for clients.
- Update `Content-Length`, `ETag`, and cache metadata accordingly when representation changes.
- Use HTTP/1.1 upstream despite HTTP/2 downstream.

When gzip bugs happen only in one edge region, collect **per-hop request/response content codings and encoded sizes where observable** rather than only asking whether the origin sent gzip.

### 9.5. `Alt-Svc` and Protocol Discovery Caching

```http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"; ma=3600
Content-Type: text/plain

OK
```

Browsers cache advertised alternative services and may attempt QUIC on subsequent requests. Other clients/versions may lack HTTP/3, hit UDP firewalls, or fall back to TCP/TLS.

**Evidence:** actual client request protocol, QUIC errors/fallback counts, advertised alternative service, edge listener support, and network path. `Alt-Svc` alone never proves the current request ran over HTTP/3.

### 9.6. Header Field Compression Errors on One Hop

If a gateway logs:

```text
peer_protocol=h2
error=COMPRESSION_ERROR
response_headers_received=false
```

inspect HTTP/2 HPACK/header decoders and peer/proxy settings first. **Never disable response-body gzip middleware** when the failure happened before response headers arrived.

Clients also cap header-list sizes; bloated JWTs/cookies can trigger `431` or HTTP/2/3 stream errors. Log **categorized total header size**, never raw credentials.

### 9.7. Multi-Hop Observability Needs Timestamps and Request IDs

Example:

```text
req-82e1
  Client: HTTP/3, status 200, received body 12 KiB decoded
  Edge:   incoming h3, outgoing h2, upstream body 3 KiB gzip
  Gateway incoming h2, outgoing h1, upstream identity 12 KiB
  Origin: HTTP/1.1, uncompressed JSON 12 KiB
```

This is a **consistent theoretical chain**: origin emits 12 KiB identity JSON, edge/gateway compresses to 3 KiB, and client decompresses back to 12 KiB. Numbers are illustrative, not benchmarks.

Proving such a chain requires **correlated logs/traces** at each endpoint recording received/sent coding, size, and version—never relying on one final response header.

## 10. Diagnostic Matrix: Symptom → Suspect Layer → Minimum Evidence

Treat these tables as **hypothesis maps**, not automated root-cause calculators. When comparing failures, capture one failing sample and one passing control on the same route and payload type.

### 10.1. Character Encoding and Serializers

| Symptom | Hypothesis | Evidence to collect |
|---|---|---|
| `Xin chÃ o` instead of `Xin chào` | UTF-8 decoded as another charset | `Content-Type`/charset, sandbox byte sample, decoder config |
| `` at tail of body | UTF-8 stream cut mid-sequence or malformed bytes | Received byte count, stream completion, decoder error offset |
| JSON parser "invalid UTF-8" | Server omitted UTF-8 or corrupted bytes | Actual payload bytes (sandbox), JSON charset contract, transforms |
| BOM causes parser rejection | Leading BOM with strict parser | First bytes, JSON parser profile, source serializer |
| `Content-Length` smaller than UTF-8 body | Length computed from characters instead of bytes | Declared vs actual byte length, serializer length calculation |
| Text renders in browser, breaks in Java | Differing auto-decoding/charset assumptions | Actual `Content-Type`, decoder policy, raw/decoded boundaries |
| HMAC signature mismatch on identical-looking text | Unicode normalization, JSON spacing/key order, or URL canonicalization | Canonical input policy, UTF-8 byte test vectors, safe digest |
| `+` in query turned into unexpected space | Form URL-encoded vs generic query decoding | Raw request-target sample, framework parser, `Content-Type` |
| Route decoded twice | Double percent-decoding in proxy/origin | Raw/decoded path shape in sandbox, gateway normalization config |

### 10.2. Compression and Negotiation

| Symptom | Hypothesis | Evidence to collect |
|---|---|---|
| `Content-Encoding: gzip`, body looks garbled | Not decompressed; viewer shows raw bytes | Actual coding header, SDK auto-decompression policy |
| Gzip decoder "invalid header" | Wrong header, double-decompress, corrupt bytes | Payload prefix in **sandbox**, compressed size, intermediary transforms |
| Gzip checksum/trailer mismatch | Truncated/corrupted gzip stream | Stream completion, `Content-Length`, actual bytes, upstream logs |
| Java fails while browser reads fine | Browser auto-decompresses; Java client lacks decoder | Request `Accept-Encoding` and response `Content-Encoding` on both clients |
| Only `br` fails | Brotli decoder support/config | Actual response coding, SDK version, edge compression |
| Server returns `zstd` to unsupported client | Negotiation mismatch or unsupported coding | Actual request header, client capability, response `Content-Encoding` |
| Uncompressed despite `Accept-Encoding: gzip` | Threshold, media type, policy, `identity` | Origin/CDN config, actual response headers, payload size |
| 1 MB transfer expands to 200 MB decoded | High expansion ratio / decompression bomb | Encoded/decoded byte counters, limits, CPU/memory |
| CDN serves gzip to client requesting `br`/`identity` | `Vary`/cache variant mismatch | Cache key, `Vary`, `Accept-Encoding`, `Content-Encoding`, edge cache status |
| Multi-layer `Content-Encoding` chain | Double compression | Coding order, raw/decoded bytes, gateway pipeline |
| Header list error with healthy gzip body | HPACK/QPACK/size limit, not gzip | HTTP version, header-list size, protocol error code |

### 10.3. HTTP Framing and Protocols

| Symptom | Hypothesis | Evidence to collect |
|---|---|---|
| `200` headers yet truncated JSON | Truncated stream / `Content-Length` mismatch | Expected/received bytes, stream reset, encoding, upstream flush |
| HEAD has `Content-Length`, zero body | Standard HTTP semantics | Method HEAD and status; do not wait for body |
| `204`/`304` empty body | Standard HTTP semantics | Status and conditional/cache contract |
| HTTP/1.1 chunk decode error | Invalid chunk size/terminator/trailer | Parser error, stream bytes in sandbox, proxy framing |
| `400`/`502` when ingress translates h2→h1 | Protocol translation / framing header mismatch | Gateway protocol logs, header validation, upstream mode |
| h2 `RST_STREAM` before `:status` | Stream/protocol/peer close before response | RST code, `headers_received=false`, GOAWAY, gateway trace |
| h2 `RST_STREAM` after `:status: 200` | Partial response content | DATA bytes, stream completion, origin state |
| h3 QUIC handshake fail | Transport/TLS/UDP path | QUIC error, ALPN, network zone, fallback |
| `421 Misdirected Request` | Wrong authority/SNI/connection coalescing | `:authority`, SNI, certificate, connection reuse |
| `Alt-Svc: h3` yet client uses h2 | Advertisement does not guarantee adoption | Actual request protocol/ALPN, QUIC support, UDP policy |
| Client requests h2, `response.version` is h1 | ALPN fallback/proxy/server config | Negotiated protocol, proxy selection, per-hop version |
| Proxy `CONNECT 200` yet API `401` | Two separate HTTP exchanges | CONNECT status, origin challenge, TLS inner protocol |

### 10.4. Caching, Redirects, and Business State

| Symptom | Hypothesis | Evidence to collect |
|---|---|---|
| Gzip and identity share ETag despite differing bytes | Broken strong-validator/representation metadata policy | Variant ETags, `Content-Encoding`, cache config |
| Stale response despite origin update | CDN/browser cache, replica lag, SW cache | `Age`/`Cache-Control`/`Vary`/ETag, origin version, cache hit |
| One client gets HTML after redirect | Login flow, wrong route/`Accept` | Per-hop status/`Location`, final `Content-Type` |
| Cross-origin redirect loses auth | Client strips `Authorization` across origins | Sanitized redirect chain, final status/challenge, origin |
| `202` accepted yet job stays `PENDING` | Async business state, not charset | Job status/queue/worker evidence |
| `409` Order conflict with valid JSON body | Business state | Safe problem code, resource state/version |
| `415 Unsupported Media Type` | Wrong `Content-Type` or unsupported request `Content-Encoding` | Request declared types/codings, API contract |
| `406 Not Acceptable` | No representation matches negotiation | `Accept`/`Accept-Encoding`, server variants |
| Browser fetch rejects, cURL succeeds | CORS/preflight/TLS/browser policy | DevTools OPTIONS, `Origin`, actual GET, network phase |

### 10.5. Do Not Treat Tables as "Root Cause Machines"

Seeing `Content-Encoding: gzip` and `200` alongside a stream reset **does not prove the gzip encoder failed**. Check **whether all encoded bytes reached the client**. Seeing `:status: 502` over HTTP/2 does not prove the **origin** emitted 502; the gateway may have generated it. Link evidence via **request IDs, timestamps, and observed hops**.

## 11. cURL: Measuring Actual `Content-Encoding` and HTTP Version

cURL excels at probing HTTP behavior, though **your exact cURL version and build options** determine HTTP/2/3, brotli/zstd, and write-out support. Examples below use Unix shell syntax, hypothetical URLs, and **no real secrets**. Never run against mutating or unauthorized production endpoints.

### 11.1. Observing Status, Version, Content Type, and Size

```bash
curl --http1.1 --max-time 15 \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP=%{http_code} version=%{http_version} type=%{content_type} downloaded=%{size_download}\n' \
  'https://api.example.test/v1/orders/812'
```

Hypothetical output:

```text
HTTP=200 version=1.1 type=application/json downloaded=1321
```

This is a **client-side measurement**; it does not tell you which version the origin behind a CDN used. Interpret `size_download` per cURL write-out semantics, noting whether libcurl decoded the response; never equate it blindly with decoded JSON bytes.

If output shows `HTTP=000` with a non-zero exit code, no HTTP response arrived. **`000` is not a server-sent status.**

### 11.2. Breaking Down DNS, Connect, TLS, and TTFB

```bash
curl --http1.1 --max-time 20 \
  --silent --show-error --output /dev/null \
  --write-out 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/v1/orders/812'
```

Example:

```text
dns=0.012 tcp=0.045 tls=0.133 first_byte=0.320 total=0.390
```

Values are normally **cumulative milestones from transfer start** per cURL, not independent per-phase durations. Connection reuse, proxies, and redirects change detailed semantics. `time_appconnect=0` does not prove TLS was absent—the connection may have been reused or traversed another hop setup.

### 11.3. Requesting and Auto-Decompressing with `--compressed`

```bash
curl --compressed --max-time 10 \
  --silent --show-error \
  'https://api.example.test/v1/health'
```

Depending on build, `--compressed` advertises supported codings and **auto-decompresses** responses using those codings. If the server sends gzip, text printed to the terminal has already been decoded at the content-coding layer.

**Never run this on private data or large payloads on shared terminals**: responses can contain PII or JSON tokens. In diagnostics, prefer `--output /dev/null` with write-out metadata instead of dumping bodies.

### 11.4. Manual `Accept-Encoding` Header Differs from `--compressed`

```bash
curl --http1.1 --max-time 10 \
  --header 'Accept-Encoding: gzip' \
  --output /dev/null \
  --write-out 'HTTP=%{http_code} size=%{size_download}\n' \
  'https://api.example.test/v1/orders/812'
```

This requests gzip via header **without enabling `--compressed`'s auto-decompression**. Depending on libcurl options, downloaded bytes may stay gzipped; never dump binary bytes to the terminal to "inspect JSON."

To compare `identity` vs gzip cleanly:

```bash
curl --http1.1 --max-time 10 \
  --header 'Accept-Encoding: identity' \
  --silent --show-error --output /dev/null \
  --write-out 'identity_status=%{http_code} size=%{size_download}\n' \
  'https://api.example.test/v1/orders/812'

curl --http1.1 --compressed --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'compressed_status=%{http_code} size=%{size_download}\n' \
  'https://api.example.test/v1/orders/812'
```

**Do not calculate compression ratios by subtracting two `size_download` values unless you understand decoder/cURL measurement behavior.** The two requests may also differ in representation version, cache hits, cookies, headers, status, or auto-decoding. Measure encoded/decoded bytes at explicit boundaries on constant payloads in a sandbox.

### 11.5. Reading Response Headers Safely

```bash
curl --http1.1 --max-time 10 --head \
  'https://api.example.test/v1/orders/812'
```

`--head` sends HEAD, **not GET with a hidden body**. On some endpoints/middleware, HEAD returns different headers or statuses. To examine GET headers specifically, use `--dump-header` to a controlled destination in a sandbox and **redact** before saving/sharing.

Headers may contain `Set-Cookie`, auth challenge details, or `Location` with signed URLs. **Never paste raw `-i`/`-v`/`--trace` output with real credentials into tickets.**

### 11.6. Requesting HTTP/1.1 and Verifying Actual Version

```bash
curl --http1.1 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'requested=h1 actual=%{http_version} status=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

`http_version` normally reports `1.1` when completed over HTTP/1.1. That confirms only the **directly connected client–server hop** (often CDN or proxy), not upstream hops.

### 11.7. Requesting HTTP/2

```bash
curl --http2 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'requested=h2 actual=%{http_version} status=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

`--http2` requires HTTP/2 build support and negotiates via TLS ALPN on HTTPS. **Inspect `actual` output**; the flag alone does not prove the server chose `h2`.

If `--http2` is unsupported by the local binary, cURL errors pre-request; that is a **client tooling capability**, not origin 500.

### 11.8. Requesting HTTP/3 When Supported by Build

```bash
curl --http3 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'requested=h3 actual=%{http_version} status=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

Depending on version, `--http3` tries QUIC and may fall back to HTTP/2 or 1.1; `--http3-only` enforces stricter behavior where built. Always read **actual version** and cURL exit code. Never blame the server for broken HTTP/3 if your binary lacks QUIC or your network blocks UDP.

### 11.9. Checking Versions Across Redirects

```text
Attempt 1: https://old.example.test -> 301
Attempt 2: https://api.example.test -> 200

Potential client observations:
  first hop: h2
  second hop: h3 (or h1/h2)
```

With `--location`, `%{http_version}` reflects the reported transfer version **without automatically detailing every hop**. Probe each hop individually in a controlled test, recording status, method, sanitized `Location`, and protocol. Never print full redirect URIs carrying tokens/codes.

### 11.10. Checking Proxy `CONNECT` Separately

Some cURL builds support `%{http_connect}`:

```bash
curl --http1.1 --max-time 12 \
  --proxy 'http://proxy.example.test:3128' \
  --silent --show-error --output /dev/null \
  --write-out 'connect=%{http_connect} response=%{http_code} version=%{http_version}\n' \
  'https://api.example.test/v1/orders/812'
```

If `CONNECT=407`, the origin likely never saw GET; if `CONNECT 200` and origin returns `401`, those are two separate auth boundaries. Never embed proxy passwords in shared commands.

### 11.11. Observing Byte Sizes Without Printing Raw Payloads

cURL variables like `%{size_download}`, `%{size_header}`, and `%{time_total}` illuminate transfers, though **metric semantics and auto-decoding** vary by version/flags. Browser DevTools exposes **Transferred** vs **Resource** sizes reflecting compression and caching differently.

A diagnostic report should record:

```text
Tool: curl <version/build capabilities>
HTTP version: 2
Request Accept-Encoding: [summary]
Response Content-Encoding: gzip
Encoded bytes: [observed at edge if available]
Decoded bytes: [observed after decode if available]
Response completed: yes/no
Content-Type: application/json
Status: 200
```

Never populate `encoded bytes` from `String.length()` or assume `size_download` is always decoded size.

### 11.12. cURL Exit Codes Are Not HTTP Statuses

```text
curl exit 6  -> DNS resolution problem (typical)
curl exit 7  -> connect failure (typical)
curl exit 28 -> timeout (phase needs investigation)
curl exit 35 -> SSL connection error
curl exit 60 -> certificate verification problem
```

A cURL command can still exit 0 on HTTP 404 unless `--fail`/`--fail-with-body` is passed. Never mix **CLI exit code**, **HTTP status code**, **gateway vendor status**, and **application business code**.

### 11.13. Things Never to Do Just to Gather Evidence

- Never run `curl --insecure` or `-k` to skip TLS validation just to "clear handshake errors."
- Never place access tokens or API keys in queries/URLs.
- Never run `--trace` with production credentials without an approved redaction pipeline.
- Never attach HARs or cURL header dumps containing `Authorization`/`Set-Cookie` to broad tickets.
- Never send oversized compressed requests or zip bombs against production to probe limits.
- Never auto-retry side-effecting POST/PATCH calls solely to compare compression or protocols.
- Never force HTTP/3 when tooling/networks lack support and blame the server.

## 12. Java 11 `HttpClient`: Recording Actual Version, Safe Headers, and Body Completion

In Java 11, `java.net.http.HttpClient` exposes response status, HTTP version, and headers. However, **decompression and application-visible bytes depend on the HTTP stack/decoder**. The example below:

- Calls only a hypothetical GET endpoint.
- Sends `Accept-Encoding: identity` to request an uncompressed response.
- Uses `BodyHandlers.ofInputStream()` reading at most **64 KiB** in a sandbox.
- Logs actual `response.version()`.
- Logs **presence of `Content-Type`/`Content-Encoding`** and size, omitting credentials/bodies.
- Distinguishes **receiving headers** from **reading the full stream**.
- Runs strict UTF-8 validation **only when coding is identity/absent** and media type matches; **does not parse JSON**.

### 12.1. Java 11+ Example Code

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;
import java.util.UUID;

public final class EncodingVersionDiagnostics {
    private static final int MAX_SAMPLE_BYTES = 64 * 1024;
    private static final String ROUTE =
            "GET /v1/orders/{orderId}";

    static boolean isStrictUtf8(byte[] bytes) {
        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes));
            return true;
        } catch (CharacterCodingException ex) {
            return false;
        }
    }

    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest.Builder requestBuilder = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .header("Accept-Encoding", "identity")
                .GET();

        // Optional sandbox token. Never log token or header map.
        String token = System.getenv("ACCESS_TOKEN");
        if (token != null && !token.isBlank()) {
            requestBuilder.header("Authorization", "Bearer " + token);
        }

        String requestId = UUID.randomUUID().toString();
        long started = System.nanoTime();
        boolean headersReceived = false;

        try {
            HttpResponse<InputStream> response = client.send(
                    requestBuilder.build(),
                    HttpResponse.BodyHandlers.ofInputStream());
            headersReceived = true;

            int status = response.statusCode();
            String actualHttpVersion =
                    response.version().toString();
            String type = response.headers()
                    .firstValue("Content-Type").orElse("");
            String encoding = response.headers()
                    .firstValue("Content-Encoding").orElse("");
            String declaredLength = response.headers()
                    .firstValue("Content-Length").orElse("absent");

            // Log normalized metadata only, never raw headers.
            boolean jsonType = type.toLowerCase(Locale.ROOT)
                    .startsWith("application/json");
            boolean contentCodingAbsentOrIdentity =
                    encoding.isEmpty()
                    || encoding.equalsIgnoreCase("identity");

            System.out.println("requestId=" + requestId
                    + " route=" + ROUTE
                    + " status=" + status
                    + " actualVersion=" + actualHttpVersion
                    + " jsonMediaType=" + jsonType
                    + " encodingPresent=" + !encoding.isEmpty()
                    + " contentLengthPresent="
                    + !"absent".equals(declaredLength));

            ByteArrayOutputStream collected =
                    new ByteArrayOutputStream();
            boolean exceededLimit = false;

            try (InputStream body = response.body()) {
                byte[] block = new byte[4096];
                int read;
                while ((read = body.read(block)) != -1) {
                    if (collected.size() + read > MAX_SAMPLE_BYTES) {
                        exceededLimit = true;
                        break;
                    }
                    collected.write(block, 0, read);
                }
            }

            if (exceededLimit) {
                System.out.println("requestId=" + requestId
                        + " sample_limit_exceeded=true");
                // Intentionally stopped reading: do NOT treat body as complete.
            } else {
                byte[] bodyBytes = collected.toByteArray();
                System.out.println("requestId=" + requestId
                        + " observedBodyBytes=" + bodyBytes.length
                        + " endOfStreamReached=true");

                if (jsonType && contentCodingAbsentOrIdentity
                        && status != 204 && status != 304) {
                    System.out.println("requestId=" + requestId
                            + " strictUtf8Valid="
                            + isStrictUtf8(bodyBytes));
                }
            }
        } catch (IOException ex) {
            System.err.println("requestId=" + requestId
                    + " route=" + ROUTE
                    + " headersReceived=" + headersReceived
                    + " ioErrorType="
                    + ex.getClass().getSimpleName());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            System.err.println("requestId=" + requestId
                    + " interrupted=true");
        } finally {
            long elapsedMs = Duration.ofNanos(
                    System.nanoTime() - started).toMillis();
            System.out.println("requestId=" + requestId
                    + " elapsedMs=" + elapsedMs);
        }
    }
}
```

### 12.2. Reading the Output

Hypothetical output:

```text
requestId=... route=GET /v1/orders/{orderId} status=200 actualVersion=HTTP_2 jsonMediaType=true encodingPresent=false contentLengthPresent=true
requestId=... observedBodyBytes=780 endOfStreamReached=true
requestId=... strictUtf8Valid=true
requestId=... elapsedMs=132
```

Meaning:

- Actual HTTP/2 confirmed via `response.version()` on the Java client's connection.
- Response reports JSON with **no `Content-Encoding`**; the request asked for `identity`, yet checking the actual response remains necessary.
- 780 is the bytes delivered to the application via `InputStream`, which may differ from wire bytes if layers transformed content.
- Strict UTF-8 validation passing **does not prove JSON syntax/schema is valid**.
- Stream completion is reported only after reading reached EOF; the HTTP library may throw framing errors before EOF.

### 12.3. Why Not Parse JSON Directly Here?

The Java 11 standard library lacks a full application JSON parser like dedicated libraries. We intentionally stop at **decoding/HTTP diagnostics** to avoid conflating:

```text
UTF-8 well-formed  != valid JSON
Valid JSON         != schema valid
Schema valid       != business success
HTTP status 200    != body complete in all failure paths
```

Production code should use a reliable JSON library with parser limits and stream lifecycle controls; to report malformed JSON safely, log **exception category and offset**, never raw bodies.

### 12.4. Limitations of the Sample

1. `Accept-Encoding: identity` is a negotiation request, **not a guarantee** every server/intermediary honors it—hence checking `Content-Encoding` explicitly.
2. The sample **performs no gzip/br/zstd decoding**. If headers indicate non-identity coding, never treat those bytes as UTF-8 JSON.
3. The sample does not compute full encoded-vs-decoded sizes across SDK/proxy transformations; measuring that requires pre- and post-decoder telemetry.
4. If the 64 KiB cap is hit, the code **intentionally closes the stream**; that is a stopped sample, not proof of server truncation.
5. Standard Java 11 `HttpClient` supports HTTP/1.1 and HTTP/2, **not HTTP/3** in this standard API.
6. `HttpClient.Version.HTTP_2` is a preference; `response.version()` may fall back to HTTP/1.1.
7. Only GET is shown; never replicate POST/payment requests just to test compression or retries.
8. Request IDs are generated randomly in-process rather than reusing raw tokens.
9. `Content-Length` "present" does not validate declared bytes; full validation requires parsing the numeric value and accounting for content coding and stack behavior.

### 12.5. Java: Decoding Gzip Safely on a Known Test Vector

In a sandbox, if you are **certain** the input is gzip bytes and the HTTP stack **did not** auto-decompress, you can use `GZIPInputStream`:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.zip.GZIPInputStream;

static byte[] decodeGzipLimited(byte[] encoded, int maxDecoded)
        throws IOException {
    try (GZIPInputStream gzip = new GZIPInputStream(
            new ByteArrayInputStream(encoded));
         ByteArrayOutputStream out = new ByteArrayOutputStream()) {
        byte[] block = new byte[4096];
        int n;
        while ((n = gzip.read(block)) != -1) {
            if (out.size() + n > maxDecoded) {
                throw new IOException("Decoded size limit exceeded");
            }
            out.write(block, 0, n);
        }
        return out.toByteArray();
    }
}
```

This is an **illustrative helper method inside a class**, not a second standalone Java file. It caps decoded bytes, while production code also needs **compressed input limits, CPU/time budgets, stream timeouts, decompression ratio policies, and exception handling**. Never call this on an already auto-decompressed body.

### 12.6. Logging Structured Encoding Metadata Safely

Sample event:

```json
{
  "event": "http_response_received",
  "route": "GET /v1/orders/{orderId}",
  "status": 200,
  "httpVersion": "HTTP_2",
  "contentType": "application/json",
  "contentEncoding": "gzip",
  "encodedBytes": 3072,
  "decodedBytes": 12288,
  "bodyCompleted": true,
  "requestId": "req-82e1"
}
```

Record those two sizes only if **actually measured on both sides of the decoder**; never fabricate them from `Content-Length` or `String.length()`. Numbers above are hypothetical examples illustrating the schema. Sanitize header values and omit `Authorization`, `Cookie`, `Set-Cookie`, raw path/query, and response bodies.

## 13. Browser DevTools and JavaScript: Decoded Body Differs from Transfer Size

### 13.1. Browsers Decompress for the Application

A browser sends:

```http
GET /v1/orders/812 HTTP/2
Accept: application/json
Accept-Encoding: gzip, deflate, br

```

**Note:** the snippet above is a **logical representation**, not an HTTP/2 wire request line. Real browsers emit HTTP/2 pseudo-headers and manage `Accept-Encoding` per supported codecs.

Server/CDN chooses:

```text
:status: 200
content-type: application/json
content-encoding: br
```

The browser normally decodes Brotli before `fetch().json()` parses JSON. Thus:

```javascript
const response = await fetch("/v1/orders/812");
const data = await response.json();
```

succeeds even when wire bytes were Brotli. **Never call the body shown in DevTools raw QUIC/H2 payload** once the tool has decoded it.

### 13.2. Browser DevTools: Columns to Watch

Depending on Chromium/Firefox/Safari and version, the Network panel displays:

- **Protocol:** `h2`/`h3`/`http/1.1` for the browser's request, when exposed.
- **Status:** received HTTP status or blocked/canceled indicator.
- **Type:** fetch, document, preflight, image, etc.
- **Transferred/Size:** network-transferred bytes vs resource size can differ due to compression or cache.
- **Timing:** queueing, DNS, connect, SSL, waiting/TTFB, download.
- **Response Headers:** `Content-Type`, `Content-Encoding`, `Content-Length`, `Vary`, cache status, `Alt-Svc`.
- **Initiator:** request trigger in script/document.

The goal is not copying everything into tickets, but **preserving the exact versions, fields, and numbers needed to distinguish hypotheses**. HAR exports can contain URLs, cookies, credentials, and bodies, requiring redaction and authorization before sharing.

### 13.3. DevTools Shows `h3` While Origin Logs `h1`

That can be a completely valid topology:

```text
DevTools Protocol: h3
CDN edge: incoming h3, outgoing h2
Gateway: incoming h2, outgoing h1
Origin log: HTTP/1.1
```

Confirm with trace/request IDs and per-hop logs. The browser **only knows the hop to the endpoint it connects to**; it cannot infer upstream protocols from the Protocol column.

### 13.4. JavaScript Cannot Arbitrarily Override `Accept-Encoding` in Browsers

`Accept-Encoding` is a **forbidden request header name** controlled by the browser/network stack in Fetch; standard frontend code cannot override it:

```javascript
// INTENTIONALLY WRONG / do not rely on:
fetch("/api", {
  headers: { "Accept-Encoding": "gzip" }
});
```

To test identity vs gzip/br cleanly, use cURL or a controlled HTTP client and inspect actual request headers. Never infer from JavaScript source code omitting `Accept-Encoding` that the browser sent an empty header.

### 13.5. Fetch: Separating HTTP Errors from Post-Response Parse Errors

JavaScript example classifying errors:

```javascript
async function diagnoseOrder() {
  let response;
  try {
    response = await fetch("/v1/orders/812", {
      headers: { "Accept": "application/json" },
      redirect: "error"
    });
  } catch (error) {
    // May be DNS/TLS/network/CORS/redirect block.
    // No Response object exists to read an HTTP status.
    return { kind: "fetch_rejected" };
  }

  const status = response.status;
  const contentType =
    (response.headers.get("Content-Type") || "")
      .split(";", 1)[0].trim().toLowerCase();

  if (status === 204 || status === 304) {
    return { kind: "no_response_content", status };
  }
  if (!response.ok) {
    return { kind: "http_error", status };
  }
  if (contentType !== "application/json") {
    return { kind: "wrong_media_type", status, contentType };
  }

  try {
    const data = await response.json();
    return { kind: "ok", status, data };
  } catch (error) {
    // Fetch got a Response; failure happened reading/parsing the body.
    return { kind: "body_read_or_json_parse_error", status };
  }
}
```

The second `catch` can reflect stream failure, decoder failure, or malformed JSON; separating them requires **browser Network/Console, stream errors, status/headers, and content-completion evidence**. Never dump response bodies holding private data.

### 13.6. `Response.text()` and Charsets in Browsers

Fetch `Response.text()` decodes as UTF-8 per the Fetch spec; it does not honor arbitrary declared charsets. For legacy non-UTF-8 encodings, read `arrayBuffer()` and pass an explicit `TextDecoder` matching the contract.

Example for **bytes already decoded at content-coding level by the HTTP stack**:

```javascript
const response = await fetch("/v1/legacy-text");
const bytes = new Uint8Array(await response.arrayBuffer());
const text = new TextDecoder("utf-8", {
  fatal: true
}).decode(bytes);
```

If a legacy server truly uses another charset, pass that charset to `TextDecoder` **only after verifying contract and raw bytes**, rather than guessing until text looks readable. Never run this directly against untrusted sites or `console.log` sensitive bodies.

### 13.7. CORS Can Hide Response Metadata from JavaScript

On cross-origin requests, even when the gateway returns `401`/`403` or `Content-Encoding`, browsers withhold headers from JavaScript unless exposed by CORS policy:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Encoding, X-Request-ID
Vary: Origin
```

`Access-Control-Expose-Headers` lets JS read approved headers **without granting resource access**. CORS preflight occurs when required; `response.headers.get("Content-Encoding")` returning `null` **does not prove** the server omitted the header on an unexposed cross-origin response.

### 13.8. `OPTIONS` Preflight Differs from Actual `GET`

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

If `OPTIONS` returns `401` and `GET` never fires, the immediate issue is **preflight/CORS policy**, not gzipped JSON on GET. Inspect individual requests in Network; OPTIONS carries no GET JSON body to decode.

### 13.9. Service Workers and Caches Change Response Sources

A response can come from a Service Worker or cache **without touching the origin**:

```text
DevTools: from ServiceWorker
Application: received cached JSON
Origin: no matching request ID
```

Never call "origin has no log" a dropped request at the origin. Check Service Worker scope/version, cache keys, freshness/auth isolation, and response metadata.

### 13.10. Do Not Treat One Browser as Universal Truth

Browser versions, OS codec support, network paths, proxies, policies, extensions, and DevTools instrumentation vary. When "Chrome works, Java fails":

1. Compare **actual request `Accept-Encoding`**, not source-code assumptions.
2. Compare response `Content-Encoding`/`Content-Type`.
3. Compare actual client protocol (`h1`/`h2`/`h3`).
4. Compare auto-decompression.
5. Compare proxy/CDN/cache paths.
6. Compare redirect/auth/session/CORS behavior.
7. Compare post-decode bytes and stream completion where measurable.

Never modify the server serializer before checking whether both clients received **the same representation variant from the same hop**.

## 14. Caching and `Content-Encoding`: `Vary`, `ETag`, `304`, and Compressed Variants

### 14.1. One URI Can Have Multiple Representation Variants

Two requests:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Accept-Encoding: gzip

```

and:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Accept-Encoding: identity

```

can convey the same logical payload with **different representation data bytes**. Caches must pick the right variant per rules. Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "catalog-v7-gzip"
Cache-Control: public, max-age=60

<COMPRESSED_OCTETS>
```

An identity variant might carry a distinct validator:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding
ETag: "catalog-v7-identity"
Cache-Control: public, max-age=60

{"version":7}
```

**Examples only illustrate validators; `ETag` values are opaque strings per server contract.**

### 14.2. Strong ETags and Content-Coded Representations

Gzip and identity variants have **different representation bytes**. Never reuse one **strong validator** asserting byte-for-byte equivalence across two content-coded variants whose bytes differ, as that breaks range/revalidation semantics. Servers can issue distinct strong ETags or weak validators per HTTP caching rules.

**Never assume identical ETag strings mean identical bytes.** Check validator definitions, `Content-Encoding`, response selection, and origin/CDN transforms.

### 14.3. `Vary: Accept-Encoding` Selects the Right Cache Variant

`Vary: Accept-Encoding` tells caches that request header affects representation selection. If an intermediary strips `Vary`, omits it from the cache key, or alters `Content-Encoding` without updating metadata, a client incapable of `br` may receive `br` bytes and fail parsing.

**Evidence to collect:**

- Actual request `Accept-Encoding`.
- Response `Content-Encoding`.
- `Vary` and cache key configuration.
- Cache hit/miss/`Age`/status per edge.
- `ETag`/`Last-Modified` and body lengths.
- Origin response vs cached response for the same safe test vector.

### 14.4. Cache Hits Do Not Explain All Network Time

A cache hit saves upstream latency, yet the client still spends time on TLS/QUIC, transfer, decompression, and JSON parsing. Comparing compressed vs identity p95 requires separating:

```text
TTFB
encoded bytes transferred
download duration
decompression CPU duration
JSON parsing duration
app render duration
```

Gzip shrinks encoded bytes while raising decode CPU; never assume gzip is faster for every workload.

### 14.5. `304 Not Modified` Carries No Content

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v7-gzip"
Accept-Encoding: gzip

```

Server may reply:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7-gzip"
Vary: Accept-Encoding
Cache-Control: public, max-age=60

```

**There is no response body to decompress.** The cache/client reuses its valid **stored representation** per revalidation rules. Running a gzip decoder on a `304` and throwing EOF is a client HTTP-semantics bug.

### 14.6. Authenticated/Private Resources Must Never Leak Across Users

A private response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Cache-Control: private, no-store

<PRIVATE_COMPRESSED_JSON>
```

may include `Vary: Accept-Encoding` if appropriate, yet **varying on compression never replaces authorization isolation**. Serving Alice's JSON to Bob from cache is a severe data leak even if `Content-Encoding` is right.

Requests with `Authorization` are restricted in shared caches under RFC 9111; cookies and custom API keys require explicit cache-isolation design. `ETag`/`304` must never bypass authorization for revoked users.

### 14.7. Cache Transformations Alter Validators and Lengths

If a CDN fetches identity JSON from origin and gzips it for clients:

```text
Origin:
  Content-Type: application/json
  Content-Encoding: absent
  body: 12 KiB UTF-8

CDN to client:
  Content-Type: application/json
  Content-Encoding: gzip
  body: 3 KiB encoded
```

The CDN must keep metadata, framing, and caching consistent—updating **`Content-Length` if present, `Content-Encoding`, `Vary`, and validators**. When debugging edge-only mismatches, compare request IDs, codings, and byte counts **across both hops**.

### 14.8. `206`, Ranges, and Caching

Byte-range requests operate on selected representation data. If a client caches identity bytes and fetches the next range from a gzipped representation, the reassembled file corrupts. For resumable downloads, keep **validators, `Content-Encoding`, `Range`, and `If-Range`** consistent across attempts—or serve `identity` for range downloads per API contract.

## 15. Redirects, Content Negotiation, HTTP Errors, and Misleading Cases

### 15.1. Redirects Can Change Protocol, Host, and Response Coding

```text
Attempt 1:
  GET https://old.example.test/v1/catalog
  Protocol: HTTP/2
  Response: 301 Location: https://api.example.test/v1/catalog

Attempt 2:
  GET https://api.example.test/v1/catalog
  Protocol: HTTP/3
  Response: 200 Content-Encoding: br
```

If a tool highlights only the **final response**, investigators might see `h3`/`br` and assume the initial request used `h3`/`br`. Record **per hop**: method, status, sanitized `Location` origin/path, actual HTTP version, request `Accept-Encoding`, and response `Content-Encoding`.

### 15.2. Redirects Changing Method and Body

`301`/`302` have legacy client behaviors; `303 See Other` directs user agents to GET after POST, whereas `307`/`308` preserve method and body per semantics. If a gzipped upload hits a redirect:

- Can the client replay the encoded body bytes?
- Do `Content-Encoding` and `Content-Length` remain accurate?
- Would `Authorization` or Cookies leak to another origin?
- Does token audience still match?
- Did the first request already trigger side effects before redirecting?

Never auto-follow redirects on POSTs carrying payments, passwords, or refresh tokens without policy, idempotency, and reconciliation.

### 15.3. SSO Login HTML Can Surface as a "JSON Decode Error"

```text
GET /api/orders -> 302 Location: /login
Client follows -> 200 text/html
Client calls JSON parser -> unexpected token '<'
```

Do not tweak UTF-8/gzip when the final `Content-Type` is `text/html` from a login flow. Inspect **per-hop status, `Content-Type`, session state, and redirect policy** so APIs enforce proper response contracts.

### 15.4. `406 Not Acceptable` and `415 Unsupported Media Type`

`406` relates to **response content negotiation** when the server cannot supply a representation matching what the client accepts (e.g., client accepts XML only, API offers JSON only).

`415` relates to **unsupported request representation** (media type or content coding in context), e.g.:

```http
POST /v1/import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: br

<COMPRESSED_JSON>
```

If the server supports only `identity`/`gzip` request codings, it can reject `br`. Investigate **`Content-Type` and `Content-Encoding`** as separate axes. Never refresh a Bearer token to fix a codec mismatch.

### 15.5. `400` Framing vs. `422` Business Data

An HTTP parser can return `400` for malformed request syntax/headers; a business service can return `422` for negative amounts despite valid JSON. One client can encounter both:

```text
Malformed framing           -> 400, blocked before controller
Valid body, wrong media     -> 415, route/parser contract
Valid JSON, amount -1000    -> 422 per API contract
Valid JSON, order SHIPPED   -> 409 per API contract
Valid object, missing scope -> 403/404 per policy
No valid credential         -> 401 + challenge
```

Diagnose by **status, reason code, and response emitter** before claiming "compression broke" whenever a request fails.

### 15.6. `502`/`504` and Truncated Bodies

A CDN can return `502` when it fails to parse an upstream HTTP response, or `504` when upstream misses its deadline. If origin sent headers yet the content stream broke, the client can see:

- `502` generated by gateway instead of upstream.
- `200` headers followed by stream reset/EOF mid-body.
- `504` when gateway times out pre-response.
- Transport exception with no HTTP status if connection drops before final headers.

**Evidence:** gateway upstream status/error phase, origin response bytes, `Content-Length`/Encoding, stream completion, timers, and request ID. Never equate every gzip failure with `502`, nor every `502` with a gzip error.

### 15.7. `429`/`503` and `Retry-After` Are Unrelated to Content Coding

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

```

This is a **rate limit**. An empty `429` body is not a gzip decoder error. `503` may also carry `Retry-After`. When retriable, apply deadlines, budgets, backoff, and method safety; never retry side-effecting POSTs solely because a codec test failed.

### 15.8. API Returns `200` While Business State Is Still `PENDING`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jobState":"PENDING"}
```

JSON decoded cleanly and status is `200`, yet business work has not finished. `202 Accepted` likewise may just mean the job was queued. **Do not conflate codec success, transport success, and business completion.**

### 15.9. `Content-Encoding` and `Content-Range` Impact Download Managers

If a download manager tries to resume at byte offset 1,000 of an uncompressed file while the CDN serves ranges from a gzipped representation, the stitched file corrupts. Check:

- Requested `Range`/`If-Range`.
- Selected `Content-Encoding`.
- `ETag`/`Last-Modified` of the selected representation.
- `206`/`200`/`416` status and `Content-Range`.
- Encoded bytes already saved.

Never apply **decoded byte offsets** directly to an **encoded representation**.

### 15.10. Reading `Content-Encoding` on `HEAD` Requests

A HEAD response can describe metadata for the matching GET representation (such as `Content-Type`/`Content-Encoding`) while carrying **no content body**. Useful for checking variant selection, though some endpoints/gateways behave differently and HEAD cannot replace GET samples when measuring actual compressed bytes.

## 16. Observability: Logs, Metrics, and Traces for Per-Hop Versions and Codings

### 16.1. Emit Safe Events Instead of Dumping Headers

Illustrative structured event at a gateway:

```json
{
  "timestamp": "2026-11-29T10:01:00Z",
  "event": "http_exchange_complete",
  "service": "edge-gateway",
  "route": "GET /v1/orders/{orderId}",
  "status": 200,
  "incomingHttpVersion": "HTTP/3",
  "upstreamHttpVersion": "HTTP/2",
  "requestAcceptEncoding": "gzip, br",
  "responseContentEncoding": "br",
  "responseContentType": "application/json",
  "upstreamEncodedBytes": 12288,
  "downstreamEncodedBytes": 3012,
  "responseBodyCompleted": true,
  "requestId": "req-82e1",
  "durationMs": 44
}
```

This is an **illustrative schema**; meaningful only if instrumentation truly measures `upstreamEncodedBytes` and `downstreamEncodedBytes` at the exact boundaries. All numbers are examples, not benchmarks. Field names are not mandatory OpenTelemetry semantic conventions.

**Never** log full request/response header maps, raw URI queries, `Cookie`/`Set-Cookie`, `Authorization`, or body tokens. Normalize `Content-Type`/Encoding via allowlists and cap length/charset for untrusted peers.

### 16.2. Minimum Evidence Bundle for a Codec Incident

```yaml
incident: "INC-ENC-009"
timestamp_utc: "2026-11-29T10:01:00Z"
route: "GET /v1/orders/{orderId}"
method: "GET"
client_type: "Java11-HttpClient"
request_id: "req-82e1"
response_status: 200
http_version_observed: "HTTP_2"
request_accept_encoding: "identity"
response_content_encoding: "gzip"
response_media_type: "application/json"
charset_assumption: "UTF-8 by JSON contract"
content_length_declared: "unknown"
body_completed: false
body_error: "gzip decoder premature EOF"
encoded_bytes_observed: "unknown"
decoded_bytes_observed: "unknown"
next_evidence:
  - "upstream response completion"
  - "gateway compressed byte counter"
  - "TLS/HTTP hop protocol"
raw_credentials: "[NOT COLLECTED]"
```

Never populate `encoded_bytes_observed` from Java `String.length()`, nor mark "gzip codec bug confirmed" before gathering stream-completion and coding evidence. Write **unknown** explicitly whenever the tool cannot observe a value.

### 16.3. Useful Metrics

| Metric | Bounded labels | Question it answers |
|---|---|---|
| HTTP requests total | route, method, status class, HTTP version | Are failures concentrated in h2/h3 or a specific route? |
| Request duration histogram | route, status, version, zone | Do p95/p99 vary by protocol? |
| Encoded response bytes histogram | route, coding, status | How does wire transfer volume change? |
| Decoded response bytes histogram | route, coding | Are expansion ratios/limits risky? |
| Decompression errors total | coding, error category, client type | Which clients hit codec errors? |
| Header decoder errors total | version, error code | HPACK/QPACK failures? |
| HTTP stream resets total | version, direction, reset category | Are body completions failing? |
| TLS/QUIC handshake failures | protocol, reason class, zone | Where do pre-HTTP failures occur? |
| Compression CPU time | coding, service, route | Is compression saturating CPU? |
| Cache hit/miss | route, variant/coding, zone | Is cache serving wrong variants? |
| Redirect count | route, outcome | Do multi-hop redirects change protocol/coding? |

Never use full URLs, user IDs, order IDs, session IDs, or tokens as **metric labels** due to leakage and cardinality explosion. Put large body lengths into histogram buckets, not unique per-request label strings.

### 16.4. Distributed Tracing with Clear Coder Boundaries

```text
Trace OP-812
  Browser request [h3, Accept-Encoding br,gzip]      190 ms
    CDN edge [downstream h3, upstream h2]           105 ms
      Gateway [upstream h1, identity response]       80 ms
        Orders API [serialize JSON UTF-8]            50 ms
      Gateway response serialization                10 ms
    CDN compression br                              12 ms
  Browser transfer + decompression + parse          75 ms
```

Conceptual example only: browser spans do not appear in server traces automatically without client instrumentation and propagation. **Never blindly sum nested span durations**, since parents enclose children and cross-host clocks can skew.

Span attributes should record **coding, version, bytes, timing, status, and error type**—never raw JSON or security credentials.

### 16.5. W3C Trace Context Does Not Prove Identity

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

`traceparent` connects spans under W3C Trace Context, yet remains client-modifiable input; gateways must validate per trust policy. **Trace IDs are not bearer tokens, user IDs, or authorization proofs**, and must not serve as high-cardinality metric labels.

### 16.6. Sampling and Clock Skew

If the origin lacks a span, it may stem from **sampling**, missing instrumentation, or broken propagation—never automatically conclude origin was never called. For timings, use monotonic elapsed durations within each process and timezone-aware UTC timestamps for correlation; check NTP/clock skew before subtracting timestamps between edge and origin.

### 16.7. Do Not Equate Good Compression Ratio with Overall Success

Suppose:

```text
Identity encoded bytes: 100 KiB
Brotli encoded bytes:    15 KiB
Browser decode CPU:       8 ms
Edge encode CPU:         30 ms
TTFB after compression:  +25 ms
```

A strong compression ratio **does not guarantee lower latency** if encoding CPU rises or queues back up. Evaluate throughput, TTFB, full transfer duration, CPU/GC, tail latency, error rate, and user-perceived completion for each workload. A coding great for large static documents can hurt tiny dynamic responses.

### 16.8. Track Client Final Status and Body Completion as Two Separate Variables

An event should distinguish:

```text
http_status_received = 200
response_headers_received = true
response_body_completed = false
body_failure_category = h2_stream_reset
decoded_json_valid = unknown
```

Dashboards watching only status `200` falsely count requests as **complete successes** even when clients lost half the body. Conversely, an API returning HTTP `200` with JSON `{"state":"PENDING"}` succeeded at transport while the business workflow remains unfinished; track business metrics separately.

## 17. Twelve Sample Investigation Cases: From Symptom to Evidence

Each case is a hypothetical scenario. **"Conclusions" hold strictly within the cited evidence**; in production, verify against live observation sources.

### Case 1 — Browser Reads JSON, Java Reports "invalid character"

**Observed:**

```text
Browser:
  GET /v1/orders/812
  Response 200, Content-Encoding: br
  response.json(): OK

Java HTTP client:
  GET same URL
  Response 200, Content-Encoding: br
  Parser sees binary-looking bytes
```

**Priority hypothesis:** browser auto-decompressed Brotli, whereas Java client/parser path did not decode `br`. **Competing hypotheses:** clients got different variants from CDN; Java bytes corrupted; wrong client charset.

**Evidence:** actual `Accept-Encoding` per client, `Content-Encoding`, SDK auto-decompression, encoded/decoded byte counts, CDN edge/cache status, stream completion.

**Conditional conclusion:** if confirmed Java's parser received **raw `br` bytes** with no decoder running, fix the decoding pipeline/capability rather than changing HTTP status or JSON schema.

### Case 2 — Gzip Response Double-Decompressed

**Observed:**

```text
HTTP library auto-decompresses gzip.
Application always constructs GZIPInputStream(responseBytes).
Error: Not in GZIP format.
```

**Evidence:** library config, app-visible byte prefix, decoded length, HTTP-layer `Content-Encoding`, decode call chain.

**Conclusion:** two layers decompressed. **Decode content coding at one layer only** and keep metadata aligned with the bytes handed downstream; do not disable compression blindly.

### Case 3 — Vietnamese JSON Turns Into "Xin chÃ o"

**Observed:**

```text
Server serialized UTF-8.
Response Content-Type: text/plain; charset=utf-8
Legacy client decodes response as Windows-1252.
Display: Xin chÃ o
```

**Evidence:** actual UTF-8 test vector bytes, decoder config, response header. **Conclusion:** client character-decoder mismatch; gzip and HTTP version are not directly involved.

### Case 4 — UTF-8 Error at Tail of 200 Response

**Observed:**

```text
Response 200
Content-Type: application/json
Content-Length: 10000
Actual bytes before close: 9977
Client UTF-8 replacement character appears near tail
```

**Hypothesis:** body truncated mid-multibyte sequence; or upstream sent invalid UTF-8 initially. **Evidence:** premature stream EOF, encoded byte count, `Content-Encoding`, origin/gateway flush logs, decoder error offset.

**Conclusion:** never blame charset solely from ``; verify **body completion** first.

### Case 5 — cURL `--http2` Yet Actual Version Is 1.1

**Observed:**

```text
curl --http2 ...
write-out: http_version=1.1
Proxy env configured for request.
```

**Hypothesis:** server/proxy ALPN fallback, unexpected proxy path config, or endpoint lacks h2 support. **Evidence:** actual connection ALPN, proxy selection, server listener version, cURL build support.

**Conclusion:** `--http2` is a requested preference; **actual 1.1 can be normal**. Never assume TLS was skipped; ALPN can pick `http/1.1`.

### Case 6 — DevTools `h3`, Origin Access Log `h1`

**Observed:**

```text
Browser request Protocol=h3
CDN incoming=h3, upstream=h2
Gateway incoming=h2, upstream=h1
Origin log HTTP/1.1
```

**Evidence:** mapped request IDs/timestamps, per-hop logs, TLS termination topology.

**Conclusion:** no contradiction. Each hop negotiates its own version; edge `h3` does not imply origin `h3`.

### Case 7 — HTTP/2 Reset After 200 Causes Gzip Decoder EOF

**Observed:**

```text
HTTP/2 :status=200
Content-Encoding=gzip
Client received 50 KiB encoded out of expected 90 KiB
RST_STREAM before END_STREAM
GZIPInputStream reports EOF
```

**Hypothesis:** stream reset due to origin/gateway/connection failure, not necessarily a broken gzip compressor. **Evidence:** reset code, DATA byte counts, gateway/origin response completion, timeouts, connection state.

**Conclusion:** once reset truncation is confirmed, fix the transport/stream issue; `200` headers never guarantee a valid body.

### Case 8 — CDN Serves Gzip to Client Accepting Only Identity

**Observed:**

```text
Client request: Accept-Encoding: identity
CDN response: Content-Encoding: gzip
CDN cache hit=true
Origin supports identity representation
```

**Hypothesis:** broken cache variant selection/`Vary: Accept-Encoding`, or CDN transform ignores client acceptability.

**Evidence:** cache key/`Vary`, cached metadata, origin vs edge response coding, actual ingress `Accept-Encoding`. **Conclusion:** fix content negotiation/cache partitioning; never force clients to decode gzip in violation of contract if unsupported.

### Case 9 — `304` Fed into Gzip Decoder Raises "empty stream"

**Observed:**

```text
GET If-None-Match: "catalog-v7-gzip"
Response: 304 Not Modified
Client calls gzip decoder on empty HTTP response body
Decoder raises EOF
```

**Evidence:** HTTP status, client cache entry, validator, 304 code branch. **Conclusion:** client mishandled `304`; `304` carries no response body. Cache must reuse its valid stored representation instead of reading gzip bytes from `304`.

### Case 10 — Range PDF Download Corrupts When CDN Selects Gzip

**Observed:**

```text
Attempt 1: Range 0-999, identity, ETag "file-v1"
Attempt 2: Range 1000-1999, gzip, different encoded bytes
Download manager concatenates byte ranges
Result: corrupt PDF
```

**Evidence:** `Content-Range`, representation `Content-Encoding`, `ETag`, saved bytes, retry headers. **Conclusion:** the two ranges came from different selected representations; enforce consistent coding/validators or use `identity` per download contract.

### Case 11 — `Alt-Svc: h3` Present Yet Browser Keeps Using `h2`

**Observed:**

```text
Response advertises Alt-Svc: h3=":443"
DevTools Protocol shows h2 for next request
Corporate network blocks UDP/443
```

**Hypothesis:** client failed QUIC/fell back, or has not tried/trusted `Alt-Svc`. **Evidence:** QUIC attempts/failures, browser protocol, UDP path, alt-svc cache, client support.

**Conclusion:** advertising HTTP/3 **does not force HTTP/3**; diagnose transport/fallback instead of treating `h2` responses as errors.

### Case 12 — Compressed POST Body Causes 415 Before Business Handler

**Observed:**

```text
POST /v1/import
Content-Type: application/json
Content-Encoding: br
Gateway supports identity/gzip request coding only
Response 415 Unsupported Media Type
Business service has no matching handler log
```

**Evidence:** request media type and content coding, ingress decoder capabilities, gateway rejection reason, route/handler metrics. **Conclusion:** request content coding is unsupported at ingress—not invalid JSON schema or an expired token.

### 17.1. Compact Report Template Across All 12 Cases

```text
Observed symptom:
  actual HTTP status (or no response)
  actual protocol per observed hop
  Content-Type + Content-Encoding
  encoded bytes / decoded bytes / body-complete (known or unknown)

Hypotheses:
  H1 and H2 with evidence that can distinguish them

Cross-hop evidence:
  request ID, timestamps, gateway/origin/decoder logs

Conclusion:
  confirmed / probable / unknown
  exact hop and transform boundary

Safe next action:
  config fix, controlled test, rollback or investigation

Verification:
  error rate, body completion, codecs, actual HTTP versions,
  latency and business outcome after change
```

Never write "root cause confirmed" when you have only a `200` screenshot and garbled output. An accurate conclusion may be: **"Gzip decoding error confirmed at Java client; upstream truncation versus double-decompression not yet distinguished."**

## 18. Runbook for Investigating Encoding, Compression, and Version Issues

### 18.1. Step 0 — Define Scope and Risk

Record:

- Route/method and intended user action.
- Client/SDK/browser/JDK/cURL version.
- Environment/zone/edge/PoP/tenant scope.
- UTC timestamp and request/trace IDs.
- Actual received HTTP status or exception category if no response arrived.
- Any risk of token/PII leakage or duplicate POST side effects?
- Are you targeting an authorized endpoint?

Never test with real tokens and paste raw HAR/traces into tickets. Use **sandbox test vectors** for compressed/encoded bytes whenever possible.

### 18.2. Step 1 — Capture One Failing Sample and One Passing Control

```text
Failure:
  Java11 GET /v1/catalog
  HTTP/2, br response, decoder error
  req-82e1, 10:01Z

Control:
  Browser GET /v1/catalog
  HTTP/3, br response, parse OK
  req-82e2, 10:02Z
```

Compare:

- Actual `Accept-Encoding` per client.
- `Content-Encoding` and `Content-Type`.
- Encoded/decoded body sizes at each boundary.
- Cache hit/miss and `ETag`.
- Protocol/hop path.
- Body completion/stream resets.
- Decoder implementation/config.

Never conclude "different client = different charset" when **cache, proxy, or content coding** differs.

### 18.3. Step 2 — Verify Whether a Real HTTP Response Arrived

If a DNS/TCP/TLS/QUIC exception happened **pre-response**, do not debug JSON/gzip first. Gather connection/TLS/ALPN/QUIC phase evidence. Once a status exists:

- `1xx`: informational; wait for final response semantics.
- `2xx`: check media type, coding, and body completion.
- `3xx`: capture redirect chain and per-hop protocols.
- `4xx`: authentication, authorization, request representation, negotiation, or policy.
- `5xx`: identify response emitter and upstream evidence.

Never confuse cURL exit codes with HTTP status codes.

### 18.4. Step 3 — Build a Two-Sided Header Table

| Comparison item | Request | Response |
|---|---|---|
| URI/route | Scheme, host, port, route template | Sanitized redirect `Location` |
| Media | `Accept`, `Content-Type` if request has body | `Content-Type`/charset |
| Content coding | `Accept-Encoding`, `Content-Encoding` if compressed request | `Content-Encoding` |
| Size/framing | `Content-Length`/transfer mode if present | `Content-Length`, actual bytes, completion |
| Cache | `If-None-Match`, `Cache-Control` | `ETag`, `Vary`, `Age`, `Cache-Control` |
| Protocol | Actual request version, ALPN | Actual response version |
| Tracing | Validated request ID/trace context | Safe correlation fields |

If server logs lack `Accept-Encoding` while the client claims it sent one, check **proxy stripping/translation** before altering app code based solely on source.

### 18.5. Step 4 — Identify Transformation Boundaries

```text
Origin JSON UTF-8 identity
       |
       v
Gateway (may compress)
       |
       v
CDN (may transcode/serve cache variant)
       |
       v
Browser/SDK (may auto-decompress)
       |
       v
App decoder/parser
```

Collect telemetry **before and after** each transformation where supported, including:

- Input/output codings.
- Input/output bytes.
- Encode/decode CPU time and errors.
- Updated `Content-Length`/`ETag`/`Vary`.
- HTTP version per connection.
- Stream completion.

If a boundary lacks visibility, log an **evidence gap** and design a sandbox reproduction; never invent numbers to fill gaps.

### 18.6. Step 5 — Prefer Reversible Changes

| Confirmed evidence | Change to consider | Avoid |
|---|---|---|
| Java lacks Brotli decode | Pick a supported coding or add a controlled decoder | Parsing raw `br` as UTF-8 |
| Double-decompression | Decode once; adjust interceptor/SDK | Disabling TLS or changing JSON schema |
| Charset mismatch | Fix encoder/decoder/media-type contract | Guess-decoding multiple times |
| Wrong CDN cache variant | Fix `Vary`/cache key/transforms | Sharing one strong ETag across byte-distinct variants |
| Wrong `Content-Length` | Let the HTTP stack compute bytes/framing | Using `String.length()` |
| Unexpected h2 → h1 fallback | Inspect ALPN/proxy/server support | Claiming MITM without proof |
| HTTP/2 `RST_STREAM` | Fix the resetting hop, stream limits/lifecycle | Merely raising JSON parser timeout |
| h3 QUIC unavailable | Inspect UDP path/`Alt-Svc`/fallback policy | Disabling certificate checks |
| Decompression bomb | Cap encoded/decoded bytes and budgets | Trusting small `Content-Length` as safe |
| `HEAD`/`304` EOF parse | Fix bodyless response branch | Forcing origin to stuff JSON into `304` |

Change production config only with authorization and change-control approval; record rollback plans and impact on cached variants/older clients.

### 18.7. Step 6 — Verify with a Controlled Matrix

| Test | Requirement | Expected evidence |
|---|---|---|
| identity JSON | `Accept-Encoding: identity` | No content coding; UTF-8/schema parse OK |
| gzip JSON | `Accept-Encoding: gzip` | Gzip/decoded bytes, checksum/stream completion |
| br JSON | Client supports `br` | Parse OK, transfer size/latency |
| Unsupported coding | Client lacks coding | Server picks valid coding or semantic negotiation error |
| HEAD/204/304 | No response content | Client skips JSON parsing |
| h1/h2 | Client and edge support | Actual version recorded accurately |
| h3 | Client/UDP/edge support | Actual h3 or verified fallback |
| Redirect 1–2 hops | Allowed hops | Method, origin, protocol, auth forwarding accurate |
| CDN hit/miss | Same payload & variant | `Vary`/`ETag`/key accurate; no data leaks |
| Truncated body sandbox | Simulated stream reset | `body-completed=false`; partial JSON never saved |

Each test should log **status, actual version, request/response codings, encoded/decoded lengths where measurable, completion, latency, and request ID**, plus expected error cases. Never use one passing request as proof every region/client is fixed.

### 18.8. Step 7 — Report Confidence Explicitly

Sample report:

```text
Confirmed:
  Edge serves Brotli variant to a client that requested identity.

Evidence:
  Client request Accept-Encoding=identity,
  Edge response Content-Encoding=br,
  CDN cache hit, matching request ID and variant key mismatch.

Likely root cause:
  CDN cache key does not distinguish Accept-Encoding.

Unknown:
  Whether origin also emits incorrect Vary.

Mitigation:
  Correct cache selection, invalidate affected entries under policy.

Verification:
  Identity/gzip/br test matrix, cache-hit paths, HTTP/2/3,
  cross-tenant isolation, error rate and full-body completion.
```

Explicitly mark **confirmed / probable / unknown** instead of declaring "root cause" from a single header field.

## 19. Practice Scenarios: Character Encoding, Compression, or Protocol Version?

For each scenario, state the **most likely failing layer**, **two pieces of evidence to inspect**, and **one action to avoid**. Answers at the end give sample investigative directions; live systems still require real telemetry to confirm.

### A — UTF-8 and Byte Length

```text
Server sends: Xin chào
Charset: UTF-8
Developer uses Java String.length() as Content-Length.
```

**Question:** How many bytes must `Content-Length` be, and why?

### B — Emoji in a Java String

```java
String x = "🙂";
System.out.println(x.length());
System.out.println(x.getBytes(StandardCharsets.UTF_8).length);
```

**Question:** What are the two printed results, and what does each measure?

### C — Mojibake

```text
Original: Xin chào
Displayed: Xin chÃ o
HTTP 200, Content-Type: text/plain; charset=utf-8
```

**Question:** Which layer most likely failed?

### D — Replacement Character

```text
Response Content-Length: 9000
Client receives 8999 bytes then stream reset
Text ends with �
```

**Question:** Why shouldn't you immediately conclude "wrong charset"?

### E — UTF-16 JSON on a Public API

```text
Content-Type: application/json
Body bytes encoded as UTF-16LE, no proper agreement.
```

**Question:** Which standard should interoperable JSON systems follow?

### F — Gzip Header with Identity Body

```text
HTTP 200
Content-Encoding: gzip
Body begins with ASCII '{'
Gzip decoder: invalid header
```

**Question:** What evidence separates a wrong header from double-decompression?

### G — Missing Header, Gzip Body

```text
HTTP 200
Content-Encoding absent
Body first bytes 1F 8B
JSON parser fails
```

**Question:** Where lies the fault if the bytes are truly gzip?

### H — Gzip Checksum Failure

```text
Response gzip, header valid
Decoder fails CRC/trailer
Network stream was reset
```

**Question:** Why suspect stream truncation first?

### I — Double Compression

```text
Origin gzip JSON.
Proxy gzip again without updating Content-Encoding.
Client decompresses once -> still gzip bytes.
```

**Question:** How should the transformation pipeline be fixed?

### J — Brotli Fails Only in Java

```text
Browser response.json(): OK
Java library: unsupported Content-Encoding br
```

**Question:** Which headers and codec capabilities must be compared?

### K — Zstandard Negotiation

```text
Client advertises gzip only.
Gateway responds Content-Encoding: zstd.
```

**Question:** What kind of bug could this be?

### L — `Accept-Encoding` Without Compression

```http
Accept-Encoding: gzip, br

HTTP/1.1 200 OK
Content-Type: application/json

{"ok":true}
```

**Question:** Why is this not necessarily a bug?

### M — `q=0`

```http
Accept-Encoding: gzip;q=0, br;q=1
```

**Question:** What does `gzip;q=0` communicate?

### N — Two Codings

```http
Content-Encoding: gzip, br
```

**Question:** When decoding in proper coding order, which runs first?

### O — Compressed vs. Decoded Bytes

```text
Encoded body: 8 KiB gzip
Decoded JSON UTF-8: 46 KiB
Content-Length: 8192
```

**Question:** Does `Content-Length` describe the 46 KiB?

### P — Decompression Bomb

```text
Encoded request body: 400 KiB
Decoded bytes before abort: >3 GiB
```

**Question:** Why is checking `Content-Length` alone insufficient?

### Q — HTTP/1.1 Chunked

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked

5
hello
0

```

**Question:** Is `chunked` gzip? Why may `Content-Length` be absent?

### R — Conflicting Framing

```http
POST /import HTTP/1.1
Content-Length: 14
Transfer-Encoding: chunked

<BODY>
```

**Question:** Why is this a protocol security hazard?

### S — HTTP/2 DATA Reset

```text
Response :status=200
DATA received=1200 bytes
RST_STREAM before END_STREAM
```

**Question:** Can you record `body completed=true` merely from status 200?

### T — `HEAD` with `Content-Length`

```http
HEAD /catalog HTTP/1.1

HTTP/1.1 200 OK
Content-Length: 5000
```

**Question:** Should the client expect 5,000 body bytes?

### U — `304` and Gzip

```text
GET If-None-Match: "catalog-gzip-v2"
HTTP 304
Client tries to decompress empty response body
```

**Question:** What should the client do instead of decompressing a `304` body?

### V — `206` and Coded Representations

```text
Attempt 1 Range bytes 0-999 identity
Attempt 2 Range bytes 1000-1999 gzip
Client concatenates them
```

**Question:** Why will the file likely corrupt?

### W — HTTP/2 Preference

```text
Java HttpClient configured Version.HTTP_2
HttpResponse.version() -> HTTP_1_1
```

**Question:** What is the actual observation vs. merely a preference?

### X — ALPN

```text
Client offers h2,http/1.1
Server selects http/1.1
```

**Question:** Which HTTP version does this TLS connection use?

### Y — `Alt-Svc`

```http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"
```

**Question:** Did this response already use HTTP/3?

### Z — DevTools `h3`, Origin `h1`

```text
Browser Protocol=h3
Origin access log: HTTP/1.1
```

**Question:** At which hops must you gather version evidence?

### AA — HPACK

```text
HTTP/2 decoder reports COMPRESSION_ERROR
Content-Encoding: gzip is absent.
```

**Question:** Should you enable response-body gzip to fix it?

### AB — QPACK

```text
HTTP/3 stream fails while decoding field section.
JSON body was not delivered.
```

**Question:** Which layer is suspect? Can you call this a UTF-8 JSON error?

### AC — QUIC Handshake Fail

```text
QUIC handshake failure.
No :status field received.
```

**Question:** Did the origin return HTTP 503?

### AD — CONNECT HTTP/1.1, GET HTTP/2

```text
Forward proxy CONNECT responds HTTP/1.1 200.
Inner TLS negotiates ALPN h2.
GET receives HTTP/2 200.
```

**Question:** Do these three facts contradict one another?

### AE — Missing `Vary`

```text
Cache serves Brotli bytes for Accept-Encoding: identity.
Response lacks Vary: Accept-Encoding.
```

**Question:** What must you check on the cache?

### AF — Strong `ETag` Shared Between Gzip and Identity

```text
Identity and gzip representations use identical strong ETag.
Bytes are different.
```

**Question:** Why can this break byte-range and revalidation semantics?

### AG — `415` Importing a Compressed Body

```http
POST /import HTTP/1.1
Content-Type: application/json
Content-Encoding: br

<COMPRESSED_JSON>
```

**Question:** If the server does not support `br` request coding, which status can it return?

### AH — `406` from Media Type

```http
GET /orders/812 HTTP/1.1
Accept: application/xml
```

**Question:** If the API only offers JSON, which status applies? Is this a compression issue?

### AI — Redirect and Gzip

```text
GET old.example.test -> 302 new.example.test
Final 200 br over HTTP/3
Initial connection used HTTP/2
```

**Question:** Can you say the initial request used `h3`?

### AJ — CORS Preflight

```text
OPTIONS preflight -> 401
GET not sent by browser.
App reports "network error".
```

**Question:** Should you debug GET's gzip decoder?

### AK — Browser vs. Java Bytes

```text
Browser response.arrayBuffer() size: 12000
CDN wire bytes compressed: 3000
```

**Question:** Why can both numbers be simultaneously accurate?

### AL — TLS Encryption

```text
Content-Encoding: gzip
URL scheme: http
No TLS configured.
```

**Question:** Can an eavesdropper read the JSON?

### AM — Compression Side Channel

```text
Response mixes secret token and reflected attacker input.
Length changes with gzip compression.
```

**Question:** Why can this pose a security risk?

### AN — HTTP `200`, Business `PENDING`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"paymentState":"PENDING"}
```

**Question:** Does successful JSON parsing prove the payment completed?

### AO — Token in Diagnostic URL

```text
Support requests: "send curl -v with your real access_token in URL".
```

**Question:** Why refuse this, and what evidence should you provide instead?

### AP — Full URL in Metric Label

```text
http_request_duration{url="/orders/812?token=<SECRET>"}
```

**Question:** What are the problems with this log/metric?

### AQ — Trace Missing Span

```text
Client observes h2.
Trace UI has no CDN upstream span.
Sampling is 1%.
```

**Question:** Can you conclude the CDN never called the origin?

### AR — Higher TTFB

```text
Response gzip encoded 4 KiB vs identity 30 KiB.
TTFB gzip increased 250 ms.
Download time decreased 40 ms.
```

**Question:** Does a better compression ratio automatically yield lower total latency?

### AS — HTTP/3 Fails Only in the Office

```text
Home internet: h3 success.
Corporate network: fallback to h2; UDP/443 blocked.
```

**Question:** What evidence confirms fallback is due to network policy?

### AT — Client Auto-Decodes Twice Behind CDN

```text
CDN serves response with gzip.
HTTP SDK auto-decompresses.
Application decompresses again.
```

**Question:** At which boundary do you fix it, and why couldn't you tell from `Content-Encoding` alone?

### Answers and Explanations

1. **A:** `Xin chào` is 8 UTF-16 code units in Java and **9 UTF-8 bytes**. `Content-Length` counts bytes, not `String.length()`; the server must compute length after encoding and content coding.
2. **B:** `x.length() = 2` (UTF-16 surrogate pair), UTF-8 length is **4 bytes**. Code units, code points, and bytes can differ.
3. **C:** UTF-8 bytes were likely decoded as Windows-1252/Latin-1. Inspect actual bytes/charset/decoder; `200` does not prove decoding matched.
4. **D:** The body truncated 1 byte early on reset, likely mid-way through a UTF-8 multibyte sequence. Inspect declared/received bytes, stream completion, and decoder offset.
5. **E:** RFC 8259 mandates UTF-8 for interoperable JSON outside closed systems. Fix the serializer/content agreement rather than guessing UTF-16.
6. **F:** Compare raw vs decoded bytes at SDK boundaries and per-hop response headers. If already auto-decompressed before app decoding, that is double-decompression; if header is wrong pre-decode, that is a metadata mismatch.
7. **G:** If bytes are truly gzip without `Content-Encoding`, an origin/proxy/intermediary omitted the coding header or emitted raw bytes off-contract. Inspect transforms and metadata.
8. **H:** Stream resets drop the gzip trailer/checksum. Check reset codes, expected/received bytes, and upstream completion before blaming the compressor.
9. **I:** Never double-compress silently; the gateway must skip re-compressing or update the `Content-Encoding` chain and metadata. Pinpoint the exact transform boundary.
10. **J:** Compare `Accept-Encoding` and `Content-Encoding` across both clients, Java library Brotli support, auto-decompression, and cache variants; never feed raw `br` into UTF-8.
11. **K:** Response coding violates client acceptability; inspect gateway selection, client supported codings, and transforms. Do not blame JSON schema.
12. **L:** `Accept-Encoding` states acceptability, not a mandate to compress; servers may select `identity` per HTTP negotiation, thresholds, or config.
13. **M:** `gzip;q=0` declares gzip **unacceptable**; `br;q=1` is preferred. Never mistake `q` for compression ratio.
14. **N:** Decode **`br` first**, then **`gzip`**, because codings list the order applied (`gzip` then `br`).
15. **O:** No. When gzipped with valid `Content-Length`, 8,192 is the encoded bytes transferred on that hop; 46 KiB is the decompressed payload.
16. **P:** Tiny compressed lengths can expand enormously. Cap decoded bytes, CPU/time, and expansion ratio—not just `Content-Length`.
17. **Q:** Chunked is **HTTP/1.1 transfer framing**, not gzip. Chunk sizes/terminators delimit the body, so `Content-Length` need not appear.
18. **R:** Ambiguous `Content-Length` + `Transfer-Encoding` creates parser disagreements between intermediaries and origins, risking request smuggling. Never generate conflicting framing.
19. **S:** No. `200` headers arrived, yet the body failed mid-stream due to `RST_STREAM`. Log `headersReceived=true`, `bodyCompleted=false`, and the reset code.
20. **T:** No. HEAD sends no response content; `Content-Length` describes the corresponding GET representation without requiring body transfer on HEAD.
21. **U:** `304` has no body. Client/cache reuses its valid **stored representation** after revalidation instead of decompressing an empty `304` body.
22. **V:** The two ranges belong to **different selected representations** (encoded vs identity), so concatenating them corrupts the file. Keep `Content-Encoding`/validator/range semantics consistent.
23. **W:** `HTTP_2` is a preference, whereas `response.version() = HTTP_1_1` is the actual protocol observed on the connection. Check ALPN/proxies.
24. **X:** The server picked `http/1.1`, so that connection uses HTTP/1.1 once the handshake finishes.
25. **Y:** Not yet. The `HTTP/1.1` status line confirms that hop used h1; `Alt-Svc` merely advertises an alternative service for subsequent requests.
26. **Z:** Collect CDN edge listener version, CDN-to-gateway version, gateway-to-origin version, and per-hop request IDs/timestamps. Both readings can be completely consistent.
27. **AA:** No. HPACK decodes **HTTP/2 header blocks**, not gzipped bodies. Inspect protocol error, header-list size, and peer/server logs.
28. **AB:** QPACK/field section belongs to HTTP/3 headers; no JSON body was even delivered. Do not call an earlier header decoder failure a UTF-8 JSON error.
29. **AC:** No. Handshake failure before `:status` is a transport/protocol error; no HTTP `503` was observed.
30. **AD:** No. `CONNECT 200` is the proxy HTTP/1.1 exchange; inner TLS then negotiated `h2` for the GET.
31. **AE:** Inspect `Vary`/cache key/coding selection, edge transforms, and origin response; never serve `br` to an `identity`-only client when disallowed by contract.
32. **AF:** Because content-coded representations have different bytes, reusing a strong validator falsely asserts byte-level equivalence, breaking range and conditional requests.
33. **AG:** Likely `415 Unsupported Media Type` for unsupported request content coding per HTTP semantics/contract. Do not refresh access tokens.
34. **AH:** Likely `406` if no representation satisfies `Accept: application/xml` per API negotiation; this concerns media type, not gzip coding.
35. **AI:** No. The first hop used `h2`; the final hop used `h3`. Record per-hop actual versions and sanitized `Location`.
36. **AJ:** The GET never fired; investigate CORS preflight/`OPTIONS 401` and headers first, not GET's gzip decoder.
37. **AK:** The browser HTTP stack auto-decompressed 3 KiB encoded into 12 KiB decoded before `arrayBuffer()`, so both measurements are accurate at different boundaries.
38. **AL:** Gzip is not encryption. Over plaintext HTTP, anyone observing wire bytes can decompress and read the JSON. Use proper HTTPS/TLS.
39. **AM:** Compressed length can correlate attacker input with secrets under the right conditions. Threat-model compression side channels and avoid mixing reflected input with secrets.
40. **AN:** No. Successful HTTP 200 / JSON parsing only shows status retrieval succeeded; business execution remains `PENDING`.
41. **AO:** Raw tokens in URLs or verbose dumps leak through history, processes, logs, and tickets. Share request ID, status, safe challenge codes, route, actual version/coding/size, and permitted verifier metadata.
42. **AP:** Secret leakage and high-cardinality metric labels. Keep labels to route templates, status/version/coding buckets, and restrict request IDs to controlled logs/traces.
43. **AQ:** Not yet. 1% sampling or propagation/instrumentation gaps can omit spans; verify against gateway/origin logs and metrics.
44. **AR:** No. Encoding CPU/queueing raised TTFB by 250 ms while saving 40 ms of download; measure **end-to-end latency** and load.
45. **AS:** Collect QUIC handshake/fallback logs, UDP/443 network policy, actual `h3`/`h2` protocol, and browser/edge telemetry; do not treat `h2` fallback as an origin error.
46. **AT:** Recognize the SDK already decoded content coding; remove redundant application decompression or clarify pipeline ownership. The `Content-Encoding` header describes the wire hop, **not whether the SDK already decoded the bytes handed to app code**.

## 20. Checklist for Observing Encoding, Compression, and Protocol Versions

### 20.1. Know Which Layer "Encoding" Refers To

1. **Separate character encoding, content coding, transfer framing, URL encoding, header compression, and TLS encryption.**
2. **Never treat UTF-8 as gzip or Base64 as security encryption.**
3. **Never treat HPACK/QPACK as response-body `Content-Encoding`.**
4. **Never confuse `Content-Type` with `Content-Encoding`.**
5. **Never treat client-configured HTTP version as actual negotiated version.**
6. **Never use `String.length()` as `Content-Length` for UTF-8 text.**
7. **Distinguish byte count, code points, UTF-16 code units, and visible glyphs.**
8. **Maintain UTF-8 test vectors with Vietnamese, emoji, and combining marks** for charset debugging.
9. **Never guess-decode mojibake repeatedly by trial and error.**
10. **Preserve decoder error types and offsets, not just generic "JSON error."**

### 20.2. Content Negotiation and Decoding

11. **Record `Accept`, `Content-Type`, `Accept-Encoding`, and actual `Content-Encoding`.**
12. **Never assume the server compressed just because the client accepts gzip/br.**
13. **Follow HTTP grammar for q-values, wildcards, and `identity`** instead of ad-hoc parsing.
14. **Identify exact codecs supported by every client, proxy, and gateway.**
15. **Verify server support for request `Content-Encoding` before parsing bodies.**
16. **Decode stacked `Content-Encoding` in exact reverse order.**
17. **Know whether your SDK/browser auto-decompresses before decoding manually.**
18. **Never feed raw gzip/br/zstd bytes directly to a UTF-8 JSON parser.**
19. **Never run gzip decoders on already auto-decompressed bodies.**
20. **Measure encoded and decoded bytes separately where instrumentation exists.**
21. **Enforce caps on compressed bytes, decoded bytes, CPU/time, and JSON complexity.**
22. **Never treat a small `Content-Length` as proof of a small decoded payload.**
23. **Recognize gzip checksums as limited integrity checks, not authentication.**
24. **Assess compression side channels when mixing secrets with attacker input.**

### 20.3. Framing and Response Completion

25. **Count content bytes per hop; do not mix with framing/TLS overhead.**
26. **Compare `Content-Length` with actual bytes** when present and valid.
27. **Never treat missing `Content-Length` as an error when other valid framing is used.**
28. **Distinguish `Content-Encoding: gzip` from HTTP/1.1 `Transfer-Encoding: chunked`.**
29. **Never emit requests with conflicting `Content-Length` and `Transfer-Encoding`.**
30. **Check HTTP/2 `DATA`/`END_STREAM` and HTTP/3 stream completion.**
31. **Record `headersReceived` and `bodyCompleted` separately** to catch `200` followed by resets.
32. **Never parse bodies from `HEAD`, `204`, or `304`.**
33. **Never immediately blame JSON schemas for EOF caused by truncated streams.**
34. **Keep `Content-Encoding`, validators, and `Range` consistent when resuming downloads.**
35. **Never treat encoded byte offsets as decoded byte offsets.**

### 20.4. Actual HTTP Version and Per-Hop Topology

36. **Record actual HTTP version per request, not just the client preference.**
37. **For HTTPS HTTP/2, inspect negotiated TLS ALPN (`h2` vs `http/1.1`).**
38. **For HTTP/3, separate `Alt-Svc`/HTTPS RR advertisements from actual QUIC connections.**
39. **Never expect `101 Upgrade` for HTTP/2 over TLS ALPN.**
40. **Never expect reason phrases on HTTP/2 or HTTP/3 wires.**
41. **Read `:method`/`:scheme`/`:authority`/`:path`/`:status` pseudo-headers accurately.**
42. **Distinguish HTTP/2 HPACK from HTTP/3 QPACK.**
43. **Never tweak gzip bodies when a header-compression decoder fails.**
44. **Never label HTTP/2 `RST_STREAM` before `:status` as HTTP 500.**
45. **Never label QUIC handshake failures as HTTP 503 if no response arrived.**
46. **Separate client↔CDN, CDN↔gateway, and gateway↔origin versions.**
47. **Document TLS termination points and SNI/`Host`/`:authority` trust boundaries.**
48. **Never use `X-Forwarded-Proto` as proof of HTTP version.**
49. **Never treat HTTP/1.1 fallback as automatic proof of an incident or attack.**
50. **Remember standard Java 11 `HttpClient` API does not support HTTP/3.**

### 20.5. Caching, Redirects, and Browsers

51. **Configure `Vary: Accept-Encoding` properly when representation variants differ.**
52. **Keep `Content-Encoding`/`Content-Length`/`ETag` consistent when CDNs recompress.**
53. **Never share strong ETags across byte-distinct variants when it breaks byte equivalence.**
54. **Never treat `304` as an empty gzip body to decode.**
55. **Isolate private/authenticated caches by principal/tenant/policy.**
56. **Inspect `Age`/`Cache-Control`/`ETag`/`Vary`/cache key on wrong or stale bodies.**
57. **Record per-hop redirect status, sanitized `Location`, actual version, and coding.**
58. **Verify method, body, and `Authorization` forwarding on `307`/`308` redirects.**
59. **Never treat a final `200` HTML login page as API JSON success.**
60. **In browsers, inspect Protocol, Transferred/Resource sizes, and Timing in DevTools.**
61. **Never treat `Accept-Encoding` as an app-settable header in browser Fetch.**
62. **Separate fetch rejections from post-response body parse failures.**
63. **Inspect `OPTIONS` preflight separately from actual GET/POST on CORS failures.**
64. **Never cite browser-decoded `arrayBuffer()` as proof of raw network wire bytes.**

### 20.6. Safe Observability and Mitigation

65. **Collect route template, method, status, actual version, and coding** instead of secret-bearing full URLs.
66. **Never log `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, or signed URLs.**
67. **Never paste raw binary bodies/responses into tickets to "inspect gzip."**
68. **Log encoded/decoded sizes only when measured on the right decoder boundaries.**
69. **Keep metric labels bounded (version, coding, route, status, zone)—never user/order IDs.**
70. **Correlate logs–metrics–traces by request IDs and timestamps**, accounting for sampling and clock skew.
71. **Never assume a missing trace span proves a hop was not called.**
72. **Measure p95/p99, TTFB, transfer, decode/encode CPU, body completion, and error rate.**
73. **Never assume a high compression ratio improves user latency** if CPU/TTFB rises.
74. **Never use `curl --insecure`** to "verify" codec bugs.
75. **Never run production trace/verbose captures with credentials without a redaction policy.**
76. **Bound retries and enforce idempotency/reconciliation** for side-effecting POST/PATCH calls.
77. **Compare failing samples with passing controls** sharing payload, version, and cache controls.
78. **Form at least two hypotheses and distinguishing evidence** before picking root cause.
79. **Re-verify per client, per hop, per codec, and per version after fixes.**
80. **Report proven/probable/unknown honestly**, never fabricating missing data.

### 20.7. Quick Reference Sheet

```text
Vietnamese text becomes garbled characters:
  -> Content-Type/charset/UTF-8 bytes/decoder.

Gzip body looks like binary:
  -> Content-Encoding/Accept-Encoding/auto-decompression.

Gzip EOF after status 200:
  -> Content-Length/received bytes/stream reset/completion.

Header compression error on h2/h3:
  -> HPACK/QPACK and protocol fields, not JSON gzip.

Configured h2, actual h1:
  -> ALPN/endpoint/proxy fallback; check response.version() / curl version.

DevTools h3, origin h1:
  -> Protocol can change across CDN/gateway/origin.

Alt-Svc h3 yet still h2:
  -> Advertisement differs from actual QUIC connection.

304 has no body:
  -> Cache revalidation, not missing gzip bytes.

Cache serves wrong gzip/identity variant:
  -> Vary/ETag/cache key/Content-Encoding transforms.

POST times out after sending:
  -> Business commit state unknown; idempotency/reconcile.
```

**Conclusion:** Accurate diagnosis requires knowing **which charset encoded the data into bytes**, **which content coding was selected**, **whether the body was framed and delivered completely**, **which HTTP version each connection negotiated**, and **how TLS, proxies, caches, and CDNs transformed the message**. `Content-Type` describes media type, `Content-Encoding` describes representation coding, `Content-Length` counts bytes per HTTP semantics, and HPACK/QPACK and TLS belong to separate layers. A browser may auto-decompress Brotli while a Java client does not; the same URI can speak HTTP/3 to a CDN and HTTP/1.1 to the origin; a `200` response can still be truncated mid-body. Always collect **actual versions, normalized headers, measured encoded/decoded sizes, stream completion, cache/redirect chains, and correlated logs–metrics–traces** before concluding root cause. Change config only on evidence, protect credentials in every probe, and re-verify across **identity/gzip/br, HTTP/1.1–3, client variants, and every hop**.
