# `HttpRequest.BodyPublishers.ofString` with Charset in Java 11

## 1. Overview: Sending a `String` Means Sending Bytes, Not a Java Object

Starting in **Java 11**, the standard HTTP Client resides in module `java.net.http`. When creating an HTTP request with a text body, a common approach is to use:

```java
HttpRequest.BodyPublisher publisher =
        HttpRequest.BodyPublishers.ofString(
                "Xin chào", StandardCharsets.UTF_8);
```

`BodyPublishers.ofString(String, Charset)` creates an `HttpRequest.BodyPublisher` that passes the `String` content through a **character-to-byte encoding** step using the specified charset. This is a key part of the request body: HTTP transmits payload bytes, not `String` objects directly or the UTF-16 code units Java uses to store strings.

Two overloads coexist in Java 11 and modern JDKs:

```java
// Uses UTF-8 by default per API contract.
HttpRequest.BodyPublisher p1 =
        HttpRequest.BodyPublishers.ofString(text);

// Specifies the charset explicitly.
HttpRequest.BodyPublisher p2 =
        HttpRequest.BodyPublishers.ofString(
                text, StandardCharsets.UTF_8);
```

**`ofString(text)` defaults to UTF-8**, not the operating system's default charset. `ofString(text, charset)` uses the exact charset provided by the caller. When both overloads use UTF-8, they produce the exact same byte content for the same `String`.

Point to remember: the **charset encoding the request body** and the **`Content-Type` header describing the request body** are two separate things. `ofString` does not automatically generate a corresponding `Content-Type`.

## 2. Concepts Often Confused

| Concept | Example | Role |
| --- | --- | --- |
| Logical string | `"Xin chào ☕"` | Text content the application wants to send |
| `Charset` | `StandardCharsets.UTF_8` | Rule for converting characters into bytes |
| Body publisher | `BodyPublishers.ofString(text, UTF_8)` | Source supplying bytes to the HTTP Client |
| Media type | `text/plain`, `application/json` | Describes the data format |
| `Content-Type` header | `text/plain; charset=UTF-8` | Helps the receiver know how to interpret the payload |
| Body length | `publisher.contentLength()` | Number of **bytes**, not number of characters |
| `HttpRequest` | `HttpRequest.newBuilder(uri).POST(publisher).build()` | Describes an HTTP request; has not sent data yet |
| `HttpClient` | `client.send(request, handler)` | Sends the request and processes the response |

Data flow:

```text
Java String
    |
    | ofString(body, Charset) — character encoding
    v
byte[] / stream of ByteBuffers from BodyPublisher
    |
    | HttpRequest.POST(publisher) + Content-Type
    v
HttpClient sends HTTP request
    |
    v
Server receives bytes + decodes/parses per Content-Type contract
```

`BodyPublisher` is a `Flow.Publisher<ByteBuffer>`. The HTTP Client subscribes to the publisher when transmitting the body. This **does not mean the text is streamed from a file or socket**: with `ofString`, the application already has the entire `String` and the publisher represents the already-encoded content from that string.

If you need to transfer very large data from another source, consider `ofFile` or `ofInputStream` instead of building a giant `String`; the choice depends on memory, performance, and request replay requirements.

## 3. API: Signatures, Default Charset, and Return Value

### 3.1. Two Main Overloads

```java
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

// String body
HttpRequest.BodyPublisher defaultUtf8 =
        HttpRequest.BodyPublishers.ofString(body);

// String body, Charset charset
HttpRequest.BodyPublisher explicitUtf8 =
        HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8);
```

Both have existed since Java 11. The return type is `HttpRequest.BodyPublisher`, not `String`, `byte[]`, or `HttpRequest`. Calling `ofString` **does not send a request**. You must attach the publisher to an `HttpRequest.Builder` and call `HttpClient.send` or `sendAsync` when you actually want to send over the network.

### 3.2. Use `StandardCharsets` Instead of Guessing the System Charset

Useful standard constants:

- `StandardCharsets.UTF_8` — the preferred choice for modern text APIs; widely compatible and supports Unicode.
- `StandardCharsets.UTF_16BE`, `StandardCharsets.UTF_16LE` — use when a protocol explicitly specifies UTF-16 encoding with a specific byte order.
- `StandardCharsets.UTF_16` — UTF-16 with its own BOM/byte-order convention; **do not assume it is identical to UTF-16BE**.
- `StandardCharsets.ISO_8859_1`, `US_ASCII` — choose only when the endpoint or input format **explicitly specifies it**. They cannot represent all of Unicode and risk data loss.

Typically:

```java
HttpRequest.BodyPublishers.ofString(text, StandardCharsets.UTF_8)
```

is better than relying on the system default charset via operations like **no-arg** `text.getBytes()`. There is no need for `Charset.forName("UTF-8")` when `StandardCharsets.UTF_8` is available—it is both clearer in intent and avoids runtime charset-name typos.

### 3.3. `contentLength()` Measures Encoded Bytes

Example:

```java
String text = "Xin chào ☕";

System.out.println(text.length()); // 10 — UTF-16 units

HttpRequest.BodyPublisher p =
        HttpRequest.BodyPublishers.ofString(
                text, StandardCharsets.UTF_8);

System.out.println(p.contentLength()); // 13 — UTF-8 bytes
```

The string above has 10 UTF-16 code units but encodes to 13 UTF-8 bytes. The character `à` takes 2 UTF-8 bytes and `☕` takes 3 bytes, while plain ASCII letters take 1 byte.

`contentLength()` returns the number of body bytes the publisher expects to emit, **not the number of characters, code points, or total HTTP request length**. The `BodyPublisher` interface allows some other publishers to report `-1` if the length is unknown beforehand, whereas `ofString` knows the encoded content length. For an empty body, the publisher has length 0.

**Do not set `Content-Length` manually using `text.length()`.** The HTTP Client handles framing/request content length based on the body publisher and the corresponding HTTP protocol; this header name may also be restricted by the implementation from arbitrary user assignment.

## 4. Body Charset and `Content-Type` Must Match

A typical UTF-8 `text/plain` request:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

String message = "Xin chào ☕";

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/messages"))
        .header("Content-Type", "text/plain; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                message, StandardCharsets.UTF_8))
        .build();
```

`ofString(..., UTF_8)` determines the **actual bytes**. The header `Content-Type: text/plain; charset=UTF-8` informs the server that the body is plain text encoded in UTF-8. The two parts must agree; Java does not automatically check whether the charset label in the header matches the charset you used to produce the bytes.

Example of an **inconsistent way of writing it**:

```java
// Contract mismatch: body is UTF-16BE but header claims UTF-8.
HttpRequest inconsistent = HttpRequest.newBuilder(
        URI.create("https://api.example.com/messages"))
        .header("Content-Type", "text/plain; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                message, StandardCharsets.UTF_16BE))
        .build();
```

This snippet builds a valid request as far as Java is concerned, yet a server decoding the body as UTF-8 will misread or reject the data. The builder does not automatically transcode UTF-16BE to UTF-8 to match the header.

Some media types have their own charset rules. For example, with JSON exchanged between modern systems, the format per RFC 8259 uses UTF-8 and `Content-Type: application/json` is the standard declaration. For `text/plain`, specifying `charset=UTF-8` explicitly helps avoid ambiguity. **Prioritize the API/server contract**, rather than applying one charset header rule to all media types.

### Does Calling `ofString` Automatically Generate `Content-Type`?

**No.** Compare:

```java
HttpRequest noType = HttpRequest.newBuilder(
        URI.create("https://api.example.com/messages"))
        .POST(HttpRequest.BodyPublishers.ofString(message))
        .build();

System.out.println(
        noType.headers().firstValue("Content-Type").isEmpty());
// true
```

`BodyPublishers.ofString` determines how to convert the string to bytes. If a header is needed, the caller must set `.header("Content-Type", "...")` matching the payload format. Do not assume that specifying a charset automatically implies a media type.

## 5. Runnable Java 11+ Program: Inspecting the Exact Bytes Produced by the Publisher

The following program requires no network: it constructs an HTTP request with `ofString`, then uses a `Flow.Subscriber<ByteBuffer>` to collect the bytes emitted by the publisher. This is a way to **test the publisher**; in production runs, the HTTP Client performs the subscription on the application's behalf.

Save the complete code into **`OfStringCharsetDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Flow;
import java.util.concurrent.TimeUnit;

public class OfStringCharsetDemo {
    // Test helper: collects bytes published by a BodyPublisher.
    static byte[] collect(HttpRequest.BodyPublisher publisher)
            throws Exception {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        CompletableFuture<byte[]> finished = new CompletableFuture<>();

        publisher.subscribe(new Flow.Subscriber<ByteBuffer>() {
            public void onSubscribe(Flow.Subscription subscription) {
                subscription.request(Long.MAX_VALUE);
            }

            public void onNext(ByteBuffer chunk) {
                byte[] bytes = new byte[chunk.remaining()];
                chunk.get(bytes);
                output.write(bytes, 0, bytes.length);
            }

            public void onError(Throwable error) {
                finished.completeExceptionally(error);
            }

            public void onComplete() {
                finished.complete(output.toByteArray());
            }
        });

        return finished.get(5, TimeUnit.SECONDS);
    }

    public static void main(String[] args) throws Exception {
        String text = "Xin ch\u00E0o \u2615";

        HttpRequest.BodyPublisher utf8 =
                HttpRequest.BodyPublishers.ofString(
                        text, StandardCharsets.UTF_8);

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.com/messages"))
                .header("Content-Type",
                        "text/plain; charset=UTF-8")
                .POST(utf8)
                .build();

        byte[] bytes = collect(
                request.bodyPublisher().orElseThrow());

        System.out.println("method=" + request.method());
        System.out.println("contentType=" +
                request.headers()
                        .firstValue("Content-Type").orElse("missing"));
        System.out.println("chars=" + text.length());
        System.out.println("utf8Bytes=" + bytes.length);
        System.out.println("publisherLength=" + utf8.contentLength());
        System.out.println("utf8RoundTrip=" +
                text.equals(new String(bytes, StandardCharsets.UTF_8)));

        System.out.println("defaultIsUtf8=" +
                Arrays.equals(bytes, collect(
                        HttpRequest.BodyPublishers.ofString(text))));

        System.out.println("wrongDecodeWorks=" +
                text.equals(new String(
                        bytes, StandardCharsets.ISO_8859_1)));

        HttpRequest.BodyPublisher utf16 =
                HttpRequest.BodyPublishers.ofString(
                        text, StandardCharsets.UTF_16BE);
        byte[] utf16Bytes = collect(utf16);

        System.out.println("utf16beBytes=" + utf16Bytes.length);
        System.out.println("utf16beRoundTrip=" +
                text.equals(new String(
                        utf16Bytes, StandardCharsets.UTF_16BE)));

        HttpRequest.BodyPublisher latin1 =
                HttpRequest.BodyPublishers.ofString(
                        text, StandardCharsets.ISO_8859_1);
        System.out.println("latin1RoundTrip=" +
                text.equals(new String(
                        collect(latin1), StandardCharsets.ISO_8859_1)));

        HttpRequest noType = HttpRequest.newBuilder(
                URI.create("https://api.example.com/messages"))
                .POST(HttpRequest.BodyPublishers.ofString(text))
                .build();

        System.out.println("contentTypeMissing=" +
                noType.headers()
                        .firstValue("Content-Type").isEmpty());

        System.out.println("emptyLength=" +
                HttpRequest.BodyPublishers.ofString("")
                        .contentLength());
    }
}
```

Compile and run on JDK 11 or later:

```bash
javac --release 11 OfStringCharsetDemo.java
java OfStringCharsetDemo
```

Verified stdout:

```text
method=POST
contentType=text/plain; charset=UTF-8
chars=10
utf8Bytes=13
publisherLength=13
utf8RoundTrip=true
defaultIsUtf8=true
wrongDecodeWorks=false
utf16beBytes=20
utf16beRoundTrip=true
latin1RoundTrip=false
contentTypeMissing=true
emptyLength=0
```

**Explanation:**

1. `method=POST`: the builder was configured to send a POST, but this program **has not called `HttpClient.send`**, so no network connection is made.
2. `contentType=...`: the header was explicitly set with `.header(...)`, not added automatically by `ofString`.
3. `chars=10` differs from `utf8Bytes=13`: the number of UTF-16 units is not the number of UTF-8 bytes.
4. `publisherLength=13`: the publisher knows in advance the byte length to publish.
5. `utf8RoundTrip=true`: decoding with the same UTF-8 recovers the exact string.
6. `defaultIsUtf8=true`: the `ofString(text)` overload produces the same bytes as `ofString(text, UTF_8)`.
7. `wrongDecodeWorks=false`: decoding UTF-8 bytes as Latin-1 produces a different result. The charsets on the two sides do not match.
8. `utf16beBytes=20`: the same 10 UTF-16 code units occupy 20 bytes when encoded as UTF-16BE, because this charset uses 2 bytes per UTF-16 unit in the sample string.
9. `latin1RoundTrip=false`: `ISO_8859_1` cannot represent `☕`, so converting through that charset does not preserve data. This is a **warning failure example**, not a recommendation of Latin-1 for Unicode APIs.
10. `contentTypeMissing=true` confirms `ofString` does not attach a media type; `emptyLength=0` for an empty body.

One technical note: the `Flow.Subscriber` in the example is a test helper that buffers all bytes in RAM and has a timeout, not a default design for large bodies. In practice, `HttpClient` subscribes to consume bytes itself; application code usually only needs `ofString` and the request builder.

## 6. Where Can Charset Misunderstandings Corrupt Data?

### 6.1. Encoding and Decoding Must Agree

For example, encoding `"Xin chào ☕"` in UTF-8 produces bytes. If the receiver decodes those bytes as ISO-8859-1 or UTF-16BE, accented characters and non-ASCII Unicode characters can become corrupted.

```text
Java String Client
      |
      | ofString(body, UTF_8)
      v
UTF-8 bytes  -- HTTP -->  server
                              |
                              | decode UTF-8 (correct) -> original string
                              | decode Latin-1 (wrong) -> garbled text
```

There is no reliable mechanism to auto-detect the charset solely from an arbitrary sequence of bytes. The right approach is to **define the charset in the protocol**, label `Content-Type` appropriately when needed, and apply the same rule on the receiving side.

### 6.2. `String.length()` Is Insufficient to Compute Bytes

In Java, `String.length()` is the number of **UTF-16 code units**, not Unicode code points or bytes. A code point outside the BMP can occupy 2 UTF-16 units; in UTF-8 it is typically 4 bytes. Thus:

```java
String text = "Xin chào ☕";
long charactersAsUtf16Units = text.length(); // 10

int encodedByteLength =
        text.getBytes(StandardCharsets.UTF_8).length; // 13
```

Do not use `String.length()` to calculate `Content-Length` or to slice a byte payload by character length. `BodyPublisher.contentLength()` is what reflects this publisher's body length in bytes.

### 6.3. Unmappable Characters and Replacements

Not every charset includes all of Unicode. With restricted charsets, unrepresentable characters may be **replaced with a replacement character** when encoded via standard string conversion APIs. For example, `ISO_8859_1` lacks `☕`, so encoding and decoding back will not equal the original string.

If the system requires **zero data loss**, prefer UTF-8 if the protocol permits. When forced to use a restricted charset, validate the input character set or use a `CharsetEncoder` with `CodingErrorAction.REPORT` before constructing a publisher from the verified bytes.

Example helper **placed inside a class**, used when a protocol mandates another charset and requires reporting errors instead of silently substituting:

```java
import java.net.http.HttpRequest;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.Charset;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.CharacterCodingException;

static HttpRequest.BodyPublisher encodeStrictly(
        String text, Charset charset)
        throws CharacterCodingException {
    CharsetEncoder encoder = charset.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

    ByteBuffer encoded = encoder.encode(CharBuffer.wrap(text));
    byte[] bytes = new byte[encoded.remaining()];
    encoded.get(bytes);
    return HttpRequest.BodyPublishers.ofByteArray(bytes);
}
```

Why `ofByteArray` is used here: the helper already encoded once using an encoder with an explicit error policy; the publisher just needs to emit **the exact verified bytes**. Simply calling `ofByteArray` does not automatically guarantee the data has the right charset—the caller remains responsible for the byte contents.

### 6.4. Avoid Confusing Character Encoding with Compression or URL Encoding

- Charset encoding: `String -> byte[]` per UTF-8, UTF-16BE, ...
- URL/form percent-encoding: data represented with `%HH` or `+` according to URI/form component rules.
- Compression: compressing bytes with gzip/deflate (if requested), separate from choosing a charset.
- Encryption: cryptographic protection of data; not a `Charset`.

`ofString` performs **charset encoding**; it **does not automatically** JSON-serialize, URL-encode, gzip, generate multipart boundaries, or encrypt. Other transformations must be performed in code or by dedicated libraries according to the format.

## 7. Practical POST Bodies: Plain Text and JSON

### 7.1. Plain Text `text/plain`

Standard example:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

String note = "Đã xử lý đơn hàng #42";

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/notes"))
        .header("Content-Type", "text/plain; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                note, StandardCharsets.UTF_8))
        .build();
```

The `#` sign, spaces, and Vietnamese characters in the **request body** are simply text data; they are not a URI `#fragment`, because the code did not put them in the URL. `ofString` converts the string to UTF-8 bytes; it does not percent-encode `#` in a text body.

### 7.2. JSON Requires Serialization Before Creating the Body

Suppose an endpoint accepts JSON. You can build an `HttpRequest`:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

// Valid JSON pre-built in the example, without free-form user input.
String json = "{\"message\":\"Xin chào ☕\"}";

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/messages"))
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();
```

In JSON exchange between modern systems, **UTF-8** is the standard choice per RFC 8259. The `application/json` header is the common form; do not infer that every JSON endpoint must include a `charset=UTF-8` parameter. Note:

- `ofString` does not validate that the string is valid JSON.
- `ofString` does not escape quotes, backslashes, newlines, or characters requiring JSON escaping.
- Do not concatenate JSON strings manually with unserialized user input; use a JSON serializer (such as Jackson, Gson, or the JSON library chosen by the project) to generate valid JSON text.
- Once you have a valid JSON string, `ofString(json, UTF_8)` is responsible for converting it into bytes.
- The header and server contract determine the content type, not the Java object's properties.

Note that **there is no built-in JSON serializer API in `BodyPublishers.ofString`**. Even when calling `POST(BodyPublishers.ofString(s))`, Java does not treat `s` as an object or JSON format.

### 7.3. Form Body `application/x-www-form-urlencoded`

When an endpoint **specifies** an HTML form body, normalize field names/values per form encoding **before** converting the entire form string to bytes:

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

String value = "C++ & Java";
String form = "message=" +
        URLEncoder.encode(value, StandardCharsets.UTF_8);

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/forms"))
        .header("Content-Type",
                "application/x-www-form-urlencoded; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                form, StandardCharsets.UTF_8))
        .build();

System.out.println(form);
// message=C%2B%2B+%26+Java

System.out.println(request.bodyPublisher()
        .orElseThrow().contentLength());
// 24
```

The two steps serve **different functions**:

1. `URLEncoder.encode(value, UTF_8)` turns the **form value** into `%HH`/`+` characters so `&`, `+`, and special characters do not break form structure.
2. `BodyPublishers.ofString(form, UTF_8)` turns the syntactically valid form string into HTTP body bytes.

Do not use `URLEncoder` on **entire JSON** or `text/plain`. If the server expects `application/json` and the client sends a percent-encoded string, the payload is no longer valid JSON.

## 8. Sending Real Requests: How Does `HttpClient` Use the Publisher?

The exercises above do not need a network to test charsets. When actually sending to a verified endpoint, the typical sequence is:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

// Place inside a method declaring throws Exception.
HttpClient client = HttpClient.newHttpClient();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/messages"))
        .timeout(Duration.ofSeconds(15))
        .header("Content-Type", "text/plain; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                "Xin chào", StandardCharsets.UTF_8))
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

System.out.println(response.statusCode());
```

This is an **illustrative snippet** requiring a real server, with no fixed stdout because the outcome depends on the endpoint, connection, and API. In Java 11, `HttpClient.send` can throw `IOException` or `InterruptedException`; network APIs also require appropriate timeout, retry, and HTTP status handling policies.

**Do not confuse the two encoding directions:**

- `HttpRequest.BodyPublishers.ofString(text, charset)`: **encodes** the **outbound** body.
- `HttpResponse.BodyHandlers.ofString(charset)`: **decodes** the **inbound** response body.

The response charset can differ from the request charset. The no-arg `BodyHandlers.ofString()` follows a policy selecting the charset from the response `Content-Type` with a UTF-8 fallback, but it **does not determine** the request charset. Both directions have separate data contracts.

### Content-Type, Content-Length, and Other Headers

`Content-Type` describes the **payload type**, optionally including a charset per the media type. `Content-Length` (when used) describes the **number of bytes of the payload**. Since `ofString` produces a publisher with a known byte length, the HTTP Client can select suitable framing.

Do not hard-code `Content-Length` using `String.length()`, and do not manually add headers managed/restricted by the HTTP Client. With Java 11 `HttpRequest.Builder`, attempting to set certain headers such as `Content-Length` may be rejected with `IllegalArgumentException`.

Body length also **does not** include headers, HTTP method, URL, or character length in query strings. Verify using `publisher.contentLength()` or the actual encoded byte count.

## 9. Comparing Publishers to Choose the Right One

| Publisher | Input data | Who decides the charset? | When suitable |
| --- | --- | --- | --- |
| `ofString(text)` | `String` | API uses **UTF-8** | Pre-built text/JSON, no other charset needed |
| `ofString(text, charset)` | `String` | Caller passes `Charset` | Want explicit encoding or server requires a specific charset |
| `ofByteArray(bytes)` | Pre-built raw bytes | Whoever created `bytes` | Already encoded with strict control; binary formats |
| `ofFile(path)` | File contents | Does not transcode; sends bytes from file | Payload already exists as a file, avoids building a large string |
| `ofInputStream(supplier)` | Streaming data | Does not transcode; caller must prepare bytes | Incrementally produced body or large stream source |

`ofFile` and `ofInputStream` do not "read a text file and auto-encode to UTF-8". If the file or stream contains bytes in the wrong charset relative to the declared `Content-Type`, the receiver will still fail. With `ofInputStream`, the supplier should provide a suitable stream each time the HTTP Client needs to subscribe/retry.

`ofString` is very convenient for **small or medium** bodies. For very large bodies, holding the entire text and encoded bytes in memory can be inefficient. Consider streaming byte sources, streaming JSON generators, or safely managed temporary files as appropriate. Do not choose a streaming publisher merely because "HTTP can send chunks": that is a different framing layer from whether the source data already resides in RAM.

## 10. Common Pitfalls in Real-World Applications

### Pitfall A: Thinking `ofString(s)` Uses the Machine's Default Charset

False. The Java 11 specification clearly states `ofString(String)` uses **UTF-8**. If the server needs a different charset, use the `Charset` overload and declare the corresponding contract. Do not rely on Windows/Linux differences as an explanation when this overload already defines a fixed charset.

### Pitfall B: Declaring a `Content-Type` Different from the Actual Encoding

For example, header `charset=ISO-8859-1` while the publisher produces UTF-8. If the data is ASCII-only, the bug is easily masked. Once Vietnamese or Unicode characters appear, the failure surfaces. Test with accented and non-ASCII characters.

### Pitfall C: Confusing Character Length with Byte Length

`text.length()` or `text.codePointCount(...)` is not the body length. With Unicode text, `contentLength()` can exceed the character count. Leave HTTP framing calculations to the HTTP Client.

### Pitfall D: Using a Charset That Cannot Represent All Data

Encoding with Latin-1 or US-ASCII can lose characters. If the protocol permits, use UTF-8. If constrained to another charset, validate/strictly encode and report errors when encountering out-of-range characters.

### Pitfall E: Thinking `ofString` Automatically Builds JSON or Forms

`ofString` only encodes the **provided string**. It does not serialize POJOs, percent-encode form fields, or validate JSON against a schema. Format the body properly before publishing.

### Pitfall F: Confusing Request and Response `Content-Type`

Request headers are set by the client for the outbound body. The response is produced by the server; use `BodyHandlers.ofString(charset)` matching the response encoding. Charsets in the two directions may differ.

### Pitfall G: Confusing Building a Request with Sending a Request

`HttpRequest.newBuilder(...).POST(...).build()` only builds an immutable request. You must call `HttpClient.send` or `sendAsync` to perform network I/O. Publisher tests do not prove a remote server received the request.

### Pitfall H: Manually Setting Wrong `Content-Length` or Double-Encoding

The publisher length is the **encoded byte length**. If form fields are already percent-encoded, encode into bytes **only once**. Do not run `URLEncoder.encode` over an already-encoded string and treat it as a raw body.

### Pitfall I: Not Checking Input Unicode Validity

A Java `String` can contain invalid UTF-16 sequences (such as lone surrogates). Convenience transcoding paths may substitute replacement characters; when data integrity matters, validate inputs or use a `CharsetEncoder` configured with `REPORT`.

## 11. Checklist for a Text POST Body

1. Identify the **media type** required by the endpoint: `text/plain`, `application/json`, `application/x-www-form-urlencoded`, or another type.
2. Prepare **logical content** with valid syntax for the media type first. For JSON, use a serializer; for forms, encode each field per form rules.
3. Choose the **Charset** per contract—typically `StandardCharsets.UTF_8`.
4. Create the publisher with `BodyPublishers.ofString(body, UTF_8)`, or `ofString(body)` when intentionally using default UTF-8.
5. Set the `Content-Type` header matching the format and charset according to media type rules.
6. Do not compute `Content-Length` from character count; rely on the publisher's byte length and HTTP Client.
7. For data requiring strict preservation, validate Unicode and handle unsupported charsets instead of accepting silent replacements.
8. Compile and test with Vietnamese, accented characters, non-ASCII characters, and empty strings.
9. Distinguish creating `HttpRequest` from sending via `HttpClient.send/sendAsync`; handle timeouts, response statuses, retries, and security separately.
10. Cross-check logs/tests at the **byte and Content-Type level**, rather than looking solely at how the IDE renders strings.

## 12. Practice Questions (with Answers)

**1.** Which charset does `BodyPublishers.ofString("Xin chào")` use if no second argument is passed?

**Answer:** UTF-8 per the Java 11 contract. It does not depend on the OS default charset.

**2.** What is the difference between `ofString(s)` and `ofString(s, StandardCharsets.UTF_8)`?

**Answer:** For the same `s`, both overloads produce the same UTF-8 body bytes. The two-parameter overload makes the charset explicit and lets you pick a different charset when required by the protocol.

**3.** When `text.length() == 10` and `publisher.contentLength() == 13`, did the publisher get it wrong?

**Answer:** No. `String.length()` counts UTF-16 code units, whereas `contentLength()` counts bytes after encoding; Unicode characters can require multiple bytes in UTF-8.

**4.** Does calling `ofString(text, UTF_16BE)` with header `text/plain; charset=UTF-8` cause a compile error?

**Answer:** No. However, the header and body bytes disagree, and the server may decode the payload incorrectly. The Java builder does not automatically reconcile charsets.

**5.** Does `ofString` automatically add `Content-Type: text/plain; charset=UTF-8`?

**Answer:** No. The caller sets headers when needed; the media type must come from the API contract.

**6.** Should you call `URLEncoder.encode(json, UTF_8)` before `ofString(json, UTF_8)` when sending JSON?

**Answer:** No. `URLEncoder` is for form encoding, not JSON serialization. Build valid JSON with a serializer and encode as UTF-8 with `ofString`.

**7.** When sending a request with `application/x-www-form-urlencoded`, why might both `URLEncoder` and `BodyPublishers.ofString` be needed?

**Answer:** `URLEncoder` protects the structure of `key=value&...` fields, while `ofString` converts the **properly formatted form string** into bytes sent over HTTP.

**8.** Can `BodyHandlers.ofString(StandardCharsets.UTF_8)` be used to control the charset of the request body?

**Answer:** No. `BodyHandlers` handles the **response** body. `BodyPublishers` produces the **request** body.

**9.** If a string contains `☕` and the `ISO_8859_1` charset cannot represent it, is an accurate roundtrip guaranteed?

**Answer:** No. Replacement/data loss can occur. Use UTF-8 if the protocol allows, or a strict encoder that reports errors.

**10.** Has `HttpRequest.newBuilder(uri).POST(publisher).build()` sent bytes to the server yet?

**Answer:** Not yet. It only builds the request; `HttpClient.send` or `sendAsync` is required.

## Official Documentation

- [Oracle Java SE 11 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): `ofString(String)` defaulting to UTF-8 and `ofString(String, Charset)`.
- [Oracle Java SE 26 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): overloads remain supported in current JDKs.
- [Oracle Java SE 11 — HttpRequest.BodyPublisher](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html): publisher extends `Flow.Publisher<ByteBuffer>`, `contentLength()` is in bytes.
- [Oracle Java SE 11 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): `POST`, `header`, `build`, and restricted headers.
- [Oracle Java SE 11 — StandardCharsets](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard supported charsets.
- [Oracle Java SE 11 — CharsetEncoder](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/CharsetEncoder.html): controlling encoding and handling unmappable characters.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html): UTF-8 rules for JSON exchanged between systems.

**Takeaway:** `BodyPublishers.ofString` handles the **String → bytes** step. The single-argument overload uses UTF-8, and the two-argument overload uses the specified charset. The `Content-Type` header must accurately reflect the format and charset; `contentLength()` measures bytes, not characters. Generating JSON, form-encoding, making network calls, and decoding responses are separate responsibilities.