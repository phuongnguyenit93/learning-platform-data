# BodyHandlers.ofString and Charset Decoding of HTTP Responses in Java 11

## Objectives

An HTTP response contains **bytes**, while a Java program processes text using **`String`** (UTF-16). To convert bytes into Vietnamese text, JSON, HTML, or text in another charset, the HTTP Client must **select the right character encoding**. If the wrong one is chosen, the response may still have status 200, yet the content turns into garbled characters (*mojibake*), contains replacement characters `U+FFFD`, or mismatches the original data.

Java 11 provides two factory methods in `java.net.http.HttpResponse.BodyHandlers`:

- **`BodyHandlers.ofString()`:** lets the handler choose the charset based on the **HTTP response `Content-Type`**, defaulting to UTF-8 when no supported charset is present.
- **`BodyHandlers.ofString(Charset charset)`:** uses the **application-specified charset** for decoding, regardless of the charset declared in the response.

After this lesson, you will be able to:

1. Choose the right overload for the API/server contract and accurately explain the **bytes → charset → `String`** path.
2. Distinguish `Content-Type`/`charset` from `Accept`, `Content-Encoding`, Java's `String` type, and the request's source charset.
3. Test UTF-8 with Vietnamese and supplementary characters, ISO-8859-1, UTF-16LE, missing headers, unsupported charsets, and misdeclared headers.
4. Understand behavior for empty bodies, UTF-8 BOM, invalid UTF-8 bytes, and HTTP 404.
5. Use `BodyHandlers.ofByteArray()` together with `CharsetDecoder` when you want to **validate bytes and reject malformed data** instead of accepting replacement characters.
6. Apply these to both `HttpClient.send` and `sendAsync`, avoiding incubator/legacy APIs outside Java 11.

Content is based on the Java SE 11 Javadoc and current JDK versions; `BodyHandlers.ofString` is a supported public API, not a deprecated mechanism.

## 1. HTTP response from bytes to Java String

### 1.1. Bytes, charset, and String are not the same

An HTTP response may look like:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=UTF-8
Content-Length: 5

Hello
~~~

The `Content-Type` header describes the **media type** (here `text/plain`) and may include a `charset` parameter for the body. The HTTP Client receives the body bytes; to obtain an accurate `String`, it must decode bytes using the appropriate charset.

Examples from actual bytes:

| Intended content | Bytes | Correct charset | Result |
| --- | --- | --- | --- |
| `A` | `41` | UTF-8 or ISO-8859-1 | `"A"` |
| `é` | `C3 A9` | UTF-8 | `"é"` |
| `é` | `E9` | ISO-8859-1 | `"é"` |
| `ắ` | `E1 BA AF` | UTF-8 | `"ắ"` |
| `🙂` (U+1F642) | `F0 9F 99 82` | UTF-8 | One Unicode code point, two UTF-16 code units |

The same letter **é** can be encoded differently. If the server sends byte `E9` in ISO-8859-1 and the client reads it as UTF-8, that byte does not form a valid complete UTF-8 sequence. Conversely, if UTF-8 bytes of Vietnamese text are read as ISO-8859-1, the result becomes strange characters even though the network and HTTP worked fine.

**Do not use `String.length()` to infer the number of bytes transmitted.** `String.length()` measures UTF-16 code units; UTF-8 byte length is determined via `string.getBytes(StandardCharsets.UTF_8).length`. A supplementary code point needs two `char`s in Java, yet typically four UTF-8 bytes.

### 1.2. `BodyHandler<String>` and `BodySubscriber<String>`

`HttpResponse.BodyHandlers.ofString(...)` creates an **`HttpResponse.BodyHandler<String>`**. The handler is invoked by the HTTP Client once response headers arrive to select a `BodySubscriber<String>`; the subscriber consumes bytes and completes the result as a `String`.

~~~java
// Illustrative snippet inside a method with existing client/request.
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

String body = response.body();
int status = response.statusCode();
~~~

The type `T` of the response depends on the handler:

| Response handler | Result type | Meaning |
| --- | --- | --- |
| `BodyHandlers.ofString()` | `HttpResponse<String>` | Decodes text using charset from response or fallback. |
| `BodyHandlers.ofString(UTF_8)` | `HttpResponse<String>` | Decodes text with explicitly specified UTF-8. |
| `BodyHandlers.ofByteArray()` | `HttpResponse<byte[]>` | Keeps raw bytes without decoding into text. |
| `BodyHandlers.ofInputStream()` | `HttpResponse<InputStream>` | Reads body as a stream; caller is responsible for consuming/closing. |
| `BodyHandlers.ofFile(path)` | `HttpResponse<Path>` | Writes bytes to a file instead of holding the full String in heap. |

With `ofString`, when `HttpResponse<String>` returns from `send` or when the future completes normally with `sendAsync`, the entire response body has been read and converted to a `String`. There is no need to call `InputStream.read` yourself for this handler.

Built-in BodyHandlers **do not automatically reject a response just because status is 404/500**: status must be checked separately by the application.

## 2. Two `ofString` overloads: charset priority order

### 2.1. `BodyHandlers.ofString()` — following response `Content-Type`

API signature:

~~~java
public static HttpResponse.BodyHandler<String> ofString()
~~~

Per Java 11 Javadoc: the body is decoded using the charset declared in the response's **`Content-Type`**. If **this header is absent or the charset is unsupported**, the handler uses **`StandardCharsets.UTF_8`**.

For example, if the server sends:

~~~http
Content-Type: text/plain; charset=ISO-8859-1
~~~

and the body contains byte `E9`, then:

~~~java
HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
// If the server sends byte E9 and declares ISO-8859-1,
// body contains the exact letter "é".
~~~

Conversely, if the server sends:

~~~http
Content-Type: text/plain; charset=UTF-8
~~~

the handler decodes as UTF-8. If the response lacks `Content-Type`, Java 11 tests will use the UTF-8 fallback; that **does not prove the real server sent UTF-8**. If the server actually sent Latin-1 without the header, the text can still be corrupted.

**Do not assume `text/plain` always has the same default charset across all HTTP standards or a particular framework's conventions.** This is the **specific contract of Java's `BodyHandlers.ofString()`**, not a claim about every HTTP client.

### 2.2. `BodyHandlers.ofString(Charset)` — locking in a charset

API signature:

~~~java
public static HttpResponse.BodyHandler<String> ofString(
        Charset charset)
~~~

Example:

~~~java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
~~~

With this overload, **the specified charset is used to decode the body**, even when the response `Content-Type` states another charset.

This is useful when you have a **trusted contract** that the endpoint always sends UTF-8, yet the server omits the header or misdeclares it. However, if the server actually uses Latin-1, forcing UTF-8 will corrupt the content.

Common standard charsets in Java 11:

- `StandardCharsets.UTF_8`: Unicode UTF-8, the typical choice for modern JSON/text.
- `StandardCharsets.ISO_8859_1`: single-byte Latin-1 mapping.
- `StandardCharsets.US_ASCII`: 7-bit ASCII data.
- `StandardCharsets.UTF_16LE` / `UTF_16BE`: Unicode UTF-16 with specific endianness.
- `StandardCharsets.UTF_16`: UTF-16 with byte-order mark/fallback rules for that charset.

Do not construct a `Charset` from an arbitrary string name when a constant in `StandardCharsets` already exists. If you must support an external protocol specifying another charset, check `Charset.isSupported(...)` or handle `UnsupportedCharsetException`, and test with actual bytes.

### 2.3. Quick decision table

| Actual response body | `Content-Type` header | Handler | Expected result |
| --- | --- | --- | --- |
| UTF-8 with Vietnamese text | `charset=UTF-8` | `ofString()` | Correct |
| UTF-8 with Vietnamese text | No header | `ofString()` | Correct thanks to UTF-8 fallback |
| UTF-8 with Vietnamese text | `charset=X-NOT-SUPPORTED` | `ofString()` | Correct thanks to UTF-8 fallback |
| Latin-1 byte `E9` | `charset=ISO-8859-1` | `ofString()` | `é` |
| Latin-1 byte `E9` | `charset=ISO-8859-1` | `ofString(UTF_8)` | Wrong / e.g., `U+FFFD` appears |
| Vietnamese UTF-8 | Server misdeclares Latin-1 | `ofString()` | Mojibake from trusting header |
| Vietnamese UTF-8 | Server misdeclares Latin-1 | `ofString(UTF_8)` | Correct when actual contract guarantees UTF-8 |
| UTF-16LE | `charset=UTF-16LE` | `ofString()` | Correct |
| Arbitrary bytes | Any | `ofByteArray()` | Preserves raw bytes; decode yourself per application rules |

**Important:** a server **misdeclaring** its charset is a data-exchange contract bug. Do not silently "patch" it from one test and apply globally; verify the exact API, actual charset, constraints, and edge cases.

## 3. `Content-Type`, `Content-Encoding`, and other headers

### 3.1. `Content-Type` is not `Content-Encoding`

A response may have:

~~~http
Content-Type: application/json; charset=UTF-8
Content-Encoding: gzip
~~~

- **`Content-Type`** indicates the **media type** and may specify the **charset** of the **text after content coding has been decoded**.
- **`Content-Encoding`** describes a representation transformation such as gzip, which is about **compression/decompression**, not character encoding.
- **`Content-Length`** relates to framed message size, **not** the character count in a Java `String`.
- `Accept-Charset` (if sent by an application) expresses client preferences, **does not alter the bytes the server already sent**, and does not make `ofString()` override the response header.

Do not expect switching to `BodyHandlers.ofString(UTF_8)` to handle compressed payloads when the client has not implemented or configured the appropriate content-coding decompression. Distinguish **decompressing bytes** from **decoding bytes into text**.

### 3.2. `Content-Type` does not turn JSON into an object

~~~java
HttpResponse<String> result =
        client.send(request, HttpResponse.BodyHandlers.ofString());
String jsonText = result.body();
~~~

Even if the header is `application/json; charset=UTF-8`, `ofString` only decodes into a **String**; it does not parse JSON into a `Map`, record, or domain object. JSON parsing is a separate step using a parser suitable for your system, checking schema and data errors. Likewise, `text/html` does not automatically decode HTML entities; charset decoding and content syntax are two different layers.

If an endpoint can return HTML on error instead of JSON on success, check **`statusCode()`** and **`Content-Type`** before parsing business data.

## 4. Standalone Java 11 example: local server and 10 test groups

The following program does not depend on public APIs over the Internet. It uses:

- `java.net.http.HttpClient` from **Java 11** to send GET requests and receive responses.
- `com.sun.net.httpserver.HttpServer` from JDK module `jdk.httpserver` solely to **create a test server on `127.0.0.1`**.
- Charsets provided by `StandardCharsets`.
- Fixed byte payloads to verify valid/invalid headers, malformed content, and fallback rules.

Create the file **BodyStringCharsetDemo.java** with the complete contents:

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Arrays;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class BodyStringCharsetDemo {
    private static final String VIETNAMESE =
            "Ti\u1EBFng Vi\u1EC7t "
            + new String(Character.toChars(0x1F642));

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static void reply(HttpExchange exchange, int status,
                              String contentType, byte[] data)
            throws IOException {
        if (contentType != null) {
            exchange.getResponseHeaders().set("Content-Type", contentType);
        }
        if (data.length == 0) {
            exchange.sendResponseHeaders(status, -1);
            exchange.close();
            return;
        }
        exchange.sendResponseHeaders(status, data.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(data);
        }
    }

    private static HttpRequest request(URI root, String path) {
        return HttpRequest.newBuilder(root.resolve(path))
                .timeout(Duration.ofSeconds(5))
                .GET().build();
    }

    private static HttpResponse<String> text(HttpClient client, URI root,
                                             String path,
                                             HttpResponse.BodyHandler<String> handler)
            throws Exception {
        return client.send(request(root, path), handler);
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        server.setExecutor(executor);

        server.createContext("/utf8", ex ->
                reply(ex, 200, "text/plain; charset=UTF-8",
                      VIETNAMESE.getBytes(StandardCharsets.UTF_8)));
        server.createContext("/latin1", ex ->
                reply(ex, 200, "text/plain; charset=ISO-8859-1",
                      "caf\u00E9".getBytes(StandardCharsets.ISO_8859_1)));
        server.createContext("/no-header", ex ->
                reply(ex, 200, null,
                      VIETNAMESE.getBytes(StandardCharsets.UTF_8)));
        server.createContext("/unsupported", ex ->
                reply(ex, 200, "text/plain; charset=X-NOT-SUPPORTED",
                      VIETNAMESE.getBytes(StandardCharsets.UTF_8)));
        server.createContext("/wrong", ex ->
                reply(ex, 200, "text/plain; charset=ISO-8859-1",
                      VIETNAMESE.getBytes(StandardCharsets.UTF_8)));
        server.createContext("/utf16le", ex ->
                reply(ex, 200, "text/plain; charset=UTF-16LE",
                      "\u1EAF".getBytes(StandardCharsets.UTF_16LE)));
        server.createContext("/empty", ex ->
                reply(ex, 200, "text/plain; charset=UTF-8",
                      new byte[0]));
        server.createContext("/malformed", ex ->
                reply(ex, 200, "text/plain; charset=UTF-8",
                      new byte[] {(byte) 0xC3, (byte) 0x28}));
        server.createContext("/bom", ex ->
                reply(ex, 200, "text/plain; charset=UTF-8",
                      new byte[] {(byte) 0xEF, (byte) 0xBB,
                                  (byte) 0xBF, 65}));
        server.createContext("/not-found", ex ->
                reply(ex, 404, "text/plain; charset=UTF-8",
                      "kh\u00F4ng c\u00F3".getBytes(StandardCharsets.UTF_8)));

        server.start();
        try {
            URI root = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/");
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();

            HttpResponse<String> utf8 = text(client, root, "/utf8",
                    HttpResponse.BodyHandlers.ofString());
            check(utf8.statusCode() == 200
                    && VIETNAMESE.equals(utf8.body()),
                    "UTF-8 declared header");
            check(utf8.headers().firstValue("Content-Type").isPresent(),
                    "Content-Type header available");
            System.out.println("PASS UTF-8 declared charset");

            HttpResponse<String> latin = text(client, root, "/latin1",
                    HttpResponse.BodyHandlers.ofString());
            check("caf\u00E9".equals(latin.body()), "Latin-1 declared header");
            String forcedWrong = text(client, root, "/latin1",
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8)).body();
            check(!"caf\u00E9".equals(forcedWrong)
                    && forcedWrong.indexOf('\uFFFD') >= 0,
                    "fixed UTF-8 must not follow Latin-1 header");
            System.out.println("PASS declared Latin-1 versus fixed UTF-8");

            check(VIETNAMESE.equals(text(client, root, "/no-header",
                    HttpResponse.BodyHandlers.ofString()).body()),
                    "missing header fallback UTF-8");
            check(VIETNAMESE.equals(text(client, root, "/unsupported",
                    HttpResponse.BodyHandlers.ofString()).body()),
                    "unsupported charset fallback UTF-8");
            System.out.println("PASS UTF-8 fallback");

            check(!VIETNAMESE.equals(text(client, root, "/wrong",
                    HttpResponse.BodyHandlers.ofString()).body()),
                    "wrong declared charset causes mojibake");
            check(VIETNAMESE.equals(text(client, root, "/wrong",
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8)).body()),
                    "explicit UTF-8 overrides wrong header");
            byte[] rawWrong = client.send(request(root, "/wrong"),
                    HttpResponse.BodyHandlers.ofByteArray()).body();
            check(Arrays.equals(VIETNAMESE.getBytes(StandardCharsets.UTF_8),
                    rawWrong), "raw bytes remain unchanged");
            System.out.println("PASS wrong header and raw bytes");

            check("\u1EAF".equals(text(client, root, "/utf16le",
                    HttpResponse.BodyHandlers.ofString()).body()),
                    "UTF-16LE header charset");
            check(!"\u1EAF".equals(text(client, root, "/utf16le",
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8)).body()),
                    "forced UTF-8 cannot decode UTF-16LE equivalent");
            System.out.println("PASS UTF-16LE charset");

            check("".equals(text(client, root, "/empty",
                    HttpResponse.BodyHandlers.ofString()).body()),
                    "zero byte response is empty String");
            System.out.println("PASS empty body");

            String decoded = text(client, root, "/malformed",
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8)).body();
            check("\uFFFD(".equals(decoded),
                    "malformed UTF-8 should be replaced");
            byte[] rawMalformed = client.send(request(root, "/malformed"),
                    HttpResponse.BodyHandlers.ofByteArray()).body();
            boolean rejected = false;
            try {
                StandardCharsets.UTF_8.newDecoder()
                        .onMalformedInput(CodingErrorAction.REPORT)
                        .onUnmappableCharacter(CodingErrorAction.REPORT)
                        .decode(ByteBuffer.wrap(rawMalformed));
            } catch (CharacterCodingException expected) {
                rejected = true;
            }
            check(rejected, "strict decoder must reject malformed bytes");
            System.out.println("PASS replacement versus strict decoder");

            check("\uFEFFA".equals(text(client, root, "/bom",
                    HttpResponse.BodyHandlers.ofString()).body()),
                    "UTF-8 BOM is retained as U+FEFF");
            System.out.println("PASS UTF-8 BOM");

            HttpResponse<String> notFound = text(client, root, "/not-found",
                    HttpResponse.BodyHandlers.ofString());
            check(notFound.statusCode() == 404
                    && "kh\u00F4ng c\u00F3".equals(notFound.body()),
                    "HTTP status does not control ofString decoder");
            System.out.println("PASS 404 body decoding");

            String asyncText = client.sendAsync(request(root, "/utf8"),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8))
                    .thenApply(HttpResponse::body).join();
            check(VIETNAMESE.equals(asyncText),
                    "sendAsync uses the same body handler contract");
            System.out.println("PASS sendAsync response decoding");

            System.out.println("ALL CHARSET RESPONSE TESTS PASSED");
        } finally {
            server.stop(0);
            executor.shutdownNow();
        }
    }
}
~~~

### How to compile and run

In the directory containing `BodyStringCharsetDemo.java`, use JDK 11 or a newer JDK supporting target 11:

~~~bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 BodyStringCharsetDemo.java
java --add-modules jdk.httpserver -cp . BodyStringCharsetDemo
~~~

`jdk.httpserver` is only used to **simulate the server in tests**. Real applications that only use the HTTP Client in module `java.net.http` do not need this server module. The program tests over HTTP/1.1 loopback on an ephemeral port (0), avoiding Internet dependencies. `HttpClient` is reused; the server's `ExecutorService` is shut down in `finally`.

**Output when all assertions pass:**

~~~text
PASS UTF-8 declared charset
PASS declared Latin-1 versus fixed UTF-8
PASS UTF-8 fallback
PASS wrong header and raw bytes
PASS UTF-16LE charset
PASS empty body
PASS replacement versus strict decoder
PASS UTF-8 BOM
PASS 404 body decoding
PASS sendAsync response decoding
ALL CHARSET RESPONSE TESTS PASSED
~~~

The checks use `check(...)`, which throws `AssertionError` on failure without depending on Java's `-ea` flag. `--release 11` verifies Java 11 syntax/API compatibility at compile time; for products that must run on Java 11, CI should still test on a **Java 11 runtime** rather than only compiling with a newer JDK.

### Edge cases proved by the program

**GET UTF-8:** endpoint `/utf8` sends accented Vietnamese text and non-BMP character `U+1F642`; `ofString()` reads it properly because the header specifies UTF-8.

**Latin-1:** endpoint `/latin1` returns byte `E9` with header `ISO-8859-1`. `ofString()` reads `café` properly, while `ofString(UTF_8)` cannot decode a standalone `E9` byte as `é` and produces a replacement character.

**Fallback:** endpoint `/no-header` omits `Content-Type`, and `/unsupported` declares a nonexistent charset name. Both contain real UTF-8 bytes so `ofString()` decodes them correctly via the UTF-8 fallback.

**Wrong header:** endpoint `/wrong` sends actual UTF-8 bytes yet declares Latin-1. `ofString()` cannot guess the server's intent, so it reads a different string. The fixed `ofString(UTF_8)` overload decodes accurately; `ofByteArray()` proves the raw bytes are unchanged.

**UTF-16LE:** endpoint `/utf16le` sends the bytes of `ắ` in UTF-16LE and declares the right charset. `ofString()` reads it properly; forcing UTF-8 fails.

**Empty body:** a response with zero body bytes corresponds to the empty `String` `""`; this does not mean the HTTP request failed.

**Malformed UTF-8:** endpoint `/malformed` sends bytes `C3 28` — an invalid UTF-8 sequence. Java's `ofString(UTF_8)` in the example turns the malformed data into `"\uFFFD("`; a decoder with `CodingErrorAction.REPORT` detects and rejects it.

**BOM:** endpoint `/bom` sends `EF BB BF 41`, yielding `"\uFEFFA"`. `U+FEFF` is a leading character in the string in this test; do not assume every UTF-8 decoder strips the BOM automatically.

**404:** endpoint `/not-found` returns HTTP 404 yet still carries an accented text body. The handler still decodes the body; `statusCode()` is checked separately.

**sendAsync:** `BodyHandlers.ofString(UTF_8)` works identically for asynchronous sends; the return type is `CompletableFuture<HttpResponse<String>>`. The program calls `join()` to wait at the end of the test, which is not advice to block an application event loop.

## 5. When bytes are invalid: replacement vs. strict validation

### 5.1. Why can replacement characters appear?

When a decoder is configured in **REPLACE** mode, undecodable byte sequences are replaced with a character such as `U+FFFD`. This produces a displayable `String` but **does not preserve the original bytes**.

With short data:

~~~text
bytes:      C3 28
UTF-8:      C3 requires a continuation byte, but 28 is '('
replacement: U+FFFD + '('
Java String: "\uFFFD("
~~~

Do not use **"no exception thrown"** as proof that a response body matches the charset. When replacement occurs, original information may already be lost. For APIs receiving text purely for display, replacement may be acceptable by policy; for digital signatures, identifiers, routing codes, configuration data, or content requiring exact matching, **do not accept it silently**.

### 5.2. If you need to reject malformed bytes, keep raw bytes and use a strict decoder

Algorithmically self-contained snippet (placed inside a method with appropriate imports and an existing `byte[] rawBytes`):

~~~java
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

String strictText = decoder.decode(
        ByteBuffer.wrap(rawBytes)).toString();
// May throw CharacterCodingException when data is invalid.
~~~

This is an **illustrative snippet**, not a standalone program. `CharsetDecoder`, `CodingErrorAction`, and `CharacterCodingException` remain supported; this lets you enforce an explicit policy rather than hoping a handler fails.

Retrieving raw bytes:

~~~java
HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());
byte[] rawBytes = response.body();
~~~

Then run the strict decoder with the charset **mandated by the external contract**. If the response declares another charset, verify it rather than assuming UTF-8 in all situations. For very large files, do not load the entire body into RAM just to decode it; stream or process buffer by buffer while managing decoder state.

**Important difference:** the standard `ofString` examples can replace invalid bytes; `Files.readString(path, UTF_8)` has a contract that throws `IOException` on malformed/unmappable bytes. Do not assume every "bytes to String" API shares the same decoding error policy.

## 6. How to handle a server misdeclaring Content-Type

When a live system returns garbled characters, a safe investigation workflow is:

1. **Record the response `Content-Type`** (including charset parameter) and status code, while avoiding logging bodies containing sensitive data.
2. **Capture raw bytes** with `BodyHandlers.ofByteArray()` in an authorized test or diagnostic environment.
3. **Compare against expected protocol bytes:** e.g., `"ắ".getBytes(UTF_8)` differs from UTF-16LE or another charset's bytes.
4. **Verify how the sender** is actually serializing/encoding data, rather than merely patching client display logic.
5. **Choose a policy:** trust the header with `ofString()` when the server is compliant; lock `ofString(UTF_8)` when the protocol guarantees UTF-8; or branch on `Content-Type`/validation when multiple charsets are genuinely supported.
6. **Write regression tests** covering at least an ASCII string, accented Vietnamese text, a non-BMP character, and a malformed-byte/wrong-header case.

Do not "fix" mojibake with an ad-hoc `new String(old.getBytes(...), ...)` chain without a contract; once data has been replaced with `U+FFFD`, original information may already be lost and cannot be reliably recovered.

### 6.1. Should you build a custom `BodyHandler` for headers?

If you need complex rules (such as rejecting unsupported charsets instead of falling back to UTF-8), you can build a custom `HttpResponse.BodyHandler<T>` and select a `BodySubscriber` from `ResponseInfo.headers()` or receive bytes and validate separately.

For most applications with a clearly specified charset, **`BodyHandlers.ofString(StandardCharsets.UTF_8)` is simpler and easier to test**. Only write a custom handler when requirements genuinely exceed the built-in contract, because parsing headers/charsets and handling errors yourself brings extra security and compatibility responsibilities.

## 7. Regression test suite to include

| Test | Fixture | Expectation |
| --- | --- | --- |
| Declared UTF-8 | Response with `charset=UTF-8`, Vietnamese and emoji | `ofString()` == expected string |
| Declared Latin-1 | `charset=ISO-8859-1`, byte `E9` | `ofString()` == `"é"` |
| Fixed charset | Latin-1 header, `ofString(UTF_8)` handler | Does not "obey" header, may produce replacement |
| No header | No `Content-Type`, UTF-8 bytes | `ofString()` falls back to UTF-8 |
| Unsupported charset | `charset=X-NOT-SUPPORTED`, UTF-8 bytes | UTF-8 fallback |
| Incorrect header | UTF-8 bytes, ISO-8859-1 header | `ofString()` wrong, fixed UTF-8 right per contract |
| UTF-16LE | `charset=UTF-16LE` and UTF-16LE bytes | `ofString()` == original character |
| Empty response | 0 bytes | `body().equals("")` |
| Malformed UTF-8 | `C3 28` | Replacement when read as text; strict decoder throws error |
| UTF-8 BOM | `EF BB BF 41` | Body contains `U+FEFF` + `A` |
| HTTP 404 | status 404 and UTF-8 text | Body still decoded; check status separately |
| sendAsync | Same URL, `ofString(UTF_8)` handler | Future produces correct `HttpResponse<String>` |

In CI, assert **exact String** and raw byte fixtures where data integrity is required. Writing tests with `U+XXXX` escapes avoids font and copy/paste issues. Use a loopback server on a dynamic port rather than making requests to mutable public services.

## 8. Operational notes and common mistakes

### 8.1. Do not block an event loop when choosing `sendAsync`

~~~java
CompletableFuture<String> future =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
              .thenApply(response -> {
                  if (response.statusCode() >= 400) {
                      throw new IllegalStateException(
                              "HTTP " + response.statusCode());
                  }
                  return response.body();
              });
~~~

This illustrative snippet keeps the processing chain asynchronous; call `future.join()` only where the application genuinely needs to wait, such as at the end of a test or CLI task. If body processing is CPU-heavy or blocking, use an appropriate executor and do not assume callbacks always run on a fixed thread.

### 8.2. `ofString` is not right for every response

- **Binary:** images, ZIPs, PDFs, protobufs... use `ofByteArray`, streams, or files; do not arbitrarily decode into a `String`.
- **Huge text:** `ofString` stores the entire body in memory before completing. For large data, consider `ofInputStream`, `ofLines`, or a custom streaming subscriber while managing consumption and closing resources.
- **JSON documents:** `ofString` decodes the body into text, **not** parsing JSON or verifying structure.
- **Chunked bodies:** `ofString` assembles the data into one `String`; the application does not need to stitch TCP packets manually, yet cannot assume `Content-Length` is always present.
- **Error HTTP statuses:** built-in `BodyHandlers` accept bodies regardless of status; do not feed a 404 body into a success parser without checking.
- **Untrusted servers:** a wrong charset header or rare charset can make text differ from expectations. Set body size limits and validate content per application requirements.

### 8.3. Mistakes to avoid

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Thinking `ofString()` is **always** UTF-8. | It can use the charset from `Content-Type`. | Read Javadoc, check headers and Latin-1 fixtures. |
| Thinking `ofString(UTF_8)` still follows `charset=ISO-8859-1`. | This overload uses the passed-in charset. | Pick the overload matching the API contract. |
| Interpreting UTF-8 fallback as proof the server sent UTF-8. | Fallback is only Java's decoding choice. | Check raw bytes / server-side protocol. |
| Using `new String(bytes)` relying on machine default charset. | Easily diverges across environments/runtimes. | Specify `StandardCharsets.UTF_8` or the contract charset. |
| Using `String.length()` as HTTP byte count. | UTF-16 differs from UTF-8. | Use bytes and explicit encoding. |
| Assuming every string with `U+FFFD` proves a network error. | Replacement characters may come from the decoder or legitimately exist in content. | Inspect raw bytes, validate per policy. |
| Decoding binary responses with `ofString`. | Can lose binary data. | Use `ofByteArray`/stream/file. |
| Calling `trim()` or `strip()` before exact String assertions. | Hides whitespace/newline loss. | Compare exact original body. |
| Skipping HTTP 4xx/5xx checks. | `ofString` still returns error text. | Check `statusCode()` independently. |
| Assuming `ofString` auto-decompresses and parses JSON. | Charset decoding is not decompression or parsing. | Separate content-coding and parsing layers. |
| Using `HttpClient.close()` when compiling with `--release 11`. | `close()` was added after Java 11. | Stick to the baseline API; manage executors/streams you create. |
| Testing only ASCII. | Misses accent/diacritic and supplementary-character bugs. | Test Vietnamese, Latin-1, UTF-16LE, and emoji fixtures. |

## 9. Self-assessment questions

**Question 1.** A response has `Content-Type: text/plain; charset=ISO-8859-1` and body byte `E9`. What does `BodyHandlers.ofString()` return?

**Answer:** `"é"`, because the handler uses the charset from `Content-Type`.

**Question 2.** For that same response, what happens if you use `BodyHandlers.ofString(StandardCharsets.UTF_8)`?

**Answer:** The handler decodes with UTF-8 regardless of the header; a lone `E9` byte is not valid UTF-8 and in the test example is converted into replacement character `U+FFFD`.

**Question 3.** A response has no `Content-Type` header, but its bytes are UTF-8. Which charset does `ofString()` choose?

**Answer:** UTF-8 fallback per the Java 11 Javadoc.

**Question 4.** If the header declares an unsupported charset, does `ofString()` always throw an exception before reading the body?

**Answer:** No. Per the built-in contract, an unsupported charset leads to **UTF-8 fallback**. That does not guarantee the server's actual bytes are UTF-8 compatible.

**Question 5.** A response contains UTF-8 bytes of Vietnamese text, but the header wrongly declares Latin-1. What is the safe approach?

**Answer:** Verify the server's contract/bytes and fix the header on the sender side when possible. Only lock `ofString(UTF_8)` if the endpoint truly guarantees UTF-8; do not guess from one short example.

**Question 6.** Does `ofString()` return the original `byte[]`?

**Answer:** No, it returns a decoded `String`. To inspect exact raw bytes, use `BodyHandlers.ofByteArray()`.

**Question 7.** When a body contains invalid UTF-8 bytes, how do you make the program **report an error** instead of using `U+FFFD`?

**Answer:** Receive raw bytes via `ofByteArray()` and use a `CharsetDecoder` configured with `CodingErrorAction.REPORT` for `onMalformedInput`/`onUnmappableCharacter`.

**Question 8.** Does `ofString()` automatically parse JSON or treat HTTP 404 as a business exception?

**Answer:** No. It decodes bytes into text; JSON parsing and `statusCode()` handling are the application layer's responsibility.

**Question 9.** Why do `"🙂"` and its UTF-8 bytes have different lengths?

**Answer:** Character U+1F642 uses **2 UTF-16 code units** in a Java `String` but **4 UTF-8 bytes**. Do not use `String.length()` as payload size.

**Question 10.** When using `sendAsync(..., BodyHandlers.ofString(...))`, what is the return type?

**Answer:** `CompletableFuture<HttpResponse<String>>`. The handler's charset decoding does not change compared to `send`; only how the response is awaited/composed differs.

## Application checklist

- [ ] Know that HTTP responses transmit **bytes** and Java receives **String** via charset decoding.
- [ ] Distinguish header-driven `ofString()` from fixed `ofString(Charset)`.
- [ ] Know the **UTF-8** fallback when the header is missing or the charset is unsupported.
- [ ] Inspect raw bytes when encountering mojibake rather than applying arbitrary transcoding.
- [ ] Distinguish `Content-Type`, `Content-Encoding`, and data parsing steps.
- [ ] Test Vietnamese UTF-8, Latin-1, UTF-16LE, malformed bytes, BOM, empty body, 404, and `sendAsync`.
- [ ] When invalid bytes must be rejected, use `ofByteArray` + `CharsetDecoder` with `CodingErrorAction.REPORT`.
- [ ] Avoid `ofString` for binary payloads or overly large files when streaming is required.
- [ ] Run `BodyStringCharsetDemo.java` successfully with `javac --release 11 --add-modules jdk.httpserver`; stdout matches the example.
- [ ] Know that `ofString` does not automatically handle HTTP errors, JSON parsing, or wrong server charsets.

## Official references

1. [Java SE 11 — `HttpResponse.BodyHandlers`: `ofString()`, `ofString(Charset)`, `ofByteArray()`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
2. [Java SE 11 — `HttpResponse.BodySubscribers`: decoding body to String](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html)
3. [Java SE 11 — `HttpClient`: `send` and `sendAsync`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
4. [Java SE 11 — `HttpHeaders`: retrieving response headers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpHeaders.html)
5. [Java SE 11 — `CharsetDecoder`: `REPORT`, `REPLACE`, and malformed input](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/CharsetDecoder.html)
6. [Java SE 11 — `StandardCharsets`: UTF-8, ISO-8859-1, UTF-16LE](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html)
7. [Java SE 26 — `HttpResponse.BodyHandlers`: reference for API that remains supported](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)