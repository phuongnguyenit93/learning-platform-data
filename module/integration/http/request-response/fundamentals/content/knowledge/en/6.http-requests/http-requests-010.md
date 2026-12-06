# Large Request Payloads and the Expect: 100-continue Idea

Suppose a client is about to upload a 100 MiB video. If the server can tell from the **request headers** alone that the file exceeds a 20 MiB limit, having the client transmit all 100 MiB before receiving an error wastes bandwidth, time, and resources. HTTP offers a mechanism for this scenario: **`Expect: 100-continue`**. The client can send the request headers first, wait for an interim response from the server, and only then proceed with transmitting the large content.

One point to grasp upfront: **`100 Continue` does not mean the request succeeded, the upload will be accepted, or the data has been saved**. It is strictly an **informational (1xx) response** indicating the server is ready for the client to continue sending content. After receiving and processing the content, the server still must send a **final response** such as `201 Created`, `204 No Content`, `400 Bad Request`, `413 Content Too Large`, or `422 Unprocessable Content`.

This lesson belongs to the **HTTP Requests** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module aims to explain the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; this lesson uses large uploads to connect those concepts with **framing**, **proxies**, **caching**, **redirects**, **content negotiation**, and **transport errors**.

After studying this lesson, you will be able to:

- Explain why a client may want to defer sending content for a large request.
- Read the sequence **request headers → `100 Continue` → request body → final response** accurately.
- Distinguish **early server rejection**, **server readiness to read body**, and **successful server processing**.
- Understand the limitations of `Expect: 100-continue` regarding timeouts, HTTP/1.1, HTTP/2, HTTP/3, and intermediaries.
- Apply it safely with `curl`, Java `HttpClient`, and Spring Boot in systems handling large uploads.

## 1. Without `Expect`: why is it easy to transmit data uselessly?

A binary file upload request might look like:

```http
POST /v1/uploads HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Content-Type: application/octet-stream
Content-Length: 104857600

[100 MiB of actual binary data]
```

`104857600` bytes = 100 × 1024 × 1024 bytes = **100 MiB**. The bracketed line describes the content and is not an actual 100 MiB body. In HTTP/1.1, headers and body are separated by a blank CRLF line; in real transmission, `Content-Length` must match the exact content bytes on the wire.

Suppose the endpoint allows at most **20 MiB**. If the client immediately starts pushing all the data, the server may detect and reject it very quickly, yet:

- The client may already have pushed many bytes onto the network or into proxy buffers.
- A proxy may have already received or buffered the entire body before forwarding to the origin.
- Server or client may have to tear down or close a mid-stream connection.
- Over slow links, the wasted data increases error response latency.

The fix is not “just add `Content-Length`”: that field tells the receiver the size **when present and framing-valid**, yet **does not control when the client starts sending content**. `Expect: 100-continue` gives the server an opportunity to make an early decision based on **headers**.

## 2. What does `Expect: 100-continue` express?

`Expect` is a **request field** under HTTP Semantics (RFC 9110). The standardized expectation value in modern HTTP is **`100-continue`**.

```http
POST /v1/uploads HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 104857600
Expect: 100-continue

```

The snippet above is the **request header section**, ending at the blank line. The client's intent is:

1. Send **method, target URI, and request header fields**.
2. **Hold off sending the body**; wait to see whether the server returns `100 Continue`, a final response, or a wait timeout elapses.
3. If `100 Continue` arrives, start/continue transmitting the body.
4. If a final rejection response arrives before sending the body, usually skip sending the body.
5. Once the body is processed, read the final response to learn the actual outcome.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Origin server
    C->>S: POST /uploads + headers + Expect: 100-continue
    Note over C: Pause briefly before sending large body
    S-->>C: HTTP/1.1 100 Continue
    C->>S: Transmit request body
    Note over S: Parse, validate, and process content
    S-->>C: HTTP/1.1 201 Created
```

### 2.1. `100 Continue` is an interim response

An HTTP/1.1 exchange displayed as separate messages:

**Client sends request headers first:**

```http
POST /v1/uploads HTTP/1.1
Host: api.example.test
Expect: 100-continue
Content-Type: application/octet-stream
Content-Length: 104857600

```

**Server emits interim response:**

```http
HTTP/1.1 100 Continue

```

**Client proceeds to send content:**

```text
[104857600 binary bytes transmitted after header section]
```

**Server emits final response after processing:**

```http
HTTP/1.1 201 Created
Location: /v1/uploads/u-42
Content-Length: 0

```

`100` **does not terminate** this HTTP exchange and **has no response content**. A request can receive **one or more 1xx responses prior to the final response**, depending on protocol-supported scenarios. Clients must never treat `100` as the final outcome of an upload.

### 2.2. When the server rejects straight from headers

Suppose the server enforces a 20 MiB body limit and sees `Content-Length: 104857600`. The server can return a final response **instead of** `100`:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server / Gateway
    C->>S: POST headers, Content-Length: 104857600, Expect
    Note over S: Request content limit = 20 MiB
    S-->>C: HTTP/1.1 413 Content Too Large
    Note over C: No need to actively send the 100 MiB body
```

Example final response:

```http
HTTP/1.1 413 Content Too Large
Content-Length: 0
Connection: close

```

`Connection: close` here illustrates an HTTP/1.1 server deliberately closing the connection; **not every `413` response is required to include this header**, and stream management differs in HTTP/2/3. If the client has not sent the body yet, substantial bytes are saved. If the client already started sending due to a timeout, or a proxy already buffered the body upfront, the savings drop significantly.

### 2.3. Not every early final response is `413`

A server may decide **not to proceed** due to any condition known before receiving the body:

| Condition checkable from headers/context | Potentially suitable final status | Notes |
|---|---|---|
| Declared size exceeds limit | `413 Content Too Large` | Must still enforce actual received bytes if the client continues sending. |
| Missing or invalid credentials | `401 Unauthorized` | With an appropriate `WWW-Authenticate` authentication challenge. |
| Authenticated yet lacking permission | `403 Forbidden` | Some permissions can be decided without reading the whole body. |
| Endpoint rejects media type | `415 Unsupported Media Type` | Based on `Content-Type` and endpoint policy. |
| Method disallowed on target | `405 Method Not Allowed` | Response must include `Allow`. |
| Cannot satisfy request expectation | `417 Expectation Failed` | Does not mean “body too large.” |
| Request-target does not exist | `404 Not Found` | Depends on routing and security policy. |

These are **possibilities**, not a guarantee every server validates every condition before the body. An authentication gateway may evaluate tokens upfront, whereas business logic may need to read the body before deciding.

## 3. The biggest boundary: `100` is not “guaranteed upload approval”

In real systems, several checks **can only execute after content has been received**:

- Does the byte stream actually match a valid PDF, image, or JSON as declared?
- Does the payload exceed limits **after decompression**?
- Does multipart have valid boundaries, part counts, and allowed file types?
- Does SHA-256/checksum match the actually received data?
- Does a video have a valid codec, or pass virus/content scanning?
- Is storage quota still sufficient after other concurrent uploads completed?
- Does business data satisfy the schema and domain rules?

```mermaid
flowchart TD
    A[Receive request headers with Expect] --> B{Can reject early?}
    B -- Yes --> C[Return final response: 401, 413, 415...]
    B -- No --> D[Return 100 Continue or handle per protocol]
    D --> E[Receive/stream content under limits]
    E --> F{Is content valid and processable?}
    F -- No --> G[Return final 400, 413, 422, 409...]
    F -- Yes --> H[Complete operation]
    H --> I[Return final 200, 201, 204...]
```

Even when a server emits `100` after checking `Authorization`, that **does not guarantee** the token remains authorized at transaction time, the resource exists, or the content is valid. Security and business layers must still verify semantics at execution time.

**Conclusion:** `Expect: 100-continue` helps reduce **useless content transmission in certain cases**, rather than replacing body limits, parsers, transactions, security, or error handling.

## 4. Timeouts: clients must not wait indefinitely for `100`

What happens if an older server, gateway, or intermediary **does not emit `100 Continue`**? If the client keeps waiting while the server also waits for the body, both sides can stall.

RFC 9110 notes that a client **should not wait indefinitely** just to receive `100`. The client may begin sending the body after an implementation-defined waiting period if no response has arrived. That interval **has no mandatory universal value** across all libraries.

### 4.1. Three outcomes the client must handle

| Outcome while client waits | Appropriate behavior |
|---|---|
| Receives `100 Continue` | Proceed to transmit request content. |
| Receives final response such as `401`/`413`/`417` | Handle final response; if body was not sent, skip sending content for the rejected request. |
| Receives no response within wait interval | Client may start sending content per policy to avoid hanging forever; must still read final response afterward. |

Example sequence when `100` does not arrive in time:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Headers + Expect: 100-continue
    Note over C: Wait for library-defined timeout
    Note over C: Neither 100 nor final response received
    C->>S: Start sending body after timeout
    S-->>C: Final response after receiving/evaluating request
```

**No single timeout applies to every client**. Libraries may have separate knobs for 100-continue wait, connect timeout, read timeout, and total request timeout. Never confuse “100-continue wait timeout” with “server received full content” or “business timeout.”

### 4.2. Race when a response arrives late

A scenario requiring careful handling:

1. Client sends headers and waits for `100`.
2. Wait timer expires; client starts sending body.
3. Simultaneously, the server decides to reject and sends final `413`.
4. Part of the body may still be in flight on the network or sitting in buffers.

Therefore, **adding `Expect` does not guarantee saving 100% of content**. When receiving a final response mid-send, HTTP clients and servers must stop sending, close, or reuse the connection strictly per protocol rules. Never write raw clients that blindly reuse an HTTP/1.1 connection with unread or partially sent content bytes still on the wire: that risks corrupting message boundaries for subsequent requests.

## 5. HTTP/1.1 details: headers, body, and framing

### 5.1. Byte sequence on the connection

In HTTP/1.1, a request has a head consisting of the **request-line**, **header field lines**, and a blank line, followed by **message content** if present. `Expect: 100-continue` sits in the header section.

```text
POST /v1/uploads HTTP/1.1\r\n
Host: api.example.test\r\n
Content-Length: 104857600\r\n
Expect: 100-continue\r\n
\r\n
        [client pauses here]

HTTP/1.1 100 Continue\r\n
\r\n
        [then client sends 104857600 bytes of content]
```

This is a **symbolic representation**: `\r\n` stands for CRLF bytes, and bracketed comments are not wire data. If the server returns a final response before the body is sent, the client can avoid transmitting the unsent payload.

### 5.2. `Content-Length` must count bytes and match framing

`Content-Length` is the message's **content byte count** when that field is used. Do not count Unicode characters or decompressed sizes. For example, 100 MiB = 104,857,600 bytes, not 100,000,000 bytes.

A client-declared `Content-Length` **must never be relied upon alone** for security: the server must enforce **actual received bytes**. If request content travels via `Transfer-Encoding: chunked` in HTTP/1.1, total content bytes may only be known after reading chunks.

**Never send both `Content-Length` and `Transfer-Encoding` in the same HTTP/1.1 request.** Differences in how proxies and backends parse framing can trigger failures and request smuggling. `Expect` neither fixes nor bypasses these framing rules.

### 5.3. Can `Expect` still be used when body length is unknown?

Semantically, `Expect: 100-continue` is about **waiting before sending content**, not requiring the body to have `Content-Length`. A client can use valid HTTP/1.1 streaming/framing such as chunked when appropriate. However, the server **cannot reject early based on an undeclared total length**, so `Expect`'s benefit in that case comes mainly from authorization, route, or media-type checks.

If an API requires knowing size upfront, it can return `411 Length Required` under appropriate conditions, though **not every streaming request without Content-Length violates HTTP**. For streaming uploads, counting actual received bytes and enforcing resource quotas becomes even more critical.

### 5.4. Do not send `Expect` when there is no content to send

`Expect: 100-continue` is designed for **requests that have content to send**. There is no reason for a client to send that expectation on a normal GET without a request body; RFC 9110 requires clients **not to generate this expectation when the request has no content to send**. Furthermore, content in a GET request has no generally defined HTTP semantics, so `Expect` is not a trick to turn a GET body into a compatible API contract.

## 6. HTTP/2 and HTTP/3: the idea remains, packaging changes

`Expect` is tied to **HTTP semantics**. Where supported by implementations, the idea of waiting for an interim `100` before transmitting content is not conceptually limited to HTTP/1.1. Yet **on-the-wire framing** differs:

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Method/target | Request-line + `Host` | Pseudo-headers `:method`, `:scheme`, `:authority`, `:path` | Pseudo-headers similar to HTTP/2 |
| `Expect` field | Header line `Expect: 100-continue` | Header field in HEADERS block | Header field in HEADERS frame |
| Interim `100` response | Status line `HTTP/1.1 100 Continue` | A header block containing `:status: 100` | A HEADERS frame containing `:status: 100` |
| Request body | `Content-Length` or HTTP/1.1 framing like chunked | DATA frames on stream | DATA frames on QUIC request stream |
| Flow control | HTTP/1.1 connection and unread content handling | Stream/connection flow control | QUIC stream/connection flow control |

An HTTP/2 exchange can be interpreted logically as:

```text
CLIENT HEADERS:
  :method: POST
  :scheme: https
  :authority: api.example.test
  :path: /v1/uploads
  expect: 100-continue
  content-type: application/octet-stream

SERVER HEADERS (informational):
  :status: 100

CLIENT DATA:
  [binary content]

SERVER HEADERS (final):
  :status: 201
  location: /v1/uploads/u-42
```

This **is not a raw byte dump**. HTTP/2 uses HPACK and framing; HTTP/3 uses QPACK and QUIC streams. Never send HTTP/1.1's `Transfer-Encoding: chunked` in HTTP/2/3. `Content-Length` may appear when appropriate, and must match the actual content.

**Compatibility note:** client libraries, CDNs, or gateways may not expose the same 100-continue wait control across all HTTP versions. Verify **actual behavior of your libraries and infrastructure** rather than assuming that because HTTP/2 allows 1xx, every API client supports waiting mode identically.

## 7. Roles of CDNs, forward proxies, reverse proxies, and gateways

A large upload request often does not go straight to the origin:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as CDN / reverse proxy
    participant S as Origin API
    C->>P: Headers + Expect: 100-continue
    Note over P: Check quota, URI, auth if configured
    P->>S: Forward headers or handle per policy
    S-->>P: 100 Continue or final response
    P-->>C: Forward 100 / final or respond directly per policy
    C->>P: Body (if continuing to send)
    P->>S: Stream/buffer body per configuration
    S-->>P: Final response once processed
    P-->>C: Final response
```

This diagram illustrates **one deployment possibility**, not a mandatory flow for every proxy. Depending on proxy type and configuration:

- A proxy can **reject early** with `413` if its own body limit is lower than the origin's.
- A proxy can **emit `100 Continue` itself** to the client per its own protocol rules before the origin finishes checking.
- A proxy can **buffer the entire body** before forwarding upstream, reducing bandwidth savings from proxy to origin.
- A proxy can relay 1xx messages across hops, or have product/version-specific behavior that must be verified.
- A gateway can translate between HTTP/3, HTTP/2, and HTTP/1.1; each hop has its own header/body limits.

**Never infer that seeing `100` means the origin accepted the content.** The interim response may have come from an intermediary; the source of the final response is what confirms whether the upload succeeded.

### 7.1. The smallest limit along the path is the effective boundary

Hypothetical policy example:

| Component | Illustrative limit |
|---|---|
| Client app | Do not upload over 50 MiB |
| CDN/WAF | Max body 25 MiB |
| Ingress | Max body 20 MiB |
| Spring Boot backend | Max body 40 MiB per application control |
| Storage | Up to 100 MiB per object |

If the client tries to send 30 MiB, it may be rejected right at the CDN or ingress even though the backend allows 40 MiB and storage allows 100 MiB. `Expect` only saves traffic when the limiting component emits a final response **before the client transmits significant body data**. These numbers **are not defaults** for any product.

### 7.2. Pinpointing the true source of the response

When you see `100 Continue` followed eventually by `413 Content Too Large`, check:

1. Was `100` emitted by a client-facing proxy or by the origin?
2. Did `413` come from the CDN, ingress, servlet container, application, or storage backend?
3. Did the proxy buffer the entire body before forwarding?
4. How many bytes did the client transmit before receiving the final response?
5. Does the response include a correlation ID to trace across hops?

You cannot answer accurately just by reading a single status code in isolation.

## 8. Common status codes and how to interpret them

| Status | When might it be received? | What the client must understand |
|---|---|---|
| **`100 Continue`** | Server/intermediary allows continuing content transmission | **Interim**, request is not yet finished. |
| **`101 Switching Protocols`** | Protocol upgrade case in HTTP/1.1 | Not a signal to send an `Expect` body. |
| **`103 Early Hints`** | Server sends early hints, e.g., preloading related resources | Does not mean upload succeeded or to send body like `100`. |
| **`200 OK`** | Endpoint processed successfully and returns result | Final response; interpret per method/contract. |
| **`201 Created`** | Resource created successfully | May include `Location` pointing to the new resource. |
| **`204 No Content`** | Processed successfully with no response content | Final response. |
| **`400 Bad Request`** | Request/JSON/framing syntax invalid | Inspect request structure and data. |
| **`401 Unauthorized`** | Missing valid credentials | Check `WWW-Authenticate` and handle login/token. |
| **`403 Forbidden`** | Rejected by authorization policy | Cannot fix by changing `Expect`. |
| **`408 Request Timeout`** | Server did not receive full request within allowed time | Distinct from client's own wait timeout for 100. |
| **`409 Conflict`** | Conflict with current state | Check state; avoid unconditional retries. |
| **`413 Content Too Large`** | Request content exceeds limit | Shrink content or change upload mechanism. |
| **`415 Unsupported Media Type`** | Unsupported Content-Type/Content-Encoding | Fix submitted media type/coding. |
| **`417 Expectation Failed`** | Server/intermediary cannot meet request expectation | Does not mean body too large; inspect `Expect` policy. |
| **`422 Unprocessable Content`** | Content type/syntax understood, yet instructions unprocessable | Fix data/business rules. |
| **`429 Too Many Requests`** | Rate limit exceeded | Back off rate; honor `Retry-After` if present. |
| **`503 Service Unavailable`** | Service temporarily unavailable | Retry with backoff and consider idempotency. |

### 8.1. `417 Expectation Failed` does not mean “body rejected for size”

A server may return:

```http
HTTP/1.1 417 Expectation Failed
Content-Length: 0

```

`417` reflects **an expectation that cannot be met**, not an “upload too large” substitute for `413`. Upon receiving `417` for `100-continue`, the client can consider **resending the request without `Expect`** per HTTP guidance, provided it:

- Determines what effect (if any) the prior request produced before retrying.
- Ensures the body is replayable and the retry fits the method.
- Does not retry infinitely or resend sensitive content to a different destination.
- Follows the API's policies and documentation.

**Do not assume every `417` can be fixed simply by dropping `Expect`**; sometimes gateways/servers have specific policies that still require investigation.

### 8.2. `413` can arrive before or after `100`

Both sequences are conceptually valid:

```text
Headers → 413                       (early rejection)
Headers → 100 → Body → 413          (read/parsed then detected limit breach)
```

If declared `Content-Length` already exceeds the threshold, the server **can reject early**. Yet if the client declared fewer bytes than reality, used streaming, sent compressed payloads, or sent multi-part bodies, the limit breach may only be discovered **after processing more content**.

`Expect` never exempts a client from real `Content-Length` checks or limits on **post-decompression size**, part count, JSON depth, and storage quota.

## 9. When should `Expect: 100-continue` be enabled?

Not every request is worth an extra round-trip wait before sending the body. The decision depends on **size, network latency, likelihood of early rejection, and intermediary behavior**.

| Scenario | Worth considering? | Reason |
|---|---|---|
| Large video/file upload where server checks quota before body | **Yes** | Saves wasted data when likely to be rejected upfront. |
| Upload with Bearer token that might fail `401` before body | **Maybe** | Avoids sending a huge file when the token is already rejected; does not replace auth. |
| Sending a few hundred bytes of JSON | **Usually unnecessary** | Cost of waiting for a response may outweigh the tiny traffic saved. |
| Request traverses a proxy that buffers whole body and always proceeds | **Benefit may be small** | Measure end-to-end behavior. |
| Streaming PUT or POST with unknown body length | **Maybe** | Saves traffic on header-based rejections; must still check actual byte counts. |
| GET with no request body | **No** | No content to continue sending. |
| Browser JavaScript trying to set `Expect` manually | **Not a standard control API** | `Expect` is a Fetch forbidden request-header name; browsers manage transport. |

### 9.1. Latency trade-offs

If a server **does not emit `100` early**, the client waits out its timeout before sending the body. For small payloads, that extra delay can slow requests noticeably. For large uploads at risk of early rejection, the bandwidth savings can be worthwhile.

Never hardcode a single RTT or timeout figure across all products; browsers, `curl`, Java HTTP clients, proxies, and networks all vary. Measure **time to first byte**, **body upload duration**, **bytes transmitted on rejection**, and **100-response rate** in an authorized test environment.

### 9.2. Not a mid-file resume mechanism

`Expect: 100-continue` **does not** provide:

- Resuming an upload after a dropped connection.
- Chunk-by-chunk file transfer for application-side reassembly.
- Server storage reservation guarantees.
- Business locks against duplicate uploads.
- Checksum, hash, or virus scanning.

For massive file uploads needing resilience, consider **application-level chunked/resumable upload protocols** or object storage multipart uploads, which require session/upload IDs, offsets or part numbers, checksums, and temporary cleanup policies. **Resumable upload** and **HTTP/1.1's `Transfer-Encoding: chunked`** are two completely different concepts.

## 10. `curl`: crafting and observing requests with `Expect`

Practice against an API you control at `http://localhost:8080`. Commands use a hypothetical local file `./payload.bin` prepared by the learner, never project files or real tokens. If the endpoint does not exist, status may be `404`; if the server does not implement uploads, do not blame `Expect`.

### 10.1. Sending a file and requesting a wait for `100`

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/octet-stream' \
  -H 'Expect: 100-continue' \
  --expect100-timeout 2 \
  --data-binary @./payload.bin \
  'http://localhost:8080/v1/uploads'
```

Meaning:

- `--http1.1`: uses HTTP/1.1 so status lines and headers are easy to observe.
- `-H 'Expect: 100-continue'`: requests waiting before sending content.
- `--expect100-timeout 2`: sets max wait time to roughly **2 seconds** per `curl`'s implementation before sending data if no 100/final response arrives.
- `--data-binary @./payload.bin`: sends **file bytes** without form URL-encoding transformations. Without an explicit method, `curl` typically chooses POST for `--data-binary`.
- `-v`: shows trace to inspect interim and final responses; `-i` prints response headers in output.

A trace might contain lines like (depending on `curl` version, backend, and proxies):

```text
> POST /v1/uploads HTTP/1.1
> Host: localhost:8080
> Content-Type: application/octet-stream
> Expect: 100-continue
> Content-Length: ...
>
< HTTP/1.1 100 Continue
<
... request body transmitted ...
< HTTP/1.1 201 Created
< Location: /v1/uploads/u-42
```

This is an **illustrative trace**, not a guaranteed outcome. Some servers return final `413` directly; some stacks proactively emit `100`. Never include secrets in shared verbose traces.

### 10.2. Comparing against a request without `Expect`

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/octet-stream' \
  -H 'Expect:' \
  --data-binary @./payload.bin \
  'http://localhost:8080/v1/uploads'
```

In `curl`, `-H 'Expect:'` is commonly used to **suppress the Expect header** if the client adds it automatically. Compare two runs with the same file and test server, measuring actual transmitted bytes until the final response arrives. **Do not assume every curl version automatically adds Expect at the same upload threshold**; auto-header heuristics vary across versions and input methods.

### 10.3. Early rejection when body is too large

If you manage a test server with a 1 MiB limit, prepare a file **slightly over the limit**, send it with `Expect`, and observe whether the server returns `413` before the client transmits substantial content. You do not need gigabyte files to test this mechanism.

Inspect all of:

- Interim `100` status (if any).
- Final `413` or other status.
- Bytes sent by client and received by proxy/server.
- CDN/gateway logs if multiple hops exist.

**Receiving `413` alone does not prove `Expect` helped**: check how much body was transmitted prior to rejection.

### 10.4. Sending PUT with file content

```bash
curl --http1.1 -i -v \
  -X PUT \
  -H 'Expect: 100-continue' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @./payload.bin \
  'http://localhost:8080/v1/uploads/u-42'
```

This example applies **if the API designs PUT to replace the resource content** at that URI. `PUT` is defined as idempotent with respect to intended effect, yet **does not guarantee** every retry is safe in abnormal failures; still check preconditions like `If-Match`, access rights, and body replayability.

## 11. Java `HttpClient`: explicitly enabling expect-continue

Java 11+ includes `java.net.http.HttpClient`. `HttpRequest.Builder.expectContinue(true)` expresses the desire to use the `100-continue` mechanism; connection and interim message handling are managed by the HTTP client.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;

public class LargeUploadExample {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        Path file = Path.of("payload.bin"); // Existing test file

        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("http://localhost:8080/v1/uploads"))
                .header("Content-Type", "application/octet-stream")
                .expectContinue(true)
                .POST(HttpRequest.BodyPublishers.ofFile(file))
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Response body: " + response.body());
    }
}
```

**Points to note:**

1. `expectContinue(true)` requests the 100-continue mechanism; **it does not mean the program receives `100` as `HttpResponse.statusCode()`**. Standard `send` returns the **final response**.
2. `BodyPublishers.ofFile(file)` lets the client stream file content when sending. `payload.bin` must already exist; the example does not create it.
3. Never set `Content-Length` manually from character counts or force an incorrect length. The library handles framing/length per body publisher and protocol.
4. `HttpClient.Version.HTTP_1_1` in this example keeps observation close to `curl --http1.1`; switching to HTTP/2 preserves 100 semantics while framing and client/infrastructure support details differ.
5. In production requests, add proper authentication, multi-layer timeouts, byte limits, and replayable content; avoid blindly retrying resource-creating `POST` requests without duplicate protection.

### 11.1. Does using `Expect` replace server-side checks?

No. Untrusted clients can **omit Expect**, send the body immediately, declare an inaccurate `Content-Length`, or stream data. The server must protect itself **even when no Expect header is present**.

For large uploads over the Internet, prioritize HTTPS, permission checks, and user quotas; never put bearer tokens in URLs. You can combine this with an idempotency key if the API supports it, though that serves **duplicate-processing prevention** per application contract, not replacing `Expect`.

## 12. Spring Boot: distinguishing early decisions from body-reading limits

On Java servers, `100 Continue` behavior is normally handled by **the HTTP server/servlet container or reverse proxy**, not by a controller writing a `100` response and continuing to read a request inside an ordinary Java method.

A Spring Boot API can apply layered defenses:

| Layer | Responsibility |
|---|---|
| CDN/WAF/Ingress | Block oversized headers/bodies before backend spends resources; can return `413` early. |
| Web server/Servlet container | Handle HTTP framing and `Expect`/100 per container mechanics; connector/header caps. |
| Spring Security | Authentication/authorization, mindful of when body reads happen and filter chain ordering. |
| Multipart resolver | Per-file, total multipart, and part-count limits per actual configuration. |
| Controller/service | Endpoint content limits, schema, streaming, quotas, storage, and transactions. |

### 12.1. Multipart limits are part of config, not the whole picture

Illustrative configuration for Spring Boot 3:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 5MB
      max-request-size: 6MB
```

These values belong to **multipart**; they **do not automatically cap JSON bodies or `application/octet-stream`**. `Expect: 100-continue` policies and `100` emission may reside in the container/proxy; you cannot assume a controller annotation dictates exact 100 timing across every hop.

Furthermore, upstream limits may be lower: a reverse proxy capping at 2 MiB still blocks a 4 MiB upload even when Spring allows 6 MB. Verify settings and behavior on the **exact versions** of servers and proxies deployed.

### 12.2. Limiting actual received bytes via streaming

An illustrative endpoint counting up to **1 MiB** without buffering the entire body in RAM:

```java
import java.io.IOException;
import java.io.InputStream;
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
class UploadController {
    private static final long MAX_BYTES = 1024L * 1024L;

    @PostMapping(
        path = "/v1/uploads/check",
        consumes = "application/octet-stream"
    )
    Map<String, Long> check(HttpServletRequest request)
            throws IOException {
        long total = 0;
        byte[] buffer = new byte[8192];

        try (InputStream in = request.getInputStream()) {
            int n;
            while ((n = in.read(buffer)) != -1) {
                if (n > MAX_BYTES - total) {
                    throw new ResponseStatusException(
                            HttpStatus.PAYLOAD_TOO_LARGE,
                            "Request content exceeds the limit");
                }
                total += n;
            }
        }
        return Map.of("receivedBytes", total);
    }
}
```

This is a **size-measuring test endpoint** that **does not store files**. It demonstrates:

- Counting actual received bytes rather than trusting `Content-Length` alone.
- Checking before adding to prevent exceeding the cap.
- Not accumulating content into a huge `byte[]` or unbounded `ByteArrayOutputStream`.
- Returning `413` when content exceeds the cap.

**Limitations of this example:** the code does not control how many bytes the servlet container buffered **before** the controller ran; it does not handle storage, temp file cleanup, or decompression-bomb protection. For real APIs, enforce limits at the gateway/container **and** in the application; if content coding is used, limit both compressed and decompressed bytes.

The enum name `HttpStatus.PAYLOAD_TOO_LARGE` in Spring reflects the historical reason phrase for status 413; the current RFC 9110 name is **Content Too Large**. In Spring WebFlux or different servlet containers, streaming paths and `Expect` handling can differ markedly.

### 12.3. What about rejecting early based on `Content-Length`?

A proxy/ingress can do that as soon as headers arrive, **before** buffering the request. The application can also check `Content-Length` if present to fail fast, yet:

- The field may be **absent** in streaming requests.
- The value may not reflect post-decompression size.
- A header-only check never replaces counting actual received bytes.
- When `100` is emitted depends on **the HTTP server/proxy and how middleware reads the body**; in some stacks, `100` may already have been sent before a controller evaluates its rules.

Never attempt to manually write raw `HTTP/1.1 100 Continue` bytes to `HttpServletResponse` and keep processing as if the servlet API were a raw socket. Let the web server and HTTP libraries manage interim responses, and test specifically at the network layer.

## 13. When requests fail: retries, redirects, and connections

### 13.1. Dropping connection does not mean the request did not run

Suppose a client sends:

```text
POST /v1/uploads
Expect: 100-continue
Body: [50 MiB file]
```

The client receives `100`, begins sending the body, and loses connectivity before seeing a final response. **You cannot conclude the server did not store the file**. The server may have saved it, or saved part of it before failing.

When designing upload APIs:

- Consider **client-specified resource IDs** with `PUT` or an upload-session creation flow.
- Support an **idempotency key** on `POST` if backed by a server contract, with scope, TTL, and body matching.
- Provide a **status-check API** or resume capability for large files.
- Use checksums to detect corruption, and cleanup rules for abandoned uploads.

`Expect` **is not** an idempotency mechanism. `POST` and `PATCH` are not idempotent by default; `PUT` is defined by HTTP as idempotent regarding its intended effect, yet clients must still consider resource versions, preconditions, and side effects.

### 13.2. Redirects may require replaying the body

An upload to a temporary URL may receive a redirect. With `307 Temporary Redirect` or `308 Permanent Redirect`, clients must semantically preserve the **method**, and replaying a large body requires a replayable body publisher.

With `303 See Other`, clients typically GET the indicated resource to read the outcome rather than re-uploading the payload. With `301`/`302`, converting POST to GET occurs in many clients, so do not assume they preserve intent like `307`/`308`.

**Never automatically forward credentials or large bodies to another origin** on redirect without verifying the destination and client policy. `Expect` does not protect against malicious redirects or untrusted targets.

### 13.3. When is no status received?

Failures can happen **before the final HTTP response**:

- DNS/TLS handshake fails before sending the request.
- Timeout or reset while the client waits for `100`.
- HTTP/2 stream reset, HTTP/3 stream aborted, proxy closes connection.
- Client loses network after transmitting part of the body.
- Gateway receives oversized body yet fails to deliver a final response to the client.

Therefore, never label a network failure as `413` or `500` when **no actual status arrived**. Check logs and request/correlation IDs across hops.

## 14. Diagnosing with an error matrix

| Symptom | What to inspect | Accurate interpretation |
|---|---|---|
| Saw `100 Continue` then `201 Created` | Client sent full body, final response, and `Location` | `100` was interim; **`201`** confirms resource creation. |
| Saw `100 Continue` then `413` | Server/parser limits after body read, proxy buffers, multipart quotas | `100` did not guarantee content acceptance. |
| Got `413` before upload progressed | `Content-Length` and body limits at CDN/proxy/origin | Likely saved body transmission. |
| Never saw `100` yet upload proceeded | Client 100-wait timeout, server/proxy skipped 100, transport behavior | Does not necessarily mean `Expect` was totally ignored; inspect traces. |
| Received `417 Expectation Failed` | `Expect` header and gateway/server support | Expectation failure, not automatically `413`. |
| Got final `401`/`403` before body | Authentication, authorization, and status origin | Likely early server rejection, avoiding wasted upload. |
| Upload fast to CDN yet slow to origin | Request buffering and upstream limits | Client finishing transmission does not mean origin persisted the file. |
| No final status, connection reset | Timeouts, request framing, stream reset, multi-hop logs | Never invent an HTTP status the client did not receive. |
| Retrying POST created two files | Idempotency/upload session, server state on disconnect | `Expect` does not prevent duplicate operations. |
| Browser upload omits `Expect` | Fetch API and forbidden header names | Do not require browser JS to manually set `Expect`. |

### 14.1. What should logs record?

An **application-defined** observability log might include:

```text
requestId=req-100
method=POST
target=/v1/uploads
expectContinueRequested=true
declaredContentLength=104857600
actualReceivedBytes=0
responseStatus=413
rejectionLayer=ingress
limitName=body_max_bytes
limitValue=20971520
```

These are not standardized HTTP fields. **Do not log `actualReceivedBytes=0` unless the logging layer truly knows how many bytes were received.** Where possible, separately measure bytes sent by client, received by proxy, and processed by origin to prove `Expect` savings.

Never put tokens, cookies, private file contents, or secret-bearing URLs into logs and traces. Enforce redaction, log access control, and appropriate retention.

## 15. Scenario exercises and answers

### Exercise 1 — Does `100` mean upload succeeded?

A client receives `HTTP/1.1 100 Continue` after sending headers for a POST upload. Can it immediately report success to the user?

**Answer:** **No.** `100` only tells the client to continue transmitting content. The server must still receive/validate the content and return a **final response**; notify the user of completion only after a successful final response.

### Exercise 2 — Early rejection due to size

A client intends to upload 100 MiB with `Content-Length: 104857600`; the server limits bodies to 20 MiB and returns `413` instead of `100`. What should the client do?

**Answer:** Handle the final `413 Content Too Large` and **do not continue actively sending unsent body bytes**. Check the limit and reduce size or choose a permitted upload mechanism; do not simply retry verbatim.

### Exercise 3 — Can `415` still arrive after `100`?

The server returned `100`, yet the actual content has an unsupported media type or coding. Is a subsequent `415` reasonable?

**Answer:** Yes. `100` does not guarantee all validations have finished. If the server only detects unsupported content upon inspecting the payload, a final `415` can be appropriate.

### Exercise 4 — No `100` response arrives

Client and server wait on each other: client waits for `100`, server waits for the body. How is this handled?

**Answer:** The client must not wait forever; HTTP libraries should enforce a **100-wait timeout** and then proceed to send the body, or process a final response if received. Servers/stacks must implement `Expect` cleanly per protocol to avoid deadlocks.

### Exercise 5 — Distinguishing `417` and `413`

A request is rejected because the server cannot satisfy the expectation. Is that `413 Content Too Large` or `417 Expectation Failed`?

**Answer:** `417` matches **an unsatisfiable expectation**. `413` applies when request content is too large. On `417`, the client may consider resending without `Expect` subject to contract and retry conditions; do not assume it is a size error.

### Exercise 6 — Does HTTP/2 need chunked?

A client uses HTTP/2 to send a 100 MiB body with `expect: 100-continue`. Must it add `Transfer-Encoding: chunked` like HTTP/1.1?

**Answer:** No. HTTP/2 transfers content via **DATA frames** and does not use HTTP/1.1 chunked transfer coding. The interim `100` response is represented as HEADERS with `:status: 100` when supported.

### Exercise 7 — Proxy emits `100`, origin returns `413`

A client sees `100 Continue` and sends the body; the origin later rejects due to a lower limit. Did the origin promise to accept the upload because the client saw `100`?

**Answer:** No. `100` may have been emitted by an intermediary, and even if emitted by the origin itself, it is still only **permission to continue sending**, not an acceptance guarantee. Read the final response and investigate where the status originated.

### Exercise 8 — Checking `Content-Length` only

A backend enforces a 10 MiB cap by checking `Content-Length` and letting requests proceed. A streaming client omits that header. Is that safe?

**Answer:** No. The server must **count actual received bytes**, along with decompressed sizes and parser structures. `Expect` neither makes `Content-Length` mandatory nor ensures client declarations are safe.

### Exercise 9 — Network drop after sending full body

A client receives `100`, finishes sending the body, and loses the connection before the final response. Can it safely retry the exact file-creating `POST`?

**Answer:** Do not automatically retry without knowing whether the server processed it. Use an upload-status query, a contracted idempotency key, PUT with an explicit resource ID, or a proper resumable flow. `Expect` does not prevent duplicates.

### Exercise 10 — Small JSON and high latency

Every request sends only 200 bytes of JSON, yet the client always waits for `100`. Beneficial or harmful?

**Answer:** Usually unnecessary; adding a round-trip wait or timeout likely increases latency more than saving 200 bytes helps. Enable it only with clear justification and measure in a real environment.

### Exercise 11 — Small compressed upload, huge uncompressed size

A client sends 1 MiB of gzip; the server returns `100`, then discovers the decompressed content is 200 MiB, breaching the limit. Does this contradict `100`?

**Answer:** No. The server may not know the **decompressed** size before reading the content. A final `413` or policy-appropriate error can still follow `100`; enforce both raw and decoded limits.

### Exercise 12 — `curl` and `--expect100-timeout`

`curl` is configured to wait at most 2 seconds. No `100` arrives within that window, yet the request proceeds and receives `201`. What happened?

**Answer:** The client likely hit **its interim-response wait timeout** and began transmitting the body per policy. `201` is still final success. Absence of `100` does not mean the upload failed or the server never received the data.

## 16. Checklist before enabling `Expect` in production

| Question | Readiness criterion |
|---|---|
| Is the body large enough for early rejection to matter? | Measured payload sizes, latency, and rejection rates exist. |
| What can the server check from headers alone? | At least one condition such as size, route, media type, or auth. |
| Does the client enforce a `100` wait timeout? | No risk of hanging indefinitely; early final responses are handled. |
| Is `100` prevented from being treated as success? | UI and SDKs complete only on a valid final response. |
| Do proxies/CDNs support and relay `100` properly? | Tested over the **actual path**, not just localhost. |
| Are limits aligned across layers? | Upload contract, CDN, ingress, container, and parser match. |
| Does streaming count bytes and clean up temp resources? | Yes; never trust `Content-Length` alone. |
| Are HTTP/1.1–HTTP/2–HTTP/3 framings handled properly? | No chunked in H2/H3; semantics preserved across gateways. |
| What if final `413`/`417` arrives early? | Client stops sending body when possible and retries per contract. |
| Are duplicates handled if connection drops after upload? | Status/idempotency/resume exists per business requirements. |
| Can redirects replay bodies safely? | Destination, credentials, and replay policies exist. |
| Do logs measure real savings without leaking data? | Response source, byte counts, request ID, and redaction are present. |

## Key Takeaways

**`Expect: 100-continue` is a mechanism allowing a client to send headers first and get a chance at early rejection before transmitting large content.** If the server responds **`100 Continue`**, the client may proceed to send the body; only the **final response** reports success or failure. If the server returns final `413`, `401`, or another error before the body, the client can save substantial wasted traffic.

This mechanism does not guarantee the server sends `100`, does not replace checking actual received bytes, does not prove authorization, does not provide resumable uploads, and does not solve retries on its own. For reliable behavior, measure **client → CDN/proxy → server**, accounting for HTTP version, timeouts, buffering, framing, stream lifecycles, and idempotency.

**Authoritative references:** RFC 9110 (*HTTP Semantics*: `Expect` in Section 10.1.1, `100 Continue`, `413 Content Too Large`, and `417 Expectation Failed`); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9111 (*HTTP Caching*); and RFC 9457 (*Problem Details for HTTP APIs*). For specific behaviors of `curl`, Java `HttpClient`, Spring Boot/servlet containers, or CDNs, consult documentation and test against your exact versions.
