# Integrating HTTP client, file I/O, and external services

A backend workflow often needs to read a file, send data to an external HTTP service, receive a response, and then store a file or metadata on the server. Java 21 allows writing this flow in a sequential style using familiar blocking APIs: `HttpClient.send`, `Files`, `InputStream`, and `OutputStream`. When a request runs on a virtual thread, blocking network calls can suspend the virtual thread so the carrier can serve other tasks.

That does not mean every type of I/O is scheduled the same way. In Java 21, many filesystem operations can hold the carrier while waiting; the runtime may compensate by expanding the number of carrier threads. Therefore, resource lifecycles, load limits, timeouts, and file-writing practices must be designed carefully.

## 1. Common integration flow

A request may execute the following steps:

1. Validate the request and check file access permissions.
2. Read a small file or open a stream for a large file.
3. Send the file or metadata to an HTTP service.
4. Check the HTTP status and response content.
5. Save the response to a temporary file, validate the result, and move it to the target location.
6. Record completion status and return a response to the caller.

~~~text
Client request
      |
      v
Validate input and file access
      |
      v
Read local file / open stream
      |
      v
HTTP request to external service
      |
      v
Check status, headers and response
      |
      v
Write temporary file
      |
      v
Validate and move to destination
      |
      v
Return result
~~~

Dependent steps remain written sequentially. When the request is processed on a virtual thread, blocking network operations can unmount the virtual thread from the carrier. Other requests continue running while the current request waits.

Virtual threads do not automatically turn sequential steps into parallel ones. If multiple independent calls need to run concurrently, design concurrency explicitly and control the number of calls to downstream services.

## 2. Reusing HttpClient across requests

`HttpClient` in Java 21 is immutable once built and can send multiple requests. Each client typically manages its own connection pool; creating a new client per request reduces connection reuse.

Create the client at the application or service scope:

~~~java
static final HttpClient HTTP_CLIENT = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();
~~~

`connectTimeout` limits the time to establish a new connection. If the client reuses an existing connection, the connect timeout does not apply to that request. Per-request timeouts are set on `HttpRequest.Builder`:

~~~java
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://files.example.com/api/import"))
    .timeout(Duration.ofSeconds(20))
    .header("Accept", "application/json")
    .GET()
    .build();

HttpResponse<String> response = HTTP_CLIENT.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
~~~

`send` is a synchronous call: it waits for the request to be sent and the response to be received. If interrupted, it throws `InterruptedException`. If a transport error occurs, it may throw `IOException`.

Remember that HTTP 4xx or 5xx statuses do not automatically become exceptions. After receiving the response, the application must check `statusCode()` and decide how to handle it.

## 3. Choosing a BodyHandler based on response size

The response handler determines how the body is consumed. Choosing the right handler helps avoid holding large payloads in the heap.

| BodyHandler | How the body is received | Suitable when |
|---|---|---|
| `ofString()` | Reads the entire body into a String | Small JSON, messages, or short text responses |
| `ofByteArray()` | Reads the entire body into a byte array | Small binary payloads with bounded size |
| `ofInputStream()` | Returns an InputStream once headers are received; body is read incrementally | You want to inspect status first, then stream/copy |
| `ofFile(path)` | Writes the body directly to a file | Downloading files, avoiding holding the entire body in heap |
| `ofLines()` | Provides a Stream of lines | Line-oriented text responses; stream must be closed |

Do not use `ofString()` or `ofByteArray()` for large files without clear size bounds. When using `ofInputStream()`, read until EOF or close the stream to release HTTP exchange resources.

Example receiving a response as a stream:

~~~java
HttpResponse<InputStream> response = HTTP_CLIENT.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

try (InputStream body = response.body()) {
    if (response.statusCode() / 100 != 2) {
        throw new IOException(
            "Service returned HTTP " + response.statusCode()
        );
    }

    Files.copy(body, destination, StandardCopyOption.REPLACE_EXISTING);
}
~~~

In this example, the body is closed whether copying succeeds or throws an exception. For large data, copy to a temporary file first and move to the destination upon completion so the target file never appears partially downloaded.

## 4. Uploading files with BodyPublishers.ofFile

`HttpRequest.BodyPublishers.ofFile(path)` creates a request body from a file's contents. This approach is appropriate when sending a file to an external service without first reading the entire file into a byte array.

~~~java
static HttpResponse<String> uploadFile(
        Path source,
        URI endpoint)
        throws IOException, InterruptedException {

    if (!Files.isRegularFile(source) || !Files.isReadable(source)) {
        throw new IOException("Source file does not exist or is unreadable");
    }

    HttpRequest request = HttpRequest.newBuilder(endpoint)
        .timeout(Duration.ofMinutes(2))
        .header("Content-Type", "application/octet-stream")
        .header("Accept", "application/json")
        .PUT(HttpRequest.BodyPublishers.ofFile(source))
        .build();

    HttpResponse<String> response = HTTP_CLIENT.send(
        request,
        HttpResponse.BodyHandlers.ofString()
    );

    if (response.statusCode() / 100 != 2) {
        throw new IOException(
            "Upload failed, HTTP " + response.statusCode()
        );
    }

    return response;
}
~~~

This example uses PUT because the endpoint is assumed to support replacing or storing resources with PUT semantics. If an API requires POST or multipart form data, choose the method and body publisher matching the service contract.

Before uploading, validate file access permissions, maximum size, and content type. Keep the source file stable and do not delete or modify it until `send` completes. Do not trust client-declared MIME types; if the service requires content validation, verify it using system rules.

## 5. Downloading directly to a file

For large responses, `BodyHandlers.ofFile` writes the body to disk rather than creating a large String or byte array in the heap. The body finishes writing before `send` returns the response.

Simple example:

~~~java
Path directory = Path.of("downloads");
Files.createDirectories(directory);
Path downloaded = Files.createTempFile(directory, "report-", ".pdf");

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://files.example.com/reports/current"))
    .timeout(Duration.ofMinutes(2))
    .header("Accept", "application/pdf")
    .GET()
    .build();

HttpResponse<Path> response = HTTP_CLIENT.send(
    request,
    HttpResponse.BodyHandlers.ofFile(downloaded)
);

if (response.statusCode() / 100 != 2) {
    Files.deleteIfExists(downloaded);
    throw new IOException(
        "Download failed, HTTP " + response.statusCode()
    );
}
~~~

This example creates a fresh filename so an error body does not overwrite an existing report. In real applications, delete the temporary file if `send` or writing the body throws an exception; the next section illustrates that full lifecycle.

BodyHandler writes the body before the application checks the status, so an error response may already be written to the file. If you need to keep an existing destination file intact until download succeeds, write to a temporary file and move it after checking the status.

## 6. Writing to a temporary file before replacing the destination

A safer workflow writes the response to a temporary file in the same directory as the destination file. Once a successful response is received, move the temporary file to the target name. If the request or file write fails, the existing destination file is not partially overwritten by the downloaded body.

~~~java
static Path downloadToFile(
        URI uri,
        Path destination)
        throws IOException, InterruptedException {

    Path target = destination.toAbsolutePath();
    Path directory = target.getParent();

    Files.createDirectories(directory);

    Path temporary = Files.createTempFile(
        directory,
        ".download-",
        ".part"
    );

    boolean completed = false;

    try {
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofMinutes(2))
            .header("Accept", "application/octet-stream")
            .GET()
            .build();

        HttpResponse<Path> response = HTTP_CLIENT.send(
            request,
            HttpResponse.BodyHandlers.ofFile(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING
            )
        );

        if (response.statusCode() / 100 != 2) {
            throw new IOException(
                "Download failed, HTTP " + response.statusCode()
            );
        }

        Files.move(
            temporary,
            target,
            StandardCopyOption.REPLACE_EXISTING
        );

        completed = true;
        return target;
    } finally {
        if (!completed) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

The temporary file resides in the same directory as the destination file so they are typically on the same file store. `Files.move` with `REPLACE_EXISTING` replaces the destination file when supported by the provider. If atomic file replacement is required, `ATOMIC_MOVE` can be requested; this option might not be supported by the filesystem, and behavior when the destination already exists is implementation-dependent. Never assume every filesystem supports atomic replacement.

In multi-request environments, avoid having two requests write to the same target name without coordination rules. Use filenames keyed by request ID, version, or an application-level locking mechanism.

## 7. Reading and writing files with Files

For small text files, `Files.readString` and `Files.writeString` are concise:

~~~java
String metadata = Files.readString(
    Path.of("config", "metadata.json"),
    StandardCharsets.UTF_8
);

Files.writeString(
    Path.of("work", "metadata-copy.json"),
    metadata,
    StandardCharsets.UTF_8,
    StandardOpenOption.CREATE,
    StandardOpenOption.TRUNCATE_EXISTING,
    StandardOpenOption.WRITE
);
~~~

`Files.readString(path)` defaults to UTF-8. This API reads the entire contents into a String and is intended for simple cases; Java SE 21 documentation advises against using it for very large files.

For large files, stream line by line:

~~~java
try (BufferedReader reader = Files.newBufferedReader(
        Path.of("logs", "application.log"),
        StandardCharsets.UTF_8)) {

    String line;
    while ((line = reader.readLine()) != null) {
        processLine(line);
    }
}
~~~

Writing data as a stream:

~~~java
try (BufferedWriter writer = Files.newBufferedWriter(
        Path.of("work", "result.txt"),
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE)) {

    writer.write("Processed");
    writer.newLine();
}
~~~

Close readers/writers using try-with-resources to flush and release resources promptly. If using `Files.lines(path)`, close the Stream with try-with-resources because the stream keeps the file open while iterating.

## 8. File I/O and virtual threads on Java 21

JDK HTTP socket I/O generally allows virtual threads to unmount from carriers while waiting on the network. Filesystem I/O has different characteristics on Java 21.

Many file I/O operations in JDK 21 can block the carrier thread instead of unmounting the virtual thread. The scheduler can compensate by temporarily creating extra carrier threads to maintain execution capacity for other virtual threads. This is a runtime compensation mechanism; it does not mean file I/O has become non-blocking or resource-unlimited.

Therefore:

- Do not deduce that every blocking call releases its carrier.
- Measure workloads heavy on file reads/writes, especially on network filesystems or slow storage.
- Keep file open durations and buffer retention limited to what is necessary.
- For high-volume file I/O, consider a separate executor with bounded concurrency to protect the scheduler and storage.
- Do not spawn an extra platform thread per file operation; if bounding is needed, use an executor with controlled workers and queuing.

Virtual threads remain useful for organizing multi-step I/O requests. However, file read/write throughput depends on the filesystem, storage hardware, buffer sizing, and JDK implementation details.

## 9. Managing timeouts and deadlines

An integration workflow has several potential waiting points: connection opening, upload, waiting for service processing, downloading the response, and writing files. Configure timeouts at each boundary.

| Boundary | Configuration |
|---|---|
| Establishing a new HTTP connection | `HttpClient.Builder.connectTimeout` |
| Entire HTTP request | `HttpRequest.Builder.timeout` |
| Reading streamed response | Read body in a controlled manner, close stream on cancel or disuse |
| File read/write | Control size, processing duration, and cancellation per API/filesystem capabilities |
| Entire business operation | Overall deadline managed by the application/server |

Connect timeout only applies when a new connection must be created. Request timeout applies to the specific request. An overall business deadline must account for queuing, file I/O, HTTP, and result processing; do not sum individual timeouts into an unbounded wait.

If a request is canceled or a thread is interrupted, propagate the cancellation signal up to callers where possible. Close open streams and channels to release resources. Do not assume every driver, filesystem, or native operation stops instantaneously just because a virtual thread was interrupted.

## 10. Handling status codes, retries, and external service errors

`HttpClient.send` returns a response for both successful and HTTP error statuses. Applications must inspect the status code before treating the body as a valid business result.

Practical guidelines:

- For 2xx, verify body, content type, size, and checksum if required by business logic.
- For 4xx, typically treat as a request or authorization error; do not blindly retry automatically.
- For 429 or 503, inspect the `Retry-After` header and apply a bounded retry policy.
- For timeouts or connection errors, retry only when the request is safe to repeat.
- For POST requests creating resources or payments, use an idempotency key per the API contract to avoid duplicate side effects.
- Use bounded backoff with jitter; avoid continuous retries that overload a struggling service.
- Do not log tokens, cookies, credentials, or sensitive data.

If the service returns an error, temporary files must be closed and deleted. Never promote an error response file to an official output file.

## 11. Validating paths and file contents

Filenames or paths coming from requests or external service headers must be treated as untrusted input.

- Do not directly concatenate user-supplied strings onto storage directories.
- Normalize paths and verify they remain inside the permitted root directory.
- Do not use raw filenames from `Content-Disposition` as destination paths without validation.
- Enforce upload/download size limits and storage quotas.
- Validate content types, extensions, and actual content per application requirements.
- Use directories with appropriate access permissions; avoid exposing temporary or sensitive uploaded files publicly.
- Delete temporary files on failure and provide cleanup for orphaned temp files after process crashes.

Example validating a simple filename before building a path:

~~~java
static Path resolveInside(Path root, String fileName)
        throws IOException {

    Path base = root.toRealPath();
    Path target = base.resolve(fileName).normalize();

    if (!target.startsWith(base)) {
        throw new SecurityException("Path escapes allowed directory");
    }

    return target;
}
~~~

In systems where symbolic links or concurrent path modifications may exist, simply checking normalize/startsWith may not prevent every race condition or link traversal scenario. For untrusted inputs, prefer server-generated filenames and strict control over the storage directory.

## 12. Choosing APIs by size and goal

| Requirement | Recommended API |
|---|---|
| Call external API and receive small JSON | `HttpClient.send` + `BodyHandlers.ofString` |
| Send file to a service | `BodyPublishers.ofFile` |
| Download large file to disk | `BodyHandlers.ofFile` |
| Check status before manually copying body | `BodyHandlers.ofInputStream` + try-with-resources |
| Read small text file | `Files.readString` |
| Read large file line by line | `Files.newBufferedReader` or `Files.lines` with closed stream |
| Write small text file | `Files.writeString` |
| Stream-write large file | `Files.newBufferedWriter` or stream/channel |
| Prevent target file from holding partial downloads | Download to temp file then move after validation |

## 13. Implementation checklist

- [ ] Reuse a shared HttpClient across requests.
- [ ] Configure connect timeout and request timeout.
- [ ] Choose BodyHandler by response size; avoid holding large files in the heap.
- [ ] Close InputStream, reader, writer, and channel with try-with-resources.
- [ ] Use BodyPublishers.ofFile for appropriate file uploads.
- [ ] Download to a temporary file and move to destination only after status validation.
- [ ] Check HTTP status codes; do not treat every response as successful.
- [ ] Retry with bounds and only when requests are safe to repeat.
- [ ] Validate filenames, paths, sizes, and content types from untrusted sources.
- [ ] Measure file I/O impact on carriers, storage, and heap on Java 21.
- [ ] Use admission control or bounded executors when file I/O volume could exceed storage capacity.
- [ ] Implement temp file cleanup and handling for canceled requests.

## Official references

- [Java SE 21 API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 21 API — HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
- [Java SE 21 API — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [Java SE 21 API — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html)
- [Java SE 21 API — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [Java SE 21 API — Files](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html)
- [Java SE 21 API — FileChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/FileChannel.html)
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)
- [Oracle Java 21 Core Libraries — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Dev.java — Virtual Threads and Pinning](https://dev.java/learn/new-features/virtual-threads/)
