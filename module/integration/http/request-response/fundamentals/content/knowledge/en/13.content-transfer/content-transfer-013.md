# Expect: 100-continue, Accepting Body Transfer, and Early Rejection Responses

## 1. The problem: why not immediately send a multi-gigabyte request body?

Suppose a Java client wants to upload an invoice file to an API:

```http
POST /v1/invoices/import HTTP/1.1
Host: api.shop.example
Authorization: Bearer <token>
Content-Type: application/octet-stream
Content-Length: 50000000

[50,000,000 bytes of file content]
```

If the token has already expired or the server rejects files above a limit, transmitting **50 MB** before learning it was rejected wastes bandwidth, time, and resources. In many cases the server only needs to inspect the **request line and initial headers** to reject, without reading the body.

HTTP supports the **`Expect: 100-continue`** mechanism: the client can **send headers first**, wait for the server to report **`100 Continue`** encouraging it to begin sending the body, or receive an early-rejection **final response**.

Success example:

```text
Client  → Server: request line + headers, Expect: 100-continue
Server  → Client: HTTP/1.1 100 Continue
Client  → Server: request body bytes
Server  → Client: HTTP/1.1 201 Created + final response
```

Early rejection example:

```text
Client  → Server: request line + headers, Expect: 100-continue
Server  → Client: HTTP/1.1 413 Content Too Large
Client  : no need to continue uploading body (if not yet sent)
```

**Do not misunderstand:** `100 Continue` is **not** confirmation of business success, does not replace `201 Created`/`200 OK`, and does not guarantee the final body will be accepted. It is solely an **informational response** concerning proceeding to send request content.

This lesson belongs to the **Content Transfer** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module aims for full understanding of the HTTP request–response journey across URLs, methods, statuses, headers, bodies, versions, and connections; while analyzing caching, redirects, content negotiation, and transport errors for semantically sound client–server integration.

### Learning outcomes

After this lesson, learners can:

1. Explain accurately how `Expect: 100-continue`, `100 Continue`, and final responses differ.
2. Describe the client–server state machine when receiving `100`, final `401`/`413`/`417`, timeouts, or connection errors.
3. Identify checks a server can perform **before the body** and checks only possible **after the body**.
4. Understand why clients must not wait endlessly for `100`, and why upload savings are not guaranteed in every topology.
5. Apply across HTTP/1.1, HTTP/2, and HTTP/3; distinguish from TLS handshakes, CORS preflights, `103 Early Hints`, and `101 Switching Protocols`.
6. Recognize impacts of Content-Length/chunked, content coding, proxy buffering, keep-alive, and connection cancellation.
7. Experiment with Java 11+ `HttpClient.expectContinue(true)`, a local Java `ServerSocket`, and `curl`.
8. Design suitable retries/idempotency, timeouts, logging, and tests for large uploads.

## 2. Placing Expect at the right point in the HTTP journey

An HTTP exchange still has a request and response as usual. `Expect: 100-continue` simply adds a **coordination phase before sending the request body**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: POST /v1/invoices/import + headers + Expect: 100-continue
    Note over S: Validate information available in headers
    S-->>C: 100 Continue (informational)
    C->>S: Request body, possibly streamed incrementally
    Note over S: Read full body, decode, validate, run business logic
    S-->>C: 201 Created + final response
    Note over C,S: 100 does not replace the final response
```

**Three points to separate:**

- **Before receiving body:** check method, route, headers, authentication, and declared limits *where enough info exists*.
- **After `100 Continue`:** client may begin transmitting body; server must still enforce framing, byte limits, and content validation.
- **After processing body:** final response expresses actual outcome, whether success or error.

Sometimes the server produces a **final response immediately** with no `100`. Sometimes the client starts sending the body after a wait timer **without having received `100`**. These states are part of the design, not automatically protocol errors.

## 3. Without Expect: how is a normal request body sent?

Without Expect, the client typically sends headers and body back-to-back on the connection:

```text
POST request headers
<empty line CRLF>
body bytes ............... body end
                         ↑
                    server returns final response
```

The server can still **respond early** even if the client did not send Expect, yet many body bytes may already sit in socket buffers or on the wire before the client sees the rejection. Client and server can also read/write **concurrently** depending on HTTP library, proxies, and connection state.

| Approach | Strength | Limitation |
|---|---|---|
| Send headers + body immediately | Avoids extra wait turn; great for small bodies | Risks wasted upload if rejected from headers |
| `Expect: 100-continue` with brief wait | Chance to skip large body when server rejects early | Can add RTT/latency; needs timeouts and hop support |
| Dedicated metadata/preflight API per contract | Validates policy and creates upload session early | Adds API state; does not replace integrity/security of actual upload |

**Key phrase:** Expect is an **optimization opportunity**, not a physical guarantee the client will send zero body bytes before a final response.

## 4. Basic syntax in HTTP/1.1

The client can send:

```http
POST /v1/invoices/import HTTP/1.1
Host: api.shop.example
Authorization: Bearer demo-token
Content-Type: application/octet-stream
Content-Length: 50000000
Expect: 100-continue

```

Notice: the empty line after headers is the end of the **header section**, **not yet followed by the 50 MB body**. The client can pause briefly.

The server accepts the content-transfer phase:

```http
HTTP/1.1 100 Continue

```

Then the client sends exact body bytes per declared framing and the server produces the **final response**, e.g.:

```http
HTTP/1.1 201 Created
Location: /v1/invoices/imports/I-42
Content-Type: application/json
Content-Length: 26

{"jobId":"I-42","ok":true}
```

**Business values in the example are illustrative.** ASCII body `{"jobId":"I-42","ok":true}` is exact **26 bytes**; in real implementations, the server must recompute CL for the *exact bytes* of the actual body rather than copying 26 as a default for every response.

### What does NOT happen

- `100 Continue` **has no response content**, not an intermediate JSON body.
- `100` creates no resource, is not `201`, and is not "final HTTP success."
- The client **does not send a second request** after `100`; it continues sending the **body of the same request**.
- The server must never treat `100` as replacing size/format/content checks during upload.

## 5. `100 Continue` is an informational response; the final response ends the exchange

In HTTP status code semantics, **`1xx`** are informational responses. They can appear **before** the final response and have no response body of their own.

| Status | Kind | Purpose |
|---|---|---|
| `100 Continue` | Informational | Tells client it can proceed sending request content |
| `101 Switching Protocols` | Informational with distinct semantics | Switches protocol per matching request/agreement; **not** permission to upload |
| `102 Processing` | Informational, used in certain contexts | Signals request is being processed; **does not** replace `100` |
| `103 Early Hints` | Informational | Supplies early header hints (e.g., preloading); **does not** confirm body acceptance |
| `200 OK` | Final success | Successful final HTTP outcome per method |
| `201 Created` | Final success | New resource created per semantics |
| `401 Unauthorized` | Final client error | Missing/invalid valid authentication credentials |
| `413 Content Too Large` | Final client error | Server rejects content exceeding limits |
| `417 Expectation Failed` | Final client error | Declared expectation cannot be met |

Typically when observing through high-level HTTP clients, code sees only the **final status**; `100` was handled internally. Thus **not seeing `100` in `response.statusCode()` does not mean the server never sent it**.

### One exchange can have multiple 1xx responses

Some stacks/proxies can emit multiple informational responses during an exchange. Clients must handle each per its semantics and **continue reading until the final response**. However, arbitrary `1xx` ordering or emitting them after the final status is not allowed.

## 6. Early rejection: final `401`, `413`, `417` arriving before the body

Suppose right from headers, the server determines the request is unacceptable:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: POST headers + Expect: 100-continue + Content-Length: 50000000
    Note over S: Auth failed or declared size exceeds limit
    S-->>C: Final 401 or 413
    Note over C: If body not yet sent, skip unnecessary upload
    Note over S: Close or safely clean up connection
```

Upon receiving the final response, the client **no longer waits for `100 Continue`**. If the body has not been sent, the client can omit sending it; if partially sent, it must stop/cancel the upload per the API and protocol version.

| What the server knows from headers | Potentially suitable final response | Note |
|---|---|---|
| Missing/invalid token | `401 Unauthorized` with suitable authentication challenge | Do not read a giant body just to learn the token is bad |
| Valid credentials yet unauthorized | `403 Forbidden` | Policy decision; does not mean Expect itself failed |
| Declared CL exceeds limit | `413 Content Too Large` | Streaming bodies must still be bounded; CL may be absent or spoofed |
| Unsupported media type | `415 Unsupported Media Type` | Do not confuse with `406` |
| Malformed header/request | `400 Bad Request` | Reject per syntax/rules |
| Expectation cannot be met | `417 Expectation Failed` | Do not mechanically use instead of 401/413 |
| Route missing or method unsupported | `404` / `405` per scenario | Can be decided before body |

**Never promise "zero-byte upload"**: the client might stop waiting, body bytes may be in flight, proxies may buffer, or the server might not reply early in time. Expect's value is **reducing wasted transmission**, not a physical guarantee.

## 7. Distinguishing "permitted to send body" from "business data accepted"

When the server sends `100 Continue`, it generally only knows the request headers **were not rejected at that moment**. Actual content can still fail later:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Headers + Expect
    S-->>C: 100 Continue
    C->>S: JSON bytes
    Note over S: Check UTF-8 / JSON / schema / business rules
    S-->>C: 422 Unprocessable Content
    Note over C: Request was sent, yet business logic rejected it
```

### Why can't `100` guarantee `201`?

The server **does not yet know**:

- Whether JSON matches valid syntax and schema.
- Whether the body has full bytes per CL/chunked/H2/H3 framing.
- Whether gzip/br (if used) decompresses validly.
- Whether a file contains viruses/disallowed formats if checked by the app.
- Whether the database transaction ultimately commits.

**Post-body checks remain mandatory.** A server hastily emitting `100` cannot assume a file is valid or a user is authorized to create the resource regardless of actual payload.

## 8. Client-side state machine: bounded wait then decide

```mermaid
flowchart TD
    A["Build request with content + Expect: 100-continue"] --> B["Send initial headers"]
    B --> C{"What arrives first?"}
    C -- "100 Continue" --> D["Start/continue sending body"]
    C -- "Final response" --> E["No need to send body if not started; handle final"]
    C -- "Short wait timer expires" --> F["May send body per client/policy"]
    C -- "Connection error" --> G["Report error; classify retry/uncertain outcome"]
    F --> D
    D --> H{"Body and final response"}
    H -- "Final success" --> I["Verify final body/business state"]
    H -- "Final error" --> J["Stop/cancel body, release resources"]
    H -- "Timeout/reset" --> G
```

**Never wait indefinitely** for `100`: older servers, intermediaries, or quirky implementations may never send informational responses. After a bounded wait window, the client can start sending the body per valid policy, or abort the request upon deadline.

### Two timers needed

1. **Wait window for `100`**: usually relatively short; covers only the pre-body phase.
2. **Overall request/upload/response deadline**: bounds total operation time and I/O steps.

Do not set both to the exact same value and mistake "haven't seen `100`" for "server business failure." Wait time for `100`, request timeout, and network timeout mean different things.

## 9. Server does not send `100` immediately: what happens?

Some servers/intermediaries read the body directly or do not fully support Expect. A compliant client **must not deadlock indefinitely** waiting for the signal.

Possible outcomes:

- Server sends an early final response without `100`.
- Client's `100` wait timer expires and it sends the body; server processes normally.
- Server/connection closes or resets while client waits/sends.
- Proxy buffers the request, preventing the origin from seeing the client's exact Expect sequence.

### Two-sided deadlock scenario

If the client insists on waiting forever for `100` while the server only sends final after reading the whole body, both sides can **hang waiting on each other**. Avoid this with a **dedicated client Expect timeout** and servers/gateways handling Expect per HTTP rules.

### Is a "silent" server buggy?

You cannot tell from a single log line. Check whether the server already sent a final response, whether a proxy held the message, whether the client waited with a timeout, and whether the body had already started transmitting. Evaluate conformance per specific protocol/version/hop.

## 10. When should Expect be enabled and when not?

| Context | Worth considering? | Reason |
|---|---|---|
| Large file upload over WAN/cellular | **Yes** | Chance to avoid sending MB/GB if rejected from headers |
| Upload API requiring clear token/ACL/declared size | **Yes** | Server can validate before reading body |
| 200-byte JSON POST | **Usually unnecessary** | Extra wait can cost more than sending body |
| Ordinary GET with no request body | **No** | No body worth delaying |
| Large streamed body with unknown size upfront | **Possible** | Can use H1 chunked / H2–3 streaming; still needs limits |
| Payload right next to a very fast backend | **Measure** | Wait RTT may outweigh bandwidth saved |
| Incompatible proxy/API gateway | **Test/fallback needed** | May block/drop 1xx forwarding or buffer body |
| Upload to object storage via signed URL/session | **API-dependent** | Expect does not replace signed URL/size checks/commit flow |

**There is no universal size threshold** to always enable it. Measure real traffic: early-rejection rate, upload bytes avoided, RTT, P95/P99 latency, and client library capabilities.

## 11. `417 Expectation Failed`: when the expectation cannot be satisfied

`Expect` is a request header field expressing client **expectations**. The standardized and widely used expectation is `100-continue`.

If the server cannot satisfy an expectation, `417 Expectation Failed` may apply:

```http
POST /v1/files HTTP/1.1
Host: api.shop.example
Expect: some-unknown-feature
Content-Length: 100

```

```http
HTTP/1.1 417 Expectation Failed
Content-Length: 0
Connection: close

```

This example distinguishes semantics — it is **not** a suggestion to invent custom non-standard expectation tokens in real apps.

### Do not misuse 417

- Invalid auth token → use `401` or `403` per contract.
- Body over limit → use `413 Content Too Large`.
- Unsupported request media type → `415 Unsupported Media Type`.
- Invalid JSON/schema after receiving body → validation contract status, e.g., `400` or `422`.
- Server truly cannot satisfy expectation → `417`.

**Note:** a client may decide to retry the request **without Expect** after `417` in appropriate cases. For non-idempotent methods, retries must obey safety policies and contracts; never accidentally turn one `POST` into two business actions.

## 12. `Content-Length` and `Transfer-Encoding: chunked` are independent of Expect

`Expect: 100-continue` **does not determine how long the body is** and is **not transfer framing**. In HTTP/1.1:

| Scenario header | Meaning |
|---|---|
| `Content-Length: 50000000` | Body expected to be exact 50,000,000 **octets**, if CL applies validly |
| `Transfer-Encoding: chunked` | Splits H1 request body into chunks and last chunk; total bytes need not be known upfront |
| `Expect: 100-continue` | Client wants a chance to receive a signal before sending body |
| `Content-Encoding: gzip` | Request representation is gzipped; server must decode when supported |
| `Content-Type: application/json` | Content media type; does not describe transfer framing |

**Never send both CL and TE** in a sender-generated HTTP/1.1 request. Seeing both is **invalid and dangerous message framing**, never cured by adding Expect.

### With Content-Length

```http
POST /v1/files HTTP/1.1
Host: api.shop.example
Content-Type: application/octet-stream
Content-Length: 1200000
Expect: 100-continue

```

After `100` (or once client policy starts sending), the client must send the **exact byte count** to complete the request. If only 500,000 / 1,200,000 bytes arrive before connection drops, the upload is **incomplete**.

### With H1 chunked

```http
POST /v1/files HTTP/1.1
Host: api.shop.example
Transfer-Encoding: chunked
Content-Type: application/octet-stream
Expect: 100-continue

```

After the Expect phase, the body can stream in chunks. The receiver must read the valid **last chunk and trailer section end**. A chunked request missing its last chunk does not become valid just because the server emitted `100 Continue`.

### Never use Expect when there is no content

Contentless requests such as ordinary resource GETs **have no reason** to send `Expect: 100-continue`. Under HTTP semantics, clients **must not** generate this expectation on a request with no content. Origins also **must not** emit `100 Continue` when the message has no content.

## 13. `Expect` and `Content-Encoding`: checks before and after compression

Suppose a client uploads gzipped JSON:

```http
POST /v1/imports HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 45000
Expect: 100-continue

```

Header `Content-Length: 45000` counts **encoded gzip bytes**, not decompressed JSON size. Before the body, the server can check:

1. Is the user allowed to call the import API?
2. Does the endpoint support `Content-Encoding: gzip`?
3. Is `Content-Type: application/json` among allowed types?
4. Does the declared 45 KB gzip exceed the **encoded-body limit**?

After permitting the body, the server **still must**:

1. Verify HTTP framing and actual received byte count.
2. Decompress gzip with limits on **decoded bytes, CPU/time, and memory**.
3. Decode UTF-8, parse JSON, and validate schema.
4. Check business conditions, then commit or reject.

### Why doesn't checking CL prevent decompression bombs?

A 45 KB gzip request can expand to hundreds of MB in some cases. `100 Continue` allows starting transmission, **not certifying** the body stays within limits after decompression.

## 14. Content negotiation differs from Expect

HTTP has multiple headers about "expecting" or "accepting," yet each field has a distinct role:

| Field | What is the client saying? | Who decides? |
|---|---|---|
| `Expect: 100-continue` | Wants to know upfront whether to start sending request content | Server/intermediary emitting informational/final response |
| `Accept: application/json` | Which media type it wants in the **response** | Server selects representation |
| `Accept-Encoding: br, gzip` | Which **response content codings** it accepts | Server picks permitted coding |
| `Content-Type: application/json` | Which media type represents request content | Client declares, server validates |
| `Content-Encoding: gzip` | Which coding compressed request content | Client declares, server checks/decodes |
| `TE: trailers` | Willingness to process trailing fields per version/hop | Does not replace Expect |

**Never use `Accept-Encoding` to say "request body is gzipped"** and never use `Expect` to say "response must be JSON." These mechanisms can coexist in one request while solving different problems.

## 15. HTTP/2: can have `100 Continue`, yet no H1 chunked

`Expect: 100-continue` semantics still apply in HTTP/2. How requests and responses are framed differs from HTTP/1.1:

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    C->>S: HEADERS :method=POST, expect=100-continue, content-length=N
    S-->>C: HEADERS :status=100
    C->>S: DATA frames carrying request body
    C->>S: Request-side END_STREAM
    S-->>C: HEADERS :status=201
    S-->>C: Response-side DATA / END_STREAM
```

**This is a semantic diagram**, not a frame dump. Key points to remember:

- `100` travels as **informational response HEADERS** (`:status: 100` pseudo-header), not an H1 textual status line.
- No `Transfer-Encoding: chunked` or H1 last chunk `0\\r\\n\\r\\n`.
- DATA frames carry the request body; client and server manage end-of-stream per H2.
- Request stream and response stream in one exchange can progress **interleaved**; the server can send final before the client finishes sending the body.
- On early server rejection, peers must handle **cancellation/stream reset** and avoid assuming all DATA arrived.

### Why doesn't a `100` response end the stream?

`100` is solely an **interim header block**; the final response still follows (unless the exchange fails due to transport/protocol error). Never set `END_STREAM` on the response just because `100` was emitted, claiming completion.

## 16. HTTP/3: informational HEADERS on QUIC streams

HTTP/3 uses QUIC and H3 frames without HTTP/1.1 chunk framing. A request can send HEADERS with `expect: 100-continue` followed by DATA on the QUIC request stream; the server can emit interim HEADERS carrying `:status: 100` or a final response.

| H3 scenario | Interpretation |
|---|---|
| Client sends request HEADERS with Expect | May pause briefly before body per policy |
| Server sends response HEADERS `:status: 100` | Informational, not yet final |
| Server sends `:status: 413` early | Final rejection; client can stop/cancel upload |
| QUIC stream reset | Operation may have been cut off; not a valid final response |
| Valid QUIC stream termination | Framing complete per version; still verify business body |
| `Transfer-Encoding: chunked` | **Unused** in H3 |

**Transport-layer differences do not alter `100 Continue` semantics.** H3 needs no TCP FIN to mark each response end, and **never uses H1 last chunks**.

## 17. Proxies, gateways, and CDNs: who actually sent `100 Continue`?

The path may look like:

```mermaid
flowchart LR
    C["Java client (HTTP/2)"] --> E["Edge / CDN"]
    E --> G["API gateway (HTTP/1.1)"]
    G --> O["Origin service"]
    O --> G
    G --> E
    E --> C
```

At any hop, a proxy/gateway can:

- **Receive headers first, check policy at the edge**, and return final 401/413 **without calling origin**.
- Generate/forward informational `100` per rules, then forward request body.
- **Buffer the entire request body** before forwarding; origin might never see the client's Expect wait phase.
- Translate HTTP versions H2/H3 → H1, choosing new framing per hop.
- Reject the request for size/authorization/malformed headers at a hop other than origin.

**Never infer the origin server sent `100` just because the client received a `100`.** Informational responses may be handled/synthesized by a compliant intermediary along the chain. When troubleshooting, log **ingress/egress version, hop, time-to-100, source of final status, and bytes forwarded**.

### Example: gateway decides early rejection

Client declares CL 100 MB; gateway policy max is 20 MB. Gateway can return `413` before reading the body. Origin never sees the request. This outcome remains semantically valid HTTP and saves bandwidth **from gateway to origin**, and even from client to gateway if the client waited.

### Example: proxy buffering erases optimization benefits

Client sends the body because it did not get 100 in time; edge receives all 100 MB before forwarding to origin. Even though origin later rejects from headers, **client-to-edge still transferred the bytes**. If end-to-end bandwidth savings matter, test **against the real production topology**, not just direct to origin.

## 18. Early final responses and HTTP/1.1 keep-alive: keep message boundaries aligned

Suppose the server receives POST headers with CL 50 MB and decides to return `413` **before reading the body**. The next concern is the **connection**:

1. The client may still send partial body bytes, especially if it did not wait for `100`.
2. If the server returns the connection to the keep-alive pool as clean, remaining body bytes can be misread as the next request.
3. The HTTP stack must properly **drain/discard the remaining request body** or **close the connection** per protocol and policy.

### Two handling strategies in HTTP/1.1

| Strategy | Advantage | Limitation |
|---|---|---|
| Reject early, send final, and **close connection** | Simple; avoids reusing a connection with unread body | Loses keep-alive; client may see reset/broken pipe |
| Consume/discard remaining body before reusing | Keeps connection if framing finishes safely | Costs bandwidth/CPU/timeout; must cap to avoid DoS |

**Never arbitrarily "seek to some byte" on the same H1 connection** if framing is unsynchronized. A connection with conflicting or incomplete framing must never return to the pool as clean.

### In HTTP/2 and HTTP/3

Streams are delimited individually; you can cancel the **request stream** or signal stopping body receipt per version mechanism without necessarily closing the whole connection. Even so, client and server must still handle **stream cancellation and flow control**, never assuming you can send 413 and drop all state.

## 19. Early-rejection responses may not arrive cleanly at the client

An origin may emit `413`, yet the client observes:

- Final `413` as desired.
- `IOException`/connection reset if the connection closed while the client was still writing.
- Timeout if a proxy/transport failed to forward the early response.
- A different HTTP error synthesized by the gateway due to upstream/connection errors.

**Any single symptom does not prove origin misbehavior**; investigate with request ID and exact hop. Never write retry logic converting every socket error into `413` or every timeout into `504`.

### Why can't the server guarantee 100% bandwidth savings?

Even when a final response is emitted right after request headers, some body bytes may already have been sent by the client or an intermediary. Additionally, TLS/TCP/QUIC buffers, concurrent send/receive, and gateway buffering affect actual wire byte counts per hop.

## 20. Expect does not replace authentication, authorization, and size enforcement

**Pre-`100` checks** should prioritize what is knowable from headers:

- Method, route, API version, maintenance status.
- Authorization headers, token/session validity, and resource permissions.
- Whether `Content-Type` and `Content-Encoding` are supported.
- Declared Content-Length if present; user/project quotas, rate limits, and upload policies.
- Precondition/header constraints per contract.

**Post-`100` checks** remain mandatory:

- Read full request body per framing; missing CL bytes/chunk terminal/stream end is incomplete.
- Limit **actual encoded bytes**, decoded bytes, line/record size, CPU/time, and concurrency.
- Verify checksums and malware/file signatures if required by policy.
- Parse JSON/CSV/ZIP per declared format and validate business rules.
- Transactions/commits/idempotency and side effects.

An attacker or buggy client can declare a smaller CL than reality, send a malformed body, or send small compressed data that expands massively. **No early header check replaces inspecting the actual received data.**

## 21. Measuring benefit: bytes avoided, extra RTT, and processing cost

Suppose a file upload is **50,000,000 bytes** on an effective uplink of **5,000,000 bits/second**. If the server can return `413` from headers alone, potential body transfer time avoided in an ideal network model is:

```text
Body bits = 50,000,000 bytes × 8 bits/byte = 400,000,000 bits
Transfer time ≈ 400,000,000 / 5,000,000 = 80 seconds
```

If Expect makes the client wait roughly **one RTT** before sending the body, say RTT = 50 ms in a simple model, then for accepted requests it adds roughly 50 ms **when waiting actually occurs**.

| Outcome | With Expect and timely server reply | Without waiting for Expect |
|---|---|---|
| Large upload rejected from headers | Can avoid most of the 80 seconds of transfer in example | Risks sending many bytes before seeing rejection |
| Upload accepted | May add one wait round trip | Can send body immediately |
| Tiny few-hundred-byte upload | Wait overhead can exceed benefit | Usually simpler |
| Gateway buffers or drops 100 | End-to-end benefit shrinks | Avoids that wait yet can still reject late |

**Numbers are illustrative calculations, not live system measurements.** RTT, TLS, contention, congestion control, HTTP/2 multiplexing, proxy buffering, and client timeouts can all shift outcomes.

### Metrics to collect

- `expect_requests_total` and rate of **pre-body** final responses.
- `expect_wait_ms` from sending headers until `100`, final, or wait expiration.
- `upload_bytes_attempted`, `upload_bytes_sent`, `upstream_bytes_received`, with clear **hop and byte layer**.
- `early_reject_count_by_status` (401/403/413/415/417...).
- P50/P95/P99 total upload duration, first response latency, cancellation/reset rates.
- CPU and RAM from gateway buffering/rejections.

Never use "file size on disk" as actual TCP bytes; content encoding, framing, TLS, and retries alter the measurement.

## 22. Java 11+ HttpClient: enabling `expectContinue(true)` via API

Java `java.net.http.HttpRequest.Builder` supports `expectContinue(true)`. Minimal example calling the localhost practice server later in this lesson:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ExpectContinueClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        byte[] payload = "hello world!"
            .getBytes(StandardCharsets.UTF_8); // 12 ASCII bytes.

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8114/accept"))
            .timeout(Duration.ofSeconds(12))
            .header("Content-Type", "text/plain; charset=utf-8")
            .expectContinue(true)
            .POST(HttpRequest.BodyPublishers.ofByteArray(payload))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Final HTTP status: " +
            response.statusCode());
        System.out.println("Final response body: " +
            response.body());
    }
}
```

### Key things to know

1. `expectContinue(true)` sets the expectation on the **request builder**; do not add a duplicate Expect header across layers or write raw text bodies trying to synthesize informational responses.
2. `BodyPublishers.ofByteArray(...)` tells the HTTP stack the content bytes so it can set framing/`Content-Length` properly.
3. `client.send(...)` with `ofString()` returns the **final HTTP response**. `100` may be handled internally by the stack rather than appearing as the final `HttpResponse` printed by code.
4. If the request is rejected from headers, the implementation may skip subscribing to / consuming the body publisher; **do not treat that as a guarantee across every version/client that 0 bytes are sent**.
5. `.timeout(...)` is the library-managed request deadline, **not necessarily a separate setting for the `100` wait window**. Check your runtime docs if you need fine control over that phase.

### Switch endpoints to observe early final responses

In the demo environment, change the URL to `/deny401` or `/deny413` and rerun. The server will send an early final response. With Java HttpClient, **the observed result** may be the final status or an I/O error in certain races due to connection closure; never hardcode exception wording as invariant across all JDKs.

## 23. Java BodyPublisher: large uploads should not buffer all of RAM

`BodyPublishers.ofByteArray()` is convenient for small bodies. For large files, use streaming or file-based publishers:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;
import java.time.Duration;

public class ExpectContinueFileUpload {
    public static void main(String[] args) throws Exception {
        Path file = Path.of("sample-upload.bin"); // Test file created by learner.
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/files"))
            .timeout(Duration.ofMinutes(5))
            .expectContinue(true)
            .header("Content-Type", "application/octet-stream")
            .POST(HttpRequest.BodyPublishers.ofFile(file))
            .build();
        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        System.out.println("Final HTTP status: " +
            response.statusCode());
    }
}
```

**This is API-illustration code**, not a command against a live server: `api.example.test` is a fictitious documentation hostname, and `sample-upload.bin` must be prepared in your own environment if practicing. Do not create this binary file inside the lesson repository.

### Benefits and limitations

- `ofFile` avoids reading the entire file into a `byte[]` before building the request.
- The file must exist, be readable, and remain unmodified mid-transfer.
- For streaming bodies with **unknown length upfront**, framing can differ: H1 uses chunked when suitable, H2/H3 use DATA/stream end.
- Even after `100`, the server **can still** reject while reading the body or after validation.
- A **retry** policy is needed: a stream/file publisher may not replay safely if the source changes, and a side-effecting POST may already have committed even if the response drops.
- Never treat `Expect` as bypassing authentication, quotas, size limits, or checksum verification.

## 24. Java ServerSocket on localhost: simulating `100` and early-rejection branches

To observe the exact order **initial request headers → optional 100 → body → final**, use a tiny HTTP/1.1 server intended solely for **your private learning environment** on `127.0.0.1:8114`.

Endpoints:

| Path | Server decision from headers | After body | Expectation |
|---|---|---|---|
| `/accept` | Sends `100` if valid Expect and expected body | Reads full bytes, returns `200` with byte count | Observes provisional and final |
| `/deny401` | `401 Unauthorized` immediately | Does not read body | Client has chance to skip upload |
| `/deny413` | `413 Content Too Large` immediately | Does not read body | Simulates policy early rejection |
| `/reject-after-body` | Sends `100` if applicable | Reads body then returns `422` to illustrate final validation | `100` does not guarantee success |
| Unknown Expect token | `417 Expectation Failed` | Does not read body | Distinguishes invalid expectation |

### Self-contained Java code

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public class ExpectContinueDemoServer {
    private static final int PORT = 8114;
    private static final int MAX_HEADERS = 16 * 1024;
    private static final long MAX_BODY = 1024 * 1024;

    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(
                PORT, 16, InetAddress.getByName("127.0.0.1"))) {
            System.out.println("Listening: http://127.0.0.1:" + PORT);
            while (true) { // Ctrl+C to stop local demo.
                try (Socket socket = server.accept()) {
                    socket.setSoTimeout(6000);
                    handle(socket);
                } catch (Exception error) {
                    System.err.println("Demo connection: " +
                        error.getClass().getSimpleName());
                }
            }
        }
    }

    private static void handle(Socket socket) throws Exception {
        InputStream in = socket.getInputStream();
        OutputStream out = socket.getOutputStream();
        String block = new String(readHeaders(in),
            StandardCharsets.ISO_8859_1);
        String[] lines = block.split("\\r\\n");
        String[] start = lines[0].split(" ");
        if (start.length < 3) {
            reply(out, 400, "Bad Request", "");
            return;
        }

        String method = start[0];
        String path = start[1];
        String expect = "";
        String length = null;
        boolean transferEncoding = false;

        for (int i = 1; i < lines.length; i++) {
            int colon = lines[i].indexOf(':');
            if (colon < 1) continue; // Demo: not a production HTTP parser.
            String name = lines[i].substring(0, colon)
                .toLowerCase(Locale.ROOT);
            String value = lines[i].substring(colon + 1).trim();
            if (name.equals("expect")) expect = value;
            if (name.equals("transfer-encoding")) {
                transferEncoding = true;
            }
            if (name.equals("content-length")) {
                if (length != null) {
                    reply(out, 400, "Bad Request", "");
                    return;
                }
                length = value;
            }
        }

        if (!"POST".equals(method)) {
            reply(out, 405, "Method Not Allowed", "");
            return;
        }
        if (!expect.isEmpty() &&
                !expect.equalsIgnoreCase("100-continue")) {
            reply(out, 417, "Expectation Failed", "");
            return;
        }
        if (path.equals("/deny401")) {
            // The reply helper below adds WWW-Authenticate automatically.
            reply(out, 401, "Unauthorized", "");
            return;
        }
        if (path.equals("/deny413")) {
            reply(out, 413, "Content Too Large", "");
            return;
        }
        if (!path.equals("/accept") &&
                !path.equals("/reject-after-body")) {
            reply(out, 404, "Not Found", "");
            return;
        }
        // Demo only supports CL to read body; production supports H1 chunked.
        if (transferEncoding) {
            reply(out, 501, "Not Implemented", "");
            return;
        }
        if (length == null) {
            reply(out, 411, "Length Required", "");
            return;
        }

        long expected;
        try {
            expected = Long.parseLong(length);
        } catch (NumberFormatException error) {
            reply(out, 400, "Bad Request", "");
            return;
        }
        if (expected < 0) {
            reply(out, 400, "Bad Request", "");
            return;
        }
        if (expected > MAX_BODY) {
            reply(out, 413, "Content Too Large", "");
            return;
        }
        if (expected == 0) {
            reply(out, 400, "Bad Request", "");
            return; // Do not emit 100 for requests with no content.
        }

        if (expect.equalsIgnoreCase("100-continue")) {
            writeAscii(out, "HTTP/1.1 100 Continue\r\n\r\n");
            out.flush();
        }

        // Read exact declared bytes. Count only, do not write file.
        byte[] buffer = new byte[4096];
        long remaining = expected;
        while (remaining > 0) {
            int count = in.read(buffer, 0,
                (int) Math.min(buffer.length, remaining));
            if (count < 0) {
                throw new IOException("Premature EOF in request body");
            }
            remaining -= count;
        }

        if (path.equals("/reject-after-body")) {
            reply(out, 422, "Unprocessable Content", "");
        } else {
            reply(out, 200, "OK",
                "{\"receivedBytes\":" + expected + "}");
        }
    }

    // Read headers precisely until CRLFCRLF without reading ahead into body.
    private static byte[] readHeaders(InputStream in)
            throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        byte[] end = {13, 10, 13, 10};
        int matched = 0;
        while (bytes.size() < MAX_HEADERS) {
            int b = in.read();
            if (b < 0) throw new IOException("EOF in headers");
            bytes.write(b);
            matched = b == end[matched]
                ? matched + 1 : (b == 13 ? 1 : 0);
            if (matched == end.length) return bytes.toByteArray();
        }
        throw new IOException("Headers too large");
    }

    private static void reply(OutputStream out, int code,
            String reason, String text) throws IOException {
        byte[] body = text.getBytes(StandardCharsets.UTF_8);
        String challenge = code == 401
            ? "\r\nWWW-Authenticate: Bearer realm=\"demo\"" : "";
        writeAscii(out, "HTTP/1.1 " + code + " " + reason +
            "\r\nContent-Type: application/json; charset=utf-8" +
            challenge +
            "\r\nContent-Length: " + body.length +
            "\r\nConnection: close\r\n\r\n");
        out.write(body);
        out.flush();
    }

    private static void writeAscii(OutputStream out, String value)
            throws IOException {
        out.write(value.getBytes(StandardCharsets.US_ASCII));
    }
}
```

### Non-ignorable limitations of this server

- Listens only on **loopback `127.0.0.1:8114`**, handles one request/connection, and closes the socket after each turn.
- **Not a production HTTP parser**: does not handle full H1 grammar, authentication, complex duplicate fields, request-target validation, chunked uploads, concurrency, or TLS.
- `/deny401` simulates early rejection with `WWW-Authenticate: Bearer realm="demo"`; this is still **not real auth**. Production requires genuine authentication and challenges.
- `/deny413` always rejects for easy observation rather than checking size; on the other branch the server caps at 1 MiB.
- `/reject-after-body` intentionally returns `422` after reading the full body to show `100` does not guarantee success; it **neither parses JSON nor runs real validation**.
- Uses `Connection: close` to avoid reusing a connection with unread body after an early final response.
- The server may see resets/broken pipes if the client starts sending body upon rejection; that is a race condition real environments must handle.

**Never run this raw server on public networks, and never use it with real data/credentials.** Use hardened production HTTP servers/gateways.

## 25. `curl`: observing request headers, `100`, and final responses yourself

While running the server from section 24 with the JDK in a test environment:

```bash
javac ExpectContinueDemoServer.java
java ExpectContinueDemoServer
```

In another terminal, try a **12-byte** ASCII body:

```bash
# Success: see 100 Continue then final 200.
curl --http1.1 -v \
  -H 'Expect: 100-continue' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/accept

# Early final 401 before reading body.
curl --http1.1 -v \
  -H 'Expect: 100-continue' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/deny401

# Early final 413 before reading body.
curl --http1.1 -v \
  -H 'Expect: 100-continue' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/deny413

# Server emits 100, receives body, then final 422.
curl --http1.1 -v \
  -H 'Expect: 100-continue' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/reject-after-body

# Unsupported expectation → 417.
curl --http1.1 -v \
  -H 'Expect: unknown-demo-expectation' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/accept
```

**Commands only target localhost under your control**; no need to create test files in the project. The body `hello world!` is **12 ASCII bytes**; with `--data-binary`, curl sends this exact data (without form encoding like `-d`).

### What to look for in `curl -v` traces

Notable milestones (formatting varies by version):

```text
> POST /accept HTTP/1.1
> Host: 127.0.0.1:8114
> Content-Length: 12
> Expect: 100-continue
>
< HTTP/1.1 100 Continue
<
... request body sent ...
< HTTP/1.1 200 OK
< Content-Length: ...
```

This is a **conceptual trace with other lines omitted**, not a guaranteed literal transcript. `curl -v` may print progress messages such as upload complete or stopped upload. The key observation is the **ordering of interim/final relative to when body sending begins**.

### Configuring curl's 100 wait timeout

curl provides the flag:

```bash
curl --http1.1 -v --expect100-timeout 2 \
  -H 'Expect: 100-continue' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/accept
```

`--expect100-timeout 2` sets a **maximum ~2-second wait** for the 100-continue mechanism before proceeding to send the body per curl's behavior. It **does not replace the overall deadline** for the entire transfer; combine with other timeouts such as `--max-time` per policy. Defaults may vary by curl version/invocation; **never assume one universal default across all systems**.

### Observing WITHOUT Expect

```bash
curl --http1.1 -v \
  -H 'Expect:' \
  --data-binary 'hello world!' \
  http://127.0.0.1:8114/accept
```

In curl, `-H 'Expect:'` typically strips the Expect header from the request for comparison. Without Expect, the body can be sent immediately; the server still must read exact CL before sending final.

### PowerShell 5.1

`curl` may be an alias for `Invoke-WebRequest`; use `curl.exe` to invoke the curl binary:

```powershell
curl.exe --http1.1 -v -H "Expect: 100-continue" --data-binary "hello world!" http://127.0.0.1:8114/accept
curl.exe --http1.1 -v -H "Expect: 100-continue" --data-binary "hello world!" http://127.0.0.1:8114/deny413
```

**Never put real Bearer tokens, cookies, or private data into `-v` terminal logs.** These traces display sensitive headers/metadata; use dummy payloads in authorized environments.

## 26. Server may reject early with `401`, yet the client may see a connection error

For example, `/deny401` sends final before reading the body and closes the TCP connection. The client-side outcome is not always a tidy response object:

1. Client sends headers, waiting for `100`.
2. Server sends final `401` and closes connection.
3. Client may receive `401` before sending body → saves upload.
4. Yet if the client's wait timer expired and it started sending the body, it may hit **broken pipe/reset**, even though the server actually sent final.

### Proper handling in client libraries

- Prefer the **final response** if the HTTP client reports valid receipt.
- Classify as a **socket error** if no HTTP response was received or readable.
- Never invent status codes `401`, `413`, or `500` when no valid response actually arrived.
- Log correlation ID/bytes and inspect server/gateway logs if you need to know the exact status sent before connection close.
- Do not blindly retry side-effecting POSTs just because "no status was seen."

### Better practice in production

HTTP servers/frameworks usually manage the interplay among early final responses, request bodies, connection closure, and keep-alive. Use a framework/gateway that handles this properly rather than closing raw sockets amid race conditions untested.

## 27. Browser Fetch is not an `Expect`-configuration tool like Java HttpClient

Browsers control many request headers. In Fetch, **`Expect` is a forbidden request header name for page JavaScript**; code cannot rely on setting this header via `fetch` to drive a 100-continue handshake.

Example **not to use in production**:

```javascript
// DO NOT use: browser Fetch does not let scripts control
// Expect: 100-continue as an ordinary request header.
fetch("/v1/files", {
  method: "POST",
  headers: { Expect: "100-continue" },
  body: someBytes
});
```

The browser user agent and network stack may have their own strategies, yet **JavaScript applications must never assume they directly control waiting for/receiving 100**.

### So how do browsers avoid wasted uploads?

- Validate file size/MIME/name and permissions on the client for better UX, **while keeping the server as the security authority**.
- Use a **metadata endpoint** or create an **upload session** before transferring large bodies.
- Servers can issue signed URLs / resumable upload protocols.
- Use `AbortController` to cancel uploads when requested by the user or on flow errors.
- Handle final responses and network errors cleanly, never assuming an upload definitely never started after an exception.

Metadata-phase example:

```javascript
async function createAndUpload(file) {
  const begin = await fetch("/v1/uploads", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      fileName: file.name,
      size: file.size,
      contentType: file.type
    })
  });
  if (!begin.ok) throw new Error("Create upload failed: " + begin.status);
  const session = await begin.json();

  // session.uploadUrl must come from a trusted API, with appropriate
  // validation and authorization/signed URL policy.
  const uploaded = await fetch(session.uploadUrl, {
    method: "PUT",
    body: file
  });
  if (!uploaded.ok) throw new Error("Upload failed: " + uploaded.status);
  return session;
}
```

This is an **application protocol pattern**, not a pre-existing API. The server must validate all upload parameters and enforce limits; creating a session does not turn the subsequent upload into guaranteed success.

## 28. Do not confuse `Expect: 100-continue` with CORS preflight

Both mechanisms sometimes happen "before sending the main payload," yet they are completely different:

| Criterion | HTTP Expect / 100 Continue | CORS preflight |
|---|---|---|
| Initiator | HTTP client/stack sends expectation inside **the same request** with body | Browser sends **a separate OPTIONS request** when CORS requires |
| Purpose | Opportunity to avoid sending request content when server rejects early | Checks cross-origin policy for the intended request |
| Main exchange request body | May pause briefly before body | Main request is only sent after preflight succeeds |
| Early response | Informational `100 Continue` or final status | OPTIONS response with CORS policy headers/status |
| Involves URL/method/headers? | Yes, to check request before content | Yes, to verify browser cross-origin permissions |
| Can browser JS set Expect? | Not via standard Fetch | Browser decides preflight itself |
| Does CORS preflight passing replace auth? | **No** | **No** |

**Never call `100 Continue` an OPTIONS preflight.** In H1, `100` is an interim response of **the exact POST/PUT currently underway**, not a separate request.

## 29. `100 Continue` is not a TLS handshake or TCP ACK

The TLS handshake sets up the encrypted channel, TCP ACK acknowledges byte delivery at the transport layer, and `100 Continue` is an **HTTP response carrying HTTP application/protocol semantics**.

```text
DNS / TCP (or QUIC) / TLS
            ↓
HTTP request headers with Expect
            ↓
HTTP 100 Continue or final response
            ↓
HTTP request content (if continuing)
            ↓
HTTP final response / body
```

HTTP/2/3 stream framing and underlying TLS/QUIC do not turn `100 Continue` into a certificate of a healthy connection or a committed upload.

### "TCP received all packets" does not prove a valid body

The server still must check HTTP Content-Length/chunked/stream end, content coding, file checksums, and business contracts. A transport ACK is a low-level signal, not a final HTTP status or database commit.

## 30. 100 Continue and asynchronous upload: not the same design

An API may pick **direct upload** or a **job/session API** depending on requirements:

### Direct upload with Expect

```text
POST /v1/files (headers, Expect: 100-continue)
   ↓
100 Continue → send body → final 201/4xx/5xx
```

Good when the request can finish in one HTTP exchange and header checks suffice for early rejection.

### Create session, upload parts, then commit

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Upload service
    C->>S: POST /v1/uploads (metadata)
    S-->>C: 201 Created + uploadSessionId
    C->>S: PUT chunk 1 per session
    S-->>C: ACK chunk 1
    C->>S: PUT chunk 2 per session
    S-->>C: ACK chunk 2
    C->>S: POST /v1/uploads/{id}/complete
    S-->>C: 200/201 with result after verify/commit
```

Each step needs **its own API contract**, potentially including offsets, checksums, and expiration. Suits huge files or flaky networks, yet **is not automatically created by `Expect: 100-continue`**.

### Use `202 Accepted` when the server needs long processing

The server can finish receiving an upload, return `202 Accepted`, and provide a job resource for the client to poll progress. `202` is the **final HTTP response** of the ingestion exchange, not proof background processing finished. Do not confuse it with `100 Continue`.

| Mechanism | What does it confirm? |
|---|---|
| `100 Continue` | Shows server/intermediary encourages client to proceed **sending request content** |
| `201 Created` | Final HTTP outcome of resource creation, per semantics |
| `202 Accepted` | Request accepted for processing; processing may still be unfinished |
| Upload chunk ACK | Only confirms chunk under **application protocol**; does not guarantee file committed |
| Complete/commit API | Marks business outcome after verifying per contract |

## 31. Retries and idempotency: a failed response does not prove the server didn't write data

A scenario:

1. Client sends `Expect: 100-continue`.
2. Server sends `100`, reads full body, commits file/database.
3. Final `201` drops due to connection reset.
4. Client sees only `IOException` or timeout.

**Never conclude "the upload failed" just because the final response failed to arrive.** If the client retries a creation POST with a different ID, it risks creating duplicate records/files.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant DB as Storage
    C->>S: POST headers + Expect + Idempotency-Key: K-42
    S-->>C: 100 Continue
    C->>S: Body
    S->>DB: Commit object
    DB-->>S: Commit OK
    S--xC: Final response interrupted
    Note over C: Uncertain of true outcome
    C->>S: Lookup result / retry per contract with same key
    Note over S: Prevent duplicates if key is properly implemented
```

### Retry policy table

| Scenario | Safe to retry? | Conditions |
|---|---|---|
| GET/HEAD fails before response | Usually yes, bounded | Deadline, backoff, resource state |
| Idempotent-semantics PUT supported by server | Yes per contract | Preconditions, checksum, version |
| POST creating order/file without idempotency | **Never retry blindly** | May already have committed |
| POST with server-supported idempotency key | Yes with **same key/payload per contract** | Scope, TTL, concurrency, and stored outcome |
| Upload session/chunks | Can resume | Offset/ETag/part ID, dedup |
| Server returned `413` definitely due to size | Usually do not retry identical body | Must reduce content or switch contract |
| Server returned `401` | After re-authenticating per flow | Never loop endlessly on bad tokens |
| Server returned `417` | May drop Expect if policy allows | Evaluate side effects before retrying |
| Network reset before final | Outcome **uncertain** | Prioritize lookup/idempotency |

### An idempotency key is not an automatic guarantee

Simply adding:

```http
Idempotency-Key: K-42
```

... has no effect if the server **does not recognize and track keys**. Contracts must define key uniqueness, expiration, request equivalence, response replay, and concurrent call handling. `Expect: 100-continue` solves none of those.

## 32. Server rejects while body is mid-transfer: states can be complex

A server may read part of a body before realizing it must stop, e.g.:

- Actual bytes exceed quota despite valid declared CL or streaming/chunked.
- Gzip decompression ratio too high.
- Invalid file signature despite valid declared `Content-Type`.
- JSON parser hits an early syntax error.
- Database/storage is full or service entered maintenance.

The server can then emit a **final error response** before the client finishes sending the body. However:

1. Some HTTP clients **do not read responses concurrently while uploading**, so the final response may be noticed late.
2. The client may already have pushed bytes into TLS/socket buffers.
3. The server/gateway must cancel the request body or safely drain/discard to avoid corrupting connection state.
4. If partial file/DB state was created, rollback/staging/quarantine is needed.
5. An HTTP final status **does not tell** how many body bytes the client sent, which hop received them, or when transactions committed.

### Never send a second final status

If the server already sent final `413`, it must not send another final `500` on the same exchange as if there were two HTTP outcomes. If socket errors occur after emitting final, log them as post-final/connection-handling events rather than overwriting historical status.

## 33. The pre-body header check problem: what can actually be trusted?

Information in initial headers helps servers decide early, yet **client-declared headers are never absolute proof**.

| Header/info | Usable for early decision | Must still check afterward |
|---|---|---|
| `Content-Length` | Reject if declared length exceeds quota | Actual bytes, framing, true bounds |
| `Content-Type` | Reject disallowed types | Magic bytes/file signature/schema |
| `Content-Encoding` | Reject unsupported codings | Successful decoding / decoded limits |
| `Authorization` | Early authentication and authorization | Resource permissions and business rules |
| `Host`/authority/route | Select vhost and endpoint | Never trust arbitrary malformed routing/Host from clients |
| `If-Match`/ETag | Check precondition against existing data | Races/concurrency/version handling |
| Declared file metadata | Choose upload plan, quota | Actual file digest, content consistency |
| `Expect` | Decide whether to send interim or final | Never guarantees body bytes will be valid |

### Watch out for absent Content-Length

An H1 request can use `Transfer-Encoding: chunked` when total byte length is unknown upfront. HTTP/2/3 have DATA/stream end. **Absent CL does not mean "body size = infinite yet trusted."** Servers must limit **actual bytes** while reading, terminate framing validly, and return an appropriate status when policy limits are exceeded.

### Watch out for Content-Length equal to 0

Requests with no content should not send `Expect: 100-continue`. Servers must not emit `100` for contentless requests; if the API requires a body and receives none, it can return a final validation error right away.

## 34. Logs and metrics sufficient to diagnose Expect across multiple hops

A useful trace captures:

```text
request_id
ingress_http_version / egress_http_version
method / route
expect_header_seen
content_length_declared
interim_100_sent_at / received_at
final_status / final_headers_sent_at
upload_body_started_at / body_bytes_received
upstream_body_bytes_forwarded
request_stream_end_reason
origin_transaction_state
client_cancelled / timeout_class
```

### Cause table from telemetry

| Observation | Well-founded inference |
|---|---|
| Client receives `413` before body; upload bytes near 0 | Early rejection achieved its goal |
| Origin sees 0 bytes yet edge received whole body | Edge buffering/forwarding policy worth checking |
| Client waits for `100` and times out; origin saw no Expect | Check proxy/header forwarding/config |
| Client sees `100` and final `422` | Server permitted sending content, then business validation rejected |
| Server logs `201`, client times out | Check final response path and idempotent retries |
| Client sees reset when server sends early 401 | Likely connection close/race while body was being sent |
| H2 stream resets, H1 origin sent final | Inspect gateway translation/cancellation |
| Multiple retries of the same POST | Audit idempotency and duplicate side effects |

**Never log tokens, cookies, private bodies, or raw files** just to prove Expect works. Use correlation IDs, timestamps, byte counts, and aggregated states. Define metrics clearly so "bytes client attempted to send" is distinct from "bytes origin actually received."

## 35. Security: request smuggling, resource exhaustion, and Expect

### 35.1. Do not relax HTTP framing because of Expect

An HTTP/1.1 message with **conflicting CL and TE** or invalid duplicate length fields must be handled safely; `Expect: 100-continue` does not legitimize the message. If proxy and origin apply different framing rules, request desynchronization risks arise.

### 35.2. Limits before and after body

Enforce:

- Header size/count and request-line size limits.
- Idle/overall timeouts and connection quotas.
- Encoded/decoded body limits.
- Streaming parser/file size, decompression ratio, record counts.
- Rate limits per user/IP/route where appropriate.
- Early rejection with 401/403/413/415/417 per semantics.

### 35.3. Never turn waiting for `100` into indefinitely held resources

A client waiting forever while a server holds sockets/workers waiting for the body can cause deadlocks or resource exhaustion. Enforce timeouts on both sides, bounded queues, connection limits, and cancellation.

### 35.4. Do not depend on the body to check access rights when checkable early

If token/ACL is already clear from headers, authenticate/authorize before permitting a large upload. Still, **never** trust size/content-type headers as sufficient safety proof for the payload.

### 35.5. Never trust 100 as source certification

A 100 informational response can be generated by an intermediary; authenticity and trust still derive from transport security, authentication, and business contracts. **Never use 100 to skip security checks or commit transactions.**

## 36. When shouldn't upload design depend entirely on Expect?

| Product constraint | Better or complementary architectural direction |
|---|---|
| Browser JS must control pre-upload negotiation | Upload-session creation / metadata API endpoint |
| Huge files needing resume over flaky links | Multipart/chunked application upload with offsets/checksums |
| File processing takes minutes | `202 Accepted` + job resource and dedicated status |
| Need whole file before DB writes | Staging + checksum + final commit |
| CDN/proxy lacks stable Expect support | Adjust gateway config, use upload sessions, or direct upload URLs |
| Want to reject based on actual content rather than headers | Bounded streaming, early validation, safe cancel; Expect helps only partially |
| POST cannot safely be retried | Idempotency contract / status lookup |
| Slow mobile uplink and high rejection rate | Try Expect if HTTP client and infra support it; measure bytes saved |

**Design decision:** treat Expect as **an optimization of the HTTP exchange**, not a substitute for upload API workflows, rate limiting, authorization, or transaction semantics.

## 37. Diagnostic workflow when uploads hang or get rejected

A bug report saying "upload couldn't send body" may stem from the client waiting for `100`, the server waiting for body, proxy buffering, connection resets, auth failures, or even a publisher stream bug.

```mermaid
flowchart TD
    A["Client reports slow, hung, reset, or errored upload"] --> B["Identify HTTP version and observed hop"]
    B --> C{"Does request have content and Expect?"}
    C -- "No" --> D["Inspect ordinary upload flow: CL/chunked/DATA, network, body source"]
    C -- "Yes" --> E["Were valid initial headers sent?"]
    E -- "No" --> F["Check DNS/TCP/TLS, request builder, header validation"]
    E -- "Yes" --> G{"Which response did client receive first?"}
    G -- "100 Continue" --> H["Start sending body; check bytes/stream completion"]
    G -- "Final 401/403/413/415/417..." --> I["Stop or skip body; handle final and connection"]
    G -- "Expect wait timer expired" --> J["Does client policy send body after timeout?"]
    G -- "Socket/stream error" --> K["Separate transport error from uncertain commit state"]
    H --> L{"Full body and final received?"}
    L -- "No" --> K
    L -- "Yes" --> M["Verify final HTTP status and business outcome"]
    J --> N["Check whether server/proxy received bytes, buffered, or rejected early"]
    N --> L
```

### Step 1 — Record initial request and target

Does the method have a body? Is the URL right? Are `Host`/authority, `Content-Length`, or H1 chunked valid? Is `Expect: 100-continue` actually on the wire at the **exact hop** rather than just configured in an application object?

### Step 2 — Look for informational/final responses

A common mistake is logging only final HTTP status without recording the `100` timestamp. When studying the handshake, use appropriate HTTP stack diagnostic tracing with dummy data.

### Step 3 — Inspect timestamps

Measure when headers were sent, when `100`/final arrived, when body began, when body ended, and when final completed. From total request duration alone, **you cannot tell** whether it stalled at the Expect phase or in backend processing.

### Step 4 — Inspect bytes per hop

If the client sent 10 MB while the origin saw 0, examine gateway/proxy buffering. If the origin returned `413` before the body yet the client still sent 50 MB, inspect client wait timeout, early final forwarding, and network races.

### Step 5 — Check business state independently

A lost final response does not mean a POST failed to commit. For files/orders, use idempotency keys or status lookups per contract.

### Step 6 — Finalize remediation

You may need to tune timeouts, enable early auth at the gateway, fix 1xx forwarding, adjust body buffering, switch to a streaming publisher, or move to upload sessions. **Never "fix" by disabling size/auth checks.**

## 38. Test matrix for `Expect: 100-continue`

Run scenarios on **localhost or authorized environments** with per-request-ID logging and finite timeouts. Never send malformed payloads to external services.

| ID | Scenario | Assertions to verify |
|---|---|---|
| T01 | POST with CL>0, valid Expect, server sends 100 | Body starts/continues; final response must still arrive |
| T02 | Server returns 200/201 after reading full body | Final status and business outcome separated from interim |
| T03 | Server returns 401 before 100/body | Client can skip upload; final response handled |
| T04 | Server returns 413 based on CL | When waiting properly, reduces sent bytes; does not auto-retry verbatim |
| T05 | Server returns 403 based on user permissions | Does not substitute 417 for policy error |
| T06 | Server returns 415 from Content-Type/Encoding | Body need not be sent to learn media type/coding unsupported |
| T07 | Server returns 417 for unsupported expectation | Not misinterpreted as size/auth failure |
| T08 | Server sends 100 then final 422 | Permission to send ≠ content accepted |
| T09 | Server sends neither 100 nor final in time | Client does not wait forever; explicit policy/timeouts |
| T10 | Client's expect wait expires, begins sending body | Server still processes body per proper framing |
| T11 | Client cancels while waiting for 100 | Cleans up stream/connection; records intentional cancellation |
| T12 | Client already sent partial body when server sends final | Handles race; never assumes 0 bytes uploaded |
| T13 | H1 early reject followed by keep-alive connection | Safely drains/discards or closes; no misaligned parsing |
| T14 | H1 request CL larger than actual sent bytes | Incomplete request; 100 does not validate it |
| T15 | H1 chunked request with Expect | If supported, body ends with valid last chunk |
| T16 | H1 request sending both CL and TE | Reject/handle malformed; never let Expect bypass |
| T17 | No request content yet Expect set | Client does not emit; server does not emit 100 |
| T18 | H2 request HEADERS with Expect, gets 100 HEADERS | No H1 chunk-sizes; final response continues |
| T19 | H2 server returns final early then request stream canceled | Handles cancellation/flow control validly |
| T20 | H3 informational response and final response | H3 HEADERS/QUIC stream; no chunked |
| T21 | Gateway forwards/synthesizes 100, origin hasn't seen request | Records exact hop emitting informational |
| T22 | Proxy buffers entire body before origin | Measures bytes per hop; does not claim end-to-end savings |
| T23 | `Content-Encoding: gzip` and decoded size exceeds limit | Early CL check does not replace decoded limit |
| T24 | POST commits yet final response resets | Status lookup/idempotency; no duplicates created |
| T25 | Browser Fetch tries to set Expect | Does not expect JavaScript to control forbidden header |
| T26 | CORS preflight OPTIONS occurs | Does not confuse CORS with interim 100 of POST |
| T27 | Curl with `--expect100-timeout` | Separates 100 wait time from overall timeout |
| T28 | Body publisher cannot replay on retry | No blind replay; verifies source/scope/idempotency |
| T29 | Gateway sends 504 on upstream timeout | Called 504 only if gateway actually emitted that HTTP response |
| T30 | Client sees network error without status | Never invents 400/500/504 without an HTTP response |
| T31 | `202 Accepted` after upload | Job still running; not confused with 100 |
| T32 | Request has CL=0 and Expect | No body to continue; handles policy properly |

### Assertions beyond `status == 200`

1. For T01, verify **interim `100` followed by final**, without stopping at the informational status.
2. For T03/T04, compare **bytes sent before final** on the exact measured hop rather than inferring from client libraries.
3. For T08, final 422 fails the operation despite `100`.
4. For T09/T10, finite timeouts prevent deadlocks.
5. For T13, broken connections / unread bodies are not reused as clean.
6. For T24, no duplicate business objects appear after retry.
7. For T26, count OPTIONS preflight only when actually sent by the browser; never call 100 an OPTIONS request.

## 39. Common misconceptions

| Mistaken statement | Why it is wrong | Correct understanding |
|---|---|---|
| "100 Continue is final HTTP success." | It is `1xx` informational | Must wait for final response |
| "100 means the file is valid." | Body hasn't been received/validated fully yet | Validate body and business logic afterward |
| "Client sends a second request after 100." | Still the same HTTP exchange | Only continues the request body |
| "With Expect, server must send 100." | Can send final early | Prefer final once rejection is known |
| "Client must wait for 100 forever." | Risks deadlock | Use bounded wait window / deadline |
| "Not receiving 100 means server definitely rejected." | Client may time out and send body | Distinguish 100, final, and silence |
| "Expect guarantees 0 bytes sent when rejected." | Races, buffering, and hop differences exist | Only an opportunity to save bytes |
| "H1 chunked and Expect are the same." | Chunked is framing; Expect is a coordination phase | Two independent mechanisms |
| "Content-Length can be ignored after 100." | CL still dictates H1 body length | Missing bytes remain incomplete |
| "Sending both CL/TE is safe with Expect." | Conflicting framing stays dangerous | Follow standard HTTP parsers |
| "100 means user is authorized." | 100 is not auth certification | Server must enforce valid permissions |
| "401/413 must wait until after the body." | Many decisions depend on headers | Can emit final early |
| "Every early rejection is 417." | Each status has distinct semantics | Pick 401/403/413/415/417 per cause |
| "417 means payload too large." | 417 is expectation failure | Too large uses 413 where applicable |
| "100 and 103 Early Hints are identical." | 103 mainly gives metadata hints | Never substitute 103 for 100 |
| "100 Continue is CORS preflight." | CORS uses a separate OPTIONS request | Never conflate the two |
| "TCP ACK confirms server received business body." | ACK only confirms TCP-layer bytes | HTTP/DB status is independent |
| "Browser JS can set `Expect` directly via fetch." | Expect is a forbidden request header | Use session/metadata APIs when needed |
| "H2/H3 must send H1 chunk-size 0." | They have their own DATA/stream framing | Never copy H1 chunked |
| "Proxies merely forward 100 and cannot interfere." | Intermediaries have their own policies/behavior | Inspect each hop |
| "Server early reject can reuse H1 socket immediately." | Unread body causes desynchronization | Drain/discard or close safely |
| "If POST response is lost, server didn't commit." | May commit before response failed | Idempotency/status lookup |
| "Expect natively supports resumable uploads." | It defines no offsets/parts | Use dedicated upload session/Range protocol |
| "Small CL means decoded gzip body is safe." | Compression ratio can be huge | Bound both encoded and decoded bytes |
| "Using Expect always speeds things up." | Can add an RTT/wait | Benchmark for traffic and topology |
| "Final 201 means background job must be done." | 201/202/contracts differ | Check job/business state |

## 40. Self-check exercises and suggested answers

### Exercise 1 — basic role

A client sends `Expect: 100-continue`. What does the client hope to receive before sending the body?

**Answer:** A chance to receive `100 Continue` to start sending the body, or an early-rejection final response. Expect does not replace framing, auth, or the final HTTP response.

### Exercise 2 — does `100` mean the upload succeeded?

Server sends `HTTP/1.1 100 Continue` and the client sends the file. Can the file immediately be recorded as permanently saved?

**Answer:** No. Still must read the full body, validate content, run business logic, and obtain the final response/commit signal per contract.

### Exercise 3 — 50 MB body, bad token

The authentication token is invalid and the server knows this from headers. Should it return `401` immediately or wait for all 50 MB?

**Answer:** Can return early final `401 Unauthorized` with an appropriate challenge rather than waiting for the entire body just to discover a bad token.

### Exercise 4 — large declared Content-Length

Request has `Content-Length: 50000000`, quota is only 20 MB. From headers alone, which status can the server return?

**Answer:** `413 Content Too Large` if policy rejects over-limit content.

### Exercise 5 — must the server emit 100?

The server already knows the request is unauthorized and is about to return `403`. Must it emit `100` first?

**Answer:** No. Can send the **final response immediately** once grounds for rejection are known.

### Exercise 6 — no response

The client waits for `100`, yet the server sends nothing. May it wait indefinitely?

**Answer:** No. Use an expect-wait timeout/deadline; the client can send the body after the wait window per policy or cancel.

### Exercise 7 — `417`

The server does not support the expectation token sent by the client. Which status may be appropriate?

**Answer:** `417 Expectation Failed`. Do not use it in place of normal auth or size errors.

### Exercise 8 — `100` then `422`

The server sends `100`, receives full JSON bytes, yet the JSON fails business rules and returns `422`. Is there a contradiction?

**Answer:** No. `100` only told the client it could send the body; final `422` expresses the content failure per contract.

### Exercise 9 — distinguishing 100 and 103

Does `103 Early Hints` replace `100 Continue` to tell the client to send the request body?

**Answer:** No. `103` carries hint semantics, whereas `100` concerns proceeding with sending request content.

### Exercise 10 — does 100 have a JSON body?

Can a `100 Continue` count as a final successful JSON response?

**Answer:** No. 1xx has no ordinary response body and never replaces the final response.

### Exercise 11 — 12 bytes

How many UTF-8 bytes does the payload `hello world!` have?

**Answer:** **12 bytes** since all characters are ASCII. The Java/curl demo uses this number to observe CL.

### Exercise 12 — Content-Length after 100

Client declares `Content-Length: 1200000`, server sends `100`, yet client sends only 500,000 bytes before closing. Is the upload complete?

**Answer:** No. Body is incomplete per framing, missing **700,000 bytes**.

### Exercise 13 — chunked

An H1 request has `Transfer-Encoding: chunked` and `Expect: 100-continue`. After 100, how does the body end?

**Answer:** Valid zero-sized last chunk and trailer section end; never substitute arbitrary connection close.

### Exercise 14 — H2

HTTP/2 sends Expect and receives `:status: 100`. Must a new request be opened or an H1 chunk-size line be sent?

**Answer:** No. Send request DATA on the current stream followed by the final response; H2 does not use H1 chunked.

### Exercise 15 — H3

Does HTTP/3 use `Transfer-Encoding: chunked` to upload after 100?

**Answer:** No. HTTP/3 uses DATA frames / QUIC stream framing.

### Exercise 16 — Expect and Accept

Does `Accept-Encoding: gzip` mean the client will send a gzipped request body?

**Answer:** No. That header describes the **response coding** the client accepts. Sending gzip requires actual content coding and `Content-Encoding: gzip`.

### Exercise 17 — gzip bomb

A gzip request's CL is only 50 KB yet decompresses to 500 MB. Is an early CL check before `100` enough protection?

**Answer:** No. Actual encoded/decoded limits, CPU/memory/time, and schema validation when reading the body are required.

### Exercise 18 — CORS

A browser sends an OPTIONS preflight before POST. Is that the same mechanism as `100 Continue`?

**Answer:** No. CORS preflight is a separate HTTP request created by the browser, whereas `100` is an interim response within the body-carrying POST exchange.

### Exercise 19 — browser

Can page JavaScript use `fetch(..., {headers:{Expect:"100-continue"}})` to force the HTTP stack to wait for 100 as desired?

**Answer:** Cannot rely on that: `Expect` is among browser Fetch's forbidden request header names.

### Exercise 20 — server early reject and keep-alive

A server returns `413` before reading the request body and immediately reuses the H1 socket for the next request. What is the risk?

**Answer:** Unread body bytes may be misread as a new request; must drain/discard safely or close the connection.

### Exercise 21 — why did the client still send the body despite server rejection?

The client waited for 100, timed out, and began sending the body while final 401 was in transit. Is that definitely a server bug?

**Answer:** Cannot conclude immediately. Races/buffering/timeouts occur; inspect byte ordering and behavior at each hop.

### Exercise 22 — socket error after POST

The server committed an order, yet final `201` reset. The client sees an IOException. Should it re-POST with a new idempotency key?

**Answer:** No. Perform status lookup or retry with the **same server-supported key per contract**, avoiding duplicates.

### Exercise 23 — meaning of `202`

An API finishes receiving a file and returns `202 Accepted` with a job URL. Does that share the same meaning as `100`?

**Answer:** No. `202` is the final response of the ingestion operation while the job may continue running; `100` is solely an interim signal before the body.

### Exercise 24 — proxy buffering

Client sees 100 and uploads all 100 MB to the CDN while origin has received nothing because the CDN buffered. Can Expect claim 100 MB saved from client to CDN?

**Answer:** No. Measure bytes on the specific hop; the mechanism may save bytes on another hop, not this one.

### Exercise 25 — curl timeout

Does `curl --expect100-timeout 2` mean the entire HTTP request can run for at most 2 seconds?

**Answer:** No. It is the wait limit for the Expect phase; overall transfer deadlines are configured separately.

### Exercise 26 — no-body

Should a contentless GET request automatically send `Expect: 100-continue`?

**Answer:** No. There is no content to delay; clients must not emit that expectation, and servers must not send 100 without request content.

### Exercise 27 — mixed CL/TE

An H1 request has both `Content-Length` and `Transfer-Encoding: chunked`, plus Expect. Does having Expect make the request valid?

**Answer:** No. Senders must not create conflicting framing; Expect never fixes ambiguity.

### Exercise 28 — looking only at final status

Java `HttpClient.send(...ofString())` returns `201`; the application never saw `100`. Can we conclude the server never sent an informational response?

**Answer:** No. The HTTP client may have handled the informational response internally.

### Exercise 29 — network optimization

A 50,000,000-byte body over an ideal 5 Mbps uplink takes how many seconds to send **content alone**, ignoring overhead?

**Answer:** `50,000,000 × 8 / 5,000,000 = 80` seconds. This is solely an ideal model.

### Exercise 30 — why can a POST request body still be rejected after 100?

Name at least four causes.

**Suggested answer:** Body missing bytes per framing, invalid JSON/schema, invalid file signature, decoded gzip exceeding limits, wrong checksum, changed quota, or storage/database failing to commit.

## 41. Checklist for designing, implementing, and handling `Expect: 100-continue`

1. **Real body:** Does the request have content large enough for Expect to help?
2. **Client API:** Does the library officially support `expectContinue(true)` or equivalent instead of writing arbitrary raw headers/bodies?
3. **Initial headers:** Is `Expect: 100-continue` actually present on the hop being tested?
4. **H1 framing:** Uses valid CL or chunked without sending both CL and TE?
5. **Content coding:** Does `Content-Encoding` describe actual request bytes, and does the server support it?
6. **Early auth:** Does the server authenticate and check permissions before reading large bodies whenever possible?
7. **Early size policy:** Can declared CL exceeding quota reject with 413 from headers?
8. **Unknown size:** Without CL, does the server still bound actual bytes while streaming?
9. **`100 Continue`:** Sent when appropriate, **never** treated as final success?
10. **Early final:** When rejecting for cause, returns 401/403/413/415/417 per semantics instead of sending 100 and delaying needlessly?
11. **No content:** Neither emits nor replies with 100-continue on bodyless requests?
12. **Client wait:** Finite timeout dedicated to the Expect phase, preventing deadlocks?
13. **Overall deadline:** Total upload/response timeout appropriate for network and SLA?
14. **Body publisher:** Can the data source stream without buffering all of RAM and clean up properly?
15. **Partial upload:** When client/server cancels mid-body, does the parser mark incomplete properly?
16. **After-100 validation:** Does the server still check decoded bytes, file/JSON schemas, checksums, and business rules?
17. **H1 keep-alive:** Does early final safely drain/discard unread request body or close the connection?
18. **H2/H3:** Uses HEADERS/DATA and stream cancellation properly without copying H1 chunked to H2/H3?
19. **Gateway source:** Do you know whether 100/final came from edge, gateway, or origin?
20. **Proxy buffering:** Measured actual bytes client→edge and edge→origin?
21. **Status visibility:** Does the client separate informational 100, final responses, and network errors?
22. **Final error after 100:** Handles 422/500/timeouts once the body has been sent?
23. **Idempotency:** POST/PUT retries match method and contract without creating duplicates when final is lost?
24. **Resume:** If uploads need resume, is there a dedicated upload session/offset/checksum rather than relying on Expect?
25. **Browser:** Avoids setting `Expect` manually via Fetch and considers pre-upload metadata APIs?
26. **CORS:** Avoids confusing OPTIONS preflight with 100 in the main exchange?
27. **Security:** Enforces header size, connection quotas, body size, decompression limits, and timeouts even with Expect?
28. **Metrics:** Measures time-to-100, time-to-final, and upload bytes sent/received per hop?
29. **Log hygiene:** Never prints tokens, cookies, or private files in curl traces/logs?
30. **Tests:** Tested 100→201, pre-body final 401/413, 100→422, 417, expect timeout, cancel, and retry?
31. **Operational fallback:** If an intermediary handles 1xx unstably, does the client have a safe timeout/fallback?
32. **Business outcome:** Publishes upload success only after final outcome and contract checks, never from 100 alone?

**Key takeaway:** `Expect: 100-continue` is a mechanism for a client to **send request headers first**, getting a chance to receive **`100 Continue`** or an **early-rejection final response** before transmitting a large body. `100` is solely an informational response; the server must still read the full body, verify framing, content coding, limits, and business logic before returning the final outcome. Clients need a **bounded wait**, handle servers/proxies that do not emit `100`, never assume 0 upload bytes on rejection, and never blindly retry side-effecting POSTs. HTTP/1.1 uses CL/chunked framing, HTTP/2–3 use DATA/stream framing, while browser Fetch/CORS follow their own mechanisms. Use Expect as a **measured optimization**, paired with authorization, staging, idempotency, cancellation, and appropriate fallbacks.
