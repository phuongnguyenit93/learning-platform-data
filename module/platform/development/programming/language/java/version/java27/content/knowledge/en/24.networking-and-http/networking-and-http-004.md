# Synchronous, Asynchronous HTTP, and Response Body Handling

In Java 27, **java.net.http.HttpClient** is the standard API for sending HTTP requests and receiving responses in pure Java. The API supports both execution modes:

- **Synchronous** (*synchronous*): **client.send(...)** waits until a response is available according to the body handler's rules.
- **Asynchronous** (*asynchronous*): **client.sendAsync(...)** immediately returns a **CompletableFuture<HttpResponse<T>>**, allowing you to compose multiple operations without blocking the calling thread at the moment of dispatch.

Equally important is the **response body**: depending on data type and size, it can be read as **String**, **byte[]**, **Path**, **InputStream**, **Stream<String>**, or a data stream via **Flow.Publisher**.

This lesson belongs to the **Networking and HTTP** chapter of the Java 27 module, using APIs valid in JDK 27 rather than older HTTP guides using APIs that are no longer the default choice for new applications. It also clarifies **HTTP status**, **network exceptions**, **timeouts**, **cancellation**, **character sets**, **memory limits**, and connection lifecycle.

## 1. End-to-End View of an HTTP Call

A typical call consists of:

1. Creating and configuring an **HttpClient**.
2. Creating an **HttpRequest**, choosing URI, method, headers, body, and timeout.
3. Selecting an **HttpResponse.BodyHandler<T>** to shape the incoming body.
4. Sending via **send** or **sendAsync**.
5. Reading **statusCode()**, **headers()**, **uri()**, and **body()**.
6. Interpreting the result per the API contract, handling errors, and releasing resources.

~~~mermaid
flowchart TD
    A["HttpClient reused across multiple requests"]
    B["HttpRequest: URI, method, headers, timeout"]
    C{"Sending mode?"}
    D["send(...) — synchronous"]
    E["sendAsync(...) — CompletableFuture"]
    F["BodyHandler chooses how to consume response body"]
    G["HttpResponse<T>: status, headers, body"]
    H["Check HTTP status and data"]
    I["Close stream / complete subscription if needed"]
    A --> B --> C
    C -->|send| D --> F
    C -->|sendAsync| E --> F
    F --> G --> H --> I
~~~

In the example:

~~~java
HttpResponse<String> response =
    client.send(request, HttpResponse.BodyHandlers.ofString());
~~~

**String** in **HttpResponse<String>** does not mean the HTTP protocol only sends strings. It means the **BodyHandler** converted the HTTP response bytes into a **String** using character encoding rules.

With **BodyHandlers.ofByteArray()**, the return type is **HttpResponse<byte[]>**. With **ofFile(path)**, the type is **HttpResponse<Path>**.

## 2. Creating HttpClient Properly in Java 27

Common imports:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
~~~

Creating a client with a connect timeout and redirect policy:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(5))
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();
~~~

Or using defaults:

~~~java
HttpClient client = HttpClient.newHttpClient();
~~~

Once created, **HttpClient** has fixed configuration and is designed to be **reused across multiple requests**; it can manage and reuse underlying connections. Do not create a new HttpClient per request if your application needs good throughput and connection reuse.

### 2.1. Client Lifecycle

Since Java 21, **HttpClient** implements **AutoCloseable**; this remains true in Java 27. For short-lived CLI programs:

~~~java
try (HttpClient client = HttpClient.newHttpClient()) {
    // Perform requests and finish handling responses.
}
~~~

In server applications, you can create the client at application startup, share it across services, and close it during shutdown.

**Do not misunderstand:** closing HttpClient does not mean an unread streaming response completes instantaneously. If a response's **InputStream**, **Stream<String>**, or Publisher has not been properly consumed/closed/cancelled, shutdown may be prolonged.

### 2.2. Protocol Versions

Java 27 can support **HTTP/1.1, HTTP/2, and HTTP/3** via the default HttpClient. The actual version used also depends on the server and connection negotiation.

~~~java
HttpClient client = HttpClient.newBuilder()
    .version(HttpClient.Version.HTTP_2)
    .build();
~~~

This is a **preferred/requested version per the API**, not a guarantee that every request ends up using HTTP/2. Read **response.version()** to see which version was actually used.

When there is no clear reason to override it, let the client decide based on configuration and endpoint capabilities rather than forcing a version arbitrarily.

## 3. Creating an HttpRequest

A GET request:

~~~java
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://example.com/"))
    .header("Accept", "text/html")
    .timeout(Duration.ofSeconds(10))
    .GET()
    .build();
~~~

The **GET()** method can be written explicitly. If no method is chosen, **HttpRequest.Builder** defaults to GET.

Depending on the goal, you can write:

~~~java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/api/items"))
    .timeout(Duration.ofSeconds(10))
    .header("Accept", "application/json")
    .build();
~~~

A built **HttpRequest** is immutable in request configuration. It can be reused when appropriate, but pay attention to request body repeatability if a **BodyPublisher** supplies streaming content.

### 3.1. Components to Distinguish

| Component | Example | Meaning |
|---|---|---|
| URI | **https://example.com/api/items** | HTTP destination |
| Method | **GET**, **POST**, **PUT**, **DELETE** | Action per HTTP contract |
| Request header | **Accept: application/json** | Response format the client wants to receive |
| Request body | UTF-8 JSON or file | Data the client sends |
| Request timeout | **timeout(Duration.ofSeconds(10))** | Execution time limit for the request per API |
| Response body handler | **ofString()**, **ofFile(...)** | How returned data is processed |

**Accept** and **Content-Type** are not the same:

- **Accept** indicates the content type desired in the response.
- Request **Content-Type** indicates the content type being sent to the server.

If the URI, headers, or payload come from a user, validate them against contracts and security policies before constructing the request.

## 4. Sending Synchronous HTTP with send

**send(HttpRequest, BodyHandler<T>)** blocks the calling thread during the HTTP exchange required to return the response. Depending on the body handler, the body data may already be fully read or still waiting to be consumed.

Complete example, saved in **SyncHttpDemo.java**:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class SyncHttpDemo {

    public static void main(String[] args) throws Exception {
        URI uri = URI.create(
            args.length > 0 ? args[0] : "https://example.com/"
        );

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(10))
            .header("Accept", "text/html")
            .GET()
            .build();

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build()) {

            HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
            );

            System.out.println("Status: " + response.statusCode());
            System.out.println("URI: " + response.uri());
            System.out.println("HTTP: " + response.version());

            String body = response.body();
            System.out.println("Characters: " + body.length());
        }
    }
}
~~~

Run with JDK 27:

~~~bash
javac SyncHttpDemo.java
java SyncHttpDemo
~~~

This example requires an **Internet connection**. Status and content length depend on the runtime response, so no fixed numeric output is assumed.

### 4.1. What Errors Can send Throw?

Important exceptions:

- **IOException**: transmission, connection, timeout, or I/O-level HTTP processing error.
- **InterruptedException**: the sending thread was interrupted while waiting.
- **IllegalArgumentException**: a request does not satisfy validity conditions specified by the API.

When your method has **throws IOException, InterruptedException**, you can let the caller handle them. When catching **InterruptedException**, do not ignore the interrupt signal. If wrapping into an unchecked exception at a boundary that cannot propagate it, restore the interrupt flag:

~~~java
try {
    client.send(request, HttpResponse.BodyHandlers.discarding());
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
        "HTTP send operation interrupted", interrupted
    );
} catch (java.io.IOException failure) {
    throw new IllegalStateException(
        "HTTP send failed", failure
    );
}
~~~

The fact that Java may request cancellation of the exchange when the thread is interrupted **does not guarantee** the server never received or processed the request. Keep this in mind when sending POST/PUT requests with side effects.

## 5. HTTP Status Is Not an IOException

A common misconception: **client.send(...) throws an exception whenever the status is 404 or 500**.

Incorrect. If the HTTP exchange succeeds at the protocol level, **HttpResponse** can return:

~~~java
int status = response.statusCode();
~~~

Whether status is **200**, **404**, **429**, or **500**. HTTP errors under the server contract must be classified by the **application**.

~~~java
HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);

if (response.statusCode() >= 200
        && response.statusCode() < 300) {
    System.out.println("Success: " + response.body());
} else {
    System.err.println(
        "Unsuccessful HTTP status: " + response.statusCode()
    );
}
~~~

| Status Group | General Meaning | Handling Guidance |
|---|---|---|
| **2xx** | Request processed successfully per HTTP semantics | Read response body per contract |
| **3xx** | Redirect or navigation info | Follow redirect policy and validate destination |
| **4xx** | Request/client-side error, e.g., 400/401/403/404/429 | Do not assume retry will succeed; evaluate each status |
| **5xx** | Server/gateway error, e.g., 500/502/503 | May retry when contract and idempotency allow |

**Do not** check only status **== 200** if the API also accepts **201 Created**, **202 Accepted**, or **204 No Content**. Similarly, **2xx** does not guarantee the response always carries a JSON body.

### 5.1. Be Careful When Logging Error Response Bodies

Error responses may contain personal data, tokens, internal details, or very large content. Never log the full body by default.

A better approach:

~~~java
System.err.println(
    "HTTP request failed, status=" + response.statusCode()
        + ", endpoint=" + response.uri().getHost()
);
~~~

In production, add a correlation ID if available while protecting sensitive data, and bound log volume.

## 6. Sending Asynchronous HTTP with sendAsync

**sendAsync** returns a **CompletableFuture<HttpResponse<T>>** without forcing the calling thread to wait for the result on the dispatch line.

~~~java
CompletableFuture<HttpResponse<String>> future =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
    );
~~~

While the request is in flight, the application can perform other work or launch additional independent requests.

Afterward:

~~~java
CompletableFuture<String> textFuture =
    future.thenApply(HttpResponse::body);
~~~

Here **thenApply** creates a stage that extracts the body from the response; no additional HTTP request is made.

### 6.1. Runnable Asynchronous Example

Save as **AsyncHttpDemo.java**:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public class AsyncHttpDemo {

    public static void main(String[] args) {
        URI uri = URI.create(
            args.length > 0 ? args[0] : "https://example.com/"
        );

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build()) {

            CompletableFuture<String> bodyFuture = client
                .sendAsync(
                    request,
                    HttpResponse.BodyHandlers.ofString()
                )
                .thenApply(response -> {
                    int status = response.statusCode();

                    if (status < 200 || status >= 300) {
                        throw new IllegalStateException(
                            "HTTP status: " + status
                        );
                    }

                    return response.body();
                });

            System.out.println("Request sent asynchronously.");

            try {
                String body = bodyFuture.join();
                System.out.println(
                    "Received " + body.length() + " characters."
                );
            } catch (CompletionException failure) {
                System.err.println(
                    "Async error: " + failure.getCause()
                );
            }
        }
    }
}
~~~

Run:

~~~bash
javac AsyncHttpDemo.java
java AsyncHttpDemo
~~~

The example includes **join()** so the CLI program does not exit before receiving the result. This **does not mean sendAsync is synchronous**: sending starts asynchronously, and **join** is used at the boundary where the program needs to wait for the result.

### 6.2. Differences Between join and get

| Method | On Normal Completion | On Failure |
|---|---|---|
| **future.join()** | Returns value | May throw unchecked **CompletionException** |
| **future.get()** | Returns value | Throws checked **ExecutionException**; can be interrupted |
| **future.get(timeout, unit)** | Returns value within wait limit | May throw **TimeoutException** if wait expires |
| **future.cancel(true)** | Attempts to cancel pending/running task | Cancellation does not guarantee the request hasn't reached the server |

With **CompletionException** or **ExecutionException**, the underlying cause is typically accessed via **getCause()**. When creating application-layer errors, preserve the cause instead of copying only the message.

## 7. Combining Multiple Asynchronous Requests

Suppose you need content from two **independent** endpoints. Sending them concurrently can reduce total wait time compared to sequential requests, provided the server and network have sufficient capacity.

~~~java
HttpRequest first = HttpRequest.newBuilder(
        URI.create("https://example.com/"))
    .timeout(Duration.ofSeconds(10))
    .build();

HttpRequest second = HttpRequest.newBuilder(
        URI.create("https://www.example.org/"))
    .timeout(Duration.ofSeconds(10))
    .build();

CompletableFuture<HttpResponse<String>> f1 =
    client.sendAsync(first, HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<String>> f2 =
    client.sendAsync(second, HttpResponse.BodyHandlers.ofString());

CompletableFuture<Void> all =
    CompletableFuture.allOf(f1, f2);

all.join();

HttpResponse<String> r1 = f1.join();
HttpResponse<String> r2 = f2.join();

System.out.println(r1.statusCode());
System.out.println(r2.statusCode());
~~~

This snippet requires importing **java.net.URI**, **java.net.http.***, and **java.util.concurrent.CompletableFuture**, along with an open **HttpClient**.

Notes:

1. Both **sendAsync** calls are started before **join**.
2. **allOf** waits for all futures to complete; if one fails, the combined future completes exceptionally and **join** throws an exception.
3. **allOf** does not decide which request to retry or cancel.
4. Check **statusCode()** on each response, because 404/500 does not fail the future automatically.
5. Never spawn unbounded asynchronous requests without limiting concurrency.

### 7.1. thenApply, thenCompose, and thenCombine

| API | Meaning | Example Use |
|---|---|---|
| **thenApply(fn)** | Transforms the result once the stage completes | Extract **response.body()** or check status |
| **thenCompose(fn)** | Chains a new stage returning a **CompletionStage** | Fetch a token, then call an endpoint needing that token |
| **thenCombine(other, fn)** | Combines two independent stages once both finish | Merge two responses |
| **allOf(...)** | Waits for multiple futures | Synchronize completion of a group of requests |
| **exceptionally(fn)** | Recovers when a stage fails | Apply a controlled fallback |
| **whenComplete((value,error) -> ...)** | Observes result or error | Record metrics or logs without altering result by default |

**thenApply** does not guarantee running on a separate executor. The callback may execute on the thread completing the stage or the thread calling a stage method. If a callback does long CPU work, offload it to an appropriate executor with **thenApplyAsync(fn, executor)**.

## 8. Comparing send and sendAsync

| Criterion | **send** | **sendAsync** |
|---|---|---|
| Return type | **HttpResponse<T>** | **CompletableFuture<HttpResponse<T>>** |
| Calling thread | Blocks on the send call | Returns before request completes |
| Code structure | Sequential, easy to follow | Composes completion stages |
| I/O errors | **IOException**, **InterruptedException** | Future completes exceptionally, typically observed via **CompletionException**/**ExecutionException** |
| Suitable for | CLIs, sequential logic, virtual-thread-per-task | Multiple independent calls or async pipelines |
| Body handling | Same **BodyHandler<T>** system | Same **BodyHandler<T>** system |
| Resource limits | Still needs timeouts, concurrency limits | Still needs timeouts, concurrency limits |
| Single-call performance | Not inherently worse on the network | Does not make the server respond faster |

### 8.1. Pairing send with Virtual Threads

In Java 27, **virtual threads** are a standard feature and make the **thread-per-task** model effective for many blocking I/O operations. Therefore, you are not forced to rewrite every **send** call to **sendAsync** to achieve good concurrency.

~~~java
try (var executor =
        java.util.concurrent.Executors
            .newVirtualThreadPerTaskExecutor()) {

    var future = executor.submit(
        () -> client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        )
    );

    HttpResponse<String> response = future.get();
    System.out.println(response.statusCode());
}
~~~

This snippet assumes **client** and **request** have already been created and the client remains open until the task finishes.

Choosing between them:

- **send + virtual threads** when you want sequential, readable, easy-to-debug code per task.
- **sendAsync + CompletableFuture** when coordinating async pipelines or working within an already asynchronous architecture.
- Within a well-functioning reactive/event-loop framework, avoid arbitrarily mixing in blocking calls without understanding how the framework schedules execution.

## 9. Response Body Is Bytes Before Becoming Java Data

An HTTP response carries status, headers, and body bytes. **BodyHandler<T>** defines how to turn that body into the desired Java type.

~~~java
HttpResponse<byte[]> bytesResponse = client.send(
    request,
    HttpResponse.BodyHandlers.ofByteArray()
);

HttpResponse<String> textResponse = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
~~~

The two calls above are **two separate requests**, if executed as written. They do not share the same response body.

Structure:

~~~text
HTTP response: status + headers + body bytes
                           |
                           v
                BodyHandler<T> receives ResponseInfo
                           |
                           v
                BodySubscriber<T> consumes bytes
                           |
                           v
                 HttpResponse<T>.body()
~~~

With built-in handlers, Java performs most byte reception and assembly. For specialized cases, you can implement custom **BodyHandler** and **BodySubscriber** types.

## 10. BodyHandlers Selection Table

| Body Handler | Type **T** | Suitable For | Things to Note |
|---|---|---|---|
| **ofString()** | **String** | Small or medium JSON/text | Picks charset from Content-Type, falls back to UTF-8 |
| **ofString(Charset)** | **String** | Endpoints with contractually fixed charset | Ignores response-declared charset and uses specified charset |
| **ofByteArray()** | **byte[]** | Small binary data or in-RAM processing | Entire body resides in memory |
| **ofFile(Path)** | **Path** | Downloading data to a file | Must check status and handle error/target files |
| **ofInputStream()** | **InputStream** | Sequential reading of large bodies | **Must read to end or close stream** |
| **ofLines()** | **Stream<String>** | Line-oriented text data | **Must consume or close stream** |
| **ofPublisher()** | **Flow.Publisher<List<ByteBuffer>>** | Connecting reactive/streaming pipelines | Single subscriber; must honor backpressure/cancel |
| **discarding()** | **Void** | When body content is not needed | Still receives/discards body per handler |
| **replacing(value)** | Type of **value** | Returning a fixed value after discarding body | Do not use to skip HTTP status classification |
| **limiting(handler, maxBytes)** | Type of inner handler | Bounding bytes from external content | Exceeding limit fails the body exchange |

In Java 27, **BodyHandlers.limiting(...)** is a useful option when reading JSON/text from untrusted sources. Set a limit matching the API contract; too small a threshold will fail valid responses.

**Core point:** Built-in BodyHandlers **do not determine success/failure from status codes**. They still receive the body on status 404, 429, or 500 unless you write a custom handler with specific rules.

## 11. Reading Text and Charsets: ofString

Simple example:

~~~java
HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);

String text = response.body();
~~~

**ofString()** inspects the **charset** parameter in the **Content-Type** header to decode. If the header specifies no charset or the charset is unsupported, the API falls back to **UTF-8**.

When the API contract specifies UTF-8 explicitly, specify it directly:

~~~java
import java.nio.charset.StandardCharsets;

HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);
~~~

Here, the response is decoded using the program-specified UTF-8 regardless of any charset declared in the header.

### 11.1. Do Not Convert byte[] to String with an Implicit Charset

Risky approach:

~~~java
byte[] bytes = response.body();
String text = new String(bytes); // Environment default charset
~~~

If the data is known to be UTF-8:

~~~java
String text = new String(bytes, StandardCharsets.UTF_8);
~~~

In practice, if you already want a String, **BodyHandlers.ofString(StandardCharsets.UTF_8)** is clearer.

### 11.2. Content-Type and Content-Encoding Differ

- **Content-Type** specifies the media type and optionally the charset, e.g., **text/plain; charset=UTF-8**.
- **Content-Encoding** describes the wire encoding/compression format, e.g., **gzip**.

Choosing a charset **does not** mean you have automatically handled every content encoding. Do not request a content encoding that your client/pipeline has no decoding policy for. If an endpoint returns compressed data, verify client support and the HTTP contract before processing the body.

## 12. Reading Binary Data: ofByteArray

For small binary responses:

~~~java
HttpResponse<byte[]> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofByteArray()
);

int status = response.statusCode();
byte[] payload = response.body();

System.out.println("Status: " + status);
System.out.println("Bytes: " + payload.length);
~~~

This works well when the body is bounded and the application needs the bytes in RAM.

**Do not** use **ofByteArray()** for downloads of hundreds of MB or unbounded responses. A single byte array has JVM limits, and many concurrent requests can create severe memory pressure.

### 12.1. Bounding the Body with limiting (Java 27)

~~~java
import java.net.http.HttpResponse;

long maxBytes = 1024L * 1024L; // 1 MiB

HttpResponse.BodyHandler<byte[]> handler =
    HttpResponse.BodyHandlers.limiting(
        HttpResponse.BodyHandlers.ofByteArray(),
        maxBytes
    );

HttpResponse<byte[]> response = client.send(request, handler);
~~~

If received body bytes exceed **maxBytes**, the inner subscriber receives an **IOException** error and the upstream subscription is cancelled per API contract. With async calls, the error normally becomes an exceptionally completed future.

This limits body bytes allocated/received by the handler, and is not a substitute for policies on:

- Concurrent request limits.
- Connection/request timeouts.
- Bandwidth limits or application quotas.
- Validating content type before parsing.

**Content-Length** is helpful as a reference but may be absent or fail to describe every transfer case. Do not rely **solely** on this header to protect memory.

## 13. Writing Response Bodies Directly to a File: ofFile

To download a file:

~~~java
import java.nio.file.Path;
import java.net.http.HttpResponse;

Path destination = Path.of("download.bin");

HttpResponse<Path> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofFile(destination)
);

System.out.println("Status: " + response.statusCode());
System.out.println("Saved to: " + response.body());
~~~

With **ofFile**, when **HttpResponse<Path>** returns normally, the body has already been written to the file. The path in **response.body()** indicates the file location.

**Note on existing files:** **ofFile(path)** defaults to opening the file with **CREATE, WRITE**, without implicitly adding **TRUNCATE_EXISTING**. If overwriting an older file that was longer than the new body, leftover trailing bytes can corrupt data. Use a new/empty file (like the temp-file example below), or explicitly pass appropriate **OpenOption** flags when overwriting is part of the contract.

**Caution:** The download handler writes the response body regardless of whether HTTP is 2xx. If the server returns **404** with an HTML error page, the target file may contain the **error page** instead of the intended content.

### 13.1. Downloading Safely to a Temporary File Before Moving to Destination

A clean pattern is downloading to a temporary file:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

static Path downloadChecked(
        HttpClient client,
        HttpRequest request,
        Path target
) throws IOException, InterruptedException {

    Path absoluteTarget = target.toAbsolutePath();
    Path parent = absoluteTarget.getParent();

    Path temporary = Files.createTempFile(
        parent, "http-download-", ".part"
    );

    boolean accepted = false;

    try {
        HttpResponse<Path> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofFile(temporary)
        );

        if (response.statusCode() != 200) {
            throw new IOException(
                "Download failed, HTTP " + response.statusCode()
            );
        }

        Files.move(
            temporary,
            absoluteTarget,
            StandardCopyOption.REPLACE_EXISTING
        );

        accepted = true;
        return absoluteTarget;
    } finally {
        if (!accepted) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

In this example:

1. The parent directory of **target** must exist and allow file creation.
2. The body is written to a temp file, not directly into the target file.
3. Only upon status **200** per this download contract is the file moved to the destination.
4. On failure, **finally** attempts to delete the temp file.
5. **Files.move** as shown does not guarantee an **atomic** replacement; if atomic move is required, verify filesystem support and design appropriate recovery.

Checking strictly for **200** is a rule specific to this full-file download example. For endpoints supporting **206 Partial Content**, resume, ETag, or checksums, a fuller protocol is needed. Never stitch partial content into a complete file without verifying ranges and integrity.

### 13.2. Do Not Trust Server-Supplied Filenames

**BodyHandlers.ofFileDownload(directory)** can extract a filename from the **Content-Disposition** header. When downloading external data, never treat a filename from headers or user input as a trusted path without controls.

To enforce strict control over filenames and write permissions, many applications prefer **ofFile(targetPath)** with an application-generated and pre-validated destination.

## 14. Streaming with ofInputStream

**ofInputStream()** is the choice when the application needs to consume the body as a stream rather than holding it all in RAM.

~~~java
import java.io.InputStream;

HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

try (InputStream stream = response.body()) {
    byte[] prefix = stream.readNBytes(64);
    System.out.println("Bytes read: " + prefix.length);
}
~~~

### 14.1. Why Can the Response Return Early?

With **ofInputStream**, Java can return **HttpResponse<InputStream>** once headers have arrived, even before the entire body has been received. Calling **stream.read()** may continue waiting on network data.

Therefore:

- Returning from **send** or **sendAsync** with this handler **does not necessarily** mean the body has finished arriving.
- Responsibility for handling the body remains with the application after obtaining the response.
- If you do not wish to keep reading, **close the stream** to allow resource release.
- Closing early may prevent the underlying connection from being reused.

### 14.2. Copying the Body to an OutputStream

Example using streaming to write content to a file:

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

try (InputStream input = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException(
            "Invalid HTTP status: " + response.statusCode()
        );
    }

    try (OutputStream output =
            Files.newOutputStream(Path.of("download.bin"))) {
        input.transferTo(output);
    }
}
~~~

This snippet requires importing **java.io.IOException** and the **client** and **request** variables. In real programs, add a size cap and temp-file writing, as **transferTo** does not enforce a byte limit on its own.

### 14.3. Do Not Abandon the Stream

Risky pattern:

~~~java
HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

// Neither read nor closed response.body(): may hold HTTP resources.
~~~

The right approach is using **try-with-resources** or ensuring the stream is consumed to EOF. A client can stall during shutdown if streaming exchanges remain open without being completed or cancelled.

## 15. Line-by-Line Text Processing with ofLines

For long text responses where each line is a record or message, you can use:

~~~java
HttpResponse<java.util.stream.Stream<String>> response =
    client.send(
        request,
        HttpResponse.BodyHandlers.ofLines()
    );

try (var lines = response.body()) {
    lines.forEach(System.out::println);
}
~~~

**ofLines** returns a **Stream<String>**. This stream can consume lines as data arrives; it has not necessarily read the entire body when the response returns.

If taking only a few lines:

~~~java
try (var lines = response.body()) {
    lines.limit(10).forEach(System.out::println);
}
~~~

Closing the stream is still necessary after stopping early. If **limit(10)** never receives ten lines and the source keeps the connection open, consumption can still wait; configure timeouts/cancellation according to the data stream contract.

### 15.1. What ofLines Does Not Do

- Does not automatically parse each line into a JSON object.
- Does not implement protocol rules such as **Server-Sent Events (SSE)**.
- Does not automatically reconnect when the server drops the stream.
- Does not enforce limits on total line count or individual line size per business contract.

For **NDJSON** (*newline-delimited JSON*), parse each line with an appropriate JSON library. Handle malformed lines and bound the size of externally supplied data.

## 16. Publisher-Based Response Bodies and Backpressure

API:

~~~java
HttpResponse<
    java.util.concurrent.Flow.Publisher<
        java.util.List<java.nio.ByteBuffer>
    >
> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofPublisher()
);
~~~

**BodyHandlers.ofPublisher()** turns the body into a **Flow.Publisher<List<ByteBuffer>>** for a subscriber to consume under the reactive streams model.

Key points:

1. The publisher is returned **once headers arrive**, not necessarily after the body finishes.
2. A response's publisher is designed for **a single subscriber**.
3. The subscriber must call **Subscription.request(n)** to demand data according to capacity (*backpressure*).
4. If stopping consumption, you must **cancel** the subscription properly.
5. Do not build a complex custom subscriber just to read a small response as a String.

If the application does not already use **Flow.Subscriber**, **ofInputStream** or **ofFile** is typically a simpler starting point for streaming.

### 16.1. BodyHandler and BodySubscriber Differ

- **BodyHandler<T>** is invoked when response headers arrive, receives **ResponseInfo** (status, headers, version), and selects how to process the body.
- **BodySubscriber<T>** is the component that receives body bytes and completes the result of type **T**.

You can write a custom handler when handling depends on status:

~~~java
import java.nio.charset.StandardCharsets;
import java.net.http.HttpResponse;

HttpResponse.BodyHandler<String> handler = responseInfo -> {
    if (responseInfo.statusCode() == 204) {
        return HttpResponse.BodySubscribers.replacing("");
    }

    return HttpResponse.BodySubscribers.ofString(
        StandardCharsets.UTF_8
    );
};
~~~

Even though the body handler sees **status**, the application should still inspect **response.statusCode()** to drive success/failure logic. **replacing("")** explicitly discards the body in that branch.

## 17. Sending JSON via POST: Request Body vs. Response Body

To send a JSON payload, use **HttpRequest.BodyPublishers.ofString(...)**:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

String json = """
    {"sku":"P-01","quantity":2}
    """;

HttpRequest post = HttpRequest.newBuilder(
        URI.create("https://example.com/api/orders"))
    .header("Content-Type", "application/json; charset=UTF-8")
    .header("Accept", "application/json")
    .timeout(Duration.ofSeconds(10))
    .POST(HttpRequest.BodyPublishers.ofString(
        json, StandardCharsets.UTF_8
    ))
    .build();
~~~

Then:

~~~java
HttpResponse<String> response = client.send(
    post,
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);
~~~

**BodyPublishers** and **BodyHandlers** perform opposite roles:

| Group | Data Flow | Examples |
|---|---|---|
| **HttpRequest.BodyPublishers** | Java data → outbound bytes | **ofString**, **ofByteArray**, **ofFile**, **noBody** |
| **HttpResponse.BodyHandlers** | Inbound bytes → Java data | **ofString**, **ofByteArray**, **ofFile**, **ofInputStream** |

**BodyPublishers.ofString** does not generate JSON from Java objects. If you need to convert a **record** into JSON, serialize it first with a suitable JSON library, then send the resulting JSON string.

### 17.1. POST Is Not Safe to Retry by Default

A POST creating an order may have succeeded on the server right before the connection dropped. If you automatically retry without rules, you could create two orders.

When a system must retry an operation with side effects, design an **idempotency key**, a retry contract, and a server-side outcome lookup mechanism. Do not treat every **IOException**, timeout, or 5xx status as a safe signal to resend the same request.

## 18. Timeouts and Request Cancellation

Two common timeouts:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/"))
    .timeout(Duration.ofSeconds(10))
    .build();
~~~

| Timeout | Scope | What It Does Not Guarantee |
|---|---|---|
| **connectTimeout** | Limits time to establish a new connection | Not a deadline for the entire workflow |
| **HttpRequest.Builder.timeout** | Maximum duration for the HTTP request per API contract | Does not cap all subsequent body processing after a streaming response returns |
| **Future.get(timeout)** | Time the calling thread waits for the future result | Does not cancel the request automatically |
| **CompletableFuture.orTimeout(...)** | Completes the future exceptionally on expiry | Not a guarantee that all underlying I/O is cancelled |
| **cancel(true)** on a sendAsync future | Best-effort request to cancel the exchange | Does not guarantee the request wasn't sent/executed on the server |

### 18.1. Timeout Exceptions

Java provides exceptions in this hierarchy:

- **java.net.http.HttpTimeoutException** for HTTP requests exceeding their timeout.
- **java.net.http.HttpConnectTimeoutException** for connection timeouts; it is a subclass of **HttpTimeoutException**.

~~~java
try {
    client.send(
        request,
        HttpResponse.BodyHandlers.discarding()
    );
} catch (java.net.http.HttpConnectTimeoutException failure) {
    System.err.println("Connection establishment timed out");
} catch (java.net.http.HttpTimeoutException failure) {
    System.err.println("HTTP request timed out");
} catch (java.io.IOException failure) {
    System.err.println("I/O error: " + failure.getMessage());
}
~~~

The snippet must handle or declare **InterruptedException** separately. Catch order matters: **HttpConnectTimeoutException** must come before its parent **HttpTimeoutException**.

### 18.2. Cancellation with Async

~~~java
CompletableFuture<HttpResponse<String>> future =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
    );

// When the application explicitly decides to cancel:
boolean cancelled = future.cancel(true);
~~~

Although **future.cancel(true)** may initiate cancellation of the HTTP exchange on the default HttpClient, this action is **best effort**. The server may already have received the request and client-side resource cleanup may happen asynchronously afterward.

With multiple dependent futures, clearly define which tasks must be cancelled and which may continue. Do not assume cancelling a composite future automatically cancels every child request.

## 19. Redirects, TLS, and HTTP Safety

### 19.1. Redirects

~~~java
HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();
~~~

Policies include **NEVER**, **ALWAYS**, and **NORMAL**. The default policy is **NEVER**. **NORMAL** follows redirects according to API rules without automatically downgrading from **HTTPS** to **HTTP**.

A redirect can change the request destination. If the server returns 3xx, the final response is not necessarily from the same URI as the original request. You can check:

~~~java
System.out.println(response.uri());
System.out.println(response.previousResponse().isPresent());
~~~

**response.uri()** reports the actual URI of the response; **previousResponse()** can provide intermediate responses when redirects occurred.

### 19.2. Prefer HTTPS

For sensitive data, use **https://** and Java's TLS verification. Never disable certificate or hostname verification just to “make it work.”

### 19.3. Preventing SSRF When URIs Are User-Specified

If a server application accepts an external URL and calls HttpClient, **server-side request forgery (SSRF)** can arise: an attacker causes the server to access internal resources they are not authorized to reach.

Apply explicit policies:

- Allow only approved schemes and hostnames/ports.
- Disallow access to internal resources, loopback, or metadata services unless explicitly authorized.
- Validate every hop after redirects, not just the initial URI.
- Account for DNS resolution/rebinding and network-layer access controls.
- Enforce timeouts, body limits, and concurrency caps.

Examples using **https://example.com/** illustrate the API, not advice to let users supply arbitrary URLs to a fetch-proxy service.

### 19.4. HTTP Headers and Sensitive Data

Never log **Authorization** headers, cookies, tokens, or full requests/responses directly. When debugging, retain only allowed fields and redact/mask sensitive values.

## 20. Designing a Testable HTTP Service

A business service class should receive **HttpClient** via its constructor rather than creating a new client inside every method.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Objects;

public final class ProductApiClient {
    private final HttpClient client;
    private final URI endpoint;

    public ProductApiClient(HttpClient client, URI endpoint) {
        this.client = Objects.requireNonNull(client);
        this.endpoint = Objects.requireNonNull(endpoint);
    }

    public String getProducts() throws Exception {
        HttpRequest request = HttpRequest.newBuilder(endpoint)
            .timeout(Duration.ofSeconds(10))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(
                java.nio.charset.StandardCharsets.UTF_8
            )
        );

        int status = response.statusCode();

        if (status < 200 || status >= 300) {
            throw new IllegalStateException(
                "Product API returned status " + status
            );
        }

        return response.body();
    }
}
~~~

This snippet is a class that can be saved as **ProductApiClient.java**, using stable APIs. In a real application:

- Accept only contract-validated URIs.
- Add body size limits before parsing JSON.
- Avoid **throws Exception** on public APIs when specific failure modes can be expressed cleanly.
- Use an adapter interface or local mock HTTP server in integration tests.
- Share one HttpClient across many operations and manage its lifecycle at application configuration level.

### 20.1. Test Categories

| Test Type | What to Verify |
|---|---|
| Unit tests for status classification | 2xx accepted, 4xx/5xx handled properly |
| Integration tests with mock HTTP server | URI, method, headers, request body, timeout, and response body |
| Charset tests | UTF-8 and other contract charsets |
| Large response tests | Body limits and streaming without holding all bytes in RAM |
| Cancellation tests | Cancelled/timed-out tasks handled per policy |
| Streaming resource tests | InputStream/Stream always closed or consumed |
| Redirect tests | Never leaves allowlist |
| Async tests | Independent requests actually start before waiting; future failures are reported |

To avoid depending on live networks in CI, use a **loopback** HTTP test server or an approved mock adapter. The JDK includes the **jdk.httpserver** module providing **HttpServer** for simple HTTP scenarios; applications may also use a framework-appropriate test server library. Testing over the public Internet is often flaky and hard to reproduce.

## 21. When to Choose Which Body Handler

~~~mermaid
flowchart TD
    A["Need to handle HTTP response"]
    B{"Need body content?"}
    C["BodyHandlers.discarding()"]
    D{"Is body small text?"}
    E["ofString(...) + byte limit"]
    F{"Need byte[] in RAM?"}
    G["ofByteArray() + limit"]
    H{"Write straight to file?"}
    I["ofFile(path) + status check"]
    J{"Need incremental byte/line reading?"}
    K["ofInputStream() or ofLines()"]
    L["ofPublisher() if Flow pipeline required"]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|Yes| E
    D -->|No| F
    F -->|Yes| G
    F -->|No| H
    H -->|Yes| I
    H -->|No| J
    J -->|Yes| K
    J -->|Reactive data| L
~~~

This flowchart is a starting guide. You must still account for response status, timeouts, size, content format, and resource release.

## 22. Common Pitfalls

| Mistake or Misconception | Consequence | Fix |
|---|---|---|
| Assuming status **404** throws **IOException** | Failure logic is skipped | Check **response.statusCode()** |
| Calling **sendAsync** and immediately **join**ing in a loop | Turns concurrent calls sequential | Start independent futures before waiting |
| Using **thenApply(HttpResponse::body)** without checking status | Treats HTML error page as valid data | Check status before returning body |
| Choosing **ofByteArray/ofString** for unbounded bodies | High memory use, OOME risk | Use **limiting**, streaming, or file output |
| Not closing **ofInputStream/ofLines** | Holds resources, may stall shutdown | try-with-resources, read to end, or close |
| Writing **ofFile** straight to an important file | Saves 404 error page or unvalidated content | Write temp file, verify status, then move |
| Confusing **BodyPublishers** and **BodyHandlers** | Wrong data direction | Publishers send request; Handlers receive response |
| Using implicit default charset | Corrupted text characters | Specify UTF-8 or contract charset |
| Treating **get(timeout)** as cancelling the HTTP request | Exchange may still be running | Design explicit cancellation |
| Treating **cancel(true)** as proving server didn't process POST | Retrying may duplicate operations | Use idempotency policy |
| Creating a new HttpClient per HTTP request | Misses connection and resource reuse | Reuse client |
| Skipping request timeout with virtual threads | Tasks can still wait indefinitely | Set timeouts and cancellation policies |
| Assuming configuring HTTP/2 guarantees HTTP/2 for every response | Version depends on negotiation | Check **response.version()** |
| Letting users pass arbitrary URIs | SSRF risk | Allowlist, validate redirects and network |
| Relying solely on **Content-Length** for protection | Header may be absent or untrustworthy | Limit actual consumed bytes |
| Logging tokens or Authorization headers | Secret leakage | Mask or omit from logs |
| Using streaming handler then closing client before reading body | Request may still be incomplete | Manage body and client lifetimes clearly |

## 23. Practice Exercise

Build an **HttpDownloader** with two methods:

~~~java
String fetchText(URI uri) throws Exception;

Path download(URI uri, Path destination) throws Exception;
~~~

Requirements:

1. Use an **HttpClient** passed through the constructor.
2. Each request has a timeout; accept only **HTTPS** and hosts on an allowlist.
3. **fetchText** uses **BodyHandlers.limiting(BodyHandlers.ofString(UTF_8), maxBytes)** and accepts 2xx statuses matching the contract.
4. **download** downloads to a temp file and moves to destination only after checking status and data.
5. Implement **fetchBothAsync(URI a, URI b)** with two **sendAsync** calls, then combine using **thenCombine** or **allOf**.
6. If a request fails, preserve the cause of **CompletionException/ExecutionException** in the application-level error.
7. Also handle cases where the response is 204 or has no body.
8. Write tests simulating slow responses, oversized responses, 404/500, and off-allowlist redirects.
9. If using **ofInputStream**, ensure the stream is closed even when status is invalid.
10. Record observations and analyze when **send + virtual threads** is simpler than **sendAsync + CompletableFuture**.

### Self-Check Questions

1. What is the difference between **HttpResponse<String>** and **HttpResponse<InputStream>**?
2. Why does **sendAsync** not guarantee an individual HTTP request finishes faster?
3. If the server returns 500 with a JSON body, does **ofString()** automatically throw IOException?
4. When can **response.body()** be returned before all content has arrived?
5. Why must the body from **ofInputStream** be completely read or closed?
6. How do the scopes of **Future.get(timeout)** and **HttpRequest.timeout** differ?
7. Why should a downloaded response not be written directly to the final file before checking status?
8. What additional mechanisms are needed beyond virtual threads to avoid overloading backend servers?
9. Does **BodyHandlers.limiting** replace time limits and request count limits?
10. If you want to process an NDJSON response with millions of lines, which body handler would you choose?

## 24. Key Takeaways

- **HttpClient** is Java 27's current standard HTTP API, reusable across many requests and lifecycle-managed via **AutoCloseable**.
- **send** executes synchronously; **sendAsync** returns a **CompletableFuture** for coordinating asynchronous calls.
- Both share the same **HttpRequest** and **BodyHandler<T>** types, differing primarily in how waiting is handled.
- **HttpResponse<T>** carries status, headers, URI, protocol version, and a body of type **T**.
- HTTP **4xx/5xx does not automatically throw IOException**; check **statusCode()** per the API contract.
- **ofString** suits bounded text, **ofByteArray** small binary data, **ofFile** downloads, and **ofInputStream/ofLines** streaming.
- With **ofInputStream**, **ofLines**, and **ofPublisher**, you must fulfill responsibility for consuming/closing/cancelling the body; the response may arrive before the entire body does.
- Java 27's **BodyHandlers.limiting(...)** caps received bytes, without replacing timeouts or backpressure.
- **BodyPublishers** produce request bodies; **BodyHandlers** consume response bodies.
- Set timeouts for both connection and request; async cancellation is best effort and does not guarantee the server did not process the request.
- Use **send + virtual threads** for readable synchronous code across many I/O tasks; use **sendAsync** when architecture requires composing async stages.
- Bound concurrency, response sizes, redirects, and allowed URIs; avoid leaking headers containing secrets.
- Test against a mock/local server to control status, headers, bodies, timeouts, redirects, and streaming scenarios.

## References

- [Java SE 27 API — HttpClient](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 27 API — HttpClient.Builder](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
- [Java SE 27 API — HttpRequest](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.html)
- [Java SE 27 API — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html)
- [Java SE 27 API — HttpResponse](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.html)
- [Java SE 27 API — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [Java SE 27 API — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html)
- [Java SE 27 API — CompletableFuture](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java SE 27 API — Flow](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Flow.html)
- [Java SE 27 API — HttpTimeoutException](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [Oracle Java SE 27 — Networking and HTTP Client](https://docs.oracle.com/en/java/javase/27/core/java-networking.html)
