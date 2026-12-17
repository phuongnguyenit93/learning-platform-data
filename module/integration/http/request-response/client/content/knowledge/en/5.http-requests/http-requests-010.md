# Distinguishing Safe, Idempotent, and Replayable Bodies

An application calls `POST /payments`; the server receives and processes the transaction, but the connection drops before the response reaches the client. The client still holds the original JSON in memory so it *can* resend the request. Yet **being able to replay the body does not mean you have the right to retry the operation**: a second dispatch may create a second charge. Conversely, `PUT /documents/42` has idempotent semantics, yet if the request body comes from a single-read `InputStream`, the HTTP library may **not be able to replay the content** after a connection failure.

This lesson belongs to the **HTTP Requests** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The goal is designing reliable HTTP clients for service-integration applications—from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, error handling, observability, and testing abnormal network conditions. Examples reference **JDK `HttpClient`, Spring `RestClient`, and `WebClient`**.

Three separate questions must be answered independently:

1. **Safe:** Is calling the endpoint intended purely as a read operation?
2. **Idempotent:** If the server receives the exact same request multiple times, is the intended business effect equivalent to receiving it once?
3. **Replayable body:** If a request must be resent, can the client recreate **the exact request body** to transmit over the wire?

A reliable HTTP client knows all three and retries only when **the business contract**, **request recreation capability**, and **network/time conditions** all permit it.

## 1. Three Properties Across Three Layers of Responsibility

| Concept | Practical Definition | Belongs To | Does Not Mean |
| --- | --- | --- | --- |
| **Safe** | Client only requests a read operation; does not intend business state changes | **Method + endpoint contract** semantics | Zero logs/metrics, no auth needed, zero load |
| **Idempotent** | Multiple identical requests have the same intended server effect as one request | **Server-side operation** semantics | Identical response/status, zero resource cost, no race conditions |
| **Replayable body** | Client can re-supply the entire body for subsequent transmissions | **Data source and HTTP transport** | Operation is safe, idempotent, or definitely unprocessed by server |

The first two concepts concern **server processing semantics**; the third concerns **client I/O execution capability**.

```mermaid
flowchart TD
    A["Want to retry sending a request?"] --> B{"Does the contract permit<br/>replaying the operation?"}
    B -->|No| X["Do not auto-retry;<br/>reconcile / report indeterminate state"]
    B -->|Yes| C{"Can body and matching<br/>headers be recreated?"}
    C -->|No| Y["Cannot replay;<br/>must recreate body source"]
    C -->|Yes| D{"Is error recoverable<br/>with retry budget left?"}
    D -->|No| Z["Stop, return error / current result"]
    D -->|Yes| E["Bounded retry;<br/>backoff, jitter, telemetry"]
```

The diagram provides a decision framework. **Safe** usually supports concluding an operation may be called again operationally; **idempotent** helps evaluate resending when the first attempt's outcome is unknown; **replayable** allows the transport to execute that resend. None of the three properties alone is enough to decide retries.

## 2. Safe: Client Requests Read Only, Intending No Business Mutation

Under HTTP semantics, **GET, HEAD, OPTIONS, and TRACE** are defined as safe methods. In integration applications, GET and HEAD are far more common; TRACE is normally disabled for security reasons and should never be enabled just for testing.

Example:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.partner.example
Accept: application/json
```

GET here asks to read an order, not create or cancel one. The server may write audit logs, increment access counters, or populate caches: **those side effects do not make GET non-safe under protocol semantics**, as long as they are not business mutations requested by the client.

Conversely, this design is semantically broken:

```http
GET /v1/orders/42/cancel HTTP/1.1
Host: api.partner.example
```

If this GET **cancels an order**, the API has bound a business-mutating action to a method expected to be read-only. Link previews, crawlers, browser prefetchers, health probes, or caches may invoke GET without the user intending to cancel an order.

**Safe does not mean:**

- The endpoint is public or skips Authorization. A GET reading sensitive data must still enforce permissions.
- Unlimited calls are allowed. GET consumes CPU, bandwidth, and connections; timeouts, rate limits, and retry budgets still apply.
- Every read returns the same data. Server state can change between calls; ETags and caching are separate concerns.
- Systems automatically detect side effects. If an API actually violates GET semantics, the client must handle **the partner's real behavior**, log the risk, and avoid blind retries.

**HEAD** requests metadata with the same semantics as GET, without a response body. Never confuse **HEAD's lack of a response body** with **whether a request body is replayable**: those are opposite directions of data flow.

## 3. Idempotent: Repeating Does Not Multiply Intended Business Effects

An idempotent operation satisfies:

```text
effect(request executed once)
  is equivalent to
effect(same request executed multiple times)
```

This is a property of **intended server-side effects**, not byte-for-byte response equality. Under HTTP semantics, GET, HEAD, OPTIONS, TRACE, PUT, and DELETE are idempotent; POST and PATCH are **not guaranteed** idempotent by method alone.

| Method | Safe | Idempotent per HTTP | Integration Notes |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Queries data; responses may vary over time |
| `HEAD` | Yes | Yes | No response body |
| `OPTIONS` | Yes | Yes | Queries capabilities/options; support varies by server |
| `TRACE` | Yes | Yes | Rarely used and typically disabled for security |
| `POST` | No | Not by default | Can create duplicates; API may provide an idempotency key |
| `PUT` | No | Yes | Replaces resource state at a known URI; watch concurrent updates |
| `PATCH` | No | Not by default | Specific patches can be idempotent; depends on transformation |
| `DELETE` | No | Yes | First `204`, later `404` can still be idempotent |

### PUT: Same Body, Same Final State

```http
PUT /v1/profiles/42 HTTP/1.1
Host: api.partner.example
Content-Type: application/json

{"name":"Lan","city":"Ha Noi"}
```

Under a PUT contract that replaces the full representation, sending this request once or many times leaves the resource in the same desired state. Responses do not need matching status codes: the first call may return `201 Created`, while subsequent calls return `200 OK` or `204 No Content`.

However, idempotency **does not solve concurrent updates**. If another client edits the resource between two PUT calls, the retry could overwrite that edit. Use ETag/`If-Match` or contract-defined versioning to prevent *lost updates*.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as Server
    C->>S: PUT /profiles/42 + If-Match "v3"
    S->>S: Write new state, ETag "v4"
    S--xC: 204 lost over network
    C->>S: Retry PUT with same body + If-Match "v3"
    S-->>C: 412 Precondition Failed
```

This scenario **does not prove the first PUT failed**: the version change may be the exact result of the first attempt. The client should not drop `If-Match` and overwrite. Re-read state or look up the outcome to determine whether the intent already succeeded.

### DELETE: Same Effect, Different Responses

`DELETE /drafts/42` deletes the draft on the first call, while the second call may return `404 Not Found` because the draft is gone. As long as the final state remains "no draft at that URI," idempotency holds. **Never** define idempotency as "every retry must return `204`."

### PATCH and POST Can Be Made Idempotent by Contract

A PATCH setting a concrete value can be designed to be idempotent:

```http
PATCH /v1/orders/42 HTTP/1.1
Content-Type: application/merge-patch+json

{"note":"urgent"}
```

If the API applies standard JSON Merge Patch without side-effecting triggers, repeating `note="urgent"` generally yields the same final state. By contrast, a JSON Patch appending to an array:

```json
[{"op":"add","path":"/tags/-","value":"urgent"}]
```

can insert `urgent` multiple times if re-executed, and thus cannot be treated as idempotent by default.

For POST, many payment or order-creation services define an **idempotency key** contract:

```http
POST /v1/payments HTTP/1.1
Host: api.partner.example
Content-Type: application/json
Idempotency-Key: intent-42-unique-key

{"orderId":"42","amount":125000,"currency":"VND"}
```

**This header works only if the server supports it.** Confirm the key scope, retention window, behavior when payloads differ for the same key, cached responses, and expired-key errors. The key must stay **constant for one business intent across retries**, and **differ for new intents**. Never generate a fresh key on each retry of the same payment.

## 4. Replayable Body: Can the Client Resend the Same Content?

The **request body** is the data the client sends to the server—for example, JSON in POST, a full representation in PUT, or an uploaded file. On timeouts, auth challenges, redirects, or retries, the HTTP stack may need to **re-read the body from the start**. That capability is *request-body repeatability/replayability*.

A request body is replayable when the client has a way to **recreate the content to transmit** for another attempt:

- **In-memory data:** immutable JSON strings or `byte[]` held steady.
- **File-backed data:** able to open a fresh read stream from byte 0 per attempt, provided the file is not mutated meanwhile.
- **Recreating generators:** using a factory/supplier or cold publisher that reconstructs the stream per subscription.

A request body can be *non-replayable* when:

- Sourced from an already-opened `InputStream` that cannot seek/reset or reopen.
- Read directly from a socket, camera, stdin, hardware device, or live event stream.
- Backed by a **hot publisher** emitting events as they happen, where past items are gone for new subscribers.
- Generated by a side-effecting or non-deterministic producer that yields different bytes on every read.

| Body Source | Replayable? | Conditions |
| --- | --- | --- |
| Immutable `String`/JSON | Usually yes | Use identical bytes and charset on every send |
| `byte[]` | Usually yes | Do not mutate the array during requests/retries |
| `Path`/file on disk | Possible | Reopen from start; file must exist and remain unmodified |
| `Supplier<InputStream>` | Possible | Supplier **creates a new stream** on every call; all streams read identical bytes |
| A pre-opened `InputStream` | Usually no | Never assume a stream supports reset, reopening, or unread data |
| `Flux`/`Publisher` | Depends | Cold + re-subscribable recreates data; hot/one-shot may not |
| Multipart | Depends on every part | **All parts** must be re-readable; metadata/boundary follow contract |
| Signed/chunk-generated stream | Depends | Body, checksums, signatures, and metadata are regenerated consistently |

**Replayable does not automatically guarantee identical bytes.** If a file changes on disk, a time-dependent generator runs, or a serializer has non-deterministic ordering, a retry may send a different payload. With idempotency keys, many servers reject reusing a key with a mismatched payload because it no longer represents the same request intent.

### Why Not Just Call `mark()/reset()`?

Some Java `InputStream` classes support `mark`/`reset`, yet many network or file streams do not support it by default or cap buffer sizes. Even when `reset` works, rewinding after errors, closed streams, concurrent subscribers, and file mutations remains brittle. **Creating a fresh stream from an immutable source** is usually much cleaner for retryable uploads.

### Request Replayability Differs from Response Re-Reading

A client can resend GET trivially (usually no request body), yet the response might be a 5 GB file download that breaks halfway through. If the connection drops, restarting or resuming via `Range`/`If-Range` is a **response-consumption problem**, not request-body replayability. Resume partial downloads only when the server supports ranges and offers a resource-version validation mechanism.

## 5. Comparison Table: Replayable Does Not Mean Safe to Retry

| Scenario | Safe? | Idempotent? | Body Replayable? | Retry Decision |
| --- | --- | --- | --- | --- |
| `GET /orders/42`, no body | Yes | Yes | No body to replay | Bounded retries on transient failures |
| `PUT /documents/42` with stable `byte[]` | No | Yes per PUT semantics | Yes | Can consider retries with version preconditions |
| `PUT /documents/42` reading a one-shot stream | No | Yes per PUT semantics | **Uncertain/No** | Cannot retry until the source can be recreated |
| `POST /payments` sending JSON `byte[]` | No | Not by default | Yes | **Do not auto-retry** without a deduplication contract |
| `POST /payments` + server-supported key | No | Can be guaranteed per key contract | Yes | Conditional retry when server enforces idempotency |
| `PATCH` appending item to array | No | Not by default | Possible | Do not auto-retry based solely on body replayability |
| `DELETE /drafts/42`, no body | No | Yes | No body to replay | Can retry when aligned with contract and preconditions |

Specifically, **idempotent does not mean "succeeds on retry"**: a PUT request with `If-Match` may get `412` on retry after the first attempt already updated the resource. The client must reflect the true final state instead of jumping to conclusions from one status code.

## 6. When Does an HTTP Stack Need to Replay a Body?

The need does not come only from developer-written retry loops:

1. **Transport failures:** connection reset, lost response, read timeout, or mid-upload drop. You cannot infer how many bytes the server received.
2. **Authentication challenges:** HTTP `401` or proxy `407` can trigger an auth challenge flow and resend the request depending on client and configuration.
3. **Redirects:** `307 Temporary Redirect` and `308 Permanent Redirect` require preserving the method when following redirects automatically; for POST/PATCH, the body must be replayed to the new URI. `303 See Other` typically switches to GET at the new URI and avoids body replay.
4. **Retries in SDK/filter/client/gateway:** layers can retry independently. When one layer needs to re-read a single-use source, the retry fails or transmits an incomplete body.

Not every library auto-retries or follows redirects; behavior varies by version and configuration. Also, **never automatically forward credentials** to a different origin on redirects without verifying trust boundaries.

```mermaid
sequenceDiagram
    participant A as Application
    participant C as HTTP client
    participant S as Partner API
    A->>C: POST + replayable body
    C->>S: Send request body
    S->>S: May have committed transaction
    S--xC: Lost response / timeout
    Note over C: Has bytes to resend<br/>but unknown if server processed?
    C-->>A: Error / indeterminate state
    A->>S: Query by ID/key (if supported by API)
    S-->>A: Transaction status
```

The rule must be clear: **a lost response does not mean the server missed the request**. For non-idempotent operations, resending without deduplication can break business integrity even if the library replays the body flawlessly.

## 7. JDK `HttpClient`: Reusing Payloads and Recreating Body Sources

In Java 11+, JDK `HttpClient` uses `HttpRequest.BodyPublisher` to supply request bodies. The publisher type and how its data is produced govern whether data can be emitted on fresh request dispatches.

### 7.1. Small Payloads: Keep Data Stable in Memory

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

// Internal to an adapter, e.g., pre-serialized canonical JSON payload.
byte[] json = (
    "{\"orderId\":\"42\",\"amount\":125000,\"currency\":\"VND\"}"
).getBytes(StandardCharsets.UTF_8);

HttpRequest paymentRequest = HttpRequest.newBuilder()
    .uri(URI.create("https://api.partner.example/v1/payments"))
    .timeout(Duration.ofSeconds(4))
    .header("Content-Type", "application/json")
    .header("Idempotency-Key", idempotencyKey)
    .POST(HttpRequest.BodyPublishers.ofByteArray(json))
    .build();
```

`HttpClient` and `BodyPublishers.ofByteArray` have existed since Java 11. In production code, build JSON with a serializer rather than manual string construction. Holding a byte array in memory conveniently makes the request body replayable; **do not mutate the array** across attempts.

The `json` payload here is replayable, yet **retry `POST /payments` only if the partner's idempotency contract permits it**. `Idempotency-Key` must stay unchanged across retries of the same intent, never rotated on timeouts; and never assume the header creates idempotency on its own.

### 7.2. Large Uploads: Reopen `InputStream` Rather Than Holding One Old Stream

Suppose `PUT /v1/documents/42` replaces a document's entire content. If the body comes from a large file, buffering everything into RAM solely for replayability stresses memory. Provide a **supplier that opens a fresh stream**:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

public final class ReplayableDocumentRequest {
    public static HttpRequest createPut(Path file, String etag) {
        HttpRequest.BodyPublisher body =
            HttpRequest.BodyPublishers.ofInputStream(() -> {
                try {
                    // Open a new stream from the start for each publish.
                    return Files.newInputStream(file);
                } catch (IOException ex) {
                    throw new UncheckedIOException(ex);
                }
            });

        return HttpRequest.newBuilder()
            .uri(URI.create("https://api.partner.example/v1/documents/42"))
            .timeout(Duration.ofSeconds(20))
            .header("Content-Type", "application/octet-stream")
            .header("If-Match", etag)
            .PUT(body)
            .build();
    }
}
```

The supplier must **create a brand-new stream on every invocation**. Writing `() -> existingInputStream` returns the same partially consumed stream and does **not** make it replayable. To keep the payload consistent, prevent the file from changing during upload/retries; consider taking a temporary snapshot, verifying checksum/size before sending, and managing file lifecycle cleanly.

The JDK also offers `BodyPublishers.ofFile(path)` for file contents, and `ofString(...)` / `ofByteArray(...)` for in-memory payloads. With `BodyPublishers.fromPublisher(...)` or custom publishers, verify whether **each new subscription emits the exact same bytes**; never assume every `Flow.Publisher` is replayable.

**Important:** this example only builds the request without defining retries. Libraries may perform internal resends depending on protocol/configuration, so never rely on unverified behavior. Business-level retry decisions must check **server-supported PUT**, real idempotency, preconditions, error type, and deadlines.

### 7.3. Sign of a Single-Use Body

```java
// Avoid this if the request may ever need to be resent:
InputStream once = Files.newInputStream(file);
var body = HttpRequest.BodyPublishers.ofInputStream(() -> once);
```

A supplier does not make a data source reusable if it keeps returning the same stream instance. When an attempt fails mid-way, the next attempt reads from the stale position, hits a closed stream, or immediately sees EOF.

## 8. Spring `RestClient` and `WebClient`: Replayability Depends on Body Provisioning

Spring supports converting objects to JSON, passing `byte[]`, `Resource`, or publishers. Yet **the HTTP sending API name alone does not guarantee** the body source can be re-read in every scenario.

### 8.1. `RestClient` with a Stable Body

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

// This byte[] must remain immutable throughout the request/retry lifecycle.
byte[] fullDocument = loadDocumentSnapshot();
ResponseEntity<Void> result = client.put()
    .uri("/v1/documents/{id}", "42")
    .contentType(MediaType.APPLICATION_OCTET_STREAM)
    .header("If-Match", previousEtag)
    .body(fullDocument)
    .retrieve()
    .toBodilessEntity();
```

The example assumes `loadDocumentSnapshot()` and `previousEtag` are supplied by the application. In real systems, verify transport settings, timeouts, and memory limits. For large payloads, consider `FileSystemResource`/streaming per `ClientHttpRequestFactory` capabilities and verify body replay behavior; an **`InputStreamResource` wrapping an already-open stream typically cannot be consumed twice**.

Whenever the HTTP stack enables auto-retry, redirects, or auth handshakes, verify whether **the message converter, request factory, and data source** can replay the body. Never assume `body(resource)` can automatically rewind every `Resource` implementation.

### 8.2. `WebClient`: Cold Publishers and Re-Subscription

In Reactor, a **cold publisher** recreates data for each new subscription. A **hot publisher** may have already emitted items before subscription and cannot be replayed. `retryWhen(...)` typically re-subscribes to the pipeline, yet the body source itself must support re-subscription.

Example small body kept in `byte[]`:

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

byte[] payload = loadDocumentSnapshot();
Mono<ResponseEntity<Void>> response = webClient.put()
    .uri("/v1/documents/{id}", "42")
    .contentType(MediaType.APPLICATION_OCTET_STREAM)
    .header("If-Match", previousEtag)
    .bodyValue(payload)
    .retrieve()
    .toBodilessEntity();
```

When `response` is subscribed, the request executes I/O. Attaching a retry operator can re-subscribe and dispatch another request. **Add such retries only after verifying idempotency, body source, and retryable error types**—never slap `retryWhen` onto every HTTP call.

Example file stream created afresh per subscription (illustrating Spring WebFlux):

```java
import java.nio.file.Path;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Path file = Path.of("/data/uploads/document.bin");

Flux<DataBuffer> chunks = Flux.defer(() ->
    DataBufferUtils.read(file, new DefaultDataBufferFactory(), 8192));

Mono<Void> upload = webClient.put()
    .uri("/v1/documents/{id}", "42")
    .contentType(MediaType.APPLICATION_OCTET_STREAM)
    .body(BodyInserters.fromDataBuffers(chunks))
    .retrieve()
    .bodyToMono(Void.class);
```

`Flux.defer(...)` here creates a fresh file-reading publisher on every subscription. You must still ensure the file does not mutate, handle cancellation, and release `DataBuffer`s per Spring/WebFlux conventions; never retain consumed `DataBuffer` instances for replay. This snippet only shows a **replayable data source**, without imposing retries or describing connector buffering policies.

With a `Flux` backed by a camera, socket, or side-effecting message stream, re-subscribing may produce different content or nothing at all. Never equate "publisher supports re-subscription" with "the exact same bytes are guaranteed to be sent."

## 9. Safe Retries Need More Than Safe/Idempotent Semantics

A retry decision function can be expressed as:

```text
mayRetry =
    operationPermitsReplay
    AND requestCanBeRecreated
    AND failureIsRetryable
    AND retryBudgetRemains
    AND authenticationAndPreconditionsRemainValid
```

Here `operationPermitsReplay` must reflect **actual semantics**:

- For genuinely safe GET/HEAD, retrying transient failures is usually reasonable while time budget remains.
- For idempotent PUT/DELETE, retries are possible when any body is replayable and version preconditions fit; handle `412`/`404` per contract.
- For POST/PATCH, retry only when **the contract** guarantees no duplicate effects (idempotency keys, genuinely idempotent operations, or defined reconciliation).
- If a service misuses GET to cause business side effects, treat it as a risky mutating operation regardless of the GET method on the wire.

### Distinguishing Failures Before, During, and After Sending

| Situation | What Can Be Stated? | Action |
| --- | --- | --- |
| DNS error before connecting | Client never reached the origin on that attempt | May retry if contract and budget permit |
| TCP/TLS handshake failure | No complete HTTP request was transmitted on that failed connection | May retry transient errors; inspect security causes |
| Timeout/connection reset mid-upload | Unknown how much the server received, wrote, or partially processed | Requires replayable body and idempotency/reconciliation |
| Timeout after sending full body | **Unknown whether the server finished processing** | Never resend side-effecting POST without deduplication |
| `429` or `503` HTTP response | Status/headers arrived from responder, yet do not prove all side effects avoided | Follow contract, `Retry-After`, and operation type |
| `409`/`412` | Conflict or precondition no longer met | Reload/reconcile state; never retry identically forever |

`Retry-After` may be an integer delay in seconds or an HTTP date; cap total wait time and respect quotas rather than waiting indefinitely. Exponential backoff with jitter prevents thundering-herd retries when a downstream recovers. Some servers return transient errors without guaranteeing the request went unprocessed; that remains a key reason to require idempotency for mutating retries.

### Layered Retries Multiply Request Counts

If an application wrapper tries up to three SDK calls, and the SDK sends up to three HTTP requests per call, a single business intent can generate **up to nine requests** downstream. A gateway may add yet another retry layer. Configure one bounded end-to-end strategy and measure **actual HTTP requests reaching the server**, rather than only counting Java method calls.

### Idempotency Keys, Signatures, and Data Stability

Across retries of **the same business intent**:

- Preserve the same idempotency key when supported by the API, with matching parameters and payload per contract conditions.
- If request signatures include short-lived timestamps or nonces, re-sign per provider rules **without altering intent or payload**. Never reuse an expired signature or send tokens to untrusted origins.
- If the body is compressed or multipart, verify contract content, parts, checksums, metadata, and canonicalization rules. Fixed bytes or API-supported signing may be needed.
- Ensure deadlines and tokens remain valid; a `401` from an expired token is not grounds for unbounded retries.
- Never dump `Authorization`, tokens, or sensitive bodies into logs just to "prove two requests matched." Use payload hashes where permitted, plus correlation/trace IDs and attempt numbers for observability.

## 10. Performance: Hold Bodies in RAM, on Disk, or Regenerate?

Replayability has a cost. The choice depends on size, source, and operational bounds:

| Approach | Strengths | Risks |
| --- | --- | --- |
| Keep `byte[]` in RAM | Easy byte preservation, fast retries | Large payloads pressure heap and GC |
| Snapshot file on disk | Large payloads, re-openable streams | Disk I/O, permissions, capacity, file mutation or leaks |
| Recompute from source | Low storage if generator is deterministic | Higher CPU; output may drift if using time or mutable state |
| Single-pass streaming | Low RAM, low latency for live sources | Non-replayable on drop; unsuitable for auto-retries |

Spool/snapshot files require lifecycle management: create files securely, restrict read permissions, encrypt when appropriate, cap sizes, clean up on completion or cancellation, and avoid storing credentials in temp files. Never retain sensitive payloads longer than needed just to enable retries.

For unknown-length bodies, transports may use HTTP/1.1 chunked transfer or HTTP/2 framing. Some endpoints require `Content-Length` or an upfront hash; check the contract. **Chunked streaming does not determine replayability**, and knowing `Content-Length` does not prove content can be read twice.

## 11. Testing "Processed Server-Side, Lost Response" Scenarios

To verify reliability, run tests through **the real HTTP client and adapter** against a controllable HTTP stub that inspects body reads, responses, and network faults. Mocking Java adapter methods alone misses single-use streams and duplicated wire requests.

| Test Case | Expected Observation |
| --- | --- |
| GET hits transient connection error, next returns `200` | Bounded retry, accurate method/URI/headers, attempt metrics emitted |
| PUT with `byte[]`, fails after body sent | If policy allows retries, bytes across attempts are identical |
| PUT with snapshot file | New stream reads from byte 0; content hash unchanged |
| PUT with single-use `InputStream` | Does not silently send empty/truncated payload; detects non-replayable |
| Payment POST, response lost after commit | Without server dedup, does not auto-resend; reports indeterminate/reconciles |
| POST + valid idempotency key | Retry reuses identical key/payload; server applies business effect once |
| PATCH appending to array | No duplicate appends from unsafe retries |
| PUT with stale `If-Match` after first succeeded | Handles `412` and queries state without dropping the precondition |
| `307`/`308` redirect | Followed only when configured and body is replayable; cross-origin credential control |
| `401`/`407` auth challenge | Body source recreates cleanly; bounded attempts, no secret leaks |
| `429` with `Retry-After` | Respects rate limit and deadline; never retries unsafe mutating ops |
| Pool exhaustion, client cancellation, aborted upload | Streams/buffers released, no leaked connections, failures observed |

### Stub Design Example

For `POST /payments`, build a test stub that:

1. Receives and records the **exact request body and idempotency key**.
2. Simulates committing the business transaction on the server.
3. Drops the connection **before returning a response** so the client observes a network error.
4. Observes whether the adapter retries, and whether the key and bytes stay unchanged.
5. If deduplication is supported, asserts **only one transaction** was created even when multiple requests arrived. If deduplication is unsupported, asserts the adapter **does not auto-resend** and triggers status lookup/reconciliation.

Next, repeat the test with a single-use stream and a stream-reopening supplier. Tests must verify **both business conditions and body replayability**, not merely that code called a `retry` function.

### Example Assertion Verifying Unchanged Body

```java
// Illustrates the assertion idea in an HTTP stub test.
// capturedRequests holds the requests actually received by the real stub server.
assertEquals(2, capturedRequests.size());
assertArrayEquals(
    capturedRequests.get(0).body(),
    capturedRequests.get(1).body()
);
assertEquals(
    capturedRequests.get(0).header("Idempotency-Key"),
    capturedRequests.get(1).header("Idempotency-Key")
);
```

This **is not a target every endpoint should satisfy**. For a non-retryable POST, the right expectation may be **exactly one request**. For a conditional PUT whose first attempt succeeded before the response was lost, the retry may receive `412`; tests must accept that outcome per contract after reconciliation.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "I have a `byte[]`, so POST retries are safe" | Creates duplicate payments or orders | Verify idempotency contract or reconciliation |
| "PUT is idempotent, so any stream can retry" | Reads an exhausted stream, sends wrong body | Use a re-openable source or snapshot |
| Attaching retry globally to an entire `WebClient` pipeline | Replays side-effecting operations | Filter by method, contract, error type, and budget |
| Using `() -> sameInputStream` | Supplier returns the same consumed stream | Factory must open a fresh stream from byte 0 |
| Source file mutates between sends | Same key, different body bytes | Freeze a snapshot and verify hashes/data |
| Generating a new idempotency key per attempt | Server cannot detect duplicate transactions | Keep one key per intent across retries |
| Treating `412` after retry as definite failure | Misses that the first write succeeded | Query final state per API |
| Ignoring SDK/gateway retries | Total requests exceed budget | Measure real wire requests and cap total tries |
| Logging full requests to debug retries | Leaks tokens or customer data | Log metadata, hashes when safe, and trace IDs |

## 13. Self-Check Exercises

1. **Is GET always "free of side effects"?** No. Servers can record logs/metrics; safe means the client does not **request** state-mutating business side effects.
2. **Does DELETE returning `204` first and `404` second violate idempotency?** Not necessarily. The final state can still be resource deleted, despite different status codes.
3. **Can a PUT whose body comes from a single-read socket stream retry right away just because PUT is idempotent?** No. The body source must be recreated and retry conditions met; idempotent semantics do not rewind streams.
4. **Is a POST with an immutable JSON body stored in `byte[]` safe to retry?** Not by itself; it requires a deduplication contract or reconciliation flow.
5. **Does `Flux.defer(...)` guarantee a live stream emits identical bytes on every subscription?** No. It only defers publisher creation; the underlying source must be deterministic or snapshotted.
6. **Why can a PUT with `If-Match` return `412` on retry even though the first attempt succeeded?** The ETag changed after the first write; the old precondition no longer holds.
7. **If the body is replayable and the request timed out, what else must be checked?** Business safety, whether the server already processed it, retryable failure type, retry budget/deadline, valid credentials/signatures, and final status.

## 14. Checklist When Building HTTP Retries

- [ ] Distinguished **safe**, **idempotent**, and **replayable body** per endpoint; never inferred properties from method names.
- [ ] Checked API contracts to see whether POST/PATCH provide idempotency keys or deduplication rules.
- [ ] Used re-openable sources or immutable snapshots for large bodies; never returned the same consumed `InputStream`.
- [ ] For Spring reactive clients, verified whether publishers are cold/hot and whether re-subscription yields **the exact same payload**.
- [ ] Never retried blindly after timeouts when it is unknown whether the server received/processed the request.
- [ ] Checked `If-Match`, ETags, signatures, token expiry, and redirect conditions before resending.
- [ ] Enforced bounded attempts, backoff + jitter, `Retry-After` when applicable, and end-to-end deadlines.
- [ ] Accounted for retries across SDK, HTTP transport, gateway, and application layers; observed actual wire request counts.
- [ ] Tested body bytes, keys, business outcomes, and network errors/responses, including dropped responses after commit.
- [ ] Avoided retaining or logging sensitive payloads or credentials unnecessarily to support replay.

**Key takeaway:** **Safe** describes read-only intent; **idempotent** describes the effect of repeated calls; **replayable body** describes the client's ability to re-emit request bytes. Only when **business semantics**, **body source**, **failure type**, and **retry budget** all align should an HTTP request be resent.
