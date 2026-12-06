# Content-Type and Character Encoding of Text Data

In an HTTP exchange, the client and server send **bytes** to each other. To turn those bytes into meaningful text, the receiver needs to know what format the content belongs to and—for formats that use character encoding—must decode the bytes with the appropriate encoding. The `Content-Type` header is the starting point for understanding both.

This lesson is in the **Content and Formats** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Alongside URLs, methods, status codes, headers, bodies, protocol versions, and connections, understanding `Content-Type` and charsets helps you analyze request–response content accurately, recognize Vietnamese character garbling, distinguish format errors from transport errors, and build semantically sound client–server communication.

## 1. Distinguishing Content Format from Character Encoding

Consider two responses:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Xin chào
```

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<p>Xin chào</p>
```

Both contain Vietnamese characters and both use UTF-8. Yet because their media types differ, the receiver handles them differently:

- `text/plain` is plain text: the character sequence `<p>Xin chào</p>`, if present, is treated as characters to display, not HTML markup.
- `text/html` is an HTML document: the `<p>` and `</p>` tags are interpreted by the HTML parser as markup tags.
- `charset=utf-8` specifies how to convert bytes into characters when that format applies the charset parameter; it does **not** decide between HTML and plain text.

Keep these three distinct layers in mind:

| Layer | Example | Question answered |
|---|---|---|
| **Media type** | `text/html`, `text/plain`, `application/json` | After receiving the content, according to what syntax and semantics should it be understood? |
| **Character encoding (charset)** | `UTF-8`, `ISO-8859-1`, `windows-1252` | How are bytes mapped to Unicode characters? |
| **Text content** | `Xin chào`, `{"message":"Xin chào"}` | What are the actual characters and data? |

A media type does not guarantee valid content: a response declaring `application/json` with a truncated body can still fail to parse. Nor does a charset make JSON or HTML automatically valid; it only participates in decoding.

## 2. From Characters to Bytes and from Bytes Back to Characters

A Unicode string is a collection of **Unicode code points**. UTF-8 is a way of representing those code points as byte sequences using variable-length rules.

For example, the character `é` has code point `U+00E9`:

```text
Visible character:  é
Unicode code point: U+00E9
Encoded with UTF-8: C3 A9       (two bytes, in hex)
Decoded with UTF-8: C3 A9  →  é
```

If the same two bytes `C3 A9` are decoded using `windows-1252`, the result becomes `Ã©`—an example of **mojibake** (garbled characters caused by using the wrong code page).

### Why Does Character Length Differ from Byte Length?

Consider the string `Cà phê`:

| Component | Count |
|---|---:|
| Unicode characters (code points) | 6 |
| Bytes when UTF-8 encoded | 8 |

The characters `C`, space, `p`, and `h` each take one UTF-8 byte; `à` and `ê` each take two bytes. This is why `Content-Length`, when present, is measured in **bytes**, not in character count. With content that has `Content-Encoding`, the byte count of the encoded/compressed data can differ further.

Do not assume one byte equals one character. UTF-8 uses one to four bytes to represent a Unicode code point; meanwhile, a single user-perceived character may consist of multiple code points (for example, a base character with combining marks or certain emojis).

### Encoding and Decoding Are Two Different Operations

```text
Sending application:
Unicode string → UTF-8 encoder → HTTP body bytes

Receiving application:
HTTP body bytes → UTF-8 decoder → Unicode string
                                       ↓
                          HTML/JSON/XML/... parser
```

If the sender encodes in UTF-8 but the receiver decodes with another encoding, the text is corrupted even though the TCP/TLS connection and HTTP message succeed. HTTP status codes, if any, do not necessarily reflect this character encoding error.

## 3. How to Read `Content-Type` and the `charset` Parameter

Example:

```http
Content-Type: text/plain; charset=UTF-8
```

Reading part by part:

- `Content-Type` is the header field name identifying the media type of the representation in the message.
- `text/plain` is `type/subtype`: plain text content.
- `charset=UTF-8` is a **parameter** of the media type: it declares the character encoding name.

You may also encounter:

```http
Content-Type: TEXT/PLAIN; Charset="utf-8"
```

The `type/subtype`, parameter name, and charset name `UTF-8` in the example above are case-insensitive. Double quotes can enclose the parameter value; a valid parser must handle quoted-string syntax instead of treating the quotes as part of the charset name.

There can be multiple parameters depending on the media type definition, but **not every media type allows or gives meaning to `charset`**. For instance, `multipart/form-data` requires the `boundary` parameter to separate parts; `application/json` does not define a `charset` parameter in JSON's media type registration.

Read the media type before interpreting parameters. `Content-Type: application/octet-stream; charset=utf-8` does not automatically turn an arbitrary binary file into readable text.

## 4. When Is UTF-8 the Right Choice?

UTF-8 has important properties for HTTP and integration systems:

1. It can represent all Unicode scalar values, including Vietnamese, most scripts worldwide, and emojis.
2. It is ASCII-compatible in the `00`–`7F` byte range: basic ASCII characters share the same byte values.
3. It is widely used on the Web and is the required format for JSON exchanged between systems outside a closed ecosystem.
4. It has no byte-order (endianness) ambiguity like UTF-16/UTF-32 byte representations; when using standard UTF-8, there is no need to send a byte order mark.

Choose UTF-8 for new APIs and declare it explicitly for media types that support the charset parameter, especially when working with `text/plain` or `text/html`. At the same time, **you must actually encode the bytes as UTF-8**. Changing only the header line while still sending bytes in an old encoding will cause corruption.

### UTF-8 BOM

The UTF-8 byte order mark (BOM) is the three bytes `EF BB BF` at the start of data. UTF-8 does not need a BOM to determine byte order. For plain text or HTML, some decoders recognize the BOM; for JSON exchanged over a network, RFC 8259 requires JSON generators **not to add a BOM**, though parsers may ignore a BOM when compatibility is needed.

Good practice for JSON APIs: send **UTF-8 without BOM**, `Content-Type: application/json`, and valid JSON.

## 5. There Is No Universal Default Charset Rule for All Media Types

Here is a trap that easily leads to bugs when receiving data from legacy systems:

```http
Content-Type: text/plain

Cà phê
```

This header states the body is `text/plain` without specifying the character encoding. **Modern HTTP does not mandate a single universal default charset for all `text/*` content when this parameter is omitted.** How the receiver determines the encoding depends on the media type, usage environment, other specification rules, or application policy.

Therefore, you should not claim that every `text/plain` without `charset` is UTF-8, or that every one is `ISO-8859-1`. A particular system may have its own convention, but that must be treated as **that system's contract**, not a general rule of HTTP.

Practical handling:

- If you **emit plain text**, choose UTF-8, encode properly, and send `Content-Type: text/plain; charset=utf-8`.
- If you **receive text** with a valid charset, apply the corresponding decoder per the media type specification.
- If `charset` is absent or unsupported, apply the format/API contract rules; if undetermined, report an error clearly or follow an agreed fallback policy. Do not silently guess on critical business data.
- If bytes are invalid for the selected charset, whether to reject the message or substitute replacement characters must be specified in the processing contract; do not hide data corruption.

## 6. Special Cases: JSON, HTML, and XML

### JSON: UTF-8, Independent of the `charset` Parameter

Typical API request:

```http
POST /api/messages HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"message":"Chào bạn"}
```

Response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"id":42,"message":"Chào bạn"}
```

For JSON transmitted between systems that are not a closed ecosystem, RFC 8259 specifies the encoding must be **UTF-8**. The `application/json` media type **does not define a `charset` parameter**, so there is no need to treat `charset=utf-8` as mandatory for JSON. Some systems may send this parameter for historical compatibility, but it does not replace the UTF-8 rule of standard JSON.

Only after decoding the bytes with UTF-8 does the application parse JSON and validate the schema. A valid UTF-8 string can still be syntactically invalid JSON or JSON with invalid business data.

In addition to `application/json`, media types with a `+json` suffix such as `application/problem+json` use JSON syntax but have distinct semantics. You cannot just look at the letters `json` and assume the response structures are identical.

### HTML: Can Include an Encoding Declaration Inside the Document

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Trang tiếng Việt</title>
</head>
<body>Xin chào</body>
</html>
```

Here, HTTP's `Content-Type` and the `<meta charset="utf-8">` element both indicate UTF-8. In browser environments, HTML has an algorithm to determine encoding from multiple sources, including transport metadata, BOM, and in-document declarations. To avoid relying on browser precedence/sniffing order, **both declarations must agree** and the actual bytes must also use UTF-8.

`<meta charset>` resides in the **HTML body**, not the HTTP header. It cannot fix every case where a server sends the wrong header; non-browser clients may also ignore this HTML declaration.

### XML: Dedicated Declaration at the Start of the Document

```http
Content-Type: application/xml; charset=utf-8

<?xml version="1.0" encoding="UTF-8"?>
<message>Chào bạn</message>
```

XML can contain its own `encoding` declaration. When working with XML, follow XML's encoding determination rules together with transport metadata. Avoid letting the HTTP `charset` conflict with the `encoding` inside the document; a processor may raise an error or interpret bytes unexpectedly.

**Common takeaway:** to read content properly, examine both the media type and the rules of the specific format. Do not apply a single charset precedence table to JSON, HTML, XML, and plain text alike.

## 7. Request and Response `Content-Type` Are Independent

Suppose a client sends Vietnamese plain text and wants a JSON response:

```http
POST /api/echo HTTP/1.1
Host: api.example.test
Content-Type: text/plain; charset=utf-8
Accept: application/json

Xin chào
```

The server can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"received":"Xin chào","length":8}
```

If the server application defines the `length` field as **the number of Unicode code points**, the value for `Xin chào` is 8; however, that is an API decision, not the meaning of `Content-Length`. The UTF-8 byte length of this string is greater than 8.

Distinction:

| Header/attribute | Where? | Meaning |
|---|---|---|
| Request `Content-Type` | Sent by client | Format and relevant encoding of the request body |
| Request `Accept` | Sent by client | Desired media types for the response |
| Request `Accept-Charset` (rarely used) | Sent by client | Desired charsets for the response, if the protocol/application considers it |
| Response `Content-Type` | Sent by server | Format and relevant encoding of the response body |
| `Content-Length` | Sent by sender | Body length in bytes within the message's semantics/framing, not character count |

`Accept: application/json` does not state how the request body is encoded. Conversely, `Content-Type: text/plain; charset=utf-8` on the request does not force the server to return a `text/plain` response.

If the server does not support the submitted request body type, it may return `415 Unsupported Media Type`. If it cannot produce a response variant matching `Accept`, the server may return `406 Not Acceptable`. These two errors belong to two different sides of format selection.

## 8. Charset in Forms and Multipart

### `application/x-www-form-urlencoded`

A form with two fields:

```text
name = Nguyễn An
city = Hà Nội
```

When using UTF-8 and form-url-encoding, text values are converted into bytes, and unsafe bytes are represented in `%HH` form:

```http
Content-Type: application/x-www-form-urlencoded

name=Nguy%E1%BB%85n+An&city=H%C3%A0+N%E1%BB%99i
```

The `+` sign in this form format represents a space. The decoder must know which encoding the client used; `Content-Type` cannot always declare all form conventions. In HTML form environments, HTML rules and form configuration determine the encoding; for APIs, agree on UTF-8 in the contract.

### `multipart/form-data`

A multipart request has a **top-level `Content-Type` for the whole body** and can have **per-part `Content-Type` headers**:

```http
POST /upload HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=sample123

--sample123
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=utf-8

Báo cáo
--sample123
Content-Disposition: form-data; name="file"; filename="notes.txt"
Content-Type: text/plain; charset=utf-8

Xin chào
--sample123--
```

The snippet above illustrates the logical structure; in real HTTP transmission, MIME lines use CRLF.

- `multipart/form-data; boundary=sample123` specifies how to split the parts, **not a shared charset for all parts**.
- `Content-Type: text/plain; charset=utf-8` inside each part applies only to that part.
- In `multipart/form-data`, a text part may omit `Content-Type`/`charset`; in that case, encoding determination relies on the form's default rules, `_charset_` (if used per RFC 7578), or mutual agreement between the two sides.
- With libraries sending `FormData` or multipart, you usually let the library generate the `boundary` and body structure; setting a wrong `Content-Type` header or omitting `boundary` will cause the server to misparse the body.

## 9. Do Not Confuse Charset with Compression, Language, or Framing

The following response is a completely valid example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
Content-Language: vi

...gzip-compressed bytes...
```

Meaning:

1. `Content-Encoding: gzip`: the body uses gzip content coding; decompress to recover the representation bytes.
2. `Content-Type: text/plain; charset=utf-8`: the representation after decompression is UTF-8 encoded plain text.
3. `Content-Language: vi`: information that the natural language of the representation is Vietnamese.
4. `HTTP/1.1` and framing fields like `Content-Length` or `Transfer-Encoding` define how the message is transported/framed, not the character encoding.

Processing flow on the receiving side:

```text
Transport bytes
   ↓ HTTP message framing
Received content bytes
   ↓ Decode Content-Encoding if present (e.g., gzip)
Representation text bytes
   ↓ Decoder per charset / media type rules
Unicode text
   ↓ Parser per type/subtype
Application data
```

In HTTP/2 and HTTP/3, frame transport differs from HTTP/1.1, but the principle of separating **content charset** from **transport mechanism** remains unchanged. If garbled characters appear, check the decode step; if decompression fails or bytes are missing, inspect content coding and transport first.

## 10. Practicing Encoding and Decoding in Java

Java example explicitly using UTF-8:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class CharsetExample {
    public static void main(String[] args) {
        String original = "Cà phê";

        byte[] encoded = original.getBytes(StandardCharsets.UTF_8);
        String decoded = new String(encoded, StandardCharsets.UTF_8);

        System.out.println(original.length()); // 6 UTF-16 code units in this example
        System.out.println(encoded.length);     // 8 UTF-8 bytes
        System.out.println(decoded);            // Cà phê

        System.out.println(Arrays.toString(encoded));
    }
}
```

Java's `String.length()` returns the number of **UTF-16 code units**, not the number of bytes and not always the number of Unicode code points. In the `Cà phê` example, both code units and code points equal 6, but for certain emojis they differ.

When using Java HTTP Client, you can specify the charset when sending and receiving text data:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class HttpTextExample {
    public static void main(String[] args) throws Exception {
        String body = "Xin chào";

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/echo"))
            .header("Content-Type", "text/plain; charset=utf-8")
            .header("Accept", "text/plain")
            .POST(HttpRequest.BodyPublishers.ofString(body, StandardCharsets.UTF_8))
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        System.out.println(response.statusCode());
        System.out.println(response.headers().firstValue("Content-Type")
            .orElse("(no Content-Type)"));
        System.out.println(response.body());
    }
}
```

The address `api.example.test` is only an example, not a live endpoint to run against. `BodyPublishers.ofString(..., UTF_8)` controls **the request bytes**; `BodyHandlers.ofString(UTF_8)` controls **how Java decodes the response body**. These two choices are independent of the `Content-Type` header line: when the application sets a charset manually, make sure it matches the sent bytes or the charset the server actually uses.

For integrations that need to support multiple charsets, instead of hardcoding `UTF_8` for responses, read `Content-Type` first, verify a valid media type and charset name, and then select the decoder per the contract. Do not manually split the header string by taking everything after `=`, because a header may contain multiple parameters and quoted-strings.

### Verifying Bytes with a Command-Line Tool

Send a UTF-8 text file with the appropriate media type:

```bash
curl -i 'https://api.example.test/echo' \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'Accept: text/plain' \
  --data-binary @message-utf8.txt
```

`--data-binary` sends the file contents as raw bytes instead of treating the data as a form string to process. Ensure `message-utf8.txt` itself was saved in UTF-8. `-i` displays the response headers to verify the format declared by the server.

## 11. Common Issues When Vietnamese Characters Break

| Symptom | Possible cause | How to check |
|---|---|---|
| `Cà phê` displays as something like `CÃ  phÃª` | UTF-8 bytes decoded with a different encoding, such as windows-1252 | Check original bytes and the charset used by the decoder |
| Replacement character `` (`U+FFFD`) appears | Decoder encountered an invalid byte sequence and substituted replacement character | Check actual bytes and decoder error handling |
| JSON parser reports invalid characters | Body is not valid UTF-8, has a BOM rejected by the parser, or invalid JSON syntax | Check `Content-Type`, leading file bytes, validate UTF-8 then validate JSON |
| HTML renders properly in one browser but breaks in another | The two sides determine encoding from different sources | Compare HTTP header, BOM, `<meta charset>`, actual bytes, and each client's behavior |
| Only data read from a legacy system is corrupted | Legacy system uses another code page or double-encodes/decodes | Verify source encoding and end-to-end conversion path |
| String comparisons fail despite looking identical | Unicode can represent combining diacritics with different equivalent code point sequences | Check Unicode normalization (e.g., NFC/NFD); do not confuse with charset |
| `Content-Length` is smaller than expected character count or body gets truncated | Miscounted bytes, incomplete transmission, or confused string length | Measure bytes *after encoding*; inspect actual framing/body |

### Step-by-Step Diagnostic Process

1. **Capture the raw bytes** of the request/response or source file before any decode operations or text edits that could erase the trail.
2. Inspect **the actual `Content-Type`** sent over the network: `type/subtype` and each parameter.
3. Determine **the format's encoding rules**: `text/plain` differs from JSON/HTML/XML; do not assume `charset` means the same thing for every type.
4. Check **`Content-Encoding`** and how developer tools display the content. Some tools automatically decompress or decode, so the displayed text may not match wire bytes.
5. **Decode with the right encoding**, observe invalid byte errors; only then parse JSON/HTML/XML or run business logic.
6. If data is corrupted, trace back to **where it was first encoded**. Adjusting only the response header is insufficient if the body was already corrupted beforehand.

Avoid “fixing” bugs by replacing `Ã©` with `é`. Patching display strings can lose data and does not resolve the root cause: encoding one way and decoding another.

### Security Notes

Declaring `Content-Type` properly helps systems pick the right content parser; it does not by itself make the body safe. For untrusted data, you still need syntax validation, size limits, and proper escaping when rendering HTML. For responses served to browsers, `X-Content-Type-Options: nosniff` can reduce cases where browsers sniff a media type different from the server's declaration.

## 12. Self-Check Scenarios

**Scenario 1.** A request sends `Content-Type: text/plain; charset=utf-8` and `Accept: application/json`. Which part applies to the bytes sent by the client?

**Answer:** `Content-Type` specifies interpreting the request body as `text/plain` using UTF-8; `Accept` only describes the media type the client wants in the response.

**Scenario 2.** A JSON API sends `Content-Type: application/json; charset=ISO-8859-1`. Should you encode the JSON body in ISO-8859-1 to match?

**Answer:** No. Per RFC 8259, JSON exchanged between systems outside a closed ecosystem must use UTF-8; the `application/json` registration does not define a `charset` parameter. This header is misleading and should be fixed on the sender side. The actual data still must be validated.

**Scenario 3.** The server returns `Content-Type: text/plain; charset=utf-8` but a program reads the bytes as windows-1252. How might the character `é` (UTF-8 `C3 A9`) appear?

**Answer:** It may appear as `Ã©`. The error is in the decoder step, not necessarily in the HTTP connection.

**Scenario 4.** A response uses `Content-Type: text/plain; charset=utf-8` and `Content-Encoding: gzip`. Should you decode UTF-8 first or decompress first?

**Answer:** Decompress gzip to get the text bytes first, then decode UTF-8.

**Scenario 5.** In Java, `"Cà phê".length()` returns `6`. Can you use this number as `Content-Length` when sending UTF-8?

**Answer:** No. `length()` counts UTF-16 code units; the UTF-8 byte count in the example is `8`. The HTTP client mechanism normally handles `Content-Length`/framing automatically; do not set it manually from string length.

## Key Takeaways

**`Content-Type` indicates the representation format; `charset` (when supported by the format) describes how to decode bytes into characters.** UTF-8 encoding must actually happen on the sender side, while the receiver must decode properly before syntax parsing and data validation. For JSON, use UTF-8 per RFC 8259; for plain text, declare `charset=utf-8` explicitly; for HTML and XML, avoid conflicts between headers and in-document declarations. Do not treat `Content-Length`, `Content-Encoding`, or `Content-Language` as character encodings.

### References

- [RFC 9110 — HTTP Semantics: Content-Type, Content-Encoding, Accept, and Accept-Charset](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 6657 — Update to MIME regarding "charset" Parameter Handling in Textual Media Types](https://www.rfc-editor.org/rfc/rfc6657.html)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 6838 — Media Type Specifications and Registration Procedures](https://www.rfc-editor.org/rfc/rfc6838.html)
- [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578.html)
- [WHATWG Encoding Standard](https://encoding.spec.whatwg.org/)
- [WHATWG HTML Standard — Character encodings](https://html.spec.whatwg.org/multipage/parsing.html#determining-the-character-encoding)
