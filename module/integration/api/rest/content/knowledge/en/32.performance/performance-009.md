# Streaming, Request Cancellation, and Early Resource Release

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **buffered** from **streaming** responses in REST APIs; choose among file downloads, NDJSON, Server-Sent Events (SSE), or async job-tracking resources per requirement.
- Understand **time to first byte (TTFB)**, time to first useful item, backpressure, proxy buffering, and HTTP protocol limits.
- Use `fetch`, `ReadableStream`, and `AbortController` to consume and cancel a streaming response in the browser.
- Implement streaming with **Spring MVC** and **Spring WebFlux**, and identify when files, HTTP connections, cursors, and subscriptions must close.
- Distinguish **client disconnect**, **server-side work cancellation**, and **business compensation**; never equate network cancellation with transaction rollback.
- Test mid-stream cancellation, timeouts, errors after headers commit, resource release, and impacts on throughput and p95/p99.

## 1. Why Does an API Need Streaming?

Suppose an application exports a 300,000-row report. The typical buffered approach:

```java
List<ReportRow> rows = repository.findEverything();
byte[] file = renderReport(rows);
return ResponseEntity.ok(file);
```

Risks that arise:

- All rows and the rendered file must fit in RAM before sending, spiking heap usage, GC, and `OutOfMemoryError` risk.
- Users stare at a loading spinner until nearly all work completes.
- If a user closes the tab after a few seconds, the service may keep reading the database, building the file, or calling downstreams needlessly.
- When many users export simultaneously, buffered memory and held workers/connections scale with concurrent requests.

**Streaming** transmits data incrementally as it becomes ready, typically using bounded buffers instead of materializing the full result first. APIs still need pagination, quotas, timeouts, and concurrency caps: streaming **never turns a slow query into a cheap query**.

### Two Data-Transfer Directions

| Direction | Examples | Concerns to address |
| --- | --- | --- |
| **Response streaming**: server → client | Large file downloads, NDJSON, SSE | Backpressure, client disconnects, flushing, closing data sources |
| **Request streaming**: client → server | File uploads, multipart payloads | Size caps, incremental reads, upload cancellation, temp-file cleanup |

This lesson focuses on REST API **response streaming** with Java/Spring; the same cancellation and cleanup principles apply to uploads and WebSockets.

## 2. What Does "Faster" Mean?

Distinguish these measurements:

- **TTFB**: elapsed time from when the client initiates the request until the first response byte arrives.
- **Time to first useful item**: time until the first complete record or event arrives that the UI can render.
- **Total response time**: time until the full response body finishes transferring.
- **Throughput**: bytes or records processed per second.
- **In-flight resource cost**: connections, threads, cursors, file handles, heap buffers, and subscriptions held open while the stream runs.

Streaming can improve TTFB or time to first useful item when the source produces data incrementally. However, if SQL must execute a huge sort before yielding row one, **the server may have no bytes to send early**. Total speed still depends on the database, serializer, TLS, network, and client read speed.

Example with 500 MiB of data and a 32 KiB buffer: instead of holding 500 MiB in one `byte[]`, an implementation reusing a buffer may hold roughly 32 KiB for **that stream's copy buffer**. This excludes JDBC driver, codec, container, TLS, proxy, and lower-layer buffers. With 1,000 concurrent streams, each open stream still consumes substantial resources.

### Applications Have No Fixed Network Chunk Boundaries

HTTP sends bytes in chunks, yet **network chunk boundaries need not match record boundaries**:

- Over HTTP/1.1, servers may use `Transfer-Encoding: chunked` when `Content-Length` is unknown upfront.
- HTTP/2 and HTTP/3 transport data in frames and never use HTTP/1.1 chunked transfer coding.
- TCP segments, HTTP frames, gzip, and proxies can split or coalesce bytes arbitrarily.
- JavaScript reading a `ReadableStream` may receive half a JSON object, multiple JSON lines at once, or a UTF-8 character split across two reads.

Therefore, **application-layer protocols must define their own framing**, such as newline delimiters in NDJSON or blank lines in SSE. One `reader.read()` call **does not** correspond to one domain item.

## 3. Choosing the Right Streaming Protocol

| Format | `Content-Type` | Best suited for | Notes |
| --- | --- | --- | --- |
| File/binary | `application/octet-stream`, PDF, CSV... | Large downloads preserving byte order | Do not assume size or resumability unless contracted |
| **NDJSON** | `application/x-ndjson` | Incrementally exported record lists, one JSON object per line | Clients must handle partial lines and mid-stream failures |
| **SSE** | `text/event-stream` | Progress updates, unidirectional server → browser events | `EventSource` auto-reconnects; define event IDs, heartbeats, auth |
| Multipart stream | `multipart/mixed` | Multiple parts with distinct metadata | Complex client parsing; requires proper boundaries |
| WebSocket | Dedicated upgrade/handshake protocol | Continuous bidirectional messaging | Outside standard REST request/response semantics |
| **202 + operation resource** | JSON | Jobs that continue after the user leaves the page | Poll via `GET /api/operations/{id}` without tying progress to one socket |

Choose streaming when **receivers need data incrementally** or payloads are large enough that full buffering is harmful. Choose `202 Accepted` plus a progress resource when tasks take long, must survive client disconnects, need explicit retries/cancellations, or require durable final state. You can combine them: `POST` returns `202`, then SSE streams operation progress.

### 3.1. NDJSON over HTTP

Request:

```http
GET /api/reports/r-42/rows HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/x-ndjson
```

Response (the body below shows **logical lines**, omitting HTTP wire framing bytes):

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson; charset=utf-8
Cache-Control: private, no-store
X-Content-Type-Options: nosniff

{"row":1,"sku":"keyboard-01","quantity":2}
{"row":2,"sku":"mouse-03","quantity":1}
{"row":3,"sku":"monitor-07","quantity":4}
```

Each complete line is one JSON value; newlines **inside strings** must be JSON-escaped. When reading, clients buffer partial lines, cap maximum line length, and handle parse errors. A single huge JSON array `[{...},{...}]` is harder to consume incrementally without a streaming JSON parser.

### 3.2. SSE for Progress Over Time

```http
GET /api/operations/op-81/events HTTP/1.1
Host: api.example.com
Accept: text/event-stream
```

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache
X-Accel-Buffering: no

id: 101
event: progress
data: {"percent":20,"stage":"READING"}

: heartbeat

id: 102
event: progress
data: {"percent":75,"stage":"WRITING"}

id: 103
event: completed
data: {"resultUrl":"/api/reports/r-42"}

```

A blank line terminates each SSE event; lines starting with `:` are comments, commonly used as heartbeats. `X-Accel-Buffering: no` guides Nginx when configured; it is **not a universal standard HTTP header controlling all reverse proxies**.

When `id` is set and native `EventSource` reconnects, browsers may send `Last-Event-ID`. **Servers should only promise event replay if backed by an actual event store or durable resume mechanism.** The `id` field alone does not prevent missed events. For progress feeds where intermediate ticks are expendable, let clients query current state via `GET` after reconnecting.

## 4. Canceling Streaming Responses in the Browser

Browsers can stop reading a response when the user navigates away, clicks "Stop", or hits a timeout. `AbortController` propagates abort signals to `fetch` and body reads:

```javascript
const controller = new AbortController();

async function downloadPreview() {
  const response = await fetch("/api/reports/r-42/rows", {
    headers: { Accept: "application/x-ndjson" },
    signal: controller.signal
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  if (!response.body) {
    throw new Error("Browser does not provide a streaming body");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let pending = "";

  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;

      pending += decoder.decode(value, { stream: true });

      let separator;
      while ((separator = pending.indexOf("\n")) !== -1) {
        const line = pending.slice(0, separator).trim();
        pending = pending.slice(separator + 1);
        if (line) handleRow(JSON.parse(line));
      }

      if (pending.length > 1024 * 1024) {
        throw new Error("NDJSON row too large");
      }
    }

    pending += decoder.decode(); // Flush any trailing incomplete UTF-8 sequence.
    if (pending.trim()) handleRow(JSON.parse(pending));
  } catch (error) {
    if (controller.signal.aborted) return;
    throw error;
  } finally {
    // Cancel the body if the consumer stops before stream completion.
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

document.querySelector("#stop").addEventListener("click", () => {
  controller.abort();
});
```

This is an illustrative example; define `handleRow`, UI structures, and application exception handling. `reader.read()` yields **arbitrary byte chunks**; `TextDecoder.decode(..., {stream:true})` handles UTF-8 code points split across chunks. In production, enforce caps on **each completed line** (not only `pending`), total record count, total bytes, and client deadlines so a single large chunk full of valid lines cannot bypass limits.

`AbortController.abort()` tells the browser to abandon the request/response and normally closes/cancels the network stream. However, it **is not a transaction rollback** and **does not guarantee** server logic stops immediately. A proxy may have buffered ahead, an SQL query may still be running, or a side effect may already have committed.

### When to Call `reader.cancel()`?

`reader.cancel()` signals that the consumer no longer wants data from the `ReadableStream`. `AbortController.abort()` controls both the `fetch` request and its body. Using both is fine; never assume either automatically aborts every backend task or immediately closes every downstream socket. Exiting the JavaScript loop without canceling or aborting can let the browser keep reading/buffering or hold the connection open longer.

For timeouts, reuse the same controller:

```javascript
const controller = new AbortController();
const timeoutId = setTimeout(() => controller.abort(), 15_000);

try {
  await consumeReport({ signal: controller.signal });
} finally {
  clearTimeout(timeoutId);
}
```

`consumeReport` accepts and passes `signal` to `fetch`/streams. This is a **client-side deadline**; it never replaces server-side HTTP client, DB, or worker timeouts.

### SSE via EventSource Differs from Fetch Streaming

```javascript
const events = new EventSource("/api/operations/op-81/events");

events.addEventListener("progress", event => {
  updateProgress(JSON.parse(event.data));
});

events.addEventListener("completed", event => {
  showResult(JSON.parse(event.data));
  events.close();
});

function stopWatching() {
  events.close();
}
```

`EventSource.close()` stops listening and prevents automatic reconnects on that instance. Native `EventSource` **does not allow arbitrary `Authorization` headers** in its constructor. With session cookies, use same-origin URLs or `new EventSource(url, { withCredentials: true })` for credentialed CORS when cookie policies permit; configure server CORS, CSRF, and auth accordingly. Avoid placing bearer tokens in query strings because URLs leak into access logs, browser history, `Referer` headers, and monitoring tools. If Bearer headers are mandatory, use a `fetch`-based SSE client supporting headers or poll an operation resource.

## 5. What Actually Happens When a Client Closes the Connection?

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Proxy/Gateway
    participant A as Spring API
    participant D as DB/Downstream
    B->>P: GET /api/reports/r-42/rows
    P->>A: Forward request
    A->>D: Open cursor/stream
    D-->>A: Incremental data
    A-->>P: Write byte chunks
    P-->>B: Deliver data
    Note over B: User clicks Stop
    B-xP: Abort/close
    Note over P,A: Close signal may arrive late
    P-xA: Close upstream if proxy propagates
    A-->>A: write() fails or publisher receives cancel
    A->>D: Close cursor/connection, stop reading
```

Cancellation can surface as an `IOException` on `write()`, a Reactive Streams `CANCEL` signal, `onError`/`onCompletion` callbacks, or container timeouts. Under network partitions, the server may **not notice immediately** until it tries writing bytes. If a worker is blocked on a slow synchronous call, client disconnect may not interrupt that call immediately.

Follow this sequence:

1. **Enforce bounds before starting:** authentication, authorization, concurrency budgets, rate limits, timeouts, and expected response size/duration.
2. **Propagate cancellation where supported:** stop publishers, DB reads, downstream calls, or workers via supported APIs; apply separate timeouts to blocking steps.
3. **Release in `finally` / try-with-resources or lifecycle hooks:** close file streams, cursors, connections, subscriptions, and owned buffers.
4. **Record clear outcomes:** distinguish completed, client canceled, server timeout, and upstream errors where signals allow; never label every `IOException` as "client fault".
5. **Reconcile business state:** if side effects already committed, undo only via valid cancellation operations/compensation; never assume socket closure triggers rollback.

**An HTTP request can "succeed" in logs with `200` yet have a truncated body.** Clients must verify protocol completion, checksums/lengths, or terminal markers when data integrity matters. Servers cannot change status to `500` after response headers commit.

## 6. Spring MVC: `StreamingResponseBody` and Try-With-Resources

Servlet-stack Spring MVC can return `StreamingResponseBody` to write incrementally to `OutputStream` instead of building a giant `byte[]`. Example authorized CSV download endpoint:

```java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

@RestController
@RequestMapping("/api/reports")
class ReportDownloadController {
    private final ReportStorage storage;

    ReportDownloadController(ReportStorage storage) {
        this.storage = storage;
    }

    @GetMapping(value = "/{id}/download", produces = "text/csv")
    ResponseEntity<StreamingResponseBody> download(
            @PathVariable String id, Authentication authentication) {

        // Authenticate, authorize, and verify existence BEFORE writing body.
        ReportFile file = storage.findAuthorized(
            id, authentication.getName());

        StreamingResponseBody stream = output -> {
            // InputStream closes even if write() throws IOException.
            try (InputStream input = storage.openStream(file)) {
                byte[] buffer = new byte[32 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    output.write(buffer, 0, count);
                }
                output.flush();
            }
        };

        return ResponseEntity.ok()
            .contentType(new MediaType("text", "csv", StandardCharsets.UTF_8))
            .header(HttpHeaders.CONTENT_DISPOSITION,
                "attachment; filename=\"report.csv\"")
            .cacheControl(CacheControl.noStore())
            .header("X-Content-Type-Options", "nosniff")
            .body(stream);
    }
}
```

`ReportStorage` and `ReportFile` are illustrative domain types to implement. `findAuthorized` must check **read permission on the specific resource**, not just whether the user is logged in. The filename header is fixed here; if derived from user data, sanitize/encode per `Content-Disposition` rules and prevent header injection.

Key points:

- `storage.openStream(file)` executes when streaming begins; `try-with-resources` closes the source upon EOF, `write()` failures, or other exceptions.
- **Do not manually close** `output` (owned by the servlet container), and do not close `InputStream` outside before the callback runs.
- For large pre-existing files, static resource serving or sendfile mechanisms may outperform Java copy loops. For dynamically generated streams, streaming callbacks offer more flexibility.
- When clients read slowly, `output.write(...)` can block; that provides **byte-level backpressure**, yet occupies the worker thread in a blocking model.
- If `input.read(...)` hangs on slow storage, client aborts will not necessarily stop the read immediately. Set timeouts and cancellation at the storage/HTTP client layer.
- If a row/file fails after bytes were flushed, the backend can only close or mark the stream failed per application protocol—it cannot change a committed `200` into `500`.

### Protecting the Thread Pool Used for Streaming

`StreamingResponseBody` uses Spring MVC's async support. Do not mistake "async" for "uses no threads": copying from `InputStream` to `OutputStream` occupies a worker thread for the download duration. Configure a bounded executor:

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.web.servlet.config.annotation.AsyncSupportConfigurer;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class MvcStreamingConfig {
    @Bean("mvcStreamingExecutor")
    ThreadPoolTaskExecutor mvcStreamingExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("http-stream-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        executor.initialize();
        return executor;
    }

    @Bean
    WebMvcConfigurer configureMvcStreaming(
            @Qualifier("mvcStreamingExecutor")
            AsyncTaskExecutor executor) {
        return new WebMvcConfigurer() {
            @Override
            public void configureAsyncSupport(
                    AsyncSupportConfigurer configurer) {
                configurer.setTaskExecutor(executor);
                configurer.setDefaultTimeout(60_000L);
            }
        };
    }
}
```

The `8/16/32` numbers merely illustrate a bounded pool, **not** universal tuning. `AsyncSupportConfigurer` applies globally across Spring MVC async endpoints, so assess effects on other async handlers. When slots and queue fill up, enforce **admission control** and handle rejections cleanly—returning `503 Service Unavailable` intentionally before body commit rather than an ambiguous `500`.

`setDefaultTimeout(60_000L)` sets the MVC async processing timeout, yet does not automatically interrupt every JDBC or file read at 60 seconds sharp. Configure connect, read, SQL statement, overall deadline, and downstream cancellation timeouts separately. Long-lived SSE streams require distinct timeouts, heartbeats, and lifecycle cleanup.

### Do Not Return `202` When Only Queuing Streams in RAM

`GET /api/reports/{id}/download` serves an existing resource and can return `200` and start streaming. If `POST /api/reports` computes a multi-minute report, **persist the job durably** and return `202` with `Location` to track progress. Never keep an HTTP request open indefinitely, and never return `202` after dropping a task into an unrecoverable in-memory queue.

## 7. Spring MVC: `SseEmitter` Lifecycle

In Spring MVC, `SseEmitter` emits SSE events incrementally. With an internal `Flux<ProgressUpdate>` source:

```java
import java.io.IOException;
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;
import reactor.core.Disposable;

@RestController
class ProgressSseController {
    private final ProgressService progressService;

    ProgressSseController(ProgressService progressService) {
        this.progressService = progressService;
    }

    @GetMapping(value = "/api/operations/{id}/events",
                produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    SseEmitter events(
            @PathVariable UUID id, Authentication authentication) {

        progressService.checkCanRead(id, authentication.getName());
        SseEmitter emitter = new SseEmitter(60_000L);

        Disposable subscription = progressService.events(id)
            .subscribe(progress -> {
                try {
                    emitter.send(SseEmitter.event()
                        .id(progress.eventId())
                        .name("progress")
                        .data(progress));
                } catch (IOException sendFailure) {
                    emitter.completeWithError(sendFailure);
                }
            }, emitter::completeWithError, emitter::complete);

        emitter.onCompletion(subscription::dispose);
        emitter.onTimeout(() -> {
            subscription.dispose();
            emitter.complete();
        });
        emitter.onError(error -> subscription.dispose());
        return emitter;
    }
}
```

This assumes `ProgressService.events(id)` returns a stream that halts when `subscription.dispose()` runs and the referenced methods exist. Watch out for **races** between registering callbacks and fast-completing publishers: production code should attach lifecycle handlers before subscribing, manage the `Disposable` atomically, and handle emitter completion during setup. `emitter.send(...)` can block; if the `Flux` emits on a Netty event loop or sensitive thread, offload blocking writes to a bounded executor or use native WebFlux streaming to avoid blocking event loops.

Never let subscriptions keep producing work after clients disconnect. `onCompletion` fires after normal completion, timeouts, or errors; `onTimeout` and `onError` initiate early cleanup per path. When the source is Kafka, a message broker, a DB listener, or a manual callback registry, `dispose()` itself must invoke real **unsubscribe/close** actions—dropping a Java reference alone will not stop a broker consumer.

For SSE, account for browser auto-reconnects: servers may receive overlapping subscriptions on flaky networks. Enforce per-user/operation quotas, appropriate heartbeats, and replay/resume rules to prevent duplicate side effects or leaks. Never emit events carrying tokens, payment secrets, or unauthorized user fields.

## 8. Spring WebFlux: Cancellation and Resource Ownership

WebFlux/Reactor reacts natively to Reactive Streams `CANCEL` signals. A minimal SSE endpoint:

```java
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

@RestController
class ReactiveProgressController {
    private final ReactiveProgressService progressService;

    ReactiveProgressController(ReactiveProgressService progressService) {
        this.progressService = progressService;
    }

    @GetMapping(value = "/api/operations/{id}/events",
                produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<ServerSentEvent<ProgressUpdate>> events(
            @PathVariable UUID id, Authentication authentication) {

        return progressService.listenAuthorized(id, authentication)
            .map(progress -> ServerSentEvent.<ProgressUpdate>builder()
                .id(progress.eventId())
                .event(progress.terminal() ? "completed" : "progress")
                .data(progress)
                .build())
            .doFinally(signal -> {
                if (signal == SignalType.CANCEL) {
                    recordCanceledStream();
                } else {
                    recordTerminatedStream(signal);
                }
            });
    }
}
```

`ReactiveProgressService`, `ProgressUpdate`, and metric helpers are illustrative. `listenAuthorized` must verify operation read authorization and return a publisher tied to subscription lifecycle. `doFinally` helps observe `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`, **yet logging metrics inside callbacks does not automatically close resources held outside the publisher**.

### Resource Ownership with `using` / `usingWhen`

When a subscription opens its own connection, file, or stream, tie cleanup to lifecycle operators. `Flux.using` suits synchronous closing; `Flux.usingWhen` handles async cleanup:

```java
// Reactor pseudocode: BrokerSubscription exposes events(),
// closeAsync(), paired with client.openSubscription().
Flux<ProgressUpdate> progress = Flux.usingWhen(
    client.openSubscription(operationId), // Mono<BrokerSubscription>
    subscription -> subscription.events(),
    subscription -> subscription.closeAsync(),         // Complete
    (subscription, error) -> subscription.closeAsync(), // Error
    subscription -> subscription.closeAsync()          // Cancel
);
```

When downstream cancels, Reactor triggers `usingWhen`'s cancel cleanup hook. `closeAsync()` must be idempotent with a reasonable timeout; cleanup itself can fail, so add metrics/alerts. If a callback runs an external thread or loop outside the publisher, propagate cancellation directly to that loop instead of merely logging inside `doOnCancel`.

### WebFlux Does Not Make Every Operation Non-Blocking

Running blocking JDBC, `Thread.sleep()`, or blocking filesystem calls directly on the Netty event loop lets a handful of streams stall all other requests. When blocking libraries are unavoidable, offload to `Schedulers.boundedElastic()` or a dedicated bounded executor with concurrency caps; never treat `boundedElastic` as license to launch thousands of unbounded blocking calls.

For files in WebFlux, Spring provides `DataBufferUtils.read(...)` to stream `DataBuffer` chunks:

```java
import java.nio.file.Path;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import reactor.core.publisher.Flux;

Path safePath = reportStorage.authorizedPath(reportId, principal);

Flux<DataBuffer> bytes = DataBufferUtils
    .read(safePath, DefaultDataBufferFactory.sharedInstance, 16 * 1024)
    .doOnDiscard(DataBuffer.class, DataBufferUtils::release);
```

`reportStorage.authorizedPath(...)` must enforce permissions and prevent path traversal; this snippet illustrates only the WebFlux body source. **`DataBuffer` ownership and reference counting depend on the underlying implementation**: never call `release` right after emitting a buffer still in flight to the HTTP writer. When allocating custom buffers, using Netty pooled buffers, or dropping elements, know exactly who releases each buffer; `doOnDiscard` releases discarded pipeline elements yet does not replace closing upstream readers or connections.

Unbounded `onBackpressureBuffer` operators turn memory into an unbounded queue. For hot sources ignoring demand, pick bounded buffers, explicit drop/error policies, and monitor queue depth. For file downloads or lossless event streams, **never silently drop items** to shed load; reject early or slow down the producer instead.

## 9. Closing Resources on Time: More Than Just HTTP Connections

A stream can hold far more resources than readers realize:

| Held resource | Where allocated | When to release | Common mistake |
| --- | --- | --- | --- |
| `InputStream` / file handle | Filesystem, object storage SDK | Completion, error, client cancel | Omitting try-with-resources; closing only on full EOF |
| JDBC `ResultSet` / `Statement` / `Connection` | Database / HikariCP | Reading stops or errors | Returning `Stream<Row>` out of `@Transactional` for later reading |
| Downstream HTTP response body/connection | `WebClient`, Apache HttpClient, SDKs | Fully read or canceled/closed per API | Breaking out of loops without closing response |
| Worker thread | MVC async executor | Work finishes, cancels, or times out | Holding one blocking thread indefinitely per SSE |
| Subscription / listener | Reactor, broker, callback registry | Subscriber gone or operation expired | Browser reconnects register duplicate listeners without removing old ones |
| Byte buffers | Servlet / Netty / codecs | Per producer/consumer ownership | Early release, double release, or leaking discarded pooled buffers |
| Temp upload/export files | Local disk / object store | Completion, cancel, TTL | Orphaned temp files left behind when users close tabs |

### JDBC Streams and Transactions

This pattern easily breaks lifecycles:

```java
@Transactional(readOnly = true)
public Stream<OrderRow> openRows() {
    return repository.streamAllRows();
}

// Caller consumes stream after openRows() returned.
Stream<OrderRow> rows = service.openRows();
rows.forEach(this::writeCsvRow);
```

Under standard Spring transaction proxies, `openRows()`'s transaction may already close on return before the caller consumes the stream, closing cursors/JDBC resources—or else holding a DB connection open throughout slow client network transfers.

Two practical designs:

1. **Direct JDBC cursor streaming:** keep the transaction/cursor scoped strictly around the read loop and close `Stream`/`ResultSet`/connection via `try-with-resources`; enforce timeouts, concurrency caps, fetch sizes, and driver cancellation. Downside: **holds a DB connection/transaction for the entire network transfer**, allowing slow clients to starve pools.
2. **Batch reading via keyset pagination:** fetch each bounded batch in a short transaction, serialize and write, then fetch the next batch using a stable cursor/key. Frees DB connections between batches, yet requires **deterministic ordering** and clear consistency rules under concurrent inserts/updates.

Batch-reading pseudocode:

```java
StreamingResponseBody body = output -> {
    Cursor next = Cursor.start();

    while (next != null) {
        // Each call returns materialized rows for one small batch.
        // Query, transaction, and connection close before network writes.
        ReportBatch batch = reportService.readNextBatch(next, 500);

        for (ReportRow row : batch.rows()) {
            byte[] csvLine = serializeCsvRow(row);
            output.write(csvLine);
        }
        next = batch.nextCursor();
    }
};
```

Helper types are simplified to focus on the pattern. **Avoid naive `OFFSET` on large or mutating datasets** without evaluating cost and duplicate/skipped-row risk. For financial reports needing a point-in-time snapshot, prefer a **durable export job** that extracts at a defined snapshot, writes the file, and serves downloads separately (with Range/resume if needed).

Never accumulate all batches into a giant `List`; the point is bounding in-memory data. Also recheck read authorization across long streams if policy demands it, and enforce export timeouts/TTLs.

### Downstream HTTP Clients and Side Effects

When streams aggregate external services, wire client cancellation to downstream publishers or HTTP requests **where libraries support it**. Still, canceling a subscription only stops you from **reading further results**; the downstream may have already executed and committed. State-changing commands (payments, order creation, emails) still require idempotency keys and explicit cancellation contracts.

If a business operation must finish after the user closes the tab, never tie it to an open stream. Use `POST /api/operations` → `202 Accepted` → `GET /api/operations/{id}`, with explicit cancellation via `POST /api/operations/{id}/cancellation` where business rules permit. Canceling an operation may trigger Saga compensation—completely **different** from severing a network stream.

## 10. Proxies, Buffering, Timeouts, and Flushing

A server can `flush` bytes after every line while clients still see nothing if an intermediary buffers: reverse proxies, API gateways, service meshes, CDNs, gzip encoders, TLS buffers, or browser buffers.

Nginx example (scoped solely to the designated SSE endpoint):

```nginx
location ~ ^/api/operations/[^/]+/events$ {
    proxy_pass http://spring_backend;
    proxy_http_version 1.1;
    proxy_buffering off;
    proxy_read_timeout 75s;
}
```

This regex location targets `/api/operations/{id}/events`; adapt routes to your app. `proxy_buffering off` forwards chunks immediately instead of buffering in Nginx. `proxy_read_timeout` bounds idle gaps between upstream reads in Nginx, **not the total SSE lifetime**. Pair 15-second heartbeats with timeouts on LBs, CDNs, and gateways; no single Nginx setting disables buffering across every proxy in the path.

Verify on the deployed stack:

- Responses carry accurate `Content-Type` and `Cache-Control`, unaltered unexpectedly by CDNs.
- Proxies do not buffer SSE/NDJSON up to several KiB or stream EOF. For SSE, `X-Accel-Buffering: no` works on Nginx when permitted.
- Compression does not batch events too long; disable compression selectively per route rather than turning off gzip globally just to fix one stream.
- `Connection`/keep-alive, HTTP/2, and gateway stream caps match scale; SSE over HTTP/1.1 can hit browser per-origin connection limits.
- Idle timeouts, write timeouts, upstream read timeouts, and heartbeats align and are tested; verify heartbeats actually flush through proxies.
- Errors **before headers commit** can still return `4xx`/`5xx` Problem Details. **Once headers/body commit**, status codes cannot change.

### Flush Does Not Mean Delivered

`output.flush()` pushes bytes out of the nearest buffer; it **does not guarantee the user saw them** or that the client persisted them. For NDJSON, flushing every tiny row adds overhead; flush per batch or timer based on latency goals. For SSE, flushing per event/heartbeat is usually critical so clients see timely updates.

Never force `Content-Length` when total body length is unknown. For pre-built files of known size, setting `Content-Length` lets clients render progress bars and detect truncation—provided the file does not mutate between sizing and streaming.

### Resumable Downloads Are a Separate Feature

A file download may support:

```http
GET /api/reports/r-42/download HTTP/1.1
Range: bytes=1048576-
If-Range: "revision-9"

HTTP/1.1 206 Partial Content
Content-Range: bytes 1048576-2097151/2097152
Accept-Ranges: bytes
ETag: "revision-9"
Content-Type: application/octet-stream
```

This example **assumes the server implements HTTP byte-range requests**, files are immutable per ETag, and authorization passes. `Range`/`206` does not appear automatically from streaming; for live dynamic NDJSON without snapshots, resuming at a byte offset can return corrupt or duplicated rows. Use business cursors or pre-built snapshots/export jobs when resumability is needed for dynamic data.

## 11. Mid-Stream Failures: Integrity and Termination Contracts

Once response headers are sent:

```text
HTTP/1.1 200 OK
Content-Type: application/x-ndjson

{"type":"row","id":1}
{"type":"row","id":2}
... upstream fails; network may still have delivered two lines ...
```

At this point, the server **cannot switch `200` to `503`**. Three protocol-dependent options:

1. **Close the stream on error** and let clients detect truncation via transport errors, `Content-Length`/checksums, or completion markers. A clean-looking EOF can mislead clients lacking explicit markers.
2. **Define a structured terminal error record**, e.g.:

   ```json
   {"type":"error","code":"EXPORT_SOURCE_UNAVAILABLE"}
   ```

   Clients must treat this record as a business failure rather than saving a valid file.
3. **Decouple background work from streaming** via an operation resource. Clients read durable `SUCCEEDED` or `FAILED` states and download files only once `SUCCEEDED`.

For NDJSON needing completion proof, define:

```json
{"type":"row","id":1}
{"type":"row","id":2}
{"type":"complete","rows":2}
```

If `complete` is missing, clients treat the output as incomplete even after a "clean" socket close. A row count is only a basic check; critical data may need file checksums, manifests, or stable revisions. Never inject JSON error markers into CSV or binary formats whose clients do not expect them.

**SSE** can emit a `failed` event with a safe JSON code before closing, though network drops can still swallow events. Native `EventSource.onerror` signals transport errors and may auto-reconnect—it **never confirms business failure by itself**. `GET /api/operations/{id}` remains the authoritative durable status source.

## 12. Security and Consistency of Streams

Long-lived streams introduce specific risks:

- **Authenticate and authorize before sending headers:** verify permissions to download reports or read operations before streaming starts. For long streams, define policy if permissions are revoked mid-stream.
- **Resource identifiers:** never open files directly from client-supplied paths; block path traversal and validate verified owner/tenant.
- **CORS/credentials:** browsers only read cross-origin streams when CORS allows it; `SameSite`/`Secure`/`HttpOnly` cookies and CSRF rules apply per auth model. Never put bearer tokens in SSE URLs.
- **Payloads and logs:** never log full export contents, access tokens, cookies, PII query strings, or streamed chunks; log route template, status, byte count, duration, and outcome code only.
- **Quotas:** long streams tie up connections; enforce per-tenant/user in-flight caps, max bytes, transfer rates, and durations.
- **Immutable resources:** if files change mid-download or between batches, clients receive mixed versions. Use ETags, revisions, or snapshots when consistency matters.
- **Temp-file cleanup:** temp upload/export files need TTLs/reconcilers so crashes before `finally` do not leak disk indefinitely.

**GET must remain safe under HTTP semantics.** A GET download may record access logs, caches, or metrics, yet must never create payments or orders. If "exporting a report" mutates state or kicks off heavy work, use `POST` to create the operation and a separate GET to download results. Canceling an HTTP GET does not cancel an already-started operation.

## 13. Metrics, Logs, and Operational Bounds

A system can log plenty of `200 OK` responses while users receive truncated files or leave hundreds of orphaned SSE connections open. Streaming observability needs deeper signals than status codes:

| Metric / log field | Question answered |
| --- | --- |
| `http_streams_active` by route/stream type | How many streams are currently open? |
| `stream_started_total`, `stream_completed_total` | How many streams actually start and finish cleanly? |
| `stream_canceled_total`, `stream_failed_total`, `stream_timeout_total` | Are cancellations, failures, or timeouts spiking? |
| TTFB / time-to-first-item histogram | How fast do clients see useful data? |
| Stream duration `p50/p95/p99` | How long do streams run, and is there a long tail? |
| Bytes sent / item count | How much data is written? Are streams completing unexpectedly empty? |
| Worker pool active/queue/rejections | Is the Spring MVC async executor saturating? |
| HTTP/JDBC pool active/pending, file handles | Are resources released promptly on cancellation? |
| Downstream read timeouts/cancels | Do client disconnects propagate to data sources? |
| Proxy disconnects / upstream resets / idle timeouts | At which layer are streams closing? |

Label metrics with **route templates**, protocols, and outcome codes; never use user IDs, tokens, raw URLs, sensitive filenames, or chunk contents as labels. Across replicas, inspect connection, thread, cursor, and byte-buffer metrics **per instance**, not only cluster averages.

Example outcome classification:

```text
COMPLETED       Full body sent per contract
CLIENT_CANCELED Reliable abort/disconnect signal observed
SERVER_TIMEOUT  Server deadline exceeded
UPSTREAM_ERROR  Data source failed mid-stream
REJECTED        Rejected before stream start due to exhausted capacity
UNKNOWN         Inconclusive, e.g., ambiguous network drop
```

Not every `IOException` is `CLIENT_CANCELED`; it can stem from disk, downstream, or server networking. When a committed response breaks mid-stream, access logs may still show `200`. Track correlation/trace IDs, enum outcome logs, and a dedicated counter for early-terminated streams.

### Sizing Connection Budgets with Little's Law

With streams lasting 30 seconds on average and 20 new streams/second in steady state:

\[
L = \lambda W = 20 \times 30 = 600\ \text{average concurrent open streams}
\]

If each stream occupies one blocking servlet worker, 600 streams overwhelm an executor of a few dozen threads. If each holds a JDBC connection, DB pools exhaust quickly. Streaming lowers RAM **per payload**, yet you must model **per-connection fixed resources**. Trim resources pinned to streams, bound concurrency, use cooperative reactive sources where suitable, or offload long jobs to `202` with post-completion downloads.

## 14. Testing Cleanup, Cancellation, and Real Streaming

### 14.1. JUnit: `InputStream` Must Close When Client Writes Fail

This test simulates a write failure (mirroring client disconnect) via `OutputStream` and asserts `InputStream` closes:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

class StreamingCleanupTest {
    @Test
    void closesInputWhenClientOutputFails() {
        AtomicBoolean closed = new AtomicBoolean();
        InputStream source = new ByteArrayInputStream(
            "row-1\n".getBytes(StandardCharsets.UTF_8)) {
            @Override
            public void close() throws IOException {
                closed.set(true);
                super.close();
            }
        };

        StreamingResponseBody body = output -> {
            try (InputStream input = source) {
                byte[] buffer = new byte[1024];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    output.write(buffer, 0, count);
                }
            }
        };

        OutputStream disconnected = new OutputStream() {
            @Override
            public void write(int b) throws IOException {
                throw new IOException("simulated client disconnect");
            }
        };

        assertThrows(IOException.class,
            () -> body.writeTo(disconnected));
        assertTrue(closed.get(), "Source must be closed");
    }
}
```

This tests **cleanup responsibility on exception paths** with JUnit/Spring MVC dependencies. However, it does not prove how quickly the servlet container detects real socket disconnects: it invokes `writeTo` directly without proxies, sockets, or storage drivers. In real apps, test **actual production controller/service code** by injecting an observable `InputStream` source rather than duplicating streaming loops inside tests.

### 14.2. Reactor `StepVerifier`: Canceling Subscription Must Clean Up Resources

`Flux.using` binds resource lifecycles to publisher lifetimes:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ReactorCancellationTest {
    static final class TestHandle {
        private final AtomicBoolean closed;
        TestHandle(AtomicBoolean closed) {
            this.closed = closed;
        }
        void close() {
            closed.set(true);
        }
    }

    @Test
    void usingClosesHandleWhenSubscriberCancels() {
        AtomicBoolean closed = new AtomicBoolean();

        Flux<String> stream = Flux.using(
            () -> new TestHandle(closed),
            handle -> Flux.<String>never(),
            TestHandle::close
        );

        StepVerifier.create(stream)
            .thenCancel()
            .verify();

        assertTrue(closed.get(), "Cancellation must clean up");
    }
}
```

This verifies operator lifecycle; when using `Flux.usingWhen` with async cleanup, also test that async closure completes and cleanup errors are tracked. For live event feeds, inject a fake subscription and assert `unsubscribe` runs when browsers cancel. Never assert only `doFinally(CANCEL)` while an underlying broker subscription keeps running outside the publisher.

### 14.3. Testing Over Real HTTP and Proxies

Exercise both normal completion and mid-stream cancellation:

1. **Full read:** verify `Content-Type`, early arrival of first items, zero missing/duplicated rows, valid terminal markers/checksums, and closed files/cursors/connections.
2. **Early cancel:** client reads a few lines then aborts; verify active stream count drops and zero file/JDBC handles remain open past cleanup windows.
3. **Slow consumer:** throttle client read speed heavily; confirm buffers do not grow unboundedly, memory/pools stay stable, and throughput throttles cleanly.
4. **Mid-stream upstream failure:** once headers commit, verify clients detect incomplete/error markers rather than treating `200` as valid completion.
5. **Timeouts:** test client, Spring container, DB, storage SDK, gateway, and proxy timeouts; verify each fires cleanly and triggers cleanup.
6. **Concurrent streams:** excess streams fail fast intentionally while other APIs and health checks stay responsive.
7. **SSE reconnects:** close tabs, reconnect with `Last-Event-ID` where supported, verify zero duplicate listeners and fallback to polling latest state.
8. **Security:** verify unauthorized users/tenants cannot read streams, and no tokens appear in URLs, logs, SSE payloads, or errors.

To observe incremental output, `-N` disables curl's output buffering, while `--limit-rate` simulates slow consumers:

```bash
curl -N -i "https://api.example.com/api/operations/op-81/events"
curl -N --limit-rate 5k "https://api.example.com/api/reports/r-42/rows"
```

These `curl` examples assume accessible test endpoints; use **test credentials** and keep real secrets out of shell history and logs. Press Ctrl+C to simulate client abort, then inspect server metrics and logs. `curl -N` disables **curl's own buffering**, which does not prove every intermediary proxy flushes immediately.

Browser tests with Playwright/Cypress or similar harnesses can open a stream, read a few items, call `AbortController.abort()`, and assert cleanup via metrics/fake sources. For SSE, test `EventSource.close()` and reconnect behavior. MockMvc helps test headers/statuses yet misses real network/proxy lifecycles; include full-stack integration tests.

### Evaluating Performance After Changes

Compare **buffered** vs. **streaming** under identical datasets and load:

| Metric | Comparison question |
| --- | --- |
| TTFB / first useful item | How much sooner do users see initial results? |
| Total response time | Did total duration increase due to extra flushes/serialization? |
| Heap peak / allocations | Did we eliminate whole-file buffering or still load everything in the repository? |
| p95/p99 and error rates | Do slow clients degrade unrelated APIs? |
| Thread / connection / DB pool usage | Are resources held longer or shorter? |
| Cancellation cleanup latency | How quickly do resources return to baseline after client abort? |
| Actual bytes received / complete-marker rate | Did truncated `200` responses increase? |

Load tools like k6, Gatling, or JMeter need **true streaming drivers/modes** to time individual chunks. Tools that buffer the entire body before reporting metrics cannot accurately evaluate NDJSON or SSE TTFB.

## 15. Practice Exercises

**Exercise 1 — Choosing the Right Mechanism.** For (a) downloading an existing 2 GiB PDF, (b) exporting 2 million rows to CSV, (c) streaming progress of a 5-minute job, and (d) placing an order involving payment and stock reservation, pick among file streaming, NDJSON, SSE, and `202 + operation`. State how truncation is detected, how cancellation works, and which resources must close.

**Exercise 2 — Client Aborting NDJSON.** Write browser JavaScript calling `GET /api/reports/{id}/rows` via `fetch`, handling JSON records split across chunks, aborting via `AbortController` on button click, and capping each line at 1 MiB. Explain why `reader.read()` cannot be assumed to equal one JSON object.

**Exercise 3 — Spring MVC Resource Release.** Build `GET /api/reports/{id}/download` with `StreamingResponseBody` and a mock `InputStream`. Write a JUnit test where the output stream throws `IOException` mid-stream; assert the input closed with zero extra side effects. Then verify bounded executor limits so 100 slow clients cannot exhaust all threads.

**Exercise 4 — Reactor Cancellation.** Create a `Flux` wrapping a fake subscription handle with `using` or `usingWhen`. Call `StepVerifier.thenCancel()` and assert cleanup runs exactly once. If backed by a real message broker, explain how unsubscription happens and how post-cancel events are handled.

**Exercise 5 — Data Loss After `200`.** A server streams NDJSON and sends 100 lines before the DB times out. Design a protocol with `row`, `complete`, and `error` markers. Describe how clients handle `error`, clean disconnects missing `complete`, and why the server cannot send `503` after headers commit.

**Exercise 6 — Capacity and Latency.** A system receives 30 new streaming requests/second, each staying open 25 seconds on average. Using Little's Law, estimate average concurrent streams. If Spring MVC has 32 blocking workers and each stream holds one worker, predict the failure mode and propose changes so other APIs do not run out of threads.

*Hint:* `L = 30 × 25 = 750` average concurrent streams in steady state; reduce worker hold time, use non-blocking I/O where fitting, cap concurrency, and/or move long work to `202` with post-completion downloads.

**Self-assessment criteria:** you know when streaming improves UX at the cost of longer connection hold times; client aborts do not equal rollbacks; sources close on success, error, and cancel paths; HTTP status differs from body completeness; and tests prove zero leaked files, JDBC connections, workers, or subscriptions on mid-stream disconnects.

## References

- [MDN — Streams API](https://developer.mozilla.org/en-US/docs/Web/API/Streams_API)
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)
- [MDN — Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)
- [Spring Framework — Asynchronous Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html)
- [Spring Framework — WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html)
- [Spring Framework — DataBuffer and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html)
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/)
- [RFC 9110 — HTTP Semantics (Range, Partial Content)](https://www.rfc-editor.org/rfc/rfc9110)
