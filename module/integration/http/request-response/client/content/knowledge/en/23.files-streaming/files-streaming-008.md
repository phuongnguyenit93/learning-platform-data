# NDJSON or Streaming Bodies Within a Single HTTP Response

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, an HTTP client must properly handle URIs, methods, headers, responses, timeouts, retries, and connection lifecycles. For large responses or continuously generated data, reading the entire body into a byte array or string before parsing increases memory consumption, latency, and GC pressure. **Streaming responses** allow the application to receive and process pieces of data as they arrive.

This lesson belongs to the **Files and streaming** chapter and focuses on **NDJSON or streaming bodies within a single HTTP response**. We will distinguish HTTP framing from NDJSON framing, read records one by one with JDK HttpClient, process responses in Spring RestClient, consume a `Flux` with Spring WebClient/Reactor Netty, manage backpressure, cap record sizes, close bodies on time, and handle mid-stream interruptions.

Examples use Java 17+, Jackson, Spring Framework 6.1+ and compatible Spring WebFlux, Reactor, JUnit 5, and MockWebServer 4.x. Verify your project's dependency versions before applying them.

> **Principle:** An HTTP response body is a byte stream; TCP packets, HTTP/1.1 chunks, and HTTP/2 DATA frames are **not** business record boundaries. In NDJSON, each JSON value is delimited by a newline within **a single response body**. Parse according to the agreed format, bound buffers and records, keep the body open for the proper lifecycle, and handle terminal errors/cancellations explicitly.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish buffered responses, streaming responses, and NDJSON within a single HTTP response.
2. Explain why a TCP packet, HTTP/1.1 chunk, or HTTP/2 frame does not equal one JSON record.
3. Read NDJSON line by line in UTF-8, handling LF/CRLF, EOF at stream end, and record length limits.
4. Distinguish `application/x-ndjson`, `application/ndjson`, JSON arrays, and Server-Sent Events (SSE).
5. Use JDK HttpClient `BodyHandlers.ofInputStream()` to process large responses without full buffering.
6. Use Spring RestClient `exchange(...)` to read the body inside the callback and close resources per lifecycle.
7. Use Spring WebClient `bodyToFlux(...)` for NDJSON and understand backpressure, prefetch, and cancellation.
8. Distinguish response-header timeouts, inter-record idle timeouts, and whole-stream deadlines.
9. Handle pre-body status errors, decode errors, and disconnects after receiving some records.
10. Design checkpoints/cursors to resume a stream without duplicate record processing.
11. Recognize proxy buffering, compression, and their effects on when data reaches the client.
12. Test multi-record responses, arbitrary splitting, mid-stream errors, and cancellation using a local HTTP server.
13. Monitor records/sec, bytes, processing lag, open duration, cancellations, and incomplete responses.
14. Protect memory, CPU, and sensitive data while consuming response streams.

## 2. Streaming Response Within a Single HTTP Exchange

A normal HTTP request produces one response. Its body may be small and buffered, or large and read incrementally. In a streaming response, the client begins processing the body before all data has been received.

Example export endpoint:

~~~http
GET /v1/orders/export HTTP/1.1
Host: api.partner.example
Accept: application/x-ndjson
Authorization: Bearer ACCESS_TOKEN
~~~

Server responds:

~~~http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson; charset=utf-8
Transfer-Encoding: chunked

{"id":"A-101","status":"PAID"}
{"id":"A-102","status":"PENDING"}
{"id":"A-103","status":"CANCELLED"}
~~~

The client can parse, validate, and persist each line accordingly without holding the entire export on the heap.

### 2.1. One Streaming Response Is Not Multiple HTTP Responses

Within the scope of this lesson:

- The client sends one HTTP request.
- The server returns one status and one set of response headers.
- The response body carries a byte sequence that may span over time.
- The body contents may contain many NDJSON records.
- Once the body completes, the connection/stream is released per transport lifecycle.

This is **not** a new request for every NDJSON line, nor a new HTTP response each time the server flushes a portion of data.

If the server needs to send many independent events over long durations, SSE or WebSockets may fit better depending on the contract. NDJSON defines only how JSON values are represented inside a body; it does not itself provide reconnection, event IDs, acknowledgments, or a resume protocol.

### 2.2. Distinguishing Formats

| Format | Body example | Data boundary | Suitable for |
| --- | --- | --- | --- |
| JSON object | One JSON object | One JSON document | Small responses |
| JSON array | Array of many objects | Elements inside one JSON document | Moderate lists; specialized streaming parser if large |
| NDJSON | Each line is one JSON value | Newline LF/CRLF | Exports, logs, batch records, response-scoped event feeds |
| SSE | `data: {...}` and blank lines | SSE event blocks | Server-to-client events over HTTP |
| Binary stream | Byte sequence | Format/protocol-specific | File downloads, media, archives |
| Multipart | Multiple parts | Multipart boundary | Multiple parts in one body |

NDJSON commonly uses the **`application/x-ndjson`** media type; some systems use **`application/ndjson`**. Both sides must agree on media type and charset. Never assume every `application/json` response is NDJSON just because the server emits consecutive objects.

### 2.3. An NDJSON Record Must Be One JSON Value on One Line

Valid example:

~~~text
{"id":"A-101","status":"PAID"}
{"id":"A-102","status":"PENDING"}
{"id":"A-103","status":"CANCELLED"}
~~~

Unsuitable for NDJSON:

~~~json
[
  {"id":"A-101","status":"PAID"},
  {"id":"A-102","status":"PENDING"}
]
~~~

This is a single JSON array. If a parser reads line by line, the square brackets are not separate records.

Nor should a single record be pretty-printed across multiple lines:

~~~text
{
  "id": "A-101",
  "status": "PAID"
}
~~~

Newline formatting breaks line-oriented framing. The NDJSON producer must serialize each value into **one valid JSON line** without inserting newlines between fields.

A JSON string may contain escaped newlines:

~~~json
{"id":"A-101","note":"first line\nsecond line"}
~~~

In the byte stream, the backslash and `n` are JSON data, not an LF byte terminating the record. Standard JSON serializers escape newlines inside strings. The client splits only on actual NDJSON framing newlines.

## 3. HTTP Framing Differs from NDJSON Framing

This is the most common source of bugs when reading streams.

### 3.1. TCP Packets Do Not Preserve JSON Boundaries

TCP delivers a byte stream. A single `InputStream.read()` call can return:

- Half a JSON line.
- Exactly one line.
- Three lines at once.
- The end of one record plus the start of the next record.
- Fewer bytes than the requested buffer even though the stream has not ended.

Never assume one `read(byte[])` corresponds to one record, one HTTP chunk, or one JSON object.

### 3.2. HTTP/1.1 Chunked Transfer Coding

In HTTP/1.1, the server can use `Transfer-Encoding: chunked` to send a body in chunks whose lengths are declared in wire framing. The HTTP client engine **dechunks** the body before handing bytes to the application.

A chunk can contain half a line, multiple lines, or any arbitrary slice of JSON text. Chunk count is not NDJSON record count.

Applications **must not manually set `Transfer-Encoding: chunked`** on requests to force response streaming. It is an HTTP/1.1 transport/server framing mechanism, and not all HTTP versions use chunked transfer coding.

### 3.3. HTTP/2 DATA Frames

HTTP/2 carries bodies in DATA frames on a stream. One JSON record can span multiple frames; one frame can carry multiple records. Client APIs generally assemble frames into a byte stream for the body consumer.

HTTP/2 does not use `Transfer-Encoding: chunked` the way HTTP/1.1 does. Never inspect HTTP/2 frame boundaries to parse NDJSON.

### 3.4. NDJSON Framing Lives at the Application Layer

~~~mermaid
flowchart TD
    A["TCP byte stream"] --> B["TLS records"]
    B --> C["HTTP/1.1 chunks or HTTP/2 DATA frames"]
    C --> D["HTTP client decodes/dechunks body bytes"]
    D --> E["UTF-8 character decoding"]
    E --> F["NDJSON newline framing"]
    F --> G["Parse each JSON value"]
    G --> H["Validate and process record"]
~~~

Layers may optimize or buffer in multiple places. Only **newlines in the NDJSON body** define records per contract. Read buffer sizes or `onNext` emission timing do not define record boundaries.

## 4. Headers and Contract of a Streaming Endpoint

An NDJSON endpoint should declare clearly:

~~~http
GET /v1/orders/export HTTP/1.1
Host: api.partner.example
Accept: application/x-ndjson
Authorization: Bearer ACCESS_TOKEN
~~~

The response may include:

~~~http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson; charset=utf-8
Cache-Control: no-store
X-Request-Id: export-7f21
~~~

The contract must clarify:

- Media type and charset.
- Whether each line must be a JSON object/value or may be a scalar.
- Whether empty lines are permitted, ignored, or treated as errors.
- Whether a trailing newline follows the last record or EOF may terminate the last record.
- Limits on per-record size and total response size.
- Limits on inter-record idle time or total stream duration.
- Whether record ordering is stable.
- Whether there is a sequence number, cursor, or event ID for resuming.
- When the stream ends normally, how completeness is confirmed.
- When the stream disconnects, where the consumer should retry from.
- Whether duplicate records can arrive upon resume.

Never guess semantics from an endpoint named `/stream`. You need an explicit API contract so the consumer knows which records committed successfully and what defines completion.

### 4.1. `Content-Length` and Streaming

Streaming **does not require** chunked transfer coding or omitting `Content-Length`. A server may know the body size upfront and still let the client read incrementally via a stream API. Conversely, a response without `Content-Length` does not automatically prove it is NDJSON.

The client should not buffer the whole body just to learn the total size. For progress reporting, display bytes received when total bytes are known; when unknown, report bytes/records processed instead of a fake percentage.

### 4.2. Compression

`Content-Encoding: gzip` reduces network bytes, though the client must decompress before parsing NDJSON. HTTP client engines often handle compression depending on configuration; verify the actual behavior of your JDK/Apache/Reactor/OkHttp connector.

Compression makes **network byte count** differ from **decoded body size**. Cap both decompressed size and record length to defend against decompression bombs. A small compressed response can expand into a huge body.

### 4.3. Caching and Proxies

Streaming responses carrying sensitive or continuously changing data generally need appropriate cache policies such as `Cache-Control: no-store` or contract-specific headers. Proxies may buffer responses, preventing the client from receiving records incrementally even when the server flushes. Check server/proxy buffering and compression before concluding your application parser is wrong.

## 5. Reading NDJSON with JDK HttpClient

JDK HttpClient provides several body handlers:

| BodyHandler | Behavior | Suitable for |
| --- | --- | --- |
| `BodyHandlers.ofString()` | Reads whole body into `String` | Small, bounded responses |
| `BodyHandlers.ofByteArray()` | Buffers all bytes | Small files / small binaries |
| `BodyHandlers.ofInputStream()` | Returns `InputStream` for incremental reading | Large / streaming bodies |
| `BodyHandlers.ofLines()` | Returns line-based `Stream<String>` | Simple NDJSON; stream must be closed |
| `BodyHandlers.ofFile()` | Writes body to a file | Large file downloads |
| `BodyHandlers.ofPublisher()` | Reactive publisher of byte buffers | Custom non-blocking pipelines |

For NDJSON, `ofInputStream()` lets you check status/headers first and then read line by line using a bounded parser.

### 5.1. Bounded Line Reader

`BufferedReader.readLine()` is convenient, but imposes no limit on line length. A buggy or malicious server can send a massive line without a newline, causing the internal buffer to grow with the body. The example below bounds the number of UTF-16 characters per record; production code should also bound bytes at the transport/decoder layer.

~~~java
import java.io.IOException;
import java.io.PushbackReader;

static String readLineBounded(
        PushbackReader reader, int maxChars) throws IOException {

    StringBuilder line = new StringBuilder(
            Math.min(maxChars, 256));
    boolean sawAny = false;

    while (true) {
        int ch = reader.read();

        if (ch == -1) {
            return sawAny ? line.toString() : null;
        }

        sawAny = true;

        if (ch == '\n') {
            return line.toString();
        }

        if (ch == '\r') {
            int next = reader.read();
            if (next != '\n' && next != -1) {
                reader.unread(next);
            }
            return line.toString();
        }

        if (line.length() >= maxChars) {
            throw new IOException(
                    "NDJSON record exceeds maxChars=" + maxChars);
        }

        line.append((char) ch);
    }
}
~~~

This function handles LF, CRLF, and a final line without a newline. `maxChars` counts decoded character units, not bytes. When a strict byte limit is needed, bound input bytes before or inside the decoder, keeping in mind multibyte UTF-8 characters.

**Never use unbounded `readLine()`** against untrusted endpoints. Set a schema-aligned cap and reject oversized records instead of buffering them.

### 5.2. Strict UTF-8 Decoding

NDJSON normally uses UTF-8. You can configure a decoder to report invalid byte sequences rather than silently substituting replacement characters:

~~~java
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

var reader = new InputStreamReader(body, decoder);
var lines = new PushbackReader(reader, 1);
~~~

`body` is the response `InputStream`. If the producer contract permits a leading BOM at the start of the stream, handle stripping it only at the very first byte/character; do not silently strip BOMs at the beginning of every record.

### 5.3. Complete Example: Reading `OrderEvent` Records

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.PushbackReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;
import java.util.function.Consumer;

record OrderEvent(String id, String status) {}

public final class NdjsonJdkClient {
    private final HttpClient http;
    private final ObjectMapper mapper;

    public NdjsonJdkClient(HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    public long streamOrders(
            URI uri,
            String accessToken,
            Consumer<OrderEvent> consumer)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(60))
                .header("Accept", "application/x-ndjson")
                .header("Authorization", "Bearer " + accessToken)
                .GET()
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() / 100 != 2) {
                throw new IOException(
                        "Export endpoint HTTP " + response.statusCode());
            }

            String contentType = response.headers()
                    .firstValue("Content-Type")
                    .orElse("");
            String mediaType = contentType.split(";", 2)[0]
                    .trim().toLowerCase(Locale.ROOT);

            if (!mediaType.equals("application/x-ndjson")
                    && !mediaType.equals("application/ndjson")) {
                throw new IOException(
                        "Unexpected Content-Type: " + mediaType);
            }

            var decoder = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT);

            try (PushbackReader reader = new PushbackReader(
                    new InputStreamReader(body, decoder), 1)) {

                long count = 0;
                String line;

                while ((line = readLineBounded(reader, 64 * 1024))
                        != null) {
                    if (line.isBlank()) {
                        throw new IOException(
                                "Empty NDJSON record is not allowed");
                    }

                    JsonNode json;
                    try {
                        json = mapper.readTree(line);
                    } catch (Exception malformed) {
                        throw new IOException(
                                "Invalid JSON record at index " + count,
                                malformed);
                    }

                    if (json == null || !json.isObject()) {
                        throw new IOException(
                                "Expected JSON object at index " + count);
                    }

                    OrderEvent event =
                            mapper.treeToValue(json, OrderEvent.class);

                    if (event.id() == null || event.id().isBlank()) {
                        throw new IOException(
                                "Missing order id at index " + count);
                    }

                    consumer.accept(event);
                    count++;
                }

                return count;
            }
        }
    }

    private static String readLineBounded(
            PushbackReader reader, int maxChars) throws IOException {

        StringBuilder line = new StringBuilder(
                Math.min(maxChars, 256));
        boolean sawAny = false;

        while (true) {
            int ch = reader.read();

            if (ch == -1) {
                return sawAny ? line.toString() : null;
            }

            sawAny = true;

            if (ch == '\n') {
                return line.toString();
            }

            if (ch == '\r') {
                int next = reader.read();
                if (next != '\n' && next != -1) {
                    reader.unread(next);
                }
                return line.toString();
            }

            if (line.length() >= maxChars) {
                throw new IOException("NDJSON record too large");
            }

            line.append((char) ch);
        }
    }
}
~~~

This is a synchronous client: the thread calling `streamOrders` waits on network/body and runs the consumer. Never invoke it on a Reactor Netty event loop. `Consumer.accept` should process each record within bounded time; if the consumer blocks for long periods, stream reading slows down accordingly, creating natural backpressure on blocking reads while servers/proxies may still buffer.

`HttpRequest.timeout(60s)` should not be treated as a guaranteed total deadline for consuming the entire `InputStream` after headers arrive. Add **stream duration/idle deadlines** and cancellation appropriate for your API/runtime. `try-with-resources` ensures the body/reader are closed on success or exception.

### 5.4. Status and Body Lifecycle

With `BodyHandlers.ofInputStream()`, the response body is returned as a stream. **Close the body on every branch**:

- 2xx: parse until EOF or intentionally stop.
- 4xx/5xx: read a bounded diagnostic body if needed, then close.
- Wrong `Content-Type`: close body and signal protocol error.
- Parser/consumer error: close body, do not keep reading endlessly.
- Caller cancel/timeout: cancel request / close stream per API capabilities.

Never return an `InputStream` outward without defining who owns and closes it. Leaving bodies unclosed holds connections/HTTP streams and exhausts the pool.

## 6. JDK `BodyHandlers.ofLines` and `ofPublisher`

### 6.1. `ofLines` for Simple NDJSON

The JDK provides `BodyHandlers.ofLines()` returning the body as `Stream<String>`. Example:

~~~java
HttpResponse<java.util.stream.Stream<String>> response =
        client.send(request, HttpResponse.BodyHandlers.ofLines());

if (response.statusCode() / 100 != 2) {
    response.body().close();
    throw new IOException("HTTP " + response.statusCode());
}

try (var lines = response.body()) {
    lines.forEach(line -> {
        // Parse one JSON value per line.
        // Handle exceptions, empty lines, and record size per contract.
    });
}
~~~

The stream must be closed to release resources. `ofLines()` is handy for line-oriented text, though if you need record size limits, strict decoders, checkpoints, and error context, a custom `ofInputStream()` parser offers better control. Never call `collect(toList())` over millions of lines, as that buffers all records.

### 6.2. `ofPublisher` for Byte-Oriented Pipelines

`BodyHandlers.ofPublisher()` provides a publisher of `List<ByteBuffer>` per the JDK API. This operates at the byte level; the application must handle:

1. A `ByteBuffer` may split mid-UTF-8 multibyte character.
2. One NDJSON line may span multiple `ByteBuffer`s/lists.
3. One buffer may contain multiple lines.
4. The subscriber must manage demand, cancellation, and accumulator bounds.
5. On completion/error, release state and do not retain buffers long-term.

Never decode each `ByteBuffer` independently into a `String`, as multibyte UTF-8 characters can be split across buffers. Use a stateful `CharsetDecoder` or a reactive codec that already handles framing.

## 7. Spring `RestClient`: Processing the Body Inside the `exchange` Callback

Spring `RestClient` suits blocking models. For large bodies, avoid `body(String.class)` or `body(byte[].class)` when the goal is not buffering the entire response. Use `exchange(...)` to process the response body directly inside the callback.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

import java.io.InputStreamReader;
import java.io.PushbackReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.function.Consumer;

long count = restClient.get()
        .uri("/v1/orders/export")
        .accept(MediaType.valueOf("application/x-ndjson"))
        .exchange((request, response) -> {
            if (!response.getStatusCode().is2xxSuccessful()) {
                throw new IllegalStateException(
                        "Export HTTP " + response.getStatusCode());
            }

            String contentType = response.getHeaders()
                    .getFirst("Content-Type");
            String mediaType = contentType == null ? ""
                    : contentType.split(";", 2)[0]
                            .trim().toLowerCase(Locale.ROOT);

            if (!mediaType.equals("application/x-ndjson")
                    && !mediaType.equals("application/ndjson")) {
                throw new IllegalStateException(
                        "Unexpected Content-Type: " + mediaType);
            }

            var decoder = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT);

            try (var reader = new PushbackReader(
                    new InputStreamReader(response.getBody(), decoder), 1)) {
                long processed = 0;
                String line;

                while ((line = readLineBounded(reader, 64 * 1024))
                        != null) {
                    if (line.isBlank()) {
                        throw new IllegalStateException(
                                "Empty NDJSON record");
                    }

                    JsonNode json = mapper.readTree(line);
                    OrderEvent event =
                            mapper.treeToValue(json, OrderEvent.class);

                    consumer.accept(event);
                    processed++;
                }

                return processed;
            }
        });
~~~

This fragment assumes `restClient`, `mapper`, `consumer`, `OrderEvent`, and `readLineBounded` are declared as in earlier sections. Inside a `RestClient` `exchange` callback, the application handles status itself; do not rely on `retrieve().onStatus(...)` for this same callback. The body is read **within the callback**, avoiding returning a stream outward after the framework ends the response lifecycle.

If `consumer.accept` writes synchronously to a database, the HTTP thread remains held throughout. You may hand records off to a separate bounded queue/worker, provided the queue is bounded with an explicit reject/backpressure policy; never push millions of records into an unbounded queue.

## 8. Spring `WebClient`: NDJSON as a `Flux` of Records

`WebClient` fits when reactive I/O is needed and downstream consumers follow Reactive Streams. With a Jackson codec supporting NDJSON, `bodyToFlux(OrderEvent.class)` decodes each JSON record from the response body.

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;

Flux<OrderEvent> events = webClient.get()
        .uri("/v1/orders/export")
        .accept(MediaType.parseMediaType("application/x-ndjson"))
        .retrieve()
        .onStatus(HttpStatusCode::isError,
                response -> response.createException())
        .bodyToFlux(OrderEvent.class);
~~~

`application/x-ndjson` lets the codec recognize the streaming JSON format. Check default/custom codecs and the provider's media type; if a partner returns `application/json` while the body is actually NDJSON, align the contract or configure an explicit decoder. Never parse by calling `split` over the whole body, as that buffers and copies the entire response.

### 8.1. Consuming on Demand

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Void> processing = events
        .limitRate(32)
        .publishOn(Schedulers.boundedElastic(), 32)
        .doOnNext(event -> processOne(event))
        .then();
~~~

- `limitRate(32)` shapes upstream request demand in batches at that operator position.
- `publishOn(..., 32)` shifts downstream processing onto another scheduler with prefetch capped at 32.
- `processOne` is application handling; if blocking, never run it on the Reactor Netty event loop.
- `then()` completes when the `Flux` completes; mid-stream errors propagate as terminal errors.

This is a fragment; `events` is the `Flux` from above and `processOne` is application-defined. `boundedElastic` has resource limits per configuration/runtime; for heavy workloads, pick an appropriate scheduler, concurrency, and queue rather than assuming infinite capacity.

### 8.2. Do Not `collectList` on Large Responses

Anti-pattern:

~~~java
Mono<List<OrderEvent>> all = events.collectList();
~~~

`collectList()` holds every record in memory until the stream terminates. With multi-million-line exports, memory grows with total payload and can cause OOM. Process record by record, in bounded batches, or stream out to storage.

### 8.3. Where Does Backpressure Have Limits?

Reactive Streams allows downstream to regulate upstream demand in the pipeline, **but does not guarantee that every server, proxy, or network layer stops sending bytes immediately**. Transports still have socket buffers, codec buffers, prefetch queues, proxy buffers, and server write queues.

Design controls for:

- Decoder maximum in-memory size.
- Number of records processed concurrently.
- Prefetch/`publishOn` queues.
- Bounded downstream work queues.
- Maximum record size.
- Maximum stream duration / idle gap.
- Cancellation propagation.
- Server/proxy buffering.

Example `WebClient` codec configuration:

~~~java
WebClient boundedWebClient = WebClient.builder()
        .codecs(codecs -> codecs.defaultCodecs()
                .maxInMemorySize(64 * 1024))
        .build();
~~~

This limit protects codec buffering according to your Spring version's semantics; do not interpret it as a hard limit on total bytes of the entire stream. With NDJSON, each record still needs a size cap; if a single JSON record is too large, the codec raises `DataBufferLimitException` or an equivalent error.

### 8.4. Handling Bad Records and Terminal Errors

An NDJSON stream may emit 100 valid records and then invalid JSON on record 101. The `Flux` then typically terminates with an error. Never silently replace errors with `Flux.empty()` and report the whole export as successful.

You may map errors to add context (record index, request ID) without logging raw payloads containing sensitive data. If the contract permits skipping an invalid record, enforce metrics/limits and explicit rules; swallowing all decode errors silently drops data while jobs report success.

## 9. A Streaming Response Has a Clear Lifecycle

An HTTP response body is a resource. While reading:

- The connection or HTTP/2 stream may remain held.
- Flow control/windows can be affected by slow consumers.
- The response body must be consumed or cancelled/closed.
- The connection can be reused once the body finishes and the engine handles its lifecycle.

### 9.1. When Is the Body Released?

| API | Proper body termination | Pitfall |
| --- | --- | --- |
| JDK `ofInputStream()` | Read to EOF or close/cancel stream | Receiving headers does not mean body is done |
| JDK `ofLines()` | Stream consumed or closed | Never collect all records |
| RestClient `exchange` | Process/close body inside callback | Never return raw `InputStream` outward without clear ownership transfer |
| WebClient `bodyToFlux` | Publisher completes/errors/cancels and buffers release | Never hold `DataBuffer`s manually violating lifecycle |
| Apache HC5 response handler | Handler consumes/closes entity per API | Unclosed raw responses exhaust the pool |
| OkHttp `ResponseBody` | Read to completion / close | Headers arriving does not mean connection is free |

### 9.2. Slow Consumers

If `processOne` runs slower than the server generates records:

- A blocking reader reads more slowly; OS/transport buffers fill up and TCP flow control throttles sending.
- A reactive subscriber reduces demand; some layers still retain bounded prefetch/buffers.
- Proxies or servers may buffer before TCP backpressure propagates backward.
- An unbounded application queue masks a slow consumer until heap runs out.

Measure **processing lag** and pending queues. If parallel processing is needed, use bounded concurrency and preserve ordering/commit semantics where required by the business.

### 9.3. Cancelling a Stream

When a user cancels a download, a deadline expires, or the consumer needs no more data:

- JDK: close `InputStream` / cancel the request per API.
- WebClient: cancel the subscription; verify the connector releases the response/body.
- RestClient: exit the callback and close the body.
- The server may keep computing if cancellation does not propagate or side effects already occurred.

**Cancel is not rollback.** If the stream is a read-only export, cancellation usually just stops data transfer. If the response represents a command/job, a dedicated status/cancel business API is needed.

## 10. Timeouts: Response Timeout Is Not Stream Idle Timeout

A stream can remain open for a long time and still be healthy if it keeps emitting records. Conversely, a stream can hang indefinitely between two records. Distinguish:

| Deadline / timeout | Scope | Example |
| --- | --- | --- |
| Connection timeout | Opening a new TCP connection | DNS/TCP/TLS setup per engine |
| Response/header timeout | Waiting for response start/headers | Client request/response timeout |
| Inter-record idle timeout | Max gap without new bytes/records | No record received in 30 seconds |
| Whole-stream deadline | Total duration of entire response | Export capped at 10 minutes |
| Consumer processing deadline | Processing time per record/batch | Single record processing ≤ 2 seconds |
| Business job deadline | Total acquire, stream, persist, and finalize | Job finishes within SLA |

`HttpRequest.timeout(...)`, Apache response timeout, and Reactor Netty response timeout have version-specific semantics; do not automatically assume any one of them acts as an **idle timeout between every NDJSON line**. In reactive pipelines, `Flux.timeout(Duration)` can time out waiting for the next signal, though operator placement and reset behavior must be understood. Whole-stream deadline and inter-record idle timeout are distinct policies.

### 10.1. Timeout After a Partial Response

Suppose the server sent 10,000 records and then the connection resets. The client must not return “export succeeded” merely because many lines were processed. Clarify:

- Does the server send a completion marker or final record?
- Is there a total record count or checksum?
- Is there a cursor/sequence to resume from?
- Which records has the consumer committed?
- On retry, might duplicate records arrive?

Without a completion protocol, normal EOF indicates transport completion, not necessarily **business completeness**.

## 11. Mid-Stream Errors and Continuation Strategies

### 11.1. Error Status Before the Body Starts

If the server returns 401/403/429/503 before sending a body, handle by status:

- 401: check authentication/tokens.
- 403: authorization/scopes.
- 429: rate limit and `Retry-After`.
- 5xx: transient availability per contract.

Read error bodies with bounds; never buffer an unbounded error page.

### 11.2. Error After the Body Has Started

Once part of an NDJSON stream has been received:

- The parser may already have committed some records.
- The stream may break in the middle of a JSON line.
- The connection may reset or time out.
- The client cannot simply replay the response from byte 0 while assuming zero duplicate side effects.
- An HTTP status already sent at the start generally cannot be replaced with a new status if the stream fails later.

Therefore, stream consumers should be designed for **at-least-once + idempotent processing** or an explicit checkpoint/ack mechanism.

### 11.3. Cursors/Sequences and Checkpoints

A record may carry a sequence:

~~~json
{"sequence":1001,"id":"A-101","status":"PAID"}
{"sequence":1002,"id":"A-102","status":"PENDING"}
~~~

The consumer persists the checkpoint only after the record is **successfully processed and committed**, not merely when bytes arrive. When reconnecting, send the cursor/offset per contract, for example:

~~~http
GET /v1/orders/events?after=1002 HTTP/1.1
Accept: application/x-ndjson
~~~

If the server supports only snapshot exports, it may require a `pageToken`, `snapshotId`, or range key. Never invent query parameters; follow the API contract.

### 11.4. Deduplicating Records

Resuming can re-deliver the last record received before the disconnect. Use a stable event ID/sequence and an idempotent sink to prevent applying side effects twice. Never deduplicate by JSON stringification if field order or timestamps can vary.

### 11.5. Do Not Blindly Retry a Partial Stream

Wrong:

~~~java
// Anti-pattern: retries the entire export on any error,
// even though some records were already committed.
retry(() -> downloadAndApplyAllRecords());
~~~

Better: retry/resume from the **committed checkpoint** if the server supports cursors and the consumer is idempotent. Without a cursor/resume contract, perform reconciliation or re-run the snapshot with deduplication. Retry is an application decision, not something guaranteed just because an HTTP client has a retry handler.

## 12. NDJSON vs. SSE and WebSockets

| Property | NDJSON response | SSE | WebSocket |
| --- | --- | --- | --- |
| Transport | HTTP response body | HTTP response body | WebSocket connection after upgrade |
| Media/protocol | `application/x-ndjson` | `text/event-stream` | WebSocket subprotocol if any |
| Record/event framing | Newline-delimited JSON values | SSE fields; event block ends with blank line | WebSocket frames/messages |
| Direction | Server → client in response | Server → client | Bidirectional |
| Event ID/reconnect | Must be defined in body/API | Built-in `id`, `Last-Event-ID` semantics | Must be self-defined |
| Backpressure | HTTP/Reactive stream semantics | Event stream/implementation | Message queues/buffers per implementation |
| Suitable for | Exports, record feeds, batch streams | Notifications/events | Interactive bidirectional messaging |

Do not reuse an NDJSON parser for SSE just because both use newlines. SSE has comments, `data:`, `event:`, `id:`, `retry:`, and rules for joining multiple `data` lines into one event. WebSockets have their own framing.

## 13. Proxy Buffering and Server Flushing

An endpoint may emit records steadily while the client receives them in bursts due to proxy/load-balancer buffering. Contributing factors:

- Reverse proxy buffering.
- Compression layers waiting for enough data to compress efficiently.
- Server framework flush policies.
- CDN/gateway response transformations.
- HTTP/2 flow control.
- Network latency and socket buffers.

With Nginx, a specific configuration or response header such as `X-Accel-Buffering: no` may exist, though it is **not a universal HTTP standard header**. Use it only when your architecture genuinely runs Nginx and policy permits. Never disable buffering globally if doing so degrades CPU, network, or security.

### 13.1. A Flush Is Not a Record

A server may flush after every record, after 100 records, or on a timer. Flushing hints that data should move downstream; it does not guarantee the client receives one record per read. The client must still parse the body stream by newlines.

### 13.2. Compression and Flushing

Compression may hold data in internal buffers to form efficient blocks. For real-time streaming, test latency/flushing behavior of your compressor and proxy. Consider disabling compression on small-event endpoints if benchmarks show a benefit, without blindly disabling it for large downloads.

## 14. Bounding Memory, CPU, and Record Size

A streaming client can still OOM if individual records are huge or the consumer retains all records. Apply multiple limit layers:

- **Maximum line length:** blocks an abnormally huge NDJSON record.
- **Maximum decompressed bytes:** protects against compression bombs.
- **Maximum records/job:** guards against non-terminating responses.
- **Maximum stream duration:** protects connections / HTTP/2 streams.
- **Bounded downstream queue:** prevents unbounded pending records.
- **Bounded parallelism:** avoids spawning thousands of futures.
- **JSON parser constraints:** depth, token/string size, and structural limits per library policy.
- **Per-tenant quotas:** keeps one tenant from monopolizing bandwidth/workers.

If valid records can reach 2 MB, do not set a 64 KB line cap that breaks legitimate use cases. Choose thresholds from real schemas/traffic and track record-size metrics. For file/binary streams, use byte limits and checksums instead of NDJSON line limits.

### 14.1. Processing Each Record Exactly Once Is a Business Problem

HTTP streaming does not provide exactly-once processing by itself. If the consumer writes to a database and crashes before updating the checkpoint, the record may be redelivered. If it updates the checkpoint before committing data, the record may be lost. Design transactions/outboxes/idempotency to fit your sink and source contracts.

### 14.2. JSON Schema and Versioning

Each line should carry a schema version or adhere to an endpoint-level version contract. Consumers should:

- Permit additive fields if the contract is backward-compatible.
- Reject or quarantine incompatible fields/types.
- Never treat a missing required field as a successful record.
- Distinguish schema errors from network errors.
- Define a policy for unknown event types.

A line that parses as valid JSON does not automatically conform to the business schema.

## 15. Testing with MockWebServer: Chunks Do Not Equal Records

Use JUnit 5 and the MockWebServer test dependency. MockWebServer can send response bodies in small chunks to prove the parser does not rely on network/HTTP chunk boundaries.

### 15.1. Two Records Split Across Many Chunks

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.PushbackReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class NdjsonStreamingTest {

    @Test
    void parsesRecordsAcrossArbitraryHttpChunks() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            String ndjson =
                    "{\"id\":\"A-1\",\"status\":\"PAID\"}\n"
                    + "{\"id\":\"A-2\",\"status\":\"PENDING\"}\n";

            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type",
                            "application/x-ndjson; charset=utf-8")
                    .setChunkedBody(ndjson, 5));

            HttpClient client = HttpClient.newHttpClient();
            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(server.url("/export").toString()))
                    .timeout(Duration.ofSeconds(5))
                    .header("Accept", "application/x-ndjson")
                    .GET()
                    .build();

            HttpResponse<InputStream> response = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            assertEquals(200, response.statusCode());

            List<String> lines = new ArrayList<>();
            try (InputStream body = response.body();
                 PushbackReader reader = new PushbackReader(
                         new InputStreamReader(
                                 body, StandardCharsets.UTF_8), 1)) {
                String line;
                while ((line = NdjsonJdkClient.readLineBounded(
                        reader, 4096)) != null) {
                    lines.add(line);
                }
            }

            assertEquals(2, lines.size());
            assertTrue(lines.get(0).contains("\"A-1\""));
            assertTrue(lines.get(1).contains("\"A-2\""));
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

The test sends NDJSON in chunks of at most 5 bytes. A single JSON record is split across multiple chunks, yet the line parser still reads two exact records. That is what this test proves: **an HTTP chunk boundary is not a record boundary**.

Using `NdjsonJdkClient.readLineBounded` as a helper requires making it `static` with appropriate visibility in the test package; in the earlier production source it was `private`, so either adjust its visibility when extracting classes or test through public `streamOrders(...)` with a spy consumer. Never downgrade the parser to `split` just for test convenience.

### 15.2. Testing CRLF and EOF Without a Trailing Newline

Construct a body:

~~~text
{"id":"A-1","status":"PAID"}\r\n
{"id":"A-2","status":"PENDING"}
~~~

The parser must read two records: the first terminated by CRLF, the second terminated by EOF. A contract may require a final newline, so know your policy and test accordingly. If the producer contract mandates a trailing newline, validate it rather than silently accepting its absence.

### 15.3. Testing an Oversized Record

Create a line longer than `maxChars` and verify the parser errors before holding the entire record. Do not use only tiny bodies in unit tests; verify byte/chunk behavior and ensure this error never turns into a successful partial export.

### 15.4. Testing Mid-Record Disconnects

MockWebServer supports socket policies to simulate disconnects before/during a response. You can enqueue a response with an incomplete JSON body and a disconnect-during-body policy. Verify:

- The client receives complete records emitted prior to the error.
- The incomplete trailing record is not parsed as successful.
- The body/connection is closed.
- The job is marked incomplete/error.
- The checkpoint reflects only committed records.
- Retry/resume does not fire if no cursor/idempotency contract exists.

Exact `SocketPolicy` APIs vary by MockWebServer version; pick the policy matching your version and never assume disconnects always happen at an exact byte boundary.

## 16. Observability for Response Streaming

A single request duration metric is inadequate for describing a stream. Track:

| Metric | Meaning |
| --- | --- |
| `http.client.stream.duration` | Total duration of the response stream |
| `http.client.stream.time_to_headers` | Time to status/headers |
| `http.client.stream.inter_record_gap` | Elapsed time between records |
| `http.client.stream.records` | Total records parsed/committed |
| `http.client.stream.bytes_received` | Body bytes received |
| `http.client.stream.record_size` | Record size distribution |
| `http.client.stream.processing_lag` | Time from receipt to processing/commit |
| `http.client.stream.cancelled` | Cancelled streams |
| `http.client.stream.incomplete` | Streams that failed before finishing |
| `http.client.stream.decode_errors` | UTF-8/JSON/schema failures |
| `http.client.pool.pending` | Waiting for connection/stream resources |
| `http.client.stream.resume_count` | Reconnect/resume attempts |

These metric names are illustrative and not guaranteed to be auto-generated by frameworks. Use low-cardinality tags such as downstream, endpoint template, media type, and status class. Never attach order IDs, raw URLs, customer IDs, or NDJSON contents to metrics.

### 16.1. Log by Record Index, Never Log Raw Records

When a JSON line fails, log:

- Request/correlation ID.
- Endpoint template.
- Record index or sequence.
- Error category (`MALFORMED_UTF8`, `INVALID_JSON`, `SCHEMA_MISMATCH`).
- Record byte/character count if non-sensitive.
- Stream state (`OPEN`, `COMPLETED`, `CANCELLED`, `INCOMPLETE`).

Never log raw bodies/records if they may contain PII, access tokens, or sensitive business data.

### 16.2. Measure Bytes and Records Separately

A tiny JSON record and a record with a huge Base64 field have vastly different costs. Tracking both bytes and record counts reveals streams with few records but giant payloads, or streams with millions of tiny records causing CPU overhead.

## 17. Common Mistakes

**“One TCP read equals one JSON record.”** False. TCP is a byte stream; a read can return half a line or many lines.

**“One HTTP/1.1 chunk equals one NDJSON record.”** False. Chunk framing and newline framing are two independent layers.

**“An HTTP/2 DATA frame is a record boundary.”** False. A single record can span multiple frames.

**“NDJSON is a JSON array without the square brackets.”** No. Each line is an independent JSON value, not a single JSON array document.

**“Multi-line pretty-printed JSON is still NDJSON.”** No, if newline formatting breaks record boundaries.

**“`Content-Type: application/json` can always use `bodyToFlux(DTO)`.”** Not automatically; the media type and codec must match the agreed streaming format.

**“`bodyToFlux` means the whole pipeline automatically uses unboundedly small memory.”** False. Codec buffers, prefetch, queues, and consumers can still retain data.

**“`collectList` is convenient so use it for every stream.”** Wrong for large responses; it keeps all records in memory until the stream ends.

**“Once headers arrive, the connection is free.”** False. An open body stream can still hold a connection or HTTP/2 stream.

**“Leaving `InputStream` open and returning it outward needs no owner.”** False. You must define ownership, close/cancel responsibility, and resource lifecycle.

**“Response timeout always bounds the gap between two NDJSON lines.”** No. You need an idle timeout with matching semantics.

**“Retrying the entire stream after a disconnect creates no duplicates.”** False. Records before the failure may already have been committed.

**“EOF always proves the export is complete.”** Not if the contract requires a completion marker, record count, checksum, or snapshot ID.

**“SSE and NDJSON are both newline-delimited text so they share one parser.”** False. SSE has distinct event framing and fields.

**“Proxy buffering does not affect streaming.”** False. Proxies, compression, and server flush behavior can batch data.

**“Client cancel means the server rolled back.”** False. Cancellation does not guarantee stopping server-side processing.

**“Increase the buffer to silence line-too-long errors.”** That can mask abnormal payloads and inflate memory. Verify schema limits first.

**“Log the whole failing line for debugging.”** Can expose PII, tokens, or business data; log metadata and error categories instead.

## 18. Implementation Checklist

- [ ] API contract specifies whether a response body carries NDJSON or another format.
- [ ] `Content-Type` and charset agreed between producer and consumer.
- [ ] Each NDJSON record is a single JSON value on one line.
- [ ] Empty-line and trailing-line-at-EOF policies defined.
- [ ] Parsing never relies on TCP reads, HTTP chunks, or HTTP/2 frames.
- [ ] Streaming body handler used for large responses.
- [ ] Caps enforced on line/record size and decompressed bytes.
- [ ] UTF-8 decoding has an explicit error policy.
- [ ] JSON/schema validation failures separated from network errors.
- [ ] JDK `InputStream`/`ofLines` closed on all branches.
- [ ] RestClient processes body inside `exchange` callback and never leaks unowned raw streams.
- [ ] WebClient uses decoder/codec matching the NDJSON media type.
- [ ] Reactive consumer uses bounded prefetch, queues, and concurrency.
- [ ] Blocking record processing never runs on the event loop.
- [ ] Records are never collected in full if the response can be large.
- [ ] Separate response/header, inter-record idle, and whole-stream deadlines configured.
- [ ] Consumer cancellation releases body, connections, and buffers.
- [ ] Proxy buffering/compression tested in staging.
- [ ] Mid-record disconnect marks stream incomplete, never success.
- [ ] Cursors/sequences/checkpoints used when the API supports resuming.
- [ ] Processing is idempotent or deduplicates when duplicates are possible.
- [ ] Retries are bounded and resume from committed checkpoints.
- [ ] Metrics measure records, bytes, record size, latency, cancellations, and incomplete streams.
- [ ] Logs exclude raw records, access tokens, and sensitive data.
- [ ] Tests cover chunks split mid-record, multiple records per chunk, CRLF, and EOF.
- [ ] Tests cover oversized lines, malformed UTF-8/JSON, and mid-stream disconnects.
- [ ] Tests cover body close/cancel and connection pool reuse.
- [ ] Tests verify proxy buffering/streaming latency when proxies sit in the path.

## 19. Comprehensive Practical Exercise

You need to download an Orders export that can contain millions of records, each with `id`, `status`, `sequence`, and `updatedAt`. The API returns `application/x-ndjson` and may disconnect after some time.

1. Write an NDJSON contract specifying UTF-8, one JSON object per line, LF/CRLF, empty lines, and final newline.
2. Explain why `Transfer-Encoding: chunked` is not a record delimiter.
3. Implement a bounded line reader handling LF/CRLF/EOF with a 64 KB cap and strict UTF-8 decoding.
4. Use JDK `BodyHandlers.ofInputStream()` to read records and commit in bounded batches.
5. Use `BodyHandlers.ofLines()` for a simpler variant; compare record-size bounding against the custom parser.
6. Use Spring `RestClient` `exchange(...)` to read the body in the callback; prove the response closes even when the consumer throws an exception.
7. Use WebClient `bodyToFlux(OrderEvent.class)` with the NDJSON media type; verify the actual codec.
8. Configure appropriate `limitRate`/`publishOn` prefetch and measure peak in-flight processing.
9. Write a MockWebServer test splitting a JSON record across multiple HTTP chunks and verify the parser succeeds.
10. Write tests for CRLF, final record without newline, empty lines, and lines exceeding the cap.
11. Simulate a disconnect after record 100; checkpoint only committed records.
12. Design an `afterSequence` cursor or snapshot token per API contract for resuming.
13. Re-emit the last record on resume and verify the sink deduplicates by sequence/event ID.
14. Simulate proxy buffering and compare server flush timing against client record arrival timing.
15. Add metrics for records/sec, bytes/sec, inter-record gap, processing lag, and incomplete count.
16. Test gzip compression and bound decompressed body/record sizes.
17. Cancel the consumer after 100 records; verify stream/body release.
18. Verify 401/403/429/503 errors before the body and classify them separately from mid-stream JSON errors.
19. Run concurrent streams under load and inspect connection pool, HTTP/2 streams, and memory.
20. Produce a completeness report: record count, final sequence, snapshot/cursor, and complete/incomplete status.

### Self-Check Questions

**1.** How are NDJSON records delimited?  
**Answer:** By LF or CRLF newlines per contract; not by TCP reads, HTTP chunks, or HTTP/2 DATA frames.

**2.** Can a single HTTP response contain multiple JSON records?  
**Answer:** Yes. One response body can be an NDJSON stream of many JSON values, one per line.

**3.** Why can `read(byte[])` not be used directly as a record parser?  
**Answer:** TCP/client reads have arbitrary sizes and can hold a partial record or multiple records.

**4.** Does HTTP/1.1 chunked transfer replace NDJSON newlines?  
**Answer:** No. The HTTP client dechunks at the transport layer; NDJSON newlines delimit records at the application layer.

**5.** Why must a line's length be bounded?  
**Answer:** A body lacking newlines or containing a maliciously huge record can grow the parser buffer and cause memory exhaustion.

**6.** Why avoid `collectList()` on a large export?  
**Answer:** It holds all records in memory until the stream ends.

**7.** Where should `RestClient` process a stream?  
**Answer:** Inside the `exchange` callback, where the body is read and closed within the same response lifecycle.

**8.** Does WebClient `bodyToFlux()` guarantee the entire system never buffers large amounts?  
**Answer:** No. Codec limits, prefetch, downstream queues, record sizes, and proxy/server buffers still must be controlled.

**9.** If the connection resets after 1,000 records committed, can you retry the entire export?  
**Answer:** Not blindly. You need cursors/checkpoints and idempotent processing/dedup to avoid losing or duplicating records.

**10.** Does EOF always prove a snapshot is complete?  
**Answer:** Not if the contract requires a completion marker, expected count, checksum, or snapshot metadata.

> **Key takeaway:** A streaming response is **one HTTP exchange whose body is read incrementally**. NDJSON sets record boundaries with newlines; HTTP chunking, TCP reads, and HTTP/2 frames are merely how bytes are transported. Use a bounded parser with strict UTF-8, manage response lifecycles, backpressure, and cancellation; if a stream fails mid-way, resume only from checkpoints per contract and handle duplicates idempotently.
