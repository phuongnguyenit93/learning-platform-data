# Content-Type, Charsets, and Payload Semantics in HTTP Requests (Java 11+)

## 1. Objective: Understanding the Exact Bytes Sent Over HTTP

In HTTP, a request may carry a **body**: plain text, JSON, form data, images, PDFs, or other binary bytes. For the server to interpret the body correctly, both sides must agree on **what kind of data it is** and, if textual, **which character encoding maps bytes to characters**.

Two core concepts:

- **`Content-Type`** describes the *media type* of the representation (the format/meaning of the payload being sent), such as `text/plain`, `application/json`, `application/x-www-form-urlencoded`, or `application/octet-stream`.
- **`charset`** is a parameter of **media types that define that parameter**, commonly indicating how bytes are interpreted as characters, such as `text/plain; charset=utf-8`.

However, **headers do not convert data automatically**. If you emit UTF-8 bytes while declaring ISO-8859-1, the server may garble Vietnamese text. Conversely, writing `charset=utf-8` does not magically turn an arbitrary byte array into valid UTF-8.

In Java 11+, the `java.net.http` module provides `HttpClient`, `HttpRequest`, and `HttpResponse` for HTTP communication, along with `BodyPublishers` for creating request bodies and `BodyHandlers` for consuming response bodies.

**Learning objectives:**

1. Read and set `Content-Type` accurately for the body.
2. Produce bytes from a `String` using an explicit charset, especially UTF-8.
3. Distinguish request `Content-Type`, `Accept`, response `Content-Type`, and `Content-Encoding`.
4. Know when to use JSON, form, multipart, or binary payloads.
5. Test both headers and actual bytes; avoid confusing *byte length* with `String` length.
6. Understand edge cases and security concerns when receiving untrusted input.

## 2. Syntax of Content-Type

Example HTTP request sending text:

```http
POST /notes HTTP/1.1
Host: example.com
Content-Type: text/plain; charset=utf-8
Accept: application/json

Xin chào
```

This is an example **illustrating an HTTP message**, not a complete Java program. When transmitted over the wire, the body is **bytes**, not directly the characters displayed above.

Common structure:

```text
Content-Type: type/subtype; parameter=value
```

Where:
- `type/subtype` identifies the content format, such as `text/plain` or `application/json`.
- `; charset=utf-8` is a parameter for media types that support it.
- Media types, parameter names, and charset names are compared case-insensitively according to their respective rules. For example, `Text/Plain; Charset="UTF-8"` carries the same basic meaning as `text/plain; charset=utf-8`.
- Not every media type uses `charset`. Other parameters may carry distinct semantics, such as `boundary` in `multipart/form-data`.

Common forms:

| `Content-Type` | Meaning | Notes |
| --- | --- | --- |
| `text/plain; charset=utf-8` | Plain text encoded in UTF-8. | Appropriate when sending text and the server expects plain text. |
| `text/html; charset=utf-8` | HTML document encoded in UTF-8. | Not the same as plain text; rendering HTML requires safe handling. |
| `application/json` | JSON syntax data. | Interoperable JSON across open systems requires UTF-8 per RFC 8259. |
| `application/x-www-form-urlencoded` | Field pairs encoded per form rules. | Not JSON; `+` typically represents a space inside form values. |
| `multipart/form-data; boundary=...` | Multi-part payload separated by a boundary. | Header and actual byte structure must match. |
| `application/octet-stream` | Binary bytes without a more specific format. | Do not apply a text charset to arbitrary binary bytes. |
| `image/png` | PNG image data. | Do not use a charset to "decode" a PNG file. |
| `application/pdf` | PDF data. | Must be valid PDF bytes; changing the header alone does not produce a PDF. |

**Important note on JSON:** in the `application/json` media type registration under RFC 8259, **no `charset` parameter is defined**; thus `application/json; charset=utf-8` has no added effect for standards-compliant receivers. The proper modern approach for exchanging JSON is to send **UTF-8 bytes** with `Content-Type: application/json`. Some APIs may accept or require a charset parameter by custom convention; follow the API contract, but do not assume it is a general requirement of the JSON standard.

## 3. Charset: The Path from String to Bytes and Back

### 3.1. A Java String Is Not Directly HTTP Bytes

Java's `String` represents text at the character level, not a UTF-8 byte array. To send text over the network, characters must be **encoded into bytes**:

```text
Java String
    |
    | encode(StandardCharsets.UTF_8)
    v
byte[] -- HTTP request body --> server
                                |
                                | decode with the right charset
                                v
                               text
```

In Java 11:

```java
String text = "Xin chào";
byte[] utf8Bytes = text.getBytes(StandardCharsets.UTF_8);

System.out.println(text.length());       // 8 UTF-16 char units
System.out.println(utf8Bytes.length);     // 9 UTF-8 bytes
```

This is an **illustrative code snippet inside a method**, requiring `import java.nio.charset.StandardCharsets`. The letter `à` occupies one UTF-16 `char` unit but **two bytes** in UTF-8, so `8` `char` units yield `9` bytes.

For characters outside the BMP, a single Unicode code point can even take **two Java `char`s** (a surrogate pair) and multiple UTF-8 bytes. Therefore:

- `String.length()` counts **UTF-16 code units**, not bytes.
- `text.getBytes(UTF_8).length` counts **bytes of the UTF-8 encoding**.
- `Content-Length` (when used) is measured in **bytes of the message body**, not the character count of `String`.
- With `Content-Encoding: gzip`, the transmitted byte count can also differ from the uncompressed UTF-8 text byte count.

### 3.2. Match the Charset Used with the Charset Declared

Correct example:

```java
String text = "Xin chào";
HttpRequest request = HttpRequest.newBuilder(uri)
        .header("Content-Type", "text/plain; charset=utf-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                text, StandardCharsets.UTF_8))
        .build();
```

This is an illustrative snippet assuming `URI uri`, required imports, and a client to send the request.

There are **two separate decisions** here:
1. `BodyPublishers.ofString(text, UTF_8)` actually produces UTF-8 bytes.
2. The `Content-Type` header tells the server that the body is plain text encoded in UTF-8.

**Do not treat setting `Content-Type` as an encoding operation.** `HttpClient` does not inspect the charset name in the header and automatically transcode an arbitrary `byte[]` into that encoding. Specify the charset explicitly in the publisher or encoder. `BodyPublishers.ofString(String)` also has an overload defaulting to UTF-8, though writing `StandardCharsets.UTF_8` explicitly makes the contract visible.

### 3.3. What Happens When Charsets Mismatch?

Suppose the client encodes `"café"` in UTF-8 (`é` is two bytes), while the server **mistakenly decodes it as ISO-8859-1**. The result may render garbled text such as `"cafÃ©"`. That is *mojibake*: the bytes are not necessarily corrupt, **the way the bytes were read is wrong**.

Some decoders replace invalid byte sequences with the replacement character `�` rather than throwing an error, so do not assume "decoding threw no exception = valid text." For sensitive data, `CharsetDecoder` with `CodingErrorAction.REPORT` can be used to reject invalid byte sequences per policy.

**Explicitly choosing UTF-8** is the best default for text communication between modern systems, unless the protocol, media type, or API specifies another encoding.

## 4. Distinguishing Commonly Confused Headers

| Header | Who Uses It? | What Does It Describe? |
| --- | --- | --- |
| Request `Content-Type` | Server receiving request | What data format the **client is sending** in the body. |
| Request `Accept` | Server producing response | What media types the **client wants to receive** in the response. |
| Response `Content-Type` | Client receiving response | What data format the **server returned** in the body. |
| `Content-Encoding` | Receiver of the representation | Content coding applied to the data such as `gzip`, which must be decoded before interpreting the media type. |
| `Accept-Encoding` | Server when choosing response | Content codings such as `gzip` that the client accepts. |
| `Content-Length` | Receiver and HTTP layer | Body length in **bytes** when sent. |
| `Transfer-Encoding` | HTTP/1.1 framing layer | Message framing/transfer mechanism such as `chunked`; does **not** specify charset. |

For example, a single request may simultaneously include:

```http
Content-Type: application/json
Accept: application/json
Accept-Encoding: gzip
```

This means: the client is **sending JSON**, wants to receive **JSON**, and indicates it can accept certain response content codings (here gzip). The three headers do not replace one another.

**`Content-Type` does not indicate HTTP status.** A JSON body can accompany status 200, 400, 404, or 500. On the receiving side, inspect `response.statusCode()` and the received payload type separately.

**`Content-Encoding: gzip` is not `charset=gzip`.** Gzip is a byte-level transformation of the representation; charset, where meaningful for the media type, describes how text bytes are interpreted after content coding is removed.

For HTTP/2, framing details differ from HTTP/1.1. Do not manually assign `Transfer-Encoding: chunked` to an HTTP/2 request; let the HTTP library handle the transport framing layer.

## 5. Sending Content-Type in Java 11's `java.net.http`

Common API usage:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

HttpClient client = HttpClient.newHttpClient();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/submit"))
        .header("Content-Type", "text/plain; charset=utf-8")
        .header("Accept", "text/plain")
        .POST(HttpRequest.BodyPublishers.ofString(
                "Xin chào", StandardCharsets.UTF_8))
        .build();

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
```

This is an **illustrative snippet**, which must be placed in a method handling or declaring `IOException` and `InterruptedException`. The endpoint `example.com/submit` is purely an example address, with no guarantee that a live service handles this POST.

Workflow:

1. `HttpClient` manages connections, sends requests, and receives responses; **reuse** a client across multiple requests.
2. `HttpRequest.newBuilder(URI)` creates the request configuration. `header("Content-Type", ...)` attaches body metadata.
3. `BodyPublishers.ofString(..., UTF_8)` converts text into UTF-8 bytes. The header does not add to or validate whether the content is JSON, form, or XML.
4. `build()` produces an immutable request; **nothing has been sent yet**.
5. `client.send(...)` performs the actual I/O.
6. `BodyHandlers.ofString(UTF_8)` decodes the **response** as UTF-8; it has no effect on request encoding.
7. `response.statusCode()` and `response.headers()` inspect results at the HTTP layer.

### Setting the Right Number of Headers

`header(name, value)` **adds** a header value. When you want to guarantee replacing previously added values, use `setHeader(name, value)` on the builder. Do not intentionally produce multiple inconsistent `Content-Type` headers for a single representation.

There is no need to set `Content-Length` manually from `text.length()`. With a `BodyPublisher`, the Java HTTP Client handles computing/transmitting the appropriate length or framing. If the UTF-8 body is 9 bytes long and you manually assign a header of 8, the message may break or be rejected by the library/protocol.

## 6. Complete Java Program: Testing Headers, Bytes, Response Charsets, and Form Data

This example starts an HTTP server **only on loopback `127.0.0.1`** to verify requests/responses locally without Internet access. The client side still uses the **standard `java.net.http` HTTP Client**. The server fixture uses `com.sun.net.httpserver.HttpServer` from the JDK's `jdk.httpserver` module; applications that only act as HTTP clients **do not** need to implement a server like this.

Save the program to **`ContentTypeDemo.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ContentTypeDemo {
    private static void respond(HttpExchange exchange, String contentType,
                                byte[] bytes) throws IOException {
        try {
            exchange.getResponseHeaders().set("Content-Type", contentType);
            exchange.sendResponseHeaders(200, bytes.length);
            try (OutputStream body = exchange.getResponseBody()) {
                body.write(bytes);
            }
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/inspect", exchange -> {
            String type = exchange.getRequestHeaders().getFirst("Content-Type");
            byte[] bytes = exchange.getRequestBody().readAllBytes();
            String text = new String(bytes, StandardCharsets.UTF_8);
            String result = "type=" + type + "\n"
                    + "bytes=" + bytes.length + "\n"
                    + "text=" + text + "\n";
            respond(exchange, "text/plain; charset=utf-8",
                    result.getBytes(StandardCharsets.UTF_8));
        });
        server.createContext("/latin", exchange ->
                respond(exchange, "text/plain; charset=ISO-8859-1",
                        "café".getBytes(StandardCharsets.ISO_8859_1)));
        server.start();

        try {
            URI base = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort());
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();

            String message = "Xin chào";
            HttpRequest post = HttpRequest.newBuilder(base.resolve("/inspect"))
                    .timeout(Duration.ofSeconds(5))
                    .header("Content-Type", "text/plain; charset=utf-8")
                    .header("Accept", "text/plain")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            message, StandardCharsets.UTF_8))
                    .build();
            HttpResponse<String> response = client.send(
                    post, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            System.out.println("post.status=" + response.statusCode());
            System.out.print(response.body());

            HttpRequest get = HttpRequest.newBuilder(base.resolve("/latin"))
                    .GET().build();
            HttpResponse<String> latin = client.send(
                    get, HttpResponse.BodyHandlers.ofString());
            System.out.println("response.type=" + latin.headers()
                    .firstValue("Content-Type").orElse("(missing)"));
            System.out.println("response.text=" + latin.body());

            String form = "name=" + URLEncoder.encode(
                    "Lan Anh", StandardCharsets.UTF_8)
                    + "&city=" + URLEncoder.encode("Hà Nội", StandardCharsets.UTF_8);
            System.out.println("form=" + form);
        } finally {
            server.stop(0);
        }
    }
}
```

Compile and run on a JDK that still supports Java 11:

```bash
javac -encoding UTF-8 --release 11 ContentTypeDemo.java
java ContentTypeDemo
```

**Verified output on JDK 24 when compiled with `--release 11`:**

```text
post.status=200
type=text/plain; charset=utf-8
bytes=9
text=Xin chào
response.type=text/plain; charset=ISO-8859-1
response.text=café
form=name=Lan+Anh&city=H%C3%A0+N%E1%BB%99i
```

Reading the output:

- `post.status=200`: the server received the request and returned a response; the status does not itself prove every other API accepts the same media type.
- `type=text/plain; charset=utf-8`: the server received the exact request header set by the client.
- `bytes=9`: the string `"Xin chào"` was encoded into **9 UTF-8 bytes**, even though `message.length()` is only **8**.
- `text=Xin chào`: the server also used UTF-8 to interpret the request body, so the text was read accurately.
- `response.type=text/plain; charset=ISO-8859-1`: **the response has its own headers**, distinct from the request headers.
- `response.text=café`: `BodyHandlers.ofString()` (without a charset argument) uses the charset from the **response `Content-Type`**. In this example, the body contained ISO-8859-1 bytes, so it was decoded properly.
- `form=...`: `URLEncoder` follows `application/x-www-form-urlencoded` rules: spaces become `+`, and accented letters are encoded into UTF-8 bytes and then `%HH` escapes.

**Fixture limitation:** the `/inspect` handler calls `readAllBytes()` because this example only sends a short test-generated string. Do not copy this unbounded read pattern into a service accepting large/untrusted requests; enforce input size and resource limits before buffering or parsing.

If using `module-info.java`, the module containing the HTTP client requires `requires java.net.http;`. The server fixture program additionally requires `requires jdk.httpserver;`. The example above uses the **classpath** for simplicity with the commands shown.

## 7. JSON Requests: Format and Charset

Suppose the server accepts JSON:

```json
{"name":"Linh","active":true}
```

In Java 11, you can build a body from a **valid** JSON `String`:

```java
String json = "{\"name\":\"Linh\",\"active\":true}";
HttpRequest request = HttpRequest.newBuilder(apiUri)
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();
```

This is an **illustrative snippet**, requiring `apiUri`, imports, and a suitable client to send. `BodyPublishers.ofString` does not validate JSON syntax and **does not serialize Java objects into JSON**. For dynamic data or complex structures, use a standards-compliant JSON library to avoid errors with quotes, backslashes, control characters, or injection flaws.

**RFC 8259 requires JSON exchanged between systems outside a closed ecosystem to use UTF-8.** Since the `application/json` media type does not define a `charset` parameter, putting `charset=utf-8` in the header does not replace actually sending UTF-8 bytes.

If the server returns JSON, `HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)` reads the text; afterward you still must **parse the JSON**, validate schema/field types, and handle the status code. An HTTP 200 does not guarantee the body is valid JSON.

## 8. URL-Encoded Forms: Content-Type Is Not JSON

A simple form may send:

```text
name=Lan+Anh&city=H%C3%A0+N%E1%BB%99i
```

This is an **encoded form body**, not a JSON object or a full URI path.

Building the **field values** in UTF-8:

```java
String form = "name=" + URLEncoder.encode(
        "Lan Anh", StandardCharsets.UTF_8)
        + "&city=" + URLEncoder.encode(
                "Hà Nội", StandardCharsets.UTF_8);

HttpRequest request = HttpRequest.newBuilder(apiUri)
        .header("Content-Type", "application/x-www-form-urlencoded")
        .POST(HttpRequest.BodyPublishers.ofString(
                form, StandardCharsets.UTF_8))
        .build();
```

This is an in-method snippet, not a standalone program. The server must expose an endpoint that understands forms and decodes per form rules; in some APIs, the charset may be agreed upon separately.

**Key details:**
- In **form values**, spaces are typically represented as `+`.
- A **literal** plus sign in data is encoded as `%2B` so it is not interpreted as a space.
- An `&` in a value must be encoded as `%26`; concatenating it raw into the body would cause it to be parsed as a delimiter between fields.
- `URLEncoder` is designed for `application/x-www-form-urlencoded`, **not as a general URL builder** for full URI paths.
- Declaring `application/json` while sending `name=Lan+Anh` misrepresents the data; changing the header does not turn a form into JSON.

## 9. Multipart and Binary Data

### 9.1. Multipart/form-data

When a request contains multiple parts (e.g., text fields and an uploaded file), you commonly see:

```http
Content-Type: multipart/form-data; boundary=demoBoundary
```

The corresponding body contains parts separated by `--demoBoundary`, each with its own metadata such as `Content-Disposition`; a file part may also have its own `Content-Type`.

**Header and body must share the exact same boundary.** Do not simply set `multipart/form-data` (or invent a boundary) and send JSON bytes or a plain string expecting the server to split parts automatically. Java 11's `HttpClient` does not provide a dedicated multipart builder utility on par with `BodyPublishers.ofString`; when full multipart is needed, build a compliant body yourself or choose a suitable library.

### 9.2. Binary Bytes Do Not Use a Text Charset

If the payload is image bytes or a binary file:

```java
byte[] payload = getBinaryData();
HttpRequest upload = HttpRequest.newBuilder(apiUri)
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofByteArray(payload))
        .build();
```

This is an illustrative in-program snippet; `getBinaryData()` and `apiUri` are provided by the application. When the API knows the exact file type, use a specific media type such as `image/png` or `application/pdf` instead of the generic `application/octet-stream` where appropriate.

Do not decode binary bytes into a `String` and arbitrarily re-encode them: doing so can **corrupt the bytes** because many byte sequences are not valid text. For large files, use `BodyPublishers.ofFile(path)` when appropriate and manage size limits, paths, and read permissions.

## 10. Response Content-Type and How BodyHandler Decodes

The response's `Content-Type` can be independent of the request. For example, the server returns:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=ISO-8859-1
```

With Java 11:

```java
HttpResponse<String> automatic = client.send(
        request, HttpResponse.BodyHandlers.ofString());

HttpResponse<String> forcedUtf8 = client.send(
        request, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));
```

This is an **illustrative snippet** showing two separate requests (if both are sent), requiring imports and exception handling. The two approaches have different meanings:

- **`BodyHandlers.ofString()`** picks the charset from the **response `Content-Type`**. If that header is absent or the charset is unsupported, the Java 11 API falls back to **UTF-8**.
- **`BodyHandlers.ofString(StandardCharsets.UTF_8)`** always uses **the caller-specified UTF-8** to decode the body, even if the header declares a different charset.

The program in Section 6 demonstrates that `ofString()` reads `"café"` accurately from ISO-8859-1 bytes. If you force UTF-8 on invalid ISO-8859-1 bytes, the result may contain replacement characters. Do not force an arbitrary charset and blame the HTTP client for corrupted data.

When handling untrusted or large responses, `BodyHandlers.ofString` can hold significant data in RAM. Alternatives:
- `BodyHandlers.ofByteArray()` retrieves raw bytes for custom inspection/decoding, though it still buffers all bytes in memory.
- `BodyHandlers.ofInputStream()` allows streaming and bounding bytes read; the stream must be **closed** when done.
- `BodyHandlers.ofFile(path)` writes to a file; control permissions and handle temporary/safe file handling.
- `BodyHandlers.discarding()` discards the body when you are certain the content is not needed.

**Do not assume `HttpClient` automatically decompresses every `Content-Encoding`.** When a server returns a compressed response, verify your environment's handling and design an appropriate body handler/decompression step; `Content-Type` describes the content **after** all content codings have been decoded in the proper order.

## 11. What Happens When Content-Type Is Missing or Wrong?

### 11.1. Missing Content-Type

HTTP allows messages without a `Content-Type` header in certain situations. The receiver may not know the format; there is no guarantee all servers/clients will "guess" the same way. **For APIs you control, send the accurate `Content-Type` whenever there is a body** instead of relying on guesswork or sniffing.

Do not state that missing `Content-Type` always causes rejection. Depending on the endpoint, a server may accept it, apply a default, or return an error.

### 11.2. Wrong Media Type in Header

For example, sending JSON bytes while setting `Content-Type: text/plain`. A server expecting JSON may reject it with **415 Unsupported Media Type** or process it differently per contract. Declaring the right media type with syntactically invalid body data may be rejected with **400 Bad Request**, though **the exact status code is decided by the server**.

Do not treat `Content-Type: application/json` as proof that the body is actually JSON. Always parse and validate against a schema.

### 11.3. Right Media Type, Wrong Charset

You may encounter garbled text, `�` characters, or parse errors. When debugging, check:
1. Which charset was used to **encode the body into bytes**?
2. What is the actual `Content-Type` header on the request or response?
3. Which charset is the server/client using to decode?
4. Is there a compression layer (`Content-Encoding`), proxy, or data transformation in between?
5. Was the data encoded or decoded **twice**?

Use hex bytes or compare `byte[]` in a test environment to pinpoint the bug rather than repeatedly changing headers without checking the actual bytes.

## 12. Testing, Security, and Data Limits

### 12.1. Test Cases You Should Have

| Test Case | What to Verify |
| --- | --- |
| ASCII text | Right header and body bytes match expected encoding. |
| Accented Vietnamese text | Accurate UTF-8 byte count; round-trip characters match. |
| Emoji / non-BMP Unicode | Do not confuse `String` length with bytes or code points. |
| Mismatched charset | System detects or handles error per policy instead of silently storing garbled data. |
| Missing/wrong `Content-Type` | Application responds per clear contract; do not assume a fixed status code. |
| Malformed JSON | Parser/validator rejects it rather than relying only on the header. |
| Form with `+`, `&`, spaces | Encodes/decodes properly per `application/x-www-form-urlencoded`. |
| Binary file | Bytes are preserved untouched; not converted to `String` arbitrarily. |
| Large body | Enforces byte, memory, time, and cancellation limits. |
| Content coding | If `gzip`, decompression happens at the right layer without confusing `Content-Type`. |

### 12.2. Never Trust Content-Type Declared by an Untrusted Party

On a server receiving uploads, `Content-Type: image/png` is only a **metadata claim** from the client. It **does not prove** the body bytes are a valid PNG image, nor does it prove the file is safe. If business logic requires checking file types, verify the actual magic bytes/format, enforce size caps, and use trusted parsers; never rely solely on filename extensions or headers.

When displaying user-supplied content on the web, `text/html` can carry scripts; apply output encoding/sanitization and appropriate protective headers/policies. Never turn untrusted data into HTML simply by setting a header. If a server wants browsers not to MIME-sniff, consider `X-Content-Type-Options: nosniff` in appropriate browser response contexts.

### 12.3. Memory Limits and Never Logging Secrets

`BodyHandlers.ofString()` and `ofByteArray()` can read the entire body into memory; for untrusted endpoints, enforce timeouts and byte limits, and consider bounded streaming.

Never log full bodies containing passwords, tokens, cookies, PII, or private data. When testing requires inspecting bodies, use nonsensitive dummy payloads like the localhost example.

### 12.4. A Note on Charsets and Security

If a security layer inspects text decoded with charset A while another component decodes the same bytes with charset B, the two components can interpret **different content**. Standardize media types/charsets at trust boundaries, reject malformed encodings when needed, and always validate syntax, resource limits, and authorization independently of headers.

## 13. Common Errors and Fixes

| Misconception / Error | Why It Is Wrong | Fix |
| --- | --- | --- |
| Setting `Content-Type: text/plain; charset=utf-8` alone sends UTF-8 | The header does not encode the body. | Produce bytes using `StandardCharsets.UTF_8` in the publisher/encoder. |
| Thinking `String.length()` equals `Content-Length` | UTF-16 code units differ from encoded byte count. | Measure `getBytes(UTF_8).length` when byte count is needed. |
| Sending JSON with form or plain text `Content-Type` | Media type does not match representation. | Set `application/json` with a valid UTF-8 JSON body. |
| Thinking JSON must always specify `charset=utf-8` | RFC 8259 defines no charset parameter for `application/json`. | Use `application/json`, encode UTF-8 bytes; follow custom contracts only if required. |
| Sending form data with unencoded `&`/`+` | Server may misparse field pairs. | Use `URLEncoder` on **each form value**, not the entire URI. |
| Sending multipart merely by setting the header | Missing boundary and properly structured body bytes. | Construct a compliant multipart body matching the boundary. |
| Reading a binary file with `new String(bytes)` | Arbitrary bytes are not necessarily valid text. | Use `byte[]`, `InputStream`, or file APIs. |
| Thinking `Accept` declares the outgoing body type | `Accept` describes the desired response. | Use request `Content-Type` for the outgoing body. |
| Thinking `Content-Encoding: gzip` is a charset | Compression is a content coding layer distinct from charset. | Decode gzip/content coding before interpreting the content format. |
| Calling `BodyHandlers.ofString(UTF_8)` regardless of a Latin-1 response header | Can decode characters incorrectly. | Follow endpoint spec; use `ofString()` to honor the response's charset. |
| Assuming status 200 proves the body is valid | Status and syntax/content are separate validation layers. | Check status, media type, parsing, and schema. |
| Trusting `Content-Type` on uploaded files | Client-supplied header may be wrong or spoofed. | Verify actual content, enforce type and size limits. |

## 14. Practice Questions and Answers

**Question 1.** When sending `"Xin chào"` in UTF-8, is it correct to use `text.length()` as the body length?

**Answer:** No. That is 8 UTF-16 `char` units, but **9 UTF-8 bytes**. Never set `Content-Length` using `String.length()`.

**Question 2.** Does sending JSON body `{"ok":true}` with `Content-Type: text/plain` match the payload semantics?

**Answer:** No, if the endpoint expects JSON. Use `Content-Type: application/json`, a syntactically valid JSON body, and UTF-8 bytes.

**Question 3.** Does `Accept: application/json` cause `BodyPublishers.ofString(...)` to produce JSON?

**Answer:** No. `Accept` is a response preference. The request body must still be serialized by your code and described with the right `Content-Type`.

**Question 4.** A response declares `text/plain; charset=ISO-8859-1`. Are `BodyHandlers.ofString()` and `BodyHandlers.ofString(UTF_8)` always equivalent?

**Answer:** No. The no-arg overload selects the charset from the response `Content-Type` (falling back to UTF-8 per the API); the overload passed UTF-8 forces decoding as UTF-8.

**Question 5.** To send a form value `"a+b & c"`, can you concatenate directly into `"q=" + value`?

**Answer:** No. Plus signs, spaces, and `&` have special meaning in forms. Encode each value using `URLEncoder.encode(value, UTF_8)`.

**Question 6.** For a PNG image file, should you use `Content-Type: image/png; charset=utf-8`?

**Answer:** No. PNG is binary data; `charset` does not interpret PNGs. Send the actual bytes and media type `image/png` if the format matches.

**Question 7.** Does changing the header alone to `multipart/form-data` make a text body valid multipart?

**Answer:** No. The body must have multi-part structure and boundaries matching the header.

**Question 8.** When receiving an upload with `Content-Type: application/pdf`, can you skip byte, size, and filename checks?

**Answer:** No. The header does not prove the content is valid or safe. Validate format, size, path, and storage policies.

**Question 9.** Do `Content-Encoding: gzip` and `Content-Type: application/json` contradict each other?

**Answer:** No. The data is gzip-compressed, and after decompression it represents JSON. These are two different layers of metadata.

## 15. Summary and Standard References

- **`Content-Type` describes the body's format/meaning; it does not convert data.**
- **`charset` specifies how bytes are interpreted as text** when the media type supports that parameter; choose a consistent charset for both encoding and decoding.
- Use **UTF-8** explicitly for text and JSON exchanged between systems; for `application/json`, RFC 8259 **defines no charset parameter**.
- `String.length()` does not measure HTTP bytes. Use `BodyPublishers.ofString(text, UTF_8)` or `getBytes(UTF_8)` to know actual transmitted bytes.
- Request `Content-Type` differs from `Accept`; response `Content-Type` applies to the body sent by the server. `Content-Encoding` is not a charset.
- Forms use `application/x-www-form-urlencoded` rules; multipart requires matching boundaries and body structure; binary keeps bytes intact.
- In Java 11, `BodyHandlers.ofString()` decodes using the charset from response `Content-Type`, falling back to UTF-8 when absent or unsupported; the `Charset` overload uses the specified charset.
- When receiving untrusted data, **never blindly trust headers**: verify status, structure, encoding, size, and security.

Official references still applicable:

- [Oracle Java SE 11 — HttpRequest and BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html).
- [Oracle Java SE 11 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html).
- [Oracle Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html).
- [Oracle Java SE 11 — StandardCharsets](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html).
- [RFC 9110 — HTTP Semantics: Content-Type, Content-Encoding, Accept](https://www.rfc-editor.org/rfc/rfc9110.html).
- [RFC 8259 — JSON encoding and application/json media type](https://www.rfc-editor.org/rfc/rfc8259.html).