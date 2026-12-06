# Content-Length: Byte Length and the Limits of Computing from Strings

## 1. The problem: why does the same content have a different character count and byte count?

A client sends JSON to an API:

```http
POST /v1/products HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Length: 22

{"name":"Sổ tay A5"}
```

When reading the body `{"name":"Sổ tay A5"}`, a learner may count **20 characters** and ask: "Why is `Content-Length` equal to **22**?" The answer: **HTTP cares about the number of bytes (octets) of the transmitted content, not the characters visible to a human reader.** The letter `ổ` takes 3 bytes in UTF-8, whereas many ASCII characters take only 1 byte.

The number `22` is only accurate when **the body is literally the JSON string above, UTF-8 encoded, uncompressed, with no trailing newline and no extra bytes**. Line breaks in Markdown presentation must not be assumed to be bytes in the actual on-the-wire body.

> **Foundational rule:** **construct the exact byte sequence to be sent first**, and only then determine its length. Never derive `Content-Length` directly from visible character counts, Java's `String.length()`, JavaScript's `string.length`, or the size of an in-memory data object before serialization.

This lesson belongs to the **Content Transfer** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module focuses on the request–response journey across URLs, methods, status codes, headers, bodies, HTTP versions, and connections; `Content-Length` is a key link helping the receiver know whether the body **has enough bytes to complete the message**.

### Intended learning outcomes

After this lesson, you can:

1. State clearly what `Content-Length` counts and what it does **not** count.
2. Accurately compute UTF-8 byte counts for strings with Vietnamese diacritics, emojis, and JSON.
3. Explain why Java `String.length()` and JavaScript `string.length` can mislead HTTP client authors.
4. Distinguish **body length after serialization/encoding** from **content length after compression**.
5. Correctly interpret `Content-Length` in HTTP/1.1, HTTP/2, HTTP/3, and special responses like `HEAD`/`304`.
6. Recognize truncated bodies, wrong lengths, conflicting framing, and safe handling practices.
7. Let the HTTP library manage framing, calculating bytes manually only for valid purposes like testing or upload limits.

## 2. What length does `Content-Length` describe?

`Content-Length` is an **HTTP field** providing content length information in **octets (bytes)**, represented as a **non-negative decimal integer**. In a normal HTTP/1.1 message not governed by a higher-precedence rule, the receiver can use that value to determine **how many more bytes to read after the header section**.

Consider two messages:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Length: 27

{"sku":"P-42","quantity":2}
```

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5

hello
```

The JSON body `{"sku":"P-42","quantity":2}` is exactly **27 UTF-8 bytes** because every character in the body is ASCII. The body `hello` is exactly **5 bytes**.

**Bytes NOT included in this count:**

- The request line or status line.
- Header lines and the empty line separating headers from the body.
- Sizes of TCP headers, TLS records, QUIC packets, or HTTP/2 frames.
- Extra bytes used specifically for HTTP/1.1 **chunked transfer coding**, if that mechanism is in use.

**Bytes included:** all **content bytes** of the message according to the actual representation/content coding being sent. If `Content-Encoding: gzip` is applied, the post-compression bytes are the content being transmitted; do not count the original uncompressed JSON string.

### A count requires clear conditions

When you see `Content-Length: 22`, do not only ask "how many characters are in the JSON?" — ask:

1. Has it been serialized to JSON or is it still an in-memory object?
2. Does the JSON use UTF-8, or an encoding variant allowed by the contract?
3. Does the serializer escape Unicode into ASCII sequences like `\u1ed5`?
4. Is a trailing newline `\n` or whitespace appended?
5. Is the body compressed or transformed by another layer before sending?
6. Is a special framing mechanism in use that gives `Content-Length` a different meaning from an ordinary HTTP/1.1 body?

Only by answering these six questions can you meaningfully compare an internal measurement with the received header.

## 3. Why aren't "character", "code point", "code unit", and "byte" the same?

When saying "a string of length 5," developers may be counting different things:

| Unit | Description | Example |
|---|---|---|
| **User-perceived character (grapheme cluster)** | A display unit that can consist of multiple Unicode code points | Letters with combining diacritics or combined emojis |
| **Unicode code point** | A Unicode code value, e.g., U+00E1 for `á` | `á` is one code point in precomposed form |
| **UTF-16 code unit** | A 16-bit unit used by Java/JavaScript in common string representations | Emoji `😊` occupies two UTF-16 code units |
| **UTF-8 byte** | An 8-bit unit transmitted in UTF-8 content | Emoji `😊` occupies four bytes |

HTTP uses **bytes**, not any of the first three kinds of "character count."

### Some pre-calculated UTF-8 values

| Exact content | UTF-16 code units | Unicode code points | UTF-8 bytes |
|---|---:|---:|---:|
| `A` | 1 | 1 | 1 |
| `á` (U+00E1) | 1 | 1 | **2** |
| `😊` (U+1F60A) | 2 | 1 | **4** |
| `Xin chào` | 8 | 8 | **9** |
| `Sổ tay A5` | 9 | 9 | **11** |
| `{"name":"Sổ tay A5"}` | 20 | 20 | **22** |

These numbers assume Unicode is in the form displayed in the table, serialized directly, and UTF-8 encoded. Adding quotation marks, escapes, spaces, or newlines changes the byte length.

### Even characters that look like the same `á` can have different byte counts

Unicode allows multiple ways to represent one visual glyph:

- **Precomposed form:** `á` = U+00E1 → UTF-8 `C3 A1` → **2 bytes**.
- **Decomposed form:** `a` (U+0061) + combining acute accent U+0301 → UTF-8 `61 CC 81` → **3 bytes**.

Visually they may look identical, yet their **byte sequences differ**. Unicode normalization such as NFC can alter the in-memory representation. If an application normalizes strings before sending, you must compute bytes **after normalization**, not use the prior value's size.

## 4. HTTP/1.1 boundaries: the empty line only ends headers, not the body

An HTTP/1.1 message has the logical form:

```text
request-line or status-line CRLF
header-field CRLF
header-field CRLF
...
CRLF
[content bytes, if present]
```

`CRLF` is the byte pair `\r\n`. The empty line after the last header ends the **header section**. However, if the message has a body, the receiver still needs to know **how many body bytes belong to the current message**.

```mermaid
flowchart TD
    A["Receive bytes from connection"] --> B["Read request/status line"]
    B --> C["Read headers until empty line CRLF"]
    C --> D["Apply message framing rules"]
    D --> E{"Valid, applicable Content-Length N?"}
    E -- "Yes" --> F["Read exact N content bytes"]
    E -- "No" --> G["Apply other rule: chunked, 0 body, close, stream"]
    F --> H["Pass complete content to JSON/HTML/... parser"]
```

**TCP is a byte stream**; it does not supply message boundaries per `read()` call. A server may receive a 22-byte body across multiple reads; it may also receive the body plus part of the next request in the same buffer. If `Content-Length` applies with a value of 22, the parser must **stop after exactly 22 bytes** even if more data remains on the socket.

Therefore, `Content-Length` cannot be replaced by a custom rule like "read until JSON's `}`" or "read one TCP packet." JSON can contain `}` inside a string, a body can be an image, and TCP does not packetize data around HTTP messages.

## 5. Calculating JSON bytes: a walkthrough example with Vietnamese

Consider the business object:

```json
{
  "name": "Sổ tay A5"
}
```

This is **pretty-printed JSON**. It does not have the same size as compact JSON if whitespace and newlines are retained. When an application serializes compactly, the body might be:

```json
{"name":"Sổ tay A5"}
```

Breakdown:

| Part | UTF-8 bytes |
|---|---:|
| `{"name":"` | 9 |
| `S` | 1 |
| `ổ` | 3 |
| ` tay A5` | 7 |
| `"}` | 2 |
| **Total** | **22** |

The number **22** is the size of the compact body above **without a trailing newline**. If a single LF byte `\n` is appended, `Content-Length` becomes **23**. If CRLF `\r\n` is appended, it becomes **24**. Line breaks in source code or Markdown do not tell you which characters are in the actual body.

**Scope note:** the JSON content shown above is an example. A serializer might choose to escape Unicode or format whitespace differently, so **do not copy the number 22 to another payload** without recalculating.

### Why does JSON escaping also change byte counts?

The following two JSON strings parse to the same value for the `name` field:

```json
{"name":"Sổ tay A5"}
```

```json
{"name":"S\u1ed5 tay A5"}
```

Yet the bytes on the wire differ:

| Exact compact JSON | ASCII/UTF-16 character count | UTF-8 byte count |
|---|---|---:|
| `{"name":"Sổ tay A5"}` | 20 UTF-16 units | **22** |
| `{"name":"S\u1ed5 tay A5"}` | 25 UTF-16 units | **25** |

When using string literals in Java or JavaScript, understand that there are two levels of escaping: **escaping in source code** to create the string at runtime and **escaping in the JSON text** being sent. Byte count must be computed from the **actual JSON text after serialization**, not from how it looks in source code.

## 6. The right pipeline: object → JSON text → encoding → bytes → Content-Length

```mermaid
flowchart LR
    A["Business object"] --> B["Serializer produces JSON text"]
    B --> C["Normalize / escape if any"]
    C --> D["Encode UTF-8"]
    D --> E["Content bytes"]
    E --> F{"Has Content-Encoding?"}
    F -- "No" --> G["Use current byte length"]
    F -- "Yes, e.g., gzip" --> H["Compress into new bytes"]
    H --> G
    G --> I["HTTP client chooses appropriate framing"]
```

A pipeline may include normalization before the serializer, but the **invariant rule** is: measure the size of **the exact final byte array that the HTTP layer treats as content**. If you re-serialize, add a signature, compress, or change encoding after measuring, the old measurement is no longer reliable.

### Transformations that easily skew byte length

| Transformation | Example | Risk when declaring CL manually |
|---|---|---|
| Serializing with whitespace/newlines | Pretty JSON ↔ compact JSON | Different total byte count |
| Unicode escaping | `ổ` ↔ `\u1ed5` | Two representations have different bytes |
| Appending trailing newline | `...}` ↔ `...}\n` | Adds 1 byte LF or 2 bytes CRLF |
| Unicode normalization | Precomposed `á` ↔ `a + U+0301` | Different bytes despite similar appearance |
| Changing charset | UTF-8 ↔ UTF-16 where permitted | Different encoding and byte length |
| Compressing content | `Content-Encoding: gzip` | Post-compression content bytes have a different size |
| Adding prefixes/content metadata | Multipart boundary, signed payload inside body | Must count all final content bytes |
| Streaming generation over time | Stream with unknown total bytes | May not have CL at start |

A standard HTTP library has the authority to pick an **appropriate framing method**, including when the total length is unknown upfront. Applications should not force a dummy `Content-Length` header just to "have a header."

## 7. Java: `String.length()` is not UTF-8 length

In Java, `String.length()` returns the **number of UTF-16 code units**. For plain ASCII data, this number happens to equal the UTF-8 byte count; when Vietnamese diacritics or emojis are present, the results can differ.

```java
import java.nio.charset.StandardCharsets;

public class ContentLengthUtf8Demo {
    public static void main(String[] args) {
        String name = "Sổ tay A5";
        String json = "{\"name\":\"Sổ tay A5\"}";

        System.out.println("name.length() = " + name.length()); // 9
        System.out.println("name UTF-8 bytes = " +
            name.getBytes(StandardCharsets.UTF_8).length);    // 11

        System.out.println("json.length() = " + json.length()); // 20
        byte[] content = json.getBytes(StandardCharsets.UTF_8);
        System.out.println("json UTF-8 bytes = " +
            content.length);                                  // 22

        String emoji = "😊";
        System.out.println("emoji.length() = " + emoji.length()); // 2
        System.out.println("emoji code points = " +
            emoji.codePointCount(0, emoji.length()));             // 1
        System.out.println("emoji UTF-8 bytes = " +
            emoji.getBytes(StandardCharsets.UTF_8).length);      // 4
    }
}
```

**Two common pitfalls:**

1. `String.length()` is **not** byte length.
2. `codePointCount(...)` is **also not** byte length: the number of Unicode code points differs from the UTF-8 byte size.

Use `getBytes(StandardCharsets.UTF_8).length` when you need to check a string **that will actually be UTF-8 encoded**. In real code, obtain bytes from the final serializer/publisher and let the HTTP client manage framing.

### Should Java use `getBytes()` without passing a charset?

Do not rely on the environment's default charset when you need exact byte length under a contract. Using `StandardCharsets.UTF_8` explicitly keeps behavior consistent. If the API uses a JSON serializer, configure the serializer/encoding consistently rather than concatenating strings and measuring in a different charset.

## 8. Java HttpClient: supply the body, do not inject Content-Length manually

Java 11+ includes `java.net.http.HttpClient` and `HttpRequest.BodyPublishers`. Example sending JSON already encoded into a byte array:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ProductPostDemo {
    public static void main(String[] args) throws Exception {
        String json = "{\"name\":\"Sổ tay A5\"}";
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        System.out.println("Request content bytes = " + bytes.length); // 22

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/products"))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofByteArray(bytes))
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());
        System.out.println("HTTP status = " + response.statusCode());
    }
}
```

Here:

- The application creates **the exact bytes to be sent**: 22 UTF-8 bytes.
- `BodyPublishers.ofByteArray(...)` gives the HTTP client a body of known size.
- `HttpClient` chooses how to construct the HTTP request and framing suited to the negotiated version/connection.
- **You do not need to and should not call `.header("Content-Length", "...")`.** The HTTP client manages framing/restricted headers; forcing them may be rejected or cause inconsistencies.

The domain `api.shop.example` is an **illustrative** address and not a live service. The example focuses on byte length and omits exception handling, authentication, response schemas, or production retry policies.

### What about using `BodyPublishers.ofString`?

`BodyPublishers.ofString(json, StandardCharsets.UTF_8)` is also suitable when the body is a UTF-8 string. Use the encoding configured on the body publisher rather than taking the code-unit count and placing it in a header. A streaming body publisher may **not know the size upfront**; in that case, the protocol has other framing options depending on the version.

## 9. JavaScript: `string.length` is also not UTF-8 byte count

In browser JavaScript, `string.length` typically counts **UTF-16 code units**. To get the UTF-8 byte count, use `TextEncoder`:

```javascript
const name = "Sổ tay A5";
const json = JSON.stringify({ name });

console.log(name.length);                   // 9
console.log(new TextEncoder().encode(name).length); // 11

console.log(json);                          // {"name":"Sổ tay A5"}
console.log(json.length);                   // 20
console.log(new TextEncoder().encode(json).length); // 22

const emoji = "😊";
console.log(emoji.length);                  // 2 (UTF-16 code units)
console.log([...emoji].length);             // 1 (Unicode code point)
console.log(new TextEncoder().encode(emoji).length); // 4 (UTF-8 bytes)
```

**An easily missed point:** `JSON.stringify(obj)` is the serialization step. Counting `Object.keys(obj).length`, property counts, or UI display strings has **no direct relation** to the final byte count of the JSON body.

In Node.js environments you can use `Buffer.byteLength(json, "utf8")`; in the browser use `TextEncoder`. Do not use Node-specific APIs in the browser without library support.

### Browser `fetch` generally does not require setting Content-Length

```javascript
async function createProduct(name) {
  const json = JSON.stringify({ name });
  const size = new TextEncoder().encode(json).byteLength;
  console.log("Content bytes (UTF-8):", size);

  const response = await fetch("/v1/products", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Accept": "application/json"
    },
    body: json
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  return await response.json();
}
```

The browser/Fetch HTTP stack manages framing and usually **does not allow scripts to arbitrarily set `Content-Length`**. Use the byte length value for learning, testing, measuring payloads, or enforcing size limits, **not to override framing headers**.

Nor does `response.json()` tell you how many bytes were transmitted by counting characters. It parses the representation after the HTTP stack has handled transport and appropriate decoding steps.

## 10. UTF-8, emojis, and Unicode normalization: three useful checks

### 10.1. Vietnamese diacritics

For `Xin chào`:

```text
Xin       = 3 ASCII bytes
space     = 1 byte
chào      = c (1) + h (1) + à (2) + o (1) = 5 bytes
Total     = 9 UTF-8 bytes
UTF-16 code units = 8
```

### 10.2. Emojis

The emoji `😊` is **one Unicode code point** yet takes **2 UTF-16 code units** and **4 UTF-8 bytes**. Emojis with skin-tone modifiers, zero-width joiners, or multiple parts can consist of **multiple code points** while displaying as one glyph; byte length can never be measured from visible icons.

### 10.3. Normalization

```javascript
const composed = "\u00E1";    // precomposed á
const decomposed = "a\u0301";  // a + combining acute accent

const bytes = value => new TextEncoder().encode(value).length;
console.log(bytes(composed));                // 2
console.log(bytes(decomposed));              // 3
console.log(bytes(decomposed.normalize("NFC"))); // 2
```

Do not automatically normalize every input string without a business reason: normalization can affect comparison or signature logic. However, if the application **does** normalize, compute `Content-Length` **after the content has been finalized**.

## 11. Content-Encoding: why does compression change Content-Length?

Read an HTTP response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 138

[138 gzip bytes, not textual JSON]
```

This is a **schematic** example: the line in square brackets is a description, not real gzip content. When `Content-Encoding: gzip` is applied, the representation content being transmitted is **gzip bytes**. If `Content-Length: 138` applies, the number 138 must correspond to the **138 compressed content bytes** transmitted, even though the decompressed JSON may be larger or smaller.

Process on the receiving side:

```mermaid
flowchart LR
    A["HTTP framing: read complete content bytes"] --> B["Content decoding: gzip if present"]
    B --> C["Character decoding: UTF-8 if text"]
    C --> D["JSON parser / application"]
```

**Do not confuse the headers:**

| Header | Role |
|---|---|
| `Content-Type: application/json` | Media type of the representation |
| `Content-Encoding: gzip` | How the content was encoded/compressed |
| `Accept-Encoding: gzip` | Client can accept that content coding |
| `Content-Length: 138` | Number of encoded content bytes, when the field applies |
| `Transfer-Encoding: chunked` | HTTP/1.1 transfer coding/framing, **different** from content coding |

If the server compresses data yet sends a CL value calculated from the **uncompressed** JSON, the receiver may read too few or too many bytes or report a framing error. If a proxy decompresses or recompresses a response, it must adjust related metadata per HTTP rules, including length if present and validators when needed.

## 12. When length is not known upfront: chunked, streaming, and connection close

In HTTP/1.1, `Content-Length` is not the only framing method. If the body is generated incrementally, the sender can use `Transfer-Encoding: chunked` to delimit data parts without knowing the total byte count upfront.

Example with content `hello world`:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
6
 world
0

```

Reading it properly:

1. Chunk size `5` is **hexadecimal** → 5 bytes `hello`.
2. Chunk size `6` → 6 bytes ` world`.
3. Chunk `0` and terminating trailer mark **the end of the chunked message body**.
4. The bytes representing chunk sizes and CRLFs are **not part of the content** `hello world`.

**Do not send both `Content-Length` and `Transfer-Encoding` in an HTTP/1.1 message generated by a sender**; doing so creates an invalidly framed message and can cause proxy/origin parsing discrepancies. If conflicting CL values are present, the parser must treat it as a framing error rather than picking one randomly.

### Close-delimited responses

Some HTTP/1.1 responses without other framing can use **connection close** to signal body end. Weakness: if the connection drops before all data was supposed to be sent, the receiver has trouble telling whether it was a valid completion or a failed transfer.

**An HTTP/1.1 request without CL and TE** has a default body length of **0 bytes** under framing rules; you must not default to reading until EOF for a request. For responses, special cases such as HEAD/204/304 must also be checked.

### Streaming applications may not know total bytes upfront

A streamed file or an SSE stream may be long-lived. Buffering the entire content just to compute CL is not always advisable. Choose appropriate streaming methods and handle backpressure, timeouts, and memory limits. HTTP/2 and HTTP/3 use their own stream framing and **do not use chunked**.

## 13. Precedence order when reading Content-Length in HTTP/1.1

You cannot simply see a `Content-Length` header and declare "the server will read N bytes in all cases." The parser must examine **the message type and framing rules**.

```mermaid
flowchart TD
    A["HTTP/1.1 headers parsed"] --> B{"Response falls under no-body case?"}
    B -- "HEAD; 1xx; 204; 304" --> Z["Do not read body"]
    B -- "No" --> C{"2xx response to CONNECT?"}
    C -- "Yes" --> T["Tunnel after headers; do not read ordinary HTTP body"]
    C -- "No" --> D{"Transfer-Encoding present?"}
    D -- "Yes" --> E["Apply TE rules; reject ambiguous framing"]
    D -- "No" --> F{"Valid Content-Length?"}
    F -- "Yes" --> G["Read exact N bytes"]
    F -- "No field, is request" --> H["Request body = 0 bytes"]
    F -- "No field, is ordinary response" --> I["Body lasts until connection close"]
    F -- "Invalid / conflicting field" --> J["Framing error"]
```

This is a simplified educational diagram. HTTP/1.1 has specific rules for TE ending with `chunked` or not, duplicate CLs, and special responses. **Do not use the diagram to write a production parser from scratch**; rely on a standard HTTP stack and handle ambiguous messages safely.

### What happens to the receiver if the declared length is wrong?

| Declared | Actual | Possible consequence |
|---|---|---|
| CL = 27 | Body has exact 27 bytes | Body ends cleanly |
| CL = 27 | Only 20 bytes received before connection closes | Body is **incomplete** |
| CL = 27 | Only 20 bytes sent and connection kept open | Receiver waits for remaining 7 bytes until timeout/cancellation |
| CL = 20 | 27 bytes sent on open connection | Remaining 7 bytes **are not treated as the message's body**; may break parser or next request |
| CL is not a valid number | No valid length to trust | Must reject or handle as protocol error per standard |
| CL repeated with different values | Conflicting framing | Must not guess a number |

An HTTP status `200 OK` in the headers **does not prove the body arrived in full**. The receiver must read the message to a valid termination point.

## 14. Special responses: Content-Length is not always bytes immediately following headers

In special responses, **status/method semantics take precedence** over ordinary assumptions about bodies.

### `HEAD`

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 120
ETag: "p42-v8"

```

A response to `HEAD` **has no message body**. If the server sends CL, it must represent the length that a corresponding `GET` representation **would have had**, not that the client should read 120 bytes immediately after this empty line.

### `304 Not Modified`

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v8"
Cache-Control: private, max-age=30

```

`304` has no body; the client/cache reuses the prior representation. When `Content-Length` appears in a `304`, it may only be used with the meaning of the content length of the corresponding `200 OK` response, **not a new body following the headers**.

### `1xx` and `204 No Content`

`1xx` is provisional information; `204` indicates success without content. These responses **have no message body**; senders must not emit `Content-Length` for `1xx` or `204` per HTTP rules.

### `CONNECT 2xx` in HTTP/1.1

When a conventional `CONNECT` request is accepted by a proxy with a `2xx` response, the connection switches to a **tunnel** after the headers; subsequent bytes are no longer an HTTP response body sized by CL. Senders must not send CL/TE in a successful tunnel response; clients must ignore these fields if present.

### Summary

| Response type | Read N body bytes upon seeing CL? |
|---|---|
| Ordinary `GET 200 OK` with valid CL, no TE | **Yes**, N content bytes |
| Response to `HEAD` | **No**, no body |
| `304 Not Modified` | **No**, no body |
| `204 No Content` | **No**, no body; must not emit CL |
| `1xx Informational` | **No**, no body; must not emit CL |
| `CONNECT 2xx` tunnel in HTTP/1.1 | **No**, bytes after headers are the tunnel |

This is why clients must rely on a **status/method-aware HTTP library** rather than reading socket bytes up to CL on every response.

## 15. HTTP/2 and HTTP/3: CL is checked metadata, not a replacement for stream framing

HTTP/2 and HTTP/3 retain `Content-Length` semantics, yet message body delimitation differs from HTTP/1.1:

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Wire framing | Textual header section + CL/TE/close rules | HEADERS/DATA frames, `END_STREAM` | HEADERS/DATA frames on QUIC stream, stream end |
| Can CL appear? | Yes, in valid cases | Yes | Yes |
| Does CL directly determine connection/stream cutoff? | Can determine message body byte count | **No**, stream framing determines end | **No**, QUIC stream framing determines end |
| If CL is present but mismatches data? | Wrong message length / framing error per rules | Message considered malformed per HTTP/2 rules | Message considered malformed per HTTP/3 rules |
| Uses `Transfer-Encoding: chunked`? | Yes | **No** | **No** |
| One connection holds multiple messages? | Reusable per rules | Multiple concurrent streams | Multiple concurrent QUIC streams |

### HTTP/2: END_STREAM is not closing TCP

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEADERS :method=GET :path=/v1/products/P-42, END_STREAM
    S-->>C: HEADERS :status=200, content-length=22
    S-->>C: DATA: content bytes
    S-->>C: DATA: end + END_STREAM
    Note over C: Compare total data against CL if present
```

The `Content-Length` value (if present) must be consistent with the amount of content data transmitted for the message, subject to standard special-response cases. **Do not send HTTP/1.1 chunk-size lines** inside HTTP/2 DATA. Stream A ending does not mean stream B sharing the TCP connection also ends.

### HTTP/3: QUIC FIN and DATA frames

HTTP/3 uses QUIC streams and has HEADERS/DATA frames. When a stream terminates validly, HTTP/3 knows the message has ended without waiting for the entire QUIC connection to close. If CL is present, HTTP/3 still enforces content-length consistency rules. **An invalid or reset stream termination** must not be treated as a complete response.

### Warning when gateways convert versions

An API gateway may accept HTTP/2 on the client side and send HTTP/1.1 upstream. It must **reconstruct valid framing** and ensure consistent content length, rather than blindly copying conflicting headers. Transport rules across different versions must not be treated as byte-level equivalents.

## 16. Content-Length with partial download responses: `206 Partial Content`

When using range requests, the size of the **returned content portion** can be smaller than the full resource. For example, a client requests a 100-byte range from a 1,000-byte file:

```http
GET /v1/files/F-1 HTTP/1.1
Host: api.shop.example
Range: bytes=100-199

```

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 100-199/1000
Content-Length: 100

[100 bytes of range data, not this comment line]
```

This example illustrates the body with a bracketed description, **not a valid byte-for-byte response**. When the server actually sends 100 bytes of range data, `Content-Length: 100` describes the **100 content bytes returned this time**, while `Content-Range` indicates the range and total representation length in this context.

Do not confuse them:

- **Content-Length:** how many bytes belong to the **current response body**.
- **Content-Range:** which part of the original representation is being returned and the total size (if known).
- **File size on disk:** size of the stored resource, which may differ from content after processing/encoding.

If the server returns multiple ranges as `multipart/byteranges`, the body also includes boundaries and per-part headers. When CL is present, it must count the **entire actual multipart body sent**, not just sum the payload sizes of individual ranges.

## 17. Multipart/form-data: internal boundaries do not replace HTTP framing

When uploading files from a form, `Content-Type: multipart/form-data; boundary=...` describes **how data parts are separated inside the content**. The HTTP message still needs its length determined according to the protocol version's framing.

```text
HTTP/1.1 message
├── request line + headers
│   ├── Content-Type: multipart/form-data; boundary=BOUNDARY123
│   └── Content-Length: N  (if known upfront)
└── N body bytes
    ├── --BOUNDARY123
    ├── part 1 headers + part 1 data
    ├── --BOUNDARY123
    ├── part 2 headers + part 2 data
    └── --BOUNDARY123--
```

**Multipart boundaries differ from message framing.** If you only sum the sizes of uploaded files, you will miss the bytes of delimiters, per-part headers, and CRLFs. The HTTP client/form-data library should do this work. Streaming may be used without needing the total CL upfront, depending on the version and client.

## 18. Large bodies: resource limits before parsing or compression

Knowing byte length is not just for framing. Servers often set **request body size** limits to avoid exhausting memory, CPU, or storage.

| Case | Reasonable handling |
|---|---|
| CL exceeds configured limit | Can reject early and return `413 Content Too Large` if possible; handle connection safely |
| No CL, but body is streamed | Count actual received bytes and stop when limit is exceeded |
| Small CL, yet decompressed body is huge | Enforce a limit **after decompression** as well, preventing decompression bombs |
| Body is mostly garbage, yet total bytes are valid | Validate media type and schema; CL does not validate meaningful content |
| Body missing bytes due to EOF or timeout | Mark incomplete; do not parse or commit false side effects |
| CL has wrong type or conflicts | Handle framing error via HTTP stack, do not "guess-fix" |

**Having a valid CL does not mean the content is safe.** For example, a 22-byte body can still be schema-invalid JSON or a business-invalid payload. Proper framing is a **necessary condition**, not data validation.

### Reading a streaming body does not mean reading without limits

If streaming is used to avoid holding large files in RAM, you must still control:

1. Total bytes before and after decoding.
2. Data reception timeouts and overly slow client rates.
3. Per-buffer sizes and concurrent stream counts.
4. Closing/canceling the stream on error.
5. Storage limits and access permissions.

## 19. What types of errors does an incorrect Content-Length cause?

### Case A: declaring fewer bytes than actually sent

The sender transmits **30 bytes** yet declares `Content-Length: 22` in an HTTP/1.1 message. A compliant parser treats only the **first 22 bytes** as the message content. The remaining eight bytes do not belong to that body; they may be interpreted as the start of the next message or cause parsing errors.

**Never automatically append those eight bytes to the body** just because "the JSON looks unfinished": doing so violates protocol boundaries.

### Case B: declaring more bytes than actually sent

The sender declares 30 bytes, sends only 22 bytes, and closes the connection. The receiver knows the message is **incomplete**. If the connection stays open while the client stops sending, the receiver may wait until timeout.

### Case C: intermediate layers interpret differently

If proxies, gateways, and origin parsers interpret an invalid request using different rules, message boundaries can drift, introducing **HTTP request smuggling** risk. Typical dangerous inputs include:

- Both `Content-Length` and `Transfer-Encoding` present.
- Multiple CLs with mismatching values.
- Altered framing headers, whitespace, or syntax accepted differently across parsers.
- Inconsistent HTTP/2 or HTTP/3 to HTTP/1.1 length translation.

```mermaid
flowchart LR
    A["Client sends ambiguous framing request"] --> B["Front proxy interprets endpoint X"]
    B --> C["Origin interprets endpoint Y different from X"]
    C --> D["Request boundaries misaligned → security risk"]
```

Defensive approach: **reject ambiguous framing**, use up-to-date standard parsers/gateways, avoid custom differing body measurement across hops, enforce limits and timeouts, test HTTP version-translation paths, and never let conflicting CL values pass through a proxy.

## 20. Content-Length and error handling once a response has started

A server can send headers before completing all content. The client already sees `200 OK`, yet the connection drops while the body is transmitting. **You cannot conclude the representation downloaded completely just because status is 200.**

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: GET /v1/reports/R-1/download
    S-->>C: 200 OK + Content-Length: 1000
    S-->>C: First 600 bytes
    S--xC: Connection dropped
    Note over C: Body missing 400 bytes: incomplete response
```

Handling approaches:

- HTTP client reports an incomplete/truncated body or stream read error.
- Do not cache incomplete data as a successful representation.
- For files, consider resuming with Range/validators if supported by API and client; verify accuracy/consistency.
- For `GET`, retrying may be appropriate within limits and policy.
- For an order-creating `POST`, **a lost response body does not prove the server did not process the operation**. Look up the result or use contract-defined idempotency before resending.

**Client timeout is not HTTP `504 Gateway Timeout`**: `504` is a response sent by a gateway, whereas a client-side timeout can occur without any HTTP response. With or without a response, the business outcome of a write operation may still be unknown.

## 21. Content-Length and caching, redirects, and content negotiation

| Mechanism | Why can CL differ? | What to distinguish |
|---|---|---|
| **Content negotiation** | `Accept` picks JSON/HTML; `Accept-Language` picks language; representations differ in bytes | Same URI does not mean a fixed body length |
| **Content-Encoding** | `gzip`/`br` changes content bytes | Count bytes after content coding, not raw JSON |
| **Cache validation** | `304 Not Modified` carries no new content | May include representation metadata, but not N bytes following |
| **Redirect** | A `307` response may have an empty body; then client calls a new URI | CL belongs to each individual response, do not sum turns |
| **HEAD** | Returns metadata without response content | CL (if present) carries the corresponding GET's semantics |
| **Range request** | `206` returns only part of the representation | CL is the current part; Content-Range states position within the whole |

Example when a client requests:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: gzip

```

The server may choose compressed JSON, returning `Content-Encoding: gzip` and a CL matching the gzip bytes if the length is known. A client that does not accept gzip may receive an uncompressed response with a **different Content-Length**. With caching, `Vary: Accept-Encoding` helps distinguish variants when the server selects representations based on that header.

## 22. Practice with curl: observe Content-Length, do not guess from output

The commands below use the fictitious domain `api.shop.example` for illustration only. When practicing, replace it with an authorized test API.

### 22.1. Viewing response headers

```bash
curl --http1.1 -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: application/json'
```

Look for `Content-Length`, `Content-Type`, `Content-Encoding`, `Transfer-Encoding`, and status. **Do not assume every response must have CL**.

### 22.2. Sending Vietnamese JSON

```bash
curl --http1.1 -i 'https://api.shop.example/v1/products' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"name":"Sổ tay A5"}'
```

In a shell/terminal environment handling UTF-8 arguments properly, the compact body above is **22 UTF-8 bytes**. In an environment with a different encoding or altered quoting/escaping, the actual sent bytes may differ. `curl` will set appropriate framing; do not manually add `Content-Length: 22` without checking the bytes.

`--data-binary` is used to preserve exact body data bytes; `--data` behaves differently when reading from files. For large content, use a UTF-8 file with deterministic content and let the tool upload per contract.

### 22.3. Observing client behavior

```bash
curl --http1.1 -v 'https://api.shop.example/v1/products/P-42'
```

`-v` helps inspect request/response headers, connection/TLS, and HTTP version. It does not guarantee exposing every raw framing byte like a packet capture, since the HTTP library may have decoded transfer coding when displaying the body. Do not share tokens/cookies from verbose logs.

### 22.4. Comparing HEAD and GET

```bash
curl -I 'https://api.shop.example/v1/products/P-42'
curl -i 'https://api.shop.example/v1/products/P-42'
```

`-I` requests HEAD. The server may return CL for the corresponding GET's metadata yet **send no response body for HEAD**. Distinguish that from an ordinary GET.

### 22.5. Observing two encodings

An API supporting gzip may return different lengths across variants. Check `Content-Encoding`, `Vary`, and actual received content before comparing. Do not take the character count of a body **decompressed** by the tool and compare it directly against the CL of a compressed response.

## 23. Practice computing bytes yourself without sending a request

Before touching a live environment, calculate from the exact serialized payload.

### Java

```java
import java.nio.charset.StandardCharsets;

public class CompareByteLengths {
    public static void main(String[] args) {
        String[] texts = {
            "A",
            "á",
            "😊",
            "Xin chào",
            "{\"name\":\"Sổ tay A5\"}"
        };

        for (String text : texts) {
            byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
            System.out.printf(
                "UTF16 units=%d, code points=%d, UTF8 bytes=%d%n",
                text.length(),
                text.codePointCount(0, text.length()),
                bytes.length);
        }

        String json = "{\"name\":\"Sổ tay A5\"}";
        byte[] content = json.getBytes(StandardCharsets.UTF_8);
        System.out.println("Bytes for HTTP content: " + content.length);
        // Do not use json.length() as Content-Length.
    }
}
```

The example intentionally only computes the actual byte count without writing HTTP headers manually. The takeaway is that **for the exact same Unicode string**, different counting methods give different results, whereas HTTP must use the byte length under the chosen content encoding.

### Browser JavaScript

```javascript
const samples = ["A", "á", "😊", "Xin chào", '{"name":"Sổ tay A5"}'];
const encoder = new TextEncoder();

for (const sample of samples) {
  const utf16Units = sample.length;
  const codePoints = [...sample].length;
  const utf8Bytes = encoder.encode(sample).byteLength;
  console.log({ sample, utf16Units, codePoints, utf8Bytes });
}
```

Predict the output first, then compare with the table in section 3. This isolates **byte encoding problems** from network concerns like DNS, TLS, gateways, or CORS.

## 24. Common mistakes and fixes

| Mistaken belief | Why it is wrong | Right approach |
|---|---|---|
| "`Content-Length` is the character count of JSON." | Unicode and serialization make byte length differ from char count | Encode final bytes then count |
| "Java `String.length()` is the HTTP body size." | Counts UTF-16 code units | `getBytes(UTF_8).length` when body is UTF-8 |
| "JavaScript `string.length` is enough to compute CL." | Emojis and accented characters take more bytes | `TextEncoder().encode(...).byteLength` |
| "Unicode code point count equals byte count." | UTF-8 uses 1–4 bytes/code point | Count actual bytes |
| "Two strings that look identical always have identical bytes." | Unicode normalization can differ | Determine normalization and final bytes |
| "JSON with `\u...` always has the same size as literal characters." | Escaping changes byte representation | Measure serialized JSON text |
| "CL equals object size before JSON.stringify." | An object is not a byte stream | Serialize first, then encode |
| "`Content-Encoding: gzip` does not affect CL." | Compressed body has a different byte count | Count post-compression bytes |
| "Chunked must include CL." | TE:chunked delimits itself in HTTP/1.1 | Do not send CL alongside TE |
| "HTTP/2 requires CL to know stream end." | END_STREAM/stream framing determines end | CL if present is only checked metadata |
| "If HEAD has CL, you still must read a body." | HEAD has no response body | Do not read a body |
| "204/304 must have JSON because Content-Type is present." | These statuses carry no content | Rely on method/status |
| "Receiving HTTP 200 means the entire body arrived." | Reading the body can be interrupted | Verify framing completion |
| "With CL, the server needs no body limits." | CL can be wrong/absent; decompressed body can be huge | Limit both received bytes and post-decoding bytes |
| "Wrong CL only causes JSON errors." | Extra bytes can misalign request boundaries | Standard parser; reject ambiguous framing |

## 25. Self-check exercises and answers

### Exercise 1 — accented characters

The body is only `á` in U+00E1 form, UTF-8 encoded. Is CL 1 or 2?

**Answer:** **2** bytes: `C3 A1`. Neither the Unicode code point count nor the UTF-16 code unit count.

### Exercise 2 — emoji

The body contains only `😊`, uncompressed, sent as UTF-8. What is Java `String.length()` and what is the correct CL?

**Answer:** `String.length() == 2` UTF-16 code units, while the UTF-8 byte length is **4**.

### Exercise 3 — Vietnamese JSON

The exact compact body is `{"name":"Sổ tay A5"}`, UTF-8, with no trailing bytes. CL?

**Answer:** **22** bytes. `String.length()` is 20 code units, but `ổ` occupies 3 bytes.

### Exercise 4 — adding a newline

If **one LF byte** is added after the body in Exercise 3, how does CL change?

**Answer:** Becomes **23** bytes. Adding CRLF makes it 24.

### Exercise 5 — Unicode escaping

Compare the UTF-8 byte lengths of `{"name":"Sổ tay A5"}` and `{"name":"S\u1ed5 tay A5"}`.

**Answer:** **22** and **25** bytes. Two JSON texts have different bytes even though they parse to the same field value.

### Exercise 6 — normalization

Do precomposed `á` and `a` + U+0301 have the same byte length?

**Answer:** No. The precomposed form is **2 bytes**; the decomposed form is **3 bytes** in UTF-8.

### Exercise 7 — gzip response

Original JSON is 500 bytes; after gzip it is 180 bytes. The HTTP/1.1 response uses `Content-Encoding: gzip` and applicable CL; which size should CL use?

**Answer:** **180 bytes** of actual transmitted gzip content, not the 500 bytes of uncompressed JSON.

### Exercise 8 — HEAD response

A HEAD response has `Content-Length: 120`. Does the client read 120 body bytes immediately after headers?

**Answer:** **No.** HEAD has no response body. CL (when sent properly) describes the length of the corresponding GET response.

### Exercise 9 — 304 response

`304 Not Modified` contains an ETag and may include CL under permitted conditions. Is there new content to parse?

**Answer:** No. The cache reuses the stored representation; a `304` response has no body.

### Exercise 10 — under-declared length

The sender transmits 40 bytes yet declares `Content-Length: 30`. Are the last ten bytes automatically added to the body being read?

**Answer:** **No.** Under active CL framing, the body is 30 bytes. Extra bytes can corrupt the next request or cause parsing discrepancies.

### Exercise 11 — over-declared length

CL = 50, the server receives only 20 bytes and the connection closes. Is the body complete?

**Answer:** No. Missing **30 bytes**. This is a transport/framing error; the JSON cannot be treated as fully delivered.

### Exercise 12 — HTTP/2

HTTP/2 has `Content-Length: 22` and a valid stream end, yet only 20 content bytes. Should it be accepted?

**Answer:** No. Content length mismatch is a malformed message case under HTTP/2 rules.

### Exercise 13 — range

A file is 1,000 bytes long; a `206 Partial Content` response returns range 100–199 with an exact 100-byte body. Is CL 1,000 or 100?

**Answer:** **100**. `Content-Range` shows the position and total size, while CL describes the body sent this time.

### Exercise 14 — chunked

A response uses `Transfer-Encoding: chunked`. Should `Content-Length` also be sent since total JSON text length is known?

**Answer:** No. An HTTP/1.1 sender must not construct a message with both framing fields.

### Exercise 15 — security mistake

A proxy and origin handle two conflicting Content-Length values differently. What can happen?

**Answer:** Request boundaries can become misaligned, opening a request smuggling risk. Reject ambiguous framing and use a standard HTTP stack/gateway.

## 26. Checklist when calculating or diagnosing Content-Length

1. **Exact content:** What string or byte array is the request/response body after serialization?
2. **Charset:** Are bytes created using UTF-8 or another valid encoding? Did you count bytes or just characters?
3. **Unicode:** Are there emojis, combining characters, normalization, or JSON escaping changing byte counts?
4. **Newlines:** Are unexpected LF, CRLF, BOM, or whitespace added to the body?
5. **Compression:** Does content coding alter bytes? Does CL reflect the encoded bytes?
6. **Version framing:** Using HTTP/1.1, HTTP/2, or HTTP/3; how is message end determined?
7. **TE/CL:** Does HTTP/1.1 use chunked? Are conflicting or duplicate fields generated?
8. **Special responses:** Is it HEAD, 1xx, 204, 304, or CONNECT 2xx?
9. **Range/multipart:** Is CL counting the current response body, including boundaries/part headers when present, rather than being confused with original file size?
10. **Limits:** Does the system enforce limits on total bytes received and post-decompression bytes?
11. **Transport errors:** Are missing bytes from EOF/timeout reported as errors rather than recorded as complete content?
12. **Write safety:** If a POST response is truncated, is there status lookup or idempotency before retrying?
13. **HTTP library:** Did you let the client/server framework manage restricted framing headers instead of setting CL manually?
14. **Observation:** Did you inspect actual headers, verify bytes, and distinguish decoded content from wire bytes?

**Key takeaway:** `Content-Length` describes **the number of content octets per HTTP semantics**, not the display length of a character string. With Vietnamese text, emojis, JSON escaping, Unicode normalization, or compression, the byte count can differ greatly from `String.length()` and `string.length`. Determine **the final payload bytes**, understand exceptions by method/status and HTTP version, and let the HTTP stack choose valid framing. Counting bytes accurately helps receivers obtain the whole message, detect truncated content, and avoid dangerous discrepancies between proxies and origins.
