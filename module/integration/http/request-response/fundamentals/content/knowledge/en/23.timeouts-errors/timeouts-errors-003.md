# Read Timeout, Idle Timeout, and Overall Completion Deadline

An application calls an API and receives `HTTP/1.1 200 OK` after 200 ms. However, the 10 MB JSON body keeps streaming very slowly; every 900 ms a few bytes arrive. If the client only sets a **1-second read timeout**, the connection may never be considered "silent", even though the user has waited 30 seconds without receiving complete data. Conversely, if the client sets a **3-second overall completion deadline**, the entire operation must stop waiting once the budget runs out, even while the stream is still making progress.

This is the core distinction of the lesson **"Read Timeout, Idle Timeout, and Overall Completion Deadline"**, belonging to the **Timeouts and Errors** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. From URL, method, status, headers, and body through HTTP/1.1, HTTP/2, HTTP/3, connections, and transport errors, we will distinguish **read timeout**, **read idle timeout**, **response timeout**, and **overall completion deadline**; understand stream reading, backpressure, slow connections, retries, and cancellation; and practice measuring with Java, JavaScript, and `curl`.

## 1. Three Concepts Often Lumped Together as "Timeout"

These three settings are not equivalent:

| Concept | What does it ask? | Typically measured from/to? | Can a trickling stream prolong it? |
|---|---|---|---|
| **Read timeout** of a read call | Did the blocking `read()` call receive data within the allowed window? | From calling a blocking read until data, EOF, or error, depending on API | **Yes**, if each read is satisfied before the limit |
| **Read idle timeout** | Has the receive stream been silent too long? | Interval with no **read progress** as defined by library/proxy | **Yes**, when bytes keep arriving steadily |
| **Overall completion deadline** | Did the entire operation finish on time? | From starting the logical work until enough usable result is received/parsed | **No**, if the deadline is properly enforced |

Other milestones also exist:

- **Connect timeout:** bounds establishing a new connection; does not replace read timeout.
- **TLS handshake timeout:** bounds setting up the secure channel; does not automatically cover the body.
- **Response/header timeout:** waits for response status/headers or first byte per client semantics.
- **Write/upload timeout:** bounds sending the request body or inability to write to transport.
- **Connection idle/keep-alive timeout:** closes an inactive connection *between requests*; distinct from read idle during an active response transfer.
- **Application/session idle timeout:** bounds user/session inactivity; not a byte limit on an HTTP stream.

**Do not rely solely on setting names.** Across libraries, "read timeout", "socket timeout", "request timeout", "response timeout", and "idle timeout" can have different start and end points. Always read the documentation or test the actual behavior of your client, gateway, and server.

## 2. A Request Lifecycle: Receiving Headers Does Not Mean Receiving the Whole Body

For example, a client performs:

```http
GET /reports/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The server returns a response with a body:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 36

{"id":42,"status":"READY","ok":true}
```

In this example, `Content-Length: 36` corresponds to the 36 ASCII bytes of the illustrative JSON body. Yet even after reading the status and `Content-Length`, the client still has to **receive all body bytes** before it can reliably parse and use the JSON.

Diagram:

```mermaid
flowchart TD
    A["Start HTTP operation"] --> B["DNS / connect / TLS if needed"]
    B --> C["Send request headers and body"]
    C --> D["Wait for response status / headers"]
    D --> E{"Does response have a body?"}
    E -->|No: HEAD / 204 / 304| F["Handle by status, do not parse body"]
    E -->|Yes| G["Read data chunks / stream"]
    G --> H{"Body complete per framing?"}
    H -->|No| I{"Read idle or total deadline expired?"}
    I -->|No| G
    I -->|Yes| J["Abort / report error / release resources"]
    H -->|Yes| K["Decode, parse, validate"]
    K --> L{"Still within overall deadline?"}
    L -->|Yes| M["Return result to application"]
    L -->|No| J
```

The completion point must be **defined by business requirements**. For a small-JSON API, it is typically **full body received, parsed, and validated**. For a file download, it might be **full file saved and integrity verified**. For continuous SSE, "read entire body" is not the right criterion; see the streaming section.

## 3. Read Timeout of a Blocking Read Operation

In a *blocking I/O* model, a program may execute:

```text
while true:
    n = input.read(buffer)   // May block waiting for the next byte.
    if n == EOF:
        break
    process(buffer[0:n])
```

A **socket read timeout** typically sets a limit on **each blocking read call**, not a clock counting from download start to full file receipt.

Example:

```text
t = 0.0s: call read(), wait
t = 0.9s: 1 byte read → succeeds
t = 0.9s: call read() again
t = 1.8s: 1 byte read → succeeds
t = 1.8s: call read() again
t = 2.7s: 1 byte read → succeeds
...
```

If each read allows waiting up to 1 second, every call above succeeds even though receiving the body has already lasted **many seconds**.

In classic Java sockets, `Socket.setSoTimeout(milliseconds)` sets a limit for **blocking reads on the socket's input stream**; on expiry it can throw `SocketTimeoutException`, and this timeout does not implicitly close the socket. However, do not assume modern HTTP clients/frameworks expose an identical setter or manage connections the same way after a timeout.

### Read Timeout Does Not Guarantee Minimum Progress

A read returning **1 byte** can be treated as progress, even if the API expects 5 MB. Thus `read timeout = 1s` alone creates no guarantee of "finishing download in 1s" or "speed at least 5 MB/s".

Some libraries support **minimum transfer rate / low-speed limit** to detect progress that is too slow; that mechanism differs from a pure silence-interval timeout.

### A Read Timeout Does Not Mean HTTP Status 408

If the **client** waits for response bytes and hits a read timeout, it usually receives a **client-side exception**. Code `408 Request Timeout` is an **HTTP response generated by the server** under specific conditions when it has not received the complete request. The two signals belong to different layers.

## 4. Read Idle Timeout: Counting Intervals Without Progress

**Read idle timeout** measures **how long an input stream goes without activity considered progress**. This concept is common in asynchronous HTTP clients, reverse proxies, gateways, and streaming.

Example setting **read idle = 2 seconds**:

```text
t = 0.0s: 4 KB received
t = 1.0s: 4 KB received → reset idle timer
t = 2.7s: 4 KB received → reset idle timer
t = 4.8s: no new bytes for 2.1s → idle timeout
```

In this example, total elapsed exceeds 4 seconds, yet the abort reason is not "total exceeded 4 seconds"; it is a **2.1-second silence** since the last data arrived.

### What Does "Activity" Mean?

Check each tool's exact definition:

- Some systems reset the timer when **bytes are read from the socket**.
- Some reset when a **data frame**, **complete message**, or stream event arrives.
- Some proxies measure the gap **between two read/write operations** to upstream/downstream.
- Some applications run an idle timer based on **business messages**, ignoring heartbeats/pings.

If the system only receives a **heartbeat** every 10 seconds, connection-level idle may always reset; however, that **does not prove** the application received new business data.

### Read Idle vs. Keep-Alive Idle

| Idle type | Is a response body in flight? | Role |
|---|---|---|
| **Read idle during response transfer** | Yes | Detects when response stream stops delivering bytes/progress |
| **Write idle during upload/response send** | Possibly | Detects inability to write to network for too long |
| **HTTP keep-alive/connection idle** | Usually no active request on the connection | Manages lifecycle of idle connections between requests |
| **Session inactivity timeout** | Not necessarily tied to response stream | Manages user session lifetime |
| **Application event idle timeout** | Often a long-lived stream | Detects lack of useful events per SLA |

**Do not use a 60-second keep-alive timeout as proof** that a slow response will automatically terminate after 60 seconds. Conversely, closing an idle connection does not mean an application operation received `504`.

## 5. Overall Completion Deadline: A Cutoff That Does Not Reset on New Bytes

An **overall deadline** bounds the time from the start of a **logical operation** until a **complete result per contract**, including required steps:

```text
start operation
  ├─ wait for connection pool
  ├─ DNS, TCP/QUIC, TLS if needed
  ├─ upload request
  ├─ wait for response
  ├─ read entire required response body
  ├─ decode Content-Encoding if present
  ├─ parse JSON/XML/bytes and validate
  └─ return data to caller
deadline: operationStart + totalBudget
```

Formula:

```text
elapsed = monotonicNow - startedAt
remaining = totalBudget - elapsed

if remaining <= 0:
    stop waiting; cancel work if possible
else:
    nextLocalTimeout = min(phaseTimeout, remaining - reserve)
```

**The deadline must not reset automatically** when the server sends a new byte, a new redirect occurs, or a retry starts.

### Example of a 5-Second Budget

```text
t=0.0s  start GET
t=0.6s  DNS/TLS done
t=1.0s  200 headers received
t=1.8s  chunk A received
t=2.6s  chunk B received
t=3.4s  chunk C received
t=4.2s  chunk D received
t=5.0s  body still incomplete → overall deadline reached
```

With an idle timeout of **1.5 seconds**, the stream never violates idle: data arrives every 0.8 seconds. Yet the **5-second** overall deadline still forces waiting to stop.

### Monotonic Clock vs. Wall Clock

Within **a single process**, use a clock for elapsed time that does not shift on system time adjustments:

- Java: `System.nanoTime()` for comparing intervals.
- Browser: `performance.now()` where supported by runtime.
- Do not assume `System.currentTimeMillis()` or `Date.now()` is a monotonic clock.

**Do not send `System.nanoTime()` as an absolute deadline to another server**: monotonic origins on two processes/machines have no shared reference. When propagating deadlines across services, use a **remaining duration** contract or an absolute timestamp with a clock-sync/clock-skew policy and local caps.

## 6. Three Scenarios to Clearly Separate the Three Timeout Types

Suppose the response body is not yet complete. The client configures:

```text
read idle timeout = 1000 ms
overall deadline  = 3000 ms
```

| Scenario | Byte arrival timeline | Outcome |
|---|---|---|
| **A. Silence right after headers** | `t=0` headers received; by `t=1.1s` still 0 body bytes | Idle timeout around 1s if timer starts when awaiting body |
| **B. Continuous trickle** | Body bytes at `0.8s`, `1.6s`, `2.4s`; unfinished at `3.0s` | Idle is not violated; **overall deadline** ends operation at 3s |
| **C. Burst then silence** | 64 KB received at `0.3s`; then no bytes until `1.4s` | Idle timeout around 1.3s before total deadline |

Identify **when the idle timer starts**: when sending the request, when receiving response headers, on the first body read, or when a stream handler is registered? Libraries and proxies vary; the table assumes **response body read idle starts after headers**.

### Why Setting Only One Type of Timeout Easily Fails

- Overall deadline only: may wait on a **stalled** connection right up to the total limit instead of failing fast.
- Idle timeout only: if the server trickles bytes steadily, **the user still waits a very long time**.
- Connect timeout only: TCP/TLS can succeed and the response **never arrives** if response wait/read limits are missing.
- Response-header timeout only: server sends headers on time, then the **body hangs forever**.

For APIs returning finite data, you generally want **both an overall deadline and a lack-of-progress limit**, suited to the data type and user experience.

## 7. Read Timeout Differs from Response/Header Timeout

Some clients split the journey into:

```text
POST request
  ├─ connect/TLS
  ├─ send request body
  ├─ wait for HTTP status + headers ← response/header timeout
  └─ read body byte by byte/chunk   ← read idle/stream timeout
```

If the server has not sent any response headers yet, a **body read idle timer that only runs after headers** may **fail to catch the initial wait**. You need a response timeout, first-byte timeout, or overall deadline.

Conversely, if the server returns headers quickly:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

... body unfinished ...
```

The response/header timeout was satisfied, which **does not mean** reading the body can wait forever. Read progress must still be bounded.

### Is TTFB the Full Response Time?

No. **TTFB** (*time to first byte*) is the milestone when the response begins arriving per the measuring tool's definition, often including upload, network, server/proxy queuing, and pre-response processing. It is not the time to finish downloading the body, let alone when JSON parsing completes.

When debugging, read **time to first byte** and **body read time** separately, remembering that some metrics are **cumulative timestamps from the start**. Do not add cumulative timestamps as if they were independent durations.

## 8. HTTP Framing: What Does "Finished Reading the Body" Mean?

The client cannot assume the body is complete just because it read one chunk. It must follow the framing rules of the HTTP version.

### HTTP/1.1 with `Content-Length`

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 12

hello world!
```

The body `hello world!` is 12 ASCII bytes. If the connection closes after 6 bytes when valid framing requires 12 bytes, the body is **incomplete**; the application must handle a transport error rather than treating half the data as a successful result.

### HTTP/1.1 with Chunked Transfer Coding

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked

5
hello
6
 world
0

```

This is shown in human-readable form: on the wire, chunk framing lines end with **CRLF** per HTTP/1.1 syntax. The two data chunks are 5 and 6 bytes respectively; chunk size `0` signals the end. Receiving only the first chunk `hello` does **not** mean the body is complete.

**`Transfer-Encoding: chunked` is not a compression algorithm** and belongs solely to HTTP/1.1 framing. In HTTP/2 and HTTP/3, bodies are carried via protocol frames/streams; HTTP/1.1 chunked transfer coding is not used.

### HTTP/2/3: A DATA Frame Is Not a JSON Document

HTTP/2 and HTTP/3 use frames/streams. A JSON token or UTF-8 character can be split across DATA frame boundaries; do not parse each frame as a complete JSON object unless the **streaming contract** defines its own data framing.

Body completion must rely on **HTTP end-of-stream / framing**, not the byte count of a single `read()`. If the stream resets mid-way, the client may have seen status `200` yet **cannot treat the response content as complete**.

### Cases with No Body

Responses such as `204 No Content`, `304 Not Modified`, and responses to `HEAD` have no message body per HTTP semantics. This is **not** a "read timeout waiting for the next JSON": the client should handle the status/method instead of invoking a JSON parser on a non-existent body.

## 9. Content Coding and Decompression: Receiving All Bytes May Not Finish Processing

If the server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip

[gzipped bytes of JSON]
```

The client must decompress `gzip` (if the library has not already done so), then decode JSON and validate the data. The **completion** budget may need to cover **decompression and parsing**, since they consume time after bytes arrive.

Distinguish these limits:

| Limit | What does it protect against? |
|---|---|
| Transport/read idle timeout | No bytes/progress over an interval |
| Overall network transfer deadline | Entire byte-receiving process dragging on |
| Application completion deadline | Finishing required decode/parse/validate work |
| Compressed byte limit | Oversized compressed body |
| Decompressed byte limit | Preventing compressed expansion bombs |
| Parser depth/complexity limit | Preventing CPU/RAM exhaustion at syntax layer |

A small compressed payload can expand to gigabytes. Setting an idle timeout alone does not protect against this; you need **decompressed byte limits, depth limits, CPU limits**, and suitable streaming strategies.

`Content-Length`, when present and applicable to the content-encoded representation, reflects the encoded content bytes; it is **not** the post-decompression JSON byte count or the character count in a Java `String`.

## 10. Long-Lived Streaming: Do Not Mechanically Apply "Read Entire Body"

Some HTTP endpoints are designed to **stream data continuously**: Server-Sent Events (SSE), long-lived event streams, large downloads, or video streams. Here **success must be defined per stage**, instead of forcing every stream to finish in 3 seconds.

### SSE and Heartbeats

Example SSE body:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

: heartbeat

event: status
data: {"orderId":"O-42","state":"PROCESSING"}

: heartbeat

```

SSE may omit a terminating chunk for a long time because it is designed to keep delivering events. Lines beginning with `:` are comments and can serve as **heartbeats**.

Separate:

- **Stream setup deadline:** max time until connection/appropriate headers arrive.
- **Read idle timeout:** how long without bytes/events/heartbeats before treating the stream as lost.
- **Application progress timeout:** how long without a **useful business event** before flagging an app problem; heartbeats do not necessarily reset this timer.
- **Stream lifetime / renewal policy:** max lifespan for a streaming connection if needed, distinct from a "must read entire body" deadline.

For instance, a stream may send heartbeats every 10 seconds for 30 minutes while the order state never changes. **The connection may be alive**, yet the business rule "order must finish within 5 minutes" may have timed out. Those are two different levels of limits.

### Long Polling Differs from Endless Streaming

Long polling holds a request waiting for an event for a bounded period, then returns a response or instructs the client to send a new request. Limits on server-held requests, network idle, and the duration of the entire **polling chain** must be explicitly designed.

### Large File Downloads

For gigabyte-scale files, use an overall deadline suited to real network speeds, **minimum throughput**, read idle, `Range`/`206 Partial Content` support, and `ETag`/`If-Range` verification before resuming. Do not apply a 3-second timeout meant for small JSON to an entire large download.

## 11. Backpressure and Flow Control: No Bytes Is Not Always an Error

When sending a large response, the server may send faster than the client can process. **Backpressure** lets the consumer signal or exert pressure on the producer to slow down, avoiding unbounded data buffering in RAM.

Participating layers can include:

- **TCP receive window:** limits unconsumed bytes on the receiver.
- **HTTP/2/HTTP/3 stream flow control:** regulates data allowed in flight per stream and/or connection.
- **HTTP client stream API:** the program reads slowly or pauses consuming the response.
- **Application queue:** parser, decompressor, database, or end user cannot keep up.

A stream with no new bytes can result from a **hung server**, **network disruption**, **legitimate flow control/backpressure**, or a **client that paused reading**. Timeouts must therefore be placed at the right layer:

| Symptom | Approach |
|---|---|
| Server stops sending even though client is ready | Check response/read idle timeout |
| Client intentionally pauses stream to process | Do not assume server is broken |
| Slow downstream prevents gateway from reading upstream | Check gateway buffers, stream timeouts, and memory limits |
| Client reads bytes but parse/DB is too slow | Measure application processing, not just network idle |
| Stream stays open without business events | Use a separate **application progress deadline** |

### Timeouts Are Not a Substitute for Backpressure

If the server produces response data faster than the reader consumes it and relies only on timeouts to kill connections, the app can consume huge memory before timing out. Under heavy load, use **bounded queues, streaming parsers, byte limits, flow control, concurrency limits**, and suitable timeouts.

Conversely, if a client intentionally pauses reading for a few seconds to process a batch, an overly short proxy idle timeout can tear down the stream unexpectedly. Timeout design must balance **liveness**, **progress**, and legitimate backpressure behavior.

## 12. Slowloris, Slow Uploads, and Trickle Responses

Not only server responses can trickle. A client can also send a request very slowly, such as one request body byte every 900 ms. If the server only has **read idle = 1s** with no **overall request-receive deadline**, a client can hold a slot/connection for a long time without sending a complete request.

### Slow Headers and Slow Body

Two problem areas exist:

1. **Slow headers:** the sender delivers request headers very slowly. HTTP servers should bound header size and header receive time.
2. **Slow body:** request body or multipart upload drags at a low rate. Servers need byte limits, idle timeouts, minimum rates, or an overall deadline appropriate to the upload type.

A legitimate file upload over a mobile network can also be slow. **Do not set an overly short overall deadline** on all uploads and treat slow-network users as attacks. Classify endpoints:

- Small JSON/forms: relatively short total time limit, tight byte limit.
- Large file uploads: size limit, time/idle scaled to expected bandwidth, concurrent connection limits, and resume policies where supported.
- Streaming/live events: dedicated heartbeat rules and long-lived stream limits.

### Response Trickle

In the reverse direction, an upstream might trickle bytes to avoid violating the gateway's read idle timeout. This can be legitimate streaming or a sign of overload/abuse. An **overall deadline or minimum progress/throughput policy** prevents holding resources indefinitely on a finite response.

Example:

```text
Gateway read idle timeout: 2s
Upstream sends 1 byte every 1.5s
    → Idle timeout never fires
    → 10 KB takes hours if no other limit exists
```

Thus **liveness** (occasional bytes arriving) and **useful completion** (receiving the full result on time) are two separate criteria.

## 13. Server, Reverse Proxy, and Client Timeouts Are Not the Same

A real-world path:

```text
Browser
   │ HTTPS
   ▼
API Gateway / Reverse Proxy
   │ HTTP/1.1, HTTP/2, or HTTP/3 to upstream depending on config
   ▼
Application Server
   │
   ▼
Database or downstream service
```

Each participant can enforce **its own timeouts**:

| Party | Example limit type | When expired |
|---|---|---|
| Browser/client | Body read idle / total operation deadline | May abort and throw exception; may have no HTTP status |
| Gateway reading upstream response | Gap between consecutive reads from upstream | May close upstream, return `504` if error response can still be sent |
| Gateway sending response downstream | Wait for write readiness to client | May cut stream if client reads too slowly |
| App server reading request body | Read idle / header timeout / request body deadline | May return `408` or close connection depending on state |
| App server business processing | Handler/transaction/DB timeout | May return error response or cancel work |
| Database | Query/statement timeout | Usually DB error, not automatically HTTP `504` |

### Common Example in NGINX

Some reverse proxies like NGINX provide `proxy_read_timeout`. Under standard semantics, it bounds the **interval between two consecutive read operations from upstream**, **not** the total time to download the entire response. Similarly, `proxy_send_timeout` and `send_timeout` have specific scopes on the write side.

Configuration names differ across NGINX, Envoy, Apache, Spring, Netty, and versions. **Do not copy a "read timeout 60s" setting and assume it means a 60s end-to-end deadline**. Read the official documentation for your exact proxy and verify in a test environment.

### When the Gateway Has Already Sent Response Headers

If the gateway has already forwarded `HTTP/1.1 200 OK` and part of the body to the browser, and then upstream times out, the gateway **usually cannot change the already-sent status to `504`** within the same response. It may reset the connection/stream, causing the client to see:

- Initial status `200`;
- Stream/framing error while reading the body;
- JSON parse error due to truncated content.

Therefore **the initial status code alone does not prove complete data**. Gateway tracing and framing verification are necessary.

### When Do `408`, `504` Occur?

- `408 Request Timeout`: server did not receive the full request in time per HTTP semantics. It is **not** automatically the response when a client waits too long for a response.
- `504 Gateway Timeout`: gateway/proxy did not receive a timely response from upstream while acting as a gateway.
- `502 Bad Gateway`: upstream returned an invalid response or a situation occurred that the gateway classifies as such; not a synonym for timeout.
- `503 Service Unavailable`: usually expresses overload/maintenance or temporary unavailability; not automatically synonymous with idle byte loss.
- `499` in some proxy logs: **non-standard code** indicating the client closed the connection; not a standard HTTP status.

Record both **where the timeout occurred** and **what kind of timeout it was** during investigations, rather than storing only a generic HTTP code.

## 14. Java: Reading Body with `read timeout` Using `HttpURLConnection`

Java provides `HttpURLConnection.setReadTimeout(milliseconds)` to set a timeout when **reading data from the input stream** after connecting. This Java 11+ example illustrates a **local read timeout**, not a total deadline solution.

```java
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.SocketTimeoutException;
import java.net.URL;

public class HttpUrlConnectionReadTimeout {
    public static void main(String[] args) throws Exception {
        HttpURLConnection conn = (HttpURLConnection)
            new URL("https://api.example.test/reports/42")
                .openConnection();

        // Limit for new connect, not total response download limit.
        conn.setConnectTimeout(800);

        // Wait limit per blocking read operation, not total duration.
        conn.setReadTimeout(1000);
        conn.setRequestProperty("Accept", "application/json");

        long started = System.nanoTime();
        long byteCount = 0;

        try {
            int status = conn.getResponseCode();
            if (status != 200) {
                throw new IllegalStateException(
                    "Unexpected HTTP status: " + status
                );
            }

            try (InputStream input = conn.getInputStream()) {
                byte[] buffer = new byte[8192];
                int n;

                while ((n = input.read(buffer)) != -1) {
                    byteCount += n;
                    // Real app: enforce byte limit and handle body per type.
                    if (byteCount > 1_048_576) {
                        throw new IllegalStateException(
                            "Body exceeds 1 MiB"
                        );
                    }
                }
            }

            double elapsedMs =
                (System.nanoTime() - started) / 1_000_000.0;

            System.out.println(
                "Bytes=" + byteCount + ", elapsed=" + elapsedMs
            );
        } catch (SocketTimeoutException timeout) {
            System.err.println(
                "Read/connect activity timed out: " +
                timeout.getMessage()
            );
        } finally {
            conn.disconnect();
        }
    }
}
```

**How to read this example:**

- `setConnectTimeout(800)` bounds new connection establishment per API.
- `setReadTimeout(1000)` applies during blocking reads, including waiting for response data in related read operations; it does not guarantee the entire body completes in one second.
- If the server steadily sends a small amount of data before each read timeout, the loop can continue for a long time.
- `SocketTimeoutException` can occur in related I/O operations; inspect the **stack trace/cause and stage logs** to determine which phase timed out.
- `disconnect()` in `finally` helps release the connection when code finishes, but does not replace a deadline capable of interrupting a stuck read.
- The code only counts bytes without parsing JSON; the endpoint is an illustrative address.

This is an older API, but it clearly demonstrates **per-read timeout ≠ overall completion deadline**.

## 15. Java HttpClient 11+: Request Timeout and Reading `InputStream`

With `java.net.http.HttpClient`, two key APIs are:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(java.time.Duration.ofMillis(800))
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(java.net.URI.create(
        "https://api.example.test/reports/42"
    ))
    .timeout(java.time.Duration.ofSeconds(3))
    .GET()
    .build();
```

- `connectTimeout` governs **establishing a new connection**.
- `HttpRequest.timeout` sets **the request's timeout** per Java HttpClient semantics.
- The standard library does not provide separate builder setters named `readIdleTimeout` or `totalLogicalOperationDeadline` across application-level retries/requests.
- If a connection is reused, `connectTimeout` does not apply the way it does on a new connection.

### Response Body Handler Affects When the Caller Receives the Result

```java
HttpResponse<byte[]> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofByteArray()
);
```

With `ofByteArray()`, the handler collects the body into memory before returning `byte[]` to the caller. This works for **small, bounded** responses, but not for very large files without a size limit.

Conversely:

```java
HttpResponse<java.io.InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

try (java.io.InputStream body = response.body()) {
    // Body still must be read completely per contract.
    // Each body.read() can block.
    byte[] buffer = new byte[8192];
    while (body.read(buffer) != -1) {
        // Stream processing; do not assume done when send() returns.
    }
}
```

With `BodyHandlers.ofInputStream()`, `send()` can return while the stream still remains to be read **afterward**. **Do not treat `HttpRequest.timeout` as a guaranteed overall application deadline covering the stream-reading loop performed by the app after `send()` returns.** You need an external time budget and cancellation strategy suited to the tool/handler.

### Computing Remaining Deadline in Java

```java
import java.time.Duration;

long startedNanos = System.nanoTime();
long budgetNanos = Duration.ofSeconds(5).toNanos();

// Before each subsequent attempt/phase:
long elapsed = System.nanoTime() - startedNanos;
long remaining = budgetNanos - elapsed;

if (remaining <= 0) {
    throw new java.net.http.HttpTimeoutException(
        "Overall operation deadline exceeded"
    );
}

Duration attemptTimeout = Duration.ofNanos(remaining);
// Set attemptTimeout on the new request if enough processing margin remains.
```

**Important trap:** manually checking `remaining` **after each `InputStream.read()` cannot interrupt a `read()` call that is blocked indefinitely**. To cut off waits on time, combine library I/O timeouts, **stream cancellation** capable of unblocking reads, or a watchdog in a separate thread/scheduler. In standard systems, I/O cancellation and thread scheduling are **best effort**; never promise millisecond-exact guarantees.

### Choosing a Strategy for a Java Service

| Need | Design approach |
|---|---|
| Small JSON, single request | `HttpClient` request timeout, size limit, total elapsed check |
| Large streaming body | Stream via a library with idle timeout/cancellation and byte limits |
| Multiple requests/retries in one operation | One shared monotonic deadline, re-evaluating remaining before each attempt |
| Proxy/server with separate idle timeout | Align policies and instrument per hop |
| Strictly bounding parse/CPU too | Application-layer deadline and work-stopping/limiting mechanisms |

No single Java setting controls DNS/connect/TLS, all stream reads, parsers, retries, and all downstream calls **under one deadline** without application-level coordination.

## 16. JavaScript Fetch: Enforcing Read Idle and Overall Timeout Together

In browsers, `fetch()` accepts an `AbortSignal` to abort a request/stream. The Fetch API **has no universal `readTimeout` option**; we can build idle tracking on the stream if needed.

Example receiving a body **up to 1 MiB**, limiting the **entire operation to 5 seconds**, and **read silence to 1 second**:

```javascript
async function downloadWithLimits(
  url,
  { totalMs = 5000, idleMs = 1000, maxBytes = 1_048_576 } = {}
) {
  const controller = new AbortController();
  let idleTimer;

  // Measured from start of entire operation, including fetch + body read.
  const totalTimer = setTimeout(() => {
    controller.abort(new Error("overall timeout"));
  }, totalMs);

  function resetBodyIdle() {
    clearTimeout(idleTimer);
    idleTimer = setTimeout(() => {
      controller.abort(new Error("response body idle timeout"));
    }, idleMs);
  }

  try {
    const response = await fetch(url, {
      headers: { Accept: "application/octet-stream" },
      signal: controller.signal
    });

    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }

    // 204 has no body per HTTP semantics.
    if (response.status === 204) {
      return { bytes: 0, noContent: true };
    }

    if (!response.body) {
      throw new Error("Response has no readable body stream");
    }

    const reader = response.body.getReader();
    let received = 0;

    // Idle is measured from when body reading begins after response headers.
    resetBodyIdle();

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      received += value.byteLength;
      if (received > maxBytes) {
        controller.abort(new Error("response too large"));
        throw new Error("Body exceeds " + maxBytes + " bytes");
      }

      // Each chunk with progress resets read idle.
      resetBodyIdle();
    }

    return { bytes: received, noContent: false };
  } finally {
    clearTimeout(idleTimer);
    clearTimeout(totalTimer);
  }
}
```

This example illustrates the two timers:

- **Total timer** starts before `fetch()`, covering DNS/connect/TLS, header wait, and body reading within the event loop.
- **Idle timer** starts only once a response body stream exists and resets whenever `reader.read()` yields a chunk.
- An upstream trickling a few bytes steadily can pass the idle check, but **cannot exceed the total timer** when cancellation is enforced properly.
- `response.ok` may be true on status `200`, yet the body is still incomplete. The promise resolves only after the read loop ends.
- `204` is handled separately; it is not JSON `null` or an empty error body.

Limitations of the example:

1. JavaScript timers and `AbortController` are not **real-time** schedulers; if the tab/worker is suspended or the main thread is blocked by synchronous work, firing may be delayed.
2. Abort **does not prove the server stopped working** or rolled back a transaction.
3. Idle is measured per **chunk from Fetch**, not necessarily per TCP packet/HTTP frame.
4. When converting a byte stream to JSON or decompressing in the app, account for parsing time, decompressed length, and schema validation per contract.
5. The example shows no progress UI; apps can add callbacks as needed, but should not log sensitive content.

### If You Only Need a Deadline Without Custom Idle

In supported environments, you can write:

```javascript
const signal = AbortSignal.timeout(5000);

const response = await fetch("/api/orders/42", { signal });
if (!response.ok) throw new Error("HTTP " + response.status);

const data = await response.json();
```

`AbortSignal.timeout` can generally abort body reading tied to the request as well, but it is **not a timeout for synchronous computation** running after the body has been read. It also does not replace properly handling `204`/`304`, checking `Content-Type`, or managing retries under a deadline.

## 17. `curl`: Distinguishing Total Transfer Time from Overly Slow Speed

`curl` has useful options:

- `--connect-timeout`: bounds the connection establishment phase per curl semantics.
- `--max-time`: limits the duration of **a single transfer**.
- `--speed-limit` and `--speed-time`: detect **transfer speed dropping too low over a specified interval**, rather than an exact "per-read socket idle timeout".
- `-w/--write-out`: outputs timing milestones, status, and byte counts.
- `--retry`: issues extra attempts/backoff; you must track the overall budget outside individual transfers.

Example:

```bash
curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 5 \
  --speed-limit 100 \
  --speed-time 2 \
  --output /dev/null \
  --write-out 'first_byte=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download} code=%{http_code}\n' \
  'https://api.example.test/reports/42'
```

Illustrative meaning:

- If unable to connect within 1 second per curl semantics, the connection may time out.
- If the transfer lasts longer than 5 seconds, `--max-time` stops it, **even if bytes are still arriving**.
- If the transfer speed stays below 100 bytes/second for the duration applied by `--speed-time`, curl may abort the transfer early.
- `time_starttransfer` and `time_total` measure **cumulative timestamps from the start**; their difference suggests body download time, not two independent durations to sum.
- When curl returns exit code **28**, that is **curl's timeout error**, not HTTP status `28`.

**Warning:** low-speed limits are not identical to "zero bytes for exactly 2 seconds". For example, a server sending 1 byte per second does not trip a 2-second idle check yet still qualifies as **too slow** against a 100 bytes/second threshold. For APIs with a long server wait where no data moves, weigh low-speed settings carefully to avoid prematurely killing valid requests.

### Redirects and Retries Alter Total Time

```bash
curl --location \
  --max-redirs 3 \
  --connect-timeout 1 \
  --max-time 5 \
  --output /dev/null \
  'https://api.example.test/reports/42'
```

This is a single transfer that can include redirects; observe the redirect count and the tool's total timing. When using `--retry`, `--max-time` should not be interpreted as an **end-to-end deadline covering all attempts plus backoff**. Curl also has `--retry-max-time` with its own semantics, but to guarantee an overall deadline on a multi-retry logical operation, the caller must govern the whole process.

The host `api.example.test` is purely illustrative. Do not use slow-stream tests to load real services without authorization.

## 18. Retries, Deadlines, and Uncertain Outcomes

If the response body times out after the server received the request, the client might observe:

- Received `200` response headers, but body is missing;
- Or never received any response;
- Or gateway sent `504` instead of the upstream response.

In any of those cases, **you cannot deduce that the server did not execute the business operation**.

Example client sends:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"amountMinor":1999,"currency":"USD"}
```

The server commits the transaction and then the response is lost or the response stream times out. If the client blindly retries `POST`, it can create a duplicate transaction.

### Checklist Before Retrying

1. **Does the method have idempotent semantics?** `GET` and `HEAD` are generally safer to retry in this context; `POST` creating resources needs an explicit contract.
2. **Does the server support an idempotency key or status lookup?** Adding a header that the server does not enforce does not prevent duplicates.
3. **Is the error likely transient?** Parse/schema errors are rarely fixed by resending the identical body.
4. **How much overall operation budget remains?** Retries + backoff must not reset the total deadline.
5. **Will retrying worsen overload?** Cap attempts, use backoff with jitter, and enforce rate/concurrency limits.
6. **Was part of the body already received?** Never arbitrarily stitch together two partial JSON responses from different attempts.

### A Budget-Compliant Retry Timeline

```text
Total budget: 5,000 ms

Attempt 1:
  headers received:    t=500 ms
  partial body read:   t=1,200 ms
  read idle timeout:   t=2,200 ms

Backoff:               200 ms
Attempt 2 starts:      t=2,400 ms
Remaining:             2,600 ms (before margin)
Shared deadline:       t=5,000 ms
```

Attempt 2 **does not get a fresh 5 seconds**. If the full body has not finished downloading by t=5,000 ms, the operation still exceeds the overall deadline even if Attempt 2 never hit its idle timeout.

## 19. Caching, Content Negotiation, and Complete Bodies

Other HTTP mechanisms also affect how "finished reading" is determined:

### Caching and `304 Not Modified`

The client performs a conditional GET:

```http
GET /products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "v7"
Accept: application/json
```

The server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "v7"
```

`304` **has no new body** to download. If the cache holds a valid representation, the client uses the stored representation per HTTP caching rules. Do not wait on a JSON body for `304` until read timeout expires.

### `Accept-Encoding` and Content Coding

Client sends `Accept-Encoding: gzip`; server returns `Content-Encoding: gzip`. The decompressor may process bytes after network reading finishes or in streaming mode. **Network progress does not mean the parser is finished**; conversely, the network may stop receiving bytes because the full body arrived while CPU is still decompressing/validating.

### Redirects

After a `302` response, the client may connect to a different URL, go through DNS/TLS again, and download a new body. If the overall deadline is 5 seconds, the entire redirect chain must share the budget; do not grant a fresh **full completion budget** to the target host.

### Range Downloads

With a `206 Partial Content` response, only one **byte range** is sent. "Read complete" means completing the range the client requested and verifying relevant metadata, not the entire original file. When assembling ranges/resuming, you need `Content-Range`, validators like `ETag`/`If-Range`, and consistent data validation policies.

## 20. Observation and Diagnosis Procedure

When users report "the API hangs at the read step", check sequentially:

1. **Is there an HTTP response yet?** If no headers arrived, examine DNS/connect/TLS, response wait, and overall deadline. If headers arrived, examine body read and parse.
2. **Do the status and method permit a body?** `HEAD`, `204`, and `304` do not require reading a body.
3. **Has the body been completely framed?** Compare `Content-Length`, chunked terminator, end-of-stream, or stream reset per HTTP version.
4. **When did the last byte progress happen?** That is the read idle signal. Distinguish it from application-layer progress events.
5. **How much total time has elapsed?** Measure from one operation start with a monotonic clock, including retries, redirects, downloads, and parsing.
6. **Is there backpressure or flow control?** The client/proxy may simply not be ready to read/write rather than the server actually hanging.
7. **Is body compression active?** Are measured bytes pre- or post-decompression? Are decompression bomb limits enforced?
8. **Which hop is slow?** Correlate client timing, gateway logs, server spans, and downstream traces; do not sum nested durations.
9. **Which timeout actually fired?** Socket read, read idle, response headers, upstream gateway, or overall operation?
10. **Were side effects committed?** Before retrying a POST/payment, check idempotency or reconcile state.

### Suggested Log/Metric Fields

```text
operation=downloadReport
request_method=GET
route=/reports/{id}
http_status=200
content_type=application/pdf
bytes_received=65536
body_complete=false
stage=response_body_read
elapsed_ms=3000
time_since_last_byte_ms=400
limit_kind=overall_deadline
attempt=1
trace_id=...
```

These fields are an **illustrative log schema**, not HTTP headers. The example shows **overall deadline** expiring while the last byte arrived just 400 ms earlier: this is **not an idle timeout**.

Also track:

- `time_to_first_byte`, `body_download_duration`, `time_to_full_parse`;
- `bytes_received`, throughput, and body percentage if length is known;
- `read_idle_timeouts` separate from `overall_deadline_exceeded`;
- `http_408`, `http_504`, `client_abort`, stream resets, premature EOF;
- `p50/p95/p99` broken down by route, body size, protocol, network, and client version;
- connection reuse, HTTP/2/3 stream counts, gateway buffering, and downstream duration.

Never log raw cookies/tokens, sensitive bodies, or URLs containing secrets. Properly granular per-phase metrics are usually far more helpful than logging entire payloads.

## 21. Common Design Mistakes

| Mistake | Why it fails | Right approach |
|---|---|---|
| Setting only a 1-second socket read timeout | Each read can receive 1 byte before timeout | Add an overall deadline and progress limits |
| Treating SSE heartbeats as business completion | Channel is alive yet lacks useful events | Separate application progress deadline |
| Assuming `200 OK` means complete body | Headers can arrive before body or stream can drop | Verify framing and full parse |
| Using keep-alive timeout as body timeout | Keep-alive usually applies between requests | Configure active stream/read idle separately |
| Disabling TLS verification to "fix read timeout" | Wrong layer, loses authentication | Diagnose TLS separately |
| Using read idle as a 5-second file download cap | Trickle responses can drag on | Overall completion deadline/throughput policy |
| Starting deadline only when headers arrive | Ignores DNS/TLS/upload/server wait | Measure from operation start |
| Resetting deadline after redirect/retry | Total wait exceeds SLA | One shared deadline |
| Raising timeouts everywhere due to `504` | Obscures which hop timed out | Trace upstream/downstream |
| Treating request cancel as rollback | Backend may have committed | Idempotency/state reconciliation |
| Parsing truncated JSON as a successful response | Invalid or incomplete data | Verify stream completeness |
| Limiting only compressed bytes | Decompression can expand enormously | Limits after decompression and in parser |
| Confusing valid backpressure with server hang | Kills streams unnecessarily | Measure consumer readiness and flow control |
| Calling `Response.json()` after `204` | No body exists to parse | Check status first |
| Putting per-hop timeouts without propagating budget | Multiple hops hold resources after caller abandons | Propagate remaining budget + local max |

## 22. Self-Check Exercises

**Question 1.** Server sends 1 byte every 900 ms. Client sets a 1-second read idle timeout with no total deadline. Is the response guaranteed to end within 1 second?

**Answer:** No. If data arrives before each idle expiry, the timer resets and the response can drag on arbitrarily. An overall deadline or minimum throughput is needed if business logic requires it.

**Question 2.** A `200 OK` response sends headers at t=200ms and finishes sending the body at t=6s. Does a UI needing JSON before 3s meet its deadline?

**Answer:** No. The UI needs the complete body to parse; early headers are insufficient.

**Question 3.** Does `Socket.setSoTimeout(1000)` in Java limit total time to download 1 MB to one second?

**Answer:** No. It bounds blocking read calls per the API, not total body download duration. Successful reads can string together far longer.

**Question 4.** Distinguish read idle timeout from HTTP keep-alive idle timeout.

**Answer:** Read idle monitors lack of data while actively reading a response/request. Keep-alive idle typically manages idle connections between requests.

**Question 5.** Response uses `Content-Length: 1000`, but the connection closes after 400 bytes. Can it be considered fully read?

**Answer:** No. The body is incomplete per framing; handle a transport error rather than parsing/saving it as complete data.

**Question 6.** In HTTP/2, does receiving one DATA frame mean the JSON document is complete?

**Answer:** No. A DATA frame is a transport unit; body completion depends on end-of-stream/framing, and JSON can be split across multiple frames.

**Question 7.** SSE keeps sending heartbeats every 10 seconds, yet no result event arrives for 10 minutes. Can connection idle and business deadline differ?

**Answer:** Yes. Heartbeats detect whether the channel is alive; business logic can enforce a separate progress deadline for useful results.

**Question 8.** Once `HttpClient.send(...BodyHandlers.ofInputStream())` returns, has the caller definitely finished reading the body?

**Answer:** No. The caller still has to read the `InputStream` and manage deadlines/cancellation appropriately.

**Question 9.** Is `curl --speed-limit 100 --speed-time 2` the same as a strict 2-second read idle timeout?

**Answer:** No. It monitors transfer speeds below a threshold, not strictly zero bytes over an interval. Use the tool's actual semantics.

**Question 10.** Client sees `504 Gateway Timeout` after receiving an HTTPS response from the gateway. Must the error be in client read idle?

**Answer:** No. The gateway may have timed out waiting on upstream; check gateway logs/traces to identify the exact phase.

**Question 11.** After a timeout on `POST /payments`, is it safe to resend the same body immediately?

**Answer:** Not automatically. The server may have committed. You need idempotency semantics or state reconciliation before retrying.

**Question 12.** If the body finished arriving at t=2.8s, but JSON parsing and validation finished at t=3.2s, did the operation meet a 3s overall deadline?

**Answer:** No, if the **business completion point** is defined as parsing/validation complete. The deadline must cover through usable results.

**Question 13.** Does `304 Not Modified` require waiting for a JSON body?

**Answer:** No. `304` carries no new body; the client/cache uses the stored representation if valid per HTTP caching rules.

**Question 14.** Bytes stop arriving because the client paused reading to process a batch. Can you conclude the server failed?

**Answer:** No. Backpressure/flow control can legitimately pause stream progress; inspect the receiver side as well, not only the sender.

**Question 15.** Logs show `time_since_last_byte=400ms`, `elapsed=3000ms`, and error `overall_deadline`. Was this a 1-second read idle timeout?

**Answer:** No. The last byte arrived only 400 ms ago, so the 1s idle had not expired. The error occurred because the 3-second **overall completion deadline** was reached.

## Key Takeaways

- **Read timeout** typically limits **one blocking read operation**; **read idle timeout** limits **intervals without progress**; and **overall completion deadline** limits **the entire operation through a usable result**.
- A stream trickling **a few bytes steadily** can evade read idle indefinitely, but **must not bypass the overall deadline** of a finite response.
- Early response headers or `200 OK` do not prove the entire body was received. Respect `Content-Length`, chunked/end-of-stream, and transport errors of the active HTTP version.
- For **SSE/long-lived streams**, separate **connection liveness**, **heartbeats**, **business progress**, and **stream lifetime**. Do not force an unbounded stream to "finish reading" like regular JSON.
- **Client, proxy, and backend can have different timeouts.** `408`, `504`, and local exceptions are distinct signals; cancellation does not guarantee rollback.
- Measure using a **monotonic clock**, share one deadline across DNS/TLS, retries, redirects, body reading, and parsing. Combine **byte/throughput limits, backpressure, tracing, and idempotency** per business needs.

### References

- [RFC 9110 — HTTP Semantics: message content, 408, 504, idempotency, and statuses](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching and 304 Not Modified](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1 message framing and chunked transfer coding](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 streams and flow control](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [Java SE 17 — Socket.setSoTimeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/Socket.html#setSoTimeout(int))
- [Java SE 17 — HttpURLConnection.setReadTimeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLConnection.html#setReadTimeout(int))
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [MDN — Server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)
- [curl — manpage: --max-time, --speed-limit, --speed-time](https://curl.se/docs/manpage.html)
- [NGINX — ngx_http_proxy_module: proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
