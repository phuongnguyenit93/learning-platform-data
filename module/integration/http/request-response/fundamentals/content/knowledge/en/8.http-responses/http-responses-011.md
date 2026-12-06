# Reading Completely or Releasing Response Content to Complete Resource Lifecycles

An HTTP request is not truly "finished" for an HTTP client merely because it received the **status code** and **response headers**. If the response has a **streaming** body, the client must decide whether to **read the content completely**, **intentionally discard while consuming it completely**, or **stop and release the stream/response**. Leaving content dangling can hold connections open, exhaust slots in a connection pool, stall subsequent requests, or corrupt message boundaries.

For example, a Java application calls `GET /v1/reports/42`, inspects `Content-Type`, and returns immediately **without closing the response `InputStream`**. Repeated often enough, unfinished responses accumulate. Typical symptoms include **hanging requests, exhausted connections, or rising resource usage**, even though the server returned `200 OK`.

The solution is not always "load the entire file into RAM." The proper principle is:

> **Every response with content must have an owner responsible for consuming or terminating the stream, and releasing resources even when handling errors.**

This lesson sits in the **HTTP Responses** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. We connect methods, status codes, headers, bodies, protocol versions, and connection lifecycles; practicing message reading, caching/redirect/content-negotiation handling, and distinguishing response completion from transport errors.

## 1. "Receiving a Response" Does Not Mean "Finishing Reading It"

In many HTTP APIs, issuing a request moves through these stages:

```mermaid
flowchart TD
    A["Build HTTP request"] --> B["Send request over connection/stream"]
    B --> C["Receive status and response headers"]
    C --> D{"Does response have content?"}
    D -- "No" --> E["Message complete per HTTP semantics"]
    D -- "Yes" --> F{"Does app still need body?"}
    F -- "Yes" --> G["Read/stream to end of message"]
    F -- "No, small and safe to read" --> H["Consume and discard content"]
    F -- "No, too large / unneeded" --> I["Cancel/close stream per HTTP client"]
    G --> J["Release reader/stream/response"]
    H --> J
    I --> J
    E --> K["Client can proceed to other requests"]
    J --> K
```

Distinguish **three milestones**:

1. **Headers received:** the client knows status and metadata, yet may **not have received the full body**.
2. **HTTP response ended:** the body reached a valid message boundary, or the stream was explicitly cancelled per protocol.
3. **Application resources released:** readers, input streams, buffers, output files, and handles were closed per the library's contract.

Sometimes all three happen in **one call** (the library buffers/reads the entire body). Other times headers arrive first and the application holds **responsibility for managing the body**.

### 1.1. What Are the "Resources" in the Title?

Here, resources requiring lifecycle completion are **not only REST resources** at a URI. They also include operational resources tied to the response:

| Resource | Why is it impacted if the body goes unhandled? |
|---|---|
| **TCP/TLS connection** in HTTP/1.1 | Cannot safely be reused while the prior response remains unconsumed/unclosed |
| **HTTP/2 / HTTP/3 stream** | Stream data/flow-control credits may remain pending; stream must be read or cancelled per protocol |
| **Connection pool** | Unfinished responses hold slots/capacity needed by later requests |
| **Buffers and memory** | Unbounded body accumulation drives RAM growth |
| **InputStream / Reader / Flow subscription** | May hold onto native handles or active network reads |
| **Destination file** when downloading | Must be finalized or closed, and partial downloads handled |
| **Request logs / traces** | Status alone does not prove the body arrived completely or parsed cleanly |

Never confuse **closing a stream** with **deleting a REST resource on the server**: calling `close()` on a body never deletes an order, file, or resource at the URI.

## 2. Four Different Actions: Read, Drain, Cancel, Close

In library documentation, these terms appear side by side yet **are not equivalent**:

| Action | Purpose | Possible effect |
|---|---|---|
| **Read / consume** | Read body bytes for processing until the response boundary | Response completes; connection/stream can be released for further use |
| **Drain / discard** | Read to the end while **discarding content** | Often preserves HTTP/1.1 connection reuse eligibility, at the cost of bandwidth/read time |
| **Cancel / abort** | Stop receiving unneeded remaining content | May reset HTTP/2/3 stream or close HTTP/1.1 connection; **does not guarantee keeping connection** |
| **Close / release** | Free the application's handle | Library-dependent: may drain, cancel, or close socket/stream; check library contract |

For example, if a server returns a 2 GB file and the app only needs the first 200 bytes to check magic bytes, **draining all 2 GB** just to try reusing one connection is usually wasteful. **Stop and close/cancel the stream** via the library mechanism, accepting that the connection may not be reused.

Conversely, if the server returns a small JSON error body, consuming the body completely and releasing the response is usually simpler and better than abandoning a few hundred bytes on the connection.

**No single operation is "always best" in every scenario.** The choice depends on body size, streaming behavior, bandwidth, HTTP version, and library contract.

### 2.1. "Ignoring the Body" Does Not Make It Vanish

Suppose the server returns:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Content-Length: 20

{"code":"NOT_FOUND"}
```

The content is 20 ASCII bytes. If the client inspects status `404` and **neither reads those 20 bytes nor closes the response**, those bytes remain part of the in-flight message. Applications must not assume libraries magically clean up everything in every streaming mode.

If the contract only needs the HTTP status, the client can select a **discarding body handler** instead of requesting an `InputStream` and abandoning it.

### 2.2. Response Completion Does Not Equal Application Success

`GET /v1/orders/42` returns `404` with an error body **read completely**: the HTTP response lifecycle finished cleanly, even though the request was unsuccessful by status.

`GET /v1/data` returns `200`, yet the connection drops halfway through the body: the HTTP status is `200`, yet the content is **incomplete**. The client must handle the stream-read failure and never consider the data operation successful solely because of the status.

These are two independent axes:

| Axis | Question |
|---|---|
| **HTTP outcome** | What does the status mean for the request? |
| **Body / stream lifecycle** | Was the content completely received or cancelled, and were resources released? |

## 3. How Does HTTP Know When a Body Ends?

A proper HTTP client must obey **message framing**, never guessing by "reading until seeing JSON's `}`" or "stopping after a few short `read()` calls."

### 3.1. HTTP/1.1 and Content-Length

Example:

```http
GET /hello HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 11

Hello world
```

`Hello world` is exactly **11 ASCII bytes**, so the response is valid once all 11 content bytes arrive.

`Content-Length` **excludes** the status line, headers, and the blank line between headers and body. It counts content bytes per HTTP rules, not Unicode characters. If the connection drops after 6 of 11 bytes, the response is **truncated**, not a valid short body.

In HTTP/1.1, while a prior response has not been fully consumed, a parser cannot safely interpret subsequent bytes as the start of a new response. That is why **consuming or closing connections properly** directly governs connection reuse.

### 3.2. HTTP/1.1 and Transfer-Encoding: chunked

When total content length is unknown upfront, an HTTP/1.1 sender can use chunked framing:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
Hello
6
 world
0

```

This is a **human-readable presentation** of a chunked message; on the wire, each framing line and data segment carries CRLF delimiters as specified. The two data chunks have hexadecimal lengths `5` and `6`. The final `0`-length chunk marks the end of chunked content, optionally followed by **trailer fields** before the message finishes.

Merely seeing `Hello world` or receiving one short chunk is **not enough** to conclude the message is over. The HTTP library must process the zero-length terminating chunk, trailers, and actual boundary.

In HTTP/1.1, messages lacking `Content-Length` or explicit framing can sometimes be delimited by **closing the connection**, per rules for that response type. In that case, the closed connection cannot be reused. Exact rules also depend on status, method, and the presence of `Transfer-Encoding`.

### 3.3. HTTP/2 and HTTP/3: Stream-Based Termination

HTTP/2 and HTTP/3 do not use `Transfer-Encoding: chunked` to delimit response boundaries:

| Version | How status/headers are carried | How body termination is signaled |
|---|---|---|
| **HTTP/1.1** | Status line + header lines | Per HTTP/1.1 message framing: length, chunked, or connection close in certain cases |
| **HTTP/2** | `:status` in HEADERS frame | Stream ends, typically via `END_STREAM` flag; stream may be reset |
| **HTTP/3** | `:status` in header block over QUIC | QUIC stream finishes per HTTP/3 framing; stream may be cancelled/reset |

In HTTP/2 and HTTP/3, multiple requests share **separate streams on the same connection**. Cancelling one stream normally does not close the entire connection, yet data/flow-control cannot be left dangling indefinitely. Exact handling is managed by the HTTP library.

**Do not apply HTTP/1.1's "read N more bytes from socket" mental model to HTTP/2/3.** Consume or cancel the *response stream* properly through the library's API.

### 3.4. Content-Encoding Does Not Replace Message Framing

`Content-Encoding: gzip` states that the representation bytes are content-coded—**not** when the HTTP message ends. If a response has:

```http
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 128
```

Then `128` (when valid) counts bytes of the **gzip-coded content**. After decompression, the JSON can be much larger. Many libraries decompress automatically before handing the body to your app, so `body.length` at the app layer **does not necessarily equal the wire `Content-Length`**.

The HTTP client must still read the complete **protocol-transmitted content**, while the JSON parser operates on the **content after decoding the appropriate content coding**.

## 4. Responses With No Body to Read

Not every response carries content, and **you must not attempt to drain bytes that do not exist**.

| Case | Has response content? | What the client does |
|---|---|---|
| Request uses `HEAD` | **No**, regardless of status | Read status/headers; do not wait for body |
| `204 No Content` | **No** | Complete response right after headers |
| `205 Reset Content` | **Must not generate content** | Handle reset signal per API/UI contract |
| `304 Not Modified` | **No** | Reuse cached representation if a matching one exists |
| `1xx` informational | No final-response content | Continue exchange until appropriate final response |
| `2xx` for `CONNECT` establishing tunnel | No normal HTTP content after headers | Switch to tunnel mode; do not use GET-style body reader |

**Protocol exception to remember:** `101 Switching Protocols` transitions to a negotiated protocol; it is not an HTTP body read to EOF like GET. For tunnel/upgrade cases, connection lifecycle belongs to the new protocol.

### 4.1. Content-Length on HEAD and 304

```http
HEAD /files/manual.pdf HTTP/1.1
Host: files.example.test

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 8192

```

`8192` may describe the **content length of the corresponding GET**, **not** that the client must read 8192 bytes after the HEAD headers.

Similarly, a `304` response **has no body** even if it carries `Content-Length`, which is only valid when equal to the content length of the corresponding `200` response.

For `204` and all `1xx` responses, servers **must not send `Content-Length`**. A client/parser must inspect **method and status first**, never blindly reading `Content-Length` and waiting for a body regardless of semantics.

### 4.2. Does Receiving 304 Require Re-reading a Representation?

With conditional GET:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v5"

HTTP/1.1 304 Not Modified
ETag: "catalog-v5"
Cache-Control: max-age=120

```

`304` contains no new content to drain; the client/cache updates metadata and uses the **previously stored representation** per HTTP caching rules. Without a matching cached copy, `304` alone **lacks the data** to reconstruct the representation.

## 5. Why Failing to Release Responses Hurts Subsequent Requests

Consider an application using a **persistent connection** in HTTP/1.1:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as HTTP connection pool
    participant S as Server
    C->>P: Borrow connection
    P->>S: GET /v1/reports/42
    S-->>P: 200 + headers + long body
    P-->>C: Return status/headers and streaming body
    Note over C: App reads a few bytes then abandons stream
    C->>P: Wants to send GET /v1/orders/1
    Note over P: Previous connection may not be ready
    Note over P: Pool waits, opens another connection, or errors
```

If the previous response's body was neither read to its boundary nor closed via library mechanisms, an HTTP/1.1 client **cannot safely reuse the same byte stream** as if the response had finished.

This can cause:

- **Connection pool exhaustion:** unfinished responses occupy connections/slots.
- **Increased latency:** later requests stall waiting for a fresh connection or old body completion.
- **Socket/file-descriptor growth:** abandoned connections or replacement connections pile up.
- **Blocked flow control:** especially under stream multiplexing when the app fails to consume/cancel data properly.
- **Incomplete-content bugs:** the app treats `200` as complete despite an under-read body.

Depending on the HTTP client, closing a partially read stream **may** force closing the HTTP/1.1 connection or resetting the stream instead of reusing the connection. That is a **reasonable trade-off** when the body is too large or unsafe to keep downloading; releasing handles always beats clinging to a socket at any cost.

## 6. Choosing a Strategy by Response Type

| Scenario | Usually sensible approach | Reason |
|---|---|---|
| Small success JSON needed | Read completely and parse; close related resources | Gets complete data and releases properly |
| Small error body needed for codes | Read with size cap, parse per `Content-Type`; close | Useful for UI feedback/diagnostics |
| Only status needed; small, trusted body | Use **discarding** handler or bounded drain | Consumes without buffering in RAM |
| Large file to save | Stream directly to file; verify completion; close file/stream | Avoids buffering everything in RAM |
| Large file, only first few bytes needed | Read needed prefix, then **cancel/close** | Avoids wasting bandwidth draining gigabytes |
| Unbounded stream: continuous SSE/NDJSON | Read incrementally with stop condition; close/cancel on session end | Cannot wait for natural EOF on long-lived streams |
| `HEAD` / `204` / `304` | Do not read body | Semantically has no content |
| Timeout / connection reset | Clean up, record incomplete response; evaluate retry per contract | Never pretend body completed |

### 6.1. Why Enforce Read Limits?

Reading an entire response into a string or byte array is safe only when size **is bounded**. A buggy server or untrusted source might send:

- A massive `Content-Length`.
- A streamed body with no upfront length.
- Larger-than-expected JSON.
- Content that is tiny gzip on the wire yet **expands enormously** on decompression (*decompression bomb*).

Clients should enforce **timeouts, post-decode max sizes, JSON limits, and cancellation**. Never allocate memory blindly because you saw `Content-Length: 1000000000`.

### 6.2. Ignoring Errors Still Requires Consuming or Closing the Body

An anti-pattern:

```text
response = send(request)
if response.status >= 400:
    return "Error"      # Leaves body/stream open
return parse(response.body)
```

Error branches get hit heavily during upstream outages, so even a small leak here quickly triggers pool exhaustion. Even when ignoring error content, **the response owner must terminate the lifecycle**.

## 7. Java 11+: BodyHandlers Decide Who Manages Content

In `java.net.http.HttpClient`, a `BodyHandler` determines how the body is received. Note the contrast between **eagerly reading handlers** and **handlers exposing a stream to the app**.

| BodyHandler | Primary behavior | Key point to remember |
|---|---|---|
| `BodyHandlers.ofString()` | Collects body into a String | Easy for small text; no app-managed stream, yet consumes RAM |
| `BodyHandlers.ofByteArray()` | Collects body into a byte array | Fits small payloads; requires size bounds |
| `BodyHandlers.discarding()` | Consumes and discards body, returns `Void` | Pick when **content is unneeded**; avoids allocating large arrays |
| `BodyHandlers.ofFile(path)` | Writes content to a file | Fits downloads; manage partial/target files per contract |
| `BodyHandlers.ofInputStream()` | Provides an `InputStream` for incremental reading | **Application must read or close the stream** |
| `BodyHandlers.ofLines()` | Provides a stream of text lines | Close the stream per API when used, especially if not read to end |

Do not assume that `send()` returning always means every handler finished downloading the body. With `ofInputStream()`, the response is handed to your app **while the body stream is still open**; caller responsibilities therefore differ from `ofByteArray()`.

### 7.1. Simple Approach When Body Is Unneeded: discarding()

Example when you only need a request's status:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class DiscardResponseBody {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/health"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Type: " + response.headers()
                .firstValue("Content-Type").orElse("(none)"));

        // No body array/string retained by the application.
        // The handler processed and discarded the content per HTTP client.
    }
}
```

`BodyHandlers.discarding()` **still receives/consumes the content** per HTTP client rules; it is not an "instant socket close" command. If an endpoint unexpectedly returns a multi-GB file, `discarding()` can cause the app to **download gigabytes only to throw them away**. For huge or unbounded streams, prefer early cancellation/closing over draining.

### 7.2. Streaming Example with InputStream and try-with-resources

Bounded reading of a small JSON response that **always closes the stream**, even on parse/read errors:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ReadAndCloseHttpBody {
    private static final long MAX_BODY_BYTES = 64 * 1024;

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/orders/42"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());
        int status = response.statusCode();
        System.out.println("HTTP status: " + status);

        try (InputStream body = response.body()) {
            if (status == 204 || status == 304) {
                // No response content per HTTP semantics.
                return;
            }

            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");
            if (!contentType.toLowerCase(java.util.Locale.ROOT)
                    .startsWith("application/json")) {
                // Do not read JSON outside contract.
                // try-with-resources still closes body on return.
                return;
            }

            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int n;
            while ((n = body.read(buffer)) != -1) {
                if ((long) out.size() + n > MAX_BODY_BYTES) {
                    throw new IOException("Response body exceeds limit");
                }
                out.write(buffer, 0, n);
            }

            byte[] completeBody = out.toByteArray();
            System.out.println("Read " + completeBody.length + " bytes.");
            String jsonText = new String(completeBody, StandardCharsets.UTF_8);
            System.out.println("JSON text: " + jsonText);
            // Next step: parse JSON and validate schema per API contract.
        }
    }
}
```

Key points:

1. `HttpResponse<InputStream>` returns an **application-owned stream**; you must ensure closing.
2. `try (InputStream body = ...)` invokes `close()` whether returning early or throwing.
3. Loop `read()` until `-1` to confirm reaching EOF on the library-provided stream.
4. If the size limit is exceeded or the media type mismatches, the code **closes early**. That frees the handle, though **it does not guarantee HTTP/1.1 connection reuse**.
5. This example assumes UTF-8 JSON with no extra `Content-Encoding` to decode; production code must check content coding, media-type charset, **post-decompression** size bounds, and timeouts.

**Note on error statuses:** `400`/`404`/`500` can still carry useful bodies. The code above reads JSON if the media type matches to focus on lifecycle; real applications should separate **success responses** and **`application/problem+json` errors** by status and contract. Closing the stream is mandatory for both.

### 7.3. What Happens If You Close Mid-Read?

For `BodyHandlers.ofInputStream()`, calling `close()` before EOF **terminates the application's consumption of the stream**. The HTTP client may cancel remaining incoming data, reset the stream, or close the connection depending on protocol and implementation. Do not rigidly assume `close()` "drains everything" or "always returns the socket to the pool."

When you truly want to **preserve HTTP/1.1 connection reuse**, **reading the full body** per framing may be necessary. Yet when reading further consumes excessive resources, closing/cancelling early is the better choice. Prioritize **zero leaks** and **resource bounds**.

### 7.4. Streaming to a File and Handling Partial Downloads

`BodyHandlers.ofFile(path)` helps when downloading files:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;
import java.time.Duration;

public class DownloadReport {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/files/report.csv"))
                .timeout(Duration.ofSeconds(30))
                .GET()
                .build();

        Path tempFile = Path.of("report-download.tmp");
        HttpResponse<Path> response = client.send(
                request, HttpResponse.BodyHandlers.ofFile(tempFile));

        if (response.statusCode() == 200) {
            System.out.println("Download finished at: " + response.body());
            // After validating content/format, rename file per policy.
        } else {
            System.out.println("HTTP " + response.statusCode()
                    + "; temp file may hold an error body and should be inspected/deleted.");
        }
    }
}
```

This is an **illustrative example**, not a production download pipeline. The handler writes the body to the file **even on error statuses**, unless you choose handlers dynamically based on status. Always use a **temporary file**, distinguish `200`/`206`/error responses, verify size/checksums if provided by the contract, and only then move the file into its final location; clean up temp files on failure. Never create directories outside allowed system paths.

### 7.5. Using Async and the Flow API

With `sendAsync()` or `BodyHandlers.ofPublisher()`, the application must know who owns the subscription, enforce demand/backpressure, and cancel when data is no longer needed. If a callback fails before the body finishes, cleanup logic must still execute.

Similarly, `BodyHandlers.ofLines()` returns a `Stream<String>`; callers must **close the stream** if they stop iterating early. Never rely solely on garbage collection to free connections promptly.

## 8. JavaScript fetch: Reading Bodies or Cancelling Streams

In browsers and modern JavaScript runtimes, `fetch()` resolves to a `Response`. The `Response` exposes `body` as a `ReadableStream`; methods like `json()`, `text()`, and `arrayBuffer()` read the body to produce results.

Simple example:

```javascript
async function loadOrder(id) {
  const response = await fetch("/v1/orders/" + encodeURIComponent(id), {
    headers: { Accept: "application/json, application/problem+json" }
  });

  if (response.status === 204) {
    return null;
  }
  if (!response.ok) {
    // Illustrated for small errors; production should enforce size limits.
    const errorText = await response.text();
    throw new Error("HTTP " + response.status + ": " + errorText);
  }

  return await response.json();
}
```

Here `response.text()` and `response.json()` consume the body to produce values. Keep in mind they consume **memory proportional to body size**, unsuitable for huge payloads or unbounded streams.

### 8.1. When You Only Need the Beginning of the Data

Reading up to a cap and explicitly cancelling the rest:

```javascript
async function readSmallResponse(url, maxBytes = 64 * 1024) {
  const response = await fetch(url);
  if (response.status === 204 || response.status === 304) {
    return { status: response.status, text: "" };
  }

  if (!response.body) {
    return { status: response.status, text: "" };
  }

  const reader = response.body.getReader();
  const chunks = [];
  let total = 0;

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break; // Reached boundary provided by fetch.

      total += value.byteLength;
      if (total > maxBytes) {
        // Stop receiving remaining data; do not drain indefinitely.
        await reader.cancel("Body exceeds limit");
        throw new Error("Response body too large");
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }

  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }

  const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  return { status: response.status, text };
}
```

Meaning:

- If read until `done: true`, the body was consumed via the stream.
- If the limit is exceeded, `reader.cancel()` requests **stopping delivery** of remaining data per stream mechanics; this **does not guarantee** reusing any specific connection.
- `finally` releases the reader lock; `releaseLock()` by itself **does not replace** cancelling or draining an abandoned stream.
- This snippet assumes UTF-8 text; for JSON, parse and validate the schema; for binary, do not decode blindly with `TextDecoder`.

When a request is cancelled because the user navigated away or a timeout fired, use `AbortController` to abort `fetch`. That is not equivalent to "received full response"; handle aborted state separately, especially for side-effecting requests.

### 8.2. An HTTP 404 Does Not Make fetch Reject

`fetch()` normally resolves to a `Response` even for status `404` or `500`. Applications must check `response.status` or `response.ok` and then **read or close the body** in error branches too.

Conversely, `fetch()` can reject on network or policy errors before any readable HTTP response exists. Never turn every exception into `500 Internal Server Error`.

## 9. Error Responses, Retries, and Redirects: Branches Where Cleanup Is Easily Forgotten

### 9.1. Error Responses Still Have Bodies

Example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Connection: close

{"type":"about:blank","title":"Too Many Requests","status":429}
```

The client might only care about `Retry-After: 30` and ignore the body. Yet when streaming, it **must still consume or close** the content per the library contract. `429` does not make the body disappear.

If the API returns Problem Details, read with a size limit and parse per `Content-Type` without assuming every gateway/proxy sends JSON.

### 9.2. A 3xx Redirect Is Its Own Separate Response

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Server A
    participant B as Server B
    C->>A: GET /old
    A-->>C: 302 + Location: /new + optional body
    Note over C: Complete/cancel body of 302 response per client
    C->>B: GET /new
    B-->>C: 200 + body
    Note over C: Read/cancel body of 200 response
```

If an HTTP client **follows redirects automatically**, the library usually manages intermediate responses internally. If the app **disables auto-redirect and follows manually**, it is responsible for **every response** in the chain—never close only the final response's body.

Method rules remain critical: `303` directs to GET/HEAD under appropriate semantics, `307`/`308` preserve method when following, and `301`/`302` carry historical quirks with POST. Never automatically replay sensitive data to unfamiliar origins.

### 9.3. Caching and Body Consumption

An HTTP cache can store a representation once **full content has been received** under caching rules. A truncated body must never be treated as a complete representation merely because `200 OK` arrived. HTTP caching defines rules for storing and using **incomplete responses**, yet they must never be served unconditionally as complete responses.

With `304 Not Modified`, the cache can use its stored body because `304` **carries no new body**. When a client issues a conditional GET directly, it likewise needs a matching stored representation to make use of `304`.

If a server emits `Vary: Accept-Encoding` or multiple representations by `Accept`, the body read/decoded must match the selected variant; never assume JSON based on the request's `Accept` header while ignoring the actual received `Content-Type`.

## 10. Large Downloads, Range Requests, and Long-Lived Streaming

### 10.1. Partial Downloads with 206 Partial Content

Client requests part of a file:

```http
GET /files/archive.bin HTTP/1.1
Host: files.example.test
Range: bytes=0-3

HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-3/100
Content-Length: 4

DATA
```

The current response carries **4 content bytes**; the full representation is **100 bytes**. Reading all 4 bytes **completes this 206 response**, without meaning the 100-byte resource finished downloading.

When issuing multiple Range requests, **each response** must be read/cancelled and released individually. Never stitch slices arbitrarily without verifying `Content-Range`, validators, and consistency of the underlying file.

### 10.2. Unbounded Streams: Long-Lived SSE or NDJSON

For Server-Sent Events (`text/event-stream`) or continuous NDJSON feeds, the application **does not expect an immediate EOF**. A valid lifecycle is:

1. Open the stream and read events/records incrementally.
2. Enforce backpressure/buffer bounds and appropriate timeouts.
3. When the user stops watching or the session expires, **cancel/close the stream**.
4. Clean up readers, subscriptions, and related UI/app resources.

Never choose `BodyHandlers.discarding()` on an unbounded stream and wait for it to finish if your goal is "a quick status check." Draining a non-terminating stream can block indefinitely.

### 10.3. Do Not Use Content-Length as the Byte Count for JSON Parsing

If content is compressed or auto-decompressed by the library, the byte length seen by the app can differ from `Content-Length`. In HTTP/2/3 without `Content-Length`, the library still detects stream completion. JSON parsers should process the body **completed by the HTTP client and decoded for content coding**—never slice JSON strings using a header number.

## 11. Servers and Proxies Must Also Manage Lifecycles Properly

Although this lesson focuses on HTTP clients, servers and intermediaries also own stream lifecycles:

- **Server:** if rejecting a request early without reading the full request body, close/drain/terminate the request stream per the HTTP server framework so the next request on the connection is not corrupted.
- **Reverse proxy:** when the downstream client disconnects, the proxy should stop forwarding or cancel upstream per policy instead of buffering endlessly.
- **Gateway:** if upstream stalls or emits malformed bodies, terminate the upstream stream and emit `502`/`504` with valid framing/status.
- **Cache:** reuse data strictly per caching rules; separate complete representations from incomplete ones.
- **Streaming API:** define termination conditions, heartbeats/backpressure, and client cancellation handling.

Example proxy implementation bug: the origin sends `Content-Length: 1000`, yet the upstream connection resets after 200 bytes. If the proxy still returns `200` to the client pretending the body is complete, that is a severe response-integrity bug. Intermediaries must handle incomplete transfers per protocol rules and whether headers were already sent to the client.

## 12. Inspecting with curl Without Flooding the Terminal

The URLs below only illustrate commands against a hypothetical hostname `example.test`. Substitute a test endpoint you control.

```bash
# View headers and body (suits small bodies; large ones print heavily).
curl --http1.1 -i https://api.example.test/v1/orders/42

# Read and discard body, printing only HTTP status; /dev/null on Unix.
curl --http1.1 -sS \
  -o /dev/null \
  -w 'status=%{http_code}\n' \
  https://api.example.test/v1/orders/42

# Save headers and body separately to temp file; good for verifying full download.
curl --http1.1 -sS \
  -D response-headers.txt \
  -o report.tmp \
  --max-time 30 \
  https://api.example.test/files/report.csv

# Send true HEAD: no response body.
curl --http1.1 -I https://api.example.test/files/report.csv

# Request only a 4-byte range.
curl --http1.1 -i \
  -H 'Range: bytes=0-3' \
  https://api.example.test/files/archive.bin
```

**Environment note:** on Windows with `curl.exe`, use `-o NUL` instead of Unix's `-o /dev/null`; the `curl` examples above use Unix shell syntax. Never write files outside permitted directories in real environments.

Distinguish clearly:

- `-o /dev/null` still makes curl **receive and discard content**; it is not equivalent to sending HEAD.
- `-I` sends the **HEAD method**, so it does not request the GET body.
- `-D` saves response headers; `-o` saves the body. If status is `404`/`500`, the output file may contain an **error body**, not your expected CSV.
- `--max-time` caps total curl runtime; timing out means the transfer did not finish, not that the server sent HTTP `504`.
- If `-L` follows redirects, multiple requests and responses occur; inspect the status sequence rather than just the final response.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `ofInputStream()`, reading partially, and dropping the response | Leaks handles/pool slots/streams | Always use `try-with-resources`, read completely or close |
| Assuming `send()` always finishes downloading the body first | With streaming handlers, the body remains open | Read the `BodyHandler` contract and own the lifecycle |
| Returning immediately when status `>=400` without handling body | Error branch holds streams/connections | Read with cap, discard, or close |
| Draining a 2 GB file just to keep one socket | Wastes bandwidth and time | Cancel/close early, accepting lost reuse |
| Assuming `close()` always drains and reuses HTTP/1.1 connections | Behavior depends on library/protocol | Rely only on explicit HTTP client guarantees |
| Waiting for a body on `HEAD`/`204`/`304` | Blocks on nonexistent bytes or parses empty JSON | Check method/status before reading |
| Stopping chunked reads once app data looks complete | Misses final chunk/trailers | Let the HTTP library handle framing |
| Treating `200` as full body arrival | Connection can reset mid-stream | Verify EOF/completion and I/O errors |
| Buffering unbounded bodies into RAM | OOM or DoS via oversized responses | Stream, enforce size bounds, and cancel |
| Cancelling a stream then logging "download completed" | Only a prefix was read, not completed | Distinguish completion vs. cancellation |
| Closing only the final response in a manual redirect chain | Intermediate `3xx` responses left dangling | Close/consume every hop's body per contract |
| Using post-decompression `Content-Length` to slice JSON | Header length may refer to compressed bytes | Separate framing, content coding, and app bytes |

## 14. Scenario Exercises

**A — Partial read then abandoning stream**

```text
Java HttpClient + BodyHandlers.ofInputStream()
GET /large-report
Receives status 200 and reads first 1024 bytes.
Code returns immediately without closing InputStream.
```

Question: Was the request resource lifecycle handled properly? What could happen to the pool?

**B — Needing only status of a small response**

```text
Java HttpClient sends GET /health
App does not need the body, though server may send a few bytes.
```

Question: Which body handler fits, and does it stop receiving immediately or consume content?

**C — Content-Length differs from actual received bytes**

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 11

Hello
```

The connection drops after 5 content bytes. Question: is this a complete response?

**D — HEAD response with Content-Length**

```http
HEAD /files/manual.pdf HTTP/1.1
Host: files.example.test

HTTP/1.1 200 OK
Content-Length: 8192

```

Question: must the client read 8192 more body bytes?

**E — Complete file or partial download?**

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-3/100
Content-Length: 4

DATA
```

Question: once all 4 bytes arrive, is the response complete? Is the whole file complete?

**F — Infinite stream**

```text
Client opens GET /v1/events with Content-Type: text/event-stream.
Reads events continuously; user clicks "Stop".
```

Question: should you wait indefinitely for EOF, abandon the reader, or cancel/close the stream?

**G — 504 error after POST**

```text
Client POST /v1/payments.
Gateway returns 504 Gateway Timeout.
Client cleanly reads and closes the gateway-generated error body.
```

Question: does handling the body cleanly prove the payment did not occur?

**Answers:**

1. **A:** No. The application still owns the body stream and abandoned it; this can hold connections/streams or pool capacity. Read to completion or close/cancel in `finally`/try-with-resources.
2. **B:** `BodyHandlers.discarding()` can consume content without retaining it; it is **not** a command to sever the connection immediately.
3. **C:** No. Receiving 5 of 11 bytes before connection drop is an **incomplete** response, even though status `200` arrived.
4. **D:** No. `HEAD` **has no content**; `8192` only describes the length of the corresponding GET.
5. **E:** The `206` response is complete once all 4 bytes arrive per framing; the full representation is 100 bytes, so the file is **not yet fully downloaded**.
6. **F:** Actively cancel/close the stream and clean up resources when the user stops. Never wait forever on an infinite stream or abandon the reader.
7. **G:** No. Completing the **gateway error response's** lifecycle and completing the **origin write operation** are two separate things. Verify status / use idempotency per API contract.

## 15. Implementation Checklist: Every Response Needs a Clear Endpoint

1. **Know your `BodyHandler`/HTTP library:** buffering, file, stream, or publisher; who owns resource release?
2. **Inspect method and status before parsing:** `HEAD`/`204`/`304` and special responses carry no content.
3. **When the body is needed:** read to the complete boundary; decode `Content-Encoding` and validate `Content-Type`/schema properly.
4. **When the body is unneeded:** discard/drain if small and beneficial, or cancel/close if too large/unbounded.
5. **Clean up on every branch:** success, `4xx`/`5xx`, timeouts, parse exceptions, user cancellation.
6. **Do not equate closing with reuse:** HTTP/1.1 connections may close; HTTP/2/3 streams may reset; behavior depends on protocol and client.
7. **Bound resources:** body bytes, decompressed bytes, duration, memory, file size, concurrent streams/requests.
8. **Separate HTTP status from body completion:** `200` with truncated body is a transport failure; fully read `404` is a complete response.
9. **Handle each hop properly:** redirects, proxies/gateways, and caches produce distinct responses; finish every response you own.
10. **Handle async / long-lived streams:** explicit backpressure and cancellation; never rely on garbage collection.
11. **Check retries and side effects:** cancellation/timeout/`504` does not prove the server never ran `POST`; apply idempotency when appropriate.
12. **Monitor end-to-end:** log status, bytes received, cancel/timeout reasons, pool usage, and latency; avoid unnecessarily logging sensitive bodies or tokens.

**Core principle:** receiving **status and headers** is only one phase of an HTTP response. For responses with content, **read completely per framing**, **consume and discard**, or **cancel/close under control**—depending on need and size. **Release streams/responses on every execution path** to prevent resource leaks, while remembering that early closing does not guarantee keeping a connection open. Separating **response completion**, **HTTP outcome**, and **business outcome** keeps HTTP clients reliable across HTTP/1.1, HTTP/2, and HTTP/3.
