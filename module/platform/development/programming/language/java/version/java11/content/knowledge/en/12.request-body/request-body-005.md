# ofFile and File Upload with HttpClient in Java 11

**Parent topic:** Request body  
**Scope:** `java.net.http.HttpRequest.BodyPublishers.ofFile(Path)`, sending files with `HttpClient`, distinguishing raw request bodies from `multipart/form-data`, handling HTTP statuses, file lifecycle, memory, errors, and testing.

Java 11 provides the standard HTTP Client via the `java.net.http` module. For an endpoint that accepts the **raw contents of a file** as the HTTP request body, `HttpRequest.BodyPublishers.ofFile(path)` is the direct choice: the application passes a `Path` to the publisher, then attaches the publisher to `POST`, `PUT`, or another HTTP method accepted by the API. You do not need to read the entire file into a `byte[]` before sending. This API remains in use in modern Java versions.

However, **file upload has more than one format**. An endpoint receiving a raw body (`application/octet-stream`, `text/plain`, `application/json`, ...) differs from an endpoint requiring a `multipart/form-data` form containing `Content-Disposition`, `filename`, and boundaries. `ofFile` only supplies the **file's content bytes**; it does not turn the request into multipart, nor does it add a filename or business metadata. Choose the sending approach according to the **server-side API contract**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Write `PUT` or `POST` requests with `BodyPublishers.ofFile(Path)` on Java 11, set `Content-Type`, configure timeouts, and handle responses.
2. Explain the difference between a **request body publisher** (`ofFile`, used for uploading) and a **response body handler** (`BodyHandlers.ofFile`, used for downloading the response to a file).
3. Distinguish byte size from string length, a 0-byte file from a missing file, and `contentLength()` from the actual content size to verify.
4. Distinguish raw body uploads from multipart uploads; construct syntactically valid multipart requests on Java 11 using `ofInputStream` when an endpoint requires forms.
5. Identify errors during publisher creation, errors when reading the file during transmission, network errors, and HTTP 4xx/5xx responses; design timeouts, retries, and resource management.
6. Test uploads completely over loopback, comparing bytes on the server and verifying the exact HTTP method, headers, and body.

## 2. Core API: `BodyPublishers.ofFile(Path)`

Java 11 declaration:

```java
public static HttpRequest.BodyPublisher ofFile(Path path)
        throws FileNotFoundException
```

`HttpRequest.BodyPublishers` is the class containing factories for creating `BodyPublisher` instances. `ofFile` takes a path to a file and returns a publisher that supplies the file's bytes for an HTTP request when sent. On Java 11, `FileNotFoundException` can occur right at the publisher creation step if the path is not found; read errors occurring later when actually sending the request still require handling `IOException`.

Configuration example for an endpoint **that specifies raw bytes** (excerpt, requires imports and appropriate `path`/`uri` variables):

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .header("Content-Type", "application/octet-stream")
        .timeout(Duration.ofSeconds(30))
        .PUT(HttpRequest.BodyPublishers.ofFile(path))
        .build();
```

`ofFile` **does not determine** the HTTP method: `.PUT(publisher)` selects PUT, `.POST(publisher)` selects POST, and `.method("PATCH", publisher)` should only be used when the endpoint supports PATCH with that payload. Choose according to server documentation. PUT typically carries the semantics of creating/replacing the resource at the specified URI; POST typically asks the server to process a resource or execute an action. Do not assume every upload must be POST.

Roles to keep distinct:

| Component | Role | Example |
|---|---|---|
| `Path` | Points to a local file path on the machine running the JVM | `Path.of("data/report.bin")` |
| `BodyPublishers.ofFile(path)` | Supplies file bytes for **sending** | Body of the HTTP request |
| `HttpRequest.Builder.POST/PUT` | Chooses HTTP method and attaches publisher | `.PUT(publisher)` |
| `Content-Type` | Describes the **data type in the request body** | `application/octet-stream`, `text/plain; charset=UTF-8` |
| `HttpClient.send` / `sendAsync` | Executes request synchronously / asynchronously | Returns `HttpResponse<T>` or `CompletableFuture<HttpResponse<T>>` |
| `HttpResponse.BodyHandlers.ofString` | Reads the **response body** as text | Receives confirmation/error messages from server |
| `HttpResponse.BodyHandlers.ofFile` | Writes the **response body** to a local file | Download, completely different from request `ofFile` |

**Do not confuse `BodyPublishers.ofFile` with `BodyHandlers.ofFile`.** Their names are similar, but they sit on opposite sides of the HTTP exchange: request **upload** vs. response **download**.

### 2.1 Which Bytes Are Actually Sent?

With a raw upload, the data sent is the **file contents**. The filename, local path, timestamp, permissions, or form fields **do not automatically appear** in the request body. For example, a UTF-8 file containing `"Xin chào\n"` has:

- `String.length() == 9` UTF-16 characters in this example.
- UTF-8 data length of **10 bytes** because `à` takes two bytes in UTF-8.
- `Files.size(file) == 10` when the file contains that exact string encoded in UTF-8.
- `BodyPublishers.ofFile(file).contentLength() == 10` for a stable file in the practical example.

`Content-Length`, if present, is measured in **bytes**, not Java string character count. Do not set `Content-Length` manually to `text.length()`. Let the HTTP client manage framing/length from the publisher. When length is unknown beforehand, the HTTP client can choose framing appropriate to the actual HTTP version.

### 2.2 Publisher Is Different from a Content Snapshot

`ofFile` is not a promise that data is copied into an immutable array the instant the factory is called. It supplies file content during transmission. If the application modifies, replaces, or deletes the file after creating the publisher but before or during request transmission, content/length may mismatch and the upload may fail. **Keep the file stable** until the request finishes, especially if resend/re-subscription mechanisms may read the file again.

For requirements needing a consistent snapshot, create a snapshot on disk, verify its hash, and clarify the point at which data is frozen. Do not call `Files.exists(path)` at one point and assume future reads will surely succeed; the file and permissions can change in between.

## 3. How to Send a Raw File to an Endpoint

For a service whose endpoint accepts the file's data as the body, the basic flow is:

```text
Local file (Path)
   ↓
HttpRequest.BodyPublishers.ofFile(path)
   ↓
HttpRequest.Builder.PUT/POST(publisher)
   ↓
HttpClient.send(..., responseHandler)
   ↓
Server receives raw bytes
   ↓
HttpResponse: status + headers + confirmation/error body
```

An illustrative request (not a standalone program):

```java
Path source = Path.of("data/report.csv");
HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://uploads.example.com/api/report"))
        .header("Content-Type", "text/csv; charset=UTF-8")
        .timeout(Duration.ofMinutes(2))
        .POST(HttpRequest.BodyPublishers.ofFile(source))
        .build();

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(10))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

if (response.statusCode() / 100 != 2) {
    throw new IOException("Upload failed: HTTP " + response.statusCode());
}
```

Requires imports for `URI`, `Path`, `HttpRequest`, `HttpClient`, `HttpResponse`, `StandardCharsets`, `Duration`, `IOException`; the enclosing method must declare or handle `FileNotFoundException`, `IOException`, `InterruptedException`. The path and URL above are **configuration illustrations only**; do not send real files to an endpoint you do not control or have not verified.

**Why check the status?** HTTP 400/401/413/415/500 still normally return an `HttpResponse`; `HttpClient.send` does not throw an exception solely because the HTTP code is non-2xx. Read the status, validate the response schema, and apply business logic.

**Why set both timeouts?** `connectTimeout` controls connection establishment time, whereas `request.timeout` controls the time limit for the request. Choose values based on SLA and file size; too short a timeout cuts off valid uploads, while too long a timeout ties up resources when the server is unresponsive.

## 4. Standalone Runnable Example: Local Raw Upload with PUT

To avoid relying on Internet services or API credentials, the following program runs an HTTP server on **127.0.0.1** using the JDK `jdk.httpserver` module, creates a temporary UTF-8 file, uploads it via `BodyPublishers.ofFile`, and verifies the **exact bytes**, HTTP method, and `Content-Type` on the server. The file is deleted and the server stops after the request completes.

This is a loopback test using HTTP for easy inspection. **When uploading real files over a network, use HTTPS**, check TLS, and enforce authentication policies.

Save as **`RawFileUploadDemo.java`**:

```java
import com.sun.net.httpserver.HttpServer;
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

public class RawFileUploadDemo {
    public static void main(String[] args) throws Exception {
        String sample = "Xin chào\n";
        byte[] expected = sample.getBytes(StandardCharsets.UTF_8);
        Path file = Files.createTempFile("upload-raw-", ".txt");
        Files.writeString(file, sample, StandardCharsets.UTF_8);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/raw", exchange -> {
            byte[] actual;
            try (var input = exchange.getRequestBody()) {
                actual = input.readAllBytes();
            }
            boolean accepted = "PUT".equals(exchange.getRequestMethod())
                    && "text/plain; charset=UTF-8".equals(
                            exchange.getRequestHeaders().getFirst("Content-Type"))
                    && Arrays.equals(expected, actual);

            byte[] reply = ("received=" + actual.length
                    + ", matched=" + accepted)
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(accepted ? 201 : 400, reply.length);
            try (OutputStream output = exchange.getResponseBody()) {
                output.write(reply);
            }
        });
        server.start();

        try {
            HttpRequest.BodyPublisher publisher =
                    HttpRequest.BodyPublishers.ofFile(file);

            HttpRequest request = HttpRequest.newBuilder(
                            URI.create("http://127.0.0.1:"
                                    + server.getAddress().getPort() + "/raw"))
                    .header("Content-Type", "text/plain; charset=UTF-8")
                    .timeout(Duration.ofSeconds(10))
                    .PUT(publisher)
                    .build();

            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(5))
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            System.out.println("file-bytes=" + Files.size(file));
            System.out.println("publisher-length=" + publisher.contentLength());
            System.out.println("status=" + response.statusCode());
            System.out.println("body=" + response.body());
        } finally {
            server.stop(0);
            Files.deleteIfExists(file);
        }
    }
}
```

Compile and run commands on JDK 11 or later supporting Java 11:

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 RawFileUploadDemo.java
java --add-modules jdk.httpserver RawFileUploadDemo
```

**Exact stdout of a successful run:**

```text
file-bytes=10
publisher-length=10
status=201
body=received=10, matched=true
```

Interpretation:

1. `Files.createTempFile` creates a valid file; `Files.writeString(..., UTF_8)` writes the exact source data.
2. `BodyPublishers.ofFile(file)` creates a publisher with `contentLength() == 10`; the program does not need `Files.readAllBytes` on the client.
3. The local server receives the PUT request and body byte-for-byte identical to the expected data. It returns `201` when method, `Content-Type`, and bytes all match, and `400` otherwise.
4. `HttpClient.send` receives `HttpResponse<String>`; the program prints the status and response body generated by the server.
5. `server.stop(0)` and `Files.deleteIfExists(file)` clean up resources in `finally`.

This server is **for demo purposes only**: it intentionally reads the entire body into RAM to compare against a 10-byte string. A production server must bound request size, stream in chunks, authenticate users, restrict writable directories, and manage concurrent requests.

## 5. 0-Byte Files, Missing Files, and Unreadable Files

**An empty file differs from a nonexistent file.** A valid 0-byte file can be uploaded as an empty body if the server API accepts it. A nonexistent path causes `ofFile(path)` creation to fail with `FileNotFoundException` on Java 11. A file may exist yet later become unreadable due to permissions, locking, modified contents, or disk failure; sending can still fail through the I/O error path.

| State | `Files.size` | `BodyPublishers.ofFile` | What to check |
|---|---|---|---|
| File exists, 10 bytes | 10 | Publisher with known length in example | Server receives all bytes accurately |
| File exists, 0 bytes | 0 | Publisher with length 0 | Does the server permit empty uploads? |
| File does not exist | Throws error reading size | `FileNotFoundException` when creating publisher | Report missing file clearly |
| File deleted after publisher creation | May have had size in earlier check | Subsequent request may fail | Do not treat publisher as a snapshot |
| File lacks read permission | OS/permission-dependent | May fail at creation or during send | Distinguish access errors from HTTP responses |
| Server rejects overly large file | File and publisher may be valid | Request may send yet receive HTTP 413 | Read status and limit policy |

### Standalone Example: Testing Two Boundary Cases

Save as **`FilePublisherBoundaryDemo.java`**:

```java
import java.io.FileNotFoundException;
import java.net.http.HttpRequest;
import java.nio.file.Files;
import java.nio.file.Path;

public class FilePublisherBoundaryDemo {
    public static void main(String[] args) throws Exception {
        Path empty = Files.createTempFile("upload-empty-", ".bin");
        Path missing = empty.resolveSibling(
                empty.getFileName().toString() + ".missing");
        try {
            HttpRequest.BodyPublisher publisher =
                    HttpRequest.BodyPublishers.ofFile(empty);
            System.out.println("empty-size=" + Files.size(empty));
            System.out.println("empty-publisher-length="
                    + publisher.contentLength());

            try {
                HttpRequest.BodyPublishers.ofFile(missing);
                System.out.println("missing-file-rejected=false");
            } catch (FileNotFoundException expected) {
                System.out.println("missing-file-rejected=true");
            }
        } finally {
            Files.deleteIfExists(empty);
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 FilePublisherBoundaryDemo.java
java FilePublisherBoundaryDemo
```

```text
empty-size=0
empty-publisher-length=0
missing-file-rejected=true
```

The demo sends no HTTP request; it only verifies the factory contract and the length of an empty file. `missing` is a nonexistent path derived from the fresh temp filename, so the test does not need to touch real user files.

**Error-reporting principle:** `FileNotFoundException` and `IOException` are local-source or transport errors, whereas HTTP 4xx/5xx is a **status code** returned by the server. Do not lump everything into "upload failed" and discard the root cause, especially when the system needs to prompt the user to re-select a file.

## 6. Raw Body and multipart/form-data Are Two Different Protocols

Some endpoints accept the **file contents directly**:

```http
PUT /files/report HTTP/1.1
Content-Type: application/octet-stream

<binary byte sequence of the file>
```

This illustrates HTTP structure; concrete framing headers and bytes are managed by the HTTP client. For this format, `BodyPublishers.ofFile(path)` is the right choice.

Many APIs accept a form with a file field, such as field name `file` plus metadata:

```http
POST /upload HTTP/1.1
Content-Type: multipart/form-data; boundary=demo-boundary

--demo-boundary
Content-Disposition: form-data; name="file"; filename="report.txt"
Content-Type: text/plain; charset=UTF-8

<file contents>
--demo-boundary--
```

In actual transmitted data, multipart protocol lines use **CRLF (`\r\n`)**, with opening/closing boundaries, per-part headers, and unmodified file bytes. The text block merely aids visualizing the structure, not a complete byte dump.

**Simply calling `ofFile(path)` and adding header `Content-Type: multipart/form-data` is WRONG.** The server expects to see boundaries and actual parts in the body. Labeling raw bytes as multipart will prevent the server parser from reading the file as a form field. Likewise, `ofFile` does not automatically extract `file.getFileName()` to populate `filename`.

### 6.1 Does Java 11 Have a Built-In Multipart API?

Java 11's `HttpRequest.BodyPublishers` **has no built-in `multipart/form-data` factory**. Two suitable options exist:

- Use an HTTP/multipart library compatible with the project's runtime—preferred when multiple fields, multiple files, Unicode filenames, streaming, retries, and edge cases are needed.
- When pure JDK is needed and you understand the protocol, build the exact bytes of header/boundary, file byte stream, and closing boundary, then use `BodyPublishers.ofInputStream(Supplier<InputStream>)` to supply the entire byte stream to the HTTP request.

Avoid putting `BodyPublishers.concat(...)` into examples promising **Java 11**: that method appeared in **Java 16** and will not compile with `--release 11`. Using `SequenceInputStream` and `BodyPublishers.ofInputStream` in the next example is Java 11-compatible and remains useful on later Java versions.

### 6.2 Standalone Example: Uploading a File Part via multipart/form-data

This example deliberately focuses on byte framing. It uses **one part**, field name `file`, safe static filename `hello.txt`, data `Xin chào\n`, and a random boundary. `ofInputStream` takes a supplier so it can open a **fresh stream** if the HTTP client needs to resend the body. `SequenceInputStream` sequentially joins the prefix, file bytes, and suffix; the loopback server checks the **entire byte sequence** identically.

Save as **`MultipartUploadDemo.java`**:

```java
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.SequenceInputStream;
import java.io.UncheckedIOException;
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
import java.util.Collections;
import java.util.List;
import java.util.UUID;
import java.util.function.Supplier;

public class MultipartUploadDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("upload-form-", ".txt");
        byte[] data = "Xin chào\n".getBytes(StandardCharsets.UTF_8);
        Files.write(file, data);

        String boundary = "java11-" + UUID.randomUUID();
        String prefix = "--" + boundary + "\r\n"
                + "Content-Disposition: form-data; name=\"file\";"
                + " filename=\"hello.txt\"\r\n"
                + "Content-Type: text/plain; charset=UTF-8\r\n\r\n";
        String suffix = "\r\n--" + boundary + "--\r\n";
        byte[] prefixBytes = prefix.getBytes(StandardCharsets.UTF_8);
        byte[] suffixBytes = suffix.getBytes(StandardCharsets.UTF_8);
        byte[] expected = new byte[prefixBytes.length + data.length
                + suffixBytes.length];
        System.arraycopy(prefixBytes, 0, expected, 0, prefixBytes.length);
        System.arraycopy(data, 0, expected, prefixBytes.length, data.length);
        System.arraycopy(suffixBytes, 0, expected, prefixBytes.length
                + data.length, suffixBytes.length);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/multipart", exchange -> {
            byte[] actual;
            try (InputStream input = exchange.getRequestBody()) {
                actual = input.readAllBytes();
            }
            boolean ok = "POST".equals(exchange.getRequestMethod())
                    && ("multipart/form-data; boundary=" + boundary).equals(
                            exchange.getRequestHeaders().getFirst("Content-Type"))
                    && Arrays.equals(expected, actual);

            byte[] reply = ("multipart-valid=" + ok)
                    .getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(ok ? 201 : 400, reply.length);
            try (OutputStream output = exchange.getResponseBody()) {
                output.write(reply);
            }
        });
        server.start();

        try {
            Supplier<InputStream> parts = () -> {
                try {
                    return new SequenceInputStream(Collections.enumeration(
                            List.of(new ByteArrayInputStream(prefixBytes),
                                    Files.newInputStream(file),
                                    new ByteArrayInputStream(suffixBytes))));
                } catch (IOException ex) {
                    throw new UncheckedIOException(ex);
                }
            };
            HttpRequest.BodyPublisher publisher =
                    HttpRequest.BodyPublishers.ofInputStream(parts);

            HttpRequest request = HttpRequest.newBuilder(
                            URI.create("http://127.0.0.1:"
                                    + server.getAddress().getPort()
                                    + "/multipart"))
                    .header("Content-Type",
                            "multipart/form-data; boundary=" + boundary)
                    .timeout(Duration.ofSeconds(10))
                    .POST(publisher)
                    .build();

            HttpResponse<String> response = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build()
                    .send(request, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            System.out.println("publisher-length=" + publisher.contentLength());
            System.out.println("file-bytes=" + data.length);
            System.out.println("status=" + response.statusCode());
            System.out.println("body=" + response.body());
        } finally {
            server.stop(0);
            Files.deleteIfExists(file);
        }
    }
}
```

Run command:

```bash
javac --release 11 --add-modules jdk.httpserver -encoding UTF-8 MultipartUploadDemo.java
java --add-modules jdk.httpserver MultipartUploadDemo
```

Verified stdout:

```text
publisher-length=-1
file-bytes=10
status=201
body=multipart-valid=true
```

**Key points to understand:**

1. The **HTTP request-level** `Content-Type` is `multipart/form-data; boundary=...`; inside the body there are also `Content-Disposition` and `Content-Type` **for the file part**.
2. `prefix` ends with a blank line `\r\n\r\n` before the file bytes. `suffix` starts with `\r\n` and closes with `--boundary--\r\n`.
3. The server compares exact bytes of the entire multipart body, not just decoded text strings; in real environments it needs a multipart parser with size limits and filename rules.
4. `ofInputStream` has `contentLength() == -1` because the supplier does not publish total size upfront. `-1` means **unknown length**, not an empty file or failed upload. The HTTP client selects framing appropriate to the protocol used.
5. `supplier` can open a fresh file stream when invoked. Resending the request may require creating a new stream; the file must remain present and stable until the request completes. `UncheckedIOException` only lets the checked exception from opening the stream pass through the supplier lambda; it does not mean errors are ignored.
6. The example builds `expected` on the **server/test** side for exact comparison; on the client side the file is uploaded by streaming, without loading the whole file into a `byte[]` to send.
7. The `boundary` and filename strings in the example are controlled by the program. In production, user-supplied filenames and field names must be validated/escaped so they cannot inject CR/LF, quotes, or spoofed multipart structure. For large/multiple files, use a mature multipart library instead of extending a demo snippet into a custom parser/serializer.

## 7. When to Choose Which BodyPublisher?

| Java 11 API | Source data | Content length | When to choose |
|---|---|---|---|
| `BodyPublishers.ofFile(path)` | Entire file contents | Known length if file is stable/readable | Raw PUT/POST of a file to an API |
| `BodyPublishers.ofByteArray(bytes)` | `byte[]` already in RAM | Known | Small payloads or already processed into bytes |
| `BodyPublishers.ofString(text, charset)` | String encoded to bytes | Known | Small JSON/XML/text, explicit charset selection |
| `BodyPublishers.ofInputStream(supplier)` | Stream opened when subscriber requests | Unknown, reports `-1` | Custom streaming multipart, other stream sources |
| `BodyPublishers.fromPublisher(publisher)` | Custom `Flow.Publisher<ByteBuffer>` | Overloads for unknown / exact known | Custom streaming pipelines, backpressure control |
| `BodyPublishers.noBody()` | No request body | 0 | Endpoints needing no body |

The table is based on Java 11 APIs. The response side has independent choices: `BodyHandlers.ofString` for text, `ofByteArray` for small responses needing raw bytes, `ofFile` to save the response to a file, `discarding` if the body does not need to be retained. Do not use `BodyHandlers.ofFile` in place of `BodyPublishers.ofFile`.

**Do not read an entire large file with `Files.readAllBytes(path)` just to pass it to `ofByteArray`** if your goal is simply a raw upload. `ofFile` avoids having to hold the entire file content in application memory yourself. However, using a file publisher does not guarantee "zero-copy" on every JVM, OS, or HTTP version; measure throughput and memory on real workloads if optimization is needed.

### 7.1 File Immutability During Transmission and Resends

`BodyPublisher` can be reused by subscribers, for instance due to authentication, redirects, or higher-layer retries. Whenever content needs to be sent, the data must remain consistent with the request contract. With `ofFile`, keep the file unchanged until transmission finishes; if retrying later, verify the file still has the expected version and payload.

`ofInputStream` takes a `Supplier<InputStream>` because it needs to open a fresh stream on resend. Do not return the same exhausted `InputStream` across supplier invocations; subsequent attempts will lack data. If reopening is impossible, design a controlled single-attempt upload and manage error/redo policies separately.

## 8. Managing HTTP Statuses, Timeouts, and Retries

### 8.1 Categorizing Errors by Root Cause

| Situation | Typical error class / symptom | How to handle |
|---|---|---|
| Path missing when creating publisher | `FileNotFoundException` | Report missing file, ask to re-select or fix path |
| File modified/lost read permission during send | Possible `IOException` or failed request | Keep a stable snapshot, record cause |
| Network lost or server unreachable | `IOException` in `send`; failed future in `sendAsync` | Determine whether request may already have reached server |
| Request interrupted | `InterruptedException` in `send` | Propagate or restore interrupt flag if caught |
| Timed out | `HttpTimeoutException`, a subclass of `IOException` | Set timeout by size/SLA; review retry eligibility |
| Server rejects authentication | HTTP `401` or `403` | Refresh token/permissions per policy |
| File too large for API | HTTP `413` | Reduce size/use chunked multipart upload if API supports |
| Server does not support Content-Type | HTTP `415` | Use correct raw/multipart and MIME type |
| Server rejects for contract violation | HTTP `400`, `422` depending on API | Check payload structure and server message |
| Server or gateway error | HTTP `5xx` | Controlled retry, check idempotency and server state |

HTTP statuses are not implicitly converted into exceptions when using `BodyHandlers.ofString`. For successful responses, do not rely solely on status: some APIs return an ID/ETag/hash or JSON confirmation; check that field and compare server-side checksum/size with the source if needed.

### 8.2 Retrying a File Upload Is Not Always Safe

If a request times out **after the server has already received and processed the file**, the client may not know the final outcome. Blindly retrying a POST that creates a new resource can create **two records** or double charges. Ways to reduce risk:

- Prefer APIs with appropriate idempotent semantics, such as PUT to a fixed resource URI when the server genuinely honors that contract.
- If supported by the API, use a unique idempotency key/request ID and server-confirmed deduplication policy.
- Classify which errors are retryable; retry only with bounded attempts and appropriate backoff. Do not retry every HTTP 4xx.
- Keep the file/snapshot stable across attempts. Resending the same name with different bytes is a different business request.

By default, be **cautious with redirects during uploads**. Depending on HTTP semantics and client configuration, redirects may change the method or forward data to another URL. Only follow redirects when the destination is verified and allowed by the API contract. For example, use `HttpClient.Redirect.NEVER` to avoid unintentionally replaying the body to an untrusted location.

### 8.3 `sendAsync` Does Not Mean the Upload Finishes Immediately

`sendAsync(request, handler)` returns a `CompletableFuture<HttpResponse<T>>` so you can compose, cancel, monitor, and await at an appropriate boundary. It does not make sending the file instantaneous. When the future completes with `HttpResponse<String>`, still inspect the HTTP status; a normally completed future can contain 4xx/5xx.

Snippet applicable when `client` and `request` are already constructed and called from another method:

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

future.thenApply(response -> {
    if (response.statusCode() / 100 != 2) {
        throw new IllegalStateException(
                "Upload status: " + response.statusCode());
    }
    return response.body();
}).thenAccept(System.out::println);
```

Requires imports for `CompletableFuture`, `HttpResponse`, and `StandardCharsets`; this is an **excerpt**, without defining the application wait/shutdown lifecycle. In a real service, handle error completion branches (`exceptionally`/`handle`) and ensure the file remains present until the future finishes. Canceling the future or losing the connection **does not prove** the server rolled back the upload.

## 9. Path Validation and File Protection

File uploads can involve personal data, secrets, or malicious content. Principles that still hold in modern Java:

1. **File selection:** verify the path falls within directories the application is authorized to read. If the path comes from external input, restrict directories, control symlinks/real paths as appropriate, and check permissions. `Path.normalize()` alone does not defend against all path traversal or symlink attacks.
2. **Size checks:** use `Files.size(path)` when enforcing a `maxUploadBytes` policy; do not trust only client UI. Ensure the file is stable, recognizing it could change after checking.
3. **MIME type:** `Content-Type` must follow the server contract; do not rely solely on filename extensions or `Files.probeContentType` when security content validation is required. The server must re-verify.
4. **Destination:** use HTTPS in production, verify certificates/hostnames and allowed host lists; do not let untrusted input dictate URLs to send internal files to.
5. **Authentication:** supply tokens/authorization via secure application mechanisms; avoid logging tokens, file bodies, or responses containing secrets.
6. **Multipart filename:** `filename="..."` is metadata that can be abused; strip/escape CR, LF, quotes, control Unicode, and never include full local paths. The server must never trust a client-supplied filename directly to choose a write path.
7. **Server side:** bound request size, file/part count, read timeouts, disk space, content types, file permissions, content-scanning policies, and user authorization matching product risk.
8. **Records and retries:** use request IDs/hashes when checking duplicates, never put secrets in URL/query strings, control temporary file deletion, and log states clearly.

If a file must be preserved byte-for-byte (signatures, compressed data, snapshots), do not convert via `Files.readString` and `BodyPublishers.ofString` to upload: text decoding/encoding can alter bytes. `ofFile` sends the raw file; renaming, setting multipart fields, or adding metadata should happen at the **protocol** level, not by silently modifying bytes.

## 10. File Upload Testing Matrix

A reliable application should test client, request framing, and server validation:

| Case | How to prepare | What to verify |
|---|---|---|
| Raw UTF-8 text file | `"Xin chào\n"` | Receives **10 bytes**, exact content and charset |
| Binary file | `byte[]{0, -1, 10, 13}` | Server receives bytes `00 FF 0A 0D` in exact order |
| 0-byte file | Existing file, `Files.size == 0` | Valid upload or clear business error |
| Missing file | New path with no file | `FileNotFoundException` is handled |
| Unreadable file | Change permissions or delete after publisher creation | Missing file is not treated as HTTP 2xx |
| Correct HTTP method | Endpoint requires PUT | Must actually send PUT, not only POST |
| Correct Content-Type | Server requires `application/pdf` or another type | Header matches specification |
| Raw vs. multipart | Endpoint requires `multipart/form-data` | Valid boundaries, parts, and filename |
| Large file | Exceeds server limit | HTTP 413 and useful message |
| Network timeout | Test server intentionally delays | Does not hang forever; error recorded |
| HTTP 401/403/415/5xx | Test server returns respective status | Categorizes status, does not treat response as success |
| Redirect | Server returns 30x to another host | Does not leak payload outside trusted domains |
| Request retry | Server processes then returns simulated failure | Does not generate uncontrolled duplicate operations |
| Payload modified mid-sends | File altered after publisher creation | Snapshot retention policy exists; mismatch detected |
| Cleanup | Request succeeds/fails/times out | Closes resources and deletes temp files when unneeded |

For integration tests, use a local loopback server as in the example or the project's test HTTP server, comparing actual **bytes** and request structure. Do not just assert that building `HttpRequest` throws no exception: prove the server actually received the right content. For network tests, do not depend on arbitrary sleep delays; use synchronization signals, diagnostic timeouts, and stable inputs.

## 11. Common Mistakes and Fixes

| Mistake | Why it is wrong | Right approach |
|---|---|---|
| Using `ofFile` for a multipart endpoint while only adding multipart header | Body lacks boundaries/part headers | Use proper multipart publisher or library |
| Assigning `Content-Type` from file extension without checking API | Server may return 415 or misinterpret | Follow server contract, verify content |
| Thinking `ofFile` sends filename and path too | Raw body contains only file bytes | Pass metadata via server-specified API |
| Creating file publisher then modifying/deleting file before send | Body may change or fail to read | Keep file stable until upload finishes |
| Computing `Content-Length` with `String.length()` | Unicode characters are not always 1 UTF-8 byte | Count in bytes; let HTTP client manage framing |
| Using `Files.readAllBytes` for every large file | Can exhaust RAM | Use `ofFile` or streaming publisher |
| Not checking response status | HTTP 4xx/5xx still produce a response | Inspect status and confirmation body |
| Retrying POST right after timeout without checking server | Can create duplicate records | Use idempotency keys or clear idempotency design |
| Following redirects blindly | Can change method or send file to another host | Explicit redirect policy |
| Using one already-consumed InputStream in supplier | Resend has no remaining bytes | Supplier returns a fresh stream every call |
| No timeouts or size limits | Hung requests or resource exhaustion | Set deadlines and quotas per policy |
| Confusing `BodyHandlers.ofFile` as an upload API | That is for saving responses | Upload uses `BodyPublishers.ofFile` |
| Failing to close resources / manage temp file lifecycle | File handle leaks, premature deletion, or leftover sensitive files | Clean up after send/future completes |
| Hand-building multipart with wrong CRLF or missing closing boundary | Server cannot parse | Use tested serializer, exact framing |
| Inserting unescaped user filename into header | Risk of malformed structure or header injection | Validate and encode/escape per standard |

## 12. Practice Exercises with Answers

**Exercise 1 — raw vs. multipart.** A REST endpoint requires `PUT /files/42` with an `application/octet-stream` body. Should you use `ofFile` or add multipart framing?  
**Answer:** use `BodyPublishers.ofFile(path)` directly and set the right `Content-Type`; do not add boundaries if the server does not expect them.

**Exercise 2 — file form.** The server requires `multipart/form-data` with `name="document"` and `filename`. You call `.POST(ofFile(path))` and set `Content-Type: multipart/form-data`; what is wrong?  
**Answer:** the body is still just the raw file contents; it lacks delimiters, `Content-Disposition`, and part metadata. You must build standard multipart or use a library.

**Exercise 3 — Unicode length.** A UTF-8 file contains `"Xin chào\n"`. `String.length()` is 9, while file size is 10. Should you set `Content-Length` to 9?  
**Answer:** no. HTTP body length is measured in bytes; let the HTTP client manage length from the publisher.

**Exercise 4 — missing file.** `BodyPublishers.ofFile(path)` throws `FileNotFoundException`. Should you automatically fall back to `BodyPublishers.noBody()` and upload anyway?  
**Answer:** only if business requirements genuinely allow **no file**. If the file is mandatory, report an error instead of silently sending an empty body.

**Exercise 5 — server returns 415.** `send` returns an `HttpResponse` with status 415 without throwing `IOException`. Is that an `HttpClient` bug?  
**Answer:** no. That is a valid HTTP response; verify `Content-Type` and body format against the endpoint contract.

**Exercise 6 — multipart length.** In the `ofInputStream(supplier)` example, `contentLength() == -1`. Does that mean the file has no data?  
**Answer:** no. That means **unknown body length**, not 0; the demo still sends the 10-byte file plus multipart framing.

**Exercise 7 — retry.** The client times out after finishing sending a POST request, and the server may already have created the resource. Should you immediately resend?  
**Answer:** only when you have a deduplication strategy, such as a server-supported idempotency key or checking request status first.

**Exercise 8 — file modified.** One thread creates a publisher from a path, while another thread overwrites the file during upload. Is the uploaded data still guaranteed to be the initial snapshot?  
**Answer:** no such guarantee exists. Keep the file immutable until completion or use a verified snapshot.

**Exercise 9 — security.** User input dictates both the source path and the upload URL. What must you verify first?  
**Answer:** allowed file read scope, real path/symlinks, size, content type, and allowlist of servers permitted to receive data over HTTPS; never send internal files to arbitrary URLs.

## 13. Official References

- [Java SE 11 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): `ofFile`, `ofInputStream`, `ofByteArray`, `noBody`, and core publishers.
- [Java SE 11 — HttpRequest](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html): builder, methods, timeouts, and `BodyPublisher`.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): `send`, `sendAsync`, redirects, connections.
- [Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): handling response bodies, including `ofFile` for downloads.
- [Java SE 11 — Files](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html): `size`, `newInputStream`, `createTempFile`, and file operations.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): lightweight HTTP server used in loopback examples.
- [RFC 7578 — multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578): boundaries, `Content-Disposition`, filename, and part structure.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): meanings of HTTP methods and statuses.

**Guiding principle:** Before writing the request, determine **whether the server expects a raw body or multipart**, along with the method and content type. For raw bytes, `BodyPublishers.ofFile(Path)` is a concise API with lasting value. For form uploads, build proper framing or use a library; in all cases verify bytes, status, file policy, timeouts, and retries rather than assuming a non-throwing send equals a successful upload.