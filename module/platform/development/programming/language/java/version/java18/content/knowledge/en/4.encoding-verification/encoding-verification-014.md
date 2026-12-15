# Verifying Vietnamese Data over HTTP Using `Content-Type`, Charset, and Byte Contents

## 1. Why Verify Both Headers and Bytes?

HTTP transports content as bytes. When sending or receiving Vietnamese text, verify three independent things: the body's media type, the charset used to convert bytes into characters, and whether the actual bytes are valid under the declared charset.

`Content-Type` describes the representation in the body and its media-type parameters. It is metadata; it does not transform bytes. If a server sends Windows-1258 bytes while declaring `charset=UTF-8`, a client trusting the header will misdecode them.

**Verification principle:** read the header, preserve the raw bytes, choose the charset per the media-type contract, decode strictly when integrity is required, and then compare contents. Never merely look at text in a browser or log and conclude the encoding is right.

This lesson belongs to the **Encoding Verification** chapter of the `JAVA_VERSION_JAVA18` module. The content uses the modern Java HTTP Client and focuses on `Content-Type`, UTF-8, and inspecting actual bytes.

## 2. Distinguishing HTTP Headers

### 2.1. `Content-Type` Describes the Current Representation

Example:

```http
Content-Type: text/plain; charset=UTF-8
```

`text/plain` is the media type; `charset=UTF-8` is the parameter describing how text was encoded into bytes. A request header describes the body sent by the client; a response header describes the body returned by the server.

| Component | Example | Meaning |
| --- | --- | --- |
| Type/subtype | `text/plain` | Plain text |
| Type/subtype | `application/json` | JSON content |
| Parameter | `charset=UTF-8` | Charset when the media type defines this parameter |
| Parameter | `boundary=...` | Boundary between multipart sections |

Type, subtype, parameter names, and charset names are case-insensitive. `UTF-8` and `utf-8` refer to the same charset in Java.

### 2.2. `Accept` Does Not Replace `Content-Type`

`Accept` tells the server which representations the client wants to receive. `Content-Type` describes the kind of body actually sent.

```http
GET /greeting HTTP/1.1
Accept: text/plain
```

The client requests a `text/plain` response. The server must still describe the actual response using `Content-Type`. Never use `Accept` to infer the response charset unless the API contract specifies doing so.

### 2.3. `Content-Encoding` Is Not a Charset

`Content-Encoding` describes content coding, commonly compression such as gzip. It does not specify how to map bytes to characters.

```http
Content-Type: text/plain; charset=UTF-8
Content-Encoding: gzip
```

The processing order is to decompress the content coding first, and then decode the representation bytes using the charset. Never decode UTF-8 directly on still-compressed gzip bytes.

## 3. Selecting Charset by Media Type

Not every media type defines a `charset` parameter. Follow the format specification rather than applying one rule blindly to every response.

### 3.1. `text/plain`

For plain text, declare the charset explicitly when the API allows it:

```http
Content-Type: text/plain; charset=UTF-8
```

The client can use the parameter to decode the body. If the header omits the charset, do not automatically infer UTF-8 merely because the server runs JDK 18+. The server JVM's default charset is not metadata transmitted over HTTP. Both sides need an explicit default-charset contract or the server should declare the charset.

### 3.2. `application/json`

JSON exchanged between systems outside a closed ecosystem must use UTF-8 per RFC 8259. The JSON specification does not define a `charset` parameter for `application/json`; if the header happens to include `charset=UTF-8`, that parameter does not alter JSON decoding rules.

Example response:

```http
Content-Type: application/json
```

Clients should not require `charset=UTF-8` before accepting JSON. RFC 8259 also specifies that generators must not prepend a BOM to JSON text transmitted over a network. Parsers may be permitted to ignore a BOM if received, yet applications should not depend on that.

### 3.3. Other Media Types

- `text/html`: follow HTML charset rules and document metadata.
- `application/xml` or `text/xml`: follow XML encoding rules and the specific media type.
- `application/octet-stream`: binary data; do not decode into text without a contract.
- `multipart/form-data`: each part has its own headers and rules; do not assume the entire body shares one charset.

## 4. Sending Vietnamese with the Java HTTP Client

The Java HTTP Client resides in module `java.net.http` since Java 11 and remains supported on modern JDKs. Encode the body explicitly and set the matching `Content-Type`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

String json = """
        {"message":"Xin chào Việt Nam 🙂"}
        """;

byte[] requestBytes = json.getBytes(StandardCharsets.UTF_8);

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.test/messages"))
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofByteArray(requestBytes))
        .build();

HttpClient client = HttpClient.newHttpClient();

HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

System.out.println("HTTP status = " + response.statusCode());
System.out.println("Response bytes = " + response.body().length);
```

In this example:

- `getBytes(StandardCharsets.UTF_8)` produces UTF-8 bytes.
- `Content-Type: application/json` describes the request body.
- `Accept: application/json` indicates the desired response media type.
- `BodyPublishers.ofByteArray` sends the exact byte array created.
- `BodyHandlers.ofByteArray` keeps the response bytes so the application can verify them itself.

`HttpRequest.BodyPublishers.ofString(json)` also encodes the body as UTF-8 per the API contract, yet you must still set `Content-Type` manually; body publishers do not infer media types.

### 4.1. Do Not Use Character Count as Content-Length

HTTP counts octets (bytes), not Java characters. Accented Vietnamese characters and emoji can span multiple UTF-8 bytes.

```java
String text = "Xin chào 🙂";

int utf16Units = text.length();
int utf8Bytes = text.getBytes(StandardCharsets.UTF_8).length;

System.out.println("String.length = " + utf16Units);
System.out.println("UTF-8 bytes = " + utf8Bytes);
```

Do not set `Content-Length` manually to `text.length()`. `BodyPublishers.ofByteArray` knows the byte array's length. When logging payload length, use `requestBytes.length`.

## 5. Receiving Responses: Keep Bytes Before Decoding

### 5.1. Why Is `BodyHandlers.ofByteArray()` Useful?

`HttpResponse.BodyHandlers.ofByteArray()` keeps the body as a `byte[]`. This is ideal when you need to inspect headers, malformed bytes, legacy charsets, or store the raw payload.

`BodyHandlers.ofString()` creates a `String` using UTF-8 per the Java HTTP Client contract. It does not read `Content-Type` to pick an arbitrary charset parameter. If the server returns `text/plain; charset=windows-1258`, `ofString()` does not decode it as Windows-1258 automatically. When honoring the header charset, receive bytes first and decode yourself.

### 5.2. Reading Headers and Body Bytes

```java
import java.util.HexFormat;

String contentType = response.headers()
        .firstValue("Content-Type")
        .orElse("");

byte[] body = response.body();

System.out.println("Content-Type = " + contentType);
System.out.println("Body length = " + body.length);
System.out.println("First bytes = " + HexFormat.of()
        .withUpperCase()
        .formatHex(body, 0, Math.min(body.length, 32)));
```

This is the response header. Do not inspect the request header set by the client and conclude the server returned the right media type.

### 5.3. Checking Media Type Before Decoding

The client should check the status code and media type before decoding. If an API expects JSON yet the server returns an HTML error page or `text/plain`, do not attempt to parse the body as JSON.

Java SE does not include a general parser for all media-type syntax. In production, use a MIME/media-type parser from your project's HTTP library or framework. Avoid naive substring checks like `contains("json")`, which can falsely accept unintended media types.

## 6. Decoding `text/plain` According to the Declared Charset

Example illustrating a `text/plain; charset=UTF-8` response. The parsing helper below handles only simple headers; it does not cover complex quoted parameters. Production applications should use a standard media-type parser.

```java
import java.nio.ByteBuffer;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;

static Charset parseSimpleTextCharset(String contentType) {
    String[] parts = contentType.split(";");

    if (!parts[0].trim().equalsIgnoreCase("text/plain")) {
        throw new IllegalArgumentException(
                "Expected text/plain, got: " + parts[0]);
    }

    for (int i = 1; i < parts.length; i++) {
        String part = parts[i].trim();
        int equals = part.indexOf('=');

        if (equals > 0
                && part.substring(0, equals).trim()
                        .equalsIgnoreCase("charset")) {
            String name = part.substring(equals + 1).trim();

            if (name.startsWith("\"") && name.endsWith("\"")
                    && name.length() >= 2) {
                name = name.substring(1, name.length() - 1);
            }

            return Charset.forName(name);
        }
    }

    throw new IllegalArgumentException(
            "text/plain response must declare charset by API contract");
}

static String decodeStrict(byte[] bytes, Charset charset)
        throws java.nio.charset.CharacterCodingException {
    var decoder = charset.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

    return decoder.decode(ByteBuffer.wrap(bytes)).toString();
}
```

Usage:

```java
String contentType = response.headers()
        .firstValue("Content-Type")
        .orElseThrow();

Charset charset = parseSimpleTextCharset(contentType);
String text = decodeStrict(response.body(), charset);

System.out.println(text);
```

When the parameter is absent, the example rejects the response per API policy to avoid guessing the charset. Other media types may have their own default encoding rules. If the charset name is invalid or unsupported by the runtime, `Charset.forName` can throw `IllegalCharsetNameException` or `UnsupportedCharsetException`. Handle this as a response metadata/contract error rather than silently falling back to `Charset.defaultCharset()`.

## 7. Decoding JSON Under the UTF-8 Contract

For JSON exchanged over HTTP between systems, use UTF-8 per RFC 8259:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeJsonUtf8(byte[] bytes)
        throws java.nio.charset.CharacterCodingException {
    var decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

    return decoder.decode(ByteBuffer.wrap(bytes)).toString();
}
```

Before parsing, verify that the response has a JSON media type accepted by the API, such as `application/json` or a vendor media type with a `+json` suffix if supported by the contract. Then decode strictly as UTF-8 and pass the string to the JSON parser.

Do not use `Content-Type: application/json; charset=windows-1258` to override JSON wire rules. RFC 8259 requires JSON exchanged between systems to use UTF-8 and defines no `charset` parameter for `application/json`.

## 8. Checking Expected UTF-8 Bytes

Pick a string containing Vietnamese diacritics and a non-BMP character to exercise multiple code point classes.

```java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

String expected = "Xin chào Việt Nam 🙂";
byte[] expectedBytes = expected.getBytes(StandardCharsets.UTF_8);

System.out.println(HexFormat.of()
        .withUpperCase()
        .formatHex(expectedBytes));
```

When the endpoint must return this exact byte representation:

```java
byte[] actualBytes = response.body();

if (!java.util.Arrays.equals(expectedBytes, actualBytes)) {
    throw new AssertionError(
            "HTTP payload bytes do not match expected UTF-8");
}
```

Byte comparison is appropriate only when the endpoint is expected to emit the exact byte-for-byte representation without newlines, JSON reformatting, or other valid variations. For JSON, if the server may vary whitespace or property order, parse the JSON and compare structure and values instead of comparing all raw bytes.

### 8.1. Checking a Single Character

The character `à` in UTF-8 has bytes `C3 A0`:

```java
byte[] bytes = "à".getBytes(StandardCharsets.UTF_8);

String hex = HexFormat.of()
        .withUpperCase()
        .formatHex(bytes);

if (!"C3A0".equals(hex)) {
    throw new AssertionError("Unexpected UTF-8 bytes: " + hex);
}
```

If the server sends a standalone `E0` byte while the header declares UTF-8, a strict UTF-8 decoder will report malformed input. Do not switch charsets by guesswork; verify the producer and data contract.

## 9. Server Example: Headers Must Match Written Bytes

On a JDK with the `jdk.httpserver` module, `com.sun.net.httpserver.HttpServer` can stand up a small test endpoint. This is a JDK module API, not a full-featured HTTP framework.

```java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

HttpServer server = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 8080), 0);

server.createContext("/vietnamese", exchange -> {
    byte[] body = "Xin chào Việt Nam 🙂"
            .getBytes(StandardCharsets.UTF_8);

    exchange.getResponseHeaders().set(
            "Content-Type", "text/plain; charset=UTF-8");

    exchange.sendResponseHeaders(200, body.length);

    try (var output = exchange.getResponseBody()) {
        output.write(body);
    }
});

server.start();
```

Key points to notice:

- The body is encoded as UTF-8 before sending.
- `Content-Type` explicitly declares UTF-8.
- The response length uses `body.length` (the byte count), not `String.length()`.
- The server writes the exact byte array used to compute the length.

This example is strictly for development testing. Production code must manage server lifecycle, executors, ports, timeouts, authentication, TLS, and request limits.

## 10. Using `curl` and Hex Tools to Inspect Endpoints

### 10.1. Viewing Response Headers

```bash
curl -i https://example.test/greeting
```

`-i` displays response headers alongside the body. Check status code, `Content-Type`, and related headers. Right headers do not prove right bytes; inspect the body too.

### 10.2. Saving the Body to Inspect Bytes

Linux/macOS:

```bash
curl -sS https://example.test/greeting -o response.bin
xxd -g 1 response.bin
```

Windows PowerShell:

```powershell
curl.exe -sS https://example.test/greeting -o response.bin
Format-Hex .\response.bin
```

Use `curl.exe` on Windows to invoke the real curl binary and avoid PowerShell aliases in older versions. The `-o` flag writes the body to a file so you can inspect bytes independently of terminal rendering.

### 10.3. Sending Requests with an Explicit Media Type

Windows Command Prompt example:

```cmd
curl -i https://example.test/messages ^
  -H "Content-Type: application/json" ^
  -H "Accept: application/json" ^
  --data-binary "@request.json"
```

The `^` is the line-continuation character in Windows Command Prompt. In PowerShell or Linux/macOS, use that shell's continuation syntax or write the command on one line. `--data-binary` transmits the file's bytes without applying the newline conversions of normal text form modes. `request.json` must be created in UTF-8 per the JSON contract.

## 11. Common Bugs When Verifying Vietnamese HTTP Data

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Header says UTF-8 yet Vietnamese is corrupted | Body bytes are not UTF-8 or contain malformed bytes | Save body, inspect hex, decode with UTF-8 `REPORT` |
| `BodyHandlers.ofString()` misreads legacy response | Handler uses UTF-8 and does not pick charset from header | Use `ofByteArray()` then decode per declared charset |
| JSON rejected for lacking `charset=UTF-8` | Client demands a parameter not defined for JSON | Follow RFC 8259: network JSON is UTF-8, `application/json` needs no charset |
| Server sends UTF-8 yet declares another charset | Header does not match representation | Fix producer or header to match actual bytes |
| `Content-Length` mismatch | Character count used instead of byte count | Use byte array and `body.length` |
| Text wrong only in browser | Browser decodes per metadata or media-type rules other than expected | Inspect header and bytes with curl/hex |
| Response is an HTML error yet client parses JSON | Status/media type not checked | Verify status and `Content-Type` |
| Gzipped body decoded directly as UTF-8 | `Content-Encoding` not handled | Decompress before charset decoding |
| `U+FFFD` appears in content | Decoder replaced bytes or source genuinely held replacement char | Preserve raw bytes and use `REPORT` decoder |

## 12. Endpoint Verification Checklist

When verifying a Vietnamese endpoint, proceed in order:

1. Record HTTP status code and URL.
2. Read `Content-Type` from the actual response.
3. Confirm type/subtype matches what the API expects.
4. Determine charset from the parameter or media-type rules.
5. Check `Content-Encoding`; decompress before decoding if needed.
6. Receive the body as `byte[]` to preserve raw bytes.
7. Inspect bytes in hex against known sample strings.
8. Use a `REPORT` decoder when invalid bytes must be rejected.
9. Parse JSON/XML/HTML with the appropriate parser.
10. Compare parsed values rather than relying solely on browser/console display.
11. Verify request body and response body separately.
12. Record headers and sample bytes in regression tests.

### Rules Not to Confuse

- `Content-Type` describes the representation; it does not convert the body.
- `Accept` describes the response the client wants; it does not declare the request body's charset.
- `Content-Encoding` describes content coding; it is not a charset.
- `Content-Length` counts bytes, not characters.
- JDK 18+ default UTF-8 does not force every HTTP body to be UTF-8.
- `application/json` uses UTF-8 on the wire per RFC 8259; no `charset` parameter is needed.
- `BodyHandlers.ofString()` uses UTF-8 per API contract; to honor other charsets, receive bytes first.
- A `REPORT` decoder validates bytes under the chosen charset; it does not auto-detect the source charset.

## 13. Self-Check Exercises

**Exercise 1.** A server returns `Content-Type: text/plain; charset=UTF-8`, yet the body contains a standalone byte `E0`. What should you do?

*Answer:* Preserve the raw bytes and decode UTF-8 with `CodingErrorAction.REPORT`. A standalone byte `E0` is not valid UTF-8; investigate the producer or header rather than guessing another charset.

**Exercise 2.** Why doesn't `Accept: application/json` replace `Content-Type: application/json` in a POST request?

*Answer:* `Accept` describes the response media type the client wants; `Content-Type` describes the request body being sent.

**Exercise 3.** An `application/json` response lacks `charset=UTF-8`. Can the client decode the JSON using UTF-8?

*Answer:* Yes. RFC 8259 mandates that JSON exchanged between systems use UTF-8 and defines no `charset` parameter for `application/json`.

**Exercise 4.** Does `BodyHandlers.ofString()` automatically read `charset=windows-1258` from a response header?

*Answer:* No. The handler builds a String using UTF-8 per the Java HTTP Client contract. To handle another charset, use `ofByteArray()` and decode per media type/contract.

**Exercise 5.** Why must `Content-Length` not be calculated with `String.length()`?

*Answer:* HTTP counts octets. A Vietnamese character or emoji can encode into multiple bytes; you must measure the encoded byte array's length.

**Exercise 6.** If `Content-Encoding: gzip` and `Content-Type: text/plain; charset=UTF-8` are both present, what is the processing order?

*Answer:* Decompress gzip first, then decode the representation bytes into characters using UTF-8.

## 14. Key Takeaways

To verify Vietnamese data over HTTP, cross-check `Content-Type`, the media type's charset rules, and the actual bytes. For `text/plain`, declare the charset explicitly per API contract. For JSON over the network, use UTF-8 per RFC 8259; `application/json` requires no `charset` parameter. Distinguish `Content-Encoding` from charset and measure lengths in bytes.

In the Java HTTP Client, send explicitly encoded bytes and set matching headers. When receiving responses requiring encoding verification, use `BodyHandlers.ofByteArray()` to retain bytes, inspect headers, decode per contract, and use a `REPORT` decoder when integrity is required. Only when headers, bytes, and decoded content align can you conclude the HTTP path for Vietnamese text is sound.

### Official References

- [RFC 9110 — HTTP Semantics: Content-Type, Accept and Content-Encoding](https://www.rfc-editor.org/rfc/rfc9110).
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259).
- [RFC 3629 — UTF-8, a transformation format of ISO 10646](https://www.rfc-editor.org/rfc/rfc3629).
- [Oracle Java SE 24 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/24/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html).
- [Oracle Java SE 24 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/24/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html).
- [Oracle Java SE 24 — HttpHeaders](https://docs.oracle.com/en/java/javase/24/docs/api/java.net.http/java/net/http/HttpHeaders.html).
- [Oracle Java SE 24 — CharsetDecoder](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/nio/charset/CharsetDecoder.html).
