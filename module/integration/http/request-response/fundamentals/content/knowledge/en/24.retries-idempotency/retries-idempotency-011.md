# Read-Once Content and Conditions for Resending Data

## Lesson Objectives

After completing this lesson, you can:

1. Explain the difference between a **replayable request body** and a **one-shot data source**.
2. Recognize why an `InputStream`, network stream, hot publisher, mutable file, or multipart generator can prevent an HTTP client from **resending identical data**.
3. Distinguish **byte replayability** from **safety of repeating business effects**: being replayable does not mean retrying is permitted.
4. Analyze the impact of connect timeouts, write timeouts, read timeouts, `408`, `502`, `503`, `504`, redirects, and re-authentication on request bodies.
5. Choose between preserving an **immutable data source**, reopening streams, bounded buffering, disk spooling, or using a **resumable upload protocol**.
6. Write Java `HttpClient` examples using `BodyPublishers.ofString`, `ofByteArray`, `ofFile`, and `ofInputStream`; show how to supply a fresh stream on every transmission.
7. Design retry conditions for `PUT` and `POST` around methods, preconditions, `Idempotency-Key`, fingerprints, deadlines, backoff, and uncertain business outcomes.
8. Verify that every retry sends **exact data** and causes no **duplicate business effects**, even when the initial response is lost after commit.

This lesson belongs to the **Retries and Idempotency** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module aims to explain the entire HTTP request–response lifecycle across URLs, methods, status codes, headers, bodies, protocol versions, and connections, while analyzing caching, redirects, content negotiation, and transport errors. In this lesson, we focus on **the prerequisite for a client to retransmit request data without corrupting content or business outcomes**.

> **Central principle:** Retrying a request with a body requires two **independent** yes answers: (1) *Can I reconstruct a request body equivalent to the first attempt?* and (2) *Is resending that request safe under HTTP and the business contract?* If either is **no** or **unknown**, the client must not retry automatically.

---

## 1. Opening Scenario: First Attempt Reads the File, Next Sends an Empty Body

A Java application receives a stream from a read-once source and uses it as upload data:

```text
User selects a document
    |
    v
InputStream source S
    |
    v
PUT /documents/42
    |
    +-- Attempt 1 reads nearly all of S, connection resets
    |
    +-- Attempt 2 reuses S
             |
             +-- S is already at EOF or closed
             +-- No data remains to send as initially intended
```

`PUT` itself carries HTTP idempotent semantics, yet **attempt 2 is no longer identical to attempt 1**. Unless the library raises a clear error, the server may receive a truncated body, mismatched `Content-Length`, or completely empty payload.

### Major Mistake

```java
InputStream original = openSourceOnce();

// WRONG idea if the supplier always returns
// the same already-consumed InputStream.
var body = HttpRequest.BodyPublishers.ofInputStream(
    () -> original
);
```

`BodyPublishers.ofInputStream` expects **a fresh stream** whenever content needs to be transmitted. Returning the same `original` object does not make it re-readable.

### Swapping the Supplier Alone May Not Be Enough

If the underlying source is:

- A socket receiving real-time data.
- A camera/microphone stream.
- A read-once HTTP response body.
- A generator producing different output each run.
- A temporary file already deleted or overwritten by another app.

calling `open()` again **does not guarantee** the data is faithfully reproduced. You must define **how to reproduce identical data**, not just create a new stream object.

## 2. Three Layers to Separate: Source, Representation, and Bytes on the Wire

An HTTP request involves at least three layers:

| Layer | Examples | Retry risk |
| --- | --- | --- |
| **Data source** | `InputStream`, file, `byte[]`, database cursor, reactive publisher | May be consumed or mutated |
| **Request representation** | JSON, image, multipart form, compressed data | Re-serializing may alter bytes or meaning |
| **Bytes on the wire** | Body octets actually sent over HTTP, possibly content-coded | Second attempt may be truncated, padded, or different bytes |
| **Business intent** | Update document, place order, charge payment | Effects can duplicate even with identical bytes |

For example, the same Java object may serialize to JSON with different field order:

```json
{"sku":"BOOK-42","quantity":1}
```

and:

```json
{"quantity":1,"sku":"BOOK-42"}
```

As JSON data, both can represent the same object. Yet their **bytes differ**. If the server deduplicates via raw-byte fingerprinting, they may be flagged as **two different payloads**.

Conversely, two `POST`s with **identical bytes** can still be **two independent order intents**. Therefore:

```text
Byte replayability      != Business idempotency
Request fingerprint     != Operation identity
Same content            != Same intended operation
```

## 3. What Exactly Does "Read-Once" Mean?

A *one-shot* data source allows its contents to be consumed **only once**, or lacks a reliable way to rewind to byte zero.

Examples:

- `InputStream` from a socket: already-read bytes do not reappear on their own.
- `ServletInputStream` of an HTTP request: usually one pass over the body.
- Data read directly from `System.in`.
- A stateful generator that advances without buffering output.
- A reactive **hot publisher** that does not replay history to new subscribers.
- A file or pipe created and deleted immediately after the first read.

### Re-Reading Is Not Calling `read()` Twice

```java
int first = stream.read();  // consumes one byte
int second = stream.read(); // reads next byte, not the first byte
```

Once a stream reaches the end, `read()` returns `-1` per `InputStream` contract. A closed stream may throw `IOException`.

### `mark/reset` Is Not a Universal Fix

Some `InputStream`s report `markSupported() == true`, yet:

- Not every stream supports it.
- `reset()` works only within `readlimit`/implementation rules.
- The request may exceed the reset buffer size.
- The stream may have been closed before retrying.
- External sources can mutate even if the object permits re-reading.

**Do not rely on `mark/reset` by default to guarantee retrying large uploads.**

## 4. Classifying Data Sources by Replayability

| Request body source | Replayable? | Mandatory conditions |
| --- | --- | --- |
| Immutable `String` | Usually yes | Stable encoding/serialization |
| Preserved `byte[]` | Possibly | Array not mutated; fits in memory |
| File on disk | Conditional | Re-openable and content unchanged |
| Temp file existing only during attempt 1 | Not by default | Must retain file/snapshot |
| Partially read `InputStream` | Usually no | Must have a fresh source reproducing full data |
| `ByteArrayInputStream` over immutable array | Can recreate | Open a **new instance** or valid reset |
| Live socket/pipe | Usually no | Must buffer/copy beforehand |
| Reactive cold publisher | Possibly | Each subscription produces identical data |
| Reactive hot publisher | Usually no | Requires replay/buffering per contract |
| Random data generator | Unstable | Fixed seed/state/snapshot |
| Multipart from stable files | Conditional | All parts re-openable; metadata and semantics stable |
| Multipart with camera stream | Not by default | Capture to snapshot or use resumable protocol |
| Dynamically re-gzipped content | Conditional | Consistent content and fingerprint/encoding policy |

### "Possibly" Does Not Mean "Always True"

A `byte[]` can easily be mutated by other code between attempt 1 and attempt 2. A file can be overwritten by the user. A cold publisher might query **newer database rows** on each subscription.

Replayability is not solely a property of a **data type**; it is also a guarantee about **source lifecycle and immutability**.

## 5. Replayability and Idempotency Are Two Independent Axes

Consider the matrix:

| Request body replayable? | Safe to repeat operation? | Action |
| --- | --- | --- |
| Yes | Yes | Can retry if transient error and budget remains |
| Yes | **No** | **Do not auto-retry**; requires app-level idempotency/reconciliation |
| **No** | Yes | **Do not auto-retry**; must recreate body or resume |
| **No** | **No** | Stop, preserve uncertain state, build recovery workflow |

Concrete examples:

- Bodyless `GET`: usually easy to retry on temporary errors.
- `PUT /documents/42` with immutable byte array: exact content can be resent, method idempotent.
- `PUT /documents/42` with one-shot socket stream: method idempotent, **body non-replayable**.
- `POST /payments` with re-readable JSON body: body replayable, **business operation not idempotent by default**.
- `POST /payments` with mutating stream: lacks **both guarantees**.

### Pre-Retry Gate

```text
MayRetry(operation, observation)
    = FailureMayBeTransient
      AND SafeToRepeatBusinessEffect
      AND RequestBodyReplayable
      AND SameLogicalOperation
      AND WithinAttempts
      AND WithinDeadline
      AND WithinRetryBudget
      AND NotCancelled
```

This is a **conceptual** expression. An SDK may perform separate auth/redirect/connection retries, yet **must never skip business conditions** simply because bytes can be replayed.

## 6. HTTP Method Semantics When Requests Carry Bodies

| Method | Idempotent per HTTP? | Body and retry risk |
| --- | --- | --- |
| `GET` | Yes | Typically query; do not rely on GET bodies for interoperable semantics |
| `HEAD` | Yes | Like GET for metadata |
| `PUT` | Yes | Sets target resource state; **must replay exact desired state** |
| `DELETE` | Yes | Removes target resource binding; retry status may differ |
| `POST` | **Not by default** | Can create multiple resources/effects for same body |
| `PATCH` | **Not by default** | Counter-increment patch differs from absolute-set patch |
| `OPTIONS` | Yes | Typically queries capabilities |
| `TRACE` | Yes per HTTP | Typically blocked for security |

### `PUT` Example

```http
PUT /documents/42 HTTP/1.1
Host: api.example.test
Content-Type: application/pdf
Content-Length: 2048

...2048 bytes...
```

If the server honors `PUT` semantics, multiple **identical** requests to the same target resource set state equivalently to one call. Yet if attempt 2 sends only **1024 bytes** because the stream was consumed, that is **no longer an identical request**.

### `POST` Example

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

Sending identically twice can create two orders. **Preserving intact bytes is a technical prerequisite for retries, insufficient for business deduplication.**

## 7. A Read Timeout Does Not Prove the Server Didn't Read the Full Body

Failures occur at various points:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Server
    participant D as Database
    C->>G: PUT /documents/42 (body stream)
    G->>S: Forward body in parts/chunks
    Note over C,G: Client loses connection
    G->>S: Gateway may have buffered/sent full body
    S->>D: Write document 42
    D-->>S: COMMIT
    S--xC: Response never reaches client
    Note over C: Outcome uncertain
```

**Body-send errors and response-receive errors are distinct**, yet from the client's perspective both leave missing visibility.

| Failure point | Know whether server processed? | Accurate conclusion |
| --- | --- | --- |
| Failed to connect, no attempt sent | Can infer not sent on that connection | Still check silent retries/other attempts |
| Sent part of request body | Uncertain | Gateway may buffer; server may write incrementally |
| Sent full body, no response headers yet | Uncertain | Server may be processing or committed |
| Received response headers, body cut off mid-stream | Depends on status/contract | Response data may be incomplete while effect finished |
| Post-commit, response lost | Server applied effect | Unprotected retry can create duplicates |

### Never Use TCP ACK as Business Confirmation

TCP ACK confirms transport delivery per protocol. It **does not confirm**:

- HTTP handler finished processing.
- Database transaction committed.
- Payment provider captured funds.
- Email/webhook fired strictly once.

For writes, confirmation requires a **valid response, operation status, or business evidence**.

## 8. Partially Sent Bytes Are Not "Remaining Bytes to Append"

Suppose sending a 10 MiB file drops when the client has written 7 MiB to the socket.

The client **cannot assume**:

```text
3 MiB left -> open new connection -> send only final 3 MiB.
```

Because:

1. Bytes written by the client do not equal bytes durably stored by the server.
2. A gateway may have received and buffered a different amount.
3. The server may not support appending data.
4. Remaining bytes must bind to an upload session, offset, and checksum.
5. A fresh request may be interpreted as a **brand-new resource**.
6. HTTP chunked transfer does not define upload resumption.

**Send only remaining bytes when the API explicitly specifies a resume/chunked upload protocol with offsets, session IDs, and verification rules.**

## 9. `Transfer-Encoding: chunked` Does Not Make Uploads Resumable

In HTTP/1.1, a request can stream body bytes via chunked transfer coding:

```http
POST /uploads HTTP/1.1
Host: api.example.test
Transfer-Encoding: chunked
Content-Type: application/octet-stream

4
ABCD
3
EFG
0

```

The numbers illustrate framing for chunks over **a single connection**. Once the connection breaks, the client **cannot automatically** open a new connection and resume from the last chunk without application-protocol support.

HTTP/2 and HTTP/3 frame streams differently; they **do not use `Transfer-Encoding: chunked`** like HTTP/1.1. Nevertheless, **body replayability and business idempotency remain the same challenges**.

### `Content-Length` Does Not Solve Replayability Either

`Content-Length` declares content length for framing; it does not force the client to retain a copy of the body.

If the actual body falls short of the declared length because a stream ran dry, the server/proxy will see an incomplete message or connection error. Declaring `Content-Length: 10485760` does not magically restore the original 10 MiB on the client.

## 10. Java `InputStream`: Observing Source Consumption

A minimal example:

```java
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public class OneShotStreamDemo {
    public static void main(String[] args) throws Exception {
        byte[] bytes = "ABCDEF".getBytes(StandardCharsets.UTF_8);
        InputStream stream = new ByteArrayInputStream(bytes);

        System.out.println(new String(
            stream.readAllBytes(), StandardCharsets.UTF_8));
        // "ABCDEF"

        System.out.println(stream.readAllBytes().length);
        // 0: already at EOF, does not rewind automatically.

        // To re-read, create a new instance from original byte[].
        try (InputStream fresh = new ByteArrayInputStream(bytes)) {
            System.out.println(new String(
                fresh.readAllBytes(), StandardCharsets.UTF_8));
            // "ABCDEF"
        }

        stream.close();
    }
}
```

**Observations:**

- `readAllBytes()` consumes unread bytes.
- Some streams support `reset()`, yet it cannot serve as a general guarantee across all sources.
- `ByteArrayInputStream` reopened from `byte[]` is simple because data sits in RAM.
- A camera/socket stream has no such built-in copy.

### "One-Shot" Can Be Self-Inflicted by Code

If code accidentally reads the body to log it and hands the **same stream** to the HTTP client, even the first send goes out empty:

```java
byte[] debug = stream.readAllBytes(); // Consumes stream!
sendRequest(stream);                  // Nothing left
```

To inspect content, use a bounded snapshot, redact sensitive data, and hand a **fresh stream** to the sender. Never log raw payment/account bodies in production.

## 11. Java `HttpClient`: `BodyPublisher` Types to Know

Java 11+ provides `java.net.http.HttpRequest.BodyPublishers`:

| Publisher | Data source | Watch out for |
| --- | --- | --- |
| `noBody()` | No body | No data to replay |
| `ofString(String)` | Existing string | Keep string and charset/payload stable |
| `ofByteArray(byte[])` | Byte array | Do not mutate array across attempts |
| `ofFile(Path)` | File | File must remain present, readable, and unchanged |
| `ofInputStream(Supplier<InputStream>)` | Stream factory | Supplier must return a **new, complete** stream each send |
| `fromPublisher(Flow.Publisher)` | App-provided publisher | Verify whether publisher supports multiple/replayed subscriptions |
| `concat(...)` | Concatenated publishers | **Every part** must be re-suppliable |

Merely holding an **`HttpRequest` object** does not make all underlying sources replayable. Replayability depends on the publisher, files, suppliers, and data state.

### `ofString` Is Usually Straightforward

```java
String json = "{\"sku\":\"BOOK-42\",\"quantity\":1}";

HttpRequest.BodyPublisher publisher =
    HttpRequest.BodyPublishers.ofString(
        json, java.nio.charset.StandardCharsets.UTF_8);
```

Java `String`s are immutable. Using the same `json` and charset provides a stable byte-reproducible source.

However, if `json` is built from **current prices, timestamps, or mutable database state**, freeze values **before attempt 1** rather than re-serializing from changing state on each retry.

## 12. Wrong vs. Right with `BodyPublishers.ofInputStream`

### Wrong: Supplier Always Returns the Same Consumed Stream

```java
InputStream once = Files.newInputStream(path);

// Wrong: returns the same object every time.
// Once read/closed, it cannot reproduce data.
HttpRequest.BodyPublisher wrong =
    HttpRequest.BodyPublishers.ofInputStream(
        () -> once);
```

### Technically Right: Provide a Fresh Stream Each Call

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.http.HttpRequest;
import java.nio.file.Files;
import java.nio.file.Path;

public class FreshStreamPublisher {
    public static HttpRequest.BodyPublisher fromFile(Path path) {
        return HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                return Files.newInputStream(path); // OPEN FRESH
            } catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
        });
    }
}
```

Whenever the HTTP client transmits the body, it invokes the supplier to obtain a stream. When transmission repeats (e.g., a new attempt or permitted client actions), the supplier must return a stream reading from **byte zero**.

### Four Things You Still Must Check

1. **Does the file still exist?** If deleted after attempt 1, the supplier fails to reopen.
2. **Was the file modified?** Reopening the same path could yield different bytes.
3. **Are read permissions intact?** File permissions/locks may change.
4. **Is the business effect safe to repeat?** Returning a fresh stream does not authorize retrying `POST`.

A proper stream supplier solves **data availability**, not **server-side deduplication**.

## 13. Full Java Example: Retrying `PUT` with an Immutable File

The following sends `PUT` to a **fixed resource URI**. `PUT` is HTTP-idempotent if the endpoint properly sets target resource state.

Assumptions:

- Test API accepts `PUT /documents/doc-1001`.
- Source file is an **immutable snapshot** preserved throughout the operation.
- Client retries only **timeouts or `502`/`503`/`504`**.
- No stale precondition requires separate reconciliation.
- Up to three attempts, with deadline and backoff.
- Unclassified exceptions propagate out.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.file.Path;
import java.time.Duration;

public class ReplayablePutFile {
    private static final int MAX_ATTEMPTS = 3;
    private static final long TOTAL_NS =
        Duration.ofSeconds(10).toNanos();

    private static boolean transientStatus(int status) {
        return status == 502 || status == 503 || status == 504;
    }

    public static void main(String[] args) throws Exception {
        Path snapshot = Path.of("document-snapshot.pdf");
        URI uri = URI.create(
            "http://127.0.0.1:8080/documents/doc-1001");

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        long started = System.nanoTime();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remaining = TOTAL_NS
                - (System.nanoTime() - started);

            if (remaining <= Duration.ofMillis(100).toNanos()) {
                System.out.println("Stop: deadline expired");
                return;
            }

            // ofFile reads from path when publisher transmits.
            // Keep this file immutable across attempts.
            HttpRequest request = HttpRequest.newBuilder(uri)
                .header("Content-Type", "application/pdf")
                .timeout(Duration.ofNanos(Math.min(
                    Duration.ofSeconds(3).toNanos(),
                    remaining
                )))
                .PUT(HttpRequest.BodyPublishers.ofFile(snapshot))
                .build();

            try {
                HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

                int status = response.statusCode();
                System.out.println("Attempt " + attempt + ": " + status);

                if (!transientStatus(status)) {
                    // 200/201/204 are typical successes.
                    // 400/409/412/... require handling per API contract.
                    return;
                }
            } catch (HttpTimeoutException ex) {
                System.out.println(
                    "Attempt " + attempt + " timed out.");
            }

            if (attempt == MAX_ATTEMPTS) {
                System.out.println("Stop: attempts exhausted");
                return;
            }

            long waitMs = attempt == 1 ? 200L : 400L;
            long availableNs = TOTAL_NS
                - (System.nanoTime() - started);

            if (availableNs <= Duration.ofMillis(
                    waitMs + 100L).toNanos()) {
                System.out.println("Stop: insufficient time to retry");
                return;
            }

            Thread.sleep(waitMs);
        }
    }
}
```

### Example Limitations

- `ofFile` does not create an **immutable snapshot** automatically. If the file changes between attempts, bytes change. The name `document-snapshot.pdf` is merely a convention; the app must **genuinely keep the snapshot stable**.
- Example does not parse `Retry-After`; production must respect it when applicable instead of retrying `503` early.
- `Thread.sleep` blocks the thread; async systems should use cancellable schedulers.
- Lacks service-wide retry budgets, circuit breakers, or distributed deadlines.
- `HttpRequest.timeout` is not an absolute hard wall-clock guarantee for steps outside library semantics.
- For `PUT` with `If-Match`, retrying after an initial success can return `412`; run `GET`/reconcile rather than treating it as failure.
- Illustrates only a **PUT-compliant test API**. Never reuse this algorithm on undeduplicated `POST /payments`.

### Why Build a Fresh Publisher per Attempt?

This clarifies intent to reopen the file source. Even if a JDK `BodyPublisher` supports multiple subscriptions, that does not remove the need for a **stable file** and a **server interpreting identical requests as the same target state**.

## 14. `BodyPublishers.ofByteArray`: Bufferable Within Limits

When bodies are small and tightly bounded, you can read once into a byte array and keep it unchanged for replay:

```java
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

byte[] snapshot = "{\"value\":42}"
    .getBytes(StandardCharsets.UTF_8);

// Never mutate snapshot while the operation may still retry.
HttpRequest.BodyPublisher body =
    HttpRequest.BodyPublishers.ofByteArray(snapshot);
```

### Pros

- Independent of whether the original stream stays open.
- Easy to compute checksums or compare bytes across attempts.
- Easy to reuse across controlled retries/redirects.
- Fits small JSON payloads or metadata.

### Cons

- Large bodies consume RAM.
- Thousands of concurrent requests buffering megabytes pressure the heap.
- Byte arrays are mutable; enforce ownership/immutability.
- Sensitive data sits in memory and must follow security policies.
- **Buffering bytes does not prevent duplicate business effects.**

### Never Use `readAllBytes()` on Unbounded Sources

A large stream or user upload can exhaust memory if read completely into `byte[]` without size limits.

For large files, prefer **streaming from a stable snapshot** or **bounded disk spooling**, rather than piling everything into heap.

## 15. Disk Spooling to Turn a One-Shot Source into a Replayable Source

When an initial source is read-once yet technical retries are needed:

1. Read the initial stream **once**.
2. Write contents to a controlled temp file or object storage.
3. Verify **size and checksum**.
4. Keep the snapshot stable until the operation ends or reconciliation closes.
5. Open a **fresh** input stream from that snapshot for each attempt.
6. Delete the snapshot per policy once retries/reconciliation are truly finished.

```mermaid
flowchart TD
    A[One-shot input stream] --> B[Spool data within limits]
    B --> C{Full data written and checksum valid?}
    C -- No --> D[Stop, never send truncated body]
    C -- Yes --> E[Immutable snapshot]
    E --> F[Attempt 1: open fresh stream]
    F --> G{Retry needed and safe to repeat?}
    G -- Yes --> H[Attempt 2: open fresh stream from same snapshot]
    G -- No --> I[Finish or reconcile]
    H --> I
    I --> J[Clean up snapshot per retention policy]
```

### Required Operational Considerations

| Consideration | Why it matters |
| --- | --- |
| Size cap | Prevents unbounded sources from filling disk |
| Per-user/tenant quota | Prevents one client from exhausting storage |
| Checksum | Detects truncated/altered snapshots |
| File permissions | Prevents leaking upload contents |
| Encryption if needed | Protects sensitive data at rest temporarily |
| Crash cleanup | Prevents temp files from accumulating forever |
| Retention | Keeps long enough for retries, no longer |
| Disk-space handling | Never transmits incomplete snapshots |
| Atomic finalize | Marks snapshot complete only after full write |
| Cancellation | Clean up safely on caller cancel; server rollback not guaranteed |

**Spooling improves body replayability only; it solves neither `POST` retry policies nor post-commit unknown outcomes.**

## 16. `multipart/form-data`: Retries Must Check Every Part

Multipart upload example:

```http
POST /attachments HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=BOUNDARY-42

--BOUNDARY-42
Content-Disposition: form-data; name="document"; filename="report.pdf"
Content-Type: application/pdf

...PDF bytes...
--BOUNDARY-42
Content-Disposition: form-data; name="note"

Quarterly report
--BOUNDARY-42--
```

The body contains the **boundary, per-part headers, metadata, and part payloads**.

### Risks

- Source PDF file was closed or mutated.
- A part came from a read-once network stream.
- The `note` field re-reads evolving state between attempts.
- Multipart builder picks a **new boundary**, altering raw bytes.
- Part ordering shifts.
- A part's `Content-Type`/encoding is not preserved.
- Server fingerprints raw bytes while client re-serializes differently.
- `POST /attachments` creates a new attachment every call.

### Two Different Fingerprint Policies

**Raw-byte fingerprint:** Server requires **exact body bytes**. Client must freeze the boundary and deterministic serialization or snapshot the entire multipart message body.

**Semantic fingerprint:** Server compares parsed **field names, values, and part content hashes**; two multipart messages with different boundaries can still be equivalent per contract.

Never assume every API supports semantic fingerprints; with `Idempotency-Key`, check the server's exact policy.

### Do Not Store Only the Filename

`filename="report.pdf"` does not prove part contents are unchanged. The file may be overwritten with new content under the same name. Use byte snapshots or checksums to verify.

## 17. Content Coding, Compression, and Checksums

A request may carry:

```http
PUT /documents/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip

...gzip-compressed JSON bytes...
```

Distinguish:

- `Content-Type` describes the content's media type, e.g., JSON.
- `Content-Encoding` describes the applied **content coding**, e.g., gzip.
- `Accept` describes response formats the client accepts—**it does not make request bodies replayable**.
- `Content-Length` (when present and valid per framing) states the transmitted content byte length in context.
- Custom checksum headers are meaningful only when the **API publishes calculation/verification rules**.

### Same JSON Can Yield Different Gzip Bytes

Compressing the same JSON twice can yield different bytes if the compressor embeds metadata or settings differ. If the API fingerprints **raw encoded body bytes**, that discrepancy can reject the same key.

Options:

1. **Snapshot compressed bytes** and resend those exact bytes.
2. Server fingerprints **post-decoding** data per published rules.
3. Normalize compression deterministically if specifically required.

Never guess whether the server hashes **before or after** content decoding. And never substitute checksums for authentication/authorization.

### Checksums Do Not Prevent Duplicate Operations

Checksums verify data equality or intact delivery, yet two `POST`s with identical checksums can still be **two valid independent operations**. You need **operation identity** to prevent duplicate effects.

## 18. Distinguishing Replayability from Redirects and Authentication Challenges

A request may need to **resend its body** even when your application never explicitly wrote a retry loop.

### `307` and `308` Preserve Method and Body

Example:

```http
POST /old-upload HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream

...stream data...
```

Server returns:

```http
HTTP/1.1 307 Temporary Redirect
Location: /new-upload
```

Per `307` semantics, a client following the redirect automatically **must not change the method**; it must prepare to resend `POST` and the body to the new target. With a one-shot body, the HTTP client may **fail to do so**.

`308 Permanent Redirect` likewise preserves method under its corresponding rules.

**Never enable auto-follow redirects while ignoring body replayability and credential-forwarding policies across targets.**

### `301`, `302`, and `303` Differ

- Historically, `301`/`302` implementations can rewrite `POST` to `GET` in permitted cases.
- `303 See Other` typically directs clients to fetch another resource via `GET` or `HEAD`.

Hence, not every redirect means "resend the exact same body."

### `401`/`407` and Re-Authentication

An HTTP client may need to resend a request after an auth challenge:

- `401 Unauthorized` from the server.
- `407 Proxy Authentication Required` from a proxy.

Even if the app calls `send()` once, auth negotiation can force the client to replay the body depending on library and connection behavior. If the body is a one-shot stream, the follow-up send can fail.

### Design Checklist Before Sending Large Files

- Can authorization be sent upfront via a safe API-supported mechanism?
- Does the endpoint issue redirects?
- Do redirects cross to a different host? Are credentials forwarded securely per policy?
- Can the body publisher supply a fresh stream whenever the library needs one?
- If unable to replay, is auto-redirect disabled so it can be handled explicitly?

**Never disable TLS or leak tokens to foreign hosts just to make retries/redirects easier.**

## 19. `Expect: 100-continue` Reduces Wasted Sends, Not Replayability

For large requests, clients can use HTTP/1.1's `Expect: 100-continue` to **wait for an interim signal** before sending the body.

```http
POST /uploads HTTP/1.1
Host: api.example.test
Expect: 100-continue
Content-Type: application/octet-stream
Content-Length: 10485760
```

An ideal flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Headers, Expect: 100-continue
    S-->>C: 100 Continue
    C->>S: Body 10 MiB
    S-->>C: 201 Created or final status per API
```

### What `100 Continue` Actually Means

It is an **interim response**, not business completion confirmation. It does **not**:

- Guarantee the full body was sent and saved.
- Guarantee the request won't execute twice.
- Replace a final `2xx` response.
- Make a read-once stream re-openable.
- Permit retrying `POST` after a timeout without idempotency.

HTTP clients/servers also handle `100-continue` timeouts and edge cases differently. Never rely on this mechanism to safeguard financial transactions.

## 20. Resumable Uploads Require an Application-Layer Protocol

For large uploads over unstable networks, a better solution than "resend the whole file" is often **resumable upload**.

Illustrative application protocol:

1. Client creates upload session `U` and persists the ID.
2. Server reports total size, committed offsets, and checksum verification rules.
3. Client uploads parts with **part/offset identifiers**.
4. On timeout, client **queries U's status**.
5. Client resends only unverified parts or resumes from a confirmed offset.
6. Server verifies full bytes/checksums before publishing the complete resource.
7. Client finalizes/commits using an operation with an idempotency contract.

### Custom Protocol Example, Not Default HTTP

```http
POST /upload-sessions HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: upload-op-1001

{"filename":"report.pdf","size":10485760}
```

Hypothetical server returns:

```http
HTTP/1.1 201 Created
Location: /upload-sessions/U1001
Content-Type: application/json

{"uploadId":"U1001","receivedBytes":0}
```

Client uploads a part via a stable URI:

```http
PUT /upload-sessions/U1001/parts/0 HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
X-Part-SHA256: <sha256-hex>
Content-Length: 1048576

...1 MiB bytes...
```

`X-Part-SHA256` is a **custom header in this illustrative API**, not a standard header automatically enforced by HTTP.

The server can:

- Lock part ID `0` to its fixed checksum and bytes.
- Resending part `0` with identical content: produces no duplicate effect.
- Reject the same part ID with a mismatched checksum.
- Return the list/offsets of committed parts.
- Finalize the upload only when all parts arrive and the full-file checksum matches.

### Why Query Offsets/Parts?

If the `PUT /parts/0` response is lost, the client doesn't know whether the part committed. It can:

- Query `GET /upload-sessions/U1001` per API.
- Reuse `PUT` with the same part URI and payload if the endpoint is idempotent.
- Never blindly call `POST /parts` creating a new part for the same bytes.

**These URIs, headers, and bodies form a custom contract, not built-in HTTP upload resumption.**

## 21. Do Not Abuse `Content-Range` on `PUT` as a Universal Upload Resume Standard

You may see `Content-Range` in `206 Partial Content` responses when downloading **part** of a resource via HTTP range requests. That **does not mean** every server accepts `PUT` with `Content-Range` to append file chunks.

Standard HTTP specifies that servers **must not arbitrarily treat `PUT` with `Content-Range` as partial updates**; `PUT` has full-target-state replacement semantics, while partial updates require dedicated mechanisms.

Practical alternatives:

- Upload-session APIs with fixed part URIs/IDs.
- `PATCH` with media types and offset semantics **explicitly published by the endpoint**.
- Dedicated resumable protocols like **tus** if adopted by the system (a separate protocol layered on HTTP).
- Object-storage multipart upload protocols with upload IDs and part numbers.

### Distinguishing Range Downloads from Upload Resumption

| Activity | HTTP mechanism | Additional requirements |
| --- | --- | --- |
| Partial file download | `Range`/`206 Partial Content` when supported | Byte assembly and matching validators |
| Full file re-upload | `PUT` or `POST` per API | Replayable body and idempotency |
| Resume from offset | Dedicated upload protocol | Upload ID, offset, checksums, and state sync |
| Re-send one part | Fixed part URI/ID or dedicated mechanism | Part dedup and checksum |
| Finalize upload | Commit operation | Prevent double commit; durable references |

**Never convert a standard upload request into a resume request unless the server publishes support for it.**

## 22. Servers Can Process Streams Incrementally and Cause Partial Effects

A server does not necessarily wait for the **entire body** before starting work.

Streaming handler example:

```text
Read part 1 -> write temp file
Read part 2 -> write temp file
Read part 3 -> write metadata to DB
Client loses connection before final part
```

The server might leave behind:

- Incomplete temp files.
- Upload records stuck in `IN_PROGRESS`.
- Some persisted parts.
- Emitted logs/events.
- Prematurely committed resources due to design flaws.

### Safer Server Design

1. Separate **RECEIVING**, **VALIDATING**, **COMMITTING**, **COMPLETED**, and **FAILED/EXPIRED**.
2. Bound body size, read duration, and part counts.
3. Verify checksum/byte counts before publishing the complete resource.
4. Use temp files and controlled finalization.
5. Bind uploads to operation IDs/tenants.
6. Purge temp records/files securely per retention policy.
7. Prevent concurrent writers on the same upload session when forbidden.
8. Persist state so clients can query and resume safely after timeouts.

Never equate "70% of bytes received" with "resource completed." Final business states must remain unambiguous.

### Why Does Server-Side Cleanup Matter?

If an upload fails at 90% and the client cannot retry, temp files can linger, consume disk, or leak data. Schedule periodic cleanup, enforce quotas, and lock down access; a client closing its connection **does not guarantee the server cleaned everything up**.

## 23. `POST` with `Idempotency-Key` Still Needs a Replayable Body

Suppose the server supports:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: op-order-5001

{"sku":"BOOK-42","quantity":1}
```

The server can store:

```text
scope = tenant-A + POST /orders
key = op-order-5001
fingerprint = hash(request payload per contract)
state = COMPLETED
resource = /orders/101
```

If the response is lost, the client can perform a genuine retry only when:

- Keeping the same key.
- Keeping an **equivalent** payload/fingerprint.
- Keeping the same scope/account.
- Staying within TTL and retry policies.
- Having a re-readable body source.
- Server actually deduplicating and returning stored results or references.

### When the First Stream Is Gone, a Key Cannot Recreate Lost Bytes

Suppose a `POST` streams live camera footage and times out. Even with a key, the client may **be unable to reproduce the same video segment**. Seeing the same key with a different body, the server must reject the mismatch rather than treating it as a valid retry.

**An idempotency key lets the server recognize the operation; it does not recreate lost data.**

### Conversely: Replayable Body with Changing Keys

If the client holds a complete byte snapshot yet generates a new key per retry, the server may create multiple orders. Both safeguards must work together.

## 24. File Mutated Between Attempts: A Hard-to-Catch Bug

Profile upload example:

```text
t=0s: user selects report.pdf, 1 MiB
t=1s: attempt 1 begins sending report.pdf
t=2s: another app overwrites report.pdf with new content
t=3s: attempt 1 times out
t=4s: retry reopens the same path report.pdf
```

Though the path matches, **the bytes differ**.

### Protections

- Take an immutable snapshot before attempt 1.
- Lock write access/file ownership during upload if the environment allows.
- Compute hashes before and after sending; if hashes differ, **do not treat it as a same-payload retry**.
- Use content-addressed temp storage if architecture permits.
- Pin source version/ETag when sourcing from object storage.
- For files mutable during reads, use snapshots/copy-on-write or strong TOCTOU mitigations.

### Pre- and Post-Send Hashing Does Not Completely Solve TOCTOU

A file can mutate **while** being read and revert before the second check. Critical transactions need truly immutable sources or filesystem/object-store snapshots, not merely size/mtime checks.

## 25. Compressed, Signed, or Timestamped Requests

A request can depend on:

- An HMAC signature over **body bytes**.
- Timestamps/nonces in headers.
- `Content-Encoding: gzip`.
- Custom API checksums.
- Tokens expiring mid-retry.
- Randomly generated multipart boundaries.

On retry, two layers must remain right:

1. **Business intent and payload** keep identical meaning per contract.
2. **Transmitted message** is validly signed/encoded at send time.

### Re-Signing May Be Allowed; Changing Intent Is Not

An API may permit clients to recompute signatures/timestamps on retry while keeping:

```text
operationId = K
business payload = P
fingerprint(P) = F
```

Yet if the server fingerprints the entire raw request including timestamps, retries will mismatch unless the contract excludes irrelevant metadata.

Separate **deliberately changing technical headers** (signatures, trace IDs) from **immutable business data** (amounts, recipients, order quantities).

### Never Reuse Expired Signatures

If a signature binds to an expiration time, resending raw bytes with the stale signature can trigger `401`/`403` on attempt 2. Re-sign **per contract** without stripping authentication or mutating payloads.

## 26. Retry Conditions After HTTP Statuses and Connection Errors

| Status/event | Retryable? | Body-related condition |
| --- | --- | --- |
| `200`/`201`/`204` success | Usually stop | Send no more |
| `202 Accepted` | Do not resend submit just because job isn't done | Poll status per contract |
| `400`/`415`/`422` | Usually stop | Fix syntax/media type/schema |
| `401`/`407` | Per auth contract | Body may need replaying after challenge |
| `409` | Do not retry blindly | May be in-progress operation or conflict |
| `412` | Do not retry verbatim | Stale precondition; reconcile |
| `408 Request Timeout` | Conditional | Understand how much request was transmitted |
| `413 Content Too Large` | Usually stop | Shrink/chunk body per API |
| `429 Too Many Requests` | Conditional | Respect `Retry-After` and rate-limit scope |
| `500 Internal Server Error` | Only with justification | May occur after commit |
| `502 Bad Gateway` | Conditional | Never assume upstream did not process |
| `503 Service Unavailable` | Conditional | Backoff, `Retry-After` if present |
| `504 Gateway Timeout` | Conditional | Outcome may be uncertain |
| Connect timeout | Possibly | Check prior attempts/silent retries |
| Write timeout mid-body | **Not by default** | Server/gateway may have received part or all |
| Read timeout post-body | **Not by default** | Server may have committed |
| `307`/`308` redirect | Not an error retry | Preserves method/body; requires replayable publisher |

**Transient errors are only a necessary condition.** For side-effecting `POST`s, always check idempotency and business outcomes before auto-resending.

## 27. Deadlines, `Retry-After`, and Attempt Limits

Suppose:

```text
maxAttempts = 3
overallDeadline = 8 seconds
perAttemptTimeout = 2 seconds
baseBackoff = 200 ms
maxBackoff = 2 seconds
```

A valid retry requires:

```text
1. Encountered a recoverable error.
2. Same operation and safe to repeat.
3. Replayable body with no missing bytes.
4. Attempts remaining.
5. Overall deadline remaining.
6. Not cancelled by caller.
7. Permitted by retry budget/circuit breaker.
8. Waited per backoff + jitter + Retry-After.
```

### `Retry-After` Does Not Guarantee Body Replayability

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
```

Waiting 5 seconds addresses **timing only**. If the stream was lost or the operation is non-idempotent, the client still **must not retry**.

### Computing Wait Time

```text
localDelay = cappedExponentialBackoffWithJitter(retryNumber)
serverDelay = parseRetryAfterIfAny(response)
wait = max(localDelay, serverDelay)

remaining = overallDeadline - elapsed

if wait + minimumUsefulAttemptTime > remaining:
    STOP
else:
    waitCancellably(wait)
    revalidateBodyAndOperation()
    retry()
```

If `Retry-After` exceeds the deadline, never trim it down to retry early. Stop or hand off to a purpose-built background workflow.

## 28. When a Body Cannot Be Replayed, What Options Remain?

| Scenario | Viable option | Condition |
| --- | --- | --- |
| Small JSON built from state | Snapshot bytes before attempt 1 | Sufficient memory, data protection |
| Large stable file | Open fresh stream per attempt | File immutable, integrity checked |
| Read-once stream | Spool to disk before sending | Quotas, encryption, cleanup |
| Live event data | Split into identified/checksummed segments | Protocol supports segments |
| Large upload over flaky network | Resumable/multipart upload with session ID | Server tracks offsets/part states |
| Payment POST with unknown outcome | Query transaction reference | Reliable state source |
| Uncertain if server created resource | GET/query by business reference | Endpoint provides sufficient guarantees |
| File mutated | Start new operation after verifying old state | Never swap payloads under old key |
| Cannot reconstruct initial data | Stop and report clear status | Never fake request with different body |

### Choosing the Right User Message

If an upload fails and **no body copy exists**, inform the user appropriately—e.g. **"unable to resume from the previous source; please reselect the file"**—instead of silently sending an empty body.

If a payment times out with an **unknown outcome**, show **"checking transaction status"** or equivalent rather than immediately claiming definitive failure or prompting a duplicate payment.

## 29. Practicing with `curl`: Files and Replayable Data

Commands assume a **test API** at `http://127.0.0.1:8080`. They do not assert a live server exists or supports dedup/resume.

### 29.1. `PUT` Full File from Disk

```bash
curl -i \
  --request PUT \
  --header 'Content-Type: application/octet-stream' \
  --data-binary '@document-snapshot.bin' \
  http://127.0.0.1:8080/documents/doc-1001
```

`--data-binary @file` transmits exact file bytes, unlike `--data` variants that can strip/alter line endings. Check your curl version and request construction.

**Retry conditions:** file exists, bytes unchanged; server honors PUT semantics; error transient; budget remaining.

### 29.2. `--upload-file` Typically Uses PUT

```bash
curl -i \
  --upload-file document-snapshot.bin \
  http://127.0.0.1:8080/documents/doc-1001
```

This also relies on a re-readable file. Using stdin or a read-once pipe changes replayability and must be verified.

### 29.3. `POST` with Idempotency Key When Supported by API

```bash
curl -i \
  --header 'Content-Type: application/json' \
  --header 'Idempotency-Key: order-op-5001' \
  --data-binary '{"sku":"BOOK-42","quantity":1}' \
  http://127.0.0.1:8080/orders
```

If the API commits to deduplication:

- Keep key `order-op-5001` for **one logical operation**.
- Retries must keep the same key and payload.
- Server must verify fingerprint/scope/TTL.
- Never assume every HTTP server understands `Idempotency-Key`.

### 29.4. Avoid Broad Retries on Undeduplicated Upload POSTs

```bash
curl -i \
  --form 'document=@document-snapshot.bin' \
  http://127.0.0.1:8080/attachments
```

`curl` provides retry flags like `--retry` and `--retry-all-errors`, yet **never enable overly broad retries** on side-effecting `POST`s lacking deduplication.

With multipart forms, each invocation can pick a **different boundary**; if the API requires raw-byte fingerprints, check the contract or snapshot the raw message body.

### 29.5. `stdin`/Pipes Require Special Caution

```bash
cat document-snapshot.bin | curl -i \
  --data-binary @- \
  http://127.0.0.1:8080/attachments
```

Data from `stdin` arrives via a pipe; never assume it stays available to re-read after one attempt consumes it. Some tools may buffer part or all input before sending, yet **never infer a general safe retry guarantee from stdin usage**.

Create an explicit snapshot file if guaranteed replay and size control are required.

### 29.6. Checking Checksums Across Attempts

```bash
sha256sum document-snapshot.bin
```

This command applies where `sha256sum` is installed; use your OS's equivalent hash tool otherwise. If the checksum changes across attempts, **do not treat it as a same-payload retry**.

Pre/post hashing is only diagnostic; truly immutable sources are required to prevent mid-read mutations.

## 30. 32-Scenario Test Matrix

| Case | Scenario | What to verify |
| --- | --- | --- |
| T1 | `BodyPublishers.ofString`, fixed string | Identical bytes and charset across attempts |
| T2 | `ofByteArray`, unmutated array | Identical body bytes across attempts |
| T3 | `ofByteArray`, mutated array | Test detects change or blocks retry |
| T4 | `ofFile`, immutable file | Re-openable, checksum matches |
| T5 | `ofFile`, deleted file | Fails with source error; never sends empty body |
| T6 | `ofFile`, modified file | Never treated as same-payload retry |
| T7 | `ofInputStream` returning same object | Subsequent attempt fails/EOF; not treated as valid replay |
| T8 | `ofInputStream` opening fresh stream | Reads full bytes from start |
| T9 | Read-once network stream | Does not auto-retry without snapshot |
| T10 | Reactive hot publisher | Never assumes late subscribers receive history |
| T11 | Reactive cold publisher querying live data | Verifies whether data is actually immutable |
| T12 | Multipart with mutated file part | Detects mismatch via fingerprint |
| T13 | Multipart generating new boundary | Complies with raw-byte or semantic fingerprint contract |
| T14 | Gzip body with different bytes, same JSON | Matches published canonicalization policy |
| T15 | Upload cut off at 70% | Does not blindly send remaining 30% without API support |
| T16 | HTTP/1.1 chunked transfer interrupted | Not mistaken for resumable upload |
| T17 | `100 Continue` followed by timeout | Does not assume commit or replayability |
| T18 | `307` redirect with one-shot body | Does not auto-follow when body cannot be replayed |
| T19 | `401` challenge with body stream | Does not replay an already-consumed source |
| T20 | `PUT` succeeds, response lost | With replayable body, retry keeps same target state |
| T21 | `PUT` with `If-Match`, retry gets `412` | Reconciles; never loops endlessly |
| T22 | `POST` same body, no key | Does not auto-permit retry after read timeout |
| T23 | `POST` with key, mutated body | Server rejects fingerprint mismatch |
| T24 | `POST` with key, stable body and scope | Does not create second business effect |
| T25 | `POST` with expired-TTL key | Queries/reconciles before late retry |
| T26 | `503 Retry-After: 10`, non-replayable body | Does not retry even after waiting 10 seconds |
| T27 | `429` with retry delay exceeding deadline | Stops new attempts |
| T28 | Caller cancels during backoff | Does not open stream or send next attempt |
| T29 | Gateway buffers full body before timeout | Does not assume server didn't process |
| T30 | Duplicate upload part ID, matching checksum | Does not write part twice if contract is idempotent |
| T31 | Duplicate upload part ID, mismatched checksum | Rejects mismatch; never overwrites silently |
| T32 | Concurrent retries across two instances | Single owner/transaction; zero duplicate side effects |

### Multi-Layer Verification, Not Just Status Codes

A reliable test asserts:

```text
sameLogicalOperationAcrossAttempts()
sameRequestPayloadOrDocumentedEquivalent()
requestByteCountIsCompleteForEveryAttempt()
resourceVersionMatchesExpectedResult()
businessEffectsForOperation() <= 1
noCrossTenantReplay()
unknownOutcomeIsNotReportedAsCertainFailure()
noRetryWhenBodyCannotBeRecreated()
```

This is **behavioral pseudocode**, not a prebuilt test framework API.

### Fault Injections to Run

- Sever connection mid-body transmission.
- Drop response after server commit.
- Kill worker after saving temp file before finalization.
- Send two concurrent retries with the same operation key.
- Delete/modify the source file between attempts in test environments.
- Rotate multipart boundaries between attempts.
- Have proxy return `307` on a one-shot stream body.
- Simulate `401` challenges forcing body replay.
- Trigger deadline expiry or cancellation mid-body transmission.
- Simulate `429`/`503` with `Retry-After` exceeding remaining time.

**Never inject duplicate payments/orders or drop responses on real production.**

## 31. Common Design Mistakes

| Misconception | Correct understanding |
| --- | --- |
| "`PUT` is idempotent so retry even when the stream is exhausted." | Must resend identical state and complete body |
| "Holding `HttpRequest` keeps every body replayable." | Underlying publishers/sources may be one-shot |
| "`InputStream` has `reset()` so it is always retryable." | Not every stream supports it and it isn't always valid |
| "Returning the same stream from a supplier reopens data." | Supplier must open a fresh stream from byte zero |
| "Opening the same file path always gives identical bytes." | File may have changed or been deleted |
| "Reading the whole stream to log then sending is fine." | Stream was consumed before sending |
| "Body has a checksum so `POST` auto-deduplicates." | Checksums verify integrity, not intent identity |
| "Two POSTs with identical JSON are the same transaction." | Can be two independent intents |
| "With `Idempotency-Key`, the server remembers the body for retries." | Server enforces dedup/fingerprint; client still needs replayable body |
| "Chunked transfer means uploads can resume." | Chunking is framing, not a resume protocol |
| "Having sent 7 MiB means the server definitely saved 7 MiB." | Gateway buffering and server commits differ |
| "Sending the remaining 3 MiB is a valid retry." | Requires an upload session/offset protocol |
| "`100 Continue` confirms the resource was created." | Only an interim response |
| "`307` redirects work with any one-shot stream." | Redirects keep method/body and thus require replayability |
| "`401` token refresh doesn't need to resend the body." | Many auth flows require re-transmitting the request |
| "Multipart boundary can change and raw fingerprints still match." | Raw bytes may differ |
| "`Content-Encoding: gzip` always yields identical bytes." | Depends on compressor/metadata; verify |
| "`Content-Range` on PUT is a universal upload resume standard." | Requires a server-supported partial-upload protocol |
| "`503` guarantees the server processed nothing." | May have committed while response was lost |
| "Backoff/jitter fix non-replayable bodies." | They only govern retry timing |
| "Deadline expiry means the server rolled back." | Client deadlines do not cancel server side effects |
| "Buffering every upload in RAM is always best." | Risks OOM and security exposure; use quotas/snapshots |
| "Identical responses prove one side effect." | Check business references and downstream effects |
| "A file path is an immutable content identifier." | Immutability requires snapshots/versions/hash contracts |
| "A successful file upload means email/webhook ran once." | Downstream events need deduplication too |
| "Retries happen only because of my own loop." | Clients may replay via auth/redirects or silent gateway retries |

## 32. Self-Check Questions and Exercises

**Q1.** Why is `PUT` HTTP-idempotent yet a `PUT` upload from an already-consumed `InputStream` must not be retried?

**Q2.** What is wrong with `BodyPublishers.ofInputStream(() -> sameStream)`?

**Q3.** When can `BodyPublishers.ofFile(path)` support retries? Is matching file path alone sufficient?

**Q4.** Two `POST /orders` requests carry identical JSON bytes; why can the server validly create two orders?

**Q5.** Conversely, how should the same `Idempotency-Key` with a modified product quantity in the body be handled?

**Q6.** What is a *hot publisher*, and why might a second subscriber miss initial data?

**Q7.** A client wrote 7/10 MiB to a socket before disconnecting. May it send just the final 3 MiB in a new request?

**Q8.** How does `Transfer-Encoding: chunked` differ from resumable upload?

**Q9.** Why does `100 Continue` not prove the server committed the resource?

**Q10.** An API returns `307 Temporary Redirect` for a `POST` with a one-shot body. What conditions must the client check?

**Q11.** A request uses `multipart/form-data` and the boundary changes between attempts. When can fingerprints still match?

**Q12.** Why can re-gzipped data differ byte-for-byte even if the original JSON is unchanged?

**Q13.** What problem does disk spooling solve? What problems does it fail to solve?

**Q14.** A `PUT` with `If-Match: "v7"` times out, and the retry returns `412`. What conclusions can you draw?

**Q15.** What can a server do when receiving only a partial upload body while keeping recovery safe?

**Q16.** A `POST /payments` gets `503 Retry-After: 5`. After 5 seconds, the body is replayable. Is it safe to resend yet?

**Q17.** A file mutates between attempts. Pick two mitigations and explain the limitation of checking `mtime` alone.

**Q18.** Why should unbounded `readAllBytes()` be avoided for large uploads?

**Q19.** Name at least six checks a request with a body must pass before retrying.

**Q20.** Name six critical test cases for an upload API supporting retry/resume.

### Suggested Answers

1. Method idempotency assumes identical requests; an exhausted stream cannot re-supply the body, making attempt 2 truncated or invalid.
2. It returns the exact already-read or closed object. The supplier must return a **fresh, complete** stream per transmission.
3. When the file remains present, immutable, readable, and faithfully replayable; matching path alone is insufficient because content can change.
4. Both requests can represent two distinct **business intents**; POST does not deduplicate by default.
5. Compare fingerprints and reject the mismatch per contract; never silently return the old result or treat it as a valid retry.
6. A publisher emitting live events without replaying history; new subscribers may see only future items.
7. Not automatically. Query committed offsets/parts and use an upload protocol with session IDs, offsets, and checksums.
8. Chunked is byte framing over a single HTTP/1.1 connection; resume is an application contract tracking received state.
9. `100` is an interim response during body transmission, not a final result.
10. Must be able to replay the body and protect credentials/auth when following `Location`, since `307` preserves the method.
11. When the server compares parsed contents using published **semantic fingerprint** rules rather than raw bytes.
12. Compressor settings/metadata can alter encoded bytes; use snapshots or semantic fingerprints per contract.
13. Spooling creates a re-openable source; it does **not** make POST idempotent or confirm the server did not commit.
14. Attempt 1 may have succeeded and changed the ETag, or another actor updated it. Use GET/reconcile instead of assuming success or failure.
15. Persist upload session state and checksums/offsets, use separate finalization, hide incomplete files from readers, and clean up temp files.
16. Not yet. Requires server-side idempotency guarantees or proof the prior attempt never ran; `Retry-After` only sets timing.
17. Take an immutable snapshot; use content hashes/versions or lock the source. `mtime` may stay unchanged, update asynchronously, or lack resolution.
18. It can exhaust all RAM and cause OOM; use quotas, immutable-file streaming, or bounded disk spooling.
19. Transient error, method/business safety, replayable body source, same operation/key/payload, attempts remaining, deadline remaining, retry budget, not cancelled, honoring `Retry-After`.
20. Examples: mid-body disconnect, post-commit response loss, duplicate part ID retry, part ID with mismatched checksum, file mutated between retries, two concurrent requests, TTL expiry, gateway `307`, auth challenges, post-crash cleanup.

## Remember

- **One-shot sources cannot rewind on their own.** Retaining an `InputStream` or `HttpRequest` object does not guarantee body replayability.
- **Body replayability and business idempotency are separate conditions.** Safe retries require **both**, plus attempt/deadline bounds.
- **`BodyPublishers.ofInputStream` needs a supplier returning fresh streams; `ofFile` needs an immutable file; `ofByteArray` needs an unmutated array.**
- **Sending partial body bytes does not tell you how much the server committed.** Gateways may buffer, and servers may stream incrementally or commit before response delivery.
- **HTTP chunked transfer is not resumable upload.** Resumption needs upload sessions, offsets, part IDs, checksums, and an explicit API contract.
- **`307`/`308`, auth challenges, and silent retries can also require replaying the request body**, even without an explicit application `send()` loop.
- **`POST` with deduplication keys still needs an equivalent payload**; keys do not restore lost input data.
- **Spooling/snapshots enable replay**, yet carry memory, storage, security, and cleanup costs.
- **Backoff, jitter, and `Retry-After` govern retry timing only**; they fix neither exhausted streams nor indeterminate transactions.
- **When unable to replay or unsure of safety, stop and reconcile**; never send empty bodies or mint new operations to "work around" timeouts.

Whenever an HTTP request with a body needs resending, verify the chain: **data source → snapshot/representation → faithfully replayable bytes → method and idempotency → uncertain server state → deadline/budget → retry or reconcile**. Only when every link holds is a retry both data-accurate and business-safe.
