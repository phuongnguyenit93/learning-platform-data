# `BodyHandlers.ofLines` and Stream Lifecycle When Reading HTTP Responses (Java 11+)

## 1. Why read an HTTP response line by line?

When an HTTP server returns a long text document, logs, line-oriented reports, continuous line streams, or content that can be processed incrementally, **reading the entire body into a single `String`** is not always suitable. You may want to process each line as data arrives instead of waiting for the full download or holding the entire text in RAM.

Since **Java 11**, the standard HTTP Client in module `java.net.http` provides the factory:

```java
HttpResponse.BodyHandlers.ofLines()
```

It creates a `BodyHandler<Stream<String>>`. When used to send a request:

```java
HttpResponse<Stream<String>> response = client.send(
        request, HttpResponse.BodyHandlers.ofLines());
```

Here `response.body()` is a **`java.util.stream.Stream<String>`**, where each element is one line of text from the HTTP response. This is an **I/O-backed stream**, not a preloaded `List<String>`.

**Three most important rules:**

1. `send(..., ofLines())` can return `HttpResponse` **before the entire body is received**. Receiving and decoding lines may continue while the application traverses the stream.
2. **A `Stream` can only be consumed once.** Do not traverse it, call `count()`, and then reuse the same stream for `forEach`.
3. **You must read it to completion or close the stream when no longer used.** Use `try-with-resources` around `response.body()` to ensure resources are released even on early exit or error.

This lesson focuses on *body streaming* and `Stream` lifecycle in Java 11+, while also covering charsets, line terminators, I/O errors, HTTP status handling, and limits on untrusted data.

## 2. Data types, mechanism, and related objects

### 2.1. Signatures and flow

`HttpResponse.BodyHandlers.ofLines()` returns:

```java
HttpResponse.BodyHandler<Stream<String>>
```

Result type from `HttpClient`:

```java
HttpResponse<Stream<String>>
```

Flow diagram:

```text
HttpRequest
    |
    v
HttpClient.send(request, BodyHandlers.ofLines())
    |
    | Reads HTTP response headers; body may still be arriving
    v
HttpResponse<Stream<String>>
    |
    | response.statusCode(), headers(), uri(), version()
    |
    v
response.body(): Stream<String>
    |
    | Reads bytes from connection as needed
    | Decodes bytes -> characters according to charset
    | Splits into lines
    v
Stream operations: filter / map / limit / forEach / count
    |
    v
Read to end (EOF) OR stream.close() if stopping early
    |
    v
Release resources associated with the HTTP exchange
```

Unlike `BodyHandlers.ofString()` (which accumulates the body into a `String` before returning the response), `ofLines()` lets the application **consume lines incrementally**.

### 2.2. An HTTP Stream is not a collection

`Stream<String>` is not a `List<String>`; it supports *pipeline* operations:

- `filter(predicate)`: retains only lines matching the condition.
- `map(function)`: transforms each line.
- `limit(n)`: consumes at most `n` elements from this pipeline.
- `forEachOrdered(action)`: executes the action in encounter order of the ordered stream.
- `count()`: traverses to count the number of elements.
- `findFirst()`: finds the first element; can short-circuit early.
- `anyMatch(predicate)`: checks a condition and can short-circuit early.

Operations like `filter` and `map` are **intermediate and lazy**. Only when a terminal operation (`forEachOrdered`, `count`, `findFirst`, ...) runs is the stream traversed. Calling `filter` and getting a new `Stream` does **not** mean the response has finished downloading.

Do not assume the stream is backed by static data; when backed by the network, traversal may have to **wait for the server to send subsequent bytes**.

## 3. Lifecycle of the Stream: ownership, consumption, and closing

### 3.1. Recommended basic pattern

```java
HttpResponse<Stream<String>> response =
        client.send(request, HttpResponse.BodyHandlers.ofLines());

try (Stream<String> lines = response.body()) {
    lines.forEachOrdered(System.out::println);
}
```

This is an **illustrative code snippet** inside a method that has `client`, `request`, and imports `java.util.stream.Stream`; `client.send` can throw `IOException` and `InterruptedException`.

Because `Stream` implements `AutoCloseable`, `try-with-resources` guarantees calling `lines.close()` when leaving the block. This matters for I/O-backed sources even when:
- The pipeline runs to completion.
- Code calls `limit(10)` and stops.
- Code finds the first element via `findFirst()`.
- An error occurs while processing individual lines.
- The caller decides not to read the body due to an invalid HTTP status.

**Note:** for I/O-backed streams, calling `close()` is a resource-management obligation. Do not generalize from pure in-memory streams such as `List.stream()`, which normally do not need closing.

### 3.2. Read completely or close early?

The API documentation for `HttpResponse.BodySubscribers.ofLines(Charset)` describes two ways to ensure resource release:

1. **Read all lines until the end of the stream**.
2. If unwilling or unable to read everything, **call `BaseStream.close()`**.

In application code, using `try-with-resources` even when you intend to read everything is good defensive practice.

When **closing the stream before reading the entire body**, the HTTP Client may close the underlying HTTP connection, making the connection **unavailable for reuse** on subsequent requests. This is a possible performance trade-off, not a reason to keep the stream open indefinitely. Closing promptly at the right time matters more than holding onto a connection you no longer need.

**Do not assume** that simply calling `limit(2)` automatically releases the remaining data. `limit` only caps the number of **stream elements requested**, and does not replace `close`.

### 3.3. Proper early-termination pattern

```java
HttpResponse<Stream<String>> response =
        client.send(request, HttpResponse.BodyHandlers.ofLines());

try (Stream<String> lines = response.body()) {
    lines.limit(2).forEachOrdered(System.out::println);
}
// End of try: close() is called, even if the body has many more lines.
```

This is **illustrative code**, and needs to be inside a method that handles exceptions from `send`.

### 3.4. Do not reuse a consumed Stream

**Wrong:**

```java
Stream<String> lines = response.body();
long n = lines.count();
lines.forEach(System.out::println); // Cannot traverse a second time.
```

This is an **anti-example** and can throw `IllegalStateException` because the stream has already been operated upon by a terminal operation. Do not write this for HTTP streams or regular streams.

**Correct when wanting to count and process simultaneously:**

```java
AtomicInteger seen = new AtomicInteger();
try (Stream<String> lines = response.body()) {
    lines.forEachOrdered(line -> {
        System.out.println(line);
        seen.incrementAndGet();
    });
}
System.out.println("Read " + seen.get() + " lines");
```

This illustrative snippet requires importing `java.util.concurrent.atomic.AtomicInteger`. `AtomicInteger` is not always necessary; a counter variable managed in sequential execution also works. The key is **counting and processing in the same single pass**.

To re-read the body from the start, you need a replayable source (e.g., the body has been stored somewhere suitable) or to send another request when business logic allows. **Never reuse the old stream.**

### 3.5. Do not return a Stream outside a closed scope

**Lifecycle bug:**

```java
Stream<String> loadLines() throws Exception {
    HttpResponse<Stream<String>> response =
            client.send(request, HttpResponse.BodyHandlers.ofLines());
    try (Stream<String> lines = response.body()) {
        return lines; // Returns an object that was just closed upon exiting try.
    }
}
```

This is an **anti-example** inside a class with `client` and `request`. The caller receives an already-closed stream that can no longer be used validly.

Instead of returning a stream with unclear closing ownership, either:
- Process the stream **inside** the method and return the computed result.
- Or clearly define a contract transferring **stream ownership** to the caller; the caller must close it properly.

When possible, prefer the first approach to prevent resource leaks.

## 4. How `ofLines` splits lines: CR, LF, CRLF, and blank lines

`BodyHandlers.ofLines()` receives bytes, decodes them into characters, and splits them following rules like `BufferedReader.readLine()`.

Supported line terminators:
- `\n` (*line feed*, LF).
- `\r` (*carriage return*, CR).
- `\r\n` (CR immediately followed by LF).

Line terminators are **not included in the resulting `String`**. Consecutive line terminators produce empty lines. If the body **ends with a line break**, no extra trailing empty line is added after that final terminator.

Example decoded body:

```text
first\r\nViệt Nam\n\nlast\r
```

That is an **escaped representation** to illustrate line breaks, not literal displayed text. The stream produces four elements in order:

```text
[first]
[Việt Nam]
[]
[last]
```

The third line is the empty string `""` because there are two consecutive line breaks. The complete example in Section 8 verifies this exact input.

**Do not confuse counting units:**
- `count()` counts **lines**.
- `String.length()` on each line counts **UTF-16 code units**.
- Bytes downloaded over HTTP depend on the charset, content coding, and protocol layer.

If the application truly needs to **preserve exact raw bytes, exact `\r/\n` terminators, or byte offsets**, `ofLines()` is not the right tool because it decodes and strips line terminators. Use `BodyHandlers.ofInputStream()` or an appropriate byte-oriented body handler instead.

## 5. Charset: response `Content-Type` determines decoding

`BodyHandlers.ofLines()` automatically selects the charset from the **HTTP response `Content-Type`**, following the same rules as `BodyHandlers.ofString()`:

- If the response declares a charset **supported by Java**, Java uses that charset to convert bytes to characters.
- If `Content-Type` is missing or has no usable charset, the API defaults to **UTF-8**.
- Selecting a charset that disagrees with the bytes actually sent by the server can cause garbled text (*mojibake*) or replacement characters.

Example response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=ISO-8859-1
```

The server sends bytes representing `"café\nfinal"` encoded in ISO-8859-1. `ofLines()` yields the lines `"café"` and `"final"` when data and metadata agree.

### 5.1. `ofLines` has no overload taking a Charset directly

In Java 11, the convenience factory is:

```java
HttpResponse.BodyHandlers.ofLines()
```

Do not write `BodyHandlers.ofLines(StandardCharsets.UTF_8)` because that overload **does not exist**.

If a custom protocol requires **explicitly choosing a charset regardless of the header**, you can build a `BodyHandler` with a lambda returning `BodySubscribers.ofLines(Charset)`:

```java
HttpResponse.BodyHandler<Stream<String>> utf8LineHandler =
        responseInfo ->
                HttpResponse.BodySubscribers.ofLines(StandardCharsets.UTF_8);
```

This is an illustrative snippet in a scope importing the HTTP types, `Stream`, and `StandardCharsets`. It is supplementary knowledge: if the server obeys `Content-Type`, `BodyHandlers.ofLines()` is usually simpler and more appropriate. Do not force UTF-8 on a body actually encoded as ISO-8859-1 and blame the server.

**Important:** `Content-Type` does not automatically turn JSON into Java objects. If the server sends **NDJSON/JSON Lines** (one JSON value per line), `ofLines()` only produces **the raw string of each line**. The application must still parse JSON and validate schemas using an appropriate library. Do not assume all multi-line text is valid NDJSON.

### 5.2. Charset differs from Content-Encoding

`Content-Type: text/plain; charset=utf-8` describes **the text media type and charset**; `Content-Encoding: gzip` is **the compression encoding of the representation**. They are two separate layers.

Do not assume that calling `ofLines()` alone automatically handles every compressed response body from the server. If the response uses a content coding requiring separate decoding, you must apply the appropriate decompression mechanism before splitting lines. For data that must preserve exact bytes or uses binary formats, prefer reading bytes and decoding with explicit control.

## 6. Handling status before consuming the stream

An HTTP `404` or `500` response **can still carry a body** and still normally return `HttpResponse<Stream<String>>`. `BodyHandlers.ofLines()` does not automatically throw an exception merely because the status is in the 4xx/5xx range; default body handlers receive error bodies as well.

Example:

```java
HttpResponse<Stream<String>> response =
        client.send(request, HttpResponse.BodyHandlers.ofLines());

try (Stream<String> lines = response.body()) {
    if (response.statusCode() >= 200 && response.statusCode() < 300) {
        lines.forEachOrdered(System.out::println);
    } else {
        // Error body not needed: let try-with-resources close the stream.
        System.err.println("HTTP " + response.statusCode());
    }
}
```

This is an **illustrative snippet** inside an exception-handling method. If business logic needs the error content for diagnostics, you can read **a reasonably bounded number of lines** inside the try block and then close the stream, avoiding logging sensitive data or huge payloads.

Specifically, if code checks `statusCode()` and immediately `return`s **without closing the body stream**, resources may remain retained.

For endpoints where only the status code is needed and **no body is needed at all**, you can choose `BodyHandlers.discarding()` upfront instead of `ofLines()`. The response body type is then `Void`; the HTTP client actively discards the body via the handler. If you need to pick a handler **depending on status/headers** before receiving the body, you can implement a custom `BodyHandler`, but only do so when clearly required.

## 7. Reading early or partially does not mean business data is valid

Suppose the server sends 100,000 lines. Code reads only the first 10 lines with `limit(10)` and closes the stream. That means:

- The program has **processed at most 10 lines** (depending on the pipeline and data).
- The program has **not** verified any of the remaining lines.
- The connection may not be reused if closed before the full body was downloaded.
- You cannot conclude the entire response is valid JSON Lines/CSV, or that a report downloaded completely.

If the feature needs **all of the data**, traverse to the end, monitor errors, and mark completion only after processing succeeds. If you only need **a sample** or **the first line**, closing early is right, provided you clearly record that the result is partial.

Streams are *lazy*: `lines.filter(...)` does not read all lines immediately. A program can receive response header 200 and start processing lines; network errors may appear **later** during stream traversal. `statusCode() == 200` does not guarantee all body bytes arrived or parsed successfully.

## 8. Complete Java 11+ program with a local HTTP server

The following example uses the standard `HttpClient` to call an **HTTP server listening only on `127.0.0.1`**, created by the program itself. The fixture server demonstrates line data, charsets, HTTP 404, and `sendAsync` **without external Internet access**.

The program uses:
- `/lines`: UTF-8 text with `\r\n`, `\n`, blank lines, and `\r`.
- `/latin`: ISO-8859-1 text containing `é`.
- `/missing`: 404 response, where the body stream must still be closed even though unused.
- `limit(2)`: stops early and closes via `try-with-resources`.
- `sendAsync`: counts non-empty lines inside the callback and returns the completed result.

Save as **`HttpLinesDemo.java`**:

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
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

public class HttpLinesDemo {
    private static void reply(HttpExchange exchange, int status,
                              String type, byte[] bytes) throws IOException {
        try {
            exchange.getResponseHeaders().set("Content-Type", type);
            exchange.sendResponseHeaders(status, bytes.length);
            try (OutputStream output = exchange.getResponseBody()) {
                output.write(bytes);
            }
        } finally {
            exchange.close();
        }
    }

    private static HttpRequest get(URI uri) {
        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/lines", exchange ->
                reply(exchange, 200, "text/plain; charset=utf-8",
                        "first\r\nViệt Nam\n\nlast\r"
                            .getBytes(StandardCharsets.UTF_8)));
        server.createContext("/latin", exchange ->
                reply(exchange, 200, "text/plain; charset=ISO-8859-1",
                        "café\nfinal".getBytes(StandardCharsets.ISO_8859_1)));
        server.createContext("/missing", exchange ->
                reply(exchange, 404, "text/plain; charset=utf-8",
                        "not found\n".getBytes(StandardCharsets.UTF_8)));
        server.start();

        try {
            URI base = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort());
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();

            HttpResponse<Stream<String>> response = client.send(
                    get(base.resolve("/lines")),
                    HttpResponse.BodyHandlers.ofLines());
            System.out.println("status=" + response.statusCode());
            AtomicInteger count = new AtomicInteger();
            try (Stream<String> lines = response.body()) {
                lines.forEachOrdered(line -> {
                    System.out.println("line=[" + line + "]");
                    count.incrementAndGet();
                });
            }
            System.out.println("lineCount=" + count.get());

            HttpResponse<Stream<String>> shortResponse = client.send(
                    get(base.resolve("/lines")),
                    HttpResponse.BodyHandlers.ofLines());
            try (Stream<String> lines = shortResponse.body()) {
                lines.limit(2).forEachOrdered(
                        line -> System.out.println("firstTwo=[" + line + "]"));
            }
            System.out.println("shortClosed=true");

            HttpResponse<Stream<String>> latin = client.send(
                    get(base.resolve("/latin")),
                    HttpResponse.BodyHandlers.ofLines());
            try (Stream<String> lines = latin.body()) {
                lines.forEachOrdered(
                        line -> System.out.println("latin=[" + line + "]"));
            }

            HttpResponse<Stream<String>> missing = client.send(
                    get(base.resolve("/missing")),
                    HttpResponse.BodyHandlers.ofLines());
            System.out.println("missingStatus=" + missing.statusCode());
            try (Stream<String> unused = missing.body()) {
                // Reject 404: do not read body, yet still close stream.
            }
            System.out.println("errorStreamClosed=true");

            CompletableFuture<Long> async = client.sendAsync(
                    get(base.resolve("/lines")),
                    HttpResponse.BodyHandlers.ofLines()
            ).thenApply(res -> {
                try (Stream<String> lines = res.body()) {
                    return lines.filter(line -> !line.isEmpty()).count();
                }
            });
            System.out.println("asyncNonEmpty=" + async.join());
        } finally {
            server.stop(0);
        }
    }
}
```

Compile with a compiler supporting Java 11 level and run:

```bash
javac -encoding UTF-8 --release 11 HttpLinesDemo.java
java HttpLinesDemo
```

**Output verified on JDK 24 when compiled with `--release 11`:**

```text
status=200
line=[first]
line=[Việt Nam]
line=[]
line=[last]
lineCount=4
firstTwo=[first]
firstTwo=[Việt Nam]
shortClosed=true
latin=[café]
latin=[final]
missingStatus=404
errorStreamClosed=true
asyncNonEmpty=3
```

### 8.1. Explaining the output

- `status=200` is HTTP metadata. When code receives the response, the body may not be fully downloaded yet; lines are pulled as `response.body()` is traversed.
- `line=[first]` and `line=[Việt Nam]`: the stream split on `\r\n` and `\n`, stripping line-break characters.
- `line=[]`: there is **one blank line** between two consecutive line breaks.
- `line=[last]`: the trailing `\r` terminates the line without creating an extra blank line.
- `lineCount=4`: all four lines were traversed in order.
- `firstTwo=[...]` and `shortClosed=true`: `limit(2)` requests only two lines, then `try-with-resources` closes the stream; `shortClosed=true` is a message printed after leaving the try block, and does **not** measure whether the underlying connection was reused.
- `latin=[café]` proves `ofLines()` uses the ISO-8859-1 charset from the response `Content-Type`, rather than always forcing UTF-8.
- `missingStatus=404`, yet `send` still returns `HttpResponse`. Since the app does not need the error body, the stream is closed immediately.
- `asyncNonEmpty=3`: there are three non-empty lines (`first`, `Việt Nam`, `last`). The async callback traverses and closes the stream itself, then `join()` waits for the processed result.

The example uses HTTP over **loopback for testing**; sending unencrypted sensitive data over real networks is not recommended. `com.sun.net.httpserver` is used as a **fixture server** (from `jdk.httpserver`); in a client-only project, you do not need this server module. If organizing source with `module-info.java`, declare `requires java.net.http;` for the client and add `requires jdk.httpserver;` only when using the fixture server. The commands above run on the **classpath** and do not require a `module-info` file.

## 9. `sendAsync` + `ofLines`: the Future can complete before the body finishes

Simple form:

```java
CompletableFuture<HttpResponse<Stream<String>>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofLines());
```

With this body handler, the future containing the response may complete **once headers and the readable stream are available**, not necessarily after all lines have been consumed.

**Do not write:**

```java
HttpResponse<Stream<String>> response = future.join();
System.out.println("Download completed");
// If response.body() has not been traversed/closed yet, that conclusion can be wrong.
```

`future.join()` only waits for the **response future**. It does not automatically cause a streamed response body to be traversed to EOF.

### 9.1. Combining traversal and closing into `CompletableFuture`

```java
CompletableFuture<Long> processed = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofLines()
).thenApply(response -> {
    try (Stream<String> lines = response.body()) {
        return lines.filter(s -> !s.isEmpty()).count();
    }
});

long nonEmptyLineCount = processed.join();
```

This is an **illustrative snippet** in a scope with `client`, `request`, `Stream`, and `CompletableFuture`. Here `processed` completes successfully only after the callback has **counted all lines** and closed the stream. This makes sense when the caller genuinely needs the count result.

**Blocking warning:** traversing a `Stream<String>` backed by the network may **wait for subsequent data**. When calling `thenApply`, this processing may run on the thread completing the future (depending on the executor mechanism); do not attach long reads or heavy CPU work to a critical thread without an appropriate executor strategy. Consider `thenApplyAsync(..., executor)` along with resource limits and cancellation mechanisms in high-concurrency systems.

### 9.2. Future exception handling

Network errors can cause the `sendAsync` future to complete exceptionally. Errors arising while traversing the stream inside the callback can also fail `processed`; when calling `join()`, the error is typically wrapped in `CompletionException`.

Do not treat a **succeeded** future as sufficient to conclude the status is in the 2xx range. Even in an asynchronous pipeline, check `response.statusCode()`; a 404 response can still complete normally.

If handling errors with `handle` or `exceptionally`, **do not swallow the error** and return an empty result as if the download succeeded. Clearly record failure states per business constraints and ensure the stream is closed once `HttpResponse` has been obtained.

## 10. I/O errors while traversing the Stream

When reading the full body via `BodyHandlers.ofString()`, body-reading errors typically occur during the request `send`/future phase. With a **streaming body**, receiving the response successfully does not prove that unread lines arriving later will succeed completely.

There are at least three phases to keep in mind:

| Phase | Possible symptoms | What to do |
| --- | --- | --- |
| Before receiving response | Connection failure, timeout, TLS failure; `send` throws `IOException`/`InterruptedException`. | Handle at the HTTP call layer; do not fabricate status 500 when there is no response. |
| After response arrives, while traversing lines | Connection dropped, invalid bytes, or body read error; may see `UncheckedIOException` when the stream pipeline accesses I/O. | Ensure stream is closed, mark processing failed, and do not treat partial results as complete. |
| Inside per-line processing logic | Parser, validator, or callback throws an exception. | Let try-with-resources close the stream; distinguish business errors from network errors. |

The `Stream` API does not allow most pipeline operations to throw checked `IOException` directly; I/O errors while traversing the source can be reported via **`java.io.UncheckedIOException`**. Therefore, a `catch(IOException)` around `client.send(...)` alone **does not reliably cover errors occurring during a stream terminal operation**.

Illustrative handling snippet:

```java
HttpResponse<Stream<String>> response =
        client.send(request, HttpResponse.BodyHandlers.ofLines());
try (Stream<String> lines = response.body()) {
    lines.forEachOrdered(this::handleLine);
} catch (java.io.UncheckedIOException ex) {
    // I/O error while traversing the stream source.
    throw ex;
}
```

This is **illustrative code inside a class**, assuming a `handleLine(String)` method, imports, and an enclosing method handling `send`'s exceptions. In a real application, the catch branch should execute an appropriate recovery/error-recording policy rather than merely rethrowing trivially. Do not log raw sensitive data or stack traces into public responses.

**When the source is truncated:** some initial lines may have already been processed before the error occurs. If integrity matters, organize processing using staging or transactions, committing completion only upon reaching a valid EOF, and never publishing partial output as a success.

## 11. Data limits: streaming does not guarantee safe unbounded memory

Using `ofLines()` can save memory compared to loading the entire body, because you do not create a single `String` holding all content before processing. But that **does not mean every large response is safe**.

### 11.1. A single line can be huge

If the server sends hundreds of MB **with no `\n` or `\r`**, the library has to locate a line boundary; the contents of that single line can become a massive `String`. `ofLines()` **does not provide a parameter capping maximum line length**.

Furthermore:
- `lines.collect(Collectors.toList())` accumulates **all lines in RAM**, forfeiting incremental processing benefits.
- `lines.count()` must traverse the entire source and may run for a long time.
- `lines.limit(100)` caps only the **number of lines**, not **input bytes** or **the length of a single line**.
- `Content-Length` may be absent or may not reflect post-decompression bytes; do not rely solely on that header as your only limit.

If the system ingests untrusted content and needs **hard caps by byte count or per line**, choose `BodyHandlers.ofInputStream()` with a byte counter, reader/decoder, and a line-length-bounded parser, or build a suitable custom body subscriber. Always also consider deadlines/timeouts, cancellation, concurrent request limits, and decompression constraints.

### 11.2. Separating line count, byte count, and time limits

| Limit | Does `ofLines()` enforce it automatically? | Recommendation |
| --- | --- | --- |
| Number of **processed** lines | Can use pipeline `limit(n)`. | Still must close the stream after stopping. |
| Number of **downloaded bytes** | No direct limit parameter on `ofLines()`. | Consider a byte-bounded source before decoding/line splitting. |
| Size of **a single line** | No direct parameter. | Use a parser with a per-line threshold if the source is untrusted. |
| Total operation timeout | Does not arise automatically from `Stream`. | Set request timeouts and suitable supervision/cancellation mechanisms. |
| Number of concurrent body streams | Not bounded automatically by business logic. | Enforce concurrency caps and manage resource closing. |

For endpoints returning **large payloads consisting of valid moderately sized lines**, streaming remains a very useful option.

## 12. Comparison with other BodyHandlers

| BodyHandler | `HttpResponse<T>` type | When to choose |
| --- | --- | --- |
| `BodyHandlers.ofLines()` | `HttpResponse<Stream<String>>` | Line-delimited text; incremental processing via a Stream pipeline. |
| `BodyHandlers.ofString()` | `HttpResponse<String>` | Small text/JSON where you want the whole body before processing. |
| `BodyHandlers.ofString(charset)` | `HttpResponse<String>` | Small text where the caller wants to specify an explicit charset. |
| `BodyHandlers.ofInputStream()` | `HttpResponse<InputStream>` | Need byte-level control, custom parser, or custom decoding. |
| `BodyHandlers.ofByteArray()` | `HttpResponse<byte[]>` | Small/medium binary payloads needing raw bytes in memory. |
| `BodyHandlers.ofFile(path)` | `HttpResponse<Path>` | Save body to a file; requires limits and file policies. |
| `BodyHandlers.discarding()` | `HttpResponse<Void>` | Body content is not needed. |

**Do not confuse `ofLines()` with `BodySubscribers.ofLines(Charset)`:**
- `BodyHandlers.ofLines()` is a **high-level factory**, selecting the charset from response headers.
- `BodySubscribers.ofLines(Charset)` is a **subscriber-level factory**, requiring the caller to supply a charset; use it inside a custom handler if genuinely needed.
- Unlike some other body handlers, `BodyHandlers.ofString(Charset)` **has** a charset overload, whereas `BodyHandlers.ofLines(Charset)` **does not exist** in Java 11.

If you need line-by-line processing with a `Flow.Subscriber` instead of `Stream`, the Java 11 API also includes `BodyHandlers.fromLineSubscriber(...)`. This option targets the subscriber model with corresponding backpressure/concurrency management and **does not need to replace `ofLines()` when the task is simply iterating line by line**.

## 13. Common mistakes with `ofLines` and fixes

| Mistake | Why it is wrong | How to do it properly |
| --- | --- | --- |
| Calling `response.body().forEach(...)` without closing the stream. | If stopping early or failing, HTTP resources may remain held. | Use `try (Stream<String> lines = response.body()) { ... }`. |
| Thinking `send(...ofLines())` means the whole body has downloaded. | The response may return before the body finishes arriving. | Traverse to EOF or close the stream if skipping. |
| Using `limit(5)` without closing. | Limiting elements does not release the resource. | Close the stream in `finally`/try-with-resources. |
| Calling `count()` and then `forEach` on the same stream. | A stream is single-use. | Count and process in a single pass, or issue another request if valid. |
| Storing the stream and using it after a method closed it. | The stream is no longer valid after `close()`. | Process inside the try scope or transfer ownership explicitly. |
| Assuming `ofLines` is always UTF-8. | Charset is chosen from Content-Type when supported. | Check headers and design consistent encoding. |
| Calling `BodyHandlers.ofLines(UTF_8)`. | That overload does not exist in Java 11. | Use `ofLines()` or a custom handler with `BodySubscribers.ofLines(Charset)`. |
| Thinking `\n` stays inside each line's `String`. | `ofLines` strips line-separator characters. | Use a byte source if you need to preserve exact newline characters. |
| Thinking HTTP 404 requires no stream closing. | The body handler may still provide a data source. | Close the stream even when discarding an error body. |
| Wrapping `send` in `catch(IOException)` and assuming all body errors are caught. | I/O errors during traversal may surface as `UncheckedIOException`. | Handle errors during terminal operations as well. |
| Thinking `limit(100)` protects against huge bodies. | A single line can be arbitrarily long from a business standpoint. | Cap bytes/line length with an appropriate parser. |
| Collecting all lines into `Collectors.toList()` unbounded. | Despite streaming, the entire result ends up in RAM. | Process line by line or collect with an explicit threshold. |
| Thinking HTTP 200 proves the entire NDJSON payload is valid. | Not all lines have been read/parsed and checked for errors yet. | Confirm completion only after EOF and schema validation. |
| Using `parallel()` casually on an HTTP stream. | I/O sources are sequential; parallel processing adds complexity and loses action ordering. | Process sequentially by default; use concurrency only by explicit design. |

## 14. Practical scenarios: line processing by task

### 14.1. Reading line-delimited logs over HTTP

Suppose an endpoint returns text logs with one record per line. You can process each record in a pipeline:

```java
HttpResponse<Stream<String>> response =
        client.send(request, HttpResponse.BodyHandlers.ofLines());
try (Stream<String> lines = response.body()) {
    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "Unexpected HTTP status: " + response.statusCode());
    }
    lines.filter(s -> !s.isBlank())
         .forEachOrdered(this::processRecord);
}
```

This is an **illustrative snippet inside a class**, where `processRecord(String)` is provided by the application. `String.isBlank()` was added in Java 11. Ensure proper imports and `send` exception handling. This technique is only appropriate when data guarantees **one record per line**, and does not apply directly to CSV with quoted fields containing newlines or standard multi-line pretty-printed JSON.

If the parser can throw errors, `try-with-resources` still closes the stream; the application must decide whether to roll back already-processed line results.

### 14.2. Taking the first two lines as a preview

```java
try (Stream<String> lines = response.body()) {
    lines.limit(2).forEachOrdered(System.out::println);
}
```

This yields a **preview**, not the complete body. Because it closes early, the connection may not be reused; accept that consequence when the business case intentionally wants only two lines.

### 14.3. Counting lines from an endpoint

```java
long total;
try (Stream<String> lines = response.body()) {
    total = lines.count();
}
```

`count()` completes only when the source ends. If the server streams continuously or very slowly, processing can wait a long time. For infinite streams, you must have a stopping condition and proper close/cancel mechanisms.

## 15. Self-check exercises and answers

**Question 1.** Does `BodyHandlers.ofLines()` return `BodyHandler<String>` or `BodyHandler<Stream<String>>`?

**Answer:** `BodyHandler<Stream<String>>`. `HttpResponse.body()` has type `Stream<String>` when called with that handler.

**Question 2.** When `client.send(request, BodyHandlers.ofLines())` returns a response, can you be sure all bytes have finished downloading?

**Answer:** No. The response may be ready as soon as headers are read, while the body is still arriving and will be read during stream traversal.

**Question 3.** When using `lines.limit(2).forEachOrdered(...)`, do you still need `lines.close()`?

**Answer:** Yes. `limit` stops early; wrap `lines` in `try-with-resources` to close the I/O source when finished.

**Question 4.** How many line elements does the body `"a\n\nb\n"` produce?

**Answer:** Three: `"a"`, `""`, `"b"`. A trailing newline does not automatically add a final empty element.

**Question 5.** Are the two characters `\r\n` in an HTTP body preserved inside each line's `String`?

**Answer:** No. They are line separators and are stripped from the returned line strings.

**Question 6.** A response has `Content-Type: text/plain; charset=ISO-8859-1`. Does `ofLines()` always decode as UTF-8?

**Answer:** No. It uses the charset determined from the response `Content-Type` per contract, falling back to UTF-8 when missing or unsupported.

**Question 7.** Can you call `BodyHandlers.ofLines(StandardCharsets.UTF_8)` in Java 11?

**Answer:** That overload does not exist. If you need to specify a charset explicitly, create a custom handler using `BodySubscribers.ofLines(Charset)`.

**Question 8.** Status is 404 and the app does not want to read the body; what should you do?

**Answer:** You must still **close the stream** if you chose `ofLines()`. If you know upfront you do not need any body, use `BodyHandlers.discarding()`.

**Question 9.** Why does `client.sendAsync(...ofLines()).join()` not necessarily mean the entire body has been processed?

**Answer:** The response future can complete early. You must traverse the stream to completion or wait on a future **that includes the body-consumption work**, such as `thenApply` in the example.

**Question 10.** After `lines.count()` finishes, can you immediately call `lines.forEach(...)`?

**Answer:** No. A stream is consumed in a single pass; a second terminal operation violates its lifecycle.

**Question 11.** Does `limit(100)` guarantee low memory usage if the server sends a single 2 GB line?

**Answer:** No. `limit` caps **the number of lines**, not **the length of each line or total bytes received**. You need a parser or byte stream with hard caps if the source is untrusted.

**Question 12.** After receiving status 200, the connection drops at line 50. Can the first 49 lines be treated as valid complete data?

**Answer:** No, unless the business case explicitly requests only partial data. Errors during traversal may be surfaced via a runtime exception like `UncheckedIOException`; close the stream and mark the transaction incomplete.

## 16. Conclusion and official references

- **`BodyHandlers.ofLines()` has been available since Java 11**, receiving an HTTP response body as a `Stream<String>` of decoded lines.
- With this handler, `HttpResponse` may arrive **before the body is completely received**. The `Stream` encapsulates subsequent data reading, not an already-loaded collection.
- The stream is **one-shot** and is an **I/O resource that must be closed**. Use `try-with-resources` around `response.body()`; `limit`/`findFirst` do not replace `close`.
- When stopping early, closing the stream may prevent HTTP connection reuse — which is acceptable in order to release resources.
- Lines are split following `BufferedReader.readLine()` rules for LF, CR, and CRLF; delimiters are excluded from the resulting `String`.
- Charset is selected from the response `Content-Type` following `ofString()` rules, falling back to UTF-8; there is no `BodyHandlers.ofLines(Charset)` overload in Java 11.
- **HTTP status 404/500 is not automatically an I/O error**; with `ofLines`, you must still close the stream even if ignoring the error body.
- With `sendAsync`, the response future may complete before body traversal; coordinate completion of the **stream-processing task**.
- Streaming reduces full-body buffering, yet **does not automatically cap single-line size or byte count**; design defensively for untrusted inputs.
- If you need raw unmodified bytes or hard byte-level limits, choose `ofInputStream()` or a custom subscriber/decoder instead of defaulting to `ofLines()`.

Official API documentation that still applies:
- [Java SE 11 — HttpResponse.BodyHandlers.ofLines()](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html#ofLines()).
- [Java SE 11 — HttpResponse.BodySubscribers.ofLines(Charset) and stream release rules](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html#ofLines(java.nio.charset.Charset)).
- [Java SE 11 — Stream<T> and close/one-shot](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/stream/Stream.html).
- [Java SE 11 — BufferedReader.readLine()](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/BufferedReader.html#readLine()).
- [Java SE 11 — HttpResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html).
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html).
