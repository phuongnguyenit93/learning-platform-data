# Uploading and Downloading Large Files via HTTP Body Streaming (Java 11)

## 1. Objectives of This Hands-on Exercise

When a file is hundreds of MB or several GB in size, reading the entire file into a `byte[]` before sending via HTTP, or receiving the entire HTTP response into a `byte[]`, easily spikes heap usage and causes `OutOfMemoryError`. **Body streaming** processes the file in chunks of bytes as data is read/sent/received, rather than waiting for the entire payload.

After this lesson, you will be able to:

- Upload a file as a raw HTTP body using **java.net.http.HttpClient** and **HttpRequest.BodyPublishers.ofFile(Path)** (Java 11).
- Download a file using **HttpResponse.BodyHandlers.ofInputStream()**, check the HTTP status before writing, and save to a temporary file.
- Write an illustrative HTTP server using **HttpExchange.getRequestBody()** / **getResponseBody()** to stream in both directions.
- Handle resource closing, size limits, interrupted transfers, byte-count / SHA-256 verification, and file renaming upon completion.
- Know when you need `multipart/form-data`, backpressure, retries/idempotency, or a resumable protocol.

The primary APIs in this lesson have been available since Java 11 and are still used in modern Java versions. The code is written to compile with **javac --release 11**, without relying on APIs introduced only in Java 16/17/21.

## 2. Streaming Mechanism from Client to Server

~~~text
UPLOAD:
source file -> HttpRequest.BodyPublisher -> HTTP request body
            -> server InputStream -> .part file -> uploaded file

DOWNLOAD:
server file -> server OutputStream -> HTTP response body
            -> BodyHandler / client InputStream -> .part file -> downloaded file
~~~

A read/write loop with a 64 KiB buffer does not need to keep the entire file in memory:

~~~java
// Snippet used inside a method that already has InputStream in, OutputStream out.
byte[] buffer = new byte[64 * 1024];
int n;
while ((n = in.read(buffer)) != -1) {
    out.write(buffer, 0, n);
}
~~~

The memory complexity of the copy loop we write is **O(buffer size)**, and does not grow proportionally with file size. However, `HttpClient`, TCP/TLS, the operating system, and concurrent connections also maintain their own buffers and resources; you cannot conclude that total application memory is always exactly 64 KiB.

Java 11 components to distinguish:

| Component | Purpose |
| --- | --- |
| HttpRequest.BodyPublisher | Supplies request body bytes onto the wire. `ofFile(Path)` reads the file incrementally. |
| HttpResponse.BodyHandler<T> | Chooses the response consumption strategy based on headers/status and creates a `BodySubscriber`. |
| HttpResponse.BodySubscriber<T> | Receives chunks of response bytes; implementations can write to a file, stream, or in-memory collection. |
| java.util.concurrent.Flow | Publisher/Subscriber mechanism for custom streaming sources, requesting demand (backpressure), and handling errors/cancellation. |
| InputStream / OutputStream | Blocking APIs for streaming bytes on the client or server. |

**HTTP framing:** With HTTP/1.1, when body length is known in advance, `Content-Length` can be used; if unknown, `Transfer-Encoding: chunked` can be used. HTTP/2 uses `DATA` frames and its own flow control, without HTTP/1.1 chunked encoding. With Java `HttpClient`, **do not manually set `Transfer-Encoding` or manually chunk the payload**; let the client and protocol handler handle it.

**Streaming vs. multipart:** `BodyPublishers.ofFile(path)` sends **raw bytes** from the file, typically with `Content-Type: application/octet-stream`. It does not automatically construct `multipart/form-data`. If an API requires multipart, you must construct part headers, boundaries, and bodies properly using a streaming-capable encoder; changing `Content-Type` alone is not enough.

## 3. Java 11 API Choices

### Upload

- **BodyPublishers.ofFile(Path)**: most convenient when you have a file on disk, avoiding `Files.readAllBytes()`. Content length can be determined from the file.
- **BodyPublishers.ofInputStream(Supplier<? extends InputStream>)**: intended for dynamic sources or streams of unknown length. The supplier must open a **fresh `InputStream`** each time it is called. An HTTP client may need to replay a request due to authentication/redirects and invoke the supplier multiple times.
- **BodyPublishers.fromPublisher(Flow.Publisher<ByteBuffer>)**: for reactive/custom sources. If a content length is declared, the exact number of bytes must be emitted; the publisher must honor `request(n)`, cancellation, and error signaling rules.

Example of a dynamic stream source (snippet inside a method that already has `Path source`):

~~~java
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                return java.nio.file.Files.newInputStream(source);
            } catch (java.io.IOException e) {
                throw new java.io.UncheckedIOException(e);
            }
        });
~~~

Do not open a single stream outside the supplier and try to reuse an already-exhausted stream. For a fixed file, `ofFile(source)` is more concise.

### Download

- **BodyHandlers.ofFile(path)**: streams the response directly to a file. Note: built-in body handlers **do not inspect the HTTP status to discard error bodies**; 404/500 error page contents can also be written into the file.
- **BodyHandlers.ofInputStream()**: returns a response wrapping an `InputStream`; when `HttpResponse` is returned, headers may be complete while **the body is still being downloaded**. Check the status before creating the target file, read the stream in chunks, and always close the stream afterward.
- **BodyHandlers.ofByteArray()/ofString()**: use only when the response is known to be small (e.g., an acknowledgment JSON); avoid receiving large files with these handlers.
- **BodyHandlers.ofPublisher()**: intended for advanced reactive pipelines, requiring subscription registration and full lifecycle management.

## 4. Runnable Java 11 Example: Server, Upload, Download, and Verification

To focus on streaming fundamentals without installing external libraries, the program uses the lightweight HTTP server built into the JDK: **com.sun.net.httpserver.HttpServer**. This is a **localhost practice server**, not a production configuration template.

Execution flow: generate a 2 MiB source file in 64 KiB chunks; start the server on `127.0.0.1` with an ephemeral port; send a POST upload; the server streams the request into a temporary file; the client sends a GET download and streams into a temporary file; compare byte counts and SHA-256; clean up files after the test.

Create **StreamingFileDemo.java** with the **entire** code below:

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
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Duration;
import java.security.MessageDigest;

public class StreamingFileDemo {
    private static final int BUFFER_BYTES = 64 * 1024;
    private static final long MAX_UPLOAD_BYTES = 50L * 1024 * 1024;

    public static void main(String[] args) throws Exception {
        Path work = Files.createTempDirectory("stream-demo-");
        Path source = work.resolve("source.bin");
        Path stored = work.resolve("stored.bin");
        Path downloaded = work.resolve("downloaded.bin");
        createSample(source);

        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/file", exchange -> handle(exchange, stored));
        server.start();
        try {
            URI uri = URI.create("http://127.0.0.1:" + server.getAddress().getPort() + "/file");
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(10))
                    .build();

            HttpRequest upload = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofMinutes(3))
                    .header("Content-Type", "application/octet-stream")
                    .POST(HttpRequest.BodyPublishers.ofFile(source))
                    .build();
            HttpResponse<Void> uploaded = client.send(upload, HttpResponse.BodyHandlers.discarding());
            if (uploaded.statusCode() != 201) {
                throw new IOException("Upload failed: HTTP " + uploaded.statusCode());
            }
            System.out.println("Upload: HTTP " + uploaded.statusCode());

            HttpRequest download = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofMinutes(3))
                    .GET()
                    .build();
            HttpResponse<InputStream> response = client.send(
                    download, HttpResponse.BodyHandlers.ofInputStream());
            long received;
            try (InputStream in = response.body()) {
                if (response.statusCode() != 200) {
                    throw new IOException("Download failed: HTTP " + response.statusCode());
                }
                Path partial = Files.createTempFile(work, "download-", ".part");
                try {
                    try (OutputStream out = Files.newOutputStream(partial)) {
                        received = copyChunks(in, out);
                    }
                    long expected = response.headers()
                            .firstValueAsLong("Content-Length").orElse(-1L);
                    if (expected >= 0 && received != expected) {
                        throw new IOException("Incomplete download: " + received + " of " + expected);
                    }
                    replaceFile(partial, downloaded);
                } finally {
                    Files.deleteIfExists(partial);
                }
            }
            System.out.println("Download: HTTP " + response.statusCode()
                    + ", " + received + " bytes");
            System.out.println("SHA-256 matches: " + MessageDigest.isEqual(
                    sha256(source), sha256(downloaded)));
        } finally {
            server.stop(0);
            Files.deleteIfExists(source);
            Files.deleteIfExists(stored);
            Files.deleteIfExists(downloaded);
            Files.deleteIfExists(work);
        }
    }

    private static void handle(HttpExchange exchange, Path stored) throws IOException {
        try {
            if ("POST".equals(exchange.getRequestMethod())) {
                Path partial = Files.createTempFile(stored.getParent(), "incoming-", ".part");
                boolean tooLarge = false;
                try {
                    try (InputStream in = exchange.getRequestBody();
                         OutputStream out = Files.newOutputStream(partial)) {
                        byte[] buffer = new byte[BUFFER_BYTES];
                        long total = 0;
                        int n;
                        while ((n = in.read(buffer)) != -1) {
                            total += n;
                            if (total > MAX_UPLOAD_BYTES) {
                                tooLarge = true;
                                break;
                            }
                            out.write(buffer, 0, n);
                        }
                    }
                    if (tooLarge) {
                        exchange.sendResponseHeaders(413, -1);
                        return;
                    }
                    replaceFile(partial, stored);
                    exchange.sendResponseHeaders(201, -1);
                } finally {
                    Files.deleteIfExists(partial);
                }
            } else if ("GET".equals(exchange.getRequestMethod())) {
                if (!Files.isRegularFile(stored)) {
                    exchange.sendResponseHeaders(404, -1);
                    return;
                }
                exchange.getResponseHeaders().set("Content-Type", "application/octet-stream");
                exchange.sendResponseHeaders(200, Files.size(stored));
                try (InputStream in = Files.newInputStream(stored);
                     OutputStream out = exchange.getResponseBody()) {
                    copyChunks(in, out);
                }
            } else {
                exchange.getResponseHeaders().set("Allow", "GET, POST");
                exchange.sendResponseHeaders(405, -1);
            }
        } finally {
            exchange.close();
        }
    }

    private static long copyChunks(InputStream in, OutputStream out) throws IOException {
        byte[] buffer = new byte[BUFFER_BYTES];
        long total = 0;
        int n;
        while ((n = in.read(buffer)) != -1) {
            out.write(buffer, 0, n);
            total += n;
        }
        return total;
    }

    private static void replaceFile(Path temp, Path target) throws IOException {
        try {
            Files.move(temp, target,
                    StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException e) {
            Files.move(temp, target, StandardCopyOption.REPLACE_EXISTING);
        }
    }

    private static void createSample(Path path) throws IOException {
        byte[] block = new byte[BUFFER_BYTES];
        for (int i = 0; i < block.length; i++) {
            block[i] = (byte) (i % 251);
        }
        try (OutputStream out = Files.newOutputStream(path)) {
            for (int i = 0; i < 32; i++) {
                out.write(block);
            }
        }
    }

    private static byte[] sha256(Path path) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream in = Files.newInputStream(path)) {
            byte[] buffer = new byte[BUFFER_BYTES];
            int n;
            while ((n = in.read(buffer)) != -1) {
                digest.update(buffer, 0, n);
            }
        }
        return digest.digest();
    }
}
~~~

### Compiling and Running

Requires JDK 11 or later:

~~~bash
javac --release 11 StreamingFileDemo.java
java StreamingFileDemo
~~~

Verified output when compiling with `--release 11` and running on a compatible JDK:

~~~text
Upload: HTTP 201
Download: HTTP 200, 2097152 bytes
SHA-256 matches: true
~~~

The 2 MiB file is only for quick testing; `copyChunks()`, `ofFile()`, and `ofInputStream()` work by the same principles for larger files. The demo deletes the temporary directory in the `finally` block so no test data is left behind.

### Step-by-Step Breakdown

**Client-side upload:** `BodyPublishers.ofFile(source)` lets the HTTP client read the file incrementally from disk. The application never converts the entire file into a `byte[]`. `HttpClient` can be reused across multiple requests. `BodyHandlers.discarding()` does not retain the response body in heap. After uploading, the application verifies status **201 Created**.

**Server-side upload:** `InputStream` from `getRequestBody()` is read in 64 KiB chunks and written to `incoming-*.part`. `total` checks `MAX_UPLOAD_BYTES` **while receiving**, because trusting only the `Content-Length` header is insufficient: the header may be missing or inaccurate. If the limit is exceeded, the server rejects with 413; the temporary file is deleted. Renaming happens only after all data is received. The demo server hardcodes the destination `stored.bin`, rather than taking arbitrary file paths from the sender.

**Server-side download:** The response declares `Content-Type: application/octet-stream` and `Content-Length` via `Files.size(stored)`, then copies from `FileInputStream` to `getResponseBody()`. The server does not buffer the content in memory before sending.

**Client-side download:** `BodyHandlers.ofInputStream()` hands control of reading the response body to the client. Before writing the file, HTTP 200 is verified. It then copies chunk by chunk into `download-*.part` inside try-with-resources. If an `IOException` occurs during download, the temporary file is deleted. If `Content-Length` is present, it is compared against actual bytes received; only when valid is it renamed to `downloaded.bin`. The response stream is always closed even when the HTTP status is unsuccessful. The SHA-256 digests of both files are computed in streaming fashion and compared at the end.

**Temporary directory and atomic move:** The `.part` files and target files reside in the same directory to enable `Files.move(..., ATOMIC_MOVE)`. Not every filesystem supports atomic move; `replaceFile` includes a fallback. In production, consider consistency guarantees and the application's file-replacement policy, even when the fallback does not guarantee atomicity.

## 5. Extending Practice to Larger Files

In `createSample()`, change the data generation loop from 32 to 640 to produce **40 MiB**, still under the demo's 50 MiB upload limit:

~~~bash
javac --release 11 StreamingFileDemo.java
java -Xmx128m StreamingFileDemo
~~~

When successful, the download line prints **41943040 bytes** and `SHA-256 matches: true`. This is a practical way to verify that the application does not need a `byte[]` array the size of the entire file; peak heap may still vary by JDK, connections, TLS, and environment. Do not rely on a single test run to claim sufficient resources for production.

### When an Endpoint Permits Direct File Writing

You can replace the download section with:

~~~java
// Snippet: requires HttpClient client, HttpRequest request, Path destination.
HttpResponse<Path> result = client.send(
        request, HttpResponse.BodyHandlers.ofFile(destination));
if (result.statusCode() != 200) {
    // Note: an error response body may already have been written to destination.
    throw new IOException("Unexpected status: " + result.statusCode());
}
~~~

**Warning:** This is a simplified API example; unlike the main implementation, it does not prevent an error body from being written to the destination before checking the status. For untrusted inputs, use `ofInputStream` + status check + `.part` file, or a custom `BodyHandler` that chooses a `BodySubscriber` based on status. When an `ofFile`-style body handler returns successfully, the body has already been completely written; when using `ofInputStream`, the body may not have finished arriving yet.

### When Transfers Must Resume After Network Drops

- **Download resume**: request `HTTP Range: bytes=offset-` and verify the server actually responds with **206 Partial Content** and a matching `Content-Range`. Use `ETag` and `If-Range` to ensure the earlier and later portions belong to the same version. If the server returns **200 OK** with the full file, never blindly append to the partial download.
- **Upload resume**: POST body streaming does not automatically persist progress for resumption. You need an API supporting offsets/chunks, upload sessions, per-part verification, and idempotency; avoid blindly retrying POSTs, which causes duplicate uploads or unintended overwrites.
- **Unknown size**: `Content-Length` may be absent (e.g., chunked transfer), so actual received byte count and a checksum from a trusted source serve as additional verification.
- **Concurrent uploads**: each request holds its own stream, buffers, socket, and disk I/O. Limit concurrency, storage size, bandwidth, and duration to prevent resource exhaustion.

## 6. Production Checklist

1. **API contract:** define raw `octet-stream` vs. `multipart/form-data`, HTTP method, success statuses, allowed MIME types, size limits, checksums, and overwrite policy.
2. **Security:** use HTTPS over the network, authenticate and authorize requests; never trust client-supplied filenames, paths, or `Content-Type`; use a controlled target directory, prevent path traversal, and consider file scanning per policy.
3. **Memory/disk:** never use `Files.readAllBytes` or `BodyHandlers.ofByteArray` for large files; enforce quotas, streaming size limits, concurrent transfer limits, adequate temp space, and `.part` cleanup.
4. **Errors:** handle HTTP statuses, `IOException`, and `InterruptedException` in the appropriate context, verify byte counts and checksums; expose the final file only after complete transfer.
5. **Timeouts:** `connectTimeout` covers establishing the connection. Request timeout does not replace a full stalled-transfer detection strategy; with `ofInputStream`, reading the body can continue after `HttpResponse` is received. Implement application-level timeouts and cancellation.
6. **Integrity:** if `Content-Length` is present, compare against actual bytes received; verify hashes against a trusted source. Matching hashes between two files generated by the same app only confirm copying within the test, not that data came from a trusted sender.
7. **Observability:** log transfer ID, bytes, duration, throughput, HTTP status, and error category; avoid logging tokens or file contents. Monitor connection count, heap, GC, file descriptors, and disk I/O.
8. **Recovery:** for multi-GB files over unstable networks, consider a resumable upload/download protocol rather than re-sending the entire body.

## 7. Common Errors

| Error | Why it happens | Fix |
| --- | --- | --- |
| `OutOfMemoryError` | Creating `byte[]`/`String` holding the entire file | Use `BodyPublisher`/`ofInputStream`/`ofFile` and process small chunks. |
| Downloaded file contains 404 error content | `BodyHandlers.ofFile()` writes response regardless of status | Check status before writing; use a temporary file. |
| File treated as complete despite dropped network | Writing directly to destination and ignoring exceptions | Write to `.part`, delete on error, verify bytes/hash, rename at end. |
| Server runs out of disk space | Missing upload quotas/limits and cleanup | Limit actual bytes received, enforce disk quotas, clean temp files. |
| File written to wrong directory | Trusting client-supplied path/filename | Use a fixed directory or server-assigned ID, validate paths. |
| Resent POST creates duplicate data | Retrying without idempotency | Use an idempotency key or offset-based upload session. |
| Hangs or leaks resources on failed download | Not closing response `InputStream` | Use try-with-resources; close/cancel when not consuming the body. |
| Malformed multipart format | Sending raw file when server expects multipart parts | Use a streaming multipart encoder with proper boundary/part headers. |
| Wrong `Transfer-Encoding` | Manually controlling HTTP framing | Let `HttpClient` choose `Content-Length`/chunked or HTTP/2 framing. |

## 8. Self-Check Questions

1. Why does `BodyPublishers.ofFile(path)` not need to load the entire file into the heap?
2. Why does receiving `HttpResponse<InputStream>` not mean the response body has finished downloading?
3. What is the risk of `BodyHandlers.ofFile(destination)` if the server returns 500 with an HTML error body?
4. Why must the server count actual bytes received instead of relying solely on `Content-Length`?
5. Why does a streaming upload request not automatically support resume or safe POST retries?

**Suggested answers:** (1) It reads and emits bytes incrementally; (2) status/headers may arrive before the end of the body; (3) the error HTML may overwrite the destination file; (4) the header can be missing or inaccurate, and quotas must be enforced; (5) resume/idempotency are application-layer protocol contracts.

## 9. Official Reference Documentation (Java 11)

- HttpClient: https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html
- HttpRequest.BodyPublishers: https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html
- HttpResponse.BodyHandlers: https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html
- HttpResponse.BodySubscribers: https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html

This lesson focuses on APIs still applicable to modern Java applications; examples compile cleanly with target Java 11 so learners do not accidentally depend on newer features.