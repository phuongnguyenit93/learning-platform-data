# Content-Type, Content-Encoding, and Content-Language

When a client sends a request or a server returns a response, **the body alone does not fully describe how to interpret the bytes inside**. Some bytes are JSON, some are images, some content has been compressed with gzip, and some representations are written for Vietnamese readers. Three HTTP fields — `Content-Type`, `Content-Encoding`, and `Content-Language` — answer **three distinct questions** about content and *representation*.

This lesson belongs to the **HTTP Headers** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, aimed at understanding the HTTP request–response journey through URLs, methods, status codes, headers, bodies, protocol versions, and connections. Mastering this trio of fields helps properly handle bodies, content negotiation, caching, redirects, and transport errors when clients, servers, or proxies disagree on message meaning.

After this lesson, you will be able to:

- Distinguish **media type**, **content coding**, **representation language**, and **character encoding (charset)**.
- Read and construct `Content-Type` values with media type/subtype and parameters such as `charset` or `boundary`.
- Understand application and decoding order for `Content-Encoding`, calculate `Content-Length` over actual bytes, and distinguish it from `Transfer-Encoding`.
- Interpret `Content-Language` via language tags; relate it to `Accept-Language` and multi-language bodies.
- Combine `Accept`, `Accept-Encoding`, and `Accept-Language` with `Vary` and status `406` or `415` when debugging.
- Write Java code to read these fields and decode a gzip representation without guessing formats from URLs or filenames.

## 1. Three Fields, Three Independent Questions

Look at the headers of a response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Encoding: gzip
Content-Language: vi
Vary: Accept-Encoding, Accept-Language
~~~

This shows **only the status line and header fields** for illustration; it omits the header-end boundary, content framing, and gzip bytes.

| Field | Primary Question | Interpretation in Example |
|---|---|---|
| `Content-Type` | **What kind of data is this?** | The content is HTML, with text encoded in UTF-8 |
| `Content-Encoding` | **What content coding was applied to the representation?** | Content bytes are encoded/compressed with gzip; gzip decoding is needed to obtain the HTML |
| `Content-Language` | **Which readers/language is the representation intended for?** | The representation is primarily intended for Vietnamese readers |

These three pieces of information **do not substitute for one another**. `gzip` does not say the content is HTML or JSON. `vi` does not say bytes are UTF-8 encoded. And `text/html` does not prove the content is in Vietnamese.

A representation can perfectly well be **JSON + gzip + English**, or **uncompressed HTML + Vietnamese**. Even without `Content-Encoding`, requests/responses can still use `Content-Type` and `Content-Language`.

### 1.1. Body Processing Layers

Conceptually, receiving a response containing content can be pictured as:

~~~text
Bytes arrive at client per protocol framing
  → determine message boundaries / collect content bytes
  → decode Content-Encoding (if present)
  → determine media type and charset from Content-Type
  → interpret data structure: HTML, JSON, XML, image...
  → use Content-Language as language metadata
~~~

**The processing order cannot be reversed arbitrarily.** For instance, trying to parse JSON directly from gzip bytes will fail. Conversely, seeing `Content-Language: vi` does not mean you decode bytes with some “Vietnamese encoding”; you must check media type and charset.

### 1.2. Which Category Does This Trio Belong To?

Under HTTP semantics, these are **representation metadata fields**. They describe the representation attached to the message content in the current context and can be used in **both requests and responses**:

~~~http
POST /documents HTTP/1.1
Host: api.example
Content-Type: text/plain; charset=utf-8
Content-Language: vi
Content-Length: 5

Chào
~~~

The example body is the exact four characters `Chào` yet occupies **5 UTF-8 bytes** (C: 1, h: 1, à: 2, o: 1), assuming no trailing newline bytes are sent. In a request, the two fields describe **the content being sent to the server**. The subsequent response may carry a different `Content-Type` and `Content-Language` to describe **the content returned**.

> **Principle:** Do not call all three “response headers”. They describe the representation in whichever direction carries content, whether the message travels from client to server or vice versa.

## 2. Content-Type: Media Type of the Representation

`Content-Type` declares the **media type** of the representation. A media type typically has the structure:

~~~text
type "/" subtype *( ";" parameter )
~~~

Examples:

~~~http
Content-Type: application/json
Content-Type: text/html; charset=utf-8
Content-Type: image/png
Content-Type: application/problem+json
Content-Type: multipart/form-data; boundary=----LessonBoundary7
~~~

Within a specific message, `Content-Type` normally holds **one media type**, not a list of media types like `Accept`. Multiple conflicting `Content-Type` lines are not a valid way to say a body is “both JSON and HTML”.

### 2.1. Type and Subtype

| Example | Declared Data Kind | Processing Hint |
|---|---|---|
| `text/plain` | Plain text | Can be displayed as text; check charset |
| `text/html` | HTML | HTML parser/renderer under security policies |
| `application/json` | JSON | JSON parser, not HTML parser |
| `application/xml` | XML | Securely configured XML parser |
| `image/png` | PNG image | PNG image decoder |
| `application/pdf` | PDF | PDF reader |
| `application/octet-stream` | Generic byte stream | Do not arbitrarily guess a specific type |
| `application/problem+json` | JSON error details per Problem Details | JSON parser and corresponding schema |

A subtype can use a **structured syntax suffix** such as `+json`. This lets you recognize the underlying JSON structure of `application/problem+json`, yet does **not** mean all subtypes ending in `+json` share the same business schema.

Media type is not a compression format: `Content-Type: application/json` can appear alongside `Content-Encoding: gzip`. The media type remains JSON after decoding the content coding.

### 2.2. Case-Insensitive Media Type Names, Parameter Rules Preserved

~~~http
Content-Type: TEXT/HTML; CHARSET=UTF-8
~~~

As a media type, `TEXT/HTML` is equivalent to `text/html`; parameter name `CHARSET` is equivalent to `charset`. For charset, `UTF-8` is also the same character encoding name as `utf-8`. However, parameter values across *all* media types are **not** uniform in comparison rules; a parameter may contain a case-sensitive identifier.

Example `boundary` in multipart:

~~~http
Content-Type: multipart/form-data; boundary=----LessonBoundary7
~~~

The multipart body must use the **exact declared boundary value** (adding `--` per multipart syntax when forming delimiter lines). Do not convert the entire `Content-Type` value to lowercase, as doing so can corrupt the boundary and prevent the server from parsing parts.

### 2.3. What Is Charset? How Does It Differ from Language?

`charset` is a parameter on **certain media types** describing how characters are represented as bytes. It is not a separate HTTP field and **not a language**.

~~~http
Content-Type: text/plain; charset=utf-8
Content-Language: vi
~~~

- `charset=utf-8`: bytes must be decoded as UTF-8 to recover text characters.
- `Content-Language: vi`: text is intended for Vietnamese readers.

A Vietnamese document could also be a PNG image with text rendered as pixels, where `charset` has no meaning for the image bytes. Conversely, a UTF-8 document can contain English, Vietnamese, Japanese, or multiple languages simultaneously.

For **`application/json`**, JSON exchanged between systems must be UTF-8 encoded per RFC 8259. Do not assume arbitrary charsets can be used for JSON; the `application/json` media type definition also does not define a `charset` parameter that alters content interpretation. For other media types, follow that specific media type's rules.

### 2.4. Content-Type Alone Does Not Guarantee Valid Content

A server might send:

~~~http
Content-Type: application/json
~~~

while the actual body is an HTML error page or non-JSON bytes. The header is a **declaration of content type**, not proof that the bytes conform to a schema or grammar. Clients must still check status, content coding, parse the content, and validate input data.

**Do not guess media type solely from URL suffixes.** `/data.json` can return an error HTML page, `/download` can return a PDF, and a `204 No Content` response can have no body. Avoid assumptions based on filename extensions while ignoring headers/status and actual bytes.

In browsers, guessing media types (*content sniffing*) can cause security issues when untrusted content is treated as HTML/script. For appropriate responses, servers should declare an accurate `Content-Type` and can use `X-Content-Type-Options: nosniff` to restrict certain browser sniffing behaviors. `nosniff` does not replace data control and output handling policies.

## 3. Content-Encoding: Content Coding Applied to the Representation

`Content-Encoding` indicates the content coding(s) applied to the representation data. Content coding is commonly used to **compress** or transform a representation before transmission.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

These are only example fields; if an actual body follows, after the headers will be gzip bytes representing JSON, **not raw JSON text**.

### 3.1. Common Content Codings

| Value | Meaning | Notes |
|---|---|---|
| `gzip` | gzip format based on DEFLATE | Widely used for text content and APIs |
| `br` | Brotli content coding | Common for web assets and supporting clients |
| `deflate` | DEFLATE per HTTP content coding definition | Not identical to gzip despite sharing compression roots |
| `zstd` | Zstandard content coding | Must ensure both sender and receiver support it |

Content coding names are recognized case-insensitively per HTTP definition. However, **encoded bytes** are not text strings whose casing you can alter.

When **no content coding is applied**, normally **omit `Content-Encoding`**. `identity` appears specifically in `Accept-Encoding` grammar to denote no encoding; do not send `Content-Encoding: identity` as a default on every response.

### 3.2. With Multiple Coding Layers, Order Is Crucial

~~~http
Content-Type: application/json
Content-Encoding: gzip, br
~~~

Under HTTP semantics, codings are listed in **the order they were applied** to the representation: first gzip, then Brotli. The recipient must **decode in reverse order**:

~~~text
JSON bytes
   └─ apply gzip
         └─ apply br
               └─ send content bytes over HTTP

Received bytes
   └─ decode br
         └─ decode gzip
               └─ obtain JSON bytes to parse
~~~

If a client reads `gzip, br` and decodes gzip first, it will attempt to decode the wrong outer layer. Supporting multiple codings also does not mean blindly concatenating bytes or reordering the header to a preferred order.

In practice, servers usually pick one suitable coding. The `gzip, br` example above mainly clarifies the **ordering rule**, not a recommendation to nest compression in every application.

### 3.3. Content-Encoding Can Appear in Requests

A client can send a compressed body:

~~~http
POST /uploads HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 37

[37 hypothetical gzip bytes, not this literal text]
~~~

The snippet above is an **illustrative diagram, not a raw request you can send directly**: the bracketed body is a comment, not 37 real gzip bytes. In implementation, the client must produce real gzip bytes, measure the compressed length, and send them only when the server supports that content coding.

If the server does not support the media type or content coding of the **request content**, it may return `415 Unsupported Media Type`. Clients should not infer that just because they accept gzip responses, the endpoint automatically accepts gzip requests.

### 3.4. Content-Encoding Differs from `Transfer-Encoding`

This is a very common mistake when reading HTTP:

| Aspect | `Content-Encoding` | `Transfer-Encoding` |
|---|---|---|
| Describes | Coding bound to the **representation** | Transfer coding bound to **HTTP/1.1 message transmission** |
| Examples | `gzip`, `br` | `chunked` |
| Role | Client decodes to obtain representation data | HTTP parser determines framing/chunks and recovers content |
| Across proxies | Representation metadata; not stripped by default | Hop-specific transfer coding must be handled per protocol |
| HTTP/2, HTTP/3 | Can still carry `Content-Encoding` | Does not use `Transfer-Encoding: chunked` |

Illustrative HTTP/1.1 example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
~~~

There is no conflict: **JSON is gzipped into bytes**, and then the gzip bytes are **chunk-framed** over HTTP/1.1. The snippet omits the chunked body; a complete response needs a valid chunked body. The recipient must strip chunk framing, decompress gzip, and only then parse JSON.

`Transfer-Encoding` is an HTTP/1.1 mechanism and must not be copied verbatim as `Transfer-Encoding: chunked` into HTTP/2/3; those two protocols use DATA frames/streams to transport content.

## 4. Content-Language: Intended Language of the Representation

`Content-Language` describes the **natural language(s) of the intended audience** for the representation. It typically uses BCP 47 **language tags**, such as:

~~~http
Content-Language: vi
Content-Language: vi-VN
Content-Language: en-US
Content-Language: fr, en
~~~

A value containing multiple language tags may indicate the representation targets multiple reader groups. **Do not assume** each tag corresponds to a separate translation inside the same body, nor assume that having one tag forbids the body from containing phrases in another language.

### 4.1. Language and Region Codes Are Not Charsets

| Value | Reading |
|---|---|
| `vi` | Vietnamese in general |
| `vi-VN` | Vietnamese tag with Vietnam region |
| `en` | English in general |
| `en-GB` | English tag for United Kingdom region |
| `fr-CA` | French tag for Canada region |

A language tag is not a byte format. A response with `Content-Language: vi-VN` can still use `Content-Type: text/html; charset=utf-8`; and the content bytes can still be gzip-compressed if `Content-Encoding: gzip` is present.

Do not guess content language from a `.vn` host, user IP address, timezone, or charset; servers can serve international, multilingual, or account-configured content.

### 4.2. What If Content-Language Is Absent?

The **absence** of `Content-Language` does not guarantee the content is in English. It may indicate the author did not specify a target language, or the content is designed without being tied to a specific language group.

Do not automatically emit `Content-Language: en` just because the client omitted `Accept-Language`. The language **the server chose** and the language **the client preferred** are two distinct concepts.

### 4.3. Content-Language Differs from lang in HTML

~~~http
Content-Type: text/html; charset=utf-8
Content-Language: vi
~~~

~~~html
<!doctype html>
<html lang="vi">
  <body><p>Xin chào!</p></body>
</html>
~~~

The `Content-Language` header describes the intended audience/language of **the entire representation**. The HTML `lang` attribute helps describe the language of **content inside the document tree**, down to individual elements such as `<span lang="en">Hello</span>`. The two mechanisms complement each other, yet the header should not be treated as a full replacement for in-document annotations.

For JSON APIs, `Content-Language` can describe a Vietnamese message representation, yet **does not automatically translate key names** or translate every JSON string. The API contract determines keys/schemas and localized data fields.

## 5. Four Frequently Confused Concepts

| Concept | Example | Question |
|---|---|---|
| **Media type** | `application/json` | What format is the data? |
| **Charset** | `utf-8` | How are text bytes mapped to characters? |
| **Content coding** | `gzip` | What encoding/compression step was applied to the representation? |
| **Natural language** | `vi` | Which language/audience is the representation intended for? |

These are separate layers. A body containing the character `à`:

~~~http
Content-Type: text/plain; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
~~~

is transmitted as **gzip bytes**, so you cannot inspect raw wire bytes and directly count UTF-8 characters. After decompression, UTF-8 decoding produces text; from the language metadata, the application knows the representation is written for Vietnamese readers.

If an application reverses the order (`UTF-8 decode` before `gzip decode`) or uses `Content-Language` to pick a character encoding, garbled characters, parser errors, or unreadable messages easily occur.

## 6. Relationship with Accept, Accept-Encoding, and Accept-Language

The three `Content-*` fields describe the **actual representation**. The three `Accept*` fields in a request typically express **client preferences or capabilities for the response**.

| Request: Client Preference | Response: Description of Server Selection |
|---|---|
| `Accept: application/json, text/html;q=0.5` | `Content-Type: application/json` |
| `Accept-Encoding: gzip, br;q=0.8` | `Content-Encoding: gzip` |
| `Accept-Language: vi, en;q=0.6` | `Content-Language: vi` |

In `Accept*`, `q` is typically a **quality value** from 0 to 1; `0` indicates an unacceptable option within that field's rules. The server considers available representations, negotiation rules, and client preferences to select one. There is no guarantee the server will always pick the first option.

### 6.1. A Content Negotiation Round

The client sends:

~~~http
GET /guides/7 HTTP/1.1
Host: docs.example
Accept: text/html, application/json;q=0.6
Accept-Encoding: br, gzip;q=0.8
Accept-Language: vi, en;q=0.5

~~~

Suppose the server has Vietnamese HTML and can compress with Brotli; it chooses:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Encoding: br
Content-Language: vi
Vary: Accept, Accept-Encoding, Accept-Language
Cache-Control: public, max-age=120
~~~

This is **the status and header section**; a complete response also needs a boundary mechanism and Brotli bytes. `Vary` informs caches that representation selection depended on the `Accept`, `Accept-Encoding`, and `Accept-Language` request fields.

The relationship reads as:

1. Client **accepts** HTML or JSON, with HTML preferred in the example.
2. Client **accepts** Brotli or gzip, with Brotli having higher priority.
3. Client **prefers** Vietnamese, accepting English at lower priority.
4. Server **selects** Vietnamese HTML and Brotli content coding.
5. Caches must not reuse the Brotli-compressed Vietnamese copy for an incompatible request while ignoring `Vary` conditions.

### 6.2. What If the Server Has No Matching Option?

Suppose:

~~~http
GET /reports/7 HTTP/1.1
Host: api.example
Accept: application/xml

~~~

If the server only has a JSON representation and is unwilling to supply XML, it **may** return `406 Not Acceptable` per negotiation semantics. Do not claim the server is always forced to return `406`: HTTP permits certain other options depending on context and processing capabilities.

Conversely, when a client **uploads** a media type or content coding the server does not support:

~~~http
POST /reports HTTP/1.1
Host: api.example
Content-Type: application/x-example
Content-Length: 3

abc
~~~

The server may reject with `415 Unsupported Media Type`. This is an error with the **request content's format/coding**, distinct from `406`, which is failing to find an acceptable **response** representation.

If a request declares `application/json` yet the body is syntactically invalid JSON, the usual error may be `400 Bad Request` or a corresponding validation error, not automatically `415` — because the media type may be supported even when the inner payload is invalid.

### 6.3. `Accept-Encoding` Differs from Request `Content-Encoding`

~~~http
POST /events HTTP/1.1
Host: api.example
Accept-Encoding: gzip
Content-Type: application/json
Content-Encoding: br
~~~

This shows **only illustrative headers**, without framing/body.

`Accept-Encoding: gzip` says the client wants to receive a **gzip response**. `Content-Encoding: br` says **the request content is Brotli-encoded**. They can differ because they describe **two directions and two different decisions**. The server must still support decoding Brotli requests if it intends to process that body.

## 7. Caching, Vary, and Validators with Multiple Variants

Content negotiation directly affects caching. Suppose an origin has:

- Vietnamese HTML and English HTML.
- Each language has uncompressed, gzip, and Brotli versions.
- Same path `/manual`, yet variants differ in metadata and bytes.

A response might be:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Encoding, Accept-Language
ETag: "manual-vi-gzip-v3"
Cache-Control: public, max-age=600
~~~

If responses vary by `Accept-Encoding` and `Accept-Language`, caches need to inspect these request fields when reusing responses. `Vary` must reflect **the exact request fields that actually affected selection**; if `Accept` also affects media type, declare it when appropriate.

### 7.1. ETag of Compressed Variants

Suppose a JSON representation is sent in two forms:

~~~text
Variant A: Content-Encoding: gzip
Variant B: no Content-Encoding
~~~

The representation data bytes of the two variants **differ**. When using **strong entity tags**, the origin must ensure the same strong ETag does not identify two differing representation data byte sequences like these. An implementation can use distinct strong ETags for gzip and uncompressed copies, or use weak validators when appropriate to their semantics.

This matters for caching and range requests: never assume two variants share identical bytes or the same `Content-Length` simply because they yield identical text after decompression.

### 7.2. `304 Not Modified` Resends No Body

The client may send:

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept-Encoding: gzip
Accept-Language: vi
If-None-Match: "manual-vi-gzip-v3"

~~~

If the `If-None-Match` condition matches per `GET` semantics, the server may return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "manual-vi-gzip-v3"
Cache-Control: public, max-age=600
Vary: Accept-Encoding, Accept-Language

~~~

`304` **contains no response content** despite carrying cache metadata and validator fields. Caches can update metadata for the stored representation per the standard, rather than trying to decompress a new body from a `304` response.

Likewise, `HEAD` responses carry no response body, and `204 No Content` carries no content. Seeing `Content-Type` in some bodyless responses must not lead you to conclude bytes were sent; check **method, status, and HTTP rules**.

### 7.3. `Content-Language` Does Not Replace `Vary`

If a server returns `Content-Language: vi`, that describes **the selected representation**. It **does not automatically tell caches** that the response varies by request `Accept-Language`. For caches to differentiate requests based on fields affecting selection, declare an appropriate `Vary`.

Conversely, if the system always serves one representation regardless of `Accept-Language`, it need not emit `Vary: Accept-Language` just because the response has `Content-Language: vi`. `Vary` reflects the **variant selection mechanism**, rather than merely listing response metadata.

## 8. Content-Length and Compressed Byte Count

`Content-Length` describes the content byte count in permitted HTTP contexts. When `Content-Encoding` is applied, distinguish:

~~~text
Original UTF-8 content: 1200 bytes
      └─ apply gzip
Actual outgoing gzip bytes: 430 bytes (hypothetical number)
~~~

If an HTTP/1.1 response sends 430 gzip bytes and uses `Content-Length` to indicate length, the right value is **430**, not 1200:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
Content-Length: 430
~~~

The numbers merely illustrate a hypothetical compression; you cannot know the actual gzip size of a string by looking at the media type.

If HTTP/1.1 transmits using `Transfer-Encoding: chunked`, `Content-Length` must not be sent alongside it to govern framing as an equal alternative. HTTP/2/3 use stream framing, yet `Content-Length` (if present) must still match content bytes per protocol rules.

**Do not confuse byte size with character length:** `Chào` has 4 characters yet is 5 UTF-8 bytes; if gzipped further, the actual transmitted byte count changes again. Never add header sizes, chunk markers, or framing CRLFs into `Content-Length`.

## 9. Security and Robustness Bugs Involving the Trio

### 9.1. Wrong Media Type Causes Dangerous Content Interpretation

If an application lets users download an untrusted text file yet returns `Content-Type: text/html`, browsers may treat the content as HTML instead of plain text; depending on context, this can create injection/XSS risks. Choose the right media type and escape/sanitize output for how it is used.

Do not merely add `X-Content-Type-Options: nosniff` and neglect managing untrusted content. A download endpoint may need `Content-Disposition: attachment`, file-type controls, access restrictions, and an appropriate CSP policy.

### 9.2. Safe Decompression

Gzip/Brotli bytes can be small yet expand to massive sizes upon decompression. Servers or clients handling content from untrusted sources should enforce:

- Limits on compressed byte size, **decompressed** size, and reasonable expansion ratios per business needs.
- Limits on CPU time/resources, memory, and nested compression layers.
- Validation of supported codings, coding order, and CRC/format errors where applicable.
- Never parse JSON/XML before obtaining properly decoded data.

Mismatches between `Content-Encoding` and actual bytes can trigger `incorrect header check`, `unsupported content encoding`, or truncated/overflowed messages. These are **representation-processing errors**, even if users simply describe them as “the request failed”.

### 9.3. Compression and Sensitive Data

In certain response patterns, compressing **secrets together with attacker-controlled data** can create size-based information-leakage side channels. There is no need to disable gzip mechanically across every site, yet response flows mixing sensitive tokens/secrets with controllable data should be evaluated for compression side-channel risks in context.

### 9.4. Language Tags Are Not Authorization Policies

`Content-Language: vi` does not prove the recipient is Vietnamese, verify geographic region, or grant permission to read a resource. Never use language tags as legal proof or as the sole access-control rule; it is **representation metadata**.

## 10. Java Example: Create UTF-8 JSON Bytes, Gzip, Then Decode

To see the three distinct layers clearly without depending on a live server, the Java 11+ example below creates UTF-8 JSON, gzips it, and simulates response headers. It then decompresses and UTF-8 decodes:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.net.http.HttpHeaders;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public class RepresentationMetadataDemo {
    public static void main(String[] args) throws IOException {
        // 1) Logical data: JSON containing Vietnamese characters, UTF-8 encoded.
        String json = "{\"message\":\"Xin chào\"}";
        byte[] original = json.getBytes(StandardCharsets.UTF_8);

        // 2) Content-Encoding: gzip turns original into compressed bytes.
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(buffer)) {
            gzip.write(original);
        }
        byte[] transmittedContent = buffer.toByteArray();

        // 3) Metadata accompanying the representation, not the JSON content itself.
        HttpHeaders responseHeaders = HttpHeaders.of(
            Map.of(
                "Content-Type", List.of("application/json"),
                "Content-Encoding", List.of("gzip"),
                "Content-Language", List.of("vi"),
                "Content-Length",
                    List.of(Integer.toString(transmittedContent.length))
            ),
            (name, value) -> true
        );

        // 4) Header name lookup is case-insensitive.
        String mediaType = responseHeaders
            .firstValue("content-type").orElseThrow();
        String coding = responseHeaders
            .firstValue("CONTENT-ENCODING").orElse("");
        String language = responseHeaders
            .firstValue("content-language").orElse("(unspecified)");

        // 5) Strip Content-Encoding before interpreting JSON text.
        if (!coding.equalsIgnoreCase("gzip")) {
            throw new IllegalStateException("Example only supports gzip");
        }
        byte[] decoded;
        try (GZIPInputStream in = new GZIPInputStream(
                new ByteArrayInputStream(transmittedContent))) {
            decoded = in.readAllBytes();
        }

        String receivedJson = new String(decoded, StandardCharsets.UTF_8);
        System.out.println("Media type: " + mediaType);
        System.out.println("Language: " + language);
        System.out.println("Original bytes: " + original.length);
        System.out.println("Gzip bytes: " + transmittedContent.length);
        System.out.println(receivedJson);
    }
}
~~~

Points to note:

1. `application/json` states how to read the data **after decoding content coding**.
2. `gzip` states the transmitted bytes must be decompressed; `Content-Length` comes from the **actual gzip bytes**, not an upfront guess.
3. `vi` describes the representation language; it takes **no part** in decompression or UTF-8 decoding.
4. The program simulates `HttpHeaders` and **sends no HTTP requests**. When using a real `HttpClient`, read the library's contract and avoid double-decompressing if a layer already decoded content automatically.
5. The example only accepts gzip and calls `readAllBytes()` for small trusted data. For untrusted bytes, you must **cap decompressed size**, not buffer unboundedly in RAM.

### 10.1. When Calling Real APIs with HttpClient

A request can use:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example/guides/7"))
    .header("Accept", "application/json")
    .header("Accept-Encoding", "gzip")
    .header("Accept-Language", "vi, en;q=0.5")
    .GET()
    .build();
~~~

This snippet illustrates **constructing a request**; it executes no network connection. Upon receiving `HttpResponse<byte[]>`, inspect status, response headers, supported codings, and actual body. Whether a client library auto-decompresses must be verified per API/version and config; never assume all HTTP clients behave identically.

## 11. Debugging by Symptom

| Symptom | Fields to Check | Possible Cause | Resolution |
|---|---|---|---|
| JSON parser reports strange bytes at byte 0 | `Content-Type`, `Content-Encoding` | Actual body is gzip or an HTML error, not yet decoded/wrong type read | Check status, decompress properly, then parse per media type |
| Vietnamese text becomes garbled characters | `Content-Type` with `charset`, decompressed bytes | Wrong charset, decoded too early, or corrupted source data | Resolve coding first, then apply charset per media type |
| Browser downloads instead of rendering | `Content-Type`, `Content-Disposition` | Media type or download policy differs from expectation | Inspect both fields and browser policy |
| Response claims `gzip` yet fails decompression | `Content-Encoding`, body bytes | Body is not actually gzip or was decompressed/altered by proxy | Compare headers with bytes at each hop; fix intermediary |
| API returns `415` | Request `Content-Type`, `Content-Encoding` | Endpoint does not support the body's media type or coding | Send an accepted format or update server capabilities |
| API returns `406` | Request `Accept`/`Accept-Encoding`/`Accept-Language` | No acceptable response given current choices/capabilities | Inspect negotiation and available variants |
| English content appears despite `Accept-Language: vi` | Request `Accept-Language`; response `Content-Language` | Server lacks Vietnamese version or matching rules differ | Inspect resources, matching algorithm, and `Vary` |
| Cache returns wrong language or coding | `Vary`, `Content-Language`, `Content-Encoding` | Cache key ignores request fields affecting selection | Configure cache and `Vary` properly for negotiation |
| `Content-Length` mismatches after compression | `Content-Length`, `Content-Encoding`, framing | Used uncompressed size or proxy altered body without updating metadata | Measure actual bytes and handle framing per version |
| `304`/`HEAD` “has no JSON” | Method/status, `ETag`, `Content-Type` | This response carries no content | Do not attempt to read a body; use metadata per HTTP |

Recommended analysis workflow:

1. **Read method, URL, and status code first.** Determine whether a body is permitted to exist.
2. **Collect the actual received content bytes** per HTTP/1.1, HTTP/2, or HTTP/3; do not mix framing with representation data.
3. **Check `Content-Encoding`** and decode codings in reverse order.
4. **Check `Content-Type`**, media type, parameters/charset; parse body per known format and validate schema.
5. **Compare `Content-Language` against request `Accept-Language`** if business logic depends on language.
6. **Check `Vary`, cache, and proxies** if the same URL yields different results across users, browsers, or calls.
7. **Do not trust headers blindly**: validate bytes, cap decompression resources, and do not infer access rights from language tags.

## 12. Scenario Exercises with Solutions

### Exercise A — JSON or Gzip?

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
~~~

**Question:** Must the first content byte definitely be `{` or `[`?

**Solution:** No. The content bytes are gzip data. The client must decompress gzip before parsing JSON per `Content-Type`. The two fields describe two different layers.

### Exercise B — Vietnamese and UTF-8

~~~http
Content-Type: text/plain; charset=utf-8
Content-Language: vi
~~~

**Question:** Which field governs decoding bytes into characters, and which speaks about language?

**Solution:** `charset=utf-8` inside `Content-Type` governs character decoding. `Content-Language: vi` describes the representation's language. Do not swap these two values.

### Exercise C — Same Path, Two Language Choices

~~~http
GET /help HTTP/1.1
Host: docs.example
Accept-Language: vi

~~~

The server returns:

~~~http
HTTP/1.1 200 OK
Content-Language: vi
Vary: Accept-Language
~~~

**Question:** Why is `Vary` necessary if the server chooses a different copy for `Accept-Language: en`?

**Solution:** Caches need to know that response selection depended on the request's `Accept-Language`. `Content-Language` merely describes the selected copy; by itself it does not establish a cache-matching condition.

### Exercise D — Two Content Codings

~~~http
Content-Encoding: gzip, br
~~~

**Question:** Must received bytes be decoded with gzip or Brotli first?

**Solution:** **Brotli first, gzip second**. The list records the order of application, so decoding must proceed in reverse from the outermost layer inward.

### Exercise E — Computing Content-Length

A client sends the text body `Chào` in UTF-8, with no newline bytes or other content codings.

**Question:** Is `Content-Length` 4 or 5?

**Solution:** **5 bytes**. `Chào` has 4 characters, with `à` taking 2 bytes in UTF-8. HTTP counts content bytes rather than visible character count.

### Exercise F — `415` Differs from `406`

**Scenario 1:** A client `POST`s a body with `Content-Type: application/x-unknown`, yet the server only accepts JSON.

**Scenario 2:** A client `GET`s with `Accept: application/xml`, yet the server only has JSON and provides no XML representation.

**Solution:** Scenario 1 can result in **`415 Unsupported Media Type`** because the request content is unsupported. Scenario 2 can result in **`406 Not Acceptable`** because no response could be selected via negotiation. Do not confuse the body type the client **sends** with the response type the client **wants to receive**.

### Exercise G — Seeing Metadata in `304`

~~~http
HTTP/1.1 304 Not Modified
ETag: "manual-vi-gzip-v3"
Vary: Accept-Encoding, Accept-Language

~~~

**Question:** Can a new gzip body be read from this response?

**Solution:** No. `304` carries no content. It allows confirming/updating metadata for a cached representation per the standard, without resending gzip bytes.

### Exercise H — Content-Type Has Charset on JSON

~~~http
Content-Type: application/json; charset=iso-8859-1
~~~

**Question:** Should the client default to reading JSON as Latin-1 because of this string?

**Solution:** No. JSON exchanged between systems uses UTF-8 per RFC 8259; the `application/json` media type does not define a charset parameter with such effect. Parsers must follow the JSON specification while handling mismatched signals per application policy.

## 13. Principles to Remember

| Question | Answering Field | Do Not Confuse With |
|---|---|---|
| “Is the content HTML, JSON, or PDF?” | `Content-Type` | `Accept` — type the client wants to receive |
| “Have content bytes been gzip/Brotli encoded?” | `Content-Encoding` | `Accept-Encoding` — codings the client accepts |
| “Is the representation for Vietnamese readers?” | `Content-Language` | `Accept-Language` — language the client prefers |
| “Which encoding decodes text bytes?” | `charset` parameter of media type (when defined) | `Content-Language` |
| “How many bytes long is the HTTP/1.1 body?” | `Content-Length` or applicable message-framing rule | Character count or pre-compression size |
| “Does the response vary by Accept*?” | `Vary` naming the request fields affecting selection | Looking only at `Content-*` of one variant |
| “Is chunked the same as gzip?” | **No**: `Transfer-Encoding` differs from `Content-Encoding` | Confusing framing and content coding |

**Mental formula:** To read a body correctly, follow **method/status → content bytes/framing → Content-Encoding → Content-Type/charset → application data handling**; alongside this, use **Content-Language** to understand the representation's language and **Accept*/Vary** to understand why the server picked that variant.

## 14. Standards Documents for Reference

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): representation metadata, content, media types, content codings, language, content negotiation, status codes, and validators.
- [RFC 9110 — Content-Type, Section 8.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3), [Content-Encoding, Section 8.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.4), [Content-Language, Section 8.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.5).
- [RFC 9110 — Accept, Section 12.5.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.1), [Accept-Encoding, Section 12.5.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.3), [Accept-Language, Section 12.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.4).
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing, `Content-Length`, and `Transfer-Encoding`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): field blocks and stream framing replacing chunked.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Vary`, cache keys, validators, and freshness.
- [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html): UTF-8 for interchanged JSON and media type definition.
- [RFC 5646 — Tags for Identifying Languages](https://www.rfc-editor.org/rfc/rfc5646.html): syntax and usage of language tags (BCP 47).
- [IANA Media Types Registry](https://www.iana.org/assignments/media-types/media-types.xhtml) and [IANA HTTP Content Coding Registry](https://www.iana.org/assignments/http-parameters/http-parameters.xhtml): look up registered types/subtypes and content codings.
