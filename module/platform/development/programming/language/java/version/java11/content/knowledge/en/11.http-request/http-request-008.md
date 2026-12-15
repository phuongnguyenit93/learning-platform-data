# `expectContinue` and Uploading Large Payloads with HTTP Requests (Java 11+)

## Objective

Sending an HTTP request carrying a **large body** differs from sending a small JSON payload: the application may need to read a file from disk, transfer hundreds of MBs or multiple GBs, and the server might reject the request based solely on **headers** (such as insufficient permissions, wrong media type, or exceeding limits). If the client immediately streams the entire body before realizing the server rejected it, unnecessary bandwidth and time are wasted.

Since Java 11, `java.net.http.HttpRequest.Builder.expectContinue(true)` lets you request the **HTTP `100 Continue`** mechanism, aiming to receive initial server approval before transmitting the request body. Combined with `HttpRequest.BodyPublishers.ofFile(...)` or `ofInputStream(...)`, applications can upload large payloads without having to hold all data on the heap.

After this lesson, you will be able to:

- Understand the two-step **send headers → wait for initial response → send body** flow when `expectContinue` is enabled, and distinguish `100 Continue` from the final HTTP status.
- Properly use `.expectContinue(true)`, `.POST(BodyPublishers.ofFile(path))`, and `BodyPublishers.ofInputStream(supplier)`.
- Recognize when `expectContinue` helps avoid unnecessary uploads and when it can add latency.
- Design large file uploads using **streaming, timeouts, error handling, and retry/idempotency policies**.
- Run a Java 11 program that starts an internal HTTP server to test a request with a 256 KiB body.

**Versions:** the core APIs covered in this lesson have been available since Java 11 and remain supported in modern Java releases. Neither experimental APIs nor approaches tied to superseded HTTP libraries are used.

## 1. What Problem Does HTTP `100 Continue` Solve?

An HTTP request can consist of a **request line, headers, and body**. For large uploads, the server can sometimes determine from the headers alone that it does not want to accept the body.

For example:

- Invalid authentication header: the server may return HTTP `401 Unauthorized` or `403 Forbidden`.
- Declared body too large: the server may return HTTP `413 Content Too Large`.
- `Expect` mechanism unsupported by the server: HTTP `417 Expectation Failed` may occur.
- Server allows the client to proceed: the server returns an **informational `100 Continue` response**.

An ideal HTTP/1.1 exchange with `expectContinue` enabled:

```text
Client                               Server
  | POST /upload HTTP/1.1              |
  | Expect: 100-continue               |
  | Content-Type: application/octet-stream
  | Content-Length: ...                 |
  |----------------------------------->|
  |             100 Continue           |
  |<-----------------------------------|
  |        Request body (stream)       |
  |===================================>|
  |             200 OK                 |
  |<-----------------------------------|
```

The server can also return a **final response** right at the headers stage:

```text
Client                               Server
  | POST /upload + headers             |
  | Expect: 100-continue               |
  |----------------------------------->|
  |       413 Content Too Large        |
  |<-----------------------------------|
  |   (no need to transfer full body)  |
```

Both diagrams describe **protocol capabilities**, not a guarantee that every server or proxy responds this way. The application can only request the mechanism; it **cannot force** early rejection, does not guarantee zero body bytes are ever transmitted under all circumstances, and is not an authentication mechanism.

### `100` Is an Interim Response

- **`100 Continue`** belongs to HTTP **1xx (informational)** responses. It indicates the receiver can proceed with receiving the body, **not that the upload succeeded**.
- The server may still return **4xx/5xx** after receiving the body—for example, if the data fails business validation.
- `HttpClient.send(...)` and `sendAsync(...)` return an `HttpResponse` representing the **final response**, not status `100`, merely because the request enabled `expectContinue`.
- Consider an upload successful only when the **final status, response body, and server API contract** confirm it. For critical systems, consider checksums, upload IDs, and verification of stored content.

## 2. Configuring `expectContinue` in Java 11

Correct call via `HttpRequest.Builder`:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(30))
        .expectContinue(true)
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofFile(file))
        .build();
```

This is an **illustrative snippet**, requiring `URI uri`, `Path file`, and importing `java.net.http.HttpRequest` and `java.time.Duration`; `ofFile` can throw `FileNotFoundException` while creating the publisher, and sending can fail with I/O errors.

Key points:

- `expectContinue(true)` is **disabled by default** if unconfigured. Passing `false` or omitting the call will not request the `100 Continue` sequence.
- Per the Java 11 Javadoc, when enabled, the client **asks** the server to send a **final error response or `100 Continue` before the body**. The request's publisher is **not activated before receiving an appropriate interim/initial response** under this contract.
- Use the builder API to enable `Expect: 100-continue`; do not add an `Expect` header manually. Some HTTP headers are managed by the client and cannot be set arbitrarily by the application.
- `timeout(...)` in the example is a **request-level** timeout; `HttpClient.Builder.connectTimeout(...)` handles establishing a new connection separately. Set reasonable timeouts, but do not assume this setting replaces all server-side processing time limits.
- `BodyPublisher` produces the outgoing byte stream. Enabling `expectContinue` **does not make the body smaller** and does not compress data.

You can read the setting packaged into the request with:

```java
boolean enabled = request.expectContinue(); // true
```

This method returns the state requested on the `HttpRequest`; **it does not prove the server actually sent `100 Continue` or which connection was used**.

## 3. Choosing a BodyPublisher for Large Payloads

`HttpRequest.BodyPublishers` provides multiple ways to create a request body. This choice is **just as important** as the `expectContinue` flag.

| Publisher | Data Source | Memory / Length Characteristics |
| --- | --- | --- |
| `BodyPublishers.ofString(text)` | String already in RAM | Useful for small bodies; unsuitable for turning a multi-GB file into a String |
| `BodyPublishers.ofByteArray(bytes)` | Byte array already in RAM | Simple to use, but array size scales with the entire body |
| `BodyPublishers.ofFile(path)` | File at `Path` | Publisher reads the file while sending, avoiding loading the entire file into a byte array yourself; length can be determined from the file |
| `BodyPublishers.ofInputStream(supplier)` | Stream opened on demand | Reads incrementally from a stream; supports non-file sources; length is usually unknown upfront |
| `BodyPublishers.fromPublisher(publisher, length)` | Custom `Flow.Publisher<ByteBuffer>` | When fine-grained Flow/emission control is truly needed and exact length is known; more complex to implement |

All APIs in the table are present in Java 11 per official documentation. Pick the method matching where the data lives instead of creating a huge intermediate `byte[]` or `String` just to send it.

### `ofFile(path)`: Reasonable Default for Large Files

```java
HttpRequest.BodyPublisher publisher =
        HttpRequest.BodyPublishers.ofFile(file);
```

This is an illustrative snippet assuming an existing `Path file`; it requires importing `HttpRequest` and handling file-open errors. It allows the client to **stream-read and send from the file**, though it does not mean "zero RAM used"—there are still internal buffers, client state, TLS, responses, and concurrent tasks.

Specifically:

1. The file must exist and be readable. File-not-found or I/O errors can still occur.
2. **Do not modify or delete the file while the request is sending.** Changing data between the moment the publisher determines length and when it emits the body can corrupt, truncate, or fail the request.
3. For very large files, bound concurrent uploads. Merely using a streaming body publisher does not automatically keep total heap, sockets, disk I/O, and bandwidth small.
4. Do not guess and manually set `Content-Length` or `Transfer-Encoding`; let the client/publisher manage framing per protocol and known length.
5. `ofFile` transmits **the file's raw bytes**; it does not wrap them in `multipart/form-data`. If the endpoint requires multipart with boundaries and form fields, you must construct a publisher matching that format.

### `ofInputStream(supplier)`: When the Source Is a Data Stream

If the source can be reopened on demand:

```java
HttpRequest.BodyPublisher publisher =
        HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                return Files.newInputStream(file);
            } catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
        });
```

This is an **illustrative snippet**, requiring `Path file` and importing `java.nio.file.Files`, `java.io.IOException`, `java.io.UncheckedIOException`, and `java.net.http.HttpRequest`. Because `Supplier` does not declare checked exceptions, the example wraps it in `UncheckedIOException`.

**Why a Supplier instead of taking a pre-opened InputStream?**

- The publisher might only be asked to begin emitting the body **after the `100 Continue` stage**.
- An HTTP request may sometimes need to **replay the body** due to redirects, authentication challenges, or appropriate retry logic. Under the `BodyPublisher` contract, a resend can create a new subscription.
- The supplier should be able to return a **fresh `InputStream`, readable from the beginning and yielding the same data**, for replay requests if business rules allow. Never share a single already-consumed stream across invocations.
- For **non-replayable** sources (camera/live stream/consumed queue), explicitly design redirect, authentication, and retry policies. Never assume `HttpClient` can always replay the body or that retries will succeed.

`ofInputStream` typically reports an **unknown content length**, so framing depends on the HTTP version/transport. On HTTP/1.1 it may use chunked transfer encoding; on HTTP/2 it uses DATA frames. Do not force an unfounded `Content-Length`.

## 4. Runnable Java 11 Program: Uploading 256 KiB via `100-continue`

The example starts an HTTP server at `127.0.0.1` on an ephemeral port; creates a 256 KiB test file in **32 blocks of 8 KiB each**; sends the file with `expectContinue(true)` and `BodyPublishers.ofFile(...)`. The server reads in chunks and replies with the actual number of bytes received.

No Internet, tokens, or external APIs are needed. This is a **test of client behavior and body transmission**, not a production upload system with authentication or durable storage.

**File: `ExpectContinueUploadDemo.java`** — Java 11+

```java
import com.sun.net.httpserver.HttpServer;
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
import java.time.Duration;
import java.util.Arrays;

public class ExpectContinueUploadDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("upload-demo-", ".bin");
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/upload", exchange -> {
            long received = 0;

            try (InputStream in = exchange.getRequestBody()) {
                byte[] buffer = new byte[8192];
                int size;
                while ((size = in.read(buffer)) != -1) {
                    received += size;
                }
            }

            byte[] reply = ("received=" + received)
                    .getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(200, reply.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(reply);
            }
        });

        try {
            byte[] block = new byte[8192];
            Arrays.fill(block, (byte) 'A');

            try (OutputStream out = Files.newOutputStream(file)) {
                for (int i = 0; i < 32; i++) {
                    out.write(block);
                }
            }

            server.start();

            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();

            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/upload");

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(20))
                    .expectContinue(true)
                    .header("Content-Type",
                            "application/octet-stream")
                    .POST(HttpRequest.BodyPublishers.ofFile(file))
                    .build();

            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            System.out.println(
                    "expectContinue=" + request.expectContinue());
            System.out.println("status=" + response.statusCode());
            System.out.println("body=" + response.body());
        } finally {
            server.stop(0);
            Files.deleteIfExists(file);
        }
    }
}
```

Run in the folder containing the file with JDK 11 or later:

```bash
javac -encoding UTF-8 ExpectContinueUploadDemo.java
java ExpectContinueUploadDemo
```

If using a newer JDK and you want to verify Java 11 compatibility:

```bash
javac --release 11 -encoding UTF-8 ExpectContinueUploadDemo.java
java ExpectContinueUploadDemo
```

**Verified actual stdout:**

```text
expectContinue=true
status=200
body=received=262144
```

Testing confirmed compilation succeeds with `javac --release 11` and runs on a modern JDK, receiving exactly **262,144 bytes** (32 × 8,192). `HttpServer` belongs to the JDK module `jdk.httpserver`, not a Maven library. That module must be present in the JDK/runtime environment being used.

### Step-by-Step Explanation

1. `Files.createTempFile(...)` creates a temporary file; the loop writes 8 KiB blocks without building a 256 KiB array to upload.
2. The embedded `HttpServer` on loopback reads the request body via `InputStream.read(byte[])`, counts received bytes, and returns a short string.
3. `HttpClient.Version.HTTP_1_1` keeps the demo focused on HTTP/1.1 behavior. It does not simulate a public/TLS server with proxies, redirects, or auth.
4. The request enables `expectContinue(true)` and uses `ofFile(file)`. The client can run the wait-for-continue mechanism before emitting the body.
5. `client.send(...)` waits for the final response consumed via `BodyHandlers.ofString(...)`. The `status=200` result is the **final response**, not `100 Continue`.
6. `request.expectContinue()` only displays the configured setting. **The example does not prove via stdout that the server sent an actual `100 Continue` packet on the wire**; verifying that detail requires protocol logs, tracing, or appropriate monitoring tools.
7. `finally` stops the server and deletes the temp file; the Java 11 code does not call `client.close()` because that lifecycle API was added in Java 21 and does not exist in the Java 11 target.

**Note:** the demo server accepts every body to ensure deterministic output. Testing early server rejection, auth failures, or oversized payloads are separate cases; do not infer from this stdout that the client saved bandwidth.

## 5. When Is Enabling `expectContinue` Useful?

### More Useful When

- The body is large and **the chance of header-based rejection is significant**: checking tokens, permissions, content type, quotas, or declared size.
- The endpoint is confirmed to **support `Expect: 100-continue`** or has a clear early error-response policy.
- The network link has limited bandwidth or transmitting a large payload carries meaningful cost.
- Most content already resides in a file/stream and can be emitted lazily without pre-reading.

When the client sends headers first, the server gets a chance to reject early **before** the publisher reads/emits the body. This can reduce unnecessary uploads, though it does not guarantee zero bytes are ever sent or zero overhead incurred.

### Not Always Beneficial When

- Requests are very small; adding a wait step can increase latency without meaningful savings.
- Servers/proxies handle `Expect` inconsistently, stall, or do not send the expected response.
- The backend almost always accepts the body, so initial confirmation rarely saves bandwidth.
- The application uses special protocols, live streaming, or servers that do not support the handshake.

**Measure on the actual path** including the HTTP client, proxies/CDNs/load balancers, and server, rather than assuming better performance.

## 6. What Must the Server Do to Support Early Rejection?

The HTTP receiver should separate **header evaluation** from **body processing**:

1. Read the request line and headers.
2. Validate what can be known immediately: credentials, permissions, `Content-Type`, `Content-Length` if present, and quota/size policy.
3. If unacceptable, send an appropriate final status (**401/403/413/415/417**, depending on the case) according to the protocol/server framework instead of draining the large body before rejecting.
4. If acceptable to proceed, return `100 Continue` when required by the protocol/framework, then stream-read the body.
5. While reading, **still verify actual bytes received**, checksums, and format; a declared `Content-Length` is no proof that the client is honest.
6. Complete processing and return the **final** status, along with an upload ID/checksum if part of the API contract.

Note that `413` is **Content Too Large** in modern HTTP terminology (previously commonly named **Payload Too Large**). Selecting the response code must match the actual cause of the error rather than using one generic code for all failures.

**The server must protect its own resources**: cap actual bytes received, rate, timeouts, concurrent uploads, MIME types, and storage paths; enforce quotas and never blindly trust client-supplied filenames or paths. `expectContinue` is a transport optimization, **not a security boundary** replacing validation.

## 7. Distinguishing Upload and Download: Two Sides of BodyHandler

In Java HTTP Client code, the API names are easy to confuse:

- **Request upload:** `HttpRequest.BodyPublisher` produces **the outgoing content to send**.
- **Response download:** `HttpResponse.BodyHandler` decides **how to consume content returned by the server**.

For a large file upload with a small JSON response:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .expectContinue(true)
        .POST(HttpRequest.BodyPublishers.ofFile(file))
        .build();

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));
```

This snippet is **illustrative** with valid `uri`, `file`, `client`, and `IOException`/`InterruptedException` handling; it is not a standalone program. `BodyHandlers.ofString(...)` applies only to the small **response**—it does not mean the upload loaded the entire file into a `String`.

If the server returns a **large response**, consider `BodyHandlers.ofFile(path)` or `ofInputStream()` for downloading. With `ofInputStream()`, the caller must read to completion or close the stream to release HTTP resources; closing early may prevent connection reuse. That is the **download** side and does not replace how you design a `BodyPublisher` for uploads.

## 8. Timeouts, Errors, and Request Cancellation

When sending large bodies, account for time spent **connecting, waiting for the initial response, reading the file, transmitting the body, server processing, and receiving the response**. You can configure:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofMinutes(3))
        .expectContinue(true)
        .PUT(HttpRequest.BodyPublishers.ofFile(file))
        .build();
```

This is **illustrative code**, assuming `URI uri`, `Path file`, and required imports; in production, timeouts must be chosen based on payload size, bandwidth, and the API contract.

- `connectTimeout` applies when establishing a new connection; it does not cover the entire upload over an existing connection.
- `HttpRequest.Builder.timeout` sets a request-level timeout per the HTTP Client contract; for multi-step pipelines or streaming responses, appropriate business deadlines and resource controls are still needed.
- `send(...)` can throw `IOException` and `InterruptedException`. With async, errors surface in the `CompletableFuture` and are wrapped when calling `join()`.
- If a thread is interrupted during `send`, preserve/handle the interrupt state per application conventions; do not swallow the exception and silently retry the upload.
- When a request is canceled or times out, the server **may have already received or processed part or all of the body**. You cannot assume "nothing happened" solely because the client did not observe a success status.

Large uploads require **bounding concurrency** and backpressure; calling `sendAsync()` alone does not manage socket counts, active futures, or total I/O.

## 9. Retries, Redirects, and Replayable Bodies

**This is the single most critical business risk for large uploads.** Sometimes the client times out after the server already saved the file successfully, because the response was lost. Blindly re-uploading can create duplicate records or unintended overwrites.

- For `POST` with side effects, do not blindly retry indefinitely. Consider an **idempotency key** or server-managed upload session.
- For `PUT` to a stably identified resource, HTTP idempotency semantics help, though you must still understand API constraints, versioning, permissions, and partial-failure behavior.
- With `BodyPublishers.ofInputStream(supplier)`, each replay request can invoke the `Supplier` to open a stream from the start; if the underlying source can only be read once, replay will fail.
- With `BodyPublishers.ofFile(path)`, the file must remain intact and accessible across read/replay attempts. Never modify the file between attempts.
- Redirects can change methods/URIs and introduce complex body-forwarding rules; authentication challenges can also require resending. Never allow unrestricted redirects to different hosts when tokens or sensitive data are involved.
- If the server supports **resumable uploads** via upload IDs, offsets, chunk checksums, and acknowledgment of stored parts, use that protocol for extra-large files or unreliable networks. `expectContinue` does **not** natively resume uploads from a previously sent byte offset.

### Application-Level Chunked Upload Differs from HTTP Chunked Transfer

These two concepts are not the same:

1. **Chunked transfer encoding (HTTP/1.1):** a framing mechanism for **a single request body** when its length is unknown upfront; it does not provide a resume protocol.
2. **Application multipart/resumable upload:** server and client coordinate multiple parts/sessions, tracking IDs, offsets, verification, and per-part retries per a custom contract.

With HTTP/2, data is transmitted over frames; do not apply HTTP/1.1 `Transfer-Encoding: chunked` details to HTTP/2.

## 10. Common Mistakes

| Mistake | Problem | Solution |
| --- | --- | --- |
| Thinking `expectContinue(true)` means the server definitely accepts the upload | `100` is only an interim signal; the final response may fail | Check the final status and storage result |
| Assuming the server always sends `100 Continue` | It may reject early, delay, or be incompatible | Test end-to-end including proxies |
| Enabling `expectContinue` on every tiny POST | May add wait time without saving meaningful bandwidth | Enable based on size and early-rejection probability |
| Creating a huge `byte[]` for the entire file and calling `ofByteArray` | Large data consumes RAM unnecessarily | Use `ofFile` or a streaming publisher |
| Using `ofInputStream(() -> existingStream)` with the same stream instance | Replaying the body on retry/redirect can fail | Have the supplier open a fresh stream, or disable/control replay |
| Modifying or deleting a file while `ofFile` reads it | Bytes change between length computation and upload | Keep the source file stable until the request completes |
| Assuming every client-supplied `Content-Length` is trustworthy | Server may exceed quotas or receive corrupted data | Server must count actual bytes received, cap size, and enforce timeouts |
| Manually setting wrong `Expect` or `Content-Length` | Violates protocol or gets rejected by HTTP Client | Use standard builder and publisher APIs |
| Thinking `BodyHandlers.ofFile` is the file-upload API | Confuses request and response directions | Use `BodyPublishers.ofFile` for uploads |
| Immediately retrying POST after a timeout | Server may have already processed the earlier request | Use idempotency/upload sessions and check state first |
| Using `expectContinue` in place of authentication | Server still must validate tokens and permissions | Enforce auth/validation on the server and use HTTPS |
| Treating chunked transfer as resumable upload | Cannot resume an interrupted upload via framing alone | Use a dedicated multipart/resumable protocol |
| Firing thousands of async uploads concurrently | Spikes disk I/O, sockets, memory, and server load | Cap concurrency, apply backpressure, and monitor progress |
| Assuming `status=200` in the demo proves a `100` packet was on the wire | Stdout only prints config and final response | Use tracing/wire logging when verifying the handshake |

## 11. Practice Exercises

**Exercise 1 — Toggling Expect.** Run the sample program with `expectContinue(true)`, then change it to `false`. Compare `request.expectContinue()` and the received byte count. Both can succeed; do not treat identical stdout as proof that no handshake difference occurred.

**Exercise 2 — Distinguishing Statuses.** Suppose the server returns `100 Continue` before the body and then `422 Unprocessable Content` after reading the file. What is the final `HttpResponse.statusCode()`? **Answer:** `422`, not `100`.

**Exercise 3 — Choosing a Publisher.** You have a 5 GB file on disk that needs no modification before sending. Choose `BodyPublishers.ofFile(path)` instead of loading the entire file with `Files.readAllBytes(path)` and passing `ofByteArray(...)`. Explain the impact on heap and file I/O.

**Exercise 4 — Safe Retries.** A `POST /uploads` times out after finishing sending the body, and the server may have already created the resource. Design an approach using an idempotency key or upload session ID; query server status before re-uploading data.

**Exercise 5 — Supplier.** Write `BodyPublishers.ofInputStream(...)` opening a fresh `Files.newInputStream(file)` per invocation. Explain why returning a single pre-opened `InputStream` instance is dangerous.

**Exercise 6 — Streaming HTTP Server Receiver.** Extend the demo server to return `413` if **actual bytes received** exceed a limit. Keep the chunked read loop and avoid buffering the whole body. Test small and large files and observe the final status; do not assume the client is guaranteed to send zero bytes.

**Exercise 7 — Estimating Trade-offs.** If a body is 1 GiB and the server rejects based on headers, enabling `expectContinue` can avoid transferring the payload if the server responds early. If the server always accepts, the client pays extra confirmation wait overhead. Describe metrics to collect: upload duration, bytes sent, early rejection rate, timeout rate, and proxy compatibility.

### Pre-Production Checklist for Large Uploads

1. Chosen a streaming `BodyPublisher` without holding the entire payload in RAM?
2. Verified servers/proxies support `Expect: 100-continue` on the real network path?
3. Enabled `expectContinue` only when justified by size, rejection rate, and latency?
4. Distinguished **100 interim** from **final status** and verified stored data?
5. Managed timeouts, concurrent uploads, response bodies, and thread cancellations?
6. Kept source files/streams stable and replayable when required?
7. Implemented idempotency keys, upload sessions/resume, or status checks before retrying?
8. Enforced server authentication, quotas, actual byte-count caps, content-type validation, and safe storage?
9. Used HTTPS, protected tokens, and avoided unsafe host redirects for sensitive data?
10. Added telemetry to measure actual gains instead of assuming Expect is always faster?

## Official Documentation

- [Oracle Java SE 11 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): `expectContinue(boolean)`, default false, behavior requesting server response before emitting body.
- [Oracle Java SE 25 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): API still supported in modern JDKs.
- [Oracle Java SE 11 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): `ofFile`, `ofInputStream`, `ofByteArray`, `fromPublisher`.
- [Oracle Java SE 25 — HttpRequest.BodyPublisher](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html): contract on `contentLength`, subscriptions, and replay on resends.
- [Oracle Java SE 25 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): distinction between consuming responses and publishing request bodies.
- [RFC 9110 — HTTP Semantics, Expect / 100 Continue](https://www.rfc-editor.org/rfc/rfc9110.html): semantics of `100-continue`, informational responses, and final status codes.
- [OpenJDK JEP 321 — HTTP Client (Standard)](https://openjdk.org/jeps/321): Java HTTP Client standardized since Java 11.

**Summary:** `expectContinue(true)` gives the server an opportunity to approve or reject **before uploading a large body**; it does not replace streaming, authentication, idempotency, size enforcement, or error handling. For large files, combining a streaming publisher, reasonable timeouts, bounded concurrency, and final response verification forms a reliable design.