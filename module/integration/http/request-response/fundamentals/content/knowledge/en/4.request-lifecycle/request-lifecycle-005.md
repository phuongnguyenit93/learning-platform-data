# Constructing the Message, Sending Data, and Waiting for the Response

In the **request lifecycle**, resolving DNS, opening TCP or QUIC, and completing TLS only prepare **the communication channel**. The client must still construct a **valid HTTP request** from the URL, method, headers, and body; send the data according to the right HTTP version; and then wait for, receive, and process the HTTP response.

This lesson belongs to the **Request Lifecycle** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. The focus is the **construct message → send data → wait for response** process in client–server communication, connecting URLs, methods, status codes, headers, bodies, protocols, caching, redirects, content negotiation, and transport errors.

After this lesson, you will be able to:

- Construct a proper request from a URL and business needs, distinguishing `Host`, `:authority`, `Accept`, `Content-Type`, and the request body.
- Explain the difference between **HTTP/1.1 text framing** and **HTTP/2/3 HEADERS/DATA frames**.
- Distinguish between “client wrote the data”, “server received it”, “status/headers arrived”, and “response body completely read”.
- Diagnose **timeouts, buffering, backpressure, informational responses, redirects, caching, and retries/idempotency** stage by stage.
- Practice reading traces using `curl` and `java.net.http.HttpClient`.

## 1. Big picture of the journey

Suppose the application needs to create an order:

```text
POST https://api.example.com/v1/orders?source=web
Body: {"sku":"A-17","quantity":2}
```

The client does not transmit the string above verbatim in the same format across every HTTP version. It constructs the logical components and hands them to the appropriate protocol.

```mermaid
flowchart TD
    A["Application: URL, method, data"] --> B["Normalize URL, headers, body"]
    B --> C{"Valid cached response available?"}
    C -- "Yes" --> X["Return result from cache per policy"]
    C -- "No" --> D["Acquire existing connection or open new one"]
    D --> E["Encode request per HTTP/1.1, HTTP/2, or HTTP/3"]
    E --> F["Send headers and body over transport"]
    F --> G{"Send error or wait timeout?"}
    G -- "Yes" --> Y["Report error, assess risk that request was processed"]
    G -- "No" --> H["Receive 1xx if any and final response"]
    H --> I["Read response body to end marker"]
    I --> J["Interpret status, headers, body, and app policy"]
```

This diagram is a common model, **not a rigid sequence**. The server may process the request and send a response **before the client finishes uploading**; HTTP/2/3 multiplexes multiple streams on a single connection; a browser may also serve a resource from cache or a service worker without generating a network request.

**A client calling `send()` successfully does not mean the server has read or processed the request.** Conversely, a client timing out while waiting for a response **does not prove** the server did not execute the operation. Both points are especially critical for order-creation or payment POSTs.

## 2. Parsing the URL into a request target

Example:

```text
https://api.example.com:8443/v1/orders?source=web#summary
scheme  hostname         port path        query      fragment
```

| Component | Role |
| --- | --- |
| `https` | Requires a TLS-protected communication channel, over TCP or QUIC as appropriate. |
| `api.example.com` | Logical origin name, participating in certificate validation and HTTP authority. |
| `8443` | Explicitly specified port of the origin, different from default HTTPS port 443. |
| `/v1/orders` | Resource path in HTTP. |
| `source=web` | Query string of the request target. |
| `summary` | Client-side fragment; **not sent in the HTTP request**. |

For a direct HTTP/1.1 connection to the origin, the request-line uses **origin-form**:

```http
POST /v1/orders?source=web HTTP/1.1
Host: api.example.com:8443
```

For HTTP/2 and HTTP/3, the client uses **pseudo-headers**, with no request-line on the wire:

```text
:method: POST
:scheme: https
:authority: api.example.com:8443
:path: /v1/orders?source=web
```

When a client talks to an HTTP/1.1 forward proxy, the request-target may be in **absolute-form** (containing the full URI), while `CONNECT` uses the tunnel's appropriate target form. Therefore, never assume an HTTP/1.1 request-line always contains only the path.

### 2.1. Percent-encoding path/query properly

Dynamic query values must be **percent-encoded in context**. For example, the search string `áo xanh & trắng` can become:

```text
?q=%C3%A1o%20xanh%20%26%20tr%E1%BA%AFng
```

Do not concatenate unencoded values containing `&`, `#`, or `?` directly into a URL, as they can alter the target structure. For `application/x-www-form-urlencoded` data, spaces may use `+` per its own rules. Use a URI builder/encoder on the exact component being encoded; **do not percent-encode an entire URL as a single value**.

## 3. Choosing the method according to HTTP semantics

| Method | Typical intent | Characteristics to note when sending/retrying |
| --- | --- | --- |
| `GET` | Retrieve a representation. | Safe, idempotent; usually does not send a request body. |
| `HEAD` | Retrieve metadata like GET but without receiving a message body. | Safe and idempotent. |
| `POST` | Submit data for the server to process according to the resource. | Can change state; **not idempotent by default**. |
| `PUT` | Create/replace state at the target resource. | Idempotent in intended effect. |
| `PATCH` | Apply a partial update. | Not idempotent by default. |
| `DELETE` | Delete the association/resource semantically. | Idempotent in intended effect; responses may vary. |
| `OPTIONS` | Query communication options. | Commonly appears in CORS preflight. |

“Safe” means the client is not requesting a meaningful state change to the resource; the server may still record logs/metrics. “Idempotent” means repeating the same request has the **same intended effect** as sending it once, **not that the response/status is identical every time**. For POST, if the API supports an **idempotency key**, the client can use that mechanism to retry more safely; an arbitrary header by itself does not make the server idempotent.

## 4. Constructing HTTP headers

Headers describe the representation, origin identity, authentication, and exchange conditions. They must match the actual body.

| Header/field | Example | Meaning |
| --- | --- | --- |
| `Host` / `:authority` | `api.example.com` | Identifies the HTTP authority; `Host` for HTTP/1.1, `:authority` for h2/h3. |
| `Accept` | `application/json` | Media type the client wants to receive in the response. |
| `Accept-Language` | `vi` | Preferred language for the response. |
| `Accept-Encoding` | `gzip, br` | Content codings the client accepts and can decode. |
| `Content-Type` | `application/json` | Media type of the **request body** being sent. |
| `Content-Encoding` | `gzip` | Which content coding was used to encode/compress the request representation. |
| `Authorization` | `Bearer …` | Authentication credentials; do not write to public logs. |
| `Cookie` | `session=…` | Session state per cookie policy. |
| `If-None-Match` | `"v42"` | Condition for cache validation. |
| `If-Match` | `"v42"` | Precondition commonly used for controlled updates. |
| `Idempotency-Key` | `order-req-001` | Convention supporting retries when **the API/server implements this mechanism**. |

**`Accept` differs from `Content-Type`:** `Accept` specifies the **desired response**, while `Content-Type` describes the **request content**. The server may return `406 Not Acceptable` if no acceptable response representation can be selected, or `415 Unsupported Media Type` if the request's media type/content coding is unsupported.

**Protocol-specific rules:**

- HTTP/1.1 uses a text request-line, header fields, and framing rules; `Host` must match the target.
- HTTP/2/3 uses pseudo-headers and binary framing. Field names on the wire are lowercase; an HTTP/1.1 request cannot be copied byte-for-byte into h2/h3.
- **Hop-by-hop** headers such as `Connection`, `Keep-Alive`, `Proxy-Connection`, and `Transfer-Encoding` must not be sent verbatim in HTTP/1.1 style over HTTP/2/3; special rules and narrow exceptions like `TE: trailers` apply in HTTP/2.
- `Content-Length` is the **body length in bytes** when declared; HTTP libraries usually manage it and other transport fields.

`Authorization`, `Cookie`, API keys, and customer info in URLs/queries or bodies can all be sensitive. Strip these before sharing request logs.

## 5. Preparing the body, encoding, and message framing

The request body may be JSON, form data, a file, multipart, or streaming data. A standard GET has no body; POST/PUT/PATCH typically carry payload data per the API contract.

Suppose the JSON body is:

```json
{"sku":"A-17","quantity":2}
```

When UTF-8 encoded, this ASCII JSON is **27 bytes** long. For strings containing Vietnamese text, character count and UTF-8 byte count can differ: **`Content-Length` counts bytes after encoding, not Java's `String.length()`**. Let the HTTP client manage framing or compute length from the actual bytes.

| Field/mechanism | Role |
| --- | --- |
| `Content-Type: application/json` | The body is a JSON representation. |
| `Content-Type: text/plain; charset=utf-8` | The body is text with the appropriate charset. |
| `Content-Encoding: gzip` | The representation has been compressed with gzip (content coding). |
| `Transfer-Encoding: chunked` | **HTTP/1.1 framing** for a message body whose length is not known upfront; not compression. |
| `Content-Length: 27` | Number of content bytes in the body when validly specified. |

**`Content-Encoding` differs from `Transfer-Encoding`:** the former transforms the representation, while the latter frames the message in HTTP/1.1. HTTP/2 and HTTP/3 do not use `Transfer-Encoding: chunked` like HTTP/1.1 even though content can still be compressed with gzip/br.

### 5.1. HTTP/1.1: known-length body

A sample HTTP/1.1 request over a direct connection:

```http
POST /v1/orders?source=web HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 27

{"sku":"A-17","quantity":2}
```

In the real message, header lines end with **CRLF**, with a blank line separating headers and body. `Content-Length: 27` counts only the **27 JSON bytes**, excluding the header separator bytes. TCP is a byte stream, so never infer that one `send()` call equals one HTTP message or one TCP segment.

When the body length is unknown upfront, an HTTP/1.1 client can use **chunked framing** if appropriate:

```http
POST /upload HTTP/1.1
Host: api.example.com
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
6
 world
0

```

The example displays lines for readability; real chunked framing requires exact CRLF syntax. `5` and `6` are chunk lengths **in hexadecimal**, counting bytes; `0` terminates the chunk sequence. If trailers are present, they follow the zero-size chunk per protocol structure.

**Never emit conflicting `Content-Length` and `Transfer-Encoding`.** A message without consistent boundaries can cause read errors, bleed bytes into the next request, or create security vulnerabilities like request smuggling across proxies.

### 5.2. HTTP/2 and HTTP/3: HEADERS/DATA frames

The logically equivalent POST request:

```text
:method: POST
:scheme: https
:authority: api.example.com
:path: /v1/orders?source=web
content-type: application/json
accept: application/json

DATA: {"sku":"A-17","quantity":2}
END_OF_REQUEST_STREAM
```

These are **not raw bytes** sent on the wire. HTTP/2 uses **HPACK** to compress headers and `HEADERS`/`DATA` frames on a stream, ending with `END_STREAM` when appropriate. HTTP/3 uses **QPACK** and HTTP/3 frames on a QUIC request stream, ending the request side with a **QUIC stream FIN**. The body remains the same logical JSON bytes, while framing, security, and transport differ.

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Request start | Text request-line and headers | Pseudo-headers in binary frames | Pseudo-headers in HTTP/3 frames |
| Header compression | No default HTTP/1.1 header compression | HPACK | QPACK |
| Body framing | `Content-Length`, chunked, or other valid framing | `DATA` frames + `END_STREAM` | `DATA` frames + QUIC FIN |
| Concurrency on one connection | Usually sequential; pipelining rarely used | Multiplexes multiple HTTP/2 streams | Multiplexes multiple QUIC streams |
| Connection transport | TCP | TCP | QUIC/UDP |
| Method and status semantics | Same | Same | Same |

A `GET` body has no generally defined semantics in the HTTP specification. Do not attach a body to GET merely because a library allows it: many servers/proxies ignore or reject it. `DELETE` also has no universal semantics for request content; use it only when the API contract and intermediaries are designed to support it.

## 6. “Sending data” is a process, not a single event

Distinguish three milestones:

1. **Application creates/writes request:** data may only have been handed to the HTTP client's buffer.
2. **Transport sends data:** bytes may be split into TCP segments/TLS records, or QUIC packets over UDP; sending may wait on flow/congestion control.
3. **Server receives and processes:** proxies, gateways, server sockets, and application handlers may buffer or read parts at different times.

A successful write call only means the client accepted the data under its API; **it does not guarantee the server processed the request**. Conversely, when a response does not arrive on time, the server may have completed the operation and only the response was lost on the return path.

### 6.1. Buffering, streaming, flow control, and backpressure

The client may buffer the entire body in RAM before sending, or **stream** from a file/producer in chunks. Streaming helps for large files, but it must respect transmission speed:

- **TCP:** send buffers, receiver windows, and congestion control can make the sender wait.
- **HTTP/2:** stream-level and connection-level flow control; also subject to underlying TCP behavior.
- **HTTP/3:** QUIC stream/connection flow control, congestion control, and UDP path conditions.
- **Proxy/server:** may buffer the request, inspect before forwarding, enforce body limits, or reject early with `413 Content Too Large`.

**Backpressure** means the data producer slows down or waits when the sender/receiver cannot keep up. Do not read a multi-GB file into an unbounded queue when the network/receiver is slow. An upload request can send body bytes concurrently with the server preparing a response; there is not always a strict boundary where “upload finishes before the server starts processing”.

### 6.2. The server can return a response early

The server can inspect headers and decide to reject before receiving the full body, such as:

- `401 Unauthorized` for missing/invalid credentials.
- `413 Content Too Large` when body size exceeds the limit.
- `417 Expectation Failed` when a request expectation cannot be met.

The client must handle the possibility of a **response arriving while the body is still being sent**. Canceling one request stream does not necessarily close the entire HTTP/2/3 connection. Do not keep uploading endlessly merely because the application producer still generates data.

### 6.3. `Expect: 100-continue` (HTTP/1.1)

To avoid immediately sending a large body, an HTTP/1.1 client can send headers first:

```http
POST /upload HTTP/1.1
Host: api.example.com
Content-Type: application/octet-stream
Content-Length: 10485760
Expect: 100-continue

```

The server may then send `100 Continue` for the client to proceed with uploading, or a final response rejecting early:

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client
    participant S as HTTP/1.1 server
    C->>S: Headers + Expect: 100-continue
    alt Server allows proceeding
        S-->>C: HTTP/1.1 100 Continue
        C->>S: Upload body
        S-->>C: HTTP/1.1 201 Created
    else Server rejects early
        S-->>C: HTTP/1.1 401 / 413 (final response)
        Note left of C: May skip sending remaining body
    end
```

**`100 Continue` is informational (1xx), not a final result.** The client may have its own wait timeout and decide to send the body if `100` has not arrived, per applicable policy/protocol. HTTP/2/3 also supports 1xx responses using their own frames/streams; do not inject raw HTTP/1.1 text into HTTP/2/3.

## 7. “Waiting for response” is waiting for which stage?

A call has many milestones:

```text
start
  [DNS if needed] [wait for connection pool]
    [TCP/QUIC connect] [TLS/ALPN]
      [send request headers/body]
        [server/proxy receives and processes]
          [receive 1xx if any]
          [receive status + response headers]
            [finish reading response body]
              [decode/parse and return application result]
```

Segments can **overlap**, such as uploading the request and receiving response headers. Tools may measure **cumulative** milestones according to their own definitions; do not add all cumulative milestones together to compute total latency.

| Timeout/limit type | Stage |
| --- | --- |
| DNS timeout | Waiting for the resolver to return a result if resolution is needed. |
| Pool acquisition timeout | Waiting for an eligible connection or slot in the pool. |
| Connect timeout | Opening a TCP or QUIC connection to the endpoint. |
| TLS/handshake timeout | Establishing/verifying security and application protocol. |
| Write/upload timeout | Waiting to send request headers/body. |
| Response/first-byte timeout | Waiting for the first response per the tool's definition. |
| Read/idle timeout | Waiting for additional data while reading the body. |
| Overall/request deadline | Limit on the total duration of the call. |

Names and calculation of timeouts **depend on the HTTP client**. A read/idle timeout is not always a total timeout: a server steadily sending small chunks can keep a connection alive for a long time without tripping an idle timeout.

**TTFB** is usually the time until the first response byte from the tool's starting mark, potentially including DNS, handshake, upload, and server processing. **TTFB differs from the time to finish downloading the response body.** In HTTP/2/3, an API may report when response headers arrive rather than a raw wire byte; check the definition before comparing.

### 7.1. 1xx responses and the final response

The server may send informational responses before the final response:

- `100 Continue`: proceed with sending the request body under the `Expect` mechanism.
- `103 Early Hints`: early hints for related resources; **not** a final response.
- `101 Switching Protocols`: used in certain HTTP/1.1 Upgrade mechanisms.

The client must continue waiting for a valid **final response** (typically status 2xx/3xx/4xx/5xx). Receiving a final status such as `200` still does not prove the body is complete; losing the connection while downloading a file can leave the body incomplete.

### 7.2. Ending the response body per protocol

| Situation | Message completion point |
| --- | --- |
| HTTP/1.1 with `Content-Length` | Read the exact number of validly specified content bytes. |
| HTTP/1.1 with chunked framing | Receive the zero-size chunk and any trailers with valid syntax. |
| HTTP/1.1 close-delimited response framing | Connection closes per applicable rules. |
| HTTP/2 | Receive `END_STREAM` on the corresponding stream. |
| HTTP/3 | Receive FIN closing the server's sending side of the QUIC request stream. |
| `HEAD`, `1xx`, `204`, `304` | By HTTP rules, **carry no message body**. |

Certain bodyless responses like HEAD/304 may still carry `Content-Length` metadata under specific conditions; **do not use that value to attempt reading nonexistent body bytes**. `206 Partial Content` has a body containing part of the representation per `Range`/`Content-Range`, and is not inherently a failed download.

For large responses, use a streaming reader or file handler instead of loading everything into RAM; close/cancel the stream when no longer needed to release connection pool resources.

## 8. Interpreting the response: status, headers, and body

After receiving the **final response** and sufficient data, the client proceeds in order:

1. **Read status:** `2xx` indicates success per semantics, `3xx` relates to redirects/cache, `4xx` relates to request/client issues, `5xx` relates to service/gateway errors.
2. **Read headers:** `Content-Type` indicates media type, `Content-Encoding` indicates content coding, `Cache-Control`/`ETag` guide caching, `Location` relates to redirects/new resources, and `Retry-After` may guide retries.
3. **Read and decode body:** wait for the full body per framing, decode content coding if needed, and parse per media type/API contract.
4. **Apply application policy:** check business errors, record traces, cache, redirect, or retry safely.

Illustrative order-creation response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/42
Cache-Control: no-store

{"id":42,"status":"created"}
```

The example omits some **framing** fields to focus on semantics: raw HTTP/1.1 needs valid body termination via `Content-Length`, chunked encoding, or corresponding connection close rules.

### 8.1. Content negotiation affects the response

`Accept: application/json` says the client wants JSON; `Accept-Language: vi` expresses preferred language; `Accept-Encoding: gzip` says the client accepts gzip content coding. When the server varies the representation based on these headers, the response may need `Vary` so caches distinguish variants.

The server may return `406 Not Acceptable` if it cannot provide a matching response representation, or `415 Unsupported Media Type` if the request content is unsupported. **HPACK/QPACK header compression in HTTP/2/3 differs from gzip/br representation compression.**

### 8.2. Conditional requests and caching

If a fresh cached response exists, the client/browser/proxy may avoid sending a request to the origin. When revalidation is needed, the client can send:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v7"

```

If the representation has not changed and the condition matches, the server returns **`304 Not Modified`** with no response body. The client/cache combines the response metadata with the stored representation per cache rules. **`304` is neither a network error nor does it carry a new JSON body.**

### 8.3. Redirects can generate additional requests

Upon receiving `301`, `302`, `303`, `307`, or `308` with `Location`, the HTTP client may follow the new URL if configured:

- Redirecting to a **different origin** may require new DNS, TCP/QUIC, TLS, and certificate validation.
- `307`/`308` preserve the method and body per redirect semantics; `303` typically causes the client to use GET.
- `301`/`302` have a history of converting POST to GET in some clients; do not assume all redirects share the same policy.
- When changing origin, do not unconditionally forward `Authorization`, cookies, or sensitive data.

A redirect is **another HTTP exchange to the target URL**, not the existing connection magically changing its hostname.

## 9. Errors during sending/waiting and retry decisions

Distinguish an **error response** from **receiving no HTTP response**:

| Observation | Confirmed conclusion | What remains unknown |
| --- | --- | --- |
| DNS cannot find host | No suitable target address yet | Server returned `404` |
| TCP/QUIC connect timeout | Transport connection did not finish in time | App server processed it |
| TLS certificate error | HTTPS failed valid authentication | Origin returned an HTTP status |
| Write/upload error | Client did not finish sending as observed | Server definitely saw zero bytes |
| Read timeout after POST | Client did not receive response in time | Server definitely did not process it |
| Received `HTTP 503` | An HTTP component sent an error response | Entire network path is broken |
| Received `200` but body truncated | Headers/status arrived, body incomplete | File downloaded completely |

### 9.1. A timeout does not mean rollback

The client sends `POST /payments`; the server processes it successfully, but the response is lost. The client times out and sends POST again, potentially creating a **duplicate transaction**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Payment API
    C->>S: POST /payments (Idempotency-Key: abc123)
    S->>S: Create or look up result per API contract
    Note over C,S: First response may be lost
    C--xS: Client read timeout
    Note left of C: Uncertain whether transaction succeeded
    C->>S: Retry same data and key per API
    S-->>C: Return recorded result
```

This diagram assumes **the server implements the idempotency key per contract**; simply adding an arbitrary header does not make retries safe. If the API lacks deduplication, query the transaction status or identifier via the designed mechanism.

### 9.2. Retry principles

- `GET`/`HEAD` can usually be retried on transient transport errors, while respecting deadlines, rate limits, and data contracts.
- `PUT`/`DELETE` are idempotent in intended effect even if responses differ; pay attention to concurrency and preconditions such as `If-Match`.
- `POST`/`PATCH` typically need an API-published safe retry mechanism: idempotency key, transaction ID, or explicit semantics.
- `429`/`503` may carry `Retry-After`; apply backoff, jitter, retry limits, and an overall deadline.
- Canceling a request or closing a socket on the client **does not guarantee the backend rolls back** an operation already processed.

## 10. Hands-on observing request–response with curl

Use `example.com` to observe GET. It is reserved for documentation; HTTP version, TLS, and response may vary by client, network, and time.

**Windows PowerShell:**

```powershell
# Inspect connection/TLS, request and response headers
curl.exe -v -H "Accept: text/html" https://example.com/

# Measure cumulative milestones, view status and HTTP version
curl.exe -sS -o NUL -w 'status=%{http_code} version=%{http_version} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' https://example.com/
```

**Linux/macOS:**

```bash
curl -v -H 'Accept: text/html' https://example.com/

curl -sS -o /dev/null \
  -w 'status=%{http_code} version=%{http_version} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://example.com/
```

Read logs in order:

1. `Trying …`/`Connected …` indicates the connection target; if behind a proxy, it may be the proxy address rather than the origin.
2. TLS/ALPN and HTTP version show the chosen protocol. Verbose logs show readable headers; for HTTP/2/3, these are **not raw binary frames on the wire**.
3. `time_connect`, `time_starttransfer`, and `time_total` are **cumulative** milestones; do not sum them.
4. Before sharing logs, remove bearer tokens, cookies, API keys, and personal data from URLs, headers, or bodies.

### 10.1. POST JSON to a hypothetical local server

This example requires a local server handling `POST /v1/orders` on port 8080.

**Windows PowerShell:**

```powershell
curl.exe -v "http://localhost:8080/v1/orders" -H "Content-Type: application/json" -H "Accept: application/json" --data-binary '{"sku":"A-17","quantity":2}'
```

**Linux/macOS:**

```bash
curl -v http://localhost:8080/v1/orders \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"sku":"A-17","quantity":2}'
```

`--data-binary` normally causes curl to send POST unless another method is specified. On **Windows PowerShell 5.1**, passing double quotes inside JSON to a native executable can depend on escaping; if the body gets mangled, write UTF-8 JSON to a file and use `--data-binary @order.json`. Use `curl.exe` to avoid the `curl` alias in some PowerShell versions.

If the local server is not running, a connection error is expected, with **no HTTP status**. When the server is running, compare the method, actual received body, byte length, Content-Type, and returned status/headers/body.

### 10.2. Observing large uploads

With an **authorized lab endpoint**, you can upload a file:

```bash
curl -v -T ./sample.bin https://upload.example.invalid/files/sample.bin
```

`upload.example.invalid` is an intentionally non-working example hostname; replace it with a real test endpoint before running. `-T` usually uses PUT. The upload progress bar reaching 100% **does not guarantee backend business processing succeeded**; you still need the final response.

## 11. Hands-on Java HTTP Client

Since **Java 11**, `java.net.http.HttpClient` manages connections, TLS, and framing. The following GET example reads status, actual HTTP version, and body:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class RequestLifecycleDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .version(HttpClient.Version.HTTP_2)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/"))
                .timeout(Duration.ofSeconds(15))
                .header("Accept", "text/html")
                .GET()
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
                response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("Body characters: " + response.body().length());
    }
}
```

**Explanation:**

- `HttpRequest` describes method/target/headers/body; the HTTP library handles encoding into valid framing.
- `HttpClient.Version.HTTP_2` is a **preferred version**; if the server does not support it, the connection may use HTTP/1.1. Check `response.version()` for the actual protocol.
- `client.send(...)` blocks the calling thread until the full body is received per the chosen `BodyHandler` or an error occurs. If connect/TLS/transport fails before a response, there is no HTTP status.
- `BodyHandlers.ofString()` suits small bodies; for large files, consider `ofFile()` or a streaming handler.
- `connectTimeout` and `request.timeout` have different scopes; reused connections do not connect again.

Creating a JSON POST to a hypothetical local server:

```java
String json = "{\"sku\":\"A-17\",\"quantity\":2}";

HttpRequest post = HttpRequest.newBuilder()
        .uri(URI.create("http://localhost:8080/v1/orders"))
        .timeout(Duration.ofSeconds(10))
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(json))
        .build();

HttpResponse<String> result =
        client.send(post, HttpResponse.BodyHandlers.ofString());
```

Here `client` is the `HttpClient` variable created above. `BodyPublishers.ofString` produces the content to send while the library manages framing. In production, add authorization, tracing, and idempotency keys per the **API contract**; do not assume the server understands arbitrary headers.

Asynchronous API:

```java
client.sendAsync(post, HttpResponse.BodyHandlers.ofString())
        .thenApply(HttpResponse::statusCode)
        .thenAccept(status -> System.out.println("Status: " + status))
        .exceptionally(error -> {
            System.err.println("Request failed: " + error);
            return null;
        });
```

`sendAsync` returns a `CompletableFuture`, avoiding blocking the calling thread while waiting. The application must still manage the future's lifecycle, deadlines, errors, and program termination timing. **Canceling the future does not mean the server rolls back** a request already received and processed.

## 12. Analysis exercises

### Scenario 1: `Content-Length` and Unicode

A client sets `Content-Length` to `String.length()` for UTF-8 JSON containing Vietnamese text. The server reports missing bytes or a message framing error.

**Answer:** `Content-Length` is the length in **encoded bytes**, which differs from character count or Java UTF-16 code units. Let the HTTP library manage the length or compute it from the actual byte array being sent.

### Scenario 2: POST hits read timeout

A client POSTs to create an order, does not receive a response in time, and POSTs again; the system creates two orders.

**Answer:** A timeout only tells the client it did not receive a response on time; **it does not prove the server did not process the request**. A server-supported idempotency key or a transaction status lookup API is needed before retrying.

### Scenario 3: HTTP/2 sends two concurrent GETs

Two requests use stream 1 and stream 3 on the same HTTP/2 connection.

**Answer:** HTTP/2 multiplexes; this does not mean each stream needs its own TCP/TLS handshake. The two responses can complete out of order.

### Scenario 4: `100 Continue` mistaken for success

A client sends `Expect: 100-continue`, receives `100 Continue`, and considers the upload successful.

**Answer:** `100` is an **informational response**, not the final result. The client still needs to send the body per policy and receive a final response such as `201` or `4xx`.

### Scenario 5: Conditional GET returns `304`

A client has a cached representation, sends `If-None-Match`, and receives `304 Not Modified` with an empty body.

**Answer:** This is valid cache validation. The client/cache uses the stored representation per rules and does not try to parse the `304` body as new JSON.

### Scenario 6: `200` response with truncated body

A client receives `200 OK` and `Content-Length`, but the connection drops before all bytes arrive.

**Answer:** HTTP headers arrived, yet the representation **is incomplete**. The client must detect the truncated download and must not mark the file successful solely based on status `200`.

### Scenario 7: HTTP/3 POST hits transport error and retries over HTTP/2

After sending POST over QUIC, the client does not know whether the server received it. The client wants to retry over HTTP/2.

**Answer:** Switching transports does not eliminate **the risk of repeating a state-changing operation**. The retry decision must rely on method, idempotency, transaction identifiers, and the API contract.

### Scenario 8: Request missing in server logs while client sees `503`

A system has a CDN/reverse proxy in front. The client receives HTTP `503`, but the origin application logs no corresponding request.

**Answer:** A gateway/proxy can generate an HTTP response itself before forwarding the request to the origin. Inspect logs/tracing at each hop rather than attributing every HTTP status to the backend application.

## 13. Checklist when reading a request–response trace

1. **What did the application intend to call?** URL, method, query, body, content type, and key headers?
2. **Which path did the request take?** Direct to origin or proxy; HTTP/1.1, h2, h3; new or reused connection?
3. **Was framing valid?** Host/authority, byte length, content encoding, body/stream termination?
4. **How far was it sent?** Still in client buffer, headers sent, uploading, or server processing?
5. **Which milestone is it waiting on?** Pool/connect/TLS/write/first byte/headers/body completion or parsing?
6. **Is there an HTTP response yet?** 1xx or final status, complete body, did an intermediary generate the response?
7. **What is the next step?** Cache validation, redirect, safe retry, business error handling, or returning the result?
8. **Is there sufficient evidence?** Timeline, HTTP version, request ID, proxy/server logs, and redaction of secrets?

## 14. Key takeaways

- **An HTTP request consists of method, request target, headers, and an optional body.** URL fragments are not sent; `Accept` expresses desired response format, while `Content-Type` describes the request body.
- **Framing depends on protocol:** HTTP/1.1 uses text request-line, headers, and length/chunked; HTTP/2/3 uses pseudo-headers and HEADERS/DATA frames on streams.
- **`Content-Length` counts bytes**, not Unicode character count; `Content-Encoding` differs from `Transfer-Encoding`.
- **Sending a request is subject to buffering, flow control, and backpressure.** A client writing data successfully does not prove the server finished processing.
- **Waiting for a response has multiple milestones:** connect, TLS, upload, first byte, headers, and body completion; timeouts must be understood by stage.
- **HTTP statuses differ from transport errors:** `304`, `413`, `429`, and `503` are HTTP responses; connect/TLS/read timeouts may have no status.
- **Retries and redirects must follow method semantics and API contracts**; a timeout does not prove the server operation did not happen.
- **HTTP/1.1, HTTP/2, and HTTP/3 change how messages are carried**, but do not change the HTTP semantics of methods, status codes, headers, bodies, caching, and redirects.

By following the progression **construct message → send over appropriate connection → receive status/headers → read complete response body → process per HTTP semantics**, you can distinguish request framing bugs, transport bottlenecks, timeouts, caching/redirects, and business responses in client–server communication.
