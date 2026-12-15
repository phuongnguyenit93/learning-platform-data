# `HttpResponse<T>` and Body Types in Java 11+

## 1. Why does `HttpResponse<T>` have a type parameter `T`?

When sending an HTTP request, the server returns a **status code**, **response headers**, and possibly a **response body**. Status and headers have a common structure, whereas the body may be JSON, Vietnamese text, an image file, binary data, content that must be read as a stream, or content that does not need to be retained at all. Java 11 uses a generic type:

~~~java
public interface HttpResponse<T> {
    T body();
    // Along with many other metadata methods.
}
~~~

In this interface, **`T` is the Java type of the body value after it is processed by `BodyHandler<T>`**, *not* the type of the HTTP status, the media (MIME) type, or an object type automatically sent by the server.

For example, the same URL can be received in different ways:

~~~java
HttpResponse<String> text = client.send(
        request, HttpResponse.BodyHandlers.ofString());

HttpResponse<byte[]> raw = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

HttpResponse<InputStream> streaming = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());
~~~

These are **three independent calls illustrating the same idea**, not a self-contained runnable program; you need to create `client` and `request`, import `HttpResponse`/`InputStream`, and handle `IOException` and `InterruptedException`. The three calls above send **three HTTP requests**, rather than re-reading one response in three formats. For a streaming body, the caller must close the stream after use.

**Key takeaways to remember:**

- `HttpResponse<String>` has `response.body()` returning a `String`.
- `HttpResponse<byte[]>` has `response.body()` returning a `byte[]`, preserving the raw bytes.
- `HttpResponse<Path>` has `response.body()` returning a `Path` pointing to the written file.
- `HttpResponse<InputStream>` has `response.body()` returning an `InputStream`; data may still be arriving.
- `HttpResponse<Stream<String>>` has `response.body()` returning a stream of lines.
- `HttpResponse<Void>` (with `BodyHandlers.discarding()`) does not retain body content: `body()` is `null`.

`java.net.http.HttpResponse` is a standard API since Java 11 and continues to be maintained. Clearly distinguish the API available in Java 11 from methods added in newer JDKs if you are writing code that must remain compatible with `--release 11`.

## 2. Where `HttpResponse<T>` sits in the communication flow

~~~text
HttpClient ── send/sendAsync ─────────────────────────────────┐
    |                                                        |
    v                                                        |
HttpRequest                                                  |
    URI + method + request headers + BodyPublisher            |
    |                                                        |
    v                                                        |
HTTP server returns status + response headers + response bytes|
    |                                                        |
    v                                                        |
BodyHandler<T>.apply(ResponseInfo)                            |
    Selects BodySubscriber<T> based on status/headers        |
    |                                                        |
    v                                                        |
BodySubscriber<T> receives bytes, may save/decode/stream     |
    |                                                        |
    v                                                        |
HttpResponse<T>                                               |
    statusCode(), headers(), uri(), version(), request()      |
    body() has type T matching BodyHandler<T>                 |
    └────────────────────────────────────────────────────────┘
~~~

The responsibilities do not overlap:

| Component | Role | Example |
| --- | --- | --- |
| `HttpClient` | Sends/receives HTTP, configures connections, synchronous or asynchronous | `client.send(request, handler)` |
| `HttpRequest` | Describes the request sent to the server | `GET /articles`, `Accept` header |
| `HttpRequest.BodyPublisher` | Provides the **request body** if present | `BodyPublishers.ofString(json)` |
| `HttpResponse.BodyHandler<T>` | Chooses how to receive the **response body** once status/headers are known | `BodyHandlers.ofString(UTF_8)` |
| `HttpResponse.BodySubscriber<T>` | Actually consumes response bytes and produces a value of type `T` | Decoding text, accumulating bytes, writing a file |
| `HttpResponse<T>` | Result object containing metadata and the body of type `T` | `response.statusCode()`, `response.body()` |

**Distinguishing the two directions:** `BodyPublisher` sends data *out* from the client, whereas `BodyHandler/BodySubscriber` processes data coming *in* from the server. `HttpResponse<T>` does not choose the body type on its own from the generic parameter at runtime; **the `BodyHandler<T>` passed when calling `send`/`sendAsync` is what determines** how the body is represented.

## 3. Generic mechanism: the type of `body()` is determined at the call site

Main signatures (simplified):

~~~java
<T> HttpResponse<T> send(
        HttpRequest request,
        HttpResponse.BodyHandler<T> responseBodyHandler)
        throws IOException, InterruptedException;

<T> CompletableFuture<HttpResponse<T>> sendAsync(
        HttpRequest request,
        HttpResponse.BodyHandler<T> responseBodyHandler);
~~~

This allows Java to check types at compile time:

~~~java
HttpResponse<String> a = client.send(
        request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
String bodyText = a.body();

HttpResponse<byte[]> b = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());
byte[] bodyBytes = b.body();
~~~

The lines above **illustrate syntax** and require `client`, `request`, and appropriate imports to run. The two forms are not interchangeable:

~~~java
// COMPILE ERROR: BodyHandler<byte[]> is not BodyHandler<String>.
// HttpResponse<String> wrong = client.send(
//         request, HttpResponse.BodyHandlers.ofByteArray());
~~~

The `<T>` notation supports **type safety**; it does not mean the server sends a serialized Java class or that the JDK automatically parses JSON. If the body is JSON, `ofString` produces a JSON string; to obtain a `UserDto`, there must be a parsing/validation step using a JSON library or custom logic according to the schema.

Java generics have **type erasure**. `HttpResponse<List<User>>` cannot automatically make the HTTP Client understand the `List<User>` format via a runtime generic type; you must design a real `BodyHandler`/`BodySubscriber` and decoder. Do not use unchecked casts to "turn" `HttpResponse<String>` into `HttpResponse<User>`.

### Two parts inside `HttpResponse<T>` are independent

Metadata such as `statusCode()` and `headers()` **do not change type** when `T` changes. For example, a response with status 404 can still be `HttpResponse<String>`, `HttpResponse<byte[]>`, or `HttpResponse<Void>` depending on the handler. The `T` parameter only reflects **the value of `body()`**.

In addition, `response.body()` can be `null` in handlers designed to discard the body (such as `discarding()`) or in special situations described by the API. **Do not infer from `HttpResponse<T>` a guarantee that `body()` is always non-null** if your handler does not make that contract.

## 4. Common `BodyHandlers` in Java 11

Below are the factory methods available since Java 11 that remain usable today:

| `BodyHandler` | Type of `HttpResponse<T>` | Value of `body()` and use case |
| --- | --- | --- |
| `BodyHandlers.ofString()` | `HttpResponse<String>` | Decodes text using the charset in `Content-Type`; uses UTF-8 if absent or unsupported |
| `BodyHandlers.ofString(charset)` | `HttpResponse<String>` | Decodes text using an explicitly provided charset |
| `BodyHandlers.ofByteArray()` | `HttpResponse<byte[]>` | Accumulates all bytes without character decoding |
| `BodyHandlers.ofFile(path)` | `HttpResponse<Path>` | Writes the entire body to a file and returns the path |
| `BodyHandlers.ofFile(path, options...)` | `HttpResponse<Path>` | Same as above, explicitly choosing file creation/writing options |
| `BodyHandlers.ofInputStream()` | `HttpResponse<InputStream>` | Reads the body as a stream; **must be consumed or closed** |
| `BodyHandlers.ofLines()` | `HttpResponse<Stream<String>>` | Streams each line of text; **must be consumed or closed** |
| `BodyHandlers.discarding()` | `HttpResponse<Void>` | Receives and discards the body content; `body() == null` |
| `BodyHandlers.replacing(value)` | `HttpResponse<U>` | Discards body bytes and returns the provided replacement value |
| `BodyHandlers.ofPublisher()` | `HttpResponse<Flow.Publisher<List<ByteBuffer>>>` | Consumes via Reactive Streams `Flow`, coordinating backpressure |
| `BodyHandlers.buffering(handler, n)` | `HttpResponse<T>` | Wraps another handler with a forwarding buffer; does **not** change the body type itself |

**Choosing the right type does not mean business requirements are complete.** You must check the HTTP status, enforce size limits, and validate content after receiving it. Built-in factories **do not automatically branch on 2xx/4xx**: `ofString` still reads the body of a 404 response, and `ofFile` can still write the body of an error response to a file if there is no status-checking rule.

### `ofString()` and `ofString(Charset)`

~~~java
HttpResponse<String> byHeader = client.send(
        request, HttpResponse.BodyHandlers.ofString());

HttpResponse<String> explicitUtf8 = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
~~~

These two snippets are illustrative code for **two independent sends**; they are not a way to read the same response twice. With `ofString()`, the charset is taken from the `Content-Type` response header; when no supported charset is present, it defaults to UTF-8 per the API contract. With `ofString(StandardCharsets.UTF_8)`, you **explicitly** specify how bytes are converted to characters.

If the server declares the wrong charset, the text can suffer character corruption (mojibake). Do not use `new String(bytes)` with the environment's default charset when the endpoint's contract is UTF-8. When you need to verify data at the byte level, use `ofByteArray()` and perform decoding yourself with an appropriate error policy.

**`Content-Type: application/json` does not cause `ofString()` to parse JSON.** The result is still a `String` containing JSON text; you must parse and validate its schema with an appropriate tool.

### `ofByteArray()` and distinguishing text from binary

~~~java
HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

byte[] bytes = response.body();
int firstUnsigned = bytes.length > 0 ? Byte.toUnsignedInt(bytes[0]) : -1;
~~~

This is illustrative code in a context that already has `client` and `request`. A `byte[]` in Java stores signed bytes (`-128..127`); `Byte.toUnsignedInt` converts a byte to a value in `0..255` when needed for representation. Do not call `new String(bytes, UTF_8)` on images, ZIPs, or arbitrary binary data—that can alter meaning or lose data on invalid decoding.

`ofString` and `ofByteArray` **accumulate the entire body** before the final value is ready according to the handler. Use them with responses of trusted/bounded size; do not assume they are safe for multi-GB downloads or responses from untrusted sources.

## 5. `ofFile()`: receiving a response directly as a `Path`

When downloading large content, you often want to write it to a file instead of keeping all of it in RAM:

~~~java
Path destination = Path.of("downloads", "report.bin");

HttpResponse<Path> saved = client.send(
        request,
        HttpResponse.BodyHandlers.ofFile(
                destination,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE));

Path savedPath = saved.body();
~~~

This snippet is **illustrative code**; you must create the `downloads` directory beforehand, declare `client`/`request`, import `Path`/`StandardOpenOption`, and handle I/O. `CREATE_NEW` refuses to open if the file already exists, which is useful when overwriting is disallowed; open options must align with system policy.

Key points:

- `HttpResponse<Path>.body()` **is the file path**, not a byte array or parsed file content.
- With `ofFile`, when `HttpResponse` is returned successfully, the body has been completely written to the file per the handler's contract.
- `ofFile(path)` has default file-opening options from the API; if you need to guarantee not overwriting existing data, **choose explicit options** such as `CREATE_NEW, WRITE` and handle existing files.
- The handler can write the **body of a 404/500** to the file. Check the status before using the file as a valid document; for downloads where data integrity matters, consider downloading to a temporary file, validating status/content/checksum, and then renaming safely.
- When a download fails, the file may already have been created and contain partial data. The application must have a cleanup strategy.
- Do not set the destination `Path` from untrusted input without validation; avoid path traversal, permission issues, and overwriting. Do not rely on a server-declared filename without validation.

**`ofFile` is not the same as `ofInputStream`:** the former transfers the entire body into a file before returning the result; the latter can return while the body is still being transmitted.

## 6. `ofInputStream()` and `ofLines()`: streaming the response body

### `ofInputStream()` for streaming byte data

~~~java
HttpResponse<InputStream> streamed = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream in = streamed.body()) {
    byte[] buffer = new byte[8192];
    int n;
    while ((n = in.read(buffer)) != -1) {
        // Process exactly n bytes; watch size limits and backpressure.
    }
}
~~~

This is an **illustrative snippet** inside a method that already has `client` and `request`, imports `InputStream`, and handles checked exceptions. By contract, `HttpResponse<InputStream>` can return after receiving the headers **before the entire body arrives**. Therefore, `send(...)` returning **does not prove the response body has finished reading**.

**Resource rule:** read the stream to EOF or close it if you do not want to read further. Stopping after a partial read without closing can hold open connections/resources. Closing before EOF can prevent the HTTP client from reusing that connection.

If using `sendAsync(..., ofInputStream())`, the future can also complete as soon as the stream is available rather than when all bytes are consumed. The application is responsible for the subsequent body-reading phase, including timeouts and size limits outside the handler.

### `ofLines()` for line-by-line text data

~~~java
HttpResponse<Stream<String>> linesResponse = client.send(
        request, HttpResponse.BodyHandlers.ofLines());

try (Stream<String> lines = linesResponse.body()) {
    lines.forEach(System.out::println);
}
~~~

Illustrative code: `Stream` requires importing `java.util.stream.Stream`; each element corresponds to a line decoded using the response charset. `ofLines()` in Java 11 can also return before the body finishes arriving.

Lines are split according to the rules of `BufferedReader.readLine()`. **Newline characters are not preserved** in each `String`, so do not use `ofLines` if your business logic needs to reproduce the exact original bytes or line-ending style. For large text files, streaming line by line can save memory compared to `ofString`.

Note that `Stream<String>` is **consumed only once** per Java stream rules. Do not call `count()` and then try to call `forEach()` on the already-consumed stream. `try-with-resources` is the right choice to close the stream whether processing succeeds or fails.

### `ofPublisher()` for advanced backpressure

~~~java
HttpResponse<Flow.Publisher<List<ByteBuffer>>> reactive = client.send(
        request, HttpResponse.BodyHandlers.ofPublisher());
~~~

The illustrative snippet above requires importing `java.util.concurrent.Flow`, `java.util.List`, and `java.nio.ByteBuffer`; it is not a standalone program.

`Flow.Publisher<List<ByteBuffer>>` allows handling the body using a subscriber model with `request(n)`/`cancel()`, suitable when you need to control byte consumption demand. This handler's publisher **accepts only one actual subscriber**; any additional subscriber receives an error per the contract. If the application does not subscribe or cancel properly, the exchange lifecycle may be held open. Do not use a publisher just because you want "async" if `ofInputStream` or `ofFile` meets a simpler need well.

## 7. `Void` and responses that do not need a body

There are requests where you only need to know the HTTP status or headers, such as a health ping, an update endpoint returning only a status result, or a 204 No Content response.

~~~java
HttpResponse<Void> response = client.send(
        request, HttpResponse.BodyHandlers.discarding());

System.out.println(response.statusCode());
System.out.println(response.body() == null); // true
~~~

This pattern **reads and discards the response data** per the handler; there is no empty `String` to use. The `null` value for `body()` is intentional behavior of `BodyHandlers.discarding()`.

Distinguish carefully:

- **Having no body at the HTTP layer** (such as a 204 response) is a protocol event.
- **Not retaining the body via `BodyHandler<Void>`** is a client choice, which can happen even when the server actually sends a body.
- `HttpResponse<String>` with a text handler may receive an empty string for a response with zero data bytes. `""` and `null` have different meanings in Java.
- With `BodyHandlers.replacing(value)`, the body bytes are discarded, but `body()` returns the exact `value` provided. Do not confuse that value with data sent by the server.

`HttpResponse<Void>` still provides `statusCode()`, `headers()`, `request()`, `uri()`, and `version()`. Thus choosing `Void` does not make HTTP error checking disappear.

## 8. Complete Java 11 example with multiple body types

The example uses `com.sun.net.httpserver.HttpServer` (module **`jdk.httpserver`**) to open a local HTTP server on loopback so it does not need Internet access or an API account. The server has endpoints returning Vietnamese text, binary bytes, HTTP 404, and a 204 response. The same `HttpClient` is reused multiple times with different `BodyHandler` instances.

Create the file **HttpResponseBodyTypesDemo.java**:

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Duration;
import java.util.Arrays;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class HttpResponseBodyTypesDemo {
    private static final byte[] BINARY = {0, 1, 2, (byte) 255};

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/text", exchange -> respond(
                exchange, 200,
                "Xin chào\nDòng 2\n".getBytes(StandardCharsets.UTF_8),
                "text/plain; charset=UTF-8"));
        server.createContext("/binary", exchange -> respond(
                exchange, 200, BINARY, "application/octet-stream"));
        server.createContext("/missing", exchange -> respond(
                exchange, 404,
                "Not found".getBytes(StandardCharsets.UTF_8),
                "text/plain; charset=UTF-8"));
        server.createContext("/empty", exchange ->
                respond(exchange, 204, new byte[0], "text/plain"));
        server.start();

        Path folder = Files.createTempDirectory("http-body-types-");
        try {
            URI base = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/");
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();

            HttpResponse<String> text = client.send(
                    request(base, "text"),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            System.out.println("textStatus=" + text.statusCode());
            System.out.println("textHeader=" +
                    text.headers().firstValue("X-Trace").orElse("missing"));
            System.out.println("textLines=" +
                    text.body().lines().collect(Collectors.joining("|")));

            HttpResponse<byte[]> bytes = client.send(
                    request(base, "binary"),
                    HttpResponse.BodyHandlers.ofByteArray());
            System.out.println("binaryLength=" + bytes.body().length);
            System.out.println("lastByteUnsigned=" +
                    Byte.toUnsignedInt(bytes.body()[3]));

            Path destination = folder.resolve("download.bin");
            HttpResponse<Path> file = client.send(
                    request(base, "binary"),
                    HttpResponse.BodyHandlers.ofFile(
                            destination,
                            StandardOpenOption.CREATE_NEW,
                            StandardOpenOption.WRITE));
            System.out.println("filePathMatches=" +
                    file.body().equals(destination));
            System.out.println("fileBytesMatch=" +
                    Arrays.equals(Files.readAllBytes(file.body()), BINARY));

            HttpResponse<InputStream> streamed = client.send(
                    request(base, "text"),
                    HttpResponse.BodyHandlers.ofInputStream());
            try (InputStream in = streamed.body()) {
                System.out.println("streamTextMatch=" +
                        new String(in.readAllBytes(), StandardCharsets.UTF_8)
                                .equals("Xin chào\nDòng 2\n"));
            }

            HttpResponse<Stream<String>> lines = client.send(
                    request(base, "text"),
                    HttpResponse.BodyHandlers.ofLines());
            try (Stream<String> bodyLines = lines.body()) {
                System.out.println("lineCount=" + bodyLines.count());
            }

            HttpResponse<String> missing = client.send(
                    request(base, "missing"),
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            System.out.println("missingStatus=" + missing.statusCode());
            System.out.println("missingBody=" + missing.body());

            HttpResponse<Void> empty = client.send(
                    request(base, "empty"),
                    HttpResponse.BodyHandlers.discarding());
            System.out.println("discardBodyIsNull=" + (empty.body() == null));
        } finally {
            server.stop(0);
            Files.deleteIfExists(folder.resolve("download.bin"));
            Files.deleteIfExists(folder);
        }
    }

    private static HttpRequest request(URI base, String resource) {
        return HttpRequest.newBuilder(base.resolve(resource))
                .timeout(Duration.ofSeconds(5)).GET().build();
    }

    private static void respond(HttpExchange exchange, int status,
                                byte[] content, String contentType)
            throws IOException {
        try {
            exchange.getResponseHeaders().set("Content-Type", contentType);
            exchange.getResponseHeaders().set("X-Trace", "demo");
            if (status == 204) {
                exchange.sendResponseHeaders(status, -1);
            } else {
                exchange.sendResponseHeaders(status, content.length);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write(content);
                }
            }
        } finally {
            exchange.close();
        }
    }
}
~~~

Compile and run with **JDK 11 or later that includes `jdk.httpserver`**. If using a newer JDK, `--release 11` forces the compiler to verify Java 11 API/syntax compatibility:

~~~bash
javac --release 11 --add-modules jdk.httpserver HttpResponseBodyTypesDemo.java
java --add-modules jdk.httpserver HttpResponseBodyTypesDemo
~~~

**Exact verified stdout** (JDK 24, Java 11 source/API compatibility):

~~~text
textStatus=200
textHeader=demo
textLines=Xin chào|Dòng 2
binaryLength=4
lastByteUnsigned=255
filePathMatches=true
fileBytesMatch=true
streamTextMatch=true
lineCount=2
missingStatus=404
missingBody=Not found
discardBodyIsNull=true
~~~

### Interpreting the results

1. `textStatus=200` and `textHeader=demo` come from `HttpResponse<String>` metadata, not the text body. `headers().firstValue(...)` returns an `Optional<String>` because a header may be absent.
2. `textLines=Xin chào|Dòng 2` uses `String.lines()` on the received body; the two lines are joined for verification. Newline characters are not retained in each element.
3. `binaryLength=4` confirms the body was received as a four-byte `byte[]`. The last byte is `(byte) 255`, represented as signed `-1` in Java; `Byte.toUnsignedInt` prints `255`.
4. `filePathMatches=true`: `BodyHandlers.ofFile` returns the configured `Path`. `fileBytesMatch=true`: the file bytes match `BINARY`. `CREATE_NEW` protects against overwriting an existing filename.
5. `streamTextMatch=true`: the `InputStream` response body is read completely and automatically closed with `try-with-resources`. Do not equate `HttpResponse<InputStream>` with all data already being available when `send` returns.
6. `lineCount=2`: `Stream<String>` from `ofLines` is consumed once and closed; it is a line-oriented character stream, not an array holding all lines upfront.
7. `missingStatus=404` **does not throw `IOException`** simply because the server sends an HTTP error; `missingBody=Not found` shows that `BodyHandlers.ofString` still receives the error body.
8. `discardBodyIsNull=true`: `BodyHandlers.discarding` returns `Void`/`null` per its contract; the server uses 204 to demonstrate an HTTP response without a body.

The example cleans up the written file and temporary directory, closes streams using `try-with-resources`, and stops the local HTTP server. The server uses loopback and calls no external services; environments where socket binding is prohibited or the `jdk.httpserver` module is missing require appropriate configuration to run.

**Limitations of the example:** this is a small demo using very small bodies; `readAllBytes` is only reasonable because the content is short. In production, you may need to read block by block or line by line, limit byte counts, and enforce a deadline over the entire download process.

## 9. `HttpResponse<T>` metadata that does not depend on `T`

| Method | Result | Notes |
| --- | --- | --- |
| `statusCode()` | `int`, e.g., 200, 201, 204, 404, 500 | Does not automatically throw an exception for 4xx/5xx statuses |
| `headers()` | `HttpHeaders` | Case-insensitive lookup; header values may be absent or multi-valued |
| `body()` | `T` per `BodyHandler<T>` | May not have consumed all bytes yet for streaming bodies |
| `request()` | `HttpRequest` associated with the response | Provides information on the request tied to the result |
| `uri()` | `URI` of the response | May differ from the initial URI after redirects |
| `version()` | Actual `HttpClient.Version` | May differ from the preferred version requested |
| `previousResponse()` | `Optional<HttpResponse<T>>` | May relate to redirect steps; do not use previous responses to re-read every body |
| `sslSession()` | `Optional<SSLSession>` | Present only when supported by the corresponding TLS context |

Example:

~~~java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

int status = response.statusCode();
String contentType =
        response.headers().firstValue("Content-Type").orElse("unknown");
String body = response.body();
~~~

This is **illustrative code** and does not create `client` or `request` itself. Checking status and headers should happen **before assuming the body can be parsed in the expected format**. Do not use `response.body().toString()` on a `byte[]` to inspect contents; by default Java only prints the class name and hash code, not the bytes.

### HTTP 4xx/5xx are still normal responses at the protocol layer

An HTTP server can return `404 Not Found` with a text or JSON body explaining the error. When using `BodyHandlers.ofString`, Java can produce:

~~~java
HttpResponse<String> error = client.send(
        request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

if (error.statusCode() >= 400) {
    // Record the HTTP error per the API contract and process error.body().
}
~~~

The code above is an **illustrative snippet**. `IOException`, `HttpTimeoutException`, or `InterruptedException` only arise under the I/O/deadline contract; **they are not automatically raised just because `status == 404`**.

For error responses containing sensitive data, do not log the raw body unchecked. To reduce memory exhaustion risk, bound response data even when the server reports an error and sends a huge body.

## 10. `BodyHandler<T>` can choose a subscriber based on status/headers

Factories like `BodyHandlers.ofString()`/`ofFile()`/`ofByteArray()` **do not evaluate status themselves**. When you want to vary how the body is received based on response metadata *before the body starts streaming*, you can provide a custom `BodyHandler<T>`:

~~~java
HttpResponse.BodyHandler<String> handler = responseInfo -> {
    if (responseInfo.statusCode() >= 200
            && responseInfo.statusCode() < 300) {
        return HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8);
    }
    return HttpResponse.BodySubscribers.replacing("body ignored for error");
};
~~~

This snippet is a **standalone illustration of creating a handler**; sending a real request still requires `client` and `request`. In Java 11, `BodyHandler<T>` is a functional interface taking `ResponseInfo` (status/headers/version) and returning `BodySubscriber<T>`. Both branches here produce `BodySubscriber<String>`, so the handler has type `BodyHandler<String>`.

- The 2xx branch decodes text using UTF-8.
- The other branch discards the response bytes and returns the replacement string provided by the application.
- **The replacement string is not a body from the server**: it is purely a client-side logical value.
- `BodyHandler` is suitable for deciding how to receive the body; if you need to check schema, MIME, byte limits, security, and HTTP error reporting, you must design more thoroughly rather than relying solely on 2xx status.

When you do not need to optimize the body-receiving path by status, it is often simpler to use `ofString` to receive a size-bounded response, then check `response.statusCode()` and parse the content according to the schema.

### Customizing into another Java object

For a JSON API returning an object, the common approach is:

~~~text
BodyHandler<String> receives JSON bytes -> String
      |
      v
Check status and Content-Type
      |
      v
JSON parser/validator builds DTO, e.g., UserDto
      |
      v
Application continues processing the object
~~~

Do not assign `HttpResponse<UserDto>` when the handler returns `String`. If you want `body()` to return `UserDto` directly, you must build a `BodySubscriber<UserDto>` yourself or use `BodySubscribers.mapping(...)` with a valid parsing function; that is **conversion logic written by the application**, not default JDK behavior. Do not include hypothetical JSON parser code before choosing a specific library/schema.

## 11. Synchronous, asynchronous, and when the body completes

The same handler can be used with `send` or `sendAsync`:

~~~java
HttpResponse<byte[]> sync = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

CompletableFuture<HttpResponse<byte[]>> async = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofByteArray());
~~~

These two illustrative snippets require existing `client`/`request` and imports. The synchronous result `HttpResponse<byte[]>` and the asynchronous result `CompletableFuture<HttpResponse<byte[]>>` share **the same body type logic**. `sendAsync` only changes how the result is obtained:

- `send(...)` can block the thread and throw `IOException`/`InterruptedException`.
- `sendAsync(...)` returns a future; I/O/timeout errors typically complete the future exceptionally; `join()` can throw `CompletionException`.
- With handlers that accumulate the whole body (`ofString`, `ofByteArray`) or write to a file (`ofFile`), `HttpResponse` appears once the body has been received/processed per the handler.
- With streaming handlers (`ofInputStream`, `ofLines`, `ofPublisher`), `HttpResponse` can appear **before** all data is received; the caller must continue consuming and/or closing/canceling.

**Do not think `sendAsync` always means the body is streaming.** `sendAsync(..., ofString())` still gathers the body into a `String`; whereas `send(..., ofInputStream())` is a synchronous call *returning a stream* that may still need to be read further.

### Timeouts do not automatically bound every subsequent streaming body read

`HttpRequest.Builder.timeout(Duration)` serves to bound receiving the response per the HTTP client's contract, but a streaming handler can return `HttpResponse` as soon as headers are received. Therefore, do not treat the request timeout as a guarantee that any subsequent `InputStream.read()` automatically has a per-read deadline and minimum throughput.

When receiving large payloads, you need dedicated policies for byte limits, rate/idle timeouts, task cancellation, closing streams, and the overall business deadline. Similarly, `CompletableFuture.orTimeout(...)` only manages the future's state per the `CompletableFuture` contract; **it does not automatically roll back server side effects or replace closing resources**.

## 12. Choosing a body type for real-world needs

| Need | Choose handler | Reason |
| --- | --- | --- |
| API returning small/medium text with clear charset | `ofString(UTF_8)` | Immediately usable as a `String` |
| API returning small/medium JSON | `ofString(UTF_8)` then parse JSON | Parser lives in application logic |
| Small image download or signature/checksum needing exact bytes | `ofByteArray()` | Does not convert bytes into characters |
| File download without holding everything in RAM | `ofFile(path, options)` | Writes to file, returns `Path` |
| Processing download chunk by chunk of bytes | `ofInputStream()` | Application controls reading/closing |
| Processing long logs/text line by line | `ofLines()` | Obtains `Stream<String>` by line; must be closed |
| Only interested in status/headers | `discarding()` | Does not retain the body |
| Reactive pipeline needing backpressure | `ofPublisher()` | Receives `Publisher`, manages subscription |
| Need to decide handler from status/headers | Custom `BodyHandler<T>` | Selects the appropriate `BodySubscriber` |
| Need a Java DTO from JSON | String/bytes + custom validator/parser or custom subscriber | JDK does not parse JSON automatically |

**Note when handling untrusted data:** Bound the size and verify content type before feeding bytes into a parser or RAM. Some newer JDKs add body-limiting APIs, but when writing standard **Java 11** code, use Java 11-compatible limiting mechanisms or custom streaming policies; do not put newer APIs into code compiled with `--release 11`.

## 13. Common mistakes and how to fix them

| Misconception / bug | What actually happens | How to handle it |
| --- | --- | --- |
| "`HttpResponse<String>` is a parsed JSON response." | Body is a text `String` | Parse JSON and validate schema separately |
| "Call `client.send` without a handler." | The API requires `BodyHandler<T>` | Choose an appropriate handler |
| "`BodyPublisher` returns `HttpResponse<T>`." | Publisher belongs to the **request** direction | Use `BodyHandler` for the response direction |
| "Choosing generic `T` makes Java auto-convert bytes to `T`." | The handler determines conversion | Choose/write a `BodyHandler` of the right type |
| "`byte[]` can be cast to `String`." | Two distinct types | Decode with the right charset when it is truly text |
| "`ofString` is safe for all binary data." | Incorrect decoding can lose original bytes | Use `ofByteArray`/`ofFile`/stream |
| "`ofString`/`ofByteArray` are harmless on huge responses." | Risk of consuming large amounts of RAM | Bound body size, use streaming/file |
| "`ofFile` returns the file contents directly." | `body()` is a `Path` | Use `Files` if you need to read the data |
| "`ofFile` will never overwrite an existing file." | Depends on `OpenOption` | Use `CREATE_NEW` if overwriting must be prevented |
| "`ofFile` only downloads if status is 200." | Default handler does not check status | Check status, use a safe handler/flow |
| "`ofInputStream` means the body is fully received before `send` returns." | Body may still be arriving | Keep reading and close per contract |
| "`Stream<String>` from `ofLines` can be reused multiple times." | Java `Stream` is single-use | Process in one pass and close the resource |
| "`ofLines` preserves original newline bytes." | Returns text lines without line terminators | Use bytes/stream if preservation is required |
| "`BodyHandlers.discarding` returns an empty string." | `HttpResponse<Void>.body() == null` | Do not call methods on a null body |
| "HTTP 404/500 automatically throws `IOException`." | It is still an HTTP response with a status | Check `statusCode()` |
| "With the same handler, `sendAsync` always reads faster than `send`." | Differs in how results are awaited/composed | Choose by architecture, measure real latency |
| "Seeing `HttpResponse` means the entire streaming body has finished downloading." | Headers may have just finished arriving | Close/consume the stream and manage deadlines |
| "`Content-Type` is always accurate." | Server may misdeclare or omit it | Verify/validate when safety matters |
| "No need to close a streaming response body." | May hold open HTTP connections/resources | Use `try-with-resources`, close/cancel |
| "`HttpResponse<Void>` does not need status checks." | `Void` only discards the body | Still check metadata and HTTP errors |

## 14. Pre-production checklist

1. **What is the purpose of the body?** Text, JSON, binary, file download, byte stream, line stream, or no body needed?
2. **Does `HttpResponse<T>` match the `BodyHandler<T>` actually passed?** Do not rely on casts or type erasure.
3. **Is the right charset used?** For UTF-8, specify `StandardCharsets.UTF_8` explicitly if the endpoint specifies it.
4. **Did you check the HTTP status?** Do not assume 4xx/5xx are Java exceptions.
5. **Is the body size bounded?** Avoid reading everything into `String`/`byte[]` if the size is unknown upfront.
6. **If writing a file, are filename, write permissions, overwrite, checksum, and cleanup policies clear?**
7. **If receiving a stream, did you read to EOF or close/cancel?** Do not leave connections open.
8. **If using `ofLines`, is losing the original line-ending style acceptable?**
9. **If using `Void`, do you understand `body()` is `null` and there is no server content left to read?**
10. **If parsing into a DTO, are there schema/content-type validation and proper error-body handling?**
11. **If asynchronous, are future failures observed and deadlines/cancellations handled properly?**
12. **If targeting Java 11, have you verified all APIs in your examples actually exist in Java 11?**

**Conclusion:** `HttpResponse<T>` stores the same metadata structure for every response, but **the body type depends on `BodyHandler<T>`**. Choose `String` for text, `byte[]` for small binary payloads, `Path` for files, `InputStream`/`Stream<String>` for streaming data, and `Void` when only status/headers are needed. Even after choosing the right type, you must still manage status codes, size limits, charsets, and resource lifecycles.

## Official, still-applicable references

- [Oracle Java SE 11 — `HttpResponse<T>`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): `body()`, `statusCode()`, `headers()`, and generic typing.
- [Oracle Java SE 11 — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): built-in handlers available since Java 11.
- [Oracle Java SE 11 — `HttpResponse.BodyHandler<T>`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandler.html): selecting a `BodySubscriber` from `ResponseInfo`.
- [Oracle Java SE 11 — `HttpResponse.BodySubscribers`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): processing bytes into `String`/`byte[]`/`Path`/streams.
- [Oracle Java SE 25 — `HttpResponse.BodyHandlers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): supported body handler contracts.
- [Oracle Java SE 25 — `HttpResponse.BodySubscribers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): responsibility for closing streaming bodies and subscriber limits.
- [Oracle Java SE 11 — module `jdk.httpserver`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/module-summary.html): minimal HTTP server for Java 11 tests.

All presented APIs are part of Java 11 or continue to be supported today. Do not use the incubator HTTP Client, legacy techniques, or assume that the generic type `T` automatically parses data from the network.