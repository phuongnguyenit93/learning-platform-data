# Java 11 — ofByteArrays and Multi-Part Data

**Topic:** Java 11 → Request body. This lesson focuses on `HttpRequest.BodyPublishers.ofByteArrays(Iterable<byte[]>)`: sending an HTTP request body from multiple byte arrays, understanding data ordering, the `Iterable` lifecycle, memory limits, how requests are re-sent when needed, UTF-8 encoding, and the difference between **multiple byte chunks** and the **multipart/form-data** format. Only APIs supported in Java 11 and principles still applicable today are used, without legacy incubator APIs or assuming methods introduced in newer Java versions.

**Goal:** After this lesson, learners can create a POST request from multiple `byte[]`, explain why the server receives one continuous body, handle `Content-Type` and content length properly, design replayable data for redirects/authentication/retries, test using a local HTTP server, and choose another API for large file uploads.

## 1. What Are Request Body and BodyPublisher?

An HTTP request can have a **method**, **URI**, **headers**, and **body**. The body is a sequence of **bytes** representing the payload—such as UTF-8 text, JSON, binary data, or multipart according to the contract between client and server.

In Java 11, the standard module `java.net.http` provides:

- `HttpClient` to send requests and receive responses; supports synchronous `send` or asynchronous `sendAsync`.
- `HttpRequest` to describe the method, URI, headers, timeout, and body.
- `HttpRequest.BodyPublisher` to emit body data into `ByteBuffer`s for the HTTP client to consume.
- `HttpRequest.BodyPublishers` containing factories for creating publishers for Strings, byte arrays, files, input streams, and multiple byte arrays.
- `HttpResponse.BodyHandlers` to specify how to **receive the response body**. This is a different API from the request body publisher.

A `BodyPublisher` is a `Flow.Publisher<ByteBuffer>` with an added `contentLength()`. The HTTP client registers a subscriber to pull bytes to send. You normally **do not** have to implement subscribers, threads, flow control, or HTTP framing yourself when using built-in publishers.

Do not assume one emitted `ByteBuffer` corresponds to one TCP packet, HTTP/2 frame, or multipart section; transport boundaries may be merged or split.

## 2. What Does `ofByteArrays(Iterable<byte[]>)` Do?

Java 11 signature:

~~~java
public static HttpRequest.BodyPublisher ofByteArrays(
    Iterable<byte[]> iter)
~~~

This is an **API signature** for reference, not source code to define yourself. The factory accepts an `Iterable` supplying byte arrays in iterator traversal order. The logical content of the request body is equivalent to **concatenating the bytes of each array** in that order.

Example:

~~~text
Array 1: [65, 66]        -> "AB"
Array 2: [67]            -> "C"
Array 3: [68, 69, 70]    -> "DEF"

Body seen by server: [65, 66, 67, 68, 69, 70] -> "ABCDEF"
~~~

**True:** One request has one body of six bytes sent in the order `ABCDEF`.

**False:** The server automatically receives three requests, three JSON fields, three form parts, or three independent strings with boundaries guaranteed to be preserved by HTTP. Array sizes do not create metadata explaining "part 1/2/3".

### 2.1. Writing a Minimal POST Request

~~~java
List<byte[]> pieces = List.of(
    "Xin ".getBytes(StandardCharsets.UTF_8),
    "chào".getBytes(StandardCharsets.UTF_8),
    " Java 11".getBytes(StandardCharsets.UTF_8)
);

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.test/echo"))
    .header("Content-Type", "text/plain; charset=utf-8")
    .POST(HttpRequest.BodyPublishers.ofByteArrays(pieces))
    .build();
~~~

This is an **illustrative snippet**, requiring imports for `java.util.List`, `java.net.URI`, `java.net.http.HttpRequest`, and `java.nio.charset.StandardCharsets`; `api.example.test` is only a documentation placeholder, **not a callable endpoint**. The body content received if the server reads everything is `Xin chào Java 11`. When sending for real, choose a valid URI with appropriate access permissions and timeout.

`ofByteArrays` **does not** automatically add spaces, commas, newlines, or separators between arrays. If you want separators, put the **separator bytes** inside a data array; if you want valid JSON, serialize valid JSON before passing it.

### 2.2. Distinguishing Byte Count and Character Count

`String.length()` measures UTF-16 code units, **not** UTF-8 bytes. For example, `à` in `chào` occupies more than one UTF-8 byte. When controlling size, upload limits, and checking body length, sum `byte[].length` of the encoded data rather than character counts.

If a multi-byte Unicode character is split across the boundary of two arrays, it is still **valid in terms of byte transmission** when the bytes are reassembled in order. However, the receiver should not run `new String(chunk, UTF_8)` independently on each chunk if a character might span two chunks; it must decode as **one continuous stream**.

## 3. Choosing the Right Factory: One Array or Multiple Arrays?

| Java 11 API | Body source | When to prefer |
| --- | --- | --- |
| `BodyPublishers.ofString(text, UTF_8)` | A `String` encoded with the specified charset. | Small text/JSON, already serialized. |
| `BodyPublishers.ofByteArray(bytes)` | A single byte array. | Pre-existing binary payload. |
| `BodyPublishers.ofByteArray(bytes, offset, length)` | A slice within an array. | Want to send only `length` valid bytes from a buffer. |
| `BodyPublishers.ofByteArrays(iterable)` | Multiple byte arrays in traversal order. | Already have or actively generate body in chunks and want logical concatenation. |
| `BodyPublishers.ofFile(path)` | File contents. | Uploading a file without manually splitting into arrays. |
| `BodyPublishers.ofInputStream(supplier)` | Read from a stream provided by supplier per send attempt. | Streaming source that can be reopened on resend. |
| `BodyPublishers.fromPublisher(publisher)` | Custom `Flow.Publisher<? extends ByteBuffer>`. | Special streams/orchestration needing reactive backpressure control. |
| `BodyPublishers.noBody()` | No body. | Request needs no payload. |

All methods in the table exist in Java 11. **Do not use `BodyPublishers.concat(...)` if targeting Java 11**: that method was added in a newer Java release. `ofByteArrays` is a valid tool for joining byte arrays in version 11, but it only concatenates the **bytes you designed**—it does not combine multiple publishers or generate a multipart format.

Consideration: If the entire payload is already in one `byte[]`, `ofByteArray` is usually simpler. If there are many small segments with significant count and total size, account for allocation costs, retained references, copying, and data synchronization.

## 4. Complete Java 11 Program: POST Three Arrays, Server Receives One Body

The following program **requires no Internet**: it starts an HTTP/1.1 server on loopback `127.0.0.1` with a random port, uses the Java 11 client to send a body created from three byte arrays, and the server returns the **exact byte sequence received**. Using an internal server keeps results independent of public websites. The code uses JDK-only classes; the test server is `com.sun.net.httpserver.HttpServer` from module `jdk.httpserver`, not a framework meant by default for production applications.

Save the complete content to **`ByteArraysDemo.java`**:

~~~java
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;

public final class ByteArraysDemo {
    private ByteArraysDemo() {
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress(
                InetAddress.getByName("127.0.0.1"), 0), 0);

        server.createContext("/echo", exchange -> {
            try {
                byte[] received = exchange.getRequestBody().readAllBytes();
                exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
                exchange.sendResponseHeaders(200, received.length);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write(received);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();
        try {
            List<byte[]> chunks = List.of(
                "Xin ".getBytes(StandardCharsets.UTF_8),
                "chào ".getBytes(StandardCharsets.UTF_8),
                "Java 11".getBytes(StandardCharsets.UTF_8));

            int bytes = chunks.stream()
                .mapToInt(part -> part.length)
                .sum();

            URI uri = URI.create(
                "http://127.0.0.1:" +
                server.getAddress().getPort() + "/echo");

            HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

            HttpRequest request = HttpRequest.newBuilder(uri)
                .header("Content-Type",
                        "text/plain; charset=utf-8")
                .timeout(Duration.ofSeconds(5))
                .POST(HttpRequest.BodyPublishers.ofByteArrays(chunks))
                .build();

            HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8));

            System.out.println("chunks=" + chunks.size());
            System.out.println("payloadBytes=" + bytes);
            System.out.println("status=" + response.statusCode());
            System.out.println("echo=" + response.body());
        } finally {
            server.stop(0);
        }
    }
}
~~~

Compile and run with **JDK 11** (or a newer JDK supporting these Java 11 APIs), with the file saved as UTF-8:

~~~bash
javac -encoding UTF-8 --add-modules jdk.httpserver ByteArraysDemo.java
java --add-modules jdk.httpserver ByteArraysDemo
~~~

**Exact stdout when the system allows loopback sockets:**

~~~text
chunks=3
payloadBytes=17
status=200
echo=Xin chào Java 11
~~~

**Why 17 bytes?** The first array `"Xin "` has 4 ASCII bytes; the second array `"chào "` has 6 UTF-8 bytes (because `à` takes 2 bytes); the last array `"Java 11"` has 7 bytes. Total 4 + 6 + 7 = 17 bytes. The server does not see three separate fields; it receives a continuous sequence of bytes, then echoes it back.

**Important notes on the demo:**

1. `List.of(...)` creates a **list whose elements cannot be added or removed**, but the `byte[]` arrays inside **can still be mutated**. Do not mutate them while the request is sending.
2. `ofByteArrays(chunks)` creates the request body publisher, and `POST(...)` attaches it to the request. Building the request does not perform a network request; `client.send(...)` actually sends it.
3. `HttpClient.Version.HTTP_1_1` is set to run reliably with the test server that only supports HTTP/1.1. It does not alter body bytes. The lesson also applies to HTTP/2: array boundaries are not guaranteed to correspond to frames in the network protocol.
4. `send(...)` can throw `IOException` or `InterruptedException`; `main throws Exception` only keeps the demo concise. In real applications, handle errors per contract.
5. The server uses `readAllBytes()` to demo a tiny payload. **Do not use this approach for large or untrusted request bodies without setting limits**: a client could send huge data and exhaust memory.
6. `HttpResponse.BodyHandlers.ofString(...)` reads the **response**; it does not control how the **request** is emitted. These are two independent halves of an HTTP exchange.
7. Port `0` asks the OS to pick an available port; the program does not hard-code 8080. If the machine prohibits binding loopback, the server cannot start and full stdout will not appear.
8. Only body data is echoed; the server itself does not check how many TCP packets or HTTP chunks delivered the pieces, as that is not part of the application body contract.

## 5. Iterable and Iterator: Requests May Be Sent Multiple Times

According to Java 11's `BodyPublishers.ofByteArrays` documentation, an `Iterable<byte[]>` supplies `Iterator` instances. **Each time the HTTP client needs to send the body**, it obtains an iterator from the `Iterable`. This is especially important during authentication challenges, redirects, retries on connection errors, or client-policy resends.

Readable example:

~~~java
List<byte[]> stableChunks = List.of(
    "part-A".getBytes(StandardCharsets.UTF_8),
    "part-B".getBytes(StandardCharsets.UTF_8)
);

HttpRequest.BodyPublisher body =
    HttpRequest.BodyPublishers.ofByteArrays(stableChunks);
~~~

This is an **illustrative snippet**, requiring imports for `List`, `StandardCharsets`, and `HttpRequest`. `List` provides a fresh iterator whenever requested. If the byte data is not mutated during the request lifecycle, the publisher can replay the same body when needed. However, **being able to replay in Java does not mean Java will definitely retry**, nor that retrying is safe for every method.

### 5.1. Avoid Single-Use Sources

Do not design an `Iterable` that always returns **the same already-consumed Iterator**. Broken example:

~~~java
Iterator<byte[]> once = chunks.iterator();
Iterable<byte[]> broken = () -> once;
~~~

This is an **error illustration snippet**, assuming `chunks` is already defined. The first emission may consume all elements; subsequent attempts find the iterator at the end, yielding an empty/incomplete body or an error. The failure often surfaces only on redirects/401s, when the client attempts a resend, or when tests build two requests from the same publisher.

**Proper design:** The `Iterable` must be able to produce **a new, independent iterator** on each call and emit the same byte sequence per contract if replay is needed.

### 5.2. An Iterable Generating Data On Demand

~~~java
Iterable<byte[]> repeatable = () -> List.of(
    "alpha".getBytes(StandardCharsets.UTF_8),
    "-".getBytes(StandardCharsets.UTF_8),
    "beta".getBytes(StandardCharsets.UTF_8)
).iterator();

HttpRequest.BodyPublisher publisher =
    HttpRequest.BodyPublishers.ofByteArrays(repeatable);
~~~

This is an **illustrative snippet**. Each time `iterator()` runs, the lambda creates new arrays in the example; the logical content remains `alpha-beta`. With real data, an iterator can read from a source in chunks, but ensure the source can be reopened when the HTTP client creates a subsequent subscription.

**Do not** implement a lazy iterator backed by a closed file descriptor/DB cursor or an un-reopenable stream, assuming the publisher will always have exactly one subscription.

### 5.3. Mutability and Consumption Timing

Do not assume `ofByteArrays` **copies all arrays when the publisher is created**. Data may be pulled at send time. A safe pattern for small payloads is to **take a byte snapshot** before passing to the publisher:

~~~java
List<byte[]> immutableSnapshotOfBytes = sourceChunks.stream()
    .map(byte[]::clone)
    .collect(java.util.stream.Collectors.toUnmodifiableList());
~~~

This is an **illustrative snippet**, where `sourceChunks` is a `List<byte[]>` with non-null elements; `Collectors.toUnmodifiableList()` exists since Java 10 and runs on Java 11. The copy isolates the arrays from code modifying `sourceChunks`, though you must still **not mutate the arrays placed in the publisher**. Do not call this list strictly "deeply immutable": the `byte[]` elements remain mutable to any code holding a reference.

If data comes from multiple threads, avoid mutating the list, replacing elements, or reusing backing arrays while the request is incomplete. For large data streams, copying everything is not always appropriate; instead, use clear ownership or a supplier opening a fresh source per send attempt.

## 6. Request Body Has One Byte Order; Arrays Are Not Network Boundaries

With `ofByteArrays`:

~~~text
Iterable<byte[]> -> Iterator -> byte[] A -> byte[] B -> byte[] C
                                 \          |          /
                                  \         |         /
                                   ---- HTTP body ----
                                             |
                            HTTP Client + HTTP framing
                                             |
                                      Network/proxy
                                             |
                                   Server reads body
~~~

**There is no guarantee** each `byte[]` corresponds to one `InputStream.read()` call on the server. On HTTP/1.1, the client may use chunked framing when total length is unknown; on HTTP/2, data moves through frames. These boundaries serve transport and **are not application data delimiters**. Any proxy or network layer may split or coalesce data chunks.

For example, to send three lines, you must insert newlines:

~~~java
List<byte[]> lines = List.of(
    "first\n".getBytes(StandardCharsets.UTF_8),
    "second\n".getBytes(StandardCharsets.UTF_8),
    "third\n".getBytes(StandardCharsets.UTF_8)
);
~~~

The server receives the body `first\nsecond\nthird\n` because **newlines are in the source bytes**, not because each array is automatically separated by a newline.

If the format requires per-record lengths, design application framing yourself (e.g., length-prefix with bounds checking, newline-delimited NDJSON, or standard multipart). Multiple byte arrays alone carry no record structure.

## 7. Content-Length, Transfer Encoding, and Unknown Length

`BodyPublisher.contentLength()` describes the **byte count of the entire body** when known precisely, or a negative value when the length is unknown. This is the publisher's contract; it is **not** the size of an individual array and **not** a String character count.

The Java 11 documentation does not promise that `ofByteArrays` sums all bytes before subscribing to the iterator; it is an `Iterable` capable of generating data on demand. Therefore, do not design systems assuming `ofByteArrays` always provides a fixed `Content-Length`.

On HTTP/1.1, when the body length is unknown, the HTTP Client may use `Transfer-Encoding: chunked`. On HTTP/2, data flows in frames/streams and **has no HTTP/1.1 chunked transfer-encoding header**. Both mechanisms can deliver the **same body bytes** to the application server.

**Do not guess and manually set `Content-Length`** when using the standard HTTP Client. Some protocol headers may be restricted because the implementation manages them; an incorrect `Content-Length` can fail the request or leave the server waiting for missing or extra bytes. If a fixed byte length is required, use a fixed-body API or implement a publisher with an exact length contract.

### 7.1. Comparing Known and Unknown Lengths

~~~java
byte[] one = "abc".getBytes(StandardCharsets.UTF_8);

HttpRequest.BodyPublisher fixed =
    HttpRequest.BodyPublishers.ofByteArray(one);

HttpRequest.BodyPublisher many =
    HttpRequest.BodyPublishers.ofByteArrays(
        List.of(one, new byte[]{(byte) 'd'}));
~~~

This is an **illustrative snippet**. `fixed.contentLength()` can report `3` because the array has a fixed size; `many` has an `Iterable` source so you should not rely on a fixed value before sending. Even so, the **logical content** of `many` is the four bytes `abcd`.

If providing your own `Flow.Publisher<ByteBuffer>` and you know for sure the byte count is `n > 0`, Java 11 has `BodyPublishers.fromPublisher(publisher, n)`. The value `n` must be **exact** and invariant across calls; if the publisher emits fewer or more bytes, the request may fail or stall depending on the implementation/situation. Use the overload without length when unknown in advance. Do not trade correctness just to "force" a `Content-Length` header.

## 8. Multiple Data Parts Do Not Automatically Become multipart/form-data

**Distinguish two meanings of "multi-part":**

- **Multiple `byte[]` in `ofByteArrays`:** merely pieces of **one continuous body**. There are no MIME headers, field names, boundaries, or filenames.
- **`multipart/form-data`:** an **application body format** with boundaries, per-part headers, part contents, and a closing marker following MIME/HTTP rules. It is still sent as **one HTTP request body**, but with internal structure.

Here is an example of a multipart body with **one text field**:

~~~text
--BOUNDARY_EXAMPLE
Content-Disposition: form-data; name="note"
Content-Type: text/plain; charset=utf-8

Xin chào
--BOUNDARY_EXAMPLE--
~~~

The block above only aids reading the structure; **actual bytes** use standard `\r\n` characters at MIME boundaries, not just `\n` newlines as rendered in plain text.

Java 11 snippet illustrating byte structure for one part:

~~~java
String boundary = "boundary-" + java.util.UUID.randomUUID();
String value = "Xin chào";
byte[] prefix = (
    "--" + boundary + "\r\n" +
    "Content-Disposition: form-data; name=\"note\"\r\n" +
    "Content-Type: text/plain; charset=utf-8\r\n" +
    "\r\n").getBytes(StandardCharsets.UTF_8);
byte[] data = value.getBytes(StandardCharsets.UTF_8);
byte[] suffix = (
    "\r\n--" + boundary + "--\r\n"
).getBytes(StandardCharsets.UTF_8);

HttpRequest request = HttpRequest.newBuilder(uri)
    .header("Content-Type",
        "multipart/form-data; boundary=" + boundary)
    .POST(HttpRequest.BodyPublishers.ofByteArrays(
        List.of(prefix, data, suffix)))
    .build();
~~~

This is an **illustrative snippet**, where `uri` is a valid HTTPS URI and imports for `HttpRequest`, `List`, `StandardCharsets` are needed. The actual data consists of the bytes `prefix + data + suffix`, with the boundary declared in the header. This covers only one text field; **file uploads or multiple fields** require additional parts with `Content-Disposition`, `filename` (if applicable), `Content-Type`, standard termination, and proper escaping/validation.

With multipart constructed from user input, guard against **boundary collisions** in content, CRLF/header injection from field names/filenames, size limit breaches, and sensitive file leaks. Use a maintained HTTP client library with multipart support when formats get complex; Java 11's `java.net.http.HttpClient` does not auto-generate form-data just from using `ofByteArrays`. Avoid building multipart for binary files via arbitrary String concatenation, as that can corrupt data.

**If you only need JSON:** serialize **one valid JSON document**, set `Content-Type: application/json`, and emit JSON bytes. Do not imagine that three arrays `{"a":`, `1,`, `"b":2}` become three independent HTTP fields; they merely concatenate into one JSON document if the concatenation is actually valid.

## 9. UTF-8, Binary Data, and Data Boundaries

`ofByteArrays` emits **bytes in exact order**, without re-encoding Strings or checking whether the body is valid for the `Content-Type`. Therefore:

- Text: encode using `StandardCharsets.UTF_8` when creating each `byte[]`; match `charset=utf-8` if the media type requires a charset.
- Binary (PNG, ZIP, protobuf, etc.): pass bytes verbatim, do not convert casually through `String`.
- JSON: requires a serializer producing valid JSON syntax and charset, with appropriate schema/validation.
- Form-url-encoded: must encode `application/x-www-form-urlencoded` properly, not merely join raw keys and values.
- Multipart: must construct boundaries and parts per format, as shown in the previous section.
- Compressed content: `Content-Encoding: gzip` means the **actual body bytes are a gzip stream**; multiple uncompressed byte arrays do not become gzip automatically.

Example of splitting a UTF-8 payload **by bytes**, even mid-way through a multi-byte character:

~~~java
byte[] utf8 = "Tiếng Việt".getBytes(StandardCharsets.UTF_8);
byte[] left = java.util.Arrays.copyOfRange(utf8, 0, 3);
byte[] right = java.util.Arrays.copyOfRange(utf8, 3, utf8.length);
List<byte[]> chunks = List.of(left, right);
~~~

This is an illustrative snippet. Concatenating `left` then `right` reconstructs `utf8` exactly. Yet if one side decodes `left` and `right` separately, it can produce replacement characters because a code point was split in half; the server should decode over **the full body or a stateful streaming decoder**.

When using a reusable byte buffer after reading from a file/socket:

~~~java
byte[] scratch = new byte[4096];
int n = input.read(scratch);
if (n > 0) {
    byte[] valid = java.util.Arrays.copyOf(scratch, n);
    pieces.add(valid);
}
~~~

This is an **illustrative snippet** with `input` as an `InputStream`, `pieces` as a valid collection, and `IOException` handled. Only the first `n` bytes are new data from that read call; copying is required because `scratch` will be overwritten on the next read. **Do not** add the same `scratch` reference repeatedly to the list while mutating it: when the client sends, multiple chunks would point to the last read's contents, causing repetition and corruption.

For large files, copying all chunks into a list can still consume RAM proportional to the entire file size. In that case `ofFile`, `ofInputStream`, or a streaming publisher with proper backpressure is better.

## 10. Backpressure and Flow: Knowing Responsibility Boundaries

`HttpRequest.BodyPublisher` extends `Flow.Publisher<ByteBuffer>`. When sending, the HTTP Client registers a subscriber, requests (`request(n)`) items according to consumption capacity, receives `onNext`, and finishes via `onComplete`/`onError` per the `Flow` contract.

With `BodyPublishers.ofByteArrays`, the **Flow protocol** part is handled by the JDK implementation. Your job is to create an iterable that:

1. Supplies valid iterators and does not generate unbounded payloads out of control.
2. Emits no null elements and does not mutate bytes after handing them to the publisher.
3. Does not hold locks/resources and block indefinitely inside `iterator/next`.
4. Can replay content from the beginning if the HTTP client needs a new subscription.
5. Controls total size, source data errors, and request lifecycle.

**Do not mistake "having an Iterable" for automatic async/backpressure at all layers.** For instance, a `List<byte[]>` already holds the entire payload in RAM before sending. The publisher can emit data per subscriber demand, yet the memory used to prepare the list is already allocated.

For large data streams or asynchronous producers, `BodyPublishers.fromPublisher(Flow.Publisher<? extends ByteBuffer>)` can be an advanced solution. When implementing your own `Publisher`, strictly follow Reactive Streams/`Flow`: do not emit beyond demand, handle cancel, errors, terminal signals, repeated requests, and ownership of each `ByteBuffer`. Do not implement a custom publisher just to join three simple Strings.

## 11. Retries, Redirects, Authentication, and Idempotency

An important principle since JDK 11: if a request must be re-sent, the HTTP Client can register a new subscription and expect the body publisher to reproduce **the exact same content**. `ofByteArrays` invokes the iterable once per body transmission; this makes replayability a data design concern, not merely an API detail.

However, **replayability ≠ retry safety**:

- `GET`/`HEAD` under standard semantics are generally safe/idempotent when the API obeys the contract.
- `PUT` and `DELETE` are defined as idempotent by HTTP semantics, yet can still have observable side effects in real systems.
- `POST` is typically **not idempotent**. If the server processed it and the network fails before receiving the response, resending can create duplicate transactions.
- Redirects may change method/URI depending on status and policy. The HTTP client is not necessarily permitted to replay the body in every scenario.
- Authentication challenges can also trigger multiple send attempts or multiple subscriptions; custom one-shot sources fail easily.
- App-level retries should have a **timeout/deadline**, backoff, max attempts, transient error detection, and an **idempotency key** when supported by the API server.

**Do not write a blind loop "catch IOException → retry POST forever".** Even if body data can be reproduced identically, that does not prove the business operation can repeat safely. Separate two questions: *Can I reproduce the body bytes?* and *If the request is processed twice, is the business outcome safe?*

If sensitive data is involved, never log raw bodies or tokens to debug replays; log controlled, useful metadata such as byte count, payload type, request ID, and error code.

## 12. Timeouts, I/O Errors, and Resource Lifecycle

A POST request with a multi-array body can still time out, be canceled, receive 4xx/5xx from the server, or lose network connectivity mid-transfer. In Java 11:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(5))
    .build();

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(15))
    .POST(HttpRequest.BodyPublishers.ofByteArrays(pieces))
    .build();

try {
    HttpResponse<Void> response =
        client.send(request, HttpResponse.BodyHandlers.discarding());
    if (response.statusCode() / 100 != 2) {
        reportStatus(response.statusCode());
    }
} catch (java.io.IOException e) {
    reportIoFailure(e);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    reportInterrupted(e);
}
~~~

This is an **illustrative snippet**, assuming `uri`, `pieces`, and `report...` methods are defined; requires imports for `HttpClient`, `HttpRequest`, `HttpResponse`, `Duration`. When running for real, distinguish errors **before receiving a response** from 4xx/5xx statuses **already received**; do not turn every status != 200 into an `IOException`.

`sendAsync` returns a `CompletableFuture<HttpResponse<T>>`; you must manage completion, exceptions/cancellation, timeouts, and byte-source ownership. Do not assume calling `cancel(true)` immediately guarantees the server received zero bytes; part of the request may already have been transmitted and processed.

**When the iterator throws an error:** e.g., reading a corrupted file on the tenth chunk, transmission may fail after the server has already received earlier chunks. Server design must validate the complete body before committing if the contract requires atomicity. If the client uploads large data, consider streaming with framing, checksums, quotas, and server-side transactions/staging.

## 13. Proper Testing: Proving Byte Order and Edge Cases

Unit/integration tests must verify that the body received by the server has **no automatic delimiters** and preserves order. Test matrix:

| Case | Input | What must be true |
| --- | --- | --- |
| Three short arrays | `[AB], [C], [DEF]` | Body is `ABCDEF`, total 6 bytes. |
| Empty array in middle | `[AB], [], [CD]` | Body is `ABCD`; no automatic separator inserted. |
| Empty Iterable | No arrays | Empty body; no bytes added automatically. |
| UTF-8 Vietnamese | Arrays forming `Xin chào` | Server decodes UTF-8 properly over whole body. |
| Character split across 2 arrays | Split UTF-8 bytes mid-code point | After concatenation, decoder still reads accurately. |
| Reused array | Producer mutates a `byte[]` after storing in list | Test must catch unstable data; copying/ownership required. |
| Multiple sends | Same Iterable used for a new request | Fresh iterator emits identical bytes, if replayable by design. |
| HTTP/1.1 chunked | Multiple arrays, total length unknown | Server still processes **one** body; network chunks are not form parts. |
| Mid-stream failure | Iterator reads source then throws exception | Client fails; does not swallow error or commit partial data. |
| Redirect/401 | Request may need replay | Behaves per policy; do not use one-shot iterable. |

### 13.1. JUnit Jupiter Integration Test with Local Test Server

The following test requires **JUnit Jupiter 5.x compatible with JDK 11**, module `jdk.httpserver`, and Maven/Gradle test runner configuration. This is a complete test class placed in **`ByteArraysIntegrationTest.java`** once those dependencies are configured. No public Internet calls are made:

~~~java
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ByteArraysIntegrationTest {
    @Test
    void partsArriveAsOneOrderedBody() throws Exception {
        AtomicReference<byte[]> received = new AtomicReference<>();
        HttpServer server = HttpServer.create(
            new InetSocketAddress(
                InetAddress.getByName("127.0.0.1"), 0), 0);

        server.createContext("/test", exchange -> {
            try {
                received.set(exchange.getRequestBody().readAllBytes());
                byte[] reply = "ok".getBytes(StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(200, reply.length);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write(reply);
                }
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            URI uri = URI.create(
                "http://127.0.0.1:" +
                server.getAddress().getPort() + "/test");

            HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(2))
                .build();

            List<byte[]> parts = List.of(
                "AB".getBytes(StandardCharsets.UTF_8),
                new byte[0],
                "CD".getBytes(StandardCharsets.UTF_8));

            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .POST(HttpRequest.BodyPublishers.ofByteArrays(parts))
                .build();

            HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());

            assertEquals(200, response.statusCode());
            assertArrayEquals(
                "ABCD".getBytes(StandardCharsets.UTF_8),
                received.get());
        } finally {
            server.stop(0);
        }
    }
}
~~~

The test verifies the server receives `ABCD`, not `AB|CD`, and no bytes are auto-generated for the empty array. Do not claim this test proves H2 or exercises all network protocols; it uses local H1.1 to test the **body byte contract**. Add H2 tests with an H2-capable server when the real project requires multi-protocol compatibility.

### 13.2. Replay Tests Should Verify Bytes, Not Just Iterator Call Counts

When designing an `Iterable` that generates chunks on demand, add a test sending **two separate requests** using the reusable publisher and compare the bytes the server receives in both attempts. Do not only check how many times `iterator()` was invoked, because the client may cancel/retry depending on circumstances. The meaningful check is that **every successful request produces the exact same body per contract**.

## 14. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking three `byte[]` are three HTTP parts | Server does not know array boundaries. | Add standard framing: JSON/NDJSON/length-prefix/valid multipart schema. |
| Using `Content-Type: multipart/form-data` without boundaries | Server fails to parse. | Create MIME parts and matching boundary header, or use a multipart library. |
| Using an already-consumed Iterator for all attempts | Resend lacks or loses data. | Iterable must supply fresh iterators, source must be replayable. |
| Mutating `byte[]` after creating publisher or while sending | Corrupt body, race, and repeated data. | Take snapshots/ownership, do not mutate emitted chunks. |
| Using a 4096-byte buffer when only 137 bytes were read | 3959 stale/garbage bytes get sent. | Take only actual `n` bytes, copy if buffer will be reused. |
| Thinking each array's size is preserved over the network | Server reads chunks of different sizes. | Parse by body format, not by `read()` call count. |
| Using `String.length()` as UTF-8 `Content-Length` | Wrong byte length with Unicode. | Use `getBytes(UTF_8).length` or suitable body publisher. |
| Manually injecting `Transfer-Encoding` to "enable streaming" | Conflicts with client-managed framing. | Let HTTP Client select framing, observe when needed. |
| Setting `Content-Type: application/json` then joining invalid JSON fragments | Server rejects body. | Serialize into one valid JSON document. |
| Calling `new String(chunk, UTF_8)` on each byte chunk | Easily breaks multi-byte UTF-8 characters. | Decode after joining or use a streaming decoder. |
| Collecting an entire large file into `List<byte[]>` | Memory scales with file size, OOM risk. | Use `ofFile`/`ofInputStream`/suitable streaming publisher. |
| Writing a custom Flow publisher ignoring demand | Breaks backpressure, protocol errors/memory blowup. | Obey `Flow` or use built-in publishers. |
| Retrying POST on timeout without idempotency | Can create duplicate transactions. | Bounded retries with idempotency contract. |
| Thinking `BodyHandlers.ofByteArray` is a publisher | Confused request/response directions. | `BodyPublishers` sends, `BodyHandlers` receives. |
| Using `BodyPublishers.concat` in Java 11 | Method does not exist in JDK 11 target. | Use `ofByteArrays` if source is multiple byte arrays. |
| Logging entire payload on upload error | Leaks sensitive data. | Log safe metadata and error category. |

## 15. Process for Designing Multi-Part Bodies in Applications

When sending a body composed of multiple data segments, make decisions in order:

1. **Determine server format:** text, JSON, `multipart/form-data`, binary protocol, or record stream? Do not decide based solely on the Java API.
2. **Determine byte content:** UTF-8/binary encoding, separators, framing, hash/checksum, file metadata, and schema.
3. **Determine source:** one existing `byte[]`, multiple `byte[]`, file, reopenable `InputStream`, or reactive producer?
4. **Determine limits:** total bytes, chunk count, max chunk size, memory budget, timeouts, and cancellation.
5. **Determine replayability:** can each resend produce identical bytes; do we need snapshot stability and protection against array mutation?
6. **Determine HTTP framing:** let `HttpClient` manage `Content-Length`, chunked transfer, or H2 frames; enforce length only when certain.
7. **Determine retry safety:** is the operation idempotent; is there an idempotency key and server-side deduplication?
8. **Send and handle response:** separate HTTP status from connection errors and read the response body with an appropriate `BodyHandler`.
9. **Test offline:** use a test server receiving all bytes and assert content, including empty arrays and Unicode.
10. **Real integration tests:** only when real server/proxy environments are available, compare byte count, content type, schema, timeouts, and errors across multiple requests.

For small text payloads, `ofString(text, UTF_8)` is usually clearer. For fixed binary payloads, `ofByteArray` is concise. For small chunks already available or reproducible, `ofByteArrays` expresses intent accurately. For large files, prefer `ofFile` or controlled streaming instead of bloating memory with a list of all chunks.

## 16. Practice Exercises with Guided Answers

**Exercise 1 — byte count:** Given `List.of("A".getBytes(UTF_8), "à".getBytes(UTF_8), "B".getBytes(UTF_8))`. How many bytes does the sent body have? **Answer:** 1 + 2 + 1 = 4 bytes, representing the text `AàB` when decoded completely as UTF-8.

**Exercise 2 — delimiters:** With three arrays `"A"`, `"B"`, `"C"`, does the server automatically see three lines? **No.** The body is `ABC`. To get three lines, create `"A\n"`, `"B\n"`, `"C\n"` or use the specified framing.

**Exercise 3 — single-use source:** An `Iterable` returns the same exhausted `Iterator` after the first POST. What happens on the second request? Design an `Iterable` returning a fresh iterator every time, and prove via test that identical bytes are received.

**Exercise 4 — multipart:** Compare `List.of(fileChunk1, fileChunk2)` with a two-part MIME multipart body. Why are two byte arrays not enough for the server to know filename and field name? **Hint:** missing `Content-Disposition`, boundaries, and MIME header/CRLF structure.

**Exercise 5 — UTF-8:** Split a byte inside the character `ế`. Why might decoding each chunk twice fail, whereas concatenating bytes before decoding succeeds? Write a test using `StandardCharsets.UTF_8` and `Arrays.copyOfRange`.

**Exercise 6 — final chunk:** An `InputStream` uses an 8192-byte buffer, and the final read gets only 11 bytes. Fix the code to add only those 11 bytes to the `Iterable` without keeping a reference to the scratch array that gets overwritten.

**Exercise 7 — retry:** An order-creation POST API received bytes, yet the client timed out before receiving the response. Can it retry automatically? **Only if** an appropriate idempotency contract exists or safety is established; a replayable body alone is not enough.

**Exercise 8 — choosing a factory:** For a 4 GB file, explain why you should not pre-create millions of byte arrays just to use `ofByteArrays`. Propose `ofFile`/`ofInputStream` or a streaming publisher and list resource limits.

## 17. Official References and Takeaways

- [Java SE 11 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): signature `ofByteArrays(Iterable<byte[]>)`, standard publishers, and note on fresh iterators per attempt.
- [Java SE 11 — HttpRequest.BodyPublisher](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html): `Flow.Publisher<ByteBuffer>`, subscriptions, resends, and `contentLength()`.
- [Java SE 11 — HttpRequest](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html): builder attaching request bodies to POST/PUT and other methods.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): `send`, `sendAsync`, timeouts, and responses.
- [RFC 7578 — multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578): boundary structure and form parts (when multipart is truly required).
- [JEP 321 — HTTP Client API](https://openjdk.org/jeps/321): standardizing HTTP Client in JDK 11.

**Takeaway:** `ofByteArrays` creates a **continuous byte body** from multiple arrays; byte order matters, and array boundaries do **not** become HTTP/multipart boundaries. When the client needs to resend, the `Iterable` must supply a fresh iterator with the same data; whether to retry is a **separate business decision**. Choose the right charset/`Content-Type`, bound memory, and verify what the server actually receives instead of relying on assumptions about packets or chunks.