# Avoiding Unbounded Memory Accumulation (Body Streaming, Java 11+)

**Parent topic: Body streaming.** When making HTTP calls with `java.net.http.HttpClient`, a response body might be just a few bytes or reach gigabytes; sometimes its size is unknown beforehand, EOF has not arrived yet, or data streams continuously. If a program **accumulates the entire body** into a `String`, `byte[]`, `List`, or `ByteArrayOutputStream` without bounds, heap usage grows alongside input size, causing heavy GC, degraded availability, or `OutOfMemoryError`.

**Main idea:** process the body as a stream (*streaming*) and enforce **limits on bytes actually received/written**, along with time and resource bounds, instead of assuming payloads are always small. The APIs in this lesson have been available since Java 11 and remain supported in modern Java. All complete examples use JDK 11 or newer.

## 1. How does buffering the whole body differ from streaming?

Imagine the server returning 500 MB:

```text
HTTP server
   |
   |   500 MB response body
   v
HttpClient
   +-- BodyHandlers.ofByteArray() -> byte[] holding the entire body
   +-- BodyHandlers.ofString() ----> String holding all decoded text
   +-- BodyHandlers.ofInputStream() -> InputStream -> read chunks -> process
   +-- BodyHandlers.ofFile(path) ---> write to disk
   +-- BodyHandlers.ofLines() -----> Stream<String> -> process line by line
   +-- BodyHandlers.ofPublisher() -> Flow.Publisher<List<ByteBuffer>>
   +-- BodyHandlers.discarding() --> discard data if body is unneeded
```

With **accumulation**, the application must hold data proportional to body size. With **streaming**, the application consumes a small chunk and moves on to the next. If each chunk is written to a file, forwarded, or processed and discarded, memory allocated by your loop stays fixed in size.

However, streaming **does not automatically guarantee** constant total memory usage. Choosing `ofInputStream()` and then calling `readAllBytes()` still buffers everything into an array; choosing `ofLines()` and then `collect(toList())` still holds every line. You must inspect the **entire pipeline**, from HTTP handler, decoder, parser, cache, and queue through storage.

## 2. Choosing the right BodyHandler

| Handler | Java body type | Characteristics |
| --- | --- | --- |
| `ofString()` | `String` | Accumulates and decodes full body; convenient for **small, bounded** responses |
| `ofByteArray()` | `byte[]` | Accumulates all bytes on heap; avoid for unbounded sources |
| `ofInputStream()` | `InputStream` | Reads chunk by chunk, enforces byte limits, writes to file, or processes directly |
| `ofLines()` | `Stream<String>` | Reads line by line; a single overly long line can still consume significant memory |
| `ofFile(Path)` | `Path` | Writes body to disk, avoiding heap accumulation, yet **does not cap disk usage** |
| `ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Reactive streaming and backpressure; requires subscriber resource management |
| `discarding()` | `Void` | Reads and discards body when content is unneeded |

These built-in handlers **do not inspect HTTP status to decide whether to receive the body**. An HTTP 500 response still has a body, and `ofFile(path)` may write that error body straight to disk. If business logic accepts only 2xx, check the status and handle accordingly.

### Dangerous snippets when size is unknown upfront

```java
// May allocate memory proportional to the entire response size.
HttpResponse<byte[]> a = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

HttpResponse<String> b = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

This is **illustrative code** inside a method with `client`, `request`, imports, and checked-exception handling. It is fine when payload sizes are already bounded small, but should not be the default for an endpoint returning files or arbitrarily sized data.

Choosing a streaming handler is also insufficient if results still get accumulated:

```java
// Anti-pattern: reading the entire body into memory.
try (InputStream input = response.body()) {
    byte[] everything = input.readAllBytes();
}

// Anti-pattern: streaming source, yet the sink still grows unboundedly.
ByteArrayOutputStream memory = new ByteArrayOutputStream();
input.transferTo(memory);

// Anti-pattern: retaining every line of the response.
List<String> all = lineStream.collect(Collectors.toList());
```

These snippets are **not standalone programs**; `input`, `lineStream`, and `response` are illustrative variables. `readAllBytes()` and `transferTo()` exist in Java 11, yet using them on unbounded sources requires carefully considering size and target destinations.

## 3. `ofInputStream()`: headers arrived, body may still be arriving

`BodyHandlers.ofInputStream()` is usually the clearest choice when you want to manage read byte counts yourself.

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    // Read body in chunks and check limits.
}
```

This is an illustrative snippet. When `send(...)` returns `HttpResponse<InputStream>`, **response headers have been read, while the body may not be fully received yet**. Each `body.read(...)` call may wait for more network data. Do not confuse receiving status 200 with having downloaded and saved the full payload.

**Lifecycle is critical:**

- Read to EOF to consume all data, or call `InputStream.close()` when stopping early.
- Closing early can prevent the underlying HTTP connection from being reused, yet is necessary if the body is oversized or the response is invalid.
- Use `try-with-resources` so the stream closes even when exceptions are thrown.
- Never abandon `response.body()` after reading status/headers; connections and associated tasks may stay held.
- In Java 11, `HttpClient` does **not** have `AutoCloseable/close()` as in JDK 21+; never use `try (HttpClient client = ...)` when compiling with `--release 11`.

### Checking status without buffering error bodies

```java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException("HTTP status: " + response.statusCode());
    }
    // Read with limits and process/write onward.
}
```

This illustrative snippet requires importing `IOException` and HTTP classes. Because `body` is inside `try-with-resources`, even status 404/500 will not leave the stream open. If error content is needed for logging, read only a **small bounded excerpt**, never using `ofString()` on an uncontrolled error body.

## 4. `Content-Length` is only a hint, not a substitute for byte limits

Some responses include a `Content-Length` header. You can inspect it to **reject early** if the declared size exceeds a threshold:

```java
long maxBytes = 10L * 1024 * 1024;
OptionalLong declared = response.headers()
        .firstValueAsLong("Content-Length");

if (declared.isPresent() && declared.getAsLong() > maxBytes) {
    // Reject and close body in try-with-resources.
}
```

This is an illustrative snippet. Import `java.util.OptionalLong`; if the header string is not a valid `long`, `firstValueAsLong` can throw `NumberFormatException`.

**Why must you still count actual bytes?**

1. Not all responses have `Content-Length` (for instance, chunked transfer or other mechanisms may be used).
2. External headers must not be trusted as the ultimate resource policy; they may be missing, wrong, or fail to reflect post-processing expansion.
3. **Decompression** can expand output far beyond compressed input bytes. If decompressing, enforce byte limits both at reception and **after decompression**.
4. Never use `InputStream.available()` as total body size: it estimates bytes readable without blocking, not EOF or `Content-Length`.

A strict policy typically covers **max response bytes**, **max decompressed bytes**, record/line counts, structural depth, timeouts, disk quotas, and concurrent request counts.

## 5. Core algorithm: read with a fixed buffer, count bytes before writing

A streaming loop can use `byte[8192]`, track `long total`, and write each chunk onward. Checking `n > maxBytes - total` **before writing** prevents exceeding the threshold as well as integer overflow in `total + n`.

### Standalone example: `BoundedCopyDemo.java`

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public class BoundedCopyDemo {
    static final class LimitExceededException extends IOException {
        LimitExceededException() {
            super("Body exceeds configured byte limit");
        }
    }

    static long copyBounded(
            InputStream input, OutputStream output, long maxBytes)
            throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException("Negative limit");
        }

        byte[] block = new byte[8192];
        long count = 0;
        int n;

        while ((n = input.read(block)) != -1) {
            if (n > maxBytes - count) {
                throw new LimitExceededException();
            }
            output.write(block, 0, n);
            count += n;
        }
        return count;
    }

    public static void main(String[] args) throws IOException {
        byte[] fixture = new byte[10_000];

        try (InputStream input = new ByteArrayInputStream(fixture);
             OutputStream output = OutputStream.nullOutputStream()) {
            System.out.println("accepted: "
                    + copyBounded(input, output, 12_000));
        }

        boolean rejected = false;
        try (InputStream input = new ByteArrayInputStream(fixture);
             OutputStream output = OutputStream.nullOutputStream()) {
            copyBounded(input, output, 5_000);
        } catch (LimitExceededException expected) {
            rejected = true;
        }
        System.out.println("rejected: " + rejected);
    }
}
```

Compile and run with JDK 11+:

```bash
javac --release 11 -encoding UTF-8 BoundedCopyDemo.java
java BoundedCopyDemo
```

Stdout:

```text
accepted: 10000
rejected: true
```

**Analysis:** The `block` buffer is always 8192 bytes and does not grow with input. The 10,000-byte `fixture` array is **test data of known size**; in production, `input` is typically a response body. `OutputStream.nullOutputStream()` accepts and discards bytes, ideal for testing algorithms without keeping output.

When max is 5,000, a single `read(block)` can read 8192 bytes and detect the overflow; the method throws **before writing that block**. Thus it bounds **written bytes**, without claiming an exact bound on **bytes read from the source**. To stop reading after at most `max+1` bytes, bound each `read(buffer, 0, len)` call to the remaining allowance and then try reading one extra byte to distinguish EOF from excess input.

Even with limits, the destination may have received several valid chunks before hitting an oversized chunk. If partial/corrupted files are unacceptable, **write to a temporary file and promote it only upon completion**.

## 6. Real HTTP example: `InputStream` and a temp file with quota

The following example creates a JDK **loopback** HTTP server (`127.0.0.1`) returning **8 chunks × 2048 bytes = 16,384 bytes**. No Internet access needed.

The client sends two requests using the same `HttpClient`:

- First request has max 20,000 bytes: reads completely into a temp file and moves the temp file to the final destination on success.
- Second request has max 4,000 bytes: rejects upon exceeding the limit, **deletes the temp file**, and leaves the destination file from the first request untouched.

The temp-file writer uses the same `n > maxBytes - total` comparison. Stream `close()` is handled via `try-with-resources` in both cases.

### Standalone example: `StreamingHttpDownload.java`

```java
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Duration;
import java.util.Arrays;

public class StreamingHttpDownload {
    static final class TooLarge extends IOException {
        TooLarge() {
            super("Too many bytes");
        }
    }

    static long copyLimited(
            InputStream input, OutputStream output, long limit)
            throws IOException {
        if (limit < 0) {
            throw new IllegalArgumentException("Negative limit");
        }
        long total = 0;
        byte[] buffer = new byte[4096];
        int n;

        while ((n = input.read(buffer)) != -1) {
            if (n > limit - total) {
                throw new TooLarge();
            }
            output.write(buffer, 0, n);
            total += n;
        }
        return total;
    }

    static long save(InputStream input, Path destination, long limit)
            throws IOException {
        Path temp = Files.createTempFile(
                destination.getParent(), "download-", ".part");
        boolean moved = false;

        try {
            long count;
            try (OutputStream output = Files.newOutputStream(temp)) {
                count = copyLimited(input, output, limit);
            }
            Files.move(temp, destination,
                    StandardCopyOption.REPLACE_EXISTING);
            moved = true;
            return count;
        } finally {
            if (!moved) {
                Files.deleteIfExists(temp);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/download", exchange -> {
            byte[] chunk = new byte[2048];
            Arrays.fill(chunk, (byte) 'x');
            exchange.sendResponseHeaders(200, 8L * chunk.length);

            try (OutputStream out = exchange.getResponseBody()) {
                for (int i = 0; i < 8; i++) {
                    out.write(chunk);
                }
            } catch (IOException ignored) {
                // Client may close early when exceeding quota.
            }
        });

        Path dir = Files.createTempDirectory("stream-lesson-");
        Path destination = dir.resolve("result.bin");
        server.start();

        try {
            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/download");

            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            HttpResponse<InputStream> first = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());
            try (InputStream body = first.body()) {
                if (first.statusCode() != 200) {
                    throw new IOException("Unexpected status");
                }
                System.out.println("saved: "
                        + save(body, destination, 20_000));
            }

            HttpResponse<InputStream> second = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());
            try (InputStream body = second.body()) {
                if (second.statusCode() != 200) {
                    throw new IOException("Unexpected status");
                }
                try {
                    save(body, destination, 4_000);
                    throw new AssertionError("Expected quota failure");
                } catch (TooLarge expected) {
                    System.out.println("rejected: quota");
                }
            }

            System.out.println("previous file intact: "
                    + (Files.size(destination) == 16_384));
        } finally {
            try {
                Files.deleteIfExists(destination);
                Files.deleteIfExists(dir);
            } finally {
                server.stop(0);
            }
        }
    }
}
```

Compile/run with the test server module:

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 StreamingHttpDownload.java
java --add-modules jdk.httpserver StreamingHttpDownload
```

Stdout when the loopback server operates normally:

```text
saved: 16384
rejected: quota
previous file intact: true
```

**Why is the valid file preserved?** The target file is replaced **only after reading the full body within the limit**. If `copyLimited` throws `TooLarge`, `Files.move` does not run and the temp file is deleted in `finally`. The response `InputStream` is closed as well.

**Do not confuse with atomic commit:** `Files.move(temp,destination,REPLACE_EXISTING)` does not guarantee atomic file replacement on every filesystem. If atomicity is needed, consider `StandardCopyOption.ATOMIC_MOVE` and handle `AtomicMoveNotSupportedException` per project policy.

**About the environment:** The example uses a loopback socket opened by the program itself; if a sandbox blocks sockets, failure comes from the environment rather than `BodyHandler`. Production scenarios also require total disk quotas, handling untrusted URIs/redirects, path-traversal protection outside allowed directories, checksums, and download monitoring.

## 7. `ofFile()` avoids heap accumulation but can fill the disk

`BodyHandlers.ofFile(target)` writes the body to a `Path`. When `send(...)` returns `HttpResponse<Path>`, the body has finished writing to the file. This is a simple way to avoid creating a large `byte[]`, however:

1. There is no built-in application byte limit; the server could send more data than disk capacity.
2. The built-in handler does not distinguish status 200 from 404/500 before receiving the body.
3. On mid-stream I/O failures, you may have to clean up incomplete files.
4. Choose paths from trusted sources; never concatenate untrusted server/user filenames unchecked.

API pattern (illustrative snippet):

```java
HttpResponse<Path> result = client.send(
        request, HttpResponse.BodyHandlers.ofFile(target));

if (result.statusCode() != 200) {
    // target may already contain an error body. Handle per policy.
}
```

If the requirement is **never write more than N bytes** and only publish valid files, `ofInputStream` + counter + temp file as shown earlier offers tighter control. For complex policies, write a custom `BodyHandler/BodySubscriber`: `BodyHandler` can inspect status/headers before selecting a subscriber.

## 8. `ofLines()` also carries risk if a single line is huge

`BodyHandlers.ofLines()` returns `HttpResponse<Stream<String>>`. It is suited for consuming **text lines sequentially**, such as line-oriented data, without creating a list holding every line.

```java
HttpResponse<Stream<String>> response = client.send(
        request, HttpResponse.BodyHandlers.ofLines());

try (Stream<String> lines = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException("Unexpected HTTP status");
    }
    lines.forEach(line -> {
        // Process one line without collecting into a list.
    });
}
```

This illustrative snippet requires importing `java.util.stream.Stream` and related classes. `Stream<String>` must be consumed completely or closed when stopping early, just like an `InputStream` body.

**Trap:** the API returns a `String` per line. If the server sends a single line with no line breaks spanning hundreds of MB, **allocating a `String` for that one line** alone can consume huge memory even without collecting the whole stream. Checking `line.length()` after obtaining the `String` can be **too late**.

If you need to cap **line/token length**, count bytes/characters while parsing with a fixed buffer or pick a parser with record-size caps instead of relying solely on `ofLines()`.

## 9. `ofPublisher()` and backpressure

`BodyHandlers.ofPublisher()` returns `Flow.Publisher<List<ByteBuffer>>`. The publisher emits **batches** containing lists of `ByteBuffer`s. The subscriber implements the `Flow` protocol and actively requests more data using `Flow.Subscription.request(n)`.

- `request(1)` asks for **one batch**, not strictly one byte.
- A response body publisher serves **one subscriber**; never use it to re-read a body multiple times.
- The subscriber must process `ByteBuffer`s in order; do not accumulate batches unboundedly in lists/queues.
- Sum `buffer.remaining()` to enforce a cap on **actual processed bytes**, checking before adding to prevent overflow.
- When exceeding the limit or stopping, call `cancel()` on the subscription; stopping early may affect connection reuse.
- Backpressure does **not** protect against a consumer buffering every byte itself or using an unbounded queue; design queues, quotas, and error policies explicitly.

Illustrative snippet (not a standalone program):

```java
HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
        client.send(request, HttpResponse.BodyHandlers.ofPublisher());

Flow.Publisher<List<ByteBuffer>> publisher = response.body();
// Subscribe once; manage request(n), byte limit, and cancel().
```

If a reactive pipeline is unnecessary, `ofInputStream` with a chunked read loop is usually easier to test. `BodyHandlers.ofByteArrayConsumer(...)` can also push byte arrays to a consumer, yet Java 11 docs warn that its subscriber **is not flow-controlled**; slow consumers require special care.

## 10. Timeouts, decompression, concurrency, and other limits

A byte limit is only one layer of defense:

- **Timeouts:** set `HttpRequest.Builder.timeout(Duration)`, connect timeouts, and policies for slow tasks. Having `send(ofInputStream())` return headers does not mean every subsequent body-read/downstream step is bounded by that same timeout. Add read/idle timeouts or a watchdog as needed.
- **Decompression:** if the application layer decompresses gzip or decodes formats with high expansion ratios, enforce limits on both **pre-** and **post-decompression** bytes. A tiny compressed body can expand into massive data.
- **JSON/XML/CSV:** parsers can accumulate object trees, huge strings, or millions of records. Use streaming parsers and cap depth, field counts, token lengths, and record counts.
- **Total concurrency:** 1000 requests × 8 KiB buffers already use much more than 1 request; plus sockets, executors, parsers, file descriptors, and queues. Cap active requests, per-tenant quotas, and backpressure.
- **Failed files and records:** write to temp files; on failure clean up partial files instead of leaving them around. Never log raw error bodies just for debugging.
- **Security:** response data is untrusted input. Never use server-supplied filenames/paths without normalization and access restrictions; avoid logging tokens, cookies, or sensitive payloads.
- **Connections:** closing bodies early may prevent HTTP connection reuse. That is no reason to keep downloading an unbounded body; prioritize resource limits.

### Distinguishing timeouts from byte limits

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(20))
        .GET()
        .build();
```

This is an illustrative snippet. Timeout bounds **time** per the request contract; byte limits bound the **volume** the program processes. Both are needed, plus policies for stalled reads or non-terminating sources.

## 11. Common mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Using `ofString()/ofByteArray()` for size-uncontrolled responses | Heap grows with payload | Stream and cap bytes |
| Choosing `ofInputStream()` then calling `readAllBytes()` | Still buffers everything | Read in fixed-size chunks |
| `transferTo(new ByteArrayOutputStream())` | Output destination grows without bound | Write to file with quota or process directly |
| Checking only `Content-Length` | Unprotected when header is missing or wrong | Count actual bytes |
| Using `ofFile()` without quota | Fills disk | Enforce size cap and clean up partials |
| Saving body to file even on 500 | File holds an error page | Check status / choose `BodyHandler` |
| Not closing `InputStream` when stopping early | Retains connection resources | try-with-resources and cancel |
| Using `ofLines()` on unbounded lines | A single `String` can still be huge | Cap line length during parsing |
| Subscriber requesting unbounded data and buffering | OOM despite using Flow API | Backpressure and quotas |
| Collecting results into a `List`/cache | Streaming loses effectiveness | Process item by item and discard |
| No concurrency cap | Total buffers/sockets/tasks grow too large | Admission control, timeouts, quotas |

## 12. Regression test suite for byte limits

You do not need gigabyte payloads in unit tests. Small boundary cases matching the contract suffice: empty, exact limit, one byte over, one block over, and negative limit. The pure Java test below throws `AssertionError` on failure and does not depend on the `-ea` JVM flag for `assert` statements.

### `StreamingLimitRegression.java`

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public class StreamingLimitRegression {
    private static int checks = 0;

    static void check(String name, boolean ok) {
        checks++;
        if (!ok) {
            throw new AssertionError(name);
        }
    }

    static final class TooLarge extends IOException {
        TooLarge() {
            super("Limit exceeded");
        }
    }

    static long copy(InputStream input, OutputStream output, long limit)
            throws IOException {
        if (limit < 0) {
            throw new IllegalArgumentException("Negative limit");
        }
        byte[] buffer = new byte[4096];
        long total = 0;
        int count;

        while ((count = input.read(buffer)) != -1) {
            if (count > limit - total) {
                throw new TooLarge();
            }
            output.write(buffer, 0, count);
            total += count;
        }
        return total;
    }

    public static void main(String[] args) throws IOException {
        try (InputStream in = new ByteArrayInputStream(new byte[0]);
             OutputStream out = OutputStream.nullOutputStream()) {
            check("empty", copy(in, out, 0) == 0);
        }

        try (InputStream in = new ByteArrayInputStream(new byte[4096]);
             OutputStream out = OutputStream.nullOutputStream()) {
            check("exact", copy(in, out, 4096) == 4096);
        }

        boolean oneExtra = false;
        try (InputStream in = new ByteArrayInputStream(new byte[4097]);
             OutputStream out = OutputStream.nullOutputStream()) {
            copy(in, out, 4096);
        } catch (TooLarge expected) {
            oneExtra = true;
        }
        check("one extra byte", oneExtra);

        boolean smallerLimit = false;
        try (InputStream in = new ByteArrayInputStream(new byte[10_000]);
             OutputStream out = OutputStream.nullOutputStream()) {
            copy(in, out, 5_000);
        } catch (TooLarge expected) {
            smallerLimit = true;
        }
        check("small limit", smallerLimit);

        boolean negative = false;
        try (InputStream in = new ByteArrayInputStream(new byte[1]);
             OutputStream out = OutputStream.nullOutputStream()) {
            copy(in, out, -1);
        } catch (IllegalArgumentException expected) {
            negative = true;
        }
        check("negative limit", negative);

        System.out.println("PASS: " + checks + " checks");
    }
}
```

```bash
javac --release 11 -encoding UTF-8 StreamingLimitRegression.java
java StreamingLimitRegression
```

```text
PASS: 5 checks
```

There are five independent test cases covering both acceptance and rejection. A `ByteArrayInputStream` unit test **cannot** replace integration tests for HTTP status codes, mid-stream socket closures, timeouts, and file I/O errors; those behaviors require dedicated fixtures.

### Integration test checklist to add

- Server omits `Content-Length`; client still enforces the byte limit.
- Server declares a small size yet sends more, or the response never ends; application does not save beyond quota.
- HTTP 400/500 with a large body; does not buffer error bodies unboundedly.
- Connection drops mid-stream; temp file is deleted and download is not reported successful.
- Close/cancel before EOF; resources are not held indefinitely.
- Multiple concurrent downloads; global and target-resource quotas apply.
- Huge single line, large JSON token, or highly expanding compressed payload; parser/decompression limits take effect.

## 13. Reinforcement questions

**A.** Does `BodyHandlers.ofInputStream()` automatically guarantee the application never buffers the entire body?

**B.** If the server sends `Content-Length: 1000`, can you skip counting actually read bytes?

**C.** When `send(request, ofInputStream())` returns a 200 response, can you assume the file finished downloading?

**D.** Why can `BodyHandlers.ofFile(path)` still cause resource failures?

**E.** If `ofLines()` is used on a 200 MB single line, does `line.length() > 1000` protect memory before the `String` is allocated?

**F.** When exceeding quota after several written chunks, how do you avoid publishing an incomplete file as valid?

**G.** Does `Flow.Subscription.request(1)` correspond to one byte or one batch?

**Answers:** A. No: calling `readAllBytes()` or collecting results into a list/array still poses risk. B. No: count actual bytes; `Content-Length` is supporting metadata. C. No: only headers may have arrived; read completely and verify. D. Because it can write a massive file and fill the disk. E. No: the huge line `String` may already be allocated before the check runs. F. Write to a temp file, move/commit only after reading to completion within quota, and delete on failure. G. One **batch** containing one or more `ByteBuffer`s.

## Official documentation sources

- [Java SE 11 — HttpResponse.BodyHandlers: ofInputStream, ofLines, ofFile, ofPublisher, ofByteArray, ofString](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html).
- [Java SE 11 — HttpResponse.BodySubscribers: stream lifecycle and streaming data](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html).
- [Java SE 11 — HttpResponse.BodySubscriber and Flow API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscriber.html).
- [Java SE 11 — HttpResponse.BodyHandler: selecting subscribers from status/headers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandler.html).
- [Java SE 11 — InputStream: read, readAllBytes, transferTo, close](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/InputStream.html).
- [Java SE 21 — HttpClient: added lifecycle management methods](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html).
