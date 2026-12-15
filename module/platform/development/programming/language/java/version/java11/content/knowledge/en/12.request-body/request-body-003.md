# Request Body: BodyPublishers.ofByteArray and Array Ranges in Java 11

## Learning Objectives

When sending binary data or a slice of pre-encoded data over HTTP, Java 11 provides two overloads of `HttpRequest.BodyPublishers.ofByteArray`. The most common mistakes are passing an **end index** instead of a **length**, or slicing a Unicode string by `char` index when the method requires **byte indices**.

This lesson enables you to:

1. Properly use `ofByteArray(byte[] buf)` and `ofByteArray(byte[] buf, int offset, int length)` to construct an HTTP **request body**.
2. Distinguish `offset`, `length`, **exclusive** end index, as well as empty ranges and out-of-bounds cases.
3. Understand that `BodyPublisher.contentLength()` is a **byte count**, not `String.length()`, code point count, or the HTTP response body.
4. Send payloads containing `0x00`, `0xFF`, Vietnamese text, and supplementary Unicode characters without data loss.
5. Control the stability of a `byte[]` array when asynchronous sending code may read its contents after publisher creation.
6. Perform end-to-end testing using the loopback server built into the JDK, without depending on the Internet or external libraries.

Both `ofByteArray` overloads belong to the standard `java.net.http` module, introduced in **Java 11** and still present in modern JDK Javadocs. The content focuses on supported APIs and does not use pre-Java 11 incubator HTTP Client names or methods.

## 1. What Is the `BodyPublishers.ofByteArray` API Used For?

`HttpRequest.BodyPublisher` represents the **outbound byte source** in an HTTP request. It can be viewed as a `Flow.Publisher<ByteBuffer>` specialized for requests: the HTTP Client subscribes to receive `ByteBuffer` chunks when it needs to transmit data over the network. A publisher is not a response, does not directly send the request, and does not choose the URL, method, or headers on its own.

The Java 11 Javadoc defines two methods:

~~~java
public static HttpRequest.BodyPublisher ofByteArray(byte[] buf)

public static HttpRequest.BodyPublisher ofByteArray(
        byte[] buf, int offset, int length)
~~~

Both are static factory methods on `HttpRequest.BodyPublishers`.

### 1.1. Sending the Entire Array

~~~java
byte[] payload = {65, 0, (byte) 0xFF};
HttpRequest.BodyPublisher publisher =
        HttpRequest.BodyPublishers.ofByteArray(payload);
~~~

The publisher represents **all three bytes**:

| Java byte | Octet value on the wire | Explanation |
| --- | --- | --- |
| `65` | `0x41` | ASCII letter `A` |
| `0` | `0x00` | NUL is still a body byte |
| `(byte) 0xFF` | `0xFF` | Java's `byte` is signed so it often displays as `-1`, but the bit pattern is `FF` |

This is an **illustrative snippet**, not a standalone runnable program: it must be placed inside an appropriate method/class. `ofByteArray` does not decode bytes, strip `NUL`, or convert byte `FF` into text; it emits **raw byte data** as the request body.

### 1.2. Sending Only a Slice of an Array

~~~java
byte[] buffer = {99, 65, 66, 67, 100};
HttpRequest.BodyPublisher publisher =
        HttpRequest.BodyPublishers.ofByteArray(buffer, 1, 3);
~~~

Indexed data:

~~~text
index:    0    1    2    3    4
value:   99   65   66   67  100
        skip  [-----send-----] skip
sent:          65   66   67
text:           A    B    C
~~~

- `offset = 1`: the **first byte to take**, **0-based**.
- `length = 3`: the **number of bytes** to take, not index 3 or an end index.
- The range sent is `[offset, offset + length)`, meaning from index 1 **inclusive** to index 4 **exclusive**.
- Bytes at indices 0 and 4 are excluded from the body, even though they remain in the Java array.

**Core takeaway:** calling `ofByteArray(buffer, 1, 3)` sends `buffer[1]`, `buffer[2]`, and `buffer[3]`. If you want to send from index `start` to `endExclusive`, the third argument must be **`endExclusive - start`**.

~~~java
int start = 1;
int endExclusive = 4;
var publisher = HttpRequest.BodyPublishers.ofByteArray(
        buffer, start, endExclusive - start);
~~~

The `var` keyword works for local variables in Java 11, though you can declare `HttpRequest.BodyPublisher` explicitly for clearer learner readability.

## 2. Range Rules and Exceptions

For a non-`null` array of length `n = buf.length`, the valid range conditions are:

~~~text
0 <= offset <= n
0 <= length <= n - offset
~~~

This check **avoids adding `offset + length` before bounds checking**, preventing `int` overflow when input values are untrusted. A valid range can be empty.

| `buf.length` | `offset` | `length` | Valid? | Range |
| --- | ---: | ---: | --- | --- |
| 5 | 0 | 5 | Yes | Entire array |
| 5 | 1 | 3 | Yes | Indices 1, 2, 3 |
| 5 | 5 | 0 | Yes | Empty, starting right after the last byte |
| 5 | 0 | 0 | Yes | Empty |
| 5 | 3 | 2 | Yes | Indices 3, 4 |
| 5 | 3 | 3 | **No** | End exceeds bounds |
| 5 | -1 | 1 | **No** | Negative offset |
| 5 | 0 | -1 | **No** | Negative length |
| 5 | 5 | 1 | **No** | No bytes remaining to take |
| 5 | `Integer.MAX_VALUE` | `Integer.MAX_VALUE` | **No** | Indices out of array bounds |

If the subrange is out of bounds, the three-parameter overload throws **`IndexOutOfBoundsException`** when creating the publisher. Do not catch the error and silently send the entire array: that is a range-calculation bug that must be fixed where the request is constructed.

`buf` also must not be `null`; passing `null` does not create a valid empty body and leads to a reference error (typically `NullPointerException`). If you want to send a 0-length body, create `new byte[0]` or use a valid `ofByteArray(buf, offset, 0)`; `BodyPublishers.noBody()` also exists for requests designed to have no body.

### 2.1. What Does an Empty Range Mean?

~~~java
byte[] padded = {1, 2, 3};
HttpRequest.BodyPublisher empty =
        HttpRequest.BodyPublishers.ofByteArray(
                padded, padded.length, 0);
System.out.println(empty.contentLength()); // 0
~~~

This is a **publisher with 0 bytes**, not null and not "send all remaining bytes". Under the `BodyPublisher` contract, a publisher reporting `contentLength() == 0` may not even be subscribed to by the HTTP Client because there are no bytes to emit.

**Business distinction:** a POST request with an empty body and a request with no body usually emit no content bytes, yet servers or middleware may interpret methods/headers differently. Test what the target HTTP API actually requires; do not infer it solely from comparing byte counts.

### 2.2. Meaning of `contentLength()`

`HttpRequest.BodyPublisher.contentLength()` returns a `long`:

- `0`: the publisher knows the body has **0 bytes**.
- Positive value: known number of body bytes.
- Negative value: unknown length for certain other publishers.

With `ofByteArray(buf)`, the byte count is known beforehand so `contentLength() == buf.length`. With the range overload, `contentLength() == length`. The result is the **byte length**, not the number of Unicode characters.

~~~java
byte[] raw = {10, 20, 30, 40};
long whole = HttpRequest.BodyPublishers
        .ofByteArray(raw).contentLength();      // 4
long part = HttpRequest.BodyPublishers
        .ofByteArray(raw, 1, 2).contentLength(); // 2
~~~

The HTTP Client is responsible for packaging the request and handling framing/`Content-Length` per protocol. **Do not manually set the `Content-Length` header using a calculation on Java character counts**; that header is among those restricted by the HTTP Client and its wire representation may depend on transport (HTTP/1.1 vs. HTTP/2). When testing, verify bytes on the server side and `publisher.contentLength()` rather than assuming a fixed wire header format across all versions/protocols.

## 3. Byte Ranges and Unicode Character Ranges Are Two Different Things

### 3.1. `String.length()` Is Not UTF-8 Length

Java `String` uses UTF-16. A Vietnamese character can take **multiple UTF-8 bytes**; a supplementary character outside the BMP typically takes **two UTF-16 code units** but **four UTF-8 bytes**.

~~~java
String text = "Ti\u1EBFng Vi\u1EC7t "
        + new String(Character.toChars(0x1F642));
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

int javaUnits = text.length();  // number of UTF-16 code units
int bodyBytes = bytes.length;   // number of bytes to send
~~~

With `BodyPublishers.ofByteArray`, every `offset` and `length` must be computed over **`bytes`**. Do not use `text.length()` or `text.indexOf(...)` directly as offsets into a UTF-8 byte array if preceding data contains multi-byte characters.

Suppose you construct a buffer with a prefix and suffix region:

~~~java
String prefix = "IGNORE|";
String content = "Ti\u1EBFng Vi\u1EC7t";
String suffix = "|SKIP";

byte[] all = (prefix + content + suffix)
        .getBytes(StandardCharsets.UTF_8);
int offset = prefix.getBytes(StandardCharsets.UTF_8).length;
int length = content.getBytes(StandardCharsets.UTF_8).length;

HttpRequest.BodyPublisher publisher =
        HttpRequest.BodyPublishers.ofByteArray(
                all, offset, length);
~~~

In the example above, the ASCII prefix happens to make `char` count and byte count equal, **yet we still compute using UTF-8 bytes** to preserve the general rule. With a Vietnamese-accented prefix, using `char` counts would produce the wrong offset.

### 3.2. What Happens If You Split Mid-Way Through a Multi-Byte UTF-8 Sequence?

Ranges are pure byte ranges. The JDK **does not validate** UTF-8 character boundaries when you call `ofByteArray(buf, offset, length)`. Consequently, an index-valid subrange may not be valid UTF-8 text.

For example, **é** encodes in UTF-8 as two bytes `C3 A9`:

~~~java
byte[] eAcute = "\u00E9".getBytes(StandardCharsets.UTF_8);
// Taking only the first byte: index-valid, but incomplete for UTF-8 text.
HttpRequest.BodyPublisher half =
        HttpRequest.BodyPublishers.ofByteArray(eAcute, 0, 1);
~~~

This publisher is valid for **single-byte binary data `C3`**, but if paired with header `text/plain; charset=UTF-8`, the body bytes do not form a complete UTF-8 string. The receiver's decoder may substitute `U+FFFD` or fail, depending on the decoder and policy.

**Rule:** when the payload represents text, select the substring by characters first and then **encode the exact segment to send into UTF-8**, or calculate byte offsets from fully encoded segments; do not split mid-code point. When the payload represents binary data, preserve the raw bytes and choose the corresponding media type.

## 4. Real HTTP Request: Attaching the Publisher to `HttpRequest`

`ofByteArray` only creates the body source; to send it, pass it to the `HttpRequest` builder, then call `HttpClient.send` or `sendAsync`.

~~~java
// Illustrative snippet: requires imports, IOException/InterruptedException handling,
// and the URL must be a real endpoint the application is authorized to call.
byte[] payload = {65, 66, 67};

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://example.com/upload"))
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofByteArray(payload))
        .build();

HttpClient client = HttpClient.newHttpClient();
HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());
~~~

Four points to distinguish:

- **`HttpRequest.BodyPublishers.ofByteArray(...)`** creates the **request body publisher** — outbound data.
- **`HttpResponse.BodyHandlers.ofByteArray()`** consumes the **response body** — inbound data. Similar names, opposite directions.
- `Content-Type` **is not automatically set to `application/octet-stream` or `text/plain` just by using `ofByteArray`**. The application layer selects the proper media type per protocol.
- `HttpResponse.statusCode()` reports the HTTP result; 4xx/5xx statuses can still be complete responses and must be checked per business logic.

Use `sendAsync` if you do not want to block the calling thread:

~~~java
CompletableFuture<HttpResponse<byte[]>> future = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofByteArray());

CompletableFuture<byte[]> received = future.thenApply(response -> {
    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "Unexpected HTTP status: " + response.statusCode());
    }
    return response.body();
});
~~~

This is an **illustrative snippet**, assuming `client`, `request`, and appropriate imports are present. `sendAsync` returns a future; use `thenApply` to transform upon completion. Do not call `join()` directly on an event loop if the goal is non-blocking execution. `ofByteArray` works for both synchronous and asynchronous calls.

## 5. Stability of `byte[]` Before and During Sending

A `byte[]` array is a **mutable** object. Once a publisher is created, emission steps may occur later (especially with `sendAsync`), and the request may be re-subscribed if the implementation needs to resend content. Do not assume that calling the factory always creates an **immutable snapshot of the entire array at creation time**: the `ofByteArray` Javadoc only describes the data source and byte range, without guaranteeing a copy mechanism at that moment.

**Safety policy:** either do not modify the source array for the entire period the publisher may use it, or proactively **copy the range to send** before creating the publisher.

~~~java
// Illustrative snippet: inputs already range-validated.
byte[] source = {10, 20, 30, 40, 50};
int offset = 1;
int length = 3;

java.util.Objects.checkFromIndexSize(offset, length, source.length);
byte[] stableBytes =
        java.util.Arrays.copyOfRange(source, offset, offset + length);

HttpRequest.BodyPublisher publisher =
        HttpRequest.BodyPublishers.ofByteArray(stableBytes);
~~~

The result `stableBytes` holds the three bytes `20, 30, 40`. This is a **copy proactively made by application code**. You can modify `source` afterward without affecting `stableBytes`. However, do not modify `stableBytes` either while the publisher might still use it.

Careful: `Arrays.copyOfRange` **can pad with zero bytes** if the end index exceeds the array length. Therefore, validate with `Objects.checkFromIndexSize` **before copying**, rather than using `copyOfRange` to "auto-fix" an invalid range. `Objects.checkFromIndexSize` is available in Java 11.

### 5.1. Copying Has a Cost; Choose the Right Option

| Data to send | Suitable publisher | Notes |
| --- | --- | --- |
| Small array, properly encoded and unmodified | `ofByteArray(bytes)` | Simple to use, length known in advance. |
| Slice of a large array, stable source | `ofByteArray(bytes, offset, length)` | No need to allocate a subarray just to specify a range. |
| Region that other threads might mutate | `ofByteArray(Arrays.copyOfRange(...))` after range validation | Application data snapshot; trades off copy cost. |
| `String` needing charset encoding | `ofString(text, StandardCharsets.UTF_8)` | Avoids manual byte range calculation when unnecessary. |
| Large file, do not want to load all into RAM | `ofFile(path)` or `ofInputStream(supplier)` | Must manage data lifecycle and resend behavior per contract. |
| Multiple array segments forming one body | `ofByteArrays(Iterable<byte[]>)` | **Plural** name, different contract from `ofByteArray`. |

`ofByteArray` fits small/medium payloads already in RAM. Do not assume it is *zero-copy*: the implementation is free to create `ByteBuffer`s and copy data while emitting to satisfy the HTTP Client contract; performance must be measured and evaluated per specific application.

## 6. Runnable Java 11 Program: Testing Array Ranges Over HTTP

The program **ByteArrayRangeDemo.java** starts a local HTTP server on `127.0.0.1` using an ephemeral port. The server receives the request body **as intact raw bytes**, records `Content-Type`, and echoes the bytes back to the client. Thus, verification relies on the **bytes the server actually received**, not just the publisher's `contentLength()`.

Test cases:

1. Send a full array containing `NUL` and byte `FF`, receiving exact bytes back.
2. Select a UTF-8 byte slice containing Vietnamese and a supplementary character; exclude prefix/suffix.
3. Select range `[1, 4)` in an ASCII data array with two out-of-range padding bytes.
4. Select an empty range at `offset == buf.length`.
5. Make a defensive copy before sending and mutate the original source array.
6. Verify `IndexOutOfBoundsException` on invalid offsets/lengths.

Create the file **ByteArrayRangeDemo.java**:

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
import java.time.Duration;
import java.util.Arrays;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;

public class ByteArrayRangeDemo {
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static byte[] post(HttpClient client, URI url,
                               HttpRequest.BodyPublisher publisher,
                               String type) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(url)
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", type)
                .POST(publisher)
                .build();
        HttpResponse<byte[]> response = client.send(request,
                HttpResponse.BodyHandlers.ofByteArray());
        check(response.statusCode() == 200, "HTTP status must be 200");
        return response.body();
    }

    private static void invalid(byte[] bytes, int offset, int length) {
        boolean rejected = false;
        try {
            HttpRequest.BodyPublishers.ofByteArray(bytes, offset, length);
        } catch (IndexOutOfBoundsException expected) {
            rejected = true;
        }
        check(rejected, "invalid range must be rejected");
    }

    public static void main(String[] args) throws Exception {
        AtomicReference<byte[]> observed = new AtomicReference<>();
        AtomicReference<String> observedType = new AtomicReference<>();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService workers = Executors.newSingleThreadExecutor();
        server.setExecutor(workers);
        server.createContext("/echo", exchange -> {
            byte[] incoming;
            try (InputStream body = exchange.getRequestBody()) {
                incoming = body.readAllBytes();
            }
            observed.set(incoming);
            observedType.set(exchange.getRequestHeaders()
                    .getFirst("Content-Type"));
            exchange.getResponseHeaders()
                    .set("Content-Type", "application/octet-stream");
            if (incoming.length == 0) {
                exchange.sendResponseHeaders(200, -1);
                exchange.close();
            } else {
                exchange.sendResponseHeaders(200, incoming.length);
                try (OutputStream body = exchange.getResponseBody()) {
                    body.write(incoming);
                }
            }
        });
        server.start();

        try {
            URI url = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/echo");
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();

            byte[] binary = new byte[] { 65, 0, (byte) 0xFF };
            HttpRequest.BodyPublisher full =
                    HttpRequest.BodyPublishers.ofByteArray(binary);
            check(full.contentLength() == binary.length,
                    "full publisher length");
            check(Arrays.equals(binary, post(client, url, full,
                    "application/octet-stream")), "binary round trip");
            check(Arrays.equals(binary, observed.get()),
                    "server received full binary body");
            check("application/octet-stream".equals(observedType.get()),
                    "binary Content-Type");
            System.out.println("PASS full byte array");

            String text = "Ti\u1EBFng Vi\u1EC7t "
                    + new String(Character.toChars(0x1F642));
            String prefix = "IGNORE|";
            String suffix = "|SKIP";
            byte[] packed = (prefix + text + suffix)
                    .getBytes(StandardCharsets.UTF_8);
            int offset = prefix.getBytes(StandardCharsets.UTF_8).length;
            byte[] wanted = text.getBytes(StandardCharsets.UTF_8);
            int length = wanted.length;
            HttpRequest.BodyPublisher slice =
                    HttpRequest.BodyPublishers.ofByteArray(
                            packed, offset, length);
            check(slice.contentLength() == length,
                    "slice publisher byte length");
            check(length > text.length(),
                    "UTF-8 byte length differs from String.length");
            byte[] echoed = post(client, url, slice,
                    "text/plain; charset=UTF-8");
            check(Arrays.equals(wanted, echoed), "UTF-8 slice bytes");
            check(Arrays.equals(wanted, observed.get()),
                    "server received only selected bytes");
            check(text.equals(new String(echoed, StandardCharsets.UTF_8)),
                    "UTF-8 slice text");
            check("text/plain; charset=UTF-8".equals(observedType.get()),
                    "text Content-Type");
            System.out.println("PASS offset and length for UTF-8");

            byte[] padded = new byte[] { 99, 65, 66, 67, 100 };
            HttpRequest.BodyPublisher middle =
                    HttpRequest.BodyPublishers.ofByteArray(padded, 1, 3);
            check(middle.contentLength() == 3, "middle slice length");
            check(Arrays.equals(new byte[] { 65, 66, 67 },
                    post(client, url, middle, "application/octet-stream")),
                    "middle slice");
            System.out.println("PASS excludes prefix and suffix");

            HttpRequest.BodyPublisher empty =
                    HttpRequest.BodyPublishers.ofByteArray(
                            padded, padded.length, 0);
            check(empty.contentLength() == 0,
                    "empty subrange has zero length");
            check(post(client, url, empty,
                    "application/octet-stream").length == 0,
                    "zero-length body response");
            check(observed.get().length == 0, "zero-length upload");
            System.out.println("PASS empty range");

            byte[] mutable = "SAFE".getBytes(StandardCharsets.UTF_8);
            byte[] snapshot = Arrays.copyOf(mutable, mutable.length);
            HttpRequest.BodyPublisher stable =
                    HttpRequest.BodyPublishers.ofByteArray(snapshot);
            mutable[0] = (byte) 'X';
            check("SAFE".equals(new String(
                    post(client, url, stable, "application/octet-stream"),
                    StandardCharsets.UTF_8)), "defensive snapshot");
            System.out.println("PASS defensive copy");

            invalid(padded, -1, 1);
            invalid(padded, 0, -1);
            invalid(padded, padded.length, 1);
            invalid(padded, 3, 3);
            invalid(padded, Integer.MAX_VALUE, Integer.MAX_VALUE);
            System.out.println("PASS invalid ranges rejected");

            System.out.println("ALL BYTE ARRAY RANGE TESTS PASSED");
        } finally {
            server.stop(0);
            workers.shutdownNow();
        }
    }
}
~~~

### Running on Java 11

Requires JDK 11 (or a newer JDK supporting target 11) to compile. The test server uses the `jdk.httpserver` module bundled with the JDK; **applications that only use the real `HttpClient` do not need to import this server module**.

~~~bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 ByteArrayRangeDemo.java
java --add-modules jdk.httpserver -cp . ByteArrayRangeDemo
~~~

**Exact output when all checks succeed:**

~~~text
PASS full byte array
PASS offset and length for UTF-8
PASS excludes prefix and suffix
PASS empty range
PASS defensive copy
PASS invalid ranges rejected
ALL BYTE ARRAY RANGE TESTS PASSED
~~~

### Why This Test Is Reliable

- The server binds an OS-assigned port (`port 0`) on loopback, avoiding external Internet calls and port conflicts.
- The server reads the body with `InputStream.readAllBytes()` in JDK 11 and returns the **exact bytes received**; the client checks `Arrays.equals`, catching `0x00` and `0xFF` bytes as well.
- The client verifies `BodyPublisher.contentLength()` against the **actual byte count**, not `String.length()` for UTF-8 text.
- For the UTF-8 range, prefix/suffix only demonstrate excluding out-of-range data; the sent string still preserves Vietnamese accents and supplementary characters.
- For the empty range, the server sends no response body; the test verifies the upload actually had 0 bytes.
- For the snapshot, the application code itself calls `Arrays.copyOf` to keep data independent of the `mutable` array. The test **does not** rely on any assumption not guaranteed by Javadoc regarding when the publisher copies internally.
- Every invalid range is tested at publisher creation time; the test does not mask failures by sending a different slice.
- The test suite uses `check`, throwing `AssertionError` on failure without relying on Java's `-ea` flag.

`HttpClient.send(...)` in the example is synchronous so stdout is deterministic and the exercise stays focused on the **request body publisher**. When switching to `sendAsync(...)`, the range and payload rules remain unchanged; you must also manage errors, timeouts, and request lifecycle per application requirements.

## 7. Common Mistakes in Production

### 7.1. Confusing End Index with Length

~~~java
int start = 4;
int endExclusive = 9;

// Wrong intent: 9 is interpreted as 9 bytes, not the end index.
HttpRequest.BodyPublisher wrong =
        HttpRequest.BodyPublishers.ofByteArray(buffer, start, 9);

// Right: byte count = endExclusive - start.
HttpRequest.BodyPublisher right =
        HttpRequest.BodyPublishers.ofByteArray(
                buffer, start, endExclusive - start);
~~~

**This is an illustrative snippet** (requires a sufficiently large `buffer`), not a standalone program. This mistake can cause the request to send extra payload bytes or throw `IndexOutOfBoundsException`.

### 7.2. Using `String.length()` as a Byte Count

~~~java
String text = "Ti\u1EBFng Vi\u1EC7t";
byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);

// Wrong: String length is UTF-16 code units, not UTF-8 bytes.
int wrongLength = text.length();

// Right:
int byteLength = utf8.length;
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofByteArray(utf8, 0, byteLength);
~~~

If you need to send an entire string, `BodyPublishers.ofString(text, UTF_8)` is usually clearer in intent. If you need to send pre-existing byte data, `ofByteArray` is the right choice.

### 7.3. Forgetting to Protect Mutable Data

Other code might reuse the array holding the request body before the publisher finishes; in that case the payload risks becoming inconsistent. Take a copy if a snapshot is needed, and keep that copy unmodified during transmission. Do not treat mutating `byte[]` after creating a publisher as a valid way to "update a pending request".

### 7.4. Sending the Wrong Content Type

`ofByteArray` does not know whether the data is JSON, text, an image, or binary. Choose the proper `Content-Type` per protocol, such as `application/octet-stream` for binary, `text/plain; charset=UTF-8` for UTF-8 text, or `application/json` if the bytes are actually properly encoded JSON. **Merely changing the header does not turn arbitrary bytes into valid JSON**.

### 7.5. Assuming the Request Body Publisher Already Sent the Request

~~~java
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofByteArray(payload);
~~~

This line only creates the **body source**; it performs no HTTP I/O. You must build an `HttpRequest` with method/URL and call `HttpClient.send(...)` or `sendAsync(...)`. Also distinguish `BodyHandlers.ofByteArray()`, which is for **reading the response body**.

### 7.6. Sending Overly Large Arrays Without Considering Memory

`ofByteArray` operates on a `byte[]` array already in RAM. Large arrays can consume significant memory, and the publisher/HTTP Client may allocate additional buffers; do not assume zero-copy. For large files or streaming payloads, consider `BodyPublishers.ofFile` / `ofInputStream` and write tests for resending, resource cleanup, and error handling. Choose the API based on data characteristics, not solely on speed in a microbenchmark.

### 7.7. Assuming a Specific Wire Header Format

`contentLength()` reports how many bytes the source intends to emit; however, on HTTP/2 data framing differs from HTTP/1.1. Do not test success solely by checking for a `Content-Length` header across every transport. Comparing **bytes received on the server side** and actual HTTP behavior matters more.

## 8. Self-Assessment Questions

**Question 1.** For a 5-element array, which elements does `ofByteArray(buf, 1, 3)` send?

**Answer:** `buf[1]`, `buf[2]`, `buf[3]`. `length = 3` is the number of bytes to take, not the end index.

**Question 2.** To send the index range `[3, 8)`, what `offset` and `length` must be passed?

**Answer:** `offset = 3` and `length = 5`, provided the array is large enough.

**Question 3.** Is `ofByteArray(buf, buf.length, 0)` valid?

**Answer:** Yes. It is a valid empty range right after the last element; `contentLength() == 0`.

**Question 4.** What does `ofByteArray(buf, -1, 2)` cause?

**Answer:** `IndexOutOfBoundsException` because the offset is negative.

**Question 5.** Why is `ofByteArray("Tiếng Việt".getBytes(UTF_8), 0, "Tiếng Việt".length())` not a reliable way to send the entire text?

**Answer:** `String.length()` counts UTF-16 code units, not UTF-8 bytes. Use `byteArray.length` after encoding, or `BodyPublishers.ofString(text, UTF_8)`.

**Question 6.** A `0xFF` byte in a Java array prints as a negative number. Does the HTTP Client turn it into a character or drop it?

**Answer:** No. Java's `byte` is signed, but `0xFF` remains an octet with the same bit pattern when transmitting binary data.

**Question 7.** Why should `Arrays.copyOfRange` be used in certain cases?

**Answer:** To create a byte snapshot independent of a mutable source array when other threads may mutate the source before/during sending. You must validate offset/length first, and avoid mutating the snapshot while the publisher uses it.

**Question 8.** How do `BodyPublishers.ofByteArray` and `BodyHandlers.ofByteArray` differ?

**Answer:** `BodyPublishers` supplies bytes **sent outbound in the request**; `BodyHandlers` collects bytes **received inbound in the response**.

**Question 9.** If you slice a two-byte UTF-8 character to take only the first byte, does `ofByteArray` throw an "invalid UTF-8" error?

**Answer:** No. At the API level, it is a valid byte range if indices are within bounds; decoding into text on the receiving side is where an error or character replacement can occur.

**Question 10.** What does `BodyPublisher.contentLength()` return for a range of length 3?

**Answer:** `3L` as a `long`: the number of body bytes, not the byte count of the entire source array.

## 9. Completion Checklist

- [ ] Correctly use the `ofByteArray(byte[])` or `ofByteArray(byte[], offset, length)` overload.
- [ ] Compute ranges in **bytes**, with `length = endExclusive - start`.
- [ ] Check `offset >= 0` and `0 <= length <= buf.length - offset` (after verifying offset is within array bounds).
- [ ] Distinguish empty ranges from out-of-bounds ranges.
- [ ] Understand `BodyPublisher.contentLength()` is not the Java character count, and do not misuse the `Content-Length` header.
- [ ] Specify `Content-Type` per payload type and verify the body received on the server side.
- [ ] Test payloads with NUL, high byte `FF`, UTF-8 Vietnamese, and supplementary code points.
- [ ] Do not mutate a source array currently used by a request; copy the range if a snapshot is needed.
- [ ] Know when to switch to `ofString`, `ofFile`, or `ofInputStream`.
- [ ] Compile the example using `javac --release 11` and run all 6 PASS groups.
- [ ] Clearly distinguish **request publisher** and **response body handler**.

## Official References

1. [Java SE 11 — HttpRequest.BodyPublishers: ofByteArray and offset/length overload](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html)
2. [Java SE 11 — HttpRequest.BodyPublisher: Flow.Publisher and contentLength](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html)
3. [Java SE 11 — HttpRequest.Builder: POST and headers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
4. [Java SE 11 — HttpClient: send and sendAsync](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
5. [Java SE 11 — HttpResponse.BodyHandlers: ofByteArray for received data](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
6. [Java SE 11 — java.util.Arrays: copyOfRange](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Arrays.html)
7. [Java SE 26 — HttpRequest.BodyPublishers, verifying overloads remain supported](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html)