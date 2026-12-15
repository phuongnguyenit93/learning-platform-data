# Choosing the Right BodyHandler for Text, Files, and Streaming Data

When sending a request with `java.net.http.HttpClient`, you must choose a `BodyHandler<T>` to decide how the response body is received. This choice directly determines the type of `HttpResponse<T>`, when the response is returned, memory usage, and how resources are released.

For small responses such as JSON or error messages, reading into a `String` is usually most convenient. For binary content or large files, writing directly to a file or reading as a stream avoids holding the entire payload in heap memory. For line-delimited data or byte streams requiring continuous processing, use streaming handlers to consume data as it arrives.

## 1. What Do BodyHandler and BodySubscriber Do?

`BodyHandler<T>` receives the initial response metadata—consisting of status and headers—and selects a `BodySubscriber<T>`. The subscriber receives chunks of data as `ByteBuffer`s in order and converts them into the type `T` needed by the program. The utility classes `HttpResponse.BodyHandlers` and `HttpResponse.BodySubscribers` provide built-in implementations for common cases.

The type `T` determines how `response.body()` is used:

- `String`, `byte[]`, or `Path`: the body is accumulated or completely written before the response completes.
- `InputStream`, `Stream<String>`, or `Flow.Publisher`: the response may be returned as soon as headers are received; the program continues consuming the body afterward.

Built-in handlers such as `ofString()` and `ofFile()` do not check HTTP status codes automatically. If the server returns `404` or `500`, the error body is still processed by the chosen handler. When different behavior is needed based on status or headers, write a custom `BodyHandler` using a lambda that accepts `ResponseInfo`.

## 2. Choosing a Handler by Data Type

| Response Type | Recommended Handler | Characteristics and Notes |
|---|---|---|
| JSON, XML, small text | `BodyHandlers.ofString()` | Easy to parse; holds the entire body in memory |
| Text requiring an explicit charset | `BodyHandlers.ofString(charset)` | Explicitly selects the character encoding |
| Small binary file | `BodyHandlers.ofByteArray()` | Convenient byte handling; memory grows with body size |
| Download directly to a file | `BodyHandlers.ofFile(path)` | Writes body to file without buffering the entire file in heap |
| File with server-provided name | `BodyHandlers.ofFileDownload(directory)` | Extracts filename from `Content-Disposition`; treat the filename as untrusted input |
| Line-oriented text data | `BodyHandlers.ofLines()` | Reads line by line; must close the `Stream` |
| Data requiring byte-chunk processing | `BodyHandlers.ofInputStream()` | Reads incrementally via `InputStream`; must close the stream |
| Byte stream using the Flow API | `BodyHandlers.ofPublisher()` | Provides backpressure; may be subscribed to only once and must be consumed or canceled |
| Body not needed | `BodyHandlers.discarding()` | Discards body while still receiving status and headers |

Do not use `ofString()` or `ofByteArray()` for large files simply because the call is shorter. Both handlers must retain the entire content before returning the body; a large response can inflate the heap or cause an `OutOfMemoryError`.

## 3. Receiving Text and JSON

### 3.1. Using the Response Charset

`BodyHandlers.ofString()` reads the charset from the `Content-Type` header. If the header omits a charset or specifies an unsupported one, the handler falls back to UTF-8. If the API protocol explicitly mandates UTF-8, you can declare it explicitly so the code reflects the contract:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

HttpClient client = HttpClient.newHttpClient();
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.test/v1/products"))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

if (response.statusCode() < 200 || response.statusCode() >= 300) {
    throw new java.io.IOException("HTTP status: " + response.statusCode());
}

String json = response.body();
```

Specify an explicit charset only when it matches the endpoint's protocol. If the server returns text in a different charset, forcing UTF-8 will corrupt the content. For JSON exchanged between systems, UTF-8 is the standard interoperable choice and should be stated clearly in the API contract.

### 3.2. Limiting Response Size

An expected small text response can turn into a very large response due to server bugs, malformed data, or endpoint abuse. Since JDK 25, `BodyHandlers.limiting(downstreamHandler, capacity)` bounds the number of body bytes forwarded to the downstream handler. If the byte count exceeds the limit, body processing terminates with an `IOException`.

```java
long maxJsonBytes = 2L * 1024 * 1024;

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.limiting(
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8),
                maxJsonBytes));

if (response.statusCode() < 200 || response.statusCode() >= 300) {
    throw new java.io.IOException("HTTP status: " + response.statusCode());
}
```

This limit applies to the actual body bytes received, even when the server omits `Content-Length` or sends an unreliable header value. You can also check `Content-Length` to fail fast, but do not rely solely on that header. `limiting` is a standard API since JDK 25, available in JDK 26 without preview flags.

### 3.3. Reading Text Line by Line

When processing logs, NDJSON, or a long line-delimited text response, `ofLines()` returns a `Stream<String>`. The response may return before the entire body arrives, allowing the program to read lines incrementally rather than allocating one huge `String`.

```java
import java.util.stream.Stream;

HttpResponse<Stream<String>> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofLines());

try (Stream<String> lines = response.body()) {
    if (response.statusCode() < 200 || response.statusCode() >= 300) {
        throw new java.io.IOException("HTTP status: " + response.statusCode());
    }

    lines.filter(line -> !line.isBlank())
            .forEach(System.out::println);
}
```

`ofLines()` determines the charset using the same rules as `ofString()` and splits lines similarly to `BufferedReader.readLine()`. You must read the stream to completion or close it. Stopping early without closing can leave the request and connection resources unreleased and prevent connection reuse.

## 4. Writing the Response Directly to a File

### 4.1. Using ofFile for Binary or Large Files

`BodyHandlers.ofFile(path)` writes the body to a file and returns `HttpResponse<Path>`. The default call is equivalent to `ofFile(path, CREATE, WRITE)`. When overwriting an existing file and needing to remove trailing bytes left over from the older file, explicitly pass `TRUNCATE_EXISTING`:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

Path target = Path.of("downloads", "manual.pdf");
Files.createDirectories(target.getParent());
Path temporaryFile = Files.createTempFile(target.getParent(), "manual-", ".part");

try {
    HttpResponse<Path> response = client.send(
            request,
            HttpResponse.BodyHandlers.limiting(
                    HttpResponse.BodyHandlers.ofFile(
                            temporaryFile,
                            StandardOpenOption.CREATE,
                            StandardOpenOption.WRITE,
                            StandardOpenOption.TRUNCATE_EXISTING),
                    50L * 1024 * 1024));

    if (response.statusCode() < 200 || response.statusCode() >= 300) {
        throw new java.io.IOException("Download failed: HTTP " + response.statusCode());
    }

    try {
        Files.move(response.body(), target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (AtomicMoveNotSupportedException ex) {
        Files.move(response.body(), target, StandardCopyOption.REPLACE_EXISTING);
    }
} finally {
    Files.deleteIfExists(temporaryFile);
}
```

This example caps the downloaded file at 50 MiB. Exceeding the limit causes the handler to throw `IOException`. The body is written to a temporary file; only after the response finishes with a valid status does the program move the temporary file to the target path. If the filesystem supports atomic moves, readers will never observe a partially written target file. The `finally` block deletes the temporary file on error.

Note: because this example uses `ofFile` directly, an HTTP error body may also be written to the file before the code checks the status. If you want to discard error response bodies and open a file only on a successful status, select the `BodySubscriber` based on `ResponseInfo` as shown next.

### 4.2. Selecting a Subscriber by Status Before Writing a File

`BodyHandler` is invoked after receiving the status and headers, before body processing begins. You can return a file-writing subscriber on a success status or a discarding subscriber when the server returns an error. This approach also lets you apply a byte limit directly on the subscriber:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.net.http.HttpResponse;

Path target = Path.of("downloads", "report.bin");
Files.createDirectories(target.getParent());

HttpResponse<Path> response = client.send(request, info -> {
    if (info.statusCode() >= 200 && info.statusCode() < 300) {
        return HttpResponse.BodySubscribers.limiting(
                HttpResponse.BodySubscribers.ofFile(
                        target,
                        StandardOpenOption.CREATE,
                        StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING),
                100L * 1024 * 1024);
    }

    // Still receives status and headers, while discarding the error body.
    return HttpResponse.BodySubscribers.replacing(target);
});

if (response.statusCode() < 200 || response.statusCode() >= 300) {
    throw new IOException("Download failed: HTTP " + response.statusCode());
}
```

This example focuses on subscriber selection. When replacing important files, write to a temporary file and move it after a successful download instead of writing directly to the target file. If the server sends `Content-Length`, you can inspect it upfront to reject oversized files; `limiting` remains the primary safeguard because it counts the actual bytes delivered to the subscriber.

### 4.3. Using Filenames from Content-Disposition

`BodyHandlers.ofFileDownload(directory)` saves the response in the specified directory using the filename from the `Content-Disposition` header. The header must declare type `attachment` and a `filename` parameter. The API takes only the final path component if the filename contains multiple path segments, yet the filename is still server-controlled.

Use this handler only when the application accepts server-suggested names. Verify the destination directory, write permissions, file type, and overwrite policy; if you need a fixed filename or custom naming rules, use `ofFile(path)` with an application-controlled path. Never concatenate a filename from a response into an arbitrary path without validation.

## 5. Processing Streaming Data

### 5.1. ofInputStream for Byte-Chunk Processing

`BodyHandlers.ofInputStream()` returns `HttpResponse<InputStream>` as soon as headers are received. The body is then read as the program calls `read()`. This is useful when passing data chunk by chunk to a decoder, parser, file writer, or another processing pipeline.

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

HttpResponse<InputStream> response = client.send(
        request,
        HttpResponse.BodyHandlers.limiting(
                HttpResponse.BodyHandlers.ofInputStream(),
                100L * 1024 * 1024));

if (response.statusCode() < 200 || response.statusCode() >= 300) {
    try (InputStream errorBody = response.body()) {
        errorBody.transferTo(OutputStream.nullOutputStream());
    }
    throw new java.io.IOException("HTTP status: " + response.statusCode());
}

Path target = Path.of("downloads", "streamed-data.bin");
Files.createDirectories(target.getParent());

try (InputStream body = response.body();
     OutputStream output = Files.newOutputStream(
             target,
             StandardOpenOption.CREATE,
             StandardOpenOption.WRITE,
             StandardOpenOption.TRUNCATE_EXISTING)) {
    byte[] buffer = new byte[16 * 1024];
    int count;
    while ((count = body.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
}
```

The loop keeps only a small buffer in memory. Replace `output.write(...)` with appropriate chunk processing if the data needs to be decoded or parsed inline. Always close the `InputStream`, even when handling errors or stopping early. Closing the stream before reaching EOF may cause the underlying connection to be closed instead of reused.

### 5.2. ofPublisher for Flow API and Backpressure

When integrating with a reactive pipeline or needing explicit control over how many chunks are requested, `BodyHandlers.ofPublisher()` returns a `Flow.Publisher<List<ByteBuffer>>`:

```java
import java.nio.ByteBuffer;
import java.util.List;
import java.util.concurrent.Flow;

HttpResponse<Flow.Publisher<List<ByteBuffer>>> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofPublisher());

if (response.statusCode() < 200 || response.statusCode() >= 300) {
    throw new java.io.IOException("HTTP status: " + response.statusCode());
}

Flow.Publisher<List<ByteBuffer>> publisher = response.body();
publisher.subscribe(mySubscriber);
```

`mySubscriber` is an application-implemented `Flow.Subscriber<List<ByteBuffer>>`. The subscriber receives a `Subscription` in `onSubscribe`, calls `request(n)` when ready to process more data, handles each buffer list in `onNext`, and finishes in `onComplete` or handles errors in `onError`. The `request(n)` mechanism provides backpressure: the consumer regulates how much data the publisher delivers next.

The publisher returned by `ofPublisher()` can be subscribed to only once. You must subscribe and request data until completion, or call `cancel()` if unable to continue. Otherwise, the request may remain open and client resources will not be released. If you only need sequential byte reading, `ofInputStream()` is usually simpler.

### 5.3. Forwarding Line-Delimited Text to a Flow Subscriber

If the source is line-delimited text, you can use `BodyHandlers.fromLineSubscriber(subscriber)` to adapt the body into line strings. This handler fits log analyzers or NDJSON processors that already implement `Flow.Subscriber<String>`. With the overload taking a `finisher`, the finisher function's return value becomes `response.body()` after the subscriber completes.

Do not use `BodyHandlers.ofByteArrayConsumer()` for slow consumers or when backpressure is needed: this API is not flow-controlled, so the consumer must keep up with the incoming data rate. For asynchronous processing requiring rate control, choose `ofPublisher()` or implement a custom demand-controlled `BodySubscriber`.

## 6. Creating a Custom BodyHandler

A custom `BodyHandler` is useful when combining multiple conditions: status code, content type, content length, or size limits. The example below reads a JSON response into a `String` on success; for error responses, the body is discarded. Both branches enforce a byte limit:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.net.http.HttpResponse;
import java.util.Locale;

long maxBodyBytes = 2L * 1024 * 1024;

HttpResponse<String> response = client.send(request, info -> {
    String contentType = info.headers()
            .firstValue("Content-Type")
            .orElse("");
    String mediaType = contentType.split(";", 2)[0]
            .trim()
            .toLowerCase(Locale.ROOT);

    boolean success = info.statusCode() >= 200 && info.statusCode() < 300;
    boolean json = mediaType.equals("application/json") || mediaType.endsWith("+json");

    if (success && json) {
        return HttpResponse.BodySubscribers.limiting(
                HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8),
                maxBodyBytes);
    }

    return HttpResponse.BodySubscribers.limiting(
            HttpResponse.BodySubscribers.replacing(""),
            maxBodyBytes);
});

if (response.statusCode() < 200 || response.statusCode() >= 300) {
    throw new IOException("HTTP status: " + response.statusCode());
}
if (response.body().isEmpty()) {
    throw new IOException("Expected a JSON response");
}
```

In production systems, `Content-Type` inspection should account for parameters such as `charset` and `+json` suffix media types if the API allows them. This snippet illustrates subscriber selection; JSON parsing still requires a JSON library and dedicated error handling. If a valid endpoint may return an empty JSON body, distinguish that case from a discarded body using a dedicated result type or state rather than checking `isEmpty()`.

## 7. Common Mistakes and How to Avoid Them

- **Reading large files with `ofByteArray()` or `ofString()`.** Use `ofFile()`, `ofInputStream()`, or `ofPublisher()` to bound memory usage.
- **Forgetting to close streams.** Close `InputStream` or `Stream<String>` with try-with-resources; for publishers, consume to completion or cancel the subscription.
- **Assuming handlers automatically validate status codes.** Built-in handlers accept bodies for all statuses. Check `statusCode()` or select the subscriber dynamically from `ResponseInfo`.
- **Overwriting files without `TRUNCATE_EXISTING`.** A shorter new file may leave trailing data from the old file. Explicitly pass `CREATE`, `WRITE`, and `TRUNCATE_EXISTING` when replacing content.
- **Leaving bodies unbounded.** Use `BodyHandlers.limiting()` for text, streams, or files with a known maximum size.
- **Trusting server filenames.** `Content-Disposition` is external data; validate filenames and target directories.
- **Processing chunks too slowly or retaining too many chunks.** With the Flow API, call `request(n)` only when the consumer is ready; avoid holding unnecessary buffers.
- **Creating a new `HttpClient` per request.** Reuse a single client to benefit from its configuration and connection pool.

## 8. Quick Selection Rules for Java 26

| Scenario | Recommended Choice |
|---|---|
| REST API returning small JSON | `ofString(UTF_8)` combined with size limiting and status checks |
| Potentially large JSON or text requiring line-by-line parsing | `ofLines()` and closing the stream |
| Large file downloads | `ofFile()` or `ofInputStream()` with byte limiting; use a temporary file to protect the target file |
| Passing bytes to a parser or reactive pipeline | `ofPublisher()` and `Flow.Subscriber` with backpressure |
| Response content not needed | `discarding()` |
| Choosing read strategy by status/headers | Custom `BodyHandler` receiving `ResponseInfo` |

`HttpClient`, `BodyHandler`, and `BodySubscriber` have been standard APIs since JDK 11; specific handlers were added across subsequent JDK releases. `BodyHandlers.limiting()` and `BodySubscribers.limiting()` are standard APIs since JDK 25. On JDK 26, the APIs introduced in this guide require neither `--enable-preview` nor incubator modules. Choosing a handler suited to body size and consumption style keeps application memory bounded and releases connections properly.

## References

- [Java SE 26 API: HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [Java SE 26 API: HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html)
- [Java SE 26 API: HttpResponse.BodyHandler](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandler.html)
- [Java SE 26 API: HttpResponse.BodySubscriber](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscriber.html)
- [Java SE 26 API: HttpClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html)
- [JEP 321: HTTP Client (Standard)](https://openjdk.org/jeps/321)
