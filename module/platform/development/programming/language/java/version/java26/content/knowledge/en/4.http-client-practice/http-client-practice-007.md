# Uploading a File Region with `BodyPublishers.ofFileChannel`

Java 26 adds `HttpRequest.BodyPublishers.ofFileChannel(FileChannel, long, long)` to send a byte region of a file as a request body. Instead of reading the region into a `byte[]` array yourself, the application opens a `FileChannel`, specifies the starting offset and number of bytes to send, and delegates publishing the data to `HttpClient`.

This API is useful when uploading large files in parts, resending a failed part, or sending multiple parts of the same file concurrently. One `FileChannel` can be shared across multiple `BodyPublisher` instances for different regions. The method does not alter the channel's current position and does not close the channel itself; the application must keep the channel open until all requests using it have completed. [Java SE 26 Javadoc](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html) · [JEP 517 and HTTP Client Updates](https://inside.java/2026/03/04/jdk-26-http-client/).

`ofFileChannel` is a stable Java SE API introduced in Java 26 (`Since: 26`), belonging to the `java.net.http` module. It is neither preview nor incubator; no `--enable-preview` or `--add-modules` flags are needed to use it. The Java 27 Javadoc still includes this method, so the examples continue to apply on JDK 27.

## 1. What Parameters Does the Method Take?

API signature:

```java
public static HttpRequest.BodyPublisher ofFileChannel(
        FileChannel channel,
        long offset,
        long length
) throws IOException
```

| Parameter | Meaning | Example |
|---|---|---|
| `channel` | An open `FileChannel` referencing the source file. | A channel opened with `FileChannel.open(path, StandardOpenOption.READ)`. |
| `offset` | Index of the first byte to send, measured from the start of the file starting at `0`. | `offset = 1_048_576` means starting at the 1,048,577th byte in 1-based counting. |
| `length` | Number of bytes to send starting from `offset`. | `length = 2_097_152` means sending 2 MiB. |

The selected data region is the half-open interval `[offset, offset + length)`: the byte at `offset` is sent, while the byte at `offset + length` is excluded from the body. The last byte sent has index `offset + length - 1` if `length` is greater than `0`.

For example, with `offset = 4096` and `length = 1024`, the body contains exactly 1,024 bytes indexed from 4,096 to 5,119. These values are byte counts, not characters, lines, or positions in a `CharBuffer`.

`offset` is measured from the beginning of the file, independent of `channel.position()`. If `channel.position(500)` was called beforehand, `ofFileChannel(channel, 4096, 1024)` still selects the region starting at byte 4,096. The Javadoc also guarantees that the method and the returned `BodyPublisher` do not modify the channel's current position.

## 2. Choosing `ofFileChannel` or Another Publisher?

The factories in `HttpRequest.BodyPublishers` address different request body sources:

| Publisher | Data Source | When to Use |
|---|---|---|
| `ofFile(Path)` | Entire contents of a file specified by path. | You want to send the whole file and do not need to manage `FileChannel` yourself. |
| `ofFileChannel(channel, offset, length)` | A byte region of an open file. | You want to send part of a file, split a file into parts, or send multiple parts concurrently. |
| `ofByteArray(bytes)` | A byte array already in memory. | The body is small and already available as a `byte[]`. |
| `ofInputStream(supplier)` | Data read from an `InputStream` provided by a supplier. | The data source is a stream or is created per subscription. |

`ofByteArray` requires the application to hold an array containing the data; reading an entire large file into an array can sharply increase memory consumption and is bounded by array size limits. `ofFile(Path)` is suitable when sending an entire file. `ofFileChannel` lets you pick an exact byte region without assembling that region into a large array yourself.

Do not assume that `ofFileChannel` guarantees zero-copy or bypasses all copies in the operating system and network stack. The API guarantee is that the publisher reads the specified byte region from the `FileChannel`; low-level I/O optimizations depend on the implementation and platform.

## 3. Sending a File Region in a Synchronous Request

The following example sends one part of a file to an endpoint accepting part uploads. The endpoint and part-naming scheme are conventions of the receiving service; `ofFileChannel` only creates a request body from the selected byte region and does not implement a chunked upload protocol itself.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class UploadFileRegion {
    public static void main(String[] args) throws IOException, InterruptedException {
        Path file = Path.of("large-video.bin");
        URI uploadUri = URI.create(
                "https://upload.example.com/uploads/42/parts/0"
        );

        long offset = 8L * 1024 * 1024;  // Start at 8 MiB
        long length = 4L * 1024 * 1024;  // Send 4 MiB

        HttpClient client = HttpClient.newHttpClient();

        // The channel stays open until client.send completes.
        try (FileChannel channel = FileChannel.open(
                file,
                StandardOpenOption.READ
        )) {
            long fileSize = channel.size();
            validateRange(fileSize, offset, length);

            HttpRequest.BodyPublisher body =
                    HttpRequest.BodyPublishers.ofFileChannel(
                            channel,
                            offset,
                            length
                    );

            HttpRequest request = HttpRequest.newBuilder(uploadUri)
                    .header("Content-Type", "application/octet-stream")
                    .PUT(body)
                    .build();

            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString()
            );

            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                throw new IOException(
                        "Upload failed: HTTP " + response.statusCode()
                                + ", body=" + response.body()
                );
            }

            System.out.println("Uploaded bytes: " + length);
            System.out.println("Server response: " + response.statusCode());
        }
    }

    private static void validateRange(
            long fileSize,
            long offset,
            long length
    ) {
        if (offset < 0 || length < 0
                || offset > fileSize
                || length > fileSize - offset) {
            throw new IndexOutOfBoundsException(
                    "Invalid file range: offset=" + offset
                            + ", length=" + length
                            + ", fileSize=" + fileSize
            );
        }
    }
}
```

`validateRange` checks `length > fileSize - offset` after confirming `offset <= fileSize`. This avoids adding `offset + length` before checking, because adding two `long` values could overflow. `ofFileChannel` itself also validates the byte region against the file size and throws `IndexOutOfBoundsException` if the region falls outside the file.

`try-with-resources` fits the synchronous example because `client.send(...)` returns only after the request has been sent and the response body handler has finished. The channel is closed afterward. `ofFileChannel` does not close the channel on the application's behalf.

Using `PUT` in this example reflects the illustrative endpoint contract. If the server requires `POST`, use `.POST(body)`. The body publisher does not dictate the HTTP method, path, part ID, how parts are reassembled, or how uploads are confirmed.

## 4. Validating the Byte Region Before Sending

To avoid sending wrong data or creating a request doomed to fail, verify these conditions:

- `offset` is non-negative.
- `length` is non-negative.
- `offset` is not greater than the file size.
- `length` is not greater than `fileSize - offset`.
- `FileChannel` is still open and the file size can be determined.

The API throws the following exceptions according to its contract:

| Exception | Condition |
|---|---|
| `IndexOutOfBoundsException` | The region `[offset, offset + length)` exceeds the file size or has invalid bounds. |
| `IOException` | Cannot determine the channel size or the channel is closed. Opening the file and sending the request can also throw `IOException`. |

`length = 0` represents an empty body. `HttpRequest.BodyPublisher` may report content length `0`; by the `BodyPublisher` contract, the HTTP Client might not subscribe to the publisher because there is no data to send. With part-based uploads, requests are typically created only for regions with `length > 0`; handle empty files according to the upload API's dedicated contract. In the chunking example, a `0`-byte file produces no part requests; if the server needs to record an empty file, the application must invoke the appropriate initiate/complete flow.

Do not manually set the `Content-Length` header. The publisher already reports body length from `length`, and the HTTP Client is responsible for framing the body according to the protocol. Setting this header manually may be rejected because it is a restricted header in the HTTP Client's default configuration.

## 5. Sending Multiple Regions of the Same File Concurrently

An application can split a file into fixed-size parts and send each part in a separate request. The Javadoc explicitly notes this typical usage: open one `FileChannel`, create multiple `BodyPublisher` instances from the same channel with different `offset` and `length` pairs—typically non-overlapping regions—and send the requests concurrently.

The example below uses a hypothetical `/parts/{partNumber}` endpoint. The server must know how to store each part and reassemble them in the proper order when the upload finishes.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class ConcurrentChunkUpload {
    public static void upload(
            HttpClient client,
            Path file,
            URI uploadBaseUri,
            long chunkSize
    ) throws IOException {
        if (chunkSize <= 0) {
            throw new IllegalArgumentException("chunkSize must be positive");
        }

        // The channel is closed only after all requests have completed.
        try (FileChannel channel = FileChannel.open(
                file,
                StandardOpenOption.READ
        )) {
            long fileSize = channel.size();
            List<CompletableFuture<HttpResponse<Void>>> uploads =
                    new ArrayList<>();

            long offset = 0;
            long partNumber = 0;

            while (offset < fileSize) {
                long length = Math.min(chunkSize, fileSize - offset);
                long currentPart = partNumber;

                URI partUri = URI.create(
                        uploadBaseUri.toString() + "/parts/" + currentPart
                );

                HttpRequest request = HttpRequest.newBuilder(partUri)
                        .header("Content-Type", "application/octet-stream")
                        .PUT(HttpRequest.BodyPublishers.ofFileChannel(
                                channel,
                                offset,
                                length
                        ))
                        .build();

                uploads.add(client.sendAsync(
                        request,
                        HttpResponse.BodyHandlers.discarding()
                ));

                offset += length;
                partNumber++;
            }

            // Wait for all requests to finish before try-with-resources closes the channel.
            CompletableFuture.allOf(
                    uploads.toArray(CompletableFuture<?>[]::new)
            ).join();

            for (int i = 0; i < uploads.size(); i++) {
                HttpResponse<Void> response = uploads.get(i).join();
                if (response.statusCode() < 200 || response.statusCode() >= 300) {
                    throw new IOException(
                            "Part " + i + " failed with HTTP "
                                    + response.statusCode()
                    );
                }
            }
        }
    }
}
```

Key points of this example:

1. Each part has its own `BodyPublisher`, while all publishers share the same `FileChannel`.
2. Byte regions do not overlap: the next part starts at the previous part's `offset + length`.
3. `sendAsync` allows the requests to run concurrently.
4. `CompletableFuture.allOf(...).join()` waits for every request to finish before the `try` block closes the channel.
5. Check each part's status code; normal completion of `allOf` only means no future completed exceptionally, not that the server returned 2xx statuses.

This example assumes the server supports part uploads at the corresponding endpoint. Real systems also need APIs to initiate the upload, identify the upload, persist part numbers, confirm received parts, handle part retries, and issue a completion command to assemble the file. If any part fails, do not treat the entire file as successfully uploaded.

### Managing the Channel with `sendAsync`

Do not write the following:

```java
try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    HttpRequest request = HttpRequest.newBuilder(uri)
            .PUT(HttpRequest.BodyPublishers.ofFileChannel(channel, 0, channel.size()))
            .build();

    // Wrong: the channel closes upon leaving the try block, while the request may
    // still be reading the body on another thread.
    client.sendAsync(request, HttpResponse.BodyHandlers.discarding());
}
```

`sendAsync` returns a `CompletableFuture` immediately; the request may not have finished reading the body when the method returns. Closing the channel right away can prevent the publisher from reading the data to send. Keep the channel open until the future completes, or wait for all futures to complete before closing as shown in the multi-part upload example above.

## 6. What the API Does Not Do Automatically

`ofFileChannel` only creates a request body from a file region. The application and server must still agree on the upload protocol.

| What the API Does Not Do | Application/Server Responsibility |
|---|---|
| Does not automatically split a file into multiple HTTP requests. | Compute `offset`, `length`, part numbers, and create the corresponding requests. |
| Does not automatically add `Content-Range`, part sequence numbers, or an upload ID. | Supply metadata per the endpoint contract; each service may use its own path, query, or headers. |
| Does not automatically assemble parts on the server. | Server stores parts, verifies all parts are present, and assembles them in order. |
| Does not implement retry/resume or guarantee idempotency. | Design stable part IDs, confirmation mechanisms, and safe retries. |
| Does not compute or verify file or part hashes. | Compute checksums if required by the upload protocol and verify them on the server. |
| Does not close `FileChannel`. | Keep the channel open for the entire time publishers may read and close it at the right time. |

Do not confuse `ofFileChannel` with the HTTP `Range` header. `Range` is typically used to request part of a representation when downloading. `ofFileChannel` creates part of the **request body uploaded to the server**; if the upload needs to pass offsets or part numbers, follow whatever protocol the server supports. It also does not construct `multipart/form-data`; if the server requires multipart, the application must build the multipart structure and boundaries itself.

## 7. Data Lifecycle, Retries, and Consistency

`ofFileChannel` and the returned publisher do not modify `channel.position()` and do not close the channel. Therefore, you can create publishers for multiple independent regions from the same channel without changing a shared read position before each send.

The HTTP Client uses the `Flow.Publisher` model for request bodies. In certain cases where a request needs to be resent, the HTTP Client may re-subscribe to the publisher, and the publisher is expected to replay the same data. Therefore:

- Keep the source file stable throughout the upload and while requests may still be resent.
- Do not modify content, replace, truncate, or overwrite the file while publishers may still read from it.
- For parallel uploads, prefer non-overlapping regions and keep the file size and contents unchanged until every request completes.
- If immutable data must be guaranteed, create a file snapshot or use locking/versioning mechanisms appropriate for the application.
- Retry only when the endpoint can identify uploaded parts and handle duplicate submissions safely. The same part ID should represent the same byte region and the same content.

If the server returns an error after receiving part of the body, the client cannot automatically know at the application layer how much data the server persisted. Use the response, server-side upload status, and protocol checksum/part metadata to decide the next step. Do not conclude from `send` throwing an exception alone that the server received zero bytes.

## 8. Performance and Choosing Part Sizes

`ofFileChannel` avoids having to load an entire file or region into a `byte[]` array yourself. It does not eliminate the costs of disk reads, TLS, network transfer, server-side processing, or data verification.

When splitting a file into multiple parts, consider:

- **Part size:** small parts increase request count and overhead; overly large parts increase retransmission time on failure. Measure with realistic file sizes instead of picking a single fixed number for every system.
- **Concurrent requests:** increasing concurrency can boost throughput up to a point, after which bandwidth, CPU, disk I/O, connection pools, or server rate limits become bottlenecks.
- **Memory:** `ofFileChannel` avoids holding a large byte array per part in application code; still account for buffers and resources across in-flight requests.
- **Source stability:** do not modify the file during concurrent reads; every part must reflect the same version of the file.
- **Resumability:** persist the state of server-acknowledged parts so only missing parts are resent if the protocol supports it.
- **Integrity:** verify the total size and final checksum after the server finishes assembling the file.

Measure throughput, latency, error rate, retry count, CPU, memory, and disk I/O. Compare `ofFileChannel` against `ofFile` or your existing solution under identical network conditions, file sizes, and server environments. Do not conclude it is faster solely because the API carries `FileChannel` in its name.

## 9. JDK Compatibility and Common Issues

| Issue | Common Cause | Resolution |
|---|---|---|
| Cannot compile `ofFileChannel` | Using a JDK or API target older than Java 26. | Compile with JDK 26+; if using a newer compiler, specify `--release 26` when targeting Java 26. |
| `IndexOutOfBoundsException` | Negative `offset` or `length`, or requested region exceeds file size. | Obtain `channel.size()` and validate bounds before creating the publisher. |
| `IOException` creating publisher | Channel is already closed or file size cannot be determined. | Check channel lifecycle and file access permissions. |
| Request fails with `sendAsync` | Channel was closed before the publisher finished sending. | Close the channel after the futures complete. |
| Server receives wrong part | Incorrect offset/length calculation or part metadata mismatches the body. | Use the half-open interval `[offset, offset + length)` and check part ID/offset against the protocol. |
| Multi-part upload has missing or duplicate data | Regions overlap, skip bytes, or are assembled out of order. | Verify the byte range layout and confirm individual part statuses. |
| Retries produce an inconsistent assembled file | Source file changed between subscriptions or resends. | Use an immutable snapshot and stable part IDs. |
| Excessive memory use during large uploads | Reading files into `byte[]` manually or running too many concurrent requests. | Use `ofFileChannel`, bound concurrency, and measure resource usage. |

Source code using the Java 26 API can be compiled with:

```bash
javac --release 26 -d out src/UploadFileRegion.java
java -cp out UploadFileRegion
```

Do not add `--enable-preview`; `ofFileChannel` is a finalized API in Java 26. If the product must run on Java 25 or earlier, choose an approach compatible with the target runtime API or isolate version-specific implementations; this new method cannot be called directly from code compiled against the Java 25 API.

For applications using the Java Platform Module System, the module declares a dependency on `java.net.http`:

```java
module com.example.upload {
    requires java.net.http;
}
```

## 10. Pre-Deployment Checklist

- [ ] Confirmed runtime and compile target are Java 26 or later.
- [ ] Opened the file with `FileChannel` using appropriate read permissions.
- [ ] Calculated `offset` and `length` in bytes from the beginning of the file.
- [ ] Validated that `[offset, offset + length)` does not exceed the file size.
- [ ] Selected `PUT`/`POST`, endpoint, part IDs, and metadata according to the server's upload protocol.
- [ ] Understood that `ofFileChannel` does not automatically add headers, split requests, assemble parts, or perform retry/resume.
- [ ] Kept the channel open until `send` or all `sendAsync` futures complete.
- [ ] Guaranteed the source file is not modified while publishers may still read from it.
- [ ] For parallel sends, used separate publishers per region with non-overlapping ranges.
- [ ] Verified per-part statuses, checksums, total size, and server assembly results.
- [ ] Measured concurrency, throughput, latency, memory, and disk I/O on a representative workload.

## Official References

- [Java SE 26 — `HttpRequest.BodyPublishers`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html)
- [Java SE 26 — `HttpRequest.BodyPublisher`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html)
- [Java SE 26 — `FileChannel`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/FileChannel.html)
- [Java SE 27 — `HttpRequest.BodyPublishers`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html)
- [Java SE 27 — `HttpRequest.BodyPublisher`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html)
- [HTTP Client Updates in Java 26 — Inside.java](https://inside.java/2026/03/04/jdk-26-http-client/)
- [OpenJDK source — `HttpRequest.java`](https://github.com/openjdk/jdk/blob/master/src/java.net.http/share/classes/java/net/http/HttpRequest.java)

*Content updated: 2026-11-27. `ofFileChannel` is a Java SE API as of Java 26; verify the target JDK's Javadoc and the server's upload contract before applying.*
