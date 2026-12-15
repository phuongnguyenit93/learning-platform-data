# Java 11+ — HTTP Request Body: Known vs. Unknown Content Length

## 1. The Problem: Why Does the HTTP Client Need to Know Request Body Length?

When sending an HTTP request with a **body** (such as POST/PUT), Java's `HttpClient` in module `java.net.http` obtains content bytes from an **`HttpRequest.BodyPublisher`**. A publisher does not necessarily hold the entire content upfront: it can encode a `String` into bytes, emit bytes from an array, read a file, read an `InputStream`, or wrap a `Flow.Publisher<ByteBuffer>` stream.

Request body length is defined as the **total number of bytes** to send—not Java character count, line count, collection element count, or object memory footprint. There are two cases:

- **Known length:** the exact byte count can be determined before starting to emit the body, such as a fixed-size byte array.
- **Unknown length:** data may be generated or read incrementally, and the exact total bytes cannot be known until the stream finishes.

This part of the Java 11 `HttpClient` still applies on modern Java versions. Do not replace it with legacy APIs or manually inject headers to "guess" the length.

## 2. Core Contract of `BodyPublisher.contentLength()`

`HttpRequest.BodyPublisher` extends `Flow.Publisher<ByteBuffer>` and provides:

```java
long contentLength();
```

Per the Java API:

| `contentLength()` value | Meaning |
| --- | --- |
| `> 0` | Exact length, equal to the **number of body bytes the publisher expects to emit**. |
| `== 0` | No body bytes to send. The HTTP client may not even subscribe to a 0-length publisher. |
| `< 0` | Length is **unknown beforehand**. Standard JDK publishers typically return `-1` for this case. |

**`-1` does not mean "send minus one byte", "error body", "EOF", or "empty body"**. It is solely metadata stating that the byte count has not been determined. A body with unknown length can perfectly well emit **0 bytes**, 14 bytes, or many bytes and finish successfully.

Additionally:

- `contentLength()` may be called by `HttpClient` **before** subscribing and **multiple times**; the same publisher must return **an invariant value** across calls.
- The emitted `ByteBuffer`s are what constitute the actual data. The content length value **does not** replace emitting bytes and completing the `Flow.Publisher`.
- When a request must be re-sent, `HttpClient` can create a **new subscription**; the publisher must be able to supply the same body per contract.
- This metadata describes the **request body**. It is **not** `HttpResponse`, `BodyHandler`, response size, or total HTTP request size including headers and framing.

`HttpRequest.Builder.POST(...)` accepts a `BodyPublisher`, and `HttpRequest.bodyPublisher()` returns `Optional<BodyPublisher>` to inspect metadata of a built request.

## 3. Factories with Known Length

Factories in `HttpRequest.BodyPublishers` commonly used when the byte count is predetermined:

### 3.1. Strings: `ofString`

```java
HttpRequest.BodyPublisher body = HttpRequest.BodyPublishers.ofString("HELLO");
System.out.println(body.contentLength()); // 5 UTF-8 bytes
```

`ofString(String)` encodes the string using **UTF-8**. To use another charset, call `ofString(String, Charset)` explicitly. `contentLength()` is the size **after encoding**, not `String.length()`.

Vietnamese/emoji example:

```java
String text = "Xin ch\u00E0o \uD83C\uDF0D"; // "Xin chào 🌍"
int utf16Units = text.length();  // 11 UTF-16 units
int utf8Bytes = text.getBytes(StandardCharsets.UTF_8).length; // 14 bytes
```

Java `String.length()` counts UTF-16 units; accented letters and emojis can require multiple bytes in UTF-8. Therefore, whether formatting JSON, `text/plain`, or any text request, compute sizes **accurately from the encoding and actual bytes**.

### 3.2. Byte Arrays: `ofByteArray`

```java
byte[] payload = {10, 20, 30};
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofByteArray(payload);
System.out.println(body.contentLength()); // 3
```

Because the bytes already exist, the length is known upfront. With `ofByteArray(byte[], offset, length)`, the content is the specified array slice, so the length is the slice's `length`—**not `buf.length`**. Invalid offset/length throws `IndexOutOfBoundsException`.

For data that might be modified elsewhere, design clear ownership; avoid mutating the backing array while sending is in progress. For large bodies, keeping all bytes in RAM may be inappropriate.

### 3.3. Files: `ofFile(Path)`

```java
// Illustrative snippet in a method handling FileNotFoundException/IOException.
Path file = Path.of("payload.bin");
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofFile(file);
long expectedBytes = body.contentLength();
```

The file publisher can determine the file's size in bytes, and in the verified Java 11 program in Section 7, a 14-byte file yields `contentLength() == 14`. **You do not need to read the entire file into a `byte[]`** just to build a request body.

However, do not modify, overwrite, or delete the file while using it as a body: length metadata and actual bytes could become inconsistent. When uploading real files, ensure the file exists, has valid read permissions, and remains stable across resends. Large files still need size limits per system policy.

### 3.4. No Body: `noBody()`

```java
HttpRequest.BodyPublisher empty = HttpRequest.BodyPublishers.noBody();
System.out.println(empty.contentLength()); // 0
```

`noBody()` is an **intentional 0 bytes**, completely different from `-1` (unknown length). `ofString("")` or `ofByteArray(new byte[0])` also represent 0-byte content. Having a logical 0-byte HTTP request body does not automatically dictate every header across all HTTP methods; headers are handled by `HttpClient` and the protocol.

## 4. Factories Typically Having Unknown Length

### 4.1. Reading a Stream on Send: `ofInputStream(Supplier<? extends InputStream>)`

```java
byte[] data = "HELLO".getBytes(StandardCharsets.UTF_8);
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofInputStream(
                () -> new ByteArrayInputStream(data));
System.out.println(body.contentLength()); // -1 in JDK
```

Even though `data.length` in the example is 5, **`ofInputStream` still reports unknown length** because the factory contract assumes an incrementally read stream. Knowing the actual size while using an unknown-length factory **does not mean data will be lost**.

**The supplier must provide a fresh, open `InputStream`** whenever the body must be replayed. Avoid flawed patterns:

```java
// Broken for replay: reuses an already-exhausted/closed stream.
InputStream oneShot = new ByteArrayInputStream(data);
HttpRequest.BodyPublisher unsafe =
        HttpRequest.BodyPublishers.ofInputStream(() -> oneShot);
```

For files, you can open a fresh stream in the supplier:

```java
// Illustrates the idea; requires handling IOException when opening the file.
// java.util.function.Supplier does not declare checked IOException:
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                return Files.newInputStream(file);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        });
```

This snippet uses `java.nio.file.Files`, `java.nio.file.Path`, and `java.io.UncheckedIOException`; `file` is a `Path` declared in the enclosing scope. Still, if you already have a normal file, `ofFile(file)` is usually simpler and can report a known length. If the supplier unexpectedly returns `null` on a resend, the request may fail; you need an appropriate replay policy when uploading non-reopenable data.

### 4.2. Iterable of Byte Arrays: `ofByteArrays`

```java
List<byte[]> chunks = Arrays.asList(new byte[]{1}, new byte[]{2, 3});
HttpRequest.BodyPublisher parts =
        HttpRequest.BodyPublishers.ofByteArrays(chunks);
System.out.println(parts.contentLength()); // -1 in tested JDK
```

This example requires imports for `java.util.List` and `java.util.Arrays`. Even though a developer can see 3 bytes in `chunks`, `ofByteArrays(Iterable<byte[]>)` does not necessarily compute total length upfront. The `Iterable` may produce data segments during iteration; each resend may request a fresh iterator. Ensure data can be iterated consistently, without relying on an exhausted one-shot iterator.

### 4.3. Adapter from `Flow.Publisher<ByteBuffer>`

Java 11 has two overloads:

```java
HttpRequest.BodyPublisher unknown =
        HttpRequest.BodyPublishers.fromPublisher(flowPublisher);

HttpRequest.BodyPublisher known =
        HttpRequest.BodyPublishers.fromPublisher(flowPublisher, exactByteCount);
```

Here `flowPublisher` is a previously created `Flow.Publisher<? extends ByteBuffer>`, and `exactByteCount` is a positive `long` determined **precisely**. Both lines are illustrative snippets inside a method with corresponding variable declarations.

- `fromPublisher(flowPublisher)`: `contentLength() == -1`, total bytes unknown.
- `fromPublisher(flowPublisher, exactByteCount)`: `contentLength() == exactByteCount`, **must equal the exact number of bytes the publisher actually emits**.
- `exactByteCount <= 0`: the second overload throws `IllegalArgumentException`. To send 0 bytes, use `noBody()` or `ofByteArray(new byte[0])` instead of passing 0 to the positive-only overload.

**Careful:** the content-length overload **does not measure actual bytes itself** and does not turn an unknown source into a fixed-length one. You are **promising** the HTTP client that total emitted bytes equal the declared value. If the stream emits fewer or more, it can cause transmission failures, protocol errors, request cancellation, or leave the receiver waiting/misframing. Do not "estimate" and pass it to this overload.

If writing a custom `BodyPublisher`, `contentLength()` must return a constant value across calls. When not precisely determined, return a negative value per contract (typically `-1`) instead of guessing; also conform to `Flow.Publisher`, backpressure, fresh subscriptions, and `ByteBuffer` lifecycles.

## 5. How Do Known and Unknown Lengths Affect HTTP Wire Format?

`BodyPublisher.contentLength()` is **input metadata for `HttpClient`**. It is not literal HTTP wire syntax. Depending on the HTTP version used and request state, `HttpClient` decides how to frame the content:

| Case | Typical mechanism |
| --- | --- |
| **HTTP/1.1, known-length body** | Client typically uses `Content-Length` equal to exact byte count. |
| **HTTP/1.1, unknown-length body** | Client typically uses `Transfer-Encoding: chunked` to transmit in chunks without needing total bytes upfront. |
| **HTTP/2** | Body is sent in **DATA frames** and stream ends via the corresponding end flag; does not use HTTP/1.1's `Transfer-Encoding: chunked`. |
| Empty body | Representation of `Content-Length`/absent body depends on method and HTTP client/protocol details; at `BodyPublisher` level, byte count is 0. |

**This is framing behavior, not something for you to set manually as a header on the builder.** In the JDK `HttpClient`, `Content-Length` is a restricted header for application code under default configuration, because `HttpClient` is responsible for determining it from the publisher. Doing the following is usually wrong:

```java
// DO NOT do this to force body length:
HttpRequest.newBuilder(uri)
        .header("Content-Length", "14")
        .POST(publisher)
        .build();
```

The snippet above only illustrates an **anti-pattern**, not code to run; `uri` and `publisher` would need to be declared if used. Attempting to set the header manually may throw `IllegalArgumentException`, and bypassing protections via custom configuration can still cause protocol problems. Pick the right `BodyPublisher` and declare length via the publisher API when you truly have the exact byte count.

Some HTTP/1.1 servers/proxies require `Content-Length` and may return **411 Length Required** when a client sends a chunked body. That is a receiver constraint, **not a reason to fabricate a length**. When known length is required upfront, compute exact bytes using byte arrays, stable files, or bounded buffers to know total size before sending.

**Do not infer actual wire headers solely from `HttpRequest.bodyPublisher().get().contentLength()`**: an unsent request may execute over a different HTTP version than you assumed, and header/framing construction is decided by the client.

## 6. Byte Length, Unicode, Empty Data, and Dynamic Content

Suppose you are preparing to send JSON:

```java
String json = "{\"message\":\"Xin ch\u00E0o\"}";
byte[] encoded = json.getBytes(StandardCharsets.UTF_8);
long length = encoded.length;
```

The following lengths **are not always equal**:

- `json.length()`: number of UTF-16 code units in the Java `String`.
- `json.codePointCount(0, json.length())`: number of Unicode code points, not necessarily equal to visual characters.
- `encoded.length`: number of **bytes** after UTF-8 encoding; this is the size relevant to the request body.
- `publisher.contentLength()`: byte metadata reported by the publisher; may be an exact count or negative (unknown).

Do not add lengths via `String.length()` and assign that as body length when sending UTF-8. Similarly, **compression, encryption, base64 encoding, multipart boundaries, or added newlines** change the final byte count compared to the original content. Only declare a known length when computed over **the actual bytes that will be emitted**, including multipart framing if present.

For dynamically generated payloads of unknown total size, streaming is a sensible choice. `-1` does not imply unsafe; however, you still need **total data limits**, time limits, backpressure, and error handling. If the application needs a file/stream that can be resent, design replayability explicitly.

## 7. Standalone Runnable Java 11+ Example: Measuring and Comparing Publishers

This example **sends no Internet requests**; it only creates publishers and inspects metadata to focus strictly on known/unknown length. An `HttpRequest` is built with an illustrative URI, without calling `HttpClient.send(...)`.

Save to **`HttpBodyLengthDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest.BodyPublisher;
import java.net.http.HttpRequest.BodyPublishers;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.concurrent.Flow;

public final class HttpBodyLengthDemo {
    public static void main(String[] args) throws IOException {
        String text = "Xin ch\u00E0o \uD83C\uDF0D";
        byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
        System.out.println("utf16-units=" + text.length());
        System.out.println("utf8-bytes=" + utf8.length);

        BodyPublisher fromString = BodyPublishers.ofString(text);
        BodyPublisher fromBytes = BodyPublishers.ofByteArray(utf8);
        BodyPublisher fromStream = BodyPublishers.ofInputStream(
                () -> new ByteArrayInputStream(utf8));
        BodyPublisher fromParts = BodyPublishers.ofByteArrays(Arrays.asList(
                new byte[]{1}, new byte[]{2, 3}));

        Flow.Publisher<? extends ByteBuffer> source = fromBytes;
        BodyPublisher dynamicAdapter = BodyPublishers.fromPublisher(source);
        BodyPublisher fixedAdapter = BodyPublishers.fromPublisher(source, utf8.length);

        Path file = Files.createTempFile("http-body-", ".txt");
        try {
            Files.write(file, utf8);
            BodyPublisher fromFile = BodyPublishers.ofFile(file);

            System.out.println("string-length=" + fromString.contentLength());
            System.out.println("bytes-length=" + fromBytes.contentLength());
            System.out.println("file-length=" + fromFile.contentLength());
            System.out.println("stream-length=" + fromStream.contentLength());
            System.out.println("parts-length=" + fromParts.contentLength());
            System.out.println("adapter-unknown=" + dynamicAdapter.contentLength());
            System.out.println("adapter-fixed=" + fixedAdapter.contentLength());
            System.out.println("no-body=" + BodyPublishers.noBody().contentLength());

            HttpRequest request = HttpRequest.newBuilder(
                    URI.create("https://example.invalid/upload"))
                    .header("Content-Type", "text/plain; charset=UTF-8")
                    .POST(fromStream)
                    .build();
            System.out.println("request-body-length=" +
                    request.bodyPublisher().orElseThrow().contentLength());

            try {
                BodyPublishers.fromPublisher(source, 0L);
                System.out.println("fixed-zero=unexpected-success");
            } catch (IllegalArgumentException ex) {
                System.out.println("fixed-zero=IllegalArgumentException");
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Compile and run with **JDK 11 or later**. The `--release 11` flag checks syntax and Java 11 API compatibility:

```bash
javac -encoding UTF-8 --release 11 HttpBodyLengthDemo.java
java HttpBodyLengthDemo
```

**Verified stdout:**

```text
utf16-units=11
utf8-bytes=14
string-length=14
bytes-length=14
file-length=14
stream-length=-1
parts-length=-1
adapter-unknown=-1
adapter-fixed=14
no-body=0
request-body-length=-1
fixed-zero=IllegalArgumentException
```

Explanation of output lines:

1. `utf16-units=11` yet `utf8-bytes=14` proves byte count differs from `String` length for Vietnamese text and emoji.
2. `string-length`, `bytes-length`, and `file-length` are all 14 on the test data. That is the number of UTF-8 bytes used in each case.
3. `stream-length=-1` and `parts-length=-1` indicate these two factories do not announce total bytes upfront; no bytes are transmitted by the program.
4. `adapter-unknown=-1` even though input `source` is itself a known-length `BodyPublisher`; the single-parameter overload **intentionally** creates an unknown-length adapter.
5. `adapter-fixed=14` proves the two-parameter overload accepts an **exact known byte length**.
6. `no-body=0` is completely distinct from `-1`.
7. `request-body-length=-1` retrieves the publisher from the built `HttpRequest` and reads metadata; no actual request is sent to hostname `example.invalid`.
8. `fixed-zero=IllegalArgumentException` because the `contentLength` overload accepts only **positive** values.
9. `finally` deletes the temp file, avoiding leaving leftover data in the project directory.

## 8. Example Sending an HTTP Request with Known or Unknown Body

When actually sending a request, create the publisher **first** and pass it to the builder:

```java
// Illustrative snippet in a method with full imports and IOException/InterruptedException handling.
// endpoint is a configured URI, bytes is a byte[], client is an HttpClient.

HttpRequest knownLength = HttpRequest.newBuilder(endpoint)
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofByteArray(bytes))
        .build();

HttpRequest unknownLength = HttpRequest.newBuilder(endpoint)
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofInputStream(
                () -> new ByteArrayInputStream(bytes)))
        .build();

// Synchronous send example:
// HttpResponse<Void> reply = client.send(knownLength,
//         HttpResponse.BodyHandlers.discarding());
```

This snippet is **an integration example only**, not standalone like the program in Section 7; it requires imports for `java.net.http.HttpClient`, `HttpRequest`, `HttpResponse`, `java.net.URI`, `java.io.ByteArrayInputStream`, and definitions for `endpoint`/`bytes`/`client`.

For small data already in a `byte[]`, `ofByteArray` is typically clear and has a known length. For large or time-generated sources, `ofInputStream`/`fromPublisher` without a declared length can avoid buffering the entire payload, though streaming and replayability must be designed.

**Request body does not dictate response body.** `HttpResponse.BodyHandlers.discarding()` in the example only drops the **response contents**; it does not change the byte length of the request sent.

## 9. Wrong Lengths and Error Prevention

### 9.1. When Declaring an Incorrect Known Length

Suppose the publisher actually emits 14 bytes yet a developer writes:

```java
// Logic error example: claiming 10 bytes for a source that actually emits 14 bytes.
HttpRequest.BodyPublisher wrong =
        HttpRequest.BodyPublishers.fromPublisher(source, 10L);
```

The factory succeeds in constructing the object because `10L > 0`; **it does not inspect the data at publisher creation time**. The mismatch may only be caught when emitting the request, causing transmission or framing failures. Do not treat a successful factory call as proof of an accurate byte count.

### 9.2. When Total Bytes Are Uncertain

Use:

```java
HttpRequest.BodyPublisher unknown =
        HttpRequest.BodyPublishers.fromPublisher(source);
```

Or `ofInputStream` with a supplier yielding fresh streams. **Do not** use `0` to mean "unknown" because 0 signifies an empty body per `contentLength()`, and the fixed-length `fromPublisher` overload rejects 0.

### 9.3. When Fixed Length Is Required for Dynamic Data

One solution is to write data into a temporary file or a **size-bounded** buffer, determine the byte count, freeze the content, and use `ofFile`/`ofByteArray`. This trades extra I/O or RAM to satisfy servers/proxies that require knowing the length upfront.

If choosing file upload, keep the file unchanged throughout the request lifecycle and handle retries. Do not "read the stream once to count, then continue reading the exhausted stream"; a single-read source cannot necessarily be reset.

## 10. Replay, Retry, and Backpressure Are Orthogonal to Length

`BodyPublisher` is a `Flow.Publisher<ByteBuffer>`. When `HttpClient` sends a request, it subscribes to pull bytes. When **resending** occurs due to redirects, authentication, or connection handling, the publisher may need to reproduce the byte stream:

- `ofString`, `ofByteArray`: generally easy to replay existing data.
- `ofFile`: file content must stay stable and readable on the new send.
- `ofInputStream(supplier)`: **each open must supply a fresh stream** for the same content if the request needs to be replayed. Passing the same consumed `InputStream` on every call is a design flaw.
- `fromPublisher(flowPublisher)`: the source publisher must follow `Flow` rules, support subscriptions per application conditions, and emit identical data on resend.

Reporting an accurate length **does not automatically guarantee** replayability, backpressure, memory safety, idempotency, or network success. POST may not be safe to resend at the application level; retry only when the operation and server have duplicate-prevention mechanisms (e.g., an idempotency key, if supported by the API).

In custom publishers, do not reuse or mutate a `ByteBuffer` after handing it to `HttpClient` when the contract prohibits accessing the buffer again; implement `Subscription.request(n)` and `cancel()` properly. For untrusted inputs, enforce quotas on actual emitted bytes, timeouts, and request cancellation even when `contentLength() == -1`.

## 11. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`contentLength() == -1` means empty body." | No: **-1 = unknown**, whereas 0 means empty. |
| "`contentLength()` is `String.length()` character count." | No: measured in **bytes** after encoding. |
| "Given a backing byte array, `ofInputStream` auto-detects length." | No: this factory reports unknown length in the JDK, even when the supplier reads a byte array. |
| "With `ofByteArrays`, the JVM sums all elements upfront." | This factory can report unknown length; do not assume total bytes are precomputed. |
| "`fromPublisher(source, 0)` represents an empty body." | The length overload requires a **positive** number; use `noBody()` or an empty byte array. |
| "I can guess 10 bytes and the client will fix it if wrong." | Known length must be **exact**. Mismatches can fail the request. |
| "Negative `contentLength()` means HTTP/1.1 always sends `Content-Length: -1`." | Never treat negative values as wire headers; HTTP/1.1 may use chunked encoding. |
| "HTTP/2 uses chunked Transfer-Encoding like HTTP/1.1." | No: HTTP/2 uses DATA frames and HTTP/2 stream termination. |
| "Adding `header("Content-Length", "...")` is standard." | No: `HttpClient` controls headers/framing and restricts setting `Content-Length` by default. |
| "The file stays the same size so its contents can change mid-send." | Risks corrupting the body or breaking replay; keep input stable. |
| "`ofInputStream(() -> sameStream)` can retry freely." | Must supply a fresh stream with replayable data. |
| "A publisher with known length uses no RAM and needs no limits." | Length is only metadata; pick sources/buffers carefully and apply quotas. |

## 12. Checklist for Choosing a Request Body Publisher

1. **Determine if bytes are already fixed.** If you have a small `String`/`byte[]` or stable file, pick `ofString`, `ofByteArray`, or `ofFile`.
2. **Compute length in bytes.** For text with the right charset: `text.getBytes(charset).length`; do not use `String.length()` as `Content-Length`.
3. **If length is unknown,** use `ofInputStream(supplier)` or `fromPublisher(publisher)`; accept `-1` metadata.
4. **If stream length is known precisely,** `fromPublisher(publisher, positiveExactBytes)` can be used, provided total emitted bytes actually equal the declared count.
5. **Empty body:** use `noBody()` or a 0-byte publisher; do not confuse with unknown length.
6. **Do not force a `Content-Length` header** in `HttpRequest.Builder`. Let `HttpClient` decide framing based on the body publisher and HTTP version.
7. **Handle retries/replays:** file, array, or stream supplier sources must provide identical data on re-subscription; verify business consistency.
8. **Bound resources:** max size, memory, temp files, timeouts, cancellation, and backpressure—especially with unknown length.
9. **Check server requirements:** if the target requires fixed length, compute exact bytes via a content-preserving process; never supply estimates.
10. **Test at two layers:** verify `contentLength()` (especially 0 and -1), then use a test server to verify **actual received bytes** and HTTP/1.1 or HTTP/2 framing when needed. Checking metadata alone does not prove successful network transmission.

### Official References

- [Oracle Java SE 11 — `HttpRequest.BodyPublisher`, definition of `contentLength()`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html)
- [Oracle Java SE 11 — `HttpRequest.BodyPublishers` and all Java 11 factories](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html)
- [Oracle Java SE 25 — Current `BodyPublishers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html)
- [Oracle Java SE 11 — `HttpClient`, sending requests and HTTP versions](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
- [RFC 9112 — HTTP/1.1: body framing and `411 Length Required`](https://www.rfc-editor.org/rfc/rfc9112.html)