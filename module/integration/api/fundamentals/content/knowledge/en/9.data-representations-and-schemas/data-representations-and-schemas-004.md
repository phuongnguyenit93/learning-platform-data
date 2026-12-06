# Encoding, Charset, and the Difference Between Content and How Content Is Transferred

## 1. An HTTP Message Has Multiple "Encoding" Layers

A sales system sends a delivery note with Vietnamese diacritics to a shipping system:

~~~json
{
  "orderId": "ord-501",
  "deliveryNote": "Giao hàng vào buổi chiều"
}
~~~

The sender states it sent **valid JSON**, yet the receiver reads garbled characters, fails to decompress the response, or cannot tell why the `Content-Length` header does not equal the JSON string length. These failures can originate at different layers:

- **Content/semantics:** `deliveryNote` is a delivery note; what business constraints apply?
- **Representation format:** is the structured data JSON, XML, CSV, an image, or a binary file?
- **Character encoding/charset:** how are Unicode characters represented as bytes, such as UTF-8?
- **Content coding:** was the representation compressed (e.g., `gzip`) before transmission?
- **Framing/transfer coding:** how is the message framed or chunked to travel across a connection?
- **Transport and protection:** what network connection carries HTTP, and is TLS protecting data in transit?

Calling all of these "encoding" makes it very easy for clients and servers to misread the contract. For instance, **UTF-8 is not gzip**, **gzip is not chunked**, **Base64 is not security encryption**, and **JSON is not a transport mechanism**.

In the **INTEGRATION_API_FUNDAMENTALS** module, API design is treated as building a **communication contract between systems**, spanning request–response, data and HTTP, errors, versioning, security, reliability, and performance. This lesson belongs to the chapter **"Data Representations and Schema Contracts"**: the goal is to properly understand how data is represented as bytes, transferred over HTTP, and restored into business data on the receiving side.

### After This Lesson, You Can

1. Distinguish **Unicode**, **charset**, **media type**, **content coding**, and **transfer framing**.
2. Explain why exchanging JSON between systems requires **UTF-8**, and why `Content-Type` cannot replace inspecting actual bytes.
3. Correctly read `Content-Type`, `Content-Encoding`, `Accept`, `Accept-Encoding`, `Content-Length`, `Transfer-Encoding`, and `Vary`.
4. Distinguish character-decoding errors from decompression errors, JSON syntax errors, and business data errors.
5. Design integration examples with compression, HTTP/1.1 chunked handling, security, and compatibility testing.

## 2. Layer Map from Business Object to Network Bytes

For example, an application has an order object. In a single HTTP call, data passes through these conceptual steps:

~~~text
Sender
[Business object]
      |
      | Choose schema and data format
      v
[JSON: {"note":"Xin chào"}]
      |
      | Encode characters as UTF-8
      v
[UTF-8 byte sequence]
      |
      | Content coding if chosen: gzip
      v
[gzip byte sequence]
      |
      | HTTP-version framing / transfer coding
      v
[HTTP message on connection; optionally protected by TLS]
      |
      v
Receiver
[Read framing / strip transfer coding]
      |
[Decode content coding: gunzip if Content-Encoding: gzip]
      |
[Decode UTF-8 bytes to text]
      |
[Parse JSON, validate schema and semantics]
      |
[Business object]
~~~

**Important distinction:** not every step is always present. An image or PDF file is binary content and has no step that "decodes the entire body into a UTF-8 string" before processing. A JSON response might not be compressed. HTTP/2 and HTTP/3 use their own framing and do not use HTTP/1.1's `Transfer-Encoding: chunked`.

| Layer | Question | Example | Related metadata/tools |
| --- | --- | --- | --- |
| **Schema/semantics** | Which fields exist, with what types and meanings? | `orderId` is a non-empty string | JSON Schema, OpenAPI, validation |
| **Media type** | What format is the content? | JSON, text, PDF | `Content-Type: application/json` |
| **Character encoding** | How do characters become bytes? | UTF-8 | `charset=utf-8` where the media type defines this parameter |
| **Content coding** | How are representation bytes further encoded/compressed? | gzip, br | `Content-Encoding`, `Accept-Encoding` |
| **Message/transport** | How is the content framed and sent? | HTTP/1.1 chunked; HTTP/2 DATA frames | `Transfer-Encoding` in HTTP/1.1, HTTP/2/3 framing |
| **Connection protection** | Who can read/modify data in transit? | TLS/HTTPS | TLS configuration, certificate validation |

In practice, one side works with **objects** while the other receives **bytes**. An agreement that merely says "returns JSON" omits essential details required to handle Unicode, content coding, and errors properly.

## 3. Unicode Does Not Equal UTF-8

### 3.1. Characters, Code Points, and Bytes

**Unicode** is a character representation system and code-point table enabling languages to share a unified text model. **UTF-8** is a mechanism that encodes Unicode into variable-length byte sequences.

Examples:

| Character | Unicode code point | UTF-8 bytes in hex |
| --- | --- | --- |
| `A` | U+0041 | `41` |
| `á` | U+00E1 | `C3 A1` |
| `ệ` | U+1EC7 | `E1 BB 87` |
| `😀` | U+1F600 | `F0 9F 98 80` |

Thus `"á"` occupies **two UTF-8 bytes**, not one byte. For the precomposed string `Việt`, the UTF-8 bytes are:

~~~text
V       i       ệ          t
56      69      E1 BB 87   74

=> 6 UTF-8 bytes for 4 visible characters.
~~~

Never take a programming language's `string.length` and treat it as the HTTP body byte length. Some languages count UTF-16 code units, some count code points, and users perceive *grapheme clusters*. **The byte length of outgoing content** must be determined after appropriate encoding.

### 3.2. What Is a Charset?

**Charset** in a media type parameter is the label identifying the **character encoding / rule for decoding bytes into characters** for formats that support a charset mechanism. Example:

~~~http
Content-Type: text/plain; charset=utf-8
~~~

The receiver knows the body is **plain text** and those text bytes are encoded in UTF-8.

Legacy systems may involve charsets like `iso-8859-1`, `windows-1252`, or `utf-16`. However, **do not arbitrarily use legacy charsets in new APIs**, especially with Vietnamese text and multi-platform integrations. Prefer UTF-8 whenever the format and partners support it.

**Remember:** `charset` is a metadata label; writing `charset=utf-8` **does not automatically turn** a body containing Windows-1252 bytes into valid UTF-8. The sender must emit the right bytes, and the receiver must decode them with the matching rules.

### 3.3. The Same Visible Character Can Have Different Unicode Sequences

An accented character can be represented as a precomposed character or a base character plus combining diacritic. For example, **á** can be:

- One code point **U+00E1**.
- Two code points **U+0061 U+0301**, namely `a` plus a combining acute accent.

These two strings look identical on screen yet **have different code-point and UTF-8 byte sequences**. This affects string comparison, search, data signatures, hashes, application-generated ETags, and business keys if no normalization rule exists.

When text is used for identifiers or matching, publish a **Unicode normalization** policy (such as NFC where appropriate). Never apply normalization blindly to digitally signed or hashed data without accounting for changes to the signed bytes.

## 4. Content-Type Describes Content Format, Not Packet Framing

The **`Content-Type`** header states the **media type of the representation**:

~~~http
Content-Type: application/json
~~~

~~~http
Content-Type: text/plain; charset=utf-8
~~~

~~~http
Content-Type: application/pdf
~~~

~~~http
Content-Type: image/png
~~~

~~~http
Content-Type: application/octet-stream
~~~

Different media types require **different parsing approaches**:

- `application/json`: decode JSON per JSON rules, then parse structured values.
- `text/plain; charset=utf-8`: decode text, do not automatically parse as JSON.
- `application/pdf`: preserve bytes and use a PDF parser; never call `UTF8.decode` on the whole file.
- `image/png`: binary data in an image format.
- `application/octet-stream`: generic binary bytes, usually requiring an additional contract to interpret content.

**`Content-Type` does not specify** how content is split across network packets, whether gzip is applied, or whether HTTP/1.1 or HTTP/2 is used. Those belong to other layers.

### 4.1. Why Does application/json Usually Not Need a Charset?

Under **RFC 8259**, JSON exchanged between systems outside a closed ecosystem **must be encoded in UTF-8**. The `application/json` media type registration **does not define a `charset` parameter**.

Therefore, the standard, concise declaration is:

~~~http
Content-Type: application/json
~~~

The sender must still emit the body in **UTF-8**. Some legacy frameworks or APIs send `application/json; charset=utf-8`; this occurs in practice for compatibility testing, yet the charset parameter **carries no additional standard semantics in the `application/json` registration**. Do not rely on adding `charset` to legitimize JSON encoded in UTF-16 or an arbitrary encoding.

Example valid JSON body exchanged between systems:

~~~json
{
  "customerName": "Nguyễn An",
  "note": "Giao trước 18 giờ"
}
~~~

Although shown cleanly in documentation, when transmitted over HTTP, non-ASCII characters must be encoded as UTF-8 bytes.

### 4.2. JSON Escapes Differ from Charset

These two JSON snippets represent the exact same string value after parsing:

~~~json
{"message":"Chào"}
~~~

~~~json
{"message":"Ch\u00e0o"}
~~~

In the second example, `\u00e0` is a **JSON syntax escape sequence**, not a charset name and not gzip. After parsing, both strings hold the same character `à`.

This also shows that **JSON can have two different byte representations even when parsed data is equivalent**. When using checksums, digital signatures, or strong ETags over byte representations, changing escapes or whitespace changes the bytes.

Per RFC 8259, implementations generating JSON for exchange between systems **must not prepend a UTF-8 BOM** to JSON text. Parsers may ignore a BOM instead of failing to improve compatibility, but new senders should not emit one.

### 4.3. Media Type Does Not Guarantee Schema Validity

A body `{"quantity":"abc"}` is **syntactically valid JSON** yet violates the contract if `quantity` must be a positive integer. Hence there are three separate checks:

1. **Decode:** do bytes match the expected character encoding?
2. **Parse:** is the body valid JSON syntax?
3. **Validate:** do values match the schema and business rules?

A request with the right `Content-Type` can still fail at parsing or validation.

## 5. Charset and Content-Language Are Two Different Pieces of Information

These two headers serve different purposes:

~~~http
Content-Type: text/plain; charset=utf-8
Content-Language: vi
~~~

- `charset=utf-8` tells **how to decode bytes into characters**.
- `Content-Language: vi` tells the **intended natural language of the content**, here Vietnamese.

A UTF-8 body can seamlessly contain Vietnamese, English, Japanese, and emoji simultaneously. UTF-8 does not "belong" to a single language.

Similarly:

- `Accept` indicates the **media types** the client is willing to receive, e.g., `application/json`.
- `Accept-Language` expresses **natural language preferences** for the representation, when supported by the server.
- `Accept-Encoding` concerns **content coding**, such as `gzip` or `br`, not character encoding.
- `Accept-Charset` exists in HTTP semantics but **is rarely used in modern JSON APIs**; do not confuse it with `Accept-Encoding`.

If an API serves both Vietnamese and English versions, caching must distinguish variants appropriately—such as using `Vary: Accept-Language` when that header actually influences the selected representation.

## 6. Content-Encoding: Compressing or Encoding a Representation Without Changing Media Type

Suppose a JSON response is fairly large. The server can **compress the representation bytes** with gzip before sending:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

These headers mean:

- **`Content-Type: application/json`**: after processing content codings, the content is JSON.
- **`Content-Encoding: gzip`**: the `gzip` content coding was applied to the representation; the receiver must decode gzip before parsing JSON.
- **`Vary: Accept-Encoding`**: the server's chosen representation depends on the request's `Accept-Encoding` header; caches must honor this per HTTP rules.

A proper client-side flow:

~~~text
HTTP response body (gzip bytes)
           |
           | gunzip per Content-Encoding
           v
JSON bytes (UTF-8)
           |
           | UTF-8 decode
           v
JSON text
           |
           | parse and validate
           v
Application object
~~~

**You cannot parse gzip bytes directly as UTF-8 JSON.** If your HTTP client library already decompressed the body automatically, the application layer **must not decompress it a second time**. Understand whether your library exposes the "raw" or "decoded" body and whether it adjusts metadata accordingly.

### 6.1. Accept-Encoding Expresses Client Capabilities

Example request:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Encoding: gzip, br
~~~

The client states it accepts **gzip or br content coding** under HTTP negotiation rules. The server may select a supported coding and announce it via `Content-Encoding`, or serve an uncoded representation per acceptance criteria. **Sending `Accept-Encoding` in a request does not guarantee the response will be compressed.**

Common names:

| Content coding | Meaning | What to know |
| --- | --- | --- |
| `gzip` | Compressed using gzip format | Common in HTTP |
| `br` | Brotli | Can be negotiated in HTTP |
| `deflate` | Deflate content coding per HTTP specification | Distinguish from arbitrary library naming |
| `identity` | No content coding applied | Useful when referencing unencoded bytes/ranges |

**Content coding is not security encryption.** gzip reduces bandwidth; it does not keep content confidential. Transport protection normally relies on **HTTPS/TLS**, paired with proper authentication and authorization.

### 6.2. Request Bodies Can Also Be Compressed

A client can send a gzipped request if the API **publishes support for it**:

~~~http
POST /v1/events/import HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Content-Encoding: gzip

[binary gzip payload representing UTF-8 JSON]
~~~

The bracketed line is an **illustrative notation**, not valid text HTTP payload syntax. In an actual request, the body consists of gzip binary bytes.

The server must:

1. Check authorization and size policies.
2. Confirm `Content-Encoding: gzip` is supported for the endpoint.
3. Decompress within resource bounds.
4. Decode UTF-8 and parse JSON.
5. Validate schema and execute business logic.

**Never assume every server accepts compressed requests** simply because the client can receive compressed responses. If request content coding is unsupported, the server can reject per contract, typically with **415 Unsupported Media Type**. APIs must clearly distinguish supported media types and content codings in both directions.

### 6.3. When Multiple Content Codings Are Applied

If a representation undergoes multiple content codings, `Content-Encoding` lists them **in the order applied**. The receiver must decode them **in reverse order**. In typical integrations, restrict to genuinely supported codings; do not invent ad-hoc rules about "which header appeared first" outside HTTP rules.

### 6.4. Compression Affects Content-Length and ETag

After gzip, the transmitted body bytes usually differ in size from the original UTF-8 JSON. In an HTTP/1.1 response with an accurate `Content-Length`, that number is the **length of the transmitted message content after content coding** (if any), not the JSON character count and not the decompressed size.

When offering both gzipped and uncompressed representations, the server must apply validators appropriate to **each selected representation**. Two representations whose bytes differ due to content coding **must not share the same strong ETag as though their bytes were identical**; use distinct ETags or weak validators per HTTP rules. When caches select content based on `Accept-Encoding`, `Vary: Accept-Encoding` is usually required.

## 7. Transfer-Encoding and Framing: Different from Content-Encoding

**Content coding** describes a transformation of the representation. **Transfer coding/framing** describes how content is sent within **a single message or over a single connection**.

In **HTTP/1.1**, `Transfer-Encoding: chunked` can be used to frame a body whose total length is not known upfront. Example:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

~~~

The example above is a **human-readable display** of the message; on the wire, chunk lines follow HTTP/1.1 CRLF syntax. The hex digits `4` and `5` are **chunk sizes in bytes**, and `0` marks the end of chunks; after removing chunk framing, the content is:

~~~text
Wikipedia
~~~

**Chunked does not change the meaning of `Content-Type: text/plain`.** Nor does it **compress** text. An HTTP/1.1 response can use gzip **and** chunked: after removing chunk framing, the receiver must still gunzip to obtain the original content bytes.

### 7.1. How Do Content-Encoding gzip and Transfer-Encoding chunked Differ?

| Property | `Content-Encoding: gzip` | `Transfer-Encoding: chunked` |
| --- | --- | --- |
| **Layer** | Representation content coding | HTTP/1.1 transfer coding / framing |
| **Purpose** | Usually reduces representation size | Splits body into chunks and marks message end |
| **Changes representation bytes?** | Yes, creates content-coded payload | Does not alter content meaning once framing is stripped |
| **Scope** | Representation metadata; can affect caches/ETags | Per-hop message transfer in HTTP/1.1 |
| **Header** | `Content-Encoding` | `Transfer-Encoding` |
| **In HTTP/2, HTTP/3** | Can use gzip if negotiated | **Does not use HTTP/1.1 chunked**; has its own framing |

Layers must be processed in proper order: **strip transfer framing** (if any), **decode content coding**, **decode characters**, then **parse the data format**.

### 7.2. HTTP/2 and HTTP/3 Do Not Use HTTP/1.1 Chunked

HTTP/2 transmits content using **DATA frames** within streams; HTTP/3 uses framing over QUIC. These versions **do not use HTTP/1.1's `Transfer-Encoding: chunked` header to split bodies**.

A gateway may translate requests/responses between HTTP/1.1 and HTTP/2/3. When a gateway receives HTTP/1.1 chunked and forwards over HTTP/2, it must handle framing translation; the end application should never treat chunk-size lines as business data. Conversely, an HTTP/2 application must not manually inject `Transfer-Encoding: chunked` thinking "streaming requires chunked."

HTTP/2 has special rules for `TE: trailers`, but that **does not** permit `Transfer-Encoding: chunked` as in HTTP/1.1.

### 7.3. Is Content-Length Still Needed When Streaming?

- In HTTP/1.1, length-determination mechanisms must stay consistent with framing. **Never send both `Content-Length` and `Transfer-Encoding: chunked`** as competing length indicators in the same message; this also creates request-smuggling risks.
- In HTTP/2 and HTTP/3, framing determines message boundaries; a valid `Content-Length` may describe the expected length, but it must match the transmitted data.
- **`Content-Length` measures bytes**, not JSON element counts, visible characters, or business resource size.

Never compute a Unicode string's length by character count and write that to `Content-Length`. Standard HTTP libraries normally handle framing and post-encoding byte counts.

## 8. Base64, Percent-Encoding, JSON Escaping, and TLS: Four Different Things

The word "encoding" is sometimes used for very different techniques. Distinguish their scopes clearly.

### 8.1. Base64: Turning Binary Bytes into Characters to Embed in Text

Base64 is a **binary-to-text encoding** mechanism, used for instance to place a small byte sequence inside a JSON field or a channel allowing only safe text characters:

~~~json
{
  "fileName": "icon.png",
  "dataBase64": "iVBORw0KGgoAAAANSUhEUg..."
}
~~~

The Base64 example above is an abbreviated illustrative string, **not a complete PNG file**.

Base64 typically increases size by roughly **one third** before metadata and provides no confidentiality. For large documents, sending a **binary body** with `application/octet-stream` or `multipart/form-data` per contract is usually more appropriate than embedding an entire file in JSON Base64.

**Base64 is not UTF-8**: Base64 encodes **bytes into ASCII characters**, whereas UTF-8 encodes **Unicode characters into bytes**.

### 8.2. Percent-Encoding: Characters in URIs, Not Body Encoding

URIs represent special bytes using `%HH`. For example, the character `á` has UTF-8 bytes `C3 A1`, so inside a UTF-8-encoded URI component it appears as:

~~~text
%C3%A1
~~~

When constructing URIs, percent-encode each **path/query component** according to the applicable rules; never run a blind encoding function over an entire URL in a way that alters `/`, `?`, or `&`. The `+` sign represents a space in certain form URL-encoded conventions, **not a universal replacement for spaces in all URIs**.

Never put tokens or sensitive data in query parameters merely because they are percent-encoded; that **is neither obfuscation nor security encryption**.

### 8.3. JSON Escaping: Representing Characters in JSON Syntax

In JSON, `"\n"` represents a newline character via an escape; `"\u00e1"` represents `á`. After parsing, the application receives the **string value**. These escape rules are distinct from charsets and HTTP content codings.

### 8.4. TLS: Transport Protection

**HTTPS/TLS** protects confidentiality and integrity of data **across the connection leg covered by TLS**, while authenticating endpoints according to certificate configuration. It **does not replace** resource authorization, validation, or policies against logging secrets. Data can still be compressed with gzip **inside** a TLS connection.

In certain scenarios where secret data is mixed with attacker-controlled input, compression can leak information through **ciphertext length**; evaluate side-channel risks instead of blindly enabling compression on every sensitive response.

## 9. End-to-End Example: Sending Vietnamese JSON with gzip

Suppose system A sends an order event to B. A wants to transmit UTF-8 JSON with the body compressed using gzip to save bandwidth.

**Business object before serialization:**

~~~json
{
  "orderId": "ord-501",
  "status": "READY",
  "note": "Giao buổi chiều"
}
~~~

**Request creation flow:**

~~~text
Object
   |
Serialize JSON (schema-valid)
   |
Encode UTF-8 -> JSON bytes
   |
gzip -> compressed bytes
   |
Set headers:
  Content-Type: application/json
  Content-Encoding: gzip
   |
HTTP library sends body bytes via HTTP-version framing
~~~

Example request headers:

~~~http
POST /v1/order-events HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Content-Encoding: gzip
Accept: application/json
Accept-Encoding: gzip

[request body: gzip bytes of UTF-8 JSON, not printable text]
~~~

The bracketed line is only an explanatory note; the real body is **binary bytes**. The client or HTTP library must determine framing and actual body size. Server B should only accept this form if the endpoint explicitly agrees to support **gzipped requests**.

**Server B processing:**

1. Receive message and extract body bytes per HTTP framing.
2. Authenticate caller, check permissions, and enforce appropriate size limits.
3. Inspect `Content-Encoding`; if permitted, decompress gzip once.
4. Decode JSON bytes as UTF-8, rejecting invalid byte sequences.
5. Parse JSON syntax.
6. Validate schema: `orderId` non-empty, `status` within allowed set, `note` within length limits.
7. Execute business logic and return response per contract; response may be independently compressed if accepted by client.

**Separate both directions:** `Content-Encoding: gzip` on the **request** describes the body A sends. `Accept-Encoding: gzip` on the **request** describes the response body A **can receive**. B might support one direction and not the other; these two headers are never interchangeable.

## 10. Common Errors and How to Pinpoint the Root-Cause Layer

| Symptom | Likely cause | How to inspect |
| --- | --- | --- |
| Vietnamese letters turn into `Ã¡` or garbled glyphs | Decoding UTF-8 using another charset | Inspect raw bytes and decoding path; avoid double-decoding |
| Replacement character `�` appears | Invalid bytes or decoder substituting U+FFFD | Check original encoding, safe error logs, and byte handling |
| JSON parse fails despite JSON Content-Type | Body is not JSON, wrong decoding, or parser received gzip bytes | Check `Content-Encoding`, actual charset, then syntax |
| Library reports "not in gzip format" | Wrong gzip header, altered body, or double decompression | Check raw vs decoded body from HTTP library |
| `Content-Length` does not match `string.length` | Counting characters instead of UTF-8 bytes or ignoring compression | Compute from encoded and content-coded bytes |
| Client sees lines `4`, `Wiki` in body | Treating HTTP/1.1 chunked framing as application data | Let the HTTP stack strip framing |
| Endpoint returns 415 | Request media type or content coding not supported | Compare against `Content-Type`/`Content-Encoding` contract |
| Endpoint returns 406 | Server cannot provide a representation matching Accept/negotiation | Align `Accept` with API contract |
| Gzipped response displays garbage characters | `Content-Encoding` not handled properly | Check whether client library auto-decompresses |
| Memory spikes when receiving small gzip payload | Gzip expands into huge data volume | Enforce decompressed size limits |
| Vietnamese string comparisons fail | Different Unicode normalization forms | Standardize NFC policy or appropriate comparison rules |
| Cache confuses gzipped and uncompressed versions | Missing/unhandled `Vary` or variant validator | Check `Vary: Accept-Encoding` and ETag |
| HTTP/2 reports protocol error when sending chunked | Invalid `Transfer-Encoding: chunked` header in HTTP/2 | Let HTTP/2 framing manage body boundaries |

### 10.1. Choosing HTTP Status Codes for Error Handling

There is no single fixed status for all "encoding" errors. Common choices:

- **400 Bad Request:** syntactically invalid bytes/request, unparseable JSON, or body violating published format rules, per contract.
- **415 Unsupported Media Type:** server does not support the request's media type or content coding.
- **422 Unprocessable Content:** valid syntax, but data fails semantic/schema constraints when the API follows this convention.
- **406 Not Acceptable:** no representation meets the client's content negotiation request and the server does not return a default representation.
- **413 Content Too Large:** request content exceeds server-permitted size limits.
- **500/502/503:** server/gateway failures; never use these to mask clearly identifiable request errors.

Clients must never infinitely retry deterministic errors like unsupported charsets or malformed JSON bodies. Return stable error codes and remediation hints without exposing sensitive data.

## 11. Security and Reliability When Handling Encoding Layers

Many security flaws arise when **components interpret the body differently**:

1. **Do not treat `Content-Type` as proof of safety.** Headers are declared by the sender; the server must validate syntax and schema before use.
2. **Limit both compressed and decompressed sizes.** A tiny gzip payload can expand enormously (*decompression bomb*).
3. **Avoid unintended multiple decoding or normalization passes.** Security filters and application logic must agree on handling percent-encoding, Unicode, and paths.
4. **Never manually parse HTTP framing with string operations** when standard HTTP libraries exist. Framing mismatches between proxies and origins create request-smuggling risks.
5. **Bound CPU, time, and decompression ratios.** Compression/decompression consumes resources; systems need timeouts and performance monitoring.
6. **Enforce authorization after parsing.** Valid JSON and properly decompressed bodies do not prove the caller is authorized to act on a resource.
7. **Do not log raw tokens, sensitive data, or huge bodies.** Traces should capture safe metadata such as request ID, media type, coding, size, and error codes.
8. **When verifying signatures or checksums, agree on the exact bytes signed.** Unicode normalization, JSON whitespace changes, compression, or decompression can alter byte sequences.
9. **Use HTTPS and verify certificates**; never treat gzip, Base64, or percent-encoding as confidentiality mechanisms.

A sound design cleanly separates layers so each layer **decodes exactly once** and hands typed output to the next layer.

## 12. Choosing Format and Transfer Style by Integration Need

| Need | Suitable media type/representation | Charset/content coding | Notes |
| --- | --- | --- | --- |
| Order object with clear fields | `application/json` | UTF-8 JSON; gzip if negotiated/supported | Stable schemas, numbers, and identifiers |
| Plain-text notice | `text/plain; charset=utf-8` | UTF-8, gzip when worthwhile | Do not auto-parse as JSON |
| CSV report download | `text/csv` per contract | Publish explicit charset/CSV format, prefer UTF-8 | Agree on separator, quotes, newlines, BOM, locale |
| PDF file | `application/pdf` | Do not decode entire body as UTF-8 | Handle as bytes and validate file |
| PNG image | `image/png` | Binary content | Already internally compressed; extra gzip rarely helps |
| File upload with metadata | `multipart/form-data` | Per part; boundary defined in media type | Enforce size and file-type controls |
| Long data stream | Media type matching actual payload | Appropriate HTTP/1.1 or HTTP/2/3 framing | Do not equate streaming with chunked |
| Sensitive data | Per business format | Consider restricting cache/compression, HTTPS/TLS | Manage side-channels, authentication, permissions |

Remember: **business content** and **transfer mechanics** can evolve independently, yet changes can still affect clients. Switching from uncompressed UTF-8 JSON to gzipped UTF-8 JSON with proper `Content-Encoding` and gzip-capable clients can preserve the schema, yet still requires testing libraries, proxies, and decompression limits.

## 13. Practical Scenario: Debugging "Corrupted Vietnamese JSON"

System A sends orders to B using JSON. A logs "sent `{"note":"Giao sáng"}`," yet B stores corrupted diacritics. The integration team must avoid knee-jerk fixes like "add `charset=utf-8` everywhere" without inspecting actual bytes.

### 13.1. Diagnostic Workflow

**Step 1 — confirm the contract:** the endpoint accepts `application/json`, requires UTF-8 JSON; does it permit `gzip` requests?

**Step 2 — inspect request metadata:** check `Content-Type`, `Content-Encoding`, HTTP version, and the sending library. Never confuse `Accept-Encoding` with `Content-Encoding`.

**Step 3 — inspect actual bytes:** if authorized to inspect a safe sample, check the bytes representing accented characters; for instance, `á` in UTF-8 is `C3 A1`. Do not rely solely on logs auto-decoded by tooling.

**Step 4 — verify decoding order:** if the body is gzipped, decompress gzip; then decode UTF-8 exactly once; then parse JSON.

**Step 5 — inspect the data layer:** database columns, drivers, serializers, normalization, and log readers/writers can alter strings after JSON has already parsed cleanly.

**Step 6 — re-test with Vietnamese/emoji and other valid payloads:** compare parsed values against the source; do not check only HTTP status 200/201.

### 13.2. A Minimal Test Matrix

| Case | Expected check |
| --- | --- |
| UTF-8 JSON with Vietnamese | Parses string accurately, preserving meaning |
| JSON with `\\u00e1` escape | Parses to the corresponding character value |
| JSON with invalid UTF-8 bytes | Does not silently produce corrupted data; handled per contract |
| Syntactically invalid JSON | Clear error response, never treated as schema-valid |
| Unsupported Content-Type | `415` per contract |
| Supported gzip request | Decompressed once, parsed accurately |
| Gzip declared, non-gzip body | Rejected/logged properly, does not process bad data |
| Tiny compressed payload expanding hugely | Blocked at decompressed size limit |
| Response with `Content-Encoding: gzip` | Client library handles properly without double decompression |
| Same data, gzip vs identity response | Post-decode business values match, validators/caches aligned |
| HTTP/1.1 chunked | Receiver obtains exact body after stripping chunk framing |
| HTTP/2 or HTTP/3 | Does not rely on `Transfer-Encoding: chunked` |
| Two visually identical Unicode forms | Compared per published normalization policy |
| Missing or insufficient token | Data inaccessible even when JSON/encoding is valid |

## 14. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "UTF-8 is a compression method." | UTF-8 encodes Unicode characters into bytes |
| "JSON itself is a byte-transport mechanism." | JSON is a data format; HTTP transfers byte-encoded representations |
| "Having `Content-Type: application/json` guarantees valid UTF-8 body." | Header is only a declaration; sender must actually emit UTF-8 JSON |
| "JSON requires `charset=utf-8` to be valid." | `application/json` defines no charset parameter; interoperable JSON uses UTF-8 per RFC 8259 |
| "Accented characters take one byte." | UTF-8 is variable-length, 1 to 4 bytes per code point |
| "`Content-Encoding: gzip` turns JSON into a gzip file format." | Media type still states the content after decoding is JSON |
| "`Accept-Encoding` and `Content-Encoding` are the same." | One states accepted codings; the other states the coding applied to the body |
| "`Transfer-Encoding: chunked` is like gzip compression." | Chunked is HTTP/1.1 framing, not data compression |
| "HTTP/2 also uses `Transfer-Encoding: chunked`." | HTTP/2/3 have their own framing |
| "`Content-Length` equals application string length." | It measures message content bytes in the HTTP context |
| "Base64 secures files." | Base64 is not encryption |
| "Percent-encoding makes tokens in URLs safe." | URIs can still appear in logs, history, or analytics |
| "If JSON parses, the schema is valid." | Syntax parsing differs from data/domain validation |
| "All charset errors return the same status." | Status depends on media type, syntax, and error contract |
| "Smaller compression is always better." | Must weigh CPU, security, payload size, and caching |
| "Visually identical text has identical bytes." | Unicode normalization, escaping, and charset may differ |

## 15. Self-Check Questions

**Question 1.** Does `Content-Type: application/json` with `Content-Encoding: gzip` mean the body is plain JSON text ready to parse immediately?

**Answer:** No. The body contains gzip-compressed representation bytes; content coding must be decoded first, then UTF-8 decoded, then JSON parsed.

**Question 2.** The character `á` has Unicode code point U+00E1. Why can't `Content-Length` of a body containing it be inferred from character count?

**Answer:** Because UTF-8 encodes `á` as two bytes `C3 A1`. `Content-Length` reflects transmitted bytes and can also change when gzip is applied.

**Question 3.** A receiver fails when processing an HTTP/2 response carrying `Transfer-Encoding: chunked`. What is the design bug?

**Answer:** HTTP/2 uses its own framing, not HTTP/1.1's chunked transfer coding. Let the version-appropriate HTTP stack manage framing.

**Question 4.** A client sends `Accept-Encoding: gzip`, yet the response has no `Content-Encoding`. Did the server necessarily do something wrong?

**Answer:** No. The request header advertises accepted capability/preference, not a mandate that every response be compressed; negotiation and contract terms also apply.

**Question 5.** A PDF file is sent with `Content-Type: application/pdf`. Should the entire body be decoded as UTF-8 before saving?

**Answer:** No. PDF is a binary format; handle and store the exact bytes per contract.

**Question 6.** Two JSON payloads carry identical parsed data, one using `á` and the other using `\\u00e1`. Do they always share identical bytes and strong ETags?

**Answer:** No. Byte representations can differ due to escaping; a strong ETag must reflect the selected representation rather than assuming parsed equivalence means identical bytes.

**Question 7.** A server accepts a 1 MB gzipped body without bounding decompressed size. What is the risk?

**Answer:** Decompression bombs or excessive resource consumption. Bound decompressed size, time, and CPU, with proper monitoring.

## 16. API Contract Checklist for Encoding and Transport

- [ ] Request and response **media types** are published accurately.
- [ ] For JSON exchanged between systems, serializers and parsers use **UTF-8** per RFC 8259.
- [ ] For other text media types, charset is defined per media type/contract rules.
- [ ] Accented characters, emoji, escapes, and normalization are tested, not only ASCII.
- [ ] **Schema validation**, **JSON parsing**, **UTF-8 decoding**, and **gzip decompression** are clearly separated.
- [ ] `Accept`, `Accept-Encoding`, `Content-Type`, and `Content-Encoding` are used in the proper direction.
- [ ] If the API accepts **gzipped requests**, compressed and decompressed size limits are enforced.
- [ ] If the API sends **gzip/br responses**, clients and proxies support it and caches handle `Vary` properly.
- [ ] `Content-Length` is based on actual content bytes, not character or element counts.
- [ ] HTTP/1.1 framing/chunked is handled by the HTTP stack, never confused with application data.
- [ ] HTTP/2/3 do not use HTTP/1.1's `Transfer-Encoding: chunked`.
- [ ] PDF/image/binary files are never force-decoded as UTF-8 text.
- [ ] Base64/percent-encoding are never treated as security mechanisms.
- [ ] Charset/coding/media type/schema errors use consistent status and error codes.
- [ ] HTTPS is used, permissions are enforced, secrets are kept out of logs, and decompression bombs are bounded.
- [ ] Before changing media type, charset, content coding, or deployment framing, test **old clients, proxies/gateways, caches, and compatibility**.

## 17. Key Takeaways

**Business content** comprises the values client and server must interpret identically. **Media type** states which format represents the content. **Charset/UTF-8** governs how characters become bytes. **Content-Encoding** describes representation coding (such as gzip compression). **Transfer-Encoding/framing** governs how messages are framed across a connection and depends on HTTP version. **TLS** protects transport; **Base64** or percent-encoding does not replace security.

Therefore, never say merely "the API sends JSON." Agree on **UTF-8 JSON, schema, `Content-Type`, supported content codings, error handling, and operational limits**. When every layer has clear responsibilities, integrators avoid garbled Vietnamese text, parse failures, wrong body lengths, double decompression, cache mismatches, and security risks as systems evolve.

**Guiding references:** RFC 8259 (*The JavaScript Object Notation Data Interchange Format*); RFC 9110 (*HTTP Semantics*); RFC 9112 (*HTTP/1.1*, message framing); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 3986 (*URI Generic Syntax*); RFC 9457 (*Problem Details for HTTP APIs*); Unicode Standard (UTF-8 and normalization). Endpoints, data, and policies in this lesson are educational examples, not universal default configurations for every API.
