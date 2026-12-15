# Java 11 — Custom BodyHandler by Status and Headers

**Topic:** Java 11 → HTTP Response. This lesson explains how to use `HttpResponse.BodyHandler<T>` to decide **how to receive and process a response body** based on HTTP status and headers *before downloading the content*, and then create the appropriate `HttpResponse.BodySubscriber<T>`. The focus is on designing clean data flows, classifying errors, controlling RAM/resources, and writing reliable local HTTP tests. Only standard JDK 11 APIs and practices that remain valid today are used; no old incubator HTTP Client or newer Java syntax incompatible with Java 11 is included.

**Learning goal:** Learners distinguish `BodyHandler` from `BodySubscriber` and `BodyPublisher`, use `ResponseInfo.statusCode()` / `headers()` / `version()`, branch across text, binary, no-content, and HTTP-error cases, return a unified result type, avoid dangerous body reads, understand when streaming is needed, and test those choices.

## 1. Why do you need a custom BodyHandler?

The simplest way to call the Java 11 HTTP Client is:

~~~java
HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
~~~

This is an **illustrative snippet**: `client` is an `HttpClient`, `request` is an `HttpRequest`, and you must import `java.net.http.HttpResponse`, `java.nio.charset.StandardCharsets`, and handle `IOException` / `InterruptedException`.

`BodyHandlers.ofString(UTF_8)` **always attempts to read the body as a String**, whether the server returns `200 text/plain`, `404 application/json`, or `200 application/octet-stream`. This can be unsuitable when an endpoint has multiple response types: downloading a file on success yet returning JSON on error; receiving text on success yet binary for an image; or not wanting to store unexpected response payloads.

**Real-world scenarios:**

- For `2xx` and `Content-Type: text/plain`, decode as text.
- For `2xx` and `Content-Type: application/octet-stream`, receive bytes or save to a file without converting through `String`.
- For `4xx/5xx`, read a small error message to classify the failure without routing error bodies into the success data branch.
- For `204 No Content`, return a "no content" state without attempting to parse JSON or bytes.
- For a MIME type outside an allowlist, **safely discard the body** instead of downloading large content or misdecoding it.
- For very large file downloads, write to disk only when status and headers are valid; avoid `ofByteArray()` because it accumulates all bytes in RAM.

`BodyHandler` lets you choose the **body-handling strategy early**. It does not replace validation, authorization, JSON parsing, retry policies, or business-layer HTTP error classification.

## 2. Java 11 lifecycle: headers first, body second

Processing flow:

~~~text
HttpRequest → HttpClient.send()/sendAsync()
                        |
                 Receive status + headers
                        |
          Call BodyHandler.apply(ResponseInfo)
                        |
                 Select BodySubscriber<T>
               /          |           \
           ofString     ofByteArray   replacing/stream
               \          |           /
                  Receive body bytes
                        |
                BodySubscriber completes
                        |
                   HttpResponse<T>
         statusCode(), headers(), version(), body()
~~~

**What comes first?** Java 11 invokes `BodyHandler.apply(info)` once status and headers are available, **before body bytes are delivered for processing**. Inside `apply`, you can inspect metadata, pick a subscriber, and return immediately. The Java HTTP Client uses the subscriber to consume content via the `Flow` protocol.

Role breakdown:

| Component | Which side? | Function |
| --- | --- | --- |
| `HttpRequest.BodyPublisher` | **Request** | Emits request body bytes sent **to the server**. |
| `HttpResponse.BodyHandler<T>` | **Response** | Selects how to process the response from **status + headers**. |
| `HttpResponse.ResponseInfo` | **Early response metadata** | Provides `statusCode()`, `headers()`, and `version()` before body handling. |
| `HttpResponse.BodySubscriber<T>` | **Response** | Consumes bytes and produces a value of type `T` for `response.body()`. |
| `HttpResponse<T>` | **Result response** | Holds status, headers, URI, version, and result body; does not automatically assume "only 2xx is success". |

**This is not a "read a few bytes then decide" mechanism:** `ResponseInfo` does not contain body bytes yet. If you want to branch after inspecting initial bytes, design a streaming subscriber/decoder with buffering and state rather than expecting `BodyHandler` to inspect the body before it arrives.

## 3. API signature and three sources of information

Java 11 defines `BodyHandler<T>` as a functional interface:

~~~java
@FunctionalInterface
public interface BodyHandler<T> {
    HttpResponse.BodySubscriber<T> apply(
        HttpResponse.ResponseInfo responseInfo);
}
~~~

This is a **simplified signature for explanation**, not code to declare in your project. It can be implemented with a lambda:

~~~java
HttpResponse.BodyHandler<String> handler = info -> {
    if (info.statusCode() == 204) {
        return HttpResponse.BodySubscribers.replacing("");
    }
    return HttpResponse.BodySubscribers.ofString(
        StandardCharsets.UTF_8);
};
~~~

This is an **illustrative snippet**, requiring imports for `HttpResponse` and `StandardCharsets`. Both branches return `BodySubscriber<String>`, so the generic `BodyHandler<String>` is valid. `replacing("")` discards any body bytes (if present) and returns the replacement value; it does not mean "abort the HTTP request before fetching headers" or guarantee zero network traffic reaches the machine.

Information available in `ResponseInfo`:

| Method | Type | Meaning |
| --- | --- | --- |
| `info.statusCode()` | `int` | HTTP response code, e.g., 200, 204, 404, 503. |
| `info.headers()` | `HttpHeaders` | Response headers; provides `firstValue`, `allValues`, `map`. |
| `info.version()` | `HttpClient.Version` | Actual `HTTP_1_1` or `HTTP_2` of the response. |

The same data can still be read from `HttpResponse` afterward; the difference with `BodyHandler` is **making an early decision** so not every response is downloaded the same way.

### 3.1. Case-insensitive header reading

~~~java
String contentType = info.headers()
    .firstValue("Content-Type")
    .orElse("");
~~~

`HttpHeaders.firstValue(name)` is case-insensitive for header names. It returns `Optional<String>` because a header may be absent. If the server sends multiple values, `firstValue` returns only the **first value**. Applications with strict security policies may need to detect conflicting duplicate headers rather than silently taking the first one.

**Do not use `headerValue.equals("application/json")` and ignore parameters:** real headers may look like `application/json; charset=utf-8`. To route by *media type*, take the substring before `;`, trim, and compare case-insensitively in the media-type context:

~~~java
String mime = contentType.split(";", 2)[0]
    .trim().toLowerCase(Locale.ROOT);
~~~

This is only a **simple approach for a fixed MIME allowlist and well-formed headers**; if full parameter parsing (quoted strings, multiple values, charset, boundary) is required, use an appropriate parser and validate semantics. Header data arriving from servers or intermediaries is **not automatically trustworthy**.

## 4. HTTP status is not a Java exception

Common statuses:

| HTTP status | Can a body appear? | Typical strategy |
| --- | --- | --- |
| `200 OK` | May have text, JSON, binary | Choose subscriber based on media type + contract. |
| `201 Created` | May include info on newly created resource | Check schema/contract; do not assume text automatically. |
| `202 Accepted` | May include job metadata | Classify as accepted, do not mistake for completed business action. |
| `204 No Content` | No body per HTTP semantics | Return a no-content state value; do not parse. |
| `206 Partial Content` | May be a ranged data segment | Assemble/write only after verifying `Content-Range`, expected range, and format. |
| `301/302/307/308` | Redirect, may carry a body | Follow redirect policy; do not mix redirect bodies with target data. |
| `400/422` | Usually contains validation details | Read small error payload per schema; do not treat as success. |
| `401/403` | Authentication/authorization | Handle access error; avoid logging credentials/sensitive bodies. |
| `404` | Not found | May read error message, or discard if unneeded. |
| `429/500/503` | May indicate transient failures | Inspect `Retry-After`/retry policy; never retry infinitely. |

`HttpClient.send(...)` **does not automatically throw `IOException` simply because the server returned `404` or `500`**. An error HTTP response is still a response with status and headers for the handler to select a subscriber. Java exceptions generally indicate connection, TLS, timeout, I/O, or body-processing errors.

`BodyHandler` should not silently turn `404` into `200`. You may **discard the body**, yet `response.statusCode()` still retains the real status. If using `BodySubscribers.replacing` to return a placeholder value, do not confuse that placeholder with successful data from the server.

## 5. BodySubscribers provided in Java 11

`HttpResponse.BodySubscribers` contains standard factory methods suitable for returning from a `BodyHandler` lambda.

| Factory | Return type | Effect and notes |
| --- | --- | --- |
| `BodySubscribers.ofString(charset)` | `BodySubscriber<String>` | Decodes response into `String`; choose charset per contract. |
| `BodySubscribers.ofByteArray()` | `BodySubscriber<byte[]>` | Buffers body in RAM; safe only with size limits. |
| `BodySubscribers.ofFile(path)` | `BodySubscriber<Path>` | Writes bytes to file; must control path, permissions, and when writing happens. |
| `BodySubscribers.discarding()` | `BodySubscriber<Void>` | Consumes and discards body without keeping content. |
| `BodySubscribers.replacing(value)` | `BodySubscriber<T>` | Discards body and returns replacement value of type `T`. |
| `BodySubscribers.mapping(downstream, mapper)` | `BodySubscriber<U>` | Transforms another subscriber's result to the desired domain type. |
| `BodySubscribers.ofInputStream()` | `BodySubscriber<InputStream>` | Allows reading body as a stream; caller must read/close per lifecycle. |
| `BodySubscribers.ofPublisher()` | `BodySubscriber<Flow.Publisher<List<ByteBuffer>>>` | Exposes body as publisher; requires subscribing and handling backpressure/cancel properly. |
| `BodySubscribers.fromSubscriber(...)` | Generic per subscriber/finisher | Integrates custom subscriber with Flow; use for special streaming requirements. |

**Very important rule about generics:** A `BodyHandler<T>` must return `BodySubscriber<T>` in **every branch**. You cannot simply write:

~~~java
HttpResponse.BodyHandler<Object> wrong = info -> {
    if (info.statusCode() == 200) {
        return HttpResponse.BodySubscribers.ofString(
            StandardCharsets.UTF_8);
    }
    return HttpResponse.BodySubscribers.ofByteArray();
};
~~~

This is an **intentionally invalid Java snippet**: `BodySubscriber<String>` and `BodySubscriber<byte[]>` are not `BodySubscriber<Object>` due to generic invariance. Do not copy this snippet into a program. The right approach is to **choose one unified result type** and wrap each subscriber's output using `BodySubscribers.mapping(...)`, or use a shared type such as `Path` or `String` per contract.

## 6. Designing a domain type for multiple body shapes

If an endpoint has multiple response kinds, create a type describing **how the body was interpreted** rather than forcing everything into a plain `String`. In Java 11, use a regular class:

~~~java
final class DecodedBody {
    final String kind;
    final String content;

    DecodedBody(String kind, String content) {
        this.kind = kind;
        this.content = content;
    }
}
~~~

This is an **illustrative type definition**. In real applications, prefer an enum over a string for `kind`, add validation, and separate data payloads from diagnostic info. Use `record` or sealed types only when targeting a matching JDK; **do not use `record` in source files that must compile for Java 11**.

Different handling branches can all return `BodySubscriber<DecodedBody>` via mapping:

~~~java
HttpResponse.BodySubscriber<DecodedBody> text =
    HttpResponse.BodySubscribers.mapping(
        HttpResponse.BodySubscribers.ofString(
            StandardCharsets.UTF_8),
        value -> new DecodedBody("TEXT", value));

HttpResponse.BodySubscriber<DecodedBody> binary =
    HttpResponse.BodySubscribers.mapping(
        HttpResponse.BodySubscribers.ofByteArray(),
        bytes -> new DecodedBody(
            "BINARY", java.util.Arrays.toString(bytes)));

HttpResponse.BodySubscriber<DecodedBody> ignored =
    HttpResponse.BodySubscribers.replacing(
        new DecodedBody("IGNORED", "-"));
~~~

This is an **illustrative snippet** assuming `DecodedBody` exists; import `HttpResponse` and `StandardCharsets`. Each branch returns the **same generic type**, so they can all be used inside one `BodyHandler<DecodedBody>`. Here `Arrays.toString(bytes)` is only for readable demonstration; real applications receiving binary should generally keep `byte[]` or write to a file rather than converting into `[1, 2, 3]` strings.

## 7. Complete Java 11 program: branching by status and Content-Type

The following example **runs offline** using the JDK's loopback HTTP server, creating 5 endpoints with different statuses/headers:

- `/text`: 200 + `text/plain` → decode UTF-8 into `String`.
- `/binary`: 200 + `application/octet-stream` → receive `byte[]` and format for inspection.
- `/error`: 404 + `text/plain` → preserve error message without labeling as success.
- `/empty`: 204 → read no content, return a fixed state.
- `/ignored`: 200 + `application/json` (not in the demo's allowlist) → discard without attempting to parse.

The primary goal is **deciding from status/headers before the body arrives**. This example chooses whole-body reads for two small payload types; for large data, see the streaming section.

Save the file as **`ConditionalBodyHandlerDemo.java`**:

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public final class ConditionalBodyHandlerDemo {
    private ConditionalBodyHandlerDemo() {
    }

    static final class DecodedBody {
        final String kind;
        final String content;

        DecodedBody(String kind, String content) {
            this.kind = kind;
            this.content = content;
        }
    }

    static HttpResponse.BodyHandler<DecodedBody> handler() {
        return info -> {
            int status = info.statusCode();
            String contentType = info.headers()
                .firstValue("Content-Type").orElse("");
            String mime = contentType.split(";", 2)[0]
                .trim().toLowerCase(Locale.ROOT);

            if (status == 204) {
                return HttpResponse.BodySubscribers.replacing(
                    new DecodedBody("NO_CONTENT", "-"));
            }
            if (status >= 400) {
                if ("text/plain".equals(mime)) {
                    return HttpResponse.BodySubscribers.mapping(
                        HttpResponse.BodySubscribers.ofString(
                            StandardCharsets.UTF_8),
                        s -> new DecodedBody("HTTP_ERROR", s));
                }
                return HttpResponse.BodySubscribers.replacing(
                    new DecodedBody("ERROR_IGNORED", "-"));
            }
            if (status >= 200 && status < 300) {
                if ("text/plain".equals(mime)) {
                    return HttpResponse.BodySubscribers.mapping(
                        HttpResponse.BodySubscribers.ofString(
                            StandardCharsets.UTF_8),
                        s -> new DecodedBody("TEXT", s));
                }
                if ("application/octet-stream".equals(mime)) {
                    return HttpResponse.BodySubscribers.mapping(
                        HttpResponse.BodySubscribers.ofByteArray(),
                        bytes -> new DecodedBody(
                            "BINARY", Arrays.toString(bytes)));
                }
            }
            return HttpResponse.BodySubscribers.replacing(
                new DecodedBody("IGNORED", "-"));
        };
    }

    private static void respond(HttpExchange exchange, int status,
            String contentType, byte[] body) throws IOException {
        try {
            exchange.getResponseHeaders().set(
                "Content-Type", contentType);
            exchange.sendResponseHeaders(status, body.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(body);
            }
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress(
                InetAddress.getByName("127.0.0.1"), 0), 0);

        server.createContext("/text", exchange -> respond(
            exchange, 200, "text/plain; charset=utf-8",
            "Xin chào".getBytes(StandardCharsets.UTF_8)));
        server.createContext("/binary", exchange -> respond(
            exchange, 200, "application/octet-stream",
            new byte[] {1, 2, 3}));
        server.createContext("/error", exchange -> respond(
            exchange, 404, "text/plain; charset=utf-8",
            "không tìm thấy".getBytes(StandardCharsets.UTF_8)));
        server.createContext("/ignored", exchange -> respond(
            exchange, 200, "application/json",
            "{\"ok\":true}".getBytes(StandardCharsets.UTF_8)));
        server.createContext("/empty", exchange -> {
            try {
                exchange.sendResponseHeaders(204, -1);
            } finally {
                exchange.close();
            }
        });

        server.start();
        try {
            HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
            String base = "http://127.0.0.1:" +
                server.getAddress().getPort();

            for (String path : List.of(
                    "/text", "/binary", "/error",
                    "/empty", "/ignored")) {
                HttpRequest request = HttpRequest.newBuilder(
                        URI.create(base + path))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

                HttpResponse<DecodedBody> response = client.send(
                    request, handler());

                System.out.println(
                    path.substring(1) +
                    " status=" + response.statusCode() +
                    " kind=" + response.body().kind +
                    " data=" + response.body().content);
            }
        } finally {
            server.stop(0);
        }
    }
}
~~~

Compile and run with JDK 11 using UTF-8 source encoding in an environment allowing loopback sockets:

~~~bash
javac -encoding UTF-8 --add-modules jdk.httpserver ConditionalBodyHandlerDemo.java
java --add-modules jdk.httpserver ConditionalBodyHandlerDemo
~~~

**Exact stdout under normal execution:**

~~~text
text status=200 kind=TEXT data=Xin chào
binary status=200 kind=BINARY data=[1, 2, 3]
error status=404 kind=HTTP_ERROR data=không tìm thấy
empty status=204 kind=NO_CONTENT data=-
ignored status=200 kind=IGNORED data=-
~~~

**Explaining the key points:**

1. `HttpServer` in module `jdk.httpserver` is a **local HTTP/1.1 test server**; it requires no Internet or external libraries. Port 0 lets the OS pick an available port; do not hard-code 8080.
2. `handler()` checks `statusCode()` **first**, then inspects `Content-Type`. If an HTTP error occurs, the body is not routed into the success branch just because the header is `text/plain`.
3. `mime` is normalized using `Locale.ROOT`, stripping parameters like `charset=utf-8` to compare the media type accurately. The example intentionally supports only UTF-8 for text.
4. `BodySubscribers.mapping(ofString(UTF_8), ...)` constructs `DecodedBody` only after the underlying subscriber reads and decodes the text.
5. `BodySubscribers.mapping(ofByteArray(), ...)` receives binary and formats it readably for verification; production code should not convert large binaries to `String` for logging.
6. `BodySubscribers.replacing(...)` **consumes and discards** content; the `/ignored` branch does not parse `application/json` just because status is 200.
7. `204` has no response body per HTTP contract, so the handler does not attempt to parse data.
8. `client.send(...)` returns a response even for `404`; status and content are separate pieces of data, and `404` must not be equated with a Java exception.
9. `Redirect.NEVER` prevents automatically following URLs so the demo does not unexpectedly receive a response from another endpoint.
10. `server.stop(0)` shuts down the server after the test; if the OS disallows opening loopback sockets, the demo may fail before printing all lines. That is an environment restriction, not an alternative stdout of successful execution.

**Demo limitations:** real applications must validate headers, bound body size, distinguish error schemas, protect sensitive data, and handle I/O errors. The demo uses `ofString`/`ofByteArray` because payloads are small. Do not use "if MIME doesn't match, guess JSON/CSV" on untrusted data.

## 8. Branching on headers other than Content-Type

Besides `Content-Type`, several headers affect handling, though **headers are only metadata** and do not guarantee the body matches the format.

### 8.1. `Content-Length`

~~~java
long limit = 1024L * 1024L; // Policy: 1 MiB.
long declared = info.headers()
    .firstValueAsLong("Content-Length")
    .orElse(-1L);
if (declared > limit) {
    return HttpResponse.BodySubscribers.replacing(
        new DecodedBody("TOO_LARGE_DECLARED", "-"));
}
~~~

This is an **illustrative snippet inside `BodyHandler<DecodedBody>`**, not a complete program; `DecodedBody` is already defined. `Content-Length` may be absent (chunked HTTP/1.1 or HTTP/2), rejected by parsers if invalid, or fail to reflect decompressed size. **This is only an early check**, not an absolute security boundary. You must enforce limits **when actually receiving bytes** in the subscriber or streaming layer, as well as **after decompression** when applicable.

With `firstValueAsLong`, if the header is present but cannot be parsed as a `long`, it can throw `NumberFormatException`. If there are multiple `Content-Length` values or negative/inconsistent values, apply strict HTTP policy rather than trusting the first value blindly.

### 8.2. `Content-Encoding`

`Content-Encoding: gzip` describes the encoding of the payload's **representation**. It is distinct from `Content-Type`: `application/json` can still be transmitted as gzip-compressed bytes. Do not look at `Content-Type` and immediately decode gzip-compressed bytes as UTF-8. The system needs a proper decompression step checking size/CRC/resource limits before parsing per media type. Do not assume every Java 11 HTTP Client setup decompresses every `Content-Encoding` automatically.

Do not blindly accept unsupported compression algorithms or responses with abnormal expansion ratios; set CPU, time, and byte limits to defend against **decompression bombs**.

### 8.3. `Content-Disposition` when downloading files

A `Content-Disposition: attachment; filename=...` header can be used for file downloads, yet **filename is server-supplied data**, not a trusted path. Avoid concatenating arbitrary filenames directly onto storage paths. Normalize, strip dangerous characters, restrict destination directories, and check symlinks, races, and write permissions.

Java 11 provides `BodyHandlers.ofFileDownload(directory, options...)` when you want the filename from the response, but the application must still enforce path safety per its trust model; do not let an external header decide where sensitive files are written.

### 8.4. `ETag`, `Last-Modified`, and status `304`

If a cache/conditional request returns `304 Not Modified`, there is no new body payload to parse. The client can use a validated, application-managed cached copy instead of interpreting `304` like `200`. `BodyHandler` can discard the body while caching logic and validator correctness live at a higher layer.

### 8.5. `Retry-After` on 429/503

`Retry-After` may be an integer number of seconds or an HTTP-date depending on format. It informs the **retry decision**, not a reason to read every body into RAM. Respect deadlines/backoff and idempotency; never retry indefinitely or resend side-effecting requests without deduplication.

## 9. Choosing streaming and file writing for large responses

Picking the right subscriber avoids buffering large files in memory:

~~~java
HttpResponse.BodyHandler<Path> downloadHandler =
    info -> {
        if (info.statusCode() == 200 &&
                info.headers().firstValue("Content-Type")
                    .orElse("").startsWith(
                        "application/octet-stream")) {
            return HttpResponse.BodySubscribers.ofFile(destination);
        }
        return HttpResponse.BodySubscribers.replacing(
            Path.of("not-downloaded"));
    };
~~~

This is an **illustrative snippet** with `destination` being a safe, application-determined `Path`. `startsWith` here is purely illustrative; in production, parse the media type and compare accurately to avoid prefix-matching unintended MIME types. `Path.of("not-downloaded")` is an **illustrative sentinel** with no real file created; do not treat it as a successful download output. Every branch returns `BodySubscriber<Path>`.

### 9.1. Do not write to a file when status/headers fail checks

When returning `BodySubscribers.ofFile`, writing begins once the subscriber is selected; **do not create the destination file first and check status afterward** if your goal is avoiding junk from error responses. For important downloads, write to a temporary path inside an allowed directory, verify checksum/size/schema, and then move to the final target per your overwrite/atomic-move policy.

If the connection drops mid-transfer, the file may be **partially written**. `BodyHandler` does not automatically provide transactional writes. Use `try/finally` and proper cleanup in the orchestration layer, and do not equate `HttpResponse<Path>` appearing with cryptographic integrity verification.

### 9.2. With `ofInputStream()`

~~~java
HttpResponse.BodyHandler<InputStream> streaming =
    info -> info.statusCode() == 200
        ? HttpResponse.BodySubscribers.ofInputStream()
        : HttpResponse.BodySubscribers.replacing(
            InputStream.nullInputStream());
~~~

This is an **illustrative snippet**, requiring imports `java.io.InputStream` and `HttpResponse`. `InputStream.nullInputStream()` was introduced in Java 11. With `ofInputStream()`, `HttpResponse` can return **before all body bytes arrive**; **the caller must read and close** `response.body()` via `try-with-resources`. Failing to read/close the stream can hold network resources and hinder connection reuse.

Reading from the stream:

~~~java
try (InputStream in = response.body()) {
    byte[] chunk = new byte[8192];
    int count;
    long total = 0;
    while ((count = in.read(chunk)) != -1) {
        total += count;
        if (total > MAX_ALLOWED_BYTES) {
            throw new IOException("Response too large");
        }
        consume(chunk, 0, count);
    }
}
~~~

This is an **illustrative snippet**, where `response` has type `HttpResponse<InputStream>` and `MAX_ALLOWED_BYTES` and `consume` are defined by the application. When input exceeds the cap, stop reading and close the stream; do not call `readAllBytes()` on untrusted payloads. When output requires atomicity, stage chunks in a temporary/transactional buffer instead of committing partial writes you cannot roll back.

### 9.3. `BodyHandlers.buffering` is not a size limit

Java 11 includes `BodyHandlers.buffering(handler, bufferSize)` to group data into buffers of a target size before forwarding to a downstream subscriber. It **does not** cap total response bytes. Do not pass `bufferSize=8192` and claim the download is capped at 8192 bytes; a downstream `ofByteArray()` can still accumulate a huge response.

## 10. Every branch must produce a consistent result type

Suitable designs include:

**Approach A — use a single domain type:** `BodyHandler<DecodedBody>`; every branch uses `mapping` or `replacing` to produce `DecodedBody`. This is what the demo uses.

**Approach B — every branch produces `String`:** success statuses read text, errors return error text or a placeholder label, and binary bodies are discarded. Reasonable if the output contract is always text; unsuitable when binary bytes must be preserved.

**Approach C — every branch returns `Path`:** for download endpoints, successful responses save a file while error statuses return a sentinel state. If a dummy `Path` sentinel is used, pair it with status checks so callers never mistake it for a downloaded file.

**Approach D — use only `BodyHandler<Void>`:** all response bodies are discarded or routed to an external sink. Works for endpoints needing only status, not suitable when the application must inspect error JSON or returned files.

When results genuinely have multiple data forms, prefer an explicit return type:

~~~java
final class ApiPayload {
    enum Kind { TEXT, BINARY, EMPTY, ERROR, REJECTED }

    final Kind kind;
    final String text;
    final byte[] bytes;

    private ApiPayload(Kind kind, String text, byte[] bytes) {
        this.kind = kind;
        this.text = text;
        this.bytes = bytes == null ? null : bytes.clone();
    }

    static ApiPayload text(String s) {
        return new ApiPayload(Kind.TEXT, s, null);
    }

    static ApiPayload bytes(byte[] data) {
        return new ApiPayload(Kind.BINARY, null, data);
    }

    static ApiPayload empty() {
        return new ApiPayload(Kind.EMPTY, null, null);
    }
}
~~~

This is an **illustrative class definition**, omitting constructors/factories for every `Kind`; in a real project, complete immutability, defensive accessors, and error handling. You can use `BodySubscribers.mapping(ofByteArray(), ApiPayload::bytes)` to retain bytes without turning them into strings. When returning arrays from getters, consider defensive copies so external code cannot mutate validated data.

The key idea is that **generic `T` of `BodyHandler` expresses the return contract**, not the raw byte format sent over the HTTP transport.

## 11. Charsets, JSON, and decoding issues

### 11.1. `ofString()` and `ofString(charset)`

`BodyHandlers.ofString()` can choose the charset from `Content-Type` per Java 11 rules; when the header omits a supported charset, the API falls back to UTF-8. `BodyHandlers.ofString(StandardCharsets.UTF_8)` or `BodySubscribers.ofString(UTF_8)` **explicitly** uses UTF-8 regardless of what charset the server declares.

For modern JSON APIs, define the codec/encoding per the **endpoint contract**, typically UTF-8. If the server sends mismatched encoding and you decode it anyway, corrupted text can result. A `BodyHandler` inspecting only the MIME name cannot repair broken encoding; validate against schema, byte encoding, and content.

### 11.2. Java SE 11 has no built-in JSON parser library

`application/json` does not mean you can call `new JSONObject(response.body())` in standard Java SE 11 without adding a dependency. For real JSON handling, use a maintained parser library (such as a Java 11-compatible Jackson version) and bound size, depth, and schema. `BodySubscribers.mapping(ofString(UTF_8), parser::parse)` works structurally, yet **it still buffers the entire body `String` before parsing**; only use it when size is bounded.

### 11.3. Do not guess content from a few bytes when headers are wrong

When `Content-Type` is missing or contradictory, the safe choice depending on the contract may be to **reject**, discard the body, or store it in a quarantine area. Sniffing initial bytes can introduce type-confusion risks; do not "just try reading as text to see if it works" on untrusted data.

## 12. Testing branching without relying on the Internet

The complete program in section 7 is already a loopback integration fixture. Tests must assert **both the status and the body kind**, because testing only text success does not prove error branches work.

Key test table:

| Scenario | Status/Headers | Expected result |
| --- | --- | --- |
| Text success | 200 + `text/plain; charset=utf-8` | `DecodedBody.kind=TEXT`, correct UTF-8 content. |
| Binary success | 200 + `application/octet-stream` | `kind=BINARY`, bytes not decoded as `String`. |
| Text error | 404 + `text/plain` | `kind=HTTP_ERROR`, HTTP status still 404. |
| No body | 204 | `kind=NO_CONTENT`, content not parsed. |
| MIME outside allowlist | 200 + `application/json` in demo | `kind=IGNORED`, JSON content not returned in body. |
| Missing header | 200 + no `Content-Type` | Clear policy; demo chooses `IGNORED`. |
| 5xx status | 503 + `text/plain` | `HTTP_ERROR` branch if reading error bodies is allowed. |
| Very large body | 200 + valid media type | RAM limits/streaming enforced, not trusting `Content-Length` alone. |
| Mid-stream disconnect | Headers arrive then body fails | Request handles I/O error/partial file without reporting success. |
| Redirect | 302 then 200 when policy follows | Final response branch per selected response; test policy explicitly. |

### 12.1. Unit testing subscriber selection with fake ResponseInfo

JDK 11 allows constructing `HttpHeaders.of(...)` to support tests. You can create a fake `ResponseInfo` to test *selection logic* without sockets:

~~~java
HttpResponse.ResponseInfo info = new HttpResponse.ResponseInfo() {
    public int statusCode() {
        return 204;
    }

    public java.net.http.HttpHeaders headers() {
        return java.net.http.HttpHeaders.of(
            java.util.Map.of(), (name, value) -> true);
    }

    public HttpClient.Version version() {
        return HttpClient.Version.HTTP_1_1;
    }
};

HttpResponse.BodySubscriber<ConditionalBodyHandlerDemo.DecodedBody> sub =
    ConditionalBodyHandlerDemo.handler().apply(info);
~~~

This is an **illustrative snippet**, requiring imports `HttpResponse` and `HttpClient`. You can assert `sub` is non-null; to verify the body object produced by the subscriber, drive the subscriber through a valid `Flow` subscription and await completion — **do not** simply call `getBody().toCompletableFuture().join()` before the subscriber is driven to completion, or the test will hang.

For complex logic, extract status/MIME classification into a **pure function** and unit test the returned enum, while integration tests verify that the real subscriber receives the body and returns the right type.

### 12.2. JUnit Jupiter 5.x example with an HTTP fixture

The following class requires a Java 11-compatible JUnit Jupiter version, the `jdk.httpserver` module, and a Maven/Gradle test runner. It tests the HTTP error branch of `ConditionalBodyHandlerDemo.handler()` against a local server. Save `ConditionalBodyHandlerDemoTest.java` in the same package as the demo:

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
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ConditionalBodyHandlerDemoTest {
    @Test
    void errorStatusUsesErrorSubscriber() throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress(
                InetAddress.getByName("127.0.0.1"), 0), 0);

        server.createContext("/missing", exchange -> {
            try {
                byte[] body = "not found".getBytes(
                    StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
                exchange.sendResponseHeaders(404, body.length);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();
        try {
            URI uri = URI.create("http://127.0.0.1:" +
                server.getAddress().getPort() + "/missing");
            HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(2))
                .build();
            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5)).GET().build();

            HttpResponse<ConditionalBodyHandlerDemo.DecodedBody> r =
                client.send(request,
                    ConditionalBodyHandlerDemo.handler());

            assertEquals(404, r.statusCode());
            assertEquals("HTTP_ERROR", r.body().kind);
            assertEquals("not found", r.body().content);
        } finally {
            server.stop(0);
        }
    }
}
~~~

Needs no Internet. **This is a complete test class when placed in a project declaring JUnit Jupiter**; it does not compile with plain JDK 11 if the dependency is missing. In Knowledge articles, do not assume tests already ran on CI; when implementing, run the build tool's test task and ensure fixtures release resources even when tests fail.

## 13. Backpressure, concurrency, and custom BodySubscribers

`BodySubscriber<T>` implements `Flow.Subscriber<List<ByteBuffer>>` and exposes `CompletionStage<T> getBody()`. Each `onNext` call may deliver multiple `ByteBuffer` instances; never assume each buffer corresponds one-to-one with an HTTP/1.1 chunk or HTTP/2 frame.

When choosing standard subscribers like `ofByteArray`, `ofString`, or `ofFile`, the JDK manages Flow compliance. When **writing your own** `BodySubscriber`:

1. Handle `onSubscribe`, retain the `Flow.Subscription`, and call `request(n)` based on demand; **do not emit or request data exceeding demand**.
2. Every `onNext(List<ByteBuffer>)` must read only `remaining()` bytes from each buffer, never treating `capacity()` as the valid byte count.
3. Honor `onError` and `onComplete`, completing `getBody()` with the appropriate state.
4. On cancellation, cancel the subscription and close/release resources; do not rely on callbacks running on one fixed thread.
5. Do not assume the body is finished before `HttpResponse` appears if the subscriber returns a stream or publisher, unlike whole-body buffering handlers.
6. Control size, time, and async behavior; heavy blocking CPU mapping or external I/O inside callbacks can hurt throughput.
7. Do not share mutable state across requests if a single `BodyHandler` object is reused across multiple sends.

**Prefer composing built-in `BodySubscribers` factories before writing a custom Flow subscriber.** A truly custom subscriber is useful for incremental streaming parsers, bounded accumulators, or backpressure-aware sinks, which carry more responsibility than branching on headers.

### 13.1. When does `BodySubscribers.mapping` run?

~~~java
HttpResponse.BodySubscriber<Integer> sizeSubscriber =
    HttpResponse.BodySubscribers.mapping(
        HttpResponse.BodySubscribers.ofByteArray(),
        bytes -> bytes.length);
~~~

This is an **illustrative snippet**. The body result is the byte count after the underlying subscriber has accumulated the **entire** body. It does not save RAM merely because the final return type is `Integer`. For large files where you want to count bytes, use a bounded streaming subscriber instead of `mapping(ofByteArray())`.

### 13.2. Do not block for long inside `BodyHandler.apply`

`apply(info)` should choose a subscriber quickly and return. Do not run DB queries, read large files, make nested HTTP calls, or wait on `CompletableFuture.join()` inside the handler lambda in a way that can stall HTTP Client threads. If external configuration is needed, prepare it beforehand in a service with thread-safe state and bounded waits.

## 14. Security and operational risks

**1. Headers are not unconditionally trustworthy.** `Content-Type` is sent by servers/proxies and may be wrong or intentionally misleading. Allow only expected MIME types, check magic bytes/schema/checksum when downloading sensitive files, and never execute received data.

**2. Do not rely solely on Content-Length.** When headers are missing/wrong or responses are compressed, limit **actual received bytes** and **decompressed bytes**. A small payload on the wire can expand to gigabytes after decompression.

**3. Never overwrite files unchecked.** Use paths inside an allowed directory, safe filenames, restricted permissions, temp files, verification, and moves per policy. Clean up partial files when network failures or mapping errors occur.

**4. Do not turn HTTP errors into successes.** `BodySubscribers.replacing("ok")` on a 500 yields body `"ok"` while HTTP status remains 500; if callers inspect only the body, they may misbehave. Propagate status/errors clearly or check `statusCode()` after `send`.

**5. Do not log raw response bodies.** Bodies may hold tokens, PII, HTML/scripts, or binary bytes. Log MIME type, status, request ID, safe byte count, and error category; bound metric label cardinality.

**6. Do not assume 2xx status equals valid payload.** Data can still fail JSON parsing, charset decoding, required fields, checksums, or schema versions. `BodyHandler` only chooses how to consume bytes; validation remains mandatory.

**7. Do not retry blindly.** A POST request may already have caused side effects before the client timed out; a mid-stream subscriber failure does not prove the server never received the request. Enforce idempotency/retry policies.

**8. Never use `ofInputStream()` and forget to close it.** Streaming bodies can keep connections and resources open if the client neither reads nor closes them; use `try-with-resources`.

**9. Do not rely on one HTTP version.** Java 11 client may use HTTP/1.1 or HTTP/2; `ResponseInfo.version()` tells the actual protocol. Status/body handling logic must work for both because frame/packet splits are not application data boundaries.

**10. Do not assume a JSON parser exists in Java SE.** Use a maintained library when truly parsing and validating JSON; pick a library version compatible with JDK 11 and keep patches up to date.

## 15. Error classification, timeouts, and async

HTTP error responses and connection errors are two separate groups:

~~~java
try {
    HttpResponse<DecodedBody> response =
        client.send(request, handler());

    if (response.statusCode() >= 400) {
        handleHttpFailure(response.statusCode(), response.body());
    } else {
        handleSuccess(response.body());
    }
} catch (java.net.http.HttpConnectTimeoutException e) {
    reportConnectionTimeout(e);
} catch (java.net.http.HttpTimeoutException e) {
    reportRequestTimeout(e);
} catch (IOException e) {
    reportIoFailure(e);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    reportInterrupted(e);
}
~~~

This is an **illustrative snippet** using `DecodedBody`/`handler` as in the demo; `client`/`request` and `handle...`/`report...` methods are defined by the application. `HttpConnectTimeoutException` is a subclass of `HttpTimeoutException`, so catch the more specific type first. If `BodySubscriber` fails during decoding, file writing, or mapping, the `CompletableFuture` or `send` call can terminate with an error; do not invent an HTTP status when **no complete `HttpResponse` exists**.

With `sendAsync`:

~~~java
CompletableFuture<HttpResponse<DecodedBody>> future =
    client.sendAsync(request, handler());

future.thenAccept(response -> {
    System.out.println("HTTP " + response.statusCode() +
        ", kind=" + response.body().kind);
}).exceptionally(error -> {
    reportAsyncFailure(error);
    return null;
});
~~~

This is an **illustrative snippet**, requiring `import java.util.concurrent.CompletableFuture` and defining `reportAsyncFailure`. Async does not change `BodyHandler` semantics: selection still depends on status/headers; only how completion and exceptions are received changes. Business workflows must retain/await the future at an appropriate lifecycle point, handle cancellation/timeouts, and never let tasks fail silently.

### 15.1. Redirects and multiple responses

If `HttpClient.Redirect.NORMAL`/`ALWAYS` is enabled, the client may receive intermediate responses before the final response. `HttpResponse.previousResponse()` exposes the prior chain, yet intermediate bodies in previous-response objects are not payloads for the application to parse like the final response. When enforcing status/header policies, decide whether you want to inspect **the final response or each hop**. Do not assume a redirect to another host preserves the same `Content-Type` or authorization rules.

## 16. Common mistakes and fixes

| Incorrect approach | Consequence | Fix |
| --- | --- | --- |
| `BodyHandlers.ofString()` for every response | Binary gets decoded as text; large payloads eat RAM. | Choose subscriber by status and MIME. |
| Checking status only **after** `ofFile` | Error responses can be written to the target file. | Use a custom `BodyHandler` checking status before picking `ofFile`. |
| Calling `info.body()` inside `apply` | `ResponseInfo` **has no `body()`**. | Use `info.statusCode()`/`headers()`; body arrives later via subscriber. |
| Returning `BodySubscriber<String>` and `BodySubscriber<byte[]>` from `BodyHandler<Object>` | Generic invariance compile error. | Use `mapping` so every branch returns the same `T`. |
| Using `BodySubscribers.replacing` and thinking it stopped network bytes | Subscriber discards body, though protocol may still receive/consume bytes. | Understand discard properly; enforce limits at multiple layers if needed. |
| Trusting `Content-Length` without checking actual received bytes | Risk of OOM or exceeding payload limits. | Bounded streaming and post-decompression checks. |
| Using `startsWith("application/json")` carelessly | Can accept unwanted MIME types sharing that prefix. | Parse media type and compare accurately. |
| Using `ofString(UTF_8)` on gzipped data | Garbled characters / broken decoding. | Inspect `Content-Encoding` and decompress properly. |
| Writing files from `Content-Disposition` without validating filename | Path traversal / dangerous overwrites. | Restrict directory, sanitize filename, verify and atomic move. |
| Assuming `200 OK` means valid JSON | Schema/charset/format can still be wrong. | Validate after subscriber receives body. |
| Using `BodyHandlers.buffering(..., 8192)` as an 8 KiB limit | That is an intermediate buffer size, not a total download cap. | Use a bounded subscriber/stream. |
| Forgetting to close `InputStream` `response.body()` | Resource leaks / connections cannot be reused properly. | `try-with-resources`. |
| Unbounded parsing of server error text | Error responses can also be huge. | Cap error sizes, stream, or discard body. |
| Catching all exceptions and returning a fake 200 response | Masks network/TLS/I/O failures. | Separate real HTTP statuses from exceptions. |
| Sharing mutable handler state across multiple requests | Races, cross-request data corruption. | Stateless handler or synchronized per-request state. |
| Using record/sealed/virtual-thread APIs in Java 11 code | Fails to compile with target 11. | Use Java 11 classes and standard APIs available since JDK 11. |

## 17. Practice exercises with verification criteria

**Exercise 1 — Trace the path:** Determine the invocation order of `HttpClient.send`, `BodyHandler.apply`, `BodySubscriber.onNext`, `getBody`, and `HttpResponse.body`. Explain why you cannot rely on body bytes in `ResponseInfo`.

**Exercise 2 — MIME branching:** Add `text/csv; charset=utf-8` to the demo; choose a text subscriber and write a test with accented Vietnamese input, only when the endpoint truly guarantees UTF-8 CSV.

**Exercise 3 — Status 503:** Have `/error` return 503 and text "service unavailable". Predict `kind`, status, and stdout. Expected outcome: still `HTTP_ERROR`, status 503; no `IOException` thrown just for that status.

**Exercise 4 — Binary:** Replace `{1,2,3}` with `{0, (byte)255, 10}`. Predict `Arrays.toString` displaying signed bytes `[0, -1, 10]`; explain why binary should not be converted to UTF-8 `String` for file handling.

**Exercise 5 — Missing Content-Type:** Create a 200 endpoint that omits the `Content-Type` header; the demo will return `IGNORED`. If a product requires missing MIME to be treated as an error, propose a `DecodedBody` design with an explicit `UNSUPPORTED_MEDIA` branch.

**Exercise 6 — 1 MiB cap:** Read `Content-Length` to immediately reject bodies whose header exceeds the limit, then implement an **actual received-byte limit** with a controlled subscriber/stream. Prove that a missing or wrong header cannot bypass the limit.

**Exercise 7 — File download:** Select `BodySubscribers.ofFile(tempPath)` only for 200 responses with the right media type. After downloading, verify the file and move it to the destination directory. Write a test where 404 creates no destination file and a mid-stream disconnect leaves no unintended partial files behind.

**Exercise 8 — Generics:** Why cannot `BodyHandler<Object>` directly return `BodySubscriber<String>`? Prove with a compile error, then use `BodySubscribers.mapping` to produce a consistent `ApiPayload` type.

**Exercise 9 — Concurrency:** Two concurrent requests share one handler holding a shared mutable `StringBuilder`. Describe the race and refactor to an immutable/per-response design. Write a parallel test verifying no data mixing occurs.

**Exercise 10 — Real JSON:** Pick a maintained JSON parser library, configure the dependency for Java 11, enforce JSON depth/size limits, implement the `application/json` branch only for valid statuses, and test schema errors.

**Exercise 11 — Redirects:** Server A returns 302 to B with `application/octet-stream`. If the app must only download from domain A, what policy is needed before following redirects? Why does checking MIME in the handler on the final response not solve all SSRF/redirect security issues?

**Exercise 12 — Async:** Run the same demo with `sendAsync`, verify logical output per request (without assuming completion order across parallel requests), and distinguish future failures from valid HTTP 404s.

## 18. Design checklist for production projects

Before deploying a custom `BodyHandler`:

1. **Response contract:** which statuses can the endpoint return, and what body format is allowed for each status?
2. **Early policy:** given the available status and headers, which subscriber is selected, and should out-of-allowlist payloads be discarded?
3. **Return type:** do all branches produce the same `BodySubscriber<T>` and an unambiguous domain result?
4. **Header parsing:** is `Content-Type` normalized properly, and are `Content-Encoding` and charset handled separately?
5. **Size bounds:** are actual received bytes, decoded bytes, time, and CPU bounded rather than trusting `Content-Length` alone?
6. **Filesystem:** do downloads use safe paths, temp files, cleanup, and verification before publishing?
7. **Flow:** if using custom streams/subscribers, are backpressure, cancellation, lifecycle, and thread-safety handled?
8. **Errors:** are HTTP 4xx/5xx separated from `IOException`/TLS/timeouts? Are stack traces and causes preserved properly?
9. **Redirects/proxies:** is it clear which hop/URL produced the response, and is there a host/scheme allowlist policy?
10. **Testing:** are there local tests for 200 text, 200 binary, 204, 404, unknown MIME, missing header, oversized body, and mid-stream disconnect?
11. **Observability:** do logs capture status, bounded MIME, payload size, duration, and error category without leaking tokens or raw bodies?
12. **Compatibility:** do source, bytecode, and dependencies genuinely run on JDK 11 without legacy APIs or out-of-target Java versions?

## 19. Official documentation and summary

- [Java SE 11 — HttpResponse.BodyHandler](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandler.html): `apply(ResponseInfo)` lambda, selecting a subscriber before the body arrives.
- [Java SE 11 — HttpResponse.ResponseInfo](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.ResponseInfo.html): status, headers, and actual HTTP version.
- [Java SE 11 — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): `ofString`, `ofByteArray`, `ofFile`, `mapping`, `replacing`, `discarding`, streaming.
- [Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): built-in response-handling factories.
- [Java SE 11 — HttpHeaders](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpHeaders.html): `firstValue`, `allValues`, and header-name rules.
- [JEP 321 — HTTP Client API](https://openjdk.org/jeps/321): standard Java HTTP Client introduced in Java 11.

**Key takeaway:** `BodyHandler` **chooses how to receive the body based on status and headers before the body is processed**; `BodySubscriber` actually **consumes the bytes and builds a result of type T**. Branch on status first, verify MIME/charset/encoding, keep the same generic type across all branches, discard unneeded data, bound resources for large responses, and test with a local HTTP server. `BodyHandler` helps read the right data, yet does not automatically replace validation, filesystem safety, or retry policies.