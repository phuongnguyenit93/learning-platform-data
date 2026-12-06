# Content-Type, Content-Length, and Representation Metadata

When a client receives `HTTP/1.1 200 OK`, the status code confirms the **request succeeded under HTTP semantics**, yet it does not reveal whether the returned content is JSON, HTML, or an image, nor how many bytes the client must read. **Response headers** answer two distinct questions:

- **`Content-Type`** describes *what kind of data* the server-sent representation contains.
- **`Content-Length`** describes *how many bytes of HTTP content* exist when this field is permitted and meaningful.

Alongside them, `Content-Encoding`, `Content-Language`, `Content-Location`, and related fields help the client understand **which representation** was selected, how the data was encoded, what natural language it targets, and how it can be stored/cached or validated.

This lesson belongs to the **HTTP Responses** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`: building on URL, method, and status code in the request–response journey, we examine headers and bodies in detail, then apply them to content negotiation, caching, redirects, range downloads, and transport failure diagnosis.

## 1. How Do Content, Representation, and Metadata Differ?

Suppose resource `/v1/products/42` represents a product's information. The same resource can have a JSON or HTML representation, as well as gzip-compressed or uncompressed JSON variants.

| Concept | How to understand it | Example |
|---|---|---|
| **Resource** | Target resource identified by a URI | `/v1/products/42` |
| **Selected representation** | The representation the server selects for the request in the current context | Vietnamese JSON, English HTML, gzipped JSON... |
| **Representation metadata** | Information describing the selected representation | `Content-Type`, `Content-Encoding`, `Content-Language`, `Content-Location` |
| **Response content/body** | The content bytes transmitted in the response, if any | `{"id":42}` or image bytes |
| **Message framing** | How to determine which bytes belong to which message and where content ends | `Content-Length`, chunked in HTTP/1.1; streams/frames in HTTP/2 and HTTP/3 |

A `GET` request typically retrieves a **representation**. However, HTTP also has responses without content, such as responses to `HEAD`, `204 No Content`, and `304 Not Modified`. Representation metadata fields can still carry valuable information even when **no body is transmitted**.

> Crucial distinction: `Content-Type` describes the **representation**; `Content-Length` relates to the **message content length**. They complement each other and are never interchangeable.

## 2. Reading a Complete HTTP/1.1 Example

Client requests JSON:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Server returns a short JSON representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
ETag: "product-42-v1"
Cache-Control: private, max-age=60

{"ok":true}
```

In this example, the ASCII string `{"ok":true}` is exactly **11 bytes**. Breakdown:

1. `200 OK` is the HTTP/1.1 **status line**: the request succeeded; it does not describe the JSON schema.
2. `Content-Type: application/json` indicates the server sent a JSON representation.
3. `Content-Length: 11` is the length in **bytes**, not JSON elements, character count, or total response size.
4. `ETag` and `Cache-Control` help the client/cache identify and reuse the representation version per caching rules.
5. The blank line after headers separates headers from the body in HTTP/1.1; the body starts at `{`.

`Accept: application/json` is a **request header**: what the client wants to receive. `Content-Type: application/json` is a **response header**: what the server actually sent. Never assume that merely sending `Accept` guarantees every response—including proxy errors—will be JSON.

Examples in this lesson use `example.test` as an illustrative domain; they demonstrate message structure and do not imply live network services exist.

## 3. Content-Type: Identifying What Kind of Content Arrived

### 3.1. Media Type and Parameters

A `Content-Type` value typically has the form:

```text
Content-Type: type/subtype[; parameter=value ...]
```

Here `type/subtype` identifies the **media type**, and parameters provide additional details defined for that media type. Common examples:

| Content-Type | Typical content | How the client handles it |
|---|---|---|
| `application/json` | JSON API payload | Decode and parse JSON; validate schema |
| `application/problem+json` | Problem Details in JSON | Parse structured error per contract; check HTTP code first |
| `text/plain; charset=utf-8` | Plain text | Decode bytes into text as UTF-8 |
| `text/html; charset=utf-8` | HTML document | Render in browser or run appropriate HTML parser |
| `image/png` | PNG image | Use an image decoder; do not parse as JSON |
| `application/pdf` | PDF document | Display/download with a PDF viewer |
| `application/octet-stream` | Binary bytes with no more specific type | Save/stream bytes per contract |
| `multipart/byteranges; boundary=...` | Multiple slices of a representation | Parse by boundary and per-part headers |

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 2

é
```

The character `é` occupies **2 UTF-8 bytes**, even though a reader sees one character. That is why `Content-Length` is not a character count. Here, to interpret the body properly, the client needs both the **media type** `text/plain` and the **charset** `utf-8`.

### 3.2. Charset Is Not Content-Encoding

Distinguish clearly:

- `charset=utf-8` is a **media type parameter** indicating how to map bytes to characters when the media type uses a charset.
- `Content-Encoding: gzip` is a **content coding** applied to the representation's bytes for efficient transfer/storage; it normally must be decompressed before parsing application data.
- `Content-Language: vi` describes the **natural language** of the intended audience, not character encoding and not UTF-8 selection.

Not all media types define a `charset` parameter. For instance, `application/json` follows JSON's own encoding rules; do not depend on `charset` appearing on every JSON response.

### 3.3. Missing or Mismatched Content-Type

A server might omit `Content-Type`. That **does not permit the client to assume all bytes are JSON**. Some user agents perform content sniffing, but sniffing can be dangerous, especially with user uploads, HTML, and untrusted data.

For APIs, specify media types in the contract. If a client expects JSON and receives `text/html` from a failing gateway—or receives schema-invalid JSON despite HTTP `200`—the application must handle a **format/contract error**, never blindly mark the business outcome successful.

On the web, `X-Content-Type-Options: nosniff` can curb certain browser content-sniffing behaviors. That is a separate security control; it does not replace the server declaring an accurate `Content-Type`.

## 4. Content-Length: Byte Length of the Content

### 4.1. What Does Content-Length Measure?

`Content-Length` carries a **non-negative decimal integer**. When content exists and its use is valid, it specifies the **length in octets (bytes)** of the HTTP content in the message.

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 11

Hello world
```

`Hello world` is 11 ASCII bytes, so the header matches. The number `11` **does not** include:

- The status line `HTTP/1.1 200 OK`.
- Response header names and values.
- The blank line separating headers and content.
- Transfer framing bytes such as chunk-size metadata in HTTP/1.1 chunked encoding.

Note: in HTTP/1.1, content length and **message boundary delimitation** are related, yet they do not equal total bytes transmitted over TCP/TLS. TLS and transport layers have their own overhead.

### 4.2. When Compressed, Which Length Is Measured?

Suppose a JSON representation is gzip-compressed:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Transfer-Encoding: chunked

[Chunks containing gzipped bytes, not directly readable JSON text]
```

The bracketed text is an **illustrative annotation**, not literal transmitted bytes. With `Content-Encoding: gzip`, the transmitted content consists of **compressed bytes**. If the server instead used a valid `Content-Length`, that length would measure the **byte count of the representation after gzip content coding**, not the JSON character count after decompression.

Logical decoding order:

```mermaid
flowchart LR
    A["Bytes received from HTTP framing"] --> B["Reassemble complete content"]
    B --> C{"Content-Encoding?"}
    C -- "gzip, br, ..." --> D["Decode content coding"]
    C -- "None / identity" --> E["Media type bytes"]
    D --> E
    E --> F["Interpret Content-Type: JSON, text, image..."]
```

Many HTTP libraries and browsers handle some of these steps automatically. When comparing `Content-Length` with `response.body().length`, check whether your library gives you **pre-decompression or post-decompression bytes**. Decompressed bytes can be far larger than the wire `Content-Length`.

### 4.3. Not Every Response Has Content-Length

Missing `Content-Length` is not automatically an error. Common cases include:

- The server streams data whose total length is not known upfront.
- HTTP/1.1 uses `Transfer-Encoding: chunked` to delimit content boundaries.
- HTTP/2 or HTTP/3 uses stream framing to signal content completion; `Content-Length` may appear, but is **not mandatory** to know when a stream ends.
- Responses whose status/method carries no content, or where the server chooses not to emit a length header.

Never rely on heuristics like "no Content-Length means empty body" or "no Content-Length means the connection must close immediately." Let the HTTP library determine boundaries according to the protocol version.

### 4.4. Invalid Content-Length Cases

`Content-Length: abc`, negative numbers, mismatched byte counts, or multiple conflicting values are protocol anomalies that can lead to parser errors, incomplete responses, or message-boundary ambiguity.

Specifically in HTTP/1.1, a sender **must not transmit both `Transfer-Encoding` and `Content-Length`** in the same message. Receiving both must be handled under HTTP security rules rather than summing both lengths or treating them as redundant checks. Differing interpretations between a proxy and a server can cause *message framing* bugs or request smuggling.

## 5. Content-Length in HEAD, 204, 304, and Special Statuses

You must inspect **method** and **status** before using `Content-Length` to infer a body exists.

| Request/response | Has response content? | Content-Length |
|---|---|---|
| `GET` with `200 OK`, having representation | Usually **yes** | May be sent with exact content byte count |
| `HEAD` with `200 OK` | **No** | May be sent if equal to content length of corresponding `GET` |
| `204 No Content` | **No** | **Must not be sent**, not even `Content-Length: 0` |
| `304 Not Modified` | **No** | Permitted only if equal to content length of corresponding `200` |
| Any `1xx` informational | **No** | **Must not be sent** |
| `2xx` for `CONNECT` establishing tunnel | No normal HTTP content | **Must not be sent** |

### 5.1. HEAD Can Advertise GET Length Without Sending a Body

```http
HEAD /hello HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 11
ETag: "hello-v1"

```

There is no `Hello world` after the blank line. `Content-Length: 11` describes how many bytes the **corresponding GET** would return, not an instruction for the client to keep reading 11 bytes after HEAD. Reading those bytes by mistake can cause an HTTP/1.1 parser to swallow the start of the next response on a reused connection.

### 5.2. 204 Has No Content and Prohibits Content-Length

```http
HTTP/1.1 204 No Content
ETag: "profile-v4"
Cache-Control: no-store

```

The response ends at the headers. `204` means the request succeeded and there is no content to parse. `Content-Length: 0` **must not be added** to a 204 response even though its value is zero.

### 5.3. 304 Only Validates Cache Without Resending the Representation

```http
HTTP/1.1 304 Not Modified
ETag: "hello-v1"
Cache-Control: max-age=120
Content-Length: 11

```

`Content-Length: 11` in this example is only valid **if** the corresponding `200 OK` response would have exactly 11 content bytes. `304` carries no body; the client/cache reuses the matching previously stored representation. Without a cached copy to reuse, reading `304` alone cannot reconstruct the content.

Bodyless responses are **not equivalent** to a `200` with 0 content bytes, nor to a connection that dropped mid-transfer.

## 6. Other Representation Metadata Fields

`Content-Type` is a key representation metadata field, though not the only one.

| Field | Meaning | Example |
|---|---|---|
| `Content-Encoding` | Content coding applied to the representation | `gzip`, `br` |
| `Content-Language` | Natural language of the intended audience | `vi`, `en` |
| `Content-Location` | URI identifying the location of the representation transferred in this response context | `/v1/reports/42?lang=vi` |
| `Content-Type` | Media type of the representation | `application/json`, `text/html; charset=utf-8` |

### 6.1. Content-Encoding vs. Transfer-Encoding

`Content-Encoding: gzip` describes **encoding applied to the representation content**. The client must decode the content coding, when needed, to read bytes per `Content-Type`.

`Transfer-Encoding: chunked` (in HTTP/1.1) describes **how the message content is framed and transferred**. The HTTP layer strips chunk framing to recover the content; it says nothing about the data's media type. `Transfer-Encoding: chunked` is not a valid framing mechanism in HTTP/2 and HTTP/3.

Two responses carrying application-equivalent JSON:

```text
Case A:
Content-Type: application/json
Content-Length: 11
Content: {"ok":true}

Case B:
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
Content: gzipped bytes transferred via chunk framing
```

In B, after removing chunk framing and gunzipping, the JSON matches A. Yet the wire byte size—and `Content-Length` if sent under a different framing—need not match A.

### 6.2. Content-Language Is Not Charset

`Content-Language: vi` describes the natural language of the document's audience, whereas `charset=utf-8` describes how bytes map to characters. A Vietnamese document can be UTF-8 encoded; an English document can also be UTF-8 encoded. Never use `Content-Language` to pick a character decoder.

A representation may target multiple languages or omit `Content-Language`. Omitting it does **not** prove the document is English.

### 6.3. Content-Location vs. Location

Two easily confused names:

- `Location` is commonly used with `3xx` redirect responses or `201 Created` to point to a target URI or newly created resource URI.
- `Content-Location` describes a URI referring to the **representation in the response**. It does not instruct the client to navigate to that URI and does not replace `3xx` codes.

For example, `GET /v1/report` returning the Vietnamese version may include `Content-Location: /v1/report?lang=vi` while remaining `200 OK`, not a redirect.

### 6.4. Validators and Cache Metadata

Not all of the following belong strictly to representation metadata, yet they are usually **read alongside** representation fields:

| Field | Role when handling representations |
|---|---|
| `ETag` | Validator identifying the version of the selected representation; used with `If-None-Match` or `If-Match` per respective rules |
| `Last-Modified` | Modification timestamp metadata, usable with `If-Modified-Since` |
| `Cache-Control` | Controls cache storage, reuse, and revalidation |
| `Vary` | Tells caches which request headers influenced representation selection |
| `Content-Range` | On `206 Partial Content`, describes the returned slice of the full representation |
| `Content-Disposition` | Guides presentation/download behavior, optionally suggesting a filename |

Do not lump everything into "body format": `ETag` does not replace `Content-Type`; `Cache-Control` does not select a JSON decoder; `Content-Disposition` does not define a media type.

## 7. Content Negotiation and Vary

The same URL can serve different variants depending on request headers:

```http
GET /guide HTTP/1.1
Host: docs.example.test
Accept: text/html
Accept-Language: vi
Accept-Encoding: gzip, br

```

The server might select compressed Vietnamese HTML:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding
ETag: "guide-vi-gzip-v3"
Transfer-Encoding: chunked

[Chunks carrying gzip-compressed HTML content]
```

In this example:

1. `Accept`, `Accept-Language`, and `Accept-Encoding` belong to the **request**: client preferences/capabilities.
2. `Content-Type`, `Content-Language`, and `Content-Encoding` belong to the **response**: describing the representation selected by the server.
3. `Vary` informs caches about request headers involved in selecting the representation. A response cached for `Accept-Language: en` must not be served blindly for Vietnamese requests when variant selection mismatches.
4. `ETag` binds to the selected representation; compressed and uncompressed variants must obey corresponding validator/representation rules.

If the server has no representation matching negotiation preferences, it **may** return `406 Not Acceptable`. By contrast, `415 Unsupported Media Type` refers to **the format of the request content sent by the client**, not the response representation the client asked for.

**Do not read Content-Type in isolation:** gzipped HTML still declares `Content-Type: text/html`; the client must handle `Content-Encoding` before parsing HTML. If you receive `Content-Type: application/problem+json` on an error response, inspect the status and error body per contract instead of parsing it as the success schema.

## 8. Partial Downloads: Content-Length Differs from Total Resource Size

When a client uses the `Range` header to request a slice of data, the server may return `206 Partial Content`:

```http
GET /files/archive.bin HTTP/1.1
Host: files.example.test
Range: bytes=0-3

HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-3/100
Content-Length: 4

DATA
```

Explanation:

- `Content-Range: bytes 0-3/100`: returns bytes at offsets 0 through 3 out of the full 100-byte representation.
- `Content-Length: 4`: the **current** response contains exactly 4 content bytes.
- `Content-Type: application/octet-stream`: media type of the delivered content.
- Receiving `206` does not mean the 100-byte file finished downloading.

If the server returns **multiple ranges** in one response, the overall `Content-Type` is typically `multipart/byteranges`, with each part carrying its own headers. In that case, the response's overall `Content-Length` (if present) includes the multipart framing plus all data parts, not simply the sum of requested byte ranges.

## 9. HTTP Versions and Message Boundaries

`Content-Type` and `Content-Length` semantics remain identical, while **transmission** differs across versions:

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Status code | Line `HTTP/1.1 200 OK` | `:status` pseudo-header | `:status` pseudo-header |
| Headers | Text lines ending with blank line | HEADERS frames | HEADERS frames over QUIC |
| Content | Bytes after headers, delimited by message framing rules | DATA frames on stream | DATA frames on stream |
| Is Content-Length required? | No, depends on framing/status/method | No | No |
| Is `Transfer-Encoding: chunked` used? | Yes, in appropriate cases | No | No |

In HTTP/2 and HTTP/3, if `Content-Length` appears on a response with content, its value must be consistent with the content size per protocol rules; stream termination does not rely solely on that number. The HTTP library is the right place to decode framing and hand status, headers, and body to application code.

**Receiving status `200` and `Content-Type: application/json` does not prove the full JSON arrived.** If the connection drops before all framed bytes arrive, or the stream errors, the client must report a transport failure. Conversely, `204`/`304` and `HEAD` responses **intentionally have no body** and must not be flagged as incomplete downloads.

## 10. Observing in Practice with curl

The following URLs are syntax examples to adapt to a test endpoint you control:

```bash
# Print response headers and body; inspect Content-Type/Content-Length.
curl --http1.1 -i https://api.example.test/v1/products/42

# Send HEAD: metadata may describe GET, but no body arrives.
curl --http1.1 -I https://api.example.test/hello

# Allow compressed transfer and decode automatically in curl.
curl --http1.1 --compressed -i https://docs.example.test/guide

# Request Vietnamese JSON variant; observe Vary and Content-Language.
curl --http1.1 -i \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  https://api.example.test/v1/guide

# Request the first four bytes of a file.
curl --http1.1 -i \
  -H 'Range: bytes=0-3' \
  https://files.example.test/files/archive.bin

# Trace request/response exchange to inspect framing.
curl --http1.1 -v https://api.example.test/v1/products/42
```

Observations:

- `-i` prints response headers along with returned data; `-I` **sends HEAD**. They are not equivalent.
- `--compressed` advertises content codings curl supports and normally **decompresses before outputting the body**. Thus, bytes observed by the consumer can differ from the wire `Content-Length` of compressed content.
- `-v` can expose HTTP-layer traces and intermediate exchange headers; do not publish logs containing tokens/cookies.
- `Range` does not force a server to always return `206`; always **check the actual status**.

## 11. Java 11+: Reading Media Type, Length, and Content Coding

This example uses `java.net.http.HttpClient` to read **response status + headers + content bytes**. To remain self-contained, the code only verifies JSON media type and prints text without parsing against a business schema.

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.zip.GZIPInputStream;

public class InspectRepresentation {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/products/42"))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<byte[]> response =
                client.send(request, HttpResponse.BodyHandlers.ofByteArray());

        int status = response.statusCode();
        String rawType = response.headers()
                .firstValue("Content-Type").orElse("");
        String mediaType = rawType.split(";", 2)[0]
                .trim().toLowerCase(Locale.ROOT);
        String coding = response.headers()
                .firstValue("Content-Encoding").orElse("identity");
        String length = response.headers()
                .firstValue("Content-Length").orElse("(none)");

        System.out.println("Status: " + status);
        System.out.println("Content-Type: " + rawType);
        System.out.println("Content-Encoding: " + coding);
        System.out.println("Content-Length header: " + length);

        if (status == 204 || status == 304) {
            System.out.println("No response content.");
            return;
        }
        if (status < 200 || status >= 300) {
            System.out.println("Handle HTTP response per status and API contract.");
            return;
        }

        byte[] body = response.body();
        if ("gzip".equalsIgnoreCase(coding)) {
            try (GZIPInputStream gzip =
                    new GZIPInputStream(new ByteArrayInputStream(body))) {
                body = gzip.readAllBytes();
            }
        } else if (!"identity".equalsIgnoreCase(coding)) {
            throw new IOException("Unsupported content coding: " + coding);
        }

        if (!"application/json".equals(mediaType)
                && !mediaType.endsWith("+json")) {
            throw new IllegalStateException("Response does not have JSON media type");
        }
        String jsonText = new String(body, StandardCharsets.UTF_8);
        System.out.println("Bytes after decoding content coding: " + body.length);
        System.out.println("JSON text: " + jsonText);
        // Next: parse JSON and validate schema with an appropriate JSON library.
    }
}
```

This example assumes the application receives un-gunzipped content bytes from the body handler; if your HTTP client or an intermediary layer **already decompressed it**, do not gunzip a second time. In production systems, know your library's behavior, bound body size and decompression expansion, set timeouts, handle exceptions, and avoid printing sensitive data. `BodyHandlers.ofByteArray()` loads the entire body into RAM and suits only small resources; use streaming for large files.

Crucially, **never use `Content-Length` to allocate unbounded memory or assume payload validity**. `Content-Length` can be absent, can describe compressed bytes, and clients still rely on the HTTP library to confirm byte completeness and stream completion.

## 12. Common Mistakes When Reading Metadata

| Misconception | What is wrong? | Fix |
|---|---|---|
| "Sending `Accept: application/json` guarantees JSON back." | Server/proxy may return `406`, HTML errors, or another media type | Inspect actual `Content-Type` and status |
| "`Content-Length` is a character count." | UTF-8 and binary data use multiple bytes per character/unit | Treat it as **bytes** |
| "Content-Length is the decompressed size." | Content coding changes transmitted byte count | Distinguish encoded content bytes from decoded data |
| "No Content-Length means no body." | Streaming/chunked and HTTP/2/3 framing exist | Let the HTTP parser read per protocol |
| "`HEAD 200` with `Content-Length: 11` means read 11 bytes." | HEAD carries no body | Handle according to method |
| "`204` can include `Content-Length: 0`." | Forbidden by `204` semantics | Omit the field |
| "`304` with `Content-Length` means read a body." | `304` has no body; field may describe corresponding `200` | Reuse cached representation |
| "`Content-Language: vi` means UTF-8." | Language differs from charset | Read charset/media type rules |
| "`Content-Location` forces client redirect." | It is representation metadata | Trigger redirects only on appropriate status/directives |
| "Downloading 4 bytes with `206` means whole file arrived." | `Content-Length` is current response content length | Read `Content-Range` |
| "Receiving `200` means body is complete." | Connection may drop mid-transfer | Check stream/framing completion and I/O errors |

## 13. Response Analysis Exercises

Determine the media type, content length, and how the client should handle each case.

**A — HEAD with Content-Length:**

```http
HTTP/1.1 200 OK
Content-Type: image/png
Content-Length: 8192

```

Given the request was `HEAD /avatar.png`, how many body bytes did the client receive?

**B — Compressed JSON:**

```text
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 100
```

The server transmits 100 bytes of compressed content. After decompression, could the JSON be 350 bytes long?

**C — Content negotiation:**

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept-Language: vi

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language
Connection: close

<html><body>Manual</body></html>
```

What does the client learn about language, charset, and cache variants?

**D — Cache validation:**

```http
HTTP/1.1 304 Not Modified
ETag: "hello-v1"
Content-Length: 11

```

Should the client read 11 more bytes after the headers? Under what condition is `11` valid?

**E — Range download:**

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-3/100
Content-Length: 4

DATA
```

How many bytes is the full file, and how many content bytes are in this response?

**Answers and explanations:**

1. **A:** Zero body bytes; `HEAD` returns metadata only. `8192` may describe the content length of the corresponding `GET`.
2. **B:** Yes. `Content-Length: 100` counts bytes of the content **after gzip content coding** in the response; the decompressed JSON byte count can differ, e.g., 350.
3. **C:** The media type is HTML, charset is UTF-8, and content targets Vietnamese. `Vary: Accept-Language` instructs caches to factor in the client's requested language when selecting the matching variant.
4. **D:** No; `304` has no body. The value `11` is permitted only if it equals the content length of the corresponding `200`.
5. **E:** The full representation is 100 bytes, whereas the slice returned in this response is 4 content bytes. The client has not downloaded the entire file yet.

## 14. A Consistent Process for Reading Metadata

When debugging a response, check in order:

1. **Identify request method, URL, and HTTP status.** `HEAD`, `204`, and `304` have special body rules.
2. **Check `Content-Type`.** Select the right parser/decoder, validate against the contract, and never assume everything is JSON.
3. **Check `Content-Encoding` and charset where applicable.** Separate compressed wire bytes from decompressed bytes and UTF-8 text.
4. **Interpret `Content-Length` in context.** Value is in bytes; it may be absent, or have special meaning on HEAD/304.
5. **Verify content boundaries and completeness.** Rely on the HTTP library and framing for HTTP/1.1, HTTP/2, or HTTP/3; report an error if the stream truncates abnormally.
6. **Read auxiliary metadata.** Inspect `Content-Language`, `Content-Location`, `ETag`, `Vary`, `Cache-Control`, and `Content-Range` as needed.
7. **Interpret data and business outcome.** Parse only after content is complete, type/format matches, and schema is validated.

**Core principle:** `Content-Type` tells you **what form the content takes**, `Content-Length` tells you **how many content bytes exist when valid**, and the other metadata fields tell you **which representation was selected and how it was processed**. Always combine them with request method, status, content coding, caching, and HTTP version to read client–server messages accurately.
