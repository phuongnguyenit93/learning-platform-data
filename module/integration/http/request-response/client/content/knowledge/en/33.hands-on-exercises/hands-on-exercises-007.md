# Uploading and Downloading Large Files and Verifying Memory Bounds

An HTTP client can download a 2 GiB file cleanly in development yet cause out-of-memory failures in production under 20 concurrent requests. The root cause is usually not the HTTP method itself, but **how the request body is produced and how the response body is received**: calling `Files.readAllBytes`, using `BodyHandlers.ofByteArray`/`ofString` on unbounded sources, aggregating all `DataBuffer`s with `collectList`, or allocating too many buffers per connection.

This capstone exercise guides you through **uploading a large file, downloading it back, verifying byte count and SHA-256, and proving memory remains bounded**. We use JDK `HttpClient` as the primary lab path, add a local HTTP server to generate data and inject faults, and then compare Spring `RestClient`/`WebClient`. The solution must remain correct even when the file exceeds the heap limit, the body is truncated, the response fails, the caller cancels, or the server dribbles data slowly.

This lesson belongs to the **Hands-on Exercises** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. The module focuses on reliable HTTP clients: URIs, headers, methods, statuses, authentication, timeouts, retries, connections, observability, and abnormal network testing. All addresses, filenames, checksums, and credentials below are lab examples, not real services.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **streaming** from **buffering the entire** request/response body.
2. Use `BodyPublishers.ofFile` to upload a file without allocating a byte array equal to the file size.
3. Use `BodyHandlers.ofInputStream` to download chunk-by-chunk and close the body with proper lifecycle handling.
4. Generate a 256 MiB–1 GiB test file using a 64 KiB buffer without allocating a 1 GiB array.
5. Verify `Content-Length`, actual bytes received, and SHA-256 checksum against a trusted source.
6. Write to a temporary file on the same filesystem and **atomically publish** only after integrity passes.
7. Enforce a response body limit even when the upstream omits `Content-Length`.
8. Distinguish heap, direct memory, native memory, RSS, page cache, and disk usage.
9. Test under `-Xmx96m` with a 512 MiB file; understand which evidence proves streaming and which does not.
10. Handle timeouts, slow consumers, cancellation, 413/429/5xx errors, partial responses, retries, and resume.
11. Identify when an API requires `multipart/form-data` instead of raw binary PUT.
12. Compare JDK `HttpClient` and Spring `WebClient`/`RestClient` regarding streaming and backpressure.
13. Design a test matrix, observability signals, security guardrails, and acceptance criteria.

**Learner deliverables:** upload/download client source code, local fixture server, result report with file size/hash, heap cap and RSS/GC metrics; at least one body-truncation test; memory and cleanup evaluation table.

## 2. Context and Mandatory Criteria

The `Artifact Gateway` system needs to receive a data package from disk and download it back for verification. Synthetic contract:

| Operation | HTTP contract | Valid outcome |
| --- | --- | --- |
| Upload | `PUT /artifacts/sample.bin` + `application/octet-stream` | `201 Created` with server-computed digest/byte count |
| Download | `GET /artifacts/sample.bin` | `200 OK`, binary body, `Content-Length` if known |
| Metadata | SHA-256/expected length from a trusted manifest | Never trust forgeable values from arbitrary inputs |
| Retry | Disabled by default initially | Separate policy, only when safe and within deadline |
| Storage | Only application-authorized paths | Never allow callers to pick arbitrary files outside the workspace |
| TLS | Lab uses loopback HTTP; production uses verified HTTPS | Never disable SSL trust or hostname verification |

### Suggested Acceptance Criteria

- Test file size **512 MiB**, application running with a **96 MiB** max heap in a controlled Java 17 environment.
- No code reads the entire file into a single `byte[]`, `String`, or `List<DataBuffer>`.
- After upload, the server's received byte count matches the source file size; the server-computed SHA-256 matches the source file's SHA-256.
- After download, the temp file is renamed to the final file **only when** byte count, digest, and HTTP status are all valid.
- On body error/truncation, the final output must never be replaced with a partial file.
- Body streams, output streams, and response resources are closed even on exceptions or cancellation.
- Tests require no Internet or real credentials; use dynamic loopback ports.
- Report includes heap/GC and RSS/native memory; **never equate Xmx with RSS**.
- For concurrent downloads, enforce explicit bounds on request count and buffer count.

**The 512 MiB / 96 MiB figures are an experiment target, not a guarantee that every JDK, HTTP client, and container will consume a fixed RSS.** Passing under a heap cap proves heap usage does not scale with file size during a successful run; it does not prove there are no off-heap memory leaks or disk exhaustion risks.

## 3. What Is Streaming? Not Every "Async" API Streams

~~~text
Buffering the entire response:

Socket -> 1 GB response bytes -> byte[1 GB] -> write disk
                               ^
                        Heavy heap pressure

Chunked streaming:

Socket -> [64 KiB] -> Disk
       -> [64 KiB] -> Disk
       -> [64 KiB] -> Disk
       ...
             ^
       Reused buffer
~~~

Streaming transfers data incrementally without holding the full payload in memory. However, **streaming does not automatically bound memory** if you subscribe to too many concurrent requests, leak buffers, or let data arrive faster than it is processed.

| Approach | Memory scales with file size? | Risk |
| --- | --- | --- |
| `Files.readAllBytes(path)` then `ofByteArray` | Yes | Heap can OOM |
| `BodyPublishers.ofFile(path)` | No full-file app buffer needed | File may mutate mid-attempt, unreadable source |
| `BodyPublishers.ofInputStream(supplier)` | Can be bounded | Faulty supplier/lifecycle/replayability |
| `BodyHandlers.ofByteArray()` | Yes | Loads response into RAM |
| `BodyHandlers.ofString()` | Yes | Adds charset decoding/string overhead |
| `BodyHandlers.ofInputStream()` + chunk copy | Can be bounded | Must close, enforce timeout and byte cap |
| `BodyHandlers.ofFile(path)` | No full-file heap buffer | Writes body before status check; partial-file risk |
| WebClient `bodyToMono(byte[].class)` | Can aggregate large data | `maxInMemorySize` is no substitute for disk streaming |
| WebClient `bodyToFlux(DataBuffer.class)` + file sink | Can be bounded | Must release, cancel, and apply backpressure properly |

### Streaming vs. Asynchronous

`HttpClient.sendAsync` lets the caller avoid blocking a thread while waiting for I/O; if paired with `BodyHandlers.ofByteArray()`, it still buffers the entire large response in heap. Conversely, blocking `HttpClient.send` using `ofInputStream()` + a 64 KiB buffer is still streaming. These two design dimensions are **independent**.

## 4. Separating Five Resource Limits

| Limit | Unit | Not equivalent to |
| --- | --- | --- |
| Java heap `-Xmx` | Heap bytes | Total resident memory |
| Direct/native memory | Netty/JDK buffers, TLS, threads, metaspace | Heap used |
| Process RSS/working set | Resident process memory | Data payload alone; includes runtime, file mappings |
| Disk/scratch quota | Source/temp/target file bytes | Memory and network bandwidth |
| Concurrency | In-flight requests/streams | CPU thread count or TCP connections |

A sound verification measures **all** available dimensions. For example, a 512 MiB file with 64 KiB buffers at concurrency 8 needs only ~512 KiB of **application-allocated copy buffers**; yet the HTTP/TLS runtime, direct buffers, file cache, and callbacks consume additional memory. Never claim the whole process uses only 512 KiB.

### Initial Estimation Formula

~~~text
Application copy buffers ~= concurrent_streams * chunk_bytes

Example:
  8 streams * 64 KiB = 512 KiB

Actual total memory:
  Application heap + codecs/queues
  + direct/native transport buffers
  + TLS and JVM runtime
  + thread stacks + file mappings
~~~

If a response gets aggregated into a `byte[]`, memory can still spike proportionally to file size regardless of small copy chunks. Therefore, always **inspect the final consuming API**, not merely the socket-reading loop.

## 5. Unit Conventions and File Contracts

- `KiB` = 1,024 bytes; `MiB` = 1,024² bytes; `GiB` = 1,024³ bytes.
- 512 MiB = **536,870,912 bytes**, far exceeding a 96 MiB heap.
- `Content-Length` specifies the HTTP message content octet count per semantics; it is not a checksum.
- HTTP/1.1 `Transfer-Encoding: chunked` allows unknown upfront length, though the streaming body must still finish valid framing.
- HTTP/2 carries DATA frames on streams with flow control; never manually add `Transfer-Encoding: chunked`.
- `ETag` is a resource validator, **not guaranteed** to be a SHA-256 or content digest. Never treat `ETag` as a checksum without an explicit upstream contract.
- Reading a file to EOF does not prove data integrity unless the upstream provides a trusted expected size/digest.
- `Content-Encoding: gzip` makes wire byte counts differ from decompressed bytes; verify checksums against the **exact representation** specified by the manifest.

### Sample Manifest

~~~json
{
  "artifactId": "lab-sample",
  "sizeBytes": 536870912,
  "sha256": "64-hex-character-digest-generated-by-lab",
  "contentType": "application/octet-stream",
  "encoding": "identity"
}
~~~

This example illustrates structure; the `sha256` string is a placeholder, **not** a real digest. In the lab, SHA-256 is computed from the local source file. In production, expected digests must come from a trusted manifest, signed metadata, or verified provenance channel.

## 6. End-to-End Practice Workflow

~~~text
1. Generate 512 MiB file using 64 KiB streaming buffer
             |
             v
2. Compute source SHA-256 chunk-by-chunk
             |
             v
3. PUT file via BodyPublishers.ofFile
             |
             v
4. Test server reads request body chunk-by-chunk
             |
             v
5. Server records bytes/hash and returns 201
             |
             v
6. GET download -> BodyHandlers.ofInputStream
             |
             v
7. Write temp file, count bytes, compute SHA-256 per chunk
             |
             +--- bad status/size/hash --> Delete temp, keep final file
             |
             v
8. Atomic move temp -> final file once integrity passes
             |
             v
9. Compare hash/size, peak heap, RSS, direct memory, GC
             |
             v
10. Run faults/concurrency, record report
~~~

Every step requires concrete evidence: byte counts, hashes, counters, metrics, or assertions. Never accept "HTTP 200 means the file must be complete."

## 7. Java 17 Lab Setup

No external HTTP libraries are needed for the core track. APIs used:

- `java.net.http.HttpClient`, `HttpRequest`, `HttpResponse`, `BodyPublishers`, `BodyHandlers`.
- `java.nio.file.Files`, `Path`, `StandardCopyOption`.
- `java.security.MessageDigest`, `java.util.HexFormat`.
- `com.sun.net.httpserver.HttpServer` for loopback fixtures, in module `jdk.httpserver`.
- `ManagementFactory` and `MemoryMXBean` to collect in-process heap metrics.

### Learner Project Layout

~~~text
large-file-http-lab/
  src/main/java/lab/
    LargeFileClient.java
    LocalArtifactServer.java
    GenerateFixture.java
    ClientConfig.java
    DemoRunner.java
  src/test/java/lab/
    LargeFileClientTest.java
  README-lab.md             # Written by the learner
~~~

This is strictly an **example exercise layout**; no extra files are created or built here. If your project uses Java modules, add `requires java.net.http;` and `requires jdk.httpserver;` in `module-info.java` as needed. On the standard classpath, verify module `jdk.httpserver` is present in your JDK distribution.

### Exercise Safety Scope

Run fixtures only on `127.0.0.1`, choosing port `0` for OS-assigned ephemeral ports. Never expose test servers to the Internet or LAN, and never use production tokens. Ensure sufficient scratch disk for the source file, any upload staging, the download temp file, and the final copy—**total disk space can reach two to three times the artifact size**.

## 8. Generating a Large File Without File-Sized RAM Allocation

Use a single reusable buffer to generate reproducible synthetic contents. Start with 64 MiB for smoke tests, then 512 MiB or 1 GiB for heap verification.

~~~java
package lab;

import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Random;

public final class GenerateFixture {
    private static final int CHUNK = 64 * 1024;

    private GenerateFixture() {}

    public static void create(Path target, long bytes)
            throws IOException {
        if (bytes < 0) throw new IllegalArgumentException("bytes < 0");

        byte[] buffer = new byte[CHUNK];
        Random random = new Random(20261211L);

        try (OutputStream out = Files.newOutputStream(target)) {
            long remaining = bytes;
            while (remaining > 0) {
                random.nextBytes(buffer);
                int count = (int) Math.min(remaining, buffer.length);
                out.write(buffer, 0, count);
                remaining -= count;
            }
        }
    }
}
~~~

Benefits: 64 KiB buffer, fixed seed for test reproducibility, and no Internet downloads required. `Random` here generates **test payloads**, not secrets/tokens/keys. For realistic compression/disk benchmarks, use data with realistic distributions and zero PII.

### Why Not Just RandomAccessFile.setLength?

`setLength(512 MiB)` can create a sparse file/hole depending on the filesystem. While useful for file-size metadata tests, it may **not actually write full data blocks**, skewing disk/network behavior relative to production. Writing real chunks with a small buffer exercises the copy/I/O pipeline properly, albeit at real disk/time cost.

## 9. Configuring the Shared JDK HttpClient

~~~java
package lab;

import java.net.http.HttpClient;
import java.time.Duration;

public final class ClientConfig {
    private ClientConfig() {}

    public static HttpClient create() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .version(HttpClient.Version.HTTP_1_1)
                .build();
    }
}
~~~

**In production**, configure proxies, `SSLContext`/mTLS, authenticators, or per-partner limits per trust boundary; always keep TLS hostname verification enabled. Using HTTP/1.1 keeps the JDK `HttpServer` fixture simple and deterministic; enabling HTTP/2 requires server ALPN/H2 support and verifying negotiated `response.version()`.

Never call `newHttpClient()` per chunk or per request. A shared client enables connection reuse, yet **does not bound concurrent file downloads automatically**; enforce bounded concurrency at the application layer.

## 10. Streaming Upload: BodyPublishers.ofFile

For APIs accepting **raw binary PUT** per this contract, pass the `Path` to the JDK `BodyPublisher` rather than reading the entire file into memory:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

static HttpResponse<Void> uploadRaw(
        HttpClient client, URI endpoint, Path source,
        Duration timeout)
        throws Exception {

    if (!Files.isRegularFile(source)) {
        throw new IllegalArgumentException("source is not a file");
    }

    HttpRequest request = HttpRequest.newBuilder(endpoint)
            .timeout(timeout)
            .header("Content-Type", "application/octet-stream")
            .header("Accept", "application/json")
            .PUT(HttpRequest.BodyPublishers.ofFile(source))
            .build();

    HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding());

    if (response.statusCode() != 201) {
        throw new IOException(
                "Upload HTTP status " + response.statusCode());
    }
    return response;
}
~~~

This snippet is an illustrative helper: in a full project, narrow checked exceptions and validate source files/URIs against trusted configuration. `BodyHandlers.discarding()` avoids retaining response/error bodies in RAM, but you must **check status and metadata headers**, never assuming the server received everything simply because `send` did not throw.

### Limitations of ofFile

- The file must not change during transmission. If another process modifies the file concurrently, sent bytes will not match the precomputed hash.
- If the upstream replies early (413/401), I/O may be aborted/cancelled; handle the error outcome without blindly retrying the payload.
- `BodyPublishers.ofFile` does not construct `multipart/form-data`. It streams raw file bytes as the request body.
- On retry or redirect, the publisher may have to replay the source; **still having the file does not make the operation idempotent**.
- For upload mutations, a timeout after sending bytes can leave an `unknown outcome`; use an idempotency key, upload/session ID, or status reconciliation endpoint.
- Response `201` indicates success per the **lab contract**, while production must follow the server contract. For integrity proof, verify byte counts and digests confirmed by the server over a trusted channel.

## 11. Streaming Download: Never Let 200 Mask Body Errors

Upload success alone does not prove two-way streaming. Download handling must distinguish:

1. **Before response:** DNS/connect/TLS/timeout; no status yet.
2. **After headers:** status 200, `Content-Type`, and `Content-Length` can be inspected.
3. **While reading:** `InputStream` can throw `IOException`, hit early EOF, or exceed max bytes.
4. **After reading EOF:** compare actual byte length and expected SHA-256.
5. **Publishing:** atomic move only after all verifications PASS.
6. **Cleanup:** delete the temp file if any step fails.

### Primary API and Contract

~~~java
DownloadResult download(
    HttpClient client,
    URI endpoint,
    Path finalFile,
    long expectedBytes,
    long maxBytes,
    String expectedSha256,
    Duration timeout)
~~~

- `finalFile` is an application-trusted path, **never** taken directly from `Content-Disposition` filenames.
- `expectedBytes` comes from the lab's trusted manifest; `maxBytes` is the operation's quota.
- `expectedSha256` comes from the manifest/source file, never self-asserted from an untrusted requestor header.
- If the response omits `Content-Length`, the client still enforces the cap by **counting actual bytes read**.
- If `Content-Length` is present and disagrees with expected, reject before wasting disk; still verify actual downloaded bytes afterward.
- If the server compresses/transforms the representation, clarify whether the hash applies to decoded or encoded bytes. This exercise sets `Accept-Encoding: identity` and rejects any `Content-Encoding` other than `identity`.
- Never treat `HttpResponse.statusCode()==200` as success before copying and verification complete.

## 12. Complete Code: LargeFileClient.java

The class below implements raw PUT upload and bounded GET download with checksum verification and atomic publish. Each method uses **one 64 KiB buffer**, keeping the file out of heap. Place it in `src/main/java/lab/LargeFileClient.java` in your learner project.

~~~java
package lab;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;

public final class LargeFileClient {

    public static final int CHUNK = 64 * 1024;

    private LargeFileClient() {}

    public record DownloadResult(
            Path path, long bytes, String sha256) {}

    public static HttpResponse<Void> uploadRaw(
            HttpClient client, URI endpoint, Path source,
            Duration timeout)
            throws IOException, InterruptedException {

        Objects.requireNonNull(client);
        Objects.requireNonNull(endpoint);
        Objects.requireNonNull(source);
        Objects.requireNonNull(timeout);

        // Source path must come from trusted application storage.
        if (!Files.isRegularFile(source, LinkOption.NOFOLLOW_LINKS)) {
            throw new IllegalArgumentException("Not a regular source file");
        }

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(timeout)
                .header("Content-Type", "application/octet-stream")
                .PUT(HttpRequest.BodyPublishers.ofFile(source))
                .build();

        // Do not aggregate response bodies (especially large error bodies).
        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());

        if (response.statusCode() != 201) {
            throw new IOException(
                    "Upload failed: HTTP " + response.statusCode());
        }
        return response;
    }

    public static DownloadResult download(
            HttpClient client, URI endpoint, Path finalFile,
            long expectedBytes, long maxBytes,
            String expectedSha256, Duration timeout)
            throws IOException, InterruptedException {

        Objects.requireNonNull(client);
        Objects.requireNonNull(endpoint);
        Objects.requireNonNull(finalFile);
        Objects.requireNonNull(timeout);

        if (expectedBytes < 0 || maxBytes < 0
                || expectedBytes > maxBytes) {
            throw new IllegalArgumentException("Invalid byte budgets");
        }
        if (expectedSha256 == null
                || !expectedSha256.matches("[0-9a-fA-F]{64}")) {
            throw new IllegalArgumentException("Invalid trusted digest");
        }

        // Destination must be configured and ACL-controlled by the app.
        Path destination = finalFile.toAbsolutePath().normalize();
        Path directory = destination.getParent();

        if (directory == null || !Files.isDirectory(directory)) {
            throw new IllegalArgumentException(
                    "Destination parent must exist");
        }

        // Place temp file in the same directory so atomic move is possible.
        Path temp = Files.createTempFile(
                directory, ".artifact-", ".part");

        try {
            HttpRequest request = HttpRequest.newBuilder(endpoint)
                    .timeout(timeout)
                    .header("Accept-Encoding", "identity")
                    .GET()
                    .build();

            HttpResponse<InputStream> response = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            // Always close stream even on 3xx/4xx/5xx or errors.
            try (InputStream body = response.body()) {
                if (response.statusCode() != 200) {
                    throw new IOException(
                            "Download failed: HTTP "
                            + response.statusCode());
                }

                String contentEncoding = response.headers()
                        .firstValue("Content-Encoding")
                        .orElse("identity");

                if (!"identity".equalsIgnoreCase(
                        contentEncoding.trim())) {
                    throw new IOException(
                            "Unexpected Content-Encoding");
                }

                long declared = declaredLength(response.headers());
                if (declared > maxBytes
                        || (declared >= 0
                            && declared != expectedBytes)) {
                    throw new IOException(
                            "Content-Length violates manifest/budget");
                }

                MessageDigest digest = newSha256();
                long count = 0;
                byte[] chunk = new byte[CHUNK];

                try (OutputStream out = Files.newOutputStream(
                        temp, StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING)) {

                    int n;
                    while ((n = body.read(chunk)) != -1) {
                        if (n == 0) continue;

                        // Written this way to prevent count + n overflow.
                        if (count > maxBytes - n) {
                            throw new IOException(
                                    "Download exceeds byte budget");
                        }

                        out.write(chunk, 0, n);
                        digest.update(chunk, 0, n);
                        count += n;
                    }
                }

                // Check only after EOF; status 200 is not completion.
                if (count != expectedBytes
                        || (declared >= 0 && count != declared)) {
                    throw new IOException(
                            "Downloaded byte count mismatch");
                }

                String actualSha = HexFormat.of()
                        .formatHex(digest.digest());

                if (!actualSha.equalsIgnoreCase(expectedSha256)) {
                    throw new IOException("Downloaded SHA-256 mismatch");
                }

                // Fail closed if filesystem does not support atomic move.
                try {
                    Files.move(temp, destination,
                            StandardCopyOption.ATOMIC_MOVE,
                            StandardCopyOption.REPLACE_EXISTING);
                } catch (AtomicMoveNotSupportedException noAtomicMove) {
                    throw new IOException(
                            "Atomic publish required", noAtomicMove);
                }

                return new DownloadResult(
                        destination, count, actualSha);
            }

        } finally {
            // If move succeeded, temp no longer exists.
            // On status/IO/hash error, clean up temp file.
            Files.deleteIfExists(temp);
        }
    }

    public static String sha256(Path file) throws IOException {
        MessageDigest digest = newSha256();
        byte[] chunk = new byte[CHUNK];

        try (InputStream in = Files.newInputStream(file)) {
            int n;
            while ((n = in.read(chunk)) != -1) {
                if (n > 0) digest.update(chunk, 0, n);
            }
        }

        return HexFormat.of().formatHex(digest.digest());
    }

    private static long declaredLength(HttpHeaders headers)
            throws IOException {

        List<String> values = headers.allValues("Content-Length");

        if (values.isEmpty()) return -1L;
        if (values.size() != 1) {
            throw new IOException("Ambiguous Content-Length");
        }

        try {
            long length = Long.parseLong(values.get(0).trim());
            if (length < 0) {
                throw new IOException("Negative Content-Length");
            }
            return length;
        } catch (NumberFormatException invalid) {
            throw new IOException(
                    "Invalid Content-Length", invalid);
        }
    }

    private static MessageDigest newSha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(
                    "SHA-256 unavailable", impossible);
        }
    }
}
~~~

### Memory Efficiency Analysis of the Download Method

`InputStream body = response.body()` is a stream from the HTTP client, not a `byte[]` holding the whole response. Inside the loop:

- `byte[] chunk` is allocated **once** at 64 KiB.
- `out.write(chunk,0,n)` writes one slice to the temp file.
- `digest.update(chunk,0,n)` updates a bounded SHA-256 state.
- `count` tracks processed bytes using `long` to support files > 2 GiB.
- `count > maxBytes - n` prevents integer overflow when checking the budget.
- Both `InputStream` and `OutputStream` are closed via `try-with-resources`.
- Only when `count` and digest match does `Files.move` promote to the destination.
- `finally` deletes the temp file along all failure paths.

**Hidden details:** the API still allocates transport buffers, socket/TLS native memory, file I/O buffers, and GC overhead. This code proves **the application never aggregates the entire body**; it does not by itself prove peak RSS on every JDK.

### Production Clarifications

- `Content-Length` may be absent, especially on chunked HTTP/1.1 or streaming responses.
- Some HTTP clients fail immediately upon invalid `Content-Length` before `declaredLength` executes.
- Checking declared length is only an *early guard*, never a substitute for trusted expected size/hash.
- `Files.move(ATOMIC_MOVE, REPLACE_EXISTING)` behavior depends on filesystem and existing target; test on production volumes. When unsupported, this exercise **fails closed** rather than publishing non-atomically.
- On NFS, network volumes, or Windows antivirus/file-locking, moves can fail; preserve the old file and report the error.
- If overwriting an existing destination is undesirable, switch to unique filenames and reject collisions; never accept unvalidated dynamic caller paths.
- `Files.createTempFile` creates files with filesystem/provider default permissions; production must enforce ACLs, ownership, permissions, and orphaned temp cleanup after crashes.
- Another thread could modify the source file during upload. Hashing before send and trusting server ack afterward does not ensure consistency without an immutable snapshot.
- To prevent disk exhaustion, track quotas and scratch space accounting, not just `maxBytes`.

## 13. Why Not Use BodyHandlers.ofFile for Every Download?

`BodyHandlers.ofFile(target)` lets the JDK stream the body straight to disk, which is efficient for large files:

~~~java
HttpResponse<Path> response = client.send(
        request, HttpResponse.BodyHandlers.ofFile(tempPath));
~~~

However, **the `BodyHandler` is chosen before receiving the HTTP status**. If the server returns 404 with a 5 MiB HTML error page, that HTML gets written to `tempPath` before the application inspects `statusCode()`. If the download aborts, the temp file remains with partial data. If you use this handler:

1. Pass only a **temporary path**, never the final destination.
2. Check status after `send` completes.
3. Verify actual byte length, expected digest, and `Content-Encoding`.
4. Ensure temp cleanup on every failure/cancellation path.
5. Ensure error responses never overwrite critical files.
6. Enforce a byte budget: `ofFile` does not automatically block response bodies exceeding your quota.
7. Atomic move only after validation and tested storage rules pass.

`BodyHandlers.ofInputStream` in section 12 is more flexible for **rejecting bad status or `Content-Length` before touching disk**, and enforcing byte caps inside the read loop. Both approaches can stream; choose based on control, lifecycle, and contract.

## 14. LocalArtifactServer: Fixture Measuring Real Upload/Download

The fixture uses JDK `HttpServer` with one endpoint receiving raw PUT and one serving the file via streaming. The upload server **counts bytes and hashes received data** without retaining the request body in RAM. The download server serves the local file with `InputStream.transferTo`.

~~~java
package lab;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class LocalArtifactServer implements AutoCloseable {

    private static final int CHUNK = 64 * 1024;

    private final HttpServer server;
    private final Path source;
    private final long maxUploadBytes;

    private LocalArtifactServer(
            Path source, long maxUploadBytes) throws IOException {

        this.source = source;
        this.maxUploadBytes = maxUploadBytes;

        server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/upload", this::handleUpload);
        server.createContext("/download", this::handleDownload);
        server.start();
    }

    public static LocalArtifactServer start(
            Path source, long maxUploadBytes) throws IOException {
        return new LocalArtifactServer(source, maxUploadBytes);
    }

    public URI uploadUri() {
        return URI.create(
                "http://127.0.0.1:"
                + server.getAddress().getPort() + "/upload");
    }

    public URI downloadUri() {
        return URI.create(
                "http://127.0.0.1:"
                + server.getAddress().getPort() + "/download");
    }

    private void handleUpload(HttpExchange exchange)
            throws IOException {

        try {
            if (!"PUT".equals(exchange.getRequestMethod())) {
                exchange.sendResponseHeaders(405, -1);
                return;
            }

            MessageDigest digest = sha256Digest();
            byte[] chunk = new byte[CHUNK];
            long count = 0;

            try (InputStream in = exchange.getRequestBody()) {
                int n;
                while ((n = in.read(chunk)) != -1) {
                    if (n == 0) continue;

                    if (count > maxUploadBytes - n) {
                        exchange.sendResponseHeaders(413, -1);
                        return;
                    }
                    digest.update(chunk, 0, n);
                    count += n;
                }
            }

            String hex = HexFormat.of()
                    .formatHex(digest.digest());

            exchange.getResponseHeaders().set(
                    "X-Received-Bytes", Long.toString(count));
            exchange.getResponseHeaders().set(
                    "X-Received-Sha256", hex);

            // -1: response has no body.
            exchange.sendResponseHeaders(201, -1);
        } finally {
            exchange.close();
        }
    }

    private void handleDownload(HttpExchange exchange)
            throws IOException {

        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.sendResponseHeaders(405, -1);
                return;
            }

            exchange.getResponseHeaders().set(
                    "Content-Type", "application/octet-stream");
            exchange.getResponseHeaders().set(
                    "Content-Encoding", "identity");

            long length = Files.size(source);
            // length > 0 in lab; HTTP server uses a fixed-length body.
            exchange.sendResponseHeaders(200, length);

            try (InputStream in = Files.newInputStream(source);
                 OutputStream out = exchange.getResponseBody()) {
                in.transferTo(out);
            }

        } finally {
            exchange.close();
        }
    }

    private static MessageDigest sha256Digest() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(
                    "SHA-256 unavailable", impossible);
        }
    }

    @Override
    public void close() {
        server.stop(0);
    }
}
~~~

### Why Must the Server Fixture Also Stream?

If the test server calls `Files.readAllBytes(source)` and `output.write(bytes)`, the server itself will OOM at 512 MiB when sharing the JVM. Even if the client streams properly, the `-Xmx96m` test would fail and mislead your diagnosis. Fixtures must use fixed buffers/`InputStream.transferTo`, never aggregating whole files.

### Fixture Limitations

- The test server uses HTTP/1.1 on loopback and **does not** test TLS, HTTP/2, or proxies.
- Code has no auth since it binds strictly to `127.0.0.1` for the lab; production requires authentication and authorization.
- It does not persist the uploaded body; it only reads, counts, and hashes to prove the client sent all bytes. To test server-side storage, add a temp file and server-side atomic publish.
- Under high concurrency, `HttpServer`'s default executor can bottleneck. Use a dedicated bounded server executor for load tests and measure server memory; never extrapolate production throughput from this simple fixture.
- If the client aborts upload mid-body, the server may throw `IOException`; the handler must still close the exchange. Never treat a fixture exception as a client bug when the caller intentionally cancelled.

## 15. DemoRunner: Running With a File Larger Than the Heap

Generates the input file, hashes it, uploads it, verifies the server acknowledgment, downloads it, compares byte counts and hashes, and deletes temp files when the experiment finishes.

~~~java
package lab;

import java.net.http.HttpClient;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.lang.management.ManagementFactory;

public final class DemoRunner {

    public static void main(String[] args) throws Exception {
        int sizeMiB = args.length == 0
                ? 64 : Integer.parseInt(args[0]);

        if (sizeMiB < 1 || sizeMiB > 1024) {
            throw new IllegalArgumentException(
                    "Choose 1..1024 MiB for authorized lab");
        }

        long size = sizeMiB * 1024L * 1024L;
        Path dir = Files.createTempDirectory("artifact-lab-");
        Path source = dir.resolve("source.bin");
        Path target = dir.resolve("downloaded.bin");

        try {
            GenerateFixture.create(source, size);

            long sourceBytes = Files.size(source);
            String sourceHash = LargeFileClient.sha256(source);

            HttpClient client = ClientConfig.create();

            try (LocalArtifactServer server =
                         LocalArtifactServer.start(source, size)) {

                HttpResponse<Void> uploaded =
                        LargeFileClient.uploadRaw(
                                client, server.uploadUri(), source,
                                Duration.ofMinutes(5));

                long acknowledgedBytes = Long.parseLong(
                        uploaded.headers()
                                .firstValue("X-Received-Bytes")
                                .orElseThrow());

                String acknowledgedHash = uploaded.headers()
                        .firstValue("X-Received-Sha256")
                        .orElseThrow();

                if (acknowledgedBytes != sourceBytes
                        || !sourceHash.equalsIgnoreCase(
                                acknowledgedHash)) {
                    throw new IllegalStateException(
                            "Server upload receipt does not match");
                }

                LargeFileClient.DownloadResult downloaded =
                        LargeFileClient.download(
                                client, server.downloadUri(),
                                target, sourceBytes, sourceBytes,
                                sourceHash, Duration.ofMinutes(5));

                if (!Files.isRegularFile(target)
                        || Files.size(target) != sourceBytes
                        || !sourceHash.equalsIgnoreCase(
                                downloaded.sha256())
                        || !sourceHash.equalsIgnoreCase(
                                LargeFileClient.sha256(target))) {
                    throw new IllegalStateException(
                            "Downloaded artifact verification failed");
                }

                long heapUsed = ManagementFactory
                        .getMemoryMXBean()
                        .getHeapMemoryUsage().getUsed();

                System.out.println("RESULT=PASS");
                System.out.println("SIZE_BYTES=" + sourceBytes);
                System.out.println("SHA256=" + sourceHash);
                System.out.println("HEAP_USED_AFTER=" + heapUsed);
                System.out.println(
                        "PROTOCOL=" + uploaded.version());
            }
        } finally {
            // Lab cleanup: delete only paths created by this runner.
            Files.deleteIfExists(target);
            Files.deleteIfExists(source);
            Files.deleteIfExists(dir);
        }
    }
}
~~~

### Running on the Learner's Machine

Illustrative commands assume JDK 17, executed from the project directory containing `src/main/java/lab`. Java `HttpServer` requires module `jdk.httpserver` in the runtime.

~~~bash
mkdir -p out

javac --add-modules jdk.httpserver \
  -d out src/main/java/lab/*.java

# Smoke test 64 MiB:
java -Xmx96m --add-modules jdk.httpserver \
  -cp out lab.DemoRunner 64

# Main experiment 512 MiB:
java -Xmx96m --add-modules jdk.httpserver \
  -cp out lab.DemoRunner 512
~~~

These commands are for **learners to execute in the lab**. They were not executed during content authoring; ensure sufficient JDK/CPU/disk capacity and measure actual runtime. On PowerShell, glob expansion/`javac` may differ from Bash; use a build tool or list explicit source files if needed.

**Expected output:** `RESULT=PASS`, `SIZE_BYTES=536870912`, 64-hex-character digest, protocol `HTTP_1_1`. There is no single fixed peak-heap number because it varies with JDK, GC, concurrency, and environment. `HEAP_USED_AFTER` is **not peak heap** and does not prove memory stayed bounded throughout the transfer; the next section measures deeper.

### Runner Limitations

- Because source and downloaded files reside on the same filesystem, OS page cache can make benchmarks look faster than real networks. This lab tests correctness and bounded memory, not production throughput.
- The fixture server and client share the same JVM, so peak heap reflects **both**.
- If another application or antivirus holds a file open, cleanup can fail; never blindly run recursive directory deletes on unverified paths.
- Source hash is computed before upload, then independently hashed on the server upon receipt. If the source mutates between reads, a receipt/hash mismatch indicates the need for immutable snapshots.
- `X-Received-Sha256` from a **trusted fixture server** suffices for lab verification; never treat a self-reported header from a remote untrusted server as an absolute cryptographic guarantee.
- The runner uses `-Xmx96m` to cap heap, which does not cap RSS or direct/native allocations.

## 16. Measuring Heap Properly: Xmx, Used Heap, and Peak Heap

Running `-Xmx96m` sets a JVM **heap ceiling** of roughly 96 MiB; it does not constrain all native allocations. Completing a 512 MiB transfer under a 96 MiB heap cap is solid evidence that neither application nor fixture holds the whole file in heap. Still, you must also:

- Observe **peak heap used** during upload/download, not just after completion.
- Inspect GC pauses and allocation rates. A client allocating millions of short-lived buffers and thrashing GC may avoid OOM while performing terribly.
- Monitor process RSS/working set and container memory limits.
- Track disk usage, file descriptors, and open connections.
- Test under target concurrency; one successful request does not prove 50 concurrent requests succeed.

### Measurement Level 1: Fixed -Xmx

~~~bash
java -Xmx96m --add-modules jdk.httpserver \
  -cp out lab.DemoRunner 512
~~~

If `RESULT=PASS`, the 512 MiB file was uploaded, downloaded, and verified within a **96 MiB heap cap** for the process. Do not infer peak heap was only 64 KiB, because `HttpClient`/JVM/`HttpServer` allocate additional objects and buffers.

### Measurement Level 2: Capturing GC Logs on Java 17

~~~bash
java -Xmx96m \
  -Xlog:gc*:file=gc-lab.log:time,level,tags \
  --add-modules jdk.httpserver \
  -cp out lab.DemoRunner 512
~~~

GC logs expose allocation pressure, stop-the-world pauses, and proximity to the heap limit. Put log files in a learner scratch folder with retention management, and **do not** confuse normal "GC activity" with a memory leak.

### Measurement Level 3: Peak Heap via MemoryPoolMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryType;

for (var pool : ManagementFactory.getMemoryPoolMXBeans()) {
    if (pool.getType() == MemoryType.HEAP
            && pool.getPeakUsage() != null) {
        System.out.println(
                "HEAP_POOL_PEAK " + pool.getName()
                + "=" + pool.getPeakUsage().getUsed());
    }
}
~~~

`getPeakUsage` reports the **observed peak per memory pool**. Pools can peak at different times; **never sum peaks across all pools and call that the simultaneous peak heap**. For a tighter sampled total-heap peak, sample `MemoryMXBean.getHeapMemoryUsage().getUsed()` periodically during execution and track the maximum—while remembering sampling can still miss very brief spikes.

### Sample Results Table: Illustrative Placeholders, Not Measured Data

| Scenario | File size | -Xmx | Upload/download | Peak heap | Peak RSS | Meaning |
| --- | ---: | ---: | --- | --- | --- | --- |
| B1 | 64 MiB | 96 MiB | Expected PASS | Measure | Measure | Smoke test |
| B2 | 512 MiB | 96 MiB | Expected PASS | Measure | Measure | Proves heap does not scale linearly with file size |
| B3 | 1 GiB | 96 MiB | Run to verify | Measure | Measure | Tests larger file |
| B4 | 512 MiB × 8 | 96 MiB | Run to verify | Measure | Measure | Concurrency pressure |
| B5 | 512 MiB | 96 MiB | Expected OOM with anti-pattern | N/A | N/A | Demonstrates harm of full-file buffering |

Never record "PASS" in a report without actually running the test. Record OS/JDK version, exact command, file hash, free disk space, GC collector, and concurrency so results are reproducible.

## 17. Measuring RSS and Native/Direct Memory

### Linux: Inspecting Process RSS or Peak RSS

~~~bash
# GNU time can print peak Resident Set Size:
 /usr/bin/time -v java -Xmx96m \
  --add-modules jdk.httpserver \
  -cp out lab.DemoRunner 512

# While a process is running, using actual PID:
ps -o pid,rss,vsz,comm -p <PID>
grep -E 'VmRSS|VmHWM|VmSize' /proc/<PID>/status
~~~

`VmRSS` = current resident set size, `VmHWM` = high-water mark per kernel semantics, `vsz` = virtual memory size—**not** physical RAM consumed. A JVM can reserve huge virtual address space while keeping RSS low; never equate VSZ with a leak. GNU `/usr/bin/time -v` requires the utility to be installed and is absent in some minimal container images.

### JVM Native Memory Tracking (NMT)

~~~bash
# Enable NMT at JVM startup; adds overhead:
java -Xmx96m \
  -XX:NativeMemoryTracking=summary \
  --add-modules jdk.httpserver \
  -cp out lab.DemoRunner 512

# While the process is running, from another terminal:
jcmd <PID> VM.native_memory summary
jcmd <PID> GC.heap_info
~~~

NMT tracks many **JVM-managed native allocations**, though it does not directly measure total OS RSS or OS page cache. NMT incurs overhead and requires matching user/attach permissions, making it suitable for labs or approved diagnostics—do not enable indiscriminately on all production instances.

### Windows / PowerShell

~~~powershell
# Replace <PID> with the running DemoRunner PID:
Get-Process -Id <PID> |
    Select-Object Id, WorkingSet64, PrivateMemorySize64
~~~

`WorkingSet64` is the Windows-reported resident working set; `PrivateMemorySize64` measures private allocations per OS semantics and is **not equivalent** to Java heap used. Sample as a time series, not just a single snapshot after exit.

### Reading Metrics Inside Containers

Under Docker/Kubernetes, a container limit can trigger an OOMKill before Java heap reaches `-Xmx` if RSS + native + page cache exceeds the cgroup memory limit. Monitor memory usage, working set, OOMKills, direct buffers, and thread stacks. Never set `-Xmx` near 100% of the container limit without leaving headroom for native/runtime overhead.

## 18. Memory Cost Scaling With Concurrency and Backpressure

A streaming download using a 64 KiB copy buffer does not mean total memory stays at 64 KiB across concurrent transfers. With `N` concurrent downloads, application buffers, transport buffers, and file descriptors all multiply.

Simple illustration:

~~~text
1 download:
  1 x 64 KiB copy buffer
  + HttpClient/TLS/socket/native memory

16 downloads:
  16 x 64 KiB = 1 MiB copy buffers
  + 16 response streams/temp files
  + transport queues/connections
  + native memory, threads, disk IO
~~~

**Cap concurrent transfers per SLO, not per expected daily file count.** With `Semaphore(4)`, the application permits at most four in-flight transfers; for fairness, use `new Semaphore(4,true)` with a permit acquisition deadline.

~~~java
import java.util.concurrent.Semaphore;

Semaphore transfers = new Semaphore(4, true);

public void runWithTransferLimit(
        Runnable task) throws InterruptedException {

    transfers.acquire();
    try {
        task.run();
    } finally {
        transfers.release();
    }
}
~~~

This example caps operations inside the critical section, not callers **waiting on the semaphore** or an executor queue. Production should combine bounded queues, acquisition timeouts (e.g., `tryAcquire`), request cancellation, and upstream backpressure so thousands of waiting threads do not pile up.

### HTTP/2 Streams Do Not Eliminate Quotas

One HTTP/2 connection multiplexes many streams, yet shares TCP congestion control, connection-level flow-control windows, and memory buffers. `SETTINGS_MAX_CONCURRENT_STREAMS` is a per-peer/connection/direction transport bound, **not** an app-level download quota. Even with efficient multiplexing, applications must bound disk writes, memory, and open temp files.

## 19. Timeouts: Reading Long Bodies Differs From Request Timeout

`HttpClient.Builder.connectTimeout` bounds establishing new connections; `HttpRequest.Builder.timeout` bounds the request per JDK semantics. Yet with `BodyHandlers.ofInputStream`, `send()` can return as soon as headers arrive, before the application reads the full body.

In particular, a server sending one byte per second stays under byte caps while dragging transfers out for hours. Therefore separate:

| Timeout/deadline | Protects against |
| --- | --- |
| Connect timeout | DNS/connect phase per JDK behavior |
| Request timeout | Request phase monitored by the JDK |
| Response/read idle timeout | No 1:1 public JDK per-read timeout equivalent to `URLConnection.setReadTimeout` |
| Overall operation deadline | Upload/download, hashing, disk write, and retries/backoff combined |
| Semaphore/pool acquire timeout | Waiting for a concurrency or pool permit |
| Storage operation deadline | Slow or full filesystems |

### A Pragmatic Overall Deadline Pattern

The orchestration layer tracks a `Future` for the entire operation:

~~~java
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static <T> T withOperationDeadline(
        ExecutorService workers,
        java.util.concurrent.Callable<T> operation,
        Duration budget) throws Exception {

    Future<T> future = workers.submit(operation);

    try {
        return future.get(budget.toMillis(), TimeUnit.MILLISECONDS);
    } catch (TimeoutException expired) {
        future.cancel(true);  // Best effort interruption.
        throw expired;
    }
}
~~~

**Crucial note:** `future.cancel(true)` does not guarantee blocking socket/file I/O aborts immediately or that the server stops work. Production needs a cancellation owner able to **close the response `InputStream`** and delete temp files; sometimes an asynchronous `BodySubscriber` is required for cleaner subscription cancellation. Never spawn a new executor per request or use unbounded queues.

### Sizing Deadlines for Large Files

A 5-second timeout for 1 GiB over a 10 MB/s link is impossible even when healthy. Base budgets on:

- Expected file size and minimum throughput.
- RTT, TLS handshakes, and rate limits.
- Disk read/write and checksum time.
- Connection reuse vs. cold-start overhead.
- Actual failure/throughput rates and caller SLOs.
- Remaining retry budget (if retries are permitted).

Never "fix" errors by setting all timeouts to infinity; if too many transfers compete for bandwidth/disk, lower concurrency or queue asynchronously.

## 20. Multipart/form-data Is Not Raw Binary PUT

The lab API accepts raw bytes:

~~~http
PUT /upload HTTP/1.1
Content-Type: application/octet-stream

<file bytes>
~~~

Another API may require:

~~~http
POST /upload HTTP/1.1
Content-Type: multipart/form-data; boundary=abc123

--abc123
Content-Disposition: form-data; name="file"; filename="sample.bin"
Content-Type: application/octet-stream

<file bytes>
--abc123--
~~~

With multipart, the request body wraps file bytes in **boundaries, part headers, and CRLFs**. Calling `BodyPublishers.ofFile` with a `multipart/form-data` header fails upstream parsing because the multipart envelope is missing.

### Streaming Multipart via JDK BodyPublisher

On Java 17, you can compose a multipart body using `BodyPublishers.concat` (single-file-part illustration; verify your upstream's exact contract):

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.net.http.HttpRequest;

String boundary = "b-" + UUID.randomUUID();
String prefix =
        "--" + boundary + "\r\n"
        + "Content-Disposition: form-data; "
        + "name=\"file\"; filename=\"sample.bin\"\r\n"
        + "Content-Type: application/octet-stream\r\n"
        + "\r\n";
String suffix = "\r\n--" + boundary + "--\r\n";

HttpRequest.BodyPublisher multipart =
        HttpRequest.BodyPublishers.concat(
                HttpRequest.BodyPublishers.ofByteArray(
                        prefix.getBytes(StandardCharsets.US_ASCII)),
                HttpRequest.BodyPublishers.ofFile(source),
                HttpRequest.BodyPublishers.ofByteArray(
                        suffix.getBytes(StandardCharsets.US_ASCII)));

HttpRequest request = HttpRequest.newBuilder(uploadUri)
        .header("Content-Type",
                "multipart/form-data; boundary=" + boundary)
        .POST(multipart)
        .build();
~~~

**Security point:** `filename` inside the part header must be sanitized/allowlisted, never accepting raw filenames containing CR/LF, quotes, path traversal, or Unicode control characters. `UUID` here only generates a multipart boundary; it is not an authorization token. For APIs expecting multiple form fields, append each part with proper `Content-Disposition`; for complex payloads, prefer a tested multipart encoder library.

### Multipart Can Still Stream

`BodyPublishers.concat` chains publishers without allocating a file-sized byte array: prefix/suffix are tiny while the file streams from disk. Still verify repeatability, size limits, cancellation, and server behavior. When retrying multipart mutations, enforce idempotency policies and guarantee identical byte replay.

## 21. Avoiding Full-File Buffering Anti-Patterns

| Anti-pattern | Why it is dangerous | Replacement |
| --- | --- | --- |
| `byte[] all = Files.readAllBytes(file)` for 1 GiB | Giant array, OOM | `BodyPublishers.ofFile` |
| `HttpResponse<byte[]>` via `ofByteArray()` for large download | Heap scales with response size | `ofInputStream` or temp `ofFile` |
| `BodyHandlers.ofString()` for binary files | High memory, charset corruption | Stream raw bytes |
| WebClient `bodyToMono(byte[].class)` | Aggregates full response | `bodyToFlux(DataBuffer.class)` + bounded file sink |
| `collectList()` on a `DataBuffer` stream | Retains all buffers | Write/consume each buffer incrementally |
| `DataBufferUtils.join(flux)` on unbounded payload | Aggregates or builds huge composite buffer | Streaming write + byte cap |
| `ByteArrayOutputStream` for full upload | Memory scales with file | `FileSystemResource`/`ofFile` |
| Raising `maxInMemorySize` to 1 GiB | Masks architectural flaw | Stream with response byte budget |
| `ofFile(targetFinal)` directly | Partial/error body corrupts final file | Temp + verify + atomic publish |
| Creating new `HttpClient`/`WebClient` per transfer | Socket pool/TLS churn | Shared client/transport |
| Not closing `InputStream` | Leaks connections/FDs and queues | `try-with-resources` |
| Ignoring cancellation | Leaks temp files and streams | Cleanup owner, deadline, `finally` |
| Unbounded concurrent downloads | RSS/FD/disk spike | `Semaphore`, bounded queue |
| Measuring heap only after completion | Misses peaks | GC logs, peak usage, RSS |
| "Heap is below Xmx so no leak" | Ignores native/RSS | Measure direct/native/container memory |

Never deploy a 1 GiB full-buffering anti-pattern into production to "demonstrate OOM"; if comparing behaviors, run in an isolated sandbox/lab process with memory limits and monitoring, and never catch `OutOfMemoryError` to keep running normally.

## 22. Spring WebClient: Streaming vs. Changing maxInMemorySize

Some applications in this module use **Spring WebClient + Reactor Netty**. With reactive bodies, many memory bugs stem from aggregating `DataBuffer`s or failing to release buffers on cancellation.

### Uploading a File With Resource

~~~java
import java.nio.file.Path;
import java.time.Duration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Path source = Path.of("/trusted/staging/sample.bin");

ExchangeStrategies codecs = ExchangeStrategies.builder()
        .codecs(config -> config.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();

WebClient webClient = WebClient.builder()
        .baseUrl("https://files.partner.example")
        .exchangeStrategies(codecs)
        .build();

Mono<Void> upload = webClient.put()
        .uri("/artifacts/sample.bin")
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .bodyValue(new FileSystemResource(source))
        .retrieve()
        .toBodilessEntity()
        .then();

// Block only on main/test or blocking-permitted threads,
// NEVER block on the Reactor event-loop:
upload.block(Duration.ofMinutes(5));
~~~

`FileSystemResource` lets the HTTP message writer read the file as a resource rather than your code allocating a full `byte[]`. Still, exact streaming, zero-copy file transfer, and buffer allocations depend on connector and version. **Measure with profiler/heap/RSS**, never assuming bounded memory solely from the `Resource` type.

### What Aggregation Does maxInMemorySize Guard?

`maxInMemorySize(256 KiB)` primarily bounds memory aggregated by decoders/codecs when materializing objects; it is **not** a total heap limit or byte cap for a response streamed via `Flux<DataBuffer>`. A 2 GiB file can stream cleanly with a 256 KiB codec limit when not aggregated; conversely, calling `bodyToMono(byte[].class)` will reject or require buffering up to that limit depending on implementation.

**Anti-pattern:**

~~~java
// Do not use for large files:
byte[] entireFile = webClient.get()
        .uri("/artifacts/sample.bin")
        .retrieve()
        .bodyToMono(byte[].class)
        .block();
~~~

### Download Core Using DataBufferUtils.write

A minimal streaming core—**not yet a complete production implementation**:

~~~java
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Path temp = Path.of("/trusted/staging/download.part");

Mono<Path> written = webClient.get()
        .uri("/artifacts/sample.bin")
        .exchangeToMono(response -> {
            if (response.statusCode().value() != 200) {
                return response.releaseBody().then(
                        Mono.error(new IllegalStateException(
                                "Unexpected download status")));
            }

            return DataBufferUtils.write(
                    response.bodyToFlux(DataBuffer.class),
                    temp,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.TRUNCATE_EXISTING,
                    StandardOpenOption.WRITE);
        });
~~~

With `DataBufferUtils.write(..., Path, ...)`, verify buffer-release semantics on your pinned Spring Framework version; the `OutputStream` overload has different buffer-release contracts. Test every **error/cancel/discard** path to ensure zero leaks of `DataBuffer`, responses, or file handles.

**Do not stop at `written.block()`.** You still must enforce the byte budget **during streaming**, check status/`Content-Length`, hash/verify the temp file, atomically publish, and delete temp on failure/cancellation. Blocking filesystem/hashing steps belong on `Schedulers.boundedElastic()` or dedicated workers, never on the event loop. Use `Mono.usingWhen`/resource management cleanly in reactive lifecycles; if unsure, a dedicated concurrency-bounded JDK blocking streaming adapter is safer than a leaky reactive pipeline.

### Backpressure and Pooled Direct Memory

When consuming `Flux<DataBuffer>`, buffers may wrap off-heap **pooled Netty `ByteBuf`s**. Holding `DataBuffer`s in a `List`, consuming too slowly without backpressure, or forgetting to release discarded buffers raises direct memory even with low `-Xmx`. Monitor direct memory, Reactor Netty connection metrics, leak detectors (in tests only), and verify cancellation.

## 23. Spring RestClient: Streaming Inside the exchange Callback

Spring `RestClient` is a blocking API backed by `JdkClientHttpRequestFactory` or Apache HttpComponents. When responses can be large, avoid:

~~~java
// Anti-pattern when response is not guaranteed small:
byte[] all = restClient.get()
        .uri("https://files.partner.example/artifacts/sample.bin")
        .retrieve()
        .body(byte[].class);
~~~

With `RestClient` `exchange` (Spring Framework 6.1+), process the response stream **directly inside the callback**:

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import org.springframework.web.client.RestClient;

// RestClient is already configured with request factory, TLS, auth.
// temp must be an application-managed safe path.

Path written = restClient.get()
        .uri("https://files.partner.example/artifacts/sample.bin")
        .exchange((request, response) -> {
            if (response.getStatusCode().value() != 200) {
                throw new java.io.IOException(
                        "Download HTTP status "
                        + response.getStatusCode().value());
            }

            byte[] buffer = new byte[64 * 1024];

            try (InputStream in = response.getBody();
                 OutputStream out = Files.newOutputStream(temp)) {

                int n;
                while ((n = in.read(buffer)) != -1) {
                    if (n > 0) out.write(buffer, 0, n);
                }
            }
            return temp;
        });
~~~

This is an **illustrative streaming kernel** lacking `maxBytes`, hashing, and atomic publish, and is unsafe for production without them. Some request factories or interceptors buffer requests/responses, so measure memory on the exact Spring client stack with observations, interceptors, and the real connector enabled.

**Ownership note:** the `exchange` callback is where the response body must be consumed; never store an `InputStream` returned inside the callback to read after the callback exits, as Spring closes the response then. With raw JDK `HttpClient` and `ofInputStream`, the caller owns the stream and must close it explicitly.

## 24. Choosing HTTP/1.1 vs. HTTP/2 and What Changes for Large Files

| Aspect | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Request exchange | Usually one active exchange per connection | Multiple streams per connection |
| Body transfer | `Content-Length` or chunked | DATA frames, no chunked `Transfer-Encoding` |
| Concurrency | Multiple connections/pool | Streams + peer stream limit |
| Backpressure | Socket/consumer flow | Stream and connection flow-control windows |
| Packet loss | Multiple TCP connections can isolate impact | Streams sharing one TCP connection suffer together |
| File writes | Application still needs chunked I/O | Still needs chunked I/O and byte cap |
| Memory cap | Not enforced by protocol alone | Not enforced by protocol alone |
| Retry/resume | Contract-based | Contract-based; not automatically safer |

With HTTP/2, one 1 GiB download and many small GETs may share one connection; flow control and bandwidth contention affect tail latency. **Never allow unbounded stream counts** simply because socket count is low. When benchmarking H1 vs. H2, record negotiated `HttpResponse.version()`, p95/p99, active streams, memory/RSS, and bytes transferred.

### Gzip/Compression and Decompression Bombs

In the raw binary lab, the client sends `Accept-Encoding: identity` to keep integrity simple. A gateway might still return `Content-Encoding: gzip`, or an API may serve application-compressed files. If decompressing:

- Distinguish compressed wire bytes from decompressed disk bytes.
- Enforce a **decompressed byte budget** to stop zip bombs.
- Compute checksums on the exact representation declared by the manifest.
- Never trust pre-decompression `Content-Length` as the final file size.
- Test a 1000:1 compressed payload in a sandbox to verify decoded quotas—never in production.

## 25. Retries, Idempotency, and Resumable Uploads/Downloads

### What If PUT Times Out After Sending All Bytes?

~~~text
Client                  Server
   |------ PUT file ------>|
   |                       | server stores/commits
   |<---- connection reset |
   |
   +-- response unknown
~~~

HTTP PUT has idempotent semantics, yet server implementations can still create non-idempotent audit events/side effects or save partial files before resetting. Never "retry every `IOException`" without a contract. When retrying:

- Body must be replayable from an immutable snapshot.
- Operation/correlation/idempotency keys must stay stable.
- Server must define replace/overwrite/resume semantics.
- Caller must have remaining overall deadline and upstream must not be 429/overloaded.
- Provide an upload status/checksum query endpoint when the prior outcome is unknown.
- Never stack unbudgeted retries across gateway, JDK client, Spring, and application layers simultaneously.

### Download Resume With Range

HTTP supports byte ranges when the server and representation permit. Resuming is safe only when verifying:

~~~http
GET /artifacts/sample.bin HTTP/1.1
Range: bytes=1048576-
If-Range: "strong-etag-from-previous-response"
~~~

If the server returns `206 Partial Content`, verify `Content-Range` starts at the exact requested offset, total length/representation matches, and the validator is strong. If the server returns `200 OK` to a Range request, **never append** to the partial file; restart from byte 0. On `416 Range Not Satisfiable`, verify offset, expected total, and trusted checksum—never assume completion.

**Never use a weak ETag to guarantee byte-for-byte resume.** Resume only with strong validators or a manifest version/digest locking the exact representation, and always verify SHA-256 on the completed file. Resume saves bandwidth at the cost of state complexity and version-mixing risks if mishandled.

### Session/Chunked Uploads

For multi-GiB files over unstable networks, an upload session API typically supports:

1. Creating a session and receiving an upload ID.
2. Splitting the file into parts with offsets/part numbers.
3. Uploading each part with checksums/ETags per contract.
4. Querying committed parts/offsets.
5. Completing the session and verifying the final digest.
6. Aborting the session and cleaning up on failure.

This is an **application protocol** (e.g., multipart upload or resumable upload API), not something provided automatically by `BodyPublishers.ofFile`. Never confuse MIME `multipart/form-data` with server-side part/session multipart uploads.

## 26. Security and Privacy of File Operations

Large files often carry sensitive data, so memory safety must pair with security:

- Never allow callers to pass arbitrary upload `Path`s or download destinations from HTTP inputs without validation and authorization.
- Never trust `Content-Disposition` `filename` directly for disk paths: sanitize names, block `../`, symlinks/hardlinks, and path traversal.
- Validate target directories before creating temp files; enforce ACLs/ownership and defend against symlink races per threat model.
- Use HTTPS with certificate/hostname verification in production; loopback HTTP in the lab is not a production security model.
- Never log signed URLs, tokens, cookies, or file contents; log only operation/template, status, and category.
- Validate file size before upload and actual bytes during download; enforce disk quotas and cleanup policies.
- If files undergo malware/DLP scanning, quarantine first and publish only after scans/validation PASS.
- For checksums, trust **the manifest source**: a response header self-reporting a hash does not prove the file is authorized.
- If exposing a download proxy endpoint, enforce scheme/host/IP-range allowlists to prevent SSRF.
- When unpacking archives, enforce limits on total unpacked bytes, entry count, and paths; small compressed size does not mean safe.
- Temp files can remain after process crashes; schedule cleanup matching exact prefix/owner and retention rules without deleting another process's active files.
- Never place real user files into test fixtures or centralized logs.

### Atomic Move Does Not Replace fsync/Durability

Atomic rename/move prevents consumers from observing partial files **on supporting filesystems**, yet does not guarantee data is flushed durably across power loss. Workloads requiring crash durability may need `FileChannel.force`/fsync on both file and parent directory per OS/filesystem semantics, durable storage protocols, and crash-consistency tests. This lab focuses on **never publishing unverified contents**, not claiming atomic rename alone guarantees power-loss durability.

## 27. JUnit 5: Testing Uploads, Checksums, and Cleanup

Every test uses `@TempDir`, ephemeral ports, and loopback servers—zero Internet access, zero real credentials. The test suite below uses `GenerateFixture`, `LocalArtifactServer`, `ClientConfig`, and `LargeFileClient` from earlier sections.

~~~java
package lab;

import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class LargeFileClientTest {
    @TempDir
    Path dir;

    private HttpClient client() {
        return ClientConfig.create();
    }

    private static long countPartialFiles(Path folder)
            throws IOException {
        try (var paths = Files.list(folder)) {
            return paths.filter(p -> p.getFileName().toString()
                    .startsWith(".artifact-")).count();
        }
    }

    @Test
    void uploadAndDownloadSameBytes() throws Exception {
        long size = 2L * 1024 * 1024;
        Path source = dir.resolve("source.bin");
        Path target = dir.resolve("final.bin");
        GenerateFixture.create(source, size);
        String expectedSha = LargeFileClient.sha256(source);

        try (LocalArtifactServer server =
                     LocalArtifactServer.start(source, size)) {

            var receipt = LargeFileClient.uploadRaw(
                    client(), server.uploadUri(), source,
                    Duration.ofSeconds(30));

            assertEquals(201, receipt.statusCode());
            assertEquals(Long.toString(size),
                    receipt.headers()
                            .firstValue("X-Received-Bytes")
                            .orElseThrow());
            assertEquals(expectedSha,
                    receipt.headers()
                            .firstValue("X-Received-Sha256")
                            .orElseThrow());

            var saved = LargeFileClient.download(
                    client(), server.downloadUri(), target,
                    size, size, expectedSha, Duration.ofSeconds(30));

            assertEquals(size, saved.bytes());
            assertEquals(expectedSha, saved.sha256());
            assertEquals(size, Files.size(target));
            assertEquals(expectedSha,
                    LargeFileClient.sha256(target));
        }
        assertEquals(0, countPartialFiles(dir));
    }

    @Test
    void badShaNeverReplacesExistingArtifact() throws Exception {
        long size = 1024 * 1024L;
        Path source = dir.resolve("source.bin");
        Path target = dir.resolve("final.bin");
        GenerateFixture.create(source, size);
        Files.writeString(target, "KEEP_VALID_OLD_FILE");

        String actualSha = LargeFileClient.sha256(source);
        String wrongSha = (actualSha.charAt(0) == '0' ? "1" : "0")
                + actualSha.substring(1);

        try (LocalArtifactServer server =
                     LocalArtifactServer.start(source, size)) {

            assertThrows(IOException.class,
                    () -> LargeFileClient.download(
                            client(), server.downloadUri(), target,
                            size, size, wrongSha,
                            Duration.ofSeconds(30)));
        }

        assertEquals("KEEP_VALID_OLD_FILE",
                Files.readString(target));
        assertEquals(0, countPartialFiles(dir));
    }

    @Test
    void invalidByteBudgetsFailBeforeTransfer() throws Exception {
        Path source = dir.resolve("source.bin");
        Path target = dir.resolve("final.bin");
        GenerateFixture.create(source, 1024);

        try (LocalArtifactServer server =
                     LocalArtifactServer.start(source, 1024)) {

            assertThrows(IllegalArgumentException.class,
                    () -> LargeFileClient.download(
                            client(), server.downloadUri(), target,
                            1024, 512, "0".repeat(64),
                            Duration.ofSeconds(10)));
        }

        assertFalse(Files.exists(target));
        assertEquals(0, countPartialFiles(dir));
    }

    @Test
    void http404DoesNotPublishPartialData() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/missing", exchange -> {
            try {
                exchange.sendResponseHeaders(404, -1);
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            URI missing = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort() + "/missing");
            Path target = dir.resolve("final.bin");
            Files.writeString(target, "OLD_GOOD_BYTES");

            assertThrows(IOException.class,
                    () -> LargeFileClient.download(
                            client(), missing, target,
                            100, 100, "0".repeat(64),
                            Duration.ofSeconds(3)));

            assertEquals("OLD_GOOD_BYTES",
                    Files.readString(target));
            assertEquals(0, countPartialFiles(dir));
        } finally {
            server.stop(0);
        }
    }
}
~~~

### Interpreting Results Properly

- The upload/download test compares **both byte count and SHA-256 computed on both ends**, not merely HTTP 201/200.
- The bad-digest test ensures the existing valid final file stays intact and temp files are removed.
- `invalidByteBudgetsFailBeforeTransfer` only tests the input guard (`expectedBytes > maxBytes`); it does **not** yet prove capping when a streaming response unexpectedly exceeds the limit.
- The 404 test proves error responses never publish or overwrite the final file.
- Unit tests use small files for speed; run 512 MiB under `-Xmx96m` in a separate **process-level test**, never extrapolating peak heap from `@TempDir` runs alone.

## 28. Fault Test: Server Declares Content-Length but Truncates Mid-Body

Use raw `ServerSocket` to return HTTP 200 with `Content-Length: 4096` while transmitting only 5 bytes. This fixture is **permitted on loopback**, never against production endpoints.

~~~java
// Place inside a JUnit method with @TempDir Path dir.
import static org.junit.jupiter.api.Assertions.*;

import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

try (ServerSocket listener = new ServerSocket(
        0, 1, InetAddress.getByName("127.0.0.1"))) {

    listener.setSoTimeout(3000);
    var executor = Executors.newSingleThreadExecutor();

    try {
        var worker = executor.submit(() -> {
            try (Socket peer = listener.accept()) {
                peer.setSoTimeout(2000);
                var lines = new java.io.BufferedReader(
                        new java.io.InputStreamReader(
                                peer.getInputStream(),
                                StandardCharsets.US_ASCII));

                String line;
                while ((line = lines.readLine()) != null
                        && !line.isEmpty()) {
                    // GET has no request body.
                }

                String response =
                        "HTTP/1.1 200 OK\r\n"
                        + "Content-Type: application/octet-stream\r\n"
                        + "Content-Length: 4096\r\n"
                        + "Connection: close\r\n"
                        + "\r\n"
                        + "HELLO";

                peer.getOutputStream().write(
                        response.getBytes(StandardCharsets.US_ASCII));
                peer.getOutputStream().flush();
                // Close socket immediately even though body is incomplete.
            } catch (java.io.IOException failure) {
                throw new RuntimeException(failure);
            }
        });

        URI endpoint = URI.create(
                "http://127.0.0.1:"
                + listener.getLocalPort() + "/download");
        Path target = dir.resolve("final.bin");

        assertThrows(java.io.IOException.class,
                () -> LargeFileClient.download(
                        ClientConfig.create(), endpoint, target,
                        4096, 4096, "0".repeat(64),
                        Duration.ofSeconds(3)));

        assertFalse(Files.exists(target));
        worker.get(3, TimeUnit.SECONDS);
    } finally {
        executor.shutdownNow();
    }
}
~~~

The JDK may signal a framing/EOF error as soon as `InputStream.read` sees fewer bytes than `Content-Length`. Even if a transport returns EOF cleanly without throwing, the client must still reject because **actual bytes differ from `expectedBytes`** or the digest mismatches. Key invariant: no final file published, no stream or temp file leaked.

Extension fault scenarios: chunked body missing its terminating chunk, reset before/after headers, 200 omitting `Content-Length` while exceeding quota, cancelling `BodyHandler` mid-stream, disk full, bad checksum, unexpected 206, and early 413 during upload. For OS/network-generated errors, never assert exact exception message strings across all JDKs.

## 29. Mandatory Test Matrix

| ID | Scenario | What must be proven |
| --- | --- | --- |
| F01 | Generate 64 MiB in chunks | Exact size; heap does not scale with file |
| F02 | Generate 512 MiB | No 512 MiB `byte[]` allocated |
| U01 | Upload 2 MiB | HTTP 201, server bytes/hash match |
| U02 | Upload 512 MiB | No OOM under chosen heap cap |
| U03 | Upload returns 413 | Error caught, no infinite retry |
| U04 | Upload reset after commit | Do not assert business failure blindly |
| U05 | Source file mutates | Snapshot/contract integrity enforced |
| U06 | Multipart API | Exact boundaries and `Content-Disposition` |
| D01 | Download 2 MiB | Exact SHA-256 and byte count |
| D02 | Download 512 MiB | Atomic publish; bounded memory |
| D03 | HTTP 404/503 | Final file never overwritten |
| D04 | `Content-Length` exceeds quota | Rejected before/at start of transfer |
| D05 | Chunked/no `Content-Length` exceeds quota | Rejected inside read loop |
| D06 | Truncated body vs. `Content-Length` | Never published |
| D07 | Exact bytes but wrong hash | Never published |
| D08 | `Content-Encoding` other than `identity` | Rejected per lab contract |
| D09 | Unexpected 206 | Never appended |
| D10 | Temp disk full | Clear error and cleanup |
| D11 | Atomic move unsupported | Fails closed |
| D12 | Slow-drip body | Deadline/cancellation owner acts |
| D13 | Cancel mid-body | Closes `InputStream`, deletes temp |
| M01 | 64 MiB, `-Xmx96m` | PASS + measured heap/RSS |
| M02 | 512 MiB, `-Xmx96m` | PASS + measured heap/RSS |
| M03 | 1 GiB, `-Xmx96m` | Actual environment measurement |
| M04 | 8 concurrent downloads | Bounded concurrency and queues |
| M05 | WebClient `bodyToMono(byte[])` | Decoder/aggregation limit tested |
| M06 | WebClient `DataBuffer` streaming | Direct memory/leak checks |
| N01 | TCP refused/connect timeout | No destination file created |
| N02 | Invalid TLS cert | Fails closed |
| N03 | Proxy 407 | Not confused with origin HTTP 401 |
| N04 | HTTP/2 multiplexed large load | Streams, p99, memory quota |
| R01 | Upload timeout after commit | Idempotency/reconciliation |
| R02 | GET Range 206 exact offset | Full SHA-256 matches |
| R03 | GET Range returns 200 | No faulty append |

Fast, deterministic cases should run on every PR. Disk/bandwidth-heavy tests or those requiring TLS/network shaping run in a controlled integration/soak suite with timeouts and resource quotas. Never rely on a local loopback test alone to size production throughput.

## 30. Metrics and Logs to Prove Zero Memory Regressions

Do not just log "download succeeded." Record phase, byte counts, integrity status, and resources:

| Metric | Purpose |
| --- | --- |
| `transfer_duration_seconds` | End-to-end including body/hash/publish |
| `transfer_bytes_total` | Actual uploaded/downloaded bytes |
| `transfer_active` | Concurrent active transfers |
| `transfer_rejected_total` | Rejected due to quota/concurrency |
| `transfer_integrity_failure_total` | Hash/length mismatches |
| `transfer_timeout_total` | Deadline/transport timeouts |
| `transfer_partial_cleanup_total` | Temp cleanups after errors |
| `jvm_memory_used_bytes` | Heap/non-heap usage |
| `process_resident_memory_bytes` | Process RSS |
| `jvm_buffer_memory_used_bytes` | Direct/mapped buffers if exposed |
| `jvm_gc_pause_seconds` | GC pause duration |
| `connection_pool_pending` | Pending requests if connector exposes it |
| `file_descriptor_count` | Socket/file-handle leak tracking if OS supports it |

**Illustrative** structured log example, not actual test output:

~~~json
{
  "event": "artifact_download_completed",
  "dependency": "artifact-gateway",
  "operation": "artifact.download",
  "uriTemplate": "/artifacts/{artifactId}",
  "httpStatus": 200,
  "protocol": "HTTP_1_1",
  "bytes": 536870912,
  "integrity": "verified",
  "durationMs": 61000
}
~~~

Never put signed URLs, tokens, cookies, unsanitized filenames, file bodies, user IDs, hashes of sensitive data, or trace IDs into metric labels. Metric tags use bounded values like operation/template/status/error category; trace IDs belong in access-controlled logs and traces.

## 31. Practice Workflow and Submitting Evidence

**Turn 1 — Pick the workload.** Start with 64 MiB, then 512 MiB, and only test 1 GiB if disk quota allows. Record CPU, RAM/cgroup limits, JDK version, filesystem, free disk, OS, JVM flags, and concurrent transfer count. Avoid changing multiple variables in one run.

**Turn 2 — Verify data integrity.** Generate the file with `GenerateFixture`, compute source SHA-256 and byte count. Upload via `BodyPublishers.ofFile`, checking the fixture's independently calculated ack bytes/hash. Download via `BodyHandlers.ofInputStream`, verify bytes/hash, and atomically move.

**Turn 3 — Verify heap bounds.** Run `-Xmx96m` at 64 MiB and then 512 MiB. Capture GC logs and peak heap; capture peak RSS/NMT in an independent run with identical settings. Never report `HEAP_USED_AFTER` as peak heap.

**Turn 4 — Inject faults.** Test HTTP 404, mismatched `Content-Length`, wrong checksum, truncated response bytes, and temp publish failures. Assert the old final file stays untouched and temp files are removed. When testing network faults, classify pre-header vs. post-header errors accurately.

**Turn 5 — Concurrency.** Scale from 1 to 2, 4, and 8 transfers with explicit limits. Track p95/p99, heap, RSS, FDs, disk throughput, and in-flight queues. If RSS nears limits or pending counts climb, reduce concurrency before raising timeouts.

**Turn 6 — Compare connectors.** If completing the optional Spring track, use `FileSystemResource` for upload and `DataBuffer` streaming or `RestClient` `exchange` for download. Inspect codec/connection metrics, cleanup, and memory footprint equivalently. Never equate "reactive" API naming with bounded memory.

### Sample Learner Report Table

| Field | Fill in after running |
| --- | --- |
| Java/OS/GC | Exact versions |
| Workload | 64/512/1024 MiB file, H1/H2 protocol |
| Command | JVM flags, build/test command |
| File bytes | Actual value vs. manifest |
| File SHA-256 | Actual digest, kept in controlled channel only |
| Upload HTTP status | 201 or actual error |
| Server received bytes/hash | Compared against source |
| Download status | 200 or error |
| Download actual bytes/hash | PASS/FAIL |
| Atomic publish | PASS/FAIL; temp cleanup |
| Xmx | 96 MiB |
| Peak heap | Measured via sampling/JMX/GC |
| Peak RSS | Measured via OS/container |
| Direct/native memory | NMT/memory pools where available |
| GC/CPU/throughput | Metrics from run |
| Test failures | Name + category + evidence |
| Conclusion | What was proven, remaining limits |

**Never invent pretty numbers like "PASS, 60 MiB RAM" without measuring.** Clearly separate `observed result` from `expected/acceptance criterion`.

## 32. Case Study: Heap Looks Fine, Yet the Pod Gets OOMKilled

An engineering team reports:

~~~text
Artifact size:             1 GiB
-Xmx:                     256 MiB
JVM heap used p95:        110 MiB
Concurrent downloads:       20
Pod memory limit:           512 MiB
Pod status:               OOMKilled
Spring WebClient:         DataBuffer streaming
~~~

### Hypotheses

Heap below `-Xmx` does not prove the process stayed under the cgroup limit. Native/direct buffers, TLS/socket buffers, thread stacks, metaspace, file mappings, or page cache (depending on cgroup accounting) can consume the remainder. `WebClient` might also retain `DataBuffer`s due to missing releases, aggregate request bodies elsewhere, or hit a brief OOM spike missed by p95.

### Investigation

1. Inspect peak RSS/working set and cgroup memory events at the exact crash timestamp.
2. Monitor Netty allocators/direct memory and run `DataBuffer` retention/leak detection in tests.
3. Count active streams/downloads, queue depths, and buffers per transfer.
4. Review GC logs, JVM NMT (if enabled), and heap histograms in an approved environment.
5. Check disk/filesystem caching—do not mislabel all page cache as a "heap leak".
6. Compare 1 transfer against 4, 8, and 20 transfers under identical workloads.
7. Cap concurrency or fix streaming buffer ownership, preserving memory headroom.
8. Run canary/soak tests after mitigation with rollback ready if RSS/latency keeps climbing.

**Conclusion:** do not simply raise `-Xmx` to 512 MiB. Doing so shrinks headroom for native memory and can trigger Pod OOMKills even sooner.

## 33. Common Mistakes in This Exercise

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading file with `readAllBytes` to upload | Heap scales with file size | `BodyPublishers.ofFile` |
| Downloading file via `ofByteArray` | OOM / GC churn | `InputStream` / temp `ofFile` |
| Asserting only HTTP 200 | Publishes truncated files | Byte count + trusted SHA |
| Using `ETag` as default SHA-256 | Wrong integrity semantics | Trusted manifest |
| Checking only `Content-Length` | Server may send mismatched bytes | Hash/semantic validation |
| Not guarding when `Content-Length` is absent | Infinite stream fills disk | Count bytes against `maxBytes` |
| Writing straight to final file | Consumers see partial file | Temp + verify + atomic publish |
| Forgetting to delete failed temp files | Disk fills after incidents | `finally` / retention policy |
| Failing to close Body `InputStream` | Pool/FD leaks | `try-with-resources` |
| Using raw header `fileName` in paths | Path traversal | Validate/sanitize/allowlist |
| Setting `multipart` Content-Type with raw body | Server fails to parse | Proper multipart envelope |
| Retrying upload mutations without reconciliation | Duplicates/corrupt state | Idempotency/session API |
| Range resume appending on HTTP 200 | Corrupted merged file | Require 206 + `Content-Range` + validator |
| Using weak ETag for byte-range resume | Mixes representations | Strong validator + final digest |
| Setting `maxInMemorySize=1GiB` | Hides aggregation bug | Stream with byte cap |
| `collectList()` on `DataBuffer`s | Holds buffers too long | Bounded sink/backpressure |
| Not releasing discarded `DataBuffer`s | Direct memory leak | Proper ownership/cleanup |
| Treating request timeout as full stream deadline | Slow-drip exceeds budget | Overall owner/cancellation |
| Launching 100 concurrent downloads | RSS/FD/disk overload | Bounded concurrency |
| Using HTTP/2 while ignoring stream limits | Queueing/flow-control stalls | Measure active/pending streams |
| Measuring heap only at the end | Misses peaks | Peak/sampling + GC |
| Equating RSS with heap | Misses native/file mappings | OS/cgroup + NMT |
| Creating 512 MiB test file in one array | Test generator OOMs | 64 KiB chunk generator |
| Using `setLength` claiming 512 MiB written | Sparse holes | Generate chunked data |
| Running tests on production storage | Disk quota/data risk | Dedicated scratch/test paths |
| Assuming atomic move guarantees fsync | Wrong crash-durability claim | Test durability separately |

## 34. Pre-Deployment Checklist

- [ ] Upload/download endpoints are approved; URIs/hosts cannot be chosen by arbitrary input.
- [ ] Raw PUT vs. multipart API expectations are accurately distinguished.
- [ ] Max source size before upload, disk quotas, and trusted paths are enforced.
- [ ] Source files stay immutable during transfer or use immutable snapshots.
- [ ] Client uses streaming `BodyPublisher`, never file-sized `byte[]` allocations.
- [ ] Downloads stream bodies without aggregating into `byte[]` or `String`.
- [ ] Actual byte caps are enforced even without `Content-Length`.
- [ ] Expected size/hash comes from a trusted manifest.
- [ ] `ETag` is never treated as SHA-256 without an explicit contract.
- [ ] Status 200/201 is never treated alone as proof of integrity.
- [ ] Output writes to a temp file on the same filesystem and validates before publish.
- [ ] Atomic move is tested on the target filesystem with a fail-closed policy.
- [ ] Temp files clean up on errors, timeouts, cancellations, and post-crash recovery.
- [ ] Response bodies, request streams, and file streams close under clear ownership.
- [ ] Connect, request, and overall deadlines are sized for large payloads.
- [ ] Concurrent transfers, pending queues, and backpressure are bounded.
- [ ] Retries/resume are enabled only with adequate idempotency/validators/session policies.
- [ ] TLS verification, auth, proxy, and redirect security meet production standards.
- [ ] Tokens, signed URLs, file contents, and sensitive paths are never logged.
- [ ] Tests cover 404/413/429/5xx, truncated bodies, hash mismatches, and disk quotas.
- [ ] Tests run with `-Xmx` smaller than file size, recording peak heap and RSS.
- [ ] Metrics track GC, direct/native memory, FDs, disk usage, and transferred bytes.
- [ ] Canary/rollback plans exist if integrity or memory metrics degrade.
- [ ] Fault injection never targets production without explicit authorization.

## 35. Grading Rubric

| Category | Weight | Criterion |
| --- | ---: | --- |
| Upload streaming | 15% | Sends exact bytes via `BodyPublisher`, no full-file buffer |
| Download streaming and byte cap | 20% | Chunked copy, real byte limit, closed streams |
| Data integrity | 20% | Checks byte count + trusted SHA-256 before publish |
| Atomic publish/cleanup | 15% | Temp file, preserves old file on error, cleans partials |
| Memory evidence | 15% | 512 MiB under heap cap; clear peak heap/RSS/GC |
| Failure/security handling | 10% | 404/413/timeout/truncation, safe TLS/paths/auth |
| Reproducibility/report | 5% | Local fixture, commands, test evidence, and limitations |
| **Total** | **100%** | Comprehensive completion |

**Mandatory gate:** never publish a file failing checksum validation, never save incomplete responses as valid artifacts, never access filesystem paths outside authorized boundaries, and never disable TLS verification. Any violation requires remediation regardless of scores elsewhere.

## 36. Self-Check Questions

1. Why is `BodyPublishers.ofFile` better than `Files.readAllBytes`?
2. Does `sendAsync` guarantee the response is streamed?
3. Is `BodyHandlers.ofString` suitable for downloading multi-GiB binary files?
4. When using `ofInputStream`, who closes the stream and when?
5. Why count actual received bytes even when `Content-Length` is present?
6. If `Content-Length` is missing, how do you stop an infinite file?
7. Why not treat HTTP 200 as the signal to publish the final file?
8. Why must checksums come from a trusted manifest?
9. Is `ETag` guaranteed to equal SHA-256?
10. Why should temp files reside on the same filesystem as the final file?
11. Does atomic move guarantee durability after power loss?
12. What does transferring 512 MiB under `-Xmx96m` prove?
13. Why can peak RSS exceed `-Xmx`?
14. Is heap used at completion equal to peak heap?
15. Why doesn't a 64 KiB buffer mean the entire process uses only 64 KiB?
16. With 8 concurrent downloads, what memory areas grow?
17. Why isn't `maxInMemorySize` the memory ceiling of streaming `WebClient`?
18. When cancelling a `Flux` of Netty `DataBuffer`s, what must you ensure?
19. Why is setting a `multipart/form-data` header insufficient for multipart uploads?
20. Why must the source file remain stable during hashing and sending?
21. If GET Range returns 200 when the client requested 206, what should happen?
22. Can weak ETags be used for byte-offset resume?
23. If PUT times out after server commit, is retrying always safe?
24. How should 413, 429, and 503 be handled differently?
25. How can a slow-drip body outlast a request timeout?
26. When is an application-level deadline necessary?
27. Why must the server fixture also read/write via streams?
28. Does testing `expectedBytes > maxBytes` prove response quota enforcement?
29. How do you detect growing native/direct memory when heap looks stable?
30. Which conditions block publishing even if HTTP status tests pass?

**Suggested answers:** (1) Avoids allocating a file-sized array. (2) No; it can still aggregate. (3) No—spikes heap and corrupts binary bytes. (4) The caller, including on errors/cancellation. (5) Declared headers can lie or bodies can truncate. (6) Count and stop at `maxBytes` inside the read loop. (7) Headers arrive before the body finishes. (8) Untrusted servers/attackers can self-report matching hashes. (9) No; `ETag` is only a validator. (10) Atomic rename works within the same filesystem. (11) No—flush/fsync semantics also matter. (12) Heap does not scale linearly with file size in that run. (13) Native/direct/TLS/threads/metaspace/OS overhead. (14) No. (15) Runtime and libraries allocate additional structures. (16) Copy buffers, sockets/streams, file handles, queues. (17) Primarily caps codec aggregation. (18) Release/drop/cancel/backpressure per connector contract. (19) Body also needs boundaries and part headers. (20) Mutating files invalidate the digest of bytes sent. (21) Restart from byte 0; never append. (22) Not safe for byte-identical resume. (23) Not without idempotency/session/reconciliation. (24) 413 is payload too large, 429 is throttling, 503 is unavailable; deadlines and retries differ. (25) Streams can continue after headers arrive. (26) To bound total transfer, verification, and rename duration. (27) If the server loads the whole file into heap, tests OOM despite a streaming client. (28) No; that is only preflight input validation. (29) Track RSS/cgroup/NMT/direct buffers as time series. (30) Integrity failures, path/secret leaks, incomplete cleanup, missing memory/deadline caps.

## 37. References

- [Oracle JDK 17 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): `ofFile`, `ofInputStream`, `concat`, and upload bodies.
- [Oracle JDK 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofInputStream`, `ofFile`, `discarding`, and response lifecycle.
- [Oracle JDK 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): synchronous/asynchronous calls, timeouts, proxies, and HTTP versions.
- [Oracle JDK 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): stream/file creation, temp files, atomic move, and cleanup.
- [Oracle JDK 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): chunked SHA-256 updates.
- [Oracle JDK 17 — MemoryMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html): tracking heap/non-heap usage.
- [Oracle JDK 17 — MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html): peak usage per memory pool.
- [Oracle JDK 17 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/17/vm/native-memory-tracking.html): NMT and limits of measuring native memory.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive response bodies, error handling, and codec config.
- [Spring Framework — DataBufferUtils](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): streaming writes and buffer ownership.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient` and `exchange`.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection providers, HTTP/2, transport metrics.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status codes, `Range`, validators.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): framing, `Content-Length`, and chunked encoding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): streams, flow control, and DATA frames.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): content validation, filenames, storage, and quotas.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): controlling outbound destinations.

**Remember:** Proper large-file upload/download means **streaming chunk-by-chunk without aggregating the entire file**, bounding bytes, concurrency, and deadlines, verifying byte counts and SHA-256 against a trusted manifest, closing streams, and publishing files only after validation. `-Xmx` caps heap rather than RSS; measure peak heap, native/direct memory, GC, connection counts, and disk quotas before drawing conclusions. HTTP 200/201, `Content-Length`, or a standalone `ETag` **never replace integrity verification and failure cleanup**.
