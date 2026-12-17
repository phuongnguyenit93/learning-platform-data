# Request Compression and Server Support Conditions

In service-integration applications, an HTTP request may carry tens of kilobytes of JSON, a multi-megabyte event batch, or a document bound for a partner system. **Compressing request bodies** reduces the number of bytes sent over the network, saving bandwidth and transfer time for sufficiently large payloads, at the cost of CPU, memory, and one critical constraint: **the target service and intermediaries must know how to decompress the request**.

This lesson belongs to the **HTTP Requests** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The focus is compressing outbound request data in an HTTP client, distinguishing `Content-Encoding`, `Accept-Encoding`, and `Content-Type`; verifying server compression support; handling `415 Unsupported Media Type`; practicing with JDK `HttpClient` on Java 21 and Spring `RestClient`/`WebClient`; and testing compressed requests over unstable networks.

The goal is not "turn on gzip for every request," but rather **compress only requests permitted by the service contract, preserve exact data meaning after decompression, and handle unsupported destinations cleanly**.

## 1. What Problem Does Request Compression Solve?

Suppose a sales system needs to sync 10,000 inventory events to an analytics service. The body is a JSON array repeating field names such as `sku`, `warehouseId`, `quantity`, and `timestamp`. Data of this shape has many repeated patterns, so gzip can cut payload size substantially.

```text
Original JSON:                   1,200 KiB
Gzip compressed (illustrative):    180 KiB
Body bytes saved:                1,020 KiB

Request before compression:      JSON bytes
Request after compression:       gzip(JSON bytes)
Server:                          gunzip(request body) → JSON bytes → JSON parser
```

The numbers above **are illustrative only**: compression ratios depend on actual content. Repetitive JSON compresses well; already-compressed data like JPEG or ZIP, or random bytes, may not shrink and can even grow due to framing overhead.

Reducing body size pays off most when **transfer time or bandwidth is the bottleneck**. It may not improve latency for tiny bodies, fast links where client/server CPU is busy, or servers that buffer the whole body in memory before decompressing.

| Scenario | Consider Request Compression? | Why? |
|---|---|---|
| Large JSON batches with repeated keys | Yes, if supported by server | Data compresses well, cutting wire bytes |
| Small JSON of a few hundred bytes | Usually no | CPU and header overhead can outweigh savings |
| Uploading already-compressed JPEG/PNG/ZIP | Usually no | Poor compression ratio; wastes CPU and time |
| Large text/CSV/XML uploads | Potentially | Text formats usually compress well |
| Continuous data streaming | Requires custom design | Needs streaming compression, backpressure, memory caps, and timeouts |
| Request mixing secrets with externally controlled data | Requires risk review | Compressed size can sometimes leak info via side channels |

A sound compression decision weighs the **API contract**, **payload size and compressibility**, **CPU/memory cost**, **deadlines**, and **gateway traversal**.

## 2. Core Mechanism: `Content-Type` Differs from `Content-Encoding`

Consider an HTTP request sending gzipped JSON:

```http
POST /v1/events/batch HTTP/1.1
Host: events.example.com
Content-Type: application/json
Content-Encoding: gzip
Accept: application/json
Authorization: Bearer <access-token>

[gzip-compressed bytes of a JSON document]
```

The headers play **distinct** roles:

| Header | Meaning in Request | Example | Related to Request Compression? |
|---|---|---|---|
| `Content-Type` | Media type of the representation before content coding is applied | `application/json` | Still JSON even though the body is gzipped |
| `Content-Encoding` | Content codings **already applied to the body** | `gzip` | **Yes**: instructs the server to decompress before parsing the representation |
| `Accept` | Media types the client wants in the response | `application/json` | Does not describe whether the request body is compressed |
| `Accept-Encoding` in **request** | Content codings the client accepts for the **response** | `gzip, br` | **Not** a signal that "the server accepts gzipped requests" |
| `Content-Length` if present | Byte count of the HTTP message content actually transmitted under framing | Length of **compressed bytes** | Let the HTTP client/transport calculate accurately |
| `Transfer-Encoding` (HTTP/1.1) | Wire transfer/framing mechanism for message content | `chunked` | Distinct from content codings like gzip |

After decompression, the request body must still conform to `Content-Type: application/json`. If the original body was XML while the header claims JSON, gzip **will not fix** the wrong media type. Similarly, sending `Content-Encoding: gzip` with uncompressed JSON bytes violates the contract.

### Compressed Request Processing Flow

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant G as Proxy / Gateway
    participant S as API server
    C->>C: Serialize object to UTF-8 JSON
    C->>C: gzip(JSON bytes)
    C->>G: POST + Content-Type: application/json<br/>Content-Encoding: gzip
    G->>S: Forward valid bytes/headers
    S->>S: Receive body, check content coding
    S->>S: Enforce size limits and gunzip
    S->>S: Parse JSON + validate schema
    S-->>G: HTTP response
    G-->>C: HTTP response
```

In practice, a gateway may compress/decompress or block requests depending on configuration. Any layer tasked with inspecting the body must either understand the encoding or sit after the decompressor; inspecting Java client code alone never proves end-to-end support.

## 3. Request Compression Is Not Response Compression Negotiation

This is the most common mistake when configuring HTTP clients.

### 3.1. Client Requests Compressed Responses via `Accept-Encoding`

```http
GET /v1/reports/daily HTTP/1.1
Host: reports.example.com
Accept: application/json
Accept-Encoding: gzip, br
```

`Accept-Encoding` **in a request** advertises the content codings **the client can decode in the response**. The server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[gzip bytes of JSON response]
```

That is **response compression**, and does not say the server can accept `POST` with `Content-Encoding: gzip`. Even when the JDK or an HTTP transport supports automatic or configurable response decompression, that capability **does not imply** automatic request compression.

### 3.2. Client Sends Compressed Requests via `Content-Encoding`

```http
POST /v1/events/batch HTTP/1.1
Host: events.example.com
Content-Type: application/json
Content-Encoding: gzip

[gzip bytes of JSON request]
```

`Content-Encoding: gzip` describes a transformation already applied to the request body. To succeed, the server/gateway must **permit** this coding and **decompress** before feeding the representation to the JSON parser.

A frequent misreading:

```text
Client:     Accept-Encoding: gzip
Assumed:    server accepts gzipped request bodies
Reality:    client is stating it can receive gzipped responses
```

### 3.3. `Accept-Encoding` in a **Response** Can Hint Supported Request Codings

Under HTTP semantics, when rejecting a request with an unsupported content coding, a server may return `415 Unsupported Media Type` along with an **`Accept-Encoding` response header** indicating which content codings are accepted on future requests:

```http
HTTP/1.1 415 Unsupported Media Type
Accept-Encoding: identity
Content-Type: application/problem+json

{"type":"about:blank","title":"Unsupported request content coding","status":415}
```

In this example, the server states it accepts only `identity` (no content coding applied), per the endpoint's specific contract. `Accept-Encoding` on a **response** means something different from the same header on a **request**. Never assume every server returns it; many APIs only document support in specs or return `415` without hints.

| Where Header Appears | What Is the Sender Declaring? |
|---|---|
| Request: `Accept-Encoding: gzip` | Client accepts gzipped responses |
| Request: `Content-Encoding: gzip` | Body sent by client **is gzipped** |
| Response: `Content-Encoding: gzip` | Body returned by server **is gzipped** |
| Response: `Accept-Encoding: identity, gzip` | Server may advertise codings supported for **requests** |
| Response: `Vary: Accept-Encoding` | Caches must vary response variants by request `Accept-Encoding` |

**Remember header direction before deciding.** Never treat `Vary: Accept-Encoding`, response compression support, or server compression settings as evidence that the server decompresses requests.

## 4. How Must Server Support Be Verified?

**Do not enable compression for all requests simply because gzip is widespread.** The receiving system must properly decompress inbound payloads and the endpoint must permit that request coding.

### 4.1. Five Conditions to Satisfy

1. **Allowed by API contract:** endpoint docs explicitly state `Content-Encoding: gzip` is supported for the method, path, and body type.
2. **Accepted by gateway/proxy:** proxies do not strip the header, reject payloads unexpectedly, or corrupt headers/bodies.
3. **Server decompresses inbound bodies:** the request pipeline passes decompressed bytes to the JSON/XML parser; having **response compression** enabled is not enough.
4. **Appropriate resource limits:** limits exist on compressed size, decompressed size, expansion ratio, decompression time, and concurrency.
5. **End-to-end testing:** a test request traverses the same TLS, gateway, load balancer, and service setup as the target environment, using non-destructive data or deduplication.

If documentation only states the server returns gzip when clients send `Accept-Encoding: gzip`, that confirms **response compression** only and says nothing about request compression.

### 4.2. Symptoms and Responses When the Server Lacks Support

| Symptom | Possible Cause | HTTP Client Action |
|---|---|---|
| `415 Unsupported Media Type` on `Content-Encoding: gzip` | Server/endpoint rejects this coding, or rejects the media type | Inspect error body and response `Accept-Encoding` if present; check contract |
| `400 Bad Request` | Corrupted gzip stream, invalid JSON after gunzip, or gateway mishandling | Compare compressed bytes, headers, and server logs; do not retry infinitely |
| `413 Content Too Large` | Exceeds compressed or decompressed size limit | Check limits and split batches if permitted by contract |
| `502/503` from gateway | Gateway/origin error or failure handling payload | Separate infrastructure failures from encoding support errors |
| Timeout during upload/decompression | Slow CPU/bandwidth/streaming or overloaded upstream | Apply timeouts/deadlines, inspect metrics, and cap concurrency |
| `2xx` but wrong data processed | Parser read wrong body, middleware double-decompressed, schema mismatch | Test data semantics and reconcile rather than checking status alone |

**`415` can relate to either `Content-Type` or `Content-Encoding`.** For instance, a server may support JSON without gzip, or support gzip on an XML-only endpoint. Check **both headers** and the actual wire bytes.

### 4.3. Do Not Use `415` Responses as Default Runtime Probing

Some systems can detect support from `415` and `Accept-Encoding`, yet you should not fire side-effecting requests just to see whether they get rejected. For `POST /payments` or `POST /reservations`, a timeout or unclear state **does not guarantee** the destination ignored the request.

Practical workflow:

- Prefer **API specifications, partner documentation, and controlled integration tests**.
- Configure compression support at the **endpoint/partner** level rather than globally across all hosts.
- If a server changes behavior, use a feature flag or config toggle to disable compression without editing business logic.
- If falling back to an uncompressed request after an error, do so only under a **contract-permitted policy**, with an idempotency key or safe/idempotent method and remaining deadline.
- Never loop infinitely retrying or switching codings simply because the server returned `415`, `400`, or because the client failed to parse a response.

## 5. Gzip Compression: Correct Order of Serialization, Compression, and Headers

A typical integration HTTP call follows these steps:

```text
Business object
     │
     ▼
JSON serializer → raw JSON bytes (UTF-8)
     │
     ▼
Check threshold and compressibility
     │
     ├── Uncompressed → JSON bytes, omit Content-Encoding
     │
     └── Gzip → gzip(JSON) bytes, Content-Encoding: gzip
                    │
                    ▼
HTTP request: Content-Type application/json
              Content-Length from actual transmitted bytes (computed by transport)
                    │
                    ▼
Server: decompress if present → parse JSON → business validation
```

Notes on **ordering**:

- **Serialize first, compress second.** Compressing Java `toString()` output is not valid schema-compliant JSON serialization.
- If the body is **uncompressed**, typically **omit `Content-Encoding`**; `identity` represents no transformation in HTTP, yet adding the header is unnecessary in normal requests.
- If the body **is gzipped**, include `Content-Encoding: gzip` so the server knows to decompress.
- `Content-Type` remains the original media type, such as `application/json`—**never change it to `application/gzip`** just because JSON is sent with gzip content coding.
- Never set `Content-Length` to the uncompressed JSON size when sending compressed bytes. Let the client/transport compute framing.
- Compressing twice while declaring one coding leaves the server one layer short of decoding. If multiple codings are chained, the header must list them in exact application order per HTTP semantics; for typical integrations, stick to **a single gzip layer** when needed.

### Request Compression Differs from `Transfer-Encoding`

In HTTP/1.1, `Transfer-Encoding: chunked` is a message framing mechanism. It allows streaming content in chunks and does not mean the body is compressed. In HTTP/2, transport framing works differently and does not use `Transfer-Encoding: chunked` the same way.

Both can coexist:

```text
Content-Encoding: gzip
Transfer-Encoding: chunked   (on HTTP/1.1 when appropriate)

Meaning: the body is gzip bytes, transmitted using chunked framing.
```

The server processes HTTP framing first, then applies content-coding decompression. Never manually add `Transfer-Encoding` to "turn on gzip," and never use `Content-Encoding` as a substitute for framing.

## 6. JDK HttpClient (Java 21): Explicit Request Compression with `GZIPOutputStream`

`java.net.http.HttpClient` in Java 21 supports sending `byte[]` bodies via `HttpRequest.BodyPublishers.ofByteArray(...)`. A transparent pattern serializes JSON to UTF-8, gzip-compresses it, and attaches the header only when **actually sending compressed bytes**.

The example below illustrates an HTTP client for an event-sync API. To focus on compression, the input is **JSON already properly serialized** by the caller; in real projects, use a JSON serializer such as Jackson to generate bytes from DTOs rather than concatenating user data into strings.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.zip.GZIPOutputStream;

public final class EventBatchClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    private final URI endpoint = URI.create(
            "https://events.example.com/v1/events/batch");

    public HttpResponse<String> submit(
            String serializedJson,
            boolean endpointSupportsGzip
    ) throws IOException, InterruptedException {

        byte[] original = serializedJson.getBytes(StandardCharsets.UTF_8);
        byte[] payload = original;
        boolean compressed = false;

        // Threshold and savings ratio are illustrative; measure on real data.
        if (endpointSupportsGzip && original.length >= 2048) {
            byte[] gzipped = gzip(original);
            if (gzipped.length < original.length * 0.90) {
                payload = gzipped;
                compressed = true;
            }
        }

        HttpRequest.Builder builder = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .header("Accept",
                        "application/json, application/problem+json");

        if (compressed) {
            builder.header("Content-Encoding", "gzip");
        }

        HttpRequest request = builder
                .POST(HttpRequest.BodyPublishers.ofByteArray(payload))
                .build();

        // HttpClient computes transmitted length from the publisher;
        // do not manually set Content-Length to the original JSON size.
        try {
            return client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw ex;
        }
    }

    public static byte[] gzip(byte[] original) throws IOException {
        try (ByteArrayOutputStream out = new ByteArrayOutputStream();
             GZIPOutputStream gzip = new GZIPOutputStream(out)) {
            gzip.write(original);
            gzip.finish();
            return out.toByteArray();
        }
    }
}
```

**Explaining the decisions in the code:**

1. `original` holds UTF-8 JSON bytes preserving the schema prior to compression.
2. `endpointSupportsGzip` must come from **endpoint contract/configuration**, not inferred from request `Accept-Encoding`.
3. Only attempt gzip when the body reaches a threshold. If compression saves too little space, send raw bytes and **omit `Content-Encoding`**.
4. `Content-Type: application/json` stays the same on both branches.
5. Use `BodyPublishers.ofByteArray(payload)` so the client transmits the exact chosen bytes; avoid passing raw JSON to the publisher while accidentally setting the gzip header.
6. Set connect and request timeouts. Gzip needs an appropriate CPU/memory budget and an overall deadline when a business flow calls multiple services.
7. The example returns `HttpResponse<String>` so the adapter layer evaluates status and response media type. `send()` does not throw by default solely because status is `415`, `429`, or `503`.

**What to add for production:** bearer token/mTLS auth per contract; JSON serializer and validation; `4xx`/`5xx` classification; batch size caps; idempotency logic; metrics for pre/post-compression byte counts and compression duration; deadline-bounded retries; and never logging sensitive bodies or tokens. In high-throughput apps, **reuse one `HttpClient`** instead of building a new one per call.

### Reading a `415` Response with Encoding Guidance

Illustrative status handling at the adapter layer:

```java
HttpResponse<String> response =
        batchClient.submit(json, true);

if (response.statusCode() == 415) {
    String acceptedRequestCodings =
            response.headers().firstValue("Accept-Encoding")
                    .orElse("(not advertised by server)");
    // Record advertised codings; do not auto-retry POST immediately.
    throw new IllegalStateException(
            "Upstream rejected request encoding; Accept-Encoding: "
            + acceptedRequestCodings);
}
```

The code does not immediately mutate the coding and resend. Any fallback attempt must be governed by the contract, whether the request might already have executed, idempotency keys, and remaining deadline.

### Verifying Bytes Are Actually Gzipped

At the byte level, gzip streams typically begin with magic bytes `1F 8B`. Nevertheless, **checking the first two bytes alone does not prove the entire stream is valid**. In tests, decompress the entire body with `GZIPInputStream` and compare decompressed bytes against the original JSON:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.util.zip.GZIPInputStream;

public static byte[] gunzip(byte[] compressed) throws IOException {
    try (GZIPInputStream input =
                 new GZIPInputStream(new ByteArrayInputStream(compressed))) {
        return input.readAllBytes();
    }
}
```

`readAllBytes()` here is intended for **bounded test data**; production servers must never decompress untrusted payloads unboundedly into memory.

## 7. Spring Framework 6.1 RestClient: `body(byte[])` and `Content-Encoding`

`RestClient` supports sending binary payloads via `body(byte[])`. Once a DTO is serialized to JSON and gzipped, headers can be set accordingly without manually constructing a JDK `HttpRequest`. In a Spring Boot 3.3 app with `spring-boot-starter-web`, inject the pre-configured `RestClient.Builder`:

```java
import java.io.IOException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class EventRestGateway {
    private final RestClient http;
    private final ObjectMapper mapper;

    public EventRestGateway(
            RestClient.Builder bootBuilder,
            ObjectMapper mapper) {
        this.http = bootBuilder
                .baseUrl("https://events.example.com")
                .build();
        this.mapper = mapper;
    }

    public void submitCompressed(EventBatch batch) throws IOException {
        byte[] rawJson = mapper.writeValueAsBytes(batch);
        byte[] gzipBytes = EventBatchClient.gzip(rawJson);

        http.post()
                .uri("/v1/events/batch")
                .contentType(MediaType.APPLICATION_JSON)
                .header(HttpHeaders.CONTENT_ENCODING, "gzip")
                .accept(MediaType.APPLICATION_JSON)
                .body(gzipBytes)
                .retrieve()
                .toBodilessEntity();
    }

    public record EventBatch(java.util.List<String> eventIds) {}
}
```

Here `ObjectMapper` produces JSON; `gzip` compresses those exact raw JSON bytes; and `RestClient` receives the compressed bytes. Replacing `.body(gzipBytes)` with `.body(batch)` while keeping `Content-Encoding: gzip` would let the message converter serialize the object to **uncompressed** JSON while declaring gzip in the header—a subtle bug hard to diagnose without inspecting actual request bodies.

The snippet assumes the endpoint **is confirmed to support gzip** and expects no important response body. In production, check statuses and errors like `415`, `413`, and `429`; avoid `toBodilessEntity()` when the contract returns meaningful response bodies. For threshold-based conditional compression, split byte generation and header setup cleanly as in the JDK example.

**Do not equate request body gzip with response compression settings.** Spring Boot has configuration properties to enable compression for **server responses** or matching HTTP transports, yet you must not assume they automatically gzip `RestClient` outbound requests or decompress inbound requests on the server. Verify the exact capabilities of your request factory/interceptor/filter and test over real transport.

### Be Careful When Using an Interceptor for Automatic Compression

If using a `ClientHttpRequestInterceptor` to compress requests automatically, verify:

- Does the interceptor receive **already-serialized bytes** or an unconverted object?
- Could it double-compress a request that already carries `Content-Encoding`?
- Might an old `Content-Length` header linger from the pre-compression size?
- For streaming bodies, does forcing full-body buffering spike memory?
- Which endpoints reject compression, and how are they cleanly excluded?
- Do tests exercise the exact request factory deployed to production?

Because of these interactions, global automatic compression needs careful design. For a small set of large-payload endpoints, **explicit adapter methods with clear compression policies** are usually easier to verify.

## 8. Spring Framework 6.1 WebClient: Request Compression and Streaming

`WebClient` belongs to Spring WebFlux and supports sending bytes via `bodyValue(byte[])` or suitable publishers. Example with pre-serialized, gzipped payload:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient http = WebClient.builder()
        .baseUrl("https://events.example.com")
        .build();

byte[] rawJson = mapper.writeValueAsBytes(batch);
byte[] compressed = EventBatchClient.gzip(rawJson);

Mono<Void> send = http.post()
        .uri("/v1/events/batch")
        .contentType(MediaType.APPLICATION_JSON)
        .header(HttpHeaders.CONTENT_ENCODING, "gzip")
        .accept(MediaType.APPLICATION_JSON)
        .bodyValue(compressed)
        .retrieve()
        .bodyToMono(Void.class);
```

In this snippet, `mapper` and `batch` are supplied by the application, and `gzip` has the same behavior as in the JDK section. `Mono<Void>` describes the pipeline; the HTTP request generally begins upon subscription. Note that compression here runs **before** creating the publisher, meaning memory still holds both the raw and compressed payloads; this is not streaming compression.

In Spring Boot 3.3 apps, inject the pre-configured `WebClient.Builder` to inherit application customizers and observability. That does not automatically compress requests or guarantee upstream support.

### Distinguishing Reactor Netty's Compression Setting

Some transports expose settings such as `reactor.netty.http.client.HttpClient.compress(true)`. In Reactor Netty's HTTP client, this option pertains to **requesting/handling compressed responses**; do not mistake it for a promise that every `POST`/`PUT` request body is automatically gzipped. To compress request bodies, explicitly verify how the transport transmits **gzipped bytes** and the corresponding `Content-Encoding: gzip` header.

### When Bodies Are Too Large to Buffer Whole

For batches of hundreds of megabytes or continuous streams, avoid allocating both raw and compressed `byte[]` arrays unboundedly. Consider:

- Splitting batches within record counts, compressed size, and decompressed size allowed by the server.
- Using a genuine **streaming compressor** integrated with the request body publisher/connector, respecting lifecycle and backpressure per design.
- Never closing streams before the network transport finishes reading, while still releasing streams on cancellation, error, or timeout.
- Testing multipart, streaming transfers, chunk boundaries, timeouts, and memory limits separately against the real transport.
- Measuring compression CPU cost and connection pool occupancy, because fewer bytes do not guarantee lower overall latency under high concurrency.

Exact streaming compression APIs depend on the transport, request factory, and library version. Never extrapolate from `bodyValue(byte[])` that a call is streaming or "zero-memory."

## 9. Server Side: Inbound Gzip Support Is Not Automatic

Suppose a Spring MVC server declares:

```java
@PostMapping(
        path = "/v1/events/batch",
        consumes = MediaType.APPLICATION_JSON_VALUE)
public ResponseEntity<Void> receive(@RequestBody EventBatch batch) {
    // Process batch...
    return ResponseEntity.accepted().build();
}
```

`consumes = "application/json"` restricts the **media type** accepted by the endpoint; it **does not guarantee** that the server HTTP stack decompresses `Content-Encoding: gzip`. Inbound decompression may depend on the servlet container, gateway, configured filters, or dedicated libraries.

Likewise, a common setting such as:

```properties
server.compression.enabled=true
```

in Spring Boot primarily governs **server response compression** according to framework rules and capabilities, not inbound request decompression. Inbound decompression must be verified through actual testing.

### Server Flow for Receiving a Gzipped Request

1. Enforce authentication/authorization per configuration, reading the body only at the point permitted by security middleware.
2. Inspect `Content-Encoding`: permit only contract-allowed codings, rejecting unsupported ones with an appropriate status, typically `415`.
3. Cap compressed bytes, decompressed bytes, expansion ratio, and decompression time to defend against payloads with extreme expansion ratios.
4. Decompress once in the exact declared coding order; detect malformed or truncated gzip streams.
5. Check the `Content-Type` of the decompressed representation.
6. Parse JSON/XML and validate schema/semantics; never assume successful decompression implies a valid body.
7. Emit safe metrics/logs: compressed/uncompressed sizes, decompression duration, decoder errors, without logging sensitive raw bodies.

A server may support `gzip` on only a few endpoints or only behind a specific gateway. **Host-level support does not imply every endpoint supports it**, especially when multiple services share an API gateway.

### Verifying Decompressed Data Is Actually Right

For example, a request contains:

```text
Content-Type: application/json
Content-Encoding: gzip
body = gzip({"eventId":"E-42","quantity":10})
```

The server must recover **exactly**:

```json
{"eventId":"E-42","quantity":10}
```

If the server checks headers superficially and feeds gzip bytes straight into the JSON parser, the parse failure may return `400`, masking the lack of request encoding support. Test the real server pipeline instead of guessing from annotations.

## 10. Timeouts, Retries, and Idempotency with Compressed Requests

Compression only alters **wire byte representation**, not the semantics of HTTP methods or business state.

| Scenario | What Can Be Inferred? | Strategy |
|---|---|---|
| Compression fails before HTTP send | Request was not sent if failure happened prior to dispatch | Report serialization/compression error and handle locally |
| Server returns `415` | Server rejects part of the sent representation/coding | Fix config/contract; fall back only under explicit policy |
| Timeout before response arrives | Unknown whether the server processed the request | Do not auto-retry side-effecting operations |
| `429` response | Upstream is throttling traffic | Throttle, respect `Retry-After` if appropriate and within deadline |
| `503` response | Upstream temporarily unavailable | Bounded retries only for safe/idempotent operations |
| `2xx` response | HTTP result received; body and business state still need verification | Validate response per contract |

Especially for transaction-creating `POST` calls, a connection can drop **after the server decompresses and commits the work, before the client sees the response**. Resending either an uncompressed or compressed copy can duplicate side effects unless the API supports idempotency keys or transaction lookup.

### Time Budgets Must Include Compression CPU

Suppose the business deadline has 800 ms remaining, serialization plus gzip takes 120 ms, the HTTP timeout is 700 ms, and one retry waits 100 ms. Total elapsed time can exceed the deadline even though the HTTP timeout alone is 700 ms. Design budgets to account for:

```text
Total duration =
  serialize + compress
  + connect / queue / upload / server processing / download
  + backoff + valid retries
  + parse + business handling
```

A practical optimization is **not compressing small payloads** instead of inflating timeouts to cover negligible savings.

### Each Retry Must Preserve the Exact Same Intent

When retries are allowed, attempts must keep the same JSON/schema and matching idempotency/correlation headers. Avoid re-compressing an already gzipped byte array on the second attempt; avoid silently flipping `Content-Encoding` or switching from compressed to uncompressed without checking upstream rules.

## 11. Security, Resource Limits, and Observability

Request compression impacts resources on **both client and server**. A tiny compressed payload can expand into massive data upon decompression (commonly called a *decompression bomb*). If a server only caps compressed `Content-Length` without capping decompressed bytes, memory and CPU can be exhausted.

| Risk | Mitigation to Consider |
|---|---|
| Decompression bomb / abnormal expansion ratio | Limit both compressed and decompressed bytes, decompression time, and expansion ratio |
| Client CPU exhaustion compressing thousands of requests | Cap concurrency, apply size thresholds, and measure CPU |
| Unbounded streaming bodies | Enforce deadlines, size limits, cancellation, and backpressure |
| Corrupted or truncated gzip stream | Decoder must detect errors and fail cleanly |
| Intermediary alters body without updating header | Test end-to-end rather than trusting client settings alone |
| Compressed size leaks information | Assess side-channel risk when mixing secrets with attacker-controlled input |
| Logging compressed or sensitive bodies | Log metadata only; mask tokens and personal data |
| Request hash/signature mismatch | Compute digests/signatures on the exact representation bytes and canonicalization defined by the API contract |
| Retries duplicate requests after timeout | Idempotency keys and business reconciliation |

**Observability should capture both benefits and costs of compression:**

- Pre-compression and post-compression byte counts (via histograms/gauges or suitable metrics; never attach body values as labels).
- Savings ratio = `1 - compressedBytes / originalBytes`, recorded on payloads where compression actually ran.
- Time spent serializing, gzipping, uploading, and awaiting/processing responses.
- Rates of compressed requests, uncompressed requests, `415`, `413`, decompression failures, timeouts, and retries.
- Broken down by **target service/endpoint template**, not by URLs with dynamic identifiers.
- Correlation/trace IDs linking client, gateway, and server records while protecting tokens and secret payloads.

For instance, if compression ratio is high yet p95 latency climbs, inspect client/server CPU or queues before assuming gzip helps. If `415` spikes after a deployment, check whether `Content-Encoding` was newly enabled on an unsupported endpoint.

## 12. Testing Request Compression Properly

Unit testing a `gzip` helper proves **the codec works**, not that the destination server accepts compressed requests. Combine unit tests with integration tests using an HTTP mock server (WireMock, MockWebServer, or a test server) that records request headers and **actual transmitted body bytes**.

### 12.1. Test Matrix

| Scenario | Input / Upstream Behavior | What to Verify |
|---|---|---|
| Small JSON body | 300 bytes, server supports gzip | Client skips compression per threshold; omits `Content-Encoding` |
| Large, repetitive JSON body | Tens of KB with repeated fields | Sent body is gzip bytes; `Content-Encoding: gzip` present |
| Incompressible body | Random or already-compressed data | Sent uncompressed per policy without `Content-Encoding` |
| Server supports gzip | Decompresses and parses JSON cleanly | Decompressed bytes match original input |
| Server does not support | Returns `415` with/without `Accept-Encoding` | Reports clean error; does not auto-retry `POST` |
| Wrong Content-Type | JSON bytes after gunzip, header says `application/xml` | Classifies media type error and checks headers |
| Header says gzip, body is raw | Server decoder rejects | Test actual bytes, not just header presence |
| Corrupted/truncated gzip body | Missing trailing bytes | Decoder catches error without parsing partial JSON |
| Small compressed body expands huge | Abnormal expansion ratio | Server enforces decompressed size limit |
| Gateway rejects Content-Encoding | Sent through real proxy | Identifies rejecting hop and avoids assuming origin support |
| Server only compresses responses | Request has `Accept-Encoding: gzip` | Client does not auto-enable request gzip from response capability |
| Timeout during upload | Upstream stalls/closes connection | Deadlines, cancellation, and network error classification |
| Timeout after server processed | No response received for `POST` | Does not send duplicate transaction without deduplication |
| Valid retry | Safe/idempotent request hits transient error | No double compression; preserves content and headers |
| Signed payload | Hash/digest per contract | Signature matches actual transmitted byte representation |

### 12.2. Round-Trip Compression/Decompression Unit Test

This JUnit 5 test checks byte-for-byte fidelity using the `gzip` and `gunzip` helpers shown earlier:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class RequestCompressionTest {
    @Test
    void gzipRoundTripPreservesJsonBytes() throws Exception {
        String json = "{\"sku\":\"ABC-123\",\"quantity\":2}";
        byte[] original = json.getBytes(StandardCharsets.UTF_8);

        byte[] compressed = EventBatchClient.gzip(original);
        byte[] restored = gunzip(compressed);

        assertArrayEquals(original, restored);
        assertEquals((byte) 0x1f, compressed[0]);
        assertEquals((byte) 0x8b, compressed[1]);
    }
}
```

Here `gunzip` is the test helper defined in Section 6. This test **does not verify** that the HTTP client sets `Content-Encoding` properly or that a server actually decompresses it. For full coverage, a mock server must capture the request, check headers, and gunzip the captured body itself.

### 12.3. Integration Tests Should Verify End-to-End Behavior

With a simulated server, set up expectations like:

```text
1) Client sends POST /v1/events/batch to mock server.
2) Mock captures full request body and headers.
3) If Content-Encoding = gzip:
     - gunzip body
     - assert decompressed bytes match serialized JSON
     - assert Content-Type = application/json
4) If request lacks Content-Encoding:
     - assert raw body matches JSON and policy allows uncompressed
5) Mock returns responses:
     a) 202 Accepted
     b) 415 + Accept-Encoding: identity
     c) 400 with corrupted gzip
     d) 413 for oversized payload
     e) 503
     f) delay/disconnect
6) Assert client handles every case per contract and deadline.
```

**Test both "unnecessary compression" and "unsupported compression,"** not only the happy-path gzip flow. Reliable compression needs a safe fallback or rejection path for endpoints that do not accept the coding.

## 13. Practical Scenario: Syncing Events to a Partner

A service running Java 21 + Spring Boot 3.3 needs to send event batches to `POST /v1/events/batch`. Partner requirements:

- UTF-8 JSON, `Content-Type: application/json`.
- Supports `Content-Encoding: gzip` on the batch endpoint; does **not** support compression on `POST /v1/events/single`.
- Maximum 5 MiB per batch after decompression; wire byte count and record count also have separate limits.
- Typical response is `202 Accepted`; processing may run asynchronously.
- Request carries a unique `batchId` for partner deduplication/reconciliation per contract.

A sound design:

1. **Build bounded batches:** before sending, serialize objects to JSON bytes; verify record count and **uncompressed** size do not exceed 5 MiB.
2. **Select coding per endpoint:** for batch, compress when past the threshold and yielding sufficient savings; for single, always send raw JSON.
3. **Match headers to actual bytes:** `Content-Type: application/json` is always present; `Content-Encoding: gzip` appears only when bytes were actually gzipped.
4. **Respect deadlines:** serialization, gzip, and upload all fit inside the business budget; prevent one large batch from starving worker threads.
5. **Reconcile via `batchId`:** `202` means upstream accepted the batch for processing per contract, not necessarily that every event is applied. On timeout, query batch status or retry with the same idempotency key per partner rules.
6. **Observe and test:** track saved bytes, `415`, `413`, latency, and decompression failures; run integration tests through the same gateway used in production.

If a new environment deploys a different gateway that starts returning `415`, **disable request compression for the affected endpoint via configuration**, investigate capabilities and headers, and keep `batchId` intact to avoid duplicate batches. Never flip compression on for every outbound request in the system just because one batch endpoint supports it.

## 14. Self-Check Questions

1. What does having both `Content-Type: application/json` and `Content-Encoding: gzip` in a request mean? In what order must the server process them?
2. Why does `Accept-Encoding: gzip` in a request **not confirm** that the server accepts gzipped request bodies?
3. What information can `Accept-Encoding` inside a `415` response provide?
4. When does `415` relate to `Content-Type`, and when does it relate to `Content-Encoding`?
5. Why should you not compress every JSON body, including tiny payloads?
6. If gzipped bytes are 300 KiB and raw JSON is 3 MiB, which byte count should `Content-Length` (if present) reflect?
7. In Spring Boot, does enabling **response compression** guarantee controllers automatically decompress gzipped requests?
8. Why can sending `body(batch)` while declaring `Content-Encoding: gzip` fail on `RestClient`?
9. When does `WebClient.bodyValue(byte[])` still incur high memory overhead, and what else does streaming compression require?
10. Why is checking gzip magic bytes alone insufficient in tests verifying compressed request bodies?
11. If the server decompresses successfully yet the JSON fails schema validation, how should this error be classified?
12. After a `POST` times out following upload, can you safely resend an uncompressed copy right away? What business conditions are required?
13. Why is limiting request bodies only by **compressed** size insufficient to protect a server?

**Key takeaway:** Request compression cuts wire bytes when payloads are large and compressible, yet **it is safe only when the endpoint and intermediaries actually support that content coding**. `Content-Encoding: gzip` declares the sent body is gzipped; `Content-Type` still describes the underlying data; `Accept-Encoding` in requests primarily negotiates **response compression**. Reliable HTTP clients serialize first and compress cleanly once, keep headers truthful to the bytes, verify server capabilities, handle `415`/`413`/timeouts semantically, bound resources, and test end-to-end.
