# Sending Requests in Java and Checking How Response Bodies Are Read and Closed

> **Hands-On Practice — HTTP Request–Response.** This lab uses `java.net.http.HttpClient` to send HTTP requests, inspect status/headers/body, and prove why **fully reading, properly closing, and handling mid-body errors** are essential parts of client–server communication. You will build a local HTTP server producing fixed-length, chunked, bodyless, redirecting, and abruptly truncated responses.

## 1. Objectives and Final Deliverables

After completing this lesson, you will be able to:

1. Create `HttpClient` and `HttpRequest`, send `GET`, and read the URL, method, status code, protocol version, and response headers in Java.
2. Distinguish `BodyHandlers.ofString()`, `ofInputStream()`, `discarding()`, and `ofFile()` to choose the right handler.
3. Read a body in an `InputStream.read(...)` loop until `-1`, count actual bytes received, and verify against `Content-Length` when present.
4. Close `InputStream` via `try-with-resources` on all code paths, including error handling and partial reads.
5. Explain why closing a stream before reading to completion can prevent connection reuse, whereas draining/discarding the body allows the HTTP client to reuse connections.
6. Distinguish `200 OK`, `204 No Content`, `302 Found`, `404 Not Found`, and transport errors occurring **after status 200 was already received**.
7. Avoid confusing `Transfer-Encoding: chunked` framing with user data, or mistaking `available()` and `Content-Length` for bytes already read.
8. Extend this pattern to caching, redirects, content negotiation, compression, timeouts, and HTTP/2 without conflating connection differences with response semantics.

**Deliverables:** runnable code in your lab directory, a log table of request runs, byte-count comparisons, and answers to the end-of-lesson scenarios.

## 2. Why Does the Response Body Lifecycle Matter?

A request is not finished for an application simply because the status line and headers arrived. For example:

```http
GET /large HTTP/1.1
Host: 127.0.0.1:8767
Accept: application/octet-stream

HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 65536

<65536 bytes of data>
```

The block above illustrates **two consecutive messages**: request first, response second; `<65536 bytes of data>` is a placeholder note, not literal characters of the actual body.

When using `BodyHandlers.ofInputStream()`, Java hands the application an `InputStream` to **keep reading the body**. Once `HttpClient.send(...)` returns, reading the body may still be unfinished. Failing to finish reading or close the stream can hold onto network resources and hinder connection reuse.

By contrast, `BodyHandlers.ofString()` and `ofFile()` complete the response only after their subscribers finish processing the body; you do not manually close an `InputStream` from those two handlers. `discarding()` receives and discards the body when its contents are unneeded.

| Body Handler | `HttpResponse.body()` | Best For | What to Control |
| --- | --- | --- | --- |
| `BodyHandlers.ofString(UTF_8)` | `String` | Small JSON/text, bounded size | Do not use for huge or untrusted bodies without size limits |
| `BodyHandlers.ofByteArray()` | `byte[]` | Small binary data processed in RAM | Entire body is buffered in memory |
| `BodyHandlers.ofInputStream()` | `InputStream` | Large files, streaming, chunk-by-chunk reading | **Must drain or close**; prefer `try-with-resources` |
| `BodyHandlers.discarding()` | `Void` (usually `null`) | Need status/headers but not body | Client still consumes and discards bytes; does not skip downloading |
| `BodyHandlers.ofFile(path)` | `Path` | Saving body to disk | Verify status, size, content, and write completion before trusting file |

**Note on HTTP statuses:** `HttpClient` does not automatically throw exceptions on `4xx`/`5xx` responses. You can still read error bodies normally; the application must check `response.statusCode()` itself. If the message drops mid-transfer, `IOException` may occur **after** your code already printed `200`.

### Three Easily Confused States

```mermaid
flowchart TD
    A[Receive status and headers] --> B{Select BodyHandler}
    B --> C[ofString / ofFile / discarding]
    B --> D[ofInputStream]
    C --> E[Handler completes body processing]
    D --> F{Application handles stream}
    F -->|Reads to EOF| G[Body fully consumed]
    F -->|Reads partially only| H[Close stream in finally / try-with-resources]
    F -->|Read hits IOException| H
    E --> I[Check status, bytes, and content]
    G --> I
    H --> J[Do not treat body as complete]
```

Reading the body to completion and closing the body are **two different operations**: closing before EOF frees resources without proving the download finished; reading to EOF satisfies the byte stream condition while still requiring status and business-integrity checks.

## 3. Setting Up the Environment

**Requirements:** JDK 17 or newer (not JRE only), terminal, text editor. Sample commands use PowerShell on Windows; on Linux/macOS replace `curl.exe` with `curl` and use the matching shell syntax. No third-party libraries, Maven, Gradle, or Internet are needed.

Check:

```powershell
java -version
javac -version
```

Create a separate directory, such as `java-http-body-lab`, and place **two files** `LabServer.java` and `LabClient.java` there. The `java ... .java` commands below use *source-file mode* available since Java 11; the lesson pins JDK 17 so the code can use `HexFormat` and modern APIs.

Diagram:

```text
Java LabClient                  Java LabServer
(HttpClient)                    (HttpServer)
   | GET /text --------------------> |
   | <---- 200 + Content-Length ---- |
   | GET /large -------------------> |
   | <---- 200 + 65536 bytes ------- |
   | GET /chunked -----------------> |
   | <---- 200 + chunked body ------ |
   | GET /broken ------------------> |
   | <---- 200 headers + partial --- X (stream cut)
```

Both server and client run on `127.0.0.1`, port `8767`. Data generated by the lab contains no secrets.

## 4. Writing the Simulated HTTP Server

Create `LabServer.java`:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class LabServer {
    private static final byte[] LARGE = makeLarge();

    private static byte[] makeLarge() {
        byte[] data = new byte[65_536];
        for (int i = 0; i < data.length; i++) {
            data[i] = (byte) ('A' + i % 26);
        }
        return data;
    }

    private static void writeText(HttpExchange ex, int status, String text)
            throws IOException {
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set(
            "Content-Type", "text/plain; charset=utf-8");
        ex.sendResponseHeaders(status, data.length);
        try (OutputStream out = ex.getResponseBody()) {
            out.write(data);
        }
    }

    private static void serve(HttpExchange ex) throws IOException {
        String method = ex.getRequestMethod();
        String path = ex.getRequestURI().getPath();
        System.out.println(method + " " + path);

        ex.getResponseHeaders().set("Cache-Control", "no-store");
        ex.getResponseHeaders().set("X-Lab", "java-response-body");

        if (!method.equals("GET")) {
            ex.getResponseHeaders().set("Allow", "GET");
            writeText(ex, 405, "Only GET is supported\n");
            return;
        }

        switch (path) {
            case "/text":
                writeText(ex, 200, "Chào từ Java HTTP!\n");
                return;

            case "/missing":
                writeText(ex, 404, "Resource not found\n");
                return;

            case "/empty":
                ex.sendResponseHeaders(204, -1); // No Content
                return;

            case "/redirect":
                ex.getResponseHeaders().set("Location", "/text");
                ex.sendResponseHeaders(302, -1);
                return;

            case "/large":
                ex.getResponseHeaders().set(
                    "Content-Type", "application/octet-stream");
                ex.sendResponseHeaders(200, LARGE.length);
                try (OutputStream out = ex.getResponseBody()) {
                    for (int pos = 0; pos < LARGE.length; pos += 4096) {
                        out.write(LARGE, pos,
                            Math.min(4096, LARGE.length - pos));
                    }
                }
                return;

            case "/chunked":
                ex.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
                // In HttpServer, 0 enables chunked transfer
                // for HTTP/1.1; no fixed Content-Length is set.
                ex.sendResponseHeaders(200, 0);
                try (OutputStream out = ex.getResponseBody()) {
                    out.write("chunk-A\n".getBytes(StandardCharsets.UTF_8));
                    out.write("chunk-B\n".getBytes(StandardCharsets.UTF_8));
                }
                return;

            case "/broken":
                ex.getResponseHeaders().set(
                    "Content-Type", "application/octet-stream");
                ex.sendResponseHeaders(200, LARGE.length);
                // Intentionally end body after 100/65536 bytes.
                // An IOException may appear in server logs.
                try (OutputStream out = ex.getResponseBody()) {
                    out.write(LARGE, 0, 100);
                    out.flush();
                } catch (IOException e) {
                    System.out.println("Intentional incomplete response: "
                        + e.getClass().getSimpleName());
                }
                return;

            default:
                writeText(ex, 404, "Unknown path\n");
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8767), 0);
        server.createContext("/", ex -> {
            try {
                serve(ex);
            } catch (IOException e) {
                System.err.println("Request error: " + e.getMessage());
            } finally {
                ex.close();
            }
        });
        server.start();
        System.out.println("Ready: http://127.0.0.1:8767");
    }
}
```

Run in **terminal 1**:

```powershell
java --add-modules jdk.httpserver LabServer.java
```

Keep this terminal running. Expect `Ready: http://127.0.0.1:8767`. If the port is reported as in use, update `8767` in both files rather than changing only one side.

Test the server independently from **terminal 2**:

```powershell
curl.exe -i http://127.0.0.1:8767/text
curl.exe -i http://127.0.0.1:8767/missing
curl.exe -i http://127.0.0.1:8767/redirect
```

Compare `200`, `404`, and `302`, and read the redirect's `Location` header. Do not add `-L` to these commands: `-L` tells curl to follow redirects automatically, hiding the initial `302` status.

## 5. Writing the Java HTTP Client: Request, Status, Headers, Body

Create `LabClient.java`:

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.HexFormat;

public class LabClient {
    private static final URI BASE = URI.create("http://127.0.0.1:8767");

    // Reuse a single HttpClient across multiple requests.
    private static final HttpClient CLIENT = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_1_1)
        .build();

    private static HttpRequest get(String path) {
        return HttpRequest.newBuilder(BASE.resolve(path))
            .timeout(Duration.ofSeconds(10))
            .header("Accept", "*/*")
            .GET()
            .build();
    }

    private static void showHeaders(HttpResponse<?> response) {
        HttpRequest request = response.request();
        HttpHeaders headers = response.headers();
        System.out.println(request.method() + " " + request.uri());
        System.out.println("version=" + response.version());
        System.out.println("status=" + response.statusCode());
        System.out.println("content-type="
            + headers.firstValue("Content-Type").orElse("<absent>"));
        System.out.println("content-length="
            + headers.firstValue("Content-Length").orElse("<absent>"));
        System.out.println("location="
            + headers.firstValue("Location").orElse("<absent>"));
    }

    private static void text(String path) throws Exception {
        HttpResponse<String> response = CLIENT.send(
            get(path),
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        showHeaders(response);
        System.out.println("body=[" + response.body() + "]");
        System.out.println("chars=" + response.body().length());
    }

    private static void stream(String path) throws Exception {
        HttpResponse<InputStream> response = CLIENT.send(
            get(path), HttpResponse.BodyHandlers.ofInputStream());
        showHeaders(response);

        long expected = response.headers()
            .firstValueAsLong("Content-Length").orElse(-1L);
        long total = 0;
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        boolean reachedEof = false;

        // Response body stays open until fully read or closed.
        try (InputStream body = response.body()) {
            byte[] buffer = new byte[8192];
            int size;
            while ((size = body.read(buffer)) != -1) {
                digest.update(buffer, 0, size);
                total += size;
            }
            reachedEof = true;
        } catch (IOException e) {
            System.out.println("READ ERROR: "
                + e.getClass().getSimpleName() + ": " + e.getMessage());
        }

        System.out.println("bytes-received=" + total);
        System.out.println("reached-eof=" + reachedEof);
        System.out.println("expected-length="
            + (expected < 0 ? "<unknown>" : expected));
        System.out.println("length-match="
            + (reachedEof && expected >= 0 && expected == total));
        if (reachedEof) {
            System.out.println("sha256="
                + HexFormat.of().formatHex(digest.digest()));
        }
    }

    private static void closeEarly() throws Exception {
        HttpResponse<InputStream> response = CLIENT.send(
            get("/large"), HttpResponse.BodyHandlers.ofInputStream());
        showHeaders(response);

        try (InputStream body = response.body()) {
            byte[] first = body.readNBytes(32);
            System.out.println("read-first=" + first.length);
            // Do not read to EOF; exiting try calls close().
        }
        System.out.println("stream closed before EOF; download incomplete");
    }

    private static void discard() throws Exception {
        HttpResponse<Void> response = CLIENT.send(
            get("/large"), HttpResponse.BodyHandlers.discarding());
        showHeaders(response);
        System.out.println("body=" + response.body());
        System.out.println("received and discarded by handler");
    }

    private static void saveFile() throws Exception {
        Path path = Path.of("lab-copy.bin");
        HttpResponse<Path> response = CLIENT.send(
            get("/large"), HttpResponse.BodyHandlers.ofFile(path));
        showHeaders(response);
        if (response.statusCode() != 200) {
            System.out.println("Unexpected status; do not trust saved file");
            return;
        }
        System.out.println("saved=" + response.body().toAbsolutePath());
        System.out.println("file-bytes=" + Files.size(response.body()));
    }

    public static void main(String[] args) throws Exception {
        String task = args.length == 0 ? "help" : args[0];
        switch (task) {
            case "text": text("/text"); break;
            case "missing": text("/missing"); break;
            case "empty": text("/empty"); break;
            case "redirect": text("/redirect"); break;
            case "stream": stream("/large"); break;
            case "chunked": stream("/chunked"); break;
            case "early": closeEarly(); break;
            case "discard": discard(); break;
            case "file": saveFile(); break;
            case "broken": stream("/broken"); break;
            default:
                System.out.println(
                    "Usage: java LabClient.java "
                    + "[text|missing|empty|redirect|stream|chunked"
                    + "|early|discard|file|broken]");
        }
    }
}
```

**Run a scenario** from terminal 2 with:

```powershell
java LabClient.java text
```

You can compile both files separately with `javac` and run `java LabClient text` if preferred, using the same JDK. `LabServer` uses the JDK-bundled `jdk.httpserver` module (not a library downloaded from the Internet).

Here, one `HttpClient` is created and reused across requests per process. `HttpResponse` **is not an `InputStream`**: only when selecting `ofInputStream()` must `response.body()` be closed like a stream. The code intentionally uses `HttpClient.Redirect.NEVER` to inspect the `302` response directly.

## 6. Practice A — Reading Text, Error Statuses, and Empty Responses

Run in sequence:

```powershell
java LabClient.java text
java LabClient.java missing
java LabClient.java empty
java LabClient.java redirect
```

Expected log:

| Mode | URL Path | Status | Body | Notes |
| --- | --- | ---: | --- | --- |
| `text` | `/text` | `200` | `Chào từ Java HTTP!` and newline | `Content-Type: text/plain; charset=utf-8` |
| `missing` | `/missing` | `404` | `Resource not found` and newline | Java still reads the `404` body; app decides it is an error |
| `empty` | `/empty` | `204` | Empty string | No response body; `Content-Length` may be absent |
| `redirect` | `/redirect` | `302` | Empty | Has `Location: /text`; does not follow redirect |

**A1 — Request analysis:** `get(path)` sets method `GET` and request header `Accept: */*`; `request.uri()` shows the full URL. `showHeaders` prints the actual HTTP version, status, `Content-Type`, `Content-Length`, and `Location` received. Certain response headers like `Date` or framing headers are added automatically by the HTTP server; display details can vary by JDK.

**A2 — Checking length:** `response.body().length()` when `body` is a `String` counts Java *UTF-16 code units*, **not** HTTP bytes. With Vietnamese diacritics or emojis, UTF-16 code units and UTF-8 bytes can differ. When checking `Content-Length`, compare **received bytes**, not character count.

**A3 — Question:** Should you call `response.body()` and assume the status is always `200`? **No.** `HttpClient` still returns an `HttpResponse<String>` for `404`. Always check status before treating the body as success data; `4xx`/`5xx` bodies are commonly error messages.

## 7. Practice B — Reading a Large File via InputStream and Closing After EOF

Run:

```powershell
java LabClient.java stream
```

Expect key lines:

```text
GET http://127.0.0.1:8767/large
version=HTTP_1_1
status=200
content-type=application/octet-stream
content-length=65536
bytes-received=65536
reached-eof=true
expected-length=65536
length-match=true
sha256=<64 hexadecimal characters>
```

The code does not buffer 65,536 bytes into a `String` or full-response array. Instead, it reuses an **8 KiB** buffer and updates SHA-256 incrementally. Note:

- A single `read(buffer)` call can return **fewer** bytes than the buffer size even while more data remains. Never assume each call fills all 8192 bytes.
- `read(...)` returns `-1` when the stream hits EOF; use `-1` only to conclude the **stream** finished reading, then cross-check metadata and checksums as needed.
- `try (InputStream body = response.body())` ensures `close()` runs whether reading finishes normally or throws an exception.
- `Content-Length` is the response body length in the current framing context, **not** a counter of how many bytes your code processed. It can be absent, such as when the server uses HTTP/1.1 chunked encoding.
- You can compare against a trusted reference hash to verify content. Printing the computed SHA-256 alone does not prove the file is right without an independent expected value.

**Experiment:** in `stream`, change `new byte[8192]` to `new byte[13]`, run again, and check total bytes and SHA-256. The result remains identical because the algorithm does not depend on individual read chunk sizes.

### Body Stream Lifecycle Diagram

```mermaid
sequenceDiagram
    participant App as Java App
    participant Client as HttpClient
    participant Server as LabServer
    App->>Client: send(GET /large, ofInputStream)
    Client->>Server: GET /large
    Server-->>Client: HTTP/1.1 200 + headers
    Client-->>App: HttpResponse<InputStream>
    loop Until read returns -1
        Server-->>Client: Next body bytes
        App->>Client: body.read(buffer)
        Client-->>App: n bytes
    end
    App->>Client: body.close() from try-with-resources
    Note over App: Verify bytes and checksum
```

When `send` returns with `ofInputStream`, there is no guarantee the full body has already arrived at the application. Therefore **never** mark a file complete right after receiving `HttpResponse`.

## 8. Practice C — Closing Early and Explicitly Discarding the Body

### C1. Read 32 Bytes and Close

```powershell
java LabClient.java early
```

Expect:

```text
status=200
content-length=65536
read-first=32
stream closed before EOF; download incomplete
```

The body closed before EOF, so **never** conclude the download succeeded just from `status=200`. `close()` releases resources; depending on implementation, timing, and unread bytes remaining, the underlying connection may be torn down instead of reused. Do not guess TCP connection counts from one run: the client may buffer ahead and reuse connections when eligible.

**Never** leave an unfinished stream open indefinitely just because your code read the prefix it wanted. Early `return`, `throw`, timeouts, and parse errors must all flow through `close()`.

### C2. Body Unneeded: Let the Handler Consume and Discard

```powershell
java LabClient.java discard
```

Expect:

```text
status=200
content-length=65536
body=null
received and discarded by handler
```

`BodyHandlers.discarding()` consumes and discards the body, letting the app read status/headers without managing a stream. It is useful when the body is unneeded **and downloading the full response is acceptable**. It does **not** mean headers-only or saving all bandwidth. To abort early and save bandwidth, cancel/close appropriately and accept potentially losing connection reuse.

### C3. Choosing the Right Approach

| Scenario | Appropriate Choice |
| --- | --- |
| Small, bounded JSON | `ofString` and check status/Content-Type before parsing |
| Large file needing chunked reading and digest | `ofInputStream` + `try-with-resources` |
| Want status/headers only, small body | `discarding` |
| Want to save body directly to a file | `ofFile`, check result, and handle partial files on error |
| Read only prefix and discard rest | Close stream properly; never treat download as complete |
| Need to resume an incomplete file | Handle `Range`, `Content-Range`, `ETag`/`If-Range`; never append based only on byte count |

## 9. Practice D — Saving the Body to a File via Handler

Run:

```powershell
java LabClient.java file
```

Expect `status=200` and `file-bytes=65536`; `lab-copy.bin` appears in the lab folder. `BodyHandlers.ofFile(path)` manages writing the body to the chosen path and returns that `Path`; here the application **does not** obtain a response stream to close itself.

Verify the written bytes:

```powershell
Get-Item .\lab-copy.bin | Select-Object Name, Length
Get-FileHash .\lab-copy.bin -Algorithm SHA256
```

Compare the digest in `Get-FileHash` with the `sha256=...` line from Practice B; both SHA-256 hashes over the same byte sequence must match, ignoring hex letter case.

**Caution when scaling up:** `ofFile` can create or write to the file before the application checks the status; if the server returns `404` or the stream errors, never blindly trust the target file as valid. For important files, write to a **temp file**, check status/bytes/checksum, and then rename to the final path. On write failure, clean up the temp file per app policy. When the body handler returns is no substitute for verifying business integrity.

## 10. Practice E — Body with Transfer-Encoding: chunked

Run:

```powershell
curl.exe -i http://127.0.0.1:8767/chunked
java LabClient.java chunked
```

You will see the server return `200`, `Content-Type: text/plain; charset=utf-8`, and typically `Transfer-Encoding: chunked` under HTTP/1.1. In Java output:

```text
status=200
content-length=<absent>
bytes-received=16
reached-eof=true
expected-length=<unknown>
length-match=false
sha256=<64 hexadecimal characters>
```

The body is decoded out of **chunked transfer coding** before the application reads it: logical content is `chunk-A\nchunk-B\n`, totaling **16 ASCII bytes**. Chunk size markers, framing CRLFs, and the terminating chunk are not data returned by `InputStream`.

Here `length-match=false` merely means **there was no `Content-Length` to compare against**, not that the response failed. `reached-eof=true` shows the body was read to EOF. When verifying, compare received bytes against application-format expectations or trusted checksums rather than assuming every HTTP response provides `Content-Length`.

**Additional distinction:** HTTP/2 and HTTP/3 do not use `Transfer-Encoding: chunked` for message framing like HTTP/1.1. Nevertheless, Java applications still read `InputStream` to EOF and manage body lifecycles identically. `Content-Encoding: gzip` is *content coding*, completely separate from `Transfer-Encoding`; when content is compressed, verify byte counts against the right representation and your HTTP client's decompression behavior.

## 11. Practice F — Status 200 with a Truncated Body

Run:

```powershell
java LabClient.java broken
```

The `/broken` endpoint declares `Content-Length: 65536` yet intentionally writes only **100 bytes** before closing the stream. You may observe:

```text
GET http://127.0.0.1:8767/broken
status=200
content-length=65536
READ ERROR: IOException: ...
bytes-received=<bytes processed>
reached-eof=false
expected-length=65536
length-match=false
```

The exact exception message and bytes delivered before failure vary by JDK, OS, and buffering. What matters is that **the client must treat this response as incomplete**. Some environments may throw `IOException` directly from `CLIENT.send(...)` before `stream(...)` even prints the status; that too is a transport error, not a successful download.

With `ofInputStream`, getting `HttpResponse<InputStream>` and `statusCode() == 200` only means response headers arrived. Errors can still happen during `read(...)`. With `ofString` or `ofFile`, the handler consumes the body inside `send`, so body failures appear as `IOException` thrown by `send(...)` itself.

**Self-test requirement:** if `/broken` occurred inside a file-downloader client, what must you do to avoid publishing a corrupted file? Keep writes in a temp path, do not mark complete, record the insufficient byte count, check validator/offset if retrying, and promote to the final file only after integrity verification.

### IOException and InterruptedException Are Different Interruptions

The lab uses `main throws Exception` for brevity. In real application code, distinguish them:

```java
try {
    HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
    // Check response.statusCode() and process body.
} catch (InterruptedException e) {
    Thread.currentThread().interrupt(); // Preserve interrupt flag
    // Cancel or stop the workflow per design.
} catch (IOException e) {
    // Timeout, connection drop, incomplete body, or other I/O error.
    // Do not treat as a successful response.
}
```

This is an **exception-handling template**, not a snippet to paste blindly into the existing file: `client` and `request` stand for an already built `HttpClient` and `HttpRequest`. Adding timeouts and retries must account for method, idempotency, attempt limits, backoff, and business rules; never loop infinitely on `IOException`.

## 12. Practice Log Table

Record your actual observed values in a copy of this table. The values below are **fixture expectations**, not guarantees across all HTTP servers or JDKs.

| Command `java LabClient.java ...` | Status | Content-Length | Handling | Conclusion |
| --- | ---: | --- | --- | --- |
| `text` | `200` | Present | `ofString` | Has text; full body read |
| `missing` | `404` | Present | `ofString` | Has error body; unsuccessful status |
| `empty` | `204` | Usually absent | `ofString` | Semantically empty body |
| `redirect` | `302` | Usually absent | `ofString` | Check `Location`; auto-redirect off |
| `stream` | `200` | `65536` | `ofInputStream`, read EOF, close | All 65,536 bytes received |
| `early` | `200` | `65536` | Read 32 bytes, closed early | Body incomplete |
| `discard` | `200` | `65536` | `discarding` | Body consumed and discarded |
| `file` | `200` | `65536` | `ofFile` | 65,536-byte file; needs verification |
| `chunked` | `200` | Absent | `ofInputStream`, read EOF, close | 16 bytes of logical content |
| `broken` | Header `200` may arrive | `65536` declared | Stream errors mid-body | Insufficient bytes; do not publish result |

To inspect raw HTTP, you can run:

```powershell
curl.exe -v http://127.0.0.1:8767/large -o NUL
curl.exe -v http://127.0.0.1:8767/chunked -o NUL
```

Both commands above are **PowerShell/Windows** examples; `NUL` discards output to the null device. On Linux/macOS use `-o /dev/null`. `curl.exe -v` prints connection info, request, and response headers; framing/connection details can differ from the Java client since each tool manages connections independently.

## 13. Decision Rules When Writing Java HTTP Clients

### 13.1. Start from Response Semantics

Never pick a handler solely from the method. The same `GET` can return `200` with a huge image, empty `204`, `302` redirect, or `404` with JSON. When bodies are small and bounded, `ofString` or `ofByteArray` is convenient. For large payloads, streaming or writing to disk avoids holding the whole body in RAM.

### 13.2. Avoid Common False Assumptions

| False Assumption | Accurate Understanding |
| --- | --- |
| "`send()` returning means the whole body was read" | True only per the handler's contract; with `ofInputStream`, the app must still read or close the body |
| "`statusCode() == 200` means download succeeded" | The body may still be truncated or fail checksum |
| "`InputStream.available() == remaining bytes`" | `available()` only estimates bytes readable without blocking, not body length |
| "`read(buffer)` always fills the buffer" | Can return fewer bytes; loop until EOF |
| "`Content-Length` is always present" | Can be absent with chunked transfer or inapplicable |
| "`close()` confirms full download" | Closing frees resources; it may abort remaining unread bytes |
| "`discarding()` uses zero bandwidth" | The handler still consumes data and then discards it |
| "`404` in `HttpClient` throws automatically" | `send` normally returns a response with status `404` if body handling succeeds |
| "Next request definitely reuses TCP" | Pooling/reuse depends on client, server, body draining, connection state, and version |
| "HTTP/2 always uses the same framing as HTTP/1.1" | HTTP/2/3 use different framing, while status/header/body preserve HTTP semantics |

### 13.3. Connecting to Other HTTP Topics in the Module

- **Redirects:** `HttpClient.Redirect.NEVER` preserves `302` so your app can inspect `Location`. When enabling `NORMAL` or `ALWAYS`, check final URL, permissions, method-switching rules per redirect code, and risks of sending sensitive data to the wrong origin. Never blindly forward tokens to untrusted `Location`s.
- **Cache:** The lab's `Cache-Control: no-store` tells caches not to store responses; `ETag`, `Last-Modified`, and `If-None-Match` can produce a bodyless `304 Not Modified`. `304` is not "downloading an empty body" to overwrite cached content.
- **Content negotiation:** `Accept` and `Accept-Language` can change the selected representation. Comparing digests/lengths across two requests only makes sense for the same representation and encoding. `Vary` helps caches distinguish relevant variants.
- **Content coding:** `Content-Encoding` describes representation encoding (e.g., gzip). When inspecting bytes or `Content-Length`, clarify whether data is encoded or already decoded; never assume every `BodyHandler` auto-decompresses every content coding.
- **Statuses and errors:** `401/403`, `404`, `429`, and `5xx` are HTTP statuses that can carry bodies; DNS/TLS/timeout/connection drops are transport or client failures. Log the exact category before retrying.
- **Versions and connections:** The lab pins `HTTP_1_1` to expose `Content-Length` and chunked transfer; HTTP/2 uses streams over a connection and HTTP/3 uses QUIC. An incomplete body read can affect stream reuse/cancellation, yet the application stays responsible for closing and rejecting incomplete bodies.
- **Security:** Enforce size limits when reading untrusted responses, validate URLs and schemes, never log tokens/cookies, govern redirects strictly, and use HTTPS in real applications.

## 14. Extended Exercises and Self-Check Answers

**Exercise 1.** An API returns `404`, `Content-Type: application/json`, and body `{"error":"not_found"}`. Does `HttpClient.send` automatically throw `IOException` on `404`?

**Answer:** No. For a valid HTTP response, `send` returns an `HttpResponse` carrying status `404` and the body per the handler; the application checks `statusCode()` and handles the business error.

**Exercise 2.** You receive an `HttpResponse<InputStream>` with `200` and `Content-Length: 1000000`. You call `body.readNBytes(200)` and `return` without closing. What goes wrong?

**Answer:** The body is unconsumed; failing to close holds resources and can hurt connection reuse. Use `try-with-resources` or guarantee closing in `finally`.

**Exercise 3.** Changing the buffer from 8192 to 13 increases the number of `read` calls, yet the digest and total byte count stay identical. What does that prove?

**Answer:** Streaming logic does not rely on one `read` call matching one HTTP chunk or fixed byte size; logical content accumulates accurately across reads.

**Exercise 4.** `/chunked` lacks `Content-Length` and the program prints `length-match=false`. Did the server send an incomplete body?

**Answer:** No. There was simply no length header to compare against; `reached-eof=true` and verifying expected content are the relevant checks.

**Exercise 5.** `/broken` returns status `200` first, then `IOException` happens inside `body.read(...)`. Did the file download succeed?

**Answer:** No. Success headers do not confirm the whole body succeeded. The file must be treated as incomplete; the app may retry safely or report an error.

**Exercise 6.** Does `BodyHandlers.discarding()` mean the server does not need to transmit the body?

**Answer:** No. The client consumes and discards the body; it can still consume bandwidth, though it properly completes the response lifecycle.

**Exercise 7.** Why shouldn't `HttpResponse.body()` automatically be wrapped in `try-with-resources` everywhere?

**Answer:** Body type depends on the handler: `String`, `byte[]`, `Path`, and `Void` are not closable streams. Only with `ofInputStream` is the body an `InputStream` that should be closed when finished.

**Exercise 8.** When `Content-Length` is absent, when should the `InputStream` read loop stop?

**Answer:** Read until `read(...)` returns `-1` (EOF), or handle errors/cancellation per design; also verify the result against expected application-format lengths or checksums if available.

## 15. Completion Criteria and Environment Cleanup

Verify all of the following yourself:

- You ran the server and observed at least one `GET` request in the terminal log.
- You read status, headers, and text body across `200`/`404`/`302`, and confirmed `204` has no body.
- You read `/large` in a loop to EOF, collecting all **65,536 bytes**, and matched its SHA-256 against the file saved by `ofFile`.
- You read only 32 bytes and closed early, explaining why the body cannot be considered complete.
- You recognized `/chunked` had no `Content-Length` while still reading 16 bytes of logical content.
- You observed or explained `IOException` when `/broken` truncated the body, without treating `200` as full success.

To finish the lab, press `Ctrl+C` in the terminal running `LabServer`. If you do not need the output artifact, delete `lab-copy.bin` inside your lab folder. No external services or machine settings outside the lab need changing.
